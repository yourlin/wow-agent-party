"""行为优先级表的执行器（docs/bot-domain-split.md 阶段 1）。

每个角色线程每个 tick 调用 run(表, m, party)：按顺序询问表里的行为，第一个返回 True（接管本 tick）的行为执行后就停，
后面的不再运行；表的最后一项是 final 行为（旧的 leader_tick / follower_tick 主体），它的返回值不看。

替换原来 brain.py 末尾 12 层 `_leader_tick_raw_xxx = leader_tick` + `def leader_tick(...)` 的包装链：
包装链里最后定义的那层最先运行，这里改成表里排在前面的先运行，顺序和原来一致。

- 行为里抛出的异常照旧往上抛给 brain.run_member（和包装链时一样，run_member 有 KeyError / UnderAttack 等处理）。
- bot/behaviors.json 的 {"disabled": ["名字", ...]} 可以单独关掉某个行为（final 不能关），改了下个 tick 生效。
- 每个行为的接管次数按角色累计，每 10 分钟由队长线程打一行「[行为] 近 10 分钟接管：...」。
"""
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "behaviors.json")
SUMMARY_S = 600

_lock = threading.Lock()
# 热更新后保住计数和配置缓存
_STATS = globals().get("_STATS") or {}          # {(role, 行为名): 接管次数}
_CFG = globals().get("_CFG") or {"t": 0.0, "mt": None, "disabled": set()}
_SUM = globals().get("_SUM") or {"t": time.time()}


class B:
    """一个行为：name 用于日志和 behaviors.json；fn(m, party) 返回真值表示接管本 tick。"""
    __slots__ = ("name", "fn", "domain", "final", "desc")

    def __init__(self, name, fn, domain="", final=False, desc=""):
        self.name = name
        self.fn = fn
        self.domain = domain
        self.final = final
        self.desc = desc

    def __repr__(self):
        return f"B({self.name})"


def _disabled():
    now = time.time()
    if now - _CFG["t"] < 5:
        return _CFG["disabled"]
    _CFG["t"] = now
    try:
        mt = os.path.getmtime(CFG)
    except OSError:
        _CFG["mt"], _CFG["disabled"] = None, set()
        return _CFG["disabled"]
    if mt != _CFG["mt"]:
        try:
            with open(CFG) as f:
                _CFG["disabled"] = set(json.load(f).get("disabled") or [])
        except Exception:   # noqa: BLE001 — 配置写坏了就当没有关掉任何行为
            _CFG["disabled"] = set()
        _CFG["mt"] = mt
    return _CFG["disabled"]


FAST_S = 0.02            # 一个 tick 不到这么久就算「快速返回」（没有任何调用 / 等待，线程会空转）
TRACE_GAP_S = 30         # 每个线程最多这么久跟踪一次快速 tick，记下它从哪一行返回
_FAST = globals().get("_FAST") or {}            # {(role, 行为名): 快速返回次数}
_SPOTS = globals().get("_SPOTS") or {}          # {(role, 行为名, 文件:行): 次数}
_TL = threading.local()


def run(table, m, party, role="leader", log=None):
    """按表的顺序执行一个 tick。返回接管的行为名（final 也算）。"""
    off = _disabled()
    trace = getattr(_TL, "trace_next", False)
    _TL.trace_next = False
    for b in table:
        if b.name in off and not b.final:
            continue
        t0 = time.perf_counter()
        took = _call(b, m, party, role) if trace else b.fn(m, party)
        if not (b.final or took):
            continue
        _count(role, b.name, time.perf_counter() - t0)
        _maybe_summary(m, party, role, log)
        return b.name
    return None


def _call(b, m, party, role):
    """跟踪这一次调用：记下 b.fn 自己的栈帧是从哪一行 return 的（只看这一层，不看它调用的函数）。"""
    code = b.fn.__code__
    seen = {}

    def local(frame, event, arg):
        if event == "return":
            seen["at"] = f"{os.path.basename(frame.f_code.co_filename)}:{frame.f_lineno}"
        return local

    def glob(frame, event, arg):
        if event == "call" and frame.f_code is code:
            return local
        return None

    old = sys.gettrace()
    t0 = time.perf_counter()
    sys.settrace(glob)
    try:
        return b.fn(m, party)
    finally:
        sys.settrace(old)
        if "at" in seen and time.perf_counter() - t0 < FAST_S * 5:   # 只记快速的（跟踪本身会慢一点，放宽 5 倍）
            k = (role, b.name, seen["at"])
            with _lock:
                _SPOTS[k] = _SPOTS.get(k, 0) + 1


def _count(role, name, dt=1.0):
    with _lock:
        _STATS[(role, name)] = _STATS.get((role, name), 0) + 1
        if dt < FAST_S:
            _FAST[(role, name)] = _FAST.get((role, name), 0) + 1
            now = time.time()
            if now - getattr(_TL, "trace_t", 0) > TRACE_GAP_S:
                _TL.trace_t = now
                _TL.trace_next = True


def _maybe_summary(m, party, role, log):
    if log is None or role != "leader" or time.time() - _SUM["t"] < SUMMARY_S:
        return
    with _lock:
        if time.time() - _SUM["t"] < SUMMARY_S:
            return
        _SUM["t"] = time.time()
        snap = sorted(_STATS.items(), key=lambda kv: -kv[1])
        fast = dict(_FAST)
        spots = sorted(_SPOTS.items(), key=lambda kv: -kv[1])
        _STATS.clear()
        _FAST.clear()
        _SPOTS.clear()
    txt = "，".join(f"{r[0]}:{r[1]} {n}" + (f"（快速 {fast[r]}）" if fast.get(r) else "") for r, n in snap[:12])
    try:
        log(m.a, f"[行为] 近 {SUMMARY_S // 60} 分钟接管：{txt or '无'}")
        if spots:
            log(m.a, "[空转] 快速返回（<{} ms）的 tick 抽样，返回位置：".format(int(FAST_S * 1000))
                + "，".join(f"{k[0]}:{k[1]} {k[2]}×{n}" for k, n in spots[:8]))
    except Exception:   # noqa: BLE001
        pass


def describe(table):
    """表的可读形式（看板 / 调试用）。"""
    return [{"name": b.name, "domain": b.domain, "final": b.final, "desc": b.desc} for b in table]

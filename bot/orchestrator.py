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


def run(table, m, party, role="leader", log=None):
    """按表的顺序执行一个 tick。返回接管的行为名（final 也算）。"""
    off = _disabled()
    for b in table:
        if b.final:
            _count(role, b.name)
            b.fn(m, party)
            _maybe_summary(m, party, role, log)
            return b.name
        if b.name in off:
            continue
        if b.fn(m, party):
            _count(role, b.name)
            _maybe_summary(m, party, role, log)
            return b.name
    return None


def _count(role, name):
    with _lock:
        _STATS[(role, name)] = _STATS.get((role, name), 0) + 1


def _maybe_summary(m, party, role, log):
    if log is None or role != "leader" or time.time() - _SUM["t"] < SUMMARY_S:
        return
    with _lock:
        if time.time() - _SUM["t"] < SUMMARY_S:
            return
        _SUM["t"] = time.time()
        snap = sorted(_STATS.items(), key=lambda kv: -kv[1])
        _STATS.clear()
    txt = "，".join(f"{r[0]}:{r[1]} {n}" for r, n in snap[:12])
    try:
        log(m.a, f"[行为] 近 {SUMMARY_S // 60} 分钟接管：{txt or '无'}")
    except Exception:   # noqa: BLE001
        pass


def describe(table):
    """表的可读形式（看板 / 调试用）。"""
    return [{"name": b.name, "domain": b.domain, "final": b.final, "desc": b.desc} for b in table]

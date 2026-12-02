"""Party brain — the leader orchestrates everything as a group:

1. 接任务: 队长带全队到每个可接任务的 NPC，所有人各自接完。
2. 做任务: 一次聚焦一个任务，全队一起打；队员跟随 + 协助队长目标。
3. 交任务: 全队一起到交任务 NPC，各自交。
4. 清包: 每次交完任务，全队一起去商人处卖垃圾、穿装备，再继续。
5. 没任务: 全队找等级接近的怪刷。
"""
import random
import sys as _sys
import threading
import time
import traceback

import json as _json
import math as _math
import os as _os
import classes as C
import importlib as _il
import lib as _lib
_il.reload(_lib)
import faulthandler as _fh
import signal as _signal


def _stack_dumper():
    """touch bot/dump_stacks → 2 秒内把所有线程的调用栈写进 bot/stacks.log（排查卡死用）。"""
    import sys as _sys
    import traceback as _tb
    here = _os.path.dirname(_os.path.abspath(__file__))
    flag, out = _os.path.join(here, "dump_stacks"), _os.path.join(here, "stacks.log")
    runlog, last_auto = _os.path.join(here, "run.log"), 0
    while True:
        time.sleep(2)
        # P274：run.log 超过 180 秒没新行（22:29–22:47、23:03–23:12 两次整队停滞）就自动写栈，最多 10 分钟一次
        try:
            # P680：「== 小队A」状态行每分钟刷新 mtime，用 mtime 永远判不出停滞；
            # 改读 run.log 末尾最后一条带 [HH:MM:SS] 的行，算它距现在的秒数（跨午夜按 86400 取模）
            if not _os.path.exists(flag) and time.time() - last_auto > 600:
                import re as _re
                with open(runlog, "rb") as _rf:
                    _rf.seek(0, 2)
                    _rf.seek(max(0, _rf.tell() - 65536))
                    _ms = _re.findall(rb"^\[(\d\d):(\d\d):(\d\d)\]", _rf.read(), _re.M)
                if _ms:
                    _h, _m, _s = (int(x) for x in _ms[-1])
                    _lt = time.localtime()
                    _gap = (_lt.tm_hour * 3600 + _lt.tm_min * 60 + _lt.tm_sec - (_h * 3600 + _m * 60 + _s)) % 86400
                    if 180 < _gap < 43200:
                        last_auto = time.time()
                        open(flag, "w").close()
                        print(f"[{time.strftime('%H:%M:%S')}][sys][P680] 带时间日志停了 {_gap} 秒，已写 stacks.log", flush=True)
        except Exception:   # noqa: BLE001
            pass
        # P773：P680 只看「最后一条带时间的行」，火堆 / buff / 耐久等自动行一直刷新它，队长线程静默 31 分钟也不报。
        # 这里只数队长 a1 的决策行（跳过自动行），>300 秒就写栈并输出 [P773]，最多 10 分钟一次
        try:
            if not _os.path.exists(flag) and time.time() - getattr(_stack_dumper, "_p773_last", 0) > 600 \
                    and time.time() - getattr(_stack_dumper, "_p773_chk", 0) > 30:
                _stack_dumper._p773_chk = time.time()
                import re as _re
                with open(runlog, "rb") as _rf:
                    _rf.seek(0, 2)
                    _rf.seek(max(0, _rf.tell() - 1048576))
                    _tail = _rf.read().decode("utf-8", "ignore")
                _auto = ("站在火堆上", "buff", "[耐久]", "[急救]", "治疗", "[日志压力]", "[来源诊断]")
                _last = None
                for _mm in _re.finditer(r"^\[(\d\d):(\d\d):(\d\d)\]\[a1\] (.*)$", _tail, _re.M):
                    if not _mm.group(4).startswith(_auto):
                        _last = _mm
                _newest = _re.findall(r"^\[(\d\d):(\d\d):(\d\d)\]", _tail, _re.M)
                if _last is not None and _newest:
                    _lt = time.localtime()
                    _now_s = _lt.tm_hour * 3600 + _lt.tm_min * 60 + _lt.tm_sec
                    _gap2 = (_now_s - (int(_last.group(1)) * 3600 + int(_last.group(2)) * 60 + int(_last.group(3)))) % 86400
                    _nh, _nm, _ns = (int(x) for x in _newest[-1])
                    _fresh = (_now_s - (_nh * 3600 + _nm * 60 + _ns)) % 86400 < 60   # run.log 还在刷新才算「队长静默」
                    # shortcut: 不区分战斗 / 地铁（战斗中队长也会有决策行；地铁期间可能误报），据 stacks.log 再收窄
                    if 300 < _gap2 < 43200 and _fresh:
                        _stack_dumper._p773_last = time.time()
                        open(flag, "w").close()
                        print(f"[{time.strftime('%H:%M:%S')}][sys][P773] 队长 {_gap2} 秒没有决策行（最后一条：{_last.group(4)[:60]}），已写 stacks.log", flush=True)
        except Exception:   # noqa: BLE001
            pass
        if not _os.path.exists(flag):
            continue
        try:
            _os.remove(flag)
            names = {t.ident: t.name for t in threading.enumerate()}
            with open(out, "a", encoding="utf-8") as f:
                f.write(f"==== {time.strftime('%H:%M:%S')}\n")
                for tid, fr in _sys._current_frames().items():
                    f.write(f"--- {names.get(tid, tid)}\n{''.join(_tb.format_stack(fr))}\n")
        except Exception:   # noqa: BLE001
            pass


def _p636log(m):
    print(f"[{time.strftime('%H:%M:%S')}][sys] {m}", flush=True)


def _fh_watchdog():
    """P636：进程整体停住（持有 GIL 的 C 调用等）时 Python 线程的 _stack_dumper 也跑不起来。
    这里每 2 秒重设一次 faulthandler.dump_traceback_later(150)：它在 C 层独立线程计时，
    本线程 150 秒没能重设（=进程停住）就把所有线程栈写进 bot/stacks.log。"""
    here = _os.path.dirname(_os.path.abspath(__file__))
    try:
        fobj = open(_os.path.join(here, "stacks.log"), "a", encoding="utf-8")   # 必须一直开着
        _bi._wow_fh_file = fobj
    except Exception as e:   # noqa: BLE001
        _p636log(f"[P636] 打不开 stacks.log，faulthandler 看门狗未启动: {e}")
        return
    _p636log("[P636] faulthandler 看门狗已启动：空档超过 150 秒自动写栈到 stacks.log")
    while True:
        try:
            _fh.cancel_dump_traceback_later()
            _fh.dump_traceback_later(150, repeat=False, file=fobj)
        except Exception as e:   # noqa: BLE001
            _p636log(f"[P636] 看门狗重设失败: {e}")
        time.sleep(2)


def _gc_watch(phase, info):
    """P636：记录超过 2 秒的 GC 暂停（排查整体停住的原因之一）。"""
    try:
        if phase == "start":
            _gc_watch.t0 = time.time()
        elif phase == "stop":
            dt = time.time() - getattr(_gc_watch, "t0", time.time())
            if dt > 2:
                _p636log(f"[P636][GC] gen{info.get('generation')} 耗时 {dt:.1f} 秒")
    except Exception:   # noqa: BLE001
        pass


import builtins as _bi
if not any(t.name == "fh-watchdog" and t.is_alive() for t in threading.enumerate()):
    threading.Thread(target=_fh_watchdog, daemon=True, name="fh-watchdog").start()
try:
    import gc as _gcmod
    _gcmod.callbacks[:] = [c for c in _gcmod.callbacks if getattr(c, "__name__", "") != "_gc_watch"]
    _gcmod.callbacks.append(_gc_watch)    # 热更新重载时先去掉旧的，避免重复
except Exception:   # noqa: BLE001
    pass
if getattr(_bi, "_wow_stack_dumper", False) != "P773":   # P680：旧线程跑的是旧逻辑，热更新时补起一个新逻辑线程（P773：版本号升级以补起带队长决策行检查的新线程）
    _bi._wow_stack_dumper = "P773"
    threading.Thread(target=_stack_dumper, daemon=True, name="stack-dumper").start()
import stats as _st0
_il.reload(_st0)
import tactics as T                    # combat tactics live in their own file
_il.reload(T)
import professions as P
_il.reload(P)
import rolectl as RC
_il.reload(RC)
import materials as MAT
_il.reload(MAT)                       # lib isn't hot-watched: refresh it whenever brain reloads
import danger as _danger0
_il.reload(_danger0)                  # P31 第 3 条：死亡点绕行在 danger 里，跟着 brain 一起刷新
import questplan as _qp0
_il.reload(_qp0)                      # P64：questplan 不在热更新监视列表里，跟着 brain 一起刷新（PLANS 跨重载保留）
goto, dist, log = _lib.goto, _lib.dist, _lib.log          # rebind our own names to the fresh lib
for _mname in ("actions", "quests", "support", "tactics", "professions", "materials", "route"):
    try:
        _mod = __import__(_mname)
    except Exception:   # noqa: BLE001
        continue
    for _fn in ("goto", "dist", "log"):
        if hasattr(_mod, _fn):
            setattr(_mod, _fn, getattr(_lib, _fn))
import faulthandler, signal  # DEBUG-TRACE
import hot
_PROC_START = globals().get("_PROC_START") or time.time()    # P273：进程启动时间（热更新重载时保留）
faulthandler.register(signal.SIGUSR1, all_threads=True)  # DEBUG-TRACE
# P40：这几个文件原来只在 brain 热更新时跟着重载，brain 之后才保存的改动不会生效。
# 运行中的 Hot 实例来自启动时的 run.py，这里把它们登记进监视列表（就地 reload，brain 里的 T/MAT 等引用仍有效）；
# 刚被上面 _il.reload 过的，把记录的 mtime 同步成当前值，避免紧接着再重载一次。
import orchestrator as _orch           # 阶段 1：行为优先级表的执行器（docs/bot-domain-split.md）
_il.reload(_orch)
import domains.world.zones as _ZN       # 阶段 2：领域模块（world / survival），改了单独热更新
import domains.survival.rules as _SVR
import domains.survival.water as _SVW
_hw = getattr(hot, "_hot", None)
if _hw is not None:
    for _m in (T, P, RC, MAT, _danger0, _orch, _ZN, _SVR, _SVW):
        if _m.__name__ not in _hw.mtime:
            _hw.mods.append(_m)
            _hw.version[_m.__name__] = 1
            _hw.log(f"[hot] 开始监视 {_m.__name__}（P40）")
        _hw.mtime[_m.__name__] = _hw._mt(_m)
import quests as Q
import route as R
import support as S
import world
from actions import buy_supplies, explore_point, supply_need
from lib import dist, goto, log

ZONE_RADIUS = 450       # ignore remembered spots farther than this from the party's home
DETOUR_DIST = 150       # 任务点比这远时，路上先打附近合适等级的怪
GRIND_TRIP = 600        # P19：附近没有同级怪时，最远去这么远的已知同级刷怪点
AREA_AVOID = 150        # P24：整片落空的刷怪区域，这个半径内的点 10 分钟不选
_LOG_T = {}
_LOG_LOCK = __import__("threading").Lock()


def log_every(a, key, secs, msg):
    """Same message key at most once per `secs` seconds (keeps repeated decisions out of run.log).
    2026-11-24：加锁——同一句「[P168/P382] 放弃去 …」同一秒写了 4–10 遍（几个线程同时读到旧时间戳）"""
    k = (getattr(a, "name", None) or getattr(a, "n", None) or id(a), key)
    with _LOG_LOCK:
        if time.time() - _LOG_T.get(k, 0) < secs:
            return
        _LOG_T[k] = time.time()
    log(a, msg)
DETOUR_MAX = 6          # 每趟最多顺路打几只，免得永远走不到任务点
HEARTH_CD = 3600 + 30   # hearthstone cooldown (s)
HEARTH_MIN_TRIP = 600   # only hearth when the walk would be shortened by more than this (yd)；P70：300 → 600（1 小时冷却，省 306 码不划算）
HEARTH_GAIN_MIN = 300   # P112：炉石点到目标的直线距离要比现在到目标近这么多码才用炉石
HEARTH_NEAR_HOME = 200  # ...and the destination is this close to the inn

import json, os  # noqa: E401,E402
STATE_DIR = os.path.dirname(__file__)


def load_state(name):
    try:
        return json.load(open(os.path.join(STATE_DIR, f"party_{name}.json")))
    except (OSError, ValueError):
        return {}


def save_state(name, data):
    json.dump(data, open(os.path.join(STATE_DIR, f"party_{name}.json"), "w"))



RUN_SPEED = 7.0     # yd/s on foot (1.12 run speed)
LONG_TRIP = 600     # P28：比这远的刷新点行程，走到之前不被别的目标拉回


def stand_up(m):
    """P30：吃喝时是坐着的，施法一律 code 62。挪一小步就会站起来（会打断吃喝）。"""
    auras = {a.get("name") if isinstance(a, dict) else str(a) for a in m.st.get("auras", [])}
    if auras & {"Food", "Drink", "Food & Drink"}:
        x, y, z = m.pos
        goto(m.a, x + 1.5, y, z, tol=0.5, timeout=3)
        m.status()


def trip_locked(party):
    """P28：正在进行的长途刷新点行程（任务还是当前目标、没超时、没进退避）。"""
    t = getattr(party, "_trip", None)
    if not t:
        return False
    qid, until = t
    if time.time() > until or party.focus != qid or party.skip_focus.get(qid, 0) >= time.time():
        party._trip = None
        return False
    return True


def eta_txt(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.eta_txt(*a, **k)


def _gave_up(pos):
    """P67：lib.goto 对这个目的地已经「15 分钟内 ≥3 次 path unreachable，放弃这次行程」。"""
    try:
        return _lib.unreach_hits(pos[0], pos[1]) >= _lib.UNREACH_N     # P750：30 码内合计（原来只数同一 10 码格）
    except Exception:   # noqa: BLE001
        return False


class Party:
    @property
    def focus(self):
        d = self.__dict__
        return d["_focus"] if "_focus" in d else d.get("focus")

    @focus.setter
    def focus(self, v):
        d = self.__dict__
        old = d["_focus"] if "_focus" in d else d.get("focus")
        d.pop("focus", None)
        d["_focus"] = v
        if v is None and old is not None:
            # P385：23:25–00:11 focus 被清空但日志里没有原因，找不到是哪一处。清空时记调用位置（60 秒内同一处只记一次）
            try:
                _f = _sys._getframe(1)
                _w = f"{_f.f_code.co_name}:{_f.f_lineno}"
                log_every(self.leader.a, f"p385clr:{old}:{_w}", 60, f"[focus 清空] 原 focus={old} 位置={_w}")
            except Exception:   # noqa: BLE001
                pass

    def __init__(self, name, members):
        self.name = name
        self.members = members          # first = leader
        self.leader = members[0]
        self.followers = members[1:]
        self.givers = {}                # quest id → giver name
        self.assigned = {}              # member name → item ids already decided
        self.target = None              # leader's current target id
        self.hold = False               # followers pause their own logic during group actions
        self.resting = set()
        self.cleanup = False
        self.anchor = None
        self.explore_r = 60
        self.focus = None               # quest id we're working on（P385：focus 是属性，清空时带调用位置打日志）
        self.done_givers = {}           # npc name → time we last emptied it
        self.bad_spots = {}             # (x,y) → time until which it's considered unreachable
        self.skip_focus = {}            # quest id → time until which we don't focus it
        self.stop = False
        self.claimed = set()            # mob ids someone in the party is already fighting
        self.cur_needs = {}             # what the focus quest still needs (shared with followers)
        self.last_plan = 0
        st = load_state(name)
        self.home = st.get("home")            # [x,y,z] of the inn we're bound to
        self.home_name = st.get("home_name")
        self.hearth_at = st.get("hearth_at", 0)
        self._hearth_by = st.get("hearth_by")   # P132：炉石冷却按人记（名字 → 时间）；None 时 hearth_by() 按 hearth_at 初始化
        self.route_i = st.get("route_i", 0)
        self.route_skip = set(st.get("route_skip", []))
        self.route_done = set(st.get("route_done", []))
        # quest id → unix time until which we don't walk to its object ender (P12; persisted,
        # so a hot reload of quests.py / brain.py can't lose it)
        self.obj_skip = {int(k): v for k, v in (st.get("obj_skip") or {}).items() if v > time.time()}
        self.route_tries = {}
        self.route_area = None
        self.trained = st.get("trained", {})     # member name → level last trained at
        # 飞行点：每个成员开过哪些飞行管理员（npc 名），以及每个飞行管理员对应的航点 id（flight_map 学到的）
        self.fp_known = {k: set(v) for k, v in (st.get("fp_known") or {}).items()}
        self.fp_node = st.get("fp_node", {})
        try:      # P958：航线缓存（_fp_dests / _fp_dests_long）原来只在内存，bot 每 7–8 分钟重启一次就丢，Menethil → Thor 的「不能直飞」被反复重试 16 分钟
            for _npc958, _v958 in (st.get("fp_dests") or {}).items():
                _t958, _ids958 = float(_v958[0]), set(_v958[1])
                self.__dict__.setdefault("_fp_dests_long", {})[_npc958] = (_t958, _ids958)
                self.__dict__.setdefault("_fp_dests", {})[_npc958] = (_t958, _ids958)      # P786 过滤自带 P786_DESTS_TTL，过期自动失效
        except Exception as _ex958:   # noqa: BLE001
            print(f"[P958] 读航线缓存出错：{repr(_ex958)[:80]}", flush=True)
        # P26：冷却/退避跨进程重启保留（今天 wow-bot 重启了 20 多次，每次都清掉它们）
        now = time.time()
        self._cleanup_backoff = st.get("cleanup_backoff", 0)
        self._full_trip = st.get("full_trip", 0)
        self.skip_focus = {int(k): v for k, v in (st.get("skip_focus") or {}).items() if v > now}
        self.bad_spots = {tuple(int(c) for c in k.split(",")): v for k, v in (st.get("bad_spots") or {}).items()
                          if v > now}
        self._bad_areas = [tuple(a) for a in (st.get("bad_areas") or []) if a[2] > now]
        self._npc_skip = {k: v for k, v in (st.get("npc_skip") or {}).items() if v > now}
        # P250：revisit 的「2 小时内不再回头」时间戳跨重启保留（20:21、20:50 两次因重启丢失又回头做第 177 步，被距离跳过后循环）
        self._revisit = {int(k): v for k, v in (st.get("revisit") or {}).items() if v > now - 7200}
        self._bag_trip_t = st.get("bag_trip_t", 0)
        self._far_skip = {int(k): v for k, v in (st.get("far_skip") or {}).items() if v > now}
        # P824：_far_hard（安全 / 可达性类的 2 小时跳过）原来不落盘，重启后只剩 _far_skip，日志压力（skip_ok=False）就绕过它，
        # 18:56 重启后 18:57 全队飞去 18:40 刚判「飞不过去」的 Old Lion Statue。跟 far_skip 一起存、一起读
        try:
            self._far_hard = {int(k): v for k, v in (st.get("far_hard") or {}).items() if v > now}
        except Exception as _ex824:   # noqa: BLE001
            self._far_hard = {}
            print(f"[P824] 读 far_hard 出错：{repr(_ex824)[:80]}", flush=True)
        for _k, _v in (st.get("no_teach") or {}).items():
            _NO_TEACH.setdefault(_k, _v)

    def save(self):
        save_state(self.name, {"home": self.home, "home_name": self.home_name,
                               "hearth_at": self.hearth_at, "hearth_by": getattr(self, "_hearth_by", None),
                               "route_i": self.route_i,
                               "route_skip": sorted(self.route_skip),
                               "route_done": sorted(self.route_done), "trained": self.trained,
                               "fp_known": {k: sorted(v) for k, v in getattr(self, "fp_known", {}).items()},
                               "fp_node": getattr(self, "fp_node", {}),
                               "fp_dests": {k: [v[0], sorted(i for i in v[1] if i is not None)]      # P958
                                            for k, v in self.__dict__.get("_fp_dests_long", {}).items()},
                               "obj_skip": {str(k): v for k, v in getattr(self, "obj_skip", {}).items()
                                            if v > time.time()},
                               "cleanup_backoff": getattr(self, "_cleanup_backoff", 0),
                               "full_trip": getattr(self, "_full_trip", 0),
                               "skip_focus": {str(k): v for k, v in self.skip_focus.items() if v > time.time()},
                               "bad_spots": {f"{k[0]},{k[1]}": v for k, v in self.bad_spots.items()
                                             if v > time.time()},
                               "bad_areas": [list(a) for a in getattr(self, "_bad_areas", []) if a[2] > time.time()],
                               "npc_skip": {k: v for k, v in getattr(self, "_npc_skip", {}).items()
                                            if v > time.time()},
                               "revisit": {str(k): v for k, v in getattr(self, "_revisit", {}).items()
                                           if v > time.time() - 7200},
                               "bag_trip_t": getattr(self, "_bag_trip_t", 0),
                               "far_skip": {str(k): v for k, v in getattr(self, "_far_skip", {}).items()
                                            if v > time.time()},
                               "far_hard": {str(k): v for k, v in getattr(self, "_far_hard", {}).items()   # P824
                                            if v > time.time()},
                               "focus": self.focus,     # 用户 2026-11-23：看板任务日志标出小队当前的目标任务
                               "no_teach": {k: v for k, v in _NO_TEACH.items()
                                            if k in {mm.name for mm in self.members}}})

    # ---------- group orchestration ----------
    def grab_followers(self):
        """Lock all followers so their threads stay idle during a group action."""
        self.hold = True
        for f in self.followers:
            f.yield_now = True                 # break out of eating/looting loops now
            f.a._cancel = True                 # ...and out of any long walk they're doing
        got = []
        for f in self.followers:
            if f.lock.acquire(timeout=60):
                f.a._cancel = False            # now it's ours: let our own walking run
                got.append(f)
        # P545 第 3 处：12:45 / 12:51 盗贼离队长 1900 码，被「全队办事」接管后步行穿 Duskwood 狼群，1 小时死 9 次。
        # 接管后先给离队长 ≥1500 码、这一带 30 分钟内死过 ≥2 次的人读炉石，再让他们走
        try:
            lp = self.leader.st.get("pos")
            for f in got:
                if lp and f.map == 0 and dist(f.pos, (lp["x"], lp["y"])) >= 1500:
                    _fd = dist(f.pos, (lp["x"], lp["y"]))
                    _p545_hearth(f, self, lp, _fd)
                    # P622：13:48:38 P158 才等 169 秒的盗贼 / 牧师被「全队办事」接管，改成步行 3480 码。
                    # 离队长 ≥1500 码、仍在 P158 等待中的人，接管时先飞 / 炉石，不步行
                    _w = getattr(f, "_p622_wait", None)
                    if _w and time.time() - _w[1] < 30 and (f.st.get("life") or {}).get("state", "alive") == "alive" \
                            and not f.st.get("combat") and not f.st.get("flying"):
                        _fd2 = dist(f.pos, (lp["x"], lp["y"]))
                        if _fd2 >= 1500 and not (chase_fly(f, self, lp, _fd2) or _p545_hearth(f, self, lp, _fd2, force=True)):
                            log_every(f.a, "p622grab", 120, f"[P622] 全队办事接管时 {f.name} 还在 P158 等待（已等 {round(time.time() - _w[0])} 秒，"
                                                            f"离队长 {round(_fd2)} 码），飞行 / 炉石都用不了")
        except Exception as ex:   # noqa: BLE001
            log_every(self.leader.a, "p545g_err", 300, f"[P545] 接管时检查出错：{repr(ex)[:80]}")
        try:                                   # P924：全队办事（炉石等）接管时先让水里的人上岸
            _p924_ashore_first(self, got)
        except Exception as ex:   # noqa: BLE001
            log_every(self.leader.a, "p924g_err", 300, f"[P924] 接管时上岸出错：{repr(ex)[:80]}")
        return got

    def release(self, got):
        for f in self.followers:
            f.yield_now = False
            f.a._cancel = False
        for f in got:
            f.lock.release()
        self.hold = False

    # ---------- 长途赶路：队员跟随队长，队长跑图；有人进战斗就全体解除跟随一起打 ----------
    def _alive(self, x):
        return (x.st.get("life") or {}).get("state") == "alive"

    def _travel_attackers(self):
        return [(x, a) for x in self.members if self._alive(x)
                for a in x.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 30
                and not T.is_bad(a.get("id"))]

    def _follow_all(self):
        """每个活着的队员都对队长开服务器跟随。返回开成功的人。"""
        ld, out = self.leader, []
        for f in self.followers:
            if not self._alive(f):
                continue
            try:      # P966 D：复活虚弱期的人不被长途赶路点名跟随（23:03:35 被点名后追队死；队长只点名健康的人，凑齐后在医者处带上）
                if res_sick_left(f) > 0 or getattr(f, "_post_res", False):
                    continue
            except Exception:   # noqa: BLE001
                pass
            # 第 62 轮：07:16:46 牧师 Lesser Heal 读条 0.7 秒时被队长线程的 follow 打断（Linyeshone 线程 → a4），
            # 4 只怪围攻下自疗没放出来。读条中 / 战斗中 / 身边 40 码内有攻击者的人不开跟随；队长已死也不开
            if getattr(self, "_dive_hold", 0) > time.time():     # P433：潜水期间不开跟随
                continue
            if not self._alive(ld) or getattr(f, "_cast_busy", 0) > time.time() or getattr(f, "_fighting", False) \
                    or any((a.get("distance") or 99) <= 40 for a in f.st.get("attacker_details") or []):
                continue
            lid = next((e["id"] for e in f.look(limit=40) if e.get("name") == ld.name), None)
            if not lid:
                continue
            r = f.a.call("follow", target=lid)
            if not (isinstance(r, dict) and r.get("error")):
                f._following, f._follow_t = True, time.time()
                f.a._follow_watch = True
                out.append(f)
        return out

    def _unfollow_all(self):
        for f in self.followers:
            f.a._follow_watch = False
            if getattr(f, "_following", False):
                try:
                    f.a.call("stop_follow")
                except Exception:   # noqa: BLE001
                    pass
                f._following = False

    def _low_threat(self, att):
        """P167：长途赶路时 07:30–07:43 被 Kobold Tunneler / Young Forest Bear / Gray Forest Wolf（6–8 级）这类
        单只低等级怪打断 10 次，全队每次都停下解除跟随一起打，13 分钟只走了很短。
        只有同时满足才算低威胁：只有 1 只怪、等级已知且 ≤ 队伍最低 −3、不是精英 / 稀有、全员活着的人血量 ≥60%。"""
        try:
            if len({a.get("id") for _, a in att}) != 1:
                return None
            # P569：19:22 队长只看到 Oracle 一只就判「单只」，实际 Oracle + Netter 两只围着 Linyeshfive，22 秒后死。
            # 按全队各人 attacker_details 数攻击者，≥2 只（不同 id）就不算单只低威胁
            try:
                _ids569 = {d.get("id") for x in self.members if self._alive(x)
                           for d in (x.st.get("attacker_details") or []) if (d.get("distance") or 99) <= 40 and d.get("id")}
                if len(_ids569) >= 2:
                    log_every(self.leader.a, "p569_167", 30, f"[P569] [P167] 全队被 {len(_ids569)} 只怪打，不算单只低威胁，不拆队")
                    return None
            except Exception as ex:   # noqa: BLE001
                log_every(self.leader.a, "p569err", 300, f"[P569] 数攻击者出错：{repr(ex)[:80]}")
            a = att[0][1]
            if any((x.st.get("hp_pct") or 100) < 60 for x in self.members if self._alive(x)):
                return None
            ents = self.leader.look(limit=40)
            e = next((e for e in ents if e.get("id") == a.get("id")), None)
            lv = (e or {}).get("level") or a.get("level")
            if not lv or (e or {}).get("elite") or _strong_mob(self, a, ents):
                return None
            # P246：20:28 Riverpaw 营地里把「单只」当低威胁拆队，赶路的人穿营地被围、3 人死亡。80 码内敌对活怪 ≥5 只不拆队
            _crowd = [x for x in ents if x.get("kind", "creature") == "creature" and x.get("alive", True)
                      and x.get("reaction") == "hostile" and x.get("pos") and dist(self.leader.pos, x["pos"]) <= 80]
            if len(_crowd) >= 5:
                log_every(self.leader.a, "p246_crowd", 30,
                          f"[P246] 80 码内有 {len(_crowd)} 只敌对怪，{a.get('name')} 不算低威胁，不拆队")
                return None
            mn = _min_lvl(self)
            # P927：Dragonmaw Grunt/Scout（19–21 级）打队伍最低 23 级，差 2–3 级被 −3 门槛判成「不低威胁」，
            # 21:30–21:46 共 11 次全队停下；单只非精英、血量 ≥60%、周围怪 <5 时放宽到 −2
            if not mn or lv > mn - 2:
                return None
            if lv > mn - 3:
                log_every(self.leader.a, "p927", 30,
                          f"[P927] 单只低威胁怪 {a.get('name')}（{lv} 级，队伍最低 {mn} 级），{att[0][0].name} 自己打")
            return a
        except Exception:   # noqa: BLE001
            return None

    def _travel_skirmish(self, att, a):
        """P167：单只低威胁怪：被攻击的人和离他最近的 1 人（含队长）解除跟随去打，其余人继续跟随队长。"""
        victim = att[0][0]
        others = [m for m in self.members if self._alive(m) and m is not victim]
        helper = min(others, key=lambda m: dist(m.pos, victim.pos)) if others else None
        fighters = [victim] + ([helper] if helper is not None else [])
        for f in fighters:
            if f is not self.leader and getattr(f, "_following", False):
                f.a._follow_watch = False
                try:
                    f.a.call("stop_follow")
                except Exception:   # noqa: BLE001
                    pass
                f._following = False
        log_every(self.leader.a, "gatherfight167", 20,
                  f"[P167] 单只低威胁怪 {a.get('name')}，{len(fighters)} 人处理（{', '.join(f.name for f in fighters)}），"
                  f"其余继续赶路")
        ts = [threading.Thread(target=lambda m=m: m.fight(a["id"], timeout=45), daemon=True) for m in fighters]
        [t.start() for t in ts]
        [t.join(60) for t in ts]
        for m in fighters:
            m.loot_nearby(40)

    def _travel_fight(self, att):
        """有人进战斗：队长停下，全体解除跟随，一起打离得最近的那只。"""
        ld = self.leader
        # P190(A)：赶路遇到 ≥+8 级 / 稀有怪（12:58 Vultros）不停下来硬打，队长直接往反方向喊撤
        # P258：21:27 Duskwood 边 21 级 Rabid Dire Wolf（队伍最低 15–16 级，差 5–6 < 8）杀死队长，21:34 又杀一人；
        # 赶路时用更小的等级差 TRAVEL_FLEE_GAP（5）
        _fl = next(((x, a) for x, a in att if a.get("pos") and _flee_mob(self, a, TRAVEL_FLEE_GAP)), None)
        if _fl is not None:
            _a = _fl[1]
            _sp = _a["pos"]
            if isinstance(_sp, dict):
                _sp = (_sp["x"], _sp["y"], _sp.get("z", 0))
            _note_strong_alert(self, _sp, _a.get("name") or "")
            log_every(ld.a, "p190_travel", 20,
                      f"[P190] 赶路时 {_fl[0].name} 被 {_a.get('name')}（高级/稀有）打，不停下硬打，全队撤")
            _retreat_from(ld, self, _sp, f"赶路遇 {_a.get('name')}", d=100)
            return
        low = self._low_threat(att)
        if low is not None:
            self._travel_skirmish(att, low)
            return
        # P309：05:36 Riverpaw 营地 80 码内 34 只敌对怪，仍「停下来战斗」，90 秒后三人死亡。
        # 80 码内敌对活怪 ≥10 只：不先打，直接记危险点并全队撤（P168 只数「正在打我们的」怪，营地里数不够）
        try:
            _ents309 = ld.look(limit=80)
            _crowd = [e["pos"] for e in _ents309 if e.get("kind", "creature") == "creature"
                      and e.get("alive", True) and e.get("reaction") == "hostile" and e.get("pos")
                      and dist(ld.pos, e["pos"]) <= 80]
        except Exception:   # noqa: BLE001
            _ents309, _crowd = [], []
        if len(_crowd) >= 10:
            # 用户 2026-11-24「遇到可以打得过的怪就要打，19 级的怪应该就能打得过」：80 码内怪多不等于打不过——
            # 07:29 / 07:41 去灯塔的两趟都因为「80 码内 10 只」全队撤，撤退点又走不到，一趟团灭、一趟 8 分钟没到。
            # 现在只按真正在打我们的怪 + 它们会带过来的怪（power.pack）评估战力，打得过就停下打，打不过才撤
            try:
                import power as _PW
                _plv = _PW.party_level(self)
                _mobs, _seen = [], set()
                for _x, _a in att:
                    _e = next((e for e in _ents309 if e.get("id") == _a.get("id")), None) or _a
                    for o in _PW.pack(ld, self, _e, _ents309):
                        if o.get("id") not in _seen:
                            _seen.add(o.get("id"))
                            _mobs.append(o)
                _need = sum(_PW.mob_power(o, _plv) for o in _mobs) * (1 + _PW.PACK_EXTRA * (len(_mobs) - 1)) * _PW.MARGIN
                _pres = [x for x in self.members if (x.st.get("life") or {}).get("state", "alive") == "alive"
                         and x.st.get("pos") and x.map == ld.map      # P968：不同图的队员不算在场
                         and dist(ld.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) <= _PW.PRESENT_R]
                _have = sum(_PW.member_power(x, _plv) for x in _pres) * (_PW.HEAL_MULT if _PW._healer_ok(_pres) else 1.0)
                _strong = any(_strong_mob(self, o) for o in _mobs)
            except Exception as ex:   # noqa: BLE001
                log_every(ld.a, "p309pw", 300, f"[P309] 战力评估出错：{repr(ex)[:80]}")
                _mobs, _need, _have, _strong = [], 1e9, 0, True
            if _mobs and not _strong and _have >= _need:
                log_every(ld.a, "p309_fight", 30,
                          f"[P309] 80 码内有 {len(_crowd)} 只敌对怪，但真正打过来的 {len(_mobs)} 只战力 {_need:.1f}，"
                          f"在场 {len(_pres)} 人 {_have:.1f}，打得过，停下来打")
                _crowd = []
        if len(_crowd) >= 10:
            _cc = (sum(p[0] for p in _crowd) / len(_crowd), sum(p[1] for p in _crowd) / len(_crowd), ld.pos[2])
            try:
                _note_strong_alert(self, _cc, "敌对怪群")
            except Exception:   # noqa: BLE001
                pass
            log_every(ld.a, "p309_travel_crowd", 30,
                      f"[P309] 长途赶路时 80 码内有 {len(_crowd)} 只敌对怪，打过来的怪群战力 {_need:.1f} 超过在场 {_have:.1f}"
                      f"{'（有高级/稀有怪）' if _strong else ''}，不停下硬打，记危险点，全队撤")
            _retreat_from(ld, self, _cc, f"赶路遇 {len(_crowd)} 只怪群", d=100)
            return
        # P314：08:15–08:22 Riverpaw 营地方框内怪只有 2–5 只，P309 数量门槛没触发，「停下来战斗/协助」后 3 人次死亡。
        # 人在营地危险区（CAMP_ZONES）内且 30 分钟内这一带已有人死过：不按怪数判断，不停下硬打，全队撤出方框
        try:
            _hot314 = _camp_hot_long(ld.map, ld.pos)      # P573：30 分钟内没死人但 3 小时内死 ≥2 人的圈也算热点
        except Exception:   # noqa: BLE001
            _hot314 = 0
        if _hot314 and _p665_single_go(ld, self):     # P665：队长只被 1 只能打的怪缠住，不全队撤，落到下面「停下来一起打」
            _hot314 = 0
        if _hot314:
            _ap = [a.get("pos") for _x, a in att if a.get("pos")]
            _ap = [(p["x"], p["y"], p.get("z", 0)) if isinstance(p, dict) else p for p in _ap]
            _c314 = ((sum(p[0] for p in _ap) / len(_ap), sum(p[1] for p in _ap) / len(_ap), ld.pos[2])
                     if _ap else (ld.pos[0] + 1, ld.pos[1], ld.pos[2]))
            try:
                _note_strong_alert(self, _c314, "营地危险区")
            except Exception:   # noqa: BLE001
                pass
            log_every(ld.a, "p314_travel_camp", 30,
                      f"[P314][P573] 队长在营地危险区内（此处 170 码 30 分钟 / 3 小时内已死 {_hot314} 人次），被攻击也不停下硬打，全队撤出")
            _retreat_from(ld, self, _c314, "赶路遇营地危险区", d=100)
            return
        # P168(c)：08:36 Murloc 营地里 5 人同秒「赶路时被攻击，停下来战斗」，3 分钟 8 死。
        # 同时围上来的敌人 ≥5 只、或已有 ≥2 人倒地：不解除跟随硬打，队长往远离怪群重心的方向喊撤
        _foes = {a.get("id") for _x, a in att}
        _down = [x for x in self.members if not self._alive(x)]
        if len(_foes) >= 5 or (len(_foes) >= 3 and len(_down) >= 2):
            try:
                _hs = [e["pos"] for e in ld.look(limit=60) if e.get("kind", "creature") == "creature"
                       and e.get("alive", True) and e.get("reaction") == "hostile" and e.get("pos")
                       and dist(ld.pos, e["pos"]) <= 40]
                _c = (sum(p[0] for p in _hs) / len(_hs), sum(p[1] for p in _hs) / len(_hs)) if _hs else None
            except Exception:   # noqa: BLE001
                _c = None
            if _c is not None:
                log_every(ld.a, "p168_travel_retreat", 30,
                          f"[P168] 长途赶路遇 {len(_foes)} 只怪围攻（{len(_down)} 人倒地），不硬打，全队撤")
                _retreat_from(ld, self, _c, f"赶路遇 {len(_foes)} 只怪", d=60)
                return
        self._unfollow_all()
        try:
            x, y, z = ld.pos
            ld.a.call("move_to", x=x, y=y, z=z)          # 队长原地站住，别把怪拖着走
        except Exception:   # noqa: BLE001
            pass
        x, a = min(att, key=lambda xa: xa[1].get("distance") or 99)
        log_every(ld.a, "gatherfight", 20,
                  f"[队长] 长途赶路：{x.name} 被 {a.get('name')} 攻击，全体解除跟随，一起打")
        # P160：赶路遇怪时战士先开怪，其余人晚 2.5 秒再加入（06:12:28 全队同时开打，战士 06:12:50 才拉回仇恨，
        # 圣骑士队长 5 秒掉 40% 血；06:08 法师远程先拉怪）。只在战士活着且离目标 <40 码时延迟
        tank = next((m for m in self.members if self._alive(m) and m.cls == "warrior"), None)
        hurt = any((x.st.get("hp_pct") or 100) < 40 for x in self.members if self._alive(x))
        if hurt:
            tank = None                                  # 有人血量 <40%：不等，全员马上打

        def _go(m, delay):
            if delay:
                time.sleep(delay)
            m.fight(a["id"], timeout=45)
        fs = [threading.Thread(target=_go, args=(m, 0 if (tank is None or m is tank) else 2.5), daemon=True)
              for m in self.members if self._alive(m)]
        [t.start() for t in fs]
        [t.join(60) for t in fs]
        for m in self.members:
            m.loot_nearby(40)

    def _trip_aborted(self, t0):
        """P489：t0 之后队长喊过「全队撤」（_retreat_from 记下 party._trip_abort）就取消在途的行程。
        00:19 「全队去 Captain Grayson 接」在 P314 撤出、标危险区后没取消，队长单走进框死亡。"""
        ab = getattr(self, "_trip_abort", None)
        # 用户 2026-11-28「为啥是走过去，没飞行点？」：19:13 赤脊山的一次拦路（P441，2 只）记下的取消，到 19:33–19:48
        # 还在把艾尔文森林去 Dungar Longdrink 的行程一趟趟取消（t0 是长途行程最初的出发时间）。撤退只管当下：超过
        # TRIP_ABORT_TTL 秒的取消记录不再生效
        return bool(ab and ab[0] >= t0 and time.time() - ab[0] <= TRIP_ABORT_TTL)

    def _travel_breath(self):
        """P114：长途赶路循环（集合、等人、跟随出发）一次最长 15 分钟，期间不走 common_tick 的防溺水。
        15:39–15:42 A 打完 Murloc 后队长停在 (-9301,1123,-19) 水下，队员走到他身边、出发 5 秒后三人溺水。
        有人在游泳就跑一遍 breath_guard；有人要上岸时全体解除跟随，等 3 秒再继续。"""
        # P367 重开：不在游泳时也要调 breath_guard（它不游泳时直接清零累计游泳计时 _swim_tot0 并返回 False）。
        # 赶路循环不走 common_tick，原来只在 swimming 时才调，上岸后的清零从来没跑，计时残留，
        # 17:37 四人刚下水就报「游泳 145–158 秒」，触发「2 次下水放弃跟随赶路」
        sw = [x for x in self.members if self._alive(x) and T.breath_guard(x, x.st)]
        # P753：00:45 五人跟随赶路从 Lake Everstill 下水，同时游 29–48 秒、「2 次下水」要 60+ 秒才凑够，Linyeshfive 溺水。
        # 任何人累计游泳（breath_guard 的 _swim_tot0）≥8 秒就先全员解除跟随（跟随会把人拽回水里）；
        # 队长或任何人在水里累计 ≥15 秒（连续，上岸清零）直接记满 2 次，调用方放弃这趟跟随赶路
        try:
            _now753 = time.time()
            # 用户 2026-12-02 第 1 条：没有呼吸条 = 浮在水面满氧，不按游泳时长拆跟随（T.BREATH_TRUST 关掉恢复旧判断）
            _w753 = [x for x in self.members if self._alive(x) and (x.st or {}).get("swimming")
                     and getattr(x, "_swim_tot0", None)
                     and not (getattr(T, "BREATH_TRUST", False) and T._breath_pct(x.st or {}) is None)]
            _age753 = max([_now753 - x._swim_tot0[0] for x in _w753] or [0])
            if not sw and _w753 and _age753 >= 8:
                sw = _w753
                log_every(self.leader.a, "p753a", 30,
                          f"[P753] {', '.join(x.name for x in _w753)} 累计游泳 {round(_age753)} 秒，全员解除跟随先上岸")
            if sw and _age753 >= 15:
                self._travel_swim_n = max(getattr(self, "_travel_swim_n", 0), 1)   # 下面 +1 后 ≥2 → 放弃
                log_every(self.leader.a, "p753b", 30,
                          f"[P753] 水里累计游泳 {round(_age753)} 秒 ≥15，放弃这趟跟随赶路（不等凑够 2 次下水）")
        except Exception as ex753:   # noqa: BLE001
            log_every(self.leader.a, "p753err", 600, f"[P753] 游泳计时出错：{repr(ex753)[:80]}")
        if not sw:
            return False
        self._unfollow_all()
        n = getattr(self, "_travel_swim_n", 0) + 1
        self._travel_swim_n = n
        log_every(self.leader.a, "travelbreath", 30,
                  f"[队长] 长途赶路：{', '.join(x.name for x in sw)} 在水里（第 {n} 次），解除跟随先上岸")
        time.sleep(3)
        return True

    def _follow_travel(self, pos):
        """队员先跟随队长，队长再跑图；路上任何人被打就停下全体解除跟随打完，再重新跟随出发。
        跟随断了（有人离队长超过 45 码）就先把他叫回来。连续两次队长走不动，交回 gather 各自直接走。"""
        ld = self.leader
        deadline = time.time() + min(900, dist(ld.pos, pos) / 5 + 120)
        t_cap = time.time() + 1800                   # P129：每场战斗续 60 秒，总共最多 30 分钟
        stalls = 0
        self._travel_swim_n = 0
        t_start, p_start, hearth_tried = time.time(), ld.pos, False
        while time.time() < deadline and not self.stop and dist(ld.pos, pos) > 60:
            if self._trip_aborted(t_start):          # P489：赶路途中全队撤退过，取消这趟
                self._unfollow_all()
                return False
            for x in self.members:
                x.status()
            if not self._alive(ld):
                # P163：06:12:59 队长阵亡后残余队员仍按原路线赶路，06:15:25 战士和潜行者死在同一点 (-9943,580)。
                # 队长倒下就取消这趟赶路，原地不动（不让 gather 的各自直走接着走）
                log_every(ld.a, "travelleaderdead", 60, "[队长] 长途赶路：队长阵亡，取消这趟赶路，原地等")
                self._unfollow_all()
                return False
            if self._travel_breath():
                # P162：06:25–06:29 队长游了 78–244 秒，原来要 4 次下水才放弃；2 次下水就放弃
                if self._travel_swim_n >= 2:
                    log(ld.a, f"[队长] 长途赶路：这条路 {self._travel_swim_n} 次下水，放弃这趟跟随赶路")
                    return False
                continue
            # P162 第 3 条：赶路 ≥5 分钟、前进不到 100 码、离目的地还 >1000 码：按慢 5 倍试飞行 / 炉石
            # （06:21 出发 06:39 才用炉石，晚了 18 分钟，少走 1124 码）。每趟最多试一次
            if not hearth_tried and time.time() - t_start >= 300 and dist(ld.pos, pos) > 1000 \
                    and dist(p_start, ld.pos) < 100 and not getattr(self, "_hearthing", False):
                hearth_tried = True
                log(ld.a, f"[赶路太慢] 长途赶路 {round((time.time() - t_start) / 60)} 分钟只前进 "
                          f"{round(dist(p_start, ld.pos))} 码，还剩 {round(dist(ld.pos, pos))} 码，试飞行 / 炉石")
                self._hearthing = True
                self._walk_slow = 5.0
                try:
                    done = bool(maybe_hearth(ld, self, list(pos)))
                except Exception as ex:   # noqa: BLE001
                    log(ld.a, f"[赶路太慢] 炉石出错：{repr(ex)[:100]}")
                    done = False
                finally:
                    self._walk_slow = 1.0
                    self._hearthing = False
                    self.hold = True
                if done:
                    for x in self.members:
                        x.status()
                    return True
                continue
            att = self._travel_attackers()
            if att:
                self._travel_fight(att)
                # P129 第 2 条：18:36–18:42 B 路上打了 6 场，1738 码的 468 秒时限 18:42 到期，之后各走各的。
                # 时限按「每场战斗 60 秒」续
                deadline = min(t_cap, deadline + 60)
                continue
            lp = ld.pos
            lag = [x for x in self.followers if self._alive(x) and dist(x.pos, lp) > 40]
            try:      # P762：追队飞行落地后在落地点留守（路线下水）的落后者，队长不叫他「走到我身边」（那条路要下水），留守超时后自然回到 lag
                _h762 = [x for x in lag if _p762_hold_active(x)]
                if _h762:
                    log_every(ld.a, "p762lead", 120, f"[P762] {'、'.join(x.name for x in _h762)} 落地后路线下水、在落地点留守，队长不叫他们走到我身边")
                    lag = [x for x in lag if x not in _h762]
            except Exception as ex762:   # noqa: BLE001
                log_every(ld.a, "p762lerr", 300, f"[P762] 队长侧留守检查出错：{repr(ex762)[:100]}")
            # P530（用户 2026-11-25「按 P530 修」）：20:14–20:44 四人在湖畔镇等卡在暴风城门外的法师 30 分钟、0 战斗。
            # 同一个人落后 >400 码累计等过 5 分钟，就不再等他（他自己追队飞行 / 炉石），队长照常出发
            _ls = self.__dict__.setdefault("_lag_since", {})
            for x in self.followers:
                if x in lag and dist(x.pos, lp) > 400:
                    _ls.setdefault(x.name, time.time())
                else:
                    _ls.pop(x.name, None)
            _gone = [x for x in lag if time.time() - _ls.get(x.name, time.time()) > LAG_WAIT_MAX]
            try:     # P799：没有飞行 / 炉石出口的落后者不点名「不再等」（13:01 Linyeshtwo 药水 0、无出口被放行后步行 22 秒死），留在 lag 里由队长来接
                _noexit = [x for x in _gone if not _p799_has_exit(x, self, (lp[0], lp[1]), dist(x.pos, lp))]
                if _noexit:
                    log_every(ld.a, "p799lag", 300, f"[P799] {'、'.join(f'{x.name}（{round(dist(x.pos, lp))} 码）' for x in _noexit)} "
                                                    f"等满 {LAG_WAIT_MAX // 60} 分钟但没有飞行 / 炉石出口，不点名「不再等」，队长回头接")
                    _gone = [x for x in _gone if x not in _noexit]
            except Exception as ex799:   # noqa: BLE001
                log_every(ld.a, "p799lagerr", 300, f"[P799] 队长点名前检查出口出错：{repr(ex799)[:80]}")
            if _gone:
                # P693：队长点名「不再等」后，被点名的队员在 P493 / P494 / P440 立刻放行（见 _p693_released），不再各按各的上限等
                for x in _gone:
                    self.__dict__.setdefault("_p530_gone", {})[x.name] = time.time()
                log_every(ld.a, "p530lag", 300, f"[P530] {'、'.join(f'{x.name}（{round(dist(x.pos, lp))} 码）' for x in _gone)} "
                                                f"已经等了 {LAG_WAIT_MAX // 60} 分钟以上，不再等，让他自己飞行 / 炉石追，队长照常出发")
                lag = [x for x in lag if x not in _gone]
            if lag:                                      # 太远开不了跟随：先走到队长身边
                sick = [x for x in lag if (res_sick_left(x) > 0 or getattr(x, "_post_res", False))
                        and dist(x.pos, lp) <= PICKUP_MAX_D]   # P319：>PICKUP_MAX_D 不回头接（和 gather 里同一条规则，原来两处矛盾）
                if sick:
                    # P134 第 5 条：19:57:22 复活虚弱的牧师离队长 104 码，被叫去一个人追队，路上被 Defias 打死。
                    # 刚复活 / 复活虚弱的队员落在后面时队长走过去接，不让他一个人穿过怪区
                    x = max(sick, key=lambda x: dist(x.pos, lp))
                    log_every(ld.a, "gathersick", 60,
                              f"[队长] 长途赶路：{x.name} 复活虚弱、离我 {round(dist(x.pos, lp))} 码，我先走过去接他")
                    self._unfollow_all()
                    goto(ld.a, *x.pos, tol=10, timeout=min(120, dist(x.pos, lp) / 6 + 30), max_legs=10)
                    ld.status()
                    if dist(ld.pos, x.pos) > 40:
                        return False
                    continue
                log_every(ld.a, "gatherwait", 60,
                          f"[队长] 长途赶路：{', '.join(f'{x.name}（离我 {round(dist(x.pos, lp))} 码）' for x in lag)}"
                          f" 离得太远，先走到我身边再跟随出发")
                self._unfollow_all()
                far_d = max(dist(x.pos, lp) for x in lag)
                wait_s = min(600, far_d / 6 + 45)            # 按距离给时间（跑速约 7 码/秒），队长原地等
                ts = [threading.Thread(target=goto, args=(x.a, *lp),
                                       kwargs={"tol": 8, "timeout": wait_s, "max_legs": 30},
                                       daemon=True) for x in lag]
                [t.start() for t in ts]
                # P759：原来 [t.join(wait_s + 15)] 阻塞队长线程 60 秒以上，期间不查 _travel_attackers()，
                # 队长站着被围攻 7 秒死、无日志。改成每 1.5 秒轮询，有人被打 / 需要换气就取消落后者的跑图，回循环开头走 _travel_fight
                _p759_hit, _p759_t0 = False, time.time()
                try:
                    while any(t.is_alive() for t in ts) and not self.stop and time.time() - _p759_t0 < wait_s + 15:
                        for t in ts:
                            t.join(1.5 / len(ts))
                        for x in self.members:
                            x.status()
                        _att = self._travel_attackers()
                        if _att or any([T.breath_guard(x, x.st) for x in self.members if self._alive(x)]):
                            _p759_hit = True
                            _who = "、".join(f"{x.name}（hp {x.st.get('hp_pct')}%）" for x, _a in _att[:3]) or "有人要换气"
                            log_every(ld.a, "p759", 30,
                                      f"[P759] 等落后者 {round(time.time() - _p759_t0)} 秒（wait_s {round(wait_s)}）时 "
                                      f"{_who} 被攻击，取消等待，回去一起打")
                            break
                except Exception as ex:   # noqa: BLE001
                    log_every(ld.a, "p759err", 60, f"[P759] 等落后者轮询出错：{repr(ex)[:100]}")
                if _p759_hit:
                    for x in lag:
                        x.a._cancel = True               # 打断落后者的 goto（_walk 每 1.2 秒检查一次）
                    [t.join(3) for t in ts]
                    for x in lag:
                        x.a._cancel = False
                    for x in self.members:
                        x.status()
                    continue
                for x in lag:
                    x.status()
                if all(dist(x.pos, lp) > 40 for x in lag):
                    return False                         # 跟不上（卡住）：交回 gather 各自直接走
                continue
            try:     # P951：队员复活虚弱未满（剩 ≥60 秒）且 hp<70% 时先等她，最多 120 秒；只在队伍最低 <27 级时生效
                _lv951 = min((x.level or 99) for x in self.members if self._alive(x))
                _sk951 = [x for x in self.followers if self._alive(x) and res_sick_left(x) >= 60 and (x.st.get("hp_pct") or 100) < 70]
                _t951 = self.__dict__.setdefault("_p951_t0", 0)
                if _sk951 and _lv951 < 27:
                    if not _t951 or time.time() - _t951 > 600:
                        _t951 = self._p951_t0 = time.time()
                    if time.time() - _t951 < 120:
                        log_every(ld.a, "p951wait", 30, f"[P951] {'、'.join(x.name for x in _sk951)} 复活虚弱未满且 hp<70%，"
                                                        f"先等她（已等 {round(time.time() - _t951)} 秒，最多 120 秒），不带她长途出发")
                        time.sleep(2)
                        continue
                elif not _sk951:
                    self._p951_t0 = 0
            except Exception as ex951:   # noqa: BLE001
                log_every(ld.a, "p951err", 300, f"[P951] 等虚弱队员出错：{repr(ex951)[:80]}")
            got = self._follow_all()
            log_every(ld.a, "followtravel", 120,
                      f"[队长] 长途赶路：{', '.join(f.name for f in got) or '没人'} 跟随我，"
                      f"出发（剩 {round(dist(ld.pos, pos))} 码）")
            time.sleep(0.6)                              # 等跟随生效再起步
            before = ld.pos
            ld.a._cancel = False
            th = threading.Thread(target=_lib.goto, args=(ld.a, *pos),
                                  kwargs={"tol": 10, "timeout": max(30, deadline - time.time())}, daemon=True)
            th.start()
            broke = False
            while th.is_alive() and not self.stop:
                th.join(1.5)
                for x in self.members:
                    x.status()
                if self._travel_attackers() or any([T.breath_guard(x, x.st)    # P367：不游泳也调，清零累计计时
                                                    for x in self.members if self._alive(x)]):
                    break                                # 下一轮开头统一处理：停下、解除跟随、一起打 / 上岸
                lp = ld.pos
                if any(self._alive(x) and dist(x.pos, lp) > 45 for x in self.followers):
                    broke = True                         # 跟随断了：停下把人叫回来
                    break
            if th.is_alive():
                ld.a._cancel = True                      # 打断队长的跑图（_walk 每 1.2 秒检查一次）
                th.join(10)
                ld.a._cancel = False
            ld.status()
            if broke:
                self._unfollow_all()
            if dist(before, ld.pos) < 5 and not self._travel_attackers():
                stalls += 1
                if stalls >= 2:
                    return False                         # 队长走不动：交回 gather 各自直接走
            else:
                stalls = 0
        return True

    def gather(self, pos, tol=5):
        """Everyone walks to pos in parallel.
        长途（>150 码）：队员跟随队长、队长跑图，有人进战斗就全体解除跟随一起打（_follow_travel）。
        原 P31 是队长分段走、每段等全队跟到 30 码内再走，
        不再各走各的拉开 40–50 码（B 队 route_step 46 两次团灭）。"""
        ld = self.leader
        try:
            far = self.hold and len(self.members) > 1 and pos and dist(ld.pos, pos) > 150
        except Exception:   # noqa: BLE001
            far = False
        # P438：15:21 从铁炉堡一侧直接步行 3930 码去暴风城一侧，穿进 Searing Gorge（47–48 级）死 3 人。
        # 暴风城一侧 ↔ 铁炉堡一侧之间的长途不步行（要坐地铁 / 飞行）：地铁推迟、被停用或失败时，原地等而不是直走
        try:
            import tram as _tram_g
            if far and _tram_g.TRAM_ENABLED and ld.map == 0 and dist(ld.pos, pos) > 1500:
                _s1, _s2 = _tram_g.side(ld.pos), _tram_g.side(pos)
                if _s1 and _s2 and _s1 != _s2:
                    log_every(ld.a, "p438xside", 300, f"[P438] 目的地在{'暴风城' if _s2 == 'SW' else '铁炉堡'}一侧"
                              f"（{round(dist(ld.pos, pos))} 码），不步行跨山，等地铁 / 飞行")
                    time.sleep(5)
                    return
        except Exception:   # noqa: BLE001
            pass
        if far:
            # P346：≥2 名队员是死亡 / 灵魂时队长不下长途行程（14:59–15:06 对同一路线重试 8 次，三人灵魂 25 分钟）。
            # 原地等他们去灵魂医者复活，最多等 GHOST_WAIT_S 秒，期间有人进战斗就交回正常流程
            try:
                _gh = [f for f in self.followers if (f.st.get("life") or {}).get("state") in ("dead", "ghost", "spirit")]
                if len(_gh) >= 2:
                    _t0 = time.time()
                    log_every(ld.a, "p346wait", 120, f"[P346] {'/'.join(f.name for f in _gh)} 是死亡/灵魂，队长不出发长途行程，"
                                                     f"原地等他们复活（最多 {GHOST_WAIT_S} 秒）")
                    while time.time() - _t0 < GHOST_WAIT_S:
                        time.sleep(5)
                        ld.status()
                        if (ld.st.get("combat") or getattr(self, "_retreat", None) and time.time() < self._retreat[0]
                                or (ld.st.get("life") or {}).get("state") not in (None, "alive")):
                            break
                        if len([f for f in self.followers
                                if (f.st.get("life") or {}).get("state") in ("dead", "ghost", "spirit")]) < 2:
                            break
            except Exception as ex:   # noqa: BLE001
                log_every(ld.a, "p346err", 300, f"[P346] 等灵魂出错：{repr(ex)[:80]}")
            # P51 重开：有队员离队长 >400 码时不开始新的长途行程，队长先回头接他（每人 10 分钟最多一次，
            # 接不到就照常出发）。B 只有两个人，法师掉队 424–1039 码时等于半个队伍没在打
            try:
                _sp = getattr(self, "_stuck_pick", {})          # P68：困住的队员不管多远都回头接
                lost = [f for f in self.followers if f.st.get("pos")
                        and (dist(ld.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 400
                             or time.time() - _sp.get(f.name, 0) < 900)]
            except Exception:   # noqa: BLE001
                lost = []
            pick = self.__dict__.setdefault("_pickup_t", {})
            try:       # P679：回头接人期间全队被 grab_followers 冻住（P158 的 240 秒不在数），先接最近的一个，其余留给队员自己追
                lost.sort(key=lambda _f: dist(ld.pos, (_f.st["pos"]["x"], _f.st["pos"]["y"])))
            except Exception:   # noqa: BLE001
                pass
            _n679 = 0
            for f in lost:
                if time.time() - pick.get(f.name, 0) < 600:
                    continue
                _noexit799 = False
                try:   # P679：一次行程只回头接一个，且 >600 码的不接（困住的除外），其余队员自己追
                    _d679 = dist(ld.pos, (f.st["pos"]["x"], f.st["pos"]["y"]))
                    # P799：没有飞行 / 炉石出口的人（≤P767_FETCH_MAX 码）不适用「>600 码不回头接」：他自己追只能步行穿怪
                    if _d679 > 600 and _d679 <= P767_FETCH_MAX:
                        _noexit799 = not _p799_has_exit(f, self, (ld.pos[0], ld.pos[1]), _d679)
                        if _noexit799:
                            log_every(ld.a, f"p799pick:{f.name}", 120, f"[P799] {f.name} 离队长 {round(_d679)} 码、没有飞行 / 炉石出口，P679 不跳过，回头接他")
                    if _n679 >= 1 or (_d679 > 600 and not _noexit799 and time.time() - _sp.get(f.name, 0) >= 900):
                        log_every(ld.a, f"p679skip:{f.name}", 120, f"[P679] {f.name} 离队长 {round(_d679)} 码，"
                                  f"{'本趟已回头接过一个' if _n679 >= 1 else '>600 码不回头接'}，让他自己追")
                        continue
                except Exception:   # noqa: BLE001
                    pass
                # 用户 2026-11-25「改成潜行者自己潜行出来汇合」：13:53 Linyeshthree 在灯塔边（北岸 Murloc 营旁，今天团灭 3 次）
                # 等接，队长带全队回头往营地走。会潜行的盗贼（没被困住）自己潜行出来，队长不回头
                if _can_sneak(f) and time.time() - _sp.get(f.name, 0) >= 900:
                    log_every(ld.a, f"sneakpick:{f.name}", 300, f"{f.name} 离队长 "
                              f"{round(dist(ld.pos, (f.st['pos']['x'], f.st['pos']['y'])))} 码，是盗贼，让他自己潜行过来，队长不回头接")
                    continue
                pick[f.name] = time.time()
                fp = f.st["pos"]
                # P282：23:46–23:54 路线 177（2000+ 码）下队员在 Elwynn 侧离队长 1650–1935 码，队长反复「先回头接他」
                # 往危险路线走、13 分钟没离开 Westfall。>1500 码不回头接（队员自己飞行 / 炉石追队，P280 / P274），照常出发
                if dist(ld.pos, (fp["x"], fp["y"])) > PICKUP_MAX_D and time.time() - _sp.get(f.name, 0) >= 900 \
                        and not (dist(ld.pos, (fp["x"], fp["y"])) <= P767_FETCH_MAX and _noexit799):   # P799：无出口的人 ≤2200 码仍接
                    log(ld.a, f"{f.name} 离队长 {round(dist(ld.pos, (fp['x'], fp['y'])))} 码，太远不回头接"
                              f"（>{PICKUP_MAX_D}），让他自己飞行 / 炉石追，队长照常出发")
                    continue
                log(ld.a, f"{f.name} 离队长 {round(dist(ld.pos, (fp['x'], fp['y'])))} 码，先回头接他再出发")
                _d678 = dist(ld.pos, (fp["x"], fp["y"]))
                _n679 += 1
                try:   # P679：goto 的 timeout 是每段的，实测一人走 534 秒。放线程里，90 秒没近 100 码就取消，最长 180 秒
                    _t679 = threading.Thread(target=lambda: goto(ld.a, fp["x"], fp["y"], fp["z"], tol=20, timeout=240), daemon=True)
                    _s679 = time.time()
                    _t679.start()
                    while _t679.is_alive() and time.time() - _s679 < 180:
                        _t679.join(5)
                        if _t679.is_alive() and time.time() - _s679 >= 90:
                            ld.status()
                            _fn = f.st.get("pos") or fp
                            if _d678 - dist(ld.pos, (_fn["x"], _fn["y"])) < 100:
                                log(ld.a, f"[P679] 回头接 {f.name} 90 秒没近 100 码（{round(_d678)} → "
                                          f"{round(dist(ld.pos, (_fn['x'], _fn['y'])))}），放弃")
                                break
                    if _t679.is_alive():
                        ld.a._cancel = True
                        _t679.join(10)
                        ld.a._cancel = False
                        log_every(ld.a, "p679cut", 60, f"[P679] 回头接 {f.name} 超时（{round(time.time() - _s679)} 秒），取消，照常出发")
                except Exception as ex679:   # noqa: BLE001
                    ld.a._cancel = False
                    log_every(ld.a, "p679err", 300, f"[P679] 回头接人出错：{repr(ex679)[:80]}")
                ld.status()
                try:       # P678：记下回头接人前后的距离，复查「先回头接他」有没有真往回走
                    _fp2 = f.st.get("pos") or fp
                    log(ld.a, f"[P678] 回头接 {f.name}：队长 {[round(v) for v in ld.pos[:2]]}，他 "
                              f"{[round(_fp2['x']), round(_fp2['y'])]}，距离 {round(_d678)} → "
                              f"{round(dist(ld.pos, (_fp2['x'], _fp2['y'])))} 码")
                except Exception:   # noqa: BLE001
                    pass
            # P556：跟随赶路（_follow_travel）和下面的各自直走原来都不查路线穿不穿湖框；穿湖的行程不出发，
            # 交回调用方换目标（同 _route_hazard 的统一检查，只看湖框，营地按战力另判）
            try:
                _hz556 = _route_hazard(ld, pos, ignore_camps=True)
                if _hz556 and "湖框" in _hz556:
                    log_every(ld.a, "p556ft", 120, f"[P556] 全队去 {[round(v) for v in pos[:2]]} 的路线穿湖框（{_hz556}），这趟不出发")
                    return
            except Exception as ex556:   # noqa: BLE001
                log_every(ld.a, "p556fterr", 600, f"[P556] 行程路线查湖出错：{repr(ex556)[:80]}")
            _g489 = time.time()
            try:
                self._follow_travel(pos)
            finally:
                self._unfollow_all()
            if not self._alive(ld):
                return                                   # P163：队长阵亡，残余队员不各自直走去目的地
            if self._trip_aborted(_g489):                # P489：撤退后不交回「各自直走」，原目的地不再单走
                log(ld.a, f"[P489] 赶路途中全队撤退过（{self._trip_abort[1]}），取消这趟行程，不各自直走去 {[round(v) for v in pos[:2]]}")
                return
        ts = [threading.Thread(target=_goto_then_ashore, args=(m, pos, tol),    # P616：goto 因水里停下后继续上岸到出水
                               daemon=True) for m in self.members
              if (m.st.get("life") or {}).get("state", "alive") == "alive"]    # P76：灵魂不跟着全队走
        [t.start() for t in ts]
        deadline = time.time() + 150             # never wait forever for a stuck member
        for t in ts:
            t.join(max(0, deadline - time.time()))

    def _p590_route_risk(self, npc_name, pos):
        """P590：队长现在位置 → pos 的直线上，30 码内有比队伍最高等级高 5 级以上的怪、或 150 码内有 2 小时内死亡点，
        返回原因文字，否则 None。≤300 码的近距离行程不查（和 _order_turnin_blocked 一致）。"""
        ld = self.leader
        if not pos or ld.map != 0:
            return None
        ld.status()
        a = tuple(ld.pos[:2])
        d = dist(a, pos)
        if d <= 300:
            return None
        try:      # 用户 2026-12-01「按建议全部处理」：11-30 22:54 / 23:50 从湿地去暴风城接死亡矿井任务，直线穿灼热峡谷 45–48 级怪被拒，
            # 两次都没接到；实际该走铁炉堡地铁。坐地铁划算（tram.worth）时只查到本侧地铁口这一段
            import tram as _tram590
            _tw = _tram590.worth(a, pos)
            if _tw and time.time() > getattr(self, "_tram_park", 0):
                pos = tuple(_tw[1][:2])
                d = dist(a, pos)
                if d <= 300:
                    return None
        except Exception:   # noqa: BLE001
            pass
        hi = _line_high(ld, self, a, pos, above=5)
        if hi:
            try:      # P749：记下挡路怪的等级，group_pickup_fit 据此把任务封到队伍最低等级 ≥ 怪等级 −2
                import re as _re749
                self._p749_lvl = (npc_name, int(_re749.search(r"有 (\d+) 级怪", hi[1]).group(1)), time.time())
            except Exception:   # noqa: BLE001
                pass
            return f"经过 {[round(v) for v in hi[0][:2]]}（{hi[1]}）"
        try:      # P846：路线沿线精英簇（Mo'grosh 营 19–20 级 Rank1 vs 队伍 22–24 级，_line_high 只比等级看不见）
            _el846 = _line_elite_pack(ld, self, a, pos)
            if _el846:
                log_every(ld.a, f"p846:{npc_name}", 600,
                          f"[P846] 去 {npc_name} 的路线经过 {[round(v) for v in _el846[0][:2]]}（{_el846[1]}），这趟不走，30 分钟后重判")
                return f"经过 {[round(v) for v in _el846[0][:2]]}（{_el846[1]}）"
        except Exception as ex846:   # noqa: BLE001
            log_every(ld.a, "p846err", 600, f"[P846] 路线精英簇检查出错：{repr(ex846)[:80]}")
        try:      # P923：派单入口再按 path_plan 实际路线查营地圈 / 精英簇（P846 只看直线，去 Fiora 的直线不过 Mo'grosh 营、实际路线末段全在营里）
            _r923 = _p923_route_block(ld, self, pos)
            if _r923:
                log_every(ld.a, f"p923:{npc_name}", 600, f"[P923] 去 {npc_name} 的{_r923}，这趟不走，30 分钟后重判")
                return f"经过{_r923}"
        except Exception as ex923:   # noqa: BLE001
            log_every(ld.a, "p923err", 600, f"[P923] 派单路线检查出错：{repr(ex923)[:80]}")
        n = min(40, int(d // 100))
        try:      # P724：离队长 ≤250 码的死亡点就是队伍现在站的这一带，不当路线风险（原来只豁免 100 码，出口走廊 100–250 码全被拦）
            _dp724 = [q for q in _recent_death_pts(7200) if dist(q, a) > P724_NEAR_DEATH]
        except Exception:   # noqa: BLE001
            _dp724 = None
        for i in range(1, n + 1):
            k = i / n
            p = (a[0] + (pos[0] - a[0]) * k, a[1] + (pos[1] - a[1]) * k)
            if dist(p, a) <= 100:
                continue                              # 起点附近不算，让人能走出来
            if _dp724 is not None:
                c = sum(1 for q in _dp724 if dist(q, p) <= 150)
            else:
                c = _recent_deaths_near(p[0], p[1], secs=7200, r=150)
            if c:
                log_every(ld.a, f"p590d:{npc_name}", 600, f"[P590] 路线上 {[round(v) for v in p]} 150 码内 2 小时有 {c} 人次死亡")
                return f"经过近 2 小时死亡点 {[round(v) for v in p]}（{c} 人次）"
            try:      # P921：60 分钟内水中 / 溺水死亡点不吃 P724 的「离队长 ≤250 码豁免」——19:58:50 队伍在湖边，派单去 Fiora 的路线穿湖，2 人溺水
                _dw921 = next((q for q in _p920_drown_pts() if dist(q, p) <= P920_R), None)
                if _dw921:
                    log_every(ld.a, f"p921:{npc_name}", 600, f"[P921] 去 {npc_name} 的路线 {[round(v) for v in p]} 离 60 分钟内水中死亡点不到 {P920_R} 码，这趟不走")
                    return f"经过 60 分钟内水中死亡点 {[round(v) for v in _dw921]}"
            except Exception:   # noqa: BLE001
                pass
        return None

    def p907_leg(self, dest):
        """P907：订单 boat 步的长途步行（bot/boat.py 的 party.gather(码头)）原来只走本地网格最短路，穿 Wetlands 中部 Mosshide 营心
        (-3050,-1690)（18:55–19:00 四人死亡）。a→dest 直线 / 到下一个中间点的直线离营心 < r+30 时，改去绕行中间点（每个先用本地网格验证
        能走到，走不到就换下一个）。解除：2026-12-02 08:00 或队伍最低 ≥27 级；没有可用中间点 / 出错时原样返回 dest（只记日志，不阻止）。"""
        try:
            ld = self.leader
            if ld.map != 0 or not dest or time.time() >= P907_UNTIL or (_min_lvl(self) or 0) >= P907_SKIP_LV:
                return dest
            a = tuple(ld.pos[:3])

            def _hits(p, q):
                n = max(1, int(dist(p, q) // 60))
                return any(dist((p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n), P907_CAMP) <= P907_R + 30
                           for i in range(n + 1))
            _real_hit = False
            try:    # P907 重开：原来只查 a→dest 直线，实际路线（path_plan 检查点）绕进营心 / 水塘时直线不命中、[P907] 0 命中；改成再查实际路线点
                _rp, _real = _p923_route_pts(ld, dest)
                _real_hit = _real and any(dist(p, P907_CAMP) <= P907_R + 30 or dist(p, P907_POND) <= P907_POND_R for p in _rp)
            except Exception:   # noqa: BLE001
                pass
            if not _hits(a, dest) and not _real_hit:
                return dest
            log_every(ld.a, "p907hit", 120, f"[P907] 去 {[round(v) for v in dest[:2]]} 的{'实际路线' if _real_hit else '直线'}经过 Mosshide 营心 / 水塘，找绕行中间点")
            for w in P907_WAYPOINTS:
                if dist(a, w) <= 120 or dist(w, dest) >= dist(a, dest) or _hits(a, w):
                    continue
                try:
                    z = _lib._nav.find_height(0, w[0], w[1], a[2]) if _lib._nav else None
                    wz = (w[0], w[1], z if z is not None else a[2])
                    if _lib._nav and not _p713_find_path(ld, a, wz):
                        log_every(ld.a, f"p907nw:{w[0]}", 600, f"[P907] 中间点 {w} 本地网格走不到，换下一个")
                        continue
                except Exception:   # noqa: BLE001
                    continue
                log_every(ld.a, "p907", 120, f"[P907] 去 {[round(v) for v in dest[:2]]} 的直线经过 Mosshide 营心 {P907_CAMP}（r{P907_R}），"
                                             f"先绕去中间点 {w}")
                return [wz[0], wz[1], wz[2]]
            log_every(ld.a, "p907none", 600, "[P907] 路线经过 Mosshide 营心但没有可用中间点，照原路线走（只记日志）")
        except Exception as ex907:   # noqa: BLE001
            log_every(self.leader.a, "p907err", 600, f"[P907] 绕行判断出错：{repr(ex907)[:80]}")
        return dest

    def at_npc(self, npc_name, pos, fn, only=None):
        """Bring the group to an NPC and run fn(member, npc_entity) for each member.
        P48：only=只有这些人要办事（训练师、买工具）。其他人最多等 3 分钟，没到就不等了。
        P51：15 分钟上限从出发时算（原来从 gather 之后算，实际等了 23 分钟）。"""
        t_start = time.time()
        rescue_stranded_ghost(self)                      # P219：灵魂卡死的队友先去尸体处复活，不要一直「等」他
        try:      # P829：20:51 队长发「全队去 Gretta 学 Leatherworking」的同一分钟 Linyeshfive 自拉怪，队友 26–48 码都没动，她 45 秒死亡。
            # 出发前有队员在战斗 / 血 <70% 就先等，最多 60 秒（等他打完、治疗补血），再出发；等不到也照旧出发
            _w829 = time.time() + 60
            _lst829 = []
            while time.time() < _w829:
                _lst829 = [x.name for x in self.members if x is not self.leader
                           and (x.st.get("life") or {}).get("state", "alive") == "alive"
                           and (x.st.get("combat") or (x.st.get("hp_pct") or 100) < 70)]
                if not _lst829:
                    break
                log_every(self.leader.a, "p829wait", 20, f"[P829] 去 {npc_name} 前 {_lst829} 在战斗 / 血 <70%，先等他们（最多 60 秒）")
                time.sleep(2)
        except Exception as ex829:   # noqa: BLE001
            log_every(self.leader.a, "p829err", 300, f"[P829] 出发前等队员出错：{repr(ex829)[:80]}")
        skip = self.__dict__.setdefault("_npc_skip", {})
        # P355：16:21–16:33 队长离 Andrew Krighton 只有 72 码，但这个 NPC 15:10 从 1983 码外去时被记成「走不到」，
        # 之后每次「全队回城修理」都在黑名单里被秒拒，耐久 20% 的 3 个人一小时没修成。
        # 黑名单是针对远处走不到的行程；现在队长离 NPC ≤ P355_NEAR 码，且有人要修理，就无视黑名单，每 10 分钟最多试一次。
        _p355 = False
        if skip.get(npc_name, 0) > time.time() and pos and any(getattr(x, "_repair_now", False) for x in self.members):
            try:
                if dist(self.leader.pos, pos) <= P355_NEAR and time.time() - self.__dict__.get("_p355_t", 0) > 600:
                    self._p355_t = time.time()
                    skip.pop(npc_name, None)
                    _p355 = True
                    log(self.leader.a, f"[P355] 队长离 {npc_name} 只有 {round(dist(self.leader.pos, pos))} 码，"
                                       f"有人要修理，无视「走不到」黑名单再去一趟")
            except Exception:   # noqa: BLE001
                pass
        try:      # P724：飞行点被 P590 封后，离队长 ≤500 码、封满 10 分钟仍没进展就解封（只对飞行点）
            if skip.get(npc_name, 0) > time.time() and pos and any(f.get("npc") == npc_name for f in _FMS):
                _p724_unblock(self, npc_name, dist(self.leader.pos, pos))
        except Exception:   # noqa: BLE001
            pass
        # 用户 2026-11-28「为啥是走过去，没飞行点？」：19:01 Lakeshire 的 Ariena Stormfeather（离队长 495 码）、
        # 19:33 暴风城的 Dungar Longdrink 都因为路上撤退 / 没走到被记「30 分钟内不再去」，全队只能步行 2500+ 码。
        # 飞行点是赶路的工具，不按普通 NPC 封 30 分钟：最多封 FM_SKIP_MAX 秒（已有的长封印也压到这么短）
        if _is_fm(npc_name) and skip.get(npc_name, 0) > time.time() + FM_SKIP_MAX:
            skip[npc_name] = time.time() + FM_SKIP_MAX
        if skip.get(npc_name, 0) > time.time():
            log_every(self.leader.a, f"npcskip:{npc_name}", 600,
                      f"{npc_name} 连续 2 趟没走到，{round((skip[npc_name] - time.time()) / 60)} 分钟内不再去")
            return {}
        try:      # P731：maybe_fly 的起飞闭包（a→b）在队长已站在落地点 b 旁、离起飞点 a 很远时直接作废：
            # 19:11 递归 262 层的旧调用栈每层都把全队从 Thor 步行 1875 码走回 Dungar 再飞回 Thor，两趟 13 分钟一个循环、一小时 0 经验。
            # 只看闭包里的 a / b，旧栈帧（闭包没有 dest）也适用；返回 {} 让调用方按「没人起飞」解栈
            _cv = dict(zip(getattr(fn, "__code__", None).co_freevars, fn.__closure__ or ())) if getattr(fn, "__code__", None) else {}
            if getattr(fn, "__qualname__", "").startswith("maybe_fly.") and "a" in _cv and "b" in _cv:
                _fa, _fb = _cv["a"].cell_contents, _cv["b"].cell_contents
                _lp = self.leader.pos
                if _lp and dist(_lp, (_fb["x"], _fb["y"])) < P731_LAND_R and dist(_lp, (_fa["x"], _fa["y"])) > P731_LAND_R:
                    log_every(self.leader.a, f"p731:{_fa['npc']}:{_fb['npc']}", 300,
                              f"[P731] 队长已在落地点 {_fb['npc']} 旁（{round(dist(_lp, (_fb['x'], _fb['y'])))} 码），离起飞点 {_fa['npc']} "
                              f"{round(dist(_lp, (_fa['x'], _fa['y'])))} 码，不再走回去起飞，这道飞令作废")
                    return {}
        except Exception as ex731:   # noqa: BLE001
            log_every(self.leader.a, "p731err", 300, f"[P731] 飞令作废检查出错：{repr(ex731)[:80]}")
        _d0 = dist(self.leader.pos, pos) if pos else 0
        if pos and not getattr(self, "_hearthing", False):
            self._hearthing = True
            try:
                maybe_hearth(self.leader, self, pos)      # 长途先用炉石（省路才用）
                # 2026-12-01 10:05–10:19：两段飞行第一段（米奈希尔 → 铁炉堡）落地后 maybe_hearth 已返回，at_npc 接着让全队步行
                # 3993 码穿丹莫罗山区去暴风城（820 秒没走到）。跨暴风城 / 铁炉堡两侧的长途：落地后接着再试飞行 / 地铁（最多 3 轮），
                # 还是在另一侧就不步行，2 分钟后重试
                import tram as _tram_a
                for _ in range(3):
                    self.leader.status()
                    _sa, _sb = _tram_a.side(self.leader.pos), _tram_a.side(pos)
                    if self.leader.map != 0 or not (_sa and _sb and _sa != _sb) or dist(self.leader.pos, pos) <= 1500:
                        break
                    if not maybe_hearth(self.leader, self, pos, hearth_ok=False):
                        break
                self.leader.status()
                _sa, _sb = _tram_a.side(self.leader.pos), _tram_a.side(pos)
                if self.leader.map == 0 and _sa and _sb and _sa != _sb and dist(self.leader.pos, pos) > 1500:
                    _ent = _tram_a.IF_IN if _sa == "IF" else _tram_a.SW_IN
                    if dist(self.leader.pos, _ent) > 150 and time.time() >= getattr(self, "_tram_park", 0):
                        # 地铁不划算多半是离本侧地铁口太远（已经走偏）：先全队走回本侧地铁口，下一轮就会坐地铁
                        log_every(self.leader.a, f"xside_go:{npc_name}", 120,
                                  f"[跨城] 去 {npc_name} 要跨到另一侧，先回{'铁炉堡' if _sa == 'IF' else '暴风城'}地铁口"
                                  f"（{round(dist(self.leader.pos, _ent))} 码）")
                        self.gather(_ent, tol=8)
                        return {}
                    skip[npc_name] = time.time() + 120
                    log_every(self.leader.a, f"xside:{npc_name}", 120,
                              f"[跨城] 去 {npc_name} 要从{'铁炉堡' if _sa == 'IF' else '暴风城'}一侧到另一侧"
                              f"（{round(dist(self.leader.pos, pos))} 码），飞行 / 地铁这轮没走成，不步行穿山，2 分钟后再试")
                    return {}
            finally:
                self._hearthing = False
        # P590：训练师 / 商人 / 银行 / 专业 / 邮箱等个人事务行程都经过 at_npc，原来只有交任务 / orders 查 [高等级区]，
        # 01:12–01:17 「全队去 Michelle Belle 学 First Aid」步行穿 Duskwood 四人连死。出发前沿路线查高级怪和 2 小时内死亡点，
        # 先按「步行很慢」重试一次飞行 / 炉石；还是险就取消这趟，30 分钟内不再去（留到下次进城顺路办）
        try:
            _hz590 = self._p590_route_risk(npc_name, pos)
            # P726：已在炉石 / 飞行尝试里（_hearthing 为真，如 maybe_fly 调 at_npc(起飞点)）时只做风险判断、不再调 maybe_hearth，
            # 否则 at_npc → maybe_hearth → maybe_fly → at_npc 无限递归（19:11 262 层 RecursionError）
            if _hz590 and getattr(self, "_hearthing", False):
                log_every(self.leader.a, f"p726:{npc_name}", 300, f"[P726] 去 {npc_name} 的路线{_hz590}，已在飞行 / 炉石尝试里，不再重入 maybe_hearth")
            elif _hz590:
                self._hearthing = True
                self._walk_slow = 4.0
                try:
                    maybe_hearth(self.leader, self, pos)
                finally:
                    self._walk_slow = 1.0
                    self._hearthing = False
                _hz590 = self._p590_route_risk(npc_name, pos)
            if _hz590:
                skip[npc_name] = time.time() + 1800
                log(self.leader.a, f"[P590] 去 {npc_name} 的路线{_hz590}，飞行 / 炉石都到不了，这趟不步行去，30 分钟内不再专程")
                return {}
        except Exception as ex590:   # noqa: BLE001
            log_every(self.leader.a, "p590err", 600, f"[P590] 行程路线风险检查出错：{repr(ex590)[:80]}")
        got = self.grab_followers()
        reached = {}
        try:
            self.gather(pos)
            if self._trip_aborted(t_start):              # P489：行程中全队撤退过：取消，这个 NPC 30 分钟内不再去
                skip[npc_name] = time.time() + (FM_SKIP_MAX if _is_fm(npc_name) else 1800)
                log(self.leader.a, f"[P489] 去 {npc_name} 的路上全队撤退过（{self._trip_abort[1]}），取消行程，30 分钟内不再去")
                return {}
            if pos and _npc_trip_reroute(self, npc_name, pos, t_start, _d0):     # P96 补充
                self.gather(pos)
            results = {}

            def one(m):
                try:      # P732：灵魂 / 死亡状态的人只走自己的复活流程，不接全队办事 goto（否则和去灵魂医者的 goto 抢同一个角色，a5 灵魂 33 分钟复活不了）
                    if (m.st.get("life") or {}).get("state", "alive") != "alive":
                        log_every(m.a, "p732skip", 120, f"[P732] {m.name} 灵魂 / 死亡状态，不接队长去 {npc_name} 的 goto，只走自己的复活流程")
                        m._p706_unreached = None
                        reached[m.name] = False
                        return
                except Exception as ex732:   # noqa: BLE001
                    log_every(m.a, "p732err", 300, f"[P732] 灵魂状态检查出错：{repr(ex732)[:80]}")
                try:      # P777：复活虚弱期的人离目的地 >150 码不接全队办事（战力折成 ~0.1，穿营地必死）；留在原地跟队 / 等队长
                    if m is not self.leader and res_sick_left(m) > 0 and pos and dist(m.pos, pos) > 150:
                        log_every(m.a, "p777skip", 120, f"[P777] {m.name} 复活虚弱期，离 {npc_name} {round(dist(m.pos, pos))} 码，不接全队办事，留原地")
                        m._p706_unreached = None
                        reached[m.name] = False
                        return
                except Exception as ex777:   # noqa: BLE001
                    log_every(m.a, "p777err0", 300, f"[P777] 虚弱检查出错：{repr(ex777)[:80]}")
                ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                _why706 = ["未出发"]     # P706：「没走到」日志带上最后一次 goto 的结果
                m._p706_unreached = None
                # P27：没走到就继续走（被怪打断先打完再走），最多 3 段；超时按距离算
                # P706：goto 被攻击 / 绕行打断时会立刻返回 False，3 段几秒就用完（14:59 出发 112 秒四人同时「没走到」，
                # 还差 213–370 码）。离目的地 >100 码且没被 _gave_up 时，最多再补 2 段（每段重算 timeout）
                _extra706 = 0
                _n706 = 0
                _last_att714 = [0.0]      # P714：最近一次被怪打的时间
                _stop755 = []             # P755：每段 goto 返回 False 后的停点
                _ff813 = [0.0]            # P813：goto 连续失败的起始时间
                _int796 = [0]             # P796：被「停下来协助」打断的次数
                _nm771 = []               # P771：连续「本段挪 <30 码」的停点
                _w766 = [0]               # P766：刚下地铁 / 还挂在交通工具上时，goto 失败不计入 P755 的次数（最多 2 次）
                _d766 = [""]              # P766：最近一次 goto 失败时的状态（写进 P755 判定日志）
                while True:
                    try:      # P846：16:21:53 [P491] 取消长途后在途 goto 不停（[P796] / [P755] 继续对同一停点重试），4 人进 Mo'grosh 营死亡。
                        # 行程已被取消（P489 / P491 / P441 等写 _trip_abort）或目的地已在 skip 里：不再发下一段 goto，这趟结束，目的地 30 分钟不再去
                        if pos and self._trip_aborted(t_start):
                            if m is self.leader:
                                skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 1800)
                            log_every(m.a, f"p846ab:{npc_name}", 60,
                                      f"[P846] 去 {npc_name} 的行程已取消（{self._trip_abort[1]}），{m.name} 不再发下一段 goto，结束这趟")
                            break
                    except Exception as ex846:   # noqa: BLE001
                        log_every(m.a, "p846err2", 300, f"[P846] 行程取消检查出错：{repr(ex846)[:80]}")
                    if _n706 >= 3 + _extra706:
                        # P714：再走一段只在 ①战斗中=False ②剩余 <1500 码 ③本人离队长 <600 码（或本人就是队长）
                        # ④最近 60 秒没被怪打 ⑤队长没放弃这趟 同时成立时做；否则放弃这趟（16:23–16:34 a3/a5 单人走 2000–3900 码死 2 人）
                        _ok714 = True
                        try:
                            _rem714 = dist(m.pos, pos) if pos else 0
                            _ldr714 = m is self.leader or dist(m.pos, self.leader.pos) < 600
                            _atk714 = bool(m.st.get("combat")) or time.time() - _last_att714[0] < 60
                            _lgu714 = skip.get(npc_name, 0) > time.time() or self._trip_aborted(t_start)
                            if _atk714 or _rem714 >= 1500 or not _ldr714 or _lgu714:
                                _ok714 = False
                                if not ent and pos and _rem714 > 100:
                                    log_every(m.a, f"p714:{npc_name}", 60,
                                              f"[P714] 去 {npc_name} 还差 {round(_rem714)} 码，不再走一段"
                                              f"（战斗中/60 秒内被打={_atk714}，离队长={'近' if _ldr714 else '远'}，"
                                              f"队长放弃={_lgu714}），放弃这趟，往队长方向")
                        except Exception as ex714:   # noqa: BLE001
                            log_every(m.a, "p714err", 600, f"[P714] 检查出错：{repr(ex714)[:80]}")
                        if not ent and pos and _ok714 and _extra706 < 2 and dist(m.pos, pos) > 100 and not _gave_up(pos):
                            _extra706 += 1
                            log_every(m.a, f"p706:{npc_name}", 60,
                                      f"[P706] 去 {npc_name} {_n706} 段后还差 {round(dist(m.pos, pos))} 码"
                                      f"（{_why706[0]}），再走一段（{_extra706}/2）")
                        else:
                            break
                    _n706 += 1
                    m.status()
                    try:      # P697：追队飞行 / 起飞后在空中，goto 算路必失败（5 次绕行 + 一条「没走到」）：等落地（≤600 秒）再按落地位置继续
                        _fw697 = time.time() + 600
                        _waited697 = False
                        while (m.st.get("flying") or (m.status() or {}).get("flying")) and time.time() < _fw697:
                            if not _waited697:
                                _waited697 = True
                                log_every(m.a, f"p697:{npc_name}", 120, f"[P697] {m.name} 正在飞行，先不走去 {npc_name}，落地后再算路")
                            time.sleep(5)
                        if _waited697:
                            ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                    except Exception as ex697:   # noqa: BLE001
                        log_every(m.a, "p697err", 300, f"[P697] 飞行等待出错：{repr(ex697)[:80]}")
                    if ent or not pos or dist(m.pos, pos) <= 10:
                        break
                    att = [a for a in m.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 30]
                    if m.st.get("combat") and att:
                        _last_att714[0] = time.time()
                        m.fight(min(att, key=lambda a: a.get("distance") or 99)["id"], timeout=45)
                    d = dist(m.pos, pos)
                    try:      # P923：单人每段 goto（含 P706 补段 / P714 再走一段 / P755 / P796 重走）前按实际路线查营地圈 / 精英簇，
                        # 命中就不单人去，这个 NPC 30 分钟不再专程（20:16 Linyeshfive 单人去 Fiora 死在 Mo'grosh 营心）
                        _r923 = _p923_route_block(m, self, pos)
                        if _r923:
                            skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 1800)
                            _why706[0] = f"P923 路线被拦（{_r923}）"
                            log_every(m.a, f"p923seg:{npc_name}", 120,
                                      f"[P923] {m.name} 去 {npc_name} 还差 {round(d)} 码，这段{_r923}，不单人去，30 分钟内不再专程")
                            break
                    except Exception as ex923:   # noqa: BLE001
                        log_every(m.a, "p923err2", 300, f"[P923] 单人路线检查出错：{repr(ex923)[:80]}")
                    _p0766 = tuple(m.pos[:2])      # P766：这段 goto 的起点，用来判断这段到底挪没挪
                    _t796 = time.time()
                    _gr706 = goto(m.a, *pos, tol=4, timeout=min(300, d / 5 + 60))   # P771：单段上限 300 秒
                    _why706[0] = f"goto 返回 {_gr706}，{round(time.time() - t_start)} 秒，战斗中={bool(m.st.get('combat'))}"
                    try:      # P813：山脊 goto 连续返回 False（每段最多 300 秒 + 补段）拖到 1362 秒才放弃。第一次失败起 >300 秒（不含被「协助」打断的）就放弃这个目的地
                        if _gr706:
                            _ff813[0] = 0.0
                        elif getattr(m.a, "_p796_t", 0) < _t796:
                            if not _ff813[0]:
                                _ff813[0] = _t796
                            elif time.time() - _ff813[0] > 300 and dist(m.pos, pos) > 100:
                                log_every(m.a, f"p813:{npc_name}", 120,
                                          f"[P813] 去 {npc_name} goto 连续失败 {round(time.time() - _ff813[0])} 秒，还差 {round(dist(m.pos, pos))} 码，放弃这个目的地")
                                m.status()
                                break
                    except Exception as ex813:   # noqa: BLE001
                        log_every(m.a, "p813err2", 300, f"[P813] 连续失败检查出错：{repr(ex813)[:80]}")
                    m.status()
                    try:      # P926：lib 判陡坡带封路（goto 不再退回服务器路线）时，这个 NPC 10 分钟内不再专程去，别在陡坡里反复重试；到期自动解除
                        _l926 = (getattr(_lib, "_P926_STATE", None) or {}).get("last")
                        if not _gr706 and _l926 and time.time() - _l926[0] < 10:
                            skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 600)
                            log_every(m.a, f"p926:{npc_name}", 120, f"[P926] 去 {npc_name} 被陡坡带永久卡点 {list(_l926[1])} 挡住，"
                                      f"10 分钟内不再专程去（还差 {round(dist(m.pos, pos))} 码，改飞行 / 炉石由后续入口处理）")
                            break
                    except Exception as ex926:   # noqa: BLE001
                        log_every(m.a, "p926err", 300, f"[P926] 陡坡带检查出错：{repr(ex926)[:80]}")
                    try:      # P796：goto 因「停下来协助」队友战斗而中断，不是走不动：不计 P706 段数 / P771 / P755 停点，等一会儿再走（最多 6 次）
                        if not _gr706 and pos and getattr(m.a, "_p796_t", 0) >= _t796 and _int796[0] < 6 \
                                and not any(e["name"] == npc_name for e in m.look(limit=60)):
                            _int796[0] += 1
                            _n706 -= 1
                            log_every(m.a, "p796", 30, f"[P796] 去 {npc_name} 被「停下来协助」打断（第 {_int796[0]} 次），"
                                                       f"不计入走不动 / 段数，等 3 秒再走，离 NPC {round(dist(m.pos, pos))} 码")
                            time.sleep(3)
                            m.status()
                            continue
                    except Exception as ex796:   # noqa: BLE001
                        log_every(m.a, "p796err", 300, f"[P796] 打断检查出错：{repr(ex796)[:80]}")
                    if m.st.get("combat"):
                        _last_att714[0] = time.time()      # P714
                    ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                    if not ent and not _gr706 and pos:
                        # P766：goto 返回 False 不一定是「没陆路」。02:50 a5 刚下地铁在铁炉堡 (-4840,-1318) 两段原地不动被判无陆路
                        # （四个队友同路 10 秒走到）；03:14 P695 放行时 _cancel 让 goto 立刻返回 False，a2/a4/a5 同一秒被判无陆路。
                        # 先看原因：被队长取消就收手不封；还挂在交通工具上就下车；刚下地铁且这段原地没动就等 15 秒再走，不计入 P755
                        _act766 = None
                        try:
                            _st766 = m.st or {}
                            _tr766 = bool((_st766.get("transport") or {}).get("on"))
                            _mv766 = round(dist(m.pos[:2], _p0766))
                            _cn766 = bool(getattr(m.a, "_cancel", False))
                            _off766 = time.time() - getattr(self, "_p766_tram_t", 0)
                            _mr766 = ""
                            if _mv766 < 3 and not _cn766 and not _tr766 and _st766.get("map") != 369 \
                                    and not _st766.get("combat") and not _st766.get("flying"):
                                # 原地不动又看不出原因：直接下一次 move_to，读服务器回的错误（goto 里 _walk 遇到 move_to 错误不写日志）
                                _pr766 = m.a.call("move_to", x=pos[0], y=pos[1],
                                                  z=pos[2] if len(pos) > 2 and pos[2] is not None else m.pos[2])
                                _mr766 = f" move_to={str(_pr766.get('error') if isinstance(_pr766, dict) and _pr766.get('error') else 'ok')[:80]}"
                            _d766[0] = (f"cancel={_cn766} transport={_tr766} map={_st766.get('map')} flying={bool(_st766.get('flying'))} "
                                        f"combat={bool(_st766.get('combat'))} life={(_st766.get('life') or {}).get('state', 'alive')} "
                                        f"本段挪 {_mv766} 码 下地铁 {round(_off766) if _off766 < 3600 else '>3600'} 秒"
                                        + "".join(f" {k}={_st766.get(k)}" for k in ("casting", "cast", "rooted", "mounted", "stunned")
                                                  if k in _st766) + _mr766)
                            if _cn766:
                                _act766 = "cancel"
                                log(m.a, f"[P766] 去 {npc_name} 的 goto 被队长取消（P695 / P305 放行或接管），"
                                         f"不算无陆路、不封 NPC（{_d766[0]}）")
                            elif _w766[0] < 2 and (_tr766 or (_mv766 < 3 and _off766 < 120)):
                                _w766[0] += 1
                                _act766 = "retry"
                                if _tr766 and _st766.get("map") != 369:
                                    _lr766 = m.a.call("leave_transport")
                                    log(m.a, f"[P766] 去 {npc_name} goto 失败时仍标记在交通工具上，先 leave_transport（{str(_lr766)[:80]}）")
                                log(m.a, f"[P766] 去 {npc_name} goto 失败但刚下地铁 / 在交通工具上（{_d766[0]}），"
                                         f"不计入同停点，等 15 秒再走（{_w766[0]}/2）")
                                time.sleep(15)
                                m.status()
                        except Exception as ex766:   # noqa: BLE001
                            _act766 = None
                            log_every(m.a, "p766err", 300, f"[P766] goto 失败原因检查出错：{repr(ex766)[:80]}")
                        if _act766 == "cancel":
                            break
                        if _act766 == "retry":
                            _n706 -= 1           # 这段不占 3 + 2 段的名额
                            continue
                    try:      # P771：连续 2 段 goto 返回 False 且本段挪 <30 码（同一停点 60 码内）：不再补段重复同一条失败的路，
                        # 先 unstuck（每人 10 分钟 1 次），仍不动且炉石点比 NPC 近 ≥500 码就读炉石，否则放弃这趟
                        if not ent and not _gr706 and pos and not getattr(m.a, "_cancel", False):
                            _here771 = tuple(m.pos[:2])
                            if dist(_here771, _p0766) < 30 and (not _nm771 or dist(_here771, _nm771[-1]) <= 60):
                                _nm771.append(_here771)
                            else:
                                _nm771[:] = []
                            if len(_nm771) >= 2:
                                _pre771 = tuple(m.pos)
                                _act771 = "放弃这趟"
                                if time.time() - getattr(m, "_p771_unstuck_t", 0) > 600:
                                    m._p771_unstuck_t = time.time()
                                    _r771 = m.a.call("unstuck")
                                    time.sleep(1.5)
                                    m.status()
                                    _act771 = f"unstuck 挪 {round(dist(_pre771, m.pos))} 码（{str(_r771)[:60]}）"
                                    if dist(_pre771, m.pos) > 5:
                                        _nm771[:] = []
                                        log(m.a, f"[P771] {m.name} 去 {npc_name} 停在 {[round(v) for v in _pre771]} 连续 2 段挪 <30 码，改 {_act771}，接着走")
                                        continue
                                if self.home and time.time() - self.hearth_at >= HEARTH_CD and not getattr(self, "_hearth_block", None) \
                                        and dist(m.pos, pos) - dist(self.home, pos) >= 500 \
                                        and time.time() - getattr(m, "_solo_hearth_t", 0) > 3600:
                                    m._solo_hearth_t = time.time()
                                    m.a.call("use_item", item="Hearthstone")
                                    time.sleep(13)
                                    m.status()
                                    _act771 = f"读炉石回 {self.home_name}"
                                log(m.a, f"[P771] {m.name} 去 {npc_name} 停在 {[round(v) for v in _pre771]} 连续 2 段挪 <30 码，改 unstuck / 炉石（本次：{_act771}）")
                                break
                    except Exception as ex771:   # noqa: BLE001
                        log_every(m.a, "p771err", 300, f"[P771] 同停点不动检查出错：{repr(ex771)[:80]}")
                    try:      # P755：同一停点（±20 码）连续 2 段 goto 返回 False = 该起点没有陆路（Redridge 湖南侧高地 → Ariena 要过水，
                        # 01:07 a3 同点 4 段 1305 秒）。先用本地网格路线试一次不穿湖的路；没有就不再重试，5 分钟内不再专程去
                        if not ent and not _gr706 and pos:
                            _stop755.append(tuple(m.pos[:2]))
                            if len(_stop755) >= 2 and dist(_stop755[-1], _stop755[-2]) <= 20:
                                _hz755 = _route_hazard(m, pos, ignore_camps=True)
                                try:      # P923：本地网格这一次也先查营地圈 / 精英簇，命中当作有风险（走下面「不再重试」）
                                    if not _hz755:
                                        _r923b = _p923_route_block(m, self, pos)
                                        if _r923b:
                                            _hz755 = f"P923 {_r923b}"
                                            skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 1800)
                                            log_every(m.a, f"p923nav:{npc_name}", 120, f"[P923] {m.name} 去 {npc_name} 不走本地网格一次：{_r923b}，30 分钟内不再专程")
                                except Exception as ex923b:   # noqa: BLE001
                                    log_every(m.a, "p923err3", 300, f"[P923] 本地网格前路线检查出错：{repr(ex923b)[:80]}")
                                if not _hz755 and _lib._nav and not (getattr(m, "_p755_navtried", 0) > time.time() - 600):
                                    m._p755_navtried = time.time()
                                    log(m.a, f"[P755] 去 {npc_name} 同一停点 {[round(v) for v in m.pos[:2]]} 连续 2 段 goto 失败，"
                                             f"本地网格路线不穿湖，改走本地网格一次")
                                    try:      # P761：nav_goto 在队友被打时抛 UnderAttack（交回 tick 的信号），不能当「本地网格没走成」
                                        _lib.nav_goto(m.a, *pos, tol=4, timeout=min(300, d / 5 + 60))
                                    except _lib.UnderAttack:
                                        m._p755_navtried = 0
                                        _stop755.clear()
                                        log_every(m.a, "p761", 60, f"[P761] 去 {npc_name} 本地网格一次被打断（队友被打），不计本地网格尝试，先打完再走")
                                        m.status()
                                        continue
                                    m.status()
                                    ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                                    _stop755.clear()
                                    if ent or dist(m.pos, pos) <= 10:
                                        continue
                                    if getattr(m.a, "_cancel", False):    # P766：本地网格这一次是被队长取消的，不算没走成
                                        log(m.a, f"[P766] 去 {npc_name} 本地网格一次被队长取消（P695 / P305 放行或接管），不算无陆路、不封 NPC")
                                        break
                                log(m.a, f"[P755] 去 {npc_name} 停点 {[round(v) for v in m.pos[:2]]} 同点连续 2 段 goto 失败，"
                                         f"判定该起点无陆路（{_hz755 or '本地网格也没走成'}），不再重试，5 分钟内不再专程去"
                                         f"（P766 失败时状态：{_d766[0] or '未记录'}）")
                                skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 300)
                                break
                    except Exception as ex755:   # noqa: BLE001
                        log_every(m.a, "p755err", 300, f"[P755] 同停点检查出错：{repr(ex755)[:80]}")
                    if not ent and _same_stuck(m, pos, t_start) >= 2:
                        # P96 补充第 2 条：同一卡点已经两次「连续两段走不动」，不再按同一条路重试
                        log(m.a, f"去 {npc_name} 在 {[round(v) for v in m.pos]} 卡了 2 次，不再按原路重试")
                        try:     # P788：10:14 a3 在铁炉堡山体里同一卡点 2 次后只放弃、没改飞（Gryth Thurden 离 542 码）。
                            # 离队长 >600 码、不在战斗里时立刻试追队飞行（起点上限放宽到 P782_START_D），不等 3 分钟后别的入口再轮到
                            _lpk = self.leader.st.get("pos")
                            if m is not self.leader and _lpk and m.map == 0 and not m.st.get("combat") and not m.st.get("flying"):
                                _dk = dist(m.pos, (_lpk["x"], _lpk["y"]))
                                # P789：同一卡点已 ≥2 次（本分支进入条件）且离队长 ≤600 码（上下层山体直线近、走不通）时，
                                # 标记「卡住」，队长 10 分钟内不再为他原地等 / 补接（见 _p789_stuck_names）
                                try:
                                    if _dk <= P679_SKIP_D:
                                        party_s = self.__dict__.setdefault("_p789_stuck", {})
                                        party_s[m.name] = time.time()
                                        log(m.a, f"[P789] {m.name} 在 {[round(v) for v in m.pos]} 同一卡点 ≥2 次、离队长 {round(_dk)} 码（<{P679_SKIP_D}，"
                                                 f"追队飞行门槛不满足），标记卡住 {P789_STUCK_S} 秒：队长不再为他原地等 / 补接")
                                except Exception as ex789:   # noqa: BLE001
                                    log_every(m.a, "p789err", 300, f"[P789] 标记卡住出错：{repr(ex789)[:80]}")
                                try:     # P788（复查补充）：铁炉堡城内（z>480）同一卡点 ≥2 次，goto / nav 在多层山体里走不出来，
                                    # 换停点重试只会再卡（10:25–10:41 a3 同点 8 次）。炉石可用就直接读回绑定点，不再步行
                                    if len(m.pos) > 2 and m.pos[2] > 480 and self.home and dist(m.pos, self.home) >= 500 \
                                            and time.time() - self.hearth_at >= HEARTH_CD and not getattr(self, "_hearth_block", None) \
                                            and time.time() - getattr(m, "_solo_hearth_t", 0) > 600:
                                        m._solo_hearth_t = time.time()
                                        log(m.a, f"[P788] {m.name} 在城内山体 {[round(v) for v in m.pos]} 同一卡点 ≥2 次，读炉石回 {self.home_name}，不再步行换停点重试")
                                        m.a.call("use_item", item="Hearthstone")
                                        time.sleep(13)
                                        m.status()
                                    elif len(m.pos) > 2 and m.pos[2] > 480:
                                        log_every(m.a, "p788nohs", 300, f"[P788] {m.name} 在城内山体同一卡点 ≥2 次，但炉石不可用（冷却 / 无绑定点 / 离绑定点 <500 码），仍等队长走近")
                                except Exception as ex788h:   # noqa: BLE001
                                    log_every(m.a, "p788herr", 300, f"[P788] 城内卡点读炉石出错：{repr(ex788h)[:80]}")
                                if _dk > P679_SKIP_D:
                                    m._chase_fly_at = 0
                                    m._p782_start = P782_START_D
                                    try:
                                        _ok788 = chase_fly(m, self, _lpk, _dk)
                                    finally:
                                        m._p782_start = 0
                                    log(m.a, f"[P788] 去 {npc_name} 卡 2 次、离队长 {round(_dk)} 码，改追队飞行：{'已动身 / 起飞' if _ok788 else '飞不成'}")
                        except Exception as ex788:   # noqa: BLE001
                            m._p782_start = 0
                            log_every(m.a, "p788err2", 300, f"[P788] 卡点后改飞出错：{repr(ex788)[:80]}")
                        break
                    if not ent and _gave_up(pos):
                        break                     # P67：goto 已「放弃这次行程」，这一趟不再重发
                # P618（主会话 2026-11-27 13:48）：暴风城 Dungar Longdrink z 109.7、站位 z 78，Lawrence Schneider 91 对 60，
                # xy 基本重合（dist 只算 xy ≤10），原条件 10 < dist 进不去，13:20–13:45 四次「到了但没看到」、飞行令空转 50 分钟。
                # xy 50 码内、高度差 >5 都按本地网格找楼梯 / 门上去
                if not ent and pos and len(pos) > 2 and pos[2] is not None and dist(m.pos, pos) <= 50 \
                        and abs(m.pos[2] - pos[2]) > 5:
                    # P63：停在 Kharanos 酒馆外 33–39 码、高出 20 码（屋顶 / 二楼外）。服务器直线走过不去，
                    # 用本地网格（含建筑 / 楼梯）规划一次从门口进去
                    _tw = _trail_approach(pos, m.pos)
                    log(m.a, f"离 {npc_name} {round(dist(m.pos, pos))} 码但高度差 {round(m.pos[2] - pos[2])} 码，"
                             + (f"照走通过的轨迹末段 {len(_tw)} 个点上去" if _tw else "按本地网格找门进去"))
                    try:
                        if _tw:
                            for _wp in _tw:
                                goto(m.a, *_wp, tol=3, timeout=25, max_legs=1)
                        else:
                            _lib.nav_goto(m.a, *pos, tol=4, timeout=90)
                    except _lib.UnderAttack:
                        pass
                    m.status()
                    ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                # P618：xy 在 10 码内但高度差 >5（站在塔下 / 楼下）不算到了，否则 reached 为真、全队发令空转
                _zbad618 = False
                try:
                    _zbad618 = bool(not ent and pos and len(pos) > 2 and pos[2] is not None
                                    and dist(m.pos, pos) <= 10 and abs(m.pos[2] - pos[2]) > 5)
                except Exception:   # noqa: BLE001
                    pass
                reached[m.name] = bool(ent) or not pos or (dist(m.pos, pos) <= 10 and not _zbad618)
                if not ent and _zbad618:
                    try:
                        skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 300)   # P618：5 分钟内不再重发同一令
                        log_every(m.a, f"p618:{npc_name}", 300,
                                  f"[P618] {npc_name} 在 z={round(pos[2])}，站在 z={round(m.pos[2])}，上不去，"
                                  f"5 分钟内不再专程去")
                    except Exception as ex618:   # noqa: BLE001
                        log(m.a, "[P618] 记录出错:", repr(ex618)[:80])
                    return
                if not ent:
                    if pos and dist(m.pos, pos) > 10:
                        log(m.a, f"没走到 {npc_name}（还差 {round(dist(m.pos, pos))} 码，"
                                 f"停在 {[round(v) for v in m.pos]}；P706 最后一段 {_why706[0]}）")
                        m._p706_unreached = (npc_name, time.time())   # P706：maybe_fly 据此区分「没走到」和「到了没起飞」
                        try:      # P923 ③：P714 放弃这趟 / 没走到时人还在营地圈里，先走出圈再回队（20:21 营内复活后在圈里空转 30 分钟）
                            m.status()
                            _p923_exit_camp(m, f"去 {npc_name} 没走到（{_why706[0][:40]}）")
                        except Exception as ex923c:   # noqa: BLE001
                            log_every(m.a, "p923err4", 300, f"[P923] 放弃行程后出圈出错：{repr(ex923c)[:80]}")
                    else:
                        log(m.a, f"到了 {npc_name} 旁边（{[round(v) for v in m.pos]}）但没看到这个 NPC")
                    return
                if ent["distance"] > 4:
                    goto(m.a, *ent["pos"], tol=3.5)
                try:
                    results[m.name] = fn(m, ent)
                except Exception as ex:      # one member failing must not stall the rest
                    log(m.a, "npc action error:", repr(ex)[:120])
                # P122：fn 是起飞（maybe_fly）时人已经在空中，下面这些城镇顺手事（配方/附魔/分解）在空中做会报
                # code 58，也拖慢落地核对。飞行中直接跳过，落地后的城镇 NPC 互动再做
                if (m.status() or {}).get("flying"):
                    return
                # 交任务 / 卖东西 / 学技能时人在城镇 NPC 旁，旅店火堆一般就在附近：顺手把肉做成食物
                try:
                    P.cook_all(m, in_town=True)
                except Exception as ex:   # noqa: BLE001
                    log(m.a, "cook error:", repr(ex)[:80])
                # 城镇里一般都有邮箱：顺手收邮件（另一队寄来的材料等）
                try:
                    MAT.mail_in(m)
                except Exception as ex:   # noqa: BLE001
                    log(m.a, "mail error:", repr(ex)[:80])
                # 顺路寄配方：只有另一队能用的配方，人在城镇邮箱旁时寄过去；刚收到的配方马上学（不专程跑邮箱）
                try:
                    recipes_in_town(m, self)
                except Exception as ex:   # noqa: BLE001
                    log(m.a, "recipe mail error:", repr(ex)[:80])
                # 顺路处理装备：另一队能穿的寄过去，两队都穿不了的绿装交给附魔师分解（不专程跑邮箱）
                try:
                    gear_in_town(m, self)
                except Exception as ex:   # noqa: BLE001
                    log(m.a, "gear mail error:", repr(ex)[:80])
                # 经过城镇：附近有修理商、装备耐久没满（哪怕 99%）就顺手修
                try:
                    town_repair(m)
                except Exception as ex:   # noqa: BLE001
                    log(m.a, "repair error:", repr(ex)[:80])
                # 附近有银行：多余的材料存进仓库
                try:
                    town_bank(m)
                except Exception as ex:   # noqa: BLE001
                    log(m.a, "bank error:", repr(ex)[:80])
                potion_stop(m, "银行办完")           # P765：在城里药水不够就去附近药水商人买（内部 try）
            ts = [threading.Thread(target=one, args=(m,), daemon=True) for m in self.members]
            [t.start() for t in ts]
            _dl = t_start + 900                  # 有人卡死也最多等 15 分钟（从出发算），不让全队一直冻住
            _dl_extra = time.time() + 180        # P48：不用办事的人最多再等 3 分钟
            for m, t in zip(self.members, ts):
                if only is not None and m.name not in only and m is not self.leader:
                    t.join(max(1, min(_dl, _dl_extra) - time.time()))
                    if t.is_alive():
                        m.a._cancel = True       # 不用他办事，不等他走到
                else:
                    _best_d, _best_t = 1e9, time.time()      # P305：位置 5 分钟没靠近 20 码就判走不到，不等满 15 分钟
                    while t.is_alive() and time.time() < _dl:
                        # P695：队长已到场后，其余人最多再等 P693_DEPART_MAX 秒（原来一直等到 t_start+900，全队冻 15 分钟）
                        try:
                            if m is not self.leader and reached.get(self.leader.name):
                                _lead_t = self.__dict__.setdefault("_p695_lead_t", {})
                                if _lead_t.get("k") != t_start:
                                    _lead_t.clear()
                                    _lead_t.update(k=t_start, t=time.time())
                                if time.time() - _lead_t["t"] >= P693_DEPART_MAX:
                                    log(self.leader.a, f"[P695] 去 {npc_name}：队长已到场 {P693_DEPART_MAX} 秒，"
                                                       f"{m.name} 还没到，不再等，放行（改读炉石 / 追队飞行）")
                                    self.__dict__.setdefault("_p530_gone", {})[m.name] = time.time()   # 让 _p693_released 放行 → _p530_unstick
                                    m.a._cancel = True
                                    break
                                _dl_cap = _lead_t["t"] + P693_DEPART_MAX
                            elif (m is self.leader and len(reached) >= len(self.members) - 1
                                  and all(reached.get(y.name) for y in self.members if y is not self.leader)):
                                # P706：队长自己最后到（其余人都已到场），其余人最多等 P693_DEPART_MAX 秒（15:07–15:11 等了 11–15 分钟）
                                _lt = self.__dict__.setdefault("_p706_lead_late", {})
                                if _lt.get("k") != t_start:
                                    _lt.clear()
                                    _lt.update(k=t_start, t=time.time())
                                if time.time() - _lt["t"] >= P693_DEPART_MAX:
                                    log(self.leader.a, f"[P706] 去 {npc_name}：其余人都已到场 {P693_DEPART_MAX} 秒，"
                                                       f"队长还没到（离目的地 {round(dist(m.pos, pos)) if pos else '?'} 码），不再等")
                                    m.a._cancel = True
                                    break
                                _dl_cap = _lt["t"] + P693_DEPART_MAX
                            elif (m is not self.leader and not reached.get(self.leader.name)
                                  and not ts[self.members.index(self.leader)].is_alive()):
                                # P826：队长自己的线程已结束但没走到（P714 放弃），其余人最多再等 120 秒就一起退出，
                                # 不让队长站在山坡上空等队员 5 分钟（19:20–19:25 在 Dragonmaw 警戒圈里被打死）
                                _gl = self.__dict__.setdefault("_p826_lead_gone", {})
                                if _gl.get("k") != t_start:
                                    _gl.clear()
                                    _gl.update(k=t_start, t=time.time())
                                _gcap = min(P693_DEPART_MAX, 120)
                                if time.time() - _gl["t"] >= _gcap:
                                    log(self.leader.a, f"[P826] 去 {npc_name}：队长已放弃（没走到）{_gcap} 秒，"
                                                       f"{m.name} 还没到，整队退出这趟行程，不再空等")
                                    m.a._cancel = True
                                    break
                                _dl_cap = _gl["t"] + _gcap
                            else:
                                _dl_cap = _dl
                        except Exception as ex695:   # noqa: BLE001
                            _dl_cap = _dl
                            log_every(self.leader.a, "p695err", 600, f"[P695] 队长到场后限时出错：{repr(ex695)[:80]}")
                        # P929：08:57:37 队长线程因「队友被打」结束后，主线程在这里 join 120 秒，期间谁也没跑 tick
                        # （breath_guard / P809 都不跑），队长 hp 21% 站在 Wetlands 湖边被 Fen Dweller 打死。
                        # 改成每 2 秒醒一次，给线程已结束、还在水里的人跑上岸逻辑
                        _p929_end = time.time() + min(120, max(1, min(_dl, _dl_cap) - time.time()))
                        while t.is_alive() and time.time() < _p929_end:
                            t.join(2)
                            _p929_idle_water_guard(self, ts)
                        # P478：队长自己卡住（买包行程 21:52–22:11 卡在 (-9316,-1851) 走了 19 分钟）也要按 P305 判走不到，不只管队员
                        if t.is_alive():
                            # P51 第 2 条：等人时每 2 分钟写一行，不再十几分钟没有日志
                            try:
                                _lp = ((getattr(m.a, "_last_status", None) or {}).get("pos") or {})   # goto 轮询时更新
                                _dd = round(dist((_lp["x"], _lp["y"]), pos)) if pos and _lp else "?"
                                # P826：_last_status 超过 60 秒没更新就是旧读数（线程已停时会显示「离目的地 0 码」），不当真
                                _lst826 = getattr(m.a, "_last_status_t", None)   # lib 没热更新到时没有这个属性，不判旧
                                if _lst826 and time.time() - _lst826 > 60:
                                    _dd = "?"
                            except Exception:   # noqa: BLE001
                                _dd = "?"
                            log(self.leader.a, f"去 {npc_name}：等 {m.name}（离目的地 {_dd} 码，"
                                               f"已 {round((time.time() - t_start) / 60)} 分钟）")
                            if isinstance(_dd, (int, float)):
                                # P369：原来每 5 分钟只要靠近 >20 码就重置，落后者 15 分钟只走 145 码（529→384）也一直等满。
                                # 改成每 5 分钟要靠近 >100 码才算有进展（正常步行 5 分钟约 2000 码）
                                if _best_d - _dd > 100 or _best_d >= 1e9:
                                    _best_d, _best_t = _dd, time.time()
                                elif (time.time() - _best_t >= (180 if _dd > 1500 else 300)   # P374：离目的地 >1500 码最多等 3 分钟
                                      and (not (m.st or {}).get("combat")
                                           # P375：combat 标记为真时原来永远不判超时（19:37 起等了 11 分钟）；
                                           # 加硬上限 360 秒，不看 combat
                                           or time.time() - _best_t >= 360)):
                                    log(self.leader.a, f"[P305] {m.name} 离 {npc_name} {_dd} 码，5 分钟没靠近"
                                                       f"（最近 {round(_best_d)} 码），判走不到，不再等")
                                    m.a._cancel = True
                                    break
            stuck = [m.name for m, t in zip(self.members, ts) if t.is_alive()
                     and (only is None or m.name in only or m is self.leader)]
            if stuck and pos:
                # P677：goto 内「赶路太慢 → maybe_fly」把全队飞到了目的地，但步行线程还在走当前 leg，
                # 34 分钟后被记「走不到」封 2 小时，P619 也不再选它起飞。写 skip 前用实时位置复核，
                # 离 pos ≤30 码的算已到，从 stuck 去掉并记 reached
                try:
                    _still = []
                    for m in self.members:
                        if m.name not in stuck:
                            continue
                        _sp = ((m.status() or {}).get("pos") or {})
                        if _sp and dist((_sp.get("x", 0), _sp.get("y", 0)), pos[:2]) <= 30:
                            reached[m.name] = True
                            m.a._cancel = True      # 打断还在走的线程
                            log_every(self.leader.a, f"p677:{npc_name}:{m.name}", 300,
                                      f"[P677] {m.name} 实际已在 {npc_name} 旁（飞行落地），不算没走到")
                        else:
                            _still.append(m.name)
                    stuck = _still
                except Exception as ex677:   # noqa: BLE001
                    log_every(self.leader.a, "p677err", 600, f"[P677] 实时位置复核出错：{repr(ex677)[:80]}")
            if stuck:
                log(self.leader.a, f"去 {npc_name}：{', '.join(stuck)} {round((time.time() - t_start) / 60)} "
                                   f"分钟还没走到，不再等")
                for m in self.members:
                    if m.name in stuck and m is not self.leader:
                        m.a._cancel = True       # 打断他的寻路（release 时清掉）
                # P89 重开第 3 条：超时没走到的 NPC 2 小时内不再专程去（B 02:17 放弃 Kelv Sternhammer，02:33 又去）
                # P375：队长已经走到并办完事的 NPC（19:37 刚在 Verner 交完任务）不封：只是个别落后队员没到，
                # 封了会挡住之后回这个 NPC 交任务
                if reached.get(self.leader.name):
                    log(self.leader.a, f"{npc_name}：队长已到场，只有 {', '.join(stuck)} 落后，不封这个 NPC")
                else:
                    _dur681, _grp681 = 7200, [npc_name]
                    try:     # P681：训练师走不到第一次只封 20 分钟，并把同点 60 码内同 subname 的训练师一起封；2 小时内第 2 次才封 2 小时
                        _t681 = next((t for c in R._trainers.values() for t in (c.get("trainers") or [])
                                      if t.get("npc") == npc_name and t.get("x") is not None), None)
                        if _t681:
                            _f681 = self.__dict__.setdefault("_p681_fail", {})
                            _k681 = (round(_t681["x"] / 60), round(_t681["y"] / 60))
                            _n681 = time.time()
                            _dur681 = 7200 if _n681 - _f681.get(_k681, 0) < 7200 else 1200
                            _f681[_k681] = _n681
                            _grp681 = [t.get("npc") for c in R._trainers.values() for t in (c.get("trainers") or [])
                                       if t.get("npc") and t.get("map") == _t681.get("map") and t.get("x") is not None
                                       and t.get("subname") == _t681.get("subname")
                                       and dist((t["x"], t["y"]), (_t681["x"], _t681["y"])) <= 60]
                            if npc_name not in _grp681:
                                _grp681.append(npc_name)
                    except Exception as ex681:   # noqa: BLE001
                        log_every(self.leader.a, "p681err", 600, f"[P681] 训练师封禁分级出错：{repr(ex681)[:80]}")
                    for _n in _grp681:
                        skip[_n] = max(skip.get(_n, 0), time.time() + _dur681)
                    log(self.leader.a, f"{npc_name} 记为走不到，{_dur681 // 60} 分钟内不再专程去")
                    if len(_grp681) > 1:
                        log(self.leader.a, f"[P681] 同点同职业训练师一并记为走不到：{', '.join(_grp681)}（{_dur681 // 60} 分钟）")
            # 2026-11-21：办事期间排队的「交给附魔师分解」在所有人办完后依次当面交易（办事时队员的锁都被
            # grab_followers 占着，原来在 one() 里直接 trade 一律拿不到锁，20 秒超时报「失败」）
            try:
                _flush_de_queue(self)
            except Exception as ex:   # noqa: BLE001
                log(self.leader.a, "disenchant trade error:", repr(ex)[:80])
            # P27：全队都没走到算一趟失败；同一个 NPC 连续 2 趟失败，30 分钟内不再去（写盘，重启也保留）
            fails = self.__dict__.setdefault("_npc_fails", {})
            if reached and not any(reached.values()):
                if pos:     # P294：记下步行没走到的目的地，maybe_fly 下次去同一处时改飞
                    _wf = [w for w in self.__dict__.setdefault("_walk_fail", []) if time.time() - w[1] < 3 * 3600]
                    _wf.append(((pos[0], pos[1]), time.time()))
                    self._walk_fail = _wf[-20:]
                fails[npc_name] = fails.get(npc_name, 0) + 1
                if pos and _gave_up(pos):
                    fails[npc_name] = 2           # P67：寻路已判定走不到（15 分钟 ≥3 次 unreachable），一趟就停
                if fails[npc_name] >= 2:
                    fails[npc_name] = 0
                    skip[npc_name] = time.time() + (FM_SKIP_MAX if _is_fm(npc_name) else 1800)
                    log(self.leader.a, f"{npc_name} 连续 2 趟没走到，30 分钟内不再去")
                    self.save()
            elif any(reached.values()):
                fails.pop(npc_name, None)
            return results
        finally:
            self.release(got)

    def needs_for(self, qid):
        """Unfinished objectives for one quest, unioned over members."""
        out = {}
        try:   # P65：objective_targets 按这个上限排序来源（上限内的低级怪先打）
            cap = party_level(self) + getattr(RC.book(self), "MOB_LEVEL_ABOVE", 2)
        except Exception:   # noqa: BLE001
            cap = 99
        for m in self.members:
            m._mob_cap = cap
            m._rare_src = _rare_mob          # P75：任务来源里的稀有/精英怪不当后备刷新点
            for q in Q.quest_log(m):
                if q["id"] != qid or q.get("status") != "incomplete":
                    continue
                for kind, name, more, area in Q.objective_targets(m, q):
                    c, a = out.get((kind, name), (0, None))
                    out[(kind, name)] = (c + more, a or area)
        return out



_DB_PATH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "data", "classic.db")
_SPAWN_CACHE = {}


def _db_rows(map_id, name):
    key = (map_id, name)
    if key not in _SPAWN_CACHE:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            _SPAWN_CACHE[key] = db.execute(
                "SELECT c.position_x, c.position_y, c.position_z, c.spawntimesecsmin FROM creature c "
                "JOIN creature_template t ON t.entry = c.id WHERE t.name = ? AND c.map = ?",
                (name, map_id)).fetchall()
        except Exception:   # noqa: BLE001
            _SPAWN_CACHE[key] = []
    return _SPAWN_CACHE[key]


def db_spawns(map_id, name):
    """Server DB spawn points of a creature (by exact name) on this map."""
    return [[x, y, z] for x, y, z, _ in _db_rows(map_id, name)]


def db_respawn(map_id, name):
    rows = _db_rows(map_id, name)
    return min((r[3] or 0) for r in rows) if rows else 0



def loot_method_for(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.loot_method_for(*a, **k)


_LOOT_SRC = {}


def loot_sources(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.loot_sources(*a, **k)


def matches(e, kind, name):
    n = e["name"].lower()
    if kind == "kill":
        return n == name.lower()
    if kind == "object":
        return e.get("kind") == "object" and (e.get("quest_objective") or name.lower() in n)
    if kind == "collect":
        if e.get("kind") == "object":
            return bool(e.get("quest_objective"))
        return n in loot_sources(name) or any(w.lower() in n for w in Q.item_words(name)) or n == name.lower()
    return False


MAX_MOB_ABOVE = 2          # don't pull mobs more than this many levels above the party level (party_level)
_PARTY_MIN_LVL = {"v": 99}


def attackable(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting.attackable(*a, **k)


SURFACE_STEP = 6.0       # 用户 2026-11-25：水下开打时往上游这么多码（湖框里直接游到水面）


def _surface_in_fight(m, st):
    """用户 2026-11-25「如果已经在水里开打，先浮到水面上再打」：战斗中、在游泳、头在水下（有呼吸条）时，
    先原地往上游到水面再打（湖框里游到 LAKE_SURFACE_Z，别处往上 SURFACE_STEP 码），不在水下边憋气边打。
    呼吸条消失（头出水）就照常打；每 4 秒最多发一次移动。返回 True 表示这一 tick 用来上浮。"""
    try:
        if not st.get("swimming") or not (st.get("combat") or st.get("attacker_details")):
            return False
        if T._breath_pct(st) is None:                        # 头在水面上：照常打
            return False
        p = st.get("pos") or {}
        if not p:
            return False
        if time.time() - getattr(m, "_surf_t", 0) < 4:
            return True
        m._surf_t = time.time()
        _inwet, _surf = getattr(T, "in_wet_nogo", None), globals().get("LAKE_SURFACE_Z", 57.0)
        z = _wsurf(m.map, (p["x"], p["y"]), _surf) if (_inwet and _inwet(m.map, (p["x"], p["y"]))) else p["z"] + SURFACE_STEP
        if z <= p["z"] + 0.5:
            return False
        m.a.call("move_to", x=p["x"], y=p["y"], z=z)
        log_every(m.a, "surface", 20, f"[上浮] 在水下开打（呼吸 {round(T._breath_pct(st) or 0)}%），"
                                       f"先游到水面 z {round(z, 1)} 再打")
        return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "surface_err", 300, f"[上浮] 出错：{repr(ex)[:100]}")
        return False


SHARE_EVERY = 60          # 用户 2026-11-25：每这么多秒看一次有没有多出来的任务物品可以分
SHARE_R = 40              # 双方都在队长这么近内才交易（不为分物品专门跑路）


_REPEAT_Q = globals().get("_REPEAT_Q") or {}


def _repeat_reward(qid):
    """可重复任务（SpecialFlags & 1）的奖励物品 id；不是可重复任务或没有物品奖励返回 None。"""
    if qid not in _REPEAT_Q:
        r = None
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            row = db.execute("SELECT SpecialFlags, RewItemId1 FROM quest_template WHERE entry = ?", (qid,)).fetchone()
            db.close()
            if row and (row[0] or 0) & 1 and row[1]:
                r = int(row[1])
        except Exception:   # noqa: BLE001
            r = None
        _REPEAT_Q[qid] = r
    return _REPEAT_Q[qid]


def bandage_cloth_share(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.bandage_cloth_share(*a, **k)


def drop_spare_repeatables(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.drop_spare_repeatables(*a, **k)


def group_share_quest_items(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.group_share_quest_items(*a, **k)


def _revive_bad_attackers(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._revive_bad_attackers(*a, **k)


def _goto_then_ashore(m, pos, tol):
    """P616：12:51 灯塔赶路，队长放弃跟随后 gather 各自直走，goto 在水里被 P376/P506 停下（_swim_stop）后线程就结束，
    没人再跑 breath_guard，两人在 z -1.9 溺水（110 秒没任何日志）。goto 返回后人还在水里且头在水下，
    就在这个线程里继续跑 breath_guard 直到出水（最多 90 秒），再把控制权交回。"""
    goto(m.a, *pos, tol=tol, timeout=60)
    try:
        t0 = time.time()
        while time.time() - t0 < 90:
            st = m.status()
            if not st.get("swimming") or (st.get("life") or {}).get("state", "alive") != "alive":
                break
            if T._breath_pct(st) is None:
                break                              # 头在水面上：水面游泳不会溺水（P317），交回
            if not T.breath_guard(m, st):
                time.sleep(1)
        else:
            log(m.a, "[P616] 上岸循环 90 秒仍在水里，交回")
        if time.time() - t0 > 1:
            log_every(m.a, "p616ash", 10, f"[P616] goto 后在水里，跑 breath_guard 上岸 {round(time.time() - t0)} 秒")
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p616err", 60, f"[P616] 上岸循环出错：{repr(ex)[:100]}")


def _p929_idle_water_guard(party, ts):
    """P929：办事行程里线程已结束（放弃 / 被打断）的成员，在主线程等别人时没人给他跑 tick。
    他在水里就跑 breath_guard，水里有怪在打（不管血量）就跑 P809 先游向岸。
    shortcut：只管 swimming 的人；岸上被打的不在这里处理（仍靠行程结束后的 tick）。一次调用最多游一步，不阻止等待。"""
    try:
        for x, t in zip(party.members, ts):
            if t.is_alive() or not party._alive(x):
                continue
            st = x.status() or {}
            if not st.get("swimming"):
                continue
            hit = T.breath_guard(x, st)
            if not hit:
                # P809 只在血 <80% 时触发；线程已停的人在水里被打不该还手，先上岸，所以把血量压到阈值下
                hit = T.p809_shore_first(x, dict(st, hp_pct=min(st.get("hp_pct") or 100, T.P809_HP - 1)))
            if hit:
                log_every(x.a, "p929idle", 10, f"[P929] 行程线程已结束、{x.name} 在水里（血 {st.get('hp_pct')}%），"
                                              f"等人期间先游向岸，不站在水里")
    except Exception as ex:   # noqa: BLE001
        log_every(party.leader.a, "p929err", 300, f"[P929] 等人时水里上岸出错：{repr(ex)[:80]}")


P924_ASHORE_S = 45      # P924：接管时让水里的人上岸，最多等这么久，到点照常继续（不阻止全队办事）


def _p924_ashore_first(party, got):
    """P924：Wetlands 02:39:24 队长 grab_followers 后全队读炉石，a5 呼吸 37% 被锁在 hold 里（breath_guard 没人跑），34 秒后溺水；
    a3 同样 02:40:38 死在 hold 期间。接管时（队长 + 已拿到锁的队员）有人在水里且头在水下，就并行跑 breath_guard 直到出水，
    最多 P924_ASHORE_S 秒；到点只记日志、不阻止后续动作。"""
    mem = [x for x in [party.leader] + list(got) if x is not None]

    def _one(x):
        t0 = time.time()
        while time.time() - t0 < P924_ASHORE_S:
            st = x.status()
            if not st.get("swimming") or (st.get("life") or {}).get("state", "alive") != "alive":
                return
            if T._breath_pct(st) is None:
                return                             # 头在水面上：不会溺水（P317）
            if not T.breath_guard(x, st):
                time.sleep(1)
        log(x.a, f"[P924] 接管时在水里上岸 {P924_ASHORE_S} 秒仍没出水，照常继续")

    wet = [x for x in mem if (x.st or {}).get("swimming") and T._breath_pct(x.st) is not None]
    if not wet:
        return
    log(party.leader.a, f"[P924] 全队办事接管时 {', '.join(x.name for x in wet)} 在水里且呼吸在掉，先上岸再办事")
    ts = [threading.Thread(target=_one, args=(x,)) for x in wet]
    [t.start() for t in ts]
    [t.join() for t in ts]


def common_tick(m, party):
    """Survival + class duties. Returns True if the tick was consumed."""
    st = m.status()
    # P117：15:27–15:38 服务器故障时 status 的 level / hp_pct 是 None，下面的比较抛 TypeError 刷了 282 条。
    # 状态不完整（又不是死亡 / 灵魂）时这一 tick 直接跳过
    if isinstance(st, dict) and st.get("pos") is not None and \
            any(k in st and st[k] is None for k in ("level_num", "hp_pct")) and \
            (st.get("life") or {}).get("state") in (None, "alive"):
        log_every(m.a, "status_none", 60, f"[服务器] {m.name} 状态不完整（level={st.get('level_num')} "
                                          f"hp_pct={st.get('hp_pct')}），跳过本轮")
        time.sleep(3)
        return True
    if st.get("flying"):
        # P122：17:08 法师在飞往 Thelsamar 的空中，follower_tick「规划路线追上队长」发 move_to，补 buff / 绷带
        # 报 code 58 NOT_ON_TAXI，最后落在 (-5419,-2552,466) 的山上。飞行中什么都不做（不追队长、不施法），等落地
        if getattr(m, "_following", False):
            m._following = False
        log_every(m.a, "inflight", 120, "[飞行] 在空中，落地前不追队长、不施法")
        time.sleep(3)
        return True
    if st.get("map") == 369:                      # 在矿道地铁地图里、又不是正在坐地铁：先走出去
        try:
            import importlib
            import tram as _tram
            if _os.path.getmtime(_tram.__file__) != getattr(_tram, "_mt", None):
                _tram = importlib.reload(_tram)
                _tram._mt = _os.path.getmtime(_tram.__file__)
            if _tram.rescue(m, party):
                m._p765_tram = time.time()        # P765：出站后去附近药水商人补药水
                return True
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "tram_rescue", 120, f"[地铁] 出站出错：{repr(ex)[:100]}")
    elif time.time() - getattr(m, "_p765_tram", 0) < 600 and not st.get("combat"):
        m._p765_tram = 0                          # P765：地铁到站后（铁炉堡出站口离 Soolie Berryfizz 约 80 码）补药水，只试一次
        potion_stop(m, "地铁出站")
    try:      # P783：飞行落地 / 走到任一药水商人 250 码内、药水 <3 就补（原来只有银行 / 清包 / 地铁出站三个入口，Thelsamar 都不触发）
        if not st.get("combat") and time.time() - getattr(m, "_p783_t", 0) > 20 and m.map is not None:
            m._p783_t = time.time()
            if _potion_count(m) < P487_POTION_TARGET and potion_vendors(m.map):
                potion_stop(m, "落地/路过药水商人")
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p783err", 600, f"[P783] 路过补药水出错：{repr(ex)[:80]}")
    if (st.get("life") or {}).get("state") == "dead" and await_res(m, party):
        return True
    if m.handle_death():
        return True
    if _surface_in_fight(m, st):         # 用户 2026-11-25：在水里开打，先浮到水面再打
        return True
    if T.breath_guard(m, st):            # 防溺水
        return True
    if T.p809_shore_first(m, st):        # P809：水里被打血 <80% 先上岸再还手（早于撤退令分支，_no_attack_until 不挡上岸）
        return True
    if T.p510_ashore(m, st):             # P510：水里游久了 / 湖框水面上、没被打时先上岸，不协助 / 拉怪 / 拾取
        return True
    if _high_zone_guard(m, party, st):   # 用户 2026-11-22：走进高等级区域就退回来
        return True
    if post_res_recover(m, party):       # 复活后先回满再追队伍
        return True
    _revive_bad_attackers(m, st)                 # P230：被误标成「残留攻击者」、其实贴在身上打我的怪，解除标记
    if not st.get("combat"):
        try:
            Q.abandon_gray(m)            # 用户 2026-11-23「自动放弃灰色任务」（5 分钟查一次）
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "gray_err", 600, f"放弃灰色任务出错：{repr(ex)[:100]}")
    near_att = [x for x in (st.get("attacker_details") or []) if (x.get("distance") or 99) <= 40
                and not T.is_bad(x.get("id"))]            # P66：服务器残留的攻击者（视野里没有）不再 defend
    _hp_sample(m)                        # P184：血量采样放在所有分支之前，撤退 / 近身分支里也有 10 秒血量历史
    _p963_map_switch(m, party)           # P963：map 变了就清撤退状态（进副本后不再朝主世界坐标走）
    if _p960_dash_tick(m, party, st):    # P960：冲入口模式优先于 P948 固守 / 全队撤 / 协助（用户 2026-12-01「不准不让去副本」）
        return True
    _rt = getattr(party, "_retreat", None) if party is not None else None
    if _rt and time.time() < _rt[0] and m is not party.leader and not _p963_alone_inside(m, party) and not _p966_in_dungeon(m) and \
            (st.get("life") or {}).get("state") in (None, "alive") and not _p969_no_follow(m, _rt):     # P963：撤退点是主世界坐标，副本里的人不照撤；P969 B：虚弱期 / 离入口 >300 码的人不跟 P967 撤退令
        # P134 第 4 条：队长喊「全队撤」时队员（尤其治疗）停手一起撤到撤退点；被打的人自己也往撤退方向跑
        # P184：11:20:32 撤退 → 11:21:06 法师被 Dust Devil 追打到死（血量 100→0），这个分支每 tick 提前 return，
        # 到不了下面的 _strong_selfsave。撤退途中被高级/稀有怪追着打、10 秒掉 ≥20% 血时也自己背离怪跑
        if near_att and _strong_selfsave(m, party, near_att):
            return True
        # P357：16:30:49–16:32:58 战士离队长 814–920 码，队长喊撤 6 次，撤退点离战士几百码，goto timeout=15 走不到，
        # 战士仍留在 Riverpaw 点上打。离撤退点 >P357_FAR 码且身边有攻击者时，不往撤退点走，背离攻击者撤 P357_D 码脱离
        _r576 = _p576_escape(m, near_att, party=party) if near_att else None      # P576：撤退令下先放职业脱离技能；都在冷却就原地打（下面落到战斗分支）
        if near_att and _r576 != "hold" and dist(m.pos, (_rt[1], _rt[2])) > P357_FAR and _p357_back_off(m, party, near_att, _rt):
            return True
        if _r576 != "hold" and dist(m.pos, (_rt[1], _rt[2])) > 8:
            log_every(m.a, "retreatjoin", 20, f"[撤退] 队长喊撤（{_rt[4]}），停手跟着撤到 "
                                              f"{[round(_rt[1]), round(_rt[2])]}")
            if getattr(m, "_following", False):
                m.a.call("stop_follow")
                m._following = False
            m.a._no_attack_until = _rt[0]
            try:
                goto(m.a, _rt[1], _rt[2], _rt[3], tol=8, timeout=15, max_legs=2)
            except Exception:   # noqa: BLE001
                pass
            return True
    if st.get("combat") and near_att:
        _p776_retreat_futile(m, party)                 # P776：撤退令生效 25 秒血量仍在掉、队友 >40 码：取消撤退令允许还手
        _r948 = _p948_siege(m, party, near_att)        # P948：Moonbrook 营围攻就地收缩固守，不撤（出口条件成立才撤来路点）
        if _r948 is True:
            return True
        if _r948 == "fight":
            if _strong_selfsave(m, party, near_att):   # 自保（血 / 脱离技能）仍可插队
                return True
            m.defend()
            m.loot_nearby(40)
            return True
        if _strong_flee(m, party, near_att):           # P190：被 ≥+8 级 / 稀有怪打，立刻全队撤，不等掉血也不换目标拉仇恨
            return True
        if _strong_selfsave(m, party, near_att):       # P179
            return True
        if _p515_power_escape(m, party, near_att):    # 用户 2026-11-25：被打时打不打按在场队伍战力定
            return True
        if _p449_camp_escape(m, party, near_att):      # P449：落单在营地危险区内被打，背离攻击者撤
            return True
        if _p592_travel_selfsave(m, party, near_att):  # P592：赶路被攻击且落单 / 队友倒地，先自保再撤，不直接停下硬打
            return True
        if _retreat_to_leader(m, party, near_att):     # P94 第 2 条
            return True
        if _p473_mate_down_escape(m, party, near_att):  # P473：没治疗、队友倒地后被 ≥2 只怪围，不留在近身范围
            return True
        if _melee_selfsave(m, party, near_att):        # P200：近战/潜行 hp<40% 且 ≥2 只怪围，先保命
            return True
        # P588：2026-11-27 00:41 治疗离被围的盗贼 5 码，身上也有怪在打，一直走 defend()（fight 立刻返回 + 拾取），
        # heal_party 只在 _fight 循环末尾和脱战分支里调，盗贼 97→0 一次治疗都没有。队友掉血时先治疗再 defend
        try:
            if m.cls in T.HEAL_RULES and T.heal_party(m, party):
                log_every(m.a, "p588", 15, f"[P588] 身上有怪在打、队友需要治疗：先治疗 {getattr(m, '_last_heal_target', '?')}，不先 defend / 拾取")
                return True
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "p588e", 120, f"[P588] 战斗中治疗出错：{repr(ex)[:80]}")
        m.defend()
        m.loot_nearby(40)
        return True
    # attackers far away (stuck / leashing mob) don't keep us frozen in "combat"
    # 治疗职业：脱战时也给受伤的队友加血
    if T.heal_party(m, party):
        return True
    if T.res_party(m, party):   # P89 第 3 条：脱战后复活倒地的队友（P93：战斗标记残留不挡；真战斗上面已经 defend）
        return True
    # 遭遇战：队友被怪打了，我没进战斗也要去帮他清怪
    # 用户 2026-11-25「为什么队友没有进入战斗状态救援队友」「你的被动触发战斗的机制呢」：22:31:33–22:32:01 战士被 Dire Condor 打，
    # 圣骑士身上是残留的战斗标记（没有怪在打他），原来这里要求 not combat，整段协助被跳过，落到下面「战斗标记残留，继续行动」走开了。
    # 改成：只要自己没在被打（上面 near_att 为空才会走到这里），就去协助
    # P657：撤退令有效期内不走「协助队友」分支（01:41:09 队长喊撤后 a3 仍「协助 Linyeshfour：攻击 Redridge Drudger」）
    _ret657 = False
    try:
        import watch as _W657
        _ret657 = _W657.retreat_active(m) or _W657.party_retreat_active(m, party)     # P904：队长喊的全队撤也算
        if _ret657:
            log_every(m.a, "p657assist", 20, f"[P657] 撤退令有效（{_W657.retreat_source(m)}），不协助队友")
    except Exception:   # noqa: BLE001
        _ret657 = False
    # P964：22:25:06 虚弱期的队长「协助 Linyeshtwo：攻击 Young Fleshripper」、22:17:42 起「过去帮忙」后被打死。虚弱期且身上没怪时整段协助关闭
    # （近处 / 赶过去两支都含）；期限＝虚弱结束（res_sick_left 到 0）自动解除；被怪盯上走上面的撤退分支，不受影响
    _sick964 = _p964_sick_idle(m)
    if _sick964:
        log_every(m.a, "p964assist", 60, f"[P964] 复活虚弱还剩 {round(res_sick_left(m))} 秒，身上没怪，不协助队友（不走近、不赶过去）")
    if not _sick964 and not _ret657 and not near_att and st.get("hp_pct", 100) >= 25 and (not _camp_hot(0, (m.pos[0], m.pos[1])) or _p557_mate_pinned(m, party) or (_p948_stay_on(party) and _p948_scope(m, party))):   # P948：入口营清路时 P447 关闭，改向坦克靠拢；P447：营地危险区内不协助（同 P314）；P557：队友被打且全队打得过时例外
        # 用户 2026-11-21「进战延迟非常高」：原来按队伍名单顺序找第一个在战斗的队友，治疗被围也要排在后面；
        # 现在先帮治疗 / 血少 / 被多只打的人，同等时帮离我近的
        def _need(x):
            n_att = len([a for a in x.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 40])
            xp = x.st.get("pos")
            d = dist(m.pos, (xp["x"], xp["y"])) if xp else 999
            return (-(2 if x.cls == "priest" else 0) - n_att - (1 if (x.st.get("hp_pct") or 100) < 50 else 0), d)
        _cc = party.__dict__.get("cc", {}) if party is not None else {}
        for x in sorted(party.members, key=_need):
            if x is m or not x.st.get("combat"):
                continue
            if x.map != m.map:      # P968：队友在别的地图（如队长在副本 map 36），两张图的坐标不能比距离，不协助、不算「离怪 N 码」
                log_every(m.a, "p968assist", 120, f"[P968] 协助 {x.name}：他在 map {x.map}，本人在 map {m.map}，不同图不协助（队友回到同图后自动恢复）")
                continue
            _adead = getattr(m, "_assist_dead", None)
            if _adead is None:
                _adead = m._assist_dead = {}
            _now_a = time.time()
            for _k in [k for k, t in _adead.items() if t < _now_a]:
                _adead.pop(_k, None)
            atts = [a for a in x.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 40
                    and not T.is_bad(a.get("id"))      # 标成够不到的怪 fight() 会立刻返回，别每秒刷「协助」
                    and not T.sapped(a.get("id")) and _cc.get(a.get("id"), 0) < _now_a   # 被变羊 / 闷棍的不打（会把控制打破）
                    and a.get("id") not in _adead]     # P193：刚协助过、fight 立刻返回的目标（已被队友打死）60 秒内不再选
            if not atts:
                continue
            a = min(atts, key=lambda a: a.get("distance") or 99)
            if _p450_zone_block(m, party, atts, a):
                continue
            # P480：目标怪在 Lake Everstill 湖框里、自己不在框内时不赶过去协助（22:29:54 在湖框内协助战斗，游泳 41 秒、呼吸 62%）
            if a.get("pos") and (T.in_wet_nogo(m.map, a["pos"]) or T.mob_in_water(m.map, a["pos"])) and not T.in_wet_nogo(m.map, m.pos):
                log_every(m.a, "p480assist", 60, f"[P480] {x.name} 在湖框内被 {a.get('name')} 打，不下水协助")
                continue
            if _strong_mob(party, a):
                _note_strong_alert(party, a.get("pos"), a.get("name") or "")   # P178
                # P121：16:51:31 牧师「协助 Linyeshone：攻击 Foe Reaper 4000」后被围死。高级/稀有怪不协助
                log_every(m.a, f"nohelp:{a.get('id')}", 30, f"[撤退] {x.name} 在被 {a.get('name')} 打（高级/稀有），不协助")
                continue
            # P194：协助的目标在高级/稀有怪（Dust Devil）出没点 STRONG_SPOT_R 码内，且自己没被它打，就不过去
            # （14:34 协助 Linyeshfour / Linyeshfive 打 Young Fleshripper / Goretusk 把人带进游荡圈，14:35 / 14:36 连死 2 人）
            # 用户 2026-11-23：我已经在被打的队友 45 码内（同一片怪里）还不协助，等于看着队友死（Redridge 14:38 起多次）；
            # 这条只拦「从远处过去会把自己带进出没圈」的协助
            if a.get("pos") and _near_strong_spot(party, a["pos"], STRONG_SPOT_R) and dist(m.pos, a["pos"]) > 45 \
                    and not any(b.get("id") == a.get("id") for b in st.get("attacker_details") or []) \
                    and not _p557_mate_pinned(m, party):     # P557：全队打得过眼前的怪就协助，不看出没点距离
                log_every(m.a, f"nohelpspot:{a.get('id')}", 30,
                          f"[P194] {x.name} 在打 {a.get('name')}，位置在高级/稀有怪出没点 {STRONG_SPOT_R} 码内，不协助")
                continue
            if a.get("pos") and dist(m.pos, a["pos"]) <= 45:
                log(m.a, f"协助 {x.name}：攻击 {a.get('name')}")
                _t_as = time.time()
                _ok_as = m.fight(a["id"], timeout=45)
                if time.time() - _t_as < 3:
                    # P193：13:15–13:44 同一只已被队友打死的 Goretusk 被「协助」98 次（一分钟最多 33 次），fight 立刻返回，
                    # 下个 tick 又选它。第 73 轮复查：fight() 对已死目标返回 True（actions.py:203），原来的
                    # 「not _ok_as」条件永远不触发 → 不论返回值，3 秒内就结束的协助，这个目标 60 秒内不再选
                    _adead[a["id"]] = time.time() + 60
                m.loot_nearby(40)
                return True
            # P135 第 1 条：20:30–20:32 队长被 2 只同级怪围了 2 分钟，牧师离他 140 码、潜行者 167 码，
            # 原来只协助 45 码内的怪，两人没动。队长被打时，离怪 45–ASSIST_FAR_R 码的队员先跑过去再协助
            # 第 44 轮：20:59/21:02 A、21:02-21:07 B 都是「赶过去」后 20-40 秒死，改成：离怪 ≤ASSIST_FAR_R 码照旧；
            # 更远只在怪 ≤1 只且自己血 ≥80% 时才去
            _far_r = ASSIST_FAR_R if len(atts) > 1 or st.get("hp_pct", 100) < 80 else ASSIST_FAR_SOLO_R
            # P956：18:18 单怪 + 血 ≥80% 走 100 码半径，刚复活的战士从 98 码赶去，进了 60 分钟内已死过人的怪群，37 秒后死。
            # 目标 150 码内 60 分钟已死 ≥2 人次，或队伍最低 <27 级且怪等级 ≥队伍最低 −1 时，半径收回 ASSIST_FAR_R；
            # 期限：死亡登记 60 分钟自然过期；等级条件队伍最低到 27 级自动失效。出错只记日志，不改半径。
            if _far_r > ASSIST_FAR_R and a.get("pos"):
                try:
                    _why956 = None
                    if _recent_deaths_near(a["pos"][0], a["pos"][1], 3600, 150) >= 2:
                        _why956 = "目标 150 码内 60 分钟已死 ≥2 人次"
                    else:
                        _ml956 = _min_lvl(party) or 99
                        if _ml956 < 27 and (a.get("level") or 0) >= _ml956 - 1:
                            _why956 = f"队伍最低 {_ml956} 级 <27，怪 {a.get('level')} 级"
                    if _why956:
                        _far_r = ASSIST_FAR_R
                        log_every(m.a, "p956", 60, f"[P956] 协助 {x.name}：{a.get('name')} 离我 {round(dist(m.pos, a['pos']))} 码，{_why956}，半径收回 {ASSIST_FAR_R}")
                except Exception as ex956:   # noqa: BLE001
                    log_every(m.a, "p956err", 600, f"[P956] 协助半径检查出错：{repr(ex956)[:80]}")
            if x is party.leader and a.get("pos") and not m.st.get("swimming") \
                    and not _in_camp_zone(m.map, a["pos"]) \
                    and dist(m.pos, a["pos"]) <= _far_r and time.time() - getattr(m, "_farassist_t", 0) > 15:
                m._farassist_t = time.time()
                log(m.a, f"协助 {x.name}：他被 {a.get('name')} 打，离我 {round(dist(m.pos, a['pos']))} 码，赶过去")
                if getattr(m, "_following", False):
                    m.a.call("stop_follow")
                    m._following = False
                try:
                    goto(m.a, a["pos"][0], a["pos"][1], a["pos"][2] if len(a["pos"]) > 2 else m.pos[2],
                         tol=25, timeout=40, max_legs=3)
                except Exception:   # noqa: BLE001
                    pass
                return True
    if st.get("combat"):                  # 战斗标记残留但没有攻击者：不能卡住，继续正常行动
        # P705：残留战斗标记只是「走路别被打断」，不是撤退令；写独立属性，lib.attacked 读它，watch.retreat_active 不认
        m.a._stale_combat_until = time.time() + 20   # and don't let the walk keep aborting for it
        if time.time() - getattr(m, "_stale_log", 0) > 60:
            m._stale_log = time.time()
            log(m.a, "战斗标记残留（无攻击者），继续行动")
    # 战斗结束：先拾取附近所有尸体（不管是谁打死的），再做别的事
    m.loot_nearby(40)                       # also equips upgrades deferred from combat
    if getattr(m, "_set_on", False):
        wear_tank_set(m, False)
    if time.time() - getattr(m, "_bag_check", 0) > 30:
        m._bag_check = time.time()
        equip_bags(m)                       # 捡到背包立即装上（脱战后）
    if time.time() - getattr(m, "_eq_check", 0) > 120 and not m.st.get("combat"):
        m._eq_check = time.time()
        m.equip_upgrades()                  # 定时检查：包里有更好的装备就换上
    if time.time() - getattr(m, "_itemq_check", 0) > 300 and not m.st.get("combat"):
        m._itemq_check = time.time()
        try:                                # 包里的「触发任务」物品（Westfall Deed 等）右键接任务
            import quests as _Qi
            _inv = m.a.call("inventory")
            _Qi.start_item_quests(m, _inv.get("items") if isinstance(_inv, dict) else [])
        except Exception as ex:   # noqa: BLE001
            log(m.a, "item quest error:", repr(ex)[:80])
    if time.time() - getattr(m, "_dur_check", 0) > 300 and not m.st.get("combat"):
        m._dur_check = time.time()
        low = durability_low(m, 0.15)
        log_every(m.a, "durchk", 1800, f"[耐久] 定时检查：{'有装备低于 15% 或已坏' if low else '正常'}")   # P33
        if low:                             # 耐久快没了（或武器已坏）：让队长尽快带去修
            if not getattr(m, "_repair_now", False):
                log(m.a, "装备耐久不足 15%（或武器已坏），需要尽快修理")
            m._repair_now = True
    # P578：野外路过有修理的商人（60 码内）就顺手修，不等耐久 <15% 才报警去修；出错只记日志
    try:
        if not m.st.get("combat") and not m.st.get("dead"):
            if town_repair(m, walk=60, gap=60):
                log_every(m.a, "p578rep", 300, "[P578] 路过修理商（60 码内），顺手修理了装备")
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p578err", 600, f"[P578] 路过修理出错：{repr(ex)[:80]}")
    if m.level >= 10 and not m.st.get("combat") and \
            (m.level != getattr(m, "_talent_lvl", 0) or time.time() - getattr(m, "_talent_t", 0) > 600):
        m._talent_lvl, m._talent_t = m.level, time.time()
        try:
            learn_talents(m)                # 10 级起：按攻略路线把天赋点加完
        except Exception as ex:   # noqa: BLE001
            log(m.a, "talent error:", repr(ex)[:80])
    if P.fire_guard(m):                    # 用户 2026-11-20：不站在篝火上（掉血会打断生活技能）
        return True
    if P.gather_nearby(m):                 # 路过的矿点 / 草药 / 可剥皮的尸体
        return True
    MAT.apply_buff_items(m)                # 近战：磨刀石 / 护甲片
    # 有人在吃喝时，其他人也趁机把血蓝补满，全队都恢复后再继续
    others_resting = bool(party.resting - {m.name}) and not low_level_mode(party)
    hp_th, mana_th = RC.param(m, "REST_HP", 55), RC.param(m, "REST_MANA", 35)
    if m.rest(*((85, 80) if others_resting else (hp_th, mana_th))):
        party.resting.add(m.name)
        return True
    party.resting.discard(m.name)
    if others_resting and not m.st.get("combat"):
        # 用户 2026-11-20：队友在吃喝、自己已经满了：趁这段时间用包里的材料做东西练专业（crafting.py）
        try:
            import importlib
            import crafting as _cr
            if _os.path.getmtime(_cr.__file__) != getattr(_cr, "_mt", None):
                _cr = importlib.reload(_cr)
                _cr._mt = _os.path.getmtime(_cr.__file__)
            if _cr.tick(m, party, budget_s=20):
                return True
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "craft_err", 600, f"[练专业] 出错：{repr(ex)[:100]}")
    m.events()
    S.keep_aura(m)
    S.buff_party(m, party)
    S.conjure_and_share(m, party)
    return False


def accept_fn(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.accept_fn(*a, **k)


def turnin_fn(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.turnin_fn(*a, **k)


def turnin_accept_fn(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.turnin_accept_fn(*a, **k)


def group_quest_plans(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.group_quest_plans(*a, **k)


NEAR_TURNIN = 150       # 已完成任务的交付人就在这么近时，先交任务再做别的（买东西、开飞行点、炉石）


def near_turnin(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.near_turnin(*a, **k)


def group_accept(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.group_accept(*a, **k)


FILL_RADIUS = 300      # P13: only detour this far to let a teammate pick up a quest they missed
FILL_RECENT_S = 1800   # 全队刚接（这么久以内）的任务有人没接到：优先回去补
FILL_RECENT_RADIUS = 1500
FILL_GIVEUP = 2        # P152：同一个人到了发任务 NPC 面前这么多次都没接到同一个任务，就不再补接
CATCH_LV = (10, 13)    # 用户 2026-11-21：高等级的人支援低等级的人，把西部荒野 10–13 级任务的进度追平
CATCH_GAP = 2          # 比队里最高等级低这么多级以上的人算「低等级」
CATCH_RADIUS = 400     # 追平任务：发任务的 NPC 在这么远内才全队过去帮他接（用户 2026-11-22：只做附近的，
                       # 不为 10 级任务跑回暴风城 / 闪金镇；原 1500）
CATCH_TURNIN_FAR = 400  # 只有低等级成员用得上的低级任务：交任务的人在这么远外，不专程去交，路过再交


QUEST_ABOVE = 2        # 用户 2026-11-23「卖鱼任务明显太困难」：任务等级比队伍等级高这么多级以上不当目标（Selling Fish 21 级 vs 队伍 17）
PICKUP_R = 800         # 附近有合适等级、还没接的任务：发任务 NPC 在这么远内就全队去接
PICKUP_LV = (-3, 2)    # 「合适等级」：队伍等级 −3 … +2

# 用户 2026-11-25「恶狼成群这个任务，法师和圣骑士为什么没有去接」：两人任务日志都 20/20（1.12 上限），05:31 到了 Lars 面前
# 接不了，bot 不知道原因。① 接 / 补接前先看日志：满了就先放弃价值最低的未完成任务腾位置；② 日志满（放不掉）或等级不够的
# 人不算「缺这个任务」；③ 日志快满、已完成没交的又多时，交任务不再按「不专程去」类规则跳过。
QUEST_LOG_MAX = 20     # 1.12 任务日志上限
DROP_TOO_HIGH = 4      # 任务等级比队伍高这么多级以上：现在做不了，可以放弃
DROP_DROPPED_S = 6 * 3600   # 放弃过的任务这么久内不再接回来
LOG_PRESSURE = 19      # 日志 ≥ 这么多个任务
DONE_PRESSURE = 3      # 且已完成没交的 ≥ 这么多：交任务提优先级
DONE_MAX = 4           # 用户 2026-11-25「不要长期挂着那么多能交但是未交的任务」：已完成没交的 ≥ 这么多（不论日志多满）
DONE_AGE_S = 40 * 60   # 或者有一个已完成的任务挂了这么久还没交


def log_room(x):
    """x 的任务日志还剩几格。"""
    return QUEST_LOG_MAX - len(Q.quest_log(x))


_PREREQ_OF = {}


def _prereq_of(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._prereq_of(*a, **k)


_CLASS_Q = {}


def is_class_quest(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.is_class_quest(*a, **k)


def _droppable(m, party, x):
    """x 日志里可以放弃的未完成任务：[(排序键, qid, title, 原因)]，最该放弃的在前。
    已失败 > 任务等级比队伍高 ≥DROP_TOO_HIGH 级 > 目标在 FOCUS_FAR 码外又只给经验；已完成的、当前目标、用户指令里的不动。"""
    plv = party_level(party)
    keep = {getattr(party, "focus", None)}
    try:
        _o = cur_order(m, party, arm=False)
        keep |= set((_o or {}).get("left") or [])
    except Exception:   # noqa: BLE001
        pass
    holders = {}
    for y in party.members:
        for q in Q.quest_log(y):
            holders[q.get("id")] = holders.get(q.get("id"), 0) + 1
    try:                    # 副本任务（guide/data/dungeons.json）不放：要留着进本做
        _dg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "guide", "data", "dungeons.json")))
        keep |= {qq.get("id") for k, d in _dg.items() if not k.startswith("_") for qq in d.get("quests") or []}
    except Exception:   # noqa: BLE001
        pass
    out = []
    for q in Q.quest_log(x):
        qid, st = q.get("id"), q.get("status")
        if st == "complete" or qid in keep or is_class_quest(qid):    # 用户 2026-11-30：职业任务不能放弃
            continue
        lv = Q.quest_level(q)
        try:                            # P793：只要物品的声望类任务 QuestLevel 虚高，不按它判「太高」放弃
            lv = _p793_eff_level(qid, lv)
        except Exception:   # noqa: BLE001
            pass
        g = Q.guide().get(qid) or {}
        why, rank = None, None
        if st == "failed":
            why, rank = "已失败", 0
        elif g.get("next") or g.get("breadcrumb_for") or qid in _prereq_of():
            continue                    # 任务链的一环（后面还有任务）：放了就断链，不放
        elif lv and lv >= plv + DROP_TOO_HIGH:
            why, rank = f"{lv} 级比队伍 {plv} 级高 {lv - plv} 级，现在做不了", 1
        elif not g.get("reward_items") and not g.get("reward_choices"):
            try:
                d = _quest_near_dist(m, qid)
            except Exception:   # noqa: BLE001
                d = None
            if d is not None and d > FOCUS_FAR:
                why, rank = f"目标在 {round(d)} 码外、只给经验", 2
        if why:
            out.append(((rank, holders.get(qid, 0), -lv), qid, q.get("title"), why))
    out.sort()
    return out


def make_room(m, party, x, why_for, need=1):
    """x 的日志剩不到 need 格时放弃价值最低的未完成任务腾位置。返回腾完后是否够 need 格。"""
    room = log_room(x)
    if room >= need:
        return True
    dropped = party.__dict__.setdefault("_dropped_q", {})
    for _, qid, title, why in _droppable(m, party, x)[:need - room]:
        r = x.a.call("abandon_quest", quest=qid)
        if isinstance(r, dict) and r.get("error"):
            log(m.a, f"[腾日志] {x.name} 放弃 [{title}] 失败：{str(r.get('error'))[:100]}")
            continue
        dropped[(x.name, qid)] = time.time()
        room += 1
        log(m.a, f"[腾日志] {x.name} 任务日志 {QUEST_LOG_MAX - room + 1}/{QUEST_LOG_MAX}，为接 [{why_for}] 放弃 [{title}]（{why}）")
    Q.invalidate(x)
    return room >= need


def can_take(m, party, x, qid):
    """x 现在能不能接 qid：等级够，日志有空位或有可放弃的任务（只判断，不放弃）。"""
    g = Q.guide().get(qid) or {}
    if (x.level or 0) < (g.get("min_level") or 1):
        return False
    return log_room(x) > 0 or bool(_droppable(m, party, x))


P720_NEAR = 300     # P720：换区途中才专程去的交任务 / 补接点离队长距离上限


def _p720_wet_trip(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p720_wet_trip(*a, **k)


def _p720_far(m, party, pos, forced):
    """P720：换区途中，非用户指令的交任务 / 补接点离队长 >P720_NEAR 码就不专程去。"""
    try:
        return not forced and _p720_wet_trip(party) and dist(m.pos, pos) > P720_NEAR
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p720err", 600, f"[P720] 判断出错：{repr(ex)[:80]}")
        return False


def log_pressure(x, party=None):
    """交任务不再按「不专程去」类规则跳过的条件，满足一条就算：
    ① 日志 ≥LOG_PRESSURE 个且已完成没交的 ≥DONE_PRESSURE 个；② 已完成没交的 ≥DONE_MAX 个；
    ③ 有已完成的任务挂了 ≥DONE_AGE_S 秒（按这个人第一次被看到「已完成」算，交掉就清）。"""
    ql = Q.quest_log(x)
    done = [q.get("id") for q in ql if q.get("status") == "complete"]
    if len(ql) >= LOG_PRESSURE and len(done) >= DONE_PRESSURE or len(done) >= DONE_MAX:
        return True
    if party is None:
        return False
    seen = party.__dict__.setdefault("_held_done", {})
    now = time.time()
    for k in [k for k in seen if k[0] == x.name and k[1] not in done]:
        seen.pop(k)
    return any(now - seen.setdefault((x.name, qid), now) >= DONE_AGE_S for qid in done)


_BC815 = {}


def _p815_breadcrumb_target(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p815_breadcrumb_target(*a, **k)


def _p815_useless_for(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._p815_useless_for(*a, **k)


def fit_quests_nearby(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.fit_quests_nearby(*a, **k)


def group_pickup_fit(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.group_pickup_fit(*a, **k)


def _prereq_ok(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._prereq_ok(*a, **k)


def catch_up_quests(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.catch_up_quests(*a, **k)


def group_catch_up(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.group_catch_up(*a, **k)


def _p490_block(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p490_block(*a, **k)


def group_fill_missing(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.group_fill_missing(*a, **k)


FP_DISCOVER_R = 60      # 飞行管理员在这么近就过去开飞行点
FLY_MIN_SAVE = 200      # 飞过去至少比走路省这么多码才飞（用户 2026-11-25「先通过飞行点靠近目标，再导航过去」：原 700）
PICKUP_MAX_D = 1500     # P282：队员离队长超过这么远，队长出发前不回头接
GHOST_WAIT_S = 240      # P346：≥2 名队员死亡 / 灵魂时，队长出发长途行程前最多原地等这么久
FP_NEAR_START = 900     # 出发点这么远内要有全队都开过的飞行管理员（原 250：只有站在飞行点旁才会飞）
TRIP_ABORT_TTL = 300    # 「全队撤退 → 取消在途行程」的记录这么多秒后失效
FM_SKIP_MAX = 300       # 飞行管理员「走不到 / 路上撤退」最多封这么多秒（普通 NPC 是 30 分钟）


def _is_fm(npc_name):
    try:
        return any(f.get("npc") == npc_name for f in _FMS)
    except Exception:   # noqa: BLE001
        return False
FP_NEAR_DEST = 1200     # 目的地附近这么远内要有全队都开过的飞行管理员（原 300 → 600；用户 2026-11-25 先飞近再走，放到 1200）
FP_HZ_DEST_OK = 400     # 用户 2026-11-27「切换地图优先使用飞行点」：目的地离落地点这么近时，落地点在高等级区也照样飞


def _trail_approach(pos, here, near=8.0, back=10):
    """P618：高台上的 NPC（暴风城 Dungar Longdrink 在塔顶 z 110）本地网格 / 服务器寻路都上不去。
    在 trails.json 里找一条走通过、某个点离 pos 3D ≤near 码的轨迹，返回到达那个点为止的最后 back 个点里
    从离 here 最近的点开始的一段 [(x, y, z), ...]；找不到返回 []。"""
    try:
        t = _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "trails.json"), encoding="utf-8"))
        best = None
        for v in (t.values() if isinstance(t, dict) else t):
            pts = v.get("pts") if isinstance(v, dict) else v
            if not isinstance(pts, list) or len(pts) < 3:
                continue
            for i, p in enumerate(pts):
                if isinstance(p, (list, tuple)) and len(p) > 2 and _math.dist(p[:3], pos[:3]) <= near:
                    seg = [tuple(q[:3]) for q in pts[max(0, i - back):i + 1]]
                    if len(seg) >= 3:
                        # 起点选和自己同一层（高度差 ≤20）里水平最近的点；人站在塔正下方时 xy 最近的是塔顶终点，不能从那里切
                        same = [k for k in range(len(seg) - 1) if abs(seg[k][2] - here[2]) <= 20] if len(here) > 2 else []
                        if same:
                            j = min(same, key=lambda k: _math.dist(seg[k][:2], here[:2]))
                            dj = _math.dist(seg[j][:2], here[:2])
                            if dj <= 80 and (best is None or dj < best[0]):
                                best = (dj, seg[j:])
                    break
        return list(best[1]) if best else []
    except Exception:   # noqa: BLE001
        return []
FLY_COST = 0.25         # 飞行 1 码折算成跑步多少码（飞行约 30 码/秒，跑步 7 码/秒）
FLY_FAR_WALK = 1000     # 用户 2026-11-22：直线这么远以上算长途，飞行只按总路程判断（不限起降点远近）
FLY_MIN_SAVE_FAR = 300  # 长途飞过去省这么多码（折算后）就飞
FLY_REVERSE_BLOCK_S = 300  # P267：刚从 X 飞到 Y 后，这么多秒内不从 Y 飞回 X
WALK_DETOUR = 1.3       # 长途走路的绕路系数（同 eta_txt）：直线距离 × 1.3 才是实际要走的
FLY_PATH_MIN = 600      # 用户 2026-11-25：直线这么远以上，飞行判断用服务器寻路的实际路程
P512_MIN_CLOSER = 100   # P512：步行去过没走到（_walk_fail）时，落地点只要比现在近这么多码就飞
_PATH_LEN = globals().get("_PATH_LEN") or {}


def _path_len(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._path_len(*a, **k)
_FMS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "..", "guide", "data", "flight_masters.json")))


def _fp_nodes(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._fp_nodes(*a, **k)


FP_GUIDE_R = 250        # P60：攻略表里的飞行管理员在这么近、有人没开过点，也专程过去开


def discover_flight_points(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.discover_flight_points(*a, **k)


SLOW_TRIP_X = 2.0        # P96：「全队前往」实际用时超过预计这么多倍
SLOW_TRIP_LEFT = 400     # 且还剩这么多码时，按实际速度重算走路成本，再试一次飞行 / 炉石
LAG_LOW_GAP = 99         # 用户 2026-11-21 关掉（原 7）。P207：落后任务比队伍最低等级低这么多级以上不专程补（灰名怪没经验）
SLOW_TRIP_MAX_S = 600    # P202：或者已走（不含打怪 / 办事）这么多秒还没到，也算「赶路太慢」
WALK_GAP_S = 20          # P112：两次「全队前往」检查间隔超过这么多秒，中间的时间不算走路


def _slow_trip_reroute(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._slow_trip_reroute(*a, **k)


def _p789_stuck_names(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p789_stuck_names(*a, **k)


def _same_stuck(m, pos, since):
    """P96 补充：since 之后，去 pos（50 码内）的寻路在 m 现在的位置（±10 码）「连续两段走不动」了几次。"""
    try:
        return sum(1 for tx, ty, sx, sy, until in _lib.STUCK
                   if until - 7200 >= since and dist((tx, ty), pos) <= 50 and dist((sx, sy), m.pos) <= 10)
    except Exception:   # noqa: BLE001
        return 0


def _npc_trip_reroute(party, npc_name, pos, t_start, d0):
    """P96 补充：A 10:48 从 Westfall 去 Marshal Dughan 交任务（633 码），直线往东北翻山脊，在 [-9399,683,157]
    「连续两段走不动」8 次、16 分钟 0 战斗；at_npc 这条路径不走 needs 循环，_slow_trip_reroute 管不到。
    gather 之后队长还离目的地 ≥SLOW_TRIP_LEFT 码，并且用时超过预计 SLOW_TRIP_X 倍、或同一卡点已卡 ≥2 次：
    按实际速度算变慢倍数（卡住时至少 5 倍），重跑一次飞行 / 炉石（trails 已在 goto 里先试过）。每趟最多一次。"""
    ld = party.leader
    if getattr(party, "_hearthing", False):
        return False
    ld.status()
    # P684：队长在地铁图 369 里时暂停计时（距离是跨图假值），把 369 里的时间从 el 里扣掉
    _now684 = time.time()
    _tr = party.__dict__.get("_trip369")
    if not _tr or _tr[0] != t_start:
        _tr = (t_start, 0.0, _now684)
    try:
        _in369 = ld.map == 369 or (getattr(ld.a, "_last_status", None) or {}).get("map") == 369
    except Exception:   # noqa: BLE001
        _in369 = False
    _tr = (_tr[0], _tr[1] + (min(_now684 - _tr[2], 120.0) if _in369 else 0.0), _now684)
    party._trip369 = _tr
    if _in369:
        log_every(ld.a, "p684npc", 300, "[P684] 队长在地铁图 369 里，赶路太慢计时暂停")
        return False
    d = dist(ld.pos, pos)
    if d < SLOW_TRIP_LEFT:
        return False
    el = max(1.0, time.time() - t_start - _tr[1])
    est = d0 * 1.3 / RUN_SPEED + 60
    stuck = _same_stuck(ld, pos, t_start)
    if el < SLOW_TRIP_X * est and stuck < 2:
        return False
    speed = max((d0 - d) / el, 0.3)
    slow = max(1.0, RUN_SPEED / 1.3 / speed)
    if stuck >= 2:
        slow = max(slow, 5.0)
    log(ld.a, f"[赶路太慢] 去 {npc_name} {[round(v) for v in pos[:2]]} 已走 {round(el / 60)} 分钟"
              f"（预计 {round(est / 60)} 分钟），还剩 {round(d)} 码，同一卡点卡了 {stuck} 次，"
              f"按慢 {slow:.1f} 倍重算，试飞行 / 炉石")
    party._hearthing = True
    party._walk_slow = slow
    try:
        return bool(maybe_hearth(ld, party, list(pos)))
    finally:
        party._walk_slow = 1.0
        party._hearthing = False


ROUTE_WALK_MAX = 1500    # P102：路线的接/交任务步骤，NPC 这么远、又飞不到/炉石不到时不步行专程去


def _route_reachable_fast(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._route_reachable_fast(*a, **k)


def _route_step_too_far(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._route_step_too_far(*a, **k)


P731_LAND_R = 300         # P731：队长离落地点 <300 码且离起飞点 >300 码，起飞闭包作废
P730_RETRY_MAX_D = 1500   # P730：全队飞行重试只派离起飞点这么近的人步行过去
P619_TRIED_S = 600        # P619：全队飞行有人没起飞后，同一对飞行点 10 分钟内不再发飞令
FLY_BUDGET_N = 2          # P382 第三部分：60 分钟内起飞这么多次后，杂事（清包 / 学专业 / 存仓）不再起飞或长途专程


def fly_budget_used(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.fly_budget_used(*a, **k)


def _p830_trapped(pos, r=800):
    """P830：pos 在山体里（z>480，铁炉堡）且 r 码内有 z>480 的永久卡点（n≥3）：步行出城是死路，飞行规划不能按直线 / 步行路程判走路。"""
    try:
        if not pos or len(pos) < 3 or (pos[2] or 0) <= 480:
            return None
        for s in _lib.perm_stuck_spots():
            if s[2] > 480 and dist(pos[:2], s[:2]) <= r:
                return s
    except Exception:   # noqa: BLE001
        pass
    return None


def maybe_fly(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.maybe_fly(*a, **k)


P758_WALK_TTL = 600   # P758：飞行规划判「走路」的记录有效期（秒）


def _p758_mark_walk(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p758_mark_walk(*a, **k)


def _p758_walking(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p758_walking(*a, **k)


def maybe_hearth(m, party, dest, hearth_ok=True):
    """Hearth the whole party home if dest is near the inn and far from here.
    P382：hearth_ok=False 时只飞行 / 坐地铁，不读炉石（交任务点离炉石点仍 >FAR_TURNIN 时，读了炉石也走不到，白白换了地方）。"""
    if maybe_fly(m, party, dest):
        return True
    try:                                        # 暴风城 ↔ 铁炉堡两侧之间：坐矿道地铁（船和飞艇等服务器修好）
        import importlib
        import tram as _tram
        if _os.path.getmtime(_tram.__file__) != getattr(_tram, "_mt", None):   # tram 不在热更新列表：改了就重新加载
            _tram = importlib.reload(_tram)
            _tram._mt = _os.path.getmtime(_tram.__file__)
        # P129 第 1 条：18:34 B 从 Thelsamar 步行 1738 码去铁炉堡的地铁口，两人都开了 Thorgrum Borrelson 和
        # Gryth Thurden。maybe_fly 上面按最终目的地（哨兵岭）找落地点，Gryth Thurden 不在哨兵岭附近所以不飞。
        # 要坐地铁、又离地铁口很远时，先按地铁口飞一次（Gryth Thurden 离铁炉堡入口约 180 码）
        _w = _tram.worth(m.pos, dest) if dest and m.map == 0 else None
        if _w and _tram.allowed(party, m.pos, dest) and time.time() >= getattr(party, "_tram_park", 0) \
                and dist(m.pos, _w[1]) > FLY_MIN_SAVE and maybe_fly(m, party, _w[1]):
            log(m.a, f"[地铁] 先飞到地铁口附近（离入口 {round(dist(m.pos, _w[1]))} 码）")
            return True
        _t766 = time.time()
        if _tram.maybe_tram(m, party, dest):
            if time.time() - _t766 > 30:      # P766：真坐了一趟（集合 / 坐车 / 出站要几分钟），记下出站时间，at_npc 刚下车的 goto 失败不当「无陆路」
                party._p766_tram_t = time.time()
                for _x in list(getattr(party, "members", None) or [m]):
                    _x._p765_tram = time.time()    # P765：坐完地铁，各人下一轮 common_tick 去附近药水商人补药水
            return True
    except Exception as ex:   # noqa: BLE001
        log(m.a, f"[地铁] 出错：{repr(ex)[:100]}")
    if not hearth_ok:
        return False
    try:                                        # P531：队长阵亡 / 灵魂时也不全队读炉石
        if party.leader and not party._alive(party.leader):
            log_every(m.a, "p531_ldh", 120, "[P531] 队长阵亡 / 灵魂，不读炉石")
            return False
    except Exception:   # noqa: BLE001
        pass
    if not party.home or time.time() - party.hearth_at < HEARTH_CD:
        return False
    if getattr(party, "_hearth_block", None):
        # 用户 2026-11-20「不能因为使用炉石再回其他地方了」：B 转场中炉石还绑在别处（Thelsamar），一律不用炉石
        log_every(m.a, "hearthblock", 600, f"[炉石] {party._hearth_block}，先不用炉石")
        return False
    saved = dist(m.pos, dest) * (getattr(party, "_walk_slow", 1.0) or 1.0) - dist(party.home, dest)   # P96
    if saved < HEARTH_MIN_TRIP:                 # only when it shortens the trip by ≥HEARTH_MIN_TRIP yd
        return False
    # P112：14:30 「[赶路太慢]」按「剩余 480 码 × 慢 17.1 倍 − 炉石后 1014 码」算出少走 7220 码，炉石后反而更远。
    # 慢倍数只用来判断走路成本够不够高；炉石点本身必须比现在离目标近 ≥HEARTH_GAIN_MIN 码（两边都是直线距离）
    d_here, d_home = dist(m.pos, dest), dist(party.home, dest)
    if d_home > d_here - HEARTH_GAIN_MIN:
        log_every(m.a, "hearth_farther", 600, f"炉石点离目标 {round(d_home)} 码，现在离目标 {round(d_here)} 码，"
                  f"炉石不会更近（要近 ≥{HEARTH_GAIN_MIN} 码），不用炉石")
        return False
    if party.home_name in CAPITAL_INNS and dist(party.home, dest) > 400:
        # P60 / P61 第 3 条：炉石绑在主城时，只有目的地就在城里才用（14:39 炉石进城后什么也没做）
        log_every(m.a, "hearth_capital", 1800, f"炉石绑在主城 {party.home_name}，目的地不在城里，不用炉石")
        return False
    if any(x.st.get("combat") for x in party.members):
        # P77：B 21:23 两人炉石都被打断（kpi Hearthstone interrupted 各 1）：战斗中不读炉石
        log_every(m.a, "hearth_combat", 120, "有队员在战斗，先不读炉石")
        return False
    log(m.a, f"全队使用炉石回 {party.home_name}（少走约 {round(saved)} 码；现在离目标 {round(d_here)} 码，"
             f"炉石点离目标 {round(d_home)} 码）")
    got = party.grab_followers()
    try:
        party._unfollow_all()               # P77：跟随/走路中读条会被打断，先停下站定
        time.sleep(1.5)
        ts = [threading.Thread(target=mem.a.call, args=("use_item",), kwargs={"item": "Hearthstone"})
              for mem in party.members]
        [t.start() for t in ts]
        [t.join() for t in ts]
        time.sleep(13)
        party.hearth_at = time.time()
        party.save()
        _rehearth(party)
        _mark_hearth(party)
    finally:
        party.release(got)
    return True


STRANDED_N = 3          # 10 分钟内在同一处（30 码内）「连续两段走不动」这么多次，就算困住了
STRANDED_WIN = 600
STRANDED_WAIT_MAX = 600  # P74：炉石冷却中、本地网格也走不出去时，最多原地等这么久
NAV_ESCAPE_CD = 180


def _nav_escape(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._nav_escape(*a, **k)


NOHIT_MIN = 30          # P822：队伍这么多分钟没有一场战斗，且炉石可用，就炉石回家
NOHIT_CD = 1200         # P822：触发一次后 20 分钟内不再触发


def _last_fight_ts():
    """P822：combat.jsonl 最后一条 fight 的时间戳（秒）；读不到返回 None。只读文件尾 256KB。"""
    path = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "combat.jsonl")
    with open(path, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 262144))
        lines = f.read().decode("utf-8", "ignore").splitlines()
    for ln in reversed(lines):
        if '"type": "fight"' in ln:
            return time.mktime(time.strptime(_json.loads(ln)["ts"], "%Y-%m-%d %H:%M:%S"))
    return None


def _p822_no_fight(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p822_no_fight(*a, **k)


def escape_stranded(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.escape_stranded(*a, **k)


def _mark_hearth(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._mark_hearth(*a, **k)


def _rehearth(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._rehearth(*a, **k)


# P43：区域最低等级（东部王国，练级路线附近）。队伍最高等级 +5 还低于它，就算走进了危险区域
ZONE_MIN_LEVEL = {"Searing Gorge": 43, "Burning Steppes": 50, "Badlands": 35, "Blasted Lands": 45,
                  "Swamp of Sorrows": 35, "Stranglethorn Vale": 30, "Duskwood": 18, "Redridge Mountains": 15,
                  "Wetlands": 20, "Arathi Highlands": 30, "Hillsbrad Foothills": 20, "Alterac Mountains": 30,
                  "Deadwind Pass": 55, "The Hinterlands": 40, "Western Plaguelands": 51, "Eastern Plaguelands": 53}
FAR_TURNIN = 2500       # P43：交任务点比这远、又飞不过去（暴风城 ↔ 丹莫罗要坐地铁），不步行去
FAR_SKIP = 7200
HARD_TTL = 12 * 3600    # P824：「飞不过去 / 目标点是怪营 / 路线危险」不会因时间变化，记录改 12 小时，队伍最高等级 +3 也提前作废


def _hard_ttl(party, qid):
    """P824：返回 hard 记录的有效秒数（12 小时），并记下此刻队伍最高等级，等级涨 3 级后 _hard_expired 作废。"""
    try:
        party.__dict__.setdefault("_hard_lv", {})[qid] = max([x.level or 0 for x in party.members] or [0])
    except Exception:   # noqa: BLE001
        pass
    return HARD_TTL


def _hard_expired(party, qid):
    """P824：队伍最高等级比记录时涨了 3 级以上，原来的安全 / 可达性判断要重评。重启后等级丢失，只剩 12 小时上限（shortcut）。"""
    try:
        lv0 = party.__dict__.get("_hard_lv", {}).get(qid)
        if lv0 and max([x.level or 0 for x in party.members] or [0]) >= lv0 + 3:
            for d in ("_far_skip", "_far_hard", "_hard_lv"):
                party.__dict__.get(d, {}).pop(qid, None)
            return True
    except Exception as ex:   # noqa: BLE001
        print(f"[P824] 判断等级作废出错：{repr(ex)[:80]}", flush=True)
    return False
HI_REJECT_TTL = 7200    # P484：forced 交任务被 [高等级区] 拒绝后的冷却（原 600 秒，到期就又飞 5000 码）
_HIREJ_EPOCH = time.time()


def _p786_hz_check(m, party, q, name, pos, far, forced):
    """P786：飞行前检查终点步行末段。路线有比队伍最高等级高 4 级以上的怪就记 _hi_reject / far 2 小时并返回 True（调用方 continue）。"""
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    src = tuple(m.pos[:2])
    best = dist(m.pos, pos)
    for f in _FMS:
        if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node:
            d = dist((f["x"], f["y"]), pos)
            if d < best:
                best, src = d, (f["x"], f["y"])
    if best < 300:
        return False
    _hi = _line_high(m, party, src, pos, above=4)
    if not _hi:
        return False
    party.__dict__.setdefault("_hi_reject", {})[q["id"]] = time.time()
    far[q["id"]] = time.time() + _hard_ttl(party, q["id"])   # P824：12 小时
    party.__dict__.setdefault("_far_hard", {})[q["id"]] = far[q["id"]]   # P787：同上，安全类拒绝日志压力下不放开
    party.save()
    log_every(m.a, f"p786hz:{q['id']}", 600,
              f"[P786] 去 {name} 交 [{q['title']}]：飞行前查步行末段，从 {[round(src[0]), round(src[1])]} 走到终点经过 "
              f"{[round(v) for v in _hi[0][:2]]}（{_hi[1]}），不飞不走这趟，2 小时内不再考虑")
    return True


def _p786_note_dests(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p786_note_dests(*a, **k)


def _p958_next_hop(party, fms, c, dest):
    """P958：c 本身离目的地 ≤2500 码不够时（Menethil → Gryth → Dungar（2652 码）→ Thor），看 c 的航线缓存里有没有离目的地 ≤2500 码、
    不在山体内的飞行点 d（最多三段）。返回 d 或 None；缓存没读过就返回 None（降级成原规则，不阻止别的选择）。"""
    try:
        here = lambda f: (f["x"], f["y"], f["z"])  # noqa: E731
        _dl = party.__dict__.get("_fp_dests_long", {}).get(c["npc"])
        if not _dl or time.time() - _dl[0] > 12 * 3600:
            return None
        return next((f for f in fms if f is not c and party.fp_node.get(f["npc"]) in _dl[1]
                     and dist(here(f), dest) <= 2500 and not _p830_trapped(here(f))), None)
    except Exception as ex:   # noqa: BLE001
        log_every(None, "p958hoperr", 300, f"[P958] 三段飞行检查出错：{repr(ex)[:80]}")
        return None


P958_TRANSIT_MAX = 3500     # P958：中转落地点离目的地的上限（码）；超过就不当中转，解除条件：c 的航线里没有离目的地 ≤2500 的点
P786_DESTS_TTL = 1800     # P786：航点可飞目的地缓存有效期（秒）
CROSS_ZONE_TURNIN = 1500    # P57：跨区域 / 长途没走到的交任务点阈值

# P59：B 12:12 把 Angus、Rifleman Middlecamp（友方 NPC）当刷怪点，第 10 轮 A 也选过 Guard Roberts。
# world_memory 有 reaction 记录（world.record 新加，bot 重启后才记）的按记录排除；
# 旧记录没有 reaction，按卫兵类名字前缀和已知名字排除
_FRIENDLY_PREFIX = ("Guard ", "Rifleman ", "Mountaineer ", "Sentry ", "Marshal ", "Deputy ", "Watcher ",
                    "Stormwind ", "Ironforge ")
_FRIENDLY_NAMES = {"Angus", "Rifleman Middlecamp", "Guard Roberts"}


def _friendly_mob(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._friendly_mob(*a, **k)


def danger_members(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.danger_members(*a, **k)


def _alive(x):
    return (x.st.get("life") or {}).get("state", "alive") == "alive"


def hearth_by(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.hearth_by(*a, **k)


def hearth_left(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.hearth_left(*a, **k)


def danger_zone_escape(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.danger_zone_escape(*a, **k)


def _guide_inns():
    try:
        d = _json.load(open(_os.path.join(_os.path.dirname(__file__), "..", "guide", "data", "npcs.json")))
    except (OSError, ValueError):
        return []
    out = []
    for hub, v in d.items():
        for n in v.get("npcs") or []:
            # P70：npcs.json 把 Mechanostrider Merchant（Milli Featherwhistle）也标了 innkeeper，B 的炉石绑到了商人身上；
            # 只收 subname 是 Innkeeper 的
            if "innkeeper" in (n.get("roles") or []) and n.get("x") is not None \
                    and (n.get("subname") or "Innkeeper").lower() == "innkeeper":
                out.append((hub, n["npc"], n.get("map", 0), [n["x"], n["y"], n["z"]]))
    return out


_INNS = _guide_inns()
INN_HUB_R = 250         # P58：离据点旅店老板这么近就算到了据点
INN_NEW_HUB = 800       # P58：旅店离现在的炉石点超过这么远才算新据点（不在家附近来回改绑）
# P60 第 2 条：主城不是练级据点。A 13:53 在暴风城 Innkeeper Allison 绑了炉石，之后炉石总把全队送回城里
CAPITAL_ZONES = {"Stormwind City", "Ironforge", "Darnassus"}
_OTHER_HUB_INNS = {name for hub, name, mp, pos in _INNS if hub not in CAPITAL_ZONES}
CAPITAL_INNS = {name for hub, name, mp, pos in _INNS if hub in CAPITAL_ZONES} - _OTHER_HUB_INNS


def in_capital(m):
    return (m.st.get("zone") or "") in CAPITAL_ZONES


INN_WORK_R = 600     # P91：刷怪 anchor / 路线目标在旅店这么近才算「练级区据点」


def _is_work_hub(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._is_work_hub(*a, **k)


def bind_new_hub(m, party):
    """P58：到了新据点（离现在炉石点 >800 码）而旅店老板在 250 码内时，主动走过去绑炉石，
    不要求 60 码内正好看见他（A 在 Sentinel Hill、B 在 Loch Modan 都没绑上）。
    P91：只在练级区据点绑（_is_work_hub）。"""
    if any(x.st.get("combat") for x in party.members):
        return False
    tried = party.__dict__.setdefault("_inn_try", {})
    for hub, name, mp, pos in _INNS:
        if mp != m.map or name == party.home_name or dist(m.pos, pos) > INN_HUB_R:
            continue
        if hub in CAPITAL_ZONES or name in CAPITAL_INNS:
            continue
        if party.home and dist(party.home, pos) < INN_NEW_HUB:
            continue
        if not _is_work_hub(party, pos):
            log_every(m.a, f"innskip:{name}", 1800, f"路过 {hub}（不是练级区据点），不在 {name} 绑炉石")
            continue
        if time.time() - tried.get(name, 0) < 1800:
            continue
        tried[name] = time.time()
        log(m.a, f"到了新据点 {hub}，先去 {name} 绑炉石（{round(dist(m.pos, pos))} 码）")
        res = party.at_npc(name, pos, lambda mem, ent: mem.a.call("set_home", target=ent["id"]))
        if res and any(res.values()):
            res = _bind_missing(party, name, pos, res, "绑定")
        log(m.a, "绑定结果:", {k: str(v)[:40] for k, v in res.items()})
        if res and any(res.values()):
            party.home, party.home_name = list(pos), name
            party.save()
        return True
    return False


def bind_inn(m, party, ents):
    """When the group is at an inn we're not bound to, everyone sets home there."""
    inns = [e for e in ents if e.get("kind") == "npc" and "innkeeper" in (e.get("roles") or [])
            and e["distance"] < 60]
    if not inns or inns[0]["name"] == party.home_name:
        return bind_new_hub(m, party)
    if inns[0]["name"] in CAPITAL_INNS or in_capital(m):
        return False                          # P60：主城旅店不绑
    inn = inns[0]
    if party.home and dist(party.home, inn["pos"]) >= INN_NEW_HUB and not _is_work_hub(party, inn["pos"]):
        return False                          # P91：路过别的据点（去训练师等）不绑
    log(m.a, f"全队在 {inn['name']} 处绑定炉石")
    res = party.at_npc(inn["name"], inn["pos"],
                       lambda mem, ent: mem.a.call("set_home", target=ent["id"]))
    if res and any(res.values()):
        res = _bind_missing(party, inn["name"], inn["pos"], res, "绑定")
    log(m.a, "绑定结果:", {k: str(v)[:40] for k, v in res.items()})
    party.home, party.home_name = list(inn["pos"]), inn["name"]
    party.anchor = tuple(inn["pos"])          # new hub → search around here
    party.explore_r = 60
    party.save()
    return True


def turnin_ready(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.turnin_ready(*a, **k)


TURNIN_NEAR = 120       # 交任务的 NPC 在这么近就顺手交，不攒
TURNIN_BATCH = 4        # 攒够这么多个已完成的任务就去交
TURNIN_WAIT = 25 * 60   # 一个任务完成后最多攒这么久


def defer_turn_in(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.defer_turn_in(*a, **k)


FIELD_FREE = 3          # 用户 2026-11-23「背包满了，优先丢弃低价值垃圾，不用专门跑回城」：快满时就地丢垃圾，丢到空出这么多格
CLEANUP_NEAR = 300      # 背包紧（不是要修理）时，商人在这么近才过去卖


FIELD_DROP_MAX_COPPER = 100   # P454：原 200，17:32 丢了 182 铜的 Wooden Buckler；整组卖价 ≥100 铜的留着路过商人时卖


def field_drop_junk(mem, want=FIELD_FREE, why="背包快满"):
    """就地丢掉最不值钱的垃圾，直到有 want 个空格。只丢灰色和白色的垃圾（junk_ids 里 quality ≤ 1 的），
    按整组的卖店价（单价 × 数量）从低到高丢；绿色及以上的装备、配方、任务物品、食物饮料、材料都不丢（junk_ids 已排除，
    绿装留着卖或分解）。返回腾出的格数。"""
    import items as I
    inv = mem.bag_items()
    if inv.get("_invalid"):
        return 0
    free = inv.get("slots_free", 99)
    if free >= want:
        return 0
    junk = set(mem.junk_ids())
    # 用户 2026-11-29「道具都满了，想办法处理一下」：21:07 圣骑士 55/56、战士 60/64，「没有可丢的低价值垃圾」。
    # 占格的是没有任何烹饪配方用得上的生肉（Small Spider Leg 战士 5 组、Crag Boar Rib 5 组、Sharp Claw、Great Goretusk Snout），
    # _bank_junk 已判它们是垃圾，但 junk_ids 不认，就地丢也不丢。并进来（要寄出的不算）
    try:
        _mo = mail_out_ids(mem.name)
        for it in inv.get("items") or []:
            if it["id"] not in _mo and _cook_raw(it.get("name") or "") and _bank_junk(mem, it["id"], it.get("name")):
                junk.add(it["id"])
    except Exception:   # noqa: BLE001
        pass
    cands = []
    for it in inv.get("items") or []:
        if it["id"] not in junk:
            continue
        inf = I.info(mem.a, it["id"]) or {}
        q = inf.get("quality_id", it.get("quality"))
        if q is None or q > 1:
            continue
        # P444：16:02:48 开锁刚得到的 Lesser Healing Potion 被当垃圾丢了（队员药剂为 0）；药水 / 药剂 / 绷带不就地丢
        if any(w in (it.get("name") or "") for w in ("Potion", "Elixir", "Flask", "Bandage")):
            continue
        cands.append(((inf.get("sell_price") or 0) * (it.get("count") or 1), it))
    # P379：整组卖店价 ≥ FIELD_DROP_MAX_COPPER 的不就地丢（21:43 丢了 486 铜的 Unbalanced Axe），留着路过商人时卖
    cands = [c for c in cands if c[0] < FIELD_DROP_MAX_COPPER]
    cands.sort(key=lambda c: c[0])
    freed, gone = 0, []
    for value, it in cands:
        if free + freed >= want:
            break
        r = mem.a.call("destroy_item", item=it["id"], count=it.get("count") or 1)
        if isinstance(r, dict) and r.get("ok"):
            freed += 1
            gone.append(f"{it['name']}×{it.get('count') or 1}（{value} 铜）")
    if gone:
        log(mem.a, f"{why}（剩 {free} 格），就地丢掉最不值钱的垃圾：{'、'.join(gone)}")
    return freed


def free_reward_slot(mem):
    """用户 2026-11-25「不要长期挂着那么多能交但是未交的任务」：09:19–09:22 Linyeshfive 背包 0 格，Underbelly Scales /
    Delivering Daffodils 的奖励放不下，包里全是亚麻布、亚麻布卷等材料，卖店 / 就地丢垃圾都腾不出格，任务一直交不掉。
    奖励放不下又丢不出垃圾时，丢一组最没用的消耗品腾出 1 格：先丢魔法造的食物饮料（Conjured，法师随时能再造）里最小的一组，
    再丢普通食物饮料里最小的一组。任务物品、配方、背包、材料、装备都不动。返回腾出的格数。"""
    import items as I
    inv = mem.bag_items()
    if inv.get("_invalid") or inv.get("slots_free", 0) > 0:
        return 0
    cands = []
    for it in inv.get("items") or []:
        inf = I.info(mem.a, it["id"]) or {}
        cls = inf.get("class_id", inf.get("class"))
        name = it.get("name") or ""
        if cls not in (0, "consumable") or (inf.get("quality_id", it.get("quality")) or 0) > 1 \
                or any(w in name for w in ("Potion", "Elixir", "Flask", "Bandage", "Hearthstone")):
            continue
        cands.append((0 if name.startswith("Conjured") else 1, it.get("count") or 1, it))
    if not cands:
        return 0
    cands.sort(key=lambda c: (c[0], c[1]))
    _, n, it = cands[0]
    r = mem.a.call("destroy_item", item=it["id"], count=n)
    if isinstance(r, dict) and r.get("ok"):
        log(mem.a, f"[交任务] 背包 0 格放不下任务奖励，又没有垃圾可丢：丢掉 {it['name']}×{n} 腾 1 格")
        return 1
    log(mem.a, f"[交任务] 丢 {it['name']}×{n} 腾格失败：{str(r)[:100]}")
    return 0


def _use_quest_object(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._use_quest_object(*a, **k)


def _field_drop_food(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._field_drop_food(*a, **k)


def _log_bag_occupancy(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._log_bag_occupancy(*a, **k)


def _make_room_for_reward(mem, need):
    """P239：交任务的奖励要 need 个空格（服务器按奖励件数检查，不看能不能叠）。空格不够时，
    先丢没人要的垃圾，再丢同一种消耗品（食物 / 水 / 绷带）里最小的那一堆（≤10 个，且该物品有 ≥2 堆），
    直到够格子。13:02–13:08 Linyeshfive 只剩 3 格，Westfall Stew 奖励 4 件，连续 14 次交不掉。"""
    inv = mem.bag_items()
    if inv.get("_invalid"):
        return 0
    free = inv.get("slots_free", 99)
    if free >= need:
        return 0
    freed = 0
    junk = set(mem.junk_ids())
    items = inv.get("items") or []
    cands = [it for it in items if it["id"] in junk]
    by_id = {}
    for it in items:
        by_id.setdefault(it["id"], []).append(it)
    skip = ("Elixir", "Flask", "Potion", "Scroll", "Hearthstone")
    for iid, its in by_id.items():
        if len(its) >= 2 and _ITEM_CLASS.get(str(iid)) == 0 and not any(w in its[0]["name"] for w in skip):
            small = min(its, key=lambda x: x.get("count") or 1)
            if (small.get("count") or 1) <= 10:
                cands.append(small)
    cands.sort(key=lambda it: it.get("count") or 1)
    for it in cands:
        if free + freed >= need:
            break
        r = mem.a.call("destroy_item", item=it["id"], **({} if it["id"] in junk else {"count": it.get("count") or 1}))
        if isinstance(r, dict) and r.get("ok"):
            freed += 1
            log(mem.a, f"[P239] 交任务奖励要 {need} 格，只剩 {free + freed - 1} 格：丢掉 {it['name']}×{it.get('count') or 1}")
    return freed


def group_turn_in(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.group_turn_in(*a, **k)


def group_cleanup(m, party):
    """After a turn-in: everyone equips upgrades, leader shares gear, group sells junk."""
    party.cleanup = False
    import items as I
    bags = {mem.name: mem.bag_items() for mem in party.members}
    new_gear = any(I.is_equipment(I.info(m.a, it["id"])) and it["id"] not in party.assigned.get(n, set())
                   for n, b in bags.items() for it in b.get("items", []))
    # 交完任务顺路检查：剩 ≤2 格才算紧（以前 <6 格就去商人，可战利品大多会叠进已有的堆里）
    tight = any(b.get("slots_free", 16) <= 2 for b in bags.values()) or getattr(party, "force_sell", False)
    forced = getattr(party, "force_sell", False)
    party.force_sell = False
    if tight and not forced:
        # 用户 2026-11-23「背包满了，优先丢弃低价值垃圾，不用专门跑回城」：先就地丢垃圾，丢完不紧就不去商人
        for mem in party.members:
            if bags[mem.name].get("slots_free", 16) <= 2 and not (mem.st.get("combat") or mem.st.get("attacker_details")):
                try:
                    if field_drop_junk(mem):
                        bags[mem.name] = mem.bag_items()
                except Exception as ex:   # noqa: BLE001
                    log(mem.a, "field drop error:", repr(ex)[:80])
        tight = any(b.get("slots_free", 16) <= 2 for b in bags.values())
    if not new_gear and not tight:
        return                                   # nothing to sort out — keep questing
    # 用户 2026-11-23：分装备不再接管全队（原来 grab_followers 把 4 个队员锁住，期间被怪围攻也不还手，212 秒）。
    # 交易时 trade() 自己锁交易双方；distribute_gear 有时间上限，有人战斗就不分
    got = []
    _t_cl = time.time()
    try:
        if new_gear:
            for mem in party.members:
                if not (mem.st.get("combat") or mem.st.get("attacker_details")):
                    mem.equip_upgrades()
            S.distribute_gear(m, party)
        if not has_mage(party):          # 没有法师：从战利品里分配食物和水（不再找 NPC 买）
            S.share_consumables(m, party)
    finally:
        party.release(got)
        if time.time() - _t_cl > 20:
            log(m.a, f"[分装备] 全队停了 {round(time.time() - _t_cl)} 秒换装 / 分配")
    if not tight:
        # 用户 2026-11-20「这群人在等啥」：只是分装备（背包不紧）时不再顺便给每个人算一遍垃圾、分一遍材料
        # （那一套每次要几十次接口调用，全队原地站 1–2 分钟）。材料 10 分钟最多分一次
        if time.time() - getattr(party, "_mats_t", 0) > 600:
            party._mats_t = time.time()
            group_materials(m, party)
        return
    junk = sum(len(mem.junk_ids()) for mem in party.members)
    # P46：没人只剩 ≤2 格就不专程去商人（以前垃圾 ≥5 组也会去，04:19 最满的人还剩约 30 格就跑了 761 码）
    if not tight or (not forced and junk < 2):
        # 没什么可卖的：只是格子紧但全是能堆叠的材料/食物，去商人也腾不出地方
        group_materials(m, party)                # nothing to sell yet — still route mats & craft
        return                                   # sell later, when bags fill up
    if not forced and time.time() < getattr(party, "_cleanup_backoff", 0):
        # P416：_cleanup_backoff 以前只写不读（10:04 / 10:25 / 10:43 每 20 分钟一趟清包，每趟只腾出 1–2 格）。
        # 上一趟清包腾不出格子、或被 P360 / P382 拦下后，非强制的清包在退避期内不再专程去
        log_every(m.a, "p416_backoff", 600,
                  f"[P416] 清包退避中（还剩 {round(party._cleanup_backoff - time.time())} 秒），背包紧但不专程去商人")
        group_materials(m, party)
        return
    if not forced and _src_lock(party) and all(b.get("slots_free", 16) >= 1 for b in bags.values()) \
            and not any(getattr(x, "_repair_now", False) for x in party.members):
        # P111 第 1 条：14:26 分完装备顺路清包（最满还剩 2 格），把去 Murloc Raider 只剩 304 码的行程截走，
        # 掉头去 751 码外的 William MacGregor。锁定来源 / 行程期间，还有空格就不专程去商人
        log_every(m.a, "cleanup_lock", 300, "锁定的来源 / 行程还没做完，背包还有空格，先不去商人清包")
        group_materials(m, party)
        return
    full_n, full_b = min(bags.items(), key=lambda kv: kv[1].get("slots_free", 16))
    v = m.nearest_vendor()
    vs = [x for x in world.npcs_with_role(m.map, "vendor") if dist(x[1], party.anchor) < ZONE_RADIUS]
    # P360：据点（anchor）可能是很久前的位置（16:59 anchor 还在 Goldshire 一带，队伍在 Duskwood），商人候选只按据点取，
    # 就会舍近求远：队伍 232 码内就有修理商 William MacGregor，却选了 1497 码外的 Corina Steele，
    # 路上绕到 21 级刷新点旁，17:04 两人死亡。离队长 600 码内有已知商人时，候选改成这些
    _near_me = [x for x in world.npcs_with_role(m.map, "vendor") if dist(x[1], m.pos) < 600]
    if _near_me:
        vs = _near_me
    if not vs:
        # 据点（anchor）会跟着刷怪点移走，附近可能一个已知商人都没有：退回到离自己最近的已知商人（1500 码内）
        vs = [x for x in world.npcs_with_role(m.map, "vendor") if dist(x[1], m.pos) < 1500]
    if not vs:
        log(m.a, "附近还没发现商人，暂不清包")
        return
    rep_vs = [v for v in vs if "repair" in (world._mem["npcs"].get(f"{m.map}:{v[0]}", {}).get("roles") or [])]
    # P103：只有有人耐久没满（或刚死过）时才优先能修理的商人，或者修理商人只比最近的商人远 ≤200 码。
    # 12:58 A 清包选了 1394 码外暴风城的 Gunther Weller，Sentinel Hill 的 Innkeeper Heather（带商人）只有约 530 码
    near_v = min(vs, key=lambda v: dist(m.pos, v[1]))
    # P416：非强制清包只在耐久 <50% 时才算「要修理」（原来任何一件掉了 1% 都算，绕过 CLEANUP_NEAR，397 / 583 码外也去）
    need_rep = any(getattr(x, "_needs_repair", False) or getattr(x, "_repair_now", False)
                   or durability_low(x, 1.0 if forced else 0.5)
                   for x in party.members)
    if rep_vs and not need_rep:
        rep_vs = [v for v in rep_vs if dist(m.pos, v[1]) <= dist(m.pos, near_v[1]) + 200]
    name, pos = min(rep_vs or vs, key=lambda v: dist(m.pos, v[1]))   # 优先能修理的商人
    try:
        # P832：23:21 选了铁炉堡 Skolmin Goldfury（修理商，1509 码，实际走 30 分钟以上），Thelsamar 的 Innkeeper Hearthstove
        # （带商人标志，1176 码，也是炉石点）更近。①远途（>600 码）时修理商不比最近的商人近 200 码以上就不偏好它；
        # ②炉石可用、家 150 码内有商人时，直接把它当目的地，下面的 maybe_hearth 先读炉石再卖
        if dist(m.pos, pos) > 600 and dist(m.pos, near_v[1]) + 200 < dist(m.pos, pos):
            log_every(m.a, "p832_near", 600, f"[P832] 去 {name} 要 {round(dist(m.pos, pos))} 码，改去更近的 {near_v[0]}"
                      f"（{round(dist(m.pos, near_v[1]))} 码）")
            name, pos = near_v
        if dist(m.pos, pos) > 600 and party.home and time.time() - party.hearth_at >= HEARTH_CD \
                and not getattr(party, "_hearth_block", None):
            _hv = [x for x in world.npcs_with_role(m.map, "vendor") if dist(x[1], party.home) < 150]
            if _hv:
                _hn, _hp = min(_hv, key=lambda v: dist(party.home, v[1]))
                if dist(m.pos, _hp) - dist(party.home, _hp) >= HEARTH_MIN_TRIP and (_hn, _hp) != (name, pos):
                    log_every(m.a, "p832_home", 600, f"[P832] 炉石可用，清包改去炉石点旁的 {_hn}"
                              f"（现在 {round(dist(m.pos, _hp))} 码，炉石后 {round(dist(party.home, _hp))} 码），不去 {name}")
                    name, pos = _hn, _hp
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p832_err", 600, f"[P832] 清包选商人出错：{repr(ex)[:80]}")
    if not forced and not need_rep and dist(m.pos, pos) > CLEANUP_NEAR:
        # 用户 2026-11-23「不用专门跑回城」：商人不在附近（交任务后多半就在城里），背包满也不专程过去
        log_every(m.a, "cleanup_far", 600, f"背包紧，但最近的商人 {name} 在 {round(dist(m.pos, pos))} 码外，"
                  "不专程过去，路过时再卖")
        group_materials(m, party)
        return
    if forced and not need_rep:
        # 用户 2026-11-22：清包前先估算能腾出几格（垃圾组数 + 能存银行的组数），不到 2 格就不专程回城
        # （11-22 06:34「这趟清包只腾出 0 格」：包里多是能堆叠的材料，白跑一趟又卡在路上两小时）
        try:
            est = junk + sum(len(_bank_surplus(x)) + len(_food_surplus(x)) + len(recipes_to_bank(x)) for x in party.members)
        except Exception:   # noqa: BLE001
            est = junk
        if est < 2:
            party._cleanup_backoff = time.time() + 1800
            party.save()
            log(m.a, f"背包快满，但估计这趟只能腾出 {est} 格（垃圾 {junk} 组），不专程回城，30 分钟后再看")
            group_materials(m, party)
            return
    # P382 第三部分：00:27 Thor → Dungar Longdrink 那趟是清包 + 学专业 + 存仓触发的，不是交任务，飞行预算没覆盖。
    # 60 分钟内已飞 ≥FLY_BUDGET_N 次时，清包（不是修理）离商人 >FLY_FAR_WALK 码就不专程去，30 分钟后再看
    try:
        if not need_rep and fly_budget_used(party) >= FLY_BUDGET_N and dist(m.pos, pos) > FLY_FAR_WALK:
            party._cleanup_backoff = time.time() + 1800
            party.save()
            log(m.a, f"[P382] 60 分钟内已飞 {fly_budget_used(party)} 次，去 {name} 清包要 {round(dist(m.pos, pos))} 码，"
                     f"不专程飞 / 走过去，30 分钟后再看")
            group_materials(m, party)
            return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p382_cleanup", 600, f"[P382] 清包飞行预算判断出错：{repr(ex)[:80]}")
    if party.home and maybe_hearth(m, party, pos):
        m.status()
        vs2 = [x for x in world.npcs_with_role(m.map, "vendor") if dist(x[1], party.home) < 150]
        if vs2:
            name, pos = min(vs2, key=lambda v: dist(m.pos, v[1]))
    # P466：20:37 全队去商人 Kimberly Hiett 清包（327 码），路线穿 Redridge 湖框，法师溺水 2 次。
    # 清包 / 修理的路线穿湖框或营地圈时不发令，30 分钟后再看
    try:
        _hz466 = _route_hazard(m, pos)
        if _hz466:
            party._cleanup_backoff = time.time() + 1800
            party.save()
            log(m.a, f"[P466] 去 {name} 清包 / 修理（{round(dist(m.pos, pos))} 码）：{_hz466}，不发令全队去，30 分钟后再看")
            group_materials(m, party)
            return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p466", 600, f"[P466] 清包路线判断出错：{repr(ex)[:80]}")
    if dist(m.pos, pos) > 600:
        # P360：长途步行清包 / 修理（>600 码）的路线上有高级怪刷新点时不发令全队步行（17:04 两人死在去 Corina Steele 的路上）。
        # 30 分钟内不再因清包 / 修理专程长途走；就近的商人（600 码内）不受影响，路过时再卖
        try:
            _pth, _dsc, _nt = _danger0.safer_path(_lib._nav, m.map, tuple(m.pos[:3]),
                                                  (pos[0], pos[1], pos[2] if len(pos) > 2 else m.pos[2]), m.level or 1)
            _hi = _danger0.high_spawns(m.map, _pth, m.level or 1) if _pth and len(_pth) >= 2 else []
        except Exception:   # noqa: BLE001
            _hi = []
        if _hi:
            party._cleanup_backoff = time.time() + 1800
            party._p360_until = time.time() + 1800     # leader_tick 的「装备要修，全队回城」也要等这 30 分钟
            party.save()
            log(m.a, f"[P360] 去 {name} 清包 / 修理要走 {round(dist(m.pos, pos))} 码，路线经过 {len(_hi)} 个高级怪刷新点"
                     f"（最高 {max(s[3] for _, s in _hi)} 级），不发令全队步行，30 分钟内不再专程长途清包")
            group_materials(m, party)
            return
    if dist(m.pos, pos) > 1000:
        # P832：读炉石也到不了近处时，>1000 码的全队步行（实测 30 分钟以上、期间 xp 接近 0）只在有人 0 格时才去
        try:
            if not any(b.get("slots_free", 16) <= 0 for b in bags.values()):
                party._cleanup_backoff = time.time() + 1800
                party.save()
                log(m.a, f"[P832] 去 {name} 清包要走 {round(dist(m.pos, pos))} 码（{eta_txt(dist(m.pos, pos), 0.5)}），"
                         f"没人 0 格，不发令全队长途步行，30 分钟后再看")
                group_materials(m, party)
                return
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "p832_far", 600, f"[P832] 长途清包判断出错：{repr(ex)[:80]}")
    log(m.a, f"全队去商人 {name} 清理背包（{round(dist(m.pos, pos))} 码，{eta_txt(dist(m.pos, pos), 0.5 if dist(m.pos, pos) > 600 else None)}；"
             f"最满的是 {full_n}，还剩 {full_b.get('slots_free', '?')} 格{('，专程回城修理' if need_rep else '，专程回城') if forced else ''}）")
    def sell_and_repair(mem, ent):
        try:
            P.buy_recipes(mem, ent)               # 顺便看看有没有用得上的配方
        except Exception as ex:   # noqa: BLE001
            log(mem.a, "recipe error:", repr(ex)[:80])
        j = mem.junk_ids()
        if not j:
            log(mem.a, f"在 {name} 没有可卖的东西")
        mem.sell_at(name)
        try:
            buy_thread(mem, ent)                  # 裁缝：做包要的粗线
        except Exception as ex:   # noqa: BLE001
            log(mem.a, "thread buy error:", repr(ex)[:80])
        try:
            buy_bag(mem, ent)                     # 卖完有钱、背包槽有空就买商人卖的最大的包
        except Exception as ex:   # noqa: BLE001
            log(mem.a, "bag buy error:", repr(ex)[:80])
        if "repair" in (ent.get("roles") or []) and (getattr(mem, "_needs_repair", False) or getattr(mem, "_repair_now", False)
                                                     or durability_low(mem, 1.0)):
            # P227：前面买线 / 买包 / 做裁缝可能已经把人带离修理商（09:30:06 法师去 40 码外买线后修理报 too far），
            # 修理前重新看一下离修理商多远，超过 4 码先走近
            try:
                e2 = next((e for e in mem.look(limit=60) if e.get("id") == ent["id"]), None)
                if e2 is None or e2.get("distance", 0) > 4:
                    goto(mem.a, *(e2 or ent)["pos"], tol=3.0, timeout=60)
            except Exception as ex:   # noqa: BLE001
                log(mem.a, "[P227] 修理前走近失败：", repr(ex)[:80])
            r = mem.a.call("repair", target=ent["id"])     # 死过之后，或任何装备耐久没满（哪怕 99% 也修）
            if isinstance(r, dict) and r.get("error"):
                try:                                       # P227：too far 再走近一次重试，仍失败则保留修理标记
                    goto(mem.a, *ent["pos"], tol=2.5, timeout=60)
                    r = mem.a.call("repair", target=ent["id"])
                except Exception as ex:   # noqa: BLE001
                    log(mem.a, "[P227] 修理重试失败：", repr(ex)[:80])
            if not (isinstance(r, dict) and r.get("error")):
                mem._needs_repair = False
                mem._repair_now = False
            log(mem.a, f"修理装备 @ {name}:", str(r)[:80])
    free_before = sum(b.get("slots_free", 0) for b in bags.values())
    party.at_npc(name, pos, sell_and_repair)
    group_materials(m, party)                     # 材料交给对应的制作者，然后制作
    group_bank(m, party)                          # 卖完还满：去银行存仓
    if True:    # P416：非强制的清包也算（原来只有 forced 才退避，且退避没人读）
        # 背包快满专程回城：这趟只腾出不到 3 格，说明包里多是可堆叠的材料/食物而不是垃圾，
        # 再频繁回城也没用——30 分钟内不再因为"背包快满"专程回城
        freed = sum(x.bag_items().get("slots_free", 0) for x in party.members) - free_before
        if freed < 3:
            party._cleanup_backoff = time.time() + 1800
            party.save()
            log(m.a, f"这趟清包只腾出 {freed} 格（包里多是能堆叠的东西），30 分钟内不再专程回城清包")


def has_mage(party):
    return any(x.cls == "mage" for x in party.members)


def short_on_supplies(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.short_on_supplies(*a, **k)


def group_resupply(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.group_resupply(*a, **k)


# 学技能的先后：输出/保命/治疗核心技能优先，便利类（造水造面包、被动）最后
SPELL_PRIORITY = {
    "mage": ["Frostbolt", "Fire Blast", "Fireball", "Arcane Missiles", "Frost Nova", "Polymorph",
             "Counterspell", "Frost Armor", "Arcane Intellect", "Conjure Water", "Conjure Food"],
    "priest": ["Power Word: Shield", "Lesser Heal", "Renew", "Heal", "Shadow Word: Pain", "Smite",
               "Power Word: Fortitude", "Psychic Scream", "Mind Blast", "Inner Fire", "Fade"],
    "paladin": ["Seal of Righteousness", "Judgement", "Holy Light", "Blessing of Might", "Devotion Aura",
                "Hammer of Justice", "Divine Protection", "Purify", "Lay on Hands"],
    "warrior": ["Heroic Strike", "Rend", "Thunder Clap", "Charge", "Hamstring", "Overpower",
                "Battle Shout", "Victory Rush", "Parry"],
    "rogue": ["Sinister Strike", "Eviscerate", "Backstab", "Gouge", "Evasion", "Kick", "Slice and Dice",
              "Sprint", "Pick Pocket", "Pick Lock"],     # Pick Lock 16 级学（用户 2026-11-20：练开锁）
}


def spell_rank_key(cls, name):
    lst = SPELL_PRIORITY.get(cls, [])
    return lst.index(name) if name in lst else len(lst)


def train_fn(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.train_fn(*a, **k)


_KEY_TRAIN = {"Resurrection", "Kick", "Mind Blast", "Redemption"}   # P89：缺这些就放宽训练师距离
TRAIN_RANK_ONLY_R = 500   # P114：只缺已会技能的高 rank 时，训练师在这么近内（顺路）才去


def _rank_num(r):
    d = "".join(ch for ch in (r or "") if ch.isdigit())
    return int(d) if d else 0


def _book_index(book):
    """P90：技能书 → (已知 spell id 集合, 名字 → 已知最高 rank 数字, (名字, rank) 集合)。"""
    ids, top, pairs = set(), {}, set()
    for sp in book or []:
        if sp.get("id") is not None:
            ids.add(sp.get("id"))
        n = sp.get("name")
        pairs.add((n, sp.get("rank")))
        top[n] = max(top.get(n, 0), _rank_num(sp.get("rank")))
    return ids, top, pairs


def _spell_known(sp, idx):
    """P90：按 spell_id 判断这一 rank 学没学；同名已有更高（或相同）rank 也算会了
    （服务器技能书只列最高 rank，学了 Backstab Rank 2 后 Rank 1 原来被当成缺，又去 Northshire 学）。"""
    ids, top, pairs = idx
    if sp.get("spell_id") in ids or (sp.get("name"), sp.get("rank")) in pairs:
        return True
    return sp.get("name") in top and top[sp["name"]] >= max(1, _rank_num(sp.get("rank")))


def _no_teach_names(x):
    """P48 / P90：训练师确认不教的技能。旧格式只在记录的等级内有效；新格式 until[名字] = 到这一级前都不算缺。"""
    nt = _NO_TEACH.get(x.name) or {}
    no = set(nt.get("names") or []) if nt.get("lvl") == x.level else set()
    no |= {n for n, lv in (nt.get("until") or {}).items() if lv > x.level}
    return no


def missing_spell_rows(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.missing_spell_rows(*a, **k)


def missing_spells(x):
    """Class spells x could learn at its level but doesn't know: [(priority, cost, name)].
    P48：训练师这一级没教的（_NO_TEACH）不算缺。P90：按 spell_id / 最高 rank 判断。"""
    return sorted((spell_rank_key(x.cls, sp["name"]), sp["cost_copper"], sp["name"]) for sp in missing_spell_rows(x))


def missing_trainer_ids(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.missing_trainer_ids(*a, **k)


def class_reserve(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.class_reserve(*a, **k)


def give_gold(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.give_gold(*a, **k)


TRAIN_PRIORITY = {"rogue": 0, "mage": 0, "warlock": 1, "hunter": 1, "warrior": 2, "druid": 3,
                  "shaman": 3, "paladin": 4, "priest": 5}   # 凑钱学技能的先后（数字小的先）
# P48：{角色: {"lvl": 等级, "names": [训练师这一级没教的技能]}}；热更新保留，写进小队状态（重启也保留）
_NO_TEACH = globals().get("_NO_TEACH", {})


def pool_money_for_training(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.pool_money_for_training(*a, **k)


_TRAIN_SPELLS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "..", "guide", "data", "trainers.json")))
def _miss_map(party):
    """P198：缺技能起始时间落盘（bot/miss_since.json），bot 重启后不清零。"""
    _ms = party.__dict__.get("_miss_since")
    if _ms is None:
        try:
            _ms = _json.load(open(_os.path.join(STATE_DIR, "miss_since.json")))
        except Exception:   # noqa: BLE001
            _ms = {}
        party.__dict__["_miss_since"] = _ms
    return _ms


TRAIN_STALE_S = 7200       # P191：缺技能这么久没学成，训练师距离上限放宽到 2000 码


def can_afford_training(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.can_afford_training(*a, **k)


P925_MOB_N = 8        # P925：单人行程路线 P925_MOB_R 码内等级 ≥ 自己 −P925_MOB_GAP 的非精英敌对怪 ≥ 这么多只，不单人走
P925_MOB_R = 60
P925_MOB_GAP = 3


def _p925_route_mobs(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p925_route_mobs(*a, **k)


def _p678_solo_train(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._p678_solo_train(*a, **k)


def group_train(m, party):
    """Whole group visits the class trainer of any member who is missing spells for their level
    and can pay for at least one (teammates chip in if needed). Each member at most every 10 min."""
    need = []
    for x in party.members:
        if time.time() - getattr(x, "_train_try", 0) < 600:
            continue
        ms = missing_spells(x)
        if not ms:
            party.trained[x.name] = x.level
            _ms0 = _miss_map(party)
            if _ms0.pop(x.name, None) is not None:     # P191 / P198：补学完就清掉并落盘
                try:
                    _json.dump(_ms0, open(_os.path.join(STATE_DIR, "miss_since.json"), "w"))
                except Exception:   # noqa: BLE001
                    pass
            continue
        _inv = x.bag_items()
        if _inv.get("_invalid"):                 # P171：502 重进后读不到背包 / 技能书，别按「现有 0 铜」判缺技能
            continue
        cheapest = min(c for _p, c, _n in ms)
        if _inv.get("money", 0) >= cheapest:
            need.append(x)
        elif time.time() - getattr(x, "_poor_log", 0) > 600:
            x._poor_log = time.time()
            log(x.a, f"缺技能 {[n for _p, _c, n in ms][:4]}，最便宜 {cheapest} 铜，现有 "
                     f"{x.bag_items().get('money', 0)} 铜")
            if time.time() - getattr(party, "_pool_t", 0) > 600:
                party._pool_t = time.time()
                got = party.grab_followers()
                try:
                    if pool_money_for_training(party):
                        need.append(x)
                finally:
                    party.release(got)
    if not need:
        return False
    need.sort(key=lambda y: missing_spells(y)[0][0] if missing_spells(y) else 99)
    x = need[0]
    _sk = getattr(party, "_npc_skip", {})               # P67：走不到的训练师跳过，换下一个

    def _far(y):                                         # P89 重开第 1 条：只有缺关键技能才放宽到 2000 码
        ms_y = missing_spells(y)
        if ms_y and all(y.spell(n) for _p, _c, n in ms_y):
            # P114 第 4 条：15:39 牧师只缺已会技能（Power Word: Shield / Lesser Heal）的高 rank，
            # 全队从 Westfall 北岸步行 920 码去暴风城 Nara Meideros，路上溺水团灭。只缺高 rank 时只在顺路时学
            return TRAIN_RANK_ONLY_R
        # P191：缺技能超过 2 小时还没学（训练师 1250–1500 码外一直被 700 码上限挡着：战士缺 Revenge、圣骑士缺
        # Retribution Aura 2 小时多），放宽到 2000 码，队伍下次空档就去学
        _ms = _miss_map(party)
        _new_ms = y.name not in _ms
        if _new_ms:
            _ms[y.name] = time.time()
        # P198 重开：根因是热更新前（P191 版）party._miss_since 已在内存里带着名字，「y.name not in _ms」恒假，
        # 从没落盘；改成文件不存在就写，写失败记日志不再吞掉
        _mp = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "miss_since.json")
        if _new_ms or not _os.path.exists(_mp):
            try:
                with open(_mp, "w") as _f:
                    _json.dump(_ms, _f)
                log(y.a, f"[P198] 已写 {_mp}：{list(_ms)}")
            except Exception as _ex:   # noqa: BLE001
                log(y.a, f"[P198] 写 miss_since 失败 {_ex!r}")
        _t0 = _ms[y.name]
        if time.time() - _t0 > TRAIN_STALE_S:
            return 2000
        return 2000 if {n for _p, _c, n in ms_y} & _KEY_TRAIN else 700
    t = R.trainer_for(x, _sk, _far(x), missing_trainer_ids(x))
    if not t:
        x._train_try = time.time()
        if time.time() - getattr(x, "_train_far_log", 0) > 1800:
            x._train_far_log = time.time()
            nt, nd = R.nearest_trainer(x)
            log(x.a, f"缺技能 {[n for _p, _c, n in missing_spells(x)][:4]}，最近的训练师 "
                     f"{nt['npc'] if nt else '无'} 在 {int(nd or 0)} 码外，超过上限 {_far(x)} 码")
        return False
    party.to_train = {y.name for y in need
                      if (R.trainer_for(y, _sk, _far(y), missing_trainer_ids(y)) or {}).get("npc") == t["npc"]}
    # P678：只有一个队员缺技能且他离队长 >300 码，或同一训练师 30 分钟内已是第 3 次发起：缺技能者单人去，不再全队去
    # （全队去会让队长先回头接他、队员又原地等队长，互等 17 分钟；11:10–11:21 同一句「全队去训练师」发了 3 次）
    # P683：训练师离队长 >400 码时，只缺技能的一个人也单人去（见下面条件里的第三项）
    try:
        _tr678 = [ts_ for ts_ in party.__dict__.setdefault("_p678_trips", {}).get(t["npc"], []) if time.time() - ts_ < 1800]
        _tr678.append(time.time())
        party._p678_trips[t["npc"]] = _tr678
        _solo678 = [y for y in party.members if y.name in party.to_train]
        # P925：「同一训练师 30 分钟内第 3 次」原来单独就够（_p678_trips 每次调用都 append，之后恒成立），22:06 法师离队长 3 码也被派去
        # 1600 码外的铁炉堡学 Teleport，路上被 2 只 Dragonmaw 追死。现在第 3 次只在他离队长 >300 码时才算（互等只发生在离得远的时候）；
        # 离队长 ≤300 码且只缺 Teleport / Portal 这类非战斗技能、训练师 >400 码：推迟 30 分钟，等全队下次进城（训练师在队长 400 码内）一起办。
        if len(_solo678) == 1 and _solo678[0] is not m and _solo678[0] in party.followers \
                and (_solo678[0].st.get("life") or {}).get("state", "alive") == "alive":
            _far925 = dist(m.pos, _solo678[0].pos) > 300
            _nc925 = all(("Teleport" in _n or "Portal" in _n) for _p, _c, _n in missing_spells(_solo678[0]))
            if not _far925 and _nc925 and dist(m.pos, (t["x"], t["y"])) > 400:
                _solo678[0]._train_try = time.time() + 1200      # 600 秒冷却在 _train_try 之后算起，合计 30 分钟，到期自动重判
                log_every(m.a, f"p925nc:{_solo678[0].name}", 600,
                          f"[P925] {_solo678[0].name} 只缺非战斗技能 {[n for _p, _c, n in missing_spells(_solo678[0])][:3]}，离队长 "
                          f"{round(dist(m.pos, _solo678[0].pos))} 码，训练师 {t['npc']} 在 {round(dist(m.pos, (t['x'], t['y'])))} 码外，"
                          f"不单人去，推迟 30 分钟等全队进城一起办")
                return False
            if _far925 or dist(m.pos, (t["x"], t["y"])) > 400:
                return _p678_solo_train(m, party, _solo678[0], t)
    except Exception as ex678:   # noqa: BLE001
        log_every(m.a, "p678err", 300, f"[P678] 单人去训练师判断出错，照旧全队去：{repr(ex678)[:80]}")
    log(m.a, f"全队去训练师 {t['npc']}（{'/'.join(party.to_train)} 缺技能：{[n for _p, _c, n in missing_spells(x)][:4]}）")
    res = party.at_npc(t["npc"], (t["x"], t["y"], t["z"]), train_fn(party), only=set(party.to_train)) or {}
    for y in party.members:
        if y.name in party.to_train and res.get(y.name) is None:
            y._train_try = time.time() - 480              # 没走到训练师（被打断）：2 分钟后再去
    party.save()
    return True


P842_WET_WPS = [(-5425, -2930), (-4342, -2560), (-4290, -2610)]   # P842：10:15–10:35 走通进 Wetlands 低地的轨迹
P842_RIDGE = (-4720, -2430)                                       # P842：本地网格最短路翻的 z430 山脊，一直 no_path


def _p842_wet_waypoint(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p842_wet_waypoint(*a, **k)


def follow_route(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.follow_route(*a, **k)


P399_FAR = 1500       # P399：选中的来源点比这更远时，再用 DB 刷新点找离自己最近的
FOCUS_ABS_MAX = 3000  # P213：交任务 NPC 离队伍超过这么远（同图）的任务一律不当 focus / 不补
FOCUS_FAR = 1500     # P151：任务目标离队长超过这么远不当 focus（和 P53 补落后任务的上限一致）
P159_LOW_GAP = 99    # 用户 2026-11-21 关掉（原 2）。P159：任务等级 ≤ 队伍等级 −2 且往返路程超过下面这个数，不当 focus
P159_TRIP_MAX = 600   # P159 重开：任务 11 往返约 700 码没被 800 挡住，降到 600
P174_GAP = 3          # P174：任务等级 ≤ 队伍等级 −3 且实际选中的刷新点超过下面这个距离，这个任务 1 小时不当 focus
P174_TRIP_MAX = 1500
NEAR_DONE_LEFT = 2   # P153：队里持有者里剩余目标数（need-have 合计）≤ 这个数算「快做完」
P153_HOLD_S = 600    # P155(b)：P153 优先的 focus 保持多久
NEAR_DONE_R = 700    # P153：快做完的任务目标点在这么近内，优先当 focus
RESUME_TRIP_R = 1000  # P385：被打断的锁定行程，目标点在这么近内就恢复成 focus
RESUME_TRIP_S = 1800  # P385：行程出发后这么久内才恢复


def _quest_remaining(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_remaining(*a, **k)


_UW_CACHE = globals().get("_UW_CACHE") or {}


def _quest_underwater(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_underwater(*a, **k)


_P672_CACHE = globals().get("_P672_CACHE") or {}


def _p672_dungeon_only(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p672_dungeon_only(*a, **k)


_P793_CACHE = {}


def _p793_eff_level(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p793_eff_level(*a, **k)


def pick_focus(m, party):
    """Choose one quest to work on: the incomplete quest most members share."""
    count = {}
    titles = {}
    far = party.__dict__.get("_far_skip") or {}
    # 战略放弃的任务（Q.SKIP_QUESTS 全局 + 队伍 playbook 的 SKIP_QUESTS）不当 focus：已经在任务日志里的也一样。
    # 第 32 轮：B 的 focus 一直卡在 314 Protecting the Herd（Vagash 11 级精英，组队任务），战略要求放弃但 bot 没入口
    giveup = set(Q.SKIP_QUESTS) | set(getattr(RC.book(party), "SKIP_QUESTS", ()) or ())
    for mem in party.members:
        for q in Q.quest_log(mem):
            if q.get("id") in giveup:
                continue
            if q.get("status") == "incomplete" and q.get("objectives_progress") \
                    and party.skip_focus.get(q["id"], 0) < time.time():
                # P79：只差探索点的任务（击杀/收集都满了）没有可刷的 needs，选它当 focus 只会落到「无任务」刷怪；
                # 探索交给 group_explore（够近或路过时去）。far_skip 里的任务同理不占 focus
                if _needs_explore(q) or far.get(q["id"], 0) > time.time():
                    continue
                # P397：目标物体全在湖底（WET_NOGO 框内、z 低于水面 10 码以上）的任务不当 focus，不再进湖靠游泳计时折返
                if _quest_underwater(m, q["id"]):
                    log_every(m.a, f"p397:{q['id']}", 1800, f"[P397] [{q.get('title')}] 的目标物体在 Everstill 湖底，不当目标")
                    continue
                # P672：quests.json 没有条目的任务，来源只在副本地图（386 What Comes Around… → Stockade）不当目标
                try:
                    if not Q.guide().get(q["id"]):
                        _dm = _p672_dungeon_only(q["id"])
                        if _dm:
                            log_every(m.a, f"p672:{q['id']}", 1800, f"[P672] [{q.get('title')}] 来源只在副本地图 {_dm}，无攻略条目，不当目标")
                            continue
                except Exception as e:   # noqa: BLE001
                    log_every(m.a, "p672err", 600, f"[P672] 判断出错 {e}")
                count[q["id"]] = count.get(q["id"], 0) + 1
                titles[q["id"]] = q["title"]
    hard_all = {}
    for k in list(count):
        hard = quest_too_hard(party, k)
        if not hard:
            # 用户 2026-11-23「当前队伍做卖鱼任务，明显太困难了」：Selling Fish 21 级、队伍 17 级，掉落怪里只有
            # Murloc Shorestriker 16–17 级算在上限内，quest_too_hard 就放行了。任务等级本身比队伍高 QUEST_ABOVE 级以上也不当目标
            qlv = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q["id"] == k), None)
            try:                      # P793：只要物品的声望类任务 QuestLevel 虚高，用 MinLevel 判
                _q0 = qlv
                qlv = _p793_eff_level(k, qlv)
                if qlv != _q0:
                    log_every(m.a, f"p793:{k}", 1800, f"[P793] [{titles.get(k)}] QuestLevel {_q0} 只要物品，按 MinLevel {qlv} 级判")
            except Exception as e:   # noqa: BLE001
                log_every(m.a, "p793err", 600, f"[P793] 判断出错 {e}")
            if qlv and qlv > party_level(party) + _quest_above(party):   # P577：5 人全在场放宽到 +3
                hard = (f"任务等级 {qlv}", qlv)
            if not hard:
                try:                      # P577（接 P554）：精英来源任务，全员在场且条件满足才当目标
                    _eb = quest_elite_block(party, k, qlv)
                    if _eb:
                        hard = (f"精英来源（{_eb}）", qlv or 0)
                        log_every(m.a, f"p577:{k}", 1800, f"[P577] [{titles.get(k)}] {_eb}，不当目标")
                except Exception as e:   # noqa: BLE001
                    log_every(m.a, "p577err", 600, f"[P577] 精英判断出错 {e}")
            if not hard and qlv and qlv > party_level(party) + QUEST_ABOVE or (not hard and _p577_has_elite(k)):
                try:                      # P577（第二次）：放宽出来的任务（等级 +3 / 精英来源）还要来源刷新点安全，不能落在营地圈 / 死亡点 / 穿营路线上
                    _sb = _p577_source_unsafe(m, k)
                    if _sb:
                        hard = (f"放宽任务但来源不安全（{_sb}）", qlv or 0)
                        log_every(m.a, f"p577s:{k}", 1800, f"[P577] [{titles.get(k)}] 放宽后仍不当目标：{_sb}")
                except Exception as e:   # noqa: BLE001
                    log_every(m.a, "p577serr", 600, f"[P577] 来源安全判断出错 {e}")
        if hard:
            count.pop(k)
            hard_all[k] = list(hard)
            if time.time() - party.__dict__.setdefault("_hard_log", {}).get(k, 0) > 600:
                party._hard_log[k] = time.time()
                log(m.a, f"[{titles.get(k)}] 的怪 {hard[0]} 有 {hard[1]} 级，太高，等队伍升级再做")
    for k in list(count):                        # 用户 2026-11-22：任务怪全都比队伍低 5 级以上（队伍平均 ≥14）只顺路做
        _lm = quest_low_mobs(party, k)
        if _lm:
            d = _quest_near_dist(m, k)
            if d is None or d > LOW_PASSBY:
                count.pop(k)
                log_every(m.a, f"lowmobfocus:{k}", 1800, f"[{titles.get(k)}] 的怪 {_lm[0]}（{_lm[1]} 级）比队伍低 "
                          f"{LOWMOB_GAP} 级以上，不当目标，路过再做")
    for k in list(count):                        # 用户 2026-11-20：比队伍低 5 级以上的任务只顺路做
        lv = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q["id"] == k), None)
        if too_low(party, lv):
            d = _quest_near_dist(m, k)
            if d is None or d > LOW_PASSBY:
                count.pop(k)
                log_every(m.a, f"lowfocus:{k}", 1800, f"[{titles.get(k)}]（{lv} 级）比队伍低 {LOW_GAP} 级以上，"
                          f"目标{'位置不明' if d is None else f' {round(d)} 码外'}，不当目标，路过再做")
    # P159：低价值远程任务不当 focus（10 级任务 Riverpaw Gnoll Bounty 对 12–15 级队伍，目标 + 交任务人往返合计
    # >800 码，25 分钟全在赶路、0 场目标怪战斗，经验/时 284–344）。差得多的任务（只差 ≤NEAR_DONE_LEFT 个目标）不拦
    for k in list(count):
        try:
            lv = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q["id"] == k), None)
            if not lv or lv > party_level(party) - P159_LOW_GAP:
                continue
            r = _quest_remaining(party, k)
            if r is not None and r <= NEAR_DONE_LEFT:
                continue
            d = _quest_near_dist(m, k)
            ep = quest_ender_pos(m.map, k)
            de = dist(m.pos, ep) if ep else None
            if d is not None and d + (de or 0) > P159_TRIP_MAX:
                count.pop(k)
                log_every(m.a, f"p159:{k}", 1800,
                          f"[P159] [{titles.get(k)}]（{lv} 级，队伍 {party_level(party)} 级）目标 {round(d)} 码 + 交任务 "
                          f"{round(de) if de is not None else '?'} 码 > {P159_TRIP_MAX}，奖励低，不当目标，路过再做")
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "p159err", 600, f"[P159] 低价值远程任务判断出错：{repr(ex)[:100]}")
    # P209：18:00–18:43 队伍 15–16 级一直 focus 7 级的 Gold Dust Exchange（就在身边，LOW_PASSBY 放行），
    # 全是灰名怪，60 分钟经验 0，P159 又把 Westfall 的目标挡了回不去。比队伍低 LAG_LOW_GAP 级以上、
    # 又不是只差一点的任务，不论远近都不当 focus（P207 只管了「补落后」分支，focus 选择没管）
    for k in list(count):
        try:
            lv = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q["id"] == k), None)
            if not lv or lv > party_level(party) - LAG_LOW_GAP:
                continue
            r = _quest_remaining(party, k)
            if r is not None and r <= NEAR_DONE_LEFT:
                continue
            count.pop(k)
            log_every(m.a, f"p209:{k}", 900,
                      f"[P209] [{titles.get(k)}]（{lv} 级）比队伍 {party_level(party)} 级低 ≥{LAG_LOW_GAP} 级，灰名怪没经验，不当目标")
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "p209err", 600, f"[P209] 判断出错：{repr(ex)[:100]}")
    # P151：目标离队长 >FOCUS_FAR 码的任务不当 focus（B 并入 A 后带来的 Dun Morogh 任务 Frostmane Hold 287
    # 占住 focus 36+ 分钟，Westfall 的 Westfall Stew 只差 1 个 Murloc Eye 却从没轮到）。路过再做；
    # 查不到目标位置（None）时保持原样，不误杀。
    for k in list(count):
        try:
            d = _quest_near_dist(m, k)
        except Exception:   # noqa: BLE001
            d = None
        if d is not None and d > FOCUS_FAR:
            count.pop(k)
            log_every(m.a, f"farfocus:{k}", 1800,
                      f"[{titles.get(k)}] 目标在 {round(d)} 码外（>{FOCUS_FAR}），不当目标，路过再做")
    # P213：19:17 P212 放掉 Poor Old Blanchy 后 focus 换成 Dun Morogh 的 Filthy Paws（B 并队前遗留），触发 5908 码长途锁定行程，
    # 队伍留在 Elwynn 空转。目标是物体（_quest_near_dist 查不到）时 P151 挡不住，再按交任务 NPC 的位置挡一次：
    # 交任务 NPC 离队伍 >FOCUS_ABS_MAX 码（同一张地图）的任务不当 focus
    for k in list(count):
        if _quest_too_far_abs(m, k):
            count.pop(k)
            log_every(m.a, f"p213:{k}", 1800,
                      f"[P213] [{titles.get(k)}] 交任务 NPC 离队伍 >{FOCUS_ABS_MAX} 码，别区遗留任务，不当目标")
    if not count:
        if party.focus is not None:
            party.focus = None
        return None
    lag0 = {k: v for k, v in lagging_quests(party).items() if party.skip_focus.get(k, 0) < time.time()
            and not _p551_lag_skip(party, m, k)       # P551：和 follow_route 的 lag 同一套过滤，避免 focus 来回换
            and not (not Q.guide().get(k) and _p672_dungeon_only(k))}   # P672：无攻略条目且来源只在副本的任务也不补
    # P153：只差 1–2 个目标、目标点 ≤NEAR_DONE_R 码的任务优先于「差得多的任务」当 focus
    # （Westfall Stew 只差 1 个 Murloc Eye，离队长约 500 码，却被 focus=11 Riverpaw Gnoll Bounty 占着 60 分钟没轮到）
    if not trip_locked(party):
        try:
            nd = {}
            for k in count:
                r = _quest_remaining(party, k)
                if r is not None and r <= NEAR_DONE_LEFT:
                    d = _quest_near_dist(m, k)
                    if d is not None and d <= NEAR_DONE_R:
                        nd[k] = (r, d)
            if nd and not (party.focus in nd):
                k = min(nd, key=lambda x: (nd[x][0], nd[x][1], x))
                if party.focus is None or party.focus not in count or party.focus != k:
                    log(m.a, f"[P153] [{titles.get(k)}] 只差 {nd[k][0]} 个目标、目标点 {round(nd[k][1])} 码，"
                             f"优先于当前目标 {titles.get(party.focus) if party.focus else '无'}")
                    party.focus = k
                    party.__dict__["_p153_hold"] = (k, time.time() + P153_HOLD_S)   # P155(b)：10 分钟内不被落后任务抢回
                    return k
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "p153err", 600, f"[P153] 近完成任务优先判断出错：{repr(ex)[:100]}")
    # P385：锁定行程（去某任务的刷新点/箱子）被学专业、送信、清包等打断后，落地时目标点 ≤RESUME_TRIP_R 码，
    # 直接把那个任务恢复成 focus（Humble Beginnings 的箱子离 Thor 落点 712 码，超过 NEAR_DONE_R 一直排不上，60+ 分钟 0/1）
    try:
        _lt = party.__dict__.get("_last_trip")
        if _lt and time.time() - _lt[1] < RESUME_TRIP_S and _lt[0] in count and party.focus != _lt[0] \
                and party.skip_focus.get(_lt[0], 0) < time.time() and _lt[0] not in Q.SKIP_QUESTS and not trip_locked(party):   # P597：标跳过的不捡回
            _d = _quest_near_dist(m, _lt[0])
            if _d is not None and _d <= RESUME_TRIP_R:
                log(m.a, f"[P385] 恢复被打断的行程目标 [{titles.get(_lt[0])}]（目标点 {round(_d)} 码），"
                         f"原 focus {titles.get(party.focus) if party.focus else '无'}")
                party.focus = _lt[0]
                party.__dict__["_p153_hold"] = (_lt[0], time.time() + P153_HOLD_S)
                return _lt[0]
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p385err", 600, f"[P385] 恢复行程目标出错：{repr(ex)[:100]}")
    _h = party.__dict__.get("_p153_hold")
    if _h and _h[0] == party.focus and party.focus in count and time.time() < _h[1]:
        return party.focus                       # P155(b)：P153 切来的近完成任务 10 分钟内保持
    # 用户 2026-11-22「任务优先做大家都有的任务」：当前目标不是持有人数最多的任务时也换
    _maxc = max(count.values()) if count else 0
    if party.focus in count and count[party.focus] < _maxc and not trip_locked(party):
        log_every(m.a, f"sharedfocus:{party.focus}", 600,
                  f"[共享优先] [{titles.get(party.focus)}] 只有 {count[party.focus]} 人有，"
                  f"有 {_maxc} 人共享的任务，换目标")
    elif party.focus in count and (not lag0 or party.focus in lag0 or trip_locked(party)):
        return party.focus                       # keep the focus unless a teammate needs help
    if not count:
        return None
    levels = {q["id"]: q.get("level", 1) for mem in party.members for q in Q.quest_log(mem)}
    # 职业任务优先：谁的职业任务，全队先帮他做（即使只有一个人持有）
    cls_of = {q["id"]: (Q.guide().get(q["id"]) or {}).get("required_classes", 0) for mem in party.members
              for q in Q.quest_log(mem)}
    # 用户 2026-11-22：先做共享人数最多的任务；同样人数里先帮落后的队友，再低等级优先、职业任务优先
    lag = lagging_quests(party)
    party.focus = min(count, key=lambda k: (-count[k], 0 if k in lag else 1, levels.get(k, 1),
                                            0 if cls_of.get(k) else 1, k))
    log_every(m.a, f"focuslog:{party.focus}:{count[party.focus]}", 60,
              f"当前目标任务: [{titles[party.focus]}]（{count[party.focus]} 人共享）")   # P474：每循环重复刷屏，同一条 60 秒一行
    if len(count) > 1:                           # Decider D3 训练数据：只有一个候选时没有可选的
        import decisions as _DEC
        _DEC.focus_pick(m, party, count, titles, levels, cls_of, lag, hard_all, party.focus)
    return party.focus


SRC_LOCK_TRIPS = 3       # P65 再开：30 分钟内去同一来源被截走这么多次就锁定
SRC_LOCK_WINDOW = 1800
SRC_LOCK_S = 600         # 锁定最多 10 分钟（到达后从到达起再算 10 分钟）


def _src_lock(party):
    """P65 再开：当前锁定的 (qid, (kind, name), 到期时间)，过期返回 None。"""
    v = getattr(party, "_src_lock_v", None)
    if v and v[2] > time.time():
        if len(v) >= 4:
            # P170(a)：08:38:23 锁定行程「去 Morgan the Collector 620 码，走到之前不换来源」，6 秒后死在刚团灭的 Murloc 营地 (-9248,-1201)。
            # 行程锁定期间，队长 150 码内已有 ≥2 个热死亡点（怪）就解锁、10 分钟内不再按行程锁，让选点逻辑重新避开死亡点
            try:
                _lp = party.leader.pos
                _n = sum(1 for d in _danger0.death_spots(party.leader.map) if dist(_lp, d) <= 150)
                if _n >= 2:
                    party._src_lock_v = None
                    party._trip_unlock_t = time.time()
                    log_every(party.leader.a, "p170_unlock", 60,
                              f"[P170] 解除行程锁定（任务 {v[0]} {v[1][1]}）：队长 150 码内有 {_n} 个近期死亡点")
                    return None
            except Exception:   # noqa: BLE001
                pass
        return v
    if v:
        party._src_lock_v = None
        if len(v) < 4:                           # P111：行程锁定过期不清 3 趟计数（那趟没走到，照样算一趟）
            party.__dict__.get("_src_trips", {}).pop((v[0], v[1]), None)
    return None


_LOOT_DB = {}
COLLECT_DB_CHANCE = 10.0   # P65 重开第 2 次：掉率 ≥10% 的怪才算来源（Murloc Raider 29.9%，Murloc 1.4% 不算）


def _collect_db_src(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._collect_db_src(*a, **k)


def _collect_db_spawns(m, party, qid, item):
    """P65 重开第 2 次：收集物品在 world 里没有点时，用掉落它的、等级在上限内的怪的 DB 刷新点。"""
    cap = party_level(party) + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    pts = []
    for n, lo in _collect_db_src(item):
        if lo > cap or (_MOB_LV.get(n) or 0) > cap + 1 or _rare_mob(n) or _friendly_mob(m.map, n):
            continue
        pts += db_spawns(m.map, n)
    # 用户 2026-11-23：Hilary's Necklace 的来源是物体 Glinting Mud（湖底 10 个），原来只查怪，DB 点一直 0、从没去过。
    # 攻略里标 object_loot 的来源物体也用它们的 DB 刷新点（gameobject 表）
    try:
        g = Q.guide().get(qid) or {}
        objs = {s.get("name") for o in (g.get("objectives") or []) if o.get("target") == item or o.get("name") == item
                for s in (o.get("sources") or []) if s.get("kind") == "object_loot" and s.get("name")}
        for on in objs:
            # 水下的物体：去它正上方的水面（不低于自己现在的高度），到了看见再潜水开（tactics.dive_open）
            pts += [[x, y, max(z, m.pos[2])] for x, y, z in db_object_spawns(m.map, on)]
    except Exception:   # noqa: BLE001
        pass
    # 只要离队伍 1500 码内的（同名怪在别的区也有刷新点，如 Silverpine 的 Vile Fin）
    # 用户 2026-11-25「修 117 的来源和 force 循环」：用户指令点名（force）的任务，队伍在暴风城时 Westfall 农场的
    # Harvest Watcher 离 anchor 约 1700 码，被 1500 码滤光，Hops「DB 点 0」161 分钟 0 趟。指令任务按自己的位置放宽到 4000 码
    if _forced_order(party, qid):
        return [p for p in pts if dist(p, m.pos) < 4000]
    return [p for p in pts if dist(p, party.anchor or m.pos) < 1500]


def _forced_order(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._forced_order(*a, **k)


_OBJ_CACHE = globals().get("_OBJ_CACHE") or {}


def db_object_spawns(map_id, name):
    """Server DB spawn points of a gameobject (by exact name) on this map."""
    key = (map_id, name)
    if key not in _OBJ_CACHE:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            _OBJ_CACHE[key] = [list(r) for r in db.execute(
                "SELECT g.position_x, g.position_y, g.position_z FROM gameobject g JOIN gameobject_template t ON t.entry = g.id "
                "WHERE t.name = ? AND g.map = ?", (name, map_id))]
            db.close()
        except Exception:   # noqa: BLE001
            _OBJ_CACHE[key] = []
    return _OBJ_CACHE[key]


SRC_STARVE_S = 3600      # P65 重开第 2 次：focus 任务的某个收集物品这么久 0 趟「全队前往」→ 锁定它
ROUTE_NEAR_SRC = 600     # P97：路线 do 步骤出发前，这么近内有同级来源就不去目标区


CROWD_R = 30             # P98：刷新点这么近内的别的敌对怪算「密」
_CROWD_PTS = globals().get("_CROWD_PTS") or {}
# 用户 2026-11-27：选怪不能只数目标周围 30 码一圈，要按拉怪站位看向目标的视角锥判断扎不扎堆。
# 左一只、右一只分在两侧的不算扎堆；只有目标贴身（社交连带）的怪、以及锥里（目标前后一条线上）的怪才算。
CONE_HALF_DEG = 30       # 视角锥半角：拉怪站位 → 目标方向两侧各 30°
CONE_PULL_D = 30         # 拉怪站位离目标这么远（远程开怪距离）；人比这更近就用人自己的位置
CROWD_LINK_R = 10        # 目标这么近内的怪不看方位，一律算会一起来（同 power.LINK_R）


def _pull_origin(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._pull_origin(*a, **k)


def _cone_hit(origin, p, q):
    """q 算不算和 p 扎堆：q 在 p 的 CROWD_LINK_R 码内，或在 CROWD_R 码内且落在 origin→p 的视角锥里。"""
    dq = dist(q, p)
    if dq <= CROWD_LINK_R:
        return True
    if dq > CROWD_R:
        return False
    if origin is None:
        return True
    vx, vy = p[0] - origin[0], p[1] - origin[1]
    wx, wy = q[0] - origin[0], q[1] - origin[1]
    nv, nw = _math.hypot(vx, vy), _math.hypot(wx, wy)
    if nv < 1e-6 or nw < 1e-6:
        return True
    c = max(-1.0, min(1.0, (vx * wx + vy * wy) / (nv * nw)))
    return _math.degrees(_math.acos(c)) <= CONE_HALF_DEG


def _spot_crowd(m, p, view=None):
    """P98：classic.db 里 p 点 CROWD_R 码内、除这个点自己（3 码内）以外的敌对怪数（友方按名字排除），刷新点按 5 码格缓存。
    给了 view（从哪里看过去，一般是 m.pos）就只数视角锥里和贴身的怪（_cone_hit）；不给就数整圈（站位安全检查用）。"""
    key = (m.map, round(p[0] / 5), round(p[1] / 5), "lv")    # P769：缓存带等级的原始点，计数时再按 m.level 过滤；key 加 "lv" 避开热更新前的旧格式
    pts = _CROWD_PTS.get(key)
    if pts is None:
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT c.position_x, c.position_y, t.Name, MAX(t.MaxLevel, t.MinLevel) FROM creature c JOIN creature_template t ON t.Entry = c.id "
                "WHERE c.map = ? AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ? AND t.MinLevel > 1 "
                # P768：铁炉堡 Ironforge Guard（faction 57）、商人 / 训练师（NpcFlags≠0）、Coldmine Explorer（1216）被当怪，P158 等 123–234 秒；
                # 与 _line_high 同一过滤（友好阵营 + NpcFlags=0）
                f"AND t.NpcFlags = 0 AND t.Faction NOT IN ({','.join(map(str, ALLY_FACTIONS))})",
                (m.map, p[0] - CROWD_R, p[0] + CROWD_R, p[1] - CROWD_R, p[1] + CROWD_R)).fetchall()
            db.close()
        except Exception as ex768:   # noqa: BLE001
            log_every(m.a, "p768err", 300, f"[P768] _spot_crowd 查询出错：{repr(ex768)[:80]}")
            return 0
        pts = [(x, y, lv or 0) for x, y, nm, lv in rows if 3 < dist((x, y), p) <= CROWD_R and not _friendly_mob(m.map, nm)]
        if len(_CROWD_PTS) > 5000:
            _CROWD_PTS.clear()
        _CROWD_PTS[key] = pts
    # P769：22–23 级队员被铁炉堡外 7–12 级灰怪（Frostmane / Tunnel Rat 等）算成「30 码内 3–4 只」，P158 / P440 / P729 互等 900 秒。
    # 灰怪不主动攻击、一刀一只，不计入扎堆；角色等级未知（0）时不过滤。所有调用入口（选点、P158、P271、P440、P255 的 _near_dense）共用此函数
    lvl769 = getattr(m, "level", 0) or 0
    live = [(x, y) for x, y, lv in pts if not lvl769 or lv > lvl769 - 8]
    if len(live) < len(pts):
        log_every(m.a, "p769gray", 300, f"[P769] {[round(p[0]), round(p[1])]} {CROWD_R} 码内含灰怪 {len(pts) - len(live)} 只已忽略"
                                         f"（等级 ≤ {lvl769 - 8}，角色 {lvl769} 级）")
    if view is None:
        return len(live)
    o = _pull_origin(view, p)
    return sum(1 for q in live if _cone_hit(o, p, q))


def _sparse_pts(m, party, name, pts):
    """P98 第 1 条：B（没有治疗）按「最近」选进了 (-5045,-2912)：80 码内 9 只、Elder Black Bear 30 码内还有 4 只。
    最近的 8 个刷新点里，没有治疗只留 30 码内别的怪 ≤1 只的点，有治疗 ≤2 只；都不满足就照原样。"""
    try:
        lim = 1 if _no_healer(party) else 2
        near = sorted(pts, key=lambda q: dist(m.pos, q))[:8]
        ok = [q for q in near if _spot_crowd(m, q, view=m.pos) <= lim]
        if not ok:
            return pts
        if ok[0] is not near[0]:
            log_every(m.a, f"sparse:{name}", 600,
                      f"[选点] {name} 最近的刷新点 {[round(v) for v in near[0][:2]]} {CROWD_R} 码内有 "
                      f"{_spot_crowd(m, near[0], view=m.pos)} 只别的怪（{'没有治疗' if lim == 1 else '有治疗'}上限 {lim}），"
                      f"改去 {[round(v) for v in ok[0][:2]]}（{_spot_crowd(m, ok[0], view=m.pos)} 只，"
                      f"{round(dist(m.pos, ok[0]))} 码）")
        return ok
    except Exception:   # noqa: BLE001
        return pts


def _route_near_src(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._route_near_src(*a, **k)


def _route_area_overcap(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._route_area_overcap(*a, **k)


SRC_DIAG_EVERY = 600     # P65 第 3 次重开：来源诊断每 10 分钟一条


def _src_diag_tick(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._src_diag_tick(*a, **k)


def _starved_src(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._starved_src(*a, **k)


def _note_src_trip(m, party, qid, key, d=0):
    """P65 再开：记一次「全队前往 X 刷新点」出发（同一来源 60 秒内连续的算同一趟）。
    30 分钟内 ≥3 趟都没到（中途被别的来源 / 低等级任务截走），就锁定这个来源。
    P111 第 1 条：A 13:49 / 14:18 / 14:30 三趟去 Murloc Raider（625–1014 码）都被截走（另一来源退避到期、
    分装备后顺路清包），间隔超过 30 分钟窗口，3 趟锁定一直没触发。长途（>LONG_TRIP）出发就锁定这一趟，
    到达后照 _src_arrived 转成 10 分钟的来源锁定；锁定期间仍可顺路打怪（_detour 按这一趟计数）。"""
    if _src_lock(party):
        return
    if d > LONG_TRIP and time.time() - getattr(party, "_trip_unlock_t", 0) > 600:
        party._src_lock_v = (qid, key, time.time() + 1.5 * d * 1.3 / RUN_SPEED + 120, "trip")
        party._last_trip = (qid, time.time())   # P385
        log_every(m.a, f"triplock:{qid}:{key[1]}", 300,
                  f"[锁定行程] 去 {key[1]}（任务 {qid}）{round(d)} 码，走到之前不换来源、不顺路清包")
    trips = party.__dict__.setdefault("_src_trips", {})
    now = time.time()
    last = party.__dict__.get("_src_last", {})
    if last.get(key) and last[key][0] == qid and (
            now - last[key][1] < 60
            or (getattr(party, "_src_open", None) == (qid, key) and now - last[key][1] < 600)):
        # 小问题（第 27 轮）：没到达也没换目的地的同一趟路不重复计数
        last[key] = (qid, now)
        return
    party._src_open = (qid, key)
    last[key] = (qid, now)
    party._src_last = last
    ts = [t for t in trips.get((qid, key), []) if now - t < SRC_LOCK_WINDOW] + [now]
    trips[(qid, key)] = ts
    if len(ts) >= SRC_LOCK_TRIPS:
        party._src_lock_v = (qid, key, now + SRC_LOCK_S)
        party._src_arr = None
        log(m.a, f"[锁定来源] {key[1]}（任务 {qid}）30 分钟内出发 {len(ts)} 次都被截走，"
                 f"接下来 {SRC_LOCK_S // 60} 分钟只去这里，不换任务、不打别的来源")


def _src_arrived(m, party, qid, key):
    """P65 再开：到了锁定的来源点：从现在起在这里刷 10 分钟（或物品够了自动解锁）。"""
    v = _src_lock(party)
    party._src_open = None                       # 到了：下一次出发算新的一趟
    party.__dict__.get("_src_trips", {}).pop((qid, key), None)
    if v and v[0] == qid and v[1] == key and not getattr(party, "_src_arr", None) == v[:2]:
        party._src_arr = v[:2]
        party._src_lock_v = (qid, key, time.time() + SRC_LOCK_S)
        log(m.a, f"[锁定来源] 到了 {key[1]} 刷新点，在这里刷 {SRC_LOCK_S // 60} 分钟或刷够再走")


def leader_tick(m, party):
    _PARTY_OF_LEADER[m.a.n] = party
    if type(party) is not Party and type(party).__name__ == "Party":
        party.__class__ = Party                  # P385：热更新后旧实例换成带 focus 属性的新类
    try:
        poll_server_updates(m)                   # 服务器新版本 → 拉更新日志（用户 2026-11-20）
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "chlog_err", 1800, f"[服务器更新] 检查出错：{repr(ex)[:80]}")
    # P43：有人走进远高于队伍等级的区域（如 9 级战士走到 43–50 级的 Searing Gorge），炉石冷却好了就全队回家
    if danger_zone_escape(m, party):
        return
    # 人工指令和"装备要修"每轮都看（不放在每分钟的背包检查里：队长忙别的事时那段可能好几分钟走不到）
    read_control(party)
    try:                                            # 用户 2026-11-25「旱季……还有人差 1 个道具」：重接的可重复任务，用不上就放弃
        if not any(x.st.get("combat") for x in party.members) and drop_spare_repeatables(m, party):
            return
        if bandage_cloth_share(m, party):           # 用户 2026-11-25：没绷带的人先从队友那拿亚麻布
            return
        # 指令点名的任务（如旱季补啤酒桶）在下面 focus 段就 return，分任务物品原来排在后面轮不到：指令任务期间提前分
        _o0 = party.__dict__.get("_order") or {}
        if _o0.get("do") == "quest" and _o0.get("left") and group_share_quest_items(m, party):
            return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "droprep_err", 600, f"[可重复任务] 出错：{repr(ex)[:100]}")
    if getattr(party, "_mail_now", False) and not any(x.st.get("combat") for x in party.members):
        party._mail_now = False
        group_mail(m, party)
        return
    for x in party.members:
        if getattr(x, "_repair_now", False) and durability_min(x) >= 0.999 and not getattr(x, "_dur_broken", 0):
            x._repair_now = False                # 已经修满（手动 / 别的路径修的），别再全队回城
            x._needs_repair = False
    broken = [x.name for x in party.members if getattr(x, "_repair_now", False)]
    if broken and not party.cleanup and time.time() - getattr(party, "last_cleanup_try", 0) > 120 \
            and time.time() > getattr(party, "_p360_until", 0):
        # P804：队长 600 码内没有修理商时，全队回城只会去普通商人（Kixxle 不能修理）清包，每 2 分钟重发一次。
        # 保留 _repair_now（路过 / 下次进城再修，见 town_repair），30 分钟内不发令
        try:
            _rd804 = [dist(m.pos, p) for n, p in world.npcs_with_role(m.map, "vendor")
                      if "repair" in (world._mem["npcs"].get(f"{m.map}:{n}", {}).get("roles") or [])]
            if not _rd804 or min(_rd804) > 600:
                party._p360_until = time.time() + 1800
                log_every(m.a, "p804", 600, f"[P804] {'/'.join(broken)} 装备要修，但 600 码内没有修理商"
                          f"（最近 {round(min(_rd804)) if _rd804 else '无'} 码），30 分钟内不发令全队回城，路过修理商时再修")
                broken = []
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "p804_err", 600, f"[P804] 修理商距离判断出错：{repr(ex)[:80]}")
    if broken and not party.cleanup and time.time() - getattr(party, "last_cleanup_try", 0) > 120 \
            and time.time() > getattr(party, "_p360_until", 0):
        # 装备快坏 / 武器已坏：不受清包退避限制，直接回城找能修理的商人（group_cleanup 优先选修理商）
        log(m.a, f"{'/'.join(broken)} 装备要修，全队回城修理")
        party.cleanup = True
        party.force_sell = True
        party.last_cleanup_try = time.time()
    _PARTY_MIN_LVL["v"] = party_level(party)
    RC.ensure_roles(party)                       # 名单变化（重组/掉线/死亡/升级）就重新分配定位
    if common_tick(m, party):
        return
    if not any(x.st.get("combat") for x in party.members) and rescue_stranded_ghost(party):   # P219
        return
    if party.anchor is None:
        party.anchor = m.pos
    if not any(x.st.get("combat") for x in party.members) and _p668_leader_out(m, party):   # P668 d)
        return
    if party.resting - {m.name} and not low_level_mode(party):   # ≥10: wait for teammates eating/drinking
        time.sleep(2)
        return
    # 队员在战斗：队长过去帮忙，绝不自己走开
    # P30：够不到的怪（BAD_TARGETS）不去帮，叫队员回队长身边；坐着（吃喝）先站起来再打
    # P964：队长自己复活虚弱（−75% 属性）且身上没怪时不「过去帮忙」（22:17:42 起走近放 Holy Light，22:18:44 死）；
    # 跳过整段帮忙，落到后面的「虚弱期原地等 / 回城办事」分支。期限＝虚弱结束；队长被打时 _p964_sick_idle 为 False，照旧
    _skip964 = _p964_sick_idle(m)
    if _skip964:
        log_every(m.a, "p964help", 60, f"[P964] 队长复活虚弱还剩 {round(res_sick_left(m))} 秒，身上没怪，队员战斗也不过去帮忙")
    for f in ([] if _skip964 else party.followers):
        att = [a for a in f.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 40]
        if f.st.get("combat") and att and f.st.get("life", {}).get("state") == "alive":
            ok = [a for a in att if not T.is_bad(a.get("id"))]
            if not ok:
                fp0 = f.st.get("pos")
                if f.cls in T.HEALERS and f.st.get("hp_pct", 100) < 60 and fp0 \
                        and time.time() - getattr(f, "_heal_rescue_t", 0) > 20:
                    # P131 第 1 条：18:15–18:19 牧师一个人被 Defias Trapper + Looter 追着打（71% → 28%），
                    # 队长两次判「够不到」不去，18:19:21 牧师死。治疗 <60% 血时不放弃：队长走到治疗本人身边，
                    # 怪追着治疗过来就能打到；到了还打不到就站在治疗旁边（他会往队长这边退）
                    f._heal_rescue_t = time.time()
                    log(m.a, f"[帮忙] {f.name}（治疗，{f.st.get('hp_pct')}% 血）在打的怪够不到，队长走到他身边")
                    stand_up(m)
                    try:
                        goto(m.a, fp0["x"], fp0["y"], fp0.get("z", m.pos[2]), tol=5, timeout=25, max_legs=3)
                    except Exception:   # noqa: BLE001
                        pass
                    m.status()
                    near = [a for a in att if a.get("pos") and dist(m.pos, a["pos"]) <= 30]
                    if near:
                        m.fight(min(near, key=lambda a: dist(m.pos, a["pos"]))["id"], timeout=30)
                        m.loot_nearby(40)
                    return
                # P834：Wetlands 00:37:31 队员在低地被 3–5 只怪围、队长在悬崖上「够不到，不过去」，150 秒死 3 人。
                # 队员血 <60% 或围攻怪 ≥3 只、离队长 >50 码：队长走服务器寻路到队员 50 码内（≤40 秒，30 秒限频），到不了再照旧
                try:
                    if fp0 and (f.st.get("hp_pct", 100) < 60 or len(att) >= 3) and dist(m.pos, (fp0["x"], fp0["y"])) > 50 \
                            and time.time() - getattr(f, "_p834_t", 0) > 30:
                        f._p834_t = time.time()
                        log_every(m.a, f"p834:{f.name}", 20, f"[P834] {f.name}（血 {f.st.get('hp_pct')}%，{len(att)} 只怪在打，够不到）"
                                                           f"离队长 {round(dist(m.pos, (fp0['x'], fp0['y'])))} 码，队长走过去到 50 码内（≤40 秒）")
                        stand_up(m)
                        goto(m.a, fp0["x"], fp0["y"], fp0.get("z", m.pos[2]), tol=45, timeout=40, max_legs=4)
                        m.status()
                        return
                except Exception as ex834:   # noqa: BLE001
                    log_every(m.a, "p834err", 300, f"[P834] 队长走向被围队员出错：{repr(ex834)[:80]}")
                log_every(m.a, f"helpbad:{f.name}", 120,
                          f"{f.name} 在打的怪够不到，不过去帮忙，等它回到队长身边")
                continue
            a = min(ok, key=lambda a: a.get("distance") or 99)
            _ents = m.look(limit=60)
            strong = next((x for x in ok if _strong_mob(party, x, _ents)), None)
            if strong:
                # P121：攻击队员的怪是高 ≥5 级或稀有/精英，不过去帮忙，全队撤（被打的人 _retreat_to_leader 往队长这边退）
                sp = strong.get("pos")
                _note_strong_alert(party, sp, strong.get("name") or "")      # P178
                if sp:
                    # P176(c)：09:42 撤退点只离怪 45 码，高级怪追着打，撤 4 次（135–165 码外）仍有人死；撤远一点
                    # P178：10:08:36 / 10:08:54 撤到 90 码后 4 秒、17 秒仍有人死，撤到 ≥100 码
                    _retreat_from(m, party, (sp["x"], sp["y"]) if isinstance(sp, dict) else sp,
                                  f"{f.name} 在被 {strong.get('name')}（{strong.get('level') or '?'} 级/稀有或高级）打",
                                  d=100)
                else:
                    time.sleep(2)
                return
            fp = f.st.get("pos")
            if _no_healer(party) and fp:
                # P125 第 3 条：17:34:41 队长过去帮法师打 Tunnel Rat Scout，30 秒后两人死在密集区。
                # 没有治疗的队，被帮的队员在跳过的密集点旁（或那里本身很密）时不过去，叫他往队长这边退
                fq = (fp["x"], fp["y"], fp.get("z", 0))
                dense = _near_dense(m, party, fq) if dist(m.pos, fq) > 25 else None
                if dense:
                    log_every(m.a, f"helpdense:{f.name}", 60,
                              f"[帮忙] {f.name} 在密集点旁（{dense}），没有治疗不过去，叫他往队长这边退")
                    _retreat_from(m, party, fq, f"{f.name} 在密集点旁战斗")
                    return
            if a.get("pos") and dist(m.pos, a["pos"]) <= 200:
                # 用户 2026-11-21「小队正在经历团灭」：21:41 牧师在 Riverpaw 怪簇（P217 营地区）被 Gnoll + Scout 打，
                # 队长带全队过去帮忙，21:41:10–21:41:40 牧师、队长、法师先后死。帮之前算一下：被打的人那边的怪群
                # （攻击者 + 附近会被带进来的满血怪）对上「队长身边的人 + 被打的人」，打不过就全队撤，让他往队长这边跑
                try:
                    _ae = next((x for x in _ents if x.get("id") == a.get("id")), None)
                    if _ae is not None:
                        _plv = _power.party_level(party)
                        _mobs = _power.pack(m, party, _ae, _ents)
                        for _o in ok:                    # 攻击者都算进去（有的不在 10 码内）
                            _oe = next((x for x in _ents if x.get("id") == _o.get("id")), None)
                            if _oe is not None and all(z.get("id") != _oe["id"] for z in _mobs):
                                _mobs.append(_oe)
                        _need = sum(_power.mob_power(o, _plv) for o in _mobs) * (1 + _power.PACK_EXTRA * (len(_mobs) - 1))
                        _side = [x for x in party.members if (x.st.get("life") or {}).get("state", "alive") == "alive"
                                 and x.st.get("pos") and (x is f or x is m
                                                          or dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) <= 40)]
                        _have = sum(_power.member_power(x, _plv) for x in _side) * \
                            (_power.HEAL_MULT if _power._healer_ok(_side) else 1.0)
                        if _have < _need and fp:
                            log_every(m.a, f"helpweak:{f.name}", 20,
                                      f"[战力] {f.name} 被 {len(_mobs)} 只怪打（战力 {_need:.1f}），队长身边 + 他一共 {_have:.1f}，"
                                      f"打不过，不整队冲进去，全队撤、叫他往队长这边退")
                            _retreat_from(m, party, (fp["x"], fp["y"]), f"{f.name} 那边怪太多（战力 {_need:.1f} > {_have:.1f}）")
                            return
                except Exception as ex:   # noqa: BLE001
                    log_every(m.a, "helpweak_err", 600, f"[战力] 帮忙前评估出错：{repr(ex)[:80]}")
                # P377：22:11:22 队长喊撤（战力 4.1 > 3.7），22:11:50 就「过去帮忙」回到同一群 Murloc，22:12:03 队长死。
                # 撤退后 120 秒内不过去帮忙（被打的人自己往队长这边退，队长原地等），除非攻击者只剩 1 只
                # P965：22:40:45 队长在撤退令有效、牧师被围时冲进去救人（队长 22:41:19 死）。过去帮忙前先读 P600 同一套闸
                _g965 = _p965_help_gate(m, party, f, ok, _ents)
                if _g965:
                    log_every(m.a, f"p965help:{f.name}", 20, f"[P965] {f.name} 在战斗，但{_g965}，队长不过去帮忙，叫他往队长这边退")
                    if _p960_dash_ep(party):
                        time.sleep(1)
                    elif fp:
                        _retreat_from(m, party, (fp["x"], fp["y"]), f"P965 {f.name} {_g965}")
                    else:
                        time.sleep(2)
                    return
                _rl = getattr(party, "_retreat_last", None)
                # P599：04:31:42 刚撤退，Linyeshthree 被 2 只怪打，队长不回头，04:33–04:34 五人死。被围者血 <50% 且上面的战力评估
                # 已判「打得过」（走到这里说明没触发 helpweak 全队撤）时，P377 不适用，队长回头接（治疗随队长的 heal_party 照常加血）
                _p599 = False
                try:
                    _p599 = bool(_rl) and time.time() - _rl[0] < 120 and 2 <= len(ok) <= 3 \
                        and (f.st.get("hp_pct") or 100) < 50 \
                        and not (getattr(m.a, "_no_attack_until", 0) > time.time())
                    if _p599:
                        log_every(m.a, "p599", 20, f"[P599] {int(time.time() - _rl[0])} 秒前刚撤退，但 {f.name} 血 {f.st.get('hp_pct')}% "
                                                   f"被 {len(ok)} 只怪打、战力评估打得过，队长回头接")
                except Exception as ex:   # noqa: BLE001
                    log_every(m.a, "p599_err", 600, f"[P599] 判断出错：{repr(ex)[:80]}")
                if _rl and time.time() - _rl[0] < 120 and len(ok) >= 2 and not _p599:
                    log_every(m.a, "p377", 20, f"[P377] {int(time.time() - _rl[0])} 秒前刚撤退（{_rl[1]}），"
                                               f"{f.name} 被 {len(ok)} 只怪打，队长不回头帮忙，等他退过来")
                    time.sleep(2)
                    return
                log_every(m.a, f"help:{a.get('id')}", 20, f"{f.name} 在战斗，队长过去帮忙：{a.get('name')}")
                stand_up(m)
                m.fight(a["id"], timeout=45)
                m.loot_nearby(40)
            else:
                time.sleep(2)
            return
    # keep the group together
    # P76：牧师 21:16 死后，队长 21:18 发起「全队去探索点」（2300 码），灵魂被 grab_followers 锁住、被 gather 带走，
    # 32 分钟后才复活。有队员是尸体/灵魂时，队长原地等他跑尸复活（最多 8 分钟），不发起任何全队行程
    ghosts = [f for f in party.followers if (f.st.get("life") or {}).get("state") in ("dead", "ghost", "spirit")]
    if ghosts:
        rc = getattr(party, "_res_clear", None)
        if rc and time.time() - rc[1] < 90 and m.st.get("hp_pct", 100) >= 40:
            # P93 第 2 条：倒地的队友尸体旁有上限内的普通怪，牧师等着复活：队长先把它们清掉
            tgt = next((e for e in m.look(limit=60) if e["id"] == rc[0] and e.get("alive", True)), None)
            if tgt:
                log_every(m.a, f"resclear:{rc[0]}", 30, f"{rc[2]} 尸体旁有 {tgt['name']}，队长先清掉好让牧师复活")
                party._res_clear = None
                return hunt(m, party, tgt)
            party._res_clear = None
        # P120：灵魂计时按人算（f._ghost_since，_handle_death 释放灵魂时开始），只看最近死的那个人。
        # 16:25:05 牧师刚死，共用计时从 15:46 潜行者死亡算起，4 秒后就判「跑尸超过 8 分钟」，队长一个人出发被围死
        now = time.time()
        newest = min(now - (getattr(f, "_ghost_since", None) or now) for f in ghosts)
        party._ghost_since = now - newest
        if newest < 480:
            if _wait_spot_safe(m, party, '/'.join(f.name for f in ghosts)):          # P130 第 1 条
                return
            log_every(m.a, "ghostwait", 120, f"{'/'.join(f.name for f in ghosts)} 在跑尸，队长原地等他复活再行动")
            idle_window(party, 60, "等队友跑尸复活")
            idle_chores(m, party)
            time.sleep(2)
            return
        # P120 第 2、3 条：治疗是灵魂 / 尸体，或者活着的只剩队长一个：不算「继续行动」，原地回血等着，
        # 最多再等到最近死的人满 20 分钟（P115 之后跑尸一般 <7 分钟）
        alone = not any((f.st.get("life") or {}).get("state") == "alive" for f in party.followers)
        healer_dead = any(f.cls in T.HEALERS for f in ghosts)
        if (alone or healer_dead) and newest < 1200:
            if escape_stranded(m, party, 1800):     # P140 第 2 条：队长自己困在下不去的卡点，干等没用
                return
            log_every(m.a, "ghostwait_hold", 300,
                      f"{'/'.join(f.name for f in ghosts)} 跑尸 {round(newest / 60)} 分钟，"
                      f"{'治疗不在' if healer_dead else '只剩队长活着'}，队长不发起行程，原地回血等着")
            if not m.st.get("combat"):
                m.rest(95, 80)
            time.sleep(3)
            return
        log_every(m.a, "ghostwait_to", 600, f"{'/'.join(f.name for f in ghosts)} 跑尸超过 8 分钟，队长继续行动")
    else:
        party._ghost_since = None
    # P109 第 1 条：装备快坏、修理商就在附近：先修，排在汇合（P94 / P108）和开怪前面
    if repair_first(m, party):
        return
    # P94 第 1 条：队员在灵魂医者处复活、离队长 >300 码：队长带队往他那边走，在中点汇合，不原地等他一个人跑过来
    # P126 第 1 条：反过来也算——队长自己在灵魂医者处复活（17:37 圣骑在 Sentinel Hill），活着的队员在 900 码外，
    # 原来队长修完理就带着复活虚弱原地站着，牧师一个人追过来被 Harvest Watcher 打死。复活虚弱不影响走路，队长也去中点
    _ldr_res = time.time() - getattr(m, "_healer_res_t", 0) < 600
    meet = [f for f in party.followers if (_ldr_res or time.time() - getattr(f, "_healer_res_t", 0) < 600)
            and (f.st.get("life") or {}).get("state") == "alive" and f.st.get("pos")
            and f.map == m.map      # P963：不同地图的坐标不可比（22:14:52 离队长 10665 码汇合）
            and dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) >
            (MEET_DONE if getattr(party, "_meeting", None) == f.name else MEET_DIST)]
    if not meet:
        party._meeting = None
        party._meet_hold = None
        party.__dict__["_meetno_since"] = {}
    if meet and not any(T._real_combat(x) for x in party.members):
        # P321：11:27–11:35 队长在灵魂医者处连续复活 7 次，每次都带着残血出发汇合，11:29:52 血 19%→3% 死于 Fleshripper。
        # 队长自己复活后血量 <50% 先原地恢复（最多等 120 秒，从复活算），再出发
        if _ldr_res and (m.st.get("hp_pct") or 100) < 50 and time.time() - getattr(m, "_healer_res_t", 0) < 120:
            log_every(m.a, "meethp", 30, f"[P321] 队长复活后血量 {m.st.get('hp_pct')}%，先原地恢复再去汇合")
            time.sleep(3)
            return
        if escape_stranded(m, party, 1800):         # P140 第 2 条：队长困在卡点又在等人汇合：炉石脱困，别互等
            return
        f = meet[0]
        party._meeting = f.name
        fp = (f.st["pos"]["x"], f.st["pos"]["y"], f.st["pos"]["z"])
        d = dist(m.pos, fp)
        mid = ((m.pos[0] + fp[0]) / 2, (m.pos[1] + fp[1]) / 2, (m.pos[2] + fp[2]) / 2)
        if d >= 800:
            # P119 第 2 条：16:44 法师在 Thelsamar 复活、离队长 1816 码，两人都开了 Gryth Thurden 和
            # Thorgrum Borrelson，却按中点汇合步行穿矿道。能飞就让他飞过来，飞不了再走中点
            if getattr(f, "_meet_fly_res", None) != getattr(f, "_healer_res_t", 0):   # 每次复活只强制一次
                f._meet_fly_res = getattr(f, "_healer_res_t", 0)
                f._straggler_fly_at = 0
            if straggler_fly(m, party, f, fp, d, STRAGGLER_STILL_S):
                return
        # P964：队长自己在复活虚弱期（−75% 属性）时不带头走中点汇合：01:52 队长复活后「全队往中点汇合」（队员 7123 码外），
        # 一路「赶路时被攻击」三次，01:59:30 被 2 只 Murloc Coastrunner 打死。留在医者处等到虚弱结束（≤10 分钟自动解除），队员由 P958 飞行 / 自己归队；
        # 队员离得近（≤MEET_DIST）仍按原逻辑；出错只记日志不拦。
        try:
            _sl964 = res_sick_left(m)
            if _sl964 > 0 and d > MEET_DIST:
                log_every(m.a, "p964meet", 60, f"[P964] 队长复活虚弱还剩 {round(_sl964)} 秒，{f.name} 离队长 {round(d)} 码，"
                                               f"不带头走中点汇合，原地等虚弱结束")
                try:
                    _wait_spot_safe(m, party, f"P964 等虚弱结束（{f.name}）", sick=True)
                except Exception:   # noqa: BLE001
                    pass
                time.sleep(3)
                return
        except Exception as ex964m:   # noqa: BLE001
            log_every(m.a, "p964meeterr", 300, f"[P964] 队长虚弱期汇合判断出错：{repr(ex964m)[:80]}")
        log_every(m.a, f"meet:{f.name}", 300, f"{m.name if _ldr_res else f.name} 在灵魂医者处复活，"   # P446：60→300 秒，16:02–16:08 单次复活刷了 5 行
                                              f"{f.name} 离队长 {round(d)} 码，全队往中点汇合")
        # P363：17:09–17:15 五人团灭后炉石回 Sentinel Hill，「全队往中点汇合」把队长、战士、牧师带进 (-10205,517) 的 20 级狼 / 蜘蛛区，
        # 17:14–17:15 三人又死（该带 16:00 以来 9 人次）。汇合路线（队长→中点）上有死亡点簇、或有比队伍最高等级高 ≥HIGH_ZONE_ABOVE 级的怪
        # 刷新点时，不管有没有治疗、对方是否复活虚弱，队长都不往中点走，留在原地等倒地的人自己复活 / 炉石；最多等 900 秒
        try:
            _bad363 = _line_dense(m, party, m.pos, mid) or _line_high(m, party, m.pos, mid, above=HIGH_ZONE_ABOVE)
        except Exception:   # noqa: BLE001
            _bad363 = None
        if _bad363:
            _since363 = party.__dict__.setdefault("_meet363_since", {})
            _t363 = _since363.setdefault(f.name, time.time())
            # P411：09:20–09:37 队长 P363 原地等 877 秒，复活者（虚弱）等满 240 秒强追，09:26 / 09:28 两次死在路上。
            # 复活者离队长 >500 码时队长只等 300 秒（之后走下面的接人逻辑）；复活者在虚弱期多等到 330 秒，让队长先动身
            _cap363 = 300 if d > 500 else min(900, P558_MUTUAL_MAX)   # P558：900 → 统一上限 600
            if time.time() - _t363 < _cap363:
                _r558 = _p558_wait(m, party, f"P363 等 {f.name}")      # P558：等的时候打身边打得过的怪
                if _r558 == "hunt":
                    return
                if _r558 == "expired":
                    _since363[f.name] = time.time() - _cap363          # 不再等，走下面的接人逻辑
            if time.time() - _t363 < _cap363:
                # P641：22:20–22:29 队长在 (-8950,-2250) 圈边原地等 557 秒（上限已由 P693 缩到 300）；等的时候先查脚下，近处有怪就退开再等
                try:
                    if _wait_spot_safe(m, party, f"P363 等 {f.name}"):
                        log_every(m.a, f"p641safe:{f.name}", 60, f"[P641] P363 原地等 {f.name}，脚下 30 码内有怪，已退开再等")
                        return
                except Exception as e:   # noqa: BLE001
                    log_every(m.a, "p641err", 300, f"[P641] 等待点检查出错：{e}")
                log_every(m.a, f"meet363:{f.name}", 60, f"[P363] 去中点汇合的路线不安全（{[round(v) for v in _bad363[0][:2]]}，"
                          f"{_bad363[1]}），队长不带活人往中点走，原地等 {f.name} 自己复活 / 炉石（已等 {round(time.time() - _t363)} 秒，最多 {_cap363}）")
                time.sleep(3)
                return
        else:
            party.__dict__.setdefault("_meet363_since", {}).pop(f.name, None)
        # P154 第 2 条：01:33 / 01:37 战士 Linyeshtwo 在墓地复活、带着复活虚弱，被中点汇合拉着一个人走 526–736 码，
        # 满血 8–12 秒被怪秒了两次（有治疗，原来这段只对没有治疗的队生效）。复活虚弱 / 刚复活的人也走这段：
        # 路线经过密集点或死亡点就让他在墓地等，队长过去接
        if _no_healer(party) or res_sick_left(f) > 0 or getattr(f, "_post_res", False):
            # P126 第 3 条：18:13 法师按中点汇合一个人穿 Mountain Boar 片（80 码内 18 只），18:14 死。
            # 没治疗时查队员到中点的直线，经过密集点就让他原地等，队长自己走过去接
            # 第 40 轮：原来带 `not _ldr_res`，19:04 战士自己也在灵魂医者处复活后这条不再生效，
            # 法师 19:04–19:14 每次复活都去追队长，在 Wetlands (-3380,-2421) 连死 9 次。队长复活时也照样查
            hit = _line_dense(m, party, fp, mid)
            if hit:
                party._meet_hold = (f.name, time.time() + 300)
                # P132 第 3 条 / P126 第 3 条重开：19:00 战士去接人死在 Tunnel Rat 区、19:18 死在 Dun Algaz（19 级）。
                # 队长自己的路线也查密度和沿途怪的等级；对方在高级区也不去接，都让他原地等炉石
                bad = _line_dense(m, party, m.pos, fp) or _line_high(m, party, m.pos, fp) or \
                    next(((fp, f"{f.name} 在 {z}") for x, z in danger_members(party) if x is f), None)
                if bad:
                    # 用户 2026-11-21「小队正在经历团灭」：20:00 后 13 次死亡 8 次身边 40 码没有活着的队友，都是复活后
                    # 一个人在墓地等 240 秒、再单人穿怪群追队长又死。密集点阈值是按 2–3 人小队定的；
                    # 队长身边的人战力够（≥FETCH_POWER，约 3 个满血队员），整队直接过去接，不互等
                    try:
                        _plv = _power.party_level(party)
                        _near = [x for x in party.members if (x.st.get("life") or {}).get("state", "alive") == "alive"
                                 and x.st.get("pos") and dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) <= 40]
                        _pw = sum(_power.member_power(x, _plv) for x in _near) * \
                            (_power.HEAL_MULT if _power._healer_ok(_near) else 1.0)
                    except Exception:   # noqa: BLE001
                        _pw = 0
                    if _pw >= FETCH_POWER:
                        log_every(m.a, f"meetfetch:{f.name}", 60, f"[汇合] {f.name} 那边的路线有怪群（{bad[1]}），"
                                  f"但队长身边 {len(_near)} 人战力 {_pw:.1f}，整队过去接，不让他一个人走")
                        party._meet_hold = (f.name, time.time() + 300)
                        if _p711_fetch(m, party, f, fp, "整队过去接"):     # P711
                            return
                        hop_toward(m, fp)
                        return
                    # P140 第 3 条：队长和队员互等（22:08–22:14 共 7 次都不动）：互等满 240 秒就不再拦，队长走过去接
                    _since = party.__dict__.setdefault("_meetno_since", {})
                    _t0 = _since.setdefault(f.name, time.time())
                    # P309：05:43–05:47 灵魂医者复活的圣骑士等满 240 秒队长就过去接，走进 Riverpaw 营地又死。互等上限提到 600 秒，
                    # 期间落单者可以炉石 / 飞行归队
                    if time.time() - _t0 < 600:
                        log_every(m.a, f"meetno:{f.name}", 60, f"[汇合] {f.name} 原地等，队长过去接的路线也不安全"
                                  f"（{[round(v) for v in bad[0][:2]]}，{bad[1]}），都不动，等他炉石 / 复活虚弱结束"
                                  f"（互等 {round(time.time() - _t0)} 秒，满 600 秒队长照样过去接）")
                        time.sleep(3)
                        return
                    # P243：互等满 240 秒队长也过去接之前，先按怪等级拦：接人路线上有比队伍最高等级高 4 级以上的怪时，
                    # 队长不去（20:00 前后三次互等 1910–2269 秒后队长去接，路线上 3–5 只 23 级 Skeletal Horror，队长随后死亡），
                    # 继续等落单者炉石 / 复活虚弱结束，最多再等到 900 秒
                    try:
                        _hi = _line_high(m, party, m.pos, fp, above=HIGH_ZONE_ABOVE)
                    except Exception:   # noqa: BLE001
                        _hi = None
                    if _hi and time.time() - _t0 < P558_MUTUAL_MAX:     # P558：900 → 统一上限 600
                        log_every(m.a, f"meetnohi:{f.name}", 60, f"[汇合] 与 {f.name} 互等 {round(time.time() - _t0)} 秒，"
                                  f"接人路线 {[round(v) for v in _hi[0][:2]]} 附近{_hi[1]}，队长不去，继续等他炉石（最多 {P558_MUTUAL_MAX} 秒）")
                        if _p558_wait(m, party, f"汇合 {f.name}") == "hunt":     # P558：等的时候打身边的怪
                            return
                        time.sleep(3)
                        return
                    log_every(m.a, f"meetgo:{f.name}", 60, f"[汇合] 与 {f.name} 互等 {round(time.time() - _t0)} 秒，"
                              f"路线虽不安全（{bad[1]}）队长也过去接，不再互等")
                    if _p711_fetch(m, party, f, fp, "互等满过去接"):     # P711
                        return
                else:
                    party.__dict__.setdefault("_meetno_since", {}).pop(f.name, None)
                    log_every(m.a, f"meethold:{f.name}", 60, f"[汇合] {f.name} 到中点要经过密集点"
                              f"（{[round(v) for v in hit[0][:2]]}，{hit[1]}），让他原地等，队长过去接")
                    hop_toward(m, fp)
                    return
                hop_toward(m, fp)
                return
        party._meet_hold = None
        hop_toward(m, mid if dist(m.pos, mid) > 40 else fp)
        return
    # P84 第 2 条：有人在灵魂医者处复活、带着复活虚弱（全属性 −75%）：队长原地等光环结束，不开怪、不发起行程
    sick = [(x, res_sick_left(x)) for x in party.members]
    sick = [(x, s) for x, s in sick if s > 0]
    # 用户 2026-11-27「死亡虚弱可以跟着队伍，但是不进入战斗区域（怪的警戒区域）在外围看着；团队的战士和圣骑士都虚弱了，
    # 就先回城做点其他的事情」：
    #   - 战士和圣骑士（坦克）都虚弱 → 回城办事（商人放宽到 SICK_TOWN_D_TANKS 码）
    #   - 只有别人虚弱、队长没虚弱 → 照常带队做事，虚弱的人由 _sick_standoff 在警戒圈外跟着看
    #   - 队长自己虚弱（还有一个坦克没虚弱）→ 照旧原地等 / 练专业（队长是选怪开怪的人，不能站外围）
    _tanks = [x for x in party.members if x.cls in ("warrior", "paladin") and _alive(x)]
    _sick_set = {x.name for x, _ in sick}
    _tanks_down = bool(_tanks) and all(t.name in _sick_set for t in _tanks)
    if sick and not _tanks_down and m.name not in _sick_set:
        log_every(m.a, "ressick_go", 60, f"[虚弱期] {'、'.join(sorted(_sick_set))} 复活虚弱，在警戒圈外跟着看，其他人照常做事")
        sick = []
    if sick:
        x, s = max(sick, key=lambda t: t[1])
        log_every(m.a, "ressick", 60, f"{x.name} 复活虚弱还剩 {round(s)} 秒，先不开怪"
                                      + ("（战士和圣骑士都虚弱，回城办事）" if _tanks_down else ""))
        if _sick_town_trip(m, party, s, far=_tanks_down):
            return group_cleanup(m, party)      # 虚弱期也照常走「清包」那一套（这一段在 cleanup 分支前面，直接调）
        _sick_craft(m, party)                  # 用户 2026-11-20：虚弱期用材料练生活技能
        time.sleep(3)
        return
    far = [f for f in party.followers if f.st.get("pos") and f.st.get("life", {}).get("state") == "alive"
           and dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 40
           and not (res_sick_left(f) > 0 and dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) < 120)]   # 虚弱的人在外围看，不算掉队
    if far and time.time() - getattr(party, "_far_refresh_t", 0) > 8:
        # 用户 2026-11-21「人物都在发呆」：12:06–12:10 队长按队员缓存的旧位置判「掉队 >40 码」原地等了约 4 分钟，
        # 实际 5 人站在一起。判掉队前先重读一次这几个人的实时位置（最多每 8 秒一次）
        party._far_refresh_t = time.time()
        try:
            m.status()                                  # 队长自己的位置也重读
        except Exception:   # noqa: BLE001
            pass
        for f in far:
            try:
                s = f.a.call("status")
                if isinstance(s, dict) and s.get("pos"):
                    f.st.update({"pos": s["pos"], "life": s.get("life") or f.st.get("life")})
            except Exception:   # noqa: BLE001
                pass
        far = [f for f in far if f.st.get("pos") and f.st.get("life", {}).get("state") == "alive"
               and dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 40]
    if far:
        # 用户 2026-11-21：掉队的人在 FAR_GO_R 码内（还在跟过来），附近这群怪在场的人打得过，就不原地等，直接开打
        try:
            _gw = None
            if all(dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) <= FAR_GO_R for f in far) and not _p795_in_danger(m, far):   # P795：掉队者正被打 / 血低时不判「不等」
                _gw = _power_go_without(m, party)
            if _gw:
                log_every(m.a, "farwait_go", 30, "[战力] 有队员掉队（"
                          + "、".join(f"{f.name} {round(dist(m.pos, (f.st['pos']['x'], f.st['pos']['y'])))} 码" for f in far)
                          + f"），在场的人打得过，不等：{_gw}")
                party.far_since = None
                far = []
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "farwait_go_err", 600, f"[战力] 出错：{repr(ex)[:80]}")
    if far and all(dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) <= FAR_NOWAIT_R for f in far) and not _p795_in_danger(m, far):   # P795：同上，掉队者有危险时不走 g40 的「不等」
        # g40（用户 2026-11-25「把 g40 写进代码：掉队 100 码内不干等」）：21:10–22:03 队长 15 次原地等 43–94 码外的队员。
        # 掉队的人都在 FAR_NOWAIT_R 码内（在跟过来）就不原地等，照常找附近的怪打；长途出发前的聚齐另有规则
        log_every(m.a, "farwait_g40", 60, "[g40] 队员掉队但都在 100 码内（"
                  + "、".join(f"{f.name} {round(dist(m.pos, (f.st['pos']['x'], f.st['pos']['y'])))} 码" for f in far)
                  + "），不原地等，接着打附近的怪")
        party.far_since = None
        far = []
    try:     # P789：同一卡点卡住（P788 分支标记）的队员不等，队长带其余人继续走
        _s789w = _p789_stuck_names(party)
        if far and _s789w & {f.name for f in far}:
            log_every(m.a, "p789wait", 300, f"[P789] 不等卡住的 {'/'.join(sorted(_s789w & {f.name for f in far}))}（同一卡点 ≥2 次），带其余人继续")
            far = [f for f in far if f.name not in _s789w]
    except Exception as ex789:   # noqa: BLE001
        log_every(m.a, "p789werr", 300, f"[P789] 等人过滤出错：{repr(ex789)[:80]}")
    if far:
        # P686：队员在地铁地图 369 里（或队长在 369）坐标不同图，距离是假值（8643 码），日志写 map 不同、等待估计不用它
        log_every(m.a, "farwait", 60, "[等人] 队员掉队，原地等："
                  + "、".join((f"{f.name} 原因=map 不同（map={f.map}）" if _p686_xmap(m, f)
                              else f"{f.name} {round(dist(m.pos, (f.st['pos']['x'], f.st['pos']['y'])))} 码") for f in far))
        # 用户 2026-11-24：估计要等 ≥10 秒（最远的人 / 跑步速度）就开闲时窗口，在场的人原地做杂事
        _est = max([dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) for f in far if not _p686_xmap(m, f)] or [300]) / RUN_SPEED
        try:      # P989：队长原地等掉队的人之前查脚下刷怪点 / 怪群（只在主世界）；不改等多久
            if m.map in (0, 1) and _wait_spot_safe(m, party, "掉队队员", sick=res_sick_left(m) > 0):
                return
        except Exception as ex989:   # noqa: BLE001
            log_every(m.a, "p989errfar", 300, f"[P989] 队长等人等待点检查出错：{repr(ex989)[:80]}")
        # P558：队长原地等也走统一互等计时：身边打得过的怪都打；等满 600 秒不再等（下面 far_since 往前拨，走 B5 的炉石 / 继续行动）
        _r558 = _p558_wait(m, party, "队员掉队")
        if _r558 == "hunt":
            return
        if _r558 is None and _p693_depart_expired(m, party, "[等人] 队员掉队"):
            _r558 = "expired"        # P693：和 P468 / P642 共用累计，满 330 秒不再等
        if _r558 == "expired" and time.time() - (getattr(party, "far_since", None) or time.time()) < 901:
            party.far_since = time.time() - 901
        if _r558 == "expired":      # P767：等满上限后落单者仍 >1500 码且飞不了：队长回头往中点接，不再带着「照常行动」走远
            try:
                if _p767_fetch_far(m, party, far):
                    return
            except Exception as ex767:   # noqa: BLE001
                log_every(m.a, "p767fetcherr", 300, f"[P767] 队长回头接人出错：{repr(ex767)[:100]}")
        try:     # P959：>300 码且卡住的落单者，队长原地等满 60 秒后走过去（不等 P558 / P693 的 330–600 秒）
            if _p959_fetch_stuck(m, party, far):
                return
        except Exception as ex959:   # noqa: BLE001
            log_every(m.a, "p959err", 300, f"[P959] 队长接卡住队员出错：{repr(ex959)[:100]}")
        idle_window(party, _est, "等掉队的队员")
        idle_chores(m, party)
        # 队员掉队：最多等 25 秒，之后队长继续行动，不能永远原地等
        party.far_since = getattr(party, "far_since", None) or time.time()
        very_far = True                           # anyone > 40 yd: wait up to 3 min for them
        if time.time() - party.far_since < (180 if very_far else 25):   # 队员落后太多：队长停下来等
            time.sleep(2)
            return
        if not T.healer_ok(party):
            # P108：没治疗的队（B）等满 3 分钟后原来队长一个人继续走、继续开怪。14:41 法师卡在铁炉堡，
            # 战士单独在 1430 码外的 Loch Modan 被两只穴居人打死。没治疗时队长掉头往掉队的人那边走，在中点汇合
            f = max(far, key=lambda x: dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])))
            fp = (f.st["pos"]["x"], f.st["pos"]["y"], f.st["pos"].get("z", m.pos[2]))
            mid = ((m.pos[0] + fp[0]) / 2, (m.pos[1] + fp[1]) / 2, (m.pos[2] + fp[2]) / 2)
            if straggler_hearth(m, party, f, fp):    # P109 第 3 条：卡在已知卡点的远队员自己炉石，不去接
                return
            if dist(m.pos, fp) > STRAGGLER_HEARTH_D and party.home and dist(m.pos, party.home) < 200 and _r558 != "expired":   # P558：等满 600 秒不再在据点干等
                # P109 第 3 条：15:01 法师炉石被打断后，战士又独自往 1650 码外走，15:04 被 Tunnel Rat 围攻打死。
                # 队长在据点（炉石点 200 码内）、掉队的人 >1000 码：队长在镇里等他追过来 / 炉石回来，不出镇去接
                log_every(m.a, f"regroup_home:{f.name}", 120, f"没有治疗，{f.name} 掉队 {round(dist(m.pos, fp))} 码，"
                          f"队长在据点等他回来，不单独出镇")
                # P113 第 4 条：等满 10 分钟写一次原因，方便下属按 party_B g16 上报
                hw = getattr(party, "home_wait_since", None)
                if not hw or hw < (party.far_since or 0):   # 上一次掉队留下的旧值：重新计时
                    party.home_wait_since = hw = time.time()
                waited = time.time() - hw
                if waited >= 600:
                    sa = getattr(f, "_solo_hearth_at", 0)
                    cd = HEARTH_CD if getattr(f, "_solo_hearth_ok", False) else STRAGGLER_RETRY_S
                    left = max(0, sa + cd - time.time())
                    log_every(m.a, f"home_wait:{f.name}", 600,
                              f"[据点等人] 已等 {round(waited / 60)} 分钟：等 {f.name}，他最后在 "
                              f"{[round(v) for v in fp[:2]]}（离队长 {round(dist(m.pos, fp))} 码，原地 "
                              f"{round((time.time() - getattr(f, '_still_since', time.time())) / 60)} 分钟），"
                              f"掉队炉石{'现在可用' if left <= 0 else f' {round(left / 60)} 分钟后可用'}")
                time.sleep(3)
                return
            party.home_wait_since = None
            log_every(m.a, f"regroup:{f.name}", 120, f"没有治疗，{f.name} 掉队 {round(dist(m.pos, fp))} 码，"
                      f"队长原地等他追上，不单独开怪、不往他那边走")
            # 14:47–15:05 试过队长往掉队的人那边走：两人互相追（法师同时在追队长 / 炉石），战士一路被打死 4 次。
            # 掉队的人会自己规划路线追上来，追不上有掉队炉石；队长只原地等
            # 用户 2026-11-20「现在小队合并了吗」：21:53 B 转场途中法师掉队 15 分钟，这里让队长「炉石回据点」，
            # 据点还是 Thelsamar，于是从暴风城飞 / 坐地铁回铁炉堡一侧。转场中（_mig_flags）不回据点
            if time.time() - party.far_since > 900 and party.home and dist(m.pos, party.home) > 300 \
                    and not getattr(party, "_mig_flags", None) \
                    and maybe_hearth(m, party, tuple(party.home)):
                party.far_since = None                   # 等满 15 分钟还没汇合：队长也炉石回据点
                return
            if _r558 != "expired":                       # P558：等满 600 秒（B5）：炉石不行就不再原地等，队长照常行动
                time.sleep(3)
                return
        if time.time() - party.far_since < (182 if very_far else 27):
            log(m.a, "队员掉队太久，队长继续行动（队员会规划路线追上来）")
    else:
        party.far_since = None
    if not party.cleanup and time.time() - getattr(party, "last_bag_check", 0) > 60:
        party.last_bag_check = time.time()
        try:
            party.save()                         # P26：每分钟把冷却/退避写盘，进程重启后还在
        except Exception as ex:   # noqa: BLE001
            log(m.a, "party save error:", repr(ex)[:80])
        # 用户 2026-11-23「背包满了，优先丢弃低价值垃圾，不用专门跑回城」：只剩 ≤1 格时就地丢最不值钱的垃圾，
        # 不再因为背包满专程回城（路过商人 / 交任务后的清包照常卖；装备要修仍会回城）
        tight = [x.name for x in party.members if x.bag_items().get("slots_free", 16) <= 1]
        for x in party.members:
            if x.name in tight and not (x.st.get("combat") or x.st.get("attacker_details")):
                try:
                    field_drop_junk(x)
                except Exception as ex:   # noqa: BLE001
                    log(x.a, "field drop error:", repr(ex)[:80])
        for x in party.members:                  # P386 第二步：没垃圾可丢仍是满的，丢最便宜的半堆食物
            if x.name in tight and x.bag_items().get("slots_free", 16) <= 0 \
                    and not (x.st.get("combat") or x.st.get("attacker_details")):
                try:
                    _field_drop_food(x)
                except Exception as ex:   # noqa: BLE001
                    log(x.a, "[P386] 丢食物出错", repr(ex)[:80])
        still = [x.name for x in party.members if x.name in tight and x.bag_items().get("slots_free", 16) <= 0]
        if still and not any(x.st.get("combat") for x in party.members):
            # 用户 2026-11-25「法师还可以把材料寄给 Linainverse 暂存」：近处有邮箱就先寄，不用等满 30 分钟、也不用飞暴风城
            try:
                if mail_stash(m, party):
                    return
            except Exception as ex:   # noqa: BLE001
                log_every(m.a, "stash_err", 600, f"[暂存] 寄出出错：{repr(ex)[:100]}")
        if still and _bag_stuck(party) and not any(x.st.get("combat") for x in party.members):
            # 用户 2026-11-25「为什么法师背包满了没有回主城清理」：满了 30 分钟以上、有能存银行的东西，去银行存仓
            try:
                if group_bank(m, party):
                    return
            except Exception as ex:   # noqa: BLE001
                log_every(m.a, "bagstuck_err", 600, f"[背包满] 去银行出错：{repr(ex)[:100]}")
        if still:
            log_every(m.a, "bagfull_field", 600, f"背包满了（{'/'.join(still)}），没有可丢的低价值垃圾，"
                      "不专程回城，等路过商人或交任务时再清")
            for x in party.members:                  # P386：背包 56/56 时列出占格的物品，判断是任务物品 / 材料 / 配方 / 装备
                if x.name in still:
                    try:
                        _log_bag_occupancy(x)
                    except Exception as ex:   # noqa: BLE001
                        log(x.a, "[P386] 占格日志出错", repr(ex)[:80])
        read_control(party)                      # 人工指令：bot/control.json（如 {"repair_now": ["Linyeshthree"]}）
    if ensure_leader(m, party):                  # 游戏队长要和机器人的队长一致
        return
    if escape_stranded(m, party):                # 困在下不去的地方：炉石脱困
        return
    if not party.cleanup and any(getattr(x, "_share_gear", False) for x in party.members) \
            and not any(x.st.get("combat") for x in party.members):
        for x in party.members:
            x._share_gear = False
        log(m.a, "队员拾取到别人能用的装备，队长马上分配")
        party.cleanup = True
    if party.cleanup:
        party.last_cleanup_try = time.time()
        return group_cleanup(m, party)
    # 有新技能先学（在快速打怪通道之前）
    try:
        if group_train(m, party):
            return
    except TimeoutError as ex:   # P437：15:09:45 / 15:10:56 读调用超时抛穿 leader_tick（浪费约 70 秒）；按「未知，这轮跳过训练」处理
        log_every(m.a, "group_train_to", 120, f"[P437] 训练检查读超时，这一轮跳过训练：{repr(ex)[:80]}")
    try:                                            # 用户指令（orders.json）：quest 步骤跳过各种顺路分支，turn_in 步骤先去交
        _ord = cur_order(m, party)
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "ordererr", 600, f"[指令] 读取出错：{repr(ex)[:100]}")
        _ord = None
    _ordq = bool(_ord and _ord.get("do") in ("quest", "dungeon", "escort", "boat"))
    # 经验 OKR（用户 2026-11-24「团队经验获取效率优先」，bot/xpokr.py 每 5 分钟按实测效率选打法）：
    # 活动是「刷怪」时不追任务目标、不按攻略路线走，直接到下面第 4 步刷同级怪；顺路的已完成任务（near_turnin）照样交。
    # 有用户指令（orders.json）时 xpokr 不会选刷怪，这里也只在没有指令时生效
    try:
        import importlib
        import xpokr as _okr
        if _os.path.getmtime(_okr.__file__) != getattr(_okr, "_mt", None):
            _okr = importlib.reload(_okr)
            _okr._mt = _os.path.getmtime(_okr.__file__)
        _okr_grind = not _ord and _okr.activity(party) == "grind"
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "okr_err", 600, f"[经验 OKR] 读取出错：{repr(ex)[:100]}")
        _okr_grind = False
    if _okr_grind:
        log_every(m.a, "okr_grind", 600, "[经验 OKR] 当前打法是刷怪（bot/okr.json）：不追任务目标，只交顺路的已完成任务")
        _ordq = True                               # 下面「not _ordq」的任务分支（补接、计划、路线、远处交任务）都跳过
    if _ordq and party.route_area is not None:
        # P499：_ordq 时 follow_route 不执行，route_area 不会被清，指令步骤切 focus 后兜底分支「在目标区域内搜索」
        # 仍用旧路线任务（3741 Hilary's Necklace 湖底）的目标区，02:24–02:44 搜索 10 次全在湖框内，02:34 溺水 1 死
        party.route_area = None
        log_every(m.a, "p499clr", 600, "[P499] 指令 / 刷怪打法下不沿用旧的路线目标区，已清除")
    if _ord and _ord.get("do") == "turn_in" and group_turn_in(m, party):
        return
    if _ord and _ord.get("do") in ("learn", "accept", "dungeon", "escort", "boat"):
        try:
            if order_step(m, party, _ord):
                return
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "ordstep", 300, f"[指令] {_ord.get('do')} 出错：{repr(ex)[:100]}")
    # 交付人就在附近的已完成任务先交（伴随任务交掉后主任务的交付物体才会出现）
    try:
        nq = near_turnin(m, party)
    except Exception:   # noqa: BLE001
        nq = None
    if nq and group_turn_in(m, party):
        return
    try:                                            # 用户 2026-11-25：队友拾取到多的任务物品，分给还没完成的队友
        if group_share_quest_items(m, party):
            return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "share_err", 600, f"[分任务物品] 出错：{repr(ex)[:100]}")
    # 接任务就看攻略：日志里每个新任务生成一次计划（已有计划的不重复，查日志有 6 秒缓存）
    try:
        import questplan as QP
        for x in party.members:
            QP.ensure(x, Q.quest_log(x), log)
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "qplan_err", 600, f"[攻略] 生成计划失败：{repr(ex)[:100]}")
    # P29：有钱、背包槽空着就专程去买包
    if group_bag_trip(m, party):
        return
    # 背包里的配方：能学就学，不能就交给能学的队友（拿到也立即学）
    if group_recipes(m, party):
        return
    # 只能从商人买的任务物品（如 Rhapsody Malt）：去最近的卖家买
    if group_buy_quest_items(m, party):
        return
    # P29：可用钱 ≥1 金（用户发了钱）时，急救/武器技能/工具不再等"手上没任务"，每小时放开一次，
    # 并清掉"钱不够"的退避，重新判断要不要学（学会武器技能时 professions 会清掉对应的缺熟练度记忆）
    if time.time() - getattr(party, "_rich_t", 0) > 3600 and \
            any(x.bag_items().get("money", 0) - class_reserve(x) >= BAG_TRIP_MONEY for x in party.members):
        party._rich_t = time.time()
        party._prof_ok = time.time() + 1200
        party._prof_t = 0
        party.__dict__.get("_prof_tried", {}).clear()
        log(m.a, "钱够了：接下来 20 分钟去学急救/武器技能、买专业工具")
    # 生活职业 / 工具：只在顺路时做；手上有该做的任务时，任务优先
    # 用户 2026-11-22：急救有能学的（Heavy Linen / Journeyman）就去学，不等手上没任务（_fa_train 由 professions.todo 算）
    if not _ord and (not _has_doable_quest(party) or getattr(party, "_prof_ok", 0) > time.time() \
            or getattr(party, "_fa_train", True) or getattr(party, "_new_prof", True) \
            or getattr(party, "_prof_due_any", True)):
        # P382：23:20 锁定行程去 Alexston's Chest（2358 码）4 分钟后被「去 Lawrence Schneider 学 Tailoring（1706 码）」打断。
        # 锁定行程期间、专心做任务（经验停滞）期间不专程去学专业（用户 2026-11-23：杂事降级）；急救有新配方仍放行
        _skip_learn = trip_locked(party) or (_focus_mode(party) and not getattr(party, "_fa_train", None))
        if not _skip_learn and fly_budget_used(party) >= FLY_BUDGET_N:
            _skip_learn = True                     # P382 第三部分：60 分钟已飞 ≥2 次，学专业 / 买工具留到下个小时
            log_every(m.a, "p382_learn_fly", 600, f"[P382] 60 分钟内已飞 {fly_budget_used(party)} 次，暂缓专程学专业")
        if _skip_learn:
            log_every(m.a, "p382_learn", 600, "[P382] 锁定行程 / 专心做任务 / 飞行预算用完，暂缓专程学专业")
        if not _skip_learn and P.group_learn(m, party, party.at_npc):
            return
        if P.group_buy_tools(m, party, party.at_npc):
            return
        if P.group_weapon_master(m, party, party.at_npc):   # 武器大师：学会就能用上的武器
            return
    ents = m.look(limit=120)                        # P86 第 3 条：Thelsamar 友方 NPC 多，80 个会把怪截掉
    m.loot_nearby(30, ents)
    raw_ents = ents                                 # P86：刷新点「有没有怪」用过滤前的列表
    ents = _safe_pull_ents(m, party, ents)          # P80 重开第 1、2 条
    # fast path: keep killing visible quest mobs; re-plan at most every 15 s
    if party.cur_needs and time.time() - party.last_plan < 15:
        mobs = [e for e in ents if attackable(e) and e["id"] not in party.claimed and any(
            matches(e, k, n) for (k, n) in party.cur_needs if k != "object")]
        if mobs:
            return hunt(m, party, T.pick_target(mobs, ents, m.pos))
    party.last_plan = time.time()
    try:                                            # 小队 B 12 级转场去西部荒野（migrate.py，不在热更新列表：改了就重载）
        import importlib
        import migrate as _mig
        if _os.path.getmtime(_mig.__file__) != getattr(_mig, "_mt", None):
            _mig = importlib.reload(_mig)
            _mig._mt = _os.path.getmtime(_mig.__file__)
        if not _ord and _mig.tick(m, party):
            return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "mig_err", 300, f"[转场] 出错：{repr(ex)[:120]}")
    if not _ord and not getattr(party, "_mig_flags", None):      # 新到等级合适的区域：先全队解开地图迷雾（explore.py）
        try:
            import importlib
            import explore as _exp
            if _os.path.getmtime(_exp.__file__) != getattr(_exp, "_mt", None):
                _exp = importlib.reload(_exp)
                _exp._mt = _os.path.getmtime(_exp.__file__)
            if _exp.tick(m, party):
                return
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "exp_err", 300, f"[探索] 出错：{repr(ex)[:120]}")
    if discover_flight_points(m, party, ents):      # P60 第 1 条：开飞行点排在绑炉石前面
        return
    if bind_inn(m, party, ents):
        return
    if group_accept(m, party, ents):
        return
    if not _ordq and group_fill_missing(m, party, recent_only=True):   # 刚接的任务有人没接到：先补，再按攻略走
        return
    if not _ordq and group_quest_plans(m, party):
        return
    if not _ordq and group_explore(m, party):       # 只差探索点的任务：先去探索点
        return
    if not _ordq and group_turn_in(m, party):
        return
    if not _ordq and group_fill_missing(m, party):
        return
    if not _ordq and group_catch_up(m, party):      # 高等级支援低等级：帮他接本区 10–13 级任务
        return
    if not _ordq and group_pickup_fit(m, party):    # 用户 2026-11-23：附近有合适等级的任务先去接
        return
    lvl = m.level
    if not _ordq and follow_route(m, party):
        return
    qid = party.focus if party.route_area and not _ordq else pick_focus(m, party)
    if _okr_grind:
        qid = None                                 # 经验 OKR 刷怪：不追任务目标，needs 为空 → 第 4 步刷同级怪
    if party.route_area and not _ordq:
        try:
            _stall_watch(m, party, qid)                  # 走攻略路线时也计「一直没进度」（用户 2026-11-21）
            if qid in Q.SKIP_QUESTS:
                qid = None
        except Exception:   # noqa: BLE001
            pass
    # P65 再开：被反复截走的收集来源锁定 10 分钟，这段时间只做它（不换任务、不打别的来源、不绕路打怪）
    lock = _src_lock(party)
    if lock and party.needs_for(lock[0]) and lock[1] in party.needs_for(lock[0]):
        if qid and qid != lock[0]:
            # P106 第 3 条：13:33–13:42 focus 已是 38 Westfall Stew，锁定却一直把 needs 循环按在任务 22 上，
            # Murloc Eye 轮不到（P65 的直接原因）。锁定只在锁定的任务就是 focus 时生效；不是就先跑 focus 任务
            # （锁定保留，focus 换回来时继续）
            log_every(m.a, f"srclock_yield:{lock[0]}:{qid}", 300,
                      f"[锁定来源] focus 是任务 {qid}，锁定的 {lock[1][1]}（任务 {lock[0]}）先让位")
            lock = None
        else:
            qid = lock[0]
            party.focus = qid
    elif lock:
        party._src_lock_v = None                 # 需求已经满足（或任务没了）：解锁
        lock = None
    needs = party.needs_for(qid) if qid else {}
    try:                                         # 用户 2026-11-22：急救冲 75 缺亚麻布时，先刷附近掉布的怪
        # 用户 2026-11-22「任务优先做大家都有的任务」：目标任务 ≥2 人共享、还有需求时不刷布（23 日 03:37–04:45
        # 人民军（5 人共享）当目标，实际一直在刷布，45 分钟没进度被自动跳过）
        _shared = bool(qid and needs and sum(1 for x in party.members
                                             if any(q.get("id") == qid for q in Q.quest_log(x))) >= 2)
        _cn = None if (_ordq or _shared) else _cloth_needs(m, party)
        if _cn:
            needs, lock = _cn, None
            party._cloth_t = time.time()             # _stall_watch：刷布期间不算目标任务「没进度」
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "clotherr", 600, f"[急救] 刷布判断出错：{repr(ex)[:100]}")
    if lock:
        needs = {lock[1]: needs[lock[1]]}
    party.cur_needs = needs
    _src_diag_tick(m, party, qid, needs)                      # P65 第 3 次重开：诊断
    # 1) quest objects in view
    for (kind, name) in needs:
        if kind in ("object", "collect"):
            objs = [e for e in ents if e.get("kind") == "object" and matches(e, kind, name)]
            if objs:
                o = min(objs, key=lambda e: e["distance"])
                if o["pos"][2] < m.pos[2] - 3 or (m.st or {}).get("swimming"):
                    # 用户 2026-11-23：水下的物体逐个潜水开（满氧下潜、开完立即上浮回岸），不用 at_npc 全队走到湖底
                    # P433：14:14 全队 5 人同时下水，氧气掉到 7–17%、1 人淹死。改成一次只让 1 个人下潜（满血、不在战斗、
                    # 呼吸正常），其余人上岸原地等，不跟随下水；本轮没开到就冷却 3 分钟，连续 2 轮没开到暂缓该任务 1 小时
                    _cool = party.__dict__.get("_dive_cool", 0)
                    if _cool > time.time():
                        log_every(m.a, "divecool", 60, f"[P433] 潜水冷却中（还剩 {round(_cool - time.time())} 秒），先做别的")
                        party.skip_focus[qid] = time.time() + 180
                        party.focus = None
                        return
                    got = 0
                    party._dive_hold = time.time() + 120
                    for mem in party.members:
                        try:
                            if mem is not m:
                                mem.a.call("stop_follow")
                                mem._following = False
                        except Exception:   # noqa: BLE001
                            pass
                    for mem in sorted(party.members, key=lambda x: dist(x.pos, o["pos"])):
                        if dist(mem.pos, o["pos"]) > 80 or not _alive(mem):
                            continue
                        if (mem.st or {}).get("hp_pct", 100) < 90 or (mem.st or {}).get("combat"):
                            continue
                        e2 = next((x for x in mem.look(limit=60) if x.get("id") == o["id"]), None) or o
                        if T.dive_open(mem, e2):
                            got += 1
                            break
                    party._dive_hold = 0
                    if got:
                        party._dive_fail = 0
                    else:
                        party._dive_fail = party.__dict__.get("_dive_fail", 0) + 1
                        party._dive_cool = time.time() + 180
                        if party._dive_fail >= 2:
                            party.skip_focus[qid] = time.time() + 3600
                            party.focus = None
                            party._dive_fail = 0
                            log(m.a, f"[P433] 连续 2 轮潜水没开到 [{o['name']}]，暂缓任务 {qid} 1 小时")
                    log(m.a, f"[潜水] 潜水开 {o['name']}：{got} 人开到")
                    return
                try:      # P902（用户 2026-11-30 17:1x「怪物堆里拾取道具的原则永远是先清怪，再拿东西」）：
                    # 物件 P902_CLEAR_R 码内还有活着的敌对怪，就先全队打离物件最近的那只（一次 1 只），清完再走过去开
                    # 只清敌对怪（中立怪不主动打人）；精英只在用户指令 zone_ok 圈（P901）里清（Mo'grosh 营全是精英，attackable 不含精英）
                    _ok901 = _p901_order_camp(o["pos"])
                    _near902 = [e for e in ents if e.get("pos") and e.get("reaction") == "hostile"
                                and dist(e["pos"], o["pos"]) <= P902_CLEAR_R
                                and (attackable(e) or (_ok901 and e.get("kind") == "creature" and e.get("alive", True)
                                                       and "attack" in e.get("can", []) and not T.is_bad(e.get("id"))
                                                       and (e.get("level") or 0) <= _PARTY_MIN_LVL["v"] + MAX_MOB_ABOVE))]
                    if _near902:
                        _t902 = min(_near902, key=lambda e: dist(e["pos"], o["pos"]))
                        log_every(m.a, f"p902:{o['name']}", 30,
                                  f"[P902] {o['name']} {P902_CLEAR_R} 码内还有 {len(_near902)} 只怪，先清怪：打 {_t902.get('name')}")
                        return hunt(m, party, _t902)
                except Exception as ex902:   # noqa: BLE001
                    log_every(m.a, "p902err", 300, f"[P902] 先清怪判断出错：{repr(ex902)[:80]}")
                party.at_npc(o["name"], o["pos"], lambda mem, ent: _use_quest_object(mem, ent))
                log(m.a, f"全队使用 {o['name']}")
                return
    # 2) focus-quest mobs in view
    mobs = [e for e in ents if attackable(e) and any(matches(e, k, n) for (k, n) in needs if k != "object")]
    if mobs:
        return hunt(m, party, T.pick_target(mobs, ents, m.pos))
    # 3) go where they were seen / guide area
    nskip = party.__dict__.setdefault("_need_skip", {})      # P44：(任务, 怪) → 这种怪的刷新点落空，先打同任务的另一种
    live_needs = [k for k in needs if nskip.get((qid, k[1]), 0) < time.time()]
    # P190(B)：12:58 去打 Westfall Stew 的 Vultros（26 级，队伍 13–16 级）团灭 4 人。同任务还有 Fleshripper 系列能掉肉。
    # 来源怪最低等级 ≥ 队伍最低等级 +STRONG_FLEE_GAP 的 kill 需求不进候选（别的来源都没了就算任务暂时做不了，不送死）
    try:
        _mnl = _min_lvl(party)
        _hi = [k for k in live_needs if k[0] == "kill" and _mnl and (_mob_min(k[1]) or 0) >= _mnl + STRONG_FLEE_GAP]
        if _hi:
            live_needs = [k for k in live_needs if k not in _hi]
            log_every(m.a, "p190_src", 300,
                      f"[P190] 来源怪 {', '.join(k[1] for k in _hi)} 比队伍最低 {_mnl} 级高 ≥{STRONG_FLEE_GAP} 级，不去刷")
    except Exception:   # noqa: BLE001
        pass
    # P65 重开：needs 按物品排（Stringy Vulture Meat 的 4 种来源全排在 Murloc Eye 前面），
    # 落空后轮换一直轮不到别的物品。改成按来源怪最低等级排，各物品的低级来源交替去刷
    live_needs.sort(key=lambda k: _mob_min(k[1]) if k[0] == "kill" else 0)
    if qid and not lock and _starved_src(m, party, qid, live_needs):   # P65 重开第 2 次
        return
    _contest_hit = []                                         # P92：点全在「有人在清」的片里的需求
    _no_src = []                                              # P65 重开第 2 次：一个点都没有的需求
    for (kind, name) in live_needs:
        cnt, area = needs[(kind, name)]
        pts = []
        if kind == "kill":
            pts, _ = world.find(m.map, name, "mobs")
        else:
            for w in Q.item_words(name):
                pts, _ = world.find(m.map, w, "mobs")
                if pts:
                    break
        allp = pts
        pts = [p for p in pts if dist(p, party.anchor) < ZONE_RADIUS]
        if not pts and allp:
            # P65 重开：Westfall 的 Murloc Raider（海边）、Rusty Harvest Golem、Riverpaw Gnoll 离 Sentinel Hill
            # 一带的 anchor 680–900 码，被 450 码过滤掉，3 小时一次没去过。任务需要的怪放宽到 2 倍半径
            pts = [p for p in allp if dist(p, party.anchor) < ZONE_RADIUS * 2]
        n_world, n_anchor = len(allp), len(pts)
        dbp = []
        if kind != "kill" and not pts:
            # P65 重开第 2 次：收集物品的来源怪也用 DB 刷新点兜底（Murloc Eye：world 里按物品词找不到
            # Murloc Raider 的点，area 质心又落在 17–20 级 Tidehunter 营地，5 小时一次没去）
            dbp = _collect_db_spawns(m, party, qid, name)
            pts = [p for p in dbp if dist(p, party.anchor) < ZONE_RADIUS * 2] or \
                sorted(dbp, key=lambda q: dist(m.pos, q))[:3]
        if kind == "kill":
            dbp = db_spawns(m.map, name)
            if 0 < len(dbp) <= 3:            # rare / named mob: its real DB spawn beats "where seen"
                near = [p for p in dbp if dist(p, party.anchor) < ZONE_RADIUS * 2]
                if not near and not pts and not _rare_mob(name):
                    # P81：Mangeclaw（11 级普通、1 个刷新点 (-5117,-2055)、重生 180 秒）离 Thelsamar anchor
                    # 约 900 码，被 2 倍半径过滤掉后 pts 为空，B 绕 Thelsamar「全队探索」26 分钟。
                    # 普通任务怪（非 _rare_mob）就去离自己最近的那个 DB 刷新点
                    near = sorted(dbp, key=lambda q: dist(m.pos, q))[:1]
                pts = near or pts
                area = dict(area or {}, spawn_count=len(dbp))
            elif not pts and dbp:
                # P78 第 1/2 条：world_memory 里没有半径内的点时，用这种怪自己的 DB 刷新点（不再借用 collect
                # 物品的 area 质心——Murloc Eye 的质心落在 17–20 级 Tidehunter 营地，Murloc Raider 真正在 (-9600,1100)）
                near = [p for p in dbp if dist(p, party.anchor) < ZONE_RADIUS * 2]
                pts = near or sorted(dbp, key=lambda q: dist(m.pos, q))[:3]
        if not pts and not dbp and area and area.get("x") is not None and area.get("map", m.map) == m.map:
            pts = [[area["x"], area["y"], area["z"]]]
        bad = party.bad_spots
        _dg = {"world": n_world, "anchor": n_anchor, "db": len(dbp), "pre": len(pts)}   # P65 诊断
        # P406：同一片刷新点里有一个「原地走不动」，100 码内别的刷新点也先别试（原来每个点各记「第 1 次」，每秒换一个）
        _cl = [c for c in party.__dict__.get("_p406_cl", []) if c[2] > time.time()]
        if _cl:
            pts = [q for q in pts if not any(dist(q, c[:2]) < 100 for c in _cl)]
        pts = [q for q in pts if bad.get((round(q[0]), round(q[1])), 0) < time.time()]
        # P579：缺 z 的点原来补成自己的高度（人在岸上 z≥60），湖框内的点因此被当岸上放行；缺 z 且在湖框内的先记下，下面仍按湖里算
        _noz579 = {(round(q[0]), round(q[1])) for q in pts if (len(q) < 3 or q[2] is None) and T.in_wet_nogo(m.map, q)}
        pts = [[q[0], q[1], q[2] if len(q) > 2 and q[2] is not None else m.pos[2]] for q in pts]
        # P456：18:12 Black Dragon Whelp 刷新点 (-9350,-2200) 在 Lake Everstill 框内走不到，随后队员下水掉呼吸到 60%。
        # 刷新点落在 T.WET_NOGO 框内就不选（只剩湖里的点时当没有来源）
        # P579：只挡水里（z 低于水面 + 3 码）的点，湖岸的点放行（z 缺失时上面用自己的高度补，缺口见 SOP）
        _wet456 = [q for q in pts if T.in_wet_water(m.map, q) or (round(q[0]), round(q[1])) in _noz579]
        _shore579 = [q for q in pts if T.in_wet_nogo(m.map, q) and q not in _wet456]
        if _shore579:
            log_every(m.a, f"p579:{name}", 600, f"[P579] {name} 有 {len(_shore579)} 个刷新点在湖框内但在岸上（z≥{T.LAKE_LAND_Z:.0f}），放行")
        if _wet456:
            pts = [q for q in pts if q not in _wet456]
            log_every(m.a, f"p456:{name}", 600, f"[P456] {name} 有 {len(_wet456)} 个刷新点在湖里（WET_NOGO），不选")
        pts = _p540_dry_pts(m, name, pts)
        _dg["bad_spots"] = len(pts)
        if pts:
            pts = _avoid_overcap_spots(m, party, name, pts)     # P78 第 3 条
        _dg["overcap"] = len(pts)
        if not pts and kind != "kill":
            # P65 重开第 2 次：world 里的点都在上限以上的营地（Murloc Eye → Tidehunter 营地），再用 DB 来源试一次
            dbp = dbp or _collect_db_spawns(m, party, qid, name)
            pts = [q for q in dbp if bad.get((round(q[0]), round(q[1])), 0) < time.time()
                   and not any(dist(q, c[:2]) < 100 for c in _cl)]
            pts = [[q[0], q[1], q[2] if len(q) > 2 and q[2] is not None else m.pos[2]] for q in pts]
            pts = sorted(pts, key=lambda q: dist(m.pos, q))[:5]
            if pts:
                pts = _avoid_overcap_spots(m, party, name, pts)
        if pts:
            pts = _avoid_death_trips(m, party, name, pts)       # P75 第 3 条
        _dg["death_trip"] = len(pts)
        if pts:
            _pc = [q for q in pts if not _contested(party, q)]  # P92：别的玩家在清的片 20 分钟不来
            if not _pc:
                _contest_hit.append((kind, name))
            pts = _pc
        elif kind != "kill":
            _no_src.append((name, n_world, n_anchor, len(dbp)))
        _dg["contested"] = len(pts)
        if pts:
            pts = _sparse_pts(m, party, name, pts)              # P98 第 1 条
        _dg["sparse"] = len(pts)
        if not pts and kind == "kill" and len(dbp) > 3:
            # P459：world_memory 只记着 3 个「见过的点」（pre3），被 death_trip / contested 挡光后就当成没有来源，退避 87 分钟，
            # classic.db 里 Dire Condor 另外 17 个刷新点（多数在湖框南面）从没试过。world 的点都没了时，用 DB 刷新点再走一遍同样的过滤
            try:
                # P527：Blackrock Outrunner 自己只有 6 个 DB 点（5 个被山坡圈 / 湖框挡掉），同任务的 Grunt / Renegade 等
                # 同样掉这个物品，它们的刷新点（共 119 个，含 (-8800,-2500) 簇）也是合法来源，一起进候选
                _sib = [n for (k, n) in needs if k == "kill" and n != name and not _rare_mob(n)
                        and not _friendly_mob(m.map, n)
                        and (_MOB_LV.get(n) or 0) <= party_level(party) + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2) + 1]
                _sibp = [q for n in _sib for q in db_spawns(m.map, n)
                         if dist(q, party.anchor or m.pos) < ZONE_RADIUS * 3]
                if _sibp:
                    dbp = list(dbp) + _sibp
                    log_every(m.a, f"p527:{name}", 600,
                              f"[P527] {name} 自己的 DB 点不够，加上同任务来源 {'/'.join(_sib)} 的 {len(_sibp)} 个刷新点一起选")
                _alt9 = [[q[0], q[1], q[2] if len(q) > 2 and q[2] is not None else m.pos[2]] for q in dbp
                         if bad.get((round(q[0]), round(q[1])), 0) < time.time()
                         and not any(dist(q, c[:2]) < 100 for c in _cl)
                         and not T.in_wet_water(m.map, q)]      # P579：湖岸点不拦
                _alt9 = _avoid_overcap_spots(m, party, name, _alt9) if _alt9 else _alt9
                _alt9 = _avoid_death_trips(m, party, name, _alt9) if _alt9 else _alt9
                _alt9 = [q for q in _alt9 if not _contested(party, q)]
                _alt9 = sorted(_alt9, key=lambda q: dist(m.pos, q))[:5]
                _alt9 = _p540_dry_pts(m, name, _alt9) if _alt9 else _alt9
                if _alt9:
                    pts = _alt9
                    log_every(m.a, f"p459:{name}", 600,
                              f"[P459] {name} 见过的点都被过滤掉了，改用 DB 刷新点（{len(dbp)} 个里剩 {len(pts)} 个可去，"
                              f"最近 {round(dist(m.pos, pts[0]))} 码）")
                _dg["db_fallback"] = len(pts)
            except Exception as ex:   # noqa: BLE001
                log_every(m.a, "p459err", 600, f"[P459] DB 刷新点兜底出错：{repr(ex)[:100]}")
        party.__dict__.setdefault("_src_diag", {})[(qid, name)] = (time.time(), _dg)
        if pts and min(dist(m.pos, q) for q in pts) > P399_FAR:
            # P399：03:28 队伍在 Redridge，anchor 还留在 Westfall，ZONE_RADIUS 过滤把 Redridge 的 Great Goretusk 刷新点
            # （约 25 个）全挡掉，锁定行程去了 3203 码外的 Westfall 点。选中的点很远时，再用 DB 刷新点里离自己最近的补一次
            try:
                _alt = db_spawns(m.map, name) if kind == "kill" else _collect_db_spawns(m, party, qid, name)
                _alt = [[q[0], q[1], q[2] if len(q) > 2 and q[2] is not None else m.pos[2]] for q in (_alt or [])
                        if bad.get((round(q[0]), round(q[1])), 0) < time.time()]
                _alt.sort(key=lambda q: dist(m.pos, q))
                _dnear = min(dist(m.pos, q) for q in pts)
                if _alt and dist(m.pos, _alt[0]) < _dnear * 0.5:
                    log_every(m.a, f"p399:{qid}:{name}", 300,
                              f"[P399] {name}（任务 {qid}）选中的点在 {round(_dnear)} 码外，改用最近的 DB 刷新点 "
                              f"{round(dist(m.pos, _alt[0]))} 码")
                    pts = _alt[:5]
            except Exception as ex:   # noqa: BLE001
                log_every(m.a, "p399err", 600, f"[P399] 找近点出错：{repr(ex)[:100]}")
        if pts:
            p = min(pts, key=lambda q: dist(m.pos, q))
            try:                                         # 用户 2026-11-24「找怪应该记住怪的刷新点和刷新频率去找」
                if kind == "kill":
                    _od = _ST_.order(m.map, name, pts, m.pos)
                    p, _wait = _od[0][0], _od[0][1]
                    if _wait > 0:
                        log_every(m.a, f"stmw:{name}", 120, f"[刷新计时] {name} 的 {len(pts)} 个点都还没刷出来，"
                                                            f"去最快刷出来的点（约 {round(_wait)} 秒后）")
            except Exception as ex:   # noqa: BLE001
                log_every(m.a, "stmerr", 600, f"[刷新计时] 出错：{repr(ex)[:80]}")
            single = bool(area) and (area.get("spawn_count") == 1)
            if single and 3 < dist(m.pos, p) <= 40:
                # single spawn point (often indoors): look is line-of-sight limited, so walk
                # right onto the spot before deciding the target isn't there
                log(m.a, f"{name} 只有一个刷新点，走到刷新点上确认（可能在建筑里）")
                goto(m.a, *p, tol=2.5, timeout=60)
                return
            if single and dist(m.pos, p) <= 3.5:
                # 单刷新点稀有怪：服务器上还有很多别的玩家在抢，常常刚被杀。
                # 重生时间短（≤10 分钟）就守在刷新点等它刷出来，而不是走开再回来扑空。
                mob = name
                if kind != "kill":                        # 收集品：从攻略找掉落它的怪
                    for o in (Q.guide().get(qid) or {}).get("objectives") or []:
                        if o.get("target") == name:
                            src = sorted([s for s in o.get("sources") or [] if s.get("kind") == "kill_loot"],
                                         key=lambda s: s.get("min_level") or 0)   # P65：低级来源优先
                            if src:
                                mob = src[0]["name"]
                rs = db_respawn(m.map, mob)
                camp = party.__dict__.setdefault("_camp", {})
                # P431：同一任务 30 分钟内最多守 2 次，被别人抢杀 2 次后不再回去守（12:00–12:24 为 142 的 Defias Messenger 守了 2 轮，经验只剩正常的 19%）
                _camp_n = party.__dict__.setdefault("_camp_n", {})
                _camp_n[qid] = [t for t in _camp_n.get(qid, []) if t > time.time() - 1800]
                if rs and rs <= 600 and len(_camp_n[qid]) >= 2:
                    log_every(m.a, f"p431:{qid}", 300, f"[P431] {mob} 30 分钟内已守点 {len(_camp_n[qid])} 次都被抢杀，先做别的任务，不再守")
                elif rs and rs <= 600 and camp.get(qid, 0) < time.time() - (rs + 90) * 2:
                    camp[qid] = time.time()
                    _camp_n[qid].append(time.time())
                    log(m.a, f"{mob} 刚被别人杀了（重生 {round(rs / 60, 1)} 分钟），全队守在刷新点等它刷新")
                    t_end = time.time() + rs + 60
                    while time.time() < t_end and not party.stop:
                        es = m.look(limit=60)
                        tgt = [e for e in es if e["name"] == mob and e.get("alive", True)]
                        if tgt:
                            log(m.a, f"{mob} 刷新了，开打")
                            return hunt(m, party, tgt[0])
                        foes = [e for e in es if attackable(e) and e.get("distance", 99) < 25
                                and e.get("reaction") == "hostile"]
                        if m.st.get("combat") and foes:
                            return hunt(m, party, T.pick_target(foes, es, m.pos))    # 守点时有怪上来就打
                        time.sleep(5)
                        m.status()
                    log(m.a, f"守了 {round(rs / 60 + 1)} 分钟 {mob} 还没刷新（可能被别人抢先），先做别的")
            if dist(m.pos, p) <= (3.5 if single else 40):
                party._trip = None                                          # P28：到了，行程结束
                party.__dict__.setdefault("_detour", {}).pop(qid, None)     # 到了：下次再出发重新计数
                _src_arrived(m, party, qid, (kind, name))                   # P65 再开
                # P86：怪在刷新点 spawndist 范围里游荡，离队长 60–120 码时被 _safe_pull_ents 的 PULL_MAX 删掉，
                # 原来直接记「没找到」（B 01:00–01:15 Thelsamar 10 个点全落空、0 战斗）。先朝过滤前看到的怪走近
                if _approach_far(m, party, raw_ents, ents,
                                 lambda e: any(matches(e, k, n) for (k, n) in needs if k != "object"), name):
                    return
                # we're at the spawn point and the target isn't here (rare / single spawn, or
                # killed by someone else): after 2 misses, park this quest for 15 min
                miss = party.__dict__.setdefault("spawn_miss", {})
                cl = getattr(party, "_contest_last", None)
                if cl and time.time() - cl[1] < 15:
                    # P92：别的玩家在清这片：不算「在等重生」，不翻倍；这片已标 20 分钟不来，下一 tick 换点/换任务
                    miss[qid] = 0
                    party._contest_last = None
                    party._trip = None
                    return
                miss[qid] = miss.get(qid, 0) + 1
                try:                                     # 刷新点计时：这个点被别人打了，按重生时间一半估计下次刷出
                    if kind == "kill":
                        _ST_.note_empty(m.map, name, p)
                        _alt = [q for q, w in _ST_.order(m.map, name, pts, m.pos) if w <= 0 and dist(q, p) > 40]
                        if _alt:
                            miss[qid] = 0                # 还有已刷出来的点：直接去那里，不算「连续没找到」
                            log_every(m.a, f"stmr:{name}", 60, f"[刷新计时] {name} 这个点空了，换去已刷出来的点"
                                                               f" {[round(_alt[0][0]), round(_alt[0][1])]}（{round(dist(m.pos, _alt[0]))} 码）")
                            return
                except Exception:   # noqa: BLE001
                    pass
                lk = _src_lock(party)
                if miss[qid] >= 2 and lk and lk[0] == qid and lk[1] == (kind, name):
                    # P106 第 1 条：13:33:08 刚到锁定的 Goretusk 就判「连续 2 次没找到」，31 秒里退避翻倍到 24 分钟，
                    # 锁定却还占着任务 22。锁定的来源确认在等重生：直接解除锁定，只停这一种来源（不翻倍、不停任务），换下一个来源
                    rs = db_respawn(m.map, name)
                    park = max(240, rs + 60) if rs else 600
                    miss[qid] = 0
                    party._src_lock_v = None
                    party._src_arr = None
                    nskip[(qid, name)] = time.time() + park
                    log(m.a, f"[锁定来源] {name}（任务 {qid}）刷新点连续 2 次没找到，像在等重生：解除锁定，"
                             f"{round(park / 60)} 分钟内先做别的来源（不翻倍）")
                    return
                if miss[qid] >= 2:
                    rs = db_respawn(m.map, name)
                    nmiss = party.__dict__.setdefault("_miss_n", {})
                    nmiss[qid] = nmiss.get(qid, 0) + 1
                    base = max(240, rs + 60) if rs else 900
                    park = min(1800, base * (2 ** (nmiss[qid] - 1)))     # 4 → 8 → 15 → 30 分钟
                    rule = (f"重生 {rs} 秒+60" if rs else "没有重生数据按 15 分钟") + f"，第 {nmiss[qid]} 次翻倍，上限 30 分钟"
                    miss[qid] = 0
                    others = [k for k in live_needs if k[1] != name]
                    if others:
                        # P44：同一任务还有另一种怪（Gold Dust Exchange：Kobold Miner / Tunneler），只停这一种，
                        # 不让它的冷却把去另一种怪的行程截走
                        nskip[(qid, name)] = time.time() + park
                        log(m.a, f"{name} 刷新点连续 2 次没找到，{round(park/60)} 分钟内先打同任务的 "
                                 f"{others[0][1]}（{rule}）")
                        return
                    party.skip_focus[qid] = time.time() + park
                    party.focus = None
                    import decisions as _DEC
                    _DEC.quest_event(party.name, qid, "parked", why="spawn_missing", park_s=park)
                    # P206：同一句 11 分钟刷 169 行（每 2–3 秒一次），日志按任务 + 怪名 60 秒只写一次；循环根因另查
                    log_every(m.a, f"p206park:{qid}:{name}", 60,
                              f"{name} 刷新点连续 2 次没找到（可能在等重生），这个任务 {round(park/60)} 分钟后再来，先做别的（{rule}）")
                    return
            if dist(m.pos, p) > 25:
                # 目标点很远：路上先把附近合适等级的怪打掉（每个任务最多绕 DETOUR_MAX 只，免得一直走不到）
                det = party.__dict__.setdefault("_detour", {})
                # 用户 2026-11-20「旁边有怪也不去打」：顺路清怪的计数原来按任务累计、永不清零，同一个任务顺路打满
                # 6 只以后整天都只赶路不打怪（今天 A 「赶路去刷新点」超过 90 秒不打怪 42 次、共 187 分钟）。
                # 改成每趟行程（20 分钟）重新计数
                _dt = party.__dict__.setdefault("_detour_t", {})
                if time.time() - _dt.get(qid, 0) > 1200:
                    det[qid] = 0
                    _dt[qid] = time.time()
                _lk = _src_lock(party)
                if dist(m.pos, p) > DETOUR_DIST and det.get(qid, 0) < DETOUR_MAX and (not _lk or len(_lk) > 3):
                    near = [e for e in ents if attackable(e) and e["distance"] < 40
                            and lvl - 1 <= (e.get("level") or 0) <= lvl + 2]
                    # P121：60 码内有活着的高级/稀有怪（16:50 农场里的 20 级 Foe Reaper 4000）就不清怪，直接走
                    _strong = next((e for e in ents if e.get("kind") == "creature" and e.get("alive", True)
                                    and e.get("distance", 99) < 60 and e.get("reaction") == "hostile"
                                    and _strong_mob(party, e)), None)
                    if _strong:
                        log_every(m.a, f"detourstrong:{_strong.get('id')}", 60,
                                  f"去 {name} 路上 {round(_strong['distance'])} 码内有 {_strong.get('name')}"
                                  f"（{_strong.get('level')} 级，高级/稀有），不绕路清怪")
                        near = []
                    if near:
                        det[qid] = det.get(qid, 0) + 1
                        log(m.a, f"去 {name} 还有 {round(dist(m.pos, p))} 码，先打掉附近的怪（{det[qid]}/{DETOUR_MAX}）")
                        return hunt(m, party, T.pick_target(near, ents, m.pos))
                if _pickup_stuck(m, party):                                  # P131 第 2 条
                    return
                # P174：08:49 队伍 13–15 级，focus 是 10 级的 Bounty on Murlocs，「全队前往 Murloc Lurker 刷新点」2713 码（8 分钟），
                # 而 pick_focus 的 P159 用的是离队长最近的刷新点距离，选中的点（最近的被 bad_spots / 死亡点挡掉后）远得多。
                # 用实际选中的点判：任务等级 ≤ 队伍等级 −3、剩余目标 > NEAR_DONE_LEFT、行程 > P174_TRIP_MAX 码 → 这个任务 1 小时不当 focus
                try:
                    _lvq = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q.get("id") == qid), None)
                    _rem = _quest_remaining(party, qid)
                    if _lvq and _lvq <= party_level(party) - P174_GAP and dist(m.pos, p) > P174_TRIP_MAX \
                            and (_rem is None or _rem > NEAR_DONE_LEFT) and not _ordq:
                        party.skip_focus[qid] = time.time() + 3600
                        party.focus = None
                        party._src_lock_v = None
                        party._src_arr = None
                        log(m.a, f"[P174] 任务 {qid}（{_lvq} 级，队伍 {party_level(party)} 级）选中的 {name} 刷新点在 "
                                 f"{round(dist(m.pos, p))} 码外（>{P174_TRIP_MAX}），只给少量经验，1 小时内不当目标")
                        return
                except Exception as ex:   # noqa: BLE001
                    log_every(m.a, "p174err", 600, f"[P174] 判断出错：{repr(ex)[:100]}")
                if dist(m.pos, p) > FOCUS_ABS_MAX and _quest_too_far_abs(m, qid) and not _ordq:
                    # P399：出发前就按 P213 判，不通过不出发（03:28 先飞 5 分钟，到了又被 P213 放掉）
                    party.skip_focus[qid] = time.time() + 1800
                    party.focus = None
                    party._src_lock_v = None
                    party._src_arr = None
                    log(m.a, f"[P399] 任务 {qid} 的 {name} 刷新点 {round(dist(m.pos, p))} 码外且交任务 NPC 也在 "
                             f"{FOCUS_ABS_MAX} 码外，出发前放掉（P213），30 分钟内不当目标")
                    return
                _note_src_trip(m, party, qid, (kind, name), dist(m.pos, p))  # P65 再开 / P111
                # 用户 2026-11-25：门槛从 FLY_FAR_WALK（1500）降到 FLY_PATH_MIN（600），maybe_fly 用寻路实际路程 / 步行没走到过判断
                if dist(m.pos, p) >= FLY_PATH_MIN and not trip_locked(party):
                    # 用户 2026-11-22「太远的，用飞行点的交通工具」：长途去刷新点出发前先看能不能飞 / 炉石（同一点 10 分钟试一次）
                    _ft = party.__dict__.setdefault("_trip_fly_t", {})
                    _fk = (round(p[0] / 50), round(p[1] / 50))
                    if time.time() - _ft.get(_fk, 0) > 600:
                        _ft[_fk] = time.time()
                        if maybe_hearth(m, party, list(p)):
                            return
                if dist(m.pos, p) > LONG_TRIP and not trip_locked(party):
                    # P28：长途行程走到（或超过 1.5 倍预计时间）之前不换目标
                    party._trip = (qid, time.time() + 1.5 * dist(m.pos, p) * 1.3 / RUN_SPEED + 60)
                    party._last_trip = (qid, time.time())   # P385
                # P597：锁定行程期间每 60 秒复查目标簇 / 路线（30 分钟不去名单、湖框、营圈、死亡点），命中就解除锁定、任务停 2 小时
                if qid and _p597_trip_check(m, party, qid, name, p):
                    return
                # P276：22:50–23:34 去 Old Jug 的路 4 次穿过 Westfall 北岸水边走廊（Murloc / Riverpaw），4 人次死亡，
                # 队伍 90 分钟 ≈0 经验。长途去物体 / 刷新点的行程：①导航路线 150 码内有 ≥2 个热死亡点，或
                # ②已走时间 >预计 4 倍且离目标仍 >500 码：这个 focus 任务停 90 分钟，先去别处刷怪 / 做别的任务
                try:
                    _p276 = None
                    _o276 = party.__dict__.get("_walk_obs")
                    if qid and dist(m.pos, p) > 500 and _o276 and dist(_o276[0], (round(p[0]), round(p[1]))) <= 50:
                        _el276 = time.time() - _o276[1] - (_o276[5] if len(_o276) > 5 else 0.0)
                        if _el276 > 4 * (_o276[2] * 1.3 / RUN_SPEED + 60):
                            _p276 = f"已走 {round(_el276 / 60)} 分钟，是预计的 4 倍以上，还剩 {round(dist(m.pos, p))} 码"
                    _nav276 = getattr(_lib, "_nav", None)
                    if not _p276 and qid and _nav276 is not None and dist(m.pos, p) > 300:
                        _c276 = party.__dict__.setdefault("_p276_cache", {})
                        _k276 = (qid, round(p[0] / 50), round(p[1] / 50))
                        _h276 = _c276.get(_k276)
                        if not _h276 or time.time() - _h276[0] > 300:
                            _path276 = _nav276.find_path(m.map, tuple(m.pos[:3]), tuple(p[:3])) or []
                            _ds276 = _danger0.death_spots(m.map)
                            _n276 = sum(1 for d in _ds276 if any(dist(pt, d) <= 150 for pt in _path276
                                                                  if dist(pt, m.pos) >= 120 and dist(pt, p) >= 60))
                            _h276 = (time.time(), _n276)
                            _c276[_k276] = _h276
                        if _h276[1] >= 2:
                            _p276 = f"导航路线 150 码内有 {_h276[1]} 个最近的死亡点"
                    if _p276 and party.skip_focus.get(qid, 0) < time.time():
                        # P560：还有别的簇 / 别的来源怪就只停这一簇，不停整个任务
                        if _p560_park_cluster(m, party, qid, name, p, pts, live_needs, 5400, _p276):
                            return
                        party.skip_focus[qid] = time.time() + 5400
                        party.focus = None
                        party._src_lock_v = None
                        party._src_arr = None
                        log(m.a, f"[P276] 任务 {qid} 去 {name} {[round(v) for v in p[:2]]}：{_p276}，这个任务停 90 分钟，先做别的")
                        return
                except Exception as ex:   # noqa: BLE001
                    log_every(m.a, "p276err", 600, f"[P276] 判断出错：{repr(ex)[:100]}")
                if _slow_trip_reroute(m, party, p):                          # P96
                    return
                before = m.pos
                # P37：长途行程 3 分钟剩余距离缩短不到 30 码，也算走不到（导航卡在同一处）
                # P37 复查：上一趟被死亡/别的行程打断后，进度计时要重置——超过 60 秒没走这段代码就重新计时
                dnow = dist(m.pos, p)
                prog = party.__dict__.get("_trip_prog")
                stalled = False
                spot = (round(p[0]), round(p[1]))
                now = time.time()
                if prog and len(prog) == 5 and prog[0] == qid and prog[3] == spot and now - prog[4] < 60:
                    if now - prog[1] >= 180:
                        stalled = prog[2] - dnow < 30
                        party._trip_prog = (qid, now, dnow, spot, now)
                    else:
                        party._trip_prog = (*prog[:4], now)
                else:
                    party._trip_prog = (qid, now, dnow, spot, now)
                if not stalled:
                    hop_toward(m, p)                     # 分段走，每段后检查队员
                    m.status()
                    t = getattr(party, "_trip", None)
                    if t and t[0] == qid and dist(m.pos, p) < dnow - 5:
                        # P44：还在走近就顺延截止时间（路上打怪、等队员会超过 1.5 倍预计时间），走不到交给上面的 3 分钟检查
                        party._trip = (qid, max(t[1], time.time() + 1.5 * dist(m.pos, p) * 1.3 / RUN_SPEED + 60))
                if stalled or dist(before, m.pos) < 5:
                    key = (round(p[0]), round(p[1]))
                    if danger_members(party):
                        # P43 第 4 条：人卡在不该去的区域（如 Searing Gorge），问题在自己的位置，不在刷新点
                        party.focus = None
                        party._trip = None
                        party._trip_prog = None
                        log(m.a, f"{name} 刷新点走不到，但人在远高于等级的区域（卡在 {[round(v) for v in m.pos]}），"
                                 f"不记这个刷新点")
                        return
                    un = party.__dict__.setdefault("_unreach_n", {})
                    # 第 203 轮 P415：服务器 #37 新增 unstuck（脱战、10 分钟一次、随机传到 8–30 码内可走的点）。
                    # 同一刷新点第 2 次「原地走不动」时，先向前跳 3 次，还不动才用 unstuck；位置变了就不记黑名单，再试一次
                    if not stalled and un.get(key, 0) >= 1 and time.time() - party.__dict__.get("_p415_t", 0) >= 600 \
                            and not (m.st or {}).get("combat"):
                        try:
                            party._p415_t = time.time()
                            _p0 = tuple(m.pos)
                            for _ in range(3):
                                m.a.call("jump", mode="forward")
                                time.sleep(1.5)
                            m.status()
                            if dist(_p0, m.pos) <= 5:
                                _r = m.a.call("unstuck")
                                time.sleep(1.5)
                                m.status()
                                log(m.a, f"[P415] {name} 刷新点走不到第 {un[key] + 1} 次，跳了 3 次没动，用 unstuck：{str(_r)[:160]}")
                            else:
                                log(m.a, f"[P415] {name} 刷新点走不到，跳了 3 次脱困（移动 {round(dist(_p0, m.pos))} 码），再试一次")
                            if dist(_p0, m.pos) > 5:
                                return
                        except Exception as ex:   # noqa: BLE001
                            log_every(m.a, "p415err", 300, f"[P415] 脱困出错：{repr(ex)[:80]}")
                    un[key] = un.get(key, 0) + 1
                    # P512：12:08 / 12:32 去 Rusty Harvest Golem 两次卡在 Elwynn 北坡，没改飞。刷新点走不到也记进 _walk_fail，
                    # 3 小时内再去这一带（150 码内）时 maybe_fly 按「步行没走到过」改飞
                    try:
                        _wf = [w for w in party.__dict__.setdefault("_walk_fail", []) if time.time() - w[1] < 3 * 3600]
                        _wf.append(((p[0], p[1]), time.time()))
                        party._walk_fail = _wf[-20:]
                    except Exception:   # noqa: BLE001
                        pass
                    park = 7200 if un[key] >= 2 else 600     # P37：同一刷新点第 2 次走不到，2 小时不去
                    bad[key] = time.time() + park
                    if not stalled:                          # P406：原地走不动 → 这个点 100 码内都先别试
                        _cl2 = [c for c in party.__dict__.get("_p406_cl", []) if c[2] > time.time()]
                        _cl2.append((p[0], p[1], time.time() + 600))
                        party._p406_cl = _cl2[-20:]
                    # P560：走不到只停这一簇；还有别的簇 / 别的来源怪就不停整个任务（2 小时）
                    _why560 = f"刷新点走不到（第 {un[key]} 次）"
                    if _p560_park_cluster(m, party, qid, name, p, pts, live_needs, min(park, 1800), _why560):
                        party._trip_prog = None
                        return
                    party.focus = None
                    party.skip_focus[qid] = time.time() + park
                    party._trip = None
                    import decisions as _DEC
                    _DEC.quest_event(party.name, qid, "parked", why="unreachable", park_s=park)
                    party._trip_prog = None
                    log(m.a, f"{name} 刷新点走不到（{'3 分钟没走近 30 码' if stalled else '原地走不动'}，"
                             f"卡在 {[round(v) for v in m.pos]}，还差 {round(dist(m.pos, p))} 码，第 {un[key]} 次），"
                             f"{round(park / 60)} 分钟内换别的目标")
                    try:
                        party.save()
                    except Exception:   # noqa: BLE001
                        pass
                return
    # P92：这个任务所有来源都在「有人在清」的片里：换 focus 20 分钟，不计入退避翻倍
    if qid and live_needs and len(_contest_hit) == len(live_needs):
        if lock and lock[0] == qid:                         # P101：锁定的来源被判有人在清，解锁，不再互相压着
            party._src_lock_v = None
            party._src_arr = None
            party._src_open = None
            log(m.a, f"[锁定来源] {lock[1][1]}（任务 {qid}）有别人在清，解除锁定")
        party.skip_focus[qid] = time.time() + CONTEST_PARK
        party.focus = None
        log_every(m.a, f"contest_q:{qid}", 300, f"[有人在清] 任务 {qid} 的来源（{'/'.join(k[1] for k in _contest_hit)}）都有别人在清，"
                 f"{CONTEST_PARK // 60} 分钟内先做别的任务")
        return
    for (nm, nw, na, nd) in _no_src:
        log_every(m.a, f"nosrc:{qid}:{nm}", 600,
                  f"[来源没去处] 物品 {nm}（任务 {qid}）：world 点 {nw} / anchor 过滤后 {na} / DB 点 {nd}")
    # 4) no quest work: grind mobs near our level
    if time.time() - getattr(party, "_revisit_t", 0) > 120:
        party._revisit_t = time.time()
        if R.revisit(party) is not None:             # 路线前面还有被跳过的同级任务：回头去做，不刷怪
            return
    # P19：刷怪等级按队伍最低等级算。优先打 glv-1 … glv+2 的怪（低 2 级以上的怪经验只有同级的六成）；
    # 附近没有时先去 GRIND_TRIP 码内已知的同级刷怪点，找不到才退回 glv-3 … glv+1
    glv = min(x.level for x in party.members)
    _now = time.time()
    # P105 第 2 条：暂不拉 / 走近几次够不着的怪（T.AVOID）不算「刷怪点附近有 N 只同级怪」，不然队长一直不换点
    near = [e for e in ents if attackable(e) and e["distance"] < 60 and T.AVOID.get(e.get("id"), 0) < _now]
    good = [e for e in near if glv - 1 <= (e.get("level") or 0) <= glv + 2]
    low = [e for e in near if glv - 3 <= (e.get("level") or 0) <= glv + 1]
    if _idle_hearth(m, party, needs):                        # P105 第 3 条
        return
    if good and (not needs or random.random() < 0.5):
        return hunt(m, party, T.pick_target(good, ents, m.pos))
    bad = party.bad_spots
    ra0 = party.route_area
    stuck_needs = bool(needs) and not (ra0 and ra0.get("x") is not None)
    if stuck_needs:
        # P82 第 3 条：focus 任务的需求点都走不到 / 不在本区（B 00:01 起 focus 成 Dun Morogh 的
        # Protecting the Herd，15 分钟在 Thelsamar「全队探索」20 多次、0 战斗）：照无任务的规则去刷本区同级怪
        log_every(m.a, f"stuckneeds:{qid}", 300, f"任务 {qid} 的需求点都走不到，先刷本区同级怪，不原地探索")
        # P212：19:02 炉石回 Goldshire 后，focus 是 Westfall 的 Poor Old Blanchy（Sack of Oats 是物体，world / anchor / DB 点都 0），
        # 补落后任务又轮流选别的 Westfall 任务，11 分钟全队在 Elwynn 探索 + 打 5–6 级 Kobold，路线（Westfall 步骤）一直没机会走。
        # focus 任务的目标离队伍 >1000 码（或查不到）：停这个 focus 20 分钟，让路线接管赶路
        try:
            _dq = _quest_near_dist(m, qid) if qid else None
            # 用户 2026-11-25：force 指令每 tick 解除 skip_focus，这里又停 20 分钟，12:01–12:04 刷了 1200 多行。指令点名的任务不停
            if qid and (_dq is None or _dq > 1000) and party.skip_focus.get(qid, 0) < time.time() \
                    and not _forced_order(party, qid):
                party.skip_focus[qid] = time.time() + 1200
                party.focus = None
                log_every(m.a, f"p212:{qid}", 300,
                          f"[P212] 任务 {qid} 的需求点走不到、目标{'位置不明' if _dq is None else f' {round(_dq)} 码外'}，"
                          f"这个 focus 停 20 分钟，让路线带队伍赶过去")
                return
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "p212err", 600, f"[P212] 判断出错：{repr(ex)[:100]}")
    if not needs or stuck_needs:
        _p840_drown_freeze(m)       # P840：10 分钟内同一片水域 ≥2 人次溺水，登记 30 分钟冻结圈
        areas = [a for a in party.__dict__.get("_bad_areas", []) if a[2] > time.time()]
        party._bad_areas = areas

        def in_bad_area(q):
            return any(dist(q, (a[0], a[1])) < _area_r(a) for a in areas)

        def _unreach_near(q):
            # P839：同一目标（200 码聚类）连续 3 次没走动，冷却 30 分钟内不选
            try:
                if any(dist(q, c[:2]) < 200 and c[2] > time.time() for c in party.__dict__.get("_p839_cool", [])):
                    return True
            except Exception:   # noqa: BLE001
                pass
            return _through_stuck(m.pos, q)

        crowd_lim = 1 if _no_healer(party) else 2
        crowd_rej = {}

        def _sparse(n, ps):
            # P110：无任务刷怪原来不查密度，14:12 把没治疗的 B 带进 Rockjaw（最近刷新点 30 码内 4 只别的怪）团灭，
            # 14:37 又去 Stonesplinter（30 码内 5–7 只）。和 P98 同一套规则：每种怪只看最近 8 个点，
            # 没治疗留 ≤1 只、有治疗 ≤2 只的点；一个都不满足就不选这种怪（宁可往外找，也不进密集点）
            near = sorted(ps, key=lambda q: dist(m.pos, q))[:8]
            # P138 第 1 条：「无任务，全队去刷 X」兜底选点也要避开热死亡点（P136 只在 grind 行动里查）
            try:
                _dsp = _danger0.death_spots(m.map)
                # P139 第 1 条：半径 100 → 150（22:13 选的 Riverpaw Brute 离营地 131 码，100 码挡不住）
                near = [q for q in near if sum(1 for d in _dsp if dist(d, q) <= 150) < 3]
            except Exception:   # noqa: BLE001
                pass
            near = [q for q in near if not _in_camp_zone(m.map, q)]      # P144 第 1 条
            # P553 重开：密度判断原来只接在 focus 任务的 _avoid_death_trips，无任务刷怪（07:17 Blackrock 营 / 08:29 gnoll 营）不经过它
            try:
                _dn553 = [(q, _camp_density_n(m, party, q)) for q in near]
                _bad553 = [(q, c) for q, c in _dn553 if c >= CAMP_DENSITY_N]
                if _bad553:
                    log_every(m.a, f"p553g:{n}", 600,
                              f"[P553] 无任务刷 {n}：{len(_bad553)} 个点 {CAMP_DENSITY_R} 码内有 ≥{CAMP_DENSITY_N} 只比队伍高的怪（怪营，如 "
                              f"{[round(v) for v in _bad553[0][0][:2]]} 有 {_bad553[0][1]} 只），不选")
                    near = [q for q, c in _dn553 if c < CAMP_DENSITY_N]
            except Exception as ex553:   # noqa: BLE001
                log_every(m.a, "p553err", 600, f"[P553] 无任务刷怪密度检查出错：{repr(ex553)[:80]}")
            ok = [q for q in near if _spot_crowd(m, q, view=m.pos) <= crowd_lim]
            if not ok and near:
                crowd_rej[n] = (near[0], _spot_crowd(m, near[0], view=m.pos))
            return ok

        _rej607 = {}     # P607：怪 → 选点被滤光的那一步，选点全空时写进诊断

        def spots(lo, hi, ok, use_db=False):
            # P52：刷怪目标也守 MOB_LEVEL_ABOVE（B 是 1），并按 mob_levels.json 的等级再挡一次
            # （world_memory 里看到的等级可能偏低，如 Stonesplinter Scout 记成 11、实际 11–12）
            cap = glv + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
            hi = min(hi, cap)
            out = []
            for n, ps in world.mobs_in_level(m.map, lo, hi):
                if (_MOB_LV.get(n) or 0) > cap or _friendly_mob(m.map, n) or _rare_mob(n) or n in _p839_water_names():
                    continue
                # P840：P839 冷却过的怪名 30 分钟内整种不选（原来只按 200 码聚类，换到同湖另一簇就绕过冷却；所有选点入口共用 spots）
                if any(len(c) > 3 and c[3] == n and c[2] > time.time() for c in party.__dict__.get("_p839_cool", [])):
                    continue
                if use_db:
                    # P607：world_memory 每种怪只记一个簇质心，被 bad / P602 / 湖框滤掉就整种怪不可用（同 P459）；
                    # 改用 classic.db 里这种怪的其它刷新点（最近 12 个），后面走同一串过滤
                    try:
                        ps = sorted((q for q in db_spawns(m.map, n) if ok(q)), key=lambda q: dist(m.pos, q))[:12]
                    except Exception:   # noqa: BLE001
                        ps = []
                # P689：原来 ok / 10 分钟不选 / 坏区 / 卡点四种拒绝都写成「bad/坏区/卡点」，看不出哪层滤光；拆开并计数
                _c689 = {"超出行程范围": 0, "10分钟不选": 0, "坏区": 0, "卡点": 0}
                _ps689 = []
                _near670 = None   # P670：被拒掉的最近 1 个点，写进诊断
                for q in ps:
                    try:
                        if not ok(q) or in_bad_area(q) or _unreach_near(q) or bad.get((round(q[0]), round(q[1])), 0) >= time.time():
                            if _near670 is None or dist(m.pos, q) < dist(m.pos, _near670):
                                _near670 = q
                    except Exception:   # noqa: BLE001
                        pass
                    if not ok(q):
                        _c689["超出行程范围"] += 1
                    elif bad.get((round(q[0]), round(q[1])), 0) >= time.time():
                        _c689["10分钟不选"] += 1
                    elif in_bad_area(q):
                        _c689["坏区"] += 1
                    elif _unreach_near(q):
                        _c689["卡点"] += 1
                    else:
                        _ps689.append(q)
                ps = _ps689
                if not ps:
                    # P670：拒绝原因后面带上被拒最近点坐标
                    _rej607.setdefault(n, ("/".join(f"{k}{v}" for k, v in _c689.items() if v) or "无刷新点")
                                       + (f"(最近被拒点{round(_near670[0])},{round(_near670[1])})" if _near670 else ""))
                # P602：选点阶段就查 150 码内高 5 级以上 / Rank>0 的刷新点（原来只在开怪时由 P181 拒，白走几百码）；
                # ≥2 个就换成这种怪 0 个高级刷新点的干净点质心，没有干净点就不选这种怪
                try:
                    _ml = _min_lvl(party) or glv
                    _ps2 = []
                    for q in ps:
                        _q2 = _p602_pick(m.map, n, q, _ml)
                        if _q2 is None:
                            continue
                        # P648：P602 换出来的点没再过 ok()，可能落进营地圈 / 撤退点硬过滤（_p639_bad）里
                        if _q2 is not q and (_in_camp_zone(m.map, _q2) or _p639_bad(m, _q2)):
                            log_every(m.a, f"p648:{n}", 300, f"[P648] P602 给 {n} 换的点 {[round(_q2[0]), round(_q2[1])]} 在营地圈 / 危险点内，不选")
                            continue
                        if _q2 is not q:
                            log_every(m.a, f"p602:{n}", 300, f"[P602] 刷 {n} 的点 {[round(q[0]), round(q[1])]} 150 码内有 "
                                      f"{_p602_hi(m.map, q, _ml)} 个高级刷新点，改去 {[round(_q2[0]), round(_q2[1])]}")
                        _ps2.append(_q2)
                    ps = _ps2
                    if not ps:
                        _rej607.setdefault(n, "P602 高级刷新点")
                    # P607：P457 / 落空把 bad 记在「改去」后的点上，但上面按原点 q 查 bad，改点后永远查不到，
                    # 每轮重选同一点、22 分钟没目标；改点之后再查一次 bad
                    _nb = len(ps)
                    ps = [q for q in ps if bad.get((round(q[0]), round(q[1])), 0) < time.time()]
                    if len(ps) < _nb:
                        log_every(m.a, f"p607:{n}", 300, f"[P607] {n} 改点后的点还在 10 分钟不选里，跳过 {_nb - len(ps)} 个，换别的怪")
                except Exception as _ex:   # noqa: BLE001
                    log_every(m.a, "p602err", 600, f"[P602] 判断出错：{repr(_ex)[:100]}")
                # P457（P456 重开）：18:27:07「无任务，全队去刷 Murloc Minor Tidecaller [-9384,-2453]」落在 T.WET_NOGO 框内，
                # 随后 18:28-18:29 死 2 人。兜底选点和任务刷新点一样不选框内的点
                _n607 = len(ps)
                ps = [q for q in ps if not T.in_wet_water(m.map, q)]   # P579：湖岸点不拦
                if _n607 and not ps:
                    _rej607.setdefault(n, "湖框")
                # P398：集火判「够不到」的怪所在点 40 码内的刷怪点 15 分钟不选（原来只挡集火，「去刷 X」仍回同一点）
                _up = [u for u in party.__dict__.get("_unreach_pts", []) if u[2] > time.time()]
                if _up:
                    ps = [q for q in ps if not any(dist(q, u[:2]) < 40 for u in _up)]
                # P194：「无任务，全队去刷 X」兜底选点也要避开高级/稀有怪出没点 STRONG_SPOT_R 码
                # （14:39 选的 Young Goretusk 点 (-10407,1043) 离 Dust Devil 出没点 (-10351,1115) 约 90 码）
                _n607 = len(ps)
                ps = [q for q in ps if not _near_strong_spot(party, q, STRONG_SPOT_R)]
                if _n607 and not ps:
                    _rej607.setdefault(n, "高级/稀有怪出没点")
                # P201：静态稀有怪刷新点（classic.db Rank 2/4）100 码内的点也不选
                _rr = [(q, _near_static_rare(m.map, q, _min_lvl(party) or glv)) for q in ps]
                if any(r for _q, r in _rr):
                    _hit = next(r for _q, r in _rr if r)
                    log_every(m.a, f"p201:{n}", 300, f"[P201] 刷 {n} 的点离稀有怪 {_hit[0]} 刷新点只有 {_hit[1]} 码，不选这些点")
                    ps = [q for q, r in _rr if not r]
                    if not ps:
                        _rej607.setdefault(n, "稀有怪刷新点")
                # P659：Ardo Dirtpaw（24 级 Rank 0，不算稀有）紧贴 Redridge 北侧点，拉任何一只都带来全簇；
                # 点 P659_R 码内有 MinLevel ≥ 队伍最低等级 +P659_GAP 的敌对怪刷新点就不选（沿用 _hostile_density，非稀有/非友方）
                if ps:
                    try:
                        _ml659 = _min_lvl(party) or glv
                        _hi659 = [q for q in ps if _hostile_density(m.map, q, P659_R, _ml659 + P659_GAP) > 0]
                        if _hi659:
                            log_every(m.a, f"p659s:{n}", 300, f"[P659] 刷 {n} 的点 {[round(_hi659[0][0]), round(_hi659[0][1])]} "
                                      f"{P659_R} 码内有 ≥{_ml659 + P659_GAP} 级怪刷新点，不选这 {len(_hi659)} 个点")
                            ps = [q for q in ps if q not in _hi659]
                            if not ps:
                                _rej607.setdefault(n, "P659 高级怪刷新点")
                    except Exception as _ex659:   # noqa: BLE001
                        log_every(m.a, "p659err", 600, f"[P659] 选点判断出错：{repr(_ex659)[:100]}")
                # P625：目标点 200 码内 120 分钟 ≥3 人次死亡的点不选（Redridge Alpha/Basher 营一小时死 4 人次仍被选回）；
                # 队伍最低等级 ≥24 解除。共用 _recent_deaths_near（P176/P455 同一个死亡点查询）
                if ps and (_min_lvl(party) or glv) < 24:
                    try:
                        # P625 重开：阈值改成 ≥2 人次 / 120 分钟（与 P600 的 ≥2 人次判据一致，原 ≥3 要死 3 人才挡，
                        # 22:35 选回 Basher 点时窗口内只有 1 人次）；再加 ≥3 人次 / 6 小时的长窗口（120 分钟窗口过期后又选回同一点）
                        # P841：按死者去重 + 不计溺水 / 水中死亡（同一人在水里连死两次挡掉了 Wetlands 唯一能打的 Mosshide 点）
                        _kw841 = dict(distinct=True, skip_water=True)
                        _hot = [q for q in ps if _recent_deaths_near(q[0], q[1], 7200, 200, **_kw841) >= 2
                                or _recent_deaths_near(q[0], q[1], 21600, 200, **_kw841) >= 3
                                # P696：加 48 小时长窗口（Blackrock Renegade 点 48 小时死 10 人次，最近一次 10 小时前，6 小时窗口漏掉）
                                or _recent_deaths_near(q[0], q[1], 172800, 200, **_kw841) >= 5
                                or _recent_deaths_near(q[0], q[1], 172800, 120, **_kw841) >= 3]
                        try:
                            _rel841 = [q for q in ps if q not in _hot and _recent_deaths_near(q[0], q[1], 7200, 200) >= 2]
                            if _rel841:
                                log_every(m.a, f"p841:{n}", 300, f"[P841] 刷 {n} 的点 {len(_rel841)} 个：200 码内 120 分钟 ≥2 次死亡但是同一人 / 溺水，不算死亡圈，保留")
                        except Exception:   # noqa: BLE001
                            pass
                        if _hot:
                            log_every(m.a, f"p625:{n}", 300, f"[P625] 刷 {n} 的点 {[round(_hot[0][0]), round(_hot[0][1])]} "
                                      f"200 码内 120 分钟 ≥2 / 6 小时 ≥3 / 48 小时 ≥5（120 码 ≥3）人次死亡，不选这 {len(_hot)} 个点")
                            ps = [q for q in ps if q not in _hot]
                            if not ps:
                                _rej607.setdefault(n, "P625 死亡点")
                    except Exception as _ex:   # noqa: BLE001
                        log_every(m.a, "p625err", 600, f"[P625] 判断出错：{repr(_ex)[:100]}")
                # P638：营地圈 30 分钟 ≥2 人次死亡触发撤退后，该圈 250 码内的刷怪点 6 小时不选
                try:
                    _cool638 = [c for c in party.__dict__.get("_p638_cool", []) if c[2] > time.time()]
                    if _cool638 and ps:
                        _n638 = len(ps)
                        ps = [q for q in ps if not any(dist(q, c[:2]) <= c[3] for c in _cool638)]
                        if len(ps) < _n638:
                            log_every(m.a, f"p638spot:{n}", 300, f"[P638] 刷 {n} 的点有 {_n638 - len(ps)} 个在冷却圈内，不选")
                        if not ps:
                            _rej607.setdefault(n, "P638 冷却圈")
                except Exception as _ex:   # noqa: BLE001
                    log_every(m.a, "p638err", 600, f"[P638] 选点过滤出错：{repr(_ex)[:100]}")
                if ps:
                    try:
                        ps = _sparse(n, ps)
                        if not ps:
                            _rej607.setdefault(n, "密集点/死亡热点/营地")
                    except Exception:   # noqa: BLE001
                        pass
                if ps:
                    out.append((n, ps))
            return out
        known = spots(glv - 1, glv + 2, lambda q: dist(q, m.pos) < GRIND_TRIP
                      or dist(q, party.anchor) < ZONE_RADIUS)
        if crowd_rej:
            # P125 第 2 条：记下刚跳过的密集点，DENSE_KEEP_S 内集火选怪 / 走近都排除这附近的怪
            _now = time.time()
            ds = [d for d in party.__dict__.get("_dense_spots", []) if _now - d[2] < DENSE_KEEP_S]
            for q, c in crowd_rej.values():
                if not any(dist(q, d) < 5 for d in ds):
                    ds.append((q[0], q[1], _now))
            party._dense_spots = ds[-40:]
            log_every(m.a, "grindcrowd", 300, "[选点] 无任务刷怪跳过密集点：" + "，".join(
                f"{n} {[round(v) for v in q[:2]]} {CROWD_R} 码内 {c} 只" for n, (q, c) in list(crowd_rej.items())[:4])
                + f"（{'没有治疗' if crowd_lim == 1 else '有治疗'}上限 {crowd_lim}）")
        if not known and low:
            return hunt(m, party, T.pick_target(low, ents, m.pos))
        known = known or spots(glv - 2, glv + 1, lambda q: dist(q, party.anchor) < ZONE_RADIUS)
        if not known:
            # P607 重做（上次只加诊断和 P457 计数，47 次命中仍 15–17 分钟/小时无目标）：world 点滤光后用 DB 刷新点再选一遍
            try:
                known = spots(glv - 1, glv + 2, lambda q: dist(q, m.pos) < GRIND_TRIP
                              or dist(q, party.anchor) < ZONE_RADIUS, use_db=True)
                if known:
                    log_every(m.a, "p607db", 300, f"[P607] world 的点都被滤掉，改用 DB 刷新点：{'/'.join(k[0] for k in known[:4])}")
            except Exception as _ex:   # noqa: BLE001
                log_every(m.a, "p607err", 600, f"[P607] DB 刷新点兜底出错：{repr(_ex)[:100]}")
        if not known:
            # P839：同级窗口 600 码内全空时，试低 2–4 级的点（Thelsamar 南的 Young Threshadon 19–20 级），不去 2500 码远点过卡点
            try:
                _near839 = lambda q: dist(q, m.pos) < GRIND_TRIP   # noqa: E731
                known = spots(glv - 4, glv - 2, _near839) or spots(glv - 4, glv - 2, _near839, use_db=True)
                # 09:42–09:43 Young Threshadon 点在湖里，Linyeshthree / Linyeshfive 溺水死亡；水中刷新的怪不进低级兜底（Young Threshadon 写死），
                # 冷却过的怪名 30 分钟内整种不选（原来只按 200 码聚类，换到同一片湖的另一个点就绕过了冷却）
                _cn839 = {c[3] for c in party.__dict__.get("_p839_cool", []) if c[2] > time.time() and len(c) > 3}
                known = [(n, ps) for n, ps in known if n not in _cn839 and n not in P839_WATER_MOBS]
                if known:
                    log_every(m.a, "p839low", 300, f"[P839] 同级点 {GRIND_TRIP} 码内全被滤掉，改刷低 2–4 级的怪：{'/'.join(k[0] for k in known[:4])}")
            except Exception as _ex:   # noqa: BLE001
                log_every(m.a, "p839err", 600, f"[P839] 低级点兜底出错：{repr(_ex)[:100]}")
        if not known:
            # P752：600/450 圈和 DB 兜底都空时，放宽到 P752_FAR_R 码找更远的同级点（其余过滤照旧），能飞就飞过去再走近；
            # 选中后清 P214 的「全队探索」计数，不让 P214 把整队赶去路线点
            try:
                _far752 = lambda q: dist(q, m.pos) < P752_FAR_R   # noqa: E731
                _c752 = spots(glv - 1, glv + 2, _far752) or spots(glv - 1, glv + 2, _far752, use_db=True)
                _c752 = [(n, [q for q in ps if not _p752_bad_route(m, party, q, glv)]) for n, ps in _c752]
                _c752 = [(n, ps) for n, ps in _c752 if ps]
                if _c752:
                    known = _c752
                    party._p214_hist = []
                    log_every(m.a, "p752", 300, f"[P752] {GRIND_TRIP} 码内没有可选点，放宽到 {P752_FAR_R} 码："
                              f"{'/'.join(k[0] for k in known[:4])}（最近 {round(min(dist(m.pos, p) for _n, _ps in known for p in _ps))} 码）")
            except Exception as _ex:   # noqa: BLE001
                log_every(m.a, "p752err", 600, f"[P752] 远点兜底出错：{repr(_ex)[:100]}")
        known = _p945_filter(m, party, known)   # P945：兜底选点加距离上限 + 水域死亡点过滤；滤光后走下面 P607 的换区
        if not known:   # P607：选点全被滤掉时留一行诊断（每 60 秒），写明每种怪被哪一步拒
            # P689：在主城里每轮都没有可选点（出城由 leave_capital 处理），诊断降到 10 分钟一条
            log_every(m.a, "p607diag", 600 if in_capital(m) else 60, f"[P607] 无任务刷怪：没有可选点，逐种怪被拒原因 "
                      f"{dict(list(_rej607.items())[:8])}，密集点拒绝 "
                      f"{ {k: v[1] for k, v in list(crowd_rej.items())[:5]} }，10 分钟不选点 {len(bad)} 个")
            # P664 c)：同片 400 码 60 分钟 ≥4 人次死亡且没有圈外可选点 → 全队回城 30 分钟只做城内事务；到期再试一次，再死继续留城
            try:
                if _p664_hold(m, party):
                    return
            except Exception as _ex:   # noqa: BLE001
                log_every(m.a, "p664err", 600, f"[P664] 留城判断出错：{repr(_ex)[:100]}")
            # P607：连续 3 分钟没有可选点，不再每轮落到「全队探索」：按落空走 region_fallback 换区（每 60 秒最多一次）
            try:
                _t0 = party.__dict__.get("_p607_nok") or time.time()
                party._p607_nok = _t0
                if time.time() - _t0 >= 180 and time.time() - getattr(party, "_p607_rf", 0) >= 60:
                    party._p607_rf = time.time()
                    log(m.a, f"[P607] 连续 {round((time.time() - _t0) / 60)} 分钟没有可选刷怪点，按整片落空处理，换区")
                    if region_fallback(m, party, m.pos[0], m.pos[1], glv):
                        party._p607_nok = None
                        return
            except Exception as _ex:   # noqa: BLE001
                log_every(m.a, "p607err", 600, f"[P607] 出错：{repr(_ex)[:100]}")
        else:
            party._p607_nok = None
        if known:
            # P125 重开第 2 条：18:06:30 跳过 Tunnel Rat Kobold / Forager 密集点后又选了同一片的 Tunnel Rat Vermin。
            # crowd_rej 只按同一种怪算，这里不分怪名去掉跳过的密集点 DENSE_EXCL_R 码内的点
            _dn = time.time()
            _ds = [d for d in party.__dict__.get("_dense_spots", []) if _dn - d[2] < DENSE_KEEP_S]
            if _ds:
                _k2 = [(n, [q for q in ps if not any(dist(q, d) <= DENSE_EXCL_R for d in _ds)]) for n, ps in known]
                _k2 = [(n, ps) for n, ps in _k2 if ps]
                if len(_k2) < len(known):
                    log_every(m.a, "grinddense", 300, "[选点] 无任务刷怪排除密集点旁的怪："
                              + "，".join(n for n, _ in known if n not in {k for k, _ in _k2})[:200])
                known = _k2
        if known:
            name, pts = min(known, key=lambda k: min(dist(m.pos, p) for p in k[1]))
            p = min(pts, key=lambda q: dist(m.pos, q))
            if dist(m.pos, p) > GRIND_TRIP:
                # P110 第 2 条：14:37 「全队去刷 Stonesplinter Trogg（1486 码）」时法师在 1400 码外，战士一个人走过去被打死
                strag = [f.name for f in party.followers if f.st.get("pos")
                         and dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 100]
                try:     # P807：[等人] 已 expired 后队长继续行动，却在这里无限期「先等全队到齐」（22:07–22:19 反复等 12 分钟）。
                    # 离队长 >600 码的人已在走追队飞行 / P530 放行流程，不再拦出发；其余人和 [等人] / P468 / P642 共用 P693 累计计时，满上限不再等
                    _far807 = [f for f in party.followers if f.st.get("pos") and f.name in strag
                               and dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > P807_FETCH_D]
                    if _far807:
                        strag = [n for n in strag if n not in {f.name for f in _far807}]
                        log_every(m.a, "p807gw1", 120, f"[P807] 出发前集合不等 >{P807_FETCH_D} 码外的 {'/'.join(f.name for f in _far807)}（他们走追队飞行 / P530 放行），队长照常出发去刷 {name}")
                    if strag and _p693_depart_expired(m, party, "出发前集合"):
                        log_every(m.a, "p807gw2", 120, f"[P807] 出发前集合已和 [等人] 共用累计满 {P693_DEPART_MAX} 秒，不再等 {'/'.join(strag)}，去刷 {name}")
                        strag = []
                except Exception as _ex807:   # noqa: BLE001
                    log_every(m.a, "p807gwerr", 600, f"[P807] 出发前集合等待判断出错：{repr(_ex807)[:100]}")
                if strag:
                    log_every(m.a, f"grindwait:{name}", 120, f"去刷 {name} 要走 {round(dist(m.pos, p))} 码，"
                              f"{'/'.join(strag)} 离队长超过 100 码，先等全队到齐再出发")
                    time.sleep(2)
                    return
                try:   # P752：远点先看能不能坐飞行点过去（maybe_fly 自带省路程判断），落地后下一轮再走近
                    if maybe_fly(m, party, p):
                        log_every(m.a, "p752fly", 120, f"[P752] 去刷 {name}（{round(dist(m.pos, p))} 码）先飞行")
                        return
                except Exception as _ex:   # noqa: BLE001
                    log_every(m.a, "p752err", 600, f"[P752] 飞行判断出错：{repr(_ex)[:100]}")
            if dist(m.pos, p) > 30:
                # P457：路线穿过 WET_NOGO 框（18:28:01 绕行路线仍穿框）就把这个点记 10 分钟不可选，下一轮换点
                try:
                    if _route_through_wet(m, p):
                        bad[(round(p[0]), round(p[1]))] = time.time() + 600
                        log_every(m.a, f"p457:{name}", 300, f"[P457] 去刷 {name} {[round(p[0]), round(p[1])]} 的路线穿过 Lake Everstill 框（WET_NOGO），这个点 10 分钟不选")
                        # P607：3 分钟内 ≥3 次选点被挡，不再只 sleep 1 秒，按落空走 region_fallback 换区
                        _h607 = [t for t in party.__dict__.get("_p607_hist", []) if time.time() - t < 180]
                        _h607.append(time.time())
                        party._p607_hist = _h607
                        if len(_h607) >= 3:
                            party._p607_hist = []
                            log(m.a, f"[P607] 3 分钟内 {len(_h607)} 次选点被 P457 挡，按落空处理，换区")
                            if region_fallback(m, party, p[0], p[1], glv):
                                return
                            party.grind_center = None
                            party.explore_r = 60
                        time.sleep(1)
                        return
                except Exception as _ex:   # noqa: BLE001
                    log_every(m.a, "p607err", 600, f"[P607] 出错：{repr(_ex)[:100]}")
                # P643：22:51 / 23:05 两次去刷 Dire Condor 都沿湖西岸走，14 分钟队长死 2 次；原来只有个人事务行程查 _p590_route_risk，
                # 这里选点后也查「队长 → 点」路线 150 码内 2 小时死亡点 / 高级怪，险就这个点 30 分钟不选，下一轮换点（全丢才落到原地刷 / 换区）
                try:
                    _hz643 = party._p590_route_risk(name, p)
                    if _hz643:
                        bad[(round(p[0]), round(p[1]))] = time.time() + 1800
                        log_every(m.a, f"p643:{name}", 120, f"[P643] 去刷 {name} {[round(p[0]), round(p[1])]} 的路线{_hz643}，这个点 30 分钟不选，换点")
                        time.sleep(1)
                        return
                except Exception as _ex:   # noqa: BLE001
                    log_every(m.a, "p643err", 600, f"[P643] 选点路线检查出错：{repr(_ex)[:100]}")
                log_every(m.a, f"grind:{name}", 60, f"无任务，全队去刷 {name}（{round(dist(m.pos, p))} 码，{[round(p[0]), round(p[1])]}）")
                party.grind_center = None
                _t643 = time.time()
                _pos839 = m.pos
                _p642_walk(m, party, p)    # P642：长途分段走，队员落后 >300 码就等（原来一个 goto 走 150 秒不回头看）
                # P839：这趟没走动（绕行全否决 / goto 走不出去）累计 3 次，这个目标（200 码聚类）冷却 30 分钟；走动 ≥30 码清零
                try:
                    m.status()
                    _k839 = (name, round(p[0] / 200), round(p[1] / 200))
                    _f839 = party.__dict__.setdefault("_p839_fail", {})
                    if dist(_pos839, m.pos) < 30:
                        # 11:05–11:23 队长卡在 (-4718,-2432,z430) 山坡，每个目标 3 次失败后换下一个，8 个目标轮着试，18 分钟 0 战斗：
                        # 同一位置（60 码内）10 分钟内累计 ≥6 次没走动（不分目标），调 unstuck 脱离卡点，每 2 分钟最多一次
                        _h839 = [h for h in party.__dict__.get("_p839_pos", []) if time.time() - h[2] < 600
                                 and dist(h[:2], m.pos) < 60] + [(m.pos[0], m.pos[1], time.time())]
                        party._p839_pos = _h839[-20:]
                        if len(_h839) >= 6 and time.time() - getattr(party, "_p839_us", 0) > 120:
                            party._p839_us = time.time()
                            party._p839_pos = []
                            _r839 = m.a.call("unstuck")
                            log(m.a, f"[P839] 同一位置 {[round(m.pos[0]), round(m.pos[1])]} 10 分钟内 {len(_h839)} 次没走动（换了多个目标），调 unstuck：{str(_r839)[:100]}")
                        _f839[_k839] = _f839.get(_k839, 0) + 1
                        if _f839[_k839] >= 3:
                            _f839[_k839] = 0
                            party._p839_cool = [c for c in party.__dict__.get("_p839_cool", []) if c[2] > time.time()] \
                                + [(p[0], p[1], time.time() + 1800, name)]
                            party.grind_center = None
                            log(m.a, f"[P839] 目标 {name} {[round(p[0]), round(p[1])]} 连续失败 3 次，冷却 30 分钟，换别的刷怪点")
                    else:
                        _f839[_k839] = 0
                except Exception as _ex:   # noqa: BLE001
                    log_every(m.a, "p839err2", 600, f"[P839] 失败计数出错：{repr(_ex)[:100]}")
                # P643：P556 / P510 拒绝一段（记 party._trip_abort）后原来没换目标，40 秒后继续走到岸边；这里把该点 30 分钟不选
                try:
                    _ab643 = getattr(party, "_trip_abort", None)
                    if _ab643 and _ab643[0] >= _t643:
                        bad[(round(p[0]), round(p[1]))] = time.time() + 1800
                        party.grind_center = None
                        log_every(m.a, f"p643ab:{name}", 60, f"[P643] 去刷 {name} 的路上被拒绝一段（{_ab643[1]}），这个点 30 分钟不选，换目标")
                except Exception as _ex:   # noqa: BLE001
                    log_every(m.a, "p643err2", 600, f"[P643] 拒绝后换目标出错：{repr(_ex)[:100]}")
                return
            # P86：60 码外有同级怪（被 PULL_MAX 过滤掉）就走近，不算这个点落空
            if _approach_far(m, party, raw_ents, ents,
                             lambda e: glv - 1 <= (e.get("level") or 0) <= min(glv + 2, glv + getattr(
                                 RC.book(party), "MOB_LEVEL_ABOVE", 2)), name):
                return
            # P86 重开第 1 条：01:22:58 / 01:23:18 诊断里「符合的怪 1 只（37 码）、过滤后 2」还判没有怪——
            # 有需求任务时 good 只有一半概率被打（上面的 random），这里到了刷怪点就一定打，不判落空
            if good:
                log(m.a, f"{name} 刷怪点附近有 {len(good)} 只同级怪，直接打")
                return hunt(m, party, T.pick_target(good, ents, m.pos))
            # P21：到了已知刷怪点，60 码内却没有合适的怪：这个点 10 分钟不来，在它附近探索
            bad[(round(p[0]), round(p[1]))] = time.time() + 600
            party.grind_center = (p[0], p[1], p[2] if len(p) > 2 and p[2] is not None else m.pos[2])
            log(m.a, f"{name} 刷怪点 {[round(v) for v in p[:2]]} 没有怪，10 分钟内换别的点，先在附近找")
            # P24：同一片 100 码内 10 分钟里落空 2 个点 → 整片 10 分钟不来（这些点共享同一批怪），
            # 下一个点从 150 码外选，也不在这片探索
            now = time.time()
            miss = [q for q in party.__dict__.get("_spot_miss", []) if now - q[2] < 600]
            miss.append((p[0], p[1], now))
            party._spot_miss = miss
            near_miss = [q for q in miss if dist(q, p) < 100]
            if len(near_miss) >= 2:
                cx = sum(q[0] for q in near_miss) / len(near_miss)
                cy = sum(q[1] for q in near_miss) / len(near_miss)
                party._bad_areas = areas + [(cx, cy, now + 600)]
                party._spot_miss = [q for q in miss if dist(q, (cx, cy)) >= 100]
                party.grind_center = None
                party.explore_r = 60
                log(m.a, f"附近 {len(near_miss)} 个刷怪点都没怪，整片区域 ({round(cx)}, {round(cy)}) "
                         f"10 分钟内不来，去 {AREA_AVOID} 码外的同级点")
                region_fallback(m, party, cx, cy, glv)
                return
    elif low and random.random() < 0.5:
        return hunt(m, party, T.pick_target(low, ents, m.pos))
    ra = party.route_area
    if ra and ra.get("x") is not None:
        # P499：搜索中心落在 WET_NOGO 湖框、focus 任务目标在湖底、或 80 码内 ≥2 个近期死亡点：清 route_area，改走下面的刷怪兜底
        _p499 = None
        try:
            if T.in_wet_water(m.map, (ra["x"], ra["y"], ra["z"]) if ra.get("z") is not None else (ra["x"], ra["y"])):   # P579
                _p499 = "目标区在湖框内"
            elif qid and _quest_underwater(m, qid):
                _p499 = "任务目标在湖底"
            else:
                _h499 = sum(1 for d in _danger0.death_spots(m.map) if dist(d, (ra["x"], ra["y"])) <= 80)
                if _h499 >= 2:
                    _p499 = f"目标区 80 码内有 {_h499} 个近期死亡点"
        except Exception:   # noqa: BLE001
            _p499 = None
        if _p499:
            party.route_area = None
            ra = None
            log_every(m.a, "p499", 600, f"[P499] 不在目标区域内搜索：{_p499}，改刷同级怪")
    if ra and ra.get("x") is not None:
        x, y, z = explore_point((ra["x"], ra["y"], ra.get("z") or m.pos[2]), ra.get("radius") or 60)
        log(m.a, f"在目标区域内搜索 ({round(x)}, {round(y)})")
        goto(m.a, x, y, z, tol=8, timeout=60)
        return
    gc = getattr(party, "grind_center", None)               # P21：刷怪点落空时在那附近探索
    if gc and party.explore_r >= 120:
        # P24：探索半径到上限还没找到怪：这片放弃 10 分钟，换回 anchor 附近探索
        party._bad_areas = party.__dict__.get("_bad_areas", []) + [(gc[0], gc[1], time.time() + 600)]
        party.grind_center = gc = None
        party.explore_r = 60
        log(m.a, "原刷怪区域探索到 120 码仍没有怪，这片 10 分钟内不再来，回 anchor 附近探索")
    if in_capital(m) and leave_capital(m, party, glv):      # P61：主城里没有怪，不在城里探索
        return
    _stuck_area(party)
    try:                                                    # P668：留城计时中 / 满足留城条件时，兜底探索也不出门（原来只有「没有可选点」分支查）
        if _p664_hold(m, party):
            return
    except Exception as _ex:   # noqa: BLE001
        log_every(m.a, "p664err", 600, f"[P664] 留城判断出错：{repr(_ex)[:100]}")
    areas = [a for a in party.__dict__.get("_bad_areas", []) if a[2] > time.time()]
    _ok = False
    _wet = 0
    _dead = 0                                               # P645
    for _try in range(6):                                   # P61 第 2 条：避开卡过的地方
        x, y, z = explore_point(gc if gc and dist(gc, m.pos) < GRIND_TRIP else party.anchor, party.explore_r)
        if _gave_up((x, y)):      # P750：30 码内 15 分钟已 ≥3 次 path unreachable 的点不选（goto 必然放弃，原来每秒换相邻点再选）
            log_every(m.a, "p750", 120, f"[P750] 探索点 ({round(x)}, {round(y)}) 30 码内 15 分钟 ≥{_lib.UNREACH_N} 次 path unreachable，重选")
            continue
        if not _through_stuck(m.pos, (x, y)) and not any(dist((x, y), (a[0], a[1])) < _area_r(a) for a in areas):
            _ok = True
            # 用户 2026-11-25 17:24：「全队探索」选的 (-9352,-2592) → (-9257,-2442) 都在 Redridge 湖框里，
            # 全队下水被 Murloc 围死 5 人次。探索点（以及每次只走 60 码的中间点）落在湖框里就重选
            _hx, _hy = x, y
            if dist(m.pos, (x, y)) > 60:
                _f = 60 / dist(m.pos, (x, y))
                _hx, _hy = m.pos[0] + (x - m.pos[0]) * _f, m.pos[1] + (y - m.pos[1]) * _f
            if T.in_wet_nogo(m.map, (x, y)) or T.in_wet_nogo(m.map, (_hx, _hy)):
                _ok = False
                _wet += 1
                continue
            if not _explore_dry_ok(m, (x, y, z)):           # P387：探索点在水里（走不到）就重选
                _ok = False
                _wet += 1
                continue
            # P645：探索点在死亡聚集圈（与 P625 同一判断：200 码内 120 分钟 ≥2 人次或 6 小时 ≥3 人次）内就重选；
            # 原来只有 spots() 查，「全队探索」兜底把 P625/P638 拦掉的 (-8950,-2250) 圈又走回去
            try:
                _kw841 = dict(distinct=True, skip_water=True)    # P841：与 P625 同一判断，按人去重、不计水中死亡
                if (_min_lvl(party) or glv) < 24 and (_recent_deaths_near(x, y, 7200, 200, **_kw841) >= 2
                                                      or _recent_deaths_near(x, y, 21600, 200, **_kw841) >= 3
                                                      or _recent_deaths_near(x, y, 172800, 200, **_kw841) >= 5     # P696：48 小时长窗口
                                                      or _recent_deaths_near(x, y, 172800, 120, **_kw841) >= 3):
                    _ok = False
                    _dead += 1
                    log_every(m.a, "p645", 300, f"[P645] 探索点 ({round(x)}, {round(y)}) 在死亡聚集圈内（200 码 120 分钟 ≥2 人次），重选")
                    continue
            except Exception as _ex:   # noqa: BLE001
                log_every(m.a, "p645err", 600, f"[P645] 探索点死亡圈判断出错：{repr(_ex)[:100]}")
            # P648：探索点（或 60 码中间点）落在静态 CAMP_ZONES / P649 动态圈内也重选（原来只查死亡聚集，
            # 队伍在 Blackrock 营圈里「全队探索」20 分钟、14 次 12 次在圈内）
            try:
                if _in_camp_zone(m.map, (x, y, z)) or _in_camp_zone(m.map, (_hx, _hy)):
                    _ok = False
                    _dead += 1
                    log_every(m.a, "p648", 300, f"[P648] 探索点 ({round(x)}, {round(y)}) 在营地危险圈内，重选")
                    continue
            except Exception as _ex:   # noqa: BLE001
                log_every(m.a, "p648err", 600, f"[P648] 探索点营地圈判断出错：{repr(_ex)[:100]}")
            break
    if not _ok and not _dead:                               # P645：6 次都被卡点/坏区拒掉时上面的圈检查被跳过，最后一个点仍要查，落圈内就按 _dead 处理（不 goto）
        try:
            if (_in_camp_zone(m.map, (x, y, z))
                    or ((_min_lvl(party) or glv) < 24 and (_recent_deaths_near(x, y, 7200, 200, distinct=True, skip_water=True) >= 2    # P841
                                                           or _recent_deaths_near(x, y, 21600, 200, distinct=True, skip_water=True) >= 3))):
                _dead += 1
                log_every(m.a, "p645b", 300, f"[P645] 6 次选点都被卡点/坏区拒，最后一个点 ({round(x)}, {round(y)}) 在营地/死亡圈内，不探索")
        except Exception as _ex:   # noqa: BLE001
            log_every(m.a, "p645err", 600, f"[P645] 兜底点圈判断出错：{repr(_ex)[:100]}")
    if not _ok and _wet >= 3 and _explore_dry_fallback(m):   # P387：6 次选点里 ≥3 次落水
        return
    if not _ok and _stuck_escape(m, party, glv):            # P95 第 2 条
        return
    if not _ok and _dead:                                   # P645：6 次选点最后一个仍落死亡圈：不探索，走回旱地点或原地不动
        try:                                                # P664 a)：兜底探索点全在圈内：改回城内待命（不再原地站在圈边）
            _h = party.home
            log_every(m.a, "p664a", 300, f"[P664] 兜底探索点在 CAMP/冻结/死亡圈内（{_dead} 次），改留城")
            if _dead >= 3 and time.time() >= getattr(party, "_p664_until", 0):    # P668 b)：6 次里 ≥3 次落圈内，启动留城计时（原来每轮重选，不留城）
                party._p664_until = time.time() + 1800
                log(m.a, f"[P668] 探索 6 次有 {_dead} 次落在圈内、{_wet} 次落水，没有圈外可探索的点，全队留城 30 分钟")
            if _h and dist(m.pos, _h) > 60:
                goto(m.a, _h[0], _h[1], _h[2] if len(_h) > 2 else m.pos[2], tol=30, timeout=120)
                return
        except Exception as _ex:   # noqa: BLE001
            log_every(m.a, "p664err2", 600, f"[P664] 留城出错：{repr(_ex)[:100]}")
        if not _explore_dry_fallback(m):
            log_every(m.a, "p645stay", 300, f"[P645] 6 次探索选点有 {_dead} 次落死亡圈，这次不探索")
        return
    if not _ok and _wet:
        log_every(m.a, "explore_wet", 300, "[探索] 6 次选点都落在 Redridge 湖框里，这次不探索（不下水）")
        return
    # P214：19:47–20:04 focus 为空 + 补落后任务够不着时「全队探索」17 次，队伍在 Elwynn 刷 5 级灰怪，经验 0 持续约 3 小时，
    # 路线（Westfall 步骤）一直没有带队伍出发。10 分钟内「全队探索」≥5 次、路线当前步骤（或往后 12 步内第一个有位置的步骤）
    # 离队伍 >800 码：直接赶过去（能炉石 / 飞行就用），把 anchor 挪到那里
    try:
        _eh = [t for t in party.__dict__.get("_p214_hist", []) if time.time() - t < 600]
        _eh.append(time.time())
        party._p214_hist = _eh
        if len(_eh) >= 5 and time.time() - getattr(party, "_p214_t", 0) > 900:
            _ri, _rs = R.current(party)
            _rp = None
            if _rs is not None:
                _ss = R.steps(party)
                for _j in range(_ri, min(_ri + 12, len(_ss))):
                    _rp = R.at(_ss[_j])
                    if _rp is not None:
                        break
            if _rp is not None and dist(m.pos, _rp) > 800:
                party._p214_t = time.time()
                party._p214_hist = []
                log(m.a, f"[P214] 10 分钟「全队探索」{len(_eh)} 次没有进展，路线位置 {[round(_rp[0]), round(_rp[1])]} "
                         f"离队伍 {round(dist(m.pos, _rp))} 码，整队赶过去")
                party.anchor = (_rp[0], _rp[1], _rp[2] or m.pos[2])
                party.explore_r = 60
                party.grind_center = None
                if not maybe_hearth(m, party, _rp):
                    # P748：目的地在地铁另一侧（Menethil 在 IF 侧）而地铁放行不了（或冷却中），陆路要穿 Burning Steppes / Searing Gorge
                    # （59 级区），不发长途陆路赶路，回本地刷怪
                    import tram as _tram
                    _sa, _sb = _tram.side(m.pos), _tram.side(_rp)
                    if _sa and _sb and _sa != _sb and (not _tram.allowed(party, m.pos, _rp)
                                                       or time.time() < getattr(party, "_tram_park", 0)):
                        log(m.a, f"[P748] [P214] 过不去，不赶：目的地在{_sb}侧、队伍在{_sa}侧，地铁不可用，陆路要穿高等级区")
                        return
                    goto(m.a, _rp[0], _rp[1], _rp[2] or m.pos[2], tol=15, timeout=300)
                return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p214err", 600, f"[P214] 判断出错：{repr(ex)[:100]}")
    party.explore_r = min(party.explore_r + 15, 120)        # 探索半径最大 120 码
    hop = dist(m.pos, (x, y))
    if hop > 60:                                            # 每次只走一小段，等队员跟上
        f = 60 / hop
        x, y = m.pos[0] + (x - m.pos[0]) * f, m.pos[1] + (y - m.pos[1]) * f
    try:                                                    # P668 c)：最终要 goto 的点（含缩短后的中间点）再过一次营地 / 冻结圈
        if _in_camp_zone(m.map, (x, y, z)):
            log_every(m.a, "p668c", 300, f"[P668] 全队探索的最终目标点 ({round(x)}, {round(y)}) 在营地/冻结圈内，不 goto，回据点待命")
            _h = party.home
            if _h and dist(m.pos, _h) > 60:
                goto(m.a, _h[0], _h[1], _h[2] if len(_h) > 2 else m.pos[2], tol=30, timeout=120)
            else:
                time.sleep(2)
            return
    except Exception as _ex:   # noqa: BLE001
        log_every(m.a, "p668err", 600, f"[P668] 最终点圈判断出错：{repr(_ex)[:100]}")
    log(m.a, f"全队探索 ({round(x)}, {round(y)}) 半径 {party.explore_r}")
    goto(m.a, x, y, z, tol=8, timeout=60)


def low_level_mode(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.low_level_mode(*a, **k)


def wait_engaged(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.wait_engaged(*a, **k)


PULL_MAX = 60        # P80 重开第 2 条：没人在战斗时，只主动开这么远以内的怪（00:33–00:35 开了 48–95 码外的怪）


def _tapped_by_other(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._tapped_by_other(*a, **k)


def _safe_pull_ents(m, party, ents):  # noqa: F811
    _ours = _our_names()
    _tap = [e for e in ents if attackable(e) and _tapped_by_other(e, ents, _ours)]
    if _tap:
        _ids = {e.get("id") for e in _tap}
        _att = {a.get("id") for x in party.members for a in x.st.get("attacker_details") or []}
        _ids -= _att                                  # 正在打我们的怪照常还手
        if _ids:
            log_every(m.a, "tapskip", 120, "[别人的怪] 不打别的玩家正在打的 "
                      + "、".join(f"{e.get('name')}（{(e.get('target') or {}).get('name')}）" for e in _tap if e.get("id") in _ids)
                      + "，找下一只")
            ents = [e for e in ents if e.get("id") not in _ids]
    # 用户 2026-11-25「查半夜为什么死这么多」：11-24 22:00–11-25 11:00 共 59 次死亡，25 次是在 Lake Everstill 里溺水或被
    # 鱼人 / Lake Thresher 打死（02:45 一次 5 人全溺水）。湖里的刷新点 P456 已经不选，但视野里游进水里的活怪照样被拉，
    # 人追下水。湖框（WET_NOGO）里、低于水面的怪不主动打（正在打我们的照常还手）
    _att2 = {a.get("id") for x in party.members for a in x.st.get("attacker_details") or []}
    _inwet, _surf = getattr(T, "in_wet_nogo", None), globals().get("LAKE_SURFACE_Z", 57.0)
    _wet = [e for e in ents if _inwet and attackable(e) and e.get("id") not in _att2 and len(e.get("pos") or []) >= 3
            and _inwet(m.map, e["pos"]) and (e["pos"][2] or 99) < _wsurf(m.map, e["pos"], _surf) - 1]
    if _wet:
        log_every(m.a, "wetskip", 120, "[水里的怪] 不拉在湖里的 " + "、".join(str(e.get("name")) for e in _wet[:4]))
        _wid = {e.get("id") for e in _wet}
        ents = [e for e in ents if e.get("id") not in _wid]
    return _safe_pull_ents0(m, party, ents)


def _safe_pull_ents0(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._safe_pull_ents0(*a, **k)


APPROACH_MAX = 130   # P86：刷新点判「没找到」前，最远看这么远（look 的实体都在视野内）


def _approach_far(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._approach_far(*a, **k)


# 用户 2026-11-24「继续搜索下一个怪在哪里」：有人在清时只避开这个刷新点附近 80 码、5 分钟，去下一个刷新点找，
# 不再整片 300 码 20 分钟不来（也不再因此把整个任务停 20 分钟）
CONTEST_R = 80           # P92：「有人在清」的一片的半径
CONTEST_PARK = 300       # P92：这片 5 分钟不来
CONTEST_PLAYER_R = 100   # P92：这么近有非本队玩家就算有人在清
CONTEST_CORPSES = 3      # P92：或者附近有这么多只同级尸体（且本队最近 3 分钟没在这打过）


def _our_names():
    s = set()
    for p in _PARTY_OF_LEADER.values():
        s.update(x.name for x in getattr(p, "members", []) or [])
    return s


def _note_contested(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._note_contested(*a, **k)


def _contested(party, q):
    """P92：q 在「有人在清」的某片里。"""
    now = time.time()
    return any(a[2] > now and dist(q, a) < CONTEST_R for a in party.__dict__.get("_contested", []))


HUNT_MAX_NOHEAL = 40     # P98 第 2 条：没有治疗的队伍，主动集火的目标最远这么远
HUNT_MAX_HEAL = 60       # P100 第 3 条：有治疗的队伍，满血没进战斗的目标最远这么远（11:48 集火了 99/82 码外的怪）
HUNT_ADD_R = 15          # 目标这么近内还有没进战斗的敌对怪就先不拉
FAR_GO_R = 120           # 用户 2026-11-21：掉队的人在这么近内（还在跟过来），在场的人打得过就不等
FETCH_POWER = 3.0        # 用户 2026-11-21：队长身边战力到这么多（约 3 个满血队员），整队去接复活的人，不互等
HUNT_AVOID_S = 120       # 不拉的怪多久内不再选
P659_R = 70              # P659：目标 / 刷怪点这么近内有高 P659_GAP 级以上的怪，就不拉 / 不选
P659_GAP = 3
HUNT_DEATH_R = 60        # P98 第 3 条：最近死亡点这么近内的怪不主动拉
FAR_APPROACH_MAX = 3     # P105：同一只怪因距离上限被拒，最多走近这么多次
FAR_BLACKLIST_S = 300    # P105：走近几次还够不着，这么久内不选它
HEARTH_GATHER_D = 300    # P468：全队炉石前有人离炉石的人超过这么远，先集合
HEARTH_GATHER_S = 300    # P468：最多等这么久，超时照样炉石
HEARTH_GATHER_MAX_D = 1000   # P629：离炉石的人超过这么远的落单者不等（等 300 秒也到不了），其余人直接炉石，落单者走 A4 自己飞/炉石
IDLE_HEARTH_S = 900      # P105 第 3 条：这么久没开过一场、需求点也走不到，炉石回据点
IDLE_HEARTH_MIN_D = 600  # P105 第 3 条：离炉石点至少这么远（在另一片区域）才炉石


def _healer_down(party):
    """P130 第 2 条：队里有专职治疗（T.HEALERS，牧师），但他们都是尸体 / 灵魂。"""
    hs = [x for x in party.members if x.cls in T.HEALERS]
    return bool(hs) and all((x.st.get("life") or {}).get("state", "alive") != "alive" for x in hs)


def _no_healer(party):
    # P130 第 2 条：18:19 A 的牧师死后，队长（圣骑，也在 C.HEALS 里）照常「过去帮忙」三次，18:21 死在 Riverpaw 营地。
    # 专职治疗是尸体 / 灵魂时按没有治疗处理（密度上限 1、不过去帮密集点里的人、选怪走无治疗规则）
    return not any(x.cls in C.HEALS for x in party.members) or _healer_down(party)


DENSE_KEEP_S = 900       # P125 第 2 条：选点跳过的密集点记这么久
DENSE_EXCL_R = 40        # P125 第 2 条：离这些密集点这么近的怪不集火、不走近
DEATH_CLUSTER_R = 60     # P154：这么近内近期死亡点 ≥ DEATH_CLUSTER_N 个就算危险路段
DEATH_CLUSTER_N = 2


def _near_dense(m, party, p, view=None):
    """P125：p 在刚被选点跳过的密集点 DENSE_EXCL_R 码内，或 p 自己 CROWD_R 码内的敌对怪超过上限
    （没有治疗 1、有治疗 2，同 P110）时，返回原因字符串；否则返回 None。"""
    now = time.time()
    for d in party.__dict__.get("_dense_spots", []):
        if now - d[2] < DENSE_KEEP_S and dist(p, d) <= DENSE_EXCL_R:
            return f"离跳过的密集点 {[round(d[0]), round(d[1])]} {round(dist(p, d))} 码"
    lim = 1 if _no_healer(party) else 2
    try:
        c = _spot_crowd(m, p, view=view)
    except Exception:   # noqa: BLE001
        return None
    if c > lim:
        return f"{CROWD_R} 码内{'视角锥里' if view else ''} {c} 只，{'没有治疗' if lim == 1 else '有治疗'}上限 {lim}"
    return None


def _line_dense(m, party, a, b, step=40):
    """P126 第 3 条：从 a 到 b 每 step 码查一次 _near_dense，返回 (点, 原因) 或 None。"""
    d = dist(a, b)
    n = max(1, int(d // step))
    for i in range(1, n + 1):
        k = i / n
        p = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] if len(a) > 2 else 0)
        r = _near_dense(m, party, p)
        if not r:
            # P154：路线点 60 码内近期（30 分钟）已有 ≥2 个死亡点（含不同的人）也算危险路段，只用于汇合 / 接人的直线
            try:
                _dn = sum(1 for dd in _danger0.death_spots(m.map) if dist(p, dd) <= DEATH_CLUSTER_R)
            except Exception:   # noqa: BLE001
                _dn = 0
            if _dn >= DEATH_CLUSTER_N:
                r = f"{DEATH_CLUSTER_R} 码内近期有 {_dn} 个死亡点"
        if r:
            return p, r
    return None


_HIGH = {}
LINE_HIGH_R = 30         # P132 第 3 条：沿途这么近的怪比队伍最高等级高 5 级以上就算不安全


# 联盟友好的阵营模板（卫兵、城市居民、守夜人等）：路线危险检查里不算怪
ALLY_FACTIONS = (11, 12, 35, 55, 56, 57, 64, 79, 80, 84, 96, 105, 123, 124, 210, 371, 534, 694, 875, 1078, 1514, 1216)   # P768：1216 = Coldmine Explorer（铁炉堡探险家，NpcFlags 0）


P846_STEP = 150        # P846：路线取样间隔
P846_R = 120           # P846：取样点周围查精英刷新点的半径
P846_N = 3             # P846：半径内 Rank≥1 刷新点 ≥ 这么多算精英簇
P846_SKIP_LV = 27      # P846：队伍最低等级 ≥ 这个不再拦（到期 / 解除条件之一；另一条：30 分钟后重判）
_P846_CACHE = {}
# P907：Wetlands Mosshide 营心（Alpha 27 / Gnawbone 24 精英 / Trapper×6），18:55–19:00 四人死亡；boat 步长途绕行中间点（自南向北）
P907_CAMP = (-3050.0, -1690.0)
P907_R = 160
P907_SKIP_LV = 27
P907_POND = (-3185.0, -1535.0)   # P907 重开：营心西北 200 码的水塘，02:08–02:40 同一点水中 / 溺水死 8 人次（freeze_zones.json 同圈，同到期）
P907_POND_R = 110
P907_UNTIL = time.mktime(time.strptime("2026-12-02 08:00", "%Y-%m-%d %H:%M"))
P907_WAYPOINTS = [(-3330.0, -2150.0), (-3330.0, -1900.0), (-3290.0, -1650.0), (-3290.0, -1480.0), (-3350.0, -1000.0)]


def _line_elite_pack(m, party, a, b, pts=None):
    """P846：a→b 每 P846_STEP 码取样，P846_R 码内有 ≥P846_N 个 Rank 1 精英刷新点（等级 ≥ 队伍最低 −P845_FAR_GAP）
    返回 (点, 原因)，否则 None。起点 100 码内不算；队伍最低 ≥ P846_SKIP_LV 或取不到等级时不拦。
    P923：pts 给了就按这些点查（path_plan 实际路径的取样点），不用直线取样。
    命中后调用方记 30 分钟 skip，到期重判，不是永久封印。"""
    mn = _min_lvl(party)
    if not mn or mn >= P846_SKIP_LV:
        return None
    d = dist(a, b)
    n = max(1, int(d // P846_STEP))
    _smp = list(pts) if pts else [(a[0] + (b[0] - a[0]) * (i / n), a[1] + (b[1] - a[1]) * (i / n)) for i in range(1, n + 1)]
    import sqlite3
    db = None
    try:
        for p in _smp:
            p = tuple(p[:2])
            if dist(p, a) <= 100:
                continue
            if _p901_order_camp(p):      # P901：用户指令 zone_ok 圈（外扩）内的精英营不拦（圣骑士 Bailor's Ore 箱子在 Mo'grosh 营里）
                continue
            key = (m.map, round(p[0] / 10), round(p[1] / 10), mn)
            if key not in _P846_CACHE:
                if db is None:
                    db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
                rows = db.execute(
                    "SELECT c.position_x, c.position_y FROM creature c "
                    "LEFT JOIN (SELECT guid, MIN(entry) AS entry FROM creature_spawn_entry GROUP BY guid) se ON se.guid = c.guid "
                    "JOIN creature_template t ON t.entry = COALESCE(NULLIF(c.id, 0), se.entry) "
                    "WHERE c.map = ? AND t.Rank = 1 AND t.NpcFlags = 0 AND t.MinLevel >= ? "
                    f"AND t.Faction NOT IN ({_FRIENDLY_SQL}) "
                    "AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ?",
                    (m.map, mn - P845_FAR_GAP, p[0] - P846_R, p[0] + P846_R, p[1] - P846_R, p[1] + P846_R)).fetchall()
                _P846_CACHE[key] = sum(1 for x, y in rows if (x - p[0]) ** 2 + (y - p[1]) ** 2 <= P846_R ** 2)
            if _P846_CACHE[key] >= P846_N:
                return p, f"{P846_R} 码内 {_P846_CACHE[key]} 个精英刷新点（队伍最低 {mn} 级）"
    finally:
        if db is not None:
            db.close()
    return None


P923_STEP = 60         # P923：路线取样间隔（path_plan 实际路径，取不到用直线）
P923_UNTIL = time.mktime(time.strptime("2026-12-01 16:00", "%Y-%m-%d %H:%M"))   # P923：路线拦截到期（另一条解除：队伍最低 ≥ P846_SKIP_LV）
P923_OUT_EXTRA = 50    # P923：出圈目标离圈心 > r + 这么多码
P923_TRAIL_NEAR = 150  # P923：离自己这么近内有点的走通轨迹才拿来倒走
_P923_PLAN = {}        # P923：(map, 起点 40 码格, 终点 40 码格) → (时间, 路线点)，缓存 120 秒


def _p923_route_pts(m, dest):
    """P923：m 现在位置 → dest 的 path_plan 实际路线（起点 + 检查点 + 终点）每 P923_STEP 码取一个点；取不到检查点就用直线。"""
    src = tuple(m.pos[:2])
    key = (m.map, round(src[0] / 40), round(src[1] / 40), round(dest[0] / 40), round(dest[1] / 40))
    c = _P923_PLAN.get(key)
    if c and time.time() - c[0] < 120:
        line = c[1]
    else:
        line = None
        try:
            plan = m.a.call("path_plan", x=dest[0], y=dest[1], z=dest[2] if len(dest) > 2 and dest[2] is not None else m.pos[2])
            cps = (plan.get("checkpoints") or []) if isinstance(plan, dict) else []
            cps = [(p["x"], p["y"]) for p in cps if isinstance(p, dict) and p.get("x") is not None]
            if cps:
                line = [src] + cps + [tuple(dest[:2])]
        except Exception:   # noqa: BLE001
            line = None
        if not line:
            line = [src, tuple(dest[:2])]
        if len(_P923_PLAN) > 300:
            _P923_PLAN.clear()
        _P923_PLAN[key] = (time.time(), line)
    out = []
    for a, b in zip(line, line[1:]):
        n = max(1, int(dist(a, b) // P923_STEP))
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
    return out, len(line) > 2


def _p923_route_block(m, party, dest):
    """P923：单人行程每段 goto 前查路线（path_plan 实际路径每 60 码取点，取不到用直线）：点落进营地圈 / 动态圈（_in_camp_zone；
    起点所在的圈不算，让人能走出来；P901 用户指令圈内不拦）或 120 码内 ≥3 个精英刷新点（_line_elite_pack）就返回原因，否则 None。
    20:16 Linyeshfive 单人去 Fiora Longears，直线不过营、实际路线末段全在 Mo'grosh 营里，死在营心。"""
    if m.map != 0 or not dest or time.time() >= P923_UNTIL:
        return None
    mn = _min_lvl(party)
    if mn and mn >= P846_SKIP_LV:
        return None
    src = tuple(m.pos[:2])
    if dist(src, dest) <= 100:
        return None
    pts, real = _p923_route_pts(m, dest)
    src_how = "实际路线" if real else "直线"
    zones = list(CAMP_ZONES) + _p649_zones()
    own = {i for i, (c, r) in enumerate(zones) if dist(src, c) <= r}
    for p in pts:
        if dist(p, src) <= 100 or _p901_order_camp(p):
            continue
        for i, (c, r) in enumerate(zones):
            if i not in own and c not in CAMP_ROUTE_OK and dist(p, c) <= r and _in_camp_zone(m.map, p):
                return f"{src_how}点 {[round(v) for v in p]} 在营地圈 {[round(c[0]), round(c[1])]}（半径 {round(r)}）内"
    el = _line_elite_pack(m, party, src, dest, pts=pts)
    if el:
        return f"{src_how}点 {[round(v) for v in el[0][:2]]} {el[1]}"
    return None


def _p923_zone_at(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p923_zone_at(*a, **k)


def _p923_trail_out(m, c, r):
    """P923：trails.json 里离自己最近（≤P923_TRAIL_NEAR 码）的走通轨迹，从最近点倒着走（往轨迹起点方向），
    到第一个离圈心 > r + P923_OUT_EXTRA 的点为止，返回这段点 [(x, y, z), ...]；倒走出不了圈再试顺走；找不到返回 []。"""
    t = _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "trails.json"), encoding="utf-8"))
    here = tuple(m.pos[:2])
    best = None
    for v in (t.values() if isinstance(t, dict) else t):
        pts = v.get("pts") if isinstance(v, dict) else v
        if isinstance(v, dict) and v.get("map", 0) != m.map:
            continue
        if not isinstance(pts, list) or len(pts) < 2:
            continue
        for i, p in enumerate(pts):
            if isinstance(p, (list, tuple)) and len(p) >= 2:
                d_ = dist(p[:2], here)
                if d_ <= P923_TRAIL_NEAR and (best is None or d_ < best[0]):
                    best = (d_, pts, i)
    if not best:
        return []
    _d, pts, i = best
    for rng in (range(i, -1, -1), range(i, len(pts))):
        seg = []
        for j in rng:
            p = pts[j]
            seg.append((p[0], p[1], p[2] if len(p) > 2 else m.pos[2]))
            if dist(p[:2], c) > r + P923_OUT_EXTRA:
                return seg
    return []


def _p923_exit_camp(m, why):
    """P923 ③：单人行程放弃 / 没走到后人还在营地圈里，先走出圈（先找走通轨迹倒走，没有就沿圈心→自己方向走到 r+60）再回队。
    最多约 120 秒；返回 True = 走了。"""
    zn = _p923_zone_at(m)
    if not zn or (m.st.get("life") or {}).get("state", "alive") != "alive":
        return False
    c, r = zn
    seg = _p923_trail_out(m, c, r)
    t0 = time.time()
    if seg:
        log(m.a, f"[P923] {why}后人在营地圈 {[round(c[0]), round(c[1])]}（半径 {round(r)}）内，"
                 f"先照走通轨迹倒走 {len(seg)} 个点出圈到 {[round(v) for v in seg[-1][:2]]} 再回队")
        for wp in seg:
            if time.time() - t0 > 120 or dist(m.pos, c) > r + P923_OUT_EXTRA:
                break
            if dist(m.pos, wp) <= 6:
                continue
            try:
                goto(m.a, *wp, tol=4, timeout=25, max_legs=1)
            except Exception:   # noqa: BLE001
                pass
            m.status()
    else:
        ang = _math.atan2(m.pos[1] - c[1], m.pos[0] - c[0])
        q = (c[0] + _math.cos(ang) * (r + 60), c[1] + _math.sin(ang) * (r + 60))
        log(m.a, f"[P923] {why}后人在营地圈 {[round(c[0]), round(c[1])]}（半径 {round(r)}）内，附近没有走通轨迹，"
                 f"沿圈心→自己方向走到圈外 {[round(v) for v in q]} 再回队")
        try:
            goto(m.a, q[0], q[1], m.pos[2], tol=15, timeout=90, max_legs=3)
        except Exception:   # noqa: BLE001
            pass
        m.status()
    return True


def _line_high(m, party, a, b, step=60, above=5):
    """P132 第 3 条：a→b 每 step 码查 classic.db，LINE_HIGH_R 码内有 MinLevel ≥ 队伍最高等级 +above 的怪就返回 (点, 原因)。"""
    top = max((x.level or 1) for x in party.members)
    d = dist(a, b)
    n = max(1, int(d // step))
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
    except Exception:   # noqa: BLE001
        return None
    try:
        for i in range(1, n + 1):
            k = i / n
            p = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
            key = (m.map, round(p[0] / 10), round(p[1] / 10))
            if key not in _HIGH:
                rows = db.execute(
                    "SELECT t.Name, t.MinLevel FROM creature c JOIN creature_template t ON t.Entry = c.id "
                    "WHERE c.map = ? AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ? "
                    # 用户 2026-11-22：卫兵（暴风城 11、夜色镇 56 等联盟友好阵营）和商人 / 训练师（NpcFlags≠0）不算危险怪
                    # 用户 2026-11-25「特别是雷霆啤酒」：12:50 去 Grimbooze 交 117、去 Grayson 交 103 都被 Vultros（26 级稀有秃鹫，
                    # Westfall 上空游荡，DB 里一串刷新点）挡掉 2 小时，队伍离开了西部荒野。稀有怪（Rank 2 / 4）不按 DB 点挡整条路线，
                    # 碰上了由 P178 / P190 当场记点、撤退处理
                    # P624：World Trigger（entry 15384，MinLevel 60，faction 114，UnitFlags 不可选 / 免疫玩家）是不可见触发器，
                    # 暴风城银行 / 法师训练师路线被它当 60 级怪拦了 5 次；跳过 触发器（ExtraFlags&128）/ 不可攻击（UnitFlags&2）/
                    # 免疫玩家（&256）/ faction 114 / 名字带 Trigger 的单位
                    f"AND t.Rank NOT IN (2, 4) AND t.NpcFlags = 0 AND t.Faction NOT IN ({','.join(map(str, ALLY_FACTIONS))}) "
                    # P830：Mouth of Kel'Thuzad（16995，faction 127，ScriptName scourge_invasion_mouth）是不攻击的展示 NPC，P716 曾拿它封掉铁炉堡 Gryth 起飞点
                    "AND t.Faction NOT IN (114, 127) AND (t.ExtraFlags & 128) = 0 AND (t.UnitFlags & 258) = 0 AND t.Name NOT LIKE '%Trigger%' "
                    "AND t.ScriptName NOT LIKE 'scourge_invasion%'",
                    (m.map, p[0] - LINE_HIGH_R, p[0] + LINE_HIGH_R, p[1] - LINE_HIGH_R, p[1] + LINE_HIGH_R)).fetchall()
                _HIGH[key] = max((lv or 0 for nm, lv in rows if not _friendly_mob(m.map, nm)), default=0)
            if _HIGH[key] >= top + above:
                return p, f"{LINE_HIGH_R} 码内有 {_HIGH[key]} 级怪（队伍最高 {top} 级）"
    finally:
        db.close()
    return None


WAIT_SAFE_R = 40         # P130 第 1 条：原地等人时，离怪群至少这么远
WAIT_SAFE_CHECK_S = 45
GHOST_AVOID_S = 120      # P135 第 2 条：队长死后这么多秒内，队员别停在他死亡点附近
GHOST_AVOID_R = 80
# P144：23:31–23:33 A 队 5 人次死在 Riverpaw 营地北段 (-10820,1315)，离旧 150 码死亡圈心 156–169 码。
# 营地按刷新范围定成固定危险区（地图 0）：无任务刷怪选点不选区内的点；队长在区内被打时，队员不跨出去「赶过去协助」
P158_WAIT_S = 240        # P158：复活后路线危险时原地等队长来接的最长秒数


def _can_sneak(m):
    """会潜行的盗贼（学了 Stealth）。"""
    try:
        return m.cls == "rogue" and bool(m.spell("Stealth"))
    except Exception:   # noqa: BLE001
        return False


DEATHLOOP_WAIT_S = 300   # P584：[死亡循环] 原地等队长来接的最长秒数（与 P158 / P468 / P493 的 5 分钟一致）


def _p584_dl_expired(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p584_dl_expired(*a, **k)


SNEAK_CHASE_MAX_D = 1000   # P622：潜行汇合（步行）只在离队长这么近内用


def _p654_route_high(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p654_route_high(*a, **k)


def _sneak_chase(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._sneak_chase(*a, **k)
# P157：第二个 Riverpaw 营地 (-9724,1022)，04:28 / 04:59 两死（Gnoll 12 只 + Scout 4 只）；半径 100 不盖住 Murloc Raider 点（距 118 码）
# P163：第三处 Riverpaw 营地 (-9950,600)：06:10–06:15 半径 100 码内 4 死（含队长），半径 120 盖住
# P165：06:59 / 07:12 牧师又死在 (-10141,680) / (-10096,679)，第三营地改成圆心 (-10040,640) 半径 170（盖住两处死亡簇和 Runt 点 (-10012,614)）
RES_CROWD_N = 5          # P169：尸体旁敌对怪 ≥ 这么多只，不在尸体旁复活（耐久够时去灵魂医者）
RES_MARGIN_MIN = 15      # P169：尸体旁有 ≥3 只怪时，警戒圈外余量 < 这么多码也不算安全
# 主会话 2026-11-26 19:55：撤掉 Moonbrook ((-11050, 1500), 150)——队伍已 20–22 级，Moonbrook Defias 15–18 级；
# 用户指令要打 Defias Messenger（142，刷新点 (-11018,1438) 在圈里）、护送 155 到 Moonbrook、进死亡矿井（入口在 Moonbrook）
CAMP_ZONES = [((-10840, 1250), 200), ((-9724, 1022), 100), ((-10040, 640), 170),
              ((-9742, 1193), 70), ((-9910, 1210), 70),
              ((-9900, 520), 130), ((-9290, 665), 70), ((-9470, 330), 100),
              ((-11390, 1790), 110), ((-11160, 1730), 90),
              ((-9182, -2399), 200),
              ((-8720, -2400), 200), ((-9168, -2442), 120),   # 主会话 2026-11-28 00:30（supervisor 第 329 轮 P648 数据补丁）：原 ((-8793,-2479),120) 扩成 Blackrock 营圈，00:07–00:09 圈外 87–265 码 4 人连死；P553：Redridge Summoner 簇（120 码内 26 只 lv20–24），17:11 死于 (-8840,-2500)
              ((-9750, -2230), 150),
              ((-9775, 1810), 80),
              ((-10300, 470), 200),
              ((-9020, -2075), 140), ((-9225, -2900), 120), ((-9595, -2602), 100), ((-9090, -2665), 100)]   # 主会话 2026-11-27 08:31：赤脊山今天四处团灭 / 连死——北边 gnoll 营（06:14–06:18 五人 + 05:45 / 08:29 队长，无任务刷 Redridge Basher 选到营里）、Blackrock 营南（04:33 五人）、湖西南岸（03:44 五人，三人水中）、Greater Tarantula + Dire Condor 簇（08:12 两人）；主会话 2026-11-27 01:27：Duskwood 西缘狼 / 蜘蛛 / 骷髅片，01:15–01:22 无任务刷 Venom Web Spider 时团灭 6 人次（11-26 14:04–14:47 同片也死 9 人次）；主会话 2026-11-26 23:58：撤掉 22:36 加的 Moonbrook 西 (-11115,1485) 圈——用户要求先清掉这个营再进本（dungeon.py CLEAR_SPOTS），圈在会让队友不协助；主会话 2026-11-26 19:27：Westfall 北岸 Locked Chest 旁 Murloc 点，19:12 / 19:22 法师两次被 Murloc Minor Oracle / Netter 打死；主会话 2026-11-25 23:36：赤脊山西 Ribchaser（17 级稀有）+ Redridge Poacher / Mongrel 一带，22:36 队长、23:26 / 23:29 法师三次被围死；P511（主会话 2026-11-25 15:58）：Redridge 湖南岸山坡，今天 08:02 / 08:21 / 10:21 / 15:55 / 16:59 / 17:50 / 17:50 / 17:51 八人次被 Blackrock Outrunner / Grunt 打死；17:56 半径 100 → 200（17:45 刷怪点 (-9082,-2433) 离圈心 106 码，开打后被拖进圈里）；清包 / 交任务路线不算这个圈（CAMP_ROUTE_OK）；16:50 曾缩到 50，16:59 法师死在圆心 54 码处；P432：Westfall 北岸 07:30（Murloc Tidehunter / Oracle 5 死）和 07:47（Defias Knuckleduster / Pathstalker / Renegade Mage 5 死）两处团灭簇，focus 选点避开，103 / 152 的北岸刷新点不选；P220：Elwynn 三处死亡簇（Hogger / Gruff Swiftbite 东侧、Defias Bandit×9 营、Cutpurse 路线）；P217：21:16–21:41 6 人次死在 Riverpaw Gnoll/Scout 簇 (-9740,1195) 和 Harvest Watcher 簇 (-9910,1210)
CAMP_ROUTE_OK = {(-9182, -2399)}   # 这些圈只管刷怪选点 / 协助 / 追队，清包、交任务路线（_route_hazard）不算（湖南岸去湖畔镇的唯一路贴着它）
#     # Riverpaw 营地、Defias 营地、Riverpaw 东营地、Riverpaw 第三营地


_CAMP_OK = globals().get("_CAMP_OK") or {}    # 用户指令 zone_ok：{(x, y): (r, until)}，这些点不算营地危险区


# P649：动态营地圈（新营第一次团灭没有静态圈）。(cx, cy, r, until, 圈内怪最高等级)，由 _p649_scan 登记，6 小时到期
DYN_CAMP_ZONES = globals().get("DYN_CAMP_ZONES") or []


_p664_fz_cache = [0, []]


def _p664_freeze_zones():
    """P664：读 bot/freeze_zones.json（[{"c":[x,y],"r":..,"until":"YYYY-MM-DD HH:MM","why":""}]，主 agent 维护）；
    directive 里写的冻结圈原来代码读不到。并进 _p649_zones，选点 / 协助 / 追队 / 撤退点 / 探索都经 _in_camp_zone 自动过。缓存 20 秒。"""
    try:
        now = time.time()
        if now - _p664_fz_cache[0] < 20:
            return _p664_fz_cache[1]
        _p664_fz_cache[0] = now
        out = []
        _fp = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "freeze_zones.json")
        if _os.path.exists(_fp):
            with open(_fp, encoding="utf-8") as _f:
                for z in _json.load(_f):
                    if time.mktime(time.strptime(z["until"], "%Y-%m-%d %H:%M")) > now:
                        out.append(((float(z["c"][0]), float(z["c"][1])), float(z["r"])))
        _p664_fz_cache[1] = out
        return out
    except Exception as _ex:   # noqa: BLE001
        return _p664_fz_cache[1]


def _p664_hold(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p664_hold(*a, **k)


def _p668_leader_out(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p668_leader_out(*a, **k)


def _p649_zones(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p649_zones(*a, **k)


def _in_camp_zone(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._in_camp_zone(*a, **k)


def _p802_deeper(map_id, here, w):
    """P802：绕行点 w 和自己 here 都在同一个营地 / 冻结圈内，且 w 比 here 更靠近圈心（往圈里面走）时返回 True。
    原 _lw_detour 只在「自己在圈外、绕行点在圈内」时换点，已经在圈边的人绕到更深处照走（16:19:29 a3 在圈内被 P402 放行、16:20:22 死在圈内 143 码）。"""
    try:
        if map_id != 0:
            return False
        for c, r in list(CAMP_ZONES) + _p649_zones():
            dw, dh = dist(w, c), dist(here, c)
            if dw <= r and dh <= r and dw < dh - 5:
                return True
        return False
    except Exception:   # noqa: BLE001
        return False


def _order_zone_ok(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._order_zone_ok(*a, **k)


P902_CLEAR_R = 30      # P902：任务物件这么多码内有活着的敌对怪，先清怪再开（用户 2026-11-30「先清怪，再拿东西」）
P901_EXTRA = 150       # P901：zone_ok 圈外扩这么多码，P845 精英簇 / P846 路线精英检查按用户指令放行（营地本身比箱子圈大）


def _p901_order_camp(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p901_order_camp(*a, **k)


_camp_hot_cache = {}


def _camp_hot(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._camp_hot(*a, **k)


P970_WIN = 14400    # P970：同一 100 码圈这么久内死 ≥2 人次就关掉「怪低级放行还手」，窗口到期自动解除（原 3600：00:09 最后一次死，01:16 已过 67 分钟，窗口失效又死一人，改 4 小时）
P970_R = 100


def _p970_hot(m, pos, why=""):
    """P970：(-10815,1324) Riverpaw 营 24h 死 3 人次，每次都被 P665 / P723 判「怪低级、战力够」放行还手，却被 3 只同时围。
    pos 100 码内 60 分钟已有 ≥2 人次死亡（通用判，不是单点规则）→ True，调用方不放行就地还手（走原撤退 / 赶路绕行）。出错返回 False。"""
    try:
        n = _recent_deaths_near(pos[0], pos[1], P970_WIN, P970_R)
        if n >= 2:
            log_every(m.a, "p970hot", 60, f"[P970] {round(pos[0])},{round(pos[1])} 100 码内 4 小时已死 {n} 人次，{why}不放行就地还手（4 小时无新增死亡自动解除）")
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p970err", 300, f"[P970] 死亡圈判断出错：{repr(ex)[:80]}")
    return False


def _p723_lowthreat(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p723_lowthreat(*a, **k)


def _camp_hot_long(map_id, q):
    """P573：赶路被攻击的两个入口（队长 P314 分支、队员 P449）用的「热点」判断。_camp_hot 只看 30 分钟：22:31 圈内死 2 人，
    35 分钟后 23:06 同一圈又一路「赶路时被攻击，停下来战斗」死 2 人（21:07 → 21:30 → 21:32 同样）。30 分钟内没人死时，
    再看 3 小时内这个圈 170 码内是否 ≥2 人次死亡。只给赶路被攻击用，不改 _camp_hot 其它调用方（协助 / 跑尸）。"""
    try:
        n = _camp_hot(map_id, q)
        if n or not _in_camp_zone(map_id, q):
            return n
        k = ("long", round(q[0] / 20), round(q[1] / 20))
        now = time.time()
        c = _camp_hot_cache.get(k)
        if c and now - c[0] < 10:
            return c[1]
        n = _recent_deaths_near(q[0], q[1], 3 * 3600, 170)
        n = n if n >= 2 else 0
        _camp_hot_cache[k] = (now, n)
        return n
    except Exception:   # noqa: BLE001
        return 0


_lib.CAMP_HOT_FN = _camp_hot_long     # P598：lib.attacked 在营地危险区热点内先走出方框用


def _p665_single_go(m, party, st=None):
    """P665：06:13 a2（战士）被 1 只 19 级 Redridge Mystic 打，P557 判「打得过」，但 P598 / P314「先走出方框，20 秒不还手」，背身被打死。
    正在打 m 的怪（10 码内）只有 1 只、不是高级 / 稀有、power.assess 判 go 时返回 True（调用方放行就地还手）。≥2 只或出错返回 False。"""
    try:
        st = st if st is not None else m.st
        atts = [x for x in (st.get("attacker_details") or []) if (x.get("distance") or 99) <= 10]
        if not atts or party is None:
            return False
        if _p970_hot(m, m.pos[:2], "P665 "):      # P970：同圈 60 分钟 ≥2 人次死亡，不放行
            return False
        # P723：多只低威胁怪（≤ 队伍最低 −3 级且战力 ≥3 倍）围着打也放行就地还手；营地圈内已死 1 人也不拦。其它情况仍要求单只
        _multi723 = len({x.get("id") for x in atts}) != 1
        _lt723 = False
        if _multi723 or _camp_hot(m.map, m.pos[:2]) >= 1:
            _ents723 = _seen_ents(m)
            _byid723 = {x.get("id"): x for x in _ents723}
            _pa723 = _power.assess(m, party, _byid723.get(atts[0].get("id")) or atts[0], _ents723)
            _lt723 = _p723_lowthreat(m, party, _pa723, _ents723, [m.pos[:2]])
        if _multi723 and not _lt723:
            return False
        # P699：13:38 a1 在营地圈内 P665 放行还手，35 秒后被 4 只围死；13:47 / 13:54 撤退令内、离队友 >100 码还手也死。
        # 营地热点圈（_camp_hot ≥1，含 freeze / 动态圈）、撤退令 / 撤退点未到（同 P657）、离最近活队友 >100 码：这是撤退，不放行
        try:
            _p = m.pos[:2]
            _why699 = None
            if _camp_hot(m.map, _p) >= 1 and not _lt723:     # P723：低威胁怪不按「圈内已死人」拦
                _why699 = "营地圈内 30 分钟已有死亡"
            else:
                import watch as _W699
                if _W699.retreat_active(m):
                    _why699 = "撤退令有效"
                else:
                    _mates = [dist(_p, x.pos[:2]) for x in party.members
                              if x is not m and x.pos and (x.st.get("life") or {}).get("state", "alive") == "alive"]
                    if _mates and min(_mates) > 100:
                        _why699 = "离最近队友 %d 码" % min(_mates)
            if _why699:
                log_every(m.a, "p699", 30, f"[P699] 单怪不放行就地还手：{_why699}，走撤退")
                return False
        except Exception as ex699:   # noqa: BLE001
            log_every(m.a, "p699err", 300, f"[P699] 判断出错：{repr(ex699)[:80]}")
        ents = _seen_ents(m)
        if any(_strong_mob(party, _a723, ents) for _a723 in atts):
            return False
        e = next((x for x in ents if x.get("id") == atts[0].get("id")), None) or atts[0]
        pa = _power.assess(m, party, e, ents)
        if pa["act"] == "go" and (len(pa["mobs"]) <= 1 or _lt723):
            log_every(m.a, "p665", 30, f"[P665] 单怪可打，放行就地还手：{pa['txt']}")
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p665err", 300, f"[P665] 判断出错：{repr(ex)[:80]}")
    return False


def _p665_single_go_agent(a, st):
    """P665：lib.attacked 只有 agent，这里找到对应队员和队伍再判断。"""
    try:
        for p in list(_PARTY_OF_LEADER.values()):
            for x in p.members:
                if x.a is a:
                    return _p665_single_go(x, p, st)
    except Exception:   # noqa: BLE001
        pass
    return False


_lib.SINGLE_GO_FN = _p665_single_go_agent     # P665：lib.attacked 的 P598 分支用


ASSIST_FAR_R = 60        # P135 第 1 条（第 44 轮收回）：多只怪围队长时，离怪 45–60 码才赶过去；250 码协助把人送进怪群，A 60 分钟死亡 3-4 → 13
ASSIST_FAR_SOLO_R = 100  # P462：原 250，19:27 战士被 1 只怪打，法师从 208 码赶去，战士死后她才发现，随后也死；# 怪只有 1 只、自己血 ≥80% 时，才从更远处赶过去
GRIND_GATHER_R = 100     # P135 重开：去刷怪点前，队员离队长超过这么多码，先聚拢到队长身边再出发
HEARTH_FAIL_CD = 60      # P137 第 2 条：高级区炉石没回到旅店后，这么多秒内不重读


P989_R = 30              # P989：等待点这么近内的 DB 敌对刷怪点算「脚下是刷怪点」
P989_STEPS = (20, 35, 50)  # P989：候选点离自己的距离（8 个方向各取这几档）
P989_LV_GAP = 5          # P989：刷怪点最高等级 < 队伍最低等级 − 这么多（灰怪）不算
_P989_CACHE = {}


def _p989_spawns(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._p989_spawns(*a, **k)


def _p989_spawn_move(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p989_spawn_move(*a, **k)


def _wait_spot_safe(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._wait_spot_safe(*a, **k)


def _idle_hearth(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._idle_hearth(*a, **k)


HIGH_ZONE_ABOVE = 4      # 用户 2026-11-22：所在子区域探索等级 ≥ 队伍平均等级 +4 就算走进了高等级区域


_P813_CACHE = {}


def _p813_real_max_level(map_id, p, r=120):
    """P813：p 周围 r 码内 classic.db 里实际敌对怪的最高等级；没怪返回 0，查询出错返回 None。按 50 码格子缓存。"""
    key = (map_id, round(p[0] / 50), round(p[1] / 50))
    if key in _P813_CACHE:
        return _P813_CACHE[key]
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
        row = db.execute(
            "SELECT MAX(MAX(t.MaxLevel, t.MinLevel)) FROM creature c JOIN creature_template t ON t.Entry = c.id "
            "WHERE c.map = ? AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ? AND t.MinLevel > 1 "
            f"AND t.NpcFlags = 0 AND t.Faction NOT IN ({','.join(map(str, ALLY_FACTIONS))})",
            (map_id, p[0] - r, p[0] + r, p[1] - r, p[1] + r)).fetchone()
        db.close()
        lv = int(row[0] or 0) if row else 0
    except Exception:   # noqa: BLE001
        return None
    _P813_CACHE[key] = lv
    return lv


def _high_zone_guard(m, party, st):
    """用户 2026-11-22「为啥跑到高等级区域了没有主动避开？应该留在西部荒野继续做任务」。
    每个人每 tick 记下最近一个「区域等级正常」的位置；走进高等级子区域（暮色森林乌鸦岭 24 级等）时：
    战斗中先不管（撤退逻辑在前面）；否则停掉当前行程、退回最近的安全位置；安全位置在 400 码外或不知道时用炉石。
    队长触发时整队的当前目标清掉，这一片 30 分钟内不当目标。"""
    if (st.get("life") or {}).get("state", "alive") != "alive" or st.get("flying") or m.map != 0:
        return False
    if time.time() - getattr(m, "_hz_t", 0) < 3:
        return False
    m._hz_t = time.time()
    try:
        p = m.pos
        alv = _area_level(m.map, p)
        plv = party_level(party) if party is not None else (m.level or 1)
        # P273：重启后几秒内队员等级还没读到（默认 1），队伍平均被拉到 4 / 10，把 9 级区判成高等级区并误用炉石
        # （22:48:16、22:57:51 两次）。启动 120 秒内不判；平时队伍等级至少取自己的等级 -2
        if time.time() - _PROC_START < 120 or not m.level:
            return False
        plv = max(plv, m.level - 2)
    except Exception:   # noqa: BLE001
        return False
    if alv is None or alv < plv + HIGH_ZONE_ABOVE:
        m._hz_safe = (p[0], p[1], p[2])
        return False
    try:    # P813：探索点等级是 600 码内最近点，山肩 / 山脊上会误判（17:01 (-3966,-2221) 实际 120 码内只有 21–22 级怪被判 28 级）。
        # 120 码内实际最高怪等级 ≤ 队伍 +2 就不挡（追队 / 下山路线不再被打回）
        _real813 = _p813_real_max_level(m.map, p)
        if _real813 is not None and _real813 <= plv + 2:
            m._hz_safe = (p[0], p[1], p[2])
            log_every(m.a, "p813", 300, f"[P813] 探索等级 {alv} 但 120 码内实际最高怪 {_real813} 级（队伍 {round(plv, 1)} 级），不按高等级区处理")
            return False
    except Exception as ex813:   # noqa: BLE001
        log_every(m.a, "p813err", 300, f"[P813] 实际怪等级检查出错：{repr(ex813)[:80]}")
    if st.get("combat") and any((a.get("distance") or 99) <= 10 for a in st.get("attacker_details") or []):
        return False
    safe = getattr(m, "_hz_safe", None)
    try:      # P711：刚发过「过去接」(180 秒内) 就被打回，记一次，_p711_fetch 看次数
        if party is not None and time.time() - party.__dict__.get("_p711_fetch_t", 0) < 180 \
                and time.time() - m.__dict__.get("_p711_bt", 0) > 20:
            m._p711_bt = time.time()
            party._p711_bounce = party.__dict__.get("_p711_bounce", []) + [time.time()]
            log_every(m.a, "p711b", 60, f"[P711] 接人途中被高等级区打回（10 分钟内第 {len(party._p711_bounce)} 次）")
    except Exception:   # noqa: BLE001
        pass
    log_every(m.a, "highzone", 60, f"[高等级区] 走进了 {alv} 级的区域（队伍 {round(plv, 1)} 级），停掉当前行程退回去")
    if party is not None and m is party.leader:
        party.focus = None
        party.target = None
        try:
            _note_strong_alert(party, p, f"{alv} 级区域")
        except Exception:   # noqa: BLE001
            pass
        # P603：退回后同一段路又被规划进去（08:53–09:03 a1 退回 4 次）。队长触发时：①anchor 落在高等级区就改回最近的安全位置；
        # ②10 分钟内同一处（300 码）第 2 次触发，把这一片记成 30 分钟不来的坏区（_bad_areas，刷怪点 / 换区选点都会避开）
        try:
            _now603 = time.time()
            _h603 = [h for h in party.__dict__.get("_hz_hits", []) if _now603 - h[2] < 600]
            _same603 = [h for h in _h603 if dist((h[0], h[1]), (p[0], p[1])) < 300]
            _h603.append((p[0], p[1], _now603))
            party._hz_hits = _h603
            # P603（第二次实现）：18:43 飞到 Felicia Maline、18:46 退回、18:46:20 又对同一目的地发全队飞令（上面「第 2 次才记坏区」拦不住）。
            # 队长第一次触发就把这一处记成 30 分钟「不飞过来」的区域，maybe_fly 看它
            party._hz_ban = [b for b in party.__dict__.get("_hz_ban", []) if b[2] > _now603] + [(p[0], p[1], _now603 + 1800, 400)]
            _anc = getattr(party, "anchor", None)
            if _anc and safe and (_area_level(m.map, tuple(_anc[:2])) or 0) >= plv + HIGH_ZONE_ABOVE:
                party.anchor = (safe[0], safe[1], safe[2])
                party.grind_center = None
                log_every(m.a, "p603anc", 120, f"[P603] 刷怪锚点 {[round(_anc[0]), round(_anc[1])]} 在高等级区，改回安全位置 {[round(safe[0]), round(safe[1])]}")
            if _same603:
                party._bad_areas = party.__dict__.get("_bad_areas", []) + [(p[0], p[1], _now603 + 1800, 300)]
                party._hz_hits = [h for h in _h603 if dist((h[0], h[1]), (p[0], p[1])) >= 300]
                log_every(m.a, "p603area", 120, f"[P603] 10 分钟内第 {len(_same603) + 1} 次在 ({round(p[0])},{round(p[1])}) 一带走进 {alv} 级区，这 300 码 30 分钟不来")
                # P803：同一处第 2 次被打回，把刚打断的锁定行程任务停下，P385 不再恢复同一路线（P385 看 skip_focus）
                _lt803 = party.__dict__.get("_last_trip")
                if _lt803 and _now603 - _lt803[1] < RESUME_TRIP_S:
                    _p597_park_task(m, party, _lt803[0], f"[P803] 同一处 10 分钟内第 {len(_same603) + 1} 次被高等级区打回")
        except Exception as ex603:   # noqa: BLE001
            log_every(m.a, "p603err", 300, f"[P603] 记录出错：{repr(ex603)[:80]}")
    elif party is not None:
        # P751：队员被守卫退回、队长不在高级区时，原来只有队长分支记坏区，追队路线又规划进同一处（00:05–00:10 a2–a5 20+ 次）。
        # ①队员触发点同样记 _hz_ban（30 分钟不飞过去）；同一队员 10 分钟内同一 300 码第 2 次起记 _bad_areas；
        # ②同一处 ≥3 次记 m._p751_hold，追队处看到就不再自己追，让队长回头接
        try:
            _n751 = time.time()
            _h751 = [h for h in m.__dict__.get("_p751_hits", []) if _n751 - h[2] < 600]
            _s751 = [h for h in _h751 if dist((h[0], h[1]), (p[0], p[1])) < 300]
            if not _s751 or _n751 - _s751[-1][2] >= 30:     # 相邻两次隔 30 秒才算一次
                _h751.append((p[0], p[1], _n751))
                _s751 = [h for h in _h751 if dist((h[0], h[1]), (p[0], p[1])) < 300]
            m._p751_hits = _h751
            party._hz_ban = [b for b in party.__dict__.get("_hz_ban", []) if b[2] > _n751] + [(p[0], p[1], _n751 + 1800, 400)]
            if len(_s751) >= 2:
                party._bad_areas = party.__dict__.get("_bad_areas", []) + [(p[0], p[1], _n751 + 1800, 300)]
            if len(_s751) >= 3:
                m._p751_hold = (p[0], p[1], _n751 + 600)
                try:    # P950：同处 ≥3 次另登记成 DYN_CAMP_ZONES 圈（150 码 / 30 分钟，和 P928 同格式），nav_goto 路线点、汇合、选点都经 _in_camp_zone 避开；到期自动解除
                    _z950 = next((z for z in DYN_CAMP_ZONES if len(z) > 7 and z[6] == "p751" and dist((p[0], p[1]), (z[0], z[1])) <= 150), None)
                    if _z950 is not None:
                        _z950[3] = _n751 + 1800
                    elif not _p901_order_camp((p[0], p[1])):    # 在用户指令圈内不封
                        DYN_CAMP_ZONES.append([p[0], p[1], 150, _n751 + 1800, alv or 0, False, "p751", _n751])
                        _camp_hot_cache.clear()
                        log(m.a, f"[P950] ({round(p[0])},{round(p[1])}) 同处 10 分钟 {len(_s751)} 次被 {alv} 级区退回，登记 150 码危险区 30 分钟（路线 / 汇合 / 选点避开，到期解除）")
                except Exception as ex950:   # noqa: BLE001
                    log_every(m.a, "p950err", 300, f"[P950] 登记危险区出错：{repr(ex950)[:80]}")
            log_every(m.a, "p751", 120, f"[P751] 队员在 ({round(p[0])},{round(p[1])}) 一带 10 分钟内第 {len(_s751)} 次走进 {alv} 级区，"
                      f"{'记坏区 30 分钟' if len(_s751) >= 2 else '先记不飞过来'}{'，不再自己追队' if len(_s751) >= 3 else ''}")
        except Exception as ex751:   # noqa: BLE001
            log_every(m.a, "p751err", 300, f"[P751] 记录出错：{repr(ex751)[:80]}")
    if getattr(m, "_following", False):
        m.a.call("stop_follow")
        m._following = False
    # P331：13:03–13:14 Duskwood 复活者 hp 49% 就沿路线 [-10684,-783] 走向安全点被围杀 ≈20 人次（P330 无效）。
    # ①复活后 hp<90% 先在原地（灵魂医者旁）回血，最多等 180 秒；②去安全点 / 安全探索点前先规划路线，
    # 路线（含绕行）仍经过高级怪刷新点就换下一个候选点；都不干净就原地等（最多 600 秒，之后恢复旧行为，防止永远卡住）
    try:
        _now = time.time()
        # P332：_p331_t0 原来 900 秒才重置，死亡循环里复活后一进守卫就显示「已等 71~179 秒」，原地回血被直接跳过。
        # 改成按「一次停留」计：守卫上次触发已过 45 秒就算新的一次（复活后重新计时），最多等 300 秒；
        # 战斗中但 30 码内没有攻击者（复活后的残留战斗标记）也照样原地回血
        if _now - getattr(m, "_p331_last", 0) > 45 or _now - getattr(m, "_p331_t0", 0) > 900:
            m._p331_t0 = _now
        m._p331_last = _now
        _waited = _now - getattr(m, "_p331_t0", _now)
        _near_atk = any((a.get("distance") or 99) <= 30 for a in st.get("attacker_details") or [])
        if (st.get("hp_pct") or 100) < 90 and not _near_atk and _waited < 300:
            log_every(m.a, "p331hp", 60, f"[P331] 在高等级区、hp {st.get('hp_pct')}% <90%，先原地回血再走（已等 {round(_waited)} 秒）")
            time.sleep(5)
            return True
    except Exception:   # noqa: BLE001
        pass

    def _clean_goto_ok(dst, strict=False):
        """P331：到 dst 的路线（含 safer_path 绕行）上没有高级怪刷新点才返回 True；规划不了时放行。
        P332：strict=True（P329 安全探索点）规划不出路线也算不干净，之前 792 码外的点规划失败被放行、每次都带人穿过刷新点。"""
        try:
            if not _lib._nav:
                return not strict
            _pth, _dsc, _nt = _danger0.safer_path(_lib._nav, m.map, tuple(m.pos[:3]), (dst[0], dst[1], dst[2] if len(dst) > 2 else p[2]), m.level or 1)
            if not _pth or len(_pth) < 2:
                return not strict
            return not _danger0.high_spawns(m.map, _pth, m.level or 1)
        except Exception:   # noqa: BLE001
            return not strict

    # P655：同一人 5 分钟内被守卫退回（相邻两次至少隔 30 秒才算一次）≥3 次 → 升级，不再原地等
    _p655_esc = False
    try:
        _n655 = time.time()
        _l655 = [t for t in m.__dict__.get("_p655_hits", []) if _n655 - t < 300]
        if not _l655 or _n655 - _l655[-1] >= 30:
            _l655.append(_n655)
        m._p655_hits = _l655
        _p655_esc = len(_l655) >= 3
    except Exception as ex655:   # noqa: BLE001
        log_every(m.a, "p655err", 300, f"[P655] 记录出错：{repr(ex655)[:80]}")

    def _p331_hold(why):
        _t0 = getattr(m, "_p331_hold0", 0)
        if time.time() - _t0 > 1200:
            m._p331_hold0 = _t0 = time.time()
        # P655：等待位置本身就在高等级区（能走到这里必在区内），每分钟被守卫重新触发；上限 600 → 180 秒，
        # 5 分钟内被退回 ≥3 次（_p655_esc）不再等，直接走末尾的炉石 / 飞行分支
        if _p655_esc or time.time() - _t0 > 180:
            return False
        log_every(m.a, "p331hold", 60, f"[P331] {why}，原地等队长 / 回血，不走（最多等 180 秒）")
        time.sleep(5)
        return True

    if safe and dist(p, safe) <= 400:
        if _clean_goto_ok(safe):
            goto(m.a, *safe, tol=8, timeout=40, max_legs=4)
            return True
        if _p331_hold(f"回安全位 ({round(safe[0])},{round(safe[1])}) 的路线仍经过高级怪刷新点"):
            return True
    # P329：炉石点本身在高等级区时，炉石只会把人送回高等级区（循环），改走向最近的「区域等级正常」探索点
    try:
        _home_hi = bool(party is not None and party.home) and \
            (_area_level(m.map, tuple(party.home[:2])) or 0) >= plv + HIGH_ZONE_ABOVE
    except Exception:   # noqa: BLE001
        _home_hi = False
    if _home_hi:
        # P330：炉石点在高等级区（Darkshire 25 级）时 P329 只是走向探索点，炉石始终没改绑。队长在脱离高等级区、
        # 全队不在战斗、有安全旅店在 HEARTH_WALK 内时，直接让 hearth_to_quests 把全队改绑到安全旅店（它内部 30 分钟只试一次）
        try:
            if party is not None and m is party.leader and not any(x.st.get("combat") for x in party.members) \
                    and all((x.st.get("life") or {}).get("state", "alive") == "alive" for x in party.members):
                log_every(m.a, "p330hearth", 300, "[P330] 炉石点在高等级区，尝试把全队炉石改绑到安全旅店")
                if hearth_to_quests(m, party):
                    return True
        except Exception:   # noqa: BLE001
            pass
        ok_pts = [(dist(p, (x, y)), x, y) for mp, x, y, lv in (_EXPLORE_PTS or []) if mp == m.map and lv < plv + HIGH_ZONE_ABOVE]
        if ok_pts:
            # P331：按距离取最近的 6 个候选，路线上没有高级怪刷新点的才走；都不干净就原地等
            _clean = None
            for d0, x0, y0 in sorted(ok_pts)[:12]:
                if _clean_goto_ok((x0, y0, p[2] if len(p) > 2 else 0), strict=True):
                    _clean = (d0, x0, y0)
                    break
            if _clean is None:
                if _p331_hold("最近 6 个安全探索点的路线都经过高级怪刷新点"):
                    return True
                _clean = min(ok_pts)
            d0, x0, y0 = _clean
            log_every(m.a, "hz_walk", 120, f"[P329] 炉石点在高等级区，不用炉石，走向最近的 {round(d0)} 码外的安全探索点 ({round(x0)}, {round(y0)})")
            goto(m.a, x0, y0, p[2] if len(p) > 2 else 0, tol=15, timeout=60, max_legs=4)
            return True
    # P655：升级时不受 _hz_hearth_t 600 秒限频（用 120 秒防连按）；炉石冷却中改 maybe_fly 飞回安全城镇（炉石点）
    if not _hearth_blocked(m.a) and time.time() - getattr(m, "_hz_hearth_t", 0) > (120 if _p655_esc else 600):
        m._hz_hearth_t = time.time()
        if _p655_esc:
            log_every(m.a, "p655hearth", 60, f"[P655] 5 分钟内被退回 {len(m.__dict__.get('_p655_hits', []))} 次，不再原地等，直接用炉石离开高等级区")
        log(m.a, "[高等级区] 不知道退到哪、或安全位置太远，用炉石回去")
        m._cast_busy = time.time() + 12
        m.a._no_attack_until = time.time() + 12
        r = m.a.call("use_item", item="Hearthstone")
        if not (isinstance(r, dict) and r.get("error")):
            time.sleep(11)
            return True
    elif _p655_esc and party is not None and party.home and not _home_hi:
        try:
            if maybe_fly(m, party, tuple(party.home[:3])):
                log_every(m.a, "p655fly", 60, "[P655] 炉石不可用 / 冷却中，改飞回最近的安全城镇（炉石点）")
                return True
        except Exception as ex655f:   # noqa: BLE001
            log_every(m.a, "p655flyerr", 300, f"[P655] 飞行出错：{repr(ex655f)[:80]}")
    return False


def _seen_ents(m):
    """watch 记下的最近一次 look（3 秒内），没有就重新 look。"""
    s = getattr(m, "_seen", None)
    if s and time.time() - s[0] < 3:
        return list(s[1].values())
    return m.look(limit=60)


def _p795_in_danger(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p795_in_danger(*a, **k)


def _power_go_without(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._power_go_without(*a, **k)


import power as _power  # noqa: E402
_il.reload(_power)


# P575：野外开怪前数连带怪、等人 / 等状态、≥3 只先控一只（pulling.md A1–A3）
P575_NEAR_R = 30         # 目标这么近内的满血敌对怪算会一起来
P575_TEAM_R = 40         # 活着的人都要在队长这么近内
P575_REST_HP = 70        # 同 dungeon.REST_HP
P575_REST_MANA = 50      # 同 dungeon.REST_MANA（治疗 / 法系）
P575_WAIT_S = 60         # 等人 / 等状态的上限，超过就开（原则 2：等待要有上限）
P798_EXTRA_S = 60        # P798：带连带怪且队员仍远时，超时后再等的秒数
P575_REJ_MAX = 2         # 同一簇 ≥3 只：先换别的目标 2 次，还是只有这簇就用控制再拉


def _p575_gate(m, party, e):
    """P575：返回 True = 这一刻不拉（调用方 sleep 后重选）。只在没人在战斗时生效（战斗中换目标不等）。
    shortcut: 蓝 / 血不足只等不催（队友自己的 rest 阈值是 55/35，等 60 秒封顶），要催队友吃喝需改 rest 阈值，另做。"""
    try:      # P705：真撤退令有效时不拉怪（True = 不拉，调用方 sleep 后重选）
        import watch as _W705
        _src705 = _W705.retreat_source(m)
        if _src705:
            log_every(m.a, "p705pull", 20, f"[P705] 撤退令有效（{_src705}），不拉 {e.get('name')}")
            return True
    except Exception:   # noqa: BLE001
        pass
    try:
        ep = e.get("pos")
        if not ep or any(x.st.get("combat") for x in party.members):
            return False
        now = time.time()
        floor = (_min_lvl(party) or 0) - 8
        adds = [o for o in _seen_ents(m) if T.hostile_alive(o) and o.get("id") != e.get("id") and o.get("pos")
                and (o.get("hp") or {}).get("pct", 100) == 100 and dist(o["pos"], ep) <= P575_NEAR_R
                and not T.sapped(o.get("id")) and (o.get("level") or 99) > floor]
        # 用户 2026-11-27：按拉怪站位看向目标的视角锥数连带怪，左右两侧分开站的不算扎堆（贴身 10 码内的照算）
        _o575 = _pull_origin(m.pos, ep)
        _side = [o for o in adds if not _cone_hit(_o575, ep, o["pos"])]
        adds = [o for o in adds if _cone_hit(_o575, ep, o["pos"])]
        n = 1 + len(adds)
        # P798：锥外两侧的同种怪不算扎堆，但锥内 + 同种锥外合计 ≥4 只（社交仇恨一只带全簇）就按 n≥3 处理
        _side_same798 = []
        try:
            _side_same798 = [o for o in _side if o.get("name") == e.get("name")]
            if n < 3 and n + len(_side_same798) >= 4:
                log_every(m.a, f"p798n:{e.get('id')}", 60,
                          f"[P798] {e.get('name')} 锥内 {n} 只 + 锥外同种 {len(_side_same798)} 只 ≥4，按 ≥3 只处理（先控一只或换簇）")
                n = 3
        except Exception as _ex798:   # noqa: BLE001
            log_every(m.a, "p798err", 600, f"[P798] 合计数怪出错：{repr(_ex798)[:80]}")
        # A1/A2：人到齐、血蓝够才开下一波；最多等 P575_WAIT_S 秒，过了放行 2 分钟不再等
        if now < party.__dict__.get("_p575_pass", 0):
            pass
        else:
            lp = party.leader.st.get("pos")
            bad = []
            for x in party.members:
                st = x.st or {}
                if (st.get("life") or {}).get("state", "alive") != "alive":
                    bad.append(f"{x.name} 阵亡/跑尸")
                    continue
                p = st.get("pos")
                if lp and p and dist((p["x"], p["y"]), (lp["x"], lp["y"])) > P575_TEAM_R:
                    bad.append(f"{x.name} 离队长 {round(dist((p['x'], p['y']), (lp['x'], lp['y'])))} 码")
                elif (st.get("hp_pct") or 100) < P575_REST_HP:
                    bad.append(f"{x.name} 血 {st.get('hp_pct')}%")
                else:
                    pw = st.get("power") or {}
                    if x.cls in T.RANGED and pw.get("type") == "mana" and (pw.get("pct") or 100) < P575_REST_MANA:
                        bad.append(f"{x.name} 蓝 {pw.get('pct')}%")
            if bad:
                # P957：t0 是旧值（上次进这段超过 30 秒）或出现新阵亡时重置，等待上限仍是 P575_WAIT_S，不放宽
                try:
                    _d957 = {b.split(" ")[0] for b in bad if "阵亡/跑尸" in b}
                    _last957 = party.__dict__.get("_p575_last")
                    _old957 = party.__dict__.get("_p575_dead", set())
                    if "_p575_t0" in party.__dict__ and ((_last957 and now - _last957 > 30) or (_d957 - _old957)):
                        log(m.a, f"[P957][拉怪] 重置等待计时（上次进入距今 {round(now - (_last957 or now))} 秒，新阵亡 {sorted(_d957 - _old957)}），"
                                 f"原已等 {round(now - party.__dict__['_p575_t0'])} 秒")
                        party.__dict__["_p575_t0"] = now
                    party._p575_last = now
                    party._p575_dead = _d957
                except Exception as _ex957:   # noqa: BLE001
                    log_every(m.a, "p957err", 600, f"[P957] 重置计时出错：{repr(_ex957)[:80]}")
                t0 = party.__dict__.setdefault("_p575_t0", now)
                if now - t0 < P575_WAIT_S:
                    log_every(m.a, "p575wait", 20, f"[P575][拉怪] 先不拉 {e['name']}：{'、'.join(bad[:3])}，"
                                                   f"已等 {round(now - t0)} 秒（上限 {P575_WAIT_S}）")
                    return True
                # P798：队员仍远（>P575_TEAM_R）时，只有 n==1 且锥外无怪的单拉才放行 2 分钟；
                # 带连带怪的先再等 P798_EXTRA_S 秒（队员追上来），仍不到才放行 30 秒（原则 2：等待要有上限）
                _pass_s798 = 120
                try:
                    _far798 = [b for b in bad if "离队长" in b]
                    if _far798 and (n > 1 or _side):
                        if now - t0 < P575_WAIT_S + P798_EXTRA_S:
                            log_every(m.a, "p798wait", 20,
                                      f"[P798][拉怪] {e['name']} 周围共 {n} 只（锥外 {len(_side)}），{'、'.join(_far798[:3])}，"
                                      f"不放行，续等到 {P575_WAIT_S + P798_EXTRA_S} 秒（已 {round(now - t0)}）")
                            return True
                        _pass_s798 = 30
                except Exception as _ex798b:   # noqa: BLE001
                    log_every(m.a, "p798err2", 600, f"[P798] 续等出错：{repr(_ex798b)[:80]}")
                party._p575_pass = now + _pass_s798
                if _pass_s798 != 120:
                    log(m.a, f"[P798][拉怪] 续等 {P798_EXTRA_S} 秒队员仍远（{'、'.join(bad[:3])}），只放行 {_pass_s798} 秒（原 2 分钟）")
                else:
                    log(m.a, f"[P575][拉怪] 等了 {round(now - t0)} 秒仍有 {'、'.join(bad[:3])}，放行 2 分钟不再等")   # P957：写实际秒数
            party.__dict__.pop("_p575_t0", None)
            party.__dict__.pop("_p575_last", None)   # P957
            party.__dict__.pop("_p575_dead", None)
        log_every(m.a, f"p575n:{e['id']}", 120,
                  f"[P575][拉怪] {e['name']} {P575_NEAR_R} 码内视角锥连带怪 {len(adds)} 只（共 {n} 只，锥外两侧 {len(_side)} 只不算）→ "
                  f"{'直接拉' if n == 1 else '2 只，集火一只、坦克拿另一只' if n == 2 else '≥3 只，先控一只或换簇'}")
        if n < 3:
            return False
        # A3：≥3 只。先换别的（pick_target 偏好孤立怪）；同一簇换了 P575_REJ_MAX 次还是它，就先控一只再拉
        key = (round(ep[0] / 25), round(ep[1] / 25))
        rej = party.__dict__.setdefault("_p575_rej", {})
        cnt, t_first = rej.get(key, (0, now))
        if now - t_first > 600:
            cnt, t_first = 0, now
        if cnt < P575_REJ_MAX:
            rej[key] = (cnt + 1, t_first)
            T.AVOID[e["id"]] = now + 120
            log(m.a, f"[P575][拉怪] {e['name']} 周围共 {n} 只，不在簇中间开怪，换别的目标（第 {cnt + 1}/{P575_REJ_MAX} 次）")
            return True
        mage = next((x for x in party.members if x.cls == "mage" and (x.st.get("life") or {}).get("state") == "alive"
                     and x.spell("Polymorph")), None)
        cands = sorted([o for o in adds if T.cc_allowed(o.get("name"), "Polymorph")],
                       key=lambda o: -(o.get("level") or 0))
        if mage and cands and mage.lock.acquire(timeout=5):
            try:
                a = cands[0]
                if (a.get("distance") or 99) <= 30 and T.try_cast(mage, ["Polymorph"], a["id"]):
                    party.__dict__.setdefault("cc", {})[a["id"]] = now + 20
                    log(mage.a, f"[P575][拉怪] 开怪前先变形 {a['name']}（共 {n} 只），再拉 {e['name']}")
                else:
                    log_every(mage.a, "p575poly", 60, f"[P575][拉怪] 变形 {a['name']} 没放出来（距 {round(a.get('distance') or 0)} 码），照常拉")
            finally:
                mage.lock.release()
        else:
            log_every(m.a, "p575nocc", 120, f"[P575][拉怪] 没有可用的开怪前控制（法师/目标免疫），共 {n} 只，照常拉")
        return False
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p575_err", 600, f"[P575] 开怪前检查出错：{repr(ex)[:80]}")
        return False


def _avoid_pull(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._avoid_pull(*a, **k)


P642_LAG_D = 300       # P642：长途刷怪行程，活着的队员离队长超过这么远就停下等
P642_LONG_D = 500      # P642：目的地 ≥ 这么远才分段走
P642_WAIT_MAX = 120    # P642：每趟最多等这么多秒，之后交给 P530 的「累计 >5 分钟不再等」


P752_FAR_R = 2500       # P752：无任务刷怪 600/450 圈和 DB 兜底都空时，最远去这么远的同级点
P752_ZONE_GAP = 10      # P752：直线路径上有探索等级 ≥ 队伍 +10 的子区域（Burning Steppes）就不去


def _p752_bad_route(m, party, q, glv):
    """P752：远点不可去：目的地所在区域 ≥ glv+HIGH_ZONE_ABOVE；直线每 200 码采样有 ≥ glv+P752_ZONE_GAP 的区域；
    或和队伍隔着地铁而地铁不可用（同 P748，陆路要穿 59 级区）。出错按可去处理。"""
    try:
        _al = _area_level(m.map, (q[0], q[1]))
        if _al is not None and _al >= glv + HIGH_ZONE_ABOVE:
            return True
        d = dist(m.pos, q)
        for i in range(1, int(d // 200) + 1):
            f = i * 200 / d
            _a = _area_level(m.map, (m.pos[0] + (q[0] - m.pos[0]) * f, m.pos[1] + (q[1] - m.pos[1]) * f))
            if _a is not None and _a >= glv + P752_ZONE_GAP:
                return True
        import tram as _tram
        _sa, _sb = _tram.side(m.pos), _tram.side(q)
        if _sa and _sb and _sa != _sb and (not _tram.allowed(party, m.pos, q)
                                           or time.time() < getattr(party, "_tram_park", 0)):
            return True
    except Exception:   # noqa: BLE001
        pass
    return False


def _p642_walk(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p642_walk(*a, **k)


def hunt(m, party, e):
    """Leader picks ONE target; the whole party kills it before the next.
    A melee member opens (the leader if melee, otherwise a melee follower); no melee → just go."""
    if not e:
        time.sleep(1)
        return
    if _avoid_pull(m, party, e):                      # P98 第 2、3 条
        time.sleep(0.5)
        return
    party.target = e["id"]
    party.claimed.add(e["id"])
    party._hunt_t = time.time()                       # P92：本队最近在这打过（尸体不算别人清的）
    try:                                              # P92 重开：记打怪位置，20 分钟内的算本队清的
        spots = [s for s in party.__dict__.get("_hunt_spots", []) if party._hunt_t - s[1] < 1200]
        if spots and dist(spots[-1][0], m.pos) <= 30:
            spots[-1] = (spots[-1][0], party._hunt_t)
        else:
            spots.append(((m.pos[0], m.pos[1]), party._hunt_t))
        party._hunt_spots = spots[-60:]
    except Exception:   # noqa: BLE001
        pass
    log(m.a, f"集火 {e['name']} (lv{e.get('level')}, {e['distance']}码)")
    try:
        if not e.get("hp") or (e.get("hp") or {}).get("pct", 100) == 100:
            try:                                          # 开打前：盗贼潜行闷棍目标旁边的人形怪
                sid = T.rogue_sap(party, e, m.look(limit=40))
                if sid:
                    party.claimed.add(sid)
            except Exception as ex:   # noqa: BLE001
                log_every(m.a, "sap_err", 600, f"闷棍出错：{repr(ex)[:80]}")
        if m.cls in T.MELEE and T.choose_puller(party) is not None:
            T.pull(m, party, e)                           # 远程 DPS 先拉；没有远程 DPS 时坦克自己拉
        if m.cls not in C.MELEE_CLASSES and any(x.cls in C.MELEE_CLASSES for x in party.members):
            wait_engaged(m, party, e["id"], timeout=15)   # let the melee pull first
        m.fight(e["id"])
        try:                                              # 刷新点计时：打死了就记这个点下次什么时候刷
            if e.get("pos") and not any(x.get("id") == e["id"] and x.get("alive", True) for x in m.look(limit=40)):
                _ST_.note_kill(m.map, e.get("name"), e["pos"])
        except Exception:   # noqa: BLE001
            pass
    finally:
        party.claimed.discard(e["id"])
        party.target = None
    m.loot_nearby(30)


# ---------------- followers ----------------
SPLIT_KILL_S = 6.0       # 用户 2026-11-21：这种怪最近 3 只从挨第一下到死的中位数 ≤ 这么多秒 → 几下就死，分头打
SPLIT_R = 50             # 分头时只在队长 50 码内找怪
SPLIT_WIN_S = 900        # 只看最近 15 分钟的击杀


def split_names(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.split_names(*a, **k)


def _split_tick(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._split_tick(*a, **k)


def follower_tick(m, party):
    if party.hold:
        time.sleep(1)
        return
    if common_tick(m, party):
        return
    try:      # P963：副本里队长不在本图：出本接人 / 落点原地等（不追主世界坐标、不用 nav）
        if _p963_alone_inside(m, party):
            import dungeon as _dg963
            if _dg963.inside_hold(m, party):
                return
    except Exception as _e963:   # noqa: BLE001
        log_every(m.a, "p963ihe", 300, f"[P963] 副本内处理出错：{repr(_e963)[:80]}")
    if getattr(party, "_dive_hold", 0) > time.time():     # P433：队长（或指定的人）在潜水，其余人岸上原地等，不跟随、不追队长
        if getattr(m, "_following", False):
            m.a.call("stop_follow")
            m._following = False
        time.sleep(1)
        return
    if T.puller_tick(m, party):
        return
    if getattr(party, "pulling", None) and m.cls in T.MELEE:
        if time.time() - getattr(party, "pulling_t", 0) > 20:
            party.pulling = None                          # stale pull flag: never block melee
        else:
            time.sleep(0.8)                               # 近战等远程把怪拉过来
            return
    leader = party.leader
    lp = leader.st.get("pos")
    # P545 第 2 处：12:45 盗贼离队长 1900 码，按「全队办事」步行去 Kimberly Hiett，Duskwood 狼群里又死（1 小时 8 次）。
    # 不管走的是哪条分支，离队长 ≥1500 码、这一带 30 分钟内死过 ≥2 次就先读炉石
    try:
        if lp and m.map == 0 and not m.st.get("flying") and dist(m.pos, (lp["x"], lp["y"])) >= 1500 \
                and _p545_hearth(m, party, lp, dist(m.pos, (lp["x"], lp["y"]))):
            return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p545f_err", 300, f"[P545] follower 检查出错：{repr(ex)[:80]}")
    ents = m.look(limit=50)
    m.loot_nearby(30, ents)                    # everyone loots every corpse for their own quest items
    if m.cls == "rogue":
        try:                                   # 用户 2026-11-20：盗贼顺手开附近带锁的箱子 / 背包里的带锁物品（lockpick.py）
            import importlib
            import lockpick as _lp
            if _os.path.getmtime(_lp.__file__) != getattr(_lp, "_mt", None):
                _lp = importlib.reload(_lp)
                _lp._mt = _os.path.getmtime(_lp.__file__)
            if _lp.tick(m, party, ents):
                return
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "lockpick_err", 600, f"[开锁] 出错：{repr(ex)[:100]}")
    # P34：集火目标不在自己视野里（离队长太远）或已被标为够不到时不去打它，先回队长身边，
    # 否则 fight 立刻返回失败，每几秒循环一次，整小时不打怪也不追队长
    tgt_ok = bool(party.target) and not T.is_bad(party.target) and any(
        e["id"] == party.target and e.get("alive", True)
        and not (T.mob_in_water(m.map, e.get("pos")) and not m.st.get("combat")) for e in ents)   # P610：没在战斗时不跟去打水里的集火目标
    if party.target and not tgt_ok:
        log_every(m.a, f"tgtgone:{party.target}", 60, "看不到队长的集火目标，先回队长身边")
    if _split_tick(m, party, ents, lp):
        return
    if tgt_ok:
        # 集火：全队只打队长指定的这一只；远程等近战先贴上怪再出手
        if m.cls not in C.MELEE_CLASSES and any(x.cls in C.MELEE_CLASSES for x in party.members):
            if not wait_engaged(m, party, party.target):
                return
        m.fight(party.target, timeout=40)
        m.loot_nearby(30)
        return
    # 用户 2026-11-21 战场观察：没有能打的集火目标时，看 60 码内敌对怪各自在打谁、主坦克在打谁，
    # 有人被打就过去帮（原来队长在打、没设集火目标时队员只是站着等 0.5 秒）
    try:
        import watch as _W
        _pa = _W.pick_assist(m, party, ents)
    except Exception as ex:   # noqa: BLE001
        _pa = None
        log_every(m.a, "watch_err", 300, f"[观察] 出错：{repr(ex)[:100]}")
    if _pa:
        _pe, _why = _pa
        log_every(m.a, f"watch:{_pe['id']}", 20, f"[观察] {_why}（{round(_pe.get('distance', 0))} 码）")
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        m.fight(_pe["id"], timeout=40)
        m.loot_nearby(30)
        return
    def _fighting(x):        # combat flag can be stale — require a real attacker close by
        return x.st.get("combat") and any((a.get("distance") or 99) <= 40 for a in x.st.get("attacker_details") or [])
    if _fighting(m) or _fighting(leader):
        if getattr(m, "_following", True):
            m.a.call("stop_follow")                    # 战斗中不跟随
            m._following = False
        time.sleep(0.5)
        return
    _lst = (leader.st.get("life") or {}).get("state", "alive")
    if _lst != "alive" and m is not leader:
        # P99 第 1 条：队长释放灵魂后 pos 是灵魂（墓地）的位置，原来法师按它「规划路线追上队长」314 码，
        # 路上被打死。队长死了 / 是灵魂时不追，原地等他跑尸回来（复活后再按 P94 汇合）
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        if party is not None and _wait_spot_safe(m, party, f"队长 {leader.name}"):      # P130 第 1 条
            return
        # P135 第 2 条：20:33 牧师在离队长尸体 55 码处原地等，37 秒后被刚杀死队长的那批怪打死。
        # 队长死后 GHOST_AVOID_S 秒内，离他死亡点 <GHOST_AVOID_R 码的人先退到 GHOST_AVOID_R 码外再等
        _ld = getattr(leader, "_last_death", None)
        if _ld and time.time() - _ld[0] < GHOST_AVOID_S and not m.st.get("combat") \
                and time.time() - getattr(m, "_ghostavoid_t", 0) > 20:
            _dd = dist(m.pos, _ld[1])
            if _dd < GHOST_AVOID_R:
                m._ghostavoid_t = time.time()
                _dx, _dy = m.pos[0] - _ld[1][0], m.pos[1] - _ld[1][1]
                if _dx * _dx + _dy * _dy < 1.0:
                    # P435：正站在死亡点上，方向向量为零，退避目标就是脚下。按角色名取一个固定方向，各人错开
                    _ang = (sum(map(ord, m.name)) % 12) * _math.pi / 6
                    _dx, _dy = _math.cos(_ang), _math.sin(_ang)
                _n = max(1.0, (_dx * _dx + _dy * _dy) ** 0.5)
                _tx = _ld[1][0] + _dx / _n * (GHOST_AVOID_R + 10)
                _ty = _ld[1][1] + _dy / _n * (GHOST_AVOID_R + 10)
                log(m.a, f"[等人] 队长 {leader.name} 刚死在 {[round(_ld[1][0]), round(_ld[1][1])]}，杀他的怪还在附近，"
                         f"我离死亡点 {round(_dd)} 码，先退到 {[round(_tx), round(_ty)]}（{GHOST_AVOID_R} 码外）再等")
                m.a._no_attack_until = time.time() + 15
                try:
                    goto(m.a, _tx, _ty, m.pos[2], tol=6, timeout=20, max_legs=2)
                except Exception:   # noqa: BLE001
                    pass
                return
        log_every(m.a, "ldrghost", 120, f"队长 {leader.name} 是{_lst}状态，不按他的位置追，原地等他跑尸回来")
        time.sleep(2)
        return
    _hold = getattr(party, "_meet_hold", None) if party is not None else None
    _lmap, _mmap = leader.st.get("map"), m.st.get("map")
    # P682：队员读到的队长 map 滞后 / 缺失时，队长坐标 y>1500（地铁图 369 坐标，主世界 y 最大约 1500 以内）且自己在 map 0，一律当队长在 369
    try:
        if _mmap in (0, None) and _lmap in (0, None) and leader.pos[1] > 1500 and abs(leader.pos[2] + 4) < 20 \
                and not (m.pos[1] > 1500 and abs(m.pos[2] + 4) < 20):
            _lmap, _mmap = 369, 0
            log_every(m.a, "p682ldr", 120, f"[P682] 队长坐标 {[round(v) for v in leader.pos]} 是地铁图坐标，当队长在 369，不按坐标追")
    except Exception as ex682:   # noqa: BLE001
        log_every(m.a, "p682err", 300, f"[P682] 队长地图判断出错：{repr(ex682)[:80]}")
    if _lmap is not None and _mmap is not None and _lmap != _mmap:
        # P129 第 3 条：18:48 战士在地铁地图 369 里，法师在 Dun Morogh（map 0）按跨地图坐标算出「离队长 5467 码」去追。
        # 两人不在同一张地图时坐标不可比：不追，原地等（地铁里的人由 tram.rescue 走出来）
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        log_every(m.a, "ldrothermap", 120, f"队长 {leader.name} 在别的地图（{_lmap}，我在 {_mmap}），不按坐标追，原地等")
        try:      # P989：我在主世界原地等别的地图的队长（含 P977 外面等队长进本），先查脚下刷怪点 / 怪群；只挪位置，不改等多久、何时进本
            if _mmap in (0, 1) and party is not None and _wait_spot_safe(m, party, f"队长 {leader.name}（别的地图）", sick=res_sick_left(m) > 0):
                return
        except Exception as ex989o:   # noqa: BLE001
            log_every(m.a, "p989oerr", 300, f"[P989] 别图等队长的等待点检查出错：{repr(ex989o)[:80]}")
        try:      # P977：队长在副本图、我在外面，原来无限原地等（01:30–01:48 4 人干等 15 分钟）。等满 180 秒、我活着且不虚弱就自己进本（不阻止进本）
            import dungeon as _dg977
            if _lmap in _dg977.STEP_IN and _mmap == 0 and (m.st.get("life") or {}).get("state") in (None, "alive") \
                    and res_sick_left(m) <= 0 and not getattr(m, "_post_res", False) and not m.st.get("combat"):
                _w977 = getattr(m, "_p977_wait0", None)
                if _w977 is None or time.time() - getattr(m, "_p977_seen", 0) > 30:     # 隔了 30 秒没进这个分支＝中间队长回过本图，重新计时
                    _w977 = m._p977_wait0 = time.time()
                m._p977_seen = time.time()
                if time.time() - _w977 > 180 and time.time() - getattr(m, "_p977_try", 0) > 60:
                    m._p977_try = time.time()
                    log_every(m.a, "p977w", 60, f"[P977] 队长在副本 map {_lmap} 已 {round(time.time() - _w977)} 秒，我不再干等，enter_dungeon 进本")
                    _dg977.enter_one(m.a)
            else:
                m._p977_wait0 = None
        except Exception as ex977:   # noqa: BLE001
            log_every(m.a, "p977werr", 300, f"[P977] 外面等队长出错：{repr(ex977)[:80]}")
        # P675：队长在地铁图 369、我在 map 0，原来无限原地等。超过 120 秒就走到最近地铁口前 ~18 码（AreaTrigger 半径 10，不进门）
        # 等队长出来；超过 5 分钟每 2 分钟写一行 [P675] 队长在 369 已 N 秒，供 report 标注
        try:
            if _lmap == 369 and _mmap == 0 and party is not None:
                _t0 = getattr(party, "_p675_t0", None)
                if _t0 is None:
                    _t0 = party._p675_t0 = time.time()
                _el = time.time() - _t0
                if _el > 300:
                    log_every(m.a, "p675long", 120, f"[P675] [地铁] 队长在 369 已 {round(_el)} 秒，队员在 map 0 等")
                if _el > 120 and not m.st.get("combat") and not getattr(party, "_tram_active", False):
                    import tram as _tram675
                    _ent = min((_tram675.SW_IN, _tram675.IF_IN), key=lambda e: _tram675._d(m.pos, e))
                    _dd = _tram675._d(m.pos, _ent)
                    if _dd > 30 and _dd < 600:
                        _meet = _tram675._approach(m, _ent)
                        log_every(m.a, "p675go", 120, f"[P675] 队长在 369 已 {round(_el)} 秒，我走到地铁口前 {[round(_meet[0]), round(_meet[1])]}（离口 {round(_dd)} 码）等他出来")
                        goto(m.a, *_meet, tol=6, timeout=30, max_legs=2)
        except Exception as ex675:   # noqa: BLE001
            log_every(m.a, "p675err", 300, f"[P675] 队长在地铁图时的处理出错：{repr(ex675)[:80]}")
        time.sleep(2)
        return
    if party is not None and getattr(party, "_p675_t0", None) is not None:
        party._p675_t0 = None      # P675：同图了，重置「队长在 369」计时
    if _p936_follow_flight(m, party, lp):     # P936：队友已起飞、我没飞上，就自己飞去同一落地点，不走路追
        return
    if _hold and _hold[0] == m.name and time.time() < _hold[1] and lp and dist(m.pos, (lp["x"], lp["y"])) > MEET_DONE:
        # P126 第 3 条：去中点的路上有密集点，队长过来接，原地等（不追队长）
        # P286：00:09–00:14 Linyeshtwo 离队长 2183→1698 码一直停在这个分支，return 在 chase_fly（P280/P283）之前，
        # 全日志没有一条「[追队飞行]」。离队长 >CHASE_FLY_D 且有可用飞行点时先飞，飞不成才原地等
        _md = dist(m.pos, (lp["x"], lp["y"]))
        if _md > CHASE_FLY_D and not m.st.get("combat") and not m.st.get("flying"):
            try:
                if chase_fly(m, party, lp, _md):
                    return
            except Exception as ex:   # noqa: BLE001
                log_every(m.a, "chasefly_err", 300, f"[追队飞行] 出错：{repr(ex)[:80]}")
        try:
            # P591：meethold 原地等不查脚下的怪；P989：不在虚弱期也查（脚下刷怪点 / 怪群）
            if _wait_spot_safe(m, party, f"队长 {leader.name}", sick=res_sick_left(m) > 0):
                return
        except Exception as ex591m:   # noqa: BLE001
            log_every(m.a, "p591merr", 300, f"[P591] meethold 退开出错：{repr(ex591m)[:80]}")
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        log_every(m.a, "meethold", 60, f"去队长那边要经过密集点，原地等队长来接（离队长 {round(dist(m.pos, (lp['x'], lp['y'])))} 码）")
        time.sleep(2)
        return
    try:      # P762：追队飞行落地后路线下水：留在落地点等队长来接（队长走近到 P762_FAR_D 内或超时才放行 follow / 追队）
        _h762 = _p762_hold_active(m)
        if _h762 and lp and not m.st.get("combat") and not m.st.get("flying"):
            _ld762 = dist(m.pos, (lp["x"], lp["y"]))
            if _ld762 <= P762_FAR_D:
                m._p762_hold = None
                log(m.a, f"[P762] 队长走近到 {round(_ld762)} 码，结束落地点留守，恢复跟随")
            else:
                if getattr(m, "_following", True):
                    m.a.call("stop_follow")
                    m._following = False
                if dist(m.pos, _h762[0]) > P762_HOLD_R and not T.in_wet_nogo(m.map, m.pos):
                    goto(m.a, _h762[0][0], _h762[0][1], _h762[0][2], tol=10, timeout=20, max_legs=2)
                log_every(m.a, "p762wait", 60, f"[P762] 离队长 {round(_ld762)} 码、路线下水，留在落地点 {[round(_h762[0][0]), round(_h762[0][1])]} "
                                              f"等队长来接（已等 {round(time.time() - _h762[1])} 秒）")
                time.sleep(2)
                return
    except Exception as ex762:   # noqa: BLE001
        log_every(m.a, "p762err2", 300, f"[P762] 落地点留守出错：{repr(ex762)[:100]}")
    if lp and dist(m.pos, (lp["x"], lp["y"])) > 8:
        lid = next((e["id"] for e in m.look(limit=60) if e["name"] == leader.name), None)
        if lid and (not party.target or not tgt_ok):
            # 用户 2026-11-20「法师还在原地，战士已经走了」：队长的集火目标早打完了（我这边看不到它），
            # 原来只要 party.target 还有值就不跟随，队长在 8–60 码时法师原地不动，走出 60 码才追
            m.a.call("follow", target=lid)              # 只在不打架的时候跟随
            m._following = True
        else:
            if dist(m.pos, (lp["x"], lp["y"])) > 60:
                # P686：我或队长在地铁地图 369 里时坐标不在同一张图，距离是假值（63,2487 vs 队长 map 0 = 8643 码），
                # 不比较 d、不追队飞行、不读炉石；出站由 tram.rescue 负责（P674 120 秒后读炉石兜底）
                try:
                    if _p686_xmap(m, leader):
                        log_every(m.a, "p686xmap", 60, f"[P686] 原因=map 不同（我 map={m.map}，队长 map={leader.map}），不按坐标算离队长距离，不追队 / 不读炉石")
                        time.sleep(2)
                        return
                except Exception as ex686:   # noqa: BLE001
                    log_every(m.a, "p686err", 300, f"[P686] map 检查出错：{repr(ex686)[:80]}")
                _d = dist(m.pos, (lp['x'], lp['y']))
                # 第 40 轮：法师 19:04–19:14 在 Wetlands 墓地复活后追队长，每次都在 (-3380,-2421) 被围死（9 次）。
                # DEATHLOOP_WIN_S 内在 DEATHLOOP_R 码内死了 ≥DEATHLOOP_N 次：不再自己追，原地（墓地）等队长走到 MEET_DONE 内
                _ds = [x for x in getattr(m, "_death_spots", []) if time.time() - x[0] < DEATHLOOP_WIN_S]
                # P290：00:26:37 / 00:30:40 Linyeshfive 追队两次死在 Riverpaw 营地 (-10098,586) / (-9962,523)，相距 150 码，
                # 超过 DEATHLOOP_R=60 所以死亡循环没判中。10 分钟内 170 码内死 ≥2 次也算死亡循环
                _p290 = sum(1 for x in _ds if time.time() - x[0] < 600 and dist(x[1], _ds[-1][1]) < 170) >= 2
                # 用户 2026-11-25「最近死的有点多」：05:12–05:32 战士 / 盗贼在 Lakeshire 墓地复活后轮流追队长，
                # 都死在 (-9040..-9160, -2046..-2189) 的 Redridge Brute 一带（5 次，死时离队友 113–183 码）。
                # 原来只数自己的死亡点，两人轮流死就判不中。队友 10 分钟内死在我上次死亡点 170 码内的也算上
                _team = 0
                if _ds:
                    for _y in party.members:
                        _team += sum(1 for x in getattr(_y, "_death_spots", [])
                                     if time.time() - x[0] < 600 and dist(x[1], _ds[-1][1]) < 170)
                if _team >= 2 and not _p290:
                    _p290 = True
                    log_every(m.a, "deathloop_team", 300, f"[死亡循环] 10 分钟内全队在我上次死亡点 170 码内死了 {_team} 次，"
                                                          "不再自己追队长")
                _dl_hit = bool(_d > MEET_DONE and (len(_ds) >= 2 or _team >= 2) and (_p290 or (len(_ds) >= DEATHLOOP_N and
                        sum(1 for x in _ds if dist(x[1], _ds[-1][1]) < DEATHLOOP_R) >= DEATHLOOP_N)))
                # P584：23:10–23:19 Linyeshfive 的 [死亡循环] 原地等队长没有时间上限，等了约 9.5 分钟。
                # 和 P158 / P468 / P493 一样上限 300 秒；超时先试炉石（P545），不行就放行后面的追队逻辑（P158 计时接着算，不重置）
                if _dl_hit:
                    try:
                        if _p584_dl_expired(m):
                            _dl_hit = False
                            if _p545_hearth(m, party, lp, _d):
                                return
                    except Exception as ex:   # noqa: BLE001
                        log_every(m.a, "p584err", 300, f"[P584] 出错：{repr(ex)[:80]}")
                if _dl_hit:
                    if getattr(m, "_following", True):
                        m.a.call("stop_follow")
                        m._following = False
                    # P138 第 3 条：等待点离最近死亡点 <150 码时，先朝队长方向退到离死亡点 160 码外再等
                    _dp = _ds[-1][1]
                    # P961：虚弱期（复活后 10 分钟内、虚弱未满）人已在灵魂医者处，P774 / P835 要求留在复活点；
                    # 原来这里先把人退到离死亡点 160 码外（20:54:12 离医者 487 码，进营地危险区被打）。
                    # 解除：虚弱结束 / 复活超 10 分钟 / _wait_spot_safe 判有怪（下面照旧退）；不满足条件时走原来的退点逻辑
                    _p961 = False
                    try:
                        if res_sick_left(m) > 0 and time.time() - getattr(m, "_healer_res_t", 0) < 600:
                            _p961 = True
                            _p944_note_hold(m, party)      # P961：留守起点连续登记，队长 P944 据此起算
                            log_every(m.a, "p961", 60, f"[P961] 虚弱期（还剩 {round(res_sick_left(m))} 秒）[死亡循环] 等待点不退到离死亡点 160 码外，"
                                                       f"留在复活点（离死亡点 {round(dist(m.pos, _dp))} 码）")
                    except Exception as ex961:   # noqa: BLE001
                        log_every(m.a, "p961err", 300, f"[P961] 出错：{repr(ex961)[:100]}")
                    if not _p961 and dist(m.pos, _dp) < 150 and time.time() - getattr(m, "_dl_move_t", 0) > 120:
                        m._dl_move_t = time.time()
                        _dd = dist((lp["x"], lp["y"]), _dp)
                        # P139 第 2 条：队长离死亡点 ≤160 码时原来整段不执行（等待点 12 次都没退）。
                        # 改成：队长够远就朝队长方向退；否则从死亡点朝自己这边（重合时朝队长）退到 170 码外
                        if _dd > 160:
                            _f = 160.0 / _dd
                            _tx, _ty = _dp[0] + (lp["x"] - _dp[0]) * _f, _dp[1] + (lp["y"] - _dp[1]) * _f
                        else:
                            _vx, _vy = m.pos[0] - _dp[0], m.pos[1] - _dp[1]
                            if (_vx * _vx + _vy * _vy) ** 0.5 < 5:
                                _vx, _vy = lp["x"] - _dp[0], lp["y"] - _dp[1]
                            _vn = max((_vx * _vx + _vy * _vy) ** 0.5, 1.0)
                            _tx, _ty = _dp[0] + _vx / _vn * 170, _dp[1] + _vy / _vn * 170
                        log(m.a, f"[死亡循环] 等待点离死亡点 {round(dist(m.pos, _dp))} 码（队长离死亡点 {round(_dd)} 码），先退到 "
                                 f"{[round(_tx), round(_ty)]}（离死亡点 ≥160 码）再等")
                        m.a._no_attack_until = time.time() + 15
                        try:
                            goto(m.a, _tx, _ty, m.pos[2], tol=10, timeout=40, max_legs=2)
                        except Exception:   # noqa: BLE001
                            pass
                        return
                    if _wait_spot_safe(m, party, f"队长 {leader.name}", sick=res_sick_left(m) > 0):   # P591：虚弱期 1 只怪也退
                        return
                    m._wait_leader_t = time.time()      # 让队长知道「我在等你来接」，免得两边互等
                    log_every(m.a, "deathloop", 60, f"[死亡循环] {round(DEATHLOOP_WIN_S / 60)} 分钟内在 "
                              f"{[round(v) for v in _ds[-1][1][:2]]} 附近死了 {len(_ds)} 次，不再自己追队长，"
                              f"原地等队长来接（离队长 {round(_d)} 码）")
                    time.sleep(2)
                    return
                # P280：23:41–23:54 Linyeshtwo / Linyeshfive 在 Elwynn / Stormwind 侧、队长在 Westfall（离 1650–1935 码），
                # 两人都开了 Dungar Longdrink ↔ Thor，却步行穿 Elwynn 北路死了两次。离队长 >1500 码、两头都有自己开过的
                # 飞行点（身边 FP_NEAR_START、队长附近 FP_NEAR_DEST 内）时先飞再走
                if _d > CHASE_FLY_D and not m.st.get("combat") and not m.st.get("flying"):
                    try:
                        if chase_fly(m, party, lp, _d):
                            return
                        # P622：>1500 码飞不成（飞行点没开 / 落点太危险）：SOP A4 说落单者自己炉石，不步行；炉石点比现在近 500 码以上才读
                        if _p545_hearth(m, party, lp, _d, force=True):
                            return
                    except Exception as ex:   # noqa: BLE001
                        log_every(m.a, "chasefly_err", 300, f"[追队飞行] 出错：{repr(ex)[:80]}")
                # P782：队长 P679 对 >600 码的人「不回头接，让他自己追」，落单者 600–1500 码单人步行穿海岸 28 级 Bluegill 区
                # （09:13 / 09:30 各死一次）。这一段（>1500 码的上面已处理）改成：飞行（起点上限放宽到 P782_START_D，且去起点的路线不密）
                # → 炉石 → 路线有密集点 / 死亡簇就原地等队长，最多 P782_WAIT_S 秒，超时放行后面的追队逻辑
                if P679_SKIP_D < _d <= CHASE_FLY_D and not m.st.get("combat") and not m.st.get("flying") \
                        and (m.st.get("life") or {}).get("state", "alive") == "alive":
                    try:
                        m._p782_start = P782_START_D
                        try:
                            _fly782 = chase_fly(m, party, lp, _d)
                        finally:
                            m._p782_start = 0
                        if _fly782:
                            log_every(m.a, "p782fly", 120, f"[P782] 离队长 {round(_d)} 码（>{P679_SKIP_D}，队长不回头接），改走追队飞行，不步行")
                            return
                        if _p545_hearth(m, party, lp, _d, force=True):
                            log_every(m.a, "p782hearth", 120, f"[P782] 离队长 {round(_d)} 码飞不成，已读炉石，不步行")
                            return
                        _hit782 = _line_dense(m, party, m.pos, (lp["x"], lp["y"], lp["z"]))
                        if _hit782:
                            _w782 = getattr(m, "_p782_since", None)
                            if _w782 is None or time.time() - getattr(m, "_p782_t", 0) > 120:
                                _w782 = time.time()
                                m._p782_since = _w782
                            m._p782_t = time.time()
                            try:      # P982：落单等待累计计时。P782 的 120 秒空档会把计时归零（08:50 已等 400 秒，08:58 又从 0 起），
                                      # 改成：只有离队长距离缩短 ≥50 码、或离开等待 >600 秒才归零；累计 ≥600 秒请队长回头接（限 1 次/15 分钟）
                                _n982 = time.time()
                                _t982 = getattr(m, "_p982_t0", None)
                                if _t982 is None or _n982 - getattr(m, "_p982_last", 0) > 600 or _d <= getattr(m, "_p982_d0", _d) - 50:
                                    _t982, m._p982_t0, m._p982_d0 = _n982, _n982, _d
                                m._p982_last = _n982
                                if _t982 < _w782:
                                    _w782 = _t982
                                    m._p782_since = _w782
                                if _n982 - _t982 >= 600 and _n982 - getattr(m, "_p982_fetch_t", 0) > 900:
                                    m._p982_fetch_t = _n982
                                    party.__dict__.setdefault("_stuck_pick", {})[m.name] = _n982     # 队长按「困住的人」回头接，不受 600 码门槛限制
                                    party.__dict__.setdefault("_pickup_t", {}).pop(m.name, None)
                                    log(m.a, f"[P982] 落单等待累计 {round(_n982 - _t982)} 秒（离队长 {round(_d)} 码），请队长回头接我（解除 P679 的 600 码门槛，15 分钟内有效）")
                                if _wait_spot_safe(m, party, f"队长 {leader.name}"):     # P982：等待点 30 码内有 ≥2 只敌对怪 / 在怪群旁，先退开再等
                                    log_every(m.a, "p982move", 60, "[P982] 落单等待点在怪旁，已先退开")
                                    return
                            except Exception as ex982:   # noqa: BLE001
                                log_every(m.a, "p982err", 300, f"[P982] 等待上限处理出错：{repr(ex982)[:80]}")
                            _w782max = P782_WAIT_S
                            if time.time() - _w782 >= P782_WAIT_S and not _p799_has_exit(m, party, (lp["x"], lp["y"]), _d):
                                _w782max = P799_WAIT_MAX    # P799：无飞行 / 炉石出口，420 秒到了也不步行穿怪，继续等队长来接（硬上限 900）
                                log_every(m.a, "p799wait", 120, f"[P799] P782 已等 {round(time.time() - _w782)} 秒仍无飞行 / 炉石出口，继续原地等队长（上限 {P799_WAIT_MAX}）")
                            if time.time() - _w782 < _w782max:
                                try:      # P965：22:25–22:27 出本落点是营中心，P782 在圈中心站 114 秒被围死；等之前先走出圈（找不到干净点才原地等）
                                    if _camp_hot_long(m.map, (m.pos[0], m.pos[1])) >= 2 or dist(m.pos, P948_ENT) <= 200:
                                        if _p651_leave_hot(m, party, lp):
                                            log_every(m.a, "p965leave", 30, "[P965] P782 等人前自己在营地热圈 / 入口 200 码内，先走出圈再等")
                                            return
                                except Exception as ex965:   # noqa: BLE001
                                    log_every(m.a, "p965leaveerr", 300, f"[P965] 等人前出圈出错：{repr(ex965)[:80]}")
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                log_every(m.a, "p782wait", 60, f"[P782] 离队长 {round(_d)} 码，飞行 / 炉石都用不了，路线 {_hit782[1]}，"
                                                               f"不步行，原地等队长来接（已等 {round(time.time() - _w782)} 秒，最多 {P782_WAIT_S}）")
                                time.sleep(2)
                                return
                    except Exception as ex782:   # noqa: BLE001
                        m._p782_start = 0
                        log_every(m.a, "p782err", 300, f"[P782] 落单处理出错：{repr(ex782)[:80]}")
                # P468：20:54 / 21:01 牧师离队长 1800–2400 码单人步行追队，穿 Moonbrook / Riverpaw 圈连死 2 次，队长（P363）也在原地等。
                # 离队长 >CHASE_WALK_MAX 码、30 分钟内自己死过：不单人步行追，原地等队长来接，最多等 CHASE_WALK_WAIT_S 秒（免得互等）
                if _d > CHASE_WALK_MAX and not m.st.get("combat") and not m.st.get("flying"):
                    _rec = [x for x in getattr(m, "_death_spots", []) if time.time() - x[0] < 1800]
                    if _rec and _p545_hearth(m, party, lp, _d):     # P545：这一带连死 ≥2 次先读炉石，不潜行穿怪群
                        return
                    # 主会话 2026-11-27 02:28：牧师 / 战士在 Duskwood 灵魂医者复活，今晚各死 4–5 次，P545 只数 30 分钟内 200 码 ≥2 次、
                    # 又要求炉石点比现在离队长近 500 码（队长在 Elwynn 学技能，炉石点 Lakeshire 不算近），一直不读，P468 等完照样步行穿怪区。
                    # 在 Duskwood 复活、30 分钟内死过、炉石点就是队伍据点时直接读炉石回据点等队伍
                    if _rec and (m.st.get("zone") == "Duskwood") and getattr(party, "home", None) \
                            and (m.st.get("life") or {}).get("state", "alive") == "alive" \
                            and time.time() - getattr(m, "_p530_hearth_t", 0) > 1800:
                        m._p530_hearth_t = time.time()
                        r = m.a.call("use_item", item="Hearthstone")
                        if not (isinstance(r, dict) and r.get("error")):
                            log(m.a, f"[P468] 在 Duskwood 复活、30 分钟内死过，离队长 {round(_d)} 码，不步行穿怪区，"
                                     f"读炉石回 {getattr(party, 'home_name', '据点')} 等队伍")
                            time.sleep(13)
                            m.status()
                            return
                    if _rec and _sneak_chase(m, _d, "P468 30 分钟内死过", lp=lp):
                        _rec = []
                    if _rec:
                        _w0 = getattr(m, "_p468_since", None)
                        if _w0 is None or time.time() - getattr(m, "_p468_t", 0) > 120:
                            _w0 = time.time()
                            m._p468_since = _w0
                        m._p468_t = time.time()
                        if time.time() - _w0 < CHASE_WALK_WAIT_S:
                            if getattr(m, "_following", True):
                                m.a.call("stop_follow")
                                m._following = False
                            try:      # P989：P468 原地等之前查脚下刷怪点 / 怪群
                                if _wait_spot_safe(m, party, f"队长 {leader.name}（P468）", sick=res_sick_left(m) > 0):
                                    return
                            except Exception as ex989:   # noqa: BLE001
                                log_every(m.a, "p989err468", 300, f"[P989] P468 等待点检查出错：{repr(ex989)[:80]}")
                            log_every(m.a, "p468wait", 60, f"[P468] 离队长 {round(_d)} 码，30 分钟内已死 {len(_rec)} 次，不单人步行追，"
                                                          f"原地等队长来接（已等 {round(time.time() - _w0)} 秒，最多 {CHASE_WALK_WAIT_S}）")
                            time.sleep(2)
                            return
                # P126 第 2 条：17:37 牧师 71% 血、39 蓝追 934 码，路上两次被打到 37%，17:42 死在农场。
                # 远距离追队前（以及追的途中）先按自己的 REST_HP / REST_MANA 回复，治疗蓝 <30% 也先回
                # P794：Linyeshfive 11:28 以 24% 血、离队长 115 码追队被围死（原门槛 >150 码不管）。
                # 30–150 码：血 <min(REST_HP,60)% 或蓝 <REST_MANA 且无怪打自己、队友没在打架时也先回复再追
                _p794_near = False
                try:
                    _p794_near = 30 < _d <= 150 and not any(x.st.get("combat") for x in party.members if x is not m)
                except Exception:   # noqa: BLE001
                    _p794_near = False
                if (_d > 150 or _p794_near) and not m.st.get("combat"):
                    _hp_th, _mn_th = RC.param(m, "REST_HP", 55), RC.param(m, "REST_MANA", 35)
                    if m.cls in C.HEALS:
                        _mn_th = max(_mn_th, 30)
                    if _d <= 150:
                        _hp_th = min(_hp_th, 60)
                    _pw = m.st.get("power") or {}
                    if m.st.get("hp_pct", 100) < _hp_th or (_pw.get("type") == "mana" and _pw.get("pct", 100) < _mn_th):
                        if _d <= 150:
                            log_every(m.a, "p794", 60, f"[P794] 离队长 {round(_d)} 码、血蓝不足，先回复再追")
                        log_every(m.a, "chaserest", 60, f"离队长 {round(_d)} 码，先回血回蓝再追"
                                                        f"（hp {m.st.get('hp_pct')}% / {_pw.get('type')} {_pw.get('pct')}%）")
                        if getattr(m, "_following", True):
                            m.a.call("stop_follow")
                            m._following = False
                        m.rest(_hp_th, _mn_th)
                        return
                # P158：Linyeshfour 03:48–03:55 复活（虚弱）后单人追队长 819 码，穿营地 / 农场 7 分钟连死 3 次。
                # 复活虚弱或刚复活的人，离队长 >300 码且直线上有密集点 / 死亡点簇（含 CAMP_ZONES）就原地等，
                # 等队长过去接（汇合逻辑）；互等满 P158_WAIT_S 秒后照样追，避免两边都不动
                # 第 63 轮 g9（Linyeshfive 07:09 / 07:12 / 07:14 连续在 (-10260,550) 狼群旁复活后立刻追队，离队长只有 157–203 码，
                # 不到 300 码所以 P158 没管）：刚复活、30 分钟内在自己 150 码内死过时，>100 码也走 P158 的等待
                _near_death = any(time.time() - x[0] < 1800 and dist(x[1], m.pos) < 150
                                  for x in getattr(m, "_death_spots", []))
                # P181：11:02 法师在灵魂医者复活（复活虚弱）后追队 257 码，路线穿过 Dust Devil 出没点，被围死。
                # 离队长 >150 码、路线（含起点）150 码内有高级/稀有怪最近出没点，也走 P158 的原地等
                _spot_hit = None
                if _d > 150 and (res_sick_left(m) > 0 or getattr(m, "_post_res", False)):
                    try:
                        for _i in range(0, int(_d // 40) + 1):
                            _k = min(1.0, _i * 40.0 / _d)
                            _pp = (m.pos[0] + (lp["x"] - m.pos[0]) * _k, m.pos[1] + (lp["y"] - m.pos[1]) * _k)
                            if _near_strong_spot(party, _pp, STRONG_SPOT_R):
                                _spot_hit = (_pp, "路线 / 起点在高级怪出没点附近")
                                break
                    except Exception:   # noqa: BLE001
                        _spot_hit = None
                    # P186：11:22 法师 71% 血灵魂医者复活，离队长 160 码，灵魂医者离出没点 227 码，P181 的路线检查没命中，
                    # 虚弱期间照样规划路线追队。用户要求复活虚弱期间不追队：离队长 >150 码一律走 P158 原地等
                    if not _spot_hit and res_sick_left(m) > 0:
                        _spot_hit = (m.pos, "复活虚弱期间离队长 >150 码不单人追（P186）")
                # P204：17:19 / 17:21 法师不在复活虚弱期（落单）离队长 507 / 418 码追队，路线穿怪群连死两次。
                # 离队长 >400 码的落单者也走 P158 的密度检查和原地等（不限复活虚弱）
                if (_d > 300 or (_d > 100 and _near_death) or _spot_hit) and (res_sick_left(m) > 0 or getattr(m, "_post_res", False) or _d > 400):
                    try:
                        _hit = _line_dense(m, party, m.pos, (lp["x"], lp["y"], lp["z"]))
                        if not _hit and _spot_hit:
                            _hit = _spot_hit
                        if not _hit and _near_death and _d <= 300:
                            _hit = (m.pos, "复活点 150 码内 30 分钟内死过")
                        if not _hit:
                            for _i in range(1, int(_d // 40) + 1):
                                _k = _i * 40.0 / _d
                                _pp = (m.pos[0] + (lp["x"] - m.pos[0]) * _k, m.pos[1] + (lp["y"] - m.pos[1]) * _k)
                                if _in_camp_zone(m.map, _pp):
                                    _hit = (_pp, "路线穿过营地危险区")
                                    break
                    except Exception:   # noqa: BLE001
                        _hit = None
                    # P255：21:14–21:20 Linyeshtwo / Linyeshthree 离队长 1328 / 1131 码单人追队，直线检查没命中，
                    # 实际导航路线穿 Riverpaw 营地 / Mangy Wolf 区，绷带 0 在复活虚弱期被杀。离队长 >800 码时
                    # 再用导航路线（不是直线）扫一遍静态危险圈，命中就也走 P158 原地等，且不被 P254 的 60 秒缩短
                    # P255 扩展（第 112 轮）：21:39 Linyeshfive 离队长 389 码、21:42 Linyeshtwo 离队长 746 码追队，
                    # 因为只在 >800 码才扫导航路线而没被拦，Defias Cutpurse 一带连死 2 人。阈值降到 300 码，
                    # 并沿导航路线每段用 _line_dense 查密集点 / 死亡点簇（不只查静态圈）
                    _p255 = False
                    if not _hit and _d > 300 and _lib._nav and m.map == 0:
                        try:
                            _np = _lib._nav.find_path(m.map, tuple(m.pos[:3]), (lp["x"], lp["y"], lp["z"]))
                            _zh = _lib._trail_hits_zone(m.map, list(_np or []), tuple(m.pos[:3]), strict_start=True) if _np else None
                            if _zh:
                                _hit = (_zh[2], f"P255 导航路线穿过危险圈 {[round(v) for v in _zh[0]]}（离队长 {round(_d)} 码）")
                                _p255 = True
                            elif _np and len(_np) > 1:
                                _prev = tuple(m.pos[:3])
                                for _wp in list(_np)[::2] + [_np[-1]]:
                                    _dh = _line_dense(m, party, _prev, tuple(_wp[:3]))
                                    if _dh:
                                        _hit = (_dh[0], f"P255 导航路线上 {_dh[1]}（离队长 {round(_d)} 码）")
                                        _p255 = True
                                        break
                                    _prev = tuple(_wp[:3])
                        except Exception:   # noqa: BLE001
                            pass
                    # P271：22:50:21 法师（离队长 581 码）和 22:52:42 潜行者（712 码）单人追队，路线沿 Westfall 水边穿过
                    # 2–3 只 Murloc / Riverpaw 的点，30 秒内满血被围死。有治疗时单点上限是 2，2 只怪的点放行了；
                    # 落单（离队长 >400 码）追队没有人接应，沿直线每 40 码查一次，30 码内 ≥2 只就算命中，原地等队长来接
                    if not _hit and _d > 400:
                        try:
                            for _i in range(1, int(_d // 40) + 1):
                                _k = _i * 40.0 / _d
                                _pp = (m.pos[0] + (lp["x"] - m.pos[0]) * _k, m.pos[1] + (lp["y"] - m.pos[1]) * _k, m.pos[2])
                                _c = _spot_crowd(m, _pp)
                                if _c >= 2:
                                    _hit = (_pp, f"P271 落单追队，路线点 {CROWD_R} 码内 {_c} 只怪")
                                    break
                        except Exception:   # noqa: BLE001
                            pass
                    if _hit and _sneak_chase(m, _d, _hit[1], lp=lp):
                        _hit = None
                    if _hit:
                        _t0 = getattr(m, "_p158_since", None) or time.time()
                        # P591：01:22 / 01:45 复活虚弱者等待计时沿用上一轮的旧起点（P585），一进来就判「等满」放行单人追队。
                        # 每次新的复活虚弱（_res_sick_until 变了）把等待起点重置为现在
                        try:
                            _u591 = getattr(m, "_res_sick_until", 0) or 0
                            if res_sick_left(m) > 0 and abs(_u591 - getattr(m, "_p591_until", 0)) > 5:
                                m._p591_until = _u591
                                _t0 = time.time()
                        except Exception:   # noqa: BLE001
                            pass
                        # P585：人死着 / 不在追队时 follower_tick 不跑，旧的 _p158_since 不会被清（else 分支清零要靠 tick），
                        # 复活后第一次命中就判「等满」直接追队。距上次命中 >120 秒就是新一轮等待，起点重置为现在
                        try:
                            # P676：_p158_hit_t 缺失（进程内第一次命中，缺省 0 会算出 Unix 时间戳差）不是「距上次命中很久」：
                            # 已有 _p158_since 就保留起点；没有就本来就是现在。日志里写「无上次命中记录」并带 id(m) / 有无 since 以便查丢失原因
                            _ht676 = getattr(m, "_p158_hit_t", None)
                            if _ht676 is None:
                                if not getattr(m, "_p158_since", None):
                                    _t0 = time.time()
                                log_every(m.a, "p676", 60, f"[P676] 无上次 P158 命中记录（id(m)={id(m)}，_p158_since={'有' if getattr(m, '_p158_since', None) else '无'}），"
                                          f"等待起点{'沿用' if getattr(m, '_p158_since', None) else '从现在算'}，离队长 {round(_d)} 码")
                            elif time.time() - _ht676 > 120:
                                _t0 = time.time()
                                log_every(m.a, "p585", 60, f"[P585] 距上次 P158 命中已 {round(time.time() - _ht676)} 秒（含死亡期），等待计时重置，离队长 {round(_d)} 码")
                            elif res_sick_left(m) > 0 and _d > 150:
                                log_every(m.a, "p585w", 60, f"[P585] 复活虚弱剩 {round(res_sick_left(m))} 秒，离队长 {round(_d)} 码，已等 {round(time.time() - _t0)} 秒")
                        except Exception:   # noqa: BLE001
                            pass
                        m._p158_since = _t0
                        m._p158_hit_t = time.time()
                        # P238：队长也在原地等掉队的人（party.far_since 已置位）就是两边互等（12:41–12:45 Linyeshfive
                        # 与队长互等 ≥4 分钟），追队的人不陪满 240 秒，等 120 秒就放行
                        # P254：21:12–21:14 队长「[等人]」与队员「[P158]」互等 ≥2 分钟、60 分钟经验 213：队长也在等时缩到 60 秒
                        _wait_cap = P158_WAIT_S if not getattr(party, "far_since", None) else min(P158_WAIT_S, 60)
                        if _p255:
                            _wait_cap = P158_WAIT_S         # P255：路线穿危险圈的远途追队不缩短等待
                        # P503：11-25 03:47–03:50 Linyeshtwo 路线 (-9379,-2610) 30 码内 3 只怪（治疗上限 2），队长也在等所以
                        # P254 把等待缩到 60 秒，等 83 秒就放行单人追队，03:50:06 被 Murloc 围死。路线已判为怪群 / 死亡点簇时
                        # 不缩短（同 P440 的等满再重规划），等满 P158_WAIT_S 秒
                        if any(_k503 in str(_hit[1]) for _k503 in ("只，", "死亡点", "营地", "高级", "密集点")):
                            _wait_cap = P158_WAIT_S
                        # P347：15:35 潜行者复活（hp 49%、耐久 20%）等满 60 秒就单人追队，15:38 死在 Elwynn。
                        # 复活虚弱 / 刚复活（_post_res）/ 血量 <80% 的人不缩短等待，等满 P158_WAIT_S
                        if res_sick_left(m) > 0 or getattr(m, "_post_res", False) or (m.st.get("hp_pct", 100) or 100) < 80:
                            _wait_cap = P158_WAIT_S
                            if res_sick_left(m) > 0 and _d > 500:
                                _wait_cap = max(P158_WAIT_S, 330)   # P411：比队长的 P363 上限（300 秒）多等一点，让队长先来接
                            elif res_sick_left(m) > 0:
                                _wait_cap = max(_wait_cap, 300)     # P591：虚弱期统一等 300 秒（原 240）
                        if time.time() - _t0 < _wait_cap:
                            if _p651_leave_hot(m, party, lp):    # P651：在营地圈热点 / 动态圈内不原地等，先走到圈外再等
                                return
                            if getattr(m, "_following", True):
                                m.a.call("stop_follow")
                                m._following = False
                            m._p622_wait = (_t0, time.time())    # P622：等待中标记，grab_followers 据此不把我当步行的人
                            try:
                                if res_sick_left(m) > 0 and _wait_spot_safe(m, party, f"队长 {leader.name}", sick=True):   # P591：P158 原地等也查脚下的怪
                                    return
                            except Exception as ex591p:   # noqa: BLE001
                                log_every(m.a, "p591perr", 300, f"[P591] P158 等待退开出错：{repr(ex591p)[:80]}")
                            # P690：原文写死「复活后」「满 N 秒照样追」，没死过的落后者也打这句，且满 N 秒后 P440 可能续等到 P558_MUTUAL_MAX，两条日志矛盾
                            log_every(m.a, "p158wait", 60, f"[P158] 落后队长 {round(_d)} 码，路线经过 "
                                      f"{[round(v) for v in _hit[0][:2]]}（{_hit[1]}），不单人追，原地等队长来接"
                                      f"（已等 {round(time.time() - _t0)} 秒，满 {_wait_cap} 秒后复查路线怪数，"
                                      f"仍超上限则由 P440 续等，最多 {P558_MUTUAL_MAX} 秒）")
                            idle_chores(m, party, force=True)    # 原地等队长来接：顺手回血、整理背包
                            if _wait_group_hunt(m, party, any_mob=True):       # P558：不只任务怪。用户 2026-11-25：等的时候身边有队友、有打得过的任务怪就先打
                                return
                            time.sleep(3)
                            return
                        # P591：虚弱期等满上限后路线仍危险：先试追队飞行、炉石，都不行就继续等（虚弱最多 10 分钟，自然结束），不步行穿过去
                        try:
                            if res_sick_left(m) > 0 and not m.st.get("combat"):
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                if chase_fly(m, party, lp, _d) or _p545_hearth(m, party, lp, _d):
                                    log(m.a, f"[P591] 虚弱期等满 {round(time.time() - _t0)} 秒，路线仍危险（{_hit[1]}），改飞行 / 炉石，不步行")
                                    return
                                log_every(m.a, "p591wait", 60, f"[P591] 虚弱期（剩 {round(res_sick_left(m))} 秒）路线仍危险（{_hit[1]}），"
                                          f"飞行 / 炉石都用不了，不步行，继续原地等（虚弱结束后再追）")
                                if _wait_spot_safe(m, party, f"队长 {leader.name}", sick=True):
                                    return
                                idle_chores(m, party, force=True)
                                time.sleep(3)
                                return
                        except Exception as ex591:   # noqa: BLE001
                            log_every(m.a, "p591err", 300, f"[P591] 判断出错：{repr(ex591)[:80]}")
                        # P365：17:16–17:22 Linyeshfive 等满 240 秒后照样追，穿过 9 人次死亡的 (-10700~-10150, 250~900) 带，
                        # 17:22:32 死在 (-10235,566)。到时限时沿直线每 100 码查一次，100 码内 30 分钟有 ≥3 条死亡记录就继续等，
                        # 最多等到 900 秒（队长炉石 / 来接 / 死亡簇冷却后再追）
                        try:
                            _dead_n = 0
                            _steps = int(min(_d, 1500) // 100)
                            for _i in range(0, _steps + 1):
                                _k = min(1.0, _i * 100.0 / max(_d, 1.0))
                                _qx = m.pos[0] + (lp["x"] - m.pos[0]) * _k
                                _qy = m.pos[1] + (lp["y"] - m.pos[1]) * _k
                                _dead_n = max(_dead_n, _recent_deaths_near(_qx, _qy, 1800, 100))
                            if _dead_n >= 3 and time.time() - _t0 < P558_MUTUAL_MAX and not _p693_released(m, party):     # P558：900 → 600；P693：队长点名后放行
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                log_every(m.a, "p365wait", 60, f"[P365] 路线上 100 码内 30 分钟有 {_dead_n} 条死亡记录，"
                                          f"等满 {_wait_cap} 秒也不单人追（已等 {round(time.time() - _t0)} 秒，最多 {P558_MUTUAL_MAX} 秒）")
                                time.sleep(3)
                                return
                        except Exception:   # noqa: BLE001
                            pass
                        # P440：15:40 P158 互等满 240 / 330 秒后，Linyeshthree（路线 30 码内 7 只怪）和 Linyeshfive（4 只）
                        # 照样单人追队，治疗上限是 2。队长已在 15:40:28 复活并炉石回城镇。互等超时后沿直线每 40 码查一次，
                        # 30 码内怪数 > 上限（无治疗 1、有治疗 2）就不单人穿怪群：炉石绑点离队长 ≤600 码且能读就读炉石回去汇合，
                        # 读不了（冷却 / 战斗 / 绑在别处）就继续等，最多等到 900 秒
                        try:
                            _lim440 = 1 if _no_healer(party) else 2
                            _crowd440 = None
                            for _i in range(1, int(min(_d, 1500) // 40) + 1):
                                _k = _i * 40.0 / _d
                                _pp = (m.pos[0] + (lp["x"] - m.pos[0]) * _k, m.pos[1] + (lp["y"] - m.pos[1]) * _k, m.pos[2])
                                _c = _spot_crowd(m, _pp)
                                if _c > _lim440:
                                    _crowd440 = (_pp, _c)
                                    break
                            if _crowd440 and time.time() - _t0 < P558_MUTUAL_MAX and not _p693_released(m, party):     # P558：900 → 600；P693：队长点名后放行
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                _hs = False
                                if party.home and dist(party.home, (lp["x"], lp["y"])) <= 600 \
                                        and not getattr(party, "_hearth_block", None) and not m.st.get("combat") \
                                        and time.time() - getattr(m, "_p440_hs_t", 0) > 120:
                                    m._p440_hs_t = time.time()
                                    _r = m.a.call("use_item", item="Hearthstone")
                                    _hs = not (isinstance(_r, dict) and _r.get("error"))
                                    log(m.a, f"[P440] 路线 {[round(v) for v in _crowd440[0][:2]]} {CROWD_R} 码内 {_crowd440[1]} 只怪"
                                             f"（上限 {_lim440}），不单人追队，{'读炉石回城镇汇合' if _hs else '炉石读不了，继续等'}")
                                    if _hs:
                                        time.sleep(13)
                                        return
                                try:      # P989：P440 续等之前查脚下刷怪点 / 怪群
                                    if _wait_spot_safe(m, party, f"队长 {leader.name}（P440）", sick=res_sick_left(m) > 0):
                                        return
                                except Exception as ex989:   # noqa: BLE001
                                    log_every(m.a, "p989err440", 300, f"[P989] P440 等待点检查出错：{repr(ex989)[:80]}")
                                log_every(m.a, "p440wait", 60, f"[P440] 路线 {CROWD_R} 码内 {_crowd440[1]} 只怪（上限 {_lim440}），"
                                          f"已过 {_wait_cap} 秒基础等待，怪数仍超上限，续等不单人追（已等 {round(time.time() - _t0)} 秒，最多 {P558_MUTUAL_MAX} 秒）")   # P690
                                time.sleep(3)
                                return
                        except Exception:   # noqa: BLE001
                            pass
                    else:
                        # P204：路线重算后一时没命中不清零等待计时（17:17 等了 60 秒、17:18 重算就放行追队）；120 秒内没再命中才清
                        if time.time() - getattr(m, "_p158_hit_t", 0) > 120:
                            m._p158_since = None
                else:
                    if time.time() - getattr(m, "_p158_hit_t", 0) > 120:
                        m._p158_since = None
                try:
                    if self_repair_first(m):        # P262：自己耐久不足先修，不等队长下令
                        return
                except Exception as ex:   # noqa: BLE001
                    log(m.a, "P262 自修出错:", repr(ex)[:80])
                try:    # P751：同处 10 分钟内 ≥3 次被高等级区守卫退回，不再自己追（追队路线又进同一区），让队长回头接，最多等 600 秒
                    _h751 = m.__dict__.get("_p751_hold")
                    if _h751 and time.time() < _h751[2] and dist((m.pos[0], m.pos[1]), (_h751[0], _h751[1])) < 300:
                        party.__dict__.setdefault("_pickup_t", {})[m.name] = 0
                        log_every(m.a, "p751hold", 60, f"[P751] 在 ({round(_h751[0])},{round(_h751[1])}) 一带被高等级区退回 ≥3 次，不再自己追队，等队长回头接（离队长 {round(_d)} 码）")
                        time.sleep(3)
                        return
                except Exception as ex751:   # noqa: BLE001
                    log_every(m.a, "p751herr", 300, f"[P751] 追队检查出错：{repr(ex751)[:80]}")
                if leader.map != m.map:      # P968：跨图时日志不写假距离（行为不变）
                    log_every(m.a, "chaseplan", 30, f"[P968] 队长在 map {leader.map}，本人在 map {m.map}，规划路线追上队长")
                else:
                    log_every(m.a, "chaseplan", 30, f"离队长 {round(_d)} 码，规划路线追上队长（{eta_txt(_d)}）")
                # P51 第 3 条：>400 码追了 10 分钟距离没缩短 100 码 → 自己走不到，让队长下次出发前回头接
                cs = getattr(m, "_chase", None)
                # P256：追队计时在复活后要重新算（21:11 日志写「追了 32 分钟」，实际复活只过 4 分钟）
                if cs and any(x[0] > cs[0] for x in getattr(m, "_death_spots", [])):
                    cs = m._chase = None
                # P418：追队计时只累计连续追队的时间。战斗 / 飞行 / 传送 / 逛城镇期间不会走到这里，
                # 中断超过 150 秒（goto 一次最多 60 秒）就重新计时（10:19 写「追了 41 分钟」，其中多数时间不在追）
                if cs and time.time() - getattr(m, "_chase_last", 0) > 150:
                    cs = m._chase = None
                m._chase_last = time.time()
                if _d > 400:
                    if not cs:
                        m._chase = (time.time(), _d)
                    elif time.time() - cs[0] > P530_CHASE_S and _d > cs[1] - 100:
                        # P530：追了 5 分钟距离没缩短 100 码（20:25–20:38 法师 5 次绕暴风城门外永久卡点 [-8967,334]）：
                        # 先试追队飞行，再试自己读炉石（炉石点比现在离队长近 500 码以上才读），都不行才等队长回头接
                        if _p530_unstick(m, party, lp, _d):
                            m._chase = None
                            return
                        if time.time() - cs[0] > 600:
                            log(m.a, f"追了 {round((time.time() - cs[0]) / 60)} 分钟还离队长 {round(_d)} 码，"
                                     f"按走不到处理，等队长回头接")
                            party.__dict__.setdefault("_pickup_t", {})[m.name] = 0
                            m._chase = (time.time(), _d)
                    elif time.time() - cs[0] > 600:
                        m._chase = (time.time(), _d)
                else:
                    m._chase = None
                if _follower_stuck(m, party, lp):
                    time.sleep(2)
                    return
                # P493：01:02:39 / 01:04:40 Linyeshfive 离队长 465 / 890 码落单追队，两次都死在危险区（北岸框 (-11079,1678)、
                # P252 圈 (-10811,1282)），相隔 3 分钟；01:05:24 P402 还写「不绕，照原路线走」。P158 / P255 / P468 的检查各有放行条件
                # （等满时限、P262 自修后重新计时等），最后一道闸放在真正 goto 之前：落单（>400 码）时导航路线或直线任一点落进静态危险圈
                # （lib.TRAIL_AVOID_ZONES / danger.NO_GO_ZONES，起点所在圈只算更靠近圈心的点）或营地危险区，就不发起追队，原地等队长来接，
                # 从第一次拦截起最多等 900 秒；等满才放行，避免互等
                if _d <= 400:
                    m._p493_since = None     # P494：离队长回到 400 码内，锁清零
                if _d > 400 and m.map == 0:
                    try:
                        _g = None
                        _np493 = None
                        if _lib._nav:
                            _np493 = _lib._nav.find_path(m.map, tuple(m.pos[:3]), (lp["x"], lp["y"], lp["z"]))
                        _pts493 = [tuple(p[:3]) for p in (_np493 or [])]
                        if _pts493:
                            _zh = _lib._trail_hits_zone(m.map, _pts493, tuple(m.pos[:3]), strict_start=True)
                            if _zh:
                                _g = (_zh[2], f"导航路线穿危险圈 {[round(v) for v in _zh[0]]}")
                            else:
                                _g = next(((p, "导航路线穿营地危险区") for p in _pts493[::2] if _in_camp_zone(m.map, p[:2])), None)
                            # P494：01:11:24 Linyeshfour 的导航路线贴着 Riverpaw 圈边（半径 200 外一点点）走，闸门没命中，
                            # 实际 goto 绕进圈内，01:12:37 死在 (-10727,1273)。圈外再加 80 码余量，路线点进了余量带也算命中
                            if not _g:
                                for _c, _r in _lib.TRAIL_AVOID_ZONES:
                                    if _math.dist(m.pos[:2], _c) <= _r + 80:
                                        continue     # 起点已在余量带内：交给上面 strict_start 的判断
                                    _pp = next((p for p in _pts493 if _math.dist(p[:2], _c) <= _r + 80), None)
                                    if _pp:
                                        _g = (_pp, f"导航路线贴着危险圈 {[round(v) for v in _c]}（圈外 80 码内）")
                                        break
                        else:
                            _zh = _lib._seg_hits_zone(m.map, tuple(m.pos[:3]), (lp["x"], lp["y"], lp["z"]))
                            if _zh:
                                _g = (_zh[2], f"直线穿危险圈 {[round(v) for v in _zh[0]]}")
                        if _g and _p693_released(m, party) and _p530_unstick(m, party, lp, _d):
                            return        # P693：队长已点名不再等，先读炉石 / 追队飞行，不穿危险圈步行
                        if _g and not _sneak_chase(m, _d, _g[1], lp=lp):
                            _t493 = getattr(m, "_p493_since", None) or time.time()
                            m._p493_since = _t493
                            m._p493_hit_t = time.time()
                            if time.time() - _t493 < P558_MUTUAL_MAX and not _p693_released(m, party):     # P558：900 → 300；P693：队长点名后放行
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                log_every(m.a, "p493wait", 60, f"[P493] 离队长 {round(_d)} 码，{_g[1]}（点 {[round(v) for v in _g[0][:2]]}），"
                                          f"不单人追队，原地等队长来接（已等 {round(time.time() - _t493)} 秒，最多 {P558_MUTUAL_MAX}）")
                                if _wait_group_hunt(m, party, any_mob=True):     # P558：等的时候打身边打得过的怪
                                    return
                                idle_chores(m, party, force=True)
                                time.sleep(3)
                                return
                        else:
                            # P494：01:09:25 Linyeshthree、01:10:11 Linyeshfour 各被拦一次，随后某一轮路线重算没命中，闸门就放行，
                            # 01:10:48 / 01:12:14 单人走进圈内死亡。命中过后锁住：从第一次命中起 900 秒内（离队长仍 >400 码），
                            # 单轮没命中也继续原地等；锁满 900 秒后放行，从第一次命中起 1800 秒才清零，避免放行后又重新计时
                            _t494 = getattr(m, "_p493_since", None)
                            # 用户 2026-11-25「盗贼为什么还在原地，其他人都已经走了」：22:45–22:49 盗贼每 30 秒一次「潜行自己过去」，
                            # 紧跟着又被 P494 锁住原地等（P493 / P494 没有和 P158 一样的潜行豁免），8 分钟没动。会潜行就不锁
                            if _t494 and time.time() - _t494 < P558_MUTUAL_MAX and not _p693_released(m, party) and not _sneak_chase(m, _d, "P494 锁", lp=lp):     # P558：900 → 300；P693：队长点名后放行
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                log_every(m.a, "p494wait", 60, f"[P494] 离队长 {round(_d)} 码，此轮路线没命中危险圈，但 [P493] 已拦过，"
                                          f"锁住不单人追队（已等 {round(time.time() - _t494)} 秒，最多 {P558_MUTUAL_MAX}）")
                                if _wait_group_hunt(m, party, any_mob=True):     # P558
                                    return
                                idle_chores(m, party, force=True)
                                time.sleep(3)
                                return
                            if _t494 and time.time() - _t494 > 1800:
                                m._p493_since = None
                    except Exception:   # noqa: BLE001
                        pass
                _p272_start = m.pos
                _ok = goto(m.a, lp["x"], lp["y"], lp["z"], tol=8, timeout=60)        # full route (navmesh)
                # P272：22:59–23:03 防溺水冷却内 goto 立刻返回 False，追队循环每 5 秒重来一次、人 13 分钟没动。
                # 连续 3 次没走成且位置没变：让队长回头接，自己停 10 秒再试
                if not _ok and dist(m.pos, _p272_start) < 3:
                    m._p272_n = getattr(m, "_p272_n", 0) + 1
                    if m._p272_n >= 3:
                        party.__dict__.setdefault("_pickup_t", {})[m.name] = 0
                        log_every(m.a, "p272", 60, f"[P272] 追队连续 {m._p272_n} 次没走动（离队长 {round(_d)} 码），"
                                  "等队长回头接")
                        try:     # P959：连续 ≥2 次 unreachable 且离队长 >300 码：追队目标换成队长方向 250 码内、水面段 ≤40 码的点，试走一次（限 120 秒一次）
                            if m._p272_n >= 2 and _d > P959_FAR_D and time.time() - getattr(m, "_p959_t", 0) > 120 and not m.st.get("combat"):
                                m._p959_t = time.time()
                                _r = (P959_NEAR_D - 20) / _d
                                _t = (lp["x"] + (m.pos[0] - lp["x"]) * _r, lp["y"] + (m.pos[1] - lp["y"]) * _r, lp["z"] + (m.pos[2] - lp["z"]) * _r)
                                if _lib._p929_wet_len([(lp["x"], lp["y"], lp["z"]), _t], m.map) <= P959_WET_MAX:
                                    log_every(m.a, "p959f", 120, f"[P959] 追队 {m._p272_n} 次 unreachable（离队长 {round(_d)} 码），改去队长方向 {P959_NEAR_D - 20} 码内的点")
                                    goto(m.a, _t[0], _t[1], _t[2], tol=25, timeout=20, max_legs=2)
                        except Exception as ex959f:   # noqa: BLE001
                            log_every(m.a, "p959ferr", 300, f"[P959] 换追队目标出错：{repr(ex959f)[:80]}")
                        time.sleep(10)
                        # P274：23:12–23:14 队长「[等人]」等 Linyeshtwo、Linyeshtwo 路线被永久卡点 / 防溺水挡住每 8 秒原地重算，
                        # 825 码距离不变、双方互等。让队长回头接（上面）之后仍连续 6 次没走动，自己用炉石回炉石点
                        # 再从那里追队（炉石点比现在离队长近 ≥400 码才用，30 分钟内最多一次，不在战斗中）
                        # P274 ①：23:25 Linyeshtwo 在 Westfall 北岸 Murloc 点（50 码内多个敌对刷新点）原地等 14 分钟被打死。
                        # 脚下 50 码内有 ≥3 个敌对刷新点时不再等满 6 次：3 次没走动、炉石点离队长比现在近就直接炉石
                        try:
                            _hz = _hostile_density(m.map, m.pos, 50) >= 3
                        except Exception:   # noqa: BLE001
                            _hz = False
                        if (m._p272_n >= 6 or (_hz and m._p272_n >= 3)) and time.time() - getattr(m, "_p274_t", 0) > 1800 \
                                and not m.st.get("combat") and party.home \
                                and not getattr(party, "_hearth_block", None) \
                                and dist(party.home, (lp["x"], lp["y"], lp["z"])) < _d - (0 if _hz else 400):
                            m._p274_t = time.time()
                            log(m.a, f"[P274] 追队连续 {m._p272_n} 次没走动，离队长 {round(_d)} 码，"
                                     f"自己用炉石回 {party.home_name} 再追（炉石点离队长 "
                                     f"{round(dist(party.home, (lp['x'], lp['y'], lp['z'])))} 码）")
                            try:
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                time.sleep(1.5)
                                m.a.call("use_item", item="Hearthstone")
                                time.sleep(13)
                            except Exception as ex:   # noqa: BLE001
                                log(m.a, "[P274] 炉石出错:", repr(ex)[:80])
                            m._p272_n = 0
                        # P778：Wetlands (-3523,-1985) 台地对 4 人 path unreachable，a3 / a4 在 P272 里空转 15 分钟以上（追到 55 次）、
                        # P622 只写日志。队长位置已被 goto 判定走不到（_gave_up）且连续 ≥6 次没走动时：先试 P530 脱困（炉石 / 追队飞行，
                        # 5 分钟节流），都不行就登记 _stuck_pick（P68，队长不论远近 / 冷却都回头接，上限 PICKUP_MAX_D）
                        try:
                            if m._p272_n >= 6 and _gave_up((lp["x"], lp["y"])):
                                if _p530_unstick(m, party, lp, _d):
                                    log_every(m.a, "p778a", 120, f"[P778] 队长位置 ({round(lp['x'])},{round(lp['y'])}) 走不到，追队 {m._p272_n} 次没走动，已改炉石 / 追队飞行")
                                    m._p272_n = 0
                                else:
                                    party.__dict__.setdefault("_stuck_pick", {})[m.name] = time.time()
                                    party.__dict__.setdefault("_pickup_t", {})[m.name] = 0
                                    log_every(m.a, "p778b", 120, f"[P778] 队长位置 ({round(lp['x'])},{round(lp['y'])}) 走不到，追队 {m._p272_n} 次没走动，"
                                              f"炉石 / 飞行都用不了，登记 stuck_pick 让队长回头接（离队长 {round(_d)} 码）")
                        except Exception as ex778:   # noqa: BLE001
                            log_every(m.a, "p778err", 300, f"[P778] 出错：{repr(ex778)[:80]}")
                else:
                    m._p272_n = 0
            else:
                goto(m.a, lp["x"], lp["y"], lp["z"], tol=6, timeout=15, max_legs=2)   # short catch-up
    else:
        if not idle_chores(m, party):                # 用户 2026-11-24：全队在等（队长等人 / 等跑尸）时，原地做杂事
            town_hop(m, party)                       # 用户 2026-11-22：城镇平地偶尔原地跳一下（观赏用）
    time.sleep(0.8)


# ---- 观赏用原地跳（用户 2026-11-22「做观赏版，只在城镇平地原地跳」）----
# 只原地跳（mode=up），不向前跳：向前跳按面朝方向走 6.6 码，服务器不拦往下的落点，悬崖边会掉下去。
# 条件：在城镇（旅店老板 / 飞行管理员 HOP_TOWN_R 码内）、离队长 ≤8 码（不在跟随赶路）、不在战斗 / 水里 / 飞行 / 读条、
# 血量 ≥90%、30 码内没有敌对怪、最近几次采样高度差 <0.6 码（平地）。每人 HOP_MIN–HOP_MAX 秒随机跳一次
HOP_TOWN_R = 70
HOP_MIN, HOP_MAX = 25, 70


def _in_town(m):
    try:
        for role in ("innkeeper", "flightmaster"):
            if any(dist(m.pos, p) <= HOP_TOWN_R for _, p in world.npcs_with_role(m.map, role)):
                return True
    except Exception:   # noqa: BLE001
        pass
    return False


IDLE_MIN_S = 10          # 用户 2026-11-24「等待集合估计超过 10 秒以上，可以做一些原地可以完成的杂事」
IDLE_EVERY_S = 20        # 同一个人两次闲时杂事至少隔这么久
RUN_SPEED = 7.0          # 估算等人时间：码 / 秒（跑步速度）


def idle_window(party, secs, why):
    """记下「全队在等」的时间窗（例如队长等掉队的人、等跑尸的人）。估计不到 IDLE_MIN_S 秒的不记。"""
    if party is None or secs < IDLE_MIN_S:
        return
    end = time.time() + min(secs, 300)
    cur = getattr(party, "_idle", None)
    if not cur or cur[0] < end:
        party._idle = (end, why)


def idle_chores(m, party, force=False):
    """闲时利用：全队在等（idle_window）或自己原地等（force=True）时，做原地能做完的杂事，按收益排：
    1) 打开贝壳 / 钱袋等容器；2) 背包 ≤2 格时就地丢最便宜的垃圾；3) 血 <80% 或蓝 <70% 时吃喝回满（窗口还剩 ≥15 秒才吃）；
    4) 有绷带、血 <85% 时绑一下。战斗中、游泳、飞行、身边 30 码有敌对怪、正在施法都不做。返回做了几件。"""
    now = time.time()
    win = getattr(party, "_idle", None) if party is not None else None
    left = (win[0] - now) if win else 0
    if not force and left <= 0:
        return 0
    if now - getattr(m, "_idle_t", 0) < IDLE_EVERY_S:
        return 0
    st = m.st or {}
    if st.get("combat") or st.get("attacker_details") or st.get("swimming") or st.get("flying") \
            or (st.get("transport") or {}).get("on") or (st.get("life") or {}).get("state", "alive") != "alive" \
            or getattr(m, "_cast_busy", 0) > now or getattr(m, "_busy_until", 0) > now:
        return 0
    if party is not None and getattr(party, "target", None):
        return 0
    seen = getattr(m, "_seen", None)
    if seen and any(e.get("kind") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile"
                    and (e.get("distance") or 99) <= 30 for e in seen[1].values()):
        return 0
    m._idle_t = now
    done = []
    try:
        n = open_containers(m)
        if n:
            done.append(f"打开 {n} 个容器")
        inv = m.bag_items()
        if not inv.get("_invalid") and inv.get("slots_free", 99) <= 2 and field_drop_junk(m, why="闲时整理背包"):
            done.append("丢掉最便宜的垃圾")
        hp = st.get("hp_pct", 100) or 100
        pw = st.get("power") or {}
        low_mana = pw.get("type") == "mana" and (pw.get("pct", 100) or 100) < 70
        if (hp < 80 or low_mana) and (force or left >= 15):
            if m.rest(hp_th=80, mana_th=70):
                mp = f"、蓝 {pw.get('pct')}%" if low_mana else ""
                done.append(f"吃喝回血回蓝（血 {hp}%{mp}）")
        elif hp < 85:
            try:
                import materials as _mat
                if _mat.use_bandage(m):
                    done.append(f"绑绷带（血 {hp}%）")
            except Exception:   # noqa: BLE001
                pass
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "idle_err", 600, f"[闲时] 出错：{repr(ex)[:100]}")
    if done:
        log(m.a, f"[闲时] {(win[1] if win else '原地等')}（约 {max(0, round(left))} 秒），顺手：{'、'.join(done)}")
    return len(done)


def town_hop(m, party):
    import random
    now = time.time()
    if now < getattr(m, "_hop_next", 0):
        return
    m._hop_next = now + random.uniform(HOP_MIN, HOP_MAX)
    st = m.st or {}
    if st.get("combat") or st.get("swimming") or st.get("flying") or (st.get("transport") or {}).get("on") \
            or (st.get("life") or {}).get("state", "alive") != "alive" or (st.get("hp_pct") or 0) < 90 \
            or getattr(m, "_fighting", False) or getattr(m, "_cast_busy", 0) > now or getattr(m, "_busy_until", 0) > now:
        return
    if party is not None and party.target:
        return
    seen = getattr(m, "_seen", None)
    if seen and any(e.get("kind") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile"
                    and (e.get("distance") or 99) <= 30 for e in seen[1].values()):
        return
    h = [x for x in (_HIST.get(m.a.n) or []) if now - x["t"] < 8 and x.get("z") is not None]
    if len(h) < 2 or max(x["z"] for x in h) - min(x["z"] for x in h) > 0.6:
        return                                       # 不确定是平地（或刚在爬坡）就不跳
    if not _in_town(m):
        return
    r = m.a.call("jump", mode="up")
    if isinstance(r, dict) and r.get("ok"):
        log_every(m.a, "townhop", 600, "[观赏] 在城镇里原地跳了一下")
        time.sleep(1.2)                              # 等落地


P669_WIN = 300          # P669：同一追队目标在这么多秒内「放弃寻路」达 P669_N 次就不再原样重规划
P669_N = 2


def _p669_same_target(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p669_same_target(*a, **k)


def _follower_stuck(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._follower_stuck(*a, **k)


def _pickup_stuck(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._pickup_stuck(*a, **k)


SHUTDOWN_STOP = 300     # 关机前这么多秒起不再开始新动作（还在打的架打完）
OBJ_ENDER_BUILD = 1891  # benilla #18：从这个 api build 起 complete_quest 支持物体终点
SHUTDOWN_LEAVE = 90     # 关机前这么多秒（或已经脱战）就 leave_world 安全下线
_API = globals().get("_API") or {"build": None, "t": 0.0}


# ---------------- 服务器新版本 / 更新日志（用户 2026-11-20 15:20） ----------------
CHLOG_EVERY = 600
CHLOG_FILE = _os.path.join(_os.path.dirname(__file__), "server_changelog.jsonl")
CHLOG_STATE = _os.path.join(_os.path.dirname(__file__), "server_version.json")
_CHLOG = globals().get("_CHLOG") or {"t": 0.0}


def poll_server_updates(m):
    """每 10 分钟（全进程一次）看 server_info：api_version 变了就记下来；服务器有 changelog 工具（benilla#46，
    api 0.0.1.001918 起）就按游标拉新条目，追加到 bot/server_changelog.jsonl，日志里写标题和 agent_guidance。
    supervisor 每轮读这个文件，按更新日志调整战略（例如交通工具能不能用、哪个 bug 修好了）。"""
    now = time.time()
    if now - _CHLOG["t"] < CHLOG_EVERY:
        return
    _CHLOG["t"] = now
    r = m.a.call("server_info")
    if not isinstance(r, dict) or not r.get("api_version"):
        return
    try:
        st = _json.load(open(CHLOG_STATE))
    except (OSError, ValueError):
        st = {}
    ver = r["api_version"]
    if ver != st.get("api_version"):
        log(m.a, f"[服务器更新] api {st.get('api_version') or '?'} → {ver}"
                 f"{'（有更新日志条目 ' + str(r.get('latest_change_id')) + '）' if r.get('latest_change_id') else ''}")
        st.update(api_version=ver, seen_at=time.strftime("%Y-%m-%d %H:%M:%S"))
    latest = r.get("latest_change_id")
    if latest is None:
        # latest_change_id 为 null：服务器没有可读的更新日志（线上一直如此：CMANGOS_MCP_CHANGELOG_FILE 没配，
        # changelog 返回「changelog not available」）。以前这里静默跳过，看起来像「没有新公告」；
        # 现在问一次 changelog 拿到原因写进日志。原因变了就写，没变每 6 小时提醒一次，不刷屏。
        c = m.a.call("changelog", since=0)
        why = str(c.get("error") or "")[:200] if isinstance(c, dict) else ""
        why = why or "server_info.latest_change_id 为 null"
        if why != st.get("chlog_error") or now - (st.get("chlog_error_t") or 0) > 6 * 3600:
            log(m.a, f"[服务器更新] 服务器的更新日志不可用，拉不到公告：{why}"
                     "（服务器端要把 CMANGOS_MCP_CHANGELOG_FILE 指向 wowwebapps 的 changelog/changelog.json）")
            st.update(chlog_error=why, chlog_error_t=now)
    elif st.pop("chlog_error", None) is not None:
        st.pop("chlog_error_t", None)
        log(m.a, f"[服务器更新] 服务器的更新日志恢复了，最新条目 #{latest}")
    if latest is not None and latest != st.get("change_id"):
        c = m.a.call("changelog", since=st.get("change_id") or 0)
        if isinstance(c, dict) and c.get("error"):
            log(m.a, f"[服务器更新] 拉更新日志出错：{str(c['error'])[:200]}")
        items = (c.get("entries") or c.get("changes") or c.get("items") or []) if isinstance(c, dict) else \
            (c if isinstance(c, list) else [])
        with open(CHLOG_FILE, "a", encoding="utf-8") as f:
            for e in items:
                f.write(_json.dumps({**e, "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False) + "\n")
                log(m.a, f"[更新日志] #{e.get('id')} {e.get('api_version', '')} {str(e.get('title', ''))[:80]}"
                         f"{'（不兼容）' if e.get('breaking') else ''}；{str(e.get('agent_guidance') or '')[:120]}")
        if items:
            st["change_id"] = max(e.get("id") or 0 for e in items)
    with open(CHLOG_STATE, "w") as f:
        _json.dump(st, f, ensure_ascii=False)


def api_build(a=None, refresh=False):
    """服务器 api_version 的最后一段（如 0.0.1.001899 → 1899），5 分钟缓存。拿不到返回 None。"""
    import lib as _lib
    if refresh or time.time() - _API["t"] > 300:
        try:
            r = (a or _lib.Agent(1)).call("server_info")
            v = str(r.get("api_version", "")) if isinstance(r, dict) else ""
            _API["build"] = int(v.split(".")[-1]) if v.split(".")[-1].isdigit() else None
        except Exception:   # noqa: BLE001
            _API["build"] = None
        _API["t"] = time.time()
    return _API["build"]


def shutdown_gate(m, party):
    """benilla #23：收到关机倒计时后——
    剩 >SHUTDOWN_STOP 秒照常行动；剩 ≤SHUTDOWN_STOP 秒只把正在打的架打完、不开始新动作；
    已脱战或剩 ≤SHUTDOWN_LEAVE 秒就 leave_world（服务器会存档）。
    下线后每 30 秒问一次 server_info，服务器能回应、且关机时间已过（或 api_version 变了）就 enter_world 重新进来。
    返回 True 表示这一轮不要执行正常的 tick。"""
    import lib as _lib
    at = _lib.SHUTDOWN["at"]
    if getattr(m, "_offline", False):
        time.sleep(30)
        if at and time.time() < at + 30:
            return True                              # 还没到关机时间（或刚关）：继续等
        try:
            r = m.a.call("server_info")
        except Exception:   # noqa: BLE001
            return True                              # 服务器还没回来
        if not isinstance(r, dict) or r.get("error"):
            return True
        old = _lib.SHUTDOWN.get("api")
        m._offline = False
        r2 = m.a.call("enter_world", character=m.name)
        log(m.a, f"服务器已恢复（api {r.get('api_version')}，下线前 {old}），重新进入世界:", str(r2)[:60])
        if all(not getattr(x, "_offline", False) for p in _PARTY_OF_LEADER.values() for x in p.members):
            _lib.SHUTDOWN["at"] = 0.0
        api_build(m.a, refresh=True)
        m.status()
        return True
    if not at:
        return False
    left = at - time.time()
    if left > SHUTDOWN_STOP:
        log_every(m.a, "shutdown_far", 600, f"服务器 {round(left / 60)} 分钟后关机，到前 {SHUTDOWN_STOP // 60} 分钟再停手")
        return False
    if m.st.get("combat") and left > SHUTDOWN_LEAVE:
        return False                                 # 先把这一架打完（正常 tick 里会继续战斗）
    if not m.st.get("combat") and left > SAFE_LOGOUT_MIN and not getattr(m, "_safe_spot_done", False):
        m._safe_spot_done = True                     # 每次关机只挪一次
        try:
            _move_to_safe_spot(m, party, left - SAFE_LOGOUT_MIN)
        except Exception as ex:   # noqa: BLE001
            log(m.a, f"[下线] 找安全点出错：{repr(ex)[:80]}，原地下线")
        m.status()
        if m.st.get("combat") and at - time.time() > SHUTDOWN_LEAVE:
            return False                             # 挪的路上被打：先打完
    try:
        _lib.SHUTDOWN["api"] = (m.a.call("server_info") or {}).get("api_version")
    except Exception:   # noqa: BLE001
        pass
    with m.lock:
        r = m.a.call("leave_world")
    m._offline = True
    m._safe_spot_done = False
    party.cleanup = False
    log(m.a, f"服务器 {max(0, round(left))} 秒后关机：安全下线（leave_world 会存档）:", str(r)[:60])
    return True


SAFE_LOGOUT_MIN = 45     # 剩不到这么多秒就不挪了，原地下线
SAFE_R = 45              # 下线点这么近的范围里没有敌对怪刷新点才算安全
SAFE_SEARCH = (0, 25, 50, 80, 120, 160)


def _move_to_safe_spot(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._move_to_safe_spot(*a, **k)


def _p729_hold_dead(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p729_hold_dead(*a, **k)


def _p729_hold_far_fly(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p729_hold_far_fly(*a, **k)


def run_member(m, party):
    m._party = party
    _PARTY_OF_LEADER[party.leader.a.n] = party
    _NAMES[m.a.n] = m.name
    while not party.stop:
        hot.tick_check()                    # apply code updates between ticks, never mid-action
        try:
            RC.check()                      # role files / party playbooks (owned by the agents)
        except Exception:   # noqa: BLE001
            pass
        # 阶段 1：按行为优先级表跑一个 tick（全局查找，热更新后拿到新表）；原来是 leader_tick / follower_tick 的 12 + 2 层包装链
        _is_ld = m is party.leader

        def tick(m, party, _ld=_is_ld):
            return _orch.run(LEADER_BEHAVIORS if _ld else FOLLOWER_BEHAVIORS, m, party,
                             role="leader" if _ld else "follower", log=log)
        if shutdown_gate(m, party):          # 服务器要关机：停止新动作 → 安全下线 → 等服务器回来再进世界
            continue
        if party.hold and m is not party.leader:
            # P358：16:33 Linyeshfive 在长途赶路（party.hold=True）里死亡，follower 线程一直在这里空转 sleep(1)，
            # 没人读 status、没人释放灵魂，kpi 里 ghost 11+ 分钟。hold 期间每 8 秒（拿得到锁时）读一次 status，
            # 不是 alive 就不空转，往下走 tick（死亡处理在 tick 里）
            _dead_hold = False
            try:
                if time.time() - getattr(m, "_p358_t", 0) >= 8 and m.lock.acquire(blocking=False):
                    try:
                        m._p358_t = time.time()
                        m.status()
                        _dead_hold = (m.st.get("life") or {}).get("state", "alive") != "alive"
                        if _dead_hold:
                            log_every(m.a, "p358", 60, "[P358] 全队 hold 期间我已倒地 / 是灵魂，不空转，去处理死亡")
                    finally:
                        m.lock.release()
                else:
                    # P729：队长 grab_followers 长期占着我的锁，非阻塞取锁一直失败，倒地的人 19 分钟没释放灵魂。
                    # 取不到锁时：倒地就无锁走死亡处理（放灵魂 / 跑尸）；活着且离队长很远就走追队飞行
                    _dead_hold = bool(getattr(m, "_p358_dead", False))
                    if time.time() - getattr(m, "_p358_t", 0) >= 8 or _dead_hold:
                        m._p358_t = time.time()
                        _dead_hold = _p729_hold_dead(m, party)
                        if not _dead_hold:
                            _p729_hold_far_fly(m, party)
                        else:
                            m._p358_dead = True
                            time.sleep(1)
                            continue           # 锁在队长手里，不能往下 with m.lock（会卡到他放手）
            except Exception:   # noqa: BLE001
                pass
            m._p358_dead = _dead_hold
            if not _dead_hold:
                time.sleep(1)          # idle outside the lock so the leader can grab us
                continue
        try:
            with m.lock:
                tick(m, party)
        except KeyError as ex:
            if ex.args and ex.args[0] in ("pos", "items", "money", "life"):
                # P171：502 掉线重进期间 status / inventory 返回错误体，取不到字段 → 不当 error 刷屏，等 3 秒重来
                log_every(m.a, "kerr_reenter", 30, f"[502] 重进后 {ex.args[0]} 还读不到，等 3 秒重试")
                time.sleep(3)
            else:
                log(m.a, "error:", repr(ex)[:200])
                traceback.print_exc(limit=4)
                time.sleep(5)
        except Exception as ex:   # keep going on transient API errors
            log(m.a, "error:", repr(ex)[:200])
            traceback.print_exc(limit=4)
            time.sleep(5)


def start(parties):
    threads = []
    for p in parties:
        for m in p.members:
            t = threading.Thread(target=run_member, args=(m, p), daemon=True, name=m.name)
            t.start()
            threads.append(t)
    return threads


# ---------------- death handling (hot-patched onto Member) ----------------
import json as _json
import math as _math
import os as _os
_SH = _json.load(open(_os.path.join(_os.path.dirname(__file__), "spirit_healers.json")))


def _nearest_healer(map_id, x, y):
    c = [h for h in _SH if h["map"] == map_id]
    return min(c, key=lambda h: _math.dist((h["x"], h["y"]), (x, y))) if c else None


HEALER_HERE_R = 60       # P115：灵魂就在某个灵魂医者这么近内，直接用这个
HEALER_TIE_D = 150       # P115：两个灵魂医者距离差在这么多码内算「差不多远」，选灵魂刚出来的那个墓地
P261_BAD_HEALER = (-10602.4, 293.6)   # P261：医者旁有高级怪的灵魂医者，x<-9900 且 y>200 的死亡不用它


def _pick_healer(mem, map_id, p):
    """P115 第 2 条：15:50 潜行者灵魂在尸体旁选了 949 码外的 Elwynn 灵魂医者 (-9341,165)，
    刚出来的哨兵岭灵魂医者 958 码，几乎一样远而且是刚走通的路；去 Elwynn 那条走不通，来回跑 28 分钟。
    灵魂在某个灵魂医者 60 码内就用它；否则距离相近（差 ≤150 码）时选灵魂出现的那个墓地。"""
    c = [h for h in _SH if h["map"] == map_id]
    if not c:
        return None
    here = (p.get("x", 0), p.get("y", 0))
    # P261：21:37 Linyeshfour 死在 x<-9900 一带，被送到 Duskwood 灵魂医者 (-10602,294)，医者 40 码内有 23 级 Skeletal Horror，
    # 复活 17 秒又死。这一带的死亡不再用这个医者，改用其余医者里最近的（Elwynn (-9341,165)）
    if map_id == 0 and here[0] < -9900 and here[1] > 200:
        _alt = [h for h in c if _math.dist((h["x"], h["y"]), P261_BAD_HEALER) > 100]
        if _alt:
            c = _alt
    c.sort(key=lambda h: _math.dist((h["x"], h["y"]), here))
    if _math.dist((c[0]["x"], c[0]["y"]), here) <= HEALER_HERE_R:
        return c[0]
    spawn = getattr(mem, "_ghost_spawn", None)
    if spawn and not getattr(mem, "_healer_goal_reset", False):
        best = c[0]["x"], c[0]["y"]
        lim = _math.dist(best, here) + HEALER_TIE_D
        near_spawn = min(c, key=lambda h: _math.dist((h["x"], h["y"]), spawn))
        if _math.dist((near_spawn["x"], near_spawn["y"]), spawn) <= 120 and \
                _math.dist((near_spawn["x"], near_spawn["y"]), here) <= lim:
            return near_spawn
    return c[0]


RES_SICK_SPELL = 15007   # Resurrection Sickness：≥11 级在灵魂医者处复活，全属性 −75%


def res_sick_duration(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.res_sick_duration(*a, **k)


SICK_TOWN_MIN = 90       # 虚弱还剩这么多秒以上才值得回城
SICK_TOWN_D = 200        # 最近的商人在这么远以内才回（虚弱期全属性 −75%，22:4x B 虚弱时走远路被 5 级 Defias 打死，只走很近的）


def _sick_craft(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._sick_craft(*a, **k)


SICK_TOWN_D_TANKS = 1500  # 战士和圣骑士都虚弱时回城办事，商人在这么远以内就去（用户 2026-11-27）


def _sick_town_trip(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._sick_town_trip(*a, **k)


def res_sick_left(mem):
    """P84：复活虚弱剩余秒数。能读到光环就以光环为准（光环没了就清零），读不到按复活时间和等级算。"""
    until = getattr(mem, "_res_sick_until", 0) or 0
    left = until - time.time()
    if left <= 0:
        return 0
    auras = mem.st.get("auras")
    if auras:
        names = {(a.get("name") if isinstance(a, dict) else str(a)) for a in auras}
        ids = {a.get("id") for a in auras if isinstance(a, dict)}
        # P419：10:54 服务器 502 期间 status 沿用复活前的旧光环（没有虚弱），14 秒内 3 人被判「虚弱已结束」，
        # 带 −75% 属性去协助 / 赶路，5 人 43 秒团灭。光环只有在复活 15 秒后又读到过新 status 时才可信
        _fresh = getattr(mem, "_st_fresh_t", 0)
        if "Resurrection Sickness" not in names and RES_SICK_SPELL not in ids \
                and time.time() - getattr(mem, "_healer_res_t", 0) > 15 \
                and _fresh > getattr(mem, "_healer_res_t", 0) + 15 and time.time() - _fresh < 15:
            # P992：09:42:31 a2 / a4 复活后 2.5 分钟，一次读数里没有虚弱光环就把 _res_sick_until 清零（同秒 P447 在 pick_assist 的
            # _res_sick 之后才打日志），随后协助 / 过去帮忙 / 赶路停下协助全放行。光环连续缺失 ≥P992_ABSENT_S 秒才清；
            # 读到光环就重新计时。期限：虚弱本身的剩余时间；解除：光环回来 / 缺失满 P992_ABSENT_S 秒（原逻辑）
            try:
                _now992 = time.time()
                _ab992 = getattr(mem, "_p992_absent", None)
                if not _ab992 or _ab992[0] != until:
                    _ab992 = mem._p992_absent = (until, _now992)
                if _now992 - _ab992[1] < P992_ABSENT_S:
                    try:
                        log_every(mem.a, "p992", 30, f"[P992] 状态里没读到复活虚弱光环（已连续 {round(_now992 - _ab992[1])} 秒），"
                                                     f"虚弱还剩 {round(left)} 秒，不清零，缺失满 {P992_ABSENT_S} 秒才算结束")
                    except Exception:   # noqa: BLE001
                        pass
                    return left
            except Exception:   # noqa: BLE001
                pass
            mem._res_sick_until = 0
            return 0
        elif "Resurrection Sickness" in names or RES_SICK_SPELL in ids:
            mem._p992_absent = None          # P992：光环读到了，缺失计时作废
    return left


P992_ABSENT_S = 20      # P992：状态里连续读不到复活虚弱光环这么多秒，才把虚弱计时清零（一次读数缺光环不算）
ORDER_SKIP_MAX = 600    # 用户指令要去的 NPC / 任务，「走不到」封印最多 10 分钟
RES_WAIT_COMBAT = 300   # 用户 2026-11-30：附近有活着的复活者时，最多等这么久（等他打完再来复活）
RES_NEAR_R = 120        # 复活者离尸体这么近才算「附近」
RES_WAIT_MAX = 75        # P89 第 3 条：队里有活着的牧师 / 圣骑会复活术时，最多等这么久再释放灵魂
MEET_DIST = 300          # P94：灵魂医者处复活的队员离队长超过这么远，队长去中点接
MEET_DONE = 120          # P94：接到离这么近为止
DEATHLOOP_WIN_S = 900    # 第 40 轮：死亡循环判定窗口
DEATHLOOP_N = 3          # 窗口内同一处死这么多次就不再自己追队长
DEATHLOOP_R = 60         # 「同一处」半径（码）
RETREAT_FAR = 80         # P94 第 2 条：落单（离队长超过这么远）被 ≥2 只怪打时先往队长方向退


STRONG_SAVE_DROP = 20       # P179：10 秒内血量掉这么多个百分点就自己脱战
STRONG_SAVE_WIN = 10
STRONG_SAVE_D = 100         # P179：自救时远离强怪的距离（P354：60→100，16:17 撤退点离 Hogger 只有 60–100 码）
P354_HP = 50                # P354：被强怪追打、血量低于这个百分点时，先自保（药水 / 盾）再背离怪跑
# P354：已知高危精英的固定出没点（classic.db：Hogger entry 448，lv11 精英，6 处刷新点，x -10107~-9946、y 585~667，重生 180 秒）。
# 开局就当作高级怪出没点登记，撤退点 / 刷怪选点避开，不等被打后才记
STATIC_DANGER = {0: [((-10040.0, 620.0, 0.0), "Hogger")]}


def _seed_static_danger(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._seed_static_danger(*a, **k)


def _p354_selfheal(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p354_selfheal(*a, **k)


P651_HP = 50           # P651：撤退走路中血量低于这个百分比、10 码内有攻击者时放瞬发自保
P651_EVERY_S = 2.5     # P651：自保间隔（秒）


def _p651_walk_selfsave(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p651_walk_selfsave(*a, **k)


# P651：lib 不在热更新列表，改不了 lib.attacked；这里包一层（_walk_live 同做法），热更新时从保存的原函数重包，不叠加
_P651_ATTACKED_ORIG = getattr(_lib.attacked, "_p651_orig", None) or _lib.attacked


def _p651_attacked(a):
    _p651_walk_selfsave(a)
    return _P651_ATTACKED_ORIG(a)


_p651_attacked._p651_orig = _P651_ATTACKED_ORIG
_lib.attacked = _p651_attacked


def _p651_leave_hot(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p651_leave_hot(*a, **k)


def _hp_sample(m):
    """P184：记 STRONG_SAVE_WIN 秒内的血量历史（只记，不判断）。每个 tick 在所有分支之前调用，
    原来只在 _strong_selfsave 里记，撤退 / 近身分支提前 return 就记不到，drop 永远算不出 ≥20。"""
    try:
        now = time.time()
        hp = (m.st or {}).get("hp_pct")
        if hp is None:
            return
        hist = [h for h in getattr(m, "_hp_hist", []) if now - h[0] <= STRONG_SAVE_WIN]
        if not hist or now - hist[-1][0] >= 0.5:
            hist.append((now, hp))
        m._hp_hist = hist
    except Exception:   # noqa: BLE001
        pass


def _strong_selfsave(m, party, near_att):
    """P179：10:24:16 队长喊撤，20 秒后落单的战士仍被 19 级 Dust Devil 打死（第三次同一模式：09:42、10:08、10:24）。
    撤退点管不到落单者。被高级/稀有怪打且 10 秒内血量掉 ≥STRONG_SAVE_DROP 个百分点时，自己立刻停手、背离怪跑，不等队长喊撤。
    120 秒内最多 3 次，避免来回抖动。"""
    now = time.time()
    hp = (m.st or {}).get("hp_pct")
    if hp is None:
        return False
    hist = [h for h in getattr(m, "_hp_hist", []) if now - h[0] <= STRONG_SAVE_WIN]
    hist.append((now, hp))               # P184：采样已在 tick 开头做；这里再补当前点，保证至少有一个样本
    strong = next((x for x in near_att if _strong_mob(party, x)), None)
    if not strong or not strong.get("pos"):
        return False
    drop = max(h[1] for h in hist) - hp
    if drop < STRONG_SAVE_DROP:
        return False
    n = [t for t in getattr(m, "_selfsave_t", []) if now - t < 120]
    if len(n) >= 3:
        return False
    m._selfsave_t = n + [now]
    m._hp_hist = []
    _note_strong_alert(party, strong.get("pos"), strong.get("name") or "")
    log(m.a, f"[P179] 自己脱战：被 {strong.get('name')}（高级/稀有）打，{STRONG_SAVE_WIN} 秒内血量 -{round(drop)}%"
             f"（现 {round(hp)}%），不等队长喊撤，背离怪跑 {STRONG_SAVE_D} 码")
    _seed_static_danger(m, party)                         # P354
    if hp < P354_HP:
        _p354_selfheal(m, hp)                             # P354：先盾 / 药水，再背离
    try:
        sp = strong["pos"]
        if isinstance(sp, dict):
            sp = (sp["x"], sp["y"], sp.get("z", 0))
        _retreat_from(m, party, sp, f"{m.name} 被 {strong.get('name')} 打掉 {round(drop)}% 血", d=STRONG_SAVE_D)
    except Exception:   # noqa: BLE001
        return False
    return True


P357_FAR = 300      # P357：离队长喊的撤退点超过这么远时，队员改为背离自己的攻击者撤
P357_D = 60         # P357：背离攻击者撤退的距离


def _p357_back_off(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p357_back_off(*a, **k)


P576_CLS = ("mage", "rogue", "priest", "paladin")
P576_HOLD_S = 20        # P576：脱离技能都在冷却时最多原地打这么久，之后照常撤


P592_HELP_R = 45        # P592：原地打等接怪时，治疗 / 坦克要在这么近（码）内


def _p592_helper_near(m, party):
    """P592：活着的治疗（牧师 / 圣骑）或坦克离自己 ≤P592_HELP_R 码。party 为空（调用方没传）按「有」处理，保持旧行为。"""
    if party is None:
        return True
    try:
        roles = RC.ensure_roles(party) or {}
        for x in party.members:
            if x is m or (x.st.get("life") or {}).get("state", "alive") != "alive":
                continue
            if not (x.cls in C.HEALS or roles.get(x.name) in ("tank", "healer")):
                continue
            p = x.st.get("pos")
            if p and dist(m.pos, (p["x"], p["y"])) <= P592_HELP_R:
                return True
        return False
    except Exception:   # noqa: BLE001
        return True


def _p576_escape(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p576_escape(*a, **k)


P592_LEADER_FAR = 100   # P592：离队长超过这么远（码）算落单（复查无效后 200→100：死亡点离队长 99–156 码）


P738_GAP = 3   # P738：攻击者都比自己低这么多级（含）以上、≤2 只、非精英 / 稀有，就原地还手，不背身撤


P776_HOLD_S = 30        # P776：P623 / P703 / P738 选「原地打」后这么多秒内，别的入口不再写撤退令
P776_FUTILE_S = 25      # P776：撤退令生效这么久血量仍在掉、最近队友 >P776_MATE_FAR 码，说明撤不掉，取消撤退令允许还手
P776_MATE_FAR = 40


P808_HP = 50        # P808：「原地还手」要求自己血量 ≥ 这个百分比，否则要有自保手段或身边有治疗 / 坦克
P808_HELP_R = 100   # P808：治疗 / 坦克在这个距离（码）内算能接应（P623 本来就只在最近队友 >100 码时才原地打）


def _p808_can_stand(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p808_can_stand(*a, **k)


P971_CORPSE_N = 3     # P971：尸体 150 码内 60 分钟死亡人次 ≥ 这个就不在尸体处复活
P971_HP = 70           # P971：≥2 只攻击者时「原地还手」血量线（单只仍按 P808 的 50%）


def _p971_multi_ok(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._p971_multi_ok(*a, **k)


P925_LOCK_S = 20       # P925：落单裁决 back_away 选定后这么多秒内不改（沿用 P776 的 20–30 秒锁思路）
P925_CALL_D = 500      # P925：最近队友在这么近内才喊人（约 70 秒可到）；更远的喊也来不及
P925_CALL_S = 60       # P925：喊人记录有效秒数
P925_CANCEL_R = 40     # P925（P930）：队友进他这么近（码）才取消喊人（原 100）


class _P925Skip(Exception):
    """P925：P806 原地打分支内部跳出用（裁决不是 hold）。"""


P925_ESC_S = 8         # P925（P930）：P576 脱离技能放出后这么多秒内不原地打
P925_HOLD_HP = 50      # P925（P930）：原地打要求血 ≥ 这个百分比
P925_HOLD_RATIO = 1.3  # P925（P930）：原地打要求 在场战力 / 怪群战力 ≥ 这个值（_power.assess）


def _p925_power_ratio(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p925_power_ratio(*a, **k)


def _p925_solo_verdict(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p925_solo_verdict(*a, **k)


def _p925_call(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p925_call(*a, **k)


def _p776_hold(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p776_hold(*a, **k)


def _p836_note_swarm(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p836_note_swarm(*a, **k)


def _p836_swarm(m, party):
    """P836：m 所在位置 P836_SWARM_R 码内、P836_SWARM_S 秒内有「全队打不过」的怪群记录就返回说明，否则 ""。"""
    try:
        import watch as _W836
        return _W836.swarm_active(m, party)
    except Exception:   # noqa: BLE001
        return ""


def _p776_holding(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p776_holding(*a, **k)


def _p776_retreat_futile(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p776_retreat_futile(*a, **k)


def _p738_weak_att(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p738_weak_att(*a, **k)


def _p592_travel_selfsave(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p592_travel_selfsave(*a, **k)


def _p966_in_dungeon(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p966_in_dungeon(*a, **k)


def _p963_alone_inside(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p963_alone_inside(*a, **k)


def _p963_clear_state(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p963_clear_state(*a, **k)


def _p963_map_switch(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p963_map_switch(*a, **k)


def _p533_goal(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p533_goal(*a, **k)


def _retreat_to_leader(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._retreat_to_leader(*a, **k)


P450_ZONES = [((-11060, 1500), 200, 1795510800)]   # P450：directives 禁区（圆心, 半径, 到期 epoch = 北京时间 2026-11-24 17:00）


def _p450_zone_block(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._p450_zone_block(*a, **k)


def _p557_mate_pinned(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p557_mate_pinned(*a, **k)


P685_ANCHOR_R = 400     # P685：队友太远时，撤退锚点（据点旅店 / 队伍锚点）最远这么近（码）
P834_MATE_MAX = 60       # P834：≥4 只怪围攻时，最近队友超过这个距离（码）不步行撤过去
P515_RUN_MAX = 150      # 码：在场打不过时一路撤向最近队友，最多跑这么远（P806：400→150，今天 11 次撤 >150 码 3 次撤到前就死）
P515_GRAY_DIFF = 5      # 主会话 2026-11-27：打过来的怪都比自己低这么多级（≤2 只）就原地打，不按战力撤
P515_MATE_FAR = 600     # 主会话 2026-11-27：最近的没到队友超过这么远，不步行撤过去（10:50 法师跑向 1642 码外的队长被追死）
P903_GAP = 3            # P903：落单时攻击者比自己高这么多级以上，不原地打，往 ≤P515_RUN_MAX 码内的队友撤
P515_SOLO_R = 40        # 码：这么近内没有活着的队友就算落单
P777_SICK_RUN = 120    # P777：虚弱期撤退距离超过这么远（且怪不比人慢）就不撤，原地打
P703_MATE_NEAR = 60     # P703：最近队友在这么近内才值得撤；更远时被快怪（SpeedRun ≥1.0）追，撤不掉


_MOB_SPD = globals().get("_MOB_SPD")


def _mob_speed(name):
    """P703：classic.db creature_template.SpeedRun（玩家跑 1.0 = 7 码/秒）；查不到返回 0（不当快怪）。"""
    global _MOB_SPD
    if _MOB_SPD is None:
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            _MOB_SPD = {n: s for n, s in db.execute("SELECT name, MAX(SpeedRun) FROM creature_template GROUP BY name")}
        except Exception:   # noqa: BLE001
            _MOB_SPD = {}
    return _MOB_SPD.get(name) or 0


def _p662_bad_anchor(x):
    """P662：01:51:15 a5 的撤退锚点选了正被 2 只怪打的 Linyeshone，撤过去等于带怪进队友战团。
    血 <50% 且在战斗中、或 30 码内 ≥2 只怪在打他的队友不能当撤退锚点。出错当作可用。"""
    try:
        if not x.st.get("combat"):
            return False
        if (x.st.get("hp_pct") or 100) < 50:
            return True
        return len({d.get("id") for d in x.st.get("attacker_details") or [] if (d.get("distance") or 99) <= 30}) >= 2
    except Exception:   # noqa: BLE001
        return False


def _p515_solo_run(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._p515_solo_run(*a, **k)


def _p515_power_escape(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p515_power_escape(*a, **k)


def _p449_camp_escape(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p449_camp_escape(*a, **k)


def _p473_mate_down_escape(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p473_mate_down_escape(*a, **k)


def _melee_selfsave(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._melee_selfsave(*a, **k)


def _can_res_safe(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._can_res_safe(*a, **k)


def await_res(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.await_res(*a, **k)


CORPSE_WAIT = 30         # P84 第 1 条：尸体旁只有普通怪时，等这么久再看一次
CORPSE_WAIT_MAX = 2      # 最多等这么多次，还不行才去灵魂医者处
CORPSE_WAIT_MAX_BROKEN = 6   # P109：装备快坏时多等（灵魂医者复活再掉 25% 耐久，坏装备打不动同级怪）

# ---- 用户 2026-11-20：安全复活点 / 撤离点 / 耐久保护 ----
# 回尸复活时人出现在灵魂站的位置（服务器 CORPSE_RECLAIM_RADIUS 39 码内都能复活），所以先在尸体附近挑一个
# 所有怪警戒圈外的点再复活；挑不到就在复活范围内选最好的点，并预先规划撤离点，复活后用加速 / 消失 / 控制技能
# 跑出警戒区，脱战后再坐下恢复。灵魂医者复活每件装备再扣 25% 耐久（死亡本身扣 10%），耐久低时尽量不用。
RES_SAFE_R = 34          # 复活点离尸体最远这么多码（留 5 码余量）
RES_HI_PAD = 14          # P134 第 3 条：高 ≥5 级的怪警戒圈外再多留这么多码（加 AGGRO_PAD 共 20 码）
AGGRO_BASE = 20          # 经典版同级怪警戒半径约 20 码，怪每高 1 级 +1 码（5–45 码）
AGGRO_PAD = 6            # 警戒圈外再留这么多码
ESCAPE_DIST = (45, 70, 100)   # 撤离点离复活点的距离候选
ESCAPE_TIMEOUT = 50      # 复活后最多跑这么多秒
DUR_HEALER_MIN = 0.35    # 还没坏的装备里最低耐久低于这个比例：灵魂医者再扣 25% 就接近 0，尽量不用
DUR_REPAIR_AFTER = 0.40  # 复活后最低耐久低于这个比例：马上让队长带去修
ESCAPE_SPELLS = {        # 复活后撤离用的技能（按顺序试，学会了才放）
    "rogue": {"self": ["Vanish", "Sprint", "Evasion"], "target": ["Gouge"]},
    "mage": {"near": ["Frost Nova"], "target": ["Polymorph"]},
    "priest": {"self": ["Power Word: Shield", "Fade"], "near": ["Psychic Scream"]},
    "warrior": {"near": ["Intimidating Shout"], "target": ["Hamstring"]},
    "hunter": {"self": ["Aspect of the Cheetah"], "near": ["Feign Death"], "target": ["Concussive Shot", "Wing Clip"]},
    "druid": {"self": ["Travel Form", "Dash"], "target": ["Entangling Roots"]},
    "paladin": {"self": ["Divine Protection", "Divine Shield"], "target": ["Hammer of Justice"]},
    "shaman": {"near": ["Earthbind Totem"], "target": ["Frost Shock"]},
    "warlock": {"target": ["Fear"], "near": ["Howl of Terror"]},
}


def durability_min(mem, fresh=False):
    """还没坏的已装备物品里最低的 cur/max（全坏了或读不到返回 1.0：灵魂医者不会再让新的装备坏掉）。
    30 秒缓存。另返回值里坏了的件数存在 mem._dur_broken。"""
    c = getattr(mem, "_dur_min_c", None)
    if c and not fresh and time.time() - c[0] < 30:
        return c[1]
    lo, broken = 1.0, 0
    try:
        eq = mem.a.call("equipment")
        for it in ((eq.get("slots") or {}) if isinstance(eq, dict) else {}).values():
            d = (it.get("durability") or {}) if isinstance(it, dict) else {}
            if not d.get("max"):
                continue
            if it.get("broken") or not d.get("cur"):
                broken += 1
                continue
            lo = min(lo, d["cur"] / d["max"])
    except Exception:   # noqa: BLE001
        return 1.0
    mem._dur_broken = broken
    mem._dur_min_c = (time.time(), lo)
    return lo


def _aggro_r(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._aggro_r(*a, **k)


def _threats(mem, center, r=90, use_db=False, ents=None):
    """敌对怪 [(x, y, 警戒半径)]：视野里活着的；use_db 时再加数据库刷新点（视野外的撤离点用）。"""
    my = getattr(mem, "level", 1) or 1
    out = []
    try:
        for e in (ents if ents is not None else mem.look(limit=60)):
            if e.get("kind") != "creature" or not e.get("alive", True) or e.get("reaction") != "hostile":
                continue
            pp = e.get("pos")
            if pp and _math.dist(pp[:2], center[:2]) <= r:
                out.append((pp[0], pp[1], _aggro_r(e.get("level"), my)))
    except Exception:   # noqa: BLE001
        pass
    if use_db:
        try:
            mp = (mem.st or {}).get("map", 0)
            for s in _danger0.spawns_near(mp, center, min(r, 75)):
                if not any(_math.dist(s[:2], q[:2]) < 12 for q in out):
                    out.append((s[0], s[1], _aggro_r(s[3], my)))
        except Exception:   # noqa: BLE001
            pass
    return out


def _margin(p, threats):
    """p 离最近一个警戒圈边缘还有多少码（负数 = 在某只怪的警戒范围里）。"""
    return min((_math.dist(p[:2], t[:2]) - t[2] for t in threats), default=99.0)


def _plan_res_spot(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._plan_res_spot(*a, **k)


def _plan_escape(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._plan_escape(*a, **k)


def _escape_burst(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._escape_burst(*a, **k)


def _run_escape(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._run_escape(*a, **k)


def _after_res_durability(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._after_res_durability(*a, **k)


def _clear_corpse_foes(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._clear_corpse_foes(*a, **k)


def rescue_stranded_ghost(party):
    """P219：队里有灵魂跑了 ≥15 分钟还没复活（06:01–08:23 法师灵魂卡在 (-9169,569) 山脊，服务器寻路 reachable=false，
    寻路 424 次走不出来；队长一直在 at_npc 里「等 Linyeshfive」），就让能复活的牧师 / 圣骑去他的尸体放复活术，
    灵魂接受复活。每 1 分钟最多试一次，最多花 4 分钟。"""
    try:
        ghosts = [x for x in party.members if T._stranded_ghost(x)]
        if not ghosts or time.time() - party.__dict__.get("_rescue_t", 0) < 60:
            return False
        rez = [x for x in party.members if x not in ghosts and _can_res_safe(x)]
        if not rez:
            return False
        # P226：09:09–09:15 牧师每分钟去尸体、每次停在 [-9195,496]（离上次 <25 码）30 次，从没走到；
        # 同一个复活者连续 3 次位置没动，30 分钟内换别的复活者（圣骑 / 另一个牧师）去，全都没动才继续用原来的
        _now = time.time()
        _hist = party.__dict__.setdefault("_rescue_hist", {})
        for _x in rez:
            _h = _hist.get(_x.name)
            _p = tuple(_x.pos[:2])
            if _h and _now - _h["t"] < 1800 and _math.dist(_h["pos"], _p) < 25 and _now - _h["t"] >= 50:
                _h["n"] += 1
            elif not _h or _now - _h["t"] >= 1800 or _math.dist(_h["pos"], _p) >= 25:
                _hist[_x.name] = {"pos": _p, "t": _now, "n": 0}
        _ok = [x for x in rez if _hist.get(x.name, {}).get("n", 0) < 3]
        if _ok and len(_ok) < len(rez):
            log_every(party.leader.a, "p226rot", 300,
                      f"[P226] {'/'.join(x.name for x in rez if x not in _ok)} 去尸体连续 3 次位置没动，换 "
                      f"{_ok[0].name} 去复活 {ghosts[0].name}")
        rez = _ok or rez
        party._rescue_t = t0 = time.time()
        g = ghosts[0]
        log(party.leader.a, f"[P219] {g.name} 灵魂 {round((t0 - g._ghost_since) / 60)} 分钟走不出来，"
                            f"{rez[0].name} 去尸体处复活他")
        while time.time() - t0 < 240 and T._stranded_ghost(g):
            r = rez[0]
            r.status()
            if not T.res_party(r, party):
                # P219b：尸体旁有上限内的普通怪（08:38 三只 Defias Bandit）挡着复活，队长在 300 码外清包，没人去清：
                # 队长和健康的队友直接走到尸体旁把它们打掉，然后回头继续复活
                if _clear_corpse_foes(party, r, g) and time.time() - t0 < 200:
                    continue
                break
            g.a.call("accept_resurrect")
            if (g.status().get("life") or {}).get("state") == "alive":
                log(party.leader.a, f"[P219] {g.name} 已在尸体处复活")
                g._ghost_since = None
                g._post_res = True
                return True
    except Exception as ex:   # noqa: BLE001
        log(party.leader.a, "[P219] 救灵魂出错：", repr(ex)[:100])
    return False


def _handle_death(self):
    """P346：死亡 / 灵魂处理的外壳。只有这里面的 goto 允许灵魂状态继续走（lib.attacked 看 a._ghost_walk），
    14:46 三人死后，死前已经开始的「去训练师」goto 在灵魂状态下继续走了 22 分钟（nav 一直走不通），handle_death 进不来。"""
    self.a._ghost_walk = True
    try:
        return _handle_death_impl(self)
    finally:
        self.a._ghost_walk = False


def _handle_death_impl(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._handle_death_impl(*a, **k)


import actions as _actions  # noqa: E402
_actions.Member.handle_death = _handle_death


def _bag_items_safe(self):
    """P171：08:04 502 掉线重进后 inventory 返回错误体（没有 items / money），actions.Member.bag_items 原样返回，
    于是 KeyError('items')，钱被当成 0，「可用 -14010 铜」55 条，缺技能判断也错。
    读不到有效背包时返回空背包，money 用 ledger 记的最后一次余额，并带 _invalid=True 让调用方跳过（不计退避）。"""
    _timeout = False
    try:
        inv = self.a.call("inventory")
    except (TimeoutError, OSError) as ex:   # P285：00:04:15 leader_tick 的 bag_items 读超时未捕获，整个成员循环出错
        # P316：卖东西整理背包时多个 agent 同时读 inventory，读超时集中在这一刻；先间隔 1.5 秒重读一次，再失败才按槽位充足处理
        inv = None
        try:
            time.sleep(1.5)
            inv = self.a.call("inventory")
        except (TimeoutError, OSError) as ex2:
            log_every(self.a, "bagitems_timeout", 300,
                      f"[背包] inventory 读超时，重读第 1 次仍超时，按槽位充足处理：{repr(ex2)[:60]}")
            _timeout = True
    if isinstance(inv, dict) and isinstance(inv.get("items"), list):
        return inv
    out = {"items": [], "slots_free": 16 if _timeout else 0, "_invalid": True}
    last = _MONEY.get(self.a.n)
    if isinstance(last, int):
        out["money"] = last
    return out


_actions.Member.bag_items = _bag_items_safe


def _cast(self, name, target=None):
    """同 actions.Member.cast，另把最近一次的返回存进 _last_cast，供 [施法失败] 日志写原因（第 22 轮小问题）。"""
    s = self.spell(name)
    if not s:
        self._last_cast = (name, "未学会/找不到法术")
        return False
    kw = {"spell": s["id"]}
    if target:
        kw["target"] = target
    r = self.a.call("cast", **kw)
    self._last_cast = (name, r)
    if not (isinstance(r, dict) and r.get("error")):
        self._cast_t = time.time()                # joinlag：施法（治疗 / 控制 / 远程）也算参战
    # 第 62 轮重开（Gouge / Hammer of Justice 冷却分工）：08:28:29 / 08:28:32 同一只狼先派 Hammer of Justice、2 秒后改派 Gouge，
    # 两次都 spell not ready。控制技能被输出循环 / 别处用掉时 tactics.control_adds 的 _cd 没记到，rolectl 分控不知道在冷却。
    # 所有走 _raw_cast 的施放都在这里记：成功按冷却（技能书 cooldown_ms，没有按常见值）、报 not ready 至少退避 15 秒
    try:
        _cdmap = {"Hammer of Justice": 60, "Gouge": 10, "Kidney Shot": 20, "Cheap Shot": 0, "Kick": 10, "Counterspell": 24}
        if name in _cdmap:
            _mcd = self.__dict__.setdefault("_cd", {})
            if isinstance(r, dict) and r.get("error"):
                if "not ready" in str(r.get("error")).lower():
                    _mcd[name] = max(_mcd.get(name, 0), time.time() + 15)
            else:
                _sec = ((s or {}).get("cooldown_ms") or 0) / 1000 or _cdmap[name]
                if _sec:
                    _mcd[name] = time.time() + _sec
    except Exception:   # noqa: BLE001
        pass
    # P183：10:20–11:17 Linyeshfour / Linyeshfive 同线程在读条期间又发第二个 cast，自己打断自己（castdiag 归因 self_cast）。
    # 记下这条读条的结束时间和线程，_call_diag 里同线程再发 cast 时先等读条读完
    try:
        if not (isinstance(r, dict) and r.get("error")):
            _ct = cast_time(name, (s or {}).get("rank"))
            if _ct:
                self.a._cast_until = time.time() + _ct + 0.05
                self.a._cast_thr = threading.current_thread().name
                self.a.__dict__.setdefault("_hard_ids", set()).add(kw["spell"])   # P185：有读条的法术 id
    except Exception:   # noqa: BLE001
        pass
    return not (isinstance(r, dict) and r.get("error"))


# 外层包装 _cast_wait / _cast_stats 都通过 _raw_cast 调到底层；它们只在 _raw_cast 不存在时才取一次，
# 所以这里直接替换 _raw_cast（行为和原版一样，只多记返回值），热更新后也生效
_actions.Member._raw_cast = _cast


def _fight(self, eid, timeout=75):
    return T.fight(self, eid, timeout, party=getattr(self, "_party", None))


_actions.Member.fight = _fight


def _defend(self):
    """Fight back while in combat. P66：跳过已标记的攻击者（够不到 / 服务器残留、视野里没有的），
    只剩这种攻击者时直接返回，让角色继续正常行动（原版 actions.defend 会对着它空转）。"""
    for _ in range(6):
        st = self.status()
        if not st.get("combat"):
            return
        raw = st.get("attacker_details") or []
        att = [x for x in raw if not T.is_bad(x.get("id"))]
        if raw and not att:
            return
        if not att:
            time.sleep(2)
            continue
        tgt = min(att, key=lambda x: x.get("distance", 99))
        self.fight(tgt["id"])
        self.loot_nearby()


_actions.Member.defend = _defend

# ---------------- death journal (hot-patched) ----------------
DEATHS = _os.path.join(_os.path.dirname(__file__), "deaths.jsonl")


def _recent_deaths_near(x, y, secs=300, r=100, distinct=False, skip_water=False):
    """P176(b)：deaths.jsonl 里最近 secs 秒内、离 (x, y) r 码内的死亡记录数（同一进程时区，time 为本地时间）。
    P723：distinct=True 时同一个人只算 1 人次（营地圈判断用；同一人连死 3 次不是营地）。
    P841：skip_water=True 时 cause 含「溺水」「水中」的记录不计（刷怪点 / 探索点死亡圈用，水里死不是陆地怪群的危险）。"""
    now = time.time()
    n = 0
    _who = set()
    with open(DEATHS, encoding="utf-8") as f:
        lines = f.readlines()[-(200 if secs <= 7200 else 1500 if secs <= 86400 else 6000):]      # P451：2 小时窗口读 200 行；P455：24 小时窗口读 1500 行；P696：48 小时读 6000 行
    for ln in lines:
        try:
            rec = _json.loads(ln)
            t = time.mktime(time.strptime(rec["time"], "%Y-%m-%d %H:%M:%S"))
            p = rec.get("pos") or []
        except Exception:   # noqa: BLE001
            continue
        if 0 <= now - t <= secs and len(p) >= 2 and _math.dist((p[0], p[1]), (x, y)) <= r:
            if skip_water and ("溺水" in str(rec.get("cause")) or "水中" in str(rec.get("cause"))):
                continue
            if distinct:
                _who.add(rec.get("name") or ln[:40])
                n = len(_who)
            else:
                n += 1
    return n


P934_R = 100            # P934：任务来源怪刷新点这么近内有水中死亡记录就降优先级
P934_WIN = 86400        # P934：只看 24 小时内的水中死亡（到期自动解除）
P934_MIN = 2            # P934：至少这么多人次
_P934_CACHE = {}


def _p934_water_risk(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p934_water_risk(*a, **k)


P945_NEAR = 3000        # P945：无任务刷怪候选先限这么远（离队长当前位置）
P945_FAR = 6000         # P945：近圈没有时放宽到这么远
P945_GIVEUP = 900       # P945：候选连续这么多秒全被 P945 拒掉，就停止过滤（降级只记日志）


def _p945_water_pts(m):
    """P945：24 小时内水中 / 溺水死亡点（≥P934_MIN 人次才返回，否则空），缓存 120 秒；出错返回空。"""
    try:
        now = time.time()
        hit = _P934_CACHE.get(("p945", m.map))
        if hit and now - hit[0] < 120:
            return hit[1]
        dp = []
        with open(DEATHS, encoding="utf-8") as f:
            for ln in f.readlines()[-1500:]:
                try:
                    rec = _json.loads(ln)
                    c = str(rec.get("cause") or "")
                    p = rec.get("pos") or []
                    if rec.get("map", 0) == m.map and len(p) >= 2 and ("溺水" in c or "水中" in c) \
                            and 0 <= now - time.mktime(time.strptime(rec["time"], "%Y-%m-%d %H:%M:%S")) <= P934_WIN:
                        dp.append((p[0], p[1]))
                except Exception:   # noqa: BLE001
                    continue
        if len(dp) < P934_MIN:
            dp = []
        _P934_CACHE[("p945", m.map)] = (now, dp)
        return dp
    except Exception:   # noqa: BLE001
        return []


def _p945_filter(m, party, known):
    """P945：无任务刷怪兜底选点的最后一道过滤：①离队长当前位置 ≤P945_NEAR 码，没有再放宽到 P945_FAR（每次放宽写日志）；
    ②点在 24 小时水中死亡点 P934_R 码内的不选（同 P934）；③候选连续 P945_GIVEUP 秒全被拒就不再过滤（只记日志，不让队伍停下）。
    无状态放宽：每次选点重新从近圈评估，所以放宽不会一直生效（到期自动解除）。出错原样返回。"""
    try:
        if not known:
            party._p945_t0 = None
            return known
        wd = _p945_water_pts(m)
        res = {}
        for lim in (P945_NEAR, P945_FAR):
            out = []
            for n, ps in known:
                ps2 = [q for q in ps if dist(m.pos, q) <= lim
                       and not any(_math.dist(d, (q[0], q[1])) <= P934_R for d in wd)]
                if ps2:
                    out.append((n, ps2))
            res[lim] = out
            if out:
                break
        out = res.get(P945_NEAR) or res.get(P945_FAR)
        if out:
            party._p945_t0 = None
            if not res.get(P945_NEAR):
                log_every(m.a, "p945far", 300, f"[P945] {P945_NEAR} 码内没有可选刷怪点，放宽到 {P945_FAR} 码：{'/'.join(k[0] for k in out[:4])}")
            return out
        t0 = getattr(party, "_p945_t0", None) or time.time()
        party._p945_t0 = t0
        if time.time() - t0 >= P945_GIVEUP:
            log_every(m.a, "p945giveup", 300, f"[P945] 候选连续 {round((time.time() - t0) / 60)} 分钟被距离 / 水域过滤拒光，停止过滤，照原候选走")
            return known
        log_every(m.a, "p945rej", 120, f"[P945] {len(known)} 种怪的候选点都在 {P945_FAR} 码外或水域死亡点 {P934_R} 码内，不选"
                  f"（{'/'.join(k[0] for k in known[:3])}，最近 {round(min(dist(m.pos, p) for _n, _ps in known for p in _ps))} 码），"
                  f"{P945_GIVEUP} 秒后解除过滤")
        return []
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p945err", 600, f"[P945] 选点过滤出错：{repr(ex)[:100]}")
        return known


def _my_killers(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._my_killers(*a, **k)


def _recent_death_pts(secs=7200):
    """P724：deaths.jsonl 里最近 secs 秒内的死亡点 [(x, y)]（读法同 _recent_deaths_near）。"""
    now = time.time()
    out = []
    with open(DEATHS, encoding="utf-8") as f:
        lines = f.readlines()[-200:]
    for ln in lines:
        try:
            rec = _json.loads(ln)
            t = time.mktime(time.strptime(rec["time"], "%Y-%m-%d %H:%M:%S"))
            p = rec.get("pos") or []
        except Exception:   # noqa: BLE001
            continue
        if 0 <= now - t <= secs and len(p) >= 2:
            out.append((p[0], p[1]))
    return out


P724_NEAR_DEATH = 250     # P724：离队长 ≤250 码的死亡点算「队伍已在这一带」，不当路线风险
P724_FP_R = 500           # P724：兜底只解封离队长 ≤500 码的飞行点
P724_FP_WAIT_S = 600      # P724：飞行点被封满 10 分钟仍没进展就解封


def _p724_unblock(party, npc, wa):
    """P724：离队长 ≤P724_FP_R 码的飞行点被 _npc_skip 封住满 P724_FP_WAIT_S 秒仍没人起飞时，清掉封禁和 P619 tried。
    返回 True 表示已解封。"""
    try:
        if wa > P724_FP_R:
            return False
        now = time.time()
        first = party.__dict__.setdefault("_p724_first", {})
        if party.__dict__.get("_npc_skip", {}).get(npc, 0) <= now:
            first.pop(npc, None)
            return False
        t0 = first.setdefault(npc, now)
        if now - t0 < P724_FP_WAIT_S:
            return False
        party._npc_skip.pop(npc, None)
        first.pop(npc, None)
        for k in [k for k in party.__dict__.get("_p619_tried", {}) if npc in k]:
            party._p619_tried.pop(k, None)
        log(party.leader.a, f"[P724] 飞行点 {npc}（离队长 {round(wa)} 码）被封 {round((now - t0) / 60)} 分钟仍没进展，"
                            f"解除 _npc_skip / P619 tried，全队聚齐后一起过去起飞")
        return True
    except Exception as ex724:   # noqa: BLE001
        log_every(party.leader.a, "p724err", 600, f"[P724] 解封出错：{repr(ex724)[:80]}")
        return False


_M = _actions.Member
if not hasattr(_M, "_raw_status"):
    _M._raw_status = _M.status            # keep the original once, re-wrap on every reload
    _M._raw_events = _M.events


_HIST = {}     # agent n → recent status samples from EVERY status call (walking code calls the API directly)


def _hist_add(n, st):
    if not (isinstance(st, dict) and st.get("pos")):
        return
    h = _HIST.setdefault(n, [])
    h.append({"t": time.time(), "hp": st.get("hp_pct"), "z": st["pos"].get("z"),
              "pos": [round(st["pos"]["x"], 1), round(st["pos"]["y"], 1), round(st["pos"]["z"], 1)],
              "att": [(a.get("name"), round(a.get("distance") or 0)) for a in st.get("attacker_details") or []],
              "swim": st.get("swimming"), "breath": st.get("breath"),
              "combat": st.get("combat"), "state": (st.get("life") or {}).get("state")})
    del h[:-80]
    try:
        _kb_check(n, h)
    except Exception:   # noqa: BLE001
        pass
    try:                                         # 用户 2026-11-21：进战延迟指标（joinlag.py）
        _jm = next((y for y in _all_members() if y.a.n == n), None)
        if _jm is not None:
            _joinlag.sample(_jm, getattr(_jm, "_party", None), st)
    except Exception:   # noqa: BLE001
        pass


import joinlag as _joinlag  # noqa: E402
_il.reload(_joinlag)
import spawntimer as _ST_  # noqa: E402  — 刷新点计时（用户 2026-11-24），跟着 brain 一起热更新
_il.reload(_ST_)


# ---- 击飞检测（用户 2026-11-20 10:20 要求第 1 条）----
# 本地世界库没有怪物技能表（creature_spell_list / creature_ai_scripts 都是空的），
# 所以从战斗中的位置跳变来认：两次 status 之间 ≥KB_MIN 码、速度远超跑步、身边有攻击者、
# 自己没放冲锋/拦截/闪现，就算一次被击飞，记下当时贴身的怪名到 knockback_mobs.json。
KB_FILE = _os.path.join(_os.path.dirname(__file__), "knockback_mobs.json")
KB_MIN = 10          # 码
KB_SPEED = 12        # 码/秒；跑步约 7
KB_SELF = {100, 6178, 11578, 20252, 20616, 20617, 1953}   # Charge / Intercept / Blink 各等级
_KB_CAST = {}        # agent n → 最近一次位移技能的时间


def _kb_load():
    try:
        with open(KB_FILE, encoding="utf-8") as f:
            return _json.load(f)
    except Exception:   # noqa: BLE001
        return {}


def _kb_check(n, h):
    if len(h) < 2:
        return
    a, b = h[-2], h[-1]
    dt = b["t"] - a["t"]
    if not (0 < dt <= 2.5) or b.get("state") != "alive" or not b.get("combat"):
        return
    d = dist(a["pos"][:2], b["pos"][:2])
    if d < KB_MIN or d / dt < KB_SPEED or time.time() - _KB_CAST.get(n, 0) < 3:
        return
    near = [nm for nm, dd in a["att"] if dd <= 8] or [nm for nm, dd in b["att"] if dd <= 12]
    b["jump"] = round(d)
    if not near:
        return
    db = _kb_load()
    for nm in set(near):
        r = db.setdefault(nm, {"n": 0, "jumps": []})
        r["n"] += 1
        r["last"] = time.strftime("%Y-%m-%d %H:%M:%S")
        r["jumps"] = (r.get("jumps", []) + [[n, round(d), round(a["pos"][2] - b["pos"][2])]])[-5:]
    with open(KB_FILE + ".tmp", "w", encoding="utf-8") as f:
        _json.dump(db, f, ensure_ascii=False, indent=1)
    _os.replace(KB_FILE + ".tmp", KB_FILE)
    print(f"[{time.strftime('%H:%M:%S')}][a{n}]", f"[击飞] {round(d)} 码 / {dt:.1f} 秒，高度变化 "
          f"{round(b['pos'][2] - a['pos'][2])} 码，贴身的怪：{', '.join(sorted(set(near)))}", flush=True)


def _status_hist(self):
    prev = dict(self.__dict__.get("st") or {})
    try:
        st = _M._raw_status(self)         # the API wrapper already recorded it in _HIST
    except (TimeoutError, OSError):
        # P223：服务器偶尔 502 / 读超时（21:51 起 10 小时 84 个 Traceback，整轮 tick 作废）：重试一次，还不行沿用上次状态
        time.sleep(1.5)
        try:
            st = _M._raw_status(self)
        except (TimeoutError, OSError):
            if prev:
                log_every(self.a, "status_timeout", 300, "[状态] status 读超时，沿用上一次的状态")
                return self.__dict__.get("st") or prev
            raise
    self._st_fresh_t = time.time()        # P419：最近一次真正读到的 status 时间（沿用旧状态时不更新）
    # 2026-11-21：服务器抖动时 status 会带回空字段（level_num / hp_pct / power 为 null，cmangos-mcp #31），
    # 之后 party_level 的 sum、common_tick 的 hp_pct >= 25 都报 TypeError（6 小时约 180 次，整轮 tick 作废）。
    # 空字段沿用上一次的值
    if isinstance(st, dict) and prev:
        for k in ("level_num", "level", "hp_pct", "hp", "power", "pos", "life", "zone", "map"):
            if st.get(k) is None and prev.get(k) is not None:
                st[k] = prev[k]
        if self.__dict__.get("st") is not st and isinstance(self.__dict__.get("st"), dict):
            for k in ("level_num", "level", "hp_pct", "hp", "power", "pos", "life", "zone", "map"):
                if self.st.get(k) is None and prev.get(k) is not None:
                    self.st[k] = prev[k]
    h = _HIST.get(self.a.n) or []
    self._hist = h
    if h and isinstance(st, dict) and st.get("pos"):
        if h[-1]["state"] == "dead" and not getattr(self, "_death_logged", False):
            self._death_logged = True
            _record_death(self, st)
        elif h[-1]["state"] == "alive":
            self._death_logged = False
    return st


def _events_hist(self):
    evs = _M._raw_events(self)
    # P173：二次死亡不进 deaths.jsonl（08:39:49 / 08:41:13 的 evt: you died 都没记）。状态路径要等到看见 alive 才解除
    # _death_logged，复活后 30–90 秒内又死、中间没采到 alive 的样本就被吞掉。收到「you died」事件、
    # 上次记录已过 30 秒、现在状态确实是 dead 时，补记一条（late=true）
    try:
        if any("you died" in str(e).lower() for e in evs) and getattr(self, "_death_logged", False) \
                and time.time() - getattr(self, "_death_rec_t", 0) > 30:
            _h = _HIST.get(self.a.n) or []
            _st = self.st if isinstance(self.st, dict) else {}
            # P192：13:01:43 Linyeshfour 复活后又死，deaths.jsonl 没有第二条（_hist 末项不是 dead）。
            # 现在的状态是死亡 / 幽灵 / 血量 0 也算
            _dead_now = (_h and _h[-1].get("state") == "dead") or (_st.get("life") or {}).get("state") in ("dead", "ghost") \
                or _st.get("hp_pct") == 0
            if _dead_now and _st.get("pos"):
                _record_death(self, self.st, late=True)
    except Exception:   # noqa: BLE001
        pass
    eh = self.__dict__.setdefault("_evhist", [])
    eh.extend((time.time(), e) for e in evs)
    del eh[:-60]
    return evs


def _death_cause(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._death_cause(*a, **k)


def _record_death(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._record_death(*a, **k)


_M.status = _status_hist
_M.events = _events_hist


# ---------------- heal statistics (hot-patched) ----------------
import stats as _stats
_il.reload(_stats)
if not hasattr(_M, "_raw_cast"):
    _M._raw_cast = _M.cast


def _cast_stats(self, name, target=None):
    ok = _M._raw_cast(self, name, target)
    if ok and name in (C.HEALS.get(self.cls) or []) and name != "Power Word: Shield":
        try:
            sp = self.spell(name)
            tgt = self
            party = getattr(self, "_party", None)
            if target and party:
                info = self.a.call("party") if False else None
            _stats.record_heal(self, name, (sp or {}).get("id"), tgt.name, tgt.cls, tgt.level,
                               tgt.st.get("hp_pct"))
        except Exception:   # noqa: BLE001
            pass
    return ok


_M.cast = _cast_stats


# ---------------- bag cleanup rules (hot-patched) ----------------
_ITEM_CLASS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "item_class.json")))
COOK_MAT_WORDS = ("Meat", "Egg", "Flank", "Haunch", "Rib", "Wing", "Leg", "Tail", "Fin", "Claw",
                  "Snout", "Steak", "Clam", "Fish", "Spice", "Venison", "Mutton")   # everyone cooks
KEEP_WORDS = ("Hearthstone", "Bandage", "Potion")   # P85：绷带是战后回血用的，清包不卖；P743：Healing/Mana/Rage 药水也不卖（白色消耗品曾被当杂物卖光，牧师自保没药）
# P87：清包卖掉 Skinning Knife / Blacksmith Hammer，几分钟后又「全队去买专业工具」。专业工具一律保留
# （只有学了专业才会买，所以背包里有就是在用的）
TOOL_KEEP = tuple(P.TOOLS.values()) + ("Fishing Pole",)
QUEST_KEEP = set()
# 用户规则（2026-11-20）：贝壳这类右键能打开的物品（开出蚌肉、珍珠等）要先打开，不能直接卖。
# 清单从 classic.db 导出：Flags&4（有战利品）、lockid=0（不用开锁）、有 item_loot_template、非任务物品
OPENABLE = {int(k): v for k, v in _json.load(open(_os.path.join(_os.path.dirname(__file__), "openable.json"))).items()}
OPEN_FREE_MIN = 2          # 打开前至少留 2 格（蚌肉 + 珍珠）
_open_fail = {}            # (name, item_id) -> 失败次数；连续 3 次打不开就不再试，交给清包按普通物品处理


def open_containers(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.open_containers(*a, **k)


def _quest_items(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_items(*a, **k)


def _junk_ids(self, keep_ids=()):
    """Sell: grey items, white/green gear nobody can use (see items rules), and white trade goods /
    materials that no current quest needs. Keep food, drink, conjured items, quest items, Hearthstone."""
    import items as I
    import classes as CC
    inv = self.bag_items()
    keep_names = _quest_items(self)
    party = getattr(self, "_party", None)
    if party:
        for x in party.members:
            keep_names |= _quest_items(x)
    eq = None
    junk = []
    for it in inv.get("items", []):
        n = it["name"]
        if it["id"] in keep_ids or n in keep_names or any(w in n for w in KEEP_WORDS):
            continue
        if n in TOOL_KEEP or tool_family(n):
            continue                        # 专业工具不进批量卖（batch_sell 会把同 id 的每一件都卖掉），由 sell_extra_tools 每类留品质最高的 1 个
        if it["id"] in OPENABLE and _open_fail.get((self.name, it["id"]), 0) < 3:
            continue                        # 贝壳等能打开的物品：先打开，不卖
        if self.cls == "rogue":
            try:
                import lockpick as _lp
                if it["id"] in _lp.lockboxes():
                    continue                # 盗贼自己的带锁物品留着开锁（练 Lockpicking），开不了的 30 分钟后再试
            except Exception:   # noqa: BLE001
                pass

        if n.startswith("Conjured") or any(w in n for w in CC.FOOD_WORDS + CC.DRINK_WORDS):
            continue
        if it.get("quality") == 0:
            junk.append(it["id"])
            continue
        inf = I.info(self.a, it["id"]) or {}
        if inf.get("bind") == "quest" or inf.get("class") == "quest":
            continue
        if inf.get("slot") == "bag" or inf.get("class") == "container" or _bag_size(it["id"]) > 0:
            continue                        # P429：背包类物品不当垃圾卖（11:43 把刚花 9 金买的 Huge Brown Sack 当白色杂物卖了），由 equip_bags 装上
        if I.is_equipment(inf):
            eq = eq or self.a.call("equipment")
            worn = {v.get("id") for v in eq.get("slots", {}).values()}
            if it["id"] in worn or I.upgrade_value(self.a, self.cls, self.level, eq, inf, lead=I.SOON) > 0:
                continue
            q = inf.get("quality_id", 1)
            # 绿装及以上不卖：先看自己/队友/另一队谁能穿（gear_in_town），都穿不了再交给附魔师分解。
            # 已经绑定（拾取绑定、穿过的装备后绑定、交易被拒）又用不到的绿装及以下：交不出去，卖掉（用户规则 2026-11-19）
            if q <= 1 or (q <= 2 and I.is_bound(self.name, it["id"], inf)):
                junk.append(it["id"])
            continue
        icls = _ITEM_CLASS.get(str(it["id"]))
        if icls == 7:
            try:                            # 用户 2026-11-20：队里有人的配方用得上的材料（布卷、皮革、线……）留着练专业
                import crafting as _cr
                if party and it["id"] in _cr.reagents_for(party):
                    continue
            except Exception:   # noqa: BLE001
                pass
            # 生活职业材料：队伍里有人的专业用得上就全部保留（交给制作者 / 存银行 / 以后拍卖），
            # 没人用得上的商业材料才卖给商人
            if MAT.category(n) or any(w in n for w in COOK_MAT_WORDS) or (inf.get("sell_price") or 0) == 0:
                continue
            junk.append(it["id"])
            continue
        if icls == 12:
            continue                        # 12 = 任务物品: keep
        if inf.get("quality_id", 1) <= 1 and (inf.get("sell_price") or 0) > 0:
            junk.append(it["id"])           # white misc / consumables nobody needs
    return junk


_M.junk_ids = _junk_ids


# ---------------- bank (hot-patched) ----------------
_BANKERS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "bankers.json")))


def _bank_useful_ids():
    """两队里有人会的制作配方（裁缝/制皮/锻造/炼金/工程）用得上的材料 id。不在这里面的材料存银行没用。"""
    c = globals().get("_BANK_USEFUL")
    if c and time.time() - c[0] < 600:
        return c[1]
    cr = _crafting()
    out = set()
    cook = False
    for y in _all_members():
        try:
            for r in cr.known(y).values():
                out |= {i for i, _ in r["reagents"]}
        except Exception:   # noqa: BLE001
            pass
        try:
            cook = cook or "Cooking" in (getattr(y, "_skills", None) or set()) or "Cooking" in P._prof_values(y)
        except Exception:   # noqa: BLE001
            pass
    globals()["_BANK_USEFUL"] = (time.time(), out, cook)
    return out


def _bank_any_cook():
    _bank_useful_ids()
    return globals()["_BANK_USEFUL"][2]


def _bank_junk(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_junk(*a, **k)


_COOK_USE = {}


def _cook_useful(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._cook_useful(*a, **k)


FOOD_KEEP = 20          # 用户 2026-11-22「过多的食物也存银行」，2026-11-23「有一组食物就够了」：身上留一组（20 个）吃的，多出来的整组存银行
DRINK_KEEP = 40         # 喝的（用法力的职业）仍留 40 个
FOOD_LOW = 10           # 身上吃的 / 喝的少于这个数、银行快照里有，就取出来


def _food_kind(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._food_kind(*a, **k)


def _food_surplus(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._food_surplus(*a, **k)


def _food_from_bank(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._food_from_bank(*a, **k)


LINEN_KEEP_STACKS = 2   # 用户 2026-11-25：亚麻布身上留两组给法师练裁缝，多的存银行
LINEN_ID = 2589


_QREQ = globals().get("_QREQ") or {}


def _quest_req_ids(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_req_ids(*a, **k)


def _bag_count(mem, iid):
    return sum(int(it.get("count") or 0) for it in (mem.bag_items().get("items") or []) if it.get("id") == iid)


def _bag_short(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bag_short(*a, **k)


def _quest_bank_take(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_bank_take(*a, **k)


def _bank_unskip(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._bank_unskip(*a, **k)


MAKER_PROF = {"ore": "Blacksmithing", "herb": "Alchemy", "leather": "Leatherworking", "enchant": "Enchanting"}


def _maker_unused(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._maker_unused(*a, **k)


BANK_SLOTS_OK = 2            # 用户 2026-11-25「买第 1 格银行背包栏」「第二个格也买了」：每人买到第 2 格（10 银 + 1 金），再往后先问
BANK_SLOT_MAX_COST = 10000   # 只有下一格不超过 1 金才买（第 3 格 10 金，要用户再批准）
# 用户 2026-11-28 17:55「先买银行栏位扩容」「多买几个」「根据财力」：背包和银行都满（P710）。按财力往上买，最多 6 格；
# 每买一格要留下买包的钱（Heavy Brown Bag 10 格 2 金）、职业技能钱（class_reserve）和 BANK_MONEY_KEEP 余钱
BANK_SLOTS_MAX = 6
BANK_BAG_COST = 20000        # Heavy Brown Bag（暴风城 Thurman Mullby / Alyssa Griffith，classic.db npc_vendor）
BANK_MONEY_KEEP = 200000     # 买完栏位和包身上至少留 20 金
BAG_NEAR_BANK = 200          # 包商人离银行职员这么近才顺路去买


def _bank_maint(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_maint(*a, **k)


def _p620_carried(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._p620_carried(*a, **k)


BANK_FREE_KEEP = 4
COOK_RAW = ("Egg", "Rib", "Snout", "Spider Leg", "Murloc Fin", "Murloc Eye", "Okra", "Flank", "Haunch", "Meat", "Claw", "Wing")


def _cook_raw(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._cook_raw(*a, **k)


def _bank_bag_slots(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_bag_slots(*a, **k)


def _p710_fetch_bags(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._p710_fetch_bags(*a, **k)


P710_BAG_IDS = (4497, 4498, 4496)   # Heavy Brown Bag / Brown Leather Satchel / Small Brown Pouch（商人包，专为银行栏买的）


def _p710_place_bought(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._p710_place_bought(*a, **k)


def _bank_surplus(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_surplus(*a, **k)


BANK_WALK = 80          # 在城镇 NPC 旁时，这么远内有银行职员就顺手把多余材料存进去
BANK_FAR = 200          # 看不到银行职员时，已知银行职员在这么远内就走过去存（只在有东西要存 / 取时）


def _bank_snapshot(agent, tool, args, out):
    """用户 2026-11-21「银行物品不能直接查询，每次经过银行打开仓库后做本地缓存快照」。
    挂在 mcp.Agent.call 上：任何代码路径（包括角色 agent 改的 roles/*.py）调 bank 打开仓库，都把返回的仓库内容
    记进 bot/bank_memory.json（crafting.remember_bank），之后制作、买工具都按这份记录判断，不专门跑银行确认。"""
    if tool != "bank" or not isinstance(out, dict) or out.get("error"):
        return
    if not any(k in out for k in ("items", "stored")):
        return
    mem = next((x for p in list(_PARTY_OF_LEADER.values()) for x in p.members if x.a is agent), None)
    if mem is None:
        return
    import crafting as _crb
    _crb = _crafting()
    _crb.remember_bank(mem, out)


import mcp as _mcp_bank  # noqa: E402
_mcp_bank._bank_hook = _bank_snapshot


def town_bank(m):
    """经过城镇（任何 NPC 互动后）：附近有银行职员、身上有多余材料就存进银行。第一次会顺便"开通"并记下容量。
    每人最多 10 分钟一次。不为存仓专程跑远路（升级优先）。"""
    if time.time() - getattr(m, "_town_bank_t", 0) < 600 or m.st.get("combat"):
        return 0
    _bank_full = time.time() - getattr(m, "_bank_full_t", 0) < 3600   # P384：银行满了，60 分钟内不再存（取照样取）
    m._town_bank_t = time.time()
    items = [i for i in _bank_surplus(m) if i != LINEN_ID]     # 亚麻布在下面按组数单独存
    put, take = [], []
    try:                                       # 用户 2026-11-20：制作材料看仓库（按记忆，不专门跑去确认）
        _cr = _crafting()
        put, take = _cr.bank_moves(m)
        qn = _quest_items(m)
        put = [i for i in put if not any(it["id"] == i and it["name"] in qn for it in m.bag_items().get("items", []))]
        put = [i for i in put if i not in _quest_req_ids(m.level or 1)
               or any(it["id"] == i and MAT.category(it["name"]) for it in m.bag_items().get("items", []))]
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "bankcraft_err", 1800, f"[银行] 算制作材料出错：{repr(ex)[:80]}")
    items = list(dict.fromkeys(list(items) + list(put)))
    rec_put, rec_take = [], []
    food_put = []
    try:                                       # 用户 2026-11-21：暂时学不了的配方存银行，能学了再取出来学
        rec_put = recipes_to_bank(m)
        rec_take = recipes_from_bank(m)
        # 用户 2026-11-25：要寄给 Linainverse 的物品不存回银行；银行里的按件数取出来（取一件扣一件）
        _mo_send, _mo_take = mail_out_ids(m.name), mail_out_ids(m.name, "withdraw")
        rec_put = [i for i in rec_put if i not in _mo_send]
        items = [i for i in items if i not in _mo_send]
        _mo_list = [iid for iid, n in _mo_take.items() if iid in _crafting().bank_mem(m) for _ in range(n)]
        items = list(dict.fromkeys(list(items) + rec_put))
        take = list(take) + [i for i in rec_take if i not in take]
        # 用户 2026-11-22「不要在银行里存垃圾」：以前存进去的垃圾取出来，下次清包卖掉（谁的任务还要的不取）
        _qall = set()
        for _y in _all_members():
            _qall |= set(_quest_items(_y))
        _bn = _crafting().bank_names(m)
        junk_take = [i for i in _crafting().bank_mem(m) if i not in take and _bn.get(i) not in _qall
                     and _bank_junk(m, i, _bn.get(i))]
        take = list(take) + junk_take
        # 用户 2026-11-22「过多的食物也存银行」：多出来的食物整组存（同一种几组就存几次，不去重）；身上快没吃的了再取
        food_put = _food_surplus(m)
        # 用户 2026-11-25：多出来的亚麻布整组存，同一种几组就存几次（上面 items 按 id 去重，只会存一组）
        _lin = [it["id"] for it in m.bag_items().get("items", []) if it["name"] == "Linen Cloth"]
        food_put = list(food_put) + _lin[:max(0, len(_lin) - LINEN_KEEP_STACKS)]
        take = list(take) + [i for i in _food_from_bank(m) if i not in take]
        take = list(take) + _mo_list                 # 要寄出的：同一种几件就取几次（不去重）
        # 用户 2026-11-25「三处都改，下次进城取鱼鳍」：任务要收集、背包里不够、银行里有的，取出来
        _qt = [iid for iid in _quest_bank_take(m) if iid not in take]
        if _qt:
            log(m.a, f"[银行] 任务要的物品背包里不够，从仓库取出：{_qt}")
        take = list(take) + _qt
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "bankrec_err", 1800, f"[银行] 算配方存取出错：{repr(ex)[:80]}")
    try:                                       # 用户 2026-11-21：剥皮刀 / 矿锄要随身带；记录里在银行、背包没有就取出来
        _bagn = {it["name"] for it in m.bag_items().get("items", [])}
        _bk = _cr.bank_mem(m)
        _sk = getattr(m, "_skills", None) or set()
        for _prof, _tool in P.TOOLS.items():
            _tid = P.TOOL_IDS.get(_tool)
            if _prof in _sk and _tool not in _bagn and _tid in _bk and _tool != "Blacksmith Hammer":
                take = list(take) + [_tid]
    except Exception:   # noqa: BLE001
        pass
    if _bank_full:
        items, food_put = [], []
    if not items and not take and not food_put and getattr(m, "_bank_slots_done", False) \
            and not any(_bag_size(it["id"]) for it in m.bag_items().get("items", [])):
        return 0
    bs = [e for e in m.look(limit=60) if "banker" in (e.get("roles") or []) and e.get("distance", 99) <= BANK_WALK]
    if not bs:
        # 用户 2026-11-23「用不到的配方也存银行」：暴风城常去的商人 Gunther Weller 离银行 141 码，look 看不到银行职员，
        # 配方和多余食物一直存不进去。已知银行职员（bankers.json）在 BANK_FAR 码内就走过去，到了再找职员。
        try:
            _kb = [b for b in _BANKERS if b["map"] == m.map and _math.dist((b["x"], b["y"]), m.pos[:2]) <= BANK_FAR]
            if _kb:
                _b = min(_kb, key=lambda b: _math.dist((b["x"], b["y"]), m.pos[:2]))
                goto(m.a, _b["x"], _b["y"], _b["z"], tol=3.5, timeout=60)
                m.status()
                bs = [e for e in m.look(limit=60) if "banker" in (e.get("roles") or []) and e.get("distance", 99) <= 20]
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "bankwalk_err", 1800, f"[银行] 走去银行出错：{repr(ex)[:80]}")
    if not bs:
        return 0
    ent = min(bs, key=lambda e: e["distance"])
    if ent["distance"] > 4:
        goto(m.a, *ent["pos"], tol=3.5, timeout=45)
    info = m.a.call("bank", target=ent["id"])
    if not getattr(m, "_bank_opened", False):
        m._bank_opened = True
        cap = (info.get("capacity") or info.get("slots_total")) if isinstance(info, dict) else None
        log(m.a, f"[银行] 在 {ent['name']} 开通仓库，容量 {cap}")
    try:
        if _bank_maint(m, ent, info) or True:
            info = m.a.call("bank", target=ent["id"])
        items, food_put = _p620_carried(m, items), _p620_carried(m, food_put)   # P620：先核对背包再存
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "bankslot_err", 1800, f"[银行] 背包栏出错：{repr(ex)[:100]}")
    n = 0
    _p667_nr, _p667_bad = 0, set()
    for iid in list(items) + list(food_put):
        if iid in _p667_bad:
            continue                              # P667：同一物品失败过不重试
        r = m.a.call("deposit", target=ent["id"], item=str(iid))
        if isinstance(r, dict) and r.get("error"):
            log(m.a, "[银行] 存仓失败:", str(r["error"])[:80],
                f"（物品 {iid}，已存 {n} 件，容量 {info.get('capacity') or info.get('slots_total') if isinstance(info, dict) else '?'}）")
            _e667 = str(r["error"]).lower()
            if "no room" in _e667:
                _p667_nr += 1
                _p667_bad.add(iid)
                log_every(m.a, "p667_nr2", 300, f"[P667] 存仓 no room（物品 {iid}），已存 {n} 件，第 {_p667_nr} 次失败")
                if _p667_nr >= 3:
                    if n == 0:
                        _bank_full_mark(m)    # P708：落盘（P667：一件都没存进去才记满）
                    break
                continue                      # P667：换下一件试，可能能叠进已有堆
            if "aren't carrying" in _e667:
                _p667_bad.add(iid)
                continue                      # P667：已不在背包的跳过，不挡后面的
            break
        n += 1
    if n == 0 and _p667_nr and _p667_nr < 3:
        _bank_full_mark(m)                    # P667：待存件数少、全 no room，也记银行满
    got = 0
    _mo_take2 = mail_out_ids(m.name, "withdraw")
    for iid in take:
        r = m.a.call("withdraw", target=ent["id"], item=str(iid))
        if isinstance(r, dict) and r.get("error"):
            log(m.a, "[银行] 取材料失败:", str(r["error"])[:80])
            break
        got += 1
        if _mo_take2.get(iid, 0) > 0:
            _mo_take2[iid] -= 1
            mail_out_withdrawn(m.name, iid)
            log(m.a, f"[寄出] 从银行取出 {iid}，下次经过邮箱寄给 Linainverse")
    try:
        _cr.remember_bank(m, m.a.call("bank", target=ent["id"]))   # 记下仓库里现在有什么
    except Exception:   # noqa: BLE001
        pass
    if n:
        log(m.a, f"[银行] 把 {n} 组暂时用不到的物品存进仓库{'（含 ' + str(len(put)) + ' 组缺另一种材料的制作材料）' if put else ''}"
                 f"{'（含 ' + str(len(rec_put)) + ' 张暂时没人能学的配方）' if rec_put else ''}")
    if rec_take and got:
        log(m.a, f"[银行] 取出 {len(rec_take)} 张现在能学的配方，马上学（或交给能学的队友）")
        try:
            _rp = next((p for p in _PARTY_OF_LEADER.values() if m in p.members), None)
            if _rp is not None:
                _recipe_member(m, _rp)
        except Exception as ex:   # noqa: BLE001
            log(m.a, f"[配方] 取出后学习出错：{repr(ex)[:80]}")
    if got:
        _bank_unskip(m)
        log(m.a, f"[银行] 从仓库取出 {got} 组制作材料，凑齐了配方，接着做")
        try:
            _cr.tick(m, getattr(m, "_party", None), budget_s=90, force=True)
        except Exception as ex:   # noqa: BLE001
            log(m.a, f"[练专业] 出错：{repr(ex)[:80]}")
    return n + got


def _bankable(mem):
    """Items worth keeping but not needed in the bags right now."""
    import items as I
    import classes as CC
    keep = _quest_items(mem)
    _qreq = _quest_req_ids(mem.level or 1)
    out = []
    eq = mem.a.call("equipment")
    worn = {v.get("id") for v in eq.get("slots", {}).values()}
    junk = set(mem.junk_ids())
    for it in mem.bag_items().get("items", []):
        n = it["name"]
        if it["id"] in _qreq and not MAT.category(n):
            continue                                   # 用户 2026-11-25「任务物品不要存到银行」（Murloc Fin 存进去后交不了任务）
        if it["id"] in junk or it["id"] in worn or n in keep or n == "Hearthstone" \
                or n.startswith("Conjured") or any(w in n for w in CC.FOOD_WORDS + CC.DRINK_WORDS):
            continue
        inf = I.info(mem.a, it["id"]) or {}
        if inf.get("class") == "consumable":
            continue                                   # P45：药剂/药水/卷轴/绷带留在身上用
        if I.is_equipment(inf) and I.upgrade_value(mem.a, mem.cls, mem.level, eq, inf, lead=I.SOON) > 0:
            continue                                   # will equip it (now or after levelling)
        if I.is_equipment(inf) and (inf.get("quality_id") or 0) >= 2 and mem.name != ENCHANTER:
            continue                                   # 绿装留在包里：等顺路寄给另一队能穿的人或附魔师
        out.append(it["id"])
    return out


BANK_FP_NEAR = 600      # 用户 2026-11-25「去银行用飞行或者炉石」：落地飞行点离银行这么近才算能飞过去


def _bank_via(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_via(*a, **k)


BANK_FULL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_full.json")
BANK_MEM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_memory.json")   # P708：「no room」时间落盘，重启不丢（不放进 bank_memory.json，免得看板按角色名遍历时撞上）


def _bank_full_mark(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_full_mark(*a, **k)


def _bank_full_until(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_full_until(*a, **k)


def group_bank(m, party):
    """After selling, if bags are still nearly full, the group walks to the nearest banker."""
    _until = _bank_full_until(party)     # P708：重启后也认；到期无新证据延长到 24 小时
    if time.time() < _until:
        log_every(m.a, "bankfull", 1800, "[P384][P708] 银行满了（no room），"
                  f"冷却到 {time.strftime('%H:%M', time.localtime(_until))}，不专程去存仓")
        return False
    tight = [x for x in party.members if x.bag_items().get("slots_free", 16) < 4]
    if not tight or not any(_bankable(x) for x in tight):
        return False
    here = m.pos
    bs = [b for b in _BANKERS if b["map"] == m.map]
    if not bs:
        return False
    # P707：同一处有几位银行职员（暴风城 John / Olivia / Newton Burnside）。上一位被 at_npc 记成「走不到 / 上不去」
    # （_npc_skip，P618 站位 z 差 >5）时换同地图另一位，不再反复选同一位（15:09 a1/a5 在 z=75 上不去 John，5 分钟后又选 John）
    try:
        _sk707 = party.__dict__.get("_npc_skip", {})
        _ok707 = [x for x in bs if _sk707.get(x["name"], 0) <= time.time()]
        if _ok707 and len(_ok707) < len(bs):
            log_every(m.a, "p707_alt", 600, f"[P707] 银行职员 {[x['name'] for x in bs if x not in _ok707]} 近期走不到，换 "
                                           f"{min(_ok707, key=lambda x: _math.dist((x['x'], x['y']), here[:2]))['name']}")
            bs = _ok707
    except Exception as ex707:   # noqa: BLE001
        log_every(m.a, "p707_err", 600, f"[P707] 选银行职员出错：{repr(ex707)[:80]}")
    b = min(bs, key=lambda b: _math.dist((b["x"], b["y"]), here[:2]))
    bd = _math.dist((b["x"], b["y"]), here[:2])
    # 用户 2026-11-25「去银行用飞行或者炉石」：11-25 04:05 队伍在 Lakeshire，最近的银行（暴风城）直线 2500 码以外，
    # 原来直接「太远，暂不存仓」。银行远时先看能不能炉石 / 飞过去：能的话不受 2500 码和步行路线危险度限制
    via, via_txt = _bank_via(m, party, (b["x"], b["y"], b["z"])) if bd > 300 else (None, "")
    if bd > 2500 and not via:
        log(m.a, "最近的银行太远，也没有能飞 / 炉石过去的路，暂不存仓")
        return False
    if via:
        log(m.a, f"[银行] {b['name']} 在 {round(bd)} 码外，{via}过去（{via_txt}）")
    if bd > FLY_FAR_WALK and via != "炉石" and fly_budget_used(party) >= FLY_BUDGET_N \
            and not (via == "飞行" and _bag_stuck(party)):
        log_every(m.a, "p382_bank", 1800, f"[P382] 60 分钟内已飞 {fly_budget_used(party)} 次，银行 {b['name']} 在 {round(bd)} 码外，先不专程存仓")
        return False
    if bd > 300:
        # P17：银行不在附近时，长途存仓每 30 分钟最多一次（卖过东西仍满时才走这里）
        last = getattr(party, "_far_bank_t", 0)
        if time.time() - last < 1800:
            if time.time() - getattr(party, "_far_bank_log", 0) > 600:
                party._far_bank_log = time.time()
                log(m.a, f"银行 {b['name']} 在 {round(bd)} 码外，30 分钟内去过一次，先不存仓")
            return False
        party._far_bank_t = time.time()
        # P308：长途去银行前先看路线危险度（含 Duskwood 等高级怪 / 近期死亡点），太险就不去，2 小时内不再专程
        try:
            _lvl = min(x.level for x in party.members)
            # 炉石 / 飞过去时不按步行路线算危险度
            _bp, _bd_score, _bn = _danger0.safer_path(_lib._nav, m.map, tuple(m.pos[:3]),
                                                      (b["x"], b["y"], b["z"]), _lvl) if not via else (None, 0, "")
            if _bp and _bd_score >= 10:
                party._far_bank_t = time.time() + 5400      # 到 now+5400-1800 秒后才再看，约 2 小时
                log(m.a, f"[P308] 去银行 {b['name']} 的路线危险度 {round(_bd_score)}（{_bn or '经过高级怪 / 死亡点'}），"
                         f"不专程去，2 小时内不再提")
                return False
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "bankdanger", 600, f"[P308] 银行路线危险度检查出错：{repr(ex)[:80]}")
    log(m.a, f"背包卖完仍然快满，全队去银行 {b['name']} 存仓（{round(_math.dist((b['x'], b['y']), here[:2]))} 码）")

    def deposit(mem, ent):
        items = _bank_surplus(mem) or _bankable(mem)     # 先存用不到的材料，没有才存其他可存的
        if not items:
            return 0
        _binfo = mem.a.call("bank", target=ent["id"])
        try:                                   # 2026-11-26：法师只走过这条（全队专程存仓）路，从没买过银行背包栏
            _bank_maint(mem, ent, _binfo)
        except Exception as ex:   # noqa: BLE001
            log_every(mem.a, "bankslot_err", 1800, f"[银行] 背包栏出错：{repr(ex)[:100]}")
        items = _p620_carried(mem, items)       # P620：_bank_maint 已存走的不再存
        n = 0
        _p667_nr = 0
        _p667_bad = set()
        for iid in items:
            if iid in _p667_bad:
                continue                        # P667：同一物品失败过不重试
            r = mem.a.call("deposit", target=ent["id"], item=str(iid))   # schema wants a string
            if isinstance(r, dict) and r.get("error"):
                _err = str(r["error"])          # P223：a1 的 error 是 dict，原来 r["error"][:80] 抛 KeyError(slice)，整个存仓动作被吞
                log(mem.a, "存仓失败:", _err[:80])
                if "no room" in _err.lower():
                    _p667_nr += 1
                    _p667_bad.add(iid)
                    # P667：一件 no room 不代表后面的都放不下（能叠进已有堆 / 别的物品占格不同），最多连试 3 件再停；
                    # 只有一件都没存进去才记「银行满」冷却，否则会误把还有空位的银行冷却 60 分钟
                    log_every(mem.a, "p667_nr", 300, f"[P667] 存仓 no room（物品 {iid}），已存 {n} 件，第 {_p667_nr} 次失败")
                    if _p667_nr >= 3:
                        if n == 0:
                            _bank_full_mark(party)    # P384/P708：银行满了，冷却内不再专程去存（落盘）
                        break
                    continue
                if _err.startswith("blocked") or "aren't carrying" in _err.lower():
                    _p667_bad.add(iid)
                    continue                    # P223：被规则拦下的物品（剥皮刀 / 矿锄）跳过；P667：已不在背包的也跳过，不影响后面的材料
                break
            n += 1
        if n == 0 and _p667_nr and _p667_nr < 3:
            _bank_full_mark(party)              # P667：一共没几件待存，全 no room 也记银行满
        log(mem.a, f"存入银行 {n} 组")
        try:
            import crafting as _cr
            _cr.remember_bank(mem, mem.a.call("bank", target=ent["id"]))   # 记下仓库内容，做东西时用
        except Exception:   # noqa: BLE001
            pass
        return n
    party.at_npc(b["name"], (b["x"], b["y"], b["z"]), deposit)
    # P707：这位职员刚被记成走不到（P618 上不去），同层还有另一位就立刻换一位再去一次，不等 30 分钟的长途存仓限制
    try:
        if party.__dict__.get("_npc_skip", {}).get(b["name"], 0) > time.time() and not getattr(party, "_p707_retry", False):
            _alt = [x for x in bs if x["name"] != b["name"] and party.__dict__.get("_npc_skip", {}).get(x["name"], 0) <= time.time()
                    and x["map"] == b["map"] and _math.dist((x["x"], x["y"]), (b["x"], b["y"])) <= 30]
            if _alt:
                _a2 = min(_alt, key=lambda x: _math.dist((x["x"], x["y"]), here[:2]))
                log(m.a, f"[P707] {b['name']} 走不到，立刻换 {_a2['name']} 存仓")
                party._p707_retry = True
                try:
                    party.at_npc(_a2["name"], (_a2["x"], _a2["y"], _a2["z"]), deposit)
                finally:
                    party._p707_retry = False
    except Exception as ex707:   # noqa: BLE001
        log_every(m.a, "p707_err2", 600, f"[P707] 换银行职员出错：{repr(ex707)[:80]}")
    return True


# ---------------- rest: cook first, eat real food only (hot-patched) ----------------
def _rest(self, hp_th=55, mana_th=35):
    hp = self.st.get("hp_pct", 100)
    pw = self.st.get("power", {})
    low_mana = pw.get("type") == "mana" and pw.get("pct", 100) < mana_th
    if hp >= hp_th and not low_mana:
        return False
    if hp < hp_th and self.cls in C.HEALS and pw.get("pct", 0) > 30:
        for h in C.HEALS[self.cls][1:]:
            if self.cast(h):
                time.sleep(3)
                break
    if hp < hp_th and not self.st.get("combat") and not self.st.get("swimming") and MAT.use_bandage(self):
        self.status()                               # 绷带先回血，省食物
        hp = self.st.get("hp_pct", 100)
    try:
        P.cook_all(self)                            # 烹饪材料先做成食物
    except Exception as ex:   # noqa: BLE001
        log(self.a, "cook error:", repr(ex)[:80])
    items = self.bag_items().get("items", [])
    edible = [i for i in items if P.is_food(i)]
    used = False
    # 2026-11-20：灵魂医者复活后 self.st 还是旧的，战斗中吃 Food 被 AFFECTING_COMBAT 拒 4 次。
    # 吃喝前重新读一次状态，服务器认为在战斗中就不吃（吃了也会失败）
    if self.status().get("combat"):
        return False
    if hp < hp_th:
        food = [i for i in edible if not any(w in i["name"] for w in C.DRINK_WORDS)]
        if food:
            self.a.call("use_item", item=food[0]["id"])
            used = True
    if low_mana:
        drink = [i for i in edible if any(w in i["name"] for w in C.DRINK_WORDS)]
        if drink:
            self.a.call("use_item", item=drink[0]["id"])
            used = True
    for _ in range(12 if used else 6):
        if self.yield_now:
            return True
        time.sleep(2.5)
        st = self.status()
        if st.get("combat"):
            return True
        pw = st.get("power", {})
        if st.get("hp_pct", 100) > 90 and (pw.get("type") != "mana" or pw.get("pct", 100) > 85):
            break
    return True


_M.rest = _rest


def group_materials(m, party):
    """布/矿/草药/皮/附魔材料：同队直接交易，跨队在邮箱寄出；然后各自用学会的配方制作。"""
    from actions import trade
    got = party.grab_followers()
    try:
        MAT.hand_over(m, party, trade)
        MAT.mail_out(m, party)
        MAT.bandage_upkeep(m, party, trade)      # 每人一组绷带，没布的由队友赠送
        ts = [threading.Thread(target=MAT.craft_all, args=(x,), daemon=True) for x in party.members]
        [t.start() for t in ts]
        [t.join(75) for t in ts]
        MAT.share_products(m, party, trade)       # 成品分给队友
        share_bags(m, party, trade)               # 多余的背包给有空栏位的队友
        mail_bags(m, party)                       # 还有多余的包：寄给另一队有空栏位的人
        S.distribute_gear(m, party)               # 做出来的装备/武器按"谁穿上能提升"分配
    except Exception as ex:   # noqa: BLE001
        log(m.a, "materials error:", repr(ex)[:120])
    finally:
        party.release(got)


# ---------------- loot → equip upgrades immediately (hot-patched) ----------------
def _loot_nearby(self, radius=30, ents=None):
    """Loot every corpse around (any killer); equip anything better right away."""
    import items as I
    got_gear = False
    # P83（2026-11-20）：cmangos 的怪重生后沿用同一个 GUID，原来按 GUID 永久记进 looted_ids，
    # 同一刷新点第二只起的尸体全被跳过（Rusty Harvest Golem 18:00 后 29 杀 0 拾取，Okra 全天 0）。
    # 改为：以服务器给的 looted / can 标记为准，GUID 只做 90 秒短冷却（防同一具尸体反复跑过去）。
    now = time.time()
    tried = getattr(self, "_loot_tried", None)
    if tried is None:
        tried = self._loot_tried = {}
    for k in [k for k, t in tried.items() if now - t > 90]:
        tried.pop(k, None)
    # 用户 2026-11-21「进战延迟非常高」：16:26 潜行者、法师在队长开打后先跑去拾取尸体（loot 后才「协助」），
    # 晚进战 10–16 秒。50 码内有队友正在被怪打时先不拾取，打完再拾
    try:
        _pp = getattr(self, "_party", None)
        if _pp is not None:
            for _x in _pp.members:
                if _x is self or not _x.st.get("combat"):
                    continue
                _xp = _x.st.get("pos")
                if _xp and dist(self.pos, (_xp["x"], _xp["y"])) <= 50 and any(
                        (a.get("distance") or 99) <= 40 and not T.is_bad(a.get("id")) for a in _x.st.get("attacker_details") or []):
                    log_every(self.a, "loot_wait", 30, f"[拾取] {_x.name} 正在战斗，先协助，打完再拾取")
                    return
    except Exception:   # noqa: BLE001
        pass
    for e in (ents if ents is not None else self.look(limit=60)):
        if self.yield_now:
            break
        # P196 重开：>20 码的尸体不入队（分头开怪 / 赶路走远的尸体，goto 必被打断后「放弃本次」，
        # 日志按每具新尸体各记一次，冷却挡不住）。走近到 20 码内后下一轮自然会拾
        if e.get("kind") == "creature" and not e.get("alive", True) and e["distance"] <= min(radius, 20) \
                and not e.get("looted") and e["id"] not in tried \
                and ("can" not in e or "loot" in (e.get("can") or [])):
            tried[e["id"]] = now
            self.looted_ids.add(e["id"])
            _d0 = e.get("distance") or 0           # P196 B：开始时离尸体的距离
            _g1 = goto(self.a, *e["pos"], tol=3)
            _g2 = _g3 = None
            try:
                # P301 重开：self.pos 读的是缓存的 self.st（goto 走的是 lib.pos 另取 status，不会更新它），
                # 所以 goto 返回 True、人已走到位，这里仍按旧位置判「>10 码」而放弃（02:00 日志：goto=True/True/True、
                # 离尸体距离 = 开始时距离）。每次判距离前改用实时位置 _lib.pos(self.a)
                if dist(_lib.pos(self.a), e["pos"]) > 10:
                    # P196 C：第一次 goto 没走到位时，先用 tol=2/timeout=15/max_legs=2 走近一次再判距离
                    if not self.yield_now:
                        _g2 = goto(self.a, *e["pos"], tol=2, timeout=15, max_legs=2)
                if dist(_lib.pos(self.a), e["pos"]) > 10 and not self.yield_now and not self.st.get("combat") \
                        and dist(_lib.pos(self.a), e["pos"]) <= 20:
                    # P301：战斗结束后 10-20 码的尸体，用 tol=5 再走一次（15 条放弃里 7 条战斗=False）
                    _g3 = goto(self.a, *e["pos"], tol=5, timeout=10, max_legs=2)
                _dnow = dist(_lib.pos(self.a), e["pos"])
                if _dnow > 10:
                    # P193 B：goto 被打断/没走到位，离尸体仍 >10 码就不发 loot（必报 too far）
                    log_every(self.a, f"lootfar:{e['id']}", 60, f"拾取 {e.get('name')}：离尸体 {round(_dnow)} 码，放弃本次"
                              f"（开始时 {round(_d0)} 码，yield_now={self.yield_now}，战斗={bool(self.st.get('combat'))}，goto={_g1}/{_g2}/{_g3}）")
                    # P196 A：同一具尸体连续 2 次放弃后 5 分钟内不再排队（原来每 30 秒重排一次 goto，打断赶路）
                    _gc = getattr(self, "_loot_giveup", None)
                    if _gc is None:
                        _gc = self._loot_giveup = {}
                    for _k in [k for k, v in _gc.items() if now - v[1] > 600]:
                        _gc.pop(_k, None)
                    _n = _gc.get(e["id"], (0, now))[0] + 1
                    _gc[e["id"]] = (_n, now)
                    if _n >= 2 or _d0 > 20:     # P196 B：开始就在 20 码外（分头开怪 / 赶路走远）的尸体，第一次放弃就 5 分钟内不再排队
                        tried[e["id"]] = now + 210  # 清理阈值 90 秒 → 约 300 秒后才可重排
                    else:
                        tried[e["id"]] = now - 60   # 30 秒后可重排队
                    self.looted_ids.discard(e["id"])
                    continue
            except Exception:   # noqa: BLE001
                pass
            r = self.a.call("loot", target=e["id"])
            if isinstance(r, dict) and "too far to loot" in str(r.get("error") or ""):
                # P193：goto 没走到位（超时/被打断）就直接拾取会报 too far（16–28 码）。重新取尸体坐标走近再试一次
                try:
                    _e2 = next((x for x in self.look(limit=60) if x.get("id") == e["id"]), None)
                    _p2 = (_e2 or e).get("pos") or e["pos"]
                    goto(self.a, *_p2, tol=2, timeout=15, max_legs=2)
                    r = self.a.call("loot", target=e["id"])
                except Exception:   # noqa: BLE001
                    pass
            if isinstance(r, dict) and r.get("error"):
                log_every(self.a, f"lootfail:{e.get('name')}", 120, f"拾取 {e.get('name')} 失败：{str(r['error'])[:80]}")
            if isinstance(r, dict) and (r.get("items") or r.get("gold")):
                log(self.a, "loot:", [i.get("name") for i in r.get("items", [])], r.get("gold", ""))
                for it in r.get("items", []):
                    iid = it.get("id")
                    if iid in OPENABLE:
                        self._pending_open = True
                    if iid and I.is_equipment(I.info(self.a, iid)):
                        got_gear = True
    if getattr(self, "_pending_open", False) and not self.st.get("combat") and not self.yield_now:
        try:
            open_containers(self)            # 战斗中拾取到的，等脱战后下次拾取时再开
            self._pending_open = False
        except Exception as ex:   # noqa: BLE001
            log(self.a, f"[背包] 打开物品出错：{repr(ex)[:80]}")
    if got_gear and (self.st.get("combat") or self.status().get("combat")):
        self._pending_equip = True             # can't change gear in combat — do it right after
        got_gear = False
    if got_gear or (getattr(self, "_pending_equip", False) and not self.st.get("combat")):
        self._pending_equip = False
        eq = self.a.call("equipment")
        for it in self.bag_items().get("items", []):
            inf = I.info(self.a, it["id"])
            if (self.name, it["id"]) in _M._cant_wear:
                cw = True                            # known: can't wear (proficiency / 2H conflict)
            else:
                cw = False
            if not cw and I.is_equipment(inf) and I.upgrade_value(self.a, self.cls, self.level, eq, inf) > 0 \
                    and not _better_for_mate(self, inf):
                _es = I.equip_slot(self.a, self.cls, eq, inf)   # api 001925：盗贼单手武器可指定放副手
                r = self.a.call("equip", item=it["id"], slot=_es) if _es else self.a.call("equip", item=it["id"])
                err = str(r.get("error")) if isinstance(r, dict) and r.get("error") else ""
                if err:
                    _M._cant_wear[(self.name, it["id"])] = "缺少熟练度" if "proficiency" in err else err[:40]
                    self._share_gear = True           # maybe a teammate can use it
                else:
                    log(self.a, f"拾取到更好的装备，立即装备 {it['name']}")
                    if inf.get("bind") == "on_equip":
                        I.mark_bound(self.name, it["id"])
                eq = self.a.call("equipment")
            elif I.is_equipment(inf) and inf.get("bind") != "on_pickup" and not inf.get("stackable"):
                # 用户 2026-11-20「这群人在等啥」：原来捡到任何一件自己不穿的装备（连白色的 Cadet Belt）都叫队长
                # 马上分配，整队停下来做一遍 group_cleanup（换装、分配、算垃圾、分材料），今天 A 触发 63 次、
                # 每次中位数 98 秒才再开怪。现在白装只有队友真能穿（fit / soon）才叫分配，其余等清包时再说
                if (inf.get("quality_id") or 1) >= 2 or _mate_can_use(self, inf):
                    self._share_gear = True      # not for me → leader hands it to a teammate who can use it


def _mate_can_use(self, inf):
    """队友里有人能穿 / 快能穿这件（pick_recipient 选的人不是自己、原因不是背包空间）。"""
    import items as I
    party = getattr(self, "_party", None)
    if not party or len(party.members) < 2:
        return False
    try:
        snap = [{"m": x, "agent": x.a, "cls": x.cls, "level": x.level, "equipment": x.a.call("equipment"), "free": 0}
                for x in party.members]
        rec, why = I.pick_recipient(snap, inf)
        return why in ("fit", "soon") and rec["m"] is not self
    except Exception:   # noqa: BLE001
        return False


_M.loot_nearby = _loot_nearby


def _better_for_mate(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._better_for_mate(*a, **k)


# ---------------- warrior / paladin: keep a 1-hand + shield set (hot-patched) ----------------
SET_CLASSES = {"warrior", "paladin"}


def tank_set(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.tank_set(*a, **k)


_prev_junk = _M.junk_ids


def _junk_ids_keep_set(self, keep_ids=()):
    keep = {it["id"] for it in tank_set(self).values()} if self.cls in SET_CLASSES else set()
    return [i for i in _junk_ids(self, keep_ids) if i not in keep]


_M.junk_ids = _junk_ids_keep_set
_prev_bankable = _bankable


def _bankable(mem):  # noqa: F811 — redefine to keep the tank set in the bags
    keep = {it["id"] for it in tank_set(mem).values()} if mem.cls in SET_CLASSES else set()
    return [i for i in _prev_bankable(mem) if i not in keep]


def wear_tank_set(m, on):
    """on=True: one-hand + shield; on=False: back to the best two-hander."""
    import items as I
    if m.cls not in SET_CLASSES or getattr(m, "_set_on", False) == on:
        return
    if on:
        if (m.st or {}).get("swimming"):      # P809：水里不换武器（14:43:38 Linyeshtwo 水中被打时还在换单手 + 盾），上岸后再换
            return
        ts = tank_set(m)
        if "shield" not in ts:
            return
        for k in ("onehand", "shield"):
            if k in ts:
                m.a.call("equip", item=ts[k]["id"])
        m._set_on = True
        log(m.a, "换上单手武器 + 盾牌（多怪 / 精英）")
    else:
        eq = m.a.call("equipment")
        twoh = [it for it in m.bag_items().get("items", [])
                if (I.info(m.a, it["id"]) or {}).get("slot") == "two_hand"
                and I.can_use(m.cls, m.level, I.info(m.a, it["id"]))]
        if twoh:
            best = max(twoh, key=lambda it: I.score(m.cls, I.info(m.a, it["id"])))
            m.a.call("equip", item=best["id"])
            log(m.a, f"战斗结束，换回双手武器 {best['name']}")
        m._set_on = False


# ---------------- talents: follow the guide's build (guide/data/talents.json) ----------------
_TALENTS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "..", "guide", "data", "talents.json")))


def learn_talents(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.learn_talents(*a, **k)


# ---------------- bags: equip right away, swap for bigger, share spares (hot-patched) ----------------
_BAGS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "bag_sizes.json")))


def _bag_size(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bag_size(*a, **k)


def equip_bags(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.equip_bags(*a, **k)


def _can_swap_small_bag(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._can_swap_small_bag(*a, **k)


def _empty_bag(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._empty_bag(*a, **k)


CONTROL = _os.path.join(_os.path.dirname(__file__), "control.json")


STASH_TO = "Linainverse"   # 用户 2026-11-25「法师还可以把材料寄给 Linainverse 暂存，以清理物品栏」
STASH_BOX_R = 400          # 背包满了、这么近内有邮箱，就全队去邮箱把能存银行的材料寄给 STASH_TO
STASH_MAX = 8              # 一次最多寄这么多封（一封一组，每封 MAT.POSTAGE 铜）
STASH_EVERY = 1200         # 两次暂存寄出之间至少隔这么久


def _stash_n(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._stash_n(*a, **k)


def _at_mailbox(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._at_mailbox(*a, **k)


STASH_SOLO_R = 120         # 满包的人自己离邮箱这么近：不用全队集合，他自己走过去寄
STASH_FREE = 1             # 空格 ≤ 这么多就算满（只剩 1 格时交任务拿奖励也放不下）
STASH_CHECK = 60           # 每这么多秒最多检查一次


def mail_stash(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.mail_stash(*a, **k)


def group_mail(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.group_mail(*a, **k)


def read_control(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.read_control(*a, **k)


REPAIR_WALK = 80        # 在城镇 NPC 旁时，这么远内有修理商就顺手去修


def town_repair(m, walk=REPAIR_WALK, gap=300):
    """经过城镇（任何 NPC 互动之后）：装备耐久没满（cur < max，哪怕 99%）或死过还没修，
    且 REPAIR_WALK 码内有修理商，就走过去修满。每人最多 5 分钟检查一次。
    P578：野外路过也调用（walk=60, gap=60）。"""
    if time.time() - getattr(m, "_town_rep_t", 0) < gap or m.st.get("combat"):
        return False
    # 16:35:40 法师在飞铁炉堡途中经过 Frast Dokner 上空，look 看到修理商，飞行中走不过去，修理报 too far
    if m.st.get("flying") or (m.status() or {}).get("flying"):
        return False
    m._town_rep_t = time.time()
    if not (getattr(m, "_needs_repair", False) or getattr(m, "_repair_now", False) or durability_low(m, 1.0)):
        return False
    reps = [e for e in m.look(limit=60) if "repair" in (e.get("roles") or []) and e.get("distance", 99) <= walk]
    if not reps:
        return False
    ent = min(reps, key=lambda e: e["distance"])
    if ent["distance"] > 4:
        goto(m.a, *ent["pos"], tol=3.5, timeout=45)
        ent = next((e for e in m.look(limit=60) if e.get("id") == ent["id"]), ent)
        if ent.get("distance", 0) > 6:
            m._town_rep_t = time.time() - 240        # 没走到：1 分钟后再试，不发注定 too far 的修理
            log(m.a, f"经过城镇顺手修理：没走到 {ent['name']}（还差 {round(ent.get('distance', 0))} 码），稍后再试")
            return False
    r = m.a.call("repair", target=ent["id"])
    ok = not (isinstance(r, dict) and r.get("error"))
    if ok:
        m._needs_repair = False
        m._repair_now = False
    log(m.a, f"经过城镇顺手修理 @ {ent['name']}:", str(r)[:80])
    return ok


P355_NEAR = 400         # P355：队长离 NPC 这么近时，有人要修理就无视「走不到」黑名单
REPAIR_FIRST_R = 300    # P109：装备快坏的人离修理商这么近时，先自己去修，不等全队汇合


def self_repair_first(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.self_repair_first(*a, **k)


def repair_first(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.repair_first(*a, **k)


STRAGGLER_CHOKES = [(-5046, -837),   # P109 第 3 条：已知卡点（铁炉堡门外陡坡）
                    (-5059, -1319),  # P113：铁炉堡里（14:35 战士、15:01 起法师都在这里走不动）
                    (-5367, -2238)]  # P113：Loch Modan 北面陡坡（15:01:47 法师改用服务器寻路的地方）
STRAGGLER_HEARTH_D = 1000            # 没治疗的队员离队长超过这么远、又卡在卡点，自己炉石回据点
STRAGGLER_STILL_S = 300              # P113：掉队的人原地（15 码内）超过 5 分钟没动，也按卡住处理
STRAGGLER_RETRY_S = 120              # P113：炉石没成功（没到炉石点）2 分钟后重试，不按 1 小时冷却算
STRAGGLER_FP_R = 80                  # P116：掉队的人离自己开过的飞行点这么近，直接飞
STRAGGLER_FP_WALK = 600              # P116：炉石冷却中，这么近内有自己开过的飞行点就先走过去
STRAGGLER_FLY_RETRY = 600            # P116：飞失败后 10 分钟再试


CHASE_FLY_D = 1500           # P280：离队长超过这么远，追队先坐已开的飞行点
LAG_WAIT_MAX = 300           # P530：队长长途出发前等同一个落后 >400 码的人最多这么久
FAR_NOWAIT_R = 100           # g40：掉队的人都在这么近内，队长不原地等
P530_CHASE_S = 300           # P530：追队这么久距离没缩短 100 码，就改炉石 / 飞行


def _p530_unstick(m, party, lp, d):
    """P530：追队走不动时，自己读炉石（炉石点比现在离队长近 ≥500 码），否则再试一次追队飞行。每 5 分钟最多试一次。"""
    if time.time() - getattr(m, "_p530_try_t", 0) < P530_CHASE_S:
        return False
    m._p530_try_t = time.time()
    try:
        home = getattr(party, "home", None)
        lpp = (lp["x"], lp["y"])
        if home and dist(home, lpp) < d - 500 and not (getattr(m, "st", {}) or {}).get("combat"):
            if time.time() - getattr(m, "_p530_hearth_t", 0) > 1800:
                m._p530_hearth_t = time.time()
                if getattr(m, "_following", False):
                    m.a.call("stop_follow")
                    m._following = False
                r = m.a.call("use_item", item="Hearthstone")
                ok = not (isinstance(r, dict) and r.get("error"))
                log(m.a, f"[P530] 追了 5 分钟还离队长 {round(d)} 码，读炉石回 {party.home_name}"
                         f"（离队长 {round(dist(home, lpp))} 码）：{'读条中' if ok else str(r)[:80]}")
                if ok:
                    time.sleep(13)
                    m.status()
                    return True
        m._chase_fly_at = 0
        if chase_fly(m, party, lp, d):
            log(m.a, f"[P530] 追了 5 分钟还离队长 {round(d)} 码，改追队飞行")
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p530err", 300, f"[P530] 脱困出错：{repr(ex)[:80]}")
    return False
CHASE_FLY_RETRY = 600        # P280：飞不成功 10 分钟后再试
CHASE_WALK_MAX = 1000        # P468：离队长超过这么远、近期死过的人不单人步行追
CHASE_WALK_WAIT_S = 420      # P468：原地等队长来接的上限
P789_STUCK_S = 600           # P789：被标记「同一卡点卡住」的队员，队长这么久内不为他等 / 补接
P679_SKIP_D = 600            # P782：队长 P679 对超过这么远的人不回头接（与 leader_tick 里的 600 一致）
P782_START_D = 1500          # P782：落单者追队飞行的起点上限（原 FP_NEAR_START=900）
P782_WAIT_S = 420            # P782：飞 / 炉石都不行、路线又危险时，原地等队长的上限


P936_WINDOW_S = 900      # P936：队友起飞后这么久内，没飞上的人照同一落地点自己飞
P936_START_MAX = 3000    # P936：这种情况下追队飞行的起点上限（平时 900 / 1500）
P936_MIN_D = 150         # P936：离队长这么近不另飞（at_npc 会把人带上）


def _p936_follow_flight(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p936_follow_flight(*a, **k)


def chase_fly(m, party, lp, d):
    """P280：追队的人自己坐飞行点（只动自己，不 grab 别人）。起点：自己开过的、离自己 ≤STRAGGLER_FP_WALK 码的最近飞行点；
    终点：自己开过的、离队长 ≤FP_NEAR_DEST 码且比现在近 ≥300 码的最近飞行点。返回 True 表示动过身（走过去 / 起飞）。"""
    now = time.time()
    if now - getattr(m, "_chase_fly_at", 0) < CHASE_FLY_RETRY or m.map != 0:
        return False
    if (m.st.get("life") or {}).get("state", "alive") != "alive":
        return False
    if _p545_hearth(m, party, lp, d):
        return True
    known = party.fp_known.get(m.name, set())
    return _chase_fly_rest(m, party, lp, d, known, now)


def _p654_fp_walk_risky(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p654_fp_walk_risky(*a, **k)


def _p686_xmap(a, b):
    """P686：a、b 任一在地铁地图 369 里且 map 不同时返回 True（两张图的坐标不能比距离）。"""
    return a.map != b.map and 369 in (a.map, b.map)


def _p545_hearth(m, party, lp, d, force=False):
    """P545：2026-11-26 12:03–12:29 盗贼离队长 2500–2900 码，追队飞行 / 潜行汇合都要穿 Duskwood 骷髅群和狼群，
    30 分钟死 6 次；每次复活 P530 的 5 分钟计时都重来，一直轮不到读炉石。30 分钟内自己 200 码内死过 ≥2 次、
    炉石点比现在离队长近 ≥500 码，就先读炉石（30 分钟最多一次）。返回 True 表示读了炉石。
    P654：另加条件——复活虚弱中、离队长 >1500 码、去最近飞行点的路线含高级刷新点（_p654_fp_walk_risky）。"""
    try:
        home = getattr(party, "home", None)
        lpp0 = (lp["x"], lp["y"])
        if home and dist(home, lpp0) < d - 500 and not m.st.get("combat") \
                and (m.st.get("life") or {}).get("state", "alive") == "alive" \
                and (force or len([x for x in getattr(m, "_death_spots", []) if time.time() - x[0] < 1800]) >= 2
                     or _p654_fp_walk_risky(m, party, d)) \
                and time.time() - getattr(m, "_p530_hearth_t", 0) > 1800:
            m._p530_hearth_t = time.time()
            if getattr(m, "_following", False):
                m.a.call("stop_follow")
                m._following = False
            r = m.a.call("use_item", item="Hearthstone")
            ok = not (isinstance(r, dict) and r.get("error"))
            # P686 c：日志按实际触发分支写（force 时原来也写「30 分钟内死过 2 次」，和真实原因不符）
            _why = "死亡次数" if len([x for x in getattr(m, "_death_spots", []) if time.time() - x[0] < 1800]) >= 2 \
                else ("force（离队长 >1500 码飞不成）" if force else "_p654_fp_walk_risky（虚弱期去飞行点路线危险）")
            log(m.a, f"[P545] 触发原因={_why}、离队长 {round(d)} 码，不走去飞行点，读炉石回 "
                     f"{getattr(party, 'home_name', '')}（离队长 {round(dist(home, lpp0))} 码）：{'读条中' if ok else str(r)[:80]}")
            if ok:
                time.sleep(13)
                m.status()
                return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p545err", 300, f"[P545] 读炉石出错：{repr(ex)[:80]}")
    return False


P734_FM_NEAR = 8      # P734：flight_map 要站到飞行管理员交互距离内（实测 42 码被拒、leader 先 goto 到点才成功）


def _p734_close_in(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p734_close_in(*a, **k)


def _chase_fly_rest(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._chase_fly_rest(*a, **k)


P767_RELAX_D = 3500     # P767：终点候选为 0 时，放宽取离队长最近已开点的上限距离
P762_FAR_D = 150        # P762：落地后离队长超过这个距离且路线下水才留在落地点
P762_HOLD_R = 40        # P762：留守半径
P762_HOLD_S = 300       # P762：最多等这么久（原则 2：等待要有上限），之后放行原追队逻辑


def _p762_hold_active(m):
    """P762：落地留守是否还有效（未超时）。返回 (落地点, 开始时间) 或 None；超时清掉。"""
    h = getattr(m, "_p762_hold", None)
    if not h:
        return None
    if time.time() - h[1] > P762_HOLD_S:
        m._p762_hold = None
        log_every(m.a, "p762end", 60, f"[P762] 在落地点等了 {P762_HOLD_S} 秒队长没来，放行原追队逻辑")
        return None
    return h


def straggler_fly(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.straggler_fly(*a, **k)


def straggler_hearth(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.straggler_hearth(*a, **k)


def durability_low(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.durability_low(*a, **k)


BAG_TRIP_MAX = 1500     # P29：最远去这么远的卖包商人
BAG_FLY_MAX = 3000      # 飞得到的话最远去这么远（西部荒野 → 暴风城 Alyssa Griffith）
_EXPLORE_PTS = None


def _area_level(map_id, p):
    """p 所在子区域的探索等级（最近的地图探索点，600 码内）；查不到返回 None。"""
    global _EXPLORE_PTS
    if _EXPLORE_PTS is None:
        try:
            _EXPLORE_PTS = [(z["map"], q["x"], q["y"], q["level"]) for z in _json.load(
                open(_os.path.join(_os.path.dirname(__file__), "explore_points.json"))).values() for q in z["points"]]
        except (OSError, ValueError):
            _EXPLORE_PTS = []
    near = [(dist(p, (x, y)), lv) for mp, x, y, lv in _EXPLORE_PTS if mp == map_id]
    d, lv = min(near, default=(None, None))
    return lv if d is not None and d < 600 else None


def _fly_reach(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._fly_reach(*a, **k)
BAG_TRIP_CD = 3600
BAG_TRIP_MONEY = 10000  # 可用钱（扣掉学职业技能的钱）至少 1 金才专程去买包
BAG_TRIP_FREE = 8       # 第 28 轮：有人背包只剩这么多格以内才专程去买包
BAG_ROADSIDE = 300      # 商人在这么近内算顺路，不看剩余格数
_BAG_VENDORS = {}


def bag_vendors(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.bag_vendors(*a, **k)


def _empty_bag_slots(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._empty_bag_slots(*a, **k)


def _small_bag(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._small_bag(*a, **k)


_VENDOR_BAGMAX = {}


def vendor_bag_max(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.vendor_bag_max(*a, **k)


RECIPE_EVERY = 120      # 每 2 分钟检查一次背包里的配方（用户 2026-11-21：空闲时主动学掉）


def _knows_recipe(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._knows_recipe(*a, **k)


def recipe_learnable_now(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.recipe_learnable_now(*a, **k)


def recipes_to_bank(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.recipes_to_bank(*a, **k)


def recipe_useless(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.recipe_useless(*a, **k)


def _recipe_all_learned(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._recipe_all_learned(*a, **k)


def _crafting(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._crafting(*a, **k)


def recipes_from_bank(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.recipes_from_bank(*a, **k)


MAIL_OUT = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "mail_out.json")


def _mail_out_load(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._mail_out_load(*a, **k)


def _mail_out_save(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._mail_out_save(*a, **k)


def mail_out_ids(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.mail_out_ids(*a, **k)


def mail_out_withdrawn(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.mail_out_withdrawn(*a, **k)


FOOD_KEEP = 2        # 每人留几组吃的（不算法师造的）
DRINK_KEEP = 1       # 每人留几组喝的（不算法师造的；法师给全队造水）
_FOOD_INFO = {}


def _food_info(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._food_info(*a, **k)


def food_surplus(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.food_surplus(*a, **k)


_MAIL_EMPTY_UNTIL = {}   # P792：iid → 这之前不再寄（寄出空信）


def mail_out(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.mail_out(*a, **k)


def group_recipes(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.group_recipes(*a, **k)


def recipes_in_town(x, party):
    """At a town NPC (at_npc): learn a recipe that just arrived by mail, and mail out the ones only the
    other party can use while a mailbox is right here. Never a special trip to a mailbox."""
    try:
        return _recipe_member(x, party, mail_r=60)
    except Exception as ex:   # noqa: BLE001
        log_every(x.a, "p465", 600, f"[P465] {x.name} 的配方检查出错，跳过：{repr(ex)[:80]}")
        return False


def _recipe_member(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._recipe_member(*a, **k)


def group_bag_trip(m, party):
    """P29：有人背包槽空着、而且可用钱 ≥1 金，就全队专程去最近的卖包商人把空槽装满（每小时最多一次）。
    原来 buy_bag 只在恰好路过的商人处看货，新手区路过的商人都不卖包，所以从来没买过。"""
    if time.time() - getattr(party, "_bag_trip_t", 0) < BAG_TRIP_CD or party.cleanup:
        return False
    if any(x.st.get("combat") for x in party.members):
        return False
    # P383 第二部分：四个包一样大（如 4×10）且全满时，原条件既没空槽也没有「更小的包」，永远不买。
    # 商人（300 码内，顺路）卖的包比身上最小的包大时，也算要换包（只换一个，不专程）。
    try:
        _best = max((vendor_bag_max(v[0]) for v in bag_vendors(m.map) if dist(m.pos, v[1]) <= BAG_ROADSIDE), default=0)
    except Exception:   # noqa: BLE001
        _best = 0

    def _upg(x):
        if not _best or _empty_bag_slots(x) > 0:
            return False
        eq = x.a.call("equipment")
        sz = [_bag_size(b.get("id")) for b in ((eq.get("bags") or []) if isinstance(eq, dict) else [])
              if not b.get("empty") and b.get("id")]
        sz = [s for s in sz if s]
        _r = bool(sz) and min(sz) < _best
        log_every(x.a, "p383_upg", 900, f"[P383] 换包判断：商人最大包 {_best} 格，身上包 {sz}，结论 {'换' if _r else '不换'}")
        return _r
    need = [x for x in party.members
            if x.bag_items().get("money", 0) - class_reserve(x) >= BAG_TRIP_MONEY
            and (_empty_bag_slots(x) > 0 or _small_bag(x) or _upg(x))]
    # 用户 2026-11-25「买包回头跑」：11:54 / 12:10 / 12:24 / 14:16 四次为 Linyeshfour 专程去 Alyssa Griffith，到了都因
    # P423「其它包的空位装不下最小包里的东西」不买。没有空槽、要换包的人，出发前就先确认换得下，换不下不算
    _nos = []
    for x in list(need):
        if _empty_bag_slots(x) > 0:
            continue
        try:
            eq = x.a.call("equipment")
            worn = [b for b in ((eq.get("bags") or []) if isinstance(eq, dict) else []) if not b.get("empty") and b.get("id")]
            small = min(worn, key=lambda b: _bag_size(b["id"]) or 99) if worn else None
            if small and (time.time() < getattr(x, "_bag_swap_block", 0) or not _can_swap_small_bag(x, small["id"])):
                need.remove(x)
                _nos.append(x.name)
        except Exception:   # noqa: BLE001
            pass
    if _nos:
        log_every(m.a, "bagtrip_noswap", 1800, f"{'/'.join(_nos)} 要换小包，但其它包的空位装不下小包里的东西（P423），不专程去买包")
    party._bag_trip_t = time.time()
    party.save()
    if not need:
        return False
    upg = {x.name for x in need if not _empty_bag_slots(x) and not _small_bag(x) and _upg(x)}
    # 要换小包的人：只去卖得到「和自己最大的包一样大」背包的商人
    want = max(((_small_bag(x) or (0, 0))[1] for x in need if not _empty_bag_slots(x) and x.name not in upg), default=0)
    if upg:
        want = max(want, _best)

    def reach(v):
        # 1500 码内走过去；更远的只去能飞到的（出发点和商人附近都有全队开过的飞行点），不步行穿过高等级区域
        return dist(m.pos, v[1]) <= BAG_TRIP_MAX or (dist(m.pos, v[1]) <= BAG_FLY_MAX and _fly_reach(m, party, v[1]))

    def safe(v):
        # 商人所在子区域的探索等级不高于队伍等级 + 3（Corporal Bluth 在荆棘谷叛军营地，30 级区域，不去）
        lv = _area_level(m.map, v[1])
        return lv is None or lv <= min(x.level for x in party.members) + 3
    vs = [v for v in bag_vendors(m.map) if vendor_bag_max(v[0]) >= want and reach(v) and safe(v)]
    if not vs:
        log_every(m.a, "bagtrip", 3600, f"{'/'.join(x.name for x in need)} 有空背包槽或小包要换，但 "
                  f"{BAG_TRIP_MAX} 码内（或飞得到的地方）没有卖 {want or '合适'} 格背包的商人")
        return False
    name, pos = min(vs, key=lambda v: dist(m.pos, v[1]))
    tight = min(x.bag_items().get("slots_free", 16) for x in need)
    if dist(m.pos, pos) > BAG_ROADSIDE and tight > BAG_TRIP_FREE:
        # 第 28 轮小问题：11:14 背包还剩 18 格就全队专程进暴风城（1070 码）买一个包，往返约 15 分钟
        log_every(m.a, "bagtrip_free", 3600, f"{'/'.join(x.name for x in need)} 有空背包槽，但背包还剩 ≥{tight} 格、"
                  f"{name} 在 {round(dist(m.pos, pos))} 码外，不专程去，等剩 ≤{BAG_TRIP_FREE} 格或顺路再买")
        return False
    log(m.a, f"{'/'.join(x.name for x in need)} 背包槽空着或有小包、钱够：全队去 {name} 买包"
             f"（{round(dist(m.pos, pos))} 码，{eta_txt(dist(m.pos, pos))}）")
    names = {x.name for x in need}
    goal = {x.name: (_small_bag(x) or (0, 0))[1] for x in need}     # 换小包只换到和自己最大的包一样大

    def fn(mem, ent):
        if mem.name not in names:
            return None
        n = 0
        if mem.name in upg and mem.bag_items().get("slots_free", 1) < 1:
            # 第 190 轮 P383：背包 0 格时买不了包（买来的包要先进背包）。先丢垃圾 / 最小的一堆消耗品腾 1 格，再买
            try:
                _got = field_drop_junk(mem, want=1, why="换包前腾 1 格") or _make_room_for_reward(mem, 1)
                log(mem.a, f"[P383] 换包前背包 0 格，腾出 {_got} 格")
            except Exception as ex:   # noqa: BLE001
                log(mem.a, f"[P383] 换包前腾格出错：{repr(ex)[:80]}")
        for _ in range(1 if mem.name in upg else 4):          # P383：升级换包每人只买一个
            if not _empty_bag_slots(mem) and goal.get(mem.name) and \
                    min(_bag_size(b.get("id")) for b in (mem.a.call("equipment").get("bags") or [])
                        if b.get("id")) >= goal[mem.name]:
                break                              # 小包已经换掉，不为多两格把其余的包也换了
            if not buy_bag(mem, ent):
                break
            n += 1
        return n
    party.at_npc(name, pos, fn)
    # P36：还有人没买到（空槽还在 / 小包还没换）就不算完成，10 分钟后再来一趟
    if any(_empty_bag_slots(x) > 0 or _small_bag(x) for x in need) and getattr(party, "_bag_retry", 0) < 2:
        party._bag_retry = getattr(party, "_bag_retry", 0) + 1
        party._bag_trip_t = time.time() - BAG_TRIP_CD + 600
        party.save()
    else:
        party._bag_retry = 0
    return True


QITEM_TRIP_MAX = 2500     # 最远去这么远的商人买任务物品
QITEM_TRIP_CD = 1800      # 同一物品 30 分钟最多专程一趟
QITEM_TRIP_LAST = 6000    # 只差这一个商人物品就完成的任务：同一张地图这么远内的商人也去（会先飞 / 读炉石）
_QITEM_VENDORS = {}


def quest_item_vendors(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.quest_item_vendors(*a, **k)


def group_buy_quest_items(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.group_buy_quest_items(*a, **k)


def quest_ender_pos(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.quest_ender_pos(*a, **k)


# ---------------- 低性价比花钱先问用户（用户 2026-11-25「这种低性价比的操作，以后要先询问我」）----------------
# bot/approvals.json：{"pending": {key: {...}}, "approved": [key, ...], "denied": [key, ...]}。
# 要花钱又超过性价比线的操作不自动做，写进 pending（同一件事只写一次）并记 [待批准] 日志；用户把 key 挪进 approved 就照做，
# 挪进 denied 就不再问。现在接入的：买背包（每格单价 > ASK_SLOT_COPPER 或单价 > ASK_PRICE）。
APPROVALS = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "approvals.json")
ASK_SLOT_COPPER = 3000   # 背包每格超过 30 银算贵（Heavy Brown Bag 10 格 2 金 = 20 银 / 格；Huge Brown Sack 12 格 10 金 = 83 银 / 格）
ASK_PRICE = 50000        # 单件超过 5 金也先问


def _approvals():
    try:
        d = _json.load(open(APPROVALS, encoding="utf-8")) or {}
    except (OSError, ValueError):
        d = {}
    d.setdefault("pending", {})
    d.setdefault("approved", [])
    d.setdefault("denied", [])
    return d


def approved(mem, key, what, copper, why):
    """key 用户批准过返回 True；否则（第一次见）写进 approvals.json 的 pending、记 [待批准] 日志，返回 False。"""
    d = _approvals()
    if key in d["approved"]:
        return True
    if key in d["denied"]:
        return False
    if key not in d["pending"]:
        d["pending"][key] = {"who": mem.name, "what": what, "copper": copper, "why": why,
                             "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        try:
            tmp = APPROVALS + ".tmp"
            _json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            _os.replace(tmp, APPROVALS)
        except OSError:
            pass
    log_every(mem.a, f"approve:{key}", 1800,
              f"[待批准] {what}，要 {copper // 10000} 金 {copper // 100 % 100} 银：{why}。先不做，等用户在 bot/approvals.json 批准")
    return False


def buy_bag(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.buy_bag(*a, **k)


BAG_RECIPES = {"Linen Bag": ("Bolt of Linen Cloth", "Linen Cloth"), "Woolen Bag": ("Bolt of Woolen Cloth", "Wool Cloth")}
THREAD = "Coarse Thread"


def buy_thread(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.buy_thread(*a, **k)


def mail_bags(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.mail_bags(*a, **k)


def share_bags(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.share_bags(*a, **k)


# ---------------- keep the game party leader = our leader (hot-patched) ----------------
def ensure_leader(m, party):
    """The API has no 'promote': if the game's leader isn't ours, everyone leaves and we re-invite."""
    if time.time() - getattr(party, "_lead_check", 0) < 20:
        return False
    party._lead_check = time.time()
    if any(x.st.get("combat") for x in party.members):
        return False
    info = m.a.call("party")
    if not isinstance(info, dict):
        return False
    names = {x.get("name") for x in info.get("members") or []}
    want = {x.name for x in party.members}
    if info.get("in_party") and info.get("leader") == m.name and want <= names:
        want_m = loot_method_for(party)
        if info.get("loot_method") != want_m:
            m.a.call("set_loot_method", method=want_m)
            log(m.a, f"拾取方式 {info.get('loot_method')} → {want_m}"
                     f"（{'当前任务要收集怪物掉落，暂时自由拾取' if want_m == 'free_for_all' else '轮流拾取，均衡分配'}）")
        return False
    log(m.a, f"游戏队长是 {info.get('leader')}，重新组队让 {m.name} 当队长")
    got = party.grab_followers()
    try:
        for x in party.members:
            x.a.call("leave_party")
        time.sleep(2)
        for x in party.followers:
            m.a.call("invite", name=x.name)
        time.sleep(2)
        for x in party.followers:
            x.a.call("accept_invite")
        time.sleep(2)
        m.a.call("set_loot_method", method=loot_method_for(party))
        info = m.a.call("party")
        log(m.a, f"重新组队完成：队长 {info.get('leader') if isinstance(info, dict) else '?'}")
        party._regroup_n = getattr(party, "_regroup_n", 0) + 1   # → roles & plan are recomputed
    finally:
        party.release(got)
    return True


# ---------------- API call counters (hot-patched, for tuning) ----------------
import collections as _col
import mcp as _mcp
if not hasattr(_mcp.Agent, "_raw_call"):
    _mcp.Agent._raw_call = _mcp.Agent.call
_RATE = {"t0": time.time(), "calls": _col.defaultdict(_col.Counter), "lat": _col.defaultdict(float)}


# ---- per-character money ledger (bot/ledger.jsonl): every money change, with its likely cause ----
# No extra API calls: whenever an 'inventory' result shows a different amount of money, the
# difference is booked to the last money-relevant action this character did since the previous read.
MONEY_CAT = {"sell": "卖物品", "batch_sell": "卖物品", "buy": "购买", "buyback": "购买", "train": "学技能",
             "repair": "修理", "send_mail": "邮费/寄钱", "take_mail": "收邮件", "loot": "拾取",
             "complete_quest": "任务奖励", "trade_accept": "交易", "trade_offer_gold": "交易",
             "auction_sell": "拍卖", "auction_bid": "拍卖", "bank": "银行", "set_home": "旅店", "fly": "飞行"}
_MONEY = {}            # agent n → last seen money
_MONEY_CTX = {}        # agent n → [(category, detail)] since last read
_NAMES = {1: "Linyeshone", 2: "Linyeshtwo", 3: "Linyeshthree", 4: "Linyeshfour", 5: "Linyeshfive"}
_LEDGER = _os.path.join(_os.path.dirname(__file__), "ledger.jsonl")


def _seed_money_from_ledger():
    """第 63 轮：热更新会把 _MONEY 清空，之后第一次「学技能 / 修理」返回只带 money_after 时 prev 为 None，
    差额被记成 0 而整笔漏账（07:26 牧师学 4 个技能约 4319 铜，kpi spend_copper 为 0）。
    加载时从 ledger.jsonl 末尾读回每个角色最后一次余额当作 prev。"""
    inv = {v: k for k, v in _NAMES.items()}
    try:
        with open(_LEDGER, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 60000))
            lines = f.read().decode("utf-8", "ignore").splitlines()[1:]
        for ln in lines:
            try:
                r = _json.loads(ln)
            except ValueError:
                continue
            n = inv.get(r.get("name"))
            if n is not None and isinstance(r.get("money"), int):
                _MONEY[n] = r["money"]
    except OSError:
        pass


_seed_money_from_ledger()


def _ledger_write(n, d, cur, cat, det, actions):
    rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "name": _NAMES.get(n, str(n)), "delta": d,
           "money": cur, "cat": cat, "detail": det, "actions": actions[-6:]}
    try:
        with open(_LEDGER, "a") as f:
            f.write(_json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


_LAST_ACT = {}       # P779：agent n → (最近一次非只读工具名, 时间戳)，未归类的钱变动用它写 detail


def _ledger_note(n, tool, args, res):
    cat = MONEY_CAT.get(tool)
    if tool not in _P311_READ_ONLY:   # P779：记下最近一次动作，flush 时找不到类别可以附上
        _LAST_ACT[n] = (tool, time.time())
    if cat:
        det = args.get("item") or args.get("spells") or args.get("quest") or args.get("to") or ""
        if isinstance(res, dict) and isinstance(res.get("money_after"), int):
            # 第 20 轮小问题：repair 返回 {'spent': 418, 'money_after': ...}，原先和同次的卖物品攒到下一次
            # inventory 才按净额记成一条「卖物品」，kpi 的修理支出显示 0。返回里带余额的：先按操作前余额
            # 结算之前攒的变动（卖物品等），再把这次单独记一条
            cur = res["money_after"]
            spent = res.get("spent") if isinstance(res.get("spent"), int) else None
            before = cur + spent if spent is not None else None
            if before is not None:
                _ledger_flush(n, before)
            prev = _MONEY.get(n)
            d = -spent if spent is not None else (cur - prev if prev is not None else 0)
            _MONEY[n] = cur
            if d:
                _ledger_write(n, d, cur, cat, str(det)[:60], [cat])
            return
        _MONEY_CTX.setdefault(n, []).append((cat, str(det)[:60]))
    if tool == "inventory" and isinstance(res, dict) and isinstance(res.get("money"), int):
        _ledger_flush(n, res["money"])


def _ledger_flush(n, cur):
    prev = _MONEY.get(n)
    _MONEY[n] = cur
    ctx = _MONEY_CTX.pop(n, [])
    if prev is None or cur == prev:
        return
    d = cur - prev
    # spending → the last spend-type action; income → the last income-type action
    spend = ("购买", "学技能", "修理", "邮费/寄钱", "拍卖", "交易", "旅店", "银行", "凑钱给队友", "飞行")
    income = ("卖物品", "拾取", "任务奖励", "收邮件", "交易", "拍卖", "队友凑钱")
    pick = [c for c in ctx if c[0] in (spend if d < 0 else income)]
    cat, det = (pick[-1] if pick else (ctx[-1] if ctx else ("其他", "")))
    if cat == "其他" and not det:
        # P779：未归类且没有明细时，附上最近一次动作名和距今秒数，kpi 才能追查来源
        try:
            _la = _LAST_ACT.get(n)
            det = f"最近动作:{_la[0]}({int(time.time() - _la[1])}s前)" if _la else "无动作记录"
            log_every(type("A", (), {"name": _NAMES.get(n, str(n)), "n": n})(), "p779_ledger", 60,
                      f"[P779] 未归类账目 {d} 铜，detail={det}")
        except Exception:   # noqa: BLE001
            det = det or "无动作记录"
    _ledger_write(n, d, cur, cat, det, [c[0] for c in ctx])


def _hearth_blocked(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._hearth_blocked(*a, **k)


def _hearth_in_flight(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._hearth_in_flight(*a, **k)


# P311：look 每人每分钟 77–90 次（五人合计 ~1050 次/分钟 api，busy_s 32）。同参数的 look 在 1.2 秒内复用上次结果，
# 命中时不发请求、不计入 api 速率；任何不在 _P311_READ_ONLY 里的调用（move/cast/interact 等动作）都清掉缓存，
# 动作之后的 look 一定是新的。返回深拷贝，调用方改返回值不会污染缓存。
_P311_READ_ONLY = {"look", "status", "party", "inventory", "spellbook", "events", "path_plan", "item_info",
                   "quest_log", "skills", "reputation", "who"}
_P311_TTL = 1.2


# P328：12:40 三个角色 236-239 次/分（look 89-103、status 52-60、inventory 36-59、party 38），Linyeshfour busy 95 秒/60 秒。
# 在 P311 基础上把复用扩到 status/party/inventory，look 放宽到 2 秒。动作类调用仍然清掉整个缓存。
_P328_TTL = {"look": 2.0, "status": 1.5, "party": 2.0, "inventory": 5.0}


def _counted_call(self, tool, **args):
    _ttl = _P328_TTL.get(tool)
    _ck = None
    if _ttl:
        try:
            _cache = getattr(self, "_p328_cache", None)
            _ck = _json.dumps(args, sort_keys=True, default=str)
            # P328 重开：原来按工具名只留 1 条，参数（limit/radius）不同的 look 互相覆盖永不命中；改按 (工具, 参数) 分键
            _hit = _cache.get((tool, _ck)) if _cache else None
            if _hit and time.time() - _hit[1] < _ttl:
                return _json.loads(_hit[2])
        except Exception:   # noqa: BLE001
            pass
    elif tool not in _P311_READ_ONLY and tool not in ("follow", "stop_follow"):
        self._p328_cache = None
    res = _counted_call_inner(self, tool, **args)
    if _ttl and _ck is not None and isinstance(res, dict) and not res.get("error"):
        try:
            if getattr(self, "_p328_cache", None) is None:
                self._p328_cache = {}
            if len(self._p328_cache) > 24:
                self._p328_cache.clear()
            self._p328_cache[(tool, _ck)] = (_ck, time.time(), _json.dumps(res))
        except Exception:   # noqa: BLE001
            pass
    return res


def _counted_call_inner(self, tool, **args):
    t = time.time()
    res = None
    if tool == "use_item" and str(args.get("item")) in ("Hearthstone", "6948"):
        why = _hearth_blocked(self)
        if why:
            # 用户 2026-11-20：炉石绑的地方和 A 队不一样时（B 转场中还绑在 Thelsamar）一律不读炉石。
            # 在接口这一层拦：掉队炉石、困住自救炉石、全队炉石各条路径都走这里
            return {"error": f"blocked: {why}"}
        if _hearth_in_flight(self):
            return {"error": "blocked: 飞行中不读炉石（P277）"}
    try:
        res = _mcp.Agent._raw_call(self, tool, **args)
        return res
    finally:
        try:
            _ledger_note(self.n, tool, args, res)
            if tool == "status":
                _hist_add(self.n, res)
            elif tool == "cast" and args.get("spell") in KB_SELF:
                _KB_CAST[self.n] = time.time()
        except Exception:   # noqa: BLE001
            pass
        try:
            import decisions as _DECa
            if hasattr(_DECa, "act"):
                _DECa.act(self.n, tool, args, res)     # Decider D4–D6：战斗中的施法/走位/换目标
        except Exception:   # noqa: BLE001
            pass
        try:
            import livelog as _LIVE
            _LIVE.note(self.n, tool, args, res)      # 看板「实时动作」：每个角色最近 10 个动作
        except Exception:   # noqa: BLE001
            pass
        _RATE["calls"][self.n][tool] += 1
        _RATE["lat"][self.n] += time.time() - t
        if time.time() - _RATE["t0"] >= 60:
            out = {str(n): {"per_min": sum(c.values()), "busy_s": round(_RATE["lat"][n], 1),
                            "top": c.most_common(6)} for n, c in _RATE["calls"].items()}
            _json.dump({"window_s": round(time.time() - _RATE["t0"]), "agents": out},
                       open(_os.path.join(_os.path.dirname(__file__), "rates.json"), "w"), ensure_ascii=False)
            _RATE["t0"] = time.time()
            _RATE["calls"].clear()
            _RATE["lat"].clear()


_mcp.Agent.call = _counted_call


def _has_doable_quest(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._has_doable_quest(*a, **k)


def _quest_too_far_abs(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_too_far_abs(*a, **k)


def _p551_lag_skip(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p551_lag_skip(*a, **k)


def _quest_near_dist(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_near_dist(*a, **k)


LOCAL_R = 1000           # 用户 2026-11-23：这么近有目标的任务算「本区还能做」
LOCAL_MIN = 2            # 本区还能做的任务至少这么多，就不为单个任务 / 交任务 / 学专业跨区
LOCAL_TRIP = 1500        # 比这远的行程算跨区


def local_work(m, party):
    """本区还能做的任务数（未完成、没放弃、不太难、目标 LOCAL_R 码内），60 秒缓存。"""
    c = party.__dict__.get("_local_c")
    if c and time.time() - c[0] < 60:
        return c[1]
    giveup = set(Q.SKIP_QUESTS) | set(getattr(RC.book(party), "SKIP_QUESTS", ()) or ())
    seen, n = set(), 0
    for mem in party.members:
        for q in Q.quest_log(mem):
            qid = q.get("id")
            if qid in seen or qid in giveup or q.get("status") != "incomplete":
                continue
            seen.add(qid)
            if party.skip_focus.get(qid, 0) > time.time() or quest_too_hard(party, qid):
                continue
            d = _quest_near_dist(m, qid)
            if d is not None and d <= LOCAL_R:
                n += 1
    party._local_c = (time.time(), n)
    party._local_busy = n >= LOCAL_MIN
    return n


def far_trip_blocked(m, party, dest, what):
    """跨区行程（> LOCAL_TRIP 码）且本区还有 ≥LOCAL_MIN 个任务能做：不去，攒着等本区做完。返回是否拦下。"""
    if not dest or dist(m.pos, dest) <= LOCAL_TRIP:
        return False
    n = local_work(m, party)
    if n < LOCAL_MIN:
        return False
    log_every(m.a, f"localfirst:{what}", 900, f"[本区优先] {what} 在 {round(dist(m.pos, dest))} 码外，本区还有 {n} 个任务能做，"
              f"先做完再一起去")
    return True


def lagging_quests(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.lagging_quests(*a, **k)


# ---------------- equip upgrades, remembering why an item can't be worn (hot-patched) ----------------
if not hasattr(_M, "_cant_wear"):
    # 热更新时留在类上；进程重启时从 cant_wear.json 读回（P26：每次重启都重试装备一遍）
    _M._cant_wear = {}
    try:
        for _k, _v in _json.load(open(_os.path.join(_os.path.dirname(__file__), "cant_wear.json"))).items():
            _n, _i = _k.rsplit("|", 1)
            _M._cant_wear[(_n, int(_i))] = _v
    except (OSError, ValueError):
        pass
_CANT_WEAR = _M._cant_wear          # (member name, item id) → reason


def _save_cant_wear():
    try:
        _json.dump({f"{k[0]}|{k[1]}": v for k, v in _CANT_WEAR.items()},
                   open(_os.path.join(_os.path.dirname(__file__), "cant_wear.json"), "w"), ensure_ascii=False)
    except Exception:   # noqa: BLE001
        pass


def _equip_upgrades(self):
    import items as I
    eq = self.a.call("equipment")
    for it in self.bag_items().get("items", []):
        key = (self.name, it["id"])
        if key in _CANT_WEAR:
            continue
        inf = I.info(self.a, it["id"])
        if not I.is_equipment(inf) or I.upgrade_value(self.a, self.cls, self.level, eq, inf) <= 0:
            continue
        if _better_for_mate(self, inf):
            continue                                   # 更适合队友：别穿上绑定了，交给队长分配
        r = self.a.call("equip", item=it["id"])
        err = str(r.get("error")) if isinstance(r, dict) and r.get("error") else ""
        if "proficiency" in err:
            _CANT_WEAR[key] = "缺少熟练度"
            _save_cant_wear()
            log(self.a, f"{it['name']} 缺少武器熟练度，以后不再尝试装备")
        elif "conflicts" in err:
            _CANT_WEAR[key] = "与双手武器冲突"          # shields: handled by the 1H+shield set swap
        elif err:
            _CANT_WEAR[key] = err[:40]
        else:
            log(self.a, "equip", it["name"], str(r)[:60])
            if inf.get("bind") == "on_equip":
                I.mark_bound(self.name, it["id"])
            eq = self.a.call("equipment")


_M.equip_upgrades = _equip_upgrades


_MOB_LV = _json.load(open(_os.path.join(_os.path.dirname(__file__), "mob_levels.json")))


def hop_toward(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.hop_toward(*a, **k)


def _seg_dist(p, a, b):
    """点 p 到线段 a-b 的平面距离。"""
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
    return _math.dist((p[0], p[1]), (ax + t * dx, ay + t * dy))


LAKE_SURFACE_Z = 57.0   # Lake Everstill 水面高度（P397：Glinting Mud 在 z≈42，水面 z≈57）


def _wsurf(map_id, pt, default=None):
    """用户 2026-12-02：点所在湖框的水面高度（T.WET_Z 按框登记，Wetlands 水塘 z≈6.8）；没有 / 出错用 default 或 LAKE_SURFACE_Z。"""
    try:
        return T.wet_surface_z(map_id, pt)
    except Exception:   # noqa: BLE001
        return LAKE_SURFACE_Z if default is None else default
_SW_CACHE = {}


def _server_wet(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._server_wet(*a, **k)


def _route_through_wet(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._route_through_wet(*a, **k)


P713_MAX_DIST = 2500      # P713：终点比这远不算本地路线（find_path 持全局锁，远距离 / 不可达可算几分钟）
P713_TIMEOUT = 20         # P713：单次 find_path 最多等这么多秒，超时当没有路线
_p713_busy = [False]      # P713：上一次超时的原生调用还在跑（仍占着 navigate 的锁）时，新的直接返回 None


def _p713_find_path(m, src, dest):
    """P713：交任务路线检查用的 find_path 包装。①终点 >P713_MAX_DIST 码直接返回 None（走调用方「没有路线」分支）；
    ②放到后台线程里最多等 P713_TIMEOUT 秒，超时返回 None 并写 [P713] 日志（原生调用无法中断，线程自己跑完；
    它还占着锁时 _p713_busy 为真，后续调用直接返回 None，避免队长线程再被锁住）。"""
    try:
        if not _lib._nav:
            return None
        d = _math.dist(tuple(src[:2]), tuple(dest[:2]))
        if d > P713_MAX_DIST:
            log_every(m.a, "p713far", 300, f"[P713] 终点 {round(d)} 码 > {P713_MAX_DIST}，不算本地路线 "
                                           f"({round(dest[0])},{round(dest[1])})")
            return None
        if _p713_busy[0]:
            log_every(m.a, "p713busy", 60, "[P713] 上一次 find_path 还没返回，本次跳过本地路线")
            return None
        box = []
        _p713_busy[0] = True

        def _run():
            try:
                box.append(_lib._nav.find_path(m.map, tuple(src[:3]), tuple(dest[:3])))
            except Exception:   # noqa: BLE001
                box.append(None)
            finally:
                _p713_busy[0] = False
        t = threading.Thread(target=_run, daemon=True, name="p713-find-path")
        t.start()
        t.join(P713_TIMEOUT)
        if t.is_alive():
            log_every(m.a, "p713to", 60, f"[P713] find_path 超时 {P713_TIMEOUT}s 起点 ({round(src[0])},{round(src[1])}) "
                                         f"终点 ({round(dest[0])},{round(dest[1])})，按没有本地路线处理")
            return None
        return box[0] if box else None
    except Exception as ex:   # noqa: BLE001
        _p713_busy[0] = False
        log_every(getattr(m, "a", None), "p713err", 300, f"[P713] find_path 包装出错：{repr(ex)[:80]}")
        return None


def _route_hazard(m, dest, skip_r=60, ignore_camps=False):
    """P466 / P467：从当前位置到 dest 的路线（本地网格；没有就取直线）穿过 Lake Everstill 框（WET_NOGO）或营地危险区
    （CAMP_ZONES 外扩 30 码）时返回原因，否则 None。起点已在某个营地圈内时，不算这个圈（让人能走出来）。"""
    try:
        if m.map != 0:
            return None
        src = tuple(m.pos[:3])
        pts = None
        try:
            if _lib._nav:
                pts = _p713_find_path(m, src, tuple(dest[:3]))   # P713：远距离 / 超时不再卡队长线程
        except Exception:   # noqa: BLE001
            pts = None
        _wet_known = None
        if not pts:
            _wet_known = _server_wet(m, dest, skip_r)      # 本地网格不可用：按服务器路线判断湖框，不按直线
        else:
            # 本地网格有路线：路线点带高度，只有落在湖框里、又低于水面 1 码以上（潜到水里）才算穿湖。
            # 湖畔镇整个在湖框里，原来按平面位置判断，从镇上出发的每条路都「穿湖」（2026-11-25 西部荒野交任务一直被拦）
            _wet_known = any(T.in_wet_nogo(m.map, p_) and len(p_) > 2 and (p_[2] or 99) < _wsurf(m.map, p_) - 1
                             and _math.dist(p_[:2], src[:2]) >= skip_r and _math.dist(p_[:2], dest[:2]) >= skip_r
                             for p_ in pts)
        if not pts:
            n = 40
            pts = [(src[0] + (dest[0] - src[0]) * i / n, src[1] + (dest[1] - src[1]) * i / n, 0) for i in range(n + 1)]
        dense = []
        for a, b in zip(pts, pts[1:]):
            seg = max(1, int(_math.dist(a[:2], b[:2]) // 15))
            dense += [(a[0] + (b[0] - a[0]) * k / seg, a[1] + (b[1] - a[1]) * k / seg) for k in range(seg)]
        dense.append(tuple(pts[-1][:2]))
        own = {i for i, (c, r) in enumerate(CAMP_ZONES) if dist(src, c) <= r + 30}
        if _wet_known:
            return "路线穿过 Redridge 湖框（WET_NOGO），会溺水"
        for q in dense:
            far_src = _math.dist(q, src[:2]) >= skip_r
            if _wet_known is None and far_src and _math.dist(q, dest[:2]) >= skip_r and T.in_wet_nogo(m.map, q):
                return "路线穿过 Redridge 湖框（WET_NOGO），会溺水"
            if far_src and not ignore_camps:          # 用户 2026-11-24「让指令交任务不受避让圈限制」：指令交任务只看湖框
                for i, (c, r) in enumerate(CAMP_ZONES):
                    if i not in own and c not in CAMP_ROUTE_OK and dist(q, c) <= r + 30:
                        return f"路线穿过营地危险区 {[round(c[0]), round(c[1])]}（半径 {r}）怪营"
                # P780：冻结圈 / 动态圈（freeze_zones.json、DYN_CAMP_ZONES）原来只有选点读，赶路 / 办事路线照穿；
                # 起点已在圈内的那个圈不算（让人能走出来）。ignore_camps 的指令交任务同样放行
                for c, r in _p649_zones():
                    if dist(src, c) > r + 30 and dist(q, c) <= r + 30:
                        log_every(m.a, "p780rh", 120, f"[P780] 路线穿过冻结圈 {[round(c[0]), round(c[1])]}（半径 {r}），拦下")
                        return f"路线穿过冻结圈 {[round(c[0]), round(c[1])]}（半径 {r}）"
    except Exception:   # noqa: BLE001
        return None
    return None


def _p540_dry_pts(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p540_dry_pts(*a, **k)


def _explore_dry_ok(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._explore_dry_ok(*a, **k)


def _explore_dry_fallback(m):
    """P387：6 次选点有 ≥3 次落水：不去探索，走回最近记下的旱地点（breath_guard 记的 _last_dry），本轮结束。"""
    d = getattr(m, "_last_dry", None)
    if not d or dist(d, m.pos) < 15:
        return False
    log(m.a, f"[P387] 附近探索点多半在水里，走回旱地 ({round(d[0])},{round(d[1])}) 不探索")
    goto(m.a, d[0], d[1], d[2], tol=8, timeout=60)
    return True


def _through_stuck(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._through_stuck(*a, **k)


P790_NEAR_SRC = 150       # P790：卡点离出发点这么近（码）不算「路上有卡点」
_P790_SEEN = globals().get("_P790_SEEN") or set()


STUCK_AREA_N = 2        # P61 第 2 条：同一卡点（30 码内）10 分钟内卡这么多次，整片停 30 分钟（P95：3 → 2）
STUCK_AREA_PARK = 1800


def _stuck_escape(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._stuck_escape(*a, **k)
LEAVE_CAPITAL_MAX = 3000
_RARE = globals().get("_RARE")


def _rare_mob(name):
    """第 17 轮小问题：B 19:47 去刷 Timber（Rank 4 稀有，3 个刷新点，重生 4 小时）、19:49 去刷 Shorty（1 个刷新点，900 秒）。
    稀有/精英（Rank≠0），或全库刷新点 ≤3 个且最短重生 ≥900 秒的怪，不当刷怪目标。"""
    global _RARE
    if _RARE is None:
        import sqlite3
        s = set()
        try:
            db = sqlite3.connect(_os.path.join(_os.path.dirname(__file__), "..", "data", "classic.db"))
            for n, rk, cnt, rs in db.execute(
                    "select t.Name, min(t.Rank), count(c.guid), min(c.spawntimesecsmin) from creature_template t "
                    "left join creature c on c.id = t.Entry group by t.Name"):
                if (rk or 0) != 0 or (cnt <= 3 and (rs or 0) >= 900):
                    s.add(n)
            db.close()
        except Exception:   # noqa: BLE001
            pass
        _RARE = s
    try:                                       # 打副本时副本里的精英是正常目标（bot/dungeon.py），不当高级/稀有怪
        if _dungeon_mod().in_dungeon(name):
            return False
    except Exception:   # noqa: BLE001
        pass
    return name in _RARE


def _dungeon_mod(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._dungeon_mod(*a, **k)


def _escort_mod(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._escort_mod(*a, **k)


STRONG_GAP = 5     # P121：比队伍最低等级高这么多级（或稀有/精英）的怪，不帮打、不绕路清、看见就绕开
STRONG_FLEE_GAP = 8  # P190：被比队伍最低等级高这么多级（或稀有/精英）的怪打时，立刻全队脱战，不换目标拉仇恨、不停下硬打


TRAVEL_FLEE_GAP = 5  # P258：长途赶路时（没准备、治疗者可能在远处）遇到比队伍最低高这么多级的怪就撤，不停下硬打


def _flee_mob(party, e, gap=None):
    """P190：e（attacker_details / look 实体）是打不过的高级怪：等级 ≥ 队伍最低 +STRONG_FLEE_GAP，或稀有/精英。"""
    if not e:
        return False
    name = e.get("name") or ""
    lv = e.get("level") or (_mob_min(name) if name else 0) or 0
    mn = _min_lvl(party)
    # 主会话 2026-11-26 23:06：同 _strong_mob，比队伍低 ELITE_WEAK_GAP 级以上的普通精英（Defias Henchman 15 级）不触发全队撤
    if name and lv and mn and lv <= mn - ELITE_WEAK_GAP and name in _elite_only():
        if _p845_elite_danger(party, e):      # P845：这里没有 ents，只按等级接近判（簇判断在 _strong_mob / _p722_weak）
            return True
        return False
    if name and _rare_mob(name):
        return True
    return bool(lv and mn and lv >= mn + (STRONG_FLEE_GAP if gap is None else gap))


P942_SIEGE_N = 5         # P942：全队合计围攻（按怪 id 去重）≥ 这么多只就全队撤，不等高级 / 稀有怪出现
P942_GRAY_TEAM_MAX = 3   # P942：P515 灰名 / P722 低级怪「原地打」只在全队合计攻击者 ≤ 这么多只时成立


def _p942_team_siege(party):
    """P942：全队（活着的人）40 码内攻击者按怪 id 去重的合计数，及触发全队撤的原因。
    返回 (合计只数, 原因或 None, 一只攻击者的位置)。原因：合计 ≥P942_SIEGE_N / ≥2 人各被 ≥3 只打 / 已有人倒地且合计 ≥4。
    只是触发条件，不封印任何行为；出错返回 (0, None, None)。"""
    try:
        ids, per, pos = set(), [], None
        for x in party.members:
            if not _alive(x):
                continue
            mine = {a.get("id") for a in (x.st.get("attacker_details") or [])
                    if (a.get("distance") or 99) <= 40 and a.get("id") and not T.is_bad(a.get("id"))}
            for a in (x.st.get("attacker_details") or []):
                if a.get("id") in mine and pos is None and a.get("pos"):
                    pos = a["pos"]
            ids |= mine
            per.append(len(mine))
        n = len(ids)
        down = any(not _alive(x) for x in party.members)
        why = None
        if n >= P942_SIEGE_N:
            why = f"全队合计被 {n} 只怪围攻"
        elif sum(1 for v in per if v >= 3) >= 2:
            why = f"≥2 人各被 ≥3 只怪打（合计 {n} 只）"
        elif down and n >= 4:
            why = f"已有队友倒地且仍有 {n} 只怪在打"
        return n, why, pos
    except Exception:   # noqa: BLE001
        return 0, None, None


# ---------------- P948：Moonbrook 营围攻就地收缩固守，撤退点要有路程上限和来路兜底 ----------------
# 范围：队伍最低 <CAMP_SAFE_LO(27) 级、自己在死亡矿井入口 P948_RING 码内；范围外一切照旧。
# 解除条件：队伍最低 ≥27 级 / 离开入口圈即不生效；固守最多 P948_HOLD_CAP_S 秒（到点放回原撤退逻辑）；
# 没有来路点又没有 ≤150 码的合格点时只固守（不是封印，不禁止任何行动）。
P948_ENT = (-11208.7, 1673.5)
P948_RING = 550          # 入口 400 码 + 外扩 150 码（验收框同口径）
P948_RUN_MAX = 150       # 撤退点路程上限
P948_RUN_K = 1.3         # 路程 ≤ 直线 ×1.3
P948_DZ = 25             # z 差上限
P948_TRAIL_AGE = (60, 180)   # 来路点：全队 60–180 秒前的位置
P948_TRAIL_LD = (40, 120)    # 来路点离队长 40–120 码
P948_TRAIL_MOB = 30          # 来路点离最近怪 >30 码
P948_STAY_R = 25         # 收缩：离坦克 25 码内
P948_HOLD_CAP_S = 300    # 固守最长这么久，到点放回原逻辑
P948_TRIGGER_N = 3       # 全队合计 / 自己被这么多只怪围就进入固守
P948_EXIT_MOBS = 10      # 45 码内同时这么多只怪才改撤
P948_EXIT_TANK_HP = 35
_P948_TR = globals().get("_P948_TR") or {}      # 名字 → [(时刻, x, y, z)]，跨热更新保留


def _p960_dash_ep(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p960_dash_ep(*a, **k)


P960_DASH_FAR = 1200    # 离入口超过这么远的人不参与冲（冲入口模式 120 秒到期即解除）
P960_TICK_S = 8        # P960 重开：_p960_dash_tick 每个 tick 最多走这么久（墙钟）
P960_ENTER_R = 55       # 离入口这么近就 enter_dungeon（dungeon.py 同口径）


def _p973_trail_pt(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p973_trail_pt(*a, **k)


def _p978_flee_no_trail(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p978_flee_no_trail(*a, **k)


def _p969_dash_bail(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p969_dash_bail(*a, **k)


def _p960_dash_tick(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p960_dash_tick(*a, **k)


def _p948_scope(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_scope(*a, **k)


P965_DASH_R = 250        # P965：离入口 ≤ 这么近，营内被围就冲入口（enter_dungeon 就是撤退）
P965_DASH_R_CONF = 350   # P965：confirmed 进本步骤时放宽到这个距离
P965_SHRINK_MAX = 150    # P965：收缩只往 ≤ 这么远、活着、同图的坦克靠拢
P965_HELP_BLOCK_S = 60   # P965：队长因撤退令 / 围攻怪 ≥4 暂不过去帮忙，每个队员最多拦这么久，到点放回原逻辑


def _p965_dash(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p965_dash(*a, **k)


def _p965_help_gate(m, party, f, ok, ents):
    """P965：队长「过去帮忙」读 P600 同一套闸。入口范围内（队伍最低 <27 级、队友离入口 ≤550 码）且：冲入口模式有效、
    或撤退令有效、或队友 40 码内敌对怪 ≥4 只、或队友所在营地圈 30 分钟已死人且 ≥2 只怪在打 → 返回原因（调用方不过去，让被围的人往队长退）。
    每个队员最多拦 P965_HELP_BLOCK_S 秒（期限），到点返回 None 放回原逻辑；出错返回 None。"""
    try:
        fp = f.st.get("pos")
        if not fp or m.map != 0 or _min_lvl(party) >= 27 or dist((fp["x"], fp["y"]), P948_ENT) > P948_RING:
            return None
        now = time.time()
        reason = None
        if _p960_dash_ep(party):
            reason = "冲入口模式有效，队长也往入口走"
        else:
            ret = getattr(m.a, "_no_attack_until", 0) > now
            try:
                import watch as _W965
                ret = ret or _W965.retreat_active(m)
            except Exception:   # noqa: BLE001
                pass
            q = (fp["x"], fp["y"])
            n = len([o for o in (ents or []) if T.hostile_alive(o) and o.get("pos") and dist((o["pos"][0], o["pos"][1]), q) <= 40])
            n = max(n, len(ok))
            if ret:
                reason = "撤退令有效"
            elif n >= 4:
                reason = f"{f.name} 40 码内怪 {n} 只"
            elif len(ok) >= 2 and _camp_hot(m.map, q) >= 1:
                reason = f"营地圈内 30 分钟已死人，{len(ok)} 只怪在打 {f.name}"
        t0d = party.__dict__.setdefault("_p965_help_t0", {})
        if not reason:
            t0d.pop(f.name, None)
            return None
        t0 = t0d.setdefault(f.name, now)
        if now - t0 > P965_HELP_BLOCK_S:
            return None
        return reason
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p965helperr", 300, f"[P965] 过去帮忙判断出错：{repr(ex)[:80]}")
        return None


def _p948_note_trail(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_note_trail(*a, **k)


def _p948_mob_pts(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_mob_pts(*a, **k)


def _p948_path_ok(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p948_path_ok(*a, **k)


def _p948_trail_pt(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_trail_pt(*a, **k)


def _p948_tank(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_tank(*a, **k)


def _p948_has_escape(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_has_escape(*a, **k)


def _p948_lethal(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_lethal(*a, **k)


def _p948_exit(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_exit(*a, **k)


def _p948_start_hold(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_start_hold(*a, **k)


def _p948_gate(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_gate(*a, **k)


def _p948_siege(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_siege(*a, **k)


P952_LVL_GAP = 2          # P952：攻击者等级 ≤ 队伍最低 +2 才算「不强于队伍」
P952_CAP_S = 120          # P952：同一人连续豁免 P508 全队撤最长这么久，到点放回原逻辑


def _p952_weak(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p952_weak(*a, **k)


def _strong_flee(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._strong_flee(*a, **k)


def _min_lvl(party):
    lv = [x.level for x in party.members if x.level] if party else []
    if not lv:
        return 0
    # P248：20:37:18 有成员 level 读成 1（复活/重连瞬间），mn=1 把 9 级 Riverpaw Runt 当成高级怪全队撤。
    # 队里最高等级 ≥10 时，<5 级的读数视为无效，忽略并限频打日志指出是谁。
    if max(lv) >= 10:
        bad = [x for x in party.members if x.level and x.level < 5]
        if bad:
            try:
                log_every(bad[0].a, "p248badlvl", 60,
                          f"[P248] 成员 {[(x.name, x.level) for x in bad]} 等级读数异常（队伍最高 {max(lv)} 级），忽略")
            except Exception:   # noqa: BLE001
                pass
            lv = [v for v in lv if v >= 5]
    return min(lv) if lv else 0


def _strong_mob(party, e, ents=None):
    """P121：16:51 A 在 Harvest Watcher 农场被 20 级稀有 Foe Reaper 4000 团灭（队伍最低 13 级），
    队长「过去帮忙」和牧师「协助」都去打它。等级 ≥ 最低等级 +STRONG_GAP，或稀有/精英，算打不过。
    e 可以是 look 的实体或 attacker_details（后者没有等级时按 id 去 ents 里找）。"""
    if not e:
        return False
    name = e.get("name") or ""
    lv = e.get("level")
    if not lv and ents:
        lv = next((x.get("level") for x in ents if x.get("id") == e.get("id")), None)
    mn = _min_lvl(party)
    # 主会话 2026-11-26 23:06：Moonbrook 的 Defias Henchman / Conjurer 是 15–16 级普通精英（Rank 1），队伍 20–22 级，
    # 原来一律当「高级/稀有」：P190 一被打就全队撤、P121 / P194 不协助，22:17–23:05 入口外死 10 人次。
    # 普通精英（不是稀有 Rank 2/4）比队伍最低等级低 ELITE_WEAK_GAP 级以上时不算打不过
    if name and lv and mn and lv <= mn - ELITE_WEAK_GAP and name in _elite_only():
        if _p845_elite_danger(party, e, ents):      # P845：精英簇 / 接近队伍等级的精英不算「低级小怪」
            log_every(_P845A, f"p845s:{name}", 120, f"[P845] {name}（{lv} 级精英，队伍最低 {mn}）60 码内有精英簇 / 等级接近，算打不过")
            return True
        return False
    if name and _rare_mob(name):
        return True
    return bool(lv and mn and lv >= mn + STRONG_GAP)


ELITE_WEAK_GAP = 3
_ELITE_ONLY = globals().get("_ELITE_ONLY")


def _elite_only():
    """classic.db 里只有 Rank 1（普通精英）、没有稀有 Rank 2/4 的怪名，且刷新点 >3 个（不是唯一稀有）。"""
    global _ELITE_ONLY
    if _ELITE_ONLY is None:
        s = set()
        try:
            import sqlite3
            db = sqlite3.connect(_os.path.join(_os.path.dirname(__file__), "..", "data", "classic.db"))
            for n, rmin, rmax, cnt in db.execute(
                    "select t.Name, min(t.Rank), max(t.Rank), count(c.guid) from creature_template t "
                    "left join creature c on c.id = t.Entry group by t.Name"):
                # P722：Rank 4（非精英稀有）怪名也算：18 级 Snarlflare 比队伍最低 21 级低 3 级，不该触发全队撤
                if rmin == rmax and rmin in (1, 4):
                    s.add(n)
            db.close()
        except Exception:   # noqa: BLE001
            pass
        _ELITE_ONLY = s
    return _ELITE_ONLY


P845_PACK_R = 60       # P845：精英簇半径
P845_NEAR_GAP = 4      # P845：单只精英等级 ≥ 队伍最低 -4 也算危险（19 级 Mo'grosh vs 22 级）
P845_FAR_GAP = 8       # P845：比队伍最低低 ≥8 级的精英不计入簇（Defias Henchman 之类）


class _P845A:      # P845：log_every / log 需要 a.n，无具体角色时用
    n = 0
    name = "p845"


def _p845_is_elite(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p845_is_elite(*a, **k)


def _p845_elite_danger(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p845_elite_danger(*a, **k)


STRONG_ALERT_S = 600        # P178：高级/稀有怪打人后这么久不分头打怪
STRONG_SPOT_S = 1800        # P178：这类怪出没位置当回避中心的时长
STRONG_SPOT_R = 150         # P178：刷怪选点离回避中心至少这么远
STRONG_SPOT_R2 = 200        # P330：撤退点离高级怪出没点至少这么远
RARE_SPAWN_R = 100          # P201：刷怪选点离高级稀有怪刷新点至少这么远
RARE_SPAWN_GAP = 4          # P201：稀有怪最高等级 ≥ 队伍最低等级 + 这么多才算危险
_RARE_SPAWNS = globals().get("_RARE_SPAWNS", {})   # map → [(x, y, maxlevel, name)]，启动时从 classic.db 生成


def _near_static_rare(mp, p, min_lvl):
    """P201：16:25:57「无任务，全队去刷 Riverpaw Mongrel」选点离 Sergeant Brashclaw（18 级稀有）刷新点只有 80 码，
    两人死。P178 只在稀有怪打人之后才记出没点。这里查 classic.db 里 Rank 2/4（稀有）刷新点：
    最高等级 ≥ min_lvl + RARE_SPAWN_GAP 且离 p ≤ RARE_SPAWN_R 码就返回 (名字, 距离)，否则 None。"""
    try:
        if mp not in _RARE_SPAWNS:
            import sqlite3
            db = sqlite3.connect(_os.path.join(_os.path.dirname(__file__), "..", "data", "classic.db"))
            _RARE_SPAWNS[mp] = [(r[0], r[1], r[2], r[3]) for r in db.execute(
                "select c.position_x, c.position_y, t.MaxLevel, t.Name from creature_template t "
                "join creature c on c.id = t.Entry where c.map = ? and t.Rank in (2, 4)", (mp,))]
            db.close()
        if isinstance(p, dict):
            p = (p["x"], p["y"])
        for x, y, lv, name in _RARE_SPAWNS[mp]:
            if (lv or 0) >= min_lvl + RARE_SPAWN_GAP:
                d = _math.dist((x, y), (p[0], p[1]))
                if d <= RARE_SPAWN_R:
                    return name, round(d)
    except Exception:   # noqa: BLE001
        return None
    return None


P602_R = 150                # P602：刷怪选点 150 码内高 5 级以上 / Rank>0 的刷新点数
P602_GAP = 5
_P602_SP = globals().get("_P602_SP", {})   # map → [(x, y, maxlevel, rank, name)]，从 classic.db 生成


def _p602_spawns(mp):
    if mp not in _P602_SP:
        import sqlite3
        db = sqlite3.connect(_os.path.join(_os.path.dirname(__file__), "..", "data", "classic.db"))
        _P602_SP[mp] = [tuple(r) for r in db.execute(
            "select c.position_x, c.position_y, t.MaxLevel, t.Rank, t.Name from creature c "
            "join creature_template t on c.id = t.Entry where c.map = ?", (mp,))]
        db.close()
    return _P602_SP[mp]


def _p602_hi(mp, p, min_lvl):
    """P602：p 的 P602_R 码内等级 ≥ min_lvl+P602_GAP 或 Rank>0 的刷新点数。"""
    return sum(1 for x, y, lv, rk, _n in _p602_spawns(mp)
               if ((lv or 0) >= min_lvl + P602_GAP or (rk or 0) > 0) and abs(x - p[0]) <= P602_R
               and abs(y - p[1]) <= P602_R and _math.dist((x, y), (p[0], p[1])) <= P602_R)


def _p602_pick(mp, name, p, min_lvl):
    """P602：world 记的 p 是该怪的簇质心。150 码内高级刷新点 <2 个就原样用；否则在 classic.db 里找这种怪
    150 码内 0 个高级刷新点的刷新点，取离 p 最近的一个及其 100 码内同类干净点的质心；一个都没有返回 None。"""
    try:
        if _p602_hi(mp, p, min_lvl) < 2:
            return p
        sp = [(x, y) for x, y, _lv, _rk, n in _p602_spawns(mp) if n == name]
        clean = [q for q in sp if _p602_hi(mp, q, min_lvl) == 0]
        if not clean:
            return None
        c0 = min(clean, key=lambda q: _math.dist(q, (p[0], p[1])))
        grp = [q for q in clean if _math.dist(q, c0) <= 100]
        cen = (sum(q[0] for q in grp) / len(grp), sum(q[1] for q in grp) / len(grp))
        out = cen if _p602_hi(mp, cen, min_lvl) == 0 else c0
        # 主会话 2026-11-27 09:56：原点 p 带 z 时补回 z（09:44 起 goto(*p) 报缺 z，队长 15 分钟不动）
        # P608：返回值统一成 (x, y, z)；原点没有 z 时补 0.0，调用点的 goto(m.a, *p) 不再缺参数
        return (out[0], out[1], p[2] if len(p) >= 3 else 0.0)
    except Exception:   # noqa: BLE001
        return p


def _note_strong_alert(party, mob_pos, name=""):
    """P178：记下「高级/稀有怪在打队员」：10 分钟内不分头打怪，出没位置 30 分钟内当回避中心（见 _avoid_death_trips）。
    mob_pos 可以是 (x,y,z) 或 {'x','y'}。"""
    if party is None:
        return
    now = time.time()
    party._strong_alert_until = now + STRONG_ALERT_S
    try:
        if isinstance(mob_pos, dict):
            mob_pos = (mob_pos["x"], mob_pos["y"], mob_pos.get("z", 0))
        if mob_pos:
            spots = [s for s in party.__dict__.setdefault("_strong_spots", []) if s[1] > now]
            if not any(dist(s[0], mob_pos) < 30 for s in spots):
                spots.append(((mob_pos[0], mob_pos[1], mob_pos[2] if len(mob_pos) > 2 else 0), now + STRONG_SPOT_S, name))
                try:                                  # P181：留一行日志，验证出没点真的被登记
                    log(party.leader.a, f"[P178] 记下高级/稀有怪出没点 {name} ({round(mob_pos[0])},{round(mob_pos[1])})，"
                                        f"{round(STRONG_SPOT_S / 60)} 分钟内刷怪/追队避开 {STRONG_SPOT_R} 码")
                except Exception:   # noqa: BLE001
                    pass
            else:
                spots = [(s[0], now + STRONG_SPOT_S, s[2]) if dist(s[0], mob_pos) < 30 else s for s in spots]
            party._strong_spots = spots
    except Exception:   # noqa: BLE001
        pass


def _near_strong_spot(party, p, r):
    """P181：p（(x,y[,z]) 或 {'x','y'}）离 30 分钟内登记过的高级/稀有怪出没点 ≤r 码。"""
    try:
        if isinstance(p, dict):
            p = (p["x"], p["y"])
        now = time.time()
        return any(s[1] > now and dist(s[0], p) <= r for s in getattr(party, "_strong_spots", []))
    except Exception:   # noqa: BLE001
        return False


P486_WATER_Z = 2.0       # P486：自己 z 低于它视为在水边 / 水里（海平面 z≈0）
P486_COAST_D = 150       # P486：水边撤退的最小距离
P427_FAR_D = 220         # P427：30 分钟内此处已 ≥2 人次死亡时，撤退点至少离队长这么远
P634_DENS_R = 150        # P634：撤退点周围这么近（码）有 ≥P634_DENS_N 只 10 级以上怪就不选
P634_DENS_N = 10
P639_RING = 50           # P639：撤退点离任何营地圈边缘至少这么远（圈外 +50）
P639_DENS_N = 10         # P639：撤退点 150 码内 10 级以上怪 ≥ 这么多只（绝对值，不和站位比）就丢


def _p639_bad(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p639_bad(*a, **k)


# P628：撤退点「走不到」记忆 [(x, y, 到期时间)]，30 分钟；_p639_bad 读它，所有选撤退点的入口（P427/P508/P639/P651）都会避开。热重载保留
P628_UNREACH = globals().get("P628_UNREACH") or []
P628_UNREACH_S = 1800
P628_UNREACH_R = 100     # P628：走不到的撤退点周围这么近（码）的点也算走不到
P628_ALT_D = (100, 150, 200)


def _p628_note(m, tx, ty):
    """P628：记一个走不到的撤退点（30 分钟）。"""
    now = time.time()
    P628_UNREACH[:] = [u for u in P628_UNREACH if u[2] > now][-30:] + [(tx, ty, now + P628_UNREACH_S)]


def _p628_alt(m, party, tx, ty, att):
    """P628：07/19:23 撤退点 (-9182,-2195) 连续两段走不动后没有备选，3 人在原地被打死。
    撤退点走不到时：记 30 分钟「走不到」→ 朝反方向找 ≥100 码的干净点走（过 _p639_bad 含走不到记忆 / _p639_reach）→ 没有就原地脱离技能 + 背离攻击者。"""
    try:
        _p628_note(m, tx, ty)
        ang0 = _math.atan2(m.pos[1] - ty, m.pos[0] - tx)           # 背离撤退点的方向
        lv = party_level(party) if party is not None else (m.level or 1)
        best = None
        for dd in P628_ALT_D:
            for deg in (0, 40, -40, 80, -80):
                a = ang0 + _math.radians(deg)
                px, py = m.pos[0] + _math.cos(a) * dd, m.pos[1] + _math.sin(a) * dd
                if _p639_bad(m, (px, py)) or _near_strong_spot(party, (px, py), STRONG_SPOT_R2):
                    continue
                al = _area_level(m.map, (px, py))
                if al is not None and al >= lv + HIGH_ZONE_ABOVE:
                    continue
                if _p639_reach(m, (px, py)):
                    best = (px, py, dd, deg)
                    break
            if best:
                break
        if best:
            log_every(m.a, "p628alt", 20, f"[P628] 撤退点 {[round(tx), round(ty)]} 走不到（记 30 分钟），改撤反方向 {best[2]} 码的点 "
                                          f"{[round(best[0]), round(best[1])]}（转 {best[3]}°）")
            m.a._no_attack_until = time.time() + 15
            _p533_goal(m.a, best[0], best[1])
            goto(m.a, best[0], best[1], m.pos[2], tol=8, timeout=15, max_legs=2)
            return True
        log_every(m.a, "p628none", 20, f"[P628] 撤退点 {[round(tx), round(ty)]} 走不到且找不到备选点，原地脱离技能 + 背离攻击者")
        if att:
            _p576_escape(m, att, hold_ok=False, party=party)
            return bool(_p357_back_off(m, party, att, (0, tx, ty)))
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p628err", 300, f"[P628] 备选撤退出错：{repr(ex)[:100]}")
    return False


P639_ROUTE_K = 1.6       # P639 重开：撤退点路程 ≤ 直线 × 这个倍数才算走得到
P639_SHARE_S = 20        # P639 重开：同一撤退令这么多秒内全队共用第一个人定的点


def _p639_reach(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p639_reach(*a, **k)


def _p639_shared(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p639_shared(*a, **k)


def _retreat_from(m, party, mob_pos, why, d=45):
    """P121：全队往远离强怪的方向撤 d 码（队员跟随队长）。"""
    try:      # P960：冲入口模式有效且自己在冲刺范围内：撤退点就是入口（common_tick 里 _p960_dash_tick 已在跑），不另发撤退令（P942 / P508 / P190 / P638 / P600 / P904 / P699 都经这里）
        _ep960 = _p960_dash_ep(party)
        if _ep960 and m.map == 0 and dist(m.pos, _ep960) <= P960_DASH_FAR:
            log_every(m.a, "p960noret", 30, f"[P960] 冲入口模式中，不发撤退令（{why}），撤退点 = 入口（离入口 {round(dist(m.pos, _ep960))} 码）")
            return
    except Exception as _e960:   # noqa: BLE001
        log_every(m.a, "p960rerr", 300, f"[P960] 撤退入口判断出错：{repr(_e960)[:80]}")
    try:      # P963：副本里（队长不在本图）没有主世界营地圈 / 来路，不发撤退令、不选撤退点（dungeon.inside_hold 管这里）
        if _p966_in_dungeon(m) or _p963_alone_inside(m, party):      # P966 B：队长在本图也一样不发
            log_every(m.a, "p963ret", 30, f"[P963] 在副本里且队长不在本图，不发撤退令（{why}），由 inside_hold 原地还手")
            return
    except Exception as _e963:   # noqa: BLE001
        log_every(m.a, "p963rerr", 300, f"[P963] 撤退判断出错：{repr(_e963)[:80]}")
    if _p948_gate(m, party, why):      # P948：入口营围攻就地固守时不发撤退令（P942 / P190 / P508 / P638 / P649 / P905 等入口都经过这里）
        log_every(m.a, "p948skip", 30, f"[P948] 固守中，不发撤退令（{why}）")
        return
    log_every(m.a, f"strongret:{why}", 20, f"[撤退] {why}，不帮，全队撤")
    try:      # P576：喊撤的人自己先放职业脱离技能再跑（这里只放不 hold：撤退令已发，全队要走）
        _p576_escape(m, [x for x in (m.st.get("attacker_details") or []) if (x.get("distance") or 99) <= 10], hold_ok=False)
    except Exception:   # noqa: BLE001
        pass
    _seed_static_danger(m, party)                         # P354：撤退点避开 Hogger 刷新区
    try:
        dx, dy = m.pos[0] - mob_pos[0], m.pos[1] - mob_pos[1]
        n = max(1.0, (dx * dx + dy * dy) ** 0.5)
        # P194 B：14:22 撤退点 (-10452,1685) 连续两段走不动，「全队撤」只是喊了、没脱离。
        # 60 秒内上一次撤退没走到（离撤退点 >25 码）时，换方向：每失败一次把背离方向转 ±70° / ±140°，不再向同一个点重试
        _rf = getattr(m, "_retreat_fail", None)
        _ang = 0.0
        if _rf and time.time() - _rf[0] < 60:
            _k = _rf[1]
            _ang = _math.radians((70, -70, 140, -140)[(_k - 1) % 4])
            c, s = _math.cos(_ang), _math.sin(_ang)
            dx, dy = dx * c - dy * s, dx * s + dy * c
        # P486：23:33:11 Westfall 海岸 Murloc 营，撤退点只离怪营 ~50 码且在水边（z≈0），23:33:13「没走到」后只转 70°，
        # 3 人在水里死亡。① 自己在海平面（z<P486_WATER_Z，水边 / 水里）时撤退距离至少 P486_COAST_D 码，离开水边怪群；
        # ② 上一次撤退没走到（60 秒内）时不再只转角度，改朝 m._hz_safe（最近一次区域等级正常的陆地位置）撤
        try:
            if m.pos[2] < P486_WATER_Z and d < P486_COAST_D:
                log_every(m.a, "p486coast", 20, f"[P486] 自己在水边 / 水里（z={round(m.pos[2], 1)}），撤退距离 {d} → {P486_COAST_D} 码")
                d = P486_COAST_D
            _hs486 = getattr(m, "_hz_safe", None)
            if _rf and time.time() - _rf[0] < 60 and _hs486 and dist(m.pos, _hs486) > d \
                    and not _in_camp_zone(m.map, (_hs486[0], _hs486[1])) \
                    and not _near_strong_spot(party, (_hs486[0], _hs486[1]), STRONG_SPOT_R2) \
                    and _recent_deaths_near(_hs486[0], _hs486[1], 1800, 150) == 0:
                dx, dy = _hs486[0] - m.pos[0], _hs486[1] - m.pos[1]
                n = max(1.0, (dx * dx + dy * dy) ** 0.5)
                log_every(m.a, "p486safe", 20, f"[P486] 上次撤退点没走到，改朝安全位置 {[round(_hs486[0]), round(_hs486[1])]} 撤 {d} 码")
        except Exception:   # noqa: BLE001
            pass
        tx, ty = m.pos[0] + dx / n * d, m.pos[1] + dy / n * d
        # P228：10:00–10:04 三人次死在 Riverpaw 营地 (-10012,614) 一带，撤退点 [-9987,722] / [-10058,760] 本身就在
        # CAMP_ZONES 或出没点 150 码内，撤到别的怪群里。撤退点落在危险区 / 高级怪出没点内时，换 ±35° / ±70° / ±105° / ±140° 方向找第一个干净的点
        try:
            # P330：13:00–13:04 Duskwood 撤退点 [-10712,-675] 离 Shadow Weaver 点 100 码、所在子区域 25–28 级，9 人次死亡。
            # 撤退点另外排除：离出没点 <STRONG_SPOT_R2(200) 码、所在子区域探索等级 ≥ 队伍等级 +HIGH_ZONE_ABOVE；
            # 8 个方向都不干净时，朝最近一次记下的「区域等级正常」位置（m._hz_safe，Elwynn 方向）撤
            def _bad_pt(_x, _y):
                if _in_camp_zone(m.map, (_x, _y)) or _near_strong_spot(party, (_x, _y), STRONG_SPOT_R2):
                    return True
                # P556：撤退点不落在湖框里（自己已在框内时不算，让人能往外撤）
                try:
                    if T.in_wet_nogo(m.map, (_x, _y)) and not T.in_wet_nogo(m.map, (m.pos[0], m.pos[1])):
                        log_every(m.a, "p556ret", 20, f"[P556] 撤退点 {[round(_x), round(_y)]} 在湖框里，换方向")
                        return True
                except Exception:   # noqa: BLE001
                    pass
                # P489：00:25 撤退点 (-11433,1696) 离 3 分钟前的死亡点 (-11328,1724) 仅 110 码、在 Murloc 点旁，牧师撤到那里死亡。
                # 30 分钟内 120 码有死亡记录的点不选；水边的点由 P486 的撤退距离处理
                try:
                    if _recent_deaths_near(_x, _y, 1800, 120) > 0:
                        return True
                except Exception:   # noqa: BLE001
                    pass
                # P467：撤退点也不选 CAMP_ZONES 外扩 100 码内的点（20:15–20:20 撤退点落在 Moonbrook 圈内 5 次没走到）
                try:
                    if m.map == 0 and any(dist((_x, _y), c) <= r + 100 for c, r in CAMP_ZONES) \
                            and not any(dist(m.pos, c) <= r + 100 for c, r in CAMP_ZONES):
                        return True
                except Exception:   # noqa: BLE001
                    pass
                # P634：撤退点 150 码内 ≥P634_DENS_N 只 10 级以上怪（Shadowhide 营旁 (-9395,-3055)）不选；自己这里更密时只要求不比自己更密
                try:
                    _dn634 = _hostile_density(m.map, (_x, _y), P634_DENS_R, 10)
                    if _dn634 >= P634_DENS_N and _dn634 > _own634:
                        log_every(m.a, "p634pt", 20, f"[P634] 撤退点 {[round(_x), round(_y)]} 150 码内 {_dn634} 只 10 级以上怪，换方向")
                        return True
                except Exception:   # noqa: BLE001
                    pass
                _al = _area_level(m.map, (_x, _y))
                return _al is not None and _al >= (party_level(party) if party is not None else (m.level or 1)) + HIGH_ZONE_ABOVE
            try:
                _own634 = _hostile_density(m.map, (m.pos[0], m.pos[1]), P634_DENS_R, 10) if P634_DENS_N > 0 else 0
            except Exception:   # noqa: BLE001
                _own634 = 0
            if _bad_pt(tx, ty):
                _found = False
                for _deg in (35, -35, 70, -70, 105, -105, 140, -140):
                    _c, _s = _math.cos(_math.radians(_deg)), _math.sin(_math.radians(_deg))
                    _ex, _ey = dx * _c - dy * _s, dx * _s + dy * _c
                    _px, _py = m.pos[0] + _ex / n * d, m.pos[1] + _ey / n * d
                    if not _bad_pt(_px, _py):
                        log_every(m.a, "p228retreat", 20, f"[P228] 撤退点 {[round(tx), round(ty)]} 在危险区 / 高级怪出没点 / 高等级区内，"
                                                          f"改撤到 {[round(_px), round(_py)]}（转 {_deg}°）")
                        tx, ty, dx, dy = _px, _py, _ex, _ey
                        _found = True
                        break
                # P508：Chatter 点 (-9074,-2661) 150 码内撤 100 码，8 个方向落点离出没点都 <200 码，撤退点 [-9155,-2740]（113 码）照用。
                # 都不干净时把距离加到 1.5 / 2 / 2.5 倍再找一次，找到离出没点 ≥STRONG_SPOT_R2 的点才换
                if not _found:
                    for _mul in (1.5, 2.0, 2.5):
                        for _deg in (0, 35, -35, 70, -70, 105, -105, 140, -140):
                            _c, _s = _math.cos(_math.radians(_deg)), _math.sin(_math.radians(_deg))
                            _ex, _ey = dx * _c - dy * _s, dx * _s + dy * _c
                            _px, _py = m.pos[0] + _ex / n * d * _mul, m.pos[1] + _ey / n * d * _mul
                            if not _bad_pt(_px, _py):
                                log_every(m.a, "p508retreat", 20, f"[P508] 撤退点 {[round(tx), round(ty)]} 离出没点 / 危险区太近，"
                                                                  f"距离 ×{_mul} 改撤到 {[round(_px), round(_py)]}（转 {_deg}°）")
                                tx, ty, dx, dy = _px, _py, _ex, _ey
                                _found = True
                                break
                        if _found:
                            break
                _hs = getattr(m, "_hz_safe", None)
                # P427：兜底安全位置本身在营地 / 出没点内、或 30 分钟内 150 码已有死亡时不用（11:34 取到营地里的 (-10060,629)）
                if _hs and (_in_camp_zone(m.map, (_hs[0], _hs[1])) or _near_strong_spot(party, (_hs[0], _hs[1]), STRONG_SPOT_R2)
                            or _recent_deaths_near(_hs[0], _hs[1], 1800, 150) > 0):
                    _hs = None
                if not _found and _hs and dist(m.pos, _hs) > d:
                    _hx, _hy = _hs[0] - m.pos[0], _hs[1] - m.pos[1]
                    _hn = max(1.0, (_hx * _hx + _hy * _hy) ** 0.5)
                    _px, _py = m.pos[0] + _hx / _hn * d, m.pos[1] + _hy / _hn * d
                    # P359：16:40–16:41 兜底点只朝安全位置走 d 码，起点本身在 Hogger 点 100 码内，撤到 [-10011,524] /
                    # [-9948,504] 仍在圈内。落点不干净就把距离按 1.5/2/3/4 倍加长，直到离开危险圈（最长 4d，不超过离安全点的距离）
                    for _mul in (1.5, 2.0, 3.0, 4.0):
                        if not _bad_pt(_px, _py):
                            break
                        _dd = min(d * _mul, max(d, _hn - 5))
                        _px, _py = m.pos[0] + _hx / _hn * _dd, m.pos[1] + _hy / _hn * _dd
                    log_every(m.a, "p330retreat", 20, f"[P330] 撤退 8 个方向都在危险区 / 高等级区，改朝安全位置 "
                                                      f"{[round(_hs[0]), round(_hs[1])]} 撤到 {[round(_px), round(_py)]}")
                    tx, ty, dx, dy = _px, _py, _hx, _hy
        except Exception:   # noqa: BLE001
            pass
        # P427：11:32–11:38 Riverpaw 点 (-10012,614) 一带撤退点 [-9992,476] / [-10056,626] / [-10237,600] 反复改且没走到，
        # 5 人在 5 分钟内先后被围死（11:20 牧师同点已死）；P330 的兜底「安全位置」m._hz_safe 还取到了营地里的 (-10060,629)。
        # 30 分钟内离队长 200 码内已有 ≥2 人次死亡：撤退点改成离队长 P427_FAR_D 码外、干净（不在营地 / 出没点 / 高等级区）、
        # 且 30 分钟内 150 码内没人死过的点，8 个方向 × 2 种距离里取第一个；都选不到就保持原撤退点
        try:
            _dn427 = _recent_deaths_near(m.pos[0], m.pos[1], 1800, 200)
            if _dn427 >= 2:
                _lv427 = party_level(party) if party is not None else (m.level or 1)
                _best427 = None
                for _dd in (P427_FAR_D, P427_FAR_D + 60):
                    for _deg in (0, 35, -35, 70, -70, 105, -105, 140, -140):
                        _c, _s = _math.cos(_math.radians(_deg)), _math.sin(_math.radians(_deg))
                        _ex, _ey = dx * _c - dy * _s, dx * _s + dy * _c
                        _en = max(1.0, (_ex * _ex + _ey * _ey) ** 0.5)
                        _px, _py = m.pos[0] + _ex / _en * _dd, m.pos[1] + _ey / _en * _dd
                        if _in_camp_zone(m.map, (_px, _py)) or _near_strong_spot(party, (_px, _py), STRONG_SPOT_R2) \
                                or _p639_bad(m, (_px, _py)):      # P639：「220 码外」同时要圈外 +50
                            continue
                        _al = _area_level(m.map, (_px, _py))
                        if _al is not None and _al >= _lv427 + HIGH_ZONE_ABOVE:
                            continue
                        if _recent_deaths_near(_px, _py, 1800, 150) > 0:
                            continue
                        _best427 = (_px, _py, _ex, _ey, _deg, _dd)
                        break
                    if _best427:
                        break
                if _best427:
                    log_every(m.a, "p427retreat", 20, f"[P427] 30 分钟内此处 200 码已死 {_dn427} 人次，撤退点改成 {_best427[5]} 码外的干净点 "
                                                      f"{[round(_best427[0]), round(_best427[1])]}（转 {_best427[4]}°）")
                    tx, ty, dx, dy = _best427[0], _best427[1], _best427[2], _best427[3]
                    d = _best427[5]
        except Exception:   # noqa: BLE001
            pass
        # P639：22:41 撤退点 (-8941,-2402) 在营地圈内 152 码、33 只 15 级以上怪，7 秒后 Linyeshthree 死在撤退点附近。
        # P427/P508/P634 各改各的点，没有统一的「圈外」约束。这里对最终撤退点再过一遍：落在圈 +50 / 近期死亡点 / 密怪区内就重选，
        # 候选在 16 个方向 × 多个距离里取「圈外且干净」的点，按离最近灵魂医者（来路方向）最近优先；都没有就保持原点
        try:
            # P639 重开：原点圈外 / 干净但走不到（路程 >直线 ×1.6 或没路，00:07 a2 卡山坡、a5 离点 300 码）也要重选；
            # 候选先收齐按「离灵魂医者近」排序，再依次查本地网格可达性（最多 8 个），取第一个走得到的
            _unreach639 = False
            try:
                _unreach639 = (not _p639_bad(m, (tx, ty))) and not _p639_reach(m, (tx, ty))
                if _unreach639:
                    log_every(m.a, "p639unreach", 20, f"[P639] 撤退点 {[round(tx), round(ty)]} 本地网格走不到 / 路程 >直线 ×{P639_ROUTE_K}，重选")
            except Exception:   # noqa: BLE001
                _unreach639 = False
            if _unreach639 or _p639_bad(m, (tx, ty)):
                _hl639 = _nearest_healer(m.map, m.pos[0], m.pos[1])
                _lv639 = party_level(party) if party is not None else (m.level or 1)
                _bs639 = None
                for _dd in (d, d * 1.5, d * 2, d * 3, d * 4):
                    _cands639 = []
                    for _deg in range(0, 360, 22):
                        _a639 = _math.atan2(dy, dx) + _math.radians(_deg)
                        _px, _py = m.pos[0] + _math.cos(_a639) * _dd, m.pos[1] + _math.sin(_a639) * _dd
                        if _p639_bad(m, (_px, _py)) or _near_strong_spot(party, (_px, _py), STRONG_SPOT_R2):
                            continue
                        _al = _area_level(m.map, (_px, _py))
                        if _al is not None and _al >= _lv639 + HIGH_ZONE_ABOVE:
                            continue
                        _sc = dist((_px, _py), (_hl639["x"], _hl639["y"])) if _hl639 else _dd
                        _cands639.append((_sc, _px, _py, _a639, _dd))
                    _cands639.sort(key=lambda c: c[0])
                    for _c639 in _cands639[:8]:
                        if _p639_reach(m, (_c639[1], _c639[2])):
                            _bs639 = _c639
                            break
                    if _bs639:
                        break          # 近的距离已有走得到的干净点就不再加长
                if _bs639:
                    log_every(m.a, "p639retreat", 20, f"[P639] 撤退点 {[round(tx), round(ty)]} 在营地圈 +{P639_RING} / 死亡点 / 密怪区内，"
                                                      f"改撤到圈外 {[round(_bs639[1]), round(_bs639[2])]}（{round(_bs639[4])} 码，朝灵魂医者方向优先）")
                    tx, ty = _bs639[1], _bs639[2]
                    dx, dy = _math.cos(_bs639[3]), _math.sin(_bs639[3])
                else:
                    log_every(m.a, "p639none", 20, f"[P639] 撤退点 {[round(tx), round(ty)]} 在危险区内，16 方向 ×5 距离找不到圈外干净点，退而求其次选最稀的点")
                    # P947：死亡矿井入口在 Moonbrook 营正中，找不到干净点时 P634「最稀的」仍落营内（14:42 撤退）。
                    # 队伍最低 <27 级、自己在入口 400 码内时撤到营南第一个无刷新点格 (-11200,1400)；走不到就走下面 P634 原逻辑。
                    # 解除：队伍最低 ≥27 级即不再生效；只改点，不拦任何行动
                    _p947 = False
                    try:
                        if m.map == 0 and dist(m.pos, (-11208.7, 1673.5)) <= 400 and _min_lvl(party) < 27:
                            if _p639_reach(m, (-11200, 1400)):
                                log_every(m.a, "p947ret", 20, f"[P947] 入口营内无干净撤退点，撤到营南 (-11200,1400)（原点 {[round(tx), round(ty)]}）")
                                _a947 = _math.atan2(1400 - m.pos[1], -11200 - m.pos[0])
                                tx, ty = -11200, 1400
                                dx, dy = _math.cos(_a947), _math.sin(_a947)
                                _p947 = True
                            else:
                                log_every(m.a, "p947ret", 60, "[P947] 营南 (-11200,1400) 走不到，沿用 P634 选点")
                    except Exception as _e947:   # noqa: BLE001
                        log_every(m.a, "p947err", 300, f"[P947] 选撤退点出错：{repr(_e947)[:80]}")
                    # P634：找不到「干净」点时不保持原点（原点就是被判危险的），在不进营地圈 / 强怪点的候选里取 150 码内敌对怪最少的，
                    # 且必须比原点稀才换；都不比原点稀才保持原点
                    try:
                        if _p947:
                            raise StopIteration      # P947：已选定营南点，跳过 P634

                        _o634 = _hostile_density(m.map, (tx, ty), P634_DENS_R, 10)
                        _b634 = None
                        for _dd in (d, d * 1.5, d * 2, d * 3):
                            for _deg in range(0, 360, 22):
                                _a634 = _math.atan2(dy, dx) + _math.radians(_deg)
                                _px, _py = m.pos[0] + _math.cos(_a634) * _dd, m.pos[1] + _math.sin(_a634) * _dd
                                if _in_camp_zone(m.map, (_px, _py)) or _near_strong_spot(party, (_px, _py), STRONG_SPOT_R2):
                                    continue
                                _al = _area_level(m.map, (_px, _py))
                                if _al is not None and _al >= _lv639 + HIGH_ZONE_ABOVE:
                                    continue
                                _sc = _hostile_density(m.map, (_px, _py), P634_DENS_R, 10) + (5 if _recent_deaths_near(_px, _py, 1800, 150) > 0 else 0)
                                if _b634 is None or _sc < _b634[0]:
                                    _b634 = (_sc, _px, _py, _a634)
                        if _b634 and _b634[0] < _o634:
                            log_every(m.a, "p634least", 20, f"[P634] 无干净撤退点，改撤到最稀的 {[round(_b634[1]), round(_b634[2])]}"
                                                            f"（150 码内怪 {_b634[0]} < 原点 {_o634}）")
                            tx, ty = _b634[1], _b634[2]
                            dx, dy = _math.cos(_b634[3]), _math.sin(_b634[3])
                    except Exception:   # noqa: BLE001
                        pass
        except Exception:   # noqa: BLE001
            pass
        # P639 重开：00:07 同一撤退令 20 秒内四人四个点（a1/a2/a5/a4 各算各的）。第一个定点的人把点记到 party._retreat_pt，
        # 20 秒内其他人（自己走得到时）直接用它；没人定过就由自己定并登记。非队长的 _strong_flee 先写的原始点（无过滤）也换成过滤后的点
        try:
            _sh639 = _p639_shared(m, party)
            if _sh639:
                log_every(m.a, "p639share", 20, f"[P639] 全队共用 {_sh639[2]} 定的撤退点 {[round(_sh639[0]), round(_sh639[1])]}"
                                                f"（自己原定 {[round(tx), round(ty)]}）")
                tx, ty = _sh639[0], _sh639[1]
            elif party is not None:
                party._retreat_pt = (time.time(), tx, ty, m.name)
                _rt639 = getattr(party, "_retreat", None)
                if _rt639 and time.time() < _rt639[0] and m is not party.leader and str(_rt639[4]).startswith(m.name):
                    party._retreat = (_rt639[0], tx, ty, _rt639[3], _rt639[4])
        except Exception:   # noqa: BLE001
            pass
        # P657：01:41:27–01:41:34 同一撤退令 P508 → P639 → P634 各改一次，撤退点连改 3 次落到 300 码外走不动，2 人死。
        # 30 秒内同一人最多重选 1 次撤退点（第 1 次选、第 2 次可换），第 3 次起沿用第 2 次的点
        try:
            _p657 = getattr(m, "_p657_pt", None)
            _now657 = time.time()
            if _p657 and _now657 - _p657[0] < 30:
                if _p657[1] >= 2:
                    if (round(tx), round(ty)) != (round(_p657[2]), round(_p657[3])):
                        log_every(m.a, "p657pt", 20, f"[P657] 30 秒内撤退点已选 {_p657[1]} 次，沿用上一个 "
                                                     f"{[round(_p657[2]), round(_p657[3])]}（本次想选 {[round(tx), round(ty)]}）")
                    tx, ty = _p657[2], _p657[3]
                    m._p657_pt = (_p657[0], _p657[1] + 1, tx, ty)
                else:
                    m._p657_pt = (_p657[0], _p657[1] + 1, tx, ty)
            else:
                m._p657_pt = (_now657, 1, tx, ty)
        except Exception as ex657:   # noqa: BLE001
            log_every(m.a, "p657err", 300, f"[P657] 撤退点限次出错：{repr(ex657)[:80]}")
        # P760：自己已在湖水里（02:05:55 a3 在水里仍往 200 码外的点撤，被 Lake Thresher 追着打死）：撤退点改成最近的真陆地岸点
        # （_shore_pick，高度差 <5 码、非崖），再谈远处撤退点；没有岸点时保持原点
        try:
            if _p663_in_water(m):
                _sp760 = T._shore_pick(m, {"x": m.pos[0], "y": m.pos[1], "z": m.pos[2]}, list(getattr(m, "_shore_ban", None) or []))
                if _sp760:
                    log_every(m.a, "p760shore", 20, f"[P760] 在水里（z={round(m.pos[2], 1)}），撤退点 {[round(tx), round(ty)]} 改用最近岸点 "
                                                    f"{[round(_sp760[0]), round(_sp760[1])]}（z={round(_sp760[2], 1)}）")
                    tx, ty = _sp760[0], _sp760[1]
                else:
                    log_every(m.a, "p760noshore", 20, f"[P760] 在水里但附近没有岸点，保持撤退点 {[round(tx), round(ty)]}")
        except Exception as ex760:   # noqa: BLE001
            log_every(m.a, "p760err", 300, f"[P760] 水里撤退选岸点出错：{repr(ex760)[:80]}")
        # P948：入口营内撤退点必须走得到且近：优先「来路点」（全队 60–180 秒前走通的位置），其次原点但路程 ≤150 码、≤直线 ×1.3、z 差 ≤25；
        # 都没有就不撤，改就地固守（收缩令）。范围外（队伍最低 ≥27 级 / 离入口 >550 码）不生效
        try:
            if _p948_scope(m, party):
                # P965：23:03:22 / 23:15:43 入口营同一轮撤退 P508 / P427 / P727 / P639 各改一次点（2 秒 3–4 次）后转固守。
                # 入口营范围内首次定下的撤退点锁 60 秒（party._camp_plan），后到的调用方直接沿用；
                # 期限 60 秒，且上次撤退没走到（_retreat_fail 晚于锁）、或锁点已不通（_p948_path_ok 否）时解除，改走下面原逻辑
                _cp965 = getattr(party, "_camp_plan", None) if party is not None else None
                _now965 = time.time()
                _lock965 = False
                if _cp965 and _now965 < _cp965[0]:
                    _rf965 = getattr(m, "_retreat_fail", None)
                    if not (_rf965 and _rf965[0] > _cp965[0] - 60) and _p948_path_ok(m, (_cp965[1], _cp965[2])):
                        if (round(tx), round(ty)) != (round(_cp965[1]), round(_cp965[2])):
                            log_every(m.a, "p965lock", 20, f"[P965] 入口营撤退点已由 {_cp965[3]} 定为 {[round(_cp965[1]), round(_cp965[2])]}"
                                                           f"（锁 {round(_cp965[0] - _now965)} 秒），不改选 {[round(tx), round(ty)]}")
                        tx, ty = _cp965[1], _cp965[2]
                        _lock965 = True
                if _lock965:
                    pass
                elif (_tp948 := _p948_trail_pt(m, party)):
                    log_every(m.a, "p948trail", 20, f"[P948] 撤退点 {[round(tx), round(ty)]} 改成来路点 {[round(_tp948[0]), round(_tp948[1])]}"
                                                    f"（全队 60–180 秒前走通的位置，路程 ≤{P948_RUN_MAX} 码）")
                    tx, ty = _tp948[0], _tp948[1]
                elif not _p948_path_ok(m, (tx, ty)):
                    log_every(m.a, "p948nopt", 20, f"[P948] 撤退点 {[round(tx), round(ty)]} 路程 >{P948_RUN_MAX} 码 / >直线 ×{P948_RUN_K} / z 差 >{P948_DZ}，"
                                                   f"又没有来路点，不撤")
                    _p948_start_hold(m, party, "没有合格撤退点")
                    return
                if party is not None and not _lock965:      # P965：首次定下的点写锁（60 秒）
                    party._camp_plan = (_now965 + 60, tx, ty, m.name)
        except Exception as _e948:   # noqa: BLE001
            log_every(m.a, "p948rerr", 300, f"[P948] 撤退点检查出错：{repr(_e948)[:80]}")
        # P343：14:30:27 赶路遇 16 只怪群喊撤，队员各自在自己的 goto 里走，没读到 party._retreat，
        # 14:30:28–37 先后「赶路时被攻击，停下来战斗 / 停下来协助」被拉回怪群，14:30:39、14:31:18 两死。
        # 赶路遇怪群 / 营地类撤退（why 以「赶路遇」开头）撤退窗口加到 30 秒，并直接给全队活着的成员设免打断期
        # P442：15:59:10–40 撤退令下 a1 / a5 五次「赶路时被攻击，停下来战斗」把撤退打断（第三次复现），3 人死。
        # 高级/稀有怪引起的撤退（why 含「高级/稀有」）也按 30 秒、全队免打断处理，不论喊撤的是不是队长
        _strong343 = any(k in str(why) for k in ("高级/稀有", "（围攻）打", "（精英）打", "（稀有）打"))      # P948：文字改实际 Rank 后这三种也算
        _dur343 = 30 if (str(why).startswith("赶路遇") or _strong343) else 15
        m.a._no_attack_until = time.time() + _dur343
        _p533_goal(m.a, tx, ty)      # P533：撤退点登记，走到前被打也不停下来战斗（含 _no_attack_until 到期后）
        if party is not None and _strong343 and m is not party.leader:
            for _x in party.members:
                if _x is not m and _alive(_x):
                    _x.a._no_attack_until = time.time() + _dur343
            log_every(m.a, "p442_noattack", 30, f"[P442] 高级/稀有怪撤退，全队 {_dur343} 秒内不停下战斗 / 协助，先撤到撤退点")
        if party is not None and m is party.leader:
            if _dur343 > 15:
                for _x in party.members:
                    if _x is not m and _alive(_x):
                        _x.a._no_attack_until = time.time() + _dur343
                log_every(m.a, "p343_noattack", 30, f"[P343] 赶路遇怪群撤退，全队 {_dur343} 秒内不停下战斗 / 协助，先撤到撤退点")
            # P134 第 4 条：19:54:00「全队撤」后牧师还在原地放 Lesser Heal 被打死。记下撤退点，队员（含治疗）一起撤
            party._retreat = (time.time() + _dur343, tx, ty, m.pos[2], why)
            party._retreat_last = (time.time(), why)      # P377：撤退后 120 秒内队长不再「过去帮忙」
            party._trip_abort = (time.time(), why)        # P489：在途的「全队去 X 接 / 交」行程取消
        _p0639 = tuple(m.pos[:2])
        goto(m.a, tx, ty, m.pos[2], tol=6, timeout=20, max_legs=2)
        try:
            _pn = _lib.pos(m.a)
            # P639 重开：走了一轮位移 <10 码且还在被打（卡山坡站 32 秒），不等下次撤退令换方向，立刻背离攻击者撤并记失败
            _att639 = [x for x in (m.st.get("attacker_details") or []) if (x.get("distance") or 99) <= 40 and x.get("pos")]
            if dist(_pn, (tx, ty)) > 25 and dist(_pn, _p0639) < 10 and _att639:
                _k1 = _rf[1] if _rf and time.time() - _rf[0] < 60 else 0
                m._retreat_fail = (time.time(), _k1 + 1)
                log_every(m.a, "p639stuck", 20, f"[P639] 撤退点 {[round(tx), round(ty)]} 走不动（位移 {round(dist(_pn, _p0639))} 码）"
                                                f"且被 {len(_att639)} 只攻击，立即换方向背离")
                # P628：先记「走不到」并试反方向备选点；备选没走成再背离攻击者
                if not _p628_alt(m, party, tx, ty, _att639):
                    _p357_back_off(m, party, _att639, (0, tx, ty))
                return
            if dist(_pn, (tx, ty)) > 25:
                _k0 = _rf[1] if _rf and time.time() - _rf[0] < 60 else 0
                m._retreat_fail = (time.time(), _k0 + 1)
                log_every(m.a, "retreatfail", 20, f"[P194] 撤退点 {[round(tx), round(ty)]} 没走到（离 {round(dist(_pn, (tx, ty)))} 码），"
                                                  f"下次换方向（第 {_k0 + 1} 次，转 {(70, -70, 140, -140)[_k0 % 4]}°）")
                try:      # P952：同一撤退点（60 码内）10 分钟内 P194「没走到」2 次就记 P628 走不到（30 分钟自动到期），之后 _p639_bad 剔除
                    _h952 = [h for h in getattr(m, "_p952_unr", []) if time.time() - h[2] < 600] + [(tx, ty, time.time())]
                    m._p952_unr = _h952[-6:]
                    if sum(1 for h in _h952 if dist((h[0], h[1]), (tx, ty)) <= 60) >= 2:
                        _p628_note(m, tx, ty)
                        log_every(m.a, "p952unr", 60, f"[P952] 撤退点 {[round(tx), round(ty)]} 10 分钟内没走到 2 次，记 30 分钟走不到，不再选")
                except Exception:   # noqa: BLE001
                    pass
                # P628：goto 因「连续两段走不动」放弃（60 秒内该目的地记过 STUCK）时不再停手：记走不到 + 备选点 / 脱离技能
                try:
                    _st628 = [s for s in getattr(_lib, "STUCK", []) if s[4] - 7200 > time.time() - 60 and _math.dist(s[:2], (tx, ty)) < 30]
                    if _st628:
                        _p628_alt(m, party, tx, ty, _att639)
                except Exception:   # noqa: BLE001
                    pass
            else:
                m._retreat_fail = None
                # P634：到点后 100 码内仍有攻击者，不在点上站着，按 _p357_back_off 继续背离
                _att634 = [x for x in (m.st.get("attacker_details") or []) if (x.get("distance") or 99) <= 100 and x.get("pos")]
                if _att634:
                    log_every(m.a, "p634arr", 20, f"[P634] 到撤退点后 100 码内仍有 {len(_att634)} 只攻击者，继续背离")
                    _p357_back_off(m, party, _att634, (0, tx, ty))
        except Exception:   # noqa: BLE001
            pass
    except Exception:   # noqa: BLE001
        pass


def _stuck_area(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._stuck_area(*a, **k)


def leave_capital(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting.leave_capital(*a, **k)


REGION_HITS = 3          # P86 重开第 3 条：15 分钟内「整片区域 10 分钟内不来」这么多次 → 整个大片换区
REGION_WINDOW = 900
REGION_R = 400           # 大片半径
REGION_PARK = 1800       # 大片 30 分钟不来
REGION_MOVE_MAX = 1500   # 换区最远去这么远的已知同级刷怪点


def region_fallback(m, party, cx, cy, glv):
    """P86 重开第 3 条：B 01:24–01:46 在 Thelsamar 东侧 400 码内换了 14 个点、8 次「整片 10 分钟不来」、0 战斗。
    记一次小片落空；15 分钟内 ≥REGION_HITS 次就把以它们为中心 REGION_R 码的大片 30 分钟不来，
    把 anchor 挪到 REGION_R 码外最近的已知同级刷怪点并走过去。返回 True 表示已经换区。"""
    now = time.time()
    hits = [h for h in party.__dict__.get("_region_hits", []) if now - h[2] < REGION_WINDOW]
    hits.append((cx, cy, now))
    party._region_hits = hits
    near = [h for h in hits if dist(h, (cx, cy)) < REGION_R]
    if len(near) < REGION_HITS:
        return False
    rx = sum(h[0] for h in near) / len(near)
    ry = sum(h[1] for h in near) / len(near)
    party._bad_areas = party.__dict__.get("_bad_areas", []) + [(rx, ry, now + REGION_PARK, REGION_R)]
    party._region_hits = [h for h in hits if dist(h, (rx, ry)) >= REGION_R]
    cap = glv + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    best = None
    crowd_lim = 1 if _no_healer(party) else 2     # P110：换区目的地也守 P98 的密度上限
    for n, ps in world.mobs_in_level(m.map, glv - 1, min(glv + 2, cap)):
        if (_MOB_LV.get(n) or 0) > cap or _friendly_mob(m.map, n) or _rare_mob(n):
            continue
        for q in ps:
            d = dist(m.pos, q)
            if d > REGION_MOVE_MAX or dist(q, (rx, ry)) < REGION_R + 50 \
                    or party.bad_spots.get((round(q[0]), round(q[1])), 0) > now or _through_stuck(m.pos, q):
                continue
            # P603：换区目的地在高等级区（Green Recluse (-10122,-1032) 30 级区、队伍 21 级）时，到了就被 _high_zone_guard 退回，
            # 09:00–09:03 a1 退回 4 次、全队 17 条。目的地所在子区域探索等级 ≥ 队伍 + HIGH_ZONE_ABOVE 的点不选
            try:
                _al603 = _area_level(m.map, (q[0], q[1]))
                if _al603 is not None and _al603 >= glv + HIGH_ZONE_ABOVE:
                    log_every(m.a, f"p603rf:{round(q[0])}:{round(q[1])}", 600,
                              f"[P603] 换区目标 {n} {[round(q[0]), round(q[1])]} 在 {_al603} 级区域（队伍 {glv} 级），不选")
                    continue
            except Exception as ex603:   # noqa: BLE001
                log_every(m.a, "p603rferr", 600, f"[P603] 换区目标等级检查出错：{repr(ex603)[:80]}")
            if (best is None or d < best[0]) and _spot_crowd(m, q) <= crowd_lim:
                # P556：换区目的地不选湖框内 / 营地圈内 / 路线穿湖框 / 170 码内 4 小时有死亡的点（P555）
                try:
                    _why556 = None
                    if T.in_wet_nogo(m.map, (q[0], q[1])):
                        _why556 = "在湖框里"
                    elif _in_camp_zone(m.map, (q[0], q[1])):
                        _why556 = "在营地圈里"
                    elif _recent_deaths_near(q[0], q[1], 4 * 3600, 170) > 0:
                        _why556 = "170 码内 4 小时有死亡"
                    else:
                        _h556 = _route_hazard(m, q, ignore_camps=True)
                        if _h556 and "湖框" in _h556:
                            _why556 = "路线穿湖框"
                    if _why556:
                        log_every(m.a, f"p556rf:{round(q[0])}:{round(q[1])}", 600, f"[P556] 换区目标 {n} {[round(q[0]), round(q[1])]} {_why556}，不选")
                        continue
                except Exception as ex556:   # noqa: BLE001
                    log_every(m.a, "p556rferr", 600, f"[P556] 换区目标危险检查出错：{repr(ex556)[:80]}")
                best = (d, n, q)
    if not best:
        log(m.a, f"[换区] ({round(rx)}, {round(ry)}) 一带 {len(near)} 次整片落空，{REGION_R} 码外 "
                 f"{REGION_MOVE_MAX} 码内没有已知同级刷怪点，原地 30 分钟不选这片")
        return False
    d, n, q = best
    log(m.a, f"[换区] ({round(rx)}, {round(ry)}) 一带 15 分钟内 {len(near)} 次整片落空，这 {REGION_R} 码 "
             f"30 分钟不来，全队去 {n}（{[round(v) for v in q[:2]]}，{round(d)} 码）")
    party.anchor = tuple(q[:3]) if len(q) > 2 and q[2] is not None else (q[0], q[1], m.pos[2])
    party.explore_r = 60
    party.grind_center = None
    goto(m.a, *party.anchor, tol=10, timeout=300)
    return True


def _area_r(a):
    """_bad_areas 条目的半径：P86 重开的大片带第 4 个元素，旧条目用 AREA_AVOID。"""
    return a[3] if len(a) > 3 else AREA_AVOID


def party_level(party):
    """队伍等级：取平均值向下取整，不再只看最低的人（一个人低 1 级会把全队 10 级任务都判成太高）。"""
    lv = [x.level for x in party.members if x.level]   # 断线时 status 的 level 是 None（15:27 全服掉线后队长卡死在这里）
    return int(sum(lv) / len(lv)) if lv else 1


LOW_GAP = 99         # 用户 2026-11-21 21:1x 改：低等级任务都去做（卡住的由 _stall_watch 45 分钟后跳过）。原 5，用户 2026-11-20 15:00：比队伍低 5 级以上的任务不专程去接 / 做 / 交，路过再做
LOW_PASSBY = 300     # 「路过」：目标在这个距离内才顺手做


def too_low(party, level):
    """任务等级比队伍等级低 LOW_GAP 级以上（经验很少，不值得专程跑）。等级未知时不算。"""
    return bool(level) and level <= party_level(party) - LOW_GAP


def low_far(m, party, level, pos):
    """低级任务且目标在 LOW_PASSBY 码外：不专程去。pos 未知时按「不远」处理。"""
    return too_low(party, level) and pos is not None and dist(m.pos, pos) > LOW_PASSBY


LOWMOB_FROM = 14      # 用户 2026-11-22：队伍平均等级到这一级以后，不去打比队伍低 LOWMOB_GAP 级以上的任务怪
LOWMOB_GAP = 5        # （11-22 凌晨一半击杀是 6 级 Mangy Wolf / Forest Spider，经验很少）


def quest_low_mobs(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting.quest_low_mobs(*a, **k)


def quest_too_hard(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.quest_too_hard(*a, **k)


_MOB_MIN = globals().get("_MOB_MIN")

_ELITE_INFO = globals().get("_ELITE_INFO")


def _elite_info(name):
    """P577：classic.db 里这个怪名的 (是否精英 Rank≥1, 是否只有普通精英 Rank 1, 最多有几只别的精英刷在 40 码内)。
    精英群 = 同一刷新点 40 码内还有 ≥3 只 Rank≥1 的怪。"""
    global _ELITE_INFO
    if _ELITE_INFO is None:
        _ELITE_INFO = {}
    if name not in _ELITE_INFO:
        res = (False, False, 0)
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            rk = db.execute("SELECT MIN(Rank), MAX(Rank) FROM creature_template WHERE name = ?", (name,)).fetchone()
            if rk and rk[1]:
                near = 0
                for map_id, x, y in db.execute(
                        "SELECT c.map, c.position_x, c.position_y FROM creature c JOIN creature_template t "
                        "ON t.entry = c.id WHERE t.name = ? LIMIT 40", (name,)).fetchall():
                    n = db.execute(
                        "SELECT COUNT(*) FROM creature c JOIN creature_template t ON t.entry = c.id WHERE c.map = ? "
                        "AND t.Rank >= 1 AND t.name != ? AND c.position_x BETWEEN ? AND ? "
                        "AND c.position_y BETWEEN ? AND ?", (map_id, name, x - 40, x + 40, y - 40, y + 40)).fetchone()[0]
                    near = max(near, n)
                res = (True, rk[0] == 1 and rk[1] == 1, near)
            db.close()
        except Exception:   # noqa: BLE001
            pass
        _ELITE_INFO[name] = res
    return _ELITE_INFO[name]


def _full_present(party):
    """P577：队伍满员（≥5 人）且全员活着。"""
    try:
        return len(party.members) >= 5 and all(party._alive(x) for x in party.members)
    except Exception:   # noqa: BLE001
        return False


def _quest_above(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_above(*a, **k)


def _p816_skip_fill(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p816_skip_fill(*a, **k)


def _p577_names(qid):
    g = Q.guide().get(qid) or {}
    names = []
    for o in g.get("objectives") or []:
        if o.get("type") == "collect":
            names += [s["name"] for s in (o.get("sources") or []) if s.get("kind") == "kill_loot" and s.get("name")]
        elif o.get("target"):
            names.append(o["target"])
    return names


def _p577_has_elite(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p577_has_elite(*a, **k)


def _p577_source_unsafe(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p577_source_unsafe(*a, **k)


def quest_elite_block(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting.quest_elite_block(*a, **k)


_OVERCAP_CACHE = {}
_ROAMER_CACHE = {}
# P80：对联盟友好或中立城镇的阵营模板（暴风城/卫兵 11、12，人类 1，矮人/诺莫瑞根 3、55、57、64，
# 暗夜/达纳苏斯 4、79、80，通用友好 35，护送 NPC 10 等）。Sentinel Hill 的 Gryan Stoutmantle 11、
# Protector Bialon 11、Scout Riell 12、Elder Skychaser 35 原先被当成「上限以上的怪」
_FRIENDLY_FACTIONS = (1, 3, 4, 10, 11, 12, 35, 53, 55, 57, 64, 79, 80, 84, 113, 115, 122, 123, 124,
                      150, 210, 371, 534, 694, 875, 1054, 1076, 1078, 1094)
_FRIENDLY_SQL = ",".join(str(f) for f in _FRIENDLY_FACTIONS)
ROAMER_ABOVE = 5     # P80：比队伍高这么多级的单只敌对怪，刷新点在目的地附近就不去
ROAMER_PAD = 60      # 游荡怪的危险半径 = spawndist + 这么多码


def _overcap_near(map_id, pt, cap, r=100):
    """P78 第 3 条：pt 周围 r 码内 MinLevel > cap 的 DB 刷新点 [(name, MinLevel), ...]。按 10 码格子缓存。
    稀有怪（Rank 2/4，如 Foe Reaper 4000、Vultros）不计：几个候选点同时只刷一只，按点数算会把
    Rusty Harvest Golem 真正的刷新点 (-9985,1092) 也挡掉；稀有怪的危险由 _avoid_death_trips 管。
    P80：只数敌对怪，友方阵营和有 NPC 功能（NpcFlags≠0，商人/任务/训练师/灵魂医者）的不算。"""
    key = (map_id, round(pt[0] / 10), round(pt[1] / 10), cap, r)
    if key not in _OVERCAP_CACHE:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT t.name, t.MinLevel, c.position_x, c.position_y FROM creature c "
                "JOIN creature_template t ON t.entry = c.id WHERE c.map = ? AND t.MinLevel > ? "
                f"AND t.Rank NOT IN (2, 4) AND t.NpcFlags = 0 AND t.Faction NOT IN ({_FRIENDLY_SQL}) "
                "AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ?",
                (map_id, cap, pt[0] - r, pt[0] + r, pt[1] - r, pt[1] + r)).fetchall()
            _OVERCAP_CACHE[key] = [(n, lo) for n, lo, x, y in rows
                                   if (x - pt[0]) ** 2 + (y - pt[1]) ** 2 <= r * r]
        except Exception:   # noqa: BLE001
            _OVERCAP_CACHE[key] = []
    return _OVERCAP_CACHE[key]


def _roamer_near(map_id, pt, lvl):
    """P80 第 2 条：MinLevel ≥ lvl 的非稀有敌对怪，刷新点在 pt 的「spawndist + ROAMER_PAD」码内就返回
    (name, MinLevel)。23:16 A 在 Young Goretusk 刷新点被 19 级 Dust Devil（(-10351,1115) 游荡 45 码）
    打出 3 次团灭，只有 1 只，≥3 个才挡的规则挡不住。"""
    key = (map_id, round(pt[0] / 10), round(pt[1] / 10), lvl)
    if key not in _ROAMER_CACHE:
        import sqlite3
        hit = None
        try:
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            R = 150
            for n, lo, x, y, sd in db.execute(
                    "SELECT t.name, t.MinLevel, c.position_x, c.position_y, c.spawndist FROM creature c "
                    "JOIN creature_template t ON t.entry = c.id WHERE c.map = ? AND t.MinLevel >= ? "
                    f"AND t.Rank = 0 AND t.NpcFlags = 0 AND t.Faction NOT IN ({_FRIENDLY_SQL}) "
                    "AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ?",
                    (map_id, lvl, pt[0] - R, pt[0] + R, pt[1] - R, pt[1] + R)):
                if _math.dist((x, y), pt[:2]) <= (sd or 0) + ROAMER_PAD:
                    hit = (n, lo)
                    break
        except Exception:   # noqa: BLE001
            hit = None
        _ROAMER_CACHE[key] = hit
    return _ROAMER_CACHE[key]


def _hostile_density(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._hostile_density(*a, **k)


TURNIN_CAMP_N = 8        # P168：交任务点 80 码内敌对怪 ≥ 这么多只，算怪营
TURNIN_CAMP_FORCED_MAX = 10   # P514：用户指令放行的营地上限，80 码内 ≥ 这么多只仍不去
TURNIN_DEATH_R = 130     # P168：交任务点这么近有热死亡点就不去


P704_WALK_MAX = 1500   # P704：目的地超过这么远按飞行 / 炉石 / 地铁到达，不按步行路线查营地圈


def _p704_detour_ok(m, dest):
    """P704：m.pos → dest 的路线穿营地圈时，在每个被穿的圈外 r+60 码切线侧取一个绕行点，
    src→绕行点→dest 的折线不进任何圈（起点所在圈除外）、也不进湖框，就算绕得开。
    shortcut: 折线按直线采样，不查网格可走性；绕行点落在不可走处时队伍走的是实际网格路线，到近处会再查一次。"""
    src = tuple(m.pos[:2])
    dst = tuple(dest[:2])
    own = {i for i, (c, r) in enumerate(CAMP_ZONES) if dist(src, c) <= r + 30}
    L = _math.dist(src, dst)
    if L < 1:
        return False

    def seg_bad(a, b, skip_r=60):
        n = max(2, int(_math.dist(a, b) // 15))
        for k in range(n + 1):
            q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
            if _math.dist(q, src) < skip_r or _math.dist(q, dst) < skip_r:
                continue
            if T.in_wet_nogo(m.map, q):
                return True
            for i, (c, r) in enumerate(CAMP_ZONES):
                if i not in own and c not in CAMP_ROUTE_OK and dist(q, c) <= r + 30:
                    return True
        return False

    hit = [(c, r) for i, (c, r) in enumerate(CAMP_ZONES)
           if i not in own and c not in CAMP_ROUTE_OK and _math.dist(
               c, _closest_on_seg(src, dst, c)) <= r + 30]
    if not hit or len(hit) > 2:
        return not hit
    ux, uy = (dst[0] - src[0]) / L, (dst[1] - src[1]) / L
    pts = []
    for c, r in hit:
        cross = ux * (c[1] - src[1]) - uy * (c[0] - src[0])   # 圈心在路线哪一侧
        side = -1 if cross > 0 else 1                          # 绕到圈心的另一侧
        d = r + 30 + 60
        pts.append((c[0] + side * -uy * d, c[1] + side * ux * d))
    for order in ([pts] if len(pts) == 1 else [pts, pts[::-1]]):
        path = [src] + order + [dst]
        if not any(seg_bad(a, b) for a, b in zip(path, path[1:])):
            return True
    return False


def _closest_on_seg(a, b, c):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / (dx * dx + dy * dy or 1)))
    return (a[0] + dx * t, a[1] + dy * t)


def _turnin_camp_risk(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._turnin_camp_risk(*a, **k)


P633_SPOT_R = STRONG_SPOT_R   # P633：路线离 P178 出没点这么近就不去
P633_DENS_R = 80              # P633：终点周围这么远数怪。用户 2026-11-28「任务列表里为什么看不到当前聚焦的任务」：
                              # 原来 200 码，一圈面积是 80 码的 6 倍，Chef Grual（Duskwood，80 码内只有 1 只）被算出 20 只、
                              # Old Lion Statue 89 只，所有交任务都被当成怪营放弃，focus 一直是 None
P633_DENS_N = 10              # P633：≥ 这么多只 10 级以上敌对怪算怪营


def _p633_turnin_check(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p633_turnin_check(*a, **k)


def _avoid_overcap_spots(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._avoid_overcap_spots(*a, **k)


P560_R = 150             # P560：一个刷新点走不通 / 路线危险时，只停这个点周围这么大的一簇
P597_PARK_S = 7200       # P597：行程路线危险 / 反复停簇 / 死亡累计的任务停这么久（skip_focus）
P597_CHECK_S = 60        # P597：锁定行程期间复查路线的间隔
P597_DEATH_N = 2         # P597：同一任务 2 小时内累计这么多人次死亡就停任务


def _p597_deaths(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p597_deaths(*a, **k)


def _p597_park_task(m, party, qid, why):
    """P597：解除锁定行程，任务停 P597_PARK_S 秒，不再被 P385 恢复行程捡回。"""
    party.skip_focus[qid] = time.time() + P597_PARK_S
    party.focus = None
    party._trip = None
    party._trip_prog = None
    party._src_lock_v = None
    party._src_arr = None
    party._last_trip = None
    log(m.a, f"[P597] 任务 {qid}：{why}，解除锁定行程，这个任务停 {P597_PARK_S // 3600} 小时")


def _p597_trip_check(m, party, qid, name, p):
    """P597：03:39 「Shadowhide Gnoll 刷新点 100 码内有 6 个高级怪，30 分钟内不去」，03:40 同一任务又锁定行程去 Shadowhide Gnoll，
    路线穿 Redridge 湖框 / Blackrock 营，03:44 全队 5 人死。锁定行程后只要距目标 >300 码，每 P597_CHECK_S 秒复查：
    ①目标 P560_R 码内有 30 分钟不去的点；②路线穿湖框 / 营圈；③路线 150 码内有死亡点。命中返回 True（调用方 return）。"""
    try:
        if dist(m.pos, p) <= 300 or not (trip_locked(party) or (len(_src_lock(party) or ()) > 3)):
            return False
        now = time.time()
        ck = party.__dict__.setdefault("_p597_t", {})
        if now - ck.get(qid, 0) < P597_CHECK_S:
            return False
        ck[qid] = now
        why = None
        if any(t > now and dist(p, k) <= P560_R for k, t in party.bad_spots.items()):
            why = f"去 {name} {[round(v) for v in p[:2]]}：目标 {P560_R} 码内有「30 分钟内不去」的点"
        if not why:
            hz = _route_hazard(m, p)
            if hz:
                why = f"去 {name} {[round(v) for v in p[:2]]}：{hz}"
        if not why:
            # P803：Kixxle 往西的直线 / 导航路线 t=0.3–0.6 整段是 28 级区（队伍 23 级），_high_zone_guard 反复打回、P385 又恢复同一行程。
            # 出发 / 复查时沿路线每 60 码取点查 _area_level，≥ 队伍均级 +HIGH_ZONE_ABOVE 就停这个任务（P385 看 skip_focus 不再恢复）
            try:
                _pl803 = party_level(party)
                _pp803 = (_lib._nav.find_path(m.map, tuple(m.pos[:3]), tuple(p[:3])) or []) if getattr(_lib, "_nav", None) else []
                _pp803 = [tuple(q[:2]) for q in _pp803] or [tuple(m.pos[:2]), tuple(p[:2])]
                for _a803, _b803 in zip(_pp803, _pp803[1:]):
                    _n803 = max(1, int(dist(_a803, _b803) // 60))
                    for _k803 in range(_n803):
                        _q803 = (_a803[0] + (_b803[0] - _a803[0]) * _k803 / _n803, _a803[1] + (_b803[1] - _a803[1]) * _k803 / _n803)
                        if dist(_q803, m.pos) < 120 or dist(_q803, p) < 60:
                            continue
                        _lv803 = _area_level(m.map, _q803)
                        if _lv803 is not None and _lv803 >= _pl803 + HIGH_ZONE_ABOVE:
                            why = f"去 {name} {[round(v) for v in p[:2]]}：路线经 ({round(_q803[0])},{round(_q803[1])}) 是 {_lv803} 级区（队伍 {round(_pl803, 1)} 级）"
                            log_every(m.a, "p803rt", 300, f"[P803] {why}")
                            break
                    if why:
                        break
            except Exception as ex803:   # noqa: BLE001
                log_every(m.a, "p803err", 600, f"[P803] 路线等级检查出错：{repr(ex803)[:80]}")
        if not why:
            path = (_lib._nav.find_path(m.map, tuple(m.pos[:3]), tuple(p[:3])) or []) if getattr(_lib, "_nav", None) else []
            ds = _danger0.death_spots(m.map)
            n = sum(1 for d in ds if any(dist(pt, d) <= 150 for pt in path if dist(pt, m.pos) >= 120 and dist(pt, p) >= 60))
            if n >= 1:
                why = f"去 {name} {[round(v) for v in p[:2]]}：导航路线 150 码内有 {n} 个最近的死亡点"
        if why:
            _p597_park_task(m, party, qid, why)
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p597err", 600, f"[P597] 复查行程出错：{repr(ex)[:100]}")
    return False


def _p560_park_cluster(m, party, qid, name, p, pts, live_needs, secs, why):
    """P560：去某个刷新点的路上判了「危险 / 走不到」时，只停这一簇（P560_R 码内的点，secs 秒），不停整个任务。
    18:04 去 Blackrock Grunt 的路线 150 码内 3 个死亡点，P276 把 Blackrock Menace（9/10）整个任务停 90 分钟，
    圈外的 Outrunner 等其它簇、同任务别的来源怪都没机会选，全队刷无关怪。
    还有别的簇（pts 里 P560_R 码外的点）或同任务别的来源怪时返回 True（只停了这一簇，调用方别停任务）；
    一个备选都没有返回 False（调用方按原样停整个任务）。"""
    try:
        others = [q for q in pts if dist(q, p) > P560_R]
        alt_src = [k for k in live_needs if k[1] != name]
        if not others and not alt_src:
            return False
        now = time.time()
        # P597：同一任务 2 小时内停了 ≥3 次簇（07:31 起任务 91 一轮轮换簇 / 来源怪，路线都穿同一片），改停整个任务
        _pk = [t for t in party.__dict__.setdefault("_p597_parks", {}).get(qid, []) if now - t < P597_PARK_S] + [now]
        party._p597_parks[qid] = _pk
        if len(_pk) >= 3:
            _p597_park_task(m, party, qid, f"{P597_PARK_S // 3600} 小时内已停簇 {len(_pk)} 次（{why}）")
            return True
        for q in list(pts) + [p]:
            if dist(q, p) <= P560_R:
                kq = (round(q[0]), round(q[1]))
                party.bad_spots[kq] = max(party.bad_spots.get(kq, 0), now + secs)
        if not others:                                      # 这种怪的点都在这一簇里：停这种怪，换同任务别的来源
            party.__dict__.setdefault("_need_skip", {})[(qid, name)] = now + secs
        party._src_lock_v = None
        party._src_arr = None
        party._trip = None
        log_every(m.a, f"p560:{qid}:{name}:{round(p[0] / 50)},{round(p[1] / 50)}", 300,
                  f"[P560] 任务 {qid} 去 {name} {[round(v) for v in p[:2]]}：{why}，只停这一簇（{P560_R} 码内 {round(secs / 60)} 分钟），"
                  f"任务不停，改选 {len(others)} 个别簇的点" + ("" if others else f" / 同任务别的来源 {alt_src[0][1]}"))
        return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p560err", 600, f"[P560] 停一簇出错：{repr(ex)[:100]}")
        return False


CAMP_DENSITY_N = 12      # P553：刷怪点 100 码内比队伍平均等级高 ≥1 级的怪 ≥ 这么多只，算怪营
CAMP_DENSITY_R = 100


def _camp_density_n(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._camp_density_n(*a, **k)


def _avoid_death_trips(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._avoid_death_trips(*a, **k)


def _mob_min(name):
    """怪物的最低等级（classic.db creature_template.MinLevel），查不到用 mob_levels.json 的等级。
    击杀目标原来按最高等级判（Defias Trapper 12–13 级记成 13），10–11 级的 A 队被挡了一下午。"""
    global _MOB_MIN
    if _MOB_MIN is None:
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            _MOB_MIN = {}
            for n, lo in db.execute("SELECT name, MIN(MinLevel) FROM creature_template GROUP BY name"):
                _MOB_MIN[n] = lo
        except Exception:   # noqa: BLE001
            _MOB_MIN = {}
    return _MOB_MIN.get(name) or _MOB_LV.get(name) or 0


# ---------------- supervisor proposals P1 / P2 (hot-patched) ----------------
SELF_CAST_PREFIX = ("Seal of", "Blessing of", "Battle Shout", "Inner Fire", "Demon Skin", "Demon Armor",
                    "Frost Armor", "Ice Armor", "Lightning Shield", "Devotion Aura",   # P88
                    "Bloodrage", "Thunder Clap", "Slice and Dice")   # 2026-11-21 新循环里对自己放的


HEAL_ONLY_R = 45      # 这么远内在打队伍的怪才算进「团队作战」


def _priest_heal_only(self, eid):
    """牧师（队伍治疗）不输出的情况，返回原因，否则 None：
    ① 目标或任何在打队伍的怪是精英（rank 不是 normal）；② 同时有 ≥2 只怪在打队伍（团队作战）。
    牧师单刷 / 队里只有他一人时照常输出。"""
    if self.cls != "priest":
        return None
    pm = getattr(self, "_party", None)
    if not pm or len([x for x in pm.members if _alive(x)]) < 2:
        return None
    names = {x.name for x in pm.members}
    _st, seen = getattr(self, "_seen", None) or (0, {})
    if time.time() - _st > 10:                 # 视野记录太旧就不判断，照常输出
        return None
    fighting, elite = [], None
    for e in seen.values():
        if e.get("kind") != "creature" or not e.get("alive", True) or e.get("reaction") not in ("hostile", "neutral"):
            continue
        tg = e.get("target")
        tn = tg.get("name") if isinstance(tg, dict) else None
        if (e.get("distance") or 99) > HEAL_ONLY_R:
            continue
        if (e.get("elite") or e.get("rank") not in (None, "normal", "trivial")) and (tn in names or e.get("id") == eid):
            elite = e
        if tn in names:
            fighting.append(e)
    if elite:
        return f"在打精英 {elite.get('name')}（{elite.get('rank')}）"
    if len(fighting) >= 2:
        return f"{len(fighting)} 只怪在打队伍（{'、'.join(sorted({e.get('name') for e in fighting}))[:60]}）"
    return None


def _use_skill(self, eid, st):
    """P1: combo points aren't exposed by the API — reset our count on target change and when a
    finisher fails, and give failing spells a short cooldown so we don't spam them."""
    now = time.time()
    # 用户 2026-11-28「打精英的时候，牧师只治疗，不参与进攻」「包括有 2 只以上的怪和团队作战的时候，也应该如此」
    try:
        _ho = _priest_heal_only(self, eid)
    except Exception:   # noqa: BLE001
        _ho = None
    if _ho:
        log_every(self.a, "heal_only", 60, f"[治疗专注] {_ho}，牧师只治疗不输出，留蓝给治疗")
        return
    if getattr(self, "_combo_target", None) != eid:
        self._combo_target = eid
        self._combo = 0
    name, sp, cd_s = C.pick_spell(self, st, now, eid)
    # P188（P185 重开）：Linyeshfour 的 Mind Blast / Smite interrupted 60 分钟 33 条，cause 全是 unknown，多个队员同秒、同目标被打断
    # （12:05:10 Goretusk 被打死，12:05:12 Fireball 和 Smite 同秒作废）。怪 6 秒内就死，几个人同时起 1.5 秒以上的读条，
    # 目标读条中被队友打死，读条作废。怪剩血 ≤25% 且至少 2 个队友也在打时，不起读条（改普通攻击，等下一个目标）；
    # 没有队友信息时只在剩血 ≤12% 才跳过
    try:
        _ct = cast_time(name, (sp or {}).get("rank")) if name else 0
        if name and _ct >= 1.0:
            _te = self.__dict__.get("_tgt_ent") or {}
            if _te.get("id") == eid:
                _pct = (_te.get("hp") or {}).get("pct", 100)
                _pm = getattr(self, "_party", None)
                _others = len([x for x in getattr(_pm, "members", []) if x is not self and (x.st or {}).get("combat")]) if _pm else 0
                # 用户 2026-11-21「法术中断率为什么这么高」：今天 Smite 32%、Fireball 23%、Mind Blast 16%、Frostbolt 10% 的读条作废，
                # 对得上施放记录的 159 次里 158 次是目标在读条中被队友打死（138 次死在读条结束前），起读条时目标血量中位 25%，
                # 5 人队打一只普通怪只要几秒。原来 P188 只看剩血 ≤25% 且 ≥2 个队友在打，血量还是几秒前 look 的值。
                # 改成按全队 look 记下的掉血速度估「还能活几秒」（watch.ttd）：活不过这个读条 + 0.4 秒就不起读条
                try:
                    import watch as _Wt
                    _left = _Wt.ttd(eid)
                except Exception:   # noqa: BLE001
                    _left = None
                _dies = (_left is not None and _left < _ct + 0.4) or _pct <= 12 or (_left is None and _pct <= 25 and _others >= 2)
                if _dies:
                    _why = f"估计还能活 {_left:.1f} 秒" if _left is not None else f"剩血 {_pct}%、{_others} 个队友在打"
                    # 有瞬发的输出技能就放瞬发（法师 Fire Blast），否则平砍 / 等下一只
                    for _inst in ("Fire Blast",):
                        _isp = self.spell(_inst)
                        _rng = (_isp or {}).get("range") or 0
                        _d = self.__dict__.get("_tgt_dist")
                        if _isp and (not _rng or _d is None or _d <= _rng + 1) and self.cast(_inst, eid):
                            log_every(self.a, "p188_inst", 60, f"[读条] 目标 {_te.get('name')} {_why}，{name} 读不完，改放瞬发 {_inst}")
                            C.mark_cast(self, _inst, _isp, 8, eid, now)
                            return
                    log_every(self.a, "p188_skip", 60, f"[读条] 目标 {_te.get('name')} {_why}，不起 {name}（{_ct:.1f} 秒）读条，"
                                                       f"免得读到一半目标被队友打死")
                    # 用户 2026-11-21「进战延迟」：附近还有别的怪在打队友、活得过这个读条，就换过去打它，不站着等
                    try:
                        _seen = (getattr(self, "_seen", None) or (0, {}))[1]
                        _names = {x.name for x in getattr(_pm, "members", [])} if _pm else set()
                        _alt = [e2 for e2 in _seen.values() if e2.get("id") != eid and e2.get("kind") == "creature"
                                and e2.get("alive", True) and e2.get("reaction") == "hostile"
                                and ((e2.get("target") or {}).get("name") if isinstance(e2.get("target"), dict) else None) in _names
                                and (e2.get("distance") or 99) <= ((sp or {}).get("range") or 30)
                                and not T.sapped(e2["id"]) and (_pm.__dict__.get("cc", {}).get(e2["id"], 0) if _pm else 0) < now
                                and (_Wt.ttd(e2["id"]) is None or _Wt.ttd(e2["id"]) > _ct + 1)]
                        if _alt:
                            _nx = min(_alt, key=lambda e2: e2.get("distance") or 99)
                            self._switch_to = _nx["id"]
                            log_every(self.a, "p188_switch", 60, f"[读条] 换去打 {_nx.get('name')}（也在打队友，活得过 {name} 的读条）")
                    except Exception:   # noqa: BLE001
                        pass
                    if self.cls not in ("mage", "priest", "warlock"):
                        self.a.call("attack", target=eid)
                    return
    except Exception:   # noqa: BLE001
        pass
    if name:
        fails = self.__dict__.setdefault("_skill_fails", {})
        # P88：Seal / Blessing / Shout 这类对自己放的 buff，带着敌人 id 当 target 时服务器按敌人量射程
        # （01:04 距离 2.6 码仍返回「ERR out of range」，约 3 次/小时）。对自己放的不传 target
        tgt = None if name.startswith(SELF_CAST_PREFIX) else eid
        ok = self.cast(name, tgt)
        if not ok and str((self.__dict__.get("_last_cast") or ("", None))[1]).startswith("{'error': 'precheck"):
            return                                 # 预检没发出去：不算失败、不退避，下一 tick 再选
        if not ok and tgt:
            # P148：「ERR invalid target for that spell」且服务器目标=None（距离在射程内，9 条/20 小时，Frostbolt /
            # Mind Blast / Sinister Strike 都出现过）。服务器端没有选中目标，先 target 选中再重试一次，而不是
            # 直接累计 3 次失败后暂停 10 秒。
            _lc = self.__dict__.get("_last_cast") or ("", None)
            if "invalid target" in str(_lc[1]).lower():
                # P150（P148 重开）：P148 的「先 target 再重试同一目标」00:21–00:40 重试 6 次 0 次成功——服务器已不认这个
                # 实体（刚死 / 脱离视野 / guid 过期）。先 look：目标不在视野里就直接放弃它，不重试、不计 3 连败暂停，
                # 让 hunt 下一 tick 重新选目标；在视野里才走 P148 的重选。失败写一行「cast failed: … (invalid target)」，
                # 让 kpi 的 cast_fails_by_reason 能统计到（原来这类直接错误返回不进 kpi）。
                # P150 重开（第 55 轮）：30 分钟 16 条「仍失败」、「已不在视野里」0 条——目标 id 仍在 look 列表里，
                # 多半是队友刚打死、尸体还在视野里（alive=False 或 hp=0）。所以除了「不在视野里」，还要把
                # alive=False / hp.pct<=0 当作已死，同样放弃并在同一 tick 内不再重试。
                try:
                    _ents = self.look(limit=20) or []
                except Exception:   # noqa: BLE001
                    _ents = []
                _me = next((x for x in _ents if x.get("id") == eid), None)
                _gone = _me is None or (not _me.get("alive", True)) \
                    or ((_me.get("hp") or {}).get("pct", 100) or 0) <= 0
                _bad = self.__dict__.get("_p150_bad") or (None, 0)
                if not _gone and _bad[0] == eid and now < _bad[1]:
                    _gone = True            # 刚对这个目标 retarget 失败过：6 秒内不再浪费技能 tick
                if _gone:
                    log_every(self.a, "p150_gone", 60,
                              f"cast failed: {name} (invalid target)")
                    log_every(self.a, "p150_gone2", 120,
                              f"[重选目标] {name} 返回 invalid target，目标 #{eid} 已不在视野里，放弃它，下一 tick 重选")
                    cd = self.__dict__.setdefault("_cd", {})
                    cd[name] = now + 1.0
                    fails.pop(name, None)
                    return
                try:
                    self.a.call("target", target=eid)
                    ok = self.cast(name, tgt)
                    log_every(self.a, "p148_retarget", 120,
                              f"[重选目标] {name} 返回 invalid target，先 target 再重试：{'成功' if ok else '仍失败'}")
                    if not ok:
                        log_every(self.a, "p150_fail", 60, f"cast failed: {name} (invalid target)")
                        self._p150_bad = (eid, now + 6.0)       # 6 秒内这个目标直接放弃，让 hunt 重选
                        log_every(self.a, "p150_diag", 300,
                                  f"[P150诊断] {name} 重选仍失败：目标 #{eid} alive={_me.get('alive') if _me else None} "
                                  f"hp={_me.get('hp') if _me else None} 距离={_me.get('distance') if _me else None} "
                                  f"can={_me.get('can') if _me else None}")
                except Exception:   # noqa: BLE001
                    pass
        if ok:
            fails.pop(name, None)
            C.mark_cast(self, name, sp, cd_s, eid, now)
            return
        cd = self.__dict__.setdefault("_cd", {})
        cd[name] = now + 1.5                       # failed: back off briefly
        if name in ("Eviscerate", "Slice and Dice"):
            self._combo = 0                        # our combo count was wrong（P289：Slice and Dice 失败也要清零，否则 1.5 秒后又发）
        if name in C.REACTIVE:                     # Overpower 等：条件没满足被拒是常态，3 秒后再试，不算失败
            cd[name] = now + 3
            fails.pop(name, None)
            return
        if name == "Backstab":                     # 不在背后 / 不是匕首：4 秒内改用 Sinister Strike
            self._bs_fail_t = now
            fails.pop(name, None)
            return
        # P14: same skill failing again and again (e.g. rogue Sinister Strike code 26) → pause it
        # 10 s and log the context once so the cause can be checked (main hand / power / range).
        fails[name] = fails.get(name, 0) + 1
        if fails[name] >= 3:
            fails[name] = 0
            cd[name] = now + 10
            try:
                eq = self.a.call("equipment") or {}
                slots = eq.get("slots", {}) if isinstance(eq, dict) else {}
                mh = next((v.get("name") or v.get("id") for k, v in slots.items()
                           if "main" in str(k).lower() and isinstance(v, dict)), None)
                e = next((x for x in self.look(limit=10) if x["id"] == eid), {})
                pw = st.get("power") or {}
                last = self.__dict__.get("_skill_fail_log", 0)
                if now - last > 120:
                    self._skill_fail_log = now
                    lc = self.__dict__.get("_last_cast") or ("", None)
                    why = str(lc[1])[:80] if lc[0] == name else "?"
                    log(self.a, f"[施法失败] {name} 连续 3 次失败，暂停 10 秒；主手={mh} "
                                f"{pw.get('type')}={pw.get('cur', pw.get('pct'))} 距离={e.get('distance')} "
                                f"返回={why} 移动={bool(st.get('moving'))} 目标={e.get('name')}#{eid} "
                                f"服务器目标={(st.get('target') or {}).get('id') if isinstance(st.get('target'), dict) else st.get('target')}")
            except Exception:   # noqa: BLE001
                pass
    if self.cls not in C.MELEE_CLASSES:
        # 用户 2026-11-20「法师施法前摇时被中断」：没选出技能时每秒都发一次 attack（近战平砍），法师读条 / 引导
        # Arcane Missiles 期间也发，attack 会打断施法（6 小时 77 次 interrupted，读条后紧跟 attack 的 Arcane Missiles 188 次、
        # Frostbolt 151 次）。法系读条中不发；有蓝时也不平砍（站在原地等下一个技能）
        pw = st.get("power") or {}
        if getattr(self, "_cast_busy", 0) > now or (pw.get("type") == "mana" and (pw.get("pct") or 0) > 10):
            return
    # 用户 2026-11-21「加快出手」：战斗循环变快后，近战每轮都发一次 attack（≈0.2 秒）会挤掉出技能的时间。
    # 自动攻击开着就一直在砍，同一目标 2.5 秒内不重复发；换目标立刻发
    _la = self.__dict__.get("_last_attack") or (None, 0)
    if _la[0] == eid and now - _la[1] < 2.5:
        return
    self._last_attack = (eid, now)
    self.a.call("attack", target=eid)


_M._use_skill = _use_skill


if not hasattr(_actions.Member, "_raw_events"):
    _actions.Member._raw_events = _actions.Member.events

STUCK_MOUNT_N = 5          # P124：120 秒内 code 57 次数达到这个数就判为骑乘状态卡住
STUCK_MOUNT_WIN = 120
STUCK_MOUNT_CD = 600       # 两次重进世界至少隔 10 分钟


def _stuck_mount_check(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._stuck_mount_check(*a, **k)



P739_PROBE_SPELLS = ("Inner Fire", "Power Word: Fortitude", "Frost Armor", "Demon Skin", "Seal of Righteousness",
                     "Blessing of Might", "Battle Shout", "Mark of the Wild", "Arcane Intellect", "Stealth")


def _p739_flight_fail(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p739_flight_fail(*a, **k)


def _events_watch(self):
    """P14: the server reports failed casts as events ("cast failed: Sinister Strike (code 26)"),
    while the cast call itself returned OK. Count them; 3 in a row → pause that skill 10 s and log
    the context (main hand, power) once every 2 min so the code's meaning can be checked."""
    evs = self._raw_events()
    # P189：一次轮询里同一技能 ≥3 条 interrupted 是战斗期间攒下的旧事件一起补发（12:38:37 Heroic Strike 6 条，
    # 紧跟在击杀、拾取之后），不是现在读条被打断；读条诊断只会把它们配到无关的读条记录上，所以整批跳过诊断
    _intr = {}
    for e in evs:
        if isinstance(e, str) and e.startswith("cast failed: ") and e.endswith("(interrupted)"):
            _k = e[len("cast failed: "):-len(" (interrupted)")]
            _intr[_k] = _intr.get(_k, 0) + 1
    for e in evs:
        if isinstance(e, str) and e.startswith("cast failed: "):
            try:
                _gate.on_event(self, e)          # 预检的状态：缺材料 / 被控 / 坐骑 / 冷却
            except Exception:   # noqa: BLE001
                pass
        if isinstance(e, str) and e.startswith("cast failed: ") and e.endswith("(interrupted)"):
            if _intr.get(e[len("cast failed: "):-len(" (interrupted)")], 0) >= 3:
                continue
            try:
                _cdiag.on_interrupted(self, e[len("cast failed: "):-len(" (interrupted)")], time.time(), log)
            except Exception as ex:   # noqa: BLE001
                log(self.a, f"[读条诊断] 出错：{repr(ex)[:80]}")
            continue
        if not (isinstance(e, str) and e.startswith("cast failed: ") and "(code " in e):
            continue
        sk = e[len("cast failed: "):].split(" (code ")[0]
        if "(code 57 " in e:
            _stuck_mount_check(self)
        # api 0.0.1.001895 起 code 26 会直接说明原因，如 "main-hand weapon is broken (0 durability - repair it)"
        if "broken" in e or "0 durability" in e:
            if not getattr(self, "_repair_now", False):
                log(self.a, "主手武器坏了（耐久 0），需要尽快修理")
            self._repair_now = True
        # cast 调用当时返回了成功，所以那一下已经被算成了一个连击点；服务器事后说失败了，就把它扣回来，
        # 免得攒到"5 点"去放 Eviscerate 结果 code 70（没有连击点）
        if sk in ("Sinister Strike", "Backstab"):
            self._combo = max(0, self.__dict__.get("_combo", 0) - 1)
            if sk == "Backstab":
                self._bs_fail_t = time.time()
        elif sk in ("Eviscerate", "Slice and Dice"):
            self._combo = 0
        fails = self.__dict__.setdefault("_skill_fails", {})
        fails[sk] = fails.get(sk, 0) + 1
        # P658：code 141（被机制拒绝）失败 1 次就拦 10 秒，其它失败码仍 3 次
        if fails[sk] < (1 if "(code 141 " in e else 3):
            continue
        fails[sk] = 0
        self.__dict__.setdefault("_cd", {})[sk] = time.time() + 10
        # 第 20 轮小问题：23:19:05 牧师 Lesser Heal code 141 一秒 22 次。_cd 只有 _use_skill 的选技能看，
        # tactics 治疗和 rest 自疗直接走 cast，不受它管。另记一张表，_cast_wait 里统一拦 10 秒
        self.__dict__.setdefault("_evt_block", {})[sk] = time.time() + 10
        if time.time() - self.__dict__.get("_skill_fail_log", 0) < 120:
            continue
        self._skill_fail_log = time.time()
        try:
            eq = self.a.call("equipment") or {}
            slots = eq.get("slots", {}) if isinstance(eq, dict) else {}
            mh = next((v.get("name") or v.get("id") for k, v in slots.items()
                       if "main" in str(k).lower() and isinstance(v, dict)), None)
            pw = self.st.get("power") or {}
            log(self.a, f"[施法失败] {e[13:70]} 反复出现，暂停 10 秒；主手={mh} "
                        f"{pw.get('type')}={pw.get('cur', pw.get('pct'))} 装备槽={list(slots)[:8]}")
        except Exception:   # noqa: BLE001
            pass
    return evs


_actions.Member.events = _events_watch

def post_res_recover(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.post_res_recover(*a, **k)



# ---------------- casts with a cast time: don't interrupt ourselves (hot-patched) ----------------
# The cast API returns at once; the fight loop used to re-cast / move ~1 s later and cancel the
# spell ("Fireball (interrupted)"). After a successful cast we now wait out the cast time.
CAST_TIME = {   # spell → {rank number: seconds}; missing rank → last listed value
    "Fireball": {1: 1.5, 2: 2.0, 3: 2.5, 4: 3.0}, "Frostbolt": {1: 1.5, 2: 1.8, 3: 2.2, 4: 2.5},
    "Smite": {1: 1.5, 2: 2.0, 3: 2.5}, "Lesser Heal": {1: 1.5, 2: 2.0, 3: 2.5}, "Heal": {1: 3.0},
    "Greater Heal": {1: 3.0}, "Flash Heal": {1: 1.5}, "Mind Blast": {1: 1.5}, "Holy Light": {1: 2.5},
    "Polymorph": {1: 1.5}, "Arcane Missiles": {1: 3.0, 2: 4.0, 3: 5.0}, "Conjure Water": {1: 3.0},
    "Conjure Food": {1: 3.0}, "Shadow Bolt": {1: 1.7, 2: 2.2, 3: 2.8, 4: 3.0}, "Resurrection": {1: 10.0},
    "Redemption": {1: 10.0}, "Healing Wave": {1: 1.5, 2: 2.0, 3: 2.5, 4: 3.0}, "Lightning Bolt": {1: 1.5, 2: 2.0, 3: 2.5},
}


def cast_time(name, rank):
    t = CAST_TIME.get(name)
    if not t:
        return 0
    try:
        r = int(str(rank or "1").split()[-1])
    except ValueError:
        r = 1
    return t.get(r) or t[max(t)]


if not hasattr(_actions.Member, "_raw_cast"):
    _actions.Member._raw_cast = _actions.Member.cast


_HEAL_WAIT_GCD = {"Renew", "Lesser Heal", "Heal", "Greater Heal", "Flash Heal", "Power Word: Shield",
                  "Holy Light", "Flash of Light", "Healing Touch", "Rejuvenation", "Regrowth",
                  "Healing Wave", "Lesser Healing Wave"}


def _cast_wait(self, name, target=None):
    if self.__dict__.get("_evt_block", {}).get(name, 0) > time.time():
        return False
    try:                                         # 2026-11-21：条件明显不满足就不发（不白白失败）
        why = _gate.check(self, name, target)
    except Exception:   # noqa: BLE001
        why = None
    if why == "公共冷却" and name in _HEAL_WAIT_GCD:
        # 第 60 轮：治疗被公共冷却挡回后没人补发，06:12:49 / 06:31:51 / 06:59:18 三次，最后一次牧师 74% 掉到
        # 53% 的 12 秒内没有治疗就死了。治疗法术遇到 GCD 就等它转好（≤1.6 秒）再发
        left = self.__dict__.get("_gcd_until", 0) - time.time()
        if 0 < left <= 1.6:
            time.sleep(left + 0.05)
            try:
                why = _gate.check(self, name, target)
            except Exception:   # noqa: BLE001
                why = None
    if why:
        self._last_cast = (name, {"error": f"precheck: {why}"})
        _gate.skipped(self, name, why)
        return False
    if target:
        # 用户 2026-11-21「太远的目标要先靠近再释放技能」：目标在法术射程外先走近（watch.approach），走不近就不发
        try:
            if not _watch.approach(self, name, target):
                self._last_cast = (name, {"error": "precheck: 走不近目标"})
                _gate.skipped(self, name, "走不近目标")
                return False
        except Exception as ex:   # noqa: BLE001
            log_every(self.a, "approach_err", 600, f"[观察] 走近判断出错：{repr(ex)[:80]}")
    ok = self._raw_cast(name, target)
    if ok:
        try:                                     # P362：_cast_stats 挂在 _M.cast 上，被本函数覆盖后治疗统计一直是 0，改在这里记
            if name in (C.HEALS.get(self.cls) or []) and name != "Power Word: Shield":
                _tg = self
                if target is not None:
                    for _y in _all_members():
                        if str(target) in (_y.name, str(_y.st.get("guid")), str(_y.st.get("id"))):
                            _tg = _y
                            break
                    else:                    # P389：party 接口的 id 和 st 的 guid 对不上，按 heal_party 记下的目标名找
                        _hn = getattr(self, "_last_heal_target", None)
                        _tg = next((_y for _y in _all_members() if _y.name == _hn), self)
                _sp = self.spell(name) or {}
                _stats.record_heal(self, name, _sp.get("id"), _tg.name, _tg.cls, _tg.level, _tg.st.get("hp_pct"))
        except Exception:   # noqa: BLE001
            pass
        try:
            _gate.on_success(self, name)
        except Exception:   # noqa: BLE001
            pass
        s = self.spell(name) or {}
        ct = cast_time(name, s.get("rank"))
        if ct:
            self._cast_busy = time.time() + ct + 0.08  # 队长那边 start_follow 看到就不给他开跟随
            try:                                 # 读条期间拍快照，供「读条被打断」诊断（castdiag）
                _cdiag.cast_and_watch(self, name, ct, target)
            except Exception:   # noqa: BLE001
                time.sleep(max(0.0, self._cast_busy - time.time()))
    return ok


# ---------------- 施法诊断（castdiag.py）：记录每个角色的动作调用和发起线程 ----------------
import castgate as _gate  # noqa: E402
_il.reload(_gate)
import watch as _watch  # noqa: E402
_il.reload(_watch)
try:                                     # watch 单独改了也要热更新（同 P40 的做法）
    _hww = getattr(hot, "_hot", None)
    if _hww is not None:
        for _wm in (_watch, _gate):
            if _wm.__name__ not in _hww.mtime:
                _hww.mods.append(_wm)
                _hww.version[_wm.__name__] = 1
                _hww.log(f"[hot] 开始监视 {_wm.__name__}")
            _hww.mtime[_wm.__name__] = _hww._mt(_wm)
except Exception:   # noqa: BLE001
    pass
if not hasattr(_actions.Member, "_raw_look"):
    _actions.Member._raw_look = _actions.Member.look


def _look_seen(self, **kw):
    """look 的结果记一份给 watch（施法前算目标距离）。"""
    ents = _actions.Member._raw_look(self, **kw)
    try:
        _watch.remember(self, ents)
    except Exception:   # noqa: BLE001
        pass
    return ents


_actions.Member.look = _look_seen
import castdiag as _cdiag  # noqa: E402
_il.reload(_cdiag)
import mcp as _mcp_d  # noqa: E402
# 每次热更新都指向本模块最新的 _counted_call。原来用 hasattr 只在第一次加载时取一次，之后 _counted_call 的改动
# （台账、Decider、实时动作）热更新后都不生效，要重启才行
_mcp_d.Agent._call_nodiag = _counted_call


def _call_diag(self, tool, **args):
    if tool == "events":
        # 用户 2026-11-21「为什么法术中断率这么高」：服务器每次读条被打断都连发两条一模一样的
        # 「cast failed: X (interrupted)」（今天 run.log 里 652 组成对），看板的施法失败统计和读条诊断都按两次算，
        # 第二条还会被诊断配到更早的一次读条上。相邻的重复 interrupted 只留一条
        r = _mcp_d.Agent._call_nodiag(self, "events", **args)
        try:
            evs = r.get("events") if isinstance(r, dict) else None
            if isinstance(evs, list):
                out = []
                for e in evs:
                    if out and e == out[-1] and isinstance(e, str) and e.endswith("(interrupted)"):
                        continue
                    out.append(e)
                r["events"] = out
        except Exception:   # noqa: BLE001
            pass
        return r
    if tool == "equip" and not args.get("slot"):
        # api 001925：equip 能带 slot。盗贼双持：单手武器不比主手好、但比副手好时放进副手（各处 equip 调用都经过这里）
        try:
            import items as _Ie
            _mm = next((y for y in _all_members() if y.a is self), None)
            if _mm is not None and _mm.cls in _Ie.DUAL_WIELD:
                _inf = _Ie.info(self, args.get("item"))
                _eq = _mcp_d.Agent._call_nodiag(self, "equipment")
                _s = _Ie.equip_slot(self, _mm.cls, _eq if isinstance(_eq, dict) else {}, _inf or {})
                if _s:
                    args["slot"] = _s
                    log_every(self, f"eqslot:{args.get('item')}", 600,
                              f"[装备] {(_inf or {}).get('name') or args.get('item')} 放进副手（双持，api 001925）")
        except Exception:   # noqa: BLE001
            pass
    if tool == "follow":
        # 用户 2026-11-20：飞行中（坐狮鹫）不许开跟随。服务器的 MoveFollow 会顶掉飞行路线，角色骑着狮鹫
        # 在地上走、下不来坐骑（P124 的 code 57 NOT_MOUNTED 就是这么来的），只能重进世界恢复。
        # 所有 follow（brain 的三处、角色 agent 改的 roles/*.py）都走这里；服务器 api 001922 起也会拒绝
        try:
            st = _mcp_d.Agent._call_nodiag(self, "status")
            if isinstance(st, dict) and st.get("flying"):
                return {"error": "blocked: 正在飞行，落地前不开跟随"}
        except Exception:   # noqa: BLE001
            pass
    if tool == "cast":
        # P183：同一线程上一条读条法术还没读完又发新的 cast 会打断自己。最多等 3 秒让它读完
        # P185：P183 上线后 Linyeshfour 仍有 self_cast 打断。原因：cast_and_watch 已经把读条睡完（ct+0.08），
        # 这里 _left 已经 ≤0，等待从不触发；而服务器实际读完比本地估的晚 0.1–0.3 秒（cast_diag.jsonl 13 条 self_cast，
        # 下一条 cast 都比 ct 晚 0.1–0.3 秒），这时发 Renew / Fire Blast 这类瞬发会顶掉还在读的法术。
        # 所以：新法术是瞬发（没记过读条的法术 id）时，在上一条读条结束后再多留 0.45 秒；读条法术接读条法术不加（保持出手节奏）
        try:
            _thr = threading.current_thread().name
            _hard = self.__dict__.get("_hard_ids") or ()
            _sid = args.get("spell")
            _left = getattr(self, "_cast_until", 0) - time.time()
            _margin = 0.45 if (_sid is not None and _sid not in _hard) else 0.0
            _left += _margin
            if 0 < _left <= 3.5:
                log_every(self, "p183wait", 60, f"[P183] 上一条法术还在读条（剩 {_left:.1f} 秒），等读完再发下一条，不自己打断"
                                                f"{'（P185 瞬发法术多留 0.45 秒）' if _margin else ''}")
                time.sleep(_left)
        except Exception:   # noqa: BLE001
            pass
    try:
        _cdiag.note_call(self, tool, args)
    except Exception:   # noqa: BLE001
        pass
    return _mcp_d.Agent._call_nodiag(self, tool, **args)


_mcp_d.Agent.call = _call_diag


_actions.Member.cast = _cast_wait


# ---------------- leader moves: followers start /follow first, then the leader walks (hot-patched) ----
def start_follow(party):
    """Before the leader sets off (after a fight / between steps): every nearby, idle follower
    starts server-side follow, so the party moves as one instead of chasing the leader later."""
    if party.hold:
        return                                       # group action: members walk on their own
    L = party.leader
    if (L.st.get("life") or {}).get("state") != "alive":
        return                                        # 第 62 轮：队长倒地 / 跑尸时他的 goto 不带队员跟随（会打断队员读条）
    lp = L.st.get("pos")
    started = []
    for f in party.followers:
        if getattr(f, "_following", False) and time.time() - getattr(f, "_follow_t", 0) < 20:
            continue
        st = f.st
        if (st.get("life") or {}).get("state") != "alive" or \
                any((a.get("distance") or 99) <= 40 for a in st.get("attacker_details") or []):
            continue
        if getattr(f, "_fighting", False) or getattr(f, "_cast_busy", 0) > time.time():
            continue                                  # 正在打怪 / 读条：开跟随会把人拖走，读条被打断
        fp = st.get("pos")
        if not (lp and fp) or dist((fp["x"], fp["y"]), (lp["x"], lp["y"])) > 45:
            continue                                  # too far: its own catch-up route handles it
        lid = next((e["id"] for e in f.look(limit=40) if e["name"] == L.name), None)
        if lid:
            f.a.call("follow", target=lid)
            f._following, f._follow_t = True, time.time()
            started.append(f.name)
    if started:
        time.sleep(0.6)                               # let the follow take hold before we walk


_PARTY_OF_LEADER = globals().get("_PARTY_OF_LEADER", {})   # 热更新时保留（run_member 只在启动时登记一次）


MATE_ASSIST_R = 45       # 赶路时身边这么近的队友在被打就停下协助


def _mate_fight(a, p):
    """lib._walk 每 1.2 秒问一次：走路的这个人身边 MATE_ASSIST_R 码内有没有队友正在被（不是高级 / 稀有的）怪打。
    只看各人线程已经读到的缓存状态，不额外调接口。"""
    try:
        me = party = None
        for pt in _PARTY_OF_LEADER.values():
            for x in pt.members:
                if x.a is a:
                    me, party = x, pt
        if me is None or me.st.get("swimming") or res_sick_left(me) > 0:
            return False
        # P168(c)：08:38 Linyeshthree 释放灵魂后仍写「停下来协助」；整队在 Murloc 营地 3 分钟 8 死。
        # 鬼魂 / 阵亡的人不协助；身边已有 ≥2 人 hp<50%（或有人倒地）、或围攻的敌人合计 ≥5 只时也不协助（去协助只是多送一个）
        if not _alive(me):
            return False
        # P960 重开：冲入口中赶路不停下协助队友（_dash_until 原来没人读，21:26 四个人被 P569 协助例外拖停 27 秒）
        try:
            _ep960 = _p960_dash_ep(party)
            if _ep960 and dist(p, _ep960) <= P960_DASH_FAR and getattr(me.a, "_dash_until", 0) > time.time() - 30:
                log_every(me.a, "p960_noassist", 20, "[P960] 冲入口中，赶路不停下协助队友")
                return False
        except Exception:   # noqa: BLE001
            pass
        # P199：16:27:30 [P190] 喊撤后战士撤退途中 3 次「赶路时看到身边的队友在战斗，停下来协助」被打断，
        # 撤退点没走到（离 81 码），13 秒后死亡。撤退中（队长喊撤后 15 秒内，party._retreat 未过期）不协助
        _rt199 = getattr(party, "_retreat", None)
        if _rt199 and time.time() < _rt199[0]:
            log_every(me.a, "p199_noassist", 20, "[P199] 撤退中，不停下协助队友，先撤到撤退点")
            return False
        # P662：01:51:17 a5 P515 判打不过撤退（_no_attack_until 已设），同秒 [P569][P341] 仍「停下协助」被盖掉撤退，01:51:52 死。
        # 自己的撤退令（_no_attack_until / _retreat_goal 未走到）有效时同样不协助（P657 retreat_active，同 P623 路径的出口）
        try:
            import watch as _W662
            if _W662.retreat_active(me):
                log_every(me.a, "p662_noassist", 20, "[P662] 自己的撤退令有效，赶路不停下协助队友（含 P569 / P341 例外）")
                return False
            if _W662.party_retreat_active(me, party):      # P904：18:20:44 a5 赶路停下协助，队长喊的撤不算自己的撤退令
                log_every(me.a, "p904_noassist", 20, "[P904] 队长喊的全队撤退令有效，赶路不停下协助队友（含 P569 / P341 例外）")
                return False
        except Exception:   # noqa: BLE001
            pass
        # P314：自己在营地危险区内且 30 分钟内这一带已有人死过：不停下协助（怪少也不协助），先走出方框
        try:
            _h314 = _camp_hot(0, (p[0], p[1]))
        except Exception:   # noqa: BLE001
            _h314 = 0
        # P947：死亡矿井入口营（Moonbrook）里全队挤在营里，「先走出方框」没人真走出去，反而把正在打的队友丢下
        # （14:36–14:43 反复刷、14:35:40 牧师落单死）。队伍最低 <27 级、入口 400 码内、被打的队友就在 40 码内时不拦协助
        # （后面 P168 的倒地 / 围攻 ≥5 只护栏照旧生效）；≥27 级或离入口 >400 码即解除
        try:
            if _h314 and me.map == 0 and dist(p, (-11208.7, 1673.5)) <= 400 and _min_lvl(party) < 27:
                _near947 = [x for x in party.members if x is not me and x.st.get("combat") and x.st.get("pos")
                            and (x.st.get("life") or {}).get("state", "alive") == "alive"
                            and dist(p, (x.st["pos"]["x"], x.st["pos"]["y"])) <= 40]
                if _near947:
                    log_every(me.a, "p947assist", 30, f"[P947] 入口营内，{_near947[0].name} 在 40 码内被打，不按 P314 丢下队友，照常协助判断")
                    _h314 = 0
        except Exception:   # noqa: BLE001
            pass
        try:      # P948：入口营清路（_p948_stay）时 P314「先走出方框」关闭，队员改向坦克靠拢（follower_tick 包装），不丢下被打的队友
            if _h314 and _p948_stay_on(party) and _p948_scope(me, party):
                _h314 = 0
        except Exception:   # noqa: BLE001
            pass
        if _h314 and not _p557_mate_pinned(me, party):   # P557：队友被打且全队打得过时，营地危险区不拦协助
            log_every(me.a, "p314_noassist", 30, f"[P314] 在营地危险区内（30 分钟内已死 {_h314} 人次），不停下协助，先走出方框")
            return False
        _hurt = [x for x in party.members if x is not me and
                 ((x.st.get("life") or {}).get("state", "alive") != "alive"
                  or (x.st.get("combat") and (x.st.get("hp_pct") or 100) < 50))]
        _foes = {att.get("id") for x in party.members if x is not me for att in (x.st.get("attacker_details") or [])
                 if (att.get("distance") or 99) <= 30}
        # P176(a)：09:42 一只 19 级 Dust Devil 追打落单的法师，「2 人倒地 + 怪 1 只」就判不协助，队友放着不管。
        # 倒地 / 低血 ≥2 人要配合围攻的怪 ≥3 只才不协助；怪 1–2 只时（能打得过的）照常协助
        if (len(_hurt) >= 2 and len(_foes) >= 3) or len(_foes) >= 5:
            log_every(me.a, "p168_noassist", 30,
                      f"[P168] 不协助：{len(_hurt)} 人倒地 / 低血、围攻的怪 {len(_foes)} 只，不再把自己送进去")
            return False
        for x in party.members:
            if x is me or not x.st.get("combat"):
                continue
            xp = x.st.get("pos") or {}
            if not xp or _math.dist((xp.get("x", 0), xp.get("y", 0)), p[:2]) > MATE_ASSIST_R:
                continue
            for att in x.st.get("attacker_details") or []:
                if (att.get("distance") or 99) <= 30 and not T.is_bad(att.get("id")) and not _strong_mob(party, att):
                    # P341：14:04–14:13 赶路中对 lv5–6 灰怪（队伍最低 16 级）仍停下协助 3 次。怪等级 ≤ 队伍最低 −5 且没人血量 <60% 时
                    # 不停步：灰怪没有经验、队友自己打得过
                    _lv341, _mn341 = att.get("level"), _min_lvl(party)
                    # P569：19:12 Linyeshfive 被 2 只 lv14 Murloc 围到死（11 秒 100→0）仍「不停下协助」。
                    # 队友被 ≥2 只怪打（或全队打得过的队友被拖住，同 P557）时例外，照常协助
                    try:
                        _n569 = len({d.get("id") for d in x.st.get("attacker_details") or [] if (d.get("distance") or 99) <= 30})
                        _pin569 = _n569 >= 2   # 不接 _p557_mate_pinned：它在「打得过」时恒为 True，会让 P341 对单只灰怪也失效
                    except Exception:   # noqa: BLE001
                        _n569, _pin569 = 0, False
                    if _pin569:
                        log_every(me.a, "p569_341", 30, f"[P569] [P341] {x.name} 被 {_n569} 只怪打 / 被拖住，不按灰怪跳过，停下协助")
                    elif _lv341 and _mn341 and _lv341 <= _mn341 - 5 and not any(
                            (y.st.get("hp_pct") or 100) < 60 for y in party.members if y.st.get("combat")):
                        log_every(me.a, "p341_noassist", 30, f"[P341] 赶路中 lv{_lv341} 灰怪在打队友，不停下协助")
                        continue
                    return True
    except Exception:   # noqa: BLE001
        return False
    return False


_lib.MATE_FIGHT = _mate_fight
_lib.MEMBER_OF = lambda a: _lw_member(a)   # P702：lib.pos 把新读到的位置写回 Member.st（_lw_member 在文件后面定义，调用时才解析）
_lib_goto = goto


def goto(a, *args, **kw):  # noqa: F811 — leader walks: followers first
    p = _PARTY_OF_LEADER.get(a.n)
    if p is not None and p.leader.a is a:
        try:
            start_follow(p)
        except Exception:   # noqa: BLE001
            pass
    # P608：调用点传 2 元组（x, y）时用当前 z 补上，记一行警告，不抛 TypeError（P602 改点后曾让队长 tick 连报 68 次）
    try:
        if len(args) == 2 and "z" not in kw:
            args = (*args, _lib.pos(a)[2])
            log_every(a, "p608goto", 300, f"[P608] goto 目标缺 z，用当前 z={round(args[2], 1)} 补上")
    except Exception:   # noqa: BLE001
        pass
    return _lib_goto(a, *args, **kw)


# 热更新后让运行中的小队用上新的 Party 方法（at_npc / save 等）：实例原来还挂在旧类上，
# 只有进程重启才换。run.py 是 __main__，小队列表在它的 parties 里
import sys as _sys  # noqa: E402
for _p in getattr(_sys.modules.get("__main__"), "parties", None) or []:
    if type(_p).__name__ == "Party" and type(_p) is not Party:
        try:
            _p.__class__ = Party
        except TypeError:
            pass


# ---------------- 装备去向：自己/队友/另一队能穿的先穿，都穿不了才分解（2026-11-19） ----------------
# 用户规则：能装备的优先装备；自己不能装备的，看队友（同队当面交易、另一队顺路寄）；都不能才交给附魔师分解。
# 附魔只给高价值装备上，附魔属性要符合穿戴者职业需要。高价值：低等级时绿装就是，等级高了只有蓝装及以上才是。
ENCHANTER = MAT.ROUTES["enchant"]["A"]
DISENCHANT_SPELL = 13262
# 原来 MCP 的 cast 只能指定单位，分解和附魔都做不了。api 0.0.1.001920 起 cast 可以带 item / item_slot
# （对自己背包里或身上的物品施法），2026-11-21 打开
ITEM_SPELL_API = True
BLUE_FROM_LEVEL = 30     # 到这个等级后绿装不再算高价值，只有蓝装及以上才值得附魔、才值得专门保留
HV_ILVL_GAP = 5          # 物品等级比穿戴者等级低这么多以上，很快会被换掉，也不算高价值


def high_value(inf, level):
    """装备对当前等级是否算高价值：<30 级绿装及以上，≥30 级蓝装及以上；且物品等级不能落后太多。"""
    q = inf.get("quality_id") or 0
    need = 3 if level >= BLUE_FROM_LEVEL else 2
    return q >= need and (inf.get("item_level") or 0) >= level - HV_ILVL_GAP


def _all_members():
    return [y for p in _PARTY_OF_LEADER.values() for y in p.members]


def _gear_gain(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._gear_gain(*a, **k)


def _mailbox(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._mailbox(*a, **k)


def _mail_item(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._mail_item(*a, **k)


# 小问题（第 30 轮）：清包不卖留给另一队的装备（actions 不在热更新列表，这里包一层 junk_ids）
if not hasattr(_actions.Member, "_raw_junk_ids"):
    _actions.Member._raw_junk_ids = _actions.Member.junk_ids


def _junk_ids_keep_reserved(self, keep_ids=()):
    import items as I
    _mo = mail_out_ids(self.name)                    # 2026-11-25：要寄给 Linainverse 的物品清包不卖
    out = [i for i in _actions.Member._raw_junk_ids(self, keep_ids) if not I.reserved(i) and i not in _mo]
    # 用户 2026-11-26「查盗贼的武器」：盗贼背着 3 把 Pellet Rifle、2 把 Compact Shotgun、2 把 Sergeant's Warhammer——
    # 他没有 Guns / Maces 熟练度，装备时服务器拒绝（_CANT_WEAR 记下了），但 junk_ids 仍按「对他是升级」留着不卖，
    # 分配也一直写「自己装备」。穿不上的装备：没有队友能穿就当垃圾卖（白装 / 绿装都卖；蓝装及以上留着）
    try:
        _w = I.is_equipment
        for it in self.bag_items().get("items", []):
            iid = it["id"]
            if iid in out or iid in _mo or I.reserved(iid) or (self.name, iid) not in _CANT_WEAR:
                continue
            inf = I.info(self.a, iid) or {}
            if not _w(inf) or (inf.get("quality_id") or 0) >= 3:
                continue
            if any(y is not self and _mate_can_wear(y, inf) for y in _all_members()):
                continue                              # 有队友穿得上：留给分配
            out.append(iid)
    except Exception:   # noqa: BLE001
        pass
    return out


def _mate_can_wear(y, inf):
    """队友 y 能穿 inf 且对他是升级（不在他的穿不上名单里）。"""
    import items as I
    if (y.name, inf.get("id")) in _CANT_WEAR:
        return False
    try:
        return I.upgrade_value(y.a, y.cls, y.level, y.a.call("equipment"), inf) > 0
    except Exception:   # noqa: BLE001
        return False


_actions.Member.junk_ids = _junk_ids_keep_reserved


_DE_COOLDOWN = globals().get("_DE_COOLDOWN") or {}   # P310：(角色, 物品 id) → 到期时间，交易没交出去的物品暂不再交


def _still_in_bag(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._still_in_bag(*a, **k)


def _gear_member(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._gear_member(*a, **k)


def _flush_de_queue(party):
    """at_npc 办完事后：把排队的「两队都穿不了」的装备逐个人交给附魔师（锁已在队长手里，直接 _trade），再让他分解。"""
    q = party.__dict__.pop("_de_queue", [])
    ench = next((y for y in party.members if y.name == ENCHANTER), None)
    if not q or ench is None:
        return
    by = {}
    for x, iid, name in q:
        by.setdefault(x.name, (x, []))[1].append((iid, name))
    for x, items in by.values():
        ok = _actions._trade(x, ench, [i for i, _ in items][:6])
        for iid, nm in items[:6]:
            if ok and _still_in_bag(x, iid):
                _DE_COOLDOWN[(x.name, iid)] = time.time() + 1800
                log(x.a, f"[P310] {nm} 交易后还在包里（已绑定），30 分钟内不再交给附魔师")
        log(x.a, f"[装备] {'、'.join(n for _, n in items[:6])} 两队都穿不了，交给附魔师 {ench.name} 分解："
                 f"{'成功' if ok else '失败'}")
    _disenchant_pending(ench, {})


def _disenchant_pending(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._disenchant_pending(*a, **k)


DE_RETRY_S = 1800      # api 001925 起服务器修好了分解；失败后 30 分钟再试（原来按服务器 bug 退避 6 小时）


# 附魔效果 → 需要的属性；穿戴者职业的 WANTS 里有才上（Health/Stamina 人人都要）
_ENCH_STAT = {"Health": "sta", "Stamina": "sta", "Mana": "int", "Intellect": "int", "Spirit": "spi",
              "Strength": "str", "Agility": "agi", "Deflect": "def", "Defense": "def", "Absorption": "any",
              "Protection": "any", "Beastslayer": "melee", "Striking": "melee", "Impact": "melee"}
_ENCH_SLOT = {"Bracer": ["wrists"], "Chest": ["chest"], "Cloak": ["back"], "Boots": ["feet"],
              "Gloves": ["hands"], "Shield": ["off_hand"], "2H Weapon": ["main_hand"], "Weapon": ["main_hand"]}
_TANKS = {"warrior", "paladin"}
_MELEE = {"warrior", "paladin", "rogue"}


def enchant_fits(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.enchant_fits(*a, **k)


def enchant_plan(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.enchant_plan(*a, **k)


def _ench_noreagent(x, spell, r):
    """P742：缺材料（code 92）的附魔 60 分钟内不再试，日志写缺哪种材料。返回是否命中 code 92。"""
    if "code 92" not in str(r) and "missing reagents" not in str(r):
        return False
    x.__dict__.setdefault("_ench_notool", {})[spell] = time.time() + 3600
    try:
        sid = (x.spell(spell) or {}).get("id")
        mats = P._recipe_mats(sid)[0] or []
        have = {}
        for i in x.bag_items().get("items", []):
            have[i["id"]] = have.get(i["id"], 0) + (i.get("count") or 1)
        import sqlite3
        db = sqlite3.connect(f"file:{_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'data', 'classic.db')}?mode=ro", uri=True)
        lack = []
        for it, c in mats:
            if have.get(it, 0) < c:
                row = db.execute("SELECT name FROM item_template WHERE entry = ?", (it,)).fetchone()
                lack.append(f"{row[0] if row else it} {have.get(it, 0)}/{c}")
        log_every(x.a, "ench_p742_" + spell, 600, f"[P742] {spell} 缺材料（code 92）：{'、'.join(lack) or '查不到材料表'}；60 分钟内不再试")
    except Exception as ex:   # noqa: BLE001
        log_every(x.a, "ench_p742_err", 600, f"[P742] 查缺哪种材料出错：{repr(ex)[:80]}")
    return True


def enchant_gear(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.enchant_gear(*a, **k)


def _enchant_mate(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._enchant_mate(*a, **k)


def gear_in_town(x, party):
    """At a town NPC (at_npc)：顺路把另一队能穿的装备寄过去、穿不了的绿装交给附魔师；附魔师顺便看附魔计划。"""
    did = _gear_member(x, party, mail_r=60)
    enchant_gear(x, party)
    return did


_PROF_TOOLS_IDS = {"2901", "7005", "5956", "6256",
                   "6218", "6339", "11130", "11145", "16207",   # 附魔棒（铜 / 银 / 金 / 真银 / 奥金），用户 2026-11-21 不卖
                   "6219", "10498", "4471",                     # 工程扳手、微调器、火石
                   "3567", "4598", "6365", "6366", "6367", "12225", "19970"}   # 各种鱼竿


# ---------------- 探索类目标（2026-11-19） ----------------
# quest_log 的 objectives_progress 只列击杀/收集，不列「Explore X」。Frostmane Hold（287）5/5 击杀满了
# 但状态一直是 incomplete：bot 从没去过探索点，交任务失败后整个任务被跳过了一下午。
# 探索点坐标来自 AreaTrigger.dbc + classic.db areatrigger_involvedrelation，导出在 bot/quest_triggers.json。
_TRIGGERS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "quest_triggers.json")))
EXPLORE_PARK = 3600      # 去探索点连续 3 次没走到：这个任务 1 小时内不再去
EXPLORE_MAX = 1200       # 探索点比这远就不专程去（A 在 Westfall 时 Jasperlode Mine 有 2300 码）


def _needs_explore(q):
    prog = q.get("objectives_progress") or []
    return q.get("status") != "complete" and str(q.get("id")) in _TRIGGERS \
        and all(o.get("done") for o in prog)


def group_explore(m, party):
    """队里有人的任务只差探索点（其他目标都完成了、状态仍未完成）：全队走到探索点。"""
    if time.time() - getattr(party, "_explore_t", 0) < 60:
        return False
    party._explore_t = time.time()
    park = party.__dict__.setdefault("_explore_park", {})
    fails = party.__dict__.setdefault("_explore_fail", {})
    for mem in party.members:
        for q in Q.quest_log(mem):
            if not _needs_explore(q) or park.get(q["id"], 0) > time.time():
                continue
            pts = [p for p in _TRIGGERS[str(q["id"])] if p["map"] == m.map]
            if not pts:
                continue
            p = min(pts, key=lambda p: dist(m.pos, (p["x"], p["y"])))
            tgt = (p["x"], p["y"], p["z"])
            if dist(m.pos, tgt) > EXPLORE_MAX and "explore_any" not in (getattr(party, "_mig_flags", None) or ()):
                log_every(m.a, f"explore_far:{q['id']}", 1800,
                          f"[{q.get('title')}] 只差探索目标，但探索点 {round(dist(m.pos, tgt))} 码太远，路过时再去")
                continue
            if all(dist(x.pos, tgt) <= max(p["r"], 4) for x in party.members):
                fails.pop(q["id"], None)
                return False                       # 已经都站在探索点里了，等服务器更新任务状态
            log_every(m.a, f"explore:{q['id']}", 120,
                      f"[{q.get('title')}] 只差探索目标，全队去探索点 ({round(p['x'])}, {round(p['y'])})"
                      f"（{round(dist(m.pos, tgt))} 码）")
            if dist(m.pos, tgt) > 30 and maybe_hearth(m, party, tgt):
                return True
            party.gather(tgt)
            if dist(m.pos, tgt) > max(p["r"], 4) + 3:
                fails[q["id"]] = fails.get(q["id"], 0) + 1
                if fails[q["id"]] >= 3:
                    park[q["id"]] = time.time() + EXPLORE_PARK
                    fails.pop(q["id"], None)
                    log(m.a, f"[{q.get('title')}] 探索点连续 3 次没走到（还差 {round(dist(m.pos, tgt))} 码），1 小时后再试")
            return True
    return False


# ---------------- 卖完垃圾整理背包（用户 2026-11-20） ----------------
# 接口只有 move_item(item, destination='backpack'|'bag1'..'bag4')：只能指定放进哪个包，不能指定格子、不能拆堆。
# 所以按用途分包：常用的（炉石、食物饮料绷带药水、任务物品、专业工具）放前面（主背包），然后材料、装备、其他依次往后放，
# 同类东西挤在一起，找东西和判断还剩多少空位都更清楚。每人 10 分钟最多整理一次、一次最多移 ORGANIZE_MAX 件。
ORGANIZE_MAX = 24
ORGANIZE_EVERY = 600
_ORDER = ("常用", "材料", "装备", "其他")


def _bag_group(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bag_group(*a, **k)


def _organize_plan(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._organize_plan(*a, **k)


def organize_bags(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.organize_bags(*a, **k)


_prev_sell_at = getattr(_M, "_orig_sell_at", None) or _M.sell_at
_M._orig_sell_at = _prev_sell_at


TOOL_FAMILY = (("Fishing Pole", "鱼竿"), ("Mining Pick", "矿锄"), ("Skinning Knife", "剥皮刀"),
               ("Blacksmith Hammer", "铁匠锤"), ("Rod", "附魔棒"),
               # 用户 2026-11-21「其他生活职业的道具也标记成不可售卖」：工程扳手 / 微调器、烹饪的火石
               ("Arclight Spanner", "工程扳手"), ("Gyromatic Micro-Adjustor", "微调器"),
               ("Flint and Tinder", "火石"))


def tool_family(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.tool_family(*a, **k)


def sell_extra_tools(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.sell_extra_tools(*a, **k)


P487_POTION_TARGET = 3


def buy_healing_potions(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.buy_healing_potions(*a, **k)


# P765：「补治疗药水」原来只在清包商人身上做（P487），杂货商不卖药水，四人过暴风城 / 铁炉堡都没买到。
# 人在城里（bankers.json 里银行职员 P765_CITY_R 码内）、药水 < 3 时，专程去最近的药水商人（classic.db npc_vendor
# 里卖 858 / 929 的，不限量 maxcount 0 优先，例：铁炉堡 Soolie Berryfizz）。入口：清包卖东西（buy_healing_potions）、
# 银行办完（at_npc 的经过城镇、_sw_personal）、地铁出站（common_tick）。
P765_VENDOR_R = 250      # 药水商人离自己这么近才专程去（铁炉堡银行 (-4974,-1160) 到 Soolie 约 140 码，方案写的 120 不够）
P765_CITY_R = 400        # 离已知银行职员这么近算在城里
P765_OOS_S = 1800        # 限量缺货的商人 30 分钟内不再试
P972_SICK_R = 1000      # P972：复活虚弱期药水 0 时，药水商人放宽到这么远
P972_ON = False         # 2026-12-02 01:42 主 agent 关闭：上线 3 分钟内 Linyeshtwo、Linyeshfive 虚弱期去 Bliztik 途中被 Duskwood 19 级 Pygmy Venom Web Spider 打死（_route_hazard 不认高级区野怪）
P765_EVERY = 300         # 每人最多 5 分钟专程一次
_P765_OOS = {}
_P765_VENDORS = {}


def _potion_count(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._potion_count(*a, **k)


def potion_vendors(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.potion_vendors(*a, **k)


def potion_stop(mem, where="", back=False):
    """P765：在城里、药水 < P487_POTION_TARGET、钱够时走去最近的药水商人买（buy_healing_potions，不再转）。
    back=True 时买完走回原地（清包流程接着在原商人那里卖东西）。返回买到的瓶数，出错只记日志。"""
    try:
        if mem.st.get("combat") or mem.map is None:
            return 0
        if time.time() - getattr(mem, "_p765_t", 0) < P765_EVERY:
            return 0
        have = _potion_count(mem)
        if have >= P487_POTION_TARGET:
            return 0
        if mem.bag_items().get("money", 0) - class_reserve(mem) < 300 * (P487_POTION_TARGET - have):
            log_every(mem.a, "p765money", 1800, f"[P765] 药水 {have} 瓶，钱不够（扣掉职业技能储备），不专程去买")
            return 0
        lv = mem.level or 1
        now = time.time()
        _vs = [v for v in potion_vendors(mem.map) if (v[2] == 858 or lv >= 12)]
        _vr = P765_VENDOR_R
        try:      # P972：复活虚弱期（不参加冲入口、在医者处干等）药水 0 且持金 ≥2 金：门槛放宽到 1000 码，买完走回医者处
            # 期限＝虚弱剩余 <150 秒 / 复活超 10 分钟自动不触发；路线穿营地 / 湖框或没有可买的商人时只记日志、照旧不去
            if P972_ON and have == 0 and res_sick_left(mem) >= 150 and time.time() - getattr(mem, "_healer_res_t", 0) < 600 \
                    and mem.bag_items().get("money", 0) >= 20000:
                _vr = P972_SICK_R
                _c972 = [v for v in _vs if now - _P765_OOS.get(v[0], 0) >= P765_OOS_S
                         and P765_VENDOR_R < _math.dist(v[1][:2], mem.pos[:2]) <= _vr]
                if _c972:
                    _hz = _route_hazard(mem, min(_c972, key=lambda v: _math.dist(v[1][:2], mem.pos[:2]))[1])
                    if _hz:
                        log_every(mem.a, "p972hz", 300, f"[P972] 虚弱期药水 0，去 {_c972[0][0]} 的路线有危险（{_hz}），不去")
                        _vr = P765_VENDOR_R
                    else:
                        back = True
                        log_every(mem.a, "p972", 300, f"[P972] 虚弱期还剩 {round(res_sick_left(mem))} 秒、药水 0、持金够，"
                                                      f"趁虚弱去 {_c972[0][0]} 买药，买完回原地")
        except Exception as ex972:   # noqa: BLE001
            _vr = P765_VENDOR_R
            log_every(mem.a, "p972err", 600, f"[P972] 虚弱期买药判断出错：{repr(ex972)[:80]}")
        cands = [v for v in _vs if now - _P765_OOS.get(v[0], 0) >= P765_OOS_S
                 and _math.dist(v[1][:2], mem.pos[:2]) <= _vr]
        # P783：药水商人 250 码内也算「在城里」（原来只认银行职员 400 码内，Loch Modan 的 Thelsamar 没银行 → 永远不触发）
        in_city = any(b["map"] == mem.map and _math.dist((b["x"], b["y"]), mem.pos[:2]) <= P765_CITY_R for b in _BANKERS)
        if not cands and not in_city and not _vs:
            return 0                                   # 不在城里：野外不专程去（下一个城再补）
        if not cands:
            if in_city or have == 0:
                _near = min(_vs, key=lambda v: _math.dist(v[1][:2], mem.pos[:2]), default=None)
                # P783：写明最近商人，免得角色 agent 误报「漏买」
                log_every(mem.a, "p765none", 1800, f"[P765][P783] 药水 {have} 瓶，{where} 附近 {P765_VENDOR_R} 码内没有可买的药水商人"
                          + (f"，最近 {_near[0]} 距离 {round(_math.dist(_near[1][:2], mem.pos[:2]))} 码" if _near else "")
                          + "，下一个城再补")
            return 0
        mem._p765_t = now
        _t796 = now
        cands.sort(key=lambda v: (v[3] > 0, _math.dist(v[1][:2], mem.pos[:2])))   # 不限量优先，再按距离
        home = tuple(mem.pos)
        got = 0
        for name in list(dict.fromkeys(v[0] for v in cands))[:2]:
            pos = next(v[1] for v in cands if v[0] == name)
            log(mem.a, f"[P765] 药水 {have} 瓶（{where}），去 {name}（{round(_math.dist(pos[:2], mem.pos[:2]))} 码）买")
            for _try796 in range(3):      # P796：被「停下来协助」打断时 goto 提前返回，人离商人还很远；打完再走，最多 3 次
                goto(mem.a, *pos, tol=4, timeout=90)
                mem.status()
                if _math.dist(pos[:2], mem.pos[:2]) <= 15:
                    break
                log_every(mem.a, "p796potion", 30, f"[P796] 去 {name} 离商人还有 {round(_math.dist(pos[:2], mem.pos[:2]))} 码，"
                                                   f"{'被协助打断，等 4 秒再走' if getattr(mem.a, '_p796_t', 0) >= _t796 else '没走到'}（{_try796 + 1}/3）")
                time.sleep(4)
                mem.status()
            if _math.dist(pos[:2], mem.pos[:2]) > 30:
                log(mem.a, f"[P796] 没走到 {name}（离 {round(_math.dist(pos[:2], mem.pos[:2]))} 码），不买、不记缺货")
                if getattr(mem.a, "_p796_t", 0) >= _t796:
                    mem._p765_t = 0           # 被协助打断造成的没到：不占 5 分钟冷却，下一轮再试
                continue
            got = buy_healing_potions(mem, name, _detour=False)
            log(mem.a, f"[P765] @ {name} 买到 {got} 瓶")
            if got:
                break
        if back:
            goto(mem.a, *home, tol=4, timeout=90)
            mem.status()
        return got
    except Exception as ex:   # noqa: BLE001
        log_every(mem.a, "p765err", 600, f"[P765] 专程买药水出错：{repr(ex)[:80]}")
        return 0


def _sell_at_then_organize(self, vendor_name):
    try:
        sell_extra_tools(self, vendor_name)
    except Exception as ex:   # noqa: BLE001
        log(self.a, f"[背包] 卖多余工具出错：{repr(ex)[:80]}")
    try:
        buy_healing_potions(self, vendor_name)
    except Exception as ex:   # noqa: BLE001
        log(self.a, f"[P487] 补药水出错：{repr(ex)[:80]}")
    try:
        open_containers(self)                # 卖之前先把贝壳等打开（开出来的蚌肉、珍珠按普通规则处理）
    except Exception as ex:   # noqa: BLE001
        log(self.a, f"[背包] 打开物品出错：{repr(ex)[:80]}")
    try:                                     # 用户 2026-11-20：在城里先用材料做东西练专业，做出来没用的这次一起卖掉
        import crafting as _cr
        if _os.path.getmtime(_cr.__file__) != getattr(_cr, "_mt", None):
            _cr = _il.reload(_cr)
            _cr._mt = _os.path.getmtime(_cr.__file__)
        ent = next((e for e in self.look(limit=40) if e["name"] == vendor_name), None)
        if ent:
            _cr.buy_for_crafting(self, ent, money_keep=class_reserve(self))   # 缺的瓶子 / 线按现有材料一次买够
        # 用户 2026-11-21：这个商人不卖线时，去附近卖线的商人那里买（法师有 24 个布卷却一件衣服都没做）
        # 用户 2026-11-25：改成先生成制作计划（背包 + 银行 + 附近商人），银行有的先取、缺的去商人买，再做
        _plan = _cr.prepare(self, money_keep=class_reserve(self))
        if _plan and (_plan["bank"] or _plan["buy"]):
            goto_v = next((e for e in self.look(limit=60) if e["name"] == vendor_name), None)
            if goto_v:
                goto(self.a, *goto_v["pos"], tol=4)          # 回到原来的商人那里卖东西
        _cr.tick(self, getattr(self, "_party", None), budget_s=90, force=True)
    except Exception as ex:   # noqa: BLE001
        log(self.a, f"[练专业] 出错：{repr(ex)[:80]}")
    r = _prev_sell_at(self, vendor_name)
    try:
        organize_bags(self)
    except Exception as ex:   # noqa: BLE001
        log(self.a, f"[背包] 整理出错：{repr(ex)[:80]}")
    return r


_M.sell_at = _sell_at_then_organize


# ---------------- 回城练裁缝（用户 2026-11-25「下次回城，清理完垃圾后，法师可以刷一波裁缝技能，把材料都消耗掉，
# 给每个队友做一件衬衣换上，其他材料只要加技能的物品就做出来，如果没用就地当垃圾卖掉」）----------------
# 触发：bot/craft_session.json {"Linyeshfive": {"shirts": true}}。这个人下一次在商人处卖完东西后跑一轮，跑完删掉这个人的条目：
#   1. 亚麻布（留 BANDAGE_KEEP 个做绷带）全部纺成亚麻布卷；
#   2. 给还穿着初始衬衣（或没穿）的每个人做一件衬衣（红 / 蓝 / 白 / 棕依次轮换，缺染料就退到下一种），交易过去穿上，旧衬衣丢掉；
#   3. 反复「备材料（背包 + 银行 + 附近商人买线）→ 做能涨技能的」直到没有能涨技能的配方或材料用完（crafting.best 只挑没变灰的）；
#      每轮做完在这个商人这里卖掉没用的产物（照常走清包规则：没人穿的白装卖掉）；
#   4. 最多 SESSION_MAX_S 秒，进战就停。
CRAFT_SESSION = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "craft_session.json")
SESSION_MAX_S = 15 * 60
SHIRT_RECIPES = ("Red Linen Shirt", "Blue Linen Shirt", "White Linen Shirt", "Brown Linen Shirt")
STARTER_SHIRTS = {38, 39, 45, 49, 53, 127, 148, 2105, 6096, 6097, 6117, 6120, 6125, 6129, 6134, 6136, 6139, 6142}


def _session_want(name):
    try:
        return (_json.load(open(CRAFT_SESSION, encoding="utf-8")) or {}).get(name)
    except (OSError, ValueError):
        return None


def _session_done(name):
    try:
        d = _json.load(open(CRAFT_SESSION, encoding="utf-8")) or {}
    except (OSError, ValueError):
        return
    d.pop(name, None)
    if d:
        _json.dump(d, open(CRAFT_SESSION, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    else:
        _os.remove(CRAFT_SESSION)


def _bag_count(x, iid):
    return sum((it.get("count") or 1) for it in (x.bag_items().get("items") or []) if it.get("id") == iid)


def _session_trade(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._session_trade(*a, **k)


def _craft_n(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._craft_n(*a, **k)


def craft_session(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.craft_session(*a, **k)


def _quest_item_done(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_item_done(*a, **k)


_QITEM_Q = {}


def _sell_extra_junk(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._sell_extra_junk(*a, **k)


def _buy_bank_bags(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._buy_bank_bags(*a, **k)


def _sell_at_then_session(self, vendor_name):
    try:
        _sell_extra_junk(self, vendor_name)
    except Exception as ex:   # noqa: BLE001
        log_every(self.a, "extra_junk_err", 600, f"[清包] 卖配方 / 任务物品出错：{repr(ex)[:100]}")
    r = _sell_at_then_organize(self, vendor_name)
    try:
        _buy_bank_bags(self, vendor_name)
    except Exception as ex:   # noqa: BLE001
        log_every(self.a, "bankbag_buy_err", 600, f"[银行] 买银行用的包出错：{repr(ex)[:100]}")
    try:
        if _session_want(self.name):
            craft_session(self, vendor_name)
    except Exception as ex:   # noqa: BLE001
        log(self.a, f"[回城练裁缝] 出错：{repr(ex)[:100]}")
    return r


_M.sell_at = _sell_at_then_session


# ---------------- 一直完成不了的任务自动跳过（用户 2026-11-21） ----------------
# 任务当 focus 累计 STALL_S 秒、全队在这个任务上的进度一直没涨 → 加进跳过名单（Q.SKIP_QUESTS，所有选目标的地方都看它），
# 原因写进 bot/quest_skips.json 和 run.log「[任务跳过]」。要恢复某个任务：从 quest_skips.json 删掉那一条（热更新时重新读）。
# P371：也可以手动标记跨城跑腿任务（商人在 26 级以上区域或别的城市，如 Dry Times）；改 json 后碰一下本文件触发热更新才会重新读。
STALL_S = 45 * 60
STALL_GAP = 120                      # 两次 pick_focus 间隔超过这个（离线、重启）不算进累计时间
QUEST_SKIPS = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "quest_skips.json")


def _load_skips():
    try:
        return {int(k): v for k, v in _json.load(open(QUEST_SKIPS, encoding="utf-8")).items()}
    except (OSError, ValueError):
        return {}


def _save_skips(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._save_skips(*a, **k)


Q.SKIP_QUESTS |= set(_load_skips())


def _quest_progress(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_progress(*a, **k)


def _stall_reason(m, party, qid, title, mins):
    """说清楚为什么做不完：攻略里有没有、目标在不在这张地图、离多远、还差什么。"""
    parts = [f"当目标累计 {mins} 分钟进度没变"]
    g = Q.guide().get(qid)
    if not g:
        parts.append("攻略数据里没有这个任务（查不到目标怪 / 物品在哪，选目标时的距离过滤都不生效）")
    try:
        d = _quest_near_dist(m, qid)
        if g and d is None:
            parts.append(f"当前地图（map {m.map}）上找不到目标的刷新点，可能在别的地图 / 副本里")
        elif d is not None:
            parts.append(f"最近的目标刷新点 {round(d)} 码")
    except Exception:   # noqa: BLE001
        pass
    left = []
    for mem in party.members:
        for q in Q.quest_log(mem):
            if q.get("id") == qid:
                for o in q.get("objectives_progress") or []:
                    if not o.get("done"):
                        left.append(f"{mem.name} {o.get('name')} {o.get('have')}/{o.get('need')}")
    if left:
        parts.append("还差：" + "；".join(left[:4]))
    return "；".join(parts)


def _stall_watch(m, party, qid):
    st = party.__dict__.setdefault("_stall", {})       # qid → [累计秒, 上次时间, 上次进度]
    now = time.time()
    for k in list(st):
        if k != qid:
            st[k][1] = None                             # 不是 focus 的这段时间不累计
    if qid is None:
        return
    prog = _quest_progress(party, qid)
    s = st.get(qid)
    if s is None or prog > s[2]:
        st[qid] = [0.0, now, prog]                      # 第一次当目标 / 有进度：从头算
        return
    if s[1] is not None and now - s[1] <= STALL_GAP and now - getattr(party, "_cloth_t", 0) > STALL_GAP:
        s[0] += now - s[1]                              # 刷布（needs 被换成掉布的怪）的时间不算
    s[1], s[2] = now, prog
    # P597：有人死亡的任务不用等 45 分钟：15 分钟进度没变且这段时间有死亡，或 2 小时内累计 ≥P597_DEATH_N 人次死亡且 5 分钟没进度
    _dn = 0
    if s[0] >= 300:
        _dn = _p597_deaths(qid, P597_PARK_S)
    _p597 = (s[0] >= 900 and _p597_deaths(qid, s[0]) >= 1) or (s[0] >= 300 and _dn >= P597_DEATH_N)
    if s[0] < STALL_S and not _p597:
        return
    if is_class_quest(qid):
        # 用户 2026-11-30「职业任务不能被放弃」：不写进跳过表，只暂时换别的目标 30 分钟，并报给 supervisor 查流程
        party.skip_focus[qid] = now + 1800
        st[qid] = [0.0, now, prog]
        log(m.a, f"[职业任务] 任务 {qid} 当目标 {round(s[0] / 60)} 分钟没进度，不放弃、不跳过，先做别的 30 分钟再回来（请查攻略补流程）")
        return
    title = next((q.get("title") for mem in party.members for q in Q.quest_log(mem) if q.get("id") == qid), str(qid))
    why = _stall_reason(m, party, qid, title, round(s[0] / 60))
    if _p597 and s[0] < STALL_S:
        why = f"[P597] 有人在这个任务上死亡（2 小时内 {_dn} 人次），{why}"
    d = _load_skips()
    d[qid] = {"title": title, "reason": why, "ts": time.strftime("%Y-%m-%d %H:%M:%S"), "party": party.name,
              "progress": prog}
    _save_skips(d)
    Q.SKIP_QUESTS.add(qid)
    st.pop(qid, None)
    party.focus = None
    log(m.a, f"[任务跳过] [{title}]（{qid}）一直完成不了，标记跳过：{why}")


# ---------------- 用户指令（用户 2026-11-22「去完成人民军任务后去交付一波任务」） ----------------
# bot/orders.json：{"steps": [{"do": "quest", "ids": [13], "desc": "..."}, {"do": "turn_in", "ids": [13, 136], "desc": "..."}]}
# quest：全队先把这些任务做完（不受远近 / 等级 / 顺路规则过滤）；turn_in：依次（就近）去交这些已完成的任务，
# 不受「攒一批再交」「低等级不专程」「太远不去」等规则限制。每步做完自动出队；超过 max_min 分钟（默认 120）放弃这一步；
# 交任务每个任务最多试 ORDER_TURNIN_TRIES 次。
ORDERS_PATH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "orders.json")
ORDER_TURNIN_TRIES = 2


def _orders_load(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._orders_load(*a, **k)


def _orders_save(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._orders_save(*a, **k)


ORDERS_DROPPED_PATH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "orders_dropped.jsonl")


def _order_dropped(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._order_dropped(*a, **k)


def cur_order(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.cur_order(*a, **k)


def _npcf_txt(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._npcf_txt(*a, **k)


def _order_turnin_blocked(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._order_turnin_blocked(*a, **k)


def order_turnin_try(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.order_turnin_try(*a, **k)


def _turnin_order(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._turnin_order(*a, **k)


def _order_skill_max(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._order_skill_max(*a, **k)


def _order_givers(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._order_givers(*a, **k)


def _order_class_ok(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._order_class_ok(*a, **k)


def _order_need_accept(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._order_need_accept(*a, **k)


def order_step(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.order_step(*a, **k)


_pick_focus_raw = pick_focus


def pick_focus(m, party):  # noqa: F811 — 选完目标后记进度，一直没进度就跳过
    try:                                              # 用户指令（orders.json）里的任务优先，不受远近/等级过滤
        o = cur_order(m, party)
        _cand = []
        if o and o["do"] == "quest":
            # 用户 2026-11-24「为啥都没有在做任务」：08:28–11:30 指令一直把 focus 拉回 142（5 人共享，但 Defias Messenger
            # 只有一个巡逻刷新点、2500 码外），P212 判走不到停 20 分钟，下一 tick 指令又选回它，全队 3 小时「无任务刷怪」，
            # 同在农场的 Killing Fields / Thunderbrew Lager / Keeper of the Flame（都打 Harvest Watcher / Golem）一直没轮到。
            # 被停（skip_focus 未到期）或标记跳过的任务这次不选，先做别的；全被停了才退回原来的选法
            _now = time.time()
            # 用户 2026-11-24「旱季为啥做一半不做完」：_far_skip 是 P213 / P168 按「交任务 NPC 太远 / 在怪营」停的，
            # 用户指令点名的任务不看它（23:01–23:19 Thunderbrew Lager 被 P213 停 83 分钟，指令选不上，全队去刷 Dust Devil）
            # 用户 2026-11-24「赤脊山炖肉剩下一种怪为什么不去打」：步骤带 "force": true 时也不看 skip_focus
            # （P276「行程超时」停了 90 分钟，指令选不上它，全队去做 Starving Dire Wolf）
            _ok = [i for i in o["left"] if (o.get("force") or party.skip_focus.get(i, 0) < _now) and i not in Q.SKIP_QUESTS
                   and not _quest_underwater(m, i)]       # P480：orders 里的湖底任务（3741 Glinting Mud）不选，同 P397
            if o.get("force"):
                for i in _ok:
                    if party.skip_focus.pop(i, None):
                        log_every(m.a, f"ordforce:{i}", 120, f"[指令] 任务 {i} 之前被停，用户指令带 force，解除")
            _cand = _ok
            log_every(m.a, "ordfocus_dbg", 300, f"[指令诊断] 步骤 {o.get('desc', '')[:20]}：left {o.get('left')} → 可选 {_ok}（focus {party.focus}）"
                      + "；" + "，".join(f"{i}: skip_focus {round(party.skip_focus.get(i, 0) - _now)}s / far_skip "
                                       f"{round(party.__dict__.get('_far_skip', {}).get(i, 0) - _now)}s / 湖底 {_quest_underwater(m, i)}"
                                       for i in o["left"] if i not in _ok))
        if o and o["do"] == "quest" and _cand:
            _hold = {i: sum(1 for x in party.members for q in Q.quest_log(x)
                            if q.get("id") == i and q.get("status") == "incomplete") for i in _cand}
            # 多个任务时：当前目标还没做完就继续；否则先做持有人数最多的
            k = party.focus if party.focus in _hold else max(_cand, key=lambda i: (_hold[i], -o["left"].index(i)))
            if party.focus != k:
                log_every(m.a, f"ordfocus:{k}", 60, f"[指令] 当前目标任务改为 {k}（{o.get('desc') or '用户指定'}）")   # P406：每分钟最多一条
                party.focus = k
            return k
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "ordererr", 600, f"[指令] 读取出错：{repr(ex)[:100]}")
    k = _pick_focus_raw(m, party)
    try:
        _stall_watch(m, party, k)
        if k is not None and k in Q.SKIP_QUESTS:
            k = _pick_focus_raw(m, party)              # 刚跳过：重新选一个
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "stallerr", 600, f"[任务跳过] 判断出错：{repr(ex)[:100]}")
    try:      # P934：已接的任务来源怪在水中死亡区（24 小时 ≥2 人次）也先不当目标，30 分钟到期；只有它一个可选时不阻止（重选还是它就照常）
        if k is not None:
            _w934 = _p934_water_risk(m, k)
            if _w934 and party.skip_focus.get(k, 0) < time.time():
                party.skip_focus[k] = time.time() + 1800
                log_every(m.a, f"p934f:{k}", 600, f"[P934] 目标任务 {k} 暂不选：{_w934}，30 分钟内；重选")
                _k2 = _pick_focus_raw(m, party)
                if _k2 is None or _k2 == k:
                    party.skip_focus.pop(k, None)      # 没有别的可做：降级成只记日志
                else:
                    k = _k2
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p934err", 600, f"[P934] 目标检查出错：{repr(ex)[:80]}")
    return k


# ---------------- 炉石绑在任务点附近（用户 2026-11-21） ----------------
# 21:0x 排查：17:54 队伍在闪金镇顺路做 7 级低等级任务，_is_work_hub 把 Goldshire 当成练级据点，5 人炉石都绑到
# Innkeeper Farley；队伍其实在西部荒野练级，之后回城修理一炉石就回到艾尔文刷灰名怪（17–19 点团队经验 ≈0）。
# 现在按「手上要做的任务在哪」选旅店：任务目标刷新点 / 已完成任务的交付人取中心，离中心最近的非主城旅店就是该绑的点；
# 绑定（不管是路过新据点还是站在旅店旁）只绑这个；炉石点离任务中心比它远 HEARTH_BETTER 码以上、它又在
# HEARTH_WALK 码内，就专程过去改绑。比队伍低 LOW_GAP 级以上和放弃名单里的任务不算。
HEARTH_BETTER = 400
HEARTH_WALK = 1500
HEARTH_RETRY = 1800
HEARTH_QUEST_R = 1500     # 只算离队伍这么近的任务点（同 FOCUS_FAR：更远的任务不在这里做）


def quest_center(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.quest_center(*a, **k)


def best_inn(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.best_inn(*a, **k)


_bind_new_hub_raw = bind_new_hub
_bind_inn_raw = bind_inn


def _wrong_inn(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._wrong_inn(*a, **k)


def bind_new_hub(m, party):  # noqa: F811 — 只绑任务点附近的旅店
    for hub, name, mp, pos in _INNS:
        if mp == m.map and name != party.home_name and dist(m.pos, pos) <= INN_HUB_R:
            w = _wrong_inn(m, party, name)
            if w:
                log_every(m.a, f"innq:{name}", 1800, f"[炉石] 路过 {hub}，但任务点附近的旅店是 {w}，不在 {name} 绑")
                return hearth_to_quests(m, party)
    return _bind_new_hub_raw(m, party) or hearth_to_quests(m, party)


def bind_inn(m, party, ents):  # noqa: F811
    inns = [e for e in ents if e.get("kind") == "npc" and "innkeeper" in (e.get("roles") or []) and e["distance"] < 60]
    # P304 重开：_rehearth 判定炉石没绑在当前炉石点的人，站在炉石点旅店老板旁时单独补绑
    rb = party.__dict__.get("_rebind") or {}
    if (rb and inns and inns[0]["name"] == party.home_name
            and not any(x.st.get("combat") for x in party.members)):
        names = [n for n in rb if time.time() - rb[n] < 6 * 3600]
        party.__dict__["_rebind"] = {}
        if names:
            log(m.a, f"[P304] 在 {party.home_name} 给炉石没绑上的人补绑：{names}")
            res = {x.name: True for x in party.members if x.name not in names}
            res = _bind_missing(party, party.home_name, party.home, res, "炉石")
            log(m.a, "[P304] 补绑结果:", {k: str(v)[:20] for k, v in res.items() if k in names})
            failed = [n for n in names if not res.get(n)]
            if failed:                                    # 没绑上的保留标记，下次队长再站到旅店老板旁时重试
                party.__dict__["_rebind"] = {n: time.time() for n in failed}
                log(m.a, f"[P304] 补绑失败保留重试：{failed}")
            return True
    if inns and inns[0]["name"] != party.home_name:
        w = _wrong_inn(m, party, inns[0]["name"])
        if w:
            log_every(m.a, f"innq:{inns[0]['name']}", 1800,
                      f"[炉石] 站在 {inns[0]['name']} 旁，但任务点附近的旅店是 {w}，不在这里绑")
            return hearth_to_quests(m, party)
    return _bind_inn_raw(m, party, ents)


def _bind_missing(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._bind_missing(*a, **k)


def hearth_to_quests(m, party):
    """炉石点离任务中心太远、离任务中心最近的旅店又走得到：全队过去改绑。返回是否去绑了。"""
    if any(x.st.get("combat") for x in party.members):
        return False
    b = best_inn(m, party)
    if not b:
        # P335：当前炉石点在高等级区（Darkshire）、手上任务又都在 HEARTH_QUEST_R 外（算不出任务中心）时，
        # 原来直接返回，炉石一直绑在 Duskwood，下次炉石又把全队带回死亡循环。此时改取离队长最近的、
        # 区域等级正常的非主城旅店作为目标（中心取旅店自身，d_best=0）。
        try:
            _hh = bool(party.home) and (_area_level(m.map, tuple(party.home[:2])) or 0) >= party_level(party) + HIGH_ZONE_ABOVE
            if _hh:
                _plv0 = party_level(party)
                _cand = [(dist(m.pos, pos[:2]), name, pos) for hub, name, mp, pos in _INNS
                         if mp == m.map and hub not in CAPITAL_ZONES and name not in CAPITAL_INNS
                         and (_area_level(m.map, pos[:2]) or 0) < _plv0 + HIGH_ZONE_ABOVE]
                if _cand:
                    _d, _nm, _ps = min(_cand)
                    b = (_nm, _ps, 0.0, tuple(_ps[:2]), 0)
                    log_every(m.a, "p335", 600, f"[P335] 炉石点 {party.home_name} 在高等级区、没有可用的任务中心，改绑离队长最近的安全旅店 {_nm}（{round(_d)} 码）")
        except Exception:   # noqa: BLE001
            b = None
    if not b:
        return False
    name, pos, d_best, c, n = b
    if name == party.home_name:
        return False
    d_home = dist(c, party.home[:2]) if party.home else 99999
    # P329：当前炉石点本身在高等级区（Darkshire 25 级）时，不管离任务中心是否「更近 HEARTH_BETTER 码」都改绑
    try:
        _home_hi = bool(party.home) and (_area_level(m.map, tuple(party.home[:2])) or 0) >= party_level(party) + HIGH_ZONE_ABOVE
    except Exception:   # noqa: BLE001
        _home_hi = False
    if (d_home - d_best < HEARTH_BETTER and not _home_hi) or dist(m.pos, pos) > HEARTH_WALK:
        return False
    tried = party.__dict__.setdefault("_inn_try", {})
    if time.time() - tried.get(name, 0) < HEARTH_RETRY:
        return False
    # P373：11-23 19:04 Heather 改绑、19:12 又去 Brianna 改绑回来（8 分钟 2 次，每次全队飞一趟）。
    # 任意旅店 30 分钟内改绑过，就不再因另一个区的旧任务改绑（炉石点在高等级区时除外）
    if not _home_hi and any(time.time() - t < HEARTH_RETRY for t in tried.values()):
        log_every(m.a, "p373_rebind", 600, f"[P373] 30 分钟内刚改绑过炉石，暂不改绑到 {name}，先做完当前区任务")
        return False
    # P393：11-24 02:36 改绑 Innkeeper Brianna 的路线从 Lake Everstill 南端直接穿湖，三人游泳时被 Murloc 杀死。
    # 本地网格路线（没有网格时用直线）上有点落在水面禁入框里就不去改绑，30 分钟内不再试
    try:
        if _route_through_wet(m, pos):
            tried[name] = time.time()
            log_every(m.a, f"p393:{name}", 600, f"[P393] 去 {name} 的路线要穿过 Lake Everstill 水面，不改绑炉石（30 分钟后再看）")
            return False
    except Exception:   # noqa: BLE001
        pass
    # P617：11-27 12:54–12:56 改绑炉石的步行路线穿北岸 Defias 营 (-11160,1730)，两人死在营中心。
    # 同 P466：本地网格路线（没有网格用直线）穿 CAMP_ZONES 营地圈（外扩 30 码）就不去改绑，30 分钟内不再试
    try:
        _hz617 = _route_hazard(m, pos)
        if _hz617:
            tried[name] = time.time()
            log_every(m.a, f"p617:{name}", 600, f"[P617] 去 {name} 的路线穿过营地危险区：{_hz617}，不改绑炉石（30 分钟后再看）")
            return False
    except Exception as _ex617:   # noqa: BLE001
        log_every(m.a, "p617err", 600, f"[P617] 改绑路线判断出错：{repr(_ex617)[:80]}")
    tried[name] = time.time()
    log(m.a, f"[炉石] 手上 {n} 个任务的中心在 {[round(v) for v in c]}，炉石点 {party.home_name} 离它 {round(d_home)} 码，"
             f"{name} 只有 {round(d_best)} 码：全队去 {name} 改绑（{round(dist(m.pos, pos))} 码）")
    res = party.at_npc(name, pos, lambda mem, ent: mem.a.call("set_home", target=ent["id"]) if ent else None)
    if res and any(res.values()):
        res = _bind_missing(party, name, pos, res)
    log(m.a, "[炉石] 绑定结果:", {k: str(v)[:40] for k, v in (res or {}).items()})
    if res and any(res.values()):
        party.home, party.home_name = list(pos), name
        party.save()
    return True


# ---------------- 急救缺布：刷掉亚麻布的怪（用户 2026-11-22） ----------------
CLOTH_CHANCE = 30        # classic.db 掉落率 ≥ 这个（%）才算「掉布的怪」（西部荒野的迪菲亚、豺狼人都是 37–55%）
CLOTH_R = 1500           # 只刷这么近有刷新点的
CLOTH_EVERY = 120
CLOTH_DEATH_R = 170      # P295：刷新点这么近内有近期死亡点就不当刷布来源点
CLOTH_DEATH_N = 2
_CLOTH_MOBS = globals().get("_CLOTH_MOBS", {})


def _cloth_mobs(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._cloth_mobs(*a, **k)


def _cloth_needs(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._cloth_needs(*a, **k)


# ---------------- 用户指令（2026-11-23）：先去暴风城清包、把用不到的东西存银行，再转去 Redridge ----------------
# 触发：bot/control.json 里写 {"stormwind_trip": true}（队长读到就开始，读完删掉这个键）。
#   1) 还在 Duskwood 的队员：走到 Darkshire 的飞行管理员 Felicia Maline，飞到暴风城（Dungar Longdrink）；
#      在别处的（队长在 Redridge）：从路上走到暴风城商人 Gunther Weller 旁（队员飞行期间他们的线程被接管，不会被「高等级区守卫」拉走）
#   2) 活着的人都到齐后，全队在 Gunther Weller 卖垃圾、修理，at_npc 里的 town_bank 会走到银行把多余材料 / 配方 / 食物存进去
#   3) 做完把路线指针挪到第 207 步（去 Redridge Mountains 的 Magistrate Solomon），到了新据点由 bind_new_hub 把炉石绑在 Lakeshire
SW_VENDOR_NAME = "Gunther Weller"
SW_VENDOR_POS = (-8790.4, 607.3, 97.0)
SW_NEAR = 250                    # 离商人这么近算到了
SW_FM_FROM, SW_FM_TO = "Felicia Maline", "Dungar Longdrink"
SW_TRIP_MAX_S = 20 * 60          # 整件事最多这么久，超时就放弃（恢复正常行为）  # P578：50→20 分钟（玩家一趟约 10–15 分钟）
SW_DEAD_WAIT_S = 480             # 活着的人都到了，还有人是死的：最多再等这么久
SW_AFTER_ROUTE_I = 207           # guide/data/routes.json A 路线：去 Redridge Mountains（Magistrate Solomon）


def _sw_ctl_take():
    try:
        c = _json.load(open(CONTROL, encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not c.get("stormwind_trip"):
        return False
    c.pop("stormwind_trip", None)
    # 用户 2026-11-26「去把西部荒野的任务交了，然后准备下死亡矿井」：办完不飞回 Lakeshire，留在暴风城接死亡矿井任务
    # （{"stormwind_back": "stay"}），或飞到别的飞行管理员（写名字）；只管这一趟
    global _SW_BACK_OVERRIDE
    _SW_BACK_OVERRIDE = c.pop("stormwind_back", None)
    if c:
        _json.dump(c, open(CONTROL, "w", encoding="utf-8"), ensure_ascii=False)
    else:
        _os.remove(CONTROL)
    return True


def _sw_alive(f):
    return (f.st.get("life") or {}).get("state") == "alive"


def _sw_near(f):
    try:
        return f.map == 0 and dist(f.pos[:2], SW_VENDOR_POS[:2]) <= SW_NEAR
    except Exception:   # noqa: BLE001
        return False


def _sw_fly_member(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._sw_fly_member(*a, **k)


def _sw_near_fm(f, party, r=1500):
    """f 身边 r 码内、全队都开过、又不是暴风城本身的飞行管理员名字（最近的）；没有返回 None。"""
    try:
        known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members])
        cands = [x for x in _FMS if x.get("map") == f.map and x["npc"] in known and x["npc"] != SW_FM_TO
                 and x["npc"] in party.fp_node and dist(f.pos[:2], (x["x"], x["y"])) <= r]
        return min(cands, key=lambda x: dist(f.pos[:2], (x["x"], x["y"])))["npc"] if cands else None
    except Exception:   # noqa: BLE001
        return None


def _sw_hearth(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._sw_hearth(*a, **k)


def _sw_worker(f, party, st):
    """接管一个队员：飞 / 走到暴风城，到了就待着，直到全队开始办事（phase 不再是 move）才放手。"""
    f.yield_now = True
    f.a._cancel = True
    got = f.lock.acquire(timeout=60)
    f.a._cancel = False
    if not got:
        f.yield_now = False
        st["busy"].discard(f.name)
        return
    try:
        f.status()
        if not _sw_near(f) and st["phase"] == "move":
            zone = f.st.get("zone")
            fm = next((x for x in _FMS if x["npc"] == SW_FM_FROM), None)
            _near_fm = _sw_near_fm(f, party)
            if _near_fm and _sw_fly_member(f, party, frm=_near_fm):
                pass                                   # 2026-11-25：1500 码内有全队开过的飞行点（Lakeshire 等）就飞
            elif zone == "Duskwood" and fm and dist(f.pos[:2], (fm["x"], fm["y"])) <= 1500 \
                    and dist(f.pos[:2], (fm["x"], fm["y"])) <= 300:
                _sw_fly_member(f, party)
            elif (zone == "Duskwood" or dist(f.pos[:2], SW_VENDOR_POS[:2]) > 1500) and _sw_hearth(f):
                pass                                   # 主会话 2026-11-27 02:06：见 _sw_hearth
            elif dist(f.pos[:2], SW_VENDOR_POS[:2]) <= 3500:
                try:
                    f.a.call("stop_follow")
                except Exception:   # noqa: BLE001
                    pass
                for _ in range(8):
                    if _sw_near(f) or st["phase"] != "move" or time.time() - st["t0"] > SW_TRIP_MAX_S:
                        break
                    _lib_goto(f.a, *SW_VENDOR_POS, tol=30, timeout=120, max_legs=5)
                    f.status()
        f.status()
        if _sw_near(f) and st["phase"] == "move":
            _sw_personal(f, party, st)               # 到了就先办自己的事，不等别人
        while party.__dict__.get("_swtrip") is st and st["phase"] == "move" \
                and time.time() - st["t0"] < SW_TRIP_MAX_S + 60:
            time.sleep(3)
    except Exception as ex:   # noqa: BLE001
        log(f.a, f"[指令] 去暴风城出错：{repr(ex)[:100]}")
    finally:
        f.yield_now = False
        f.lock.release()
        st["busy"].discard(f.name)


SW_CRAFT_MAX_S = 12 * 60         # 每一轮「用完材料练专业」最多这么久


def _sw_craft_all(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._sw_craft_all(*a, **k)


def _sw_town(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._sw_town(*a, **k)


SW_TRAIN_ROUNDS = 4
SW_OTHERS_WAIT_S = 4 * 60


def _sw_personal(x, party, st):
    """一个人在暴风城的个人事务：商人处卖垃圾 / 修理（卖完会接着跑回城练裁缝、卖没用的配方和任务物品）、
    用包里 + 银行的材料练专业、银行存取（多余材料 / 配方 / 食物存进去，要寄的、能学的、任务要的取出来，买银行背包栏）。
    做完记进 st["done"]。队员在自己的接管线程里跑，队长在 tick 里跑。"""
    t0 = time.time()
    try:
        log(x.a, "[指令] 到暴风城了，先办自己的事：卖垃圾、修理、练专业、存取银行")
        cr = _crafting()
        v = next((e for e in x.look(limit=60) if e.get("name") == SW_VENDOR_NAME), None)
        if not v or v.get("distance", 99) > 5:
            _lib_goto(x.a, *SW_VENDOR_POS, tol=4, timeout=90, max_legs=4)
            v = next((e for e in x.look(limit=60) if e.get("name") == SW_VENDOR_NAME), None)
        if v:
            try:
                P.buy_recipes(x, v)
            except Exception:   # noqa: BLE001
                pass
            x.sell_at(SW_VENDOR_NAME)
            if "repair" in (v.get("roles") or []):
                r = x.a.call("repair", target=v["id"])
                if not (isinstance(r, dict) and r.get("error")):
                    x._needs_repair = False
                    x._repair_now = False
        try:
            cr.prepare(x, money_keep=class_reserve(x))
            cr.tick(x, party, budget_s=180, force=True)
        except Exception as ex:   # noqa: BLE001
            log(x.a, f"[指令] 练专业出错：{repr(ex)[:80]}")
        x._town_bank_t = 0
        try:
            town_bank(x)
        except Exception as ex:   # noqa: BLE001
            log(x.a, f"[指令] 存取银行出错：{repr(ex)[:80]}")
        potion_stop(x, "暴风城银行办完")      # P765：清包时没买到（杂货商不卖 / 缺货）再去附近药水商人试一次
        try:
            x.equip_upgrades()
        except Exception:   # noqa: BLE001
            pass
        if v:
            _lib_goto(x.a, *SW_VENDOR_POS, tol=4, timeout=90, max_legs=4)
            x.sell_at(SW_VENDOR_NAME)               # 银行里取出来的没用配方 / 做出来的东西卖掉
    except Exception as ex:   # noqa: BLE001
        log(x.a, f"[指令] 个人事务出错：{repr(ex)[:100]}")
    finally:
        st.setdefault("done", set()).add(x.name)
        log(x.a, f"[指令] 自己的事办完（{round(time.time() - t0)} 秒）")


def _sw_quest_items(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._sw_quest_items(*a, **k)


def _swtrip_tick(m, party):
    """返回 True 表示这一轮队长的 tick 被指令占用。"""
    st = party.__dict__.get("_swtrip")
    if st is None:
        if m is not party.leader or not _sw_ctl_take():
            return False
        st = party._swtrip = {"t0": time.time(), "phase": "move", "busy": set(), "all_near_t": 0}
        log(m.a, "[指令] 全队回暴风城：清包、练生活技能、学技能、取任务物品、存用不到的配方和材料，办完从飞行点飞回 Lakeshire")
    if time.time() - st["t0"] > SW_TRIP_MAX_S:
        st["phase"] = "abort"
        party._swtrip = None
        log(m.a, f"[指令] 去暴风城超过 {SW_TRIP_MAX_S // 60} 分钟，放弃，恢复正常行为")
        return False
    for x in party.members:
        try:
            x.status()
        except Exception:   # noqa: BLE001
            pass
    alive = [x for x in party.members if _sw_alive(x)]
    far = [x for x in alive if not _sw_near(x)]
    for f in far:
        if f is m or f.name in st["busy"]:
            continue
        st["busy"].add(f.name)
        threading.Thread(target=_sw_worker, args=(f, party, st), daemon=True).start()
    if m in far:
        if m.st.get("combat") or any(a for a in m.st.get("attacker_details") or []):
            return False                       # 路上被攻击：让原来的战斗逻辑先处理
        _nfm = _sw_near_fm(m, party) if not st.get("ldr_fly_tried") else None
        if _nfm:
            st["ldr_fly_tried"] = True         # 只试一次：飞失败就走路
            log(m.a, f"[指令] 队长从 {_nfm} 飞回暴风城")
            if _sw_fly_member(m, party, frm=_nfm):
                return True
        log_every(m.a, "swtrip_walk", 120, f"[指令] 队长走向暴风城 {SW_VENDOR_NAME}（还有 {round(dist(m.pos[:2], SW_VENDOR_POS[:2]))} 码）")
        _lib_goto(m.a, *SW_VENDOR_POS, tol=30, timeout=120, max_legs=6)
        return True
    if m.name not in st.setdefault("done", set()):
        _sw_personal(m, party, st)                 # 队长到了先办自己的事
        return True
    # 用户 2026-11-25「到了暴风城，直接开始干活啊，还等啥人，在暴风城做的事情，大部分都是个人事务」：
    # 每个人到了就各自办（_sw_personal：卖垃圾、修理、练专业、存取银行、拿任务物品），队长不再等所有人到齐；
    # 只有全队的事（分材料、分装备、学技能、一起飞回去）等在城里的人都办完；路上的人最多再等 SW_OTHERS_WAIT_S
    st["ldr_done_t"] = st.get("ldr_done_t") or time.time()
    busy = [x for x in party.members if _sw_alive(x) and _sw_near(x) and x.name not in st["done"]]
    if busy or (far and time.time() - st["ldr_done_t"] < SW_OTHERS_WAIT_S):
        log_every(m.a, "swtrip_wait", 60, "[指令] 自己的事办完了；"
                  + (f"{'/'.join(x.name for x in busy)} 还在办；" if busy else "")
                  + (f"{'/'.join(x.name for x in far)} 还在路上（最多再等 {SW_OTHERS_WAIT_S // 60} 分钟）" if far else ""))
        time.sleep(5)
        return True
    dead = [x for x in party.members if not _sw_alive(x)]
    if dead:
        st["all_near_t"] = st["all_near_t"] or time.time()
        if time.time() - st["all_near_t"] < SW_DEAD_WAIT_S:
            log_every(m.a, "swtrip_dead", 120, f"[指令] 等 {'/'.join(x.name for x in dead)} 复活后再办事（最多 {SW_DEAD_WAIT_S // 60} 分钟）")
            time.sleep(5)
            return True
    st["phase"] = "town"
    time.sleep(6)                              # 让接管队员的线程放手
    log(m.a, f"[指令] 全队到齐（{len(alive)} 人），在 {SW_VENDOR_NAME} 清包、存银行")
    try:
        _sw_town(m, party)
    finally:
        party.focus = None
        party.save()
        party._swtrip = None
        global _SW_BACK_OVERRIDE
        _back, _SW_BACK_OVERRIDE = _SW_BACK_OVERRIDE, None
        if _back == "stay":
            log(m.a, "[指令] 暴风城的事办完，这次留在暴风城（control.json stormwind_back=stay），接着执行 orders.json")
        else:
            log(m.a, f"[指令] 暴风城的事办完，全队从 Dungar Longdrink 飞到 {_back or SW_BACK_TO} 继续做任务")
            try:
                _sw_fly_back(m, party, to=_back or SW_BACK_TO)
            except Exception as ex:   # noqa: BLE001
                log(m.a, f"[指令] 飞回出错：{repr(ex)[:100]}")
    return True


SW_BACK_TO = "Ariena Stormfeather"       # 用户 2026-11-25「然后再用飞行点飞出来继续做任务」：任务在赤脊山，飞回 Lakeshire
_SW_BACK_OVERRIDE = globals().get("_SW_BACK_OVERRIDE")   # control.json 的 stormwind_back（只管下一趟；热更新时保留）


def _sw_fly_back(m, party, to=SW_BACK_TO):
    """全队从暴风城飞行管理员飞回 to（默认 SW_BACK_TO）：队员各起一个线程（拿各自的锁）飞，队长在自己的线程里飞。"""
    def go(f):
        got = f.lock.acquire(timeout=60) if f is not m else True
        try:
            if got:
                _sw_fly_member(f, party, frm=SW_FM_TO, to=to)
        finally:
            if got and f is not m:
                f.lock.release()
    ths = []
    for f in party.members:
        if f is m or not _sw_alive(f):
            continue
        f.yield_now = True
        th = threading.Thread(target=go, args=(f,), daemon=True)
        th.start()
        ths.append((f, th))
    go(m)
    for f, th in ths:
        th.join(timeout=240)
        f.yield_now = False


def _sw_ctl_take_key(key):
    try:
        c = _json.load(open(CONTROL, encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not c.get(key):
        return False
    c.pop(key, None)
    if c:
        _json.dump(c, open(CONTROL, "w", encoding="utf-8"), ensure_ascii=False)
    else:
        _os.remove(CONTROL)
    return True


def _to_redridge(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._to_redridge(*a, **k)


WETLANDS_ROUTE_I = 399          # guide/data/routes.json A 路线 A6 段：前往 Wetlands（Captain Stoutfist）


def _to_wetlands(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._to_wetlands(*a, **k)




def _bh_l_sw(m, party):  # 行为：用户指令：先去暴风城清包存银行
    try:
        if m is party.leader and _sw_ctl_take_key("to_redridge"):
            _to_redridge(m, party)
        if m is party.leader and _sw_ctl_take_key("to_wetlands"):
            _to_wetlands(m, party)
        if getattr(party, "_tram_ok", False) and party.name == "A" and party.route_i > WETLANDS_ROUTE_I:
            party._tram_ok = False
        if party.__dict__.get("_wet_trip") and party.route_i > WETLANDS_ROUTE_I:
            party._wet_trip = False      # P720
        if m is party.leader and _sw_ctl_take_key("sell_now"):
            # 用户 2026-11-27「附近有商人清理背包垃圾」：10 分钟内清包不受专心做任务 / P416 退避限制
            party._sell_now_until = time.time() + 600
            party.cleanup = True
            party.force_sell = True
            party.last_cleanup_try = 0
            log(m.a, "[清包] 用户指令：附近有商人，全队先去卖垃圾、清背包（10 分钟内不按专心做任务暂缓）")
        if _swtrip_tick(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "swtrip_err", 300, f"[指令] 去暴风城出错：{repr(ex)[:120]}")
        party.__dict__["_swtrip"] = None
    return False


# ---------------- 全队办事时有人被攻击就放手（用户 2026-11-23「把其他会冻结全队的地方也加上『有人被攻击就放手』」）----------------
# grab_followers() 把队员接管：run_member 的循环里 party.hold 为真时队员只 sleep(1)，不跑任何 tick，被怪围攻也不还手
# （14:41–14:46 分装备 212 秒，3 人死亡）。15 个调用点（清包 / 分材料 / 交任务 / 银行 / 训练师 / 邮件 ……）都有这个问题，
# 逐个改容易漏，这里在一处统一处理：后台线程每 EMERG_POLL_S 秒看一次被接管的队员，连续 EMERG_CONFIRM 次被怪攻击，
# 就在这个线程里替他跑 common_tick（和他自己的线程一样：还手 / 治疗 / 协助 / 撤退），直到不再被攻击、倒地、或办事结束。
# 队长线程原来的动作（走路 / 交易）照常，goto 被攻击时本来就会提前返回；交易被打断就等下次。
_EMERG = globals().get("_EMERG") or {"gen": 0, "cnt": {}, "busy": set()}
_EMERG["gen"] += 1                 # 热更新后旧线程看到代数变了就退出
EMERG_POLL_S = 2
EMERG_CONFIRM = 2                  # 连续几次轮询都被攻击才放手，免得残留的攻击者标记误触发
EMERG_MAX_S = 45                   # 一次放手最多替他还手这么久，之后重新判断


def _emerg_attackers(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._emerg_attackers(*a, **k)


EMERG_MATE_HP = 70                 # P717：队友血量低于这个百分比且正被怪打，其他队员也放手去帮
EMERG_MATE_R = 40                  # P717：只看这么近（码）的队友


def _emerg_mate_need(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._emerg_mate_need(*a, **k)


def _emerg_defend(f, party, gen, mate=None):
    t_end = time.time() + EMERG_MAX_S
    try:
        if mate:
            log(f.a, f"[放手] [P717] {f.name} 在全队办事时 {mate} 被怪打且血量低，放手去治疗 / 协助")
        else:
            log(f.a, f"[放手] {f.name} 在全队办事时被怪攻击，先还手")
        while time.time() < t_end and not party.stop and _EMERG["gen"] == gen and party.hold:
            s = f.status()
            if (s.get("life") or {}).get("state") != "alive":
                break
            if not _emerg_attackers(s) and not (mate and _emerg_mate_need(f, party)):   # P717：自己被打或队友被打都继续
                break
            if not common_tick(f, party):
                time.sleep(0.5)
    except Exception as ex:   # noqa: BLE001
        log_every(f.a, "emerg_err", 300, f"[放手] 出错：{repr(ex)[:100]}")
    finally:
        _EMERG["busy"].discard(f.name)
        _EMERG["cnt"][f.name] = 0


def _emerg_loop(gen):
    while _EMERG["gen"] == gen:
        time.sleep(EMERG_POLL_S)
        try:
            for party in list(_PARTY_OF_LEADER.values()):
                if getattr(party, "stop", False) or not party.hold:
                    for f in party.followers:
                        _EMERG["cnt"][f.name] = 0
                    continue
                for f in party.followers:
                    if f.name in _EMERG["busy"]:
                        continue
                    try:
                        s = f.a.call("status")
                    except Exception:   # noqa: BLE001
                        continue
                    ok = isinstance(s, dict) and (s.get("life") or {}).get("state") == "alive" \
                        and not s.get("flying") and bool(_emerg_attackers(s))
                    mate = None
                    if not ok and isinstance(s, dict) and (s.get("life") or {}).get("state") == "alive" \
                            and not s.get("flying"):
                        mate = _emerg_mate_need(f, party)      # P717：自己没被打，但队友被打
                        ok = bool(mate)
                    n = _EMERG["cnt"].get(f.name, 0) + 1 if ok else 0
                    _EMERG["cnt"][f.name] = n
                    if n >= EMERG_CONFIRM:
                        _EMERG["busy"].add(f.name)
                        threading.Thread(target=_emerg_defend, args=(f, party, gen, mate), daemon=True,
                                         name=f"emerg-{f.name}").start()
        except Exception as ex:   # noqa: BLE001
            print(f"[放手] 看门线程出错：{ex!r}", flush=True)


threading.Thread(target=_emerg_loop, args=(_EMERG["gen"],), daemon=True, name="emerg-watch").start()


# ---------------- 赶路时边走边看，始终在怪的警戒区外；盗贼用潜行过危险区；开战前先排好分工 ----------------
# 用户 2026-11-23：「非战斗时候赶路，移动中要保持观察，始终保持在怪的警戒区外」「盗贼可以用潜行更容易过危险区域」
# 「如果判断可以安全开打，规划好战斗分配再开始」。
# 1) nav_goto 原来按「出发时」的路线危险度（danger.safer_path，按数据库刷新点）规划，走路时不再看；lib.goto 只在被打时才停。
#    这里包一层 lib._walk（nav_goto 逐个路点走的就是它）：每一段出发前 look 一次，有主动攻击的活怪的警戒圈
#    （tactics.aggro_radius，按队伍最低等级）压在这一段上，就先绕到圈外再继续；绕不开（绕路 > LW_MAX_EXTRA 码）就照原路线走。
# 2) 盗贼（有 Stealth）遇到这种情况：脱战就先潜行，潜行后警戒圈按 LW_STEALTH_FACTOR 缩小（经验值，没有实测数据）再判断是否要绕。
# 3) 开战前 hunt() 先按目标和它周围 12 码内的怪排一次分工（集火 / 分控 / 打断 / 治疗优先），写进 party.plan 并记日志。
LW_EVERY_S = 2.5            # 同一个角色两次观察至少隔这么久（look 一次约 0.2 秒）
LW_MARGIN = 4               # 警戒圈再多留这么多码
LW_OFFSET = 8               # 绕行点离怪这么远（警戒半径之外再加）
LW_MAX_EXTRA = 120          # 绕行比直走多出这么多码就不绕
LW_STEALTH_FACTOR = 0.45    # 潜行后警戒半径的折算（估计值）
LW_MIN_LEG = 15             # 这一段短于这么多码不观察


def _lw_member(a):
    return next((x for p in list(_PARTY_OF_LEADER.values()) for x in p.members if x.a is a), None)


def _lw_power(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._lw_power(*a, **k)


P949_DETOUR_R = 150      # P949：高级怪压路线时绕行点离怪至少这么远
P949_MAX_EXTRA = 400     # P949：绕行比直走多出这么多码就不绕（改拦下这一段）
P949_BLOCK_S = 300       # P949：拦下这一段最多这么久，之后放行原逻辑（避免队伍永远原地不动）


def _p949_seg_d(p, q, c):
    """P949：点 c 到线段 pq 的最短距离。"""
    sx, sy = q[0] - p[0], q[1] - p[1]
    l2 = sx * sx + sy * sy or 1.0
    t = max(0.0, min(1.0, ((c[0] - p[0]) * sx + (c[1] - p[1]) * sy) / l2))
    return _math.hypot(c[0] - (p[0] + sx * t), c[1] - (p[1] + sy * t))


def _p949_detour(a, mem, party, e, lvl, here, tgt, mob, wp, r):
    """P949：15:45 队伍最低 23 级、Nightbane Dark Runner 29 级压在 Duskwood 路线上，赶路观察只绕 30 码警戒圈，P178 连记 4 个点路线也没重算，
    队长边走边被打。怪等级 ≥ 队伍最低 +5（或怪在 P178 30 分钟内登记的出没点 STRONG_SPOT_R 码内）时：
    ① 以怪为圆心 P949_DETOUR_R 码取 16 个方向，选额外路程 ≤P949_MAX_EXTRA、两段都不进警戒圈、不在湖框 / 营地圈 / 刚死点 / 出没点内、额外最少的点，返回 [点]；
    ② 都不行：同 P441 拦下这一段（最多 P949_BLOCK_S 秒）并登记行程取消，换下一个目标；拦满后返回 None 放行原逻辑。
    不是高级怪 / 出错返回 None（走原来的绕行逻辑）。"""
    if mem is None or party is None or not lvl:
        return None
    elv = e.get("level") or 0
    high = bool(elv and elv >= lvl + 5)
    if not high:
        try:
            high = bool(_near_strong_spot(party, mob, STRONG_SPOT_R))
        except Exception:   # noqa: BLE001
            high = False
    if not high:
        return None
    map_ = (getattr(a, "_last_status", None) or {}).get("map", 0)
    fresh = []
    try:
        fresh = _danger0.fresh_deaths(map_)
    except Exception:   # noqa: BLE001
        pass
    clear_r = max(r - 2, 10)
    d_here = _math.hypot(here[0] - mob[0], here[1] - mob[1])
    best = None
    for k in range(16):
        an = k * _math.pi / 8
        cx, cy = mob[0] + _math.cos(an) * P949_DETOUR_R, mob[1] + _math.sin(an) * P949_DETOUR_R
        ex = _math.dist(here[:2], (cx, cy)) + _math.dist((cx, cy), tgt[:2]) - _math.dist(here[:2], tgt[:2])
        if ex > P949_MAX_EXTRA or T.in_wet_nogo(map_, (cx, cy)) or _in_camp_zone(map_, (cx, cy)):
            continue
        if any(_math.dist((cx, cy), d[:2]) < _danger0.FRESH_R for d in fresh) or _near_strong_spot(party, (cx, cy), STRONG_SPOT_R):
            continue
        if _p949_seg_d((cx, cy), tgt, mob) < clear_r or _p949_seg_d(here, (cx, cy), mob) < min(clear_r, d_here - 2):
            continue
        if best is None or ex < best[0]:
            best = (ex, cx, cy)
    if best:
        log_every(a, f"p949det:{e.get('id')}", 30,
                  f"[P949] {e.get('name')}（{elv} 级，队伍最低 {lvl}）压在路线上，绕行点改到离它 {P949_DETOUR_R} 码的 "
                  f"({round(best[1])},{round(best[2])})（额外 {round(best[0])} 码）")
        return [(best[1], best[2], tgt[2])]
    blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
    if time.time() - blk["last"] > 60:
        blk["since"] = time.time()
    blk["last"] = time.time()
    if time.time() - blk["since"] > P949_BLOCK_S:
        log_every(a, "p949rel", 60, f"[P949] 拦了 {P949_BLOCK_S} 秒仍绕不开 {e.get('name')}，放行原逻辑")
        return None
    blk["block"] = True
    if time.time() - getattr(party, "_p491_t", 0) > 60:
        party._p491_t = time.time()
        party._trip_abort = (time.time(), f"P949 绕不开 {e.get('name')}（{elv} 级）")
    log_every(a, "p949blk", 60, f"[P949] {e.get('name')}（{elv} 级，队伍最低 {lvl}）压在路线上，离它 {P949_DETOUR_R} 码的绕行点都不行，"
                                f"先不走这一段（最多 {P949_BLOCK_S} 秒），取消行程换下一个目标")
    return []


def _lw_detour(a, x, y, z):
    """返回需要先走的绕行点列表（可能为空）。任何异常都当没有，不影响赶路。"""
    now = time.time()
    if now - getattr(a, "_lw_t", 0) < LW_EVERY_S or getattr(a, "_cancel", False):
        return []
    a._lw_t = now
    st = getattr(a, "_last_status", None) or {}
    life = (st.get("life") or {}).get("state")
    if life not in (None, "alive") or st.get("combat") or st.get("flying") or st.get("swimming"):
        return []
    here = _lib.pos(a)
    if _math.dist(here[:2], (x, y)) < LW_MIN_LEG:
        return []
    mem = _lw_member(a)
    party = getattr(mem, "_party", None) if mem else None
    lvl = min([m_.level for m_ in party.members if m_.level] or [st.get("level_num") or 1]) if party else (st.get("level_num") or 1)
    ents = _lib.look(a, limit=40)
    stealthed = "Stealth" in C._aura_names(st) if st else False
    threats = []
    sx, sy = x - here[0], y - here[1]
    sl2 = sx * sx + sy * sy or 1.0
    for e in ents:
        if e.get("kind") != "creature" or not e.get("alive", True) or e.get("reaction") != "hostile":
            continue
        if not e.get("aggressive") or not e.get("pos"):
            continue
        ml = e.get("level") or lvl
        if ml <= lvl - 6:
            continue                                     # 灰怪不会主动攻击
        r = T.aggro_radius(ml, lvl) + LW_MARGIN
        if stealthed:
            r = max(6, r * LW_STEALTH_FACTOR)
        px, py = e["pos"][0], e["pos"][1]
        t = max(0.0, min(1.0, ((px - here[0]) * sx + (py - here[1]) * sy) / sl2))
        cx, cy = here[0] + sx * t, here[1] + sy * t
        d = _math.hypot(px - cx, py - cy)
        if d < r:
            threats.append((t, d, r, e, (cx, cy)))
    if not threats:
        return []
    threats.sort(key=lambda z_: z_[0])
    t, d, r, e, (cx, cy) = threats[0]
    # 盗贼：脱战、会潜行、还没潜行，就先潜行（之后的判断按缩小的警戒圈）
    if mem is not None and mem.cls == "rogue" and not stealthed and mem.spell("Stealth") and not st.get("combat"):
        if mem.cast("Stealth"):
            log(a, f"[赶路观察] {e['name']}（{e.get('level')} 级）的警戒圈压在路线上，盗贼先潜行再过")
            r = max(6, r * LW_STEALTH_FACTOR)
            if d >= r:
                return []
    px, py = e["pos"][0], e["pos"][1]
    ux, uy = cx - px, cy - py
    n = _math.hypot(ux, uy)
    if n < 1.0:                                          # 怪正好在路线上：取路线的垂直方向
        n = _math.hypot(sx, sy) or 1.0
        ux, uy = -sy / n, sx / n
        n = 1.0
    # P687：绕行点半径 = 警戒 + max(LW_OFFSET, 怪的 spawndist)：怪在刷新点 spawndist 内游荡，固定 8 码会落在它的游荡圈里
    _sp687 = None
    _off = LW_OFFSET
    try:
        _sp687 = _danger0.spawn_of(st.get("map", 0) if isinstance(st, dict) else 0, (px, py))
        if _sp687:
            _off = max(LW_OFFSET, min(int(_sp687[2] or 0), 40))
    except Exception as ex687a:   # noqa: BLE001
        log_every(a, "p687err", 600, f"[P687] 取刷新点出错：{repr(ex687a)[:80]}")
    k = (r + _off) / n
    wx, wy = px + ux * k, py + uy * k
    extra = _math.dist(here[:2], (wx, wy)) + _math.dist((wx, wy), (x, y)) - _math.dist(here[:2], (x, y))
    # P949：怪比队伍最低高 ≥5 级（或在 P178 30 分钟内记的出没点 150 码内）压在路线上：绕行点改到离怪 ≥150 码；绕不开就拦下这一段（≤300 秒）并取消行程
    try:
        _r949 = _p949_detour(a, mem, party, e, lvl, here, (x, y, z), (px, py), (wx, wy), r)
        if _r949 is not None:
            return _r949
    except _lib.UnderAttack:
        raise
    except Exception as ex949:   # noqa: BLE001
        log_every(a, "p949err2", 600, f"[P949] 绕行判断出错：{repr(ex949)[:80]}")
    if extra > LW_MAX_EXTRA:
        # 用户 2026-11-25：绕不过去时也按全队战力评估。打得过就照原路线走、打过去；打不过（或要等人）就先不走这一段
        # （同 P441 的拦截，最多 300 秒），由刷怪 / 追队另选路线
        _act, _ptxt = _lw_power(a, e, ents)
        if _act in ("wait", "skip"):
            _blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
            if time.time() - _blk["last"] > 60:
                _blk["since"] = time.time()
            _blk["last"] = time.time()
            if time.time() - _blk["since"] <= 300:
                _blk["block"] = True
                log_every(a, f"lw_pw_noway:{e.get('id')}", 60,
                          f"[赶路战力] {e['name']}（{e.get('level')} 级）压在路线上、绕路要多走 {round(extra)} 码，{_ptxt}，"
                          f"{'要等掉队的人到齐' if _act == 'wait' else '全队都打不过'}，先不走这一段（最多 300 秒）")
                return []
        log_every(a, f"lw_noway:{e.get('id')}", 60,
                  f"[赶路观察] {e['name']}（{e.get('level')} 级，警戒 {round(r)} 码）压在路线上，绕路要多走 {round(extra)} 码，照原路线走"
                  + (f"（{_ptxt}，打得过）" if _act == "go" else ""))
        return []
    # P507：07:24:17 绕行点 (-9458,-2164) 落在 Redridge 湖框（T.WET_NOGO）里，赶路绕怪不能把人绕进湖。
    # 绕行点在框内：换另一侧（以怪为圆心、同半径 8 个方向里不在框内、额外路程不超限、离原点最近的），都不行就照原路线走
    _map507 = st.get("map", 0) if isinstance(st, dict) else 0
    if T.in_wet_nogo(_map507, (wx, wy)):
        _alt507 = None
        for _k in range(8):
            _an = _k * _math.pi / 4
            _bx, _by = px + _math.cos(_an) * (r + _off), py + _math.sin(_an) * (r + _off)
            if T.in_wet_nogo(_map507, (_bx, _by)):
                continue
            _bex = _math.dist(here[:2], (_bx, _by)) + _math.dist((_bx, _by), (x, y)) - _math.dist(here[:2], (x, y))
            if _bex > LW_MAX_EXTRA:
                continue
            if _alt507 is None or _bex < _alt507[0]:
                _alt507 = (_bex, _bx, _by)
        if _alt507 is None:
            log_every(a, f"lw_p507:{e.get('id')}", 60,
                      f"[P507] 绕行点 ({round(wx)},{round(wy)}) 在 Redridge 湖框（WET_NOGO）里，另一侧也不行")
            # P556：原来「照原路线走」，11-26 11:15 / 16:17 两次之后团灭。绕不开就拒绝这一段：同 P441 让 _walk_live 不走
            # （最多拦 300 秒，之后放行，避免永远原地不动）并取消在途行程，由选点 / 追队换目标；自己已在湖框里时照旧放行（先走出框）
            try:
                # P510：06:58:47 / 06:59:00 撤退的人站在湖框矩形里的岸上（z≥60），旧判断按矩形当「已在湖里」放行，照原路线进水，
                # 之后 06:59:11 起水中被杀；改成只有人真在水里（z<60）才放行，在岸上就拒绝这一段
                if not T.in_wet_water(_map507, here):
                    log_every(a, "p510lw", 60, f"[P510] 绕行点在湖框里、另一侧也不行，我在岸上（z={round(here[2], 1)}），不进水，拒绝这一段")
                    _blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
                    if time.time() - _blk["last"] > 60:
                        _blk["since"] = time.time()
                    _blk["last"] = time.time()
                    if time.time() - _blk["since"] <= 300:
                        _blk["block"] = True
                        _pt = getattr(_lw_member(a), "_party", None)
                        if _pt is not None and time.time() - getattr(_pt, "_p491_t", 0) > 60:
                            _pt._p491_t = time.time()
                            _pt._trip_abort = (time.time(), f"P556 绕行点在湖框 ({round(wx)},{round(wy)})")
                        log_every(a, "p556lw", 60, f"[P556] 绕行点在湖框里且另一侧也不行，不照原路线走，先不走这一段（最多拦 300 秒），换目标")
            except Exception as ex556:   # noqa: BLE001
                log_every(a, "p556lwerr", 600, f"[P556] 绕行拒绝出错：{repr(ex556)[:80]}")
            return []
        log_every(a, f"lw_p507b:{e.get('id')}", 60,
                  f"[P507] 绕行点 ({round(wx)},{round(wy)}) 在湖框里，改绕到 ({round(_alt507[1])},{round(_alt507[2])})（额外 {round(_alt507[0])} 码）")
        wx, wy = _alt507[1], _alt507[2]
    # P593：01:36:47 绕行点 (-10614,351) 离 5 分钟前的死亡点 9 码，01:37:27 又死一人。绕行点离 5 分钟内的死亡点 <60 码时，
    # 以怪为圆心取 8 个方向，选离所有刚死点 ≥60 码、额外路程不超限、不在湖框、离原点最近的；都不行就照旧
    try:
        _fd593 = _danger0.fresh_deaths(_map507)
        # P687：死亡点离怪的刷新点 ≤30 码，说明人是死在怪的家门口；绕行半径已 ≥ 警戒 + spawndist，不再让这些点整圈否决所有方向
        _fd_all687 = _fd593
        if _sp687:
            _fd593 = [d for d in _fd593 if _math.dist(d[:2], _sp687[:2]) > 30]
        if _fd593 and any(_math.dist((wx, wy), d[:2]) < _danger0.FRESH_R for d in _fd593):
            _b593 = None
            for _k593 in range(8):
                _an593 = _k593 * _math.pi / 4
                _cx593, _cy593 = px + _math.cos(_an593) * (r + _off), py + _math.sin(_an593) * (r + _off)
                if T.in_wet_nogo(_map507, (_cx593, _cy593)) or any(_math.dist((_cx593, _cy593), d[:2]) < _danger0.FRESH_R for d in _fd593):
                    continue
                _ex593 = _math.dist(here[:2], (_cx593, _cy593)) + _math.dist((_cx593, _cy593), (x, y)) - _math.dist(here[:2], (x, y))
                if _ex593 <= LW_MAX_EXTRA and (_b593 is None or _ex593 < _b593[0]):
                    _b593 = (_ex593, _cx593, _cy593)
            if _b593:
                log_every(a, "p593lw", 30, f"[P593] 绕行点 ({round(wx)},{round(wy)}) 离 5 分钟内的死亡点 <{_danger0.FRESH_R} 码，"
                          f"改绕到 ({round(_b593[1])},{round(_b593[2])})（额外 {round(_b593[0])} 码）")
                wx, wy = _b593[1], _b593[2]
            else:
                log_every(a, "p593lwn", 30, f"[P593] 绕行点 ({round(wx)},{round(wy)}) 离 5 分钟内的死亡点 <{_danger0.FRESH_R} 码，另外 7 个方向也不行，照旧")
                # P687：怪比队伍最低等级高 ≥2 且 5 分钟内在其 60 码内刚死过人，照旧就是从怪身边过：同 P556 拒绝这一段
                # （最多拦 300 秒），取消在途行程换目标；其余情况仍照旧
                # P687 复查：13:49:39 Blackrock Outrunner / Grunt 等级不高于队伍，旧闸「高 ≥2 级」没进分支，14 秒后再死。
                # 8 个方向都被刚死的点否决本身就说明这一带在杀人，不再限怪等级；死亡点离怪或离绕行点 <60 码都算
                if any(_math.dist((px, py), d[:2]) < 60 or _math.dist((wx, wy), d[:2]) < 60 for d in _fd_all687):
                    _blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
                    if time.time() - _blk["last"] > 60:
                        _blk["since"] = time.time()
                    _blk["last"] = time.time()
                    if time.time() - _blk["since"] <= 300:
                        _blk["block"] = True
                        _pt = getattr(_lw_member(a), "_party", None)
                        if _pt is not None and time.time() - getattr(_pt, "_p491_t", 0) > 60:
                            _pt._p491_t = time.time()
                            _pt._trip_abort = (time.time(), f"P687 绕不开 {e.get('name')}")
                        log_every(a, "p687lw", 60, f"[P687] {e['name']}（{e.get('level')} 级）60 码内 5 分钟内刚死过人，绕行点都不行，"
                                  f"不照旧从它身边过，先不走这一段（最多 300 秒），换目标")
                        return []
    except Exception as ex593:   # noqa: BLE001
        log_every(a, "p593lwerr", 600, f"[P593] 绕行点避让出错：{repr(ex593)[:80]}")
    # P402：07:29:32 绕到 (-11396,1777)，离同群其它怪 25 码，两分钟后 5 人死在这里。绕行点 45 码内还有别的
    # 活着的非灰色敌对怪（不只是被绕的那一只）就不绕，照原路线走（怪群由 P309 的赶路遇怪群撤退处理）
    try:
        _other = [o for o in ents if o.get("kind") == "creature" and o.get("alive", True) and o is not e
                  and o.get("reaction") == "hostile" and o.get("pos") and (o.get("level") or lvl) > lvl - 6
                  and _math.hypot(o["pos"][0] - wx, o["pos"][1] - wy) < 45]
    except Exception:   # noqa: BLE001
        _other = []
    # P780：原绕行点落在营地 / 冻结圈内（09:28:35 a1 绕到 (-3507,-2310) 圈内，09:30:07 死在 (-3471,-2334)）：放弃该点，下面按 8 方向换圈外点
    _zone780 = False
    try:
        _zone780 = bool(_in_camp_zone(_map507, (wx, wy)) and (not _in_camp_zone(_map507, here[:2])
                                                              or _p802_deeper(_map507, here[:2], (wx, wy))))   # P802：已在圈内时，往圈心更深处绕也算
        if _zone780 and _in_camp_zone(_map507, here[:2]):
            log_every(a, "p802lw", 60, f"[P802] 我已在营地 / 冻结圈内，绕行点 ({round(wx)},{round(wy)}) 更靠近圈心，换圈外点")
    except Exception:   # noqa: BLE001
        _zone780 = False
    if _other or _zone780:
        # P402 第二步：09:15–09:40 又 6 次「不绕，照原路线走」，09:16、09:26 两次死亡都在其后 15 秒内。先换绕行点：
        # 以怪为圆心、同一半径取 8 个方向，选 45 码内敌对怪最少且额外路程不超限的点；找到 0 只的才绕，找不到才照原路线走
        _best = None
        try:
            for _k8 in range(8):
                _ang = _k8 * _math.pi / 4
                _ax, _ay = px + _math.cos(_ang) * (r + _off), py + _math.sin(_ang) * (r + _off)
                _ex = _math.dist(here[:2], (_ax, _ay)) + _math.dist((_ax, _ay), (x, y)) - _math.dist(here[:2], (x, y))
                if _ex > LW_MAX_EXTRA or T.in_wet_nogo(_map507, (_ax, _ay)):
                    continue
                if any(_math.dist((_ax, _ay), d[:2]) < _danger0.FRESH_R for d in _danger0.fresh_deaths(_map507)):
                    continue                                 # P593：P402 换点也不落在刚死的点旁
                if _in_camp_zone(_map507, (_ax, _ay)):
                    continue                                 # P780：P402 换点不落在营地 / 冻结圈内（09:28 绕到 (-3507,-2310) 圈内）
                _n8 = sum(1 for o in ents if o.get("kind") == "creature" and o.get("alive", True) and o is not e
                          and o.get("reaction") == "hostile" and o.get("pos") and (o.get("level") or lvl) > lvl - 6
                          and _math.hypot(o["pos"][0] - _ax, o["pos"][1] - _ay) < 45)
                if _best is None or (_n8, _ex) < (_best[0], _best[1]):
                    _best = (_n8, _ex, _ax, _ay)
        except Exception:   # noqa: BLE001
            _best = None
        if _best and _best[0] == 0:
            wx, wy = _best[2], _best[3]
            _other = []
            log_every(a, f"lw_p402b:{e.get('id')}", 60,
                      f"[P402] 原绕行点 45 码内有敌对怪，改绕到 ({round(wx)},{round(wy)})（45 码内 0 只敌对怪，额外 {round(_best[1])} 码）")
        elif _zone780:
            # P780：原绕行点在圈内、8 个方向也找不到圈外干净点：不进圈，拦下这一段（最多 300 秒，同 P687），换目标
            try:
                _blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
                if time.time() - _blk["last"] > 60:
                    _blk["since"] = time.time()
                _blk["last"] = time.time()
                if time.time() - _blk["since"] <= 300:
                    _blk["block"] = True
                    _pt = getattr(_lw_member(a), "_party", None)
                    if _pt is not None and time.time() - getattr(_pt, "_p491_t", 0) > 60:
                        _pt._p491_t = time.time()
                        _pt._trip_abort = (time.time(), f"P780 绕行点在冻结圈 ({round(wx)},{round(wy)})")
                    log_every(a, "p780lw", 60, f"[P780] 绕行点 ({round(wx)},{round(wy)}) 在营地 / 冻结圈内、圈外也找不到干净的换点，"
                                               f"不进圈，先不走这一段（最多 300 秒），换目标")
                    return []
            except Exception as ex780:   # noqa: BLE001
                log_every(a, "p780lwerr", 600, f"[P780] 绕行点圈检查出错：{repr(ex780)[:80]}")
    if _other:
        # 用户 2026-11-25：怪群拦路先按全队战力评估。在场的人打得过（没有高级 / 稀有）就照原路线走过去、打过去
        # （遭遇后由 P309 的战力评估接着处理），不再因为「≥4 只」一律拦下绕开 / 取消行程
        # P591：02:01 复活虚弱者（办事赶路）P402「不绕，照原路线走」穿 2 只怪，20 秒内连死。走路的人在虚弱期内不放行：
        # 同 P441 拦下这一段（最多 300 秒，虚弱最多 10 分钟），不评估「打得过」
        _sick591 = False
        try:
            _m591 = _lw_member(a)
            _sick591 = bool(_m591 and res_sick_left(_m591) > 0)
        except Exception:   # noqa: BLE001
            _sick591 = False
        # P951：单人追队（离队长 >100 码）、队伍最低 ≤25 级、怪 ≥队伍最低−1 级时同虚弱期：拦下这一段（最多 300 秒），不穿怪群
        # （16:12 法师追队穿 24 级怪 30 秒死）。队伍最低 >25 级自动失效
        _solo951 = False
        try:
            _m951 = _lw_member(a)
            _pt951 = getattr(_m951, "_party", None)
            if _m951 is not None and _pt951 is not None and _m951 is not _pt951.leader and dist(_m951.pos, _pt951.leader.pos) > 100:
                _lv951 = min((x.level or 99) for x in _pt951.members if _alive(x))
                if _lv951 <= 25 and (e.get("level") or lvl) >= _lv951 - 1:
                    _solo951 = True
                    log_every(a, "p951lw", 60, f"[P951] 单人追队（离队长 {round(dist(_m951.pos, _pt951.leader.pos))} 码），队伍最低 {_lv951} 级，"
                                               f"绕行点 45 码内 {len(_other)} 只敌对怪，不照原路线穿，先不走这一段（最多拦 300 秒）")
        except Exception as ex951:   # noqa: BLE001
            log_every(a, "p951lwerr", 300, f"[P951] 追队检查出错：{repr(ex951)[:80]}")
        _sick591 = _sick591 or _solo951
        _act, _ptxt = _lw_power(a, e, ents) if (len(_other) >= 4 and not _sick591) else (None, "")
        if _act == "go" and e.get("pos") and _in_camp_zone(_map507, (e["pos"][0], e["pos"][1])):
            # P532（用户 2026-11-25）：20:53 赶路战力判打得过，照原路线穿过山坡圈里的 Blackrock 怪群，20:54 两人死。
            # 拦路的怪群在营地危险区（含山坡圈）里时不打过去，按下面 P441 的规则拦下
            log_every(a, f"lw_pw_camp:{e.get('id')}", 60,
                      f"[P532] 路上 {e['name']} 一带怪群在营地危险区里，{_ptxt}，不打过去")
            _act = "camp"
        # P749：同一绕行点 P402「不绕，照原路线走」与 P441「不照原路线硬闯」同秒相反（23:24:56 a3）。P441 会拦时（≥4 只或虚弱期且战力不放行）
        # 只出 P441 一条结论，P402 只在真的照原路线走时写
        if not ((len(_other) >= 4 or _sick591) and _act != "go"):
            log_every(a, f"lw_p402:{e.get('id')}", 60,
                      f"[P402] 绕行点 ({round(wx)},{round(wy)}) 45 码内还有 {len(_other)} 只敌对怪（{_other[0].get('name')} 等），不绕，照原路线走")
        if _act == "go":
            log_every(a, f"lw_pw_go:{e.get('id')}", 60,
                      f"[赶路战力] 路上 {e['name']} 一带怪群拦路，{_ptxt}，打得过，照原路线走、打过去")
            return []
        if _act:
            log_every(a, f"lw_pw_no:{e.get('id')}", 60,
                      f"[赶路战力] 路上 {e['name']} 一带怪群拦路，{_ptxt}，"
                      f"{'要等掉队的人到齐' if _act == 'wait' else '全队都打不过'}，不硬闯")
        # P441：15:57–16:01 在 Westfall (-11100,1500) 这样 7 只怪的营地边「不绕，照原路线走」，3 人连死，复活后又走同一点。
        # 45 码内 ≥4 只非灰色敌对怪时不再放行：登记成高级怪出没点（刷怪 / 追队 / 路线选点避开 30 分钟），
        # 并让 _walk_live 这一步不走（最多挡 300 秒，之后放行，避免队伍永远原地不动）
        if len(_other) >= 4 or _sick591:
            if _sick591 and len(_other) < 4:
                log_every(a, "p591lw", 60, f"[P591] 复活虚弱期，绕行点 ({round(wx)},{round(wy)}) 45 码内 {len(_other)} 只敌对怪，不照原路线走，先不走这一段（最多拦 300 秒）")
            _blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
            if time.time() - _blk["last"] > 60:
                _blk["since"] = time.time()                  # 上次拦截已过 60 秒，重新计时
            _blk["last"] = time.time()
            if time.time() - _blk["since"] <= 300:
                _blk["block"] = True
                try:
                    _mem = _lw_member(a)
                    if len(_other) >= 4:      # P591：虚弱期拦的 1–3 只怪不登记成怪群出没点
                        if _act != "go":
                            _p836_note_swarm(getattr(_mem, "_party", None), (wx, wy), f"绕行点 45 码内 {len(_other)} 只敌对怪")      # P836
                        _note_strong_alert(getattr(_mem, "_party", None), (wx, wy, z), "怪群")
                        if _act != "go":      # P905：怪群 ≥5 只且全队打不过：登记怪群点，队长发一次撤退，顺手打 / 强制攻击读它
                            _p905_arm(getattr(_mem, "_party", None), (wx, wy), len(_other), a)
                except Exception:   # noqa: BLE001
                    pass
                # P491：00:44:34 补接行程发出后 00:44:36 P402 / P441 同时触发，路线没取消，队长仍进营地，3 人死。
                # P441 触发时同 P489 一样登记「行程取消」：在途的「全队去 X 接 / 交」行程（_follow_travel / gather / at_npc）
                # 下一轮检查就取消，目的 NPC 记入 _npc_skip 30 分钟，不再沿原路线进怪群
                try:
                    _mm = _lw_member(a)
                    _pt = getattr(_mm, "_party", None)
                    # 用户 2026-11-28「为啥是走过去，没飞行点？」：19:33–19:42 盗贼在 1900 码外的赤脊山复活虚弱，
                    # 每次被 2 只怪拦路（P591 分支）都登记全队「行程取消」，队长在艾尔文森林去 Dungar Longdrink 的行程被连取消 3 次。
                    # 只有队长本人、或离队长 150 码内的人碰到 ≥4 只的怪群才取消全队行程；虚弱期 1–3 只只拦他自己
                    _near_ld = _pt is not None and _mm is not None and (_mm is _pt.leader or dist(_mm.pos, _pt.leader.pos) <= 150)
                    if _pt is not None and len(_other) >= 4 and _near_ld and time.time() - getattr(_pt, "_p491_t", 0) > 60:
                        _pt._p491_t = time.time()
                        _pt._trip_abort = (time.time(), f"P441 怪群拦路 ({round(wx)},{round(wy)}) {len(_other)} 只")
                        log(a, f"[P491] 绕行点 45 码内 {len(_other)} 只敌对怪，取消在途的长途行程，目的地 30 分钟内不再去")
                except Exception:   # noqa: BLE001
                    pass
                log_every(a, "p441", 60,
                          f"[P441] 绕行点 ({round(wx)},{round(wy)}) 45 码内 {len(_other)} 只敌对怪，不照原路线硬闯，"
                          f"先不走这一段（最多拦 300 秒），刷怪 / 追队选点避开此处")
        return []
    # P763：Bellygrub (-9289,-1911) 三次打死单独潜行绕过去的盗贼（绕行点离怪 ~21 码）。怪在静态危险圈（TRAIL_AVOID_ZONES）里时：
    # ② 绕行点落在圈内就换另一侧（8 个方向里不在圈 / 湖框、额外路程不超限、离原点最近的）；
    # ① 怪在路线 ≤10 码或绕行点离怪 <30 码、且本人 40 码内没有 ≥2 个队友：不单独绕，同 P441 拦下这一段（最多 300 秒），由队长带人拉
    try:
        _z763 = next(((c_, r_) for c_, r_ in _lib.TRAIL_AVOID_ZONES if _map507 == 0 and _math.dist((px, py), c_) <= r_), None)
        if _z763:
            _in763 = lambda bx, by: any(_math.dist((bx, by), c_) <= r_ for c_, r_ in _lib.TRAIL_AVOID_ZONES)   # noqa: E731
            if _in763(wx, wy):
                _alt763 = None
                for _k763 in range(8):
                    _an763 = _k763 * _math.pi / 4
                    _bx763, _by763 = px + _math.cos(_an763) * (r + _off), py + _math.sin(_an763) * (r + _off)
                    if _in763(_bx763, _by763) or T.in_wet_nogo(_map507, (_bx763, _by763)):
                        continue
                    _ex763 = _math.dist(here[:2], (_bx763, _by763)) + _math.dist((_bx763, _by763), (x, y)) - _math.dist(here[:2], (x, y))
                    if _ex763 <= LW_MAX_EXTRA and (_alt763 is None or _ex763 < _alt763[0]):
                        _alt763 = (_ex763, _bx763, _by763)
                if _alt763:
                    log_every(a, f"p763alt:{e.get('id')}", 60, f"[P763] 绕行点 ({round(wx)},{round(wy)}) 在危险圈内，换另一侧 ({round(_alt763[1])},{round(_alt763[2])})")
                    wx, wy = _alt763[1], _alt763[2]
            _pt763 = getattr(mem, "_party", None) if mem else None
            _near763 = sum(1 for _m763 in (_pt763.members if _pt763 else []) if _m763 is not mem
                           and _math.dist(_m763.pos[:2], here[:2]) <= 40)
            if (d <= 10 or _math.dist((wx, wy), (px, py)) < 30 or _in763(wx, wy)) and _near763 < 2:
                _blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
                if time.time() - _blk["last"] > 60:
                    _blk["since"] = time.time()
                _blk["last"] = time.time()
                if time.time() - _blk["since"] <= 300:
                    _blk["block"] = True
                    log_every(a, f"p763:{e.get('id')}", 60,
                              f"[P763] {e['name']}（{e.get('level')} 级）在危险圈内、离路线 {round(d)} 码，我 40 码内只有 {_near763} 个队友，"
                              f"不单独绕过去，先不走这一段（最多拦 300 秒），等队长带人")
                    return []
    except Exception as ex763:   # noqa: BLE001
        log_every(a, "p763err", 600, f"[P763] 检查出错：{repr(ex763)[:100]}")
    log_every(a, f"lw:{e.get('id')}", 30,
              f"[赶路观察] {e['name']}（{e.get('level')} 级，警戒 {round(r)} 码）压在路线上"
              f"（最近 {round(d)} 码），先绕到 ({round(wx)},{round(wy)}) 再继续")
    return [(wx, wy, z)]


_lib._walk_orig = getattr(_lib, "_walk_orig", None) or _lib._walk


def _walk_live(a, x, y, z, tol, timeout):
    try:
        _b441 = a.__dict__.get("_p441")
        if _b441:
            _b441["block"] = False
        _wps = _lw_detour(a, x, y, z)
        if _b441 and _b441.get("block"):
            # P441：怪群拦路。设 _lethal_route 让 nav_goto 不改走服务器寻路（同一条路），返回「没走动」的剩余距离
            a._lethal_route = time.time()
            time.sleep(1)
            return _math.dist(_lib.pos(a)[:2], (x, y))
        for wp in _wps:
            _lib._walk_orig(a, wp[0], wp[1], wp[2], 4, 25)
    except _lib.UnderAttack:
        # P353：_lib._walk 用 UnderAttack 通知「被打 / 队友在打，交回 tick」，原来被下面的 except Exception 吞掉，
        # 之后还走完原路线（16:14:03 出错后 16:14:04–12 又连续 4 次「停下来协助」）。直接往上抛
        raise
    except Exception as ex:   # noqa: BLE001
        log_every(a, "lw_err", 600, f"[赶路观察] 出错：{repr(ex)[:100]}")
    return _lib._walk_orig(a, x, y, z, tol, timeout)


_lib._walk = _walk_live


def _pre_plan(m, party, e):
    """开战前：目标 + 它周围 12 码内会被一起拉来的怪，先排好分工（集火 / 分控 / 打断 / 治疗优先）。"""
    ents = m.look(limit=50)
    tp = e.get("pos")
    near = [o for o in ents if o["id"] != e["id"] and T.hostile_alive(o) and o.get("pos") and tp
            and dist(o["pos"], tp) <= 12 and not T.is_bad(o["id"])]
    enemies = [e] + near
    b = RC.book(party)
    roles = RC.ensure_roles(party)
    plan = b.fight_plan(party.members, roles, enemies, e["id"], T.cc_allowed)
    plan = RC._fix_cc(party, plan, {}, enemies, e["id"])
    party.plan = plan
    names = {x["id"]: x["name"] for x in enemies}
    parts = [f"集火 {e['name']}"]
    if near:
        parts.append(f"周围还有 {len(near)} 只（{'、'.join(x['name'] for x in near[:3])}）")
    for n_, (tid, spell) in (plan.get("cc") or {}).items():
        parts.append(f"{n_} 用 {spell} 控制 {names.get(tid, '?')}")
    if plan.get("interrupter"):
        parts.append(f"{plan['interrupter']} 负责打断")
    pl = T.choose_puller(party)
    parts.append(f"{pl.name if pl else '坦克'} 拉怪")
    log(m.a, "[开战前分工] " + "；".join(parts))


_hunt_raw_pp = hunt


def hunt(m, party, e):  # noqa: F811 — 开战前先排分工
    try:
        if e and not _avoid_pull_peek(m, party, e):
            _pre_plan(m, party, e)
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "preplan_err", 600, f"[开战前分工] 出错：{repr(ex)[:100]}")
    return _hunt_raw_pp(m, party, e)


def _avoid_pull_peek(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._avoid_pull_peek(*a, **k)


# ---------------- 杂事降级：经验停滞时专心做任务（用户 2026-11-23「按这个建议改：杂事降级、先交已完成的任务」）----------------
# 近 FOCUS_WIN_S 秒队长的经验涨幅不到 FOCUS_XP_MIN 就进入「专心做任务」：暂缓这些和任务无关的专程行程——
# 炉石改绑（hearth_to_quests）、买包行程（group_bag_trip）、存银行（group_bank）、分材料 / 练专业（group_materials）；
# 修理 / 清包行程只在「装备快坏（<15%）或坏了」时才去，而且最近的修理商要在 FOCUS_REPAIR_R 码内，否则推迟 20 分钟
# （16:57 的修理行程选了 1497 码外 Goldshire 的 Corina Steele，8 分钟没走到，路上全队团灭）。
# 路过城镇顺手做的事（town_repair / town_bank / 邮箱）不受影响。经验涨回去就自动恢复。
FOCUS_WIN_S = 1800
FOCUS_XP_MIN = 500
FOCUS_REPAIR_R = 700
FOCUS_TOWN_R = 400


def _focus_mode(party):
    c = party.__dict__.get("_fm")
    now = time.time()
    if c and now - c[0] < 60:
        return c[1]
    val = False
    try:
        import sqlite3 as _sq
        db = _sq.connect("file:" + _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),
                                                 "metrics", "metrics.db") + "?mode=ro", uri=True)
        try:
            since = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(now - FOCUS_WIN_S + 8 * 3600))
            r = db.execute("SELECT MIN(total_xp), MAX(total_xp), COUNT(*) FROM char_samples WHERE name=? AND ts>=?",
                           (party.leader.name, since)).fetchone()
        finally:
            db.close()
        if r and r[2] and r[2] >= 20:                    # 窗口里至少有 10 分钟的采样才判断
            val = (r[1] - r[0]) < FOCUS_XP_MIN
    except Exception:   # noqa: BLE001
        val = False
    prev = c[1] if c else None
    party._fm = (now, val)
    if val != prev:
        log(party.leader.a, "[专心做任务] " + (
            f"近 {FOCUS_WIN_S // 60} 分钟队长经验涨幅不到 {FOCUS_XP_MIN}，暂缓炉石改绑 / 买包 / 存银行 / 练专业，修理只在装备快坏且修理商 {FOCUS_REPAIR_R} 码内才专程去"
            if val else "经验恢复，杂事恢复正常"))
    return val


def _fm_skip(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._fm_skip(*a, **k)


_hearth_to_quests_raw_fm = hearth_to_quests


def hearth_to_quests(m, party):  # noqa: F811
    if _fm_skip(m, party, "为任务中心改绑炉石"):
        return False
    return _hearth_to_quests_raw_fm(m, party)


_group_bag_trip_raw_fm = group_bag_trip


def group_bag_trip(m, party):  # noqa: F811
    # P383：队伍已在商人 FOCUS_TOWN_R 码内（本来就在城里）时买包不算专程，不暂缓（23:19 / 23:40 两人 56/56、各约 90 金仍被暂缓）
    try:
        _in_town = any(dist(m.pos, pos) <= FOCUS_TOWN_R for _n, pos in world.npcs_with_role(m.map, "vendor"))
    except Exception:   # noqa: BLE001
        _in_town = False
    if _in_town and _focus_mode(party):
        log_every(m.a, "fm:bagtown", 600, "[专心做任务] 队伍已在商人旁，顺手买背包，不暂缓")
        return _group_bag_trip_raw_fm(m, party)
    if _fm_skip(m, party, "专程买背包"):
        return False
    return _group_bag_trip_raw_fm(m, party)


_group_bank_raw_fm = group_bank


BAG_STUCK_S = 1800      # 用户 2026-11-25「为什么法师背包满了没有回主城清理」：背包 0 格持续这么久就去银行


def _bag_stuck(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._bag_stuck(*a, **k)


def group_bank(m, party):  # noqa: F811
    # 用户 2026-11-25：11-25 02:14–05:13 法师背包 64/64 三个小时，包里是布、线、配方（都能存银行），没有垃圾可丢。
    # 「背包满不专程回城」（11-23）+「专心做任务暂缓去银行」两条一起，04:36 在湖畔镇商人卖完后去银行那步被暂缓，
    # 之后一直满着：交不了 Keeper of the Flame（Flask of Oil 在银行）、收不了附魔配方。
    # 背包 0 格持续 30 分钟、有东西能存的人在，就不按「专心做任务」暂缓（银行太远 / 路线太险 / 30 分钟一次的限制照旧）
    stuck = _bag_stuck(party)
    if stuck and time.time() < _bank_full_until(party):
        # P708：仓库满的冷却中，只写一行说明，不再打「去银行存仓」（原来日志说去、_group_bank_raw_fm 里 P384 却直接 return False）
        log_every(m.a, "bagstuck_bank", 1800, f"[P708][背包满] {'、'.join(stuck)} 背包满了，但仓库已满（P384 冷却中），不去银行")
        return False
    if stuck:
        log_every(m.a, "bagstuck_bank", 600, f"[背包满] {'、'.join(stuck)} 背包满了 30 分钟以上，有能存银行的东西，"
                                             "不按「专心做任务」暂缓，去银行存仓")
        return _group_bank_raw_fm(m, party)
    if _fm_skip(m, party, "专程去银行存仓"):
        return False
    return _group_bank_raw_fm(m, party)


_group_materials_raw_fm = group_materials


def group_materials(m, party):  # noqa: F811
    if _fm_skip(m, party, "分材料 / 练专业"):
        return None
    return _group_materials_raw_fm(m, party)


_group_cleanup_raw_fm = group_cleanup


def group_cleanup(m, party):  # noqa: F811
    """专心做任务时：清包只在「装备快坏 / 坏了」才去，且最近的修理商要在 FOCUS_REPAIR_R 码内；否则推迟 20 分钟。"""
    try:
        # 用户 2026-11-27 00:00「附近有商人清理背包垃圾」：control.json {"sell_now": true} 时不按专心做任务暂缓，
        # 直接去最近的商人卖垃圾 / 修理（SELL_NOW_R 码内有商人才去）
        if time.time() < getattr(party, "_sell_now_until", 0):
            log_every(m.a, "sell_now", 120, "[清包] 用户要求：附近有商人，先去卖垃圾清背包")
            return _group_cleanup_raw_fm(m, party)
        # P380：队伍已在商人 FOCUS_TOWN_R 码内（本来就在城里）时暂缓不适用，顺手卖垃圾 / 修理；暂缓只管「专程回城」
        in_town = any(dist(m.pos, pos) <= FOCUS_TOWN_R for _n, pos in world.npcs_with_role(m.map, "vendor"))
        if in_town and _focus_mode(party):
            log_every(m.a, "fm:town", 600, "[专心做任务] 队伍已在商人旁，顺手清包 / 修理，不暂缓")
        if not in_town and _focus_mode(party):
            critical = [x for x in party.members if getattr(x, "_repair_now", False) or getattr(x, "_dur_broken", 0)]
            near = False
            if critical:
                for name, pos in world.npcs_with_role(m.map, "vendor"):
                    if "repair" in (world._mem["npcs"].get(f"{m.map}:{name}", {}).get("roles") or []) \
                            and dist(m.pos, pos) <= FOCUS_REPAIR_R:
                        near = True
                        break
            if not near:
                party.cleanup = False
                party.force_sell = False
                party.last_cleanup_try = time.time() + 1200
                for x in critical:
                    x._repair_now = False                 # 20 分钟后 leader_tick 会按耐久重新判断
                log_every(m.a, "fm:cleanup", 600,
                          "[专心做任务] 暂缓回城清包 / 修理" + ("（最近的修理商超过 %d 码）" % FOCUS_REPAIR_R if critical else ""))
                return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "fm_cleanup_err", 600, f"[专心做任务] 判断出错：{repr(ex)[:100]}")
    return _group_cleanup_raw_fm(m, party)


# ---------------- 跑图时顺手打任务怪（用户 2026-11-25「赤脊山炖肉，这个秃鹫好像是分布非常散，如果跑图的时候，
# 100码内看到，就主动靠近去杀他」）----------------
# 赶路（任何行程：去交任务、接任务、换区、去刷新点）时，队长 OPP_R 码内看到队里未完成任务要的怪（kill 目标，或收集物品的掉落来源，
# Q.objective_targets：Dire Condor → Tough Condor Meat），就停下来过去打。打不过的不去：高级 / 稀有 / 精英、全队战力评估不是 go、
# 在湖框里、营地危险区里 30 分钟内死过人。同一只怪试过一次 OPP_RETRY_S 秒内不再追。
OPP_R = 100
OPP_RETRY_S = 180
OPP_EVERY_S = 3
P797_TEAM_R = 60      # P797：顺手打时队员离队长超过这么远就不触发
P797_RETRY_S = 30     # P797：被否决的怪这么久内不再触发


def _opp_names(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._opp_names(*a, **k)


def _opp_target(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._opp_target(*a, **k)


def _opp_hunt(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._opp_hunt(*a, **k)




def _bh_l_opp(m, party):  # 行为：跑图时顺手打任务怪
    try:
        if _opp_hunt(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "opp_err", 600, f"[顺手打] 出错：{repr(ex)[:100]}")
    return False


_walk_raw_opp = _lib._walk


def _walk_opp(a, x, y, z, tol, timeout):
    """队长赶路的每一段出发前：100 码内有值得顺手打的任务怪，就交回 leader_tick（它最前面的 _opp_hunt 会过去打）。"""
    try:
        mem = _lw_member(a)
        party = getattr(mem, "_party", None) if mem else None
        if party is not None and mem is party.leader and not party.cleanup \
                and time.time() - a.__dict__.get("_opp_walk_t", 0) >= OPP_EVERY_S:
            a._opp_walk_t = time.time()
            e, title = _opp_target(mem, party)
            if e:
                log_every(a, f"oppw:{e['id']}", 60, f"[顺手打] 赶路时看到 {e['name']}（{round(e.get('distance') or 0)} 码，"
                                                  f"[{title}] 要的），停下来去打")
                raise _lib.UnderAttack()
    except _lib.UnderAttack:
        raise
    except Exception as ex:   # noqa: BLE001
        log_every(a, "oppw_err", 600, f"[顺手打] 赶路检查出错：{repr(ex)[:100]}")
    return _walk_raw_opp(a, x, y, z, tol, timeout)


if getattr(_lib._walk, "__name__", "") != "_walk_opp":
    _lib._walk = _walk_opp


# ---------------- 卡住自动 unstuck（用户 2026-11-25「任务好像有卡在原地的」「圣骑士卡住了」「请使用 unstuck 工具脱困」）----------------
# 21:45–22:01 队长在 (-9835,-2053,161)、四个队员叠在 (-9841,-2035,181)，双方 path_plan 都是 no_path，队长「队员掉队，原地等」16 分钟。
# 原来的 P415 只管「去刷新点走不动」。这里队长每 STUCK_POLL_S 秒看一次全队：脱战、活着、不在飞行 / 交通工具上的人，
# 位置 STUCK_S 秒没动过 5 码、离队长 >STUCK_SEP 码、从他那里到队长 path_plan 是 no_path（队长自己则看到队员们的中心），
# 就先向前跳 3 次、还不动就用服务器 unstuck（服务器 10 分钟冷却，这里同一个人也 10 分钟最多一次）。
STUCK_POLL_S = 30
STUCK_S = 150
STUCK_SEP = 25
STUCK_NEAR = 300
JUMP_HP_MIN = 60     # 往下跳脱困：血量低于这个就不再跳（摔伤按玩家算，60% 以上跳 30 码左右的落差摔不死）
JUMP_TRIES = 8


def _jump_toward(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._jump_toward(*a, **k)


def _stuck_watch(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._stuck_watch(*a, **k)




def _bh_l_stk(m, party):  # 行为：卡住自动 unstuck
    # 用户 2026-11-30「为啥全体过几个小时都没经验」：02:31 队长自己的 a._cancel 被置成 True（at_npc 的放行 / 接管逻辑），
    # 之后没有任何地方给队长清掉，每次 goto 一开始就返回 False，03:20–09:09 全队在 Thelsamar 原地 6 小时 0 经验。
    # _cancel 是「别人接管了你的行动」的信号，队长不会被别人接管：每个 tick 开头清掉
    if getattr(m.a, "_cancel", False):
        m.a._cancel = False
        log_every(m.a, "ldcancel", 300, "[卡住] 队长的行动取消标记残留（goto 会直接返回），已清除")
    try:      # 用户 2026-11-30「全队交完任务」：16:53 Rethiel 因为路上被打「没走到」就封 120 分钟，指令也不例外。
        # 用户指令里还要交 / 接的任务，交付人和发布者的封印、任务的 far_skip / far_hard 最多保留 ORDER_SKIP_MAX 秒
        _o = cur_order(m, party, arm=False)
        if _o and _o.get("left") and _o.get("do") in ("turn_in", "accept"):
            _cap = time.time() + ORDER_SKIP_MAX
            _ns = party.__dict__.setdefault("_npc_skip", {})
            for _q in _o["left"]:
                _g = Q.guide().get(_q) or {}
                for _np in ((_g.get("ender") or {}).get("name"), (_g.get("giver") or {}).get("name")):
                    if _np and _ns.get(_np, 0) > _cap:
                        _ns[_np] = _cap
                        log_every(m.a, f"ordcap:{_np}", 600, f"[指令] {_np} 是指令要去的 NPC，走不到的封印缩短到 {ORDER_SKIP_MAX // 60} 分钟")
                for _dk in ("_far_skip", "_far_hard"):
                    _d = party.__dict__.get(_dk) or {}
                    if _d.get(_q, 0) > _cap:
                        _d[_q] = _cap
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "ordcap_err", 600, f"[指令] 缩短封印出错：{repr(ex)[:80]}")
    try:      # 用户 2026-11-29：跳过的任务有进展就恢复（_bank_unskip 原来只在银行取物后跑），每 2 分钟查一次
        if time.time() - party.__dict__.get("_unskip_t", 0) > 120:
            party._unskip_t = time.time()
            for _x in party.members:
                _bank_unskip(_x)
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "unskip_err", 600, f"[任务跳过] 恢复检查出错：{repr(ex)[:80]}")
    try:
        _stuck_watch(m, party)
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "stk_err", 600, f"[卡住] 检查出错：{repr(ex)[:100]}")
    try:
        # 用户 2026-11-25「法师还可以把材料寄给 Linainverse 暂存」：06:42 以后队伍一直在等人 / 跑尸，
        # 每 60 秒的清包检查在那些分支之后，一直轮不到。满包的人离邮箱近就先去寄（每 60 秒最多查一次）
        if mail_stash(m, party, solo_only=True):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "stash_err", 600, f"[暂存] 寄出出错：{repr(ex)[:100]}")
    try:
        if craft_fa_tick(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "crfa_err", 600, f"[练专业] 出错：{repr(ex)[:100]}")
    return False


# ---------------- 用户 2026-11-26「法师用背包里的材料刷裁缝技能」「其他角色的布料刷急救」----------------
# 裁缝：bot/craft_session.json 里有这个人（回城练裁缝，见 craft_session）时，原来要等下一次「专程清包」到商人那才跑。
# 现在 CRAFT_NOW_R 码内有商人就直接带队过去，卖完垃圾跑一轮（做出来没用的当场卖掉，腾出格子接着做）。
# 急救：每 FA2_EVERY 秒，脱战、身边没怪时，除法师（裁缝，布留给裁缝）外的人用自己的布做绷带冲急救（materials.fa2_*）
CRAFT_NOW_R = 400
CRAFT_NOW_RETRY = 1800
FA2_EVERY = 600


def craft_fa_tick(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.craft_fa_tick(*a, **k)


# ---------------- 原地等队长时先打身边的任务怪（用户 2026-11-25「已经到达任务点刷怪，但是角色是站在原地等的，
# 附近 100 码内已经出现了任务怪也没有主动过去打」）----------------
# 22:41–22:45 队长在灵魂医者处复活（复活虚弱），战士 / 盗贼 / 牧师 / 法师四个人在任务点（-9696,-2509）走了 P158「不单人追，
# 原地等队长来接」，每 3 秒 sleep，身边的秃鹫都不打。等的时候：自己不虚弱、血 ≥WAIT_HUNT_HP、30 码内至少还有
# WAIT_HUNT_MATES 个活着的队友，就按 _opp_target（任务要的怪、100 码内、在场战力打得过、不在湖里 / 热营地 / 高级稀有）挑一只
# 打；队友由被动协助跟上。一次只由一个人挑（party._wait_hunt），免得四个人各开一只。
WAIT_HUNT_MATES = 2
WAIT_HUNT_HP = 70


def _wait_group_hunt(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._wait_group_hunt(*a, **k)


# P558：互等没有统一上限（P158 240 / P468 420 / P493 900 / 队长 P363 900 / [等人] 无上限），队长原地等时也不打怪（a4 已等 763 秒、0 战斗）。
# 队长所有「原地等」分支共用这一个计时：从第一次等起算（中断 >120 秒或打过一场就重新算），顺手打打得过的怪（任何怪，不限任务怪），
# 满 P558_MUTUAL_MAX 秒返回 "expired"，由调用处按 stuck.md B5 换做法（炉石回据点 / 不再等、队长照常行动）
P558_MUTUAL_MAX = 300   # P693：600 → 300，和 LAG_WAIT_MAX / P530 / SOP「等待 ≤5 分钟」一致
P693_DEPART_MAX = 330   # P693：队长同一次出发的 P468 gather / P642 / [等人] 共用的累计等人上限
P558_MUTUAL_TOTAL_MAX = 900   # P558 重开：从第一次互等起算的总上限（和 P530 队长上限 900 对齐），顺手打不重置它


P799_WAIT_MAX = 900     # P799：没有飞行 / 炉石出口的落单者，原地等队长来接的硬上限（超过才允许步行，避免无限互等）


def _p799_has_exit(m, party, lpp, d):
    """P799：落单者有没有不用步行穿怪群就能到队长身边的手段：炉石可读（冷却好、30 分钟内没读过、炉石点比现在近 ≥500 码），
    或追队飞行起点（≤P782_START_D）和终点（队长 FP_NEAR_DEST 内，或 P767 放宽的更近已开点）都 ≥1。出错或不在地图 0 时返回 True（不拦）。
    shortcut: 不查去起点的路线是否密集（_line_dense 太重），飞行点实际能不能走通仍由 chase_fly 判断。"""
    try:
        if m.map != 0:
            return True
        home = getattr(party, "home", None)
        if home and dist(home, lpp) < d - 500 and hearth_left(party, m) <= 0 \
                and time.time() - getattr(m, "_p530_hearth_t", 0) > 1800:
            return True
        known = party.fp_known.get(m.name, set())
        fms = [x for x in _FMS if x.get("map") == m.map and x["npc"] in known and x["npc"] in party.fp_node]
        starts = [a for a in fms if dist(m.pos, (a["x"], a["y"])) <= max(FP_NEAR_START, P782_START_D)]
        ends = [b for b in fms if dist(lpp, (b["x"], b["y"])) <= FP_NEAR_DEST
                or (dist(lpp, (b["x"], b["y"])) <= P767_RELAX_D and dist(lpp, (b["x"], b["y"])) <= d - 500
                    and dist(m.pos, (b["x"], b["y"])) >= 300)]
        return bool(starts and ends and any(b is not a for a in starts for b in ends))
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p799err", 300, f"[P799] 出口检查出错：{repr(ex)[:80]}")
        return True


def _p693_released(m, party):
    """P693：队长刚点名 [P530]「不再等」我（180 秒内）→ True，P493 / P494 / P440 不再原地等，交给 _p530_unstick（读炉石 / 追队飞行）。
    P799：我没有飞行 / 炉石出口时不放行（放行只会变成单人步行穿怪），继续原地等队长来接。"""
    try:
        t = (party.__dict__.get("_p530_gone") or {}).get(m.name, 0)
        if time.time() - t < 180:
            _lp799 = party.leader.st.get("pos")
            if _lp799 and not _p799_has_exit(m, party, (_lp799["x"], _lp799["y"]), dist(m.pos, (_lp799["x"], _lp799["y"]))) \
                    and time.time() - t < P799_WAIT_MAX:
                log_every(m.a, "p799rel", 120, f"[P799] 队长点名不再等我，但我没有飞行 / 炉石出口（离队长 {round(dist(m.pos, (_lp799['x'], _lp799['y'])))} 码），"
                                               f"不放行步行，继续原地等队长来接")
                return False
            if time.time() - getattr(m, "_p693_rel_t", 0) > 300:
                m._p693_rel_t = time.time()
                m._p530_try_t = 0                      # 解除 _p530_unstick 的 5 分钟节流，放行后立刻试
                log(m.a, "[P693] 队长已点名 [P530] 不再等我，放行：不再原地等，改读炉石 / 追队飞行")
            return True
    except Exception:   # noqa: BLE001
        pass
    return False


P767_FAR_D = 1500       # P767：落单者离队长超过这么远才由队长回头接（SOP：≤1500 码落单者自己追）
P807_FETCH_D = 600      # P807：互等满上限后，没出口的落单者 >这么远，队长也回头接（原来只接 >1500 码的，600–1500 码的没人接）
P839_WATER_MOBS = {"Young Threshadon"}   # P839：刷新在 Loch Modan 湖里的怪，09:42 两人溺水，低级兜底不选
_P839_WATER_DB = None


P920_R = 150            # P920：60 分钟内水中死亡点这么近内的怪不顺手打
P920_WIN = 3600
_p920_cache = [0, []]


def _p920_drown_pts():
    """P920：deaths.jsonl 最后 80 条里 P920_WIN 秒内、cause 含「溺水」或「水中」的死亡点 (x, y)。缓存 30 秒。"""
    now = time.time()
    if now - _p920_cache[0] < 30:
        return _p920_cache[1]
    pts = []
    try:
        with open(DEATHS, encoding="utf-8") as f:
            for ln in f.readlines()[-80:]:
                try:
                    d = json.loads(ln)
                    t = time.mktime(time.strptime(d["time"], "%Y-%m-%d %H:%M:%S"))
                    c = d.get("cause") or ""
                    if now - t <= P920_WIN and ("溺水" in c or "水中" in c) and d.get("pos"):
                        pts.append((d["pos"][0], d["pos"][1]))
                except Exception:   # noqa: BLE001
                    continue
    except Exception:   # noqa: BLE001
        pass
    _p920_cache[0], _p920_cache[1] = now, pts
    return pts


def _p839_water_names():
    """P840：classic.db 里 InhabitType=2（只在水里活动）的怪名 + P839_WATER_MOBS；无任务刷怪选点不选（09:42–10:35 水里溺水 8 人次）。"""
    global _P839_WATER_DB
    if _P839_WATER_DB is None:
        names = set(P839_WATER_MOBS)
        try:
            import sqlite3
            _c = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "classic.db"))
            names |= {r[0] for r in _c.execute("select distinct Name from creature_template where InhabitType=2")}
            _c.close()
        except Exception:   # noqa: BLE001
            pass
        _P839_WATER_DB = names
    return _P839_WATER_DB
def _p840_drown_freeze(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p840_drown_freeze(*a, **k)


P767_FETCH_MAX = 2200   # P767：回头接人的最远距离，更远的交给落单者炉石 / 飞行
P959_FAR_D = 300        # P959：落单者离队长超过这么多码、且被登记卡住（stuck_pick / P272 ≥2）才触发
P959_WAIT_S = 60        # P959：队长原地等满这么多秒后改走过去
P959_NEAR_D = 250       # P959：队长走到离落单者这么近（码）为止
P959_CAP_S = 300        # P959：从触发起累计最多走这么久，之后放回原逻辑（降级，不阻止）
P959_NOPROG_S = 45      # P959：>300 码的落单者这么多秒没近 P959_PROG_D 码就当卡住（没登记 stuck_pick 也算）
P959_PROG_D = 40        # P959：距离缩短超过这么多码算有进展，重新计时
P959_WET_MAX = 40       # P959：队长去接的路线水面段超过这么多码就换更近的岸点


def _p959_fetch_stuck(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p959_fetch_stuck(*a, **k)


def _p767_fetch_far(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p767_fetch_far(*a, **k)


def _p693_depart_expired(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p693_depart_expired(*a, **k)


P711_BOUNCE_N = 2        # P711：整队过去接被高等级区打回这么多次（10 分钟内）就不再发同一条接人路线
P711_NOFETCH_S = 900     # P711：不再发「过去接」的时长


def _p711_fetch(m, party, f, fp, tag):
    """P711：队长「过去接」f 前的闸。返回 True = 这一 tick 已处理（调用处直接 return）；False = 照常 hop_toward。
    原因：队员离队长 >2000 码，「整队过去接」走进 28 级区被 _high_zone_guard 退回，约 2 分钟一轮、13 分钟 0 经验；
    队员侧 P468 / P622 又在原地等。打回 ≥2 次后队长留在原地打怪（_p558_wait），队员自己走飞 / 炉石 / 安全路线。"""
    try:
        now = time.time()
        ban = party.__dict__.setdefault("_p711_nofetch", {})
        bn = [t for t in party.__dict__.get("_p711_bounce", []) if now - t < 600]
        party._p711_bounce = bn
        if len(bn) >= P711_BOUNCE_N and ban.get(f.name, 0) < now:
            ban[f.name] = now + P711_NOFETCH_S
            party._p711_bounce = []
        if ban.get(f.name, 0) > now:
            log_every(m.a, f"p711ban:{f.name}", 120, f"[P711] 去接 {f.name}（{round(dist(m.pos, fp))} 码，{tag}）被高等级区打回 ≥{P711_BOUNCE_N} 次，"
                                                      f"{round(ban[f.name] - now)} 秒内不再发同一条接人路线，队长留下刷怪，{f.name} 自己飞 / 炉石 / 走安全路线")
            if _p558_wait(m, party, f"P711 {f.name}") == "hunt":
                return True
            time.sleep(3)
            return True
        party._p711_fetch_t = now        # 供 _high_zone_guard 判断打回是不是这次接人引起的
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p711err", 300, f"[P711] 出错：{repr(ex)[:80]}")
    return False


def _p558_wait(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p558_wait(*a, **k)


# ---------------- 用户 2026-11-27「死亡虚弱可以跟着队伍，但是不进入战斗区域（怪的警戒区域）在外围看着」----------------
SICK_STANDOFF_PAD = 8      # 离任何敌对怪警戒圈边缘至少这么多码
SICK_FOLLOW_MAX = 50       # 离队长超过这么远就往队长方向靠（只走安全的点）
SICK_FOLLOW_NEAR = 30      # 靠到离队长这么近就停
SICK_FOLLOW_FAR = 600      # 离队长超过这么远不步行跟（交给飞行 / 炉石 / P591）
P774_FAR = 300             # P774：复活虚弱的人离队长超过这么远，不步行追队，留在复活点
P774_HOLD_MAX = 300        # P774：原地等的上限（沿用 P693 的 300 秒）
P838_RIDGE_DZ = 40         # P838：队长比虚弱的自己高这么多码（山脊）就不爬上去跟
P964_BACK_MAX = 60         # P964：虚弱期退让最多退这么远（码）
P964_FOLLOW_EXTRA = 22     # P964：跟队长的落点要比 SICK_STANDOFF_PAD 再多留这么多（约 30 码）
P964_HEAL_R = 60           # P964：退不出圈时走到最近灵魂医者这么近内留守
P964_HEAL_HOLD_S = 180     # P964：灵魂医者留守的上限，到了放回原逻辑


def _p964_sick_idle(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p964_sick_idle(*a, **k)


def _p964_back_pt(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p964_back_pt(*a, **k)


def _p964_heal_hold(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p964_heal_hold(*a, **k)


def _p663_wet_pt(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p663_wet_pt(*a, **k)


def _p663_in_water(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p663_in_water(*a, **k)


def _p663_ashore(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p663_ashore(*a, **k)


def _sick_standoff(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._sick_standoff(*a, **k)




def _bh_f_sick(m, party):  # 行为：复活虚弱的人在外围跟着
    try:
        if _sick_standoff(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "sick_off_err", 600, f"[虚弱期] 外围跟随出错：{repr(ex)[:100]}")
    return False




def _p638_camp_retreat(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p638_camp_retreat(*a, **k)


def _bh_l_p638(m, party):  # 行为：P638：营地圈连死触发撤退
    try:
        if _p638_camp_retreat(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p638err2", 300, f"[P638] 撤退判断出错：{repr(ex)[:100]}")
    return False




def _p649_scan(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p649_scan(*a, **k)


def _bh_l_p649(m, party):  # 行为：P649：新营第一次团灭登记动态圈
    try:
        if m.map == 0 and _p649_scan(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p649err", 300, f"[P649] 动态圈登记出错：{repr(ex)[:100]}")
    return False


# ---- P905：怪群判「打不过」后离开，并且顺手打 / 强制攻击不再往里走 --------------------------------
P905_MIN_N = 5          # P905：绕行点 45 码内敌对怪 ≥ 这么多只才算怪群
P905_MOB_R = 100        # P905：顺手打不选怪群点这么近（码）的怪
P905_SELF_R = 150       # P905：自己离怪群点这么近（码）时不「强制攻击」
P905_RETREAT_D = 150    # P905：队长发一次撤退，离怪群点这么远
P905_LV_OFF = 27        # P905：队伍最低 ≥ 这个等级不拦（怪群对他们不再是怪群）
P905_HP_MIN = 50        # P905：血 <50% 时不拦 P718 强制攻击（撤不掉就还手）


def _p905_arm(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p905_arm(*a, **k)


def _p905_hold(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p905_hold(*a, **k)


def _p905_no_force(a):
    """P905：lib._p718_stuck_attack 用：自己在怪群点 P905_SELF_R 码内且血 ≥P905_HP_MIN% 时返回 True（不强制攻击，走撤退）。"""
    try:
        mem = _lw_member(a)
        party = getattr(mem, "_party", None) if mem else None
        if party is None or not _p905_hold(party, mem.pos, P905_SELF_R):
            return False
        if ((getattr(a, "_last_status", None) or {}).get("hp_pct") or 100) < P905_HP_MIN:
            return False
        log_every(a, "p905force", 30, "[P905] 在怪群点内被打，不强制攻击（撤退中），只还手打到自己的怪")
        return True
    except Exception:   # noqa: BLE001
        return False


_lib.P905_NO_FORCE_FN = _p905_no_force

P949_LV_GAP = 5          # P949：目标等级 ≥ 队伍最低 + 这么多级，P718 不强制起手
P949_HOLD_S = 90         # P949：同一轮最多这么久不强制起手（之后放行 P718 原逻辑，避免永远不还手）；静默 120 秒后重新计


def _p949_high_target(a, tgt):
    """P949：lib._p718_stuck_attack 用。15:45–15:46 队伍最低 23 级、Nightbane Dark Runner 29 级，P718 四次强制攻击，hp 76%→39%。
    目标等级 ≥ 队伍最低 +P949_LV_GAP 时返回 True（不强制攻击），并对队伍发一次全队撤（30 秒限频，撤退点走 P639 过滤）。
    解除：同一轮超过 P949_HOLD_S 秒仍在被打就放行原逻辑；等级差不够 / 取不到等级 / 出错都返回 False。"""
    try:
        mem = _lw_member(a)
        party = getattr(mem, "_party", None) if mem else None
        lvl = tgt.get("level") or 0
        if party is None or not lvl or not _min_lvl(party) or lvl < _min_lvl(party) + P949_LV_GAP or mem.map != 0:
            return False
        now = time.time()
        ep = getattr(party, "_p949_ep", None)
        if not ep or now - ep[1] > 120:
            ep = [now, now]
        ep[1] = now
        party._p949_ep = ep
        if now - ep[0] > P949_HOLD_S:
            return False
        log_every(a, "p949force", 30, f"[P949] 攻击者 {tgt.get('name')}（{lvl} 级）≥ 队伍最低 {_min_lvl(party)} 级 +{P949_LV_GAP}，"
                                      f"不强制攻击，改发全队撤")
        if now - getattr(party, "_p949_ret", 0) > 30:
            party._p949_ret = now
            _mp = tgt.get("pos")
            mob = (_mp[0], _mp[1]) if _mp else (mem.pos[0] + 1, mem.pos[1])
            _retreat_from(mem, party, mob, f"P949 {tgt.get('name')}（{lvl} 级）比队伍最低高 ≥{P949_LV_GAP} 级")
        return True
    except Exception as ex:   # noqa: BLE001
        log_every(a, "p949err", 300, f"[P949] 判断出错：{repr(ex)[:80]}")
        return False


_lib.P949_HIGH_FN = _p949_high_target


def _p969_no_follow(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p969_no_follow(*a, **k)


def _p967_entrance_only(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p967_entrance_only(*a, **k)


def _p905_retreat(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p905_retreat(*a, **k)


P905_DEATH_N = 3         # P905 复查：P905_DEATH_R 码内 60 分钟死 ≥ 这么多人次（不含水中）就登记怪群点，不再只靠赶路被拦时那一次判定
P905_DEATH_R = 150
P905_DEATH_WIN = 3600


def _p905_death_arm(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p905_death_arm(*a, **k)




def _bh_l_p905(m, party):  # 行为：P905：怪群判打不过后队长发撤退
    try:
        _p905_death_arm(m, party)      # P905：按死亡人次登记怪群点（复查补）
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p905derr", 300, f"[P905] 死亡登记出错：{repr(ex)[:100]}")
    try:
        if _p905_retreat(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p905err", 300, f"[P905] 撤退出错：{repr(ex)[:100]}")
    return False




def _bh_l_p921(m, party):  # 行为：P921：溺水冻结圈每 20 秒检查一次（原来只在无任务分支里调）
    try:
        if time.time() - getattr(party, "_p921_t", 0) >= 20:
            party._p921_t = time.time()
            _p840_drown_freeze(m)
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p921err", 300, f"[P921] 溺水冻结圈检查出错：{repr(ex)[:100]}")
    return False


# ---- P928：同一片区 60 分钟内死 ≥3 人次 → 登记统一的临时危险区（并入 DYN_CAMP_ZONES，赶路 / 追队 / 汇合 / 选点 / 撤退点都经 _in_camp_zone 自动过）----
P928_WIN = 3600         # P928：统计窗口 60 分钟
P928_N = 3              # P928：窗口内同片区死亡 ≥ 这么多人次（水中不计，水域归 P840）
P928_R = 212            # P928：同片区 = 离某个死亡点 ≤ 212 码（300×300 格的半对角线；固定格会把 03:19 那一簇劈到两个格里）
P928_S = 5400           # P928：期限 90 分钟，每再死 1 人次延长 30 分钟，上限 4 小时
P928_EXT = 1800
P928_CAP = 14400
P928_LV_OFF = 2         # P928：队伍平均等级 ≥ 区内怪最高等级 −2 解除


def _p928_death_zone(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p928_death_zone(*a, **k)




def _bh_l_p928(m, party):  # 行为：P928：同片区死亡人次登记临时危险区
    try:
        _p928_death_zone(m, party)
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p928err", 300, f"[P928] 死亡区登记出错：{repr(ex)[:100]}")
    return False


def _p925_help_leader(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p925_help_leader(*a, **k)




def _bh_l_p925(m, party):  # 行为：P925：落单者喊人，队长带全队往他那边走
    try:
        if _p925_help_leader(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        m.a._cancel = False
        log_every(m.a, "p925err", 300, f"[P925] 响应喊人出错：{repr(ex)[:100]}")
    return False


P944_HOLD_MIN = 120      # P944：队员留守满这么久，队长把 P693 起点拨到最早留守时刻，并停下杂事原地等
P944_MAX_D = 1500        # P944：留守者离队长超过这么远不归这里管（P767 / P807 / 炉石兜底）
P944_RELEASE_D = 100     # P944：队长走到留守者这么近就解除
P970_SOON_S = 120        # P970：留守者虚弱剩余小于这么久，队长不去接（等它自己好）
P944_CAP_S = 900         # P944：整段干预的总上限（从最早留守起算），到了一律放手给原逻辑


def _p944_note_hold(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p944_note_hold(*a, **k)


def _p944_leader(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p944_leader(*a, **k)




def _bh_l_p944(m, party):  # 行为：P944：虚弱期队员留守，队长按留守起点计时并去接
    try:
        if _p944_leader(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p944err", 300, f"[P944] 队长接留守队员出错：{repr(ex)[:100]}")
    return False


def _p948_stay_on(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p948_stay_on(*a, **k)




def _bh_l_p948(m, party):  # 行为：P948：记全队轨迹（来路点用）
    _p948_note_trail(party)
    return False




def _bh_f_p948(m, party):  # 行为：P948：营内清路时队员不离坦克 >40 码
    try:
        if _p948_stay_on(party) and _alive(m) and _p948_scope(m, party) and not m.st.get("combat"):
            tank = _p948_tank(party)
            if tank is not None and tank is not m and tank.pos and dist(m.pos, tank.pos) > 40:
                log_every(m.a, "p948stay", 15, f"[P948] 营内清路，离坦克 {tank.name} {round(dist(m.pos, tank.pos))} 码 >40，向坦克靠拢（不各自为战）")
                if getattr(m, "_following", False):
                    m.a.call("stop_follow")
                    m._following = False
                goto(m.a, tank.pos[0], tank.pos[1], tank.pos[2], tol=25, timeout=15, max_legs=2)
                return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p948serr", 300, f"[P948] 靠拢坦克出错：{repr(ex)[:80]}")
    return False


P966_FETCH_CAP_S = 300     # P966 C：队长出本接人的最长时间，到点放回原逻辑（不推迟进本）


def _p966_needy(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p966_needy(*a, **k)


def _p966_leader(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p966_leader(*a, **k)




def _bh_l_p966(m, party):  # 行为：P966 C：队长在副本里也出本接人
    try:
        if _p966_leader(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p966lerr", 300, f"[P966] 队长出本接人出错：{repr(ex)[:100]}")
    return False



# ---------------- 行为优先级表（docs/bot-domain-split.md 阶段 1，替换原来的包装链）----------------
# 排在前面的先问；第一个返回 True 的接管本 tick。顺序和原来包装链一致：最后包上去的一层最先运行。
# 单独关掉某个行为：bot/behaviors.json {"disabled": ["名字"]}。
LEADER_BEHAVIORS = [
    _orch.B("p966", _bh_l_p966, desc='P966 C：队长在副本里也出本接人'),
    _orch.B("p948", _bh_l_p948, desc='P948：记全队轨迹（来路点用）'),
    _orch.B("p944", _bh_l_p944, desc='P944：虚弱期队员留守，队长按留守起点计时并去接'),
    _orch.B("p925", _bh_l_p925, desc='P925：落单者喊人，队长带全队往他那边走'),
    _orch.B("p928", _bh_l_p928, desc='P928：同片区死亡人次登记临时危险区'),
    _orch.B("p921", _bh_l_p921, desc='P921：溺水冻结圈每 20 秒检查一次（原来只在无任务分支里调）'),
    _orch.B("p905", _bh_l_p905, desc='P905：怪群判打不过后队长发撤退'),
    _orch.B("p649", _bh_l_p649, desc='P649：新营第一次团灭登记动态圈'),
    _orch.B("p638", _bh_l_p638, desc='P638：营地圈连死触发撤退'),
    _orch.B("stk", _bh_l_stk, desc='卡住自动 unstuck'),
    _orch.B("opp", _bh_l_opp, desc='跑图时顺手打任务怪'),
    _orch.B("sw", _bh_l_sw, desc='用户指令：先去暴风城清包存银行'),
    _orch.B("main", leader_tick, final=True),
]

FOLLOWER_BEHAVIORS = [
    _orch.B("p948", _bh_f_p948, desc='P948：营内清路时队员不离坦克 >40 码'),
    _orch.B("sick", _bh_f_sick, desc='复活虚弱的人在外围跟着'),
    _orch.B("main", follower_tick, final=True),
]



# ---------------- 领域模块（拆分阶段 3-5）：上面的转发函数调用这些模块；放在文件末尾导入，此时 brain 的名字都已定义 ----------------
import domains.movement.travel as _DOM_movement_travel  # noqa: E402
import domains.logistics.bags_bank as _DOM_logistics_bags_bank  # noqa: E402
import domains.combat.hunting as _DOM_combat_hunting  # noqa: E402
import domains.crafting.sessions as _DOM_crafting_sessions  # noqa: E402
import domains.questing.quests as _DOM_questing_quests  # noqa: E402
import domains.survival.death_retreat as _DOM_survival_death_retreat  # noqa: E402
import domains.party.regroup as _DOM_party_regroup  # noqa: E402
if _hw is not None:
    for _m in (_DOM_movement_travel, _DOM_logistics_bags_bank, _DOM_combat_hunting, _DOM_crafting_sessions, _DOM_questing_quests, _DOM_survival_death_retreat, _DOM_party_regroup,):
        if _m.__name__ not in _hw.mtime:
            _hw.mods.append(_m)
            _hw.version[_m.__name__] = 1
            _hw.log(f"[hot] 开始监视 {_m.__name__}（拆分）")
        _hw.mtime[_m.__name__] = _hw._mt(_m)

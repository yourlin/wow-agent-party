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
import types as _types
# common_tick 各段共用的局部变量放在线程局部存储里：common_tick 除了角色自己的线程，还会被 _emerg_defend 在另一个线程里替队员跑，
# 挂在 m 上会互相覆盖。热更新时保留同一个对象（正在跑的 tick 还在用）
_CTX_TL = globals().get("_CTX_TL") or threading.local()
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
        elif _m in (_ZN, _SVR, _SVW, _orch) and _hw.mtime.get(_m.__name__) != _hw._mt(_m):
            try:                     # 同上（文件末尾那段）：和 brain 一起改的领域模块先重载
                _il.reload(_m)
                _hw.version[_m.__name__] = _hw.version.get(_m.__name__, 1) + 1
                _hw.log(f"[hot] {_m.__name__} 随 brain 一起重载 → v{_hw.version[_m.__name__]}")
            except Exception as _ex_rl:   # noqa: BLE001
                _hw.log(f"[hot] {_m.__name__} 随 brain 重载失败，保留旧版本: {str(_ex_rl)[:160]}")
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


def stand_up(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.stand_up(*a, **k)


def trip_locked(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.trip_locked(*a, **k)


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

    def save(self, *a, **k):  # 已搬到 domains/logistics/bags_bank.py 的 Party_save（拆分），这里转发
        return _DOM_logistics_bags_bank.Party_save(self, *a, **k)

    def grab_followers(self, *a, **k):  # 已搬到 domains/party/regroup.py 的 Party_grab_followers（拆分），这里转发
        return _DOM_party_regroup.Party_grab_followers(self, *a, **k)

    def release(self, *a, **k):  # 已搬到 domains/party/regroup.py 的 Party_release（拆分），这里转发
        return _DOM_party_regroup.Party_release(self, *a, **k)

    # ---------- 长途赶路：队员跟随队长，队长跑图；有人进战斗就全体解除跟随一起打 ----------
    def _alive(self, x):
        return (x.st.get("life") or {}).get("state") == "alive"

    def _travel_attackers(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party__travel_attackers（拆分），这里转发
        return _DOM_movement_travel.Party__travel_attackers(self, *a, **k)

    def _follow_all(self, *a, **k):  # 已搬到 domains/party/regroup.py 的 Party__follow_all（拆分），这里转发
        return _DOM_party_regroup.Party__follow_all(self, *a, **k)

    def _unfollow_all(self, *a, **k):  # 已搬到 domains/party/regroup.py 的 Party__unfollow_all（拆分），这里转发
        return _DOM_party_regroup.Party__unfollow_all(self, *a, **k)

    def _low_threat(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party__low_threat（拆分），这里转发
        return _DOM_movement_travel.Party__low_threat(self, *a, **k)

    def _travel_skirmish(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party__travel_skirmish（拆分），这里转发
        return _DOM_movement_travel.Party__travel_skirmish(self, *a, **k)

    def _travel_fight(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party__travel_fight（拆分），这里转发
        return _DOM_movement_travel.Party__travel_fight(self, *a, **k)

    def _trip_aborted(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party__trip_aborted（拆分），这里转发
        return _DOM_movement_travel.Party__trip_aborted(self, *a, **k)

    def _travel_breath(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party__travel_breath（拆分），这里转发
        return _DOM_movement_travel.Party__travel_breath(self, *a, **k)

    def _follow_travel(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party__follow_travel（拆分），这里转发
        return _DOM_movement_travel.Party__follow_travel(self, *a, **k)

    def gather(self, *a, **k):  # 已搬到 domains/party/regroup.py 的 Party_gather（拆分），这里转发
        return _DOM_party_regroup.Party_gather(self, *a, **k)

    def _p590_route_risk(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party__p590_route_risk（拆分），这里转发
        return _DOM_movement_travel.Party__p590_route_risk(self, *a, **k)

    def p907_leg(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party_p907_leg（拆分），这里转发
        return _DOM_movement_travel.Party_p907_leg(self, *a, **k)

    def at_npc(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party_at_npc（拆分），这里转发
        return _DOM_movement_travel.Party_at_npc(self, *a, **k)

    def _at_npc_run(self, *a, **k):  # 已搬到 domains/movement/travel.py 的 Party__at_npc_run（拆分），这里转发
        return _DOM_movement_travel.Party__at_npc_run(self, *a, **k)

    def needs_for(self, *a, **k):  # 已搬到 domains/questing/quests.py 的 Party_needs_for（拆分），这里转发
        return _DOM_questing_quests.Party_needs_for(self, *a, **k)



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


def db_spawns(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.db_spawns(*a, **k)


def db_respawn(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.db_respawn(*a, **k)



def loot_method_for(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.loot_method_for(*a, **k)


_LOOT_SRC = {}


def loot_sources(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.loot_sources(*a, **k)


def matches(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.matches(*a, **k)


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


def _repeat_reward(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._repeat_reward(*a, **k)


def bandage_cloth_share(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.bandage_cloth_share(*a, **k)


def drop_spare_repeatables(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.drop_spare_repeatables(*a, **k)


def group_share_quest_items(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.group_share_quest_items(*a, **k)


def _revive_bad_attackers(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._revive_bad_attackers(*a, **k)


def _goto_then_ashore(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._goto_then_ashore(*a, **k)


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


def common_tick_status(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.common_tick_status(*a, **k)


def common_tick_death(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.common_tick_death(*a, **k)


def common_tick_water(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.common_tick_water(*a, **k)


def common_tick_zone_res(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.common_tick_zone_res(*a, **k)


def common_tick_prep(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting.common_tick_prep(*a, **k)


def common_tick_retreat(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.common_tick_retreat(*a, **k)


def common_tick_fight(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting.common_tick_fight(*a, **k)


def common_tick_heal(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting.common_tick_heal(*a, **k)


def common_tick_assist(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.common_tick_assist(*a, **k)


def common_tick_upkeep(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.common_tick_upkeep(*a, **k)


def common_tick_gather(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.common_tick_gather(*a, **k)


def common_tick_rest(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.common_tick_rest(*a, **k)


def common_tick_buffs(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.common_tick_buffs(*a, **k)


def common_tick(m, party):
    """拆成 13 段（common_tick_status, common_tick_death, common_tick_water, common_tick_zone_res, common_tick_prep, common_tick_retreat, common_tick_fight, common_tick_heal, common_tick_assist, common_tick_upkeep, common_tick_gather, common_tick_rest, common_tick_buffs），按顺序跑；本 tick 的共用变量在 _CTX_TL.ct。"""
    if common_tick_status(m, party):
        return True
    if common_tick_death(m, party):
        return True
    if common_tick_water(m, party):
        return True
    if common_tick_zone_res(m, party):
        return True
    if common_tick_prep(m, party):
        return True
    if common_tick_retreat(m, party):
        return True
    if common_tick_fight(m, party):
        return True
    if common_tick_heal(m, party):
        return True
    if common_tick_assist(m, party):
        return True
    if common_tick_upkeep(m, party):
        return True
    if common_tick_gather(m, party):
        return True
    if common_tick_rest(m, party):
        return True
    if common_tick_buffs(m, party):
        return True
    return False


_CT_SEGMENTS = [common_tick_status, common_tick_death, common_tick_water, common_tick_zone_res, common_tick_prep, common_tick_retreat, common_tick_fight, common_tick_heal, common_tick_assist, common_tick_upkeep, common_tick_gather, common_tick_rest, common_tick_buffs]   # 行为表里逐段登记成 ct_*；common_tick 本身留给 _emerg_defend 这类直接调用的地方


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


def log_room(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.log_room(*a, **k)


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


def make_room(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.make_room(*a, **k)


def can_take(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.can_take(*a, **k)


P720_NEAR = 300     # P720：换区途中才专程去的交任务 / 补接点离队长距离上限


def _p720_wet_trip(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p720_wet_trip(*a, **k)


def _p720_far(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p720_far(*a, **k)


def log_pressure(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.log_pressure(*a, **k)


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


def _p830_trapped(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p830_trapped(*a, **k)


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


def _hard_ttl(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._hard_ttl(*a, **k)


def _hard_expired(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._hard_expired(*a, **k)
HI_REJECT_TTL = 7200    # P484：forced 交任务被 [高等级区] 拒绝后的冷却（原 600 秒，到期就又飞 5000 码）
_HIREJ_EPOCH = time.time()


def _p786_hz_check(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p786_hz_check(*a, **k)


def _p786_note_dests(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p786_note_dests(*a, **k)


def _p958_next_hop(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p958_next_hop(*a, **k)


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


def _alive(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._alive(*a, **k)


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


def in_capital(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.in_capital(*a, **k)


INN_WORK_R = 600     # P91：刷怪 anchor / 路线目标在旅店这么近才算「练级区据点」


def _is_work_hub(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._is_work_hub(*a, **k)


def _bind_new_hub_raw(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._bind_new_hub_raw(*a, **k)


def _bind_inn_raw(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._bind_inn_raw(*a, **k)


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


def free_reward_slot(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.free_reward_slot(*a, **k)


def _use_quest_object(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._use_quest_object(*a, **k)


def _field_drop_food(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._field_drop_food(*a, **k)


def _log_bag_occupancy(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._log_bag_occupancy(*a, **k)


def _make_room_for_reward(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._make_room_for_reward(*a, **k)


def group_turn_in(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.group_turn_in(*a, **k)


def _group_cleanup_raw_fm(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._group_cleanup_raw_fm(*a, **k)


def has_mage(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.has_mage(*a, **k)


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


def spell_rank_key(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.spell_rank_key(*a, **k)


def train_fn(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.train_fn(*a, **k)


_KEY_TRAIN = {"Resurrection", "Kick", "Mind Blast", "Redemption"}   # P89：缺这些就放宽训练师距离
TRAIN_RANK_ONLY_R = 500   # P114：只缺已会技能的高 rank 时，训练师在这么近内（顺路）才去


def _rank_num(r):
    d = "".join(ch for ch in (r or "") if ch.isdigit())
    return int(d) if d else 0


def _book_index(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._book_index(*a, **k)


def _spell_known(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._spell_known(*a, **k)


def _no_teach_names(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._no_teach_names(*a, **k)


def missing_spell_rows(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.missing_spell_rows(*a, **k)


def missing_spells(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.missing_spells(*a, **k)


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


def _pick_focus_raw(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._pick_focus_raw(*a, **k)


SRC_LOCK_TRIPS = 3       # P65 再开：30 分钟内去同一来源被截走这么多次就锁定
SRC_LOCK_WINDOW = 1800
SRC_LOCK_S = 600         # 锁定最多 10 分钟（到达后从到达起再算 10 分钟）


def _src_lock(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._src_lock(*a, **k)


_LOOT_DB = {}
COLLECT_DB_CHANCE = 10.0   # P65 重开第 2 次：掉率 ≥10% 的怪才算来源（Murloc Raider 29.9%，Murloc 1.4% 不算）


def _collect_db_src(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._collect_db_src(*a, **k)


def _collect_db_spawns(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._collect_db_spawns(*a, **k)


def _forced_order(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._forced_order(*a, **k)


_OBJ_CACHE = globals().get("_OBJ_CACHE") or {}


def db_object_spawns(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.db_object_spawns(*a, **k)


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


def _spot_crowd(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._spot_crowd(*a, **k)


def _sparse_pts(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._sparse_pts(*a, **k)


def _route_near_src(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._route_near_src(*a, **k)


def _route_area_overcap(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._route_area_overcap(*a, **k)


SRC_DIAG_EVERY = 600     # P65 第 3 次重开：来源诊断每 10 分钟一条


def _src_diag_tick(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._src_diag_tick(*a, **k)


def _starved_src(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._starved_src(*a, **k)


def _note_src_trip(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._note_src_trip(*a, **k)


def _src_arrived(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._src_arrived(*a, **k)


def _took(_value=None):
    """tick 段里 `return <表达式>` 改写成 `return _took(<表达式>)`：表达式照样求值，段返回 True（接管本 tick）。"""
    return True


def _lt_prelude(m, party):  # leader_tick 第 1 段（语句 0–12），返回 True = 接管本 tick
    _PARTY_OF_LEADER[m.a.n] = party
    if type(party) is not Party and type(party).__name__ == "Party":
        party.__class__ = Party                  # P385：热更新后旧实例换成带 focus 属性的新类
    try:
        poll_server_updates(m)                   # 服务器新版本 → 拉更新日志（用户 2026-11-20）
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "chlog_err", 1800, f"[服务器更新] 检查出错：{repr(ex)[:80]}")
    # P43：有人走进远高于队伍等级的区域（如 9 级战士走到 43–50 级的 Searing Gorge），炉石冷却好了就全队回家
    if danger_zone_escape(m, party):
        return True
    # 人工指令和"装备要修"每轮都看（不放在每分钟的背包检查里：队长忙别的事时那段可能好几分钟走不到）
    read_control(party)
    try:                                            # 用户 2026-11-25「旱季……还有人差 1 个道具」：重接的可重复任务，用不上就放弃
        if not any(x.st.get("combat") for x in party.members) and drop_spare_repeatables(m, party):
            return True
        if bandage_cloth_share(m, party):           # 用户 2026-11-25：没绷带的人先从队友那拿亚麻布
            return True
        # 指令点名的任务（如旱季补啤酒桶）在下面 focus 段就 return，分任务物品原来排在后面轮不到：指令任务期间提前分
        _o0 = party.__dict__.get("_order") or {}
        if _o0.get("do") == "quest" and _o0.get("left") and group_share_quest_items(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "droprep_err", 600, f"[可重复任务] 出错：{repr(ex)[:100]}")
    if getattr(party, "_mail_now", False) and not any(x.st.get("combat") for x in party.members):
        party._mail_now = False
        group_mail(m, party)
        return True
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
    return False


def _lt_common(m, party):  # leader_tick 第 2 段（语句 13–13），返回 True = 接管本 tick
    if common_tick(m, party):
        return True
    return False


def _lt_anchor_rest(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._lt_anchor_rest(*a, **k)


def _lt_assist(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._lt_assist(*a, **k)


def _lt_ghosts(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._lt_ghosts(*a, **k)


def _lt_repair(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._lt_repair(*a, **k)


def _lt_meet(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._lt_meet(*a, **k)


def _lt_sick(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._lt_sick(*a, **k)


def _lt_far(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._lt_far(*a, **k)


def _lt_bags(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._lt_bags(*a, **k)


def _lt_leader_fix(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._lt_leader_fix(*a, **k)


def _lt_cleanup(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._lt_cleanup(*a, **k)


def _lt_train(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._lt_train(*a, **k)


def _lt_work_orders(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._lt_work_orders(*a, **k)


def _lt_work_chores(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._lt_work_chores(*a, **k)


def _lt_work_look(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._lt_work_look(*a, **k)


def _lt_work_route(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._lt_work_route(*a, **k)


def _lt_work_focus(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._lt_work_focus(*a, **k)


def _lt_work_grind(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._lt_work_grind(*a, **k)


def _lt_work_explore(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._lt_work_explore(*a, **k)


def _lt_work(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._lt_work(*a, **k)


_LT_SEGMENTS = [_lt_prelude, _lt_common, _lt_anchor_rest, _lt_assist, _lt_ghosts, _lt_repair, _lt_meet, _lt_sick, _lt_far, _lt_bags, _lt_leader_fix, _lt_cleanup, _lt_train, _lt_work]


def leader_tick(m, party):
    """拆成 14 段（见 _LT_SEGMENTS，行为表里逐段登记）。这里按顺序跑一遍，兼容直接调用 leader_tick 的代码。"""
    for _seg in _LT_SEGMENTS:
        if _seg(m, party):
            return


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


def _our_names(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._our_names(*a, **k)


def _note_contested(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._note_contested(*a, **k)


def _contested(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._contested(*a, **k)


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


def _healer_down(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._healer_down(*a, **k)


def _no_healer(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._no_healer(*a, **k)


DENSE_KEEP_S = 900       # P125 第 2 条：选点跳过的密集点记这么久
DENSE_EXCL_R = 40        # P125 第 2 条：离这些密集点这么近的怪不集火、不走近
DEATH_CLUSTER_R = 60     # P154：这么近内近期死亡点 ≥ DEATH_CLUSTER_N 个就算危险路段
DEATH_CLUSTER_N = 2


def _near_dense(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._near_dense(*a, **k)


def _line_dense(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._line_dense(*a, **k)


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


_P996_CACHE = {}


def _p996_hi_spawns(map_id, p, min_lvl, r=60):
    """P996：p 周围 r 码内 classic.db 敌对怪刷新点数（最高等级 ≥ min_lvl 的），look 视野看不到未刷出的怪群时用。25 码格缓存；出错返回 0（不阻止）。"""
    key = (map_id, round(p[0] / 25), round(p[1] / 25), r, min_lvl)
    if key in _P996_CACHE:
        return _P996_CACHE[key]
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
        row = db.execute(
            "SELECT COUNT(*) FROM creature c JOIN creature_template t ON t.Entry = c.id "
            "WHERE c.map = ? AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ? AND t.MinLevel > 1 "
            f"AND MAX(t.MaxLevel, t.MinLevel) >= ? AND t.NpcFlags = 0 AND t.Faction NOT IN ({','.join(map(str, ALLY_FACTIONS))})",
            (map_id, p[0] - r, p[0] + r, p[1] - r, p[1] + r, min_lvl)).fetchone()
        db.close()
        n = int(row[0] or 0) if row else 0
    except Exception:   # noqa: BLE001
        return 0
    if len(_P996_CACHE) > 5000:
        _P996_CACHE.clear()
    _P996_CACHE[key] = n
    return n


def _p996_exit_point(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p996_exit_point(*a, **k)


def _p802_deeper(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p802_deeper(*a, **k)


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


def _p970_hot(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p970_hot(*a, **k)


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


def _p665_single_go_agent(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p665_single_go_agent(*a, **k)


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


def _high_zone_guard(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._high_zone_guard(*a, **k)


def _seen_ents(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._seen_ents(*a, **k)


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


def _p575_gate(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p575_gate(*a, **k)


def _avoid_pull(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._avoid_pull(*a, **k)


P642_LAG_D = 300       # P642：长途刷怪行程，活着的队员离队长超过这么远就停下等
P642_LONG_D = 500      # P642：目的地 ≥ 这么远才分段走
P642_WAIT_MAX = 120    # P642：每趟最多等这么多秒，之后交给 P530 的「累计 >5 分钟不再等」


P752_FAR_R = 2500       # P752：无任务刷怪 600/450 圈和 DB 兜底都空时，最远去这么远的同级点
P752_ZONE_GAP = 10      # P752：直线路径上有探索等级 ≥ 队伍 +10 的子区域（Burning Steppes）就不去


def _p752_bad_route(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p752_bad_route(*a, **k)


def _p642_walk(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p642_walk(*a, **k)


def _hunt_raw_pp(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._hunt_raw_pp(*a, **k)


# ---------------- followers ----------------
SPLIT_KILL_S = 6.0       # 用户 2026-11-21：这种怪最近 3 只从挨第一下到死的中位数 ≤ 这么多秒 → 几下就死，分头打
SPLIT_R = 50             # 分头时只在队长 50 码内找怪
SPLIT_WIN_S = 900        # 只看最近 15 分钟的击杀


def split_names(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.split_names(*a, **k)


def _split_tick(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._split_tick(*a, **k)


def _ft_hold(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._ft_hold(*a, **k)


def _ft_common(m, party):  # follower_tick 第 2 段（语句 1–1），返回 True = 接管本 tick
    if common_tick(m, party):
        return True
    return False


def _ft_dungeon(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._ft_dungeon(*a, **k)


def _ft_dive(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._ft_dive(*a, **k)


def _ft_puller(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._ft_puller(*a, **k)


def _ft_pull_wait(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._ft_pull_wait(*a, **k)


def _ft_rest_setup(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._ft_rest_setup(*a, **k)


def _ft_rest_target(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._ft_rest_target(*a, **k)


def _ft_rest_watch(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._ft_rest_watch(*a, **k)


def _ft_rest_combat_wait(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._ft_rest_combat_wait(*a, **k)


def _ft_rest_leader_dead(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._ft_rest_leader_dead(*a, **k)


def _ft_rest_regroup(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._ft_rest_regroup(*a, **k)


def _ft_rest_follow(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._ft_rest_follow(*a, **k)


def _ft_rest(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._ft_rest(*a, **k)


_FT_SEGMENTS = [_ft_hold, _ft_common, _ft_dungeon, _ft_dive, _ft_puller, _ft_pull_wait, _ft_rest]


def follower_tick(m, party):
    """拆成 7 段（见 _FT_SEGMENTS，行为表里逐段登记）。这里按顺序跑一遍，兼容直接调用 follower_tick 的代码。"""
    for _seg in _FT_SEGMENTS:
        if _seg(m, party):
            return


# ---- 观赏用原地跳（用户 2026-11-22「做观赏版，只在城镇平地原地跳」）----
# 只原地跳（mode=up），不向前跳：向前跳按面朝方向走 6.6 码，服务器不拦往下的落点，悬崖边会掉下去。
# 条件：在城镇（旅店老板 / 飞行管理员 HOP_TOWN_R 码内）、离队长 ≤8 码（不在跟随赶路）、不在战斗 / 水里 / 飞行 / 读条、
# 血量 ≥90%、30 码内没有敌对怪、最近几次采样高度差 <0.6 码（平地）。每人 HOP_MIN–HOP_MAX 秒随机跳一次
HOP_TOWN_R = 70
HOP_MIN, HOP_MAX = 25, 70


def _in_town(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._in_town(*a, **k)


IDLE_MIN_S = 10          # 用户 2026-11-24「等待集合估计超过 10 秒以上，可以做一些原地可以完成的杂事」
IDLE_EVERY_S = 20        # 同一个人两次闲时杂事至少隔这么久
RUN_SPEED = 7.0          # 估算等人时间：码 / 秒（跑步速度）


def idle_window(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.idle_window(*a, **k)


def idle_chores(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.idle_chores(*a, **k)


def town_hop(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.town_hop(*a, **k)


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


def api_build(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.api_build(*a, **k)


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


def _nearest_healer(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._nearest_healer(*a, **k)


HEALER_HERE_R = 60       # P115：灵魂就在某个灵魂医者这么近内，直接用这个
HEALER_TIE_D = 150       # P115：两个灵魂医者距离差在这么多码内算「差不多远」，选灵魂刚出来的那个墓地
P261_BAD_HEALER = (-10602.4, 293.6)   # P261：医者旁有高级怪的灵魂医者，x<-9900 且 y>200 的死亡不用它


def _pick_healer(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._pick_healer(*a, **k)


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


def _p592_helper_near(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p592_helper_near(*a, **k)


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


def _p836_swarm(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p836_swarm(*a, **k)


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


def _p662_bad_anchor(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._p662_bad_anchor(*a, **k)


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


def durability_min(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat.durability_min(*a, **k)


def _aggro_r(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._aggro_r(*a, **k)


def _threats(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._threats(*a, **k)


def _margin(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._margin(*a, **k)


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


def _handle_death(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._handle_death(*a, **k)


def _handle_death_impl(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._handle_death_impl(*a, **k)


import actions as _actions  # noqa: E402
_actions.Member.handle_death = _handle_death


def _bag_items_safe(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._bag_items_safe(*a, **k)


_actions.Member.bag_items = _bag_items_safe


def _cast(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._cast(*a, **k)


# 外层包装 _cast_wait / _cast_stats 都通过 _raw_cast 调到底层；它们只在 _raw_cast 不存在时才取一次，
# 所以这里直接替换 _raw_cast（行为和原版一样，只多记返回值），热更新后也生效
_actions.Member._raw_cast = _cast


def _fight(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._fight(*a, **k)


_actions.Member.fight = _fight


def _defend(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._defend(*a, **k)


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


def _p945_filter(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p945_filter(*a, **k)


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


def _cast_stats(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._cast_stats(*a, **k)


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


def _junk_ids(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._junk_ids(*a, **k)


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


def _bank_snapshot(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_snapshot(*a, **k)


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


def _prev_bankable(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._prev_bankable(*a, **k)


BANK_FP_NEAR = 600      # 用户 2026-11-25「去银行用飞行或者炉石」：落地飞行点离银行这么近才算能飞过去


def _bank_via(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_via(*a, **k)


BANK_FULL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_full.json")
BANK_MEM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_memory.json")   # P708：「no room」时间落盘，重启不丢（不放进 bank_memory.json，免得看板按角色名遍历时撞上）


def _bank_full_mark(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_full_mark(*a, **k)


def _bank_full_until(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._bank_full_until(*a, **k)


def _group_bank_raw_fm(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._group_bank_raw_fm(*a, **k)


def _rest(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._rest(*a, **k)


_M.rest = _rest


def _group_materials_raw_fm(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._group_materials_raw_fm(*a, **k)


def _loot_nearby(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._loot_nearby(*a, **k)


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


def _junk_ids_keep_set(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._junk_ids_keep_set(*a, **k)


_M.junk_ids = _junk_ids_keep_set


def _bankable(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._bankable(*a, **k)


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


def _p530_unstick(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p530_unstick(*a, **k)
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


def _p686_xmap(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p686_xmap(*a, **k)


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


def _group_bag_trip_raw_fm(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._group_bag_trip_raw_fm(*a, **k)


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


def approved(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.approved(*a, **k)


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


def ensure_leader(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.ensure_leader(*a, **k)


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


def far_trip_blocked(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.far_trip_blocked(*a, **k)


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


def _equip_upgrades(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._equip_upgrades(*a, **k)


_M.equip_upgrades = _equip_upgrades


_MOB_LV = _json.load(open(_os.path.join(_os.path.dirname(__file__), "mob_levels.json")))


def hop_toward(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.hop_toward(*a, **k)


def _seg_dist(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._seg_dist(*a, **k)


LAKE_SURFACE_Z = 57.0   # Lake Everstill 水面高度（P397：Glinting Mud 在 z≈42，水面 z≈57）


def _wsurf(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._wsurf(*a, **k)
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


def _explore_dry_fallback(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._explore_dry_fallback(*a, **k)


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


def _p942_team_siege(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p942_team_siege(*a, **k)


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


def _p965_help_gate(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p965_help_gate(*a, **k)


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


def _p602_hi(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p602_hi(*a, **k)


def _p602_pick(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p602_pick(*a, **k)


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


def _near_strong_spot(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._near_strong_spot(*a, **k)


P486_WATER_Z = 2.0       # P486：自己 z 低于它视为在水边 / 水里（海平面 z≈0）
P486_COAST_D = 150       # P486：水边撤退的最小距离
P427_FAR_D = 220         # P427：30 分钟内此处已 ≥2 人次死亡时，撤退点至少离队长这么远
P1005_RET_GAP = 10       # P1005：同一人撤退点两次改选至少隔这么多秒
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


def _p628_note(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p628_note(*a, **k)


def _p628_alt(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p628_alt(*a, **k)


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
                # P997：hp<50% 且 ≥2 只追兵时候选半径 ≤150 码（a4 撤 400 码、387 码没走到 11 秒死）；全都超出时不限（降级）
                _cap997 = ((m.st or {}).get("hp_pct") or 100) < 50 and len((m.st or {}).get("attacker_details") or []) >= 2
                _dds997 = [x for x in (d, d * 1.5, d * 2, d * 3, d * 4) if not (_cap997 and x > 150)] or [d, d * 1.5, d * 2, d * 3, d * 4]
                for _dd in _dds997:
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
                        _dds634 = [x for x in (d, d * 1.5, d * 2, d * 3) if not (_cap997 and x > 150)] or [d, d * 1.5, d * 2, d * 3]   # P997
                        for _dd in _dds634:
                            for _deg in range(0, 360, 22):
                                _a634 = _math.atan2(dy, dx) + _math.radians(_deg)
                                _px, _py = m.pos[0] + _math.cos(_a634) * _dd, m.pos[1] + _math.sin(_a634) * _dd
                                if _in_camp_zone(m.map, (_px, _py)) or _near_strong_spot(party, (_px, _py), STRONG_SPOT_R2):
                                    continue
                                if _SVW.p997_wet_pt(m.map, (_px, _py)):   # P997：「最稀的点」先排除水 / 海底点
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
                # P1005：13:52:17–13:52:38 撤退点 22 秒内改选 4 次（P508 / P427 各一次，两道令）。同一人距上次换点 <P1005_RET_GAP 秒不再换点，
                # 沿用上一个点；30 秒窗口到点（或本人 10 秒后）自动解除，不阻止撤退本身
                _last1005 = _p657[4] if len(_p657) > 4 else _p657[0]
                if _now657 - _last1005 < P1005_RET_GAP and (round(tx), round(ty)) != (round(_p657[2]), round(_p657[3])):
                    log_every(m.a, "p1005pt", 10, f"[P1005] 撤退点 {round(_now657 - _last1005)} 秒前刚定，{P1005_RET_GAP} 秒内不改选，沿用 "
                                                  f"{[round(_p657[2]), round(_p657[3])]}（本次想选 {[round(tx), round(ty)]}）")
                    tx, ty = _p657[2], _p657[3]
                if _p657[1] >= 2:
                    if (round(tx), round(ty)) != (round(_p657[2]), round(_p657[3])):
                        log_every(m.a, "p657pt", 20, f"[P657] 30 秒内撤退点已选 {_p657[1]} 次，沿用上一个 "
                                                     f"{[round(_p657[2]), round(_p657[3])]}（本次想选 {[round(tx), round(ty)]}）")
                    tx, ty = _p657[2], _p657[3]
                    m._p657_pt = (_p657[0], _p657[1] + 1, tx, ty, _last1005)
                else:
                    _chg1005 = (round(tx), round(ty)) != (round(_p657[2]), round(_p657[3]))
                    m._p657_pt = (_p657[0], _p657[1] + 1, tx, ty, _now657 if _chg1005 else _last1005)
            else:
                m._p657_pt = (_now657, 1, tx, ty, _now657)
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


def region_fallback(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.region_fallback(*a, **k)


def _area_r(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._area_r(*a, **k)


def party_level(party):
    """队伍等级：取平均值向下取整，不再只看最低的人（一个人低 1 级会把全队 10 级任务都判成太高）。"""
    lv = [x.level for x in party.members if x.level]   # 断线时 status 的 level 是 None（15:27 全服掉线后队长卡死在这里）
    return int(sum(lv) / len(lv)) if lv else 1


LOW_GAP = 99         # 用户 2026-11-21 21:1x 改：低等级任务都去做（卡住的由 _stall_watch 45 分钟后跳过）。原 5，用户 2026-11-20 15:00：比队伍低 5 级以上的任务不专程去接 / 做 / 交，路过再做
LOW_PASSBY = 300     # 「路过」：目标在这个距离内才顺手做


def too_low(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup.too_low(*a, **k)


def low_far(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.low_far(*a, **k)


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


def _full_present(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._full_present(*a, **k)


def _quest_above(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._quest_above(*a, **k)


def _p816_skip_fill(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p816_skip_fill(*a, **k)


def _p577_names(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p577_names(*a, **k)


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


def _overcap_near(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._overcap_near(*a, **k)


def _roamer_near(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._roamer_near(*a, **k)


def _hostile_density(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._hostile_density(*a, **k)


TURNIN_CAMP_N = 8        # P168：交任务点 80 码内敌对怪 ≥ 这么多只，算怪营
TURNIN_CAMP_FORCED_MAX = 10   # P514：用户指令放行的营地上限，80 码内 ≥ 这么多只仍不去
TURNIN_DEATH_R = 130     # P168：交任务点这么近有热死亡点就不去


P704_WALK_MAX = 1500   # P704：目的地超过这么远按飞行 / 炉石 / 地铁到达，不按步行路线查营地圈


def _p704_detour_ok(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p704_detour_ok(*a, **k)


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


def _p597_trip_check(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p597_trip_check(*a, **k)


def _p560_park_cluster(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._p560_park_cluster(*a, **k)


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


def _priest_heal_only(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._priest_heal_only(*a, **k)


def _use_skill(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._use_skill(*a, **k)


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


def _events_watch(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._events_watch(*a, **k)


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


def cast_time(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting.cast_time(*a, **k)


if not hasattr(_actions.Member, "_raw_cast"):
    _actions.Member._raw_cast = _actions.Member.cast


_HEAL_WAIT_GCD = {"Renew", "Lesser Heal", "Heal", "Greater Heal", "Flash Heal", "Power Word: Shield",
                  "Holy Light", "Flash of Light", "Healing Touch", "Rejuvenation", "Regrowth",
                  "Healing Wave", "Lesser Healing Wave"}


def _cast_wait(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._cast_wait(*a, **k)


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


def _mate_fight(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._mate_fight(*a, **k)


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


def high_value(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions.high_value(*a, **k)


def _all_members(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._all_members(*a, **k)


def _gear_gain(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._gear_gain(*a, **k)


def _mailbox(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._mailbox(*a, **k)


def _mail_item(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._mail_item(*a, **k)


# 小问题（第 30 轮）：清包不卖留给另一队的装备（actions 不在热更新列表，这里包一层 junk_ids）
if not hasattr(_actions.Member, "_raw_junk_ids"):
    _actions.Member._raw_junk_ids = _actions.Member.junk_ids


def _junk_ids_keep_reserved(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._junk_ids_keep_reserved(*a, **k)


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


def _needs_explore(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._needs_explore(*a, **k)


def group_explore(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.group_explore(*a, **k)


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


def _sell_at_then_organize(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._sell_at_then_organize(*a, **k)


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


def _session_want(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._session_want(*a, **k)


def _session_done(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._session_done(*a, **k)


def _bag_count(*a, **k):  # 已搬到 domains/crafting/sessions.py（拆分阶段 3-5），这里转发
    return _DOM_crafting_sessions._bag_count(*a, **k)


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


def _sell_at_then_session(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank._sell_at_then_session(*a, **k)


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


def _stall_watch(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests._stall_watch(*a, **k)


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




def pick_focus(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.pick_focus(*a, **k)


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




def _wrong_inn(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._wrong_inn(*a, **k)


def bind_new_hub(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.bind_new_hub(*a, **k)


def bind_inn(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.bind_inn(*a, **k)


def _bind_missing(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._bind_missing(*a, **k)


def _hearth_to_quests_raw_fm(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._hearth_to_quests_raw_fm(*a, **k)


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


def _emerg_defend(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._emerg_defend(*a, **k)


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


def _p949_detour(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p949_detour(*a, **k)


def _lw_detour(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._lw_detour(*a, **k)


_lib._walk_orig = getattr(_lib, "_walk_orig", None) or _lib._walk


def _walk_live(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._walk_live(*a, **k)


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




def hunt(*a, **k):  # 已搬到 domains/questing/quests.py（拆分阶段 3-5），这里转发
    return _DOM_questing_quests.hunt(*a, **k)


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




def hearth_to_quests(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel.hearth_to_quests(*a, **k)




def group_bag_trip(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.group_bag_trip(*a, **k)




BAG_STUCK_S = 1800      # 用户 2026-11-25「为什么法师背包满了没有回主城清理」：背包 0 格持续这么久就去银行


def _bag_stuck(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._bag_stuck(*a, **k)


def group_bank(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.group_bank(*a, **k)




def group_materials(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.group_materials(*a, **k)




def group_cleanup(*a, **k):  # 已搬到 domains/logistics/bags_bank.py（拆分阶段 3-5），这里转发
    return _DOM_logistics_bags_bank.group_cleanup(*a, **k)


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


def _walk_opp(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._walk_opp(*a, **k)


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


def _p693_released(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p693_released(*a, **k)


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


def _p711_fetch(*a, **k):  # 已搬到 domains/party/regroup.py（拆分阶段 3-5），这里转发
    return _DOM_party_regroup._p711_fetch(*a, **k)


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




def _bh_f_sick(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._bh_f_sick(*a, **k)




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


def _p905_no_force(*a, **k):  # 已搬到 domains/movement/travel.py（拆分阶段 3-5），这里转发
    return _DOM_movement_travel._p905_no_force(*a, **k)


_lib.P905_NO_FORCE_FN = _p905_no_force

P949_LV_GAP = 5          # P949：目标等级 ≥ 队伍最低 + 这么多级，P718 不强制起手
P949_HOLD_S = 90         # P949：同一轮最多这么久不强制起手（之后放行 P718 原逻辑，避免永远不还手）；静默 120 秒后重新计


def _p949_high_target(*a, **k):  # 已搬到 domains/combat/hunting.py（拆分阶段 3-5），这里转发
    return _DOM_combat_hunting._p949_high_target(*a, **k)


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




def _p1002_nearest(*a, **k):  # 已搬到 domains/survival/death_retreat.py（拆分阶段 3-5），这里转发
    return _DOM_survival_death_retreat._p1002_nearest(*a, **k)


def _p1002_help_tank(*a, **k):  # P1002：已在 domains/party/regroup.py，这里转发
    return _DOM_party_regroup._p1002_help_tank(*a, **k)


def _bh_f_p1002(m, party):  # 行为：P1002：坦克读到喊人就直接过去，不等队长
    try:
        if _p1002_help_tank(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p1002err", 300, f"[P1002] 坦克响应喊人出错：{repr(ex)[:100]}")
    return False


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
    _orch.B("lt_prelude", _lt_prelude, desc='登记小队、走进高级区炉石逃离、人工指令、寄信、装备坏了回城'),
    _orch.B("ct_status", common_tick_status, desc='common_tick：读状态；状态不全 / 在飞 / 困在地铁图先处理；路过补药水'),
    _orch.B("ct_death", common_tick_death, desc='common_tick：倒地等复活 / 放灵魂跑尸'),
    _orch.B("ct_water", common_tick_water, desc='common_tick：水里：先浮上来、上岸（survival.water）'),
    _orch.B("ct_zone_res", common_tick_zone_res, desc='common_tick：走进高等级区退回；复活后先回满'),
    _orch.B("ct_prep", common_tick_prep, desc='common_tick：残留攻击者、放弃灰任务、血量采样、冲副本入口'),
    _orch.B("ct_retreat", common_tick_retreat, desc='common_tick：队长喊撤：跟着撤'),
    _orch.B("ct_fight", common_tick_fight, desc='common_tick：有攻击者：自保 / 撤 / 治疗 / 还手'),
    _orch.B("ct_heal", common_tick_heal, desc='common_tick：治疗、复活队友'),
    _orch.B("ct_assist", common_tick_assist, desc='common_tick：虚弱期 / 协助队友 / 援助'),
    _orch.B("ct_upkeep", common_tick_upkeep, desc='common_tick：拾取、换装、背包 / 耐久 / 物品检查'),
    _orch.B("ct_gather", common_tick_gather, desc='common_tick：防篝火、顺路采集、磨刀石'),
    _orch.B("ct_rest", common_tick_rest, desc='common_tick：回血回蓝'),
    _orch.B("ct_buffs", common_tick_buffs, desc='common_tick：事件、光环、给全队加 buff、造水造面包'),
    _orch.B("lt_anchor_rest", _lt_anchor_rest, desc='定锚点、等回血'),
    _orch.B("lt_assist", _lt_assist, desc='队员在战斗：队长过去帮忙'),
    _orch.B("lt_ghosts", _lt_ghosts, desc='有人是灵魂：等 / 去接'),
    _orch.B("lt_repair", _lt_repair, desc='装备快坏且修理商在附近：先修'),
    _orch.B("lt_meet", _lt_meet, desc='灵魂医者处复活的人：中点汇合'),
    _orch.B("lt_sick", _lt_sick, desc='复活虚弱：原地等光环结束'),
    _orch.B("lt_far", _lt_far, desc='有人离队太远：等 / 回头接'),
    _orch.B("lt_bags", _lt_bags, desc='每分钟检查背包、存盘'),
    _orch.B("lt_leader_fix", _lt_leader_fix, desc='游戏队长对齐、困住脱身'),
    _orch.B("lt_cleanup", _lt_cleanup, desc='分装备 / 回城清包'),
    _orch.B("lt_train", _lt_train, desc='有新技能先学'),
    _orch.B("lt_work", _lt_work, final=True, desc="指令、杂事、找怪、路线、任务目标、刷怪、探索（7 段，共用 party._ltc）"),
]

FOLLOWER_BEHAVIORS = [
    _orch.B("p1002", _bh_f_p1002, desc='P1002：坦克读到喊人就直接过去，不等队长'),
    _orch.B("p948", _bh_f_p948, desc='P948：营内清路时队员不离坦克 >40 码'),
    _orch.B("sick", _bh_f_sick, desc='复活虚弱的人在外围跟着'),
    _orch.B("ft_hold", _ft_hold, desc='全队 hold（队长在长途赶路 / 办事）时原地等'),
    _orch.B("ct_status", common_tick_status, desc='common_tick：读状态；状态不全 / 在飞 / 困在地铁图先处理；路过补药水'),
    _orch.B("ct_death", common_tick_death, desc='common_tick：倒地等复活 / 放灵魂跑尸'),
    _orch.B("ct_water", common_tick_water, desc='common_tick：水里：先浮上来、上岸（survival.water）'),
    _orch.B("ct_zone_res", common_tick_zone_res, desc='common_tick：走进高等级区退回；复活后先回满'),
    _orch.B("ct_prep", common_tick_prep, desc='common_tick：残留攻击者、放弃灰任务、血量采样、冲副本入口'),
    _orch.B("ct_retreat", common_tick_retreat, desc='common_tick：队长喊撤：跟着撤'),
    _orch.B("ct_fight", common_tick_fight, desc='common_tick：有攻击者：自保 / 撤 / 治疗 / 还手'),
    _orch.B("ct_heal", common_tick_heal, desc='common_tick：治疗、复活队友'),
    _orch.B("ct_assist", common_tick_assist, desc='common_tick：虚弱期 / 协助队友 / 援助'),
    _orch.B("ct_upkeep", common_tick_upkeep, desc='common_tick：拾取、换装、背包 / 耐久 / 物品检查'),
    _orch.B("ct_gather", common_tick_gather, desc='common_tick：防篝火、顺路采集、磨刀石'),
    _orch.B("ct_rest", common_tick_rest, desc='common_tick：回血回蓝'),
    _orch.B("ct_buffs", common_tick_buffs, desc='common_tick：事件、光环、给全队加 buff、造水造面包'),
    _orch.B("ft_dungeon", _ft_dungeon, desc='副本里队长不在本图：出本接人 / 落点等'),
    _orch.B("ft_dive", _ft_dive, desc='队长在潜水：岸上原地等'),
    _orch.B("ft_puller", _ft_puller, desc='我是拉怪的人：远程开怪'),
    _orch.B("ft_pull_wait", _ft_pull_wait, desc='近战等远程把怪拉过来'),
    _orch.B("ft_rest", _ft_rest, final=True, desc="看怪拾取、集火目标、战场观察协助、等战斗、队长倒地、汇合 / 飞行、跟随（7 段，共用 m._ftc）"),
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
        elif _hw.mtime.get(_m.__name__) != _hw._mt(_m):
            # 和 brain 同一次部署改了的领域模块：brain 重载时先把它也重载，不然新 brain 的转发函数会调到旧模块里没有的名字
            # （2026-12-02 11:17 部署拆 leader_tick 时 _lt_anchor_rest 报了 21 次 AttributeError，就是因为它要等 SETTLE 才重载）
            try:
                _il.reload(_m)
                _hw.version[_m.__name__] = _hw.version.get(_m.__name__, 1) + 1
                _hw.log(f"[hot] {_m.__name__} 随 brain 一起重载 → v{_hw.version[_m.__name__]}")
            except Exception as _ex_rl:   # noqa: BLE001
                _hw.log(f"[hot] {_m.__name__} 随 brain 重载失败，保留旧版本: {str(_ex_rl)[:160]}")
        _hw.mtime[_m.__name__] = _hw._mt(_m)


def _hot_watch_all():
    """启动时登记热更新监视（2026-12-02 查队员空转时发现）。

    上面三处登记代码都在 brain 导入时运行，但进程刚启动时 run.py 是先 import brain、后 HOT.install，那时 hot._hot 还是 None，
    这些模块（orchestrator、各领域模块、watch、castgate）一个都没登记。要等 brain 第一次热更新才登记上；在那之前单独改它们不会生效。
    run.py 在 HOT.install 之后调用这里补登记；已经在监视的不动。"""
    hw = getattr(hot, "_hot", None)
    if hw is None:
        return 0
    mods = [T, P, RC, MAT, _danger0, _orch, _ZN, _SVR, _SVW, _watch, _gate]
    mods += [v for k, v in sorted(globals().items()) if k.startswith("_DOM_") and hasattr(v, "__file__")]
    n = 0
    for _m in mods:
        if _m.__name__ in hw.mtime:
            continue
        hw.mods.append(_m)
        hw.version[_m.__name__] = 1
        hw.mtime[_m.__name__] = hw._mt(_m)
        n += 1
    hw.log(f"[hot] 启动时补登记 {n} 个模块的热更新监视")
    return n

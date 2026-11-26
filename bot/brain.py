"""Party brain — the leader orchestrates everything as a group:

1. 接任务: 队长带全队到每个可接任务的 NPC，所有人各自接完。
2. 做任务: 一次聚焦一个任务，全队一起打；队员跟随 + 协助队长目标。
3. 交任务: 全队一起到交任务 NPC，各自交。
4. 清包: 每次交完任务，全队一起去商人处卖垃圾、穿装备，再继续。
5. 没任务: 全队找等级接近的怪刷。
"""
import random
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
            if not _os.path.exists(flag) and time.time() - _os.path.getmtime(runlog) > 180 \
                    and time.time() - last_auto > 600:
                last_auto = time.time()
                open(flag, "w").close()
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


import builtins as _bi
if not getattr(_bi, "_wow_stack_dumper", False):
    _bi._wow_stack_dumper = True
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
_hw = getattr(hot, "_hot", None)
if _hw is not None:
    for _m in (T, P, RC, MAT, _danger0):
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


def eta_txt(d):
    """'预计 N 秒，HH:MM:SS 到' for a walk of d yards (1.3× for non-straight routes)."""
    sec = max(1, int(d * 1.3 / RUN_SPEED))
    return f"预计 {sec // 60} 分 {sec % 60} 秒，{time.strftime('%H:%M:%S', time.localtime(time.time() + sec))} 到" \
        if sec >= 60 else f"预计 {sec} 秒，{time.strftime('%H:%M:%S', time.localtime(time.time() + sec))} 到"


def _gave_up(pos):
    """P67：lib.goto 对这个目的地已经「15 分钟内 ≥3 次 path unreachable，放弃这次行程」。"""
    try:
        hits = [t for t in _lib.UNREACH.get(_lib._ukey(pos[0], pos[1]), []) if time.time() - t < _lib.UNREACH_WIN]
        return len(hits) >= _lib.UNREACH_N
    except Exception:   # noqa: BLE001
        return False


class Party:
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
        self.focus = None               # quest id we're working on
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
            # 第 62 轮：07:16:46 牧师 Lesser Heal 读条 0.7 秒时被队长线程的 follow 打断（Linyeshone 线程 → a4），
            # 4 只怪围攻下自疗没放出来。读条中 / 战斗中 / 身边 40 码内有攻击者的人不开跟随；队长已死也不开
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
            if not mn or lv > mn - 3:
                return None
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
                         and x.st.get("pos") and dist(ld.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) <= _PW.PRESENT_R]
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
            _hot314 = _camp_hot(ld.map, ld.pos)
        except Exception:   # noqa: BLE001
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
                      f"[P314] 队长在营地危险区内（30 分钟内此处 170 码已死 {_hot314} 人次），被攻击也不停下硬打，全队撤出")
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

    def _travel_breath(self):
        """P114：长途赶路循环（集合、等人、跟随出发）一次最长 15 分钟，期间不走 common_tick 的防溺水。
        15:39–15:42 A 打完 Murloc 后队长停在 (-9301,1123,-19) 水下，队员走到他身边、出发 5 秒后三人溺水。
        有人在游泳就跑一遍 breath_guard；有人要上岸时全体解除跟随，等 3 秒再继续。"""
        sw = [x for x in self.members if self._alive(x) and x.st.get("swimming") and T.breath_guard(x, x.st)]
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
                [t.join(wait_s + 15) for t in ts]
                for x in lag:
                    x.status()
                if all(dist(x.pos, lp) > 40 for x in lag):
                    return False                         # 跟不上（卡住）：交回 gather 各自直接走
                continue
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
                if self._travel_attackers() or any(x.st.get("swimming") and T.breath_guard(x, x.st)
                                                   for x in self.members if self._alive(x)):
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
            for f in lost:
                if time.time() - pick.get(f.name, 0) < 600:
                    continue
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
                if dist(ld.pos, (fp["x"], fp["y"])) > PICKUP_MAX_D and time.time() - _sp.get(f.name, 0) >= 900:
                    log(ld.a, f"{f.name} 离队长 {round(dist(ld.pos, (fp['x'], fp['y'])))} 码，太远不回头接"
                              f"（>{PICKUP_MAX_D}），让他自己飞行 / 炉石追，队长照常出发")
                    continue
                log(ld.a, f"{f.name} 离队长 {round(dist(ld.pos, (fp['x'], fp['y'])))} 码，先回头接他再出发")
                goto(ld.a, fp["x"], fp["y"], fp["z"], tol=20, timeout=240)
                ld.status()
            try:
                self._follow_travel(pos)
            finally:
                self._unfollow_all()
            if not self._alive(ld):
                return                                   # P163：队长阵亡，残余队员不各自直走去目的地
        ts = [threading.Thread(target=goto, args=(m.a, *pos), kwargs={"tol": tol, "timeout": 60},
                               daemon=True) for m in self.members
              if (m.st.get("life") or {}).get("state", "alive") == "alive"]    # P76：灵魂不跟着全队走
        [t.start() for t in ts]
        deadline = time.time() + 150             # never wait forever for a stuck member
        for t in ts:
            t.join(max(0, deadline - time.time()))

    def at_npc(self, npc_name, pos, fn, only=None):
        """Bring the group to an NPC and run fn(member, npc_entity) for each member.
        P48：only=只有这些人要办事（训练师、买工具）。其他人最多等 3 分钟，没到就不等了。
        P51：15 分钟上限从出发时算（原来从 gather 之后算，实际等了 23 分钟）。"""
        t_start = time.time()
        rescue_stranded_ghost(self)                      # P219：灵魂卡死的队友先去尸体处复活，不要一直「等」他
        skip = self.__dict__.setdefault("_npc_skip", {})
        if skip.get(npc_name, 0) > time.time():
            log_every(self.leader.a, f"npcskip:{npc_name}", 600,
                      f"{npc_name} 连续 2 趟没走到，{round((skip[npc_name] - time.time()) / 60)} 分钟内不再去")
            return {}
        _d0 = dist(self.leader.pos, pos) if pos else 0
        if pos and not getattr(self, "_hearthing", False):
            self._hearthing = True
            try:
                maybe_hearth(self.leader, self, pos)      # 长途先用炉石（省路才用）
            finally:
                self._hearthing = False
        got = self.grab_followers()
        reached = {}
        try:
            self.gather(pos)
            if pos and _npc_trip_reroute(self, npc_name, pos, t_start, _d0):     # P96 补充
                self.gather(pos)
            results = {}

            def one(m):
                ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                # P27：没走到就继续走（被怪打断先打完再走），最多 3 段；超时按距离算
                for _ in range(3):
                    m.status()
                    if ent or not pos or dist(m.pos, pos) <= 10:
                        break
                    att = [a for a in m.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 30]
                    if m.st.get("combat") and att:
                        m.fight(min(att, key=lambda a: a.get("distance") or 99)["id"], timeout=45)
                    d = dist(m.pos, pos)
                    goto(m.a, *pos, tol=4, timeout=min(600, d / 5 + 60))
                    m.status()
                    ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                    if not ent and _same_stuck(m, pos, t_start) >= 2:
                        # P96 补充第 2 条：同一卡点已经两次「连续两段走不动」，不再按同一条路重试
                        log(m.a, f"去 {npc_name} 在 {[round(v) for v in m.pos]} 卡了 2 次，不再按原路重试")
                        break
                    if not ent and _gave_up(pos):
                        break                     # P67：goto 已「放弃这次行程」，这一趟不再重发
                if not ent and pos and len(pos) > 2 and pos[2] is not None and 10 < dist(m.pos, pos) <= 50 \
                        and abs(m.pos[2] - pos[2]) > 5:
                    # P63：停在 Kharanos 酒馆外 33–39 码、高出 20 码（屋顶 / 二楼外）。服务器直线走过不去，
                    # 用本地网格（含建筑 / 楼梯）规划一次从门口进去
                    log(m.a, f"离 {npc_name} {round(dist(m.pos, pos))} 码但高度差 {round(m.pos[2] - pos[2])} 码，"
                             f"按本地网格找门进去")
                    try:
                        _lib.nav_goto(m.a, *pos, tol=4, timeout=90)
                    except _lib.UnderAttack:
                        pass
                    m.status()
                    ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                reached[m.name] = bool(ent) or not pos or dist(m.pos, pos) <= 10
                if not ent:
                    if pos and dist(m.pos, pos) > 10:
                        log(m.a, f"没走到 {npc_name}（还差 {round(dist(m.pos, pos))} 码，"
                                 f"停在 {[round(v) for v in m.pos]}）")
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
                        t.join(min(120, max(1, _dl - time.time())))
                        if t.is_alive() and m is not self.leader:
                            # P51 第 2 条：等人时每 2 分钟写一行，不再十几分钟没有日志
                            try:
                                _lp = ((getattr(m.a, "_last_status", None) or {}).get("pos") or {})   # goto 轮询时更新
                                _dd = round(dist((_lp["x"], _lp["y"]), pos)) if pos and _lp else "?"
                            except Exception:   # noqa: BLE001
                                _dd = "?"
                            log(self.leader.a, f"去 {npc_name}：等 {m.name}（离目的地 {_dd} 码，"
                                               f"已 {round((time.time() - t_start) / 60)} 分钟）")
                            if isinstance(_dd, (int, float)):
                                if _best_d - _dd > 20:
                                    _best_d, _best_t = _dd, time.time()
                                elif time.time() - _best_t >= 300 and not (m.st or {}).get("combat"):
                                    log(self.leader.a, f"[P305] {m.name} 离 {npc_name} {_dd} 码，5 分钟没靠近"
                                                       f"（最近 {round(_best_d)} 码），判走不到，不再等")
                                    m.a._cancel = True
                                    break
            stuck = [m.name for m, t in zip(self.members, ts) if t.is_alive()
                     and (only is None or m.name in only or m is self.leader)]
            if stuck:
                log(self.leader.a, f"去 {npc_name}：{', '.join(stuck)} {round((time.time() - t_start) / 60)} "
                                   f"分钟还没走到，不再等")
                for m in self.members:
                    if m.name in stuck and m is not self.leader:
                        m.a._cancel = True       # 打断他的寻路（release 时清掉）
                # P89 重开第 3 条：超时没走到的 NPC 2 小时内不再专程去（B 02:17 放弃 Kelv Sternhammer，02:33 又去）
                skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 7200)
                log(self.leader.a, f"{npc_name} 记为走不到，2 小时内不再专程去")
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
                    skip[npc_name] = time.time() + 1800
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



def loot_method_for(party):
    """轮流拾取让掉落在队员之间均衡；但任务收集品（蜡烛、金粉…）在轮流拾取下只有轮到的人能拿，
    所以当前目标任务需要收集怪物掉落时临时用自由拾取。"""
    needs = getattr(party, "cur_needs", None) or {}
    if any(kind == "collect" for (kind, _n) in needs):
        return "free_for_all"
    return "round_robin"


_LOOT_SRC = {}


def loot_sources(item):
    """攻略里掉落这个任务物品的怪（kill_loot），按物品名小写缓存。
    例：Garrick's Head ← Garrick Padfoot。光靠物品名里的词去匹配怪名会漏掉这类"某某的东西"。"""
    k = item.lower()
    if k not in _LOOT_SRC:
        _LOOT_SRC[k] = {s["name"].lower() for q in Q.guide().values() for o in q.get("objectives") or []
                        if str(o.get("target", "")).lower() == k
                        for s in o.get("sources") or [] if s.get("kind") == "kill_loot" and s.get("name")}
    return _LOOT_SRC[k]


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


def attackable(e):
    return e.get("kind") == "creature" and e.get("alive", True) and "attack" in e.get("can", []) \
        and e.get("reaction") in ("hostile", "neutral") and not e.get("elite") \
        and (e.get("level") or 0) <= _PARTY_MIN_LVL["v"] + MAX_MOB_ABOVE \
        and not T.is_bad(e.get("id"))                       # P23：够不到/打不动的怪 15 分钟不选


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
        z = _surf if (_inwet and _inwet(m.map, (p["x"], p["y"]))) else p["z"] + SURFACE_STEP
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


def group_share_quest_items(m, party):
    """用户 2026-11-25「秃鹫肉队友拾取到有多的，分给未完成任务的队友 1 个」「以后类似的任务也是这个处理逻辑，例如蚌肉」：
    同一任务的收集目标，某人背包里比自己还要的多（自己目标已满、或任务已交 / 不在日志里），就交易给还差的人，
    给「对方还差的数」和「自己多出来的数」里小的那个。MCP trade_offer_item 的 count 会先把组拆开再放进交易窗口
    （cmangos-agentic SplitOffStack）；服务器还没部署拆组时 _actions._trade 看到窗口里数量不对会取消，
    这时退回「整组都是多余的才给」。双方都在队长 SHARE_R 码内、都没在战斗时才做，每 SHARE_EVERY 秒最多一次。"""
    if time.time() - getattr(party, "_share_t", 0) < SHARE_EVERY:
        return False
    party._share_t = time.time()
    if any(x.st.get("combat") for x in party.members):
        return False
    short = {}                                      # 物品名 → [(还差几个, 成员)]
    want = {}                                       # (成员名, 物品名) → 自己还要留几个
    for x in party.members:
        for q in Q.quest_log(x):
            for o in q.get("objectives_progress") or []:
                if o.get("type") != "collect" or not o.get("name"):
                    continue
                want[(x.name, o["name"])] = max(want.get((x.name, o["name"]), 0), int(o.get("need") or 0))
                gap = int(o.get("need") or 0) - int(o.get("have") or 0)
                if gap > 0 and q.get("status") == "incomplete":
                    short.setdefault(o["name"], []).append((gap, x))
    if not short:
        return False
    nosplit = getattr(party, "_share_nosplit", 0) > time.time() \
        or not getattr(_actions, "SPLIT_TRADE", False)                # 拆组刚失败过 / 加载的 actions 还是旧版：只给整组多余的
    for x in party.members:
        if not x.pos or dist(x.pos, m.pos) > SHARE_R:
            continue
        stacks = [it for it in (x.bag_items().get("items") or []) if it.get("name") in short]
        for nm in sorted({it["name"] for it in stacks}):
            mine = [it for it in stacks if it["name"] == nm]
            have = sum(int(i.get("count") or 0) for i in mine)
            spare = have - want.get((x.name, nm), 0)
            if spare <= 0:
                continue
            cands = [(g, y) for g, y in short[nm] if y is not x and y.pos and dist(y.pos, m.pos) <= SHARE_R
                     and not y.st.get("combat")]
            if not cands:
                continue
            g, y = max(cands, key=lambda c: c[0])
            n = min(spare, g)
            whole = next((it for it in mine if int(it.get("count") or 0) == n), None) or \
                next((it for it in mine if int(it.get("count") or 0) <= spare), None)
            if whole and (nosplit or int(whole.get("count") or 0) == n):
                give, n = [whole["id"]], int(whole.get("count") or 0)
            elif nosplit:
                log_every(m.a, f"share_split:{x.name}:{nm}", 1800,
                          f"[分任务物品] {x.name} 多 {spare} 个 {nm}，和自己要的在同一组，服务器还不能拆组，先不分")
                continue
            else:
                give = [(mine[0]["id"], n)]
            log(m.a, f"[分任务物品] {x.name} 多出 {spare} 个 {nm}，交易 {n} 个给还差 {g} 个的 {y.name}")
            ok = _actions.trade(x, y, give)
            if not ok and isinstance(give[0], tuple):
                party._share_nosplit = time.time() + 3600
            log(m.a, f"[分任务物品] {x.name} → {y.name} {nm}×{n}：{'成功' if ok else '没成功'}")
            return True
    return False


def _revive_bad_attackers(m, st):
    """P230：10:15:58 队长去帮 Linyeshthree 时看不到那只 Defias Cutpurse（离它 189 码），GHOST_FAILS 连续 2 次
    就把它标成「服务器残留的攻击者」60 分钟（BAD_TARGETS 全队共用）。10:19:09 它真的贴在 Linyeshthree 身上打
    （[观察] 1 码），common_tick 的 near_att 和 _defend 都过滤掉 bad 攻击者，Linyeshthree 站着挨打 35 秒死亡。
    这里：战斗中、被标 bad 的攻击者 ≤6 码时看一眼视野，它活着且 ≤8 码就是真怪，解除标记让后面正常还手。"""
    try:
        if not st.get("combat"):
            return
        near_bad = [x for x in (st.get("attacker_details") or [])
                    if (x.get("distance") or 99) <= 6 and T.is_bad(x.get("id"))]
        if not near_bad:
            return
        if time.time() - getattr(m, "_revive_t", 0) < 3:
            return
        m._revive_t = time.time()
        ids = {x.get("id") for x in near_bad}
        for e in m.look(limit=40):
            if e.get("id") in ids and e.get("alive", True) and (e.get("distance") or 99) <= 8:
                T.BAD_TARGETS.pop(e["id"], None)
                T.TARGET_FAILS.pop(e["id"], None)
                T.GHOST_FAILS.pop(e["id"], None)
                log_every(m.a, f"revive:{e['id']}", 30,
                          f"[P230] {e.get('name')} 被标成残留攻击者，但在 {round(e.get('distance') or 0)} 码内打我，解除标记并还手")
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "revive_err", 300, f"[P230] 出错：{repr(ex)[:80]}")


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
                return True
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "tram_rescue", 120, f"[地铁] 出站出错：{repr(ex)[:100]}")
    if (st.get("life") or {}).get("state") == "dead" and await_res(m, party):
        return True
    if m.handle_death():
        return True
    if _surface_in_fight(m, st):         # 用户 2026-11-25：在水里开打，先浮到水面再打
        return True
    if T.breath_guard(m, st):            # 防溺水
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
    _rt = getattr(party, "_retreat", None) if party is not None else None
    if _rt and time.time() < _rt[0] and m is not party.leader and \
            (st.get("life") or {}).get("state") in (None, "alive"):
        # P134 第 4 条：队长喊「全队撤」时队员（尤其治疗）停手一起撤到撤退点；被打的人自己也往撤退方向跑
        # P184：11:20:32 撤退 → 11:21:06 法师被 Dust Devil 追打到死（血量 100→0），这个分支每 tick 提前 return，
        # 到不了下面的 _strong_selfsave。撤退途中被高级/稀有怪追着打、10 秒掉 ≥20% 血时也自己背离怪跑
        if near_att and _strong_selfsave(m, party, near_att):
            return True
        if dist(m.pos, (_rt[1], _rt[2])) > 8:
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
        if _strong_flee(m, party, near_att):           # P190：被 ≥+8 级 / 稀有怪打，立刻全队撤，不等掉血也不换目标拉仇恨
            return True
        if _strong_selfsave(m, party, near_att):       # P179
            return True
        if _retreat_to_leader(m, party, near_att):     # P94 第 2 条
            return True
        if _melee_selfsave(m, party, near_att):        # P200：近战/潜行 hp<40% 且 ≥2 只怪围，先保命
            return True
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
    if not st.get("combat") and st.get("hp_pct", 100) >= 25:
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
                    and not any(b.get("id") == a.get("id") for b in st.get("attacker_details") or []):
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
        m.a._no_attack_until = time.time() + 20   # and don't let the walk keep aborting for it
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


# ---------------- leader ----------------
def accept_fn(party):
    def fn(m, ent):
        r = m.a.call("interact", target=ent["id"])
        # P102 第 2 条：接/交任务的 NPC 是飞行管理员，顺手开飞行点（铁炉堡 Gryth Thurden 从没开过）
        if ent.get("name") and ent["name"] not in party.fp_known.get(m.name, set()) \
                and ("flightmaster" in (ent.get("roles") or []) or any(f["npc"] == ent["name"] for f in _FMS)):
            fr = m.a.call("flight_map", target=ent["id"])
            if not (isinstance(fr, dict) and fr.get("error")):
                party.fp_known.setdefault(m.name, set()).add(ent["name"])
                here, _ = _fp_nodes(fr)
                if here is not None:
                    party.fp_node[ent["name"]] = here
                log(m.a, f"[飞行] 在任务 NPC {ent['name']} 身上顺手开了飞行点")
                party.save()
        got = []
        for q in (r.get("quests_available", []) if isinstance(r, dict) else []):
            if Q.skip_quest(q, getattr(m, "level", None)):
                continue
            res = m.a.call("accept_quest", target=ent["id"], quest=q["id"])
            if not (isinstance(res, dict) and res.get("error")):
                party.givers[q["id"]] = ent["name"]
                party.__dict__.setdefault("_accepted_at", {})[q["id"]] = time.time()   # 刚接的任务：补接时放宽距离
                got.append(q.get("title"))
        if got:
            log(m.a, f"接任务 {got} ← {ent['name']}")
            try:
                import questplan as QP
                Q.invalidate(m)
                QP.ensure(m, Q.quest_log(m, fresh=True), log)    # 接任务就看攻略
            except Exception as ex:   # noqa: BLE001 — plan must never block accepting
                log(m.a, f"[攻略] 生成计划失败：{repr(ex)[:100]}")
        return got
    return fn


def turnin_fn(m, ent):
    n = Q.try_turn_in(m, ent)
    Q.invalidate(m)
    if n:
        m.equip_upgrades()                 # quest rewards land in the bags: wear them now
    return n


def turnin_accept_fn(party):
    acc = accept_fn(party)

    def fn(m, ent):
        n = turnin_fn(m, ent)
        acc(m, ent)                    # the ender usually offers the follow-up right away
        Q.invalidate(m)
        return n
    return fn


def group_quest_plans(m, party):
    """接任务就看攻略：给日志里每个新任务生成计划（questplan，写 bot/quest_plans.json 并记日志），
    并按计划先做伴随任务。例：Bitter Rivals 的交付木桶平时不刷出，要先接 Distracting Jarven，
    在 Innkeeper Belm 买 Thunder Ale 交给 Jarven；交掉后马上回去交 Bitter Rivals（木桶只出现一会儿）。"""
    import questplan as QP
    logs = {x.name: Q.quest_log(x) for x in party.members}
    for x in party.members:
        QP.ensure(x, logs[x.name], log)
    if party.cleanup or any(x.st.get("combat") for x in party.members):
        return False
    done = Q._done_map()
    state = party.__dict__.setdefault("_comp", {})     # companion id -> time last tried to accept
    for qid in {q["id"] for ql in logs.values() for q in ql if q.get("status") != "failed"}:
        holders = [x for x in party.members if any(q["id"] == qid for q in logs[x.name])]
        for c in QP.companions_todo(qid):
            cid, giver = c["id"], c.get("giver") or {}
            if giver.get("kind") != "npc" or giver.get("x") is None:
                continue                                  # object-given companions (403) need nothing from us
            finished = [x for x in holders if cid in done.get(x.name, set())]
            if c.get("repeatable"):
                # 可重复的伴随任务（Distracting Jarven）：交掉只触发一次 71 秒的窗口，错过了要重做，不算「已完成」
                finished = []
            if finished and not state.get(f"fin:{cid}:{qid}"):
                # 伴随任务刚交掉：主任务的交付点现在出现了，清掉以前的失败/跳过记录，马上去交
                state[f"fin:{cid}:{qid}"] = time.time()
                for k in ("obj_skip", "_far_skip", "_obj_fail_n"):
                    party.__dict__.get(k, {}).pop(qid, None)
                end = (QP.PLANS.get(qid) or {}).get("ender") or {}
                party.__dict__.get("npc_fail", {}).pop(end.get("name"), None)
                Q.OBJ_FAIL.pop(end.get("name"), None)
                party.save()
                log(m.a, f"[攻略] 伴随任务 [{c['name']}] 已交，马上去交 [{(QP.PLANS.get(qid) or {}).get('title')}]")
                continue
            need = [x for x in holders if (c.get("repeatable") or cid not in done.get(x.name, set()))
                    and not any(q["id"] == cid for q in logs[x.name])]
            if not need or time.time() - state.get(cid, 0) < 1800:
                continue
            pos = (giver["x"], giver["y"], giver["z"])
            if dist(m.pos, pos) > QITEM_TRIP_MAX:
                continue
            _mlv = (Q.guide().get(qid) or {}).get("level")
            if low_far(m, party, _mlv, pos) or low_far(m, party, c.get("level") or (Q.guide().get(cid) or {}).get("level"), pos):
                log_every(m.a, f"lowcomp:{cid}", 1800,
                          f"[攻略] [{(QP.PLANS.get(qid) or {}).get('title')}]（{_mlv} 级）的伴随任务 [{c['name']}] 太低级，"
                          f"{round(dist(m.pos, pos))} 码外，不专程去接，路过再做")
                continue
            state[cid] = time.time()
            names = {x.name for x in need}
            log(m.a, f"[攻略] [{(QP.PLANS.get(qid) or {}).get('title')}] 要先做伴随任务 [{c['name']}]："
                     f"全队去 {giver.get('name')} 接（{'/'.join(names)}，{round(dist(m.pos, pos))} 码）")

            def fn(mem, ent, cid=cid, names=names):
                if mem.name not in names or not ent:
                    return None
                mem.a.call("interact", target=ent["id"])
                res = mem.a.call("accept_quest", target=ent["id"], quest=cid)
                ok = not (isinstance(res, dict) and res.get("error"))
                log(mem.a, f"接伴随任务 [{c['name']}] ← {ent['name']}：{'成功' if ok else str(res)[:120]}")
                if ok:
                    party.givers[cid] = ent["name"]
                    Q.invalidate(mem)
                return ok
            party.at_npc(giver["name"], pos, fn, only=names)
            return True
    return False


NEAR_TURNIN = 150       # 已完成任务的交付人就在这么近时，先交任务再做别的（买东西、开飞行点、炉石）


def near_turnin(m, party):
    """有人的任务已完成、交付人（攻略/计划坐标）就在 NEAR_TURNIN 码内。
    15:07 B 已在 Ragnar 楼里、Beer Basted Boar Ribs 齐了，却先去买 Thunder Ale、开飞行点，炉石回了 Thelsamar。"""
    import questplan as QP
    for x in party.members:
        for q in Q.quest_log(x):
            if q.get("status") != "complete":
                continue
            end = (Q.guide().get(q["id"]) or {}).get("ender") or (QP.PLANS.get(q["id"]) or {}).get("ender") or {}
            if end.get("x") is not None and dist(m.pos, (end["x"], end["y"])) <= NEAR_TURNIN:
                return q
    return None


def group_accept(m, party, ents):
    if "no_accept" in (getattr(party, "_mig_flags", None) or ()):
        return False                                 # 转场清任务中：不接新任务
    givers = [e for e in ents if e.get("kind") == "npc" and e.get("quest_status") == "available"
              and time.time() - party.done_givers.get(e["name"], 0) > 60]
    if not givers:
        return False
    g = min(givers, key=lambda e: e["distance"])
    log(m.a, f"全队去 {g['name']} 接任务")
    party.at_npc(g["name"], g["pos"], accept_fn(party))
    party.done_givers[g["name"]] = time.time()
    return True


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


def _prereq_of():
    """攻略里当过别的任务前置的任务 id（The Defias Brotherhood 142 → 155 → 166 …：放了就断链）。"""
    G = Q.guide()
    if _PREREQ_OF.get("n") != len(G):
        s = set()
        for g in G.values():
            p = g.get("prereq")
            for v in (p if isinstance(p, (list, tuple)) else [p]):
                if str(v).lstrip("-").isdigit():
                    s.add(abs(int(v)))
        _PREREQ_OF.update(n=len(G), s=s)
    return _PREREQ_OF["s"]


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
        if st == "complete" or qid in keep:
            continue
        lv = Q.quest_level(q)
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


def fit_quests_nearby(m, party):
    """攻略里发任务 NPC 在 PICKUP_R 内、等级合适、队里有人能接（等级 / 前置 / 种族都够，没接过、没交过、不是灰色）的任务。
    返回 [(qid, title, giver, giver_pos, [能接的人])]，按「能接的人多 → 等级高 → 距离近」排。"""
    plv = party_level(party)
    giveup = set(Q.SKIP_QUESTS) | set(getattr(RC.book(party), "SKIP_QUESTS", ()) or ())
    held = {x.name: {q.get("id") for q in Q.quest_log(x)} for x in party.members}
    out = []
    for qid, g in Q.guide().items():
        lv = g.get("level") or 0
        if not (plv + PICKUP_LV[0] <= lv <= plv + PICKUP_LV[1]) or qid in giveup or g.get("required_classes") \
                or Q.skip_quest({"id": qid, "title": g.get("name")}):
            continue
        gv = g.get("giver") if isinstance(g.get("giver"), dict) else {}
        if gv.get("kind") != "npc" or gv.get("map") != m.map or gv.get("x") is None:
            continue
        pos = (gv["x"], gv["y"], gv.get("z") or m.pos[2])
        if dist(m.pos, pos) > PICKUP_R:
            continue
        dropped = party.__dict__.get("_dropped_q") or {}
        who = [x.name for x in party.members if qid not in held[x.name] and not Q.has_done(x.name, qid)
               and (x.level or 0) >= (g.get("min_level") or 1) and _prereq_ok(x, qid)
               and not Q.is_gray(lv, x.level or 0)
               and time.time() - dropped.get((x.name, qid), 0) > DROP_DROPPED_S    # 刚为腾日志放弃的不接回来
               and can_take(m, party, x, qid)]       # 日志满了要有可放弃的任务（接之前再放弃）
        if who:
            out.append((qid, g.get("name"), gv["name"], pos, who))
    out.sort(key=lambda t: (-len(t[4]), -((Q.guide().get(t[0]) or {}).get("level") or 0), dist(m.pos, t[3])))
    return out


def group_pickup_fit(m, party):
    """用户 2026-11-23「查一下攻略附近哪里有更合适的任务，去接取一下，然后去做等级更合适的任务」：
    附近有合适等级、还没接的任务就全队去接（同一个 NPC 15 分钟最多去一次，到了面前接不到的记下来不再去）。"""
    if trip_locked(party):
        return False
    tries = party.__dict__.setdefault("_pickup_try", {})
    nooffer = party.__dict__.setdefault("_fill_nooffer", {})
    for qid, title, giver, pos, who in fit_quests_nearby(m, party):
        who = [n for n in who if nooffer.get((qid, n), 0) < FILL_GIVEUP]
        if not who or time.time() - tries.get(giver, 0) < 900 or party.skip_focus.get(qid, 0) >= time.time():
            continue
        tries[giver] = time.time()
        log(m.a, f"[接任务] 附近有合适的任务 [{title}]（{(Q.guide().get(qid) or {}).get('level')} 级，队伍 "
                 f"{party_level(party)} 级），{'/'.join(who)} 还没接，全队去 {giver} 接（{round(dist(m.pos, pos))} 码）")
        for x in party.members:              # 日志满的人先腾一格
            if x.name in who and log_room(x) <= 0:
                make_room(m, party, x, title)
        res = party.at_npc(giver, pos, accept_fn(party)) or {}
        party.done_givers[giver] = time.time()
        for nm in who:
            if nm in res and title not in (res.get(nm) or []):
                nooffer[(qid, nm)] = nooffer.get((qid, nm), 0) + 1
        return True
    return False


def _prereq_ok(x, qid):
    """x 能不能接 qid：种族符合（攻略 required_races 位掩码），且前置任务（prereq）已经交了或没有前置。"""
    g = Q.guide().get(qid) or {}
    races = g.get("required_races") or 0
    if races:
        import stats as _stx
        rid = _stx.RACE_ID.get(x.name)
        if rid and not (int(races) & (1 << (rid - 1))):
            return False                  # A Swift Message 只给人类：矮人 / 侏儒接不到
    pre = g.get("prereq")
    if not pre:
        return True
    pres = pre if isinstance(pre, (list, tuple)) else [pre]
    return all(Q.has_done(x.name, int(p)) for p in pres if str(p).lstrip("-").isdigit() and int(p) > 0)


def catch_up_quests(m, party):
    """低等级成员还没做、高等级成员已经交了的本区 CATCH_LV 级任务，且低等级成员现在就能接（等级、前置都够）。
    返回 [(qid, title, giver_name, giver_pos, [低等级人名])]，按任务等级、距离排。"""
    hi = max(x.level or 0 for x in party.members)
    lows = [x for x in party.members if (x.level or 0) <= hi - CATCH_GAP]
    if not lows:
        return []
    highs = [x for x in party.members if x not in lows]
    zone = m.st.get("zone")
    held = {x.name: {q.get("id") for q in Q.quest_log(x)} for x in lows}
    giveup = set(Q.SKIP_QUESTS) | set(getattr(RC.book(party), "SKIP_QUESTS", ()) or ())
    done_hi = set()
    for y in highs:
        done_hi |= {int(q) for q in Q._done_map().get(y.name, set())}
    out = []
    for qid in done_hi:
        g = Q.guide().get(qid) or {}
        lv = g.get("level") or 0
        if not (CATCH_LV[0] <= lv <= CATCH_LV[1]) or g.get("zone") != zone or qid in giveup \
                or g.get("required_classes") or Q.skip_quest({"id": qid, "title": g.get("name")}):
            continue
        gv = g.get("giver") if isinstance(g.get("giver"), dict) else {}
        if gv.get("kind") != "npc" or gv.get("map") != m.map or gv.get("x") is None:
            continue
        who = [x.name for x in lows if qid not in held[x.name] and not Q.has_done(x.name, qid)
               and (x.level or 0) >= (g.get("min_level") or 1) and _prereq_ok(x, qid)
               and not Q.is_gray(lv, x.level or 0) and log_room(x) > 0]   # 追平任务不为它放弃别的任务
        if who:
            out.append((qid, g.get("name"), gv["name"], (gv["x"], gv["y"], gv["z"]), who))
    out.sort(key=lambda t: ((Q.guide().get(t[0]) or {}).get("level") or 99, dist(m.pos, t[3])))
    return out


def group_catch_up(m, party):
    """用户 2026-11-21：高等级的人回头支援低等级的人。低等级成员缺的本区 10–13 级任务（高等级的已经交了），
    全队一起去发任务的 NPC 那里帮他接；接到后由 lagging_quests（只有队员有的任务优先）带全队一起做。"""
    if len(party.members) < 2 or trip_locked(party):
        return False
    tries = party.__dict__.setdefault("_catch_try", {})
    nooffer = party.__dict__.setdefault("_fill_nooffer", {})
    for qid, title, giver, pos, who in catch_up_quests(m, party):
        who = [n for n in who if nooffer.get((qid, n), 0) < FILL_GIVEUP]
        if not who or time.time() - tries.get(qid, 0) < 900 or dist(m.pos, pos) > CATCH_RADIUS:
            continue
        if party.skip_focus.get(qid, 0) >= time.time():
            continue
        tries[qid] = time.time()
        log(m.a, f"[支援] {'/'.join(who)} 还没做 [{title}]（{(Q.guide().get(qid) or {}).get('level')} 级，"
                 f"高等级队友已经交了），全队去 {giver} 帮他接（{round(dist(m.pos, pos))} 码）")
        res = party.at_npc(giver, pos, accept_fn(party)) or {}
        party.done_givers[giver] = time.time()
        for nm in who:
            if nm in res and title not in (res.get(nm) or []):
                nooffer[(qid, nm)] = nooffer.get((qid, nm), 0) + 1
                if nooffer[(qid, nm)] >= FILL_GIVEUP:
                    log(m.a, f"[支援] {nm} 在 {giver} 面前 {FILL_GIVEUP} 次都接不到 [{title}]，不再为他回来接")
        return True
    return False


def group_fill_missing(m, party, recent_only=False):
    """P13: a teammate lacks a quest the others are doing (wasn't there when it was accepted):
    if its giver is close, take the group back so they get it too — otherwise they earn no quest XP.
    用户 2026-11-23「为什么法师没有雷霆啤酒任务，其他人就开始做了」：09:29 全队接 Thunderbrew Lager 时法师在路上被打、
    随后死亡，没到 NPC 面前；复活后队长先按攻略用炉石走了，NPC 超出 300 码就再也不补。现在全队刚接（FILL_RECENT_S 内）
    的任务有人没接到时，补接排在攻略行程前面（recent_only=True），距离放宽到 FILL_RECENT_RADIUS。"""
    if len(party.members) < 2:
        return False
    acc = party.__dict__.get("_accepted_at") or {}
    now = time.time()
    if recent_only and not any(now - t < FILL_RECENT_S for t in acc.values()):
        return False
    held = {}
    have = {}
    for mem in party.members:
        for q in Q.quest_log(mem):
            have.setdefault(q["id"], set()).add(mem.name)   # P73：已完成（目标满了）的也算「有」
            if q.get("status") == "incomplete":
                held.setdefault(q["id"], (q.get("title"), set()))[1].add(mem.name)
    tries = party.__dict__.setdefault("_fill_try", {})
    nooffer = party.__dict__.setdefault("_fill_nooffer", {})    # P152：(qid, 人名) → 到了 NPC 面前也没接到的次数
    for qid, (title, names) in held.items():
        recent = now - acc.get(qid, 0) < FILL_RECENT_S
        if recent_only and not recent:
            continue
        names = names | have.get(qid, set())
        missing = [x.name for x in party.members if x.name not in names and not Q.has_done(x.name, qid)  # P39
                   and nooffer.get((qid, x.name), 0) < FILL_GIVEUP   # P152：到了面前两次都没接到，不再补
                   and _prereq_ok(x, qid)       # 2026-11-21：前置任务没做的接不到（Westfall Stew 38 要先交 36）
                   and can_take(m, party, x, qid)   # 2026-11-25：等级不够、日志满又放不掉的不算「缺」
                   and (x.st.get("life") or {}).get("state") in (None, "alive")]   # 死了 / 跑尸的等复活再补
        if not missing or time.time() - tries.get(qid, 0) < (180 if recent else 900):
            continue
        g = Q.guide().get(qid) or {}
        if g.get("required_classes"):
            continue                              # class quest: others can't have it anyway
        gv = g.get("giver") if isinstance(g.get("giver"), dict) else {}
        giver = party.givers.get(qid) or (gv.get("name") if gv.get("kind") != "object" else None)
        if not giver:
            continue
        pos = next((e["pos"] for e in m.look(limit=80) if e["name"] == giver), None)
        if not pos:
            pts, _ = world.find(m.map, giver, "npcs")
            pos = min(pts, key=lambda p: dist(m.pos, p)) if pts else None
        if not pos or dist(m.pos, pos) > (FILL_RECENT_RADIUS if recent else FILL_RADIUS):
            continue
        tries[qid] = time.time()
        log(m.a, f"{'/'.join(missing)} 没有 [{title}]，全队回 {giver} 补接（{round(dist(m.pos, pos))} 码）")
        for x in party.members:              # 日志满的人先腾一格
            if x.name in missing and log_room(x) <= 0:
                make_room(m, party, x, title)
        res = party.at_npc(giver, pos, accept_fn(party)) or {}
        party.done_givers[giver] = time.time()
        # P152：到了 NPC 面前（res 里有这个人）却没接到这个任务 → 记一次；累计 FILL_GIVEUP 次就不再为这个人回来补
        # （The People's Militia 60 分钟补 5 次、Westfall Stew 2 次，a2/a5 每次只接到别的任务，整队白走 120–260 码）
        for nm in missing:
            if nm in res and title not in (res.get(nm) or []):
                nooffer[(qid, nm)] = nooffer.get((qid, nm), 0) + 1
                if nooffer[(qid, nm)] >= FILL_GIVEUP:
                    log(m.a, f"[补接] {nm} 在 {giver} 面前 {FILL_GIVEUP} 次都接不到 [{title}]，不再为他回来补")
        return True
    return False


FP_DISCOVER_R = 60      # 飞行管理员在这么近就过去开飞行点
FLY_MIN_SAVE = 700      # 飞过去至少比走路省这么多码才飞
PICKUP_MAX_D = 1500     # P282：队员离队长超过这么远，队长出发前不回头接
GHOST_WAIT_S = 240      # P346：≥2 名队员死亡 / 灵魂时，队长出发长途行程前最多原地等这么久
FP_NEAR_START = 900     # 出发点这么远内要有全队都开过的飞行管理员（原 250：只有站在飞行点旁才会飞）
FP_NEAR_DEST = 600      # 目的地附近这么远内要有全队都开过的飞行管理员（原 300）
FLY_COST = 0.25         # 飞行 1 码折算成跑步多少码（飞行约 30 码/秒，跑步 7 码/秒）
FLY_FAR_WALK = 1500     # 用户 2026-11-22：直线这么远以上算长途，飞行只按总路程判断（不限起降点远近）
FLY_MIN_SAVE_FAR = 300  # 长途飞过去省这么多码（折算后）就飞
FLY_REVERSE_BLOCK_S = 300  # P267：刚从 X 飞到 Y 后，这么多秒内不从 Y 飞回 X
WALK_DETOUR = 1.3       # 长途走路的绕路系数（同 eta_txt）：直线距离 × 1.3 才是实际要走的
_FMS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "..", "guide", "data", "flight_masters.json")))


def _fp_nodes(r):
    """flight_map 返回里的 当前航点 和 可飞的目的地列表（兼容几种字段名）。"""
    if not isinstance(r, dict):
        return None, []
    here = r.get("current_node") or r.get("current") or r.get("here") or r.get("node") or r.get("this_node")
    if isinstance(here, dict):  # P55：服务器给 {'name': ..., 'node': 4}
        here = here.get("node", here.get("id"))
    dests = r.get("destinations") or r.get("nodes") or r.get("routes") or []
    out = []
    for d in dests:
        if isinstance(d, dict) and d.get("id", d.get("node")) is not None:
            d = dict(d)
            d.setdefault("id", d.get("node"))
            out.append(d)
    return here, out


FP_GUIDE_R = 250        # P60：攻略表里的飞行管理员在这么近、有人没开过点，也专程过去开


def discover_flight_points(m, party, ents):
    """路过飞行管理员（role flightmaster）时，有人还没开过这个点就全队过去开一下（flight_map 会自动开点），
    顺便记下这个飞行管理员对应的航点 id，之后才能飞到这里。
    P60：A 在 Dungar Longdrink 身边交了任务，先被绑炉石带走 185 码，60 码内看不到他就没开点。
    现在也看 guide/data/flight_masters.json：250 码内有人没开过的飞行管理员就过去开（同一个 30 分钟最多试一次）。"""
    if any(x.st.get("combat") for x in party.members):
        return False
    fms = [e for e in ents if "flightmaster" in (e.get("roles") or []) and e.get("distance", 99) < FP_DISCOVER_R]
    fms = [e for e in fms if not (all(e["name"] in party.fp_known.get(x.name, set()) for x in party.members)
                                  and e["name"] in party.fp_node)]
    if not fms:
        tried = party.__dict__.setdefault("_fp_try", {})
        for f in _FMS:
            if f.get("map") != m.map or dist(m.pos, (f["x"], f["y"])) > FP_GUIDE_R:
                continue
            if all(f["npc"] in party.fp_known.get(x.name, set()) for x in party.members):
                continue
            if time.time() - tried.get(f["npc"], 0) < 1800:
                continue
            tried[f["npc"]] = time.time()
            fms = [{"name": f["npc"], "pos": [f["x"], f["y"], f["z"]]}]
            break
    if not fms:
        return False
    fm = fms[0]
    before = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) \
        if party.members else set()
    log(m.a, f"全队去 {fm['name']} 开飞行点")
    first = {}

    def fn(mem, ent):
        r = mem.a.call("flight_map", target=ent["id"])
        if isinstance(r, dict) and r.get("error"):
            log(mem.a, f"[飞行] {ent['name']} 开点失败: {str(r['error'])[:80]}")
            return False
        party.fp_known.setdefault(mem.name, set()).add(ent["name"])
        here, dests = _fp_nodes(r)
        if here is not None:
            party.fp_node[ent["name"]] = here
        first.setdefault("r", r)
        return True
    party.at_npc(fm["name"], fm["pos"], fn)
    if fm["name"] not in party.fp_node and first.get("r") is not None:
        log(m.a, f"[飞行] {fm['name']} 的 flight_map 返回里没认出当前航点 id，原文: {str(first['r'])[:300]}")
    after = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) \
        if party.members else set()
    far = party.__dict__.get("_far_skip") or {}
    if after - before and far:
        # P60 第 4 条：开了新飞行点，之前因为「飞不过去」跳过的交任务重新判断（Return to Lewis 6285）
        log(m.a, f"[飞行] 全队开了新飞行点 {', '.join(sorted(after - before))}，"
                 f"清掉 {len(far)} 个「太远不专程去」的任务跳过记录，重新判断")
        far.clear()
    party.save()
    return True


SLOW_TRIP_X = 2.0        # P96：「全队前往」实际用时超过预计这么多倍
SLOW_TRIP_LEFT = 400     # 且还剩这么多码时，按实际速度重算走路成本，再试一次飞行 / 炉石
LAG_LOW_GAP = 99         # 用户 2026-11-21 关掉（原 7）。P207：落后任务比队伍最低等级低这么多级以上不专程补（灰名怪没经验）
SLOW_TRIP_MAX_S = 600    # P202：或者已走（不含打怪 / 办事）这么多秒还没到，也算「赶路太慢」
WALK_GAP_S = 20          # P112：两次「全队前往」检查间隔超过这么多秒，中间的时间不算走路


def _slow_trip_reroute(m, party, p):
    """P96：A 从暴风城回 Westfall 直线翻山，1407 码走了 25 分钟以上（约 45 码/分，正常约 400 码/分）。
    maybe_fly / maybe_hearth 按直线距离判断不划算。这里记下这一趟的起点和时间，用时超过预计 2 倍、
    还剩 400 码以上时，用「直线距离 × 实际变慢的倍数」当走路成本重试一次（每趟最多一次）。"""
    spot = (round(p[0]), round(p[1]))
    now = time.time()
    d = dist(m.pos, p)
    obs = party.__dict__.get("_walk_obs")
    if not obs or dist(obs[0], spot) > 50 or now - obs[4] > 600:
        party._walk_obs = (spot, now, d, False, now, 0.0)
        return False
    # P112 第 2 条：两次调用间隔超过 WALK_GAP_S 秒，说明这段时间在打怪、清包、断线（14:28 502 约 85 秒）或改去别处，
    # 不算走路时间；原来 12 分钟里大半在干别的，算出「慢 17.1 倍」
    gap = now - obs[4]
    paused = (obs[5] if len(obs) > 5 else 0.0) + (gap if gap > WALK_GAP_S else 0.0)
    party._walk_obs = (*obs[:4], now, paused)
    spot0, t0, d0, tried = obs[:4]
    el = max(1.0, now - t0 - paused)
    est = d0 * 1.3 / RUN_SPEED + 60
    if tried or (el < SLOW_TRIP_X * est and el < SLOW_TRIP_MAX_S) or d < SLOW_TRIP_LEFT:
        return False
    party._walk_obs = (spot0, t0, d0, True, now, paused)
    speed = max((d0 - d) / el, 0.3)                      # 码/秒
    slow = max(1.0, RUN_SPEED / 1.3 / speed)
    log(m.a, f"[赶路太慢] 去 {list(spot)} 已走 {round(el / 60)} 分钟（预计 {round(est / 60)} 分钟，"
             f"另有 {round(paused / 60)} 分钟在打怪 / 办事 / 断线不算），"
             f"实际 {round(speed * 60)} 码/分，按慢 {slow:.1f} 倍重算，试飞行 / 炉石")
    party._walk_slow = slow
    try:
        return bool(maybe_hearth(m, party, list(p)))
    finally:
        party._walk_slow = 1.0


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
    d = dist(ld.pos, pos)
    if d < SLOW_TRIP_LEFT:
        return False
    el = max(1.0, time.time() - t_start)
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


def _route_reachable_fast(m, party, dest):
    """P102：不全程步行也能到 dest 吗——dest FP_NEAR_DEST 内有全队开过的飞行点、而且同一张图上还有另一个开过的
    飞行点（先走过去再飞），或者炉石点就在 dest 400 码内。只判断，不动身。"""
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    fms = [f for f in _FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
    ends = [f for f in fms if dist(dest, (f["x"], f["y"])) <= FP_NEAR_DEST]
    if any(a is not b for a in fms for b in ends):
        return True
    return bool(party.home) and dist(party.home, dest) < 400


def _route_step_too_far(m, party, i, s, pos):
    """P102：路线第 i 步的 NPC ≥ROUTE_WALK_MAX 码、飞不到也炉石不到，或者这个 NPC 已记为走不到：
    记进 route_skip（2 小时内 revisit 也不选回来），不步行去。
    12:39 B 的第 145 步 Return to Brock 从 Thelsamar 步行 1882 码去铁炉堡 Gryth Thurden，路上团灭。"""
    if not pos:
        return False
    npc = s.get("npc")
    d = dist(m.pos, pos)
    unreach = npc and getattr(party, "_npc_skip", {}).get(npc, 0) > time.time()
    if not unreach and (d < ROUTE_WALK_MAX or _route_reachable_fast(m, party, pos)):
        return False
    party.route_skip.add(i)
    party.__dict__.setdefault("_revisit", {})[i] = time.time()
    party.save()
    why = f"{npc} 已记为走不到" if unreach else f"{npc or ''} {round(d)} 码外，飞不到也炉石不到"
    log(m.a, f"[路线] 第 {i} 步 {s.get('action')} {s.get('quest')}：{why}，不步行专程去，跳过")
    return True


def maybe_fly(m, party, dest):
    """目的地很远、出发点和目的地附近都有全队开过的飞行点、而且能省 FLY_MIN_SAVE 码以上时，全队飞过去。"""
    if not dest or any(x.st.get("combat") for x in party.members):
        return False
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    fms = [f for f in _FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
    if len(fms) < 2:
        return False
    here = lambda f: (f["x"], f["y"], f["z"])  # noqa: E731
    slow = getattr(party, "_walk_slow", 1.0) or 1.0      # P96：赶路实际变慢的倍数（默认 1）
    walk = dist(m.pos, dest) * slow
    # 用户 2026-11-22「太远的，用飞行点的交通工具」：直线 ≥FLY_FAR_WALK 码的长途不再要求起飞点 900 码内、
    # 落地点离目的地 600 码内，只按总路程选；走路段按 WALK_DETOUR 折算绕路，省 FLY_MIN_SAVE_FAR 码以上就飞
    far_trip = dist(m.pos, dest) >= FLY_FAR_WALK
    # P294：去同一目的地（150 码内）3 小时内步行没走到过（Old Jug：01:08–01:10 两趟寻路都停在 [-8843,488]、
    # 23:34 也没走到），再去时按长途处理：不限起降点远近、不要求省 FLY_MIN_SAVE 码，只要落地点比现在近 FLY_MIN_SAVE_FAR 码
    _now = time.time()
    walk_blocked = any(dist(w[0], dest[:2]) <= 150 and _now - w[1] < 3 * 3600
                       for w in party.__dict__.get("_walk_fail", []))
    if walk_blocked:
        far_trip = True
    wk = WALK_DETOUR if far_trip else 1.0
    walk *= wk
    # P96：变慢时落地点的距离限制放宽到「比现在继续走近」
    near_dest = FP_NEAR_DEST if slow <= 1.0 else max(FP_NEAR_DEST, dist(m.pos, dest) - 200)
    if far_trip:
        near_dest = 1e9
    # 起降点组合按「走到起飞点 + 飞行折算 + 落地后走到目的地」最短来选，不再只看离自己最近的那个飞行点。
    # 2026-11-19：起飞点必须在 250 码内，全天只飞了 1 次；飞行速度约是跑步的 4 倍，飞行距离按 1/4 折算。
    best = None
    for a in fms:
        wa = dist(m.pos, here(a))
        if wa > FP_NEAR_START and not far_trip:
            continue
        for b in fms:
            if b is a or dist(dest, here(b)) > near_dest:
                continue
            # 11-22 18:01：去 Rolf's corpse 按「慢 17.9 倍」重算，算出从暴风城飞回哨兵岭「少走 38057 码」，落地点离目标更远。
            # 长途时落地点必须比现在离目标近 FLY_MIN_SAVE_FAR 码以上
            if far_trip and dist(here(b), dest) > dist(m.pos, dest) - FLY_MIN_SAVE_FAR:
                continue
            cost = (wa + dist(here(b), dest)) * wk + dist(here(a), here(b)) * FLY_COST
            if best is None or cost < best[0]:
                best = (cost, a, b)
    if best is None:
        return False
    cost, a, b = best
    saved = walk - cost
    if walk_blocked:
        log_every(m.a, f"p294:{round(dest[0])}:{round(dest[1])}", 300,
                  f"[P294] 步行去 {[round(dest[0]), round(dest[1])]} 没走到过，改飞：{a['npc']} → {b['npc']}"
                  f"（落地点离目的地 {round(dist(here(b), dest))} 码，直接走约 {round(walk)} 码）")
    elif saved < (FLY_MIN_SAVE_FAR if far_trip else FLY_MIN_SAVE):
        if far_trip:
            log_every(m.a, f"nofly:{round(dest[0])}:{round(dest[1])}", 900,
                      f"[飞行] 去 {[round(dest[0]), round(dest[1])]}（{round(dist(m.pos, dest))} 码）：最好的是 "
                      f"{a['npc']} → {b['npc']}，只省约 {round(saved)} 码，走路")
        return False
    # P267：22:08–22:14 全队在 Dungar Longdrink ↔ Thor 之间 4 次反向飞行（落地后目的地换到另一座城），没落地干活。
    # 5 分钟内不从刚降落的飞行点飞回刚起飞的飞行点；这时按当前目的地走路，不再反向飞
    _lf = getattr(party, "_last_fly", None)
    if _lf and time.time() - _lf[2] < FLY_REVERSE_BLOCK_S and a["npc"] == _lf[1] and b["npc"] == _lf[0]:
        log_every(m.a, "fly_reverse", 120,
                  f"[飞行] 刚从 {b['npc']} 飞到 {a['npc']}（{round(time.time() - _lf[2])} 秒前），不立刻飞回；"
                  f"目的地 {[round(dest[0]), round(dest[1])]}，走路")
        return False
    node = party.fp_node[b["npc"]]
    log(m.a, f"全队从 {a['npc']} 飞到 {b['npc']}（少走约 {round(saved)} 码；目的地 {[round(dest[0]), round(dest[1])]}，"
             f"离落地点 {round(dist(here(b), dest))} 码）")
    party._last_fly = (a["npc"], b["npc"], time.time())
    ok = {}

    def fn(mem, ent):
        r = mem.a.call("flight_map", target=ent["id"])
        _, dests = _fp_nodes(r)
        if not any(d.get("id") == node for d in dests):
            log(mem.a, f"[飞行] 从 {a['npc']} 不能直飞 {b['npc']}，改走路")
            return False
        r = mem.a.call("fly", target=ent["id"], destination=node)
        ok[mem.name] = not (isinstance(r, dict) and r.get("error"))
        if not ok[mem.name]:
            log(mem.a, f"[飞行] 起飞失败: {str(r.get('error'))[:80]}")
        return ok[mem.name]
    party.at_npc(a["npc"], [a["x"], a["y"], a["z"]], fn)
    if not ok or not any(ok.values()):
        return bool(ok) and any(ok.values())
    t_end = time.time() + 600
    bp = (b["x"], b["y"], b["z"])
    while time.time() < t_end:                 # 飞行中不能行动：等全队落地
        time.sleep(5)
        _sts = [x.status() or {} for x in party.members]
        if not any(s.get("flying") for s in _sts):
            break
        # 11-22 18:01：全队已站在 Thor 旁、服务器 status 说没在飞，队长线程仍在这里等满 10 分钟（有人的 status
        # 读超时沿用了旧的 flying=True）。全队都在落地点 60 码内也算落地
        if all((s.get("pos") or {}) and dist(((s.get("pos") or {}).get("x", 0), (s.get("pos") or {}).get("y", 0)),
                                             bp[:2]) < 60 for s in _sts):
            break
    # P122：法师比队长晚约 1 分钟起飞，队长落地时他还在空中或刚落地，核对太早。起飞成功的人离 B >150 码时
    # 最多再等 90 秒（每 5 秒各自查 status），等他们飞到或确定不再飞
    t_grace = time.time() + 90
    while time.time() < t_grace:
        far = []
        for x in party.members:
            if not ok.get(x.name):
                continue
            s = x.status() or {}
            p = s.get("pos") or {}
            if s.get("flying") or (p and dist((p.get("x", 0), p.get("y", 0)), bp[:2]) > 150):
                far.append(x.name)
        if not far:
            break
        log_every(m.a, "fly_grace", 30, f"[飞行] 等 {'/'.join(far)} 落地（最多 90 秒）")
        time.sleep(5)
    # P119：16:33 全队飞铁炉堡，法师没到 Gryth Thurden，16:35:58 仍写「全队已到」，他一个人从 Thelsamar
    # 步行追 1600 码，穿 Stonesplinter 区被围死。落地后逐个核对：没起飞、起飞失败、或离 B >150 码的，
    # 记为没跟上，交给 straggler_fly（P116）让他自己飞过来，不让他步行追
    lag = []
    for x in party.members:
        st = x.status() or {}
        p = st.get("pos") or {}
        d = dist((p.get("x", 0), p.get("y", 0)), bp[:2]) if p else 99999
        if not ok.get(x.name) or d > 150:
            lag.append((x, d))
    if not lag:
        log(m.a, f"全队已到 {b['npc']}")
        return True
    lead_lag = next((d for x, d in lag if x is party.leader), None)
    for x, d in lag:
        if x is party.leader:
            continue
        why = "没起飞" if x.name not in ok else ("起飞失败" if not ok[x.name] else f"离 {b['npc']} {round(d)} 码")
        log(m.a, f"[飞行] {x.name} 没跟上（{why}），让他自己飞过来，不步行追")
        if lead_lag is None and d < 99999:
            p = x.st["pos"]
            x._straggler_fly_at = 0                  # 立即允许掉队飞行
            try:
                straggler_fly(party.leader, party, x, (p["x"], p["y"], p.get("z", 0)), d, STRAGGLER_STILL_S)
            except Exception as ex:   # noqa: BLE001
                log(m.a, f"[飞行] 掉队飞行出错: {repr(ex)[:80]}")
    if lead_lag is not None:
        log(m.a, f"[飞行] 队长自己离 {b['npc']} {round(lead_lag)} 码，没落到目的地")
    return True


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
        if _tram.maybe_tram(m, party, dest):
            return True
    except Exception as ex:   # noqa: BLE001
        log(m.a, f"[地铁] 出错：{repr(ex)[:100]}")
    if not hearth_ok:
        return False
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


def _nav_escape(m, party, hits):
    """P74：用本地网格（namigator）从卡点规划去走得通的点：先刷怪/探索锚点和旅店，再试四周 30 码的 8 个方向。
    走出 20 码以上就算脱困，清掉这处的卡点记录。每 3 分钟最多试一次，每次最多 4 个目标。"""
    import math as _m
    now = time.time()
    if now - getattr(party, "_nav_escape_t", 0) < NAV_ESCAPE_CD:
        return False
    party._nav_escape_t = now
    me = tuple(m.pos)
    cands = []
    for p in (getattr(party, "anchor", None), party.home):
        if p and len(p) >= 3 and p[2] is not None and 40 < dist(me, p) < 1500:
            cands.append(tuple(p[:3]))
    ring = [(me[0] + 30 * _m.cos(k * _m.pi / 4), me[1] + 30 * _m.sin(k * _m.pi / 4), me[2]) for k in range(8)]
    random.shuffle(ring)
    tried = 0
    for c in cands + ring:
        if tried >= 4:
            break
        tried += 1
        try:
            r = _lib.nav_goto(m.a, *c, tol=6, timeout=45)
        except _lib.UnderAttack:
            return True
        except Exception:   # noqa: BLE001
            r = None
        if r is None and c in ring:
            continue        # 本地网格规划不到这一点（没花时间），换下一个方向
        m.status()
        if dist(m.pos, me) > 20:
            log(m.a, f"困在 {[round(v) for v in me]}：本地网格走出 {round(dist(m.pos, me))} 码到 "
                     f"{[round(v) for v in m.pos]}，脱困")
            _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
            party._stranded_since = 0
            return True
    log_every(m.a, "nav_escape_fail", 600, f"困在 {[round(v) for v in me]}：本地网格试了 {tried} 个点都没走出去")
    return False


def escape_stranded(m, party, win=None):
    """困在山顶这类服务器寻路下不去的地方（B 14:23–14:37 在 (-5212,-2412,502) 卡了 8 次）：
    MCP 没有跳跃接口，服务器 path_plan 对四周低处全是 no_path/partial，原地重试不会好。
    炉石冷却好了就全队炉石回旅店；没好就记一次日志，等冷却。"""
    now = time.time()
    me = m.pos
    # P140 第 2 条：win 可放宽。队长在等人 / 等跑尸时 escape_stranded 原来不被调用（22:02–22:17 B 队长在同一卡点
    # 干等 15 分钟，10 分钟窗口里的卡点记录过期，22:15 炉石冷却好了也没读）
    # P140 重开第 1 条：原来只数「离我现在 30 码内」的卡点记录。22:25–22:33 B 队长三次卡在 (-9263,629)/(-9279,617)
    # （相距 19 码），但每次卡住后 goto 里还会接着走轨迹 / 绕路（一次几十到几百码），tick 回到这里时人已经不在卡点 30 码内，
    # 3 条记录一条都数不上，一次也没触发。改成：只要离我 200 码内有卡点，就数「以它为中心 30 码内」的记录，取最多的一簇
    _w = win or STRANDED_WIN
    recent = [s for s in _lib.STUCK if s[4] - 7200 > now - _w]
    hits = []
    for s0 in recent:
        if dist(me, (s0[2], s0[3])) >= 200:
            continue
        cl = [s for s in recent if dist((s0[2], s0[3]), (s[2], s[3])) < 30]
        if len(cl) > len(hits):
            hits = cl
    if hits:
        log_every(m.a, "stranded_diag", 120,
                  f"[卡点诊断] {[round(v) for v in me[:2]]} 附近卡点 {len(hits)} 次（窗口 {round(_w / 60)} 分钟，"
                  f"需要 {STRANDED_N} 次），炉石点 {'有' if party.home else '没有'}，"
                  f"炉石冷却剩 {round(max(0, HEARTH_CD - (now - party.hearth_at)) / 60)} 分钟")
    if len(hits) < STRANDED_N:
        return False
    if not party.home:
        log_every(m.a, "stranded", 600, f"困在 {[round(v) for v in me]} 下不去，但没有绑炉石，只能继续试")
        return False
    left = HEARTH_CD - (now - party.hearth_at)
    if left > 0:
        # P74：19:50 B 队长卡在 (-5414,-233) 山坡，炉石还要 46 分钟，「原地等冷却」12 分钟、全队 0 战斗。
        # 先把这片记为卡点（探索 30 分钟内避开），再用本地网格规划去走得通的点；都不行最多等 10 分钟。
        try:
            _stuck_area(party)
        except Exception:   # noqa: BLE001
            pass
        if _nav_escape(m, party, hits):
            return True
        since = getattr(party, "_stranded_since", 0)
        if not since or now - since > STRANDED_WAIT_MAX + 1200:
            party._stranded_since = since = now
        if now - since > STRANDED_WAIT_MAX:
            log_every(m.a, "stranded_giveup", 600, f"困在 {[round(v) for v in me]} 已等 "
                      f"{round((now - since) / 60)} 分钟，不再等炉石，换个方向继续")
            return False
        log_every(m.a, "stranded", 600, f"困在 {[round(v) for v in me]} 下不去（10 分钟内卡了 {len(hits)} 次），"
                  f"本地网格也没走出去，炉石还要 {round(left / 60)} 分钟，最多原地等 {STRANDED_WAIT_MAX // 60} 分钟")
        party._stranded_wait = now
        return True                                   # 别再往同一个地方走
    party._stranded_since = 0
    log(m.a, f"困在 {[round(v) for v in me]} 下不去（10 分钟内卡了 {len(hits)} 次），全队炉石回 {party.home_name}")
    got = party.grab_followers()
    try:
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
    _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
    return True


def _mark_hearth(party):
    """P132 第 1 条：全队炉石后按人记冷却——活着的人都算用掉（被打断的 _rehearth 已重读），灵魂 / 尸体不算。"""
    hb = hearth_by(party)
    now = time.time()
    for mem in party.members:
        if _alive(mem):
            hb[mem.name] = now
    party.save()


def _rehearth(party):
    """P58 第 2 条：炉石被打断（不是冷却）的人站定再读，最多再读 2 次；还没回到旅店才步行。
    12:52 牧师 Hearthstone (interrupted) 后步行 1921 码，60 分钟只打了 5 场灰怪。"""
    for n in range(3):
        for mem in party.members:
            mem.status()
        far = [mem for mem in party.members if party.home and dist(mem.pos, party.home) > 60]
        if not far:
            return
        if n == 2:
            break
        for mem in far:
            log(mem.a, f"炉石没回到旅店，站定再读一次（第 {n + 1} 次重读）")
        # P281：23:41 Linyeshtwo / Linyeshfive 炉石两次重读都没回到 Heather，日志只写「被打断或冷却中」。
        # 记下每次 use_item 的返回原文，最后一并写进日志，区分冷却 / 被打断 / 飞行中 / 绑定在别处
        for mem in far:
            mem.__dict__.setdefault("_rehearth_res", []).append(None)

        def _rh(mem=None):
            try:
                mem._rehearth_res[-1] = mem.a.call("use_item", item="Hearthstone")
            except Exception as ex:   # noqa: BLE001
                mem._rehearth_res[-1] = {"error": repr(ex)[:80]}
        ts = [threading.Thread(target=_rh, kwargs={"mem": mem}) for mem in far]
        [t.start() for t in ts]
        [t.join() for t in ts]
        time.sleep(13)
    for mem in far:
        _res = [str(r)[:70] for r in (getattr(mem, "_rehearth_res", None) or [])[-2:]]
        mem._rehearth_res = []
        # P304 重开：炉石 use_item 返回 ok、却落在 500 码外，且和上次落点离炉石点的距离相同 = 炉石绑在别处。
        # 记进 party._rebind，下次队长站在旅店老板旁时（bind_inn）单独给她补绑；不是每次绑定时才补
        try:
            _d = round(dist(mem.pos, party.home))
            _last = party.__dict__.setdefault("_hearth_last_d", {})
            if _d >= 500 and _res and all("ok" in r and "error" not in r for r in _res):
                party.__dict__.setdefault("_rebind", {})[mem.name] = time.time()
                log(mem.a, f"[P304] 炉石落点固定在离 {party.home_name} {_d} 码处"
                           f"（上次 {_last.get(mem.name)}），判定炉石没绑在 {party.home_name}，下次在旅店补绑")
            _last[mem.name] = _d
        except Exception:   # noqa: BLE001
            pass
        log(mem.a, f"炉石没回到旅店（被打断或冷却中），步行前往；离炉石点 {round(dist(mem.pos, party.home))} 码，"
                   f"飞行中={bool((mem.st or {}).get('flying'))}，use_item 返回 {_res}")
        # P304 重开补充：已判定炉石绑在别处（上面记进 _rebind）的人，立刻按掉队处理（飞行点），不步行穿 Riverpaw 营地
        try:
            if mem.name in (party.__dict__.get("_rebind") or {}) and dist(mem.pos, party.home) >= 500:
                mem._straggler_fly_at = 0
                straggler_fly(party.leader, party, mem, tuple(mem.pos[:3]), dist(mem.pos, party.leader.pos),
                              STRAGGLER_STILL_S)
        except Exception as ex:   # noqa: BLE001
            log(mem.a, f"[炉石] P304 掉队飞行出错：{repr(ex)[:80]}")


# P43：区域最低等级（东部王国，练级路线附近）。队伍最高等级 +5 还低于它，就算走进了危险区域
ZONE_MIN_LEVEL = {"Searing Gorge": 43, "Burning Steppes": 50, "Badlands": 35, "Blasted Lands": 45,
                  "Swamp of Sorrows": 35, "Stranglethorn Vale": 30, "Duskwood": 18, "Redridge Mountains": 15,
                  "Wetlands": 20, "Arathi Highlands": 30, "Hillsbrad Foothills": 20, "Alterac Mountains": 30,
                  "Deadwind Pass": 55, "The Hinterlands": 40, "Western Plaguelands": 51, "Eastern Plaguelands": 53}
FAR_TURNIN = 2500       # P43：交任务点比这远、又飞不过去（暴风城 ↔ 丹莫罗要坐地铁），不步行去
FAR_SKIP = 7200
CROSS_ZONE_TURNIN = 1500    # P57：跨区域 / 长途没走到的交任务点阈值

# P59：B 12:12 把 Angus、Rifleman Middlecamp（友方 NPC）当刷怪点，第 10 轮 A 也选过 Guard Roberts。
# world_memory 有 reaction 记录（world.record 新加，bot 重启后才记）的按记录排除；
# 旧记录没有 reaction，按卫兵类名字前缀和已知名字排除
_FRIENDLY_PREFIX = ("Guard ", "Rifleman ", "Mountaineer ", "Sentry ", "Marshal ", "Deputy ", "Watcher ",
                    "Stormwind ", "Ironforge ")
_FRIENDLY_NAMES = {"Angus", "Rifleman Middlecamp", "Guard Roberts"}


def _friendly_mob(map_id, name):
    fn = getattr(world, "reaction", None)
    r = fn(map_id, name) if fn else None
    if r:
        return r not in ("hostile", "neutral")
    return name in _FRIENDLY_NAMES or name.startswith(_FRIENDLY_PREFIX)


def danger_members(party):
    top = max((x.level or 1) for x in party.members)
    return [(x, x.st.get("zone")) for x in party.members
            if ZONE_MIN_LEVEL.get(x.st.get("zone") or "", 0) > top + 5]


def _alive(x):
    return (x.st.get("life") or {}).get("state", "alive") == "alive"


def hearth_by(party):
    """P132 第 1 条：炉石冷却按人记（名字 → 上次真正读完炉石的时间）。
    18:53 B 全队炉石时法师是灵魂，炉石对他无效，但 party.hearth_at 照写，之后 1 小时全队都判「炉石还在冷却」。
    热更新时旧 Party 对象没有这个字段：按旧的 party.hearth_at 给每人初始化；
    B 的法师 18:53 那次是灵魂、没用掉炉石（第 41 轮 run.log 18:54:28），初始化时记 0。"""
    hb = getattr(party, "_hearth_by", None)
    if hb is None:
        hb = {x.name: party.hearth_at for x in party.members}
        if party.name == "B" and 1795171500 < party.hearth_at < 1795172600:   # 2026-11-20 18:53 北京那次
            hb["Linyeshfive"] = 0
        party._hearth_by = hb
    for x in party.members:
        hb.setdefault(x.name, party.hearth_at)
    return hb


def hearth_left(party, x):
    return max(0.0, HEARTH_CD - (time.time() - hearth_by(party).get(x.name, 0)))


def danger_zone_escape(m, party):
    bad = danger_members(party)
    if not bad or not party.home:
        return False
    if not _alive(m):
        return False                                 # 队长自己是尸体 / 灵魂：先让 common_tick 走死亡流程，否则永远不释放灵魂
    who = "、".join(f"{x.name}（{z}）" for x, z in bad)
    if any(x.st.get("combat") for x in party.members):
        return False
    # P132 第 1 条：只给活着、炉石按人算已冷却好的人读；灵魂 / 尸体不读、也不记冷却
    ready = [x for x in party.members if _alive(x) and hearth_left(party, x) <= 0
             and dist(x.pos, party.home) > 200]
    # P137 第 2 条：21:13–21:14 炉石没回到旅店后每 15 秒重读一次（共 7 次），失败后 HEARTH_FAIL_CD 秒内不重读
    if ready and time.time() - getattr(party, "_dz_hearth_fail_t", 0) < HEARTH_FAIL_CD:
        log_every(m.a, "dz_hearth_cd", 30, f"[高级区] 刚读过炉石没回去，{HEARTH_FAIL_CD} 秒内不重读，先离开游荡怪")
        ready = []
        time.sleep(3)
        return True
    if ready:
        log(m.a, f"{who} 走进了远高于队伍等级的区域，{'、'.join(x.name for x in ready)} 用炉石回 {party.home_name}")
        got = party.grab_followers()
        try:
            party._unfollow_all()
            time.sleep(1.5)
            ts = [threading.Thread(target=mem.a.call, args=("use_item",), kwargs={"item": "Hearthstone"})
                  for mem in ready]
            [t.start() for t in ts]
            [t.join() for t in ts]
            time.sleep(13)
            hb = hearth_by(party)
            for mem in ready:
                mem.status()
                if dist(mem.pos, party.home) < 200:      # 真回到旅店才算用掉
                    hb[mem.name] = time.time()
                else:
                    party._dz_hearth_fail_t = time.time()
                    log(mem.a, "[高级区] 炉石没回到旅店（被打断？），不记冷却，60 秒后再读")
            party.hearth_at = max(hb.values())
            party._trip = None
            party.focus = None
            party.cleanup = False                        # 第 41 轮小问题：别把 49 分钟前的修理专程带到新地方执行
            party.save()
        finally:
            party.release(got)
        return True
    # P132 第 2 条：炉石没好时，队长不发起去接人、中点汇合、修理 / 清包专程，原地等炉石
    waits = [x for x in party.members if dist(x.pos, party.home) > 200]
    if not waits:
        return False
    nxt = min((hearth_left(party, x) for x in waits if _alive(x)), default=0)
    log_every(m.a, "dangerzone", 120, f"[高级区] {who}，炉石 {round(nxt / 60)} 分钟后好"
              f"{'（还有人是灵魂 / 尸体，先复活）' if any(not _alive(x) for x in waits) else ''}，"
              f"原地等，不去接人、不汇合、不专程修理")
    time.sleep(3)
    return True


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


def _is_work_hub(party, pos):
    """P91：这个旅店所在据点是不是现在的练级区（刷怪 anchor 或当前路线步骤的目标在 600 码内）。
    为训练师、武器大师、交送信任务路过的据点（A 去 Goldshire 学技能）不算。"""
    if party.anchor is not None and dist(party.anchor, pos) <= INN_WORK_R:
        return True
    try:
        _i, s = R.current(party)
        p = R.at(s) if s and s.get("action") in ("do", "grind") else None   # 交 / 接任务路过不算
        if p is not None and dist(p, pos) <= INN_WORK_R:
            return True
    except Exception:   # noqa: BLE001
        pass
    return False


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


def turnin_ready(party, qid):
    """True when no teammate still has this quest incomplete (or we've waited long enough)."""
    waits = party.__dict__.setdefault("turnin_wait", {})
    pending = any(q["id"] == qid and q.get("status") == "incomplete"
                  for mem in party.members for q in Q.quest_log(mem))
    if not pending:
        waits.pop(qid, None)
        return True
    first = waits.setdefault(qid, time.time())
    if time.time() - first > 600:          # give the team up to 10 min to help the teammate catch up
        return True
    return False


TURNIN_NEAR = 120       # 交任务的 NPC 在这么近就顺手交，不攒
TURNIN_BATCH = 4        # 攒够这么多个已完成的任务就去交
TURNIN_WAIT = 25 * 60   # 一个任务完成后最多攒这么久


def defer_turn_in(m, party, q, pos):
    """完成的任务先不急着交：背包没满、附近还有能做的任务时，先把这一圈做完再一起回去交，
    省掉每完成一个就往返一趟。以下情况立即交：NPC 就在附近、背包快满、已攒够 TURNIN_BATCH 个、
    最早完成的任务已等了 TURNIN_WAIT、手上没有别的能做的任务。"""
    now = time.time()
    since = party.__dict__.setdefault("_done_since", {})
    since.setdefault(q["id"], now)
    if dist(m.pos, pos) <= TURNIN_NEAR:
        return False
    if any(x.bag_items().get("slots_free", 16) <= 2 for x in party.members):
        return False
    done = {qq["id"] for x in party.members for qq in Q.quest_log(x) if qq.get("status") == "complete"}
    for k in list(since):
        if k not in done:
            since.pop(k)                         # 已交掉的不再计时
    if len(done) >= TURNIN_BATCH or now - min(since.values()) >= TURNIN_WAIT:
        return False
    todo = [qq for x in party.members for qq in Q.quest_log(x)
            if qq.get("status") == "incomplete" and qq.get("objectives_progress")
            and party.skip_focus.get(qq["id"], 0) < now and not quest_too_hard(party, qq["id"])]
    if not todo:
        return False
    log_every(m.a, "turnin_defer", 600,
              f"[{q['title']}] 已完成，先把附近 {len({t['id'] for t in todo})} 个任务做完再一起回去交"
              f"（已完成 {len(done)} 个，最多再等 {round((TURNIN_WAIT - (now - min(since.values()))) / 60)} 分钟）")
    return True


FIELD_FREE = 3          # 用户 2026-11-23「背包满了，优先丢弃低价值垃圾，不用专门跑回城」：快满时就地丢垃圾，丢到空出这么多格
CLEANUP_NEAR = 300      # 背包紧（不是要修理）时，商人在这么近才过去卖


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
    cands = []
    for it in inv.get("items") or []:
        if it["id"] not in junk:
            continue
        inf = I.info(mem.a, it["id"]) or {}
        q = inf.get("quality_id", it.get("quality"))
        if q is None or q > 1:
            continue
        cands.append(((inf.get("sell_price") or 0) * (it.get("count") or 1), it))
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


def group_turn_in(m, party):
    """If any member has a complete quest, take the group to its ender."""
    obj_ok = (api_build(m.a) or 0) >= OBJ_ENDER_BUILD
    if not getattr(party, "_p39b_cleared", False):
        # P39 第 2 条（一次性）：01:16 修前误判的「Kobold Miner 刷新点走不到」挡住了牧师的 Gold Dust Exchange（47）
        party._p39b_cleared = True
        hit = party.skip_focus.pop(47, None) is not None
        hit = party.bad_spots.pop((-9355, -675), None) is not None or hit
        if hit:
            log(m.a, "清掉修前误判留下的 Gold Dust Exchange 跳过记录（P39 第 2 条），可以回去补这个任务")
            party.save()
    if obj_ok and not getattr(party, "_obj_cleared", False):
        # benilla #18 修好后（api ≥ 001891）：以前因"接口不支持"记下的物体终点跳过全部清掉，回去交
        party._obj_cleared = True
        if party.__dict__.get("obj_skip") or Q.OBJ_FAIL:
            log(m.a, f"服务器已支持物体终点交任务（api {api_build(m.a)}），清掉 {len(party.__dict__.get('obj_skip') or {})} 个跳过记录")
            # P50：只清旧版服务器留下的 3 小时跳过；新版上失败记的 20 分钟 / 2 小时冷却保留（重启后也有效）
            party.obj_skip = {k: v for k, v in (party.__dict__.get("obj_skip") or {}).items()
                              if v <= time.time() + 7200 + 60}
            Q.OBJ_FAIL.clear()
            for k in [k for k in party.__dict__.get("npc_fail", {}) if k in ("A half-eaten body", "Unguarded Thunder Ale Barrel")]:
                party.npc_fail.pop(k, None)
            party.save()
    try:
        _o = cur_order(m, party)
    except Exception:   # noqa: BLE001
        _o = None
    forced_ids = set(_o["left"]) if _o and _o.get("do") == "turn_in" else set()
    _tried_now = set()                           # 指令交任务：同一任务 5 个人都有，失败后别对下一个队员再跑一趟
    for mem, _ql in _turnin_order(m, party, forced_ids):
        for q in _ql:
            if q.get("status") != "complete":
                continue
            forced = q.get("id") in forced_ids       # 用户指令要交的任务：跳过下面的「不专程去」类规则
            # 2026-11-25 第 3 条：日志快满、已完成没交的又多（log_pressure）时，「只给经验 / 低级 / 跨区 / 飞行预算」这类
            # 按价值的「不专程去」规则都不拦；怪营 / 热死亡点、步行太远、物体终点失败这些安全和可达性规则照旧
            relax = not forced and log_pressure(mem, party)
            if relax:
                log_every(m.a, f"logpress:{mem.name}", 1800,
                          f"[日志压力] {mem.name} 任务日志 {len(Q.quest_log(mem))}/{QUEST_LOG_MAX}、已完成没交 "
                          f"{sum(1 for x in Q.quest_log(mem) if x.get('status') == 'complete')} 个：交任务不再按「不专程去」跳过")
            skip_ok = not forced and not relax       # 按价值的「不专程去」规则只在这时生效
            if forced and q.get("id") in _tried_now:
                continue
            if not turnin_ready(party, q["id"]):     # 等全队同任务的人都完成再交
                continue
            obj_skip = party.__dict__.setdefault("obj_skip", {})
            if obj_skip.get(q["id"], 0) > time.time() and not forced:
                continue                              # object ender the API can't use (P12, persisted)
            if not obj_ok and Q.is_object_ender(q["id"]):
                # P41：服务器 < OBJ_ENDER_BUILD 时物体终点一定交不了，出发前就跳过，不按 3 小时冷却再白跑一趟。
                # api 版本升上来后 obj_ok 变真，上面会清掉 obj_skip，这里也不再拦。
                log_every(m.a, f"obj_wait_{q['id']}", 3600,
                          f"[{q['title']}] 终点是物体，服务器 api {api_build(m.a)} < {OBJ_ENDER_BUILD} 还交不了，先不去")
                continue
            name = Q.ender_name(mem, q, party.givers)
            failed = party.__dict__.setdefault("npc_fail", {})
            if name and failed.get(name, 0) > time.time() + 600 and name not in Q.OBJ_FAIL:
                failed.pop(name, None)               # long ban came from an old false negative
            if name and time.time() - failed.get(name, 0) < 600 and not forced:
                continue                              # this NPC was unreachable a moment ago
            pos = None
            for e in m.look(limit=80):
                if e["name"] == name:
                    pos = e["pos"]
            if not pos and name:
                pts, _ = world.find(m.map, name, "npcs")
                pts = [p for p in pts if dist(p, party.anchor) < ZONE_RADIUS * 2]
                g = (Q.guide().get(q["id"]) or {}).get("ender") or {}
                if not pts and g.get("x") is not None:
                    pts = [[g["x"], g["y"], g["z"]]]
                pos = pts[0] if pts else None
            if not pos:
                # 2026-11-25：数据库里的交任务 NPC 位置原来只给指令任务用；攻略里没有的任务（Thunderbrew Lager 117）
                # 世界记录又没见过这个 NPC（Grimbooze Thunderbrew），就一直「不知道在哪」挂着不交
                pos = quest_ender_pos(m.map, q["id"])
            if not pos:
                log_every(m.a, f"noender:{q.get('id') or q['title']}", 1800,
                          f"[{q['title']}] 已完成，但不知道 {name} 在哪")      # 第 26 轮小问题：30 分钟一条
                continue
            if skip_ok and defer_turn_in(m, party, q, pos):
                continue
            _qlv = q.get("level") or (Q.guide().get(q.get("id")) or {}).get("level")
            if skip_ok and low_far(m, party, _qlv, pos):
                log_every(m.a, f"lowturn:{q.get('id')}", 1800,
                          f"[{q['title']}]（{_qlv} 级）比队伍低 {LOW_GAP} 级以上，交任务点 {round(dist(m.pos, pos))} 码，"
                          f"不专程去，路过 {LOW_PASSBY} 码内再交")
                continue
            # 用户 2026-11-22：只有低等级成员手上有的低级任务（追平任务），交任务点在 CATCH_TURNIN_FAR 外就不专程去。
            # 11-22 00:00–02:00 全队为 10 级的 A Warrior's Training / Westfall Stew 从西部荒野跑回暴风城，两小时几乎没经验
            try:
                _hi = max(x.level or 0 for x in party.members)
                _holders = [x for x in party.members if any(qq.get("id") == q["id"] for qq in Q.quest_log(x))]
                if skip_ok and _qlv and _qlv <= CATCH_LV[1] and _holders and all((x.level or 0) <= _hi - CATCH_GAP for x in _holders) \
                        and dist(m.pos, pos) > CATCH_TURNIN_FAR:
                    log_every(m.a, f"catchturn:{q.get('id')}", 1800,
                              f"[{q['title']}]（{_qlv} 级）只有 {'/'.join(x.name for x in _holders)} 要交，交任务点 "
                              f"{round(dist(m.pos, pos))} 码，不专程去，路过 {CATCH_TURNIN_FAR} 码内再交")
                    continue
            except Exception:   # noqa: BLE001
                pass
            far = party.__dict__.setdefault("_far_skip", {})
            # P268：「2 小时内不再考虑」的交任务点要先于 maybe_hearth 检查。原来 maybe_hearth（炉石 / 飞行）排在前面，
            # 22:17–22:25 Wiley the Black（Redridge，已判飞不过去、不步行去）每个 tick 仍被当飞行目的地，
            # 全队 Thor ↔ Dungar 来回飞，60 分钟经验 0–86
            hard = party.__dict__.setdefault("_far_hard", {})   # 安全 / 可达性原因记下的跳过：日志压力下也照旧
            if far.get(q["id"], 0) > time.time() and (skip_ok or hard.get(q["id"], 0) > time.time()):
                continue
            # P382：23:20–23:44 全队为 Captain's Footlocker / Stormpike's Delivery 等交任务点先飞 / 读炉石，到了才因
            # 「80 码内 16 只怪」或「离交任务点仍 4429 码」放弃，30 分钟飞 4 次 + 炉石 1 次、只打 1 场。
            # 目标点是怪营 / 热死亡点的，出发前（飞行、炉石之前）就放弃；炉石点离交任务点仍 >FAR_TURNIN 的，不读炉石。
            if dist(m.pos, pos) > 100:
                # 2026-11-24：用户指令要交的任务（forced）不看 _far_skip，原来每个 tick 都重算一遍营地风险、写一次
                # party_A.json、打一条日志（13:07–13:42 共 500 多条）。结论缓存 10 分钟
                _cc = party.__dict__.setdefault("_camp_chk", {})
                _c = _cc.get(q["id"])
                if _c and time.time() - _c[0] < 600 and len(_c) > 2 and _c[2] == forced:
                    _why0 = _c[1]
                else:
                    _why0 = _turnin_camp_risk(m, party, pos, forced)
                    _cc[q["id"]] = (time.time(), _why0, forced)
                if _why0:
                    if far.get(q["id"], 0) <= time.time() and not forced:
                        far[q["id"]] = time.time() + (2 * 3600 if "怪" in _why0 else FAR_SKIP)
                        hard[q["id"]] = far[q["id"]]
                        party.save()
                    log_every(m.a, f"giveup0:{q['id']}", 600,
                              f"[P168/P382] 放弃去 {name} 交 [{q['title']}]（{round(dist(m.pos, pos))} 码）：{_why0}（飞行 / 炉石之前判断）")
                    continue
            _hearth_ok = bool(forced or not party.home or dist(party.home, pos) <= FAR_TURNIN)
            if skip_ok and far_trip_blocked(m, party, pos, f"交 [{q['title']}]（{name}）"):
                far[q["id"]] = time.time() + 1200          # 用户 2026-11-23：本区有事做时，跨区交任务 20 分钟后再看
                continue
            if maybe_hearth(m, party, pos, hearth_ok=_hearth_ok):
                return True
            if not forced and obj_ok and Q.is_object_ender(q["id"]) and party.__dict__.get("_obj_fail_n", {}).get(q["id"]) \
                    and dist(m.pos, pos) > 300:
                # P50 补充：物体终点失败过以后只顺路（300 码内）再试，不再把全队从 1400–1750 码外专程拉回去
                log_every(m.a, f"objfar_{q['id']}", 1800,
                          f"[{q['title']}] 物体终点失败过，离它 {round(dist(m.pos, pos))} 码，不专程去，路过 300 码内再试")
                continue
            if dist(m.pos, pos) > FAR_TURNIN and not forced:
                # P43：B 03:10 直线步行 4869 码去暴风城找 Furen Longbeard（要坐地铁），走进了 Searing Gorge。
                # 飞不过去、炉石也不顺路的超远交任务点不步行去，2 小时内不再考虑（写盘）。
                # 能坐地铁的跨城行程已经在上面 maybe_hearth → tram.maybe_tram 里走了；走到这里说明地铁也不合适 / 失败了
                far[q["id"]] = time.time() + FAR_SKIP
                hard[q["id"]] = far[q["id"]]
                party.save()
                log(m.a, f"[{q['title']}] 的交任务点 {name} 在 {round(dist(m.pos, pos))} 码外，飞不过去，"
                         f"不步行去（2 小时内不再考虑）")
                Q._turnin_issue(m, q, {"name": name, "x": pos[0], "y": pos[1]}, False,
                                [f"交任务点太远（{round(dist(m.pos, pos))} 码），不步行去"])
                continue
            gq = Q.guide().get(q["id"]) or {}
            ez = (gq.get("ender") or {}).get("zone_guess")
            if skip_ok and ez and m.st.get("zone") and ez != m.st.get("zone") and dist(m.pos, pos) > CROSS_ZONE_TURNIN \
                    and not gq.get("reward_items") and not gq.get("reward_choices"):
                # P57 第 2 条：A 12:26 为送信任务 Continue to Stormwind（只有经验）从 Westfall 步行 2048 码去暴风城，
                # 卡了 15 分钟、10 分钟后又去。交任务点在别的区域、奖励没有物品、又飞不过去（上面 maybe_hearth
                # 已试过飞行）时不专程去，2 小时内不再考虑，等路过或能飞再交
                far[q["id"]] = time.time() + FAR_SKIP
                party.save()
                log(m.a, f"[{q['title']}] 的交任务点 {name} 在 {ez}（{round(dist(m.pos, pos))} 码，"
                         f"队伍在 {m.st.get('zone')}），只给经验又飞不过去，不专程去（2 小时内不再考虑）")
                continue
            d_start = dist(m.pos, pos)
            # P168(a)：08:33 全队去 Rolf's corpse（Murloc 村中央，约 17 只 9–10 级怪）交只给 ~210 经验的任务，3 分钟 8 死 5 团灭。
            # 出发前看目标点：80 码内敌对怪 ≥8 只（DB 刷新点）、或点旁 130 码内有热死亡点，就放弃该交任务行程；
            # 物体终点 + 只给经验 + 任务等级比队伍低 3 级以上，也不专程去（路过 300 码内再交）
            if d_start > 100:
                _why = _turnin_camp_risk(m, party, pos, forced)   # 用户指令也要看：11-22 指令交 Rolf's corpse 时没查怪群
                if skip_ok and not _why and obj_ok and Q.is_object_ender(q["id"]) and not gq.get("reward_items") \
                        and not gq.get("reward_choices") and _qlv and _qlv <= party_level(party) - 3 \
                        and d_start > LOW_PASSBY:
                    _why = f"物体终点、只给经验、{_qlv} 级比队伍（{party_level(party)}）低 3 级以上，不专程去"
                if _why:
                    far[q["id"]] = time.time() + (2 * 3600 if "怪" in _why else FAR_SKIP)
                    if "怪" in _why or "死亡" in _why:
                        hard[q["id"]] = far[q["id"]]
                    party.save()
                    log(m.a, f"[P168] 放弃去 {name} 交 [{q['title']}]（{round(d_start)} 码）：{_why}")
                    continue
            # P18 / P31：单程 >500 码先等队员到 30 码内再出发（最多等 60 秒）。原来只对没有治疗的 ≤2 人小队，
            # A 队（3 人有牧师）长途交任务时拉开几百码，潜行者落单连死 3 次，所以对所有小队生效
            if dist(m.pos, pos) > 500:
                apart = [f for f in party.followers if f.st.get("pos")
                         and dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 30]
                ws = party.__dict__.setdefault("_turnin_wait", {})
                if apart:
                    ws.setdefault(q["id"], time.time())
                    if time.time() - ws[q["id"]] < 60:
                        if time.time() - getattr(party, "_turnin_wait_log", 0) > 30:
                            party._turnin_wait_log = time.time()
                            log(m.a, f"长途交 [{q['title']}]（{round(dist(m.pos, pos))} 码），先等队员到身边再出发")
                        time.sleep(2)
                        return True
                ws.pop(q["id"], None)
            # P239：奖励是固定的多件物品（Westfall Stew 给 4 件）时，服务器要求空格 ≥ 件数，bot 原来只看 slots_free ≤ 0
            try:
                _need = len(gq.get("reward_items") or []) + (1 if gq.get("reward_choices") else 0)
                if _need > 1:
                    for mem in party.members:
                        if any(qq.get("id") == q["id"] for qq in Q.quest_log(mem)):
                            _make_room_for_reward(mem, _need)
            except Exception as ex:   # noqa: BLE001
                log_every(m.a, "p239", 300, f"[P239] 为奖励腾格子出错：{repr(ex)[:80]}")
            # 用户 2026-11-22「为啥跑到高等级区域了没有主动避开」：17:47 用户指令去 Rolf's corpse（艾尔文东边）交任务，
            # 从哨兵岭走的路线贴着暮色森林西边（乌鸦岭 24 级、恐狼 20–21 级），18:11 全队进了暮色森林，之后死了 200 多次。
            # 用户指令也不例外：路线上有比队伍最高等级高 4 级以上的怪，又飞不过去（上面 maybe_hearth 已试过），就不走这趟
            if d_start > 300:
                _hi = _line_high(m, party, m.pos, pos, above=4)
                if _hi:
                    far[q["id"]] = time.time() + 2 * 3600
                    party.save()
                    log(m.a, f"[高等级区] 去 {name} 交 [{q['title']}] 的路线经过 {[round(v) for v in _hi[0][:2]]}"
                             f"（{_hi[1]}），不走这趟，2 小时内不再考虑" + ("（用户指令也不例外）" if forced else ""))
                    continue
            log(m.a, f"全队去 {name} 交 [{q['title']}]（{round(dist(m.pos, pos))} 码，{eta_txt(dist(m.pos, pos))}）"
                     + ("（用户指令）" if forced else ""))
            if forced:
                order_turnin_try(m, q["id"])
                _tried_now.add(q["id"])
            res = party.at_npc(name, pos, turnin_accept_fn(party))
            if any(res.values()):
                party.__dict__.setdefault("_obj_fail_n", {}).pop(q["id"], None)
                party.route_done.add(q["id"])
                party.save()
                party.focus = None
                party.cleanup = True
                return True
            # turn-in failed → consult the guide and try what it says (exact spot / object / direct)
            # 用户 2026-11-22 观察到：13:02–13:06 法师交 Westfall Stew 一直报「no bag space for the reward item」，
            # 队伍每 30 秒在 Salma 旁重交一次。交不了的人背包没空格时先清包（force_sell），这个任务 10 分钟内不再试
            _full = [mem for mem in party.members if mem.bag_items().get("slots_free", 16) <= 0
                     or time.time() - getattr(mem, "_turnin_nospace", 0) < 60]
            # 用户 2026-11-23：先就地丢低价值垃圾腾格子，下一轮直接重交；丢不出来才去清包
            if _full and sum((field_drop_junk(mem, why=f"[{q['title']}] 奖励放不下") or free_reward_slot(mem)) for mem in _full) > 0:
                for mem in _full:
                    mem._turnin_nospace = 0
                return True
            if _full:
                party.force_sell = True
                party.cleanup = True
                far[q["id"]] = time.time() + 600
                # P509：far 只在 skip_ok 时生效，日志压力 / 专心做任务下被绕过，08:37–09:15 全队每 30 秒回 Verner Osgood
                # 重交 Underbelly Scales 60 多次。背包满放不下奖励记成 hard，10 分钟内一律不再去
                hard[q["id"]] = far[q["id"]]
                party.save()
                log(m.a, f"[{q['title']}] 交不了：{'、'.join(x.name for x in _full)} 背包满了放不下奖励，先清包，10 分钟后再交")
                return True
            fixed = False
            for mem in party.members:
                try:                                   # P210：读任务日志超时（TimeoutError）当作状态未知，下个 tick 再查
                    _done = any(x["id"] == q["id"] and x.get("status") == "complete" for x in Q.quest_log(mem, fresh=True))
                except Exception as ex:   # noqa: BLE001
                    log_every(mem.a, "p210ql", 300, f"[P210] 读任务日志出错（{repr(ex)[:60]}），下个 tick 再查")
                    continue
                if _done:
                    try:
                        n, _ = Q.guide_turnin(mem, q)
                    except Exception as ex:   # noqa: BLE001
                        log(mem.a, "guide turn-in error:", repr(ex)[:100])
                        n = 0
                    fixed = fixed or bool(n)
            if fixed:
                party.route_done.add(q["id"])
                party.save()
                party.cleanup = True
                return True
            if not obj_ok and (name in Q.OBJ_FAIL or Q.is_object_ender(q["id"])):   # 旧版服务器：物体终点交不了
                party.npc_fail[name] = time.time() + 3 * 3600
                obj_skip[q["id"]] = time.time() + 3 * 3600         # keyed by quest, survives reloads
                party.save()
                log(m.a, f"{name} 是物体交任务点，接口不支持，3 小时内不再去（先做别的任务）")
                continue
            if obj_ok and Q.is_object_ender(q["id"]):
                # P50：原来写 npc_fail[name] = 现在+20 分钟，但上面「长封禁来自旧误判」那一段（> 现在+600 秒）
                # 下一轮就把它清掉了，09:05 失败后 2 秒又去、42 秒内试了 4 次。改记进写盘的 obj_skip（按任务），
                # 同一物体终点连续 3 次失败停 2 小时
                nfail = party.__dict__.setdefault("_obj_fail_n", {})
                nfail[q["id"]] = nfail.get(q["id"], 0) + 1
                dur = 6 * 3600 if nfail[q["id"]] >= 3 else 1200     # P50 补充：连续 3 次失败停 6 小时
                obj_skip[q["id"]] = time.time() + dur
                party.save()
                log(m.a, f"在物体 {name} 交 [{q['title']}] 失败（第 {nfail[q['id']]} 次），{dur // 60} 分钟后再试")
                if nfail[q["id"]] >= 3:
                    Q._turnin_issue(m, q, {"name": name, "x": pos[0], "y": pos[1]}, False,
                                    [f"物体终点连续 {nfail[q['id']]} 次到了旁边也交不了，停 6 小时"])
                continue
            if failed.get(name, 0) <= time.time():    # don't shorten an existing longer ban
                party.npc_fail[name] = time.time()    # NPC not reachable/visible: back off
            if d_start > CROSS_ZONE_TURNIN:
                # P57 第 1 条：长途（>1500 码）没走到 / 没找到交任务的 NPC，按 far_skip 停 2 小时（同 P43），
                # 不再 10 分钟后把全队又拉一遍（12:58 A 又从 Elwynn 出发去 Osric Strang）
                far[q["id"]] = time.time() + FAR_SKIP
                party.save()
                log(m.a, f"找不到 {name}（出发时 {round(d_start)} 码），[{q['title']}] 2 小时内不再专程去")
                Q._turnin_issue(m, q, {"name": name, "x": pos[0], "y": pos[1]}, False,
                                [f"长途 {round(d_start)} 码没走到交任务点，停 2 小时"])
                continue
            log(m.a, f"找不到 {name}，10 分钟内不再去这个 NPC")
    return False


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
    need_rep = any(getattr(x, "_needs_repair", False) or getattr(x, "_repair_now", False) or durability_low(x, 1.0)
                   for x in party.members)
    if rep_vs and not need_rep:
        rep_vs = [v for v in rep_vs if dist(m.pos, v[1]) <= dist(m.pos, near_v[1]) + 200]
    name, pos = min(rep_vs or vs, key=lambda v: dist(m.pos, v[1]))   # 优先能修理的商人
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
    if party.home and maybe_hearth(m, party, pos):
        m.status()
        vs2 = [x for x in world.npcs_with_role(m.map, "vendor") if dist(x[1], party.home) < 150]
        if vs2:
            name, pos = min(vs2, key=lambda v: dist(m.pos, v[1]))
    log(m.a, f"全队去商人 {name} 清理背包（{round(dist(m.pos, pos))} 码，{eta_txt(dist(m.pos, pos))}；"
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
    if forced:
        # 背包快满专程回城：这趟只腾出不到 3 格，说明包里多是可堆叠的材料/食物而不是垃圾，
        # 再频繁回城也没用——30 分钟内不再因为"背包快满"专程回城
        freed = sum(x.bag_items().get("slots_free", 0) for x in party.members) - free_before
        if freed < 3:
            party._cleanup_backoff = time.time() + 1800
            party.save()
            log(m.a, f"这趟清包只腾出 {freed} 格（包里多是能堆叠的东西），30 分钟内不再专程回城清包")


def has_mage(party):
    return any(x.cls == "mage" for x in party.members)


def short_on_supplies(party):
    """No mage in the party and someone is low on food/water."""
    if has_mage(party):
        return False
    def low(x):
        f, d = supply_need(x)          # shortfall vs SUPPLY_TARGET (15)
        return (f >= 10 or d >= 10) and x.bag_items().get("money", 0) >= 50
    return any(low(x) for x in party.members)


def group_resupply(m, party):
    """Party without a mage: go to a food vendor together and everyone buys food/water."""
    party.last_resupply = time.time()
    vendors = [v for v in world.npcs_with_role(m.map, "vendor") if dist(v[1], party.anchor) < ZONE_RADIUS]
    known = getattr(party, "food_vendors", None)
    if known is None:
        known = party.food_vendors = {}
    # known food vendors first, then untested ones, nearest first
    vendors = [v for v in vendors if known.get(v[0]) is not False]
    vendors.sort(key=lambda v: (not known.get(v[0]), dist(m.pos, v[1])))
    for name, pos in vendors[:4]:
        log(m.a, f"全队去 {name} 买水和面包")
        res = party.at_npc(name, pos, lambda mem, ent: buy_supplies(mem, ent))
        sells = any(res.values())
        known[name] = sells
        if sells:
            return True
    log(m.a, "附近没找到卖食物和水的商人")
    return False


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


def train_fn(party):
    def fn(mem, ent):
        if mem.name not in party.to_train:
            return None
        mem._train_try = time.time()                 # never loop on a bad trainer
        before = [n for _p, _c, n in missing_spells(mem)]
        lst = mem.a.call("train", target=ent["id"])
        if not isinstance(lst, dict) or lst.get("error"):
            log(mem.a, f"训练师回应：{str(lst)[:160]}")
            return None
        offered = [sp.get("name") for sp in lst.get("learnable", [])]
        log(mem.a, f"训练师 {ent.get('name')} 可学：{offered[:8]}")
        cands = [sp for sp in lst.get("learnable", []) if sp.get("req_level", 0) <= mem.level]
        cands.sort(key=lambda sp: (spell_rank_key(mem.cls, sp.get("name")), sp.get("cost", 0)))
        ids = [sp.get("spell") or sp.get("id") for sp in cands]
        learned = []
        if ids:                                     # server learns in this order until money runs out
            r = mem.a.call("train", target=ent["id"], spells=ids)
            learned = [x.get("name") for x in (r.get("learned") or [])] if isinstance(r, dict) else r
            skipped = [x.get("name") for x in (r.get("skipped") or [])] if isinstance(r, dict) else []
            log(mem.a, f"学习技能 {learned}" + (f"；钱不够没学：{skipped}" if skipped else ""))
            mem._spells_t = 0
        # P48：数据表里算「缺」、但训练师没列出来也没学到的技能，本级别内不再因为它去训练师
        # P90 第 2 条：这位训练师按 trainers.json 本该教这一 rank 却不教 → 本地判断错了，记到下一个有新 rank 的等级
        no = sorted({n for n in before if n not in offered and n not in (learned or [])})
        if no:
            rec = _NO_TEACH.setdefault(mem.name, {"lvl": mem.level, "names": []})
            if rec.get("lvl") != mem.level:
                rec.update(lvl=mem.level, names=[])
            tid = next((t.get("npc_id") for t in (_TRAIN_SPELLS.get(mem.cls.capitalize()) or {}).get("trainers") or []
                        if t.get("npc") == ent.get("name")), None)
            rows = (_TRAIN_SPELLS.get(mem.cls.capitalize()) or {}).get("spells") or []
            until = rec.setdefault("until", {})
            short, long_ = [], []
            for n in no:
                mine = [sp for sp in rows if sp["name"] == n and sp.get("level", 99) <= mem.level]
                if tid is not None and any(tid in (sp.get("trainers") or []) for sp in mine):
                    nxt = min([sp.get("level", 99) for sp in rows if sp["name"] == n
                               and sp.get("level", 99) > mem.level] or [99])
                    until[n] = nxt
                    long_.append(f"{n}→{nxt}级")
                else:
                    short.append(n)
            rec["names"] = sorted(set(rec["names"]) | set(short))
            log(mem.a, f"训练师没有教 {no}（技能书里也没有），"
                       + (f"{mem.level} 级内不再为 {short} 去训练师" if short else "")
                       + (f"；{ent.get('name')} 本该教却不教，到下一个 rank 前不再去：{long_}" if long_ else ""))
        party.trained[mem.name] = mem.level
        party.save()
        return ids
    return fn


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


def missing_spell_rows(x):
    """P90：x 现在能学但没学的职业技能条目（trainers.json 原条目，含 spell_id / trainers）。"""
    spells = (_TRAIN_SPELLS.get(x.cls.capitalize()) or {}).get("spells") or []
    idx = _book_index(x.spells())
    no = _no_teach_names(x)
    return [sp for sp in spells if sp.get("level", 99) <= x.level and not _spell_known(sp, idx)
            and sp.get("rank") != "Passive" and sp["name"] not in no]


def missing_spells(x):
    """Class spells x could learn at its level but doesn't know: [(priority, cost, name)].
    P48：训练师这一级没教的（_NO_TEACH）不算缺。P90：按 spell_id / 最高 rank 判断。"""
    return sorted((spell_rank_key(x.cls, sp["name"]), sp["cost_copper"], sp["name"]) for sp in missing_spell_rows(x))


def missing_trainer_ids(x):
    """P90 第 3 条：教 x 所缺 rank 的训练师 npc_id 集合（Jorik Kerridan 915 不教 Backstab Rank 2）。"""
    out = set()
    for sp in missing_spell_rows(x):
        out |= set(sp.get("trainers") or [])
    return out


def class_reserve(x):
    """P20: copper to keep for class spells — everything still missing up to level+2 (the next
    trainer visit). Professions, recipes and tools only spend what's above this."""
    spells = (_TRAIN_SPELLS.get(x.cls.capitalize()) or {}).get("spells") or []
    idx = _book_index(x.spells())
    return sum(sp.get("cost_copper") or 0 for sp in spells
               if sp.get("level", 99) <= x.level + 2 and not _spell_known(sp, idx)
               and sp.get("rank") != "Passive")


def give_gold(giver, receiver, amount):
    """Trade copper from giver to receiver (both nearby)."""
    from actions import trade as _tr  # noqa: F401  (same locking convention)
    for mem in (giver, receiver):
        if not mem.lock.acquire(timeout=20):
            if mem is receiver:
                giver.lock.release()
            return False
    try:
        giver.status()
        goto(receiver.a, *giver.pos, tol=3)
        gid = next((e["id"] for e in receiver.look(limit=30) if e["name"] == giver.name), None)
        rid = next((e["id"] for e in giver.look(limit=30) if e["name"] == receiver.name), None)
        if not gid or not rid:
            return False
        giver.a.call("interact", target=rid)
        time.sleep(1)
        receiver.a.call("interact", target=gid)
        for _ in range(6):
            time.sleep(1)
            if giver.a.call("trade_status").get("window_open"):
                break
        else:
            giver.a.call("trade_cancel")
            return False
        giver.a.call("trade_offer_gold", amount=int(amount))
        _MONEY_CTX.setdefault(giver.a.n, []).append(("凑钱给队友", f"→ {receiver.name}"))
        _MONEY_CTX.setdefault(receiver.a.n, []).append(("队友凑钱", f"← {giver.name}"))
        time.sleep(1.2)
        giver.a.call("trade_accept")
        time.sleep(0.5)
        receiver.a.call("trade_accept")
        time.sleep(2)
        ok = not giver.a.call("trade_status").get("trading")
        if not ok:
            giver.a.call("trade_cancel")
        log(giver.a, f"[凑钱] 给 {receiver.name} {amount} 铜学技能:", "OK" if ok else "失败")
        return ok
    finally:
        giver.lock.release()
        receiver.lock.release()


TRAIN_PRIORITY = {"rogue": 0, "mage": 0, "warlock": 1, "hunter": 1, "warrior": 2, "druid": 3,
                  "shaman": 3, "paladin": 4, "priest": 5}   # 凑钱学技能的先后（数字小的先）
# P48：{角色: {"lvl": 等级, "names": [训练师这一级没教的技能]}}；热更新保留，写进小队状态（重启也保留）
_NO_TEACH = globals().get("_NO_TEACH", {})


def pool_money_for_training(party):
    """队友凑钱：谁的核心技能差钱，就由钱多的队友补上差额（自己也要学的先留够自己的）。"""
    plans = []
    for x in party.members:
        ms = missing_spells(x)
        if ms:
            plans.append((ms[0][0], x, ms[0][1]))
    if not plans:
        return False
    # 钱先给输出公认高的职业（潜行者、法师……），治疗和坦克排后面；同一档再看技能重要程度
    plans.sort(key=lambda p: (TRAIN_PRIORITY.get(p[1].cls, 9), p[0]))
    money = {y.name: y.bag_items().get("money", 0) for y in party.members}
    keep = {y.name: (missing_spells(y)[0][1] if missing_spells(y) else 0) for y in party.members}
    for _pri, x, cost in plans:
        short = cost - money[x.name]
        if short <= 0:
            continue
        donors = sorted((y for y in party.members if y is not x), key=lambda y: -(money[y.name] - keep[y.name]))
        spare_total = sum(max(0, money[y.name] - keep[y.name]) for y in donors)
        if spare_total < short:
            first = plans[0][1] is x
            if not (first and sum(money[y.name] for y in donors) >= short):
                continue
            keep = {k: 0 for k in keep}          # 最重要的一位（输出职业优先）：大家把钱都凑给他
        for y in donors:
            give = min(short, max(0, money[y.name] - keep[y.name]))
            if give > 0 and give_gold(y, x, give):
                money[y.name] -= give
                money[x.name] += give
                short -= give
            if short <= 0:
                break
        if short <= 0:
            log(x.a, f"[凑钱] 队友帮 {x.name} 凑够 {cost} 铜去学技能")
            return True
    return False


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


def can_afford_training(x):
    """Cheapest not-yet-known class spell for x's level vs x's money (guide's trainer price list).
    Returns (affordable, cheapest_cost)."""
    costs = [sp["cost_copper"] for sp in missing_spell_rows(x)]
    if not costs:
        return False, 0                        # nothing new to learn at this level
    cheapest = min(costs)
    return x.bag_items().get("money", 0) >= cheapest, cheapest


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
    log(m.a, f"全队去训练师 {t['npc']}（{'/'.join(party.to_train)} 缺技能：{[n for _p, _c, n in missing_spells(x)][:4]}）")
    res = party.at_npc(t["npc"], (t["x"], t["y"], t["z"]), train_fn(party), only=set(party.to_train)) or {}
    for y in party.members:
        if y.name in party.to_train and res.get(y.name) is None:
            y._train_try = time.time() - 480              # 没走到训练师（被打断）：2 分钟后再去
    party.save()
    return True


def follow_route(m, party):
    """Execute the current step of the guide route. Returns True if the tick was used."""
    if "no_route" in (getattr(party, "_mig_flags", None) or ()):
        party.route_area = None
        return False                                 # 转场中：只做手上的任务，不按路线接新任务
    i, s = R.current(party)
    party.route_area = None
    if s is None:
        return False
    act = s.get("action")
    if getattr(party, "last_step", None) != i:
        party.last_step = i
        log(m.a, R.describe(i, s))
    pos = R.at(s)
    if pos is not None and (pos[2] is None or pos[2] == 0.0):
        pos = (pos[0], pos[1], m.pos[2])          # guide point without height: use ours
    if pos is None and act in ("accept", "turnin", "travel"):
        R.note_try(party, i, s)
        return False
    if act in ("accept", "do") and R.too_low(party, s):
        party.route_tries[i] = party.route_tries.get(i, 0)   # wait: grind instead
        if R.revisit(party) is not None:                     # 先回头做前面被跳过的同级任务
            return True
        return False
    if act == "accept":
        if _route_step_too_far(m, party, i, s, pos):
            return False
        R.note_try(party, i, s)
        if pos and dist(m.pos, pos) > 30 and maybe_hearth(m, party, pos):
            return True
        party.at_npc(s["npc"], pos, accept_fn(party))
        return True
    if act == "turnin":
        if not turnin_ready(party, s["quest_id"]):   # teammates still working on it: keep going
            return False
        if _route_step_too_far(m, party, i, s, pos):
            return False
        R.note_try(party, i, s)
        if pos and maybe_hearth(m, party, pos):
            return True
        res = party.at_npc(s["npc"], pos, turnin_accept_fn(party))
        if any(res.values()):
            party.route_done.add(s["quest_id"])
            party.cleanup = True
            party.focus = None
            party.save()
        return True
    if act == "travel":
        R.note_try(party, i, s)
        if i in party.route_skip:
            # P340：14:12:41 第 207 步刚因「多次失败」被跳过，同一 tick 还是又下了一次「全队前往 Redridge」，
            # 全队又走进同一个卡点（-9360,-240）。刚被跳过的步骤本 tick 不再出发，下个 tick 按下一步走
            return False
        log(m.a, f"全队前往 {s.get('to')}（{s.get('hub', '')}）")
        if pos and maybe_hearth(m, party, pos):    # 去新据点：能飞就飞，炉石近就用炉石
            return True
        party.gather(pos)
        party.anchor = pos
        party.explore_r = 60
        return True
    if act == "do":
        # a lower-level unfinished quest in anyone's log comes first
        # 「做」步骤没有 level 字段：用任务日志 / 攻略里这个任务的等级（原来按 99 算，手上所有任务都成了「低等级先做」，
        # 2026-11-19 22:00 B 在 Thelsamar 做 Blood Sausages 时被只差探索的 Frostmane Hold 拉回 Dun Morogh 刷灰怪）
        s_lv = s.get("level") or next((q.get("level") for mem in party.members for q in Q.quest_log(mem)
                                       if q.get("id") == s.get("quest_id") and q.get("level")), None) \
            or (Q.guide().get(s.get("quest_id")) or {}).get("level") or 99
        lows = []
        for mem in party.members:
            for q in Q.quest_log(mem):
                prog = q.get("objectives_progress") or []
                if q.get("status") == "incomplete" and prog and not all(o.get("done") for o in prog) \
                        and party.skip_focus.get(q["id"], 0) < time.time() \
                        and (q.get("level") or 99) < s_lv:
                    lows.append(q)        # 目标都满了只差探索的不算（group_explore 处理）
        lag = {k: v for k, v in lagging_quests(party).items() if not quest_too_hard(party, k)
               and party.skip_focus.get(k, 0) < time.time()}      # P28：退避中的落后任务不去
        lows = [q for q in lows if not quest_too_hard(party, q["id"])]
        # P52 第 3 条：比队伍低 2 级以上、目标又在 800 码外的任务不专程去；
        # P53：补落后的任务超过 1500 码也不专程去，等路过再做
        plv = party_level(party)

        def _far(qid, lim):
            d = _quest_near_dist(m, qid)
            return d is not None and d > lim
        _skipped = [q for q in lows if (q.get("level") or 99) <= plv - 2 and _far(q["id"], FOCUS_FAR)]   # 用户 2026-11-21：原 800
        _skipped += [q for q in lows if q not in _skipped and too_low(party, q.get("level")) and _far(q["id"], LOW_PASSBY)]
        _skipped += [{"id": k, "title": v[1]} for k, v in lag.items() if _far(k, 1500)]
        for q in _skipped:
            log_every(m.a, f"farlow:{q['id']}", 900,
                      f"[{q.get('title')}] 等级低或目标太远（>{800 if q in lows else 1500} 码），不专程去，路过再做")
        lows = [q for q in lows if q not in _skipped]
        lag = {k: v for k, v in lag.items() if not _far(k, 1500)}
        # 用户 2026-11-22：队伍平均 ≥14 级后，任务怪全都低 5 级以上的任务（含帮队友补的）不专程去打，路过 300 码内再做
        for _q in list(lows):
            _lm = quest_low_mobs(party, _q["id"])
            if _lm and _far(_q["id"], LOW_PASSBY):
                lows.remove(_q)
                log_every(m.a, f"lowmob:{_q['id']}", 1800, f"[{_q.get('title')}] 的怪 {_lm[0]}（{_lm[1]} 级）比队伍低 "
                          f"{LOWMOB_GAP} 级以上，不专程去打，路过 {LOW_PASSBY} 码内再做")
        for _k in list(lag):
            _lm = quest_low_mobs(party, _k)
            if _lm and _far(_k, LOW_PASSBY):
                _t = lag.pop(_k)[1]
                log_every(m.a, f"lowmob:{_k}", 1800, f"[{_t}] 的怪 {_lm[0]}（{_lm[1]} 级）"
                          f"比队伍低 {LOWMOB_GAP} 级以上，不专程帮队友补，路过 {LOW_PASSBY} 码内再做")
        # P207：18:00 队伍 15–16 级连刷 5–8 级的 Gold Dust Exchange（全是灰名怪），60 分钟经验 0。
        # 落后任务比队伍低 LAG_LOW_GAP 级以上不专程补（lows 分支有 too_low / 距离过滤，lag 原来没有）
        _lag_low = {k: v for k, v in lag.items() if v[0] not in (None, 99) and v[0] <= plv - LAG_LOW_GAP}
        for _k, _v in _lag_low.items():
            log_every(m.a, f"p207:{_k}", 900, f"[P207] 补落后任务 [{_v[1]}]（{_v[0]} 级）比队伍 {plv} 级低 ≥{LAG_LOW_GAP} 级，经验太少，不专程补")
        lag = {k: v for k, v in lag.items() if k not in _lag_low}
        lag = {k: v for k, v in lag.items() if not _quest_too_far_abs(m, k)}      # P213
        # P127：战略放弃的任务（和 pick_focus 同一个集合）不当「低等级任务 / 落后任务」。
        # B 17:19–17:47 「先做低等级任务 [Protecting the Herd]」32 次，pick_focus 又把 314 去掉，focus 来回换
        _giveup = set(Q.SKIP_QUESTS) | set(getattr(RC.book(party), "SKIP_QUESTS", ()) or ())
        lows = [q for q in lows if q.get("id") not in _giveup]
        lag = {k: v for k, v in lag.items() if k not in _giveup}
        # Decider D3：路线这一步能选的任务（路线任务 / 低等级任务 / 落后任务 / 太远不去的），选定时记一条
        _dcands = {}
        if s.get("quest_id"):
            _h = quest_too_hard(party, s.get("quest_id"))
            _dcands[s["quest_id"]] = {"title": s.get("quest"), "level": s.get("level"), "role": "route",
                                      "too_hard": list(_h) if _h else None}
        for q in lows:
            _dcands.setdefault(q["id"], {"title": q.get("title"), "level": q.get("level"), "role": "low"})
        for k, v in lag.items():
            _dcands.setdefault(k, {"title": v[1], "level": v[0] if v[0] != 99 else None, "role": "lag"})
        for q in _skipped:
            _dcands.setdefault(q["id"], {"title": q.get("title"), "level": q.get("level"), "role": "far"})

        def _dpick(qid, why):
            try:
                import decisions as _DEC
                if not hasattr(_DEC, "route_pick"):      # decisions 不在热更新列表里：第一次用到时重新加载
                    import importlib as _il2
                    _il2.reload(_DEC)
                _DEC.route_pick(m, party, i, _dcands, qid, why)
            except Exception:   # noqa: BLE001 — 记录失败不能影响路线
                pass
        if trip_locked(party):
            return False                     # P28：长途行程还没走完，不换目标
        if quest_too_hard(party, s.get("quest_id")) and not lag and not lows:
            hard = quest_too_hard(party, s.get("quest_id"))
            log_every(m.a, f"high:{s.get('quest')}", 300,
                      f"路线任务 [{s.get('quest')}] 的怪 {hard[0]} 有 {hard[1]} 级，太高，先刷怪升级")
            party.skip_focus[s.get("quest_id")] = time.time() + 1200
            if R.revisit(party) is not None:             # 先回头做前面被跳过的同级任务
                return True
            return False
        if lag:
            qid = min(lag, key=lambda k: (lag[k][0], k))
            if party.focus != qid:
                log(m.a, f"先帮队友补落后的任务 [{lag[qid][1]}]")
            _dpick(qid, "lag")
            party.focus = qid
            party.route_area = None
            return False
        if lows:
            low = min(lows, key=lambda q: (q.get("level") or 99, q["id"]))
            if party.focus != low["id"]:
                log(m.a, f"先做低等级任务 [{low['title']}]（{low.get('level')} 级），路线第 {i} 步稍后")
            _dpick(low["id"], "low")
            party.focus = low["id"]
            party.route_area = None
            return False
        if party.skip_focus.get(s.get("quest_id"), 0) >= time.time():
            # P16：路线任务在退避中（刷新点落空/走不到），不要每轮重新把它设为目标，
            # 交给 pick_focus 选别的任务；没有就走下面的刷怪兜底
            if party.focus == s.get("quest_id"):
                party.focus = None
            return False
        _dpick(s["quest_id"], "route")
        party.focus = s["quest_id"]
        party.route_area = s.get("at")
        if party.route_area and dist(m.pos, pos) > (party.route_area.get("radius") or 60) + 20:
            # P97：目标区的怪超过等级上限、附近又有同任务的同级来源时，不去目标区
            alt = _route_near_src(m, party, s["quest_id"])
            if alt:
                log_every(m.a, f"route_alt:{i}", 300,
                          f"[路线] 第 {i} 步目标区比上限高或太远，改打附近的 {alt[0]}（{round(alt[1])} 码）")
                party.route_area = None
                return False                     # needs 循环按上限内的来源去刷
            hi = _route_area_overcap(m, party, s.get("at"))
            if hi:
                party.skip_focus[s["quest_id"]] = time.time() + 7200
                party.route_area = None
                party.focus = None
                log(m.a, f"[路线] 第 {i} 步 [{s['quest']}] 目标区的怪全部超过上限（最低 {hi} 级），"
                         f"附近也没有同级来源，2 小时后再来")
                if R.revisit(party) is not None:
                    return True
                return False
            # P97 第 3 条：同一目标区连续 3 次出发距离都没少 100 码，算走不到，多记 5 次失败
            d_at = dist(m.pos, pos)
            gp = party.__dict__.get("_route_gp")
            _now = time.time()
            if not gp or gp[0] != i or d_at < gp[1] - 100 or _now - gp[3] > 900:
                party._route_gp = (i, d_at, 1, _now)
            elif _now - gp[3] >= 60:                 # 60 秒内的重复出发算同一次
                party._route_gp = (i, gp[1], gp[2] + 1, _now)
                if gp[2] + 1 >= 3:
                    for _ in range(5):
                        R.note_try(party, i, s)
                    party._route_gp = None
                    party.skip_focus[s["quest_id"]] = time.time() + 1200
                    party.route_area = None
                    log(m.a, f"[路线] 第 {i} 步目标区连续 3 次出发都没走近（还有 {round(d_at)} 码），"
                             f"记 5 次失败，20 分钟内先做别的")
                    return False
            R.note_try(party, i, s)
            log(m.a, f"全队前往 [{s['quest']}] 目标区域（{round(dist(m.pos, pos))} 码，{eta_txt(dist(m.pos, pos))}）")
            party.gather(pos)
            return True
        return False          # fall through: the focus/hunt logic does the killing
    if act == "grind":
        party.route_area = s.get("at")
        if pos and dist(m.pos, pos) > (party.route_area.get("radius") or 60) + 20:
            # P136：刷怪点 80 码内有 ≥3 个热死亡点（30 分钟内 / 同片死 ≥2 次的）就 30 分钟不选它，走下面的兜底
            try:
                _hot = sum(1 for d in _danger0.death_spots(m.map) if dist(d, pos) <= 80)
            except Exception:   # noqa: BLE001
                _hot = 0
            if _hot >= 3:
                log_every(m.a, f"grindhot:{round(pos[0])},{round(pos[1])}", 300,
                          f"[刷点] {s.get('target') or '刷怪点'} {[round(pos[0]), round(pos[1])]} 80 码内有 {_hot} 个近期死亡点，先不去")
                return False
            # P135 重开：出发前队员离队长 >GRIND_GATHER_R 码的，全队先到队长这里聚拢（5 分钟最多一次）
            try:
                _lag = [f for f in party.members if f is not m and (f.st.get("life") or {}).get("state", "alive") == "alive"
                        and not f.st.get("combat") and f.pos and dist(f.pos, m.pos) > GRIND_GATHER_R]
            except Exception:   # noqa: BLE001
                _lag = []
            if _lag and time.time() - getattr(party, "_grind_gather_t", 0) > 300:
                party._grind_gather_t = time.time()
                log(m.a, f"[聚拢] 去刷怪点前 {'、'.join(f.name for f in _lag)} 离队长 >{GRIND_GATHER_R} 码，先聚拢再出发")
                party.gather(tuple(m.pos[:3]), tol=30)
                return True
            log(m.a, f"全队去刷怪点（{s.get('target') or '附近的怪'}，刷到 {s.get('until_level')} 级）")
            party.gather(pos)
            return True
        return False
    return False


FOCUS_ABS_MAX = 3000  # P213：交任务 NPC 离队伍超过这么远（同图）的任务一律不当 focus / 不补
FOCUS_FAR = 1500     # P151：任务目标离队长超过这么远不当 focus（和 P53 补落后任务的上限一致）
P159_LOW_GAP = 99    # 用户 2026-11-21 关掉（原 2）。P159：任务等级 ≤ 队伍等级 −2 且往返路程超过下面这个数，不当 focus
P159_TRIP_MAX = 600   # P159 重开：任务 11 往返约 700 码没被 800 挡住，降到 600
P174_GAP = 3          # P174：任务等级 ≤ 队伍等级 −3 且实际选中的刷新点超过下面这个距离，这个任务 1 小时不当 focus
P174_TRIP_MAX = 1500
NEAR_DONE_LEFT = 2   # P153：队里持有者里剩余目标数（need-have 合计）≤ 这个数算「快做完」
P153_HOLD_S = 600    # P155(b)：P153 优先的 focus 保持多久
NEAR_DONE_R = 700    # P153：快做完的任务目标点在这么近内，优先当 focus


def _quest_remaining(party, qid):
    """P153：持有这个任务（incomplete）的人里，剩余目标数（need-have 合计）最少的那个的剩余数；没人持有返回 None。"""
    best = None
    for mem in party.members:
        for q in Q.quest_log(mem):
            if q.get("id") != qid or q.get("status") != "incomplete":
                continue
            left = sum(max(0, (o.get("need") or 0) - (o.get("have") or 0))
                       for o in q.get("objectives_progress") or [] if not o.get("done"))
            if left > 0 and (best is None or left < best):
                best = left
    return best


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
                count[q["id"]] = count.get(q["id"], 0) + 1
                titles[q["id"]] = q["title"]
    hard_all = {}
    for k in list(count):
        hard = quest_too_hard(party, k)
        if not hard:
            # 用户 2026-11-23「当前队伍做卖鱼任务，明显太困难了」：Selling Fish 21 级、队伍 17 级，掉落怪里只有
            # Murloc Shorestriker 16–17 级算在上限内，quest_too_hard 就放行了。任务等级本身比队伍高 QUEST_ABOVE 级以上也不当目标
            qlv = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q["id"] == k), None)
            if qlv and qlv > party_level(party) + QUEST_ABOVE:
                hard = (f"任务等级 {qlv}", qlv)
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
    lag0 = {k: v for k, v in lagging_quests(party).items() if party.skip_focus.get(k, 0) < time.time()}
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
    log(m.a, f"当前目标任务: [{titles[party.focus]}]（{count[party.focus]} 人共享）")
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


def _collect_db_src(item):
    """P65 重开第 2 次：classic.db creature_loot_template 里掉这个物品（掉率 ≥COLLECT_DB_CHANCE）的怪 → [(名字, 最低等级)]。
    攻略的 Murloc Eye 来源只列了 Old Murk-Eye / Tidehunter / Oracle / Hunter（17–20 级），11–12 级的 Murloc Raider 不在里面。"""
    if item not in _LOOT_DB:
        rows = []
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT DISTINCT t.Name, t.MinLevel FROM creature_loot_template l "
                "JOIN creature_template t ON t.LootId = l.entry JOIN item_template i ON i.entry = l.item "
                "WHERE i.name = ? AND l.ChanceOrQuestChance >= ? AND t.Rank = 0", (item, COLLECT_DB_CHANCE)).fetchall()
            db.close()
        except Exception:   # noqa: BLE001
            rows = []
        _LOOT_DB[item] = [(n, lo or 0) for n, lo in rows]
    return _LOOT_DB[item]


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


def _forced_order(party, qid):
    """当前指令步骤是 force 的 quest 步骤，且 qid 还没做完。"""
    o = party.__dict__.get("_order") or {}
    return bool(qid) and o.get("do") == "quest" and bool(o.get("force")) and qid in (o.get("left") or [])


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
_CROWD = globals().get("_CROWD") or {}


def _spot_crowd(m, p):
    """P98：classic.db 里 p 点 CROWD_R 码内、除这个点自己（3 码内）以外的敌对怪数（友方按名字排除），按 5 码格缓存。"""
    key = (m.map, round(p[0] / 5), round(p[1] / 5))
    if key in _CROWD:
        return _CROWD[key]
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
        rows = db.execute(
            "SELECT c.position_x, c.position_y, t.Name FROM creature c JOIN creature_template t ON t.Entry = c.id "
            "WHERE c.map = ? AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ? AND t.MinLevel > 1",
            (m.map, p[0] - CROWD_R, p[0] + CROWD_R, p[1] - CROWD_R, p[1] + CROWD_R)).fetchall()
        db.close()
    except Exception:   # noqa: BLE001
        return 0
    n = sum(1 for x, y, nm in rows if 3 < dist((x, y), p) <= CROWD_R and not _friendly_mob(m.map, nm))
    if len(_CROWD) > 5000:
        _CROWD.clear()
    _CROWD[key] = n
    return n


def _sparse_pts(m, party, name, pts):
    """P98 第 1 条：B（没有治疗）按「最近」选进了 (-5045,-2912)：80 码内 9 只、Elder Black Bear 30 码内还有 4 只。
    最近的 8 个刷新点里，没有治疗只留 30 码内别的怪 ≤1 只的点，有治疗 ≤2 只；都不满足就照原样。"""
    try:
        lim = 1 if _no_healer(party) else 2
        near = sorted(pts, key=lambda q: dist(m.pos, q))[:8]
        ok = [q for q in near if _spot_crowd(m, q) <= lim]
        if not ok:
            return pts
        if ok[0] is not near[0]:
            log_every(m.a, f"sparse:{name}", 600,
                      f"[选点] {name} 最近的刷新点 {[round(v) for v in near[0][:2]]} {CROWD_R} 码内有 "
                      f"{_spot_crowd(m, near[0])} 只别的怪（{'没有治疗' if lim == 1 else '有治疗'}上限 {lim}），"
                      f"改去 {[round(v) for v in ok[0][:2]]}（{_spot_crowd(m, ok[0])} 只，"
                      f"{round(dist(m.pos, ok[0]))} 码）")
        return ok
    except Exception:   # noqa: BLE001
        return pts


def _route_near_src(m, party, qid):
    """P97：路线 do 步骤的任务还缺的物品 / 怪，在队伍 ROUTE_NEAR_SRC 码内有等级上限内的 DB 刷新点 →
    (怪或物品名, 距离)，没有返回 None。Thelsamar Blood Sausages 的目标区在 16–18 级怪那边，
    旅店 300 码内就有 Elder Black Bear / Forest Lurker / Mountain Boar（10–12 级）。"""
    try:
        needs = party.needs_for(qid)
    except Exception:   # noqa: BLE001
        return None
    cap = party_level(party) + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    best = None
    for (kind, name) in needs:
        if kind == "collect":
            pts = _collect_db_spawns(m, party, qid, name)
        elif kind == "kill":
            if (_MOB_LV.get(name) or _mob_min(name) or 0) > cap or _rare_mob(name):
                continue
            pts = db_spawns(m.map, name)
        else:
            continue
        for p in pts:
            d = dist(m.pos, p)
            if d < ROUTE_NEAR_SRC and (best is None or d < best[1]):
                best = (name, d)
    return best


def _route_area_overcap(m, party, area):
    """P97 第 2 条：目标区（半径 +50 码）里 DB 的怪全部超过等级上限 → 返回其中最低等级，否则 None。"""
    if not area or area.get("x") is None:
        return None
    cap = party_level(party) + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    r = (area.get("radius") or 60) + 50
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
        rows = db.execute(
            "SELECT t.MinLevel FROM creature c JOIN creature_template t ON t.entry = c.id "
            "WHERE c.map = ? AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ? "
            "AND t.Rank = 0 AND t.MinLevel > 1",
            (m.map, area["x"] - r, area["x"] + r, area["y"] - r, area["y"] + r)).fetchall()
        db.close()
    except Exception:   # noqa: BLE001
        return None
    lv = [x[0] or 0 for x in rows]
    if len(lv) >= 3 and min(lv) > cap:
        return min(lv)
    return None


SRC_DIAG_EVERY = 600     # P65 第 3 次重开：来源诊断每 10 分钟一条


def _src_diag_tick(m, party, qid, needs):
    """P65 第 3 次重开：Murloc Eye 95 分钟 0 趟、[锁定来源] 也 0 次，说明 needs 循环根本没在 Westfall Stew 上跑到它。
    每 10 分钟对「有收集物品 30 分钟 0 趟」的任务打一条：这一 tick 选中的任务 / focus / route_area / 退避，
    以及上次跑到这个物品时各道过滤后剩下的点数（world→anchor→db→bad_spots→overcap→death_trip→contested→sparse）。"""
    now = time.time()
    if now - party.__dict__.get("_src_diag_t", 0) < SRC_DIAG_EVERY:
        return
    party._src_diag_t = now
    last = party.__dict__.get("_src_last", {})
    diag = party.__dict__.get("_src_diag", {})
    seen = set()
    for mem in party.members:
        for q in Q.quest_log(mem):
            if q.get("status") != "incomplete" or q["id"] in seen:
                continue
            seen.add(q["id"])
            for o in q.get("objectives_progress") or []:
                if o.get("done") or not o.get("name") or o.get("type") != "collect":
                    continue
                # needs 里收集物品按来源怪记成 ("kill", 怪名)：按这个物品自己的来源对照出发记录和过滤点数
                try:
                    keys = [(k, n) for k, n, _c, _a in Q.objective_targets(mem, dict(q, objectives_progress=[o]))]
                except Exception:   # noqa: BLE001
                    keys = []
                if not keys:
                    keys = [("collect", o["name"])]
                lt = max((last.get(k) or (None, 0))[1] for k in keys)
                if now - lt < SRC_LOCK_WINDOW:
                    continue
                ds = [(k[1], diag[(q["id"], k[1])]) for k in keys if (q["id"], k[1]) in diag]
                stage = "；".join(f"{n} {round((now - d[0]) / 60)} 分钟前跑到，" + "→".join(f"{a}{b}" for a, b in d[1].items())
                                 for n, d in ds[:3]) if ds else "needs 循环从没跑到这个物品的来源"
                sk = party.skip_focus.get(q["id"], 0) - now
                log(m.a, f"[来源诊断] [{q.get('title')}] {o['name']} {o.get('have', '?')}/{o.get('need', '?')}"
                         f"（来源 {'/'.join(k[1] for k in keys[:4])}）：本 tick 任务 {qid}（focus {party.focus}，"
                         f"route_area {'有' if party.route_area else '无'}，锁定 {(_src_lock(party) or [None])[0]}），"
                         f"在本 tick needs 里 {'是' if any(k in needs for k in keys) else '否'}，"
                         f"退避 {round(sk / 60) if sk > 0 else 0} 分钟，{stage}")


def _starved_src(m, party, qid, live_needs):
    """P65 重开第 2 次：needs 循环每次在第一个有点的物品上就 return，排在后面的物品（Murloc Eye）可能永远轮不到。
    focus 任务的收集物品在 needs 里待了 ≥SRC_STARVE_S、这段时间 0 趟出发，就直接锁定这个来源（等同出发 3 趟被截走）。
    返回 True 表示这一 tick 用掉了。"""
    now = time.time()
    seen = party.__dict__.setdefault("_need_seen", {})
    last = party.__dict__.get("_src_last", {})
    cur = {(qid, k) for k in live_needs if k[0] == "collect"}
    for key in list(seen):
        if key not in cur and key[0] == qid:
            seen.pop(key, None)
    for (q, k) in cur:
        t0 = seen.setdefault((q, k), now)
        lt = (last.get(k) or (None, 0))[1]
        if now - t0 < SRC_STARVE_S or now - lt < SRC_STARVE_S:
            continue
        if not _collect_db_spawns(m, party, q, k[1]):
            log_every(m.a, f"starve_nodb:{q}:{k[1]}", 1800,
                      f"[来源没去处] 物品 {k[1]}（任务 {q}）{round((now - t0) / 60)} 分钟 0 趟，DB 里也没有上限内的来源")
            continue
        seen[(q, k)] = now
        party._src_lock_v = (q, k, now + SRC_LOCK_S)
        party._src_arr = None
        log(m.a, f"[锁定来源] {k[1]}（任务 {q}）{round((now - t0) / 60)} 分钟一趟都没去，"
                 f"接下来 {SRC_LOCK_S // 60} 分钟只刷它")
        return True
    return False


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
    try:
        poll_server_updates(m)                   # 服务器新版本 → 拉更新日志（用户 2026-11-20）
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "chlog_err", 1800, f"[服务器更新] 检查出错：{repr(ex)[:80]}")
    # P43：有人走进远高于队伍等级的区域（如 9 级战士走到 43–50 级的 Searing Gorge），炉石冷却好了就全队回家
    if danger_zone_escape(m, party):
        return
    # 人工指令和"装备要修"每轮都看（不放在每分钟的背包检查里：队长忙别的事时那段可能好几分钟走不到）
    read_control(party)
    if getattr(party, "_mail_now", False) and not any(x.st.get("combat") for x in party.members):
        party._mail_now = False
        group_mail(m, party)
        return
    for x in party.members:
        if getattr(x, "_repair_now", False) and durability_min(x) >= 0.999 and not getattr(x, "_dur_broken", 0):
            x._repair_now = False                # 已经修满（手动 / 别的路径修的），别再全队回城
            x._needs_repair = False
    broken = [x.name for x in party.members if getattr(x, "_repair_now", False)]
    if broken and not party.cleanup and time.time() - getattr(party, "last_cleanup_try", 0) > 120:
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
    if party.resting - {m.name} and not low_level_mode(party):   # ≥10: wait for teammates eating/drinking
        time.sleep(2)
        return
    # 队员在战斗：队长过去帮忙，绝不自己走开
    # P30：够不到的怪（BAD_TARGETS）不去帮，叫队员回队长身边；坐着（吃喝）先站起来再打
    for f in party.followers:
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
        log_every(m.a, f"meet:{f.name}", 60, f"{m.name if _ldr_res else f.name} 在灵魂医者处复活，"
                                              f"{f.name} 离队长 {round(d)} 码，全队往中点汇合")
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
                    if _hi and time.time() - _t0 < 900:
                        log_every(m.a, f"meetnohi:{f.name}", 60, f"[汇合] 与 {f.name} 互等 {round(time.time() - _t0)} 秒，"
                                  f"接人路线 {[round(v) for v in _hi[0][:2]]} 附近{_hi[1]}，队长不去，继续等他炉石（最多 900 秒）")
                        time.sleep(3)
                        return
                    log_every(m.a, f"meetgo:{f.name}", 60, f"[汇合] 与 {f.name} 互等 {round(time.time() - _t0)} 秒，"
                              f"路线虽不安全（{bad[1]}）队长也过去接，不再互等")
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
    if sick:
        x, s = max(sick, key=lambda t: t[1])
        log_every(m.a, "ressick", 60, f"{x.name} 复活虚弱还剩 {round(s)} 秒，先不开怪")
        if _sick_town_trip(m, party, s):
            return group_cleanup(m, party)      # 虚弱期也照常走「清包」那一套（这一段在 cleanup 分支前面，直接调）
        _sick_craft(m, party)                  # 用户 2026-11-20：虚弱期用材料练生活技能
        time.sleep(3)
        return
    far = [f for f in party.followers if f.st.get("pos") and f.st.get("life", {}).get("state") == "alive"
           and dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 40]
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
            if all(dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) <= FAR_GO_R for f in far):
                _gw = _power_go_without(m, party)
            if _gw:
                log_every(m.a, "farwait_go", 30, "[战力] 有队员掉队（"
                          + "、".join(f"{f.name} {round(dist(m.pos, (f.st['pos']['x'], f.st['pos']['y'])))} 码" for f in far)
                          + f"），在场的人打得过，不等：{_gw}")
                party.far_since = None
                far = []
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "farwait_go_err", 600, f"[战力] 出错：{repr(ex)[:80]}")
    if far:
        log_every(m.a, "farwait", 60, "[等人] 队员掉队，原地等："
                  + "、".join(f"{f.name} {round(dist(m.pos, (f.st['pos']['x'], f.st['pos']['y'])))} 码" for f in far))
        # 用户 2026-11-24：估计要等 ≥10 秒（最远的人 / 跑步速度）就开闲时窗口，在场的人原地做杂事
        _est = max(dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) for f in far) / RUN_SPEED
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
            if dist(m.pos, fp) > STRAGGLER_HEARTH_D and party.home and dist(m.pos, party.home) < 200:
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
            # （11-25 02:14–05:13 法师 64/64，包里是布、线、配方，没有垃圾可丢；银行太远 / 路线太险 / 30 分钟一次的限制照旧）
            try:
                if group_bank(m, party):
                    return
            except Exception as ex:   # noqa: BLE001
                log_every(m.a, "bagstuck_err", 600, f"[背包满] 去银行出错：{repr(ex)[:100]}")
        if still:
            log_every(m.a, "bagfull_field", 600, f"背包满了（{'/'.join(still)}），没有可丢的低价值垃圾，"
                      "不专程回城，等路过商人或交任务时再清")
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
    if group_train(m, party):
        return
    try:                                            # 用户指令（orders.json）：quest 步骤跳过各种顺路分支，turn_in 步骤先去交
        _ord = cur_order(m, party)
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "ordererr", 600, f"[指令] 读取出错：{repr(ex)[:100]}")
        _ord = None
    _ordq = bool(_ord and _ord.get("do") in ("quest", "dungeon", "escort"))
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
    if _ord and _ord.get("do") == "turn_in" and group_turn_in(m, party):
        return
    if _ord and _ord.get("do") in ("learn", "accept", "dungeon", "escort"):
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
        if P.group_learn(m, party, party.at_npc):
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
                    got = 0
                    for mem in party.members:
                        if dist(mem.pos, o["pos"]) > 80:
                            continue
                        e2 = next((x for x in mem.look(limit=60) if x.get("id") == o["id"]), None) or o
                        if T.dive_open(mem, e2):
                            got += 1
                    log(m.a, f"[潜水] 全队潜水开 {o['name']}：{got} 人开到")
                    return
                party.at_npc(o["name"], o["pos"], lambda mem, ent: mem.a.call("use_object", target=ent["id"]))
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
        pts = [q for q in pts if bad.get((round(q[0]), round(q[1])), 0) < time.time()]
        pts = [[q[0], q[1], q[2] if len(q) > 2 and q[2] is not None else m.pos[2]] for q in pts]
        _dg["bad_spots"] = len(pts)
        if pts:
            pts = _avoid_overcap_spots(m, party, name, pts)     # P78 第 3 条
        _dg["overcap"] = len(pts)
        if not pts and kind != "kill":
            # P65 重开第 2 次：world 里的点都在上限以上的营地（Murloc Eye → Tidehunter 营地），再用 DB 来源试一次
            dbp = dbp or _collect_db_spawns(m, party, qid, name)
            pts = [q for q in dbp if bad.get((round(q[0]), round(q[1])), 0) < time.time()]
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
        party.__dict__.setdefault("_src_diag", {})[(qid, name)] = (time.time(), _dg)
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
                if rs and rs <= 600 and camp.get(qid, 0) < time.time() - (rs + 90) * 2:
                    camp[qid] = time.time()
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
                _note_src_trip(m, party, qid, (kind, name), dist(m.pos, p))  # P65 再开 / P111
                if dist(m.pos, p) >= FLY_FAR_WALK and not trip_locked(party):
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
                    un[key] = un.get(key, 0) + 1
                    park = 7200 if un[key] >= 2 else 600     # P37：同一刷新点第 2 次走不到，2 小时不去
                    bad[key] = time.time() + park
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
        areas = [a for a in party.__dict__.get("_bad_areas", []) if a[2] > time.time()]
        party._bad_areas = areas

        def in_bad_area(q):
            return any(dist(q, (a[0], a[1])) < _area_r(a) for a in areas)

        def _unreach_near(q):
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
            ok = [q for q in near if _spot_crowd(m, q) <= crowd_lim]
            if not ok and near:
                crowd_rej[n] = (near[0], _spot_crowd(m, near[0]))
            return ok

        def spots(lo, hi, ok):
            # P52：刷怪目标也守 MOB_LEVEL_ABOVE（B 是 1），并按 mob_levels.json 的等级再挡一次
            # （world_memory 里看到的等级可能偏低，如 Stonesplinter Scout 记成 11、实际 11–12）
            cap = glv + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
            hi = min(hi, cap)
            out = []
            for n, ps in world.mobs_in_level(m.map, lo, hi):
                if (_MOB_LV.get(n) or 0) > cap or _friendly_mob(m.map, n) or _rare_mob(n):
                    continue
                ps = [q for q in ps if ok(q) and bad.get((round(q[0]), round(q[1])), 0) < time.time()
                      and not in_bad_area(q) and not _unreach_near(q)]
                # P194：「无任务，全队去刷 X」兜底选点也要避开高级/稀有怪出没点 STRONG_SPOT_R 码
                # （14:39 选的 Young Goretusk 点 (-10407,1043) 离 Dust Devil 出没点 (-10351,1115) 约 90 码）
                ps = [q for q in ps if not _near_strong_spot(party, q, STRONG_SPOT_R)]
                # P201：静态稀有怪刷新点（classic.db Rank 2/4）100 码内的点也不选
                _rr = [(q, _near_static_rare(m.map, q, _min_lvl(party) or glv)) for q in ps]
                if any(r for _q, r in _rr):
                    _hit = next(r for _q, r in _rr if r)
                    log_every(m.a, f"p201:{n}", 300, f"[P201] 刷 {n} 的点离稀有怪 {_hit[0]} 刷新点只有 {_hit[1]} 码，不选这些点")
                    ps = [q for q, r in _rr if not r]
                if ps:
                    try:
                        ps = _sparse(n, ps)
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
                if strag:
                    log_every(m.a, f"grindwait:{name}", 120, f"去刷 {name} 要走 {round(dist(m.pos, p))} 码，"
                              f"{'/'.join(strag)} 离队长超过 100 码，先等全队到齐再出发")
                    time.sleep(2)
                    return
            if dist(m.pos, p) > 30:
                log_every(m.a, f"grind:{name}", 60, f"无任务，全队去刷 {name}（{round(dist(m.pos, p))} 码，{[round(p[0]), round(p[1])]}）")
                party.grind_center = None
                goto(m.a, *p, tol=10, timeout=150)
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
    areas = [a for a in party.__dict__.get("_bad_areas", []) if a[2] > time.time()]
    _ok = False
    for _try in range(6):                                   # P61 第 2 条：避开卡过的地方
        x, y, z = explore_point(gc if gc and dist(gc, m.pos) < GRIND_TRIP else party.anchor, party.explore_r)
        if not _through_stuck(m.pos, (x, y)) and not any(dist((x, y), (a[0], a[1])) < _area_r(a) for a in areas):
            _ok = True
            break
    if not _ok and _stuck_escape(m, party, glv):            # P95 第 2 条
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
                    goto(m.a, _rp[0], _rp[1], _rp[2] or m.pos[2], tol=15, timeout=300)
                return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "p214err", 600, f"[P214] 判断出错：{repr(ex)[:100]}")
    party.explore_r = min(party.explore_r + 15, 120)        # 探索半径最大 120 码
    hop = dist(m.pos, (x, y))
    if hop > 60:                                            # 每次只走一小段，等队员跟上
        f = 60 / hop
        x, y = m.pos[0] + (x - m.pos[0]) * f, m.pos[1] + (y - m.pos[1]) * f
    log(m.a, f"全队探索 ({round(x)}, {round(y)}) 半径 {party.explore_r}")
    goto(m.a, x, y, z, tol=8, timeout=60)


def low_level_mode(party):
    """<10 and fighting non-elites: don't wait for teammates to finish eating/drinking."""
    return min(x.level for x in party.members) < 10


def wait_engaged(m, party, eid, timeout=12):
    """Ranged waits until a melee teammate is on the target (or the target took damage)."""
    t0 = time.time()
    melee = [x for x in party.members if x.cls in C.MELEE_CLASSES]
    while time.time() - t0 < timeout and party.target == eid:
        e = m.entity(eid)
        if not e or not e.get("alive", True):
            return False
        if (e.get("hp") or {}).get("pct", 100) < 100:
            return True
        # 用户 2026-11-21「进战延迟非常高」：怪已经在打我方的人（坦克拉住了 / 打到别人身上）就不用再等近战贴上
        _tn = (e.get("target") or {}).get("name") if isinstance(e.get("target"), dict) else None
        if _tn and any(x.name == _tn for x in party.members):
            return True
        for x in melee:
            p = x.st.get("pos")
            if p and dist((p["x"], p["y"]), e["pos"]) < 5 and x.st.get("combat"):
                return True
        time.sleep(0.8)
    return party.target == eid


PULL_MAX = 60        # P80 重开第 2 条：没人在战斗时，只主动开这么远以内的怪（00:33–00:35 开了 48–95 码外的怪）


def _tapped_by_other(e, ents, ours=None):
    """用户 2026-11-24「看到别人在打任务怪，不要打已经被别人攻击的目标，继续搜索下一个怪」：
    look 里每只活怪带 target {id, name}（它自己的目标）。目标是视野里的非本队玩家 → 这只怪是别人在打的
    （别人先开怪，经验和掉落都归对方），不选它。目标是本队或宠物 / 没有目标的照常。"""
    t = e.get("target") or {}
    tn, tid = t.get("name"), t.get("id")
    if not tn or tn == "you":
        return False
    ours = ours if ours is not None else _our_names()
    if tn in ours or str(tn).startswith("Linyesh"):
        return False
    return any(x.get("kind") == "player" and (x.get("id") == tid or x.get("name") == tn) for x in ents)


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
            and _inwet(m.map, e["pos"]) and (e["pos"][2] or 99) < _surf - 1]
    if _wet:
        log_every(m.a, "wetskip", 120, "[水里的怪] 不拉在湖里的 " + "、".join(str(e.get("name")) for e in _wet[:4]))
        _wid = {e.get("id") for e in _wet}
        ents = [e for e in ents if e.get("id") not in _wid]
    return _safe_pull_ents0(m, party, ents)


def _safe_pull_ents0(m, party, ents):
    """P80 重开第 1、2 条：有队员在战斗时不过滤（被打照常反击）。否则从可攻击目标里去掉
    ① 超过 PULL_MAX 码的怪，② 站在游荡高级怪（≥ 队伍等级 + ROAMER_ABOVE）「spawndist + ROAMER_PAD」范围内的怪。
    NPC、物体等非可攻击实体原样保留。"""
    if any(x.st.get("combat") for x in party.members):
        return ents
    plv = party_level(party) + ROAMER_ABOVE
    out = []
    for e in ents:
        if not attackable(e):
            out.append(e)
            continue
        if (e.get("distance") or 0) > PULL_MAX:
            continue
        p = e.get("pos")
        ro = _roamer_near(m.map, p, plv) if p else None
        if not ro and p and _near_strong_spot(party, p, STRONG_SPOT_R):
            # P181：Dust Devil 等游荡高级怪最近 30 分钟在这一带打过人（_strong_spots），出没点 70 码内的怪不开，
            # 不然队伍一直在它的游荡圈里刷怪（09:42–11:02 同一圈死 5 次）
            # P194：半径 70 → STRONG_SPOT_R(150)，14:39 选的刷怪点离出没点 90 码，70 码挡不住
            log_every(m.a, f"spotpull{round(p[0] / 20)},{round(p[1] / 20)}", 300,
                      f"[P181] {e['name']} 在高级/稀有怪最近出没点 {STRONG_SPOT_R} 码内，不开")
            continue
        if ro:
            log_every(m.a, f"roampull{round(p[0] / 20)},{round(p[1] / 20)}", 300,
                      f"{e['name']} 在 {ro[1]} 级 {ro[0]} 的游荡范围内，不开")
            continue
        out.append(e)
    return out


APPROACH_MAX = 130   # P86：刷新点判「没找到」前，最远看这么远（look 的实体都在视野内）


def _approach_far(m, party, raw, ents, want, name):
    """P86：到了刷新点、过滤后的列表里没有要的怪时，看过滤前的 look 结果：有符合 want 的可攻击活怪
    在 PULL_MAX～APPROACH_MAX 码、且不在游荡高级怪范围内，就朝它走到 PULL_MAX 以内，返回 True（本次不算落空）。
    同一个刷新点 10 分钟内最多走近 2 次，避免够不到的怪让队伍一直原地打转。总会写一条诊断日志。"""
    same = [e for e in raw if attackable(e) and e.get("alive", True) and want(e)]
    kept = {e["id"] for e in ents}
    far = [e for e in same if e["id"] not in kept and PULL_MAX < (e.get("distance") or 0) <= APPROACH_MAX]
    plv = party_level(party) + ROAMER_ABOVE
    far = [e for e in far if not (e.get("pos") and _roamer_near(m.map, e["pos"], plv))]
    n_att = sum(1 for e in raw if attackable(e))
    n_kept = sum(1 for e in ents if attackable(e))
    near_d = min((e.get("distance") or 0 for e in same), default=None)
    log(m.a, f"[刷新点诊断] {name}：look {len(raw)} 个实体，符合的怪 {len(same)} 只"
             f"（最近 {round(near_d) if near_d is not None else '-'} 码），可攻击 过滤前 {n_att} / 后 {n_kept}，"
             f"可走近 {len(far)} 只")
    if not same:
        # P86 重开第 2 条：看 look 里到底有什么（有没有别的玩家清了这片）
        def _k(e):
            if e.get("kind") == "player":
                return "玩家"
            return "怪" if attackable(e) else (e.get("kind") or "?")
        seen = sorted(raw, key=lambda e: e.get("distance") or 0)[:15]
        n_pl = sum(1 for e in raw if e.get("kind") == "player")
        log(m.a, f"[刷新点诊断] {name} 附近实体（玩家 {n_pl}）：" + "，".join(
            f"{e.get('name')}[{_k(e)}{'' if e.get('alive', True) else '/死'} {e.get('level') or '-'}级 "
            f"{round(e.get('distance') or 0)}码]" for e in seen))
        _note_contested(m, party, name, raw)
    if not far:
        return False
    key = (round(m.pos[0] / 30), round(m.pos[1] / 30))
    now = time.time()
    tries = [t for t in party.__dict__.setdefault("_approach", {}).get(key, []) if now - t < 600]
    if len(tries) >= 2:
        return False
    party._approach[key] = tries + [now]
    # P125 重开第 1 条：18:08:28 / 18:09:09 B 「Tunnel Rat Scout 在 61 码外，全队走近再找」走进刚跳过的密集点，18:09 团灭。
    # 走近前查目标位置，密集就把这只怪拉黑 FAR_BLACKLIST_S，换下一只
    far = sorted(far, key=lambda x: x.get("distance") or 0)
    e = None
    for c in far:
        dense = _near_dense(m, party, tuple(c["pos"]))
        if dense:
            T.AVOID[c["id"]] = now + FAR_BLACKLIST_S
            log_every(m.a, f"densefar:{c['id']}", 120, f"[选怪] {c['name']} 在密集点旁（{dense}），不走近")
            continue
        e = c
        break
    if e is None:
        return False
    x, y, z = e["pos"]
    log(m.a, f"{e['name']} 在 {round(e.get('distance') or 0)} 码外（超过 {PULL_MAX} 码不主动开），全队走近再找")
    goto(m.a, x, y, z, tol=PULL_MAX - 20, timeout=60)
    return True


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


def _note_contested(m, party, name, raw):
    """P92：到了刷新点没有活怪时，看 look 里的尸体和别的玩家。100 码内有非本队玩家，或附近有
    ≥CONTEST_CORPSES 只同级尸体（本队最近 3 分钟没在这打过），就把这片标成「有人在清」20 分钟。
    结果记在 party._contest_last（给「连续 2 次没找到」的分支用，不计入退避翻倍）。"""
    ours = _our_names()
    glv = party_level(party)
    others = sorted({e.get("name") for e in raw if e.get("kind") == "player" and e.get("name")
                     and e.get("name") not in ours and not str(e.get("name")).startswith("Linyesh")
                     and (e.get("distance") or 0) <= CONTEST_PLAYER_R})
    corpses = [e for e in raw if e.get("kind") == "creature" and not e.get("alive", True)
               and (e.get("level") or 0) >= glv - 4]
    # P92 重开：尸体留得比 3 分钟久，改看本队 20 分钟内在这 CONTEST_R 码里打过没有
    now0 = time.time()
    fought = (now0 - getattr(party, "_hunt_t", 0) < 180
              or any(now0 - t < 1200 and dist(m.pos, p) < CONTEST_R
                     for p, t in party.__dict__.get("_hunt_spots", [])))
    # P92 再开：只看尸体会把本队自己（赶路途中、不走 _hunt_spots 的战斗）杀的怪当成别人在清
    # （13:07 Mangeclaw「玩家 无，尸体 3」）。必须附近有非本队玩家，否则按「刷怪点没有怪」处理。
    if not others:
        return False
    now = time.time()
    areas = [a for a in party.__dict__.get("_contested", []) if a[2] > now]
    if not any(dist(a, m.pos) < 60 for a in areas):
        areas.append((m.pos[0], m.pos[1], now + CONTEST_PARK))
        log(m.a, f"[有人在清] {name} 一带 ({round(m.pos[0])}, {round(m.pos[1])})（玩家 "
                 f"{'/'.join(others) or '无'}，尸体 {len(corpses)}），这 {CONTEST_R} 码 {CONTEST_PARK // 60} 分钟不来")
    party._contested = areas
    party._contest_last = (name, now)
    # P101：锁定来源被截走的原因就是别的玩家在清：列出了非本队玩家时立即解锁，按「有人在清」的 20 分钟避让走
    lk = _src_lock(party)
    if others and lk:
        party._src_lock_v = None
        party._src_arr = None
        party._src_open = None
        party.__dict__.get("_src_trips", {}).pop((lk[0], lk[1]), None)
        log(m.a, f"[锁定来源] {lk[1][1]}（任务 {lk[0]}）一带有别的玩家（{'/'.join(others)}）在清，解除锁定")
    return True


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
HUNT_DEATH_R = 60        # P98 第 3 条：最近死亡点这么近内的怪不主动拉
FAR_APPROACH_MAX = 3     # P105：同一只怪因距离上限被拒，最多走近这么多次
FAR_BLACKLIST_S = 300    # P105：走近几次还够不着，这么久内不选它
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


def _near_dense(m, party, p):
    """P125：p 在刚被选点跳过的密集点 DENSE_EXCL_R 码内，或 p 自己 CROWD_R 码内的敌对怪超过上限
    （没有治疗 1、有治疗 2，同 P110）时，返回原因字符串；否则返回 None。"""
    now = time.time()
    for d in party.__dict__.get("_dense_spots", []):
        if now - d[2] < DENSE_KEEP_S and dist(p, d) <= DENSE_EXCL_R:
            return f"离跳过的密集点 {[round(d[0]), round(d[1])]} {round(dist(p, d))} 码"
    lim = 1 if _no_healer(party) else 2
    try:
        c = _spot_crowd(m, p)
    except Exception:   # noqa: BLE001
        return None
    if c > lim:
        return f"{CROWD_R} 码内 {c} 只，{'没有治疗' if lim == 1 else '有治疗'}上限 {lim}"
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
ALLY_FACTIONS = (11, 12, 35, 55, 56, 57, 64, 79, 80, 84, 96, 105, 123, 124, 210, 371, 534, 694, 875, 1078, 1514)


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
                    f"AND t.Rank NOT IN (2, 4) AND t.NpcFlags = 0 AND t.Faction NOT IN ({','.join(map(str, ALLY_FACTIONS))})",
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


def _sneak_chase(m, d, why):
    """用户 2026-11-25「改成潜行者自己潜行出来汇合」：盗贼不在战斗中、血量 ≥60% 时，路线危险也不原地等队长来接，
    先潜行，再自己走过去（赶路观察会按潜行缩小的警戒圈绕怪）。返回 True 表示不用等。"""
    if not _can_sneak(m) or (m.st or {}).get("combat") or (m.st.get("hp_pct", 100) or 100) < 60:
        return False
    try:
        if "Stealth" not in C._aura_names(m.st):
            m.cast("Stealth")
    except Exception:   # noqa: BLE001
        pass
    log_every(m.a, "sneakchase", 60, f"[潜行汇合] 离队长 {round(d)} 码（{str(why)[:40]}），是盗贼，潜行自己过去，不原地等队长来接")
    return True
# P157：第二个 Riverpaw 营地 (-9724,1022)，04:28 / 04:59 两死（Gnoll 12 只 + Scout 4 只）；半径 100 不盖住 Murloc Raider 点（距 118 码）
# P163：第三处 Riverpaw 营地 (-9950,600)：06:10–06:15 半径 100 码内 4 死（含队长），半径 120 盖住
# P165：06:59 / 07:12 牧师又死在 (-10141,680) / (-10096,679)，第三营地改成圆心 (-10040,640) 半径 170（盖住两处死亡簇和 Runt 点 (-10012,614)）
RES_CROWD_N = 5          # P169：尸体旁敌对怪 ≥ 这么多只，不在尸体旁复活（耐久够时去灵魂医者）
RES_MARGIN_MIN = 15      # P169：尸体旁有 ≥3 只怪时，警戒圈外余量 < 这么多码也不算安全
CAMP_ZONES = [((-10840, 1250), 200), ((-11050, 1500), 150), ((-9724, 1022), 100), ((-10040, 640), 170),
              ((-9742, 1193), 70), ((-9910, 1210), 70),
              ((-9900, 520), 130), ((-9290, 665), 70), ((-9470, 330), 100)]   # P220：Elwynn 三处死亡簇（Hogger / Gruff Swiftbite 东侧、Defias Bandit×9 营、Cutpurse 路线）；P217：21:16–21:41 6 人次死在 Riverpaw Gnoll/Scout 簇 (-9740,1195) 和 Harvest Watcher 簇 (-9910,1210)
#     # Riverpaw 营地、Defias 营地、Riverpaw 东营地、Riverpaw 第三营地


def _in_camp_zone(map_id, q):
    try:
        return map_id == 0 and any(dist(q, c) <= r for c, r in CAMP_ZONES)
    except Exception:   # noqa: BLE001
        return False


_camp_hot_cache = {}


def _camp_hot(map_id, q):
    """P314：q 在 CAMP_ZONES 内且 30 分钟内 q 周围 170 码已有死亡记录时，返回死亡人次（否则 0）。缓存 10 秒。"""
    try:
        if not _in_camp_zone(map_id, q):
            return 0
        k = (round(q[0] / 20), round(q[1] / 20))
        now = time.time()
        c = _camp_hot_cache.get(k)
        if c and now - c[0] < 10:
            return c[1]
        n = _recent_deaths_near(q[0], q[1], 1800, 170)
        _camp_hot_cache[k] = (now, n)
        return n
    except Exception:   # noqa: BLE001
        return 0


ASSIST_FAR_R = 60        # P135 第 1 条（第 44 轮收回）：多只怪围队长时，离怪 45–60 码才赶过去；250 码协助把人送进怪群，A 60 分钟死亡 3-4 → 13
ASSIST_FAR_SOLO_R = 250  # 怪只有 1 只、自己血 ≥80% 时，才从更远处赶过去
GRIND_GATHER_R = 100     # P135 重开：去刷怪点前，队员离队长超过这么多码，先聚拢到队长身边再出发
HEARTH_FAIL_CD = 60      # P137 第 2 条：高级区炉石没回到旅店后，这么多秒内不重读


def _wait_spot_safe(m, party, who):
    """P130 第 1 条：原地等队长 / 队友跑尸时，先看等待点是不是在怪群旁。
    18:21–18:26 潜行者在圣骑死亡点 (-9742,1435) 原地等了 5 分钟（30 码内 7 只 Riverpaw），开打前满血、10 秒被打死。
    等待点 _near_dense 命中、或眼前 30 码内有 ≥2 只活着的敌对怪时，背着它们的重心退 WAIT_SAFE_R 码再等。
    每人 WAIT_SAFE_CHECK_S 秒最多查一次；在战斗中不处理（交给战斗逻辑）。返回 True 表示这一 tick 已经挪过位置。"""
    now = time.time()
    if m.st.get("combat") or now - getattr(m, "_waitsafe_t", 0) < WAIT_SAFE_CHECK_S:
        return False
    m._waitsafe_t = now
    moved = [t for t in getattr(m, "_waitsafe_moves", []) if now - t < 600]
    if len(moved) >= 3:                              # 10 分钟内最多退 3 次，别一路漂走
        return False
    try:
        ents = m.look(limit=60)
    except Exception:   # noqa: BLE001
        ents = []
    near = [e["pos"] for e in ents if e.get("kind", "creature") == "creature" and e.get("alive", True)
            and e.get("reaction") == "hostile" and e.get("pos") and dist(m.pos, e["pos"]) <= CROWD_R]
    if not near:                                     # 眼前没有活着的敌对怪：刷新点再密也先不挪
        return False
    dense = _near_dense(m, party, m.pos)
    if not dense and len(near) < 2:
        return False
    c = (sum(p[0] for p in near) / len(near), sum(p[1] for p in near) / len(near))
    dx, dy = m.pos[0] - c[0], m.pos[1] - c[1]
    n = max(1.0, (dx * dx + dy * dy) ** 0.5)
    tx, ty = m.pos[0] + dx / n * WAIT_SAFE_R, m.pos[1] + dy / n * WAIT_SAFE_R
    # P170(b)：08:39:19 Linyeshfour「先退到 [-9276,-1151]」，14 秒后死在离退点 1 码处：只按「背着怪群重心」退，没看退点周围有没有别的怪。
    # 退点 30 码内有敌对怪时，换 8 个方向找怪最远的点；最好的点 30 码内仍有怪就不挪（挪了更糟）
    _allh = [e["pos"] for e in ents if e.get("kind", "creature") == "creature" and e.get("alive", True)
             and e.get("reaction") == "hostile" and e.get("pos")]

    def _clear(px, py):
        return min((_math.dist((px, py), h[:2]) for h in _allh), default=999.0)
    if _clear(tx, ty) < 30:
        _best = None
        for _k in range(8):
            _a = _math.radians(45 * _k)
            _bx, _by = m.pos[0] + _math.cos(_a) * WAIT_SAFE_R, m.pos[1] + _math.sin(_a) * WAIT_SAFE_R
            _cl = _clear(_bx, _by)
            if _best is None or _cl > _best[0]:
                _best = (_cl, _bx, _by)
        if _best is None or _best[0] < 30:
            log_every(m.a, "p170_nosafe", 60, f"[P170] 等 {who}：周围 {WAIT_SAFE_R} 码内找不到离怪 30 码以上的退点，不挪")
            return False
        tx, ty = _best[1], _best[2]
    log(m.a, f"[等人] 等 {who} 的地方是怪群旁（{dense or f'眼前 {CROWD_R} 码内 {len(near)} 只'}），"
             f"先退到 {[round(tx), round(ty)]} 再等")
    if getattr(m, "_following", False):
        m.a.call("stop_follow")
        m._following = False
    m.a._no_attack_until = now + 15
    m._waitsafe_moves = moved + [now]
    try:
        goto(m.a, tx, ty, m.pos[2], tol=6, timeout=20, max_legs=2)
    except Exception:   # noqa: BLE001
        pass
    return True


def _idle_hearth(m, party, needs):
    """P105 第 3 条：B 13:11 后在 Dun Morogh 北门 32 分钟 0 战斗（整片落空 + 任务 314 需求点走不到），
    战略要它回 Thelsamar 但 bot 没有回据点的触发。到了「没有任务可做、只能刷怪」这一步时：
    IDLE_HEARTH_S 内一场都没开（party._hunt_t）、炉石点在 IDLE_HEARTH_MIN_D 码外、炉石不在冷却、没人在战斗，
    就全队炉石回据点，并把刷怪锚点改到据点。返回 True 表示这一 tick 用掉了。"""
    now = time.time()
    t0 = party.__dict__.setdefault("_idle_t0", now)
    last = max(getattr(party, "_hunt_t", 0) or 0, t0)
    if now - last < IDLE_HEARTH_S or not party.home or now - party.hearth_at < HEARTH_CD or getattr(party, "_mig_flags", None):
        return False
    if in_capital(m) or dist(m.pos, party.home) < IDLE_HEARTH_MIN_D:
        return False
    if any(x.st.get("combat") for x in party.members):
        return False
    log(m.a, f"[回据点] {round((now - last) / 60)} 分钟一场没开，{'任务需求点走不到，' if needs else ''}"
             f"据点 {party.home_name} 在 {round(dist(m.pos, party.home))} 码外，全队炉石回去刷怪")
    party._idle_t0 = now
    if maybe_hearth(m, party, tuple(party.home)):
        party.anchor = tuple(party.home[:3]) if len(party.home) > 2 else (party.home[0], party.home[1], m.pos[2])
        party.grind_center = None
        party.explore_r = 60
        party.focus = None
        return True
    return False


HIGH_ZONE_ABOVE = 4      # 用户 2026-11-22：所在子区域探索等级 ≥ 队伍平均等级 +4 就算走进了高等级区域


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
    if st.get("combat") and any((a.get("distance") or 99) <= 10 for a in st.get("attacker_details") or []):
        return False
    safe = getattr(m, "_hz_safe", None)
    log_every(m.a, "highzone", 60, f"[高等级区] 走进了 {alv} 级的区域（队伍 {round(plv, 1)} 级），停掉当前行程退回去")
    if party is not None and m is party.leader:
        party.focus = None
        party.target = None
        try:
            _note_strong_alert(party, p, f"{alv} 级区域")
        except Exception:   # noqa: BLE001
            pass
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

    def _p331_hold(why):
        _t0 = getattr(m, "_p331_hold0", 0)
        if time.time() - _t0 > 1200:
            m._p331_hold0 = _t0 = time.time()
        if time.time() - _t0 > 600:
            return False
        log_every(m.a, "p331hold", 60, f"[P331] {why}，原地等队长 / 回血，不走（最多等 600 秒）")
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
    if not _hearth_blocked(m.a) and time.time() - getattr(m, "_hz_hearth_t", 0) > 600:
        m._hz_hearth_t = time.time()
        log(m.a, "[高等级区] 不知道退到哪、或安全位置太远，用炉石回去")
        m._cast_busy = time.time() + 12
        m.a._no_attack_until = time.time() + 12
        r = m.a.call("use_item", item="Hearthstone")
        if not (isinstance(r, dict) and r.get("error")):
            time.sleep(11)
            return True
    return False


def _seen_ents(m):
    """watch 记下的最近一次 look（3 秒内），没有就重新 look。"""
    s = getattr(m, "_seen", None)
    if s and time.time() - s[0] < 3:
        return list(s[1].values())
    return m.look(limit=60)


def _power_go_without(m, party):
    """队员掉队时：附近最可能开的那只怪（60 码内、活着、敌对、没标坏）连同怪群，在场的人打得过就不等。返回说明或 None。"""
    ents = _seen_ents(m)
    c = [e for e in ents if T.hostile_alive(e) and e.get("pos") and not T.is_bad(e.get("id"))
         and (e.get("distance") or 99) <= PULL_MAX and not _strong_mob(party, e)]
    if not c:
        return None
    e = min(c, key=lambda e: e.get("distance") or 99)
    a = _power.assess(m, party, e, ents)
    return a["txt"] if a["act"] == "go" else None


import power as _power  # noqa: E402
_il.reload(_power)


def _avoid_pull(m, party, e):
    """P98：B（战士 + 法师，没有治疗）11:17–11:38 在 (-5045,-2912) 集火 43–85 码外的怪，跑过去时带出第二、三只，
    2 次团灭。没有治疗的队伍、没人在战斗、怪还是满血时：目标超过 40 码、目标 15 码内还有满血的敌对怪、
    或目标在 30 分钟内的死亡点 60 码内，就不拉它（2 分钟内 pick_target 不再选）。返回 True 表示没拉。"""
    try:
        if (e.get("hp") or {}).get("pct", 100) < 100:
            return False
        if any(a.get("id") == e.get("id") for x in party.members for a in x.st.get("attacker_details") or []):
            return False
        why = None
        far_lim = None                               # P105：只因距离超过上限被拒时记上限，下面改成走近
        d = e.get("distance") or 0
        ep = e.get("pos")
        # 用户 2026-11-21：开怪前评估双方战力，怪群叠加。在场的人打得过就打；在场不够、全员够就等人；全员都不够就不拉
        _pa = None
        try:
            _pa = _power.assess(m, party, e, _seen_ents(m))
            if _pa["act"] == "skip":
                why = f"战力不够（{_pa['txt']}）"
            elif _pa["act"] == "wait":
                party._power_wait = (e["id"], time.time())
                log_every(m.a, f"pwait:{e['id']}", 30, f"[战力] 先不拉 {e['name']}，等人：{_pa['txt']}")
                return True
        except Exception as ex:   # noqa: BLE001
            log_every(m.a, "power_err", 600, f"[战力] 评估出错：{repr(ex)[:80]}")
        # P100：有治疗的队伍也查（战斗中换目标同样查）：满血、没在打我们的怪，超过 60 码或在游荡高级怪范围内就不拉
        if not _no_healer(party):
            if d > HUNT_MAX_HEAL:
                why = f"{round(d)} 码超过集火上限 {HUNT_MAX_HEAL} 码"
                far_lim = HUNT_MAX_HEAL
            elif ep:
                ro = _roamer_near(m.map, ep, party_level(party) + ROAMER_ABOVE)
                if ro:
                    why = f"在 {ro[1]} 级 {ro[0]} 的游荡范围内"
        if not why and _no_healer(party) and ep:
            ro = _roamer_near(m.map, ep, party_level(party) + ROAMER_ABOVE)
            if ro:
                why = f"在 {ro[1]} 级 {ro[0]} 的游荡范围内"
        if not why and not _no_healer(party):
            return False
        if not why and any(x.st.get("combat") and any((a.get("distance") or 99) <= 30
                                                       for a in x.st.get("attacker_details") or [])
                           for x in party.members):
            return False
        if not why and d > HUNT_MAX_NOHEAL:
            why = f"{round(d)} 码超过没治疗时的上限 {HUNT_MAX_NOHEAL} 码"
            far_lim = HUNT_MAX_NOHEAL
        if not why and ep and not (_pa and _pa["act"] == "go"):
            # 战力评估说打得过时，旁边有满血怪不再单独否决（已经叠加进怪群战力里了）
            adds = [o for o in m.look(limit=60) if T.hostile_alive(o) and o.get("id") != e.get("id") and o.get("pos")
                    and (o.get("hp") or {}).get("pct", 100) == 100 and dist(o["pos"], ep) <= HUNT_ADD_R]
            if adds:
                why = f"旁边 {HUNT_ADD_R} 码内还有 {len(adds)} 只（{adds[0]['name']}）"
        if not why and ep:
            _now = time.time()
            dd = next((d for d in party.__dict__.get("_dense_spots", [])
                       if _now - d[2] < DENSE_KEEP_S and dist(ep, d) <= DENSE_EXCL_R), None)
            if dd:
                # P125 第 2 条：选点刚跳过的密集点附近的怪，集火也不选
                why = f"离跳过的密集点 {[round(dd[0]), round(dd[1])]} {round(dist(ep, dd))} 码"
        if not why and ep:
            spots = _danger0.death_spots(m.map)
            near = [s for s in spots if dist(s, ep) <= HUNT_DEATH_R]
            if near:
                why = f"在最近的死亡点 {[round(v) for v in near[0][:2]]} {HUNT_DEATH_R} 码内"
        if not why:
            return False
        now = time.time()
        if far_lim and ep and not any(x.st.get("combat") for x in party.members):
            # P105：B 13:13–13:44 一只 48 码外的 Scarred Crag Boar 被 40 码上限拒了 16 次、32 分钟 0 战斗——
            # 41–60 码这段既不打也不走近（_approach_far 只管 60 码外）。距离是唯一原因时全队走到上限内再找；
            # 同一只走近 FAR_APPROACH_MAX 次还够不着，就 FAR_BLACKLIST_S 内不选它（刷怪点计数也排除它，好换点）
            rej = party.__dict__.setdefault("_far_rej", {})
            if len(rej) > 200:
                rej.clear()
            n = rej.get(e["id"], 0) + 1
            rej[e["id"]] = n
            dense = _near_dense(m, party, ep)
            if dense:
                # P125：17:32–17:34 B 三次「走近到上限内再找」走进刚被选点跳过的 Tunnel Rat 密集区，17:35 团灭
                T.AVOID[e["id"]] = now + FAR_BLACKLIST_S
                rej.pop(e["id"], None)
                log_every(m.a, f"densefar:{e['id']}", 120, f"[选怪] {e['name']} 在密集点旁（{dense}），不走近")
                return True
            if n <= FAR_APPROACH_MAX:
                log(m.a, f"[选怪] {'没有治疗，' if _no_healer(party) else ''}{e['name']} 在 {round(d)} 码外"
                         f"（超过上限 {far_lim} 码），全队走近到上限内再找（第 {n} 次）")
                goto(m.a, *ep, tol=max(10, far_lim - 15), timeout=40)
                return True
            T.AVOID[e["id"]] = now + FAR_BLACKLIST_S
            rej.pop(e["id"], None)
            log(m.a, f"[选怪] {e['name']} 走近 {FAR_APPROACH_MAX} 次仍在 {round(d)} 码外，"
                     f"{FAR_BLACKLIST_S // 60} 分钟内不选它，换点")
            return True
        # 兜底：5 分钟内已经不拉了 8 次、这期间一场没打，就先放开 5 分钟，别整片站着不打
        if now < getattr(party, "_avoid_off", 0):
            return False
        hist = [t for t in party.__dict__.get("_avoid_hist", []) if now - t < 300
                and t > getattr(party, "_hunt_t", 0)]
        hist.append(now)
        party._avoid_hist = hist
        if len(hist) >= 8:
            party._avoid_off = now + 300
            party._avoid_hist = []
            log(m.a, f"[选怪] 5 分钟内 {len(hist)} 只都不适合拉、一场没打，放开限制 5 分钟")
            return False
        T.AVOID[e["id"]] = now + HUNT_AVOID_S
        if len(T.AVOID) > 300:
            for k in [k for k, v in T.AVOID.items() if v < now]:
                T.AVOID.pop(k, None)
        log_every(m.a, f"avoidpull:{e['id']}", 120,
                  f"[选怪] {'没有治疗，' if _no_healer(party) else ''}不拉 {e['name']}：{why}")
        return True
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "avoidpull_err", 600, f"[选怪] 出错：{repr(ex)[:80]}")
        return False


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


def split_names(party):
    """几下就死的怪名（分头打）。至少 3 只、中位数 ≤ SPLIT_KILL_S 秒。"""
    now = time.time()
    out = set()
    for name, v in (party.__dict__.get("_kill_s") or {}).items():
        v = [x for x in v if now - x[0] < SPLIT_WIN_S]
        if len(v) >= 3 and sorted(x[1] for x in v)[len(v) // 2] <= SPLIT_KILL_S:
            out.add(name)
    if out != party.__dict__.get("_split_prev"):
        party._split_prev = out
        if out:
            log(party.leader.a, f"[分头打怪] {sorted(out)} 最近几只都是 {SPLIT_KILL_S:.0f} 秒内打死，"
                                f"打这种怪时大家在队长 {SPLIT_R} 码内各自找怪打")
    return out


def _split_tick(m, party, ents, lp):
    """用户 2026-11-21「怪物几下被打死，需要打这种怪的时候大家分头行动，在附近 50 码内游荡找怪」。
    队长照常选怪；队员在分头模式下不去挤同一只，各自挑队长 50 码内、没人认领、满血、旁边没有别的满血怪的同类怪。
    治疗在有队友血量 <70% 时不分头（留着治疗）。返回 True 表示这一 tick 用掉了。"""
    names = split_names(party)
    if not names or not lp or m.st.get("combat"):
        return False
    if time.time() < getattr(party, "_strong_alert_until", 0):
        # P178：10:07–10:09 Dust Devil（19 级游荡）在附近时分头打怪把法师、潜行者各派到 36–45 码外，两人先后被围死。
        # 出现过「高级/稀有怪在打队员」后 10 分钟内不分头，大家留在队长身边
        log_every(m.a, "splitstrong", 120, "[分头打怪] 10 分钟内出现过高级/稀有怪打人，暂不分头，留在队长身边")
        return False
    if m.cls in C.HEALS and m.cls == "priest" and any(
            (x.st.get("hp_pct") or 100) < 70 for x in party.members if x is not m):
        return False
    tgt = next((e for e in ents if e["id"] == party.target), None) if party.target else None
    if tgt is not None and tgt.get("name") not in names:
        return False                                    # 队长在打的不是这种小怪：照常集火
    # P215：21:03 战士、21:12 法师分头去水边 (-9600,1070~1160) 打 Murloc，被 Coastrunner + Raider 成对围死，牧师在 60 码外治疗没到。
    # 血量 <60% 或队友有人在战斗时不分头；候选怪离牧师（治疗）要在 35 码内；候选怪 20 码内不能有第二只活的敌对怪
    if (m.st.get("hp_pct") or 100) < 60 or any(x is not m and x.st.get("combat") for x in party.members):
        return False
    _heal = [x for x in party.members if x is not m and x.cls in C.HEALS and x.st.get("pos")
             and (x.st.get("life") or {}).get("state", "alive") == "alive"]
    lxy = (lp["x"], lp["y"])
    cands = []
    # P249：分头打怪只看击杀秒数，灰怪死得最快所以最容易被选中（20:37 lv9 Riverpaw Runt、20:52 lv5 Defias Cutpurse，队伍 15–17 级，
    # 60 分钟经验 0）。候选怪等级低于队伍最低级 −5 的不去打（灰名无经验）
    _split_floor = (_min_lvl(party) or 0) - 5
    for e in ents:
        if e.get("name") not in names or not attackable(e) or e["id"] in party.claimed or e["id"] == party.target:
            continue
        if _split_floor > 0 and (e.get("level") or 99) < _split_floor:
            log_every(m.a, "split_grey", 300, f"[P249] 分头不打 {e.get('name')}（lv{e.get('level')} < {_split_floor}，灰怪无经验）")
            continue
        if (e.get("hp") or {}).get("pct", 100) < 100 or (e.get("target") or {}).get("name"):
            continue                                    # 已经有人在打 / 它在打人
        if dist(e["pos"], lxy) > SPLIT_R or (e.get("distance") or 99) > 45:
            continue
        if _near_strong_spot(party, e["pos"], STRONG_SPOT_R):
            continue                                    # P194 半径 70→150；P187：10 分钟闸门过期后（11:14 / 11:17 两次）仍在 Dust Devil 出没点 70 码内的怪不单独去拉
        if any(o is not e and attackable(o) and (o.get("hp") or {}).get("pct", 100) == 100
               and dist(o["pos"], e["pos"]) < 12 for o in ents):
            continue                                    # 旁边还有满血的怪：拉它会带出第二只
        if any(o is not e and attackable(o) and o.get("alive", True) and dist(o["pos"], e["pos"]) < 20 for o in ents):
            continue                                    # P215：20 码内还有别的活怪（水边 Murloc 成对出现），不单独去
        if _heal and not any(dist((h.st["pos"]["x"], h.st["pos"]["y"]), e["pos"]) <= 35 for h in _heal):
            continue                                    # P215：离所有治疗 >35 码，治疗够不着
        cands.append(e)
    if not cands:
        return False
    e = min(cands, key=lambda x: x.get("distance") or 99)
    if _avoid_pull(m, party, e):
        return False
    party.claimed.add(e["id"])
    try:
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        log(m.a, f"[分头打怪] 自己去打 {e['name']}（lv{e.get('level')}，{round(e.get('distance') or 0)} 码）")
        m.fight(e["id"], timeout=30)
    finally:
        party.claimed.discard(e["id"])
    m.loot_nearby(30)
    return True


def follower_tick(m, party):
    if party.hold:
        time.sleep(1)
        return
    if common_tick(m, party):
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
        e["id"] == party.target and e.get("alive", True) for e in ents)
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
    if _lmap is not None and _mmap is not None and _lmap != _mmap:
        # P129 第 3 条：18:48 战士在地铁地图 369 里，法师在 Dun Morogh（map 0）按跨地图坐标算出「离队长 5467 码」去追。
        # 两人不在同一张地图时坐标不可比：不追，原地等（地铁里的人由 tram.rescue 走出来）
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        log_every(m.a, "ldrothermap", 120, f"队长 {leader.name} 在别的地图（{_lmap}，我在 {_mmap}），不按坐标追，原地等")
        time.sleep(2)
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
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        log_every(m.a, "meethold", 60, f"去队长那边要经过密集点，原地等队长来接（离队长 {round(dist(m.pos, (lp['x'], lp['y'])))} 码）")
        time.sleep(2)
        return
    if lp and dist(m.pos, (lp["x"], lp["y"])) > 8:
        lid = next((e["id"] for e in m.look(limit=60) if e["name"] == leader.name), None)
        if lid and (not party.target or not tgt_ok):
            # 用户 2026-11-20「法师还在原地，战士已经走了」：队长的集火目标早打完了（我这边看不到它），
            # 原来只要 party.target 还有值就不跟随，队长在 8–60 码时法师原地不动，走出 60 码才追
            m.a.call("follow", target=lid)              # 只在不打架的时候跟随
            m._following = True
        else:
            if dist(m.pos, (lp["x"], lp["y"])) > 60:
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
                if _d > MEET_DONE and (len(_ds) >= 2 or _team >= 2) and (_p290 or (len(_ds) >= DEATHLOOP_N and
                        sum(1 for x in _ds if dist(x[1], _ds[-1][1]) < DEATHLOOP_R) >= DEATHLOOP_N)):
                    if getattr(m, "_following", True):
                        m.a.call("stop_follow")
                        m._following = False
                    # P138 第 3 条：等待点离最近死亡点 <150 码时，先朝队长方向退到离死亡点 160 码外再等
                    _dp = _ds[-1][1]
                    if dist(m.pos, _dp) < 150 and time.time() - getattr(m, "_dl_move_t", 0) > 120:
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
                    if _wait_spot_safe(m, party, f"队长 {leader.name}"):
                        return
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
                    except Exception as ex:   # noqa: BLE001
                        log_every(m.a, "chasefly_err", 300, f"[追队飞行] 出错：{repr(ex)[:80]}")
                # P126 第 2 条：17:37 牧师 71% 血、39 蓝追 934 码，路上两次被打到 37%，17:42 死在农场。
                # 远距离追队前（以及追的途中）先按自己的 REST_HP / REST_MANA 回复，治疗蓝 <30% 也先回
                if _d > 150 and not m.st.get("combat"):
                    _hp_th, _mn_th = RC.param(m, "REST_HP", 55), RC.param(m, "REST_MANA", 35)
                    if m.cls in C.HEALS:
                        _mn_th = max(_mn_th, 30)
                    _pw = m.st.get("power") or {}
                    if m.st.get("hp_pct", 100) < _hp_th or (_pw.get("type") == "mana" and _pw.get("pct", 100) < _mn_th):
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
                    if _hit and _sneak_chase(m, _d, _hit[1]):
                        _hit = None
                    if _hit:
                        _t0 = getattr(m, "_p158_since", None) or time.time()
                        m._p158_since = _t0
                        m._p158_hit_t = time.time()
                        # P238：队长也在原地等掉队的人（party.far_since 已置位）就是两边互等（12:41–12:45 Linyeshfive
                        # 与队长互等 ≥4 分钟），追队的人不陪满 240 秒，等 120 秒就放行
                        # P254：21:12–21:14 队长「[等人]」与队员「[P158]」互等 ≥2 分钟、60 分钟经验 213：队长也在等时缩到 60 秒
                        _wait_cap = P158_WAIT_S if not getattr(party, "far_since", None) else min(P158_WAIT_S, 60)
                        if _p255:
                            _wait_cap = P158_WAIT_S         # P255：路线穿危险圈的远途追队不缩短等待
                        if time.time() - _t0 < _wait_cap:
                            if getattr(m, "_following", True):
                                m.a.call("stop_follow")
                                m._following = False
                            log_every(m.a, "p158wait", 60, f"[P158] 复活后离队长 {round(_d)} 码，路线经过 "
                                      f"{[round(v) for v in _hit[0][:2]]}（{_hit[1]}），不单人追，原地等队长来接"
                                      f"（已等 {round(time.time() - _t0)} 秒，满 {_wait_cap} 秒照样追）")
                            idle_chores(m, party, force=True)    # 原地等队长来接：顺手回血、整理背包
                            time.sleep(3)
                            return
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
                log_every(m.a, "chaseplan", 30, f"离队长 {round(_d)} 码，规划路线追上队长（{eta_txt(_d)}）")
                # P51 第 3 条：>400 码追了 10 分钟距离没缩短 100 码 → 自己走不到，让队长下次出发前回头接
                cs = getattr(m, "_chase", None)
                # P256：追队计时在复活后要重新算（21:11 日志写「追了 32 分钟」，实际复活只过 4 分钟）
                if cs and any(x[0] > cs[0] for x in getattr(m, "_death_spots", [])):
                    cs = m._chase = None
                if _d > 400:
                    if not cs:
                        m._chase = (time.time(), _d)
                    elif time.time() - cs[0] > 600:
                        if _d > cs[1] - 100:
                            log(m.a, f"追了 {round((time.time() - cs[0]) / 60)} 分钟还离队长 {round(_d)} 码，"
                                     f"按走不到处理，等队长回头接")
                            party.__dict__.setdefault("_pickup_t", {})[m.name] = 0
                        m._chase = (time.time(), _d)
                else:
                    m._chase = None
                if _follower_stuck(m, party, lp):
                    time.sleep(2)
                    return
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


def _follower_stuck(m, party, lp):
    """P68：潜行者 14:46–15:39 在暴风城外水里同一点「连续两段走不动」约 18 次，每次都从同一处按同一路线追队长。
    队员 10 分钟内在同一处（30 码内）卡 ≥3 次：
    1) 在水里：改用本地网格（namigator）直接规划去队长身边，不再走服务器给的同一条路线（每 5 分钟最多一次）；
    2) 还卡着、炉石点离队长 <400 码：自己读炉石（每小时最多一次）；
    3) 否则请队长下次出发前回头接（_stuck_pick，gather 时不论距离都先回头）。返回 True 表示这一轮已处理。"""
    now = time.time()
    me = m.pos
    hits = [s for s in _lib.STUCK if s[4] - 7200 > now - STRANDED_WIN and dist(me, (s[2], s[3])) < 30]
    if len(hits) < STRANDED_N:
        return False
    lpos = (lp["x"], lp["y"], lp["z"])
    # P299：01:34–01:38 Linyeshtwo 在山脊 (-9330,850,133) 按服务器路线追队连续 5 次「走不动」，队长回头 365 码去接，
    # 锁定行程 34 分钟只前进 373 码。本地网格从同一处到队长 / Scout 点有下山的路（实测 (-9330,850,133)→Scout 点 426 码），
    # 所以不只在水里，陆地上同一处卡 ≥STRANDED_N 次也先用本地网格规划去队长身边（同样每 5 分钟最多一次，
    # nav_goto 自带悬崖 / 陡坡 / 危险圈 / 永久卡点检查），走通了就不用队长回头
    _swim = bool(m.st.get("swimming"))
    if now - getattr(m, "_swim_nav_t", 0) > 300:
        m._swim_nav_t = now
        if _swim:
            log(m.a, f"在水里 {[round(v) for v in me]} 10 分钟卡了 {len(hits)} 次，改用本地网格直接规划去队长身边")
        else:
            log(m.a, f"[P299] 陆地 {[round(v) for v in me]} 10 分钟卡了 {len(hits)} 次，改用本地网格直接规划去队长身边"
                     f"（离队长 {round(dist(me, lpos))} 码）")
        try:
            if _lib.nav_goto(m.a, *lpos, tol=8, timeout=90):
                _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
                return True
        except _lib.UnderAttack:
            return True
        except Exception:   # noqa: BLE001
            pass
    if party.home and dist(party.home, lpos) < 400 and now - getattr(m, "_solo_hearth_t", 0) > 3600:
        m._solo_hearth_t = now
        log(m.a, f"困在 {[round(v) for v in me]}（10 分钟卡了 {len(hits)} 次），炉石点离队长 "
                 f"{round(dist(party.home, lpos))} 码，自己读炉石回 {party.home_name}")
        r = m.a.call("use_item", item="Hearthstone")
        time.sleep(13)
        m.status()
        if dist(m.pos, party.home) < 60:
            _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
            return True
        log(m.a, f"炉石没回去：{str(r)[:80]}")
    sp = party.__dict__.setdefault("_stuck_pick", {})
    if now - sp.get(m.name, 0) > 900:
        log(m.a, f"困在 {[round(v) for v in me]}（10 分钟卡了 {len(hits)} 次），请队长下次出发前回头接")
        sp[m.name] = now
    return False


def _pickup_stuck(m, party):
    """P131 第 2 条：18:17:34 潜行者「困在 [-9865,1329]（10 分钟卡了 3 次），请队长下次出发前回头接」，
    18:18:07 队长照常「全队前往 Murloc Minor Oracle 刷新点」（186 码）。回头接（_stuck_pick）原来只在 gather 的
    长途分支（>150 码）里查，刷新点行程走 hop_toward 不经过那里。出发去刷新点前也查一次：
    15 分钟内请求过、10 分钟内没接过的，队长先走到他身边。返回 True 表示这一 tick 用来接人了。"""
    if m is not party.leader:
        return False
    now = time.time()
    sp = party.__dict__.get("_stuck_pick", {})
    pick = party.__dict__.setdefault("_pickup_t", {})
    for f in party.followers:
        fp = f.st.get("pos")
        if not fp or now - sp.get(f.name, 0) > 900 or now - pick.get(f.name, 0) < 600:
            continue
        if (f.st.get("life") or {}).get("state", "alive") != "alive":
            continue
        pick[f.name] = now
        log(m.a, f"{f.name} 困在 {[round(fp['x']), round(fp['y'])]}，先回头接他再出发"
                 f"（离队长 {round(dist(m.pos, (fp['x'], fp['y'])))} 码）")
        try:
            goto(m.a, fp["x"], fp["y"], fp["z"], tol=20, timeout=240)
        except Exception:   # noqa: BLE001
            pass
        m.status()
        return True
    return False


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


def _move_to_safe_spot(m, party, budget):
    """用户 2026-11-20：收到关机倒计时、打完当前的怪以后，找附近的安全处再下线，不在怪物刷新区下线（上线就被围）。
    据点（炉石旅店）250 码内就回旅店；否则在身边 160 码内按 classic.db 敌对怪刷新点数量挑最少的一点（同样少挑近的）。"""
    import danger as _D
    p, mp = m.pos, m.map
    if mp is None or not p:
        return
    here = len(_D.spawns_near(mp, p, SAFE_R))
    best, best_n = None, here
    if party.home and dist(p, party.home) < 250:
        best, best_n = tuple(party.home[:3]), len(_D.spawns_near(mp, party.home, SAFE_R))
    if best is None or best_n:
        for r in SAFE_SEARCH[1:]:
            for k in range(8):
                a = k * _math.pi / 4
                q = (p[0] + r * _math.cos(a), p[1] + r * _math.sin(a), p[2])
                n = len(_D.spawns_near(mp, q, SAFE_R))
                if n < best_n:
                    best, best_n = q, n
            if best_n == 0:
                break
    if best is None or here == 0:
        log(m.a, f"[下线] 这里 {SAFE_R} 码内没有敌对怪刷新点，原地下线")
        return
    d = dist(p, best)
    log(m.a, f"[下线] 这里 {SAFE_R} 码内有 {here} 个敌对怪刷新点，挪到 {round(d)} 码外的安全处"
             f"（{best_n} 个）再下线，免得上线就被围")
    _lib_goto(m.a, *best, tol=4, timeout=max(10, min(budget, d / RUN_SPEED * 1.6 + 10)))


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
        tick = leader_tick if m is party.leader else follower_tick   # global lookup → reloaded code
        if shutdown_gate(m, party):          # 服务器要关机：停止新动作 → 安全下线 → 等服务器回来再进世界
            continue
        if party.hold and m is not party.leader:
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


def res_sick_duration(level):
    """经典版复活虚弱时长：<11 级没有；11–19 级「等级 − 10」分钟；≥20 级 10 分钟。"""
    if (level or 1) < 11:
        return 0
    return 600 if level >= 20 else (level - 10) * 60


SICK_TOWN_MIN = 90       # 虚弱还剩这么多秒以上才值得回城
SICK_TOWN_D = 200        # 最近的商人在这么远以内才回（虚弱期全属性 −75%，22:4x B 虚弱时走远路被 5 级 Defias 打死，只走很近的）


def _sick_craft(m, party):
    """复活虚弱期间（不开怪）：每个人用包里的材料做东西练专业。每人 2 分钟最多一轮。"""
    try:
        import crafting as _cr
    except Exception:   # noqa: BLE001
        return 0
    n = 0
    for x in party.members:
        if time.time() - getattr(x, "_sick_craft_t", 0) < 120 or x.st.get("combat"):
            continue
        if (x.st.get("life") or {}).get("state") not in (None, "alive"):
            continue
        x._sick_craft_t = time.time()
        try:
            if x is m:
                n += _cr.tick(x, party, budget_s=40, force=True)
            elif x.lock.acquire(timeout=1):
                try:
                    n += _cr.tick(x, party, budget_s=40, force=True)
                finally:
                    x.lock.release()
        except Exception as ex:   # noqa: BLE001
            log_every(x.a, "sickcraft_err", 600, f"[练专业] 出错：{repr(ex)[:80]}")
    return n


def _sick_town_trip(m, party, left):
    """用户 2026-11-20「虚弱期，回城锻炼生活技能」：虚弱还剩 SICK_TOWN_MIN 秒以上、SICK_TOWN_D 码内有已知商人、
    这次虚弱还没回过城：全队去商人那里——卖垃圾前按材料买够瓶子 / 线并集中做（_sell_at_then_organize），
    顺路的银行存取材料（town_bank）。每次虚弱最多一趟。"""
    if left < SICK_TOWN_MIN or any(x.st.get("combat") for x in party.members) or not T.healer_ok(party):
        return False                             # 没治疗的队虚弱期不走动
    far = [x for x in party.members if x is not m and dist(x.pos, m.pos) > 60
           and (x.st.get("life") or {}).get("state") in (None, "alive")]
    if far:
        # P134 第 5 条：19:56:51 牧师刚复活还在 104 码外，队长就发起「全队去 174 码外清包」，牧师一个人追队被打死。
        # 有人离队长 >60 码时先不发起回城清包，等队伍聚齐（队长去接 / 队员按 follower_tick 汇合）
        log_every(m.a, "sicktown_far", 60, f"[虚弱期] {', '.join(x.name for x in far)} 离我超过 60 码，先聚齐再回城清包")
        return False
    key = round(time.time() - (res_sick_duration(m.level) - left))      # 这次虚弱开始的大致时间
    if abs(key - getattr(party, "_sick_trip_key", -9999)) < 120:
        return False
    party._sick_trip_key = key
    vs = [v for v in world.npcs_with_role(m.map, "vendor") if dist(m.pos, v[1]) < SICK_TOWN_D]
    if not vs:
        return False
    name, pos = min(vs, key=lambda v: dist(m.pos, v[1]))
    log(m.a, f"[虚弱期] 复活虚弱还剩 {round(left)} 秒，全队去 {round(dist(m.pos, pos))} 码外的 {name} 清包、"
             f"买制作材料、练生活技能")
    party.force_sell = True
    party.cleanup = True
    return True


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
        if "Resurrection Sickness" not in names and RES_SICK_SPELL not in ids \
                and time.time() - getattr(mem, "_healer_res_t", 0) > 15:
            mem._res_sick_until = 0
            return 0
    return left


RES_WAIT_MAX = 75        # P89 第 3 条：队里有活着的牧师 / 圣骑会复活术时，最多等这么久再释放灵魂
MEET_DIST = 300          # P94：灵魂医者处复活的队员离队长超过这么远，队长去中点接
MEET_DONE = 120          # P94：接到离这么近为止
DEATHLOOP_WIN_S = 900    # 第 40 轮：死亡循环判定窗口
DEATHLOOP_N = 3          # 窗口内同一处死这么多次就不再自己追队长
DEATHLOOP_R = 60         # 「同一处」半径（码）
RETREAT_FAR = 80         # P94 第 2 条：落单（离队长超过这么远）被 ≥2 只怪打时先往队长方向退


STRONG_SAVE_DROP = 20       # P179：10 秒内血量掉这么多个百分点就自己脱战
STRONG_SAVE_WIN = 10
STRONG_SAVE_D = 60          # P179：自救时远离强怪的距离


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
    try:
        sp = strong["pos"]
        if isinstance(sp, dict):
            sp = (sp["x"], sp["y"], sp.get("z", 0))
        _retreat_from(m, party, sp, f"{m.name} 被 {strong.get('name')} 打掉 {round(drop)}% 血", d=STRONG_SAVE_D)
    except Exception:   # noqa: BLE001
        return False
    return True


def _retreat_to_leader(m, party, near_att):
    """P94 第 2 条：队员落单（离队长 >RETREAT_FAR 码、队长活着）时被 ≥2 只怪打，先往队长方向退一小段
    （走路时不因被打中断），把怪带到队伍那边再打；每次死亡前最多退 3 次，退不动就原地打。"""
    if party is None or m is party.leader or len(near_att) < 2:
        return False
    lp = party.leader.st.get("pos")
    if not lp or (party.leader.st.get("life") or {}).get("state") != "alive":
        return False
    d = dist(m.pos, (lp["x"], lp["y"]))
    if d <= RETREAT_FAR:
        return False
    n = [t for t in getattr(m, "_retreat_t", []) if time.time() - t < 120]
    if len(n) >= 3:
        return False
    m._retreat_t = n + [time.time()]
    if _no_healer(party):
        # P126 第 3 条：18:13:55 法师「先往队长那边退」，队长方向正是 Mountain Boar 密集片（80 码内 18 只），18:14 死。
        # 没治疗时先查往队长方向 30 码处，密集就背着怪退，不往密集点里退
        k = min(1.0, 30 / max(d, 1))
        probe = (m.pos[0] + (lp["x"] - m.pos[0]) * k, m.pos[1] + (lp["y"] - m.pos[1]) * k, m.pos[2])
        dense = _near_dense(m, party, probe)
        aps = [a["pos"] for a in near_att if a.get("pos")]
        if dense and aps:
            c = (sum(p[0] for p in aps) / len(aps), sum(p[1] for p in aps) / len(aps))
            log(m.a, f"落单被 {len(near_att)} 只怪围，队长方向是密集点（{dense}），背着怪退")
            _retreat_from(m, party, c, "队长方向是密集点", d=40)
            return True
    log(m.a, f"落单被 {len(near_att)} 只怪围（{'/'.join(sorted({a.get('name') or '?' for a in near_att}))}），"
             f"离队长 {round(d)} 码，先往队长那边退")
    # P271：22:50:03 退了 12 秒，到期后 attacked() 又触发「赶路时被攻击」，怪追上来 18 秒内死亡。
    # 退的时间加到 20 秒、最多 3 段，免打断期和 goto 超时一致
    # P287：00:05:37→00:06:40、23:46:04→23:47:53 两次退满 20 秒后马上「赶路时被攻击」又死；退的时间加到 30 秒
    m.a._no_attack_until = time.time() + 30
    try:
        goto(m.a, lp["x"], lp["y"], lp["z"], tol=15, timeout=30, max_legs=4)
    except Exception:   # noqa: BLE001
        pass
    return True


def _melee_selfsave(m, party, near_att):
    """P200：16:27:58 潜行者血量 28%、2 只怪围着，没有任何脱离动作，16:28:07 死亡（P166 自保只在治疗函数里）。
    近战 / 潜行职业（rogue / warrior / hunter，非坦克定位）hp<40% 且 ≥2 只怪在 10 码内打自己时：
    先放保命技能（Vanish / Evasion / Intimidating Shout 等），再往队长身边退，不继续输出。120 秒内最多 3 次。"""
    if party is None or m.cls not in ("rogue", "warrior", "hunter"):
        return False
    hp = (m.st or {}).get("hp_pct")
    close = [x for x in near_att if (x.get("distance") or 99) <= 10]
    if hp is None or not (0 < hp < 40) or len(close) < 2:
        return False
    try:
        if RC.ensure_roles(party).get(m.name) == "tank":
            return False                         # 坦克被围是常态，由治疗负责
    except Exception:   # noqa: BLE001
        pass
    now = time.time()
    n = [t for t in getattr(m, "_p200_t", []) if now - t < 120]
    if len(n) >= 3:
        return False
    m._p200_t = n + [now]
    sp = ESCAPE_SPELLS.get(m.cls) or {}
    used = T.try_cast(m, sp.get("self", []) + sp.get("near", []))
    log(m.a, f"[P200] 自保：自己 {round(hp)}%，{len(close)} 只怪在打（{'/'.join(sorted({x.get('name') or '?' for x in close}))}），"
             f"{'放了 ' + used + '，' if used else ''}不再输出，往队长身边退")
    lp = party.leader.st.get("pos") if party.leader is not m else None
    m.a._no_attack_until = now + 8
    try:
        if lp and (party.leader.st.get("life") or {}).get("state") == "alive":
            goto(m.a, lp["x"], lp["y"], lp["z"], tol=6, timeout=8, max_legs=2)
        else:
            aps = [x["pos"] for x in close if x.get("pos")]
            if aps:
                c = (sum(p[0] for p in aps) / len(aps), sum(p[1] for p in aps) / len(aps))
                _retreat_from(m, party, c, f"{m.name} 血量 {round(hp)}% 被 {len(close)} 只怪围", d=40)
    except Exception:   # noqa: BLE001
        pass
    return True


def _can_res_safe(x):
    """P278：T.can_res 会读队友法术书，读超时（23:38:27 TimeoutError）不能让 tick 崩溃，当作不能复活。"""
    try:
        return T.can_res(x)
    except Exception as e:  # noqa: BLE001
        log_every(x.a, "canres_err", 60, f"[P278] 查 {x.name} 能否复活读超时/出错，当作不能复活：{type(e).__name__}")
        return None


def await_res(m, party):
    """P89 第 3 条：倒地后队里有人能复活我 → 先不释放灵魂，每 3 秒接受一次复活请求，最多 RES_WAIT_MAX 秒。
    返回 True 表示还在等（这一 tick 用掉了）。"""
    if party is None:
        return False
    t0 = getattr(m, "_res_wait_t", 0)
    if not t0 or time.time() - t0 > RES_WAIT_MAX + 120:     # 新的一次死亡（P93：等待上限可能延到 +60）
        m._res_extra = False
        rez = [x for x in party.members if x is not m and _can_res_safe(x)
               and dist(x.pos, m.pos) < 80]
        if not rez:
            return False
        m._res_wait_t = t0 = time.time()
        log(m.a, f"倒地，{rez[0].name} 会复活术，先等 {RES_WAIT_MAX} 秒不释放灵魂")
    rc = getattr(party, "_res_clear", None)
    hunt_t = getattr(party, "_hunt_t", 0)
    # P93 第 2 条：队长在清尸体旁的怪时继续等，最多再等 60 秒
    if (rc and time.time() - rc[1] < 90) or time.time() - hunt_t < 20:
        m._res_extra = True
    limit = RES_WAIT_MAX + (60 if getattr(m, "_res_extra", False) else 0)
    if time.time() - t0 > limit:
        m._res_extra = False
        return False
    if not any(_can_res_safe(x) for x in party.members if x is not m):
        log(m.a, "能复活我的队友也倒了 / 进了战斗，释放灵魂")
        m._res_wait_t = time.time() - RES_WAIT_MAX - 1
        return False
    m.a.call("accept_resurrect")
    if (m.status().get("life") or {}).get("state") == "alive":
        log(m.a, "队友复活了我，不用跑尸")
        m._res_wait_t = 0
        m._post_res = True
        return True
    time.sleep(3)
    return True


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


def _aggro_r(mob_lv, my_lv):
    return max(5, min(45, AGGRO_BASE + (mob_lv or my_lv) - my_lv)) + AGGRO_PAD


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


def _plan_res_spot(mem, corpse, here):
    """在尸体 RES_SAFE_R 码内采样，返回 (复活点, 余量, 怪列表)。余量 ≥0 表示在所有怪警戒圈外。"""
    c = (corpse["x"], corpse["y"], corpse.get("z") or here[2])
    threats = _threats(mem, c)
    n_base = len(threats)
    # P134 第 3 条：19:55:26 牧师在「警戒圈外」的 [-10373,1092] 复活，离 Dust Devil（19 级游荡，spawndist 45）
    # 刷新点 31 码，19:56:33 又被它打死；B 战士在离 26–29 级营地警戒圈 5 码处复活两次都死。
    # 高级游荡怪按「spawndist + ROAMER_PAD」整片算危险；比自己高 ≥5 级的怪警戒圈外至少再留 RES_HI_PAD 码
    my = getattr(mem, "level", 1) or 1
    try:
        for e in mem.look(limit=60):
            if e.get("kind") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile" \
                    and (e.get("level") or 0) >= my + _danger0.ROAMER_ABOVE and e.get("pos") \
                    and _math.dist(e["pos"][:2], c[:2]) <= 90:
                threats.append((e["pos"][0], e["pos"][1], _aggro_r(e.get("level"), my) + RES_HI_PAD))
    except Exception:   # noqa: BLE001
        pass
    try:
        mp = (mem.st or {}).get("map", 0)
        for s in _danger0.roamers_near(mp, c, my + _danger0.ROAMER_ABOVE):
            threats.append((s[0], s[1], s[4] + _danger0.ROAMER_PAD))
        for s in _danger0.spawns_near(mp, c, 75):
            if (s[3] or 0) >= my + _danger0.ROAMER_ABOVE:
                threats.append((s[0], s[1], _aggro_r(s[3], my) + RES_HI_PAD))
    except Exception:   # noqa: BLE001
        pass
    cands = [c] + [(c[0] + r * _math.cos(k * _math.pi / 8), c[1] + r * _math.sin(k * _math.pi / 8), c[2])
                   for r in (12, 24, RES_SAFE_R) for k in range(16)]
    best = max(cands, key=lambda q: (min(_margin(q, threats), 15.0), -_math.dist(q[:2], here[:2])))
    mem._res_hi_block = _margin(best, threats[n_base:]) < 0     # P134：挑不到点是因为高级怪 / 游荡怪
    return best, _margin(best, threats), threats


def _plan_escape(mem, spot, threats):
    """复活前（灵魂站在复活点）规划撤离点：背离怪群方向，45–100 码，服务器寻路能走通、不过悬崖 / 不下水，
    终点和路线中点都在警戒圈外（含视野外的刷新点）。返回 (x, y, z) 或 None。"""
    near = [t for t in threats if _math.dist(t[:2], spot[:2]) < 70] or threats
    if near:
        cx, cy = sum(t[0] for t in near) / len(near), sum(t[1] for t in near) / len(near)
        base = _math.atan2(spot[1] - cy, spot[0] - cx)
    else:
        base = 0.0
    tried = 0
    for d in ESCAPE_DIST:
        for da in (0, 30, -30, 60, -60, 90, -90):
            a = base + _math.radians(da)
            q = (spot[0] + d * _math.cos(a), spot[1] + d * _math.sin(a), spot[2])
            mid = ((spot[0] + q[0]) / 2, (spot[1] + q[1]) / 2, spot[2])
            allt = threats + _threats(mem, q, 80, use_db=True, ents=[])
            if _margin(q, allt) < 0 or _margin(mid, [t for t in allt if _math.dist(t[:2], spot[:2]) > 15]) < -8:
                continue
            tried += 1
            if tried > 8:
                return None
            try:
                plan = mem.a.call("path_plan", x=q[0], y=q[1], z=q[2])
            except Exception:   # noqa: BLE001
                continue
            if not isinstance(plan, dict) or plan.get("status") != "complete":
                continue
            cps = plan.get("checkpoints") or []
            if _lib.has_cliff(cps) or _lib.water_dip(cps, spot, q) or (plan.get("total_yd") or 0) > d * 1.8:
                continue
            e = plan.get("actual_end") or {}
            return (e.get("x", q[0]), e.get("y", q[1]), e.get("z", q[2]))
    return None


def _escape_burst(m, ents, first=False):
    """撤离时放一轮保命技能：自身加速 / 消失，近身的怪群控（≥1 只 10 码内），单只追兵的定身 / 减速 / 变形。"""
    sp = ESCAPE_SPELLS.get(m.cls) or {}
    hostile = [e for e in ents if e.get("kind") == "creature" and e.get("alive", True)
               and e.get("reaction") == "hostile"]
    att_ids = {a.get("id") for a in (m.st.get("attacker_details") or [])}
    chasers = [e for e in hostile if e.get("id") in att_ids] or \
        [e for e in hostile if (e.get("distance") or 99) <= 10]
    used = []
    if m.cls == "rogue" and first and not m.st.get("combat"):
        n = T.try_cast(m, ["Stealth"])            # 还没被发现：潜行走出去
        if n:
            used.append(n)
    if m.st.get("combat") or first:
        selfs = [s for s in sp.get("self", []) if not (s == "Vanish" and not m.st.get("combat"))]
        n = T.try_cast(m, selfs)
        if n:
            used.append(n)
    if any((e.get("distance") or 99) <= 10 for e in chasers):
        n = T.try_cast(m, sp.get("near", []))
        if n:
            used.append(n)
    if len(chasers) == 1 and chasers[0].get("id"):
        n = T.try_cast(m, sp.get("target", []), chasers[0]["id"])
        if n:
            used.append(n)
    return used


def _run_escape(m, start, esc):
    """复活后立即撤离：往撤离点跑，途中按需放保命技能；到了还在战斗就再背离追兵跑一段。
    脱战后坐下回血回蓝（_post_res 交给 post_res_recover）。返回 True = 已脱战。"""
    t0 = time.time()
    target = esc
    first = True
    log(m.a, f"[撤离] 复活后往撤离点 {[round(v) for v in target[:2]]} 跑"
             f"（{round(_math.dist(start[:2], target[:2]))} 码），脱战后再恢复")
    m.a.call("move_to", x=target[0], y=target[1], z=target[2])
    last_burst = 0.0
    while time.time() - t0 < ESCAPE_TIMEOUT:
        time.sleep(1.0)
        st = m.status() or {}
        if (st.get("life") or {}).get("state") not in (None, "alive"):
            return False
        p = st.get("pos") or {}
        here = (p.get("x", 0), p.get("y", 0), p.get("z", 0))
        if first or (st.get("combat") and time.time() - last_burst > 2.5):
            try:
                ents = m.look(limit=40)
            except Exception:   # noqa: BLE001
                ents = []
            used = _escape_burst(m, ents, first)
            if used:
                log(m.a, f"[撤离] 放 {'/'.join(used)}")
                m.a.call("move_to", x=target[0], y=target[1], z=target[2])   # 技能可能打断移动
            first = False
            last_burst = time.time()
        if _math.dist(here[:2], target[:2]) <= 6:
            if not st.get("combat"):
                log(m.a, f"[撤离] 到撤离点，已脱战（{round(time.time() - t0)} 秒），坐下恢复")
                return True
            att = [a.get("pos") for a in (st.get("attacker_details") or []) if a.get("pos")]
            if att:
                cx, cy = sum(q[0] for q in att) / len(att), sum(q[1] for q in att) / len(att)
                a = _math.atan2(here[1] - cy, here[0] - cx)
            else:
                a = _math.atan2(here[1] - start[1], here[0] - start[0])
            target = (here[0] + 35 * _math.cos(a), here[1] + 35 * _math.sin(a), here[2])
            m.a.call("move_to", x=target[0], y=target[1], z=target[2])
    st = m.status() or {}
    ok = not st.get("combat")
    log(m.a, f"[撤离] 跑了 {ESCAPE_TIMEOUT} 秒{'，已脱战' if ok else '还在战斗，交给战斗逻辑'}")
    return ok


def _after_res_durability(mem):
    """复活后看耐久：最低的低于 DUR_REPAIR_AFTER 或有坏的就让队长马上带去修（不等每 5 分钟的 15% 检查）。"""
    lo = durability_min(mem, fresh=True)
    if lo < DUR_REPAIR_AFTER or getattr(mem, "_dur_broken", 0):
        if not getattr(mem, "_repair_now", False):
            log(mem.a, f"[耐久] 复活后最低耐久 {round(lo * 100)}%，{getattr(mem, '_dur_broken', 0)} 件已坏，"
                       f"尽快回城修理")
        mem._repair_now = True


def _clear_corpse_foes(party, rez, ghost):
    """P219b：救灵魂时 res_party 因「尸体旁有敌对怪」放弃（它记了 party._res_clear）：队长和 hp≥70% 的队友
    （不含放复活术的人和灵魂）走到尸体旁，把尸体 30 码内的敌对怪打掉。最多 3 人、最多打 4 只、整个动作 ≤150 秒。
    返回 True 表示去清过了（调用方再试一次复活）。"""
    rc = getattr(party, "_res_clear", None)
    if not rc or time.time() - rc[1] > 30:
        return False
    cp = T._cpos(ghost)
    helpers = [x for x in party.members if x is not ghost and x is not rez
               and (x.st.get("life") or {}).get("state") == "alive" and x.st.get("hp_pct", 100) >= 70]
    helpers.sort(key=lambda x: (x is not party.leader, x.cls not in ("warrior", "paladin")))
    helpers = helpers[:3]
    if not helpers:
        return False
    log(party.leader.a, f"[P219b] {ghost.name} 尸体旁有怪挡着复活，{'/'.join(x.name for x in helpers)} 去尸体处清怪")
    t0 = time.time()
    got = party.grab_followers()
    try:
        for h in helpers:
            h.status()
            if _math.dist(h.pos[:2], cp[:2]) > 35:
                _lib_goto(h.a, cp[0], cp[1], cp[2], tol=25, timeout=70)
        killed = 0
        while killed < 4 and time.time() - t0 < 150:
            lead = helpers[0]
            lead.status()
            foes = [e for e in lead.look(limit=50) if e.get("kind") == "creature" and e.get("alive", True)
                    and e.get("reaction") == "hostile" and e.get("pos")
                    and _math.dist(e["pos"][:2], cp[:2]) < 30 and not e.get("elite")]
            if not foes:
                break
            f = min(foes, key=lambda e: e.get("distance") or 99)
            lead.fight(f["id"], timeout=45)
            killed += 1
    except Exception as ex:   # noqa: BLE001
        log(party.leader.a, "[P219b] 清怪出错：", repr(ex)[:100])
    finally:
        party.release(got)
    party._res_clear = None
    return True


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


def _handle_death_impl(self):
    """Dead → release. Ghost → corpse run; if the corpse can't be reached (height gap / repeated
    failures), resurrect at the nearest graveyard's Spirit Healer instead."""
    life = self.st.get("life", {})
    state = life.get("state")
    if state == "dead":
        self._needs_repair = True
        log(self.a, "死亡 —— 释放灵魂")
        self.a.call("release_spirit")
        self._corpse_fails = 0
        self._corpse_waits = 0
        self._death_checked = False
        self._healer_goal = None                 # P115：本次死亡选定的灵魂医者（定死到走到为止）
        self._healer_goal_reset = False
        self._ghost_since = time.time()
        time.sleep(3)
        sp = (self.status() or {}).get("pos") or {}
        self._ghost_spawn = (sp.get("x", 0), sp.get("y", 0)) if sp else None   # 灵魂出现的墓地
        return True
    if state not in ("ghost", "spirit"):
        self._healer_goal = None
        self._ghost_since = None
        return False
    # P84 第 3 条：灵魂医者复活后 status 还没刷新，又跑了一遍死亡流程（「尸体够不到（高度差 99）」）
    if time.time() - getattr(self, "_healer_res_t", 0) < 20:
        time.sleep(2)
        self.status()
        return True
    st = self.status()
    corpse = (st.get("life") or {}).get("corpse") or {}
    p = st.get("pos") or {}
    fails = getattr(self, "_corpse_fails", 0)
    gap = abs((corpse.get("z") or 0) - (p.get("z") or 0)) if corpse else 99
    # P115 第 3 条：灵魂状态超过 10 分钟写一条原因（15:46–16:14 潜行者灵魂来回跑 28 分钟没人看见）
    # 热更新前就已经是灵魂的（没有 _ghost_since）按已满 10 分钟算：16:2x 潜行者已是灵魂 35 分钟以上
    gs = getattr(self, "_ghost_since", None) or (time.time() - 600)
    self._ghost_since = gs
    ghost_min = (time.time() - gs) / 60
    if ghost_min >= T.STRANDED_GHOST_MIN:
        # P219：灵魂跑了 15 分钟还没复活（卡在走不出的山脊），队里牧师 / 圣骑会去尸体处放复活术；
        # 这里每个 tick 接受一次复活请求，复活后恢复正常流程
        try:
            self.a.call("accept_resurrect")
            if (self.status().get("life") or {}).get("state") == "alive":
                log(self.a, f"[P219] 灵魂 {round(ghost_min)} 分钟后被队友在尸体处复活，不用再跑")
                self._ghost_since = None
                self._post_res = True
                return True
        except Exception:   # noqa: BLE001
            pass
    if ghost_min >= 3:                            # P346：原来 10 分钟才放弃回尸体，改 3 分钟（灵魂 25 分钟没人管）
        hg = getattr(self, "_healer_goal", None)
        log_every(self.a, "ghostlong", 300,
                  f"[跑尸] {self.name} 灵魂 {round(ghost_min)} 分钟：尸体 "
                  f"{[round(corpse.get('x', 0)), round(corpse.get('y', 0))] if corpse else '无'}，"
                  f"选的灵魂医者 {[round(hg['x']), round(hg['y'])] if hg else '无'}，"
                  f"当前位置 {[round(p.get('x', 0)), round(p.get('y', 0))]}")
        if not hg or ghost_min >= 15:
            fails = 99                            # 不再回尸体：直接去离自己最近的灵魂医者
            if hg and ghost_min >= 15 and not getattr(self, "_healer_goal_reset", False):
                self._healer_goal_reset = True    # 选定的那个 15 分钟还没走到：换离自己最近的
                self._healer_goal = None
    if getattr(self, "_healer_goal", None):
        fails = 99                                # P115 第 1 条：已决定去灵魂医者，中途不再按「去尸体」规划

    def _hostiles_at_corpse():
        # P80 第 3 条：23:17:23 圣骑在尸体处复活，11 秒后又被 19 级 Dust Devil 打死。
        # 比自己高 ROAMER_ABOVE 级以上的敌对怪在尸体 40 码内也算
        try:
            hi_lv = (getattr(self, "level", 1) or 1) + ROAMER_ABOVE
            n = hi = 0
            for e in self.look(limit=60):
                if e.get("kind") != "creature" or not e.get("alive", True) or e.get("reaction") != "hostile":
                    continue
                d = _math.dist(e["pos"][:2], (corpse["x"], corpse["y"]))
                if d < 40 and (e.get("level") or 0) >= hi_lv:
                    n += 1
                    hi += 1
                elif d < 25:
                    n += 1
            return n, hi
        except Exception:   # noqa: BLE001
            return 0, 0
    # P31：同一处 10 分钟内死第 2 次，不再回尸体（复活就被同一群怪围殴）
    last = getattr(self, "_last_death", None)
    if corpse and fails < 2 and not getattr(self, "_death_checked", False):
        self._death_checked = True
        now = time.time()
        # P176(b)：09:43:44 法师在尸体处复活，20 秒后被同一只 Dust Devil 再杀；09:44:42 战士同样。游荡怪不在视野里，
        # _hostiles_at_corpse 看不到。尸体 100 码内 5 分钟已有 ≥2 条死亡记录（含自己这次）就不在尸体处复活
        try:
            _rd5 = _recent_deaths_near(corpse["x"], corpse["y"], 300, 100)
        except Exception:   # noqa: BLE001
            _rd5 = 0
        # P314：尸体在营地危险区（CAMP_ZONES）内、30 分钟内这一带已有死亡记录：首次死亡也算「死亡循环」，去灵魂医者
        try:
            if _rd5 < 2 and _camp_hot(0, (corpse["x"], corpse["y"])) >= 1:
                log(self.a, "[P314] 尸体在营地危险区内且 30 分钟内这一带已有人死过，首次死亡也不在尸体处复活")
                _rd5 = 2
        except Exception:   # noqa: BLE001
            pass
        if _rd5 >= 2:
            if durability_min(self) >= DUR_HEALER_MIN and not getattr(self, "_escape_only", False):
                log(self.a, f"[P176] 尸体 100 码内 5 分钟已有 {_rd5} 条死亡记录（游荡的高级怪还在），不在尸体处复活，去灵魂医者处复活")
                fails = 99
            else:
                log(self.a, f"[P176] 尸体 100 码内 5 分钟已有 {_rd5} 条死亡记录，但最低耐久 "
                            f"{round(durability_min(self) * 100)}%，在尸体旁找安全点或撤离点复活")
                self._escape_only = True
        if last and now - last[0] < 600 and _math.dist(last[1], (corpse["x"], corpse["y"])) < 40:
            try:      # P138 第 2 条：尸体 80 码内已有 ≥3 个热死亡点（营地围殴）时，耐久低也去灵魂医者，别在营地里复活
                _hot_c = sum(1 for d in _danger0.death_spots(self.map) if _math.dist(d[:2], (corpse["x"], corpse["y"])) <= 80)
            except Exception:   # noqa: BLE001
                _hot_c = 0
            # P293：耐久规则不能压过死亡循环。同一营地（170 码内）10 分钟内此前已死 ≥2 次，耐久低也去灵魂医者
            try:
                _p293 = sum(1 for x in getattr(self, "_death_spots", []) if now - x[0] < 600
                            and _math.dist(x[1], (corpse["x"], corpse["y"])) < 170)
            except Exception:   # noqa: BLE001
                _p293 = 0
            if durability_min(self) < DUR_HEALER_MIN and _hot_c >= 3:
                log(self.a, f"10 分钟内在同一处死了第 2 次，尸体 80 码内有 {_hot_c} 个近期死亡点（围殴营地），"
                            f"虽然最低耐久 {round(durability_min(self) * 100)}% 也去灵魂医者复活")
                fails = 99
            elif durability_min(self) < DUR_HEALER_MIN and _p293 >= 2:
                log(self.a, f"[P293] 10 分钟内在这里 170 码内已死 {_p293} 次，虽然最低耐久 "
                            f"{round(durability_min(self) * 100)}% 也去灵魂医者复活（再死一次比再掉 25% 耐久更亏）")
                fails = 99
            elif durability_min(self) < DUR_HEALER_MIN:
                # 用户 2026-11-20：装备耐久已低，灵魂医者再扣 25% 会坏；改为在尸体旁挑安全点 / 规划撤离点复活
                log(self.a, f"10 分钟内在同一处死了第 2 次，但最低耐久 {round(durability_min(self) * 100)}%，"
                            f"不去灵魂医者，在尸体旁找安全点或撤离点复活")
                self._escape_only = True
            else:
                log(self.a, "10 分钟内在同一处死了第 2 次，不回尸体，去灵魂医者处复活")
                fails = 99
        else:
            # P140 重开第 4 条：B 法师 22:22 / 22:24 / 22:26 三次在 Defias 营地方框内死，两次相距 >40 码，「同一处第 2 次」的
            # 判断不成立，每次在警戒圈外 34 码处复活，60–90 秒后又被围死。不管是谁死的，尸体 100 码内 30 分钟已有 ≥3 个
            # 死亡点（含这次）就别在尸体旁复活，去灵魂医者
            try:
                _hot_c = sum(1 for d in _danger0.death_spots(self.map) if _math.dist(d[:2], (corpse["x"], corpse["y"])) <= 100)
            except Exception:   # noqa: BLE001
                _hot_c = 0
            # P290：同一营地 10 分钟内自己已死 ≥2 次（上一次的死亡点在 170 码内），第 3 次直接去灵魂医者
            try:
                _recent_here = sum(1 for x in getattr(self, "_death_spots", []) if now - x[0] < 600
                                   and _math.dist(x[1], (corpse["x"], corpse["y"])) < 170)
            except Exception:   # noqa: BLE001
                _recent_here = 0
            if _recent_here >= 2 and _hot_c < 3:
                log(self.a, f"[P290] 10 分钟内在这里 170 码内已死 {_recent_here} 次，不在尸体旁复活，去灵魂医者处复活")
                fails = 99
            if _hot_c >= 3:
                log(self.a, f"尸体 100 码内有 {_hot_c} 个近期死亡点（围殴营地），不在尸体旁复活，去灵魂医者处复活")
                fails = 99
        self._last_death = (now, (corpse["x"], corpse["y"]))
        self._death_spots = [x for x in getattr(self, "_death_spots", []) if now - x[0] < DEATHLOOP_WIN_S] \
            + [(now, (corpse["x"], corpse["y"]))]
    hostile_near = hostile_hi = 0
    if corpse and fails < 2 and gap >= 20 and \
            _math.dist((p.get("x", 0), p.get("y", 0)), (corpse["x"], corpse["y"])) > 40:
        # P108：高度差原来按「刚释放灵魂时墓地和尸体的高度差」算，墓地多在山上 / 山下，几乎总是 >20，
        # 今天 47 次直接去灵魂医者复活（≥11 级有 1–2 分钟复活虚弱，装备再掉 25% 耐久）。先走到尸体附近再量
        # 2026-11-20 19:18–19:33：战士尸体在 z 212 的山顶，灵魂在 z 59–93 来回走了 15 分钟——_server_goto 12 段 ×
        # 每段 3 次 × 180 秒没有总时限，10 / 15 分钟的「灵魂太久」检查也进不来。限 4 段、每段 60 秒
        goto(self.a, corpse["x"], corpse["y"], corpse["z"], tol=30, timeout=60, max_legs=4)
        p = (self.status() or {}).get("pos") or p
        if isinstance(p, dict):
            gap = abs((corpse.get("z") or 0) - (p.get("z") or 0))
    if corpse and fails < 2 and gap < 20:
        # P31：怪要走到尸体附近才看得到（释放灵魂时人在墓地），先走到 30 码外再看
        if _math.dist((p.get("x", 0), p.get("y", 0)), (corpse["x"], corpse["y"])) > 35:
            goto(self.a, corpse["x"], corpse["y"], corpse["z"], tol=30, timeout=60, max_legs=4)
            p = (self.status() or {}).get("pos") or p
        hostile_near, hostile_hi = _hostiles_at_corpse()
    # 用户 2026-11-20：先在尸体 RES_SAFE_R 码内找所有怪警戒圈外的复活点
    res_spot = esc = None
    if corpse and fails < 2 and gap < 20:
        here = (p.get("x", 0), p.get("y", 0), p.get("z", 0))
        res_spot, res_margin, res_threats = _plan_res_spot(self, corpse, here)
        if res_margin >= 0:
            # P169：08:38 三人在尸体旁有 9–11 只怪、离警戒圈只余 1–9 码处复活，28–90 秒内再死（余量 ≥0 就算安全是错的：
            # 11 只怪的警戒圈会互相重叠、出生点还会走动）。尸体旁敌对怪 ≥RES_CROWD_N 只、或有怪且余量 <RES_MARGIN_MIN 码，
            # 耐久够就走灵魂医者；耐久低（去灵魂医者会再扣 25%）才维持原来的警戒圈外复活
            if hostile_near and (hostile_near >= RES_CROWD_N or (hostile_near >= 3 and res_margin < RES_MARGIN_MIN)) \
                    and durability_min(self) >= DUR_HEALER_MIN and not getattr(self, "_escape_only", False):
                log(self.a, f"[P169] 尸体旁有 {hostile_near} 只敌对怪，警戒圈外余量只有 {round(res_margin)} 码，"
                            f"不在尸体旁复活，去灵魂医者处复活")
                hostile_hi = max(1, hostile_near)
                res_spot = None
            else:
                if hostile_near:
                    log(self.a, f"尸体旁有 {hostile_near} 只敌对怪，在警戒圈外的 {[round(v) for v in res_spot[:2]]}"
                                f"（离尸体 {round(_math.dist(res_spot[:2], (corpse['x'], corpse['y'])))} 码，"
                                f"离最近的警戒圈 {round(res_margin)} 码）复活")
                hostile_near = hostile_hi = 0
        else:
            dmin = durability_min(self)
            healer_ok = dmin >= DUR_HEALER_MIN and not getattr(self, "_escape_only", False)
            if healer_ok and getattr(self, "_res_hi_block", False) and not hostile_hi:
                # P134 第 3 条：尸体旁每个点都在高级游荡怪范围 / 高级怪警戒圈 20 码内，耐久够就去灵魂医者
                log(self.a, "尸体旁的复活点都在高级游荡怪范围或高级怪警戒圈 20 码内，去灵魂医者复活")
                hostile_hi = max(1, hostile_near)
                hostile_near = max(1, hostile_near)
            # 普通怪且耐久还够时先等它们走开；耐久低 / 高级怪 / 已等够：规划撤离点
            if healer_ok and hostile_near and not hostile_hi and (getattr(self, "level", 1) or 1) >= 11 \
                    and getattr(self, "_corpse_waits", 0) < CORPSE_WAIT_MAX:
                pass                                  # 走下面原来的等待分支
            elif not healer_ok or not hostile_hi:
                if _math.dist(here[:2], res_spot[:2]) > 4:
                    goto(self.a, *res_spot, tol=3, timeout=30, max_legs=2)
                p = (self.status() or {}).get("pos") or p
                here = (p.get("x", 0), p.get("y", 0), p.get("z", 0))
                esc = _plan_escape(self, here, res_threats)
                if esc or not healer_ok:
                    if not esc:                       # 耐久低：灵魂医者会再扣 25%，就算没有好撤离点也背离怪群跑
                        near = [t for t in res_threats if _math.dist(t[:2], here[:2]) < 70] or res_threats
                        cx = sum(t[0] for t in near) / max(1, len(near))
                        cy = sum(t[1] for t in near) / max(1, len(near))
                        a_ = _math.atan2(here[1] - cy, here[0] - cx) if near else 0.0
                        esc = (here[0] + 60 * _math.cos(a_), here[1] + 60 * _math.sin(a_), here[2])
                    log(self.a, f"尸体旁找不到警戒圈外的复活点（最好的点还差 {round(-res_margin)} 码），"
                                f"在 {[round(v) for v in here[:2]]} 复活后撤到 {[round(v) for v in esc[:2]]}"
                                f"（最低耐久 {round(dmin * 100)}%，{'不用' if not healer_ok else '不必去'}灵魂医者）")
                    res_spot = here
                    hostile_near = hostile_hi = 0
    waits = getattr(self, "_corpse_waits", 0)
    # P109 第 2 条：装备已经快坏（_repair_now）时灵魂医者复活还要再掉 25% 耐久，多等几次让怪走开
    wmax = CORPSE_WAIT_MAX_BROKEN if getattr(self, "_repair_now", False) else CORPSE_WAIT_MAX
    if hostile_near and not hostile_hi and (getattr(self, "level", 1) or 1) >= 11 and waits < wmax:
        # P84 第 1 条：≥11 级在灵魂医者处复活有复活虚弱，尸体旁只是上限内的普通怪就先等它们走开
        self._corpse_waits = waits + 1
        log(self.a, f"尸体旁有 {hostile_near} 只普通怪，等 {CORPSE_WAIT} 秒再看（{waits + 1}/{wmax}），"
                    f"灵魂医者复活有复活虚弱")
        time.sleep(CORPSE_WAIT)
        return True
    if hostile_near:
        log(self.a, f"尸体旁有 {hostile_near} 只敌对怪，不回尸体，去灵魂医者处复活")
        fails = 99
    if corpse and fails < 2 and gap < 20:
        if res_spot:
            goto(self.a, *res_spot, tol=3, timeout=60, max_legs=4)
            _pp = (self.status() or {}).get("pos") or {}
            if _math.dist((_pp.get("x", 0), _pp.get("y", 0)), (corpse["x"], corpse["y"])) > 37:
                goto(self.a, corpse["x"], corpse["y"], corpse["z"], tol=8, timeout=60, max_legs=4)
        else:
            goto(self.a, corpse["x"], corpse["y"], corpse["z"], tol=8, timeout=180)
        for _ in range(4):
            r = self.a.call("reclaim_corpse")
            if self.status().get("life", {}).get("state") == "alive":
                log(self.a, "已在尸体处复活")
                self._post_res = True
                self._death_checked = False
                self._corpse_waits = 0
                self._escape_only = False
                if esc:
                    _sp = self.st.get("pos") or {}
                    _run_escape(self, (_sp.get("x", 0), _sp.get("y", 0), _sp.get("z", 0)), esc)
                _after_res_durability(self)
                return True
            time.sleep(6)
        self._corpse_fails = fails + 1
        return True
    # 尸体够不到：去墓地灵魂医者处复活
    h = getattr(self, "_healer_goal", None) or _pick_healer(self, st.get("map", 0), p)
    if not h:
        return True
    if not getattr(self, "_healer_goal", None):
        self._healer_goal = h
        log(self.a, f"尸体够不到（高度差 {round(gap)}），去墓地灵魂医者处复活 ({round(h['x'])},{round(h['y'])})")
    # P346：灵魂卡在墓地出生点的导航网格孤岛里（15:11 起三人停在 (-9400,-1892,113)，goto 每次 0 位移，37 分钟没复活）。
    # 位置 8 码内不动满 120 秒：先向前跳 3 次，还是没动就用服务器的 unstuck（灵魂可用，10 分钟一次，最后手段）
    try:
        _gp = (p.get("x", 0), p.get("y", 0))
        _gs = getattr(self, "_ghost_stuck", None)
        if _gs is None or _math.dist(_gs[0], _gp) > 8 or _math.dist(_gp, (h["x"], h["y"])) <= 30:
            self._ghost_stuck = (_gp, time.time())
        elif time.time() - _gs[1] >= 120:
            log(self.a, f"[P346] 灵魂在 {[round(v) for v in _gp]} 不动 {round(time.time() - _gs[1])} 秒（离灵魂医者 "
                        f"{round(_math.dist(_gp, (h['x'], h['y'])))} 码），先向前跳")
            for _ in range(3):
                self.a.call("jump", mode="forward")
                time.sleep(1.5)
            _p2 = (self.status() or {}).get("pos") or {}
            if _math.dist((_p2.get("x", 0), _p2.get("y", 0)), _gp) <= 8:
                _r = self.a.call("unstuck")
                log(self.a, f"[P346] 跳了 3 次还在原地，用 unstuck：{str(_r)[:160]}")
            self._ghost_stuck = ((_p2.get("x", 0), _p2.get("y", 0)), time.time())
    except Exception as ex:   # noqa: BLE001
        log_every(self.a, "p346stuck", 300, f"[P346] 灵魂脱困出错：{repr(ex)[:80]}")
    goto(self.a, h["x"], h["y"], h["z"], tol=6, timeout=120)
    ent = next((e for e in self.look(limit=40) if "spirit_healer" in (e.get("roles") or [])
                or e.get("name") == "Spirit Healer"), None)
    if ent:
        goto(self.a, *ent["pos"], tol=3)
        r = self.a.call("resurrect_at_spirit_healer", target=ent["id"])
        # P218：21:41:18 返回 ERR too far from the spirit healer (15 yd)，bot 当成复活成功，三人到 21:44 仍是死的。
        # 报「too far」就走到灵魂医者脚边（tol=2）重试，最多 3 次；还不行就不当作复活，下个 tick 再来
        _tries = 0
        while isinstance(r, dict) and "too far" in str(r.get("error", "")).lower() and _tries < 3:
            _tries += 1
            log(self.a, f"[P218] 灵魂医者复活被拒：{str(r.get('error'))[:60]}，走近重试（第 {_tries} 次）")
            goto(self.a, *ent["pos"], tol=2, timeout=30)
            time.sleep(1)
            r = self.a.call("resurrect_at_spirit_healer", target=ent["id"])
        if isinstance(r, dict) and r.get("error"):
            log(self.a, "灵魂医者复活失败:", str(r)[:100], "，下个 tick 再试")
            time.sleep(2)
            return True
        log(self.a, "灵魂医者复活:", str(r)[:100])
        self._corpse_fails = 0
        self._corpse_waits = 0
        self._post_res = True
        self._healer_res_t = time.time()
        dur = res_sick_duration(getattr(self, "level", 1))
        if dur:
            self._res_sick_until = time.time() + dur
            log(self.a, f"复活虚弱 {round(dur / 60)} 分钟，期间不开怪")
        time.sleep(2)
        self.status()
        self._escape_only = False
        # 用户 2026-11-22「下午 3 点后为啥升级这么慢」：18:11–19:55 四人死在暮色森林乌鸦岭墓地一带 200 多次。
        # 灵魂医者 (-10602,294) 本身就在 23–26 级 Skeletal Horror 的游荡范围里，每次复活出来几秒就被打死，
        # 撤退也撤不出去。复活点 100 码内 10 分钟有 ≥3 次死亡、或身边 40 码有高级/稀有怪时，复活后立刻炉石，
        # 读条期间锁住本线程（不移动、不撤退），炉石点和队伍一样（哨兵岭）
        try:
            _p = self.pos
            _n = _recent_deaths_near(_p[0], _p[1], secs=600, r=100)
            _ents = self.look(limit=40)
            _pt = getattr(self, "_party", None)
            _hot = [e for e in _ents if T.hostile_alive(e) and (e.get("distance") or 99) <= 40 and _strong_mob(_pt, e, _ents)]
            if (_n >= 3 or _hot) and not _hearth_blocked(self.a):
                log(self.a, f"[复活点危险] 灵魂医者旁 10 分钟死了 {_n} 次"
                            + (f"、40 码内有 {_hot[0].get('name')}（{_hot[0].get('level')} 级）" if _hot else "")
                            + "，复活后立刻炉石离开")
                self._no_attack_until = time.time() + 14
                self.a._no_attack_until = time.time() + 14
                self._cast_busy = time.time() + 12          # 队长的 start_follow 看到就不给他开跟随（会打断读条）
                self._busy_until = time.time() + 12
                _r = self.a.call("use_item", item="Hearthstone")
                if not (isinstance(_r, dict) and _r.get("error")):
                    time.sleep(11)                     # 炉石读条 10 秒：这期间不做任何动作
                    self.status()
                    self._hearth_escape_t = time.time()
                    return True
                log(self.a, f"[复活点危险] 炉石用不了：{str(_r)[:80]}")
        except Exception as ex:   # noqa: BLE001
            log_every(self.a, "res_hearth_err", 300, f"[复活点危险] 出错：{repr(ex)[:80]}")
        _after_res_durability(self)
    return True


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


def _recent_deaths_near(x, y, secs=300, r=100):
    """P176(b)：deaths.jsonl 里最近 secs 秒内、离 (x, y) r 码内的死亡记录数（同一进程时区，time 为本地时间）。"""
    now = time.time()
    n = 0
    with open(DEATHS, encoding="utf-8") as f:
        lines = f.readlines()[-60:]
    for ln in lines:
        try:
            rec = _json.loads(ln)
            t = time.mktime(time.strptime(rec["time"], "%Y-%m-%d %H:%M:%S"))
            p = rec.get("pos") or []
        except Exception:   # noqa: BLE001
            continue
        if 0 <= now - t <= secs and len(p) >= 2 and _math.dist((p[0], p[1]), (x, y)) <= r:
            n += 1
    return n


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


def _death_cause(hist, st):
    recent = [x for x in hist if time.time() - x["t"] < 60]
    att = {}
    for x in recent:
        for name, d in x["att"]:
            if d <= 60:
                att[name] = att.get(name, 0) + 1
    if not att:                     # nothing in the last minute: whoever had us in combat last
        for x in reversed(hist[-20:]):
            if x["att"]:
                att = {name: 1 for name, _d in x["att"]}
                break
    if recent and any(x.get("swim") for x in recent[-5:]):
        return "溺水" if not att else f"水中被击杀：{', '.join(att)}"
    zs = [x["z"] for x in recent[-6:] if x.get("z") is not None]
    if zs and max(zs) - zs[-1] > 15 and not att:
        return f"摔死（高度下降 {round(max(zs) - zs[-1])} 码）"
    if att:
        n = max((len([a for a in x["att"] if a[1] <= 40]) for x in recent), default=0)
        tag = "，被围攻" if n >= 2 else ""
        return f"被 {', '.join(att)} 击杀{tag}"
    if recent and all(not x.get("combat") for x in recent) and len(recent) >= 3:
        return "未知（死前一分钟没有战斗记录：可能是离线/掉线期间死亡）"
    if len(recent) <= 1:
        return "未知（死前没有状态记录：可能在掉线或长时间等待中死亡）"
    return "未知"


def _record_death(m, st, late=False):
    party = getattr(m, "_party", None)
    m._death_rec_t = time.time()
    lvl = st.get("level_num")
    recent_att = [a for x in getattr(m, "_hist", [])[-10:] for a in x["att"]]
    names = {a[0] for a in recent_att}
    _guess = None
    if not names:
        # P192：13:01:50 Linyeshthree 死前一分钟没有战斗记录、attackers 空。先看尸体 30 码内活着的敌对怪，
        # 再看队伍登记的高级/稀有怪出没点（30 分钟内 120 码内），给个推断来源，不留空
        try:
            _p = (getattr(m, "_hist", [{}])[-1] or {}).get("pos") or st.get("pos")
            if isinstance(_p, dict):
                _p = (_p["x"], _p["y"])
            if _p:
                _es = [e for e in m.look(limit=40) if e.get("alive", True) and e.get("reaction") == "hostile"
                       and e.get("pos") and dist(_p[:2], e["pos"][:2]) <= 30]
                if _es:
                    names = {e.get("name") for e in _es if e.get("name")}
                    _guess = "尸体 30 码内的敌对怪"
        except Exception:   # noqa: BLE001
            pass
    if not names and party:
        try:
            _p = (getattr(m, "_hist", [{}])[-1] or {}).get("pos") or st.get("pos")
            if isinstance(_p, dict):
                _p = (_p["x"], _p["y"])
            _now = time.time()
            _ss = [s for s in getattr(party, "_strong_spots", []) if s[1] > _now and _p and dist(s[0][:2], _p[:2]) <= 120]
            if _ss:
                names = {s[2] for s in _ss if s[2]}
                _guess = "队伍登记的高级/稀有怪出没点 120 码内"
        except Exception:   # noqa: BLE001
            pass
    lv = {}
    if party:
        for e in m.look(limit=40) if False else []:
            pass
    rec = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"), "name": m.name, "cls": m.cls, "level": lvl,
        "zone": st.get("zone"), "map": st.get("map"), "pos": (getattr(m, "_hist", [{}])[-1] or {}).get("pos"),
        "cause": _death_cause(getattr(m, "_hist", []), st),
        "attackers": sorted(names),
        # 死前 10 秒内最大的位置跳变（击飞检测，验收：≥10 码的次数 → 0）
        "jump_10s": max([x.get("jump", 0) for x in getattr(m, "_hist", []) if time.time() - x["t"] < 10] or [0]),
        "hp_last_30s": [x["hp"] for x in getattr(m, "_hist", []) if time.time() - x["t"] < 60],
        "events": [e for t, e in getattr(m, "_evhist", []) if time.time() - t < 45][-15:],
        "focus_quest": getattr(party, "focus", None) if party else None,
        "route_step": getattr(party, "route_i", None) if party else None,
        "party": [{"name": x.name, "hp": x.st.get("hp_pct"), "state": (x.st.get("life") or {}).get("state"),
                   "dist": round(dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"]))) if x.st.get("pos") else None}
                  for x in (party.members if party else []) if x is not m],
    }
    if late:
        rec["late"] = True
    if _guess and names:
        rec["attackers_guess"] = _guess              # P192：attackers 是推断出来的，不是战斗记录
        rec["cause"] = f"推断：{', '.join(sorted(names))}（{_guess}）；{rec['cause']}"
    with open(DEATHS, "a", encoding="utf-8") as f:
        f.write(_json.dumps(rec, ensure_ascii=False) + "\n")
    log(m.a, f"[死亡记录] {rec['cause']}（lv{lvl} {rec['zone']}）{'[补记]' if late else ''}")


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
KEEP_WORDS = ("Hearthstone", "Bandage")   # P85：绷带是战后回血用的，清包不卖
# P87：清包卖掉 Skinning Knife / Blacksmith Hammer，几分钟后又「全队去买专业工具」。专业工具一律保留
# （只有学了专业才会买，所以背包里有就是在用的）
TOOL_KEEP = tuple(P.TOOLS.values()) + ("Fishing Pole",)
QUEST_KEEP = set()
# 用户规则（2026-11-20）：贝壳这类右键能打开的物品（开出蚌肉、珍珠等）要先打开，不能直接卖。
# 清单从 classic.db 导出：Flags&4（有战利品）、lockid=0（不用开锁）、有 item_loot_template、非任务物品
OPENABLE = {int(k): v for k, v in _json.load(open(_os.path.join(_os.path.dirname(__file__), "openable.json"))).items()}
OPEN_FREE_MIN = 2          # 打开前至少留 2 格（蚌肉 + 珍珠）
_open_fail = {}            # (name, item_id) -> 失败次数；连续 3 次打不开就不再试，交给清包按普通物品处理


def open_containers(m):
    """把背包里能打开的物品（贝壳、补给箱、钱袋……）逐个打开。战斗中不开。返回打开的个数。"""
    if m.st.get("combat"):
        return 0
    inv = m.bag_items()
    todo = [it for it in inv.get("items", []) if it["id"] in OPENABLE and _open_fail.get((m.name, it["id"]), 0) < 3]
    if not todo:
        return 0
    free = inv.get("slots_free", 0)
    opened, got = 0, []
    for it in todo:
        for _ in range(it.get("count") or 1):
            if free < OPEN_FREE_MIN:
                log_every(m.a, "openfull", 600, f"[背包] 有 {it['name']} 要打开，但只剩 {free} 格，先清包再开")
                break
            before = {i["id"]: i.get("count") or 1 for i in m.bag_items().get("items", [])}
            r = m.a.call("use_item", item=it["id"])
            if isinstance(r, dict) and r.get("loot_id"):
                # api 0.0.1.001916 起（benilla#45）：打开只是打开，要再 loot {target: loot_id} 才把东西拿进背包
                r2 = m.a.call("loot", target=r["loot_id"])
                if isinstance(r2, dict) and r2.get("error"):
                    r = r2
            time.sleep(1.5)
            after_inv = m.bag_items()
            after = {i["id"]: i.get("count") or 1 for i in after_inv.get("items", [])}
            err = r.get("error") if isinstance(r, dict) else None
            if err or after.get(it["id"], 0) >= before.get(it["id"], 0):
                k = (m.name, it["id"])
                _open_fail[k] = _open_fail.get(k, 0) + 1
                log(m.a, f"[背包] 打开 {it['name']} 没成功（第 {_open_fail[k]} 次）：{str(err or r)[:120]}")
                break
            opened += 1
            _open_fail.pop((m.name, it["id"]), None)
            names = {i["id"]: i["name"] for i in after_inv.get("items", [])}
            got += [f"{names.get(i, i)}×{c - before.get(i, 0)}" for i, c in after.items() if c > before.get(i, 0)]
            free = after_inv.get("slots_free", free)
    if opened:
        log(m.a, f"[背包] 打开 {opened} 个可开启物品，得到：{'、'.join(got)[:160] or '（没有新东西）'}")
    return opened


def _quest_items(m):
    names = set()
    for q in Q.quest_log(m):
        for o in q.get("objectives_progress") or []:
            if o.get("type") == "collect" and o.get("name"):
                names.add(o["name"])
    return names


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


def _bank_junk(mem, iid, name=None):
    """用户 2026-11-22「不要在银行里存垃圾」：灰色物品、没人会的配方用不上的材料都算垃圾（不存，卖掉）。
    配方、绿色及以上、附魔棒不算。"""
    import items as I
    if name and P._recipe_prof(name):
        return False
    if name and (tool_family(name) or MAT.category(name)):
        return False                     # 专业工具、布/矿/草/皮/附魔材料不是垃圾
    inf = I.info(mem.a, iid) or {}
    q = inf.get("quality_id")
    if q is None:
        return False                     # 查不到：不乱动
    if q >= 2:
        return False
    if q == 0:
        return True
    # 用户 2026-11-22「素材暂时用不上也存银行」：白色材料不算垃圾（以后可能学专业 / 交给别人用），只有灰色算
    return False


FOOD_KEEP = 20          # 用户 2026-11-22「过多的食物也存银行」，2026-11-23「有一组食物就够了」：身上留一组（20 个）吃的，多出来的整组存银行
DRINK_KEEP = 40         # 喝的（用法力的职业）仍留 40 个
FOOD_LOW = 10           # 身上吃的 / 喝的少于这个数、银行快照里有，就取出来


def _food_kind(it, inf):
    """'food' / 'drink' / None。魔法制造的（Conjured，下线就消失）不算。"""
    n = it.get("name", "")
    if n.startswith("Conjured") or (inf or {}).get("class") != "consumable":
        return None
    if any(w in n for w in C.DRINK_WORDS):
        return "drink"
    if any(w in n for w in C.FOOD_WORDS):
        return "food"
    return None


def _food_surplus(mem):
    """身上多出来的食物 / 饮料组（物品 id 列表，同一种有几组就出现几次）：高等级的、数量多的组先留，留够 FOOD_KEEP 个。
    不用法力的职业饮料一组都不留。"""
    import items as I
    groups = {"food": [], "drink": []}
    for it in mem.bag_items().get("items", []):
        inf = I.info(mem.a, it["id"]) or {}
        k = _food_kind(it, inf)
        if k:
            groups[k].append((inf.get("required_level") or 0, it.get("count") or 1, it["id"]))
    out = []
    for k, g in groups.items():
        keep = FOOD_KEEP if k == "food" else (DRINK_KEEP if mem.cls in C.MANA_CLASSES else 0)
        have = 0
        for lv, cnt, iid in sorted(g, key=lambda t: (-t[0], -t[1])):
            if lv > (mem.level or 1):
                out.append(iid)                         # 还吃不了的：存着
            elif have < keep:
                have += cnt
            else:
                out.append(iid)
    return out


def _food_from_bank(mem):
    """身上吃的 / 喝的不到 FOOD_LOW 个、银行快照里有能吃的：取出来（每种取一次）。"""
    import items as I
    have = {"food": 0, "drink": 0}
    for it in mem.bag_items().get("items", []):
        k = _food_kind(it, I.info(mem.a, it["id"]))
        if k:
            have[k] += it.get("count") or 1
    cr = _crafting()
    names = cr.bank_names(mem)
    out = []
    for iid in cr.bank_mem(mem):
        inf = I.info(mem.a, iid) or {}
        k = _food_kind({"name": names.get(iid, "")}, inf)
        if not k or (k == "drink" and mem.cls not in C.MANA_CLASSES):
            continue
        if have[k] < FOOD_LOW and (inf.get("required_level") or 0) <= (mem.level or 1):
            out.append(iid)
    return out


LINEN_KEEP_STACKS = 2   # 用户 2026-11-25：亚麻布身上留两组给法师练裁缝，多的存银行
LINEN_ID = 2589


def _bank_surplus(mem):
    """多余、现在用不到的材料：只存材料类（trade_goods / reagent 等），不存装备、食物、任务物品。
    留在身上的：自己专业要用的生肉（会做饭）、要交给队友制作者的布/矿/草/皮/附魔材料（MAT.category 认得的）、
    裁缝粗线和布卷、炉石。"""
    import items as I
    keep = _quest_items(mem)
    cook = "Cooking" in (getattr(mem, "_skills", None) or set())
    out = []
    _bag = mem.bag_items().get("items", [])
    # 用户 2026-11-25「多余亚麻布存银行，留两组给法师」：09:20 法师 64/64，其中 11 组亚麻布（209 块），
    # 交 Underbelly Scales / Delivering Daffodils 放不下奖励。亚麻布身上只留最满的 LINEN_KEEP_STACKS 组，其余存银行
    _linen = sorted((it for it in _bag if it["name"] == "Linen Cloth"), key=lambda it: -(it.get("count") or 0))
    out += [it["id"] for it in _linen[LINEN_KEEP_STACKS:]]
    for it in _bag:
        n = it["name"]
        _tf = tool_family(n)
        if _tf == "Rod":
            out.append(it["id"])                       # 用户 2026-11-21：附魔棒存银行（附魔回城才做），不卖
            continue
        if _tf:
            continue                                   # 剥皮刀 / 矿锄 / 铁匠锤 / 鱼竿随身带，不存不卖
        if n in keep or n == "Hearthstone" or n.startswith("Conjured") or n in (THREAD, "Bolt of Linen Cloth", "Bolt of Woolen Cloth"):
            continue
        inf = I.info(mem.a, it["id"]) or {}
        if inf.get("class") not in ("trade_goods", "reagent", "misc", "miscellaneous"):
            continue
        if MAT.category(n):
            continue                                   # 布/矿/草/皮/附魔：交给队里的制作者
        if any(w in n for w in ("Meat", "Rib", "Egg", "Flank", "Haunch", "Wing", "Leg", "Snout", "Fin", "Claw")):
            continue                                   # 生肉：会做饭的自己做；不会的留给队里的厨师，不存银行
        if _bank_junk(mem, it["id"], n):
            continue                                   # 垃圾不存，清包时卖掉
        out.append(it["id"])
    return out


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
    m._town_bank_t = time.time()
    items = [i for i in _bank_surplus(m) if i != LINEN_ID]     # 亚麻布在下面按组数单独存
    put, take = [], []
    try:                                       # 用户 2026-11-20：制作材料看仓库（按记忆，不专门跑去确认）
        _cr = _crafting()
        put, take = _cr.bank_moves(m)
        qn = _quest_items(m)
        put = [i for i in put if not any(it["id"] == i and it["name"] in qn for it in m.bag_items().get("items", []))]
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "bankcraft_err", 1800, f"[银行] 算制作材料出错：{repr(ex)[:80]}")
    items = list(dict.fromkeys(list(items) + list(put)))
    rec_put, rec_take = [], []
    food_put = []
    try:                                       # 用户 2026-11-21：暂时学不了的配方存银行，能学了再取出来学
        rec_put = recipes_to_bank(m)
        rec_take = recipes_from_bank(m)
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
    if not items and not take and not food_put:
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
    n = 0
    for iid in list(items) + list(food_put):
        r = m.a.call("deposit", target=ent["id"], item=str(iid))
        if isinstance(r, dict) and r.get("error"):
            log(m.a, "[银行] 存仓失败:", str(r["error"])[:80])
            break
        n += 1
    got = 0
    for iid in take:
        r = m.a.call("withdraw", target=ent["id"], item=str(iid))
        if isinstance(r, dict) and r.get("error"):
            log(m.a, "[银行] 取材料失败:", str(r["error"])[:80])
            break
        got += 1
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
    out = []
    eq = mem.a.call("equipment")
    worn = {v.get("id") for v in eq.get("slots", {}).values()}
    junk = set(mem.junk_ids())
    for it in mem.bag_items().get("items", []):
        n = it["name"]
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


BAG_STUCK_S = 1800      # 用户 2026-11-25「为什么法师背包满了没有回主城清理」：背包 0 格持续这么久就去银行


def _bag_stuck(party):
    """有人背包 0 空格已持续 ≥BAG_STUCK_S 秒、且有东西能存银行 → 名字列表（满了就记开始时间，有空格就清掉）。"""
    out = []
    now = time.time()
    for x in party.members:
        try:
            if x.bag_items().get("slots_free", 16) > 0:
                x._bagfull_since = None
                continue
            if not getattr(x, "_bagfull_since", None):
                x._bagfull_since = now
            if now - x._bagfull_since >= BAG_STUCK_S and (_bank_surplus(x) or _bankable(x)):
                out.append(x.name)
        except Exception:   # noqa: BLE001
            continue
    return out


BANK_FP_NEAR = 600      # 用户 2026-11-25「去银行用飞行或者炉石」：落地飞行点离银行这么近才算能飞过去


def _bank_via(m, party, bpos):
    """去银行能不能飞 / 炉石过去：返回 ("炉石", 说明) / ("飞行", 说明) / (None, "")。
    炉石：全队炉石都冷却好、炉石点比现在离银行近 HEARTH_GAIN_MIN 码以上、且炉石点离银行 ≤1000 码。
    飞行：全队开过的飞行点里，银行 BANK_FP_NEAR 码内有落地点、另有一个起飞点，折算后比走路省 FLY_MIN_SAVE_FAR 码。
    只做判断，真正的炉石 / 飞行仍由 at_npc → maybe_hearth → maybe_fly 执行。"""
    here = tuple(m.pos[:3])
    d_here = dist(here, bpos)
    try:
        if party.home and not getattr(party, "_hearth_block", None) \
                and all(hearth_left(party, x) <= 0 for x in party.members if _alive(x)) \
                and time.time() - party.hearth_at >= HEARTH_CD:
            d_home = dist(party.home, bpos)
            if d_home <= 1000 and d_home <= d_here - HEARTH_GAIN_MIN \
                    and (party.home_name not in CAPITAL_INNS or d_home <= 400):
                return "炉石", f"炉石回 {party.home_name}，离银行 {round(d_home)} 码"
    except Exception:   # noqa: BLE001
        pass
    try:
        known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
        fms = [f for f in _FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
        here_f = lambda f: (f["x"], f["y"], f["z"])  # noqa: E731
        lands = [f for f in fms if dist(here_f(f), bpos) <= BANK_FP_NEAR]
        best = None
        for fb in lands:
            for fa in fms:
                if fa is fb:
                    continue
                cost = (dist(here, here_f(fa)) + dist(here_f(fb), bpos)) * WALK_DETOUR \
                    + dist(here_f(fa), here_f(fb)) * FLY_COST
                if best is None or cost < best[0]:
                    best = (cost, fa, fb)
        if best and d_here * WALK_DETOUR - best[0] >= FLY_MIN_SAVE_FAR:
            return "飞行", f"{best[1]['npc']} → {best[2]['npc']}，落地后离银行 {round(dist(here_f(best[2]), bpos))} 码"
    except Exception:   # noqa: BLE001
        pass
    return None, ""


def group_bank(m, party):
    """After selling, if bags are still nearly full, the group walks to the nearest banker."""
    tight = [x for x in party.members if x.bag_items().get("slots_free", 16) < 4]
    if not tight or not any(_bankable(x) for x in tight):
        return False
    here = m.pos
    bs = [b for b in _BANKERS if b["map"] == m.map]
    if not bs:
        return False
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
        mem.a.call("bank", target=ent["id"])
        n = 0
        for iid in items:
            r = mem.a.call("deposit", target=ent["id"], item=str(iid))   # schema wants a string
            if isinstance(r, dict) and r.get("error"):
                _err = str(r["error"])          # P223：a1 的 error 是 dict，原来 r["error"][:80] 抛 KeyError(slice)，整个存仓动作被吞
                log(mem.a, "存仓失败:", _err[:80])
                if _err.startswith("blocked"):
                    continue                    # P223：被规则拦下的物品（剥皮刀 / 矿锄）跳过，不影响后面的材料
                break
            n += 1
        log(mem.a, f"存入银行 {n} 组")
        try:
            import crafting as _cr
            _cr.remember_bank(mem, mem.a.call("bank", target=ent["id"]))   # 记下仓库内容，做东西时用
        except Exception:   # noqa: BLE001
            pass
        return n
    party.at_npc(b["name"], (b["x"], b["y"], b["z"]), deposit)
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


def _better_for_mate(self, inf):
    """可交易的装备（装备后绑定 / 不绑定）先按全队选人：最合适的不是自己就不穿，交给队长分配。
    2026-11-19：潜行者 18:09 捡到 Disciple's Pants（布甲，装备后绑定）当场穿上就绑定了，
    之后队长想给穿着灰色裤子的牧师，交易 3 次都是 cannot be traded。"""
    import items as I
    if inf.get("bind") in ("on_pickup", "quest") or inf.get("stackable"):
        return False
    party = getattr(self, "_party", None)
    if not party or len(party.members) < 2:
        return False
    snap = []
    for x in party.members:
        try:
            snap.append({"m": x, "agent": x.a, "cls": x.cls, "level": x.level,
                         "equipment": x.a.call("equipment"), "free": 0})
        except Exception:   # noqa: BLE001
            return False
    rec, why = I.pick_recipient(snap, inf)
    if why != "space" and rec["m"] is not self:
        log_every(self.a, f"mate_gear:{inf.get('name')}", 600,
                  f"{inf.get('name')} 更适合 {rec['m'].name}（{'能穿' if why == 'fit' else '快能穿'}），先不穿，交给队长分配")
        self._share_gear = True
        return True
    return False


# ---------------- warrior / paladin: keep a 1-hand + shield set (hot-patched) ----------------
SET_CLASSES = {"warrior", "paladin"}


def tank_set(m):
    """Best usable one-hand weapon and shield we own (bags + worn). Returns {slot: item}."""
    import items as I
    if m.cls not in SET_CLASSES:
        return {}
    eq = m.a.call("equipment")
    owned = list(m.bag_items().get("items", [])) + [v for v in (eq.get("slots") or {}).values() if v]
    best = {}
    for it in owned:
        inf = I.info(m.a, it.get("id"))
        if not inf or not I.can_use(m.cls, m.level, inf):
            continue
        kind = "shield" if inf.get("class") == "armor" and inf.get("subclass_id") == 6 else \
               "onehand" if inf.get("class") == "weapon" and inf.get("slot") in ("one_hand", "main_hand") else None
        if kind and (kind not in best or I.score(m.cls, inf) > I.score(m.cls, best[kind][1])):
            best[kind] = (it, inf)
    return {k: v[0] for k, v in best.items()}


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


def learn_talents(m):
    """10 级起每级 1 点天赋：按 guide/data/talents.json 里本职业的加点顺序（每条 level / talent_id / rank），
    把服务器上还没点到的依次补上，直到没有剩余点数。顺序里的天赋点不上（前置不满足等）就跳过，记一次日志。"""
    build = (_TALENTS.get("classes") or {}).get(m.cls.capitalize()) or {}
    order = build.get("order") or []
    if not order:
        return 0
    t = m.a.call("talents")
    if not isinstance(t, dict) or not t.get("free_points"):
        return 0
    free = t["free_points"]
    rank = {x.get("talent_id"): x.get("rank", 0) for x in t.get("talents") or []}
    spent = 0
    for step in order:
        if free <= 0:
            break
        tid, want = step.get("talent_id"), step.get("rank", 1)
        if step.get("level", 99) > m.level or tid not in rank or rank[tid] >= want:
            continue
        r = m.a.call("learn_talent", talent_id=tid)
        if isinstance(r, dict) and r.get("error"):
            log(m.a, f"[天赋] {step.get('talent')} {want} 级点不上：{str(r['error'])[:80]}")
            continue
        rank[tid] = rank[tid] + 1
        free -= 1
        spent += 1
        log(m.a, f"[天赋] {step.get('tree')} · {step.get('talent')} → {rank[tid]} 级（{build.get('build', '')}）")
    return spent


# ---------------- bags: equip right away, swap for bigger, share spares (hot-patched) ----------------
_BAGS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "bag_sizes.json")))


def _bag_size(iid):
    v = _BAGS.get(str(iid))
    return v[0] if v and v[1] == 0 else 0          # subclass 0 = normal bag (not quiver / soul bag)


def equip_bags(m):
    """Put any bag we carry into an empty bag slot; replace a smaller EMPTY bag with a bigger one."""
    if m.st.get("combat"):
        return False
    spares = sorted((it for it in m.bag_items().get("items", []) if _bag_size(it["id"])),
                    key=lambda it: -_bag_size(it["id"]))
    if not spares:
        return False
    changed = False
    for it in spares:
        eq = m.a.call("equipment")
        slots = eq.get("bags") or []
        if any(b.get("empty") for b in slots):
            r = m.a.call("equip", item=it["id"])
            log(m.a, f"装上背包 {it['name']}（{_bag_size(it['id'])} 格）:", str(r)[:60])
            changed = True
            continue
        worn = [b for b in slots if not b.get("empty") and b.get("id")]
        small = min(worn, key=lambda b: _bag_size(b["id"]), default=None)
        if small and _bag_size(it["id"]) > _bag_size(small["id"]):
            _empty_bag(m, small["id"])                  # 先把小包里的东西挪到别的包，才能卸下来
            r = m.a.call("unequip_bag", bag=str(small["id"]))
            if not (isinstance(r, dict) and r.get("error")):
                m.a.call("equip", item=it["id"])
                log(m.a, f"换上更大的背包 {it['name']}（{_bag_size(it['id'])} 格，换下 {_bag_size(small['id'])} 格）")
                changed = True
            else:
                log(m.a, f"[背包] 换包失败：{str(r.get('error'))[:80]}")
    return changed


def _empty_bag(m, bag_id):
    """把装着的某个包（按物品 id）里的东西挪到别的包。move_item 只能按物品 id 指定（服务器挑第一堆，
    顺序是 backpack、bag1…），所以同一种东西的所有堆一起挪到后面有空位的包。返回小包是否已空。"""
    for _ in range(30):
        inv = m.a.call("inventory")
        cons = (inv.get("containers") if isinstance(inv, dict) else None) or []
        src = next((c for c in cons if c.get("id") == bag_id and c["container"] != "backpack"), None)
        if not src or not src.get("items"):
            bp = next((c for c in cons if c["container"] == "backpack"), None)
            if bp and bp.get("free", 0) == 0:
                # unequip_bag 要把卸下的包放进主背包：主背包满时挪一件（不是包的）东西到别的有空位的包
                tgt = next((c for c in cons if c["container"] != "backpack" and c.get("id") != bag_id
                            and c.get("free", 0) > 0), None)
                it = next((i for i in bp.get("items") or [] if not _bag_size(i["id"]) and i["name"] != "Hearthstone"
                           and not any(i["id"] == j["id"] for c in cons if c is not bp for j in c.get("items") or [])), None)
                if not tgt or not it:
                    log(m.a, "[背包] 主背包满，腾不出一格放卸下的包，先不换")
                    return False
                m.a.call("move_item", item=str(it["id"]), destination=tgt["container"])
                continue
            return True
        others = [c for c in cons if c is not src and c["container"] != "backpack" and c.get("free", 0) > 0]
        others += [c for c in cons if c["container"] == "backpack" and c.get("free", 0) > 1]   # 背包留 1 格给卸下的包
        if not others:
            log(m.a, "[背包] 别的包没空位，小包腾不空，先不换")
            return False
        it = src["items"][0]
        order = [c["container"] for c in cons]
        si = order.index(src["container"])
        before = any(i["id"] == it["id"] for c in cons[:si] for i in c.get("items") or [])
        # 服务器挑第一堆：前面的包里也有这种东西时，只能挪到小包后面的包（前面那堆挪完才轮到小包里的这堆）
        dest = next((c for c in cons[si + 1:] if c.get("free", 0) > 0), None)
        if dest is None and not before:
            dest = next((c for c in others), None)
        if dest is None:
            log(m.a, f"[背包] {it['name']} 挪不出小包（后面的包没空位），先不换")
            return False
        r = m.a.call("move_item", item=str(it["id"]), destination=dest["container"])
        if not (isinstance(r, dict) and r.get("ok")):
            log(m.a, f"[背包] 挪 {it['name']} 失败：{str(r)[:80]}")
            return False
    return False


CONTROL = _os.path.join(_os.path.dirname(__file__), "control.json")


STASH_TO = "Linainverse"   # 用户 2026-11-25「法师还可以把材料寄给 Linainverse 暂存，以清理物品栏」
STASH_BOX_R = 400          # 背包满了、这么近内有邮箱，就全队去邮箱把能存银行的材料寄给 STASH_TO
STASH_MAX = 8              # 一次最多寄这么多封（一封一组，每封 MAT.POSTAGE 铜）
STASH_EVERY = 1200         # 两次暂存寄出之间至少隔这么久


def _stash_n(x, iid):
    """背包里这件物品的总数（判断邮件有没有真的把它寄走）。"""
    return sum(int(it.get("count") or 1) for it in (x.bag_items().get("items") or []) if it.get("id") == iid)


def _at_mailbox(x, r=5):
    """走到邮箱交互距离内（服务器要求站在邮箱旁）：返回邮箱实体，走不到返回 None。"""
    def _box(rr):
        return next((e for e in x.look(limit=60) if e.get("kind") == "object"
                     and (e.get("go_type") == 19 or "Mailbox" in e.get("name", "")) and e.get("distance", 99) < rr), None)
    box = _box(r)
    if box:
        return box
    far = _box(60)
    if not far:
        return None
    goto(x.a, *far["pos"], tol=2, timeout=45)
    return _box(r)


STASH_SOLO_R = 120         # 满包的人自己离邮箱这么近：不用全队集合，他自己走过去寄
STASH_FREE = 1             # 空格 ≤ 这么多就算满（只剩 1 格时交任务拿奖励也放不下）
STASH_CHECK = 60           # 每这么多秒最多检查一次


def mail_stash(m, party, solo_only=False):
    """用户 2026-11-25：背包 0 格、又有用不到的材料（_bank_surplus）的人，把材料寄给 STASH_TO 暂存（比专程飞暴风城存银行近得多）。
    满包的人自己离邮箱 ≤STASH_SOLO_R 码：他自己走过去寄（队伍在等人 / 跑尸时也照做）；
    否则队长离邮箱 ≤STASH_BOX_R 码时全队走过去（solo_only=True 时不做这一步）。"""
    now = time.time()
    if now - getattr(party, "_stash_t", 0) < STASH_EVERY or now - getattr(party, "_stash_chk", 0) < STASH_CHECK:
        return False
    party._stash_chk = now
    full = [x for x in party.members if _alive(x) and not x.st.get("combat")
            and x.bag_items().get("slots_free", 16) <= STASH_FREE
            and x.bag_items().get("money", 0) >= MAT.POSTAGE * 2 and _bank_surplus(x)]
    if not full:
        return False
    boxes = MAT.mailboxes(m.map)
    if not boxes:
        return False
    solo = [x for x in full if dist(x.pos, min(boxes, key=lambda q: dist(x.pos, q))) <= STASH_SOLO_R]
    b = min(boxes, key=lambda q: dist(m.pos, q))
    if not solo and (solo_only or dist(m.pos, b) > STASH_BOX_R
                     or any(x.st.get("combat") for x in party.members)):
        return False
    party._stash_t = now
    got = party.grab_followers()
    try:
        if solo:
            full = solo
            log(m.a, f"[暂存] {'、'.join(x.name for x in full)} 背包满了，离邮箱不到 {STASH_SOLO_R} 码，自己过去把材料寄给 {STASH_TO}")
            for x in full:
                bx = min(boxes, key=lambda q: dist(x.pos, q))
                goto(x.a, *bx, tol=3, timeout=60)
        else:
            log(m.a, f"[暂存] {'、'.join(x.name for x in full)} 背包满了，全队去 {round(dist(m.pos, b))} 码外的邮箱把材料寄给 {STASH_TO}")
            party.gather(list(b))
        for x in full:
            box = _at_mailbox(x)
            if not box:
                log(x.a, f"[暂存] 没走到邮箱旁（{[round(v) for v in x.pos]}），这次不寄")
                continue
            items = _bank_surplus(x)[:STASH_MAX]          # 只寄材料（布 / 矿 / 宝石等用不到的），不寄装备
            names = {it["id"]: it["name"] for it in x.bag_items().get("items", [])}
            sent = 0
            for iid in items:
                if x.bag_items().get("money", 0) < MAT.POSTAGE:
                    log(x.a, "[暂存] 邮费不够，停止寄出")
                    break
                _n0 = _stash_n(x, iid)
                r = x.a.call("send_mail", target=box["id"], to=STASH_TO, subject=f"暂存 {names.get(iid, iid)}",
                             body="背包满了，材料暂存", item=str(iid))
                # 07:37 法师寄 Linen Cloth：服务器返回 ok、item 为空，但那组布确实寄走了（空格 0 → 1）。
                # 回包的 item 名不可靠，按背包里这件物品的数量有没有减少判断
                if not (isinstance(r, dict) and r.get("ok") and _stash_n(x, iid) < _n0):
                    log(x.a, f"[暂存] 寄 {names.get(iid, iid)} → {STASH_TO} 失败：{str(r)[:120]}")
                    break
                sent += 1
            if sent:
                log(x.a, f"[暂存] 寄给 {STASH_TO} {sent} 组：{'、'.join(str(names.get(i, i)) for i in items[:sent])[:160]}，"
                         f"现在空 {x.bag_items().get('slots_free', 0)} 格")
            else:
                party._stash_t = now - STASH_EVERY + 300     # 一组都没寄出：5 分钟后再试，不等 20 分钟
    finally:
        party.release(got)
    return True


def group_mail(m, party):
    """全队走到离队长最近的邮箱（数据库坐标），每人收一次信（不受收信间隔限制）。"""
    boxes = MAT.mailboxes(m.map)
    if not boxes:
        log(m.a, "[邮件] 这张地图上没有已知邮箱")
        return False
    b = min(boxes, key=lambda q: dist(m.pos, q))
    log(m.a, f"全队去邮箱收信（{round(dist(m.pos, b))} 码，{eta_txt(dist(m.pos, b))}）")
    if maybe_hearth(m, party, list(b)):
        m.status()
    got = party.grab_followers()
    try:
        party.gather(list(b))
        ts = [threading.Thread(target=MAT.mail_in, args=(x,), kwargs={"force": True}) for x in party.members]
        [t.start() for t in ts]
        [t.join() for t in ts]
    finally:
        party.release(got)
    return True


def read_control(party):
    """人工一次性指令：bot/control.json，例 {"repair_now": ["Linyeshthree"]}。
    队长每分钟读一次，把本队成员的指令应用上，然后从文件里删掉已处理的名字（文件空了就删掉）。"""
    if not _os.path.exists(CONTROL):
        return
    try:
        c = _json.load(open(CONTROL, encoding="utf-8"))
    except (OSError, ValueError):
        return
    names = {x.name: x for x in party.members}
    hit = [n for n in c.get("repair_now", []) if n in names]
    for n in hit:
        names[n]._repair_now = True
        log(names[n].a, "[人工指令] 回城修理")
    # mail_now：列出的人里有本队成员，就全队去最近的邮箱收信（例：B 队还没收的 100 金）
    mhit = [n for n in c.get("mail_now", []) if n in names]
    if mhit:
        party._mail_now = True
        log(party.leader.a, f"[人工指令] 全队去收邮件（{'/'.join(mhit)}）")
    if not hit and not mhit:
        return
    c["repair_now"] = [n for n in c.get("repair_now", []) if n not in names]
    c["mail_now"] = [n for n in c.get("mail_now", []) if n not in names]
    c = {k: v for k, v in c.items() if v}
    if c:
        _json.dump(c, open(CONTROL, "w", encoding="utf-8"), ensure_ascii=False)
    else:
        _os.remove(CONTROL)


REPAIR_WALK = 80        # 在城镇 NPC 旁时，这么远内有修理商就顺手去修


def town_repair(m):
    """经过城镇（任何 NPC 互动之后）：装备耐久没满（cur < max，哪怕 99%）或死过还没修，
    且 REPAIR_WALK 码内有修理商，就走过去修满。每人最多 5 分钟检查一次。"""
    if time.time() - getattr(m, "_town_rep_t", 0) < 300 or m.st.get("combat"):
        return False
    # 16:35:40 法师在飞铁炉堡途中经过 Frast Dokner 上空，look 看到修理商，飞行中走不过去，修理报 too far
    if m.st.get("flying") or (m.status() or {}).get("flying"):
        return False
    m._town_rep_t = time.time()
    if not (getattr(m, "_needs_repair", False) or getattr(m, "_repair_now", False) or durability_low(m, 1.0)):
        return False
    reps = [e for e in m.look(limit=60) if "repair" in (e.get("roles") or []) and e.get("distance", 99) <= REPAIR_WALK]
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


REPAIR_FIRST_R = 300    # P109：装备快坏的人离修理商这么近时，先自己去修，不等全队汇合


def self_repair_first(m):
    """P262：21:38:59 Linyeshthree 报耐久不足，仍先「规划路线追上队长」，队长 21:40:09 才下令修理、21:42:31 才修好（3.5 分钟）；
    Linyeshfive 耐久 4% 一路追队，21:43:56 满血被 Defias Cutpurse 速杀。队员自己耐久 <15% / 有坏件（_repair_now），
    REPAIR_FIRST_R 码内有已知修理商时，不等队长，直接走过去修，修完再追队。每人 120 秒最多试一次。返回 True 表示用掉了这一 tick。"""
    now = time.time()
    if not getattr(m, "_repair_now", False) or now - getattr(m, "_selfrep_t", 0) < 120 or m.st.get("combat"):
        return False
    if m.st.get("flying") or (m.status() or {}).get("flying"):
        return False
    m._selfrep_t = now
    reps = [(n, pos) for n, pos in world.npcs_with_role(m.map, "vendor")
            if "repair" in (world._mem["npcs"].get(f"{m.map}:{n}", {}).get("roles") or [])]
    # P292：耐久 <15% 时，修理商在 800 码内也先去修（原来只看 300 码，Linyeshfive 耐久 2–12% 仍追队 30 分钟连死）
    _rr = 800 if durability_min(m) < 0.15 else REPAIR_FIRST_R
    reps = [(n, pos) for n, pos in reps if dist(m.pos, pos) <= _rr]
    if not reps:
        return False
    name, pos = min(reps, key=lambda v: dist(m.pos, v[1]))
    log(m.a, f"[P262] 装备耐久不足，修理商 {name} 只有 {round(dist(m.pos, pos))} 码，不等队长下令，先自己去修再追队")
    z = pos[2] if len(pos) > 2 and pos[2] is not None else m.pos[2]
    goto(m.a, pos[0], pos[1], z, tol=4, timeout=90, max_legs=4)
    ent = next((e for e in m.look(limit=60) if "repair" in (e.get("roles") or [])
                and e.get("distance", 99) <= 40), None)
    if not ent:
        log(m.a, f"[P262] 到了 {name} 附近却没看到修理商")
        # P337：13:42 Seoman Griffith 没找到，13:44 才在 Gunther Weller 自己修好。换下一个最近的已知修理商再试一次
        _others = sorted(((dist(m.pos, p2), n2, p2) for n2, p2 in reps if n2 != name), key=lambda v: v[0])
        if _others:
            _, name2, pos2 = _others[0]
            log(m.a, f"[P337] 改去下一个修理商 {name2}（{round(_)} 码）")
            z2 = pos2[2] if len(pos2) > 2 and pos2[2] is not None else m.pos[2]
            goto(m.a, pos2[0], pos2[1], z2, tol=4, timeout=90, max_legs=4)
            ent = next((e for e in m.look(limit=60) if "repair" in (e.get("roles") or [])
                        and e.get("distance", 99) <= 40), None)
        if not ent:
            return True
    if ent["distance"] > 4:
        goto(m.a, *ent["pos"], tol=3.5, timeout=45)
    r = m.a.call("repair", target=ent["id"])
    if not (isinstance(r, dict) and r.get("error")):
        m._repair_now = False
        m._needs_repair = False
    log(m.a, f"[P262] 修理装备 @ {ent['name']}:", str(r)[:80])
    return True


def repair_first(m, party):
    """P109 第 1 条：14:41 战士装备 <15%，修理商 Morhan Coppertongue 只有约 40 码，但「全队回城修理」要等全队，
    法师卡在 1600 码外，P108 的汇合逻辑把战士带出镇，14:48 满血被单只 10 级 Forest Lurker 打死。
    装备快坏 / 武器已坏的人（队长本人，或在队长 40 码内的队员）REPAIR_FIRST_R 码内有修理商：队长直接带过去修，
    修完再做别的（汇合、开怪）。同一队 3 分钟最多试一次。返回 True 表示这一 tick 用掉了。"""
    now = time.time()
    if now - getattr(party, "_repfirst_t", 0) < 180 or any(x.st.get("combat") for x in party.members):
        return False
    def _xy(x):
        p = x.st.get("pos") or {}
        return (p.get("x", 0), p.get("y", 0)) if x is not m else m.pos
    broken = [x for x in party.members if getattr(x, "_repair_now", False)
              and (x.st.get("life") or {}).get("state") == "alive"
              and (x is m or dist(m.pos, _xy(x)) <= 40)]
    for x in list(broken):
        # 2026-11-20 20:06：法师在 Thelsamar 已经修满，_repair_now 没清，全队到铁炉堡又转去修理、再飞回 Thelsamar
        if durability_min(x, fresh=True) >= 0.999 and not getattr(x, "_dur_broken", 0):
            x._repair_now = False
            x._needs_repair = False
            broken.remove(x)
    if not broken:
        return False
    reps = [(n, pos) for n, pos in world.npcs_with_role(m.map, "vendor")
            if "repair" in (world._mem["npcs"].get(f"{m.map}:{n}", {}).get("roles") or [])]
    reps = [(n, pos) for n, pos in reps if min(dist(_xy(x), pos) for x in broken) <= REPAIR_FIRST_R]
    if not reps:
        return False
    party._repfirst_t = now
    name, pos = min(reps, key=lambda v: dist(m.pos, v[1]))
    log(m.a, f"[修理优先] {'/'.join(x.name for x in broken)} 装备快坏，修理商 {name} 只有 "
             f"{round(dist(m.pos, pos))} 码，先去修，修完再汇合 / 开怪")
    got = party.grab_followers() if any(x is not m for x in broken) else []
    try:
        z = pos[2] if len(pos) > 2 and pos[2] is not None else m.pos[2]
        goto(m.a, pos[0], pos[1], z, tol=4, timeout=120)
        for x in broken:
            if x is not m and dist(_xy(x), pos) > 30:
                # 2026-11-20 20:02 / 20:07：只有队长走到修理商旁，掉在后面的法师 look 不到（>40 码），两次没修上
                x.status()
                goto(x.a, pos[0], pos[1], z, tol=4, timeout=90, max_legs=4)
            ent = next((e for e in x.look(limit=60) if "repair" in (e.get("roles") or [])
                        and e.get("distance", 99) <= 40), None)
            if not ent:
                log(x.a, f"[修理优先] 到了 {name} 附近却没看到修理商")
                continue
            if ent["distance"] > 4:
                goto(x.a, *ent["pos"], tol=3.5, timeout=45)
            r = x.a.call("repair", target=ent["id"])
            if not (isinstance(r, dict) and r.get("error")):
                x._repair_now = False
                x._needs_repair = False
            log(x.a, f"[修理优先] 修理装备 @ {ent['name']}:", str(r)[:80])
    finally:
        if got:
            party.release(got)
    if not any(getattr(x, "_repair_now", False) for x in party.members) \
            and not any(x.bag_items().get("slots_free", 16) <= 1 for x in party.members):
        party.cleanup = False                    # 只为修理才回城的：修完了，不再全队专程回城
        party.force_sell = False
    return True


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
CHASE_FLY_RETRY = 600        # P280：飞不成功 10 分钟后再试


def chase_fly(m, party, lp, d):
    """P280：追队的人自己坐飞行点（只动自己，不 grab 别人）。起点：自己开过的、离自己 ≤STRAGGLER_FP_WALK 码的最近飞行点；
    终点：自己开过的、离队长 ≤FP_NEAR_DEST 码且比现在近 ≥300 码的最近飞行点。返回 True 表示动过身（走过去 / 起飞）。"""
    now = time.time()
    if now - getattr(m, "_chase_fly_at", 0) < CHASE_FLY_RETRY or m.map != 0:
        return False
    if (m.st.get("life") or {}).get("state", "alive") != "alive":
        return False
    known = party.fp_known.get(m.name, set())
    fms = [x for x in _FMS if x.get("map") == m.map and x["npc"] in known and x["npc"] in party.fp_node]
    lpp = (lp["x"], lp["y"])
    ends = [b for b in fms if dist(lpp, (b["x"], b["y"])) <= FP_NEAR_DEST and dist(m.pos, (b["x"], b["y"])) >= 300]
    # P320：11:27–11:32 三人飞到 Felicia Maline（Darkshire，25–28 级区），落地就触发高等级区守卫、只能炉石回去。
    # 落点 150 码内有比自己高 ≥8 级的怪就不当终点
    _lvl = getattr(m, "level", 1) or 1
    _bad = [b for b in ends if _danger0.area_high_level(m.map, (b["x"], b["y"], b.get("z", 0)), _lvl) is not None]
    if _bad:
        log_every(m.a, "chasefly_hi", 300, f"[P320] 追队飞行不飞 {', '.join(b['npc'] for b in _bad)}：落点附近有比我（{_lvl} 级）高 "
                                           f"{_danger0.LETHAL_GAP} 级以上的怪")
        ends = [b for b in ends if b not in _bad]
    # P283：起点上限由 STRAGGLER_FP_WALK(600) 改成 FP_NEAR_START(900)——Elwynn 灵魂医者离 Dungar Longdrink 约 600 码，卡在边界上
    starts = [a for a in fms if dist(m.pos, (a["x"], a["y"])) <= FP_NEAR_START]
    _nearest = min((dist(m.pos, (x["x"], x["y"])) for x in fms), default=-1)
    if not ends or not starts:
        log_every(m.a, "chasefly_skip", 120, f"[追队飞行] 不飞：已开飞行点 {len(fms)} 个，起点候选 {len(starts)}（最近 {round(_nearest)} 码，"
                                              f"上限 {FP_NEAR_START}），终点候选 {len(ends)}（队长附近 {FP_NEAR_DEST} 码内）")
        return False
    a = min(starts, key=lambda x: dist(m.pos, (x["x"], x["y"])))
    b = min((x for x in ends if x is not a), key=lambda x: dist(lpp, (x["x"], x["y"])), default=None)
    if b is None or dist(lpp, (b["x"], b["y"])) >= d - 300:
        log_every(m.a, "chasefly_skip", 120, f"[追队飞行] 不飞：终点 {b['npc'] if b else None} 离队长 "
                                              f"{round(dist(lpp, (b['x'], b['y']))) if b else -1} 码，没比现在（{round(d)} 码）近 300 码以上")
        return False
    m._chase_fly_at = now
    log(m.a, f"[追队飞行] 离队长 {round(d)} 码，从 {a['npc']}（离自己 {round(dist(m.pos, (a['x'], a['y'])))} 码）"
             f"飞 {b['npc']}（离队长 {round(dist(lpp, (b['x'], b['y'])))} 码），不步行追")
    if getattr(m, "_following", True):
        m.a.call("stop_follow")
        m._following = False

    def _fm():
        return next((e for e in m.look(limit=40) if e.get("name") == a["npc"]
                     or "flightmaster" in (e.get("roles") or [])), None)
    ent = _fm()
    if not ent:
        # P288：00:19:07 Linyeshfive 要走 787 码去 Dungar Longdrink，原来只给 90 秒的一次 goto，走不到就「找不到飞行管理员」，
        # 还锁 10 分钟不再试。改成每段 ≤60 秒、累计 ≤300 秒循环走近到 40 码内；被打 / 死亡就交回战斗；
        # 走近失败只锁 60 秒（CHASE_FLY_RETRY 之内），真正起飞后才保持 10 分钟锁
        _t_walk = time.time() + 300
        _cur = m.pos
        while time.time() < _t_walk:
            if dist(_cur, (a["x"], a["y"])) <= 40:
                break
            goto(m.a, a["x"], a["y"], a["z"], tol=4, timeout=60)
            _cur = _lib.pos(m.a)
            _st = getattr(m.a, "_last_status", None) or {}
            if _st.get("combat") or (_st.get("life") or {}).get("state", "alive") != "alive":
                break
            ent = _fm()
            if ent:
                break
        ent = ent or _fm()
    if not ent:
        m._chase_fly_at = time.time() - CHASE_FLY_RETRY + 60
        log(m.a, f"[追队飞行] 身边找不到飞行管理员 {a['npc']}（离它 {round(dist(_cur, (a['x'], a['y'])))} 码），60 秒后再试")
        return True
    goto(m.a, *ent["pos"], tol=3, timeout=30)
    node = party.fp_node[b["npc"]]
    r = m.a.call("flight_map", target=ent["id"])
    _, dests = _fp_nodes(r)
    if not any(x.get("id") == node for x in dests):
        log(m.a, f"[追队飞行] {a['npc']} 不能直飞 {b['npc']}，原文: {str(r)[:160]}")
        return True
    r = m.a.call("fly", target=ent["id"], destination=node)
    if isinstance(r, dict) and r.get("error"):
        log(m.a, f"[追队飞行] 起飞失败: {str(r.get('error'))[:80]}")
        return True
    t_end = time.time() + 600
    while time.time() < t_end:
        time.sleep(5)
        if not (m.status() or {}).get("flying"):
            break
    log(m.a, f"[追队飞行] 已落地 {b['npc']}")
    return True


def straggler_fly(m, party, f, fp, d, still):
    """P116：法师 15:27 后被服务器回滚到铁炉堡飞行点 Gryth Thurden 旁边（fp_known 有 Gryth Thurden 和
    Thelsamar 的 Thorgrum Borrelson），bot 只会等 1 小时炉石，B 一小时 0 战斗。
    掉队的人自己开过的飞行点里：他身边 80 码内有一个、队长附近（FP_NEAR_DEST 内、比他现在近 ≥300 码）有一个，
    就让他一个人飞过去；炉石在冷却又不在飞行点旁时，600 码内有开过的飞行点就先走过去。返回 True 表示动过身。"""
    now = time.time()
    if now - getattr(f, "_straggler_fly_at", 0) < STRAGGLER_FLY_RETRY:
        return False
    known = party.fp_known.get(f.name, set())
    fms = [x for x in _FMS if x.get("map") == m.map and x["npc"] in known and x["npc"] in party.fp_node]
    ends = [b for b in fms if dist(m.pos, (b["x"], b["y"])) <= FP_NEAR_DEST
            and dist(m.pos, (b["x"], b["y"])) < d - 300]
    if not ends:
        return False
    b = min(ends, key=lambda x: dist(m.pos, (x["x"], x["y"])))
    starts = sorted((a for a in fms if a is not b), key=lambda a: dist(fp, (a["x"], a["y"])))
    if not starts:
        return False
    a = starts[0]
    da = dist(fp, (a["x"], a["y"]))
    if da > STRAGGLER_FP_R:
        # 炉石能用就交给下面的炉石逻辑；冷却中、原地 5 分钟以上、飞行点不远：先走过去
        hearth_ready = now - getattr(f, "_solo_hearth_at", 0) >= \
            (HEARTH_CD if getattr(f, "_solo_hearth_ok", False) else STRAGGLER_RETRY_S)
        if hearth_ready or da > STRAGGLER_FP_WALK or still < STRAGGLER_STILL_S:
            return False
        f._straggler_fly_at = now - STRAGGLER_FLY_RETRY + 120     # 走过去后 2 分钟再判断能不能飞
        log(m.a, f"[掉队飞行] {f.name} 炉石冷却中，先走 {round(da)} 码到他开过的飞行点 {a['npc']}")
        got = party.grab_followers()
        try:
            party._unfollow_all()
            goto(f.a, a["x"], a["y"], a["z"], tol=6, timeout=150)
        finally:
            party.release(got)
        return True
    f._straggler_fly_at = now
    node = party.fp_node[b["npc"]]
    log(m.a, f"[掉队飞行] {f.name} 从 {a['npc']} 飞 {b['npc']}（离队长 {round(d)} 码，"
             f"落地后离队长 {round(dist(m.pos, (b['x'], b['y'])))} 码）")
    got = party.grab_followers()
    try:
        party._unfollow_all()
        ent = next((e for e in f.look(limit=40) if e.get("name") == a["npc"]
                    or "flightmaster" in (e.get("roles") or [])), None)
        if not ent:
            goto(f.a, a["x"], a["y"], a["z"], tol=4, timeout=60)
            ent = next((e for e in f.look(limit=40) if e.get("name") == a["npc"]
                        or "flightmaster" in (e.get("roles") or [])), None)
        if not ent:
            log(f.a, f"[掉队飞行] 身边找不到飞行管理员 {a['npc']}")
            return False
        goto(f.a, *ent["pos"], tol=3, timeout=30)
        r = f.a.call("flight_map", target=ent["id"])
        _, dests = _fp_nodes(r)
        if not any(x.get("id") == node for x in dests):
            log(f.a, f"[掉队飞行] {a['npc']} 不能直飞 {b['npc']}，原文: {str(r)[:160]}")
            return False
        r = f.a.call("fly", target=ent["id"], destination=node)
        if isinstance(r, dict) and r.get("error"):
            log(f.a, f"[掉队飞行] 起飞失败: {str(r.get('error'))[:80]}")
            return False
        t_end = time.time() + 600
        while time.time() < t_end:
            time.sleep(5)
            if not (f.status() or {}).get("flying"):
                break
        q = (f.status() or {}).get("pos") or {}
        f._still_pos = None
        log(f.a, f"[掉队飞行] 已落地 {b['npc']}，离队长 "
                 f"{round(dist((q.get('x', 0), q.get('y', 0)), m.pos)) if q else '?'} 码")
    finally:
        party.release(got)
    return True


def straggler_hearth(m, party, f, fp):
    """P109 第 3 条：法师 14:41 起卡在铁炉堡门外 (-5046,-837)，离队长 1600 码，P108 让队长走过去接，路上被打死。
    掉队的人卡在已知卡点（或 30 分钟内在他脚下 15 码记过「连续两段走不动」），炉石点比他现在离队长近 ≥300 码，
    炉石冷却好了：让他自己炉石回据点，队长不过去。返回 True 表示已经炉石。"""
    now = time.time()
    d = dist(m.pos, fp)
    if d <= STRAGGLER_HEARTH_D or not party.home or f.st.get("combat"):
        f._still_pos = None
        return False
    # P113：记录掉队的人原地不动多久（15:01:47 起法师在铁炉堡里 13 分钟没动，卡点列表里没有那里）
    sp = getattr(f, "_still_pos", None)
    if not sp or dist(sp, fp) > 15:
        f._still_pos, f._still_since = fp, now
    still = now - getattr(f, "_still_since", now)
    if straggler_fly(m, party, f, fp, d, still):   # P116：站在已开的飞行点旁边就直接飞回队长那边
        return True
    # P113：只有确认回到炉石点（_solo_hearth_ok）才按 1 小时冷却算。旧版代码读条被打断也记了 1 小时，
    # 热更新保留了这个值，这里一并按失败处理：2 分钟后重试
    solo_cd = HEARTH_CD if getattr(f, "_solo_hearth_ok", False) else STRAGGLER_RETRY_S
    if getattr(f, "_solo_hearth_ok", False) == "home" and dist(fp, party.home) > STRAGGLER_HEARTH_D:
        # 15:27:31 法师炉石已回到 Thelsamar，15:27:47 游戏服务器重启没存档，重进后回到了铁炉堡。
        # 回到过炉石点、现在又在 1000 码外：10 分钟后再试一次，游戏真在冷却会回 cooldown，再按 1 小时算
        solo_cd = 600
    if now - getattr(f, "_solo_hearth_at", 0) < solo_cd:
        return False
    if now - (getattr(party, "hearth_at", 0) or 0) < HEARTH_CD and dist(fp, party.home) < 200:
        return False                             # 全队炉石过、他也确实在炉石点附近：炉石真在冷却
    if dist(party.home, m.pos) > d - 300:
        return False
    choke = any(dist(fp, c) <= 150 for c in STRAGGLER_CHOKES)
    if not choke and still >= STRAGGLER_STILL_S:
        choke = True
        log_every(m.a, f"still:{f.name}", 300, f"[掉队] {f.name} 在 {[round(v) for v in fp[:2]]} 原地 "
                  f"{round(still / 60)} 分钟没动，按卡住处理")
    if not choke:
        try:
            choke = any(dist((sx, sy), fp) <= 15 and until - 7200 >= now - 1800
                        for _tx, _ty, sx, sy, until in _lib.STUCK)
        except Exception:   # noqa: BLE001
            choke = False
    if not choke:
        return False
    log(m.a, f"[掉队炉石] {f.name} 离队长 {round(d)} 码、卡在 {[round(v) for v in fp[:2]]}，"
             f"让他炉石回 {party.home_name}（离队长 {round(dist(party.home, m.pos))} 码），队长不过去接")
    got = party.grab_followers()
    try:
        party._unfollow_all()                    # 跟随中读条会被打断（P77）
        # 15:01 第一次试：_cancel 只停本地走路，服务器上的 move_to 还在跑，炉石读条 interrupted。先原地 move_to 停住
        try:
            fs = f.status() or {}
            q = fs.get("pos") or {}
            if q:
                f.a.call("move_to", x=q["x"], y=q["y"], z=q["z"])
        except Exception:   # noqa: BLE001
            pass
        time.sleep(1.5)
        r = f.a.call("use_item", item="Hearthstone")
        log(f.a, "[掉队炉石] 使用炉石:", str(r)[:80])
        time.sleep(13)
        q = (f.status() or {}).get("pos") or {}
        f._solo_hearth_at = time.time()
        if "cooldown" in str(r).lower() or "not ready" in str(r).lower():
            f._solo_hearth_ok = "cd"             # 游戏里炉石真在冷却：按 1 小时算，别每 2 分钟试一次
            log(f.a, "[掉队炉石] 炉石在冷却，1 小时内不再试")
        elif q and dist((q.get("x", 0), q.get("y", 0)), party.home) < 200:
            f._solo_hearth_ok = "home"
            f._still_pos = None
            log(f.a, f"[掉队炉石] 已回到 {party.home_name}")
        else:
            # 读条被打断（没到炉石点）：冷却没走，STRAGGLER_RETRY_S 后再试
            f._solo_hearth_ok = False
            log(f.a, f"[掉队炉石] 炉石没成功（读条被打断？），{STRAGGLER_RETRY_S // 60} 分钟后再试")
    finally:
        party.release(got)
    return True


def durability_low(mem, th=0.3):
    """装备耐久：api 0.0.1.001895 起 equipment 每件带 durability {cur, max}，耐久 0 时 broken: true。
    任何一件低于 th（默认 30%）或已经坏了就返回 True。旧版服务器没有这个字段，返回 False。
    （benilla #22：潜行者 Militia Dagger 最大耐久只有 20，磨到 0 后 Sinister Strike 一律 code 26）"""
    eq = mem.a.call("equipment")
    slots = (eq.get("slots") or {}) if isinstance(eq, dict) else {}
    for it in slots.values():
        if not isinstance(it, dict):
            continue
        if it.get("broken"):
            return True
        d = it.get("durability") or {}
        if d.get("max") and (d.get("cur") or 0) / d["max"] < th:
            return True
    return False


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


def _fly_reach(m, party, dest):
    """出发点 FP_NEAR_START、目的地 FP_NEAR_DEST 码内都有全队开过的飞行点（maybe_fly 会飞过去）。"""
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    fms = [f for f in _FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
    return any(dist(m.pos, (a["x"], a["y"])) <= FP_NEAR_START for a in fms) and \
        any(dist(dest, (b["x"], b["y"])) <= FP_NEAR_DEST for b in fms)
BAG_TRIP_CD = 3600
BAG_TRIP_MONEY = 10000  # 可用钱（扣掉学职业技能的钱）至少 1 金才专程去买包
BAG_TRIP_FREE = 8       # 第 28 轮：有人背包只剩这么多格以内才专程去买包
BAG_ROADSIDE = 300      # 商人在这么近内算顺路，不看剩余格数
_BAG_VENDORS = {}


def bag_vendors(map_id):
    """数据库里卖普通背包（bag_sizes.json 里的物品）的商人：[(名字, (x, y, z))]。"""
    if map_id not in _BAG_VENDORS:
        import sqlite3
        ids = ",".join(str(int(k)) for k, v in _BAGS.items() if v[1] == 0)   # 只要普通包
        try:
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT DISTINCT t.name, c.position_x, c.position_y, c.position_z FROM npc_vendor v "
                "JOIN creature_template t ON t.entry = v.entry JOIN creature c ON c.id = v.entry "
                f"WHERE v.item IN ({ids}) AND c.map = ?", (map_id,)).fetchall()
            _BAG_VENDORS[map_id] = [(r[0], (r[1], r[2], r[3])) for r in rows]
        except Exception:   # noqa: BLE001
            _BAG_VENDORS[map_id] = []
    return _BAG_VENDORS[map_id]


def _empty_bag_slots(x):
    eq = x.a.call("equipment")
    return sum(1 for b in ((eq.get("bags") or []) if isinstance(eq, dict) else []) if b.get("empty"))


def _small_bag(x):
    """戴着的包里有比自己其他包小的（圣骑士 6 格的 Small Black Pouch，其余是 10 格）：返回 (最小格数, 最大格数)，否则 None。
    用户 2026-11-20：这种小包要买更大的换掉。目标只到自己身上最大的包那么大，不为多两格把四个包全换掉。"""
    eq = x.a.call("equipment")
    sizes = [_bag_size(b.get("id")) for b in ((eq.get("bags") or []) if isinstance(eq, dict) else [])
             if not b.get("empty") and b.get("id")]
    sizes = [s for s in sizes if s]
    if len(sizes) >= 2 and min(sizes) < max(sizes):
        return min(sizes), max(sizes)
    return None


_VENDOR_BAGMAX = {}


def vendor_bag_max(name):
    """这个商人卖的最大普通背包的格数。"""
    if name not in _VENDOR_BAGMAX:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            rows = db.execute("SELECT v.item FROM npc_vendor v JOIN creature_template t ON t.entry = v.entry "
                              "WHERE t.name = ?", (name,)).fetchall()
            _VENDOR_BAGMAX[name] = max((_bag_size(r[0]) for r in rows), default=0)
        except Exception:   # noqa: BLE001
            _VENDOR_BAGMAX[name] = 0
    return _VENDOR_BAGMAX[name]


RECIPE_EVERY = 120      # 每 2 分钟检查一次背包里的配方（用户 2026-11-21：空闲时主动学掉）


def _knows_recipe(x, teaches):
    return any(s.get("name") == teaches for s in x.spells())


# 用户 2026-11-21「暂时用不上的配方要存银行」「放银行的配方，能学习了，要记得拿出来学习」
def recipe_learnable_now(item_id, name, exclude=None):
    """两队里有人现在就能学这张配方（有这个专业、等级够、还没学会）。"""
    profs = P._recipe_prof(name or "")
    if not profs or ":" not in (name or ""):
        return False
    teaches = name.split(":", 1)[1].strip()
    prof, rank = P.recipe_req(item_id) or (profs[0], 0)
    for y in _all_members():
        if y is exclude:
            continue
        v = P._prof_values(y)
        if prof in v and v[prof] >= rank and not _knows_recipe(y, teaches):
            return True
    return False


def recipes_to_bank(x):
    """x 包里暂时没人能学的配方（专业等级都不够、没人有这个专业、或同一张有人已经拿着）：存银行。"""
    out = []
    for it in x.bag_items().get("items", []):
        if P._recipe_prof(it.get("name", "")) and not recipe_learnable_now(it["id"], it["name"]):
            out.append(it["id"])
    return out


def _crafting():
    """crafting 不在热更新监视列表里：文件改过就重新加载（和卖东西那里同一个做法）。"""
    import crafting as _cr
    if _os.path.getmtime(_cr.__file__) != getattr(_cr, "_mt", None):
        _cr = _il.reload(_cr)
        _cr._mt = _os.path.getmtime(_cr.__file__)
    return _cr


def recipes_from_bank(x):
    """x 银行快照里现在有人能学的配方：取出来（取出后 _recipe_member 自己学或交给能学的队友）。"""
    _crr = _crafting()
    names = _crr.bank_names(x)
    return [iid for iid in _crr.bank_mem(x) if recipe_learnable_now(iid, names.get(iid, ""))]


def group_recipes(m, party):
    """拿到配方就用掉（学会）；自己已经会了、或者没有这个专业，就交给会这个专业又没学过的队友，队友拿到也立即学。
    同队当面交易；只有另一队的人能用，旁边有邮箱就寄过去。专业等级还不够的先留着，等够了再学（每 5 分钟检查）。
    2026-11-19：one 背包里放着 Formula: Enchant Chest - Minor Mana 和 Pattern: Fine Leather Gloves，
    two/five 各有一张 Recipe: Beer Basted Boar Ribs，都没人用。"""
    if time.time() - getattr(party, "_recipe_t", 0) < RECIPE_EVERY:
        return False
    if party.cleanup:
        return False
    party._recipe_t = time.time()
    did = False
    for x in party.members:
        # 用户 2026-11-21「背包中可以使用的配方，空闲时主动用掉」：原来只要有一个人在战斗全队都不查，
        # 改成只跳过自己在战斗 / 不是活着的人
        if x.st.get("combat") or (x.st.get("life") or {}).get("state", "alive") != "alive":
            continue
        did = _recipe_member(x, party) or did
    return did


def recipes_in_town(x, party):
    """At a town NPC (at_npc): learn a recipe that just arrived by mail, and mail out the ones only the
    other party can use while a mailbox is right here. Never a special trip to a mailbox."""
    return _recipe_member(x, party, mail_r=60)


def _recipe_member(x, party, mail_r=40):
    """One member's recipes: learn / trade to a teammate / mail to the other party when a mailbox is
    within mail_r yards (otherwise keep it until we pass one)."""
    others = [y for p in _PARTY_OF_LEADER.values() if p is not party for y in p.members]
    vals = {}

    def val(y):
        if y.name not in vals:
            vals[y.name] = P._prof_values(y)
        return vals[y.name]
    did = False
    if True:
        for it in x.bag_items().get("items", []):
            profs = P._recipe_prof(it.get("name", ""))
            if not profs:
                continue
            teaches = it["name"].split(":", 1)[1].strip()
            req = P.recipe_req(it["id"]) or (profs[0], 0)
            prof, rank = req

            def can_use(y):
                return prof in val(y) and not _knows_recipe(y, teaches) and \
                    not any(i.get("id") == it["id"] for i in y.bag_items().get("items", []) if y is not x)
            if can_use(x) and val(x)[prof] >= rank:
                r = x.a.call("use_item", item=it["id"])
                ok = not (isinstance(r, dict) and r.get("error"))
                log(x.a, f"[配方] 学习 {it['name']}：{'成功' if ok else str(r)[:100]}")
                if ok:
                    MAT.remember_recipes(x, [{"id": teaches, "name": teaches}])
                    x._spells_t = 0
                    did = True
                continue
            mates = [y for y in party.members if y is not x and can_use(y)]
            far = [y for y in others if can_use(y)]
            # 专业等级够的人优先；都不够就给专业最高的人先留着
            pick = max(mates + far, key=lambda y: (val(y)[prof] >= rank, y in mates, val(y)[prof]), default=None)
            if pick is None:
                if not can_use(x):
                    log_every(x.a, f"recipe_none:{it['id']}", 3600,
                              f"[配方] {it['name']}：两队都没人有 {prof}（或都已学会），先留在包里")
                else:
                    log_every(x.a, f"recipe_wait:{it['id']}", 3600,
                              f"[配方] {it['name']} 要 {prof} {rank}，现在 {val(x).get(prof)}，等专业够了再学")
                continue
            if can_use(x) and val(x)[prof] >= val(pick)[prof] and val(pick)[prof] < rank:
                continue                                    # 自己就是最合适的人，留着等专业升上来
            if pick in mates:
                ok = _actions.trade(x, pick, [it["id"]])
                log(x.a, f"[配方] {it['name']} 交给 {pick.name}（{prof} {val(pick)[prof]}）：{'成功' if ok else '失败'}")
                if ok:
                    pick._spells_t = 0
                    party._recipe_t = 0                     # 马上再跑一次：对方拿到就学
                    did = True
            else:
                box = next((e for e in x.look(limit=60) if e.get("kind") == "object"
                            and (e.get("go_type") == 19 or "Mailbox" in e.get("name", "")) and e.get("distance", 99) < mail_r), None)
                if not box or x.bag_items().get("money", 0) < MAT.POSTAGE:
                    log_every(x.a, f"recipe_mail:{it['id']}", 1800,
                              f"[配方] {it['name']} 只有另一队的 {pick.name} 能用，下次顺路经过邮箱时寄过去")
                    continue
                goto(x.a, *box["pos"], tol=3)
                r = x.a.call("send_mail", target=box["id"], to=pick.name, subject=f"配方 {it['name']}",
                             body="自动转交配方，收到后马上学习", item=str(it["id"]))
                ok = MAT.mail_ok(r)
                log(x.a, f"[配方] 邮寄 {it['name']} → {pick.name}（另一队）：{'成功' if ok else str(r)[:100]}")
                did = did or ok
    return did


def group_bag_trip(m, party):
    """P29：有人背包槽空着、而且可用钱 ≥1 金，就全队专程去最近的卖包商人把空槽装满（每小时最多一次）。
    原来 buy_bag 只在恰好路过的商人处看货，新手区路过的商人都不卖包，所以从来没买过。"""
    if time.time() - getattr(party, "_bag_trip_t", 0) < BAG_TRIP_CD or party.cleanup:
        return False
    if any(x.st.get("combat") for x in party.members):
        return False
    need = [x for x in party.members
            if x.bag_items().get("money", 0) - class_reserve(x) >= BAG_TRIP_MONEY
            and (_empty_bag_slots(x) > 0 or _small_bag(x))]
    party._bag_trip_t = time.time()
    party.save()
    if not need:
        return False
    # 要换小包的人：只去卖得到「和自己最大的包一样大」背包的商人
    want = max(((_small_bag(x) or (0, 0))[1] for x in need if not _empty_bag_slots(x)), default=0)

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
        for _ in range(4):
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
_QITEM_VENDORS = {}


def quest_item_vendors(map_id, item_id):
    """数据库里卖这个物品的商人：[(名字, (x, y, z))]。"""
    key = (map_id, item_id)
    if key not in _QITEM_VENDORS:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT DISTINCT t.name, c.position_x, c.position_y, c.position_z FROM npc_vendor v "
                "JOIN creature_template t ON t.entry = v.entry JOIN creature c ON c.id = v.entry "
                "WHERE v.item = ? AND c.map = ?", (item_id, map_id)).fetchall()
            _QITEM_VENDORS[key] = [(r[0], (r[1], r[2], r[3])) for r in rows]
        except Exception:   # noqa: BLE001
            _QITEM_VENDORS[key] = []
    return _QITEM_VENDORS[key]


def group_buy_quest_items(m, party):
    """任务要的物品只有商人卖、没有怪掉（Beer Basted Boar Ribs 的 Rhapsody Malt）：全队去最近的卖家买齐。
    原来这类物品被当成刷新点去找，走到一个没有意义的坐标卡住，任务一直停在 0/1。"""
    if party.cleanup or any(x.st.get("combat") for x in party.members):
        return False
    tried = party.__dict__.setdefault("_qitem_t", {})
    want = {}                     # item id -> {"name", "need": {member name: count}}
    for x in party.members:
        for q in Q.quest_log(x):
            if q.get("status") != "incomplete":
                continue
            for o in q.get("objectives_progress") or []:
                iid = o.get("item")
                if o.get("done") or o.get("type") != "collect" or not Q.vendor_only(iid):
                    continue
                if time.time() - tried.get(iid, 0) < QITEM_TRIP_CD:
                    continue
                w = want.setdefault(iid, {"name": o.get("name"), "need": {}, "quest": q.get("id")})
                w["need"][x.name] = max(w["need"].get(x.name, 0), (o.get("need") or 1) - (o.get("have") or 0))
    best = None
    bad = party.__dict__.setdefault("_qitem_bad", {})      # 走到了却买不到的商人，2 小时内换别家
    if not getattr(party, "_qbad_reset", False):
        party._qbad_reset = True                            # 旧规则「没走到也拉黑」留下的记录清掉一次
        bad.clear()
    for iid, w in want.items():
        vs = [v for v in quest_item_vendors(m.map, iid)
              if dist(m.pos, v[1]) <= QITEM_TRIP_MAX and bad.get(v[0], 0) < time.time()]
        if vs:
            # 买完还要去交任务：优先选离交任务 NPC 近的商人（Rhapsody Malt → Kharanos 的 Innkeeper Belm）
            end = quest_ender_pos(m.map, w["quest"])
            v = min(vs, key=lambda v: dist(m.pos, v[1]) + (dist(v[1], end) if end else 0))
            if best is None or dist(m.pos, v[1]) < dist(m.pos, best[2][1]):
                best = (iid, w, v)
        else:
            tried[iid] = time.time()
            log_every(m.a, f"qitem:{iid}", 3600, f"{w['name']} 只能从商人买，但 {QITEM_TRIP_MAX} 码内没有卖家")
    if not best:
        return False
    iid, w, (name, pos) = best
    tried[iid] = time.time()
    who = w["need"]
    log(m.a, f"{w['name']} 只能从商人买：全队去 {name} 买（{'/'.join(who)}，"
             f"{round(dist(m.pos, pos))} 码，{eta_txt(dist(m.pos, pos))}）")

    def fn(mem, ent):
        n = who.get(mem.name)
        if not n or not ent:
            return None
        goods = mem.a.call("list_goods", target=ent["id"])
        items = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
        g = next((g for g in items if g.get("id") == iid), None)
        if not g:
            log(mem.a, f"{ent.get('name')} 没在卖 {w['name']}")
            return 0
        price = (g.get("price") or 0) * n
        if mem.bag_items().get("money", 0) < price:
            log(mem.a, f"买 {w['name']}×{n} 要 {price} 铜，钱不够")
            return 0
        r = mem.a.call("buy", target=ent["id"], item=iid, count=n)
        ok = not (isinstance(r, dict) and r.get("error"))
        log(mem.a, f"买任务物品 {w['name']}×{n}（{price} 铜）：{'成功' if ok else str(r)[:100]}")
        return n if ok else 0
    res = party.at_npc(name, pos, fn, only=set(who)) or {}
    if not any(res.values()):
        near = min((dist(x.pos, pos) for x in party.members if x.name in who), default=999)
        if near < 50 and not res:
            # P63：差不到 50 码没走到（多半在建筑外面），10 分钟后再试，不记 2 小时
            bad[name] = time.time() + 600
            tried[iid] = time.time() - QITEM_TRIP_CD + 600
            log(m.a, f"没走进 {name}（还差 {round(near)} 码），10 分钟后再来买 {w['name']}")
            return True
        bad[name] = time.time() + 7200
        tried[iid] = time.time() + 3600                         # 这一项 90 分钟内不再专程（别家多半更远）
        log(m.a, f"在 {name} 没买到 {w['name']}，2 小时内不再找这家，90 分钟内不再专程买")
    return True


def quest_ender_pos(map_id, quest_id):
    """交任务 NPC 在数据库里的位置（没有或不在这张地图返回 None）。"""
    if not quest_id:
        return None
    import sqlite3
    try:
        db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
        r = db.execute("SELECT c.position_x, c.position_y, c.position_z FROM creature_involvedrelation q "
                       "JOIN creature c ON c.id = q.id WHERE q.quest = ? AND c.map = ? LIMIT 1",
                       (quest_id, map_id)).fetchone()
        return (r[0], r[1], r[2]) if r else None
    except Exception:   # noqa: BLE001
        return None


def buy_bag(mem, ent):
    """在商人处：有空的背包槽（或戴着比商人卖的更小的包），而且买完还留得下学职业技能的钱，
    就买商人卖的最大的普通背包，然后装上。背包越大，回城清包越少。"""
    if not ent or "vendor" not in (ent.get("roles") or []):
        return False
    eq = mem.a.call("equipment")
    slots = (eq.get("bags") or []) if isinstance(eq, dict) else []
    worn = [_bag_size(b.get("id")) for b in slots if not b.get("empty") and b.get("id")]
    empty = sum(1 for b in slots if b.get("empty"))
    if not empty and not worn:
        return False
    goods = mem.a.call("list_goods", target=ent["id"])
    items = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
    bags = sorted(((g, _bag_size(g.get("id"))) for g in items if _bag_size(g.get("id"))), key=lambda x: -x[1])
    if not bags:
        return False
    g, size = bags[0]
    if not empty and size <= min(worn):
        return False                               # 四个槽都满，商人的包也不比身上最小的大
    money = mem.bag_items().get("money", 0)
    price = g.get("price") or 0
    reserve = class_reserve(mem)
    if money - price < reserve:
        log_every(mem.a, "bagbuy", 1800, f"想买 {g.get('name')}（{size} 格，{price} 铜），"
                  f"但要留 {reserve} 铜学技能，现有 {money} 铜")
        return False
    r = mem.a.call("buy", target=ent["id"], item=g["id"])
    ok = not (isinstance(r, dict) and r.get("error"))
    if not ok and "range" in str(r).lower() and ent.get("pos"):
        # P36：离商人太远买不了（战士 00:04 Pithwick）：走到 3 码内再试一次
        goto(mem.a, *ent["pos"], tol=2.5, timeout=30)
        r = mem.a.call("buy", target=ent["id"], item=g["id"])
        ok = not (isinstance(r, dict) and r.get("error"))
    log(mem.a, f"买背包 {g.get('name')}（{size} 格，{price} 铜）@ {ent.get('name')}:", "OK" if ok else str(r)[:80])
    if ok:
        equip_bags(mem)
    return ok


BAG_RECIPES = {"Linen Bag": ("Bolt of Linen Cloth", "Linen Cloth"), "Woolen Bag": ("Bolt of Woolen Cloth", "Wool Cloth")}
THREAD = "Coarse Thread"


def buy_thread(mem, ent):
    """裁缝在商人处：会做包（Linen Bag / Woolen Bag）就按手上的布能做几个包，补够粗线（每个包 3 根）。"""
    known = {s.get("name") for s in mem.spells()}
    recipes = [r for r in BAG_RECIPES if r in known]
    if not recipes:
        return False
    items = mem.bag_items().get("items", [])
    have = lambda n: sum(i["count"] for i in items if i["name"] == n)  # noqa: E731
    bolt, cloth = BAG_RECIPES[recipes[-1]]
    bags = (have(bolt) + have(cloth) // 2) // 3
    need = bags * 3 - have(THREAD)
    if need <= 0:
        return False
    goods = mem.a.call("list_goods", target=ent["id"])
    goods = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
    g = next((g for g in goods if g.get("name") == THREAD), None)
    if not g:
        return False
    r = mem.a.call("buy", target=ent["id"], item=g["id"], count=need)
    log(mem.a, f"[裁缝] 买 {need} 根 {THREAD}（够做 {bags} 个包）:", str(r)[:60])
    return not (isinstance(r, dict) and r.get("error"))


def mail_bags(m, party):
    """本队人人都有包后，还多出来的包（裁缝做的）寄给另一队背包栏有空位的人；旁边要有邮箱。"""
    others = [x for p in _PARTY_OF_LEADER.values() if p is not party for x in p.members]
    if not others:
        return 0
    sent = 0
    for x in party.members:
        spare = [it for it in x.bag_items().get("items", []) if _bag_size(it["id"])]
        if not spare:
            continue
        box = next((e for e in x.look(limit=40) if e.get("kind") == "object"
                    and (e.get("go_type") == 19 or "Mailbox" in e.get("name", "")) and e.get("distance", 99) < 30), None)
        if not box:
            continue
        for it in spare:
            want = []
            for y in others:
                eq = y.a.call("equipment")
                free = sum(1 for b in ((eq.get("bags") or []) if isinstance(eq, dict) else []) if b.get("empty"))
                pending = getattr(y, "_bags_incoming", 0)
                if free - pending > 0:
                    want.append(y)
            if not want:
                return sent
            y = min(want, key=lambda y: y.bag_items().get("slots_total", 16))
            if x.bag_items().get("money", 0) < MAT.POSTAGE:
                return sent
            goto(x.a, *box["pos"], tol=3)
            r = x.a.call("send_mail", target=box["id"], to=y.name, subject=f"背包 {it['name']}",
                         body="裁缝做的包，收到后自动装上", item=str(it["id"]))
            ok = MAT.mail_ok(r)
            log(x.a, f"[背包] 邮寄 {it['name']} → {y.name}（另一队）:", "OK" if ok else str(r)[:80])
            if ok:
                y._bags_incoming = getattr(y, "_bags_incoming", 0) + 1
                sent += 1
    return sent


def share_bags(m, party, trade_fn):
    """A bag we can't use goes to the teammate with an empty bag slot and the fewest slots."""
    for x in party.members:
        if not any(b.get("empty") for b in (x.a.call("equipment").get("bags") or [])):
            spare = [it for it in x.bag_items().get("items", []) if _bag_size(it["id"])]
            for it in spare:
                need = [y for y in party.members if y is not x and
                        any(b.get("empty") for b in (y.a.call("equipment").get("bags") or []))]
                if not need:
                    return
                y = min(need, key=lambda y: y.bag_items().get("slots_total", 16))
                if trade_fn(x, y, [it["id"]]):
                    log(m.a, f"[背包] {it['name']} {x.name} → {y.name}")
                    equip_bags(y)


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


def _ledger_note(n, tool, args, res):
    cat = MONEY_CAT.get(tool)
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
    _ledger_write(n, d, cur, cat, det, [c[0] for c in ctx])


def _hearth_blocked(agent):
    """这个角色所在的队伍现在禁止用炉石吗（返回原因或 None）。"""
    for pt in list(_PARTY_OF_LEADER.values()):
        if any(x.a is agent for x in pt.members):
            return getattr(pt, "_hearth_block", None)
    return None


def _hearth_in_flight(agent):
    """P277：23:41:52 炉石在飞行中施放，同一秒 3 次 code 58 NOT_ON_TAXI。飞行中（缓存状态 flying）不读炉石。"""
    for pt in list(_PARTY_OF_LEADER.values()):
        for x in pt.members:
            if x.a is agent:
                return bool((getattr(x, "st", None) or {}).get("flying"))
    return False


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


def _has_doable_quest(party):
    """An unfinished quest at or below party level + 2 that isn't being skipped."""
    low = min(x.level for x in party.members)
    for mem in party.members:
        for q in Q.quest_log(mem):
            if q.get("status") == "incomplete" and (q.get("level") or 99) <= low + 2 \
                    and party.skip_focus.get(q["id"], 0) < time.time():
                return True
    return False


def _quest_too_far_abs(m, qid):
    """P213：交任务 NPC 在同一张地图上、离队伍 >FOCUS_ABS_MAX 码。查不到位置返回 False。"""
    try:
        ep = quest_ender_pos(m.map, qid)
        return bool(ep) and dist(m.pos, ep) > FOCUS_ABS_MAX
    except Exception:   # noqa: BLE001
        return False


def _quest_near_dist(m, qid):
    """任务目标怪（攻略 objectives 的 target 和 kill_loot 来源）离 m 最近的数据库刷新点距离；查不到返回 None。"""
    g = Q.guide().get(qid) or {}
    best = None
    for o in g.get("objectives") or []:
        names = [o.get("target")] + [s.get("name") for s in (o.get("sources") or []) if s.get("kind") == "kill_loot"]
        for n in names:
            if not n:
                continue
            for p in db_spawns(m.map, n):
                d = dist(m.pos, p)
                if best is None or d < best:
                    best = d
        # 用户 2026-11-23：物体来源（箱子、淤泥）也算距离。原来只算怪，Humble Beginnings（Alexston's Chest 2358 码外）
        # 查不到距离，「目标太远不当目标」拦不住，全队从赤脊山飞去西部荒野
        for s in (o.get("sources") or []):
            if s.get("kind") == "object_loot" and s.get("name"):
                for p in db_object_spawns(m.map, s["name"]):
                    d = dist(m.pos, p)
                    if best is None or d < best:
                        best = d
    return best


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


def lagging_quests(party):
    """Quests where a teammate is behind: someone done & someone not, or held only by followers.
    Returns {quest_id: (level, title)}."""
    held = {}
    for mem in party.members:
        for q in Q.quest_log(mem):
            held.setdefault(q["id"], []).append((mem, q))
    out = {}
    for qid, lst in held.items():
        if party.skip_focus.get(qid, 0) >= time.time():
            continue
        inc = [mm for mm, q in lst if q.get("status") == "incomplete" and q.get("objectives_progress")]
        done = [mm for mm, q in lst if q.get("status") == "complete"]
        followers_only = all(mm is not party.leader for mm, _ in lst)
        if inc and (done or followers_only):
            q0 = lst[0][1]
            out[qid] = (q0.get("level") or 99, q0.get("title"))
    return out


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


def hop_toward(m, p, hop=60):
    """Leader long moves: walk at most `hop` yd along the route, so the party check runs between hops."""
    d = dist(m.pos, p)
    if d <= hop + 10:
        return goto(m.a, *p, tol=10, timeout=90)
    path = None
    if d > _lib.TRAIL_MIN:
        # P82：长途行程先找之前走通的路线（含从中段接上），沿它分段走。原来每段只给 goto 一个 60 码的目标，
        # 短于 TRAIL_MIN，轨迹回放永远不触发；B 从 Thelsamar 去 Mangeclaw 两次直接翻山卡在 [-5321,-2642]
        try:
            tr = _lib.trail_route(m.map, m.pos, tuple(p))
        except Exception:   # noqa: BLE001
            tr = None
        if tr:
            # P134 第 2 条：19:53:29 轨迹回放走 19:49 记下的 [-9968,1054]→[-10658,997]，不经过 safer_path，
            # 29 秒后被 19 级 Dust Devil 打、牧师死在离它刷新点 20 码处。轨迹点碰到高级游荡怪范围或最近的死亡点就不用轨迹
            try:
                rlv = (getattr(m, "level", 1) or 1) + _danger0.ROAMER_ABOVE
                spots = _danger0.death_spots(m.map)
                bad_pt = next((q for q in tr if _danger0.roamers_near(m.map, q, rlv) or any(
                    dist(q, s) <= _danger0.DEATH_R and abs(q[2] - s[2]) < 25 for s in spots)), None)
                # P140 第 1 条：21:33 B 因轨迹经过 (-10185,826) 的游荡怪范围而弃用，改走的服务器寻路爬上 (-9258,621) 的陡坡，
                # 25 分钟走不出来。附近 30 分钟内已「连续两段走不动」≥2 次，说明绕行路线走不通，已走通的轨迹比绕行风险小，照用
                _now = time.time()
                if bad_pt and sum(1 for s in _lib.STUCK if s[4] - 7200 > _now - 1800
                                  and dist(m.pos, (s[2], s[3])) <= 150) >= 2:
                    log_every(m.a, f"trailstuck:{round(p[0])},{round(p[1])}", 300,
                              f"[轨迹] 绕行路线在这附近已卡 ≥2 次，虽然轨迹经过 {[round(v) for v in bad_pt[:2]]} 的危险点，仍沿已走通的轨迹走")
                    bad_pt = None
            except Exception:   # noqa: BLE001
                bad_pt = None
            if bad_pt:
                log_every(m.a, f"trailbad:{round(p[0])},{round(p[1])}", 300,
                          f"[轨迹] 之前走通的路线经过 {[round(v) for v in bad_pt[:2]]}（高级游荡怪范围或死亡点），"
                          f"不用轨迹，改走绕开危险的路线")
                tr = None
                try:
                    sp, _d, _n = _danger0.safer_path(_lib._nav, m.map, tuple(m.pos[:3]), tuple(p[:3]),
                                                     getattr(m, "level", 1) or 1) if _lib._nav else (None, 0, 0)
                    if sp:
                        path = list(sp)
                except Exception:   # noqa: BLE001
                    pass
        if tr:
            path = [tuple(m.pos)] + tr
            log_every(m.a, f"trailhop:{round(p[0])},{round(p[1])}", 300,
                      f"[轨迹] 沿之前走通的路线分段去 ({round(p[0])},{round(p[1])})（接入点 "
                      f"{round(_math.dist(tr[0][:2], m.pos[:2]))} 码外，{len(tr)} 个点）")
    try:
        if path is None:
            path = _lib._nav.find_path(m.map, m.pos, tuple(p)) if _lib._nav else None
            # P137 第 1 条：没有轨迹时原来直接用最短路径，B 转场去 Thor 时路线绕进 Duskwood 北缘被 20 级狼杀死。
            # 长途改用 safer_path（避开游荡怪范围和死亡点），并检查路线上有没有比队伍高 ≥5 级的怪刷新点
            if path and d > _lib.TRAIL_MIN and _lib._nav:
                try:
                    _sp, _dg, _note = _danger0.safer_path(_lib._nav, m.map, tuple(m.pos[:3]), tuple(p[:3]),
                                                          getattr(m, "level", 1) or 1)
                    if _sp:
                        path = list(_sp)
                        if _note:
                            log_every(m.a, f"hopsafe:{round(p[0])},{round(p[1])}", 300, f"[赶路] {_note}")
                except Exception:   # noqa: BLE001
                    pass
    except Exception:   # noqa: BLE001
        path = None
    target = None
    if path:
        acc = 0
        for a, b in zip(path, path[1:]):
            acc += _math.dist(a[:2], b[:2])
            if acc >= hop:
                target = b
                break
    if target is None:
        f = hop / d
        target = (m.pos[0] + (p[0] - m.pos[0]) * f, m.pos[1] + (p[1] - m.pos[1]) * f, m.pos[2])
    return goto(m.a, *target, tol=6, timeout=45)


def _seg_dist(p, a, b):
    """点 p 到线段 a-b 的平面距离。"""
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
    return _math.dist((p[0], p[1]), (ax + t * dx, ay + t * dy))


def _through_stuck(src, q):
    """P52：q 离最近 2 小时「连续两段走不动」的目的地 300 码内，或从 src 去 q 要经过卡住的位置（150 码内，
    且卡住处比 q 更近），就算走不到。"""
    now = time.time()
    for tx, ty, sx, sy, until in getattr(_lib, "STUCK", []):
        if until < now:
            continue
        if _math.dist((q[0], q[1]), (tx, ty)) < 300:
            return True
        if (_seg_dist((sx, sy), src, q) < 150 and _math.dist((src[0], src[1]), (sx, sy)) > 30
                and _math.dist((src[0], src[1]), (sx, sy)) < _math.dist((src[0], src[1]), (q[0], q[1]))):
            return True
    return False


STUCK_AREA_N = 2        # P61 第 2 条：同一卡点（30 码内）10 分钟内卡这么多次，整片停 30 分钟（P95：3 → 2）
STUCK_AREA_PARK = 1800


def _stuck_escape(m, party, glv):
    """P95 第 2 条：B 05:20–05:48 卡在 Thelsamar 西坡 (-5555,-2988)，探索点 6 次都落在卡点/禁区里，
    原来照样用最后一个点，28 分钟围着卡点转。现在：先回炉石点（≤800 码，走路）或 anchor，再强制按 P86 换区。
    每 10 分钟最多一次。返回 True 表示已处理。"""
    now = time.time()
    if now - getattr(party, "_stuck_esc_t", 0) < 600:
        return False
    party._stuck_esc_t = now
    home = party.home if party.home and dist(party.home, m.pos) < 800 else None
    log(m.a, f"[卡点脱困] 探索点都落在卡点或禁区里（在 {[round(v) for v in m.pos]}），"
             f"{'先走回 ' + str(party.home_name) if home else '直接'}换区")
    if home:
        goto(m.a, *home[:3], tol=10, timeout=120)
    party.grind_center = None
    party.explore_r = 60
    for _ in range(REGION_HITS - 1):                         # 凑满 REGION_HITS 次，直接换区
        party.__dict__.setdefault("_region_hits", []).append((m.pos[0], m.pos[1], now))
    region_fallback(m, party, m.pos[0], m.pos[1], glv)
    return True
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


def _dungeon_mod():
    import importlib
    import dungeon as _dg
    if _os.path.getmtime(_dg.__file__) != getattr(_dg, "_mt", None):
        _dg = importlib.reload(_dg)
        _dg._mt = _os.path.getmtime(_dg.__file__)
    return _dg


def _escort_mod():
    import importlib
    import escort as _es
    if _os.path.getmtime(_es.__file__) != getattr(_es, "_mt", None):
        _es = importlib.reload(_es)
        _es._mt = _os.path.getmtime(_es.__file__)
    return _es


STRONG_GAP = 5     # P121：比队伍最低等级高这么多级（或稀有/精英）的怪，不帮打、不绕路清、看见就绕开
STRONG_FLEE_GAP = 8  # P190：被比队伍最低等级高这么多级（或稀有/精英）的怪打时，立刻全队脱战，不换目标拉仇恨、不停下硬打


TRAVEL_FLEE_GAP = 5  # P258：长途赶路时（没准备、治疗者可能在远处）遇到比队伍最低高这么多级的怪就撤，不停下硬打


def _flee_mob(party, e, gap=None):
    """P190：e（attacker_details / look 实体）是打不过的高级怪：等级 ≥ 队伍最低 +STRONG_FLEE_GAP，或稀有/精英。"""
    if not e:
        return False
    name = e.get("name") or ""
    if name and _rare_mob(name):
        return True
    lv = e.get("level") or (_mob_min(name) if name else 0) or 0
    mn = _min_lvl(party)
    return bool(lv and mn and lv >= mn + (STRONG_FLEE_GAP if gap is None else gap))


def _strong_flee(m, party, near_att):
    """P190：12:58:25 队长被 26 级 Vultros 打，到 12:59:45 才全队撤（80 秒），期间战士 6 次「换目标把仇恨拉回来」、
    赶路停下来战斗，4 人死。被 _flee_mob 打时不等掉血 ≥20%（P179）也不等队长喊撤：立刻往远离怪的方向撤 100 码，
    并把撤退点记到 party._retreat，其他人一起撤。60 秒内最多 5 次，避免被追着跑到永远不还手。"""
    if party is None or not near_att:
        return False
    strong = next((x for x in near_att if x.get("pos") and _flee_mob(party, x)), None)
    if not strong:
        return False
    now = time.time()
    n = [t for t in getattr(m, "_flee190_t", []) if now - t < 60]
    if len(n) >= 5:
        return False
    m._flee190_t = n + [now]
    sp = strong["pos"]
    if isinstance(sp, dict):
        sp = (sp["x"], sp["y"], sp.get("z", 0))
    _note_strong_alert(party, sp, strong.get("name") or "")
    log_every(m.a, "p190flee", 10, f"[P190] 被 {strong.get('name')}（{strong.get('level') or '?'} 级/稀有，队伍最低 "
                                   f"{_min_lvl(party)} 级）打，立刻脱战全队撤，不拉仇恨不硬打")
    try:
        dx, dy = m.pos[0] - sp[0], m.pos[1] - sp[1]
        nn = max(1.0, (dx * dx + dy * dy) ** 0.5)
        _rt = getattr(party, "_retreat", None)
        if m is not party.leader and not (_rt and time.time() < _rt[0]):
            party._retreat = (now + 15, m.pos[0] + dx / nn * 100, m.pos[1] + dy / nn * 100, m.pos[2],
                              f"{m.name} 被 {strong.get('name')} 打")
        if getattr(m, "_following", False):
            m.a.call("stop_follow")
            m._following = False
    except Exception:   # noqa: BLE001
        pass
    _retreat_from(m, party, sp, f"{m.name} 被 {strong.get('name')}（高级/稀有）打", d=100)
    return True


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
    if name and _rare_mob(name):
        return True
    lv = e.get("level")
    if not lv and ents:
        lv = next((x.get("level") for x in ents if x.get("id") == e.get("id")), None)
    mn = _min_lvl(party)
    return bool(lv and mn and lv >= mn + STRONG_GAP)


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


def _retreat_from(m, party, mob_pos, why, d=45):
    """P121：全队往远离强怪的方向撤 d 码（队员跟随队长）。"""
    log_every(m.a, f"strongret:{why}", 20, f"[撤退] {why}，不帮，全队撤")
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
                _al = _area_level(m.map, (_x, _y))
                return _al is not None and _al >= (party_level(party) if party is not None else (m.level or 1)) + HIGH_ZONE_ABOVE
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
                _hs = getattr(m, "_hz_safe", None)
                if not _found and _hs and dist(m.pos, _hs) > d:
                    _hx, _hy = _hs[0] - m.pos[0], _hs[1] - m.pos[1]
                    _hn = max(1.0, (_hx * _hx + _hy * _hy) ** 0.5)
                    _px, _py = m.pos[0] + _hx / _hn * d, m.pos[1] + _hy / _hn * d
                    log_every(m.a, "p330retreat", 20, f"[P330] 撤退 8 个方向都在危险区 / 高等级区，改朝安全位置 "
                                                      f"{[round(_hs[0]), round(_hs[1])]} 撤到 {[round(_px), round(_py)]}")
                    tx, ty, dx, dy = _px, _py, _hx, _hy
        except Exception:   # noqa: BLE001
            pass
        # P343：14:30:27 赶路遇 16 只怪群喊撤，队员各自在自己的 goto 里走，没读到 party._retreat，
        # 14:30:28–37 先后「赶路时被攻击，停下来战斗 / 停下来协助」被拉回怪群，14:30:39、14:31:18 两死。
        # 赶路遇怪群 / 营地类撤退（why 以「赶路遇」开头）撤退窗口加到 30 秒，并直接给全队活着的成员设免打断期
        _dur343 = 30 if str(why).startswith("赶路遇") else 15
        m.a._no_attack_until = time.time() + _dur343
        if party is not None and m is party.leader:
            if _dur343 > 15:
                for _x in party.members:
                    if _x is not m and _alive(_x):
                        _x.a._no_attack_until = time.time() + _dur343
                log_every(m.a, "p343_noattack", 30, f"[P343] 赶路遇怪群撤退，全队 {_dur343} 秒内不停下战斗 / 协助，先撤到撤退点")
            # P134 第 4 条：19:54:00「全队撤」后牧师还在原地放 Lesser Heal 被打死。记下撤退点，队员（含治疗）一起撤
            party._retreat = (time.time() + _dur343, tx, ty, m.pos[2], why)
        goto(m.a, tx, ty, m.pos[2], tol=6, timeout=20, max_legs=2)
        try:
            _pn = _lib.pos(m.a)
            if dist(_pn, (tx, ty)) > 25:
                _k0 = _rf[1] if _rf and time.time() - _rf[0] < 60 else 0
                m._retreat_fail = (time.time(), _k0 + 1)
                log_every(m.a, "retreatfail", 20, f"[P194] 撤退点 {[round(tx), round(ty)]} 没走到（离 {round(dist(_pn, (tx, ty)))} 码），"
                                                  f"下次换方向（第 {_k0 + 1} 次，转 {(70, -70, 140, -140)[_k0 % 4]}°）")
            else:
                m._retreat_fail = None
        except Exception:   # noqa: BLE001
            pass
    except Exception:   # noqa: BLE001
        pass


def _stuck_area(party):
    now = time.time()
    recent = [s for s in getattr(_lib, "STUCK", []) if s[4] - 7200 > now - 600]
    areas = party.__dict__.setdefault("_bad_areas", [])
    for s in recent:
        hits = [t for t in recent if _math.dist((t[2], t[3]), (s[2], s[3])) < 30]
        if len(hits) >= STUCK_AREA_N and not any(_math.dist((a[0], a[1]), (s[2], s[3])) < 30 and a[2] > now
                                                 for a in areas):
            areas.append((s[2], s[3], now + STUCK_AREA_PARK))
            log(party.leader.a, f"卡点 {[round(s[2]), round(s[3])]} 10 分钟内卡了 {len(hits)} 次，"
                                f"这片 30 分钟内不探索")


def leave_capital(m, party, glv):
    """P61：A 13:54–14:27 在暴风城里「全队探索」16 次、同一卡点走不动 15 次。主城里没有能打的怪：
    直接去城外最近的同级刷怪点（不受 GRIND_TRIP 限制），并把 anchor 挪过去，之后在那附近探索。"""
    cap = glv + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    best = None
    for n, ps in world.mobs_in_level(m.map, glv - 3, min(glv + 2, cap)):
        if (_MOB_LV.get(n) or 0) > cap or _friendly_mob(m.map, n):
            continue
        for q in ps:
            d = dist(m.pos, q)
            if d > LEAVE_CAPITAL_MAX or party.bad_spots.get((round(q[0]), round(q[1])), 0) > time.time() \
                    or _through_stuck(m.pos, q):
                continue
            if best is None or d < best[0]:
                best = (d, n, q)
    if not best:
        log_every(m.a, "leave_capital", 600, f"在主城 {m.st.get('zone')} 里，{LEAVE_CAPITAL_MAX} 码内没有能去的同级刷怪点")
        return False
    d, n, q = best
    log_every(m.a, "leave_capital", 120, f"在主城 {m.st.get('zone')} 里不探索，全队去城外最近的刷怪点 {n}（{round(d)} 码）")
    party.anchor = tuple(q[:3]) if len(q) > 2 and q[2] is not None else (q[0], q[1], m.pos[2])
    party.explore_r = 60
    party.grind_center = None
    if not maybe_hearth(m, party, q):
        goto(m.a, *party.anchor, tol=10, timeout=300)
    return True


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
            if (best is None or d < best[0]) and _spot_crowd(m, q) <= crowd_lim:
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


def quest_low_mobs(party, qid):
    """这个任务要打 / 掉落的怪全都比队伍低 LOWMOB_GAP 级以上（队伍平均 ≥ LOWMOB_FROM 时才算）。返回 (怪名, 等级) 或 None。"""
    plv = party_level(party)
    if plv < LOWMOB_FROM:
        return None
    g = Q.guide().get(qid) or {}
    lvs = []
    for o in g.get("objectives") or []:
        if o.get("type") == "collect":
            for s in o.get("sources") or []:
                if s.get("kind") != "kill_loot":
                    return None                    # 有非打怪来源（采集 / 物体）：不按怪等级判
                if s.get("name"):
                    lvs.append((s["name"], s.get("min_level") or _MOB_LV.get(s["name"]) or 0))
        elif o.get("target"):
            lvs.append((o["target"], _mob_min(o["target"]) or 0))
    lvs = [x for x in lvs if x[1]]
    if lvs and all(lv <= plv - LOWMOB_GAP for _, lv in lvs):
        return max(lvs, key=lambda x: x[1])
    return None


def quest_too_hard(party, qid):
    """Any kill target of this quest more than MOB_LEVEL_ABOVE (playbook, default 2) levels above
    the party level (see party_level)."""
    low = party_level(party)
    margin = getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    g = Q.guide().get(qid) or {}
    cap = low + margin

    def lv(s):
        return s.get("min_level") or _MOB_LV.get(s.get("name")) or 0

    for o in g.get("objectives") or []:
        if o.get("type") == "collect":
            # P65：收集品只要有一种来源怪在上限内就能做；所有掉落怪都太高才算「太高」
            srcs = [s for s in (o.get("sources") or []) if s.get("kind") == "kill_loot" and s.get("name")]
            if srcs and not any(s.get("kind") != "kill_loot" for s in o.get("sources") or []) \
                    and all(lv(s) > cap for s in srcs):
                s = min(srcs, key=lv)
                return s["name"], lv(s)
            continue
        n = o.get("target")
        if n and _mob_min(n) > cap:
            return n, _mob_min(n)
    return None


_MOB_MIN = globals().get("_MOB_MIN")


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


def _hostile_density(map_id, pt, r=80, min_lv=1):
    """P168：pt 周围 r 码内敌对（非友方阵营、无 NPC 功能、非稀有）怪的 DB 刷新点数。
    creature.id 为 0 的刷新点实体在 creature_spawn_entry 里（Murloc 村的 17 只就是这种，_overcap_near 看不到），
    这里两边都查。按 10 码格子缓存。"""
    key = ("dens", map_id, round(pt[0] / 10), round(pt[1] / 10), r, min_lv)
    if key not in _OVERCAP_CACHE:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT c.position_x, c.position_y FROM creature c "
                "LEFT JOIN (SELECT guid, MIN(entry) AS entry FROM creature_spawn_entry GROUP BY guid) se ON se.guid = c.guid "
                "JOIN creature_template t ON t.entry = COALESCE(NULLIF(c.id, 0), se.entry) "
                f"WHERE c.map = ? AND t.MinLevel >= ? AND t.Rank NOT IN (2, 4) AND t.NpcFlags = 0 "
                f"AND t.Faction NOT IN ({_FRIENDLY_SQL}) "
                "AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ?",
                (map_id, min_lv, pt[0] - r, pt[0] + r, pt[1] - r, pt[1] + r)).fetchall()
            _OVERCAP_CACHE[key] = sum(1 for x, y in rows if (x - pt[0]) ** 2 + (y - pt[1]) ** 2 <= r * r)
        except Exception:   # noqa: BLE001
            _OVERCAP_CACHE[key] = 0
    return _OVERCAP_CACHE[key]


TURNIN_CAMP_N = 8        # P168：交任务点 80 码内敌对怪 ≥ 这么多只，算怪营
TURNIN_DEATH_R = 130     # P168：交任务点这么近有热死亡点就不去


def _turnin_camp_risk(m, party, pos, forced=False):
    """P168(a)：交任务 / 物体终点在怪营里（80 码内 ≥8 只 ≥(队伍最低−8) 级的敌对怪），或 130 码内有热死亡点，返回原因，否则 None。
    用户 2026-11-24「旱季为啥做一半不做完」：Dry Times 要的 Keg of Thunderbrew Lager 是 Thunderbrew Lager 的奖励，交给
    Grimbooze Thunderbrew，他站在西部荒野 Defias 营地里（80 码内 18 只 15–18 级 Defias），这条规则一直不让去，旱季就卡住。
    用户指令要交的任务（forced）、队伍 ≥4 人、营地里没有比队伍最低等级高的怪时，不算怪营（逐个拉得动）；死亡点 / 路线检查照旧"""
    try:
        mn = _min_lvl(party) or party_level(party)
        n = _hostile_density(m.map, pos, 80, max(1, mn - 8))
        if n >= TURNIN_CAMP_N and not (forced and len(party.members) >= 4 and _hostile_density(m.map, pos, 80, mn + 1) == 0):
            return f"目标点 80 码内有 {n} 只敌对怪（怪营）"
        spots = _danger0.death_spots(m.map)
        if any(dist(pos, d) <= TURNIN_DEATH_R for d in spots):
            return f"目标点 {TURNIN_DEATH_R} 码内有最近的死亡点（怪）"
    except Exception:   # noqa: BLE001
        return None
    return None


def _avoid_overcap_spots(m, party, name, pts):
    """P78 第 3 条：目的地 100 码内有 ≥3 个高于上限（队伍等级 + MOB_LEVEL_ABOVE）的 DB 刷新点就不去，
    记 bad_spots 30 分钟。22:42 A 被带去「Murloc Raider 刷新点 [-11093,2066]」，那里是 17–20 级鱼人营地。"""
    cap = party_level(party) + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    now = time.time()
    out = []
    for q in pts:
        hi = _overcap_near(m.map, q, cap)
        ro = _roamer_near(m.map, q, party_level(party) + ROAMER_ABOVE)   # P80 第 2 条
        if ro and len(hi) < 3:
            party.bad_spots[(round(q[0]), round(q[1]))] = now + 1800
            log_every(m.a, f"roamer{round(q[0])},{round(q[1])}", 600,
                      f"{name} 刷新点 {[round(v) for v in q[:2]]} 旁边有 {ro[1]} 级的 {ro[0]} 游荡"
                      f"（比队伍高 {ro[1] - party_level(party)} 级），30 分钟内不去")
            continue
        if len(hi) >= 3:
            party.bad_spots[(round(q[0]), round(q[1]))] = now + 1800
            names = {}
            for n, lo in hi:
                names[n] = max(names.get(n, 0), lo)
            top = "、".join(f"{n} {lo}" for n, lo in sorted(names.items(), key=lambda kv: -kv[1])[:4])
            log_every(m.a, f"overcap{round(q[0])},{round(q[1])}", 600,
                      f"{name} 刷新点 {[round(v) for v in q[:2]]} 100 码内有 {len(hi)} 个上限（{cap} 级）以上的怪"
                      f"（{top}），30 分钟内不去")
        else:
            out.append(q)
    return out


def _avoid_death_trips(m, party, name, pts):
    """P75 第 3 条：A 21:11–21:57 去 Vultros 刷新点的路穿过 Riverpaw 营地 (-10800,1330)，5 死 2 团灭。
    刷新点本身在死亡聚集点 60 码内，或 safer_path 绕行后仍要经过死亡点（danger.death_spots），
    这次就不去这个刷新点，记 bad_spots 30 分钟。路线计算缓存 120 秒，每次最多算 3 个点。"""
    try:
        spots = _danger0.death_spots(m.map)
    except Exception:   # noqa: BLE001
        return pts
    rlv = party_level(party) + ROAMER_ABOVE           # P100 第 2 条：路线也不能穿过游荡高级怪的危险半径
    now = time.time()
    bad = party.bad_spots
    cache = party.__dict__.setdefault("_death_trip", {})
    R = _danger0.DEATH_R

    def mark(q, why):
        bad[(round(q[0]), round(q[1]))] = now + 1800
        log_every(m.a, f"deathtrip{round(q[0])},{round(q[1])}", 600,
                  f"{name} 刷新点 {[round(v) for v in q[:2]]} {why}，30 分钟内不去")

    out = []
    for q in pts:
        if _in_camp_zone(m.map, q):                       # P165：focus 任务选点也要避开 CAMP_ZONES
            mark(q, "在 Riverpaw 营地危险区（CAMP_ZONES）内")
        elif any(dist(q, d) <= 130 for d in spots):       # P165：原 60 码，边缘点总能漏过去（(-10062,631) 离死亡点 60 码刚好卡外）
            mark(q, "在最近的死亡点 130 码内")
        elif any(s[1] > now and dist(q, s[0]) <= STRONG_SPOT_R
                 for s in getattr(party, "_strong_spots", [])):   # P178：游荡高级怪出没过的位置 30 分钟内也要避开，不只看死亡点
            mark(q, f"在高级/稀有怪最近出没位置 {STRONG_SPOT_R} 码内")
        else:
            out.append(q)
    nav = getattr(_lib, "_nav", None)
    if nav is None:
        return out
    checked = 0

    def _vetted(lst):
        # P134 第 1 条：19:53:29 前 3 个候选都被标「要经过 18 级游荡怪」，第 4 个 [-9732,1016] 没查就成了目的地。
        # 只返回 60 码内的、或 120 秒内查过且路线干净的点；没查过的留到下一 tick（前面查过的已进 bad_spots）
        return [x for x in lst if dist(m.pos, x) <= 60 or (
            (c := cache.get((round(x[0]), round(x[1])))) and now - c[0] <= 120 and not c[1])]
    for q in sorted(out, key=lambda q: dist(m.pos, q)):
        if dist(m.pos, q) <= 60:
            return _vetted(out)
        if checked >= 3:
            return _vetted(out)
        key = (round(q[0]), round(q[1]))
        hit = cache.get(key)
        if not hit or now - hit[0] > 120:
            checked += 1
            try:
                path, _d, _n = _danger0.safer_path(nav, m.map, tuple(m.pos[:3]), tuple(q[:3]), m.level)
            except Exception:   # noqa: BLE001
                path = None
            # P155(a)：离队伍当前位置 120 码内的路段不查死亡点（队伍本来就站在热死亡点旁时，任何路线都「绕不开」）
            thru = bool(path) and any(dist(p, d) <= R and abs(p[2] - d[2]) < 25
                                      for p in path if dist(p, q) >= 60 and dist(p, m.pos) >= 120 for d in spots)
            roam = None
            if path and not thru:
                for p in path:
                    if dist(p, q) < 60 or dist(p, m.pos) < 30:
                        continue
                    rs = _danger0.roamers_near(m.map, p, rlv)
                    if rs:
                        roam = rs[0]
                        break
            hit = cache[key] = (now, thru or bool(roam), roam)
        if not hit[1]:
            return _vetted(out)
        if len(hit) > 2 and hit[2]:
            mark(q, f"的路线绕行后仍要经过 {hit[2][3]} 级游荡怪（刷新点 {[round(v) for v in hit[2][:2]]}）的范围")
        else:
            mark(q, "的路线绕行后仍要经过最近的死亡点")
        out = [x for x in out if x is not q]
    return out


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


def _use_skill(self, eid, st):
    """P1: combo points aren't exposed by the API — reset our count on target change and when a
    finisher fails, and give failing spells a short cooldown so we don't spam them."""
    now = time.time()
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


def _stuck_mount_check(m):
    """P124：法师 16:44 起所有施法 code 57 NOT_MOUNTED（没有坐骑、status 里也没有坐骑光环，
    flying=false、transport.on=false），跨两次死亡复活都不消失。服务器没有下马 / 取消光环的接口；
    实测 leave_world + enter_world 后服务器先把没飞完的航线续上（code 58），落地后施法恢复正常。
    所以 120 秒内 code 57 ≥5 次、自己不在飞行 / 载具上时，重进世界一次。"""
    now = time.time()
    ts = [t for t in m.__dict__.get("_m57", []) if now - t < STUCK_MOUNT_WIN] + [now]
    m._m57 = ts
    if len(ts) < STUCK_MOUNT_N or now - m.__dict__.get("_m57_relog", 0) < STUCK_MOUNT_CD:
        return
    st = m.st or {}
    if st.get("flying") or (st.get("transport") or {}).get("on") or st.get("combat"):
        return
    m._m57_relog, m._m57 = now, []
    log(m.a, f"[卡状态] {m.name} 骑乘状态清不掉（{STUCK_MOUNT_WIN} 秒内 code 57 {len(ts)} 次），重进世界")
    try:
        r1 = m.a.call("leave_world")
        time.sleep(3)
        r2 = m.a.call("enter_world", character=m.name)
        log(m.a, f"[卡状态] leave_world: {str(r1)[:40]}；enter_world: {str(r2)[:60]}")
    except Exception as ex:   # noqa: BLE001
        log(m.a, f"[卡状态] 重进世界出错：{repr(ex)[:80]}")
    m.status()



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
        if fails[sk] < 3:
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

def post_res_recover(m, party):
    """P2: after resurrecting, recover to full before chasing the party through mob areas."""
    if not getattr(m, "_post_res", False):
        return False
    st = m.st
    pw = st.get("power") or {}
    full = st.get("hp_pct", 100) >= 90 and (pw.get("type") != "mana" or pw.get("pct", 100) >= 80)
    if full or st.get("combat"):
        m._post_res = False
        return False
    m.rest(95, 90)
    return True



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
        # P199：16:27:30 [P190] 喊撤后战士撤退途中 3 次「赶路时看到身边的队友在战斗，停下来协助」被打断，
        # 撤退点没走到（离 81 码），13 秒后死亡。撤退中（队长喊撤后 15 秒内，party._retreat 未过期）不协助
        _rt199 = getattr(party, "_retreat", None)
        if _rt199 and time.time() < _rt199[0]:
            log_every(me.a, "p199_noassist", 20, "[P199] 撤退中，不停下协助队友，先撤到撤退点")
            return False
        # P314：自己在营地危险区内且 30 分钟内这一带已有人死过：不停下协助（怪少也不协助），先走出方框
        try:
            _h314 = _camp_hot(0, (p[0], p[1]))
        except Exception:   # noqa: BLE001
            _h314 = 0
        if _h314:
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
                    if _lv341 and _mn341 and _lv341 <= _mn341 - 5 and not any(
                            (y.st.get("hp_pct") or 100) < 60 for y in party.members if y.st.get("combat")):
                        log_every(me.a, "p341_noassist", 30, f"[P341] 赶路中 lv{_lv341} 灰怪在打队友，不停下协助")
                        continue
                    return True
    except Exception:   # noqa: BLE001
        return False
    return False


_lib.MATE_FIGHT = _mate_fight
_lib_goto = goto


def goto(a, *args, **kw):  # noqa: F811 — leader walks: followers first
    p = _PARTY_OF_LEADER.get(a.n)
    if p is not None and p.leader.a is a:
        try:
            start_follow(p)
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


def _gear_gain(y, inf, eqs):
    import items as I
    if y.name not in eqs:
        eqs[y.name] = y.a.call("equipment")
    return I.upgrade_value(y.a, y.cls, y.level, eqs[y.name], inf, lead=I.SOON)


def _mailbox(x, mail_r):
    return next((e for e in x.look(limit=60) if e.get("kind") == "object"
                 and (e.get("go_type") == 19 or "Mailbox" in e.get("name", "")) and e.get("distance", 99) < mail_r), None)


def _mail_item(x, to, it, why, mail_r):
    box = _mailbox(x, mail_r)
    if not box or x.bag_items().get("money", 0) < MAT.POSTAGE:
        import items as I
        I.reserve(it["id"], to)           # 小问题（第 30 轮）：留着寄，不分给别人、清包不卖
        log_every(x.a, f"gear_mail:{it['id']}:{to}", 1800, f"[装备] {it['name']} {why}，下次顺路经过邮箱时寄给 {to}")
        return False
    goto(x.a, *box["pos"], tol=3)
    r = x.a.call("send_mail", target=box["id"], to=to, subject=f"装备 {it['name']}", body=why, item=str(it["id"]))
    ok = MAT.mail_ok(r)
    log(x.a, f"[装备] 邮寄 {it['name']} → {to}（{why}）：{'成功' if ok else str(r)[:100]}")
    if ok:
        import items as I
        I._RESERVED.pop(it["id"], None)
    if not ok and "soulbound" in str(r).lower():
        import items as I
        I.mark_bound(x.name, it["id"])    # 小问题：服务器回 soulbound 就记成已绑定，不再分配 / 交易
    return ok


# 小问题（第 30 轮）：清包不卖留给另一队的装备（actions 不在热更新列表，这里包一层 junk_ids）
if not hasattr(_actions.Member, "_raw_junk_ids"):
    _actions.Member._raw_junk_ids = _actions.Member.junk_ids


def _junk_ids_keep_reserved(self, keep_ids=()):
    import items as I
    return [i for i in _actions.Member._raw_junk_ids(self, keep_ids) if not I.reserved(i)]


_actions.Member.junk_ids = _junk_ids_keep_reserved


_DE_COOLDOWN = globals().get("_DE_COOLDOWN") or {}   # P310：(角色, 物品 id) → 到期时间，交易没交出去的物品暂不再交


def _still_in_bag(x, iid):
    try:
        return any(i.get("id") == iid for i in x.bag_items().get("items", []))
    except Exception:   # noqa: BLE001
        return False


def _gear_member(x, party, mail_r=40):
    """x 包里自己和队友都穿不了的可交易装备：另一队有人能穿（含 ≤2 级后能穿）就寄给他；
    两队都没人能穿的绿装及以上交给附魔师分解。同队的分配仍由 distribute_gear 做。"""
    import items as I
    others = [y for p in _PARTY_OF_LEADER.values() if p is not party for y in p.members]
    ench = next((y for y in _all_members() if y.name == ENCHANTER), None)
    eqs = {}
    did = False
    worn = {v.get("id") for v in (x.a.call("equipment").get("slots") or {}).values()}
    for it in x.bag_items().get("items", []):
        inf = I.info(x.a, it["id"])
        if not I.is_equipment(inf) or inf.get("stackable") or it["id"] in worn:
            continue
        if str(it["id"]) in _PROF_TOOLS_IDS or inf.get("bind") == "quest" or I.is_bound(x.name, it["id"], inf):
            continue                                        # 已绑定的寄不出去（用不到的由 junk_ids 卖掉）
        if any(_gear_gain(y, inf, eqs) > 0 for y in party.members):
            continue                                        # 自己或队友能穿：distribute_gear 处理
        far = [(y, _gear_gain(y, inf, eqs)) for y in others]
        far = [(y, g) for y, g in far if g > 0]
        if far:
            y = max(far, key=lambda t: ((inf.get("required_level") or 0) <= t[0].level, t[1]))[0]
            did = _mail_item(x, y.name, it, "另一队能穿", mail_r) or did
            continue
        if (inf.get("quality_id") or 0) < 2 or ench is None or x is ench:
            continue                                        # 白装由 junk_ids 卖掉；附魔师自己的等分解
        if time.time() < _DE_COOLDOWN.get((x.name, it["id"]), 0):
            continue                                        # P310：交易没把它交出去（已绑定），30 分钟内不再交
        if ench in party.members:
            if party.hold:                                  # 全队办事中：锁在队长手里，办完后统一交易
                q = party.__dict__.setdefault("_de_queue", [])
                if not any(g is x and i == it["id"] for g, i, _ in q):
                    q.append((x, it["id"], it["name"]))
                continue
            ok = _actions.trade(x, ench, [it["id"]])
            if ok and _still_in_bag(x, it["id"]):
                ok = False
                _DE_COOLDOWN[(x.name, it["id"])] = time.time() + 1800
                log(x.a, f"[P310] {it['name']} 交易后还在包里（已绑定），30 分钟内不再交给附魔师")
            log(x.a, f"[装备] {it['name']} 两队都穿不了，交给附魔师 {ench.name} 分解：{'成功' if ok else '失败'}")
            did = did or ok
        else:
            did = _mail_item(x, ench.name, it, "两队都穿不了，交给附魔师分解", mail_r) or did
    if x is ench:
        _disenchant_pending(x, eqs)
    return did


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


def _disenchant_pending(x, eqs):
    """附魔师包里两队都穿不了的绿装及以上：分解。接口不支持对物品施法时先留着（会存银行）。"""
    import items as I
    if not any(s.get("id") == DISENCHANT_SPELL for s in x.spells()):
        return
    worn = {v.get("id") for v in (x.a.call("equipment").get("slots") or {}).values()}
    for it in x.bag_items().get("items", []):
        inf = I.info(x.a, it["id"])
        if not I.is_equipment(inf) or it["id"] in worn or (inf.get("quality_id") or 0) < 2 \
                or inf.get("bind") == "quest" or any(_gear_gain(y, inf, eqs) > 0 for y in _all_members()):
            continue
        if not ITEM_SPELL_API:
            log_every(x.a, f"de_wait:{it['id']}", 3600,
                      f"[分解] {it['name']} 两队都穿不了，该分解；MCP 还不能对物品施法，先留着")
            continue
        if x.st.get("combat"):
            return
        fails = x.__dict__.setdefault("_de_fail", {})
        if not x.__dict__.get("_de_fail_reset_1925"):
            # api 001925（服务器 changelog）：分解读条结束后服务器自动拿走战利品，物品被分解掉，修好了 001920 的「没完成」。
            # 之前按 6 小时记下的失败清掉，以后失败只退避 30 分钟
            x._de_fail_reset_1925 = True
            fails.clear()
        if fails.get(it["id"], 0) > time.time():
            continue                                   # 刚失败过：30 分钟内不再试（不反复失败）
        r = x.a.call("cast", spell=DISENCHANT_SPELL, item=it["id"])
        if not (isinstance(r, dict) and r.get("ok")):
            fails[it["id"]] = time.time() + DE_RETRY_S
            log_every(x.a, f"de_fail:{it['id']}", 3600, f"[分解] {it['name']} 分解不了：{str(r)[:100]}")
            continue
        time.sleep((r.get("cast_ms") or 3000) / 1000 + 1.0)   # 读条 3 秒：期间不动，不放别的技能
        left = any(i["id"] == it["id"] for i in x.bag_items().get("items", []))
        if left:
            fails[it["id"]] = time.time() + DE_RETRY_S
        log(x.a, f"[分解] {it['name']}：{'失败（物品还在，30 分钟后再试）' if left else '成功'}")


DE_RETRY_S = 1800      # api 001925 起服务器修好了分解；失败后 30 分钟再试（原来按服务器 bug 退避 6 小时）


# 附魔效果 → 需要的属性；穿戴者职业的 WANTS 里有才上（Health/Stamina 人人都要）
_ENCH_STAT = {"Health": "sta", "Stamina": "sta", "Mana": "int", "Intellect": "int", "Spirit": "spi",
              "Strength": "str", "Agility": "agi", "Deflect": "def", "Defense": "def", "Absorption": "any",
              "Protection": "any", "Beastslayer": "melee", "Striking": "melee", "Impact": "melee"}
_ENCH_SLOT = {"Bracer": ["wrists"], "Chest": ["chest"], "Cloak": ["back"], "Boots": ["feet"],
              "Gloves": ["hands"], "Shield": ["off_hand"], "2H Weapon": ["main_hand"], "Weapon": ["main_hand"]}
_TANKS = {"warrior", "paladin"}
_MELEE = {"warrior", "paladin", "rogue"}


def enchant_fits(cls, effect_stat):
    import items as I
    if effect_stat in ("sta", "any"):
        return True
    if effect_stat == "def":
        return cls in _TANKS
    if effect_stat == "melee":
        return cls in _MELEE
    return effect_stat in I.WANTS.get(cls, set())


def enchant_plan(ench):
    """附魔师会的附魔 × 两队成员身上的高价值装备：只挑属性符合穿戴者职业的组合。返回 [(人, 部位, 物品名, 附魔)]。"""
    import items as I
    plan = []
    for s in ench.spells():
        n = s.get("name", "")
        if not n.startswith("Enchant ") or " - " not in n:
            continue
        slot_word, effect = n[len("Enchant "):].split(" - ", 1)
        stat = next((v for k, v in _ENCH_STAT.items() if k in effect), None)
        slots = _ENCH_SLOT.get(slot_word)
        if not stat or not slots:
            continue
        for y in _all_members():
            if not enchant_fits(y.cls, stat):
                continue
            worn = (y.a.call("equipment").get("slots") or {})
            for sl in slots:
                w = worn.get(sl)
                inf = I.info(y.a, w["id"]) if w else None
                if not inf or not high_value(inf, y.level):
                    continue
                if w.get("enchant"):
                    continue                     # api 001927 起 equipment 显示永久附魔：已经附过的不再附
                if slot_word == "Shield" and "shield" not in str(inf.get("slot")):
                    continue
                if slot_word == "2H Weapon" and inf.get("slot") != "two_hand":
                    continue
                plan.append((y.name, sl, w.get("name"), n))
    return plan


def enchant_gear(x, party):
    """附魔师在城镇时：按 enchant_plan 给队友的高价值装备上附魔。接口不支持对物品施法时只记录计划。"""
    if x.name != ENCHANTER:
        return
    plan = enchant_plan(x)
    if not plan:
        return
    if not ITEM_SPELL_API:
        log_every(x.a, "ench_plan", 3600, "[附魔] 可做（等 MCP 支持对物品施法）：" +
                  "；".join(f"{p[0]} {p[2]} ← {p[3]}" for p in plan[:6]))
        return
    # api 001927 起可以通过交易窗口的「不会被交易」格给队友的装备附魔（_enchant_mate）
    done = x.__dict__.setdefault("_ench_done", set())
    mine = [p for p in plan if p[0] == x.name and (p[1], p[2], p[3]) not in done]
    other = [p for p in plan if p[0] != x.name and (p[0], p[1], p[2], p[3]) not in done]
    mates = {y.name: y for y in (party.members if party is not None else [])}
    for who, slot, iname, spell in other[:2]:           # 每次路过城镇最多给 2 件
        y = mates.get(who)
        if y is None or x.st.get("combat") or y.st.get("combat"):
            continue
        if x.__dict__.get("_ench_notool", {}).get(spell, 0) > time.time():     # P338：缺附魔棒的附魔不再开交易窗口去试
            continue
        done.add((who, slot, iname, spell))               # 成功失败都只试一次，失败原因写日志
        try:
            _enchant_mate(x, y, slot, iname, spell)
        except Exception as ex:   # noqa: BLE001
            log(x.a, f"[附魔] 给 {who} 的 {iname} 附魔出错：{repr(ex)[:100]}")
    for who, slot, iname, spell in mine:
        if x.st.get("combat"):
            return
        sp = x.spell(spell) or {}
        if not sp.get("id"):
            continue
        # P326：缺工具（code 120，如 Arcane Rod）的配方 60 分钟内不再试
        _nt = x.__dict__.setdefault("_ench_notool", {})
        if _nt.get(spell, 0) > time.time():
            continue
        r = x.a.call("cast", spell=sp["id"], item_slot=slot)
        done.add((slot, iname, spell))                       # 成功失败都只试一次，失败原因写日志
        if not (isinstance(r, dict) and r.get("ok")):
            if "code 120" in str(r) or "required tool" in str(r):
                _nt[spell] = time.time() + 3600
            log(x.a, f"[附魔] {iname} ← {spell}：做不了 {str(r)[:100]}")
            continue
        time.sleep((r.get("cast_ms") or 5000) / 1000 + 1.0)
        log(x.a, f"[附魔] {iname} ← {spell}：已施放")


def _enchant_mate(x, y, slot, iname, spell):
    """api 001927：附魔师 x 给队友 y 身上 slot 的装备附魔。流程同游戏客户端：
    y 先卸下这件 → 两人互相 interact 开交易 → y 把它放进「不会被交易」格（not_traded）→ x 对交易格施法
    → 双方确认，附魔生效、材料扣掉，装备留在 y 手里 → y 按原来的部位穿回去。"""
    sp = x.spell(spell) or {}
    if not sp.get("id"):
        return False
    got = []
    for mem in (x, y):
        if not mem.lock.acquire(timeout=20):
            for g in got:
                g.lock.release()
            return False
        got.append(mem)
    iid = None
    try:
        y.status()
        if dist(x.pos, y.pos) > 30:
            log(x.a, f"[附魔] {y.name} 离我 {round(dist(x.pos, y.pos))} 码，这次不给 {iname} 附魔")
            return False
        goto(x.a, *y.pos, tol=3)
        w = (y.a.call("equipment").get("slots") or {}).get(slot) or {}
        if w.get("name") != iname or w.get("enchant"):
            return False
        iid = w.get("id")
        r = y.a.call("unequip", slot=slot)
        if isinstance(r, dict) and r.get("error"):
            log(x.a, f"[附魔] {y.name} 卸不下 {iname}：{str(r.get('error'))[:80]}")
            iid = None
            return False
        xid = next((e["id"] for e in y.look(limit=30) if e["name"] == x.name), None)
        yid = next((e["id"] for e in x.look(limit=30) if e["name"] == y.name), None)
        if not xid or not yid:
            return False
        y.a.call("interact", target=xid)
        time.sleep(1)
        x.a.call("interact", target=yid)
        for _ in range(6):
            time.sleep(1)
            if y.a.call("trade_status").get("window_open"):
                break
        else:
            log(x.a, f"[附魔] 和 {y.name} 开不了交易窗口")
            return False
        r = y.a.call("trade_offer_item", item=iid, not_traded=True)
        if isinstance(r, dict) and r.get("error"):
            log(x.a, f"[附魔] {y.name} 放不进「不会被交易」格：{str(r.get('error'))[:80]}")
            return False
        time.sleep(0.8)
        r = x.a.call("cast", spell=sp["id"], item_slot="trade")
        if not (isinstance(r, dict) and r.get("ok")):
            if "code 120" in str(r) or "required tool" in str(r):    # P338：缺附魔棒，60 分钟内这个附魔不再试（原来只有给自己附魔的路径记）
                x.__dict__.setdefault("_ench_notool", {})[spell] = time.time() + 3600
            log(x.a, f"[附魔] {iname} ← {spell}：做不了 {str((r or {}).get('error') or r)[:100]}")
            return False
        time.sleep((r.get("cast_ms") or 5000) / 1000 + 0.8)
        y.a.call("trade_accept")
        time.sleep(0.5)
        x.a.call("trade_accept")
        time.sleep(2)
        ok = not y.a.call("trade_status").get("trading")
        log(x.a, f"[附魔] 通过交易窗口给 {y.name} 的 {iname} 附魔 {spell}：{'成功' if ok else '没完成'}")
        return ok
    finally:
        try:
            if y.a.call("trade_status").get("trading"):
                y.a.call("trade_cancel")
        except Exception:   # noqa: BLE001
            pass
        if iid:                                           # 无论成败都按原部位穿回去
            r = y.a.call("equip", item=iid, slot=slot)
            if isinstance(r, dict) and r.get("error"):
                log(y.a, f"[附魔] {iname} 穿回 {slot} 失败：{str(r.get('error'))[:80]}")
        for g in got:
            g.lock.release()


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


def _bag_group(it):
    n = it.get("name", "")
    c = _ITEM_CLASS.get(str(it.get("id")))
    if n == "Hearthstone" or str(it.get("id")) in _PROF_TOOLS_IDS or c in (0, 12) or n.startswith("Conjured"):
        return "常用"
    if c in (5, 7):
        return "材料"
    if c in (2, 4):
        return "装备"
    return "其他"


def _organize_plan(cons):
    """{item id: 目标包}。按用途顺序，把同一种东西的所有堆一起依次填进 backpack、bag1、bag2…
    move_item 只能按 id 指定物品（多堆时服务器自己挑一堆），所以目标按 id 定，同 id 的堆放在同一个包。"""
    order = [c["container"] for c in cons]
    size = {c["container"]: c.get("size", 0) for c in cons}
    ids = {}
    for c in cons:
        for it in c.get("items") or []:
            ids.setdefault(it["id"], []).append(it)
    want, ci, used = {}, 0, 0
    for g in _ORDER:
        for iid, its in ids.items():
            if _bag_group(its[0]) != g:
                continue
            while ci < len(order) - 1 and used + len(its) > size[order[ci]]:
                ci, used = ci + 1, 0
            want[iid] = order[ci]
            used += len(its)
    return want


def organize_bags(x, force=False):
    if not force and time.time() - getattr(x, "_org_t", 0) < ORGANIZE_EVERY:
        return 0
    x._org_t = time.time()
    moved, want = 0, None
    for _pass in range(4):                    # 每一轮重读背包：先挪出去的腾了位，下一轮才挪得进来
        inv = x.a.call("inventory")
        cons = (inv.get("containers") if isinstance(inv, dict) else None) or []
        if len(cons) < 2:
            return moved
        want = want or _organize_plan(cons)   # 目标第一次算好就固定，免得每轮挪来挪去
        free = {c["container"]: c.get("free", 0) for c in cons}
        first = {}
        for c in cons:                         # 服务器按 backpack、bag1… 的顺序挑第一堆来移
            for it in c.get("items") or []:
                first.setdefault(it["id"], c["container"])
        out = [(c["container"], it["id"]) for c in cons for it in c.get("items") or []
               if want.get(it["id"]) and want[it["id"]] != c["container"] and first[it["id"]] != want[it["id"]]]
        if not out:
            break
        step = 0
        for cur, iid in out:
            tgt = want[iid]
            if free.get(tgt, 0) <= 0 or moved >= ORGANIZE_MAX:
                continue
            r = x.a.call("move_item", item=str(iid), destination=tgt)
            if isinstance(r, dict) and r.get("ok"):
                free[tgt] -= 1
                moved += 1
                step += 1
        if not step or moved >= ORGANIZE_MAX:
            break
    if moved:
        log(x.a, f"[背包] 卖完东西整理背包：移动 {moved} 组（主背包放常用品，其后依次是材料、装备、其他）")
    return moved


_prev_sell_at = getattr(_M, "_orig_sell_at", None) or _M.sell_at
_M._orig_sell_at = _prev_sell_at


TOOL_FAMILY = (("Fishing Pole", "鱼竿"), ("Mining Pick", "矿锄"), ("Skinning Knife", "剥皮刀"),
               ("Blacksmith Hammer", "铁匠锤"), ("Rod", "附魔棒"),
               # 用户 2026-11-21「其他生活职业的道具也标记成不可售卖」：工程扳手 / 微调器、烹饪的火石
               ("Arclight Spanner", "工程扳手"), ("Gyromatic Micro-Adjustor", "微调器"),
               ("Flint and Tinder", "火石"))


def tool_family(name):
    """专业工具属于哪一类（按名字：Strong Fishing Pole、Big Iron Fishing Pole 都算鱼竿）。不是工具返回 None。
    用户 2026-11-21：附魔棒（Runed Copper Rod、Runed Silver Rod……）也算专业工具，不卖；附魔回城才做，所以存银行"""
    n = name or ""
    for key, _zh in TOOL_FAMILY:
        if key == "Rod":
            if n.startswith("Runed ") and n.endswith(" Rod"):
                return key
        elif key in n:
            return key
    return None


def sell_extra_tools(x, vendor_name):
    """用户 2026-11-20：每类专业工具只留 1 个、留品质最高的（比如更高级的鱼竿），多的卖掉。
    品质相同比物品等级。sell 一次只卖一件（一个栈），所以多余几件就调几次。"""
    import items as I
    inv = x.bag_items().get("items", [])
    fam = {}
    for it in inv:
        f = tool_family(it["name"])
        if f:
            fam.setdefault(f, []).append(it)
    extra = []
    for f, its in fam.items():
        def rank(it):
            inf = I.info(x.a, it["id"]) or {}
            return (inf.get("quality_id", it.get("quality") or 1), inf.get("item_level") or 0)
        its = sorted(its, key=rank, reverse=True)
        extra += its[1:]
    if not extra:
        return 0
    ent = next((e for e in x.look(limit=40) if e["name"] == vendor_name), None)
    if not ent:
        return 0
    n = 0
    for it in extra:
        r = x.a.call("sell", target=ent["id"], item=it["id"], count=1)
        if isinstance(r, dict) and not r.get("error"):
            n += 1
    if n:
        log(x.a, f"[背包] 专业工具每类只留品质最高的 1 个：卖掉多余的 {n} 件（{'、'.join(sorted({it['name'] for it in extra}))}）")
    return n


def _sell_at_then_organize(self, vendor_name):
    try:
        sell_extra_tools(self, vendor_name)
    except Exception as ex:   # noqa: BLE001
        log(self.a, f"[背包] 卖多余工具出错：{repr(ex)[:80]}")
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


# ---------------- 一直完成不了的任务自动跳过（用户 2026-11-21） ----------------
# 任务当 focus 累计 STALL_S 秒、全队在这个任务上的进度一直没涨 → 加进跳过名单（Q.SKIP_QUESTS，所有选目标的地方都看它），
# 原因写进 bot/quest_skips.json 和 run.log「[任务跳过]」。要恢复某个任务：从 quest_skips.json 删掉那一条（热更新时重新读）。
STALL_S = 45 * 60
STALL_GAP = 120                      # 两次 pick_focus 间隔超过这个（离线、重启）不算进累计时间
QUEST_SKIPS = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "quest_skips.json")


def _load_skips():
    try:
        return {int(k): v for k, v in _json.load(open(QUEST_SKIPS, encoding="utf-8")).items()}
    except (OSError, ValueError):
        return {}


def _save_skips(d):
    tmp = QUEST_SKIPS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        _json.dump({str(k): v for k, v in d.items()}, f, ensure_ascii=False, indent=1)
    _os.replace(tmp, QUEST_SKIPS)


Q.SKIP_QUESTS |= set(_load_skips())


def _quest_progress(party, qid):
    """全队这个任务的进度：每人已完成目标数之和，任务已完成的人额外记大数。"""
    tot = 0
    for mem in party.members:
        for q in Q.quest_log(mem):
            if q.get("id") != qid:
                continue
            if q.get("status") == "complete":
                tot += 1000
            tot += sum(o.get("have") or 0 for o in q.get("objectives_progress") or [])
    return tot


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
    if s[0] < STALL_S:
        return
    title = next((q.get("title") for mem in party.members for q in Q.quest_log(mem) if q.get("id") == qid), str(qid))
    why = _stall_reason(m, party, qid, title, round(s[0] / 60))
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


def _orders_load():
    try:
        with open(ORDERS_PATH) as f:
            d = _json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:   # noqa: BLE001
        return {}


def _orders_save(d):
    tmp = ORDERS_PATH + ".tmp"
    with open(tmp, "w") as f:
        _json.dump(d, f, ensure_ascii=False, indent=1)
    _os.replace(tmp, ORDERS_PATH)


def cur_order(m, party):
    """当前这一步指令（带 left：还没做完的任务 id）；做完 / 超时的步骤出队。没有指令返回 None。"""
    d = _orders_load()
    steps = d.get("steps") or []
    if not steps:
        party.__dict__["_order"] = None
        return None
    logs = [q for mem in party.members for q in Q.quest_log(mem)]
    changed = False
    left = []
    while steps:
        s = steps[0]
        ids = [int(x) for x in s.get("ids") or []]
        if s.get("do") == "quest":
            left = [i for i in ids if any(q.get("id") == i and q.get("status") == "incomplete" for q in logs)]
        elif s.get("do") == "learn":
            # 用户 2026-11-23「法师应该可以去学习裁缝技能了」：{"do":"learn","who":名字,"skill":专业,"max_at_least":150}
            # 这个人的专业上限到了 max_at_least 就算完成；学 ORDER_TURNIN_TRIES 趟还没升也出队
            mem = next((x for x in party.members if x.name == s.get("who")), None)
            mx = _order_skill_max(mem, s.get("skill")) if mem else None
            left = [0] if (mx is not None and mx < (s.get("max_at_least") or 0)
                           and (s.get("tries") or {}).get("0", 0) < ORDER_TURNIN_TRIES) else []
        elif s.get("do") in ("dungeon", "escort"):
            # 用户 2026-11-24「Atlas：规划副本」/「护送任务能顺利完成吗」：bot/dungeon.py / bot/escort.py 做完写 done
            left = [] if s.get("done") else [0]
        elif s.get("do") == "accept":
            # 用户 2026-11-23「去西部荒野把绿色和黄色任务都做了」：有人还能接、没接的任务去发布者那里接
            tries = s.get("tries") or {}
            left = [i for i in ids if tries.get(str(i), 0) < ORDER_TURNIN_TRIES and _order_need_accept(party, i)]
        else:
            tries = s.get("tries") or {}
            left = [i for i in ids if tries.get(str(i), 0) < ORDER_TURNIN_TRIES
                    and any(q.get("id") == i and q.get("status") == "complete" for q in logs)]
        if "until" not in s:
            if not arm:
                break                    # 还没真正开始执行（死亡 / 清包 / 修理时被顺带读到）：不开始计时
            s["until"] = time.time() + (s.get("max_min") or 120) * 60
            changed = True
        if left and time.time() < s["until"]:
            break
        log(m.a, f"[指令] {'完成' if not left else '超时放弃'}：{s.get('desc') or s.get('do')}")
        steps.pop(0)
        changed = True
        left = []
    if changed:
        d["steps"] = steps
        _orders_save(d)
    if not steps:
        party.__dict__["_order"] = None
        return None
    o = dict(steps[0], left=left)
    party.__dict__["_order"] = o
    return o


def order_turnin_try(m, qid):
    """指令里的交任务：记一次尝试（到 ORDER_TURNIN_TRIES 次就不再强制去）。"""
    d = _orders_load()
    steps = d.get("steps") or []
    if steps and steps[0].get("do") == "turn_in":
        t = steps[0].setdefault("tries", {})
        t[str(qid)] = t.get(str(qid), 0) + 1
        _orders_save(d)


def _turnin_order(m, party, forced):
    """group_turn_in 的遍历顺序：指令里的任务排最前（按交任务点远近），其余保持原顺序。"""
    pairs = [(mem, q) for mem in party.members for q in Q.quest_log(mem)]
    if not forced:
        return [(mem, [q]) for mem, q in pairs]

    def _d(q):
        p = quest_ender_pos(m.map, q.get("id"))
        return dist(m.pos, p) if p else 1e9
    first = sorted([x for x in pairs if x[1].get("id") in forced], key=lambda x: _d(x[1]))
    return [(mem, [q]) for mem, q in first + [x for x in pairs if x[1].get("id") not in forced]]


def _order_skill_max(mem, skill):
    """指令 learn：这个人某个专业的当前上限（skills 接口，60 秒缓存）；没学这个专业返回 None。"""
    c = mem.__dict__.get("_osk")
    if not c or time.time() - c[0] > 60:
        try:
            r = mem.a.call("skills")
            c = (time.time(), {s.get("name"): s.get("max") or 0 for s in (r.get("skills") or [])})
        except Exception:   # noqa: BLE001
            return None
        mem._osk = c
    return c[1].get(skill)


def _order_givers(map_id, qid):
    """任务发布 NPC（数据库）：[(名字, (x, y, z))]，只算这张地图。"""
    import sqlite3
    try:
        db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
        return [(n, (x, y, z)) for n, x, y, z in db.execute(
            "SELECT t.name, c.position_x, c.position_y, c.position_z FROM creature_questrelation q "
            "JOIN creature_template t ON t.entry = q.id JOIN creature c ON c.id = q.id "
            "WHERE q.quest = ? AND c.map = ?", (qid, map_id))]
    except Exception:   # noqa: BLE001
        return []


def _order_need_accept(party, qid):
    """有队员还没接这个任务、也没交过、等级够、不是灰色、前置任务交过了。"""
    import sqlite3
    try:
        db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
        r = db.execute("SELECT QuestLevel, MinLevel, PrevQuestId FROM quest_template WHERE entry = ?", (qid,)).fetchone()
    except Exception:   # noqa: BLE001
        r = None
    if not r:
        return False
    qlv, minlv, prev = r
    done = Q._done_map()
    for x in party.members:
        mine = done.get(x.name, set())
        if qid in mine or any(q.get("id") == qid for q in Q.quest_log(x)):
            continue
        if (x.level or 0) < (minlv or 0) or Q.is_gray(qlv, x.level or 1):
            continue
        if prev and prev > 0 and prev not in mine:
            continue
        return True
    return False


def order_step(m, party, o):
    """leader_tick：执行 learn / accept / dungeon 指令的一步。做了事返回 True。"""
    if o.get("do") in ("dungeon", "escort") and o.get("left"):
        d = _orders_load()
        st = (d.get("steps") or [{}])[0]
        mod = _dungeon_mod() if o.get("do") == "dungeon" else _escort_mod()
        return bool(mod.tick(m, party, st, lambda: _orders_save(d)))
    if o.get("do") == "learn" and o.get("left"):
        d = _orders_load()
        st = (d.get("steps") or [{}])[0]
        if time.time() - st.get("_t", 0) < 300:                  # 一趟学专业最多每 5 分钟发起一次
            return False
        st["_t"] = time.time()
        st.setdefault("tries", {})["0"] = st.get("tries", {}).get("0", 0) + 1
        _orders_save(d)
        party._prof_t = 0
        party._prof_ok = time.time() + 1200
        log(m.a, f"[指令] {o.get('who')} 去学 {o.get('skill')}（上限要到 {o.get('max_at_least')}）")
        return bool(P.group_learn(m, party, party.at_npc))
    if o.get("do") == "accept" and o.get("left"):
        best = None
        for qid in o["left"]:
            for n, p in _order_givers(m.map, qid):
                d0 = dist(m.pos, p)
                if best is None or d0 < best[0]:
                    best = (d0, qid, n, p)
        d = _orders_load()
        st = (d.get("steps") or [{}])[0]
        if not best:
            for qid in o["left"]:
                st.setdefault("tries", {})[str(qid)] = ORDER_TURNIN_TRIES   # 找不到发布者：不再试
            _orders_save(d)
            return False
        _, qid, n, p = best
        st.setdefault("tries", {})[str(qid)] = st.get("tries", {}).get(str(qid), 0) + 1
        _orders_save(d)
        log(m.a, f"[指令] 全队去 {n} 接任务 {qid}（{round(dist(m.pos, p))} 码，{eta_txt(dist(m.pos, p))}）")
        party.at_npc(n, list(p), accept_fn(party))
        return True
    return False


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
            # （P276「行程超时」停了 90 分钟，指令选不上它，全队去做 Starving Dire Wolf），并解除停用
            _ok = [i for i in o["left"] if (o.get("force") or party.skip_focus.get(i, 0) < _now) and i not in Q.SKIP_QUESTS]
            if o.get("force"):
                for i in _ok:
                    if party.skip_focus.pop(i, None):
                        log_every(m.a, f"ordforce:{i}", 120, f"[指令] 任务 {i} 之前被停，用户指令带 force，解除")
            _cand = _ok
        if o and o["do"] == "quest" and _cand:
            _hold = {i: sum(1 for x in party.members for q in Q.quest_log(x)
                            if q.get("id") == i and q.get("status") == "incomplete") for i in _cand}
            # 多个任务时：当前目标还没做完就继续；否则先做持有人数最多的
            k = party.focus if party.focus in _hold else max(_cand, key=lambda i: (_hold[i], -o["left"].index(i)))
            if party.focus != k:
                log(m.a, f"[指令] 当前目标任务改为 {k}（{o.get('desc') or '用户指定'}）")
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


def quest_center(m, party):
    """手上任务的位置中心（同一张地图），以及参与计算的点数。没有就 (None, 0)。"""
    pts = []
    giveup = set(Q.SKIP_QUESTS) | set(getattr(RC.book(party), "SKIP_QUESTS", ()) or ())
    seen = set()
    for mem in party.members:
        for q in Q.quest_log(mem):
            qid = q.get("id")
            if qid in seen or qid in giveup or too_low(party, q.get("level")):
                continue
            seen.add(qid)
            if q.get("status") == "complete":
                p = quest_ender_pos(m.map, qid)
                if p:
                    pts.append(tuple(p[:2]))
                continue
            g = Q.guide().get(qid) or {}
            best = None
            for o in g.get("objectives") or []:
                names = [o.get("target")] + [s.get("name") for s in (o.get("sources") or []) if s.get("kind") == "kill_loot"]
                for n in names:
                    for p in (db_spawns(m.map, n) if n else []):
                        d = dist(m.pos, p)
                        if best is None or d < best[0]:
                            best = (d, tuple(p[:2]))
            if best:
                pts.append(best[1])
    if not pts:
        return None, 0
    near = [p for p in pts if dist(m.pos, p) <= HEARTH_QUEST_R]     # 远处（别的区域）的任务不算：不在这里做
    if not near:
        return None, 0
    pts = near
    if len(pts) < 3:                                              # 点太少时中位数会拼出两个点之外的坐标，用平均
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)), len(pts)
    xs, ys = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    return (xs[len(xs) // 2], ys[len(ys) // 2]), len(pts)        # 中位数：不被一两个远处任务拉偏


def best_inn(m, party):
    """(旅店名, 坐标, 离任务中心距离, 任务中心, 点数)；算不出来返回 None。"""
    c, n = quest_center(m, party)
    if c is None:
        return None
    inns = [(dist(c, pos[:2]), name, pos) for hub, name, mp, pos in _INNS
            if mp == m.map and hub not in CAPITAL_ZONES and name not in CAPITAL_INNS]
    # P329：旅店所在子区域探索等级 ≥ 队伍等级 +HIGH_ZONE_ABOVE 就不绑（12:46 全队绑到 Darkshire（25 级），
    # 之后炉石每次都落在高等级区，_high_zone_guard 退回→追队/回炉石→再进来，60 分钟 ≈50 次循环）
    try:
        _plv = party_level(party)
        safe_inns = [t for t in inns if (_area_level(m.map, t[2][:2]) or 0) < _plv + HIGH_ZONE_ABOVE]
        if safe_inns:
            inns = safe_inns
    except Exception:   # noqa: BLE001
        pass
    if not inns:
        return None
    d, name, pos = min(inns)
    return name, pos, d, c, n


_bind_new_hub_raw = bind_new_hub
_bind_inn_raw = bind_inn


def _wrong_inn(m, party, name):
    """要绑的旅店不是离任务中心最近的那个：返回最近的那个的名字；没法判断返回 None。"""
    b = best_inn(m, party)
    if not b or b[0] == name:
        return None
    return b[0]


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


def _bind_missing(party, name, pos, res, tag="炉石"):
    """P304：at_npc 没走到旅店老板的人不在 res 里（Linyeshfive 22:07 就是这样），炉石仍绑在旧处，
    之后两次读炉石都落在同一个别的旅店、步行 1653 码穿营地死亡。绑定后对缺的人单独补绑一次，
    仍绑不上的写日志并记到 party._unbound，供 _rehearth 识别「落点固定」。返回补绑后的 res。"""
    res = dict(res or {})
    miss = [x for x in party.members if not res.get(x.name)]
    party.__dict__["_unbound"] = []
    for x in miss:
        try:
            if (x.st.get("life") or {}).get("state") == "dead":
                party._unbound.append(x.name)
                continue
            # P304 第 3 次重开（09:36 补绑结果 {}、既无成功也无原因）：Linyeshfive 离旅店 1246+ 码，原来只走一段
            # 就 look，没看到老板就静默记「未绑定」。现在最多走 4 段（每段结束都 status + look），
            # 看到老板才 set_home，失败时把原因（离老板多远、set_home 返回）写进日志
            ent, why = None, ""
            for _leg in range(4):
                x.status()
                if (x.st.get("life") or {}).get("state") == "dead":
                    why = "走路途中死亡"
                    break
                att = [a for a in x.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 30]
                if x.st.get("combat") and att:
                    x.fight(min(att, key=lambda a: a.get("distance") or 99)["id"], timeout=45)
                ent = next((e for e in x.look(limit=60) if e["name"] == name), None)
                if ent:
                    break
                if dist(x.pos, pos) <= 10:
                    why = "已在旅店点但 look 看不到老板"
                    break
                goto(x.a, *pos, tol=4, timeout=min(300, dist(x.pos, pos) / 5 + 60))
            if ent and ent["distance"] > 4:
                goto(x.a, *ent["pos"], tol=3.5)
            if ent:
                r = x.a.call("set_home", target=ent["id"])
                if r and not (isinstance(r, dict) and r.get("error")):
                    res[x.name] = r
                    log(x.a, f"[{tag}] P304 补绑成功：{name}")
                    continue
                why = f"set_home 返回 {str(r)[:80]}"
            elif not why:
                x.status()
                why = f"走 4 段后仍离旅店 {round(dist(x.pos, pos))} 码，看不到老板"
            log(x.a, f"[{tag}] P304 补绑失败：{why}")
            party._unbound.append(x.name)
        except Exception as ex:   # noqa: BLE001
            party._unbound.append(x.name)
            log(x.a, f"[{tag}] P304 补绑出错：{repr(ex)[:80]}")
    if party._unbound:
        log(party.leader.a, f"[{tag}] 未绑定：{party._unbound}（炉石仍绑在旧处，读炉石会落到别的旅店，不要步行穿营地回队）")
    return res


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


def _cloth_mobs(map_id, lo, hi):
    key = (map_id, lo, hi)
    if key not in _CLOTH_MOBS:
        import sqlite3
        out = []
        try:
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            q = ("SELECT DISTINCT ct.Name FROM creature_loot_template l JOIN creature_template ct ON ct.LootId = l.entry "
                 "JOIN creature c ON c.id = ct.Entry WHERE l.item = 2589 AND l.ChanceOrQuestChance >= ? AND c.map = ? "
                 "AND ct.MinLevel >= ? AND ct.MaxLevel <= ? AND ct.Rank = 0")
            out = [r[0] for r in db.execute(q, (CLOTH_CHANCE, map_id, lo, hi))]
            db.close()
        except Exception:   # noqa: BLE001
            pass
        _CLOTH_MOBS[key] = out
    return _CLOTH_MOBS[key]


def _cloth_needs(m, party):
    """全队急救冲到 FA_GOAL 还缺亚麻布时，返回刷布用的 needs（{("kill", 怪名): (数量, None)}）；不缺返回 None。"""
    c = party.__dict__.get("_cloth_c")
    if c and time.time() - c[0] < CLOTH_EVERY:
        return c[1]
    out = None
    deficit = MAT.fa_cloth_deficit(party)
    if deficit > 0:
        lv = party_level(party)
        cap = lv + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
        names = [n for n in _cloth_mobs(m.map, max(1, lv - 4), min(cap, lv + 1)) if not _rare_mob(n)]
        near = []
        # P295：01:10 刷布来源选了 Riverpaw Scout（终点就是 29 分钟 6 死的 Riverpaw 营地 (-9960,540)）。
        # 刷新点 CLOTH_DEATH_R 码内有 ≥CLOTH_DEATH_N 个近期（danger.death_spots）死亡点的不算这个怪的来源点
        try:
            _dsc = _danger0.death_spots(m.map)
        except Exception:   # noqa: BLE001
            _dsc = []
        for n in names:
            ps = db_spawns(m.map, n)
            if _dsc:
                _ps2 = [p for p in ps if sum(1 for d in _dsc if dist(d, p) <= CLOTH_DEATH_R) < CLOTH_DEATH_N]
                if len(_ps2) < len(ps):
                    log_every(m.a, f"p295:{n}", 900,
                              f"[P295] 刷布来源 {n}：{len(ps) - len(_ps2)}/{len(ps)} 个刷新点在近期死亡点 "
                              f"{CLOTH_DEATH_R} 码内，不当来源")
                    # 下游选点按最近的刷新点走，最近的那个在危险圈里就整个怪都不当来源（不然还是会被选到营地）
                    _nearest = min(ps, key=lambda p: dist(m.pos, p))
                    if _nearest not in _ps2:
                        continue
                ps = _ps2
            if len(ps) >= 3 and not _friendly_mob(m.map, n):      # 只有一两个刷新点的多是任务 / 剧情 NPC
                d = min(dist(m.pos, p) for p in ps)
                if d <= CLOTH_R:
                    near.append((d, n))
        near.sort()
        if near:
            out = {("kill", n): (99, None) for _d, n in near[:4]}
            log_every(m.a, "clothgrind", 600, f"[急救] 全队冲急救 {MAT.FA_GOAL} 还缺约 {deficit} 块亚麻布，先刷掉布的怪："
                      + "、".join(f"{n}（{round(d)} 码）" for d, n in near[:4]))
        else:
            log_every(m.a, "clothnone", 1800, f"[急救] 还缺约 {deficit} 块亚麻布，但 {CLOTH_R} 码内没有合适等级的掉布怪")
    party._cloth_c = (time.time(), out)
    return out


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
SW_TRIP_MAX_S = 50 * 60          # 整件事最多这么久，超时就放弃（恢复正常行为）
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


def _sw_fly_member(f, party):
    """从 Darkshire 的 Felicia Maline 飞到暴风城的 Dungar Longdrink。成功落地返回 True。"""
    fm = next((x for x in _FMS if x["npc"] == SW_FM_FROM), None)
    node = party.fp_node.get(SW_FM_TO)
    if not fm or node is None:
        log(f.a, f"[指令] 缺 {SW_FM_FROM} 或 {SW_FM_TO} 的航点记录，不能飞")
        return False
    try:
        f.a.call("stop_follow")
    except Exception:   # noqa: BLE001
        pass
    if dist(f.pos[:2], (fm["x"], fm["y"])) > 8:
        _lib_goto(f.a, fm["x"], fm["y"], fm["z"], tol=5, timeout=150, max_legs=8)
        f.status()
    ent = next((e for e in f.look(limit=40) if e.get("name") == SW_FM_FROM or "flightmaster" in (e.get("roles") or [])), None)
    if not ent:
        log(f.a, f"[指令] 身边找不到飞行管理员 {SW_FM_FROM}")
        return False
    if ent.get("distance", 0) > 8:
        _lib_goto(f.a, *ent["pos"], tol=3, timeout=40)
    r = f.a.call("flight_map", target=ent["id"])
    _, dests = _fp_nodes(r)
    if not any(x.get("id") == node for x in dests):
        log(f.a, f"[指令] {SW_FM_FROM} 不能直飞 {SW_FM_TO}，原文: {str(r)[:160]}")
        return False
    r = f.a.call("fly", target=ent["id"], destination=node)
    if isinstance(r, dict) and r.get("error"):
        log(f.a, f"[指令] 起飞失败: {str(r.get('error'))[:80]}")
        return False
    log(f.a, f"[指令] 从 {SW_FM_FROM} 飞往暴风城 {SW_FM_TO}")
    time.sleep(4)
    t_end = time.time() + 600
    while time.time() < t_end:
        time.sleep(5)
        if not (f.status() or {}).get("flying"):
            break
    f.status()
    return True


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
            if zone == "Duskwood" and fm and dist(f.pos[:2], (fm["x"], fm["y"])) <= 1500:
                _sw_fly_member(f, party)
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


def _sw_craft_all(m, party, label):
    """全队每人把包里能练专业（涨技能）的材料用完：先去商人补线 / 瓶子等，再一件件做，直到做不了或超时。"""
    cr = _crafting()
    got = party.grab_followers()
    t_end = time.time() + SW_CRAFT_MAX_S
    made = {}

    def one(mem):
        n = 0
        try:
            # 用户 2026-11-25：先生成制作计划（背包 + 银行 + 附近商人），从银行取、去商人买齐，再做
            cr.prepare(mem, money_keep=class_reserve(mem))
        except Exception as ex:   # noqa: BLE001
            log(mem.a, f"[指令] 补制作材料出错：{repr(ex)[:80]}")
        while time.time() < t_end:
            try:
                k = cr.tick(mem, party, budget_s=120, force=True)
            except Exception as ex:   # noqa: BLE001
                log(mem.a, f"[指令] 练专业出错：{repr(ex)[:80]}")
                break
            n += k
            if not k:
                break
        made[mem.name] = n
    try:
        ts = [threading.Thread(target=one, args=(x,), daemon=True) for x in party.members]
        for t in ts:
            t.start()
        for t in ts:
            t.join(max(1, t_end - time.time() + 30))
    finally:
        party.release(got)
    log(m.a, f"[指令] {label}：把能练专业的材料用完，做了 " + "、".join(f"{k} {v} 件" for k, v in made.items()))


def _sw_town(m, party):
    """全队在暴风城：先把能练生活技能的材料用完，再卖垃圾 / 修理，at_npc 里的 town_bank 把用不到的材料、
    图纸、食物存银行，存完再练一轮（腾出格子后可能又能做），最后把做出来没人能穿的装备卖掉。"""
    def sell_and_repair(mem, ent):
        try:
            P.buy_recipes(mem, ent)
        except Exception as ex:   # noqa: BLE001
            log(mem.a, "recipe error:", repr(ex)[:80])
        mem.sell_at(SW_VENDOR_NAME)
        if "repair" in (ent.get("roles") or []):
            r = mem.a.call("repair", target=ent["id"])
            if isinstance(r, dict) and r.get("error"):
                try:
                    goto(mem.a, *ent["pos"], tol=2.5, timeout=60)
                    r = mem.a.call("repair", target=ent["id"])
                except Exception as ex:   # noqa: BLE001
                    log(mem.a, "[指令] 修理重试失败：", repr(ex)[:80])
            if not (isinstance(r, dict) and r.get("error")):
                mem._needs_repair = False
                mem._repair_now = False
            log(mem.a, f"[指令] 修理装备 @ {SW_VENDOR_NAME}:", str(r)[:80])
    try:
        group_materials(m, party)              # 材料先交给对应的制作者
    except Exception as ex:   # noqa: BLE001
        log(m.a, f"[指令] 分材料出错：{repr(ex)[:100]}")
    _sw_craft_all(m, party, "第一轮练专业")
    for x in party.members:
        x._town_bank_t = 0                     # 这次一定走去银行，不受 10 分钟冷却限制
    party.at_npc(SW_VENDOR_NAME, SW_VENDOR_POS, sell_and_repair)
    for fn, label in ((group_bank, "存仓"),):
        try:
            fn(m, party)
        except Exception as ex:   # noqa: BLE001
            log(m.a, f"[指令] {label}出错：{repr(ex)[:100]}")
    _sw_craft_all(m, party, "存仓后再练一轮")
    # 做出来的装备：能穿的先穿、给队友，没人能用的白装 / 低级绿装卖给商人
    try:
        for mem in party.members:
            mem.equip_upgrades()
        S.distribute_gear(m, party)
        for mem in party.members:
            mem.sell_at(SW_VENDOR_NAME)
    except Exception as ex:   # noqa: BLE001
        log(m.a, f"[指令] 处理做出来的装备出错：{repr(ex)[:100]}")


def _swtrip_tick(m, party):
    """返回 True 表示这一轮队长的 tick 被指令占用。"""
    st = party.__dict__.get("_swtrip")
    if st is None:
        if m is not party.leader or not _sw_ctl_take():
            return False
        st = party._swtrip = {"t0": time.time(), "phase": "move", "busy": set(), "all_near_t": 0}
        log(m.a, "[指令] 第一目标：全队去暴风城卖垃圾、修理、把用不到的东西存银行，然后转去 Redridge Mountains")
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
        log_every(m.a, "swtrip_walk", 120, f"[指令] 队长走向暴风城 {SW_VENDOR_NAME}（还有 {round(dist(m.pos[:2], SW_VENDOR_POS[:2]))} 码）")
        _lib_goto(m.a, *SW_VENDOR_POS, tol=30, timeout=120, max_legs=6)
        return True
    if far:                                    # 队长到了，还有活着的队员在路上 / 飞行
        log_every(m.a, "swtrip_wait", 60, f"[指令] 等 {'/'.join(x.name for x in far)} 到暴风城")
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
        party.route_i = SW_AFTER_ROUTE_I
        party.route_tries = {k: v for k, v in party.route_tries.items() if k < SW_AFTER_ROUTE_I}
        party.focus = None
        party.save()
        party._swtrip = None
        log(m.a, f"[指令] 暴风城的事办完，路线指针挪到第 {SW_AFTER_ROUTE_I} 步（去 Redridge Mountains），到了据点会把炉石绑到 Lakeshire")
    return True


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


def _to_redridge(m, party):
    """control.json {"to_redridge": true}：路线指针挪到第 SW_AFTER_ROUTE_I 步（去 Redridge Mountains），
    清掉这一步以前的重试记录和当前目标任务；到了新据点由 bind_new_hub 把炉石绑在 Lakeshire。"""
    party.route_i = SW_AFTER_ROUTE_I
    party.route_tries = {k: v for k, v in party.route_tries.items() if k < SW_AFTER_ROUTE_I}
    party.route_skip = {j for j in party.route_skip if j < SW_AFTER_ROUTE_I}
    party.focus = None
    party.save()
    log(m.a, f"[指令] 路线指针挪到第 {SW_AFTER_ROUTE_I} 步（去 Redridge Mountains 的 Magistrate Solomon），到了据点把炉石绑到 Lakeshire")


_leader_tick_raw_sw = leader_tick


def leader_tick(m, party):  # noqa: F811 — 用户指令：先去暴风城清包存银行
    try:
        if m is party.leader and _sw_ctl_take_key("to_redridge"):
            _to_redridge(m, party)
        if _swtrip_tick(m, party):
            return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "swtrip_err", 300, f"[指令] 去暴风城出错：{repr(ex)[:120]}")
        party.__dict__["_swtrip"] = None
    return _leader_tick_raw_sw(m, party)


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


def _emerg_attackers(s):
    return [a for a in (s.get("attacker_details") or []) if (a.get("distance") or 99) <= 40 and not T.is_bad(a.get("id"))]


def _emerg_defend(f, party, gen):
    t_end = time.time() + EMERG_MAX_S
    try:
        log(f.a, f"[放手] {f.name} 在全队办事时被怪攻击，先还手")
        while time.time() < t_end and not party.stop and _EMERG["gen"] == gen and party.hold:
            s = f.status()
            if (s.get("life") or {}).get("state") != "alive" or not _emerg_attackers(s):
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
                    n = _EMERG["cnt"].get(f.name, 0) + 1 if ok else 0
                    _EMERG["cnt"][f.name] = n
                    if n >= EMERG_CONFIRM:
                        _EMERG["busy"].add(f.name)
                        threading.Thread(target=_emerg_defend, args=(f, party, gen), daemon=True,
                                         name=f"emerg-{f.name}").start()
        except Exception as ex:   # noqa: BLE001
            print(f"[放手] 看门线程出错：{ex!r}", flush=True)


threading.Thread(target=_emerg_loop, args=(_EMERG["gen"],), daemon=True, name="emerg-watch").start()


# ---------------- 等人 / 跑尸时也检查满包暂存（用户 2026-11-25「法师还可以把材料寄给 Linainverse 暂存」）----------------
# 06:42 以后队伍一直在等人 / 跑尸，leader_tick 里每 60 秒的清包检查在那些提前返回的分支之后，一直轮不到。
# 满包的人离邮箱 ≤STASH_SOLO_R 码就先自己去寄（mail_stash 每 60 秒最多查一次）
_leader_tick_raw_stash = leader_tick


def leader_tick(m, party):  # noqa: F811
    try:
        if mail_stash(m, party, solo_only=True):
            return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "stash_err", 600, f"[暂存] 寄出出错：{repr(ex)[:100]}")
    return _leader_tick_raw_stash(m, party)


# ---------------- 75 以后用自己的布冲急救（用户 2026-11-26「其他角色的布料刷急救」）----------------
# 每 FA2_EVERY 秒，脱战、身边没怪时，除法师（裁缝，布留给裁缝）外的人用自己的布做绷带冲急救（materials.fa2_*）
FA2_EVERY = 600
_leader_tick_raw_fa2 = leader_tick


def fa2_tick(m, party):
    now = time.time()
    if now - getattr(party, "_fa2_t", 0) < FA2_EVERY:
        return False
    if any(x.st.get("combat") or x.st.get("attacker_details") for x in party.members):
        return False
    party._fa2_t = now
    seen = getattr(m, "_seen", None)
    if seen and any(e.get("kind") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile"
                    and (e.get("distance") or 99) <= 30 for e in seen[1].values()):
        party._fa2_t = now - FA2_EVERY + 60              # 身边有怪：1 分钟后再看
        return False
    try:
        MAT.fa2_share(party, _actions.trade)
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "fa2share_err", 600, f"[急救] 分布料出错：{repr(ex)[:100]}")
    made = [0]

    def one(x):
        try:
            if x is m:
                made[0] += MAT.fa2_craft(x, party)
            elif x.lock.acquire(timeout=5):
                try:
                    made[0] += MAT.fa2_craft(x, party)
                finally:
                    x.lock.release()
        except Exception as ex:   # noqa: BLE001
            log_every(x.a, "fa2_err", 600, f"[急救] 冲技能出错：{repr(ex)[:100]}")
    ts = [threading.Thread(target=one, args=(x,), daemon=True) for x in party.members]
    [t.start() for t in ts]
    [t.join(MAT.FA_CRAFT_S + 30) for t in ts]
    if not made[0]:
        log_every(m.a, "fa2_none", 1800, "[急救] 这轮没人能用自己的布冲急救：" + "、".join(
            f"{x.name} {MAT.fa_value(x)}（亚麻布 {MAT.count(x, ('Linen Cloth',))}、毛料 {MAT.count(x, ('Wool Cloth',))}）"
            for x in party.members))
    return made[0] > 0


def leader_tick(m, party):  # noqa: F811
    try:
        if fa2_tick(m, party):
            return
    except Exception as ex:   # noqa: BLE001
        log_every(m.a, "fa2tick_err", 600, f"[急救] 出错：{repr(ex)[:100]}")
    return _leader_tick_raw_fa2(m, party)

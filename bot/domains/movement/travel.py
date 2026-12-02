"""movement / travel：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401
import domains.common.constants as _CONST
import domains.common.helpers as _DOM_common_helpers  # noqa: E402  跨领域依赖
import domains._infra as _INF
import classes as C
import danger as _danger0
import lib as _lib
import materials as MAT
import math as _math
import os as _os
import professions as P
import quests as Q
import random
import rolectl as RC
import route as R
import tactics as T
import threading
import time
import types as _types
import world
import domains.combat.hunting as _DOM_combat_hunting  # noqa: E402  跨领域依赖
import domains.logistics.bags_bank as _DOM_logistics_bags_bank  # noqa: E402  跨领域依赖
import domains.party.regroup as _DOM_party_regroup  # noqa: E402  跨领域依赖
import domains.questing.quests as _DOM_questing_quests  # noqa: E402  跨领域依赖
import domains.survival.death_retreat as _DOM_survival_death_retreat  # noqa: E402  跨领域依赖


# ---------------- 常量（从 brain.py 搬来：只有本模块用）----------------
FP_DISCOVER_R = 60      # 飞行管理员在这么近就过去开飞行点
FLY_REVERSE_BLOCK_S = 300  # P267：刚从 X 飞到 Y 后，这么多秒内不从 Y 飞回 X
P512_MIN_CLOSER = 100   # P512：步行去过没走到（_walk_fail）时，落地点只要比现在近这么多码就飞
SLOW_TRIP_MAX_S = 600    # P202：或者已走（不含打怪 / 办事）这么多秒还没到，也算「赶路太慢」
P731_LAND_R = 300         # P731：队长离落地点 <300 码且离起飞点 >300 码，起飞闭包作废
P730_RETRY_MAX_D = 1500   # P730：全队飞行重试只派离起飞点这么近的人步行过去
P619_TRIED_S = 600        # P619：全队飞行有人没起飞后，同一对飞行点 10 分钟内不再发飞令
NAV_ESCAPE_CD = 180
P958_TRANSIT_MAX = 3500     # P958：中转落地点离目的地的上限（码）；超过就不当中转，解除条件：c 的航线里没有离目的地 ≤2500 的点
INN_HUB_R = 250         # P58：离据点旅店老板这么近就算到了据点
INN_NEW_HUB = 800       # P58：旅店离现在的炉石点超过这么远才算新据点（不在家附近来回改绑）
P925_MOB_N = 8        # P925：单人行程路线 P925_MOB_R 码内等级 ≥ 自己 −P925_MOB_GAP 的非精英敌对怪 ≥ 这么多只，不单人走
P925_MOB_R = 60
P925_MOB_GAP = 3
P842_WET_WPS = [(-5425, -2930), (-4342, -2560), (-4290, -2610)]   # P842：10:15–10:35 走通进 Wetlands 低地的轨迹
P842_RIDGE = (-4720, -2430)                                       # P842：本地网格最短路翻的 z430 山脊，一直 no_path
SRC_DIAG_EVERY = 600     # P65 第 3 次重开：来源诊断每 10 分钟一条
HEARTH_GATHER_D = 300    # P468：全队炉石前有人离炉石的人超过这么远，先集合
HEARTH_GATHER_S = 300    # P468：最多等这么久，超时照样炉石
HEARTH_GATHER_MAX_D = 1000   # P629：离炉石的人超过这么远的落单者不等（等 300 秒也到不了），其余人直接炉石，落单者走 A4 自己飞/炉石
# P907：Wetlands Mosshide 营心（Alpha 27 / Gnawbone 24 精英 / Trapper×6），18:55–19:00 四人死亡；boat 步长途绕行中间点（自南向北）
P907_CAMP = (-3050.0, -1690.0)
P907_R = 160
P907_SKIP_LV = 27
P907_POND = (-3185.0, -1535.0)   # P907 重开：营心西北 200 码的水塘，02:08–02:40 同一点水中 / 溺水死 8 人次（freeze_zones.json 同圈，同到期）
P907_POND_R = 110
P907_WAYPOINTS = [(-3330.0, -2150.0), (-3330.0, -1900.0), (-3290.0, -1650.0), (-3290.0, -1480.0), (-3350.0, -1000.0)]
P642_LAG_D = 300       # P642：长途刷怪行程，活着的队员离队长超过这么远就停下等
P642_LONG_D = 500      # P642：目的地 ≥ 这么远才分段走
P642_WAIT_MAX = 120    # P642：每趟最多等这么多秒，之后交给 P530 的「累计 >5 分钟不再等」
P724_NEAR_DEATH = 250     # P724：离队长 ≤250 码的死亡点算「队伍已在这一带」，不当路线风险
STRAGGLER_CHOKES = [(-5046, -837),   # P109 第 3 条：已知卡点（铁炉堡门外陡坡）
                    (-5059, -1319),  # P113：铁炉堡里（14:35 战士、15:01 起法师都在这里走不动）
                    (-5367, -2238)]  # P113：Loch Modan 北面陡坡（15:01:47 法师改用服务器寻路的地方）
STRAGGLER_FP_R = 80                  # P116：掉队的人离自己开过的飞行点这么近，直接飞
STRAGGLER_FLY_RETRY = 600            # P116：飞失败后 10 分钟再试
LAG_WAIT_MAX = 300           # P530：队长长途出发前等同一个落后 >400 码的人最多这么久
P789_STUCK_S = 600           # P789：被标记「同一卡点卡住」的队员，队长这么久内不为他等 / 补接
P734_FM_NEAR = 8      # P734：flight_map 要站到飞行管理员交互距离内（实测 42 码被拒、leader 先 goto 到点才成功）
STUCK_AREA_N = 2        # P61 第 2 条：同一卡点（30 码内）10 分钟内卡这么多次，整片停 30 分钟（P95：3 → 2）
STUCK_AREA_PARK = 1800
P628_UNREACH_S = 1800
REGION_WINDOW = 900
REGION_PARK = 1800       # 大片 30 分钟不来
REGION_MOVE_MAX = 1500   # 换区最远去这么远的已知同级刷怪点
STUCK_MOUNT_N = 5          # P124：120 秒内 code 57 次数达到这个数就判为骑乘状态卡住
STUCK_MOUNT_WIN = 120
STUCK_MOUNT_CD = 600       # 两次重进世界至少隔 10 分钟
P739_PROBE_SPELLS = ("Inner Fire", "Power Word: Fortitude", "Frost Armor", "Demon Skin", "Seal of Righteousness",
                     "Blessing of Might", "Battle Shout", "Mark of the Wild", "Arcane Intellect", "Stealth")
HEARTH_RETRY = 1800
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
LW_MAX_EXTRA = 120          # 绕行比直走多出这么多码就不绕
LW_STEALTH_FACTOR = 0.45    # 潜行后警戒半径的折算（估计值）
LW_MIN_LEG = 15             # 这一段短于这么多码不观察
# ---------------- 卡住自动 unstuck（用户 2026-11-25「任务好像有卡在原地的」「圣骑士卡住了」「请使用 unstuck 工具脱困」）----------------
# 21:45–22:01 队长在 (-9835,-2053,161)、四个队员叠在 (-9841,-2035,181)，双方 path_plan 都是 no_path，队长「队员掉队，原地等」16 分钟。
# 原来的 P415 只管「去刷新点走不动」。这里队长每 STUCK_POLL_S 秒看一次全队：脱战、活着、不在飞行 / 交通工具上的人，
# 位置 STUCK_S 秒没动过 5 码、离队长 >STUCK_SEP 码、从他那里到队长 path_plan 是 no_path（队长自己则看到队员们的中心），
# 就先向前跳 3 次、还不动就用服务器 unstuck（服务器 10 分钟冷却，这里同一个人也 10 分钟最多一次）。
STUCK_POLL_S = 30
STUCK_S = 150
STUCK_SEP = 25
JUMP_TRIES = 8


def eta_txt(d, speed=None):
    """'预计 N 秒，HH:MM:SS 到' for a walk of d yards (1.3× for non-straight routes).
    P832：speed 给了就按实测速度（码/秒，含战斗和绕路）算，不再乘 1.3。"""
    sec = max(1, int(d / speed)) if speed else max(1, int(d * 1.3 / _B.RUN_SPEED))
    return f"预计 {sec // 60} 分 {sec % 60} 秒，{time.strftime('%H:%M:%S', time.localtime(time.time() + sec))} 到" \
        if sec >= 60 else f"预计 {sec} 秒，{time.strftime('%H:%M:%S', time.localtime(time.time() + sec))} 到"


def _p720_wet_trip(party):
    """P720：用户指令去 Wetlands（_to_wetlands 置位）且路线还没走过第 WETLANDS_ROUTE_I 步。"""
    try:
        return bool(party.__dict__.get("_wet_trip")) and party.route_i <= _B.WETLANDS_ROUTE_I
    except Exception:   # noqa: BLE001
        return False


def _path_len(m, dest):
    """服务器寻路（path_plan）从 m 现在位置到 dest 的实际路程（检查点连线长度）；查不到返回 None。按 40 码格缓存 10 分钟。"""
    try:
        key = (m.map, round(m.pos[0] / 40), round(m.pos[1] / 40), round(dest[0] / 40), round(dest[1] / 40))
        c = _B._PATH_LEN.get(key)
        if c and time.time() - c[0] < 600:
            return c[1]
        plan = m.a.call("path_plan", x=dest[0], y=dest[1], z=dest[2] if len(dest) > 2 and dest[2] is not None else m.pos[2])
        cps = (plan.get("checkpoints") or []) if isinstance(plan, dict) else []
        pts = [tuple(m.pos[:2])] + [(p["x"], p["y"]) for p in cps if p.get("x") is not None]
        n = sum(_lib.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) if len(pts) > 1 else None
        if n is not None and cps:
            n += _lib.dist(pts[-1], dest[:2])
        else:
            n = None
        if len(_B._PATH_LEN) > 500:
            _B._PATH_LEN.clear()
        _B._PATH_LEN[key] = (time.time(), n)
        return n
    except Exception:   # noqa: BLE001
        return None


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
    _p844 = party.__dict__.setdefault("_p844_block", {})    # P844：开飞行点连续没走到 → {npc: 解封时间}，2 小时，或队长到 NPC ≤30 码解除
    def _p844_blocked(nm, pos):
        try:
            if _p844.get(nm, 0) <= time.time():
                return False
            if pos and _lib.dist(m.pos, (pos[0], pos[1])) <= 30:
                _p844.pop(nm, None)
                return False
            _INF.log_every(m.a, "p844blk:" + nm, 600, f"[P844] {nm} 开飞行点 10 分钟内 2 次没走到，{round((_p844[nm] - time.time()) / 60)} 分钟内不再专程去开")
            return True
        except Exception:   # noqa: BLE001
            return False
    fms = [e for e in fms if not _p844_blocked(e["name"], e.get("pos"))]
    if not fms:
        tried = party.__dict__.setdefault("_fp_try", {})
        for f in _B._FMS:
            if f.get("map") != m.map or _lib.dist(m.pos, (f["x"], f["y"])) > _B.FP_GUIDE_R:
                continue
            if _p844_blocked(f["npc"], (f["x"], f["y"])):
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
    _lib.log(m.a, f"全队去 {fm['name']} 开飞行点")
    first = {}

    def fn(mem, ent):
        r = mem.a.call("flight_map", target=ent["id"])
        if isinstance(r, dict) and r.get("error"):
            _lib.log(mem.a, f"[飞行] {ent['name']} 开点失败: {str(r['error'])[:80]}")
            return False
        party.fp_known.setdefault(mem.name, set()).add(ent["name"])
        here, dests = _fp_nodes(r)
        if here is not None:
            party.fp_node[ent["name"]] = here
        _p786_note_dests(party, ent["name"], r)   # P786
        first.setdefault("r", r)
        return True
    _res844 = party.at_npc(fm["name"], fm["pos"], fn)
    try:      # P844：没人开成点算一次失败；10 分钟内 ≥2 次封 2 小时（队长到 ≤30 码解除，只影响专程开点，所有选项被挡也不影响其它行程）
        if not any((_res844 or {}).values()):
            _h = [t for t in party.__dict__.setdefault("_p844_hist", {}).get(fm["name"], []) if time.time() - t < 600] + [time.time()]
            party._p844_hist[fm["name"]] = _h
            if len(_h) >= 2:
                _p844[fm["name"]] = time.time() + 7200
                party._p844_hist[fm["name"]] = []
                _lib.log(m.a, f"[P844] {fm['name']} 开飞行点 10 分钟内 {len(_h)} 次没走到，2 小时内不再专程去（到 ≤30 码解除）")
    except Exception as ex844:   # noqa: BLE001
        _INF.log_every(m.a, "p844err", 300, f"[P844] 判断出错：{repr(ex844)[:80]}")
    if fm["name"] not in party.fp_node and first.get("r") is not None:
        _lib.log(m.a, f"[飞行] {fm['name']} 的 flight_map 返回里没认出当前航点 id，原文: {str(first['r'])[:300]}")
    after = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) \
        if party.members else set()
    far = party.__dict__.get("_far_skip") or {}
    if after - before and far:
        # P60 第 4 条：开了新飞行点，之前因为「飞不过去」跳过的交任务重新判断（Return to Lewis 6285）
        _lib.log(m.a, f"[飞行] 全队开了新飞行点 {', '.join(sorted(after - before))}，"
                 f"清掉 {len(far)} 个「太远不专程去」的任务跳过记录，重新判断")
        far.clear()
    party.save()
    return True


def _slow_trip_reroute(m, party, p):
    """P96：A 从暴风城回 Westfall 直线翻山，1407 码走了 25 分钟以上（约 45 码/分，正常约 400 码/分）。
    maybe_fly / maybe_hearth 按直线距离判断不划算。这里记下这一趟的起点和时间，用时超过预计 2 倍、
    还剩 400 码以上时，用「直线距离 × 实际变慢的倍数」当走路成本重试一次（每趟最多一次）。"""
    spot = (round(p[0]), round(p[1]))
    now = time.time()
    try:
        # P684：人在地铁图 369 里坐标和主世界不可比（剩 9016 码是假距离），暂停计时；出站后重新开始
        if m.map == 369 or (getattr(m.a, "_last_status", None) or {}).get("map") == 369:
            party._walk_obs = None
            _INF.log_every(m.a, "p684walk", 300, "[P684] 在地铁图 369 里，赶路太慢计时暂停，出站后重新计时")
            return False
    except Exception as ex684:   # noqa: BLE001
        _INF.log_every(m.a, "p684err", 300, f"[P684] 判断出错：{repr(ex684)[:80]}")
    d = _lib.dist(m.pos, p)
    obs = party.__dict__.get("_walk_obs")
    if not obs or _lib.dist(obs[0], spot) > 50 or now - obs[4] > 600:
        party._walk_obs = (spot, now, d, False, now, 0.0)
        return False
    # P112 第 2 条：两次调用间隔超过 WALK_GAP_S 秒，说明这段时间在打怪、清包、断线（14:28 502 约 85 秒）或改去别处，
    # 不算走路时间；原来 12 分钟里大半在干别的，算出「慢 17.1 倍」
    gap = now - obs[4]
    paused = (obs[5] if len(obs) > 5 else 0.0) + (gap if gap > _B.WALK_GAP_S else 0.0)
    party._walk_obs = (*obs[:4], now, paused)
    spot0, t0, d0, tried = obs[:4]
    el = max(1.0, now - t0 - paused)
    est = d0 * 1.3 / _B.RUN_SPEED + 60
    if tried or (el < _B.SLOW_TRIP_X * est and el < SLOW_TRIP_MAX_S) or d < _B.SLOW_TRIP_LEFT:
        return False
    party._walk_obs = (spot0, t0, d0, True, now, paused)
    speed = max((d0 - d) / el, 0.3)                      # 码/秒
    slow = max(1.0, _B.RUN_SPEED / 1.3 / speed)
    _lib.log(m.a, f"[赶路太慢] 去 {list(spot)} 已走 {round(el / 60)} 分钟（预计 {round(est / 60)} 分钟，"
             f"另有 {round(paused / 60)} 分钟在打怪 / 办事 / 断线不算），"
             f"实际 {round(speed * 60)} 码/分，按慢 {slow:.1f} 倍重算，试飞行 / 炉石")
    party._walk_slow = slow
    try:
        return bool(_DOM_common_helpers.maybe_hearth(m, party, list(p)))
    finally:
        party._walk_slow = 1.0


def _p789_stuck_names(party):
    """P789：10 分钟内被标记「同一卡点 ≥2 次且离队长近」的队员名集合（队长不为他们等 / 补接）。"""
    try:
        return {n for n, t in (party.__dict__.get("_p789_stuck") or {}).items() if time.time() - t < P789_STUCK_S}
    except Exception:   # noqa: BLE001
        return set()


def _route_reachable_fast(m, party, dest):
    """P102：不全程步行也能到 dest 吗——dest FP_NEAR_DEST 内有全队开过的飞行点、而且同一张图上还有另一个开过的
    飞行点（先走过去再飞），或者炉石点就在 dest 400 码内。只判断，不动身。"""
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    fms = [f for f in _B._FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
    ends = [f for f in fms if _lib.dist(dest, (f["x"], f["y"])) <= _B.FP_NEAR_DEST]
    if any(a is not b for a in fms for b in ends):
        return True
    return bool(party.home) and _lib.dist(party.home, dest) < 400


def _route_step_too_far(m, party, i, s, pos):
    """P102：路线第 i 步的 NPC ≥ROUTE_WALK_MAX 码、飞不到也炉石不到，或者这个 NPC 已记为走不到：
    记进 route_skip（2 小时内 revisit 也不选回来），不步行去。
    12:39 B 的第 145 步 Return to Brock 从 Thelsamar 步行 1882 码去铁炉堡 Gryth Thurden，路上团灭。"""
    if not pos:
        return False
    npc = s.get("npc")
    d = _lib.dist(m.pos, pos)
    unreach = npc and getattr(party, "_npc_skip", {}).get(npc, 0) > time.time()
    if not unreach and (d < _B.ROUTE_WALK_MAX or _route_reachable_fast(m, party, pos)):
        return False
    party.route_skip.add(i)
    party.__dict__.setdefault("_revisit", {})[i] = time.time()
    party.save()
    why = f"{npc} 已记为走不到" if unreach else f"{npc or ''} {round(d)} 码外，飞不到也炉石不到"
    _lib.log(m.a, f"[路线] 第 {i} 步 {s.get('action')} {s.get('quest')}：{why}，不步行专程去，跳过")
    return True


def fly_budget_used(party):
    """P382：最近 60 分钟 maybe_fly 的起飞次数（所有起飞统一计数）。"""
    now = time.time()
    return len([t for t in party.__dict__.get("_fly_ts", []) if now - t < 3600])


def maybe_fly(m, party, dest):
    """目的地很远、出发点和目的地附近都有全队开过的飞行点、而且能省 FLY_MIN_SAVE 码以上时，全队飞过去。"""
    if not dest or any(x.st.get("combat") for x in party.members):
        return False
    try:                                        # P531：队长阵亡 / 灵魂时不全队起飞（19:50:55 同秒「队长阵亡取消赶路」与「全队飞行」）
        if party.leader and not party._alive(party.leader):
            _INF.log_every(m.a, "p531_ld", 120, "[P531] 队长阵亡 / 灵魂，不起飞（等队长复活再决定）")
            return False
    except Exception as ex531:   # noqa: BLE001
        _INF.log_every(m.a, "p531_lderr", 600, f"[P531] 队长状态检查出错：{repr(ex531)[:80]}")
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    fms = [f for f in _B._FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
    if len(fms) < 2:
        return False
    here = lambda f: (f["x"], f["y"], f["z"])  # noqa: E731
    slow = getattr(party, "_walk_slow", 1.0) or 1.0      # P96：赶路实际变慢的倍数（默认 1）
    walk = _lib.dist(m.pos, dest) * slow
    # 用户 2026-11-22「太远的，用飞行点的交通工具」：直线 ≥FLY_FAR_WALK 码的长途不再要求起飞点 900 码内、
    # 落地点离目的地 600 码内，只按总路程选；走路段按 WALK_DETOUR 折算绕路，省 FLY_MIN_SAVE_FAR 码以上就飞
    far_trip = _lib.dist(m.pos, dest) >= _B.FLY_FAR_WALK
    # P294：去同一目的地（150 码内）3 小时内步行没走到过（Old Jug：01:08–01:10 两趟寻路都停在 [-8843,488]、
    # 23:34 也没走到），再去时按长途处理：不限起降点远近、不要求省 FLY_MIN_SAVE 码，只要落地点比现在近 FLY_MIN_SAVE_FAR 码
    _now = time.time()
    walk_blocked = any(_lib.dist(w[0], dest[:2]) <= 150 and _now - w[1] < 3 * 3600
                       for w in party.__dict__.get("_walk_fail", []))
    _trap830 = _p830_trapped(m.pos)
    if _trap830 and _lib.dist(m.pos, dest) >= _B.FLY_MIN_SAVE_FAR and (dest[2] if len(dest) > 2 and dest[2] is not None else 0) <= 480:
        # P830：城内步行出口全是永久卡点，等同「步行没走到过」：不限起降点远近，落地点比现在近就飞，P528 不再用直线判走路
        walk_blocked = True
        _INF.log_every(m.a, "p830trap", 600, f"[P830] 队长在山体内 {[round(v) for v in m.pos[:3]]}，附近永久卡点 {[round(v) for v in _trap830]}，步行出城视为不可达，按「步行没走到过」选飞行")
    else:
        _trap830 = None
    if walk_blocked:
        far_trip = True
    wk = _B.WALK_DETOUR if far_trip else 1.0
    walk *= wk
    # 用户 2026-11-25「飞行判断改用寻路实际路程」：12:00 暴风城去 Westfall 北边的 Rusty Harvest Golem，直线约 1070 码，
    # 按直线算「走路更近」，实际要绕 Elwynn 北坡，卡了 20 多分钟。直线 ≥FLY_PATH_MIN 码时问服务器寻路的实际路程，
    # 实际路程比直线（× 绕路系数）还长就按实际路程算，落地点的距离限制也放宽到「比现在近 200 码」
    _pl = _path_len(m, dest) if _lib.dist(m.pos, dest) >= _B.FLY_PATH_MIN else None
    if _pl and _pl * slow > walk:
        walk = _pl * slow
    # P96：变慢时落地点的距离限制放宽到「比现在继续走近」
    try:      # P603：目的地在刚被 _high_zone_guard 退回的 30 级 / 25 级区（30 分钟内）时不发全队飞令，免得退回后又原样飞进去
        for _bx, _by, _bu, _br in party.__dict__.get("_hz_ban", []):
            if _bu > time.time() and _lib.dist(dest, (_bx, _by)) < _br:
                _INF.log_every(m.a, f"p603fly:{round(_bx)}:{round(_by)}", 300,
                          f"[P603] 目的地 {[round(dest[0]), round(dest[1])]} 离刚退回的高等级区 ({round(_bx)},{round(_by)}) 只有 {round(_lib.dist(dest, (_bx, _by)))} 码，30 分钟内不飞过去")
                return False
    except Exception as ex603f:   # noqa: BLE001
        _INF.log_every(m.a, "p603ferr", 600, f"[P603] 飞行目的地检查出错：{repr(ex603f)[:80]}")
    near_dest = _B.FP_NEAR_DEST if slow <= 1.0 else max(_B.FP_NEAR_DEST, _lib.dist(m.pos, dest) - 200)
    if _pl and _pl > _lib.dist(m.pos, dest) * 1.2:
        near_dest = max(near_dest, _lib.dist(m.pos, dest) - 200)
    if far_trip:
        near_dest = 1e9
    # 起降点组合按「走到起飞点 + 飞行折算 + 落地后走到目的地」最短来选，不再只看离自己最近的那个飞行点。
    # 2026-11-19：起飞点必须在 250 码内，全天只飞了 1 次；飞行速度约是跑步的 4 倍，飞行距离按 1/4 折算。
    best = None
    try:      # P805：离队长 ≤300 码就有已开飞行点时，不改选离队长 >600 码的起飞点（Thorgrum 被 P489/P619 冷却挡住后改选 1900 码外的 Gryth，步行爬山脊卡 17 分钟）
        _p805_near = [f for f in fms if _lib.dist(m.pos, here(f)) <= 300]
    except Exception as ex805:   # noqa: BLE001
        _p805_near = []
        _INF.log_every(m.a, "p805err", 300, f"[P805] 近点检查出错：{repr(ex805)[:80]}")
    for a in fms:
        wa = _lib.dist(m.pos, here(a))
        if wa > _B.FP_NEAR_START and not far_trip:
            continue
        if wa > 600 and _p805_near and a not in _p805_near:      # P805
            _INF.log_every(m.a, f"p805:{a['npc']}", 300,
                      f"[P805] 起飞点 {a['npc']} 离队长 {round(wa)} 码，而 {_p805_near[0]['npc']} 就在 {round(_lib.dist(m.pos, here(_p805_near[0])))} 码内"
                      f"（冷却中则等冷却结束），不改选远处起飞点")
            continue
        try:      # P619：起飞点已被记为「连续走不到」（_npc_skip）时不当起飞点：at_npc 会直接返回 {}，全队没人起飞却照发飞令（21:01 Dungar 刚记 27 分钟不去又选它）
            if wa > 150 and party.__dict__.get("_npc_skip", {}).get(a["npc"], 0) > time.time() and not _B._p724_unblock(party, a["npc"], wa):
                _INF.log_every(m.a, f"p619skip:{a['npc']}", 300, f"[P619] 起飞点 {a['npc']} 记为走不到（离队长 {round(wa)} 码），不选它起飞，换其它起飞点或走路")
                continue
        except Exception:   # noqa: BLE001
            pass
        try:      # P716：去起飞点的步行路线有高级怪 / 死亡点时 at_npc 会 P590 当场拒绝，全队没人动却被记「没起飞」（16:16:38 Thor 1643 码外）；选点时就不选
            if wa > 300 and not getattr(party, "_hearthing", False):
                _r716 = party._p590_route_risk(a["npc"], here(a))
                if _r716 and "死亡点" in _r716 and "（1 人次）" in _r716:      # P791：只有 1 人次的死亡点不拦起飞点（Thorgrum 被 [-5348,-2637] 1 人次拦了 2 小时）
                    _INF.log_every(m.a, f"p791d:{a['npc']}", 600, f"[P791] 起飞点 {a['npc']} 路线仅 1 人次死亡点，不拦：{_r716}")
                    _r716 = None
                if _r716:
                    _INF.log_every(m.a, f"p716sel:{a['npc']}", 300, f"[P716] 起飞点 {a['npc']}（{round(wa)} 码）步行路线{_r716}，不选它起飞，换其它起飞点或走路")
                    continue
        except Exception as ex716s:   # noqa: BLE001
            _INF.log_every(m.a, "p716err", 300, f"[P716] 起飞点路线检查出错：{repr(ex716s)[:80]}")
        try:                                             # P528：起飞点在高等级区（Darkshire 25 级）也不选，要先穿过去
            _alv = _B._area_level(m.map, here(a))
            _plv0 = min([x.level for x in party.members if x.level] or [m.level or 1])
            if _alv is not None and _alv >= _plv0 + _B.HIGH_ZONE_ABOVE and wa > 150:
                continue
        except Exception:   # noqa: BLE001
            pass
        for b in fms:
            if b is a or _lib.dist(dest, here(b)) > near_dest:
                continue
            # P726：起飞点就在目的地旁（<150 码），或落地点不比起飞点更近目的地：不是真的省路（19:11 从 Dungar Longdrink 飞 Thor 去 Dungar 旁）
            # P791：起飞点在山体里（z>480，铁炉堡）时直线比较不成立（走路出不了山体），改由下面「落地点到目的地 ≤ 步行实际路程 − FLY_MIN_SAVE_FAR」判
            # P821：队长在铁炉堡城内但离 Gryth 319 码（>300）时，直线比较仍否决 Thelsamar 落地，队伍 40 分钟没出铁炉堡；城内范围放宽到 500 码
            _elev791 = (here(a)[2] or 0) > 480 and (m.pos[2] or 0) > 480 and wa <= 500
            if _elev791 and wa > 300:
                _INF.log_every(m.a, f"p821:{a['npc']}:{b['npc']}", 600, f"[P821] 城内起飞点 {a['npc']} 离队长 {round(wa)} 码（>300），按山体内规则放行 → {b['npc']}")
            if _lib.dist(here(a), dest) < 150 or (_lib.dist(here(b), dest) >= _lib.dist(here(a), dest) and not _elev791):
                _INF.log_every(m.a, f"p726a:{a['npc']}:{b['npc']}", 600, f"[P726] 不选 {a['npc']} → {b['npc']}：起飞点离目的地 {round(_lib.dist(here(a), dest))} 码，落地点不更近")
                continue
            try:      # P786：起飞点的 flight_map 目的地里没有 b（铁炉堡飞不到 Lakeshire）就不进候选，免得宣布全队飞行后每人「不能直飞」
                # P958：飞行网络固定，这里改读 12 小时的 _fp_dests_long（原 30 分钟 TTL 一过就又选这一对：Shellei → Thor / Gryth → Thor 隔 5 分钟失败一次）
                _d786 = party.__dict__.get("_fp_dests_long", {}).get(a["npc"])
                if _d786 and time.time() - _d786[0] < 12 * 3600 and party.fp_node.get(b["npc"]) not in _d786[1]:
                    _INF.log_every(m.a, f"p786:{a['npc']}:{b['npc']}", 600, f"[P786] {a['npc']} 的航线里没有 {b['npc']}，不选这一对")
                    continue
                _nd786 = party.__dict__.get("_p786_nodest", {}).get((a["npc"], b["npc"]), 0)      # P786：上次没拿到目的地列表就失败的一对
                if time.time() - _nd786 < _B.P786_DESTS_TTL:
                    _INF.log_every(m.a, f"p786nd:{a['npc']}:{b['npc']}", 600, f"[P786] {a['npc']} → {b['npc']} {round(time.time() - _nd786)} 秒前没拿到航线列表就失败，不再选这一对")
                    continue
            except Exception as ex786:   # noqa: BLE001
                _INF.log_every(m.a, "p786err2", 300, f"[P786] 航线过滤出错：{repr(ex786)[:80]}")
            try:      # P619：这条飞行刚有人「没起飞」，10 分钟内不再发同一道全队飞令（13:20–13:48 同一对飞行点发了 5 次）
                _t619 = party.__dict__.get("_p619_tried", {}).get((a["npc"], b["npc"]), 0)
                if time.time() - _t619 < P619_TRIED_S:
                    _INF.log_every(m.a, f"p619:{a['npc']}:{b['npc']}", 300,
                              f"[P619] {a['npc']} → {b['npc']} {round(time.time() - _t619)} 秒前有人没起飞，{P619_TRIED_S // 60} 分钟内不再发全队飞令")
                    continue
            except Exception:   # noqa: BLE001
                pass
            # 用户 2026-11-23：16:01 去 Redridge 的 Lakeshire 算出「从 Thor 飞到 Felicia Maline（Darkshire，Duskwood 25 级区）少走 604 码」，
            # 落地点在高等级区、之后还得穿过 Duskwood 才到目的地。落地点所在区域探索等级 ≥ 队伍等级 + HIGH_ZONE_ABOVE 的飞行点不选
            try:
                _blv = _B._area_level(m.map, here(b))
                _plv = min([x.level for x in party.members if x.level] or [m.level or 1])
                # 用户 2026-11-27「切换地图优先使用飞行点」：目的地就在落地点旁（≤FP_HZ_DEST_OK 码，如夜色镇镇内）时
                # 落地即到、不用穿高等级区，照样飞；只有落地后还要走远路时才按区域等级拒绝
                if _blv is not None and _blv >= _plv + _B.HIGH_ZONE_ABOVE and _lib.dist(dest, here(b)) > _B.FP_HZ_DEST_OK:
                    _INF.log_every(m.a, f"fly_hz:{b['npc']}", 600,
                              f"[飞行] 不飞 {b['npc']}：落地点是 {_blv} 级区域（队伍最低 {_plv} 级）")
                    continue
            except Exception:   # noqa: BLE001
                pass
            # 11-22 18:01：去 Rolf's corpse 按「慢 17.9 倍」重算，算出从暴风城飞回哨兵岭「少走 38057 码」，落地点离目标更远。
            # 长途时落地点必须比现在离目标近 FLY_MIN_SAVE_FAR 码以上
            _p830ok = False
            try:      # P830 重开：队长在山体里（_trap830）时「比现在近多少」没有意义（山体里的直线距离不是步行路程）；落地点不在山体里且离目的地 ≤2500 码就放行
                _p830ok = bool(_trap830) and not _p830_trapped(here(b)) and _lib.dist(here(b), dest) <= 2500
                if bool(_trap830) and not _p830ok and not _p830_trapped(here(b)) and _lib.dist(here(b), dest) <= P958_TRANSIT_MAX:
                    _d958 = _p958_next_hop(party, fms, b, dest)      # P958：落地点 2500–3500 码但它的航线里有 ≤2500 码的点（Dungar 2652 码 → Thor），当三段中转放行
                    if _d958:
                        _p830ok = True
                        _INF.log_every(m.a, f"p958:{a['npc']}:{b['npc']}", 600,
                                  f"[P958] 三段飞行：{a['npc']} → {b['npc']}（离目的地 {round(_lib.dist(here(b), dest))} 码，中转）→ {_d958['npc']}（{round(_lib.dist(here(_d958), dest))} 码）→ 目的地，第一段放行")
                if _p830ok:
                    _INF.log_every(m.a, f"p830ok:{a['npc']}:{b['npc']}", 600,
                              f"[P830] 山体内出城 {a['npc']} → {b['npc']}：落地点不在山体内、离目的地 {round(_lib.dist(here(b), dest))} 码（≤2500），不比「现在近多少」，放行")
            except Exception as ex830o:   # noqa: BLE001
                _INF.log_every(m.a, "p830oerr", 300, f"[P830] 放行检查出错：{repr(ex830o)[:80]}")
            if _p830ok:
                pass
            elif _elev791:      # P791：山体里起飞，参照物换成步行实际路程（_pl，查不到就不比），落地点到目的地的直线要比它短 FLY_MIN_SAVE_FAR 码
                if _pl and _lib.dist(here(b), dest) > _pl - _B.FLY_MIN_SAVE_FAR:
                    continue
                _INF.log_every(m.a, f"p791:{a['npc']}:{b['npc']}", 600,
                          f"[P791] 山体内起飞 {a['npc']} → {b['npc']}：落地点离目的地 {round(_lib.dist(here(b), dest))} 码，步行路程 {round(_pl) if _pl else '?'} 码，放行")
            elif far_trip and _lib.dist(here(b), dest) > _lib.dist(m.pos, dest) - (P512_MIN_CLOSER if walk_blocked else _B.FLY_MIN_SAVE_FAR):
                continue
            try:      # P830：落地点又在铁炉堡山体里（步行出口是卡点）而目的地在城外 600 码以上，不选（22:36 从 Thelsamar 飞回 Gryth）
                _p932c = None
                if _lib.dist(here(b), dest) > 600 and _p830_trapped(here(b)):
                    try:      # P932：b 是中转点（b 的航线里有离目的地 ≤2500 码、不在山体内的起飞点 c）时放行第一段，落地后第二段由上面的 P830 放行 b → c
                        # 航线缓存 12 小时内有效；没有缓存（没读过 b 的 flight_map）仍按原规则不选。解除：缓存过期或 b 的航线里没有合格 c
                        _dl932 = party.__dict__.get("_fp_dests_long", {}).get(b["npc"])
                        if _dl932 and time.time() - _dl932[0] < 12 * 3600:
                            _p932c = next((f for f in fms if f is not b and party.fp_node.get(f["npc"]) in _dl932[1]
                                           and _lib.dist(here(f), dest) <= 2500 and not _p830_trapped(here(f))), None)
                    except Exception as ex932:   # noqa: BLE001
                        _INF.log_every(m.a, "p932err", 300, f"[P932] 两段飞行检查出错：{repr(ex932)[:80]}")
                    if not _p932c:      # P958：c 本身 >2500 码但 c 的航线里有 ≤2500 码的 d（Gryth → Dungar → Thor），也当中转放行
                        try:
                            _dl958 = party.__dict__.get("_fp_dests_long", {}).get(b["npc"])
                            if _dl958 and time.time() - _dl958[0] < 12 * 3600:
                                for _f958 in fms:
                                    if _f958 is not b and party.fp_node.get(_f958["npc"]) in _dl958[1] and _lib.dist(here(_f958), dest) <= P958_TRANSIT_MAX \
                                            and not _p830_trapped(here(_f958)) and _p958_next_hop(party, fms, _f958, dest):
                                        _p932c = _f958
                                        break
                        except Exception as ex958b:   # noqa: BLE001
                            _INF.log_every(m.a, "p958err", 300, f"[P958] 三段飞行检查出错：{repr(ex958b)[:80]}")
                    if _p932c:
                        _INF.log_every(m.a, f"p932:{a['npc']}:{b['npc']}", 600,
                                  f"[P932] 两段飞行：{a['npc']} → {b['npc']}（山体内中转）→ {_p932c['npc']}（离目的地 {round(_lib.dist(here(_p932c), dest))} 码），第一段放行")
                if _lib.dist(here(b), dest) > 600 and _p830_trapped(here(b)) and not _p932c:
                    _INF.log_every(m.a, f"p830b:{b['npc']}", 600, f"[P830] 落地点 {b['npc']} 在山体内且离目的地 {round(_lib.dist(here(b), dest))} 码，出城要步行，不选")
                    continue
            except Exception as ex830:   # noqa: BLE001
                _INF.log_every(m.a, "p830err", 300, f"[P830] 落地点检查出错：{repr(ex830)[:80]}")
            cost = (wa + _lib.dist(here(b), dest)) * wk + _lib.dist(here(a), here(b)) * _CONST.FLY_COST
            if best is None or cost < best[0]:
                best = (cost, a, b)
    if best is None:
        _p758_mark_walk(m, party, dest, "没有可用的飞行组合")
        return False
    cost, a, b = best
    saved = walk - cost
    try:                                        # P531：「少走约」不能大于实际剩余路程（19:41 少走 8047 码、剩 1596 码；19:50 少走 34854 码、剩 1637 码）。
        # 慢倍数只用来判断走路成本够不够高；落地点不比现在近就是估算错误，不飞；否则日志里的少走码数封顶为剩余路程
        _rem = max(_lib.dist(m.pos, dest), _pl or 0)
        if saved > _rem:
            if _lib.dist(here(b), dest) >= _lib.dist(m.pos, dest):
                _INF.log_every(m.a, f"p531:{round(dest[0])}:{round(dest[1])}", 600,
                          f"[P531] {a['npc']} → {b['npc']} 估算少走 {round(saved)} 码 > 剩余 {round(_rem)} 码，且落地点不比现在近，当作估算错误，不飞")
                return False
            saved = _rem
    except Exception as ex531:   # noqa: BLE001
        _INF.log_every(m.a, "p531err", 600, f"[P531] 少走码数封顶出错：{repr(ex531)[:80]}")
    if walk_blocked and saved <= 0 and not _trap830:      # P830：步行出城不可达时，直线省路比较无意义
        # P528：19:20 Blackrock Menace 只剩一个刷新点，「步行没走到过」选了 Felicia Maline → Ariena（少走 -1934 码），
        # 全队先往 Darkshire 走，队伍拆成三截，20 分钟 0 战斗。改飞也要比走路省
        _INF.log_every(m.a, f"p528:{round(dest[0])}:{round(dest[1])}", 600,
                  f"[P528] 步行没走到过，但最好的飞法 {a['npc']} → {b['npc']} 比走路还远 {round(-saved)} 码，不飞")
        return False
    if walk_blocked:
        _INF.log_every(m.a, f"p294:{round(dest[0])}:{round(dest[1])}", 300,
                  f"[P294] 步行去 {[round(dest[0]), round(dest[1])]} 没走到过，改飞：{a['npc']} → {b['npc']}"
                  f"（落地点离目的地 {round(_lib.dist(here(b), dest))} 码，直接走约 {round(walk)} 码）")
    elif saved < (_B.FLY_MIN_SAVE_FAR if far_trip else _B.FLY_MIN_SAVE):
        _p758_mark_walk(m, party, dest, f"最好的飞法只省约 {round(saved)} 码")
        if far_trip:
            _INF.log_every(m.a, f"nofly:{round(dest[0])}:{round(dest[1])}", 900,
                      f"[飞行] 去 {[round(dest[0]), round(dest[1])]}（{round(_lib.dist(m.pos, dest))} 码）：最好的是 "
                      f"{a['npc']} → {b['npc']}，只省约 {round(saved)} 码，走路")
        return False
    # P267：22:08–22:14 全队在 Dungar Longdrink ↔ Thor 之间 4 次反向飞行（落地后目的地换到另一座城），没落地干活。
    # 5 分钟内不从刚降落的飞行点飞回刚起飞的飞行点；这时按当前目的地走路，不再反向飞
    _lf = getattr(party, "_last_fly", None)
    if _lf and time.time() - _lf[2] < FLY_REVERSE_BLOCK_S and a["npc"] == _lf[1] and b["npc"] == _lf[0]:
        _INF.log_every(m.a, "fly_reverse", 120,
                  f"[飞行] 刚从 {b['npc']} 飞到 {a['npc']}（{round(time.time() - _lf[2])} 秒前），不立刻飞回；"
                  f"目的地 {[round(dest[0]), round(dest[1])]}，走路")
        return False
    node = party.fp_node[b["npc"]]
    _lib.log(m.a, f"全队从 {a['npc']} 飞到 {b['npc']}（少走约 {round(saved)} 码；目的地 {[round(dest[0]), round(dest[1])]}，"
             f"离落地点 {round(_lib.dist(here(b), dest))} 码）")
    ok = {}      # P726：_last_fly / _fly_ts 挪到 at_npc 之后、有人起飞成功才记（原来选中就记，递归 262 层记了 262 次）

    def fn(mem, ent):
        try:      # P833：队员离飞行管理员 250–316 码就读 flight_map，服务器回「not a flight master in range」被当成没有航线（23:49:07）。
            # 先走到 8 码内再读；仍回 in range 错误就走近重试一次，不当成「没有目的地列表」
            _p734_close_in(mem.a, ent, "起飞")
        except Exception as ex833:   # noqa: BLE001
            _INF.log_every(mem.a, "p833err", 300, f"[P833] 起飞前走近出错：{repr(ex833)[:80]}")
        r = mem.a.call("flight_map", target=ent["id"])
        _nr833 = "not a flight master in range" in str(r)
        if _nr833:
            try:
                _INF.log_every(mem.a, f"p833:{a['npc']}", 120, f"[P833] {a['npc']} 的 flight_map 回「不在飞行管理员射程内」，再走近一次重读")
                _p734_close_in(mem.a, ent, "起飞(重试)")
                r = mem.a.call("flight_map", target=ent["id"])
                _nr833 = "not a flight master in range" in str(r)
            except Exception as ex833b:   # noqa: BLE001
                _INF.log_every(mem.a, "p833err2", 300, f"[P833] 重读 flight_map 出错：{repr(ex833b)[:80]}")
        _, dests = _fp_nodes(r)
        _p786_note_dests(party, a["npc"], r)   # P786
        if _nr833 and not dests:
            # P833：仍在射程外只是人没到位，不是航线不存在：不写 _p786_nodest 封禁；返回 False 交 P619 重试 / P619 冷却
            _INF.log_every(mem.a, f"p833b:{a['npc']}", 120, f"[P833] {a['npc']} 走近后 flight_map 仍回射程外，本次没起飞，不记「无航线」封禁")
            return False
        if not any(d.get("id") == node for d in dests):
            _lib.log(mem.a, f"[飞行] 从 {a['npc']} 不能直飞 {b['npc']}，改走路")
            try:      # P786：复查无效（缓存只在 flight_map 有目的地列表时才写，返回错误 / 空列表时 maybe_fly 反复选同一对：18:37、18:57、19:08 三次）。
                # 没拿到目的地列表时记下这一对，P786_DESTS_TTL 内选 (a,b) 不再选它，并把原文写进日志查原因
                if not dests:
                    party.__dict__.setdefault("_p786_nodest", {})[(a["npc"], b["npc"])] = time.time()
                    _INF.log_every(mem.a, f"p786raw:{a['npc']}", 300, f"[P786] {a['npc']} 的 flight_map 没有目的地列表，原文: {str(r)[:200]}；{_B.P786_DESTS_TTL // 60} 分钟内不再选 {a['npc']} → {b['npc']}")
            except Exception as ex786b:   # noqa: BLE001
                _INF.log_every(mem.a, "p786err3", 300, f"[P786] 记录无航线出错：{repr(ex786b)[:80]}")
            return False
        r = mem.a.call("fly", target=ent["id"], destination=node)
        ok[mem.name] = not (isinstance(r, dict) and r.get("error"))
        if not ok[mem.name]:
            _lib.log(mem.a, f"[飞行] 起飞失败: {str(r.get('error'))[:80]}")
            _p739_flight_fail(mem, r)   # P739
        return ok[mem.name]
    _t716 = time.time()
    party.at_npc(a["npc"], [a["x"], a["y"], a["z"]], fn)
    _unr706 = set()
    _refused716 = False
    try:      # P716：at_npc 几秒内就空手返回且起飞点已进 _npc_skip（P590 路线风险 / 连续没走到）：根本没人出发，不是没起飞，
        # 不进下面的「没起飞，重试」、不记 P619 tried（原来同一秒误判全队没起飞，还连带把起飞点记成走不到）
        if not any(ok.values()) and time.time() - _t716 < 8 and party.__dict__.get("_npc_skip", {}).get(a["npc"], 0) > time.time():
            _refused716 = True
            for x in party.members:
                x._p706_unreached = (a["npc"], time.time())
            _lib.log(m.a, f"[P716] at_npc 当场拒绝去 {a['npc']}（{round(time.time() - _t716, 1)} 秒，起飞点已封），没人出发，不算没起飞、不重试")
    except Exception as ex716:   # noqa: BLE001
        _INF.log_every(m.a, "p716err2", 300, f"[P716] 判断 at_npc 拒绝出错：{repr(ex716)[:80]}")
    try:      # P619：队长没起飞（ok 里没有他或起飞失败）时，先让没起飞的人重试一次；队长已飞走则不重试（at_npc 会把队长拉回来）
        _nf = {x.name for x in party.members if not ok.get(x.name)}
        # P706：没起飞的人里有「根本没走到起飞点」的（at_npc 里记了 _p706_unreached）：步行没到不算飞行失败，
        # 不受「有人在战斗就不重试」限制（at_npc 自己会先打完再走），也不记 P619 冷却
        try:      # P732：灵魂 / 死亡的人不进重试名单（他们走自己的复活流程）
            _gh732 = {x.name for x in party.members if x.name in _nf and (x.st.get("life") or {}).get("state", "alive") != "alive"}
            if _gh732:
                _INF.log_every(m.a, "p732retry", 120, f"[P732] {', '.join(sorted(_gh732))} 是灵魂 / 死亡状态，不列入没起飞重试名单")
                _nf = _nf - _gh732
        except Exception as ex732:   # noqa: BLE001
            _INF.log_every(m.a, "p732err2", 300, f"[P732] 重试名单剔除灵魂出错：{repr(ex732)[:80]}")
        _unr706 = {x.name for x in party.members if x.name in _nf and (getattr(x, "_p706_unreached", None) or ("",))[0] == a["npc"]}
        # P1003：P826 的 10 分钟从第一次「没走到」起算，每次重试前就查（原来只在飞行失败返回后查，跨两轮 14 分钟才触发）；
        # 超时这里不再重试，后面 P826 分支会记 P619 冷却换起飞点。只减少重试，不阻止任何行程
        _over826 = False
        try:
            _e1003 = party.__dict__.get("_p826_walk_first", {}).get(a["npc"])
            if _unr706 and _e1003 and time.time() - _e1003[0] > 600 and time.time() - _e1003[1] <= 900:
                _over826 = True
                _lib.log(m.a, f"[P1003] {a['npc']} 「没走到再飞」已续 {round((time.time() - _e1003[0]) / 60)} 分钟，重试前就停，记 P619 冷却")
        except Exception as ex1003:   # noqa: BLE001
            _INF.log_every(m.a, "p1003err", 300, f"[P1003] 重试前超时判断出错：{repr(ex1003)[:80]}")
        if _nf and not _over826 and not _refused716 and party.leader.name in _nf and (_unr706 or not any(x.get("combat") for x in (y.st for y in party.members))):
            if _unr706:
                _lib.log(m.a, f"[P706] {', '.join(sorted(_unr706))} 没走到 {a['npc']}（不是起飞失败），重新走过去再飞，不记 P619 冷却")
            try:      # P730：离起飞点 >1500 码或复活虚弱的队员不派去步行（19:48 a5 复活后步行 3000 码去 Dungar，死在 Bellygrub 营地边），交给 follower_tick 的 chase_fly 走最近飞行点
                _far730 = {x.name for x in party.members if x.name in _nf and x is not party.leader
                           and (_lib.dist(x.pos, (a["x"], a["y"])) > P730_RETRY_MAX_D or _DOM_common_helpers.res_sick_left(x) > 0)}
                if _far730:
                    _lib.log(m.a, f"[P730] {', '.join(sorted(_far730))} 离 {a['npc']} 太远（>{P730_RETRY_MAX_D} 码）或复活虚弱，不派去步行重试，"
                             f"交追队飞行（chase_fly）走最近飞行点")
                    _nf = _nf - _far730
            except Exception as ex730:   # noqa: BLE001
                _INF.log_every(m.a, "p730err", 300, f"[P730] 剔除远处队员出错：{repr(ex730)[:80]}")
            _lib.log(m.a, f"[P619] {', '.join(sorted(_nf))} 没起飞，重试一次（走到 {a['npc']} 旁再飞）")
            party.at_npc(a["npc"], [a["x"], a["y"], a["z"]], fn, only=_nf)
    except Exception as ex619:   # noqa: BLE001
        _INF.log_every(m.a, "p619err", 300, f"[P619] 重试起飞出错：{repr(ex619)[:80]}")
    # P706：重试后仍没起飞的人里，哪些其实是没走到起飞点（步行没到，不是飞行失败）
    _unr706 = {x.name for x in party.members if not ok.get(x.name) and (getattr(x, "_p706_unreached", None) or ("",))[0] == a["npc"]}
    _walk706 = bool(_unr706) and all(x.name in _unr706 for x in party.members if not ok.get(x.name))
    if ok and any(ok.values()):
        party._last_fly = (a["npc"], b["npc"], time.time())
        party._last_fly_ok = {n for n, v in ok.items() if v}     # P936：记下这趟谁飞上了，没飞上的人 follower_tick 自己飞同一落地点
        party.__dict__.setdefault("_fly_ts", []).append(time.time())     # P382：60 分钟飞行预算（P726：成功起飞才记）
    if not ok or not any(ok.values()):
        # P826：「没走到，重新走过去再飞」同一起飞点最多续 10 分钟（原来 18:57–19:25 续了 28 分钟），超过就记 P619 冷却
        _w826 = party.__dict__.setdefault("_p826_walk_first", {})
        _f826 = None
        if _walk706:
            _e826 = _w826.get(a["npc"])
            if not _e826 or time.time() - _e826[1] > 900:     # 两次之间隔 >15 分钟算新一轮
                _e826 = [time.time(), time.time()]
            _e826[1] = time.time()
            _w826[a["npc"]] = _e826
            _f826 = _e826[0]
        if _walk706 and time.time() - _f826 > 600:
            _lib.log(m.a, f"[P826] {a['npc']} 「没走到再飞」已重试 {round((time.time() - _f826) / 60)} 分钟，记 P619 冷却，不再续")
            _w826.pop(a["npc"], None)
            _walk706 = False
        if _walk706:
            _lib.log(m.a, f"[P706] {', '.join(sorted(_unr706))} 重试后仍没走到 {a['npc']}，不记 P619 冷却（不是起飞失败）")
        else:
            party.__dict__.setdefault("_p619_tried", {})[(a["npc"], b["npc"])] = time.time()     # P619：一个都没飞起来也记 tried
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
        if all((s.get("pos") or {}) and _lib.dist(((s.get("pos") or {}).get("x", 0), (s.get("pos") or {}).get("y", 0)),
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
            if s.get("flying") or (p and _lib.dist((p.get("x", 0), p.get("y", 0)), bp[:2]) > 150):
                far.append(x.name)
        if not far:
            break
        _INF.log_every(m.a, "fly_grace", 30, f"[飞行] 等 {'/'.join(far)} 落地（最多 90 秒）")
        time.sleep(5)
    # P119：16:33 全队飞铁炉堡，法师没到 Gryth Thurden，16:35:58 仍写「全队已到」，他一个人从 Thelsamar
    # 步行追 1600 码，穿 Stonesplinter 区被围死。落地后逐个核对：没起飞、起飞失败、或离 B >150 码的，
    # 记为没跟上，交给 straggler_fly（P116）让他自己飞过来，不让他步行追
    lag = []
    for x in party.members:
        st = x.status() or {}
        p = st.get("pos") or {}
        d = _lib.dist((p.get("x", 0), p.get("y", 0)), bp[:2]) if p else 99999
        if not ok.get(x.name) or d > 150:
            lag.append((x, d))
    if not lag:
        _lib.log(m.a, f"全队已到 {b['npc']}")
        try:      # P677：全队已落在 b：之前对 b 的「走不到」封禁作废，否则 P619 拒绝把它当起飞点
            if party.__dict__.get("_npc_skip", {}).pop(b["npc"], None):
                _INF.log_every(m.a, f"p677c:{b['npc']}", 300, f"[P677] 全队已到 {b['npc']}，清掉它的「走不到」封禁")
        except Exception as ex677:   # noqa: BLE001
            _INF.log_every(m.a, "p677err2", 600, f"[P677] 清封禁出错：{repr(ex677)[:80]}")
        return True
    lead_lag = next((d for x, d in lag if x is party.leader), None)
    try:      # P619：重试后仍有人没起飞，这对飞行点记 10 分钟 tried；队长没起飞时追队飞行也不飞他所在的起点
        if (any(not ok.get(x.name) for x, _d in lag) or lead_lag is not None) and not _walk706:   # P706：只是没走到不记冷却
            party.__dict__.setdefault("_p619_tried", {})[(a["npc"], b["npc"])] = time.time()
            if lead_lag is not None:
                party._p619_leader_stuck = (a["npc"], time.time())
            _lib.log(m.a, f"[P619] {a['npc']} → {b['npc']} 重试后仍有人没起飞/没到，{P619_TRIED_S // 60} 分钟内不再发全队飞令"
                     f"{'；队长没起飞，追队飞行不飞' + a['npc'] if lead_lag is not None else ''}")
    except Exception as ex619:   # noqa: BLE001
        _INF.log_every(m.a, "p619err2", 300, f"[P619] 记录没起飞出错：{repr(ex619)[:80]}")
    for x, d in lag:
        if x is party.leader:
            continue
        why = "没起飞" if x.name not in ok else ("起飞失败" if not ok[x.name] else f"离 {b['npc']} {round(d)} 码")
        _lib.log(m.a, f"[飞行] {x.name} 没跟上（{why}），让他自己飞过来，不步行追")
        if lead_lag is None and d < 99999:
            p = x.st["pos"]
            x._straggler_fly_at = 0                  # 立即允许掉队飞行
            try:
                straggler_fly(party.leader, party, x, (p["x"], p["y"], p.get("z", 0)), d, _CONST.STRAGGLER_STILL_S)
            except Exception as ex:   # noqa: BLE001
                _lib.log(m.a, f"[飞行] 掉队飞行出错: {repr(ex)[:80]}")
    if lead_lag is not None:
        _lib.log(m.a, f"[飞行] 队长自己离 {b['npc']} {round(lead_lag)} 码，没落到目的地")
    return True


def _p758_mark_walk(m, party, dest, why):
    """P758：maybe_hearth 判定这趟去 dest 实际是步行（飞行省不了路 / 没有飞行组合）时记一笔，_turnin_camp_risk 的 >1500 码豁免据此取消。"""
    try:
        lst = [w for w in party.__dict__.setdefault("_p758_walk", []) if time.time() - w[2] < _B.P758_WALK_TTL
               and _lib.dist(w[:2], dest[:2]) > 100]
        lst.append((dest[0], dest[1], time.time()))
        party._p758_walk = lst
        _INF.log_every(m.a, f"p758m:{round(dest[0] / 100)}:{round(dest[1] / 100)}", 600,
                  f"[P758] 去 {[round(dest[0]), round(dest[1])]} 飞行规划判走路（{why}），交任务路线按步行查营地圈")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p758err", 300, f"[P758] 记录走路出错：{repr(ex)[:80]}")


def _p758_walking(party, dest):
    """P758：dest 在 P758_WALK_TTL 秒内被飞行规划判过「走路」。"""
    try:
        return any(time.time() - w[2] < _B.P758_WALK_TTL and _lib.dist(w[:2], dest[:2]) <= 100
                   for w in party.__dict__.get("_p758_walk", []))
    except Exception:   # noqa: BLE001
        return False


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
        if p and len(p) >= 3 and p[2] is not None and 40 < _lib.dist(me, p) < 1500:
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
        if _lib.dist(m.pos, me) > 20:
            _lib.log(m.a, f"困在 {[round(v) for v in me]}：本地网格走出 {round(_lib.dist(m.pos, me))} 码到 "
                     f"{[round(v) for v in m.pos]}，脱困")
            _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
            party._stranded_since = 0
            return True
    _INF.log_every(m.a, "nav_escape_fail", 600, f"困在 {[round(v) for v in me]}：本地网格试了 {tried} 个点都没走出去")
    return False


def _mark_hearth(party):
    """P132 第 1 条：全队炉石后按人记冷却——活着的人都算用掉（被打断的 _rehearth 已重读），灵魂 / 尸体不算。"""
    hb = hearth_by(party)
    now = time.time()
    for mem in party.members:
        if _DOM_survival_death_retreat._alive(mem):
            hb[mem.name] = now
    party.save()


def _rehearth(party):
    """P58 第 2 条：炉石被打断（不是冷却）的人站定再读，最多再读 2 次；还没回到旅店才步行。
    12:52 牧师 Hearthstone (interrupted) 后步行 1921 码，60 分钟只打了 5 场灰怪。"""
    for n in range(3):
        for mem in party.members:
            mem.status()
        far = [mem for mem in party.members if party.home and _lib.dist(mem.pos, party.home) > 60]
        if not far:
            return
        if n == 2:
            break
        for mem in far:
            _lib.log(mem.a, f"炉石没回到旅店，站定再读一次（第 {n + 1} 次重读）")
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
            _d = round(_lib.dist(mem.pos, party.home))
            _last = party.__dict__.setdefault("_hearth_last_d", {})
            if _d >= 500 and _res and all("ok" in r and "error" not in r for r in _res):
                party.__dict__.setdefault("_rebind", {})[mem.name] = time.time()
                _lib.log(mem.a, f"[P304] 炉石落点固定在离 {party.home_name} {_d} 码处"
                           f"（上次 {_last.get(mem.name)}），判定炉石没绑在 {party.home_name}，下次在旅店补绑")
            _last[mem.name] = _d
        except Exception:   # noqa: BLE001
            pass
        _lib.log(mem.a, f"炉石没回到旅店（被打断或冷却中），步行前往；离炉石点 {round(_lib.dist(mem.pos, party.home))} 码，"
                   f"飞行中={bool((mem.st or {}).get('flying'))}，use_item 返回 {_res}")
        # P304 重开补充：已判定炉石绑在别处（上面记进 _rebind）的人，立刻按掉队处理（飞行点），不步行穿 Riverpaw 营地
        try:
            if mem.name in (party.__dict__.get("_rebind") or {}) and _lib.dist(mem.pos, party.home) >= 500:
                mem._straggler_fly_at = 0
                straggler_fly(party.leader, party, mem, tuple(mem.pos[:3]), _lib.dist(mem.pos, party.leader.pos),
                              _CONST.STRAGGLER_STILL_S)
        except Exception as ex:   # noqa: BLE001
            _lib.log(mem.a, f"[炉石] P304 掉队飞行出错：{repr(ex)[:80]}")


def _p786_note_dests(party, npc, r):
    """P786：记下飞行管理员 npc 的 flight_map 可飞航点 id 集合，maybe_fly 选 (a,b) 时用来过滤没有直达航线的组合。"""
    # 2026-12-02：这里原来写 log_every(None, ...)。lib.log 要用 a.n 拼行首，None 会抛 AttributeError，
    # 而且三层 try/except 里的日志都是 None，异常一路抛出去，maybe_fly 的起飞回调在 fly 之前就中断了（at_npc 记成
    # 「npc action error: 'NoneType' object has no attribute 'n'」，那个人这次没起飞，后面只好走掉队飞行）。用队长的 agent 记日志
    _la = getattr(getattr(party, "leader", None), "a", None)
    try:
        _, dests = _fp_nodes(r)
        if dests:
            _old958 = party.__dict__.get("_fp_dests_long", {}).get(npc)
            party.__dict__.setdefault("_fp_dests", {})[npc] = (time.time(), {d.get("id") for d in dests})
            party.__dict__.setdefault("_fp_dests_long", {})[npc] = (time.time(), {d.get("id") for d in dests})      # P932：不过期缓存，两段飞行判断用
            try:      # P958：新记 / 变化 / 超 10 分钟时落盘，bot 重启后不丢（见 Party.__init__ 的 fp_dests）
                if not _old958 or _old958[1] != {d.get("id") for d in dests} or time.time() - _old958[0] > 600:
                    party.save()
                    _INF.log_every(_la, f"p958save:{npc}", 600, f"[P958] 记下并落盘 {npc} 的航线 {sorted(i for i in {d.get('id') for d in dests} if i is not None)}")
            except Exception as ex958s:   # noqa: BLE001
                _INF.log_every(_la, "p958saveerr", 600, f"[P958] 航线缓存落盘出错：{repr(ex958s)[:80]}")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(_la, "p786note", 600, f"[P786] 记录航线出错：{repr(ex)[:80]}")


def _p958_edge_absent(party, a, b):
    """P958：飞行网络是固定的。a 的航线缓存（_fp_dests_long，12 小时内）读过且里面没有 b → True（直飞必失败）；没缓存返回 False（不拦）。"""
    try:
        _dl = party.__dict__.get("_fp_dests_long", {}).get(a["npc"])
        return bool(_dl and time.time() - _dl[0] < 12 * 3600 and party.fp_node.get(b["npc"]) not in _dl[1])
    except Exception:   # noqa: BLE001
        return False


def _p958_reroute(m, party, fms, a, b, tag):
    """P958：a 直飞不到 b（航线缓存里没有）时，改飞中转点 c（a 能直飞 c、c 的航线里有 b，选离 b 最近的），返回 c；找不到返回 None（调用方不飞）。
    解除条件：缓存 12 小时过期或 a 的航线里有 b。"""
    try:
        if not _p958_edge_absent(party, a, b):
            return b
        _dla = party.__dict__.get("_fp_dests_long", {}).get(a["npc"])
        _nb = party.fp_node.get(b["npc"])
        _cs = [c for c in fms if c is not a and c is not b and party.fp_node.get(c["npc"]) in _dla[1]
               and _nb in (party.__dict__.get("_fp_dests_long", {}).get(c["npc"], (0, set()))[1])]
        if _cs:
            c = min(_cs, key=lambda x: _lib.dist((x["x"], x["y"]), (b["x"], b["y"])))
            _INF.log_every(m.a, f"p958rr:{tag}:{a['npc']}:{b['npc']}", 600, f"[P958] {tag}：{a['npc']} 直飞不到 {b['npc']}（航线缓存里没有），改飞中转点 {c['npc']}，落地后再飞 {b['npc']}")
            return c
        _INF.log_every(m.a, f"p958nr:{tag}:{a['npc']}:{b['npc']}", 600, f"[P958] {tag}：{a['npc']} 直飞不到 {b['npc']}，也找不到一段中转，本次不飞（12 小时内缓存有效）")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p958rrerr", 300, f"[P958] 中转检查出错：{repr(ex)[:80]}")
        return b
    return None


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
    return max(0.0, _CONST.HEARTH_CD - (time.time() - hearth_by(party).get(x.name, 0)))


def _p925_route_mobs(x, dest):
    """P925：x 单人去 dest 的路线（path_plan 取样点，取不到用直线）60 码内，等级 ≥ 自己 −3 的非精英（Rank 0）敌对怪 ≥8 只返回原因，否则 None。
    _route_hazard 只看湖框 / 营地圈，不看普通怪密度：22:08 法师 23 级走到 Dragonmaw 盆地（150 码内 Grunt 14 + Scout 17，19–21 级）被 2 只追死。
    起点 100 码内不算（能走出来）。不是永久封印：调用方排 5 分钟后重试，队伍最低 ≥ P846_SKIP_LV 或出错一律放行。"""
    try:
        lv = int(x.level or 0)
        if not lv or x.map != 0 or lv >= _B.P846_SKIP_LV:
            return None
        pts, _real = _B._p923_route_pts(x, dest)
        src = tuple(x.pos[:2])
        import sqlite3
        db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
        seen = set()
        try:
            for p in pts:
                if _lib.dist(p, src) <= 100:
                    continue
                for g, px, py in db.execute(
                        "SELECT c.guid, c.position_x, c.position_y FROM creature c "
                        "LEFT JOIN (SELECT guid, MIN(entry) AS entry FROM creature_spawn_entry GROUP BY guid) se ON se.guid = c.guid "
                        "JOIN creature_template t ON t.entry = COALESCE(NULLIF(c.id, 0), se.entry) "
                        "WHERE c.map = ? AND t.Rank = 0 AND t.NpcFlags = 0 AND t.MinLevel >= ? "
                        f"AND t.Faction NOT IN ({_B._FRIENDLY_SQL}) "
                        "AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ?",
                        (x.map, lv - P925_MOB_GAP, p[0] - P925_MOB_R, p[0] + P925_MOB_R, p[1] - P925_MOB_R, p[1] + P925_MOB_R)):
                    if (px - p[0]) ** 2 + (py - p[1]) ** 2 <= P925_MOB_R ** 2:
                        seen.add(g)
        finally:
            db.close()
        if len(seen) >= P925_MOB_N:
            return f"沿途[P925]（{P925_MOB_R} 码内）有 {len(seen)} 只 ≥{lv - P925_MOB_GAP} 级普通怪（≥{P925_MOB_N}），单人走太险，排到下次"
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(x.a, "p925routeerr", 300, f"[P925] 路线怪密度检查出错，放行：{repr(ex)[:80]}")
    return None


def _p842_wet_waypoint(m, party, i, pos):
    """P842：路线 travel 步骤去 Wetlands（终点 400 码内、WETLANDS_ROUTE_I 步）时，队长还在 Thelsamar 北侧一带
    （x -5700..-4100, y -3200..-2200）就先走低地中间点，返回要 gather 的点；不适用或已走完返回 None。
    在山脊 (-4720,-2430) 300 码内（正是卡点）退回第 1 个点，沿走通的轨迹重走。
    同时 30 分钟没缩短离终点的距离就写 [卡点诊断]（不取消指令，只让 supervisor 看到）。"""
    if i != _B.WETLANDS_ROUTE_I or not pos:
        return None
    ld = party.leader
    lp = tuple(ld.pos[:2])
    dd = _lib.dist(lp, pos)
    # 30 分钟无进展诊断
    pg = party.__dict__.get("_p842_prog")
    now = time.time()
    if not pg or dd < pg[0] - 300:
        party._p842_prog = (dd, now)
    elif now - pg[1] > 1800:
        _INF.log_every(m.a, "p842diag", 1800, f"[P842][卡点诊断] 去 Wetlands 30 分钟离终点只剩 {round(dd)} 码没缩短 300 码以上，"
                                         f"队长在 {[round(v) for v in lp]}，交 supervisor")
    if not (-5700 <= lp[0] <= -4100 and -3200 <= lp[1] <= -2200) or dd < 800:
        return None
    wps = P842_WET_WPS
    if _lib.dist(lp, P842_RIDGE) < 300:
        k = 0
    else:
        k = min(range(len(wps)), key=lambda j: _lib.dist(lp, wps[j]))
        if _lib.dist(lp, wps[k]) < 60:
            k += 1
    if k >= len(wps):
        return None
    _INF.log_every(m.a, "p842wp", 120, f"[P842] 去 Wetlands 先走低地中间点 {k + 1}/{len(wps)} {wps[k]}（队长在 "
                                  f"{[round(v) for v in lp]}，离终点 {round(dd)} 码），不直接对终点做本地网格寻路")
    return (wps[k][0], wps[k][1], ld.pos[2])


def _route_near_src(m, party, qid):
    """P97：路线 do 步骤的任务还缺的物品 / 怪，在队伍 ROUTE_NEAR_SRC 码内有等级上限内的 DB 刷新点 →
    (怪或物品名, 距离)，没有返回 None。Thelsamar Blood Sausages 的目标区在 16–18 级怪那边，
    旅店 300 码内就有 Elder Black Bear / Forest Lurker / Mountain Boar（10–12 级）。"""
    try:
        needs = party.needs_for(qid)
    except Exception:   # noqa: BLE001
        return None
    cap = _DOM_common_helpers.party_level(party) + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    best = None
    for (kind, name) in needs:
        if kind == "collect":
            pts = _DOM_questing_quests._collect_db_spawns(m, party, qid, name)
        elif kind == "kill":
            if (_B._MOB_LV.get(name) or _B._mob_min(name) or 0) > cap or _B._rare_mob(name):
                continue
            pts = _DOM_questing_quests.db_spawns(m.map, name)
        else:
            continue
        for p in pts:
            d = _lib.dist(m.pos, p)
            if d < _B.ROUTE_NEAR_SRC and (best is None or d < best[1]):
                best = (name, d)
    return best


def _route_area_overcap(m, party, area):
    """P97 第 2 条：目标区（半径 +50 码）里 DB 的怪全部超过等级上限 → 返回其中最低等级，否则 None。"""
    if not area or area.get("x") is None:
        return None
    cap = _DOM_common_helpers.party_level(party) + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    r = (area.get("radius") or 60) + 50
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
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
    _lines709, _nostart709 = [], []   # P709：逐物品明细先收集，tick 末只写 1 行汇总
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
                if now - lt < _CONST.SRC_LOCK_WINDOW:
                    continue
                ds = [(k[1], diag[(q["id"], k[1])]) for k in keys if (q["id"], k[1]) in diag]
                stage = "；".join(f"{n} {round((now - d[0]) / 60)} 分钟前跑到，" + "→".join(f"{a}{b}" for a, b in d[1].items())
                                 for n, d in ds[:3]) if ds else "needs 循环从没跑到这个物品的来源"
                sk = party.skip_focus.get(q["id"], 0) - now
                if not ds:
                    _nostart709.append(o["name"])
                _lines709.append(f"[来源诊断] [{q.get('title')}] {o['name']} {o.get('have', '?')}/{o.get('need', '?')}"
                         f"（来源 {'/'.join(k[1] for k in keys[:4])}）：本 tick 任务 {qid}（focus {party.focus}，"
                         f"route_area {'有' if party.route_area else '无'}，锁定 {(_DOM_questing_quests._src_lock(party) or [None])[0]}），"
                         f"在本 tick needs 里 {'是' if any(k in needs for k in keys) else '否'}，"
                         f"退避 {round(sk / 60) if sk > 0 else 0} 分钟，{stage}")
    try:
        if _lines709:
            _lib.log(m.a, f"[来源诊断] 汇总：{len(seen)} 个任务 {len(_lines709)} 个物品 30 分钟 0 趟，"
                     f"needs 循环没跑到：{'、'.join(_nostart709[:2]) or '无'}（逐物品明细 600 秒一次，见 [来源诊断明细]）")
            _INF.log_every(m.a, "p709srcdetail", 600, "[来源诊断明细] " + " | ".join(l[len("[来源诊断] "):] for l in _lines709))
    except Exception as ex709:   # noqa: BLE001
        _INF.log_every(m.a, "p709srcerr", 600, f"[P709] 来源诊断汇总出错：{repr(ex709)[:80]}")


def _p654_route_high(m, dst):
    """P654：m.pos→dst 的路线（含 safer_path 绕行）上 ≥ 自己等级 +HIGH_ZONE_ABOVE 的刷新点列表；规划不了 / 出错返回 []（放行）。
    潜行汇合（_sneak_chase）、灵魂医者复活后走去飞行点（_p545_hearth）和落单撤退（_p515_solo_run，P666）共用。"""
    try:
        if not _lib._nav or m.map != 0:
            return []
        _lv = m.level or 1
        _pth, _dsc, _nt = _danger0.safer_path(_lib._nav, m.map, tuple(m.pos[:3]),
                                              (dst[0], dst[1], dst[2] if len(dst) > 2 else m.pos[2]), _lv)
        if not _pth or len(_pth) < 2:
            return []
        return [h for h in _danger0.high_spawns(m.map, _pth, _lv) if h[1][3] >= _lv + _B.HIGH_ZONE_ABOVE]
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p654err", 300, f"[P654] 路线检查出错：{repr(ex)[:80]}")
        return []


def _idle_hearth(m, party, needs):
    """P105 第 3 条：B 13:11 后在 Dun Morogh 北门 32 分钟 0 战斗（整片落空 + 任务 314 需求点走不到），
    战略要它回 Thelsamar 但 bot 没有回据点的触发。到了「没有任务可做、只能刷怪」这一步时：
    IDLE_HEARTH_S 内一场都没开（party._hunt_t）、炉石点在 IDLE_HEARTH_MIN_D 码外、炉石不在冷却、没人在战斗，
    就全队炉石回据点，并把刷怪锚点改到据点。返回 True 表示这一 tick 用掉了。"""
    now = time.time()
    t0 = party.__dict__.setdefault("_idle_t0", now)
    last = max(getattr(party, "_hunt_t", 0) or 0, t0)
    if now - last < _B.IDLE_HEARTH_S or not party.home or now - party.hearth_at < _CONST.HEARTH_CD or getattr(party, "_mig_flags", None):
        return False
    if in_capital(m) or _lib.dist(m.pos, party.home) < _B.IDLE_HEARTH_MIN_D:
        return False
    # P939：有用户指令（orders.json）时不炉石回据点。2026-12-01 11:28 全队在死亡矿井门口等牧师虚弱期，
    # 这里判成「15 分钟没开怪」要飞回 Wetlands（7000 码外），只因 Thor 不能直飞才没走成。
    _st = (_DOM_questing_quests._orders_load().get("steps") or [])
    if _st:
        _INF.log_every(m.a, "p939", 300, f"[P939] 有用户指令（第一步 {_st[0].get('do')}），不炉石回据点")
        return False
    if any(x.st.get("combat") for x in party.members):
        return False
    # P468：20:43:13 全队炉石回据点时牧师离队长 442 码，被丢在 Thor（离队长 2400+ 码），之后单人追队连死 2 次。
    # 炉石前先看有没有人离炉石的人 >300 码：有就先等集合（最多等 STRAGGLER_GATHER_S 秒，免得互等），不炉石
    try:
        _far = [x.name for x in party.members
                if x is not m and x.map == m.map and (x.st.get("life") or {}).get("state", "alive") == "alive"
                and HEARTH_GATHER_D < _lib.dist(m.pos, x.pos) <= HEARTH_GATHER_MAX_D]   # P629：>1000 码的落单者 300 秒内到不了，不等
    except Exception:   # noqa: BLE001
        _far = []
        _INF.log_every(m.a, "p629err", 300, "[P629] 计算集合名单出错，按不等人处理")
    if _far:
        _g0 = party.__dict__.setdefault("_hearth_gather_t0", now)
        if now - _g0 < HEARTH_GATHER_S and not _DOM_party_regroup._p693_depart_expired(m, party, "P468 先集合再炉石"):   # P693：共用出发等人累计
            _INF.log_every(m.a, "p468gather", 60, f"[P468] 要全队炉石回据点，但 {'、'.join(_far)} 离我 >{HEARTH_GATHER_D} 码，"
                                             f"先集合再炉石（已等 {round(now - _g0)} 秒，最多 {HEARTH_GATHER_S}）")
            return False
    party.__dict__.pop("_hearth_gather_t0", None)
    try:   # P629：>1000 码的落单者不等，留一条日志供复查
        _lone = [x.name for x in party.members if x is not m and x.map == m.map
                 and (x.st.get("life") or {}).get("state", "alive") == "alive" and _lib.dist(m.pos, x.pos) > HEARTH_GATHER_MAX_D]
        if _lone:
            _INF.log_every(m.a, "p629lone", 120, f"[P629] {'、'.join(_lone)} 离我 >{HEARTH_GATHER_MAX_D} 码，不等集合，其余人直接炉石")
    except Exception:   # noqa: BLE001
        pass
    _lib.log(m.a, f"[回据点] （60 分钟已飞 {fly_budget_used(party)} 次）{round((now - last) / 60)} 分钟一场没开，{'任务需求点走不到，' if needs else ''}"
             f"据点 {party.home_name} 在 {round(_lib.dist(m.pos, party.home))} 码外，全队炉石回去刷怪")
    party._idle_t0 = now
    if _DOM_common_helpers.maybe_hearth(m, party, tuple(party.home)):
        party.anchor = tuple(party.home[:3]) if len(party.home) > 2 else (party.home[0], party.home[1], m.pos[2])
        party.grind_center = None
        party.explore_r = 60
        party.focus = None
        return True
    return False


def _p642_walk(m, party, p):
    """P642：「无任务，全队去刷 X」原来是队长一个 goto(timeout=150) 走到底，期间不看队员。
    22:51:30 出发 832 码，刚出复活虚弱 / 顺手修理的队员 50 秒后还在 155–207 码外，22:55 队长单走在前 586 码被围死。
    ≥500 码的行程改成每 ~30 秒一段，段间看活着、没在炉石的队员：离队长 >300 码就原地等（每趟 ≤120 秒）。"""
    if _lib.dist(m.pos, p) < P642_LONG_D:
        return _B.goto(m.a, *p, tol=10, timeout=150)
    t0, waited = time.time(), 0.0
    while time.time() - t0 < 150 + P642_WAIT_MAX and _lib.dist(m.pos, p) > 30 and not party.stop:
        try:
            for f in party.followers:
                f.status()
            lag = [f for f in party.followers if party._alive(f) and not getattr(f, "_hearthing", False)
                   and _lib.dist(f.pos, m.pos) > P642_LAG_D]
            if lag and waited < P642_WAIT_MAX and not _DOM_party_regroup._p693_depart_expired(m, party, "P642 长途行程"):   # P693：共用出发等人累计
                _INF.log_every(m.a, "p642wait", 30, f"[P642] 去刷怪点的长途行程：{'、'.join(f'{f.name}（{round(_lib.dist(f.pos, m.pos))} 码）' for f in lag)}"
                                                 f" 落后 >{P642_LAG_D} 码，队长原地等（已等 {round(waited)} 秒，上限 {P642_WAIT_MAX}）")
                time.sleep(5)
                waited += 5
                continue
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "p642err", 600, f"[P642] 查队员距离出错：{repr(ex)[:100]}")
        before = m.pos
        _t0g = time.time()
        _r642 = _B.goto(m.a, *p, tol=10, timeout=30)
        m.status()
        if _lib.dist(before, m.pos) < 5:
            # 用户 2026-11-30「全体过几个小时都没经验」：03:20–09:05 每分钟「无任务，全队去刷 X」，队长一步没动、没有任何日志。
            # 记下 goto 的返回、用时和队员是否被占用，方便定位
            _INF.log_every(m.a, "p642still", 120, f"[P642] 去刷怪点一段没走动：goto 返回 {_r642}，用时 {round(time.time() - _t0g, 1)} 秒，"
                                              f"队长 {[round(v) for v in m.pos[:3]]} → {[round(v) for v in p[:2]]}，"
                                              f"cancel={getattr(m.a, '_cancel', None)} lethal={getattr(m.a, '_lethal_route', None)}")
            return                      # 没动（被打断 / 卡住）：交回正常流程，不在这里空转
    return


def _follower_stuck(m, party, lp):
    """P68：潜行者 14:46–15:39 在暴风城外水里同一点「连续两段走不动」约 18 次，每次都从同一处按同一路线追队长。
    队员 10 分钟内在同一处（30 码内）卡 ≥3 次：
    1) 在水里：改用本地网格（namigator）直接规划去队长身边，不再走服务器给的同一条路线（每 5 分钟最多一次）；
    2) 还卡着、炉石点离队长 <400 码：自己读炉石（每小时最多一次）；
    3) 否则请队长下次出发前回头接（_stuck_pick，gather 时不论距离都先回头）。返回 True 表示这一轮已处理。"""
    now = time.time()
    me = m.pos
    lpos = (lp["x"], lp["y"], lp["z"])
    try:
        if _DOM_combat_hunting._p669_same_target(m, party, lpos, now):
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p669err", 300, f"[P669] 同目标失败处理出错：{repr(ex)[:100]}")
    hits = [s for s in _lib.STUCK if s[4] - 7200 > now - _CONST.STRANDED_WIN and _lib.dist(me, (s[2], s[3])) < 50]   # P715：30→50 码簇
    if len(hits) < _B.STRANDED_N:
        return False
    # P299：01:34–01:38 Linyeshtwo 在山脊 (-9330,850,133) 按服务器路线追队连续 5 次「走不动」，队长回头 365 码去接，
    # 锁定行程 34 分钟只前进 373 码。本地网格从同一处到队长 / Scout 点有下山的路（实测 (-9330,850,133)→Scout 点 426 码），
    # 所以不只在水里，陆地上同一处卡 ≥STRANDED_N 次也先用本地网格规划去队长身边（同样每 5 分钟最多一次，
    # nav_goto 自带悬崖 / 陡坡 / 危险圈 / 永久卡点检查），走通了就不用队长回头
    _swim = bool(m.st.get("swimming"))
    if now - getattr(m, "_swim_nav_t", 0) > 300:
        m._swim_nav_t = now
        if _swim:
            _lib.log(m.a, f"在水里 {[round(v) for v in me]} 10 分钟卡了 {len(hits)} 次，改用本地网格直接规划去队长身边")
        else:
            _lib.log(m.a, f"[P299] 陆地 {[round(v) for v in me]} 10 分钟卡了 {len(hits)} 次，改用本地网格直接规划去队长身边"
                     f"（离队长 {round(_lib.dist(me, lpos))} 码）")
        try:
            if _lib.nav_goto(m.a, *lpos, tol=8, timeout=90):
                _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
                return True
        except _lib.UnderAttack:
            return True
        except Exception:   # noqa: BLE001
            pass
    if party.home and _lib.dist(party.home, lpos) < 400 and now - getattr(m, "_solo_hearth_t", 0) > 3600:
        m._solo_hearth_t = now
        _lib.log(m.a, f"困在 {[round(v) for v in me]}（10 分钟卡了 {len(hits)} 次），炉石点离队长 "
                 f"{round(_lib.dist(party.home, lpos))} 码，自己读炉石回 {party.home_name}")
        r = m.a.call("use_item", item="Hearthstone")
        time.sleep(13)
        m.status()
        if _lib.dist(m.pos, party.home) < 60:
            _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
            return True
        _lib.log(m.a, f"炉石没回去：{str(r)[:80]}")
    sp = party.__dict__.setdefault("_stuck_pick", {})
    if now - sp.get(m.name, 0) > 900:
        _lib.log(m.a, f"困在 {[round(v) for v in me]}（10 分钟卡了 {len(hits)} 次），请队长下次出发前回头接")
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
        _lib.log(m.a, f"{f.name} 困在 {[round(fp['x']), round(fp['y'])]}，先回头接他再出发"
                 f"（离队长 {round(_lib.dist(m.pos, (fp['x'], fp['y'])))} 码）")
        try:
            _B.goto(m.a, fp["x"], fp["y"], fp["z"], tol=20, timeout=240)
        except Exception:   # noqa: BLE001
            pass
        m.status()
        return True
    return False


def _p729_hold_far_fly(m, party):
    """P729：hold 期间我活着、离队长 ≥1500 码且已等满 P558_MUTUAL_MAX 秒，不再原地睡，走追队飞行（只动自己，附近没飞行点则只记日志）。"""
    try:
        lp = party.leader.st.get("pos")
        if not lp or m.map != 0 or m.st.get("combat") or m.st.get("flying") or not m.st.get("pos"):
            m._p729_far_t = 0
            return False
        d = _lib.dist(m.pos, (lp["x"], lp["y"]))
        if d < 1500:
            m._p729_far_t = 0
            return False
        t0 = getattr(m, "_p729_far_t", 0) or time.time()
        m._p729_far_t = t0
        if time.time() - t0 < _B.P558_MUTUAL_MAX:
            return False
        if _DOM_common_helpers.chase_fly(m, party, lp, d):
            _INF.log_every(m.a, "p729fly", 60, f"[P729] hold 期间离队长 {round(d)} 码，已等 {round(time.time() - t0)} 秒，改走追队飞行")
            return True
        _INF.log_every(m.a, "p729flyno", 300, f"[P729] hold 期间离队长 {round(d)} 码已等 {round(time.time() - t0)} 秒，追队飞行用不了（附近无可用飞行点 / 冷却）")
        # P767：hold 满上限、追队飞行也没出口：炉石点比现在离队长近 ≥500 码就读炉石，否则写一行原因（原来静默等 30 分钟）
        _home = getattr(party, "home", None)
        if _home and _lib.dist(_home, (lp["x"], lp["y"])) < d - 500:
            if _DOM_common_helpers._p545_hearth(m, party, lp, d, force=True):
                _INF.log_every(m.a, "p767hearth", 120, f"[P767] hold 满 {round(time.time() - t0)} 秒无飞行出口，已读炉石回 {getattr(party, 'home_name', '')}")
                return True
        _INF.log_every(m.a, "p767nohearth", 300, f"[P767] 炉石点不比现在近（炉石点离队长 {round(_lib.dist(_home, (lp['x'], lp['y']))) if _home else -1} 码，"
                                            f"我离队长 {round(d)} 码）或炉石 30 分钟内用过 / 冷却，留在原地等队长回头接")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p729flyerr", 120, f"[P729] hold 期间追队飞行出错：{repr(ex)[:100]}")
    return False


def _p651_walk_selfsave(a, force=False, hp_lt=None):
    """P651：00:08:54 牧师撤退走路 17 秒 79%→12% 死亡，只放了一次盾，没有 Renew / 药水。撤退令（_retreat_goal / _no_attack_until）
    有效、走路中血 <P651_HP%、10 码内有攻击者：每 P651_EVERY_S 秒放一次瞬发自保，走路不停。
    牧师 Renew（身上没有时）→ Power Word: Shield（没有 Weakened Soul / 盾时）→ Healing Potion（120 秒一次，同 _p354_selfheal）；
    其它职业只用药水，不改 _p576_escape 的职业脱离表。由 lib.attacked 的包装（_p651_attacked）在走路轮询里调用。"""
    try:
        now = time.time()
        if now - getattr(a, "_p651_t", 0) < _B.P651_EVERY_S:
            return
        st = getattr(a, "_last_status", None) or {}
        hp = st.get("hp_pct")
        if hp is None or not (0 < hp < (hp_lt or _B.P651_HP)) or (st.get("life") or {}).get("state") != "alive":
            return
        _rg = getattr(a, "_retreat_goal", None)
        # P998：force=True 是水里上岸驱动（water.p998_selfsave）调用，没有撤退令也放自保
        if not force and not (now < getattr(a, "_no_attack_until", 0) or (_rg and now < _rg[0])):
            return
        if not any((x.get("distance") or 99) <= 10 for x in st.get("attacker_details") or []):
            return
        m = _B._lw_member(a)
        if m is None:
            return
        a._p651_t = now
        auras = {x.get("name") for x in (st.get("auras") or []) if isinstance(x, dict)}
        used = []
        if m.cls == "priest":
            sp = []
            if "Renew" not in auras:   # P701：只按 aura 判，去掉 _renew_t 12 秒计时（Renew 持续 15 秒，aura 不在就放）
                sp.append("Renew")
            if "Weakened Soul" not in auras and "Power Word: Shield" not in auras:
                sp.append("Power Word: Shield")
            n = T.try_cast(m, sp[:1]) or (T.try_cast(m, sp[1:]) if len(sp) > 1 else None)
            if n:
                used.append(n)
                if n == "Renew":
                    if not hasattr(m, "_renew_t"):
                        m._renew_t = {}
                    m._renew_t[m.name] = now
        if not used and m.cls in _CONST.P576_CLS and m.cls != "priest":
            # P971：法师 / 盗贼 / 圣骑撤退走路中血 <50% 被追，原先只列 Renew / 盾 / 药水，法师没药水就「没有可用」5 秒后死。
            # 先走 _p576_escape（法师 Frost Nova → Blink，盗贼 Vanish / 疾跑，圣骑圣盾）；hold_ok=False 不改走路行为，技能冷却中就照旧走
            try:
                _close = [x for x in st.get("attacker_details") or [] if (x.get("distance") or 99) <= 10 and x.get("pos")]
                if _DOM_survival_death_retreat._p576_escape(m, _close, hold_ok=False) == "used":
                    used.append("脱离技能（P576）")
                    _INF.log_every(a, "p971esc", 10, f"[P971] 撤退走路中 hp {round(hp)}% cls={m.cls}，先放脱离技能再走")
            except Exception as ex971:   # noqa: BLE001
                _INF.log_every(a, "p971err", 300, f"[P971] 撤退走路放脱离技能出错：{repr(ex971)[:80]}")
        if not used and now - getattr(m, "_potion_t", 0) >= 120:
            for i in m.bag_items().get("items", []):
                if "Healing Potion" in i["name"]:
                    m.a.call("use_item", item=i["id"])
                    m._potion_t = now
                    used.append(i["name"])
                    break
        if used:
            _lib.log(a, f"[P651] 撤退走路中 hp {round(hp)}% 被追，边走边放瞬发自保：{'、'.join(used)}")
        else:
            # P701：日志补 aura / 法力 / 药水数 / 距上次药水秒数，之后按数据再定
            try:
                _np = sum(int(i.get("count") or 1) for i in m.bag_items().get("items", []) if "Healing Potion" in i["name"])
            except Exception:   # noqa: BLE001
                _np = -1
            _cd = 120 - (now - getattr(m, "_potion_t", 0))      # P1016：药水 2 分钟共用冷却中要写明，别说成「没有」
            if _np > 0 and _cd > 0:
                _INF.log_every(a, "p1016cd", 20, f"[P1016] {m.name} hp {round(hp)}% 包里有 {_np} 瓶药水但冷却中（还剩 {round(_cd)} 秒，上次喝在 {round(now - m._potion_t)} 秒前）")
            _INF.log_every(a, "p651no", 20, f"[P651] 撤退走路中 hp {round(hp)}% 被追，没有可用的 Renew / 盾 / 药水"
                      f"（[P701] cls={m.cls} Renew={'Renew' in auras} WS={'Weakened Soul' in auras} PWS={'Power Word: Shield' in auras} "
                      f"mana={(st.get('power') or {}).get('pct')} 药水={_np} 距上次药水={round(now - getattr(m, '_potion_t', 0))}s）")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(a, "p651err", 300, f"[P651] 撤退自保出错：{repr(ex)[:80]}")


def _p592_travel_selfsave(m, party, near_att):
    """P592：赶路被攻击后 brain 战斗分支一律 m.defend()，没有撤退令时不走任何自保（Linyeshfive 01:15 血 47%→0、Linyeshfour 约 15 次）。
    自己落单（离队长 >P592_LEADER_FAR 码 / 队长不在场 / 有队友倒地）且（hp<70% 或 ≥2 只怪贴身）时：
    先 _p576_escape 放职业脱离技能（法师新星 / 闪现、牧师尖啸 + 盾、盗贼消失 / 疾跑），hp<60% 再 _p354_selfheal 盾 / 药水，
    然后往队长（队长不在场则背离攻击者）撤，走路途中不因被打停下（_p533_goal）。120 秒内最多 3 次，之后恢复正常战斗。"""
    if party is None or not near_att:
        return False
    try:      # P963：副本里队长不在本图时，往队长（主世界坐标）撤没有意义；P960 冲入口途中（离入口 ≤P960_DASH_FAR）被零星怪打也不背离入口撤
        if _DOM_party_regroup._p966_in_dungeon(m) or _DOM_party_regroup._p963_alone_inside(m, party):      # P966 B
            _INF.log_every(m.a, "p963p592", 60, "[P963] 在副本里且队长不在本图，P592 不往队长（主世界坐标）撤，原地还手")
            return False
        _ep963 = _DOM_questing_quests._p960_dash_ep(party)
        if _ep963 and m.map == 0 and _lib.dist(m.pos, _ep963) <= _B.P960_DASH_FAR:
            _INF.log_every(m.a, "p963g", 30, f"[P963] 冲入口途中（离入口 {round(_lib.dist(m.pos, _ep963))} 码），P592 不背离入口撤")
            return False
    except Exception as _e963:   # noqa: BLE001
        _INF.log_every(m.a, "p963p592e", 300, f"[P963] P592 判断出错：{repr(_e963)[:80]}")
    if _DOM_party_regroup._p776_holding(m, party):      # P776：P623 / P703 / P738 刚决定原地打，这里不再写撤退令
        _INF.log_every(m.a, "p776p592", 20, "[P776] 刚决定原地打，P592 不再往队长撤")
        return False
    try:
        if m is party.leader and not any(x is not m and (x.st.get("life") or {}).get("state") not in (None, "alive") for x in party.members):
            return False
        hp = (m.st or {}).get("hp_pct") or 100
        close = [x for x in near_att if (x.get("distance") or 99) <= 15]
        if not (hp < 70 or len(close) >= 2):
            return False
        lp = party.leader.st.get("pos") if party.leader is not m else None
        lalive = bool(lp) and (party.leader.st.get("life") or {}).get("state") == "alive"
        ld = _lib.dist(m.pos, (lp["x"], lp["y"])) if lalive else 9999
        mate_down = any(x is not m and (x.st.get("life") or {}).get("state") not in (None, "alive") for x in party.members)
        if ld <= _B.P592_LEADER_FAR and not mate_down:
            return False
        if ld <= 80 and _p592_helper_near(m, party):
            return False                       # 队长 / 治疗就在身边：正常打
        if _DOM_survival_death_retreat._p738_weak_att(m, party, near_att):   # P738：低级怪 ≤2 只追打，不往 900 码外的队长背身撤
            return False
        now = time.time()
        n = [t for t in getattr(m, "_p592_t", []) if now - t < 120]
        if len(n) >= 3:
            return False
        m._p592_t = n + [now]
        used = _DOM_survival_death_retreat._p576_escape(m, close or near_att, hold_ok=False, party=party)
        if hp < 60:
            _DOM_survival_death_retreat._p354_selfheal(m, hp)
        _INF.log_every(m.a, "p592", 20, f"[P592] 赶路被 {len(near_att)} 只怪打（hp {round(hp)}%，离队长 {round(ld) if lalive else '?'} 码"
                                   f"{'，有队友倒地' if mate_down else ''}），{'已放脱离技能，' if used == 'used' else ''}不硬打，"
                                   f"{'往队长方向撤' if lalive else '背离攻击者撤'}")
        if lalive and ld > 40:
            if getattr(m, "_following", False):
                m.a.call("stop_follow")
                m._following = False
            m.a._no_attack_until = now + 30
            _DOM_combat_hunting._p533_goal(m.a, lp["x"], lp["y"])
            try:
                _B.goto(m.a, lp["x"], lp["y"], lp["z"], tol=15, timeout=30, max_legs=4)
            except Exception:   # noqa: BLE001
                pass
            return True
        return _DOM_survival_death_retreat._p357_back_off(m, party, near_att, (0, m.pos[0], m.pos[1]))
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p592err", 300, f"[P592] 自保出错：{repr(ex)[:80]}")
        return False


def _p936_follow_flight(m, party, lp):
    """P936（用户 2026-12-01「其他角色已经起飞，就不要走路追，你自己也要起飞」）：
    全队飞行时 P730 把离起飞点远 / 复活虚弱的人剔出名单、交给 chase_fly，但 chase_fly 起点上限 900 / 1500 码、
    终点按队长当前坐标挑，04:28 队长飞走后 3 人离最近飞行点 990–1001 码只能步行追 1741 码。
    这里：最近一趟全队飞行（_last_fly）P936_WINDOW_S 内、有队友飞上了而我没飞上、我还离队长 >P936_MIN_D 码，
    就把终点定在那趟的落地点、起点放宽到 P936_START_MAX，调 chase_fly 自己飞。每趟飞行只试一次。返回 True 表示动过身。"""
    try:
        if party is None or not lp or m.map != 0 or m.st.get("flying") or m.st.get("combat"):
            return False
        if (m.st.get("life") or {}).get("state", "alive") != "alive":
            return False
        lf = getattr(party, "_last_fly", None)
        if not lf or time.time() - lf[2] > _B.P936_WINDOW_S or getattr(m, "_p936_tried", None) == lf[2]:
            return False
        flew = getattr(party, "_last_fly_ok", None) or set()
        if m.name in flew or not any(n != m.name for n in flew):
            return False
        d = _lib.dist(m.pos, (lp["x"], lp["y"]))
        if d <= _B.P936_MIN_D:
            return False
        m._p936_tried = lf[2]
        m._chase_fly_at = 0
        m._p936_dest = lf[1]
        try:
            r = _DOM_common_helpers.chase_fly(m, party, lp, d)
        finally:
            m._p936_dest = None
        _lib.log(m.a, f"[P936] 队友 {', '.join(sorted(flew))} 已从 {lf[0]} 飞往 {lf[1]}，我没飞上（离队长 {round(d)} 码），"
                 f"不走路追，自己飞：{'已动身 / 起飞' if r else '飞不成，按原追队逻辑'}")
        return r
    except Exception as ex:   # noqa: BLE001
        m._p936_dest = None
        _INF.log_every(m.a, "p936err", 300, f"[P936] 跟飞出错：{repr(ex)[:80]}")
        return False


def _p654_fp_walk_risky(m, party, d):
    """P654：灵魂医者复活后（虚弱中）、离队长 >1500 码，走去最近的已开飞行点（>300 码）的路线含高级刷新点时返回 True。
    01:00 复活后先步行 734 码去飞行点，绕到 Skeletal Horror 17 码处，38 秒后死；第一次复活 P545 要求 ≥2 次死亡所以不读炉石。"""
    try:
        if _DOM_common_helpers.res_sick_left(m) <= 0 or d <= 1500 or m.map != 0:
            return False
        known = party.fp_known.get(m.name, set())
        fms = [x for x in _B._FMS if x.get("map") == m.map and x["npc"] in known and x["npc"] in party.fp_node]
        if not fms:
            return False
        a = min(fms, key=lambda x: _lib.dist(m.pos, (x["x"], x["y"])))
        _da = _lib.dist(m.pos, (a["x"], a["y"]))
        if _da <= 300:
            return False
        _hi = _p654_route_high(m, (a["x"], a["y"], a.get("z", 0)))
        if _hi:
            _INF.log_every(m.a, "p654fp", 120, f"[P654] 复活虚弱中、离队长 {round(d)} 码，去飞行点 {a['npc']}（{round(_da)} 码）的路线经过 "
                                          f"{len(_hi)} 个高级刷新点，不步行去，改读炉石")
        return bool(_hi)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p654err", 300, f"[P654] 飞行点路线检查出错：{repr(ex)[:80]}")
        return False


def _p734_close_in(ag, ent, tag, max_s=150, leader=None):
    """P734：找到飞行管理员后核对距离再 flight_map。离它 >8 码就继续 goto(tol=3, timeout=30)，最多 4 次或累计 150 秒；
    被打 / 死亡交回战斗。返回 True=已走到 8 码内；False=走不到（调用方按「找不到」处理，不要发 flight_map）。"""
    try:
        _t_end = time.time() + max_s    # P735：掉队飞行传 max_s=45，把队长线程被占的总时间压住
        _tgt = tuple(ent["pos"])
        _cur = _lib.pos(ag)
        _n = 0
        while _lib.dist(_cur, _tgt[:2]) > P734_FM_NEAR and _n < 4 and time.time() < _t_end:
            _n += 1
            if leader is not None:    # P735：在队长线程里走近前后给队长写日志，避免 P680 报「日志停了」
                _lib.log(leader.a, f"[P735] {tag} 第 {_n} 次走近飞行管理员，离 {round(_lib.dist(_cur, _tgt[:2]))} 码")
            _B.goto(ag, *_tgt, tol=3, timeout=max(5, min(30, _t_end - time.time())))
            _cur = _lib.pos(ag)
            _st = getattr(ag, "_last_status", None) or {}
            if _st.get("combat") or (_st.get("life") or {}).get("state", "alive") != "alive":
                break
        _dd = _lib.dist(_cur, _tgt[:2])
        if _dd > P734_FM_NEAR:
            _INF.log_every(ag, "p734close", 60, f"[P734] {tag} 走了 {_n} 次仍离飞行管理员 {ent.get('name')} {round(_dd)} 码（>{P734_FM_NEAR}），不发 flight_map")
            return False
        if _n:
            _INF.log_every(ag, "p734ok", 60, f"[P734] {tag} 走近 {_n} 次，离飞行管理员 {ent.get('name')} {round(_dd)} 码，发 flight_map")
        return True
    except Exception as e:   # noqa: BLE001
        _INF.log_every(ag, "p734err", 60, f"[P734] {tag} 走近飞行管理员出错 {e!r}，按原流程继续")
        return True


def _chase_fly_rest(m, party, lp, d, known, now):
    """chase_fly 的飞行部分（P545 拆出读炉石后剩下的原逻辑）。"""
    fms = [x for x in _B._FMS if x.get("map") == m.map and x["npc"] in known and x["npc"] in party.fp_node]
    lpp = (lp["x"], lp["y"])
    ends = [b for b in fms if _lib.dist(lpp, (b["x"], b["y"])) <= _B.FP_NEAR_DEST and _lib.dist(m.pos, (b["x"], b["y"])) >= 300]
    # P320：11:27–11:32 三人飞到 Felicia Maline（Darkshire，25–28 级区），落地就触发高等级区守卫、只能炉石回去。
    # 落点 150 码内有比自己高 ≥8 级的怪就不当终点
    _lvl = getattr(m, "level", 1) or 1
    _bad = [b for b in ends if _danger0.area_high_level(m.map, (b["x"], b["y"], b.get("z", 0)), _lvl) is not None]
    if _bad:
        _INF.log_every(m.a, "chasefly_hi", 300, f"[P320] 追队飞行不飞 {', '.join(b['npc'] for b in _bad)}：落点附近有比我（{_lvl} 级）高 "
                                           f"{_danger0.LETHAL_GAP} 级以上的怪")
        ends = [b for b in ends if b not in _bad]
    _p936d = getattr(m, "_p936_dest", None)
    if _p936d:      # P936：队友已飞去 _p936d，终点就定在那里（自己开过才行），不按队长当前坐标挑
        _e936 = [b for b in fms if b["npc"] == _p936d and _lib.dist(m.pos, (b["x"], b["y"])) >= 300]
        if _e936:
            ends = _e936
    # P283：起点上限由 STRAGGLER_FP_WALK(600) 改成 FP_NEAR_START(900)——Elwynn 灵魂医者离 Dungar Longdrink 约 600 码，卡在边界上
    starts = [a for a in fms if _lib.dist(m.pos, (a["x"], a["y"])) <= _B.FP_NEAR_START]
    try:     # P782：落单者（队长不回头接）起点上限放宽到 P782_START_D；超出 FP_NEAR_START 的起点要求去那里的路线不经密集点 / 死亡簇
        _ext = getattr(m, "_p782_start", 0)
        if _ext:
            starts += [a for a in fms if _B.FP_NEAR_START < _lib.dist(m.pos, (a["x"], a["y"])) <= _ext
                       and not _DOM_party_regroup._line_dense(m, party, m.pos, (a["x"], a["y"], a.get("z", 0)))]
    except Exception as ex782:   # noqa: BLE001
        _INF.log_every(m.a, "p782startx", 300, f"[P782] 放宽起点出错：{repr(ex782)[:80]}")
    if _p936d:      # P936：队友已起飞时起点放宽到 P936_START_MAX（路线不经密集点 / 死亡簇），不按 900 / 1500 码上限改走路
        try:
            starts += [a for a in fms if a not in starts and a["npc"] != _p936d
                       and _lib.dist(m.pos, (a["x"], a["y"])) <= _B.P936_START_MAX
                       and not _DOM_party_regroup._line_dense(m, party, m.pos, (a["x"], a["y"], a.get("z", 0)))]
        except Exception as ex936s:   # noqa: BLE001
            _INF.log_every(m.a, "p936startx", 300, f"[P936] 放宽起点出错：{repr(ex936s)[:80]}")
    try:     # P827：走近起点失败（离它 >60 码 / 路线悬崖 / goto 停滞）的飞行点 20 分钟内不再当起点，改走后面的炉石 / 步行追队
        _bad827 = getattr(m, "_p827_bad_start", {})
        _skip827 = [a for a in starts if _bad827.get(a["npc"], 0) > now]
        if _skip827:
            starts = [a for a in starts if a not in _skip827]
            _INF.log_every(m.a, "p827skip", 300, f"[P827] 追队飞行不选 {', '.join(a['npc'] for a in _skip827)}（走不到，20 分钟内不再试），"
                                            f"剩余起点 {len(starts)} 个，没有就改炉石 / 步行追队")
    except Exception as ex827:   # noqa: BLE001
        _INF.log_every(m.a, "p827err", 300, f"[P827] 起点过滤出错：{repr(ex827)[:80]}")
    _nearest = min((_lib.dist(m.pos, (x["x"], x["y"])) for x in fms), default=-1)
    if not ends and starts:
        # P767：队长去开新飞行点时，他附近 FP_NEAR_DEST 内必然没有已开点，终点候选恒为 0、落单者飞不了也不等人。
        # 放宽：取离队长最近的已开点（≤3500 码、比现在近 ≥500 码、落点无高 8 级以上的怪）
        try:
            _c767 = []
            for _b in fms:
                _bp = (_b["x"], _b["y"])
                _dl = _lib.dist(lpp, _bp)
                if _dl > _CONST.P767_RELAX_D or _dl > d - 500 or _lib.dist(m.pos, _bp) < 300:
                    continue
                if _danger0.area_high_level(m.map, (_b["x"], _b["y"], _b.get("z", 0)), _lvl) is not None:
                    continue
                _c767.append((_dl, _b))
            if _c767:
                _dl, _b = min(_c767, key=lambda t: t[0])
                ends = [_b]
                _INF.log_every(m.a, "p767relax", 120, f"[P767] 队长附近没有已开点，改飞 {_b['npc']}（剩 {round(_dl)} 码，现在 {round(d)} 码）")
            elif not _c767 and fms:     # P767：候选为空也写原因（已开点没有比现在离队长更近 ≥500 码的）
                _nl = min(_lib.dist(lpp, (_b["x"], _b["y"])) for _b in fms)
                _INF.log_every(m.a, "p767empty", 300, f"[P767] 放宽后仍无终点：已开点里离队长最近 {round(_nl)} 码（现在我离队长 {round(d)} 码），"
                                                 f"没有比现在近 ≥500 码、≤{_CONST.P767_RELAX_D} 码且落点安全的，交给队长回头接 / 炉石")
        except Exception as ex767:   # noqa: BLE001
            _INF.log_every(m.a, "p767err", 300, f"[P767] 放宽终点出错：{repr(ex767)[:100]}")
    if not ends or not starts:
        _INF.log_every(m.a, "chasefly_skip", 120, f"[追队飞行] 不飞：已开飞行点 {len(fms)} 个，起点候选 {len(starts)}（最近 {round(_nearest)} 码，"
                                              f"上限 {max(_B.FP_NEAR_START, getattr(m, '_p782_start', 0))}），终点候选 {len(ends)}（队长附近 {_B.FP_NEAR_DEST} 码内）")
        return False
    a = min(starts, key=lambda x: _lib.dist(m.pos, (x["x"], x["y"])))
    b = min((x for x in ends if x is not a), key=lambda x: _lib.dist(lpp, (x["x"], x["y"])), default=None)
    _p958rr = False
    if b is not None:      # P958：a 直飞不到 b 时改飞中转点（落地后下一轮再追），不再发 flight_map 才发现「不能直飞」
        _b0958 = b
        b = _p958_reroute(m, party, fms, a, b, "追队飞行")
        _p958rr = b is not None and b is not _b0958
        if b is None:
            return False
    _p788_fly = False
    try:     # P788：队长还在飞行中时 lp 是起飞前 / 飞行途中的旧坐标，「比现在近 ≥300 码」会误判不飞（10:08 a3 终点 1136 > 985，改步行卡在铁炉堡山体）。
        # 队长在飞：只要终点就是离队长（旧坐标）最近的已开点、离自己 ≥300 码，就按队长落地处飞，不比较距离
        _ldr788 = getattr(party, "leader", None)
        if b is not None and _lib.dist(lpp, (b["x"], b["y"])) >= d - 300 and _ldr788 is not None and _ldr788 is not m \
                and _ldr788.st.get("flying") and _lib.dist(m.pos, (b["x"], b["y"])) >= 300:
            _p788_fly = True
            _INF.log_every(m.a, "p788fly", 120, f"[P788] 队长还在飞行中（旧坐标离 {b['npc']} {round(_lib.dist(lpp, (b['x'], b['y'])))} 码，我离队长 {round(d)} 码），"
                                           f"不按旧坐标比距离，照飞 {b['npc']}")
    except Exception as ex788:   # noqa: BLE001
        _INF.log_every(m.a, "p788err", 300, f"[P788] 队长飞行中判断出错：{repr(ex788)[:80]}")
    if _p936d and b is not None and b["npc"] == _p936d:
        _p788_fly = True     # P936：队友就飞在去 b 的路上，不按队长当前坐标比「近 300 码」
    if b is None or (_lib.dist(lpp, (b["x"], b["y"])) >= d - 300 and not _p788_fly and not _p958rr):      # P958：中转点不要求比现在离队长近
        _INF.log_every(m.a, "chasefly_skip", 120, f"[追队飞行] 不飞：终点 {b['npc'] if b else None} 离队长 "
                                              f"{round(_lib.dist(lpp, (b['x'], b['y']))) if b else -1} 码，没比现在（{round(d)} 码）近 300 码以上")
        return False
    try:      # P619：队长刚「没起飞」还停在 b 这个飞行点，追队飞行不飞过去（13:25–14:00 已落地的人被叫回暴风城，25 分钟互相追）
        _ls = party.__dict__.get("_p619_leader_stuck")
        if _ls and b["npc"] == _ls[0] and now - _ls[1] < P619_TRIED_S:
            _INF.log_every(m.a, "p619chase", 300, f"[P619] 队长 {round(now - _ls[1])} 秒前在 {b['npc']} 没起飞，追队飞行不飞过去，原地等队长")
            return False
    except Exception:   # noqa: BLE001
        pass
    m._chase_fly_at = now
    _lib.log(m.a, f"[追队飞行] 离队长 {round(d)} 码，从 {a['npc']}（离自己 {round(_lib.dist(m.pos, (a['x'], a['y'])))} 码）"
             f"飞 {b['npc']}（离队长 {round(_lib.dist(lpp, (b['x'], b['y'])))} 码），不步行追")
    if getattr(m, "_following", True):
        m.a.call("stop_follow")
        m._following = False

    def _fm():
        # P374：19:37 Linyeshfive 离 Dungar Longdrink 40 码却「找不到」——斯托姆威德单位多，limit=40 会把它截掉。
        # 改成 limit=150，按名字优先、再按离自己的距离排序；找不到时 _fm_names 记下前 10 个单位名，方便核对
        _es = m.look(limit=150)
        _es = sorted(_es, key=lambda e: (e.get("name") != a["npc"], _lib.dist(m.pos, tuple(e["pos"][:2])) if e.get("pos") else 1e9))
        m._fm_names = [str(e.get("name")) for e in _es[:10]]
        return next((e for e in _es if e.get("name") == a["npc"]
                     or "flightmaster" in (e.get("roles") or [])), None)
    ent = _fm()
    if not ent:
        # P288：00:19:07 Linyeshfive 要走 787 码去 Dungar Longdrink，原来只给 90 秒的一次 goto，走不到就「找不到飞行管理员」，
        # 还锁 10 分钟不再试。改成每段 ≤60 秒、累计 ≤300 秒循环走近到 40 码内；被打 / 死亡就交回战斗；
        # 走近失败只锁 60 秒（CHASE_FLY_RETRY 之内），真正起飞后才保持 10 分钟锁
        _t_walk = time.time() + 300
        _cur = m.pos
        _p756_n = _p756_stall = 0
        _p756_locked = False
        while time.time() < _t_walk:
            if _lib.dist(_cur, (a["x"], a["y"])) <= 40:
                break
            _p756_t0, _p756_p0 = time.time(), _cur
            _B.goto(m.a, a["x"], a["y"], a["z"], tol=4, timeout=60)
            _cur = _lib.pos(m.a)
            # P756：goto <3 秒返回且位置移动 <10 码（路线被危险圈挡 / 路径失败）连续 2 次就不再空转，直接走「找不到」分支并锁满 CHASE_FLY_RETRY
            try:
                _p756_n += 1
                if time.time() - _p756_t0 < 3 and _lib.dist(_p756_p0, _cur) < 10:
                    _p756_stall += 1
                else:
                    _p756_stall = 0
                if _p756_stall >= 2:
                    _p756_locked = True
                    _INF.log_every(m.a, "p756", 60, f"[P756] 走近 {a['npc']} 的 goto 连续 {_p756_stall} 次 <3 秒返回且没动（共 {_p756_n} 次，"
                                               f"位置 {[round(_cur[0]), round(_cur[1])]}，离它 {round(_lib.dist(_cur, (a['x'], a['y'])))} 码），放弃走近")
                    break
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p756err", 300, f"[P756] 走近停滞检查出错：{repr(ex)[:80]}")
            _st = getattr(m.a, "_last_status", None) or {}
            if _st.get("combat") or (_st.get("life") or {}).get("state", "alive") != "alive":
                break
            ent = _fm()
            if ent:
                break
        ent = ent or _fm()
    if not ent:
        # P374：连续 2 次找不到就锁满 CHASE_FLY_RETRY（10 分钟），交给炉石/掉队逻辑，不再每 60 秒原地重试
        _far827 = _lib.dist(_cur, (a["x"], a["y"]))
        try:     # P827：离它 >60 码是「走不到」不是「它不在」：不累计「第 N 次」，起点记 20 分钟坏点（22:01–22:18 同一个 Thorgrum 选了 5 次）
            if _far827 > 60 or _p756_locked:
                if not hasattr(m, "_p827_bad_start"):
                    m._p827_bad_start = {}
                m._p827_bad_start[a["npc"]] = time.time() + 1200
                _INF.log_every(m.a, "p827bad", 120, f"[P827] 走不到起点 {a['npc']}（离它 {round(_far827)} 码），记 20 分钟坏点，改炉石 / 步行追队")
        except Exception as ex827:   # noqa: BLE001
            _INF.log_every(m.a, "p827err", 300, f"[P827] 记坏点出错：{repr(ex827)[:80]}")
        _miss = getattr(m, "_chase_fly_miss", 0) + (1 if _far827 <= 60 else 0)
        m._chase_fly_miss = _miss
        m._chase_fly_at = time.time() if (_miss >= 2 or _p756_locked or _far827 > 60) else time.time() - _B.CHASE_FLY_RETRY + 60   # P756：走近停滞直接锁满；P827：走不到也锁满
        _lib.log(m.a, f"[追队飞行] 身边找不到飞行管理员 {a['npc']}（离它 {round(_lib.dist(_cur, (a['x'], a['y'])))} 码，"
                 f"第 {_miss} 次；附近单位 {getattr(m, '_fm_names', [])}），"
                 f"{'10 分钟后再试，改走炉石/步行' if (_miss >= 2 or _p756_locked or _far827 > 60) else '60 秒后再试'}")
        return True
    if not _p734_close_in(m.a, ent, "追队飞行"):
        # P734：走不到交互距离按「找不到」处理，锁 60 秒，不发 flight_map
        m._chase_fly_at = time.time() - _B.CHASE_FLY_RETRY + 60
        return True
    m._chase_fly_miss = 0
    node = party.fp_node[b["npc"]]
    r = m.a.call("flight_map", target=ent["id"])
    _, dests = _fp_nodes(r)
    _p786_note_dests(party, a["npc"], r)   # P786
    if not any(x.get("id") == node for x in dests):
        _lib.log(m.a, f"[追队飞行] {a['npc']} 不能直飞 {b['npc']}，原文: {str(r)[:160]}")
        _p739_flight_fail(m, r)   # P739：飞行管理员交互失败后探测是否卡在骑乘状态
        return True
    r = m.a.call("fly", target=ent["id"], destination=node)
    if isinstance(r, dict) and r.get("error"):
        _lib.log(m.a, f"[追队飞行] 起飞失败: {str(r.get('error'))[:80]}")
        _p739_flight_fail(m, r)   # P739
        return True
    t_end = time.time() + 600
    while time.time() < t_end:
        time.sleep(5)
        if not (m.status() or {}).get("flying"):
            break
    _lib.log(m.a, f"[追队飞行] 已落地 {b['npc']}")
    try:      # P762：落地后队长还在 >150 码外、路线下水（湖框内 z<水面）：不步行追，留在落地点等队长来接（P754 ③）
        m.status()
        _lp762 = party.leader.pos if getattr(party, "leader", None) is not None else None
        if _lp762 and _lib.dist(m.pos, _lp762[:2]) > _B.P762_FAR_D:
            _hz762 = _DOM_common_helpers._route_hazard(m, tuple(_lp762[:3]), ignore_camps=True)
            if _hz762 and "湖框" in _hz762:
                m._p762_hold = (tuple(m.pos[:3]), time.time())
                _lib.log(m.a, f"[P762] 落地 {b['npc']} 后离队长 {round(_lib.dist(m.pos, _lp762[:2]))} 码（队长 {[round(_lp762[0]), round(_lp762[1])]}），"
                         f"路线下水（{_hz762}），不步行追，在落地点 {_CONST.P762_HOLD_R} 码内等队长来接（最多 {_CONST.P762_HOLD_S} 秒）")
    except Exception as ex762:   # noqa: BLE001
        _INF.log_every(m.a, "p762err", 300, f"[P762] 落地后判断路线出错：{repr(ex762)[:100]}")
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
    fms = [x for x in _B._FMS if x.get("map") == m.map and x["npc"] in known and x["npc"] in party.fp_node]
    ends = [b for b in fms if _lib.dist(m.pos, (b["x"], b["y"])) <= _B.FP_NEAR_DEST
            and _lib.dist(m.pos, (b["x"], b["y"])) < d - 300]
    if not ends:
        return False
    b = min(ends, key=lambda x: _lib.dist(m.pos, (x["x"], x["y"])))
    starts = sorted((a for a in fms if a is not b), key=lambda a: _lib.dist(fp, (a["x"], a["y"])))
    if not starts:
        return False
    a = starts[0]
    da = _lib.dist(fp, (a["x"], a["y"]))
    if da > STRAGGLER_FP_R:
        # 炉石能用就交给下面的炉石逻辑；冷却中、原地 5 分钟以上、飞行点不远：先走过去
        hearth_ready = now - getattr(f, "_solo_hearth_at", 0) >= \
            (_CONST.HEARTH_CD if getattr(f, "_solo_hearth_ok", False) else _B.STRAGGLER_RETRY_S)
        if hearth_ready or da > _B.STRAGGLER_FP_WALK or still < _CONST.STRAGGLER_STILL_S:
            return False
        f._straggler_fly_at = now - STRAGGLER_FLY_RETRY + 120     # 走过去后 2 分钟再判断能不能飞
        _lib.log(m.a, f"[掉队飞行] {f.name} 炉石冷却中，先走 {round(da)} 码到他开过的飞行点 {a['npc']}")
        got = party.grab_followers()
        try:
            party._unfollow_all()
            _lib.log(m.a, f"[P735] 等 {f.name} 走到飞行点 {a['npc']}（最多 90 秒）")   # P735：原 150 秒无日志
            _B.goto(f.a, a["x"], a["y"], a["z"], tol=6, timeout=90)
            _lib.log(m.a, f"[P735] {f.name} 走向飞行点段结束")
        finally:
            party.release(got)
        return True
    f._straggler_fly_at = now
    b = _p958_reroute(m, party, fms, a, b, "掉队飞行")      # P958：直飞不到 b 就改飞中转点；都不行本次不飞
    if b is None:
        return False
    node = party.fp_node[b["npc"]]
    _lib.log(m.a, f"[掉队飞行] {f.name} 从 {a['npc']} 飞 {b['npc']}（离队长 {round(d)} 码，"
             f"落地后离队长 {round(_lib.dist(m.pos, (b['x'], b['y'])))} 码）")
    got = party.grab_followers()
    try:
        party._unfollow_all()
        ent = next((e for e in f.look(limit=40) if e.get("name") == a["npc"]
                    or "flightmaster" in (e.get("roles") or [])), None)
        if not ent:
            # P735：这段在队长线程里同步走，原 timeout=60 + 后面 150 秒走近，a1 曾 182 秒无日志；
            # 现在前后写日志、总时限压到 ≤90 秒（45 + 走近 45）
            _lib.log(m.a, f"[P735] 等 {f.name} 走到飞行管理员 {a['npc']}（最多 45 秒）")
            _B.goto(f.a, a["x"], a["y"], a["z"], tol=4, timeout=45)
            _lib.log(m.a, f"[P735] {f.name} 走近飞行管理员段结束")
            ent = next((e for e in f.look(limit=40) if e.get("name") == a["npc"]
                        or "flightmaster" in (e.get("roles") or [])), None)
        if not ent:
            _lib.log(f.a, f"[掉队飞行] 身边找不到飞行管理员 {a['npc']}")
            return False
        if not _p734_close_in(f.a, ent, "掉队飞行", max_s=45, leader=m):    # P735 限时+日志；P734：同追队飞行，走到 8 码内才发 flight_map
            return False
        r = f.a.call("flight_map", target=ent["id"])
        _, dests = _fp_nodes(r)
        _p786_note_dests(party, a["npc"], r)   # P786
        if not any(x.get("id") == node for x in dests):
            _lib.log(f.a, f"[掉队飞行] {a['npc']} 不能直飞 {b['npc']}，原文: {str(r)[:160]}")
            _p739_flight_fail(f, r)   # P739
            return False
        r = f.a.call("fly", target=ent["id"], destination=node)
        if isinstance(r, dict) and r.get("error"):
            _lib.log(f.a, f"[掉队飞行] 起飞失败: {str(r.get('error'))[:80]}")
            _p739_flight_fail(f, r)   # P739
            return False
        # P735：队长线程同步等落地最长 600 秒，期间队长 tick 停转（20:29→20:34 队长 4 分 17 秒无日志）。
        # 上限改成按飞行直线距离估的时长 + 60 秒（约 10 码/秒），队长被打就提前返回，等待期间每 30 秒给队长写一条日志
        try:
            _est = min(600, _lib.dist((a["x"], a["y"]), (b["x"], b["y"])) / 10 + 60)
        except Exception:
            _est = 600
        t_beg = time.time()
        t_end = t_beg + _est
        while time.time() < t_end:
            time.sleep(5)
            if not (f.status() or {}).get("flying"):
                break
            try:
                _INF.log_every(m.a, "p735wait", 30, f"[P735] 等 {f.name} 飞 {b['npc']} 落地，已等 "
                                                f"{round(time.time() - t_beg)}/{round(_est)} 秒")
                if m.st.get("combat"):
                    _lib.log(m.a, f"[P735] 队长被打，不再等 {f.name} 落地（已等 {round(time.time() - t_beg)} 秒）")
                    break
            except Exception as e:
                _lib.log(m.a, f"[P735] 等落地检查出错 {e}")
        q = (f.status() or {}).get("pos") or {}
        f._still_pos = None
        _lib.log(f.a, f"[掉队飞行] 已落地 {b['npc']}，离队长 "
                 f"{round(_lib.dist((q.get('x', 0), q.get('y', 0)), m.pos)) if q else '?'} 码")
    finally:
        party.release(got)
    return True


def straggler_hearth(m, party, f, fp):
    """P109 第 3 条：法师 14:41 起卡在铁炉堡门外 (-5046,-837)，离队长 1600 码，P108 让队长走过去接，路上被打死。
    掉队的人卡在已知卡点（或 30 分钟内在他脚下 15 码记过「连续两段走不动」），炉石点比他现在离队长近 ≥300 码，
    炉石冷却好了：让他自己炉石回据点，队长不过去。返回 True 表示已经炉石。"""
    now = time.time()
    d = _lib.dist(m.pos, fp)
    if d <= _CONST.STRAGGLER_HEARTH_D or not party.home or f.st.get("combat"):
        f._still_pos = None
        return False
    # P113：记录掉队的人原地不动多久（15:01:47 起法师在铁炉堡里 13 分钟没动，卡点列表里没有那里）
    sp = getattr(f, "_still_pos", None)
    if not sp or _lib.dist(sp, fp) > 15:
        f._still_pos, f._still_since = fp, now
    still = now - getattr(f, "_still_since", now)
    if straggler_fly(m, party, f, fp, d, still):   # P116：站在已开的飞行点旁边就直接飞回队长那边
        return True
    # P113：只有确认回到炉石点（_solo_hearth_ok）才按 1 小时冷却算。旧版代码读条被打断也记了 1 小时，
    # 热更新保留了这个值，这里一并按失败处理：2 分钟后重试
    solo_cd = _CONST.HEARTH_CD if getattr(f, "_solo_hearth_ok", False) else _B.STRAGGLER_RETRY_S
    if getattr(f, "_solo_hearth_ok", False) == "home" and _lib.dist(fp, party.home) > _CONST.STRAGGLER_HEARTH_D:
        # 15:27:31 法师炉石已回到 Thelsamar，15:27:47 游戏服务器重启没存档，重进后回到了铁炉堡。
        # 回到过炉石点、现在又在 1000 码外：10 分钟后再试一次，游戏真在冷却会回 cooldown，再按 1 小时算
        solo_cd = 600
    if now - getattr(f, "_solo_hearth_at", 0) < solo_cd:
        return False
    if now - (getattr(party, "hearth_at", 0) or 0) < _CONST.HEARTH_CD and _lib.dist(fp, party.home) < 200:
        return False                             # 全队炉石过、他也确实在炉石点附近：炉石真在冷却
    if _lib.dist(party.home, m.pos) > d - 300:
        return False
    choke = any(_lib.dist(fp, c) <= 150 for c in STRAGGLER_CHOKES)
    if not choke and still >= _CONST.STRAGGLER_STILL_S:
        choke = True
        _INF.log_every(m.a, f"still:{f.name}", 300, f"[掉队] {f.name} 在 {[round(v) for v in fp[:2]]} 原地 "
                  f"{round(still / 60)} 分钟没动，按卡住处理")
    if not choke:
        try:
            choke = any(_lib.dist((sx, sy), fp) <= 15 and until - 7200 >= now - 1800
                        for _tx, _ty, sx, sy, until in _lib.STUCK)
        except Exception:   # noqa: BLE001
            choke = False
    if not choke:
        return False
    _lib.log(m.a, f"[掉队炉石] {f.name} 离队长 {round(d)} 码、卡在 {[round(v) for v in fp[:2]]}，"
             f"让他炉石回 {party.home_name}（离队长 {round(_lib.dist(party.home, m.pos))} 码），队长不过去接")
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
        _lib.log(f.a, "[掉队炉石] 使用炉石:", str(r)[:80])
        time.sleep(13)
        q = (f.status() or {}).get("pos") or {}
        f._solo_hearth_at = time.time()
        if "cooldown" in str(r).lower() or "not ready" in str(r).lower():
            f._solo_hearth_ok = "cd"             # 游戏里炉石真在冷却：按 1 小时算，别每 2 分钟试一次
            _lib.log(f.a, "[掉队炉石] 炉石在冷却，1 小时内不再试")
        elif q and _lib.dist((q.get("x", 0), q.get("y", 0)), party.home) < 200:
            f._solo_hearth_ok = "home"
            f._still_pos = None
            _lib.log(f.a, f"[掉队炉石] 已回到 {party.home_name}")
        else:
            # 读条被打断（没到炉石点）：冷却没走，STRAGGLER_RETRY_S 后再试
            f._solo_hearth_ok = False
            _lib.log(f.a, f"[掉队炉石] 炉石没成功（读条被打断？），{_B.STRAGGLER_RETRY_S // 60} 分钟后再试")
    finally:
        party.release(got)
    return True


def _fly_reach(m, party, dest):
    """出发点 FP_NEAR_START、目的地 FP_NEAR_DEST 码内都有全队开过的飞行点（maybe_fly 会飞过去）。"""
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    fms = [f for f in _B._FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
    return any(_lib.dist(m.pos, (a["x"], a["y"])) <= _B.FP_NEAR_START for a in fms) and \
        any(_lib.dist(dest, (b["x"], b["y"])) <= _B.FP_NEAR_DEST for b in fms)


def _hearth_blocked(agent):
    """这个角色所在的队伍现在禁止用炉石吗（返回原因或 None）。"""
    for pt in list(_B._PARTY_OF_LEADER.values()):
        if any(x.a is agent for x in pt.members):
            return getattr(pt, "_hearth_block", None)
    return None


def _hearth_in_flight(agent):
    """P277：23:41:52 炉石在飞行中施放，同一秒 3 次 code 58 NOT_ON_TAXI。飞行中（缓存状态 flying）不读炉石。"""
    for pt in list(_B._PARTY_OF_LEADER.values()):
        for x in pt.members:
            if x.a is agent:
                return bool((getattr(x, "st", None) or {}).get("flying"))
    return False


def hop_toward(m, p, hop=60):
    """Leader long moves: walk at most `hop` yd along the route, so the party check runs between hops."""
    d = _lib.dist(m.pos, p)
    if d <= hop + 10:
        return _B.goto(m.a, *p, tol=10, timeout=90)
    path = None
    if d > _lib.TRAIL_MIN:
        # P82：长途行程先找之前走通的路线（含从中段接上），沿它分段走。原来每段只给 goto 一个 60 码的目标，
        # 短于 TRAIL_MIN，轨迹回放永远不触发；B 从 Thelsamar 去 Mangeclaw 两次直接翻山卡在 [-5321,-2642]
        try:
            tr = _lib.trail_route(m.map, m.pos, tuple(p))
            if tr and _DOM_common_helpers.res_sick_left(m) > 0:      # P931：虚弱期不沿轨迹分段走，改走下面的 safer_path / 寻路；虚弱结束自动解除
                _INF.log_every(m.a, "p931hop", 120, f"[P931] 复活虚弱期（还剩 {round(_DOM_common_helpers.res_sick_left(m))} 秒），hop_toward 不用轨迹，改走寻路")
                tr = None
        except Exception:   # noqa: BLE001
            tr = None
        if tr:
            # P134 第 2 条：19:53:29 轨迹回放走 19:49 记下的 [-9968,1054]→[-10658,997]，不经过 safer_path，
            # 29 秒后被 19 级 Dust Devil 打、牧师死在离它刷新点 20 码处。轨迹点碰到高级游荡怪范围或最近的死亡点就不用轨迹
            try:
                rlv = (getattr(m, "level", 1) or 1) + _danger0.ROAMER_ABOVE
                spots = _danger0.death_spots(m.map)
                bad_pt = next((q for q in tr if _danger0.roamers_near(m.map, q, rlv) or any(
                    _lib.dist(q, s) <= _danger0.DEATH_R and abs(q[2] - s[2]) < 25 for s in spots)), None)
                # P140 第 1 条：21:33 B 因轨迹经过 (-10185,826) 的游荡怪范围而弃用，改走的服务器寻路爬上 (-9258,621) 的陡坡，
                # 25 分钟走不出来。附近 30 分钟内已「连续两段走不动」≥2 次，说明绕行路线走不通，已走通的轨迹比绕行风险小，照用
                _now = time.time()
                if bad_pt and sum(1 for s in _lib.STUCK if s[4] - 7200 > _now - 1800
                                  and _lib.dist(m.pos, (s[2], s[3])) <= 150) >= 2:
                    _INF.log_every(m.a, f"trailstuck:{round(p[0])},{round(p[1])}", 300,
                              f"[轨迹] 绕行路线在这附近已卡 ≥2 次，虽然轨迹经过 {[round(v) for v in bad_pt[:2]]} 的危险点，仍沿已走通的轨迹走")
                    bad_pt = None
            except Exception:   # noqa: BLE001
                bad_pt = None
            if bad_pt:
                _INF.log_every(m.a, f"trailbad:{round(p[0])},{round(p[1])}", 300,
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
            _INF.log_every(m.a, f"trailhop:{round(p[0])},{round(p[1])}", 300,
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
                            _INF.log_every(m.a, f"hopsafe:{round(p[0])},{round(p[1])}", 300, f"[赶路] {_note}")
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
    return _B.goto(m.a, *target, tol=6, timeout=45)


def _server_wet(m, dest, skip_r=60):
    """本地寻路网格不可用（Namigator 没装）时，按服务器的 path_plan 路线判断是不是要下 Redridge 湖：
    路线点落在 T.WET_NOGO 框内、且低于水面 1 码以上（潜到水里）才算。查不到返回 None（调用方退回直线判断）。
    用户 2026-11-25「不要长期挂着那么多能交但是未交的任务」：湖框把湖畔镇也框进去了，直线判断下从湖畔镇往西 / 往南
    的每条路都「穿湖」，Jitters' Growling Gut、Messenger to Darkshire、A Watchful Eye 一直被判「会溺水（怪营）」2 小时不去交；
    服务器实际路线走岸上（去 Chef Grual 的 373 个路线点里 104 个在框内，0 个在水面以下）。"""
    try:
        src = tuple(m.pos[:3])
        key = (m.map, round(src[0] / 40), round(src[1] / 40), round(dest[0] / 40), round(dest[1] / 40))
        c = _B._SW_CACHE.get(key)
        if c and time.time() - c[0] < 600:
            return c[1]
        plan = m.a.call("path_plan", x=dest[0], y=dest[1], z=dest[2] if len(dest) > 2 else src[2])
        cps = (plan.get("checkpoints") or []) if isinstance(plan, dict) else []
        if not cps:
            _INF.log_every(m.a, "server_wet_none", 300, f"[湖框] 服务器路线查不到（{str(plan)[:120]}），按直线判断")
            return None
        wet = any(T.in_wet_nogo(m.map, (p["x"], p["y"])) and (p.get("z") or 99) < _wsurf(m.map, (p["x"], p["y"])) - 1
                  and _math.dist((p["x"], p["y"]), src[:2]) >= skip_r and _math.dist((p["x"], p["y"]), dest[:2]) >= skip_r
                  for p in cps)
        _B._SW_CACHE[key] = (time.time(), wet)
        return wet
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(getattr(m, "a", None), "server_wet_err", 300, f"[湖框] 服务器路线判断出错：{repr(ex)[:120]}，按直线判断")
        return None


def _route_through_wet(m, dest, skip_r=60):
    """P393：从当前位置到 dest 的路线（本地网格；没有就取直线）上，离起点和终点 skip_r 码以外有点落在 T.WET_NOGO 里。"""
    src = tuple(m.pos[:3])
    pts = None
    try:
        if _lib._nav:
            pts = _DOM_common_helpers._p713_find_path(m, src, tuple(dest[:3]))   # P713
    except Exception:   # noqa: BLE001
        pts = None
    if not pts:
        sw = _server_wet(m, dest, skip_r)
        if sw is not None:
            return sw
        n = 40
        pts = [(src[0] + (dest[0] - src[0]) * i / n, src[1] + (dest[1] - src[1]) * i / n, 0) for i in range(n + 1)]
    # 折线再按 15 码插点，防止网格路点间隔太大跨过水面
    dense = []
    for a, b in zip(pts, pts[1:]):
        seg = max(1, int(_math.dist(a[:2], b[:2]) // 15))
        dense += [(a[0] + (b[0] - a[0]) * k / seg, a[1] + (b[1] - a[1]) * k / seg) for k in range(seg)]
    dense.append(tuple(pts[-1][:2]))
    # P644：起点本身在湖框内（Lakeshire 城在框里）时，路线从起点到第一次走出框之前的点不算穿湖，
    # 只看「走出框后再次进框」的点；否则城里向东的点全被判穿湖，触发 P457 / P607 连续换区。
    _in_prefix = False
    try:
        _in_prefix = bool(T.in_wet_nogo(m.map, src[:2]))
    except Exception:   # noqa: BLE001
        _in_prefix = False
    for q in dense:
        if _in_prefix:
            if T.in_wet_nogo(m.map, q):
                _INF.log_every(getattr(m, "a", None), "p644", 300, f"[P644] 起点在湖框内，路线框内起始段 {[round(q[0]), round(q[1])]} 不算穿湖")
                continue
            _in_prefix = False
        if _math.dist(q, src[:2]) < skip_r or _math.dist(q, dest[:2]) < skip_r:
            continue
        if T.in_wet_nogo(m.map, q):
            return True
    return False


def _p540_dry_pts(m, name, pts, near_r=150, max_check=8):
    """P540：2026-11-26 11:13–11:20 去 1032 码外的 Blackrock Outrunner 刷新点，路线穿 Redridge 湖框，
    全队下水被 Lake Thresher / Murloc 围死 5 人。P456 只去掉落在湖里的刷新点，没管去刷新点的路线穿不穿湖。
    near_r 码外的刷新点按 _route_hazard 查一遍（最近的 max_check 个），路线穿湖框的不选。人已经在水里时不查。"""
    try:
        if not pts or m.map != 0 or (m.st or {}).get("swimming"):
            return pts
        far = sorted([q for q in pts if _lib.dist(m.pos, q) > near_r], key=lambda q: _lib.dist(m.pos, q))[:max_check]
        wet = []
        for q in far:
            why = _DOM_common_helpers._route_hazard(m, q, ignore_camps=True)
            if why and "湖框" in why:
                wet.append(q)
        if wet:
            pts = [q for q in pts if q not in wet]
            _INF.log_every(m.a, f"p540:{name}", 600,
                      f"[P540] {name} 有 {len(wet)} 个刷新点的路线穿 Redridge 湖框，不选（剩 {len(pts)} 个）")
        return pts
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p540err", 600, f"[P540] 刷新点路线查湖出错：{repr(ex)[:80]}")
        return pts


def _explore_dry_ok(m, q):
    """P387：01:06:48 卡点脱困把探索圈选在 Redridge 湖里 (-9340,-2082)，三人游泳 91–107 秒、呼吸降到 2–3%。
    本地网格从旱地到湖心 find_path 返回 None（0 秒），到岸上返回路线。从当前位置到 q 找不到路就当水里 / 走不到。
    网格没加载 / 出错时放行（不影响原行为）。"""
    try:
        # P510 重开：17:24 全队「探索」一路探到 (-9257,-2442) 湖里。探索点落在湖框内、或离湖框 100 码内且路线穿湖框，就重选
        if m.map == 0 and not (m.st or {}).get("swimming"):
            _wx0, _wx1, _wy0, _wy1 = -9650.0 - 100, -9200.0 + 100, -2900.0 - 100, -2000.0 + 100
            _in100 = _wx0 <= q[0] <= _wx1 and _wy0 <= q[1] <= _wy1
            if T.in_wet_nogo(m.map, q) or (_in100 and "湖框" in (_DOM_common_helpers._route_hazard(m, q, ignore_camps=True) or "")):
                _INF.log_every(m.a, "p510exp", 120, f"[P510] 探索点 ({round(q[0])},{round(q[1])}) 在 Redridge 湖框内 / 湖框 100 码内路线穿湖，重选")
                return False
        if not _lib._nav:
            return True
        if (m.st or {}).get("swimming"):
            return True                                     # 人已经在水里，起点本身就找不到路，交给 breath_guard
        path = _lib._nav.find_path(m.map, tuple(m.pos[:3]), tuple(q[:3]))
        if path:
            return True
        _INF.log_every(m.a, "p387wet", 120, f"[P387] 探索点 ({round(q[0])},{round(q[1])}) 从当前位置没有可走的路"
                                       f"（多半在水里），重选")
        return False
    except Exception:   # noqa: BLE001
        return True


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
            # P790：卡住位置离出发点 <P790_NEAR_SRC 码（队员在主城里自己卡的口袋，如 Ironforge (-4841,-1062)）不算「路上」：
            # 它在每个方向的路线上都「更近」，会把主城里所有候选刷怪点（含 1348 码外的 Dragonmaw 营）滤光；
            # 近处的卡点由 nav 的永久卡点绕行 / jump_out 处理。远处的卡点照旧拦
            try:
                if _math.dist((src[0], src[1]), (sx, sy)) < _B.P790_NEAR_SRC:
                    _k = (round(sx), round(sy))
                    if _k not in _B._P790_SEEN:
                        _B._P790_SEEN.add(_k)
                        print(f"[{time.strftime('%H:%M:%S')}][sys] [P790] 卡点 {[round(sx), round(sy)]} 离出发点只有 "
                              f"{round(_math.dist((src[0], src[1]), (sx, sy)))} 码，不当「路上卡点」去滤刷怪点", flush=True)
                    continue
            except Exception:   # noqa: BLE001
                pass
            return True
    return False


def _stuck_escape(m, party, glv):
    """P95 第 2 条：B 05:20–05:48 卡在 Thelsamar 西坡 (-5555,-2988)，探索点 6 次都落在卡点/禁区里，
    原来照样用最后一个点，28 分钟围着卡点转。现在：先回炉石点（≤800 码，走路）或 anchor，再强制按 P86 换区。
    每 10 分钟最多一次。返回 True 表示已处理。"""
    now = time.time()
    if now - getattr(party, "_stuck_esc_t", 0) < 600:
        return False
    party._stuck_esc_t = now
    # P663：a1 08:34 脱困点就在湖里 (-9312,-2059,54)：人在水里先走回旱地，再往下按炉石 / 换区
    try:
        if _DOM_survival_death_retreat._p663_in_water(m):
            _DOM_survival_death_retreat._p663_ashore(m, "卡点脱困：")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p663err2", 300, f"[P663] 脱困上岸出错：{repr(ex)[:100]}")
    home = party.home if party.home and _lib.dist(party.home, m.pos) < 800 else None
    _lib.log(m.a, f"[卡点脱困] 探索点都落在卡点或禁区里（在 {[round(v) for v in m.pos]}），"
             f"{'先走回 ' + str(party.home_name) if home else '直接'}换区")
    if home:
        _B.goto(m.a, *home[:3], tol=10, timeout=120)
    party.grind_center = None
    party.explore_r = 60
    for _ in range(_B.REGION_HITS - 1):                         # 凑满 REGION_HITS 次，直接换区
        party.__dict__.setdefault("_region_hits", []).append((m.pos[0], m.pos[1], now))
    region_fallback(m, party, m.pos[0], m.pos[1], glv)
    return True


def _p969_dash_bail(m, party, d):
    """P969 C / P973：冲入口行走循环、move_to 分支每段（2–3 秒）读当前 status 复核：最近 4 秒掉血 ≥25 个百分点、
    或 hp<50 且 40 码内攻击者 ≥3，离入口 >100 码 → 放脱离技能（P576；Conjurer / Voidwalker 在 40 码内就放，不等 ≥3 只）
    并沿来路点出圈（同 P966 E，但不等下个 tick）。找不到来路点时走 P978 兜底（背离攻击者）。不封锁入口，队友进本后再按 P960 冲。触发了返回 True。"""
    try:
        if d <= 100:
            return False
        _s = m.a.call("status") or {}
        _hp = _s.get("hp_pct")
        if _hp is None:
            return False
        now = time.time()
        _h = [x for x in getattr(m, "_p969_hist", []) if now - x[0] <= 4] + [(now, _hp)]
        m._p969_hist = _h
        _drop = _h[0][1] - _hp
        _atts = [x for x in (_s.get("attacker_details") or []) if (x.get("distance") or 99) <= 40]
        if not _atts:
            return False
        _caster = any(("Conjurer" in str(x.get("name")) or "Voidwalker" in str(x.get("name"))) for x in _atts)      # P973 ④
        if _caster or len(_atts) >= 3:
            try:
                _DOM_survival_death_retreat._p576_escape(m, _atts, hold_ok=False, party=party)
            except Exception:   # noqa: BLE001
                pass
        if not (_drop >= 25 or (_hp < 50 and len(_atts) >= 3)):
            return False
        _span = max(1.0, now - _h[0][0])
        if _DOM_party_regroup._p1012_keep_dashing(m, _s, d, _hp, max(0.0, _drop) / _span, "P969", drop4=_drop):      # P1012：免伤 / 没掉血时按血量和掉血速率判
            return False
        _tp = _DOM_party_regroup._p973_trail_pt(m, party, _atts)
        if _tp and d <= _DOM_party_regroup.P1012_NEAR_R and _DOM_party_regroup._p1012_trail_blocked(m, _tp, _atts):      # P1012：离入口 ≤150 码，来路穿过攻击者，不往回撤
            _INF.log_every(m.a, "p1012blk969", 15, f"[P1012] {m.name} 离入口 {round(d)} 码 ≤{_DOM_party_regroup.P1012_NEAR_R}，来路点 {[round(_tp[0]), round(_tp[1])]} "
                                              f"要穿过攻击者 {_DOM_party_regroup.P1012_BLOCK_R} 码内，不往回撤，继续冲进本（hp {round(_hp)}% 攻击者 {len(_atts)}）")
            return False
        if not _tp:
            # P978：没有来路点时不再「继续冲」，改成背离攻击者
            return _DOM_survival_death_retreat._p978_flee_no_trail(m, party, d, _hp, _atts)
        _INF.log_every(m.a, "p969c", 15, f"[P969] {m.name} 冲入口途中离入口 {round(d)} 码，4 秒掉 {round(_drop)}% 攻击者 {len(_atts)}，"
                                  f"冲不到，沿来路点 {[round(_tp[0]), round(_tp[1])]} 出圈，队友进本后再冲")
        m.a.call("move_to", x=_tp[0], y=_tp[1], z=_tp[2])
        time.sleep(2)
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p969cerr", 300, f"[P969] 冲入口复核出错：{repr(ex)[:80]}")
        return False


def _p948_path_ok(m, pt):
    """P948：到 pt 路程 ≤150 码、≤直线 ×1.3、z 差 ≤25。网格没加载时只看直线 ≤150。"""
    try:
        straight = _lib.dist(m.pos, pt)
        nav = getattr(_lib, "_nav", None)
        if not nav:
            return straight <= _CONST.P948_RUN_MAX
        z = nav.find_height(m.map, pt[0], pt[1], m.pos[2])
        if z is None or abs(z - m.pos[2]) > _CONST.P948_DZ:
            return False
        path = nav.find_path(m.map, tuple(m.pos[:3]), (pt[0], pt[1], z))
        if not path or len(path) < 2 or _lib.dist(path[-1], pt) > 15:
            return False
        ln = sum(_math.dist(path[i][:2], path[i + 1][:2]) for i in range(len(path) - 1))
        if not (ln <= _CONST.P948_RUN_MAX and ln <= max(30.0, straight * _CONST.P948_RUN_K)):
            return False
        try:      # P965：撤退路径折线（每 15 码采样）离某个营地圈 / 冻结圈中心 < 半径+30 码就拒（自己已在该圈内的圈不算，免得全拒）
            for c_, r_ in list(_B.CAMP_ZONES) + _DOM_survival_death_retreat._p649_zones():
                if _lib.dist(m.pos, c_) <= r_ + 30:
                    continue
                for i in range(len(path) - 1):
                    a_, b_ = path[i], path[i + 1]
                    seg = max(1.0, _math.dist(a_[:2], b_[:2]))
                    for k in range(int(seg // 15) + 1):
                        t_ = min(1.0, k * 15.0 / seg)
                        if _math.dist((a_[0] + (b_[0] - a_[0]) * t_, a_[1] + (b_[1] - a_[1]) * t_), c_) < r_ + 30:
                            _INF.log_every(m.a, "p965path", 30, f"[P965] 撤退点 ({round(pt[0])},{round(pt[1])}) 的路径穿圈 {c_} r{r_}，不选")
                            return False
        except Exception:   # noqa: BLE001
            pass
        return True
    except Exception:   # noqa: BLE001
        return False


def _p639_reach(m, pt):
    """P639 重开：从自己位置到 pt 本地网格有路，且路程 ≤ 直线 ×P639_ROUTE_K。网格没加载 / 出错时放行。"""
    try:
        nav = getattr(_lib, "_nav", None)
        if not nav:
            return True
        z = nav.find_height(m.map, pt[0], pt[1], m.pos[2])
        if z is None:
            return False
        path = nav.find_path(m.map, tuple(m.pos[:3]), (pt[0], pt[1], z))
        if not path or len(path) < 2:
            return False
        if _lib.dist(path[-1], pt) > 15:
            return False
        ln = sum(_math.dist(path[i][:2], path[i + 1][:2]) for i in range(len(path) - 1))
        try:   # P727：撤退点地面高度和自己差 >40 码是另一层台地，路程要接近直线（≤1.2 倍）才算连通，否则拒
            if abs(z - m.pos[2]) > 40 and ln > _lib.dist(m.pos, pt) * 1.2:
                _INF.log_every(m.a, "p727reach", 30, f"[P727] 撤退点 {[round(pt[0]), round(pt[1])]} z={round(z)} 与自己 z={round(m.pos[2])} 差 >40 码"
                                                f"且路程 {round(ln)} > 直线×1.2，疑似另一层台地，拒")
                return False
        except Exception:   # noqa: BLE001
            pass
        # P760：路线上有点在湖框内且 z<LAKE_LAND_Z（下水）就拒；自己已在水里时不查（先由 _retreat_from 的岸点处理）
        try:
            if m.map == 0 and not _DOM_survival_death_retreat._p663_in_water(m):
                _wet760 = sum(1 for q in path if len(q) > 2 and T.p510_wet_pt(m.map, q[0], q[1], q[2]))
                if _wet760:
                    _INF.log_every(m.a, "p760reach", 30, f"[P760] 撤退点 {[round(pt[0]), round(pt[1])]} 的路线有 {_wet760} 个点下水（湖框内 z<{T.LAKE_LAND_Z:.0f}），拒")
                    return False
        except Exception:   # noqa: BLE001
            pass
        # P952：撤退点 (-3714,-1524) 一路是水，P194 没走到、撤退中死亡。路线水面段（含 24 小时水中死亡点）>40 码就拒；
        # 自己已在水里时不查（同 P760）；候选全被拒时下游 _p628_alt 降级为原地脱离 / 背离攻击者，不阻止行动
        try:
            if m.map == 0 and not _DOM_survival_death_retreat._p663_in_water(m):
                _w952 = _lib._p929_wet_len(path, m.map)
                if _w952 > 40:
                    _INF.log_every(m.a, "p952wet", 30, f"[P952] 撤退点 {[round(pt[0]), round(pt[1])]} 的路线水面段 {round(_w952)} 码 >40，拒")
                    return False
        except Exception:   # noqa: BLE001
            pass
        return ln <= max(30.0, _lib.dist(m.pos, pt) * _B.P639_ROUTE_K)
    except Exception:   # noqa: BLE001
        return True


def _stuck_area(party):
    now = time.time()
    recent = [s for s in getattr(_lib, "STUCK", []) if s[4] - 7200 > now - 600]
    areas = party.__dict__.setdefault("_bad_areas", [])
    for s in recent:
        hits = [t for t in recent if _math.dist((t[2], t[3]), (s[2], s[3])) < 30]
        if len(hits) >= STUCK_AREA_N and not any(_math.dist((a[0], a[1]), (s[2], s[3])) < 30 and a[2] > now
                                                 for a in areas):
            areas.append((s[2], s[3], now + STUCK_AREA_PARK))
            _lib.log(party.leader.a, f"卡点 {[round(s[2]), round(s[3])]} 10 分钟内卡了 {len(hits)} 次，"
                                f"这片 30 分钟内不探索")


def _stuck_mount_check(m):
    """P124：法师 16:44 起所有施法 code 57 NOT_MOUNTED（没有坐骑、status 里也没有坐骑光环，
    flying=false、transport.on=false），跨两次死亡复活都不消失。服务器没有下马 / 取消光环的接口；
    实测 leave_world + enter_world 后服务器先把没飞完的航线续上（code 58），落地后施法恢复正常。
    所以 120 秒内 code 57 ≥5 次、自己不在飞行 / 载具上时，重进世界一次。"""
    now = time.time()
    ts = [t for t in m.__dict__.get("_m57", []) if now - t < STUCK_MOUNT_WIN] + [now]
    m._m57 = ts
    # P739：飞行管理员交互刚失败（120 秒内）时 code 57 一次就够判卡骑乘，不等 5 次
    _need = 1 if now - m.__dict__.get("_p739_fail_t", 0) < STUCK_MOUNT_WIN else STUCK_MOUNT_N
    if len(ts) < _need or now - m.__dict__.get("_m57_relog", 0) < STUCK_MOUNT_CD:
        return
    st = m.st or {}
    if st.get("flying") or (st.get("transport") or {}).get("on") or st.get("combat"):
        return
    m._m57_relog, m._m57 = now, []
    _lib.log(m.a, f"[卡状态] {m.name} 骑乘状态清不掉（{STUCK_MOUNT_WIN} 秒内 code 57 {len(ts)} 次），重进世界")
    try:
        r1 = m.a.call("leave_world")
        time.sleep(3)
        r2 = m.a.call("enter_world", character=m.name)
        _lib.log(m.a, f"[卡状态] leave_world: {str(r1)[:40]}；enter_world: {str(r2)[:60]}")
    except Exception as ex:   # noqa: BLE001
        _lib.log(m.a, f"[卡状态] 重进世界出错：{repr(ex)[:80]}")
    m.status()


def _p739_flight_fail(m, r):
    """P739：追队飞行起飞失败（flight could not start / not a flight master in range）时角色可能已被放进骑乘状态，
    之后第一次开战 / 补 buff 才连续 code 57（20:34 a4 56 秒、a3 14 分钟）。这里立刻放一个自己的 buff 探测，
    读一次事件；code 57 就由 _stuck_mount_check（此时只需 1 次）重进世界。探测每人 60 秒最多一次，出错只记日志。"""
    try:
        txt = str(r)
        if "flight could not start" not in txt and "not a flight master in range" not in txt:
            return
        now = time.time()
        if now - m.__dict__.get("_p739_probe_t", 0) < 60:
            return
        st = m.st or {}
        if st.get("flying") or (st.get("transport") or {}).get("on") or st.get("combat"):
            return
        m._p739_probe_t = m._p739_fail_t = now
        sp = next((n for n in P739_PROBE_SPELLS if m.spell(n)), None)
        _lib.log(m.a, f"[P739] 飞行交互失败（{txt[:60]}），放 {sp} 探测是否卡在骑乘状态")
        if not sp:
            return
        m.a.call("cast", spell=m.spell(sp)["id"])
        time.sleep(1.5)
        m._ev_t = 0                     # events() 10 秒限频，探测要立刻读
        m.events()
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p739err", 120, f"[P739] 探测出错：{repr(ex)[:80]}")


def best_inn(m, party):
    """(旅店名, 坐标, 离任务中心距离, 任务中心, 点数)；算不出来返回 None。"""
    c, n = _DOM_questing_quests.quest_center(m, party)
    if c is None:
        return None
    inns = [(_lib.dist(c, pos[:2]), name, pos) for hub, name, mp, pos in _B._INNS
            if mp == m.map and hub not in _B.CAPITAL_ZONES and name not in _B.CAPITAL_INNS]
    # P329：旅店所在子区域探索等级 ≥ 队伍等级 +HIGH_ZONE_ABOVE 就不绑（12:46 全队绑到 Darkshire（25 级），
    # 之后炉石每次都落在高等级区，_high_zone_guard 退回→追队/回炉石→再进来，60 分钟 ≈50 次循环）
    try:
        _plv = _DOM_common_helpers.party_level(party)
        safe_inns = [t for t in inns if (_B._area_level(m.map, t[2][:2]) or 0) < _plv + _B.HIGH_ZONE_ABOVE]
        if safe_inns:
            inns = safe_inns
    except Exception:   # noqa: BLE001
        pass
    if not inns:
        return None
    d, name, pos = min(inns)
    return name, pos, d, c, n


def _wrong_inn(m, party, name):
    """要绑的旅店不是离任务中心最近的那个：返回最近的那个的名字；没法判断返回 None。"""
    b = best_inn(m, party)
    if not b or b[0] == name:
        return None
    return b[0]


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
                if _lib.dist(x.pos, pos) <= 10:
                    why = "已在旅店点但 look 看不到老板"
                    break
                _B.goto(x.a, *pos, tol=4, timeout=min(300, _lib.dist(x.pos, pos) / 5 + 60))
            if ent and ent["distance"] > 4:
                _B.goto(x.a, *ent["pos"], tol=3.5)
            if ent:
                r = x.a.call("set_home", target=ent["id"])
                if r and not (isinstance(r, dict) and r.get("error")):
                    res[x.name] = r
                    _lib.log(x.a, f"[{tag}] P304 补绑成功：{name}")
                    continue
                why = f"set_home 返回 {str(r)[:80]}"
            elif not why:
                x.status()
                why = f"走 4 段后仍离旅店 {round(_lib.dist(x.pos, pos))} 码，看不到老板"
            _lib.log(x.a, f"[{tag}] P304 补绑失败：{why}")
            party._unbound.append(x.name)
        except Exception as ex:   # noqa: BLE001
            party._unbound.append(x.name)
            _lib.log(x.a, f"[{tag}] P304 补绑出错：{repr(ex)[:80]}")
    if party._unbound:
        _lib.log(party.leader.a, f"[{tag}] 未绑定：{party._unbound}（炉石仍绑在旧处，读炉石会落到别的旅店，不要步行穿营地回队）")
    return res


def _sw_fly_member(f, party, frm=None, to=None):
    """从飞行管理员 frm 飞到 to（默认 Darkshire 的 Felicia Maline → 暴风城 Dungar Longdrink）。成功落地返回 True。
    2026-11-25：frm / to 可传，回城从 Lakeshire 的 Ariena Stormfeather 起飞，办完事从暴风城飞回去。"""
    frm, to = frm or _B.SW_FM_FROM, to or _B.SW_FM_TO
    fm = next((x for x in _B._FMS if x["npc"] == frm), None)
    node = party.fp_node.get(to)
    if not fm or node is None:
        _lib.log(f.a, f"[指令] 缺 {frm} 或 {to} 的航点记录，不能飞")
        return False
    try:
        f.a.call("stop_follow")
    except Exception:   # noqa: BLE001
        pass
    if _lib.dist(f.pos[:2], (fm["x"], fm["y"])) > 8:
        _B._lib_goto(f.a, fm["x"], fm["y"], fm["z"], tol=5, timeout=150, max_legs=8)
        f.status()
    ent = next((e for e in f.look(limit=40) if e.get("name") == frm or "flightmaster" in (e.get("roles") or [])), None)
    if not ent:
        _lib.log(f.a, f"[指令] 身边找不到飞行管理员 {frm}")
        return False
    if ent.get("distance", 0) > 8:
        _B._lib_goto(f.a, *ent["pos"], tol=3, timeout=40)
    r = f.a.call("flight_map", target=ent["id"])
    _, dests = _fp_nodes(r)
    if not any(x.get("id") == node for x in dests):
        _lib.log(f.a, f"[指令] {frm} 不能直飞 {to}，原文: {str(r)[:160]}")
        return False
    r = f.a.call("fly", target=ent["id"], destination=node)
    if isinstance(r, dict) and r.get("error"):
        _lib.log(f.a, f"[指令] 起飞失败: {str(r.get('error'))[:80]}")
        _p739_flight_fail(f, r)   # P739
        return False
    _lib.log(f.a, f"[指令] 从 {frm} 飞往暴风城 {to}")
    time.sleep(4)
    t_end = time.time() + 600
    while time.time() < t_end:
        time.sleep(5)
        if not (f.status() or {}).get("flying"):
            break
    f.status()
    return True


def _sw_hearth(f):
    """主会话 2026-11-27 02:06：牧师、战士在 Duskwood 灵魂医者复活后，回暴风城的接管线程让他们带着复活虚弱
    步行 1800–3500 码穿过骷髅 / 蜘蛛区去暴风城，01:46 和 02:01 两人各死两次。在 Duskwood 或离暴风城 1500 码以上时
    先读炉石（炉石点在 Lakeshire，队伍办完事也飞回 Lakeshire），读成了就不步行。返回是否读成。"""
    try:
        if (f.st.get("life") or {}).get("state") != "alive" or f.st.get("combat"):
            return False
        try:
            f.a.call("stop_follow")
        except Exception:   # noqa: BLE001
            pass
        r = f.a.call("use_item", item="Hearthstone")
        if isinstance(r, dict) and r.get("error"):
            _lib.log(f.a, f"[指令] 炉石读不了（{str(r.get('error'))[:60]}），照原路去暴风城")
            return False
        _lib.log(f.a, "[指令] 离暴风城太远 / 在 Duskwood，不步行穿怪区，读炉石回 Lakeshire 等队伍飞回来")
        time.sleep(12)
        f.status()
        return True
    except Exception as ex:   # noqa: BLE001
        _lib.log(f.a, f"[指令] 读炉石出错：{repr(ex)[:80]}")
        return False


def _to_redridge(m, party):
    """control.json {"to_redridge": true}：路线指针挪到第 SW_AFTER_ROUTE_I 步（去 Redridge Mountains），
    清掉这一步以前的重试记录和当前目标任务；到了新据点由 bind_new_hub 把炉石绑在 Lakeshire。"""
    party.route_i = _B.SW_AFTER_ROUTE_I
    party.route_tries = {k: v for k, v in party.route_tries.items() if k < _B.SW_AFTER_ROUTE_I}
    party.route_skip = {j for j in party.route_skip if j < _B.SW_AFTER_ROUTE_I}
    party.focus = None
    party.save()
    _lib.log(m.a, f"[指令] 路线指针挪到第 {_B.SW_AFTER_ROUTE_I} 步（去 Redridge Mountains 的 Magistrate Solomon），到了据点把炉石绑到 Lakeshire")


def _to_wetlands(m, party):
    """用户 2026-11-28「现在就出发，全队走大路去 Wetlands」：control.json {"to_wetlands": true}
    把路线指针挪到第 WETLANDS_ROUTE_I 步。travel 步骤经 maybe_hearth 坐地铁到铁炉堡，之后步行走大路，
    路上 250 码内的飞行管理员（Gryth Thurden、Thorgrum Borrelson、Shellei Brondir）自动开点。"""
    party.route_i = _B.WETLANDS_ROUTE_I
    party.route_tries = {k: v for k, v in party.route_tries.items() if k < _B.WETLANDS_ROUTE_I}
    party.route_skip = {j for j in party.route_skip if j < _B.WETLANDS_ROUTE_I}
    party.focus = None
    # tram.allowed 只在转场中（_tram_ok）或回炉石那一侧时坐地铁；炉石还绑在 Lakeshire，所以这趟要显式放行。
    # 路线走过第 WETLANDS_ROUTE_I 步后在 leader_tick 里收回
    party._tram_ok = True
    party._wet_trip = True      # P720：换区途中不放开日志压力交任务、不专程去远处交 / 补接
    party.save()
    _lib.log(m.a, f"[指令] 路线指针挪到第 {_B.WETLANDS_ROUTE_I} 步（去 Wetlands 的 Captain Stoutfist），坐地铁到铁炉堡后走大路")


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
            if now - x._bagfull_since >= _B.BAG_STUCK_S and (_DOM_logistics_bags_bank._bank_surplus(x) or _bankable(x)):
                out.append(x.name)
        except Exception:   # noqa: BLE001
            continue
    return out


def _jump_toward(x, here, tgt):
    """朝 tgt 方向（正前、左右各偏 0.6 弧度）跳，直到 path_plan 到 tgt 不再是 no_path / partial 或跳不动。
    返回是否脱困（路通了）。"""
    import math as _m
    for _ in range(JUMP_TRIES):
        st = x.a.call("status") or {}
        if (st.get("hp_pct") or 100) < _B.JUMP_HP_MIN or st.get("combat") or st.get("swimming"):
            return False
        p = st.get("pos") or {}
        cur = (p.get("x", here[0]), p.get("y", here[1]), p.get("z", here[2]))
        plan = x.a.call("path_plan", x=tgt[0], y=tgt[1], z=tgt[2])
        if isinstance(plan, dict) and plan.get("status") == "complete":
            return _lib.dist(cur, here) > 3
        f = _m.atan2(tgt[1] - cur[1], tgt[0] - cur[0])
        moved = False
        for df in (0.0, 0.6, -0.6):
            x.a.call("jump", mode="forward", facing=f + df)
            time.sleep(2.2)                                # 等落地（落得更低时要多一会儿）
            q = (x.a.call("status") or {}).get("pos") or {}
            if abs(q.get("z", cur[2]) - cur[2]) > 1 or _lib.dist((q.get("x", cur[0]), q.get("y", cur[1])), cur[:2]) > 3:
                moved = True
                break
        if not moved:
            return False
    plan = x.a.call("path_plan", x=tgt[0], y=tgt[1], z=tgt[2])
    return isinstance(plan, dict) and plan.get("status") == "complete"


def _stuck_watch(m, party):
    if m is not party.leader or len(party.members) < 2 or time.time() - party.__dict__.get("_stk_t", 0) < STUCK_POLL_S:
        return
    party._stk_t = time.time()
    if any(x.st.get("combat") for x in party.members):
        return
    seen = party.__dict__.setdefault("_stk_pos", {})
    now = time.time()
    lp = m.pos
    # 只看活着、离队长 STUCK_NEAR 码内的人：08:24 队长在暴风城，牧师灵魂在 3000 码外的赤脊山，队长到「队伍中心」no_path，
    # 被当成卡住用了 unstuck。远处的人（跑尸、飞行、在别的城）不算「队伍」
    others = [x for x in party.members if x is not m and x.st.get("pos")
              and (x.st.get("life") or {}).get("state", "alive") == "alive"
              and _lib.dist(lp, (x.st["pos"]["x"], x.st["pos"]["y"], x.st["pos"].get("z", 0))) <= _B.STUCK_NEAR]
    for x in party.members:
        st = x.st or {}
        if (st.get("life") or {}).get("state", "alive") != "alive" or st.get("flying") or (st.get("transport") or {}).get("on"):
            seen.pop(x.name, None)
            continue
        p = st.get("pos")
        if not p:
            continue
        here = (p["x"], p["y"], p.get("z", 0)) if isinstance(p, dict) else tuple(p)
        s = seen.get(x.name)
        if not s or _lib.dist(s[0], here) > 5:
            seen[x.name] = (here, now)
            continue
        if now - s[1] < STUCK_S or now - x.__dict__.get("_stk_unstuck", 0) < 600:
            continue
        try:   # P702：判卡住前读一次真实位置：x.st 可能因队员在长 goto 里没刷新而冻结（13:57 误报 800 码）
            _rs = x.a.call("status")
            _rp = (_rs or {}).get("pos") if isinstance(_rs, dict) else None
            if _rp:
                _rh = (_rp["x"], _rp["y"], _rp.get("z", 0))
                if _lib.dist(_rh, here) > 5:
                    _INF.log_every(x.a, "p702_stk", 120, f"[P702] {x.name} 记录位置冻结 {round(now - s[1])} 秒（读数 {[round(v) for v in here]}，"
                                                    f"实际 {[round(v) for v in _rh]}），不当卡住")
                    x.st["pos"] = _rp
                    seen[x.name] = (_rh, now)
                    continue
        except Exception as _e702:   # noqa: BLE001
            _INF.log_every(x.a, "p702_err", 600, f"[P702] 读真实位置出错：{repr(_e702)[:100]}")
        if x is not m and _lib.dist(here, lp) > _B.STUCK_NEAR:
            continue                                   # 离队长太远的（跑尸 / 别的区）不按「走不到队长」处理
        if x is m:
            if not others:
                continue
            _op = [(o.st["pos"]["x"], o.st["pos"]["y"], o.st["pos"].get("z", 0)) for o in others]
            if all(_lib.dist(here, q) <= STUCK_SEP for q in _op):
                # 用户 2026-11-27「角色卡在山边了」：08:05–08:20 队长卡在 Redridge 山坡口袋 (-8975,-2545,164) 15 分钟，
                # 队友跟到身边（盗贼 17 码、低 14 码）就不算「走不到队伍」，一直没跳也没 unstuck。
                # 队友都在附近时，改看到最近那个队友有没有路：没有路就是自己困在口袋里
                tgt = min(_op, key=lambda q: _lib.dist(here, q))
                if _lib.dist(here, tgt) < 5:
                    continue
            else:
                tgt = (sum(q[0] for q in _op) / len(_op), sum(q[1] for q in _op) / len(_op), sum(q[2] for q in _op) / len(_op))
        else:
            if _lib.dist(here, lp) <= STUCK_SEP:
                continue
            tgt = tuple(lp)
        try:
            plan = x.a.call("path_plan", x=tgt[0], y=tgt[1], z=tgt[2])
        except Exception:   # noqa: BLE001
            continue
        if not isinstance(plan, dict):
            continue
        _ae = plan.get("actual_end") or {}
        _blocked = plan.get("status") == "no_path" or (plan.get("status") == "partial" and _ae
                                                       and _lib.dist((_ae.get("x", 0), _ae.get("y", 0), _ae.get("z", 0)), tgt) > 15)
        if not _blocked:
            continue
        x._stk_unstuck = now
        try:   # P727：卡住处如果是撤退点附近，把撤退点作废并记 30 分钟「走不到」（80→P628 的 100 码内都不再选），共享点也清掉
            _rp727 = getattr(party, "_retreat_pt", None)
            if _rp727 and _lib.dist(here, (_rp727[1], _rp727[2])) <= 150:
                party._retreat_pt = None
            if _rp727 and _lib.dist(here, (_rp727[1], _rp727[2])) <= 150:
                _p628_note(x, _rp727[1], _rp727[2])
            _p628_note(x, here[0], here[1])
            _INF.log_every(x.a, f"p727stk:{x.name}", 60, f"[P727] {x.name} 卡在 {[round(v) for v in here]} 走不到队伍，这点 100 码内 30 分钟不再选作撤退点")
        except Exception as ex727:   # noqa: BLE001
            _INF.log_every(x.a, "p727err", 300, f"[P727] 作废撤退点出错：{repr(ex727)[:80]}")
        # 用户 2026-11-25「在山上往下跳，只要摔不死，也作为一种脱困的手段」：先朝队伍方向（左右各偏 35°）跳，
        # 每跳一次看落点：血量低于 JUMP_HP_MIN 就停；路通了就不用 unstuck。22:10 三人从 z 150 跳到谷底 59，血量 100%
        moved = _jump_toward(x, here, tgt)
        if moved:
            _lib.log(x.a, f"[卡住] {x.name} 在 {[round(v) for v in here]} {round(now - s[1])} 秒没动、走不到队伍，朝队伍方向跳下脱困")
            seen.pop(x.name, None)
            continue
        r = x.a.call("unstuck")
        _lib.log(x.a, f"[卡住] {x.name} 在 {[round(v) for v in here]} {round(now - s[1])} 秒没动、和队伍之间没有路（path_plan no_path），"
                 f"用 unstuck：{str(r)[:160]}")
        seen.pop(x.name, None)


def _p959_fetch_stuck(m, party, far):
    """P959：[等人] 队员掉队 >300 码、该队员卡住（_stuck_pick 15 分钟内 / P272 追队没走动 ≥2 次）：
    原地等满 P959_WAIT_S 秒后队长往他走到 ≤P959_NEAR_D 码（过 _line_high / _line_dense / P711，水面段 >40 码换更近的点）。
    累计满 P959_CAP_S 秒或所有候选点被挡，只写日志返回 False，原逻辑照旧。返回 True = 这一 tick 已处理。"""
    now = time.time()
    sp = party.__dict__.get("_stuck_pick", {})
    cand = []
    prog = party.__dict__.setdefault("_p959_prog", {})
    for f in far:
        if f.map != m.map or _DOM_party_regroup._p686_xmap(m, f) or not f.st.get("pos") or f.name in _p789_stuck_names(party):
            continue
        d = _lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"]))
        if d <= _CONST.P959_FAR_D:
            prog.pop(f.name, None)
            continue
        # P959（第 2 次）：旧条件只认已登记的卡住（stuck_pick / P272 ≥2），没登记的落单者（09:08 Linyeshfive 633 码、09:34 488 码）
        # 队长仍原地等到 P558 / P693 的 330–600 秒。再加「无进展」：离队长 >300 码、P959_NOPROG_S 秒内没近 P959_PROG_D 码，也算卡住。
        # 落单者在往队长走（距离在缩）时每次缩够就重新计时，不打扰。
        rec = prog.get(f.name)
        if rec is None or now - rec[2] > 30 or d < rec[1] - _B.P959_PROG_D:
            rec = prog[f.name] = [now, d, now]
        rec[2] = now
        noprog = now - rec[0] >= _B.P959_NOPROG_S
        if now - sp.get(f.name, 0) < 900 or getattr(f, "_p272_n", 0) >= 2 or noprog:
            cand.append((d, f))
    st = party.__dict__.get("_p959")
    if not cand:
        if st and now - st[1] > 30:
            party._p959 = None
        return False
    if not st or now - st[1] > 60:
        st = party._p959 = [now, now]
    st[1] = now
    f = max(cand, key=lambda t: t[0])[1]
    d = max(cand, key=lambda t: t[0])[0]
    waited = now - st[0]
    if waited < _B.P959_WAIT_S:
        _INF.log_every(m.a, "p959w", 30, f"[P959] {f.name} 离队长 {round(d)} 码且卡住，原地等 {round(waited)}/{_B.P959_WAIT_S} 秒后队长过去接")
        return False
    if waited >= _B.P959_WAIT_S + _B.P959_CAP_S:
        _INF.log_every(m.a, "p959cap", 300, f"[P959] 队长去接 {f.name} 已 {round(waited - _B.P959_WAIT_S)} 秒 ≥{_B.P959_CAP_S}，不再干预，交给原逻辑")
        return False
    fp = (f.st["pos"]["x"], f.st["pos"]["y"], f.st["pos"].get("z", m.pos[2]))
    last_bad = None
    for k in (1.0, 0.75, 0.5):       # 第 1 个点 = 离落单者 NEAR_D 码处；水面多就换更靠近队长的岸点
        tgt_d = (d - _B.P959_NEAR_D) * k
        if tgt_d < 20:
            continue
        r = tgt_d / d
        tgt = (m.pos[0] + (fp[0] - m.pos[0]) * r, m.pos[1] + (fp[1] - m.pos[1]) * r, m.pos[2] + (fp[2] - m.pos[2]) * r)
        if _lib._p929_wet_len([m.pos, tgt], m.map) > _CONST.P959_WET_MAX:
            last_bad = "水面段 >%d 码" % _CONST.P959_WET_MAX
            continue
        _bad = _DOM_common_helpers._line_high(m, party, m.pos, tgt, above=_B.HIGH_ZONE_ABOVE) or _DOM_party_regroup._line_dense(m, party, m.pos, tgt)
        if _bad:
            last_bad = f"{[round(v) for v in _bad[0][:2]]}，{_bad[1]}"
            continue
        if _DOM_party_regroup._p711_fetch(m, party, f, fp, "P959 卡住落单者回头接"):
            return True
        _INF.log_every(m.a, f"p959go:{f.name}", 60, f"[P959] {f.name} 离队长 {round(d)} 码且卡住，原地等满 {round(waited)} 秒，队长往他走到 ≤{_B.P959_NEAR_D} 码"
                                                 f"（目标点离我 {round(tgt_d)} 码）")
        hop_toward(m, tgt)
        return True
    _INF.log_every(m.a, "p959bad", 300, f"[P959] 往 {f.name} 的接人路线都不可用（{last_bad}），队长不去，交给原逻辑")
    return False


def _lt_work_explore(m, party):  # _lt_work 第 7 段（原语句 71–96），返回 True = 接管本 tick
    _ctx = party._ltc
    if not _ctx.needs or _ctx.stuck_needs:
        _DOM_survival_death_retreat._p840_drown_freeze(m)       # P840：10 分钟内同一片水域 ≥2 人次溺水，登记 30 分钟冻结圈
        areas = [a for a in party.__dict__.get("_bad_areas", []) if a[2] > time.time()]
        party._bad_areas = areas

        def in_bad_area(q):
            return any(_lib.dist(q, (a[0], a[1])) < _DOM_combat_hunting._area_r(a) for a in areas)

        def _unreach_near(q):
            # P839：同一目标（200 码聚类）连续 3 次没走动，冷却 30 分钟内不选
            try:
                if any(_lib.dist(q, c[:2]) < 200 and c[2] > time.time() for c in party.__dict__.get("_p839_cool", [])):
                    return True
            except Exception:   # noqa: BLE001
                pass
            return _through_stuck(m.pos, q)

        crowd_lim = 1 if _DOM_combat_hunting._no_healer(party) else 2
        crowd_rej = {}

        def _sparse(n, ps):
            # P110：无任务刷怪原来不查密度，14:12 把没治疗的 B 带进 Rockjaw（最近刷新点 30 码内 4 只别的怪）团灭，
            # 14:37 又去 Stonesplinter（30 码内 5–7 只）。和 P98 同一套规则：每种怪只看最近 8 个点，
            # 没治疗留 ≤1 只、有治疗 ≤2 只的点；一个都不满足就不选这种怪（宁可往外找，也不进密集点）
            near = sorted(ps, key=lambda q: _lib.dist(m.pos, q))[:8]
            # P138 第 1 条：「无任务，全队去刷 X」兜底选点也要避开热死亡点（P136 只在 grind 行动里查）
            try:
                _dsp = _danger0.death_spots(m.map)
                # P139 第 1 条：半径 100 → 150（22:13 选的 Riverpaw Brute 离营地 131 码，100 码挡不住）
                near = [q for q in near if sum(1 for d in _dsp if _lib.dist(d, q) <= 150) < 3]
            except Exception:   # noqa: BLE001
                pass
            near = [q for q in near if not _DOM_survival_death_retreat._in_camp_zone(m.map, q)]      # P144 第 1 条
            # P553 重开：密度判断原来只接在 focus 任务的 _avoid_death_trips，无任务刷怪（07:17 Blackrock 营 / 08:29 gnoll 营）不经过它
            try:
                _dn553 = [(q, _DOM_survival_death_retreat._camp_density_n(m, party, q)) for q in near]
                _bad553 = [(q, c) for q, c in _dn553 if c >= _CONST.CAMP_DENSITY_N]
                if _bad553:
                    _INF.log_every(m.a, f"p553g:{n}", 600,
                              f"[P553] 无任务刷 {n}：{len(_bad553)} 个点 {_B.CAMP_DENSITY_R} 码内有 ≥{_CONST.CAMP_DENSITY_N} 只比队伍高的怪（怪营，如 "
                              f"{[round(v) for v in _bad553[0][0][:2]]} 有 {_bad553[0][1]} 只），不选")
                    near = [q for q, c in _dn553 if c < _CONST.CAMP_DENSITY_N]
            except Exception as ex553:   # noqa: BLE001
                _INF.log_every(m.a, "p553err", 600, f"[P553] 无任务刷怪密度检查出错：{repr(ex553)[:80]}")
            ok = [q for q in near if _DOM_party_regroup._spot_crowd(m, q, view=m.pos) <= crowd_lim]
            if not ok and near:
                crowd_rej[n] = (near[0], _DOM_party_regroup._spot_crowd(m, near[0], view=m.pos))
            return ok

        _rej607 = {}     # P607：怪 → 选点被滤光的那一步，选点全空时写进诊断

        def spots(lo, hi, ok, use_db=False):
            # P52：刷怪目标也守 MOB_LEVEL_ABOVE（B 是 1），并按 mob_levels.json 的等级再挡一次
            # （world_memory 里看到的等级可能偏低，如 Stonesplinter Scout 记成 11、实际 11–12）
            cap = _ctx.glv + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
            hi = min(hi, cap)
            out = []
            for n, ps in world.mobs_in_level(m.map, lo, hi):
                if (_B._MOB_LV.get(n) or 0) > cap or _DOM_combat_hunting._friendly_mob(m.map, n) or _B._rare_mob(n) or n in _B._p839_water_names():
                    continue
                # P840：P839 冷却过的怪名 30 分钟内整种不选（原来只按 200 码聚类，换到同湖另一簇就绕过冷却；所有选点入口共用 spots）
                if any(len(c) > 3 and c[3] == n and c[2] > time.time() for c in party.__dict__.get("_p839_cool", [])):
                    continue
                if use_db:
                    # P607：world_memory 每种怪只记一个簇质心，被 bad / P602 / 湖框滤掉就整种怪不可用（同 P459）；
                    # 改用 classic.db 里这种怪的其它刷新点（最近 12 个），后面走同一串过滤
                    try:
                        ps = sorted((q for q in _DOM_questing_quests.db_spawns(m.map, n) if ok(q)), key=lambda q: _lib.dist(m.pos, q))[:12]
                    except Exception:   # noqa: BLE001
                        ps = []
                # P689：原来 ok / 10 分钟不选 / 坏区 / 卡点四种拒绝都写成「bad/坏区/卡点」，看不出哪层滤光；拆开并计数
                _c689 = {"超出行程范围": 0, "10分钟不选": 0, "坏区": 0, "卡点": 0}
                _ps689 = []
                _near670 = None   # P670：被拒掉的最近 1 个点，写进诊断
                for q in ps:
                    try:
                        if not ok(q) or in_bad_area(q) or _unreach_near(q) or _ctx.bad.get((round(q[0]), round(q[1])), 0) >= time.time():
                            if _near670 is None or _lib.dist(m.pos, q) < _lib.dist(m.pos, _near670):
                                _near670 = q
                    except Exception:   # noqa: BLE001
                        pass
                    if not ok(q):
                        _c689["超出行程范围"] += 1
                    elif _ctx.bad.get((round(q[0]), round(q[1])), 0) >= time.time():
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
                    _ml = _DOM_common_helpers._min_lvl(party) or _ctx.glv
                    _ps2 = []
                    for q in ps:
                        _q2 = _p602_pick(m.map, n, q, _ml)
                        if _q2 is None:
                            continue
                        # P648：P602 换出来的点没再过 ok()，可能落进营地圈 / 撤退点硬过滤（_p639_bad）里
                        if _q2 is not q and (_DOM_survival_death_retreat._in_camp_zone(m.map, _q2) or _DOM_survival_death_retreat._p639_bad(m, _q2)):
                            _INF.log_every(m.a, f"p648:{n}", 300, f"[P648] P602 给 {n} 换的点 {[round(_q2[0]), round(_q2[1])]} 在营地圈 / 危险点内，不选")
                            continue
                        if _q2 is not q:
                            _INF.log_every(m.a, f"p602:{n}", 300, f"[P602] 刷 {n} 的点 {[round(q[0]), round(q[1])]} 150 码内有 "
                                      f"{_p602_hi(m.map, q, _ml)} 个高级刷新点，改去 {[round(_q2[0]), round(_q2[1])]}")
                        _ps2.append(_q2)
                    ps = _ps2
                    if not ps:
                        _rej607.setdefault(n, "P602 高级刷新点")
                    # P607：P457 / 落空把 bad 记在「改去」后的点上，但上面按原点 q 查 bad，改点后永远查不到，
                    # 每轮重选同一点、22 分钟没目标；改点之后再查一次 bad
                    _nb = len(ps)
                    ps = [q for q in ps if _ctx.bad.get((round(q[0]), round(q[1])), 0) < time.time()]
                    if len(ps) < _nb:
                        _INF.log_every(m.a, f"p607:{n}", 300, f"[P607] {n} 改点后的点还在 10 分钟不选里，跳过 {_nb - len(ps)} 个，换别的怪")
                except Exception as _ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p602err", 600, f"[P602] 判断出错：{repr(_ex)[:100]}")
                # P457（P456 重开）：18:27:07「无任务，全队去刷 Murloc Minor Tidecaller [-9384,-2453]」落在 T.WET_NOGO 框内，
                # 随后 18:28-18:29 死 2 人。兜底选点和任务刷新点一样不选框内的点
                _n607 = len(ps)
                ps = [q for q in ps if not T.in_wet_water(m.map, q)]   # P579：湖岸点不拦
                if _n607 and not ps:
                    _rej607.setdefault(n, "湖框")
                # P398：集火判「够不到」的怪所在点 40 码内的刷怪点 15 分钟不选（原来只挡集火，「去刷 X」仍回同一点）
                _up = [u for u in party.__dict__.get("_unreach_pts", []) if u[2] > time.time()]
                if _up:
                    ps = [q for q in ps if not any(_lib.dist(q, u[:2]) < 40 for u in _up)]
                # P194：「无任务，全队去刷 X」兜底选点也要避开高级/稀有怪出没点 STRONG_SPOT_R 码
                # （14:39 选的 Young Goretusk 点 (-10407,1043) 离 Dust Devil 出没点 (-10351,1115) 约 90 码）
                _n607 = len(ps)
                ps = [q for q in ps if not _DOM_party_regroup._near_strong_spot(party, q, _B.STRONG_SPOT_R)]
                if _n607 and not ps:
                    _rej607.setdefault(n, "高级/稀有怪出没点")
                # P201：静态稀有怪刷新点（classic.db Rank 2/4）100 码内的点也不选
                _rr = [(q, _B._near_static_rare(m.map, q, _DOM_common_helpers._min_lvl(party) or _ctx.glv)) for q in ps]
                if any(r for _q, r in _rr):
                    _hit = next(r for _q, r in _rr if r)
                    _INF.log_every(m.a, f"p201:{n}", 300, f"[P201] 刷 {n} 的点离稀有怪 {_hit[0]} 刷新点只有 {_hit[1]} 码，不选这些点")
                    ps = [q for q, r in _rr if not r]
                    if not ps:
                        _rej607.setdefault(n, "稀有怪刷新点")
                # P659：Ardo Dirtpaw（24 级 Rank 0，不算稀有）紧贴 Redridge 北侧点，拉任何一只都带来全簇；
                # 点 P659_R 码内有 MinLevel ≥ 队伍最低等级 +P659_GAP 的敌对怪刷新点就不选（沿用 _hostile_density，非稀有/非友方）
                if ps:
                    try:
                        _ml659 = _DOM_common_helpers._min_lvl(party) or _ctx.glv
                        _hi659 = [q for q in ps if _DOM_logistics_bags_bank._hostile_density(m.map, q, _B.P659_R, _ml659 + _B.P659_GAP) > 0]
                        if _hi659:
                            _INF.log_every(m.a, f"p659s:{n}", 300, f"[P659] 刷 {n} 的点 {[round(_hi659[0][0]), round(_hi659[0][1])]} "
                                      f"{_B.P659_R} 码内有 ≥{_ml659 + _B.P659_GAP} 级怪刷新点，不选这 {len(_hi659)} 个点")
                            ps = [q for q in ps if q not in _hi659]
                            if not ps:
                                _rej607.setdefault(n, "P659 高级怪刷新点")
                    except Exception as _ex659:   # noqa: BLE001
                        _INF.log_every(m.a, "p659err", 600, f"[P659] 选点判断出错：{repr(_ex659)[:100]}")
                # P625：目标点 200 码内 120 分钟 ≥3 人次死亡的点不选（Redridge Alpha/Basher 营一小时死 4 人次仍被选回）；
                # 队伍最低等级 ≥24 解除。共用 _recent_deaths_near（P176/P455 同一个死亡点查询）
                if ps and (_DOM_common_helpers._min_lvl(party) or _ctx.glv) < 24:
                    try:
                        # P625 重开：阈值改成 ≥2 人次 / 120 分钟（与 P600 的 ≥2 人次判据一致，原 ≥3 要死 3 人才挡，
                        # 22:35 选回 Basher 点时窗口内只有 1 人次）；再加 ≥3 人次 / 6 小时的长窗口（120 分钟窗口过期后又选回同一点）
                        # P841：按死者去重 + 不计溺水 / 水中死亡（同一人在水里连死两次挡掉了 Wetlands 唯一能打的 Mosshide 点）
                        _kw841 = dict(distinct=True, skip_water=True)
                        _hot = [q for q in ps if _DOM_common_helpers._recent_deaths_near(q[0], q[1], 7200, 200, **_kw841) >= 2
                                or _DOM_common_helpers._recent_deaths_near(q[0], q[1], 21600, 200, **_kw841) >= 3
                                # P696：加 48 小时长窗口（Blackrock Renegade 点 48 小时死 10 人次，最近一次 10 小时前，6 小时窗口漏掉）
                                or _DOM_common_helpers._recent_deaths_near(q[0], q[1], 172800, 200, **_kw841) >= 5
                                or _DOM_common_helpers._recent_deaths_near(q[0], q[1], 172800, 120, **_kw841) >= 3]
                        try:
                            _rel841 = [q for q in ps if q not in _hot and _DOM_common_helpers._recent_deaths_near(q[0], q[1], 7200, 200) >= 2]
                            if _rel841:
                                _INF.log_every(m.a, f"p841:{n}", 300, f"[P841] 刷 {n} 的点 {len(_rel841)} 个：200 码内 120 分钟 ≥2 次死亡但是同一人 / 溺水，不算死亡圈，保留")
                        except Exception:   # noqa: BLE001
                            pass
                        if _hot:
                            _INF.log_every(m.a, f"p625:{n}", 300, f"[P625] 刷 {n} 的点 {[round(_hot[0][0]), round(_hot[0][1])]} "
                                      f"200 码内 120 分钟 ≥2 / 6 小时 ≥3 / 48 小时 ≥5（120 码 ≥3）人次死亡，不选这 {len(_hot)} 个点")
                            ps = [q for q in ps if q not in _hot]
                            if not ps:
                                _rej607.setdefault(n, "P625 死亡点")
                    except Exception as _ex:   # noqa: BLE001
                        _INF.log_every(m.a, "p625err", 600, f"[P625] 判断出错：{repr(_ex)[:100]}")
                # P638：营地圈 30 分钟 ≥2 人次死亡触发撤退后，该圈 250 码内的刷怪点 6 小时不选
                try:
                    _cool638 = [c for c in party.__dict__.get("_p638_cool", []) if c[2] > time.time()]
                    if _cool638 and ps:
                        _n638 = len(ps)
                        ps = [q for q in ps if not any(_lib.dist(q, c[:2]) <= c[3] for c in _cool638)]
                        if len(ps) < _n638:
                            _INF.log_every(m.a, f"p638spot:{n}", 300, f"[P638] 刷 {n} 的点有 {_n638 - len(ps)} 个在冷却圈内，不选")
                        if not ps:
                            _rej607.setdefault(n, "P638 冷却圈")
                except Exception as _ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p638err", 600, f"[P638] 选点过滤出错：{repr(_ex)[:100]}")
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
        known = spots(_ctx.glv - 1, _ctx.glv + 2, lambda q: _lib.dist(q, m.pos) < _B.GRIND_TRIP
                      or _lib.dist(q, party.anchor) < _B.ZONE_RADIUS)
        if crowd_rej:
            # P125 第 2 条：记下刚跳过的密集点，DENSE_KEEP_S 内集火选怪 / 走近都排除这附近的怪
            _now = time.time()
            ds = [d for d in party.__dict__.get("_dense_spots", []) if _now - d[2] < _B.DENSE_KEEP_S]
            for q, c in crowd_rej.values():
                if not any(_lib.dist(q, d) < 5 for d in ds):
                    ds.append((q[0], q[1], _now))
            party._dense_spots = ds[-40:]
            _INF.log_every(m.a, "grindcrowd", 300, "[选点] 无任务刷怪跳过密集点：" + "，".join(
                f"{n} {[round(v) for v in q[:2]]} {_B.CROWD_R} 码内 {c} 只" for n, (q, c) in list(crowd_rej.items())[:4])
                + f"（{'没有治疗' if crowd_lim == 1 else '有治疗'}上限 {crowd_lim}）")
        if not known and _ctx.low:
            return _DOM_common_helpers._took(_DOM_questing_quests.hunt(m, party, T.pick_target(_ctx.low, _ctx.ents, m.pos)))
        known = known or spots(_ctx.glv - 2, _ctx.glv + 1, lambda q: _lib.dist(q, party.anchor) < _B.ZONE_RADIUS)
        if not known:
            # P607 重做（上次只加诊断和 P457 计数，47 次命中仍 15–17 分钟/小时无目标）：world 点滤光后用 DB 刷新点再选一遍
            try:
                known = spots(_ctx.glv - 1, _ctx.glv + 2, lambda q: _lib.dist(q, m.pos) < _B.GRIND_TRIP
                              or _lib.dist(q, party.anchor) < _B.ZONE_RADIUS, use_db=True)
                if known:
                    _INF.log_every(m.a, "p607db", 300, f"[P607] world 的点都被滤掉，改用 DB 刷新点：{'/'.join(k[0] for k in known[:4])}")
            except Exception as _ex:   # noqa: BLE001
                _INF.log_every(m.a, "p607err", 600, f"[P607] DB 刷新点兜底出错：{repr(_ex)[:100]}")
        if not known:
            # P839：同级窗口 600 码内全空时，试低 2–4 级的点（Thelsamar 南的 Young Threshadon 19–20 级），不去 2500 码远点过卡点
            try:
                _near839 = lambda q: _lib.dist(q, m.pos) < _B.GRIND_TRIP   # noqa: E731
                known = spots(_ctx.glv - 4, _ctx.glv - 2, _near839) or spots(_ctx.glv - 4, _ctx.glv - 2, _near839, use_db=True)
                # 09:42–09:43 Young Threshadon 点在湖里，Linyeshthree / Linyeshfive 溺水死亡；水中刷新的怪不进低级兜底（Young Threshadon 写死），
                # 冷却过的怪名 30 分钟内整种不选（原来只按 200 码聚类，换到同一片湖的另一个点就绕过了冷却）
                _cn839 = {c[3] for c in party.__dict__.get("_p839_cool", []) if c[2] > time.time() and len(c) > 3}
                known = [(n, ps) for n, ps in known if n not in _cn839 and n not in _B.P839_WATER_MOBS]
                if known:
                    _INF.log_every(m.a, "p839low", 300, f"[P839] 同级点 {_B.GRIND_TRIP} 码内全被滤掉，改刷低 2–4 级的怪：{'/'.join(k[0] for k in known[:4])}")
            except Exception as _ex:   # noqa: BLE001
                _INF.log_every(m.a, "p839err", 600, f"[P839] 低级点兜底出错：{repr(_ex)[:100]}")
        if not known:
            # P752：600/450 圈和 DB 兜底都空时，放宽到 P752_FAR_R 码找更远的同级点（其余过滤照旧），能飞就飞过去再走近；
            # 选中后清 P214 的「全队探索」计数，不让 P214 把整队赶去路线点
            try:
                _far752 = lambda q: _lib.dist(q, m.pos) < _B.P752_FAR_R   # noqa: E731
                _c752 = spots(_ctx.glv - 1, _ctx.glv + 2, _far752) or spots(_ctx.glv - 1, _ctx.glv + 2, _far752, use_db=True)
                _c752 = [(n, [q for q in ps if not _p752_bad_route(m, party, q, _ctx.glv)]) for n, ps in _c752]
                _c752 = [(n, ps) for n, ps in _c752 if ps]
                if _c752:
                    known = _c752
                    party._p214_hist = []
                    _INF.log_every(m.a, "p752", 300, f"[P752] {_B.GRIND_TRIP} 码内没有可选点，放宽到 {_B.P752_FAR_R} 码："
                              f"{'/'.join(k[0] for k in known[:4])}（最近 {round(min(_lib.dist(m.pos, p) for _n, _ps in known for p in _ps))} 码）")
            except Exception as _ex:   # noqa: BLE001
                _INF.log_every(m.a, "p752err", 600, f"[P752] 远点兜底出错：{repr(_ex)[:100]}")
        known = _p945_filter(m, party, known)   # P945：兜底选点加距离上限 + 水域死亡点过滤；滤光后走下面 P607 的换区
        if not known:   # P607：选点全被滤掉时留一行诊断（每 60 秒），写明每种怪被哪一步拒
            # P689：在主城里每轮都没有可选点（出城由 leave_capital 处理），诊断降到 10 分钟一条
            _INF.log_every(m.a, "p607diag", 600 if in_capital(m) else 60, f"[P607] 无任务刷怪：没有可选点，逐种怪被拒原因 "
                      f"{dict(list(_rej607.items())[:8])}，密集点拒绝 "
                      f"{ {k: v[1] for k, v in list(crowd_rej.items())[:5]} }，10 分钟不选点 {len(_ctx.bad)} 个")
            # P664 c)：同片 400 码 60 分钟 ≥4 人次死亡且没有圈外可选点 → 全队回城 30 分钟只做城内事务；到期再试一次，再死继续留城
            try:
                if _DOM_party_regroup._p664_hold(m, party):
                    return True
            except Exception as _ex:   # noqa: BLE001
                _INF.log_every(m.a, "p664err", 600, f"[P664] 留城判断出错：{repr(_ex)[:100]}")
            # P607：连续 3 分钟没有可选点，不再每轮落到「全队探索」：按落空走 region_fallback 换区（每 60 秒最多一次）
            try:
                _t0 = party.__dict__.get("_p607_nok") or time.time()
                party._p607_nok = _t0
                if time.time() - _t0 >= 180 and time.time() - getattr(party, "_p607_rf", 0) >= 60:
                    party._p607_rf = time.time()
                    _lib.log(m.a, f"[P607] 连续 {round((time.time() - _t0) / 60)} 分钟没有可选刷怪点，按整片落空处理，换区")
                    if region_fallback(m, party, m.pos[0], m.pos[1], _ctx.glv):
                        party._p607_nok = None
                        return True
            except Exception as _ex:   # noqa: BLE001
                _INF.log_every(m.a, "p607err", 600, f"[P607] 出错：{repr(_ex)[:100]}")
        else:
            party._p607_nok = None
        if known:
            # P125 重开第 2 条：18:06:30 跳过 Tunnel Rat Kobold / Forager 密集点后又选了同一片的 Tunnel Rat Vermin。
            # crowd_rej 只按同一种怪算，这里不分怪名去掉跳过的密集点 DENSE_EXCL_R 码内的点
            _dn = time.time()
            _ds = [d for d in party.__dict__.get("_dense_spots", []) if _dn - d[2] < _B.DENSE_KEEP_S]
            if _ds:
                _k2 = [(n, [q for q in ps if not any(_lib.dist(q, d) <= _B.DENSE_EXCL_R for d in _ds)]) for n, ps in known]
                _k2 = [(n, ps) for n, ps in _k2 if ps]
                if len(_k2) < len(known):
                    _INF.log_every(m.a, "grinddense", 300, "[选点] 无任务刷怪排除密集点旁的怪："
                              + "，".join(n for n, _ in known if n not in {k for k, _ in _k2})[:200])
                known = _k2
        if known:
            name, pts = min(known, key=lambda k: min(_lib.dist(m.pos, p) for p in k[1]))
            p = min(pts, key=lambda q: _lib.dist(m.pos, q))
            if _lib.dist(m.pos, p) > _B.GRIND_TRIP:
                # P110 第 2 条：14:37 「全队去刷 Stonesplinter Trogg（1486 码）」时法师在 1400 码外，战士一个人走过去被打死
                strag = [f.name for f in party.followers if f.st.get("pos")
                         and _lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 100]
                try:     # P807：[等人] 已 expired 后队长继续行动，却在这里无限期「先等全队到齐」（22:07–22:19 反复等 12 分钟）。
                    # 离队长 >600 码的人已在走追队飞行 / P530 放行流程，不再拦出发；其余人和 [等人] / P468 / P642 共用 P693 累计计时，满上限不再等
                    _far807 = [f for f in party.followers if f.st.get("pos") and f.name in strag
                               and _lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > _CONST.P807_FETCH_D]
                    if _far807:
                        strag = [n for n in strag if n not in {f.name for f in _far807}]
                        _INF.log_every(m.a, "p807gw1", 120, f"[P807] 出发前集合不等 >{_CONST.P807_FETCH_D} 码外的 {'/'.join(f.name for f in _far807)}（他们走追队飞行 / P530 放行），队长照常出发去刷 {name}")
                    if strag and _DOM_party_regroup._p693_depart_expired(m, party, "出发前集合"):
                        _INF.log_every(m.a, "p807gw2", 120, f"[P807] 出发前集合已和 [等人] 共用累计满 {_B.P693_DEPART_MAX} 秒，不再等 {'/'.join(strag)}，去刷 {name}")
                        strag = []
                except Exception as _ex807:   # noqa: BLE001
                    _INF.log_every(m.a, "p807gwerr", 600, f"[P807] 出发前集合等待判断出错：{repr(_ex807)[:100]}")
                if strag:
                    _INF.log_every(m.a, f"grindwait:{name}", 120, f"去刷 {name} 要走 {round(_lib.dist(m.pos, p))} 码，"
                              f"{'/'.join(strag)} 离队长超过 100 码，先等全队到齐再出发")
                    time.sleep(2)
                    return True
                try:   # P752：远点先看能不能坐飞行点过去（maybe_fly 自带省路程判断），落地后下一轮再走近
                    if maybe_fly(m, party, p):
                        _INF.log_every(m.a, "p752fly", 120, f"[P752] 去刷 {name}（{round(_lib.dist(m.pos, p))} 码）先飞行")
                        return True
                except Exception as _ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p752err", 600, f"[P752] 飞行判断出错：{repr(_ex)[:100]}")
            if _lib.dist(m.pos, p) > 30:
                # P457：路线穿过 WET_NOGO 框（18:28:01 绕行路线仍穿框）就把这个点记 10 分钟不可选，下一轮换点
                try:
                    if _route_through_wet(m, p):
                        _ctx.bad[(round(p[0]), round(p[1]))] = time.time() + 600
                        _INF.log_every(m.a, f"p457:{name}", 300, f"[P457] 去刷 {name} {[round(p[0]), round(p[1])]} 的路线穿过 Lake Everstill 框（WET_NOGO），这个点 10 分钟不选")
                        # P607：3 分钟内 ≥3 次选点被挡，不再只 sleep 1 秒，按落空走 region_fallback 换区
                        _h607 = [t for t in party.__dict__.get("_p607_hist", []) if time.time() - t < 180]
                        _h607.append(time.time())
                        party._p607_hist = _h607
                        if len(_h607) >= 3:
                            party._p607_hist = []
                            _lib.log(m.a, f"[P607] 3 分钟内 {len(_h607)} 次选点被 P457 挡，按落空处理，换区")
                            if region_fallback(m, party, p[0], p[1], _ctx.glv):
                                return True
                            party.grind_center = None
                            party.explore_r = 60
                        time.sleep(1)
                        return True
                except Exception as _ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p607err", 600, f"[P607] 出错：{repr(_ex)[:100]}")
                # P643：22:51 / 23:05 两次去刷 Dire Condor 都沿湖西岸走，14 分钟队长死 2 次；原来只有个人事务行程查 _p590_route_risk，
                # 这里选点后也查「队长 → 点」路线 150 码内 2 小时死亡点 / 高级怪，险就这个点 30 分钟不选，下一轮换点（全丢才落到原地刷 / 换区）
                try:
                    _hz643 = party._p590_route_risk(name, p)
                    if _hz643:
                        _ctx.bad[(round(p[0]), round(p[1]))] = time.time() + 1800
                        _INF.log_every(m.a, f"p643:{name}", 120, f"[P643] 去刷 {name} {[round(p[0]), round(p[1])]} 的路线{_hz643}，这个点 30 分钟不选，换点")
                        time.sleep(1)
                        return True
                except Exception as _ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p643err", 600, f"[P643] 选点路线检查出错：{repr(_ex)[:100]}")
                _INF.log_every(m.a, f"grind:{name}", 60, f"无任务，全队去刷 {name}（{round(_lib.dist(m.pos, p))} 码，{[round(p[0]), round(p[1])]}）")
                party.grind_center = None
                _t643 = time.time()
                _pos839 = m.pos
                _p642_walk(m, party, p)    # P642：长途分段走，队员落后 >300 码就等（原来一个 goto 走 150 秒不回头看）
                # P839：这趟没走动（绕行全否决 / goto 走不出去）累计 3 次，这个目标（200 码聚类）冷却 30 分钟；走动 ≥30 码清零
                try:
                    m.status()
                    _k839 = (name, round(p[0] / 200), round(p[1] / 200))
                    _f839 = party.__dict__.setdefault("_p839_fail", {})
                    if _lib.dist(_pos839, m.pos) < 30:
                        # 11:05–11:23 队长卡在 (-4718,-2432,z430) 山坡，每个目标 3 次失败后换下一个，8 个目标轮着试，18 分钟 0 战斗：
                        # 同一位置（60 码内）10 分钟内累计 ≥6 次没走动（不分目标），调 unstuck 脱离卡点，每 2 分钟最多一次
                        _h839 = [h for h in party.__dict__.get("_p839_pos", []) if time.time() - h[2] < 600
                                 and _lib.dist(h[:2], m.pos) < 60] + [(m.pos[0], m.pos[1], time.time())]
                        party._p839_pos = _h839[-20:]
                        if len(_h839) >= 6 and time.time() - getattr(party, "_p839_us", 0) > 120:
                            party._p839_us = time.time()
                            party._p839_pos = []
                            _r839 = m.a.call("unstuck")
                            _lib.log(m.a, f"[P839] 同一位置 {[round(m.pos[0]), round(m.pos[1])]} 10 分钟内 {len(_h839)} 次没走动（换了多个目标），调 unstuck：{str(_r839)[:100]}")
                        _f839[_k839] = _f839.get(_k839, 0) + 1
                        if _f839[_k839] >= 3:
                            _f839[_k839] = 0
                            party._p839_cool = [c for c in party.__dict__.get("_p839_cool", []) if c[2] > time.time()] \
                                + [(p[0], p[1], time.time() + 1800, name)]
                            party.grind_center = None
                            _lib.log(m.a, f"[P839] 目标 {name} {[round(p[0]), round(p[1])]} 连续失败 3 次，冷却 30 分钟，换别的刷怪点")
                    else:
                        _f839[_k839] = 0
                except Exception as _ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p839err2", 600, f"[P839] 失败计数出错：{repr(_ex)[:100]}")
                # P643：P556 / P510 拒绝一段（记 party._trip_abort）后原来没换目标，40 秒后继续走到岸边；这里把该点 30 分钟不选
                try:
                    _ab643 = getattr(party, "_trip_abort", None)
                    if _ab643 and _ab643[0] >= _t643:
                        _ctx.bad[(round(p[0]), round(p[1]))] = time.time() + 1800
                        party.grind_center = None
                        _INF.log_every(m.a, f"p643ab:{name}", 60, f"[P643] 去刷 {name} 的路上被拒绝一段（{_ab643[1]}），这个点 30 分钟不选，换目标")
                except Exception as _ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p643err2", 600, f"[P643] 拒绝后换目标出错：{repr(_ex)[:100]}")
                return True
            # P86：60 码外有同级怪（被 PULL_MAX 过滤掉）就走近，不算这个点落空
            if _DOM_combat_hunting._approach_far(m, party, _ctx.raw_ents, _ctx.ents,
                             lambda e: _ctx.glv - 1 <= (e.get("level") or 0) <= min(_ctx.glv + 2, _ctx.glv + getattr(
                                 RC.book(party), "MOB_LEVEL_ABOVE", 2)), name):
                return True
            # P86 重开第 1 条：01:22:58 / 01:23:18 诊断里「符合的怪 1 只（37 码）、过滤后 2」还判没有怪——
            # 有需求任务时 good 只有一半概率被打（上面的 random），这里到了刷怪点就一定打，不判落空
            if _ctx.good:
                _lib.log(m.a, f"{name} 刷怪点附近有 {len(_ctx.good)} 只同级怪，直接打")
                return _DOM_common_helpers._took(_DOM_questing_quests.hunt(m, party, T.pick_target(_ctx.good, _ctx.ents, m.pos)))
            # P21：到了已知刷怪点，60 码内却没有合适的怪：这个点 10 分钟不来，在它附近探索
            _ctx.bad[(round(p[0]), round(p[1]))] = time.time() + 600
            party.grind_center = (p[0], p[1], p[2] if len(p) > 2 and p[2] is not None else m.pos[2])
            _lib.log(m.a, f"{name} 刷怪点 {[round(v) for v in p[:2]]} 没有怪，10 分钟内换别的点，先在附近找")
            # P24：同一片 100 码内 10 分钟里落空 2 个点 → 整片 10 分钟不来（这些点共享同一批怪），
            # 下一个点从 150 码外选，也不在这片探索
            now = time.time()
            miss = [q for q in party.__dict__.get("_spot_miss", []) if now - q[2] < 600]
            miss.append((p[0], p[1], now))
            party._spot_miss = miss
            near_miss = [q for q in miss if _lib.dist(q, p) < 100]
            if len(near_miss) >= 2:
                cx = sum(q[0] for q in near_miss) / len(near_miss)
                cy = sum(q[1] for q in near_miss) / len(near_miss)
                party._bad_areas = areas + [(cx, cy, now + 600)]
                party._spot_miss = [q for q in miss if _lib.dist(q, (cx, cy)) >= 100]
                party.grind_center = None
                party.explore_r = 60
                _lib.log(m.a, f"附近 {len(near_miss)} 个刷怪点都没怪，整片区域 ({round(cx)}, {round(cy)}) "
                         f"10 分钟内不来，去 {_B.AREA_AVOID} 码外的同级点")
                region_fallback(m, party, cx, cy, _ctx.glv)
                return True
    elif _ctx.low and random.random() < 0.5:
        return _DOM_common_helpers._took(_DOM_questing_quests.hunt(m, party, T.pick_target(_ctx.low, _ctx.ents, m.pos)))
    ra = party.route_area
    if ra and ra.get("x") is not None:
        # P499：搜索中心落在 WET_NOGO 湖框、focus 任务目标在湖底、或 80 码内 ≥2 个近期死亡点：清 route_area，改走下面的刷怪兜底
        _p499 = None
        try:
            if T.in_wet_water(m.map, (ra["x"], ra["y"], ra["z"]) if ra.get("z") is not None else (ra["x"], ra["y"])):   # P579
                _p499 = "目标区在湖框内"
            elif _ctx.qid and _DOM_questing_quests._quest_underwater(m, _ctx.qid):
                _p499 = "任务目标在湖底"
            else:
                _h499 = sum(1 for d in _danger0.death_spots(m.map) if _lib.dist(d, (ra["x"], ra["y"])) <= 80)
                if _h499 >= 2:
                    _p499 = f"目标区 80 码内有 {_h499} 个近期死亡点"
        except Exception:   # noqa: BLE001
            _p499 = None
        if _p499:
            party.route_area = None
            ra = None
            _INF.log_every(m.a, "p499", 600, f"[P499] 不在目标区域内搜索：{_p499}，改刷同级怪")
    if ra and ra.get("x") is not None:
        x, y, z = _B.explore_point((ra["x"], ra["y"], ra.get("z") or m.pos[2]), ra.get("radius") or 60)
        _lib.log(m.a, f"在目标区域内搜索 ({round(x)}, {round(y)})")
        _B.goto(m.a, x, y, z, tol=8, timeout=60)
        return True
    gc = getattr(party, "grind_center", None)               # P21：刷怪点落空时在那附近探索
    if gc and party.explore_r >= 120:
        # P24：探索半径到上限还没找到怪：这片放弃 10 分钟，换回 anchor 附近探索
        party._bad_areas = party.__dict__.get("_bad_areas", []) + [(gc[0], gc[1], time.time() + 600)]
        party.grind_center = gc = None
        party.explore_r = 60
        _lib.log(m.a, "原刷怪区域探索到 120 码仍没有怪，这片 10 分钟内不再来，回 anchor 附近探索")
    if in_capital(m) and _DOM_combat_hunting.leave_capital(m, party, _ctx.glv):      # P61：主城里没有怪，不在城里探索
        return True
    _stuck_area(party)
    try:                                                    # P668：留城计时中 / 满足留城条件时，兜底探索也不出门（原来只有「没有可选点」分支查）
        if _DOM_party_regroup._p664_hold(m, party):
            return True
    except Exception as _ex:   # noqa: BLE001
        _INF.log_every(m.a, "p664err", 600, f"[P664] 留城判断出错：{repr(_ex)[:100]}")
    areas = [a for a in party.__dict__.get("_bad_areas", []) if a[2] > time.time()]
    _ok = False
    _wet = 0
    _dead = 0                                               # P645
    for _try in range(6):                                   # P61 第 2 条：避开卡过的地方
        x, y, z = _B.explore_point(gc if gc and _lib.dist(gc, m.pos) < _B.GRIND_TRIP else party.anchor, party.explore_r)
        if _DOM_common_helpers._gave_up((x, y)):      # P750：30 码内 15 分钟已 ≥3 次 path unreachable 的点不选（goto 必然放弃，原来每秒换相邻点再选）
            _INF.log_every(m.a, "p750", 120, f"[P750] 探索点 ({round(x)}, {round(y)}) 30 码内 15 分钟 ≥{_lib.UNREACH_N} 次 path unreachable，重选")
            continue
        if not _through_stuck(m.pos, (x, y)) and not any(_lib.dist((x, y), (a[0], a[1])) < _DOM_combat_hunting._area_r(a) for a in areas):
            _ok = True
            # 用户 2026-11-25 17:24：「全队探索」选的 (-9352,-2592) → (-9257,-2442) 都在 Redridge 湖框里，
            # 全队下水被 Murloc 围死 5 人次。探索点（以及每次只走 60 码的中间点）落在湖框里就重选
            _hx, _hy = x, y
            if _lib.dist(m.pos, (x, y)) > 60:
                _f = 60 / _lib.dist(m.pos, (x, y))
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
                if (_DOM_common_helpers._min_lvl(party) or _ctx.glv) < 24 and (_DOM_common_helpers._recent_deaths_near(x, y, 7200, 200, **_kw841) >= 2
                                                      or _DOM_common_helpers._recent_deaths_near(x, y, 21600, 200, **_kw841) >= 3
                                                      or _DOM_common_helpers._recent_deaths_near(x, y, 172800, 200, **_kw841) >= 5     # P696：48 小时长窗口
                                                      or _DOM_common_helpers._recent_deaths_near(x, y, 172800, 120, **_kw841) >= 3):
                    _ok = False
                    _dead += 1
                    _INF.log_every(m.a, "p645", 300, f"[P645] 探索点 ({round(x)}, {round(y)}) 在死亡聚集圈内（200 码 120 分钟 ≥2 人次），重选")
                    continue
            except Exception as _ex:   # noqa: BLE001
                _INF.log_every(m.a, "p645err", 600, f"[P645] 探索点死亡圈判断出错：{repr(_ex)[:100]}")
            # P648：探索点（或 60 码中间点）落在静态 CAMP_ZONES / P649 动态圈内也重选（原来只查死亡聚集，
            # 队伍在 Blackrock 营圈里「全队探索」20 分钟、14 次 12 次在圈内）
            try:
                if _DOM_survival_death_retreat._in_camp_zone(m.map, (x, y, z)) or _DOM_survival_death_retreat._in_camp_zone(m.map, (_hx, _hy)):
                    _ok = False
                    _dead += 1
                    _INF.log_every(m.a, "p648", 300, f"[P648] 探索点 ({round(x)}, {round(y)}) 在营地危险圈内，重选")
                    continue
            except Exception as _ex:   # noqa: BLE001
                _INF.log_every(m.a, "p648err", 600, f"[P648] 探索点营地圈判断出错：{repr(_ex)[:100]}")
            break
    if not _ok and not _dead:                               # P645：6 次都被卡点/坏区拒掉时上面的圈检查被跳过，最后一个点仍要查，落圈内就按 _dead 处理（不 goto）
        try:
            if (_DOM_survival_death_retreat._in_camp_zone(m.map, (x, y, z))
                    or ((_DOM_common_helpers._min_lvl(party) or _ctx.glv) < 24 and (_DOM_common_helpers._recent_deaths_near(x, y, 7200, 200, distinct=True, skip_water=True) >= 2    # P841
                                                           or _DOM_common_helpers._recent_deaths_near(x, y, 21600, 200, distinct=True, skip_water=True) >= 3))):
                _dead += 1
                _INF.log_every(m.a, "p645b", 300, f"[P645] 6 次选点都被卡点/坏区拒，最后一个点 ({round(x)}, {round(y)}) 在营地/死亡圈内，不探索")
        except Exception as _ex:   # noqa: BLE001
            _INF.log_every(m.a, "p645err", 600, f"[P645] 兜底点圈判断出错：{repr(_ex)[:100]}")
    if not _ok and _wet >= 3 and _explore_dry_fallback(m):   # P387：6 次选点里 ≥3 次落水
        return True
    if not _ok and _stuck_escape(m, party, _ctx.glv):            # P95 第 2 条
        return True
    if not _ok and _dead:                                   # P645：6 次选点最后一个仍落死亡圈：不探索，走回旱地点或原地不动
        try:                                                # P664 a)：兜底探索点全在圈内：改回城内待命（不再原地站在圈边）
            _h = party.home
            _INF.log_every(m.a, "p664a", 300, f"[P664] 兜底探索点在 CAMP/冻结/死亡圈内（{_dead} 次），改留城")
            if _dead >= 3 and time.time() >= getattr(party, "_p664_until", 0):    # P668 b)：6 次里 ≥3 次落圈内，启动留城计时（原来每轮重选，不留城）
                party._p664_until = time.time() + 1800
                _lib.log(m.a, f"[P668] 探索 6 次有 {_dead} 次落在圈内、{_wet} 次落水，没有圈外可探索的点，全队留城 30 分钟")
            if _h and _lib.dist(m.pos, _h) > 60:
                # P996：起点已在营地 / 冻结圈内（11:27 起点在 Cursed 营 82 码内，整段路线被 nav 交给 P402 绕进营中心）：先走到圈外最近点再整段赶路
                _xp = _p996_exit_point(m.map, m.pos)
                if _xp:
                    _INF.log_every(m.a, "p996exit", 60, f"[P996] 留城起点在营地/冻结圈内，先走到圈外 ({round(_xp[0])},{round(_xp[1])}) 再赶路")
                    _B.goto(m.a, _xp[0], _xp[1], m.pos[2], tol=20, timeout=60)
                    return True
                _B.goto(m.a, _h[0], _h[1], _h[2] if len(_h) > 2 else m.pos[2], tol=30, timeout=120)
                return True
        except Exception as _ex:   # noqa: BLE001
            _INF.log_every(m.a, "p664err2", 600, f"[P664] 留城出错：{repr(_ex)[:100]}")
        if not _explore_dry_fallback(m):
            _INF.log_every(m.a, "p645stay", 300, f"[P645] 6 次探索选点有 {_dead} 次落死亡圈，这次不探索")
        return True
    if not _ok and _wet:
        _INF.log_every(m.a, "explore_wet", 300, "[探索] 6 次选点都落在 Redridge 湖框里，这次不探索（不下水）")
        return True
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
            if _rp is not None and _lib.dist(m.pos, _rp) > 800:
                party._p214_t = time.time()
                party._p214_hist = []
                _lib.log(m.a, f"[P214] 10 分钟「全队探索」{len(_eh)} 次没有进展，路线位置 {[round(_rp[0]), round(_rp[1])]} "
                         f"离队伍 {round(_lib.dist(m.pos, _rp))} 码，整队赶过去")
                party.anchor = (_rp[0], _rp[1], _rp[2] or m.pos[2])
                party.explore_r = 60
                party.grind_center = None
                if not _DOM_common_helpers.maybe_hearth(m, party, _rp):
                    # P748：目的地在地铁另一侧（Menethil 在 IF 侧）而地铁放行不了（或冷却中），陆路要穿 Burning Steppes / Searing Gorge
                    # （59 级区），不发长途陆路赶路，回本地刷怪
                    import tram as _tram
                    _sa, _sb = _tram.side(m.pos), _tram.side(_rp)
                    if _sa and _sb and _sa != _sb and (not _tram.allowed(party, m.pos, _rp)
                                                       or time.time() < getattr(party, "_tram_park", 0)):
                        _lib.log(m.a, f"[P748] [P214] 过不去，不赶：目的地在{_sb}侧、队伍在{_sa}侧，地铁不可用，陆路要穿高等级区")
                        return True
                    _B.goto(m.a, _rp[0], _rp[1], _rp[2] or m.pos[2], tol=15, timeout=300)
                return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p214err", 600, f"[P214] 判断出错：{repr(ex)[:100]}")
    party.explore_r = min(party.explore_r + 15, 120)        # 探索半径最大 120 码
    hop = _lib.dist(m.pos, (x, y))
    if hop > 60:                                            # 每次只走一小段，等队员跟上
        f = 60 / hop
        x, y = m.pos[0] + (x - m.pos[0]) * f, m.pos[1] + (y - m.pos[1]) * f
    try:                                                    # P668 c)：最终要 goto 的点（含缩短后的中间点）再过一次营地 / 冻结圈
        if _DOM_survival_death_retreat._in_camp_zone(m.map, (x, y, z)):
            _INF.log_every(m.a, "p668c", 300, f"[P668] 全队探索的最终目标点 ({round(x)}, {round(y)}) 在营地/冻结圈内，不 goto，回据点待命")
            _h = party.home
            if _h and _lib.dist(m.pos, _h) > 60:
                _xp = _p996_exit_point(m.map, m.pos)     # P996：同上，起点在圈内先出圈
                if _xp:
                    _INF.log_every(m.a, "p996exit", 60, f"[P996] 回据点起点在营地/冻结圈内，先走到圈外 ({round(_xp[0])},{round(_xp[1])}) 再赶路")
                    _B.goto(m.a, _xp[0], _xp[1], m.pos[2], tol=20, timeout=60)
                else:
                    _B.goto(m.a, _h[0], _h[1], _h[2] if len(_h) > 2 else m.pos[2], tol=30, timeout=120)
            else:
                time.sleep(2)
            return True
    except Exception as _ex:   # noqa: BLE001
        _INF.log_every(m.a, "p668err", 600, f"[P668] 最终点圈判断出错：{repr(_ex)[:100]}")
    _lib.log(m.a, f"全队探索 ({round(x)}, {round(y)}) 半径 {party.explore_r}")
    _B.goto(m.a, x, y, z, tol=8, timeout=60)
    return False


def _goto_then_ashore(m, pos, tol):
    """P616：12:51 灯塔赶路，队长放弃跟随后 gather 各自直走，goto 在水里被 P376/P506 停下（_swim_stop）后线程就结束，
    没人再跑 breath_guard，两人在 z -1.9 溺水（110 秒没任何日志）。goto 返回后人还在水里且头在水下，
    就在这个线程里继续跑 breath_guard 直到出水（最多 90 秒），再把控制权交回。"""
    _B.goto(m.a, *pos, tol=tol, timeout=60)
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
            _lib.log(m.a, "[P616] 上岸循环 90 秒仍在水里，交回")
        if time.time() - t0 > 1:
            _INF.log_every(m.a, "p616ash", 10, f"[P616] goto 后在水里，跑 breath_guard 上岸 {round(time.time() - t0)} 秒")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p616err", 60, f"[P616] 上岸循环出错：{repr(ex)[:100]}")


def _p830_trapped(pos, r=800):
    """P830：pos 在山体里（z>480，铁炉堡）且 r 码内有 z>480 的永久卡点（n≥3）：步行出城是死路，飞行规划不能按直线 / 步行路程判走路。"""
    try:
        if not pos or len(pos) < 3 or (pos[2] or 0) <= 480:
            return None
        for s in _lib.perm_stuck_spots():
            if s[2] > 480 and _lib.dist(pos[:2], s[:2]) <= r:
                return s
    except Exception:   # noqa: BLE001
        pass
    return None


def _p958_next_hop(party, fms, c, dest):
    """P958：c 本身离目的地 ≤2500 码不够时（Menethil → Gryth → Dungar（2652 码）→ Thor），看 c 的航线缓存里有没有离目的地 ≤2500 码、
    不在山体内的飞行点 d（最多三段）。返回 d 或 None；缓存没读过就返回 None（降级成原规则，不阻止别的选择）。"""
    try:
        here = lambda f: (f["x"], f["y"], f["z"])  # noqa: E731
        _dl = party.__dict__.get("_fp_dests_long", {}).get(c["npc"])
        if not _dl or time.time() - _dl[0] > 12 * 3600:
            return None
        return next((f for f in fms if f is not c and party.fp_node.get(f["npc"]) in _dl[1]
                     and _lib.dist(here(f), dest) <= 2500 and not _p830_trapped(here(f))), None)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(getattr(getattr(party, "leader", None), "a", None), "p958hoperr", 300, f"[P958] 三段飞行检查出错：{repr(ex)[:80]}")
        return None


def in_capital(m):
    return (m.st.get("zone") or "") in _B.CAPITAL_ZONES


def _bind_new_hub_raw(m, party):  # 原来叫 bind_new_hub，被第 12249 行的同名包装覆盖；包装通过这个名字调它
    """P58：到了新据点（离现在炉石点 >800 码）而旅店老板在 250 码内时，主动走过去绑炉石，
    不要求 60 码内正好看见他（A 在 Sentinel Hill、B 在 Loch Modan 都没绑上）。
    P91：只在练级区据点绑（_is_work_hub）。"""
    if any(x.st.get("combat") for x in party.members):
        return False
    tried = party.__dict__.setdefault("_inn_try", {})
    for hub, name, mp, pos in _B._INNS:
        if mp != m.map or name == party.home_name or _lib.dist(m.pos, pos) > INN_HUB_R:
            continue
        if hub in _B.CAPITAL_ZONES or name in _B.CAPITAL_INNS:
            continue
        if party.home and _lib.dist(party.home, pos) < INN_NEW_HUB:
            continue
        if not _DOM_logistics_bags_bank._is_work_hub(party, pos):
            _INF.log_every(m.a, f"innskip:{name}", 1800, f"路过 {hub}（不是练级区据点），不在 {name} 绑炉石")
            continue
        if time.time() - tried.get(name, 0) < 1800:
            continue
        tried[name] = time.time()
        _lib.log(m.a, f"到了新据点 {hub}，先去 {name} 绑炉石（{round(_lib.dist(m.pos, pos))} 码）")
        res = party.at_npc(name, pos, lambda mem, ent: mem.a.call("set_home", target=ent["id"]))
        if res and any(res.values()):
            res = _bind_missing(party, name, pos, res, "绑定")
        _lib.log(m.a, "绑定结果:", {k: str(v)[:40] for k, v in res.items()})
        if res and any(res.values()):
            party.home, party.home_name = list(pos), name
            party.save()
        return True
    return False


def _bind_inn_raw(m, party, ents):  # 原来叫 bind_inn，被第 12259 行的同名包装覆盖；包装通过这个名字调它
    """When the group is at an inn we're not bound to, everyone sets home there."""
    inns = [e for e in ents if e.get("kind") == "npc" and "innkeeper" in (e.get("roles") or [])
            and e["distance"] < 60]
    if not inns or inns[0]["name"] == party.home_name:
        return bind_new_hub(m, party)
    if inns[0]["name"] in _B.CAPITAL_INNS or in_capital(m):
        return False                          # P60：主城旅店不绑
    inn = inns[0]
    if party.home and _lib.dist(party.home, inn["pos"]) >= INN_NEW_HUB and not _DOM_logistics_bags_bank._is_work_hub(party, inn["pos"]):
        return False                          # P91：路过别的据点（去训练师等）不绑
    _lib.log(m.a, f"全队在 {inn['name']} 处绑定炉石")
    res = party.at_npc(inn["name"], inn["pos"],
                       lambda mem, ent: mem.a.call("set_home", target=ent["id"]))
    if res and any(res.values()):
        res = _bind_missing(party, inn["name"], inn["pos"], res, "绑定")
    _lib.log(m.a, "绑定结果:", {k: str(v)[:40] for k, v in res.items()})
    party.home, party.home_name = list(inn["pos"]), inn["name"]
    party.anchor = tuple(inn["pos"])          # new hub → search around here
    party.explore_r = 60
    party.save()
    return True


def _lt_work(m, party):
    """拆成 7 段（_lt_work_orders, _lt_work_chores, _lt_work_look, _lt_work_route, _lt_work_focus, _lt_work_grind, _lt_work_explore），按顺序跑；本 tick 的共用变量在 party._ltc。"""
    if _DOM_questing_quests._lt_work_orders(m, party):
        return True
    if _DOM_logistics_bags_bank._lt_work_chores(m, party):
        return True
    if _DOM_questing_quests._lt_work_look(m, party):
        return True
    if _DOM_questing_quests._lt_work_route(m, party):
        return True
    if _DOM_questing_quests._lt_work_focus(m, party):
        return True
    if _DOM_combat_hunting._lt_work_grind(m, party):
        return True
    if _lt_work_explore(m, party):
        return True
    return False


def _p996_exit_point(map_id, here, margin=25):
    """P996：here 在营地 / 冻结圈内时，返回圈外最近点（圈心 → here 方向延伸到半径 + margin）；不在圈内或找不到返回 None。"""
    try:
        if map_id != 0 or not _DOM_survival_death_retreat._in_camp_zone(map_id, here[:2]):
            return None
        for c, r in list(_B.CAMP_ZONES) + _DOM_survival_death_retreat._p649_zones():
            d = _lib.dist(here[:2], c)
            if d <= r:
                ux, uy = ((here[0] - c[0]) / d, (here[1] - c[1]) / d) if d > 1 else (1.0, 0.0)
                q = (c[0] + ux * (r + margin), c[1] + uy * (r + margin))
                if not _DOM_survival_death_retreat._in_camp_zone(map_id, q):
                    return q
        return None
    except Exception:   # noqa: BLE001
        return None


def _p802_deeper(map_id, here, w):
    """P802：绕行点 w 和自己 here 都在同一个营地 / 冻结圈内，且 w 比 here 更靠近圈心（往圈里面走）时返回 True。
    原 _lw_detour 只在「自己在圈外、绕行点在圈内」时换点，已经在圈边的人绕到更深处照走（16:19:29 a3 在圈内被 P402 放行、16:20:22 死在圈内 143 码）。"""
    try:
        if map_id != 0:
            return False
        for c, r in list(_B.CAMP_ZONES) + _DOM_survival_death_retreat._p649_zones():
            dw, dh = _lib.dist(w, c), _lib.dist(here, c)
            if dw <= r and dh <= r and dw < dh - 5:
                return True
        return False
    except Exception:   # noqa: BLE001
        return False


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
        alv = _B._area_level(m.map, p)
        plv = _DOM_common_helpers.party_level(party) if party is not None else (m.level or 1)
        # P273：重启后几秒内队员等级还没读到（默认 1），队伍平均被拉到 4 / 10，把 9 级区判成高等级区并误用炉石
        # （22:48:16、22:57:51 两次）。启动 120 秒内不判；平时队伍等级至少取自己的等级 -2
        if time.time() - _B._PROC_START < 120 or not m.level:
            return False
        plv = max(plv, m.level - 2)
    except Exception:   # noqa: BLE001
        return False
    if alv is None or alv < plv + _B.HIGH_ZONE_ABOVE:
        m._hz_safe = (p[0], p[1], p[2])
        return False
    try:    # P813：探索点等级是 600 码内最近点，山肩 / 山脊上会误判（17:01 (-3966,-2221) 实际 120 码内只有 21–22 级怪被判 28 级）。
        # 120 码内实际最高怪等级 ≤ 队伍 +2 就不挡（追队 / 下山路线不再被打回）
        _real813 = _B._p813_real_max_level(m.map, p)
        if _real813 is not None and _real813 <= plv + 2:
            m._hz_safe = (p[0], p[1], p[2])
            _INF.log_every(m.a, "p813", 300, f"[P813] 探索等级 {alv} 但 120 码内实际最高怪 {_real813} 级（队伍 {round(plv, 1)} 级），不按高等级区处理")
            return False
    except Exception as ex813:   # noqa: BLE001
        _INF.log_every(m.a, "p813err", 300, f"[P813] 实际怪等级检查出错：{repr(ex813)[:80]}")
    if st.get("combat") and any((a.get("distance") or 99) <= 10 for a in st.get("attacker_details") or []):
        return False
    safe = getattr(m, "_hz_safe", None)
    try:      # P711：刚发过「过去接」(180 秒内) 就被打回，记一次，_p711_fetch 看次数
        if party is not None and time.time() - party.__dict__.get("_p711_fetch_t", 0) < 180 \
                and time.time() - m.__dict__.get("_p711_bt", 0) > 20:
            m._p711_bt = time.time()
            party._p711_bounce = party.__dict__.get("_p711_bounce", []) + [time.time()]
            _INF.log_every(m.a, "p711b", 60, f"[P711] 接人途中被高等级区打回（10 分钟内第 {len(party._p711_bounce)} 次）")
    except Exception:   # noqa: BLE001
        pass
    _INF.log_every(m.a, "highzone", 60, f"[高等级区] 走进了 {alv} 级的区域（队伍 {round(plv, 1)} 级），停掉当前行程退回去")
    if party is not None and m is party.leader:
        party.focus = None
        party.target = None
        try:
            _DOM_common_helpers._note_strong_alert(party, p, f"{alv} 级区域")
        except Exception:   # noqa: BLE001
            pass
        # P603：退回后同一段路又被规划进去（08:53–09:03 a1 退回 4 次）。队长触发时：①anchor 落在高等级区就改回最近的安全位置；
        # ②10 分钟内同一处（300 码）第 2 次触发，把这一片记成 30 分钟不来的坏区（_bad_areas，刷怪点 / 换区选点都会避开）
        try:
            _now603 = time.time()
            _h603 = [h for h in party.__dict__.get("_hz_hits", []) if _now603 - h[2] < 600]
            _same603 = [h for h in _h603 if _lib.dist((h[0], h[1]), (p[0], p[1])) < 300]
            _h603.append((p[0], p[1], _now603))
            party._hz_hits = _h603
            # P603（第二次实现）：18:43 飞到 Felicia Maline、18:46 退回、18:46:20 又对同一目的地发全队飞令（上面「第 2 次才记坏区」拦不住）。
            # 队长第一次触发就把这一处记成 30 分钟「不飞过来」的区域，maybe_fly 看它
            party._hz_ban = [b for b in party.__dict__.get("_hz_ban", []) if b[2] > _now603] + [(p[0], p[1], _now603 + 1800, 400)]
            _anc = getattr(party, "anchor", None)
            if _anc and safe and (_B._area_level(m.map, tuple(_anc[:2])) or 0) >= plv + _B.HIGH_ZONE_ABOVE:
                party.anchor = (safe[0], safe[1], safe[2])
                party.grind_center = None
                _INF.log_every(m.a, "p603anc", 120, f"[P603] 刷怪锚点 {[round(_anc[0]), round(_anc[1])]} 在高等级区，改回安全位置 {[round(safe[0]), round(safe[1])]}")
            if _same603:
                party._bad_areas = party.__dict__.get("_bad_areas", []) + [(p[0], p[1], _now603 + 1800, 300)]
                party._hz_hits = [h for h in _h603 if _lib.dist((h[0], h[1]), (p[0], p[1])) >= 300]
                _INF.log_every(m.a, "p603area", 120, f"[P603] 10 分钟内第 {len(_same603) + 1} 次在 ({round(p[0])},{round(p[1])}) 一带走进 {alv} 级区，这 300 码 30 分钟不来")
                # P803：同一处第 2 次被打回，把刚打断的锁定行程任务停下，P385 不再恢复同一路线（P385 看 skip_focus）
                _lt803 = party.__dict__.get("_last_trip")
                if _lt803 and _now603 - _lt803[1] < _CONST.RESUME_TRIP_S:
                    _DOM_common_helpers._p597_park_task(m, party, _lt803[0], f"[P803] 同一处 10 分钟内第 {len(_same603) + 1} 次被高等级区打回")
        except Exception as ex603:   # noqa: BLE001
            _INF.log_every(m.a, "p603err", 300, f"[P603] 记录出错：{repr(ex603)[:80]}")
    elif party is not None:
        # P751：队员被守卫退回、队长不在高级区时，原来只有队长分支记坏区，追队路线又规划进同一处（00:05–00:10 a2–a5 20+ 次）。
        # ①队员触发点同样记 _hz_ban（30 分钟不飞过去）；同一队员 10 分钟内同一 300 码第 2 次起记 _bad_areas；
        # ②同一处 ≥3 次记 m._p751_hold，追队处看到就不再自己追，让队长回头接
        try:
            _n751 = time.time()
            _h751 = [h for h in m.__dict__.get("_p751_hits", []) if _n751 - h[2] < 600]
            _s751 = [h for h in _h751 if _lib.dist((h[0], h[1]), (p[0], p[1])) < 300]
            if not _s751 or _n751 - _s751[-1][2] >= 30:     # 相邻两次隔 30 秒才算一次
                _h751.append((p[0], p[1], _n751))
                _s751 = [h for h in _h751 if _lib.dist((h[0], h[1]), (p[0], p[1])) < 300]
            m._p751_hits = _h751
            party._hz_ban = [b for b in party.__dict__.get("_hz_ban", []) if b[2] > _n751] + [(p[0], p[1], _n751 + 1800, 400)]
            if len(_s751) >= 2:
                party._bad_areas = party.__dict__.get("_bad_areas", []) + [(p[0], p[1], _n751 + 1800, 300)]
            if len(_s751) >= 3:
                m._p751_hold = (p[0], p[1], _n751 + 600)
                try:    # P950：同处 ≥3 次另登记成 DYN_CAMP_ZONES 圈（150 码 / 30 分钟，和 P928 同格式），nav_goto 路线点、汇合、选点都经 _in_camp_zone 避开；到期自动解除
                    _z950 = next((z for z in _B.DYN_CAMP_ZONES if len(z) > 7 and z[6] == "p751" and _lib.dist((p[0], p[1]), (z[0], z[1])) <= 150), None)
                    if _z950 is not None:
                        _z950[3] = _n751 + 1800
                    elif not _DOM_survival_death_retreat._p901_order_camp((p[0], p[1])):    # 在用户指令圈内不封
                        _B.DYN_CAMP_ZONES.append([p[0], p[1], 150, _n751 + 1800, alv or 0, False, "p751", _n751])
                        _B._camp_hot_cache.clear()
                        _lib.log(m.a, f"[P950] ({round(p[0])},{round(p[1])}) 同处 10 分钟 {len(_s751)} 次被 {alv} 级区退回，登记 150 码危险区 30 分钟（路线 / 汇合 / 选点避开，到期解除）")
                except Exception as ex950:   # noqa: BLE001
                    _INF.log_every(m.a, "p950err", 300, f"[P950] 登记危险区出错：{repr(ex950)[:80]}")
            _INF.log_every(m.a, "p751", 120, f"[P751] 队员在 ({round(p[0])},{round(p[1])}) 一带 10 分钟内第 {len(_s751)} 次走进 {alv} 级区，"
                      f"{'记坏区 30 分钟' if len(_s751) >= 2 else '先记不飞过来'}{'，不再自己追队' if len(_s751) >= 3 else ''}")
        except Exception as ex751:   # noqa: BLE001
            _INF.log_every(m.a, "p751err", 300, f"[P751] 记录出错：{repr(ex751)[:80]}")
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
            _INF.log_every(m.a, "p331hp", 60, f"[P331] 在高等级区、hp {st.get('hp_pct')}% <90%，先原地回血再走（已等 {round(_waited)} 秒）")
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
        _INF.log_every(m.a, "p655err", 300, f"[P655] 记录出错：{repr(ex655)[:80]}")

    def _p331_hold(why):
        _t0 = getattr(m, "_p331_hold0", 0)
        if time.time() - _t0 > 1200:
            m._p331_hold0 = _t0 = time.time()
        # P655：等待位置本身就在高等级区（能走到这里必在区内），每分钟被守卫重新触发；上限 600 → 180 秒，
        # 5 分钟内被退回 ≥3 次（_p655_esc）不再等，直接走末尾的炉石 / 飞行分支
        if _p655_esc or time.time() - _t0 > 180:
            return False
        _INF.log_every(m.a, "p331hold", 60, f"[P331] {why}，原地等队长 / 回血，不走（最多等 180 秒）")
        time.sleep(5)
        return True

    if safe and _lib.dist(p, safe) <= 400:
        if _clean_goto_ok(safe):
            _B.goto(m.a, *safe, tol=8, timeout=40, max_legs=4)
            return True
        if _p331_hold(f"回安全位 ({round(safe[0])},{round(safe[1])}) 的路线仍经过高级怪刷新点"):
            return True
    # P329：炉石点本身在高等级区时，炉石只会把人送回高等级区（循环），改走向最近的「区域等级正常」探索点
    try:
        _home_hi = bool(party is not None and party.home) and \
            (_B._area_level(m.map, tuple(party.home[:2])) or 0) >= plv + _B.HIGH_ZONE_ABOVE
    except Exception:   # noqa: BLE001
        _home_hi = False
    if _home_hi:
        # P330：炉石点在高等级区（Darkshire 25 级）时 P329 只是走向探索点，炉石始终没改绑。队长在脱离高等级区、
        # 全队不在战斗、有安全旅店在 HEARTH_WALK 内时，直接让 hearth_to_quests 把全队改绑到安全旅店（它内部 30 分钟只试一次）
        try:
            if party is not None and m is party.leader and not any(x.st.get("combat") for x in party.members) \
                    and all((x.st.get("life") or {}).get("state", "alive") == "alive" for x in party.members):
                _INF.log_every(m.a, "p330hearth", 300, "[P330] 炉石点在高等级区，尝试把全队炉石改绑到安全旅店")
                if hearth_to_quests(m, party):
                    return True
        except Exception:   # noqa: BLE001
            pass
        ok_pts = [(_lib.dist(p, (x, y)), x, y) for mp, x, y, lv in (_B._EXPLORE_PTS or []) if mp == m.map and lv < plv + _B.HIGH_ZONE_ABOVE]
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
            _INF.log_every(m.a, "hz_walk", 120, f"[P329] 炉石点在高等级区，不用炉石，走向最近的 {round(d0)} 码外的安全探索点 ({round(x0)}, {round(y0)})")
            _B.goto(m.a, x0, y0, p[2] if len(p) > 2 else 0, tol=15, timeout=60, max_legs=4)
            return True
    # P655：升级时不受 _hz_hearth_t 600 秒限频（用 120 秒防连按）；炉石冷却中改 maybe_fly 飞回安全城镇（炉石点）
    if not _hearth_blocked(m.a) and time.time() - getattr(m, "_hz_hearth_t", 0) > (120 if _p655_esc else 600):
        m._hz_hearth_t = time.time()
        if _p655_esc:
            _INF.log_every(m.a, "p655hearth", 60, f"[P655] 5 分钟内被退回 {len(m.__dict__.get('_p655_hits', []))} 次，不再原地等，直接用炉石离开高等级区")
        _lib.log(m.a, "[高等级区] 不知道退到哪、或安全位置太远，用炉石回去")
        m._cast_busy = time.time() + 12
        m.a._no_attack_until = time.time() + 12
        r = m.a.call("use_item", item="Hearthstone")
        if not (isinstance(r, dict) and r.get("error")):
            time.sleep(11)
            return True
    elif _p655_esc and party is not None and party.home and not _home_hi:
        try:
            if maybe_fly(m, party, tuple(party.home[:3])):
                _INF.log_every(m.a, "p655fly", 60, "[P655] 炉石不可用 / 冷却中，改飞回最近的安全城镇（炉石点）")
                return True
        except Exception as ex655f:   # noqa: BLE001
            _INF.log_every(m.a, "p655flyerr", 300, f"[P655] 飞行出错：{repr(ex655f)[:80]}")
    return False


def _p752_bad_route(m, party, q, glv):
    """P752：远点不可去：目的地所在区域 ≥ glv+HIGH_ZONE_ABOVE；直线每 200 码采样有 ≥ glv+P752_ZONE_GAP 的区域；
    或和队伍隔着地铁而地铁不可用（同 P748，陆路要穿 59 级区）。出错按可去处理。"""
    try:
        _al = _B._area_level(m.map, (q[0], q[1]))
        if _al is not None and _al >= glv + _B.HIGH_ZONE_ABOVE:
            return True
        d = _lib.dist(m.pos, q)
        for i in range(1, int(d // 200) + 1):
            f = i * 200 / d
            _a = _B._area_level(m.map, (m.pos[0] + (q[0] - m.pos[0]) * f, m.pos[1] + (q[1] - m.pos[1]) * f))
            if _a is not None and _a >= glv + _B.P752_ZONE_GAP:
                return True
        import tram as _tram
        _sa, _sb = _tram.side(m.pos), _tram.side(q)
        if _sa and _sb and _sa != _sb and (not _tram.allowed(party, m.pos, q)
                                           or time.time() < getattr(party, "_tram_park", 0)):
            return True
    except Exception:   # noqa: BLE001
        pass
    return False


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
            if p and _lib.dist(m.pos, (p["x"], p["y"])) <= _B.P592_HELP_R:
                return True
        return False
    except Exception:   # noqa: BLE001
        return True


def _p945_filter(m, party, known):
    """P945：无任务刷怪兜底选点的最后一道过滤：①离队长当前位置 ≤P945_NEAR 码，没有再放宽到 P945_FAR（每次放宽写日志）；
    ②点在 24 小时水中死亡点 P934_R 码内的不选（同 P934）；③候选连续 P945_GIVEUP 秒全被拒就不再过滤（只记日志，不让队伍停下）。
    无状态放宽：每次选点重新从近圈评估，所以放宽不会一直生效（到期自动解除）。出错原样返回。"""
    try:
        if not known:
            party._p945_t0 = None
            return known
        wd = _B._p945_water_pts(m)
        res = {}
        for lim in (_B.P945_NEAR, _B.P945_FAR):
            out = []
            for n, ps in known:
                ps2 = [q for q in ps if _lib.dist(m.pos, q) <= lim
                       and not any(_math.dist(d, (q[0], q[1])) <= _B.P934_R for d in wd)]
                if ps2:
                    out.append((n, ps2))
            res[lim] = out
            if out:
                break
        out = res.get(_B.P945_NEAR) or res.get(_B.P945_FAR)
        if out:
            party._p945_t0 = None
            if not res.get(_B.P945_NEAR):
                _INF.log_every(m.a, "p945far", 300, f"[P945] {_B.P945_NEAR} 码内没有可选刷怪点，放宽到 {_B.P945_FAR} 码：{'/'.join(k[0] for k in out[:4])}")
            return out
        t0 = getattr(party, "_p945_t0", None) or time.time()
        party._p945_t0 = t0
        if time.time() - t0 >= _B.P945_GIVEUP:
            _INF.log_every(m.a, "p945giveup", 300, f"[P945] 候选连续 {round((time.time() - t0) / 60)} 分钟被距离 / 水域过滤拒光，停止过滤，照原候选走")
            return known
        _INF.log_every(m.a, "p945rej", 120, f"[P945] {len(known)} 种怪的候选点都在 {_B.P945_FAR} 码外或水域死亡点 {_B.P934_R} 码内，不选"
                  f"（{'/'.join(k[0] for k in known[:3])}，最近 {round(min(_lib.dist(m.pos, p) for _n, _ps in known for p in _ps))} 码），"
                  f"{_B.P945_GIVEUP} 秒后解除过滤")
        return []
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p945err", 600, f"[P945] 选点过滤出错：{repr(ex)[:100]}")
        return known


def _bankable(mem):  # noqa: F811 — redefine to keep the tank set in the bags
    keep = {it["id"] for it in _DOM_logistics_bags_bank.tank_set(mem).values()} if mem.cls in _B.SET_CLASSES else set()
    return [i for i in _DOM_logistics_bags_bank._prev_bankable(mem) if i not in keep]


def _seg_dist(p, a, b):
    """点 p 到线段 a-b 的平面距离。"""
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
    return _math.dist((p[0], p[1]), (ax + t * dx, ay + t * dy))


def _wsurf(map_id, pt, default=None):
    """用户 2026-12-02：点所在湖框的水面高度（T.WET_Z 按框登记，Wetlands 水塘 z≈6.8）；没有 / 出错用 default 或 LAKE_SURFACE_Z。"""
    try:
        return T.wet_surface_z(map_id, pt)
    except Exception:   # noqa: BLE001
        return _B.LAKE_SURFACE_Z if default is None else default


def _explore_dry_fallback(m):
    """P387：6 次选点有 ≥3 次落水：不去探索，走回最近记下的旱地点（breath_guard 记的 _last_dry），本轮结束。"""
    d = getattr(m, "_last_dry", None)
    if not d or _lib.dist(d, m.pos) < 15:
        return False
    _lib.log(m.a, f"[P387] 附近探索点多半在水里，走回旱地 ({round(d[0])},{round(d[1])}) 不探索")
    _B.goto(m.a, d[0], d[1], d[2], tol=8, timeout=60)
    return True


def _p602_hi(mp, p, min_lvl):
    """P602：p 的 P602_R 码内等级 ≥ min_lvl+P602_GAP 或 Rank>0 的刷新点数。"""
    return sum(1 for x, y, lv, rk, _n in _B._p602_spawns(mp)
               if ((lv or 0) >= min_lvl + _B.P602_GAP or (rk or 0) > 0) and abs(x - p[0]) <= _B.P602_R
               and abs(y - p[1]) <= _B.P602_R and _math.dist((x, y), (p[0], p[1])) <= _B.P602_R)


def _p602_pick(mp, name, p, min_lvl):
    """P602：world 记的 p 是该怪的簇质心。150 码内高级刷新点 <2 个就原样用；否则在 classic.db 里找这种怪
    150 码内 0 个高级刷新点的刷新点，取离 p 最近的一个及其 100 码内同类干净点的质心；一个都没有返回 None。"""
    try:
        if _p602_hi(mp, p, min_lvl) < 2:
            return p
        sp = [(x, y) for x, y, _lv, _rk, n in _B._p602_spawns(mp) if n == name]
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


def _p628_note(m, tx, ty):
    """P628：记一个走不到的撤退点（30 分钟）。"""
    now = time.time()
    _B.P628_UNREACH[:] = [u for u in _B.P628_UNREACH if u[2] > now][-30:] + [(tx, ty, now + P628_UNREACH_S)]


def region_fallback(m, party, cx, cy, glv):
    """P86 重开第 3 条：B 01:24–01:46 在 Thelsamar 东侧 400 码内换了 14 个点、8 次「整片 10 分钟不来」、0 战斗。
    记一次小片落空；15 分钟内 ≥REGION_HITS 次就把以它们为中心 REGION_R 码的大片 30 分钟不来，
    把 anchor 挪到 REGION_R 码外最近的已知同级刷怪点并走过去。返回 True 表示已经换区。"""
    now = time.time()
    hits = [h for h in party.__dict__.get("_region_hits", []) if now - h[2] < REGION_WINDOW]
    hits.append((cx, cy, now))
    party._region_hits = hits
    near = [h for h in hits if _lib.dist(h, (cx, cy)) < _B.REGION_R]
    if len(near) < _B.REGION_HITS:
        return False
    rx = sum(h[0] for h in near) / len(near)
    ry = sum(h[1] for h in near) / len(near)
    party._bad_areas = party.__dict__.get("_bad_areas", []) + [(rx, ry, now + REGION_PARK, _B.REGION_R)]
    party._region_hits = [h for h in hits if _lib.dist(h, (rx, ry)) >= _B.REGION_R]
    cap = glv + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    best = None
    crowd_lim = 1 if _DOM_combat_hunting._no_healer(party) else 2     # P110：换区目的地也守 P98 的密度上限
    for n, ps in world.mobs_in_level(m.map, glv - 1, min(glv + 2, cap)):
        if (_B._MOB_LV.get(n) or 0) > cap or _DOM_combat_hunting._friendly_mob(m.map, n) or _B._rare_mob(n):
            continue
        for q in ps:
            d = _lib.dist(m.pos, q)
            if d > REGION_MOVE_MAX or _lib.dist(q, (rx, ry)) < _B.REGION_R + 50 \
                    or party.bad_spots.get((round(q[0]), round(q[1])), 0) > now or _through_stuck(m.pos, q):
                continue
            # P603：换区目的地在高等级区（Green Recluse (-10122,-1032) 30 级区、队伍 21 级）时，到了就被 _high_zone_guard 退回，
            # 09:00–09:03 a1 退回 4 次、全队 17 条。目的地所在子区域探索等级 ≥ 队伍 + HIGH_ZONE_ABOVE 的点不选
            try:
                _al603 = _B._area_level(m.map, (q[0], q[1]))
                if _al603 is not None and _al603 >= glv + _B.HIGH_ZONE_ABOVE:
                    _INF.log_every(m.a, f"p603rf:{round(q[0])}:{round(q[1])}", 600,
                              f"[P603] 换区目标 {n} {[round(q[0]), round(q[1])]} 在 {_al603} 级区域（队伍 {glv} 级），不选")
                    continue
            except Exception as ex603:   # noqa: BLE001
                _INF.log_every(m.a, "p603rferr", 600, f"[P603] 换区目标等级检查出错：{repr(ex603)[:80]}")
            if (best is None or d < best[0]) and _DOM_party_regroup._spot_crowd(m, q) <= crowd_lim:
                # P556：换区目的地不选湖框内 / 营地圈内 / 路线穿湖框 / 170 码内 4 小时有死亡的点（P555）
                try:
                    _why556 = None
                    if T.in_wet_nogo(m.map, (q[0], q[1])):
                        _why556 = "在湖框里"
                    elif _DOM_survival_death_retreat._in_camp_zone(m.map, (q[0], q[1])):
                        _why556 = "在营地圈里"
                    elif _DOM_common_helpers._recent_deaths_near(q[0], q[1], 4 * 3600, 170) > 0:
                        _why556 = "170 码内 4 小时有死亡"
                    else:
                        _h556 = _DOM_common_helpers._route_hazard(m, q, ignore_camps=True)
                        if _h556 and "湖框" in _h556:
                            _why556 = "路线穿湖框"
                    if _why556:
                        _INF.log_every(m.a, f"p556rf:{round(q[0])}:{round(q[1])}", 600, f"[P556] 换区目标 {n} {[round(q[0]), round(q[1])]} {_why556}，不选")
                        continue
                except Exception as ex556:   # noqa: BLE001
                    _INF.log_every(m.a, "p556rferr", 600, f"[P556] 换区目标危险检查出错：{repr(ex556)[:80]}")
                best = (d, n, q)
    if not best:
        _lib.log(m.a, f"[换区] ({round(rx)}, {round(ry)}) 一带 {len(near)} 次整片落空，{_B.REGION_R} 码外 "
                 f"{REGION_MOVE_MAX} 码内没有已知同级刷怪点，原地 30 分钟不选这片")
        return False
    d, n, q = best
    _lib.log(m.a, f"[换区] ({round(rx)}, {round(ry)}) 一带 15 分钟内 {len(near)} 次整片落空，这 {_B.REGION_R} 码 "
             f"30 分钟不来，全队去 {n}（{[round(v) for v in q[:2]]}，{round(d)} 码）")
    party.anchor = tuple(q[:3]) if len(q) > 2 and q[2] is not None else (q[0], q[1], m.pos[2])
    party.explore_r = 60
    party.grind_center = None
    _B.goto(m.a, *party.anchor, tol=10, timeout=300)
    return True


def bind_new_hub(m, party):  # noqa: F811 — 只绑任务点附近的旅店
    for hub, name, mp, pos in _B._INNS:
        if mp == m.map and name != party.home_name and _lib.dist(m.pos, pos) <= INN_HUB_R:
            w = _wrong_inn(m, party, name)
            if w:
                _INF.log_every(m.a, f"innq:{name}", 1800, f"[炉石] 路过 {hub}，但任务点附近的旅店是 {w}，不在 {name} 绑")
                return hearth_to_quests(m, party)
    return _bind_new_hub_raw(m, party) or hearth_to_quests(m, party)


def _hearth_to_quests_raw_fm(m, party):  # 原来叫 hearth_to_quests，被第 13399 行的同名包装覆盖；包装通过这个名字调它
    """炉石点离任务中心太远、离任务中心最近的旅店又走得到：全队过去改绑。返回是否去绑了。"""
    if any(x.st.get("combat") for x in party.members):
        return False
    b = best_inn(m, party)
    if not b:
        # P335：当前炉石点在高等级区（Darkshire）、手上任务又都在 HEARTH_QUEST_R 外（算不出任务中心）时，
        # 原来直接返回，炉石一直绑在 Duskwood，下次炉石又把全队带回死亡循环。此时改取离队长最近的、
        # 区域等级正常的非主城旅店作为目标（中心取旅店自身，d_best=0）。
        try:
            _hh = bool(party.home) and (_B._area_level(m.map, tuple(party.home[:2])) or 0) >= _DOM_common_helpers.party_level(party) + _B.HIGH_ZONE_ABOVE
            if _hh:
                _plv0 = _DOM_common_helpers.party_level(party)
                _cand = [(_lib.dist(m.pos, pos[:2]), name, pos) for hub, name, mp, pos in _B._INNS
                         if mp == m.map and hub not in _B.CAPITAL_ZONES and name not in _B.CAPITAL_INNS
                         and (_B._area_level(m.map, pos[:2]) or 0) < _plv0 + _B.HIGH_ZONE_ABOVE]
                if _cand:
                    _d, _nm, _ps = min(_cand)
                    b = (_nm, _ps, 0.0, tuple(_ps[:2]), 0)
                    _INF.log_every(m.a, "p335", 600, f"[P335] 炉石点 {party.home_name} 在高等级区、没有可用的任务中心，改绑离队长最近的安全旅店 {_nm}（{round(_d)} 码）")
        except Exception:   # noqa: BLE001
            b = None
    if not b:
        return False
    name, pos, d_best, c, n = b
    if name == party.home_name:
        return False
    d_home = _lib.dist(c, party.home[:2]) if party.home else 99999
    # P329：当前炉石点本身在高等级区（Darkshire 25 级）时，不管离任务中心是否「更近 HEARTH_BETTER 码」都改绑
    try:
        _home_hi = bool(party.home) and (_B._area_level(m.map, tuple(party.home[:2])) or 0) >= _DOM_common_helpers.party_level(party) + _B.HIGH_ZONE_ABOVE
    except Exception:   # noqa: BLE001
        _home_hi = False
    if (d_home - d_best < _B.HEARTH_BETTER and not _home_hi) or _lib.dist(m.pos, pos) > _B.HEARTH_WALK:
        return False
    tried = party.__dict__.setdefault("_inn_try", {})
    if time.time() - tried.get(name, 0) < HEARTH_RETRY:
        return False
    # P373：11-23 19:04 Heather 改绑、19:12 又去 Brianna 改绑回来（8 分钟 2 次，每次全队飞一趟）。
    # 任意旅店 30 分钟内改绑过，就不再因另一个区的旧任务改绑（炉石点在高等级区时除外）
    if not _home_hi and any(time.time() - t < HEARTH_RETRY for t in tried.values()):
        _INF.log_every(m.a, "p373_rebind", 600, f"[P373] 30 分钟内刚改绑过炉石，暂不改绑到 {name}，先做完当前区任务")
        return False
    # P393：11-24 02:36 改绑 Innkeeper Brianna 的路线从 Lake Everstill 南端直接穿湖，三人游泳时被 Murloc 杀死。
    # 本地网格路线（没有网格时用直线）上有点落在水面禁入框里就不去改绑，30 分钟内不再试
    try:
        if _route_through_wet(m, pos):
            tried[name] = time.time()
            _INF.log_every(m.a, f"p393:{name}", 600, f"[P393] 去 {name} 的路线要穿过 Lake Everstill 水面，不改绑炉石（30 分钟后再看）")
            return False
    except Exception:   # noqa: BLE001
        pass
    # P617：11-27 12:54–12:56 改绑炉石的步行路线穿北岸 Defias 营 (-11160,1730)，两人死在营中心。
    # 同 P466：本地网格路线（没有网格用直线）穿 CAMP_ZONES 营地圈（外扩 30 码）就不去改绑，30 分钟内不再试
    try:
        _hz617 = _DOM_common_helpers._route_hazard(m, pos)
        if _hz617:
            tried[name] = time.time()
            _INF.log_every(m.a, f"p617:{name}", 600, f"[P617] 去 {name} 的路线穿过营地危险区：{_hz617}，不改绑炉石（30 分钟后再看）")
            return False
    except Exception as _ex617:   # noqa: BLE001
        _INF.log_every(m.a, "p617err", 600, f"[P617] 改绑路线判断出错：{repr(_ex617)[:80]}")
    tried[name] = time.time()
    _lib.log(m.a, f"[炉石] 手上 {n} 个任务的中心在 {[round(v) for v in c]}，炉石点 {party.home_name} 离它 {round(d_home)} 码，"
             f"{name} 只有 {round(d_best)} 码：全队去 {name} 改绑（{round(_lib.dist(m.pos, pos))} 码）")
    res = party.at_npc(name, pos, lambda mem, ent: mem.a.call("set_home", target=ent["id"]) if ent else None)
    if res and any(res.values()):
        res = _bind_missing(party, name, pos, res)
    _lib.log(m.a, "[炉石] 绑定结果:", {k: str(v)[:40] for k, v in (res or {}).items()})
    if res and any(res.values()):
        party.home, party.home_name = list(pos), name
        party.save()
    return True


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
            high = bool(_DOM_party_regroup._near_strong_spot(party, mob, _B.STRONG_SPOT_R))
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
        cx, cy = mob[0] + _math.cos(an) * _B.P949_DETOUR_R, mob[1] + _math.sin(an) * _B.P949_DETOUR_R
        ex = _math.dist(here[:2], (cx, cy)) + _math.dist((cx, cy), tgt[:2]) - _math.dist(here[:2], tgt[:2])
        if ex > _B.P949_MAX_EXTRA or T.in_wet_nogo(map_, (cx, cy)) or _DOM_survival_death_retreat._in_camp_zone(map_, (cx, cy)):
            continue
        if any(_math.dist((cx, cy), d[:2]) < _danger0.FRESH_R for d in fresh) or _DOM_party_regroup._near_strong_spot(party, (cx, cy), _B.STRONG_SPOT_R):
            continue
        if _B._p949_seg_d((cx, cy), tgt, mob) < clear_r or _B._p949_seg_d(here, (cx, cy), mob) < min(clear_r, d_here - 2):
            continue
        if best is None or ex < best[0]:
            best = (ex, cx, cy)
    if best:
        _INF.log_every(a, f"p949det:{e.get('id')}", 30,
                  f"[P949] {e.get('name')}（{elv} 级，队伍最低 {lvl}）压在路线上，绕行点改到离它 {_B.P949_DETOUR_R} 码的 "
                  f"({round(best[1])},{round(best[2])})（额外 {round(best[0])} 码）")
        return [(best[1], best[2], tgt[2])]
    blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
    if time.time() - blk["last"] > 60:
        blk["since"] = time.time()
    blk["last"] = time.time()
    if time.time() - blk["since"] > _B.P949_BLOCK_S:
        _INF.log_every(a, "p949rel", 60, f"[P949] 拦了 {_B.P949_BLOCK_S} 秒仍绕不开 {e.get('name')}，放行原逻辑")
        return None
    blk["block"] = True
    if time.time() - getattr(party, "_p491_t", 0) > 60:
        party._p491_t = time.time()
        party._trip_abort = (time.time(), f"P949 绕不开 {e.get('name')}（{elv} 级）")
    _INF.log_every(a, "p949blk", 60, f"[P949] {e.get('name')}（{elv} 级，队伍最低 {lvl}）压在路线上，离它 {_B.P949_DETOUR_R} 码的绕行点都不行，"
                                f"先不走这一段（最多 {_B.P949_BLOCK_S} 秒），取消行程换下一个目标")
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
    mem = _B._lw_member(a)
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
            _lib.log(a, f"[赶路观察] {e['name']}（{e.get('level')} 级）的警戒圈压在路线上，盗贼先潜行再过")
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
    _off = _B.LW_OFFSET
    try:
        _sp687 = _danger0.spawn_of(st.get("map", 0) if isinstance(st, dict) else 0, (px, py))
        if _sp687:
            _off = max(_B.LW_OFFSET, min(int(_sp687[2] or 0), 40))
    except Exception as ex687a:   # noqa: BLE001
        _INF.log_every(a, "p687err", 600, f"[P687] 取刷新点出错：{repr(ex687a)[:80]}")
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
        _INF.log_every(a, "p949err2", 600, f"[P949] 绕行判断出错：{repr(ex949)[:80]}")
    if extra > LW_MAX_EXTRA:
        # 用户 2026-11-25：绕不过去时也按全队战力评估。打得过就照原路线走、打过去；打不过（或要等人）就先不走这一段
        # （同 P441 的拦截，最多 300 秒），由刷怪 / 追队另选路线
        _act, _ptxt = _DOM_combat_hunting._lw_power(a, e, ents)
        if _act in ("wait", "skip"):
            _blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
            if time.time() - _blk["last"] > 60:
                _blk["since"] = time.time()
            _blk["last"] = time.time()
            if time.time() - _blk["since"] <= 300:
                _blk["block"] = True
                _INF.log_every(a, f"lw_pw_noway:{e.get('id')}", 60,
                          f"[赶路战力] {e['name']}（{e.get('level')} 级）压在路线上、绕路要多走 {round(extra)} 码，{_ptxt}，"
                          f"{'要等掉队的人到齐' if _act == 'wait' else '全队都打不过'}，先不走这一段（最多 300 秒）")
                return []
        _INF.log_every(a, f"lw_noway:{e.get('id')}", 60,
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
            _INF.log_every(a, f"lw_p507:{e.get('id')}", 60,
                      f"[P507] 绕行点 ({round(wx)},{round(wy)}) 在 Redridge 湖框（WET_NOGO）里，另一侧也不行")
            # P556：原来「照原路线走」，11-26 11:15 / 16:17 两次之后团灭。绕不开就拒绝这一段：同 P441 让 _walk_live 不走
            # （最多拦 300 秒，之后放行，避免永远原地不动）并取消在途行程，由选点 / 追队换目标；自己已在湖框里时照旧放行（先走出框）
            try:
                # P510：06:58:47 / 06:59:00 撤退的人站在湖框矩形里的岸上（z≥60），旧判断按矩形当「已在湖里」放行，照原路线进水，
                # 之后 06:59:11 起水中被杀；改成只有人真在水里（z<60）才放行，在岸上就拒绝这一段
                if not T.in_wet_water(_map507, here):
                    _INF.log_every(a, "p510lw", 60, f"[P510] 绕行点在湖框里、另一侧也不行，我在岸上（z={round(here[2], 1)}），不进水，拒绝这一段")
                    _blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
                    if time.time() - _blk["last"] > 60:
                        _blk["since"] = time.time()
                    _blk["last"] = time.time()
                    if time.time() - _blk["since"] <= 300:
                        _blk["block"] = True
                        _pt = getattr(_B._lw_member(a), "_party", None)
                        if _pt is not None and time.time() - getattr(_pt, "_p491_t", 0) > 60:
                            _pt._p491_t = time.time()
                            _pt._trip_abort = (time.time(), f"P556 绕行点在湖框 ({round(wx)},{round(wy)})")
                        _INF.log_every(a, "p556lw", 60, f"[P556] 绕行点在湖框里且另一侧也不行，不照原路线走，先不走这一段（最多拦 300 秒），换目标")
            except Exception as ex556:   # noqa: BLE001
                _INF.log_every(a, "p556lwerr", 600, f"[P556] 绕行拒绝出错：{repr(ex556)[:80]}")
            return []
        _INF.log_every(a, f"lw_p507b:{e.get('id')}", 60,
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
                _INF.log_every(a, "p593lw", 30, f"[P593] 绕行点 ({round(wx)},{round(wy)}) 离 5 分钟内的死亡点 <{_danger0.FRESH_R} 码，"
                          f"改绕到 ({round(_b593[1])},{round(_b593[2])})（额外 {round(_b593[0])} 码）")
                wx, wy = _b593[1], _b593[2]
            else:
                _INF.log_every(a, "p593lwn", 30, f"[P593] 绕行点 ({round(wx)},{round(wy)}) 离 5 分钟内的死亡点 <{_danger0.FRESH_R} 码，另外 7 个方向也不行，照旧")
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
                        _pt = getattr(_B._lw_member(a), "_party", None)
                        if _pt is not None and time.time() - getattr(_pt, "_p491_t", 0) > 60:
                            _pt._p491_t = time.time()
                            _pt._trip_abort = (time.time(), f"P687 绕不开 {e.get('name')}")
                        _INF.log_every(a, "p687lw", 60, f"[P687] {e['name']}（{e.get('level')} 级）60 码内 5 分钟内刚死过人，绕行点都不行，"
                                  f"不照旧从它身边过，先不走这一段（最多 300 秒），换目标")
                        return []
    except Exception as ex593:   # noqa: BLE001
        _INF.log_every(a, "p593lwerr", 600, f"[P593] 绕行点避让出错：{repr(ex593)[:80]}")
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
        _zone780 = bool(_DOM_survival_death_retreat._in_camp_zone(_map507, (wx, wy)) and (not _DOM_survival_death_retreat._in_camp_zone(_map507, here[:2])
                                                              or _p802_deeper(_map507, here[:2], (wx, wy))))   # P802：已在圈内时，往圈心更深处绕也算
        if _zone780 and _DOM_survival_death_retreat._in_camp_zone(_map507, here[:2]):
            _INF.log_every(a, "p802lw", 60, f"[P802] 我已在营地 / 冻结圈内，绕行点 ({round(wx)},{round(wy)}) 更靠近圈心，换圈外点")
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
                if _DOM_survival_death_retreat._in_camp_zone(_map507, (_ax, _ay)):
                    continue                                 # P780：P402 换点不落在营地 / 冻结圈内（09:28 绕到 (-3507,-2310) 圈内）
                _n8 = sum(1 for o in ents if o.get("kind") == "creature" and o.get("alive", True) and o is not e
                          and o.get("reaction") == "hostile" and o.get("pos") and (o.get("level") or lvl) > lvl - 6
                          and _math.hypot(o["pos"][0] - _ax, o["pos"][1] - _ay) < 45)
                # P996：look 视野看不到未刷出的怪群（11:27 绕到 Cursed 营中心）：候选点 60 码内 classic.db 高于队伍最低 +2 级的刷新点 ≥5 个排在后面，
                # 只是排序降级、不阻止（全部都密时仍按原规则选）
                try:
                    _dn8 = _B._p996_hi_spawns(_map507, (_ax, _ay), (_DOM_common_helpers._min_lvl(party) or lvl) + 2) >= 5
                except Exception:   # noqa: BLE001
                    _dn8 = False
                if _best is None or (_n8, _dn8, _ex) < (_best[0], _best[4], _best[1]):
                    _best = (_n8, _ex, _ax, _ay, _dn8)
                    if _dn8:
                        _INF.log_every(a, "p996lw", 60, f"[P996] 绕行候选 ({round(_ax)},{round(_ay)}) 60 码内高级刷新点 ≥5，排后")
        except Exception:   # noqa: BLE001
            _best = None
        if _best and _best[0] == 0:
            wx, wy = _best[2], _best[3]
            _other = []
            _INF.log_every(a, f"lw_p402b:{e.get('id')}", 60,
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
                    _pt = getattr(_B._lw_member(a), "_party", None)
                    if _pt is not None and time.time() - getattr(_pt, "_p491_t", 0) > 60:
                        _pt._p491_t = time.time()
                        _pt._trip_abort = (time.time(), f"P780 绕行点在冻结圈 ({round(wx)},{round(wy)})")
                    _INF.log_every(a, "p780lw", 60, f"[P780] 绕行点 ({round(wx)},{round(wy)}) 在营地 / 冻结圈内、圈外也找不到干净的换点，"
                                               f"不进圈，先不走这一段（最多 300 秒），换目标")
                    return []
            except Exception as ex780:   # noqa: BLE001
                _INF.log_every(a, "p780lwerr", 600, f"[P780] 绕行点圈检查出错：{repr(ex780)[:80]}")
    if _other:
        # 用户 2026-11-25：怪群拦路先按全队战力评估。在场的人打得过（没有高级 / 稀有）就照原路线走过去、打过去
        # （遭遇后由 P309 的战力评估接着处理），不再因为「≥4 只」一律拦下绕开 / 取消行程
        # P591：02:01 复活虚弱者（办事赶路）P402「不绕，照原路线走」穿 2 只怪，20 秒内连死。走路的人在虚弱期内不放行：
        # 同 P441 拦下这一段（最多 300 秒，虚弱最多 10 分钟），不评估「打得过」
        _sick591 = False
        try:
            _m591 = _B._lw_member(a)
            _sick591 = bool(_m591 and _DOM_common_helpers.res_sick_left(_m591) > 0)
        except Exception:   # noqa: BLE001
            _sick591 = False
        # P951：单人追队（离队长 >100 码）、队伍最低 ≤25 级、怪 ≥队伍最低−1 级时同虚弱期：拦下这一段（最多 300 秒），不穿怪群
        # （16:12 法师追队穿 24 级怪 30 秒死）。队伍最低 >25 级自动失效
        _solo951 = False
        try:
            _m951 = _B._lw_member(a)
            _pt951 = getattr(_m951, "_party", None)
            if _m951 is not None and _pt951 is not None and _m951 is not _pt951.leader and _lib.dist(_m951.pos, _pt951.leader.pos) > 100:
                _lv951 = min((x.level or 99) for x in _pt951.members if _DOM_survival_death_retreat._alive(x))
                if _lv951 <= 25 and (e.get("level") or lvl) >= _lv951 - 1:
                    _solo951 = True
                    _INF.log_every(a, "p951lw", 60, f"[P951] 单人追队（离队长 {round(_lib.dist(_m951.pos, _pt951.leader.pos))} 码），队伍最低 {_lv951} 级，"
                                               f"绕行点 45 码内 {len(_other)} 只敌对怪，不照原路线穿，先不走这一段（最多拦 300 秒）")
        except Exception as ex951:   # noqa: BLE001
            _INF.log_every(a, "p951lwerr", 300, f"[P951] 追队检查出错：{repr(ex951)[:80]}")
        _sick591 = _sick591 or _solo951
        _act, _ptxt = _DOM_combat_hunting._lw_power(a, e, ents) if (len(_other) >= 4 and not _sick591) else (None, "")
        if _act == "go" and e.get("pos") and _DOM_survival_death_retreat._in_camp_zone(_map507, (e["pos"][0], e["pos"][1])):
            # P532（用户 2026-11-25）：20:53 赶路战力判打得过，照原路线穿过山坡圈里的 Blackrock 怪群，20:54 两人死。
            # 拦路的怪群在营地危险区（含山坡圈）里时不打过去，按下面 P441 的规则拦下
            _INF.log_every(a, f"lw_pw_camp:{e.get('id')}", 60,
                      f"[P532] 路上 {e['name']} 一带怪群在营地危险区里，{_ptxt}，不打过去")
            _act = "camp"
        # P749：同一绕行点 P402「不绕，照原路线走」与 P441「不照原路线硬闯」同秒相反（23:24:56 a3）。P441 会拦时（≥4 只或虚弱期且战力不放行）
        # 只出 P441 一条结论，P402 只在真的照原路线走时写
        if not ((len(_other) >= 4 or _sick591) and _act != "go"):
            _INF.log_every(a, f"lw_p402:{e.get('id')}", 60,
                      f"[P402] 绕行点 ({round(wx)},{round(wy)}) 45 码内还有 {len(_other)} 只敌对怪（{_other[0].get('name')} 等），不绕，照原路线走")
        if _act == "go":
            _INF.log_every(a, f"lw_pw_go:{e.get('id')}", 60,
                      f"[赶路战力] 路上 {e['name']} 一带怪群拦路，{_ptxt}，打得过，照原路线走、打过去")
            return []
        if _act:
            _INF.log_every(a, f"lw_pw_no:{e.get('id')}", 60,
                      f"[赶路战力] 路上 {e['name']} 一带怪群拦路，{_ptxt}，"
                      f"{'要等掉队的人到齐' if _act == 'wait' else '全队都打不过'}，不硬闯")
        # P441：15:57–16:01 在 Westfall (-11100,1500) 这样 7 只怪的营地边「不绕，照原路线走」，3 人连死，复活后又走同一点。
        # 45 码内 ≥4 只非灰色敌对怪时不再放行：登记成高级怪出没点（刷怪 / 追队 / 路线选点避开 30 分钟），
        # 并让 _walk_live 这一步不走（最多挡 300 秒，之后放行，避免队伍永远原地不动）
        if len(_other) >= 4 or _sick591:
            if _sick591 and len(_other) < 4:
                _INF.log_every(a, "p591lw", 60, f"[P591] 复活虚弱期，绕行点 ({round(wx)},{round(wy)}) 45 码内 {len(_other)} 只敌对怪，不照原路线走，先不走这一段（最多拦 300 秒）")
            _blk = a.__dict__.setdefault("_p441", {"since": time.time(), "last": 0.0})
            if time.time() - _blk["last"] > 60:
                _blk["since"] = time.time()                  # 上次拦截已过 60 秒，重新计时
            _blk["last"] = time.time()
            if time.time() - _blk["since"] <= 300:
                _blk["block"] = True
                try:
                    _mem = _B._lw_member(a)
                    if len(_other) >= 4:      # P591：虚弱期拦的 1–3 只怪不登记成怪群出没点
                        if _act != "go":
                            _DOM_party_regroup._p836_note_swarm(getattr(_mem, "_party", None), (wx, wy), f"绕行点 45 码内 {len(_other)} 只敌对怪")      # P836
                        _DOM_common_helpers._note_strong_alert(getattr(_mem, "_party", None), (wx, wy, z), "怪群")
                        if _act != "go":      # P905：怪群 ≥5 只且全队打不过：登记怪群点，队长发一次撤退，顺手打 / 强制攻击读它
                            _DOM_survival_death_retreat._p905_arm(getattr(_mem, "_party", None), (wx, wy), len(_other), a)
                except Exception:   # noqa: BLE001
                    pass
                # P491：00:44:34 补接行程发出后 00:44:36 P402 / P441 同时触发，路线没取消，队长仍进营地，3 人死。
                # P441 触发时同 P489 一样登记「行程取消」：在途的「全队去 X 接 / 交」行程（_follow_travel / gather / at_npc）
                # 下一轮检查就取消，目的 NPC 记入 _npc_skip 30 分钟，不再沿原路线进怪群
                try:
                    _mm = _B._lw_member(a)
                    _pt = getattr(_mm, "_party", None)
                    # 用户 2026-11-28「为啥是走过去，没飞行点？」：19:33–19:42 盗贼在 1900 码外的赤脊山复活虚弱，
                    # 每次被 2 只怪拦路（P591 分支）都登记全队「行程取消」，队长在艾尔文森林去 Dungar Longdrink 的行程被连取消 3 次。
                    # 只有队长本人、或离队长 150 码内的人碰到 ≥4 只的怪群才取消全队行程；虚弱期 1–3 只只拦他自己
                    _near_ld = _pt is not None and _mm is not None and (_mm is _pt.leader or _lib.dist(_mm.pos, _pt.leader.pos) <= 150)
                    if _pt is not None and len(_other) >= 4 and _near_ld and time.time() - getattr(_pt, "_p491_t", 0) > 60:
                        _pt._p491_t = time.time()
                        _pt._trip_abort = (time.time(), f"P441 怪群拦路 ({round(wx)},{round(wy)}) {len(_other)} 只")
                        _lib.log(a, f"[P491] 绕行点 45 码内 {len(_other)} 只敌对怪，取消在途的长途行程，目的地 30 分钟内不再去")
                except Exception:   # noqa: BLE001
                    pass
                _INF.log_every(a, "p441", 60,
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
                    _INF.log_every(a, f"p763alt:{e.get('id')}", 60, f"[P763] 绕行点 ({round(wx)},{round(wy)}) 在危险圈内，换另一侧 ({round(_alt763[1])},{round(_alt763[2])})")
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
                    _INF.log_every(a, f"p763:{e.get('id')}", 60,
                              f"[P763] {e['name']}（{e.get('level')} 级）在危险圈内、离路线 {round(d)} 码，我 40 码内只有 {_near763} 个队友，"
                              f"不单独绕过去，先不走这一段（最多拦 300 秒），等队长带人")
                    return []
    except Exception as ex763:   # noqa: BLE001
        _INF.log_every(a, "p763err", 600, f"[P763] 检查出错：{repr(ex763)[:100]}")
    _INF.log_every(a, f"lw:{e.get('id')}", 30,
              f"[赶路观察] {e['name']}（{e.get('level')} 级，警戒 {round(r)} 码）压在路线上"
              f"（最近 {round(d)} 码），先绕到 ({round(wx)},{round(wy)}) 再继续")
    return [(wx, wy, z)]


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
        _INF.log_every(a, "lw_err", 600, f"[赶路观察] 出错：{repr(ex)[:100]}")
    return _lib._walk_orig(a, x, y, z, tol, timeout)


def hearth_to_quests(m, party):  # noqa: F811
    if _DOM_questing_quests._fm_skip(m, party, "为任务中心改绑炉石"):
        return False
    return _hearth_to_quests_raw_fm(m, party)


def _walk_opp(a, x, y, z, tol, timeout):
    """队长赶路的每一段出发前：100 码内有值得顺手打的任务怪，就交回 leader_tick（它最前面的 _opp_hunt 会过去打）。"""
    try:
        mem = _B._lw_member(a)
        party = getattr(mem, "_party", None) if mem else None
        if party is not None and mem is party.leader and not party.cleanup \
                and time.time() - a.__dict__.get("_opp_walk_t", 0) >= _CONST.OPP_EVERY_S:
            a._opp_walk_t = time.time()
            e, title = _DOM_combat_hunting._opp_target(mem, party)
            if e:
                _INF.log_every(a, f"oppw:{e['id']}", 60, f"[顺手打] 赶路时看到 {e['name']}（{round(e.get('distance') or 0)} 码，"
                                                  f"[{title}] 要的），停下来去打")
                raise _lib.UnderAttack()
    except _lib.UnderAttack:
        raise
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(a, "oppw_err", 600, f"[顺手打] 赶路检查出错：{repr(ex)[:100]}")
    return _B._walk_raw_opp(a, x, y, z, tol, timeout)


def _p905_no_force(a):
    """P905：lib._p718_stuck_attack 用：自己在怪群点 P905_SELF_R 码内且血 ≥P905_HP_MIN% 时返回 True（不强制攻击，走撤退）。"""
    try:
        mem = _B._lw_member(a)
        party = getattr(mem, "_party", None) if mem else None
        if party is None or not _DOM_party_regroup._p905_hold(party, mem.pos, _B.P905_SELF_R):
            return False
        if ((getattr(a, "_last_status", None) or {}).get("hp_pct") or 100) < _B.P905_HP_MIN:
            return False
        _INF.log_every(a, "p905force", 30, "[P905] 在怪群点内被打，不强制攻击（撤退中），只还手打到自己的怪")
        return True
    except Exception:   # noqa: BLE001
        return False


def common_tick_status(m, party):  # common_tick 第 1 段（原语句 0–5），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct = _types.SimpleNamespace()   # 本 tick 的上下文：跨段共用的局部变量
    """Survival + class duties. Returns True if the tick was consumed."""
    _ctx.st = m.status()
    # P117：15:27–15:38 服务器故障时 status 的 level / hp_pct 是 None，下面的比较抛 TypeError 刷了 282 条。
    # 状态不完整（又不是死亡 / 灵魂）时这一 tick 直接跳过
    if isinstance(_ctx.st, dict) and _ctx.st.get("pos") is not None and \
            any(k in _ctx.st and _ctx.st[k] is None for k in ("level_num", "hp_pct")) and \
            (_ctx.st.get("life") or {}).get("state") in (None, "alive"):
        _INF.log_every(m.a, "status_none", 60, f"[服务器] {m.name} 状态不完整（level={_ctx.st.get('level_num')} "
                                          f"hp_pct={_ctx.st.get('hp_pct')}），跳过本轮")
        time.sleep(3)
        return True
    if _ctx.st.get("flying"):
        # P122：17:08 法师在飞往 Thelsamar 的空中，follower_tick「规划路线追上队长」发 move_to，补 buff / 绷带
        # 报 code 58 NOT_ON_TAXI，最后落在 (-5419,-2552,466) 的山上。飞行中什么都不做（不追队长、不施法），等落地
        if getattr(m, "_following", False):
            m._following = False
        _INF.log_every(m.a, "inflight", 120, "[飞行] 在空中，落地前不追队长、不施法")
        time.sleep(3)
        return True
    if _ctx.st.get("map") == 369:                      # 在矿道地铁地图里、又不是正在坐地铁：先走出去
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
            _INF.log_every(m.a, "tram_rescue", 120, f"[地铁] 出站出错：{repr(ex)[:100]}")
    elif time.time() - getattr(m, "_p765_tram", 0) < 600 and not _ctx.st.get("combat"):
        m._p765_tram = 0                          # P765：地铁到站后（铁炉堡出站口离 Soolie Berryfizz 约 80 码）补药水，只试一次
        _DOM_common_helpers.potion_stop(m, "地铁出站")
    try:      # P783：飞行落地 / 走到任一药水商人 250 码内、药水 <3 就补（原来只有银行 / 清包 / 地铁出站三个入口，Thelsamar 都不触发）
        if not _ctx.st.get("combat") and time.time() - getattr(m, "_p783_t", 0) > 20 and m.map is not None:
            m._p783_t = time.time()
            if _DOM_logistics_bags_bank._potion_count(m) < _B.P487_POTION_TARGET and _DOM_logistics_bags_bank.potion_vendors(m.map):
                _DOM_common_helpers.potion_stop(m, "落地/路过药水商人")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p783err", 600, f"[P783] 路过补药水出错：{repr(ex)[:80]}")
    return False



# ---------------- Party 的方法（从 brain.Party 纯搬迁，类里留同名转发）----------------


def Party__travel_attackers(self):
    return [(x, a) for x in self.members if self._alive(x)
            for a in x.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 30
            and not T.is_bad(a.get("id"))]


def Party__low_threat(self, att):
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
                _INF.log_every(self.leader.a, "p569_167", 30, f"[P569] [P167] 全队被 {len(_ids569)} 只怪打，不算单只低威胁，不拆队")
                return None
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(self.leader.a, "p569err", 300, f"[P569] 数攻击者出错：{repr(ex)[:80]}")
        a = att[0][1]
        if any((x.st.get("hp_pct") or 100) < 60 for x in self.members if self._alive(x)):
            return None
        ents = self.leader.look(limit=40)
        e = next((e for e in ents if e.get("id") == a.get("id")), None)
        lv = (e or {}).get("level") or a.get("level")
        if not lv or (e or {}).get("elite") or _DOM_common_helpers._strong_mob(self, a, ents):
            return None
        # P246：20:28 Riverpaw 营地里把「单只」当低威胁拆队，赶路的人穿营地被围、3 人死亡。80 码内敌对活怪 ≥5 只不拆队
        _crowd = [x for x in ents if x.get("kind", "creature") == "creature" and x.get("alive", True)
                  and x.get("reaction") == "hostile" and x.get("pos") and _lib.dist(self.leader.pos, x["pos"]) <= 80]
        if len(_crowd) >= 5:
            _INF.log_every(self.leader.a, "p246_crowd", 30,
                      f"[P246] 80 码内有 {len(_crowd)} 只敌对怪，{a.get('name')} 不算低威胁，不拆队")
            return None
        mn = _DOM_common_helpers._min_lvl(self)
        # P927：Dragonmaw Grunt/Scout（19–21 级）打队伍最低 23 级，差 2–3 级被 −3 门槛判成「不低威胁」，
        # 21:30–21:46 共 11 次全队停下；单只非精英、血量 ≥60%、周围怪 <5 时放宽到 −2
        if not mn or lv > mn - 2:
            return None
        if lv > mn - 3:
            _INF.log_every(self.leader.a, "p927", 30,
                      f"[P927] 单只低威胁怪 {a.get('name')}（{lv} 级，队伍最低 {mn} 级），{att[0][0].name} 自己打")
        return a
    except Exception:   # noqa: BLE001
        return None


def Party__travel_skirmish(self, att, a):
    """P167：单只低威胁怪：被攻击的人和离他最近的 1 人（含队长）解除跟随去打，其余人继续跟随队长。"""
    victim = att[0][0]
    others = [m for m in self.members if self._alive(m) and m is not victim]
    helper = min(others, key=lambda m: _lib.dist(m.pos, victim.pos)) if others else None
    fighters = [victim] + ([helper] if helper is not None else [])
    for f in fighters:
        if f is not self.leader and getattr(f, "_following", False):
            f.a._follow_watch = False
            try:
                f.a.call("stop_follow")
            except Exception:   # noqa: BLE001
                pass
            f._following = False
    _INF.log_every(self.leader.a, "gatherfight167", 20,
              f"[P167] 单只低威胁怪 {a.get('name')}，{len(fighters)} 人处理（{', '.join(f.name for f in fighters)}），"
              f"其余继续赶路")
    ts = [threading.Thread(target=lambda m=m: m.fight(a["id"], timeout=45), daemon=True) for m in fighters]
    [t.start() for t in ts]
    [t.join(60) for t in ts]
    for m in fighters:
        m.loot_nearby(40)


def Party__travel_fight(self, att):
    """有人进战斗：队长停下，全体解除跟随，一起打离得最近的那只。"""
    ld = self.leader
    # P190(A)：赶路遇到 ≥+8 级 / 稀有怪（12:58 Vultros）不停下来硬打，队长直接往反方向喊撤
    # P258：21:27 Duskwood 边 21 级 Rabid Dire Wolf（队伍最低 15–16 级，差 5–6 < 8）杀死队长，21:34 又杀一人；
    # 赶路时用更小的等级差 TRAVEL_FLEE_GAP（5）
    _fl = next(((x, a) for x, a in att if a.get("pos") and _DOM_common_helpers._flee_mob(self, a, _B.TRAVEL_FLEE_GAP)), None)
    if _fl is not None:
        _a = _fl[1]
        _sp = _a["pos"]
        if isinstance(_sp, dict):
            _sp = (_sp["x"], _sp["y"], _sp.get("z", 0))
        _DOM_common_helpers._note_strong_alert(self, _sp, _a.get("name") or "")
        _INF.log_every(ld.a, "p190_travel", 20,
                  f"[P190] 赶路时 {_fl[0].name} 被 {_a.get('name')}（高级/稀有）打，不停下硬打，全队撤")
        _DOM_common_helpers._retreat_from(ld, self, _sp, f"赶路遇 {_a.get('name')}", d=100)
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
                  and _lib.dist(ld.pos, e["pos"]) <= 80]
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
                     and _lib.dist(ld.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) <= _PW.PRESENT_R]
            _have = sum(_PW.member_power(x, _plv) for x in _pres) * (_PW.HEAL_MULT if _PW._healer_ok(_pres) else 1.0)
            _strong = any(_DOM_common_helpers._strong_mob(self, o) for o in _mobs)
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(ld.a, "p309pw", 300, f"[P309] 战力评估出错：{repr(ex)[:80]}")
            _mobs, _need, _have, _strong = [], 1e9, 0, True
        if _mobs and not _strong and _have >= _need:
            _INF.log_every(ld.a, "p309_fight", 30,
                      f"[P309] 80 码内有 {len(_crowd)} 只敌对怪，但真正打过来的 {len(_mobs)} 只战力 {_need:.1f}，"
                      f"在场 {len(_pres)} 人 {_have:.1f}，打得过，停下来打")
            _crowd = []
    if len(_crowd) >= 10:
        _cc = (sum(p[0] for p in _crowd) / len(_crowd), sum(p[1] for p in _crowd) / len(_crowd), ld.pos[2])
        try:
            _DOM_common_helpers._note_strong_alert(self, _cc, "敌对怪群")
        except Exception:   # noqa: BLE001
            pass
        _INF.log_every(ld.a, "p309_travel_crowd", 30,
                  f"[P309] 长途赶路时 80 码内有 {len(_crowd)} 只敌对怪，打过来的怪群战力 {_need:.1f} 超过在场 {_have:.1f}"
                  f"{'（有高级/稀有怪）' if _strong else ''}，不停下硬打，记危险点，全队撤")
        _DOM_common_helpers._retreat_from(ld, self, _cc, f"赶路遇 {len(_crowd)} 只怪群", d=100)
        return
    # P314：08:15–08:22 Riverpaw 营地方框内怪只有 2–5 只，P309 数量门槛没触发，「停下来战斗/协助」后 3 人次死亡。
    # 人在营地危险区（CAMP_ZONES）内且 30 分钟内这一带已有人死过：不按怪数判断，不停下硬打，全队撤出方框
    try:
        _hot314 = _B._camp_hot_long(ld.map, ld.pos)      # P573：30 分钟内没死人但 3 小时内死 ≥2 人的圈也算热点
    except Exception:   # noqa: BLE001
        _hot314 = 0
    if _hot314 and _DOM_common_helpers._p665_single_go(ld, self):     # P665：队长只被 1 只能打的怪缠住，不全队撤，落到下面「停下来一起打」
        _hot314 = 0
    if _hot314:
        _ap = [a.get("pos") for _x, a in att if a.get("pos")]
        _ap = [(p["x"], p["y"], p.get("z", 0)) if isinstance(p, dict) else p for p in _ap]
        _c314 = ((sum(p[0] for p in _ap) / len(_ap), sum(p[1] for p in _ap) / len(_ap), ld.pos[2])
                 if _ap else (ld.pos[0] + 1, ld.pos[1], ld.pos[2]))
        try:
            _DOM_common_helpers._note_strong_alert(self, _c314, "营地危险区")
        except Exception:   # noqa: BLE001
            pass
        _INF.log_every(ld.a, "p314_travel_camp", 30,
                  f"[P314][P573] 队长在营地危险区内（此处 170 码 30 分钟 / 3 小时内已死 {_hot314} 人次），被攻击也不停下硬打，全队撤出")
        _DOM_common_helpers._retreat_from(ld, self, _c314, "赶路遇营地危险区", d=100)
        return
    # P168(c)：08:36 Murloc 营地里 5 人同秒「赶路时被攻击，停下来战斗」，3 分钟 8 死。
    # 同时围上来的敌人 ≥5 只、或已有 ≥2 人倒地：不解除跟随硬打，队长往远离怪群重心的方向喊撤
    _foes = {a.get("id") for _x, a in att}
    _down = [x for x in self.members if not self._alive(x)]
    if len(_foes) >= 5 or (len(_foes) >= 3 and len(_down) >= 2):
        try:
            _hs = [e["pos"] for e in ld.look(limit=60) if e.get("kind", "creature") == "creature"
                   and e.get("alive", True) and e.get("reaction") == "hostile" and e.get("pos")
                   and _lib.dist(ld.pos, e["pos"]) <= 40]
            _c = (sum(p[0] for p in _hs) / len(_hs), sum(p[1] for p in _hs) / len(_hs)) if _hs else None
        except Exception:   # noqa: BLE001
            _c = None
        if _c is not None:
            _INF.log_every(ld.a, "p168_travel_retreat", 30,
                      f"[P168] 长途赶路遇 {len(_foes)} 只怪围攻（{len(_down)} 人倒地），不硬打，全队撤")
            _DOM_common_helpers._retreat_from(ld, self, _c, f"赶路遇 {len(_foes)} 只怪", d=60)
            return
    self._unfollow_all()
    try:
        x, y, z = ld.pos
        ld.a.call("move_to", x=x, y=y, z=z)          # 队长原地站住，别把怪拖着走
    except Exception:   # noqa: BLE001
        pass
    x, a = min(att, key=lambda xa: xa[1].get("distance") or 99)
    _INF.log_every(ld.a, "gatherfight", 20,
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


def Party__trip_aborted(self, t0):
    """P489：t0 之后队长喊过「全队撤」（_retreat_from 记下 party._trip_abort）就取消在途的行程。
    00:19 「全队去 Captain Grayson 接」在 P314 撤出、标危险区后没取消，队长单走进框死亡。"""
    ab = getattr(self, "_trip_abort", None)
    # 用户 2026-11-28「为啥是走过去，没飞行点？」：19:13 赤脊山的一次拦路（P441，2 只）记下的取消，到 19:33–19:48
    # 还在把艾尔文森林去 Dungar Longdrink 的行程一趟趟取消（t0 是长途行程最初的出发时间）。撤退只管当下：超过
    # TRIP_ABORT_TTL 秒的取消记录不再生效
    return bool(ab and ab[0] >= t0 and time.time() - ab[0] <= _B.TRIP_ABORT_TTL)


def Party__travel_breath(self):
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
            _INF.log_every(self.leader.a, "p753a", 30,
                      f"[P753] {', '.join(x.name for x in _w753)} 累计游泳 {round(_age753)} 秒，全员解除跟随先上岸")
        if sw and _age753 >= 15:
            self._travel_swim_n = max(getattr(self, "_travel_swim_n", 0), 1)   # 下面 +1 后 ≥2 → 放弃
            _INF.log_every(self.leader.a, "p753b", 30,
                      f"[P753] 水里累计游泳 {round(_age753)} 秒 ≥15，放弃这趟跟随赶路（不等凑够 2 次下水）")
    except Exception as ex753:   # noqa: BLE001
        _INF.log_every(self.leader.a, "p753err", 600, f"[P753] 游泳计时出错：{repr(ex753)[:80]}")
    if not sw:
        return False
    self._unfollow_all()
    n = getattr(self, "_travel_swim_n", 0) + 1
    self._travel_swim_n = n
    _INF.log_every(self.leader.a, "travelbreath", 30,
              f"[队长] 长途赶路：{', '.join(x.name for x in sw)} 在水里（第 {n} 次），解除跟随先上岸")
    time.sleep(3)
    return True


def Party__follow_travel(self, pos):
    """队员先跟随队长，队长再跑图；路上任何人被打就停下全体解除跟随打完，再重新跟随出发。
    跟随断了（有人离队长超过 45 码）就先把他叫回来。连续两次队长走不动，交回 gather 各自直接走。"""
    ld = self.leader
    deadline = time.time() + min(900, _lib.dist(ld.pos, pos) / 5 + 120)
    t_cap = time.time() + 1800                   # P129：每场战斗续 60 秒，总共最多 30 分钟
    stalls = 0
    self._travel_swim_n = 0
    t_start, p_start, hearth_tried = time.time(), ld.pos, False
    while time.time() < deadline and not self.stop and _lib.dist(ld.pos, pos) > 60:
        if self._trip_aborted(t_start):          # P489：赶路途中全队撤退过，取消这趟
            self._unfollow_all()
            return False
        for x in self.members:
            x.status()
        if not self._alive(ld):
            # P163：06:12:59 队长阵亡后残余队员仍按原路线赶路，06:15:25 战士和潜行者死在同一点 (-9943,580)。
            # 队长倒下就取消这趟赶路，原地不动（不让 gather 的各自直走接着走）
            _INF.log_every(ld.a, "travelleaderdead", 60, "[队长] 长途赶路：队长阵亡，取消这趟赶路，原地等")
            self._unfollow_all()
            return False
        if self._travel_breath():
            # P162：06:25–06:29 队长游了 78–244 秒，原来要 4 次下水才放弃；2 次下水就放弃
            if self._travel_swim_n >= 2:
                _lib.log(ld.a, f"[队长] 长途赶路：这条路 {self._travel_swim_n} 次下水，放弃这趟跟随赶路")
                return False
            continue
        # P162 第 3 条：赶路 ≥5 分钟、前进不到 100 码、离目的地还 >1000 码：按慢 5 倍试飞行 / 炉石
        # （06:21 出发 06:39 才用炉石，晚了 18 分钟，少走 1124 码）。每趟最多试一次
        if not hearth_tried and time.time() - t_start >= 300 and _lib.dist(ld.pos, pos) > 1000 \
                and _lib.dist(p_start, ld.pos) < 100 and not getattr(self, "_hearthing", False):
            hearth_tried = True
            _lib.log(ld.a, f"[赶路太慢] 长途赶路 {round((time.time() - t_start) / 60)} 分钟只前进 "
                      f"{round(_lib.dist(p_start, ld.pos))} 码，还剩 {round(_lib.dist(ld.pos, pos))} 码，试飞行 / 炉石")
            self._hearthing = True
            self._walk_slow = 5.0
            try:
                done = bool(_DOM_common_helpers.maybe_hearth(ld, self, list(pos)))
            except Exception as ex:   # noqa: BLE001
                _lib.log(ld.a, f"[赶路太慢] 炉石出错：{repr(ex)[:100]}")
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
        lag = [x for x in self.followers if self._alive(x) and _lib.dist(x.pos, lp) > 40]
        try:      # P762：追队飞行落地后在落地点留守（路线下水）的落后者，队长不叫他「走到我身边」（那条路要下水），留守超时后自然回到 lag
            _h762 = [x for x in lag if _DOM_common_helpers._p762_hold_active(x)]
            if _h762:
                _INF.log_every(ld.a, "p762lead", 120, f"[P762] {'、'.join(x.name for x in _h762)} 落地后路线下水、在落地点留守，队长不叫他们走到我身边")
                lag = [x for x in lag if x not in _h762]
        except Exception as ex762:   # noqa: BLE001
            _INF.log_every(ld.a, "p762lerr", 300, f"[P762] 队长侧留守检查出错：{repr(ex762)[:100]}")
        # P530（用户 2026-11-25「按 P530 修」）：20:14–20:44 四人在湖畔镇等卡在暴风城门外的法师 30 分钟、0 战斗。
        # 同一个人落后 >400 码累计等过 5 分钟，就不再等他（他自己追队飞行 / 炉石），队长照常出发
        _ls = self.__dict__.setdefault("_lag_since", {})
        for x in self.followers:
            if x in lag and _lib.dist(x.pos, lp) > 400:
                _ls.setdefault(x.name, time.time())
            else:
                _ls.pop(x.name, None)
        _gone = [x for x in lag if time.time() - _ls.get(x.name, time.time()) > LAG_WAIT_MAX]
        try:     # P799：没有飞行 / 炉石出口的落后者不点名「不再等」（13:01 Linyeshtwo 药水 0、无出口被放行后步行 22 秒死），留在 lag 里由队长来接
            _noexit = [x for x in _gone if not _DOM_common_helpers._p799_has_exit(x, self, (lp[0], lp[1]), _lib.dist(x.pos, lp))]
            if _noexit:
                _INF.log_every(ld.a, "p799lag", 300, f"[P799] {'、'.join(f'{x.name}（{round(_lib.dist(x.pos, lp))} 码）' for x in _noexit)} "
                                                f"等满 {LAG_WAIT_MAX // 60} 分钟但没有飞行 / 炉石出口，不点名「不再等」，队长回头接")
                _gone = [x for x in _gone if x not in _noexit]
        except Exception as ex799:   # noqa: BLE001
            _INF.log_every(ld.a, "p799lagerr", 300, f"[P799] 队长点名前检查出口出错：{repr(ex799)[:80]}")
        if _gone:
            # P693：队长点名「不再等」后，被点名的队员在 P493 / P494 / P440 立刻放行（见 _p693_released），不再各按各的上限等
            for x in _gone:
                self.__dict__.setdefault("_p530_gone", {})[x.name] = time.time()
            _INF.log_every(ld.a, "p530lag", 300, f"[P530] {'、'.join(f'{x.name}（{round(_lib.dist(x.pos, lp))} 码）' for x in _gone)} "
                                            f"已经等了 {LAG_WAIT_MAX // 60} 分钟以上，不再等，让他自己飞行 / 炉石追，队长照常出发")
            lag = [x for x in lag if x not in _gone]
        if lag:                                      # 太远开不了跟随：先走到队长身边
            sick = [x for x in lag if (_DOM_common_helpers.res_sick_left(x) > 0 or getattr(x, "_post_res", False))
                    and _lib.dist(x.pos, lp) <= _B.PICKUP_MAX_D]   # P319：>PICKUP_MAX_D 不回头接（和 gather 里同一条规则，原来两处矛盾）
            if sick:
                # P134 第 5 条：19:57:22 复活虚弱的牧师离队长 104 码，被叫去一个人追队，路上被 Defias 打死。
                # 刚复活 / 复活虚弱的队员落在后面时队长走过去接，不让他一个人穿过怪区
                x = max(sick, key=lambda x: _lib.dist(x.pos, lp))
                _INF.log_every(ld.a, "gathersick", 60,
                          f"[队长] 长途赶路：{x.name} 复活虚弱、离我 {round(_lib.dist(x.pos, lp))} 码，我先走过去接他")
                self._unfollow_all()
                _B.goto(ld.a, *x.pos, tol=10, timeout=min(120, _lib.dist(x.pos, lp) / 6 + 30), max_legs=10)
                ld.status()
                if _lib.dist(ld.pos, x.pos) > 40:
                    return False
                continue
            _INF.log_every(ld.a, "gatherwait", 60,
                      f"[队长] 长途赶路：{', '.join(f'{x.name}（离我 {round(_lib.dist(x.pos, lp))} 码）' for x in lag)}"
                      f" 离得太远，先走到我身边再跟随出发")
            self._unfollow_all()
            far_d = max(_lib.dist(x.pos, lp) for x in lag)
            wait_s = min(600, far_d / 6 + 45)            # 按距离给时间（跑速约 7 码/秒），队长原地等
            ts = [threading.Thread(target=_B.goto, args=(x.a, *lp),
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
                        _INF.log_every(ld.a, "p759", 30,
                                  f"[P759] 等落后者 {round(time.time() - _p759_t0)} 秒（wait_s {round(wait_s)}）时 "
                                  f"{_who} 被攻击，取消等待，回去一起打")
                        break
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(ld.a, "p759err", 60, f"[P759] 等落后者轮询出错：{repr(ex)[:100]}")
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
            if all(_lib.dist(x.pos, lp) > 40 for x in lag):
                return False                         # 跟不上（卡住）：交回 gather 各自直接走
            continue
        try:     # P951：队员复活虚弱未满（剩 ≥60 秒）且 hp<70% 时先等她，最多 120 秒；只在队伍最低 <27 级时生效
            _lv951 = min((x.level or 99) for x in self.members if self._alive(x))
            _sk951 = [x for x in self.followers if self._alive(x) and _DOM_common_helpers.res_sick_left(x) >= 60 and (x.st.get("hp_pct") or 100) < 70]
            _t951 = self.__dict__.setdefault("_p951_t0", 0)
            if _sk951 and _lv951 < 27:
                if not _t951 or time.time() - _t951 > 600:
                    _t951 = self._p951_t0 = time.time()
                if time.time() - _t951 < 120:
                    _INF.log_every(ld.a, "p951wait", 30, f"[P951] {'、'.join(x.name for x in _sk951)} 复活虚弱未满且 hp<70%，"
                                                    f"先等她（已等 {round(time.time() - _t951)} 秒，最多 120 秒），不带她长途出发")
                    time.sleep(2)
                    continue
            elif not _sk951:
                self._p951_t0 = 0
        except Exception as ex951:   # noqa: BLE001
            _INF.log_every(ld.a, "p951err", 300, f"[P951] 等虚弱队员出错：{repr(ex951)[:80]}")
        got = self._follow_all()
        _INF.log_every(ld.a, "followtravel", 120,
                  f"[队长] 长途赶路：{', '.join(f.name for f in got) or '没人'} 跟随我，"
                  f"出发（剩 {round(_lib.dist(ld.pos, pos))} 码）")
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
            if any(self._alive(x) and _lib.dist(x.pos, lp) > 45 for x in self.followers):
                broke = True                         # 跟随断了：停下把人叫回来
                break
        if th.is_alive():
            ld.a._cancel = True                      # 打断队长的跑图（_walk 每 1.2 秒检查一次）
            th.join(10)
            ld.a._cancel = False
        ld.status()
        if broke:
            self._unfollow_all()
        if _lib.dist(before, ld.pos) < 5 and not self._travel_attackers():
            stalls += 1
            if stalls >= 2:
                return False                         # 队长走不动：交回 gather 各自直接走
        else:
            stalls = 0
    return True


def Party__p590_route_risk(self, npc_name, pos, errand=False):
    """P590：队长现在位置 → pos 的直线上，30 码内有比队伍最高等级高 5 级以上的怪、或 150 码内有 2 小时内死亡点，
    返回原因文字，否则 None。≤300 码的近距离行程不查（和 _order_turnin_blocked 一致）。"""
    ld = self.leader
    if not pos or ld.map != 0:
        return None
    ld.status()
    a = tuple(ld.pos[:2])
    d = _lib.dist(a, pos)
    if d <= 300:
        return None
    try:      # 用户 2026-12-01「按建议全部处理」：11-30 22:54 / 23:50 从湿地去暴风城接死亡矿井任务，直线穿灼热峡谷 45–48 级怪被拒，
        # 两次都没接到；实际该走铁炉堡地铁。坐地铁划算（tram.worth）时只查到本侧地铁口这一段
        import tram as _tram590
        _tw = _tram590.worth(a, pos)
        if _tw and time.time() > getattr(self, "_tram_park", 0):
            pos = tuple(_tw[1][:2])
            d = _lib.dist(a, pos)
            if d <= 300:
                return None
    except Exception:   # noqa: BLE001
        pass
    try:      # P1001：12-02 12:10 全队去 Azar Stronghammer，路线（本地网格）经过 (-4101,-841) 的 28–29 级 Bluegill Raider，4 人被杀。
        # 出发前按杂事门槛（高 ≥4 级、仇恨半径 +10、自己 60 码内有才算已在高级区）查一遍本地网格路线；直线 _line_high 只看 ≥5 级。
        # 没有本地路线（nav 不可用 / 到不了）就不查，交给每段 goto 前 lib.nav_goto 的同一检查
        import danger as _dg1001
        _nav1001 = getattr(_lib, "_nav", None)
        _lv1001 = _DOM_common_helpers._min_lvl(self)
        if errand and _nav1001 is not None and _lv1001 and len(pos) >= 2:
            _z1001 = pos[2] if len(pos) > 2 and pos[2] is not None else ld.pos[2]
            _p1001, _d1001, _n1001 = _dg1001.safer_path(_nav1001, 0, tuple(ld.pos[:3]), (pos[0], pos[1], _z1001), _lv1001)
            _lz1001 = _dg1001.lethal_on_route(0, _p1001, tuple(ld.pos[:3]), _lv1001, gap=_dg1001.P1001_GAP,
                                              extra=_dg1001.P1001_EXTRA, home_r=_dg1001.P1001_HOME_R) if _p1001 else None
            if _lz1001:
                _why1001 = f"经过 {[round(_lz1001[0][0]), round(_lz1001[0][1])]}（{_lz1001[1]} 级怪刷新点，队伍最低 {_lv1001} 级，绕不开）"
                _INF.log_every(ld.a, f"p1001pre:{npc_name}", 600,
                          f"[P1001] 去 {npc_name} 的本地网格路线{_why1001}，这趟杂事不出发，30 分钟后重判")
                return _why1001
    except Exception as ex1001:   # noqa: BLE001
        _INF.log_every(ld.a, "p1001preerr", 600, f"[P1001] 出发前路线检查出错：{repr(ex1001)[:80]}")
    hi = _DOM_common_helpers._line_high(ld, self, a, pos, above=5)
    if hi:
        try:      # P749：记下挡路怪的等级，group_pickup_fit 据此把任务封到队伍最低等级 ≥ 怪等级 −2
            import re as _re749
            self._p749_lvl = (npc_name, int(_re749.search(r"有 (\d+) 级怪", hi[1]).group(1)), time.time())
        except Exception:   # noqa: BLE001
            pass
        return f"经过 {[round(v) for v in hi[0][:2]]}（{hi[1]}）"
    try:      # P846：路线沿线精英簇（Mo'grosh 营 19–20 级 Rank1 vs 队伍 22–24 级，_line_high 只比等级看不见）
        _el846 = _B._line_elite_pack(ld, self, a, pos)
        if _el846:
            _INF.log_every(ld.a, f"p846:{npc_name}", 600,
                      f"[P846] 去 {npc_name} 的路线经过 {[round(v) for v in _el846[0][:2]]}（{_el846[1]}），这趟不走，30 分钟后重判")
            return f"经过 {[round(v) for v in _el846[0][:2]]}（{_el846[1]}）"
    except Exception as ex846:   # noqa: BLE001
        _INF.log_every(ld.a, "p846err", 600, f"[P846] 路线精英簇检查出错：{repr(ex846)[:80]}")
    try:      # P923：派单入口再按 path_plan 实际路线查营地圈 / 精英簇（P846 只看直线，去 Fiora 的直线不过 Mo'grosh 营、实际路线末段全在营里）
        _r923 = _B._p923_route_block(ld, self, pos)
        if _r923:
            _INF.log_every(ld.a, f"p923:{npc_name}", 600, f"[P923] 去 {npc_name} 的{_r923}，这趟不走，30 分钟后重判")
            return f"经过{_r923}"
    except Exception as ex923:   # noqa: BLE001
        _INF.log_every(ld.a, "p923err", 600, f"[P923] 派单路线检查出错：{repr(ex923)[:80]}")
    n = min(40, int(d // 100))
    try:      # P724：离队长 ≤250 码的死亡点就是队伍现在站的这一带，不当路线风险（原来只豁免 100 码，出口走廊 100–250 码全被拦）
        _dp724 = [q for q in _DOM_common_helpers._recent_death_pts(7200) if _lib.dist(q, a) > P724_NEAR_DEATH]
    except Exception:   # noqa: BLE001
        _dp724 = None
    for i in range(1, n + 1):
        k = i / n
        p = (a[0] + (pos[0] - a[0]) * k, a[1] + (pos[1] - a[1]) * k)
        if _lib.dist(p, a) <= 100:
            continue                              # 起点附近不算，让人能走出来
        if _dp724 is not None:
            c = sum(1 for q in _dp724 if _lib.dist(q, p) <= 150)
        else:
            c = _DOM_common_helpers._recent_deaths_near(p[0], p[1], secs=7200, r=150)
        if c:
            _INF.log_every(ld.a, f"p590d:{npc_name}", 600, f"[P590] 路线上 {[round(v) for v in p]} 150 码内 2 小时有 {c} 人次死亡")
            return f"经过近 2 小时死亡点 {[round(v) for v in p]}（{c} 人次）"
        try:      # P921：60 分钟内水中 / 溺水死亡点不吃 P724 的「离队长 ≤250 码豁免」——19:58:50 队伍在湖边，派单去 Fiora 的路线穿湖，2 人溺水
            _dw921 = next((q for q in _DOM_common_helpers._p920_drown_pts() if _lib.dist(q, p) <= _CONST.P920_R), None)
            if _dw921:
                _INF.log_every(ld.a, f"p921:{npc_name}", 600, f"[P921] 去 {npc_name} 的路线 {[round(v) for v in p]} 离 60 分钟内水中死亡点不到 {_CONST.P920_R} 码，这趟不走")
                return f"经过 60 分钟内水中死亡点 {[round(v) for v in _dw921]}"
        except Exception:   # noqa: BLE001
            pass
    return None


def Party_p907_leg(self, dest):
    """P907：订单 boat 步的长途步行（bot/boat.py 的 party.gather(码头)）原来只走本地网格最短路，穿 Wetlands 中部 Mosshide 营心
    (-3050,-1690)（18:55–19:00 四人死亡）。a→dest 直线 / 到下一个中间点的直线离营心 < r+30 时，改去绕行中间点（每个先用本地网格验证
    能走到，走不到就换下一个）。解除：2026-12-02 08:00 或队伍最低 ≥27 级；没有可用中间点 / 出错时原样返回 dest（只记日志，不阻止）。"""
    try:
        ld = self.leader
        if ld.map != 0 or not dest or time.time() >= _B.P907_UNTIL or (_DOM_common_helpers._min_lvl(self) or 0) >= P907_SKIP_LV:
            return dest
        a = tuple(ld.pos[:3])

        def _hits(p, q):
            n = max(1, int(_lib.dist(p, q) // 60))
            return any(_lib.dist((p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n), P907_CAMP) <= P907_R + 30
                       for i in range(n + 1))
        _real_hit = False
        try:    # P907 重开：原来只查 a→dest 直线，实际路线（path_plan 检查点）绕进营心 / 水塘时直线不命中、[P907] 0 命中；改成再查实际路线点
            _rp, _real = _B._p923_route_pts(ld, dest)
            _real_hit = _real and any(_lib.dist(p, P907_CAMP) <= P907_R + 30 or _lib.dist(p, P907_POND) <= P907_POND_R for p in _rp)
        except Exception:   # noqa: BLE001
            pass
        if not _hits(a, dest) and not _real_hit:
            return dest
        _INF.log_every(ld.a, "p907hit", 120, f"[P907] 去 {[round(v) for v in dest[:2]]} 的{'实际路线' if _real_hit else '直线'}经过 Mosshide 营心 / 水塘，找绕行中间点")
        for w in P907_WAYPOINTS:
            if _lib.dist(a, w) <= 120 or _lib.dist(w, dest) >= _lib.dist(a, dest) or _hits(a, w):
                continue
            try:
                z = _lib._nav.find_height(0, w[0], w[1], a[2]) if _lib._nav else None
                wz = (w[0], w[1], z if z is not None else a[2])
                if _lib._nav and not _DOM_common_helpers._p713_find_path(ld, a, wz):
                    _INF.log_every(ld.a, f"p907nw:{w[0]}", 600, f"[P907] 中间点 {w} 本地网格走不到，换下一个")
                    continue
            except Exception:   # noqa: BLE001
                continue
            _INF.log_every(ld.a, "p907", 120, f"[P907] 去 {[round(v) for v in dest[:2]]} 的直线经过 Mosshide 营心 {P907_CAMP}（r{P907_R}），"
                                         f"先绕去中间点 {w}")
            return [wz[0], wz[1], wz[2]]
        _INF.log_every(ld.a, "p907none", 600, "[P907] 路线经过 Mosshide 营心但没有可用中间点，照原路线走（只记日志）")
    except Exception as ex907:   # noqa: BLE001
        _INF.log_every(self.leader.a, "p907err", 600, f"[P907] 绕行判断出错：{repr(ex907)[:80]}")
    return dest


def Party_at_npc(self, npc_name, pos, fn, only=None):
    """P1001：杂事行程（训练师 / 商人 / 交任务 / 飞行点等都经过这里）包一层：行程期间给每个队员的 agent 打 _p1001_errand 标记，
    lib.nav_goto 见到标记就用严格门槛（比自己高 ≥4 级的怪刷新点在路线上就拒绝出发，并经 _p1001_cb 写 _trip_abort 取消这趟，
    npc 30 分钟内不再专程去）。标记只在本次 at_npc 调用期间有效（finally 恢复，递归调用安全），不影响副本 / orders 行程。"""
    _prev1001 = []
    try:
        for _m in ([] if _B._is_fm(npc_name) else self.members):     # 飞行点（含去副本的飞行）不算杂事，不加新条件
            _ag = _m.a
            _prev1001.append((_ag, getattr(_ag, "_p1001_errand", 0), getattr(_ag, "_p1001_cb", None)))
            _ag._p1001_errand = 1
            _ag._p1001_cb = lambda why: setattr(self, "_trip_abort", (time.time(), why))
    except Exception as ex1001:   # noqa: BLE001
        _INF.log_every(self.leader.a, "p1001err", 600, f"[P1001] 设杂事标记出错：{repr(ex1001)[:80]}")
    try:
        return self._at_npc_run(npc_name, pos, fn, only)
    finally:
        for _ag, _e, _cb in _prev1001:
            _ag._p1001_errand = _e
            _ag._p1001_cb = _cb


def Party__at_npc_run(self, npc_name, pos, fn, only=None):
    """Bring the group to an NPC and run fn(member, npc_entity) for each member.
    P48：only=只有这些人要办事（训练师、买工具）。其他人最多等 3 分钟，没到就不等了。
    P51：15 分钟上限从出发时算（原来从 gather 之后算，实际等了 23 分钟）。"""
    t_start = time.time()
    _DOM_common_helpers.rescue_stranded_ghost(self)                      # P219：灵魂卡死的队友先去尸体处复活，不要一直「等」他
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
            _INF.log_every(self.leader.a, "p829wait", 20, f"[P829] 去 {npc_name} 前 {_lst829} 在战斗 / 血 <70%，先等他们（最多 60 秒）")
            time.sleep(2)
    except Exception as ex829:   # noqa: BLE001
        _INF.log_every(self.leader.a, "p829err", 300, f"[P829] 出发前等队员出错：{repr(ex829)[:80]}")
    skip = self.__dict__.setdefault("_npc_skip", {})
    # P355：16:21–16:33 队长离 Andrew Krighton 只有 72 码，但这个 NPC 15:10 从 1983 码外去时被记成「走不到」，
    # 之后每次「全队回城修理」都在黑名单里被秒拒，耐久 20% 的 3 个人一小时没修成。
    # 黑名单是针对远处走不到的行程；现在队长离 NPC ≤ P355_NEAR 码，且有人要修理，就无视黑名单，每 10 分钟最多试一次。
    _p355 = False
    if skip.get(npc_name, 0) > time.time() and pos and any(getattr(x, "_repair_now", False) for x in self.members):
        try:
            if _lib.dist(self.leader.pos, pos) <= _B.P355_NEAR and time.time() - self.__dict__.get("_p355_t", 0) > 600:
                self._p355_t = time.time()
                skip.pop(npc_name, None)
                _p355 = True
                _lib.log(self.leader.a, f"[P355] 队长离 {npc_name} 只有 {round(_lib.dist(self.leader.pos, pos))} 码，"
                                   f"有人要修理，无视「走不到」黑名单再去一趟")
        except Exception:   # noqa: BLE001
            pass
    try:      # P724：飞行点被 P590 封后，离队长 ≤500 码、封满 10 分钟仍没进展就解封（只对飞行点）
        if skip.get(npc_name, 0) > time.time() and pos and any(f.get("npc") == npc_name for f in _B._FMS):
            _B._p724_unblock(self, npc_name, _lib.dist(self.leader.pos, pos))
    except Exception:   # noqa: BLE001
        pass
    # 用户 2026-11-28「为啥是走过去，没飞行点？」：19:01 Lakeshire 的 Ariena Stormfeather（离队长 495 码）、
    # 19:33 暴风城的 Dungar Longdrink 都因为路上撤退 / 没走到被记「30 分钟内不再去」，全队只能步行 2500+ 码。
    # 飞行点是赶路的工具，不按普通 NPC 封 30 分钟：最多封 FM_SKIP_MAX 秒（已有的长封印也压到这么短）
    if _B._is_fm(npc_name) and skip.get(npc_name, 0) > time.time() + _B.FM_SKIP_MAX:
        skip[npc_name] = time.time() + _B.FM_SKIP_MAX
    if skip.get(npc_name, 0) > time.time():
        _INF.log_every(self.leader.a, f"npcskip:{npc_name}", 600,
                  f"{npc_name} 连续 2 趟没走到，{round((skip[npc_name] - time.time()) / 60)} 分钟内不再去")
        return {}
    try:      # P731：maybe_fly 的起飞闭包（a→b）在队长已站在落地点 b 旁、离起飞点 a 很远时直接作废：
        # 19:11 递归 262 层的旧调用栈每层都把全队从 Thor 步行 1875 码走回 Dungar 再飞回 Thor，两趟 13 分钟一个循环、一小时 0 经验。
        # 只看闭包里的 a / b，旧栈帧（闭包没有 dest）也适用；返回 {} 让调用方按「没人起飞」解栈
        _cv = dict(zip(getattr(fn, "__code__", None).co_freevars, fn.__closure__ or ())) if getattr(fn, "__code__", None) else {}
        if getattr(fn, "__qualname__", "").startswith("maybe_fly.") and "a" in _cv and "b" in _cv:
            _fa, _fb = _cv["a"].cell_contents, _cv["b"].cell_contents
            _lp = self.leader.pos
            if _lp and _lib.dist(_lp, (_fb["x"], _fb["y"])) < P731_LAND_R and _lib.dist(_lp, (_fa["x"], _fa["y"])) > P731_LAND_R:
                _INF.log_every(self.leader.a, f"p731:{_fa['npc']}:{_fb['npc']}", 300,
                          f"[P731] 队长已在落地点 {_fb['npc']} 旁（{round(_lib.dist(_lp, (_fb['x'], _fb['y'])))} 码），离起飞点 {_fa['npc']} "
                          f"{round(_lib.dist(_lp, (_fa['x'], _fa['y'])))} 码，不再走回去起飞，这道飞令作废")
                return {}
    except Exception as ex731:   # noqa: BLE001
        _INF.log_every(self.leader.a, "p731err", 300, f"[P731] 飞令作废检查出错：{repr(ex731)[:80]}")
    _d0 = _lib.dist(self.leader.pos, pos) if pos else 0
    if pos and not getattr(self, "_hearthing", False):
        self._hearthing = True
        try:
            _DOM_common_helpers.maybe_hearth(self.leader, self, pos)      # 长途先用炉石（省路才用）
            # 2026-12-01 10:05–10:19：两段飞行第一段（米奈希尔 → 铁炉堡）落地后 maybe_hearth 已返回，at_npc 接着让全队步行
            # 3993 码穿丹莫罗山区去暴风城（820 秒没走到）。跨暴风城 / 铁炉堡两侧的长途：落地后接着再试飞行 / 地铁（最多 3 轮），
            # 还是在另一侧就不步行，2 分钟后重试
            import tram as _tram_a
            for _ in range(3):
                self.leader.status()
                _sa, _sb = _tram_a.side(self.leader.pos), _tram_a.side(pos)
                if self.leader.map != 0 or not (_sa and _sb and _sa != _sb) or _lib.dist(self.leader.pos, pos) <= 1500:
                    break
                if not _DOM_common_helpers.maybe_hearth(self.leader, self, pos, hearth_ok=False):
                    break
            self.leader.status()
            _sa, _sb = _tram_a.side(self.leader.pos), _tram_a.side(pos)
            if self.leader.map == 0 and _sa and _sb and _sa != _sb and _lib.dist(self.leader.pos, pos) > 1500:
                _ent = _tram_a.IF_IN if _sa == "IF" else _tram_a.SW_IN
                if _lib.dist(self.leader.pos, _ent) > 150 and time.time() >= getattr(self, "_tram_park", 0):
                    # 地铁不划算多半是离本侧地铁口太远（已经走偏）：先全队走回本侧地铁口，下一轮就会坐地铁
                    _INF.log_every(self.leader.a, f"xside_go:{npc_name}", 120,
                              f"[跨城] 去 {npc_name} 要跨到另一侧，先回{'铁炉堡' if _sa == 'IF' else '暴风城'}地铁口"
                              f"（{round(_lib.dist(self.leader.pos, _ent))} 码）")
                    self.gather(_ent, tol=8)
                    return {}
                skip[npc_name] = time.time() + 120
                _INF.log_every(self.leader.a, f"xside:{npc_name}", 120,
                          f"[跨城] 去 {npc_name} 要从{'铁炉堡' if _sa == 'IF' else '暴风城'}一侧到另一侧"
                          f"（{round(_lib.dist(self.leader.pos, pos))} 码），飞行 / 地铁这轮没走成，不步行穿山，2 分钟后再试")
                return {}
        finally:
            self._hearthing = False
    # P590：训练师 / 商人 / 银行 / 专业 / 邮箱等个人事务行程都经过 at_npc，原来只有交任务 / orders 查 [高等级区]，
    # 01:12–01:17 「全队去 Michelle Belle 学 First Aid」步行穿 Duskwood 四人连死。出发前沿路线查高级怪和 2 小时内死亡点，
    # 先按「步行很慢」重试一次飞行 / 炉石；还是险就取消这趟，30 分钟内不再去（留到下次进城顺路办）
    try:
        _hz590 = self._p590_route_risk(npc_name, pos, errand=not _B._is_fm(npc_name))
        # P726：已在炉石 / 飞行尝试里（_hearthing 为真，如 maybe_fly 调 at_npc(起飞点)）时只做风险判断、不再调 maybe_hearth，
        # 否则 at_npc → maybe_hearth → maybe_fly → at_npc 无限递归（19:11 262 层 RecursionError）
        if _hz590 and getattr(self, "_hearthing", False):
            _INF.log_every(self.leader.a, f"p726:{npc_name}", 300, f"[P726] 去 {npc_name} 的路线{_hz590}，已在飞行 / 炉石尝试里，不再重入 maybe_hearth")
        elif _hz590:
            self._hearthing = True
            self._walk_slow = 4.0
            try:
                _DOM_common_helpers.maybe_hearth(self.leader, self, pos)
            finally:
                self._walk_slow = 1.0
                self._hearthing = False
            _hz590 = self._p590_route_risk(npc_name, pos, errand=not _B._is_fm(npc_name))
        if _hz590:
            skip[npc_name] = time.time() + 1800
            _lib.log(self.leader.a, f"[P590] 去 {npc_name} 的路线{_hz590}，飞行 / 炉石都到不了，这趟不步行去，30 分钟内不再专程")
            return {}
    except Exception as ex590:   # noqa: BLE001
        _INF.log_every(self.leader.a, "p590err", 600, f"[P590] 行程路线风险检查出错：{repr(ex590)[:80]}")
    got = self.grab_followers()
    reached = {}
    try:
        self.gather(pos)
        if self._trip_aborted(t_start):              # P489：行程中全队撤退过：取消，这个 NPC 30 分钟内不再去
            skip[npc_name] = time.time() + (_B.FM_SKIP_MAX if _B._is_fm(npc_name) else 1800)
            _lib.log(self.leader.a, f"[P489] 去 {npc_name} 的路上全队撤退过（{self._trip_abort[1]}），取消行程，30 分钟内不再去")
            return {}
        if pos and _B._npc_trip_reroute(self, npc_name, pos, t_start, _d0):     # P96 补充
            self.gather(pos)
        results = {}

        def one(m):
            try:      # P732：灵魂 / 死亡状态的人只走自己的复活流程，不接全队办事 goto（否则和去灵魂医者的 goto 抢同一个角色，a5 灵魂 33 分钟复活不了）
                if (m.st.get("life") or {}).get("state", "alive") != "alive":
                    _INF.log_every(m.a, "p732skip", 120, f"[P732] {m.name} 灵魂 / 死亡状态，不接队长去 {npc_name} 的 goto，只走自己的复活流程")
                    m._p706_unreached = None
                    reached[m.name] = False
                    return
            except Exception as ex732:   # noqa: BLE001
                _INF.log_every(m.a, "p732err", 300, f"[P732] 灵魂状态检查出错：{repr(ex732)[:80]}")
            try:      # P777：复活虚弱期的人离目的地 >150 码不接全队办事（战力折成 ~0.1，穿营地必死）；留在原地跟队 / 等队长
                if m is not self.leader and _DOM_common_helpers.res_sick_left(m) > 0 and pos and _lib.dist(m.pos, pos) > 150:
                    _INF.log_every(m.a, "p777skip", 120, f"[P777] {m.name} 复活虚弱期，离 {npc_name} {round(_lib.dist(m.pos, pos))} 码，不接全队办事，留原地")
                    m._p706_unreached = None
                    reached[m.name] = False
                    return
            except Exception as ex777:   # noqa: BLE001
                _INF.log_every(m.a, "p777err0", 300, f"[P777] 虚弱检查出错：{repr(ex777)[:80]}")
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
                        _INF.log_every(m.a, f"p846ab:{npc_name}", 60,
                                  f"[P846] 去 {npc_name} 的行程已取消（{self._trip_abort[1]}），{m.name} 不再发下一段 goto，结束这趟")
                        break
                except Exception as ex846:   # noqa: BLE001
                    _INF.log_every(m.a, "p846err2", 300, f"[P846] 行程取消检查出错：{repr(ex846)[:80]}")
                if _n706 >= 3 + _extra706:
                    # P714：再走一段只在 ①战斗中=False ②剩余 <1500 码 ③本人离队长 <600 码（或本人就是队长）
                    # ④最近 60 秒没被怪打 ⑤队长没放弃这趟 同时成立时做；否则放弃这趟（16:23–16:34 a3/a5 单人走 2000–3900 码死 2 人）
                    _ok714 = True
                    try:
                        _rem714 = _lib.dist(m.pos, pos) if pos else 0
                        _ldr714 = m is self.leader or _lib.dist(m.pos, self.leader.pos) < 600
                        _atk714 = bool(m.st.get("combat")) or time.time() - _last_att714[0] < 60
                        _lgu714 = skip.get(npc_name, 0) > time.time() or self._trip_aborted(t_start)
                        if _atk714 or _rem714 >= 1500 or not _ldr714 or _lgu714:
                            _ok714 = False
                            if not ent and pos and _rem714 > 100:
                                _INF.log_every(m.a, f"p714:{npc_name}", 60,
                                          f"[P714] 去 {npc_name} 还差 {round(_rem714)} 码，不再走一段"
                                          f"（战斗中/60 秒内被打={_atk714}，离队长={'近' if _ldr714 else '远'}，"
                                          f"队长放弃={_lgu714}），放弃这趟，往队长方向")
                    except Exception as ex714:   # noqa: BLE001
                        _INF.log_every(m.a, "p714err", 600, f"[P714] 检查出错：{repr(ex714)[:80]}")
                    if not ent and pos and _ok714 and _extra706 < 2 and _lib.dist(m.pos, pos) > 100 and not _DOM_common_helpers._gave_up(pos):
                        _extra706 += 1
                        _INF.log_every(m.a, f"p706:{npc_name}", 60,
                                  f"[P706] 去 {npc_name} {_n706} 段后还差 {round(_lib.dist(m.pos, pos))} 码"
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
                            _INF.log_every(m.a, f"p697:{npc_name}", 120, f"[P697] {m.name} 正在飞行，先不走去 {npc_name}，落地后再算路")
                        time.sleep(5)
                    if _waited697:
                        ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                except Exception as ex697:   # noqa: BLE001
                    _INF.log_every(m.a, "p697err", 300, f"[P697] 飞行等待出错：{repr(ex697)[:80]}")
                if ent or not pos or _lib.dist(m.pos, pos) <= 10:
                    break
                att = [a for a in m.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 30]
                if m.st.get("combat") and att:
                    _last_att714[0] = time.time()
                    m.fight(min(att, key=lambda a: a.get("distance") or 99)["id"], timeout=45)
                d = _lib.dist(m.pos, pos)
                try:      # P923：单人每段 goto（含 P706 补段 / P714 再走一段 / P755 / P796 重走）前按实际路线查营地圈 / 精英簇，
                    # 命中就不单人去，这个 NPC 30 分钟不再专程（20:16 Linyeshfive 单人去 Fiora 死在 Mo'grosh 营心）
                    _r923 = _B._p923_route_block(m, self, pos)
                    if _r923:
                        skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 1800)
                        _why706[0] = f"P923 路线被拦（{_r923}）"
                        _INF.log_every(m.a, f"p923seg:{npc_name}", 120,
                                  f"[P923] {m.name} 去 {npc_name} 还差 {round(d)} 码，这段{_r923}，不单人去，30 分钟内不再专程")
                        break
                except Exception as ex923:   # noqa: BLE001
                    _INF.log_every(m.a, "p923err2", 300, f"[P923] 单人路线检查出错：{repr(ex923)[:80]}")
                _p0766 = tuple(m.pos[:2])      # P766：这段 goto 的起点，用来判断这段到底挪没挪
                _t796 = time.time()
                _gr706 = _B.goto(m.a, *pos, tol=4, timeout=min(300, d / 5 + 60))   # P771：单段上限 300 秒
                _why706[0] = f"goto 返回 {_gr706}，{round(time.time() - t_start)} 秒，战斗中={bool(m.st.get('combat'))}"
                try:      # P813：山脊 goto 连续返回 False（每段最多 300 秒 + 补段）拖到 1362 秒才放弃。第一次失败起 >300 秒（不含被「协助」打断的）就放弃这个目的地
                    if _gr706:
                        _ff813[0] = 0.0
                    elif getattr(m.a, "_p796_t", 0) < _t796:
                        if not _ff813[0]:
                            _ff813[0] = _t796
                        elif time.time() - _ff813[0] > 300 and _lib.dist(m.pos, pos) > 100:
                            _INF.log_every(m.a, f"p813:{npc_name}", 120,
                                      f"[P813] 去 {npc_name} goto 连续失败 {round(time.time() - _ff813[0])} 秒，还差 {round(_lib.dist(m.pos, pos))} 码，放弃这个目的地")
                            m.status()
                            break
                except Exception as ex813:   # noqa: BLE001
                    _INF.log_every(m.a, "p813err2", 300, f"[P813] 连续失败检查出错：{repr(ex813)[:80]}")
                m.status()
                try:      # P926：lib 判陡坡带封路（goto 不再退回服务器路线）时，这个 NPC 10 分钟内不再专程去，别在陡坡里反复重试；到期自动解除
                    _l926 = (getattr(_lib, "_P926_STATE", None) or {}).get("last")
                    if not _gr706 and _l926 and time.time() - _l926[0] < 10:
                        skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 600)
                        _INF.log_every(m.a, f"p926:{npc_name}", 120, f"[P926] 去 {npc_name} 被陡坡带永久卡点 {list(_l926[1])} 挡住，"
                                  f"10 分钟内不再专程去（还差 {round(_lib.dist(m.pos, pos))} 码，改飞行 / 炉石由后续入口处理）")
                        break
                except Exception as ex926:   # noqa: BLE001
                    _INF.log_every(m.a, "p926err", 300, f"[P926] 陡坡带检查出错：{repr(ex926)[:80]}")
                try:      # P796：goto 因「停下来协助」队友战斗而中断，不是走不动：不计 P706 段数 / P771 / P755 停点，等一会儿再走（最多 6 次）
                    if not _gr706 and pos and getattr(m.a, "_p796_t", 0) >= _t796 and _int796[0] < 6 \
                            and not any(e["name"] == npc_name for e in m.look(limit=60)):
                        _int796[0] += 1
                        _n706 -= 1
                        _INF.log_every(m.a, "p796", 30, f"[P796] 去 {npc_name} 被「停下来协助」打断（第 {_int796[0]} 次），"
                                                   f"不计入走不动 / 段数，等 3 秒再走，离 NPC {round(_lib.dist(m.pos, pos))} 码")
                        time.sleep(3)
                        m.status()
                        continue
                except Exception as ex796:   # noqa: BLE001
                    _INF.log_every(m.a, "p796err", 300, f"[P796] 打断检查出错：{repr(ex796)[:80]}")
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
                        _mv766 = round(_lib.dist(m.pos[:2], _p0766))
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
                            _lib.log(m.a, f"[P766] 去 {npc_name} 的 goto 被队长取消（P695 / P305 放行或接管），"
                                     f"不算无陆路、不封 NPC（{_d766[0]}）")
                        elif _w766[0] < 2 and (_tr766 or (_mv766 < 3 and _off766 < 120)):
                            _w766[0] += 1
                            _act766 = "retry"
                            if _tr766 and _st766.get("map") != 369:
                                _lr766 = m.a.call("leave_transport")
                                _lib.log(m.a, f"[P766] 去 {npc_name} goto 失败时仍标记在交通工具上，先 leave_transport（{str(_lr766)[:80]}）")
                            _lib.log(m.a, f"[P766] 去 {npc_name} goto 失败但刚下地铁 / 在交通工具上（{_d766[0]}），"
                                     f"不计入同停点，等 15 秒再走（{_w766[0]}/2）")
                            time.sleep(15)
                            m.status()
                    except Exception as ex766:   # noqa: BLE001
                        _act766 = None
                        _INF.log_every(m.a, "p766err", 300, f"[P766] goto 失败原因检查出错：{repr(ex766)[:80]}")
                    if _act766 == "cancel":
                        break
                    if _act766 == "retry":
                        _n706 -= 1           # 这段不占 3 + 2 段的名额
                        continue
                try:      # P771：连续 2 段 goto 返回 False 且本段挪 <30 码（同一停点 60 码内）：不再补段重复同一条失败的路，
                    # 先 unstuck（每人 10 分钟 1 次），仍不动且炉石点比 NPC 近 ≥500 码就读炉石，否则放弃这趟
                    if not ent and not _gr706 and pos and not getattr(m.a, "_cancel", False):
                        _here771 = tuple(m.pos[:2])
                        if _lib.dist(_here771, _p0766) < 30 and (not _nm771 or _lib.dist(_here771, _nm771[-1]) <= 60):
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
                                _act771 = f"unstuck 挪 {round(_lib.dist(_pre771, m.pos))} 码（{str(_r771)[:60]}）"
                                if _lib.dist(_pre771, m.pos) > 5:
                                    _nm771[:] = []
                                    _lib.log(m.a, f"[P771] {m.name} 去 {npc_name} 停在 {[round(v) for v in _pre771]} 连续 2 段挪 <30 码，改 {_act771}，接着走")
                                    continue
                            if self.home and time.time() - self.hearth_at >= _CONST.HEARTH_CD and not getattr(self, "_hearth_block", None) \
                                    and _lib.dist(m.pos, pos) - _lib.dist(self.home, pos) >= 500 \
                                    and time.time() - getattr(m, "_solo_hearth_t", 0) > 3600:
                                m._solo_hearth_t = time.time()
                                m.a.call("use_item", item="Hearthstone")
                                time.sleep(13)
                                m.status()
                                _act771 = f"读炉石回 {self.home_name}"
                            _lib.log(m.a, f"[P771] {m.name} 去 {npc_name} 停在 {[round(v) for v in _pre771]} 连续 2 段挪 <30 码，改 unstuck / 炉石（本次：{_act771}）")
                            break
                except Exception as ex771:   # noqa: BLE001
                    _INF.log_every(m.a, "p771err", 300, f"[P771] 同停点不动检查出错：{repr(ex771)[:80]}")
                try:      # P755：同一停点（±20 码）连续 2 段 goto 返回 False = 该起点没有陆路（Redridge 湖南侧高地 → Ariena 要过水，
                    # 01:07 a3 同点 4 段 1305 秒）。先用本地网格路线试一次不穿湖的路；没有就不再重试，5 分钟内不再专程去
                    if not ent and not _gr706 and pos:
                        _stop755.append(tuple(m.pos[:2]))
                        if len(_stop755) >= 2 and _lib.dist(_stop755[-1], _stop755[-2]) <= 20:
                            _hz755 = _DOM_common_helpers._route_hazard(m, pos, ignore_camps=True)
                            try:      # P923：本地网格这一次也先查营地圈 / 精英簇，命中当作有风险（走下面「不再重试」）
                                if not _hz755:
                                    _r923b = _B._p923_route_block(m, self, pos)
                                    if _r923b:
                                        _hz755 = f"P923 {_r923b}"
                                        skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 1800)
                                        _INF.log_every(m.a, f"p923nav:{npc_name}", 120, f"[P923] {m.name} 去 {npc_name} 不走本地网格一次：{_r923b}，30 分钟内不再专程")
                            except Exception as ex923b:   # noqa: BLE001
                                _INF.log_every(m.a, "p923err3", 300, f"[P923] 本地网格前路线检查出错：{repr(ex923b)[:80]}")
                            if not _hz755 and _lib._nav and not (getattr(m, "_p755_navtried", 0) > time.time() - 600):
                                m._p755_navtried = time.time()
                                _lib.log(m.a, f"[P755] 去 {npc_name} 同一停点 {[round(v) for v in m.pos[:2]]} 连续 2 段 goto 失败，"
                                         f"本地网格路线不穿湖，改走本地网格一次")
                                try:      # P761：nav_goto 在队友被打时抛 UnderAttack（交回 tick 的信号），不能当「本地网格没走成」
                                    _lib.nav_goto(m.a, *pos, tol=4, timeout=min(300, d / 5 + 60))
                                except _lib.UnderAttack:
                                    m._p755_navtried = 0
                                    _stop755.clear()
                                    _INF.log_every(m.a, "p761", 60, f"[P761] 去 {npc_name} 本地网格一次被打断（队友被打），不计本地网格尝试，先打完再走")
                                    m.status()
                                    continue
                                m.status()
                                ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                                _stop755.clear()
                                if ent or _lib.dist(m.pos, pos) <= 10:
                                    continue
                                if getattr(m.a, "_cancel", False):    # P766：本地网格这一次是被队长取消的，不算没走成
                                    _lib.log(m.a, f"[P766] 去 {npc_name} 本地网格一次被队长取消（P695 / P305 放行或接管），不算无陆路、不封 NPC")
                                    break
                            _lib.log(m.a, f"[P755] 去 {npc_name} 停点 {[round(v) for v in m.pos[:2]]} 同点连续 2 段 goto 失败，"
                                     f"判定该起点无陆路（{_hz755 or '本地网格也没走成'}），不再重试，5 分钟内不再专程去"
                                     f"（P766 失败时状态：{_d766[0] or '未记录'}）")
                            skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 300)
                            break
                except Exception as ex755:   # noqa: BLE001
                    _INF.log_every(m.a, "p755err", 300, f"[P755] 同停点检查出错：{repr(ex755)[:80]}")
                if not ent and _B._same_stuck(m, pos, t_start) >= 2:
                    # P96 补充第 2 条：同一卡点已经两次「连续两段走不动」，不再按同一条路重试
                    _lib.log(m.a, f"去 {npc_name} 在 {[round(v) for v in m.pos]} 卡了 2 次，不再按原路重试")
                    try:     # P788：10:14 a3 在铁炉堡山体里同一卡点 2 次后只放弃、没改飞（Gryth Thurden 离 542 码）。
                        # 离队长 >600 码、不在战斗里时立刻试追队飞行（起点上限放宽到 P782_START_D），不等 3 分钟后别的入口再轮到
                        _lpk = self.leader.st.get("pos")
                        if m is not self.leader and _lpk and m.map == 0 and not m.st.get("combat") and not m.st.get("flying"):
                            _dk = _lib.dist(m.pos, (_lpk["x"], _lpk["y"]))
                            # P789：同一卡点已 ≥2 次（本分支进入条件）且离队长 ≤600 码（上下层山体直线近、走不通）时，
                            # 标记「卡住」，队长 10 分钟内不再为他原地等 / 补接（见 _p789_stuck_names）
                            try:
                                if _dk <= _CONST.P679_SKIP_D:
                                    party_s = self.__dict__.setdefault("_p789_stuck", {})
                                    party_s[m.name] = time.time()
                                    _lib.log(m.a, f"[P789] {m.name} 在 {[round(v) for v in m.pos]} 同一卡点 ≥2 次、离队长 {round(_dk)} 码（<{_CONST.P679_SKIP_D}，"
                                             f"追队飞行门槛不满足），标记卡住 {P789_STUCK_S} 秒：队长不再为他原地等 / 补接")
                            except Exception as ex789:   # noqa: BLE001
                                _INF.log_every(m.a, "p789err", 300, f"[P789] 标记卡住出错：{repr(ex789)[:80]}")
                            try:     # P788（复查补充）：铁炉堡城内（z>480）同一卡点 ≥2 次，goto / nav 在多层山体里走不出来，
                                # 换停点重试只会再卡（10:25–10:41 a3 同点 8 次）。炉石可用就直接读回绑定点，不再步行
                                if len(m.pos) > 2 and m.pos[2] > 480 and self.home and _lib.dist(m.pos, self.home) >= 500 \
                                        and time.time() - self.hearth_at >= _CONST.HEARTH_CD and not getattr(self, "_hearth_block", None) \
                                        and time.time() - getattr(m, "_solo_hearth_t", 0) > 600:
                                    m._solo_hearth_t = time.time()
                                    _lib.log(m.a, f"[P788] {m.name} 在城内山体 {[round(v) for v in m.pos]} 同一卡点 ≥2 次，读炉石回 {self.home_name}，不再步行换停点重试")
                                    m.a.call("use_item", item="Hearthstone")
                                    time.sleep(13)
                                    m.status()
                                elif len(m.pos) > 2 and m.pos[2] > 480:
                                    _INF.log_every(m.a, "p788nohs", 300, f"[P788] {m.name} 在城内山体同一卡点 ≥2 次，但炉石不可用（冷却 / 无绑定点 / 离绑定点 <500 码），仍等队长走近")
                            except Exception as ex788h:   # noqa: BLE001
                                _INF.log_every(m.a, "p788herr", 300, f"[P788] 城内卡点读炉石出错：{repr(ex788h)[:80]}")
                            if _dk > _CONST.P679_SKIP_D:
                                m._chase_fly_at = 0
                                m._p782_start = _B.P782_START_D
                                try:
                                    _ok788 = _DOM_common_helpers.chase_fly(m, self, _lpk, _dk)
                                finally:
                                    m._p782_start = 0
                                _lib.log(m.a, f"[P788] 去 {npc_name} 卡 2 次、离队长 {round(_dk)} 码，改追队飞行：{'已动身 / 起飞' if _ok788 else '飞不成'}")
                    except Exception as ex788:   # noqa: BLE001
                        m._p782_start = 0
                        _INF.log_every(m.a, "p788err2", 300, f"[P788] 卡点后改飞出错：{repr(ex788)[:80]}")
                    break
                if not ent and _DOM_common_helpers._gave_up(pos):
                    break                     # P67：goto 已「放弃这次行程」，这一趟不再重发
            # P618（主会话 2026-11-27 13:48）：暴风城 Dungar Longdrink z 109.7、站位 z 78，Lawrence Schneider 91 对 60，
            # xy 基本重合（dist 只算 xy ≤10），原条件 10 < dist 进不去，13:20–13:45 四次「到了但没看到」、飞行令空转 50 分钟。
            # xy 50 码内、高度差 >5 都按本地网格找楼梯 / 门上去
            if not ent and pos and len(pos) > 2 and pos[2] is not None and _lib.dist(m.pos, pos) <= 50 \
                    and abs(m.pos[2] - pos[2]) > 5:
                # P63：停在 Kharanos 酒馆外 33–39 码、高出 20 码（屋顶 / 二楼外）。服务器直线走过不去，
                # 用本地网格（含建筑 / 楼梯）规划一次从门口进去
                _tw = _B._trail_approach(pos, m.pos)
                _lib.log(m.a, f"离 {npc_name} {round(_lib.dist(m.pos, pos))} 码但高度差 {round(m.pos[2] - pos[2])} 码，"
                         + (f"照走通过的轨迹末段 {len(_tw)} 个点上去" if _tw else "按本地网格找门进去"))
                try:
                    if _tw:
                        for _wp in _tw:
                            _B.goto(m.a, *_wp, tol=3, timeout=25, max_legs=1)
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
                                and _lib.dist(m.pos, pos) <= 10 and abs(m.pos[2] - pos[2]) > 5)
            except Exception:   # noqa: BLE001
                pass
            reached[m.name] = bool(ent) or not pos or (_lib.dist(m.pos, pos) <= 10 and not _zbad618)
            if not ent and _zbad618:
                try:
                    skip[npc_name] = max(skip.get(npc_name, 0), time.time() + 300)   # P618：5 分钟内不再重发同一令
                    _INF.log_every(m.a, f"p618:{npc_name}", 300,
                              f"[P618] {npc_name} 在 z={round(pos[2])}，站在 z={round(m.pos[2])}，上不去，"
                              f"5 分钟内不再专程去")
                except Exception as ex618:   # noqa: BLE001
                    _lib.log(m.a, "[P618] 记录出错:", repr(ex618)[:80])
                return
            if not ent:
                if pos and _lib.dist(m.pos, pos) > 10:
                    _lib.log(m.a, f"没走到 {npc_name}（还差 {round(_lib.dist(m.pos, pos))} 码，"
                             f"停在 {[round(v) for v in m.pos]}；P706 最后一段 {_why706[0]}）")
                    m._p706_unreached = (npc_name, time.time())   # P706：maybe_fly 据此区分「没走到」和「到了没起飞」
                    try:      # P923 ③：P714 放弃这趟 / 没走到时人还在营地圈里，先走出圈再回队（20:21 营内复活后在圈里空转 30 分钟）
                        m.status()
                        _B._p923_exit_camp(m, f"去 {npc_name} 没走到（{_why706[0][:40]}）")
                    except Exception as ex923c:   # noqa: BLE001
                        _INF.log_every(m.a, "p923err4", 300, f"[P923] 放弃行程后出圈出错：{repr(ex923c)[:80]}")
                else:
                    _lib.log(m.a, f"到了 {npc_name} 旁边（{[round(v) for v in m.pos]}）但没看到这个 NPC")
                return
            if ent["distance"] > 4:
                _B.goto(m.a, *ent["pos"], tol=3.5)
            try:
                results[m.name] = fn(m, ent)
            except Exception as ex:      # one member failing must not stall the rest
                _lib.log(m.a, "npc action error:", repr(ex)[:120])
            # P122：fn 是起飞（maybe_fly）时人已经在空中，下面这些城镇顺手事（配方/附魔/分解）在空中做会报
            # code 58，也拖慢落地核对。飞行中直接跳过，落地后的城镇 NPC 互动再做
            if (m.status() or {}).get("flying"):
                return
            # 交任务 / 卖东西 / 学技能时人在城镇 NPC 旁，旅店火堆一般就在附近：顺手把肉做成食物
            try:
                P.cook_all(m, in_town=True)
            except Exception as ex:   # noqa: BLE001
                _lib.log(m.a, "cook error:", repr(ex)[:80])
            # 城镇里一般都有邮箱：顺手收邮件（另一队寄来的材料等）
            try:
                MAT.mail_in(m)
            except Exception as ex:   # noqa: BLE001
                _lib.log(m.a, "mail error:", repr(ex)[:80])
            # 顺路寄配方：只有另一队能用的配方，人在城镇邮箱旁时寄过去；刚收到的配方马上学（不专程跑邮箱）
            try:
                _B.recipes_in_town(m, self)
            except Exception as ex:   # noqa: BLE001
                _lib.log(m.a, "recipe mail error:", repr(ex)[:80])
            # 顺路处理装备：另一队能穿的寄过去，两队都穿不了的绿装交给附魔师分解（不专程跑邮箱）
            try:
                _B.gear_in_town(m, self)
            except Exception as ex:   # noqa: BLE001
                _lib.log(m.a, "gear mail error:", repr(ex)[:80])
            # 经过城镇：附近有修理商、装备耐久没满（哪怕 99%）就顺手修
            try:
                _B.town_repair(m)
            except Exception as ex:   # noqa: BLE001
                _lib.log(m.a, "repair error:", repr(ex)[:80])
            # 附近有银行：多余的材料存进仓库
            try:
                _B.town_bank(m)
            except Exception as ex:   # noqa: BLE001
                _lib.log(m.a, "bank error:", repr(ex)[:80])
            _DOM_common_helpers.potion_stop(m, "银行办完")           # P765：在城里药水不够就去附近药水商人买（内部 try）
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
                            if time.time() - _lead_t["t"] >= _B.P693_DEPART_MAX:
                                _lib.log(self.leader.a, f"[P695] 去 {npc_name}：队长已到场 {_B.P693_DEPART_MAX} 秒，"
                                                   f"{m.name} 还没到，不再等，放行（改读炉石 / 追队飞行）")
                                self.__dict__.setdefault("_p530_gone", {})[m.name] = time.time()   # 让 _p693_released 放行 → _p530_unstick
                                m.a._cancel = True
                                break
                            _dl_cap = _lead_t["t"] + _B.P693_DEPART_MAX
                        elif (m is self.leader and len(reached) >= len(self.members) - 1
                              and all(reached.get(y.name) for y in self.members if y is not self.leader)):
                            # P706：队长自己最后到（其余人都已到场），其余人最多等 P693_DEPART_MAX 秒（15:07–15:11 等了 11–15 分钟）
                            _lt = self.__dict__.setdefault("_p706_lead_late", {})
                            if _lt.get("k") != t_start:
                                _lt.clear()
                                _lt.update(k=t_start, t=time.time())
                            if time.time() - _lt["t"] >= _B.P693_DEPART_MAX:
                                _lib.log(self.leader.a, f"[P706] 去 {npc_name}：其余人都已到场 {_B.P693_DEPART_MAX} 秒，"
                                                   f"队长还没到（离目的地 {round(_lib.dist(m.pos, pos)) if pos else '?'} 码），不再等")
                                m.a._cancel = True
                                break
                            _dl_cap = _lt["t"] + _B.P693_DEPART_MAX
                        elif (m is not self.leader and not reached.get(self.leader.name)
                              and not ts[self.members.index(self.leader)].is_alive()):
                            # P826：队长自己的线程已结束但没走到（P714 放弃），其余人最多再等 120 秒就一起退出，
                            # 不让队长站在山坡上空等队员 5 分钟（19:20–19:25 在 Dragonmaw 警戒圈里被打死）
                            _gl = self.__dict__.setdefault("_p826_lead_gone", {})
                            if _gl.get("k") != t_start:
                                _gl.clear()
                                _gl.update(k=t_start, t=time.time())
                            _gcap = min(_B.P693_DEPART_MAX, 120)
                            if time.time() - _gl["t"] >= _gcap:
                                _lib.log(self.leader.a, f"[P826] 去 {npc_name}：队长已放弃（没走到）{_gcap} 秒，"
                                                   f"{m.name} 还没到，整队退出这趟行程，不再空等")
                                m.a._cancel = True
                                break
                            _dl_cap = _gl["t"] + _gcap
                        else:
                            _dl_cap = _dl
                    except Exception as ex695:   # noqa: BLE001
                        _dl_cap = _dl
                        _INF.log_every(self.leader.a, "p695err", 600, f"[P695] 队长到场后限时出错：{repr(ex695)[:80]}")
                    # P929：08:57:37 队长线程因「队友被打」结束后，主线程在这里 join 120 秒，期间谁也没跑 tick
                    # （breath_guard / P809 都不跑），队长 hp 21% 站在 Wetlands 湖边被 Fen Dweller 打死。
                    # 改成每 2 秒醒一次，给线程已结束、还在水里的人跑上岸逻辑
                    _p929_end = time.time() + min(120, max(1, min(_dl, _dl_cap) - time.time()))
                    while t.is_alive() and time.time() < _p929_end:
                        t.join(2)
                        _B._p929_idle_water_guard(self, ts)
                    # P478：队长自己卡住（买包行程 21:52–22:11 卡在 (-9316,-1851) 走了 19 分钟）也要按 P305 判走不到，不只管队员
                    if t.is_alive():
                        # P51 第 2 条：等人时每 2 分钟写一行，不再十几分钟没有日志
                        try:
                            _lp = ((getattr(m.a, "_last_status", None) or {}).get("pos") or {})   # goto 轮询时更新
                            _dd = round(_lib.dist((_lp["x"], _lp["y"]), pos)) if pos and _lp else "?"
                            # P826：_last_status 超过 60 秒没更新就是旧读数（线程已停时会显示「离目的地 0 码」），不当真
                            _lst826 = getattr(m.a, "_last_status_t", None)   # lib 没热更新到时没有这个属性，不判旧
                            if _lst826 and time.time() - _lst826 > 60:
                                _dd = "?"
                        except Exception:   # noqa: BLE001
                            _dd = "?"
                        _lib.log(self.leader.a, f"去 {npc_name}：等 {m.name}（离目的地 {_dd} 码，"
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
                                _lib.log(self.leader.a, f"[P305] {m.name} 离 {npc_name} {_dd} 码，5 分钟没靠近"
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
                    if _sp and _lib.dist((_sp.get("x", 0), _sp.get("y", 0)), pos[:2]) <= 30:
                        reached[m.name] = True
                        m.a._cancel = True      # 打断还在走的线程
                        _INF.log_every(self.leader.a, f"p677:{npc_name}:{m.name}", 300,
                                  f"[P677] {m.name} 实际已在 {npc_name} 旁（飞行落地），不算没走到")
                    else:
                        _still.append(m.name)
                stuck = _still
            except Exception as ex677:   # noqa: BLE001
                _INF.log_every(self.leader.a, "p677err", 600, f"[P677] 实时位置复核出错：{repr(ex677)[:80]}")
        if stuck:
            _lib.log(self.leader.a, f"去 {npc_name}：{', '.join(stuck)} {round((time.time() - t_start) / 60)} "
                               f"分钟还没走到，不再等")
            for m in self.members:
                if m.name in stuck and m is not self.leader:
                    m.a._cancel = True       # 打断他的寻路（release 时清掉）
            # P89 重开第 3 条：超时没走到的 NPC 2 小时内不再专程去（B 02:17 放弃 Kelv Sternhammer，02:33 又去）
            # P375：队长已经走到并办完事的 NPC（19:37 刚在 Verner 交完任务）不封：只是个别落后队员没到，
            # 封了会挡住之后回这个 NPC 交任务
            if reached.get(self.leader.name):
                _lib.log(self.leader.a, f"{npc_name}：队长已到场，只有 {', '.join(stuck)} 落后，不封这个 NPC")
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
                                   and _lib.dist((t["x"], t["y"]), (_t681["x"], _t681["y"])) <= 60]
                        if npc_name not in _grp681:
                            _grp681.append(npc_name)
                except Exception as ex681:   # noqa: BLE001
                    _INF.log_every(self.leader.a, "p681err", 600, f"[P681] 训练师封禁分级出错：{repr(ex681)[:80]}")
                for _n in _grp681:
                    skip[_n] = max(skip.get(_n, 0), time.time() + _dur681)
                _lib.log(self.leader.a, f"{npc_name} 记为走不到，{_dur681 // 60} 分钟内不再专程去")
                if len(_grp681) > 1:
                    _lib.log(self.leader.a, f"[P681] 同点同职业训练师一并记为走不到：{', '.join(_grp681)}（{_dur681 // 60} 分钟）")
        # 2026-11-21：办事期间排队的「交给附魔师分解」在所有人办完后依次当面交易（办事时队员的锁都被
        # grab_followers 占着，原来在 one() 里直接 trade 一律拿不到锁，20 秒超时报「失败」）
        try:
            _B._flush_de_queue(self)
        except Exception as ex:   # noqa: BLE001
            _lib.log(self.leader.a, "disenchant trade error:", repr(ex)[:80])
        # P27：全队都没走到算一趟失败；同一个 NPC 连续 2 趟失败，30 分钟内不再去（写盘，重启也保留）
        fails = self.__dict__.setdefault("_npc_fails", {})
        if reached and not any(reached.values()):
            if pos:     # P294：记下步行没走到的目的地，maybe_fly 下次去同一处时改飞
                _wf = [w for w in self.__dict__.setdefault("_walk_fail", []) if time.time() - w[1] < 3 * 3600]
                _wf.append(((pos[0], pos[1]), time.time()))
                self._walk_fail = _wf[-20:]
            fails[npc_name] = fails.get(npc_name, 0) + 1
            if pos and _DOM_common_helpers._gave_up(pos):
                fails[npc_name] = 2           # P67：寻路已判定走不到（15 分钟 ≥3 次 unreachable），一趟就停
            if fails[npc_name] >= 2:
                fails[npc_name] = 0
                skip[npc_name] = time.time() + (_B.FM_SKIP_MAX if _B._is_fm(npc_name) else 1800)
                _lib.log(self.leader.a, f"{npc_name} 连续 2 趟没走到，30 分钟内不再去")
                self.save()
        elif any(reached.values()):
            fails.pop(npc_name, None)
        return results
    finally:
        self.release(got)

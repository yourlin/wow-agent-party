"""survival / death_retreat：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401
import domains.common.constants as _CONST
import domains.common.helpers as _DOM_common_helpers  # noqa: E402  跨领域依赖
import domains._infra as _INF
import actions as _actions
import castgate as _gate
import classes as C
import danger as _danger0
import json as _json
import lib as _lib
import materials as MAT
import math as _math
import os as _os
import power as _power
import professions as P
import quests as Q
import rolectl as RC
import tactics as T
import threading
import time
import world
import domains.combat.hunting as _DOM_combat_hunting  # noqa: E402  跨领域依赖
import domains.crafting.sessions as _DOM_crafting_sessions  # noqa: E402  跨领域依赖
import domains.logistics.bags_bank as _DOM_logistics_bags_bank  # noqa: E402  跨领域依赖
import domains.movement.travel as _DOM_movement_travel  # noqa: E402  跨领域依赖
import domains.party.regroup as _DOM_party_regroup  # noqa: E402  跨领域依赖
import domains.questing.quests as _DOM_questing_quests  # noqa: E402  跨领域依赖


# ---------------- 常量（从 brain.py 搬来：只有本模块用）----------------
STRANDED_WAIT_MAX = 600  # P74：炉石冷却中、本地网格也走不出去时，最多原地等这么久
# P43：区域最低等级（东部王国，练级路线附近）。队伍最高等级 +5 还低于它，就算走进了危险区域
ZONE_MIN_LEVEL = {"Searing Gorge": 43, "Burning Steppes": 50, "Badlands": 35, "Blasted Lands": 45,
                  "Swamp of Sorrows": 35, "Stranglethorn Vale": 30, "Duskwood": 18, "Redridge Mountains": 15,
                  "Wetlands": 20, "Arathi Highlands": 30, "Hillsbrad Foothills": 20, "Alterac Mountains": 30,
                  "Deadwind Pass": 55, "The Hinterlands": 40, "Western Plaguelands": 51, "Eastern Plaguelands": 53}
CONTEST_PLAYER_R = 100   # P92：这么近有非本队玩家就算有人在清
SAFE_SEARCH = (0, 25, 50, 80, 120, 160)
HEALER_HERE_R = 60       # P115：灵魂就在某个灵魂医者这么近内，直接用这个
HEALER_TIE_D = 150       # P115：两个灵魂医者距离差在这么多码内算「差不多远」，选灵魂刚出来的那个墓地
P261_BAD_HEALER = (-10602.4, 293.6)   # P261：医者旁有高级怪的灵魂医者，x<-9900 且 y>200 的死亡不用它
P834_MATE_MAX = 60       # P834：≥4 只怪围攻时，最近队友超过这个距离（码）不步行撤过去
P777_SICK_RUN = 120    # P777：虚弱期撤退距离超过这么远（且怪不比人慢）就不撤，原地打
CORPSE_WAIT = 30         # P84 第 1 条：尸体旁只有普通怪时，等这么久再看一次
CORPSE_WAIT_MAX = 2      # 最多等这么多次，还不行才去灵魂医者处
CORPSE_WAIT_MAX_BROKEN = 6   # P109：装备快坏时多等（灵魂医者复活再掉 25% 耐久，坏装备打不动同级怪）
ESCAPE_DIST = (45, 70, 100)   # 撤离点离复活点的距离候选
ESCAPE_TIMEOUT = 50      # 复活后最多跑这么多秒
DUR_HEALER_MIN = 0.35    # 还没坏的装备里最低耐久低于这个比例：灵魂医者再扣 25% 就接近 0，尽量不用
P845_PACK_R = 60       # P845：精英簇半径
P845_NEAR_GAP = 4      # P845：单只精英等级 ≥ 队伍最低 -4 也算危险（19 级 Mo'grosh vs 22 级）
P628_UNREACH_R = 100     # P628：走不到的撤退点周围这么近（码）的点也算走不到
P639_SHARE_S = 20        # P639 重开：同一撤退令这么多秒内全队共用第一个人定的点
TURNIN_CAMP_N = 8        # P168：交任务点 80 码内敌对怪 ≥ 这么多只，算怪营
P704_WALK_MAX = 1500   # P704：目的地超过这么远按飞行 / 炉石 / 地铁到达，不按步行路线查营地圈
SICK_FOLLOW_MAX = 50       # 离队长超过这么远就往队长方向靠（只走安全的点）
SICK_FOLLOW_NEAR = 30      # 靠到离队长这么近就停
SICK_FOLLOW_FAR = 600      # 离队长超过这么远不步行跟（交给飞行 / 炉石 / P591）
P964_FOLLOW_EXTRA = 22     # P964：跟队长的落点要比 SICK_STANDOFF_PAD 再多留这么多（约 30 码）
P905_RETREAT_D = 150    # P905：队长发一次撤退，离怪群点这么远
P905_DEATH_N = 3         # P905 复查：P905_DEATH_R 码内 60 分钟死 ≥ 这么多人次（不含水中）就登记怪群点，不再只靠赶路被拦时那一次判定
P905_DEATH_R = 150
P905_DEATH_WIN = 3600
# ---- P928：同一片区 60 分钟内死 ≥3 人次 → 登记统一的临时危险区（并入 DYN_CAMP_ZONES，赶路 / 追队 / 汇合 / 选点 / 撤退点都经 _in_camp_zone 自动过）----
P928_WIN = 3600         # P928：统计窗口 60 分钟
P928_N = 3              # P928：窗口内同片区死亡 ≥ 这么多人次（水中不计，水域归 P840）
P928_R = 212            # P928：同片区 = 离某个死亡点 ≤ 212 码（300×300 格的半对角线；固定格会把 03:19 那一簇劈到两个格里）
P928_S = 5400           # P928：期限 90 分钟，每再死 1 人次延长 30 分钟，上限 4 小时
P928_EXT = 1800
P928_CAP = 14400
P928_LV_OFF = 2         # P928：队伍平均等级 ≥ 区内怪最高等级 −2 解除


def _revive_bad_attackers(m, st):
    """P230：10:15:58 队长去帮 Linyeshthree 时看不到那只 Defias Cutpurse（离它 189 码），GHOST_FAILS 连续 2 次
    就把它标成「服务器残留的攻击者」60 分钟（BAD_TARGETS 全队共用）。10:19:09 它真的贴在 Linyeshthree 身上打
    （[观察] 1 码），common_tick 的 near_att 和 _defend 都过滤掉 bad 攻击者，Linyeshthree 站着挨打 35 秒死亡。
    这里：战斗中、被标 bad 的攻击者 ≤6 码时看一眼视野，它活着且 ≤8 码就是真怪，解除标记让后面正常还手。"""
    try:
        if not st.get("combat"):
            return
        # P831：22:56 远程 Tunnel Rat Scout 站 13 码射击，原先只解除 ≤6 码的，Linyeshfive 被当成残留攻击者站着挨打 40 秒死亡。
        # 自己 10 秒内血量在降（≥5 个百分点）时，bad 攻击者 40 码内只要在视野里看得到就是真怪；否则仍按 ≤6 码判断
        _now = time.time()
        _hp = (m.st or {}).get("hp_pct")
        _hist = [h[1] for h in getattr(m, "_hp_hist", []) if _now - h[0] <= _B.STRONG_SAVE_WIN]
        _dropping = _hp is not None and bool(_hist) and max(_hist) - _hp >= 5
        _rng = 40 if _dropping else 6
        near_bad = [x for x in (st.get("attacker_details") or [])
                    if (x.get("distance") or 99) <= _rng and T.is_bad(x.get("id"))]
        if not near_bad:
            return
        if time.time() - getattr(m, "_revive_t", 0) < 3:
            return
        m._revive_t = time.time()
        ids = {x.get("id") for x in near_bad}
        for e in m.look(limit=40):
            if e.get("id") in ids and e.get("alive", True) and (e.get("distance") or 99) <= (_rng if _dropping else 8):
                T.BAD_TARGETS.pop(e["id"], None)
                T.TARGET_FAILS.pop(e["id"], None)
                T.GHOST_FAILS.pop(e["id"], None)
                _INF.log_every(m.a, f"revive:{e['id']}", 30,
                          f"[P230][P831] {e.get('name')} 被标成残留攻击者，但在 {round(e.get('distance') or 0)} 码内打我"
                          f"（血量在降={_dropping}），解除标记并还手")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "revive_err", 300, f"[P230] 出错：{repr(ex)[:80]}")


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
    _w = win or _CONST.STRANDED_WIN
    recent = [s for s in _lib.STUCK if s[4] - 7200 > now - _w]
    hits = []
    for s0 in recent:
        if _lib.dist(me, (s0[2], s0[3])) >= 200:
            continue
        cl = [s for s in recent if _lib.dist((s0[2], s0[3]), (s[2], s[3])) < 50]   # P715：30→50 码簇
        if len(cl) > len(hits):
            hits = cl
    if hits:
        _INF.log_every(m.a, "stranded_diag", 120,
                  f"[卡点诊断] {[round(v) for v in me[:2]]} 附近卡点 {len(hits)} 次（窗口 {round(_w / 60)} 分钟，"
                  f"需要 {_B.STRANDED_N} 次），炉石点 {'有' if party.home else '没有'}，"
                  f"炉石冷却剩 {round(max(0, _CONST.HEARTH_CD - (now - party.hearth_at)) / 60)} 分钟")
    # P822：第二个触发条件。502 重进时 goto 线程直接退出、不留「走不动」记录，卡点计数永远凑不到 STRANDED_N；
    # 队伍 NOHIT_MIN 分钟没有一场战斗、炉石好了、家比现在更适合（离 anchor 不远于 1.2 倍）就走下面同一条炉石分支
    _nohit = False
    try:
        _nohit = len(hits) < _B.STRANDED_N and _DOM_combat_hunting._p822_no_fight(m, party, now)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p822_err", 600, f"[P822] 无战斗触发判断出错：{repr(ex)[:100]}")
    if len(hits) < _B.STRANDED_N and not _nohit:
        return False
    if not party.home:
        _INF.log_every(m.a, "stranded", 600, f"困在 {[round(v) for v in me]} 下不去，但没有绑炉石，只能继续试")
        return False
    left = _CONST.HEARTH_CD - (now - party.hearth_at)
    if left > 0:
        # P74：19:50 B 队长卡在 (-5414,-233) 山坡，炉石还要 46 分钟，「原地等冷却」12 分钟、全队 0 战斗。
        # 先把这片记为卡点（探索 30 分钟内避开），再用本地网格规划去走得通的点；都不行最多等 10 分钟。
        try:
            _DOM_movement_travel._stuck_area(party)
        except Exception:   # noqa: BLE001
            pass
        if _DOM_movement_travel._nav_escape(m, party, hits):
            return True
        since = getattr(party, "_stranded_since", 0)
        if not since or now - since > STRANDED_WAIT_MAX + 1200:
            party._stranded_since = since = now
        if now - since > STRANDED_WAIT_MAX:
            _INF.log_every(m.a, "stranded_giveup", 600, f"困在 {[round(v) for v in me]} 已等 "
                      f"{round((now - since) / 60)} 分钟，不再等炉石，换个方向继续")
            return False
        _INF.log_every(m.a, "stranded", 600, f"困在 {[round(v) for v in me]} 下不去（10 分钟内卡了 {len(hits)} 次），"
                  f"本地网格也没走出去，炉石还要 {round(left / 60)} 分钟，最多原地等 {STRANDED_WAIT_MAX // 60} 分钟")
        party._stranded_wait = now
        return True                                   # 别再往同一个地方走
    party._stranded_since = 0
    if _nohit:
        party._p822_t = now
        _lib.log(m.a, f"[P822] 队伍 {_B.NOHIT_MIN} 分钟没有战斗，炉石已好，全队炉石回 {party.home_name}")
    _lib.log(m.a, f"困在 {[round(v) for v in me]} 下不去（10 分钟内卡了 {len(hits)} 次），全队炉石回 {party.home_name}")
    got = party.grab_followers()
    try:
        ts = [threading.Thread(target=mem.a.call, args=("use_item",), kwargs={"item": "Hearthstone"})
              for mem in party.members]
        [t.start() for t in ts]
        [t.join() for t in ts]
        time.sleep(13)
        party.hearth_at = time.time()
        party.save()
        _DOM_movement_travel._rehearth(party)
        _DOM_movement_travel._mark_hearth(party)
    finally:
        party.release(got)
    _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
    return True


def danger_members(party):
    top = max((x.level or 1) for x in party.members)
    out = []
    for x in party.members:
        z = x.st.get("zone")
        if ZONE_MIN_LEVEL.get(z or "", 0) <= top + 5:
            continue
        # P770：飞行中（及刚落地 10 秒内）的人只是路过航线区，zone 是航线下方的区域，不算高级区
        try:
            if x.st.get("flying"):
                x._p770_fly_t = time.time()
            if time.time() - getattr(x, "_p770_fly_t", 0) < 10:
                _INF.log_every(x.a, "p770", 60, f"[P770] {x.name} 在飞行中经过 {z}，不算高级区")
                continue
        except Exception as ex:   # noqa: BLE001
            _lib.log(x.a, f"[P770] 飞行判断出错: {ex}")
        out.append((x, z))
    return out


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
    ready = [x for x in party.members if _alive(x) and _DOM_movement_travel.hearth_left(party, x) <= 0
             and _lib.dist(x.pos, party.home) > 200 and not x.st.get("flying")]   # P770：飞行中读不了炉石
    # P137 第 2 条：21:13–21:14 炉石没回到旅店后每 15 秒重读一次（共 7 次），失败后 HEARTH_FAIL_CD 秒内不重读
    if ready and time.time() - getattr(party, "_dz_hearth_fail_t", 0) < _B.HEARTH_FAIL_CD:
        _INF.log_every(m.a, "dz_hearth_cd", 30, f"[高级区] 刚读过炉石没回去，{_B.HEARTH_FAIL_CD} 秒内不重读，先离开游荡怪")
        ready = []
        time.sleep(3)
        return True
    if ready:
        _lib.log(m.a, f"{who} 走进了远高于队伍等级的区域，{'、'.join(x.name for x in ready)} 用炉石回 {party.home_name}")
        got = party.grab_followers()
        try:
            party._unfollow_all()
            time.sleep(1.5)
            ts = [threading.Thread(target=mem.a.call, args=("use_item",), kwargs={"item": "Hearthstone"})
                  for mem in ready]
            [t.start() for t in ts]
            [t.join() for t in ts]
            time.sleep(13)
            hb = _DOM_movement_travel.hearth_by(party)
            for mem in ready:
                mem.status()
                if _lib.dist(mem.pos, party.home) < 200:      # 真回到旅店才算用掉
                    hb[mem.name] = time.time()
                else:
                    party._dz_hearth_fail_t = time.time()
                    _lib.log(mem.a, "[高级区] 炉石没回到旅店（被打断？），不记冷却，60 秒后再读")
            party.hearth_at = max(hb.values())
            party._trip = None
            party.focus = None
            party.cleanup = False                        # 第 41 轮小问题：别把 49 分钟前的修理专程带到新地方执行
            party.save()
        finally:
            party.release(got)
        return True
    # P132 第 2 条：炉石没好时，队长不发起去接人、中点汇合、修理 / 清包专程，原地等炉石
    waits = [x for x in party.members if _lib.dist(x.pos, party.home) > 200]
    if not waits:
        return False
    nxt = min((_DOM_movement_travel.hearth_left(party, x) for x in waits if _alive(x)), default=0)
    # P688：原地等炉石加时限。12:32–12:44 队长在 (-7971,427)（status.zone 回 Burning Steppes）原地等 12 分钟，a4 被卡在暴风城。
    # 队长自己不在高级区且被标的人离队长 <150 码（标签可疑）→ 不吃 tick；等满 120 秒仍没走 → 队伍一起走回炉石点，炉石好了再由上面读
    try:
        _now = time.time()
        _w0 = getattr(party, "_dz_wait_t0", 0)
        if not _w0 or _now - getattr(party, "_dz_wait_seen", 0) > 30:
            _w0 = party._dz_wait_t0 = _now
        party._dz_wait_seen = _now
        _lead_bad = any(x is m for x, _z in bad)
        if not _lead_bad and all(_lib.dist(x.pos, m.pos) < 150 for x, _z in bad):
            _INF.log_every(m.a, "p688_a", 120, f"[P688] 队长自己不在高级区、{who} 离队长 <150 码，高级区判定不吃 tick")
            return False
        if _now - _w0 > 120 and not any(x.st.get("combat") for x in party.members):
            _INF.log_every(m.a, "p688_b", 60, f"[P688] 高级区原地等超过 {round(_now - _w0)} 秒，改走回 {party.home_name}"
                      f"（离 {round(_lib.dist(m.pos, party.home))} 码，炉石 {round(nxt / 60)} 分钟后好）")
            _B.goto(m.a, party.home[0], party.home[1], party.home[2], tol=15, timeout=90, max_legs=4)
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p688_err", 120, f"[P688] 出错：{repr(ex)[:80]}")
    _INF.log_every(m.a, "dangerzone", 120, f"[高级区] {who}，炉石 {round(nxt / 60)} 分钟后好"
              f"{'（还有人是灵魂 / 尸体，先复活）' if any(not _alive(x) for x in waits) else ''}，"
              f"原地等，不去接人、不汇合、不专程修理")
    time.sleep(3)
    return True


def _safe_pull_ents0(m, party, ents):
    """P80 重开第 1、2 条：有队员在战斗时不过滤（被打照常反击）。否则从可攻击目标里去掉
    ① 超过 PULL_MAX 码的怪，② 站在游荡高级怪（≥ 队伍等级 + ROAMER_ABOVE）「spawndist + ROAMER_PAD」范围内的怪。
    NPC、物体等非可攻击实体原样保留。"""
    if any(x.st.get("combat") for x in party.members):
        # P472：没有治疗的队伍战斗中不再追加满血、没打过来的怪（21:17 先判「不开」、战斗一开始过滤整个失效又去「集火」
        # 第 2、3 只，21:18 团灭）。已在打我们的怪、血量不满的怪照常保留
        if not _DOM_combat_hunting._no_healer(party):
            return ents
        _att = {a.get("id") for x in party.members for a in x.st.get("attacker_details") or []}
        _out = []
        for e in ents:
            if (_DOM_combat_hunting.attackable(e) and e.get("id") not in _att
                    and (e.get("hp") or {}).get("pct", 100) >= 100):
                _INF.log_every(m.a, f"p472skip:{e.get('id')}", 120,
                          f"[P472] 没有治疗且在战斗中，不追加满血的 {e.get('name')}")
                continue
            _out.append(e)
        return _out
    plv = _DOM_common_helpers.party_level(party) + _B.ROAMER_ABOVE
    out = []
    for e in ents:
        if not _DOM_combat_hunting.attackable(e):
            out.append(e)
            continue
        if (e.get("distance") or 0) > _B.PULL_MAX:
            continue
        p = e.get("pos")
        ro = _DOM_combat_hunting._roamer_near(m.map, p, plv) if p else None
        if not ro and p and _DOM_party_regroup._near_strong_spot(party, p, _B.STRONG_SPOT_R):
            # P181：Dust Devil 等游荡高级怪最近 30 分钟在这一带打过人（_strong_spots），出没点 70 码内的怪不开，
            # 不然队伍一直在它的游荡圈里刷怪（09:42–11:02 同一圈死 5 次）
            # P194：半径 70 → STRONG_SPOT_R(150)，14:39 选的刷怪点离出没点 90 码，70 码挡不住
            _INF.log_every(m.a, f"spotpull{round(p[0] / 20)},{round(p[1] / 20)}", 300,
                      f"[P181] {e['name']} 在高级/稀有怪最近出没点 {_B.STRONG_SPOT_R} 码内，不开")
            continue
        if ro:
            _INF.log_every(m.a, f"roampull{round(p[0] / 20)},{round(p[1] / 20)}", 300,
                      f"{e['name']} 在 {ro[1]} 级 {ro[0]} 的游荡范围内，不开")
            continue
        out.append(e)
    return out


def _note_contested(m, party, name, raw):
    """P92：到了刷新点没有活怪时，看 look 里的尸体和别的玩家。100 码内有非本队玩家，或附近有
    ≥CONTEST_CORPSES 只同级尸体（本队最近 3 分钟没在这打过），就把这片标成「有人在清」20 分钟。
    结果记在 party._contest_last（给「连续 2 次没找到」的分支用，不计入退避翻倍）。"""
    ours = _DOM_combat_hunting._our_names()
    glv = _DOM_common_helpers.party_level(party)
    others = sorted({e.get("name") for e in raw if e.get("kind") == "player" and e.get("name")
                     and e.get("name") not in ours and not str(e.get("name")).startswith("Linyesh")
                     and (e.get("distance") or 0) <= CONTEST_PLAYER_R})
    corpses = [e for e in raw if e.get("kind") == "creature" and not e.get("alive", True)
               and (e.get("level") or 0) >= glv - 4]
    # P92 重开：尸体留得比 3 分钟久，改看本队 20 分钟内在这 CONTEST_R 码里打过没有
    now0 = time.time()
    fought = (now0 - getattr(party, "_hunt_t", 0) < 180
              or any(now0 - t < 1200 and _lib.dist(m.pos, p) < _B.CONTEST_R
                     for p, t in party.__dict__.get("_hunt_spots", [])))
    # P92 再开：只看尸体会把本队自己（赶路途中、不走 _hunt_spots 的战斗）杀的怪当成别人在清
    # （13:07 Mangeclaw「玩家 无，尸体 3」）。必须附近有非本队玩家，否则按「刷怪点没有怪」处理。
    if not others:
        return False
    now = time.time()
    areas = [a for a in party.__dict__.get("_contested", []) if a[2] > now]
    if not any(_lib.dist(a, m.pos) < 60 for a in areas):
        areas.append((m.pos[0], m.pos[1], now + _CONST.CONTEST_PARK))
        _lib.log(m.a, f"[有人在清] {name} 一带 ({round(m.pos[0])}, {round(m.pos[1])})（玩家 "
                 f"{'/'.join(others) or '无'}，尸体 {len(corpses)}），这 {_B.CONTEST_R} 码 {_CONST.CONTEST_PARK // 60} 分钟不来")
    party._contested = areas
    party._contest_last = (name, now)
    # P101：锁定来源被截走的原因就是别的玩家在清：列出了非本队玩家时立即解锁，按「有人在清」的 20 分钟避让走
    lk = _DOM_questing_quests._src_lock(party)
    if others and lk:
        party._src_lock_v = None
        party._src_arr = None
        party._src_open = None
        party.__dict__.get("_src_trips", {}).pop((lk[0], lk[1]), None)
        _lib.log(m.a, f"[锁定来源] {lk[1][1]}（任务 {lk[0]}）一带有别的玩家（{'/'.join(others)}）在清，解除锁定")
    return True


def _p923_zone_at(m, include_dyn=True):
    """P923：m 所在的营地圈 ((cx, cy), r)（CAMP_ZONES + 动态 / 冻结圈；include_dyn 时也算 DYN_CAMP_ZONES 里不进 _p649_zones 的圈），
    用户指令 zone_ok 放行的点（_in_camp_zone 为假且不在 DYN 原始圈）不算。不在任何圈返回 None。"""
    q = tuple(m.pos[:2])
    if m.map != 0 or _p901_order_camp(q):      # P901：用户指令 zone_ok 圈内不拦
        return None
    zs = [(tuple(c), r) for c, r in list(_B.CAMP_ZONES) + _p649_zones() if _lib.dist(q, c) <= r]
    if zs and not _in_camp_zone(m.map, m.pos):
        zs = []
    if include_dyn:
        now = time.time()
        zs += [((z[0], z[1]), z[2]) for z in list(_B.DYN_CAMP_ZONES) if z[3] > now and _lib.dist(q, (z[0], z[1])) <= z[2]]
    if not zs:
        return None
    return max(zs, key=lambda z: z[1] - _lib.dist(q, z[0]))      # 陷得最深的那个圈


def _p649_zones():
    """P649：当前有效的动态圈 [((cx,cy), r)]；到期 / 队伍最低等级 ≥ 圈内最高怪等级 +2 的剔除。P664：并入 freeze_zones.json 的冻结圈。"""
    try:
        now = time.time()
        _B.DYN_CAMP_ZONES[:] = [z for z in _B.DYN_CAMP_ZONES if z[3] > now]
        return [((z[0], z[1]), z[2]) for z in _B.DYN_CAMP_ZONES if not (len(z) > 5 and z[5])] + _B._p664_freeze_zones()
    except Exception:   # noqa: BLE001
        return []


def _in_camp_zone(map_id, q):
    try:
        if map_id != 0 or not any(_lib.dist(q, c) <= r for c, r in list(_B.CAMP_ZONES) + _p649_zones()):
            return False
        now = time.time()
        # 主会话 2026-11-27 12:07：11:54–11:57 西南岸 4 人在 z≈54 的水里被打死，营地圈放行没看高度。
        # 带 z 的点低于 T.WET_OK_MIN_Z（水面以下 / 浅水）不放行，和湖框放行一致
        if len(q) > 2 and q[2] is not None and q[2] < T.WET_OK_MIN_Z:
            return True
        return not any(until > now and _lib.dist(q, c) <= r for c, (r, until) in _B._CAMP_OK.items())
    except Exception:   # noqa: BLE001
        return False


def _p901_order_camp(pt):
    """P901：pt 在有效的用户指令 zone_ok 圈（半径 + P901_EXTRA）内返回 True。圈每次读指令续期 180 秒，步骤结束后自动失效。"""
    try:
        now = time.time()
        return any(until > now and _lib.dist(pt[:2], c) <= r + _B.P901_EXTRA for c, (r, until) in list(_B._CAMP_OK.items()))
    except Exception:   # noqa: BLE001
        return False


def _camp_hot(map_id, q):
    """P314：q 在 CAMP_ZONES 内且 30 分钟内 q 周围 170 码已有死亡记录时，返回死亡人次（否则 0）。缓存 10 秒。"""
    try:
        if not _in_camp_zone(map_id, q):
            return 0
        k = (round(q[0] / 20), round(q[1] / 20))
        now = time.time()
        c = _B._camp_hot_cache.get(k)
        if c and now - c[0] < 10:
            return c[1]
        n = _DOM_common_helpers._recent_deaths_near(q[0], q[1], 1800, 170, distinct=True)    # P723：按死者去重，同一人连死不算多人次
        _B._camp_hot_cache[k] = (now, n)
        return n
    except Exception:   # noqa: BLE001
        return 0


def _p795_in_danger(m, far):
    """P795：掉队者正在战斗（被怪打）或血 <50% 且离队长 >40 码：队长不判「不等」，原地等（等人本身有上限）。"""
    try:
        bad = [f.name for f in far if f.st.get("combat") or (f.st.get("hp_pct") or 100) < 50]
        if bad:
            _INF.log_every(m.a, "p795wait", 30, f"[P795] 掉队的 {'/'.join(bad)} 正在战斗或血 <50%，不判「在场的人打得过，不等」，原地等")
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p795err", 300, f"[P795] 掉队危险判断出错：{repr(ex)[:80]}")
    return False


def _move_to_safe_spot(m, party, budget):
    """用户 2026-11-20：收到关机倒计时、打完当前的怪以后，找附近的安全处再下线，不在怪物刷新区下线（上线就被围）。
    据点（炉石旅店）250 码内就回旅店；否则在身边 160 码内按 classic.db 敌对怪刷新点数量挑最少的一点（同样少挑近的）。"""
    import danger as _D
    p, mp = m.pos, m.map
    if mp is None or not p:
        return
    here = len(_D.spawns_near(mp, p, _B.SAFE_R))
    best, best_n = None, here
    if party.home and _lib.dist(p, party.home) < 250:
        best, best_n = tuple(party.home[:3]), len(_D.spawns_near(mp, party.home, _B.SAFE_R))
    if best is None or best_n:
        for r in SAFE_SEARCH[1:]:
            for k in range(8):
                a = k * _math.pi / 4
                q = (p[0] + r * _math.cos(a), p[1] + r * _math.sin(a), p[2])
                n = len(_D.spawns_near(mp, q, _B.SAFE_R))
                if n < best_n:
                    best, best_n = q, n
            if best_n == 0:
                break
    if best is None or here == 0:
        _lib.log(m.a, f"[下线] 这里 {_B.SAFE_R} 码内没有敌对怪刷新点，原地下线")
        return
    d = _lib.dist(p, best)
    _lib.log(m.a, f"[下线] 这里 {_B.SAFE_R} 码内有 {here} 个敌对怪刷新点，挪到 {round(d)} 码外的安全处"
             f"（{best_n} 个）再下线，免得上线就被围")
    _B._lib_goto(m.a, *best, tol=4, timeout=max(10, min(budget, d / _B.RUN_SPEED * 1.6 + 10)))


def res_sick_duration(level):
    """经典版复活虚弱时长：<11 级没有；11–19 级「等级 − 10」分钟；≥20 级 10 分钟。"""
    if (level or 1) < 11:
        return 0
    return 600 if level >= 20 else (level - 10) * 60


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
            _INF.log_every(x.a, "sickcraft_err", 600, f"[练专业] 出错：{repr(ex)[:80]}")
    return n


def _sick_town_trip(m, party, left, far=False):
    """用户 2026-11-20「虚弱期，回城锻炼生活技能」：虚弱还剩 SICK_TOWN_MIN 秒以上、SICK_TOWN_D 码内有已知商人、
    这次虚弱还没回过城：全队去商人那里——卖垃圾前按材料买够瓶子 / 线并集中做（_sell_at_then_organize），
    顺路的银行存取材料（town_bank）。每次虚弱最多一趟。"""
    if left < _B.SICK_TOWN_MIN or any(x.st.get("combat") for x in party.members) or not T.healer_ok(party):
        return False                             # 没治疗的队虚弱期不走动
    far = [x for x in party.members if x is not m and _lib.dist(x.pos, m.pos) > 60
           and (x.st.get("life") or {}).get("state") in (None, "alive")]
    if far:
        # P134 第 5 条：19:56:51 牧师刚复活还在 104 码外，队长就发起「全队去 174 码外清包」，牧师一个人追队被打死。
        # 有人离队长 >60 码时先不发起回城清包，等队伍聚齐（队长去接 / 队员按 follower_tick 汇合）
        _INF.log_every(m.a, "sicktown_far", 60, f"[虚弱期] {', '.join(x.name for x in far)} 离我超过 60 码，先聚齐再回城清包")
        # 用户 2026-11-27「为什么大家都在原地发呆」：08:35–08:37 队长等 Linyeshtwo 过来聚齐，Linyeshtwo 按「死亡循环」
        # 原地等队长来接（174 码），两边互等。落后的人在等我接（90 秒内刚报过），队长就带队走过去（SOP stuck.md B5）
        waiting = [x for x in far if time.time() - getattr(x, "_wait_leader_t", 0) < 90 and _lib.dist(x.pos, m.pos) < 600]
        if waiting and not m.st.get("combat"):
            x = min(waiting, key=lambda y: _lib.dist(y.pos, m.pos))
            _INF.log_every(m.a, "sick_fetch", 60, f"[接人] {x.name} 在 {round(_lib.dist(x.pos, m.pos))} 码外等我去接，"
                                             f"队长带队过去（不两边互等）")
            try:
                _B.goto(m.a, x.pos[0], x.pos[1], x.pos[2], tol=15, timeout=45, max_legs=3)
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "sick_fetch_err", 300, f"[接人] 出错：{repr(ex)[:80]}")
        return False                            # 接到人以后下一轮再判断回不回城，不在这里触发清包
    key = round(time.time() - (res_sick_duration(m.level) - left))      # 这次虚弱开始的大致时间
    if abs(key - getattr(party, "_sick_trip_key", -9999)) < 120:
        return False
    party._sick_trip_key = key
    vs = [v for v in world.npcs_with_role(m.map, "vendor") if _lib.dist(m.pos, v[1]) < (_B.SICK_TOWN_D_TANKS if far else _B.SICK_TOWN_D)]
    if not vs:
        return False
    name, pos = min(vs, key=lambda v: _lib.dist(m.pos, v[1]))
    _lib.log(m.a, f"[虚弱期] 复活虚弱还剩 {round(left)} 秒，全队去 {round(_lib.dist(m.pos, pos))} 码外的 {name} 清包、"
             f"买制作材料、练生活技能")
    party.force_sell = True
    party.cleanup = True
    return True


def _seed_static_danger(m, party):
    """P354：把 STATIC_DANGER 里本地图的点登记进 party._strong_spots（6 小时有效，到期后下次调用再补）。"""
    try:
        if party is None:
            return
        now = time.time()
        spots = [s for s in party.__dict__.setdefault("_strong_spots", []) if s[1] > now]
        for pos_, name in _B.STATIC_DANGER.get(m.map, []):
            if not any(s[2] == name and _lib.dist(s[0], pos_) < 30 for s in spots):
                spots.append((pos_, now + 6 * 3600, name))
                _lib.log(m.a, f"[P354] 预置高危点 {name} ({round(pos_[0])},{round(pos_[1])})，撤退点 / 刷怪点避开")
        party._strong_spots = spots
    except Exception:   # noqa: BLE001
        pass


def _p354_selfheal(m, hp):
    """P354：16:17:22–16:18:02 牧师被 Hogger 追打三次脱战掉血 21–25%，40 秒内没有药水 / 盾 / 绷带，背包还有绷带，死亡。
    绷带是引导技能，被追打时会被打断，所以只用瞬发的：保命技能（盾等，ESCAPE_SPELLS 的 self）和 Healing Potion。"""
    used = []
    try:
        sp = (_B.ESCAPE_SPELLS.get(m.cls) or {}).get("self", [])
        # Fade / Travel Form 这类不回血：只对牧师放盾，其余职业交给原有逻辑
        if m.cls == "priest":
            sp = [s for s in sp if s == "Power Word: Shield"]
        elif m.cls not in ("paladin",):
            sp = []
        if sp:
            r = T.try_cast(m, sp)
            if r:
                used.append(r)
    except Exception:   # noqa: BLE001
        pass
    try:
        if time.time() - getattr(m, "_potion_t", 0) >= 120:
            for i in m.bag_items().get("items", []):
                if "Healing Potion" in i["name"]:
                    m.a.call("use_item", item=i["id"])
                    m._potion_t = time.time()
                    used.append(i["name"])
                    break
    except Exception:   # noqa: BLE001
        pass
    _lib.log(m.a, f"[P354] 自保：血量 {round(hp)}% <{_CONST.P354_HP}%，背离怪之前先 {'用 ' + '、'.join(used) if used else '没有可用的盾 / 药水'}")
    return bool(used)


def _p651_leave_hot(m, party, lp):
    """P651：00:08:30 牧师离队长 735 码，在 Blackrock 营地圈内（30 分钟死 2 人）「[P158] 原地等队长来接」站了 24 秒，被怪贴身后死亡。
    P158 等待前：自己在 _camp_hot_long ≥2 的营地圈内、或在动态圈（P649）内，先走到最近的圈外干净点再等
    （16 方向 × 80–350 码，偏向队长方向；过 _in_camp_zone / _p639_bad / _p639_reach）。返回 True = 这一轮在走（调用方 return）。"""
    try:
        now = time.time()
        pos_ = (m.pos[0], m.pos[1])
        hot = _B._camp_hot_long(m.map, pos_) >= 2 or any(
            z[3] > now and _lib.dist(pos_, (z[0], z[1])) <= z[2] for z in _B.DYN_CAMP_ZONES)
        if not hot:
            m._p651_pt = None
            m._p923_unr = 0
            m._p923_trail = None
            return False
        try:      # P923 ②：出圈点连续 2 次 unreachable 后改照 trails.json 走通轨迹倒走出圈（20:24–20:53 同一出圈点 16 组 unreachable 空转）
            _tr923 = getattr(m, "_p923_trail", None)
            if _tr923 and _tr923[0] > now:
                _wps923 = _tr923[1]
                while _wps923 and _lib.dist(pos_, _wps923[0][:2]) <= 6:
                    _wps923.pop(0)
                if _wps923:
                    _INF.log_every(m.a, "p923trail", 30, f"[P923] 照走通轨迹倒走出圈，还剩 {len(_wps923)} 个点，"
                                                    f"目标 ({round(_wps923[-1][0])},{round(_wps923[-1][1])})")
                    if getattr(m, "_following", True):
                        m.a.call("stop_follow")
                        m._following = False
                    try:
                        _B.goto(m.a, *_wps923[0], tol=4, timeout=25, max_legs=1)
                    except Exception:   # noqa: BLE001
                        pass
                    return True
                m._p923_trail = None
                m._p923_unr = 0
                _end923 = _tr923[2]
                m._p651_pt = (now + 90, _end923[0], _end923[1])   # 走到了轨迹出圈点：下面按「已在出圈点 20 码内」原地等
            elif _tr923:
                m._p923_trail = None
        except Exception as ex923:   # noqa: BLE001
            m._p923_trail = None
            _INF.log_every(m.a, "p923err5", 300, f"[P923] 照轨迹出圈出错：{repr(ex923)[:80]}")
        pt = getattr(m, "_p651_pt", None)
        if not pt or pt[0] < now:
            ang0 = _math.atan2(lp["y"] - pos_[1], lp["x"] - pos_[0]) if lp else 0.0
            cands = []
            for d_ in (80, 120, 180, 260, 350):
                for k in range(16):
                    g = _math.pi * 2 * k / 16
                    cands.append((d_, abs(_math.atan2(_math.sin(g - ang0), _math.cos(g - ang0))),
                                  (pos_[0] + _math.cos(g) * d_, pos_[1] + _math.sin(g) * d_)))
            cands.sort(key=lambda c: (c[0], c[1]))
            tried = 0
            pt = None
            for d_, _g, q in cands:
                if _in_camp_zone(m.map, q) or _p639_bad(m, q):
                    continue
                tried += 1
                if tried > 8:
                    break
                if _DOM_movement_travel._p639_reach(m, q):
                    pt = (now + 90, q[0], q[1])
                    break
            m._p651_pt = pt
            if not pt:
                _INF.log_every(m.a, "p651nopt", 60, f"[P651] 在营地圈热点内等队长，但 350 码内找不到干净的圈外点，只好原地等")
                return False
        if _lib.dist(pos_, (pt[1], pt[2])) <= 20:
            return False
        _INF.log_every(m.a, "p651leave", 30, f"[P651] 在营地圈热点内（近期死亡 {_B._camp_hot_long(m.map, pos_)} 人次），"
                  f"不原地等，先走到圈外 ({round(pt[1])},{round(pt[2])}) 再等队长")
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        try:
            _u0923 = _lib.unreach_hits(pt[1], pt[2])
        except Exception:   # noqa: BLE001
            _u0923 = None
        try:
            _B.goto(m.a, pt[1], pt[2], m.pos[2], tol=15, timeout=20, max_legs=2)
        except Exception:   # noqa: BLE001
            pass
        try:      # P923 ②：这次 goto 记了 path unreachable（或已到「放弃这次行程」次数）算一次；连续 2 次就改照走通轨迹倒走
            if _u0923 is not None:
                _u1923 = _lib.unreach_hits(pt[1], pt[2])
                if _u1923 > _u0923 or _u1923 >= _lib.UNREACH_N:
                    m._p923_unr = getattr(m, "_p923_unr", 0) + 1
                else:
                    m._p923_unr = 0
                if m._p923_unr >= 2:
                    m.status()
                    _zn923 = _p923_zone_at(m) or next(((tuple(c), r) for c, r in _B.CAMP_ZONES if _lib.dist(m.pos, c) <= r), None)
                    _seg923 = _B._p923_trail_out(m, *_zn923) if _zn923 else []
                    m._p923_unr = 0
                    if _seg923:
                        m._p923_trail = (time.time() + 300, list(_seg923), _seg923[-1])
                        _lib.log(m.a, f"[P923] 出圈点 ({round(pt[1])},{round(pt[2])}) 连续 2 次 unreachable，改照 trails.json 走通轨迹倒走"
                                 f" {len(_seg923)} 个点，出圈到 ({round(_seg923[-1][0])},{round(_seg923[-1][1])})"
                                 f"（离圈心 {[round(_zn923[0][0]), round(_zn923[0][1])]} > {round(_zn923[1]) + _B.P923_OUT_EXTRA} 码）")
                    else:
                        _INF.log_every(m.a, "p923notrail", 60, f"[P923] 出圈点 ({round(pt[1])},{round(pt[2])}) 连续 2 次 unreachable，"
                                                          f"{_B.P923_TRAIL_NEAR} 码内没有能出圈的走通轨迹，换一个出圈点")
                    _DOM_movement_travel._p628_note(m, pt[1], pt[2])      # P628 记忆：重选出圈点时 _p639_bad 避开它（30 分钟）
                    m._p651_pt = None      # 这个出圈点不再用，下次重选（轨迹或别的点）
        except Exception as ex923:   # noqa: BLE001
            _INF.log_every(m.a, "p923err6", 300, f"[P923] 出圈点 unreachable 计数出错：{repr(ex923)[:80]}")
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p651lerr", 300, f"[P651] 走出营地圈出错：{repr(ex)[:80]}")
        return False


def _p357_back_off(m, party, near_att, rt):
    """P357：离撤退点太远的队员（撤退点走不到）背离自己身边的攻击者撤 P357_D 码；
    落点在危险区 / 高级怪出没点内就换 ±70° / ±140°。不改 party._retreat。"""
    try:      # P976：副本里没有主世界撤退点，背离撤会设 _no_attack_until / P533 目标等于个人撤退令；一律不走，原地还手 / 治疗（图变回主世界即恢复）
        if _DOM_party_regroup._p966_in_dungeon(m):
            _INF.log_every(m.a, "p976a", 60, f"[P976] {m.name} 在副本里（map {m.map}），不背离撤（P357），原地还手")
            return False
    except Exception as _e976:   # noqa: BLE001
        _INF.log_every(m.a, "p976err", 300, f"[P976] 副本判断出错：{repr(_e976)[:80]}")
    aps = [a["pos"] for a in near_att if a.get("pos")]
    if not aps:
        return False
    if _p576_escape(m, near_att, party=party) == "hold":      # P576：脱离技能都在冷却、追兵贴身：不背身跑，交给战斗分支原地打
        return False
    cx, cy = sum(p[0] for p in aps) / len(aps), sum(p[1] for p in aps) / len(aps)
    dx, dy = m.pos[0] - cx, m.pos[1] - cy
    n = max(1.0, (dx * dx + dy * dy) ** 0.5)
    tx, ty = m.pos[0] + dx / n * _B.P357_D, m.pos[1] + dy / n * _B.P357_D
    try:
        _best = None      # P800：(落点 120 码内 5 分钟死亡数, 序号, px, py)；原来只查营地圈 / 高危点，撤进队友刚死的点
        for _i, _deg in enumerate((0, 70, -70, 140, -140)):
            _c, _s = _math.cos(_math.radians(_deg)), _math.sin(_math.radians(_deg))
            _px = m.pos[0] + (dx * _c - dy * _s) / n * _B.P357_D
            _py = m.pos[1] + (dx * _s + dy * _c) / n * _B.P357_D
            if _in_camp_zone(m.map, (_px, _py)) or _DOM_party_regroup._near_strong_spot(party, (_px, _py), _B.STRONG_SPOT_R2):
                continue
            try:
                _nd = _DOM_common_helpers._recent_deaths_near(_px, _py, secs=300, r=120)
                _hl = _danger0.area_high_level(m.map, (_px, _py, m.pos[2]), m.level or 1) is not None
            except Exception:   # noqa: BLE001
                _nd, _hl = 0, False
            _score = _nd + (1 if _hl else 0)
            if _best is None or _score < _best[0]:
                _best = (_score, _i, _px, _py)
            if _score == 0:
                break
        if _best is None:
            # P970 D：自己已在营地圈内时 5 个角度落点全在圈里被跳过，原来退回「直线背离」（01:16:07 a2 在 Riverpaw 圈 107 码处
            # 背离 1 只怪撤到 (-10803,1359)，离圈心 110 码，反而更深）。改成在 5 个角度里选「离所在圈心最远」的点（朝圈外跑），只在能比现在更远时换；没有期限问题，圈外后自然走上面的正常分支
            try:
                _zc = next((c for c, r in list(_B.CAMP_ZONES) + _p649_zones() if _lib.dist(m.pos, c) <= r), None)
                if _zc is not None:
                    _cand = []
                    for _deg in (0, 70, -70, 140, -140):
                        _c, _s = _math.cos(_math.radians(_deg)), _math.sin(_math.radians(_deg))
                        _cand.append((_lib.dist((m.pos[0] + (dx * _c - dy * _s) / n * _B.P357_D, m.pos[1] + (dx * _s + dy * _c) / n * _B.P357_D), _zc),
                                      m.pos[0] + (dx * _c - dy * _s) / n * _B.P357_D, m.pos[1] + (dx * _s + dy * _c) / n * _B.P357_D, _deg))
                    _top = max(_cand)
                    if _top[0] > _lib.dist(m.pos, _zc) + 5:
                        tx, ty = _top[1], _top[2]
                        _INF.log_every(m.a, "p970d", 20, f"[P970] 自己在营地圈 {[round(_zc[0]), round(_zc[1])]} 内，5 个背离落点都在圈里，选离圈心最远的 {[round(tx), round(ty)]}（转 {_top[3]}°，离圈心 {round(_top[0])} 码）朝圈外撤")
            except Exception as _e970:   # noqa: BLE001
                _INF.log_every(m.a, "p970derr", 300, f"[P970] 圈内撤退落点选择出错：{repr(_e970)[:80]}")
        if _best is not None:
            tx, ty = _best[2], _best[3]
            if _best[0] > 0:
                _INF.log_every(m.a, "p800", 20, f"[P800] 5 个撤退角度落点 120 码内都有 5 分钟内死亡 / 高级区，选风险最低的（{_best[0]}）{[round(tx), round(ty)]}")
            elif _best[1] > 0:
                _INF.log_every(m.a, "p800", 20, f"[P800] 直线背离落点近期有死亡 / 高级区，换角度 #{_best[1]} 撤到 {[round(tx), round(ty)]}")
    except Exception as _e800:   # noqa: BLE001
        _INF.log_every(m.a, "p800err", 300, f"[P800] 选落点出错：{repr(_e800)[:80]}")
    _INF.log_every(m.a, "p357", 20, f"[P357] 离撤退点 {round(_lib.dist(m.pos, (rt[1], rt[2])))} 码走不到，"
                               f"背离 {len(aps)} 只攻击者撤到 {[round(tx), round(ty)]}")
    if getattr(m, "_following", False):
        m.a.call("stop_follow")
        m._following = False
    m.a._no_attack_until = time.time() + 15
    _DOM_combat_hunting._p533_goal(m.a, tx, ty)      # P533：走到撤退点前不因被打停下来战斗
    try:
        _B.goto(m.a, tx, ty, m.pos[2], tol=8, timeout=15, max_legs=2)
    except Exception:   # noqa: BLE001
        pass
    return True


P1012_MASS_FEAR = ("Psychic Scream", "Howl of Terror")   # P1012：放过这些后攻击者数暂时不可信
P1012_FEAR_S = 8       # P1012：放过群体恐惧后这么久内，「攻击者 <2」不作为 P978 解除条件


def _p1012_hostile_near(m, r=40):
    """P1012：r 码内敌对活怪数（实体列表，不看 attacker_details；被恐惧的怪不以我为目标，攻击者会暂时读成 0）。读不到按 99 算（不解除）。"""
    try:
        here = tuple(_lib.pos(m.a)[:2])
        return sum(1 for e in _DOM_combat_hunting._seen_ents(m)
                   if e.get("alive", True) and e.get("reaction") == "hostile" and e.get("pos") and _lib.dist(here, e["pos"][:2]) <= r)
    except Exception:   # noqa: BLE001
        return 99


def _p576_escape(m, near_att, hold_ok=True, party=None, _retry=True):
    """P576：17:28 / 17:48 法师判撤后背身跑被追死、没用冰霜新星 + 闪现（P533）。撤退前按职业先放脱离技能：
    法师新星 → 闪现，盗贼疾跑 / 消失，牧师心灵尖啸 + 盾，圣骑士圣佑术 / 圣盾。
    返回 "used"（放了，调用方接着跑）/ "hold"（技能都在冷却且追兵贴身，不背身跑，原地打；最多 P576_HOLD_S 秒）/ None（不适用，照常撤）。"""
    try:
        if m.cls not in _CONST.P576_CLS:
            return None
        close = [dict(x, name=x.get("name") or "?") for x in (near_att or [])
                 if (x.get("distance") or 99) <= 10 and x.get("pos")]
        if not close:
            return None
        now = time.time()
        if now - getattr(m, "_p576_t", 0) < 2.5:
            return getattr(m, "_p576_last", None)      # 刚放过 / 刚判过：沿用上次结论，不连放
        m._p576_t = now
        used = []
        sp = _B.ESCAPE_SPELLS.get(m.cls) or {}
        if m.cls == "mage":
            if T.try_cast(m, ["Frost Nova"]):
                used.append("Frost Nova")
            if T._mage_blink_away(m, close, "撤退"):
                used.append("Blink")
        else:
            # P685：牧师先试心灵尖啸（near），再盾 / 渐隐；原顺序盾在前，尖啸只有盾在冷却时才会放
            n = T.try_cast(m, (sp.get("near", []) + sp.get("self", [])) if m.cls == "priest"
                           else (sp.get("self", []) + sp.get("near", [])))
            if n:
                used.append(n)
                if n in P1012_MASS_FEAR:
                    m._p978_fear_t = now      # P1012：放过群体恐惧，P978 8 秒内不把「攻击者 <2」当解除条件
                if m.cls == "priest" and n == "Psychic Scream":
                    n2 = T.try_cast(m, ["Power Word: Shield"])
                    if n2:
                        used.append(n2)
        if used:
            m._p576_last = "used"
            m._p576_hold0 = 0
            _lib.log(m.a, f"[P576] 撤退前先用脱离技能：{'+'.join(used)}（{len(close)} 只怪贴身）")   # P685：原写「再跑」，但调用方 P515 far 分支可能改成原地打，日志与行为相反
            return "used"
        m._p576_last = None
        known = sp.get("self", []) + sp.get("near", []) + (["Blink"] if m.cls == "mage" else [])
        if not hold_ok or not any(m.spell(s) for s in known):
            return None                 # 没学任何脱离技能：只能跑
        if not _DOM_movement_travel._p592_helper_near(m, party):
            # P592：01:32:41 治疗 / 坦克都在 93–95 码外还「原地打等接怪」，32 秒被打死。没人能接怪就不 hold，照常往队友方向撤
            _INF.log_every(m.a, "p592hold", 20, f"[P592] 脱离技能都在冷却，但治疗 / 坦克都不在 {_B.P592_HELP_R} 码内，不原地等，继续撤")
            return None
        t0 = getattr(m, "_p576_hold0", 0) or now
        if now - t0 > 120:
            t0 = now
        m._p576_hold0 = t0
        if now - t0 <= _B.P576_HOLD_S:
            m._p576_last = "hold"
            _INF.log_every(m.a, "p576hold", 10, f"[P576] 脱离技能都在冷却，{len(close)} 只怪贴身，不背身跑，原地打等治疗 / 坦克接怪")
            return "hold"
        _INF.log_every(m.a, "p576hold2", 20, f"[P576] 原地打已满 {_B.P576_HOLD_S} 秒，照常撤")
        return None
    except Exception as ex:   # noqa: BLE001
        if _retry and isinstance(ex, (TimeoutError, OSError)):
            # P601：接口读超时 / 网络错误不等于没有脱离技能；1 秒后重试一次，再失败才走原路径（照常撤）
            _INF.log_every(m.a, "p601retry", 20, f"[P601] 脱离技能调用 {repr(ex)[:60]}，1 秒后重试一次")
            try:
                time.sleep(1)
                m._p576_t = 0
                return _p576_escape(m, near_att, hold_ok=hold_ok, party=party, _retry=False)
            except Exception:   # noqa: BLE001
                return None
        _INF.log_every(m.a, "p576err", 300, f"[P576] 脱离技能出错：{repr(ex)[:80]}")
        return None


def _p808_can_stand(m, party, hp=None):
    """P808：15:12 圣骑血 29%、无药、队友 578 码外被 2 只低 4 级怪原地还手打死；16:20 盗贼血 20%、药水 0、队友 149 码原地打 1 只 26 级怪死。
    「原地还手」（P738 / P623 / P737 / sick 分支）只在：①血 ≥P808_HP%，②自己有可用的瞬发自保（牧师有盾 / Renew 可放，或背包有药水且 120 秒冷却过了），
    ③P808_HELP_R 码内有治疗 / 坦克 时才成立；否则返回 False，调用方照旧走撤退 / 脱离技能（SOP regroup_retreat B3）。出错按「可以」处理，保持旧行为。
    shortcut：圣骑的 Divine Protection / Divine Shield 读不到冷却，不算自保手段；要算时需 status 里的技能冷却。"""
    try:
        if hp is None:
            hp = (m.st or {}).get("hp_pct") or 100
        if hp >= _B.P808_HP:
            return True
        st = getattr(m.a, "_last_status", None) or m.st or {}
        auras = {x.get("name") for x in (st.get("auras") or []) if isinstance(x, dict)}
        why = ""
        if m.cls == "priest" and ("Renew" not in auras or ("Weakened Soul" not in auras and "Power Word: Shield" not in auras)):
            why = "牧师有 Renew / 盾可放"
        if not why and time.time() - getattr(m, "_potion_t", 0) >= 120 and any(
                "Healing Potion" in i["name"] for i in m.bag_items().get("items", [])):
            why = "背包有药水"
        if not why and party is not None:
            roles = RC.ensure_roles(party) or {}
            for x in party.members:
                if x is m or (x.st.get("life") or {}).get("state", "alive") != "alive":
                    continue
                if not (x.cls in C.HEALS or roles.get(x.name) in ("tank", "healer")):
                    continue
                p = x.st.get("pos")
                if p and _lib.dist(m.pos, (p["x"], p["y"])) <= _B.P808_HELP_R:
                    why = f"{x.name} 在 {_B.P808_HELP_R} 码内能接应"
                    break
        if why:
            return True
        _INF.log_every(m.a, "p808", 30, f"[P808] 血 {round(hp)}% <{_B.P808_HP}%，没有可用的盾 / 药水，{_B.P808_HELP_R} 码内没有治疗 / 坦克，不原地还手，走撤退 / 脱离技能")
        return False
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p808err", 300, f"[P808] 判断出错：{repr(ex)[:80]}")
        return True


def _p776_retreat_futile(m, party):
    """P776：撤退令（no_attack_until）生效 ≥P776_FUTILE_S 秒、血量比开始时又掉了 ≥10 点、最近队友 >P776_MATE_FAR 码：
    撤不掉也到不了，取消撤退令（含 _retreat_goal），让后面的战斗分支还手。"""
    try:
        now = time.time()
        if not (getattr(m.a, "_no_attack_until", 0) > now or getattr(m.a, "_retreat_goal", None)):
            m._p776_ret = None
            return False
        hp = (m.st or {}).get("hp_pct") or 100
        r = getattr(m, "_p776_ret", None)
        if not r or now - r[0] > 90:
            m._p776_ret = (now, hp)
            return False
        if now - r[0] < _B.P776_FUTILE_S or hp > r[1] - 10 or party is None:
            return False
        # P964：复活虚弱期被打、撤退 ≥25 秒血仍在掉（撤退点走不到 / 药水 0）：不原地硬打，向最近的未虚弱活队友靠到 25 码内（队友会接怪），
        # 到了就取消撤退令还手。期限：每次只走 ≤20 秒；虚弱结束 / 队友 300 码外都不适用，回到下面 P776 原判断
        try:
            if _DOM_common_helpers.res_sick_left(m) > 0:
                _mates = [(_lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])), x) for x in party.members
                          if x is not m and _DOM_common_helpers.res_sick_left(x) <= 0 and x.st.get("pos")
                          and (x.st.get("life") or {}).get("state", "alive") == "alive"]
                if _mates:
                    _dm, _xm = min(_mates, key=lambda t: t[0])
                    if 25 < _dm <= 300:
                        _INF.log_every(m.a, "p964mate", 20, f"[P964] 虚弱期被打、撤退 {round(now - r[0])} 秒血 {round(r[1])}%→{round(hp)}%，"
                                                       f"向未虚弱的 {_xm.name}（{round(_dm)} 码）靠到 25 码内，不再撤向别处")
                        _xp = _xm.st["pos"]
                        _DOM_combat_hunting._p533_goal(m.a, _xp["x"], _xp["y"], 20)
                        _B.goto(m.a, _xp["x"], _xp["y"], _xp.get("z", m.pos[2]), tol=20, timeout=20, max_legs=2)
                        return True
                    if _dm <= 25:
                        m.a._no_attack_until = 0
                        m.a._retreat_goal = None
                        m._p776_ret = None
                        _INF.log_every(m.a, "p964mate2", 20, f"[P964] 虚弱期已在未虚弱的 {_xm.name} 身边（{round(_dm)} 码），取消撤退令还手")
                        return True
        except Exception as ex964:   # noqa: BLE001
            _INF.log_every(m.a, "p964err2", 300, f"[P964] 向未虚弱队友靠拢出错：{repr(ex964)[:80]}")
        ds = [_lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) for x in party.members
              if x is not m and x.st.get("pos") and (x.st.get("life") or {}).get("state", "alive") == "alive"]
        if ds and min(ds) <= _B.P776_MATE_FAR:
            return False
        if not _p808_can_stand(m, party, hp):      # P808：血低且没有自保 / 接应，还手也是死，撤退令不取消
            return False
        m.a._no_attack_until = 0
        m.a._retreat_goal = None
        m._p776_ret = None
        m._solo_hold_until = now + _CONST.P776_HOLD_S
        _INF.log_every(m.a, "p776futile", 20, f"[P776] 撤退 {round(now - r[0])} 秒血量 {round(r[1])}%→{round(hp)}%，"
                                         f"最近队友{' ' + str(round(min(ds))) + ' 码' if ds else '不在'}，撤不掉，取消撤退令还手")
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p776err2", 300, f"[P776] 撤退无效判断出错：{repr(ex)[:80]}")
        return False


def _p738_weak_att(m, party, att):
    """P738：单只 / 两只明显低级的普通怪追打（20:48 28 级盗贼被 8 级熊打、撤 939 码死；20:54 被 2 只低 4 级蜘蛛围、撤死）。
    返回 True = 都是 ≤自己 −P738_GAP 级、≤2 只、非精英 / 稀有 / _flee_mob：调用方不撤，原地还手；血 <35% 先放瞬发自保。"""
    try:
        ml = int(m.level or 0)
        if not ml or not att or len(att) > 2:
            return False
        if _DOM_common_helpers.res_sick_left(m) > 0:      # P838：虚弱期不原地还手，走撤退分支
            _INF.log_every(m.a, "p838sick738", 60, "[P838] 复活虚弱期，不适用低级怪原地还手（P738），走撤退分支")
            return False
        if _DOM_combat_hunting._p970_hot(m, m.pos[:2], "P738 "):      # P970：同圈 60 分钟 ≥2 人次死亡，不放行
            return False
        el = _B._elite_only()
        for a in att:
            nm = a.get("name") or ""
            lv = a.get("level") or (_B._mob_min(nm) if nm else 0) or 99
            if lv > ml - _B.P738_GAP or nm in el or _B._rare_mob(nm) or _DOM_common_helpers._flee_mob(party, a):
                return False
        hp = (m.st or {}).get("hp_pct") or 100
        if not _p808_can_stand(m, party, hp):      # P808：血 <50% 且没盾 / 药水、没人接应：不原地还手，走撤退 / 脱离技能
            return False
        if not _DOM_logistics_bags_bank._p971_multi_ok(m, party, att, hp):      # P971：≥2 只怪且血 <70% 同口径再查
            return False
        if hp < 35:
            _p354_selfheal(m, hp)
        _INF.log_every(m.a, "p738", 30, f"[P738] 打过来的 {'、'.join(str(a.get('name')) + '(' + str(a.get('level')) + ')' for a in att)} "
                                   f"都比我（{ml} 级）低 ≥{_B.P738_GAP} 级，血 {round(hp)}%，原地还手，不背身撤")
        _DOM_party_regroup._p776_hold(m, party)      # P776：同秒不再被 P592 / P657 撤退令挡住还手
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p738err", 300, f"[P738] 判断出错：{repr(ex)[:80]}")
        return False


def _retreat_to_leader(m, party, near_att):
    """P94 第 2 条：队员落单（离队长 >RETREAT_FAR 码、队长活着）时被 ≥2 只怪打，先往队长方向退一小段
    （走路时不因被打中断），把怪带到队伍那边再打；每次死亡前最多退 3 次，退不动就原地打。"""
    if party is None or m is party.leader or len(near_att) < 2:
        return False
    if _DOM_party_regroup._p776_holding(m, party):      # P776：刚决定原地打，不往队长退
        return False
    lp = party.leader.st.get("pos")
    if not lp or (party.leader.st.get("life") or {}).get("state") != "alive":
        return False
    d = _lib.dist(m.pos, (lp["x"], lp["y"]))
    if d <= _B.RETREAT_FAR:
        return False
    n = [t for t in getattr(m, "_retreat_t", []) if time.time() - t < 120]
    if len(n) >= 3:
        return False
    if _p576_escape(m, near_att, party=party) == "hold":      # P576：脱离技能都在冷却、追兵贴身：不背身退，原地打
        return False
    m._retreat_t = n + [time.time()]
    if _DOM_combat_hunting._no_healer(party):
        # P126 第 3 条：18:13:55 法师「先往队长那边退」，队长方向正是 Mountain Boar 密集片（80 码内 18 只），18:14 死。
        # 没治疗时先查往队长方向 30 码处，密集就背着怪退，不往密集点里退
        k = min(1.0, 30 / max(d, 1))
        probe = (m.pos[0] + (lp["x"] - m.pos[0]) * k, m.pos[1] + (lp["y"] - m.pos[1]) * k, m.pos[2])
        dense = _DOM_combat_hunting._near_dense(m, party, probe)
        aps = [a["pos"] for a in near_att if a.get("pos")]
        if dense and aps:
            c = (sum(p[0] for p in aps) / len(aps), sum(p[1] for p in aps) / len(aps))
            _lib.log(m.a, f"落单被 {len(near_att)} 只怪围，队长方向是密集点（{dense}），背着怪退")
            _DOM_common_helpers._retreat_from(m, party, c, "队长方向是密集点", d=40)
            return True
    _lib.log(m.a, f"落单被 {len(near_att)} 只怪围（{'/'.join(sorted({a.get('name') or '?' for a in near_att}))}），"
             f"离队长 {round(d)} 码，先往队长那边退")
    # P271：22:50:03 退了 12 秒，到期后 attacked() 又触发「赶路时被攻击」，怪追上来 18 秒内死亡。
    # 退的时间加到 20 秒、最多 3 段，免打断期和 goto 超时一致
    # P287：00:05:37→00:06:40、23:46:04→23:47:53 两次退满 20 秒后马上「赶路时被攻击」又死；退的时间加到 30 秒
    m.a._no_attack_until = time.time() + 30
    _DOM_combat_hunting._p533_goal(m.a, lp["x"], lp["y"])      # P533
    try:
        _B.goto(m.a, lp["x"], lp["y"], lp["z"], tol=15, timeout=30, max_legs=4)
    except Exception:   # noqa: BLE001
        pass
    return True


def _p515_power_escape(m, party, near_att):
    """用户 2026-11-25「赶路时被怪攻击，bot 会停下来战斗，是否战斗取决于队伍实力」（P515 / P321）：
    被打时用 power.assess 按自己 40 码内活着的队友算在场战力，和打过来的怪群（含 10 码内连带的怪）比：
    - 在场打得过（go）：照常停下来打；
    - 在场不够、加上没到的队友够（wait）：不停下硬打，往最近的没到的队友那边退 40 码，把怪带过去一起打；
    - 全员都不够（skip）：队长喊全队撤，队员背离攻击者撤。
    每人 120 秒内最多退 3 次，之后照常打（退不掉就别一直跑）。"""
    if party is None or not near_att:
        return False
    try:      # P976：副本里队员分支 / P685 背离分支都不走（和 P966 拦队长全队撤一致），继续还手
        if _DOM_party_regroup._p966_in_dungeon(m):
            _INF.log_every(m.a, "p976b", 60, f"[P976] {m.name} 在副本里（map {m.map}），P515 / P685 不撤，原地还手")
            return False
    except Exception as _e976:   # noqa: BLE001
        _INF.log_every(m.a, "p976err", 300, f"[P976] 副本判断出错：{repr(_e976)[:80]}")
    try:
        ents = _DOM_combat_hunting._seen_ents(m)
        byid = {e.get("id"): e for e in ents}
        att = [byid.get(a.get("id")) or a for a in near_att]
        att = [a for a in att if a.get("pos")]
        if not att:
            return False
        e = min(att, key=lambda a: a.get("distance") or _lib.dist(m.pos, a["pos"]))
        # 主会话 2026-11-27 10:55：10:50:56 法师（21 级、复活虚弱、血 74%）被一只 15 级 Tarantula 打，虚弱期战力折成 0.0，
        # 判「打不过」背身跑 1642 码去找队长，11 秒后被追死。打过来的怪都比自己低 P515_GRAY_DIFF 级以上、不超过 2 只、
        # 自己血 ≥30% 时原地打，不跑、不走落单撤退
        try:
            _ml = int(m.level or 0)
            _hp = m.st.get("hp_pct") or 100
            # P838：复活虚弱期（−75% 属性）不适用「低级原地打」：01:30:55 虚弱的 23 级战士被 2 只 10/12 级怪 37 秒打死
            _tn942 = _DOM_party_regroup._p942_team_siege(party)[0]      # P942：全队合计攻击者 >P942_GRAY_TEAM_MAX 只时不套「低级原地打」
            if _tn942 > _B.P942_GRAY_TEAM_MAX:
                _INF.log_every(m.a, "p942gray", 30, f"[P942] 全队合计被 {_tn942} 只怪打（>{_B.P942_GRAY_TEAM_MAX}），P515 灰名不原地打，按战力评估")
            if _ml and _DOM_common_helpers.res_sick_left(m) <= 0 and len(att) <= 2 and _hp >= 30 and _tn942 <= _B.P942_GRAY_TEAM_MAX and all(
                    (a.get("level") or 99) <= _ml - _B.P515_GRAY_DIFF and not _DOM_common_helpers._flee_mob(party, a) for a in att) \
                    and _DOM_logistics_bags_bank._p971_multi_ok(m, party, att, _hp):      # P971：≥2 只怪且血 <70% 要有药水 / 盾 / 接应
                _names = "、".join(f"{a.get('name')}({a.get('level')})" for a in att)
                _INF.log_every(m.a, "p515gray", 30, f"[P515] 打过来的 {_names} 比我低 {_B.P515_GRAY_DIFF} 级以上，"
                                               f"血 {_hp}%，原地打，不跑")
                return False
        except Exception as _e746:   # noqa: BLE001
            _INF.log_every(m.a, "p746_gray", 60, f"[P746] P515 灰怪判断出错：{_e746!r}")
        # P738：低级 ≤2 只怪不看血量也还手（原 _hp>=30 且 −5 级太严：28% 血被 8 级熊打仍撤死、−4 级蜘蛛被判打不过）
        if _p738_weak_att(m, party, att):
            return False
        # P738：复活虚弱期战力折成 0.1–0.3 不可信：≤2 只、都不高于自己等级的非精英怪，用等级差判，直接还手不判 wait / skip
        try:
            # P808：和 _p738_weak_att 同口径：等级差用 P738_GAP，血 <50% 且没自保 / 接应时不原地还手
            # P838：这条虚弱期「按等级差原地还手」分支停用（虚弱的人被打走撤退分支），保留代码便于回退
            if False and _DOM_common_helpers.res_sick_left(m) > 0 and len(att) <= 2 and all(
                    (a.get("level") or 99) <= int(m.level or 0) - _B.P738_GAP and not _DOM_common_helpers._flee_mob(party, a) for a in att) \
                    and _p808_can_stand(m, party):
                _INF.log_every(m.a, "p738sick", 30, "[P738] 复活虚弱期战力不可信，攻击者都不高于自己，按等级差原地还手")
                return False
        except Exception:   # noqa: BLE001
            pass
        _r737 = _DOM_logistics_bags_bank._p515_solo_run(m, party, att, near_att)
        if _r737 == "hold":      # P737：P623 / P703 已决定原地打，不再走 _power.assess / 脱离技能第二遍，避免同一决策点结论相反
            _INF.log_every(m.a, "p737hold", 30, f"[P737] 落单已决定原地打（P623/P703），不再按战力评估撤退（{len(att)} 只怪）")
            return False
        if _r737:
            return True
        pa = _power.assess(m, party, e, ents)
        if pa["act"] == "go":
            # P845：战力评估没把精英簇的危险算够（Mo'grosh 15:34 判打得过、4% 血还回头打）：精英簇 / 接近队伍等级的精英一律不判 go
            _d845 = next((a for a in att if _p845_elite_danger(party, a, ents)), None)
            if _d845 is None:
                return False
            _INF.log_every(m.a, "p845p515", 30, f"[P845] 被 {_d845.get('name')}（{_d845.get('level')} 级精英）一带打，战力评估虽判打得过，"
                                           f"但精英簇 / 等级接近，按打不过处理")
            pa = dict(pa, act="skip")
        n = [t for t in getattr(m, "_p515_t", []) if time.time() - t < 120]
        if len(n) >= 3:
            return False
        _r806 = _p576_escape(m, near_att, party=party)
        if _r806 == "hold":      # P576：脱离技能都在冷却、追兵贴身：不背身跑，原地打
            return False
        m._p515_t = n + [time.time()]
        if pa["act"] == "wait" and pa["missing"]:
            mates = [x for x in pa["missing"] if x.st.get("pos")]
            _n662 = len(mates)
            mates = [x for x in mates if not _DOM_logistics_bags_bank._p662_bad_anchor(x)]      # P662：不选正被围攻 / 低血的队友当撤退锚点
            if _n662 and not mates:
                _INF.log_every(m.a, "p662anchor2", 20, f"[P662] 没到的 {_n662} 个队友都在被围攻 / 低血，不当撤退锚点，改走全队撤退")
            if mates:
                t = min(mates, key=lambda x: _lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])))
                tp = t.st["pos"]
                d = max(1.0, _lib.dist(m.pos, (tp["x"], tp["y"])))
                # P777：虚弱期战力折成 ~0.1 判「打不过」，撤 339 码背身被追死（Linyeshtwo 09:11 Raider 26 级，24 秒死）。
                # 虚弱者撤退 >120 码且攻击者有跑速 ≥1.0 的，撤不掉：不撤，原地打并喝药（和 P703 对齐）
                try:
                    if _DOM_common_helpers.res_sick_left(m) > 0 and d > P777_SICK_RUN and any(_B._mob_speed(a.get("name")) >= 1.0 for a in att):
                        try:
                            _p354_selfheal(m, (m.st or {}).get("hp_pct") or 100)
                        except Exception:   # noqa: BLE001
                            pass
                        _INF.log_every(m.a, "p777hold", 20, f"[P777] 复活虚弱期，在场战力不可信（{pa['txt']}），最近队友 {t.name} 在 {round(d)} 码外"
                                                       f"（>{P777_SICK_RUN}）且怪跑速 ≥人，撤不掉，原地打并喝药")
                        m._p515_t = n
                        return False
                except Exception as ex777:   # noqa: BLE001
                    _INF.log_every(m.a, "p777err", 300, f"[P777] 虚弱撤退判断出错：{repr(ex777)[:80]}")
                # P806：追兵有近战快怪（SpeedRun ≥1.0）、本次没放出脱离技能（用完 / 没有）、最近队友 >P703_MATE_NEAR 码：背身跑撤不掉，
                # 原地打并自保（和 P703 对齐，补上「非落单」的入口；14:45 / 16:13 / 16:20 三次死前都放完了新星 / 闪现 / 盾 / 药水）。喊坦克没有现成通道，只写日志
                try:
                    if _r806 != "used" and d > _B.P703_MATE_NEAR and any(_B._mob_speed(a.get("name")) >= 1.0 for a in att) \
                            and not all(((a.get("hp") or {}).get("pct", 100)) < 30 for a in att):
                        try:
                            _p354_selfheal(m, (m.st or {}).get("hp_pct") or 100)
                        except Exception:   # noqa: BLE001
                            pass
                        # P925：和 P703 同一个裁决；站不住（P808）或刚选了 back_away 就不原地打，落到下面 P685 锚点 / 背离撤
                        _v925b = _DOM_party_regroup._p925_solo_verdict(m, att, d, (m.st or {}).get("hp_pct") or 100,
                                                    _p808_can_stand(m, party, (m.st or {}).get("hp_pct") or 100), party)
                        if _v925b != "run":
                            _DOM_party_regroup._p925_call(m, party, att, d, t.name)
                        if _v925b != "hold":
                            raise _B._P925Skip()
                        _INF.log_every(m.a, "p806hold", 20, f"[P806] 在场打不过（{pa['txt']}），追兵跑速 ≥人且没有可用脱离技能，最近队友 {t.name} 在 {round(d)} 码外，撤不掉，原地打")
                        _DOM_party_regroup._p776_hold(m, party)
                        m._p515_t = n
                        return False
                except _B._P925Skip:      # P925：裁决不是 hold，不原地打，继续往下走 P685 锚点 / 背离
                    _INF.log_every(m.a, "p925wait", 20, f"[P925] 在场打不过，最近队友 {t.name} 在 {round(d)} 码外，裁决不原地打，走锚点 / 背离撤")
                except Exception as ex806:   # noqa: BLE001
                    _INF.log_every(m.a, "p806err", 300, f"[P806] 快怪判断出错：{repr(ex806)[:80]}")
                # P834：Wetlands 00:38 5 只怪围攻，a3/a4「一路撤到队长身边（98 码）」背身跑 98 码，3 人 40 秒内死。
                # ≥4 只怪围攻且最近队友 >60 码：不步行撤过去（脱离技能上面已放），走锚点（≤60 码）/ 背离 / 原地打
                _p834 = len(att) >= 4 and d > P834_MATE_MAX
                if _p834:
                    _INF.log_every(m.a, "p834far", 20, f"[P834] {len(att)} 只怪围攻，最近队友 {t.name} 在 {round(d)} 码外（>{P834_MATE_MAX}），"
                                                  f"不步行撤过去，改锚点 / 背离 / 原地打")
                if d > _B.P515_RUN_MAX or _p834:      # P806：原 P515_MATE_FAR(600)；>150 码就不步行撤向队友，走锚点 / 背离 / 原地打
                    # P685：队友太远时不再直接原地打：先撤向 ≤P685_ANCHOR_R 码的撤退锚点（据点旅店 / 队伍锚点），
                    # 没有锚点就背离攻击者撤（P357，沿用 120 秒 3 次上限），都不行才原地打
                    try:
                        _anc = None      # P806：锚点距离上限取 min(P685_ANCHOR_R, P515_RUN_MAX)
                        for _c in (getattr(party, "home", None), getattr(party, "anchor", None)):
                            if _c and 40 < _lib.dist(m.pos, (_c[0], _c[1])) <= min(_B.P685_ANCHOR_R, _B.P515_RUN_MAX, P834_MATE_MAX if _p834 else 9999) \
                                    and not T.in_wet_nogo(m.map, (_c[0], _c[1])) \
                                    and not _DOM_common_helpers._route_hazard(m, (_c[0], _c[1], _c[2] if len(_c) > 2 else m.pos[2])):
                                _anc = _c
                                break
                        if _anc is not None:
                            _ad = _lib.dist(m.pos, (_anc[0], _anc[1]))
                            _secs = min(75, _ad / 6 + 10)
                            _INF.log_every(m.a, "p685anc", 15, f"[P685] 在场打不过（{pa['txt']}），最近队友 {t.name} 在 {round(d)} 码外，"
                                                          f"改撤向 {round(_ad)} 码外的据点 / 锚点")
                            if getattr(m, "_following", False):
                                m.a.call("stop_follow")
                                m._following = False
                            m.a._no_attack_until = time.time() + _secs
                            _DOM_combat_hunting._p533_goal(m.a, _anc[0], _anc[1], secs=_secs)
                            try:
                                _B.goto(m.a, _anc[0], _anc[1], _anc[2] if len(_anc) > 2 else m.pos[2], tol=12, timeout=_secs, max_legs=6)
                            except Exception:   # noqa: BLE001
                                pass
                            return True
                        if (m.st.get("hp_pct") or 100) < 40 or len(att) >= 2:
                            _INF.log_every(m.a, "p685back", 15, f"[P685] 无 ≤{_B.P685_ANCHOR_R} 码的撤退锚点，血 {m.st.get('hp_pct')}% / {len(att)} 只怪，背离攻击者撤")
                            if _p357_back_off(m, party, near_att, (0, m.pos[0], m.pos[1])):
                                return True
                        try:   # P1002：判了「最近队友 >150 码、原地打」就同时喊人，不等血 <50%（Wetlands 14 分钟死 5 人次）
                            _DOM_party_regroup._p925_call(m, party, att, d, t.name)
                        except Exception:   # noqa: BLE001
                            pass
                        _INF.log_every(m.a, "p685none", 30, f"[P685] 无撤退点，原地打（[P1002] {_p1002_nearest(m, party)}）")
                    except Exception as _ex685:   # noqa: BLE001
                        _INF.log_every(m.a, "p685err", 300, f"[P685] 撤退出错：{repr(_ex685)[:80]}")
                    # 队友太远，跑过去一路背身挨打；不撤，原地打（脱离技能 P576 已在上面放过）
                    try:   # P1002：同上，p515far 落点也喊人
                        _DOM_party_regroup._p925_call(m, party, att, d, t.name)
                    except Exception:   # noqa: BLE001
                        pass
                    _INF.log_every(m.a, "p515far", 30, f"[P515] 在场打不过（{pa['txt']}），但最近的队友 {t.name} 在 {round(d)} 码外"
                                                  f"（>{_B.P515_RUN_MAX}），不步行撤过去，原地打（[P1002] {_p1002_nearest(m, party)}）")   # P951：原写 P515_MATE_FAR(600)，实际阈值是 P515_RUN_MAX
                    m._p515_t = n
                    return False
                # 用户 2026-11-26「进本前修好赶路被攻击停下打的问题」：原来只往队友方向退 40 码。撤退点 25 码内就算「撤到了」
                # （lib RETREAT_GOAL_R），之后被打照样停下来打——22:03:53 法师「剩 24 秒」时停下、1 秒死；22:39–22:41 又死一次。
                # 现在一路撤到队友身边（最远 P515_RUN_MAX 码），走路期间被打不停下，到了队友 15 码内再打
                k = min(1.0, _B.P515_RUN_MAX / d)
                q = (m.pos[0] + (tp["x"] - m.pos[0]) * k, m.pos[1] + (tp["y"] - m.pos[1]) * k)
                if not T.in_wet_nogo(m.map, q):
                    run = min(d, _B.P515_RUN_MAX)
                    secs = min(75, run / 6 + 10)
                    _INF.log_every(m.a, "p515wait", 15, f"[P515] 被打，在场打不过（{pa['txt']}），一路撤到 {t.name} 身边"
                                                   f"（{round(d)} 码，这次跑 {round(run)} 码），把怪带过去一起打")
                    if getattr(m, "_following", False):
                        m.a.call("stop_follow")
                        m._following = False
                    m.a._no_attack_until = time.time() + secs
                    _DOM_combat_hunting._p533_goal(m.a, q[0], q[1], secs=secs)      # P533
                    try:
                        _B.goto(m.a, q[0], q[1], tp.get("z", m.pos[2]), tol=12, timeout=secs, max_legs=6)
                    except Exception:   # noqa: BLE001
                        pass
                    return True
        c = (sum(a["pos"][0] for a in att) / len(att), sum(a["pos"][1] for a in att) / len(att))
        # 22:49:11 队长复活虚弱、单人被 Whelp 打，P515 判全队撤，15 秒后「赶路时被攻击，停下来战斗」把撤退盖掉、阵亡。
        # 撤退的 20 秒内走路不因被打中断
        m.a._no_attack_until = time.time() + 20
        if m is party.leader:
            _DOM_common_helpers._retreat_from(m, party, c, f"[P515] 被打，全队战力也不够（{pa['txt']}）")
            return True
        _INF.log_every(m.a, "p515skip", 15, f"[P515] 被打，全队战力也不够（{pa['txt']}），背离攻击者撤")
        return _p357_back_off(m, party, near_att, (0, m.pos[0], m.pos[1]))
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p515err", 300, f"[P515] 判断出错：{repr(ex)[:80]}")
        return False


def _p449_camp_escape(m, party, near_att):
    """P449：16:32–16:34 Linyeshtwo 落单（离队长 445 码）在 Westfall Moonbrook 营地危险区内「赶路时被攻击，停下来战斗」，
    hp 降到 55%。P314 只在队长自己位于危险区时才让全队撤，落单队员在区内被攻击仍硬打。
    非队长、离队长 >150 码、自己在 _camp_hot 区内，且（≥2 只怪在打 或 hp<60%）：不还手，背离攻击者撤 60 码
    （复用 P357 的背离落点选择）；120 秒内最多 3 次，之后恢复正常战斗。"""
    if party is None or m is party.leader or not near_att:
        return False
    try:      # P976：副本里不走营地圈撤
        if _DOM_party_regroup._p966_in_dungeon(m):
            return False
    except Exception:   # noqa: BLE001
        pass
    try:
        # P452：17:05:30–17:06:57 复活虚弱期（全属性 −75%）和落单者在圈内「停下来战斗」又连死 3 人；
        # 虚弱期内只要有 1 只怪在打就背离撤，不要求 ≥2 只怪或 hp<60%
        _sick452 = False
        try:
            _sick452 = _DOM_common_helpers.res_sick_left(m) > 0
        except Exception:   # noqa: BLE001
            pass
        # P591：02:05 Linyeshtwo 虚弱期在营地热点外被打，「停下来战斗」三次血 72→0，P452 没触发（原来要先在营地热点内）。
        # 虚弱期不要求在热点内：落单（离队长 >150 码，下面判断）被打就背离撤
        if not _sick452 and not _B._camp_hot_long(0, (m.pos[0], m.pos[1])):      # P573：热点窗口扩到 3 小时 ≥2 人次
            return False
        hp = (m.st or {}).get("hp_pct") or 100
        if len(near_att) < 2 and hp >= 60 and not _sick452:
            return False
        lp = party.leader.st.get("pos")
        if lp and (party.leader.st.get("life") or {}).get("state") == "alive" and _lib.dist(m.pos, (lp["x"], lp["y"])) <= 150:
            return False                       # 离队长近：队长 / 全队一起打，不单独跑
        now = time.time()
        n = [t for t in getattr(m, "_p449_t", []) if now - t < 120]
        if len(n) >= 3:
            return False
        m._p449_t = n + [now]
        _INF.log_every(m.a, "p449", 20, f"[P449][P573]{'[P591][P452 虚弱期]' if _sick452 else ''} 落单在营地危险区内被 {len(near_att)} 只怪打（hp {round(hp)}%），不停下硬打，背离攻击者撤")
        return _p357_back_off(m, party, near_att, (0, m.pos[0], m.pos[1]))
    except Exception:   # noqa: BLE001
        return False


def _p473_mate_down_escape(m, party, near_att):
    """P473：21:18:52 战士倒地后，法师（离战士 13 码）身边有 Redridge Brute / Mystic 2 只怪，hp 10 秒内 100→0 仍留在近身范围。
    没有治疗的队伍里，有队友已倒地 / 变鬼魂、自己 hp<50% 且 ≥2 只怪在 15 码内打自己时，不等队长喊撤，
    背离攻击者撤（复用 P357 落点选择）；120 秒内最多 3 次。判断放在近身 / 输出分支之前。"""
    if party is None or not near_att:
        return False
    try:
        if not _DOM_combat_hunting._no_healer(party):
            return False
        hp = (m.st or {}).get("hp_pct")
        close = [x for x in near_att if (x.get("distance") or 99) <= 15]
        if hp is None or hp >= 50 or len(close) < 2:
            return False
        if not any(x is not m and (x.st.get("life") or {}).get("state") not in (None, "alive") for x in party.members):
            return False
        now = time.time()
        n = [t for t in getattr(m, "_p473_t", []) if now - t < 120]
        if len(n) >= 3:
            return False
        m._p473_t = n + [now]
        _INF.log_every(m.a, "p473", 20, f"[P473] 没治疗、队友已倒地，自己 hp {round(hp)}% 被 {len(close)} 只怪围，不留在近身范围，背离撤")
        return _p357_back_off(m, party, close, (0, m.pos[0], m.pos[1]))
    except Exception:   # noqa: BLE001
        return False


def _can_res_safe(x):
    """P278：T.can_res 会读队友法术书，读超时（23:38:27 TimeoutError）不能让 tick 崩溃，当作不能复活。"""
    # P370：读超时先重试 2 次（17:23–17:50 三次 TimeoutError 同时有别的接口也超时，像服务端抖动），仍失败才当作不能复活
    e = None
    for _i in range(3):
        try:
            return T.can_res(x)
        except Exception as ex:  # noqa: BLE001
            e = ex
            time.sleep(0.5)
    _INF.log_every(x.a, "canres_err", 60, f"[P278] 查 {x.name} 能否复活读超时/出错（已重试 2 次），当作不能复活：{type(e).__name__}")
    return None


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
                threats.append((e["pos"][0], e["pos"][1], _DOM_combat_hunting._aggro_r(e.get("level"), my) + _B.RES_HI_PAD))
    except Exception:   # noqa: BLE001
        pass
    try:
        mp = (mem.st or {}).get("map", 0)
        for s in _danger0.roamers_near(mp, c, my + _danger0.ROAMER_ABOVE):
            threats.append((s[0], s[1], s[4] + _danger0.ROAMER_PAD))
        for s in _danger0.spawns_near(mp, c, 75):
            if (s[3] or 0) >= my + _danger0.ROAMER_ABOVE:
                threats.append((s[0], s[1], _DOM_combat_hunting._aggro_r(s[3], my) + _B.RES_HI_PAD))
    except Exception:   # noqa: BLE001
        pass
    cands = [c] + [(c[0] + r * _math.cos(k * _math.pi / 8), c[1] + r * _math.sin(k * _math.pi / 8), c[2])
                   for r in (12, 24, _B.RES_SAFE_R) for k in range(16)]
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
    sp = _B.ESCAPE_SPELLS.get(m.cls) or {}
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
    _lib.log(m.a, f"[撤离] 复活后往撤离点 {[round(v) for v in target[:2]]} 跑"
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
                _lib.log(m.a, f"[撤离] 放 {'/'.join(used)}")
                m.a.call("move_to", x=target[0], y=target[1], z=target[2])   # 技能可能打断移动
            first = False
            last_burst = time.time()
        if _math.dist(here[:2], target[:2]) <= 6:
            if not st.get("combat"):
                _lib.log(m.a, f"[撤离] 到撤离点，已脱战（{round(time.time() - t0)} 秒），坐下恢复")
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
    _lib.log(m.a, f"[撤离] 跑了 {ESCAPE_TIMEOUT} 秒{'，已脱战' if ok else '还在战斗，交给战斗逻辑'}")
    return ok


def _after_res_durability(mem):
    """复活后看耐久：最低的低于 DUR_REPAIR_AFTER 或有坏的就让队长马上带去修（不等每 5 分钟的 15% 检查）。"""
    lo = durability_min(mem, fresh=True)
    if lo < _B.DUR_REPAIR_AFTER or getattr(mem, "_dur_broken", 0):
        if not getattr(mem, "_repair_now", False):
            _lib.log(mem.a, f"[耐久] 复活后最低耐久 {round(lo * 100)}%，{getattr(mem, '_dur_broken', 0)} 件已坏，"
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
    _lib.log(party.leader.a, f"[P219b] {ghost.name} 尸体旁有怪挡着复活，{'/'.join(x.name for x in helpers)} 去尸体处清怪")
    t0 = time.time()
    got = party.grab_followers()
    try:
        for h in helpers:
            h.status()
            if _math.dist(h.pos[:2], cp[:2]) > 35:
                _B._lib_goto(h.a, cp[0], cp[1], cp[2], tol=25, timeout=70)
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
        _lib.log(party.leader.a, "[P219b] 清怪出错：", repr(ex)[:100])
    finally:
        party.release(got)
    party._res_clear = None
    return True


def _handle_death_impl(self):
    """Dead → release. Ghost → corpse run; if the corpse can't be reached (height gap / repeated
    failures), resurrect at the nearest graveyard's Spirit Healer instead."""
    life = self.st.get("life", {})
    state = life.get("state")
    if state == "dead":
        self._needs_repair = True
        _lib.log(self.a, "死亡 —— 释放灵魂")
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
                _lib.log(self.a, f"[P219] 灵魂 {round(ghost_min)} 分钟后被队友在尸体处复活，不用再跑")
                self._ghost_since = None
                self._post_res = True
                return True
        except Exception:   # noqa: BLE001
            pass
    if ghost_min >= 3:                            # P346：原来 10 分钟才放弃回尸体，改 3 分钟（灵魂 25 分钟没人管）
        hg = getattr(self, "_healer_goal", None)
        _INF.log_every(self.a, "ghostlong", 300,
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
            hi_lv = (getattr(self, "level", 1) or 1) + _B.ROAMER_ABOVE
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
            _rd5 = _DOM_common_helpers._recent_deaths_near(corpse["x"], corpse["y"], 300, 100)
        except Exception:   # noqa: BLE001
            _rd5 = 0
        _p314_camp = False
        # P314：尸体在营地危险区（CAMP_ZONES）内、30 分钟内这一带已有死亡记录：首次死亡也算「死亡循环」，去灵魂医者
        try:
            if _rd5 < 2 and _camp_hot(0, (corpse["x"], corpse["y"])) >= 1:
                _lib.log(self.a, "[P314] 尸体在营地危险区内且 30 分钟内这一带已有人死过，首次死亡也不在尸体处复活")
                _rd5 = 2
                _p314_camp = True
        except Exception:   # noqa: BLE001
            pass
        # P971：00:04:19 a5 在 P905 怪群点（60 分钟 9 人次）上的尸体处复活，P176 只数 5 分钟 100 码（1–2 条）、P314 只看 CAMP_ZONES，46 秒后再死。
        # 尸体 150 码内 60 分钟 deaths.jsonl 已有 ≥P971_CORPSE_N 人次（含 P905 / P928 登记的点）就按营地热区处理，去灵魂医者；60 分钟无新增死亡自动解除
        try:
            if not _p314_camp and _rd5 < 2:
                _rd60 = _DOM_common_helpers._recent_deaths_near(corpse["x"], corpse["y"], 3600, 150)
                if _rd60 >= _B.P971_CORPSE_N:
                    _lib.log(self.a, f"[P971] 尸体 150 码内 60 分钟已有 {_rd60} 人次死亡（≥{_B.P971_CORPSE_N}），不在尸体处复活，去灵魂医者处复活")
                    _rd5 = 2
                    _p314_camp = True
        except Exception as _e971:   # noqa: BLE001
            _INF.log_every(self.a, "p971corpse", 300, f"[P971] 尸体处死亡圈检查出错：{_e971!r}")
        if _rd5 >= 2:
            if _p314_camp and durability_min(self) < DUR_HEALER_MIN:
                # P356：16:30–16:33 营地里两次「P314 判去灵魂医者」都被下面的低耐久分支改成「尸体旁找安全点」，
                # 法师在离尸体 34 码处复活，21 秒后被 Hogger 再杀。营地热区的死亡不受耐久规则约束（同 P293）
                _lib.log(self.a, f"[P356] 尸体在营地危险区内，虽然最低耐久 {round(durability_min(self) * 100)}% 也去灵魂医者复活")
                fails = 99
            elif durability_min(self) >= DUR_HEALER_MIN and not getattr(self, "_escape_only", False):
                _lib.log(self.a, f"[P176] 尸体 100 码内 5 分钟已有 {_rd5} 条死亡记录（游荡的高级怪还在），不在尸体处复活，去灵魂医者处复活")
                fails = 99
            else:
                _lib.log(self.a, f"[P176] 尸体 100 码内 5 分钟已有 {_rd5} 条死亡记录，但最低耐久 "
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
            # P775：08:46:51 _death_spots 只有本进程记过的点（08:41 那次没记），_p293 算成 <2，低耐久走「尸体旁找安全点」，
            # 之后连死。再用 deaths.jsonl 10 分钟 / 170 码内死亡记录数（含这次，全队）补一遍：≥3 条等于此前已死 ≥2 次
            try:
                _rd775 = _DOM_common_helpers._recent_deaths_near(corpse["x"], corpse["y"], 600, 170)
                if _rd775 - 1 > _p293:
                    _INF.log_every(self.a, "p775a", 60, f"[P775] deaths.jsonl 10 分钟 170 码内有 {_rd775} 条死亡记录"
                                                   f"（_death_spots 只记到 {_p293} 次）")
                    _p293 = _rd775 - 1
            except Exception as _e775:   # noqa: BLE001
                _INF.log_every(self.a, "p775err", 60, f"[P775] 检查出错：{_e775}")
            if durability_min(self) < DUR_HEALER_MIN and _hot_c >= 3:
                _lib.log(self.a, f"10 分钟内在同一处死了第 2 次，尸体 80 码内有 {_hot_c} 个近期死亡点（围殴营地），"
                            f"虽然最低耐久 {round(durability_min(self) * 100)}% 也去灵魂医者复活")
                fails = 99
            elif durability_min(self) < DUR_HEALER_MIN and _p293 >= 2:
                _lib.log(self.a, f"[P293] 10 分钟内在这里 170 码内已死 {_p293} 次，虽然最低耐久 "
                            f"{round(durability_min(self) * 100)}% 也去灵魂医者复活（再死一次比再掉 25% 耐久更亏）")
                fails = 99
            elif durability_min(self) < DUR_HEALER_MIN and not _p314_camp:
                # 用户 2026-11-20：装备耐久已低，灵魂医者再扣 25% 会坏；改为在尸体旁挑安全点 / 规划撤离点复活
                _lib.log(self.a, f"10 分钟内在同一处死了第 2 次，但最低耐久 {round(durability_min(self) * 100)}%，"
                            f"不去灵魂医者，在尸体旁找安全点或撤离点复活")
                self._escape_only = True
            else:
                _lib.log(self.a, "10 分钟内在同一处死了第 2 次，不回尸体，去灵魂医者处复活")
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
                _lib.log(self.a, f"[P290] 10 分钟内在这里 170 码内已死 {_recent_here} 次，不在尸体旁复活，去灵魂医者处复活")
                fails = 99
            if _hot_c >= 3:
                _lib.log(self.a, f"尸体 100 码内有 {_hot_c} 个近期死亡点（围殴营地），不在尸体旁复活，去灵魂医者处复活")
                fails = 99
        self._last_death = (now, (corpse["x"], corpse["y"]))
        self._death_spots = [x for x in getattr(self, "_death_spots", []) if now - x[0] < _B.DEATHLOOP_WIN_S] \
            + [(now, (corpse["x"], corpse["y"]))]
    hostile_near = hostile_hi = 0
    if corpse and fails < 2 and gap >= 20 and \
            _math.dist((p.get("x", 0), p.get("y", 0)), (corpse["x"], corpse["y"])) > 40:
        # P108：高度差原来按「刚释放灵魂时墓地和尸体的高度差」算，墓地多在山上 / 山下，几乎总是 >20，
        # 今天 47 次直接去灵魂医者复活（≥11 级有 1–2 分钟复活虚弱，装备再掉 25% 耐久）。先走到尸体附近再量
        # 2026-11-20 19:18–19:33：战士尸体在 z 212 的山顶，灵魂在 z 59–93 来回走了 15 分钟——_server_goto 12 段 ×
        # 每段 3 次 × 180 秒没有总时限，10 / 15 分钟的「灵魂太久」检查也进不来。限 4 段、每段 60 秒
        _B.goto(self.a, corpse["x"], corpse["y"], corpse["z"], tol=30, timeout=60, max_legs=4)
        p = (self.status() or {}).get("pos") or p
        if isinstance(p, dict):
            gap = abs((corpse.get("z") or 0) - (p.get("z") or 0))
    if corpse and fails < 2 and gap < 20:
        # P31：怪要走到尸体附近才看得到（释放灵魂时人在墓地），先走到 30 码外再看
        if _math.dist((p.get("x", 0), p.get("y", 0)), (corpse["x"], corpse["y"])) > 35:
            _B.goto(self.a, corpse["x"], corpse["y"], corpse["z"], tol=30, timeout=60, max_legs=4)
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
            if hostile_near and (hostile_near >= _B.RES_CROWD_N or (hostile_near >= 3 and res_margin < _B.RES_MARGIN_MIN)) \
                    and durability_min(self) >= DUR_HEALER_MIN and not getattr(self, "_escape_only", False):
                _lib.log(self.a, f"[P169] 尸体旁有 {hostile_near} 只敌对怪，警戒圈外余量只有 {round(res_margin)} 码，"
                            f"不在尸体旁复活，去灵魂医者处复活")
                hostile_hi = max(1, hostile_near)
                res_spot = None
            else:
                if hostile_near:
                    _lib.log(self.a, f"尸体旁有 {hostile_near} 只敌对怪，在警戒圈外的 {[round(v) for v in res_spot[:2]]}"
                                f"（离尸体 {round(_math.dist(res_spot[:2], (corpse['x'], corpse['y'])))} 码，"
                                f"离最近的警戒圈 {round(res_margin)} 码）复活")
                hostile_near = hostile_hi = 0
        else:
            dmin = durability_min(self)
            healer_ok = dmin >= DUR_HEALER_MIN and not getattr(self, "_escape_only", False)
            if healer_ok and getattr(self, "_res_hi_block", False) and not hostile_hi:
                # P134 第 3 条：尸体旁每个点都在高级游荡怪范围 / 高级怪警戒圈 20 码内，耐久够就去灵魂医者
                _lib.log(self.a, "尸体旁的复活点都在高级游荡怪范围或高级怪警戒圈 20 码内，去灵魂医者复活")
                hostile_hi = max(1, hostile_near)
                hostile_near = max(1, hostile_near)
            # P775：低耐久 + 尸体旁每个点都在警戒圈内（余量 <0）+ 10 分钟 100 码内已有死亡记录（含这次 ≥2），在原地复活
            # 等于送死（08:48:20 / 08:50:52 / 08:51:25 连续 3 次，最好的点还差 9 码）；改走灵魂医者，耐久只影响修理费
            _p775 = False
            if not healer_ok:
                try:
                    _n775 = _DOM_common_helpers._recent_deaths_near(corpse["x"], corpse["y"], 600, 100)
                    if _n775 >= 2:
                        _p775 = True
                        _INF.log_every(self.a, "p775b", 60,
                                  f"[P775] 尸体旁找不到警戒圈外的复活点（还差 {round(-res_margin)} 码），"
                                  f"10 分钟 100 码内已有 {_n775} 条死亡记录，最低耐久 {round(dmin * 100)}% 也去灵魂医者复活")
                        hostile_hi = max(1, hostile_near)
                        hostile_near = max(1, hostile_near)
                        self._escape_only = False
                        res_spot = None
                except Exception as _e775b:   # noqa: BLE001
                    _INF.log_every(self.a, "p775err", 60, f"[P775] 检查出错：{_e775b}")
            # 普通怪且耐久还够时先等它们走开；耐久低 / 高级怪 / 已等够：规划撤离点
            if _p775:
                pass                                  # P775：直接走下面「hostile_near → fails = 99」
            elif healer_ok and hostile_near and not hostile_hi and (getattr(self, "level", 1) or 1) >= 11 \
                    and getattr(self, "_corpse_waits", 0) < CORPSE_WAIT_MAX:
                pass                                  # 走下面原来的等待分支
            elif not healer_ok or not hostile_hi:
                if _math.dist(here[:2], res_spot[:2]) > 4:
                    _B.goto(self.a, *res_spot, tol=3, timeout=30, max_legs=2)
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
                    _lib.log(self.a, f"尸体旁找不到警戒圈外的复活点（最好的点还差 {round(-res_margin)} 码），"
                                f"在 {[round(v) for v in here[:2]]} 复活后撤到 {[round(v) for v in esc[:2]]}"
                                f"（最低耐久 {round(dmin * 100)}%，{'不用' if not healer_ok else '不必去'}灵魂医者）")
                    res_spot = here
                    hostile_near = hostile_hi = 0
    # P725：18:41:20 a5 被 Whelp 杀死后在尸体 34 码外复活，28 秒后同一只 Whelp 再杀；P176 要第 2 条死亡记录才改去灵魂医者。
    # 杀死自己的怪（deaths.jsonl attackers，死亡不满 120 秒）仍在尸体 60 码内活着，且耐久够，就不在尸体处复活
    if corpse and fails < 2 and gap < 20 and not getattr(self, "_escape_only", False) \
            and durability_min(self) >= DUR_HEALER_MIN:
        try:
            _killers = _DOM_combat_hunting._my_killers(self.name, 120)
            if _killers:
                _kn = [e.get("name") for e in self.look(limit=60)
                       if e.get("kind") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile"
                       and e.get("name") in _killers and e.get("pos")
                       and _math.dist(e["pos"][:2], (corpse["x"], corpse["y"])) <= 60]
                if _kn:
                    _lib.log(self.a, f"[P725] 杀死自己的 {_kn[0]} 等 {len(_kn)} 只怪仍在尸体 60 码内，不在尸体处复活，去灵魂医者处复活")
                    fails = 99
                    res_spot = esc = None
                    hostile_near = hostile_hi = 0
        except Exception as _e725:   # noqa: BLE001
            _INF.log_every(self.a, "p725err", 60, f"[P725] 检查出错：{_e725}")
    # P922（主 agent 2026-11-30 20:17）：Loch Modan 湖 19:47–20:11 同一片水 5 人次溺水，(-5280,-3163) 两人在同一坐标溺死、
    # 队长 19:49 / 20:11 两次溺死：尸体在水里，在尸体处复活又从水下开始，再溺一次。自己最近一次死亡（10 分钟内）是溺水 / 水中被杀，
    # 且耐久够，就去灵魂医者处复活（灵魂医者在岸上）
    if corpse and fails < 2 and not getattr(self, "_escape_only", False) and durability_min(self) >= DUR_HEALER_MIN:
        try:
            _c922 = None
            with open(_B.DEATHS, encoding="utf-8") as _f922:
                for _ln in reversed(_f922.readlines()[-60:]):
                    try:
                        _r922 = _json.loads(_ln)
                    except Exception:   # noqa: BLE001
                        continue
                    if _r922.get("name") == self.name:
                        if time.time() - time.mktime(time.strptime(_r922["time"], "%Y-%m-%d %H:%M:%S")) <= 600:
                            _c922 = str(_r922.get("cause") or "")
                        break
            if _c922 and ("溺水" in _c922 or "水中" in _c922):
                _lib.log(self.a, f"[P922] 刚才是{_c922[:20]}，尸体在水里，不在尸体处复活，去灵魂医者处复活")
                fails = 99
                res_spot = esc = None
                hostile_near = hostile_hi = 0
        except Exception as _e922:   # noqa: BLE001
            _INF.log_every(self.a, "p922err", 60, f"[P922] 检查出错：{_e922}")
    # P930（主 agent 2026-11-30 22:52）：Linyeshfive 22:35:49 / 22:49:13 两次死在 Wetlands (-3378,-2419)/(-3378,-2501)，
    # 都被同一群 Dragonmaw Bonewarder / Skeleton 围死；每次都在尸体旁警戒圈外 1 码处复活（P725 只看尸体 60 码内，怪群在 80 码外），
    # 复活后往外走又穿进同一群。自己 30 分钟内有 2 次以上死亡、彼此 150 码内（这次尸体也在其中），耐久够就去灵魂医者处复活
    if corpse and fails < 2 and not getattr(self, "_escape_only", False) and durability_min(self) >= DUR_HEALER_MIN:
        try:
            _p930 = []
            with open(_B.DEATHS, encoding="utf-8") as _f930:
                for _ln in _f930.readlines()[-80:]:
                    try:
                        _r930 = _json.loads(_ln)
                    except Exception:   # noqa: BLE001
                        continue
                    if _r930.get("name") != self.name or not _r930.get("pos"):
                        continue
                    if time.time() - time.mktime(time.strptime(_r930["time"], "%Y-%m-%d %H:%M:%S")) <= 1800 \
                            and _math.dist(_r930["pos"][:2], (corpse["x"], corpse["y"])) <= 150:
                        _p930.append(_r930["time"][11:19])
            if len(_p930) >= 2:
                _lib.log(self.a, f"[P930] 30 分钟内在这片 150 码内已死 {len(_p930)} 次（{', '.join(_p930)}），"
                            f"不在尸体处复活，去灵魂医者处复活")
                fails = 99
                res_spot = esc = None
                hostile_near = hostile_hi = 0
        except Exception as _e930:   # noqa: BLE001
            _INF.log_every(self.a, "p930err", 60, f"[P930] 检查出错：{_e930}")
    waits = getattr(self, "_corpse_waits", 0)
    # P109 第 2 条：装备已经快坏（_repair_now）时灵魂医者复活还要再掉 25% 耐久，多等几次让怪走开
    wmax = CORPSE_WAIT_MAX_BROKEN if getattr(self, "_repair_now", False) else CORPSE_WAIT_MAX
    if hostile_near and not hostile_hi and (getattr(self, "level", 1) or 1) >= 11 and waits < wmax:
        # P84 第 1 条：≥11 级在灵魂医者处复活有复活虚弱，尸体旁只是上限内的普通怪就先等它们走开
        self._corpse_waits = waits + 1
        _lib.log(self.a, f"尸体旁有 {hostile_near} 只普通怪，等 {CORPSE_WAIT} 秒再看（{waits + 1}/{wmax}），"
                    f"灵魂医者复活有复活虚弱")
        time.sleep(CORPSE_WAIT)
        return True
    if hostile_near:
        _lib.log(self.a, f"尸体旁有 {hostile_near} 只敌对怪，不回尸体，去灵魂医者处复活")
        fails = 99
    # P366：17:14:48–17:15:27 同点死了 3 人，17:16:42 法师「已在尸体处复活」，25 秒后再死。上面 P176 只在死亡后第一个 tick
    # 查一次，那时同伴的死亡记录还没写进 deaths.jsonl；真正去复活前（走到尸体、reclaim 之前）再查一遍
    if corpse and fails < 2 and gap < 20:
        try:
            _rd366 = _DOM_common_helpers._recent_deaths_near(corpse["x"], corpse["y"], 300, 100)
        except Exception:   # noqa: BLE001
            _rd366 = 0
        if _rd366 >= 2:
            if durability_min(self) >= DUR_HEALER_MIN and not getattr(self, "_escape_only", False):
                _lib.log(self.a, f"[P366] 复活前复查：尸体 100 码内 5 分钟已有 {_rd366} 条死亡记录，不在尸体处复活，去灵魂医者处复活")
                fails = 99
            else:
                _INF.log_every(self.a, "p366", 60, f"[P366] 复活前复查：尸体 100 码内 5 分钟已有 {_rd366} 条死亡记录，"
                                              f"最低耐久 {round(durability_min(self) * 100)}%，只能在尸体处复活")
    if corpse and fails < 2 and gap < 20:
        if res_spot:
            _B.goto(self.a, *res_spot, tol=3, timeout=60, max_legs=4)
            _pp = (self.status() or {}).get("pos") or {}
            if _math.dist((_pp.get("x", 0), _pp.get("y", 0)), (corpse["x"], corpse["y"])) > 37:
                _B.goto(self.a, corpse["x"], corpse["y"], corpse["z"], tol=8, timeout=60, max_legs=4)
        else:
            _B.goto(self.a, corpse["x"], corpse["y"], corpse["z"], tol=8, timeout=180)
        for _ in range(4):
            r = self.a.call("reclaim_corpse")
            if self.status().get("life", {}).get("state") == "alive":
                _lib.log(self.a, "已在尸体处复活")
                self._post_res = True
                getattr(_gate, "mark_res", lambda m: None)(self)   # P658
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
    # P535：2026-11-26 07:26–08:30 牧师灵魂停在悬崖上 (-8860,-2486,172)，尸体就在正下方 (-8864,-2493,140)，
    # 平面 8 码、立体约 33 码，在服务器 reclaim 半径（39 码，按立体距离算）内。高度差 ≥20 就判「够不到」去灵魂医者，
    # 去灵魂医者的路又卡在永久卡点，跑尸 60 多分钟。立体距离 36 码内直接试 reclaim，成功就不跑了
    try:
        if corpse and fails < 2:
            _d3 = _math.dist((p.get("x", 0), p.get("y", 0), p.get("z", 0)),
                             (corpse["x"], corpse["y"], corpse.get("z") or 0))
            if _d3 <= 36 and _DOM_common_helpers._recent_deaths_near(corpse["x"], corpse["y"], 300, 100) < 2:
                self.a.call("reclaim_corpse")
                if (self.status() or {}).get("life", {}).get("state") == "alive":
                    _lib.log(self.a, f"[P535] 高度差 {round(gap)} 但离尸体立体 {round(_d3)} 码，在 reclaim 半径内，已在尸体处复活")
                    self._post_res = True
                    self._death_checked = False
                    self._corpse_waits = 0
                    self._escape_only = False
                    _after_res_durability(self)
                    return True
                _INF.log_every(self.a, "p535", 120, f"[P535] 离尸体立体 {round(_d3)} 码，reclaim 没成功，照旧去灵魂医者")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(self.a, "p535err", 300, f"[P535] 近距 reclaim 出错：{repr(ex)[:80]}")
    # 尸体够不到：去墓地灵魂医者处复活
    h = getattr(self, "_healer_goal", None) or _pick_healer(self, st.get("map", 0), p)
    if not h:
        return True
    if not getattr(self, "_healer_goal", None):
        self._healer_goal = h
        _lib.log(self.a, f"尸体够不到（高度差 {round(gap)}），去墓地灵魂医者处复活 ({round(h['x'])},{round(h['y'])})")
    # P346：灵魂卡在墓地出生点的导航网格孤岛里（15:11 起三人停在 (-9400,-1892,113)，goto 每次 0 位移，37 分钟没复活）。
    # 位置 8 码内不动满 120 秒：先向前跳 3 次，还是没动就用服务器的 unstuck（灵魂可用，10 分钟一次，最后手段）
    try:
        _gp = (p.get("x", 0), p.get("y", 0))
        _gs = getattr(self, "_ghost_stuck", None)
        if _gs is None or _math.dist(_gs[0], _gp) > 8 or _math.dist(_gp, (h["x"], h["y"])) <= 12:   # P732：30 → 12（复活要在约 10 码内，a5 停在 29 码不动不触发脱困）
            self._ghost_stuck = (_gp, time.time())
        elif time.time() - _gs[1] >= 120:
            _lib.log(self.a, f"[P346] 灵魂在 {[round(v) for v in _gp]} 不动 {round(time.time() - _gs[1])} 秒（离灵魂医者 "
                        f"{round(_math.dist(_gp, (h['x'], h['y'])))} 码），先向前跳")
            for _ in range(3):
                self.a.call("jump", mode="forward")
                time.sleep(1.5)
            _p2 = (self.status() or {}).get("pos") or {}
            if _math.dist((_p2.get("x", 0), _p2.get("y", 0)), _gp) <= 8:
                _r = self.a.call("unstuck")
                _lib.log(self.a, f"[P346] 跳了 3 次还在原地，用 unstuck：{str(_r)[:160]}")
            self._ghost_stuck = ((_p2.get("x", 0), _p2.get("y", 0)), time.time())
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(self.a, "p346stuck", 300, f"[P346] 灵魂脱困出错：{repr(ex)[:80]}")
    _B.goto(self.a, h["x"], h["y"], h["z"], tol=6, timeout=120)
    ent = next((e for e in self.look(limit=40) if "spirit_healer" in (e.get("roles") or [])
                or e.get("name") == "Spirit Healer"), None)
    if ent:
        _B.goto(self.a, *ent["pos"], tol=3)
        r = self.a.call("resurrect_at_spirit_healer", target=ent["id"])
        # P218：21:41:18 返回 ERR too far from the spirit healer (15 yd)，bot 当成复活成功，三人到 21:44 仍是死的。
        # 报「too far」就走到灵魂医者脚边（tol=2）重试，最多 3 次；还不行就不当作复活，下个 tick 再来
        _tries = 0
        while isinstance(r, dict) and "too far" in str(r.get("error", "")).lower() and _tries < 3:
            _tries += 1
            _lib.log(self.a, f"[P218] 灵魂医者复活被拒：{str(r.get('error'))[:60]}，走近重试（第 {_tries} 次）")
            _B.goto(self.a, *ent["pos"], tol=2, timeout=30)
            try:      # P732：goto 后仍离医者 >8 码（寻路绕远路 / 被别的线程拉走）时，直接 move_to 沿直线走向医者
                _pp = (self.status() or {}).get("pos") or {}
                _dd = _math.dist((_pp.get("x", 0), _pp.get("y", 0)), (ent["pos"][0], ent["pos"][1]))
                if _dd > 8:
                    _INF.log_every(self.a, "p732mv", 60, f"[P732] 灵魂离医者仍 {round(_dd)} 码，直线 move_to 走向医者")
                    self.a.call("move_to", x=ent["pos"][0], y=ent["pos"][1], z=ent["pos"][2])
                    time.sleep(min(6, 1 + _dd / 7))
            except Exception as ex732:   # noqa: BLE001
                _INF.log_every(self.a, "p732mverr", 300, f"[P732] 直线走向医者出错：{repr(ex732)[:80]}")
            time.sleep(1)
            r = self.a.call("resurrect_at_spirit_healer", target=ent["id"])
        if isinstance(r, dict) and r.get("error"):
            _lib.log(self.a, "灵魂医者复活失败:", str(r)[:100], "，下个 tick 再试")
            time.sleep(2)
            return True
        _lib.log(self.a, "灵魂医者复活:", str(r)[:100])
        self._corpse_fails = 0
        self._corpse_waits = 0
        self._post_res = True
        self._healer_res_t = time.time()
        getattr(_gate, "mark_res", lambda m: None)(self)   # P658：queued 不等于已复活，活过来 +3 秒内不施法
        dur = res_sick_duration(getattr(self, "level", 1))
        if dur:
            self._res_sick_until = time.time() + dur
            _lib.log(self.a, f"复活虚弱 {round(dur / 60)} 分钟，期间不开怪")
        time.sleep(2)
        self.status()
        self._escape_only = False
        # 用户 2026-11-22「下午 3 点后为啥升级这么慢」：18:11–19:55 四人死在暮色森林乌鸦岭墓地一带 200 多次。
        # 灵魂医者 (-10602,294) 本身就在 23–26 级 Skeletal Horror 的游荡范围里，每次复活出来几秒就被打死，
        # 撤退也撤不出去。复活点 100 码内 10 分钟有 ≥3 次死亡、或身边 40 码有高级/稀有怪时，复活后立刻炉石，
        # 读条期间锁住本线程（不移动、不撤退），炉石点和队伍一样（哨兵岭）
        try:
            _p = self.pos
            _n = _DOM_common_helpers._recent_deaths_near(_p[0], _p[1], secs=600, r=100)
            _ents = self.look(limit=40)
            _pt = getattr(self, "_party", None)
            _hot = [e for e in _ents if T.hostile_alive(e) and (e.get("distance") or 99) <= 40 and _DOM_common_helpers._strong_mob(_pt, e, _ents)]
            if (_n >= 2 or _hot) and not _DOM_movement_travel._hearth_blocked(self.a):   # P420：3→2（10:49–10:55 同一灵魂医者旁 10 分钟死 5 次才触发）
                _lib.log(self.a, f"[复活点危险] 灵魂医者旁 10 分钟死了 {_n} 次"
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
                _lib.log(self.a, f"[复活点危险] 炉石用不了：{str(_r)[:80]}")
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(self.a, "res_hearth_err", 300, f"[复活点危险] 出错：{repr(ex)[:80]}")
        _after_res_durability(self)
    return True


def _p934_water_risk(m, qid):
    """P934：任务的击杀来源怪（kill_loot / kill）有刷新点离 24 小时内水中 / 溺水死亡点 ≤100 码，且这类死亡 ≥2 人次 → 返回原因，否则 None。
    水域范围不写死坐标，直接用 deaths.jsonl 的死亡点（同 P920 / P924③）。出错返回 None（不拦）。"""
    try:
        now = time.time()
        key = (m.map, qid)
        hit = _B._P934_CACHE.get(key)
        if hit and now - hit[0] < 120:
            return hit[1]
        res = None
        dp = []
        with open(_B.DEATHS, encoding="utf-8") as f:
            for ln in f.readlines()[-1500:]:
                try:
                    rec = _json.loads(ln)
                    c = str(rec.get("cause") or "")
                    p = rec.get("pos") or []
                    if rec.get("map", 0) == m.map and len(p) >= 2 and ("溺水" in c or "水中" in c) \
                            and 0 <= now - time.mktime(time.strptime(rec["time"], "%Y-%m-%d %H:%M:%S")) <= _B.P934_WIN:
                        dp.append((p[0], p[1]))
                except Exception:   # noqa: BLE001
                    continue
        if len(dp) >= _B.P934_MIN:
            g = Q.guide().get(qid) or {}
            names = {s.get("name") for o in g.get("objectives") or [] for s in o.get("sources") or []
                     if str(s.get("kind", "")).startswith("kill") and s.get("name")}
            for nm in names:
                sp = _DOM_questing_quests.db_spawns(m.map, nm)
                n = sum(1 for d in dp if any(_math.dist(d, (q[0], q[1])) <= _B.P934_R for q in sp))
                if n >= _B.P934_MIN:
                    res = f"来源怪 {nm} 刷新点 {_B.P934_R} 码内 24 小时有 {n} 人次水中死亡"
                    break
        _B._P934_CACHE[key] = (now, res)
        return res
    except Exception:   # noqa: BLE001
        return None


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
                       and e.get("pos") and _lib.dist(_p[:2], e["pos"][:2]) <= 30]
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
            _ss = [s for s in getattr(party, "_strong_spots", []) if s[1] > _now and _p and _lib.dist(s[0][:2], _p[:2]) <= 120]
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
                   "dist": round(_lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"]))) if x.st.get("pos") else None}
                  for x in (party.members if party else []) if x is not m],
    }
    if late:
        rec["late"] = True
    if len(rec["hp_last_30s"]) < 3:
        # 第 201 轮：09:02:25 Linyeshtwo 死亡记录 hp_last_30s 只有 [0]，无法判断死因；标明采样缺失，别误当成秒杀
        rec["sample_missing"] = True
        # P445：16:01:02 Linyeshone 死亡记录采样缺失、combat.jsonl 也没有对应战斗（成员线程被长调用占住，tick 没采样）。
        # 补写：最后一次采样距今多少秒、死亡时服务器状态里的攻击者（名字 / 等级 / 距离）、死前 60 秒的事件，供复盘
        try:
            _hh = getattr(m, "_hist", []) or []
            rec["hist_gap_s"] = round(time.time() - _hh[-2]["t"]) if len(_hh) >= 2 else None
            rec["attacker_details_at_death"] = [
                {k: x.get(k) for k in ("name", "level", "distance", "hp_pct") if k in x}
                for x in (st.get("attacker_details") or [])[:8]]
            rec["hp_pct_at_death_status"] = st.get("hp_pct")
        except Exception:   # noqa: BLE001
            pass
    if _guess and names and rec["cause"] == "溺水":
        # P841：纯溺水不是怪群，去掉推断的怪群前缀和 attackers（10:31 Linyeshtwo 溺水被记成「推断：怪群；溺水」）
        rec["attackers"] = []
    elif _guess and names:
        rec["attackers_guess"] = _guess              # P192：attackers 是推断出来的，不是战斗记录
        rec["cause"] = f"推断：{', '.join(sorted(names))}（{_guess}）；{rec['cause']}"
    with open(_B.DEATHS, "a", encoding="utf-8") as f:
        f.write(_json.dumps(rec, ensure_ascii=False) + "\n")
    _lib.log(m.a, f"[死亡记录] {rec['cause']}（lv{lvl} {rec['zone']}）{'[补记]' if late else ''}")


def _p978_flee_no_trail(m, party, d, _hp, _atts):
    """P978：没有来路点时的兜底：先放脱离技能 + 药水 / 盾，然后按 P800 的 5 个角度选点背离攻击者质心走 60 码，
    走出攻击者 25 码外或 hp≥70% / 攻击者<2 时回到冲入口。d≤150 仍继续冲。每次只改一个动作。
    触发返回 True（已处理）/ False（继续冲入口）。"""
    try:
        if d <= 150:
            return False
        # P978：先放脱离技能
        try:
            _p576_escape(m, _atts, hold_ok=False, party=party)
        except Exception:   # noqa: BLE001
            pass
        # P978：用药水 / 盾（牧师 Renew → 盾 → 药水，其它职业只药水）
        now = time.time()
        auras = {x.get("name") for x in ((m.a.call("status") or {}).get("auras") or []) if isinstance(x, dict)}
        used = []
        if m.cls == "priest":
            sp = []
            if "Renew" not in auras:
                sp.append("Renew")
            if "Weakened Soul" not in auras and "Power Word: Shield" not in auras:
                sp.append("Power Word: Shield")
            n = T.try_cast(m, sp[:1]) or (T.try_cast(m, sp[1:]) if len(sp) > 1 else None)
            if n:
                used.append(n)
        # P1016：16:18:05 a5 hp≈100% 时这里静默喝了药水（药水 2 分钟共用冷却），9 秒后 hp 58% 的 P651 就「没有可用的药水」。血量够高不喝
        if not used and _hp < 70 and now - getattr(m, "_potion_t", 0) >= 120:
            for i in m.bag_items().get("items", []):
                if "Healing Potion" in i["name"]:
                    m.a.call("use_item", item=i["id"])
                    m._potion_t = now
                    used.append(i["name"])
                    _INF.log_every(m.a, "p1016pot", 10, f"[P1016] P978 背离前 hp {round(_hp)}% 喝 {i['name']}")
                    break
        # P978：按 P800 选点背离攻击者质心
        aps = [a["pos"] for a in _atts if a.get("pos")]
        if not aps:
            _INF.log_every(m.a, "p978nopos", 15, f"[P978] 无来路点，攻击者无坐标，继续冲")
            return False
        cx, cy = sum(p[0] for p in aps) / len(aps), sum(p[1] for p in aps) / len(aps)
        dx, dy = m.pos[0] - cx, m.pos[1] - cy
        n = max(1.0, (dx * dx + dy * dy) ** 0.5)
        P978_BACK_D = 60      # P978：背离攻击者走的距离（码）
        _best = None
        # P978：第 1 轮排除营地圈 / 强点 / 高级区；5 个角度全被挡（16:17–16:19 5 次）时第 2 轮降级成只按近期死亡点打分，不再「继续冲」
        for _strict in (True, False):
            for _i, _deg in enumerate((0, 70, -70, 140, -140)):
                _c, _s = _math.cos(_math.radians(_deg)), _math.sin(_math.radians(_deg))
                _px = m.pos[0] + (dx * _c - dy * _s) / n * P978_BACK_D
                _py = m.pos[1] + (dx * _s + dy * _c) / n * P978_BACK_D
                if _strict and (_in_camp_zone(m.map, (_px, _py)) or _DOM_party_regroup._near_strong_spot(party, (_px, _py), _B.STRONG_SPOT_R2)):
                    continue
                try:
                    _nd = _DOM_common_helpers._recent_deaths_near(_px, _py, secs=300, r=120)
                    _hl = _danger0.area_high_level(m.map, (_px, _py, m.pos[2]), m.level or 1) is not None
                except Exception:   # noqa: BLE001
                    _nd, _hl = 0, False
                _score = _nd + (1 if (_hl and _strict) else 0)
                if _best is None or _score < _best[0]:
                    _best = (_score, _i, _px, _py)
                if _score == 0:
                    break
            if _best is not None:
                if not _strict:
                    _INF.log_every(m.a, "p978relax", 15, "[P978] 5 个背离角度都在营地圈 / 高级区内，降级：只按近期死亡点选点，仍背离")
                break
        tx, ty = _best[2], _best[3]
        _INF.log_every(m.a, "p978", 15, f"[P978] 无来路点，离入口 {round(d)} 码 hp {round(_hp)}% 攻击者 {len(_atts)}，"
                  f"背离攻击者 {round(P978_BACK_D)} 码到 {[round(tx), round(ty)]}{'（药水/盾: ' + '、'.join(used) + '）' if used else ''}")
        # P978：走到目标点，走出攻击者 25 码外或达到安全条件（hp≥70% / 攻击者<2）就停
        m.a._no_attack_until = time.time() + 20
        try:
            _walk_steps = 6      # 最多走 6 次，每次 3 秒
            for _ in range(_walk_steps):
                m.a.call("move_to", x=tx, y=ty, z=m.pos[2])
                time.sleep(3)
                _st = m.a.call("status") or {}
                _hp_now = _st.get("hp_pct")
                _atts_now = [x for x in (_st.get("attacker_details") or []) if (x.get("distance") or 99) <= 40]
                # P978：解除条件：hp≥70% 或 攻击者<2 或 距最近攻击者>25 码
                if _hp_now and _hp_now >= 70:
                    _INF.log_every(m.a, "p978ok", 15, f"[P978] 背离途中 hp 升到 {round(_hp_now)}% ≥70%，回到冲入口")
                    return True
                _fear = time.time() - getattr(m, "_p978_fear_t", 0) <= P1012_FEAR_S
                if _fear:      # P1012：群体恐惧后被恐惧的怪不以我为目标，attacker_details 暂时清零；8 秒内改用 40 码内敌对活怪数
                    _n40 = _p1012_hostile_near(m)
                    if _n40 >= 2:
                        _INF.log_every(m.a, "p1012fear", 10, f"[P1012] 放过群体恐惧 {round(time.time() - m._p978_fear_t)} 秒内，攻击者 {len(_atts_now)} 但 40 码内敌对怪 {_n40} 只，不解除背离")
                    else:
                        _INF.log_every(m.a, "p978ok2", 15, f"[P978] 背离途中（群体恐惧后）40 码内敌对怪降到 {_n40} <2，回到冲入口")
                        return True
                elif len(_atts_now) < 2:
                    _INF.log_every(m.a, "p978ok2", 15, f"[P978] 背离途中攻击者降到 {len(_atts_now)} <2，回到冲入口")
                    return True
                if _atts_now and min((x.get("distance") or 99) for x in _atts_now) > 25:
                    _INF.log_every(m.a, "p978ok3", 15, f"[P978] 背离途中距最近攻击者 {round(min((x.get('distance') or 99) for x in _atts_now))} >25 码，回到冲入口")
                    return True
                if _lib.dist(m.pos, (tx, ty)) < 10:
                    _INF.log_every(m.a, "p978arr", 15, f"[P978] 已到背离点，但仍有 {len(_atts_now)} 只攻击者在 ≤25 码内，停在此处")
                    return True
        except Exception as _e978:   # noqa: BLE001
            _INF.log_every(m.a, "p978err", 300, f"[P978] 背离出错：{repr(_e978)[:80]}")
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p978outerr", 300, f"[P978] 无来路点兜底出错：{repr(ex)[:80]}")
        return False


def _p952_weak(m, party, near_att):
    """P952：Wetlands (-3560,-1400) 一带 22–25 级 Mottled 怪 36 分钟死 2 人，P508「出没点内血量 <50% 全队撤」不看攻击者强弱，
    撤退点走不到，撤退路上死亡。攻击者等级都已知（>0）且 ≤ 队伍最低 +P952_LVL_GAP、非 _flee_mob、_power.assess 判在场战力打得过时返回 True
    （调用方不触发 P508 全队撤，照常还手）。解除条件：任一攻击者等级未知 / 偏高 / 战力不够 / 虚弱期；
    同一人连续豁免超过 P952_CAP_S 秒放回原逻辑。出错返回 False（保持原撤退行为）。"""
    try:
        if not near_att or _DOM_common_helpers.res_sick_left(m) > 0:
            return False
        mn = _DOM_common_helpers._min_lvl(party)
        lvs = [(x.get("level") or (_B._mob_min(x.get("name") or "") if x.get("name") else 0) or 0) for x in near_att]
        if not mn or not lvs or not all(0 < v <= mn + _B.P952_LVL_GAP for v in lvs) or any(_DOM_common_helpers._flee_mob(party, x) for x in near_att):
            m._p952_since = None
            return False
        ents = _DOM_combat_hunting._seen_ents(m)
        byid = {e.get("id"): e for e in ents}
        e0 = byid.get(near_att[0].get("id")) or near_att[0]
        pa = _power.assess(m, party, e0, ents)
        if pa["act"] != "go":
            m._p952_since = None
            return False
        now = time.time()
        t0 = getattr(m, "_p952_since", None)
        if t0 is None or now - t0 > _B.P952_CAP_S + 60:
            t0 = m._p952_since = now
        if now - t0 > _B.P952_CAP_S:
            return False
        _INF.log_every(m.a, "p952weak", 30, f"[P952] {m.name} 在出没点内血 <50%，攻击者 {[x.get('name') for x in near_att][:3]} 等级 {lvs} "
                                       f"≤队伍最低 {mn}+{_B.P952_LVL_GAP} 且{pa['txt']}，不触发 P508 全队撤，原地还手")
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p952err", 300, f"[P952] 判断低威胁攻击者出错：{repr(ex)[:100]}")
        return False


def _strong_flee(m, party, near_att):
    """P190：12:58:25 队长被 26 级 Vultros 打，到 12:59:45 才全队撤（80 秒），期间战士 6 次「换目标把仇恨拉回来」、
    赶路停下来战斗，4 人死。被 _flee_mob 打时不等掉血 ≥20%（P179）也不等队长喊撤：立刻往远离怪的方向撤 100 码，
    并把撤退点记到 party._retreat，其他人一起撤。60 秒内最多 5 次，避免被追着跑到永远不还手。"""
    if party is None or not near_att:
        return False
    if _DOM_party_regroup._p966_in_dungeon(m):      # P966 B：副本里（队长在不在本图都一样）稀有怪 / 强怪不触发全队撤，由副本战术（坦克拉怪、控场、inside_hold 出口）处理
        _INF.log_every(m.a, "p966sf", 60, f"[P966] {m.name} 在副本里（map {m.map}），强怪 / 稀有怪不发全队撤，原地还手")
        return False
    # P960：原来这里的「冲入口」分支（只有被打才进、每人各自触发、写 _no_attack_until 被 P657 / P662 当撤退令）已移到
    # common_tick 开头的 _p960_dash_tick（party 级、不写 _no_attack_until）
    strong = next((x for x in near_att if x.get("pos") and _DOM_common_helpers._flee_mob(party, x)), None)
    _p508 = None
    # P722：出没点分支（P508）原来不看攻击者是谁，17 级 Whelp 也触发全队撤。攻击者等级都已知且 ≤ 队伍最低 -ELITE_WEAK_GAP、
    # 都不是 _flee_mob（稀有 Rank 2 / 高级）时不触发；取不到等级才保守撤。
    _p722_weak = False
    try:
        _mn722 = _DOM_common_helpers._min_lvl(party)
        _lvs722 = [(x.get("level") or (_B._mob_min(x.get("name") or "") if x.get("name") else 0) or 0) for x in near_att]
        # P838：虚弱期的人被打不套用「低级怪不触发全队撤」
        _p722_weak = bool(_mn722 and _lvs722 and _DOM_common_helpers.res_sick_left(m) <= 0 and all(0 < v <= _mn722 - _B.ELITE_WEAK_GAP for v in _lvs722))
        # P845：攻击者里有精英且（60 码内有精英簇 / 等级接近队伍）时不算 weak，走原来的全队撤
        if _p722_weak and any(_DOM_combat_hunting._p845_is_elite(x) for x in near_att):
            _e845 = _DOM_combat_hunting._seen_ents(m)
            _dx = next((x for x in near_att if _p845_elite_danger(party, x, _e845)), None)
            if _dx:
                _p722_weak = False
                strong = strong or _dx if _dx.get("pos") else strong
                _INF.log_every(m.a, "p845weak", 60, f"[P845] 攻击者 {[x.get('name') for x in near_att][:3]} 含精英簇 / 接近队伍等级的精英，不算低级怪，按全队撤处理")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p722err", 300, f"[P722] 判断低等级攻击者出错：{repr(ex)[:100]}")
    # P942：第 467 轮 12:00–12:03 每人都只被 ≤2 只低级怪打（P515 / P722 都判原地打），全队合计 5 只，撤退令等到 Conjurer 才下。
    # 全队合计围攻 ≥P942_SIEGE_N 只等条件成立就按「围攻」喊全队撤，P722 的低级豁免也取消
    if not strong:
        try:
            _n942, _w942, _p942 = _DOM_party_regroup._p942_team_siege(party)
            if _w942 and (_p942 or m.pos):
                _pp942 = _p942 or m.pos
                if isinstance(_pp942, dict):
                    _pp942 = (_pp942["x"], _pp942["y"], _pp942.get("z", 0))
                strong = {"name": f"围攻的 {_n942} 只怪", "pos": _pp942}
                _p722_weak = False
                _INF.log_every(m.a, "p942siege", 20, f"[P942] {_w942}，不等高级 / 稀有怪，全队撤")
        except Exception as _e942:   # noqa: BLE001
            _INF.log_every(m.a, "p942err", 300, f"[P942] 全队围攻判断出错：{_e942!r}")
    if not strong and not _p722_weak:
        # P508：08:15–08:21 Chatter 点 150 码内被 Dire Condor / Tarantula / Murloc 围着打，只有被稀有怪打的人才触发 P190，
        # 圈内其他人照打到死（4 人次）。稀有怪警戒期（10 分钟）内、自己在出没点 150 码内、血量 <50% 且被打时，
        # 也全队撤，撤退方向取「远离出没点」而不是远离当前攻击者
        try:
            _hp508 = m.st.get("hp_pct", 100)
            if time.time() < getattr(party, "_strong_alert_until", 0) and _hp508 is not None and _hp508 < 50:
                _sp508 = next((s[0] for s in getattr(party, "_strong_spots", [])
                               if s[1] > time.time() and _lib.dist(s[0], m.pos) <= _B.STRONG_SPOT_R), None)
                if _sp508 and _p952_weak(m, party, near_att):    # P952：攻击者都是不强于队伍的低威胁怪，不触发全队撤，原地打
                    _sp508 = None
                if _sp508:
                    _p508 = _sp508
                    strong = {"name": "出没点内的怪", "pos": _sp508}
        except Exception:   # noqa: BLE001
            _p508 = None
    if not strong:
        if _p722_weak:
            _INF.log_every(m.a, "p722weak", 60, f"[P722] 攻击者 {[x.get('name') for x in near_att][:3]} 都比队伍最低等级低 ≥{_B.ELITE_WEAK_GAP} 级，"
                                           f"不按出没点触发全队撤")
        return False
    now = time.time()
    n = [t for t in getattr(m, "_flee190_t", []) if now - t < 60]
    if len(n) >= 5:
        return False
    m._flee190_t = n + [now]
    sp = strong["pos"]
    if isinstance(sp, dict):
        sp = (sp["x"], sp["y"], sp.get("z", 0))
    if _p508 is None and not str(strong.get("name") or "").startswith("围攻的"):   # P942：围攻撤退不登记高级怪出没点（避免 30 分钟封整片营地）
        _DOM_common_helpers._note_strong_alert(party, sp, strong.get("name") or "")
    else:
        _INF.log_every(m.a, "p508flee", 10, f"[P508] {m.name} 在稀有怪出没点 {_B.STRONG_SPOT_R} 码内被打且血量 <50%，不等被稀有怪打，全队撤，方向远离出没点")
    # P947：围攻撤退（P942）没有单只怪等级，原来写成「? 级/稀有」误导复查，改写「围攻」
    _lv947 = strong.get('level')
    _kind947 = f"{_lv947 or '?'} 级/稀有" if (_lv947 or not str(strong.get("name") or "").startswith("围攻的")) else "围攻"
    _INF.log_every(m.a, "p190flee", 10, f"[P190] 被 {strong.get('name')}（{_kind947}，队伍最低 "
                                   f"{_DOM_common_helpers._min_lvl(party)} 级）打，立刻脱战全队撤，不拉仇恨不硬打")
    try:
        dx, dy = m.pos[0] - sp[0], m.pos[1] - sp[1]
        nn = max(1.0, (dx * dx + dy * dy) ** 0.5)
        _rt = getattr(party, "_retreat", None)
        if m is not party.leader and not (_rt and time.time() < _rt[0]):
            party._retreat = (now + 30, m.pos[0] + dx / nn * 100, m.pos[1] + dy / nn * 100, m.pos[2],
                              f"{m.name} 被 {strong.get('name')} 打")
        if getattr(m, "_following", False):
            m.a.call("stop_follow")
            m._following = False
    except Exception:   # noqa: BLE001
        pass
    # P948：撤退原因文字写实际类型（围攻 / 精英 / 稀有 / 高级），免得复查误读；「围攻」「精英」与「高级/稀有」一样触发 _strong343 的全队免打断
    _tp948 = "围攻" if str(strong.get("name") or "").startswith("围攻的") else ("稀有" if _B._rare_mob(strong.get("name") or "") else
             "精英" if _DOM_combat_hunting._p845_is_elite(strong) else "高级/稀有")
    _DOM_common_helpers._retreat_from(m, party, sp, f"{m.name} 被 {strong.get('name')}（{_tp948}）打", d=100)
    return True


def _p845_elite_danger(party, e, ents=None):
    """P845：Loch Modan Mo'grosh 营地全是 Rank 1 精英（18–20 级，队伍 22–24 级），原来 _strong_mob / _flee_mob / _p722_weak
    只比等级，把它们当小怪，14:57–16:25 十次死亡。e 是精英，且（60 码内另有 ≥1 只活着的敌对精英，或 e 等级 ≥ 队伍最低 -4）时返回 True。
    取不到等级 / 队伍等级时返回 False（不改变原判断）。无期限封印：不适用，只是把「打得过」的捷径让位给原来的撤退 / 不协助逻辑。"""
    try:
        if not _DOM_combat_hunting._p845_is_elite(e):
            return False
        mn = _DOM_common_helpers._min_lvl(party)
        lv = e.get("level") or (_B._mob_min(e.get("name") or "") if e.get("name") else 0) or 0
        if not mn or not lv or lv <= mn - _B.P845_FAR_GAP:
            return False
        ep = e.get("pos")
        # P901（用户 2026-11-30 17:1x「给圣骑士箱子开例外，全队一起进营地」）：用户指令 zone_ok 圈（外扩 P901_EXTRA）内，
        # 单只精英不算危险（全队打 1 只精英没问题），只有 60 码内另有精英（一次来 2 只以上）才算。指令步骤结束 180 秒后自动失效
        _in901 = bool(ep) and _p901_order_camp(ep)
        if lv >= mn - P845_NEAR_GAP and not _in901:
            return True
        if ep and ents:
            n = 0
            for o in ents:
                if o is e or o.get("id") == e.get("id") or not o.get("pos") or not _DOM_combat_hunting._p845_is_elite(o):
                    continue
                if o.get("alive", True) is False or o.get("reaction", "hostile") != "hostile":
                    continue
                ol = o.get("level") or 0
                if ol and ol <= mn - _B.P845_FAR_GAP:
                    continue
                if _math.hypot(o["pos"][0] - ep[0], o["pos"][1] - ep[1]) <= P845_PACK_R:
                    n += 1
            return n >= 1
        return False
    except Exception:   # noqa: BLE001
        return False


def _p639_bad(m, pt):
    """P639：撤退点硬过滤——落在任一 CAMP_ZONES 圈 +P639_RING 内、30 分钟内 150 码有死亡、150 码内 ≥P639_DENS_N 只 10 级以上怪。"""
    try:
        _n628 = time.time()
        if any(u[2] > _n628 and _lib.dist(pt, (u[0], u[1])) <= P628_UNREACH_R for u in _B.P628_UNREACH):
            return True       # P628：30 分钟内记为「走不到」的撤退点
        # P949：本地网格判可达的点，服务器寻路仍回 path unreachable（15:47 (-10500,-601) 全队 7 次）。lib.goto 15 分钟内
        # 已在 30 码内记过 ≥1 次 path unreachable 的点直接剔除、取下一个候选（期限 = UNREACH_WIN，到期自动解除；候选全被剔除时下游照旧降级选点）
        if _lib.unreach_hits(pt[0], pt[1]) >= 1:
            _INF.log_every(m.a, "p949bad", 30, f"[P949] 撤退候选 {[round(pt[0]), round(pt[1])]} 15 分钟内 path unreachable 过，剔除")
            return True
        if m.map == 0:
            _now = time.time()
            for c, r in list(_B.CAMP_ZONES) + _p649_zones():     # P649：动态圈同样算
                if _lib.dist(pt, c) <= r + _B.P639_RING and not any(u > _now and _lib.dist(c, k) <= kr for k, (kr, u) in _B._CAMP_OK.items()):
                    return True
        if _DOM_common_helpers._recent_deaths_near(pt[0], pt[1], 1800, 150) > 0:
            return True
        # P997：撤退点在水里 / 海底（[-2700,-872] 海底 z-38，a1 选了它卡死）不能当撤退点；查不到高度不算水点
        from domains.survival import water as _W
        if _W.p997_wet_pt(m.map, pt):
            _INF.log_every(m.a, "p997wet", 30, f"[P997] 撤退候选 {[round(pt[0]), round(pt[1])]} 在水里 / 海底，剔除")
            return True
        return _DOM_logistics_bags_bank._hostile_density(m.map, (pt[0], pt[1]), _CONST.P634_DENS_R, 10) >= _B.P639_DENS_N
    except Exception:   # noqa: BLE001
        return False


def _p639_shared(m, party):
    """P639 重开：20 秒内别人已定好的撤退点（party._retreat_pt）且自己走得到时返回它，让全队撤到同一个点。"""
    try:
        sh = getattr(party, "_retreat_pt", None) if party is not None else None
        rt = getattr(party, "_retreat", None) if party is not None else None
        if not sh or sh[3] == m.name or time.time() - sh[0] > P639_SHARE_S or not (rt and time.time() < rt[0]):
            return None
        if not _DOM_movement_travel._p639_reach(m, (sh[1], sh[2])) or _lib.unreach_hits(sh[1], sh[2]) >= 1:      # P949：服务器寻路已回过 unreachable 的共用点不再用
            return None
        return (sh[1], sh[2], sh[3])
    except Exception:   # noqa: BLE001
        return None


def _p577_source_unsafe(m, qid):
    """P577（第二次，上次 +1 级放宽选中了来源在营地 / 湖边的 Solomon's Law，5 小时 0/10、4 次近团灭）：
    任务来源怪的刷新点里，不在营地圈、离热死亡点 >TURNIN_DEATH_R 码的才算安全；一个安全点都没有，
    或离队伍最近的安全点路线穿营地圈 / 湖框，返回原因，否则 None。查不到刷新点不拦。"""
    pts = []
    for n in _DOM_combat_hunting._p577_names(qid):
        pts += _DOM_questing_quests.db_spawns(m.map, n) or []
    if not pts:
        return None
    spots = _danger0.death_spots(m.map)
    safe = [p for p in pts if not _in_camp_zone(m.map, p) and not any(_lib.dist(p, d) <= _B.TURNIN_DEATH_R for d in spots)]
    if not safe:
        return f"{len(pts)} 个刷新点全在营地圈 / 死亡点附近"
    near = min(safe, key=lambda p: _lib.dist(m.pos, p))
    hz = _DOM_common_helpers._route_hazard(m, near)
    if hz:
        return f"最近的安全刷新点路线 {hz}"
    return None


def _turnin_camp_risk(m, party, pos, forced=False):
    """P168(a)：交任务 / 物体终点在怪营里（80 码内 ≥8 只 ≥(队伍最低−8) 级的敌对怪），或 130 码内有热死亡点，返回原因，否则 None。
    用户 2026-11-24「旱季为啥做一半不做完」：Dry Times 要的 Keg of Thunderbrew Lager 是 Thunderbrew Lager 的奖励，交给
    Grimbooze Thunderbrew，他站在西部荒野 Defias 营地里（80 码内 18 只 15–18 级 Defias），这条规则一直不让去，旱季就卡住。
    用户指令要交的任务（forced）、队伍 ≥4 人、营地里没有比队伍最低等级高的怪时，不算怪营（逐个拉得动）；死亡点 / 路线检查照旧"""
    try:
        mn = _DOM_common_helpers._min_lvl(party) or _DOM_common_helpers.party_level(party)
        n = _DOM_logistics_bags_bank._hostile_density(m.map, pos, 80, max(1, mn - 8))
        # P514：3a62cf5 的「用户指令 + ≥4 人 + 营里没有比队伍高的怪」放行加上数量上限：≥TURNIN_CAMP_FORCED_MAX 只仍算怪营
        # （13:29 北岸 Murloc 营 12 只 17–19 级，5 人拉不住，25 秒团灭，当天第 3 次）
        _p744 = False
        if n >= TURNIN_CAMP_N and forced and n >= _B.TURNIN_CAMP_FORCED_MAX:
            # P744：用户指令 zone_ok 圈内的交付点（Sven's Revenge 的 Mound of loose dirt，80 码内 13 只比队伍高 2–4 级的 Defias）
            # 不再被怪数上限挡死；改成队伍状态门：≥5 人活着、都在队长 60 码内、血 ≥90%、蓝 ≥70%，（_p744_cd 撤退冷却读取已留，途中撤退逻辑尚未实现）
            try:
                _now744 = time.time()
                _in744 = any(_math.dist(pos[:2], k) <= v[0] and v[1] > _now744 for k, v in _B._CAMP_OK.items())
                _cd744 = getattr(party, "_p744_cd", {}).get((round(pos[0] / 20), round(pos[1] / 20)), 0)
                if _in744 and _now744 >= _cd744:
                    _al744 = [x for x in party.members if _alive(x)]
                    _bad744 = []
                    if len(_al744) < 5:
                        _bad744.append(f"只有 {len(_al744)} 人活着")
                    for x in _al744:
                        if _lib.dist(x.pos, m.pos) > 60:
                            _bad744.append(f"{x.name} 离队长 {round(_lib.dist(x.pos, m.pos))} 码")
                        elif (x.st.get("hp_pct") or 100) < 90:
                            _bad744.append(f"{x.name} 血 {x.st.get('hp_pct')}%")
                        else:
                            _pw744 = x.st.get("power") or {}
                            if _pw744.get("type") == "mana" and (_pw744.get("pct") or 100) < 70:
                                _bad744.append(f"{x.name} 蓝 {_pw744.get('pct')}%")
                    if not _bad744:
                        _p744 = True
                        _INF.log_every(m.a, "p744ok", 300,
                                  f"[P744] 用户指令 zone_ok 圈内交付点 80 码内 {n} 只怪，队伍满血满蓝聚齐，放行去交")
                    else:
                        _INF.log_every(m.a, "p744wait", 120, f"[P744] 圈内交付点 {n} 只怪，先不去：{'、'.join(_bad744[:3])}")
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p744err", 300, f"[P744] 怪营放行判断出错：{repr(ex)[:80]}")
        if n >= TURNIN_CAMP_N and not _p744 and not (forced and len(party.members) >= 4 and n < _B.TURNIN_CAMP_FORCED_MAX
                                                      and _DOM_logistics_bags_bank._hostile_density(m.map, pos, 80, mn + 1) == 0):
            return f"目标点 80 码内有 {n} 只敌对怪（怪营）"
        spots = _danger0.death_spots(m.map)
        if any(_lib.dist(pos, d) <= _B.TURNIN_DEATH_R for d in spots):
            return f"目标点 {_B.TURNIN_DEATH_R} 码内有最近的死亡点（怪）"
        # P467：20:11 全队去北岸 Captain Grayson 交任务，路线穿过两个 Defias 营圈，两人死亡；
        # P466 的湖框同理。目标点本身没事，但从这里走过去的路线穿过营地圈 / 湖框也放弃
        # P704：①目的地 >1500 码（飞行 / 炉石 / 地铁过去，路线不经过圈）只查湖框，到近处（≤1500 码）再按步行查营地圈；
        # ②步行只有路线穿圈时，圈外加切线绕行点，绕得开就放行
        _far704 = _lib.dist(m.pos, pos) > P704_WALK_MAX
        # P758：>1500 码但飞行规划已判「走路」时，这趟是步行，照样查营地圈（02:02 1535 码步行去 Old Lion Statue，02:05 队长死）
        _walk758 = _far704 and not forced and _DOM_movement_travel._p758_walking(party, pos)
        if _walk758:
            _far704 = False
            _INF.log_every(m.a, f"p758c:{round(pos[0] / 100)}:{round(pos[1] / 100)}", 600,
                      f"[P758] 交任务 {round(_lib.dist(m.pos, pos))} 码但飞行判走路，_far704 取消，按步行查营地圈")
        _hz = _DOM_common_helpers._route_hazard(m, pos, ignore_camps=forced or _far704)
        if _hz and "营地危险区" in _hz:
            try:
                if _p704_detour_ok(m, pos):
                    _INF.log_every(m.a, f"p704:{round(pos[0])},{round(pos[1])}", 600,
                              f"[P704] 交任务路线穿营地圈但圈外可绕行，放行：{_hz}")
                    _hz = None
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p704err", 300, f"[P704] 绕行判断出错：{repr(ex)[:80]}")
        if _hz:
            return f"{_hz}（怪营）"
        # P633：21:19 全队去 Old Lion Statue (-9253,-3405) 交 A Watchful Eye，路线穿过 21:17 刚记下的 P178 出没点
        # Blackrock Sentry (-9549,-2910)，撞上后 4 人次死。交任务前路线离 30 分钟内的 P178 点 <150 码、或终点 200 码内
        # 有 ≥10 只 10 级以上敌对怪（含物体终点），就放弃。用户指令（forced）照旧放行，只看上面的死亡点 / 营地 / 湖框
        if not forced:
            _w = _DOM_questing_quests._p633_turnin_check(m, party, pos, mn)
            if _w:
                return _w
    except Exception:   # noqa: BLE001
        return None
    return None


def _p597_deaths(qid, secs):
    """P597：deaths.jsonl 里 focus_quest == qid、最近 secs 秒内的死亡人次（出错返回 0）。"""
    try:
        n, now = 0, time.time()
        with open(_B.DEATHS, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 400000))
            lines = f.read().decode("utf-8", "ignore").splitlines()[1:]
        for ln in lines:
            try:
                r = _json.loads(ln)
                if r.get("focus_quest") == qid and now - time.mktime(time.strptime(r["time"], "%Y-%m-%d %H:%M:%S")) <= secs:
                    n += 1
            except Exception:   # noqa: BLE001
                continue
        return n
    except Exception:   # noqa: BLE001
        return 0


def _camp_density_n(m, party, q):
    """P553：q 周围 CAMP_DENSITY_R 码内等级 ≥ 队伍等级 + 1 的敌对怪刷新点数（出错返回 0）。"""
    try:
        return _DOM_logistics_bags_bank._hostile_density(m.map, q, _B.CAMP_DENSITY_R, _DOM_common_helpers.party_level(party) + 1)
    except Exception:   # noqa: BLE001
        return 0


def _avoid_death_trips(m, party, name, pts):
    """P75 第 3 条：A 21:11–21:57 去 Vultros 刷新点的路穿过 Riverpaw 营地 (-10800,1330)，5 死 2 团灭。
    刷新点本身在死亡聚集点 60 码内，或 safer_path 绕行后仍要经过死亡点（danger.death_spots），
    这次就不去这个刷新点，记 bad_spots 30 分钟。路线计算缓存 120 秒，每次最多算 3 个点。"""
    try:
        spots = _danger0.death_spots(m.map)
    except Exception:   # noqa: BLE001
        return pts
    rlv = _DOM_common_helpers.party_level(party) + _B.ROAMER_ABOVE           # P100 第 2 条：路线也不能穿过游荡高级怪的危险半径
    now = time.time()
    bad = party.bad_spots
    cache = party.__dict__.setdefault("_death_trip", {})
    R = _danger0.DEATH_R

    def mark(q, why):
        bad[(round(q[0]), round(q[1]))] = now + 1800
        _INF.log_every(m.a, f"deathtrip{round(q[0])},{round(q[1])}", 600,
                  f"{name} 刷新点 {[round(v) for v in q[:2]]} {why}，30 分钟内不去")

    out = []
    for q in pts:
        if _in_camp_zone(m.map, q):                       # P165：focus 任务选点也要避开 CAMP_ZONES
            mark(q, "在 Riverpaw 营地危险区（CAMP_ZONES）内")
        elif _camp_density_n(m, party, q) >= _CONST.CAMP_DENSITY_N:   # P553：刷怪点周围怪数多也算营，不只看单只怪等级
            _INF.log_every(m.a, f"p553:{round(q[0])},{round(q[1])}", 600,
                      f"[P553] {name} 刷新点 {[round(v) for v in q[:2]]} {_B.CAMP_DENSITY_R} 码内有 "
                      f"{_camp_density_n(m, party, q)} 只比队伍高的怪（≥{_CONST.CAMP_DENSITY_N}，怪营），不选")
            mark(q, f"{_B.CAMP_DENSITY_R} 码内有 ≥{_CONST.CAMP_DENSITY_N} 只比队伍高的怪（怪营）")
        elif any(_lib.dist(q, d) <= 130 for d in spots):       # P165：原 60 码，边缘点总能漏过去（(-10062,631) 离死亡点 60 码刚好卡外）
            mark(q, "在最近的死亡点 130 码内")
        elif any(s[1] > now and _lib.dist(q, s[0]) <= _B.STRONG_SPOT_R
                 for s in getattr(party, "_strong_spots", [])):   # P178：游荡高级怪出没过的位置 30 分钟内也要避开，不只看死亡点
            mark(q, f"在高级/稀有怪最近出没位置 {_B.STRONG_SPOT_R} 码内")
        else:
            out.append(q)
    nav = getattr(_lib, "_nav", None)
    if nav is None:
        return out
    checked = 0

    def _vetted(lst):
        # P134 第 1 条：19:53:29 前 3 个候选都被标「要经过 18 级游荡怪」，第 4 个 [-9732,1016] 没查就成了目的地。
        # 只返回 60 码内的、或 120 秒内查过且路线干净的点；没查过的留到下一 tick（前面查过的已进 bad_spots）
        return [x for x in lst if _lib.dist(m.pos, x) <= 60 or (
            (c := cache.get((round(x[0]), round(x[1])))) and now - c[0] <= 120 and not c[1])]
    for q in sorted(out, key=lambda q: _lib.dist(m.pos, q)):
        if _lib.dist(m.pos, q) <= 60:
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
            thru = bool(path) and any(_lib.dist(p, d) <= R and abs(p[2] - d[2]) < 25
                                      for p in path if _lib.dist(p, q) >= 60 and _lib.dist(p, m.pos) >= 120 for d in spots)
            roam = None
            if path and not thru:
                for p in path:
                    if _lib.dist(p, q) < 60 or _lib.dist(p, m.pos) < 30:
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


def _p840_drown_freeze(m):
    """P840：同一片水域 10 分钟内「溺水」死亡 ≥2 人次（150 码内），当场登记 150 码 / 30 分钟动态圈（DYN_CAMP_ZONES，lv=0 不按等级解除），
    选点 / 行程终点都经 _in_camp_zone 避开。09:42–10:01 Loch Modan 南湖 6 人次溺水才靠人工处理。"""
    try:
        now = time.time()
        recs = []
        with open(_B.DEATHS, encoding="utf-8") as f:
            for ln in f.readlines()[-60:]:
                try:
                    r = _json.loads(ln)
                    t = time.mktime(time.strptime(r["time"], "%Y-%m-%d %H:%M:%S"))
                    p = r.get("pos") or []
                except Exception:   # noqa: BLE001
                    continue
                # P929③：窗口 10 → 60 分钟，「水中被击杀」也算（Wetlands 9 人次里多数是水中被怪打死）
                if 0 <= now - t <= 3600 and len(p) >= 2 and ("溺水" in str(r.get("cause")) or "水中" in str(r.get("cause"))) \
                        and r.get("map", 0) == m.map:
                    recs.append((t, (p[0], p[1])))
        for t0, p0 in recs:
            grp = [r for r in recs if _lib.dist(r[1], p0) <= 150]
            if len(grp) < 2:
                continue
            cx = sum(r[1][0] for r in grp) / len(grp)
            cy = sum(r[1][1] for r in grp) / len(grp)
            # P929③：半径 = 死亡点最远距离 + 30 码（至少 150）；期限 = 最后一次死亡后 60 分钟（无新死亡自然解除，每再死一次续期）
            _rad929 = max(150, max(_lib.dist((cx, cy), r[1]) for r in grp) + 30)
            _until929 = max(r[0] for r in grp) + 3600
            _old929 = next((z for z in _B.DYN_CAMP_ZONES if _lib.dist((cx, cy), (z[0], z[1])) <= 100 and z[3] > now), None)
            if _old929 is not None:
                if len(_old929) <= 6 and _until929 > _old929[3]:       # 只续 P840 / P929 自己登记的圈（6 项）
                    _old929[3] = _until929
                    _old929[2] = max(_old929[2], _rad929)
                continue
            _B.DYN_CAMP_ZONES.append([cx, cy, _rad929, _until929, 0, False])
            _B._camp_hot_cache.clear()
            _lib.log(m.a, f"[P840][P929] 60 分钟内 {len(grp)} 人次在 {[round(cx), round(cy)]} 150 码内溺水 / 水中被击杀，登记半径 {round(_rad929)} "
                     f"的冻结圈到 {time.strftime('%H:%M', time.localtime(_until929))}（60 分钟无新死亡解除），不选圈内目标")
            break
    except Exception as _ex:   # noqa: BLE001
        _INF.log_every(m.a, "p840fz", 600, f"[P840] 溺水冻结圈出错：{repr(_ex)[:100]}")


def _p964_sick_idle(m):
    """P964：自己在复活虚弱期、且身上没有怪（40 码内无攻击者）。此时不主动走向怪 / 协助 / 过去帮忙；被怪盯上走原来的撤退。"""
    try:
        if _DOM_common_helpers.res_sick_left(m) <= 0:
            return False
        return not [a for a in (m.st.get("attacker_details") or []) if isinstance(a, dict) and (a.get("distance") or 99) <= 40]
    except Exception:   # noqa: BLE001
        return False


def _p964_back_pt(m, threats, here_margin):
    """P964：8 个方向每 5 码试到 P964_BACK_MAX，取「落点余量 ≥SICK_STANDOFF_PAD+10」且所需距离最短的点；
    没有就取余量 ≥SICK_STANDOFF_PAD 的最短点；仍没有返回 None。返回 (x, y, 余量, 距离)。落点不在水里、不新进营地圈。"""
    best = {}
    in_camp = _in_camp_zone(m.map, m.pos)
    for k in range(8):
        ang = k * _math.pi / 4
        for r in range(5, _B.P964_BACK_MAX + 1, 5):
            p = (m.pos[0] + _math.cos(ang) * r, m.pos[1] + _math.sin(ang) * r, m.pos[2])
            mg = _margin(p, threats)
            if mg < _B.SICK_STANDOFF_PAD:
                continue
            if (not in_camp and _in_camp_zone(m.map, p)) or _p663_wet_pt(m, p):
                break
            tier = 0 if mg >= _B.SICK_STANDOFF_PAD + 10 else 1
            if tier not in best or r < best[tier][3]:
                best[tier] = (p[0], p[1], mg, r)
            break                                   # 这个方向第一个够用的点就是最短的
    return best.get(0) or best.get(1)


def _p663_wet_pt(m, p):
    """P663：p 在 Lake Everstill 湖框内，且（本地网格从当前位置到 p 没有路，或路线穿到水面以下）就算水里。湖畔镇在框里但路线走岸上，不算。"""
    try:
        if m.map != 0 or not T.in_wet_nogo(m.map, p):
            return False
        if _lib._nav and not (m.st or {}).get("swimming"):
            if not _lib._nav.find_path(m.map, tuple(m.pos[:3]), tuple(p[:3])):
                return True
        return "湖框" in (_DOM_common_helpers._route_hazard(m, p, ignore_camps=True) or "")
    except Exception:   # noqa: BLE001
        return False


def _p663_in_water(m):
    """P663：自己站在湖水里（湖框内正在游泳，或 z 比 LAKE_LAND_Z 低 6 码以上沉在水底）。
    P698（主 agent 13:52 当场修）：原条件 z<LAKE_LAND_Z 把 Lakeshire 灵魂医者 (-9394,-2022) 的地面 z=57-58 当成湖水，
    13:36-13:50 共 7 次把刚复活的人送去几百码外 Blackrock 一带的旧旱点，a4/a5 死在路上。没在游泳时只认 z<54 的水底（12:08 盗贼溺水在 z46）。"""
    if not (m.map == 0 and bool(m.pos) and len(m.pos) > 2 and T.in_wet_nogo(m.map, m.pos)):
        return False
    _land663 = T.wet_land_z(m.map, m.pos) if hasattr(T, "wet_land_z") else T.LAKE_LAND_Z
    return bool((m.st or {}).get("swimming")) or m.pos[2] < _land663 - 6


def _p663_ashore(m, why):
    """P663：走回 breath_guard 记下的最近旱地点（_last_dry，且本身不在水里）。做了事返回 True。"""
    d = getattr(m, "_last_dry", None)
    # P698：_last_dry 没有时间戳，可能是几百码外很久以前的点；超过 60 码不当上岸点
    if not d or _lib.dist(d, m.pos) < 8 or _lib.dist(d, m.pos) > 60 or T.p510_wet_pt(m.map, d[0], d[1], d[2] if len(d) > 2 else 99):
        return False
    _INF.log_every(m.a, "p663_shore", 60, f"[P663] {why}人在湖水里（z={round(m.pos[2])}），先上岸 {[round(d[0]), round(d[1])]}")
    m.a._no_attack_until = time.time() + 15
    _B.goto(m.a, d[0], d[1], d[2] if len(d) > 2 else m.pos[2], tol=4, timeout=30, max_legs=2)
    return True


def _sick_standoff(m, party):
    """复活虚弱的队员（不是队长）：不协助、不开怪，在所有敌对怪警戒圈外跟着队长。返回 True 表示这一 tick 已处理。"""
    if m is party.leader or _DOM_common_helpers.res_sick_left(m) <= 0 or m.st.get("combat"):
        return False                       # 在战斗里交给原来的撤退 / 自保分支
    # 主会话 2026-11-27 10:48：10:35 法师释放灵魂后还被当成「虚弱期」，灵魂去追队长；lib.attacked 对非跑尸的灵魂行程
    # 一律返回 True，10:37–10:47 每 2 秒「赶路时被攻击，停下来战斗」，12 分钟没去灵魂医者复活。只管活着的人
    # P660：01:43:46 / 01:44:10 灵魂医者复活 OK（hp 100%）后 5 秒又死，但这个包装先于 common_tick（唯一刷新 status 的地方）运行，
    # m.st 还停在复活那一刻的 alive，于是「虚弱期跟队长」「赶路时被攻击」空转 11–20 分钟，handle_death 一直到不了。
    # 在读 life 之前自己刷新一次 status（3 秒限频），真死了就返回 False 让 common_tick → handle_death 释放灵魂
    try:
        if time.time() - getattr(m, "_p660_t", 0) >= 3:
            m._p660_t = time.time()
            _old = (m.st.get("life") or {}).get("state", "alive")
            m.status()
            _new = (m.st.get("life") or {}).get("state", "alive")
            if _old == "alive" and _new != "alive":
                _INF.log_every(m.a, "p660", 30, f"[P660] 复活后 status 仍是旧的 alive，刷新后 life={_new} hp={m.st.get('hp_pct')}，"
                                           f"交给 handle_death 释放灵魂 / 复活（原始 life={str(m.st.get('life'))[:80]}）")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p660err", 300, f"[P660] 刷新 status 出错：{repr(ex)[:80]}")
    # P640 重开：08:29–08:33 a5 life=dead hp=0 的 goto 每 2 秒被 lib.attacked 打断（约 30 条/分钟），而这里读的 m.st 仍是 alive hp81。
    # lib.goto 里 a._last_status（刚读的 status）已经是 dead / ghost，却没传回 m.st。以 _last_status 为准：非 alive 就并入 m.st，
    # 返回 False 交给 common_tick → handle_death，不再发 goto
    try:
        _ls = getattr(m.a, "_last_status", None) or {}
        _lst = (_ls.get("life") or {}).get("state", "alive")
        if _lst != "alive" and "pos" in _ls:
            # _last_status 可能是上一段行程留下的旧值（灵魂医者复活后没再走路），先强制读一次新的再判断
            m._p660_t = time.time()
            m.status()
            _fst = (m.st.get("life") or {}).get("state", "alive")
            _INF.log_every(m.a, "p640_life", 30, f"[P640] goto 读到 life={_lst} hp={_ls.get('hp_pct')}，新读 status life={_fst} "
                                            f"hp={m.st.get('hp_pct')}，{'交给 handle_death' if _fst != 'alive' else '两次读数矛盾，以新读为准'}"
                                            f"（attackers={str(_ls.get('attacker_details'))[:120]}）")
            m.a._last_status = m.st            # 清掉旧值，别让 lib.attacked 一直读它
            if _fst != "alive":
                return False
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p640_err2", 300, f"[P640] life 检查出错：{repr(ex)[:100]}")
    if (m.st.get("life") or {}).get("state", "alive") != "alive":
        return False
    lp = party.leader.pos
    if not lp or not m.pos:
        return False
    threats = _threats(m, m.pos, r=80)
    here_margin = _margin(m.pos, threats)
    if here_margin < _B.SICK_STANDOFF_PAD:
        # P964：22:16–22:18 两次只背离怪退固定 20 码，落点余量仍 <8，随后被打死。改成 8 个方向里找「退到余量 ≥PAD+10 所需距离最短」的点
        # （≤P964_BACK_MAX 码）；找不到够用的点、或 120 秒内已退让 ≥2 次仍在圈内，改走到最近灵魂医者 60 码内留守（不追队）。
        # 期限：退让记录 120 秒滚动过期；留守最多 P964_HEAL_HOLD_S 秒，之后放回原逻辑；没有灵魂医者 / 走不到时只记日志，退回旧的 20 码退让
        try:
            _now964 = time.time()
            _rec964 = [t for t in (getattr(m, "_p964_back", None) or []) if _now964 - t < 120]
            m._p964_back = _rec964
            _land964 = None
            if len(_rec964) < 2:
                _land964 = _p964_back_pt(m, threats, here_margin)
            if _land964:
                _rec964.append(_now964)
                _INF.log_every(m.a, "sick_off", 30, f"[虚弱期] 离怪警戒圈只有 {round(here_margin)} 码，退到外围 "
                                               f"{[round(_land964[0]), round(_land964[1])]}（退 {round(_land964[3])} 码，落点余量 {round(_land964[2])}）[P964]")
                m.a._no_attack_until = time.time() + 10
                _B.goto(m.a, _land964[0], _land964[1], m.pos[2], tol=3, timeout=15, max_legs=1)
                return True
            if _DOM_party_regroup._p964_heal_hold(m, party, here_margin, len(_rec964)):
                return True
        except Exception as ex964:   # noqa: BLE001
            _INF.log_every(m.a, "p964err", 300, f"[P964] 虚弱期退让计算出错，沿用旧的退 20 码：{repr(ex964)[:100]}")
        # 站的地方在（或贴着）警戒圈：背离最近的怪退 20 码
        t = min(threats, key=lambda q: _math.dist(m.pos[:2], q[:2]) - q[2])
        vx, vy = m.pos[0] - t[0], m.pos[1] - t[1]
        vn = max((vx * vx + vy * vy) ** 0.5, 1.0)
        tx, ty = m.pos[0] + vx / vn * 20, m.pos[1] + vy / vn * 20
        _INF.log_every(m.a, "sick_off", 30, f"[虚弱期] 离怪警戒圈只有 {round(here_margin)} 码，退到外围 {[round(tx), round(ty)]}")
        m.a._no_attack_until = time.time() + 10
        _B.goto(m.a, tx, ty, m.pos[2], tol=3, timeout=12, max_legs=1)
        return True
    # P663：人已经站在湖水里（湖框内且 z<LAKE_LAND_Z）：先走回最近的旱地点，不再沿队长连线往湖里走
    try:
        if _p663_in_water(m) and _p663_ashore(m, "虚弱期"):
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p663err", 300, f"[P663] 上岸检查出错：{repr(ex)[:100]}")
    d = _lib.dist(m.pos, lp)
    if d > SICK_FOLLOW_FAR:
        # 主会话 2026-11-27 10:58：10:56 法师虚弱期离队长 2672 码（队长飞去暴风城存银行），这里让他步行沿轨迹走过去。
        # 太远不步行跟，交给原来的追队逻辑（飞行 / 炉石 / P591 原地等虚弱退）
        return False
    # P774：08:40:54 / 08:44:54 灵魂医者复活后离队长 526 码仍按 D4 步行追队，穿 Dragonmaw 营 12 分钟死 3 次，而队长 P363 已判「路线不安全，原地等」。
    # SOP A3：复活虚弱、离队长 >300 码 / 队长刚判路线不安全 / 复活点一带 5 分钟内已死 ≥2 次 → 留在复活点不步行追队，最多等 P774_HOLD_MAX 秒（沿用 P693 的 300 秒）
    try:
        if time.time() - getattr(m, "_healer_res_t", 0) < 600 and d > SICK_FOLLOW_MAX:
            _why774 = None
            if d > _B.P774_FAR:
                _why774 = f"离队长 {round(d)} 码 >{_B.P774_FAR}"
            elif m.name in (getattr(party, "_meet363_since", None) or {}):
                _why774 = "队长已判去中点汇合的路线不安全（P363）"
            elif _DOM_common_helpers._recent_deaths_near(m.pos[0], m.pos[1], secs=300, r=300) >= 2:
                _why774 = "这一带 5 分钟内已死 ≥2 次"
            _h774 = getattr(m, "_p774_hold", None)       # (首次开始等的时间, 对应的复活时间)
            _rt774 = getattr(m, "_healer_res_t", 0)
            if _why774 and (not _h774 or _h774[1] != _rt774):
                _h774 = m._p774_hold = (time.time(), _rt774)
            if _why774 and time.time() - _h774[0] < _B.P774_HOLD_MAX:
                if d > 400 and _DOM_common_helpers.res_sick_left(m) > 300:      # 能读炉石 / 飞行就走那条路（_p545_hearth 自带条件）
                    _lp774 = party.leader.st.get("pos") or {}
                    if _lp774 and _DOM_common_helpers._p545_hearth(m, party, _lp774, d):
                        return True
                _DOM_party_regroup._p944_note_hold(m, party)      # P944：登记留守起点，队长侧据此提前起算 P693 并去接
                if _DOM_party_regroup._wait_spot_safe(m, party, "队长来接（P774 留守）", sick=True):   # P989：留守前查脚下刷怪点 / 怪
                    return True
                _INF.log_every(m.a, "p774", 60, f"[P774] 虚弱期{_why774}，留在复活点不步行追队，等队长来接 / 炉石"
                                           f"（已等 {round(time.time() - _h774[0])} 秒，最多 {_B.P774_HOLD_MAX}）")
                time.sleep(2)
                return True
            # P835：300 秒是上限不是放行。00:46:31 等满后虚弱还剩 >5 分钟、离队长 423 码仍步行追队，穿 P591/P441 拦的怪区，00:46:52 再死。
            # 等满后若虚弱剩余 >300 秒且离队长 >P774_FAR：继续留在复活点（先试炉石/飞行），到虚弱剩 ≤300 秒或队长走近 ≤P774_FAR 再放行
            # P931：06:25:57 复活后 06:31:54 虚弱剩 ≤300 秒被放行追队，离医者 500 码围死。放行条件改为虚弱结束（res_sick_left 到 0 自动解除），
            # 队长走近到 ≤P774_FAR 码也放行（_why774 为空）
            if _why774 and d > _B.P774_FAR and _DOM_common_helpers.res_sick_left(m) > 0:
                if d > 400:
                    _lp835 = party.leader.st.get("pos") or {}
                    if _lp835 and _DOM_common_helpers._p545_hearth(m, party, _lp835, d):
                        return True
                _DOM_party_regroup._p944_note_hold(m, party)      # P944：P835 续留也算留守
                if _DOM_party_regroup._wait_spot_safe(m, party, "队长来接（P835 留守）", sick=True):   # P989：留守前查脚下刷怪点 / 怪
                    return True
                _INF.log_every(m.a, "p835", 60, f"[P835] 虚弱期原地等 {_B.P774_HOLD_MAX} 秒已满但虚弱还剩 {round(_DOM_common_helpers.res_sick_left(m))} 秒、"
                                           f"离队长 {round(d)} 码，继续留在复活点，不步行追队")
                time.sleep(2)
                return True
            if _why774:
                _INF.log_every(m.a, "p774exp", 120, f"[P774] 虚弱期原地等 {_B.P774_HOLD_MAX} 秒已满，按原逻辑追队")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p774err", 300, f"[P774] 原地等检查出错：{repr(ex)[:100]}")
    # P838：01:28:45 复活后跟队长翻上 z333 山脊（离队长 164 码），01:31:32 被 2 只低级怪打死。队长在比自己高 P838_RIDGE_DZ 码以上的山脊时，
    # 虚弱期不爬上去，留在原地（警戒圈外）等队长下来 / 虚弱结束；虚弱剩余秒数就是上限（≤10 分钟）
    try:
        if d > SICK_FOLLOW_MAX and len(lp) > 2 and len(m.pos) > 2 and (lp[2] - m.pos[2]) >= _B.P838_RIDGE_DZ:
            _INF.log_every(m.a, "p838", 60, f"[P838] 虚弱期队长在山脊上（高出自己 {round(lp[2] - m.pos[2])}，离队长 {round(d)} 码），"
                                       f"不爬上去跟，留在原地等队长下来（虚弱还剩 {round(_DOM_common_helpers.res_sick_left(m))} 秒）")
            time.sleep(2)
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p838err", 300, f"[P838] 山脊检查出错：{repr(ex)[:100]}")
    if d > SICK_FOLLOW_MAX:
        # 往队长方向找最靠近队长、又在所有警戒圈外的点（每 10 码试一个）
        best = None
        steps = int((d - SICK_FOLLOW_NEAR) // 10)
        for i in range(steps, 0, -1):
            f = i * 10 / d
            p = (m.pos[0] + (lp[0] - m.pos[0]) * f, m.pos[1] + (lp[1] - m.pos[1]) * f, m.pos[2])
            if _margin(p, _threats(m, p, r=60)) >= _B.SICK_STANDOFF_PAD + P964_FOLLOW_EXTRA:   # P964：跟随落点也要离圈 ≥PAD+22（≈30 码）
                # P780：09:39 Linyeshtwo 虚弱期跟随落点 (-3438,-2350) 在冻结圈内被杀。落点在营地 / 冻结圈内就换更靠近自己的点；
                # 人自己已在圈内时不限（让他能走出来）
                try:
                    if _in_camp_zone(m.map, p) and not _in_camp_zone(m.map, m.pos):
                        _INF.log_every(m.a, "p780sick", 60, f"[P780] 虚弱期跟随落点 {[round(p[0]), round(p[1])]} 在冻结圈 / 营地圈内，换更靠近自己的点")
                        continue
                except Exception:   # noqa: BLE001
                    pass
                # P663：站定点在湖框内且路线穿水（a5 07:34 走到 [-9310,-2054] 溺水），换下一个更近自己的点
                if _p663_wet_pt(m, p):
                    _INF.log_every(m.a, "p663", 60, f"[P663] 站定点 {[round(p[0]), round(p[1])]} 在水里，换更靠近自己的点")
                    continue
                best = p
                break
        if best and _lib.dist(best, m.pos) > 8:
            # P640：22:20–22:30 a5 复活虚弱跟队长，goto 每 2 秒被 lib.attacked 打断（「赶路时被攻击」约 247 条），
            # 位置不动、也没有战斗记录，空循环 10 分钟。同一跟随 30 秒内 goto 一直失败且位移 <20 码：记 attacker / 状态，
            # 站定 60 秒不发 goto；离队长 >400 码且虚弱还剩 >300 秒走 P545 炉石路径
            try:
                _now = time.time()
                if _now < getattr(m.a, "_p640_hold", 0):
                    _INF.log_every(m.a, "p640_hold", 30, f"[P640] 跟随队长连续被打断且没位移，站定等 {round(m.a._p640_hold - _now)} 秒")
                    time.sleep(2)
                    return True
                _rec = getattr(m.a, "_p640_rec", None)
                if _rec and _now - _rec[0] >= 30 and _lib.dist(m.pos, _rec[1]) < 20 and _rec[2]:
                    _st = m.a._last_status or {}
                    _lib.log(m.a, f"[P640] 跟随队长 {round(_now - _rec[0])} 秒位移 {round(_lib.dist(m.pos, _rec[1]))} 码、goto 一直被打断："
                             f"combat={_st.get('combat')} life={(_st.get('life') or {}).get('state')} hp={_st.get('hp_pct')} "
                             f"attackers={str(_st.get('attacker_details'))[:200]} 离队长 {round(d)} 码，站定 60 秒")
                    m.a._p640_hold = _now + 60
                    m.a._p640_rec = None
                    if d > 400 and _DOM_common_helpers.res_sick_left(m) > 300:
                        _lp = party.leader.st.get("pos") or {}
                        if _lp and _DOM_common_helpers._p545_hearth(m, party, _lp, d, force=True):
                            return True
                    return True
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p640_err", 300, f"[P640] 检查出错：{repr(ex)[:100]}")
            _INF.log_every(m.a, "sick_follow", 60, f"[虚弱期] 在警戒圈外跟着队长（离队长 {round(d)} 码，"
                                              f"走到 {[round(best[0]), round(best[1])]}）")
            m.a._no_attack_until = time.time() + 15
            # P741：飞行中的等落地逻辑在 lib._server_goto 开头（status.flying），这里的 goto 自动受益
            _r = _B.goto(m.a, best[0], best[1], best[2], tol=4, timeout=30, max_legs=2)
            try:
                _rec = getattr(m.a, "_p640_rec", None)
                if _r or not _rec or _lib.dist(m.pos, _rec[1]) >= 20:
                    m.a._p640_rec = (time.time(), m.pos, not _r)     # 重新计时
                else:
                    m.a._p640_rec = (_rec[0], _rec[1], _rec[2] and not _r)
            except Exception:   # noqa: BLE001
                pass
            return True
    _dtxt968 = f"离队长 {round(d)} 码" if party.leader.map == m.map else f"队长在 map {party.leader.map}，本人在 map {m.map}"     # P968：跨图不写假距离
    _INF.log_every(m.a, "sick_watch", 90, f"[虚弱期] 虚弱还剩 {round(_DOM_common_helpers.res_sick_left(m))} 秒，在外围看着（{_dtxt968}），不进战斗区")
    time.sleep(2)
    return True


def _p638_camp_retreat(m, party):
    """P638：队长所在营地圈 30 分钟 ≥2 人次死亡（与 P600 同一 _camp_hot / 阈值）：每个 tick 判一次，发一次全队撤令
    （45 秒免打断），并把这个圈 250 码内的刷怪点 6 小时放进冷却（_sparse / spots 的选点过滤读 party._p638_cool）。
    原来 [P600]「走撤退」只是不协助，没人发令，队长继续分配控制，直到 P508（血 <50%）才撤。做了事返回 True。"""
    if m is not party.leader or m.map != 0 or not _alive(m):
        return False
    now = time.time()
    if now < getattr(party, "_p638_next", 0):
        return False
    q = (m.pos[0], m.pos[1])
    n = _camp_hot(0, q)
    if n < 2:
        # P638：队长在圈外、队员已在热圈内打（过去只看队长位置，队员在圈内连死也不发令）：取第一个在热圈内的活着的队员位置
        try:
            for _x in party.members:
                if _x is not m and _alive(_x) and _x.map == 0:
                    _q = (_x.pos[0], _x.pos[1])
                    _n = _camp_hot(0, _q)
                    if _n >= 2:
                        q, n = _q, _n
                        _INF.log_every(m.a, "p638mate", 120, f"[P638] 队长在圈外，队员 {getattr(_x, "name", "?")} 在热圈内（{_n} 人次），按队员位置判撤")
                        break
        except Exception as _ex:   # noqa: BLE001
            _INF.log_every(m.a, "p638mateerr", 600, f"[P638] 队员位置判断出错：{repr(_ex)[:100]}")
    if n < 2:
        return False
    zone = next(((c, r) for c, r in list(_B.CAMP_ZONES) + _p649_zones() if _lib.dist(q, c) <= r), None)    # P649：含动态圈
    if zone is None:
        return False
    party._p638_next = now + 120
    if _p967_entrance_only(m, party, "P638 营地圈全队撤"):      # P967：冲入口中不发全队撤，撤退点 = 入口
        return False
    cool = [c for c in party.__dict__.get("_p638_cool", []) if c[2] > now and _lib.dist(c[:2], zone[0]) > 30]
    cool.append((zone[0][0], zone[0][1], now + 6 * 3600, 250))
    party._p638_cool = cool
    _INF.log_every(m.a, "p638", 60, f"[P638] 营地圈 {[round(zone[0][0]), round(zone[0][1])]} 30 分钟内已死 {n} 人次，全队撤，"
                               f"停止战斗分工，这个圈 250 码内的刷怪点 6 小时不选")
    for _x in party.members:
        if _alive(_x):
            _x.a._no_attack_until = now + 45
    mob = zone[0] if _lib.dist(q, zone[0]) > 5 else (q[0] + 1, q[1])
    _DOM_common_helpers._retreat_from(m, party, mob, f"营地圈 30 分钟内已死 {n} 人次", d=100)
    rt = getattr(party, "_retreat", None)
    if rt:
        party._retreat = (max(rt[0], now + 45),) + tuple(rt[1:])
    for _x in party.members:
        if _alive(_x):
            _x.a._no_attack_until = max(getattr(_x.a, "_no_attack_until", 0), now + 45)
    return True


def _p649_scan(m, party):
    """P649：deaths.jsonl 里 150 秒内 ≥3 人次且都在 300 码内（且不在任何现有圈内）→ 登记动态圈：圆心取死亡点质心，
    半径 max(200, 最远死亡点距离 +50)，6 小时到期；队伍最低等级 ≥ 圈内最高怪等级 +2 时失效。
    新事件（最后一次死亡 5 分钟内）登记时，队长发一次全队撤（和 P638 同一出口 _retreat_from，撤退点过 P639）。
    每 20 秒扫一次；重启后会从 6 小时内的记录重建（旧事件不再发撤退令）。"""
    now = time.time()
    if now < getattr(party, "_p649_next", 0):
        return False
    party._p649_next = now + 20
    with open(_B.DEATHS, encoding="utf-8") as f:
        lines = f.readlines()[-300:]
    recs = []
    for ln in lines:
        try:
            r = _json.loads(ln)
            t = time.mktime(time.strptime(r["time"], "%Y-%m-%d %H:%M:%S"))
            p = r.get("pos") or []
            if now - t <= 6 * 3600 and len(p) >= 2 and r.get("map", 0) == 0:
                recs.append((t, (p[0], p[1]), r.get("attackers") or [], r.get("name") or ""))
        except Exception:   # noqa: BLE001
            continue
    # 队伍最低等级 ≥ 圈内最高怪等级 +2：标记解除（z[5]）
    _plv = min([x.level for x in party.members if x.level] or [m.level or 1])
    for z in _B.DYN_CAMP_ZONES:
        if len(z) > 5 and z[4] and _plv >= z[4] + 2 and not z[5]:
            z[5] = True
            _INF.log_every(m.a, "p649rel", 300, f"[P649] 队伍最低 {_plv} 级 ≥ 圈内最高怪 {z[4]} 级 +2，动态圈 {[round(z[0]), round(z[1])]} 解除")
    recs.sort()
    fired = False
    for i, (t0, p0, _a, _n) in enumerate(recs):
        grp = [r for r in recs if abs(r[0] - t0) <= 150 and _lib.dist(r[1], p0) <= 300]
        # P723：18:40–18:43 同一人（Linyeshfive）连死 3 次被登记成动态营地圈。按死者去重，≥3 个不同的人才算
        if len({r[3] for r in grp}) < 3:
            continue
        # 组内任意两点都要在 300 码内
        if any(_lib.dist(a[1], b[1]) > 300 for a in grp for b in grp):
            continue
        cx = sum(r[1][0] for r in grp) / len(grp)
        cy = sum(r[1][1] for r in grp) / len(grp)
        if any(_lib.dist((cx, cy), (z[0], z[1])) <= 100 for z in _B.DYN_CAMP_ZONES):
            continue
        if any(_lib.dist((cx, cy), c) <= r for c, r in _B.CAMP_ZONES):
            continue                                    # 已有静态圈盖住的，不重复登记
        rad = max(200, max(_lib.dist((cx, cy), r[1]) for r in grp) + 50)
        last = max(r[0] for r in grp)
        lv = 0
        for r in grp:
            for nm in r[2]:
                try:
                    lv = max(lv, int(_B._MOB_LV.get(nm) or 0))
                except Exception:   # noqa: BLE001
                    pass
        _B.DYN_CAMP_ZONES.append([cx, cy, rad, last + 6 * 3600, lv, False])
        _B._camp_hot_cache.clear()
        fresh = now - last <= 300
        _INF.log_every(m.a, f"p649reg{round(cx)}", 60, f"[P649] 登记动态营地圈 {[round(cx), round(cy)]} 半径 {round(rad)}：{len(grp)} 人次 / 150 秒内死亡，"
                                                f"怪最高 {lv} 级，6 小时有效{'，发全队撤' if fresh else '（旧事件，只登记）'}")
        if fresh and m is party.leader and _alive(m):
            cool = [c for c in party.__dict__.get("_p638_cool", []) if c[2] > now and _lib.dist(c[:2], (cx, cy)) > 30]
            cool.append((cx, cy, now + 6 * 3600, 250))
            party._p638_cool = cool
            for _x in party.members:
                if _alive(_x):
                    _x.a._no_attack_until = now + 45
            mob = (cx, cy) if _lib.dist(m.pos, (cx, cy)) > 5 else (m.pos[0] + 1, m.pos[1])
            _DOM_common_helpers._retreat_from(m, party, mob, "动态营地圈 150 秒内连死 3 人次", d=100)
            rt = getattr(party, "_retreat", None)
            if rt:
                party._retreat = (max(rt[0], now + 45),) + tuple(rt[1:])
            fired = True
    return fired


def _p905_arm(party, pos, n, a=None):
    """P905：P441 绕行点 45 码内 ≥P905_MIN_N 只敌对怪且赶路战力判打不过：登记怪群点，期限同 P178 出没点（STRONG_SPOT_S，30 分钟），
    队长下一个 tick 发一次撤退。队伍最低 ≥P905_LV_OFF 级不登记；出错只记日志。"""
    try:
        if party is None or n < _B.P905_MIN_N:
            return
        lv = [x.level for x in party.members if x.level]
        if lv and min(lv) >= _B.P905_LV_OFF:
            return
        now = time.time()
        old = getattr(party, "_p905", None)
        if old and old["until"] > now and _lib.dist((old["x"], old["y"]), pos) <= 60:
            old["until"] = now + _B.STRONG_SPOT_S      # 同一怪群点：只续期，不再发撤退
            return
        party._p905 = {"x": pos[0], "y": pos[1], "n": n, "t": now, "until": now + _B.STRONG_SPOT_S, "retreated": False}
        _lib.log(a or party.leader.a, f"[P905] 怪群点 ({round(pos[0])},{round(pos[1])}) {n} 只，全队打不过：队长撤到 {P905_RETREAT_D} 码外，"
                                 f"{round(_B.STRONG_SPOT_S / 60)} 分钟内此点 {_CONST.P905_MOB_R} 码内不顺手打 / 不强制攻击")
    except Exception as ex:   # noqa: BLE001
        _lib.log(party.leader.a, f"[P905] 登记出错：{repr(ex)[:100]}")


def _p967_entrance_only(m, party, why):
    """P967：冲入口有效期内（_dng_dash）且自己在冲刺范围：队长撤退触发（P905 / P638）只把 party._retreat 写成入口，
    返回 True 让调用方不再发撤退令、不设 _no_attack_until、不改队长目标。没有任何封锁，不推迟进本；120 秒冲入口到期自动恢复。"""
    try:
        ep = _DOM_questing_quests._p960_dash_ep(party)
        if not ep or m.map != 0 or _lib.dist(m.pos, ep) > _B.P960_DASH_FAR:
            return False
        # P969 A：只有本人存活、没虚弱、离入口 ≤350（P960_START_R+100）才把入口写成撤退点；否则走原 P905 / P638 逻辑（撤到怪群点外）
        if not _alive(m) or _DOM_common_helpers.res_sick_left(m) > 0 or getattr(m, "_post_res", False) or _lib.dist(m.pos, ep) > 350:      # 250（起跑半径）+100
            _INF.log_every(m.a, "p969a", 60, f"[P969] 冲入口中但 {m.name} 离入口 {round(_lib.dist(m.pos, ep))} 码 / 已死 / 虚弱，不写入口撤退点，走原撤退逻辑")
            return False
        now = time.time()
        party._retreat = (now + 45, ep[0], ep[1], ep[2], "P967 冲入口")
        _INF.log_every(m.a, "p967ent", 30, f"[P967] 冲入口中，{why}只记撤退点 = 入口 {[round(ep[0]), round(ep[1])]}，不改队长目标（离入口 {round(_lib.dist(m.pos, ep))} 码）")
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p967err2", 300, f"[P967] 入口撤退点判断出错：{repr(ex)[:80]}")
        return False


def _p905_retreat(m, party):
    """P905：队长在怪群点 P905_SELF_R+50 码内、还没撤过：发一次全队撤（_retreat_from 撤退点走 P639 过滤），45 秒免打断。做了返回 True。"""
    z = getattr(party, "_p905", None)
    if not z or z["retreated"] or m is not party.leader or not _alive(m) or m.map != 0:
        return False
    now = time.time()
    if z["until"] <= now or now - z["t"] > 120:
        z["retreated"] = True        # 过期 / 120 秒内没轮到队长（在战斗等）就不再补发
        return False
    if m.st.get("combat") and now - z["t"] < 10:
        return False
    z["retreated"] = True
    if _p967_entrance_only(m, party, "P905 怪群点撤退"):      # P967：冲入口中只记撤退点 = 入口，不改队长目标
        return False
    if _lib.dist(m.pos, (z["x"], z["y"])) > _B.P905_SELF_R + 50:
        return False
    for _x in party.members:
        if _alive(_x):
            _x.a._no_attack_until = max(getattr(_x.a, "_no_attack_until", 0), now + 45)
    mob = (z["x"], z["y"]) if _lib.dist(m.pos, (z["x"], z["y"])) > 5 else (m.pos[0] + 1, m.pos[1])
    _lib.log(m.a, f"[P905] 队长发撤退：离怪群点 ({round(z['x'])},{round(z['y'])}) {P905_RETREAT_D} 码外")
    _DOM_common_helpers._retreat_from(m, party, mob, f"怪群 {z['n']} 只刚判打不过", d=P905_RETREAT_D)
    return True


def _p905_death_arm(m, party):
    """P905 复查：03:19 同一怪群点 4 人死而 [P905] 0 命中——旧版只在 P441 赶路拦截那一刻登记且 30 分钟过期。
    改成也按死亡记录登记：60 分钟内 150 码内死 ≥3 人次（水中不计）→ 登记 / 续期怪群点，期限 = 现在 + 30 分钟；条件每 tick 复查，
    最后一次死亡满 60 分钟后不再满足就自然过期（解除条件）。队伍最低 ≥P905_LV_OFF 级不登记。每 15 秒查一次。"""
    now = time.time()
    if now - getattr(party, "_p905_dchk", 0) < 15:
        return
    party._p905_dchk = now
    lv = [x.level for x in party.members if x.level]
    if (lv and min(lv) >= _B.P905_LV_OFF) or m.map != 0:
        return
    pts = _DOM_common_helpers._recent_death_pts(P905_DEATH_WIN)
    for p in reversed(pts[-12:]):      # 最近的死亡点优先
        n = _DOM_common_helpers._recent_deaths_near(p[0], p[1], P905_DEATH_WIN, P905_DEATH_R, skip_water=True)
        if n < P905_DEATH_N:
            continue
        old = getattr(party, "_p905", None)
        if old and old["until"] > now and _lib.dist((old["x"], old["y"]), p) <= P905_DEATH_R:
            old["until"] = max(old["until"], now + _B.STRONG_SPOT_S)      # 同一点：只续期
            old["n"] = max(old["n"], n)
        else:
            party._p905 = {"x": p[0], "y": p[1], "n": n, "t": now, "until": now + _B.STRONG_SPOT_S, "retreated": False}
            _lib.log(m.a, f"[P905] 死亡登记怪群点 ({round(p[0])},{round(p[1])})：{round(P905_DEATH_WIN / 60)} 分钟内 {P905_DEATH_R} 码内死 {n} 人次，"
                     f"队长撤到 {P905_RETREAT_D} 码外，此点 {_CONST.P905_MOB_R} 码内不顺手打 / 不强制攻击（{round(_B.STRONG_SPOT_S / 60)} 分钟，死亡再出现则续）")
        return


def _p928_death_zone(m, party):
    """P928：deaths.jsonl 里 60 分钟内（map 0、水中不计）任一死亡点 212 码内 ≥3 人次 → 登记 / 续期一个 DYN_CAMP_ZONES 圈
    [cx, cy, r, until, lv, released, "p928", last_death_t]。解除：90 分钟内无新增死亡（自然到期）、或队伍平均等级 ≥ 区内怪最高等级 −2；
    圈心落在有效 zone_ok 用户指令圈内时只提醒不登记。圈内全被封导致无处可去时，下游 _in_camp_zone 调用方各自有降级，这里不另拦。"""
    now = time.time()
    if now - getattr(party, "_p928_t", 0) < 20 or m.map != 0:
        return
    party._p928_t = now
    recs = []
    with open(_B.DEATHS, encoding="utf-8") as f:
        for ln in f.readlines()[-250:]:
            try:
                r = _json.loads(ln)
                t = time.mktime(time.strptime(r["time"], "%Y-%m-%d %H:%M:%S"))
                p = r.get("pos") or []
            except Exception:   # noqa: BLE001
                continue
            if 0 <= now - t <= P928_WIN and len(p) >= 2 and r.get("map", 0) == 0 \
                    and "溺水" not in str(r.get("cause")) and "水中" not in str(r.get("cause")):
                recs.append((t, (p[0], p[1]), r.get("attackers") or []))
    lvs = [x.level for x in party.members if x.level]
    avg = sum(lvs) / len(lvs) if lvs else 0
    for z in _B.DYN_CAMP_ZONES:      # 解除：队伍平均等级够了
        if len(z) > 7 and z[6] == "p928" and z[4] and not z[5] and avg >= z[4] - P928_LV_OFF:
            z[5] = True
            _B._camp_hot_cache.clear()
            _lib.log(m.a, f"[P928] 队伍平均 {avg:.1f} 级 ≥ 区内怪最高 {z[4]} 级 −{P928_LV_OFF}，危险区 {[round(z[0]), round(z[1])]} 解除")
    done = []
    for t0, p0, _a in sorted(recs, reverse=True):
        grp = [r for r in recs if _lib.dist(r[1], p0) <= P928_R]
        if len(grp) < P928_N:
            continue
        cx = sum(r[1][0] for r in grp) / len(grp)
        cy = sum(r[1][1] for r in grp) / len(grp)
        if any(_lib.dist((cx, cy), d) <= P928_R for d in done):
            continue
        done.append((cx, cy))
        last = max(r[0] for r in grp)
        lv = 0
        for r in grp:
            for nm in r[2]:
                try:
                    lv = max(lv, int(_B._MOB_LV.get(nm) or 0))
                except Exception:   # noqa: BLE001
                    pass
        rad = min(300, max(200, max(_lib.dist((cx, cy), r[1]) for r in grp) + 50))
        old = next((z for z in _B.DYN_CAMP_ZONES if len(z) > 7 and z[6] == "p928" and _lib.dist((cx, cy), (z[0], z[1])) <= 150), None)
        if old is not None:
            fresh = sum(1 for r in grp if r[0] > old[7])
            if fresh and not old[5]:
                old[3] = min(old[3] + P928_EXT * fresh, now + P928_CAP)
                old[7] = last
                old[4] = max(old[4], lv)
                _lib.log(m.a, f"[P928] 区域 ({round(old[0])},{round(old[1])}) 又死 {fresh} 人次（60 分钟共 {len(grp)}），封锁延到 {time.strftime('%H:%M', time.localtime(old[3]))}")
            continue
        if avg and lv and avg >= lv - P928_LV_OFF:
            continue                                  # 队伍等级已够，不登记
        if _p901_order_camp((cx, cy)):
            _INF.log_every(m.a, "p928ord", 600, f"[P928] 区域 ({round(cx)},{round(cy)}) 60 分钟死 {len(grp)} 人次，但在用户指令圈内：只提醒不封锁")
            continue
        until = now + P928_S
        _B.DYN_CAMP_ZONES.append([cx, cy, rad, until, lv, False, "p928", last])
        _B._camp_hot_cache.clear()
        _lib.log(m.a, f"[P928] 区域 ({round(cx)},{round(cy)}) 60 分钟死 {len(grp)} 人次，封锁到 {time.strftime('%H:%M', time.localtime(until))}"
                 f"（半径 {round(rad)}，怪最高 {lv} 级；90 分钟无新死亡或队伍平均 ≥{lv - P928_LV_OFF if lv else '—'} 级解除）")


def _lt_ghosts(m, party):  # leader_tick 第 5 段（语句 21–22），返回 True = 接管本 tick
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
                _INF.log_every(m.a, f"resclear:{rc[0]}", 30, f"{rc[2]} 尸体旁有 {tgt['name']}，队长先清掉好让牧师复活")
                party._res_clear = None
                return _DOM_common_helpers._took(_DOM_questing_quests.hunt(m, party, tgt))
            party._res_clear = None
        # P120：灵魂计时按人算（f._ghost_since，_handle_death 释放灵魂时开始），只看最近死的那个人。
        # 16:25:05 牧师刚死，共用计时从 15:46 潜行者死亡算起，4 秒后就判「跑尸超过 8 分钟」，队长一个人出发被围死
        now = time.time()
        newest = min(now - (getattr(f, "_ghost_since", None) or now) for f in ghosts)
        party._ghost_since = now - newest
        if newest < 480:
            if _DOM_party_regroup._wait_spot_safe(m, party, '/'.join(f.name for f in ghosts)):          # P130 第 1 条
                return True
            _INF.log_every(m.a, "ghostwait", 120, f"{'/'.join(f.name for f in ghosts)} 在跑尸，队长原地等他复活再行动")
            _DOM_party_regroup.idle_window(party, 60, "等队友跑尸复活")
            _DOM_party_regroup.idle_chores(m, party)
            time.sleep(2)
            return True
        # P120 第 2、3 条：治疗是灵魂 / 尸体，或者活着的只剩队长一个：不算「继续行动」，原地回血等着，
        # 最多再等到最近死的人满 20 分钟（P115 之后跑尸一般 <7 分钟）
        alone = not any((f.st.get("life") or {}).get("state") == "alive" for f in party.followers)
        healer_dead = any(f.cls in T.HEALERS for f in ghosts)
        if (alone or healer_dead) and newest < 1200:
            if escape_stranded(m, party, 1800):     # P140 第 2 条：队长自己困在下不去的卡点，干等没用
                return True
            _INF.log_every(m.a, "ghostwait_hold", 300,
                      f"{'/'.join(f.name for f in ghosts)} 跑尸 {round(newest / 60)} 分钟，"
                      f"{'治疗不在' if healer_dead else '只剩队长活着'}，队长不发起行程，原地回血等着")
            if not m.st.get("combat"):
                m.rest(95, 80)
            time.sleep(3)
            return True
        _INF.log_every(m.a, "ghostwait_to", 600, f"{'/'.join(f.name for f in ghosts)} 跑尸超过 8 分钟，队长继续行动")
    else:
        party._ghost_since = None
    return False


def _lt_sick(m, party):  # leader_tick 第 8 段（语句 28–34），返回 True = 接管本 tick
    # P84 第 2 条：有人在灵魂医者处复活、带着复活虚弱（全属性 −75%）：队长原地等光环结束，不开怪、不发起行程
    sick = [(x, _DOM_common_helpers.res_sick_left(x)) for x in party.members]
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
        _INF.log_every(m.a, "ressick_go", 60, f"[虚弱期] {'、'.join(sorted(_sick_set))} 复活虚弱，在警戒圈外跟着看，其他人照常做事")
        sick = []
    if sick:
        x, s = max(sick, key=lambda t: t[1])
        _INF.log_every(m.a, "ressick", 60, f"{x.name} 复活虚弱还剩 {round(s)} 秒，先不开怪"
                                      + ("（战士和圣骑士都虚弱，回城办事）" if _tanks_down else ""))
        if _sick_town_trip(m, party, s, far=_tanks_down):
            return _DOM_common_helpers._took(_DOM_logistics_bags_bank.group_cleanup(m, party))      # 虚弱期也照常走「清包」那一套（这一段在 cleanup 分支前面，直接调）
        _sick_craft(m, party)                  # 用户 2026-11-20：虚弱期用材料练生活技能
        time.sleep(3)
        return True
    return False


def _alive(x):
    return (x.st.get("life") or {}).get("state", "alive") == "alive"


def _ft_rest(m, party):
    """拆成 7 段（_ft_rest_setup, _ft_rest_target, _ft_rest_watch, _ft_rest_combat_wait, _ft_rest_leader_dead, _ft_rest_regroup, _ft_rest_follow），按顺序跑；本 tick 的共用变量在 m._ftc。"""
    if _DOM_logistics_bags_bank._ft_rest_setup(m, party):
        return True
    if _DOM_combat_hunting._ft_rest_target(m, party):
        return True
    if _DOM_combat_hunting._ft_rest_watch(m, party):
        return True
    if _DOM_combat_hunting._ft_rest_combat_wait(m, party):
        return True
    if _DOM_party_regroup._ft_rest_leader_dead(m, party):
        return True
    if _DOM_party_regroup._ft_rest_regroup(m, party):
        return True
    if _DOM_party_regroup._ft_rest_follow(m, party):
        return True
    return False


def _pick_healer(mem, map_id, p):
    """P115 第 2 条：15:50 潜行者灵魂在尸体旁选了 949 码外的 Elwynn 灵魂医者 (-9341,165)，
    刚出来的哨兵岭灵魂医者 958 码，几乎一样远而且是刚走通的路；去 Elwynn 那条走不通，来回跑 28 分钟。
    灵魂在某个灵魂医者 60 码内就用它；否则距离相近（差 ≤150 码）时选灵魂出现的那个墓地。"""
    c = [h for h in _B._SH if h["map"] == map_id]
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
                out.append((pp[0], pp[1], _DOM_combat_hunting._aggro_r(e.get("level"), my)))
    except Exception:   # noqa: BLE001
        pass
    if use_db:
        try:
            mp = (mem.st or {}).get("map", 0)
            for s in _danger0.spawns_near(mp, center, min(r, 75)):
                if not any(_math.dist(s[:2], q[:2]) < 12 for q in out):
                    out.append((s[0], s[1], _DOM_combat_hunting._aggro_r(s[3], my)))
        except Exception:   # noqa: BLE001
            pass
    return out


def _margin(p, threats):
    """p 离最近一个警戒圈边缘还有多少码（负数 = 在某只怪的警戒范围里）。"""
    return min((_math.dist(p[:2], t[:2]) - t[2] for t in threats), default=99.0)


def _handle_death(self):
    """P346：死亡 / 灵魂处理的外壳。只有这里面的 goto 允许灵魂状态继续走（lib.attacked 看 a._ghost_walk），
    14:46 三人死后，死前已经开始的「去训练师」goto 在灵魂状态下继续走了 22 分钟（nav 一直走不通），handle_death 进不来。"""
    self.a._ghost_walk = True
    try:
        return _handle_death_impl(self)
    finally:
        self.a._ghost_walk = False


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
            _INF.log_every(self.a, "bagitems_timeout", 300,
                      f"[背包] inventory 读超时，重读第 1 次仍超时，按槽位充足处理：{repr(ex2)[:60]}")
            _timeout = True
    if isinstance(inv, dict) and isinstance(inv.get("items"), list):
        return inv
    out = {"items": [], "slots_free": 16 if _timeout else 0, "_invalid": True}
    last = _B._MONEY.get(self.a.n)
    if isinstance(last, int):
        out["money"] = last
    return out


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
        _lib.log(self.a, "cook error:", repr(ex)[:80])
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


def _p704_detour_ok(m, dest):
    """P704：m.pos → dest 的路线穿营地圈时，在每个被穿的圈外 r+60 码切线侧取一个绕行点，
    src→绕行点→dest 的折线不进任何圈（起点所在圈除外）、也不进湖框，就算绕得开。
    shortcut: 折线按直线采样，不查网格可走性；绕行点落在不可走处时队伍走的是实际网格路线，到近处会再查一次。"""
    src = tuple(m.pos[:2])
    dst = tuple(dest[:2])
    own = {i for i, (c, r) in enumerate(_B.CAMP_ZONES) if _lib.dist(src, c) <= r + 30}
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
            for i, (c, r) in enumerate(_B.CAMP_ZONES):
                if i not in own and c not in _B.CAMP_ROUTE_OK and _lib.dist(q, c) <= r + 30:
                    return True
        return False

    hit = [(c, r) for i, (c, r) in enumerate(_B.CAMP_ZONES)
           if i not in own and c not in _B.CAMP_ROUTE_OK and _math.dist(
               c, _B._closest_on_seg(src, dst, c)) <= r + 30]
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


def _junk_ids_keep_reserved(self, keep_ids=()):
    import items as I
    _mo = _DOM_logistics_bags_bank.mail_out_ids(self.name)                    # 2026-11-25：要寄给 Linainverse 的物品清包不卖
    out = [i for i in _actions.Member._raw_junk_ids(self, keep_ids) if not I.reserved(i) and i not in _mo]
    # 用户 2026-11-26「查盗贼的武器」：盗贼背着 3 把 Pellet Rifle、2 把 Compact Shotgun、2 把 Sergeant's Warhammer——
    # 他没有 Guns / Maces 熟练度，装备时服务器拒绝（_CANT_WEAR 记下了），但 junk_ids 仍按「对他是升级」留着不卖，
    # 分配也一直写「自己装备」。穿不上的装备：没有队友能穿就当垃圾卖（白装 / 绿装都卖；蓝装及以上留着）
    try:
        _w = I.is_equipment
        for it in self.bag_items().get("items", []):
            iid = it["id"]
            if iid in out or iid in _mo or I.reserved(iid) or (self.name, iid) not in _B._CANT_WEAR:
                continue
            inf = I.info(self.a, iid) or {}
            if not _w(inf) or (inf.get("quality_id") or 0) >= 3:
                continue
            if any(y is not self and _B._mate_can_wear(y, inf) for y in _DOM_crafting_sessions._all_members()):
                continue                              # 有队友穿得上：留给分配
            out.append(iid)
    except Exception:   # noqa: BLE001
        pass
    return out


def _bh_f_sick(m, party):  # 行为：复活虚弱的人在外围跟着
    try:
        if _sick_standoff(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "sick_off_err", 600, f"[虚弱期] 外围跟随出错：{repr(ex)[:100]}")
    return False


def _p1002_nearest(*a, **k):  # P1002：已在 domains/party/regroup.py，这里转发
    return _B._DOM_party_regroup._p1002_nearest(*a, **k)


def common_tick_death(m, party):  # common_tick 第 2 段（原语句 6–7），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
    if (_ctx.st.get("life") or {}).get("state") == "dead" and _DOM_party_regroup.await_res(m, party):
        return True
    if m.handle_death():
        return True
    return False


def common_tick_water(m, party):  # common_tick 第 3 段（原语句 8–11），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
    if _B._surface_in_fight(m, _ctx.st):         # 用户 2026-11-25：在水里开打，先浮到水面再打
        return True
    if T.breath_guard(m, _ctx.st):            # 防溺水
        return True
    if T.p809_shore_first(m, _ctx.st):        # P809：水里被打血 <80% 先上岸再还手（早于撤退令分支，_no_attack_until 不挡上岸）
        return True
    if T.p510_ashore(m, _ctx.st):             # P510：水里游久了 / 湖框水面上、没被打时先上岸，不协助 / 拉怪 / 拾取
        return True
    return False


def common_tick_zone_res(m, party):  # common_tick 第 4 段（原语句 12–13），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
    if _DOM_movement_travel._high_zone_guard(m, party, _ctx.st):   # 用户 2026-11-22：走进高等级区域就退回来
        return True
    if post_res_recover(m, party):       # 复活后先回满再追队伍
        return True
    return False


def common_tick_retreat(m, party):  # common_tick 第 6 段（原语句 21–21），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
    if _ctx._rt and time.time() < _ctx._rt[0] and m is not party.leader and not _DOM_party_regroup._p963_alone_inside(m, party) and not _DOM_party_regroup._p966_in_dungeon(m) and \
            (_ctx.st.get("life") or {}).get("state") in (None, "alive") and not _DOM_party_regroup._p969_no_follow(m, _ctx._rt):     # P963：撤退点是主世界坐标，副本里的人不照撤；P969 B：虚弱期 / 离入口 >300 码的人不跟 P967 撤退令
        # P134 第 4 条：队长喊「全队撤」时队员（尤其治疗）停手一起撤到撤退点；被打的人自己也往撤退方向跑
        # P184：11:20:32 撤退 → 11:21:06 法师被 Dust Devil 追打到死（血量 100→0），这个分支每 tick 提前 return，
        # 到不了下面的 _strong_selfsave。撤退途中被高级/稀有怪追着打、10 秒掉 ≥20% 血时也自己背离怪跑
        if _ctx.near_att and _DOM_common_helpers._strong_selfsave(m, party, _ctx.near_att):
            return True
        # P357：16:30:49–16:32:58 战士离队长 814–920 码，队长喊撤 6 次，撤退点离战士几百码，goto timeout=15 走不到，
        # 战士仍留在 Riverpaw 点上打。离撤退点 >P357_FAR 码且身边有攻击者时，不往撤退点走，背离攻击者撤 P357_D 码脱离
        _r576 = _p576_escape(m, _ctx.near_att, party=party) if _ctx.near_att else None      # P576：撤退令下先放职业脱离技能；都在冷却就原地打（下面落到战斗分支）
        if _ctx.near_att and _r576 != "hold" and _lib.dist(m.pos, (_ctx._rt[1], _ctx._rt[2])) > _B.P357_FAR and _p357_back_off(m, party, _ctx.near_att, _ctx._rt):
            return True
        if _r576 != "hold" and _lib.dist(m.pos, (_ctx._rt[1], _ctx._rt[2])) > 8:
            _INF.log_every(m.a, "retreatjoin", 20, f"[撤退] 队长喊撤（{_ctx._rt[4]}），停手跟着撤到 "
                                              f"{[round(_ctx._rt[1]), round(_ctx._rt[2])]}")
            if getattr(m, "_following", False):
                m.a.call("stop_follow")
                m._following = False
            m.a._no_attack_until = _ctx._rt[0]
            try:
                _B.goto(m.a, _ctx._rt[1], _ctx._rt[2], _ctx._rt[3], tol=8, timeout=15, max_legs=2)
            except Exception:   # noqa: BLE001
                pass
            return True
    return False


def common_tick_rest(m, party):  # common_tick 第 12 段（原语句 42–46），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
    # 有人在吃喝时，其他人也趁机把血蓝补满，全队都恢复后再继续
    others_resting = bool(party.resting - {m.name}) and not _DOM_party_regroup.low_level_mode(party)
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
            _INF.log_every(m.a, "craft_err", 600, f"[练专业] 出错：{repr(ex)[:100]}")
    return False

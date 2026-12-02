"""combat / hunting：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401
import domains.common.constants as _CONST
import domains.common.helpers as _DOM_common_helpers  # noqa: E402  跨领域依赖
import domains._infra as _INF
import castdiag as _cdiag
import castgate as _gate
import classes as C
import danger as _danger0
import json as _json
import lib as _lib
import materials as MAT
import math as _math
import power as _power
import quests as Q
import random
import rolectl as RC
import route as R
import spawntimer as _ST_
import stats as _stats
import tactics as T
import threading
import time
import world
import domains.movement.travel as _DOM_movement_travel  # noqa: E402  跨领域依赖
import domains.party.regroup as _DOM_party_regroup  # noqa: E402  跨领域依赖
import domains.questing.quests as _DOM_questing_quests  # noqa: E402  跨领域依赖
import domains.survival.death_retreat as _DOM_survival_death_retreat  # noqa: E402  跨领域依赖


# ---------------- 常量（从 brain.py 搬来：只有本模块用）----------------
NOHIT_CD = 1200         # P822：触发一次后 20 分钟内不再触发
HUNT_MAX_NOHEAL = 40     # P98 第 2 条：没有治疗的队伍，主动集火的目标最远这么远
HUNT_MAX_HEAL = 60       # P100 第 3 条：有治疗的队伍，满血没进战斗的目标最远这么远（11:48 集火了 99/82 码外的怪）
HUNT_ADD_R = 15          # 目标这么近内还有没进战斗的敌对怪就先不拉
HUNT_AVOID_S = 120       # 不拉的怪多久内不再选
HUNT_DEATH_R = 60        # P98 第 3 条：最近死亡点这么近内的怪不主动拉
# P575：野外开怪前数连带怪、等人 / 等状态、≥3 只先控一只（pulling.md A1–A3）
P575_NEAR_R = 30         # 目标这么近内的满血敌对怪算会一起来
P575_REST_HP = 70        # 同 dungeon.REST_HP
P575_REST_MANA = 50      # 同 dungeon.REST_MANA（治疗 / 法系）
P669_WIN = 300          # P669：同一追队目标在这么多秒内「放弃寻路」达 P669_N 次就不再原样重规划
P669_N = 2
AGGRO_BASE = 20          # 经典版同级怪警戒半径约 20 码，怪每高 1 级 +1 码（5–45 码）
AGGRO_PAD = 6            # 警戒圈外再留这么多码
LEAVE_CAPITAL_MAX = 3000
P628_ALT_D = (100, 150, 200)
# ---------------- supervisor proposals P1 / P2 (hot-patched) ----------------
SELF_CAST_PREFIX = ("Seal of", "Blessing of", "Battle Shout", "Inner Fire", "Demon Skin", "Demon Armor",
                    "Frost Armor", "Ice Armor", "Lightning Shield", "Devotion Aura",   # P88
                    "Bloodrage", "Thunder Clap", "Slice and Dice")   # 2026-11-21 新循环里对自己放的
HEAL_ONLY_R = 45      # 这么远内在打队伍的怪才算进「团队作战」
# ---------------- 急救缺布：刷掉亚麻布的怪（用户 2026-11-22） ----------------
CLOTH_CHANCE = 30        # classic.db 掉落率 ≥ 这个（%）才算「掉布的怪」（西部荒野的迪菲亚、豺狼人都是 37–55%）
CLOTH_R = 1500           # 只刷这么近有刷新点的
CLOTH_EVERY = 120
P797_TEAM_R = 60      # P797：顺手打时队员离队长超过这么远就不触发
P797_RETRY_S = 30     # P797：被否决的怪这么久内不再触发


def attackable(e):
    return e.get("kind") == "creature" and e.get("alive", True) and "attack" in e.get("can", []) \
        and e.get("reaction") in ("hostile", "neutral") and not e.get("elite") \
        and (e.get("level") or 0) <= _B._PARTY_MIN_LVL["v"] + _CONST.MAX_MOB_ABOVE \
        and not T.is_bad(e.get("id"))                       # P23：够不到/打不动的怪 15 分钟不选


def _p815_breadcrumb_target(qid):
    """P815：引路任务（BreadcrumbForQuestId≠0）返回它指向的真任务 id，否则 0。"""
    if qid not in _B._BC815:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            r = db.execute("SELECT BreadcrumbForQuestId FROM quest_template WHERE entry=?", (qid,)).fetchone()
            db.close()
            _B._BC815[qid] = int((r or [0])[0] or 0)
        except Exception:   # noqa: BLE001
            return 0
    return _B._BC815[qid]


def _p822_no_fight(m, party, now):
    if not party.home or now - party.hearth_at < _CONST.HEARTH_CD or getattr(party, "_hearth_block", None):
        return False
    if now - getattr(party, "_p822_t", 0) < NOHIT_CD:
        return False
    if any(x.st.get("combat") for x in party.members):
        return False
    last = _B._last_fight_ts()
    if last is None or now - last < _B.NOHIT_MIN * 60:
        return False
    if _lib.dist(m.pos, party.home) < 300:               # 已经在家附近，读炉石没有意义
        return False
    # 2026-12-01 10:05：执行用户指令「暴风城接 Underground Assault」，离 Shoni 只剩 ~40 码，P822 判 30 分钟无战斗把全队炉石回了
    # 米奈希尔港，又得飞回铁炉堡坐地铁。有用户指令在执行（accept / turn_in / quest / learn）时不按「无战斗」读炉石（城里办事本来就不打怪）
    _o822 = party.__dict__.get("_order") or {}
    if _o822.get("do") in ("accept", "turn_in", "quest", "learn", "boat", "dungeon"):
        _INF.log_every(m.a, "p822_order", 600, f"[P822] {_B.NOHIT_MIN} 分钟无战斗，但正在执行用户指令（{_o822.get('do')}），不读炉石")
        return False
    anc = getattr(party, "anchor", None)
    if anc and _lib.dist(party.home, anc) > 1.2 * _lib.dist(m.pos, anc) + 300:
        _INF.log_every(m.a, "p822_far", 600, f"[P822] {_B.NOHIT_MIN} 分钟无战斗，但炉石点离 anchor 比现在远得多，不读炉石")
        return False
    return True


def _friendly_mob(map_id, name):
    fn = getattr(world, "reaction", None)
    r = fn(map_id, name) if fn else None
    if r:
        return r not in ("hostile", "neutral")
    return name in _B._FRIENDLY_NAMES or name.startswith(_B._FRIENDLY_PREFIX)


def _collect_db_src(item):
    """P65 重开第 2 次：classic.db creature_loot_template 里掉这个物品（掉率 ≥COLLECT_DB_CHANCE）的怪 → [(名字, 最低等级)]。
    攻略的 Murloc Eye 来源只列了 Old Murk-Eye / Tidehunter / Oracle / Hunter（17–20 级），11–12 级的 Murloc Raider 不在里面。"""
    if item not in _B._LOOT_DB:
        rows = []
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT DISTINCT t.Name, t.MinLevel FROM creature_loot_template l "
                "JOIN creature_template t ON t.LootId = l.entry JOIN item_template i ON i.entry = l.item "
                "WHERE i.name = ? AND l.ChanceOrQuestChance >= ? AND t.Rank = 0", (item, _B.COLLECT_DB_CHANCE)).fetchall()
            db.close()
        except Exception:   # noqa: BLE001
            rows = []
        _B._LOOT_DB[item] = [(n, lo or 0) for n, lo in rows]
    return _B._LOOT_DB[item]


def _pull_origin(view, p):
    """从 view（队伍 / 拉怪的人）看向 p 时的拉怪站位：p 往 view 方向退 CONE_PULL_D 码。view 和 p 重合返回 None。"""
    if not view:
        return None
    d = _lib.dist(view, p)
    if d < 3:
        return None
    if d <= _B.CONE_PULL_D:
        return (view[0], view[1])
    k = _B.CONE_PULL_D / d
    return (p[0] + (view[0] - p[0]) * k, p[1] + (view[1] - p[1]) * k)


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


def _approach_far(m, party, raw, ents, want, name):
    """P86：到了刷新点、过滤后的列表里没有要的怪时，看过滤前的 look 结果：有符合 want 的可攻击活怪
    在 PULL_MAX～APPROACH_MAX 码、且不在游荡高级怪范围内，就朝它走到 PULL_MAX 以内，返回 True（本次不算落空）。
    同一个刷新点 10 分钟内最多走近 2 次，避免够不到的怪让队伍一直原地打转。总会写一条诊断日志。"""
    same = [e for e in raw if attackable(e) and e.get("alive", True) and want(e)]
    kept = {e["id"] for e in ents}
    far = [e for e in same if e["id"] not in kept and _B.PULL_MAX < (e.get("distance") or 0) <= _B.APPROACH_MAX]
    # 第 201 轮 P409：有队员在战斗时 _safe_pull_ents 不按 60 码过滤，60 码外的怪留在 kept 里，grind 的 good（<60 码）又选不到它们，
    # 于是判「可走近 0」→「全队探索」（08:53–09:12 的 4 条 [P409] 全是这种）。队员在战斗时，kept 里 60 码外的符合怪也算可走近
    if any(x.st.get("combat") for x in party.members):
        far += [e for e in same if e["id"] in kept and _B.PULL_MAX < (e.get("distance") or 0) <= _B.APPROACH_MAX]
    plv = _DOM_common_helpers.party_level(party) + _B.ROAMER_ABOVE
    far = [e for e in far if not (e.get("pos") and _roamer_near(m.map, e["pos"], plv))]
    n_att = sum(1 for e in raw if attackable(e))
    n_kept = sum(1 for e in ents if attackable(e))
    near_d = min((e.get("distance") or 0 for e in same), default=None)
    # P430：同一目标 5 秒内只输出一次（原来同一秒重复约 20 行，run.log 里共 44862 行）
    _INF.log_every(m.a, f"spdiag:{name}", 5,
              f"[刷新点诊断] {name}：look {len(raw)} 个实体，符合的怪 {len(same)} 只"
              f"（最近 {round(near_d) if near_d is not None else '-'} 码），可攻击 过滤前 {n_att} / 后 {n_kept}，"
              f"可走近 {len(far)} 只")
    if same and not far:
        # P409：符合的怪 ≥1 但可走近 0，不等于刷怪点空。写明原因，方便区分「在 kept 里（有人在战斗，没按 60 码过滤）」
        # 「被游荡高级怪范围挡掉」和「已在 40–60 码内」
        n_kept_same = sum(1 for e in same if e["id"] in kept)
        n_roam = sum(1 for e in same if e["id"] not in kept and e.get("pos") and _roamer_near(m.map, e["pos"], plv))
        n_cmb = sum(1 for x in party.members if x.st.get("combat"))
        _INF.log_every(m.a, f"p409:{name}", 60,
                  f"[P409] {name}：符合的怪 {len(same)} 只，其中 {n_kept_same} 只在过滤后列表里（队员战斗中 {n_cmb} 人），"
                  f"{n_roam} 只被游荡高级怪范围挡掉；可走近 0 不代表刷怪点空")
    if not same:
        # P86 重开第 2 条：看 look 里到底有什么（有没有别的玩家清了这片）
        def _k(e):
            if e.get("kind") == "player":
                return "玩家"
            return "怪" if attackable(e) else (e.get("kind") or "?")
        seen = sorted(raw, key=lambda e: e.get("distance") or 0)[:15]
        n_pl = sum(1 for e in raw if e.get("kind") == "player")
        _INF.log_every(m.a, f"spdiag_ents:{name}", 5, f"[刷新点诊断] {name} 附近实体（玩家 {n_pl}）：" + "，".join(
            f"{e.get('name')}[{_k(e)}{'' if e.get('alive', True) else '/死'} {e.get('level') or '-'}级 "
            f"{round(e.get('distance') or 0)}码]" for e in seen))
        _DOM_survival_death_retreat._note_contested(m, party, name, raw)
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
        dense = _near_dense(m, party, tuple(c["pos"]), view=m.pos)
        if dense:
            T.AVOID[c["id"]] = now + _B.FAR_BLACKLIST_S
            _INF.log_every(m.a, f"densefar:{c['id']}", 120, f"[选怪] {c['name']} 在密集点旁（{dense}），不走近")
            continue
        e = c
        break
    if e is None:
        return False
    x, y, z = e["pos"]
    _lib.log(m.a, f"{e['name']} 在 {round(e.get('distance') or 0)} 码外（超过 {_B.PULL_MAX} 码不主动开），全队走近再找")
    _B.goto(m.a, x, y, z, tol=_B.PULL_MAX - 20, timeout=60)
    return True


def _p723_lowthreat(m, party, pa, ents, qs):
    """P723：18:40–18:47 圈内全是 15–19 级怪（队伍 21–23 级，Whelp 战力 0.1 vs 在场 5.6），P600 / P699 仍因「圈内已死 1 人次」不协助、不还手。
    交战怪群（pa['mobs']）和 qs 60 码内活着的敌对怪最高等级 ≤ 队伍最低 −3、且在场战力 ≥ 3 倍怪群战力时返回 True（调用方放过「圈内死过人」的否决）。
    解除：qs 170 码内 30 分钟有 ≥2 个不同死者（营地真有威胁），或有怪等级未知 / 太高，恢复原规则。"""
    try:
        mn = _DOM_common_helpers._min_lvl(party)
        if not mn or not pa or pa.get("act") != "go" or pa.get("now", 0) < 3 * max(pa.get("need", 0), 0.05):
            return False
        if any(_DOM_common_helpers._recent_deaths_near(q[0], q[1], 1800, 170, distinct=True) >= 2 for q in qs):
            return False
        if any(_p970_hot(m, q, "P723 ") for q in qs):      # P970：60 分钟内同圈 ≥2 人次死亡不放行
            return False
        if _DOM_common_helpers.res_sick_left(m) > 0 and len(pa.get("mobs") or []) >= 2:      # P970 C：虚弱期（−75% 属性）被多只怪围，不按低威胁放行
            _INF.log_every(m.a, "p970sick", 60, f"[P970] 虚弱期 {len(pa.get('mobs'))} 只怪围，P723 不放行")
            return False
        mobs = list(pa.get("mobs") or []) + [o for o in (ents or []) if T.hostile_alive(o) and o.get("pos")
                                              and any(_lib.dist((o["pos"][0], o["pos"][1]), q) <= 60 for q in qs)]
        lvs = []
        for o in mobs:
            lv = int(o.get("level") or _B._MOB_LV.get(o.get("name")) or 0)
            if lv <= 0 or o.get("elite"):
                return False
            lvs.append(lv)
        if not lvs or max(lvs) > mn - 3:
            return False
        _INF.log_every(m.a, "p723", 30, f"[P723] 圈内怪最高 {max(lvs)} 级 ≤ 队伍最低 {mn} −3，战力 {pa['now']:.1f} vs {pa['need']:.1f}，"
                                   f"不按「圈内已死人」拦协助 / 还手")
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p723err", 300, f"[P723] 低威胁判断出错：{repr(ex)[:80]}")
        return False


def _power_go_without(m, party):
    """队员掉队时：附近最可能开的那只怪（60 码内、活着、敌对、没标坏）连同怪群，在场的人打得过就不等。返回说明或 None。"""
    ents = _seen_ents(m)
    c = [e for e in ents if T.hostile_alive(e) and e.get("pos") and not T.is_bad(e.get("id"))
         and (e.get("distance") or 99) <= _B.PULL_MAX and not _DOM_common_helpers._strong_mob(party, e)]
    if not c:
        return None
    e = min(c, key=lambda e: e.get("distance") or 99)
    a = _power.assess(m, party, e, ents)
    return a["txt"] if a["act"] == "go" else None


def _avoid_pull(m, party, e):
    """P98：B（战士 + 法师，没有治疗）11:17–11:38 在 (-5045,-2912) 集火 43–85 码外的怪，跑过去时带出第二、三只，
    2 次团灭。没有治疗的队伍、没人在战斗、怪还是满血时：目标超过 40 码、目标 15 码内还有满血的敌对怪、
    或目标在 30 分钟内的死亡点 60 码内，就不拉它（2 分钟内 pick_target 不再选）。返回 True 表示没拉。"""
    try:
        if (e.get("hp") or {}).get("pct", 100) < 100:
            return False
        if any(a.get("id") == e.get("id") for x in party.members for a in x.st.get("attacker_details") or []):
            return False
        try:                                         # P811：刚判过「先不拉，等人」的怪 60 秒内不再拉（15:38:35 先不拉、:37 又集火）
            _np811 = party.__dict__.get("_no_pull", {}).get(e.get("id"), 0)
            if _np811 > time.time():
                _INF.log_every(m.a, f"p811:{e.get('id')}", 30,
                          f"[P811] 不拉 {e.get('name')}：{round(_np811 - time.time())} 秒前刚判了先不拉，等人到齐再说")
                return True
        except Exception as _ex811:   # noqa: BLE001
            _INF.log_every(m.a, "p811err", 600, f"[P811] 查先不拉记录出错：{repr(_ex811)[:80]}")
        if _p575_gate(m, party, e):                  # P575：开怪前数连带怪、等人 / 等状态、≥3 只先控
            return True
        # P659：目标 P659_R 码内（看得见的）有等级 ≥ 队伍最低等级 +P659_GAP 的活怪（如 Ardo 24 级贴着 Drudger 簇）就不拉：
        # 社交仇恨会把整簇带来。直接 AVOID，不走下面「8 次不拉就放开」的兜底（兜底正是 01:50 之后重新拉进 Ardo 簇的路径）；
        # 高级怪死了（hostile_alive 为假）就不再算，重生后同点又可以刷。
        try:
            _ep659 = e.get("pos")
            _ml659 = _DOM_common_helpers._min_lvl(party) or 0
            if _ep659 and _ml659:
                _hi659 = next((o for o in _seen_ents(m) if T.hostile_alive(o) and o.get("pos")
                               and (o.get("level") or 0) >= _ml659 + _B.P659_GAP and _lib.dist(o["pos"], _ep659) <= _B.P659_R), None)
                if _hi659:
                    T.AVOID[e["id"]] = time.time() + HUNT_AVOID_S
                    _INF.log_every(m.a, f"p659:{e.get('id')}", 60,
                              f"[P659] 不拉 {e.get('name')}：{_B.P659_R} 码内有 {_hi659.get('level')} 级 {_hi659.get('name')}"
                              f"（≥ 队伍最低 {_ml659} +{_B.P659_GAP}），整簇会一起来")
                    return True
        except Exception as _ex659:   # noqa: BLE001
            _INF.log_every(m.a, "p659err2", 600, f"[P659] 拉怪判断出错：{repr(_ex659)[:100]}")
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
                try:                                 # P811：记 60 秒 _no_pull，开战前分工和远程拉怪都经 _avoid_pull / _avoid_pull_peek 先查
                    _npd = party.__dict__.setdefault("_no_pull", {})
                    if len(_npd) > 100:
                        _npd.clear()
                    _npd[e["id"]] = time.time() + 60
                except Exception:   # noqa: BLE001
                    pass
                _INF.log_every(m.a, f"pwait:{e['id']}", 30, f"[战力] 先不拉 {e['name']}，等人：{_pa['txt']}")
                return True
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "power_err", 600, f"[战力] 评估出错：{repr(ex)[:80]}")
        # P100：有治疗的队伍也查（战斗中换目标同样查）：满血、没在打我们的怪，超过 60 码或在游荡高级怪范围内就不拉
        if not _no_healer(party):
            if d > HUNT_MAX_HEAL:
                why = f"{round(d)} 码超过集火上限 {HUNT_MAX_HEAL} 码"
                far_lim = HUNT_MAX_HEAL
            elif ep:
                ro = _roamer_near(m.map, ep, _DOM_common_helpers.party_level(party) + _B.ROAMER_ABOVE)
                if ro:
                    why = f"在 {ro[1]} 级 {ro[0]} 的游荡范围内"
        if not why and _no_healer(party) and ep:
            ro = _roamer_near(m.map, ep, _DOM_common_helpers.party_level(party) + _B.ROAMER_ABOVE)
            if ro:
                why = f"在 {ro[1]} 级 {ro[0]} 的游荡范围内"
        if not why and (T.mob_in_water(m.map, e.get("pos")) or (ep and T.in_wet_nogo(m.map, ep))):   # P610：和顺手打 / 分头 / 协助共用 T.mob_in_water
            # P394：怪在 Lake Everstill 水里（02:35:57 战力按陆地估成 1.8「打得过」），不主动拉；怪打过来了上面已经 return 不受影响
            why = "怪在 Lake Everstill 水面里（水中战斗不按陆地估战力）"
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
                    and (o.get("hp") or {}).get("pct", 100) == 100 and _lib.dist(o["pos"], ep) <= HUNT_ADD_R]
            if adds:
                why = f"旁边 {HUNT_ADD_R} 码内还有 {len(adds)} 只（{adds[0]['name']}）"
        if not why and ep:
            _now = time.time()
            dd = next((d for d in party.__dict__.get("_dense_spots", [])
                       if _now - d[2] < _B.DENSE_KEEP_S and _lib.dist(ep, d) <= _B.DENSE_EXCL_R), None)
            if dd:
                # P125 第 2 条：选点刚跳过的密集点附近的怪，集火也不选
                why = f"离跳过的密集点 {[round(dd[0]), round(dd[1])]} {round(_lib.dist(ep, dd))} 码"
        if not why and ep:
            spots = _danger0.death_spots(m.map)
            near = [s for s in spots if _lib.dist(s, ep) <= HUNT_DEATH_R]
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
            dense = _near_dense(m, party, ep, view=m.pos)
            if dense:
                # P125：17:32–17:34 B 三次「走近到上限内再找」走进刚被选点跳过的 Tunnel Rat 密集区，17:35 团灭
                T.AVOID[e["id"]] = now + _B.FAR_BLACKLIST_S
                rej.pop(e["id"], None)
                _INF.log_every(m.a, f"densefar:{e['id']}", 120, f"[选怪] {e['name']} 在密集点旁（{dense}），不走近")
                return True
            if n <= _B.FAR_APPROACH_MAX:
                _lib.log(m.a, f"[选怪] {'没有治疗，' if _no_healer(party) else ''}{e['name']} 在 {round(d)} 码外"
                         f"（超过上限 {far_lim} 码），全队走近到上限内再找（第 {n} 次）")
                _B.goto(m.a, *ep, tol=max(10, far_lim - 15), timeout=40)
                return True
            T.AVOID[e["id"]] = now + _B.FAR_BLACKLIST_S
            rej.pop(e["id"], None)
            _lib.log(m.a, f"[选怪] {e['name']} 走近 {_B.FAR_APPROACH_MAX} 次仍在 {round(d)} 码外，"
                     f"{_B.FAR_BLACKLIST_S // 60} 分钟内不选它，换点")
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
            _lib.log(m.a, f"[选怪] 5 分钟内 {len(hist)} 只都不适合拉、一场没打，放开限制 5 分钟")
            return False
        T.AVOID[e["id"]] = now + HUNT_AVOID_S
        if len(T.AVOID) > 300:
            for k in [k for k, v in T.AVOID.items() if v < now]:
                T.AVOID.pop(k, None)
        _INF.log_every(m.a, f"avoidpull:{e['id']}", 120,
                  f"[选怪] {'没有治疗，' if _no_healer(party) else ''}不拉 {e['name']}：{why}")
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "avoidpull_err", 600, f"[选怪] 出错：{repr(ex)[:80]}")
        return False


def _p669_same_target(m, party, lpos, now):
    """P669：09:22–09:27 三人在 Lakeshire 北坡对同一追队目标（队长位置）「连续两段走不动，放弃这次寻路」8 次，
    P299 的「10 分钟 ≥3 次」只触发一人，本地网格也撞同一悬崖。同一目标（30 码内）、卡点在我身边 150 码内，
    5 分钟内 ≥2 次：不再规划，按顺序 ① 炉石点离队长 <60 码且炉石可用 → 读炉石；② 走到 party.home 100 码内；③ 原地等
    （记录 5 分钟后过期，等待自然有上限）。返回 True 表示这一轮已处理。"""
    me = m.pos
    # P715：目标 30→50 码簇
    hits = [s for s in _lib.STUCK if s[4] - 7200 > now - P669_WIN and _lib.dist((s[0], s[1]), lpos) < 50 \
            and _lib.dist(me, (s[2], s[3])) < 150]
    if len(hits) < P669_N:
        return False
    home = party.home
    if home and _lib.dist(home, lpos) < 60 and now - getattr(m, "_solo_hearth_t", 0) > 3600:
        m._solo_hearth_t = now
        _lib.log(m.a, f"[P669] 同一目标 {[round(v) for v in lpos[:2]]} 5 分钟失败 {len(hits)} 次，改读炉石回 {party.home_name}（离队长 "
                 f"{round(_lib.dist(home, lpos))} 码）")
        r = m.a.call("use_item", item="Hearthstone")
        time.sleep(13)
        m.status()
        if _lib.dist(m.pos, home) < 60:
            _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
            return True
        _lib.log(m.a, f"[P669] 炉石没回去：{str(r)[:80]}")
    if home and _lib.dist(me, home) > 100 and now - getattr(m, "_p669_walk_t", 0) > P669_WIN:
        m._p669_walk_t = now
        _lib.log(m.a, f"[P669] 同一目标 {[round(v) for v in lpos[:2]]} 5 分钟失败 {len(hits)} 次，改走到 {party.home_name} 附近"
                 f"（{round(_lib.dist(me, home))} 码）")
        try:
            if _lib.nav_goto(m.a, home[0], home[1], home[2], tol=60, timeout=90):
                return True
            _lib.log(m.a, f"[P692] 改走到 {party.home_name} 没走通（路线无效），不算成功分支，继续按梯子找出路")
        except _lib.UnderAttack:
            return True
    try:   # P692：原地等加出口。等满 120 秒仍离队长 >300 码，依次：重规划（清失败记录，用最新队长坐标）→ unstuck → 炉石 → 无出路请队长回头接
        _w0 = getattr(m, "_p692_t0", 0)
        if now - getattr(m, "_p692_last", 0) > 600 or not _w0:
            m._p692_t0 = _w0 = now
            m._p692_stage = 0
        m._p692_last = now
        _el = now - _w0
        _st = getattr(m, "_p692_stage", 0)
        _dl = _lib.dist(me, lpos)
        if _el >= 120 and _dl > 300 and _st < 4 and not (m.st or {}).get("combat"):
            _thr = (120, 150, 180, 210)[_st]
            if _el >= _thr:
                m._p692_stage = _st + 1
                if _st == 0:
                    # lpos 由调用方每 tick 取最新，这里清掉旧失败记录让下一轮重新规划
                    _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
                    _lib.log(m.a, f"[P692] 原地等 {round(_el)} 秒仍离队长 {round(_dl)} 码，清掉失败记录，按队长最新位置"
                             f"{[round(v) for v in lpos[:2]]} 重新规划")
                    return False
                if _st == 1:
                    if now - getattr(m, "_p692_unstuck_t", 0) > 600:
                        m._p692_unstuck_t = now
                        _p0 = tuple(m.pos)
                        _r = m.a.call("unstuck")
                        time.sleep(1.5)
                        m.status()
                        _lib.log(m.a, f"[P692] 原地等 {round(_el)} 秒，用 unstuck（移动 {round(_lib.dist(_p0, m.pos))} 码）：{str(_r)[:120]}")
                        if _lib.dist(_p0, m.pos) > 5:
                            _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
                            m._p692_t0 = 0
                            return True
                elif _st == 2:
                    if home and _lib.dist(home, lpos) < _lib.dist(me, lpos) - 300 and _lib.dist(me, lpos) > 600 \
                            and now - getattr(m, "_solo_hearth_t", 0) > 3600:
                        m._solo_hearth_t = now
                        _lib.log(m.a, f"[P692] 原地等 {round(_el)} 秒，读炉石回 {party.home_name}（离队长 {round(_lib.dist(home, lpos))} 码）")
                        m.a.call("use_item", item="Hearthstone")
                        time.sleep(13)
                        m.status()
                        if _lib.dist(m.pos, home) < 60:
                            _lib.STUCK[:] = [s for s in _lib.STUCK if s not in hits]
                            m._p692_t0 = 0
                            return True
                else:
                    party.__dict__.setdefault("_stuck_pick", {})[m.name] = now
                    _lib.log(m.a, f"[P692] 无出路：{[round(v) for v in me]} 原地等 {round(_el)} 秒，离队长 {round(_dl)} 码，请队长回头接")
    except Exception as ex692:   # noqa: BLE001
        _INF.log_every(m.a, "p692err", 300, f"[P692] 出口处理出错：{repr(ex692)[:100]}")
    _INF.log_every(m.a, "p669wait", 60, f"[P669] 同一目标 {[round(v) for v in lpos[:2]]} 5 分钟失败 {len(hits)} 次，"
              f"不再重规划，原地等（记录过期或队长靠近）")
    return True


def _p533_goal(a, x, y, secs=45):
    """P533：登记撤退目标点，lib.attacked() 在走到（25 码内）或 secs 秒前不因被打中断走路。
    直接写属性，不调 lib 函数（lib 不在热更新列表，旧进程里没有新函数）；lib 改动重启后生效。"""
    try:      # P966 B：副本里不登记主世界撤退目标
        import dungeon as _dg966
        if (getattr(a, "_last_status", None) or {}).get("map") in _dg966.STEP_IN:
            return
    except Exception:   # noqa: BLE001
        pass
    try:      # P967：冲入口有效期内只接受入口附近的撤退目标（P960 的 _p533_goal 调用就是入口），别处的撤退点一律不登记，不把人往入口反方向拉
        _d967 = getattr(a, "_p967_dash", None)
        if _d967 and time.time() < _d967[0] and _math.dist((x, y), _d967[1]) > 40:
            _INF.log_every(a, "p967goal", 15, f"[P967] 冲入口有效期内，不登记撤退点 {[round(x), round(y)]}，撤退点 = 入口 {[round(_d967[1][0]), round(_d967[1][1])]}")
            return
    except Exception:   # noqa: BLE001
        pass
    try:
        a._retreat_goal_map = (getattr(a, "_last_status", None) or {}).get("map")   # P963：目标带 map
    except Exception:   # noqa: BLE001
        pass
    try:
        # P784：各入口被打后反复调本函数，每次都把「剩余秒数」写满（Linyeshfour 5 分钟离撤退点仍 176 码，SOP B.5 不触发）。
        # 记第一次登记的时刻和距离（同一撤退点、两次登记间隔 <60 秒算同一段撤退）：≥120 秒距离缩短 <25%，
        # 取消撤退令，60 秒内拒绝再登记，让后面的战斗分支还手（坦克接怪靠 P776 / 队友协助，这里不另喊）。
        now = time.time()
        st = getattr(a, "_last_status", None) or {}
        p = st.get("pos") or {}
        if now < getattr(a, "_p784_block", 0):
            _INF.log_every(a, "p784blk", 20, "[P784] 撤退无效后的 60 秒内，不再登记撤退点，允许还手")
            return
        if p:
            d = _math.dist((p["x"], p["y"]), (x, y))
            an = getattr(a, "_p784_an", None)
            if not an or now - an[4] > 60 or _math.dist((an[2], an[3]), (x, y)) > 40:
                an = [now, d, x, y, now]
            else:
                an[4] = now
            a._p784_an = an
            if now - an[0] >= 120 and an[1] > 25 and d > an[1] * 0.75:
                a._p784_block = now + 60
                a._p784_an = None
                a._retreat_goal = None
                a._no_attack_until = 0
                _INF.log_every(a, "p784", 30, f"[P784] 撤退 {round(now - an[0])} 秒离撤退点 {round(an[1])}→{round(d)} 码，"
                                         f"缩短 <25%，撤不掉，取消撤退令，60 秒内允许还手")
                return
        a._retreat_goal = (now + secs, x, y)
    except Exception:   # noqa: BLE001
        pass


def _p557_mate_pinned(m, party):
    """P557：P194 / P447 / P314 的「不协助」对被单独拖住的队友没有例外（P517 一人被拖 4 分钟没人救；P552 簇里五人互不协助 5 分钟死 3 人）。
    有队友在战斗、被怪打，且按全队实力（power.assess，同 P515）打得过那群怪（非高级 / 稀有）时返回 True，
    调用方据此放过「出没点距离 / 营地危险区」这类按地点的不协助。打不过返回 False，仍按原规则不去（被打的人由 P515 撤向队友）。"""
    try:
        if party is None:
            return False
        try:      # P904：队长喊的全队撤有效期内不放行（解除：45 秒到点 / party._retreat 过期 / 走到撤退点 25 码内）
            import watch as _W904
            if _W904.party_retreat_active(m, party):
                _INF.log_every(m.a, "p904pin", 20, "[P904] 全队撤退令有效，P557 不放行协助")
                return False
        except Exception:   # noqa: BLE001
            pass
        ents = _seen_ents(m)
        for x in party.members:
            if x is m or not x.st.get("combat") or (x.st.get("life") or {}).get("state", "alive") != "alive":
                continue
            atts = [a for a in x.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 40 and a.get("pos")]
            if not atts or any(_DOM_common_helpers._strong_mob(party, a, ents) for a in atts):
                continue
            byid = {e.get("id"): e for e in ents}
            e = byid.get(atts[0].get("id")) or atts[0]
            pa = _power.assess(m, party, e, ents)
            if pa["act"] == "go":
                try:      # P904：_power.assess 只算 atts[0] 的小簇；改按被打者 40 码内全部活的敌对怪（同 P515 怪群）重算，超过在场战力不放行
                    _xp904 = x.st.get("pos") or {}
                    _q904 = (_xp904["x"], _xp904["y"]) if _xp904.get("x") is not None else None
                    if _q904:
                        _all904 = [o for o in ents if T.hostile_alive(o) and o.get("pos") and _lib.dist((o["pos"][0], o["pos"][1]), _q904) <= 40]
                        if len(_all904) > len(pa["mobs"]):
                            _plv904 = _power.party_level(party)
                            _need904 = sum(_power.mob_power(o, _plv904) for o in _all904) * (1 + _power.PACK_EXTRA * (len(_all904) - 1)) * _power.MARGIN
                            if _need904 > pa["now"]:
                                _INF.log_every(m.a, "p904all", 30, f"[P904] {x.name} 周围 40 码内敌对怪共 {len(_all904)} 只，战力 {_need904:.1f} > 在场 {pa['now']:.1f}，P557 不放行协助")
                                continue
                except Exception as ex904:   # noqa: BLE001
                    _INF.log_every(m.a, "p904err", 300, f"[P904] 全怪群重算出错：{repr(ex904)[:80]}")
                # P600：08:32–08:34 营地圈内 30 分钟已死 3 人，P557 仍判「打得过」把人送进去协助，盖掉 P314 / P442。
                # 自己或被协助者在圈内且圈内 30 分钟死亡 ≥2 人次、或撤退令（免打断期）有效、或圈内怪数 ≥4 只：不放行
                try:
                    _xp = x.st.get("pos") or {}
                    _qs = [m.pos[:2]] + ([(_xp["x"], _xp["y"])] if _xp.get("x") is not None else [])
                    _hot600 = max(_DOM_survival_death_retreat._camp_hot(m.map, q) for q in _qs)
                    if _hot600 and _p723_lowthreat(m, party, pa, ents, _qs):    # P723：低威胁怪，圈内死人不否决协助
                        _hot600 = 0
                    _ret600 = getattr(m.a, "_no_attack_until", 0) > time.time()
                    try:      # P657：P557 / P600 同一出口，撤退点还没走到（_retreat_goal）也算撤退令有效
                        import watch as _W657b
                        _ret600 = _ret600 or _W657b.retreat_active(m)
                    except Exception:   # noqa: BLE001
                        pass
                    _crowd600 = 0
                    if any(_DOM_survival_death_retreat._in_camp_zone(m.map, q) for q in _qs):
                        _crowd600 = max(_DOM_party_regroup._spot_crowd(m, q) for q in _qs)
                        # P699：_spot_crowd 只数 classic.db 刷新点（Blackrock 营点 100 码内只有 2 只），实际围上来 4 只；
                        # 再数本人看到的、被协助者 / 本人 80 码内活着的敌对怪实体，取大者
                        _live699 = [o for o in ents if T.hostile_alive(o) and o.get("pos")
                                    and any(_lib.dist((o["pos"][0], o["pos"][1]), q) <= 80 for q in _qs)]
                        _crowd600 = max(_crowd600, len(_live699))
                        # P728：P723 只豁免了「已死人」那一支；「圈内怪 N 只」这一支对战力 0.0–0.3 的低等级怪照拦。同样先问 _p723_lowthreat
                        if _crowd600 >= 4 and _p723_lowthreat(m, party, pa, ents, _qs):
                            _INF.log_every(m.a, "p728", 30, f"[P728] 圈内怪 {_crowd600} 只但都是低威胁怪，不按「圈内怪数」拦协助")
                            _crowd600 = 0
                    # P699：营地圈内 30 分钟已死 1 人次就不放行（与 P314 / P447 一致，原来要 ≥2）
                    if _hot600 >= 1 or _ret600 or _crowd600 >= 4:
                        _INF.log_every(m.a, "p600", 30, f"[P600] {x.name} 被打，{pa['txt']}，但{'营地圈内 30 分钟已死 %d 人次' % _hot600 if _hot600 >= 1 else ('撤退令有效期内' if _ret600 else '营地圈内怪 %d 只' % _crowd600)}，不放行协助，走撤退")
                        continue
                except Exception as ex600:   # noqa: BLE001
                    _INF.log_every(m.a, "p600err", 300, f"[P600] 判断出错：{repr(ex600)[:80]}")
                try:      # P990：「打得过」没有「到得了」：被打者血 <50%、围攻 ≥2 只、离我 >ASSIST_FAR_R 码，赶到时人已死，不放行（近处 / 血量够时照旧）
                    _xp990 = x.st.get("pos") or {}
                    if _xp990.get("x") is not None and len(atts) >= 2 and (x.st.get("hp_pct") or 100) < 50:
                        _d990 = _lib.dist(m.pos, (_xp990["x"], _xp990["y"]))
                        if _d990 > _B.ASSIST_FAR_R:
                            _INF.log_every(m.a, "p990", 30, f"[P990] 赶不到：{x.name} 血 {round(x.st.get('hp_pct') or 0)}% 被 {len(atts)} 只怪打，离我 {round(_d990)} 码 >{_B.ASSIST_FAR_R}，P557 不放行（被打者 ≤{_B.ASSIST_FAR_R} 码或血 ≥50% 即解除）")
                            continue
                except Exception as ex990:   # noqa: BLE001
                    _INF.log_every(m.a, "p990err", 300, f"[P990] 到场距离判断出错：{repr(ex990)[:80]}")
                _INF.log_every(m.a, "p557", 30, f"[P557] {x.name} 被 {len(atts)} 只怪打，{pa['txt']}，打得过，不按出没点 / 营地区域拦协助")
                return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p557err", 300, f"[P557] 判断出错：{repr(ex)[:80]}")
    return False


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
    sp = _B.ESCAPE_SPELLS.get(m.cls) or {}
    used = T.try_cast(m, sp.get("self", []) + sp.get("near", []))
    _lib.log(m.a, f"[P200] 自保：自己 {round(hp)}%，{len(close)} 只怪在打（{'/'.join(sorted({x.get('name') or '?' for x in close}))}），"
             f"{'放了 ' + used + '，' if used else ''}不再输出，往队长身边退")
    lp = party.leader.st.get("pos") if party.leader is not m else None
    m.a._no_attack_until = now + 8
    try:
        if lp and (party.leader.st.get("life") or {}).get("state") == "alive":
            _B.goto(m.a, lp["x"], lp["y"], lp["z"], tol=6, timeout=8, max_legs=2)
        else:
            aps = [x["pos"] for x in close if x.get("pos")]
            if aps:
                c = (sum(p[0] for p in aps) / len(aps), sum(p[1] for p in aps) / len(aps))
                _DOM_common_helpers._retreat_from(m, party, c, f"{m.name} 血量 {round(hp)}% 被 {len(close)} 只怪围", d=40)
    except Exception:   # noqa: BLE001
        pass
    return True


def _aggro_r(mob_lv, my_lv):
    return max(5, min(45, AGGRO_BASE + (mob_lv or my_lv) - my_lv)) + AGGRO_PAD


def _my_killers(name, secs=120):
    """P725：deaths.jsonl 里 name 最近 secs 秒内那条死亡记录的 attackers 名字集合（没有则空集）。"""
    now = time.time()
    with open(_B.DEATHS, encoding="utf-8") as f:
        lines = f.readlines()[-30:]
    for ln in reversed(lines):
        try:
            rec = _json.loads(ln)
            t = time.mktime(time.strptime(rec["time"], "%Y-%m-%d %H:%M:%S"))
        except Exception:   # noqa: BLE001
            continue
        if rec.get("name") == name:
            return set(rec.get("attackers") or []) if 0 <= now - t <= secs else set()
    return set()


def _p845_is_elite(e):
    """P845：实体带 elite 标志，或 classic.db 里这个名字只有 Rank 1。"""
    return bool(e) and bool(e.get("elite") or (e.get("name") or "") in _B._elite_only())


def leave_capital(m, party, glv, relax689=False):
    """P61：A 13:54–14:27 在暴风城里「全队探索」16 次、同一卡点走不动 15 次。主城里没有能打的怪：
    直接去城外最近的同级刷怪点（不受 GRIND_TRIP 限制），并把 anchor 挪过去，之后在那附近探索。"""
    cap = glv + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    best = None
    _rej709 = {}   # P709：被拒候选按（怪名，原因）计数，选完后汇总成一行
    for n, ps in world.mobs_in_level(m.map, glv - 3, min(glv + 2, cap)):
        if (_B._MOB_LV.get(n) or 0) > cap or _friendly_mob(m.map, n):
            continue
        for q in ps:
            d = _lib.dist(m.pos, q)
            if d > LEAVE_CAPITAL_MAX or party.bad_spots.get((round(q[0]), round(q[1])), 0) > time.time() \
                    or _DOM_movement_travel._through_stuck(m.pos, q):
                continue
            # P653：选点过 _hz_ban / _bad_areas / 高等级区 / 24 小时死亡点（和 P603 region_fallback、P652 同一写法）。
            # 原来只取最近：选到离 26 级探索点 107 码的狼点，到了被 _high_zone_guard 退回 12 次
            try:
                _why653 = None
                now653 = time.time()
                if any(b[2] > now653 and _lib.dist(q, (b[0], b[1])) <= (b[3] if len(b) > 3 else 400)
                       for b in party.__dict__.get("_hz_ban", [])):
                    _why653 = "在 _hz_ban 圈内"
                elif any(b[2] > now653 and _lib.dist(q, (b[0], b[1])) <= _area_r(b)
                         for b in party.__dict__.get("_bad_areas", [])):
                    _why653 = "在坏区圈内"
                else:
                    _al653 = _B._area_level(m.map, (q[0], q[1]))
                    if _al653 is not None and _al653 >= glv + _B.HIGH_ZONE_ABOVE:
                        _why653 = f"在高等级区（{_al653} 级）"
                    elif relax689:
                        # P689：放宽只针对最老的圈：24 小时 ≥3 改 6 小时 ≥3，60 分钟内有死亡的圈照旧不选
                        if _DOM_common_helpers._recent_deaths_near(q[0], q[1], 3600, 250) >= 1 or _DOM_common_helpers._recent_deaths_near(q[0], q[1], 6 * 3600, 250) >= 3:
                            _why653 = "250 码内 6 小时有 ≥3 人次 / 60 分钟内有死亡"
                    elif _DOM_common_helpers._recent_deaths_near(q[0], q[1], 24 * 3600, 250) >= 3:
                        _why653 = "250 码内 24 小时有 ≥3 人次死亡"
                if _why653:
                    # P709：不再每个候选点各打一行，按（怪名，原因）计数，循环后汇总
                    _rej709[(n, _why653)] = _rej709.get((n, _why653), 0) + 1
                    continue
            except Exception as ex653:   # noqa: BLE001
                _INF.log_every(m.a, "p653lcerr", 600, f"[P653] 出城选点危险检查出错：{repr(ex653)[:80]}")
            if best is None or d < best[0]:
                best = (d, n, q)
    try:
        # P709：一次选点只写一行汇总；有选中时只列前 2 个被拒原因，全被拒时列前 3 个
        if _rej709:
            _top709 = sorted(_rej709.items(), key=lambda kv: -kv[1])[:(2 if best else 3)]
            _rs709 = "，".join(f"{k[0]}×{c}（{k[1]}）" for k, c in _top709)
            _INF.log_every(m.a, "p653lcsum", 300,
                      f"[P653] 出城选点：被拒 {sum(_rej709.values())} 个候选（{_rs709}），"
                      f"{'选了 ' + str(best[1]) + ' ' + str([round(best[2][0]), round(best[2][1])]) if best else '全被拒'}")
    except Exception as ex709:   # noqa: BLE001
        _INF.log_every(m.a, "p709err", 600, f"[P709] 汇总出错：{repr(ex709)[:80]}")
    if not best:
        _INF.log_every(m.a, "leave_capital", 600, f"在主城 {m.st.get('zone')} 里，{LEAVE_CAPITAL_MAX} 码内没有能去的同级刷怪点")
        if not relax689:
            # P689：冻结圈 / 坏区 / 高等级区 + P653 的 24 小时死亡圈把候选滤光，放宽最老的死亡圈再选一次
            try:
                _INF.log_every(m.a, "p689relax", 300, "[P689] 冻结圈 + 死亡圈把全部候选滤光，放宽 P653（24 小时 ≥3 人次 → 6 小时 ≥3，60 分钟内有死亡的圈不动）")
                return leave_capital(m, party, glv, relax689=True)
            except Exception as ex689:   # noqa: BLE001
                _INF.log_every(m.a, "p689err", 600, f"[P689] 放宽重选出错：{repr(ex689)[:80]}")
        return False
    d, n, q = best
    _INF.log_every(m.a, "leave_capital", 120, f"在主城 {m.st.get('zone')} 里不探索，全队去城外最近的刷怪点 {n}（{round(d)} 码）")
    party.anchor = tuple(q[:3]) if len(q) > 2 and q[2] is not None else (q[0], q[1], m.pos[2])
    party.explore_r = 60
    party.grind_center = None
    if not _DOM_common_helpers.maybe_hearth(m, party, q):
        # P653：长途出城改分段走，队员落后 >300 码队长等（原来一个 goto 走 300 秒不回头看，治疗落后 980 码）
        try:
            _INF.log_every(m.a, "p653walk", 120, f"[P653] 出城刷怪点改用 _p642_walk 分段走（{round(d)} 码）")
            _DOM_movement_travel._p642_walk(m, party, party.anchor)
        except Exception as ex653w:   # noqa: BLE001
            _INF.log_every(m.a, "p653walkerr", 600, f"[P653] 分段走出错，回退 goto：{repr(ex653w)[:80]}")
            _B.goto(m.a, *party.anchor, tol=10, timeout=300)
    return True


def quest_low_mobs(party, qid):
    """这个任务要打 / 掉落的怪全都比队伍低 LOWMOB_GAP 级以上（队伍平均 ≥ LOWMOB_FROM 时才算）。返回 (怪名, 等级) 或 None。"""
    plv = _DOM_common_helpers.party_level(party)
    if plv < _B.LOWMOB_FROM:
        return None
    g = Q.guide().get(qid) or {}
    lvs = []
    for o in g.get("objectives") or []:
        if o.get("type") == "collect":
            for s in o.get("sources") or []:
                if s.get("kind") != "kill_loot":
                    return None                    # 有非打怪来源（采集 / 物体）：不按怪等级判
                if s.get("name"):
                    lvs.append((s["name"], s.get("min_level") or _B._MOB_LV.get(s["name"]) or 0))
        elif o.get("target"):
            lvs.append((o["target"], _B._mob_min(o["target"]) or 0))
    lvs = [x for x in lvs if x[1]]
    if lvs and all(lv <= plv - _B.LOWMOB_GAP for _, lv in lvs):
        return max(lvs, key=lambda x: x[1])
    return None


def _p577_has_elite(qid):
    try:
        return any(_B._elite_info(n)[0] for n in _p577_names(qid))
    except Exception:   # noqa: BLE001
        return False


def quest_elite_block(party, qid, qlv):
    """P577（接 P554）：任务来源怪里精英（Rank≥1）占 ≥50% 就不当目标，除非：全员在场、队伍均级 ≥ 任务等级 −1、
    精英都是普通精英（非稀有/首领）、等级不高过队伍 +2、不是精英群。返回原因字符串或 None。"""
    g = Q.guide().get(qid) or {}
    names = []
    for o in g.get("objectives") or []:
        if o.get("type") == "collect":
            names += [s["name"] for s in (o.get("sources") or []) if s.get("kind") == "kill_loot" and s.get("name")]
        elif o.get("target"):
            names.append(o["target"])
    if not names:
        return None
    el = [n for n in names if _B._elite_info(n)[0]]
    if len(el) * 2 < len(names):
        return None
    plv = _DOM_common_helpers.party_level(party)
    if not _full_present(party):
        return f"来源 {el[0]} 等是精英，人不齐"
    # 用户 2026-11-28「团队打 1 只精英应该是没问题的」：5 人在场打单只普通精英，不再按「队伍低于任务等级 −1」挡，
    # 只看精英本身：不是稀有 / 首领、比队伍高不超过 3 级、不是精英群（刷新点 40 码内另有 ≥2 只精英会一起来）
    for n in el:
        _e, only1, near = _B._elite_info(n)
        if not only1:
            return f"{n} 是稀有 / 首领精英"
        if _B._mob_min(n) > plv + 3:
            return f"{n} {_B._mob_min(n)} 级比队伍（{plv}）高 4 级以上"
        if near >= 2:
            return f"{n} 刷新点 40 码内还有 {near} 只精英（精英群）"
    return None


def _avoid_overcap_spots(m, party, name, pts):
    """P78 第 3 条：目的地 100 码内有 ≥3 个高于上限（队伍等级 + MOB_LEVEL_ABOVE）的 DB 刷新点就不去，
    记 bad_spots 30 分钟。22:42 A 被带去「Murloc Raider 刷新点 [-11093,2066]」，那里是 17–20 级鱼人营地。"""
    cap = _DOM_common_helpers.party_level(party) + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    now = time.time()
    out = []
    for q in pts:
        hi = _overcap_near(m.map, q, cap)
        ro = _roamer_near(m.map, q, _DOM_common_helpers.party_level(party) + _B.ROAMER_ABOVE)   # P80 第 2 条
        if ro and len(hi) < 3:
            party.bad_spots[(round(q[0]), round(q[1]))] = now + 1800
            _INF.log_every(m.a, f"roamer{round(q[0])},{round(q[1])}", 600,
                      f"{name} 刷新点 {[round(v) for v in q[:2]]} 旁边有 {ro[1]} 级的 {ro[0]} 游荡"
                      f"（比队伍高 {ro[1] - _DOM_common_helpers.party_level(party)} 级），30 分钟内不去")
            continue
        if len(hi) >= 3:
            party.bad_spots[(round(q[0]), round(q[1]))] = now + 1800
            names = {}
            for n, lo in hi:
                names[n] = max(names.get(n, 0), lo)
            top = "、".join(f"{n} {lo}" for n, lo in sorted(names.items(), key=lambda kv: -kv[1])[:4])
            _INF.log_every(m.a, f"overcap{round(q[0])},{round(q[1])}", 600,
                      f"{name} 刷新点 {[round(v) for v in q[:2]]} 100 码内有 {len(hi)} 个上限（{cap} 级）以上的怪"
                      f"（{top}），30 分钟内不去")
        else:
            out.append(q)
    return out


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


def _cloth_mobs(map_id, lo, hi):
    key = (map_id, lo, hi)
    if key not in _B._CLOTH_MOBS:
        import sqlite3
        out = []
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            q = ("SELECT DISTINCT ct.Name FROM creature_loot_template l JOIN creature_template ct ON ct.LootId = l.entry "
                 "JOIN creature c ON c.id = ct.Entry WHERE l.item = 2589 AND l.ChanceOrQuestChance >= ? AND c.map = ? "
                 "AND ct.MinLevel >= ? AND ct.MaxLevel <= ? AND ct.Rank = 0")
            out = [r[0] for r in db.execute(q, (CLOTH_CHANCE, map_id, lo, hi))]
            db.close()
        except Exception:   # noqa: BLE001
            pass
        _B._CLOTH_MOBS[key] = out
    return _B._CLOTH_MOBS[key]


def _cloth_needs(m, party):
    """全队急救冲到 FA_GOAL 还缺亚麻布时，返回刷布用的 needs（{("kill", 怪名): (数量, None)}）；不缺返回 None。"""
    c = party.__dict__.get("_cloth_c")
    if c and time.time() - c[0] < CLOTH_EVERY:
        return c[1]
    out = None
    deficit = MAT.fa_cloth_deficit(party)
    if deficit > 0:
        lv = _DOM_common_helpers.party_level(party)
        cap = lv + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
        names = [n for n in _cloth_mobs(m.map, max(1, lv - 4), min(cap, lv + 1)) if not _B._rare_mob(n)]
        near = []
        # P295：01:10 刷布来源选了 Riverpaw Scout（终点就是 29 分钟 6 死的 Riverpaw 营地 (-9960,540)）。
        # 刷新点 CLOTH_DEATH_R 码内有 ≥CLOTH_DEATH_N 个近期（danger.death_spots）死亡点的不算这个怪的来源点
        try:
            _dsc = _danger0.death_spots(m.map)
        except Exception:   # noqa: BLE001
            _dsc = []
        for n in names:
            ps = _DOM_questing_quests.db_spawns(m.map, n)
            if _dsc:
                _ps2 = [p for p in ps if sum(1 for d in _dsc if _lib.dist(d, p) <= _B.CLOTH_DEATH_R) < _B.CLOTH_DEATH_N]
                if len(_ps2) < len(ps):
                    _INF.log_every(m.a, f"p295:{n}", 900,
                              f"[P295] 刷布来源 {n}：{len(ps) - len(_ps2)}/{len(ps)} 个刷新点在近期死亡点 "
                              f"{_B.CLOTH_DEATH_R} 码内，不当来源")
                    # 下游选点按最近的刷新点走，最近的那个在危险圈里就整个怪都不当来源（不然还是会被选到营地）
                    _nearest = min(ps, key=lambda p: _lib.dist(m.pos, p))
                    if _nearest not in _ps2:
                        continue
                ps = _ps2
            if len(ps) >= 3 and not _friendly_mob(m.map, n):      # 只有一两个刷新点的多是任务 / 剧情 NPC
                d = min(_lib.dist(m.pos, p) for p in ps)
                if d <= CLOTH_R:
                    near.append((d, n))
        near.sort()
        if near:
            out = {("kill", n): (99, None) for _d, n in near[:4]}
            _INF.log_every(m.a, "clothgrind", 600, f"[急救] 全队冲急救 {MAT.FA_GOAL} 还缺约 {deficit} 块亚麻布，先刷掉布的怪："
                      + "、".join(f"{n}（{round(d)} 码）" for d, n in near[:4]))
        else:
            _INF.log_every(m.a, "clothnone", 1800, f"[急救] 还缺约 {deficit} 块亚麻布，但 {CLOTH_R} 码内没有合适等级的掉布怪")
    party._cloth_c = (time.time(), out)
    return out


def _emerg_attackers(s):
    return [a for a in (s.get("attacker_details") or []) if (a.get("distance") or 99) <= 40 and not T.is_bad(a.get("id"))]


def _lw_power(a, e, ents):
    """用户 2026-11-25「团队跑图的遭遇战，遇到怪物群拦路，是否是评估附近小队的总体实力，再决定开打与否，而不是单兵能力」：
    赶路时拦路的怪（连同它会带过来的怪群，power.pack）按在场队员的总战力评估（power.assess，同开怪前的评估）。
    返回 (act, txt)：go = 在场的人打得过（且没有高级 / 稀有 / 精英），wait = 全员到齐才打得过，skip = 全员都打不过；
    走路的不是队里的人 / 出错返回 (None, "")。只有队长的判断算数：队员跟着队长走，不各自拿主意。"""
    try:
        import power as _PW
        mem = _B._lw_member(a)
        party = getattr(mem, "_party", None) if mem else None
        if party is None:
            return None, ""
        if mem is not party.leader:
            # 队员：队长 60 秒内判过「打得过、打过去」就跟着走，不自己按怪数拦下（否则队长过去了、队员停在后面）
            if time.time() - party.__dict__.get("_lw_go", 0) < 60:
                return "go", "队长已判在场的人打得过"
            return None, ""
        r = _PW.assess(mem, party, e, ents)
        strong = [o for o in r["mobs"] if _DOM_common_helpers._strong_mob(party, o, ents)]
        act = r["act"]
        # P598：06:13:30 pack 只含 10 码内 / 警戒圈内的怪，簇里 40 码内的 Yowler（25 级稀有）+ Redridge Alpha 没算进去，
        # 判「怪群 Redridge Mystic(19) 战力 0.5，打得过」，之后五人死。簇（e 周围 40 码）里有稀有 / 精英 / 高 ≥4 级的怪，或
        # 把簇内所有活的非灰怪都算上后战力超过在场的，就不「打过去」
        try:
            if e.get("pos"):
                _ids = {o.get("id") for o in r["mobs"]}
                _mn = _DOM_common_helpers._min_lvl(party)
                _cl = [o for o in ents if o.get("kind") == "creature" and o.get("alive", True)
                       and o.get("reaction") == "hostile" and o.get("pos") and o.get("id") not in _ids
                       and (o.get("level") or _mn) > _mn - 6
                       and _math.hypot(o["pos"][0] - e["pos"][0], o["pos"][1] - e["pos"][1]) <= 40]
                _cs = [o for o in _cl if o.get("elite") or _DOM_common_helpers._strong_mob(party, o, ents)
                       or (o.get("level") and _mn and o["level"] >= _mn + 4)]
                if _cs and not strong:
                    strong = _cs
                if _cl and act == "go" and not strong:
                    _plv = _PW.party_level(party)
                    _need = sum(_PW.mob_power(o, _plv) for o in r["mobs"] + _cl) * (1 + _PW.PACK_EXTRA * (len(r["mobs"]) + len(_cl) - 1)) * _PW.MARGIN
                    if _need > r["now"]:
                        act = "skip"
                        _INF.log_every(a, "p598_need", 60, f"[P598] 簇 40 码内另有 {len(_cl)} 只怪，合计战力 {_need:.1f} 超过在场 {r['now']:.1f}，不打过去")
                if _cs:
                    _INF.log_every(a, "p598_strong", 60, f"[P598] 簇 40 码内有高级 / 稀有 / 精英怪 {_cs[0].get('name')}（{_cs[0].get('level')} 级），不打过去")
        except Exception as ex598:   # noqa: BLE001
            _INF.log_every(a, "p598err", 600, f"[P598] 簇评估出错：{repr(ex598)[:80]}")
        if strong and act == "go":
            act = "skip"
        if act == "go":
            party._lw_go = time.time()
        elif act in ("skip", "wait") and e.get("pos"):
            _DOM_party_regroup._p836_note_swarm(party, (e["pos"][0], e["pos"][1]), f"{e.get('name')} 一带怪群 {r['txt']}")      # P836
        return act, r["txt"] + (f"；有高级 / 稀有怪 {strong[0].get('name')}" if strong else "")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(a, "lw_power_err", 600, f"[赶路战力] 评估出错：{repr(ex)[:100]}")
        return None, ""


def _avoid_pull_peek(m, party, e):
    """这只怪最近被判过「不拉」就不排分工（真正的判断仍在 hunt 里）。"""
    if T.mob_in_water(getattr(party.leader, "map", None), e.get("pos")):   # P610：水里的怪不排分工 / 集火
        _INF.log_every(party.leader.a, f"p610plan:{e.get('id')}", 120, f"[P610] 不排分工：{e.get('name')} 在 Lake Everstill 水里")
        return True
    if party.__dict__.get("_no_pull", {}).get(e.get("id"), 0) > time.time():   # P811：先不拉的怪不排分工
        return True
    return T.AVOID.get(e.get("id"), 0) > time.time()


def _opp_names(party):
    """队里未完成任务还要的怪名 → 任务名（20 秒缓存）。"""
    c = party.__dict__.get("_opp_names_c")
    if c and time.time() - c[0] < 20:
        return c[1]
    out = {}
    for x in party.members:
        for q in Q.quest_log(x):
            if q.get("status") != "incomplete" or q.get("id") in Q.SKIP_QUESTS:
                continue
            try:
                for kind, name, need, _a in Q.objective_targets(x, q):
                    if kind == "kill" and name and (need or 0) > 0:
                        out.setdefault(name, q.get("title"))
            except Exception:   # noqa: BLE001
                continue
    party._opp_names_c = (time.time(), out)
    return out


def _opp_target(m, party, ents=None, any_mob=False):
    """队长 OPP_R 码内、值得顺手打的任务怪（最近的）；没有返回 (None, None)。any_mob=True 时打得过的怪都算（P558：等人时用）。"""
    names = _opp_names(party)
    if any_mob:
        # P558：等人时不只打任务怪，眼前打得过的怪都打（后面仍过 _strong_mob / 水里 / 营地圈 / power.assess 的检查）
        if ents is None:
            ents = m.look(limit=60)
        names = dict(names)
        for _e in ents:
            if _e.get("name"):
                names.setdefault(_e["name"], "附近的怪")
    if not names:
        return None, None
    if ents is None:
        ents = m.look(limit=60)
    tried = party.__dict__.setdefault("_opp_tried", {})
    now = time.time()
    cands = [e for e in ents if e.get("name") in names and attackable(e) and (e.get("distance") or 999) <= _B.OPP_R
             and tried.get(e.get("id"), 0) < now and e.get("pos")]
    # P736：等人顺手打（any_mob）的「附近的怪」不选灰名怪（等级 ≤ 队伍最低 −5，没经验只塞背包）；自己背包 0 格也不打（掉的东西捡不了）。任务要的怪不受影响
    _g736, _full736 = None, False
    if any_mob:
        try:
            _lv736 = [x.level for x in party.members if x.level]
            _g736 = (min(_lv736) - 5) if _lv736 else None
            _full736 = m.bag_items().get("slots_free", 99) <= 0
        except Exception as _ex736:   # noqa: BLE001
            _INF.log_every(m.a, "p736err", 600, f"[P736] 检查出错：{repr(_ex736)[:100]}")
    for e in sorted(cands, key=lambda e: e.get("distance") or 999):
        try:
            if any_mob and names.get(e.get("name")) == "附近的怪":
                if _g736 is not None and (e.get("level") or 99) <= _g736:
                    _INF.log_every(m.a, f"p736:{e['id']}", 120, f"[P736] 等人顺手打不选 {e['name']}（{e.get('level')} 级）：≤ 队伍最低 {_g736 + 5} 级 −5（灰名，没经验）")
                    continue
                if _full736:
                    _INF.log_every(m.a, "p736full", 120, f"[P736] 等人顺手打不选 {e['name']}：{m.name} 背包 0 格，掉落捡不了")
                    continue
            try:      # P920（主 agent 2026-11-30 19:57）：19:44–19:49 等人顺手打选湖里的 Young Threshadon，Loch Modan 湖 3 人次死（2 溺水）；
                # 19:54 队长又被带下水。只在水里活动的怪（P839 名单 / InhabitType=2）、60 分钟内溺水 / 水中死亡点 150 码内的怪都不顺手打
                if e.get("name") in _B._p839_water_names():
                    _INF.log_every(m.a, f"p920w:{e['name']}", 120, f"[P920] 顺手打不选 {e['name']}：只在水里活动")
                    continue
                _dp920 = next((q for q in _DOM_common_helpers._p920_drown_pts() if _lib.dist(q, e["pos"]) <= _CONST.P920_R), None)
                if _dp920:
                    _INF.log_every(m.a, f"p920d:{e['id']}", 120, f"[P920] 顺手打不选 {e['name']}：离 60 分钟内水中死亡点 {[round(v) for v in _dp920]} 不到 {_CONST.P920_R} 码")
                    continue
            except Exception as ex920:   # noqa: BLE001
                _INF.log_every(m.a, "p920err", 300, f"[P920] 水中怪检查出错：{repr(ex920)[:80]}")
            if T.mob_in_water(m.map, e["pos"]):      # P610：水里的 Murloc 不顺手打（原来 WET_OK 圈内的怪不算在水里）
                _INF.log_every(m.a, f"p610opp:{e['id']}", 120, f"[P610] 顺手打不选 {e['name']}：在 Lake Everstill 水里")
                continue
            _h905 = _DOM_party_regroup._p905_hold(party, e["pos"], _CONST.P905_MOB_R)      # P905：怪群点 100 码内的怪不顺手打（任务怪 / 等人顺手打共用）
            if _h905:
                tried[e["id"]] = now + 60
                _INF.log_every(m.a, f"p905opp:{e['id']}", 60, f"[P905] 顺手打不选 {e['name']}：{_h905}")
                continue
            if _DOM_common_helpers._strong_mob(party, e, ents) or T.in_wet_nogo(m.map, e["pos"]) or _DOM_survival_death_retreat._in_camp_zone(m.map, e["pos"]):
                continue                     # P532：营地危险区（含山坡圈）里的怪不顺手打（原来只看 30 分钟内有没有死人）
            # P652：怪在高等级区 / _hz_ban / _bad_areas 圈内不顺手打（任务怪顺手打和等人顺手打共用），免得追进 26 级区被 _high_zone_guard 反复退回
            try:
                _why652 = None
                _ep = e["pos"]
                if any(b[2] > now and _lib.dist(_ep, (b[0], b[1])) <= (b[3] if len(b) > 3 else 400)
                       for b in party.__dict__.get("_hz_ban", [])):
                    _why652 = "在 _hz_ban 圈内"
                elif any(b[2] > now and _lib.dist(_ep, (b[0], b[1])) <= _area_r(b)
                         for b in party.__dict__.get("_bad_areas", [])):
                    _why652 = "在坏区圈内"
                else:
                    _al652 = _B._area_level(m.map, _ep[:2])
                    if _al652 is not None and _al652 >= _DOM_common_helpers.party_level(party) + _B.HIGH_ZONE_ABOVE:
                        _why652 = f"在高等级区（{_al652} 级）"
                if _why652:
                    tried[e["id"]] = now + 300
                    _INF.log_every(m.a, f"p652opp:{e['id']}", 120, f"[P652] 顺手打不选 {e['name']}：{_why652}")
                    continue
            except Exception as _ex652:   # noqa: BLE001
                _INF.log_every(m.a, "p652err", 600, f"[P652] 检查出错：{repr(_ex652)[:100]}")
            # P763：怪在静态危险圈（TRAIL_AVOID_ZONES，如 Bellygrub 圈）里，要求 ≥3 个活着的队员在队长 40 码内才顺手打
            try:
                if m.map == 0 and any(_lib.dist(e["pos"], c_) <= r_ for c_, r_ in _lib.TRAIL_AVOID_ZONES):
                    _n763 = sum(1 for x in party.members if x is m or (_lib.dist(x.pos, m.pos) <= 40 and x.st.get("life", {}).get("state", "alive") == "alive"))
                    if _n763 < 3:
                        tried[e["id"]] = now + 120
                        _INF.log_every(m.a, f"p763opp:{e['id']}", 120, f"[P763] 顺手打不选 {e['name']}：在危险圈内，队长 40 码内只有 {_n763} 人（需 ≥3）")
                        continue
            except Exception as _ex763:   # noqa: BLE001
                _INF.log_every(m.a, "p763oerr", 600, f"[P763] 检查出错：{repr(_ex763)[:100]}")
            # P797：顺手打触发前先做 P575 同款检查（队员离队长 >60 码 / 怪周围 ≥3 只就不触发），否则停下后 P575 又否决、赶路被反复打断、focus 被清空
            try:
                if not any_mob:
                    _far797 = [x.name for x in party.members if x is not m and x.pos and m.pos
                               and x.st.get("life", {}).get("state", "alive") == "alive" and _lib.dist(x.pos, m.pos) > P797_TEAM_R]
                    _n797 = 1 + sum(1 for o in _seen_ents(m) if T.hostile_alive(o) and o.get("id") != e.get("id") and o.get("pos")
                                    and (o.get("hp") or {}).get("pct", 100) == 100 and _lib.dist(o["pos"], e["pos"]) <= P575_NEAR_R
                                    and not T.sapped(o.get("id")))
                    if _far797 or _n797 >= 3:
                        tried[e["id"]] = now + P797_RETRY_S
                        _INF.log_every(m.a, f"p797:{e['id']}", 60, f"[P797] 顺手打不选 {e['name']}：" +
                                  (f"{'、'.join(_far797[:3])} 离队长 >{P797_TEAM_R} 码" if _far797 else f"周围共 {_n797} 只") +
                                  f"，{P797_RETRY_S} 秒内不再试，不打断赶路")
                        continue
            except Exception as _ex797:   # noqa: BLE001
                _INF.log_every(m.a, "p797err", 600, f"[P797] 检查出错：{repr(_ex797)[:100]}")
            import power as _PW
            if _PW.assess(m, party, e, ents)["act"] != "go":
                continue
        except Exception:   # noqa: BLE001
            continue
        return e, names[e["name"]]
    return None, None


def _opp_hunt(m, party):
    """leader_tick 最前面：赶路中（或 _walk 刚因为看到任务怪停下）就过去打。做了返回 True。"""
    if m is not party.leader or party.cleanup or party.target or m.st.get("combat") \
            or any((x.st.get("combat") for x in party.members)):
        return False
    if time.time() - party.__dict__.get("_opp_t", 0) < _CONST.OPP_EVERY_S:
        return False
    party._opp_t = time.time()
    e, title = _opp_target(m, party)
    if not e:
        return False
    party.__dict__.setdefault("_opp_tried", {})[e["id"]] = time.time() + _CONST.OPP_RETRY_S
    _INF.log_every(m.a, f"opp:{e['id']}", 60, f"[顺手打] {round(e.get('distance') or 0)} 码外有 {e['name']}（{e.get('level')} 级，"
                                        f"[{title}] 要的），全队打得过，先过去杀掉")
    return _DOM_questing_quests.hunt(m, party, e) or True


def _lt_work_grind(m, party):  # _lt_work 第 6 段（原语句 59–70），返回 True = 接管本 tick
    _ctx = party._ltc
    # 4) no quest work: grind mobs near our level
    if time.time() - getattr(party, "_revisit_t", 0) > 120:
        party._revisit_t = time.time()
        if R.revisit(party) is not None:             # 路线前面还有被跳过的同级任务：回头去做，不刷怪
            return True
    # P19：刷怪等级按队伍最低等级算。优先打 glv-1 … glv+2 的怪（低 2 级以上的怪经验只有同级的六成）；
    # 附近没有时先去 GRIND_TRIP 码内已知的同级刷怪点，找不到才退回 glv-3 … glv+1
    _ctx.glv = min(x.level for x in party.members)
    _now = time.time()
    # P105 第 2 条：暂不拉 / 走近几次够不着的怪（T.AVOID）不算「刷怪点附近有 N 只同级怪」，不然队长一直不换点
    near = [e for e in _ctx.ents if attackable(e) and e["distance"] < 60 and T.AVOID.get(e.get("id"), 0) < _now]
    _ctx.good = [e for e in near if _ctx.glv - 1 <= (e.get("level") or 0) <= _ctx.glv + 2]
    _ctx.low = [e for e in near if _ctx.glv - 3 <= (e.get("level") or 0) <= _ctx.glv + 1]
    if _DOM_movement_travel._idle_hearth(m, party, _ctx.needs):                        # P105 第 3 条
        return True
    if _ctx.good and (not _ctx.needs or random.random() < 0.5):
        return _DOM_common_helpers._took(_DOM_questing_quests.hunt(m, party, T.pick_target(_ctx.good, _ctx.ents, m.pos)))
    _ctx.bad = party.bad_spots
    ra0 = party.route_area
    _ctx.stuck_needs = bool(_ctx.needs) and not (ra0 and ra0.get("x") is not None)
    if _ctx.stuck_needs:
        # P82 第 3 条：focus 任务的需求点都走不到 / 不在本区（B 00:01 起 focus 成 Dun Morogh 的
        # Protecting the Herd，15 分钟在 Thelsamar「全队探索」20 多次、0 战斗）：照无任务的规则去刷本区同级怪
        _INF.log_every(m.a, f"stuckneeds:{_ctx.qid}", 300, f"任务 {_ctx.qid} 的需求点都走不到，先刷本区同级怪，不原地探索")
        # P212：19:02 炉石回 Goldshire 后，focus 是 Westfall 的 Poor Old Blanchy（Sack of Oats 是物体，world / anchor / DB 点都 0），
        # 补落后任务又轮流选别的 Westfall 任务，11 分钟全队在 Elwynn 探索 + 打 5–6 级 Kobold，路线（Westfall 步骤）一直没机会走。
        # focus 任务的目标离队伍 >1000 码（或查不到）：停这个 focus 20 分钟，让路线接管赶路
        try:
            _dq = _DOM_questing_quests._quest_near_dist(m, _ctx.qid) if _ctx.qid else None
            # 用户 2026-11-25：force 指令每 tick 解除 skip_focus，这里又停 20 分钟，12:01–12:04 刷了 1200 多行。指令点名的任务不停
            if _ctx.qid and (_dq is None or _dq > 1000) and party.skip_focus.get(_ctx.qid, 0) < time.time() \
                    and not _DOM_questing_quests._forced_order(party, _ctx.qid):
                party.skip_focus[_ctx.qid] = time.time() + 1200
                party.focus = None
                _INF.log_every(m.a, f"p212:{_ctx.qid}", 300,
                          f"[P212] 任务 {_ctx.qid} 的需求点走不到、目标{'位置不明' if _dq is None else f' {round(_dq)} 码外'}，"
                          f"这个 focus 停 20 分钟，让路线带队伍赶过去")
                return True
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "p212err", 600, f"[P212] 判断出错：{repr(ex)[:100]}")
    return False


def _ft_puller(m, party):  # follower_tick 第 5 段（语句 4–4），返回 True = 接管本 tick
    if T.puller_tick(m, party):
        return True
    return False


def _ft_pull_wait(m, party):  # follower_tick 第 6 段（语句 5–5），返回 True = 接管本 tick
    if getattr(party, "pulling", None) and m.cls in T.MELEE:
        if time.time() - getattr(party, "pulling_t", 0) > 20:
            party.pulling = None                          # stale pull flag: never block melee
        else:
            time.sleep(0.8)                               # 近战等远程把怪拉过来
            return True
    return False


def _ft_rest_target(m, party):  # _ft_rest 第 2 段（原语句 6–9），返回 True = 接管本 tick
    _ctx = m._ftc
    # P34：集火目标不在自己视野里（离队长太远）或已被标为够不到时不去打它，先回队长身边，
    # 否则 fight 立刻返回失败，每几秒循环一次，整小时不打怪也不追队长
    _ctx.tgt_ok = bool(party.target) and not T.is_bad(party.target) and any(
        e["id"] == party.target and e.get("alive", True)
        and not (T.mob_in_water(m.map, e.get("pos")) and not m.st.get("combat")) for e in _ctx.ents)   # P610：没在战斗时不跟去打水里的集火目标
    if party.target and not _ctx.tgt_ok:
        _INF.log_every(m.a, f"tgtgone:{party.target}", 60, "看不到队长的集火目标，先回队长身边")
    if _DOM_party_regroup._split_tick(m, party, _ctx.ents, _ctx.lp):
        return True
    if _ctx.tgt_ok:
        # 集火：全队只打队长指定的这一只；远程等近战先贴上怪再出手
        if m.cls not in C.MELEE_CLASSES and any(x.cls in C.MELEE_CLASSES for x in party.members):
            if not _DOM_party_regroup.wait_engaged(m, party, party.target):
                return True
        m.fight(party.target, timeout=40)
        m.loot_nearby(30)
        return True
    return False


def _ft_rest_watch(m, party):  # _ft_rest 第 3 段（原语句 10–11），返回 True = 接管本 tick
    _ctx = m._ftc
    # 用户 2026-11-21 战场观察：没有能打的集火目标时，看 60 码内敌对怪各自在打谁、主坦克在打谁，
    # 有人被打就过去帮（原来队长在打、没设集火目标时队员只是站着等 0.5 秒）
    try:
        import watch as _W
        _pa = _W.pick_assist(m, party, _ctx.ents)
    except Exception as ex:   # noqa: BLE001
        _pa = None
        _INF.log_every(m.a, "watch_err", 300, f"[观察] 出错：{repr(ex)[:100]}")
    if _pa:
        _pe, _why = _pa
        _INF.log_every(m.a, f"watch:{_pe['id']}", 20, f"[观察] {_why}（{round(_pe.get('distance', 0))} 码）")
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        m.fight(_pe["id"], timeout=40)
        m.loot_nearby(30)
        return True
    return False


def _ft_rest_combat_wait(m, party):  # _ft_rest 第 4 段（原语句 12–13），返回 True = 接管本 tick
    _ctx = m._ftc
    def _fighting(x):        # combat flag can be stale — require a real attacker close by
        return x.st.get("combat") and any((a.get("distance") or 99) <= 40 for a in x.st.get("attacker_details") or [])
    if _fighting(m) or _fighting(_ctx.leader):
        if getattr(m, "_following", True):
            m.a.call("stop_follow")                    # 战斗中不跟随
            m._following = False
        time.sleep(0.5)
        return True
    return False


def _our_names():
    s = set()
    for p in _B._PARTY_OF_LEADER.values():
        s.update(x.name for x in getattr(p, "members", []) or [])
    return s


def _healer_down(party):
    """P130 第 2 条：队里有专职治疗（T.HEALERS，牧师），但他们都是尸体 / 灵魂。"""
    hs = [x for x in party.members if x.cls in T.HEALERS]
    return bool(hs) and all((x.st.get("life") or {}).get("state", "alive") != "alive" for x in hs)


def _no_healer(party):
    # P130 第 2 条：18:19 A 的牧师死后，队长（圣骑，也在 C.HEALS 里）照常「过去帮忙」三次，18:21 死在 Riverpaw 营地。
    # 专职治疗是尸体 / 灵魂时按没有治疗处理（密度上限 1、不过去帮密集点里的人、选怪走无治疗规则）
    return not any(x.cls in C.HEALS for x in party.members) or _healer_down(party)


def _near_dense(m, party, p, view=None):
    """P125：p 在刚被选点跳过的密集点 DENSE_EXCL_R 码内，或 p 自己 CROWD_R 码内的敌对怪超过上限
    （没有治疗 1、有治疗 2，同 P110）时，返回原因字符串；否则返回 None。"""
    now = time.time()
    for d in party.__dict__.get("_dense_spots", []):
        if now - d[2] < _B.DENSE_KEEP_S and _lib.dist(p, d) <= _B.DENSE_EXCL_R:
            return f"离跳过的密集点 {[round(d[0]), round(d[1])]} {round(_lib.dist(p, d))} 码"
    lim = 1 if _no_healer(party) else 2
    try:
        c = _DOM_party_regroup._spot_crowd(m, p, view=view)
    except Exception:   # noqa: BLE001
        return None
    if c > lim:
        return f"{_B.CROWD_R} 码内{'视角锥里' if view else ''} {c} 只，{'没有治疗' if lim == 1 else '有治疗'}上限 {lim}"
    return None


def _p970_hot(m, pos, why=""):
    """P970：(-10815,1324) Riverpaw 营 24h 死 3 人次，每次都被 P665 / P723 判「怪低级、战力够」放行还手，却被 3 只同时围。
    pos 100 码内 60 分钟已有 ≥2 人次死亡（通用判，不是单点规则）→ True，调用方不放行就地还手（走原撤退 / 赶路绕行）。出错返回 False。"""
    try:
        n = _DOM_common_helpers._recent_deaths_near(pos[0], pos[1], _CONST.P970_WIN, _CONST.P970_R)
        if n >= 2:
            _INF.log_every(m.a, "p970hot", 60, f"[P970] {round(pos[0])},{round(pos[1])} 100 码内 4 小时已死 {n} 人次，{why}不放行就地还手（4 小时无新增死亡自动解除）")
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p970err", 300, f"[P970] 死亡圈判断出错：{repr(ex)[:80]}")
    return False


def _p665_single_go_agent(a, st):
    """P665：lib.attacked 只有 agent，这里找到对应队员和队伍再判断。"""
    try:
        for p in list(_B._PARTY_OF_LEADER.values()):
            for x in p.members:
                if x.a is a:
                    return _DOM_common_helpers._p665_single_go(x, p, st)
    except Exception:   # noqa: BLE001
        pass
    return False


def _seen_ents(m):
    """watch 记下的最近一次 look（3 秒内），没有就重新 look。"""
    s = getattr(m, "_seen", None)
    if s and time.time() - s[0] < 3:
        return list(s[1].values())
    return m.look(limit=60)


def _p575_gate(m, party, e):
    """P575：返回 True = 这一刻不拉（调用方 sleep 后重选）。只在没人在战斗时生效（战斗中换目标不等）。
    shortcut: 蓝 / 血不足只等不催（队友自己的 rest 阈值是 55/35，等 60 秒封顶），要催队友吃喝需改 rest 阈值，另做。"""
    try:      # P705：真撤退令有效时不拉怪（True = 不拉，调用方 sleep 后重选）
        import watch as _W705
        _src705 = _W705.retreat_source(m)
        if _src705:
            _INF.log_every(m.a, "p705pull", 20, f"[P705] 撤退令有效（{_src705}），不拉 {e.get('name')}")
            return True
    except Exception:   # noqa: BLE001
        pass
    try:
        ep = e.get("pos")
        if not ep or any(x.st.get("combat") for x in party.members):
            return False
        now = time.time()
        floor = (_DOM_common_helpers._min_lvl(party) or 0) - 8
        adds = [o for o in _seen_ents(m) if T.hostile_alive(o) and o.get("id") != e.get("id") and o.get("pos")
                and (o.get("hp") or {}).get("pct", 100) == 100 and _lib.dist(o["pos"], ep) <= P575_NEAR_R
                and not T.sapped(o.get("id")) and (o.get("level") or 99) > floor]
        # 用户 2026-11-27：按拉怪站位看向目标的视角锥数连带怪，左右两侧分开站的不算扎堆（贴身 10 码内的照算）
        _o575 = _pull_origin(m.pos, ep)
        _side = [o for o in adds if not _DOM_common_helpers._cone_hit(_o575, ep, o["pos"])]
        adds = [o for o in adds if _DOM_common_helpers._cone_hit(_o575, ep, o["pos"])]
        n = 1 + len(adds)
        # P798：锥外两侧的同种怪不算扎堆，但锥内 + 同种锥外合计 ≥4 只（社交仇恨一只带全簇）就按 n≥3 处理
        _side_same798 = []
        try:
            _side_same798 = [o for o in _side if o.get("name") == e.get("name")]
            if n < 3 and n + len(_side_same798) >= 4:
                _INF.log_every(m.a, f"p798n:{e.get('id')}", 60,
                          f"[P798] {e.get('name')} 锥内 {n} 只 + 锥外同种 {len(_side_same798)} 只 ≥4，按 ≥3 只处理（先控一只或换簇）")
                n = 3
        except Exception as _ex798:   # noqa: BLE001
            _INF.log_every(m.a, "p798err", 600, f"[P798] 合计数怪出错：{repr(_ex798)[:80]}")
        # A1/A2：人到齐、血蓝够才开下一波；最多等 P575_WAIT_S 秒，过了放行 2 分钟不再等
        if now < party.__dict__.get("_p575_pass", 0):
            pass
        else:
            lp = party.leader.st.get("pos")
            bad = []
            for x in party.members:
                st = x.st or {}
                try:      # P1011：队长在副本 map 36、队员在 map 0 时按跨图坐标算出离队长 11159 码，每次拉怪等满 60–120 秒；不同图的人不计入 P575 / P798 拉怪门
                    if _DOM_party_regroup._p1011_xmap_note(party.leader, x, "[P575][拉怪]"):
                        continue
                except Exception:   # noqa: BLE001
                    pass
                if (st.get("life") or {}).get("state", "alive") != "alive":
                    bad.append(f"{x.name} 阵亡/跑尸")
                    continue
                p = st.get("pos")
                if lp and p and _lib.dist((p["x"], p["y"]), (lp["x"], lp["y"])) > _B.P575_TEAM_R:
                    bad.append(f"{x.name} 离队长 {round(_lib.dist((p['x'], p['y']), (lp['x'], lp['y'])))} 码")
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
                        _lib.log(m.a, f"[P957][拉怪] 重置等待计时（上次进入距今 {round(now - (_last957 or now))} 秒，新阵亡 {sorted(_d957 - _old957)}），"
                                 f"原已等 {round(now - party.__dict__['_p575_t0'])} 秒")
                        party.__dict__["_p575_t0"] = now
                    party._p575_last = now
                    party._p575_dead = _d957
                except Exception as _ex957:   # noqa: BLE001
                    _INF.log_every(m.a, "p957err", 600, f"[P957] 重置计时出错：{repr(_ex957)[:80]}")
                t0 = party.__dict__.setdefault("_p575_t0", now)
                if now - t0 < _B.P575_WAIT_S:
                    _INF.log_every(m.a, "p575wait", 20, f"[P575][拉怪] 先不拉 {e['name']}：{'、'.join(bad[:3])}，"
                                                   f"已等 {round(now - t0)} 秒（上限 {_B.P575_WAIT_S}）")
                    return True
                # P798：队员仍远（>P575_TEAM_R）时，只有 n==1 且锥外无怪的单拉才放行 2 分钟；
                # 带连带怪的先再等 P798_EXTRA_S 秒（队员追上来），仍不到才放行 30 秒（原则 2：等待要有上限）
                _pass_s798 = 120
                try:
                    _far798 = [b for b in bad if "离队长" in b]
                    if _far798 and (n > 1 or _side):
                        if now - t0 < _B.P575_WAIT_S + _B.P798_EXTRA_S:
                            _INF.log_every(m.a, "p798wait", 20,
                                      f"[P798][拉怪] {e['name']} 周围共 {n} 只（锥外 {len(_side)}），{'、'.join(_far798[:3])}，"
                                      f"不放行，续等到 {_B.P575_WAIT_S + _B.P798_EXTRA_S} 秒（已 {round(now - t0)}）")
                            return True
                        _pass_s798 = 30
                except Exception as _ex798b:   # noqa: BLE001
                    _INF.log_every(m.a, "p798err2", 600, f"[P798] 续等出错：{repr(_ex798b)[:80]}")
                party._p575_pass = now + _pass_s798
                if _pass_s798 != 120:
                    _lib.log(m.a, f"[P798][拉怪] 续等 {_B.P798_EXTRA_S} 秒队员仍远（{'、'.join(bad[:3])}），只放行 {_pass_s798} 秒（原 2 分钟）")
                else:
                    _lib.log(m.a, f"[P575][拉怪] 等了 {round(now - t0)} 秒仍有 {'、'.join(bad[:3])}，放行 2 分钟不再等")   # P957：写实际秒数
            party.__dict__.pop("_p575_t0", None)
            party.__dict__.pop("_p575_last", None)   # P957
            party.__dict__.pop("_p575_dead", None)
        _INF.log_every(m.a, f"p575n:{e['id']}", 120,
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
        if cnt < _B.P575_REJ_MAX:
            rej[key] = (cnt + 1, t_first)
            T.AVOID[e["id"]] = now + 120
            _lib.log(m.a, f"[P575][拉怪] {e['name']} 周围共 {n} 只，不在簇中间开怪，换别的目标（第 {cnt + 1}/{_B.P575_REJ_MAX} 次）")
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
                    _lib.log(mage.a, f"[P575][拉怪] 开怪前先变形 {a['name']}（共 {n} 只），再拉 {e['name']}")
                else:
                    _INF.log_every(mage.a, "p575poly", 60, f"[P575][拉怪] 变形 {a['name']} 没放出来（距 {round(a.get('distance') or 0)} 码），照常拉")
            finally:
                mage.lock.release()
        else:
            _INF.log_every(m.a, "p575nocc", 120, f"[P575][拉怪] 没有可用的开怪前控制（法师/目标免疫），共 {n} 只，照常拉")
        return False
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p575_err", 600, f"[P575] 开怪前检查出错：{repr(ex)[:80]}")
        return False


def _hunt_raw_pp(m, party, e):  # 原来叫 hunt，被第 13338 行的同名包装覆盖；包装通过这个名字调它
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
        if spots and _lib.dist(spots[-1][0], m.pos) <= 30:
            spots[-1] = (spots[-1][0], party._hunt_t)
        else:
            spots.append(((m.pos[0], m.pos[1]), party._hunt_t))
        party._hunt_spots = spots[-60:]
    except Exception:   # noqa: BLE001
        pass
    _lib.log(m.a, f"集火 {e['name']} (lv{e.get('level')}, {e['distance']}码)")
    try:
        if not e.get("hp") or (e.get("hp") or {}).get("pct", 100) == 100:
            try:                                          # 开打前：盗贼潜行闷棍目标旁边的人形怪
                sid = T.rogue_sap(party, e, m.look(limit=40))
                if sid:
                    party.claimed.add(sid)
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "sap_err", 600, f"闷棍出错：{repr(ex)[:80]}")
        if m.cls in T.MELEE and T.choose_puller(party) is not None:
            T.pull(m, party, e)                           # 远程 DPS 先拉；没有远程 DPS 时坦克自己拉
        if m.cls not in C.MELEE_CLASSES and any(x.cls in C.MELEE_CLASSES for x in party.members):
            _DOM_party_regroup.wait_engaged(m, party, e["id"], timeout=15)   # let the melee pull first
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


def _fight(self, eid, timeout=75):
    return T.fight(self, eid, timeout, party=getattr(self, "_party", None))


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


def _cast_stats(self, name, target=None):
    ok = _B._M._raw_cast(self, name, target)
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


def _p628_alt(m, party, tx, ty, att):
    """P628：07/19:23 撤退点 (-9182,-2195) 连续两段走不动后没有备选，3 人在原地被打死。
    撤退点走不到时：记 30 分钟「走不到」→ 朝反方向找 ≥100 码的干净点走（过 _p639_bad 含走不到记忆 / _p639_reach）→ 没有就原地脱离技能 + 背离攻击者。"""
    try:
        _DOM_movement_travel._p628_note(m, tx, ty)
        ang0 = _math.atan2(m.pos[1] - ty, m.pos[0] - tx)           # 背离撤退点的方向
        lv = _DOM_common_helpers.party_level(party) if party is not None else (m.level or 1)
        best = None
        for dd in P628_ALT_D:
            for deg in (0, 40, -40, 80, -80):
                a = ang0 + _math.radians(deg)
                px, py = m.pos[0] + _math.cos(a) * dd, m.pos[1] + _math.sin(a) * dd
                if _DOM_survival_death_retreat._p639_bad(m, (px, py)) or _DOM_party_regroup._near_strong_spot(party, (px, py), _B.STRONG_SPOT_R2):
                    continue
                al = _B._area_level(m.map, (px, py))
                if al is not None and al >= lv + _B.HIGH_ZONE_ABOVE:
                    continue
                if _DOM_movement_travel._p639_reach(m, (px, py)):
                    best = (px, py, dd, deg)
                    break
            if best:
                break
        if best:
            _INF.log_every(m.a, "p628alt", 20, f"[P628] 撤退点 {[round(tx), round(ty)]} 走不到（记 30 分钟），改撤反方向 {best[2]} 码的点 "
                                          f"{[round(best[0]), round(best[1])]}（转 {best[3]}°）")
            m.a._no_attack_until = time.time() + 15
            _p533_goal(m.a, best[0], best[1])
            _B.goto(m.a, best[0], best[1], m.pos[2], tol=8, timeout=15, max_legs=2)
            return True
        _INF.log_every(m.a, "p628none", 20, f"[P628] 撤退点 {[round(tx), round(ty)]} 走不到且找不到备选点，原地脱离技能 + 背离攻击者")
        if att:
            _DOM_survival_death_retreat._p576_escape(m, att, hold_ok=False, party=party)
            return bool(_DOM_survival_death_retreat._p357_back_off(m, party, att, (0, tx, ty)))
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p628err", 300, f"[P628] 备选撤退出错：{repr(ex)[:100]}")
    return False


def _area_r(a):
    """_bad_areas 条目的半径：P86 重开的大片带第 4 个元素，旧条目用 AREA_AVOID。"""
    return a[3] if len(a) > 3 else _B.AREA_AVOID


def _full_present(party):
    """P577：队伍满员（≥5 人）且全员活着。"""
    try:
        return len(party.members) >= 5 and all(party._alive(x) for x in party.members)
    except Exception:   # noqa: BLE001
        return False


def _p577_names(qid):
    g = Q.guide().get(qid) or {}
    names = []
    for o in g.get("objectives") or []:
        if o.get("type") == "collect":
            names += [s["name"] for s in (o.get("sources") or []) if s.get("kind") == "kill_loot" and s.get("name")]
        elif o.get("target"):
            names.append(o["target"])
    return names


def _overcap_near(map_id, pt, cap, r=100):
    """P78 第 3 条：pt 周围 r 码内 MinLevel > cap 的 DB 刷新点 [(name, MinLevel), ...]。按 10 码格子缓存。
    稀有怪（Rank 2/4，如 Foe Reaper 4000、Vultros）不计：几个候选点同时只刷一只，按点数算会把
    Rusty Harvest Golem 真正的刷新点 (-9985,1092) 也挡掉；稀有怪的危险由 _avoid_death_trips 管。
    P80：只数敌对怪，友方阵营和有 NPC 功能（NpcFlags≠0，商人/任务/训练师/灵魂医者）的不算。"""
    key = (map_id, round(pt[0] / 10), round(pt[1] / 10), cap, r)
    if key not in _B._OVERCAP_CACHE:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT t.name, t.MinLevel, c.position_x, c.position_y FROM creature c "
                "JOIN creature_template t ON t.entry = c.id WHERE c.map = ? AND t.MinLevel > ? "
                f"AND t.Rank NOT IN (2, 4) AND t.NpcFlags = 0 AND t.Faction NOT IN ({_B._FRIENDLY_SQL}) "
                "AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ?",
                (map_id, cap, pt[0] - r, pt[0] + r, pt[1] - r, pt[1] + r)).fetchall()
            _B._OVERCAP_CACHE[key] = [(n, lo) for n, lo, x, y in rows
                                   if (x - pt[0]) ** 2 + (y - pt[1]) ** 2 <= r * r]
        except Exception:   # noqa: BLE001
            _B._OVERCAP_CACHE[key] = []
    return _B._OVERCAP_CACHE[key]


def _roamer_near(map_id, pt, lvl):
    """P80 第 2 条：MinLevel ≥ lvl 的非稀有敌对怪，刷新点在 pt 的「spawndist + ROAMER_PAD」码内就返回
    (name, MinLevel)。23:16 A 在 Young Goretusk 刷新点被 19 级 Dust Devil（(-10351,1115) 游荡 45 码）
    打出 3 次团灭，只有 1 只，≥3 个才挡的规则挡不住。"""
    key = (map_id, round(pt[0] / 10), round(pt[1] / 10), lvl)
    if key not in _B._ROAMER_CACHE:
        import sqlite3
        hit = None
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            R = 150
            for n, lo, x, y, sd in db.execute(
                    "SELECT t.name, t.MinLevel, c.position_x, c.position_y, c.spawndist FROM creature c "
                    "JOIN creature_template t ON t.entry = c.id WHERE c.map = ? AND t.MinLevel >= ? "
                    f"AND t.Rank = 0 AND t.NpcFlags = 0 AND t.Faction NOT IN ({_B._FRIENDLY_SQL}) "
                    "AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ?",
                    (map_id, lvl, pt[0] - R, pt[0] + R, pt[1] - R, pt[1] + R)):
                if _math.dist((x, y), pt[:2]) <= (sd or 0) + _B.ROAMER_PAD:
                    hit = (n, lo)
                    break
        except Exception:   # noqa: BLE001
            hit = None
        _B._ROAMER_CACHE[key] = hit
    return _B._ROAMER_CACHE[key]


def _priest_heal_only(self, eid):
    """牧师（队伍治疗）不输出的情况，返回原因，否则 None：
    ① 目标或任何在打队伍的怪是精英（rank 不是 normal）；② 同时有 ≥2 只怪在打队伍（团队作战）。
    牧师单刷 / 队里只有他一人时照常输出。"""
    if self.cls != "priest":
        return None
    pm = getattr(self, "_party", None)
    if not pm or len([x for x in pm.members if _DOM_survival_death_retreat._alive(x)]) < 2:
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
        _INF.log_every(self.a, "heal_only", 60, f"[治疗专注] {_ho}，牧师只治疗不输出，留蓝给治疗")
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
                            _INF.log_every(self.a, "p188_inst", 60, f"[读条] 目标 {_te.get('name')} {_why}，{name} 读不完，改放瞬发 {_inst}")
                            C.mark_cast(self, _inst, _isp, 8, eid, now)
                            return
                    _INF.log_every(self.a, "p188_skip", 60, f"[读条] 目标 {_te.get('name')} {_why}，不起 {name}（{_ct:.1f} 秒）读条，"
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
                            _INF.log_every(self.a, "p188_switch", 60, f"[读条] 换去打 {_nx.get('name')}（也在打队友，活得过 {name} 的读条）")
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
                    _INF.log_every(self.a, "p150_gone", 60,
                              f"cast failed: {name} (invalid target)")
                    _INF.log_every(self.a, "p150_gone2", 120,
                              f"[重选目标] {name} 返回 invalid target，目标 #{eid} 已不在视野里，放弃它，下一 tick 重选")
                    cd = self.__dict__.setdefault("_cd", {})
                    cd[name] = now + 1.0
                    fails.pop(name, None)
                    return
                try:
                    self.a.call("target", target=eid)
                    ok = self.cast(name, tgt)
                    _INF.log_every(self.a, "p148_retarget", 120,
                              f"[重选目标] {name} 返回 invalid target，先 target 再重试：{'成功' if ok else '仍失败'}")
                    if not ok:
                        _INF.log_every(self.a, "p150_fail", 60, f"cast failed: {name} (invalid target)")
                        self._p150_bad = (eid, now + 6.0)       # 6 秒内这个目标直接放弃，让 hunt 重选
                        _INF.log_every(self.a, "p150_diag", 300,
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
                    _lib.log(self.a, f"[施法失败] {name} 连续 3 次失败，暂停 10 秒；主手={mh} "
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
                _cdiag.on_interrupted(self, e[len("cast failed: "):-len(" (interrupted)")], time.time(), _lib.log)
            except Exception as ex:   # noqa: BLE001
                _lib.log(self.a, f"[读条诊断] 出错：{repr(ex)[:80]}")
            continue
        if not (isinstance(e, str) and e.startswith("cast failed: ") and "(code " in e):
            continue
        sk = e[len("cast failed: "):].split(" (code ")[0]
        if "(code 57 " in e:
            _DOM_movement_travel._stuck_mount_check(self)
        # api 0.0.1.001895 起 code 26 会直接说明原因，如 "main-hand weapon is broken (0 durability - repair it)"
        if "broken" in e or "0 durability" in e:
            if not getattr(self, "_repair_now", False):
                _lib.log(self.a, "主手武器坏了（耐久 0），需要尽快修理")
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
            _lib.log(self.a, f"[施法失败] {e[13:70]} 反复出现，暂停 10 秒；主手={mh} "
                        f"{pw.get('type')}={pw.get('cur', pw.get('pct'))} 装备槽={list(slots)[:8]}")
        except Exception:   # noqa: BLE001
            pass
    return evs


def cast_time(name, rank):
    t = _B.CAST_TIME.get(name)
    if not t:
        return 0
    try:
        r = int(str(rank or "1").split()[-1])
    except ValueError:
        r = 1
    return t.get(r) or t[max(t)]


def _mate_fight(a, p):
    """lib._walk 每 1.2 秒问一次：走路的这个人身边 MATE_ASSIST_R 码内有没有队友正在被（不是高级 / 稀有的）怪打。
    只看各人线程已经读到的缓存状态，不额外调接口。"""
    try:
        me = party = None
        for pt in _B._PARTY_OF_LEADER.values():
            for x in pt.members:
                if x.a is a:
                    me, party = x, pt
        if me is None or me.st.get("swimming") or _DOM_common_helpers.res_sick_left(me) > 0:
            return False
        # P168(c)：08:38 Linyeshthree 释放灵魂后仍写「停下来协助」；整队在 Murloc 营地 3 分钟 8 死。
        # 鬼魂 / 阵亡的人不协助；身边已有 ≥2 人 hp<50%（或有人倒地）、或围攻的敌人合计 ≥5 只时也不协助（去协助只是多送一个）
        if not _DOM_survival_death_retreat._alive(me):
            return False
        # P960 重开：冲入口中赶路不停下协助队友（_dash_until 原来没人读，21:26 四个人被 P569 协助例外拖停 27 秒）
        try:
            _ep960 = _DOM_questing_quests._p960_dash_ep(party)
            if _ep960 and _lib.dist(p, _ep960) <= _B.P960_DASH_FAR and getattr(me.a, "_dash_until", 0) > time.time() - 30:
                _INF.log_every(me.a, "p960_noassist", 20, "[P960] 冲入口中，赶路不停下协助队友")
                return False
        except Exception:   # noqa: BLE001
            pass
        # P199：16:27:30 [P190] 喊撤后战士撤退途中 3 次「赶路时看到身边的队友在战斗，停下来协助」被打断，
        # 撤退点没走到（离 81 码），13 秒后死亡。撤退中（队长喊撤后 15 秒内，party._retreat 未过期）不协助
        _rt199 = getattr(party, "_retreat", None)
        if _rt199 and time.time() < _rt199[0]:
            _INF.log_every(me.a, "p199_noassist", 20, "[P199] 撤退中，不停下协助队友，先撤到撤退点")
            return False
        # P662：01:51:17 a5 P515 判打不过撤退（_no_attack_until 已设），同秒 [P569][P341] 仍「停下协助」被盖掉撤退，01:51:52 死。
        # 自己的撤退令（_no_attack_until / _retreat_goal 未走到）有效时同样不协助（P657 retreat_active，同 P623 路径的出口）
        try:
            import watch as _W662
            if _W662.retreat_active(me):
                _INF.log_every(me.a, "p662_noassist", 20, "[P662] 自己的撤退令有效，赶路不停下协助队友（含 P569 / P341 例外）")
                return False
            if _W662.party_retreat_active(me, party):      # P904：18:20:44 a5 赶路停下协助，队长喊的撤不算自己的撤退令
                _INF.log_every(me.a, "p904_noassist", 20, "[P904] 队长喊的全队撤退令有效，赶路不停下协助队友（含 P569 / P341 例外）")
                return False
        except Exception:   # noqa: BLE001
            pass
        # P314：自己在营地危险区内且 30 分钟内这一带已有人死过：不停下协助（怪少也不协助），先走出方框
        try:
            _h314 = _DOM_survival_death_retreat._camp_hot(0, (p[0], p[1]))
        except Exception:   # noqa: BLE001
            _h314 = 0
        # P947：死亡矿井入口营（Moonbrook）里全队挤在营里，「先走出方框」没人真走出去，反而把正在打的队友丢下
        # （14:36–14:43 反复刷、14:35:40 牧师落单死）。队伍最低 <27 级、入口 400 码内、被打的队友就在 40 码内时不拦协助
        # （后面 P168 的倒地 / 围攻 ≥5 只护栏照旧生效）；≥27 级或离入口 >400 码即解除
        try:
            if _h314 and me.map == 0 and _lib.dist(p, (-11208.7, 1673.5)) <= 400 and _DOM_common_helpers._min_lvl(party) < 27:
                _near947 = [x for x in party.members if x is not me and x.st.get("combat") and x.st.get("pos")
                            and (x.st.get("life") or {}).get("state", "alive") == "alive"
                            and _lib.dist(p, (x.st["pos"]["x"], x.st["pos"]["y"])) <= 40]
                if _near947:
                    _INF.log_every(me.a, "p947assist", 30, f"[P947] 入口营内，{_near947[0].name} 在 40 码内被打，不按 P314 丢下队友，照常协助判断")
                    _h314 = 0
        except Exception:   # noqa: BLE001
            pass
        try:      # P948：入口营清路（_p948_stay）时 P314「先走出方框」关闭，队员改向坦克靠拢（follower_tick 包装），不丢下被打的队友
            if _h314 and _DOM_party_regroup._p948_stay_on(party) and _DOM_party_regroup._p948_scope(me, party):
                _h314 = 0
        except Exception:   # noqa: BLE001
            pass
        if _h314 and not _p557_mate_pinned(me, party):   # P557：队友被打且全队打得过时，营地危险区不拦协助
            _INF.log_every(me.a, "p314_noassist", 30, f"[P314] 在营地危险区内（30 分钟内已死 {_h314} 人次），不停下协助，先走出方框")
            return False
        _hurt = [x for x in party.members if x is not me and
                 ((x.st.get("life") or {}).get("state", "alive") != "alive"
                  or (x.st.get("combat") and (x.st.get("hp_pct") or 100) < 50))]
        _foes = {att.get("id") for x in party.members if x is not me for att in (x.st.get("attacker_details") or [])
                 if (att.get("distance") or 99) <= 30}
        # P176(a)：09:42 一只 19 级 Dust Devil 追打落单的法师，「2 人倒地 + 怪 1 只」就判不协助，队友放着不管。
        # 倒地 / 低血 ≥2 人要配合围攻的怪 ≥3 只才不协助；怪 1–2 只时（能打得过的）照常协助
        if (len(_hurt) >= 2 and len(_foes) >= 3) or len(_foes) >= 5:
            _INF.log_every(me.a, "p168_noassist", 30,
                      f"[P168] 不协助：{len(_hurt)} 人倒地 / 低血、围攻的怪 {len(_foes)} 只，不再把自己送进去")
            return False
        for x in party.members:
            if x is me or not x.st.get("combat"):
                continue
            xp = x.st.get("pos") or {}
            if not xp or _math.dist((xp.get("x", 0), xp.get("y", 0)), p[:2]) > _B.MATE_ASSIST_R:
                continue
            for att in x.st.get("attacker_details") or []:
                if (att.get("distance") or 99) <= 30 and not T.is_bad(att.get("id")) and not _DOM_common_helpers._strong_mob(party, att):
                    # P341：14:04–14:13 赶路中对 lv5–6 灰怪（队伍最低 16 级）仍停下协助 3 次。怪等级 ≤ 队伍最低 −5 且没人血量 <60% 时
                    # 不停步：灰怪没有经验、队友自己打得过
                    _lv341, _mn341 = att.get("level"), _DOM_common_helpers._min_lvl(party)
                    # P569：19:12 Linyeshfive 被 2 只 lv14 Murloc 围到死（11 秒 100→0）仍「不停下协助」。
                    # 队友被 ≥2 只怪打（或全队打得过的队友被拖住，同 P557）时例外，照常协助
                    try:
                        _n569 = len({d.get("id") for d in x.st.get("attacker_details") or [] if (d.get("distance") or 99) <= 30})
                        _pin569 = _n569 >= 2   # 不接 _p557_mate_pinned：它在「打得过」时恒为 True，会让 P341 对单只灰怪也失效
                    except Exception:   # noqa: BLE001
                        _n569, _pin569 = 0, False
                    if _pin569:
                        _INF.log_every(me.a, "p569_341", 30, f"[P569] [P341] {x.name} 被 {_n569} 只怪打 / 被拖住，不按灰怪跳过，停下协助")
                    elif _lv341 and _mn341 and _lv341 <= _mn341 - 5 and not any(
                            (y.st.get("hp_pct") or 100) < 60 for y in party.members if y.st.get("combat")):
                        _INF.log_every(me.a, "p341_noassist", 30, f"[P341] 赶路中 lv{_lv341} 灰怪在打队友，不停下协助")
                        continue
                    return True
    except Exception:   # noqa: BLE001
        return False
    return False


def _p949_high_target(a, tgt):
    """P949：lib._p718_stuck_attack 用。15:45–15:46 队伍最低 23 级、Nightbane Dark Runner 29 级，P718 四次强制攻击，hp 76%→39%。
    目标等级 ≥ 队伍最低 +P949_LV_GAP 时返回 True（不强制攻击），并对队伍发一次全队撤（30 秒限频，撤退点走 P639 过滤）。
    解除：同一轮超过 P949_HOLD_S 秒仍在被打就放行原逻辑；等级差不够 / 取不到等级 / 出错都返回 False。"""
    try:
        mem = _B._lw_member(a)
        party = getattr(mem, "_party", None) if mem else None
        lvl = tgt.get("level") or 0
        if party is None or not lvl or not _DOM_common_helpers._min_lvl(party) or lvl < _DOM_common_helpers._min_lvl(party) + _B.P949_LV_GAP or mem.map != 0:
            return False
        now = time.time()
        ep = getattr(party, "_p949_ep", None)
        if not ep or now - ep[1] > 120:
            ep = [now, now]
        ep[1] = now
        party._p949_ep = ep
        if now - ep[0] > _B.P949_HOLD_S:
            return False
        _INF.log_every(a, "p949force", 30, f"[P949] 攻击者 {tgt.get('name')}（{lvl} 级）≥ 队伍最低 {_DOM_common_helpers._min_lvl(party)} 级 +{_B.P949_LV_GAP}，"
                                      f"不强制攻击，改发全队撤")
        if now - getattr(party, "_p949_ret", 0) > 30:
            party._p949_ret = now
            _mp = tgt.get("pos")
            mob = (_mp[0], _mp[1]) if _mp else (mem.pos[0] + 1, mem.pos[1])
            _DOM_common_helpers._retreat_from(mem, party, mob, f"P949 {tgt.get('name')}（{lvl} 级）比队伍最低高 ≥{_B.P949_LV_GAP} 级")
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(a, "p949err", 300, f"[P949] 判断出错：{repr(ex)[:80]}")
        return False


def common_tick_prep(m, party):  # common_tick 第 5 段（原语句 14–20），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
    _DOM_survival_death_retreat._revive_bad_attackers(m, _ctx.st)                 # P230：被误标成「残留攻击者」、其实贴在身上打我的怪，解除标记
    if not _ctx.st.get("combat"):
        try:
            Q.abandon_gray(m)            # 用户 2026-11-23「自动放弃灰色任务」（5 分钟查一次）
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "gray_err", 600, f"放弃灰色任务出错：{repr(ex)[:100]}")
    _ctx.near_att = [x for x in (_ctx.st.get("attacker_details") or []) if (x.get("distance") or 99) <= 40
                and not T.is_bad(x.get("id"))]            # P66：服务器残留的攻击者（视野里没有）不再 defend
    _B._hp_sample(m)                        # P184：血量采样放在所有分支之前，撤退 / 近身分支里也有 10 秒血量历史
    _DOM_party_regroup._p963_map_switch(m, party)           # P963：map 变了就清撤退状态（进副本后不再朝主世界坐标走）
    if _DOM_party_regroup._p960_dash_tick(m, party, _ctx.st):    # P960：冲入口模式优先于 P948 固守 / 全队撤 / 协助（用户 2026-12-01「不准不让去副本」）
        return True
    _ctx._rt = getattr(party, "_retreat", None) if party is not None else None
    return False


def common_tick_fight(m, party):  # common_tick 第 7 段（原语句 22–22），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
    if _ctx.st.get("combat") and _ctx.near_att:
        _DOM_survival_death_retreat._p776_retreat_futile(m, party)                 # P776：撤退令生效 25 秒血量仍在掉、队友 >40 码：取消撤退令允许还手
        _r948 = _DOM_party_regroup._p948_siege(m, party, _ctx.near_att)        # P948：Moonbrook 营围攻就地收缩固守，不撤（出口条件成立才撤来路点）
        if _r948 is True:
            return True
        if _r948 == "fight":
            if _DOM_common_helpers._strong_selfsave(m, party, _ctx.near_att):   # 自保（血 / 脱离技能）仍可插队
                return True
            m.defend()
            m.loot_nearby(40)
            return True
        if _DOM_survival_death_retreat._strong_flee(m, party, _ctx.near_att):           # P190：被 ≥+8 级 / 稀有怪打，立刻全队撤，不等掉血也不换目标拉仇恨
            return True
        if _DOM_common_helpers._strong_selfsave(m, party, _ctx.near_att):       # P179
            return True
        if _DOM_survival_death_retreat._p515_power_escape(m, party, _ctx.near_att):    # 用户 2026-11-25：被打时打不打按在场队伍战力定
            return True
        if _DOM_survival_death_retreat._p449_camp_escape(m, party, _ctx.near_att):      # P449：落单在营地危险区内被打，背离攻击者撤
            return True
        if _DOM_movement_travel._p592_travel_selfsave(m, party, _ctx.near_att):  # P592：赶路被攻击且落单 / 队友倒地，先自保再撤，不直接停下硬打
            return True
        if _DOM_survival_death_retreat._retreat_to_leader(m, party, _ctx.near_att):     # P94 第 2 条
            return True
        if _DOM_survival_death_retreat._p473_mate_down_escape(m, party, _ctx.near_att):  # P473：没治疗、队友倒地后被 ≥2 只怪围，不留在近身范围
            return True
        if _melee_selfsave(m, party, _ctx.near_att):        # P200：近战/潜行 hp<40% 且 ≥2 只怪围，先保命
            return True
        # P588：2026-11-27 00:41 治疗离被围的盗贼 5 码，身上也有怪在打，一直走 defend()（fight 立刻返回 + 拾取），
        # heal_party 只在 _fight 循环末尾和脱战分支里调，盗贼 97→0 一次治疗都没有。队友掉血时先治疗再 defend
        try:
            if m.cls in T.HEAL_RULES and T.heal_party(m, party):
                _INF.log_every(m.a, "p588", 15, f"[P588] 身上有怪在打、队友需要治疗：先治疗 {getattr(m, '_last_heal_target', '?')}，不先 defend / 拾取")
                return True
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "p588e", 120, f"[P588] 战斗中治疗出错：{repr(ex)[:80]}")
        m.defend()
        m.loot_nearby(40)
        return True
    return False


def common_tick_heal(m, party):  # common_tick 第 8 段（原语句 23–24），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
    # attackers far away (stuck / leashing mob) don't keep us frozen in "combat"
    # 治疗职业：脱战时也给受伤的队友加血
    if T.heal_party(m, party):
        return True
    if T.res_party(m, party):   # P89 第 3 条：脱战后复活倒地的队友（P93：战斗标记残留不挡；真战斗上面已经 defend）
        return True
    return False

"""questing / quests：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401
import domains.common.constants as _CONST
import domains.common.helpers as _DOM_common_helpers  # noqa: E402  跨领域依赖
import domains._infra as _INF
import actions as _actions
import danger as _danger0
import json as _json
import lib as _lib
import math as _math
import os as _os
import professions as P
import quests as Q
import rolectl as RC
import spawntimer as _ST_
import tactics as T
import time
import types as _types
import world
import domains.combat.hunting as _DOM_combat_hunting  # noqa: E402  跨领域依赖
import domains.crafting.sessions as _DOM_crafting_sessions  # noqa: E402  跨领域依赖
import domains.logistics.bags_bank as _DOM_logistics_bags_bank  # noqa: E402  跨领域依赖
import domains.movement.travel as _DOM_movement_travel  # noqa: E402  跨领域依赖
import domains.party.regroup as _DOM_party_regroup  # noqa: E402  跨领域依赖
import domains.survival.death_retreat as _DOM_survival_death_retreat  # noqa: E402  跨领域依赖


# ---------------- 常量（从 brain.py 搬来：只有本模块用）----------------
DETOUR_DIST = 150       # 任务点比这远时，路上先打附近合适等级的怪
FILL_RADIUS = 300      # P13: only detour this far to let a teammate pick up a quest they missed
CATCH_GAP = 2          # 比队里最高等级低这么多级以上的人算「低等级」
CATCH_RADIUS = 400     # 追平任务：发任务的 NPC 在这么远内才全队过去帮他接（用户 2026-11-22：只做附近的，
PICKUP_LV = (-3, 2)    # 「合适等级」：队伍等级 −3 … +2
DROP_DROPPED_S = 6 * 3600   # 放弃过的任务这么久内不再接回来
FAR_SKIP = 7200
HARD_TTL = 12 * 3600    # P824：「飞不过去 / 目标点是怪营 / 路线危险」不会因时间变化，记录改 12 小时，队伍最高等级 +3 也提前作废
HI_REJECT_TTL = 7200    # P484：forced 交任务被 [高等级区] 拒绝后的冷却（原 600 秒，到期就又飞 5000 码）
CROSS_ZONE_TURNIN = 1500    # P57：跨区域 / 长途没走到的交任务点阈值
TURNIN_NEAR = 120       # 交任务的 NPC 在这么近就顺手交，不攒
P399_FAR = 1500       # P399：选中的来源点比这更远时，再用 DB 刷新点找离自己最近的
P159_LOW_GAP = 99    # 用户 2026-11-21 关掉（原 2）。P159：任务等级 ≤ 队伍等级 −2 且往返路程超过下面这个数，不当 focus
P159_TRIP_MAX = 600   # P159 重开：任务 11 往返约 700 码没被 800 挡住，降到 600
P174_GAP = 3          # P174：任务等级 ≤ 队伍等级 −3 且实际选中的刷新点超过下面这个距离，这个任务 1 小时不当 focus
P153_HOLD_S = 600    # P155(b)：P153 优先的 focus 保持多久
SRC_LOCK_TRIPS = 3       # P65 再开：30 分钟内去同一来源被截走这么多次就锁定
SRC_LOCK_S = 600         # 锁定最多 10 分钟（到达后从到达起再算 10 分钟）
QITEM_TRIP_MAX = 2500     # 最远去这么远的商人买任务物品
QITEM_TRIP_CD = 1800      # 同一物品 30 分钟最多专程一趟
P965_DASH_R = 250        # P965：离入口 ≤ 这么近，营内被围就冲入口（enter_dungeon 就是撤退）
P965_DASH_R_CONF = 350   # P965：confirmed 进本步骤时放宽到这个距离
P633_DENS_R = 80              # P633：终点周围这么远数怪。用户 2026-11-28「任务列表里为什么看不到当前聚焦的任务」：
P633_DENS_N = 10              # P633：≥ 这么多只 10 级以上敌对怪算怪营
EXPLORE_PARK = 3600      # 去探索点连续 3 次没走到：这个任务 1 小时内不再去
# ---------------- 一直完成不了的任务自动跳过（用户 2026-11-21） ----------------
# 任务当 focus 累计 STALL_S 秒、全队在这个任务上的进度一直没涨 → 加进跳过名单（Q.SKIP_QUESTS，所有选目标的地方都看它），
# 原因写进 bot/quest_skips.json 和 run.log「[任务跳过]」。要恢复某个任务：从 quest_skips.json 删掉那一条（热更新时重新读）。
# P371：也可以手动标记跨城跑腿任务（商人在 26 级以上区域或别的城市，如 Dry Times）；改 json 后碰一下本文件触发热更新才会重新读。
STALL_S = 45 * 60
STALL_GAP = 120                      # 两次 pick_focus 间隔超过这个（离线、重启）不算进累计时间


def drop_spare_repeatables(m, party):
    """用户 2026-11-25「旱季这个任务我看别人都完成了，还有人差 1 个道具」：13:25 交完雷霆啤酒（117，可重复）后 5 人又自动接回，
    队长的 Keg of Thunderbrew Lager 13:26 被 P386 丢了。可重复任务的奖励物品，背包里已经有、或者日志里没有任务要它，
    这次重接的就放弃（腾日志，也让手上的 Hops 变成多余的，group_share_quest_items 能整组交给还要做的人）。每 60 秒一次。"""
    if time.time() - getattr(party, "_droprep_t", 0) < 60:
        return False
    party._droprep_t = time.time()
    import items as I
    for x in party.members:
        ql = Q.quest_log(x)
        need_names = {o.get("name") for q in ql for o in (q.get("objectives_progress") or [])
                      if o.get("type") == "collect" and o.get("name")}
        for q in ql:
            rid = _repeat_reward(q.get("id"))
            if not rid:
                continue
            try:
                rname = (I.info(x.a, rid) or {}).get("name")
            except Exception:   # noqa: BLE001
                rname = None
            if not rname:
                continue
            has = any(it.get("id") == rid for it in (x.bag_items().get("items") or []))
            if not has and rname in need_names:
                continue                                  # 还要这个奖励（队长要交旱季）：留着重做
            r = x.a.call("abandon_quest", quest=q["id"])
            party.__dict__.setdefault("_dropped_q", {})[(x.name, q["id"])] = time.time()
            Q.invalidate(x)
            _lib.log(m.a, f"[可重复任务] {x.name} 放弃重接的 [{q.get('title')}]（{'包里已有' if has else '没有任务要'} {rname}）：{str(r)[:80]}")
            return True
    return False


def group_share_quest_items(m, party):
    """用户 2026-11-25「秃鹫肉队友拾取到有多的，分给未完成任务的队友 1 个」「以后类似的任务也是这个处理逻辑，例如蚌肉」：
    同一任务的收集目标，某人背包里比自己还要的多（自己目标已满、或任务已交 / 不在日志里），就交易给还差的人，
    给「对方还差的数」和「自己多出来的数」里小的那个。MCP trade_offer_item 的 count 会先把组拆开再放进交易窗口
    （cmangos-agentic SplitOffStack）；服务器还没部署拆组时 _actions._trade 看到窗口里数量不对会取消，
    这时退回「整组都是多余的才给」。双方都在队长 SHARE_R 码内、都没在战斗时才做，每 SHARE_EVERY 秒最多一次。"""
    if time.time() - getattr(party, "_share_t", 0) < _B.SHARE_EVERY:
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
        if not x.pos or _lib.dist(x.pos, m.pos) > _B.SHARE_R:
            continue
        stacks = [it for it in (x.bag_items().get("items") or []) if it.get("name") in short]
        for nm in sorted({it["name"] for it in stacks}):
            mine = [it for it in stacks if it["name"] == nm]
            have = sum(int(i.get("count") or 0) for i in mine)
            spare = have - want.get((x.name, nm), 0)
            if spare <= 0:
                continue
            cands = [(g, y) for g, y in short[nm] if y is not x and y.pos and _lib.dist(y.pos, m.pos) <= _B.SHARE_R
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
                _INF.log_every(m.a, f"share_split:{x.name}:{nm}", 1800,
                          f"[分任务物品] {x.name} 多 {spare} 个 {nm}，和自己要的在同一组，服务器还不能拆组，先不分")
                continue
            else:
                give = [(mine[0]["id"], n)]
            _lib.log(m.a, f"[分任务物品] {x.name} 多出 {spare} 个 {nm}，交易 {n} 个给还差 {g} 个的 {y.name}")
            ok = _actions.trade(x, y, give)
            if not ok and isinstance(give[0], tuple):
                party._share_nosplit = time.time() + 3600
            _lib.log(m.a, f"[分任务物品] {x.name} → {y.name} {nm}×{n}：{'成功' if ok else '没成功'}")
            return True
    return False


# ---------------- leader ----------------
def accept_fn(party):
    def fn(m, ent):
        r = m.a.call("interact", target=ent["id"])
        # P102 第 2 条：接/交任务的 NPC 是飞行管理员，顺手开飞行点（铁炉堡 Gryth Thurden 从没开过）
        if ent.get("name") and ent["name"] not in party.fp_known.get(m.name, set()) \
                and ("flightmaster" in (ent.get("roles") or []) or any(f["npc"] == ent["name"] for f in _B._FMS)):
            fr = m.a.call("flight_map", target=ent["id"])
            if not (isinstance(fr, dict) and fr.get("error")):
                party.fp_known.setdefault(m.name, set()).add(ent["name"])
                here, _ = _DOM_movement_travel._fp_nodes(fr)
                if here is not None:
                    party.fp_node[ent["name"]] = here
                _DOM_movement_travel._p786_note_dests(party, ent["name"], fr)   # P786
                _lib.log(m.a, f"[飞行] 在任务 NPC {ent['name']} 身上顺手开了飞行点")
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
            _lib.log(m.a, f"接任务 {got} ← {ent['name']}")
            try:
                import questplan as QP
                Q.invalidate(m)
                QP.ensure(m, Q.quest_log(m, fresh=True), _lib.log)    # 接任务就看攻略
            except Exception as ex:   # noqa: BLE001 — plan must never block accepting
                _lib.log(m.a, f"[攻略] 生成计划失败：{repr(ex)[:100]}")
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
        QP.ensure(x, logs[x.name], _lib.log)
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
                _lib.log(m.a, f"[攻略] 伴随任务 [{c['name']}] 已交，马上去交 [{(QP.PLANS.get(qid) or {}).get('title')}]")
                continue
            need = [x for x in holders if (c.get("repeatable") or cid not in done.get(x.name, set()))
                    and not any(q["id"] == cid for q in logs[x.name])]
            if not need or time.time() - state.get(cid, 0) < 1800:
                continue
            pos = (giver["x"], giver["y"], giver["z"])
            if _lib.dist(m.pos, pos) > QITEM_TRIP_MAX:
                continue
            _mlv = (Q.guide().get(qid) or {}).get("level")
            if low_far(m, party, _mlv, pos) or low_far(m, party, c.get("level") or (Q.guide().get(cid) or {}).get("level"), pos):
                _INF.log_every(m.a, f"lowcomp:{cid}", 1800,
                          f"[攻略] [{(QP.PLANS.get(qid) or {}).get('title')}]（{_mlv} 级）的伴随任务 [{c['name']}] 太低级，"
                          f"{round(_lib.dist(m.pos, pos))} 码外，不专程去接，路过再做")
                continue
            if _p490_block(m, party, cid, c["name"], giver.get("name"), pos, "伴随任务"):   # P490
                state[cid] = time.time()
                continue
            state[cid] = time.time()
            names = {x.name for x in need}
            _lib.log(m.a, f"[攻略] [{(QP.PLANS.get(qid) or {}).get('title')}] 要先做伴随任务 [{c['name']}]："
                     f"全队去 {giver.get('name')} 接（{'/'.join(names)}，{round(_lib.dist(m.pos, pos))} 码）")

            def fn(mem, ent, cid=cid, names=names):
                if mem.name not in names or not ent:
                    return None
                mem.a.call("interact", target=ent["id"])
                res = mem.a.call("accept_quest", target=ent["id"], quest=cid)
                ok = not (isinstance(res, dict) and res.get("error"))
                _lib.log(mem.a, f"接伴随任务 [{c['name']}] ← {ent['name']}：{'成功' if ok else str(res)[:120]}")
                if ok:
                    party.givers[cid] = ent["name"]
                    Q.invalidate(mem)
                return ok
            party.at_npc(giver["name"], pos, fn, only=names)
            return True
    return False


def near_turnin(m, party):
    """有人的任务已完成、交付人（攻略/计划坐标）就在 NEAR_TURNIN 码内。
    15:07 B 已在 Ragnar 楼里、Beer Basted Boar Ribs 齐了，却先去买 Thunder Ale、开飞行点，炉石回了 Thelsamar。"""
    import questplan as QP
    for x in party.members:
        for q in Q.quest_log(x):
            if q.get("status") != "complete":
                continue
            end = (Q.guide().get(q["id"]) or {}).get("ender") or (QP.PLANS.get(q["id"]) or {}).get("ender") or {}
            if end.get("x") is not None and _lib.dist(m.pos, (end["x"], end["y"])) <= _B.NEAR_TURNIN:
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
    # P501：02:44:36「全队去 Dockmaster Baren 接任务」路线穿 Redridge 湖框，02:45:40 全队 5 人同秒溺水。
    # 接任务发令前同样查路线（_route_hazard，同 P466），穿湖框 / 营地圈就不发令，同一个 NPC 30 分钟内不再选
    try:
        _hz501 = _DOM_common_helpers._route_hazard(m, g["pos"])
    except Exception:   # noqa: BLE001
        _hz501 = None
    if _hz501:
        party.done_givers[g["name"]] = time.time() + 1740    # 判据 > 60 秒，+1740 = 30 分钟后才再选
        _lib.log(m.a, f"[P501] 不去 {g['name']} 接任务：{_hz501}，30 分钟后再看")
        return False
    _lib.log(m.a, f"全队去 {g['name']} 接任务")
    party.at_npc(g["name"], g["pos"], accept_fn(party))
    party.done_givers[g["name"]] = time.time()
    return True


def _prereq_of():
    """攻略里当过别的任务前置的任务 id（The Defias Brotherhood 142 → 155 → 166 …：放了就断链）。"""
    G = Q.guide()
    if _B._PREREQ_OF.get("n") != len(G):
        s = set()
        for g in G.values():
            p = g.get("prereq")
            for v in (p if isinstance(p, (list, tuple)) else [p]):
                if str(v).lstrip("-").isdigit():
                    s.add(abs(int(v)))
        _B._PREREQ_OF.update(n=len(G), s=s)
    return _B._PREREQ_OF["s"]


def is_class_quest(qid):
    """职业任务：quest_template.RequiredClasses 只限 1–3 个职业（classic.db）。按任务 id 缓存。"""
    if qid not in _B._CLASS_Q:
        ok = False
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            r = db.execute("SELECT RequiredClasses FROM quest_template WHERE entry=?", (qid,)).fetchone()
            rc = int((r or [0])[0] or 0)
            ok = 0 < bin(rc).count("1") <= 3
        except Exception:   # noqa: BLE001
            pass
        _B._CLASS_Q[qid] = ok
    return _B._CLASS_Q[qid]


def fit_quests_nearby(m, party):
    """攻略里发任务 NPC 在 PICKUP_R 内、等级合适、队里有人能接（等级 / 前置 / 种族都够，没接过、没交过、不是灰色）的任务。
    返回 [(qid, title, giver, giver_pos, [能接的人])]，按「能接的人多 → 等级高 → 距离近」排。"""
    plv = _DOM_common_helpers.party_level(party)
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
        if _lib.dist(m.pos, pos) > _B.PICKUP_R:
            continue
        dropped = party.__dict__.get("_dropped_q") or {}
        who = [x.name for x in party.members if qid not in held[x.name] and not Q.has_done(x.name, qid)
               and (x.level or 0) >= (g.get("min_level") or 1) and _prereq_ok(x, qid)
               and not Q.is_gray(lv, x.level or 0)
               and time.time() - dropped.get((x.name, qid), 0) > DROP_DROPPED_S    # 刚为腾日志放弃的不接回来
               and not (_repeat_reward(qid) and any(it.get("id") == _repeat_reward(qid)
                                                    for it in (x.bag_items().get("items") or [])))   # 可重复任务的奖励已在包里
               and can_take(m, party, x, qid)]       # 日志满了要有可放弃的任务（接之前再放弃）
        _n815 = len(who)
        who = [n for n in who if not _DOM_logistics_bags_bank._p815_useless_for(m, party, next(x for x in party.members if x.name == n), qid)]
        if _n815 and not who:
            _INF.log_every(m.a, f"p815:{qid}", 1800, f"[P815] 不接引路任务 [{g.get('name')}]：它指向的任务 {_DOM_combat_hunting._p815_breadcrumb_target(qid)} 已接 / 已交或发任务 NPC 在 800 码内")
        if who:
            out.append((qid, g.get("name"), gv["name"], pos, who))
    out.sort(key=lambda t: (-len(t[4]), -((Q.guide().get(t[0]) or {}).get("level") or 0), _lib.dist(m.pos, t[3])))
    return out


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
        if not (_B.CATCH_LV[0] <= lv <= _B.CATCH_LV[1]) or g.get("zone") != zone or qid in giveup \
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
    out.sort(key=lambda t: ((Q.guide().get(t[0]) or {}).get("level") or 99, _lib.dist(m.pos, t[3])))
    return out


def group_catch_up(m, party):
    """用户 2026-11-21：高等级的人回头支援低等级的人。低等级成员缺的本区 10–13 级任务（高等级的已经交了），
    全队一起去发任务的 NPC 那里帮他接；接到后由 lagging_quests（只有队员有的任务优先）带全队一起做。"""
    if len(party.members) < 2 or trip_locked(party):
        return False
    tries = party.__dict__.setdefault("_catch_try", {})
    nooffer = party.__dict__.setdefault("_fill_nooffer", {})
    for qid, title, giver, pos, who in catch_up_quests(m, party):
        who = [n for n in who if nooffer.get((qid, n), 0) < _B.FILL_GIVEUP]
        if not who or time.time() - tries.get(qid, 0) < 900 or _lib.dist(m.pos, pos) > CATCH_RADIUS:
            continue
        if party.skip_focus.get(qid, 0) >= time.time():
            continue
        if _p490_block(m, party, qid, title, giver, pos, "支援"):   # P490
            tries[qid] = time.time()
            continue
        tries[qid] = time.time()
        _lib.log(m.a, f"[支援] {'/'.join(who)} 还没做 [{title}]（{(Q.guide().get(qid) or {}).get('level')} 级，"
                 f"高等级队友已经交了），全队去 {giver} 帮他接（{round(_lib.dist(m.pos, pos))} 码）")
        res = party.at_npc(giver, pos, accept_fn(party)) or {}
        party.done_givers[giver] = time.time()
        for nm in who:
            if nm in res and title not in (res.get(nm) or []):
                nooffer[(qid, nm)] = nooffer.get((qid, nm), 0) + 1
                if nooffer[(qid, nm)] >= _B.FILL_GIVEUP:
                    _lib.log(m.a, f"[支援] {nm} 在 {giver} 面前 {_B.FILL_GIVEUP} 次都接不到 [{title}]，不再为他回来接")
        return True
    return False


def _p490_block(m, party, qid, title, giver, pos, kind):
    """P490：补接 / 支援 / 伴随任务的「全队去 NPC」也要过 P488 的检查（怪营、热死亡点、路线穿营地圈、skip_focus）。
    不过就把任务放进 skip_focus 30 分钟、记 [P490] 行，返回 True。"""
    try:
        if party.skip_focus.get(qid, 0) >= time.time():
            return True
        why = _DOM_survival_death_retreat._turnin_camp_risk(m, party, pos)
        if not why and getattr(party, "_npc_skip", {}).get(giver, 0) > time.time():
            why = f"{giver} 已记为走不到"
    except Exception:   # noqa: BLE001
        return False
    if not why:
        return False
    party.skip_focus[qid] = time.time() + 1800
    _INF.log_every(m.a, f"p490:{qid}", 600,
              f"[P490] 不去 {giver} {kind} [{title}]（{round(_lib.dist(m.pos, pos))} 码）：{why}，30 分钟内不选")
    return True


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
    if recent_only and not any(now - t < _B.FILL_RECENT_S for t in acc.values()):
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
        recent = now - acc.get(qid, 0) < _B.FILL_RECENT_S
        if recent_only and not recent:
            continue
        names = names | have.get(qid, set())
        _r816 = _p816_skip_fill(m, party, qid, title)   # P816：太高的任务队伍不会做，不为它全队回去补接
        if _r816:
            _INF.log_every(m.a, f"p816:{qid}", 1800, f"[P816] 不补接 [{title}]：{_r816}")
            continue
        missing = [x.name for x in party.members if x.name not in names and not Q.has_done(x.name, qid)  # P39
                   and nooffer.get((qid, x.name), 0) < _B.FILL_GIVEUP   # P152：到了面前两次都没接到，不再补
                   and _prereq_ok(x, qid)       # 2026-11-21：前置任务没做的接不到（Westfall Stew 38 要先交 36）
                   and can_take(m, party, x, qid)   # 2026-11-25：等级不够、日志满又放不掉的不算「缺」
                   and (x.st.get("life") or {}).get("state") in (None, "alive")]   # 死了 / 跑尸的等复活再补
        _s789 = _DOM_movement_travel._p789_stuck_names(party)     # P789：卡在山体里到不了 NPC 的人不为他补接（FILL_GIVEUP 只数到了面前的，永远不累计）
        if _s789 & set(missing):
            _INF.log_every(m.a, "p789fill", 300, f"[P789] {'/'.join(sorted(_s789 & set(missing)))} 同一卡点卡住，不为他全队回 NPC 补接 [{title}]")
            missing = [n for n in missing if n not in _s789]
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
            pos = min(pts, key=lambda p: _lib.dist(m.pos, p)) if pts else None
        if not pos or _lib.dist(m.pos, pos) > (_B.FILL_RECENT_RADIUS if recent else FILL_RADIUS):
            continue
        if _p720_far(m, party, pos, False):    # P720：换区去 Wetlands 途中，>300 码的补接点不专程去
            _INF.log_every(m.a, f"p720f:{qid}", 600, f"[P720] 换区去 Wetlands 途中，{giver} 离队长 {round(_lib.dist(m.pos, pos))} 码，不专程回去补接 [{title}]")
            continue
        # P490：00:41:46 补接 The Coastal Menace 走了 1138 码穿 Defias 营，00:44 两人死；补接不过 P488 的检查
        if _p490_block(m, party, qid, title, giver, pos, "补接"):
            tries[qid] = time.time()
            continue
        try:     # P795：有队员正在战斗时补接不是紧急事，不发「全队回 X 补接」，等脱战（tries 不记，下一轮再判）
            _fight795 = [x.name for x in party.members if x.st.get("combat") and (x.st.get("life") or {}).get("state") in (None, "alive")]
            if _fight795:
                _INF.log_every(m.a, "p795fill", 60, f"[P795] {'/'.join(_fight795)} 正在战斗，不发全队回 {giver} 补接 [{title}]，等脱战")
                continue
        except Exception as ex795:   # noqa: BLE001
            _INF.log_every(m.a, "p795fillerr", 300, f"[P795] 补接战斗检查出错：{repr(ex795)[:80]}")
        tries[qid] = time.time()
        _lib.log(m.a, f"{'/'.join(missing)} 没有 [{title}]，全队回 {giver} 补接（{round(_lib.dist(m.pos, pos))} 码）")
        for x in party.members:              # 日志满的人先腾一格
            if x.name in missing and log_room(x) <= 0:
                _DOM_logistics_bags_bank.make_room(m, party, x, title)
        res = party.at_npc(giver, pos, accept_fn(party)) or {}
        party.done_givers[giver] = time.time()
        # P152：到了 NPC 面前（res 里有这个人）却没接到这个任务 → 记一次；累计 FILL_GIVEUP 次就不再为这个人回来补
        # （The People's Militia 60 分钟补 5 次、Westfall Stew 2 次，a2/a5 每次只接到别的任务，整队白走 120–260 码）
        for nm in missing:
            if nm in res and title not in (res.get(nm) or []):
                nooffer[(qid, nm)] = nooffer.get((qid, nm), 0) + 1
                if nooffer[(qid, nm)] >= _B.FILL_GIVEUP:
                    _lib.log(m.a, f"[补接] {nm} 在 {giver} 面前 {_B.FILL_GIVEUP} 次都接不到 [{title}]，不再为他回来补")
        return True
    return False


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


def defer_turn_in(m, party, q, pos):
    """完成的任务先不急着交：背包没满、附近还有能做的任务时，先把这一圈做完再一起回去交，
    省掉每完成一个就往返一趟。以下情况立即交：NPC 就在附近、背包快满、已攒够 TURNIN_BATCH 个、
    最早完成的任务已等了 TURNIN_WAIT、手上没有别的能做的任务。"""
    now = time.time()
    since = party.__dict__.setdefault("_done_since", {})
    since.setdefault(q["id"], now)
    if _lib.dist(m.pos, pos) <= TURNIN_NEAR:
        return False
    if any(x.bag_items().get("slots_free", 16) <= 2 for x in party.members):
        return False
    done = {qq["id"] for x in party.members for qq in Q.quest_log(x) if qq.get("status") == "complete"}
    for k in list(since):
        if k not in done:
            since.pop(k)                         # 已交掉的不再计时
    if len(done) >= _B.TURNIN_BATCH or now - min(since.values()) >= _B.TURNIN_WAIT:
        return False
    todo = [qq for x in party.members for qq in Q.quest_log(x)
            if qq.get("status") == "incomplete" and qq.get("objectives_progress")
            and party.skip_focus.get(qq["id"], 0) < now and not quest_too_hard(party, qq["id"])]
    if not todo:
        return False
    _INF.log_every(m.a, "turnin_defer", 600,
              f"[{q['title']}] 已完成，先把附近 {len({t['id'] for t in todo})} 个任务做完再一起回去交"
              f"（已完成 {len(done)} 个，最多再等 {round((_B.TURNIN_WAIT - (now - min(since.values()))) / 60)} 分钟）")
    return True


def _use_quest_object(mem, ent):
    """P388：任务物体 use_object 把返回值写日志（原来没有，不知道开没开成）；报 no such target 时重新 look
    取当前 id 再试一次（物体 id 可能已刷新）。返回最后一次 use_object 的结果。"""
    r = mem.a.call("use_object", target=ent["id"])
    err = str((r or {}).get("error") or "") if isinstance(r, dict) else ""
    if "no such target" in err.lower():
        try:
            e2 = next((x for x in mem.look(limit=60) if x.get("name") == ent.get("name")), None)
        except Exception:   # noqa: BLE001
            e2 = None
        if e2 and e2.get("id") != ent["id"]:
            r = mem.a.call("use_object", target=e2["id"])
            _lib.log(mem.a, f"[P388] {ent.get('name')} id {ent['id']} 失效，重新 look 得到 {e2['id']} 再试")
        elif not e2:
            _lib.log(mem.a, f"[P388] {ent.get('name')} no such target 且 look 不到同名物体（可能已被开过 / 已消失）")
    _lib.log(mem.a, f"[P388] use_object {ent.get('name')} → {str(r)[:160]}")
    return r


def group_turn_in(m, party):
    """If any member has a complete quest, take the group to its ender."""
    obj_ok = (api_build(m.a) or 0) >= _B.OBJ_ENDER_BUILD
    if not getattr(party, "_p39b_cleared", False):
        # P39 第 2 条（一次性）：01:16 修前误判的「Kobold Miner 刷新点走不到」挡住了牧师的 Gold Dust Exchange（47）
        party._p39b_cleared = True
        hit = party.skip_focus.pop(47, None) is not None
        hit = party.bad_spots.pop((-9355, -675), None) is not None or hit
        if hit:
            _lib.log(m.a, "清掉修前误判留下的 Gold Dust Exchange 跳过记录（P39 第 2 条），可以回去补这个任务")
            party.save()
    if obj_ok and not getattr(party, "_obj_cleared", False):
        # benilla #18 修好后（api ≥ 001891）：以前因"接口不支持"记下的物体终点跳过全部清掉，回去交
        party._obj_cleared = True
        if party.__dict__.get("obj_skip") or Q.OBJ_FAIL:
            _lib.log(m.a, f"服务器已支持物体终点交任务（api {api_build(m.a)}），清掉 {len(party.__dict__.get('obj_skip') or {})} 个跳过记录")
            # P50：只清旧版服务器留下的 3 小时跳过；新版上失败记的 20 分钟 / 2 小时冷却保留（重启后也有效）
            party.obj_skip = {k: v for k, v in (party.__dict__.get("obj_skip") or {}).items()
                              if v <= time.time() + 7200 + 60}
            Q.OBJ_FAIL.clear()
            for k in [k for k in party.__dict__.get("npc_fail", {}) if k in ("A half-eaten body", "Unguarded Thunder Ale Barrel")]:
                party.npc_fail.pop(k, None)
            party.save()
    try:
        _o = cur_order(m, party, arm=False)
    except Exception:   # noqa: BLE001
        _o = None
    forced_ids = set(_o["left"]) if _o and _o.get("do") == "turn_in" else set()
    if not party.__dict__.get("_wet_fix_cleared2"):
        # 2026-11-25：湖框改按服务器路线判断后，清掉以前按直线误判「穿湖」记下的交任务跳过（最长 2 小时）
        # （第二次：本地网格的路线原来也按平面位置判断，11:09–11:17 指令交任务仍被拦，改成看高度后再清一次）
        party._wet_fix_cleared2 = True
        _cc0 = party.__dict__.get("_camp_chk") or {}
        _far0 = party.__dict__.setdefault("_far_skip", {})
        _hard0 = party.__dict__.setdefault("_far_hard", {})
        _wq = [k for k, v in _cc0.items() if v and "湖框" in str(v[1] or "")]
        for k in _wq:
            _cc0.pop(k, None)
            _far0.pop(k, None)
            _hard0.pop(k, None)
        if _wq:
            party.save()
            _lib.log(m.a, f"[交任务] 湖框改按服务器路线判断，清掉 {len(_wq)} 个按直线误判「穿湖」的交任务跳过，重新判断")
    _tried_now = set()                           # 指令交任务：同一任务 5 个人都有，失败后别对下一个队员再跑一趟
    for mem, _ql in _turnin_order(m, party, forced_ids):
        for q in _ql:
            if q.get("status") != "complete":
                continue
            # 用户 2026-11-25「Murloc Poachers 交了还是 not rewardable」：服务器算任务进度把银行里的也算上（Linyeshthree
            # 背包 0 个 Murloc Fin、银行 18 个，日志显示 8/8），交的时候只从背包扣。背包里不够的先不去交，下次进城从银行取
            _short = _DOM_logistics_bags_bank._bag_short(mem, q)
            if _short:
                _INF.log_every(m.a, f"bagshort:{mem.name}:{q.get('id')}", 1800,
                          f"[交任务] {mem.name} 的 [{q.get('title')}] 日志显示完成，但背包里 "
                          + "、".join(f"{nm} {h}/{nd}" for nm, h, nd in _short) + "（其余在银行），先不去交，下次进城从银行取")
                continue
            try:   # P521：同一人同一任务 not rewardable ≥2 次且背包收集数没变，不再发令（除非用户指令强制）
                _nr = (mem.__dict__.get("_notrew") or {}).get(q.get("id"))
                if _nr and _nr[0] >= 2 and q.get("id") not in forced_ids:
                    _cur = tuple(sorted((int(o["item"]), _DOM_crafting_sessions._bag_count(mem, int(o["item"]))) for o in (q.get("objectives_progress") or [])
                                        if o.get("type") == "collect" and o.get("item")))
                    if _cur == _nr[1]:
                        _INF.log_every(m.a, f"notrew:{mem.name}:{q.get('id')}", 1800,
                                  f"[P521] {mem.name} 的 [{q.get('title')}] 已 {_nr[0]} 次 not rewardable 且收集数没变，不再专程去交")
                        continue
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p521err", 600, f"[P521] 判断出错：{repr(ex)[:100]}")
            forced = q.get("id") in forced_ids       # 用户指令要交的任务：跳过下面的「不专程去」类规则
            # 2026-11-25 第 3 条：日志快满、已完成没交的又多（log_pressure）时，「只给经验 / 低级 / 跨区 / 飞行预算」这类
            # 按价值的「不专程去」规则都不拦；怪营 / 热死亡点、步行太远、物体终点失败这些安全和可达性规则照旧
            relax = not forced and log_pressure(mem, party) and not _DOM_movement_travel._p720_wet_trip(party)   # P720：换区途中不放开
            if relax:
                _INF.log_every(m.a, f"logpress:{mem.name}", 1800,
                          f"[日志压力] {mem.name} 任务日志 {len(Q.quest_log(mem))}/{_CONST.QUEST_LOG_MAX}、已完成没交 "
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
                _INF.log_every(m.a, f"obj_wait_{q['id']}", 3600,
                          f"[{q['title']}] 终点是物体，服务器 api {api_build(m.a)} < {_B.OBJ_ENDER_BUILD} 还交不了，先不去")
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
                pts = [p for p in pts if _lib.dist(p, party.anchor) < _B.ZONE_RADIUS * 2]
                g = (Q.guide().get(q["id"]) or {}).get("ender") or {}
                if not pts and g.get("x") is not None:
                    pts = [[g["x"], g["y"], g["z"]]]
                pos = pts[0] if pts else None
            if not pos:
                # 2026-11-25：数据库里的交任务 NPC 位置原来只给指令任务用；攻略里没有的任务（Thunderbrew Lager 117）
                # 世界记录又没见过这个 NPC（Grimbooze Thunderbrew），就一直「不知道在哪」挂着不交
                pos = quest_ender_pos(m.map, q["id"])
            if not pos:
                _INF.log_every(m.a, f"noender:{q.get('id') or q['title']}", 1800,
                          f"[{q['title']}] 已完成，但不知道 {name} 在哪")      # 第 26 轮小问题：30 分钟一条
                continue
            # P720：用户指令去 Wetlands 途中（路线 399 起），离队长 >300 码的交任务点不专程去，免得换区时又走回头路
            if _p720_far(m, party, pos, forced):
                _INF.log_every(m.a, f"p720t:{q['id']}", 600,
                          f"[P720] 换区去 Wetlands 途中，[{q['title']}] 的交任务点 {name} 离队长 {round(_lib.dist(m.pos, pos))} 码，不专程去")
                continue
            # P514：撤退 / 取消行程后该 NPC 在 _npc_skip 里 30 分钟，用户指令交任务（forced）也不再下发同一 NPC 的行程
            try:
                _sk514 = getattr(party, "_npc_skip", {}).get(name, 0) if name else 0
                if _sk514 > time.time():
                    _INF.log_every(m.a, f"p514a:{q['id']}", 600,
                              f"[P514] {name} 刚因撤退 / 走不到被取消行程，[{q['title']}] 还有 "
                              f"{round((_sk514 - time.time()) / 60)} 分钟不再去" + ("（用户指令也不例外）" if forced else ""))
                    continue
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p514a_err", 300, f"[P514] 判断出错：{repr(ex)[:80]}")
            if skip_ok and defer_turn_in(m, party, q, pos):
                continue
            _qlv = q.get("level") or (Q.guide().get(q.get("id")) or {}).get("level")
            if skip_ok and low_far(m, party, _qlv, pos):
                _INF.log_every(m.a, f"lowturn:{q.get('id')}", 1800,
                          f"[{q['title']}]（{_qlv} 级）比队伍低 {_B.LOW_GAP} 级以上，交任务点 {round(_lib.dist(m.pos, pos))} 码，"
                          f"不专程去，路过 {_B.LOW_PASSBY} 码内再交")
                continue
            # 用户 2026-11-22：只有低等级成员手上有的低级任务（追平任务），交任务点在 CATCH_TURNIN_FAR 外就不专程去。
            # 11-22 00:00–02:00 全队为 10 级的 A Warrior's Training / Westfall Stew 从西部荒野跑回暴风城，两小时几乎没经验
            try:
                _hi = max(x.level or 0 for x in party.members)
                _holders = [x for x in party.members if any(qq.get("id") == q["id"] for qq in Q.quest_log(x))]
                if skip_ok and _qlv and _qlv <= _B.CATCH_LV[1] and _holders and all((x.level or 0) <= _hi - CATCH_GAP for x in _holders) \
                        and _lib.dist(m.pos, pos) > _B.CATCH_TURNIN_FAR:
                    _INF.log_every(m.a, f"catchturn:{q.get('id')}", 1800,
                              f"[{q['title']}]（{_qlv} 级）只有 {'/'.join(x.name for x in _holders)} 要交，交任务点 "
                              f"{round(_lib.dist(m.pos, pos))} 码，不专程去，路过 {_B.CATCH_TURNIN_FAR} 码内再交")
                    continue
            except Exception:   # noqa: BLE001
                pass
            far = party.__dict__.setdefault("_far_skip", {})
            # P268：「2 小时内不再考虑」的交任务点要先于 maybe_hearth 检查。原来 maybe_hearth（炉石 / 飞行）排在前面，
            # 22:17–22:25 Wiley the Black（Redridge，已判飞不过去、不步行去）每个 tick 仍被当飞行目的地，
            # 全队 Thor ↔ Dungar 来回飞，60 分钟经验 0–86
            hard = party.__dict__.setdefault("_far_hard", {})   # 安全 / 可达性原因记下的跳过：日志压力下也照旧
            try:                          # P559：guide_turnin 写的全队封印（走不到 2 人次），brain 选目标也读，同步进 far / hard
                _seal = Q.turnin_sealed(q["id"])
                if _seal and not forced:
                    far[q["id"]] = max(far.get(q["id"], 0), _seal)
                    hard[q["id"]] = far[q["id"]]
                    _INF.log_every(m.a, f"p559:{q['id']}", 600, f"[P559] [{q['title']}] 交任务点全队封印中，"
                                                          f"{round((_seal - time.time()) / 60)} 分钟内不再去")
                    continue
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p559_err", 300, f"[P559] 读封印出错：{repr(ex)[:80]}")
            if far.get(q["id"], 0) > time.time() and hard.get(q["id"], 0) > time.time() and not forced and _hard_expired(party, q["id"]):
                _INF.log_every(m.a, f"p824x:{q['id']}", 600, f"[P824] [{q['title']}] 队伍等级比记下「不再考虑」时涨了 3 级以上，重新评估")
            # P900（主 agent 13:59 热修，原记 P845/P846；supervisor 的 P844/P845/P846 是别的方案）：far_skip 不落盘（或比 hard 先到期）时，只剩 hard 记录，原来要求两者都有效，hard 就被绕过。
            # 11-30 13:46 far_skip 为空、A Watchful Eye 的 hard 还剩 53 分钟，日志压力又发了飞 Redridge 的行程
            if (not forced and hard.get(q["id"], 0) > time.time()) and far.get(q["id"], 0) <= time.time():
                far[q["id"]] = hard[q["id"]]
            if far.get(q["id"], 0) > time.time() and (skip_ok or (not forced and hard.get(q["id"], 0) > time.time())):
                if not skip_ok:   # P824：日志压力下仍被（跨重启保留的）hard 记录拦住，留一条日志供复查
                    _INF.log_every(m.a, f"p824:{q['id']}", 900, f"[P824] [{q['title']}] 有「{round((far[q['id']] - time.time()) / 60)} 分钟内不再考虑」的安全 / 可达性记录，日志压力也不去")
                continue                  # 指令交任务（forced）不看这里的跳过记录：下面的怪营 / 路线检查会按 forced 重新判断
            try:      # P758：P168 因「路线穿营地圈」放弃的任务，15 分钟内即使日志压力（skip_ok=False）也不再去
                if not forced and party.__dict__.get("_far_route", {}).get(q["id"], 0) > time.time():
                    _INF.log_every(m.a, f"p758h:{q['id']}", 300,
                              f"[P758] [{q['title']}] 刚因路线穿营地圈放弃，{round((party._far_route[q['id']] - time.time()) / 60)} 分钟内不放开（日志压力也一样）")
                    continue
            except Exception as ex758:   # noqa: BLE001
                _INF.log_every(m.a, "p758herr", 300, f"[P758] 读路线放弃记录出错：{repr(ex758)[:80]}")
            # P382：23:20–23:44 全队为 Captain's Footlocker / Stormpike's Delivery 等交任务点先飞 / 读炉石，到了才因
            # 「80 码内 16 只怪」或「离交任务点仍 4429 码」放弃，30 分钟飞 4 次 + 炉石 1 次、只打 1 场。
            # 目标点是怪营 / 热死亡点的，出发前（飞行、炉石之前）就放弃；炉石点离交任务点仍 >FAR_TURNIN 的，不读炉石。
            if _lib.dist(m.pos, pos) > 100:
                # 2026-11-24：用户指令要交的任务（forced）不看 _far_skip，原来每个 tick 都重算一遍营地风险、写一次
                # party_A.json、打一条日志（13:07–13:42 共 500 多条）。结论缓存 10 分钟
                _cc = party.__dict__.setdefault("_camp_chk", {})
                _c = _cc.get(q["id"])
                if _c and time.time() - _c[0] < 600 and len(_c) > 2 and _c[2] == forced:
                    _why0 = _c[1]
                else:
                    _why0 = _DOM_survival_death_retreat._turnin_camp_risk(m, party, pos, forced)
                    _cc[q["id"]] = (time.time(), _why0, forced)
                if _why0:
                    if far.get(q["id"], 0) <= time.time() and not forced:
                        # P704：只因「路线穿圈」放弃的（终点没问题）只躲 15 分钟、日志压力下可放开（不写 hard）；终点原因照旧 2 小时
                        _route704 = _why0.startswith("路线穿过营地危险区") or _why0.startswith("路线穿过冻结圈")   # P839：冻结圈拦路同样只躲 15 分钟，不写 12 小时 hard
                        far[q["id"]] = time.time() + (900 if _route704 else 2 * 3600 if "怪" in _why0 else FAR_SKIP)
                        if _route704:      # P758：路线穿圈的 15 分钟记录日志压力下也不放开
                            party.__dict__.setdefault("_far_route", {})[q["id"]] = far[q["id"]]
                        if not _route704:
                            far[q["id"]] = time.time() + _hard_ttl(party, q["id"])   # P824：怪营 / 不可达不会因时间变化，12 小时
                            hard[q["id"]] = far[q["id"]]
                        else:
                            _INF.log_every(m.a, f"p704s:{q['id']}", 900, f"[P704] [{q['title']}] 仅路线穿圈，15 分钟后再试（原 2 小时）")
                        party.save()
                    _INF.log_every(m.a, f"giveup0:{q['id']}", 600,
                              f"[P168/P382] 放弃去 {name} 交 [{q['title']}]（{round(_lib.dist(m.pos, pos))} 码）：{_why0}（飞行 / 炉石之前判断）")
                    continue
            _hearth_ok = bool(forced or not party.home or _lib.dist(party.home, pos) <= _B.FAR_TURNIN)
            # P382 第二部分：送信链（Messenger to Stormwind → Westfall 等）每一环都是跨区交任务、只给经验，
            # 00:00 前 60 分钟为它飞了 6 次、只打 2–3 场。60 分钟内已飞 ≥2 次时，跨区且没有物品奖励的交任务不再专程去，30 分钟后再看
            try:
                _ft = [t for t in party.__dict__.get("_fly_ts", []) if time.time() - t < 3600]
                if skip_ok and len(_ft) >= 2 and _lib.dist(m.pos, pos) > 800:
                    _gq0 = Q.guide().get(q["id"]) or {}
                    if (not _gq0.get("reward_items") and not _gq0.get("reward_choices")) \
                            or (_gq0.get("xp_full") or 9999) < 500:     # 第 190 轮：送信类（经验 <500）有物品奖励也算
                        far[q["id"]] = time.time() + 1800
                        party.save()
                        _lib.log(m.a, f"[P382] 60 分钟内已飞 {len(_ft)} 次，[{q['title']}]（{name}，{round(_lib.dist(m.pos, pos))} 码）"
                                 f"跨区只给经验，不专程去，30 分钟后再看")
                        continue
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p382_budget", 600, f"[P382] 飞行预算判断出错：{repr(ex)[:80]}")
            if skip_ok and far_trip_blocked(m, party, pos, f"交 [{q['title']}]（{name}）"):
                far[q["id"]] = time.time() + 1200          # 用户 2026-11-23：本区有事做时，跨区交任务 20 分钟后再看
                continue
            try:      # P786：长途交任务在飞行前就查终点步行末段：09:53 飞铁炉堡去 Menethil 交任务，落地后 10:05 才被 [高等级区] 拒绝（飞行 + 12 分钟白费）。
                # 步行起点取「全队开过点的飞行点里离终点最近的」（比现在更近才算），没有就取现在的位置，沿用后面那一处 _line_high(above=4)
                if _lib.dist(m.pos, pos) > _B.FLY_FAR_WALK and _p786_hz_check(m, party, q, name, pos, far, forced):
                    continue
            except Exception as ex786:   # noqa: BLE001
                _INF.log_every(m.a, "p786err", 300, f"[P786] 飞行前检查步行末段出错：{repr(ex786)[:80]}")
            # P484：[高等级区] 拒绝缓存要在 maybe_hearth（飞行 / 炉石）之前查。原来缓存检查在飞行之后，
            # 22:53 冷却到期后先飞 Thor（5011 码行程）、到了才被 [高等级区] 拒绝，20 分钟几乎没有战斗
            if forced and time.time() - party.__dict__.get("_hi_reject", {}).get(q["id"], 0) < HI_REJECT_TTL \
                    and party.__dict__.get("_hi_reject", {}).get(q["id"], 0) >= _B._HIREJ_EPOCH:
                continue
            if _DOM_common_helpers.maybe_hearth(m, party, pos, hearth_ok=_hearth_ok):
                return True
            if not forced and obj_ok and Q.is_object_ender(q["id"]) and party.__dict__.get("_obj_fail_n", {}).get(q["id"]) \
                    and _lib.dist(m.pos, pos) > 300:
                # P50 补充：物体终点失败过以后只顺路（300 码内）再试，不再把全队从 1400–1750 码外专程拉回去
                _INF.log_every(m.a, f"objfar_{q['id']}", 1800,
                          f"[{q['title']}] 物体终点失败过，离它 {round(_lib.dist(m.pos, pos))} 码，不专程去，路过 300 码内再试")
                continue
            if _lib.dist(m.pos, pos) > _B.FAR_TURNIN and not forced:
                # P43：B 03:10 直线步行 4869 码去暴风城找 Furen Longbeard（要坐地铁），走进了 Searing Gorge。
                # 飞不过去、炉石也不顺路的超远交任务点不步行去，2 小时内不再考虑（写盘）。
                # 能坐地铁的跨城行程已经在上面 maybe_hearth → tram.maybe_tram 里走了；走到这里说明地铁也不合适 / 失败了
                far[q["id"]] = time.time() + _hard_ttl(party, q["id"])   # P824：飞不过去这个事实不随时间变，12 小时
                hard[q["id"]] = far[q["id"]]
                party.save()
                _lib.log(m.a, f"[{q['title']}] 的交任务点 {name} 在 {round(_lib.dist(m.pos, pos))} 码外，飞不过去，"
                         f"不步行去（12 小时内不再考虑，[P824] 或队伍升 3 级）")
                Q._turnin_issue(m, q, {"name": name, "x": pos[0], "y": pos[1]}, False,
                                [f"交任务点太远（{round(_lib.dist(m.pos, pos))} 码），不步行去"])
                continue
            gq = Q.guide().get(q["id"]) or {}
            ez = (gq.get("ender") or {}).get("zone_guess")
            if skip_ok and ez and m.st.get("zone") and ez != m.st.get("zone") and _lib.dist(m.pos, pos) > CROSS_ZONE_TURNIN \
                    and not gq.get("reward_items") and not gq.get("reward_choices"):
                # P57 第 2 条：A 12:26 为送信任务 Continue to Stormwind（只有经验）从 Westfall 步行 2048 码去暴风城，
                # 卡了 15 分钟、10 分钟后又去。交任务点在别的区域、奖励没有物品、又飞不过去（上面 maybe_hearth
                # 已试过飞行）时不专程去，2 小时内不再考虑，等路过或能飞再交
                far[q["id"]] = time.time() + FAR_SKIP
                party.save()
                _lib.log(m.a, f"[{q['title']}] 的交任务点 {name} 在 {ez}（{round(_lib.dist(m.pos, pos))} 码，"
                         f"队伍在 {m.st.get('zone')}），只给经验又飞不过去，不专程去（2 小时内不再考虑）")
                continue
            d_start = _lib.dist(m.pos, pos)
            # P168(a)：08:33 全队去 Rolf's corpse（Murloc 村中央，约 17 只 9–10 级怪）交只给 ~210 经验的任务，3 分钟 8 死 5 团灭。
            # 出发前看目标点：80 码内敌对怪 ≥8 只（DB 刷新点）、或点旁 130 码内有热死亡点，就放弃该交任务行程；
            # 物体终点 + 只给经验 + 任务等级比队伍低 3 级以上，也不专程去（路过 300 码内再交）
            if d_start > 100:
                _why = _DOM_survival_death_retreat._turnin_camp_risk(m, party, pos, forced)   # 用户指令也要看：11-22 指令交 Rolf's corpse 时没查怪群
                if skip_ok and not _why and obj_ok and Q.is_object_ender(q["id"]) and not gq.get("reward_items") \
                        and not gq.get("reward_choices") and _qlv and _qlv <= _DOM_common_helpers.party_level(party) - 3 \
                        and d_start > _B.LOW_PASSBY:
                    _why = f"物体终点、只给经验、{_qlv} 级比队伍（{_DOM_common_helpers.party_level(party)}）低 3 级以上，不专程去"
                if _why:
                    # P839：冻结圈（freeze_zones.json）拦路也是临时的，原来带「（怪营）」被当 hard 记 12 小时，圈 08:00 到期后记录仍到 15:18；改按 15 分钟、不写 hard
                    _route704 = _why.startswith("路线穿过营地危险区") or _why.startswith("路线穿过冻结圈")   # P704：只因路线穿圈，15 分钟、不写 hard
                    far[q["id"]] = time.time() + (900 if _route704 else 2 * 3600 if "怪" in _why else FAR_SKIP)
                    if _route704:          # P758：路线穿圈的 15 分钟记录日志压力下也不放开
                        party.__dict__.setdefault("_far_route", {})[q["id"]] = far[q["id"]]
                    if ("怪" in _why or "死亡" in _why) and not _route704:
                        far[q["id"]] = time.time() + _hard_ttl(party, q["id"])   # P824：12 小时
                        hard[q["id"]] = far[q["id"]]
                    party.save()
                    _INF.log_every(m.a, f"giveup1:{q['id']}", 30,
                              f"[P168] 放弃去 {name} 交 [{q['title']}]（{round(d_start)} 码）：{_why}")
                    continue
            # P18 / P31：单程 >500 码先等队员到 30 码内再出发（最多等 60 秒）。原来只对没有治疗的 ≤2 人小队，
            # A 队（3 人有牧师）长途交任务时拉开几百码，潜行者落单连死 3 次，所以对所有小队生效
            if _lib.dist(m.pos, pos) > 500:
                apart = [f for f in party.followers if f.st.get("pos")
                         and _lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 30]
                ws = party.__dict__.setdefault("_turnin_wait", {})
                if apart:
                    ws.setdefault(q["id"], time.time())
                    if time.time() - ws[q["id"]] < 60:
                        if time.time() - getattr(party, "_turnin_wait_log", 0) > 30:
                            party._turnin_wait_log = time.time()
                            _lib.log(m.a, f"长途交 [{q['title']}]（{round(_lib.dist(m.pos, pos))} 码），先等队员到身边再出发")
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
                _INF.log_every(m.a, "p239", 300, f"[P239] 为奖励腾格子出错：{repr(ex)[:80]}")
            # 用户 2026-11-22「为啥跑到高等级区域了没有主动避开」：17:47 用户指令去 Rolf's corpse（艾尔文东边）交任务，
            # 从哨兵岭走的路线贴着暮色森林西边（乌鸦岭 24 级、恐狼 20–21 级），18:11 全队进了暮色森林，之后死了 200 多次。
            # 用户指令也不例外：路线上有比队伍最高等级高 4 级以上的怪，又飞不过去（上面 maybe_hearth 已试过），就不走这趟
            if d_start > 300:
                # 用户 2026-11-25：22:34 去暮色森林夜色镇的 Chef Grual 交 Jitters' Growling Gut（只给经验），穿过赤脊山西边，
                # 22:36 队长被 Ribchaser 等 3 只怪围死。交任务 NPC 本身在高等级区（探索等级 ≥ 队伍最低 + HIGH_ZONE_ABOVE）时，
                # 非指令任务不专程去，记成安全原因的跳过（_far_hard，日志压力下也不放）
                try:
                    _alv = _B._area_level(m.map, pos)
                    _plv = min([x.level for x in party.members if x.level] or [m.level or 1])
                    if not forced and _alv is not None and _alv >= _plv + _B.HIGH_ZONE_ABOVE:
                        far[q["id"]] = time.time() + _hard_ttl(party, q["id"])   # P824：12 小时
                        hard[q["id"]] = far[q["id"]]
                        party.save()
                        _INF.log_every(m.a, f"hizone_npc:{q['id']}", 1800,
                                  f"[高等级区] {name} 在 {_alv} 级区域（队伍最低 {_plv} 级），不专程去交 [{q['title']}]，2 小时内不再考虑")
                        continue
                except Exception:   # noqa: BLE001
                    pass
                # P482：forced（用户指令）不看 _far_skip，原来 [高等级区] 拒绝后每个 tick 都重算、同一秒打 6 行
                # （run.log 22:43–22:46 共 1000+ 行）。拒绝结论按任务缓存 10 分钟，期间直接跳过，日志每任务 10 分钟一条
                _hr = party.__dict__.setdefault("_hi_reject", {})
                # 判断规则改了（热更新）以后，之前的拒绝结论作废重判（_HIREJ_EPOCH 每次加载模块重置）
                if time.time() - _hr.get(q["id"], 0) < HI_REJECT_TTL and _hr.get(q["id"], 0) >= _B._HIREJ_EPOCH:
                    continue
                _hi = _DOM_common_helpers._line_high(m, party, m.pos, pos, above=4)
                if _hi:
                    _hr[q["id"]] = time.time()
                    far[q["id"]] = time.time() + _hard_ttl(party, q["id"])   # P824：12 小时
                    hard[q["id"]] = far[q["id"]]   # P787：路线危险是安全原因，日志压力（skip_ok=False）下也不放开
                    party.save()
                    _INF.log_every(m.a, f"hireject:{q['id']}", 600,
                              f"[高等级区] 去 {name} 交 [{q['title']}] 的路线经过 {[round(v) for v in _hi[0][:2]]}"
                              f"（{_hi[1]}），不走这趟，2 小时内不再考虑" + ("（用户指令也不例外，2 小时后再判）" if forced else ""))
                    continue
            _lib.log(m.a, f"全队去 {name} 交 [{q['title']}]（{round(_lib.dist(m.pos, pos))} 码，{_DOM_movement_travel.eta_txt(_lib.dist(m.pos, pos))}）"
                     + ("（用户指令）" if forced else ""))
            if forced:
                order_turnin_try(m, q["id"])
                _tried_now.add(q["id"])
            res = party.at_npc(name, pos, turnin_accept_fn(party))
            # P514：at_npc 因撤退取消 / NPC 在 30 分钟黑名单里返回 {}，原来继续走下面的 guide_turnin（[攻略] 交不了，查攻略），
            # 它自己 goto 攻略坐标，13:29:14 撤退后 33 秒又「全队去 Captain Grayson 交」。黑名单中的 NPC 不再往下走
            try:
                if not any(res.values()) and name and getattr(party, "_npc_skip", {}).get(name, 0) > time.time():
                    far[q["id"]] = max(far.get(q["id"], 0), party._npc_skip[name])
                    hard[q["id"]] = far[q["id"]]
                    party.save()
                    _INF.log_every(m.a, f"p514b:{q['id']}", 300,
                              f"[P514] 去 {name} 交 [{q['title']}] 被取消 / {name} 在黑名单，不转 [攻略] 重试，"
                              f"{round((party._npc_skip[name] - time.time()) / 60)} 分钟内不再去")
                    continue
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p514b_err", 300, f"[P514] 判断出错：{repr(ex)[:80]}")
            if any(res.values()):
                party.__dict__.setdefault("_obj_fail_n", {}).pop(q["id"], None)
                party.route_done.add(q["id"])
                party.save()
                party.focus = None
                party.cleanup = True
                # P485：23:32 全队交完 Captain's Footlocker（Murloc 营里的物体终点，7 只活怪）就地逗留，26 秒后 1 人死、
                # 2 分钟内 5 人团灭。交完后终点 60 码内活着的敌对怪 ≥5 只，马上往外撤 150 码，不在原地接着做别的
                try:
                    _live = [e for e in (m.look(limit=60) or []) if e.get("kind") == "creature" and e.get("alive", True)
                             and e.get("reaction") == "hostile" and e.get("pos") and (e.get("level") or 0) >= (_DOM_common_helpers._min_lvl(party) or 1) - 6
                             and _lib.dist(pos, (e["pos"]["x"], e["pos"]["y"]) if isinstance(e["pos"], dict) else tuple(e["pos"][:2])) <= 60]
                    if len(_live) >= 5:
                        party.__dict__.setdefault("_hi_reject", {})[q["id"]] = time.time()
                        _lib.log(m.a, f"[P485] 交完 [{q['title']}] 后终点 60 码内还有 {len(_live)} 只敌对怪"
                                 f"（{_live[0].get('name')} 等），不逗留，全队往外撤 150 码")
                        _DOM_common_helpers._retreat_from(m, party, (pos[0], pos[1]), f"[{q['title']}] 终点是怪营（{len(_live)} 只）", d=150)
                except Exception as ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p485", 300, f"[P485] 终点怪数判断出错：{repr(ex)[:80]}")
                return True
            # turn-in failed → consult the guide and try what it says (exact spot / object / direct)
            # 用户 2026-11-22 观察到：13:02–13:06 法师交 Westfall Stew 一直报「no bag space for the reward item」，
            # 队伍每 30 秒在 Salma 旁重交一次。交不了的人背包没空格时先清包（force_sell），这个任务 10 分钟内不再试
            _full = [mem for mem in party.members if mem.bag_items().get("slots_free", 16) <= 0
                     or time.time() - getattr(mem, "_turnin_nospace", 0) < 60]
            # 用户 2026-11-23：先就地丢低价值垃圾腾格子，下一轮直接重交；丢不出来才去清包
            if _full and sum((_B.field_drop_junk(mem, why=f"[{q['title']}] 奖励放不下") or free_reward_slot(mem)) for mem in _full) > 0:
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
                _lib.log(m.a, f"[{q['title']}] 交不了：{'、'.join(x.name for x in _full)} 背包满了放不下奖励，先清包，10 分钟后再交")
                return True
            fixed = False
            for mem in party.members:
                if Q.turnin_sealed(q["id"]):           # P559：前一个人试完刚封印，后面的人不再各试一遍
                    break
                try:                                   # P210：读任务日志超时（TimeoutError）当作状态未知，下个 tick 再查
                    _done = any(x["id"] == q["id"] and x.get("status") == "complete" for x in Q.quest_log(mem, fresh=True))
                except Exception as ex:   # noqa: BLE001
                    _INF.log_every(mem.a, "p210ql", 300, f"[P210] 读任务日志出错（{repr(ex)[:60]}），下个 tick 再查")
                    continue
                if _done:
                    try:
                        n, _ = Q.guide_turnin(mem, q)
                    except Exception as ex:   # noqa: BLE001
                        _lib.log(mem.a, "guide turn-in error:", repr(ex)[:100])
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
                _lib.log(m.a, f"{name} 是物体交任务点，接口不支持，3 小时内不再去（先做别的任务）")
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
                _lib.log(m.a, f"在物体 {name} 交 [{q['title']}] 失败（第 {nfail[q['id']]} 次），{dur // 60} 分钟后再试")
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
                _lib.log(m.a, f"找不到 {name}（出发时 {round(d_start)} 码），[{q['title']}] 2 小时内不再专程去")
                Q._turnin_issue(m, q, {"name": name, "x": pos[0], "y": pos[1]}, False,
                                [f"长途 {round(d_start)} 码没走到交任务点，停 2 小时"])
                continue
            _lib.log(m.a, f"找不到 {name}，10 分钟内不再去这个 NPC")
    if forced_ids:
        # 2026-11-25：指令「西部荒野交 117 / 138 / 103」生效 97 分钟没有任何一次出发，日志里也看不出卡在哪。
        # 指令交任务这一轮什么都没做时，记一行每个任务的状态（10 分钟一条）
        try:
            _why = []
            for _qid in sorted(forced_ids):
                _hold = [x.name for x in party.members for qq in Q.quest_log(x) if qq.get("id") == _qid]
                _done = [x.name for x in party.members for qq in Q.quest_log(x) if qq.get("id") == _qid and qq.get("status") == "complete"]
                _ep = quest_ender_pos(m.map, _qid)
                _why.append(f"{_qid}：有 {len(_hold)} 人/完成 {len(_done)} 人、等齐={turnin_ready(party, _qid)}、"
                            f"交任务点={'有' if _ep else '数据库没有'}"
                            f"{'、' + str(round(_lib.dist(m.pos, _ep))) + ' 码' if _ep else ''}"
                            f"、物体跳过={round(max(0, (party.__dict__.get('obj_skip') or {}).get(_qid, 0) - time.time()) / 60)} 分"
                            # P513：没有失败记录时 get 返回 0，now − 0 被打成 1795583204 秒前；没记录就写「无」
                            f"、NPC 失败={_DOM_logistics_bags_bank._npcf_txt(party, Q.ender_name(m, {'id': _qid, 'objectives': ''}, party.givers))}")
            _INF.log_every(m.a, "order_turnin_idle", 600, "[指令] 交任务这一轮没有动作：" + "；".join(_why))
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "order_turnin_idle_err", 600, f"[指令] 交任务诊断出错：{repr(ex)[:100]}")
    return False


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


def _quest_underwater(m, qid):
    """P397：03:09 focus 变成 Hilary's Necklace（3741），Glinting Mud 10 个全在湖底（z≈42，水面 z≈57），
    03:10–03:11 三人游泳 41–43 秒折返 6 次。攻略里某个目标的来源全是 object_loot、且这些物体的 DB 刷新点
    全在 T.WET_NOGO 框内（≥80%，Glinting Mud 10 个里有 1 个在框北缘外 13 码）并低于 50（水面以下 ≥7 码）→ 这个任务当不可做。"""
    key = (m.map, qid)
    if key in _B._UW_CACHE:
        return _B._UW_CACHE[key]
    res = False
    try:
        g = Q.guide().get(qid) or {}
        for o in g.get("objectives") or []:
            srcs = o.get("sources") or []
            if not srcs or any(s.get("kind") != "object_loot" for s in srcs):
                continue
            pts = []
            for s in srcs:
                pts += db_object_spawns(m.map, s.get("name")) if s.get("name") else []
            if pts and all(p[2] <= 50 for p in pts) and sum(1 for p in pts if T.in_wet_nogo(m.map, p)) >= 0.8 * len(pts):
                res = True
                break
    except Exception:   # noqa: BLE001
        res = False
    _B._UW_CACHE[key] = res
    return res


def _p672_dungeon_only(qid):
    """P672：quests.json 没有条目的任务，用 classic.db 查来源：要的物品 / 怪的刷新点在开放世界（map 0/1）一个都没有，
    只在副本地图 → 返回副本地图号（真值），否则 None。查不到来源（无掉落行、无刷新点）一律返回 None 不拦。
    Type 81（副本任务）只记日志，不单独当拦截条件（极少数能在开放世界做）。"""
    if qid in _B._P672_CACHE:
        return _B._P672_CACHE[qid]
    res = None
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{Q._DB_FILE}?mode=ro", uri=True)
        try:
            r = db.execute("SELECT Type, ReqItemId1, ReqItemId2, ReqItemId3, ReqItemId4, ReqCreatureOrGOId1, "
                           "ReqCreatureOrGOId2, ReqCreatureOrGOId3, ReqCreatureOrGOId4 FROM quest_template WHERE entry = ?",
                           (qid,)).fetchone()
            if r:
                maps = {}                      # 地图号 → 刷新点数（只统计这个任务需要的来源）
                for it in [x for x in r[1:5] if x]:
                    for mp, n in db.execute(
                            "SELECT c.map, COUNT(*) FROM creature_loot_template l JOIN creature_template t ON t.LootId = l.entry "
                            "JOIN creature c ON c.id = t.Entry WHERE l.item = ? GROUP BY c.map", (it,)):
                        maps[mp] = maps.get(mp, 0) + n
                for cid in [x for x in r[5:9] if x and x > 0]:
                    for mp, n in db.execute("SELECT map, COUNT(*) FROM creature WHERE id = ? GROUP BY map", (cid,)):
                        maps[mp] = maps.get(mp, 0) + n
                if maps and not any(mp in (0, 1) for mp in maps):
                    res = sorted(maps)[0]
        finally:
            db.close()
    except Exception:   # noqa: BLE001
        res = None
    _B._P672_CACHE[qid] = res
    return res


def _p793_eff_level(qid, qlv):
    """P793：声望类任务（A Donation of Wool：QuestLevel 60、MinLevel 12，只收 Wool Cloth×60）QuestLevel 不代表战斗难度。
    QuestLevel − MinLevel > 20 且没有击杀/物体目标（只要物品）时，用 MinLevel 当等级。出错返回原值。"""
    if not qlv or not qid:
        return qlv
    if qid not in _B._P793_CACHE:
        res = None
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{Q._DB_FILE}?mode=ro", uri=True)
            try:
                r = db.execute("SELECT MinLevel, ReqCreatureOrGOId1, ReqCreatureOrGOId2, ReqCreatureOrGOId3, ReqCreatureOrGOId4, "
                               "ReqItemId1, ReqItemId2, ReqItemId3, ReqItemId4 FROM quest_template WHERE entry = ?", (qid,)).fetchone()
            finally:
                db.close()
            if r and r[0] and not any(r[1:5]) and any(r[5:9]):
                res = int(r[0])
        except Exception:   # noqa: BLE001
            res = None
        _B._P793_CACHE[qid] = res
    mn = _B._P793_CACHE[qid]
    if mn and qlv - mn > 20:
        return mn
    return qlv


def _forced_order(party, qid):
    """当前指令步骤是 force 的 quest 步骤，且 qid 还没做完。"""
    o = party.__dict__.get("_order") or {}
    return bool(qid) and o.get("do") == "quest" and bool(o.get("force")) and qid in (o.get("left") or [])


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
        if now - t0 < _B.SRC_STARVE_S or now - lt < _B.SRC_STARVE_S:
            continue
        if not _collect_db_spawns(m, party, q, k[1]):
            _INF.log_every(m.a, f"starve_nodb:{q}:{k[1]}", 1800,
                      f"[来源没去处] 物品 {k[1]}（任务 {q}）{round((now - t0) / 60)} 分钟 0 趟，DB 里也没有上限内的来源")
            continue
        seen[(q, k)] = now
        party._src_lock_v = (q, k, now + SRC_LOCK_S)
        party._src_arr = None
        _lib.log(m.a, f"[锁定来源] {k[1]}（任务 {q}）{round((now - t0) / 60)} 分钟一趟都没去，"
                 f"接下来 {SRC_LOCK_S // 60} 分钟只刷它")
        return True
    return False


def _order_zone_ok(step):
    """用户 2026-11-27「把卖鱼的任务做完」：指令步骤带 "zone_ok": [[x, y, r], ...] 时，执行这一步期间
    这些圈不算营地危险区，也不算湖框（湖框只放行 z ≥ T.WET_OK_MIN_Z 的岸边 / 浅水）。每次读指令续期 180 秒。"""
    try:
        until = time.time() + 180
        for z in step.get("zone_ok") or []:
            x, y, r = float(z[0]), float(z[1]), float(z[2])
            _B._CAMP_OK[(x, y)] = (r, until)
            T.WET_OK[(0, x, y)] = (r, until)
    except Exception:   # noqa: BLE001
        pass


def _quest_items(m):
    names = set()
    for q in Q.quest_log(m):
        for o in q.get("objectives_progress") or []:
            if o.get("type") == "collect" and o.get("name"):
                names.add(o["name"])
    return names


def _quest_req_ids(level):
    """用户 2026-11-25「任务物品不要存到银行」：classic.db 里 QuestLevel 在 [level-5, level+10] 的任务要收集的物品 id。"""
    key = int(level) // 5
    if key not in _B._QREQ:
        s = set()
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            for row in db.execute("SELECT ReqItemId1, ReqItemId2, ReqItemId3, ReqItemId4 FROM quest_template "
                                  "WHERE QuestLevel BETWEEN ? AND ?", (key * 5 - 5, key * 5 + 14)):
                s |= {int(i) for i in row if i}
            db.close()
        except Exception:   # noqa: BLE001
            pass
        _B._QREQ[key] = s
    return _B._QREQ[key]


def _quest_bank_take(mem):
    """任务日志里要收集、背包里不够、银行记录里有的物品 id（每种取一次，一次取一组）。"""
    try:
        bank = _DOM_crafting_sessions._crafting().bank_mem(mem)
    except Exception:   # noqa: BLE001
        return []
    out = []
    for q in Q.quest_log(mem):
        for o in q.get("objectives_progress") or []:
            iid = int(o.get("item") or 0)
            if o.get("type") == "collect" and iid and iid in bank and _DOM_crafting_sessions._bag_count(mem, iid) < int(o.get("need") or 0) \
                    and iid not in out:
                out.append(iid)
    return out


def _bank_unskip(mem):
    """quest_skips.json 里标了 bank_unskip 的任务：背包里的收集物品够了就删掉跳过记录（用户 2026-11-25 Murloc Poachers）。"""
    try:
        d = _B._load_skips()
        changed = False
        for q in Q.quest_log(mem):
            v = d.get(q.get("id"))
            if v and v.get("bank_unskip") and q.get("status") == "complete" and not _DOM_logistics_bags_bank._bag_short(mem, q):
                d.pop(q["id"])
                Q.SKIP_QUESTS.discard(q["id"])
                changed = True
                _lib.log(mem.a, f"[任务跳过] {mem.name} 背包里 [{q.get('title')}] 的物品够了，恢复这个任务")
                continue
            # 用户 2026-11-29「践踏之爪这个任务是可以完成的」：Tramping Paws 14:05 按「46 分钟进度没变」跳过（进度 68%），
            # 之后顺路打怪涨到 Gnoll 15/15、Mongrel 4/10（80%），跳过记录还在，队伍一直不回去。
            # _stall_watch 写的跳过（带 progress）：现在进度比记录时高 5 个点以上就恢复
            if v and v.get("progress") is not None and q.get("status") == "incomplete":
                ob = [o for o in q.get("objectives_progress") or [] if o.get("need")]
                if ob:
                    pct = round(100 * sum(min(o.get("have") or 0, o["need"]) for o in ob) / sum(o["need"] for o in ob))
                    if pct >= (v.get("progress") or 0) + 5:
                        d.pop(q["id"])
                        Q.SKIP_QUESTS.discard(q["id"])
                        changed = True
                        _lib.log(mem.a, f"[任务跳过] [{q.get('title')}] 进度 {v.get('progress')}% → {pct}%，有进展，恢复这个任务")
        if changed:
            _save_skips(d)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(mem.a, "bankunskip_err", 1800, f"[任务跳过] 恢复出错：{repr(ex)[:80]}")


def learn_talents(m):
    """10 级起每级 1 点天赋：按 guide/data/talents.json 里本职业的加点顺序（每条 level / talent_id / rank），
    把服务器上还没点到的依次补上，直到没有剩余点数。顺序里的天赋点不上（前置不满足等）就跳过，记一次日志。"""
    build = (_B._TALENTS.get("classes") or {}).get(m.cls.capitalize()) or {}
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
            _lib.log(m.a, f"[天赋] {step.get('talent')} {want} 级点不上：{str(r['error'])[:80]}")
            continue
        rank[tid] = rank[tid] + 1
        free -= 1
        spent += 1
        _lib.log(m.a, f"[天赋] {step.get('tree')} · {step.get('talent')} → {rank[tid]} 级（{build.get('build', '')}）")
    return spent


def quest_item_vendors(map_id, item_id):
    """数据库里卖这个物品的商人：[(名字, (x, y, z))]。"""
    key = (map_id, item_id)
    if key not in _B._QITEM_VENDORS:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT DISTINCT t.name, c.position_x, c.position_y, c.position_z FROM npc_vendor v "
                "JOIN creature_template t ON t.entry = v.entry JOIN creature c ON c.id = v.entry "
                "WHERE v.item = ? AND c.map = ?", (item_id, map_id)).fetchall()
            _B._QITEM_VENDORS[key] = [(r[0], (r[1], r[2], r[3])) for r in rows]
        except Exception:   # noqa: BLE001
            _B._QITEM_VENDORS[key] = []
    return _B._QITEM_VENDORS[key]


def group_buy_quest_items(m, party):
    """任务要的物品只有商人卖、没有怪掉（Beer Basted Boar Ribs 的 Rhapsody Malt）：全队去最近的卖家买齐。
    原来这类物品被当成刷新点去找，走到一个没有意义的坐标卡住，任务一直停在 0/1。"""
    if party.cleanup or any(x.st.get("combat") for x in party.members):
        return False
    tried = party.__dict__.setdefault("_qitem_t", {})
    want = {}                     # item id -> {"name", "need": {member name: count}}
    giveup = set(Q.SKIP_QUESTS) | set(getattr(RC.book(party), "SKIP_QUESTS", ()) or ())   # P372：已放弃的任务不再专程买物
    for x in party.members:
        for q in Q.quest_log(x):
            if q.get("status") != "incomplete" or q.get("id") in giveup:
                continue
            for o in q.get("objectives_progress") or []:
                iid = o.get("item")
                if o.get("done") or o.get("type") != "collect" or not Q.vendor_only(iid):
                    continue
                if time.time() - tried.get(iid, 0) < QITEM_TRIP_CD:
                    continue
                w = want.setdefault(iid, {"name": o.get("name"), "need": {}, "quest": q.get("id"), "last": True})
                w["need"][x.name] = max(w["need"].get(x.name, 0), (o.get("need") or 1) - (o.get("have") or 0))
                if any(not p.get("done") for p in q.get("objectives_progress") or [] if p is not o):
                    w["last"] = False             # 这个任务还有别的目标没做完
    best = None
    bad = party.__dict__.setdefault("_qitem_bad", {})      # 走到了却买不到的商人，2 小时内换别家
    if not getattr(party, "_qbad_reset", False):
        party._qbad_reset = True                            # 旧规则「没走到也拉黑」留下的记录清掉一次
        bad.clear()
    for iid, w in want.items():
        # 用户 2026-11-28「干烤狼肉串看起来少一个 npc 卖的材料，为啥还没完成」：Seasoned Wolf Kabobs 4 人狼肉 10/10，
        # 只差暴风城 Felicia Gump 卖的 Stormwind Seasoning Herbs，队伍在暮色森林离她 2500 码以上就一直不去。
        # 这是任务最后一个没完成的目标时，放宽到 QITEM_TRIP_LAST 码（at_npc 会先比较飞行 / 炉石）
        _max = _B.QITEM_TRIP_LAST if w.get("last") else QITEM_TRIP_MAX
        vs = [v for v in quest_item_vendors(m.map, iid)
              if _lib.dist(m.pos, v[1]) <= _max and bad.get(v[0], 0) < time.time()]
        if vs:
            # 买完还要去交任务：优先选离交任务 NPC 近的商人（Rhapsody Malt → Kharanos 的 Innkeeper Belm）
            end = quest_ender_pos(m.map, w["quest"])
            v = min(vs, key=lambda v: _lib.dist(m.pos, v[1]) + (_lib.dist(v[1], end) if end else 0))
            if best is None or _lib.dist(m.pos, v[1]) < _lib.dist(m.pos, best[2][1]):
                best = (iid, w, v)
        else:
            tried[iid] = time.time()
            _INF.log_every(m.a, f"qitem:{iid}", 3600, f"{w['name']} 只能从商人买，但 {QITEM_TRIP_MAX} 码内没有卖家")
    if not best:
        return False
    iid, w, (name, pos) = best
    tried[iid] = time.time()
    who = w["need"]
    _lib.log(m.a, f"{w['name']} 只能从商人买：全队去 {name} 买（{'/'.join(who)}，"
             f"{round(_lib.dist(m.pos, pos))} 码，{_DOM_movement_travel.eta_txt(_lib.dist(m.pos, pos))}）")

    def fn(mem, ent):
        n = who.get(mem.name)
        if not n or not ent:
            return None
        goods = mem.a.call("list_goods", target=ent["id"])
        items = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
        g = next((g for g in items if g.get("id") == iid), None)
        if not g:
            _lib.log(mem.a, f"{ent.get('name')} 没在卖 {w['name']}")
            return 0
        price = (g.get("price") or 0) * n
        if mem.bag_items().get("money", 0) < price:
            _lib.log(mem.a, f"买 {w['name']}×{n} 要 {price} 铜，钱不够")
            return 0
        r = mem.a.call("buy", target=ent["id"], item=iid, count=n)
        ok = not (isinstance(r, dict) and r.get("error"))
        _lib.log(mem.a, f"买任务物品 {w['name']}×{n}（{price} 铜）：{'成功' if ok else str(r)[:100]}")
        return n if ok else 0
    res = party.at_npc(name, pos, fn, only=set(who)) or {}
    if not any(res.values()):
        near = min((_lib.dist(x.pos, pos) for x in party.members if x.name in who), default=999)
        if near < 50 and not res:
            # P63：差不到 50 码没走到（多半在建筑外面），10 分钟后再试，不记 2 小时
            bad[name] = time.time() + 600
            tried[iid] = time.time() - QITEM_TRIP_CD + 600
            _lib.log(m.a, f"没走进 {name}（还差 {round(near)} 码），10 分钟后再来买 {w['name']}")
            return True
        bad[name] = time.time() + 7200
        tried[iid] = time.time() + 3600                         # 这一项 90 分钟内不再专程（别家多半更远）
        _lib.log(m.a, f"在 {name} 没买到 {w['name']}，2 小时内不再找这家，90 分钟内不再专程买")
    return True


def quest_ender_pos(map_id, quest_id):
    """交任务 NPC 在数据库里的位置（没有或不在这张地图返回 None）。"""
    if not quest_id:
        return None
    import sqlite3
    try:
        db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
        r = db.execute("SELECT c.position_x, c.position_y, c.position_z FROM creature_involvedrelation q "
                       "JOIN creature c ON c.id = q.id WHERE q.quest = ? AND c.map = ? LIMIT 1",
                       (quest_id, map_id)).fetchone()
        return (r[0], r[1], r[2]) if r else None
    except Exception:   # noqa: BLE001
        return None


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
        return bool(ep) and _lib.dist(m.pos, ep) > _B.FOCUS_ABS_MAX
    except Exception:   # noqa: BLE001
        return False


def _p551_lag_skip(party, m, qid):
    """P551：「先帮队友补落后的任务」的额外过滤。返回原因字符串（不补）或 None。
    (a) 只有 1 人落后、剩余目标 ≤NEAR_DONE_LEFT，且目标点不在 NEAR_DONE_R 内：不当全队目标，路过再补；
    (b) 交任务 NPC 离队伍 >FOCUS_FAR 码，且目标点也查不到或在 FOCUS_FAR 外：不专程去（Wolves at Our Heels 的 Lars 3000+ 码）。"""
    try:
        inc = [1 for mem in party.members for q in Q.quest_log(mem)
               if q.get("id") == qid and q.get("status") == "incomplete" and q.get("objectives_progress")]
        nd = _quest_near_dist(m, qid)
        rem = _quest_remaining(party, qid)
        if len(inc) == 1 and rem is not None and rem <= _B.NEAR_DONE_LEFT and not (nd is not None and nd <= _B.NEAR_DONE_R):
            return f"只有 1 人落后且只差 {rem} 个目标"
        ep = quest_ender_pos(m.map, qid)
        if ep and _lib.dist(m.pos, ep) > _B.FOCUS_FAR and (nd is None or nd > _B.FOCUS_FAR):
            return f"交任务 NPC 在 {round(_lib.dist(m.pos, ep))} 码外且目标点不在 {_B.FOCUS_FAR} 码内"
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p551err", 600, f"[P551] 落后任务过滤出错：{repr(ex)[:100]}")
    return None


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
                d = _lib.dist(m.pos, p)
                if best is None or d < best:
                    best = d
        # 用户 2026-11-23：物体来源（箱子、淤泥）也算距离。原来只算怪，Humble Beginnings（Alexston's Chest 2358 码外）
        # 查不到距离，「目标太远不当目标」拦不住，全队从赤脊山飞去西部荒野
        for s in (o.get("sources") or []):
            if s.get("kind") == "object_loot" and s.get("name"):
                for p in db_object_spawns(m.map, s["name"]):
                    d = _lib.dist(m.pos, p)
                    if best is None or d < best:
                        best = d
    return best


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


def _p960_dash_ep(party):
    """P960：冲入口模式有效（dungeon._enter 写 party._dng_dash=(到期, 入口)）时返回入口坐标，否则 None。"""
    try:
        _dd = party.__dict__.get("_dng_dash") if party is not None else None
        if _dd and time.time() < _dd[0]:
            return _dd[1]
    except Exception:   # noqa: BLE001
        pass
    return None


def _p965_dash(m, party, why):
    """P965：营内（入口 550 码范围）有人被打、被围时，先往入口走并 enter_dungeon（进本即脱离全部营怪），不推迟、不阻止进本。
    前提：近 10 分钟 dungeon._enter 在跑进本步骤。入口 ≤250 码（confirmed 步骤 ≤350 码）：写 party._dng_dash=(now+180, 入口；P974 由 120 改 180)，
    _p960_dash_tick 接管全队。180 秒到期自动解除，没有任何封锁。返回 True = 已进入 / 正在冲入口模式。"""
    try:
        if _p960_dash_ep(party):
            return True
        if party is None or m.map != 0 or _DOM_common_helpers._min_lvl(party) >= 27:
            return False
        rec = party.__dict__.get("_p965_ep")      # dungeon._enter 写 (时刻, 入口坐标, confirmed)：现在有进本步骤才冲
        if not rec or time.time() - rec[0] > 600:
            return False
        ep = rec[1]
        dd = _lib.dist(m.pos, ep)
        if dd > (P965_DASH_R_CONF if rec[2] else P965_DASH_R):
            return False
        _cm = party.__dict__.get("_p1022_clear")   # P1022：清营模式下只在离入口很近被围时冲（远处被围交给正常撤退 / 还手）
        if _cm and time.time() - _cm[0] < 600 and dd > 80:
            return False
        if not any((x.st.get("attacker_details") or []) for x in party.members if _DOM_survival_death_retreat._alive(x)):
            return False
        party._dng_dash = (time.time() + 180, tuple(ep))
        _INF.log_every(m.a, "p965dash", 30, f"[P965] {why}：离入口 {round(dd)} 码，营内出事先往入口冲并进本（进本即脱离营怪），不固守 / 不另选撤退点")
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p965dasherr", 300, f"[P965] 冲入口判断出错：{repr(ex)[:80]}")
        return False


def quest_too_hard(party, qid):
    """Any kill target of this quest more than MOB_LEVEL_ABOVE (playbook, default 2) levels above
    the party level (see party_level)."""
    low = _DOM_common_helpers.party_level(party)
    margin = getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    g = Q.guide().get(qid) or {}
    cap = low + margin

    def lv(s):
        return s.get("min_level") or _B._MOB_LV.get(s.get("name")) or 0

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
        if n and _B._mob_min(n) > cap:
            return n, _B._mob_min(n)
    return None


def _quest_above(party):
    """P577：任务等级上限比队伍高几级。5 人全在场放宽到 QUEST_ABOVE+1（按 pulling.md 一次拉 1–2 只）。"""
    return _B.QUEST_ABOVE + (1 if _DOM_combat_hunting._full_present(party) else 0)


def _p816_skip_fill(m, party, qid, title):
    """P816：补接前套 pick_focus 同一过滤（怪太高 / 任务等级 > 队伍 + QUEST_ABOVE）；
    且任一人到 NPC 面前 FILL_GIVEUP 次都接不到，该任务 2 小时内全队不再补接。返回原因或 None。"""
    try:
        nooffer = party.__dict__.get("_fill_nooffer", {})
        until = party.__dict__.setdefault("_p816_giveup", {})
        if until.get(qid, 0) > time.time():
            return "有人多次接不到，2 小时内不再补"
        if any(c >= _B.FILL_GIVEUP for (q, _n), c in nooffer.items() if q == qid):
            until[qid] = time.time() + 7200
            return "有人多次接不到，2 小时内不再补"
        hard = quest_too_hard(party, qid)
        if hard:
            return f"怪 {hard[0]} {hard[1]} 级太高"
        qlv = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q["id"] == qid), None)
        qlv = _p793_eff_level(qid, qlv)
        if qlv and qlv > _DOM_common_helpers.party_level(party) + _B.QUEST_ABOVE:
            return f"任务等级 {qlv} 高于队伍 {_DOM_common_helpers.party_level(party)} + {_B.QUEST_ABOVE}"
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p816err", 300, f"[P816] 判断出错：{repr(ex)[:80]}")
    return None


def _p633_turnin_check(m, party, pos, mn):
    """P633：专程交任务的路线穿过 30 分钟内的 P178 出没点 150 码，或终点 200 码内 ≥10 只敌对怪，返回原因，否则 None。"""
    try:
        now = time.time()
        spots = [s for s in getattr(party, "_strong_spots", []) if s[1] > now]
        if spots:
            src = tuple(m.pos[:3])
            pts = None
            try:
                if _lib._nav:
                    pts = _DOM_common_helpers._p713_find_path(m, src, tuple(pos[:3]))   # P713
            except Exception:   # noqa: BLE001
                pts = None
            if not pts:
                pts = [src, tuple(pos[:3])]
            dense = []
            for a, b in zip(pts, pts[1:]):
                seg = max(1, int(_math.dist(a[:2], b[:2]) // 30))
                dense += [(a[0] + (b[0] - a[0]) * k / seg, a[1] + (b[1] - a[1]) * k / seg) for k in range(seg)]
            dense.append(tuple(pts[-1][:2]))
            for s in spots:
                if _lib.dist(src, s[0]) <= _B.P633_SPOT_R:       # 人已在出没点圈里：不算，让队伍能走出来
                    continue
                if any(_lib.dist(q, s[0]) <= _B.P633_SPOT_R for q in dense):
                    why = (f"[P633] 路线穿过高级/稀有怪 {s[2]} ({round(s[0][0])},{round(s[0][1])}) 的出没点 "
                           f"{_B.P633_SPOT_R} 码内（30 分钟内记下）")
                    _INF.log_every(m.a, f"p633spot:{round(pos[0])},{round(pos[1])}", 600,
                              f"[P168/P382] [P633] 交任务路线穿过 P178 出没点 {s[2]}，放弃：{why}")
                    return why + "，怪"
        n = _DOM_logistics_bags_bank._hostile_density(m.map, pos, P633_DENS_R, max(10, mn - 5))
        # 用户指令的 zone_ok 圈（_order_zone_ok）里的交付点不按怪密度拦：2026-11-28 Sven's Revenge 的 Mound of loose dirt
        # 在 Defias 营边，指令放行了这一圈，P633 还是按 80 码 13 只把它挡掉
        _ok = any(_math.dist(pos[:2], k) <= v[0] and v[1] > now for k, v in _B._CAMP_OK.items())
        if n >= P633_DENS_N and not _ok:
            why = f"[P633] 目标点 {P633_DENS_R} 码内有 {n} 只 {max(10, mn - 5)} 级以上敌对怪（怪营）"
            _INF.log_every(m.a, f"p633dens:{round(pos[0])},{round(pos[1])}", 600, f"[P168/P382] [P633] {why}，放弃交任务")
            return why
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p633err", 300, f"[P633] 交任务路线 / 怪密度检查出错：{repr(ex)[:80]}")
    return None


def _quest_item_done(mem, iid):
    """这个任务物品用到的任务（quest_template 的 ReqItemId1-4 / SrcItemId，classic.db）这个人全都交过了：算用不到。
    Sander 的线索 1361 / 1362 是 139 / 140 的来源物品，链还没做完就留着。查不到用它的任务也留着（不乱丢）。"""
    try:
        iid = int(iid)
    except (TypeError, ValueError):
        return False
    qs = _B._QITEM_Q.get(iid)
    if qs is None:
        qs = set()
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            for c in ("ReqItemId1", "ReqItemId2", "ReqItemId3", "ReqItemId4", "SrcItemId"):
                qs |= {r[0] for r in db.execute(f"SELECT entry FROM quest_template WHERE {c}=?", (iid,))}
        except Exception:   # noqa: BLE001
            qs = set()
        _B._QITEM_Q[iid] = qs
    return bool(qs) and all(Q.has_done(mem.name, q) for q in qs)


def _save_skips(d):
    tmp = _B.QUEST_SKIPS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        _json.dump({str(k): v for k, v in d.items()}, f, ensure_ascii=False, indent=1)
    _os.replace(tmp, _B.QUEST_SKIPS)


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


def _orders_load():
    try:
        with open(_B.ORDERS_PATH) as f:
            d = _json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:   # noqa: BLE001
        return {}


def _orders_save(d):
    tmp = _B.ORDERS_PATH + ".tmp"
    with open(tmp, "w") as f:
        _json.dump(d, f, ensure_ascii=False, indent=1)
    _os.replace(tmp, _B.ORDERS_PATH)


def _order_dropped(s, outcome):
    """P812：指令步骤出队时记一行（desc / ids / 结果），用户指令不能无声消失。"""
    with open(_B.ORDERS_DROPPED_PATH, "a") as f:
        f.write(_json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "outcome": outcome, "do": s.get("do"),
                             "ids": s.get("ids"), "desc": s.get("desc"), "tries": s.get("tries")}, ensure_ascii=False) + "\n")


def cur_order(m, party, arm=True):
    """当前这一步指令（带 left：还没做完的任务 id）；做完 / 超时的步骤出队。没有指令返回 None。
    arm=False：只读不开始计时（group_turn_in 在死亡 / 清包期间也会读到，不该让这一步的时限提前开始走）。"""
    d = _orders_load()
    steps = d.get("steps") or []
    if not steps:
        party.__dict__["_order"] = None
        return None
    # 主会话 2026-11-26 20:36：20:23–20:30 接口连续 502，quest_log 读回空列表，quest / turn_in 步骤的 left 算成空，
    # 142 两步被当成「完成」出队（Linyeshone 的 142 其实还是 incomplete）。有人的任务日志读不到时这一轮不判断、不出队
    if any(not Q.quest_log(mem) for mem in party.members):
        _INF.log_every(m.a, "ord_qlempty", 300, "[指令] 有人的任务日志读不到（接口出错？），这一轮不判断指令步骤是否完成")
        party.__dict__["_order"] = None
        return None
    logs = [q for mem in party.members for q in Q.quest_log(mem)]
    changed = False
    left = []
    while steps:
        s = steps[0]
        hold = False                     # P812：accept 步骤 tries 耗尽但任务还没人接，保留步骤等重试
        ids = [int(x) for x in s.get("ids") or []]
        if s.get("do") == "quest":
            left = [i for i in ids if any(q.get("id") == i and q.get("status") == "incomplete" for q in logs)]
            # P513：交付点会被 [高等级区] 拒绝的任务不先刷物品（原来刷完才被拒，白刷 35 分钟）；写一行日志，10 分钟后重判
            if left and not s.get("force"):
                _ok = []
                for i in left:
                    _bw = _order_turnin_blocked(m, party, i)
                    if _bw:
                        _INF.log_every(m.a, f"p513:{i}", 1800, f"[P513] [指令] 任务 {i} 的交付点被 [高等级区] 规则拒绝（{_bw}），不先刷它的物品，这一项先跳过")
                    else:
                        _ok.append(i)
                left = _ok
        elif s.get("do") == "learn":
            # 用户 2026-11-23「法师应该可以去学习裁缝技能了」：{"do":"learn","who":名字,"skill":专业,"max_at_least":150}
            # 这个人的专业上限到了 max_at_least 就算完成；学 ORDER_TURNIN_TRIES 趟还没升也出队
            mem = next((x for x in party.members if x.name == s.get("who")), None)
            mx = _DOM_combat_hunting._order_skill_max(mem, s.get("skill")) if mem else None
            left = [0] if (mx is not None and mx < (s.get("max_at_least") or 0)
                           and (s.get("tries") or {}).get("0", 0) < _B.ORDER_TURNIN_TRIES) else []
        elif s.get("do") in ("dungeon", "escort", "boat"):
            # 用户 2026-11-24「Atlas：规划副本」/「护送任务能顺利完成吗」：bot/dungeon.py / bot/escort.py 做完写 done
            # 用户 2026-11-30「坐船已经有 api」：bot/boat.py 全员到站写 done；试 3 趟还不行就出队
            left = [] if s.get("done") or s.get("tries", 0) >= 3 else [0]
        elif s.get("do") == "accept":
            # 用户 2026-11-23「去西部荒野把绿色和黄色任务都做了」：有人还能接、没接的任务去发布者那里接
            tries = s.get("tries") or {}
            left = [i for i in ids if tries.get(str(i), 0) < _B.ORDER_TURNIN_TRIES and _order_need_accept(party, i)]
            try:
                # P812：16:09 / 16:44 两次发令就把 tries 耗尽，2360 没人接过，步骤却被写成「完成」出队，后四步连带丢掉。
                # tries 耗尽但任务仍没人接：步骤保留 30 分钟（retry_at），到点清 tries 再试；until 到了才按「超时放弃」出队
                if not left:
                    _stuck = [i for i in ids if tries.get(str(i), 0) >= _B.ORDER_TURNIN_TRIES and _order_need_accept(party, i)]
                    if _stuck:
                        _ra = s.get("retry_at")
                        if _ra is None:
                            # P932：同一步骤第 2 次起（retry_n≥1）退避从 30 分钟升到 3 小时，期间队伍正常做任务；到点自动重试即解除
                            _bo932 = 10800 if (s.get("retry_n") or 0) >= 1 else 1800
                            s["retry_n"] = (s.get("retry_n") or 0) + 1
                            s["retry_at"] = time.time() + _bo932
                            changed = True
                            hold = True
                            _INF.log_every(m.a, "p812a", 600, f"[P812] [指令] 放弃接任务 {_stuck}：{_B.ORDER_TURNIN_TRIES} 次都没接到，步骤保留，{_bo932 // 60} 分钟后重试：{s.get('desc') or ''}"[:200])
                            if _bo932 > 1800:
                                _INF.log_every(m.a, "p932bo", 600, f"[P932] 步骤第 {s['retry_n']} 次接不到任务，退避升到 {_bo932 // 3600} 小时（到点自动重试）")
                        elif time.time() >= _ra:
                            for i in _stuck:
                                tries[str(i)] = 0
                            s["tries"] = tries
                            s.pop("retry_at", None)
                            changed = True
                            left = _stuck
                            _lib.log(m.a, f"[P812] [指令] 重试接任务 {_stuck}（上次 {_B.ORDER_TURNIN_TRIES} 次没接到，已等 30 分钟）")
                        else:
                            hold = True
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p812err", 300, f"[P812] 判断出错：{repr(ex)[:80]}")
        else:
            tries = s.get("tries") or {}
            left = [i for i in ids if tries.get(str(i), 0) < _B.ORDER_TURNIN_TRIES
                    and any(q.get("id") == i and q.get("status") == "complete" for q in logs)]
        if "until" not in s:
            if not arm:
                break                    # 还没真正开始执行（死亡 / 清包 / 修理时被顺带读到）：不开始计时
            s["until"] = time.time() + (s.get("max_min") or 120) * 60
            changed = True
        if s.get("do") == "quest" and left:
            # 用户 2026-11-24「炖肉的任务为啥没做完就去下一个了」：一直有进度的任务不按时限丢下——
            # 最近 20 分钟进度涨过，就把时限顺延到 20 分钟后（总共最多 3 倍 max_min）
            try:
                pg = sum(_quest_progress(party, i) for i in left)
                if pg > s.get("prog", -1):
                    hard = s.setdefault("hard_until", time.time() + 3 * (s.get("max_min") or 120) * 60)
                    s["prog"] = pg
                    s["until"] = min(hard, max(s["until"], time.time() + 1200))
                    changed = True
            except Exception:   # noqa: BLE001
                pass
        if (left or hold) and time.time() < s["until"]:
            break
        _out = "完成" if not (left or hold) else "超时放弃"
        try:
            # P812：quest / turn_in 步骤 left 为空但有人没接过也没做过（前面接任务那步没成），不写「完成」
            if _out == "完成" and s.get("do") in ("quest", "turn_in", "accept"):
                _na = [i for i in ids if _order_need_accept(party, i)]
                if _na:
                    _out = f"放弃（任务 {_na} 没人接过）"
            _order_dropped(s, _out)
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "p812err2", 300, f"[P812] 记出队出错：{repr(ex)[:80]}")
        _lib.log(m.a, f"[指令] {_out}：{s.get('desc') or s.get('do')}")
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
    _order_zone_ok(o)
    return o


def _order_turnin_blocked(m, party, qid):
    """P513：quest 步骤里的任务，交任务点被 [高等级区] 规则拒绝（路线经过比队伍最高等级高 4 级以上的怪）就返回原因，否则 None。
    12:08–12:43 队伍为 117 刷 35 分钟 Hops，做完才被 group_turn_in 拒绝交付；这里在刷之前用同一个 _line_high 判，结果缓存 10 分钟。
    远处（≤300 码，group_turn_in 不查的距离）、没有交任务点的返回 None。"""
    try:
        c = party.__dict__.setdefault("_ord_hi_chk", {})
        v = c.get(qid)
        if v and time.time() - v[0] < 600:
            return v[1]
        pos = quest_ender_pos(m.map, qid)
        why = None
        if pos and _lib.dist(m.pos, pos) > 300:
            hi = _DOM_common_helpers._line_high(m, party, m.pos, pos, above=4)
            if hi:
                why = f"路线经过 {[round(x) for x in hi[0][:2]]}（{hi[1]}）"
        c[qid] = (time.time(), why)
        return why
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p513err", 300, f"[P513] 交付点预检出错：{repr(ex)[:80]}")
        return None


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
        return _lib.dist(m.pos, p) if p else 1e9
    first = sorted([x for x in pairs if x[1].get("id") in forced], key=lambda x: _d(x[1]))
    return [(mem, [q]) for mem, q in first + [x for x in pairs if x[1].get("id") not in forced]]


def _order_givers(map_id, qid):
    """任务发布 NPC（数据库）：[(名字, (x, y, z))]，只算这张地图。"""
    import sqlite3
    try:
        db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
        return [(n, (x, y, z)) for n, x, y, z in db.execute(
            "SELECT t.name, c.position_x, c.position_y, c.position_z FROM creature_questrelation q "
            "JOIN creature_template t ON t.entry = q.id JOIN creature c ON c.id = q.id "
            "WHERE q.quest = ? AND c.map = ?", (qid, map_id))]
    except Exception:   # noqa: BLE001
        return []


def _order_class_ok(x, qid):
    """P953：quest_template.RequiredClasses（职业位掩码，0=不限）允许这个队员的职业接；查不到 / 出错一律当可以（降级不拦）。"""
    try:
        import sqlite3
        import stats as _st
        db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
        r = db.execute("SELECT RequiredClasses FROM quest_template WHERE entry=?", (qid,)).fetchone()
        rc = int((r or [0])[0] or 0)
        cid = _st.CLASS_ID.get(str(getattr(x, "cls", "")).lower())
        return rc == 0 or not cid or bool(rc & (1 << (cid - 1)))
    except Exception:   # noqa: BLE001
        return True


def _order_need_accept(party, qid):
    """有队员还没接这个任务、也没交过、等级够、不是灰色、前置任务交过了。
    P953：职业不符的队员（RequiredClasses）不算「还没接」。"""
    import sqlite3
    try:
        db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
        r = db.execute("SELECT QuestLevel, MinLevel, PrevQuestId FROM quest_template WHERE entry = ?", (qid,)).fetchone()
    except Exception:   # noqa: BLE001
        r = None
    if not r:
        return False
    qlv, minlv, prev = r
    done = Q._done_map()
    for x in party.members:
        if not _order_class_ok(x, qid):
            continue                      # P953：战士专属任务 1699 不再因 4 个非战士「没接」而反复派全队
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
    if o.get("do") == "boat" and o.get("left"):
        import importlib
        import boat as _bt
        if _os.path.getmtime(_bt.__file__) != getattr(_bt, "_mt", None):
            _bt = importlib.reload(_bt)
            _bt._mt = _os.path.getmtime(_bt.__file__)
        d = _orders_load()
        st = (d.get("steps") or [{}])[0]
        return bool(_bt.tick(m, party, st, lambda: _orders_save(d)))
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
        _lib.log(m.a, f"[指令] {o.get('who')} 去学 {o.get('skill')}（上限要到 {o.get('max_at_least')}）")
        return bool(P.group_learn(m, party, party.at_npc))
    if o.get("do") == "accept" and o.get("left"):
        best = None
        for qid in o["left"]:
            for n, p in _order_givers(m.map, qid):
                d0 = _lib.dist(m.pos, p)
                if best is None or d0 < best[0]:
                    best = (d0, qid, n, p)
        d = _orders_load()
        st = (d.get("steps") or [{}])[0]
        if not best:
            for qid in o["left"]:
                st.setdefault("tries", {})[str(qid)] = _B.ORDER_TURNIN_TRIES   # 找不到发布者：不再试
            _orders_save(d)
            return False
        _, qid, n, p = best
        # P401：07:25 去灯塔接 103，路线必经 Murloc 营，07:30 团灭，07:39 又出发。发布者 250 码内 60 分钟已死 ≥3 人次，
        # 这条指令里的这个任务本轮放弃（指令文件是用户的，不改，只记 tries），日志写明
        try:
            _wd = _DOM_common_helpers._recent_deaths_near(p[0], p[1], 3600, 450)   # P401 第二版：250 → 450（07:47 死亡点离灯塔 341 码）
        except Exception:   # noqa: BLE001
            _wd = 0
        if _wd >= 3:
            st.setdefault("tries", {})[str(qid)] = _B.ORDER_TURNIN_TRIES
            _orders_save(d)
            _lib.log(m.a, f"[指令] 放弃接任务 {qid}（{n}，{round(_lib.dist(m.pos, p))} 码）：发布者 450 码内 60 分钟已死 {_wd} 人次")
            return False
        # P401 第三版：07:44:33 赶路遇 10 只怪群撤退（已登记危险点）后 3 分钟又照原路线出发，07:47 团灭。
        # 发布者 450 码内有 30 分钟内登记的高级 / 怪群危险点，同样放弃本轮（过期后可再试）
        try:
            _ns = _DOM_party_regroup._near_strong_spot(party, p, 450)
        except Exception:   # noqa: BLE001
            _ns = False
        if _ns and _wd < 3:
            st.setdefault("tries", {})[str(qid)] = _B.ORDER_TURNIN_TRIES
            _orders_save(d)
            _lib.log(m.a, f"[指令] 放弃接任务 {qid}（{n}，{round(_lib.dist(m.pos, p))} 码）：发布者 450 码内 30 分钟内登记过怪群 / 高级怪危险点")
            return False
        # P501：接任务路线穿湖框 / 营地圈不发令（同 group_accept），本轮不记 tries，30 分钟内不重复判断
        try:
            _hz501 = _DOM_common_helpers._route_hazard(m, p)
        except Exception:   # noqa: BLE001
            _hz501 = None
        if _hz501:
            _INF.log_every(m.a, f"p501o:{n}", 1800, f"[P501] [指令] 不去 {n} 接任务 {qid}：{_hz501}，30 分钟后再看")
            return False
        st.setdefault("tries", {})[str(qid)] = st.get("tries", {}).get(str(qid), 0) + 1
        _orders_save(d)
        _lib.log(m.a, f"[指令] 全队去 {n} 接任务 {qid}（{round(_lib.dist(m.pos, p))} 码，{_DOM_movement_travel.eta_txt(_lib.dist(m.pos, p))}）")
        try:    # P953：只让职业符合的人随行（队长照旧同行，at_npc 内部处理）；全不符时不限制
            _only953 = {x.name for x in party.members if _order_class_ok(x, qid)}
            if len(_only953) == len(party.members) or not _only953:
                _only953 = None
            else:
                _INF.log_every(m.a, f"p953:{qid}", 600, f"[P953] [指令] 任务 {qid} 有职业限制，只有 {sorted(_only953)} 去接，其余人不随行")
        except Exception as ex953:   # noqa: BLE001
            _only953 = None
            _INF.log_every(m.a, "p953err", 300, f"[P953] 职业过滤出错：{repr(ex953)[:80]}")
        party.at_npc(n, list(p), accept_fn(party), only=_only953)
        return True
    return False


def quest_center(m, party):
    """手上任务的位置中心（同一张地图），以及参与计算的点数。没有就 (None, 0)。"""
    pts = []
    giveup = set(Q.SKIP_QUESTS) | set(getattr(RC.book(party), "SKIP_QUESTS", ()) or ())
    seen = set()
    for mem in party.members:
        for q in Q.quest_log(mem):
            qid = q.get("id")
            if qid in seen or qid in giveup or _DOM_party_regroup.too_low(party, q.get("level")):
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
                        d = _lib.dist(m.pos, p)
                        if best is None or d < best[0]:
                            best = (d, tuple(p[:2]))
            if best:
                pts.append(best[1])
    if not pts:
        return None, 0
    near = [p for p in pts if _lib.dist(m.pos, p) <= _B.HEARTH_QUEST_R]     # 远处（别的区域）的任务不算：不在这里做
    if not near:
        return None, 0
    pts = near
    if len(pts) < 3:                                              # 点太少时中位数会拼出两个点之外的坐标，用平均
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)), len(pts)
    xs, ys = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    return (xs[len(xs) // 2], ys[len(ys) // 2]), len(pts)        # 中位数：不被一两个远处任务拉偏


def _sw_quest_items(m, party):
    """银行快照里有、手上任务还要收集的物品：每人到银行取出来（clsssic 的银行只能本人取）。"""
    _cr = _DOM_crafting_sessions._crafting()
    for x in party.members:
        want = _quest_items(x)
        bank = _cr.bank_mem(x)
        names = _cr.bank_names(x)
        take = [iid for iid in bank if names.get(iid) in want]
        if not take:
            continue
        bs = [b for b in _B._BANKERS if b["map"] == x.map and _math.dist((b["x"], b["y"]), x.pos[:2]) <= 400]
        if not bs:
            continue
        b = min(bs, key=lambda b: _math.dist((b["x"], b["y"]), x.pos[:2]))
        _B.goto(x.a, b["x"], b["y"], b["z"], tol=3.5, timeout=60)
        ent = next((e for e in x.look(limit=40) if "banker" in (e.get("roles") or [])), None)
        if not ent:
            continue
        x.a.call("bank", target=ent["id"])
        got = []
        for iid in take:
            r = x.a.call("withdraw", target=ent["id"], item=str(iid))
            if not (isinstance(r, dict) and r.get("error")):
                got.append(names.get(iid, iid))
        try:
            _cr.remember_bank(x, x.a.call("bank", target=ent["id"]))
        except Exception:   # noqa: BLE001
            pass
        if got:
            _lib.log(x.a, f"[指令] 从银行取出任务要的物品：{'、'.join(map(str, got))}")


def _fm_skip(m, party, what):
    if _B._focus_mode(party):
        _INF.log_every(m.a, f"fm:{what}", 600, f"[专心做任务] 暂缓：{what}")
        return True
    return False


def _lt_work_orders(m, party):  # _lt_work 第 1 段（原语句 0–6），返回 True = 接管本 tick
    _ctx = party._ltc = _types.SimpleNamespace()   # 本 tick 的上下文：跨段共用的局部变量
    try:                                            # 用户指令（orders.json）：quest 步骤跳过各种顺路分支，turn_in 步骤先去交
        _ctx._ord = cur_order(m, party)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "ordererr", 600, f"[指令] 读取出错：{repr(ex)[:100]}")
        _ctx._ord = None
    _ctx._ordq = bool(_ctx._ord and _ctx._ord.get("do") in ("quest", "dungeon", "escort", "boat"))
    # 经验 OKR（用户 2026-11-24「团队经验获取效率优先」，bot/xpokr.py 每 5 分钟按实测效率选打法）：
    # 活动是「刷怪」时不追任务目标、不按攻略路线走，直接到下面第 4 步刷同级怪；顺路的已完成任务（near_turnin）照样交。
    # 有用户指令（orders.json）时 xpokr 不会选刷怪，这里也只在没有指令时生效
    try:
        import importlib
        import xpokr as _okr
        if _os.path.getmtime(_okr.__file__) != getattr(_okr, "_mt", None):
            _okr = importlib.reload(_okr)
            _okr._mt = _os.path.getmtime(_okr.__file__)
        _ctx._okr_grind = not _ctx._ord and _okr.activity(party) == "grind"
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "okr_err", 600, f"[经验 OKR] 读取出错：{repr(ex)[:100]}")
        _ctx._okr_grind = False
    if _ctx._okr_grind:
        _INF.log_every(m.a, "okr_grind", 600, "[经验 OKR] 当前打法是刷怪（bot/okr.json）：不追任务目标，只交顺路的已完成任务")
        _ctx._ordq = True                               # 下面「not _ordq」的任务分支（补接、计划、路线、远处交任务）都跳过
    if _ctx._ordq and party.route_area is not None:
        # P499：_ordq 时 follow_route 不执行，route_area 不会被清，指令步骤切 focus 后兜底分支「在目标区域内搜索」
        # 仍用旧路线任务（3741 Hilary's Necklace 湖底）的目标区，02:24–02:44 搜索 10 次全在湖框内，02:34 溺水 1 死
        party.route_area = None
        _INF.log_every(m.a, "p499clr", 600, "[P499] 指令 / 刷怪打法下不沿用旧的路线目标区，已清除")
    if _ctx._ord and _ctx._ord.get("do") == "turn_in" and group_turn_in(m, party):
        return True
    if _ctx._ord and _ctx._ord.get("do") in ("learn", "accept", "dungeon", "escort", "boat"):
        try:
            if order_step(m, party, _ctx._ord):
                return True
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "ordstep", 300, f"[指令] {_ctx._ord.get('do')} 出错：{repr(ex)[:100]}")
    return False


def _lt_work_look(m, party):  # _lt_work 第 3 段（原语句 16–33），返回 True = 接管本 tick
    _ctx = party._ltc
    _ctx.ents = m.look(limit=120)                        # P86 第 3 条：Thelsamar 友方 NPC 多，80 个会把怪截掉
    m.loot_nearby(30, _ctx.ents)
    _ctx.raw_ents = _ctx.ents                                 # P86：刷新点「有没有怪」用过滤前的列表
    _ctx.ents = _B._safe_pull_ents(m, party, _ctx.ents)          # P80 重开第 1、2 条
    # fast path: keep killing visible quest mobs; re-plan at most every 15 s
    if party.cur_needs and time.time() - party.last_plan < 15:
        mobs = [e for e in _ctx.ents if _DOM_combat_hunting.attackable(e) and e["id"] not in party.claimed and any(
            matches(e, k, n) for (k, n) in party.cur_needs if k != "object")]
        if mobs:
            return _DOM_common_helpers._took(hunt(m, party, T.pick_target(mobs, _ctx.ents, m.pos)))
    party.last_plan = time.time()
    try:                                            # 小队 B 12 级转场去西部荒野（migrate.py，不在热更新列表：改了就重载）
        import importlib
        import migrate as _mig
        if _os.path.getmtime(_mig.__file__) != getattr(_mig, "_mt", None):
            _mig = importlib.reload(_mig)
            _mig._mt = _os.path.getmtime(_mig.__file__)
        if not _ctx._ord and _mig.tick(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "mig_err", 300, f"[转场] 出错：{repr(ex)[:120]}")
    if not _ctx._ord and not getattr(party, "_mig_flags", None):      # 新到等级合适的区域：先全队解开地图迷雾（explore.py）
        try:
            import importlib
            import explore as _exp
            if _os.path.getmtime(_exp.__file__) != getattr(_exp, "_mt", None):
                _exp = importlib.reload(_exp)
                _exp._mt = _os.path.getmtime(_exp.__file__)
            if _exp.tick(m, party):
                return True
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "exp_err", 300, f"[探索] 出错：{repr(ex)[:120]}")
    if _DOM_movement_travel.discover_flight_points(m, party, _ctx.ents):      # P60 第 1 条：开飞行点排在绑炉石前面
        return True
    if bind_inn(m, party, _ctx.ents):
        return True
    if group_accept(m, party, _ctx.ents):
        return True
    if not _ctx._ordq and group_fill_missing(m, party, recent_only=True):   # 刚接的任务有人没接到：先补，再按攻略走
        return True
    if not _ctx._ordq and group_quest_plans(m, party):
        return True
    if not _ctx._ordq and group_explore(m, party):       # 只差探索点的任务：先去探索点
        return True
    if not _ctx._ordq and group_turn_in(m, party):
        return True
    if not _ctx._ordq and group_fill_missing(m, party):
        return True
    if not _ctx._ordq and group_catch_up(m, party):      # 高等级支援低等级：帮他接本区 10–13 级任务
        return True
    if not _ctx._ordq and _DOM_logistics_bags_bank.group_pickup_fit(m, party):    # 用户 2026-11-23：附近有合适等级的任务先去接
        return True
    return False


def _lt_work_route(m, party):  # _lt_work 第 4 段（原语句 34–38），返回 True = 接管本 tick
    _ctx = party._ltc
    _ctx.lvl = m.level
    if not _ctx._ordq and _DOM_party_regroup.follow_route(m, party):
        return True
    _ctx.qid = party.focus if party.route_area and not _ctx._ordq else pick_focus(m, party)
    if _ctx._okr_grind:
        _ctx.qid = None                                 # 经验 OKR 刷怪：不追任务目标，needs 为空 → 第 4 步刷同级怪
    if party.route_area and not _ctx._ordq:
        try:
            _stall_watch(m, party, _ctx.qid)                  # 走攻略路线时也计「一直没进度」（用户 2026-11-21）
            if _ctx.qid in Q.SKIP_QUESTS:
                _ctx.qid = None
        except Exception:   # noqa: BLE001
            pass
    return False


def _lt_work_focus(m, party):  # _lt_work 第 5 段（原语句 39–58），返回 True = 接管本 tick
    _ctx = party._ltc
    # P65 再开：被反复截走的收集来源锁定 10 分钟，这段时间只做它（不换任务、不打别的来源、不绕路打怪）
    lock = _src_lock(party)
    if lock and party.needs_for(lock[0]) and lock[1] in party.needs_for(lock[0]):
        if _ctx.qid and _ctx.qid != lock[0]:
            # P106 第 3 条：13:33–13:42 focus 已是 38 Westfall Stew，锁定却一直把 needs 循环按在任务 22 上，
            # Murloc Eye 轮不到（P65 的直接原因）。锁定只在锁定的任务就是 focus 时生效；不是就先跑 focus 任务
            # （锁定保留，focus 换回来时继续）
            _INF.log_every(m.a, f"srclock_yield:{lock[0]}:{_ctx.qid}", 300,
                      f"[锁定来源] focus 是任务 {_ctx.qid}，锁定的 {lock[1][1]}（任务 {lock[0]}）先让位")
            lock = None
        else:
            _ctx.qid = lock[0]
            party.focus = _ctx.qid
    elif lock:
        party._src_lock_v = None                 # 需求已经满足（或任务没了）：解锁
        lock = None
    _ctx.needs = party.needs_for(_ctx.qid) if _ctx.qid else {}
    try:                                         # 用户 2026-11-22：急救冲 75 缺亚麻布时，先刷附近掉布的怪
        # 用户 2026-11-22「任务优先做大家都有的任务」：目标任务 ≥2 人共享、还有需求时不刷布（23 日 03:37–04:45
        # 人民军（5 人共享）当目标，实际一直在刷布，45 分钟没进度被自动跳过）
        _shared = bool(_ctx.qid and _ctx.needs and sum(1 for x in party.members
                                             if any(q.get("id") == _ctx.qid for q in Q.quest_log(x))) >= 2)
        _cn = None if (_ctx._ordq or _shared) else _DOM_combat_hunting._cloth_needs(m, party)
        if _cn:
            _ctx.needs, lock = _cn, None
            party._cloth_t = time.time()             # _stall_watch：刷布期间不算目标任务「没进度」
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "clotherr", 600, f"[急救] 刷布判断出错：{repr(ex)[:100]}")
    if lock:
        _ctx.needs = {lock[1]: _ctx.needs[lock[1]]}
    party.cur_needs = _ctx.needs
    _DOM_movement_travel._src_diag_tick(m, party, _ctx.qid, _ctx.needs)                      # P65 第 3 次重开：诊断
    # 1) quest objects in view
    for (kind, name) in _ctx.needs:
        if kind in ("object", "collect"):
            objs = [e for e in _ctx.ents if e.get("kind") == "object" and matches(e, kind, name)]
            if objs:
                o = min(objs, key=lambda e: e["distance"])
                if o["pos"][2] < m.pos[2] - 3 or (m.st or {}).get("swimming"):
                    # 用户 2026-11-23：水下的物体逐个潜水开（满氧下潜、开完立即上浮回岸），不用 at_npc 全队走到湖底
                    # P433：14:14 全队 5 人同时下水，氧气掉到 7–17%、1 人淹死。改成一次只让 1 个人下潜（满血、不在战斗、
                    # 呼吸正常），其余人上岸原地等，不跟随下水；本轮没开到就冷却 3 分钟，连续 2 轮没开到暂缓该任务 1 小时
                    _cool = party.__dict__.get("_dive_cool", 0)
                    if _cool > time.time():
                        _INF.log_every(m.a, "divecool", 60, f"[P433] 潜水冷却中（还剩 {round(_cool - time.time())} 秒），先做别的")
                        party.skip_focus[_ctx.qid] = time.time() + 180
                        party.focus = None
                        return True
                    got = 0
                    party._dive_hold = time.time() + 120
                    for mem in party.members:
                        try:
                            if mem is not m:
                                mem.a.call("stop_follow")
                                mem._following = False
                        except Exception:   # noqa: BLE001
                            pass
                    for mem in sorted(party.members, key=lambda x: _lib.dist(x.pos, o["pos"])):
                        if _lib.dist(mem.pos, o["pos"]) > 80 or not _DOM_survival_death_retreat._alive(mem):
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
                            party.skip_focus[_ctx.qid] = time.time() + 3600
                            party.focus = None
                            party._dive_fail = 0
                            _lib.log(m.a, f"[P433] 连续 2 轮潜水没开到 [{o['name']}]，暂缓任务 {_ctx.qid} 1 小时")
                    _lib.log(m.a, f"[潜水] 潜水开 {o['name']}：{got} 人开到")
                    return True
                try:      # P902（用户 2026-11-30 17:1x「怪物堆里拾取道具的原则永远是先清怪，再拿东西」）：
                    # 物件 P902_CLEAR_R 码内还有活着的敌对怪，就先全队打离物件最近的那只（一次 1 只），清完再走过去开
                    # 只清敌对怪（中立怪不主动打人）；精英只在用户指令 zone_ok 圈（P901）里清（Mo'grosh 营全是精英，attackable 不含精英）
                    _ok901 = _DOM_survival_death_retreat._p901_order_camp(o["pos"])
                    _near902 = [e for e in _ctx.ents if e.get("pos") and e.get("reaction") == "hostile"
                                and _lib.dist(e["pos"], o["pos"]) <= _B.P902_CLEAR_R
                                and (_DOM_combat_hunting.attackable(e) or (_ok901 and e.get("kind") == "creature" and e.get("alive", True)
                                                       and "attack" in e.get("can", []) and not T.is_bad(e.get("id"))
                                                       and (e.get("level") or 0) <= _B._PARTY_MIN_LVL["v"] + _CONST.MAX_MOB_ABOVE))]
                    if _near902:
                        _t902 = min(_near902, key=lambda e: _lib.dist(e["pos"], o["pos"]))
                        _INF.log_every(m.a, f"p902:{o['name']}", 30,
                                  f"[P902] {o['name']} {_B.P902_CLEAR_R} 码内还有 {len(_near902)} 只怪，先清怪：打 {_t902.get('name')}")
                        return _DOM_common_helpers._took(hunt(m, party, _t902))
                except Exception as ex902:   # noqa: BLE001
                    _INF.log_every(m.a, "p902err", 300, f"[P902] 先清怪判断出错：{repr(ex902)[:80]}")
                party.at_npc(o["name"], o["pos"], lambda mem, ent: _use_quest_object(mem, ent))
                _lib.log(m.a, f"全队使用 {o['name']}")
                return True
    # 2) focus-quest mobs in view
    mobs = [e for e in _ctx.ents if _DOM_combat_hunting.attackable(e) and any(matches(e, k, n) for (k, n) in _ctx.needs if k != "object")]
    if mobs:
        return _DOM_common_helpers._took(hunt(m, party, T.pick_target(mobs, _ctx.ents, m.pos)))
    # 3) go where they were seen / guide area
    nskip = party.__dict__.setdefault("_need_skip", {})      # P44：(任务, 怪) → 这种怪的刷新点落空，先打同任务的另一种
    live_needs = [k for k in _ctx.needs if nskip.get((_ctx.qid, k[1]), 0) < time.time()]
    # P190(B)：12:58 去打 Westfall Stew 的 Vultros（26 级，队伍 13–16 级）团灭 4 人。同任务还有 Fleshripper 系列能掉肉。
    # 来源怪最低等级 ≥ 队伍最低等级 +STRONG_FLEE_GAP 的 kill 需求不进候选（别的来源都没了就算任务暂时做不了，不送死）
    try:
        _mnl = _DOM_common_helpers._min_lvl(party)
        _hi = [k for k in live_needs if k[0] == "kill" and _mnl and (_B._mob_min(k[1]) or 0) >= _mnl + _B.STRONG_FLEE_GAP]
        if _hi:
            live_needs = [k for k in live_needs if k not in _hi]
            _INF.log_every(m.a, "p190_src", 300,
                      f"[P190] 来源怪 {', '.join(k[1] for k in _hi)} 比队伍最低 {_mnl} 级高 ≥{_B.STRONG_FLEE_GAP} 级，不去刷")
    except Exception:   # noqa: BLE001
        pass
    # P65 重开：needs 按物品排（Stringy Vulture Meat 的 4 种来源全排在 Murloc Eye 前面），
    # 落空后轮换一直轮不到别的物品。改成按来源怪最低等级排，各物品的低级来源交替去刷
    live_needs.sort(key=lambda k: _B._mob_min(k[1]) if k[0] == "kill" else 0)
    if _ctx.qid and not lock and _starved_src(m, party, _ctx.qid, live_needs):   # P65 重开第 2 次
        return True
    _contest_hit = []                                         # P92：点全在「有人在清」的片里的需求
    _no_src = []                                              # P65 重开第 2 次：一个点都没有的需求
    for (kind, name) in live_needs:
        cnt, area = _ctx.needs[(kind, name)]
        pts = []
        if kind == "kill":
            pts, _ = world.find(m.map, name, "mobs")
        else:
            for w in Q.item_words(name):
                pts, _ = world.find(m.map, w, "mobs")
                if pts:
                    break
        allp = pts
        pts = [p for p in pts if _lib.dist(p, party.anchor) < _B.ZONE_RADIUS]
        if not pts and allp:
            # P65 重开：Westfall 的 Murloc Raider（海边）、Rusty Harvest Golem、Riverpaw Gnoll 离 Sentinel Hill
            # 一带的 anchor 680–900 码，被 450 码过滤掉，3 小时一次没去过。任务需要的怪放宽到 2 倍半径
            pts = [p for p in allp if _lib.dist(p, party.anchor) < _B.ZONE_RADIUS * 2]
        n_world, n_anchor = len(allp), len(pts)
        dbp = []
        if kind != "kill" and not pts:
            # P65 重开第 2 次：收集物品的来源怪也用 DB 刷新点兜底（Murloc Eye：world 里按物品词找不到
            # Murloc Raider 的点，area 质心又落在 17–20 级 Tidehunter 营地，5 小时一次没去）
            dbp = _collect_db_spawns(m, party, _ctx.qid, name)
            pts = [p for p in dbp if _lib.dist(p, party.anchor) < _B.ZONE_RADIUS * 2] or \
                sorted(dbp, key=lambda q: _lib.dist(m.pos, q))[:3]
        if kind == "kill":
            dbp = db_spawns(m.map, name)
            if 0 < len(dbp) <= 3:            # rare / named mob: its real DB spawn beats "where seen"
                near = [p for p in dbp if _lib.dist(p, party.anchor) < _B.ZONE_RADIUS * 2]
                if not near and not pts and not _B._rare_mob(name):
                    # P81：Mangeclaw（11 级普通、1 个刷新点 (-5117,-2055)、重生 180 秒）离 Thelsamar anchor
                    # 约 900 码，被 2 倍半径过滤掉后 pts 为空，B 绕 Thelsamar「全队探索」26 分钟。
                    # 普通任务怪（非 _rare_mob）就去离自己最近的那个 DB 刷新点
                    near = sorted(dbp, key=lambda q: _lib.dist(m.pos, q))[:1]
                pts = near or pts
                area = dict(area or {}, spawn_count=len(dbp))
            elif not pts and dbp:
                # P78 第 1/2 条：world_memory 里没有半径内的点时，用这种怪自己的 DB 刷新点（不再借用 collect
                # 物品的 area 质心——Murloc Eye 的质心落在 17–20 级 Tidehunter 营地，Murloc Raider 真正在 (-9600,1100)）
                near = [p for p in dbp if _lib.dist(p, party.anchor) < _B.ZONE_RADIUS * 2]
                pts = near or sorted(dbp, key=lambda q: _lib.dist(m.pos, q))[:3]
        if not pts and not dbp and area and area.get("x") is not None and area.get("map", m.map) == m.map:
            pts = [[area["x"], area["y"], area["z"]]]
        _ctx.bad = party.bad_spots
        _dg = {"world": n_world, "anchor": n_anchor, "db": len(dbp), "pre": len(pts)}   # P65 诊断
        # P406：同一片刷新点里有一个「原地走不动」，100 码内别的刷新点也先别试（原来每个点各记「第 1 次」，每秒换一个）
        _cl = [c for c in party.__dict__.get("_p406_cl", []) if c[2] > time.time()]
        if _cl:
            pts = [q for q in pts if not any(_lib.dist(q, c[:2]) < 100 for c in _cl)]
        pts = [q for q in pts if _ctx.bad.get((round(q[0]), round(q[1])), 0) < time.time()]
        # P579：缺 z 的点原来补成自己的高度（人在岸上 z≥60），湖框内的点因此被当岸上放行；缺 z 且在湖框内的先记下，下面仍按湖里算
        _noz579 = {(round(q[0]), round(q[1])) for q in pts if (len(q) < 3 or q[2] is None) and T.in_wet_nogo(m.map, q)}
        pts = [[q[0], q[1], q[2] if len(q) > 2 and q[2] is not None else m.pos[2]] for q in pts]
        # P456：18:12 Black Dragon Whelp 刷新点 (-9350,-2200) 在 Lake Everstill 框内走不到，随后队员下水掉呼吸到 60%。
        # 刷新点落在 T.WET_NOGO 框内就不选（只剩湖里的点时当没有来源）
        # P579：只挡水里（z 低于水面 + 3 码）的点，湖岸的点放行（z 缺失时上面用自己的高度补，缺口见 SOP）
        _wet456 = [q for q in pts if T.in_wet_water(m.map, q) or (round(q[0]), round(q[1])) in _noz579]
        _shore579 = [q for q in pts if T.in_wet_nogo(m.map, q) and q not in _wet456]
        if _shore579:
            _INF.log_every(m.a, f"p579:{name}", 600, f"[P579] {name} 有 {len(_shore579)} 个刷新点在湖框内但在岸上（z≥{T.LAKE_LAND_Z:.0f}），放行")
        if _wet456:
            pts = [q for q in pts if q not in _wet456]
            _INF.log_every(m.a, f"p456:{name}", 600, f"[P456] {name} 有 {len(_wet456)} 个刷新点在湖里（WET_NOGO），不选")
        pts = _DOM_movement_travel._p540_dry_pts(m, name, pts)
        _dg["bad_spots"] = len(pts)
        if pts:
            pts = _DOM_combat_hunting._avoid_overcap_spots(m, party, name, pts)     # P78 第 3 条
        _dg["overcap"] = len(pts)
        if not pts and kind != "kill":
            # P65 重开第 2 次：world 里的点都在上限以上的营地（Murloc Eye → Tidehunter 营地），再用 DB 来源试一次
            dbp = dbp or _collect_db_spawns(m, party, _ctx.qid, name)
            pts = [q for q in dbp if _ctx.bad.get((round(q[0]), round(q[1])), 0) < time.time()
                   and not any(_lib.dist(q, c[:2]) < 100 for c in _cl)]
            pts = [[q[0], q[1], q[2] if len(q) > 2 and q[2] is not None else m.pos[2]] for q in pts]
            pts = sorted(pts, key=lambda q: _lib.dist(m.pos, q))[:5]
            if pts:
                pts = _DOM_combat_hunting._avoid_overcap_spots(m, party, name, pts)
        if pts:
            pts = _DOM_survival_death_retreat._avoid_death_trips(m, party, name, pts)       # P75 第 3 条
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
                _sib = [n for (k, n) in _ctx.needs if k == "kill" and n != name and not _B._rare_mob(n)
                        and not _DOM_combat_hunting._friendly_mob(m.map, n)
                        and (_B._MOB_LV.get(n) or 0) <= _DOM_common_helpers.party_level(party) + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2) + 1]
                _sibp = [q for n in _sib for q in db_spawns(m.map, n)
                         if _lib.dist(q, party.anchor or m.pos) < _B.ZONE_RADIUS * 3]
                if _sibp:
                    dbp = list(dbp) + _sibp
                    _INF.log_every(m.a, f"p527:{name}", 600,
                              f"[P527] {name} 自己的 DB 点不够，加上同任务来源 {'/'.join(_sib)} 的 {len(_sibp)} 个刷新点一起选")
                _alt9 = [[q[0], q[1], q[2] if len(q) > 2 and q[2] is not None else m.pos[2]] for q in dbp
                         if _ctx.bad.get((round(q[0]), round(q[1])), 0) < time.time()
                         and not any(_lib.dist(q, c[:2]) < 100 for c in _cl)
                         and not T.in_wet_water(m.map, q)]      # P579：湖岸点不拦
                _alt9 = _DOM_combat_hunting._avoid_overcap_spots(m, party, name, _alt9) if _alt9 else _alt9
                _alt9 = _DOM_survival_death_retreat._avoid_death_trips(m, party, name, _alt9) if _alt9 else _alt9
                _alt9 = [q for q in _alt9 if not _contested(party, q)]
                _alt9 = sorted(_alt9, key=lambda q: _lib.dist(m.pos, q))[:5]
                _alt9 = _DOM_movement_travel._p540_dry_pts(m, name, _alt9) if _alt9 else _alt9
                if _alt9:
                    pts = _alt9
                    _INF.log_every(m.a, f"p459:{name}", 600,
                              f"[P459] {name} 见过的点都被过滤掉了，改用 DB 刷新点（{len(dbp)} 个里剩 {len(pts)} 个可去，"
                              f"最近 {round(_lib.dist(m.pos, pts[0]))} 码）")
                _dg["db_fallback"] = len(pts)
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p459err", 600, f"[P459] DB 刷新点兜底出错：{repr(ex)[:100]}")
        party.__dict__.setdefault("_src_diag", {})[(_ctx.qid, name)] = (time.time(), _dg)
        if pts and min(_lib.dist(m.pos, q) for q in pts) > P399_FAR:
            # P399：03:28 队伍在 Redridge，anchor 还留在 Westfall，ZONE_RADIUS 过滤把 Redridge 的 Great Goretusk 刷新点
            # （约 25 个）全挡掉，锁定行程去了 3203 码外的 Westfall 点。选中的点很远时，再用 DB 刷新点里离自己最近的补一次
            try:
                _alt = db_spawns(m.map, name) if kind == "kill" else _collect_db_spawns(m, party, _ctx.qid, name)
                _alt = [[q[0], q[1], q[2] if len(q) > 2 and q[2] is not None else m.pos[2]] for q in (_alt or [])
                        if _ctx.bad.get((round(q[0]), round(q[1])), 0) < time.time()]
                _alt.sort(key=lambda q: _lib.dist(m.pos, q))
                _dnear = min(_lib.dist(m.pos, q) for q in pts)
                if _alt and _lib.dist(m.pos, _alt[0]) < _dnear * 0.5:
                    _INF.log_every(m.a, f"p399:{_ctx.qid}:{name}", 300,
                              f"[P399] {name}（任务 {_ctx.qid}）选中的点在 {round(_dnear)} 码外，改用最近的 DB 刷新点 "
                              f"{round(_lib.dist(m.pos, _alt[0]))} 码")
                    pts = _alt[:5]
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "p399err", 600, f"[P399] 找近点出错：{repr(ex)[:100]}")
        if pts:
            p = min(pts, key=lambda q: _lib.dist(m.pos, q))
            try:                                         # 用户 2026-11-24「找怪应该记住怪的刷新点和刷新频率去找」
                if kind == "kill":
                    _od = _ST_.order(m.map, name, pts, m.pos)
                    p, _wait = _od[0][0], _od[0][1]
                    if _wait > 0:
                        _INF.log_every(m.a, f"stmw:{name}", 120, f"[刷新计时] {name} 的 {len(pts)} 个点都还没刷出来，"
                                                            f"去最快刷出来的点（约 {round(_wait)} 秒后）")
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "stmerr", 600, f"[刷新计时] 出错：{repr(ex)[:80]}")
            single = bool(area) and (area.get("spawn_count") == 1)
            if single and 3 < _lib.dist(m.pos, p) <= 40:
                # single spawn point (often indoors): look is line-of-sight limited, so walk
                # right onto the spot before deciding the target isn't there
                _lib.log(m.a, f"{name} 只有一个刷新点，走到刷新点上确认（可能在建筑里）")
                _B.goto(m.a, *p, tol=2.5, timeout=60)
                return True
            if single and _lib.dist(m.pos, p) <= 3.5:
                # 单刷新点稀有怪：服务器上还有很多别的玩家在抢，常常刚被杀。
                # 重生时间短（≤10 分钟）就守在刷新点等它刷出来，而不是走开再回来扑空。
                mob = name
                if kind != "kill":                        # 收集品：从攻略找掉落它的怪
                    for o in (Q.guide().get(_ctx.qid) or {}).get("objectives") or []:
                        if o.get("target") == name:
                            src = sorted([s for s in o.get("sources") or [] if s.get("kind") == "kill_loot"],
                                         key=lambda s: s.get("min_level") or 0)   # P65：低级来源优先
                            if src:
                                mob = src[0]["name"]
                rs = db_respawn(m.map, mob)
                camp = party.__dict__.setdefault("_camp", {})
                # P431：同一任务 30 分钟内最多守 2 次，被别人抢杀 2 次后不再回去守（12:00–12:24 为 142 的 Defias Messenger 守了 2 轮，经验只剩正常的 19%）
                _camp_n = party.__dict__.setdefault("_camp_n", {})
                _camp_n[_ctx.qid] = [t for t in _camp_n.get(_ctx.qid, []) if t > time.time() - 1800]
                if rs and rs <= 600 and len(_camp_n[_ctx.qid]) >= 2:
                    _INF.log_every(m.a, f"p431:{_ctx.qid}", 300, f"[P431] {mob} 30 分钟内已守点 {len(_camp_n[_ctx.qid])} 次都被抢杀，先做别的任务，不再守")
                elif rs and rs <= 600 and camp.get(_ctx.qid, 0) < time.time() - (rs + 90) * 2:
                    camp[_ctx.qid] = time.time()
                    _camp_n[_ctx.qid].append(time.time())
                    _lib.log(m.a, f"{mob} 刚被别人杀了（重生 {round(rs / 60, 1)} 分钟），全队守在刷新点等它刷新")
                    t_end = time.time() + rs + 60
                    while time.time() < t_end and not party.stop:
                        es = m.look(limit=60)
                        tgt = [e for e in es if e["name"] == mob and e.get("alive", True)]
                        if tgt:
                            _lib.log(m.a, f"{mob} 刷新了，开打")
                            return _DOM_common_helpers._took(hunt(m, party, tgt[0]))
                        foes = [e for e in es if _DOM_combat_hunting.attackable(e) and e.get("distance", 99) < 25
                                and e.get("reaction") == "hostile"]
                        if m.st.get("combat") and foes:
                            return _DOM_common_helpers._took(hunt(m, party, T.pick_target(foes, es, m.pos)))    # 守点时有怪上来就打
                        time.sleep(5)
                        m.status()
                    _lib.log(m.a, f"守了 {round(rs / 60 + 1)} 分钟 {mob} 还没刷新（可能被别人抢先），先做别的")
            if _lib.dist(m.pos, p) <= (3.5 if single else 40):
                party._trip = None                                          # P28：到了，行程结束
                party.__dict__.setdefault("_detour", {}).pop(_ctx.qid, None)     # 到了：下次再出发重新计数
                _src_arrived(m, party, _ctx.qid, (kind, name))                   # P65 再开
                # P86：怪在刷新点 spawndist 范围里游荡，离队长 60–120 码时被 _safe_pull_ents 的 PULL_MAX 删掉，
                # 原来直接记「没找到」（B 01:00–01:15 Thelsamar 10 个点全落空、0 战斗）。先朝过滤前看到的怪走近
                if _DOM_combat_hunting._approach_far(m, party, _ctx.raw_ents, _ctx.ents,
                                 lambda e: any(matches(e, k, n) for (k, n) in _ctx.needs if k != "object"), name):
                    return True
                # we're at the spawn point and the target isn't here (rare / single spawn, or
                # killed by someone else): after 2 misses, park this quest for 15 min
                miss = party.__dict__.setdefault("spawn_miss", {})
                cl = getattr(party, "_contest_last", None)
                if cl and time.time() - cl[1] < 15:
                    # P92：别的玩家在清这片：不算「在等重生」，不翻倍；这片已标 20 分钟不来，下一 tick 换点/换任务
                    miss[_ctx.qid] = 0
                    party._contest_last = None
                    party._trip = None
                    return True
                miss[_ctx.qid] = miss.get(_ctx.qid, 0) + 1
                try:                                     # 刷新点计时：这个点被别人打了，按重生时间一半估计下次刷出
                    if kind == "kill":
                        _ST_.note_empty(m.map, name, p)
                        _alt = [q for q, w in _ST_.order(m.map, name, pts, m.pos) if w <= 0 and _lib.dist(q, p) > 40]
                        if _alt:
                            miss[_ctx.qid] = 0                # 还有已刷出来的点：直接去那里，不算「连续没找到」
                            _INF.log_every(m.a, f"stmr:{name}", 60, f"[刷新计时] {name} 这个点空了，换去已刷出来的点"
                                                               f" {[round(_alt[0][0]), round(_alt[0][1])]}（{round(_lib.dist(m.pos, _alt[0]))} 码）")
                            return True
                except Exception:   # noqa: BLE001
                    pass
                lk = _src_lock(party)
                if miss[_ctx.qid] >= 2 and lk and lk[0] == _ctx.qid and lk[1] == (kind, name):
                    # P106 第 1 条：13:33:08 刚到锁定的 Goretusk 就判「连续 2 次没找到」，31 秒里退避翻倍到 24 分钟，
                    # 锁定却还占着任务 22。锁定的来源确认在等重生：直接解除锁定，只停这一种来源（不翻倍、不停任务），换下一个来源
                    rs = db_respawn(m.map, name)
                    park = max(240, rs + 60) if rs else 600
                    miss[_ctx.qid] = 0
                    party._src_lock_v = None
                    party._src_arr = None
                    nskip[(_ctx.qid, name)] = time.time() + park
                    _lib.log(m.a, f"[锁定来源] {name}（任务 {_ctx.qid}）刷新点连续 2 次没找到，像在等重生：解除锁定，"
                             f"{round(park / 60)} 分钟内先做别的来源（不翻倍）")
                    return True
                if miss[_ctx.qid] >= 2:
                    rs = db_respawn(m.map, name)
                    nmiss = party.__dict__.setdefault("_miss_n", {})
                    nmiss[_ctx.qid] = nmiss.get(_ctx.qid, 0) + 1
                    base = max(240, rs + 60) if rs else 900
                    park = min(1800, base * (2 ** (nmiss[_ctx.qid] - 1)))     # 4 → 8 → 15 → 30 分钟
                    rule = (f"重生 {rs} 秒+60" if rs else "没有重生数据按 15 分钟") + f"，第 {nmiss[_ctx.qid]} 次翻倍，上限 30 分钟"
                    miss[_ctx.qid] = 0
                    others = [k for k in live_needs if k[1] != name]
                    if others:
                        # P44：同一任务还有另一种怪（Gold Dust Exchange：Kobold Miner / Tunneler），只停这一种，
                        # 不让它的冷却把去另一种怪的行程截走
                        nskip[(_ctx.qid, name)] = time.time() + park
                        _lib.log(m.a, f"{name} 刷新点连续 2 次没找到，{round(park/60)} 分钟内先打同任务的 "
                                 f"{others[0][1]}（{rule}）")
                        return True
                    party.skip_focus[_ctx.qid] = time.time() + park
                    party.focus = None
                    import decisions as _DEC
                    _DEC.quest_event(party.name, _ctx.qid, "parked", why="spawn_missing", park_s=park)
                    # P206：同一句 11 分钟刷 169 行（每 2–3 秒一次），日志按任务 + 怪名 60 秒只写一次；循环根因另查
                    _INF.log_every(m.a, f"p206park:{_ctx.qid}:{name}", 60,
                              f"{name} 刷新点连续 2 次没找到（可能在等重生），这个任务 {round(park/60)} 分钟后再来，先做别的（{rule}）")
                    return True
            if _lib.dist(m.pos, p) > 25:
                # 目标点很远：路上先把附近合适等级的怪打掉（每个任务最多绕 DETOUR_MAX 只，免得一直走不到）
                det = party.__dict__.setdefault("_detour", {})
                # 用户 2026-11-20「旁边有怪也不去打」：顺路清怪的计数原来按任务累计、永不清零，同一个任务顺路打满
                # 6 只以后整天都只赶路不打怪（今天 A 「赶路去刷新点」超过 90 秒不打怪 42 次、共 187 分钟）。
                # 改成每趟行程（20 分钟）重新计数
                _dt = party.__dict__.setdefault("_detour_t", {})
                if time.time() - _dt.get(_ctx.qid, 0) > 1200:
                    det[_ctx.qid] = 0
                    _dt[_ctx.qid] = time.time()
                _lk = _src_lock(party)
                if _lib.dist(m.pos, p) > DETOUR_DIST and det.get(_ctx.qid, 0) < _B.DETOUR_MAX and (not _lk or len(_lk) > 3):
                    near = [e for e in _ctx.ents if _DOM_combat_hunting.attackable(e) and e["distance"] < 40
                            and _ctx.lvl - 1 <= (e.get("level") or 0) <= _ctx.lvl + 2]
                    # P121：60 码内有活着的高级/稀有怪（16:50 农场里的 20 级 Foe Reaper 4000）就不清怪，直接走
                    _strong = next((e for e in _ctx.ents if e.get("kind") == "creature" and e.get("alive", True)
                                    and e.get("distance", 99) < 60 and e.get("reaction") == "hostile"
                                    and _DOM_common_helpers._strong_mob(party, e)), None)
                    if _strong:
                        _INF.log_every(m.a, f"detourstrong:{_strong.get('id')}", 60,
                                  f"去 {name} 路上 {round(_strong['distance'])} 码内有 {_strong.get('name')}"
                                  f"（{_strong.get('level')} 级，高级/稀有），不绕路清怪")
                        near = []
                    if near:
                        det[_ctx.qid] = det.get(_ctx.qid, 0) + 1
                        _lib.log(m.a, f"去 {name} 还有 {round(_lib.dist(m.pos, p))} 码，先打掉附近的怪（{det[_ctx.qid]}/{_B.DETOUR_MAX}）")
                        return _DOM_common_helpers._took(hunt(m, party, T.pick_target(near, _ctx.ents, m.pos)))
                if _DOM_movement_travel._pickup_stuck(m, party):                                  # P131 第 2 条
                    return True
                # P174：08:49 队伍 13–15 级，focus 是 10 级的 Bounty on Murlocs，「全队前往 Murloc Lurker 刷新点」2713 码（8 分钟），
                # 而 pick_focus 的 P159 用的是离队长最近的刷新点距离，选中的点（最近的被 bad_spots / 死亡点挡掉后）远得多。
                # 用实际选中的点判：任务等级 ≤ 队伍等级 −3、剩余目标 > NEAR_DONE_LEFT、行程 > P174_TRIP_MAX 码 → 这个任务 1 小时不当 focus
                try:
                    _lvq = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q.get("id") == _ctx.qid), None)
                    _rem = _quest_remaining(party, _ctx.qid)
                    if _lvq and _lvq <= _DOM_common_helpers.party_level(party) - P174_GAP and _lib.dist(m.pos, p) > _B.P174_TRIP_MAX \
                            and (_rem is None or _rem > _B.NEAR_DONE_LEFT) and not _ctx._ordq:
                        party.skip_focus[_ctx.qid] = time.time() + 3600
                        party.focus = None
                        party._src_lock_v = None
                        party._src_arr = None
                        _lib.log(m.a, f"[P174] 任务 {_ctx.qid}（{_lvq} 级，队伍 {_DOM_common_helpers.party_level(party)} 级）选中的 {name} 刷新点在 "
                                 f"{round(_lib.dist(m.pos, p))} 码外（>{_B.P174_TRIP_MAX}），只给少量经验，1 小时内不当目标")
                        return True
                except Exception as ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p174err", 600, f"[P174] 判断出错：{repr(ex)[:100]}")
                if _lib.dist(m.pos, p) > _B.FOCUS_ABS_MAX and _quest_too_far_abs(m, _ctx.qid) and not _ctx._ordq:
                    # P399：出发前就按 P213 判，不通过不出发（03:28 先飞 5 分钟，到了又被 P213 放掉）
                    party.skip_focus[_ctx.qid] = time.time() + 1800
                    party.focus = None
                    party._src_lock_v = None
                    party._src_arr = None
                    _lib.log(m.a, f"[P399] 任务 {_ctx.qid} 的 {name} 刷新点 {round(_lib.dist(m.pos, p))} 码外且交任务 NPC 也在 "
                             f"{_B.FOCUS_ABS_MAX} 码外，出发前放掉（P213），30 分钟内不当目标")
                    return True
                _note_src_trip(m, party, _ctx.qid, (kind, name), _lib.dist(m.pos, p))  # P65 再开 / P111
                # 用户 2026-11-25：门槛从 FLY_FAR_WALK（1500）降到 FLY_PATH_MIN（600），maybe_fly 用寻路实际路程 / 步行没走到过判断
                if _lib.dist(m.pos, p) >= _B.FLY_PATH_MIN and not trip_locked(party):
                    # 用户 2026-11-22「太远的，用飞行点的交通工具」：长途去刷新点出发前先看能不能飞 / 炉石（同一点 10 分钟试一次）
                    _ft = party.__dict__.setdefault("_trip_fly_t", {})
                    _fk = (round(p[0] / 50), round(p[1] / 50))
                    if time.time() - _ft.get(_fk, 0) > 600:
                        _ft[_fk] = time.time()
                        if _DOM_common_helpers.maybe_hearth(m, party, list(p)):
                            return True
                if _lib.dist(m.pos, p) > _B.LONG_TRIP and not trip_locked(party):
                    # P28：长途行程走到（或超过 1.5 倍预计时间）之前不换目标
                    party._trip = (_ctx.qid, time.time() + 1.5 * _lib.dist(m.pos, p) * 1.3 / _B.RUN_SPEED + 60)
                    party._last_trip = (_ctx.qid, time.time())   # P385
                # P597：锁定行程期间每 60 秒复查目标簇 / 路线（30 分钟不去名单、湖框、营圈、死亡点），命中就解除锁定、任务停 2 小时
                if _ctx.qid and _p597_trip_check(m, party, _ctx.qid, name, p):
                    return True
                # P276：22:50–23:34 去 Old Jug 的路 4 次穿过 Westfall 北岸水边走廊（Murloc / Riverpaw），4 人次死亡，
                # 队伍 90 分钟 ≈0 经验。长途去物体 / 刷新点的行程：①导航路线 150 码内有 ≥2 个热死亡点，或
                # ②已走时间 >预计 4 倍且离目标仍 >500 码：这个 focus 任务停 90 分钟，先去别处刷怪 / 做别的任务
                try:
                    _p276 = None
                    _o276 = party.__dict__.get("_walk_obs")
                    if _ctx.qid and _lib.dist(m.pos, p) > 500 and _o276 and _lib.dist(_o276[0], (round(p[0]), round(p[1]))) <= 50:
                        _el276 = time.time() - _o276[1] - (_o276[5] if len(_o276) > 5 else 0.0)
                        if _el276 > 4 * (_o276[2] * 1.3 / _B.RUN_SPEED + 60):
                            _p276 = f"已走 {round(_el276 / 60)} 分钟，是预计的 4 倍以上，还剩 {round(_lib.dist(m.pos, p))} 码"
                    _nav276 = getattr(_lib, "_nav", None)
                    if not _p276 and _ctx.qid and _nav276 is not None and _lib.dist(m.pos, p) > 300:
                        _c276 = party.__dict__.setdefault("_p276_cache", {})
                        _k276 = (_ctx.qid, round(p[0] / 50), round(p[1] / 50))
                        _h276 = _c276.get(_k276)
                        if not _h276 or time.time() - _h276[0] > 300:
                            _path276 = _nav276.find_path(m.map, tuple(m.pos[:3]), tuple(p[:3])) or []
                            _ds276 = _danger0.death_spots(m.map)
                            _n276 = sum(1 for d in _ds276 if any(_lib.dist(pt, d) <= 150 for pt in _path276
                                                                  if _lib.dist(pt, m.pos) >= 120 and _lib.dist(pt, p) >= 60))
                            _h276 = (time.time(), _n276)
                            _c276[_k276] = _h276
                        if _h276[1] >= 2:
                            _p276 = f"导航路线 150 码内有 {_h276[1]} 个最近的死亡点"
                    if _p276 and party.skip_focus.get(_ctx.qid, 0) < time.time():
                        # P560：还有别的簇 / 别的来源怪就只停这一簇，不停整个任务
                        if _p560_park_cluster(m, party, _ctx.qid, name, p, pts, live_needs, 5400, _p276):
                            return True
                        party.skip_focus[_ctx.qid] = time.time() + 5400
                        party.focus = None
                        party._src_lock_v = None
                        party._src_arr = None
                        _lib.log(m.a, f"[P276] 任务 {_ctx.qid} 去 {name} {[round(v) for v in p[:2]]}：{_p276}，这个任务停 90 分钟，先做别的")
                        return True
                except Exception as ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p276err", 600, f"[P276] 判断出错：{repr(ex)[:100]}")
                if _DOM_movement_travel._slow_trip_reroute(m, party, p):                          # P96
                    return True
                before = m.pos
                # P37：长途行程 3 分钟剩余距离缩短不到 30 码，也算走不到（导航卡在同一处）
                # P37 复查：上一趟被死亡/别的行程打断后，进度计时要重置——超过 60 秒没走这段代码就重新计时
                dnow = _lib.dist(m.pos, p)
                prog = party.__dict__.get("_trip_prog")
                stalled = False
                spot = (round(p[0]), round(p[1]))
                now = time.time()
                if prog and len(prog) == 5 and prog[0] == _ctx.qid and prog[3] == spot and now - prog[4] < 60:
                    if now - prog[1] >= 180:
                        stalled = prog[2] - dnow < 30
                        party._trip_prog = (_ctx.qid, now, dnow, spot, now)
                    else:
                        party._trip_prog = (*prog[:4], now)
                else:
                    party._trip_prog = (_ctx.qid, now, dnow, spot, now)
                if not stalled:
                    _DOM_movement_travel.hop_toward(m, p)                     # 分段走，每段后检查队员
                    m.status()
                    t = getattr(party, "_trip", None)
                    if t and t[0] == _ctx.qid and _lib.dist(m.pos, p) < dnow - 5:
                        # P44：还在走近就顺延截止时间（路上打怪、等队员会超过 1.5 倍预计时间），走不到交给上面的 3 分钟检查
                        party._trip = (_ctx.qid, max(t[1], time.time() + 1.5 * _lib.dist(m.pos, p) * 1.3 / _B.RUN_SPEED + 60))
                if stalled or _lib.dist(before, m.pos) < 5:
                    key = (round(p[0]), round(p[1]))
                    if _DOM_survival_death_retreat.danger_members(party):
                        # P43 第 4 条：人卡在不该去的区域（如 Searing Gorge），问题在自己的位置，不在刷新点
                        party.focus = None
                        party._trip = None
                        party._trip_prog = None
                        _lib.log(m.a, f"{name} 刷新点走不到，但人在远高于等级的区域（卡在 {[round(v) for v in m.pos]}），"
                                 f"不记这个刷新点")
                        return True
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
                            if _lib.dist(_p0, m.pos) <= 5:
                                _r = m.a.call("unstuck")
                                time.sleep(1.5)
                                m.status()
                                _lib.log(m.a, f"[P415] {name} 刷新点走不到第 {un[key] + 1} 次，跳了 3 次没动，用 unstuck：{str(_r)[:160]}")
                            else:
                                _lib.log(m.a, f"[P415] {name} 刷新点走不到，跳了 3 次脱困（移动 {round(_lib.dist(_p0, m.pos))} 码），再试一次")
                            if _lib.dist(_p0, m.pos) > 5:
                                return True
                        except Exception as ex:   # noqa: BLE001
                            _INF.log_every(m.a, "p415err", 300, f"[P415] 脱困出错：{repr(ex)[:80]}")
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
                    _ctx.bad[key] = time.time() + park
                    if not stalled:                          # P406：原地走不动 → 这个点 100 码内都先别试
                        _cl2 = [c for c in party.__dict__.get("_p406_cl", []) if c[2] > time.time()]
                        _cl2.append((p[0], p[1], time.time() + 600))
                        party._p406_cl = _cl2[-20:]
                    # P560：走不到只停这一簇；还有别的簇 / 别的来源怪就不停整个任务（2 小时）
                    _why560 = f"刷新点走不到（第 {un[key]} 次）"
                    if _p560_park_cluster(m, party, _ctx.qid, name, p, pts, live_needs, min(park, 1800), _why560):
                        party._trip_prog = None
                        return True
                    party.focus = None
                    party.skip_focus[_ctx.qid] = time.time() + park
                    party._trip = None
                    import decisions as _DEC
                    _DEC.quest_event(party.name, _ctx.qid, "parked", why="unreachable", park_s=park)
                    party._trip_prog = None
                    _lib.log(m.a, f"{name} 刷新点走不到（{'3 分钟没走近 30 码' if stalled else '原地走不动'}，"
                             f"卡在 {[round(v) for v in m.pos]}，还差 {round(_lib.dist(m.pos, p))} 码，第 {un[key]} 次），"
                             f"{round(park / 60)} 分钟内换别的目标")
                    try:
                        party.save()
                    except Exception:   # noqa: BLE001
                        pass
                return True
    # P92：这个任务所有来源都在「有人在清」的片里：换 focus 20 分钟，不计入退避翻倍
    if _ctx.qid and live_needs and len(_contest_hit) == len(live_needs):
        if lock and lock[0] == _ctx.qid:                         # P101：锁定的来源被判有人在清，解锁，不再互相压着
            party._src_lock_v = None
            party._src_arr = None
            party._src_open = None
            _lib.log(m.a, f"[锁定来源] {lock[1][1]}（任务 {_ctx.qid}）有别人在清，解除锁定")
        party.skip_focus[_ctx.qid] = time.time() + _CONST.CONTEST_PARK
        party.focus = None
        _INF.log_every(m.a, f"contest_q:{_ctx.qid}", 300, f"[有人在清] 任务 {_ctx.qid} 的来源（{'/'.join(k[1] for k in _contest_hit)}）都有别人在清，"
                 f"{_CONST.CONTEST_PARK // 60} 分钟内先做别的任务")
        return True
    for (nm, nw, na, nd) in _no_src:
        _INF.log_every(m.a, f"nosrc:{_ctx.qid}:{nm}", 600,
                  f"[来源没去处] 物品 {nm}（任务 {_ctx.qid}）：world 点 {nw} / anchor 过滤后 {na} / DB 点 {nd}")
    return False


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


def db_spawns(map_id, name):
    """Server DB spawn points of a creature (by exact name) on this map."""
    return [[x, y, z] for x, y, z, _ in _B._db_rows(map_id, name)]


def db_respawn(map_id, name):
    rows = _B._db_rows(map_id, name)
    return min((r[3] or 0) for r in rows) if rows else 0


def matches(e, kind, name):
    n = e["name"].lower()
    if kind == "kill":
        return n == name.lower()
    if kind == "object":
        return e.get("kind") == "object" and (e.get("quest_objective") or name.lower() in n)
    if kind == "collect":
        if e.get("kind") == "object":
            return bool(e.get("quest_objective"))
        return n in _DOM_logistics_bags_bank.loot_sources(name) or any(w.lower() in n for w in Q.item_words(name)) or n == name.lower()
    return False


def _repeat_reward(qid):
    """可重复任务（SpecialFlags & 1）的奖励物品 id；不是可重复任务或没有物品奖励返回 None。"""
    if qid not in _B._REPEAT_Q:
        r = None
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            row = db.execute("SELECT SpecialFlags, RewItemId1 FROM quest_template WHERE entry = ?", (qid,)).fetchone()
            db.close()
            if row and (row[0] or 0) & 1 and row[1]:
                r = int(row[1])
        except Exception:   # noqa: BLE001
            r = None
        _B._REPEAT_Q[qid] = r
    return _B._REPEAT_Q[qid]


def log_room(x):
    """x 的任务日志还剩几格。"""
    return _CONST.QUEST_LOG_MAX - len(Q.quest_log(x))


def can_take(m, party, x, qid):
    """x 现在能不能接 qid：等级够，日志有空位或有可放弃的任务（只判断，不放弃）。"""
    g = Q.guide().get(qid) or {}
    if (x.level or 0) < (g.get("min_level") or 1):
        return False
    return log_room(x) > 0 or bool(_B._droppable(m, party, x))


def _p720_far(m, party, pos, forced):
    """P720：换区途中，非用户指令的交任务 / 补接点离队长 >P720_NEAR 码就不专程去。"""
    try:
        return not forced and _DOM_movement_travel._p720_wet_trip(party) and _lib.dist(m.pos, pos) > _B.P720_NEAR
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p720err", 600, f"[P720] 判断出错：{repr(ex)[:80]}")
        return False


def log_pressure(x, party=None):
    """交任务不再按「不专程去」类规则跳过的条件，满足一条就算：
    ① 日志 ≥LOG_PRESSURE 个且已完成没交的 ≥DONE_PRESSURE 个；② 已完成没交的 ≥DONE_MAX 个；
    ③ 有已完成的任务挂了 ≥DONE_AGE_S 秒（按这个人第一次被看到「已完成」算，交掉就清）。"""
    ql = Q.quest_log(x)
    done = [q.get("id") for q in ql if q.get("status") == "complete"]
    if len(ql) >= _B.LOG_PRESSURE and len(done) >= _B.DONE_PRESSURE or len(done) >= _B.DONE_MAX:
        return True
    if party is None:
        return False
    seen = party.__dict__.setdefault("_held_done", {})
    now = time.time()
    for k in [k for k in seen if k[0] == x.name and k[1] not in done]:
        seen.pop(k)
    return any(now - seen.setdefault((x.name, qid), now) >= _B.DONE_AGE_S for qid in done)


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


def _p786_hz_check(m, party, q, name, pos, far, forced):
    """P786：飞行前检查终点步行末段。路线有比队伍最高等级高 4 级以上的怪就记 _hi_reject / far 2 小时并返回 True（调用方 continue）。"""
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    src = tuple(m.pos[:2])
    best = _lib.dist(m.pos, pos)
    for f in _B._FMS:
        if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node:
            d = _lib.dist((f["x"], f["y"]), pos)
            if d < best:
                best, src = d, (f["x"], f["y"])
    if best < 300:
        return False
    _hi = _DOM_common_helpers._line_high(m, party, src, pos, above=4)
    if not _hi:
        return False
    party.__dict__.setdefault("_hi_reject", {})[q["id"]] = time.time()
    far[q["id"]] = time.time() + _hard_ttl(party, q["id"])   # P824：12 小时
    party.__dict__.setdefault("_far_hard", {})[q["id"]] = far[q["id"]]   # P787：同上，安全类拒绝日志压力下不放开
    party.save()
    _INF.log_every(m.a, f"p786hz:{q['id']}", 600,
              f"[P786] 去 {name} 交 [{q['title']}]：飞行前查步行末段，从 {[round(src[0]), round(src[1])]} 走到终点经过 "
              f"{[round(v) for v in _hi[0][:2]]}（{_hi[1]}），不飞不走这趟，2 小时内不再考虑")
    return True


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
        _lib.log(mem.a, f"[交任务] 背包 0 格放不下任务奖励，又没有垃圾可丢：丢掉 {it['name']}×{n} 腾 1 格")
        return 1
    _lib.log(mem.a, f"[交任务] 丢 {it['name']}×{n} 腾格失败：{str(r)[:100]}")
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
        if len(its) >= 2 and _B._ITEM_CLASS.get(str(iid)) == 0 and not any(w in its[0]["name"] for w in skip):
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
            _lib.log(mem.a, f"[P239] 交任务奖励要 {need} 格，只剩 {free + freed - 1} 格：丢掉 {it['name']}×{it.get('count') or 1}")
    return freed


def _pick_focus_raw(m, party):  # 原来叫 pick_focus，被第 12162 行的同名包装覆盖；包装通过这个名字调它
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
                    _INF.log_every(m.a, f"p397:{q['id']}", 1800, f"[P397] [{q.get('title')}] 的目标物体在 Everstill 湖底，不当目标")
                    continue
                # P672：quests.json 没有条目的任务，来源只在副本地图（386 What Comes Around… → Stockade）不当目标
                try:
                    if not Q.guide().get(q["id"]):
                        _dm = _p672_dungeon_only(q["id"])
                        if _dm:
                            _INF.log_every(m.a, f"p672:{q['id']}", 1800, f"[P672] [{q.get('title')}] 来源只在副本地图 {_dm}，无攻略条目，不当目标")
                            continue
                except Exception as e:   # noqa: BLE001
                    _INF.log_every(m.a, "p672err", 600, f"[P672] 判断出错 {e}")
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
                    _INF.log_every(m.a, f"p793:{k}", 1800, f"[P793] [{titles.get(k)}] QuestLevel {_q0} 只要物品，按 MinLevel {qlv} 级判")
            except Exception as e:   # noqa: BLE001
                _INF.log_every(m.a, "p793err", 600, f"[P793] 判断出错 {e}")
            if qlv and qlv > _DOM_common_helpers.party_level(party) + _quest_above(party):   # P577：5 人全在场放宽到 +3
                hard = (f"任务等级 {qlv}", qlv)
            if not hard:
                try:                      # P577（接 P554）：精英来源任务，全员在场且条件满足才当目标
                    _eb = _DOM_combat_hunting.quest_elite_block(party, k, qlv)
                    if _eb:
                        hard = (f"精英来源（{_eb}）", qlv or 0)
                        _INF.log_every(m.a, f"p577:{k}", 1800, f"[P577] [{titles.get(k)}] {_eb}，不当目标")
                except Exception as e:   # noqa: BLE001
                    _INF.log_every(m.a, "p577err", 600, f"[P577] 精英判断出错 {e}")
            if not hard and qlv and qlv > _DOM_common_helpers.party_level(party) + _B.QUEST_ABOVE or (not hard and _DOM_combat_hunting._p577_has_elite(k)):
                try:                      # P577（第二次）：放宽出来的任务（等级 +3 / 精英来源）还要来源刷新点安全，不能落在营地圈 / 死亡点 / 穿营路线上
                    _sb = _DOM_survival_death_retreat._p577_source_unsafe(m, k)
                    if _sb:
                        hard = (f"放宽任务但来源不安全（{_sb}）", qlv or 0)
                        _INF.log_every(m.a, f"p577s:{k}", 1800, f"[P577] [{titles.get(k)}] 放宽后仍不当目标：{_sb}")
                except Exception as e:   # noqa: BLE001
                    _INF.log_every(m.a, "p577serr", 600, f"[P577] 来源安全判断出错 {e}")
        if hard:
            count.pop(k)
            hard_all[k] = list(hard)
            if time.time() - party.__dict__.setdefault("_hard_log", {}).get(k, 0) > 600:
                party._hard_log[k] = time.time()
                _lib.log(m.a, f"[{titles.get(k)}] 的怪 {hard[0]} 有 {hard[1]} 级，太高，等队伍升级再做")
    for k in list(count):                        # 用户 2026-11-22：任务怪全都比队伍低 5 级以上（队伍平均 ≥14）只顺路做
        _lm = _DOM_combat_hunting.quest_low_mobs(party, k)
        if _lm:
            d = _quest_near_dist(m, k)
            if d is None or d > _B.LOW_PASSBY:
                count.pop(k)
                _INF.log_every(m.a, f"lowmobfocus:{k}", 1800, f"[{titles.get(k)}] 的怪 {_lm[0]}（{_lm[1]} 级）比队伍低 "
                          f"{_B.LOWMOB_GAP} 级以上，不当目标，路过再做")
    for k in list(count):                        # 用户 2026-11-20：比队伍低 5 级以上的任务只顺路做
        lv = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q["id"] == k), None)
        if _DOM_party_regroup.too_low(party, lv):
            d = _quest_near_dist(m, k)
            if d is None or d > _B.LOW_PASSBY:
                count.pop(k)
                _INF.log_every(m.a, f"lowfocus:{k}", 1800, f"[{titles.get(k)}]（{lv} 级）比队伍低 {_B.LOW_GAP} 级以上，"
                          f"目标{'位置不明' if d is None else f' {round(d)} 码外'}，不当目标，路过再做")
    # P159：低价值远程任务不当 focus（10 级任务 Riverpaw Gnoll Bounty 对 12–15 级队伍，目标 + 交任务人往返合计
    # >800 码，25 分钟全在赶路、0 场目标怪战斗，经验/时 284–344）。差得多的任务（只差 ≤NEAR_DONE_LEFT 个目标）不拦
    for k in list(count):
        try:
            lv = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q["id"] == k), None)
            if not lv or lv > _DOM_common_helpers.party_level(party) - P159_LOW_GAP:
                continue
            r = _quest_remaining(party, k)
            if r is not None and r <= _B.NEAR_DONE_LEFT:
                continue
            d = _quest_near_dist(m, k)
            ep = quest_ender_pos(m.map, k)
            de = _lib.dist(m.pos, ep) if ep else None
            if d is not None and d + (de or 0) > P159_TRIP_MAX:
                count.pop(k)
                _INF.log_every(m.a, f"p159:{k}", 1800,
                          f"[P159] [{titles.get(k)}]（{lv} 级，队伍 {_DOM_common_helpers.party_level(party)} 级）目标 {round(d)} 码 + 交任务 "
                          f"{round(de) if de is not None else '?'} 码 > {P159_TRIP_MAX}，奖励低，不当目标，路过再做")
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "p159err", 600, f"[P159] 低价值远程任务判断出错：{repr(ex)[:100]}")
    # P209：18:00–18:43 队伍 15–16 级一直 focus 7 级的 Gold Dust Exchange（就在身边，LOW_PASSBY 放行），
    # 全是灰名怪，60 分钟经验 0，P159 又把 Westfall 的目标挡了回不去。比队伍低 LAG_LOW_GAP 级以上、
    # 又不是只差一点的任务，不论远近都不当 focus（P207 只管了「补落后」分支，focus 选择没管）
    for k in list(count):
        try:
            lv = next((q.get("level") for mem in party.members for q in Q.quest_log(mem) if q["id"] == k), None)
            if not lv or lv > _DOM_common_helpers.party_level(party) - _B.LAG_LOW_GAP:
                continue
            r = _quest_remaining(party, k)
            if r is not None and r <= _B.NEAR_DONE_LEFT:
                continue
            count.pop(k)
            _INF.log_every(m.a, f"p209:{k}", 900,
                      f"[P209] [{titles.get(k)}]（{lv} 级）比队伍 {_DOM_common_helpers.party_level(party)} 级低 ≥{_B.LAG_LOW_GAP} 级，灰名怪没经验，不当目标")
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "p209err", 600, f"[P209] 判断出错：{repr(ex)[:100]}")
    # P151：目标离队长 >FOCUS_FAR 码的任务不当 focus（B 并入 A 后带来的 Dun Morogh 任务 Frostmane Hold 287
    # 占住 focus 36+ 分钟，Westfall 的 Westfall Stew 只差 1 个 Murloc Eye 却从没轮到）。路过再做；
    # 查不到目标位置（None）时保持原样，不误杀。
    for k in list(count):
        try:
            d = _quest_near_dist(m, k)
        except Exception:   # noqa: BLE001
            d = None
        if d is not None and d > _B.FOCUS_FAR:
            count.pop(k)
            _INF.log_every(m.a, f"farfocus:{k}", 1800,
                      f"[{titles.get(k)}] 目标在 {round(d)} 码外（>{_B.FOCUS_FAR}），不当目标，路过再做")
    # P213：19:17 P212 放掉 Poor Old Blanchy 后 focus 换成 Dun Morogh 的 Filthy Paws（B 并队前遗留），触发 5908 码长途锁定行程，
    # 队伍留在 Elwynn 空转。目标是物体（_quest_near_dist 查不到）时 P151 挡不住，再按交任务 NPC 的位置挡一次：
    # 交任务 NPC 离队伍 >FOCUS_ABS_MAX 码（同一张地图）的任务不当 focus
    for k in list(count):
        if _quest_too_far_abs(m, k):
            count.pop(k)
            _INF.log_every(m.a, f"p213:{k}", 1800,
                      f"[P213] [{titles.get(k)}] 交任务 NPC 离队伍 >{_B.FOCUS_ABS_MAX} 码，别区遗留任务，不当目标")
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
                if r is not None and r <= _B.NEAR_DONE_LEFT:
                    d = _quest_near_dist(m, k)
                    if d is not None and d <= _B.NEAR_DONE_R:
                        nd[k] = (r, d)
            if nd and not (party.focus in nd):
                k = min(nd, key=lambda x: (nd[x][0], nd[x][1], x))
                if party.focus is None or party.focus not in count or party.focus != k:
                    _lib.log(m.a, f"[P153] [{titles.get(k)}] 只差 {nd[k][0]} 个目标、目标点 {round(nd[k][1])} 码，"
                             f"优先于当前目标 {titles.get(party.focus) if party.focus else '无'}")
                    party.focus = k
                    party.__dict__["_p153_hold"] = (k, time.time() + P153_HOLD_S)   # P155(b)：10 分钟内不被落后任务抢回
                    return k
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "p153err", 600, f"[P153] 近完成任务优先判断出错：{repr(ex)[:100]}")
    # P385：锁定行程（去某任务的刷新点/箱子）被学专业、送信、清包等打断后，落地时目标点 ≤RESUME_TRIP_R 码，
    # 直接把那个任务恢复成 focus（Humble Beginnings 的箱子离 Thor 落点 712 码，超过 NEAR_DONE_R 一直排不上，60+ 分钟 0/1）
    try:
        _lt = party.__dict__.get("_last_trip")
        if _lt and time.time() - _lt[1] < _CONST.RESUME_TRIP_S and _lt[0] in count and party.focus != _lt[0] \
                and party.skip_focus.get(_lt[0], 0) < time.time() and _lt[0] not in Q.SKIP_QUESTS and not trip_locked(party):   # P597：标跳过的不捡回
            _d = _quest_near_dist(m, _lt[0])
            if _d is not None and _d <= _B.RESUME_TRIP_R:
                _lib.log(m.a, f"[P385] 恢复被打断的行程目标 [{titles.get(_lt[0])}]（目标点 {round(_d)} 码），"
                         f"原 focus {titles.get(party.focus) if party.focus else '无'}")
                party.focus = _lt[0]
                party.__dict__["_p153_hold"] = (_lt[0], time.time() + P153_HOLD_S)
                return _lt[0]
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p385err", 600, f"[P385] 恢复行程目标出错：{repr(ex)[:100]}")
    _h = party.__dict__.get("_p153_hold")
    if _h and _h[0] == party.focus and party.focus in count and time.time() < _h[1]:
        return party.focus                       # P155(b)：P153 切来的近完成任务 10 分钟内保持
    # 用户 2026-11-22「任务优先做大家都有的任务」：当前目标不是持有人数最多的任务时也换
    _maxc = max(count.values()) if count else 0
    if party.focus in count and count[party.focus] < _maxc and not trip_locked(party):
        _INF.log_every(m.a, f"sharedfocus:{party.focus}", 600,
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
    _INF.log_every(m.a, f"focuslog:{party.focus}:{count[party.focus]}", 60,
              f"当前目标任务: [{titles[party.focus]}]（{count[party.focus]} 人共享）")   # P474：每循环重复刷屏，同一条 60 秒一行
    if len(count) > 1:                           # Decider D3 训练数据：只有一个候选时没有可选的
        import decisions as _DEC
        _DEC.focus_pick(m, party, count, titles, levels, cls_of, lag, hard_all, party.focus)
    return party.focus


def _src_lock(party):
    """P65 再开：当前锁定的 (qid, (kind, name), 到期时间)，过期返回 None。"""
    v = getattr(party, "_src_lock_v", None)
    if v and v[2] > time.time():
        if len(v) >= 4:
            # P170(a)：08:38:23 锁定行程「去 Morgan the Collector 620 码，走到之前不换来源」，6 秒后死在刚团灭的 Murloc 营地 (-9248,-1201)。
            # 行程锁定期间，队长 150 码内已有 ≥2 个热死亡点（怪）就解锁、10 分钟内不再按行程锁，让选点逻辑重新避开死亡点
            try:
                _lp = party.leader.pos
                _n = sum(1 for d in _danger0.death_spots(party.leader.map) if _lib.dist(_lp, d) <= 150)
                if _n >= 2:
                    party._src_lock_v = None
                    party._trip_unlock_t = time.time()
                    _INF.log_every(party.leader.a, "p170_unlock", 60,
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


def _collect_db_spawns(m, party, qid, item):
    """P65 重开第 2 次：收集物品在 world 里没有点时，用掉落它的、等级在上限内的怪的 DB 刷新点。"""
    cap = _DOM_common_helpers.party_level(party) + getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    pts = []
    for n, lo in _DOM_combat_hunting._collect_db_src(item):
        if lo > cap or (_B._MOB_LV.get(n) or 0) > cap + 1 or _B._rare_mob(n) or _DOM_combat_hunting._friendly_mob(m.map, n):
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
        return [p for p in pts if _lib.dist(p, m.pos) < 4000]
    return [p for p in pts if _lib.dist(p, party.anchor or m.pos) < 1500]


def db_object_spawns(map_id, name):
    """Server DB spawn points of a gameobject (by exact name) on this map."""
    key = (map_id, name)
    if key not in _B._OBJ_CACHE:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            _B._OBJ_CACHE[key] = [list(r) for r in db.execute(
                "SELECT g.position_x, g.position_y, g.position_z FROM gameobject g JOIN gameobject_template t ON t.entry = g.id "
                "WHERE t.name = ? AND g.map = ?", (name, map_id))]
            db.close()
        except Exception:   # noqa: BLE001
            _B._OBJ_CACHE[key] = []
    return _B._OBJ_CACHE[key]


def _sparse_pts(m, party, name, pts):
    """P98 第 1 条：B（没有治疗）按「最近」选进了 (-5045,-2912)：80 码内 9 只、Elder Black Bear 30 码内还有 4 只。
    最近的 8 个刷新点里，没有治疗只留 30 码内别的怪 ≤1 只的点，有治疗 ≤2 只；都不满足就照原样。"""
    try:
        lim = 1 if _DOM_combat_hunting._no_healer(party) else 2
        near = sorted(pts, key=lambda q: _lib.dist(m.pos, q))[:8]
        ok = [q for q in near if _DOM_party_regroup._spot_crowd(m, q, view=m.pos) <= lim]
        if not ok:
            return pts
        if ok[0] is not near[0]:
            _INF.log_every(m.a, f"sparse:{name}", 600,
                      f"[选点] {name} 最近的刷新点 {[round(v) for v in near[0][:2]]} {_B.CROWD_R} 码内有 "
                      f"{_DOM_party_regroup._spot_crowd(m, near[0], view=m.pos)} 只别的怪（{'没有治疗' if lim == 1 else '有治疗'}上限 {lim}），"
                      f"改去 {[round(v) for v in ok[0][:2]]}（{_DOM_party_regroup._spot_crowd(m, ok[0], view=m.pos)} 只，"
                      f"{round(_lib.dist(m.pos, ok[0]))} 码）")
        return ok
    except Exception:   # noqa: BLE001
        return pts


def _note_src_trip(m, party, qid, key, d=0):
    """P65 再开：记一次「全队前往 X 刷新点」出发（同一来源 60 秒内连续的算同一趟）。
    30 分钟内 ≥3 趟都没到（中途被别的来源 / 低等级任务截走），就锁定这个来源。
    P111 第 1 条：A 13:49 / 14:18 / 14:30 三趟去 Murloc Raider（625–1014 码）都被截走（另一来源退避到期、
    分装备后顺路清包），间隔超过 30 分钟窗口，3 趟锁定一直没触发。长途（>LONG_TRIP）出发就锁定这一趟，
    到达后照 _src_arrived 转成 10 分钟的来源锁定；锁定期间仍可顺路打怪（_detour 按这一趟计数）。"""
    if _src_lock(party):
        return
    if d > _B.LONG_TRIP and time.time() - getattr(party, "_trip_unlock_t", 0) > 600:
        party._src_lock_v = (qid, key, time.time() + 1.5 * d * 1.3 / _B.RUN_SPEED + 120, "trip")
        party._last_trip = (qid, time.time())   # P385
        _INF.log_every(m.a, f"triplock:{qid}:{key[1]}", 300,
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
    ts = [t for t in trips.get((qid, key), []) if now - t < _CONST.SRC_LOCK_WINDOW] + [now]
    trips[(qid, key)] = ts
    if len(ts) >= SRC_LOCK_TRIPS:
        party._src_lock_v = (qid, key, now + SRC_LOCK_S)
        party._src_arr = None
        _lib.log(m.a, f"[锁定来源] {key[1]}（任务 {qid}）30 分钟内出发 {len(ts)} 次都被截走，"
                 f"接下来 {SRC_LOCK_S // 60} 分钟只去这里，不换任务、不打别的来源")


def _src_arrived(m, party, qid, key):
    """P65 再开：到了锁定的来源点：从现在起在这里刷 10 分钟（或物品够了自动解锁）。"""
    v = _src_lock(party)
    party._src_open = None                       # 到了：下一次出发算新的一趟
    party.__dict__.get("_src_trips", {}).pop((qid, key), None)
    if v and v[0] == qid and v[1] == key and not getattr(party, "_src_arr", None) == v[:2]:
        party._src_arr = v[:2]
        party._src_lock_v = (qid, key, time.time() + SRC_LOCK_S)
        _lib.log(m.a, f"[锁定来源] 到了 {key[1]} 刷新点，在这里刷 {SRC_LOCK_S // 60} 分钟或刷够再走")


def _contested(party, q):
    """P92：q 在「有人在清」的某片里。"""
    now = time.time()
    return any(a[2] > now and _lib.dist(q, a) < _B.CONTEST_R for a in party.__dict__.get("_contested", []))


def api_build(a=None, refresh=False):
    """服务器 api_version 的最后一段（如 0.0.1.001899 → 1899），5 分钟缓存。拿不到返回 None。"""
    import lib as _lib
    if refresh or time.time() - _B._API["t"] > 300:
        try:
            r = (a or _lib.Agent(1)).call("server_info")
            v = str(r.get("api_version", "")) if isinstance(r, dict) else ""
            _B._API["build"] = int(v.split(".")[-1]) if v.split(".")[-1].isdigit() else None
        except Exception:   # noqa: BLE001
            _B._API["build"] = None
        _B._API["t"] = time.time()
    return _B._API["build"]


def far_trip_blocked(m, party, dest, what):
    """跨区行程（> LOCAL_TRIP 码）且本区还有 ≥LOCAL_MIN 个任务能做：不去，攒着等本区做完。返回是否拦下。"""
    if not dest or _lib.dist(m.pos, dest) <= _B.LOCAL_TRIP:
        return False
    n = _B.local_work(m, party)
    if n < _B.LOCAL_MIN:
        return False
    _INF.log_every(m.a, f"localfirst:{what}", 900, f"[本区优先] {what} 在 {round(_lib.dist(m.pos, dest))} 码外，本区还有 {n} 个任务能做，"
              f"先做完再一起去")
    return True


def low_far(m, party, level, pos):
    """低级任务且目标在 LOW_PASSBY 码外：不专程去。pos 未知时按「不远」处理。"""
    return _DOM_party_regroup.too_low(party, level) and pos is not None and _lib.dist(m.pos, pos) > _B.LOW_PASSBY


def _p597_trip_check(m, party, qid, name, p):
    """P597：03:39 「Shadowhide Gnoll 刷新点 100 码内有 6 个高级怪，30 分钟内不去」，03:40 同一任务又锁定行程去 Shadowhide Gnoll，
    路线穿 Redridge 湖框 / Blackrock 营，03:44 全队 5 人死。锁定行程后只要距目标 >300 码，每 P597_CHECK_S 秒复查：
    ①目标 P560_R 码内有 30 分钟不去的点；②路线穿湖框 / 营圈；③路线 150 码内有死亡点。命中返回 True（调用方 return）。"""
    try:
        if _lib.dist(m.pos, p) <= 300 or not (trip_locked(party) or (len(_src_lock(party) or ()) > 3)):
            return False
        now = time.time()
        ck = party.__dict__.setdefault("_p597_t", {})
        if now - ck.get(qid, 0) < _B.P597_CHECK_S:
            return False
        ck[qid] = now
        why = None
        if any(t > now and _lib.dist(p, k) <= _B.P560_R for k, t in party.bad_spots.items()):
            why = f"去 {name} {[round(v) for v in p[:2]]}：目标 {_B.P560_R} 码内有「30 分钟内不去」的点"
        if not why:
            hz = _DOM_common_helpers._route_hazard(m, p)
            if hz:
                why = f"去 {name} {[round(v) for v in p[:2]]}：{hz}"
        if not why:
            # P803：Kixxle 往西的直线 / 导航路线 t=0.3–0.6 整段是 28 级区（队伍 23 级），_high_zone_guard 反复打回、P385 又恢复同一行程。
            # 出发 / 复查时沿路线每 60 码取点查 _area_level，≥ 队伍均级 +HIGH_ZONE_ABOVE 就停这个任务（P385 看 skip_focus 不再恢复）
            try:
                _pl803 = _DOM_common_helpers.party_level(party)
                _pp803 = (_lib._nav.find_path(m.map, tuple(m.pos[:3]), tuple(p[:3])) or []) if getattr(_lib, "_nav", None) else []
                _pp803 = [tuple(q[:2]) for q in _pp803] or [tuple(m.pos[:2]), tuple(p[:2])]
                for _a803, _b803 in zip(_pp803, _pp803[1:]):
                    _n803 = max(1, int(_lib.dist(_a803, _b803) // 60))
                    for _k803 in range(_n803):
                        _q803 = (_a803[0] + (_b803[0] - _a803[0]) * _k803 / _n803, _a803[1] + (_b803[1] - _a803[1]) * _k803 / _n803)
                        if _lib.dist(_q803, m.pos) < 120 or _lib.dist(_q803, p) < 60:
                            continue
                        _lv803 = _B._area_level(m.map, _q803)
                        if _lv803 is not None and _lv803 >= _pl803 + _B.HIGH_ZONE_ABOVE:
                            why = f"去 {name} {[round(v) for v in p[:2]]}：路线经 ({round(_q803[0])},{round(_q803[1])}) 是 {_lv803} 级区（队伍 {round(_pl803, 1)} 级）"
                            _INF.log_every(m.a, "p803rt", 300, f"[P803] {why}")
                            break
                    if why:
                        break
            except Exception as ex803:   # noqa: BLE001
                _INF.log_every(m.a, "p803err", 600, f"[P803] 路线等级检查出错：{repr(ex803)[:80]}")
        if not why:
            path = (_lib._nav.find_path(m.map, tuple(m.pos[:3]), tuple(p[:3])) or []) if getattr(_lib, "_nav", None) else []
            ds = _danger0.death_spots(m.map)
            n = sum(1 for d in ds if any(_lib.dist(pt, d) <= 150 for pt in path if _lib.dist(pt, m.pos) >= 120 and _lib.dist(pt, p) >= 60))
            if n >= 1:
                why = f"去 {name} {[round(v) for v in p[:2]]}：导航路线 150 码内有 {n} 个最近的死亡点"
        if why:
            _DOM_common_helpers._p597_park_task(m, party, qid, why)
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p597err", 600, f"[P597] 复查行程出错：{repr(ex)[:100]}")
    return False


def _p560_park_cluster(m, party, qid, name, p, pts, live_needs, secs, why):
    """P560：去某个刷新点的路上判了「危险 / 走不到」时，只停这一簇（P560_R 码内的点，secs 秒），不停整个任务。
    18:04 去 Blackrock Grunt 的路线 150 码内 3 个死亡点，P276 把 Blackrock Menace（9/10）整个任务停 90 分钟，
    圈外的 Outrunner 等其它簇、同任务别的来源怪都没机会选，全队刷无关怪。
    还有别的簇（pts 里 P560_R 码外的点）或同任务别的来源怪时返回 True（只停了这一簇，调用方别停任务）；
    一个备选都没有返回 False（调用方按原样停整个任务）。"""
    try:
        others = [q for q in pts if _lib.dist(q, p) > _B.P560_R]
        alt_src = [k for k in live_needs if k[1] != name]
        if not others and not alt_src:
            return False
        now = time.time()
        # P597：同一任务 2 小时内停了 ≥3 次簇（07:31 起任务 91 一轮轮换簇 / 来源怪，路线都穿同一片），改停整个任务
        _pk = [t for t in party.__dict__.setdefault("_p597_parks", {}).get(qid, []) if now - t < _B.P597_PARK_S] + [now]
        party._p597_parks[qid] = _pk
        if len(_pk) >= 3:
            _DOM_common_helpers._p597_park_task(m, party, qid, f"{_B.P597_PARK_S // 3600} 小时内已停簇 {len(_pk)} 次（{why}）")
            return True
        for q in list(pts) + [p]:
            if _lib.dist(q, p) <= _B.P560_R:
                kq = (round(q[0]), round(q[1]))
                party.bad_spots[kq] = max(party.bad_spots.get(kq, 0), now + secs)
        if not others:                                      # 这种怪的点都在这一簇里：停这种怪，换同任务别的来源
            party.__dict__.setdefault("_need_skip", {})[(qid, name)] = now + secs
        party._src_lock_v = None
        party._src_arr = None
        party._trip = None
        _INF.log_every(m.a, f"p560:{qid}:{name}:{round(p[0] / 50)},{round(p[1] / 50)}", 300,
                  f"[P560] 任务 {qid} 去 {name} {[round(v) for v in p[:2]]}：{why}，只停这一簇（{_B.P560_R} 码内 {round(secs / 60)} 分钟），"
                  f"任务不停，改选 {len(others)} 个别簇的点" + ("" if others else f" / 同任务别的来源 {alt_src[0][1]}"))
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p560err", 600, f"[P560] 停一簇出错：{repr(ex)[:100]}")
        return False


def _needs_explore(q):
    prog = q.get("objectives_progress") or []
    return q.get("status") != "complete" and str(q.get("id")) in _B._TRIGGERS \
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
            pts = [p for p in _B._TRIGGERS[str(q["id"])] if p["map"] == m.map]
            if not pts:
                continue
            p = min(pts, key=lambda p: _lib.dist(m.pos, (p["x"], p["y"])))
            tgt = (p["x"], p["y"], p["z"])
            if _lib.dist(m.pos, tgt) > _B.EXPLORE_MAX and "explore_any" not in (getattr(party, "_mig_flags", None) or ()):
                _INF.log_every(m.a, f"explore_far:{q['id']}", 1800,
                          f"[{q.get('title')}] 只差探索目标，但探索点 {round(_lib.dist(m.pos, tgt))} 码太远，路过时再去")
                continue
            if all(_lib.dist(x.pos, tgt) <= max(p["r"], 4) for x in party.members):
                fails.pop(q["id"], None)
                return False                       # 已经都站在探索点里了，等服务器更新任务状态
            _INF.log_every(m.a, f"explore:{q['id']}", 120,
                      f"[{q.get('title')}] 只差探索目标，全队去探索点 ({round(p['x'])}, {round(p['y'])})"
                      f"（{round(_lib.dist(m.pos, tgt))} 码）")
            if _lib.dist(m.pos, tgt) > 30 and _DOM_common_helpers.maybe_hearth(m, party, tgt):
                return True
            party.gather(tgt)
            if _lib.dist(m.pos, tgt) > max(p["r"], 4) + 3:
                fails[q["id"]] = fails.get(q["id"], 0) + 1
                if fails[q["id"]] >= 3:
                    park[q["id"]] = time.time() + EXPLORE_PARK
                    fails.pop(q["id"], None)
                    _lib.log(m.a, f"[{q.get('title')}] 探索点连续 3 次没走到（还差 {round(_lib.dist(m.pos, tgt))} 码），1 小时后再试")
            return True
    return False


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
        _dn = _DOM_survival_death_retreat._p597_deaths(qid, _B.P597_PARK_S)
    _p597 = (s[0] >= 900 and _DOM_survival_death_retreat._p597_deaths(qid, s[0]) >= 1) or (s[0] >= 300 and _dn >= _B.P597_DEATH_N)
    if s[0] < STALL_S and not _p597:
        return
    if is_class_quest(qid):
        # 用户 2026-11-30「职业任务不能被放弃」：不写进跳过表，只暂时换别的目标 30 分钟，并报给 supervisor 查流程
        party.skip_focus[qid] = now + 1800
        st[qid] = [0.0, now, prog]
        _lib.log(m.a, f"[职业任务] 任务 {qid} 当目标 {round(s[0] / 60)} 分钟没进度，不放弃、不跳过，先做别的 30 分钟再回来（请查攻略补流程）")
        return
    title = next((q.get("title") for mem in party.members for q in Q.quest_log(mem) if q.get("id") == qid), str(qid))
    why = _B._stall_reason(m, party, qid, title, round(s[0] / 60))
    if _p597 and s[0] < STALL_S:
        why = f"[P597] 有人在这个任务上死亡（2 小时内 {_dn} 人次），{why}"
    d = _B._load_skips()
    d[qid] = {"title": title, "reason": why, "ts": time.strftime("%Y-%m-%d %H:%M:%S"), "party": party.name,
              "progress": prog}
    _save_skips(d)
    Q.SKIP_QUESTS.add(qid)
    st.pop(qid, None)
    party.focus = None
    _lib.log(m.a, f"[任务跳过] [{title}]（{qid}）一直完成不了，标记跳过：{why}")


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
                        _INF.log_every(m.a, f"ordforce:{i}", 120, f"[指令] 任务 {i} 之前被停，用户指令带 force，解除")
            _cand = _ok
            _INF.log_every(m.a, "ordfocus_dbg", 300, f"[指令诊断] 步骤 {o.get('desc', '')[:20]}：left {o.get('left')} → 可选 {_ok}（focus {party.focus}）"
                      + "；" + "，".join(f"{i}: skip_focus {round(party.skip_focus.get(i, 0) - _now)}s / far_skip "
                                       f"{round(party.__dict__.get('_far_skip', {}).get(i, 0) - _now)}s / 湖底 {_quest_underwater(m, i)}"
                                       for i in o["left"] if i not in _ok))
        if o and o["do"] == "quest" and _cand:
            _hold = {i: sum(1 for x in party.members for q in Q.quest_log(x)
                            if q.get("id") == i and q.get("status") == "incomplete") for i in _cand}
            # 多个任务时：当前目标还没做完就继续；否则先做持有人数最多的
            k = party.focus if party.focus in _hold else max(_cand, key=lambda i: (_hold[i], -o["left"].index(i)))
            if party.focus != k:
                _INF.log_every(m.a, f"ordfocus:{k}", 60, f"[指令] 当前目标任务改为 {k}（{o.get('desc') or '用户指定'}）")   # P406：每分钟最多一条
                party.focus = k
            return k
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "ordererr", 600, f"[指令] 读取出错：{repr(ex)[:100]}")
    k = _pick_focus_raw(m, party)
    try:
        _stall_watch(m, party, k)
        if k is not None and k in Q.SKIP_QUESTS:
            k = _pick_focus_raw(m, party)              # 刚跳过：重新选一个
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "stallerr", 600, f"[任务跳过] 判断出错：{repr(ex)[:100]}")
    try:      # P934：已接的任务来源怪在水中死亡区（24 小时 ≥2 人次）也先不当目标，30 分钟到期；只有它一个可选时不阻止（重选还是它就照常）
        if k is not None:
            _w934 = _DOM_survival_death_retreat._p934_water_risk(m, k)
            if _w934 and party.skip_focus.get(k, 0) < time.time():
                party.skip_focus[k] = time.time() + 1800
                _INF.log_every(m.a, f"p934f:{k}", 600, f"[P934] 目标任务 {k} 暂不选：{_w934}，30 分钟内；重选")
                _k2 = _pick_focus_raw(m, party)
                if _k2 is None or _k2 == k:
                    party.skip_focus.pop(k, None)      # 没有别的可做：降级成只记日志
                else:
                    k = _k2
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p934err", 600, f"[P934] 目标检查出错：{repr(ex)[:80]}")
    return k


def bind_inn(m, party, ents):  # noqa: F811
    inns = [e for e in ents if e.get("kind") == "npc" and "innkeeper" in (e.get("roles") or []) and e["distance"] < 60]
    # P304 重开：_rehearth 判定炉石没绑在当前炉石点的人，站在炉石点旅店老板旁时单独补绑
    rb = party.__dict__.get("_rebind") or {}
    if (rb and inns and inns[0]["name"] == party.home_name
            and not any(x.st.get("combat") for x in party.members)):
        names = [n for n in rb if time.time() - rb[n] < 6 * 3600]
        party.__dict__["_rebind"] = {}
        if names:
            _lib.log(m.a, f"[P304] 在 {party.home_name} 给炉石没绑上的人补绑：{names}")
            res = {x.name: True for x in party.members if x.name not in names}
            res = _DOM_movement_travel._bind_missing(party, party.home_name, party.home, res, "炉石")
            _lib.log(m.a, "[P304] 补绑结果:", {k: str(v)[:20] for k, v in res.items() if k in names})
            failed = [n for n in names if not res.get(n)]
            if failed:                                    # 没绑上的保留标记，下次队长再站到旅店老板旁时重试
                party.__dict__["_rebind"] = {n: time.time() for n in failed}
                _lib.log(m.a, f"[P304] 补绑失败保留重试：{failed}")
            return True
    if inns and inns[0]["name"] != party.home_name:
        w = _DOM_movement_travel._wrong_inn(m, party, inns[0]["name"])
        if w:
            _INF.log_every(m.a, f"innq:{inns[0]['name']}", 1800,
                      f"[炉石] 站在 {inns[0]['name']} 旁，但任务点附近的旅店是 {w}，不在这里绑")
            return _DOM_movement_travel.hearth_to_quests(m, party)
    return _DOM_movement_travel._bind_inn_raw(m, party, ents)


def hunt(m, party, e):  # noqa: F811 — 开战前先排分工
    try:
        if e and not _DOM_combat_hunting._avoid_pull_peek(m, party, e):
            _B._pre_plan(m, party, e)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "preplan_err", 600, f"[开战前分工] 出错：{repr(ex)[:100]}")
    return _DOM_combat_hunting._hunt_raw_pp(m, party, e)



# ---------------- Party 的方法（从 brain.Party 纯搬迁，类里留同名转发）----------------


def Party_needs_for(self, qid):
    """Unfinished objectives for one quest, unioned over members."""
    out = {}
    try:   # P65：objective_targets 按这个上限排序来源（上限内的低级怪先打）
        cap = _DOM_common_helpers.party_level(self) + getattr(RC.book(self), "MOB_LEVEL_ABOVE", 2)
    except Exception:   # noqa: BLE001
        cap = 99
    for m in self.members:
        m._mob_cap = cap
        m._rare_src = _B._rare_mob          # P75：任务来源里的稀有/精英怪不当后备刷新点
        for q in Q.quest_log(m):
            if q["id"] != qid or q.get("status") != "incomplete":
                continue
            for kind, name, more, area in Q.objective_targets(m, q):
                c, a = out.get((kind, name), (0, None))
                out[(kind, name)] = (c + more, a or area)
    return out

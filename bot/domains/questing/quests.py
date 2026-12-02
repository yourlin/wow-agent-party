"""questing / quests：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401


def drop_spare_repeatables(m, party):
    """用户 2026-11-25「旱季这个任务我看别人都完成了，还有人差 1 个道具」：13:25 交完雷霆啤酒（117，可重复）后 5 人又自动接回，
    队长的 Keg of Thunderbrew Lager 13:26 被 P386 丢了。可重复任务的奖励物品，背包里已经有、或者日志里没有任务要它，
    这次重接的就放弃（腾日志，也让手上的 Hops 变成多余的，group_share_quest_items 能整组交给还要做的人）。每 60 秒一次。"""
    if _B.time.time() - getattr(party, "_droprep_t", 0) < 60:
        return False
    party._droprep_t = _B.time.time()
    import items as I
    for x in party.members:
        ql = _B.Q.quest_log(x)
        need_names = {o.get("name") for q in ql for o in (q.get("objectives_progress") or [])
                      if o.get("type") == "collect" and o.get("name")}
        for q in ql:
            rid = _B._repeat_reward(q.get("id"))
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
            party.__dict__.setdefault("_dropped_q", {})[(x.name, q["id"])] = _B.time.time()
            _B.Q.invalidate(x)
            _B.log(m.a, f"[可重复任务] {x.name} 放弃重接的 [{q.get('title')}]（{'包里已有' if has else '没有任务要'} {rname}）：{str(r)[:80]}")
            return True
    return False


def group_share_quest_items(m, party):
    """用户 2026-11-25「秃鹫肉队友拾取到有多的，分给未完成任务的队友 1 个」「以后类似的任务也是这个处理逻辑，例如蚌肉」：
    同一任务的收集目标，某人背包里比自己还要的多（自己目标已满、或任务已交 / 不在日志里），就交易给还差的人，
    给「对方还差的数」和「自己多出来的数」里小的那个。MCP trade_offer_item 的 count 会先把组拆开再放进交易窗口
    （cmangos-agentic SplitOffStack）；服务器还没部署拆组时 _actions._trade 看到窗口里数量不对会取消，
    这时退回「整组都是多余的才给」。双方都在队长 SHARE_R 码内、都没在战斗时才做，每 SHARE_EVERY 秒最多一次。"""
    if _B.time.time() - getattr(party, "_share_t", 0) < _B.SHARE_EVERY:
        return False
    party._share_t = _B.time.time()
    if any(x.st.get("combat") for x in party.members):
        return False
    short = {}                                      # 物品名 → [(还差几个, 成员)]
    want = {}                                       # (成员名, 物品名) → 自己还要留几个
    for x in party.members:
        for q in _B.Q.quest_log(x):
            for o in q.get("objectives_progress") or []:
                if o.get("type") != "collect" or not o.get("name"):
                    continue
                want[(x.name, o["name"])] = max(want.get((x.name, o["name"]), 0), int(o.get("need") or 0))
                gap = int(o.get("need") or 0) - int(o.get("have") or 0)
                if gap > 0 and q.get("status") == "incomplete":
                    short.setdefault(o["name"], []).append((gap, x))
    if not short:
        return False
    nosplit = getattr(party, "_share_nosplit", 0) > _B.time.time() \
        or not getattr(_B._actions, "SPLIT_TRADE", False)                # 拆组刚失败过 / 加载的 actions 还是旧版：只给整组多余的
    for x in party.members:
        if not x.pos or _B.dist(x.pos, m.pos) > _B.SHARE_R:
            continue
        stacks = [it for it in (x.bag_items().get("items") or []) if it.get("name") in short]
        for nm in sorted({it["name"] for it in stacks}):
            mine = [it for it in stacks if it["name"] == nm]
            have = sum(int(i.get("count") or 0) for i in mine)
            spare = have - want.get((x.name, nm), 0)
            if spare <= 0:
                continue
            cands = [(g, y) for g, y in short[nm] if y is not x and y.pos and _B.dist(y.pos, m.pos) <= _B.SHARE_R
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
                _B.log_every(m.a, f"share_split:{x.name}:{nm}", 1800,
                          f"[分任务物品] {x.name} 多 {spare} 个 {nm}，和自己要的在同一组，服务器还不能拆组，先不分")
                continue
            else:
                give = [(mine[0]["id"], n)]
            _B.log(m.a, f"[分任务物品] {x.name} 多出 {spare} 个 {nm}，交易 {n} 个给还差 {g} 个的 {y.name}")
            ok = _B._actions.trade(x, y, give)
            if not ok and isinstance(give[0], tuple):
                party._share_nosplit = _B.time.time() + 3600
            _B.log(m.a, f"[分任务物品] {x.name} → {y.name} {nm}×{n}：{'成功' if ok else '没成功'}")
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
                here, _ = _B._fp_nodes(fr)
                if here is not None:
                    party.fp_node[ent["name"]] = here
                _B._p786_note_dests(party, ent["name"], fr)   # P786
                _B.log(m.a, f"[飞行] 在任务 NPC {ent['name']} 身上顺手开了飞行点")
                party.save()
        got = []
        for q in (r.get("quests_available", []) if isinstance(r, dict) else []):
            if _B.Q.skip_quest(q, getattr(m, "level", None)):
                continue
            res = m.a.call("accept_quest", target=ent["id"], quest=q["id"])
            if not (isinstance(res, dict) and res.get("error")):
                party.givers[q["id"]] = ent["name"]
                party.__dict__.setdefault("_accepted_at", {})[q["id"]] = _B.time.time()   # 刚接的任务：补接时放宽距离
                got.append(q.get("title"))
        if got:
            _B.log(m.a, f"接任务 {got} ← {ent['name']}")
            try:
                import questplan as QP
                _B.Q.invalidate(m)
                QP.ensure(m, _B.Q.quest_log(m, fresh=True), _B.log)    # 接任务就看攻略
            except Exception as ex:   # noqa: BLE001 — plan must never block accepting
                _B.log(m.a, f"[攻略] 生成计划失败：{repr(ex)[:100]}")
        return got
    return fn


def turnin_fn(m, ent):
    n = _B.Q.try_turn_in(m, ent)
    _B.Q.invalidate(m)
    if n:
        m.equip_upgrades()                 # quest rewards land in the bags: wear them now
    return n


def turnin_accept_fn(party):
    acc = accept_fn(party)

    def fn(m, ent):
        n = turnin_fn(m, ent)
        acc(m, ent)                    # the ender usually offers the follow-up right away
        _B.Q.invalidate(m)
        return n
    return fn


def group_quest_plans(m, party):
    """接任务就看攻略：给日志里每个新任务生成计划（questplan，写 bot/quest_plans.json 并记日志），
    并按计划先做伴随任务。例：Bitter Rivals 的交付木桶平时不刷出，要先接 Distracting Jarven，
    在 Innkeeper Belm 买 Thunder Ale 交给 Jarven；交掉后马上回去交 Bitter Rivals（木桶只出现一会儿）。"""
    import questplan as QP
    logs = {x.name: _B.Q.quest_log(x) for x in party.members}
    for x in party.members:
        QP.ensure(x, logs[x.name], _B.log)
    if party.cleanup or any(x.st.get("combat") for x in party.members):
        return False
    done = _B.Q._done_map()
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
                state[f"fin:{cid}:{qid}"] = _B.time.time()
                for k in ("obj_skip", "_far_skip", "_obj_fail_n"):
                    party.__dict__.get(k, {}).pop(qid, None)
                end = (QP.PLANS.get(qid) or {}).get("ender") or {}
                party.__dict__.get("npc_fail", {}).pop(end.get("name"), None)
                _B.Q.OBJ_FAIL.pop(end.get("name"), None)
                party.save()
                _B.log(m.a, f"[攻略] 伴随任务 [{c['name']}] 已交，马上去交 [{(QP.PLANS.get(qid) or {}).get('title')}]")
                continue
            need = [x for x in holders if (c.get("repeatable") or cid not in done.get(x.name, set()))
                    and not any(q["id"] == cid for q in logs[x.name])]
            if not need or _B.time.time() - state.get(cid, 0) < 1800:
                continue
            pos = (giver["x"], giver["y"], giver["z"])
            if _B.dist(m.pos, pos) > _B.QITEM_TRIP_MAX:
                continue
            _mlv = (_B.Q.guide().get(qid) or {}).get("level")
            if _B.low_far(m, party, _mlv, pos) or _B.low_far(m, party, c.get("level") or (_B.Q.guide().get(cid) or {}).get("level"), pos):
                _B.log_every(m.a, f"lowcomp:{cid}", 1800,
                          f"[攻略] [{(QP.PLANS.get(qid) or {}).get('title')}]（{_mlv} 级）的伴随任务 [{c['name']}] 太低级，"
                          f"{round(_B.dist(m.pos, pos))} 码外，不专程去接，路过再做")
                continue
            if _p490_block(m, party, cid, c["name"], giver.get("name"), pos, "伴随任务"):   # P490
                state[cid] = _B.time.time()
                continue
            state[cid] = _B.time.time()
            names = {x.name for x in need}
            _B.log(m.a, f"[攻略] [{(QP.PLANS.get(qid) or {}).get('title')}] 要先做伴随任务 [{c['name']}]："
                     f"全队去 {giver.get('name')} 接（{'/'.join(names)}，{round(_B.dist(m.pos, pos))} 码）")

            def fn(mem, ent, cid=cid, names=names):
                if mem.name not in names or not ent:
                    return None
                mem.a.call("interact", target=ent["id"])
                res = mem.a.call("accept_quest", target=ent["id"], quest=cid)
                ok = not (isinstance(res, dict) and res.get("error"))
                _B.log(mem.a, f"接伴随任务 [{c['name']}] ← {ent['name']}：{'成功' if ok else str(res)[:120]}")
                if ok:
                    party.givers[cid] = ent["name"]
                    _B.Q.invalidate(mem)
                return ok
            party.at_npc(giver["name"], pos, fn, only=names)
            return True
    return False


def near_turnin(m, party):
    """有人的任务已完成、交付人（攻略/计划坐标）就在 NEAR_TURNIN 码内。
    15:07 B 已在 Ragnar 楼里、Beer Basted Boar Ribs 齐了，却先去买 Thunder Ale、开飞行点，炉石回了 Thelsamar。"""
    import questplan as QP
    for x in party.members:
        for q in _B.Q.quest_log(x):
            if q.get("status") != "complete":
                continue
            end = (_B.Q.guide().get(q["id"]) or {}).get("ender") or (QP.PLANS.get(q["id"]) or {}).get("ender") or {}
            if end.get("x") is not None and _B.dist(m.pos, (end["x"], end["y"])) <= _B.NEAR_TURNIN:
                return q
    return None


def group_accept(m, party, ents):
    if "no_accept" in (getattr(party, "_mig_flags", None) or ()):
        return False                                 # 转场清任务中：不接新任务
    givers = [e for e in ents if e.get("kind") == "npc" and e.get("quest_status") == "available"
              and _B.time.time() - party.done_givers.get(e["name"], 0) > 60]
    if not givers:
        return False
    g = min(givers, key=lambda e: e["distance"])
    # P501：02:44:36「全队去 Dockmaster Baren 接任务」路线穿 Redridge 湖框，02:45:40 全队 5 人同秒溺水。
    # 接任务发令前同样查路线（_route_hazard，同 P466），穿湖框 / 营地圈就不发令，同一个 NPC 30 分钟内不再选
    try:
        _hz501 = _B._route_hazard(m, g["pos"])
    except Exception:   # noqa: BLE001
        _hz501 = None
    if _hz501:
        party.done_givers[g["name"]] = _B.time.time() + 1740    # 判据 > 60 秒，+1740 = 30 分钟后才再选
        _B.log(m.a, f"[P501] 不去 {g['name']} 接任务：{_hz501}，30 分钟后再看")
        return False
    _B.log(m.a, f"全队去 {g['name']} 接任务")
    party.at_npc(g["name"], g["pos"], accept_fn(party))
    party.done_givers[g["name"]] = _B.time.time()
    return True


def _prereq_of():
    """攻略里当过别的任务前置的任务 id（The Defias Brotherhood 142 → 155 → 166 …：放了就断链）。"""
    G = _B.Q.guide()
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
    plv = _B.party_level(party)
    giveup = set(_B.Q.SKIP_QUESTS) | set(getattr(_B.RC.book(party), "SKIP_QUESTS", ()) or ())
    held = {x.name: {q.get("id") for q in _B.Q.quest_log(x)} for x in party.members}
    out = []
    for qid, g in _B.Q.guide().items():
        lv = g.get("level") or 0
        if not (plv + _B.PICKUP_LV[0] <= lv <= plv + _B.PICKUP_LV[1]) or qid in giveup or g.get("required_classes") \
                or _B.Q.skip_quest({"id": qid, "title": g.get("name")}):
            continue
        gv = g.get("giver") if isinstance(g.get("giver"), dict) else {}
        if gv.get("kind") != "npc" or gv.get("map") != m.map or gv.get("x") is None:
            continue
        pos = (gv["x"], gv["y"], gv.get("z") or m.pos[2])
        if _B.dist(m.pos, pos) > _B.PICKUP_R:
            continue
        dropped = party.__dict__.get("_dropped_q") or {}
        who = [x.name for x in party.members if qid not in held[x.name] and not _B.Q.has_done(x.name, qid)
               and (x.level or 0) >= (g.get("min_level") or 1) and _prereq_ok(x, qid)
               and not _B.Q.is_gray(lv, x.level or 0)
               and _B.time.time() - dropped.get((x.name, qid), 0) > _B.DROP_DROPPED_S    # 刚为腾日志放弃的不接回来
               and not (_B._repeat_reward(qid) and any(it.get("id") == _B._repeat_reward(qid)
                                                    for it in (x.bag_items().get("items") or [])))   # 可重复任务的奖励已在包里
               and _B.can_take(m, party, x, qid)]       # 日志满了要有可放弃的任务（接之前再放弃）
        _n815 = len(who)
        who = [n for n in who if not _B._p815_useless_for(m, party, next(x for x in party.members if x.name == n), qid)]
        if _n815 and not who:
            _B.log_every(m.a, f"p815:{qid}", 1800, f"[P815] 不接引路任务 [{g.get('name')}]：它指向的任务 {_B._p815_breadcrumb_target(qid)} 已接 / 已交或发任务 NPC 在 800 码内")
        if who:
            out.append((qid, g.get("name"), gv["name"], pos, who))
    out.sort(key=lambda t: (-len(t[4]), -((_B.Q.guide().get(t[0]) or {}).get("level") or 0), _B.dist(m.pos, t[3])))
    return out


def _prereq_ok(x, qid):
    """x 能不能接 qid：种族符合（攻略 required_races 位掩码），且前置任务（prereq）已经交了或没有前置。"""
    g = _B.Q.guide().get(qid) or {}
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
    return all(_B.Q.has_done(x.name, int(p)) for p in pres if str(p).lstrip("-").isdigit() and int(p) > 0)


def catch_up_quests(m, party):
    """低等级成员还没做、高等级成员已经交了的本区 CATCH_LV 级任务，且低等级成员现在就能接（等级、前置都够）。
    返回 [(qid, title, giver_name, giver_pos, [低等级人名])]，按任务等级、距离排。"""
    hi = max(x.level or 0 for x in party.members)
    lows = [x for x in party.members if (x.level or 0) <= hi - _B.CATCH_GAP]
    if not lows:
        return []
    highs = [x for x in party.members if x not in lows]
    zone = m.st.get("zone")
    held = {x.name: {q.get("id") for q in _B.Q.quest_log(x)} for x in lows}
    giveup = set(_B.Q.SKIP_QUESTS) | set(getattr(_B.RC.book(party), "SKIP_QUESTS", ()) or ())
    done_hi = set()
    for y in highs:
        done_hi |= {int(q) for q in _B.Q._done_map().get(y.name, set())}
    out = []
    for qid in done_hi:
        g = _B.Q.guide().get(qid) or {}
        lv = g.get("level") or 0
        if not (_B.CATCH_LV[0] <= lv <= _B.CATCH_LV[1]) or g.get("zone") != zone or qid in giveup \
                or g.get("required_classes") or _B.Q.skip_quest({"id": qid, "title": g.get("name")}):
            continue
        gv = g.get("giver") if isinstance(g.get("giver"), dict) else {}
        if gv.get("kind") != "npc" or gv.get("map") != m.map or gv.get("x") is None:
            continue
        who = [x.name for x in lows if qid not in held[x.name] and not _B.Q.has_done(x.name, qid)
               and (x.level or 0) >= (g.get("min_level") or 1) and _prereq_ok(x, qid)
               and not _B.Q.is_gray(lv, x.level or 0) and _B.log_room(x) > 0]   # 追平任务不为它放弃别的任务
        if who:
            out.append((qid, g.get("name"), gv["name"], (gv["x"], gv["y"], gv["z"]), who))
    out.sort(key=lambda t: ((_B.Q.guide().get(t[0]) or {}).get("level") or 99, _B.dist(m.pos, t[3])))
    return out


def group_catch_up(m, party):
    """用户 2026-11-21：高等级的人回头支援低等级的人。低等级成员缺的本区 10–13 级任务（高等级的已经交了），
    全队一起去发任务的 NPC 那里帮他接；接到后由 lagging_quests（只有队员有的任务优先）带全队一起做。"""
    if len(party.members) < 2 or _B.trip_locked(party):
        return False
    tries = party.__dict__.setdefault("_catch_try", {})
    nooffer = party.__dict__.setdefault("_fill_nooffer", {})
    for qid, title, giver, pos, who in catch_up_quests(m, party):
        who = [n for n in who if nooffer.get((qid, n), 0) < _B.FILL_GIVEUP]
        if not who or _B.time.time() - tries.get(qid, 0) < 900 or _B.dist(m.pos, pos) > _B.CATCH_RADIUS:
            continue
        if party.skip_focus.get(qid, 0) >= _B.time.time():
            continue
        if _p490_block(m, party, qid, title, giver, pos, "支援"):   # P490
            tries[qid] = _B.time.time()
            continue
        tries[qid] = _B.time.time()
        _B.log(m.a, f"[支援] {'/'.join(who)} 还没做 [{title}]（{(_B.Q.guide().get(qid) or {}).get('level')} 级，"
                 f"高等级队友已经交了），全队去 {giver} 帮他接（{round(_B.dist(m.pos, pos))} 码）")
        res = party.at_npc(giver, pos, accept_fn(party)) or {}
        party.done_givers[giver] = _B.time.time()
        for nm in who:
            if nm in res and title not in (res.get(nm) or []):
                nooffer[(qid, nm)] = nooffer.get((qid, nm), 0) + 1
                if nooffer[(qid, nm)] >= _B.FILL_GIVEUP:
                    _B.log(m.a, f"[支援] {nm} 在 {giver} 面前 {_B.FILL_GIVEUP} 次都接不到 [{title}]，不再为他回来接")
        return True
    return False


def _p490_block(m, party, qid, title, giver, pos, kind):
    """P490：补接 / 支援 / 伴随任务的「全队去 NPC」也要过 P488 的检查（怪营、热死亡点、路线穿营地圈、skip_focus）。
    不过就把任务放进 skip_focus 30 分钟、记 [P490] 行，返回 True。"""
    try:
        if party.skip_focus.get(qid, 0) >= _B.time.time():
            return True
        why = _B._turnin_camp_risk(m, party, pos)
        if not why and getattr(party, "_npc_skip", {}).get(giver, 0) > _B.time.time():
            why = f"{giver} 已记为走不到"
    except Exception:   # noqa: BLE001
        return False
    if not why:
        return False
    party.skip_focus[qid] = _B.time.time() + 1800
    _B.log_every(m.a, f"p490:{qid}", 600,
              f"[P490] 不去 {giver} {kind} [{title}]（{round(_B.dist(m.pos, pos))} 码）：{why}，30 分钟内不选")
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
    now = _B.time.time()
    if recent_only and not any(now - t < _B.FILL_RECENT_S for t in acc.values()):
        return False
    held = {}
    have = {}
    for mem in party.members:
        for q in _B.Q.quest_log(mem):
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
            _B.log_every(m.a, f"p816:{qid}", 1800, f"[P816] 不补接 [{title}]：{_r816}")
            continue
        missing = [x.name for x in party.members if x.name not in names and not _B.Q.has_done(x.name, qid)  # P39
                   and nooffer.get((qid, x.name), 0) < _B.FILL_GIVEUP   # P152：到了面前两次都没接到，不再补
                   and _prereq_ok(x, qid)       # 2026-11-21：前置任务没做的接不到（Westfall Stew 38 要先交 36）
                   and _B.can_take(m, party, x, qid)   # 2026-11-25：等级不够、日志满又放不掉的不算「缺」
                   and (x.st.get("life") or {}).get("state") in (None, "alive")]   # 死了 / 跑尸的等复活再补
        _s789 = _B._p789_stuck_names(party)     # P789：卡在山体里到不了 NPC 的人不为他补接（FILL_GIVEUP 只数到了面前的，永远不累计）
        if _s789 & set(missing):
            _B.log_every(m.a, "p789fill", 300, f"[P789] {'/'.join(sorted(_s789 & set(missing)))} 同一卡点卡住，不为他全队回 NPC 补接 [{title}]")
            missing = [n for n in missing if n not in _s789]
        if not missing or _B.time.time() - tries.get(qid, 0) < (180 if recent else 900):
            continue
        g = _B.Q.guide().get(qid) or {}
        if g.get("required_classes"):
            continue                              # class quest: others can't have it anyway
        gv = g.get("giver") if isinstance(g.get("giver"), dict) else {}
        giver = party.givers.get(qid) or (gv.get("name") if gv.get("kind") != "object" else None)
        if not giver:
            continue
        pos = next((e["pos"] for e in m.look(limit=80) if e["name"] == giver), None)
        if not pos:
            pts, _ = _B.world.find(m.map, giver, "npcs")
            pos = min(pts, key=lambda p: _B.dist(m.pos, p)) if pts else None
        if not pos or _B.dist(m.pos, pos) > (_B.FILL_RECENT_RADIUS if recent else _B.FILL_RADIUS):
            continue
        if _B._p720_far(m, party, pos, False):    # P720：换区去 Wetlands 途中，>300 码的补接点不专程去
            _B.log_every(m.a, f"p720f:{qid}", 600, f"[P720] 换区去 Wetlands 途中，{giver} 离队长 {round(_B.dist(m.pos, pos))} 码，不专程回去补接 [{title}]")
            continue
        # P490：00:41:46 补接 The Coastal Menace 走了 1138 码穿 Defias 营，00:44 两人死；补接不过 P488 的检查
        if _p490_block(m, party, qid, title, giver, pos, "补接"):
            tries[qid] = _B.time.time()
            continue
        try:     # P795：有队员正在战斗时补接不是紧急事，不发「全队回 X 补接」，等脱战（tries 不记，下一轮再判）
            _fight795 = [x.name for x in party.members if x.st.get("combat") and (x.st.get("life") or {}).get("state") in (None, "alive")]
            if _fight795:
                _B.log_every(m.a, "p795fill", 60, f"[P795] {'/'.join(_fight795)} 正在战斗，不发全队回 {giver} 补接 [{title}]，等脱战")
                continue
        except Exception as ex795:   # noqa: BLE001
            _B.log_every(m.a, "p795fillerr", 300, f"[P795] 补接战斗检查出错：{repr(ex795)[:80]}")
        tries[qid] = _B.time.time()
        _B.log(m.a, f"{'/'.join(missing)} 没有 [{title}]，全队回 {giver} 补接（{round(_B.dist(m.pos, pos))} 码）")
        for x in party.members:              # 日志满的人先腾一格
            if x.name in missing and _B.log_room(x) <= 0:
                _B.make_room(m, party, x, title)
        res = party.at_npc(giver, pos, accept_fn(party)) or {}
        party.done_givers[giver] = _B.time.time()
        # P152：到了 NPC 面前（res 里有这个人）却没接到这个任务 → 记一次；累计 FILL_GIVEUP 次就不再为这个人回来补
        # （The People's Militia 60 分钟补 5 次、Westfall Stew 2 次，a2/a5 每次只接到别的任务，整队白走 120–260 码）
        for nm in missing:
            if nm in res and title not in (res.get(nm) or []):
                nooffer[(qid, nm)] = nooffer.get((qid, nm), 0) + 1
                if nooffer[(qid, nm)] >= _B.FILL_GIVEUP:
                    _B.log(m.a, f"[补接] {nm} 在 {giver} 面前 {_B.FILL_GIVEUP} 次都接不到 [{title}]，不再为他回来补")
        return True
    return False


def turnin_ready(party, qid):
    """True when no teammate still has this quest incomplete (or we've waited long enough)."""
    waits = party.__dict__.setdefault("turnin_wait", {})
    pending = any(q["id"] == qid and q.get("status") == "incomplete"
                  for mem in party.members for q in _B.Q.quest_log(mem))
    if not pending:
        waits.pop(qid, None)
        return True
    first = waits.setdefault(qid, _B.time.time())
    if _B.time.time() - first > 600:          # give the team up to 10 min to help the teammate catch up
        return True
    return False


def defer_turn_in(m, party, q, pos):
    """完成的任务先不急着交：背包没满、附近还有能做的任务时，先把这一圈做完再一起回去交，
    省掉每完成一个就往返一趟。以下情况立即交：NPC 就在附近、背包快满、已攒够 TURNIN_BATCH 个、
    最早完成的任务已等了 TURNIN_WAIT、手上没有别的能做的任务。"""
    now = _B.time.time()
    since = party.__dict__.setdefault("_done_since", {})
    since.setdefault(q["id"], now)
    if _B.dist(m.pos, pos) <= _B.TURNIN_NEAR:
        return False
    if any(x.bag_items().get("slots_free", 16) <= 2 for x in party.members):
        return False
    done = {qq["id"] for x in party.members for qq in _B.Q.quest_log(x) if qq.get("status") == "complete"}
    for k in list(since):
        if k not in done:
            since.pop(k)                         # 已交掉的不再计时
    if len(done) >= _B.TURNIN_BATCH or now - min(since.values()) >= _B.TURNIN_WAIT:
        return False
    todo = [qq for x in party.members for qq in _B.Q.quest_log(x)
            if qq.get("status") == "incomplete" and qq.get("objectives_progress")
            and party.skip_focus.get(qq["id"], 0) < now and not quest_too_hard(party, qq["id"])]
    if not todo:
        return False
    _B.log_every(m.a, "turnin_defer", 600,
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
            _B.log(mem.a, f"[P388] {ent.get('name')} id {ent['id']} 失效，重新 look 得到 {e2['id']} 再试")
        elif not e2:
            _B.log(mem.a, f"[P388] {ent.get('name')} no such target 且 look 不到同名物体（可能已被开过 / 已消失）")
    _B.log(mem.a, f"[P388] use_object {ent.get('name')} → {str(r)[:160]}")
    return r


def group_turn_in(m, party):
    """If any member has a complete quest, take the group to its ender."""
    obj_ok = (_B.api_build(m.a) or 0) >= _B.OBJ_ENDER_BUILD
    if not getattr(party, "_p39b_cleared", False):
        # P39 第 2 条（一次性）：01:16 修前误判的「Kobold Miner 刷新点走不到」挡住了牧师的 Gold Dust Exchange（47）
        party._p39b_cleared = True
        hit = party.skip_focus.pop(47, None) is not None
        hit = party.bad_spots.pop((-9355, -675), None) is not None or hit
        if hit:
            _B.log(m.a, "清掉修前误判留下的 Gold Dust Exchange 跳过记录（P39 第 2 条），可以回去补这个任务")
            party.save()
    if obj_ok and not getattr(party, "_obj_cleared", False):
        # benilla #18 修好后（api ≥ 001891）：以前因"接口不支持"记下的物体终点跳过全部清掉，回去交
        party._obj_cleared = True
        if party.__dict__.get("obj_skip") or _B.Q.OBJ_FAIL:
            _B.log(m.a, f"服务器已支持物体终点交任务（api {_B.api_build(m.a)}），清掉 {len(party.__dict__.get('obj_skip') or {})} 个跳过记录")
            # P50：只清旧版服务器留下的 3 小时跳过；新版上失败记的 20 分钟 / 2 小时冷却保留（重启后也有效）
            party.obj_skip = {k: v for k, v in (party.__dict__.get("obj_skip") or {}).items()
                              if v <= _B.time.time() + 7200 + 60}
            _B.Q.OBJ_FAIL.clear()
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
            _B.log(m.a, f"[交任务] 湖框改按服务器路线判断，清掉 {len(_wq)} 个按直线误判「穿湖」的交任务跳过，重新判断")
    _tried_now = set()                           # 指令交任务：同一任务 5 个人都有，失败后别对下一个队员再跑一趟
    for mem, _ql in _turnin_order(m, party, forced_ids):
        for q in _ql:
            if q.get("status") != "complete":
                continue
            # 用户 2026-11-25「Murloc Poachers 交了还是 not rewardable」：服务器算任务进度把银行里的也算上（Linyeshthree
            # 背包 0 个 Murloc Fin、银行 18 个，日志显示 8/8），交的时候只从背包扣。背包里不够的先不去交，下次进城从银行取
            _short = _B._bag_short(mem, q)
            if _short:
                _B.log_every(m.a, f"bagshort:{mem.name}:{q.get('id')}", 1800,
                          f"[交任务] {mem.name} 的 [{q.get('title')}] 日志显示完成，但背包里 "
                          + "、".join(f"{nm} {h}/{nd}" for nm, h, nd in _short) + "（其余在银行），先不去交，下次进城从银行取")
                continue
            try:   # P521：同一人同一任务 not rewardable ≥2 次且背包收集数没变，不再发令（除非用户指令强制）
                _nr = (mem.__dict__.get("_notrew") or {}).get(q.get("id"))
                if _nr and _nr[0] >= 2 and q.get("id") not in forced_ids:
                    _cur = tuple(sorted((int(o["item"]), _B._bag_count(mem, int(o["item"]))) for o in (q.get("objectives_progress") or [])
                                        if o.get("type") == "collect" and o.get("item")))
                    if _cur == _nr[1]:
                        _B.log_every(m.a, f"notrew:{mem.name}:{q.get('id')}", 1800,
                                  f"[P521] {mem.name} 的 [{q.get('title')}] 已 {_nr[0]} 次 not rewardable 且收集数没变，不再专程去交")
                        continue
            except Exception as ex:   # noqa: BLE001
                _B.log_every(m.a, "p521err", 600, f"[P521] 判断出错：{repr(ex)[:100]}")
            forced = q.get("id") in forced_ids       # 用户指令要交的任务：跳过下面的「不专程去」类规则
            # 2026-11-25 第 3 条：日志快满、已完成没交的又多（log_pressure）时，「只给经验 / 低级 / 跨区 / 飞行预算」这类
            # 按价值的「不专程去」规则都不拦；怪营 / 热死亡点、步行太远、物体终点失败这些安全和可达性规则照旧
            relax = not forced and _B.log_pressure(mem, party) and not _B._p720_wet_trip(party)   # P720：换区途中不放开
            if relax:
                _B.log_every(m.a, f"logpress:{mem.name}", 1800,
                          f"[日志压力] {mem.name} 任务日志 {len(_B.Q.quest_log(mem))}/{_B.QUEST_LOG_MAX}、已完成没交 "
                          f"{sum(1 for x in _B.Q.quest_log(mem) if x.get('status') == 'complete')} 个：交任务不再按「不专程去」跳过")
            skip_ok = not forced and not relax       # 按价值的「不专程去」规则只在这时生效
            if forced and q.get("id") in _tried_now:
                continue
            if not turnin_ready(party, q["id"]):     # 等全队同任务的人都完成再交
                continue
            obj_skip = party.__dict__.setdefault("obj_skip", {})
            if obj_skip.get(q["id"], 0) > _B.time.time() and not forced:
                continue                              # object ender the API can't use (P12, persisted)
            if not obj_ok and _B.Q.is_object_ender(q["id"]):
                # P41：服务器 < OBJ_ENDER_BUILD 时物体终点一定交不了，出发前就跳过，不按 3 小时冷却再白跑一趟。
                # api 版本升上来后 obj_ok 变真，上面会清掉 obj_skip，这里也不再拦。
                _B.log_every(m.a, f"obj_wait_{q['id']}", 3600,
                          f"[{q['title']}] 终点是物体，服务器 api {_B.api_build(m.a)} < {_B.OBJ_ENDER_BUILD} 还交不了，先不去")
                continue
            name = _B.Q.ender_name(mem, q, party.givers)
            failed = party.__dict__.setdefault("npc_fail", {})
            if name and failed.get(name, 0) > _B.time.time() + 600 and name not in _B.Q.OBJ_FAIL:
                failed.pop(name, None)               # long ban came from an old false negative
            if name and _B.time.time() - failed.get(name, 0) < 600 and not forced:
                continue                              # this NPC was unreachable a moment ago
            pos = None
            for e in m.look(limit=80):
                if e["name"] == name:
                    pos = e["pos"]
            if not pos and name:
                pts, _ = _B.world.find(m.map, name, "npcs")
                pts = [p for p in pts if _B.dist(p, party.anchor) < _B.ZONE_RADIUS * 2]
                g = (_B.Q.guide().get(q["id"]) or {}).get("ender") or {}
                if not pts and g.get("x") is not None:
                    pts = [[g["x"], g["y"], g["z"]]]
                pos = pts[0] if pts else None
            if not pos:
                # 2026-11-25：数据库里的交任务 NPC 位置原来只给指令任务用；攻略里没有的任务（Thunderbrew Lager 117）
                # 世界记录又没见过这个 NPC（Grimbooze Thunderbrew），就一直「不知道在哪」挂着不交
                pos = quest_ender_pos(m.map, q["id"])
            if not pos:
                _B.log_every(m.a, f"noender:{q.get('id') or q['title']}", 1800,
                          f"[{q['title']}] 已完成，但不知道 {name} 在哪")      # 第 26 轮小问题：30 分钟一条
                continue
            # P720：用户指令去 Wetlands 途中（路线 399 起），离队长 >300 码的交任务点不专程去，免得换区时又走回头路
            if _B._p720_far(m, party, pos, forced):
                _B.log_every(m.a, f"p720t:{q['id']}", 600,
                          f"[P720] 换区去 Wetlands 途中，[{q['title']}] 的交任务点 {name} 离队长 {round(_B.dist(m.pos, pos))} 码，不专程去")
                continue
            # P514：撤退 / 取消行程后该 NPC 在 _npc_skip 里 30 分钟，用户指令交任务（forced）也不再下发同一 NPC 的行程
            try:
                _sk514 = getattr(party, "_npc_skip", {}).get(name, 0) if name else 0
                if _sk514 > _B.time.time():
                    _B.log_every(m.a, f"p514a:{q['id']}", 600,
                              f"[P514] {name} 刚因撤退 / 走不到被取消行程，[{q['title']}] 还有 "
                              f"{round((_sk514 - _B.time.time()) / 60)} 分钟不再去" + ("（用户指令也不例外）" if forced else ""))
                    continue
            except Exception as ex:   # noqa: BLE001
                _B.log_every(m.a, "p514a_err", 300, f"[P514] 判断出错：{repr(ex)[:80]}")
            if skip_ok and defer_turn_in(m, party, q, pos):
                continue
            _qlv = q.get("level") or (_B.Q.guide().get(q.get("id")) or {}).get("level")
            if skip_ok and _B.low_far(m, party, _qlv, pos):
                _B.log_every(m.a, f"lowturn:{q.get('id')}", 1800,
                          f"[{q['title']}]（{_qlv} 级）比队伍低 {_B.LOW_GAP} 级以上，交任务点 {round(_B.dist(m.pos, pos))} 码，"
                          f"不专程去，路过 {_B.LOW_PASSBY} 码内再交")
                continue
            # 用户 2026-11-22：只有低等级成员手上有的低级任务（追平任务），交任务点在 CATCH_TURNIN_FAR 外就不专程去。
            # 11-22 00:00–02:00 全队为 10 级的 A Warrior's Training / Westfall Stew 从西部荒野跑回暴风城，两小时几乎没经验
            try:
                _hi = max(x.level or 0 for x in party.members)
                _holders = [x for x in party.members if any(qq.get("id") == q["id"] for qq in _B.Q.quest_log(x))]
                if skip_ok and _qlv and _qlv <= _B.CATCH_LV[1] and _holders and all((x.level or 0) <= _hi - _B.CATCH_GAP for x in _holders) \
                        and _B.dist(m.pos, pos) > _B.CATCH_TURNIN_FAR:
                    _B.log_every(m.a, f"catchturn:{q.get('id')}", 1800,
                              f"[{q['title']}]（{_qlv} 级）只有 {'/'.join(x.name for x in _holders)} 要交，交任务点 "
                              f"{round(_B.dist(m.pos, pos))} 码，不专程去，路过 {_B.CATCH_TURNIN_FAR} 码内再交")
                    continue
            except Exception:   # noqa: BLE001
                pass
            far = party.__dict__.setdefault("_far_skip", {})
            # P268：「2 小时内不再考虑」的交任务点要先于 maybe_hearth 检查。原来 maybe_hearth（炉石 / 飞行）排在前面，
            # 22:17–22:25 Wiley the Black（Redridge，已判飞不过去、不步行去）每个 tick 仍被当飞行目的地，
            # 全队 Thor ↔ Dungar 来回飞，60 分钟经验 0–86
            hard = party.__dict__.setdefault("_far_hard", {})   # 安全 / 可达性原因记下的跳过：日志压力下也照旧
            try:                          # P559：guide_turnin 写的全队封印（走不到 2 人次），brain 选目标也读，同步进 far / hard
                _seal = _B.Q.turnin_sealed(q["id"])
                if _seal and not forced:
                    far[q["id"]] = max(far.get(q["id"], 0), _seal)
                    hard[q["id"]] = far[q["id"]]
                    _B.log_every(m.a, f"p559:{q['id']}", 600, f"[P559] [{q['title']}] 交任务点全队封印中，"
                                                          f"{round((_seal - _B.time.time()) / 60)} 分钟内不再去")
                    continue
            except Exception as ex:   # noqa: BLE001
                _B.log_every(m.a, "p559_err", 300, f"[P559] 读封印出错：{repr(ex)[:80]}")
            if far.get(q["id"], 0) > _B.time.time() and hard.get(q["id"], 0) > _B.time.time() and not forced and _B._hard_expired(party, q["id"]):
                _B.log_every(m.a, f"p824x:{q['id']}", 600, f"[P824] [{q['title']}] 队伍等级比记下「不再考虑」时涨了 3 级以上，重新评估")
            # P900（主 agent 13:59 热修，原记 P845/P846；supervisor 的 P844/P845/P846 是别的方案）：far_skip 不落盘（或比 hard 先到期）时，只剩 hard 记录，原来要求两者都有效，hard 就被绕过。
            # 11-30 13:46 far_skip 为空、A Watchful Eye 的 hard 还剩 53 分钟，日志压力又发了飞 Redridge 的行程
            if (not forced and hard.get(q["id"], 0) > _B.time.time()) and far.get(q["id"], 0) <= _B.time.time():
                far[q["id"]] = hard[q["id"]]
            if far.get(q["id"], 0) > _B.time.time() and (skip_ok or (not forced and hard.get(q["id"], 0) > _B.time.time())):
                if not skip_ok:   # P824：日志压力下仍被（跨重启保留的）hard 记录拦住，留一条日志供复查
                    _B.log_every(m.a, f"p824:{q['id']}", 900, f"[P824] [{q['title']}] 有「{round((far[q['id']] - _B.time.time()) / 60)} 分钟内不再考虑」的安全 / 可达性记录，日志压力也不去")
                continue                  # 指令交任务（forced）不看这里的跳过记录：下面的怪营 / 路线检查会按 forced 重新判断
            try:      # P758：P168 因「路线穿营地圈」放弃的任务，15 分钟内即使日志压力（skip_ok=False）也不再去
                if not forced and party.__dict__.get("_far_route", {}).get(q["id"], 0) > _B.time.time():
                    _B.log_every(m.a, f"p758h:{q['id']}", 300,
                              f"[P758] [{q['title']}] 刚因路线穿营地圈放弃，{round((party._far_route[q['id']] - _B.time.time()) / 60)} 分钟内不放开（日志压力也一样）")
                    continue
            except Exception as ex758:   # noqa: BLE001
                _B.log_every(m.a, "p758herr", 300, f"[P758] 读路线放弃记录出错：{repr(ex758)[:80]}")
            # P382：23:20–23:44 全队为 Captain's Footlocker / Stormpike's Delivery 等交任务点先飞 / 读炉石，到了才因
            # 「80 码内 16 只怪」或「离交任务点仍 4429 码」放弃，30 分钟飞 4 次 + 炉石 1 次、只打 1 场。
            # 目标点是怪营 / 热死亡点的，出发前（飞行、炉石之前）就放弃；炉石点离交任务点仍 >FAR_TURNIN 的，不读炉石。
            if _B.dist(m.pos, pos) > 100:
                # 2026-11-24：用户指令要交的任务（forced）不看 _far_skip，原来每个 tick 都重算一遍营地风险、写一次
                # party_A.json、打一条日志（13:07–13:42 共 500 多条）。结论缓存 10 分钟
                _cc = party.__dict__.setdefault("_camp_chk", {})
                _c = _cc.get(q["id"])
                if _c and _B.time.time() - _c[0] < 600 and len(_c) > 2 and _c[2] == forced:
                    _why0 = _c[1]
                else:
                    _why0 = _B._turnin_camp_risk(m, party, pos, forced)
                    _cc[q["id"]] = (_B.time.time(), _why0, forced)
                if _why0:
                    if far.get(q["id"], 0) <= _B.time.time() and not forced:
                        # P704：只因「路线穿圈」放弃的（终点没问题）只躲 15 分钟、日志压力下可放开（不写 hard）；终点原因照旧 2 小时
                        _route704 = _why0.startswith("路线穿过营地危险区") or _why0.startswith("路线穿过冻结圈")   # P839：冻结圈拦路同样只躲 15 分钟，不写 12 小时 hard
                        far[q["id"]] = _B.time.time() + (900 if _route704 else 2 * 3600 if "怪" in _why0 else _B.FAR_SKIP)
                        if _route704:      # P758：路线穿圈的 15 分钟记录日志压力下也不放开
                            party.__dict__.setdefault("_far_route", {})[q["id"]] = far[q["id"]]
                        if not _route704:
                            far[q["id"]] = _B.time.time() + _B._hard_ttl(party, q["id"])   # P824：怪营 / 不可达不会因时间变化，12 小时
                            hard[q["id"]] = far[q["id"]]
                        else:
                            _B.log_every(m.a, f"p704s:{q['id']}", 900, f"[P704] [{q['title']}] 仅路线穿圈，15 分钟后再试（原 2 小时）")
                        party.save()
                    _B.log_every(m.a, f"giveup0:{q['id']}", 600,
                              f"[P168/P382] 放弃去 {name} 交 [{q['title']}]（{round(_B.dist(m.pos, pos))} 码）：{_why0}（飞行 / 炉石之前判断）")
                    continue
            _hearth_ok = bool(forced or not party.home or _B.dist(party.home, pos) <= _B.FAR_TURNIN)
            # P382 第二部分：送信链（Messenger to Stormwind → Westfall 等）每一环都是跨区交任务、只给经验，
            # 00:00 前 60 分钟为它飞了 6 次、只打 2–3 场。60 分钟内已飞 ≥2 次时，跨区且没有物品奖励的交任务不再专程去，30 分钟后再看
            try:
                _ft = [t for t in party.__dict__.get("_fly_ts", []) if _B.time.time() - t < 3600]
                if skip_ok and len(_ft) >= 2 and _B.dist(m.pos, pos) > 800:
                    _gq0 = _B.Q.guide().get(q["id"]) or {}
                    if (not _gq0.get("reward_items") and not _gq0.get("reward_choices")) \
                            or (_gq0.get("xp_full") or 9999) < 500:     # 第 190 轮：送信类（经验 <500）有物品奖励也算
                        far[q["id"]] = _B.time.time() + 1800
                        party.save()
                        _B.log(m.a, f"[P382] 60 分钟内已飞 {len(_ft)} 次，[{q['title']}]（{name}，{round(_B.dist(m.pos, pos))} 码）"
                                 f"跨区只给经验，不专程去，30 分钟后再看")
                        continue
            except Exception as ex:   # noqa: BLE001
                _B.log_every(m.a, "p382_budget", 600, f"[P382] 飞行预算判断出错：{repr(ex)[:80]}")
            if skip_ok and _B.far_trip_blocked(m, party, pos, f"交 [{q['title']}]（{name}）"):
                far[q["id"]] = _B.time.time() + 1200          # 用户 2026-11-23：本区有事做时，跨区交任务 20 分钟后再看
                continue
            try:      # P786：长途交任务在飞行前就查终点步行末段：09:53 飞铁炉堡去 Menethil 交任务，落地后 10:05 才被 [高等级区] 拒绝（飞行 + 12 分钟白费）。
                # 步行起点取「全队开过点的飞行点里离终点最近的」（比现在更近才算），没有就取现在的位置，沿用后面那一处 _line_high(above=4)
                if _B.dist(m.pos, pos) > _B.FLY_FAR_WALK and _B._p786_hz_check(m, party, q, name, pos, far, forced):
                    continue
            except Exception as ex786:   # noqa: BLE001
                _B.log_every(m.a, "p786err", 300, f"[P786] 飞行前检查步行末段出错：{repr(ex786)[:80]}")
            # P484：[高等级区] 拒绝缓存要在 maybe_hearth（飞行 / 炉石）之前查。原来缓存检查在飞行之后，
            # 22:53 冷却到期后先飞 Thor（5011 码行程）、到了才被 [高等级区] 拒绝，20 分钟几乎没有战斗
            if forced and _B.time.time() - party.__dict__.get("_hi_reject", {}).get(q["id"], 0) < _B.HI_REJECT_TTL \
                    and party.__dict__.get("_hi_reject", {}).get(q["id"], 0) >= _B._HIREJ_EPOCH:
                continue
            if _B.maybe_hearth(m, party, pos, hearth_ok=_hearth_ok):
                return True
            if not forced and obj_ok and _B.Q.is_object_ender(q["id"]) and party.__dict__.get("_obj_fail_n", {}).get(q["id"]) \
                    and _B.dist(m.pos, pos) > 300:
                # P50 补充：物体终点失败过以后只顺路（300 码内）再试，不再把全队从 1400–1750 码外专程拉回去
                _B.log_every(m.a, f"objfar_{q['id']}", 1800,
                          f"[{q['title']}] 物体终点失败过，离它 {round(_B.dist(m.pos, pos))} 码，不专程去，路过 300 码内再试")
                continue
            if _B.dist(m.pos, pos) > _B.FAR_TURNIN and not forced:
                # P43：B 03:10 直线步行 4869 码去暴风城找 Furen Longbeard（要坐地铁），走进了 Searing Gorge。
                # 飞不过去、炉石也不顺路的超远交任务点不步行去，2 小时内不再考虑（写盘）。
                # 能坐地铁的跨城行程已经在上面 maybe_hearth → tram.maybe_tram 里走了；走到这里说明地铁也不合适 / 失败了
                far[q["id"]] = _B.time.time() + _B._hard_ttl(party, q["id"])   # P824：飞不过去这个事实不随时间变，12 小时
                hard[q["id"]] = far[q["id"]]
                party.save()
                _B.log(m.a, f"[{q['title']}] 的交任务点 {name} 在 {round(_B.dist(m.pos, pos))} 码外，飞不过去，"
                         f"不步行去（12 小时内不再考虑，[P824] 或队伍升 3 级）")
                _B.Q._turnin_issue(m, q, {"name": name, "x": pos[0], "y": pos[1]}, False,
                                [f"交任务点太远（{round(_B.dist(m.pos, pos))} 码），不步行去"])
                continue
            gq = _B.Q.guide().get(q["id"]) or {}
            ez = (gq.get("ender") or {}).get("zone_guess")
            if skip_ok and ez and m.st.get("zone") and ez != m.st.get("zone") and _B.dist(m.pos, pos) > _B.CROSS_ZONE_TURNIN \
                    and not gq.get("reward_items") and not gq.get("reward_choices"):
                # P57 第 2 条：A 12:26 为送信任务 Continue to Stormwind（只有经验）从 Westfall 步行 2048 码去暴风城，
                # 卡了 15 分钟、10 分钟后又去。交任务点在别的区域、奖励没有物品、又飞不过去（上面 maybe_hearth
                # 已试过飞行）时不专程去，2 小时内不再考虑，等路过或能飞再交
                far[q["id"]] = _B.time.time() + _B.FAR_SKIP
                party.save()
                _B.log(m.a, f"[{q['title']}] 的交任务点 {name} 在 {ez}（{round(_B.dist(m.pos, pos))} 码，"
                         f"队伍在 {m.st.get('zone')}），只给经验又飞不过去，不专程去（2 小时内不再考虑）")
                continue
            d_start = _B.dist(m.pos, pos)
            # P168(a)：08:33 全队去 Rolf's corpse（Murloc 村中央，约 17 只 9–10 级怪）交只给 ~210 经验的任务，3 分钟 8 死 5 团灭。
            # 出发前看目标点：80 码内敌对怪 ≥8 只（DB 刷新点）、或点旁 130 码内有热死亡点，就放弃该交任务行程；
            # 物体终点 + 只给经验 + 任务等级比队伍低 3 级以上，也不专程去（路过 300 码内再交）
            if d_start > 100:
                _why = _B._turnin_camp_risk(m, party, pos, forced)   # 用户指令也要看：11-22 指令交 Rolf's corpse 时没查怪群
                if skip_ok and not _why and obj_ok and _B.Q.is_object_ender(q["id"]) and not gq.get("reward_items") \
                        and not gq.get("reward_choices") and _qlv and _qlv <= _B.party_level(party) - 3 \
                        and d_start > _B.LOW_PASSBY:
                    _why = f"物体终点、只给经验、{_qlv} 级比队伍（{_B.party_level(party)}）低 3 级以上，不专程去"
                if _why:
                    # P839：冻结圈（freeze_zones.json）拦路也是临时的，原来带「（怪营）」被当 hard 记 12 小时，圈 08:00 到期后记录仍到 15:18；改按 15 分钟、不写 hard
                    _route704 = _why.startswith("路线穿过营地危险区") or _why.startswith("路线穿过冻结圈")   # P704：只因路线穿圈，15 分钟、不写 hard
                    far[q["id"]] = _B.time.time() + (900 if _route704 else 2 * 3600 if "怪" in _why else _B.FAR_SKIP)
                    if _route704:          # P758：路线穿圈的 15 分钟记录日志压力下也不放开
                        party.__dict__.setdefault("_far_route", {})[q["id"]] = far[q["id"]]
                    if ("怪" in _why or "死亡" in _why) and not _route704:
                        far[q["id"]] = _B.time.time() + _B._hard_ttl(party, q["id"])   # P824：12 小时
                        hard[q["id"]] = far[q["id"]]
                    party.save()
                    _B.log_every(m.a, f"giveup1:{q['id']}", 30,
                              f"[P168] 放弃去 {name} 交 [{q['title']}]（{round(d_start)} 码）：{_why}")
                    continue
            # P18 / P31：单程 >500 码先等队员到 30 码内再出发（最多等 60 秒）。原来只对没有治疗的 ≤2 人小队，
            # A 队（3 人有牧师）长途交任务时拉开几百码，潜行者落单连死 3 次，所以对所有小队生效
            if _B.dist(m.pos, pos) > 500:
                apart = [f for f in party.followers if f.st.get("pos")
                         and _B.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 30]
                ws = party.__dict__.setdefault("_turnin_wait", {})
                if apart:
                    ws.setdefault(q["id"], _B.time.time())
                    if _B.time.time() - ws[q["id"]] < 60:
                        if _B.time.time() - getattr(party, "_turnin_wait_log", 0) > 30:
                            party._turnin_wait_log = _B.time.time()
                            _B.log(m.a, f"长途交 [{q['title']}]（{round(_B.dist(m.pos, pos))} 码），先等队员到身边再出发")
                        _B.time.sleep(2)
                        return True
                ws.pop(q["id"], None)
            # P239：奖励是固定的多件物品（Westfall Stew 给 4 件）时，服务器要求空格 ≥ 件数，bot 原来只看 slots_free ≤ 0
            try:
                _need = len(gq.get("reward_items") or []) + (1 if gq.get("reward_choices") else 0)
                if _need > 1:
                    for mem in party.members:
                        if any(qq.get("id") == q["id"] for qq in _B.Q.quest_log(mem)):
                            _B._make_room_for_reward(mem, _need)
            except Exception as ex:   # noqa: BLE001
                _B.log_every(m.a, "p239", 300, f"[P239] 为奖励腾格子出错：{repr(ex)[:80]}")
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
                        far[q["id"]] = _B.time.time() + _B._hard_ttl(party, q["id"])   # P824：12 小时
                        hard[q["id"]] = far[q["id"]]
                        party.save()
                        _B.log_every(m.a, f"hizone_npc:{q['id']}", 1800,
                                  f"[高等级区] {name} 在 {_alv} 级区域（队伍最低 {_plv} 级），不专程去交 [{q['title']}]，2 小时内不再考虑")
                        continue
                except Exception:   # noqa: BLE001
                    pass
                # P482：forced（用户指令）不看 _far_skip，原来 [高等级区] 拒绝后每个 tick 都重算、同一秒打 6 行
                # （run.log 22:43–22:46 共 1000+ 行）。拒绝结论按任务缓存 10 分钟，期间直接跳过，日志每任务 10 分钟一条
                _hr = party.__dict__.setdefault("_hi_reject", {})
                # 判断规则改了（热更新）以后，之前的拒绝结论作废重判（_HIREJ_EPOCH 每次加载模块重置）
                if _B.time.time() - _hr.get(q["id"], 0) < _B.HI_REJECT_TTL and _hr.get(q["id"], 0) >= _B._HIREJ_EPOCH:
                    continue
                _hi = _B._line_high(m, party, m.pos, pos, above=4)
                if _hi:
                    _hr[q["id"]] = _B.time.time()
                    far[q["id"]] = _B.time.time() + _B._hard_ttl(party, q["id"])   # P824：12 小时
                    hard[q["id"]] = far[q["id"]]   # P787：路线危险是安全原因，日志压力（skip_ok=False）下也不放开
                    party.save()
                    _B.log_every(m.a, f"hireject:{q['id']}", 600,
                              f"[高等级区] 去 {name} 交 [{q['title']}] 的路线经过 {[round(v) for v in _hi[0][:2]]}"
                              f"（{_hi[1]}），不走这趟，2 小时内不再考虑" + ("（用户指令也不例外，2 小时后再判）" if forced else ""))
                    continue
            _B.log(m.a, f"全队去 {name} 交 [{q['title']}]（{round(_B.dist(m.pos, pos))} 码，{_B.eta_txt(_B.dist(m.pos, pos))}）"
                     + ("（用户指令）" if forced else ""))
            if forced:
                order_turnin_try(m, q["id"])
                _tried_now.add(q["id"])
            res = party.at_npc(name, pos, turnin_accept_fn(party))
            # P514：at_npc 因撤退取消 / NPC 在 30 分钟黑名单里返回 {}，原来继续走下面的 guide_turnin（[攻略] 交不了，查攻略），
            # 它自己 goto 攻略坐标，13:29:14 撤退后 33 秒又「全队去 Captain Grayson 交」。黑名单中的 NPC 不再往下走
            try:
                if not any(res.values()) and name and getattr(party, "_npc_skip", {}).get(name, 0) > _B.time.time():
                    far[q["id"]] = max(far.get(q["id"], 0), party._npc_skip[name])
                    hard[q["id"]] = far[q["id"]]
                    party.save()
                    _B.log_every(m.a, f"p514b:{q['id']}", 300,
                              f"[P514] 去 {name} 交 [{q['title']}] 被取消 / {name} 在黑名单，不转 [攻略] 重试，"
                              f"{round((party._npc_skip[name] - _B.time.time()) / 60)} 分钟内不再去")
                    continue
            except Exception as ex:   # noqa: BLE001
                _B.log_every(m.a, "p514b_err", 300, f"[P514] 判断出错：{repr(ex)[:80]}")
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
                             and e.get("reaction") == "hostile" and e.get("pos") and (e.get("level") or 0) >= (_B._min_lvl(party) or 1) - 6
                             and _B.dist(pos, (e["pos"]["x"], e["pos"]["y"]) if isinstance(e["pos"], dict) else tuple(e["pos"][:2])) <= 60]
                    if len(_live) >= 5:
                        party.__dict__.setdefault("_hi_reject", {})[q["id"]] = _B.time.time()
                        _B.log(m.a, f"[P485] 交完 [{q['title']}] 后终点 60 码内还有 {len(_live)} 只敌对怪"
                                 f"（{_live[0].get('name')} 等），不逗留，全队往外撤 150 码")
                        _B._retreat_from(m, party, (pos[0], pos[1]), f"[{q['title']}] 终点是怪营（{len(_live)} 只）", d=150)
                except Exception as ex:   # noqa: BLE001
                    _B.log_every(m.a, "p485", 300, f"[P485] 终点怪数判断出错：{repr(ex)[:80]}")
                return True
            # turn-in failed → consult the guide and try what it says (exact spot / object / direct)
            # 用户 2026-11-22 观察到：13:02–13:06 法师交 Westfall Stew 一直报「no bag space for the reward item」，
            # 队伍每 30 秒在 Salma 旁重交一次。交不了的人背包没空格时先清包（force_sell），这个任务 10 分钟内不再试
            _full = [mem for mem in party.members if mem.bag_items().get("slots_free", 16) <= 0
                     or _B.time.time() - getattr(mem, "_turnin_nospace", 0) < 60]
            # 用户 2026-11-23：先就地丢低价值垃圾腾格子，下一轮直接重交；丢不出来才去清包
            if _full and sum((_B.field_drop_junk(mem, why=f"[{q['title']}] 奖励放不下") or _B.free_reward_slot(mem)) for mem in _full) > 0:
                for mem in _full:
                    mem._turnin_nospace = 0
                return True
            if _full:
                party.force_sell = True
                party.cleanup = True
                far[q["id"]] = _B.time.time() + 600
                # P509：far 只在 skip_ok 时生效，日志压力 / 专心做任务下被绕过，08:37–09:15 全队每 30 秒回 Verner Osgood
                # 重交 Underbelly Scales 60 多次。背包满放不下奖励记成 hard，10 分钟内一律不再去
                hard[q["id"]] = far[q["id"]]
                party.save()
                _B.log(m.a, f"[{q['title']}] 交不了：{'、'.join(x.name for x in _full)} 背包满了放不下奖励，先清包，10 分钟后再交")
                return True
            fixed = False
            for mem in party.members:
                if _B.Q.turnin_sealed(q["id"]):           # P559：前一个人试完刚封印，后面的人不再各试一遍
                    break
                try:                                   # P210：读任务日志超时（TimeoutError）当作状态未知，下个 tick 再查
                    _done = any(x["id"] == q["id"] and x.get("status") == "complete" for x in _B.Q.quest_log(mem, fresh=True))
                except Exception as ex:   # noqa: BLE001
                    _B.log_every(mem.a, "p210ql", 300, f"[P210] 读任务日志出错（{repr(ex)[:60]}），下个 tick 再查")
                    continue
                if _done:
                    try:
                        n, _ = _B.Q.guide_turnin(mem, q)
                    except Exception as ex:   # noqa: BLE001
                        _B.log(mem.a, "guide turn-in error:", repr(ex)[:100])
                        n = 0
                    fixed = fixed or bool(n)
            if fixed:
                party.route_done.add(q["id"])
                party.save()
                party.cleanup = True
                return True
            if not obj_ok and (name in _B.Q.OBJ_FAIL or _B.Q.is_object_ender(q["id"])):   # 旧版服务器：物体终点交不了
                party.npc_fail[name] = _B.time.time() + 3 * 3600
                obj_skip[q["id"]] = _B.time.time() + 3 * 3600         # keyed by quest, survives reloads
                party.save()
                _B.log(m.a, f"{name} 是物体交任务点，接口不支持，3 小时内不再去（先做别的任务）")
                continue
            if obj_ok and _B.Q.is_object_ender(q["id"]):
                # P50：原来写 npc_fail[name] = 现在+20 分钟，但上面「长封禁来自旧误判」那一段（> 现在+600 秒）
                # 下一轮就把它清掉了，09:05 失败后 2 秒又去、42 秒内试了 4 次。改记进写盘的 obj_skip（按任务），
                # 同一物体终点连续 3 次失败停 2 小时
                nfail = party.__dict__.setdefault("_obj_fail_n", {})
                nfail[q["id"]] = nfail.get(q["id"], 0) + 1
                dur = 6 * 3600 if nfail[q["id"]] >= 3 else 1200     # P50 补充：连续 3 次失败停 6 小时
                obj_skip[q["id"]] = _B.time.time() + dur
                party.save()
                _B.log(m.a, f"在物体 {name} 交 [{q['title']}] 失败（第 {nfail[q['id']]} 次），{dur // 60} 分钟后再试")
                if nfail[q["id"]] >= 3:
                    _B.Q._turnin_issue(m, q, {"name": name, "x": pos[0], "y": pos[1]}, False,
                                    [f"物体终点连续 {nfail[q['id']]} 次到了旁边也交不了，停 6 小时"])
                continue
            if failed.get(name, 0) <= _B.time.time():    # don't shorten an existing longer ban
                party.npc_fail[name] = _B.time.time()    # NPC not reachable/visible: back off
            if d_start > _B.CROSS_ZONE_TURNIN:
                # P57 第 1 条：长途（>1500 码）没走到 / 没找到交任务的 NPC，按 far_skip 停 2 小时（同 P43），
                # 不再 10 分钟后把全队又拉一遍（12:58 A 又从 Elwynn 出发去 Osric Strang）
                far[q["id"]] = _B.time.time() + _B.FAR_SKIP
                party.save()
                _B.log(m.a, f"找不到 {name}（出发时 {round(d_start)} 码），[{q['title']}] 2 小时内不再专程去")
                _B.Q._turnin_issue(m, q, {"name": name, "x": pos[0], "y": pos[1]}, False,
                                [f"长途 {round(d_start)} 码没走到交任务点，停 2 小时"])
                continue
            _B.log(m.a, f"找不到 {name}，10 分钟内不再去这个 NPC")
    if forced_ids:
        # 2026-11-25：指令「西部荒野交 117 / 138 / 103」生效 97 分钟没有任何一次出发，日志里也看不出卡在哪。
        # 指令交任务这一轮什么都没做时，记一行每个任务的状态（10 分钟一条）
        try:
            _why = []
            for _qid in sorted(forced_ids):
                _hold = [x.name for x in party.members for qq in _B.Q.quest_log(x) if qq.get("id") == _qid]
                _done = [x.name for x in party.members for qq in _B.Q.quest_log(x) if qq.get("id") == _qid and qq.get("status") == "complete"]
                _ep = quest_ender_pos(m.map, _qid)
                _why.append(f"{_qid}：有 {len(_hold)} 人/完成 {len(_done)} 人、等齐={turnin_ready(party, _qid)}、"
                            f"交任务点={'有' if _ep else '数据库没有'}"
                            f"{'、' + str(round(_B.dist(m.pos, _ep))) + ' 码' if _ep else ''}"
                            f"、物体跳过={round(max(0, (party.__dict__.get('obj_skip') or {}).get(_qid, 0) - _B.time.time()) / 60)} 分"
                            # P513：没有失败记录时 get 返回 0，now − 0 被打成 1795583204 秒前；没记录就写「无」
                            f"、NPC 失败={_B._npcf_txt(party, _B.Q.ender_name(m, {'id': _qid, 'objectives': ''}, party.givers))}")
            _B.log_every(m.a, "order_turnin_idle", 600, "[指令] 交任务这一轮没有动作：" + "；".join(_why))
        except Exception as ex:   # noqa: BLE001
            _B.log_every(m.a, "order_turnin_idle_err", 600, f"[指令] 交任务诊断出错：{repr(ex)[:100]}")
    return False


def _quest_remaining(party, qid):
    """P153：持有这个任务（incomplete）的人里，剩余目标数（need-have 合计）最少的那个的剩余数；没人持有返回 None。"""
    best = None
    for mem in party.members:
        for q in _B.Q.quest_log(mem):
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
        g = _B.Q.guide().get(qid) or {}
        for o in g.get("objectives") or []:
            srcs = o.get("sources") or []
            if not srcs or any(s.get("kind") != "object_loot" for s in srcs):
                continue
            pts = []
            for s in srcs:
                pts += _B.db_object_spawns(m.map, s.get("name")) if s.get("name") else []
            if pts and all(p[2] <= 50 for p in pts) and sum(1 for p in pts if _B.T.in_wet_nogo(m.map, p)) >= 0.8 * len(pts):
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
        db = sqlite3.connect(f"file:{_B.Q._DB_FILE}?mode=ro", uri=True)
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
            db = sqlite3.connect(f"file:{_B.Q._DB_FILE}?mode=ro", uri=True)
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
    now = _B.time.time()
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
        if not _B._collect_db_spawns(m, party, q, k[1]):
            _B.log_every(m.a, f"starve_nodb:{q}:{k[1]}", 1800,
                      f"[来源没去处] 物品 {k[1]}（任务 {q}）{round((now - t0) / 60)} 分钟 0 趟，DB 里也没有上限内的来源")
            continue
        seen[(q, k)] = now
        party._src_lock_v = (q, k, now + _B.SRC_LOCK_S)
        party._src_arr = None
        _B.log(m.a, f"[锁定来源] {k[1]}（任务 {q}）{round((now - t0) / 60)} 分钟一趟都没去，"
                 f"接下来 {_B.SRC_LOCK_S // 60} 分钟只刷它")
        return True
    return False


def _order_zone_ok(step):
    """用户 2026-11-27「把卖鱼的任务做完」：指令步骤带 "zone_ok": [[x, y, r], ...] 时，执行这一步期间
    这些圈不算营地危险区，也不算湖框（湖框只放行 z ≥ T.WET_OK_MIN_Z 的岸边 / 浅水）。每次读指令续期 180 秒。"""
    try:
        until = _B.time.time() + 180
        for z in step.get("zone_ok") or []:
            x, y, r = float(z[0]), float(z[1]), float(z[2])
            _B._CAMP_OK[(x, y)] = (r, until)
            _B.T.WET_OK[(0, x, y)] = (r, until)
    except Exception:   # noqa: BLE001
        pass


def _quest_items(m):
    names = set()
    for q in _B.Q.quest_log(m):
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
        bank = _B._crafting().bank_mem(mem)
    except Exception:   # noqa: BLE001
        return []
    out = []
    for q in _B.Q.quest_log(mem):
        for o in q.get("objectives_progress") or []:
            iid = int(o.get("item") or 0)
            if o.get("type") == "collect" and iid and iid in bank and _B._bag_count(mem, iid) < int(o.get("need") or 0) \
                    and iid not in out:
                out.append(iid)
    return out


def _bank_unskip(mem):
    """quest_skips.json 里标了 bank_unskip 的任务：背包里的收集物品够了就删掉跳过记录（用户 2026-11-25 Murloc Poachers）。"""
    try:
        d = _B._load_skips()
        changed = False
        for q in _B.Q.quest_log(mem):
            v = d.get(q.get("id"))
            if v and v.get("bank_unskip") and q.get("status") == "complete" and not _B._bag_short(mem, q):
                d.pop(q["id"])
                _B.Q.SKIP_QUESTS.discard(q["id"])
                changed = True
                _B.log(mem.a, f"[任务跳过] {mem.name} 背包里 [{q.get('title')}] 的物品够了，恢复这个任务")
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
                        _B.Q.SKIP_QUESTS.discard(q["id"])
                        changed = True
                        _B.log(mem.a, f"[任务跳过] [{q.get('title')}] 进度 {v.get('progress')}% → {pct}%，有进展，恢复这个任务")
        if changed:
            _save_skips(d)
    except Exception as ex:   # noqa: BLE001
        _B.log_every(mem.a, "bankunskip_err", 1800, f"[任务跳过] 恢复出错：{repr(ex)[:80]}")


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
            _B.log(m.a, f"[天赋] {step.get('talent')} {want} 级点不上：{str(r['error'])[:80]}")
            continue
        rank[tid] = rank[tid] + 1
        free -= 1
        spent += 1
        _B.log(m.a, f"[天赋] {step.get('tree')} · {step.get('talent')} → {rank[tid]} 级（{build.get('build', '')}）")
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
    giveup = set(_B.Q.SKIP_QUESTS) | set(getattr(_B.RC.book(party), "SKIP_QUESTS", ()) or ())   # P372：已放弃的任务不再专程买物
    for x in party.members:
        for q in _B.Q.quest_log(x):
            if q.get("status") != "incomplete" or q.get("id") in giveup:
                continue
            for o in q.get("objectives_progress") or []:
                iid = o.get("item")
                if o.get("done") or o.get("type") != "collect" or not _B.Q.vendor_only(iid):
                    continue
                if _B.time.time() - tried.get(iid, 0) < _B.QITEM_TRIP_CD:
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
        _max = _B.QITEM_TRIP_LAST if w.get("last") else _B.QITEM_TRIP_MAX
        vs = [v for v in quest_item_vendors(m.map, iid)
              if _B.dist(m.pos, v[1]) <= _max and bad.get(v[0], 0) < _B.time.time()]
        if vs:
            # 买完还要去交任务：优先选离交任务 NPC 近的商人（Rhapsody Malt → Kharanos 的 Innkeeper Belm）
            end = quest_ender_pos(m.map, w["quest"])
            v = min(vs, key=lambda v: _B.dist(m.pos, v[1]) + (_B.dist(v[1], end) if end else 0))
            if best is None or _B.dist(m.pos, v[1]) < _B.dist(m.pos, best[2][1]):
                best = (iid, w, v)
        else:
            tried[iid] = _B.time.time()
            _B.log_every(m.a, f"qitem:{iid}", 3600, f"{w['name']} 只能从商人买，但 {_B.QITEM_TRIP_MAX} 码内没有卖家")
    if not best:
        return False
    iid, w, (name, pos) = best
    tried[iid] = _B.time.time()
    who = w["need"]
    _B.log(m.a, f"{w['name']} 只能从商人买：全队去 {name} 买（{'/'.join(who)}，"
             f"{round(_B.dist(m.pos, pos))} 码，{_B.eta_txt(_B.dist(m.pos, pos))}）")

    def fn(mem, ent):
        n = who.get(mem.name)
        if not n or not ent:
            return None
        goods = mem.a.call("list_goods", target=ent["id"])
        items = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
        g = next((g for g in items if g.get("id") == iid), None)
        if not g:
            _B.log(mem.a, f"{ent.get('name')} 没在卖 {w['name']}")
            return 0
        price = (g.get("price") or 0) * n
        if mem.bag_items().get("money", 0) < price:
            _B.log(mem.a, f"买 {w['name']}×{n} 要 {price} 铜，钱不够")
            return 0
        r = mem.a.call("buy", target=ent["id"], item=iid, count=n)
        ok = not (isinstance(r, dict) and r.get("error"))
        _B.log(mem.a, f"买任务物品 {w['name']}×{n}（{price} 铜）：{'成功' if ok else str(r)[:100]}")
        return n if ok else 0
    res = party.at_npc(name, pos, fn, only=set(who)) or {}
    if not any(res.values()):
        near = min((_B.dist(x.pos, pos) for x in party.members if x.name in who), default=999)
        if near < 50 and not res:
            # P63：差不到 50 码没走到（多半在建筑外面），10 分钟后再试，不记 2 小时
            bad[name] = _B.time.time() + 600
            tried[iid] = _B.time.time() - _B.QITEM_TRIP_CD + 600
            _B.log(m.a, f"没走进 {name}（还差 {round(near)} 码），10 分钟后再来买 {w['name']}")
            return True
        bad[name] = _B.time.time() + 7200
        tried[iid] = _B.time.time() + 3600                         # 这一项 90 分钟内不再专程（别家多半更远）
        _B.log(m.a, f"在 {name} 没买到 {w['name']}，2 小时内不再找这家，90 分钟内不再专程买")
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
        for q in _B.Q.quest_log(mem):
            if q.get("status") == "incomplete" and (q.get("level") or 99) <= low + 2 \
                    and party.skip_focus.get(q["id"], 0) < _B.time.time():
                return True
    return False


def _quest_too_far_abs(m, qid):
    """P213：交任务 NPC 在同一张地图上、离队伍 >FOCUS_ABS_MAX 码。查不到位置返回 False。"""
    try:
        ep = quest_ender_pos(m.map, qid)
        return bool(ep) and _B.dist(m.pos, ep) > _B.FOCUS_ABS_MAX
    except Exception:   # noqa: BLE001
        return False


def _p551_lag_skip(party, m, qid):
    """P551：「先帮队友补落后的任务」的额外过滤。返回原因字符串（不补）或 None。
    (a) 只有 1 人落后、剩余目标 ≤NEAR_DONE_LEFT，且目标点不在 NEAR_DONE_R 内：不当全队目标，路过再补；
    (b) 交任务 NPC 离队伍 >FOCUS_FAR 码，且目标点也查不到或在 FOCUS_FAR 外：不专程去（Wolves at Our Heels 的 Lars 3000+ 码）。"""
    try:
        inc = [1 for mem in party.members for q in _B.Q.quest_log(mem)
               if q.get("id") == qid and q.get("status") == "incomplete" and q.get("objectives_progress")]
        nd = _quest_near_dist(m, qid)
        rem = _quest_remaining(party, qid)
        if len(inc) == 1 and rem is not None and rem <= _B.NEAR_DONE_LEFT and not (nd is not None and nd <= _B.NEAR_DONE_R):
            return f"只有 1 人落后且只差 {rem} 个目标"
        ep = quest_ender_pos(m.map, qid)
        if ep and _B.dist(m.pos, ep) > _B.FOCUS_FAR and (nd is None or nd > _B.FOCUS_FAR):
            return f"交任务 NPC 在 {round(_B.dist(m.pos, ep))} 码外且目标点不在 {_B.FOCUS_FAR} 码内"
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p551err", 600, f"[P551] 落后任务过滤出错：{repr(ex)[:100]}")
    return None


def _quest_near_dist(m, qid):
    """任务目标怪（攻略 objectives 的 target 和 kill_loot 来源）离 m 最近的数据库刷新点距离；查不到返回 None。"""
    g = _B.Q.guide().get(qid) or {}
    best = None
    for o in g.get("objectives") or []:
        names = [o.get("target")] + [s.get("name") for s in (o.get("sources") or []) if s.get("kind") == "kill_loot"]
        for n in names:
            if not n:
                continue
            for p in _B.db_spawns(m.map, n):
                d = _B.dist(m.pos, p)
                if best is None or d < best:
                    best = d
        # 用户 2026-11-23：物体来源（箱子、淤泥）也算距离。原来只算怪，Humble Beginnings（Alexston's Chest 2358 码外）
        # 查不到距离，「目标太远不当目标」拦不住，全队从赤脊山飞去西部荒野
        for s in (o.get("sources") or []):
            if s.get("kind") == "object_loot" and s.get("name"):
                for p in _B.db_object_spawns(m.map, s["name"]):
                    d = _B.dist(m.pos, p)
                    if best is None or d < best:
                        best = d
    return best


def lagging_quests(party):
    """Quests where a teammate is behind: someone done & someone not, or held only by followers.
    Returns {quest_id: (level, title)}."""
    held = {}
    for mem in party.members:
        for q in _B.Q.quest_log(mem):
            held.setdefault(q["id"], []).append((mem, q))
    out = {}
    for qid, lst in held.items():
        if party.skip_focus.get(qid, 0) >= _B.time.time():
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
    if _B._os.path.getmtime(_dg.__file__) != getattr(_dg, "_mt", None):
        _dg = importlib.reload(_dg)
        _dg._mt = _B._os.path.getmtime(_dg.__file__)
    return _dg


def _escort_mod():
    import importlib
    import escort as _es
    if _B._os.path.getmtime(_es.__file__) != getattr(_es, "_mt", None):
        _es = importlib.reload(_es)
        _es._mt = _B._os.path.getmtime(_es.__file__)
    return _es


def _p960_dash_ep(party):
    """P960：冲入口模式有效（dungeon._enter 写 party._dng_dash=(到期, 入口)）时返回入口坐标，否则 None。"""
    try:
        _dd = party.__dict__.get("_dng_dash") if party is not None else None
        if _dd and _B.time.time() < _dd[0]:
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
        if party is None or m.map != 0 or _B._min_lvl(party) >= 27:
            return False
        rec = party.__dict__.get("_p965_ep")      # dungeon._enter 写 (时刻, 入口坐标, confirmed)：现在有进本步骤才冲
        if not rec or _B.time.time() - rec[0] > 600:
            return False
        ep = rec[1]
        dd = _B.dist(m.pos, ep)
        if dd > (_B.P965_DASH_R_CONF if rec[2] else _B.P965_DASH_R):
            return False
        if not any((x.st.get("attacker_details") or []) for x in party.members if _B._alive(x)):
            return False
        party._dng_dash = (_B.time.time() + 180, tuple(ep))
        _B.log_every(m.a, "p965dash", 30, f"[P965] {why}：离入口 {round(dd)} 码，营内出事先往入口冲并进本（进本即脱离营怪），不固守 / 不另选撤退点")
        return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p965dasherr", 300, f"[P965] 冲入口判断出错：{repr(ex)[:80]}")
        return False


def quest_too_hard(party, qid):
    """Any kill target of this quest more than MOB_LEVEL_ABOVE (playbook, default 2) levels above
    the party level (see party_level)."""
    low = _B.party_level(party)
    margin = getattr(_B.RC.book(party), "MOB_LEVEL_ABOVE", 2)
    g = _B.Q.guide().get(qid) or {}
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
    return _B.QUEST_ABOVE + (1 if _B._full_present(party) else 0)


def _p816_skip_fill(m, party, qid, title):
    """P816：补接前套 pick_focus 同一过滤（怪太高 / 任务等级 > 队伍 + QUEST_ABOVE）；
    且任一人到 NPC 面前 FILL_GIVEUP 次都接不到，该任务 2 小时内全队不再补接。返回原因或 None。"""
    try:
        nooffer = party.__dict__.get("_fill_nooffer", {})
        until = party.__dict__.setdefault("_p816_giveup", {})
        if until.get(qid, 0) > _B.time.time():
            return "有人多次接不到，2 小时内不再补"
        if any(c >= _B.FILL_GIVEUP for (q, _n), c in nooffer.items() if q == qid):
            until[qid] = _B.time.time() + 7200
            return "有人多次接不到，2 小时内不再补"
        hard = quest_too_hard(party, qid)
        if hard:
            return f"怪 {hard[0]} {hard[1]} 级太高"
        qlv = next((q.get("level") for mem in party.members for q in _B.Q.quest_log(mem) if q["id"] == qid), None)
        qlv = _p793_eff_level(qid, qlv)
        if qlv and qlv > _B.party_level(party) + _B.QUEST_ABOVE:
            return f"任务等级 {qlv} 高于队伍 {_B.party_level(party)} + {_B.QUEST_ABOVE}"
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p816err", 300, f"[P816] 判断出错：{repr(ex)[:80]}")
    return None


def _p633_turnin_check(m, party, pos, mn):
    """P633：专程交任务的路线穿过 30 分钟内的 P178 出没点 150 码，或终点 200 码内 ≥10 只敌对怪，返回原因，否则 None。"""
    try:
        now = _B.time.time()
        spots = [s for s in getattr(party, "_strong_spots", []) if s[1] > now]
        if spots:
            src = tuple(m.pos[:3])
            pts = None
            try:
                if _B._lib._nav:
                    pts = _B._p713_find_path(m, src, tuple(pos[:3]))   # P713
            except Exception:   # noqa: BLE001
                pts = None
            if not pts:
                pts = [src, tuple(pos[:3])]
            dense = []
            for a, b in zip(pts, pts[1:]):
                seg = max(1, int(_B._math.dist(a[:2], b[:2]) // 30))
                dense += [(a[0] + (b[0] - a[0]) * k / seg, a[1] + (b[1] - a[1]) * k / seg) for k in range(seg)]
            dense.append(tuple(pts[-1][:2]))
            for s in spots:
                if _B.dist(src, s[0]) <= _B.P633_SPOT_R:       # 人已在出没点圈里：不算，让队伍能走出来
                    continue
                if any(_B.dist(q, s[0]) <= _B.P633_SPOT_R for q in dense):
                    why = (f"[P633] 路线穿过高级/稀有怪 {s[2]} ({round(s[0][0])},{round(s[0][1])}) 的出没点 "
                           f"{_B.P633_SPOT_R} 码内（30 分钟内记下）")
                    _B.log_every(m.a, f"p633spot:{round(pos[0])},{round(pos[1])}", 600,
                              f"[P168/P382] [P633] 交任务路线穿过 P178 出没点 {s[2]}，放弃：{why}")
                    return why + "，怪"
        n = _B._hostile_density(m.map, pos, _B.P633_DENS_R, max(10, mn - 5))
        # 用户指令的 zone_ok 圈（_order_zone_ok）里的交付点不按怪密度拦：2026-11-28 Sven's Revenge 的 Mound of loose dirt
        # 在 Defias 营边，指令放行了这一圈，P633 还是按 80 码 13 只把它挡掉
        _ok = any(_B._math.dist(pos[:2], k) <= v[0] and v[1] > now for k, v in _B._CAMP_OK.items())
        if n >= _B.P633_DENS_N and not _ok:
            why = f"[P633] 目标点 {_B.P633_DENS_R} 码内有 {n} 只 {max(10, mn - 5)} 级以上敌对怪（怪营）"
            _B.log_every(m.a, f"p633dens:{round(pos[0])},{round(pos[1])}", 600, f"[P168/P382] [P633] {why}，放弃交任务")
            return why
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p633err", 300, f"[P633] 交任务路线 / 怪密度检查出错：{repr(ex)[:80]}")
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
    return bool(qs) and all(_B.Q.has_done(mem.name, q) for q in qs)


def _save_skips(d):
    tmp = _B.QUEST_SKIPS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        _B._json.dump({str(k): v for k, v in d.items()}, f, ensure_ascii=False, indent=1)
    _B._os.replace(tmp, _B.QUEST_SKIPS)


def _quest_progress(party, qid):
    """全队这个任务的进度：每人已完成目标数之和，任务已完成的人额外记大数。"""
    tot = 0
    for mem in party.members:
        for q in _B.Q.quest_log(mem):
            if q.get("id") != qid:
                continue
            if q.get("status") == "complete":
                tot += 1000
            tot += sum(o.get("have") or 0 for o in q.get("objectives_progress") or [])
    return tot


def _orders_load():
    try:
        with open(_B.ORDERS_PATH) as f:
            d = _B._json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:   # noqa: BLE001
        return {}


def _orders_save(d):
    tmp = _B.ORDERS_PATH + ".tmp"
    with open(tmp, "w") as f:
        _B._json.dump(d, f, ensure_ascii=False, indent=1)
    _B._os.replace(tmp, _B.ORDERS_PATH)


def _order_dropped(s, outcome):
    """P812：指令步骤出队时记一行（desc / ids / 结果），用户指令不能无声消失。"""
    with open(_B.ORDERS_DROPPED_PATH, "a") as f:
        f.write(_B._json.dumps({"t": _B.time.strftime("%Y-%m-%d %H:%M:%S"), "outcome": outcome, "do": s.get("do"),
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
    if any(not _B.Q.quest_log(mem) for mem in party.members):
        _B.log_every(m.a, "ord_qlempty", 300, "[指令] 有人的任务日志读不到（接口出错？），这一轮不判断指令步骤是否完成")
        party.__dict__["_order"] = None
        return None
    logs = [q for mem in party.members for q in _B.Q.quest_log(mem)]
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
                        _B.log_every(m.a, f"p513:{i}", 1800, f"[P513] [指令] 任务 {i} 的交付点被 [高等级区] 规则拒绝（{_bw}），不先刷它的物品，这一项先跳过")
                    else:
                        _ok.append(i)
                left = _ok
        elif s.get("do") == "learn":
            # 用户 2026-11-23「法师应该可以去学习裁缝技能了」：{"do":"learn","who":名字,"skill":专业,"max_at_least":150}
            # 这个人的专业上限到了 max_at_least 就算完成；学 ORDER_TURNIN_TRIES 趟还没升也出队
            mem = next((x for x in party.members if x.name == s.get("who")), None)
            mx = _B._order_skill_max(mem, s.get("skill")) if mem else None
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
                            s["retry_at"] = _B.time.time() + _bo932
                            changed = True
                            hold = True
                            _B.log_every(m.a, "p812a", 600, f"[P812] [指令] 放弃接任务 {_stuck}：{_B.ORDER_TURNIN_TRIES} 次都没接到，步骤保留，{_bo932 // 60} 分钟后重试：{s.get('desc') or ''}"[:200])
                            if _bo932 > 1800:
                                _B.log_every(m.a, "p932bo", 600, f"[P932] 步骤第 {s['retry_n']} 次接不到任务，退避升到 {_bo932 // 3600} 小时（到点自动重试）")
                        elif _B.time.time() >= _ra:
                            for i in _stuck:
                                tries[str(i)] = 0
                            s["tries"] = tries
                            s.pop("retry_at", None)
                            changed = True
                            left = _stuck
                            _B.log(m.a, f"[P812] [指令] 重试接任务 {_stuck}（上次 {_B.ORDER_TURNIN_TRIES} 次没接到，已等 30 分钟）")
                        else:
                            hold = True
            except Exception as ex:   # noqa: BLE001
                _B.log_every(m.a, "p812err", 300, f"[P812] 判断出错：{repr(ex)[:80]}")
        else:
            tries = s.get("tries") or {}
            left = [i for i in ids if tries.get(str(i), 0) < _B.ORDER_TURNIN_TRIES
                    and any(q.get("id") == i and q.get("status") == "complete" for q in logs)]
        if "until" not in s:
            if not arm:
                break                    # 还没真正开始执行（死亡 / 清包 / 修理时被顺带读到）：不开始计时
            s["until"] = _B.time.time() + (s.get("max_min") or 120) * 60
            changed = True
        if s.get("do") == "quest" and left:
            # 用户 2026-11-24「炖肉的任务为啥没做完就去下一个了」：一直有进度的任务不按时限丢下——
            # 最近 20 分钟进度涨过，就把时限顺延到 20 分钟后（总共最多 3 倍 max_min）
            try:
                pg = sum(_quest_progress(party, i) for i in left)
                if pg > s.get("prog", -1):
                    hard = s.setdefault("hard_until", _B.time.time() + 3 * (s.get("max_min") or 120) * 60)
                    s["prog"] = pg
                    s["until"] = min(hard, max(s["until"], _B.time.time() + 1200))
                    changed = True
            except Exception:   # noqa: BLE001
                pass
        if (left or hold) and _B.time.time() < s["until"]:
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
            _B.log_every(m.a, "p812err2", 300, f"[P812] 记出队出错：{repr(ex)[:80]}")
        _B.log(m.a, f"[指令] {_out}：{s.get('desc') or s.get('do')}")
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
        if v and _B.time.time() - v[0] < 600:
            return v[1]
        pos = quest_ender_pos(m.map, qid)
        why = None
        if pos and _B.dist(m.pos, pos) > 300:
            hi = _B._line_high(m, party, m.pos, pos, above=4)
            if hi:
                why = f"路线经过 {[round(x) for x in hi[0][:2]]}（{hi[1]}）"
        c[qid] = (_B.time.time(), why)
        return why
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p513err", 300, f"[P513] 交付点预检出错：{repr(ex)[:80]}")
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
    pairs = [(mem, q) for mem in party.members for q in _B.Q.quest_log(mem)]
    if not forced:
        return [(mem, [q]) for mem, q in pairs]

    def _d(q):
        p = quest_ender_pos(m.map, q.get("id"))
        return _B.dist(m.pos, p) if p else 1e9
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
    done = _B.Q._done_map()
    for x in party.members:
        if not _order_class_ok(x, qid):
            continue                      # P953：战士专属任务 1699 不再因 4 个非战士「没接」而反复派全队
        mine = done.get(x.name, set())
        if qid in mine or any(q.get("id") == qid for q in _B.Q.quest_log(x)):
            continue
        if (x.level or 0) < (minlv or 0) or _B.Q.is_gray(qlv, x.level or 1):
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
        if _B._os.path.getmtime(_bt.__file__) != getattr(_bt, "_mt", None):
            _bt = importlib.reload(_bt)
            _bt._mt = _B._os.path.getmtime(_bt.__file__)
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
        if _B.time.time() - st.get("_t", 0) < 300:                  # 一趟学专业最多每 5 分钟发起一次
            return False
        st["_t"] = _B.time.time()
        st.setdefault("tries", {})["0"] = st.get("tries", {}).get("0", 0) + 1
        _orders_save(d)
        party._prof_t = 0
        party._prof_ok = _B.time.time() + 1200
        _B.log(m.a, f"[指令] {o.get('who')} 去学 {o.get('skill')}（上限要到 {o.get('max_at_least')}）")
        return bool(_B.P.group_learn(m, party, party.at_npc))
    if o.get("do") == "accept" and o.get("left"):
        best = None
        for qid in o["left"]:
            for n, p in _order_givers(m.map, qid):
                d0 = _B.dist(m.pos, p)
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
            _wd = _B._recent_deaths_near(p[0], p[1], 3600, 450)   # P401 第二版：250 → 450（07:47 死亡点离灯塔 341 码）
        except Exception:   # noqa: BLE001
            _wd = 0
        if _wd >= 3:
            st.setdefault("tries", {})[str(qid)] = _B.ORDER_TURNIN_TRIES
            _orders_save(d)
            _B.log(m.a, f"[指令] 放弃接任务 {qid}（{n}，{round(_B.dist(m.pos, p))} 码）：发布者 450 码内 60 分钟已死 {_wd} 人次")
            return False
        # P401 第三版：07:44:33 赶路遇 10 只怪群撤退（已登记危险点）后 3 分钟又照原路线出发，07:47 团灭。
        # 发布者 450 码内有 30 分钟内登记的高级 / 怪群危险点，同样放弃本轮（过期后可再试）
        try:
            _ns = _B._near_strong_spot(party, p, 450)
        except Exception:   # noqa: BLE001
            _ns = False
        if _ns and _wd < 3:
            st.setdefault("tries", {})[str(qid)] = _B.ORDER_TURNIN_TRIES
            _orders_save(d)
            _B.log(m.a, f"[指令] 放弃接任务 {qid}（{n}，{round(_B.dist(m.pos, p))} 码）：发布者 450 码内 30 分钟内登记过怪群 / 高级怪危险点")
            return False
        # P501：接任务路线穿湖框 / 营地圈不发令（同 group_accept），本轮不记 tries，30 分钟内不重复判断
        try:
            _hz501 = _B._route_hazard(m, p)
        except Exception:   # noqa: BLE001
            _hz501 = None
        if _hz501:
            _B.log_every(m.a, f"p501o:{n}", 1800, f"[P501] [指令] 不去 {n} 接任务 {qid}：{_hz501}，30 分钟后再看")
            return False
        st.setdefault("tries", {})[str(qid)] = st.get("tries", {}).get(str(qid), 0) + 1
        _orders_save(d)
        _B.log(m.a, f"[指令] 全队去 {n} 接任务 {qid}（{round(_B.dist(m.pos, p))} 码，{_B.eta_txt(_B.dist(m.pos, p))}）")
        try:    # P953：只让职业符合的人随行（队长照旧同行，at_npc 内部处理）；全不符时不限制
            _only953 = {x.name for x in party.members if _order_class_ok(x, qid)}
            if len(_only953) == len(party.members) or not _only953:
                _only953 = None
            else:
                _B.log_every(m.a, f"p953:{qid}", 600, f"[P953] [指令] 任务 {qid} 有职业限制，只有 {sorted(_only953)} 去接，其余人不随行")
        except Exception as ex953:   # noqa: BLE001
            _only953 = None
            _B.log_every(m.a, "p953err", 300, f"[P953] 职业过滤出错：{repr(ex953)[:80]}")
        party.at_npc(n, list(p), accept_fn(party), only=_only953)
        return True
    return False


def quest_center(m, party):
    """手上任务的位置中心（同一张地图），以及参与计算的点数。没有就 (None, 0)。"""
    pts = []
    giveup = set(_B.Q.SKIP_QUESTS) | set(getattr(_B.RC.book(party), "SKIP_QUESTS", ()) or ())
    seen = set()
    for mem in party.members:
        for q in _B.Q.quest_log(mem):
            qid = q.get("id")
            if qid in seen or qid in giveup or _B.too_low(party, q.get("level")):
                continue
            seen.add(qid)
            if q.get("status") == "complete":
                p = quest_ender_pos(m.map, qid)
                if p:
                    pts.append(tuple(p[:2]))
                continue
            g = _B.Q.guide().get(qid) or {}
            best = None
            for o in g.get("objectives") or []:
                names = [o.get("target")] + [s.get("name") for s in (o.get("sources") or []) if s.get("kind") == "kill_loot"]
                for n in names:
                    for p in (_B.db_spawns(m.map, n) if n else []):
                        d = _B.dist(m.pos, p)
                        if best is None or d < best[0]:
                            best = (d, tuple(p[:2]))
            if best:
                pts.append(best[1])
    if not pts:
        return None, 0
    near = [p for p in pts if _B.dist(m.pos, p) <= _B.HEARTH_QUEST_R]     # 远处（别的区域）的任务不算：不在这里做
    if not near:
        return None, 0
    pts = near
    if len(pts) < 3:                                              # 点太少时中位数会拼出两个点之外的坐标，用平均
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)), len(pts)
    xs, ys = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    return (xs[len(xs) // 2], ys[len(ys) // 2]), len(pts)        # 中位数：不被一两个远处任务拉偏


def _sw_quest_items(m, party):
    """银行快照里有、手上任务还要收集的物品：每人到银行取出来（clsssic 的银行只能本人取）。"""
    _cr = _B._crafting()
    for x in party.members:
        want = _quest_items(x)
        bank = _cr.bank_mem(x)
        names = _cr.bank_names(x)
        take = [iid for iid in bank if names.get(iid) in want]
        if not take:
            continue
        bs = [b for b in _B._BANKERS if b["map"] == x.map and _B._math.dist((b["x"], b["y"]), x.pos[:2]) <= 400]
        if not bs:
            continue
        b = min(bs, key=lambda b: _B._math.dist((b["x"], b["y"]), x.pos[:2]))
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
            _B.log(x.a, f"[指令] 从银行取出任务要的物品：{'、'.join(map(str, got))}")


def _fm_skip(m, party, what):
    if _B._focus_mode(party):
        _B.log_every(m.a, f"fm:{what}", 600, f"[专心做任务] 暂缓：{what}")
        return True
    return False

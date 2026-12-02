"""logistics / bags_bank：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401


def loot_method_for(party):
    """轮流拾取让掉落在队员之间均衡；但任务收集品（蜡烛、金粉…）在轮流拾取下只有轮到的人能拿，
    所以当前目标任务需要收集怪物掉落时临时用自由拾取。"""
    needs = getattr(party, "cur_needs", None) or {}
    if any(kind == "collect" for (kind, _n) in needs):
        return "free_for_all"
    return "round_robin"


def loot_sources(item):
    """攻略里掉落这个任务物品的怪（kill_loot），按物品名小写缓存。
    例：Garrick's Head ← Garrick Padfoot。光靠物品名里的词去匹配怪名会漏掉这类"某某的东西"。"""
    k = item.lower()
    if k not in _B._LOOT_SRC:
        _B._LOOT_SRC[k] = {s["name"].lower() for q in _B.Q.guide().values() for o in q.get("objectives") or []
                        if str(o.get("target", "")).lower() == k
                        for s in o.get("sources") or [] if s.get("kind") == "kill_loot" and s.get("name")}
    return _B._LOOT_SRC[k]


def _p815_useless_for(m, party, x, qid):
    """P815：引路任务对 x 没用：真任务 x 已接 / 已交，或真任务的发任务 NPC 就在 800 码内（直接去接真任务即可）。
    任务 468 Report to Mountaineer Rockgar 全队一天 7 次专程去 Kadrell，每次都没看到 NPC，而 455 早已在 Rockgar 接了。"""
    try:
        tgt = _B._p815_breadcrumb_target(qid)
        if not tgt:
            return False
        if _B.Q.has_done(x.name, tgt) or tgt in {q.get("id") for q in _B.Q.quest_log(x)}:
            return True
        gv = (_B.Q.guide().get(tgt) or {}).get("giver") or {}
        if gv.get("x") is not None and gv.get("map") == m.map and _B.dist(m.pos, (gv["x"], gv["y"], gv.get("z") or m.pos[2])) <= 800:
            return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p815err", 600, f"[P815] 判断出错：{repr(ex)[:80]}")
    return False


def group_pickup_fit(m, party):
    """用户 2026-11-23「查一下攻略附近哪里有更合适的任务，去接取一下，然后去做等级更合适的任务」：
    附近有合适等级、还没接的任务就全队去接（同一个 NPC 15 分钟最多去一次，到了面前接不到的记下来不再去）。"""
    if _B.trip_locked(party):
        return False
    tries = party.__dict__.setdefault("_pickup_try", {})
    nooffer = party.__dict__.setdefault("_fill_nooffer", {})
    for qid, title, giver, pos, who in _B.fit_quests_nearby(m, party):
        who = [n for n in who if nooffer.get((qid, n), 0) < _B.FILL_GIVEUP]
        if not who or _B.time.time() - tries.get(giver, 0) < 900 or party.skip_focus.get(qid, 0) >= _B.time.time():
            continue
        _b749 = None
        try:      # P749：P590 / P488 封禁带证据：到期后不无条件重选，队伍最低等级升到解除线才放行（22:39 封、23:23 重选、23:25 队长死）
            _b749 = party.__dict__.get("_p749_ban", {}).get(qid)
            if _b749:
                _mn749 = min((x.level or 1) for x in party.members)
                if _mn749 < _b749:
                    party.skip_focus[qid] = _B.time.time() + 1800
                    _B.log_every(m.a, f"p749:{qid}", 600, f"[P749] 不接 [{title}]：路线 / 终点有高级怪，解除条件 = 队伍最低等级 ≥ {_b749}（现 {_mn749}）")
                    continue
                party.__dict__["_p749_ban"].pop(qid, None)
                _B.log(m.a, f"[P749] [{title}] 封禁解除：队伍最低 {_mn749} 级 ≥ {_b749}")
        except Exception as ex749:   # noqa: BLE001
            _B.log_every(m.a, "p749err", 600, f"[P749] 封禁检查出错：{repr(ex749)[:80]}")
            if _b749:
                continue
        # P488：00:19 全队去 Captain Grayson 接 The Coastal Menace，路线穿 Defias 营，00:21 战士死亡。
        # 接任务的终点 / 路线也要过 P168 / P467 的怪营、热死亡点、营地圈路线检查，不过就 30 分钟内不再选这个任务
        try:
            _why488 = _B._turnin_camp_risk(m, party, pos)
        except Exception:   # noqa: BLE001
            _why488 = None
        if _why488:
            party.skip_focus[qid] = _B.time.time() + 1800
            tries[giver] = _B.time.time()
            try:      # P749：[P633] 怪营类证据不按 30 分钟到期，队伍最低等级再涨 2 级才解除
                if "[P633]" in _why488:
                    party.__dict__.setdefault("_p749_ban", {})[qid] = min((x.level or 1) for x in party.members) + 2
            except Exception:   # noqa: BLE001
                pass
            _B.log(m.a, f"[P488] 不去 {giver} 接 [{title}]（{round(_B.dist(m.pos, pos))} 码）：{_why488}，30 分钟内不选"
                     f"{'，解除条件：队伍最低等级 ≥ ' + str(party.__dict__['_p749_ban'][qid]) if qid in party.__dict__.get('_p749_ban', {}) else ''}")
            continue
        # P497：01:36:12 刚按 P168/P382 因路线穿 Redridge 湖框放弃交 Dry Times，01:36:25 又去接 A Watchful Eye（21 级），
        # 它的交付点 Old Lion Statue (-9253,-3405) 在 Redridge，路线同样穿湖框。接任务前对交付点做同样的怪营 / 死亡点 / 路线检查，
        # 不过就 30 分钟内不选（同 P488，只是检查对象从发任务 NPC 换成交付点）
        try:
            _end497 = (_B.Q.guide().get(qid) or {}).get("ender") or {}
            if _end497.get("map") == m.map and _end497.get("x") is not None:
                _epos497 = (_end497["x"], _end497["y"], _end497.get("z") or m.pos[2])
                _why497 = _B._turnin_camp_risk(m, party, _epos497) if _B.dist(m.pos, _epos497) > 100 else None
            else:
                _why497 = None
        except Exception:   # noqa: BLE001
            _why497 = None
        if _why497:
            party.skip_focus[qid] = _B.time.time() + 1800
            tries[giver] = _B.time.time()
            _B.log(m.a, f"[P497] 不接 [{title}]（{giver}）：交付点 {_end497.get('name')}"
                     f"（{round(_B.dist(m.pos, _epos497))} 码）{_why497}，30 分钟内不选")
            continue
        try:      # P934：08:54 去接 Young Crocolisk Skins，来源怪在水域死亡区里，08:59 队长水中被杀；24 小时内水中死亡 ≥2 人次就 30 分钟内不接，到期重查
            _why934 = _B._p934_water_risk(m, qid)
        except Exception:   # noqa: BLE001
            _why934 = None
        if _why934:
            party.skip_focus[qid] = _B.time.time() + 1800
            tries[giver] = _B.time.time()
            _B.log_every(m.a, f"p934:{qid}", 600, f"[P934] 不接 [{title}]（{giver}）：{_why934}，30 分钟内不选；解除条件：24 小时内水中死亡 <{_B.P934_MIN} 人次")
            continue
        tries[giver] = _B.time.time()
        _B.log(m.a, f"[接任务] 附近有合适的任务 [{title}]（{(_B.Q.guide().get(qid) or {}).get('level')} 级，队伍 "
                 f"{_B.party_level(party)} 级），{'/'.join(who)} 还没接，全队去 {giver} 接（{round(_B.dist(m.pos, pos))} 码）")
        for x in party.members:              # 日志满的人先腾一格
            if x.name in who and _B.log_room(x) <= 0:
                _B.make_room(m, party, x, title)
        res = party.at_npc(giver, pos, _B.accept_fn(party)) or {}
        party.done_givers[giver] = _B.time.time()
        try:      # P815：到了 NPC 旁没人看到它（res 空）连续 2 次，6 小时内不再为这个任务专程去
            _u815 = party.__dict__.setdefault("_p815_unseen", {})
            if not res:
                _u815[qid] = _u815.get(qid, 0) + 1
                if _u815[qid] >= 2:
                    party.skip_focus[qid] = _B.time.time() + 21600
                    _u815[qid] = 0
                    _B.log(m.a, f"[P815] 去 {giver} 接 [{title}] 连续 2 次没看到 NPC，6 小时内不再专程去")
            else:
                _u815[qid] = 0
        except Exception as ex815:   # noqa: BLE001
            _B.log_every(m.a, "p815err2", 600, f"[P815] 记录出错：{repr(ex815)[:80]}")
        try:      # P749：at_npc 里 P590 因路线 30 码内有高级怪拒绝（只封 NPC 30 分钟），把任务封到队伍最低等级 ≥ 怪等级 −2
            _l749 = party.__dict__.get("_p749_lvl")
            if not res and _l749 and _l749[0] == giver and _B.time.time() - _l749[2] < 120:
                party.__dict__.setdefault("_p749_ban", {})[qid] = _l749[1] - 2
                party.skip_focus[qid] = _B.time.time() + 1800
                _B.log(m.a, f"[P749] [{title}] 路线有 {_l749[1]} 级怪被 P590 拦下，解除条件：队伍最低等级 ≥ {_l749[1] - 2}（原 30 分钟到期）")
        except Exception as ex749:   # noqa: BLE001
            _B.log_every(m.a, "p749err2", 600, f"[P749] 记录封禁出错：{repr(ex749)[:80]}")
        for nm in who:
            if nm in res and title not in (res.get(nm) or []):
                nooffer[(qid, nm)] = nooffer.get((qid, nm), 0) + 1
        return True
    return False


def _is_work_hub(party, pos):
    """P91：这个旅店所在据点是不是现在的练级区（刷怪 anchor 或当前路线步骤的目标在 600 码内）。
    为训练师、武器大师、交送信任务路过的据点（A 去 Goldshire 学技能）不算。"""
    if party.anchor is not None and _B.dist(party.anchor, pos) <= _B.INN_WORK_R:
        return True
    try:
        _i, s = _B.R.current(party)
        p = _B.R.at(s) if s and s.get("action") in ("do", "grind") else None   # 交 / 接任务路过不算
        if p is not None and _B.dist(p, pos) <= _B.INN_WORK_R:
            return True
    except Exception:   # noqa: BLE001
        pass
    return False


def _field_drop_food(mem, want=2):
    """P386 第二步：背包满、没有可丢的垃圾时，就地丢最便宜的半堆食物（用户 2026-11-23「食物留一组就够」）。
    只动食物（类 0，非绷带 / 药水 / 药剂 / 卷轴 / 炉石 / 水），至少保留 3 堆最大的；按整堆卖店价从低到高丢，
    丢到有 want 个空格。返回腾出的格数。"""
    import items as I
    inv = mem.bag_items()
    if inv.get("_invalid"):
        return 0
    free = inv.get("slots_free", 99)
    if free >= want:
        return 0
    skip = ("Elixir", "Flask", "Potion", "Scroll", "Hearthstone", "Bandage", "Water", "Mana", "Healing", "Juice", "Tea")
    # 用户 2026-11-25「特别是雷霆啤酒」：13:26 交完 117 拿到的 Keg of Thunderbrew Lager（旱季 116 要交）被当成食物丢了。
    # 任务日志里要收集的物品（本人和队友的）不丢
    _qn = set(_B._quest_items(mem))
    for _x in (getattr(getattr(mem, "_party", None), "members", None) or []):
        _qn |= _B._quest_items(_x)
    foods = [it for it in inv.get("items") or []
             if _B._ITEM_CLASS.get(str(it["id"])) == 0 and not any(w in it["name"] for w in skip) and it["name"] not in _qn]
    if len(foods) <= 3:
        return 0
    foods.sort(key=lambda it: -(it.get("count") or 1))
    cands = []
    for it in foods[3:]:
        inf = I.info(mem.a, it["id"]) or {}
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
        _B.log(mem.a, f"[P386] 背包满且无垃圾可丢（剩 {free} 格），就地丢掉最便宜的半堆食物：{'、'.join(gone)}")
    return freed


def _log_bag_occupancy(mem):
    """P386：背包满且没有可丢垃圾时，把占格的物品（类别、名称、数量、是否在垃圾表）按类别汇总写日志，每人 30 分钟一次。"""
    inv = mem.bag_items()
    if inv.get("_invalid"):
        return
    junk = set(mem.junk_ids())
    by_cls = {}
    for it in inv.get("items") or []:
        cls = _B._ITEM_CLASS.get(str(it["id"]), "?")
        by_cls.setdefault(cls, []).append(f"{it['name']}×{it.get('count') or 1}{'[垃圾]' if it['id'] in junk else ''}")
    txt = "；".join(f"类{c} {len(v)}格：{'、'.join(v[:8])}{'…' if len(v) > 8 else ''}"
                   for c, v in sorted(by_cls.items(), key=lambda kv: -len(kv[1])))
    _B.log_every(mem.a, "p386_occ", 1800, f"[P386] 占格 {inv.get('slots_free', 0)} 空 / 共 {len(inv.get('items') or [])} 项：{txt}")


def short_on_supplies(party):
    """No mage in the party and someone is low on food/water."""
    if _B.has_mage(party):
        return False
    def low(x):
        f, d = _B.supply_need(x)          # shortfall vs SUPPLY_TARGET (15)
        return (f >= 10 or d >= 10) and x.bag_items().get("money", 0) >= 50
    return any(low(x) for x in party.members)


def group_resupply(m, party):
    """Party without a mage: go to a food vendor together and everyone buys food/water."""
    party.last_resupply = _B.time.time()
    vendors = [v for v in _B.world.npcs_with_role(m.map, "vendor") if _B.dist(v[1], party.anchor) < _B.ZONE_RADIUS]
    known = getattr(party, "food_vendors", None)
    if known is None:
        known = party.food_vendors = {}
    # known food vendors first, then untested ones, nearest first
    vendors = [v for v in vendors if known.get(v[0]) is not False]
    vendors.sort(key=lambda v: (not known.get(v[0]), _B.dist(m.pos, v[1])))
    for name, pos in vendors[:4]:
        _B.log(m.a, f"全队去 {name} 买水和面包")
        res = party.at_npc(name, pos, lambda mem, ent: _B.buy_supplies(mem, ent))
        sells = any(res.values())
        known[name] = sells
        if sells:
            return True
    _B.log(m.a, "附近没找到卖食物和水的商人")
    return False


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
        _B.goto(receiver.a, *giver.pos, tol=3)
        gid = next((e["id"] for e in receiver.look(limit=30) if e["name"] == giver.name), None)
        rid = next((e["id"] for e in giver.look(limit=30) if e["name"] == receiver.name), None)
        if not gid or not rid:
            return False
        giver.a.call("interact", target=rid)
        _B.time.sleep(1)
        receiver.a.call("interact", target=gid)
        for _ in range(6):
            _B.time.sleep(1)
            if giver.a.call("trade_status").get("window_open"):
                break
        else:
            giver.a.call("trade_cancel")
            return False
        giver.a.call("trade_offer_gold", amount=int(amount))
        _B._MONEY_CTX.setdefault(giver.a.n, []).append(("凑钱给队友", f"→ {receiver.name}"))
        _B._MONEY_CTX.setdefault(receiver.a.n, []).append(("队友凑钱", f"← {giver.name}"))
        _B.time.sleep(1.2)
        giver.a.call("trade_accept")
        _B.time.sleep(0.5)
        receiver.a.call("trade_accept")
        _B.time.sleep(2)
        ok = not giver.a.call("trade_status").get("trading")
        if not ok:
            giver.a.call("trade_cancel")
        _B.log(giver.a, f"[凑钱] 给 {receiver.name} {amount} 铜学技能:", "OK" if ok else "失败")
        return ok
    finally:
        giver.lock.release()
        receiver.lock.release()


def pool_money_for_training(party):
    """队友凑钱：谁的核心技能差钱，就由钱多的队友补上差额（自己也要学的先留够自己的）。"""
    plans = []
    for x in party.members:
        ms = _B.missing_spells(x)
        if ms:
            plans.append((ms[0][0], x, ms[0][1]))
    if not plans:
        return False
    # 钱先给输出公认高的职业（潜行者、法师……），治疗和坦克排后面；同一档再看技能重要程度
    plans.sort(key=lambda p: (_B.TRAIN_PRIORITY.get(p[1].cls, 9), p[0]))
    money = {y.name: y.bag_items().get("money", 0) for y in party.members}
    keep = {y.name: (_B.missing_spells(y)[0][1] if _B.missing_spells(y) else 0) for y in party.members}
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
            _B.log(x.a, f"[凑钱] 队友帮 {x.name} 凑够 {cost} 铜去学技能")
            return True
    return False


def _p989_spawns(m, party, p):
    """P989：classic.db 里 p 周围 P989_R + 50 码内的敌对刷怪点 [(x, y)]（过滤同 _spot_crowd：友方阵营 / NpcFlags / 友方名字，
    另去掉等级 < 队伍最低 − P989_LV_GAP 的灰怪）。按 20 码格子缓存 10 分钟；出错返回 None。"""
    mn = _B._min_lvl(party) or getattr(m, "level", 0) or 0
    key = (m.map, round(p[0] / 20), round(p[1] / 20), mn)
    c = _B._P989_CACHE.get(key)
    if c and _B.time.time() - c[0] < 600:
        return c[1]
    r = _B.P989_R + max(_B.P989_STEPS) + 10
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
        rows = db.execute(
            "SELECT c.position_x, c.position_y, t.Name, MAX(t.MaxLevel, t.MinLevel) FROM creature c JOIN creature_template t ON t.Entry = c.id "
            "WHERE c.map = ? AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ? AND t.MinLevel > 1 "
            f"AND t.NpcFlags = 0 AND t.Faction NOT IN ({','.join(map(str, _B.ALLY_FACTIONS))})",
            (m.map, p[0] - r, p[0] + r, p[1] - r, p[1] + r)).fetchall()
        db.close()
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p989dberr", 300, f"[P989] 刷怪点查询出错：{repr(ex)[:80]}")
        return None
    pts = [(x, y) for x, y, nm, lv in rows if (not mn or (lv or 0) >= mn - _B.P989_LV_GAP) and not _B._friendly_mob(m.map, nm)]
    if len(_B._P989_CACHE) > 2000:
        _B._P989_CACHE.clear()
    _B._P989_CACHE[key] = (_B.time.time(), pts)
    return pts


def _p971_multi_ok(m, party, att, hp):
    """P971：00:04:28 法师血 62%、药水 0、坦克 251 码外，2 只低 3 级怪（Looter + Pillager）P738 放行「原地还手」，33 秒死
    （P808 只在血 <50% 才查自保 / 接应）。攻击者 ≥2 只且血 <P971_HP% 时，按 P808 低血口径再查一次（药水 / 牧师盾 / P808_HELP_R 码内治疗或坦克），
    都没有返回 False（调用方走撤退 / 脱离技能）。条件随血量回到 ≥P971_HP% 或来了接应 / 药水自动解除；出错按「可以」。"""
    try:
        if len(att) < 2 or hp >= _B.P971_HP:
            return True
        ok = _B._p808_can_stand(m, party, hp=_B.P808_HP - 1)
        if not ok:
            _B.log_every(m.a, "p971multi", 30, f"[P971] {len(att)} 只怪打我，血 {round(hp)}% <{_B.P971_HP}%，没有药水 / 盾 / 接应，不原地还手，走撤退 / 脱离技能")
        return ok
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p971merr", 300, f"[P971] 多怪还手判断出错：{repr(ex)[:80]}")
        return True


def _p450_zone_block(m, party, atts, a):
    """P450：directives 禁区（Westfall Moonbrook）只写给 agent 看，协助分支不读。16:37–16:43 Linyeshfour 等仍 10 次
    「协助」圈内的 Harvest Golem（刷新点 (-10978,1368) 距圆心约 155 码）。目标怪在禁区内且（≥2 只怪在打队友、
    或有队员血 <60%、或怪名含 Pillager / Looter）时不协助；单只低威胁怪、全员血 ≥70% 放行。返回 True 表示跳过。"""
    try:
        pos = a.get("pos")
        if not pos or getattr(m, "map", 0) != 0:
            return False
        # 用户 2026-11-26「入口路上那个 Henchman 点先清掉再进」：执行死亡矿井指令（要清 Moonbrook 营）时，P450 禁区不拦协助
        if ((party.__dict__.get("_order") or {}).get("do") == "dungeon"):
            return False
        now = _B.time.time()
        # P451：禁区不再只靠定时到期；圈内近 2 小时死亡 ≥3 人次时持续生效（17:00 到期后 5 分钟团灭 6 人）
        if not any(_B.dist((pos[0], pos[1]), c) <= r and (now < until or _B._recent_deaths_near(c[0], c[1], 86400, r) >= 3)   # P455：2 小时滚动窗口会在约 19:05 自己松开，改 24 小时
                   for c, r, until in _B.P450_ZONES):
            return False
        low = any(((x.st or {}).get("hp_pct") or 100) < 60 for x in party.members)
        names = " ".join(str(b.get("name") or "") for b in atts)
        if len(atts) >= 2 or low or "Pillager" in names or "Looter" in names:
            _B.log_every(m.a, "p450", 30, f"[P450] 目标 {a.get('name')} 在 directives 禁区内（{len(atts)} 只怪{'，有人血<60%' if low else ''}），不协助")
            return True
    except Exception:   # noqa: BLE001
        return False
    return False


def _p515_solo_run(m, party, att, near_att=None):
    """用户 2026-11-26「进本前修好赶路被攻击停下打的问题」：22:39–22:41 法师一个人追队（队长是灵魂，P94 往队长退不触发），
    被 Defias Pillager / Looter 打，战力评估判「打得过」，「赶路时被攻击，停下来战斗」三次后被围死；今晚 21:32 / 21:56 /
    22:03 / 22:17 同样是一个人赶路被打停下打死的。落单（P515_SOLO_R 码内没有活着的队友）时被 ≥2 只怪打、或血 <60%：
    不按评估硬打，一路撤到最近的活着的队友身边（最远 P515_RUN_MAX 码），走路时被打不停下，到了再一起打。
    120 秒内最多 3 次（与 P515 共用计数），队友都太远或撤退点在湖框里就不撤。返回 True 表示已经撤了。"""
    try:
        if party is None or len(party.members) < 2:
            return False
        hp = (m.st or {}).get("hp_pct") or 100
        if len(att) < 2 and hp >= 60:
            return False
        mates = []
        for x in party.members:
            if x is m or (x.st.get("life") or {}).get("state", "alive") != "alive" or not x.st.get("pos"):
                continue
            mates.append((_B.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])), x))
        if not mates or min(mates, key=lambda t: t[0])[0] <= _B.P515_SOLO_R:
            return False                         # 身边有人：照原来的战力判断
        _all662 = mates
        mates = [t for t in mates if not _B._p662_bad_anchor(t[1])]      # P662：不选正被围攻 / 低血的队友当撤退锚点
        if not mates:
            _B.log_every(m.a, "p662anchor", 20, f"[P662] 落单撤退：所有队友都在被围攻 / 低血（{len(_all662)} 人），没有可去的锚点，不往他们那边撤")
            return False
        d, t = min(mates, key=lambda t: t[0])
        if d > _B.P515_RUN_MAX * 2:
            return False                         # 队友都太远，跑过去路上更危险
        # P903（用户 2026-11-30 17:2x「改 P703 落单遇高级怪的判定」）：17:17 Linyeshtwo（23 级）被单只 Mottled Razormaw（26–27 级普通怪）
        # 单挑打死，最近队友 82 码，P703 判「撤不掉，原地打」+ P737 锁定；09:31 同一种怪同一带也杀过他。攻击者里有比自己高
        # ≥P903_GAP 级的、最近队友 ≤P515_RUN_MAX 码：原地打必输，不走 P623 / P703 的原地打，照下面的落单撤退往队友那边撤
        # （怪追过来进队友协助范围，队友一起打）。队友 >P515_RUN_MAX 码时仍按原来的原地打。
        _run903 = False
        try:
            _ml903 = int(m.level or 0)
            _top903 = max(((a.get("level") or 0) for a in att), default=0)
            if _ml903 and _top903 >= _ml903 + _B.P903_GAP and d <= _B.P515_RUN_MAX:
                _run903 = True
                _B.log_every(m.a, "p903run", 20, f"[P903] 落单被 {_top903} 级怪打（自己 {_ml903} 级，血 {hp}%），最近队友 {t.name} 在 {round(d)} 码，"
                                              f"原地打打不过，不原地打，往队友那边撤")
        except Exception as ex903:   # noqa: BLE001
            _B.log_every(m.a, "p903err", 300, f"[P903] 高级怪判断出错：{repr(ex903)[:80]}")
        # P623：13:52 盗贼血 58%、1 只比自己高 2 级的非精英野猪、队友 129 码外，撤 129 码背身挨打 20 秒被杀。
        # 单只、等级差 ≤3、非精英、最近队友 >100 码：撤不掉也撤不到，原地打（后面战力评估仍可判撤全队）
        try:
            _ml = int(m.level or 0)
            if (not _run903 and len(att) == 1 and d > 100 and _ml and (att[0].get("level") or 99) <= _ml + 3
                    and not att[0].get("elite") and not _B._flee_mob(party, att[0])
                    and _B._p808_can_stand(m, party, hp)):      # P808：血 <50% 且没盾 / 药水就不原地打（16:20 血 20% 药水 0 打 26 级怪死）
                _B.log_every(m.a, "p623hold", 20, f"[P623] 落单被 1 只 {att[0].get('name')}({att[0].get('level')}) 打（血 {hp}%），"
                                               f"最近队友 {t.name} 在 {round(d)} 码外，撤不到，原地打")
                _B._p776_hold(m, party)      # P776
                return "hold"      # P737：「决定原地打」要和「没处理」区分开，调用方不再按战力评估撤
        except Exception as _e746:   # noqa: BLE001
            _B.log_every(m.a, "p746_623", 60, f"[P746] P623 判断出错：{_e746!r}")
        # P703：13:38–14:06 落单撤 134–363 码 5 次死 3 次：普通怪 SpeedRun 1.14（8 码/秒）比人（7 码/秒）快，背身跑只多挨打。
        # 攻击者里有任意一只 SpeedRun ≥1.0 且最近队友 >P703_MATE_NEAR 码：不撤，原地打（P576 脱离技能仍先放），
        # 怪血都 <30% 才照旧撤。喊人入口：没有现成的，只写日志。
        try:
            if not _run903 and d > _B.P703_MATE_NEAR and any(_B._mob_speed(a.get("name")) >= 1.0 for a in att) \
                    and not all(((a.get("hp") or {}).get("pct", 100)) < 30 for a in att):
                try:
                    _B._p576_escape(m, near_att or att, hold_ok=False, party=party)
                    if hp < 60:
                        _B._p354_selfheal(m, hp)
                except Exception:   # noqa: BLE001
                    pass
                # P925：P703 原地打必须过 P808（血 <50% 且无盾 / 药水 / 接应就站不住），且和 P806 / P685 读同一个裁决
                _v925 = _B._p925_solo_verdict(m, att, d, hp, _B._p808_can_stand(m, party, hp), party)
                if _v925 != "run":
                    _B._p925_call(m, party, att, d, t.name)      # P925：喊人，队长带全队往这边走
                if _v925 == "hold":
                    _B.log_every(m.a, "p703hold", 20, f"[P703] 落单被 {len(att)} 只怪打（血 {hp}%，{'、'.join(str(a.get('name')) for a in att)}"
                                                   f" 跑速 ≥人），最近队友 {t.name} 在 {round(d)} 码外，撤不掉，原地打")
                    _B._p776_hold(m, party)      # P776
                    return "hold"      # P737：同上，P703 的原地打不能再被 P515 战力评估推翻
                _B.log_every(m.a, "p925back", 20, f"[P925] 落单被 {len(att)} 只怪打（血 {hp}%），最近队友 {t.name} 在 {round(d)} 码外，"
                                               f"裁决 {_v925}：不原地打，脱离技能 / 自疗已放，往队友 / 锚点 / 背离撤")
        except Exception as ex703:   # noqa: BLE001
            _B.log_every(m.a, "p703err", 300, f"[P703] 快怪判断出错：{repr(ex703)[:80]}")
        # P806：最近队友 >P515_RUN_MAX 码不步行撤（14:44 撤 367 码、16:12 撤 172 码、16:19 撤 177 码都死在路上），交给后面战力评估的锚点 / 背离 / 原地打
        if d > _B.P515_RUN_MAX:
            _B.log_every(m.a, "p806solo", 30, f"[P806] 落单撤退：最近队友 {t.name} 在 {round(d)} 码外（>{_B.P515_RUN_MAX}），不步行撤过去")
            return False
        n = [s for s in getattr(m, "_p515_t", []) if _B.time.time() - s < 120]
        if len(n) >= 3:
            return False
        tp = t.st["pos"]
        k = min(1.0, _B.P515_RUN_MAX / max(d, 1.0))
        q = (m.pos[0] + (tp["x"] - m.pos[0]) * k, m.pos[1] + (tp["y"] - m.pos[1]) * k)
        if _B.T.in_wet_nogo(m.map, q):
            return False
        # P666：04:23:52 a2 hp 92% 落单撤 91 码，nav 警告路线经过 4 个高级刷新点仍照走，04:24:05 被 Nightbane Worgen 击杀。
        # 撤退路线（含 safer_path 绕行）经过高级刷新点就不走（与 P654 共用 _p654_route_high），回到下面的战力评估 / 原地打 / 喊队友
        try:
            _hi666 = _B._p654_route_high(m, (q[0], q[1], tp.get("z", m.pos[2])))
            if _hi666:
                _B.log_every(m.a, "p666solo", 60, f"[P666] 落单路线经过 {len(_hi666)} 个高级刷新点，不走（最高 {max(h[1][3] for h in _hi666)} 级，"
                                               f"第一个在 [{round(_hi666[0][1][0])}, {round(_hi666[0][1][1])}]），离 {t.name} {round(d)} 码，"
                                               f"血 {hp}%，{len(att)} 只怪，不撤，按战力评估原地处理")
                return False
        except Exception as ex666:   # noqa: BLE001
            _B.log_every(m.a, "p666err", 300, f"[P666] 落单路线检查出错：{repr(ex666)[:80]}")
        m._p515_t = n + [_B.time.time()]
        # P592：22:36 / 22:40 / 19:23 落单被 2–5 只怪打，背身跑 99–156 码途中被追死，跑之前没放任何脱离技能 / 续血（走到这里就不会再到 _p592_travel_selfsave）。
        # 撤之前先放职业脱离技能（新星 / 闪现 / 消失 / 尖啸 + 盾），血 <60% 再盾 / 药水；hold_ok=False：不因冷却而原地等
        try:
            _used592 = _B._p576_escape(m, near_att or att, hold_ok=False, party=party)
            if hp < 60:
                _B._p354_selfheal(m, hp)
            if _used592 == "used":
                _B.log_every(m.a, "p592solo", 20, f"[P592] 落单撤 {round(d)} 码前已放脱离技能（{len(att)} 只怪，血 {hp}%）")
        except Exception as ex592:   # noqa: BLE001
            _B.log_every(m.a, "p592soloerr", 300, f"[P592] 落单脱离技能出错：{repr(ex592)[:80]}")
        run = min(d, _B.P515_RUN_MAX)
        secs = min(75, run / 6 + 10)
        _B.log(m.a, f"[P515] 落单被 {len(att)} 只怪打（血 {hp}%，{_B.P515_SOLO_R} 码内没有队友），不停下打，"
                 f"一路撤到 {t.name} 身边（{round(d)} 码）")
        if getattr(m, "_following", False):
            m.a.call("stop_follow")
            m._following = False
        m.a._no_attack_until = _B.time.time() + secs
        _B._p533_goal(m.a, q[0], q[1], secs=secs)
        try:
            _B.goto(m.a, q[0], q[1], tp.get("z", m.pos[2]), tol=12, timeout=secs, max_legs=6)
        except Exception:   # noqa: BLE001
            pass
        return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p515solo_err", 300, f"[P515] 落单撤退出错：{repr(ex)[:80]}")
        return False


def open_containers(m):
    """把背包里能打开的物品（贝壳、补给箱、钱袋……）逐个打开。战斗中不开。返回打开的个数。"""
    if m.st.get("combat"):
        return 0
    inv = m.bag_items()
    todo = [it for it in inv.get("items", []) if it["id"] in _B.OPENABLE and _B._open_fail.get((m.name, it["id"]), 0) < 3]
    if not todo:
        return 0
    free = inv.get("slots_free", 0)
    opened, got = 0, []
    for it in todo:
        for _ in range(it.get("count") or 1):
            if free < _B.OPEN_FREE_MIN:
                _B.log_every(m.a, "openfull", 600, f"[背包] 有 {it['name']} 要打开，但只剩 {free} 格，先清包再开")
                break
            before = {i["id"]: i.get("count") or 1 for i in m.bag_items().get("items", [])}
            r = m.a.call("use_item", item=it["id"])
            if isinstance(r, dict) and r.get("loot_id"):
                # api 0.0.1.001916 起（benilla#45）：打开只是打开，要再 loot {target: loot_id} 才把东西拿进背包
                r2 = m.a.call("loot", target=r["loot_id"])
                if isinstance(r2, dict) and r2.get("error"):
                    r = r2
            _B.time.sleep(1.5)
            after_inv = m.bag_items()
            after = {i["id"]: i.get("count") or 1 for i in after_inv.get("items", [])}
            err = r.get("error") if isinstance(r, dict) else None
            if err or after.get(it["id"], 0) >= before.get(it["id"], 0):
                k = (m.name, it["id"])
                _B._open_fail[k] = _B._open_fail.get(k, 0) + 1
                _B.log(m.a, f"[背包] 打开 {it['name']} 没成功（第 {_B._open_fail[k]} 次）：{str(err or r)[:120]}")
                break
            opened += 1
            _B._open_fail.pop((m.name, it["id"]), None)
            names = {i["id"]: i["name"] for i in after_inv.get("items", [])}
            got += [f"{names.get(i, i)}×{c - before.get(i, 0)}" for i, c in after.items() if c > before.get(i, 0)]
            free = after_inv.get("slots_free", free)
    if opened:
        _B.log(m.a, f"[背包] 打开 {opened} 个可开启物品，得到：{'、'.join(got)[:160] or '（没有新东西）'}")
    return opened


def _bank_junk(mem, iid, name=None):
    """用户 2026-11-22「不要在银行里存垃圾」：灰色物品、没人会的配方用不上的材料都算垃圾（不存，卖掉）。
    配方、绿色及以上、附魔棒不算。"""
    import items as I
    if name and _B.P._recipe_prof(name):
        # 用户 2026-11-25「银行里的配方要记得拿出来用掉，垃圾卖掉」：会这个专业的人都已经学会了（重复的配方），
        # 或者两队都没人有这个专业的配方，算垃圾取出来卖掉；还有人能学（现在或以后）的照旧留着
        return _B.recipe_useless(iid, name)
    if name and (_B.tool_family(name) or _B.MAT.category(name)):
        return False                     # 专业工具、布/矿/草/皮/附魔材料不是垃圾
    inf = I.info(mem.a, iid) or {}
    q = inf.get("quality_id")
    if q is None:
        return False                     # 查不到：不乱动
    if inf.get("class") == "quest":
        return _B._quest_item_done(mem, iid)   # 用到它的任务这个人全交过了才算垃圾（Sander 的线索：链没做完就留着）
    if q >= 2:
        return False
    if q == 0:
        return True
    # 用户 2026-11-28：白色生肉 / 蛋，任何烹饪配方都用不上（或对全队都已变灰），也没有任务要 → 垃圾，卖掉不占格子
    if name and _B._cook_raw(name) and inf.get("class") not in ("consumable", "food") and not _B._cook_useful(iid) \
            and name not in _B._quest_items(mem) \
            and iid not in _B._quest_req_ids(mem.level or 1):
        return True
    # 用户 2026-11-22「素材暂时用不上也存银行」：白色材料不算垃圾（以后可能学专业 / 交给别人用），只有灰色算
    return False


def _food_kind(it, inf):
    """'food' / 'drink' / None。魔法制造的（Conjured，下线就消失）不算。"""
    n = it.get("name", "")
    if n.startswith("Conjured") or (inf or {}).get("class") != "consumable":
        return None
    if any(w in n for w in _B.C.DRINK_WORDS):
        return "drink"
    if any(w in n for w in _B.C.FOOD_WORDS):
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
        keep = _B.FOOD_KEEP if k == "food" else (_B.DRINK_KEEP if mem.cls in _B.C.MANA_CLASSES else 0)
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
    cr = _B._crafting()
    names = cr.bank_names(mem)
    out = []
    for iid in cr.bank_mem(mem):
        inf = I.info(mem.a, iid) or {}
        k = _food_kind({"name": names.get(iid, "")}, inf)
        if not k or (k == "drink" and mem.cls not in _B.C.MANA_CLASSES):
            continue
        if have[k] < _B.FOOD_LOW and (inf.get("required_level") or 0) <= (mem.level or 1):
            out.append(iid)
    return out


def _bag_short(mem, q):
    """任务日志显示收集目标已满、背包里实际不够的：[(名字, 背包数, 要几个)]（服务器进度把银行里的也算上）。"""
    out = []
    for o in q.get("objectives_progress") or []:
        if o.get("type") != "collect" or not o.get("item"):
            continue
        need = int(o.get("need") or 0)
        h = _B._bag_count(mem, int(o["item"]))
        if need and h < need:
            out.append((o.get("name"), h, need))
    return out


def _maker_unused(mem, iid, name):
    """用户 2026-11-25「充分利用银行，用不到的生活技能材料要存银行」：这件材料归 mem 的专业用（矿 → 锻造、草 → 炼金、
    皮 → 制皮、附魔材料 → 附魔），但 mem 现在会的、没变灰、技能够得着的配方都不用它 → 存银行，等技能上来再取（bank_moves 会取）。
    不是 mem 的专业的材料照旧交给队里的制作者；布不在这里管（裁缝和急救都用，亚麻布按组数另存）；
    矿石（… Ore）在会采矿的人手上留着熔炼。"""
    cat = _B.MAT.category(name or "")
    prof = _B.MAKER_PROF.get(cat)
    if not prof or (cat == "ore" and name.endswith(" Ore") and "Mining" in (getattr(mem, "_skills", None) or set())):
        return False
    c = mem.__dict__.get("_maker_use")
    if not c or _B.time.time() - c[0] > 600:
        try:
            _cr = _B._crafting()
            sk = _B.P._prof_values(mem)
            use = {}
            for r in _cr.known(mem).values():
                if r["req"] <= sk.get(r["prof"], 0) < r["grey"]:
                    for i, _n in r["reagents"]:
                        use.setdefault(r["prof"], set()).add(i)
            c = (_B.time.time(), sk, use)
        except Exception:   # noqa: BLE001
            return False
        mem._maker_use = c
    _t, sk, use = c
    if prof not in sk:
        return False                                  # 不是自己的专业：照旧交给制作者
    return iid not in use.get(prof, set())


def _bank_maint(m, ent, info):
    """用户 2026-11-26「为啥银行里一直没存东西，垃圾和任务物品也没拿出来」：五个人的银行都 24/24 满（多是小蛋、野猪肋排、
    獠牙、蜘蛛腿这类白色烹饪材料），存东西全是「no room」；取垃圾只在 town_bank 一条路上、而且排在存之后。
    每次打开银行先做这件事（三条存银行的路都调用）：
      1. 取出垃圾：没人用得上的配方、用完的任务物品、灰色物品（_bank_junk），和要寄出的物品；
      2. 取出任务要收集的物品（手上任务还要的）；
      3. 银行满了：取出最占地方又最没用的白色烹饪材料（队里有人会做饭的才留，按「数量少的整组先取」），腾出 BANK_FREE_KEEP 格，
         取出来的在之后清包时照常卖掉；
      4. 买银行背包栏、把闲置的包放进去（_bank_bag_slots）。
    返回取出的组数。"""
    if not isinstance(info, dict):
        return 0
    items = info.get("items") or info.get("stored") or []
    cap = info.get("capacity") or info.get("slots_total") or 24
    qall = set()
    for y in _B._all_members():
        qall |= set(_B._quest_items(y))
    mo = mail_out_ids(m.name, "withdraw")
    take, why = [], {}
    for it in items:
        iid, nm = it.get("id"), it.get("name") or ""
        if not iid:
            continue
        if mo.get(iid, 0) > 0:
            take.append(iid); why[iid] = "要寄出"; mo[iid] -= 1
        elif nm in qall:
            take.append(iid); why[iid] = "任务要的"
        elif _bank_junk(m, iid, nm):
            take.append(iid); why[iid] = "垃圾"
    free = cap - len(items) + len(take)
    if free < _B.BANK_FREE_KEEP:
        cook = [it for it in items if it.get("id") not in take and _B._cook_raw(it.get("name") or "")]
        for it in sorted(cook, key=lambda it: it.get("count") or 1)[:_B.BANK_FREE_KEEP - free]:
            take.append(it["id"]); why[it["id"]] = "银行满了，白色烹饪材料拿出来卖"
    # 用户 2026-11-26「不能这么死板，如果银行满了，可以边取边存」：取一组（背包 −1 格、银行 +1 格）、存一组（背包 +1、银行 −1）
    # 交替进行，只要背包或银行有一个空格就能一直换下去；两边都满时先就地丢一件最不值钱的垃圾腾出 1 格
    bag_free = m.bag_items().get("slots_free", 0)
    bank_free = max(0, cap - len(items))
    mo_send = mail_out_ids(m.name)
    try:
        put = [i for i in _bank_surplus(m) if i not in mo_send and i not in take]
        # 用户 2026-11-28：生肉 / 蛋也存银行，但排在其它材料后面，并且存到只剩 BANK_FREE_KEEP 格就停，
        # 免得下次进银行又因为「银行满了」把它们取出来卖（来回存取）
        _nm = {it["id"]: it["name"] for it in m.bag_items().get("items", [])}
        _cook_put = [i for i in put if _B._cook_raw(_nm.get(i, ""))]
        _room = max(0, bank_free - len([i for i in put if i not in _cook_put]) - _B.BANK_FREE_KEEP)
        put = [i for i in put if i not in _cook_put] + _cook_put[:_room]
    except Exception:   # noqa: BLE001
        put = []
    if bag_free <= 0 and bank_free <= 0 and (take or put):
        try:
            bag_free += _B.field_drop_junk(m, want=1, why="背包和银行都满了，腾 1 格边取边存")
        except Exception:   # noqa: BLE001
            pass
    got, stored = [], []
    take_q, put_q = list(take), list(put)
    for _ in range(80):
        if take_q and bag_free > 0:
            iid = take_q.pop(0)
            r = m.a.call("withdraw", target=ent["id"], item=str(iid))
            if isinstance(r, dict) and r.get("error"):
                _B.log_every(m.a, "bankmaint_err", 300, f"[银行] 取出失败：{str(r.get('error'))[:80]}")
                take_q = []
                continue
            bag_free -= 1
            bank_free += 1
            nm = next((it.get("name") for it in items if it.get("id") == iid), iid)
            got.append(f"{nm}（{why[iid]}）")
            if why[iid] == "要寄出":
                mail_out_withdrawn(m.name, iid)
        elif put_q and bank_free > 0:
            iid = put_q.pop(0)
            r = m.a.call("deposit", target=ent["id"], item=str(iid))
            if isinstance(r, dict) and r.get("error"):
                if "no room" in str(r.get("error")).lower():
                    bank_free = 0
                else:
                    _B.log_every(m.a, "p620_dep", 300, f"[P620] [银行] 存仓失败 {iid}：{str(r.get('error'))[:60]}")   # P620：失败写明，不算存入
                continue
            bank_free -= 1
            bag_free += 1
            stored.append(iid)
        else:
            break
    if take_q:
        _B.log_every(m.a, "bankmaint_full", 600, f"[银行] 背包和银行都没空格了，还有 {len(take_q)} 组要取出的东西这次取不了")
    if got or stored:
        _B.log(m.a, f"[银行] 边取边存：取出 {len(got)} 组（{'、'.join(map(str, got))[:200]}），存入 {len(stored)} 组")
    try:
        _bank_bag_slots(m, ent, m.a.call("bank", target=ent["id"]) if got else info)
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "bankslot_err", 1800, f"[银行] 背包栏出错：{repr(ex)[:100]}")
    try:
        _B._crafting().remember_bank(m, m.a.call("bank", target=ent["id"]))
    except Exception:   # noqa: BLE001
        pass
    return len(got)


def _p620_carried(m, ids):
    """P620：_bank_maint 边取边存已经存走一部分，调用方在它之前算好的待存清单里那些件已不在背包，再存报 you aren't carrying
    that item、日志还写「存入 N 组」。按背包里现在实际的物品（id 出现几次算几件）过滤待存清单；出错原样返回。"""
    try:
        have = {}
        for it in m.bag_items().get("items", []):
            have[it["id"]] = have.get(it["id"], 0) + 1
        out = []
        for i in ids:
            if have.get(i, 0) > 0:
                have[i] -= 1
                out.append(i)
        if len(out) != len(list(ids)):
            _B.log_every(m.a, "p620", 300, f"[P620] 边取边存后待存 {len(list(ids))} 件里 {len(list(ids)) - len(out)} 件已不在背包，不再重复存")
        return out
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p620_err", 600, f"[P620] 核对背包出错：{repr(ex)[:80]}")
        return list(ids)


def _bank_bag_slots(m, ent, info):
    """在银行职员旁：银行背包栏没买到 BANK_SLOTS_OK 格就买（每格价格 ≤ BANK_SLOT_MAX_COST）；身上有闲置的包
    （没装备、不比身上最小的包大）就放进空着的银行背包栏。返回有没有改动。"""
    if not isinstance(info, dict):
        return False
    changed = False
    bought = info.get("bank_bag_slots") or 0
    _keep = lambda: _B.class_reserve(m) + _B.BANK_MONEY_KEEP   # noqa: E731
    while bought < _B.BANK_SLOTS_MAX:
        cost = info.get("next_slot_cost")
        # 用户 2026-11-28「根据财力」多买：前 2 格照旧（≤1 金），第 3 格起要买得起这一格 + 一个包 + 余钱
        if cost is None:
            break
        if bought >= _B.BANK_SLOTS_OK and m.bag_items().get("money", 0) < cost + _B.BANK_BAG_COST + _keep():
            break
        if bought < _B.BANK_SLOTS_OK and (cost > _B.BANK_SLOT_MAX_COST or m.bag_items().get("money", 0) < cost + _B.class_reserve(m)):
            break
        r = m.a.call("buy_bank_slot", target=ent["id"])
        if not (isinstance(r, dict) and r.get("ok")):
            _B.log_every(m.a, "bankslot_buy", 1800, f"[银行] 买银行背包栏失败：{str(r)[:100]}")
            break
        bought = r.get("bank_bag_slots") or bought + 1
        info["next_slot_cost"] = r.get("next_slot_cost")
        changed = True
        _B.log(m.a, f"[银行] 买了第 {bought} 格银行背包栏，花 {(r.get('paid') or cost) // 100} 银")
    # 用户 2026-11-29「多余的背包要放银行的背包扩展里面，优先最大的」：bank_bags 对空着的栏位也会列一条（没有 id），
    # 原来按 slot 全算「已用」，a1–a4 的第 1、2 格一直空着（a2 容量 32 = 24 + 第 3 格的 8，包里还有 5 个闲置 8 格包）。
    # 只把真的放了包（有 id / 格数）的栏位算已用
    used = {b.get("slot") for b in (info.get("bank_bags") or [])
            if isinstance(b, dict) and (b.get("id") or b.get("size") or b.get("slots")) and not b.get("empty")}
    free = [s for s in range(1, bought + 1) if s not in used]
    m._bank_slots_done = bought >= _B.BANK_SLOTS_OK and not free
    m._bank_bag_need = len(free) + max(0, _B.BANK_SLOTS_OK - bought)
    _nc = info.get("next_slot_cost")
    # 还能扩容：有空栏没放包，或下一格买得起 → P708 的「银行满了不去」冷却对这个人不算数
    m._bank_expand = bool(free) or (bought < _B.BANK_SLOTS_MAX and _nc is not None
                                    and m.bag_items().get("money", 0) >= _nc + _B.BANK_BAG_COST + _keep())
    if not free:
        return changed
    eq = m.a.call("equipment")
    worn = [_bag_size(b.get("id")) for b in ((eq.get("bags") or []) if isinstance(eq, dict) else []) if not b.get("empty") and b.get("id")]
    spare = [it for it in m.bag_items().get("items", []) if _bag_size(it["id"]) and (not worn or _bag_size(it["id"]) <= min(worn))]
    for s, it in zip(free, sorted(spare, key=lambda it: -_bag_size(it["id"]))):
        r = m.a.call("bank_equip_bag", target=ent["id"], bag=it["id"], slot=s)
        ok = isinstance(r, dict) and r.get("ok")
        _B.log(m.a, f"[银行] 把 {it['name']}（{_bag_size(it['id'])} 格）放进第 {s} 格银行背包栏：{'成功' if ok else str(r)[:80]}")
        changed = changed or bool(ok)
    left = free[len(spare):]
    if left and not getattr(m, "_p710_busy", False):
        try:
            m._p710_busy = True
            changed = _p710_fetch_bags(m, ent, len(left)) or changed
        except Exception as ex:   # noqa: BLE001
            _B.log_every(m.a, "p710_err", 1800, f"[P710] 买包出错：{repr(ex)[:100]}")
        finally:
            m._p710_busy = False
    return changed


def _p710_fetch_bags(m, ent, n):
    """P710（用户 2026-11-28「先买银行栏位扩容」）：银行背包栏空着、身上没有闲置的包 → 去银行旁边的包商人
    （BAG_NEAR_BANK 码内，暴风城是 Thurman Mullby）先清包腾格子，买 n 个包，再回银行职员放进去。
    11-28 前 a1-a4 两格栏位一直空着（容量 24），只有法师放了 Linen Bag（容量 36）。"""
    if any(int(it.get("id") or 0) in _B.P710_BAG_IDS for it in m.bag_items().get("items", [])):
        return _p710_place_bought(m, ent)          # 上次买了没放进去的（a3 18:02），先放
    bpos = ent.get("pos")
    if not bpos:
        return False
    vs = [(nm, p) for nm, p in bag_vendors(m.map) if _B.dist(bpos[:2], p[:2]) <= _B.BAG_NEAR_BANK]
    if not vs:
        _B.log_every(m.a, "p710_novendor", 3600, f"[P710] 银行背包栏空 {n} 格，{_B.BAG_NEAR_BANK} 码内没有包商人，下次路过再买")
        return False
    vname, vpos = min(vs, key=lambda t: _B.dist(bpos[:2], t[1][:2]))
    _B.log(m.a, f"[P710] 银行背包栏空 {n} 格，去 {vname} 买包")
    _B.goto(m.a, *vpos, tol=4)
    try:
        _B._sell_at_then_organize(m, vname)            # 先卖垃圾腾出放包的格子
    except Exception:   # noqa: BLE001
        pass
    if m.bag_items().get("slots_free", 0) < 1:
        _B.field_drop_junk(m, want=1, why="买银行背包栏用的包，腾 1 格")
    m._bank_bag_need = n
    got = _buy_bank_bags(m, vname)
    _B.goto(m.a, *bpos, tol=4)
    if not got:
        _B.log(m.a, f"[P710] 在 {vname} 没买到包（钱不够或背包没格子）")
        return False
    return _p710_place_bought(m, ent)


def _p710_place_bought(m, ent):
    """P710：专程买来的商人包直接放进空着的银行背包栏。_bank_bag_slots 只放「不比身上最小的包大」的闲置包，
    18:02 a3 买的 Heavy Brown Bag（10 格）比身上的包大，被当成该换上身的包，没放进去。"""
    info = m.a.call("bank", target=ent["id"])
    if not isinstance(info, dict):
        return False
    bought = info.get("bank_bag_slots") or 0
    used = {b.get("slot") for b in (info.get("bank_bags") or [])}
    free = [s for s in range(1, bought + 1) if s not in used]
    bags = [it for it in m.bag_items().get("items", []) if int(it.get("id") or 0) in _B.P710_BAG_IDS]
    ok_any = False
    for s, it in zip(free, sorted(bags, key=lambda it: -_bag_size(it["id"]))):
        r = m.a.call("bank_equip_bag", target=ent["id"], bag=it["id"], slot=s)
        ok = isinstance(r, dict) and r.get("ok")
        _B.log(m.a, f"[P710] 把买来的 {it['name']}（{_bag_size(it['id'])} 格）放进第 {s} 格银行背包栏：{'成功' if ok else str(r)[:80]}")
        ok_any = ok_any or bool(ok)
    left = len(free) - (1 if ok_any else 0) * min(len(free), len(bags))
    m._bank_expand = left > 0
    return ok_any


def _bank_surplus(mem):
    """多余、现在用不到的材料：只存材料类（trade_goods / reagent 等），不存装备、食物、任务物品。
    留在身上的：自己专业要用的生肉（会做饭）、要交给队友制作者的布/矿/草/皮/附魔材料（MAT.category 认得的）、
    裁缝粗线和布卷、炉石。"""
    import items as I
    keep = _B._quest_items(mem)
    _qreq = _B._quest_req_ids(mem.level or 1)
    cook = "Cooking" in (getattr(mem, "_skills", None) or set())
    out = []
    _bag = mem.bag_items().get("items", [])
    # 用户 2026-11-25「多余亚麻布存银行，留两组给法师」：09:20 法师 64/64，其中 11 组亚麻布（209 块），
    # 交 Underbelly Scales / Delivering Daffodils 放不下奖励。亚麻布身上只留最满的 LINEN_KEEP_STACKS 组，其余存银行
    _linen = sorted((it for it in _bag if it["name"] == "Linen Cloth"), key=lambda it: -(it.get("count") or 0))
    out += [it["id"] for it in _linen[_B.LINEN_KEEP_STACKS:]]
    for it in _bag:
        n = it["name"]
        if it["id"] in _qreq and not _B.MAT.category(n):
            continue                                   # 用户 2026-11-25「任务物品不要存到银行」
        _tf = _B.tool_family(n)
        if _tf == "Rod":
            out.append(it["id"])                       # 用户 2026-11-21：附魔棒存银行（附魔回城才做），不卖
            continue
        if _tf:
            continue                                   # 剥皮刀 / 矿锄 / 铁匠锤 / 鱼竿随身带，不存不卖
        if n in keep or n == "Hearthstone" or n.startswith("Conjured") or n in (_B.THREAD, "Bolt of Linen Cloth", "Bolt of Woolen Cloth"):
            continue
        inf = I.info(mem.a, it["id"]) or {}
        if inf.get("class") not in ("trade_goods", "reagent", "misc", "miscellaneous"):
            continue
        if _B.MAT.category(n) and not _maker_unused(mem, it["id"], n):
            continue                                   # 布/矿/草/皮/附魔：交给队里的制作者（制作者自己用不上的除外，见 _maker_unused）
        if any(w in n for w in ("Meat", "Rib", "Egg", "Flank", "Haunch", "Wing", "Leg", "Snout", "Fin", "Claw")):
            # 用户 2026-11-28「银行格子都没有充分利用，背包没有用上的东西占用的格子太多」：21:39 五人背包 28–36 格
            # 是生肉 / 蛋（圣骑士 Small Egg 8 组），银行只用了 15–20 / 32–44 格。bot 不做饭（crafting.CRAFT_PROFS 没有
            # Cooking），原来「留给厨师」的生肉只会越攒越多。改成：还有烹饪配方用得上（没对全队变灰）的存银行；
            # 一个配方都用不上的不存（_bank_junk 判垃圾，清包时卖掉）。任务要的（keep / _qreq）在上面已经跳过
            if _B._cook_useful(it["id"]):
                out.append(it["id"])
            continue
        if _bank_junk(mem, it["id"], n):
            continue                                   # 垃圾不存，清包时卖掉
        out.append(it["id"])
    return out


def _bank_via(m, party, bpos):
    """去银行能不能飞 / 炉石过去：返回 ("炉石", 说明) / ("飞行", 说明) / (None, "")。
    炉石：全队炉石都冷却好、炉石点比现在离银行近 HEARTH_GAIN_MIN 码以上、且炉石点离银行 ≤1000 码。
    飞行：全队开过的飞行点里，银行 BANK_FP_NEAR 码内有落地点、另有一个起飞点，折算后比走路省 FLY_MIN_SAVE_FAR 码。
    只做判断，真正的炉石 / 飞行仍由 at_npc → maybe_hearth → maybe_fly 执行。"""
    here = tuple(m.pos[:3])
    d_here = _B.dist(here, bpos)
    try:
        if party.home and not getattr(party, "_hearth_block", None) \
                and all(_B.hearth_left(party, x) <= 0 for x in party.members if _B._alive(x)) \
                and _B.time.time() - party.hearth_at >= _B.HEARTH_CD:
            d_home = _B.dist(party.home, bpos)
            if d_home <= 1000 and d_home <= d_here - _B.HEARTH_GAIN_MIN \
                    and (party.home_name not in _B.CAPITAL_INNS or d_home <= 400):
                return "炉石", f"炉石回 {party.home_name}，离银行 {round(d_home)} 码"
    except Exception:   # noqa: BLE001
        pass
    try:
        known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
        fms = [f for f in _B._FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
        here_f = lambda f: (f["x"], f["y"], f["z"])  # noqa: E731
        lands = [f for f in fms if _B.dist(here_f(f), bpos) <= _B.BANK_FP_NEAR]
        best = None
        for fb in lands:
            for fa in fms:
                if fa is fb:
                    continue
                cost = (_B.dist(here, here_f(fa)) + _B.dist(here_f(fb), bpos)) * _B.WALK_DETOUR \
                    + _B.dist(here_f(fa), here_f(fb)) * _B.FLY_COST
                if best is None or cost < best[0]:
                    best = (cost, fa, fb)
        if best and d_here * _B.WALK_DETOUR - best[0] >= _B.FLY_MIN_SAVE_FAR:
            return "飞行", f"{best[1]['npc']} → {best[2]['npc']}，落地后离银行 {round(_B.dist(here_f(best[2]), bpos))} 码"
    except Exception:   # noqa: BLE001
        pass
    return None, ""


def _bank_full_mark(holder):
    """P708：银行 no room → 内存和 bank_full.json 都记下时间。"""
    now = _B.time.time()
    holder._bank_full_t = now
    try:
        with open(_B.BANK_FULL_FILE + ".tmp", "w") as f:
            _B.json.dump({"full_t": now}, f)
        _B.os.replace(_B.BANK_FULL_FILE + ".tmp", _B.BANK_FULL_FILE)
    except Exception as ex:   # noqa: BLE001
        print(f"[P708] 写 bank_full.json 失败：{repr(ex)[:80]}")


def _bank_full_until(party):
    """P708：银行满的冷却结束时刻（0 = 没满）。60 分钟冷却；到期后若自「no room」以来没人进过银行
    （bank_memory 各人 t 都早于 full_t，没有新证据）就延长到 24 小时。shortcut: 用户买了仓位或有人取出东西时
    只在下次有人进银行后才发现，到时 remember_bank 刷新 t，延长自动失效。"""
    try:
        # P710（用户 2026-11-28「买银行栏位扩容，根据财力多买几个」）：还有人能扩容（空栏没放包 / 下一格买得起；
        # 重启后还没开过银行的按能扩容算），满了也照样去——到了先买栏位放包再存
        if any(getattr(x, "_bank_expand", True) for x in (getattr(party, "members", None) or [])):
            return 0
        ft = max(getattr(party, "_bank_full_t", 0) or 0,
                 (_B.json.load(open(_B.BANK_FULL_FILE)).get("full_t") or 0) if _B.os.path.exists(_B.BANK_FULL_FILE) else 0)
        if not ft:
            return 0
        party._bank_full_t = ft
        age = _B.time.time() - ft
        if age < 3600:
            return ft + 3600
        if age < 86400:
            mem = _B.json.load(open(_B.BANK_MEM)) if _B.os.path.exists(_B.BANK_MEM) else {}
            ts = [_B.time.mktime(_B.time.strptime(v["t"], "%Y-%m-%d %H:%M:%S")) for v in mem.values()
                  if isinstance(v, dict) and v.get("t")]
            if not ts or max(ts) <= ft:
                return ft + 86400
            # P708：失败的那趟也会刷新 t（16:16 空跑后 16:58 又全队飞去、仍 no room），所以 t 更新不算「有人腾出空位」。
            # 看占格数：有 used 记录的人全都 ≥ 容量-2 → 仍满，继续延长；有人没记录 / 有空位 → 放行
            full = [isinstance(v, dict) and v.get("used") is not None and v.get("capacity")
                    and int(v["used"]) >= int(v["capacity"]) - 2 for v in mem.values() if isinstance(v, dict)]
            if full and all(full):
                _B.log_every(party.members[0].a, "p708_still_full", 1800,
                          "[P708] 冷却到期但每个人的仓库占格仍 ≥ 容量-2，延长冷却，不全队空跑")
                return ft + 86400
    except Exception as ex:   # noqa: BLE001
        print(f"[P708] 读银行满标记失败：{repr(ex)[:80]}")
    return 0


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
        _B.log_every(self.a, f"mate_gear:{inf.get('name')}", 600,
                  f"{inf.get('name')} 更适合 {rec['m'].name}（{'能穿' if why == 'fit' else '快能穿'}），先不穿，交给队长分配")
        self._share_gear = True
        return True
    return False


def tank_set(m):
    """Best usable one-hand weapon and shield we own (bags + worn). Returns {slot: item}."""
    import items as I
    if m.cls not in _B.SET_CLASSES:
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


def _bag_size(iid):
    v = _B._BAGS.get(str(iid))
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
            _B.log(m.a, f"装上背包 {it['name']}（{_bag_size(it['id'])} 格）:", str(r)[:60])
            changed = True
            continue
        worn = [b for b in slots if not b.get("empty") and b.get("id")]
        small = min(worn, key=lambda b: _bag_size(b["id"]), default=None)
        if small and _bag_size(it["id"]) > _bag_size(small["id"]):
            # P423：以前不看 _empty_bag 的返回值，小包腾不空照样 unequip，每 30 秒失败一次（11:07–11:17 共 20+ 次）。
            # 现在：退避期内不试；先估算其它包的空位够不够装下小包里的东西，不够就退避 10 分钟；腾不空也退避。
            if _B.time.time() < getattr(m, "_bag_swap_block", 0):
                continue
            if not _can_swap_small_bag(m, small["id"]) or _empty_bag(m, small["id"]) is not True:
                m._bag_swap_block = _B.time.time() + 600
                m._bag_swap_fail = getattr(m, "_bag_swap_fail", 0) + 1
                _B.log_every(m.a, "bagswap", 600, f"[P423] 其它包的空位装不下 {small['id']} 号小包里的东西，换包退避 10 分钟（第 {m._bag_swap_fail} 次）")
                continue
            r = m.a.call("unequip_bag", bag=str(small["id"]))
            if not (isinstance(r, dict) and r.get("error")):
                m.a.call("equip", item=it["id"])
                _B.log(m.a, f"换上更大的背包 {it['name']}（{_bag_size(it['id'])} 格，换下 {_bag_size(small['id'])} 格）")
                changed = True
            else:
                m._bag_swap_block = _B.time.time() + 600
                _B.log_every(m.a, "bagswapfail", 600, f"[背包] 换包失败：{str(r.get('error'))[:80]}（退避 10 分钟）")
    return changed


def _can_swap_small_bag(m, small_id):
    """P423：小包里的物品（堆数）≤ 其它包的空位总数（主背包留 1 格给卸下的包）才有可能腾空。"""
    inv = m.a.call("inventory")
    cons = (inv.get("containers") if isinstance(inv, dict) else None) or []
    src = next((c for c in cons if c.get("id") == small_id and c.get("container") != "backpack"), None)
    if not src:
        return True
    free = 0
    for c in cons:
        if c is src:
            continue
        free += max(c.get("free", 0) - (1 if c.get("container") == "backpack" else 0), 0)
    return len(src.get("items") or []) <= free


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
                    _B.log(m.a, "[背包] 主背包满，腾不出一格放卸下的包，先不换")
                    return False
                m.a.call("move_item", item=str(it["id"]), destination=tgt["container"])
                continue
            return True
        others = [c for c in cons if c is not src and c["container"] != "backpack" and c.get("free", 0) > 0]
        others += [c for c in cons if c["container"] == "backpack" and c.get("free", 0) > 1]   # 背包留 1 格给卸下的包
        if not others:
            _B.log(m.a, "[背包] 别的包没空位，小包腾不空，先不换")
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
            _B.log(m.a, f"[背包] {it['name']} 挪不出小包（后面的包没空位），先不换")
            return False
        r = m.a.call("move_item", item=str(it["id"]), destination=dest["container"])
        if not (isinstance(r, dict) and r.get("ok")):
            _B.log(m.a, f"[背包] 挪 {it['name']} 失败：{str(r)[:80]}")
            return False
    return False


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
    _B.goto(x.a, *far["pos"], tol=2, timeout=45)
    return _box(r)


def mail_stash(m, party, solo_only=False):
    """用户 2026-11-25：背包 0 格、又有用不到的材料（_bank_surplus）的人，把材料寄给 STASH_TO 暂存（比专程飞暴风城存银行近得多）。
    满包的人自己离邮箱 ≤STASH_SOLO_R 码：他自己走过去寄（队伍在等人 / 跑尸时也照做）；
    否则队长离邮箱 ≤STASH_BOX_R 码时全队走过去（solo_only=True 时不做这一步）。"""
    # 用户 2026-11-27「不要把生活技能材料寄过来」：不再把材料寄给 Linainverse 暂存，满包的材料走银行（_bank_maint / group_bank）
    return False
    now = _B.time.time()
    if now - getattr(party, "_stash_t", 0) < _B.STASH_EVERY or now - getattr(party, "_stash_chk", 0) < _B.STASH_CHECK:
        return False
    party._stash_chk = now
    full = [x for x in party.members if _B._alive(x) and not x.st.get("combat")
            and x.bag_items().get("slots_free", 16) <= _B.STASH_FREE
            and x.bag_items().get("money", 0) >= _B.MAT.POSTAGE * 2 and _bank_surplus(x)]
    if not full:
        return False
    boxes = _B.MAT.mailboxes(m.map)
    if not boxes:
        return False
    solo = [x for x in full if _B.dist(x.pos, min(boxes, key=lambda q: _B.dist(x.pos, q))) <= _B.STASH_SOLO_R]
    b = min(boxes, key=lambda q: _B.dist(m.pos, q))
    if not solo and (solo_only or _B.dist(m.pos, b) > _B.STASH_BOX_R
                     or any(x.st.get("combat") for x in party.members)):
        return False
    party._stash_t = now
    got = party.grab_followers()
    try:
        if solo:
            full = solo
            _B.log(m.a, f"[暂存] {'、'.join(x.name for x in full)} 背包满了，离邮箱不到 {_B.STASH_SOLO_R} 码，自己过去把材料寄给 {_B.STASH_TO}")
            for x in full:
                bx = min(boxes, key=lambda q: _B.dist(x.pos, q))
                _B.goto(x.a, *bx, tol=3, timeout=60)
        else:
            _B.log(m.a, f"[暂存] {'、'.join(x.name for x in full)} 背包满了，全队去 {round(_B.dist(m.pos, b))} 码外的邮箱把材料寄给 {_B.STASH_TO}")
            party.gather(list(b))
        for x in full:
            box = _at_mailbox(x)
            if not box:
                _B.log(x.a, f"[暂存] 没走到邮箱旁（{[round(v) for v in x.pos]}），这次不寄")
                continue
            items = _bank_surplus(x)[:_B.STASH_MAX]          # 只寄材料（布 / 矿 / 宝石等用不到的），不寄装备
            names = {it["id"]: it["name"] for it in x.bag_items().get("items", [])}
            sent = 0
            for iid in items:
                if x.bag_items().get("money", 0) < _B.MAT.POSTAGE:
                    _B.log(x.a, "[暂存] 邮费不够，停止寄出")
                    break
                _n0 = _stash_n(x, iid)
                r = x.a.call("send_mail", target=box["id"], to=_B.STASH_TO, subject=f"暂存 {names.get(iid, iid)}",
                             body="背包满了，材料暂存", item=str(iid))
                # 07:37 法师寄 Linen Cloth：服务器返回 ok、item 为空，但那组布确实寄走了（空格 0 → 1）。
                # 回包的 item 名不可靠，按背包里这件物品的数量有没有减少判断
                if not (isinstance(r, dict) and r.get("ok") and _stash_n(x, iid) < _n0):
                    _B.log(x.a, f"[暂存] 寄 {names.get(iid, iid)} → {_B.STASH_TO} 失败：{str(r)[:120]}")
                    break
                sent += 1
            if sent:
                _B.log(x.a, f"[暂存] 寄给 {_B.STASH_TO} {sent} 组：{'、'.join(str(names.get(i, i)) for i in items[:sent])[:160]}，"
                         f"现在空 {x.bag_items().get('slots_free', 0)} 格")
            else:
                party._stash_t = now - _B.STASH_EVERY + 300     # 一组都没寄出：5 分钟后再试，不等 20 分钟
    finally:
        party.release(got)
    return True


def group_mail(m, party):
    """全队走到离队长最近的邮箱（数据库坐标），每人收一次信（不受收信间隔限制）。"""
    boxes = _B.MAT.mailboxes(m.map)
    if not boxes:
        _B.log(m.a, "[邮件] 这张地图上没有已知邮箱")
        return False
    b = min(boxes, key=lambda q: _B.dist(m.pos, q))
    _B.log(m.a, f"全队去邮箱收信（{round(_B.dist(m.pos, b))} 码，{_B.eta_txt(_B.dist(m.pos, b))}）")
    if _B.maybe_hearth(m, party, list(b)):
        m.status()
    got = party.grab_followers()
    try:
        party.gather(list(b))
        ts = [_B.threading.Thread(target=_B.MAT.mail_in, args=(x,), kwargs={"force": True}) for x in party.members]
        [t.start() for t in ts]
        [t.join() for t in ts]
    finally:
        party.release(got)
    return True


def read_control(party):
    """人工一次性指令：bot/control.json，例 {"repair_now": ["Linyeshthree"]}。
    队长每分钟读一次，把本队成员的指令应用上，然后从文件里删掉已处理的名字（文件空了就删掉）。"""
    if not _B._os.path.exists(_B.CONTROL):
        return
    try:
        c = _B._json.load(open(_B.CONTROL, encoding="utf-8"))
    except (OSError, ValueError):
        return
    names = {x.name: x for x in party.members}
    hit = [n for n in c.get("repair_now", []) if n in names]
    for n in hit:
        names[n]._repair_now = True
        _B.log(names[n].a, "[人工指令] 回城修理")
    # mail_now：列出的人里有本队成员，就全队去最近的邮箱收信（例：B 队还没收的 100 金）
    mhit = [n for n in c.get("mail_now", []) if n in names]
    if mhit:
        party._mail_now = True
        _B.log(party.leader.a, f"[人工指令] 全队去收邮件（{'/'.join(mhit)}）")
    if not hit and not mhit:
        return
    c["repair_now"] = [n for n in c.get("repair_now", []) if n not in names]
    c["mail_now"] = [n for n in c.get("mail_now", []) if n not in names]
    c = {k: v for k, v in c.items() if v}
    if c:
        _B._json.dump(c, open(_B.CONTROL, "w", encoding="utf-8"), ensure_ascii=False)
    else:
        _B._os.remove(_B.CONTROL)


def self_repair_first(m):
    """P262：21:38:59 Linyeshthree 报耐久不足，仍先「规划路线追上队长」，队长 21:40:09 才下令修理、21:42:31 才修好（3.5 分钟）；
    Linyeshfive 耐久 4% 一路追队，21:43:56 满血被 Defias Cutpurse 速杀。队员自己耐久 <15% / 有坏件（_repair_now），
    REPAIR_FIRST_R 码内有已知修理商时，不等队长，直接走过去修，修完再追队。每人 120 秒最多试一次。返回 True 表示用掉了这一 tick。"""
    now = _B.time.time()
    if not getattr(m, "_repair_now", False) or now - getattr(m, "_selfrep_t", 0) < 120 or m.st.get("combat"):
        return False
    if m.st.get("flying") or (m.status() or {}).get("flying"):
        return False
    m._selfrep_t = now
    reps = [(n, pos) for n, pos in _B.world.npcs_with_role(m.map, "vendor")
            if "repair" in (_B.world._mem["npcs"].get(f"{m.map}:{n}", {}).get("roles") or [])]
    # P292：耐久 <15% 时，修理商在 800 码内也先去修（原来只看 300 码，Linyeshfive 耐久 2–12% 仍追队 30 分钟连死）
    _rr = 800 if _B.durability_min(m) < 0.15 else _B.REPAIR_FIRST_R
    reps = [(n, pos) for n, pos in reps if _B.dist(m.pos, pos) <= _rr]
    if not reps:
        return False
    name, pos = min(reps, key=lambda v: _B.dist(m.pos, v[1]))
    _B.log(m.a, f"[P262] 装备耐久不足，修理商 {name} 只有 {round(_B.dist(m.pos, pos))} 码，不等队长下令，先自己去修再追队")
    z = pos[2] if len(pos) > 2 and pos[2] is not None else m.pos[2]
    _B.goto(m.a, pos[0], pos[1], z, tol=4, timeout=90, max_legs=4)
    ent = next((e for e in m.look(limit=60) if "repair" in (e.get("roles") or [])
                and e.get("distance", 99) <= 40), None)
    if not ent:
        _B.log(m.a, f"[P262] 到了 {name} 附近却没看到修理商")
        # P337：13:42 Seoman Griffith 没找到，13:44 才在 Gunther Weller 自己修好。换下一个最近的已知修理商再试一次
        _others = sorted(((_B.dist(m.pos, p2), n2, p2) for n2, p2 in reps if n2 != name), key=lambda v: v[0])
        if _others:
            _, name2, pos2 = _others[0]
            _B.log(m.a, f"[P337] 改去下一个修理商 {name2}（{round(_)} 码）")
            z2 = pos2[2] if len(pos2) > 2 and pos2[2] is not None else m.pos[2]
            _B.goto(m.a, pos2[0], pos2[1], z2, tol=4, timeout=90, max_legs=4)
            ent = next((e for e in m.look(limit=60) if "repair" in (e.get("roles") or [])
                        and e.get("distance", 99) <= 40), None)
        if not ent:
            return True
    if ent["distance"] > 4:
        _B.goto(m.a, *ent["pos"], tol=3.5, timeout=45)
    r = m.a.call("repair", target=ent["id"])
    if not (isinstance(r, dict) and r.get("error")):
        m._repair_now = False
        m._needs_repair = False
    _B.log(m.a, f"[P262] 修理装备 @ {ent['name']}:", str(r)[:80])
    return True


def repair_first(m, party):
    """P109 第 1 条：14:41 战士装备 <15%，修理商 Morhan Coppertongue 只有约 40 码，但「全队回城修理」要等全队，
    法师卡在 1600 码外，P108 的汇合逻辑把战士带出镇，14:48 满血被单只 10 级 Forest Lurker 打死。
    装备快坏 / 武器已坏的人（队长本人，或在队长 40 码内的队员）REPAIR_FIRST_R 码内有修理商：队长直接带过去修，
    修完再做别的（汇合、开怪）。同一队 3 分钟最多试一次。返回 True 表示这一 tick 用掉了。"""
    now = _B.time.time()
    if now - getattr(party, "_repfirst_t", 0) < 180 or any(x.st.get("combat") for x in party.members):
        return False
    def _xy(x):
        p = x.st.get("pos") or {}
        return (p.get("x", 0), p.get("y", 0)) if x is not m else m.pos
    broken = [x for x in party.members if getattr(x, "_repair_now", False)
              and (x.st.get("life") or {}).get("state") == "alive"
              and (x is m or _B.dist(m.pos, _xy(x)) <= 40)]
    for x in list(broken):
        # 2026-11-20 20:06：法师在 Thelsamar 已经修满，_repair_now 没清，全队到铁炉堡又转去修理、再飞回 Thelsamar
        if _B.durability_min(x, fresh=True) >= 0.999 and not getattr(x, "_dur_broken", 0):
            x._repair_now = False
            x._needs_repair = False
            broken.remove(x)
    if not broken:
        return False
    reps = [(n, pos) for n, pos in _B.world.npcs_with_role(m.map, "vendor")
            if "repair" in (_B.world._mem["npcs"].get(f"{m.map}:{n}", {}).get("roles") or [])]
    reps = [(n, pos) for n, pos in reps if min(_B.dist(_xy(x), pos) for x in broken) <= _B.REPAIR_FIRST_R]
    if not reps:
        return False
    party._repfirst_t = now
    name, pos = min(reps, key=lambda v: _B.dist(m.pos, v[1]))
    _B.log(m.a, f"[修理优先] {'/'.join(x.name for x in broken)} 装备快坏，修理商 {name} 只有 "
             f"{round(_B.dist(m.pos, pos))} 码，先去修，修完再汇合 / 开怪")
    got = party.grab_followers() if any(x is not m for x in broken) else []
    try:
        z = pos[2] if len(pos) > 2 and pos[2] is not None else m.pos[2]
        _B.goto(m.a, pos[0], pos[1], z, tol=4, timeout=120)
        for x in broken:
            if x is not m and _B.dist(_xy(x), pos) > 30:
                # 2026-11-20 20:02 / 20:07：只有队长走到修理商旁，掉在后面的法师 look 不到（>40 码），两次没修上
                x.status()
                _B.goto(x.a, pos[0], pos[1], z, tol=4, timeout=90, max_legs=4)
            ent = next((e for e in x.look(limit=60) if "repair" in (e.get("roles") or [])
                        and e.get("distance", 99) <= 40), None)
            if not ent:
                # P361 重开：17:13:45 Linyeshfive（活着）在 433 码外，47 秒后就报「到了…却没看到修理商」——goto 并没真走到。
                # 先量实际离商人的距离：>30 码就是没走到，再走一次（最多 2 次），仍没走到就保留修理标记等下一轮，不算「没看到」
                try:
                    x.status()
                except Exception:   # noqa: BLE001
                    pass
                _tries = 0
                while _B.dist(_xy(x), pos) > 30 and _tries < 2:
                    _tries += 1
                    _B.log(x.a, f"[P361] {x.name} 离修理商 {name} 还有 {round(_B.dist(_xy(x), pos))} 码，没走到，再走一次（{_tries}/2）")
                    _B.goto(x.a, pos[0], pos[1], z, tol=4, timeout=90, max_legs=4)
                    try:
                        x.status()
                    except Exception:   # noqa: BLE001
                        break
                if _B.dist(_xy(x), pos) > 30:
                    _B.log(x.a, f"[P361] {x.name} 仍离 {name} {round(_B.dist(_xy(x), pos))} 码，没走到，保留修理标记，不算没看到修理商")
                    continue
                ent = next((e for e in x.look(limit=60) if "repair" in (e.get("roles") or [])
                            and e.get("distance", 99) <= 40), None)
            if not ent:
                # P361：16:57:44 Linyeshfive 还是死亡状态（cast 报 CASTER_DEAD），队伍的缓存状态却是 alive，
                # 鬼魂身上 look 看不到商人。没看到时刷新一次状态：死了就别算「没看到修理商」，保留修理标记等复活
                try:
                    x.status()
                    _st = (x.st.get("life") or {}).get("state", "alive")
                except Exception:   # noqa: BLE001
                    _st = "alive"
                if _st != "alive":
                    _B.log(x.a, f"[P361] {x.name} 现在是 {_st}，没法修理，保留修理标记，复活后再修")
                    continue
                _B.log(x.a, f"[修理优先] 到了 {name} 附近却没看到修理商")
                continue
            if ent["distance"] > 4:
                _B.goto(x.a, *ent["pos"], tol=3.5, timeout=45)
            r = x.a.call("repair", target=ent["id"])
            if not (isinstance(r, dict) and r.get("error")):
                x._repair_now = False
                x._needs_repair = False
            _B.log(x.a, f"[修理优先] 修理装备 @ {ent['name']}:", str(r)[:80])
    finally:
        if got:
            party.release(got)
    if not any(getattr(x, "_repair_now", False) for x in party.members) \
            and not any(x.bag_items().get("slots_free", 16) <= 1 for x in party.members):
        party.cleanup = False                    # 只为修理才回城的：修完了，不再全队专程回城
        party.force_sell = False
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


def bag_vendors(map_id):
    """数据库里卖普通背包（bag_sizes.json 里的物品）的商人：[(名字, (x, y, z))]。"""
    if map_id not in _B._BAG_VENDORS:
        import sqlite3
        ids = ",".join(str(int(k)) for k, v in _B._BAGS.items() if v[1] == 0)   # 只要普通包
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT DISTINCT t.name, c.position_x, c.position_y, c.position_z FROM npc_vendor v "
                "JOIN creature_template t ON t.entry = v.entry JOIN creature c ON c.id = v.entry "
                f"WHERE v.item IN ({ids}) AND c.map = ?", (map_id,)).fetchall()
            _B._BAG_VENDORS[map_id] = [(r[0], (r[1], r[2], r[3])) for r in rows]
        except Exception:   # noqa: BLE001
            _B._BAG_VENDORS[map_id] = []
    return _B._BAG_VENDORS[map_id]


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


def vendor_bag_max(name):
    """这个商人卖的最大普通背包的格数。"""
    if name not in _B._VENDOR_BAGMAX:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            rows = db.execute("SELECT v.item FROM npc_vendor v JOIN creature_template t ON t.entry = v.entry "
                              "WHERE t.name = ?", (name,)).fetchall()
            _B._VENDOR_BAGMAX[name] = max((_bag_size(r[0]) for r in rows), default=0)
        except Exception:   # noqa: BLE001
            _B._VENDOR_BAGMAX[name] = 0
    return _B._VENDOR_BAGMAX[name]


def recipes_to_bank(x):
    """x 包里暂时没人能学的配方（专业等级都不够、没人有这个专业、或同一张有人已经拿着）：存银行。
    2026-11-25：没人用得上的（会这个专业的都学会了 / 没人有这个专业）不存，留在包里照常卖掉。"""
    out = []
    for it in x.bag_items().get("items", []):
        if _B.P._recipe_prof(it.get("name", "")) and not _B.recipe_learnable_now(it["id"], it["name"]) \
                and not _B.recipe_useless(it["id"], it["name"]):
            out.append(it["id"])
    return out


def recipes_from_bank(x):
    """x 银行快照里现在有人能学的配方：取出来（取出后 _recipe_member 自己学或交给能学的队友）。"""
    _crr = _B._crafting()
    names = _crr.bank_names(x)
    return [iid for iid in _crr.bank_mem(x) if _B.recipe_learnable_now(iid, names.get(iid, ""))]


def _mail_out_load():
    try:
        return _B._json.load(open(_B.MAIL_OUT, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _mail_out_save(d):
    if not any((v.get("send") or v.get("withdraw")) for v in (d.get("who") or {}).values()):
        try:
            _B._os.remove(_B.MAIL_OUT)
        except OSError:
            pass
        return
    tmp = _B.MAIL_OUT + ".tmp"
    _B._json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _B._os.replace(tmp, _B.MAIL_OUT)


def mail_out_ids(name, kind="send"):
    """这个人还要寄出 / 从银行取出的物品 id → 件数（bot/mail_out.json）。"""
    d = _mail_out_load() or {}
    return {int(k): v for k, v in ((d.get("who") or {}).get(name, {}).get(kind) or {}).items() if v > 0}


def mail_out_withdrawn(name, iid):
    d = _mail_out_load()
    if not d:
        return
    w = ((d.get("who") or {}).get(name) or {}).get("withdraw") or {}
    if w.get(str(iid), 0) > 0:
        w[str(iid)] -= 1
        if w[str(iid)] <= 0:
            w.pop(str(iid))
        _mail_out_save(d)


def _food_info(iid):
    """(类型 'food' / 'drink' / None, 需求等级, 是否法师造的)。classic.db：class 0 且 spellcategory 11 吃 / 59 喝，Flags&2 是造的。"""
    if iid not in _B._FOOD_INFO:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            r = db.execute("SELECT class, spellcategory_1, RequiredLevel, Flags FROM item_template WHERE entry=?", (iid,)).fetchone()
        except Exception:   # noqa: BLE001
            r = None
        kind = None
        if r and r[0] == 0 and r[1] in (11, 59):
            kind = "food" if r[1] == 11 else "drink"
        _B._FOOD_INFO[iid] = (kind, (r[2] or 0) if r else 0, bool(r and (r[3] or 0) & 2))
    return _B._FOOD_INFO[iid]


def food_surplus(x):
    """用户 2026-11-27「团队多余的食物也可以寄给 Linainverse」：每人留 FOOD_KEEP 组吃的、DRINK_KEEP 组喝的
    （等级高的、数量多的先留），其余的组寄出。法师造的（寄不了，也不占钱）和任务要收集的不算。返回 物品 id → 组数。"""
    lv = x.st.get("level_num") or 60
    quest = _B._quest_items(x)
    stacks = {"food": [], "drink": []}
    for it in x.bag_items().get("items", []):
        kind, req, conj = _food_info(it["id"])
        if not kind or conj or it.get("name") in quest:
            continue
        stacks[kind].append((req <= lv, req, it.get("count", 1), it["id"]))
    out = {}
    for kind, keep in (("food", _B.FOOD_KEEP), ("drink", _B.DRINK_KEEP)):
        for s in sorted(stacks[kind], reverse=True)[keep:]:
            out[s[3]] = out.get(s[3], 0) + 1
    return out


def mail_out(x, mail_r=40):
    """用户 2026-11-25「用不到的配方和背包寄给 Linainverse 这个玩家」：邮箱在 mail_r 码内时，把 mail_out.json 里这个人
    要寄的物品逐件寄出（一封信一件），寄成一件扣一件。收件人不存在 / 阵营不对之类的失败记一次就停（日志写原因，不反复寄）。
    2026-11-27：多余的食物（food_surplus）也一起寄，不用登记在 mail_out.json 里。"""
    d = _mail_out_load()
    if not d or d.get("error"):
        return 0
    want = mail_out_ids(x.name)
    try:
        food = food_surplus(x)
    except Exception as ex:   # noqa: BLE001
        food = {}
        _B.log_every(x.a, "food_sur_err", 600, f"[寄出] 算多余食物出错：{repr(ex)[:80]}")
    if not want and not food:
        return 0
    have = {}
    for it in x.bag_items().get("items", []):
        have[it["id"]] = have.get(it["id"], 0) + 1
    todo = [(iid, min(n, have.get(iid, 0))) for iid, n in want.items() if have.get(iid)]
    # 用户 2026-11-27「已经学会的配方可以寄过来」「不要把还没学会，技能不满足要求的配方寄过来」：
    # 配方只有在两队里有这个专业的人都已经学会时才寄；有人还没学会（技能不够、或能学）的留着，没人有这个专业的也不寄
    _nm = {it["id"]: it.get("name", "") for it in x.bag_items().get("items", [])}
    _keep = [iid for iid, _ in todo if _B.P._recipe_prof(_nm.get(iid, "")) and not _B._recipe_all_learned(iid, _nm.get(iid, ""))]
    if _keep:
        _B.log_every(x.a, "mail_keep_recipe", 1800, f"[寄出] 这些配方还有人没学会，先留着不寄："
                                                  f"{'、'.join(_nm.get(i, str(i)) for i in _keep)[:160]}")
        todo = [(iid, n) for iid, n in todo if iid not in _keep]
    todo += [(iid, n) for iid, n in food.items() if iid not in want]
    # P792：这个 iid 寄出过空信（item 为空）的 12 小时内不再寄，免得每个整点白扣 30 铜
    todo = [(iid, n) for iid, n in todo if _B._MAIL_EMPTY_UNTIL.get(iid, 0) <= _B.time.time()]
    if not todo:
        return 0
    box = _mailbox(x, mail_r)
    if not box or x.bag_items().get("money", 0) < _B.MAT.POSTAGE * 2:
        return 0
    _B.goto(x.a, *box["pos"], tol=3)
    # P721：goto 被战斗/拾取打断没走到邮箱旁就 send_mail，服务端返回 not at a mailbox；走完复核距离，没到就不寄
    if not _mailbox(x, 5):
        _B.log_every(x.a, "p721", 600, f"[P721] {x.name} 没走到邮箱旁（{[round(v) for v in x.pos]}），这次不寄")
        return 0
    # P818：走到邮箱这段时间里，这件物品可能已被装备（equip_bags 装上包）或挪走，寄出时报 you aren't carrying that item，
    # 而空信 / 重寄已扣了 30 铜。到邮箱旁再读一次背包，只寄现在还在背包格里的（按各包的 items，装备栏里的包本身不算）。
    try:
        _inv = x.a.call("inventory")
        _cons = (_inv.get("containers") if isinstance(_inv, dict) else None) or []
        if _cons:
            _now = {}
            for c in _cons:
                for it in c.get("items") or []:
                    _now[it["id"]] = _now.get(it["id"], 0) + 1
        else:
            _now = {}
            for it in (_inv.get("items") if isinstance(_inv, dict) else None) or []:
                _now[it["id"]] = _now.get(it["id"], 0) + 1
        _gone = [iid for iid, _ in todo if not _now.get(iid)]
        if _gone:
            _B.log_every(x.a, "p818_gone", 600, f"[P818] {x.name} 到邮箱旁复核：{_gone} 已不在背包格里（可能已装备），不寄")
        todo = [(iid, min(n, _now[iid])) for iid, n in todo if _now.get(iid)]
        if not todo:
            return 0
    except Exception as ex:   # noqa: BLE001
        _B.log_every(x.a, "p818_err", 600, f"[P818] 到邮箱旁复核背包出错：{repr(ex)[:80]}")
    names = {it["id"]: it["name"] for it in x.bag_items().get("items", [])}
    sent = 0
    for iid, n in todo:
        for _ in range(n):
            r = x.a.call("send_mail", target=box["id"], to=d["to"], subject=f"{names.get(iid, iid)}",
                         body="用不到的配方 / 背包", item=str(iid))
            ok = _B.MAT.mail_ok(r)
            if not ok and isinstance(r, dict) and r.get("ok") and not r.get("item") and not r.get("error"):
                # P792：按 id 寄出空信（物品没附上，已扣 30 铜）：试一次按物品名；仍为空就把这个 iid 冷却 12 小时并记工具返回原文
                try:
                    r2 = x.a.call("send_mail", target=box["id"], to=d["to"], subject=f"{names.get(iid, iid)}",
                                  body="用不到的配方 / 背包", item=str(names.get(iid, iid)))
                    _B.log(x.a, f"[P792] {names.get(iid, iid)} 按 id 寄出空信，改按名字重寄：{str(r2)[:120]}")
                    r = r2
                    ok = _B.MAT.mail_ok(r)
                except Exception as ex:   # noqa: BLE001
                    _B.log_every(x.a, "p792_err", 600, f"[P792] 按名字重寄出错：{repr(ex)[:80]}")
                if not ok and isinstance(r, dict) and r.get("ok") and not r.get("item"):
                    _B._MAIL_EMPTY_UNTIL[iid] = _B.time.time() + 12 * 3600
                    _B.log(x.a, f"[P792] {names.get(iid, iid)}(id {iid}) 寄出仍是空信，12 小时内不再寄；工具返回原文：{str(r)[:200]}")
            _B.log(x.a, f"[寄出] {names.get(iid, iid)} → {d['to']}：{'成功' if ok else str(r)[:120]}")
            if not ok and "aren't carrying" in str(r):
                # P818：物品不在背包格里（已装备），这个 iid 2 小时内不再选，免得每次都扣邮费
                _B._MAIL_EMPTY_UNTIL[iid] = _B.time.time() + 2 * 3600
                _B.log(x.a, f"[P818] {names.get(iid, iid)}(id {iid}) 不在背包格里，2 小时内不再寄")
            if not ok:
                if any(w in str(r).lower() for w in ("not found", "no such", "faction", "unknown", "recipient")):
                    d["error"] = f"{_B.time.strftime('%H:%M:%S')} 寄给 {d['to']} 失败：{str(r)[:120]}"
                    _mail_out_save(d)
                return sent
            sent += 1
            s = d["who"][x.name]["send"]
            if str(iid) not in s:          # 多余食物：不在登记表里，不用扣
                continue
            s[str(iid)] -= 1
            if s[str(iid)] <= 0:
                s.pop(str(iid))
            _mail_out_save(d)
            d = _mail_out_load() or d
    return sent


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
    if not empty:
        # P423：没有空槽就要换下最小的包，先确认装得下，装不下不买（11:07 两人各花 9 金买了换不上）
        if _B.time.time() < getattr(mem, "_bag_swap_block", 0):
            return False
        small = min((b for b in slots if not b.get("empty") and b.get("id")), key=lambda b: _bag_size(b["id"]))
        if not _can_swap_small_bag(mem, small["id"]):
            mem._bag_swap_block = _B.time.time() + 600
            _B.log_every(mem.a, "bagbuy_noroom", 1800, "[P423] 其它包的空位装不下最小包里的东西，先不买新包（先清包）")
            return False
    money = mem.bag_items().get("money", 0)
    # 用户 2026-11-25「这种低性价比的操作，以后要先询问我」：11-19 战士、法师各花 40 金买 4 个 Huge Brown Sack（12 格，10 金），
    # 另外三人在别的商人那里只花 8 金买了 Heavy Brown Bag（10 格，2 金）。按「每格单价」挑：先选单价在 ASK_SLOT_COPPER 以内、
    # 格数最多的；只有贵的就不自动买，写进 bot/approvals.json 等用户批准（批准过的照买）
    cheap = [(gg, ss) for gg, ss in bags if (gg.get("price") or 0) <= ss * _B.ASK_SLOT_COPPER and (gg.get("price") or 0) <= _B.ASK_PRICE
             and (empty or ss > min(worn))]
    if cheap:
        g, size = cheap[0]
    elif not _B.approved(mem, f"bag:{g.get('id')}", f"买背包 {g.get('name')}（{size} 格）", g.get("price") or 0,
                      f"每格 {round((g.get('price') or 0) / max(1, size) / 100, 1)} 银，超过 {_B.ASK_SLOT_COPPER // 100} 银 / 格"
                      f"（Heavy Brown Bag 10 格 2 金 = 20 银 / 格）"):
        return False
    price = g.get("price") or 0
    reserve = _B.class_reserve(mem)
    if money - price < reserve:
        _B.log_every(mem.a, "bagbuy", 1800, f"想买 {g.get('name')}（{size} 格，{price} 铜），"
                  f"但要留 {reserve} 铜学技能，现有 {money} 铜")
        return False
    r = mem.a.call("buy", target=ent["id"], item=g["id"])
    ok = not (isinstance(r, dict) and r.get("error"))
    if not ok and "range" in str(r).lower() and ent.get("pos"):
        # P36：离商人太远买不了（战士 00:04 Pithwick）：走到 3 码内再试一次
        _B.goto(mem.a, *ent["pos"], tol=2.5, timeout=30)
        r = mem.a.call("buy", target=ent["id"], item=g["id"])
        ok = not (isinstance(r, dict) and r.get("error"))
    _B.log(mem.a, f"买背包 {g.get('name')}（{size} 格，{price} 铜）@ {ent.get('name')}:", "OK" if ok else str(r)[:80])
    if ok:
        equip_bags(mem)
    return ok


def buy_thread(mem, ent):
    """裁缝在商人处：会做包（Linen Bag / Woolen Bag）就按手上的布能做几个包，补够粗线（每个包 3 根）。"""
    known = {s.get("name") for s in mem.spells()}
    recipes = [r for r in _B.BAG_RECIPES if r in known]
    if not recipes:
        return False
    items = mem.bag_items().get("items", [])
    have = lambda n: sum(i["count"] for i in items if i["name"] == n)  # noqa: E731
    bolt, cloth = _B.BAG_RECIPES[recipes[-1]]
    bags = (have(bolt) + have(cloth) // 2) // 3
    need = bags * 3 - have(_B.THREAD)
    if need <= 0:
        return False
    goods = mem.a.call("list_goods", target=ent["id"])
    goods = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
    g = next((g for g in goods if g.get("name") == _B.THREAD), None)
    if not g:
        return False
    r = mem.a.call("buy", target=ent["id"], item=g["id"], count=need)
    _B.log(mem.a, f"[裁缝] 买 {need} 根 {_B.THREAD}（够做 {bags} 个包）:", str(r)[:60])
    return not (isinstance(r, dict) and r.get("error"))


def mail_bags(m, party):
    """本队人人都有包后，还多出来的包（裁缝做的）寄给另一队背包栏有空位的人；旁边要有邮箱。"""
    others = [x for p in _B._PARTY_OF_LEADER.values() if p is not party for x in p.members]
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
            if x.bag_items().get("money", 0) < _B.MAT.POSTAGE:
                return sent
            _B.goto(x.a, *box["pos"], tol=3)
            if not _mailbox(x, 5):          # P721：没走到邮箱旁就不寄
                _B.log_every(x.a, "p721", 600, f"[P721] {x.name} 没走到邮箱旁，背包这次不寄")
                return sent
            r = x.a.call("send_mail", target=box["id"], to=y.name, subject=f"背包 {it['name']}",
                         body="裁缝做的包，收到后自动装上", item=str(it["id"]))
            ok = _B.MAT.mail_ok(r)
            _B.log(x.a, f"[背包] 邮寄 {it['name']} → {y.name}（另一队）:", "OK" if ok else str(r)[:80])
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
                    _B.log(m.a, f"[背包] {it['name']} {x.name} → {y.name}")
                    equip_bags(y)


def _hostile_density(map_id, pt, r=80, min_lv=1):
    """P168：pt 周围 r 码内敌对（非友方阵营、无 NPC 功能、非稀有）怪的 DB 刷新点数。
    creature.id 为 0 的刷新点实体在 creature_spawn_entry 里（Murloc 村的 17 只就是这种，_overcap_near 看不到），
    这里两边都查。按 10 码格子缓存。"""
    key = ("dens", map_id, round(pt[0] / 10), round(pt[1] / 10), r, min_lv)
    if key not in _B._OVERCAP_CACHE:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT c.position_x, c.position_y FROM creature c "
                "LEFT JOIN (SELECT guid, MIN(entry) AS entry FROM creature_spawn_entry GROUP BY guid) se ON se.guid = c.guid "
                "JOIN creature_template t ON t.entry = COALESCE(NULLIF(c.id, 0), se.entry) "
                f"WHERE c.map = ? AND t.MinLevel >= ? AND t.Rank NOT IN (2, 4) AND t.NpcFlags = 0 "
                f"AND t.Faction NOT IN ({_B._FRIENDLY_SQL}) "
                "AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ?",
                (map_id, min_lv, pt[0] - r, pt[0] + r, pt[1] - r, pt[1] + r)).fetchall()
            _B._OVERCAP_CACHE[key] = sum(1 for x, y in rows if (x - pt[0]) ** 2 + (y - pt[1]) ** 2 <= r * r)
        except Exception:   # noqa: BLE001
            _B._OVERCAP_CACHE[key] = 0
    return _B._OVERCAP_CACHE[key]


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
    if not box or x.bag_items().get("money", 0) < _B.MAT.POSTAGE:
        import items as I
        I.reserve(it["id"], to)           # 小问题（第 30 轮）：留着寄，不分给别人、清包不卖
        _B.log_every(x.a, f"gear_mail:{it['id']}:{to}", 1800, f"[装备] {it['name']} {why}，下次顺路经过邮箱时寄给 {to}")
        return False
    _B.goto(x.a, *box["pos"], tol=3)
    if not _mailbox(x, 5):                  # P721：没走到邮箱旁就不寄
        _B.log_every(x.a, "p721", 600, f"[P721] {x.name} 没走到邮箱旁，装备这次不寄")
        return False
    r = x.a.call("send_mail", target=box["id"], to=to, subject=f"装备 {it['name']}", body=why, item=str(it["id"]))
    ok = _B.MAT.mail_ok(r)
    _B.log(x.a, f"[装备] 邮寄 {it['name']} → {to}（{why}）：{'成功' if ok else str(r)[:100]}")
    if ok:
        import items as I
        I._RESERVED.pop(it["id"], None)
    if not ok and "soulbound" in str(r).lower():
        import items as I
        I.mark_bound(x.name, it["id"])    # 小问题：服务器回 soulbound 就记成已绑定，不再分配 / 交易
    return ok


def _still_in_bag(x, iid):
    try:
        return any(i.get("id") == iid for i in x.bag_items().get("items", []))
    except Exception:   # noqa: BLE001
        return False


def _gear_member(x, party, mail_r=40):
    """x 包里自己和队友都穿不了的可交易装备：另一队有人能穿（含 ≤2 级后能穿）就寄给他；
    两队都没人能穿的绿装及以上交给附魔师分解。同队的分配仍由 distribute_gear 做。"""
    import items as I
    others = [y for p in _B._PARTY_OF_LEADER.values() if p is not party for y in p.members]
    ench = next((y for y in _B._all_members() if y.name == _B.ENCHANTER), None)
    eqs = {}
    did = False
    worn = {v.get("id") for v in (x.a.call("equipment").get("slots") or {}).values()}
    for it in x.bag_items().get("items", []):
        inf = I.info(x.a, it["id"])
        if not I.is_equipment(inf) or inf.get("stackable") or it["id"] in worn:
            continue
        if str(it["id"]) in _B._PROF_TOOLS_IDS or inf.get("bind") == "quest" or I.is_bound(x.name, it["id"], inf):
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
        if _B.time.time() < _B._DE_COOLDOWN.get((x.name, it["id"]), 0):
            continue                                        # P310：交易没把它交出去（已绑定），30 分钟内不再交
        if ench in party.members:
            if party.hold:                                  # 全队办事中：锁在队长手里，办完后统一交易
                q = party.__dict__.setdefault("_de_queue", [])
                if not any(g is x and i == it["id"] for g, i, _ in q):
                    q.append((x, it["id"], it["name"]))
                continue
            ok = _B._actions.trade(x, ench, [it["id"]])
            if ok and _still_in_bag(x, it["id"]):
                ok = False
                _B._DE_COOLDOWN[(x.name, it["id"])] = _B.time.time() + 1800
                _B.log(x.a, f"[P310] {it['name']} 交易后还在包里（已绑定），30 分钟内不再交给附魔师")
            _B.log(x.a, f"[装备] {it['name']} 两队都穿不了，交给附魔师 {ench.name} 分解：{'成功' if ok else '失败'}")
            did = did or ok
        else:
            did = _mail_item(x, ench.name, it, "两队都穿不了，交给附魔师分解", mail_r) or did
    if x is ench:
        _B._disenchant_pending(x, eqs)
    return did


def enchant_gear(x, party):
    """附魔师在城镇时：按 enchant_plan 给队友的高价值装备上附魔。接口不支持对物品施法时只记录计划。"""
    if x.name != _B.ENCHANTER:
        return
    plan = _B.enchant_plan(x)
    if not plan:
        return
    if not _B.ITEM_SPELL_API:
        _B.log_every(x.a, "ench_plan", 3600, "[附魔] 可做（等 MCP 支持对物品施法）：" +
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
        if x.__dict__.get("_ench_notool", {}).get(spell, 0) > _B.time.time():     # P338：缺附魔棒的附魔不再开交易窗口去试
            continue
        done.add((who, slot, iname, spell))               # 成功失败都只试一次，失败原因写日志
        try:
            _B._enchant_mate(x, y, slot, iname, spell)
        except Exception as ex:   # noqa: BLE001
            _B.log(x.a, f"[附魔] 给 {who} 的 {iname} 附魔出错：{repr(ex)[:100]}")
    for who, slot, iname, spell in mine:
        if x.st.get("combat"):
            return
        sp = x.spell(spell) or {}
        if not sp.get("id"):
            continue
        # P326：缺工具（code 120，如 Arcane Rod）的配方 60 分钟内不再试
        _nt = x.__dict__.setdefault("_ench_notool", {})
        if _nt.get(spell, 0) > _B.time.time():
            continue
        r = x.a.call("cast", spell=sp["id"], item_slot=slot)
        done.add((slot, iname, spell))                       # 成功失败都只试一次，失败原因写日志
        if not (isinstance(r, dict) and r.get("ok")):
            if "code 120" in str(r) or "required tool" in str(r):
                _nt[spell] = _B.time.time() + 3600
            _B._ench_noreagent(x, spell, r)                     # P742
            _B.log(x.a, f"[附魔] {iname} ← {spell}：做不了 {str(r)[:100]}")
            continue
        _B.time.sleep((r.get("cast_ms") or 5000) / 1000 + 1.0)
        _B.log(x.a, f"[附魔] {iname} ← {spell}：已施放")


def _bag_group(it):
    n = it.get("name", "")
    c = _B._ITEM_CLASS.get(str(it.get("id")))
    if n == "Hearthstone" or str(it.get("id")) in _B._PROF_TOOLS_IDS or c in (0, 12) or n.startswith("Conjured"):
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
    for g in _B._ORDER:
        for iid, its in ids.items():
            if _bag_group(its[0]) != g:
                continue
            while ci < len(order) - 1 and used + len(its) > size[order[ci]]:
                ci, used = ci + 1, 0
            want[iid] = order[ci]
            used += len(its)
    return want


def organize_bags(x, force=False):
    if not force and _B.time.time() - getattr(x, "_org_t", 0) < _B.ORGANIZE_EVERY:
        return 0
    x._org_t = _B.time.time()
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
            if free.get(tgt, 0) <= 0 or moved >= _B.ORGANIZE_MAX:
                continue
            r = x.a.call("move_item", item=str(iid), destination=tgt)
            if isinstance(r, dict) and r.get("ok"):
                free[tgt] -= 1
                moved += 1
                step += 1
        if not step or moved >= _B.ORGANIZE_MAX:
            break
    if moved:
        _B.log(x.a, f"[背包] 卖完东西整理背包：移动 {moved} 组（主背包放常用品，其后依次是材料、装备、其他）")
    return moved


def sell_extra_tools(x, vendor_name):
    """用户 2026-11-20：每类专业工具只留 1 个、留品质最高的（比如更高级的鱼竿），多的卖掉。
    品质相同比物品等级。sell 一次只卖一件（一个栈），所以多余几件就调几次。"""
    import items as I
    inv = x.bag_items().get("items", [])
    fam = {}
    for it in inv:
        f = _B.tool_family(it["name"])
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
        _B.log(x.a, f"[背包] 专业工具每类只留品质最高的 1 个：卖掉多余的 {n} 件（{'、'.join(sorted({it['name'] for it in extra}))}）")
    return n


def buy_healing_potions(mem, vendor_name, _detour=True):
    """P487：23:34 团灭时五人包里都没有治疗药水（各有 58–84 万铜，补给逻辑一直没有触发）。
    攻略数据：classic.db npc_vendor 里 Lesser Healing Potion（858）18 个商人、Healing Potion（929，需 12 级）11 个商人卖；
    绷带商人不卖（只能用布做，bandage_upkeep 管）。到商人处时包里治疗药水 <3 瓶就补到 3 瓶，买完还留得下 class_reserve。
    P765：这个商人不卖药水 / 缺货 / 不是商人时，_detour=True 就转去附近的药水商人（potion_stop），买完走回来。"""
    ent = next((e for e in mem.look(limit=40) if e["name"] == vendor_name), None)
    if not ent or "vendor" not in (ent.get("roles") or []):
        return _B.potion_stop(mem, f"清包@{vendor_name}", back=True) if _detour else 0   # P765
    have = _potion_count(mem)
    need = _B.P487_POTION_TARGET - have
    if need <= 0:
        return 0
    goods = mem.a.call("list_goods", target=ent["id"])
    goods = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
    # 优先 Healing Potion（需 12 级），其次 Lesser；Minor 太弱不买
    order = ("Healing Potion", "Lesser Healing Potion")
    if (mem.level or 1) < 12:
        order = ("Lesser Healing Potion",)
    # P765：限量的 Healing Potion 缺货时接着试同一商人的 Lesser（原来只取第一种，缺货就 return）
    gs = [g for n in order for g in goods if g.get("name") == n]
    if not gs:
        return _B.potion_stop(mem, f"清包@{vendor_name}", back=True) if _detour else 0   # P765：杂货商不卖药水
    money = mem.bag_items().get("money", 0)
    reserve = _B.class_reserve(mem)
    for g in gs:
        price = g.get("price") or 0
        n = min(need, max(0, (money - reserve) // price) if price else 0)
        if n <= 0:
            return 0
        r = mem.a.call("buy", target=ent["id"], item=g["id"], count=n)
        ok = not (isinstance(r, dict) and r.get("error"))
        _B.log(mem.a, f"[P487] 补 {n} 瓶 {g.get('name')}（{price} 铜/瓶，原有 {have}）@ {vendor_name}:", "OK" if ok else str(r)[:80])
        if ok:
            return n
        if "out of stock" in str(r).lower():           # P765：限量缺货，这个商人 30 分钟内不再试
            _B._P765_OOS[vendor_name] = _B.time.time()
            _B.log(mem.a, f"[P765] {vendor_name} 的 {g.get('name')} 缺货，{_B.P765_OOS_S // 60} 分钟内不再来这里买")
            continue
        return 0
    return _B.potion_stop(mem, f"缺货@{vendor_name}", back=True) if _detour else 0   # P765


def _potion_count(mem):
    return sum(i["count"] for i in mem.bag_items().get("items", []) if "Healing Potion" in i["name"])


def potion_vendors(map_id):
    """P765：classic.db 里卖 Lesser Healing Potion（858）/ Healing Potion（929）的商人：[(名字, (x, y, z), 物品, 限量数)]。"""
    if map_id not in _B._P765_VENDORS:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT t.name, c.position_x, c.position_y, c.position_z, v.item, v.maxcount FROM npc_vendor v "
                "JOIN creature_template t ON t.entry = v.entry JOIN creature c ON c.id = v.entry "
                "WHERE v.item IN (858, 929) AND c.map = ?", (map_id,)).fetchall()
            _B._P765_VENDORS[map_id] = [(r[0], (r[1], r[2], r[3]), r[4], r[5] or 0) for r in rows]
        except Exception:   # noqa: BLE001
            _B._P765_VENDORS[map_id] = []
    return _B._P765_VENDORS[map_id]


def _session_trade(giver, receiver, items):
    """2026-11-26 09:28：练裁缝在 at_npc 里跑，队员的锁被队长线程拿着（grab_followers），队长线程自己也拿着队长的锁，
    actions.trade 再去拿锁等 20 秒超时，衬衣一件都没交易出去。全队被接管时（party.hold）直接交易，不再拿锁。"""
    party = getattr(giver, "_party", None)
    if party is not None and party.hold:
        return _B._actions._trade(giver, receiver, items)
    return _B._actions.trade(giver, receiver, items)


def _sell_extra_junk(self, vendor_name):
    """用户 2026-11-25「银行里的配方要记得拿出来用掉，垃圾卖掉」：从银行取出来的没人用得上的配方（会这个专业的都学会了）
    和做完 / 放弃的任务留下的任务物品，原来清包规则不算垃圾（配方、白色物品都留），取出来又被存回去。
    这里补上：没人用得上的配方卖掉；任何人在做的任务都不要的任务物品卖掉，卖不掉（0 价）的直接丢掉。"""
    import items as I
    need = set()
    for y in _B._all_members():
        need |= set(_B._quest_items(y))
    sell, gone = [], []
    _mo = mail_out_ids(self.name)
    for it in self.bag_items().get("items", []):
        if it["id"] in _mo:
            continue                                  # 要寄给 Linainverse 的，不卖
        nm = it.get("name") or ""
        inf = I.info(self.a, it["id"]) or {}
        if _B.P._recipe_prof(nm):
            if _B.recipe_useless(it["id"], nm):
                sell.append(it)
        elif inf.get("class") == "quest" and nm not in need and _B._quest_item_done(self, it["id"]):
            (sell if (inf.get("sell_price") or 0) > 0 else gone).append(it)
        elif _B._cook_raw(nm) and nm not in need and _bank_junk(self, it["id"], nm):
            sell.append(it)                           # 用户 2026-11-29：没有配方用得上的生肉卖掉
    if sell:
        ent = next((e for e in self.look(limit=40) if e["name"] == vendor_name), None)
        if ent:
            r = self.a.call("batch_sell", target=ent["id"], items=[it["id"] for it in sell])
            _B.log(self.a, f"[清包] 卖掉没人用得上的配方 / 用不到的任务物品：{'、'.join(it['name'] for it in sell)}",
                str(r.get("money_after", r) if isinstance(r, dict) else r)[:60])
    for it in gone:
        r = self.a.call("destroy_item", item=it["id"], count=it.get("count") or 1)
        if isinstance(r, dict) and r.get("ok"):
            _B.log(self.a, f"[清包] 丢掉用不到的任务物品 {it['name']}（卖不掉）")


def _buy_bank_bags(self, vendor_name):
    """银行背包栏空着（_bank_bag_need，开银行时算的；没开过按 BANK_SLOTS_OK）、身上又没有闲置的包：在这个商人买便宜的包
    （每格 ≤ ASK_SLOT_COPPER、单价 ≤ ASK_PRICE，按用户「买背包属于低性价比要先问」的线，便宜的不用问），下次开银行放进去。"""
    need = getattr(self, "_bank_bag_need", None)
    need = _B.BANK_SLOTS_OK if need is None else need
    spare = sum(1 for it in self.bag_items().get("items", []) if _bag_size(it["id"]))
    n = need - spare
    if n <= 0 or self.bag_items().get("slots_free", 0) < 1:
        return 0
    ent = next((e for e in self.look(limit=40) if e.get("name") == vendor_name), None)
    if not ent:
        return 0
    g = self.a.call("list_goods", target=ent["id"])
    goods = (g.get("items") or g.get("goods") or []) if isinstance(g, dict) else []
    bags = [(x, _bag_size(x.get("id"))) for x in goods if _bag_size(x.get("id"))]
    bags = [(x, s) for x, s in bags if (x.get("price") or 0) <= s * _B.ASK_SLOT_COPPER and (x.get("price") or 0) <= _B.ASK_PRICE]
    if not bags:
        return 0
    x, s = max(bags, key=lambda t: (t[1], -(t[0].get("price") or 0)))
    bought = 0
    for _ in range(n):
        if self.bag_items().get("money", 0) - (x.get("price") or 0) < _B.class_reserve(self):
            break
        r = self.a.call("buy", target=ent["id"], item=x["id"])
        if isinstance(r, dict) and r.get("error"):
            break
        bought += 1
    if bought:
        _B.log(self.a, f"[银行] 买了 {bought} 个 {x.get('name')}（{s} 格，每个 {(x.get('price') or 0) // 100} 银）放银行背包栏用")
    return bought


def _npcf_txt(party, npc):
    """P513：日志里「NPC 失败」的时间差；没有记录写「无」。"""
    t = (party.__dict__.get("npc_fail") or {}).get(npc or "", 0)
    return f"{round(max(0, _B.time.time() - t))} 秒前" if t else "无"


def _sw_town(m, party):
    """全队在暴风城：先把能练生活技能的材料用完，再卖垃圾 / 修理，at_npc 里的 town_bank 把用不到的材料、
    图纸、食物存银行，存完再练一轮（腾出格子后可能又能做），最后把做出来没人能穿的装备卖掉。"""
    def sell_and_repair(mem, ent):
        try:
            _B.P.buy_recipes(mem, ent)
        except Exception as ex:   # noqa: BLE001
            _B.log(mem.a, "recipe error:", repr(ex)[:80])
        mem.sell_at(_B.SW_VENDOR_NAME)
        if "repair" in (ent.get("roles") or []):
            r = mem.a.call("repair", target=ent["id"])
            if isinstance(r, dict) and r.get("error"):
                try:
                    _B.goto(mem.a, *ent["pos"], tol=2.5, timeout=60)
                    r = mem.a.call("repair", target=ent["id"])
                except Exception as ex:   # noqa: BLE001
                    _B.log(mem.a, "[指令] 修理重试失败：", repr(ex)[:80])
            if not (isinstance(r, dict) and r.get("error")):
                mem._needs_repair = False
                mem._repair_now = False
            _B.log(mem.a, f"[指令] 修理装备 @ {_B.SW_VENDOR_NAME}:", str(r)[:80])
    try:
        _B.group_materials(m, party)              # 材料先交给对应的制作者
    except Exception as ex:   # noqa: BLE001
        _B.log(m.a, f"[指令] 分材料出错：{repr(ex)[:100]}")
    _B._sw_craft_all(m, party, "第一轮练专业")
    for x in party.members:
        x._town_bank_t = 0                     # 这次一定走去银行，不受 10 分钟冷却限制
    party.at_npc(_B.SW_VENDOR_NAME, _B.SW_VENDOR_POS, sell_and_repair)
    for fn, label in ((_B.group_bank, "存仓"),):
        try:
            fn(m, party)
        except Exception as ex:   # noqa: BLE001
            _B.log(m.a, f"[指令] {label}出错：{repr(ex)[:100]}")
    _B._sw_craft_all(m, party, "存仓后再练一轮")
    # 做出来的装备：能穿的先穿、给队友，没人能用的白装 / 低级绿装卖给商人
    try:
        for mem in party.members:
            mem.equip_upgrades()
        _B.S.distribute_gear(m, party)
        for mem in party.members:
            mem.sell_at(_B.SW_VENDOR_NAME)
    except Exception as ex:   # noqa: BLE001
        _B.log(m.a, f"[指令] 处理做出来的装备出错：{repr(ex)[:100]}")
    # 用户 2026-11-25「所有角色立即回暴风城一趟……生活技能提升、学习技能、拿取任务物品」：职业技能 / 专业训练（暴风城的训练师），
    # 每样最多跑 SW_TRAIN_ROUNDS 趟（group_train / group_learn 一次只去一个训练师）
    for fn, label in ((_B.group_train, "学职业技能"), (lambda mm, pp: _B.P.group_learn(mm, pp, pp.at_npc), "学专业")):
        for _ in range(_B.SW_TRAIN_ROUNDS):
            try:
                if label == "学专业":
                    party._prof_t = 0
                    party._prof_ok = _B.time.time() + 1200
                if not fn(m, party):
                    break
            except Exception as ex:   # noqa: BLE001
                _B.log(m.a, f"[指令] {label}出错：{repr(ex)[:100]}")
                break
    try:
        _B._sw_quest_items(m, party)
    except Exception as ex:   # noqa: BLE001
        _B.log(m.a, f"[指令] 取任务物品出错：{repr(ex)[:100]}")


def _lt_repair(m, party):  # leader_tick 第 6 段（语句 23–23），返回 True = 接管本 tick
    # P109 第 1 条：装备快坏、修理商就在附近：先修，排在汇合（P94 / P108）和开怪前面
    if _B.repair_first(m, party):
        return True
    return False


def _lt_bags(m, party):  # leader_tick 第 10 段（语句 41–41），返回 True = 接管本 tick
    if not party.cleanup and _B.time.time() - getattr(party, "last_bag_check", 0) > 60:
        party.last_bag_check = _B.time.time()
        try:
            party.save()                         # P26：每分钟把冷却/退避写盘，进程重启后还在
        except Exception as ex:   # noqa: BLE001
            _B.log(m.a, "party save error:", repr(ex)[:80])
        # 用户 2026-11-23「背包满了，优先丢弃低价值垃圾，不用专门跑回城」：只剩 ≤1 格时就地丢最不值钱的垃圾，
        # 不再因为背包满专程回城（路过商人 / 交任务后的清包照常卖；装备要修仍会回城）
        tight = [x.name for x in party.members if x.bag_items().get("slots_free", 16) <= 1]
        for x in party.members:
            if x.name in tight and not (x.st.get("combat") or x.st.get("attacker_details")):
                try:
                    _B.field_drop_junk(x)
                except Exception as ex:   # noqa: BLE001
                    _B.log(x.a, "field drop error:", repr(ex)[:80])
        for x in party.members:                  # P386 第二步：没垃圾可丢仍是满的，丢最便宜的半堆食物
            if x.name in tight and x.bag_items().get("slots_free", 16) <= 0 \
                    and not (x.st.get("combat") or x.st.get("attacker_details")):
                try:
                    _B._field_drop_food(x)
                except Exception as ex:   # noqa: BLE001
                    _B.log(x.a, "[P386] 丢食物出错", repr(ex)[:80])
        still = [x.name for x in party.members if x.name in tight and x.bag_items().get("slots_free", 16) <= 0]
        if still and not any(x.st.get("combat") for x in party.members):
            # 用户 2026-11-25「法师还可以把材料寄给 Linainverse 暂存」：近处有邮箱就先寄，不用等满 30 分钟、也不用飞暴风城
            try:
                if _B.mail_stash(m, party):
                    return True
            except Exception as ex:   # noqa: BLE001
                _B.log_every(m.a, "stash_err", 600, f"[暂存] 寄出出错：{repr(ex)[:100]}")
        if still and _B._bag_stuck(party) and not any(x.st.get("combat") for x in party.members):
            # 用户 2026-11-25「为什么法师背包满了没有回主城清理」：满了 30 分钟以上、有能存银行的东西，去银行存仓
            try:
                if _B.group_bank(m, party):
                    return True
            except Exception as ex:   # noqa: BLE001
                _B.log_every(m.a, "bagstuck_err", 600, f"[背包满] 去银行出错：{repr(ex)[:100]}")
        if still:
            _B.log_every(m.a, "bagfull_field", 600, f"背包满了（{'/'.join(still)}），没有可丢的低价值垃圾，"
                      "不专程回城，等路过商人或交任务时再清")
            for x in party.members:                  # P386：背包 56/56 时列出占格的物品，判断是任务物品 / 材料 / 配方 / 装备
                if x.name in still:
                    try:
                        _B._log_bag_occupancy(x)
                    except Exception as ex:   # noqa: BLE001
                        _B.log(x.a, "[P386] 占格日志出错", repr(ex)[:80])
        _B.read_control(party)                      # 人工指令：bot/control.json（如 {"repair_now": ["Linyeshthree"]}）
    return False


def _lt_cleanup(m, party):  # leader_tick 第 12 段（语句 44–45），返回 True = 接管本 tick
    if not party.cleanup and any(getattr(x, "_share_gear", False) for x in party.members) \
            and not any(x.st.get("combat") for x in party.members):
        for x in party.members:
            x._share_gear = False
        _B.log(m.a, "队员拾取到别人能用的装备，队长马上分配")
        party.cleanup = True
    if party.cleanup:
        party.last_cleanup_try = _B.time.time()
        return _B._took(_B.group_cleanup(m, party))
    return False


def _lt_work_chores(m, party):  # _lt_work 第 2 段（原语句 7–15），返回 True = 接管本 tick
    _ctx = party._ltc
    # 交付人就在附近的已完成任务先交（伴随任务交掉后主任务的交付物体才会出现）
    try:
        nq = _B.near_turnin(m, party)
    except Exception:   # noqa: BLE001
        nq = None
    if nq and _B.group_turn_in(m, party):
        return True
    try:                                            # 用户 2026-11-25：队友拾取到多的任务物品，分给还没完成的队友
        if _B.group_share_quest_items(m, party):
            return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "share_err", 600, f"[分任务物品] 出错：{repr(ex)[:100]}")
    # 接任务就看攻略：日志里每个新任务生成一次计划（已有计划的不重复，查日志有 6 秒缓存）
    try:
        import questplan as QP
        for x in party.members:
            QP.ensure(x, _B.Q.quest_log(x), _B.log)
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "qplan_err", 600, f"[攻略] 生成计划失败：{repr(ex)[:100]}")
    # P29：有钱、背包槽空着就专程去买包
    if _B.group_bag_trip(m, party):
        return True
    # 背包里的配方：能学就学，不能就交给能学的队友（拿到也立即学）
    if _B.group_recipes(m, party):
        return True
    # 只能从商人买的任务物品（如 Rhapsody Malt）：去最近的卖家买
    if _B.group_buy_quest_items(m, party):
        return True
    # P29：可用钱 ≥1 金（用户发了钱）时，急救/武器技能/工具不再等"手上没任务"，每小时放开一次，
    # 并清掉"钱不够"的退避，重新判断要不要学（学会武器技能时 professions 会清掉对应的缺熟练度记忆）
    if _B.time.time() - getattr(party, "_rich_t", 0) > 3600 and \
            any(x.bag_items().get("money", 0) - _B.class_reserve(x) >= _B.BAG_TRIP_MONEY for x in party.members):
        party._rich_t = _B.time.time()
        party._prof_ok = _B.time.time() + 1200
        party._prof_t = 0
        party.__dict__.get("_prof_tried", {}).clear()
        _B.log(m.a, "钱够了：接下来 20 分钟去学急救/武器技能、买专业工具")
    # 生活职业 / 工具：只在顺路时做；手上有该做的任务时，任务优先
    # 用户 2026-11-22：急救有能学的（Heavy Linen / Journeyman）就去学，不等手上没任务（_fa_train 由 professions.todo 算）
    if not _ctx._ord and (not _B._has_doable_quest(party) or getattr(party, "_prof_ok", 0) > _B.time.time() \
            or getattr(party, "_fa_train", True) or getattr(party, "_new_prof", True) \
            or getattr(party, "_prof_due_any", True)):
        # P382：23:20 锁定行程去 Alexston's Chest（2358 码）4 分钟后被「去 Lawrence Schneider 学 Tailoring（1706 码）」打断。
        # 锁定行程期间、专心做任务（经验停滞）期间不专程去学专业（用户 2026-11-23：杂事降级）；急救有新配方仍放行
        _skip_learn = _B.trip_locked(party) or (_B._focus_mode(party) and not getattr(party, "_fa_train", None))
        if not _skip_learn and _B.fly_budget_used(party) >= _B.FLY_BUDGET_N:
            _skip_learn = True                     # P382 第三部分：60 分钟已飞 ≥2 次，学专业 / 买工具留到下个小时
            _B.log_every(m.a, "p382_learn_fly", 600, f"[P382] 60 分钟内已飞 {_B.fly_budget_used(party)} 次，暂缓专程学专业")
        if _skip_learn:
            _B.log_every(m.a, "p382_learn", 600, "[P382] 锁定行程 / 专心做任务 / 飞行预算用完，暂缓专程学专业")
        if not _skip_learn and _B.P.group_learn(m, party, party.at_npc):
            return True
        if _B.P.group_buy_tools(m, party, party.at_npc):
            return True
        if _B.P.group_weapon_master(m, party, party.at_npc):   # 武器大师：学会就能用上的武器
            return True
    return False


def _ft_rest_setup(m, party):  # _ft_rest 第 1 段（原语句 0–5），返回 True = 接管本 tick
    _ctx = m._ftc = _B._types.SimpleNamespace()   # 本 tick 的上下文：跨段共用的局部变量
    _ctx.leader = party.leader
    _ctx.lp = _ctx.leader.st.get("pos")
    # P545 第 2 处：12:45 盗贼离队长 1900 码，按「全队办事」步行去 Kimberly Hiett，Duskwood 狼群里又死（1 小时 8 次）。
    # 不管走的是哪条分支，离队长 ≥1500 码、这一带 30 分钟内死过 ≥2 次就先读炉石
    try:
        if _ctx.lp and m.map == 0 and not m.st.get("flying") and _B.dist(m.pos, (_ctx.lp["x"], _ctx.lp["y"])) >= 1500 \
                and _B._p545_hearth(m, party, _ctx.lp, _B.dist(m.pos, (_ctx.lp["x"], _ctx.lp["y"]))):
            return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p545f_err", 300, f"[P545] follower 检查出错：{repr(ex)[:80]}")
    _ctx.ents = m.look(limit=50)
    m.loot_nearby(30, _ctx.ents)                    # everyone loots every corpse for their own quest items
    if m.cls == "rogue":
        try:                                   # 用户 2026-11-20：盗贼顺手开附近带锁的箱子 / 背包里的带锁物品（lockpick.py）
            import importlib
            import lockpick as _lp
            if _B._os.path.getmtime(_lp.__file__) != getattr(_lp, "_mt", None):
                _lp = importlib.reload(_lp)
                _lp._mt = _B._os.path.getmtime(_lp.__file__)
            if _lp.tick(m, party, _ctx.ents):
                return True
        except Exception as ex:   # noqa: BLE001
            _B.log_every(m.a, "lockpick_err", 600, f"[开锁] 出错：{repr(ex)[:100]}")
    return False

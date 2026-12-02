"""party / regroup：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401


def follow_route(m, party):
    """Execute the current step of the guide route. Returns True if the tick was used."""
    if "no_route" in (getattr(party, "_mig_flags", None) or ()):
        party.route_area = None
        return False                                 # 转场中：只做手上的任务，不按路线接新任务
    i, s = _B.R.current(party)
    party.route_area = None
    if s is None:
        return False
    act = s.get("action")
    if getattr(party, "last_step", None) != i:
        party.last_step = i
        _B.log(m.a, _B.R.describe(i, s))
    pos = _B.R.at(s)
    if pos is not None and (pos[2] is None or pos[2] == 0.0):
        pos = (pos[0], pos[1], m.pos[2])          # guide point without height: use ours
    if pos is None and act in ("accept", "turnin", "travel"):
        _B.R.note_try(party, i, s)
        return False
    if act in ("accept", "do") and _B.R.too_low(party, s):
        party.route_tries[i] = party.route_tries.get(i, 0)   # wait: grind instead
        if _B.R.revisit(party) is not None:                     # 先回头做前面被跳过的同级任务
            return True
        return False
    if act == "accept":
        if _B._route_step_too_far(m, party, i, s, pos):
            return False
        # P463 重开：20:24 只拦了第 97 步（交 Discover Rolf's Fate），第 98 步（接 Report to Thomas，同一个物体同一个点）照样放行，
        # 战士 20:27 死在同点。接任务步骤也过死亡点 / 怪营 / 路线穿营地圈检查
        try:
            if pos and _B.dist(m.pos, pos) > 100:
                _why463a = _B._turnin_camp_risk(m, party, pos)
                if _why463a:
                    party.route_skip.add(i)
                    party.__dict__.setdefault("_revisit", {})[i] = _B.time.time()
                    party.save()
                    _B.log(m.a, f"[P463] 路线第 {i} 步接 [{s.get('quest')}]（{round(_B.dist(m.pos, pos))} 码）不去：{_why463a}")
                    return False
        except Exception as ex:   # noqa: BLE001
            _B.log_every(m.a, "p463a", 600, f"[P463] 路线接任务判断出错：{repr(ex)[:80]}")
        _B.R.note_try(party, i, s)
        if pos and _B.dist(m.pos, pos) > 30 and _B.maybe_hearth(m, party, pos):
            return True
        party.at_npc(s["npc"], pos, _B.accept_fn(party))
        return True
    if act == "turnin":
        if not _B.turnin_ready(party, s["quest_id"]):   # teammates still working on it: keep going
            return False
        if _B._route_step_too_far(m, party, i, s, pos):
            return False
        # P463：路线交任务步骤也要过 P168 的放弃判断。20:10 路线 97 去 Rolf's corpse 交 Discover Rolf's Fate
        # （P168 在 19:44/19:51 刚放弃过，物体终点 + 只给经验 + 10 级对 18 级），252 码内放行后 B 队无药剂被鱼人围死 2 人。
        try:
            if pos and _B.dist(m.pos, pos) > 100:
                _gq463 = _B.Q.guide().get(s["quest_id"]) or {}
                _ql463 = _gq463.get("level")
                _why463 = _B._turnin_camp_risk(m, party, pos)
                if not _why463 and _B.Q.is_object_ender(s["quest_id"]) and not _gq463.get("reward_items") \
                        and not _gq463.get("reward_choices") and _ql463 and _ql463 <= _B.party_level(party) - 3:
                    _why463 = f"物体终点、只给经验、{_ql463} 级比队伍（{_B.party_level(party)}）低 3 级以上"
                if _why463:
                    party.route_skip.add(i)
                    party.__dict__.setdefault("_revisit", {})[i] = _B.time.time()
                    party.__dict__.setdefault("_far_skip", {})[s["quest_id"]] = _B.time.time() + 2 * 3600
                    party.save()
                    _B.log(m.a, f"[P463] 路线第 {i} 步交 [{s.get('quest')}]（{round(_B.dist(m.pos, pos))} 码）不去：{_why463}")
                    return False
        except Exception as ex:   # noqa: BLE001
            _B.log_every(m.a, "p463", 600, f"[P463] 路线交任务判断出错：{repr(ex)[:80]}")
        _B.R.note_try(party, i, s)
        if pos and _B.maybe_hearth(m, party, pos):
            return True
        res = party.at_npc(s["npc"], pos, _B.turnin_accept_fn(party))
        if any(res.values()):
            party.route_done.add(s["quest_id"])
            party.cleanup = True
            party.focus = None
            party.save()
        return True
    if act == "travel":
        _B.R.note_try(party, i, s)
        if i in party.route_skip:
            # P340：14:12:41 第 207 步刚因「多次失败」被跳过，同一 tick 还是又下了一次「全队前往 Redridge」，
            # 全队又走进同一个卡点（-9360,-240）。刚被跳过的步骤本 tick 不再出发，下个 tick 按下一步走
            return False
        # P556：路线 travel 步骤不查路线穿不穿湖框（跟随 / 追队入口之一）。穿湖就跳过这一步，不照原路线走
        try:
            if pos and _B.dist(m.pos, pos) > 100:
                _hz556r = _B._route_hazard(m, pos, ignore_camps=True)
                if _hz556r and "湖框" in _hz556r:
                    party.route_skip.add(i)
                    party.__dict__.setdefault("_revisit", {})[i] = _B.time.time()
                    party.save()
                    _B.log(m.a, f"[P556] 路线第 {i} 步全队前往 {s.get('to')} 的路线穿湖框，跳过这一步（{_hz556r}）")
                    return False
        except Exception as ex556:   # noqa: BLE001
            _B.log_every(m.a, "p556rt", 600, f"[P556] 路线 travel 步骤查湖出错：{repr(ex556)[:80]}")
        _B.log(m.a, f"全队前往 {s.get('to')}（{s.get('hub', '')}）")
        if pos and _B.maybe_hearth(m, party, pos):    # 去新据点：能飞就飞，炉石近就用炉石
            return True
        # P842：Thelsamar 一带出发去 Wetlands 时先走已走通的低地中间点，不对远处终点做本地网格寻路（会翻 z430 山脊 no_path）
        try:
            _wp842 = _B._p842_wet_waypoint(m, party, i, pos)
            if _wp842:
                party.gather(_wp842)
                return True
        except _B._lib.UnderAttack:
            raise
        except Exception as ex842:   # noqa: BLE001
            _B.log_every(m.a, "p842err", 600, f"[P842] 中间点判断出错：{repr(ex842)[:80]}")
        party.gather(pos)
        party.anchor = pos
        party.explore_r = 60
        return True
    if act == "do":
        # a lower-level unfinished quest in anyone's log comes first
        # 「做」步骤没有 level 字段：用任务日志 / 攻略里这个任务的等级（原来按 99 算，手上所有任务都成了「低等级先做」，
        # 2026-11-19 22:00 B 在 Thelsamar 做 Blood Sausages 时被只差探索的 Frostmane Hold 拉回 Dun Morogh 刷灰怪）
        s_lv = s.get("level") or next((q.get("level") for mem in party.members for q in _B.Q.quest_log(mem)
                                       if q.get("id") == s.get("quest_id") and q.get("level")), None) \
            or (_B.Q.guide().get(s.get("quest_id")) or {}).get("level") or 99
        lows = []
        for mem in party.members:
            for q in _B.Q.quest_log(mem):
                prog = q.get("objectives_progress") or []
                if q.get("status") == "incomplete" and prog and not all(o.get("done") for o in prog) \
                        and party.skip_focus.get(q["id"], 0) < _B.time.time() \
                        and (q.get("level") or 99) < s_lv:
                    lows.append(q)        # 目标都满了只差探索的不算（group_explore 处理）
        lag = {k: v for k, v in _B.lagging_quests(party).items() if not _B.quest_too_hard(party, k)
               and party.skip_focus.get(k, 0) < _B.time.time()}      # P28：退避中的落后任务不去
        # P476：目标物体在湖底的任务（P397 在 pick_focus 里已排除）也不当「落后任务 / 低等级任务」。
        # 21:41–21:46 Hilary's Necklace（Glinting Mud 在湖底）被「先帮队友补落后的任务」每 10–15 秒设为 focus，
        # 又被 pick_focus 换走，324 次来回
        lag = {k: v for k, v in lag.items() if not _B._quest_underwater(m, k)}
        lows = [q for q in lows if not _B.quest_too_hard(party, q["id"]) and not _B._quest_underwater(m, q["id"])]

        def _p554_elite(qid, qlv, title):     # P554：补落后 / 低等级路径也过精英来源判断（原只有 pick_focus 过）
            try:
                _why554 = _B.quest_elite_block(party, qid, qlv)
                if _why554:
                    _B.log_every(m.a, f"p554:{qid}", 1800, f"[P554] 补落后 / 低等级任务 [{title}] {_why554}，不当目标")
                    return True
            except Exception as ex554:   # noqa: BLE001
                _B.log_every(m.a, "p554err", 600, f"[P554] 精英判断出错 {ex554}")
            return False
        lag = {k: v for k, v in lag.items() if not _p554_elite(k, v[0], v[1])}
        lows = [q for q in lows if not _p554_elite(q["id"], q.get("level"), q.get("title"))]
        # P52 第 3 条：比队伍低 2 级以上、目标又在 800 码外的任务不专程去；
        # P53：补落后的任务超过 1500 码也不专程去，等路过再做
        plv = _B.party_level(party)

        def _far(qid, lim):
            d = _B._quest_near_dist(m, qid)
            return d is not None and d > lim
        _skipped = [q for q in lows if (q.get("level") or 99) <= plv - 2 and _far(q["id"], _B.FOCUS_FAR)]   # 用户 2026-11-21：原 800
        _skipped += [q for q in lows if q not in _skipped and _B.too_low(party, q.get("level")) and _far(q["id"], _B.LOW_PASSBY)]
        _skipped += [{"id": k, "title": v[1]} for k, v in lag.items() if _far(k, 1500)]
        for q in _skipped:
            _B.log_every(m.a, f"farlow:{q['id']}", 900,
                      f"[{q.get('title')}] 等级低或目标太远（>{800 if q in lows else 1500} 码），不专程去，路过再做")
        lows = [q for q in lows if q not in _skipped]
        lag = {k: v for k, v in lag.items() if not _far(k, 1500)}
        # 用户 2026-11-22：队伍平均 ≥14 级后，任务怪全都低 5 级以上的任务（含帮队友补的）不专程去打，路过 300 码内再做
        for _q in list(lows):
            _lm = _B.quest_low_mobs(party, _q["id"])
            if _lm and _far(_q["id"], _B.LOW_PASSBY):
                lows.remove(_q)
                _B.log_every(m.a, f"lowmob:{_q['id']}", 1800, f"[{_q.get('title')}] 的怪 {_lm[0]}（{_lm[1]} 级）比队伍低 "
                          f"{_B.LOWMOB_GAP} 级以上，不专程去打，路过 {_B.LOW_PASSBY} 码内再做")
        for _k in list(lag):
            _lm = _B.quest_low_mobs(party, _k)
            if _lm and _far(_k, _B.LOW_PASSBY):
                _t = lag.pop(_k)[1]
                _B.log_every(m.a, f"lowmob:{_k}", 1800, f"[{_t}] 的怪 {_lm[0]}（{_lm[1]} 级）"
                          f"比队伍低 {_B.LOWMOB_GAP} 级以上，不专程帮队友补，路过 {_B.LOW_PASSBY} 码内再做")
        # P207：18:00 队伍 15–16 级连刷 5–8 级的 Gold Dust Exchange（全是灰名怪），60 分钟经验 0。
        # 落后任务比队伍低 LAG_LOW_GAP 级以上不专程补（lows 分支有 too_low / 距离过滤，lag 原来没有）
        _lag_low = {k: v for k, v in lag.items() if v[0] not in (None, 99) and v[0] <= plv - _B.LAG_LOW_GAP}
        for _k, _v in _lag_low.items():
            _B.log_every(m.a, f"p207:{_k}", 900, f"[P207] 补落后任务 [{_v[1]}]（{_v[0]} 级）比队伍 {plv} 级低 ≥{_B.LAG_LOW_GAP} 级，经验太少，不专程补")
        lag = {k: v for k, v in lag.items() if k not in _lag_low}
        lag = {k: v for k, v in lag.items() if not _B._quest_too_far_abs(m, k)}      # P213
        # P551：lag 路径选中了 P213 已判过不当目标的 Wolves（Lars 3000+ 码、只 1 人落后差 2 只），选了又没法去，focus 空转
        for _k in list(lag):
            _why = _B._p551_lag_skip(party, m, _k)
            if _why:
                _t = lag.pop(_k)[1]
                _B.log_every(m.a, f"p551:{_k}", 900, f"[P551] 补落后任务 [{_t}] 不当目标：{_why}，路过再补")
        # P127：战略放弃的任务（和 pick_focus 同一个集合）不当「低等级任务 / 落后任务」。
        # B 17:19–17:47 「先做低等级任务 [Protecting the Herd]」32 次，pick_focus 又把 314 去掉，focus 来回换
        _giveup = set(_B.Q.SKIP_QUESTS) | set(getattr(_B.RC.book(party), "SKIP_QUESTS", ()) or ())
        lows = [q for q in lows if q.get("id") not in _giveup]
        lag = {k: v for k, v in lag.items() if k not in _giveup}
        # Decider D3：路线这一步能选的任务（路线任务 / 低等级任务 / 落后任务 / 太远不去的），选定时记一条
        _dcands = {}
        if s.get("quest_id"):
            _h = _B.quest_too_hard(party, s.get("quest_id"))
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
        if _B.trip_locked(party):
            return False                     # P28：长途行程还没走完，不换目标
        if _B.quest_too_hard(party, s.get("quest_id")) and not lag and not lows:
            hard = _B.quest_too_hard(party, s.get("quest_id"))
            _B.log_every(m.a, f"high:{s.get('quest')}", 300,
                      f"路线任务 [{s.get('quest')}] 的怪 {hard[0]} 有 {hard[1]} 级，太高，先刷怪升级")
            party.skip_focus[s.get("quest_id")] = _B.time.time() + 1200
            if _B.R.revisit(party) is not None:             # 先回头做前面被跳过的同级任务
                return True
            return False
        if lag:
            qid = min(lag, key=lambda k: (lag[k][0], k))
            if party.focus != qid:
                _B.log(m.a, f"先帮队友补落后的任务 [{lag[qid][1]}]")
            _dpick(qid, "lag")
            party.focus = qid
            party.route_area = None
            return False
        if lows:
            low = min(lows, key=lambda q: (q.get("level") or 99, q["id"]))
            if party.focus != low["id"]:
                _B.log(m.a, f"先做低等级任务 [{low['title']}]（{low.get('level')} 级），路线第 {i} 步稍后")
            _dpick(low["id"], "low")
            party.focus = low["id"]
            party.route_area = None
            return False
        if party.skip_focus.get(s.get("quest_id"), 0) >= _B.time.time():
            # P16：路线任务在退避中（刷新点落空/走不到），不要每轮重新把它设为目标，
            # 交给 pick_focus 选别的任务；没有就走下面的刷怪兜底
            if party.focus == s.get("quest_id"):
                party.focus = None
            return False
        # P498：路线「做」步骤的任务本身也要过 P397（目标物体在湖底）和近期死亡点检查。
        # 01:47:18 [P397] 已判 Hilary's Necklace 在湖底，31 秒后路线仍发「全队前往 [X] 目标区域」，
        # 60 分钟 4 次，终点 (-9500,-1890) 一带 2 死、队长因 P363 原地等了 12 分钟
        _p498 = None
        if _B._quest_underwater(m, s["quest_id"]):
            _p498 = "目标物体在湖底"
        elif pos:
            try:
                _hot498 = sum(1 for d in _B._danger0.death_spots(m.map) if _B.dist(d, pos) <= 80)
            except Exception:   # noqa: BLE001
                _hot498 = 0
            if _hot498 >= 2:
                _p498 = f"目标区 80 码内有 {_hot498} 个近期死亡点"
        if _p498:
            party.skip_focus[s["quest_id"]] = _B.time.time() + 1800
            if party.focus == s["quest_id"]:
                party.focus = None
            party.route_area = None
            _B.log_every(m.a, f"p498:{s['quest_id']}", 600, f"[P498] 不去 [{s.get('quest')}] 目标区域：{_p498}，30 分钟内先做别的")
            return False
        _dpick(s["quest_id"], "route")
        party.focus = s["quest_id"]
        party.route_area = s.get("at")
        if party.route_area and _B.dist(m.pos, pos) > (party.route_area.get("radius") or 60) + 20:
            # P97：目标区的怪超过等级上限、附近又有同任务的同级来源时，不去目标区
            alt = _B._route_near_src(m, party, s["quest_id"])
            if alt:
                _B.log_every(m.a, f"route_alt:{i}", 300,
                          f"[路线] 第 {i} 步目标区比上限高或太远，改打附近的 {alt[0]}（{round(alt[1])} 码）")
                party.route_area = None
                return False                     # needs 循环按上限内的来源去刷
            hi = _B._route_area_overcap(m, party, s.get("at"))
            if hi:
                party.skip_focus[s["quest_id"]] = _B.time.time() + 7200
                party.route_area = None
                party.focus = None
                _B.log(m.a, f"[路线] 第 {i} 步 [{s['quest']}] 目标区的怪全部超过上限（最低 {hi} 级），"
                         f"附近也没有同级来源，2 小时后再来")
                if _B.R.revisit(party) is not None:
                    return True
                return False
            # P97 第 3 条：同一目标区连续 3 次出发距离都没少 100 码，算走不到，多记 5 次失败
            d_at = _B.dist(m.pos, pos)
            gp = party.__dict__.get("_route_gp")
            _now = _B.time.time()
            if not gp or gp[0] != i or d_at < gp[1] - 100 or _now - gp[3] > 900:
                party._route_gp = (i, d_at, 1, _now)
            elif _now - gp[3] >= 60:                 # 60 秒内的重复出发算同一次
                party._route_gp = (i, gp[1], gp[2] + 1, _now)
                if gp[2] + 1 >= 3:
                    for _ in range(5):
                        _B.R.note_try(party, i, s)
                    party._route_gp = None
                    party.skip_focus[s["quest_id"]] = _B.time.time() + 1200
                    party.route_area = None
                    _B.log(m.a, f"[路线] 第 {i} 步目标区连续 3 次出发都没走近（还有 {round(d_at)} 码），"
                             f"记 5 次失败，20 分钟内先做别的")
                    return False
            _B.R.note_try(party, i, s)
            _B.log(m.a, f"全队前往 [{s['quest']}] 目标区域（{round(_B.dist(m.pos, pos))} 码，{_B.eta_txt(_B.dist(m.pos, pos))}）")
            party.gather(pos)
            return True
        return False          # fall through: the focus/hunt logic does the killing
    if act == "grind":
        party.route_area = s.get("at")
        if pos and _B.dist(m.pos, pos) > (party.route_area.get("radius") or 60) + 20:
            # P136：刷怪点 80 码内有 ≥3 个热死亡点（30 分钟内 / 同片死 ≥2 次的）就 30 分钟不选它，走下面的兜底
            try:
                _hot = sum(1 for d in _B._danger0.death_spots(m.map) if _B.dist(d, pos) <= 80)
            except Exception:   # noqa: BLE001
                _hot = 0
            if _hot >= 3:
                _B.log_every(m.a, f"grindhot:{round(pos[0])},{round(pos[1])}", 300,
                          f"[刷点] {s.get('target') or '刷怪点'} {[round(pos[0]), round(pos[1])]} 80 码内有 {_hot} 个近期死亡点，先不去")
                return False
            # P135 重开：出发前队员离队长 >GRIND_GATHER_R 码的，全队先到队长这里聚拢（5 分钟最多一次）
            try:
                _lag = [f for f in party.members if f is not m and (f.st.get("life") or {}).get("state", "alive") == "alive"
                        and not f.st.get("combat") and f.pos and _B.dist(f.pos, m.pos) > _B.GRIND_GATHER_R]
            except Exception:   # noqa: BLE001
                _lag = []
            if _lag and _B.time.time() - getattr(party, "_grind_gather_t", 0) > 300:
                party._grind_gather_t = _B.time.time()
                _B.log(m.a, f"[聚拢] 去刷怪点前 {'、'.join(f.name for f in _lag)} 离队长 >{_B.GRIND_GATHER_R} 码，先聚拢再出发")
                party.gather(tuple(m.pos[:3]), tol=30)
                return True
            _B.log(m.a, f"全队去刷怪点（{s.get('target') or '附近的怪'}，刷到 {s.get('until_level')} 级）")
            party.gather(pos)
            return True
        return False
    return False


def low_level_mode(party):
    """<10 and fighting non-elites: don't wait for teammates to finish eating/drinking."""
    return min(x.level for x in party.members) < 10


def wait_engaged(m, party, eid, timeout=12):
    """Ranged waits until a melee teammate is on the target (or the target took damage)."""
    t0 = _B.time.time()
    melee = [x for x in party.members if x.cls in _B.C.MELEE_CLASSES]
    while _B.time.time() - t0 < timeout and party.target == eid:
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
            if p and _B.dist((p["x"], p["y"]), e["pos"]) < 5 and x.st.get("combat"):
                return True
        _B.time.sleep(0.8)
    return party.target == eid


def _p584_dl_expired(m):
    """P584：[死亡循环] 等待分支的统一计时。连续等待（两次调用间隔 ≤120 秒）满 DEATHLOOP_WAIT_S 返回 True，
    并把 P158 的计时对齐到同一起点（不重置）。"""
    now = _B.time.time()
    if getattr(m, "_p584_since", None) is None or now - getattr(m, "_p584_t", 0) > 120:
        m._p584_since = now
    m._p584_t = now
    waited = now - m._p584_since
    if waited < _B.DEATHLOOP_WAIT_S:
        return False
    if not getattr(m, "_p158_since", None) or m._p158_since > m._p584_since:
        m._p158_since = m._p584_since
        m._p158_hit_t = now
    _B.log_every(m.a, "p584exp", 60, f"[P584] [死亡循环] 原地等队长已等 {round(waited)} 秒（上限 {_B.DEATHLOOP_WAIT_S}），"
                                  "不再继续等：先试炉石，不行就按 P158 / 追队逻辑走")
    return True


def _sneak_chase(m, d, why, lp=None):
    """用户 2026-11-25「改成潜行者自己潜行出来汇合」：盗贼不在战斗中、血量 ≥60% 时，路线危险也不原地等队长来接，
    先潜行，再自己走过去（赶路观察会按潜行缩小的警戒圈绕怪）。返回 True 表示不用等。"""
    if not _B._can_sneak(m) or (m.st or {}).get("combat") or (m.st.get("hp_pct", 100) or 100) < 60:
        return False
    # P654：00:51 离队长 991 码（刚好不触发 P622）潜行步行，路线上 4 个高级刷新点，00:56 死在 Plague Spreader。
    # 到队长位置的路线含高级刷新点就不潜行步行，落到追队飞行 / 炉石 / 原地等
    if lp:
        _hi654 = _B._p654_route_high(m, (lp["x"], lp["y"], lp.get("z", m.pos[2] if len(m.pos) > 2 else 0)))
        if _hi654:
            _B.log_every(m.a, "p654sneak", 120, f"[P654] 潜行汇合不走：路线经过 {len(_hi654)} 个高级刷新点（最高 {max(h[1][3] for h in _hi654)} 级，"
                                             f"第一个在 [{round(_hi654[0][1][0])}, {round(_hi654[0][1][1])}]），离队长 {round(d)} 码")
            return False
    # P622：13:45 盗贼离队长 2786 码仍「潜行汇合」规划 8 分 37 秒步行，走 7 分钟后死在 Redridge。离队长 >1000 码不潜行步行，
    # 交给追队飞行 / 炉石（P545 force）/ 原地等的后续分支
    if d > _B.SNEAK_CHASE_MAX_D:
        _B.log_every(m.a, "p622sneak", 120, f"[P622] 离队长 {round(d)} 码 >{_B.SNEAK_CHASE_MAX_D}，不潜行步行汇合，改走追队飞行 / 炉石 / 原地等")
        return False
    try:
        if "Stealth" not in _B.C._aura_names(m.st):
            m.cast("Stealth")
    except Exception:   # noqa: BLE001
        pass
    _B.log_every(m.a, "sneakchase", 60, f"[潜行汇合] 离队长 {round(d)} 码（{str(why)[:40]}），是盗贼，潜行自己过去，不原地等队长来接")
    return True


def _p664_hold(m, party):
    """P664 c)：队长周围 400 码 60 分钟 ≥4 人次死亡（上次留城到期后则 ≥1 人次）→ 留城 30 分钟：回炉石点附近待命，返回 True。"""
    now = _B.time.time()
    if now < getattr(party, "_p664_until", 0):
        h = party.home
        if h and _B.dist(m.pos, h) > 60:
            _B.goto(m.a, h[0], h[1], h[2] if len(h) > 2 else m.pos[2], tol=30, timeout=120)
        else:
            _B.time.sleep(2)
        return True
    end = getattr(party, "_p664_end", 0)
    if end and now - end < 3600:
        n = _B._recent_deaths_near(m.pos[0], m.pos[1], now - end, 400)
        need = 1
    else:
        n = _B._recent_deaths_near(m.pos[0], m.pos[1], 3600, 400)
        need = 4
        try:                                   # P668 e)：队长自己站在营地 / 冻结圈里，同片 60 分钟 ≥2 人次就留城，不等凑满 4 人次
            if _B._in_camp_zone(m.map, m.pos):
                need = 2
        except Exception:   # noqa: BLE001
            pass
    if n >= need:
        party._p664_until = now + 1800
        party._p664_end = now + 1800
        _B.log(m.a, f"[P664] 400 码内 {'60 分钟' if need == 4 else '上次留城后'} {n} 人次死亡且没有圈外可选点，全队留城 30 分钟")
        return True
    return False


def _p668_leader_out(m, party):
    """P668 d)：队长自己站在营地 / 冻结圈里、全队都不在战斗、且这一带 5 分钟内 250 码有 ≥2 人次死亡时，先回炉石点附近（出圈），
    同时记 party._p668_leave（5 分钟）。09:04–09:15 队长在 gnoll 圈里「全队探索」，没有任何一段代码把他带出来，队员追队被拉进圈里连死 4 人次。
    返回 True 表示这一轮已经处理（调用方 return）。"""
    try:
        if m.st.get("life", {}).get("state") not in (None, "alive"):
            return False
        if not _B._in_camp_zone(m.map, m.pos):
            return False
        h = party.home
        if not h or _B.dist(m.pos, h) < 60 or _B.dist(m.pos, h) > 1500:   # 据点太远（>1500 码）不步行回去，交给炉石 / 飞行逻辑
            return False
        now = _B.time.time()
        if now > getattr(party, "_p668_leave", 0):
            if _B._recent_deaths_near(m.pos[0], m.pos[1], 300, 250) < 2:
                return False
            party._p668_leave = now + 300
        _B.log_every(m.a, "p668out", 60, f"[P668] 队长在营地/冻结圈内 {[round(m.pos[0]), round(m.pos[1])]}，"
                                       f"这一带 5 分钟内有死亡，先带全队出圈回 {party.home_name or '据点'}")
        _B.goto(m.a, h[0], h[1], h[2] if len(h) > 2 else m.pos[2], tol=30, timeout=120)
        return True
    except Exception as _ex:   # noqa: BLE001
        _B.log_every(m.a, "p668err", 600, f"[P668] 队长出圈判断出错：{repr(_ex)[:100]}")
        return False


def _p989_spawn_move(m, party, who, sick, ents, now, moved):
    """P989：用户 2026-12-02 09:38「等人点尽量避开刷怪点」。08:42 / 08:57 / 09:23 法师三次死在 Wetlands Bluegill Murloc 刷怪点旁的等人点：
    _wait_spot_safe 眼前没活怪就不挪，不管脚下是刷怪点（怪被杀后刷回来）。等待点 P989_R 码内敌对刷怪点 ≥1（虚弱期）/ ≥2（正常）时，
    在 8 个方向 × P989_STEPS 码里挑刷怪点最少、离活怪最远的点挪过去；候选点排除湖框（WET_NOGO）、营地圈 / 冻结圈。
    挑不出刷怪点更少的点就不挪。只在主世界（map 0/1，有 DB 寻路）用。返回 True 表示已挪。"""
    if m.map not in (0, 1):
        return False
    pts = _B._p989_spawns(m, party, m.pos)
    if not pts:
        return False

    def _n(px, py):
        return sum(1 for q in pts if _B._math.dist((px, py), q) <= _B.P989_R)
    here = _n(m.pos[0], m.pos[1])
    if here < (1 if sick else 2):
        return False
    live = [e["pos"] for e in ents if e.get("kind", "creature") == "creature" and e.get("alive", True)
            and e.get("reaction") == "hostile" and e.get("pos")]
    best = None
    for _k in range(8):
        _a = _B._math.radians(45 * _k)
        for _s in _B.P989_STEPS:
            bx, by = m.pos[0] + _B._math.cos(_a) * _s, m.pos[1] + _B._math.sin(_a) * _s
            if _B.T.in_wet_nogo(m.map, (bx, by)) or _B._in_camp_zone(m.map, (bx, by)):
                continue
            cl = min((_B._math.dist((bx, by), h[:2]) for h in live), default=999.0)
            sc = (_n(bx, by), -cl, _s)
            if best is None or sc < best[0]:
                best = (sc, bx, by)
    if best is None or best[0][0] >= here:
        _B.log_every(m.a, "p989none", 120, f"[P989] 等 {who}：脚下 {_B.P989_R} 码内 {here} 个敌对刷怪点，周围 {max(_B.P989_STEPS)} 码内找不到更少的点"
                                         f"（已排除湖框 / 营地圈 / 冻结圈），不挪")
        return False
    tx, ty = best[1], best[2]
    _B.log(m.a, f"[P989] 等 {who} 的地方 {_B.P989_R} 码内有 {here} 个敌对刷怪点{'（虚弱期）' if sick else ''}，眼前没有成群的活怪也先挪到 "
             f"{[round(tx), round(ty)]}（{best[0][0]} 个刷怪点，离活怪 {round(-best[0][1])} 码）再等")
    if getattr(m, "_following", False):
        m.a.call("stop_follow")
        m._following = False
    m.a._no_attack_until = now + 15
    m._waitsafe_moves = moved + [now]
    try:
        _B.goto(m.a, tx, ty, m.pos[2], tol=6, timeout=20, max_legs=2)
    except Exception:   # noqa: BLE001
        pass
    return True


def _wait_spot_safe(m, party, who, sick=False):
    """P130 第 1 条：原地等队长 / 队友跑尸时，先看等待点是不是在怪群旁。
    18:21–18:26 潜行者在圣骑死亡点 (-9742,1435) 原地等了 5 分钟（30 码内 7 只 Riverpaw），开打前满血、10 秒被打死。
    等待点 _near_dense 命中、或眼前 30 码内有 ≥2 只活着的敌对怪时，背着它们的重心退 WAIT_SAFE_R 码再等。
    每人 WAIT_SAFE_CHECK_S 秒最多查一次；在战斗中不处理（交给战斗逻辑）。返回 True 表示这一 tick 已经挪过位置。"""
    now = _B.time.time()
    # P591：14:34–14:56 Linyeshthree 在 Duskwood 灵魂医者旁复活虚弱期「原地等队长来接」（meethold / P158 等待分支都不查脚下），
    # 骷髅在身边游荡，59 / 64 / 229 秒内连死 4 次。sick=True（虚弱期等待）：眼前 40 码内有 1 只敌对怪就退，10 秒查一次
    if m.st.get("combat") or now - getattr(m, "_waitsafe_t", 0) < (10 if sick else _B.WAIT_SAFE_CHECK_S):
        return False
    m._waitsafe_t = now
    moved = [t for t in getattr(m, "_waitsafe_moves", []) if now - t < 600]
    if len(moved) >= (6 if sick else 3):             # 10 分钟内最多退 3 次（P591 虚弱期 6 次），别一路漂走
        return False
    try:
        ents = m.look(limit=60)
    except Exception:   # noqa: BLE001
        ents = []
    near = [e["pos"] for e in ents if e.get("kind", "creature") == "creature" and e.get("alive", True)
            and e.get("reaction") == "hostile" and e.get("pos") and _B.dist(m.pos, e["pos"]) <= (_B.WAIT_SAFE_R if sick else _B.CROWD_R)]
    if not near:                                     # 眼前没有活着的敌对怪：P989 再看脚下是不是刷怪点
        try:
            return _p989_spawn_move(m, party, who, sick, ents, now, moved)
        except Exception as ex989:   # noqa: BLE001
            _B.log_every(m.a, "p989err", 300, f"[P989] 刷怪点检查出错：{repr(ex989)[:80]}")
            return False
    dense = _B._near_dense(m, party, m.pos)
    if not dense and len(near) < (1 if sick else 2):
        try:      # P989：活怪不够数时也看脚下刷怪点
            return _p989_spawn_move(m, party, who, sick, ents, now, moved)
        except Exception as ex989:   # noqa: BLE001
            _B.log_every(m.a, "p989err", 300, f"[P989] 刷怪点检查出错：{repr(ex989)[:80]}")
            return False
    if sick:
        _B.log_every(m.a, "p591safe", 60, f"[P591] 虚弱期原地等 {who}，身边 {_B.WAIT_SAFE_R} 码内有 {len(near)} 只敌对怪，先退开再等")
    c = (sum(p[0] for p in near) / len(near), sum(p[1] for p in near) / len(near))
    dx, dy = m.pos[0] - c[0], m.pos[1] - c[1]
    n = max(1.0, (dx * dx + dy * dy) ** 0.5)
    tx, ty = m.pos[0] + dx / n * _B.WAIT_SAFE_R, m.pos[1] + dy / n * _B.WAIT_SAFE_R
    # P170(b)：08:39:19 Linyeshfour「先退到 [-9276,-1151]」，14 秒后死在离退点 1 码处：只按「背着怪群重心」退，没看退点周围有没有别的怪。
    # 退点 30 码内有敌对怪时，换 8 个方向找怪最远的点；最好的点 30 码内仍有怪就不挪（挪了更糟）
    _allh = [e["pos"] for e in ents if e.get("kind", "creature") == "creature" and e.get("alive", True)
             and e.get("reaction") == "hostile" and e.get("pos")]

    def _clear(px, py):
        return min((_B._math.dist((px, py), h[:2]) for h in _allh), default=999.0)
    if _clear(tx, ty) < 30:
        _best = None
        for _k in range(8):
            _a = _B._math.radians(45 * _k)
            _bx, _by = m.pos[0] + _B._math.cos(_a) * _B.WAIT_SAFE_R, m.pos[1] + _B._math.sin(_a) * _B.WAIT_SAFE_R
            _cl = _clear(_bx, _by)
            if _best is None or _cl > _best[0]:
                _best = (_cl, _bx, _by)
        if _best is None or _best[0] < 30:
            _B.log_every(m.a, "p170_nosafe", 60, f"[P170] 等 {who}：周围 {_B.WAIT_SAFE_R} 码内找不到离怪 30 码以上的退点，不挪")
            return False
        tx, ty = _best[1], _best[2]
    _B.log(m.a, f"[等人] 等 {who} 的地方是怪群旁（{dense or f'眼前 {_B.CROWD_R} 码内 {len(near)} 只'}），"
             f"先退到 {[round(tx), round(ty)]} 再等")
    if getattr(m, "_following", False):
        m.a.call("stop_follow")
        m._following = False
    m.a._no_attack_until = now + 15
    m._waitsafe_moves = moved + [now]
    try:
        _B.goto(m.a, tx, ty, m.pos[2], tol=6, timeout=20, max_legs=2)
    except Exception:   # noqa: BLE001
        pass
    return True


def split_names(party):
    """几下就死的怪名（分头打）。至少 3 只、中位数 ≤ SPLIT_KILL_S 秒。"""
    now = _B.time.time()
    out = set()
    for name, v in (party.__dict__.get("_kill_s") or {}).items():
        v = [x for x in v if now - x[0] < _B.SPLIT_WIN_S]
        if len(v) >= 3 and sorted(x[1] for x in v)[len(v) // 2] <= _B.SPLIT_KILL_S:
            out.add(name)
    if out != party.__dict__.get("_split_prev"):
        party._split_prev = out
        if out:
            _B.log(party.leader.a, f"[分头打怪] {sorted(out)} 最近几只都是 {_B.SPLIT_KILL_S:.0f} 秒内打死，"
                                f"打这种怪时大家在队长 {_B.SPLIT_R} 码内各自找怪打")
    return out


def _split_tick(m, party, ents, lp):
    """用户 2026-11-21「怪物几下被打死，需要打这种怪的时候大家分头行动，在附近 50 码内游荡找怪」。
    队长照常选怪；队员在分头模式下不去挤同一只，各自挑队长 50 码内、没人认领、满血、旁边没有别的满血怪的同类怪。
    治疗在有队友血量 <70% 时不分头（留着治疗）。返回 True 表示这一 tick 用掉了。"""
    names = split_names(party)
    if not names or not lp or m.st.get("combat"):
        return False
    try:      # P705：真撤退令（party._retreat / _retreat_goal / 自己的 _no_attack_until）有效时不分头去打
        import watch as _W705
        _src705 = _W705.retreat_source(m)
        if _src705:
            _B.log_every(m.a, "p705split", 20, f"[P705] 撤退令有效（{_src705}），不分头打怪")
            return False
    except Exception:   # noqa: BLE001
        pass
    if _B.time.time() < getattr(party, "_strong_alert_until", 0):
        # P178：10:07–10:09 Dust Devil（19 级游荡）在附近时分头打怪把法师、潜行者各派到 36–45 码外，两人先后被围死。
        # 出现过「高级/稀有怪在打队员」后 10 分钟内不分头，大家留在队长身边
        _B.log_every(m.a, "splitstrong", 120, "[分头打怪] 10 分钟内出现过高级/稀有怪打人，暂不分头，留在队长身边")
        return False
    if m.cls in _B.C.HEALS and m.cls == "priest" and any(
            (x.st.get("hp_pct") or 100) < 70 for x in party.members if x is not m):
        return False
    tgt = next((e for e in ents if e["id"] == party.target), None) if party.target else None
    if tgt is not None and tgt.get("name") not in names:
        return False                                    # 队长在打的不是这种小怪：照常集火
    # P215：21:03 战士、21:12 法师分头去水边 (-9600,1070~1160) 打 Murloc，被 Coastrunner + Raider 成对围死，牧师在 60 码外治疗没到。
    # 血量 <60% 或队友有人在战斗时不分头；候选怪离牧师（治疗）要在 35 码内；候选怪 20 码内不能有第二只活的敌对怪
    if (m.st.get("hp_pct") or 100) < 60 or any(x is not m and x.st.get("combat") for x in party.members):
        return False
    try:      # P829：自拉前自己要在队长 + ≥2 名队友 30 码内（队伍不足 4 人时按有的人数），否则被打时没人接应
        _near829 = [x for x in party.members if x is not m and x.pos and m.pos and _B.dist(x.pos, m.pos) <= 30
                    and (x.st.get("life") or {}).get("state", "alive") == "alive"]
        _need829 = min(3, len(party.members) - 1)
        if m is not party.leader and (party.leader not in _near829 or len(_near829) < _need829):
            _B.log_every(m.a, "p829split", 120, f"[P829] 分头打怪不自拉：30 码内只有 {len(_near829)} 人（需要队长 + 共 {_need829} 人），留在队伍里")
            return False
    except Exception as ex829:   # noqa: BLE001
        _B.log_every(m.a, "p829err2", 300, f"[P829] 分头自拉人数判断出错：{repr(ex829)[:80]}")
    _heal = [x for x in party.members if x is not m and x.cls in _B.C.HEALS and x.st.get("pos")
             and (x.st.get("life") or {}).get("state", "alive") == "alive"]
    lxy = (lp["x"], lp["y"])
    cands = []
    # P249：分头打怪只看击杀秒数，灰怪死得最快所以最容易被选中（20:37 lv9 Riverpaw Runt、20:52 lv5 Defias Cutpurse，队伍 15–17 级，
    # 60 分钟经验 0）。候选怪等级低于队伍最低级 −5 的不去打（灰名无经验）
    _split_floor = (_B._min_lvl(party) or 0) - 5
    for e in ents:
        if e.get("name") not in names or not _B.attackable(e) or e["id"] in party.claimed or e["id"] == party.target:
            continue
        if _split_floor > 0 and (e.get("level") or 99) < _split_floor:
            _B.log_every(m.a, "split_grey", 300, f"[P249] 分头不打 {e.get('name')}（lv{e.get('level')} < {_split_floor}，灰怪无经验）")
            continue
        if (e.get("hp") or {}).get("pct", 100) < 100 or (e.get("target") or {}).get("name"):
            continue                                    # 已经有人在打 / 它在打人
        if _B.T.mob_in_water(m.map, e.get("pos")):          # P610：水里的怪不分头去打
            _B.log_every(m.a, f"p610split:{e['id']}", 120, f"[P610] 分头打怪不选 {e.get('name')}：在 Lake Everstill 水里")
            continue
        if _B.dist(e["pos"], lxy) > _B.SPLIT_R or (e.get("distance") or 99) > 45:
            continue
        if _B._near_strong_spot(party, e["pos"], _B.STRONG_SPOT_R):
            continue                                    # P194 半径 70→150；P187：10 分钟闸门过期后（11:14 / 11:17 两次）仍在 Dust Devil 出没点 70 码内的怪不单独去拉
        if any(o is not e and _B.attackable(o) and (o.get("hp") or {}).get("pct", 100) == 100
               and _B.dist(o["pos"], e["pos"]) < 12 for o in ents):
            continue                                    # 旁边还有满血的怪：拉它会带出第二只
        if any(o is not e and _B.attackable(o) and o.get("alive", True) and _B.dist(o["pos"], e["pos"]) < 20 for o in ents):
            continue                                    # P215：20 码内还有别的活怪（水边 Murloc 成对出现），不单独去
        if _heal and not any(_B.dist((h.st["pos"]["x"], h.st["pos"]["y"]), e["pos"]) <= 35 for h in _heal):
            continue                                    # P215：离所有治疗 >35 码，治疗够不着
        cands.append(e)
    if not cands:
        return False
    e = min(cands, key=lambda x: x.get("distance") or 99)
    if _B._avoid_pull(m, party, e):
        return False
    party.claimed.add(e["id"])
    try:
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        _B.log(m.a, f"[分头打怪] 自己去打 {e['name']}（lv{e.get('level')}，{round(e.get('distance') or 0)} 码）")
        m.fight(e["id"], timeout=30)
    finally:
        party.claimed.discard(e["id"])
    m.loot_nearby(30)
    return True


def _p729_hold_dead(m, party):
    """P729：hold 期间队长占着 m.lock、follower 取不到锁。无锁读 status，倒地 / 灵魂就无锁调 handle_death（放灵魂、跑尸）。
    返回 True 表示我是倒地 / 灵魂（调用方 continue，不去抢锁）。出错只记日志。"""
    try:
        if _B.time.time() - getattr(m, "_p729_st_t", 0) < 3:
            return bool(getattr(m, "_p358_dead", False))
        m._p729_st_t = _B.time.time()
        m.status()
        if (m.st.get("life") or {}).get("state", "alive") == "alive":
            return False
        # P938：用户 2026-11-30「附近有会复活术的牧师就不放灵魂，等他打完来复活」。
        # 原来 hold 期间倒地直接 handle_death，绕过了 await_res（06:25 法师、08:10 盗贼都这样放了灵魂）。
        if (m.st.get("life") or {}).get("state") == "dead" and await_res(m, party):
            _B.log_every(m.a, "p938wait", 60, "[P938] 全队 hold 中倒地，附近有复活者，先不放灵魂（走 await_res）")
            return True
        _B.log_every(m.a, "p729dead", 60, "[P729] 全队 hold 且队长占着我的锁，我已倒地 / 是灵魂：不等锁，直接放灵魂 / 跑尸")
        m.handle_death()
        return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p729err", 120, f"[P729] hold 期间处理死亡出错：{repr(ex)[:100]}")
        return bool(getattr(m, "_p358_dead", False))


def _p925_power_ratio(m, party, att):
    """P925：在场战力 / 怪群战力（_power.assess 的 now / need）。算不出返回 None（调用方不据此否决 hold）。"""
    try:
        if party is None:
            return None
        ents = _B._seen_ents(m)
        byid = {e.get("id"): e for e in ents}
        a2 = [byid.get(a.get("id")) or a for a in att]
        a2 = [a for a in a2 if a.get("pos")]
        if not a2:
            return None
        e = min(a2, key=lambda a: a.get("distance") or _B.dist(m.pos, a["pos"]))
        pa = _B._power.assess(m, party, e, ents)
        return pa["now"] / pa["need"] if pa["need"] > 0 else None
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p925ratioerr", 300, f"[P925] 战力比算不出，不据此否决：{repr(ex)[:80]}")
        return None


def _p925_solo_verdict(m, att, d, hp, can_stand, party=None):
    """P925：落单被打时 P623 / P703 / P806 / P685 原来各自判，对 274–295 码给出相反结论（先 P806「不步行撤过去」→ P685 背离撤，下一拍
    P703「撤不掉原地打」，22:09–22:10 血 36%→33% 死）。统一成一个裁决，d = 最近队友码数：
      run       d ≤P515_RUN_MAX 且追得上（怪都不快、或队友 ≤P703_MATE_NEAR）→ 照 _p515_solo_run 往队友撤
      hold      能站住（P808）且追兵有快怪、撤不掉 → 原地打并自保
      back_away 站不住，或 d >P515_RUN_MAX 且不能原地打 → 脱离技能 + 自疗 + 背离攻击者（P685 / P357），不原地打
    back_away 选定后 P925_LOCK_S 秒内不改成 hold（血回上来也不翻），hold 每次重判（血掉到 P808 线以下立刻改 back_away）。出错按 hold 旧行为。"""
    try:
        now = _B.time.time()
        prev = getattr(m, "_p925_v", None)
        if prev and prev[0] == "back_away" and now - prev[1] < _B.P925_LOCK_S:
            return "back_away"
        fast = any(_B._mob_speed(a.get("name")) >= 1.0 for a in att) \
            and not all(((a.get("hp") or {}).get("pct", 100)) < 30 for a in att)
        if d <= _B.P515_RUN_MAX and not (fast and d > _B.P703_MATE_NEAR):
            return "run"
        if can_stand and fast and d > _B.P703_MATE_NEAR:
            # P925（重开，P930）：05:48 盗贼 89% 血、2 只同级怪、Vanish 刚放完，旧裁决只看 P808（血 ≥50% 就算站得住）选 hold，25 秒死。
            # hold 另外要求：①P576 脱离技能 P925_ESC_S 秒内没放过（放成功后怪脱战，该往队友走，不是留下）；
            # ②血 ≥P925_HOLD_HP%；③在场战力 / 怪群战力 ≥P925_HOLD_RATIO（_power.assess，和 P515 同口径）。
            # 任一不满足改 back_away（P925_LOCK_S 秒内不翻）；d >P515_RUN_MAX 时 back_away 走锚点 / 背离撤，不会无限期（锁到期重判）。
            why = ""
            if now - getattr(m, "_p576_t", 0) < _B.P925_ESC_S and getattr(m, "_p576_last", None) == "used":
                why = f"{round(now - m._p576_t)} 秒前刚放过脱离技能"
            elif hp < _B.P925_HOLD_HP:
                why = f"血 {round(hp)}% <{_B.P925_HOLD_HP}%"
            else:
                ratio = _p925_power_ratio(m, party, att)
                if ratio is not None and ratio < _B.P925_HOLD_RATIO:
                    why = f"战力比 {ratio:.2f} <{_B.P925_HOLD_RATIO}"
            if not why:
                return "hold"
            _B.log_every(m.a, "p925nohold", 20, f"[P925] 本可原地打但{why}，改 back_away（往队友 / 锚点撤，不原地打）")
        m._p925_v = ("back_away", now)
        return "back_away"
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p925verr", 300, f"[P925] 落单裁决出错，按原地打：{repr(ex)[:80]}")
        return "hold"


def _p925_call(m, party, att, d, mate_name):
    """P925：喊人。落单的人撤不掉 / 站不住时，写 party._help_call = {name, pos, t}，队长 tick 看到后（P925_CALL_S 秒内有效）带全队往他的位置走
    （leader_tick 包装 _p925_help_leader）。P925_CALL_D 码外不喊。10 秒限频，同一个人只保留最新一条。"""
    try:
        if party is None or d > _B.P925_CALL_D or m is party.leader:
            return
        hc = getattr(party, "_help_call", None)
        if hc and hc.get("name") == m.name and _B.time.time() - hc.get("t", 0) < 10:
            return
        party._help_call = {"name": m.name, "pos": (m.pos[0], m.pos[1], m.pos[2]), "t": _B.time.time(), "d": d, "logged": False}
        _B.log(m.a, f"[P925] 喊人：{m.name} 在 ({round(m.pos[0])},{round(m.pos[1])}) 被 {len(att)} 只怪打，队友 {mate_name} {round(d)} 码")
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p925callerr", 300, f"[P925] 喊人出错：{repr(ex)[:80]}")


def _p776_hold(m, party=None):
    """P776：P623 / P703 / P738 选了「原地打」：记 m._solo_hold_until，并取消还没到期的撤退令（no_attack_until / retreat_goal），
    否则 P592 / P657 同秒写撤退令把还手挡掉（Linyeshtwo 08:52 81% 血 24 秒死、没有攻击记录）。"""
    try:
        now = _B.time.time()
        # P808：血 <50% 且没有自保 / 接应时，撤退令有效期内以撤退为准，不取消（P592 的撤退令不被「原地打」覆盖）
        if (getattr(m.a, "_no_attack_until", 0) > now or getattr(m.a, "_retreat_goal", None)) and not _B._p808_can_stand(m, party):
            return
        m._solo_hold_until = now + _B.P776_HOLD_S
        if getattr(m.a, "_no_attack_until", 0) > now or getattr(m.a, "_retreat_goal", None):
            m.a._no_attack_until = 0
            m.a._retreat_goal = None
            _B.log_every(m.a, "p776cancel", 20, "[P776] 已决定原地打，取消还没到期的撤退令，允许还手")
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p776err", 300, f"[P776] 记原地打标记出错：{repr(ex)[:80]}")


def _p836_note_swarm(party, pos, txt):
    """P836：赶路战力 / P441 判「全队打不过 / 要等人」的怪群，记到 party._p836_swarm=(时间, x, y, 说明)，
    供 _p738_weak_att / _p776_holding / watch.peel / watch.pick_assist 读（原来各入口只数 1–2 只打过来的怪，不知道 1–10 秒前已判过怪群）。"""
    try:
        if party is not None and pos:
            party._p836_swarm = (_B.time.time(), pos[0], pos[1], str(txt)[:60])
    except Exception:   # noqa: BLE001
        pass


def _p776_holding(m, party=None):
    if _B.time.time() >= getattr(m, "_solo_hold_until", 0):
        return False
    # P836：持锁期间附近怪群刚判「全队打不过」，解除原地打的锁，让 P592 / P657 往队长 / 灵魂医者撤（01:25:46 锁住后怪群涨到 8 只团灭）
    _sw = _B._p836_swarm(m, party if party is not None else getattr(m, "_party", None))
    if _sw:
        m._solo_hold_until = 0
        _B.log_every(m.a, "p836unlock", 20, f"[P836] 怪群刚判打不过（{_sw}），解除原地打的锁，走撤退")
        return False
    return True


def _p966_in_dungeon(m):
    """P966 B：自己在副本图（dungeon.STEP_IN 里的 map，如 36），不看队长在哪。副本里没有主世界撤退点 / 营地圈 / 本地 nav 网格，不发撤退令。"""
    try:
        import dungeon as _dg
        return m.map in _dg.STEP_IN
    except Exception:   # noqa: BLE001
        return False


def _p963_alone_inside(m, party):
    """P963：自己在副本图（dungeon.STEP_IN 里的 map，如 36）而队长不在这张图：主世界坐标 / 撤退点 / 追队规则在这里都不适用。"""
    try:
        import dungeon as _dg
        if m.map in _dg.STEP_IN and party is not None and party.leader is not None and party.leader.map != m.map:
            return True
    except Exception:   # noqa: BLE001
        pass
    return False


def _p963_clear_state(a):
    """P963：清掉主世界的撤退 / 冲刺 / 换方向状态（地图切换时用）。"""
    a._retreat_goal = None
    a._no_attack_until = 0
    a._p784_an = None
    a._p784_block = 0
    a._dash_until = 0
    a._p592_t = []
    a._solo_hold_until = 0


def _p963_map_switch(m, party):
    """P963：22:10–22:12 进死亡矿井(map 36)后撤退目标仍是入口主世界坐标（离撤退点 11376 码），人朝 -x 冲进矿里死 2 人。
    本 tick 的 map 与上一 tick 不同就清撤退状态；目标登记时的 map 与当前 map 不同也清。没有任何封锁，只清状态。"""
    try:
        cur = m.map
        prev = getattr(m.a, "_p963_map", None)
        if prev is not None and cur is not None and cur != prev:
            _p963_clear_state(m.a)
            m._retreat_fail = None
            _B.log_every(m.a, "p963sw", 10, f"[P963] {m.name} map {prev}→{cur}，清撤退状态")
        if cur is not None:
            m.a._p963_map = cur
        _gm = getattr(m.a, "_retreat_goal_map", None)
        if getattr(m.a, "_retreat_goal", None) and _gm is not None and cur is not None and _gm != cur:
            m.a._retreat_goal = None
            _B.log_every(m.a, "p963gm", 10, f"[P963] 撤退点是 map {_gm} 的坐标，我在 map {cur}，撤退目标作废")
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p963err", 300, f"[P963] 地图切换处理出错：{repr(ex)[:80]}")


def await_res(m, party):
    """P89 第 3 条：倒地后队里有人能复活我 → 先不释放灵魂，每 3 秒接受一次复活请求，最多 RES_WAIT_MAX 秒。
    返回 True 表示还在等（这一 tick 用掉了）。"""
    if party is None:
        return False
    # 用户 2026-11-30「牧师在有复活技能的情况下，附近队员死亡，优先牧师战斗后复活，不要释放灵魂」：
    # 原来要求复活者「此刻不在战斗」（can_res），而队友多半是在战斗中死的，牧师正在打 → 判成没人能复活，立刻释放灵魂跑尸。
    # 改成：附近有活着、会复活术的队友（在不在战斗都算）就等，最多 RES_WAIT_COMBAT 秒；复活者也死了才释放
    _rezzers = [x for x in party.members if x is not m and _B._alive(x)
                and any(x.spell(s) for s in _B.T.RES_SPELLS) and _B.dist(x.pos, m.pos) < _B.RES_NEAR_R]
    if _rezzers:
        t0 = getattr(m, "_res_wait_t", 0)
        if not t0 or _B.time.time() - t0 > _B.RES_WAIT_COMBAT + 120:
            m._res_wait_t = t0 = _B.time.time()
            _B.log(m.a, f"倒地，{_rezzers[0].name} 会复活术（在附近），不释放灵魂，等他打完来复活（最多 {_B.RES_WAIT_COMBAT} 秒）")
        if _B.time.time() - t0 <= _B.RES_WAIT_COMBAT:
            m.a.call("accept_resurrect")
            if (m.status().get("life") or {}).get("state") == "alive":
                _B.log(m.a, "队友复活了我，不用跑尸")
                m._res_wait_t = 0
                m._post_res = True
                return True
            _B.time.sleep(3)
            return True
    t0 = getattr(m, "_res_wait_t", 0)
    if not t0 or _B.time.time() - t0 > _B.RES_WAIT_MAX + 120:     # 新的一次死亡（P93：等待上限可能延到 +60）
        m._res_extra = False
        rez = [x for x in party.members if x is not m and _B._can_res_safe(x)
               and _B.dist(x.pos, m.pos) < 80]
        if not rez:
            return False
        m._res_wait_t = t0 = _B.time.time()
        _B.log(m.a, f"倒地，{rez[0].name} 会复活术，先等 {_B.RES_WAIT_MAX} 秒不释放灵魂")
    rc = getattr(party, "_res_clear", None)
    hunt_t = getattr(party, "_hunt_t", 0)
    # P93 第 2 条：队长在清尸体旁的怪时继续等，最多再等 60 秒
    if (rc and _B.time.time() - rc[1] < 90) or _B.time.time() - hunt_t < 20:
        m._res_extra = True
    limit = _B.RES_WAIT_MAX + (60 if getattr(m, "_res_extra", False) else 0)
    if _B.time.time() - t0 > limit:
        m._res_extra = False
        return False
    if not any(_B._can_res_safe(x) for x in party.members if x is not m):
        _B.log(m.a, "能复活我的队友也倒了 / 进了战斗，释放灵魂")
        m._res_wait_t = _B.time.time() - _B.RES_WAIT_MAX - 1
        return False
    m.a.call("accept_resurrect")
    if (m.status().get("life") or {}).get("state") == "alive":
        _B.log(m.a, "队友复活了我，不用跑尸")
        m._res_wait_t = 0
        m._post_res = True
        return True
    _B.time.sleep(3)
    return True


def _p973_trail_pt(m, party, atts):
    """P973：来路点。先用全队 60–180 秒前的 _p948_trail_pt；没有就退到自己 _P948_TR 里 20–60 秒前、离当前攻击者 >30 码的位置。都没有返回 None（调用方写日志并继续冲）。"""
    _tp = _p948_trail_pt(m, party)
    if _tp:
        return _tp
    try:
        now = _B.time.time()
        mobs = [tuple(a["pos"][:2]) for a in atts if a.get("pos")]
        for (t, x, y, z) in reversed(_B._P948_TR.get(m.name, [])):
            if 20 <= now - t <= 60 and (not mobs or min(_B.dist((x, y), q) for q in mobs) > 30):
                return (x, y, z)
    except Exception:   # noqa: BLE001
        pass
    return None


def _p960_dash_tick(m, party, st):
    """P960：冲入口模式 party 级：成员线程在 common_tick 最前面直接往入口跑，≤55 码 enter_dungeon。
    早于 P948 固守 / 全队撤 / P657·P662 / 协助 / 拾取 / 治疗，不嘲讽、不协助。到期（120 秒）或进了副本即解除，没有任何封锁。"""
    try:
        ep = _B._p960_dash_ep(party)
        if not ep or m.map != 0 or (st.get("life") or {}).get("state") not in (None, "alive"):
            return False
        try:      # P966 A：m.map 可能是上个 tick 的旧值，进了本再调 enter_dungeon 会出本；读真实 map
            _s966 = m.a.call("status") or {}
            _mp966 = int(str(_s966.get("position", "")).split()[3]) if _s966.get("position") else 0
            if _mp966 != 0:
                return False
        except Exception:   # noqa: BLE001
            pass
        try:      # P966 D：复活虚弱期的人不参加冲入口（凑齐后在医者处带上；不是推迟，健康的人不受影响）
            if _B.res_sick_left(m) > 0 or getattr(m, "_post_res", False):
                _B.log_every(m.a, "p966sick", 60, f"[P966] {m.name} 复活虚弱，不参加冲入口，留在医者处等队长来接")
                return False
        except Exception:   # noqa: BLE001
            pass
        d = _B.dist(m.pos, ep)
        if d > _B.P960_DASH_FAR:
            return False
        try:      # P966 E：冲不到就别冲（血量降速 × 路程时间 > 剩余血量，或远处低血被 ≥3 只围）：沿来路点出圈，队友进本后再按 P960 冲
            _hp = st.get("hp_pct")
            _atts = [x for x in (st.get("attacker_details") or []) if (x.get("distance") or 99) <= 40]
            if _hp is not None and d > 65:
                _h = getattr(m, "_hp_hist", []) or []
                _rate = 0.0
                if len(_h) >= 2 and _h[-1][0] - _h[0][0] >= 3:
                    _rate = max(0.0, (_h[0][1] - _h[-1][1]) / (_h[-1][0] - _h[0][0]))   # 每秒掉的血量百分点
                _eta = d / 6.0
                if len(_atts) >= 3:
                    try:      # 冲的途中被 ≥3 只围：先放职业脱离技能（新星 / 闪现 / 消失 / 盾）
                        _B._p576_escape(m, _atts, hold_ok=False, party=party)
                    except Exception:   # noqa: BLE001
                        pass
                if _atts and ((_hp - _rate * _eta < 15 and _rate > 0) or (d > 150 and _hp < 50 and len(_atts) >= 3)):
                    _tp = _p973_trail_pt(m, party, _atts)      # P973：没有全队来路点时退到自己 20–60 秒前的位置
                    if not _tp:      # P978：没有来路点时不再「继续冲」，改成背离攻击者
                        if _B._p978_flee_no_trail(m, party, d, _hp, _atts):
                            return True
                    if _tp:
                        _B.log_every(m.a, "p966e", 15, f"[P966] {m.name} 离入口 {round(d)} 码 hp {round(_hp)}% 攻击者 {len(_atts)}（降速 {_rate:.1f}%/秒，预计 {round(_eta)} 秒），"
                                                  f"冲不到，沿来路点 {[round(_tp[0]), round(_tp[1])]} 出圈，队友进本后再冲")
                        m.a.call("move_to", x=_tp[0], y=_tp[1], z=_tp[2])
                        _B.time.sleep(2)
                        return True
        except Exception as _e966:   # noqa: BLE001
            _B.log_every(m.a, "p966eerr", 300, f"[P966] 冲得到判断出错：{repr(_e966)[:80]}")
        try:      # P967：冲入口有效期内登记入口为唯一撤退点（_p533_goal 据此拒绝别处的撤退目标），清掉指向别处的旧撤退目标，复用 P965 的 _camp_plan 锁
            _dd967 = party.__dict__.get("_dng_dash")
            m.a._p967_dash = (_dd967[0], tuple(ep))
            _rg967 = getattr(m.a, "_retreat_goal", None)
            if _rg967 and _B.dist((_rg967[1], _rg967[2]), ep) > 40:
                m.a._retreat_goal = None
                _B.log_every(m.a, "p967clr", 15, f"[P967] {m.name} 冲入口中，清掉指向 {[round(_rg967[1]), round(_rg967[2])]} 的撤退目标，撤退点 = 入口")
            party._camp_plan = (_dd967[0], ep[0], ep[1], "P967 入口")
        except Exception as _e967:   # noqa: BLE001
            _B.log_every(m.a, "p967err", 300, f"[P967] 登记入口撤退点出错：{repr(_e967)[:80]}")
        m.a._dash_until = _B.time.time() + 20          # P960：单独字段，P657 / P662 / P199 / P533 不认它（不再冒充撤退令）
        if (getattr(m.a, "_no_attack_until", 0) or 0) > _B.time.time():
            m.a._no_attack_until = 0                # 旧撤退令会把人往撤退点拉回，冲入口时清掉（只在冲入口有效期内）
        _B.log_every(m.a, "p960dash", 10, f"[P960] 冲入口：离入口 {round(d)} 码，直接跑，不协助 / 不固守 / 不撤（攻击者 {len(st.get('attacker_details') or [])}）")
        # P960 重开：_p533_goal 40 秒到点失效 → 每个 tick 都刷新为 90 秒
        _B._p533_goal(m.a, ep[0], ep[1], secs=90)
        # P960 重开：离入口 >400 码且正在战斗的人先打完眼前的怪（不是封锁，战斗结束立刻冲）
        if d > 400 and (st.get("combat") or st.get("attacker_details")):
            _B.log_every(m.a, "p960far_fight", 20, f"[P960] 离入口 {round(d)} 码且在战斗，先打完眼前的怪再冲")
            return False
        if d > _B.P960_ENTER_R:
            _t0 = _B.time.time()
            _d0 = d
            _how, _ret = "nav", None
            # P960 重开：goto 的 timeout 是每段时限不是总时限（单次调用 40–50 秒），改成自己按墙钟限时的短步（本 tick ≤8 秒）
            _stall = getattr(m.a, "_p966_stall", 0)
            if _stall >= 2:      # P966 G：连续 2 个 tick 缩短 <20 码，不再 _walk，直接 move_to 入口（服务器寻路）
                try:
                    m.a.call("move_to", x=ep[0], y=ep[1], z=ep[2])
                    _how = "move_to"
                    _B.log_every(m.a, "p966g", 10, f"[P966] {m.name} 冲入口原地不动（连续 {_stall} 个 tick 缩短 <20 码），改 move_to 入口；"
                              f"z={round(_B._lib.pos(m.a)[2], 1)} 攻击者 {len(st.get('attacker_details') or [])} "
                              f"_no_attack_until={round((getattr(m.a, '_no_attack_until', 0) or 0) - _B.time.time())}s "
                              f"_following={getattr(m, '_following', None)} _p533 登记 {round(_B.time.time() - (getattr(m.a, '_p784_an', None) or [0, 0, 0, 0, 0])[4])}s 前")
                    for _seg in range((_B.P960_TICK_S - 2) // 2):      # P973：原来盲睡 6 秒，改 2 秒一段，每段按当前 status 复核掉血
                        _B.time.sleep(2)
                        d = _B.dist(_B._lib.pos(m.a), ep)
                        if d <= _B.P960_ENTER_R or _B._p969_dash_bail(m, party, d):
                            if d > _B.P960_ENTER_R:
                                return True
                            break
                    d = _B.dist(_B._lib.pos(m.a), ep)
                except Exception:   # noqa: BLE001
                    pass
            try:
                while _stall < 2 and _B.time.time() - _t0 < _B.P960_TICK_S and d > _B.P960_ENTER_R:
                    _here = tuple(_B._lib.pos(m.a))
                    _wp = None
                    try:
                        _path = _B._lib._nav.find_path(m.map, _here, (ep[0], ep[1], ep[2])) if _B._lib._nav else None
                    except Exception:   # noqa: BLE001
                        _path = None
                    if _path:
                        for _w in _path[1:]:
                            if _B.dist(_here, _w) >= 30:
                                _wp = _w
                                break
                        if _wp is None:
                            _wp = _path[-1]
                    else:
                        _how = "walk"
                        _wp = (ep[0], ep[1], ep[2])
                    _wz = _wp[2] if len(_wp) > 2 else ep[2]
                    _ret = _B._lib._walk(m.a, _wp[0], _wp[1], _wz, 6, 3)      # P969 C：每段 ≤3 秒（原 6），段间复核冲不到条件
                    d = _B.dist(_B._lib.pos(m.a), ep)
                    if _B._p969_dash_bail(m, party, d):
                        return True
            except _B._lib.UnderAttack:
                _ret = "UnderAttack"
            d = _B.dist(_B._lib.pos(m.a), ep)
            _last = getattr(m.a, "_p960_last", None)
            _rem = d      # P974：路径剩余长度（绕弧路线直线距离不缩短但路程在缩短），无 nav 路径时退回直线距离
            try:
                _pp = _B._lib._nav.find_path(m.map, tuple(_B._lib.pos(m.a)), (ep[0], ep[1], ep[2])) if _B._lib._nav else None
                if _pp and len(_pp) > 1:
                    _rem = sum(_B.dist(_pp[_i], _pp[_i + 1]) for _i in range(len(_pp) - 1))
            except Exception:   # noqa: BLE001
                pass
            _lastrem = (_last[2] if _last and len(_last) > 2 else (_last[1] if _last else None))
            m.a._p960_last = (_B.time.time(), d, _rem)
            try:      # P966 G：进度看门（上个 tick 在 40 秒内才算连续）；P974：改按路径剩余长度判断
                if _last and _B.time.time() - _last[0] < 40 and _lastrem is not None and _lastrem - _rem < 20:
                    if _last[1] - d < 5:      # P974：位置几乎没动，记一行诊断（五人同时停在离入口 208 码，原因未证实）
                        _B.log_every(m.a, "p974", 10, f"[P974] {m.name} here={[round(x) for x in _B._lib.pos(m.a)[:2]]} 距入口 {round(d)} 码 "
                                  f"路程剩 {round(_rem)} 码 走法 {_how} 返回 {str(_ret)[:20]} 攻击者 {len(st.get('attacker_details') or [])}，下个 tick 起 move_to 入口")
                    m.a._p966_stall = getattr(m.a, "_p966_stall", 0) + 1
                else:
                    m.a._p966_stall = 0
            except Exception:   # noqa: BLE001
                pass
            _B.log_every(m.a, "p960trk", 2, f"[P960轨迹] {m.name} 距入口 {round(d)} 码（上个 tick {round(_last[1]) if _last else round(_d0)} 码，"
                      f"用时 {round(_B.time.time() - _t0, 1)} 秒）hp {(st.get('hp_pct') if st.get('hp_pct') is not None else '?')}% "
                      f"攻击者 {len(st.get('attacker_details') or [])} 走法 {_how} 返回 {str(_ret)[:20]} "
                      f"位置 {[round(x) for x in _B._lib.pos(m.a)[:2]]} 路程剩 {round(_rem)} 码（上个 tick {round(_lastrem) if _lastrem is not None else '?'}）")      # P974：补位置和路程剩余，直线距离在绕弧路线上不变不等于原地不动
        if d <= _B.P960_ENTER_R + 10:
            import dungeon as _dg_in
            if _B.time.time() - (getattr(m.a, "_enter_t", 0) or 0) < 10:      # P966 A：队长线程刚替我调过 enter_one，别重复调
                return True
            r_ = _dg_in.enter_one(m.a)
            _B.log_every(m.a, "p960enter", 10, f"[P960] 冲入口 enter_dungeon：{str(r_)[:80]}")
        return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p960err", 300, f"[P960] 冲入口出错：{repr(ex)[:100]}")
        return False


def _p948_scope(m, party):
    try:
        if _B._p960_dash_ep(party):      # P948 / P960：冲入口模式有效时不固守（固守把队长留在营里、其余人被撤退令拉回）
            return False
        return m.map == 0 and party is not None and _B._min_lvl(party) < 27 and _B.dist(m.pos, _B.P948_ENT) <= _B.P948_RING
    except Exception:   # noqa: BLE001
        return False


def _p948_note_trail(party):
    """P948：每个 leader_tick 记全队活人的位置轨迹（每 4 秒一点，留 240 秒），供「来路点」用。"""
    try:
        now = _B.time.time()
        for x in party.members:
            p = x.st.get("pos")
            if not p or not _B._alive(x) or x.map != 0:
                continue
            tr = _B._P948_TR.setdefault(x.name, [])
            if not tr or now - tr[-1][0] >= 4:
                tr.append((now, p["x"], p["y"], p.get("z", 0)))
            while tr and now - tr[0][0] > 240:
                tr.pop(0)
    except Exception:   # noqa: BLE001
        pass


def _p948_mob_pts(m, party):
    pts = []
    for x in party.members:
        for a in (x.st.get("attacker_details") or []):
            if a.get("pos"):
                pts.append((a["pos"][0], a["pos"][1]))
    try:
        for e in _B._seen_ents(m):
            if e.get("alive", True) and e.get("reaction") == "hostile" and e.get("pos"):
                pts.append((e["pos"][0], e["pos"][1]))
    except Exception:   # noqa: BLE001
        pass
    return pts


def _p948_trail_pt(m, party):
    """P948：来路点。全队 60–180 秒前走过的位置里，离队长 40–120 码、离最近怪 >30 码、路程合格的，取离自己最近的。没有返回 None。"""
    try:
        now = _B.time.time()
        L = party.leader.pos
        mobs = _p948_mob_pts(m, party)
        c = []
        for tr in list(_B._P948_TR.values()):
            for (t, x, y, z) in tr:
                if not (_B.P948_TRAIL_AGE[0] <= now - t <= _B.P948_TRAIL_AGE[1]):
                    continue
                if not (_B.P948_TRAIL_LD[0] <= _B.dist((x, y), L) <= _B.P948_TRAIL_LD[1]):
                    continue
                if mobs and min(_B.dist((x, y), q) for q in mobs) <= _B.P948_TRAIL_MOB:
                    continue
                c.append((_B.dist((x, y), m.pos), x, y, z))
        c.sort()
        for _d, x, y, z in c[:8]:
            if _B._p948_path_ok(m, (x, y)):
                return (x, y, z)
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p948trerr", 300, f"[P948] 选来路点出错：{repr(ex)[:80]}")
    return None


def _p948_tank(party):
    """P948：坦克 = 活着的圣骑士 / 战士里血 >50% 且等级最高的；没有就取队长。"""
    c = [x for x in party.members if _B._alive(x) and x.cls in ("paladin", "warrior") and (x.st.get("hp_pct") or 100) > 50]
    if c:
        return max(c, key=lambda x: (x.level or 0, x is party.leader))
    return party.leader


def _p948_has_escape(x):
    try:
        sp = _B.ESCAPE_SPELLS.get(x.cls) or {}
        cd = x.__dict__.get("_cd", {})
        return any(x.spell(n) and cd.get(n, 0) <= _B.time.time() for k in ("self", "near") for n in sp.get(k, []))
    except Exception:   # noqa: BLE001
        return False


def _p948_lethal(party, atts):
    """稀有 / 比队伍最低高 STRONG_FLEE_GAP 级的怪：不是围攻问题，留给原来的 P190 全队撤。"""
    mn = _B._min_lvl(party)
    return any(_B._rare_mob(a.get("name") or "") or (a.get("level") and mn and a.get("level") >= mn + _B.STRONG_FLEE_GAP) for a in atts)


def _p948_exit(party):
    """P948：固守的出口。返回原因或 None。"""
    try:
        healers = [x for x in party.members if x.cls == "priest"]
        if healers and not any(_B._alive(h) for h in healers):
            return "治疗阵亡"
        tank = _p948_tank(party)
        if tank and _B._alive(tank) and (tank.st.get("hp_pct") or 100) < _B.P948_EXIT_TANK_HP and not _p948_has_escape(tank):
            return f"坦克 {tank.name} 血 {tank.st.get('hp_pct')}% <{_B.P948_EXIT_TANK_HP}% 且没有脱离技能"
        n = 0
        ids = set()
        for x in party.members:
            for a in (x.st.get("attacker_details") or []):
                if (a.get("distance") or 99) <= 45 and a.get("id"):
                    ids.add(a["id"])
        if len(ids) >= _B.P948_EXIT_MOBS:
            return f"45 码内同时 {len(ids)} 只怪"
    except Exception:   # noqa: BLE001
        pass
    return None


def _p948_start_hold(m, party, why):
    """P948：发「收缩令」：清掉全队撤退令 / 免打断期，允许还手；P948_HOLD_CAP_S 秒内就地固守。"""
    now = _B.time.time()
    h = getattr(party, "_p948_hold", None)
    if not h or h["until"] < now:
        party._p948_hold = {"t0": now, "until": now + _B.P948_HOLD_CAP_S}
        _B.log_every(m.a, "p948hold", 30, f"[P948] {why}：就地收缩固守（全队往坦克 {_B.P948_STAY_R} 码内靠拢，打到怪死光；最长 {_B.P948_HOLD_CAP_S} 秒），不撤")
    party._retreat = None
    party._retreat_last = None
    for x in party.members:
        x.a._no_attack_until = 0
        x.a._retreat_goal = None


def _p948_gate(m, party, why):
    """P948：_retreat_from 开头调。范围内且围攻（不是稀有 / 高级怪）时：固守中且没出口 → 返回 True（本次不发撤退令）；
    还没固守但合计 ≥P948_TRIGGER_N 只怪 → 进入固守并返回 True。出口成立 / 非围攻 / 范围外 → False（继续原选点，选点处另有路程闸）。"""
    try:
        if not _p948_scope(m, party):
            return False
        if _B._p965_dash(m, party, f"{why}（撤退入口）"):      # P965：撤退前先看能不能直接冲入口进本，不另选撤退点
            return True
        atts = [a for x in party.members for a in (x.st.get("attacker_details") or []) if (a.get("distance") or 99) <= 40]
        if _p948_lethal(party, atts):
            return False
        h = getattr(party, "_p948_hold", None)
        active = bool(h and h["until"] > _B.time.time())
        if active and not atts:        # 怪死光 = 固守结束
            party._p948_hold = None
            active = False
        ex = _p948_exit(party)
        if ex:
            _B.log_every(m.a, "p948exit", 30, f"[P948] 固守出口：{ex}，改撤（只撤来路点 / ≤{_B.P948_RUN_MAX} 码合格点）")
            party._p948_hold = None
            return False
        if active:
            return True
        n = _B._p942_team_siege(party)[0]
        if n >= _B.P948_TRIGGER_N:
            _p948_start_hold(m, party, f"{why}，全队合计 {n} 只怪围攻，没有出口条件")
            return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p948gerr", 300, f"[P948] 判断出错：{repr(ex)[:80]}")
    return False


def _p948_siege(m, party, near_att):
    """P948：common_tick 战斗分支入口。范围内固守中（或全队 / 自己被 ≥3 只怪围且非稀有 / 高级怪）：
    坦克原地接怪；其他人离坦克 >25 码就往坦克靠拢（法师被近身先冰霜新星再往坦克方向后撤）；已靠拢则返回 "fight"（交给还手，不撤）。
    返回 None（不适用）/ True（本 tick 用掉）/ "fight"。"""
    try:
        if party is None or not _B._alive(m) or not _p948_scope(m, party):
            return None
        h = getattr(party, "_p948_hold", None)
        active = bool(h and h["until"] > _B.time.time())
        mine = [a for a in near_att if (a.get("distance") or 99) <= 40]
        if (len(mine) >= 2 or _B._p942_team_siege(party)[0] >= _B.P948_TRIGGER_N) and _B._p965_dash(m, party, "营内被围"):
            return True       # P965：冲入口模式已写入，下个 tick 起 _p960_dash_tick 接管
        if _p948_lethal(party, mine):
            return None
        if not active:
            if _B._p942_team_siege(party)[0] < _B.P948_TRIGGER_N and len(mine) < _B.P948_TRIGGER_N:
                return None
            ex = _p948_exit(party)
            if ex:
                return None
            _p948_start_hold(m, party, "被围攻")
        else:
            ex = _p948_exit(party)
            if ex:
                _B.log_every(m.a, "p948exit", 30, f"[P948] 固守出口：{ex}，改撤来路点")
                party._p948_hold = None
                mob = next((a["pos"] for a in mine if a.get("pos")), m.pos)
                _B._retreat_from(m, party, mob, f"P948 固守出口：{ex}", d=100)
                return True
        m.a._no_attack_until = 0           # P948：收缩令期间不禁止还击（P199 / P657 / P904）
        m.a._retreat_goal = None
        tank = _p948_tank(party)
        if tank is None or tank is m or not tank.pos:
            return "fight"
        dt = _B.dist(m.pos, tank.pos)
        if not _B._alive(tank) or tank.map != m.map or dt > _B.P965_SHRINK_MAX:
            # P965：22:41:44–22:42:17 收缩目标是已死 / 548 码外的队长，从营里直线走过去穿 Riverpaw 圈死人。
            # 坦克死了 / 在别图 / 离我 >150 码时不收缩，就地还手（不改撤退令，其余逻辑照旧）
            _B.log_every(m.a, "p965shrink", 30, f"[P965] 坦克 {tank.name} {'已死' if not _B._alive(tank) else ('在别图' if tank.map != m.map else '离我 %d 码' % round(dt))}，"
                                             f"不往他收缩（>{_B.P965_SHRINK_MAX} 码不走），就地还手")
            return "fight"
        close = [a for a in mine if (a.get("distance") or 99) <= 10]
        if m.cls == "mage" and close:
            if _B.T.try_cast(m, ["Frost Nova"]):
                _B.log_every(m.a, "p948nova", 10, "[P948] 法师被近身：冰霜新星后往坦克方向后撤 15 码")
                dx, dy = tank.pos[0] - m.pos[0], tank.pos[1] - m.pos[1]
                nn = max(1.0, (dx * dx + dy * dy) ** 0.5)
                k = min(15.0, nn) / nn
                m.a.call("move_to", x=m.pos[0] + dx * k, y=m.pos[1] + dy * k, z=m.pos[2])
                _B.time.sleep(1.5)
                return True
        if dt > _B.P948_STAY_R:
            if getattr(m, "_following", False):
                m.a.call("stop_follow")
                m._following = False
            _B.log_every(m.a, "p948join", 10, f"[P948] 收缩：离坦克 {tank.name} {round(dt)} 码，往他靠拢（≤{_B.P948_STAY_R} 码）再还手")
            m.a.call("move_to", x=tank.pos[0], y=tank.pos[1], z=tank.pos[2])
            _B.time.sleep(1.5)
            return True
        return "fight"
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p948err", 300, f"[P948] 固守出错：{repr(ex)[:100]}")
        return None


def _emerg_mate_need(f, party):
    """P717：全队办事 hold 时，队友（含队长）40 码内 hp <70% 且被 ≥1 只怪打，返回该队友名，否则 None。
    原来只有「自己被怪打」的队员才被放手线程接管，没被打的治疗 / 输出一直 sleep，眼看主坦被围死（17:17 a2 28 秒掉到 0）。"""
    try:
        fs = f.a.call("status")
        fp = (fs or {}).get("pos") or {}
        for x in party.members:
            if x is f:
                continue
            xs = x.a.call("status")
            if not isinstance(xs, dict) or (xs.get("life") or {}).get("state") != "alive" or xs.get("flying"):
                continue
            if (xs.get("hp_pct") or 100) >= _B.EMERG_MATE_HP or not _B._emerg_attackers(xs):
                continue
            xp = xs.get("pos") or {}
            if fp.get("x") is None or xp.get("x") is None or _B.dist((fp["x"], fp["y"]), (xp["x"], xp["y"])) <= _B.EMERG_MATE_R:
                return x.name
    except Exception as ex:   # noqa: BLE001
        _B.log_every(f.a, "p717_err", 300, f"[P717] 查队友受攻击出错：{repr(ex)[:100]}")
    return None


def _wait_group_hunt(m, party, any_mob=False):
    try:
        st = m.st or {}
        if _B.res_sick_left(m) > 0 or (st.get("hp_pct") or 100) < _B.WAIT_HUNT_HP or st.get("combat"):
            return False
        pw = st.get("power") or {}
        if pw.get("type") == "mana" and (pw.get("pct") or 100) < 40:
            return False
        mates = [x for x in party.members if x is not m and (x.st.get("life") or {}).get("state", "alive") == "alive"
                 and x.st.get("pos") and _B.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) <= 30 and _B.res_sick_left(x) <= 0]
        if len(mates) < _B.WAIT_HUNT_MATES:
            return False
        cur = party.__dict__.get("_wait_hunt")
        if cur and cur[0] != m.name and _B.time.time() - cur[1] < 20:
            return False                                   # 队友刚挑了一只，跟着协助（被动协助），不自己再开
        e, title = _B._opp_target(m, party, any_mob=any_mob)
        if not e:
            return False
        party._wait_hunt = (m.name, _B.time.time())
        party.__dict__.setdefault("_opp_tried", {})[e["id"]] = _B.time.time() + _B.OPP_RETRY_S
        _B.log_every(m.a, f"waithunt:{e['id']}", 60,
                  f"[等人顺手打] 原地等队长，身边有 {len(mates)} 个队友；{round(e.get('distance') or 0)} 码外有 {e['name']}"
                  f"（{e.get('level')} 级，[{title}] 要的），在场的人打得过，先去打")
        m.fight(e["id"], timeout=60)
        m.loot_nearby(40)
        return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "waithunt_err", 600, f"[等人顺手打] 出错：{repr(ex)[:100]}")
        return False


def _p767_fetch_far(m, party, far):
    """P767：队长等人已满上限（[等人] 的 expired），最远落单者 >P767_FAR_D 码且追队飞行没有终点（互等 >5 分钟）：
    队长往他和自己的中点走（SOP regroup A.6「队长必须来接」）。返回 True=这一 tick 已处理。
    shortcut: 只走路回头，不飞（P382 飞行预算不放行）；落单者 >2200 码时只写日志，由 P729 hold 的炉石兜底。"""
    def _no_exit807(x):      # P807：落单者没有飞行 / 炉石出口（P782 / P799 在原地等队长来接）
        try:
            return not _B._p799_has_exit(x, party, tuple(m.pos[:2]), _B.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])))
        except Exception:   # noqa: BLE001
            return False
    cand = [f for f in far if f.map == m.map and not _B._p686_xmap(m, f) and f.st.get("pos")
            and (_B.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > _B.P767_FAR_D
                 or (_B.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > _B.P807_FETCH_D and _no_exit807(f)))]   # P807：>600 码且没出口的也接
    if not cand:
        return False
    f = max(cand, key=lambda x: _B.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])))
    fp = (f.st["pos"]["x"], f.st["pos"]["y"], f.st["pos"].get("z", m.pos[2]))
    if len(cand) >= 2:       # P807：≥2 人都在 >600 码外，一次往他们的重心走（不只接最远的 1 个）
        fp = (sum(x.st["pos"]["x"] for x in cand) / len(cand), sum(x.st["pos"]["y"] for x in cand) / len(cand),
              sum(x.st["pos"].get("z", m.pos[2]) for x in cand) / len(cand))
        _B.log_every(m.a, "p807cent", 120, f"[P807] {'、'.join(x.name for x in cand)} 都在 >{_B.P807_FETCH_D} 码外且没有飞行 / 炉石出口，队长往他们的重心接（离我 {round(_B.dist(m.pos, fp))} 码）")
    d = _B.dist(m.pos, fp)
    if d > _B.P767_FETCH_MAX:
        _B.log_every(m.a, "p767far", 300, f"[P767] {f.name} 离队长 {round(d)} 码 >{_B.P767_FETCH_MAX}，队长不回头接，等他炉石 / 飞行")
        return False
    mid = ((m.pos[0] + fp[0]) / 2, (m.pos[1] + fp[1]) / 2, (m.pos[2] + fp[2]) / 2)
    _bad = _B._line_high(m, party, m.pos, mid, above=_B.HIGH_ZONE_ABOVE) or _B._line_dense(m, party, m.pos, mid)
    if _bad:
        _B.log_every(m.a, "p767bad", 300, f"[P767] 往 {f.name} 的中点路线不安全（{[round(v) for v in _bad[0][:2]]}，{_bad[1]}），队长不回头接")
        return False
    if _B._p711_fetch(m, party, f, fp, "P767 互等满回头接"):
        return True
    _B.log_every(m.a, f"p767fetch:{f.name}", 60, f"[P767] 等人已满上限，{f.name} 离队长 {round(d)} 码且飞不了，队长改走回头往中点接"
                                              f"（中点离我 {round(_B.dist(m.pos, mid))} 码），不再继续原行程")
    _B.hop_toward(m, mid)
    return True


def _p693_depart_expired(m, party, why):
    """P693：队长 P468 gather / P642 / [等人] 原来各算各的（120+300+…串联约 9.5 分钟）。共用一个起点：
    两次等人间隔 >120 秒视为新一次出发重新计；从起点累计满 P693_DEPART_MAX 秒返回 True（调用处不再等）。出错返回 False。"""
    try:
        now = _B.time.time()
        st = party.__dict__.get("_p693_dep")
        if not st or now - st[1] > 120:
            st = party._p693_dep = [now, now]
        st[1] = now
        if now - st[0] >= _B.P693_DEPART_MAX:
            _B.log_every(m.a, "p693dep", 120, f"[P693] 本次出发累计等人 {round(now - st[0])} 秒 ≥{_B.P693_DEPART_MAX}，不再等（{why}）")
            return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p693err", 600, f"[P693] 累计等人计时出错：{repr(ex)[:100]}")
    return False


def _p558_wait(m, party, why):
    """返回 "hunt"（这一 tick 已打了怪，调用处直接 return）/ "expired"（等满上限，别再等）/ None（继续等）。出错返回 None。"""
    try:
        now = _B.time.time()
        st = party.__dict__.get("_p558")
        if not st or now - st[1] > 120:
            st = party._p558 = [now, now, now, 0]    # P558 重开：st[2] = 这一轮互等的最初起点，st[3] = 顺手打次数
        st[1] = now
        if now - st[2] >= _B.P558_MUTUAL_TOTAL_MAX:     # P558 重开：顺手打只重置 st[0]，总时长到 900 秒一律 expired
            _B.log_every(m.a, "p558exp", 120, f"[P558] 互等总时长 {round(now - st[2])} 秒（其中顺手打 {st[3]} 次）≥{_B.P558_MUTUAL_TOTAL_MAX}，不再原地等，按 B5 换做法（{why}）")
            return "expired"
        if _wait_group_hunt(m, party, any_mob=True):
            st[0] = st[1] = _B.time.time()          # 打了怪就是有进展，重新计时
            st[3] += 1
            _B.log_every(m.a, "p558hunt", 60, f"[P558] 等人（{why}）时顺手打了身边的怪，互等计时重置（互等总时长 {round(_B.time.time() - st[2])} 秒，顺手打 {st[3]} 次）")
            return "hunt"
        waited = now - st[0]
        if waited >= _B.P558_MUTUAL_MAX:
            _B.log_every(m.a, "p558exp", 120, f"[P558] 等人（{why}）已互等 {round(waited)} 秒 ≥{_B.P558_MUTUAL_MAX}，不再原地等，按 B5 换做法")
            return "expired"
        return None
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p558err", 600, f"[P558] 互等计时出错：{repr(ex)[:100]}")
        return None


def _p964_heal_hold(m, party, here_margin, n_back):
    """P964：退不出警戒圈（8 个方向都不够）或 120 秒内已退让 ≥2 次仍在圈内：走到最近灵魂医者 P964_HEAL_R 码内留守，不追队。
    留守上限 P964_HEAL_HOLD_S 秒（m._p964_heal_t0 起算，间隔 >300 秒视为新一次），到了返回 False 放回原逻辑。做了事返回 True。"""
    h = _B._nearest_healer(m.map, m.pos[0], m.pos[1])
    if not h:
        _B.log_every(m.a, "p964nh", 120, "[P964] 退不出警戒圈但本图没有灵魂医者，沿用旧的退 20 码")
        return False
    now = _B.time.time()
    t0 = getattr(m, "_p964_heal_t0", 0)
    if not t0 or now - getattr(m, "_p964_heal_last", 0) > 300:
        t0 = m._p964_heal_t0 = now
    m._p964_heal_last = now
    if now - t0 > _B.P964_HEAL_HOLD_S:
        _B.log_every(m.a, "p964exp", 120, f"[P964] 灵魂医者留守满 {_B.P964_HEAL_HOLD_S} 秒，放回原逻辑")
        return False
    d = _B.dist(m.pos, (h["x"], h["y"]))
    if d > 600:
        _B.log_every(m.a, "p964far", 120, f"[P964] 最近灵魂医者 {round(d)} 码 >600，太远不去，沿用旧的退 20 码")
        return False
    _B.log_every(m.a, "p964heal", 30, f"[P964] 离怪警戒圈只有 {round(here_margin)} 码、退不出圈（120 秒内已退 {n_back} 次），"
                                   f"去灵魂医者 {[round(h['x']), round(h['y'])]}（{round(d)} 码）留守，不追队（已 {round(now - t0)} 秒）")
    if d > _B.P964_HEAL_R - 10:
        m.a._no_attack_until = _B.time.time() + 10
        _B.goto(m.a, h["x"], h["y"], h.get("z", m.pos[2]), tol=_B.P964_HEAL_R - 15, timeout=30, max_legs=2)
    else:
        _B.time.sleep(2)
    return True


def _p905_hold(party, pos, r):
    """P905：pos 离有效期内的怪群点 ≤r 码，返回说明文字，否则 ""。"""
    try:
        z = getattr(party, "_p905", None)
        if z and z["until"] > _B.time.time() and pos and _B.dist(pos, (z["x"], z["y"])) <= r:
            return f"怪群点 ({round(z['x'])},{round(z['y'])}) {z['n']} 只刚判打不过（{round((z['until'] - _B.time.time()) / 60)} 分钟内）"
    except Exception:   # noqa: BLE001
        pass
    return ""


def _p969_no_follow(m, rt):
    """P969 B：复活虚弱期 / 刚复活的人不跟撤退令（留在灵魂医者处）；P967 入口撤退令下离撤退点 >300 码的人也不跟（跟了等于穿营冲入口）。
    撤退令只有 45 秒，没有永久封锁；出错返回 False（照旧跟）。"""
    try:
        _why = None
        if _B.res_sick_left(m) > 0 or getattr(m, "_post_res", False):
            _why = "复活虚弱"
        elif str(rt[4]).startswith("P967") and _B.dist(m.pos, (rt[1], rt[2])) > 300:
            _why = f"离入口 {round(_B.dist(m.pos, (rt[1], rt[2])))} 码 >300"
        if _why:
            _B.log_every(m.a, "p969b", 30, f"[P969] {m.name} {_why}，不跟「{rt[4]}」撤退令")
            return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p969berr", 300, f"[P969] 跟撤判断出错：{repr(ex)[:80]}")
    return False


def _p925_help_leader(m, party):
    """P925：队员 _p925_call 写了 party._help_call（P925_CALL_S 秒内有效）：队长带全队往他的位置走（followers 跟着队长），
    任一队友进他 100 码内、60 秒到期、或队长自己在打架 / 阵亡就停。队长每次最多走 P925_CALL_S 秒，用 goto 放线程里，到时 _cancel。
    日志 [P925] 喊人结果：90 秒内有没有队友进 100 码，供复查。做了事返回 True。"""
    hc = getattr(party, "_help_call", None)
    if not hc or m is not party.leader or not _B._alive(m) or m.map != 0:
        return False
    now = _B.time.time()
    if now - hc["t"] > _B.P925_CALL_S:
        party._help_call = None
        _B.log(m.a, f"[P925] 喊人结果：{hc['name']} 的喊人 {_B.P925_CALL_S} 秒到期，没有队友进他 100 码内")
        return False
    caller = next((x for x in party.members if x.name == hc["name"]), None)
    if caller is None or (caller.st.get("life") or {}).get("state", "alive") != "alive":
        party._help_call = None
        return False

    def _near():
        cp = caller.st.get("pos") or {"x": hc["pos"][0], "y": hc["pos"][1]}
        return [x.name for x in party.members if x is not caller and (x.st.get("life") or {}).get("state", "alive") == "alive"
                and x.st.get("pos") and _B.dist((x.st["pos"]["x"], x.st["pos"]["y"]), (cp["x"], cp["y"])) <= _B.P925_CANCEL_R]
    # P925（P930）：原来队友进 100 码就取消，但此时他还要约 20 秒才到、落单者已被锁在原地打（05:48 25 秒死）。
    # 取消条件改成「队友进 P925_CANCEL_R 码」或「他的战斗结束」（喊后 5 秒起看）；进 100 码内只在日志里记一笔，继续走。
    try:
        if now - hc["t"] > 5 and not (caller.st or {}).get("combat"):
            _B.log(m.a, f"[P925] 喊人结果：{hc['name']} 已脱离战斗，取消（{round(now - hc['t'])} 秒）")
            party._help_call = None
            return False
    except Exception:   # noqa: BLE001
        pass
    if _near():
        _B.log(m.a, f"[P925] 喊人结果：{round(now - hc['t'])} 秒后 {_near()} 已进 {hc['name']} {_B.P925_CANCEL_R} 码内，取消")
        party._help_call = None
        return True
    _B.log_every(m.a, "p925go", 30, f"[P925] 队长回应 {hc['name']} 的喊人：他 {round(_B.dist(m.pos, hc['pos']))} 码外，全队往 "
                                 f"({round(hc['pos'][0])},{round(hc['pos'][1])}) 走")
    cp = caller.st.get("pos") or {"x": hc["pos"][0], "y": hc["pos"][1], "z": hc["pos"][2]}
    th = _B.threading.Thread(target=lambda: _B.goto(m.a, cp["x"], cp["y"], cp.get("z", hc["pos"][2]), tol=40, timeout=_B.P925_CALL_S), daemon=True)
    th.start()
    while th.is_alive() and _B.time.time() - hc["t"] < _B.P925_CALL_S:
        th.join(5)
        m.status()
        if _near():
            _B.log(m.a, f"[P925] 喊人结果：{round(_B.time.time() - hc['t'])} 秒后 {_near()} 已进 {hc['name']} {_B.P925_CANCEL_R} 码内，取消")
            party._help_call = None
            break
    if th.is_alive():
        m.a._cancel = True
        th.join(10)
        m.a._cancel = False
    return True


def _p944_note_hold(m, party):
    """P944：队员（虚弱期 P774 / P835 留守）每 tick 登记 party._p944_hold[名字] = [首次留守时刻, 最近一次时刻]；间隔 >30 秒视为新一次留守。"""
    try:
        now = _B.time.time()
        d = party.__dict__.setdefault("_p944_hold", {})
        e = d.get(m.name)
        if not e or now - e[1] > 30:
            # P961：起点取队员自己 P774 的开始时间（同一次复活），队长不再比队员晚 6 分钟起算
            _h = getattr(m, "_p774_hold", None)
            _t0 = _h[0] if _h and _h[1] == getattr(m, "_healer_res_t", 0) and now - _h[0] < 900 else now
            e = d[m.name] = [_t0, now]
        e[1] = now
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p944noteerr", 600, f"[P944] 登记留守出错：{repr(ex)[:100]}")


def _p944_leader(m, party):
    """P944：虚弱期队员留守（P774 / P835）和队长杂事互等：队员等队长来接，队长的 5 分钟计时（P693）却只在进 [等人] 时才起算。
    队长每 tick：有队员留守且离队长 ≤P944_MAX_D 码、队长不在战斗 → ① 留守满 P944_HOLD_MIN 秒起 P693 起点拨到最早留守时刻，
    队长停下杂事（只做 idle_chores 原地小事）；② 留守满 P693_DEPART_MAX 秒，队长往留守者中点走（路线危险就不走，只记日志，原逻辑照旧）。
    解除：留守者进 P944_RELEASE_D 码 / 虚弱结束且自己追到 ≤300 码（不再登记）/ 队长进战斗 / 总时长 ≥P944_CAP_S。
    做了事返回 True（这一 tick 不再跑 leader_tick 原逻辑）。"""
    if m is not party.leader or not _B._alive(m) or m.map != 0:
        return False
    hold = party.__dict__.get("_p944_hold")
    if not hold:
        return False
    now = _B.time.time()
    st = m.st or {}
    lp = (m.pos[0], m.pos[1])
    rows = []        # (成员, 起点, 离队长码数)
    for x in party.members:
        e = hold.get(x.name)
        if x is m or not e or now - e[1] > 15 or not _B._alive(x) or x.map != m.map or not x.st.get("pos"):
            continue
        dd = _B.dist(lp, (x.st["pos"]["x"], x.st["pos"]["y"]))
        if dd <= _B.P944_MAX_D:
            rows.append((x, e[0], dd))
    if not rows:
        return False
    t0 = min(r[1] for r in rows)
    waited = now - t0
    near = min(r[2] for r in rows)
    if st.get("combat") or st.get("attacker_details"):       # 队长在打架：解除，战斗分支优先
        return False
    if waited < _B.P944_HOLD_MIN:
        return False
    if waited >= _B.P944_CAP_S:
        _B.log_every(m.a, "p944cap", 300, f"[P944] 留守已 {round(waited)} 秒 ≥{_B.P944_CAP_S}，不再干预，交给原逻辑")
        return False
    if near <= _B.P944_RELEASE_D:
        return False
    # ① P693 起点拨到最早留守时刻：队长满 P693_DEPART_MAX 后 [等人] / P468 / P642 立即判 expired
    dep = party.__dict__.get("_p693_dep")
    if not dep or now - dep[1] > 120 or dep[0] > t0:
        party._p693_dep = [t0, now]
    else:
        dep[1] = now
    if waited < _B.P693_DEPART_MAX:
        _B.log_every(m.a, "p944wait", 60, f"[P944] 队员虚弱期留守 {round(waited)} 秒（{'/'.join(r[0].name for r in rows)}，最近 {round(near)} 码），"
                                      f"队长暂缓杂事原地等，满 {_B.P693_DEPART_MAX} 秒去接")
        if _wait_spot_safe(m, party, f"P944 留守者 {'/'.join(r[0].name for r in rows)}", sick=_B.res_sick_left(m) > 0):   # P989：原地等前查脚下刷怪点
            return True
        _B.idle_chores(m, party, force=True)
        _B.time.sleep(2)
        return True
    # ② 满 P693_DEPART_MAX：往留守者重心走（只走路）
    cx = sum(r[0].st["pos"]["x"] for r in rows) / len(rows)
    cy = sum(r[0].st["pos"]["y"] for r in rows) / len(rows)
    cz = sum(r[0].st["pos"].get("z", m.pos[2]) for r in rows) / len(rows)
    mid = ((m.pos[0] + cx) / 2, (m.pos[1] + cy) / 2, (m.pos[2] + cz) / 2)
    try:      # P970 A：队长自己虚弱 / 目标虚弱快好了就不去接（P944_CAP_S 到期仍放手；虚弱结束自动解除）
        _sl970 = _B.res_sick_left(m)
        _tl970 = max((_B.res_sick_left(r[0]) for r in rows), default=0)
        if _sl970 > 0 or 0 < _tl970 < _B.P970_SOON_S:
            _B.log_every(m.a, "p970a", 60, f"[P970] 队长虚弱还剩 {round(_sl970)} 秒 / 留守者虚弱还剩 {round(_tl970)} 秒（<{_B.P970_SOON_S}），不去接，原地等")
            if _wait_spot_safe(m, party, f"P944 留守者 {'/'.join(r[0].name for r in rows)}", sick=_sl970 > 0):   # P989：原地等前查脚下刷怪点
                return True
            _B.idle_chores(m, party, force=True)
            _B.time.sleep(2)
            return True
    except Exception as ex970:   # noqa: BLE001
        _B.log_every(m.a, "p970aerr", 300, f"[P970] 接人前虚弱判断出错：{repr(ex970)[:80]}")
    _bad = _B._line_high(m, party, m.pos, mid, above=_B.HIGH_ZONE_ABOVE) or _B._line_dense(m, party, m.pos, mid)
    if not _bad:      # P970 A：中点 100 码内 ≥3 只刷新点怪（_spot_crowd 数 CROWD_R 圈，这里按 100 码查 DB 太重，用 30 码圈 ≥3 且 100 码内有死亡）
        try:
            if _B._spot_crowd(m, mid) >= 3 or (_B._spot_crowd(m, mid) >= 2 and _B._recent_deaths_near(mid[0], mid[1], _B.P970_WIN, _B.P970_R) >= 1):
                _bad = (mid, f"中点 {_B.CROWD_R} 码内怪 ≥3 只（或 ≥2 只且 60 分钟内有死亡）")
        except Exception:   # noqa: BLE001
            pass
    _B.log_every(m.a, "p970mid", 120, f"[P970] [P944] 接人路线中点 {round(mid[0])},{round(mid[1])}")
    if _bad:
        # 降级：路线不安全就不去，只记日志，原逻辑照旧（P944_CAP_S 到期后也一定放手）
        _B.log_every(m.a, "p944bad", 300, f"[P944] 往留守者中点路线不安全（{[round(v) for v in _bad[0][:2]]}，{_bad[1]}），队长不去接，交给原逻辑")
        return False
    f0 = min(rows, key=lambda r: r[2])[0]
    if _B._p711_fetch(m, party, f0, (cx, cy, cz), "P944 虚弱期留守回头接"):
        return True
    _B.log_every(m.a, "p944go", 60, f"[P944] 队员虚弱期留守 {round(waited)} 秒，队长去接（{'/'.join(r[0].name for r in rows)}，最近 {round(near)} 码，"
                                f"中点离我 {round(_B.dist(m.pos, mid))} 码）")
    _B.hop_toward(m, mid)
    return True


def _p948_stay_on(party):
    """P948：dungeon._clear_path 在入口营内「全队解除跟随」时登记 party._p948_stay（20 秒有效，每 tick 续）。"""
    try:
        return party is not None and getattr(party, "_p948_stay", 0) > _B.time.time()
    except Exception:   # noqa: BLE001
        return False


def _p966_needy(party, m):
    """P966：不在副本图里、需要接的队员：死亡 / 跑尸 / 复活虚弱。"""
    out = []
    for x in party.members:
        if x is m or _p966_in_dungeon(x):
            continue
        ls = (x.st.get("life") or {}).get("state", "alive")
        if ls != "alive" or _B.res_sick_left(x) > 0 or getattr(x, "_post_res", False):
            out.append(x)
    return out


def _p966_leader(m, party):
    """P966 C：队长在副本里时 inside_hold 只从 follower_tick 调，队长线程没有（23:19–23:21 队长一个人留在 map 36 干等，
    外面 a2 单人冲 188 码死在入口北）。用户 2026-12-01 22:20 规则：外面有人死 / 跑尸 / 虚弱 → 队长出本，去队员那边接，凑齐再一起冲入口。
    1) 队长在副本里且有人要接 → dungeon.inside_hold(needy_only) 走出口触发点出本；2) 出本后在 P966_FETCH_CAP_S 内往要接的人走，
    靠近（≤40 码）或到点就放回原逻辑（dungeon.tick 照常进本，不推迟）。返回 True = 本 tick 用掉。"""
    if party is None or (m.st.get("life") or {}).get("state") not in (None, "alive"):
        return False
    now = _B.time.time()
    if _p966_in_dungeon(m):
        if not _p966_needy(party, m):
            return False
        import dungeon as _dg966
        party._p966_fetch_t0 = now
        return bool(_dg966.inside_hold(m, party, needy_only=True))
    t0 = getattr(party, "_p966_fetch_t0", 0) or 0
    if not t0 or m.map != 0:
        return False
    if now - t0 > _B.P966_FETCH_CAP_S:
        party._p966_fetch_t0 = 0
        return False
    needy = [x for x in _p966_needy(party, m) if x.map == 0 and x.st.get("pos")]
    if not needy:
        party._p966_fetch_t0 = 0
        return False
    cx = sum(x.st["pos"]["x"] for x in needy) / len(needy)
    cy = sum(x.st["pos"]["y"] for x in needy) / len(needy)
    cz = sum(x.st["pos"].get("z", m.pos[2]) for x in needy) / len(needy)
    dd = _B.dist(m.pos, (cx, cy))
    if dd <= 40:
        party._p966_fetch_t0 = 0      # 已汇合：放回原逻辑，dungeon.tick 凑齐后一起冲入口
        _B.log_every(m.a, "p966met", 30, f"[P966] 队长已和 {'/'.join(x.name for x in needy)} 汇合（{round(dd)} 码），一起冲入口")
        return False
    _bad = _B._line_high(m, party, m.pos, (cx, cy, cz), above=_B.HIGH_ZONE_ABOVE) or _B._line_dense(m, party, m.pos, (cx, cy, cz))
    if _bad:
        _B.log_every(m.a, "p966bad", 120, f"[P966] 往 {'/'.join(x.name for x in needy)} 的路线不安全（{_bad[1]}），不去接，交给原逻辑")
        return False
    _B.log_every(m.a, "p966go", 30, f"[P966] 队长出本后去接 {'/'.join(x.name for x in needy)}（离我 {round(dd)} 码，已 {round(now - t0)} / {_B.P966_FETCH_CAP_S} 秒），凑齐再冲入口")
    _B.hop_toward(m, (cx, cy, cz))
    return True

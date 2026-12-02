"""party / regroup：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401
import domains.common.constants as _CONST
import domains.common.helpers as _DOM_common_helpers  # noqa: E402  跨领域依赖
import domains._infra as _INF
import castdiag as _cdiag
import castgate as _gate
import classes as C
import danger as _danger0
import lib as _lib
import math as _math
import power as _power
import quests as Q
import rolectl as RC
import route as R
import stats as _stats
import support as S
import tactics as T
import threading
import time
import watch as _watch
import domains.combat.hunting as _DOM_combat_hunting  # noqa: E402  跨领域依赖
import domains.crafting.sessions as _DOM_crafting_sessions  # noqa: E402  跨领域依赖
import domains.logistics.bags_bank as _DOM_logistics_bags_bank  # noqa: E402  跨领域依赖
import domains.movement.travel as _DOM_movement_travel  # noqa: E402  跨领域依赖
import domains.questing.quests as _DOM_questing_quests  # noqa: E402  跨领域依赖
import domains.survival.death_retreat as _DOM_survival_death_retreat  # noqa: E402  跨领域依赖


# ---------------- 常量（从 brain.py 搬来：只有本模块用）----------------
DEATH_CLUSTER_R = 60     # P154：这么近内近期死亡点 ≥ DEATH_CLUSTER_N 个就算危险路段
DEATH_CLUSTER_N = 2
SNEAK_CHASE_MAX_D = 1000   # P622：潜行汇合（步行）只在离队长这么近内用
ASSIST_FAR_SOLO_R = 100  # P462：原 250，19:27 战士被 1 只怪打，法师从 208 码赶去，战士死后她才发现，随后也死；# 怪只有 1 只、自己血 ≥80% 时，才从更远处赶过去
SPLIT_R = 50             # 分头时只在队长 50 码内找怪
SPLIT_WIN_S = 900        # 只看最近 15 分钟的击杀
IDLE_EVERY_S = 20        # 同一个人两次闲时杂事至少隔这么久
RES_NEAR_R = 120        # 复活者离尸体这么近才算「附近」
P530_CHASE_S = 300           # P530：追队这么久距离没缩短 100 码，就改炉石 / 飞行
# ---------------- P948：Moonbrook 营围攻就地收缩固守，撤退点要有路程上限和来路兜底 ----------------
# 范围：队伍最低 <CAMP_SAFE_LO(27) 级、自己在死亡矿井入口 P948_RING 码内；范围外一切照旧。
# 解除条件：队伍最低 ≥27 级 / 离开入口圈即不生效；固守最多 P948_HOLD_CAP_S 秒（到点放回原撤退逻辑）；
# 没有来路点又没有 ≤150 码的合格点时只固守（不是封印，不禁止任何行动）。
P948_ENT = (-11208.7, 1673.5)
P948_RING = 550          # 入口 400 码 + 外扩 150 码（验收框同口径）
P948_TRAIL_AGE = (60, 180)   # 来路点：全队 60–180 秒前的位置
P948_TRAIL_LD = (40, 120)    # 来路点离队长 40–120 码
P948_TRAIL_MOB = 30          # 来路点离最近怪 >30 码
P948_STAY_R = 25         # 收缩：离坦克 25 码内
P948_EXIT_MOBS = 10      # 45 码内同时这么多只怪才改撤
P948_EXIT_TANK_HP = 35
P960_TICK_S = 8        # P960 重开：_p960_dash_tick 每个 tick 最多走这么久（墙钟）
P960_ENTER_R = 55       # 离入口这么近就 enter_dungeon（dungeon.py 同口径）
P965_SHRINK_MAX = 150    # P965：收缩只往 ≤ 这么远、活着、同图的坦克靠拢
EMERG_MAX_S = 45                   # 一次放手最多替他还手这么久，之后重新判断
EMERG_MATE_HP = 70                 # P717：队友血量低于这个百分比且正被怪打，其他队员也放手去帮
EMERG_MATE_R = 40                  # P717：只看这么近（码）的队友
# ---------------- 原地等队长时先打身边的任务怪（用户 2026-11-25「已经到达任务点刷怪，但是角色是站在原地等的，
# 附近 100 码内已经出现了任务怪也没有主动过去打」）----------------
# 22:41–22:45 队长在灵魂医者处复活（复活虚弱），战士 / 盗贼 / 牧师 / 法师四个人在任务点（-9696,-2509）走了 P158「不单人追，
# 原地等队长来接」，每 3 秒 sleep，身边的秃鹫都不打。等的时候：自己不虚弱、血 ≥WAIT_HUNT_HP、30 码内至少还有
# WAIT_HUNT_MATES 个活着的队友，就按 _opp_target（任务要的怪、100 码内、在场战力打得过、不在湖里 / 热营地 / 高级稀有）挑一只
# 打；队友由被动协助跟上。一次只由一个人挑（party._wait_hunt），免得四个人各开一只。
WAIT_HUNT_MATES = 2
WAIT_HUNT_HP = 70
P558_MUTUAL_TOTAL_MAX = 900   # P558 重开：从第一次互等起算的总上限（和 P530 队长上限 900 对齐），顺手打不重置它
P799_WAIT_MAX = 900     # P799：没有飞行 / 炉石出口的落单者，原地等队长来接的硬上限（超过才允许步行，避免无限互等）
P711_BOUNCE_N = 2        # P711：整队过去接被高等级区打回这么多次（10 分钟内）就不再发同一条接人路线
P711_NOFETCH_S = 900     # P711：不再发「过去接」的时长
P970_SOON_S = 120        # P970：留守者虚弱剩余小于这么久，队长不去接（等它自己好）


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
        _lib.log(m.a, R.describe(i, s))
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
        if _DOM_movement_travel._route_step_too_far(m, party, i, s, pos):
            return False
        # P463 重开：20:24 只拦了第 97 步（交 Discover Rolf's Fate），第 98 步（接 Report to Thomas，同一个物体同一个点）照样放行，
        # 战士 20:27 死在同点。接任务步骤也过死亡点 / 怪营 / 路线穿营地圈检查
        try:
            if pos and _lib.dist(m.pos, pos) > 100:
                _why463a = _DOM_survival_death_retreat._turnin_camp_risk(m, party, pos)
                if _why463a:
                    party.route_skip.add(i)
                    party.__dict__.setdefault("_revisit", {})[i] = time.time()
                    party.save()
                    _lib.log(m.a, f"[P463] 路线第 {i} 步接 [{s.get('quest')}]（{round(_lib.dist(m.pos, pos))} 码）不去：{_why463a}")
                    return False
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "p463a", 600, f"[P463] 路线接任务判断出错：{repr(ex)[:80]}")
        R.note_try(party, i, s)
        if pos and _lib.dist(m.pos, pos) > 30 and _DOM_common_helpers.maybe_hearth(m, party, pos):
            return True
        party.at_npc(s["npc"], pos, _DOM_questing_quests.accept_fn(party))
        return True
    if act == "turnin":
        if not _DOM_questing_quests.turnin_ready(party, s["quest_id"]):   # teammates still working on it: keep going
            return False
        if _DOM_movement_travel._route_step_too_far(m, party, i, s, pos):
            return False
        # P463：路线交任务步骤也要过 P168 的放弃判断。20:10 路线 97 去 Rolf's corpse 交 Discover Rolf's Fate
        # （P168 在 19:44/19:51 刚放弃过，物体终点 + 只给经验 + 10 级对 18 级），252 码内放行后 B 队无药剂被鱼人围死 2 人。
        try:
            if pos and _lib.dist(m.pos, pos) > 100:
                _gq463 = Q.guide().get(s["quest_id"]) or {}
                _ql463 = _gq463.get("level")
                _why463 = _DOM_survival_death_retreat._turnin_camp_risk(m, party, pos)
                if not _why463 and Q.is_object_ender(s["quest_id"]) and not _gq463.get("reward_items") \
                        and not _gq463.get("reward_choices") and _ql463 and _ql463 <= _DOM_common_helpers.party_level(party) - 3:
                    _why463 = f"物体终点、只给经验、{_ql463} 级比队伍（{_DOM_common_helpers.party_level(party)}）低 3 级以上"
                if _why463:
                    party.route_skip.add(i)
                    party.__dict__.setdefault("_revisit", {})[i] = time.time()
                    party.__dict__.setdefault("_far_skip", {})[s["quest_id"]] = time.time() + 2 * 3600
                    party.save()
                    _lib.log(m.a, f"[P463] 路线第 {i} 步交 [{s.get('quest')}]（{round(_lib.dist(m.pos, pos))} 码）不去：{_why463}")
                    return False
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "p463", 600, f"[P463] 路线交任务判断出错：{repr(ex)[:80]}")
        R.note_try(party, i, s)
        if pos and _DOM_common_helpers.maybe_hearth(m, party, pos):
            return True
        res = party.at_npc(s["npc"], pos, _DOM_questing_quests.turnin_accept_fn(party))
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
        # P556：路线 travel 步骤不查路线穿不穿湖框（跟随 / 追队入口之一）。穿湖就跳过这一步，不照原路线走
        try:
            if pos and _lib.dist(m.pos, pos) > 100:
                _hz556r = _DOM_common_helpers._route_hazard(m, pos, ignore_camps=True)
                if _hz556r and "湖框" in _hz556r:
                    party.route_skip.add(i)
                    party.__dict__.setdefault("_revisit", {})[i] = time.time()
                    party.save()
                    _lib.log(m.a, f"[P556] 路线第 {i} 步全队前往 {s.get('to')} 的路线穿湖框，跳过这一步（{_hz556r}）")
                    return False
        except Exception as ex556:   # noqa: BLE001
            _INF.log_every(m.a, "p556rt", 600, f"[P556] 路线 travel 步骤查湖出错：{repr(ex556)[:80]}")
        _lib.log(m.a, f"全队前往 {s.get('to')}（{s.get('hub', '')}）")
        if pos and _DOM_common_helpers.maybe_hearth(m, party, pos):    # 去新据点：能飞就飞，炉石近就用炉石
            return True
        # P842：Thelsamar 一带出发去 Wetlands 时先走已走通的低地中间点，不对远处终点做本地网格寻路（会翻 z430 山脊 no_path）
        try:
            _wp842 = _DOM_movement_travel._p842_wet_waypoint(m, party, i, pos)
            if _wp842:
                party.gather(_wp842)
                return True
        except _lib.UnderAttack:
            raise
        except Exception as ex842:   # noqa: BLE001
            _INF.log_every(m.a, "p842err", 600, f"[P842] 中间点判断出错：{repr(ex842)[:80]}")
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
        lag = {k: v for k, v in _DOM_questing_quests.lagging_quests(party).items() if not _DOM_questing_quests.quest_too_hard(party, k)
               and party.skip_focus.get(k, 0) < time.time()}      # P28：退避中的落后任务不去
        # P476：目标物体在湖底的任务（P397 在 pick_focus 里已排除）也不当「落后任务 / 低等级任务」。
        # 21:41–21:46 Hilary's Necklace（Glinting Mud 在湖底）被「先帮队友补落后的任务」每 10–15 秒设为 focus，
        # 又被 pick_focus 换走，324 次来回
        lag = {k: v for k, v in lag.items() if not _DOM_questing_quests._quest_underwater(m, k)}
        lows = [q for q in lows if not _DOM_questing_quests.quest_too_hard(party, q["id"]) and not _DOM_questing_quests._quest_underwater(m, q["id"])]

        def _p554_elite(qid, qlv, title):     # P554：补落后 / 低等级路径也过精英来源判断（原只有 pick_focus 过）
            try:
                _why554 = _DOM_combat_hunting.quest_elite_block(party, qid, qlv)
                if _why554:
                    _INF.log_every(m.a, f"p554:{qid}", 1800, f"[P554] 补落后 / 低等级任务 [{title}] {_why554}，不当目标")
                    return True
            except Exception as ex554:   # noqa: BLE001
                _INF.log_every(m.a, "p554err", 600, f"[P554] 精英判断出错 {ex554}")
            return False
        lag = {k: v for k, v in lag.items() if not _p554_elite(k, v[0], v[1])}
        lows = [q for q in lows if not _p554_elite(q["id"], q.get("level"), q.get("title"))]
        # P52 第 3 条：比队伍低 2 级以上、目标又在 800 码外的任务不专程去；
        # P53：补落后的任务超过 1500 码也不专程去，等路过再做
        plv = _DOM_common_helpers.party_level(party)

        def _far(qid, lim):
            d = _DOM_questing_quests._quest_near_dist(m, qid)
            return d is not None and d > lim
        _skipped = [q for q in lows if (q.get("level") or 99) <= plv - 2 and _far(q["id"], _B.FOCUS_FAR)]   # 用户 2026-11-21：原 800
        _skipped += [q for q in lows if q not in _skipped and too_low(party, q.get("level")) and _far(q["id"], _B.LOW_PASSBY)]
        _skipped += [{"id": k, "title": v[1]} for k, v in lag.items() if _far(k, 1500)]
        for q in _skipped:
            _INF.log_every(m.a, f"farlow:{q['id']}", 900,
                      f"[{q.get('title')}] 等级低或目标太远（>{800 if q in lows else 1500} 码），不专程去，路过再做")
        lows = [q for q in lows if q not in _skipped]
        lag = {k: v for k, v in lag.items() if not _far(k, 1500)}
        # 用户 2026-11-22：队伍平均 ≥14 级后，任务怪全都低 5 级以上的任务（含帮队友补的）不专程去打，路过 300 码内再做
        for _q in list(lows):
            _lm = _DOM_combat_hunting.quest_low_mobs(party, _q["id"])
            if _lm and _far(_q["id"], _B.LOW_PASSBY):
                lows.remove(_q)
                _INF.log_every(m.a, f"lowmob:{_q['id']}", 1800, f"[{_q.get('title')}] 的怪 {_lm[0]}（{_lm[1]} 级）比队伍低 "
                          f"{_B.LOWMOB_GAP} 级以上，不专程去打，路过 {_B.LOW_PASSBY} 码内再做")
        for _k in list(lag):
            _lm = _DOM_combat_hunting.quest_low_mobs(party, _k)
            if _lm and _far(_k, _B.LOW_PASSBY):
                _t = lag.pop(_k)[1]
                _INF.log_every(m.a, f"lowmob:{_k}", 1800, f"[{_t}] 的怪 {_lm[0]}（{_lm[1]} 级）"
                          f"比队伍低 {_B.LOWMOB_GAP} 级以上，不专程帮队友补，路过 {_B.LOW_PASSBY} 码内再做")
        # P207：18:00 队伍 15–16 级连刷 5–8 级的 Gold Dust Exchange（全是灰名怪），60 分钟经验 0。
        # 落后任务比队伍低 LAG_LOW_GAP 级以上不专程补（lows 分支有 too_low / 距离过滤，lag 原来没有）
        _lag_low = {k: v for k, v in lag.items() if v[0] not in (None, 99) and v[0] <= plv - _B.LAG_LOW_GAP}
        for _k, _v in _lag_low.items():
            _INF.log_every(m.a, f"p207:{_k}", 900, f"[P207] 补落后任务 [{_v[1]}]（{_v[0]} 级）比队伍 {plv} 级低 ≥{_B.LAG_LOW_GAP} 级，经验太少，不专程补")
        lag = {k: v for k, v in lag.items() if k not in _lag_low}
        lag = {k: v for k, v in lag.items() if not _DOM_questing_quests._quest_too_far_abs(m, k)}      # P213
        # P551：lag 路径选中了 P213 已判过不当目标的 Wolves（Lars 3000+ 码、只 1 人落后差 2 只），选了又没法去，focus 空转
        for _k in list(lag):
            _why = _DOM_questing_quests._p551_lag_skip(party, m, _k)
            if _why:
                _t = lag.pop(_k)[1]
                _INF.log_every(m.a, f"p551:{_k}", 900, f"[P551] 补落后任务 [{_t}] 不当目标：{_why}，路过再补")
        # P127：战略放弃的任务（和 pick_focus 同一个集合）不当「低等级任务 / 落后任务」。
        # B 17:19–17:47 「先做低等级任务 [Protecting the Herd]」32 次，pick_focus 又把 314 去掉，focus 来回换
        _giveup = set(Q.SKIP_QUESTS) | set(getattr(RC.book(party), "SKIP_QUESTS", ()) or ())
        lows = [q for q in lows if q.get("id") not in _giveup]
        lag = {k: v for k, v in lag.items() if k not in _giveup}
        # Decider D3：路线这一步能选的任务（路线任务 / 低等级任务 / 落后任务 / 太远不去的），选定时记一条
        _dcands = {}
        if s.get("quest_id"):
            _h = _DOM_questing_quests.quest_too_hard(party, s.get("quest_id"))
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
        if _DOM_questing_quests.trip_locked(party):
            return False                     # P28：长途行程还没走完，不换目标
        if _DOM_questing_quests.quest_too_hard(party, s.get("quest_id")) and not lag and not lows:
            hard = _DOM_questing_quests.quest_too_hard(party, s.get("quest_id"))
            _INF.log_every(m.a, f"high:{s.get('quest')}", 300,
                      f"路线任务 [{s.get('quest')}] 的怪 {hard[0]} 有 {hard[1]} 级，太高，先刷怪升级")
            party.skip_focus[s.get("quest_id")] = time.time() + 1200
            if R.revisit(party) is not None:             # 先回头做前面被跳过的同级任务
                return True
            return False
        if lag:
            qid = min(lag, key=lambda k: (lag[k][0], k))
            if party.focus != qid:
                _lib.log(m.a, f"先帮队友补落后的任务 [{lag[qid][1]}]")
            _dpick(qid, "lag")
            party.focus = qid
            party.route_area = None
            return False
        if lows:
            low = min(lows, key=lambda q: (q.get("level") or 99, q["id"]))
            if party.focus != low["id"]:
                _lib.log(m.a, f"先做低等级任务 [{low['title']}]（{low.get('level')} 级），路线第 {i} 步稍后")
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
        # P498：路线「做」步骤的任务本身也要过 P397（目标物体在湖底）和近期死亡点检查。
        # 01:47:18 [P397] 已判 Hilary's Necklace 在湖底，31 秒后路线仍发「全队前往 [X] 目标区域」，
        # 60 分钟 4 次，终点 (-9500,-1890) 一带 2 死、队长因 P363 原地等了 12 分钟
        _p498 = None
        if _DOM_questing_quests._quest_underwater(m, s["quest_id"]):
            _p498 = "目标物体在湖底"
        elif pos:
            try:
                _hot498 = sum(1 for d in _danger0.death_spots(m.map) if _lib.dist(d, pos) <= 80)
            except Exception:   # noqa: BLE001
                _hot498 = 0
            if _hot498 >= 2:
                _p498 = f"目标区 80 码内有 {_hot498} 个近期死亡点"
        if _p498:
            party.skip_focus[s["quest_id"]] = time.time() + 1800
            if party.focus == s["quest_id"]:
                party.focus = None
            party.route_area = None
            _INF.log_every(m.a, f"p498:{s['quest_id']}", 600, f"[P498] 不去 [{s.get('quest')}] 目标区域：{_p498}，30 分钟内先做别的")
            return False
        _dpick(s["quest_id"], "route")
        party.focus = s["quest_id"]
        party.route_area = s.get("at")
        if party.route_area and _lib.dist(m.pos, pos) > (party.route_area.get("radius") or 60) + 20:
            # P97：目标区的怪超过等级上限、附近又有同任务的同级来源时，不去目标区
            alt = _DOM_movement_travel._route_near_src(m, party, s["quest_id"])
            if alt:
                _INF.log_every(m.a, f"route_alt:{i}", 300,
                          f"[路线] 第 {i} 步目标区比上限高或太远，改打附近的 {alt[0]}（{round(alt[1])} 码）")
                party.route_area = None
                return False                     # needs 循环按上限内的来源去刷
            hi = _DOM_movement_travel._route_area_overcap(m, party, s.get("at"))
            if hi:
                party.skip_focus[s["quest_id"]] = time.time() + 7200
                party.route_area = None
                party.focus = None
                _lib.log(m.a, f"[路线] 第 {i} 步 [{s['quest']}] 目标区的怪全部超过上限（最低 {hi} 级），"
                         f"附近也没有同级来源，2 小时后再来")
                if R.revisit(party) is not None:
                    return True
                return False
            # P97 第 3 条：同一目标区连续 3 次出发距离都没少 100 码，算走不到，多记 5 次失败
            d_at = _lib.dist(m.pos, pos)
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
                    _lib.log(m.a, f"[路线] 第 {i} 步目标区连续 3 次出发都没走近（还有 {round(d_at)} 码），"
                             f"记 5 次失败，20 分钟内先做别的")
                    return False
            R.note_try(party, i, s)
            _lib.log(m.a, f"全队前往 [{s['quest']}] 目标区域（{round(_lib.dist(m.pos, pos))} 码，{_DOM_movement_travel.eta_txt(_lib.dist(m.pos, pos))}）")
            party.gather(pos)
            return True
        return False          # fall through: the focus/hunt logic does the killing
    if act == "grind":
        party.route_area = s.get("at")
        if pos and _lib.dist(m.pos, pos) > (party.route_area.get("radius") or 60) + 20:
            # P136：刷怪点 80 码内有 ≥3 个热死亡点（30 分钟内 / 同片死 ≥2 次的）就 30 分钟不选它，走下面的兜底
            try:
                _hot = sum(1 for d in _danger0.death_spots(m.map) if _lib.dist(d, pos) <= 80)
            except Exception:   # noqa: BLE001
                _hot = 0
            if _hot >= 3:
                _INF.log_every(m.a, f"grindhot:{round(pos[0])},{round(pos[1])}", 300,
                          f"[刷点] {s.get('target') or '刷怪点'} {[round(pos[0]), round(pos[1])]} 80 码内有 {_hot} 个近期死亡点，先不去")
                return False
            # P135 重开：出发前队员离队长 >GRIND_GATHER_R 码的，全队先到队长这里聚拢（5 分钟最多一次）
            try:
                _lag = [f for f in party.members if f is not m and (f.st.get("life") or {}).get("state", "alive") == "alive"
                        and not f.st.get("combat") and f.pos and _lib.dist(f.pos, m.pos) > _B.GRIND_GATHER_R]
            except Exception:   # noqa: BLE001
                _lag = []
            if _lag and time.time() - getattr(party, "_grind_gather_t", 0) > 300:
                party._grind_gather_t = time.time()
                _lib.log(m.a, f"[聚拢] 去刷怪点前 {'、'.join(f.name for f in _lag)} 离队长 >{_B.GRIND_GATHER_R} 码，先聚拢再出发")
                party.gather(tuple(m.pos[:3]), tol=30)
                return True
            _lib.log(m.a, f"全队去刷怪点（{s.get('target') or '附近的怪'}，刷到 {s.get('until_level')} 级）")
            party.gather(pos)
            return True
        return False
    return False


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
            if p and _lib.dist((p["x"], p["y"]), e["pos"]) < 5 and x.st.get("combat"):
                return True
        time.sleep(0.8)
    return party.target == eid


def _p584_dl_expired(m):
    """P584：[死亡循环] 等待分支的统一计时。连续等待（两次调用间隔 ≤120 秒）满 DEATHLOOP_WAIT_S 返回 True，
    并把 P158 的计时对齐到同一起点（不重置）。"""
    now = time.time()
    if getattr(m, "_p584_since", None) is None or now - getattr(m, "_p584_t", 0) > 120:
        m._p584_since = now
    m._p584_t = now
    waited = now - m._p584_since
    if waited < _B.DEATHLOOP_WAIT_S:
        return False
    if not getattr(m, "_p158_since", None) or m._p158_since > m._p584_since:
        m._p158_since = m._p584_since
        m._p158_hit_t = now
    _INF.log_every(m.a, "p584exp", 60, f"[P584] [死亡循环] 原地等队长已等 {round(waited)} 秒（上限 {_B.DEATHLOOP_WAIT_S}），"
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
        _hi654 = _DOM_movement_travel._p654_route_high(m, (lp["x"], lp["y"], lp.get("z", m.pos[2] if len(m.pos) > 2 else 0)))
        if _hi654:
            _INF.log_every(m.a, "p654sneak", 120, f"[P654] 潜行汇合不走：路线经过 {len(_hi654)} 个高级刷新点（最高 {max(h[1][3] for h in _hi654)} 级，"
                                             f"第一个在 [{round(_hi654[0][1][0])}, {round(_hi654[0][1][1])}]），离队长 {round(d)} 码")
            return False
    # P622：13:45 盗贼离队长 2786 码仍「潜行汇合」规划 8 分 37 秒步行，走 7 分钟后死在 Redridge。离队长 >1000 码不潜行步行，
    # 交给追队飞行 / 炉石（P545 force）/ 原地等的后续分支
    if d > SNEAK_CHASE_MAX_D:
        _INF.log_every(m.a, "p622sneak", 120, f"[P622] 离队长 {round(d)} 码 >{SNEAK_CHASE_MAX_D}，不潜行步行汇合，改走追队飞行 / 炉石 / 原地等")
        return False
    try:
        if "Stealth" not in C._aura_names(m.st):
            m.cast("Stealth")
    except Exception:   # noqa: BLE001
        pass
    _INF.log_every(m.a, "sneakchase", 60, f"[潜行汇合] 离队长 {round(d)} 码（{str(why)[:40]}），是盗贼，潜行自己过去，不原地等队长来接")
    return True


def _p664_hold(m, party):
    """P664 c)：队长周围 400 码 60 分钟 ≥4 人次死亡（上次留城到期后则 ≥1 人次）→ 留城 30 分钟：回炉石点附近待命，返回 True。"""
    now = time.time()
    if now < getattr(party, "_p664_until", 0):
        h = party.home
        if h and _lib.dist(m.pos, h) > 60:
            _B.goto(m.a, h[0], h[1], h[2] if len(h) > 2 else m.pos[2], tol=30, timeout=120)
        else:
            time.sleep(2)
        return True
    end = getattr(party, "_p664_end", 0)
    if end and now - end < 3600:
        n = _DOM_common_helpers._recent_deaths_near(m.pos[0], m.pos[1], now - end, 400)
        need = 1
    else:
        n = _DOM_common_helpers._recent_deaths_near(m.pos[0], m.pos[1], 3600, 400)
        need = 4
        try:                                   # P668 e)：队长自己站在营地 / 冻结圈里，同片 60 分钟 ≥2 人次就留城，不等凑满 4 人次
            if _DOM_survival_death_retreat._in_camp_zone(m.map, m.pos):
                need = 2
        except Exception:   # noqa: BLE001
            pass
    if n >= need:
        party._p664_until = now + 1800
        party._p664_end = now + 1800
        _lib.log(m.a, f"[P664] 400 码内 {'60 分钟' if need == 4 else '上次留城后'} {n} 人次死亡且没有圈外可选点，全队留城 30 分钟")
        return True
    return False


def _p668_leader_out(m, party):
    """P668 d)：队长自己站在营地 / 冻结圈里、全队都不在战斗、且这一带 5 分钟内 250 码有 ≥2 人次死亡时，先回炉石点附近（出圈），
    同时记 party._p668_leave（5 分钟）。09:04–09:15 队长在 gnoll 圈里「全队探索」，没有任何一段代码把他带出来，队员追队被拉进圈里连死 4 人次。
    返回 True 表示这一轮已经处理（调用方 return）。"""
    try:
        if m.st.get("life", {}).get("state") not in (None, "alive"):
            return False
        if not _DOM_survival_death_retreat._in_camp_zone(m.map, m.pos):
            return False
        h = party.home
        if not h or _lib.dist(m.pos, h) < 60 or _lib.dist(m.pos, h) > 1500:   # 据点太远（>1500 码）不步行回去，交给炉石 / 飞行逻辑
            return False
        now = time.time()
        if now > getattr(party, "_p668_leave", 0):
            if _DOM_common_helpers._recent_deaths_near(m.pos[0], m.pos[1], 300, 250) < 2:
                return False
            party._p668_leave = now + 300
        _INF.log_every(m.a, "p668out", 60, f"[P668] 队长在营地/冻结圈内 {[round(m.pos[0]), round(m.pos[1])]}，"
                                       f"这一带 5 分钟内有死亡，先带全队出圈回 {party.home_name or '据点'}")
        _B.goto(m.a, h[0], h[1], h[2] if len(h) > 2 else m.pos[2], tol=30, timeout=120)
        return True
    except Exception as _ex:   # noqa: BLE001
        _INF.log_every(m.a, "p668err", 600, f"[P668] 队长出圈判断出错：{repr(_ex)[:100]}")
        return False


def _p989_spawn_move(m, party, who, sick, ents, now, moved):
    """P989：用户 2026-12-02 09:38「等人点尽量避开刷怪点」。08:42 / 08:57 / 09:23 法师三次死在 Wetlands Bluegill Murloc 刷怪点旁的等人点：
    _wait_spot_safe 眼前没活怪就不挪，不管脚下是刷怪点（怪被杀后刷回来）。等待点 P989_R 码内敌对刷怪点 ≥1（虚弱期）/ ≥2（正常）时，
    在 8 个方向 × P989_STEPS 码里挑刷怪点最少、离活怪最远的点挪过去；候选点排除湖框（WET_NOGO）、营地圈 / 冻结圈。
    挑不出刷怪点更少的点就不挪。只在主世界（map 0/1，有 DB 寻路）用。返回 True 表示已挪。"""
    if m.map not in (0, 1):
        return False
    pts = _DOM_logistics_bags_bank._p989_spawns(m, party, m.pos)
    if not pts:
        return False

    def _n(px, py):
        return sum(1 for q in pts if _math.dist((px, py), q) <= _B.P989_R)
    here = _n(m.pos[0], m.pos[1])
    if here < (1 if sick else 2):
        return False
    live = [e["pos"] for e in ents if e.get("kind", "creature") == "creature" and e.get("alive", True)
            and e.get("reaction") == "hostile" and e.get("pos")]
    best = None
    for _k in range(8):
        _a = _math.radians(45 * _k)
        for _s in _B.P989_STEPS:
            bx, by = m.pos[0] + _math.cos(_a) * _s, m.pos[1] + _math.sin(_a) * _s
            if T.in_wet_nogo(m.map, (bx, by)) or _DOM_survival_death_retreat._in_camp_zone(m.map, (bx, by)):
                continue
            cl = min((_math.dist((bx, by), h[:2]) for h in live), default=999.0)
            sc = (_n(bx, by), -cl, _s)
            if best is None or sc < best[0]:
                best = (sc, bx, by)
    if best is None or best[0][0] >= here:
        _INF.log_every(m.a, "p989none", 120, f"[P989] 等 {who}：脚下 {_B.P989_R} 码内 {here} 个敌对刷怪点，周围 {max(_B.P989_STEPS)} 码内找不到更少的点"
                                         f"（已排除湖框 / 营地圈 / 冻结圈），不挪")
        return False
    tx, ty = best[1], best[2]
    _lib.log(m.a, f"[P989] 等 {who} 的地方 {_B.P989_R} 码内有 {here} 个敌对刷怪点{'（虚弱期）' if sick else ''}，眼前没有成群的活怪也先挪到 "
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
    now = time.time()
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
            and e.get("reaction") == "hostile" and e.get("pos") and _lib.dist(m.pos, e["pos"]) <= (_B.WAIT_SAFE_R if sick else _B.CROWD_R)]
    if not near:                                     # 眼前没有活着的敌对怪：P989 再看脚下是不是刷怪点
        try:
            return _p989_spawn_move(m, party, who, sick, ents, now, moved)
        except Exception as ex989:   # noqa: BLE001
            _INF.log_every(m.a, "p989err", 300, f"[P989] 刷怪点检查出错：{repr(ex989)[:80]}")
            return False
    dense = _DOM_combat_hunting._near_dense(m, party, m.pos)
    if not dense and len(near) < (1 if sick else 2):
        try:      # P989：活怪不够数时也看脚下刷怪点
            return _p989_spawn_move(m, party, who, sick, ents, now, moved)
        except Exception as ex989:   # noqa: BLE001
            _INF.log_every(m.a, "p989err", 300, f"[P989] 刷怪点检查出错：{repr(ex989)[:80]}")
            return False
    if sick:
        _INF.log_every(m.a, "p591safe", 60, f"[P591] 虚弱期原地等 {who}，身边 {_B.WAIT_SAFE_R} 码内有 {len(near)} 只敌对怪，先退开再等")
    c = (sum(p[0] for p in near) / len(near), sum(p[1] for p in near) / len(near))
    dx, dy = m.pos[0] - c[0], m.pos[1] - c[1]
    n = max(1.0, (dx * dx + dy * dy) ** 0.5)
    tx, ty = m.pos[0] + dx / n * _B.WAIT_SAFE_R, m.pos[1] + dy / n * _B.WAIT_SAFE_R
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
            _bx, _by = m.pos[0] + _math.cos(_a) * _B.WAIT_SAFE_R, m.pos[1] + _math.sin(_a) * _B.WAIT_SAFE_R
            _cl = _clear(_bx, _by)
            if _best is None or _cl > _best[0]:
                _best = (_cl, _bx, _by)
        if _best is None or _best[0] < 30:
            _INF.log_every(m.a, "p170_nosafe", 60, f"[P170] 等 {who}：周围 {_B.WAIT_SAFE_R} 码内找不到离怪 30 码以上的退点，不挪")
            return False
        tx, ty = _best[1], _best[2]
    _lib.log(m.a, f"[等人] 等 {who} 的地方是怪群旁（{dense or f'眼前 {_B.CROWD_R} 码内 {len(near)} 只'}），"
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
    now = time.time()
    out = set()
    for name, v in (party.__dict__.get("_kill_s") or {}).items():
        v = [x for x in v if now - x[0] < SPLIT_WIN_S]
        if len(v) >= 3 and sorted(x[1] for x in v)[len(v) // 2] <= _B.SPLIT_KILL_S:
            out.add(name)
    if out != party.__dict__.get("_split_prev"):
        party._split_prev = out
        if out:
            _lib.log(party.leader.a, f"[分头打怪] {sorted(out)} 最近几只都是 {_B.SPLIT_KILL_S:.0f} 秒内打死，"
                                f"打这种怪时大家在队长 {SPLIT_R} 码内各自找怪打")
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
            _INF.log_every(m.a, "p705split", 20, f"[P705] 撤退令有效（{_src705}），不分头打怪")
            return False
    except Exception:   # noqa: BLE001
        pass
    if time.time() < getattr(party, "_strong_alert_until", 0):
        # P178：10:07–10:09 Dust Devil（19 级游荡）在附近时分头打怪把法师、潜行者各派到 36–45 码外，两人先后被围死。
        # 出现过「高级/稀有怪在打队员」后 10 分钟内不分头，大家留在队长身边
        _INF.log_every(m.a, "splitstrong", 120, "[分头打怪] 10 分钟内出现过高级/稀有怪打人，暂不分头，留在队长身边")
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
    try:      # P829：自拉前自己要在队长 + ≥2 名队友 30 码内（队伍不足 4 人时按有的人数），否则被打时没人接应
        _near829 = [x for x in party.members if x is not m and x.pos and m.pos and _lib.dist(x.pos, m.pos) <= 30
                    and (x.st.get("life") or {}).get("state", "alive") == "alive"]
        _need829 = min(3, len(party.members) - 1)
        if m is not party.leader and (party.leader not in _near829 or len(_near829) < _need829):
            _INF.log_every(m.a, "p829split", 120, f"[P829] 分头打怪不自拉：30 码内只有 {len(_near829)} 人（需要队长 + 共 {_need829} 人），留在队伍里")
            return False
    except Exception as ex829:   # noqa: BLE001
        _INF.log_every(m.a, "p829err2", 300, f"[P829] 分头自拉人数判断出错：{repr(ex829)[:80]}")
    _heal = [x for x in party.members if x is not m and x.cls in C.HEALS and x.st.get("pos")
             and (x.st.get("life") or {}).get("state", "alive") == "alive"]
    lxy = (lp["x"], lp["y"])
    cands = []
    # P249：分头打怪只看击杀秒数，灰怪死得最快所以最容易被选中（20:37 lv9 Riverpaw Runt、20:52 lv5 Defias Cutpurse，队伍 15–17 级，
    # 60 分钟经验 0）。候选怪等级低于队伍最低级 −5 的不去打（灰名无经验）
    _split_floor = (_DOM_common_helpers._min_lvl(party) or 0) - 5
    for e in ents:
        if e.get("name") not in names or not _DOM_combat_hunting.attackable(e) or e["id"] in party.claimed or e["id"] == party.target:
            continue
        if _split_floor > 0 and (e.get("level") or 99) < _split_floor:
            _INF.log_every(m.a, "split_grey", 300, f"[P249] 分头不打 {e.get('name')}（lv{e.get('level')} < {_split_floor}，灰怪无经验）")
            continue
        if (e.get("hp") or {}).get("pct", 100) < 100 or (e.get("target") or {}).get("name"):
            continue                                    # 已经有人在打 / 它在打人
        if T.mob_in_water(m.map, e.get("pos")):          # P610：水里的怪不分头去打
            _INF.log_every(m.a, f"p610split:{e['id']}", 120, f"[P610] 分头打怪不选 {e.get('name')}：在 Lake Everstill 水里")
            continue
        if _lib.dist(e["pos"], lxy) > SPLIT_R or (e.get("distance") or 99) > 45:
            continue
        if _near_strong_spot(party, e["pos"], _B.STRONG_SPOT_R):
            continue                                    # P194 半径 70→150；P187：10 分钟闸门过期后（11:14 / 11:17 两次）仍在 Dust Devil 出没点 70 码内的怪不单独去拉
        if any(o is not e and _DOM_combat_hunting.attackable(o) and (o.get("hp") or {}).get("pct", 100) == 100
               and _lib.dist(o["pos"], e["pos"]) < 12 for o in ents):
            continue                                    # 旁边还有满血的怪：拉它会带出第二只
        if any(o is not e and _DOM_combat_hunting.attackable(o) and o.get("alive", True) and _lib.dist(o["pos"], e["pos"]) < 20 for o in ents):
            continue                                    # P215：20 码内还有别的活怪（水边 Murloc 成对出现），不单独去
        if _heal and not any(_lib.dist((h.st["pos"]["x"], h.st["pos"]["y"]), e["pos"]) <= 35 for h in _heal):
            continue                                    # P215：离所有治疗 >35 码，治疗够不着
        cands.append(e)
    if not cands:
        return False
    e = min(cands, key=lambda x: x.get("distance") or 99)
    if _DOM_combat_hunting._avoid_pull(m, party, e):
        return False
    party.claimed.add(e["id"])
    try:
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        _lib.log(m.a, f"[分头打怪] 自己去打 {e['name']}（lv{e.get('level')}，{round(e.get('distance') or 0)} 码）")
        m.fight(e["id"], timeout=30)
    finally:
        party.claimed.discard(e["id"])
    m.loot_nearby(30)
    return True


def _p729_hold_dead(m, party):
    """P729：hold 期间队长占着 m.lock、follower 取不到锁。无锁读 status，倒地 / 灵魂就无锁调 handle_death（放灵魂、跑尸）。
    返回 True 表示我是倒地 / 灵魂（调用方 continue，不去抢锁）。出错只记日志。"""
    try:
        if time.time() - getattr(m, "_p729_st_t", 0) < 3:
            return bool(getattr(m, "_p358_dead", False))
        m._p729_st_t = time.time()
        m.status()
        if (m.st.get("life") or {}).get("state", "alive") == "alive":
            return False
        # P938：用户 2026-11-30「附近有会复活术的牧师就不放灵魂，等他打完来复活」。
        # 原来 hold 期间倒地直接 handle_death，绕过了 await_res（06:25 法师、08:10 盗贼都这样放了灵魂）。
        if (m.st.get("life") or {}).get("state") == "dead" and await_res(m, party):
            _INF.log_every(m.a, "p938wait", 60, "[P938] 全队 hold 中倒地，附近有复活者，先不放灵魂（走 await_res）")
            return True
        _INF.log_every(m.a, "p729dead", 60, "[P729] 全队 hold 且队长占着我的锁，我已倒地 / 是灵魂：不等锁，直接放灵魂 / 跑尸")
        m.handle_death()
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p729err", 120, f"[P729] hold 期间处理死亡出错：{repr(ex)[:100]}")
        return bool(getattr(m, "_p358_dead", False))


def _p925_power_ratio(m, party, att):
    """P925：在场战力 / 怪群战力（_power.assess 的 now / need）。算不出返回 None（调用方不据此否决 hold）。"""
    try:
        if party is None:
            return None
        ents = _DOM_combat_hunting._seen_ents(m)
        byid = {e.get("id"): e for e in ents}
        a2 = [byid.get(a.get("id")) or a for a in att]
        a2 = [a for a in a2 if a.get("pos")]
        if not a2:
            return None
        e = min(a2, key=lambda a: a.get("distance") or _lib.dist(m.pos, a["pos"]))
        pa = _power.assess(m, party, e, ents)
        return pa["now"] / pa["need"] if pa["need"] > 0 else None
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p925ratioerr", 300, f"[P925] 战力比算不出，不据此否决：{repr(ex)[:80]}")
        return None


def _p925_solo_verdict(m, att, d, hp, can_stand, party=None):
    """P925：落单被打时 P623 / P703 / P806 / P685 原来各自判，对 274–295 码给出相反结论（先 P806「不步行撤过去」→ P685 背离撤，下一拍
    P703「撤不掉原地打」，22:09–22:10 血 36%→33% 死）。统一成一个裁决，d = 最近队友码数：
      run       d ≤P515_RUN_MAX 且追得上（怪都不快、或队友 ≤P703_MATE_NEAR）→ 照 _p515_solo_run 往队友撤
      hold      能站住（P808）且追兵有快怪、撤不掉 → 原地打并自保
      back_away 站不住，或 d >P515_RUN_MAX 且不能原地打 → 脱离技能 + 自疗 + 背离攻击者（P685 / P357），不原地打
    back_away 选定后 P925_LOCK_S 秒内不改成 hold（血回上来也不翻），hold 每次重判（血掉到 P808 线以下立刻改 back_away）。出错按 hold 旧行为。"""
    try:
        now = time.time()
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
            _INF.log_every(m.a, "p925nohold", 20, f"[P925] 本可原地打但{why}，改 back_away（往队友 / 锚点撤，不原地打）")
        m._p925_v = ("back_away", now)
        return "back_away"
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p925verr", 300, f"[P925] 落单裁决出错，按原地打：{repr(ex)[:80]}")
        return "hold"


def _p1002_nearest(m, party):
    """P1002：全队活着的人里离自己最近的（不只 pa["missing"]），日志用，如「全队最近 Linyeshtwo 22 码」。算不出返回空串。"""
    try:
        c = [(_lib.dist(m.pos, x.pos), x.name) for x in party.members if x is not m and _DOM_survival_death_retreat._alive(x) and x.pos]
        if not c:
            return "全队最近 无"
        dd, nm = min(c)
        return f"全队最近 {nm} {round(dd)} 码"
    except Exception:   # noqa: BLE001
        return ""


def _p1002_help_tank(m, party):
    """P1002：坦克（_p948_tank，不是队长时）读到 party._help_call（P925_CALL_S 秒内有效）就自己 goto 到喊人者 P925_CANCEL_R 码内，不等队长
    （13:25 a5 喊人 8 秒内队长没回应、41 秒死）。条件：活着、血 ≥70%、没在战斗、在野外 map 0、离喊人者 ≤P925_CALL_D；
    路程 /7 > 剩余喊人时间 +30 秒就不去（赶不到）。每次最多 goto 15 秒，下一 tick 重判。做了事返回 True。只增加一个响应者，不拦任何行动。"""
    hc = getattr(party, "_help_call", None)
    if not hc or m is party.leader or m.name == hc.get("name") or not _DOM_survival_death_retreat._alive(m) or m.map != 0:
        return False
    if _p948_tank(party) is not m:
        return False
    now = time.time()
    left = _B.P925_CALL_S - (now - hc["t"])
    if left <= 0 or (m.st.get("hp_pct") or 100) < 70 or m.st.get("combat"):
        return False
    caller = next((x for x in party.members if x.name == hc["name"]), None)
    if caller is None or not _DOM_survival_death_retreat._alive(caller):
        return False
    cp = caller.st.get("pos") or {"x": hc["pos"][0], "y": hc["pos"][1], "z": hc["pos"][2]}
    d = _lib.dist(m.pos, (cp["x"], cp["y"]))
    if d <= _B.P925_CANCEL_R:
        if not hc.get("tank_done"):
            hc["tank_done"] = True
            _lib.log(m.a, f"[P925] 喊人结果：坦克 {m.name} {round(now - hc['t'])} 秒后已进 {hc['name']} {_B.P925_CANCEL_R} 码内")
        return False
    if d > _B.P925_CALL_D or d / 7 > left + 30:
        _INF.log_every(m.a, "p1002far", 30, f"[P1002] 坦克 {m.name} 离喊人者 {hc['name']} {round(d)} 码，赶不到，不去")
        return False
    _INF.log_every(m.a, "p1002go", 30, f"[P1002] 坦克 {m.name} 回应 {hc['name']} 的喊人：{round(d)} 码外，不等队长，直接过去")
    if getattr(m, "_following", False):
        m.a.call("stop_follow")
        m._following = False
    _B.goto(m.a, cp["x"], cp["y"], cp.get("z", hc["pos"][2]), tol=_B.P925_CANCEL_R, timeout=15, max_legs=2)
    return True


def _p925_call(m, party, att, d, mate_name):
    """P925：喊人。落单的人撤不掉 / 站不住时，写 party._help_call = {name, pos, t}，队长 tick 看到后（P925_CALL_S 秒内有效）带全队往他的位置走
    （leader_tick 包装 _p925_help_leader）。P925_CALL_D 码外不喊。10 秒限频，同一个人只保留最新一条。"""
    try:
        if party is None or d > _B.P925_CALL_D or m is party.leader:
            return
        hc = getattr(party, "_help_call", None)
        if hc and hc.get("name") == m.name and time.time() - hc.get("t", 0) < 10:
            return
        party._help_call = {"name": m.name, "pos": (m.pos[0], m.pos[1], m.pos[2]), "t": time.time(), "d": d, "logged": False}
        _lib.log(m.a, f"[P925] 喊人：{m.name} 在 ({round(m.pos[0])},{round(m.pos[1])}) 被 {len(att)} 只怪打，队友 {mate_name} {round(d)} 码（{_p1002_nearest(m, party)}）")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p925callerr", 300, f"[P925] 喊人出错：{repr(ex)[:80]}")


def _p776_hold(m, party=None):
    """P776：P623 / P703 / P738 选了「原地打」：记 m._solo_hold_until，并取消还没到期的撤退令（no_attack_until / retreat_goal），
    否则 P592 / P657 同秒写撤退令把还手挡掉（Linyeshtwo 08:52 81% 血 24 秒死、没有攻击记录）。"""
    try:
        now = time.time()
        # P808：血 <50% 且没有自保 / 接应时，撤退令有效期内以撤退为准，不取消（P592 的撤退令不被「原地打」覆盖）
        if (getattr(m.a, "_no_attack_until", 0) > now or getattr(m.a, "_retreat_goal", None)) and not _DOM_survival_death_retreat._p808_can_stand(m, party):
            return
        m._solo_hold_until = now + _CONST.P776_HOLD_S
        if getattr(m.a, "_no_attack_until", 0) > now or getattr(m.a, "_retreat_goal", None):
            m.a._no_attack_until = 0
            m.a._retreat_goal = None
            _INF.log_every(m.a, "p776cancel", 20, "[P776] 已决定原地打，取消还没到期的撤退令，允许还手")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p776err", 300, f"[P776] 记原地打标记出错：{repr(ex)[:80]}")


def _p836_note_swarm(party, pos, txt):
    """P836：赶路战力 / P441 判「全队打不过 / 要等人」的怪群，记到 party._p836_swarm=(时间, x, y, 说明)，
    供 _p738_weak_att / _p776_holding / watch.peel / watch.pick_assist 读（原来各入口只数 1–2 只打过来的怪，不知道 1–10 秒前已判过怪群）。"""
    try:
        if party is not None and pos:
            party._p836_swarm = (time.time(), pos[0], pos[1], str(txt)[:60])
    except Exception:   # noqa: BLE001
        pass


def _p776_holding(m, party=None):
    if time.time() >= getattr(m, "_solo_hold_until", 0):
        return False
    # P836：持锁期间附近怪群刚判「全队打不过」，解除原地打的锁，让 P592 / P657 往队长 / 灵魂医者撤（01:25:46 锁住后怪群涨到 8 只团灭）
    _sw = _p836_swarm(m, party if party is not None else getattr(m, "_party", None))
    if _sw:
        m._solo_hold_until = 0
        _INF.log_every(m.a, "p836unlock", 20, f"[P836] 怪群刚判打不过（{_sw}），解除原地打的锁，走撤退")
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
            _INF.log_every(m.a, "p963sw", 10, f"[P963] {m.name} map {prev}→{cur}，清撤退状态")
        if cur is not None:
            m.a._p963_map = cur
        _gm = getattr(m.a, "_retreat_goal_map", None)
        if getattr(m.a, "_retreat_goal", None) and _gm is not None and cur is not None and _gm != cur:
            m.a._retreat_goal = None
            _INF.log_every(m.a, "p963gm", 10, f"[P963] 撤退点是 map {_gm} 的坐标，我在 map {cur}，撤退目标作废")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p963err", 300, f"[P963] 地图切换处理出错：{repr(ex)[:80]}")


def await_res(m, party):
    """P89 第 3 条：倒地后队里有人能复活我 → 先不释放灵魂，每 3 秒接受一次复活请求，最多 RES_WAIT_MAX 秒。
    返回 True 表示还在等（这一 tick 用掉了）。"""
    if party is None:
        return False
    # 用户 2026-11-30「牧师在有复活技能的情况下，附近队员死亡，优先牧师战斗后复活，不要释放灵魂」：
    # 原来要求复活者「此刻不在战斗」（can_res），而队友多半是在战斗中死的，牧师正在打 → 判成没人能复活，立刻释放灵魂跑尸。
    # 改成：附近有活着、会复活术的队友（在不在战斗都算）就等，最多 RES_WAIT_COMBAT 秒；复活者也死了才释放
    _rezzers = [x for x in party.members if x is not m and _DOM_survival_death_retreat._alive(x)
                and any(x.spell(s) for s in T.RES_SPELLS) and _lib.dist(x.pos, m.pos) < RES_NEAR_R]
    if _rezzers:
        t0 = getattr(m, "_res_wait_t", 0)
        if not t0 or time.time() - t0 > _B.RES_WAIT_COMBAT + 120:
            m._res_wait_t = t0 = time.time()
            _lib.log(m.a, f"倒地，{_rezzers[0].name} 会复活术（在附近），不释放灵魂，等他打完来复活（最多 {_B.RES_WAIT_COMBAT} 秒）")
        if time.time() - t0 <= _B.RES_WAIT_COMBAT:
            m.a.call("accept_resurrect")
            if (m.status().get("life") or {}).get("state") == "alive":
                _lib.log(m.a, "队友复活了我，不用跑尸")
                m._res_wait_t = 0
                m._post_res = True
                return True
            time.sleep(3)
            return True
    t0 = getattr(m, "_res_wait_t", 0)
    if not t0 or time.time() - t0 > _B.RES_WAIT_MAX + 120:     # 新的一次死亡（P93：等待上限可能延到 +60）
        m._res_extra = False
        rez = [x for x in party.members if x is not m and _DOM_survival_death_retreat._can_res_safe(x)
               and _lib.dist(x.pos, m.pos) < 80]
        if not rez:
            return False
        m._res_wait_t = t0 = time.time()
        _lib.log(m.a, f"倒地，{rez[0].name} 会复活术，先等 {_B.RES_WAIT_MAX} 秒不释放灵魂")
    rc = getattr(party, "_res_clear", None)
    hunt_t = getattr(party, "_hunt_t", 0)
    # P93 第 2 条：队长在清尸体旁的怪时继续等，最多再等 60 秒
    if (rc and time.time() - rc[1] < 90) or time.time() - hunt_t < 20:
        m._res_extra = True
    limit = _B.RES_WAIT_MAX + (60 if getattr(m, "_res_extra", False) else 0)
    if time.time() - t0 > limit:
        m._res_extra = False
        return False
    if not any(_DOM_survival_death_retreat._can_res_safe(x) for x in party.members if x is not m):
        _lib.log(m.a, "能复活我的队友也倒了 / 进了战斗，释放灵魂")
        m._res_wait_t = time.time() - _B.RES_WAIT_MAX - 1
        return False
    m.a.call("accept_resurrect")
    if (m.status().get("life") or {}).get("state") == "alive":
        _lib.log(m.a, "队友复活了我，不用跑尸")
        m._res_wait_t = 0
        m._post_res = True
        return True
    time.sleep(3)
    return True


def _p973_trail_pt(m, party, atts):
    """P973：来路点。先用全队 60–180 秒前的 _p948_trail_pt；没有就退到自己 _P948_TR 里 20–60 秒前、离当前攻击者 >30 码的位置。都没有返回 None（调用方写日志并继续冲）。"""
    _tp = _p948_trail_pt(m, party)
    if _tp:
        return _tp
    try:
        now = time.time()
        mobs = [tuple(a["pos"][:2]) for a in atts if a.get("pos")]
        for (t, x, y, z) in reversed(_B._P948_TR.get(m.name, [])):
            if 20 <= now - t <= 60 and (not mobs or min(_lib.dist((x, y), q) for q in mobs) > 30):
                return (x, y, z)
    except Exception:   # noqa: BLE001
        pass
    return None


P1010_MEMBER_R = 250      # P1010：离入口 ≤ 这么近的人保持 P973 原逻辑
P1010_NEAR_R = 150        # P1010：队长 / 一半以上队友在身边这么近内就不去集合点
P1010_MEMBER_S = 120      # P1010：每人去集合点最多这么久，到点照原逻辑冲（不推迟进本）


def _p1010_member_rally(m, party, st, ep, d):
    """P1010：冲入口模式里，离入口 >250 码、队长不在 150 码内且身边 150 码内的队友不到一半、被打时不处理：去 dungeon._p1010_rally 登记的集合点汇合。
    集合点在 15 分钟内登记过才生效；到集合点 40 码内、或本人累计去了 120 秒就恢复原冲法。返回 True 表示本 tick 已用掉。"""
    if d <= P1010_MEMBER_R or party is None:
        return False
    rec = party.__dict__.get("_p1010_rally")
    now = time.time()
    if not rec or now - rec[1] > 900 or st.get("attacker_details"):
        return False
    pt = rec[0]
    if _lib.dist(m.pos, pt) <= 40:
        return False
    t0 = getattr(m.a, "_p1010_t0", 0) or 0
    if now - t0 > 300:      # 上一轮的计时过期，重新开始
        t0 = m.a._p1010_t0 = now
    if now - t0 > P1010_MEMBER_S:
        return False
    others = [x for x in party.members if x is not m and (x.st.get("life") or {}).get("state", "alive") == "alive"
              and x.map == m.map and x.st.get("pos")]
    if not others:      # P1011：同图没有活着的队友（其余人都已进本）时没人可汇合，直接冲入口，不去集合点白等 120 秒
        return False
    near = [x for x in others if _lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) <= P1010_NEAR_R]
    ld = party.leader
    if ld is not m and ld in near:
        return False
    if others and len(near) * 2 >= len(others):
        return False
    _INF.log_every(m.a, "p1010m", 15, f"[P1010] {m.name} 离入口 {round(d)} 码，队长 / 大部分队友不在 {P1010_NEAR_R} 码内（身边 {len(near)}/{len(others)}），"
                 f"去集合点 {[round(pt[0]), round(pt[1])]} 汇合再冲（{round(now - t0)} / {P1010_MEMBER_S} 秒）")
    _B.goto(m.a, pt[0], pt[1], pt[2], tol=8, timeout=8, max_legs=2)
    return True


P1012_SEG_YD = 20       # P1012：冲入口 nav 每段最多走这么远（码）
P1012_SEG_S = 3         # P1012：每段最多这么久（秒），段间复核掉血 / 自保
P1012_NEAR_R = 150      # P1012：离入口 ≤ 这么近且来路穿过攻击者时不往回撤
P1012_BLOCK_R = 20      # P1012：来路离攻击者 < 这么近算「穿过攻击者」
P1012_SELFSAVE_HP = 80  # P1012：冲入口途中 ≥3 只贴身且 hp 低于它就放瞬发自保（P651 原来要 <50%）
_P1012_IMMUNE = ("Divine Protection", "Divine Shield", "Power Word: Shield", "Ice Block")


def _p1012_clamp_wp(here, wp):
    """P1012：路点离自己超过 P1012_SEG_YD 码就沿方向截到 P1012_SEG_YD 码处（z 线性插值）。"""
    dd = _lib.dist(here, wp)
    if dd <= P1012_SEG_YD or dd <= 0:
        return wp
    k = P1012_SEG_YD / dd
    hz = here[2] if len(here) > 2 else wp[2]
    return (here[0] + (wp[0] - here[0]) * k, here[1] + (wp[1] - here[1]) * k, hz + (wp[2] - hz) * k)


def _p1012_seg(m, wp):
    """P1012：一段 ≤P1012_SEG_S 秒：只发一次 move_to，每秒读位置，到路点 3 码内提前结束。返回离路点距离。
    （lib._walk 超时后会再试 2 轮 move_to，一次 nav 调用实测 12–31 秒，期间不复核血量。）"""
    a = m.a
    a.call("move_to", x=wp[0], y=wp[1], z=wp[2])
    t0 = time.time()
    dd = _lib.dist(_lib.pos(a), wp)
    while dd > 3 and time.time() - t0 < P1012_SEG_S:
        time.sleep(1.0)
        dd = _lib.dist(_lib.pos(a), wp)
    return dd


def _p1012_selfsave(m):
    """P1012：冲入口途中 ≥3 只攻击者 10 码内且 hp<80% 就放瞬发自保（Renew / 盾 / 脱离技能 / 药水），不等 P651 的 50%。"""
    try:
        s_ = getattr(m.a, "_last_status", None) or {}
        hp = s_.get("hp_pct")
        close = [x for x in (s_.get("attacker_details") or []) if (x.get("distance") or 99) <= 10]
        if hp is not None and hp < P1012_SELFSAVE_HP and len(close) >= 3:
            _DOM_movement_travel._p651_walk_selfsave(m.a, force=True, hp_lt=P1012_SELFSAVE_HP)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p1012selferr", 300, f"[P1012] 冲入口自保出错：{repr(ex)[:80]}")


P1016_WIN_S = 10        # P1016：掉血速率看最近这么久的血量历史（= brain.STRONG_SAVE_WIN）


def _p1016_hp_drop(m, hp, win=P1016_WIN_S):
    """P1016：16:19:40 a1 一次 nav 阻塞 11 秒，_hp_hist 最后一个样本还是 tick 开头的 96%，现在 hp 48%，
    旧算法 `_hp_hist[-1]` 对 `[0]` 看不到这一截（样本间隔不足 3 秒就当 0），P1012 误判「近 4 秒没掉血」。
    这里把当前 hp 当最新样本补进窗口历史，返回 (窗口内最高 hp 到现在的掉血百分点, 每秒掉血速率)。"""
    try:
        now = time.time()
        pts = [(t, h) for t, h in (getattr(m, "_hp_hist", None) or []) if now - t <= win and h is not None]
        pts += [(t, h) for t, h in (getattr(m, "_p969_hist", None) or []) if now - t <= win and h is not None]
        if not pts:
            return 0.0, 0.0
        t0, h0 = max(pts, key=lambda x: (x[1], -x[0]))
        drop = max(0.0, h0 - hp)
        return drop, drop / max(1.0, now - t0)
    except Exception:   # noqa: BLE001
        return 0.0, 0.0


def _p1012_keep_dashing(m, st, d, hp, rate, tag, drop4=None):
    """P1012：判「冲不到」前先看免伤：身上有免伤 aura，或最近 4 秒没掉血（drop4<=0 / rate==0）时，
    用最近 20 秒内的最大掉血速率估计：剩余血量 / 速率 > 剩余路程 / 6 码每秒 就继续冲（返回 True，写日志）。"""
    try:
        now = time.time()
        auras = {x.get("name") for x in ((getattr(m.a, "_last_status", None) or st).get("auras") or []) if isinstance(x, dict)}
        imm = [n for n in _P1012_IMMUNE if n in auras]
        _d16, _r16 = _p1016_hp_drop(m, hp)      # P1016：用补了当前 hp 的窗口历史重算，旧快照会把掉血算成 0
        rate = max(rate, _r16)
        drop4 = max(drop4, _d16) if drop4 is not None else _d16
        zero = (drop4 <= 0) if drop4 is not None else (rate <= 0)
        _n40 = [x for x in ((getattr(m.a, "_last_status", None) or st).get("attacker_details") or []) if (x.get("distance") or 99) <= 40]
        if zero and not imm and len(_n40) >= 3:      # P1016：≥3 只攻击者时不能用「没掉血」放行继续冲（读数可能是旧的）
            _INF.log_every(m.a, "p1016many", 10, f"[P1016] {m.name} {tag} 攻击者 {len(_n40)} ≥3，不按「近 4 秒没掉血」放行继续冲（hp {round(hp)}% 离入口 {round(d)} 码）")
            return False
        if rate > 0 and not imm:
            m._p1012_peak = (now, rate)
        if not (imm or zero):
            return False
        pk = getattr(m, "_p1012_peak", None)
        est = max(rate, pk[1] if pk and now - pk[0] <= 20 else 0.0)
        ok = est <= 0 or hp / est > d / 6.0
        if ok:
            _INF.log_every(m.a, "p1012imm", 10, f"[P1012] {m.name} {tag} 判冲不到前复核：{'免伤 ' + '/'.join(imm) if imm else '近 4 秒没掉血'}，"
                                           f"hp {round(hp)}% 估计掉血 {est:.1f}%/秒，离入口 {round(d)} 码，{'血量够' if est > 0 else '无掉血'}，继续冲")
        return ok
    except Exception:   # noqa: BLE001
        return False


def _p1012_trail_blocked(m, tp, atts):
    """P1012：从自己到来路点 tp 的线段前进方向上（投影在线段内），有攻击者离线段 <P1012_BLOCK_R 码：往回撤要穿过攻击者。
    攻击者在自己身后（投影 <=0）的不算，那是追兵，撤退是在甩开它。没有坐标的攻击者不算。"""
    try:
        hx, hy = tuple(_lib.pos(m.a)[:2])
        vx, vy = tp[0] - hx, tp[1] - hy
        L2 = vx * vx + vy * vy
        if L2 <= 0:
            return False
        for x in atts:
            ap = x.get("pos")
            if not ap:
                continue
            t = ((ap[0] - hx) * vx + (ap[1] - hy) * vy) / L2
            if t <= 0:
                continue
            t = min(1.0, t)
            if _lib.dist((ap[0], ap[1]), (hx + vx * t, hy + vy * t)) < P1012_BLOCK_R:
                return True
    except Exception:   # noqa: BLE001
        pass
    return False



def _p960_dash_tick(m, party, st):
    """P960：冲入口模式 party 级：成员线程在 common_tick 最前面直接往入口跑，≤55 码 enter_dungeon。
    早于 P948 固守 / 全队撤 / P657·P662 / 协助 / 拾取 / 治疗，不嘲讽、不协助。到期（120 秒）或进了副本即解除，没有任何封锁。"""
    try:
        ep = _DOM_questing_quests._p960_dash_ep(party)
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
            if _DOM_common_helpers.res_sick_left(m) > 0 or getattr(m, "_post_res", False):
                _INF.log_every(m.a, "p966sick", 60, f"[P966] {m.name} 复活虚弱，不参加冲入口，留在医者处等队长来接")
                return False
        except Exception:   # noqa: BLE001
            pass
        d = _lib.dist(m.pos, ep)
        if d > _B.P960_DASH_FAR:
            return False
        try:      # P1010：冲入口途中离入口 >250 码、队长 / 大部分队友不在身边 150 码内：去集合点汇合，不一个人冲营地（≤250 码照 P973 原逻辑；每人最多 120 秒）
            if _p1010_member_rally(m, party, st, ep, d):
                return True
        except Exception as _e1010:   # noqa: BLE001
            _INF.log_every(m.a, "p1010merr", 300, f"[P1010] 队员集合判断出错：{repr(_e1010)[:80]}")
        try:      # P966 E：冲不到就别冲（血量降速 × 路程时间 > 剩余血量，或远处低血被 ≥3 只围）：沿来路点出圈，队友进本后再按 P960 冲
            _hp = st.get("hp_pct")
            _atts = [x for x in (st.get("attacker_details") or []) if (x.get("distance") or 99) <= 40]
            if _hp is not None and d > 65:
                _h = getattr(m, "_hp_hist", []) or []
                _rate = 0.0
                if len(_h) >= 2 and _h[-1][0] - _h[0][0] >= 3:
                    _rate = max(0.0, (_h[0][1] - _h[-1][1]) / (_h[-1][0] - _h[0][0]))   # 每秒掉的血量百分点
                _rate = max(_rate, _p1016_hp_drop(m, _hp)[1])      # P1016：补当前 hp 当最新样本，nav 阻塞后旧历史会把速率算成 0
                _eta = d / 6.0
                if len(_atts) >= 3:
                    try:      # 冲的途中被 ≥3 只围：先放职业脱离技能（新星 / 闪现 / 消失 / 盾）
                        _DOM_survival_death_retreat._p576_escape(m, _atts, hold_ok=False, party=party)
                    except Exception:   # noqa: BLE001
                        pass
                _bail = bool(_atts) and ((_hp - _rate * _eta < 15 and _rate > 0) or (d > 150 and _hp < 50 and len(_atts) >= 3))
                if _bail and _p1012_keep_dashing(m, st, d, _hp, _rate, "P966"):      # P1012：免伤 / 近 4 秒没掉血时按剩余血量 / 掉血速率判，够就继续冲
                    pass
                elif _bail:
                    _tp = _p973_trail_pt(m, party, _atts)      # P973：没有全队来路点时退到自己 20–60 秒前的位置
                    if _tp and d <= P1012_NEAR_R and _p1012_trail_blocked(m, _tp, _atts):      # P1012：离入口 ≤150 码，来路穿过攻击者 20 码内，不往回撤
                        _INF.log_every(m.a, "p1012blk", 15, f"[P1012] {m.name} 离入口 {round(d)} 码 ≤{P1012_NEAR_R}，来路点 {[round(_tp[0]), round(_tp[1])]} "
                                                      f"要穿过攻击者 {P1012_BLOCK_R} 码内，不往回撤，继续冲进本（hp {round(_hp)}% 攻击者 {len(_atts)}）")
                    else:
                        if not _tp:      # P978：没有来路点时不再「继续冲」，改成背离攻击者
                            if _DOM_survival_death_retreat._p978_flee_no_trail(m, party, d, _hp, _atts):
                                return True
                        if _tp:
                            _INF.log_every(m.a, "p966e", 15, f"[P966] {m.name} 离入口 {round(d)} 码 hp {round(_hp)}% 攻击者 {len(_atts)}（降速 {_rate:.1f}%/秒，预计 {round(_eta)} 秒），"
                                                      f"冲不到，沿来路点 {[round(_tp[0]), round(_tp[1])]} 出圈，队友进本后再冲")
                            m.a.call("move_to", x=_tp[0], y=_tp[1], z=_tp[2])
                            time.sleep(2)
                            return True
        except Exception as _e966:   # noqa: BLE001
            _INF.log_every(m.a, "p966eerr", 300, f"[P966] 冲得到判断出错：{repr(_e966)[:80]}")
        try:      # P967：冲入口有效期内登记入口为唯一撤退点（_p533_goal 据此拒绝别处的撤退目标），清掉指向别处的旧撤退目标，复用 P965 的 _camp_plan 锁
            _dd967 = party.__dict__.get("_dng_dash")
            m.a._p967_dash = (_dd967[0], tuple(ep))
            _rg967 = getattr(m.a, "_retreat_goal", None)
            if _rg967 and _lib.dist((_rg967[1], _rg967[2]), ep) > 40:
                m.a._retreat_goal = None
                _INF.log_every(m.a, "p967clr", 15, f"[P967] {m.name} 冲入口中，清掉指向 {[round(_rg967[1]), round(_rg967[2])]} 的撤退目标，撤退点 = 入口")
            party._camp_plan = (_dd967[0], ep[0], ep[1], "P967 入口")
        except Exception as _e967:   # noqa: BLE001
            _INF.log_every(m.a, "p967err", 300, f"[P967] 登记入口撤退点出错：{repr(_e967)[:80]}")
        m.a._dash_until = time.time() + 20          # P960：单独字段，P657 / P662 / P199 / P533 不认它（不再冒充撤退令）
        if (getattr(m.a, "_no_attack_until", 0) or 0) > time.time():
            m.a._no_attack_until = 0                # 旧撤退令会把人往撤退点拉回，冲入口时清掉（只在冲入口有效期内）
        _INF.log_every(m.a, "p960dash", 10, f"[P960] 冲入口：离入口 {round(d)} 码，直接跑，不协助 / 不固守 / 不撤（攻击者 {len(st.get('attacker_details') or [])}）")
        # P960 重开：_p533_goal 40 秒到点失效 → 每个 tick 都刷新为 90 秒
        _DOM_combat_hunting._p533_goal(m.a, ep[0], ep[1], secs=90)
        # P960 重开：离入口 >400 码且正在战斗的人先打完眼前的怪（不是封锁，战斗结束立刻冲）
        if d > 400 and (st.get("combat") or st.get("attacker_details")):
            _INF.log_every(m.a, "p960far_fight", 20, f"[P960] 离入口 {round(d)} 码且在战斗，先打完眼前的怪再冲")
            return False
        if d > P960_ENTER_R:
            _t0 = time.time()
            _d0 = d
            _how, _ret = "nav", None
            # P960 重开：goto 的 timeout 是每段时限不是总时限（单次调用 40–50 秒），改成自己按墙钟限时的短步（本 tick ≤8 秒）
            _stall = getattr(m.a, "_p966_stall", 0)
            if _stall >= 2:      # P966 G：连续 2 个 tick 缩短 <20 码，不再 _walk，直接 move_to 入口（服务器寻路）
                try:
                    m.a.call("move_to", x=ep[0], y=ep[1], z=ep[2])
                    _how = "move_to"
                    _INF.log_every(m.a, "p966g", 10, f"[P966] {m.name} 冲入口原地不动（连续 {_stall} 个 tick 缩短 <20 码），改 move_to 入口；"
                              f"z={round(_lib.pos(m.a)[2], 1)} 攻击者 {len(st.get('attacker_details') or [])} "
                              f"_no_attack_until={round((getattr(m.a, '_no_attack_until', 0) or 0) - time.time())}s "
                              f"_following={getattr(m, '_following', None)} _p533 登记 {round(time.time() - (getattr(m.a, '_p784_an', None) or [0, 0, 0, 0, 0])[4])}s 前")
                    for _seg in range((P960_TICK_S - 2) // 2):      # P973：原来盲睡 6 秒，改 2 秒一段，每段按当前 status 复核掉血
                        time.sleep(2)
                        d = _lib.dist(_lib.pos(m.a), ep)
                        _p1012_selfsave(m)      # P1012
                        if d <= P960_ENTER_R or _DOM_movement_travel._p969_dash_bail(m, party, d):
                            if d > P960_ENTER_R:
                                return True
                            break
                    d = _lib.dist(_lib.pos(m.a), ep)
                except Exception:   # noqa: BLE001
                    pass
            try:
                while _stall < 2 and time.time() - _t0 < P960_TICK_S and d > P960_ENTER_R:
                    _here = tuple(_lib.pos(m.a))
                    _wp = None
                    try:
                        _path = _lib._nav.find_path(m.map, _here, (ep[0], ep[1], ep[2])) if _lib._nav else None
                    except Exception:   # noqa: BLE001
                        _path = None
                    if _path:
                        for _w in _path[1:]:
                            if _lib.dist(_here, _w) >= 30:
                                _wp = _w
                                break
                        if _wp is None:
                            _wp = _path[-1]
                    else:
                        _how = "walk"
                        _wp = (ep[0], ep[1], ep[2])
                    _wz = _wp[2] if len(_wp) > 2 else ep[2]
                    _wp = _p1012_clamp_wp(_here, (_wp[0], _wp[1], _wz))      # P1012：每段 ≤20 码
                    _ret = _p1012_seg(m, _wp)      # P1012：每段 ≤3 秒，只发一次 move_to（原 _walk 超时后还会再试 2 轮，一次 nav 12–31 秒）
                    d = _lib.dist(_lib.pos(m.a), ep)
                    _p1012_selfsave(m)      # P1012：≥3 只贴身且 hp<80% 就瞬发自保，不等 50%
                    if _DOM_movement_travel._p969_dash_bail(m, party, d):
                        return True
            except _lib.UnderAttack:
                _ret = "UnderAttack"
            d = _lib.dist(_lib.pos(m.a), ep)
            _last = getattr(m.a, "_p960_last", None)
            _rem = d      # P974：路径剩余长度（绕弧路线直线距离不缩短但路程在缩短），无 nav 路径时退回直线距离
            try:
                _pp = _lib._nav.find_path(m.map, tuple(_lib.pos(m.a)), (ep[0], ep[1], ep[2])) if _lib._nav else None
                if _pp and len(_pp) > 1:
                    _rem = sum(_lib.dist(_pp[_i], _pp[_i + 1]) for _i in range(len(_pp) - 1))
            except Exception:   # noqa: BLE001
                pass
            _lastrem = (_last[2] if _last and len(_last) > 2 else (_last[1] if _last else None))
            m.a._p960_last = (time.time(), d, _rem)
            try:      # P966 G：进度看门（上个 tick 在 40 秒内才算连续）；P974：改按路径剩余长度判断
                if _last and time.time() - _last[0] < 40 and _lastrem is not None and _lastrem - _rem < 20:
                    if _last[1] - d < 5:      # P974：位置几乎没动，记一行诊断（五人同时停在离入口 208 码，原因未证实）
                        _INF.log_every(m.a, "p974", 10, f"[P974] {m.name} here={[round(x) for x in _lib.pos(m.a)[:2]]} 距入口 {round(d)} 码 "
                                  f"路程剩 {round(_rem)} 码 走法 {_how} 返回 {str(_ret)[:20]} 攻击者 {len(st.get('attacker_details') or [])}，下个 tick 起 move_to 入口")
                    m.a._p966_stall = getattr(m.a, "_p966_stall", 0) + 1
                else:
                    m.a._p966_stall = 0
            except Exception:   # noqa: BLE001
                pass
            _INF.log_every(m.a, "p960trk", 2, f"[P960轨迹] {m.name} 距入口 {round(d)} 码（上个 tick {round(_last[1]) if _last else round(_d0)} 码，"
                      f"用时 {round(time.time() - _t0, 1)} 秒）hp {(st.get('hp_pct') if st.get('hp_pct') is not None else '?')}% "
                      f"攻击者 {len(st.get('attacker_details') or [])} 走法 {_how} 返回 {str(_ret)[:20]} "
                      f"位置 {[round(x) for x in _lib.pos(m.a)[:2]]} 路程剩 {round(_rem)} 码（上个 tick {round(_lastrem) if _lastrem is not None else '?'}）")      # P974：补位置和路程剩余，直线距离在绕弧路线上不变不等于原地不动
        if d <= P960_ENTER_R + 10:
            import dungeon as _dg_in
            if time.time() - (getattr(m.a, "_enter_t", 0) or 0) < 10:      # P966 A：队长线程刚替我调过 enter_one，别重复调
                return True
            r_ = _dg_in.enter_one(m.a)
            _INF.log_every(m.a, "p960enter", 10, f"[P960] 冲入口 enter_dungeon：{str(r_)[:80]}")
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p960err", 300, f"[P960] 冲入口出错：{repr(ex)[:100]}")
        return False


def _p948_scope(m, party):
    try:
        if _DOM_questing_quests._p960_dash_ep(party):      # P948 / P960：冲入口模式有效时不固守（固守把队长留在营里、其余人被撤退令拉回）
            return False
        return m.map == 0 and party is not None and _DOM_common_helpers._min_lvl(party) < 27 and _lib.dist(m.pos, P948_ENT) <= P948_RING
    except Exception:   # noqa: BLE001
        return False


def _p948_note_trail(party):
    """P948：每个 leader_tick 记全队活人的位置轨迹（每 4 秒一点，留 240 秒），供「来路点」用。"""
    try:
        now = time.time()
        for x in party.members:
            p = x.st.get("pos")
            if not p or not _DOM_survival_death_retreat._alive(x) or x.map != 0:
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
        for e in _DOM_combat_hunting._seen_ents(m):
            if e.get("alive", True) and e.get("reaction") == "hostile" and e.get("pos"):
                pts.append((e["pos"][0], e["pos"][1]))
    except Exception:   # noqa: BLE001
        pass
    return pts


def _p948_trail_pt(m, party):
    """P948：来路点。全队 60–180 秒前走过的位置里，离队长 40–120 码、离最近怪 >30 码、路程合格的，取离自己最近的。没有返回 None。"""
    try:
        now = time.time()
        L = party.leader.pos
        mobs = _p948_mob_pts(m, party)
        c = []
        for tr in list(_B._P948_TR.values()):
            for (t, x, y, z) in tr:
                if not (P948_TRAIL_AGE[0] <= now - t <= P948_TRAIL_AGE[1]):
                    continue
                if not (P948_TRAIL_LD[0] <= _lib.dist((x, y), L) <= P948_TRAIL_LD[1]):
                    continue
                if mobs and min(_lib.dist((x, y), q) for q in mobs) <= P948_TRAIL_MOB:
                    continue
                c.append((_lib.dist((x, y), m.pos), x, y, z))
        c.sort()
        for _d, x, y, z in c[:8]:
            if _DOM_movement_travel._p948_path_ok(m, (x, y)):
                return (x, y, z)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p948trerr", 300, f"[P948] 选来路点出错：{repr(ex)[:80]}")
    return None


def _p948_tank(party):
    """P948：坦克 = 活着的圣骑士 / 战士里血 >50% 且等级最高的；没有就取队长。"""
    c = [x for x in party.members if _DOM_survival_death_retreat._alive(x) and x.cls in ("paladin", "warrior") and (x.st.get("hp_pct") or 100) > 50]
    if c:
        return max(c, key=lambda x: (x.level or 0, x is party.leader))
    return party.leader


def _p948_has_escape(x):
    try:
        sp = _B.ESCAPE_SPELLS.get(x.cls) or {}
        cd = x.__dict__.get("_cd", {})
        return any(x.spell(n) and cd.get(n, 0) <= time.time() for k in ("self", "near") for n in sp.get(k, []))
    except Exception:   # noqa: BLE001
        return False


def _p948_lethal(party, atts):
    """稀有 / 比队伍最低高 STRONG_FLEE_GAP 级的怪：不是围攻问题，留给原来的 P190 全队撤。"""
    mn = _DOM_common_helpers._min_lvl(party)
    return any(_B._rare_mob(a.get("name") or "") or (a.get("level") and mn and a.get("level") >= mn + _B.STRONG_FLEE_GAP) for a in atts)


def _p948_exit(party):
    """P948：固守的出口。返回原因或 None。"""
    try:
        healers = [x for x in party.members if x.cls == "priest"]
        if healers and not any(_DOM_survival_death_retreat._alive(h) for h in healers):
            return "治疗阵亡"
        tank = _p948_tank(party)
        if tank and _DOM_survival_death_retreat._alive(tank) and (tank.st.get("hp_pct") or 100) < P948_EXIT_TANK_HP and not _p948_has_escape(tank):
            return f"坦克 {tank.name} 血 {tank.st.get('hp_pct')}% <{P948_EXIT_TANK_HP}% 且没有脱离技能"
        n = 0
        ids = set()
        for x in party.members:
            for a in (x.st.get("attacker_details") or []):
                if (a.get("distance") or 99) <= 45 and a.get("id"):
                    ids.add(a["id"])
        if len(ids) >= P948_EXIT_MOBS:
            return f"45 码内同时 {len(ids)} 只怪"
    except Exception:   # noqa: BLE001
        pass
    return None


def _p948_start_hold(m, party, why):
    """P948：发「收缩令」：清掉全队撤退令 / 免打断期，允许还手；P948_HOLD_CAP_S 秒内就地固守。"""
    now = time.time()
    h = getattr(party, "_p948_hold", None)
    if not h or h["until"] < now:
        party._p948_hold = {"t0": now, "until": now + _B.P948_HOLD_CAP_S}
        _INF.log_every(m.a, "p948hold", 30, f"[P948] {why}：就地收缩固守（全队往坦克 {P948_STAY_R} 码内靠拢，打到怪死光；最长 {_B.P948_HOLD_CAP_S} 秒），不撤")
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
        if _DOM_questing_quests._p965_dash(m, party, f"{why}（撤退入口）"):      # P965：撤退前先看能不能直接冲入口进本，不另选撤退点
            return True
        atts = [a for x in party.members for a in (x.st.get("attacker_details") or []) if (a.get("distance") or 99) <= 40]
        if _p948_lethal(party, atts):
            return False
        h = getattr(party, "_p948_hold", None)
        active = bool(h and h["until"] > time.time())
        if active and not atts:        # 怪死光 = 固守结束
            party._p948_hold = None
            active = False
        ex = _p948_exit(party)
        if ex:
            _INF.log_every(m.a, "p948exit", 30, f"[P948] 固守出口：{ex}，改撤（只撤来路点 / ≤{_CONST.P948_RUN_MAX} 码合格点）")
            party._p948_hold = None
            return False
        if active:
            return True
        n = _p942_team_siege(party)[0]
        if n >= _B.P948_TRIGGER_N:
            _p948_start_hold(m, party, f"{why}，全队合计 {n} 只怪围攻，没有出口条件")
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p948gerr", 300, f"[P948] 判断出错：{repr(ex)[:80]}")
    return False


def _p948_siege(m, party, near_att):
    """P948：common_tick 战斗分支入口。范围内固守中（或全队 / 自己被 ≥3 只怪围且非稀有 / 高级怪）：
    坦克原地接怪；其他人离坦克 >25 码就往坦克靠拢（法师被近身先冰霜新星再往坦克方向后撤）；已靠拢则返回 "fight"（交给还手，不撤）。
    返回 None（不适用）/ True（本 tick 用掉）/ "fight"。"""
    try:
        if party is None or not _DOM_survival_death_retreat._alive(m) or not _p948_scope(m, party):
            return None
        h = getattr(party, "_p948_hold", None)
        active = bool(h and h["until"] > time.time())
        mine = [a for a in near_att if (a.get("distance") or 99) <= 40]
        if (len(mine) >= 2 or _p942_team_siege(party)[0] >= _B.P948_TRIGGER_N) and _DOM_questing_quests._p965_dash(m, party, "营内被围"):
            return True       # P965：冲入口模式已写入，下个 tick 起 _p960_dash_tick 接管
        if _p948_lethal(party, mine):
            return None
        if not active:
            if _p942_team_siege(party)[0] < _B.P948_TRIGGER_N and len(mine) < _B.P948_TRIGGER_N:
                return None
            ex = _p948_exit(party)
            if ex:
                return None
            _p948_start_hold(m, party, "被围攻")
        else:
            ex = _p948_exit(party)
            if ex:
                _INF.log_every(m.a, "p948exit", 30, f"[P948] 固守出口：{ex}，改撤来路点")
                party._p948_hold = None
                mob = next((a["pos"] for a in mine if a.get("pos")), m.pos)
                _DOM_common_helpers._retreat_from(m, party, mob, f"P948 固守出口：{ex}", d=100)
                return True
        m.a._no_attack_until = 0           # P948：收缩令期间不禁止还击（P199 / P657 / P904）
        m.a._retreat_goal = None
        tank = _p948_tank(party)
        if tank is None or tank is m or not tank.pos:
            return "fight"
        dt = _lib.dist(m.pos, tank.pos)
        if not _DOM_survival_death_retreat._alive(tank) or tank.map != m.map or dt > P965_SHRINK_MAX:
            # P965：22:41:44–22:42:17 收缩目标是已死 / 548 码外的队长，从营里直线走过去穿 Riverpaw 圈死人。
            # 坦克死了 / 在别图 / 离我 >150 码时不收缩，就地还手（不改撤退令，其余逻辑照旧）
            _INF.log_every(m.a, "p965shrink", 30, f"[P965] 坦克 {tank.name} {'已死' if not _DOM_survival_death_retreat._alive(tank) else ('在别图' if tank.map != m.map else '离我 %d 码' % round(dt))}，"
                                             f"不往他收缩（>{P965_SHRINK_MAX} 码不走），就地还手")
            return "fight"
        close = [a for a in mine if (a.get("distance") or 99) <= 10]
        if m.cls == "mage" and close:
            if T.try_cast(m, ["Frost Nova"]):
                _INF.log_every(m.a, "p948nova", 10, "[P948] 法师被近身：冰霜新星后往坦克方向后撤 15 码")
                dx, dy = tank.pos[0] - m.pos[0], tank.pos[1] - m.pos[1]
                nn = max(1.0, (dx * dx + dy * dy) ** 0.5)
                k = min(15.0, nn) / nn
                m.a.call("move_to", x=m.pos[0] + dx * k, y=m.pos[1] + dy * k, z=m.pos[2])
                time.sleep(1.5)
                return True
        if dt > P948_STAY_R:
            if getattr(m, "_following", False):
                m.a.call("stop_follow")
                m._following = False
            _INF.log_every(m.a, "p948join", 10, f"[P948] 收缩：离坦克 {tank.name} {round(dt)} 码，往他靠拢（≤{P948_STAY_R} 码）再还手")
            m.a.call("move_to", x=tank.pos[0], y=tank.pos[1], z=tank.pos[2])
            time.sleep(1.5)
            return True
        return "fight"
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p948err", 300, f"[P948] 固守出错：{repr(ex)[:100]}")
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
            if (xs.get("hp_pct") or 100) >= EMERG_MATE_HP or not _DOM_combat_hunting._emerg_attackers(xs):
                continue
            xp = xs.get("pos") or {}
            if fp.get("x") is None or xp.get("x") is None or _lib.dist((fp["x"], fp["y"]), (xp["x"], xp["y"])) <= EMERG_MATE_R:
                return x.name
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(f.a, "p717_err", 300, f"[P717] 查队友受攻击出错：{repr(ex)[:100]}")
    return None


P1005_FAR_D = 300       # P1005：队伍有人离队长这么远（码）时等人顺手打不开怪
P1005_DEATH_R = 60      # P1005：目标这么近内 30 分钟死亡 ≥P1005_DEATH_N 人次不开
P1005_DEATH_N = 2
P1005_SPAWN_R = 40      # P1005：目标这么近内有比全队最低等级高 ≥3 级的刷新点 / 登记的稀有出没点不开


def _p1005_hunt_block(m, party, e):
    """P1005：等人顺手打（P558）开怪前的四条硬拦，返回原因文字 / None（可以打）。全是临时条件：30 分钟死亡记录过期、
    freeze_zones.json 到期、落单者回到 300 码内、队伍最低等级升上去，都会自动解除；不涉及进副本。出错返回 None（不拦）。
    shortcut: 高级刷新点只查 creature.id 直接对应的刷新点（_overcap_near，不含 creature_spawn_entry 里 id=0 的）；再加目标本身 ≥最低等级+3。"""
    try:
        ep = e.get("pos") or []
        if len(ep) < 2:
            return None
        ldr = party.leader
        lp = ldr.st.get("pos") if ldr is not None else None
        lpos = (lp["x"], lp["y"]) if lp else tuple(m.pos[:2])
        alive = [x for x in party.members if (x.st.get("life") or {}).get("state", "alive") == "alive" and x.st.get("pos")]
        for x in alive:
            if x.map == m.map and _lib.dist(lpos, (x.st["pos"]["x"], x.st["pos"]["y"])) > P1005_FAR_D:
                return f"{x.name} 离队长 {round(_lib.dist(lpos, (x.st['pos']['x'], x.st['pos']['y'])))} 码 >{P1005_FAR_D}，队伍分散"
        n = _DOM_common_helpers._recent_deaths_near(ep[0], ep[1], 1800, P1005_DEATH_R)
        if n >= P1005_DEATH_N:
            return f"目标 {P1005_DEATH_R} 码内 30 分钟已死 {n} 人次"
        ml = min([x.level for x in party.members if x.level] or [0])
        if ml:
            hi = _DOM_combat_hunting._overcap_near(m.map, (ep[0], ep[1]), ml + 2, P1005_SPAWN_R)
            if hi or (e.get("level") or 0) >= ml + 3:
                return f"{P1005_SPAWN_R} 码内有比全队最低 {ml} 级高 ≥3 级的怪 / 刷新点（{(hi[0][0] + ' ' + str(hi[0][1])) if hi else str(e.get('name')) + ' ' + str(e.get('level'))}）"
        if _near_strong_spot(party, (ep[0], ep[1]), P1005_SPAWN_R):
            return f"目标 {P1005_SPAWN_R} 码内有登记的高级 / 稀有怪出没点"
        for (c, r) in _B._p664_freeze_zones():
            if _lib.dist((ep[0], ep[1]), c) <= r:
                return f"目标在冻结圈 {[round(c[0]), round(c[1])]} r{round(r)} 内"
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p1005err", 600, f"[P1005] 开怪检查出错：{repr(ex)[:100]}")
    return None


def _wait_group_hunt(m, party, any_mob=False):
    try:
        st = m.st or {}
        if _DOM_common_helpers.res_sick_left(m) > 0 or (st.get("hp_pct") or 100) < WAIT_HUNT_HP or st.get("combat"):
            return False
        pw = st.get("power") or {}
        if pw.get("type") == "mana" and (pw.get("pct") or 100) < 40:
            return False
        mates = [x for x in party.members if x is not m and (x.st.get("life") or {}).get("state", "alive") == "alive"
                 and x.st.get("pos") and _lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) <= 30 and _DOM_common_helpers.res_sick_left(x) <= 0]
        if len(mates) < WAIT_HUNT_MATES:
            return False
        cur = party.__dict__.get("_wait_hunt")
        if cur and cur[0] != m.name and time.time() - cur[1] < 20:
            return False                                   # 队友刚挑了一只，跟着协助（被动协助），不自己再开
        e, title = _DOM_combat_hunting._opp_target(m, party, any_mob=any_mob)
        if not e:
            return False
        _why1005 = _p1005_hunt_block(m, party, e)      # P1005：13:51 等落单者时顺手打 Dragonmaw 营，3 分钟死 6 人次
        if _why1005:
            _INF.log_every(m.a, f"p1005:{e['id']}", 60, f"[P1005] 等人顺手打不开 {e.get('name')}（{e.get('level')} 级，{round(e.get('distance') or 0)} 码外）：{_why1005}")
            party.__dict__.setdefault("_opp_tried", {})[e["id"]] = time.time() + _CONST.OPP_RETRY_S
            return False
        party._wait_hunt = (m.name, time.time())
        party.__dict__.setdefault("_opp_tried", {})[e["id"]] = time.time() + _CONST.OPP_RETRY_S
        _INF.log_every(m.a, f"waithunt:{e['id']}", 60,
                  f"[等人顺手打] 原地等队长，身边有 {len(mates)} 个队友；{round(e.get('distance') or 0)} 码外有 {e['name']}"
                  f"（{e.get('level')} 级，[{title}] 要的），在场的人打得过，先去打")
        m.fight(e["id"], timeout=60)
        m.loot_nearby(40)
        return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "waithunt_err", 600, f"[等人顺手打] 出错：{repr(ex)[:100]}")
        return False


def _p767_fetch_far(m, party, far):
    """P767：队长等人已满上限（[等人] 的 expired），最远落单者 >P767_FAR_D 码且追队飞行没有终点（互等 >5 分钟）：
    队长往他和自己的中点走（SOP regroup A.6「队长必须来接」）。返回 True=这一 tick 已处理。
    shortcut: 只走路回头，不飞（P382 飞行预算不放行）；落单者 >2200 码时只写日志，由 P729 hold 的炉石兜底。"""
    def _no_exit807(x):      # P807：落单者没有飞行 / 炉石出口（P782 / P799 在原地等队长来接）
        try:
            return not _DOM_common_helpers._p799_has_exit(x, party, tuple(m.pos[:2]), _lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])))
        except Exception:   # noqa: BLE001
            return False
    cand = [f for f in far if f.map == m.map and not _p686_xmap(m, f) and f.st.get("pos")
            and (_lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > _B.P767_FAR_D
                 or (_lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > _CONST.P807_FETCH_D and _no_exit807(f)))]   # P807：>600 码且没出口的也接
    if not cand:
        return False
    f = max(cand, key=lambda x: _lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])))
    fp = (f.st["pos"]["x"], f.st["pos"]["y"], f.st["pos"].get("z", m.pos[2]))
    if len(cand) >= 2:       # P807：≥2 人都在 >600 码外，一次往他们的重心走（不只接最远的 1 个）
        fp = (sum(x.st["pos"]["x"] for x in cand) / len(cand), sum(x.st["pos"]["y"] for x in cand) / len(cand),
              sum(x.st["pos"].get("z", m.pos[2]) for x in cand) / len(cand))
        _INF.log_every(m.a, "p807cent", 120, f"[P807] {'、'.join(x.name for x in cand)} 都在 >{_CONST.P807_FETCH_D} 码外且没有飞行 / 炉石出口，队长往他们的重心接（离我 {round(_lib.dist(m.pos, fp))} 码）")
    d = _lib.dist(m.pos, fp)
    if d > _B.P767_FETCH_MAX:
        _INF.log_every(m.a, "p767far", 300, f"[P767] {f.name} 离队长 {round(d)} 码 >{_B.P767_FETCH_MAX}，队长不回头接，等他炉石 / 飞行")
        return False
    mid = ((m.pos[0] + fp[0]) / 2, (m.pos[1] + fp[1]) / 2, (m.pos[2] + fp[2]) / 2)
    _bad = _DOM_common_helpers._line_high(m, party, m.pos, mid, above=_B.HIGH_ZONE_ABOVE) or _line_dense(m, party, m.pos, mid)
    if _bad:
        _INF.log_every(m.a, "p767bad", 300, f"[P767] 往 {f.name} 的中点路线不安全（{[round(v) for v in _bad[0][:2]]}，{_bad[1]}），队长不回头接")
        return False
    if _p711_fetch(m, party, f, fp, "P767 互等满回头接"):
        return True
    _INF.log_every(m.a, f"p767fetch:{f.name}", 60, f"[P767] 等人已满上限，{f.name} 离队长 {round(d)} 码且飞不了，队长改走回头往中点接"
                                              f"（中点离我 {round(_lib.dist(m.pos, mid))} 码），不再继续原行程")
    _DOM_movement_travel.hop_toward(m, mid)
    return True


def _p693_depart_expired(m, party, why):
    """P693：队长 P468 gather / P642 / [等人] 原来各算各的（120+300+…串联约 9.5 分钟）。共用一个起点：
    两次等人间隔 >120 秒视为新一次出发重新计；从起点累计满 P693_DEPART_MAX 秒返回 True（调用处不再等）。出错返回 False。"""
    try:
        now = time.time()
        st = party.__dict__.get("_p693_dep")
        if not st or now - st[1] > 120:
            st = party._p693_dep = [now, now]
        st[1] = now
        if now - st[0] >= _B.P693_DEPART_MAX:
            _INF.log_every(m.a, "p693dep", 120, f"[P693] 本次出发累计等人 {round(now - st[0])} 秒 ≥{_B.P693_DEPART_MAX}，不再等（{why}）")
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p693err", 600, f"[P693] 累计等人计时出错：{repr(ex)[:100]}")
    return False


def _p558_wait(m, party, why):
    """返回 "hunt"（这一 tick 已打了怪，调用处直接 return）/ "expired"（等满上限，别再等）/ None（继续等）。出错返回 None。"""
    try:
        now = time.time()
        st = party.__dict__.get("_p558")
        if not st or now - st[1] > 120:
            st = party._p558 = [now, now, now, 0]    # P558 重开：st[2] = 这一轮互等的最初起点，st[3] = 顺手打次数
        st[1] = now
        if now - st[2] >= P558_MUTUAL_TOTAL_MAX:     # P558 重开：顺手打只重置 st[0]，总时长到 900 秒一律 expired
            _INF.log_every(m.a, "p558exp", 120, f"[P558] 互等总时长 {round(now - st[2])} 秒（其中顺手打 {st[3]} 次）≥{P558_MUTUAL_TOTAL_MAX}，不再原地等，按 B5 换做法（{why}）")
            return "expired"
        if _wait_group_hunt(m, party, any_mob=True):
            st[0] = st[1] = time.time()          # 打了怪就是有进展，重新计时
            st[3] += 1
            _INF.log_every(m.a, "p558hunt", 60, f"[P558] 等人（{why}）时顺手打了身边的怪，互等计时重置（互等总时长 {round(time.time() - st[2])} 秒，顺手打 {st[3]} 次）")
            return "hunt"
        waited = now - st[0]
        if waited >= _B.P558_MUTUAL_MAX:
            _INF.log_every(m.a, "p558exp", 120, f"[P558] 等人（{why}）已互等 {round(waited)} 秒 ≥{_B.P558_MUTUAL_MAX}，不再原地等，按 B5 换做法")
            return "expired"
        return None
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p558err", 600, f"[P558] 互等计时出错：{repr(ex)[:100]}")
        return None


def _p964_heal_hold(m, party, here_margin, n_back):
    """P964：退不出警戒圈（8 个方向都不够）或 120 秒内已退让 ≥2 次仍在圈内：走到最近灵魂医者 P964_HEAL_R 码内留守，不追队。
    留守上限 P964_HEAL_HOLD_S 秒（m._p964_heal_t0 起算，间隔 >300 秒视为新一次），到了返回 False 放回原逻辑。做了事返回 True。"""
    h = _nearest_healer(m.map, m.pos[0], m.pos[1])
    if not h:
        _INF.log_every(m.a, "p964nh", 120, "[P964] 退不出警戒圈但本图没有灵魂医者，沿用旧的退 20 码")
        return False
    now = time.time()
    t0 = getattr(m, "_p964_heal_t0", 0)
    if not t0 or now - getattr(m, "_p964_heal_last", 0) > 300:
        t0 = m._p964_heal_t0 = now
    m._p964_heal_last = now
    if now - t0 > _B.P964_HEAL_HOLD_S:
        _INF.log_every(m.a, "p964exp", 120, f"[P964] 灵魂医者留守满 {_B.P964_HEAL_HOLD_S} 秒，放回原逻辑")
        return False
    d = _lib.dist(m.pos, (h["x"], h["y"]))
    if d > 600:
        _INF.log_every(m.a, "p964far", 120, f"[P964] 最近灵魂医者 {round(d)} 码 >600，太远不去，沿用旧的退 20 码")
        return False
    _INF.log_every(m.a, "p964heal", 30, f"[P964] 离怪警戒圈只有 {round(here_margin)} 码、退不出圈（120 秒内已退 {n_back} 次），"
                                   f"去灵魂医者 {[round(h['x']), round(h['y'])]}（{round(d)} 码）留守，不追队（已 {round(now - t0)} 秒）")
    if d > _B.P964_HEAL_R - 10:
        m.a._no_attack_until = time.time() + 10
        _B.goto(m.a, h["x"], h["y"], h.get("z", m.pos[2]), tol=_B.P964_HEAL_R - 15, timeout=30, max_legs=2)
    else:
        time.sleep(2)
    return True


def _p905_hold(party, pos, r):
    """P905：pos 离有效期内的怪群点 ≤r 码，返回说明文字，否则 ""。"""
    try:
        z = getattr(party, "_p905", None)
        if z and z["until"] > time.time() and pos and _lib.dist(pos, (z["x"], z["y"])) <= r:
            return f"怪群点 ({round(z['x'])},{round(z['y'])}) {z['n']} 只刚判打不过（{round((z['until'] - time.time()) / 60)} 分钟内）"
    except Exception:   # noqa: BLE001
        pass
    return ""


def _p969_no_follow(m, rt):
    """P969 B：复活虚弱期 / 刚复活的人不跟撤退令（留在灵魂医者处）；P967 入口撤退令下离撤退点 >300 码的人也不跟（跟了等于穿营冲入口）。
    撤退令只有 45 秒，没有永久封锁；出错返回 False（照旧跟）。"""
    try:
        _why = None
        if _DOM_common_helpers.res_sick_left(m) > 0 or getattr(m, "_post_res", False):
            _why = "复活虚弱"
        elif str(rt[4]).startswith("P967") and _lib.dist(m.pos, (rt[1], rt[2])) > 300:
            _why = f"离入口 {round(_lib.dist(m.pos, (rt[1], rt[2])))} 码 >300"
        if _why:
            _INF.log_every(m.a, "p969b", 30, f"[P969] {m.name} {_why}，不跟「{rt[4]}」撤退令")
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p969berr", 300, f"[P969] 跟撤判断出错：{repr(ex)[:80]}")
    return False


def _p925_help_leader(m, party):
    """P925：队员 _p925_call 写了 party._help_call（P925_CALL_S 秒内有效）：队长带全队往他的位置走（followers 跟着队长），
    任一队友进他 100 码内、60 秒到期、或队长自己在打架 / 阵亡就停。队长每次最多走 P925_CALL_S 秒，用 goto 放线程里，到时 _cancel。
    日志 [P925] 喊人结果：90 秒内有没有队友进 100 码，供复查。做了事返回 True。"""
    hc = getattr(party, "_help_call", None)
    if not hc or m is not party.leader or not _DOM_survival_death_retreat._alive(m) or m.map != 0:
        return False
    now = time.time()
    if now - hc["t"] > _B.P925_CALL_S:
        party._help_call = None
        _lib.log(m.a, f"[P925] 喊人结果：{hc['name']} 的喊人 {_B.P925_CALL_S} 秒到期，没有队友进他 100 码内")
        return False
    caller = next((x for x in party.members if x.name == hc["name"]), None)
    if caller is None or (caller.st.get("life") or {}).get("state", "alive") != "alive":
        party._help_call = None
        return False

    def _near():
        cp = caller.st.get("pos") or {"x": hc["pos"][0], "y": hc["pos"][1]}
        return [x.name for x in party.members if x is not caller and (x.st.get("life") or {}).get("state", "alive") == "alive"
                and x.st.get("pos") and _lib.dist((x.st["pos"]["x"], x.st["pos"]["y"]), (cp["x"], cp["y"])) <= _B.P925_CANCEL_R]
    # P925（P930）：原来队友进 100 码就取消，但此时他还要约 20 秒才到、落单者已被锁在原地打（05:48 25 秒死）。
    # 取消条件改成「队友进 P925_CANCEL_R 码」或「他的战斗结束」（喊后 5 秒起看）；进 100 码内只在日志里记一笔，继续走。
    try:
        if now - hc["t"] > 5 and not (caller.st or {}).get("combat"):
            _lib.log(m.a, f"[P925] 喊人结果：{hc['name']} 已脱离战斗，取消（{round(now - hc['t'])} 秒）")
            party._help_call = None
            return False
    except Exception:   # noqa: BLE001
        pass
    if _near():
        _lib.log(m.a, f"[P925] 喊人结果：{round(now - hc['t'])} 秒后 {_near()} 已进 {hc['name']} {_B.P925_CANCEL_R} 码内，取消")
        party._help_call = None
        return True
    _INF.log_every(m.a, "p925go", 30, f"[P925] 队长回应 {hc['name']} 的喊人：他 {round(_lib.dist(m.pos, hc['pos']))} 码外，全队往 "
                                 f"({round(hc['pos'][0])},{round(hc['pos'][1])}) 走")
    cp = caller.st.get("pos") or {"x": hc["pos"][0], "y": hc["pos"][1], "z": hc["pos"][2]}
    th = threading.Thread(target=lambda: _B.goto(m.a, cp["x"], cp["y"], cp.get("z", hc["pos"][2]), tol=40, timeout=_B.P925_CALL_S), daemon=True)
    th.start()
    while th.is_alive() and time.time() - hc["t"] < _B.P925_CALL_S:
        th.join(5)
        m.status()
        if _near():
            _lib.log(m.a, f"[P925] 喊人结果：{round(time.time() - hc['t'])} 秒后 {_near()} 已进 {hc['name']} {_B.P925_CANCEL_R} 码内，取消")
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
        now = time.time()
        d = party.__dict__.setdefault("_p944_hold", {})
        e = d.get(m.name)
        if not e or now - e[1] > 30:
            # P961：起点取队员自己 P774 的开始时间（同一次复活），队长不再比队员晚 6 分钟起算
            _h = getattr(m, "_p774_hold", None)
            _t0 = _h[0] if _h and _h[1] == getattr(m, "_healer_res_t", 0) and now - _h[0] < 900 else now
            e = d[m.name] = [_t0, now]
        e[1] = now
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p944noteerr", 600, f"[P944] 登记留守出错：{repr(ex)[:100]}")


def _p944_leader(m, party):
    """P944：虚弱期队员留守（P774 / P835）和队长杂事互等：队员等队长来接，队长的 5 分钟计时（P693）却只在进 [等人] 时才起算。
    队长每 tick：有队员留守且离队长 ≤P944_MAX_D 码、队长不在战斗 → ① 留守满 P944_HOLD_MIN 秒起 P693 起点拨到最早留守时刻，
    队长停下杂事（只做 idle_chores 原地小事）；② 留守满 P693_DEPART_MAX 秒，队长往留守者中点走（路线危险就不走，只记日志，原逻辑照旧）。
    解除：留守者进 P944_RELEASE_D 码 / 虚弱结束且自己追到 ≤300 码（不再登记）/ 队长进战斗 / 总时长 ≥P944_CAP_S。
    做了事返回 True（这一 tick 不再跑 leader_tick 原逻辑）。"""
    if m is not party.leader or not _DOM_survival_death_retreat._alive(m) or m.map != 0:
        return False
    hold = party.__dict__.get("_p944_hold")
    if not hold:
        return False
    now = time.time()
    st = m.st or {}
    lp = (m.pos[0], m.pos[1])
    rows = []        # (成员, 起点, 离队长码数)
    for x in party.members:
        e = hold.get(x.name)
        if x is m or not e or now - e[1] > 15 or not _DOM_survival_death_retreat._alive(x) or x.map != m.map or not x.st.get("pos"):
            continue
        dd = _lib.dist(lp, (x.st["pos"]["x"], x.st["pos"]["y"]))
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
        _INF.log_every(m.a, "p944cap", 300, f"[P944] 留守已 {round(waited)} 秒 ≥{_B.P944_CAP_S}，不再干预，交给原逻辑")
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
        _INF.log_every(m.a, "p944wait", 60, f"[P944] 队员虚弱期留守 {round(waited)} 秒（{'/'.join(r[0].name for r in rows)}，最近 {round(near)} 码），"
                                      f"队长暂缓杂事原地等，满 {_B.P693_DEPART_MAX} 秒去接")
        if _wait_spot_safe(m, party, f"P944 留守者 {'/'.join(r[0].name for r in rows)}", sick=_DOM_common_helpers.res_sick_left(m) > 0):   # P989：原地等前查脚下刷怪点
            return True
        idle_chores(m, party, force=True)
        time.sleep(2)
        return True
    # ② 满 P693_DEPART_MAX：往留守者重心走（只走路）
    cx = sum(r[0].st["pos"]["x"] for r in rows) / len(rows)
    cy = sum(r[0].st["pos"]["y"] for r in rows) / len(rows)
    cz = sum(r[0].st["pos"].get("z", m.pos[2]) for r in rows) / len(rows)
    mid = ((m.pos[0] + cx) / 2, (m.pos[1] + cy) / 2, (m.pos[2] + cz) / 2)
    try:      # P970 A：队长自己虚弱 / 目标虚弱快好了就不去接（P944_CAP_S 到期仍放手；虚弱结束自动解除）
        _sl970 = _DOM_common_helpers.res_sick_left(m)
        _tl970 = max((_DOM_common_helpers.res_sick_left(r[0]) for r in rows), default=0)
        if _sl970 > 0 or 0 < _tl970 < P970_SOON_S:
            _INF.log_every(m.a, "p970a", 60, f"[P970] 队长虚弱还剩 {round(_sl970)} 秒 / 留守者虚弱还剩 {round(_tl970)} 秒（<{P970_SOON_S}），不去接，原地等")
            if _wait_spot_safe(m, party, f"P944 留守者 {'/'.join(r[0].name for r in rows)}", sick=_sl970 > 0):   # P989：原地等前查脚下刷怪点
                return True
            idle_chores(m, party, force=True)
            time.sleep(2)
            return True
    except Exception as ex970:   # noqa: BLE001
        _INF.log_every(m.a, "p970aerr", 300, f"[P970] 接人前虚弱判断出错：{repr(ex970)[:80]}")
    _bad = _DOM_common_helpers._line_high(m, party, m.pos, mid, above=_B.HIGH_ZONE_ABOVE) or _line_dense(m, party, m.pos, mid)
    if not _bad:      # P970 A：中点 100 码内 ≥3 只刷新点怪（_spot_crowd 数 CROWD_R 圈，这里按 100 码查 DB 太重，用 30 码圈 ≥3 且 100 码内有死亡）
        try:
            if _spot_crowd(m, mid) >= 3 or (_spot_crowd(m, mid) >= 2 and _DOM_common_helpers._recent_deaths_near(mid[0], mid[1], _CONST.P970_WIN, _CONST.P970_R) >= 1):
                _bad = (mid, f"中点 {_B.CROWD_R} 码内怪 ≥3 只（或 ≥2 只且 60 分钟内有死亡）")
        except Exception:   # noqa: BLE001
            pass
    _INF.log_every(m.a, "p970mid", 120, f"[P970] [P944] 接人路线中点 {round(mid[0])},{round(mid[1])}")
    if _bad:
        # 降级：路线不安全就不去，只记日志，原逻辑照旧（P944_CAP_S 到期后也一定放手）
        _INF.log_every(m.a, "p944bad", 300, f"[P944] 往留守者中点路线不安全（{[round(v) for v in _bad[0][:2]]}，{_bad[1]}），队长不去接，交给原逻辑")
        return False
    f0 = min(rows, key=lambda r: r[2])[0]
    if _p711_fetch(m, party, f0, (cx, cy, cz), "P944 虚弱期留守回头接"):
        return True
    _INF.log_every(m.a, "p944go", 60, f"[P944] 队员虚弱期留守 {round(waited)} 秒，队长去接（{'/'.join(r[0].name for r in rows)}，最近 {round(near)} 码，"
                                f"中点离我 {round(_lib.dist(m.pos, mid))} 码）")
    _DOM_movement_travel.hop_toward(m, mid)
    return True


def _p948_stay_on(party):
    """P948：dungeon._clear_path 在入口营内「全队解除跟随」时登记 party._p948_stay（20 秒有效，每 tick 续）。"""
    try:
        return party is not None and getattr(party, "_p948_stay", 0) > time.time()
    except Exception:   # noqa: BLE001
        return False


def _p966_needy(party, m):
    """P966 / P1017：需要出本去接的队员。P1017 起只接「活着、不虚弱、不跑尸、原地卡在外面」的人（dungeon.p1017_stuck_outside）；
    死亡 / 灵魂 / 跑尸 / 复活虚弱的不接，他们复活后自己按 P1011 进本（16:38–16:41 为接他们 8 次进出，又被 P960 冲回去）。"""
    import dungeon as _dg1017
    _f = getattr(_dg1017, "p1017_stuck_outside", None)      # dungeon.py 不能热更新：重启前旧 dungeon 没有这个函数，按「没人要接」处理
    return _f(party, m) if _f else []


def _p966_leader(m, party):
    """P966 C：队长在副本里时 inside_hold 只从 follower_tick 调，队长线程没有（23:19–23:21 队长一个人留在 map 36 干等，
    外面 a2 单人冲 188 码死在入口北）。用户 2026-12-01 22:20 规则：外面有人死 / 跑尸 / 虚弱 → 队长出本，去队员那边接，凑齐再一起冲入口。
    1) 队长在副本里且有人要接 → dungeon.inside_hold(needy_only) 走出口触发点出本；2) 出本后在 P966_FETCH_CAP_S 内往要接的人走，
    靠近（≤40 码）或到点就放回原逻辑（dungeon.tick 照常进本，不推迟）。返回 True = 本 tick 用掉。"""
    if party is None or (m.st.get("life") or {}).get("state") not in (None, "alive"):
        return False
    now = time.time()
    if _p966_in_dungeon(m):
        if not _p966_needy(party, m):
            return False
        import dungeon as _dg966
        _may = getattr(_dg966, "_p1017_may_exit", None)      # 同上：旧 dungeon 没有就不拦
        _ok1017, _why1017 = _may(m, m.st, [x for x in (m.st.get("attacker_details") or []) if (x.get("distance") or 99) <= 40], now) if _may else (True, "")
        if not _ok1017:      # P1017：战斗中 / 刚进本 / 刚回 in combat 不出本，不更新「出本后去接人」计时，继续副本内战斗
            _INF.log_every(m.a, "p1017ldr", 20, f"[P1017] 队长不出本接人：{_why1017}")
            return False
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
    dd = _lib.dist(m.pos, (cx, cy))
    if dd <= 40:
        party._p966_fetch_t0 = 0      # 已汇合：放回原逻辑，dungeon.tick 凑齐后一起冲入口
        _INF.log_every(m.a, "p966met", 30, f"[P966] 队长已和 {'/'.join(x.name for x in needy)} 汇合（{round(dd)} 码），一起冲入口")
        return False
    _bad = _DOM_common_helpers._line_high(m, party, m.pos, (cx, cy, cz), above=_B.HIGH_ZONE_ABOVE) or _line_dense(m, party, m.pos, (cx, cy, cz))
    if _bad:
        _INF.log_every(m.a, "p966bad", 120, f"[P966] 往 {'/'.join(x.name for x in needy)} 的路线不安全（{_bad[1]}），不去接，交给原逻辑")
        return False
    _INF.log_every(m.a, "p966go", 30, f"[P966] 队长出本后去接 {'/'.join(x.name for x in needy)}（离我 {round(dd)} 码，已 {round(now - t0)} / {_B.P966_FETCH_CAP_S} 秒），凑齐再冲入口")
    _DOM_movement_travel.hop_toward(m, (cx, cy, cz))
    return True


def _lt_anchor_rest(m, party):  # leader_tick 第 3 段（语句 14–17），返回 True = 接管本 tick
    if not any(x.st.get("combat") for x in party.members) and _DOM_common_helpers.rescue_stranded_ghost(party):   # P219
        return True
    if party.anchor is None:
        party.anchor = m.pos
    if not any(x.st.get("combat") for x in party.members) and _p668_leader_out(m, party):   # P668 d)
        return True
    if party.resting - {m.name} and not low_level_mode(party):   # ≥10: wait for teammates eating/drinking
        time.sleep(2)
        return True
    return False


def _lt_assist(m, party):  # leader_tick 第 4 段（语句 18–20），返回 True = 接管本 tick
    # 队员在战斗：队长过去帮忙，绝不自己走开
    # P30：够不到的怪（BAD_TARGETS）不去帮，叫队员回队长身边；坐着（吃喝）先站起来再打
    # P964：队长自己复活虚弱（−75% 属性）且身上没怪时不「过去帮忙」（22:17:42 起走近放 Holy Light，22:18:44 死）；
    # 跳过整段帮忙，落到后面的「虚弱期原地等 / 回城办事」分支。期限＝虚弱结束；队长被打时 _p964_sick_idle 为 False，照旧
    _skip964 = _DOM_survival_death_retreat._p964_sick_idle(m)
    if _skip964:
        _INF.log_every(m.a, "p964help", 60, f"[P964] 队长复活虚弱还剩 {round(_DOM_common_helpers.res_sick_left(m))} 秒，身上没怪，队员战斗也不过去帮忙")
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
                    _lib.log(m.a, f"[帮忙] {f.name}（治疗，{f.st.get('hp_pct')}% 血）在打的怪够不到，队长走到他身边")
                    stand_up(m)
                    try:
                        _B.goto(m.a, fp0["x"], fp0["y"], fp0.get("z", m.pos[2]), tol=5, timeout=25, max_legs=3)
                    except Exception:   # noqa: BLE001
                        pass
                    m.status()
                    near = [a for a in att if a.get("pos") and _lib.dist(m.pos, a["pos"]) <= 30]
                    if near:
                        m.fight(min(near, key=lambda a: _lib.dist(m.pos, a["pos"]))["id"], timeout=30)
                        m.loot_nearby(40)
                    return True
                # P834：Wetlands 00:37:31 队员在低地被 3–5 只怪围、队长在悬崖上「够不到，不过去」，150 秒死 3 人。
                # 队员血 <60% 或围攻怪 ≥3 只、离队长 >50 码：队长走服务器寻路到队员 50 码内（≤40 秒，30 秒限频），到不了再照旧
                try:
                    if fp0 and (f.st.get("hp_pct", 100) < 60 or len(att) >= 3) and _lib.dist(m.pos, (fp0["x"], fp0["y"])) > 50 \
                            and time.time() - getattr(f, "_p834_t", 0) > 30:
                        f._p834_t = time.time()
                        _INF.log_every(m.a, f"p834:{f.name}", 20, f"[P834] {f.name}（血 {f.st.get('hp_pct')}%，{len(att)} 只怪在打，够不到）"
                                                           f"离队长 {round(_lib.dist(m.pos, (fp0['x'], fp0['y'])))} 码，队长走过去到 50 码内（≤40 秒）")
                        stand_up(m)
                        _B.goto(m.a, fp0["x"], fp0["y"], fp0.get("z", m.pos[2]), tol=45, timeout=40, max_legs=4)
                        m.status()
                        return True
                except Exception as ex834:   # noqa: BLE001
                    _INF.log_every(m.a, "p834err", 300, f"[P834] 队长走向被围队员出错：{repr(ex834)[:80]}")
                _INF.log_every(m.a, f"helpbad:{f.name}", 120,
                          f"{f.name} 在打的怪够不到，不过去帮忙，等它回到队长身边")
                continue
            a = min(ok, key=lambda a: a.get("distance") or 99)
            _ents = m.look(limit=60)
            strong = next((x for x in ok if _DOM_common_helpers._strong_mob(party, x, _ents)), None)
            if strong:
                # P121：攻击队员的怪是高 ≥5 级或稀有/精英，不过去帮忙，全队撤（被打的人 _retreat_to_leader 往队长这边退）
                sp = strong.get("pos")
                _DOM_common_helpers._note_strong_alert(party, sp, strong.get("name") or "")      # P178
                if sp:
                    # P176(c)：09:42 撤退点只离怪 45 码，高级怪追着打，撤 4 次（135–165 码外）仍有人死；撤远一点
                    # P178：10:08:36 / 10:08:54 撤到 90 码后 4 秒、17 秒仍有人死，撤到 ≥100 码
                    _DOM_common_helpers._retreat_from(m, party, (sp["x"], sp["y"]) if isinstance(sp, dict) else sp,
                                  f"{f.name} 在被 {strong.get('name')}（{strong.get('level') or '?'} 级/稀有或高级）打",
                                  d=100)
                else:
                    time.sleep(2)
                return True
            fp = f.st.get("pos")
            if _DOM_combat_hunting._no_healer(party) and fp:
                # P125 第 3 条：17:34:41 队长过去帮法师打 Tunnel Rat Scout，30 秒后两人死在密集区。
                # 没有治疗的队，被帮的队员在跳过的密集点旁（或那里本身很密）时不过去，叫他往队长这边退
                fq = (fp["x"], fp["y"], fp.get("z", 0))
                dense = _DOM_combat_hunting._near_dense(m, party, fq) if _lib.dist(m.pos, fq) > 25 else None
                if dense:
                    _INF.log_every(m.a, f"helpdense:{f.name}", 60,
                              f"[帮忙] {f.name} 在密集点旁（{dense}），没有治疗不过去，叫他往队长这边退")
                    _DOM_common_helpers._retreat_from(m, party, fq, f"{f.name} 在密集点旁战斗")
                    return True
            if a.get("pos") and _lib.dist(m.pos, a["pos"]) <= 200:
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
                                                          or _lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) <= 40)]
                        _have = sum(_power.member_power(x, _plv) for x in _side) * \
                            (_power.HEAL_MULT if _power._healer_ok(_side) else 1.0)
                        if _have < _need and fp:
                            _INF.log_every(m.a, f"helpweak:{f.name}", 20,
                                      f"[战力] {f.name} 被 {len(_mobs)} 只怪打（战力 {_need:.1f}），队长身边 + 他一共 {_have:.1f}，"
                                      f"打不过，不整队冲进去，全队撤、叫他往队长这边退")
                            _DOM_common_helpers._retreat_from(m, party, (fp["x"], fp["y"]), f"{f.name} 那边怪太多（战力 {_need:.1f} > {_have:.1f}）")
                            return True
                except Exception as ex:   # noqa: BLE001
                    _INF.log_every(m.a, "helpweak_err", 600, f"[战力] 帮忙前评估出错：{repr(ex)[:80]}")
                # P377：22:11:22 队长喊撤（战力 4.1 > 3.7），22:11:50 就「过去帮忙」回到同一群 Murloc，22:12:03 队长死。
                # 撤退后 120 秒内不过去帮忙（被打的人自己往队长这边退，队长原地等），除非攻击者只剩 1 只
                # P965：22:40:45 队长在撤退令有效、牧师被围时冲进去救人（队长 22:41:19 死）。过去帮忙前先读 P600 同一套闸
                _g965 = _p965_help_gate(m, party, f, ok, _ents)
                if _g965:
                    _INF.log_every(m.a, f"p965help:{f.name}", 20, f"[P965] {f.name} 在战斗，但{_g965}，队长不过去帮忙，叫他往队长这边退")
                    if _DOM_questing_quests._p960_dash_ep(party):
                        time.sleep(1)
                    elif fp:
                        _DOM_common_helpers._retreat_from(m, party, (fp["x"], fp["y"]), f"P965 {f.name} {_g965}")
                    else:
                        time.sleep(2)
                    return True
                # P990：被打者 150 码内 60 分钟已死 ≥2 人次、围攻 ≥2 只、队长离他 >100 码：不走近（赶到时人已死，队长也进怪群），
                # 叫他往队长这边退。期限：每个被打者最多拦 P990_HOLD_S 秒（到点放回原逻辑）；死亡 60 分钟自然过期；被打者 ≤100 码照旧。
                try:
                    if fp and len(ok) >= 2 and _lib.dist(m.pos, (fp["x"], fp["y"])) > 100 \
                            and _DOM_common_helpers._recent_deaths_near(fp["x"], fp["y"], 3600, 150) >= 2:
                        _t990 = party.__dict__.setdefault("_p990_t0", {})
                        _n990 = time.time()
                        _s990 = _t990.setdefault(f.name, _n990)
                        if _n990 - _s990 > 90:
                            if _n990 - _s990 > 300:
                                _t990.pop(f.name, None)       # 拦满 90 秒放行，再过 210 秒才重新计时
                        else:
                            _INF.log_every(m.a, f"p990help:{f.name}", 20, f"[P990] {f.name} 150 码内 60 分钟已死 ≥2 人次，{len(ok)} 只怪在打，"
                                                                     f"离队长 {round(_lib.dist(m.pos, (fp['x'], fp['y'])))} 码 >100，队长不走近，叫他往队长这边退（≤90 秒）")
                            _DOM_common_helpers._retreat_from(m, party, (fp["x"], fp["y"]), f"P990 {f.name} 所在处 60 分钟已死 ≥2 人次")
                            return True
                    else:
                        party.__dict__.get("_p990_t0", {}).pop(f.name, None)
                except Exception as ex990:   # noqa: BLE001
                    _INF.log_every(m.a, "p990err", 300, f"[P990] 过去帮忙判断出错：{repr(ex990)[:80]}")
                _rl = getattr(party, "_retreat_last", None)
                # P599：04:31:42 刚撤退，Linyeshthree 被 2 只怪打，队长不回头，04:33–04:34 五人死。被围者血 <50% 且上面的战力评估
                # 已判「打得过」（走到这里说明没触发 helpweak 全队撤）时，P377 不适用，队长回头接（治疗随队长的 heal_party 照常加血）
                _p599 = False
                try:
                    _p599 = bool(_rl) and time.time() - _rl[0] < 120 and 2 <= len(ok) <= 3 \
                        and (f.st.get("hp_pct") or 100) < 50 \
                        and not (getattr(m.a, "_no_attack_until", 0) > time.time())
                    if _p599:
                        _INF.log_every(m.a, "p599", 20, f"[P599] {int(time.time() - _rl[0])} 秒前刚撤退，但 {f.name} 血 {f.st.get('hp_pct')}% "
                                                   f"被 {len(ok)} 只怪打、战力评估打得过，队长回头接")
                except Exception as ex:   # noqa: BLE001
                    _INF.log_every(m.a, "p599_err", 600, f"[P599] 判断出错：{repr(ex)[:80]}")
                if _rl and time.time() - _rl[0] < 120 and len(ok) >= 2 and not _p599:
                    _INF.log_every(m.a, "p377", 20, f"[P377] {int(time.time() - _rl[0])} 秒前刚撤退（{_rl[1]}），"
                                               f"{f.name} 被 {len(ok)} 只怪打，队长不回头帮忙，等他退过来")
                    time.sleep(2)
                    return True
                _INF.log_every(m.a, f"help:{a.get('id')}", 20, f"{f.name} 在战斗，队长过去帮忙：{a.get('name')}")
                stand_up(m)
                m.fight(a["id"], timeout=45)
                m.loot_nearby(40)
            else:
                time.sleep(2)
            return True
    return False


def _lt_meet(m, party):  # leader_tick 第 7 段（语句 24–27），返回 True = 接管本 tick
    # P94 第 1 条：队员在灵魂医者处复活、离队长 >300 码：队长带队往他那边走，在中点汇合，不原地等他一个人跑过来
    # P126 第 1 条：反过来也算——队长自己在灵魂医者处复活（17:37 圣骑在 Sentinel Hill），活着的队员在 900 码外，
    # 原来队长修完理就带着复活虚弱原地站着，牧师一个人追过来被 Harvest Watcher 打死。复活虚弱不影响走路，队长也去中点
    _ldr_res = time.time() - getattr(m, "_healer_res_t", 0) < 600
    meet = [f for f in party.followers if (_ldr_res or time.time() - getattr(f, "_healer_res_t", 0) < 600)
            and (f.st.get("life") or {}).get("state") == "alive" and f.st.get("pos")
            and f.map == m.map      # P963：不同地图的坐标不可比（22:14:52 离队长 10665 码汇合）
            and _lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) >
            (_B.MEET_DONE if getattr(party, "_meeting", None) == f.name else _B.MEET_DIST)]
    if not meet:
        party._meeting = None
        party._meet_hold = None
        party.__dict__["_meetno_since"] = {}
    if meet and not any(T._real_combat(x) for x in party.members):
        # P321：11:27–11:35 队长在灵魂医者处连续复活 7 次，每次都带着残血出发汇合，11:29:52 血 19%→3% 死于 Fleshripper。
        # 队长自己复活后血量 <50% 先原地恢复（最多等 120 秒，从复活算），再出发
        if _ldr_res and (m.st.get("hp_pct") or 100) < 50 and time.time() - getattr(m, "_healer_res_t", 0) < 120:
            _INF.log_every(m.a, "meethp", 30, f"[P321] 队长复活后血量 {m.st.get('hp_pct')}%，先原地恢复再去汇合")
            time.sleep(3)
            return True
        if _DOM_survival_death_retreat.escape_stranded(m, party, 1800):         # P140 第 2 条：队长困在卡点又在等人汇合：炉石脱困，别互等
            return True
        f = meet[0]
        party._meeting = f.name
        fp = (f.st["pos"]["x"], f.st["pos"]["y"], f.st["pos"]["z"])
        d = _lib.dist(m.pos, fp)
        mid = ((m.pos[0] + fp[0]) / 2, (m.pos[1] + fp[1]) / 2, (m.pos[2] + fp[2]) / 2)
        if d >= 800:
            # P119 第 2 条：16:44 法师在 Thelsamar 复活、离队长 1816 码，两人都开了 Gryth Thurden 和
            # Thorgrum Borrelson，却按中点汇合步行穿矿道。能飞就让他飞过来，飞不了再走中点
            if getattr(f, "_meet_fly_res", None) != getattr(f, "_healer_res_t", 0):   # 每次复活只强制一次
                f._meet_fly_res = getattr(f, "_healer_res_t", 0)
                f._straggler_fly_at = 0
            if _DOM_movement_travel.straggler_fly(m, party, f, fp, d, _CONST.STRAGGLER_STILL_S):
                return True
        # P964：队长自己在复活虚弱期（−75% 属性）时不带头走中点汇合：01:52 队长复活后「全队往中点汇合」（队员 7123 码外），
        # 一路「赶路时被攻击」三次，01:59:30 被 2 只 Murloc Coastrunner 打死。留在医者处等到虚弱结束（≤10 分钟自动解除），队员由 P958 飞行 / 自己归队；
        # 队员离得近（≤MEET_DIST）仍按原逻辑；出错只记日志不拦。
        try:
            _sl964 = _DOM_common_helpers.res_sick_left(m)
            if _sl964 > 0 and d > _B.MEET_DIST:
                _INF.log_every(m.a, "p964meet", 60, f"[P964] 队长复活虚弱还剩 {round(_sl964)} 秒，{f.name} 离队长 {round(d)} 码，"
                                               f"不带头走中点汇合，原地等虚弱结束")
                try:
                    _wait_spot_safe(m, party, f"P964 等虚弱结束（{f.name}）", sick=True)
                except Exception:   # noqa: BLE001
                    pass
                time.sleep(3)
                return True
        except Exception as ex964m:   # noqa: BLE001
            _INF.log_every(m.a, "p964meeterr", 300, f"[P964] 队长虚弱期汇合判断出错：{repr(ex964m)[:80]}")
        _INF.log_every(m.a, f"meet:{f.name}", 300, f"{m.name if _ldr_res else f.name} 在灵魂医者处复活，"   # P446：60→300 秒，16:02–16:08 单次复活刷了 5 行
                                              f"{f.name} 离队长 {round(d)} 码，全队往中点汇合")
        # P363：17:09–17:15 五人团灭后炉石回 Sentinel Hill，「全队往中点汇合」把队长、战士、牧师带进 (-10205,517) 的 20 级狼 / 蜘蛛区，
        # 17:14–17:15 三人又死（该带 16:00 以来 9 人次）。汇合路线（队长→中点）上有死亡点簇、或有比队伍最高等级高 ≥HIGH_ZONE_ABOVE 级的怪
        # 刷新点时，不管有没有治疗、对方是否复活虚弱，队长都不往中点走，留在原地等倒地的人自己复活 / 炉石；最多等 900 秒
        try:
            _bad363 = _line_dense(m, party, m.pos, mid) or _DOM_common_helpers._line_high(m, party, m.pos, mid, above=_B.HIGH_ZONE_ABOVE)
        except Exception:   # noqa: BLE001
            _bad363 = None
        if _bad363:
            _since363 = party.__dict__.setdefault("_meet363_since", {})
            _t363 = _since363.setdefault(f.name, time.time())
            # P411：09:20–09:37 队长 P363 原地等 877 秒，复活者（虚弱）等满 240 秒强追，09:26 / 09:28 两次死在路上。
            # 复活者离队长 >500 码时队长只等 300 秒（之后走下面的接人逻辑）；复活者在虚弱期多等到 330 秒，让队长先动身
            _cap363 = 300 if d > 500 else min(900, _B.P558_MUTUAL_MAX)   # P558：900 → 统一上限 600
            if time.time() - _t363 < _cap363:
                _r558 = _p558_wait(m, party, f"P363 等 {f.name}")      # P558：等的时候打身边打得过的怪
                if _r558 == "hunt":
                    return True
                if _r558 == "expired":
                    _since363[f.name] = time.time() - _cap363          # 不再等，走下面的接人逻辑
            if time.time() - _t363 < _cap363:
                # P641：22:20–22:29 队长在 (-8950,-2250) 圈边原地等 557 秒（上限已由 P693 缩到 300）；等的时候先查脚下，近处有怪就退开再等
                try:
                    if _wait_spot_safe(m, party, f"P363 等 {f.name}"):
                        _INF.log_every(m.a, f"p641safe:{f.name}", 60, f"[P641] P363 原地等 {f.name}，脚下 30 码内有怪，已退开再等")
                        return True
                except Exception as e:   # noqa: BLE001
                    _INF.log_every(m.a, "p641err", 300, f"[P641] 等待点检查出错：{e}")
                _INF.log_every(m.a, f"meet363:{f.name}", 60, f"[P363] 去中点汇合的路线不安全（{[round(v) for v in _bad363[0][:2]]}，"
                          f"{_bad363[1]}），队长不带活人往中点走，原地等 {f.name} 自己复活 / 炉石（已等 {round(time.time() - _t363)} 秒，最多 {_cap363}）")
                time.sleep(3)
                return True
        else:
            party.__dict__.setdefault("_meet363_since", {}).pop(f.name, None)
        # P154 第 2 条：01:33 / 01:37 战士 Linyeshtwo 在墓地复活、带着复活虚弱，被中点汇合拉着一个人走 526–736 码，
        # 满血 8–12 秒被怪秒了两次（有治疗，原来这段只对没有治疗的队生效）。复活虚弱 / 刚复活的人也走这段：
        # 路线经过密集点或死亡点就让他在墓地等，队长过去接
        if _DOM_combat_hunting._no_healer(party) or _DOM_common_helpers.res_sick_left(f) > 0 or getattr(f, "_post_res", False):
            # P126 第 3 条：18:13 法师按中点汇合一个人穿 Mountain Boar 片（80 码内 18 只），18:14 死。
            # 没治疗时查队员到中点的直线，经过密集点就让他原地等，队长自己走过去接
            # 第 40 轮：原来带 `not _ldr_res`，19:04 战士自己也在灵魂医者处复活后这条不再生效，
            # 法师 19:04–19:14 每次复活都去追队长，在 Wetlands (-3380,-2421) 连死 9 次。队长复活时也照样查
            hit = _line_dense(m, party, fp, mid)
            if hit:
                party._meet_hold = (f.name, time.time() + 300)
                # P132 第 3 条 / P126 第 3 条重开：19:00 战士去接人死在 Tunnel Rat 区、19:18 死在 Dun Algaz（19 级）。
                # 队长自己的路线也查密度和沿途怪的等级；对方在高级区也不去接，都让他原地等炉石
                bad = _line_dense(m, party, m.pos, fp) or _DOM_common_helpers._line_high(m, party, m.pos, fp) or \
                    next(((fp, f"{f.name} 在 {z}") for x, z in _DOM_survival_death_retreat.danger_members(party) if x is f), None)
                if bad:
                    # 用户 2026-11-21「小队正在经历团灭」：20:00 后 13 次死亡 8 次身边 40 码没有活着的队友，都是复活后
                    # 一个人在墓地等 240 秒、再单人穿怪群追队长又死。密集点阈值是按 2–3 人小队定的；
                    # 队长身边的人战力够（≥FETCH_POWER，约 3 个满血队员），整队直接过去接，不互等
                    try:
                        _plv = _power.party_level(party)
                        _near = [x for x in party.members if (x.st.get("life") or {}).get("state", "alive") == "alive"
                                 and x.st.get("pos") and _lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) <= 40]
                        _pw = sum(_power.member_power(x, _plv) for x in _near) * \
                            (_power.HEAL_MULT if _power._healer_ok(_near) else 1.0)
                    except Exception:   # noqa: BLE001
                        _pw = 0
                    if _pw >= _B.FETCH_POWER:
                        _INF.log_every(m.a, f"meetfetch:{f.name}", 60, f"[汇合] {f.name} 那边的路线有怪群（{bad[1]}），"
                                  f"但队长身边 {len(_near)} 人战力 {_pw:.1f}，整队过去接，不让他一个人走")
                        party._meet_hold = (f.name, time.time() + 300)
                        if _p711_fetch(m, party, f, fp, "整队过去接"):     # P711
                            return True
                        _DOM_movement_travel.hop_toward(m, fp)
                        return True
                    # P140 第 3 条：队长和队员互等（22:08–22:14 共 7 次都不动）：互等满 240 秒就不再拦，队长走过去接
                    _since = party.__dict__.setdefault("_meetno_since", {})
                    _t0 = _since.setdefault(f.name, time.time())
                    # P309：05:43–05:47 灵魂医者复活的圣骑士等满 240 秒队长就过去接，走进 Riverpaw 营地又死。互等上限提到 600 秒，
                    # 期间落单者可以炉石 / 飞行归队
                    if time.time() - _t0 < 600:
                        _INF.log_every(m.a, f"meetno:{f.name}", 60, f"[汇合] {f.name} 原地等，队长过去接的路线也不安全"
                                  f"（{[round(v) for v in bad[0][:2]]}，{bad[1]}），都不动，等他炉石 / 复活虚弱结束"
                                  f"（互等 {round(time.time() - _t0)} 秒，满 600 秒队长照样过去接）")
                        time.sleep(3)
                        return True
                    # P243：互等满 240 秒队长也过去接之前，先按怪等级拦：接人路线上有比队伍最高等级高 4 级以上的怪时，
                    # 队长不去（20:00 前后三次互等 1910–2269 秒后队长去接，路线上 3–5 只 23 级 Skeletal Horror，队长随后死亡），
                    # 继续等落单者炉石 / 复活虚弱结束，最多再等到 900 秒
                    try:
                        _hi = _DOM_common_helpers._line_high(m, party, m.pos, fp, above=_B.HIGH_ZONE_ABOVE)
                    except Exception:   # noqa: BLE001
                        _hi = None
                    if _hi and time.time() - _t0 < _B.P558_MUTUAL_MAX:     # P558：900 → 统一上限 600
                        _INF.log_every(m.a, f"meetnohi:{f.name}", 60, f"[汇合] 与 {f.name} 互等 {round(time.time() - _t0)} 秒，"
                                  f"接人路线 {[round(v) for v in _hi[0][:2]]} 附近{_hi[1]}，队长不去，继续等他炉石（最多 {_B.P558_MUTUAL_MAX} 秒）")
                        if _p558_wait(m, party, f"汇合 {f.name}") == "hunt":     # P558：等的时候打身边的怪
                            return True
                        time.sleep(3)
                        return True
                    _INF.log_every(m.a, f"meetgo:{f.name}", 60, f"[汇合] 与 {f.name} 互等 {round(time.time() - _t0)} 秒，"
                              f"路线虽不安全（{bad[1]}）队长也过去接，不再互等")
                    if _p711_fetch(m, party, f, fp, "互等满过去接"):     # P711
                        return True
                else:
                    party.__dict__.setdefault("_meetno_since", {}).pop(f.name, None)
                    _INF.log_every(m.a, f"meethold:{f.name}", 60, f"[汇合] {f.name} 到中点要经过密集点"
                              f"（{[round(v) for v in hit[0][:2]]}，{hit[1]}），让他原地等，队长过去接")
                    _DOM_movement_travel.hop_toward(m, fp)
                    return True
                _DOM_movement_travel.hop_toward(m, fp)
                return True
        party._meet_hold = None
        _DOM_movement_travel.hop_toward(m, mid if _lib.dist(m.pos, mid) > 40 else fp)
        return True
    return False


def _lt_far(m, party):  # leader_tick 第 9 段（语句 35–40），返回 True = 接管本 tick
    far = [f for f in party.followers if f.st.get("pos") and f.st.get("life", {}).get("state") == "alive"
           and (f.map == m.map or _p686_xmap(m, f) or not _p1011_xmap_note(m, f, "[等人]"))     # P1011：别的地图（副本内外）的人坐标不可比，不算掉队（地铁 369 仍按 P686 等）
           and _lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 40
           and not (_DOM_common_helpers.res_sick_left(f) > 0 and _lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) < 120)]   # 虚弱的人在外围看，不算掉队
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
               and _lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 40]
    if far:
        # 用户 2026-11-21：掉队的人在 FAR_GO_R 码内（还在跟过来），附近这群怪在场的人打得过，就不原地等，直接开打
        try:
            _gw = None
            if all(_lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) <= _B.FAR_GO_R for f in far) and not _DOM_survival_death_retreat._p795_in_danger(m, far):   # P795：掉队者正被打 / 血低时不判「不等」
                _gw = _DOM_combat_hunting._power_go_without(m, party)
            if _gw:
                _INF.log_every(m.a, "farwait_go", 30, "[战力] 有队员掉队（"
                          + "、".join(f"{f.name} {round(_lib.dist(m.pos, (f.st['pos']['x'], f.st['pos']['y'])))} 码" for f in far)
                          + f"），在场的人打得过，不等：{_gw}")
                party.far_since = None
                far = []
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(m.a, "farwait_go_err", 600, f"[战力] 出错：{repr(ex)[:80]}")
    if far and all(_lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) <= _B.FAR_NOWAIT_R for f in far) and not _DOM_survival_death_retreat._p795_in_danger(m, far):   # P795：同上，掉队者有危险时不走 g40 的「不等」
        # g40（用户 2026-11-25「把 g40 写进代码：掉队 100 码内不干等」）：21:10–22:03 队长 15 次原地等 43–94 码外的队员。
        # 掉队的人都在 FAR_NOWAIT_R 码内（在跟过来）就不原地等，照常找附近的怪打；长途出发前的聚齐另有规则
        _INF.log_every(m.a, "farwait_g40", 60, "[g40] 队员掉队但都在 100 码内（"
                  + "、".join(f"{f.name} {round(_lib.dist(m.pos, (f.st['pos']['x'], f.st['pos']['y'])))} 码" for f in far)
                  + "），不原地等，接着打附近的怪")
        party.far_since = None
        far = []
    try:     # P789：同一卡点卡住（P788 分支标记）的队员不等，队长带其余人继续走
        _s789w = _DOM_movement_travel._p789_stuck_names(party)
        if far and _s789w & {f.name for f in far}:
            _INF.log_every(m.a, "p789wait", 300, f"[P789] 不等卡住的 {'/'.join(sorted(_s789w & {f.name for f in far}))}（同一卡点 ≥2 次），带其余人继续")
            far = [f for f in far if f.name not in _s789w]
    except Exception as ex789:   # noqa: BLE001
        _INF.log_every(m.a, "p789werr", 300, f"[P789] 等人过滤出错：{repr(ex789)[:80]}")
    if far:
        # P686：队员在地铁地图 369 里（或队长在 369）坐标不同图，距离是假值（8643 码），日志写 map 不同、等待估计不用它
        _INF.log_every(m.a, "farwait", 60, "[等人] 队员掉队，原地等："
                  + "、".join((f"{f.name} 原因=map 不同（map={f.map}）" if _p686_xmap(m, f)
                              else f"{f.name} {round(_lib.dist(m.pos, (f.st['pos']['x'], f.st['pos']['y'])))} 码") for f in far))
        # 用户 2026-11-24：估计要等 ≥10 秒（最远的人 / 跑步速度）就开闲时窗口，在场的人原地做杂事
        _est = max([_lib.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) for f in far if not _p686_xmap(m, f)] or [300]) / _B.RUN_SPEED
        try:      # P989：队长原地等掉队的人之前查脚下刷怪点 / 怪群（只在主世界）；不改等多久
            if m.map in (0, 1) and _wait_spot_safe(m, party, "掉队队员", sick=_DOM_common_helpers.res_sick_left(m) > 0):
                return True
        except Exception as ex989:   # noqa: BLE001
            _INF.log_every(m.a, "p989errfar", 300, f"[P989] 队长等人等待点检查出错：{repr(ex989)[:80]}")
        # P558：队长原地等也走统一互等计时：身边打得过的怪都打；等满 600 秒不再等（下面 far_since 往前拨，走 B5 的炉石 / 继续行动）
        _r558 = _p558_wait(m, party, "队员掉队")
        if _r558 == "hunt":
            return True
        if _r558 is None and _p693_depart_expired(m, party, "[等人] 队员掉队"):
            _r558 = "expired"        # P693：和 P468 / P642 共用累计，满 330 秒不再等
        if _r558 == "expired" and time.time() - (getattr(party, "far_since", None) or time.time()) < 901:
            party.far_since = time.time() - 901
        if _r558 == "expired":      # P767：等满上限后落单者仍 >1500 码且飞不了：队长回头往中点接，不再带着「照常行动」走远
            try:
                if _p767_fetch_far(m, party, far):
                    return True
            except Exception as ex767:   # noqa: BLE001
                _INF.log_every(m.a, "p767fetcherr", 300, f"[P767] 队长回头接人出错：{repr(ex767)[:100]}")
        try:     # P959：>300 码且卡住的落单者，队长原地等满 60 秒后走过去（不等 P558 / P693 的 330–600 秒）
            if _DOM_movement_travel._p959_fetch_stuck(m, party, far):
                return True
        except Exception as ex959:   # noqa: BLE001
            _INF.log_every(m.a, "p959err", 300, f"[P959] 队长接卡住队员出错：{repr(ex959)[:100]}")
        idle_window(party, _est, "等掉队的队员")
        idle_chores(m, party)
        # 队员掉队：最多等 25 秒，之后队长继续行动，不能永远原地等
        party.far_since = getattr(party, "far_since", None) or time.time()
        very_far = True                           # anyone > 40 yd: wait up to 3 min for them
        if time.time() - party.far_since < (180 if very_far else 25):   # 队员落后太多：队长停下来等
            time.sleep(2)
            return True
        if not T.healer_ok(party):
            # P108：没治疗的队（B）等满 3 分钟后原来队长一个人继续走、继续开怪。14:41 法师卡在铁炉堡，
            # 战士单独在 1430 码外的 Loch Modan 被两只穴居人打死。没治疗时队长掉头往掉队的人那边走，在中点汇合
            f = max(far, key=lambda x: _lib.dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])))
            fp = (f.st["pos"]["x"], f.st["pos"]["y"], f.st["pos"].get("z", m.pos[2]))
            mid = ((m.pos[0] + fp[0]) / 2, (m.pos[1] + fp[1]) / 2, (m.pos[2] + fp[2]) / 2)
            if _DOM_movement_travel.straggler_hearth(m, party, f, fp):    # P109 第 3 条：卡在已知卡点的远队员自己炉石，不去接
                return True
            if _lib.dist(m.pos, fp) > _CONST.STRAGGLER_HEARTH_D and party.home and _lib.dist(m.pos, party.home) < 200 and _r558 != "expired":   # P558：等满 600 秒不再在据点干等
                # P109 第 3 条：15:01 法师炉石被打断后，战士又独自往 1650 码外走，15:04 被 Tunnel Rat 围攻打死。
                # 队长在据点（炉石点 200 码内）、掉队的人 >1000 码：队长在镇里等他追过来 / 炉石回来，不出镇去接
                _INF.log_every(m.a, f"regroup_home:{f.name}", 120, f"没有治疗，{f.name} 掉队 {round(_lib.dist(m.pos, fp))} 码，"
                          f"队长在据点等他回来，不单独出镇")
                # P113 第 4 条：等满 10 分钟写一次原因，方便下属按 party_B g16 上报
                hw = getattr(party, "home_wait_since", None)
                if not hw or hw < (party.far_since or 0):   # 上一次掉队留下的旧值：重新计时
                    party.home_wait_since = hw = time.time()
                waited = time.time() - hw
                if waited >= 600:
                    sa = getattr(f, "_solo_hearth_at", 0)
                    cd = _CONST.HEARTH_CD if getattr(f, "_solo_hearth_ok", False) else _B.STRAGGLER_RETRY_S
                    left = max(0, sa + cd - time.time())
                    _INF.log_every(m.a, f"home_wait:{f.name}", 600,
                              f"[据点等人] 已等 {round(waited / 60)} 分钟：等 {f.name}，他最后在 "
                              f"{[round(v) for v in fp[:2]]}（离队长 {round(_lib.dist(m.pos, fp))} 码，原地 "
                              f"{round((time.time() - getattr(f, '_still_since', time.time())) / 60)} 分钟），"
                              f"掉队炉石{'现在可用' if left <= 0 else f' {round(left / 60)} 分钟后可用'}")
                time.sleep(3)
                return True
            party.home_wait_since = None
            _INF.log_every(m.a, f"regroup:{f.name}", 120, f"没有治疗，{f.name} 掉队 {round(_lib.dist(m.pos, fp))} 码，"
                      f"队长原地等他追上，不单独开怪、不往他那边走")
            # 14:47–15:05 试过队长往掉队的人那边走：两人互相追（法师同时在追队长 / 炉石），战士一路被打死 4 次。
            # 掉队的人会自己规划路线追上来，追不上有掉队炉石；队长只原地等
            # 用户 2026-11-20「现在小队合并了吗」：21:53 B 转场途中法师掉队 15 分钟，这里让队长「炉石回据点」，
            # 据点还是 Thelsamar，于是从暴风城飞 / 坐地铁回铁炉堡一侧。转场中（_mig_flags）不回据点
            if time.time() - party.far_since > 900 and party.home and _lib.dist(m.pos, party.home) > 300 \
                    and not getattr(party, "_mig_flags", None) \
                    and _DOM_common_helpers.maybe_hearth(m, party, tuple(party.home)):
                party.far_since = None                   # 等满 15 分钟还没汇合：队长也炉石回据点
                return True
            if _r558 != "expired":                       # P558：等满 600 秒（B5）：炉石不行就不再原地等，队长照常行动
                time.sleep(3)
                return True
        if time.time() - party.far_since < (182 if very_far else 27):
            _lib.log(m.a, "队员掉队太久，队长继续行动（队员会规划路线追上来）")
    else:
        party.far_since = None
    return False


def _lt_leader_fix(m, party):  # leader_tick 第 11 段（语句 42–43），返回 True = 接管本 tick
    if ensure_leader(m, party):                  # 游戏队长要和机器人的队长一致
        return True
    if _DOM_survival_death_retreat.escape_stranded(m, party):                # 困在下不去的地方：炉石脱困
        return True
    return False


def _ft_hold(m, party):  # follower_tick 第 1 段（语句 0–0），返回 True = 接管本 tick
    if party.hold:
        time.sleep(1)
        return True
    return False


def _ft_dungeon(m, party):  # follower_tick 第 3 段（语句 2–2），返回 True = 接管本 tick
    try:      # P963：副本里队长不在本图：出本接人 / 落点原地等（不追主世界坐标、不用 nav）
        if _p963_alone_inside(m, party):
            import dungeon as _dg963
            if _dg963.inside_hold(m, party):
                return True
    except Exception as _e963:   # noqa: BLE001
        _INF.log_every(m.a, "p963ihe", 300, f"[P963] 副本内处理出错：{repr(_e963)[:80]}")
    return False


def _ft_dive(m, party):  # follower_tick 第 4 段（语句 3–3），返回 True = 接管本 tick
    if getattr(party, "_dive_hold", 0) > time.time():     # P433：队长（或指定的人）在潜水，其余人岸上原地等，不跟随、不追队长
        if getattr(m, "_following", False):
            m.a.call("stop_follow")
            m._following = False
        time.sleep(1)
        return True
    return False


def _ft_rest_leader_dead(m, party):  # _ft_rest 第 5 段（原语句 14–15），返回 True = 接管本 tick
    _ctx = m._ftc
    _lst = (_ctx.leader.st.get("life") or {}).get("state", "alive")
    if _lst != "alive" and m is not _ctx.leader:
        # P99 第 1 条：队长释放灵魂后 pos 是灵魂（墓地）的位置，原来法师按它「规划路线追上队长」314 码，
        # 路上被打死。队长死了 / 是灵魂时不追，原地等他跑尸回来（复活后再按 P94 汇合）
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        if party is not None and _wait_spot_safe(m, party, f"队长 {_ctx.leader.name}"):      # P130 第 1 条
            return True
        # P135 第 2 条：20:33 牧师在离队长尸体 55 码处原地等，37 秒后被刚杀死队长的那批怪打死。
        # 队长死后 GHOST_AVOID_S 秒内，离他死亡点 <GHOST_AVOID_R 码的人先退到 GHOST_AVOID_R 码外再等
        _ld = getattr(_ctx.leader, "_last_death", None)
        if _ld and time.time() - _ld[0] < _B.GHOST_AVOID_S and not m.st.get("combat") \
                and time.time() - getattr(m, "_ghostavoid_t", 0) > 20:
            _dd = _lib.dist(m.pos, _ld[1])
            if _dd < _B.GHOST_AVOID_R:
                m._ghostavoid_t = time.time()
                _dx, _dy = m.pos[0] - _ld[1][0], m.pos[1] - _ld[1][1]
                if _dx * _dx + _dy * _dy < 1.0:
                    # P435：正站在死亡点上，方向向量为零，退避目标就是脚下。按角色名取一个固定方向，各人错开
                    _ang = (sum(map(ord, m.name)) % 12) * _math.pi / 6
                    _dx, _dy = _math.cos(_ang), _math.sin(_ang)
                _n = max(1.0, (_dx * _dx + _dy * _dy) ** 0.5)
                _tx = _ld[1][0] + _dx / _n * (_B.GHOST_AVOID_R + 10)
                _ty = _ld[1][1] + _dy / _n * (_B.GHOST_AVOID_R + 10)
                _lib.log(m.a, f"[等人] 队长 {_ctx.leader.name} 刚死在 {[round(_ld[1][0]), round(_ld[1][1])]}，杀他的怪还在附近，"
                         f"我离死亡点 {round(_dd)} 码，先退到 {[round(_tx), round(_ty)]}（{_B.GHOST_AVOID_R} 码外）再等")
                m.a._no_attack_until = time.time() + 15
                try:
                    _B.goto(m.a, _tx, _ty, m.pos[2], tol=6, timeout=20, max_legs=2)
                except Exception:   # noqa: BLE001
                    pass
                return True
        _INF.log_every(m.a, "ldrghost", 120, f"队长 {_ctx.leader.name} 是{_lst}状态，不按他的位置追，原地等他跑尸回来")
        time.sleep(2)
        return True
    return False


def _p1011_entrance(map_id):
    """P1011：副本地图 id → 主世界入口坐标 (x, y, z)（guide/data/dungeons.json 的 entrance），查不到返回 None。"""
    try:
        import json as _json
        import dungeon as _dg
        with open(_dg.DATA, encoding="utf-8") as _f:
            _all = _json.load(_f) or {}
        for _d in _all.values():
            if isinstance(_d, dict) and _d.get("map") == map_id and isinstance(_d.get("entrance"), dict):
                _e = _d["entrance"]
                return (_e["x"], _e["y"], _e.get("z", 0))
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(None, "p1011ent", 600, f"[P1011] 读副本入口出错：{repr(ex)[:80]}")
    return None


def _ft_rest_regroup(m, party):  # _ft_rest 第 6 段（原语句 16–23），返回 True = 接管本 tick
    _ctx = m._ftc
    _hold = getattr(party, "_meet_hold", None) if party is not None else None
    _lmap, _mmap = _ctx.leader.st.get("map"), m.st.get("map")
    # P682：队员读到的队长 map 滞后 / 缺失时，队长坐标 y>1500（地铁图 369 坐标，主世界 y 最大约 1500 以内）且自己在 map 0，一律当队长在 369
    try:
        if _mmap in (0, None) and _lmap in (0, None) and _ctx.leader.pos[1] > 1500 and abs(_ctx.leader.pos[2] + 4) < 20 \
                and not (m.pos[1] > 1500 and abs(m.pos[2] + 4) < 20):
            _lmap, _mmap = 369, 0
            _INF.log_every(m.a, "p682ldr", 120, f"[P682] 队长坐标 {[round(v) for v in _ctx.leader.pos]} 是地铁图坐标，当队长在 369，不按坐标追")
    except Exception as ex682:   # noqa: BLE001
        _INF.log_every(m.a, "p682err", 300, f"[P682] 队长地图判断出错：{repr(ex682)[:80]}")
    if _lmap is not None and _mmap is not None and _lmap != _mmap:
        # P129 第 3 条：18:48 战士在地铁地图 369 里，法师在 Dun Morogh（map 0）按跨地图坐标算出「离队长 5467 码」去追。
        # 两人不在同一张地图时坐标不可比：不追，原地等（地铁里的人由 tram.rescue 走出来）
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        _INF.log_every(m.a, "ldrothermap", 120, f"队长 {_ctx.leader.name} 在别的地图（{_lmap}，我在 {_mmap}），不按坐标追，原地等")
        try:      # P989：我在主世界原地等别的地图的队长（含 P977 外面等队长进本），先查脚下刷怪点 / 怪群；只挪位置，不改等多久、何时进本
            if _mmap in (0, 1) and party is not None and _wait_spot_safe(m, party, f"队长 {_ctx.leader.name}（别的地图）", sick=_DOM_common_helpers.res_sick_left(m) > 0):
                return True
        except Exception as ex989o:   # noqa: BLE001
            _INF.log_every(m.a, "p989oerr", 300, f"[P989] 别图等队长的等待点检查出错：{repr(ex989o)[:80]}")
        try:      # P977：队长在副本图、我在外面，原来无限原地等（01:30–01:48 4 人干等 15 分钟）。等满 180 秒、我活着且不虚弱就自己进本（不阻止进本）
            import dungeon as _dg977
            if _lmap in _dg977.STEP_IN and _mmap == 0 and (m.st.get("life") or {}).get("state") in (None, "alive") \
                    and _DOM_common_helpers.res_sick_left(m) <= 0 and not getattr(m, "_post_res", False) and not m.st.get("combat"):
                _w977 = getattr(m, "_p977_wait0", None)
                # 隔了 30 秒没进这个分支＝中间队长回过本图，重新计时；P1011：P977 自己挂的冲入口（180 秒）期间不进这个分支，不算中断
                if _w977 is None or time.time() - max(getattr(m, "_p977_seen", 0), getattr(m, "_p1011_dash_t", 0)) > 30:
                    _w977 = m._p977_wait0 = time.time()
                m._p977_seen = time.time()
                if time.time() - _w977 > 180:
                    # P1011：15:38–15:50 a3 在入口 210 码外原地调了 12 次 enter_dungeon，位置不动没进本（服务器只在入口 ~60 码内放行）。
                    # 离入口 >P960_ENTER_R+10 码：给自己挂冲入口（_p960_dash_tick 接管：沿导航路线跑、营怪处理照 P960/P966/P969），到了再 enter_one
                    _ep1011 = _p1011_entrance(_lmap)
                    _d1011 = _lib.dist(m.pos, _ep1011) if _ep1011 else None
                    if _ep1011 and _d1011 > P960_ENTER_R + 10 and party is not None:
                        if _d1011 <= _B.P960_DASH_FAR:
                            if not _DOM_questing_quests._p960_dash_ep(party):
                                party._dng_dash = (time.time() + 180, tuple(_ep1011))
                            m._p1011_dash_t = time.time() + 180
                            _INF.log_every(m.a, "p1011dash", 30, f"[P1011] 队长在副本 map {_lmap} 已 {round(time.time() - _w977)} 秒，我离入口 {round(_d1011)} 码"
                                                               f"（enter_dungeon 只在入口附近有效），冲到入口再进本")
                            return True
                        _INF.log_every(m.a, "p1011far", 60, f"[P1011] 队长在副本 map {_lmap}，我离入口 {round(_d1011)} 码（>{_B.P960_DASH_FAR}），先往入口走")
                        _B.goto(m.a, _ep1011[0], _ep1011[1], _ep1011[2], tol=8, timeout=20, max_legs=2)
                        return True
                    if time.time() - getattr(m, "_p977_try", 0) > 60:
                        m._p977_try = time.time()
                        _r1011 = _dg977.enter_one(m.a)
                        _INF.log_every(m.a, "p977w", 60, f"[P977] 队长在副本 map {_lmap} 已 {round(time.time() - _w977)} 秒，我不再干等，"
                                                         f"enter_dungeon 进本（离入口 {round(_d1011) if _d1011 is not None else '?'} 码），返回 {str(_r1011)[:120]}")
            else:
                m._p977_wait0 = None
        except Exception as ex977:   # noqa: BLE001
            _INF.log_every(m.a, "p977werr", 300, f"[P977] 外面等队长出错：{repr(ex977)[:80]}")
        # P675：队长在地铁图 369、我在 map 0，原来无限原地等。超过 120 秒就走到最近地铁口前 ~18 码（AreaTrigger 半径 10，不进门）
        # 等队长出来；超过 5 分钟每 2 分钟写一行 [P675] 队长在 369 已 N 秒，供 report 标注
        try:
            if _lmap == 369 and _mmap == 0 and party is not None:
                _t0 = getattr(party, "_p675_t0", None)
                if _t0 is None:
                    _t0 = party._p675_t0 = time.time()
                _el = time.time() - _t0
                if _el > 300:
                    _INF.log_every(m.a, "p675long", 120, f"[P675] [地铁] 队长在 369 已 {round(_el)} 秒，队员在 map 0 等")
                if _el > 120 and not m.st.get("combat") and not getattr(party, "_tram_active", False):
                    import tram as _tram675
                    _ent = min((_tram675.SW_IN, _tram675.IF_IN), key=lambda e: _tram675._d(m.pos, e))
                    _dd = _tram675._d(m.pos, _ent)
                    if _dd > 30 and _dd < 600:
                        _meet = _tram675._approach(m, _ent)
                        _INF.log_every(m.a, "p675go", 120, f"[P675] 队长在 369 已 {round(_el)} 秒，我走到地铁口前 {[round(_meet[0]), round(_meet[1])]}（离口 {round(_dd)} 码）等他出来")
                        _B.goto(m.a, *_meet, tol=6, timeout=30, max_legs=2)
        except Exception as ex675:   # noqa: BLE001
            _INF.log_every(m.a, "p675err", 300, f"[P675] 队长在地铁图时的处理出错：{repr(ex675)[:80]}")
        time.sleep(2)
        return True
    if party is not None and getattr(party, "_p675_t0", None) is not None:
        party._p675_t0 = None      # P675：同图了，重置「队长在 369」计时
    if _DOM_movement_travel._p936_follow_flight(m, party, _ctx.lp):     # P936：队友已起飞、我没飞上，就自己飞去同一落地点，不走路追
        return True
    if _hold and _hold[0] == m.name and time.time() < _hold[1] and _ctx.lp and _lib.dist(m.pos, (_ctx.lp["x"], _ctx.lp["y"])) > _B.MEET_DONE:
        # P126 第 3 条：去中点的路上有密集点，队长过来接，原地等（不追队长）
        # P286：00:09–00:14 Linyeshtwo 离队长 2183→1698 码一直停在这个分支，return 在 chase_fly（P280/P283）之前，
        # 全日志没有一条「[追队飞行]」。离队长 >CHASE_FLY_D 且有可用飞行点时先飞，飞不成才原地等
        _md = _lib.dist(m.pos, (_ctx.lp["x"], _ctx.lp["y"]))
        if _md > _B.CHASE_FLY_D and not m.st.get("combat") and not m.st.get("flying"):
            try:
                if _DOM_common_helpers.chase_fly(m, party, _ctx.lp, _md):
                    return True
            except Exception as ex:   # noqa: BLE001
                _INF.log_every(m.a, "chasefly_err", 300, f"[追队飞行] 出错：{repr(ex)[:80]}")
        try:
            # P591：meethold 原地等不查脚下的怪；P989：不在虚弱期也查（脚下刷怪点 / 怪群）
            if _wait_spot_safe(m, party, f"队长 {_ctx.leader.name}", sick=_DOM_common_helpers.res_sick_left(m) > 0):
                return True
        except Exception as ex591m:   # noqa: BLE001
            _INF.log_every(m.a, "p591merr", 300, f"[P591] meethold 退开出错：{repr(ex591m)[:80]}")
        if getattr(m, "_following", True):
            m.a.call("stop_follow")
            m._following = False
        _INF.log_every(m.a, "meethold", 60, f"去队长那边要经过密集点，原地等队长来接（离队长 {round(_lib.dist(m.pos, (_ctx.lp['x'], _ctx.lp['y'])))} 码）")
        time.sleep(2)
        return True
    try:      # P762：追队飞行落地后路线下水：留在落地点等队长来接（队长走近到 P762_FAR_D 内或超时才放行 follow / 追队）
        _h762 = _DOM_common_helpers._p762_hold_active(m)
        if _h762 and _ctx.lp and not m.st.get("combat") and not m.st.get("flying"):
            _ld762 = _lib.dist(m.pos, (_ctx.lp["x"], _ctx.lp["y"]))
            if _ld762 <= _B.P762_FAR_D:
                m._p762_hold = None
                _lib.log(m.a, f"[P762] 队长走近到 {round(_ld762)} 码，结束落地点留守，恢复跟随")
            else:
                if getattr(m, "_following", True):
                    m.a.call("stop_follow")
                    m._following = False
                if _lib.dist(m.pos, _h762[0]) > _CONST.P762_HOLD_R and not T.in_wet_nogo(m.map, m.pos):
                    _B.goto(m.a, _h762[0][0], _h762[0][1], _h762[0][2], tol=10, timeout=20, max_legs=2)
                _INF.log_every(m.a, "p762wait", 60, f"[P762] 离队长 {round(_ld762)} 码、路线下水，留在落地点 {[round(_h762[0][0]), round(_h762[0][1])]} "
                                              f"等队长来接（已等 {round(time.time() - _h762[1])} 秒）")
                time.sleep(2)
                return True
    except Exception as ex762:   # noqa: BLE001
        _INF.log_every(m.a, "p762err2", 300, f"[P762] 落地点留守出错：{repr(ex762)[:100]}")
    return False


def _ft_rest_follow(m, party):  # _ft_rest 第 7 段（原语句 24–25），返回 True = 接管本 tick
    _ctx = m._ftc
    if _ctx.lp and _lib.dist(m.pos, (_ctx.lp["x"], _ctx.lp["y"])) > 8:
        lid = next((e["id"] for e in m.look(limit=60) if e["name"] == _ctx.leader.name), None)
        if lid and (not party.target or not _ctx.tgt_ok):
            # 用户 2026-11-20「法师还在原地，战士已经走了」：队长的集火目标早打完了（我这边看不到它），
            # 原来只要 party.target 还有值就不跟随，队长在 8–60 码时法师原地不动，走出 60 码才追
            m.a.call("follow", target=lid)              # 只在不打架的时候跟随
            m._following = True
        else:
            if _lib.dist(m.pos, (_ctx.lp["x"], _ctx.lp["y"])) > 60:
                # P686：我或队长在地铁地图 369 里时坐标不在同一张图，距离是假值（63,2487 vs 队长 map 0 = 8643 码），
                # 不比较 d、不追队飞行、不读炉石；出站由 tram.rescue 负责（P674 120 秒后读炉石兜底）
                try:
                    if _p686_xmap(m, _ctx.leader):
                        _INF.log_every(m.a, "p686xmap", 60, f"[P686] 原因=map 不同（我 map={m.map}，队长 map={_ctx.leader.map}），不按坐标算离队长距离，不追队 / 不读炉石")
                        time.sleep(2)
                        return True
                except Exception as ex686:   # noqa: BLE001
                    _INF.log_every(m.a, "p686err", 300, f"[P686] map 检查出错：{repr(ex686)[:80]}")
                _d = _lib.dist(m.pos, (_ctx.lp['x'], _ctx.lp['y']))
                # 第 40 轮：法师 19:04–19:14 在 Wetlands 墓地复活后追队长，每次都在 (-3380,-2421) 被围死（9 次）。
                # DEATHLOOP_WIN_S 内在 DEATHLOOP_R 码内死了 ≥DEATHLOOP_N 次：不再自己追，原地（墓地）等队长走到 MEET_DONE 内
                _ds = [x for x in getattr(m, "_death_spots", []) if time.time() - x[0] < _B.DEATHLOOP_WIN_S]
                # P290：00:26:37 / 00:30:40 Linyeshfive 追队两次死在 Riverpaw 营地 (-10098,586) / (-9962,523)，相距 150 码，
                # 超过 DEATHLOOP_R=60 所以死亡循环没判中。10 分钟内 170 码内死 ≥2 次也算死亡循环
                _p290 = sum(1 for x in _ds if time.time() - x[0] < 600 and _lib.dist(x[1], _ds[-1][1]) < 170) >= 2
                # 用户 2026-11-25「最近死的有点多」：05:12–05:32 战士 / 盗贼在 Lakeshire 墓地复活后轮流追队长，
                # 都死在 (-9040..-9160, -2046..-2189) 的 Redridge Brute 一带（5 次，死时离队友 113–183 码）。
                # 原来只数自己的死亡点，两人轮流死就判不中。队友 10 分钟内死在我上次死亡点 170 码内的也算上
                _team = 0
                if _ds:
                    for _y in party.members:
                        _team += sum(1 for x in getattr(_y, "_death_spots", [])
                                     if time.time() - x[0] < 600 and _lib.dist(x[1], _ds[-1][1]) < 170)
                if _team >= 2 and not _p290:
                    _p290 = True
                    _INF.log_every(m.a, "deathloop_team", 300, f"[死亡循环] 10 分钟内全队在我上次死亡点 170 码内死了 {_team} 次，"
                                                          "不再自己追队长")
                _dl_hit = bool(_d > _B.MEET_DONE and (len(_ds) >= 2 or _team >= 2) and (_p290 or (len(_ds) >= _B.DEATHLOOP_N and
                        sum(1 for x in _ds if _lib.dist(x[1], _ds[-1][1]) < _B.DEATHLOOP_R) >= _B.DEATHLOOP_N)))
                # P584：23:10–23:19 Linyeshfive 的 [死亡循环] 原地等队长没有时间上限，等了约 9.5 分钟。
                # 和 P158 / P468 / P493 一样上限 300 秒；超时先试炉石（P545），不行就放行后面的追队逻辑（P158 计时接着算，不重置）
                if _dl_hit:
                    try:
                        if _p584_dl_expired(m):
                            _dl_hit = False
                            if _DOM_common_helpers._p545_hearth(m, party, _ctx.lp, _d):
                                return True
                    except Exception as ex:   # noqa: BLE001
                        _INF.log_every(m.a, "p584err", 300, f"[P584] 出错：{repr(ex)[:80]}")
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
                        if _DOM_common_helpers.res_sick_left(m) > 0 and time.time() - getattr(m, "_healer_res_t", 0) < 600:
                            _p961 = True
                            _p944_note_hold(m, party)      # P961：留守起点连续登记，队长 P944 据此起算
                            _INF.log_every(m.a, "p961", 60, f"[P961] 虚弱期（还剩 {round(_DOM_common_helpers.res_sick_left(m))} 秒）[死亡循环] 等待点不退到离死亡点 160 码外，"
                                                       f"留在复活点（离死亡点 {round(_lib.dist(m.pos, _dp))} 码）")
                    except Exception as ex961:   # noqa: BLE001
                        _INF.log_every(m.a, "p961err", 300, f"[P961] 出错：{repr(ex961)[:100]}")
                    if not _p961 and _lib.dist(m.pos, _dp) < 150 and time.time() - getattr(m, "_dl_move_t", 0) > 120:
                        m._dl_move_t = time.time()
                        _dd = _lib.dist((_ctx.lp["x"], _ctx.lp["y"]), _dp)
                        # P139 第 2 条：队长离死亡点 ≤160 码时原来整段不执行（等待点 12 次都没退）。
                        # 改成：队长够远就朝队长方向退；否则从死亡点朝自己这边（重合时朝队长）退到 170 码外
                        if _dd > 160:
                            _f = 160.0 / _dd
                            _tx, _ty = _dp[0] + (_ctx.lp["x"] - _dp[0]) * _f, _dp[1] + (_ctx.lp["y"] - _dp[1]) * _f
                        else:
                            _vx, _vy = m.pos[0] - _dp[0], m.pos[1] - _dp[1]
                            if (_vx * _vx + _vy * _vy) ** 0.5 < 5:
                                _vx, _vy = _ctx.lp["x"] - _dp[0], _ctx.lp["y"] - _dp[1]
                            _vn = max((_vx * _vx + _vy * _vy) ** 0.5, 1.0)
                            _tx, _ty = _dp[0] + _vx / _vn * 170, _dp[1] + _vy / _vn * 170
                        _lib.log(m.a, f"[死亡循环] 等待点离死亡点 {round(_lib.dist(m.pos, _dp))} 码（队长离死亡点 {round(_dd)} 码），先退到 "
                                 f"{[round(_tx), round(_ty)]}（离死亡点 ≥160 码）再等")
                        m.a._no_attack_until = time.time() + 15
                        try:
                            _B.goto(m.a, _tx, _ty, m.pos[2], tol=10, timeout=40, max_legs=2)
                        except Exception:   # noqa: BLE001
                            pass
                        return True
                    if _wait_spot_safe(m, party, f"队长 {_ctx.leader.name}", sick=_DOM_common_helpers.res_sick_left(m) > 0):   # P591：虚弱期 1 只怪也退
                        return True
                    m._wait_leader_t = time.time()      # 让队长知道「我在等你来接」，免得两边互等
                    _INF.log_every(m.a, "deathloop", 60, f"[死亡循环] {round(_B.DEATHLOOP_WIN_S / 60)} 分钟内在 "
                              f"{[round(v) for v in _ds[-1][1][:2]]} 附近死了 {len(_ds)} 次，不再自己追队长，"
                              f"原地等队长来接（离队长 {round(_d)} 码）")
                    time.sleep(2)
                    return True
                # P280：23:41–23:54 Linyeshtwo / Linyeshfive 在 Elwynn / Stormwind 侧、队长在 Westfall（离 1650–1935 码），
                # 两人都开了 Dungar Longdrink ↔ Thor，却步行穿 Elwynn 北路死了两次。离队长 >1500 码、两头都有自己开过的
                # 飞行点（身边 FP_NEAR_START、队长附近 FP_NEAR_DEST 内）时先飞再走
                if _d > _B.CHASE_FLY_D and not m.st.get("combat") and not m.st.get("flying"):
                    try:
                        if _DOM_common_helpers.chase_fly(m, party, _ctx.lp, _d):
                            return True
                        # P622：>1500 码飞不成（飞行点没开 / 落点太危险）：SOP A4 说落单者自己炉石，不步行；炉石点比现在近 500 码以上才读
                        if _DOM_common_helpers._p545_hearth(m, party, _ctx.lp, _d, force=True):
                            return True
                    except Exception as ex:   # noqa: BLE001
                        _INF.log_every(m.a, "chasefly_err", 300, f"[追队飞行] 出错：{repr(ex)[:80]}")
                # P782：队长 P679 对 >600 码的人「不回头接，让他自己追」，落单者 600–1500 码单人步行穿海岸 28 级 Bluegill 区
                # （09:13 / 09:30 各死一次）。这一段（>1500 码的上面已处理）改成：飞行（起点上限放宽到 P782_START_D，且去起点的路线不密）
                # → 炉石 → 路线有密集点 / 死亡簇就原地等队长，最多 P782_WAIT_S 秒，超时放行后面的追队逻辑
                if _CONST.P679_SKIP_D < _d <= _B.CHASE_FLY_D and not m.st.get("combat") and not m.st.get("flying") \
                        and (m.st.get("life") or {}).get("state", "alive") == "alive":
                    try:
                        m._p782_start = _B.P782_START_D
                        try:
                            _fly782 = _DOM_common_helpers.chase_fly(m, party, _ctx.lp, _d)
                        finally:
                            m._p782_start = 0
                        if _fly782:
                            _INF.log_every(m.a, "p782fly", 120, f"[P782] 离队长 {round(_d)} 码（>{_CONST.P679_SKIP_D}，队长不回头接），改走追队飞行，不步行")
                            return True
                        if _DOM_common_helpers._p545_hearth(m, party, _ctx.lp, _d, force=True):
                            _INF.log_every(m.a, "p782hearth", 120, f"[P782] 离队长 {round(_d)} 码飞不成，已读炉石，不步行")
                            return True
                        _hit782 = _line_dense(m, party, m.pos, (_ctx.lp["x"], _ctx.lp["y"], _ctx.lp["z"]))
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
                                    _lib.log(m.a, f"[P982] 落单等待累计 {round(_n982 - _t982)} 秒（离队长 {round(_d)} 码），请队长回头接我（解除 P679 的 600 码门槛，15 分钟内有效）")
                                if _wait_spot_safe(m, party, f"队长 {_ctx.leader.name}"):     # P982：等待点 30 码内有 ≥2 只敌对怪 / 在怪群旁，先退开再等
                                    _INF.log_every(m.a, "p982move", 60, "[P982] 落单等待点在怪旁，已先退开")
                                    return True
                            except Exception as ex982:   # noqa: BLE001
                                _INF.log_every(m.a, "p982err", 300, f"[P982] 等待上限处理出错：{repr(ex982)[:80]}")
                            _w782max = _B.P782_WAIT_S
                            if time.time() - _w782 >= _B.P782_WAIT_S and not _DOM_common_helpers._p799_has_exit(m, party, (_ctx.lp["x"], _ctx.lp["y"]), _d):
                                _w782max = P799_WAIT_MAX    # P799：无飞行 / 炉石出口，420 秒到了也不步行穿怪，继续等队长来接（硬上限 900）
                                _INF.log_every(m.a, "p799wait", 120, f"[P799] P782 已等 {round(time.time() - _w782)} 秒仍无飞行 / 炉石出口，继续原地等队长（上限 {P799_WAIT_MAX}）")
                            if time.time() - _w782 < _w782max:
                                try:      # P965：22:25–22:27 出本落点是营中心，P782 在圈中心站 114 秒被围死；等之前先走出圈（找不到干净点才原地等）
                                    if _B._camp_hot_long(m.map, (m.pos[0], m.pos[1])) >= 2 or _lib.dist(m.pos, P948_ENT) <= 200:
                                        if _DOM_survival_death_retreat._p651_leave_hot(m, party, _ctx.lp):
                                            _INF.log_every(m.a, "p965leave", 30, "[P965] P782 等人前自己在营地热圈 / 入口 200 码内，先走出圈再等")
                                            return True
                                except Exception as ex965:   # noqa: BLE001
                                    _INF.log_every(m.a, "p965leaveerr", 300, f"[P965] 等人前出圈出错：{repr(ex965)[:80]}")
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                _INF.log_every(m.a, "p782wait", 60, f"[P782] 离队长 {round(_d)} 码，飞行 / 炉石都用不了，路线 {_hit782[1]}，"
                                                               f"不步行，原地等队长来接（已等 {round(time.time() - _w782)} 秒，最多 {_B.P782_WAIT_S}）")
                                time.sleep(2)
                                return True
                    except Exception as ex782:   # noqa: BLE001
                        m._p782_start = 0
                        _INF.log_every(m.a, "p782err", 300, f"[P782] 落单处理出错：{repr(ex782)[:80]}")
                # P468：20:54 / 21:01 牧师离队长 1800–2400 码单人步行追队，穿 Moonbrook / Riverpaw 圈连死 2 次，队长（P363）也在原地等。
                # 离队长 >CHASE_WALK_MAX 码、30 分钟内自己死过：不单人步行追，原地等队长来接，最多等 CHASE_WALK_WAIT_S 秒（免得互等）
                if _d > _B.CHASE_WALK_MAX and not m.st.get("combat") and not m.st.get("flying"):
                    _rec = [x for x in getattr(m, "_death_spots", []) if time.time() - x[0] < 1800]
                    if _rec and _DOM_common_helpers._p545_hearth(m, party, _ctx.lp, _d):     # P545：这一带连死 ≥2 次先读炉石，不潜行穿怪群
                        return True
                    # 主会话 2026-11-27 02:28：牧师 / 战士在 Duskwood 灵魂医者复活，今晚各死 4–5 次，P545 只数 30 分钟内 200 码 ≥2 次、
                    # 又要求炉石点比现在离队长近 500 码（队长在 Elwynn 学技能，炉石点 Lakeshire 不算近），一直不读，P468 等完照样步行穿怪区。
                    # 在 Duskwood 复活、30 分钟内死过、炉石点就是队伍据点时直接读炉石回据点等队伍
                    if _rec and (m.st.get("zone") == "Duskwood") and getattr(party, "home", None) \
                            and (m.st.get("life") or {}).get("state", "alive") == "alive" \
                            and time.time() - getattr(m, "_p530_hearth_t", 0) > 1800:
                        m._p530_hearth_t = time.time()
                        r = m.a.call("use_item", item="Hearthstone")
                        if not (isinstance(r, dict) and r.get("error")):
                            _lib.log(m.a, f"[P468] 在 Duskwood 复活、30 分钟内死过，离队长 {round(_d)} 码，不步行穿怪区，"
                                     f"读炉石回 {getattr(party, 'home_name', '据点')} 等队伍")
                            time.sleep(13)
                            m.status()
                            return True
                    if _rec and _sneak_chase(m, _d, "P468 30 分钟内死过", lp=_ctx.lp):
                        _rec = []
                    if _rec:
                        _w0 = getattr(m, "_p468_since", None)
                        if _w0 is None or time.time() - getattr(m, "_p468_t", 0) > 120:
                            _w0 = time.time()
                            m._p468_since = _w0
                        m._p468_t = time.time()
                        if time.time() - _w0 < _B.CHASE_WALK_WAIT_S:
                            if getattr(m, "_following", True):
                                m.a.call("stop_follow")
                                m._following = False
                            try:      # P989：P468 原地等之前查脚下刷怪点 / 怪群
                                if _wait_spot_safe(m, party, f"队长 {_ctx.leader.name}（P468）", sick=_DOM_common_helpers.res_sick_left(m) > 0):
                                    return True
                            except Exception as ex989:   # noqa: BLE001
                                _INF.log_every(m.a, "p989err468", 300, f"[P989] P468 等待点检查出错：{repr(ex989)[:80]}")
                            _INF.log_every(m.a, "p468wait", 60, f"[P468] 离队长 {round(_d)} 码，30 分钟内已死 {len(_rec)} 次，不单人步行追，"
                                                          f"原地等队长来接（已等 {round(time.time() - _w0)} 秒，最多 {_B.CHASE_WALK_WAIT_S}）")
                            time.sleep(2)
                            return True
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
                            _INF.log_every(m.a, "p794", 60, f"[P794] 离队长 {round(_d)} 码、血蓝不足，先回复再追")
                        _INF.log_every(m.a, "chaserest", 60, f"离队长 {round(_d)} 码，先回血回蓝再追"
                                                        f"（hp {m.st.get('hp_pct')}% / {_pw.get('type')} {_pw.get('pct')}%）")
                        if getattr(m, "_following", True):
                            m.a.call("stop_follow")
                            m._following = False
                        m.rest(_hp_th, _mn_th)
                        return True
                # P158：Linyeshfour 03:48–03:55 复活（虚弱）后单人追队长 819 码，穿营地 / 农场 7 分钟连死 3 次。
                # 复活虚弱或刚复活的人，离队长 >300 码且直线上有密集点 / 死亡点簇（含 CAMP_ZONES）就原地等，
                # 等队长过去接（汇合逻辑）；互等满 P158_WAIT_S 秒后照样追，避免两边都不动
                # 第 63 轮 g9（Linyeshfive 07:09 / 07:12 / 07:14 连续在 (-10260,550) 狼群旁复活后立刻追队，离队长只有 157–203 码，
                # 不到 300 码所以 P158 没管）：刚复活、30 分钟内在自己 150 码内死过时，>100 码也走 P158 的等待
                _near_death = any(time.time() - x[0] < 1800 and _lib.dist(x[1], m.pos) < 150
                                  for x in getattr(m, "_death_spots", []))
                # P181：11:02 法师在灵魂医者复活（复活虚弱）后追队 257 码，路线穿过 Dust Devil 出没点，被围死。
                # 离队长 >150 码、路线（含起点）150 码内有高级/稀有怪最近出没点，也走 P158 的原地等
                _spot_hit = None
                if _d > 150 and (_DOM_common_helpers.res_sick_left(m) > 0 or getattr(m, "_post_res", False)):
                    try:
                        for _i in range(0, int(_d // 40) + 1):
                            _k = min(1.0, _i * 40.0 / _d)
                            _pp = (m.pos[0] + (_ctx.lp["x"] - m.pos[0]) * _k, m.pos[1] + (_ctx.lp["y"] - m.pos[1]) * _k)
                            if _near_strong_spot(party, _pp, _B.STRONG_SPOT_R):
                                _spot_hit = (_pp, "路线 / 起点在高级怪出没点附近")
                                break
                    except Exception:   # noqa: BLE001
                        _spot_hit = None
                    # P186：11:22 法师 71% 血灵魂医者复活，离队长 160 码，灵魂医者离出没点 227 码，P181 的路线检查没命中，
                    # 虚弱期间照样规划路线追队。用户要求复活虚弱期间不追队：离队长 >150 码一律走 P158 原地等
                    if not _spot_hit and _DOM_common_helpers.res_sick_left(m) > 0:
                        _spot_hit = (m.pos, "复活虚弱期间离队长 >150 码不单人追（P186）")
                # P204：17:19 / 17:21 法师不在复活虚弱期（落单）离队长 507 / 418 码追队，路线穿怪群连死两次。
                # 离队长 >400 码的落单者也走 P158 的密度检查和原地等（不限复活虚弱）
                if (_d > 300 or (_d > 100 and _near_death) or _spot_hit) and (_DOM_common_helpers.res_sick_left(m) > 0 or getattr(m, "_post_res", False) or _d > 400):
                    try:
                        _hit = _line_dense(m, party, m.pos, (_ctx.lp["x"], _ctx.lp["y"], _ctx.lp["z"]))
                        if not _hit and _spot_hit:
                            _hit = _spot_hit
                        if not _hit and _near_death and _d <= 300:
                            _hit = (m.pos, "复活点 150 码内 30 分钟内死过")
                        if not _hit:
                            for _i in range(1, int(_d // 40) + 1):
                                _k = _i * 40.0 / _d
                                _pp = (m.pos[0] + (_ctx.lp["x"] - m.pos[0]) * _k, m.pos[1] + (_ctx.lp["y"] - m.pos[1]) * _k)
                                if _DOM_survival_death_retreat._in_camp_zone(m.map, _pp):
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
                            _np = _lib._nav.find_path(m.map, tuple(m.pos[:3]), (_ctx.lp["x"], _ctx.lp["y"], _ctx.lp["z"]))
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
                                _pp = (m.pos[0] + (_ctx.lp["x"] - m.pos[0]) * _k, m.pos[1] + (_ctx.lp["y"] - m.pos[1]) * _k, m.pos[2])
                                _c = _spot_crowd(m, _pp)
                                if _c >= 2:
                                    _hit = (_pp, f"P271 落单追队，路线点 {_B.CROWD_R} 码内 {_c} 只怪")
                                    break
                        except Exception:   # noqa: BLE001
                            pass
                    if _hit and _sneak_chase(m, _d, _hit[1], lp=_ctx.lp):
                        _hit = None
                    if _hit:
                        _t0 = getattr(m, "_p158_since", None) or time.time()
                        # P591：01:22 / 01:45 复活虚弱者等待计时沿用上一轮的旧起点（P585），一进来就判「等满」放行单人追队。
                        # 每次新的复活虚弱（_res_sick_until 变了）把等待起点重置为现在
                        try:
                            _u591 = getattr(m, "_res_sick_until", 0) or 0
                            if _DOM_common_helpers.res_sick_left(m) > 0 and abs(_u591 - getattr(m, "_p591_until", 0)) > 5:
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
                                _INF.log_every(m.a, "p676", 60, f"[P676] 无上次 P158 命中记录（id(m)={id(m)}，_p158_since={'有' if getattr(m, '_p158_since', None) else '无'}），"
                                          f"等待起点{'沿用' if getattr(m, '_p158_since', None) else '从现在算'}，离队长 {round(_d)} 码")
                            elif time.time() - _ht676 > 120:
                                _t0 = time.time()
                                _INF.log_every(m.a, "p585", 60, f"[P585] 距上次 P158 命中已 {round(time.time() - _ht676)} 秒（含死亡期），等待计时重置，离队长 {round(_d)} 码")
                            elif _DOM_common_helpers.res_sick_left(m) > 0 and _d > 150:
                                _INF.log_every(m.a, "p585w", 60, f"[P585] 复活虚弱剩 {round(_DOM_common_helpers.res_sick_left(m))} 秒，离队长 {round(_d)} 码，已等 {round(time.time() - _t0)} 秒")
                        except Exception:   # noqa: BLE001
                            pass
                        m._p158_since = _t0
                        m._p158_hit_t = time.time()
                        # P238：队长也在原地等掉队的人（party.far_since 已置位）就是两边互等（12:41–12:45 Linyeshfive
                        # 与队长互等 ≥4 分钟），追队的人不陪满 240 秒，等 120 秒就放行
                        # P254：21:12–21:14 队长「[等人]」与队员「[P158]」互等 ≥2 分钟、60 分钟经验 213：队长也在等时缩到 60 秒
                        _wait_cap = _B.P158_WAIT_S if not getattr(party, "far_since", None) else min(_B.P158_WAIT_S, 60)
                        if _p255:
                            _wait_cap = _B.P158_WAIT_S         # P255：路线穿危险圈的远途追队不缩短等待
                        # P503：11-25 03:47–03:50 Linyeshtwo 路线 (-9379,-2610) 30 码内 3 只怪（治疗上限 2），队长也在等所以
                        # P254 把等待缩到 60 秒，等 83 秒就放行单人追队，03:50:06 被 Murloc 围死。路线已判为怪群 / 死亡点簇时
                        # 不缩短（同 P440 的等满再重规划），等满 P158_WAIT_S 秒
                        if any(_k503 in str(_hit[1]) for _k503 in ("只，", "死亡点", "营地", "高级", "密集点")):
                            _wait_cap = _B.P158_WAIT_S
                        # P347：15:35 潜行者复活（hp 49%、耐久 20%）等满 60 秒就单人追队，15:38 死在 Elwynn。
                        # 复活虚弱 / 刚复活（_post_res）/ 血量 <80% 的人不缩短等待，等满 P158_WAIT_S
                        if _DOM_common_helpers.res_sick_left(m) > 0 or getattr(m, "_post_res", False) or (m.st.get("hp_pct", 100) or 100) < 80:
                            _wait_cap = _B.P158_WAIT_S
                            if _DOM_common_helpers.res_sick_left(m) > 0 and _d > 500:
                                _wait_cap = max(_B.P158_WAIT_S, 330)   # P411：比队长的 P363 上限（300 秒）多等一点，让队长先来接
                            elif _DOM_common_helpers.res_sick_left(m) > 0:
                                _wait_cap = max(_wait_cap, 300)     # P591：虚弱期统一等 300 秒（原 240）
                        if time.time() - _t0 < _wait_cap:
                            if _DOM_survival_death_retreat._p651_leave_hot(m, party, _ctx.lp):    # P651：在营地圈热点 / 动态圈内不原地等，先走到圈外再等
                                return True
                            if getattr(m, "_following", True):
                                m.a.call("stop_follow")
                                m._following = False
                            m._p622_wait = (_t0, time.time())    # P622：等待中标记，grab_followers 据此不把我当步行的人
                            try:
                                if _DOM_common_helpers.res_sick_left(m) > 0 and _wait_spot_safe(m, party, f"队长 {_ctx.leader.name}", sick=True):   # P591：P158 原地等也查脚下的怪
                                    return True
                            except Exception as ex591p:   # noqa: BLE001
                                _INF.log_every(m.a, "p591perr", 300, f"[P591] P158 等待退开出错：{repr(ex591p)[:80]}")
                            # P690：原文写死「复活后」「满 N 秒照样追」，没死过的落后者也打这句，且满 N 秒后 P440 可能续等到 P558_MUTUAL_MAX，两条日志矛盾
                            _INF.log_every(m.a, "p158wait", 60, f"[P158] 落后队长 {round(_d)} 码，路线经过 "
                                      f"{[round(v) for v in _hit[0][:2]]}（{_hit[1]}），不单人追，原地等队长来接"
                                      f"（已等 {round(time.time() - _t0)} 秒，满 {_wait_cap} 秒后复查路线怪数，"
                                      f"仍超上限则由 P440 续等，最多 {_B.P558_MUTUAL_MAX} 秒）")
                            idle_chores(m, party, force=True)    # 原地等队长来接：顺手回血、整理背包
                            if _wait_group_hunt(m, party, any_mob=True):       # P558：不只任务怪。用户 2026-11-25：等的时候身边有队友、有打得过的任务怪就先打
                                return True
                            time.sleep(3)
                            return True
                        # P591：虚弱期等满上限后路线仍危险：先试追队飞行、炉石，都不行就继续等（虚弱最多 10 分钟，自然结束），不步行穿过去
                        try:
                            if _DOM_common_helpers.res_sick_left(m) > 0 and not m.st.get("combat"):
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                if _DOM_common_helpers.chase_fly(m, party, _ctx.lp, _d) or _DOM_common_helpers._p545_hearth(m, party, _ctx.lp, _d):
                                    _lib.log(m.a, f"[P591] 虚弱期等满 {round(time.time() - _t0)} 秒，路线仍危险（{_hit[1]}），改飞行 / 炉石，不步行")
                                    return True
                                _INF.log_every(m.a, "p591wait", 60, f"[P591] 虚弱期（剩 {round(_DOM_common_helpers.res_sick_left(m))} 秒）路线仍危险（{_hit[1]}），"
                                          f"飞行 / 炉石都用不了，不步行，继续原地等（虚弱结束后再追）")
                                if _wait_spot_safe(m, party, f"队长 {_ctx.leader.name}", sick=True):
                                    return True
                                idle_chores(m, party, force=True)
                                time.sleep(3)
                                return True
                        except Exception as ex591:   # noqa: BLE001
                            _INF.log_every(m.a, "p591err", 300, f"[P591] 判断出错：{repr(ex591)[:80]}")
                        # P365：17:16–17:22 Linyeshfive 等满 240 秒后照样追，穿过 9 人次死亡的 (-10700~-10150, 250~900) 带，
                        # 17:22:32 死在 (-10235,566)。到时限时沿直线每 100 码查一次，100 码内 30 分钟有 ≥3 条死亡记录就继续等，
                        # 最多等到 900 秒（队长炉石 / 来接 / 死亡簇冷却后再追）
                        try:
                            _dead_n = 0
                            _steps = int(min(_d, 1500) // 100)
                            for _i in range(0, _steps + 1):
                                _k = min(1.0, _i * 100.0 / max(_d, 1.0))
                                _qx = m.pos[0] + (_ctx.lp["x"] - m.pos[0]) * _k
                                _qy = m.pos[1] + (_ctx.lp["y"] - m.pos[1]) * _k
                                _dead_n = max(_dead_n, _DOM_common_helpers._recent_deaths_near(_qx, _qy, 1800, 100))
                            if _dead_n >= 3 and time.time() - _t0 < _B.P558_MUTUAL_MAX and not _p693_released(m, party):     # P558：900 → 600；P693：队长点名后放行
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                _INF.log_every(m.a, "p365wait", 60, f"[P365] 路线上 100 码内 30 分钟有 {_dead_n} 条死亡记录，"
                                          f"等满 {_wait_cap} 秒也不单人追（已等 {round(time.time() - _t0)} 秒，最多 {_B.P558_MUTUAL_MAX} 秒）")
                                time.sleep(3)
                                return True
                        except Exception:   # noqa: BLE001
                            pass
                        # P440：15:40 P158 互等满 240 / 330 秒后，Linyeshthree（路线 30 码内 7 只怪）和 Linyeshfive（4 只）
                        # 照样单人追队，治疗上限是 2。队长已在 15:40:28 复活并炉石回城镇。互等超时后沿直线每 40 码查一次，
                        # 30 码内怪数 > 上限（无治疗 1、有治疗 2）就不单人穿怪群：炉石绑点离队长 ≤600 码且能读就读炉石回去汇合，
                        # 读不了（冷却 / 战斗 / 绑在别处）就继续等，最多等到 900 秒
                        try:
                            _lim440 = 1 if _DOM_combat_hunting._no_healer(party) else 2
                            _crowd440 = None
                            for _i in range(1, int(min(_d, 1500) // 40) + 1):
                                _k = _i * 40.0 / _d
                                _pp = (m.pos[0] + (_ctx.lp["x"] - m.pos[0]) * _k, m.pos[1] + (_ctx.lp["y"] - m.pos[1]) * _k, m.pos[2])
                                _c = _spot_crowd(m, _pp)
                                if _c > _lim440:
                                    _crowd440 = (_pp, _c)
                                    break
                            if _crowd440 and time.time() - _t0 < _B.P558_MUTUAL_MAX and not _p693_released(m, party):     # P558：900 → 600；P693：队长点名后放行
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                _hs = False
                                if party.home and _lib.dist(party.home, (_ctx.lp["x"], _ctx.lp["y"])) <= 600 \
                                        and not getattr(party, "_hearth_block", None) and not m.st.get("combat") \
                                        and time.time() - getattr(m, "_p440_hs_t", 0) > 120:
                                    m._p440_hs_t = time.time()
                                    _r = m.a.call("use_item", item="Hearthstone")
                                    _hs = not (isinstance(_r, dict) and _r.get("error"))
                                    _lib.log(m.a, f"[P440] 路线 {[round(v) for v in _crowd440[0][:2]]} {_B.CROWD_R} 码内 {_crowd440[1]} 只怪"
                                             f"（上限 {_lim440}），不单人追队，{'读炉石回城镇汇合' if _hs else '炉石读不了，继续等'}")
                                    if _hs:
                                        time.sleep(13)
                                        return True
                                try:      # P989：P440 续等之前查脚下刷怪点 / 怪群
                                    if _wait_spot_safe(m, party, f"队长 {_ctx.leader.name}（P440）", sick=_DOM_common_helpers.res_sick_left(m) > 0):
                                        return True
                                except Exception as ex989:   # noqa: BLE001
                                    _INF.log_every(m.a, "p989err440", 300, f"[P989] P440 等待点检查出错：{repr(ex989)[:80]}")
                                _INF.log_every(m.a, "p440wait", 60, f"[P440] 路线 {_B.CROWD_R} 码内 {_crowd440[1]} 只怪（上限 {_lim440}），"
                                          f"已过 {_wait_cap} 秒基础等待，怪数仍超上限，续等不单人追（已等 {round(time.time() - _t0)} 秒，最多 {_B.P558_MUTUAL_MAX} 秒）")   # P690
                                time.sleep(3)
                                return True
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
                    if _DOM_logistics_bags_bank.self_repair_first(m):        # P262：自己耐久不足先修，不等队长下令
                        return True
                except Exception as ex:   # noqa: BLE001
                    _lib.log(m.a, "P262 自修出错:", repr(ex)[:80])
                try:    # P751：同处 10 分钟内 ≥3 次被高等级区守卫退回，不再自己追（追队路线又进同一区），让队长回头接，最多等 600 秒
                    _h751 = m.__dict__.get("_p751_hold")
                    if _h751 and time.time() < _h751[2] and _lib.dist((m.pos[0], m.pos[1]), (_h751[0], _h751[1])) < 300:
                        party.__dict__.setdefault("_pickup_t", {})[m.name] = 0
                        _INF.log_every(m.a, "p751hold", 60, f"[P751] 在 ({round(_h751[0])},{round(_h751[1])}) 一带被高等级区退回 ≥3 次，不再自己追队，等队长回头接（离队长 {round(_d)} 码）")
                        time.sleep(3)
                        return True
                except Exception as ex751:   # noqa: BLE001
                    _INF.log_every(m.a, "p751herr", 300, f"[P751] 追队检查出错：{repr(ex751)[:80]}")
                if _ctx.leader.map != m.map:      # P968：跨图时日志不写假距离（行为不变）
                    _INF.log_every(m.a, "chaseplan", 30, f"[P968] 队长在 map {_ctx.leader.map}，本人在 map {m.map}，规划路线追上队长")
                else:
                    _INF.log_every(m.a, "chaseplan", 30, f"离队长 {round(_d)} 码，规划路线追上队长（{_DOM_movement_travel.eta_txt(_d)}）")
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
                        if _p530_unstick(m, party, _ctx.lp, _d):
                            m._chase = None
                            return True
                        if time.time() - cs[0] > 600:
                            _lib.log(m.a, f"追了 {round((time.time() - cs[0]) / 60)} 分钟还离队长 {round(_d)} 码，"
                                     f"按走不到处理，等队长回头接")
                            party.__dict__.setdefault("_pickup_t", {})[m.name] = 0
                            m._chase = (time.time(), _d)
                    elif time.time() - cs[0] > 600:
                        m._chase = (time.time(), _d)
                else:
                    m._chase = None
                if _DOM_movement_travel._follower_stuck(m, party, _ctx.lp):
                    time.sleep(2)
                    return True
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
                            _np493 = _lib._nav.find_path(m.map, tuple(m.pos[:3]), (_ctx.lp["x"], _ctx.lp["y"], _ctx.lp["z"]))
                        _pts493 = [tuple(p[:3]) for p in (_np493 or [])]
                        if _pts493:
                            _zh = _lib._trail_hits_zone(m.map, _pts493, tuple(m.pos[:3]), strict_start=True)
                            if _zh:
                                _g = (_zh[2], f"导航路线穿危险圈 {[round(v) for v in _zh[0]]}")
                            else:
                                _g = next(((p, "导航路线穿营地危险区") for p in _pts493[::2] if _DOM_survival_death_retreat._in_camp_zone(m.map, p[:2])), None)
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
                            _zh = _lib._seg_hits_zone(m.map, tuple(m.pos[:3]), (_ctx.lp["x"], _ctx.lp["y"], _ctx.lp["z"]))
                            if _zh:
                                _g = (_zh[2], f"直线穿危险圈 {[round(v) for v in _zh[0]]}")
                        if _g and _p693_released(m, party) and _p530_unstick(m, party, _ctx.lp, _d):
                            return True        # P693：队长已点名不再等，先读炉石 / 追队飞行，不穿危险圈步行
                        if _g and not _sneak_chase(m, _d, _g[1], lp=_ctx.lp):
                            _t493 = getattr(m, "_p493_since", None) or time.time()
                            m._p493_since = _t493
                            m._p493_hit_t = time.time()
                            if time.time() - _t493 < _B.P558_MUTUAL_MAX and not _p693_released(m, party):     # P558：900 → 300；P693：队长点名后放行
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                _INF.log_every(m.a, "p493wait", 60, f"[P493] 离队长 {round(_d)} 码，{_g[1]}（点 {[round(v) for v in _g[0][:2]]}），"
                                          f"不单人追队，原地等队长来接（已等 {round(time.time() - _t493)} 秒，最多 {_B.P558_MUTUAL_MAX}）")
                                if _wait_group_hunt(m, party, any_mob=True):     # P558：等的时候打身边打得过的怪
                                    return True
                                idle_chores(m, party, force=True)
                                time.sleep(3)
                                return True
                        else:
                            # P494：01:09:25 Linyeshthree、01:10:11 Linyeshfour 各被拦一次，随后某一轮路线重算没命中，闸门就放行，
                            # 01:10:48 / 01:12:14 单人走进圈内死亡。命中过后锁住：从第一次命中起 900 秒内（离队长仍 >400 码），
                            # 单轮没命中也继续原地等；锁满 900 秒后放行，从第一次命中起 1800 秒才清零，避免放行后又重新计时
                            _t494 = getattr(m, "_p493_since", None)
                            # 用户 2026-11-25「盗贼为什么还在原地，其他人都已经走了」：22:45–22:49 盗贼每 30 秒一次「潜行自己过去」，
                            # 紧跟着又被 P494 锁住原地等（P493 / P494 没有和 P158 一样的潜行豁免），8 分钟没动。会潜行就不锁
                            if _t494 and time.time() - _t494 < _B.P558_MUTUAL_MAX and not _p693_released(m, party) and not _sneak_chase(m, _d, "P494 锁", lp=_ctx.lp):     # P558：900 → 300；P693：队长点名后放行
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                _INF.log_every(m.a, "p494wait", 60, f"[P494] 离队长 {round(_d)} 码，此轮路线没命中危险圈，但 [P493] 已拦过，"
                                          f"锁住不单人追队（已等 {round(time.time() - _t494)} 秒，最多 {_B.P558_MUTUAL_MAX}）")
                                if _wait_group_hunt(m, party, any_mob=True):     # P558
                                    return True
                                idle_chores(m, party, force=True)
                                time.sleep(3)
                                return True
                            if _t494 and time.time() - _t494 > 1800:
                                m._p493_since = None
                    except Exception:   # noqa: BLE001
                        pass
                _p272_start = m.pos
                _ok = _B.goto(m.a, _ctx.lp["x"], _ctx.lp["y"], _ctx.lp["z"], tol=8, timeout=60)        # full route (navmesh)
                # P272：22:59–23:03 防溺水冷却内 goto 立刻返回 False，追队循环每 5 秒重来一次、人 13 分钟没动。
                # 连续 3 次没走成且位置没变：让队长回头接，自己停 10 秒再试
                if not _ok and _lib.dist(m.pos, _p272_start) < 3:
                    m._p272_n = getattr(m, "_p272_n", 0) + 1
                    if m._p272_n >= 3:
                        party.__dict__.setdefault("_pickup_t", {})[m.name] = 0
                        _INF.log_every(m.a, "p272", 60, f"[P272] 追队连续 {m._p272_n} 次没走动（离队长 {round(_d)} 码），"
                                  "等队长回头接")
                        try:     # P959：连续 ≥2 次 unreachable 且离队长 >300 码：追队目标换成队长方向 250 码内、水面段 ≤40 码的点，试走一次（限 120 秒一次）
                            if m._p272_n >= 2 and _d > _CONST.P959_FAR_D and time.time() - getattr(m, "_p959_t", 0) > 120 and not m.st.get("combat"):
                                m._p959_t = time.time()
                                _r = (_B.P959_NEAR_D - 20) / _d
                                _t = (_ctx.lp["x"] + (m.pos[0] - _ctx.lp["x"]) * _r, _ctx.lp["y"] + (m.pos[1] - _ctx.lp["y"]) * _r, _ctx.lp["z"] + (m.pos[2] - _ctx.lp["z"]) * _r)
                                if _lib._p929_wet_len([(_ctx.lp["x"], _ctx.lp["y"], _ctx.lp["z"]), _t], m.map) <= _CONST.P959_WET_MAX:
                                    _INF.log_every(m.a, "p959f", 120, f"[P959] 追队 {m._p272_n} 次 unreachable（离队长 {round(_d)} 码），改去队长方向 {_B.P959_NEAR_D - 20} 码内的点")
                                    _B.goto(m.a, _t[0], _t[1], _t[2], tol=25, timeout=20, max_legs=2)
                        except Exception as ex959f:   # noqa: BLE001
                            _INF.log_every(m.a, "p959ferr", 300, f"[P959] 换追队目标出错：{repr(ex959f)[:80]}")
                        time.sleep(10)
                        # P274：23:12–23:14 队长「[等人]」等 Linyeshtwo、Linyeshtwo 路线被永久卡点 / 防溺水挡住每 8 秒原地重算，
                        # 825 码距离不变、双方互等。让队长回头接（上面）之后仍连续 6 次没走动，自己用炉石回炉石点
                        # 再从那里追队（炉石点比现在离队长近 ≥400 码才用，30 分钟内最多一次，不在战斗中）
                        # P274 ①：23:25 Linyeshtwo 在 Westfall 北岸 Murloc 点（50 码内多个敌对刷新点）原地等 14 分钟被打死。
                        # 脚下 50 码内有 ≥3 个敌对刷新点时不再等满 6 次：3 次没走动、炉石点离队长比现在近就直接炉石
                        try:
                            _hz = _DOM_logistics_bags_bank._hostile_density(m.map, m.pos, 50) >= 3
                        except Exception:   # noqa: BLE001
                            _hz = False
                        if (m._p272_n >= 6 or (_hz and m._p272_n >= 3)) and time.time() - getattr(m, "_p274_t", 0) > 1800 \
                                and not m.st.get("combat") and party.home \
                                and not getattr(party, "_hearth_block", None) \
                                and _lib.dist(party.home, (_ctx.lp["x"], _ctx.lp["y"], _ctx.lp["z"])) < _d - (0 if _hz else 400):
                            m._p274_t = time.time()
                            _lib.log(m.a, f"[P274] 追队连续 {m._p272_n} 次没走动，离队长 {round(_d)} 码，"
                                     f"自己用炉石回 {party.home_name} 再追（炉石点离队长 "
                                     f"{round(_lib.dist(party.home, (_ctx.lp['x'], _ctx.lp['y'], _ctx.lp['z'])))} 码）")
                            try:
                                if getattr(m, "_following", True):
                                    m.a.call("stop_follow")
                                    m._following = False
                                time.sleep(1.5)
                                m.a.call("use_item", item="Hearthstone")
                                time.sleep(13)
                            except Exception as ex:   # noqa: BLE001
                                _lib.log(m.a, "[P274] 炉石出错:", repr(ex)[:80])
                            m._p272_n = 0
                        # P778：Wetlands (-3523,-1985) 台地对 4 人 path unreachable，a3 / a4 在 P272 里空转 15 分钟以上（追到 55 次）、
                        # P622 只写日志。队长位置已被 goto 判定走不到（_gave_up）且连续 ≥6 次没走动时：先试 P530 脱困（炉石 / 追队飞行，
                        # 5 分钟节流），都不行就登记 _stuck_pick（P68，队长不论远近 / 冷却都回头接，上限 PICKUP_MAX_D）
                        try:
                            if m._p272_n >= 6 and _DOM_common_helpers._gave_up((_ctx.lp["x"], _ctx.lp["y"])):
                                if _p530_unstick(m, party, _ctx.lp, _d):
                                    _INF.log_every(m.a, "p778a", 120, f"[P778] 队长位置 ({round(_ctx.lp['x'])},{round(_ctx.lp['y'])}) 走不到，追队 {m._p272_n} 次没走动，已改炉石 / 追队飞行")
                                    m._p272_n = 0
                                else:
                                    party.__dict__.setdefault("_stuck_pick", {})[m.name] = time.time()
                                    party.__dict__.setdefault("_pickup_t", {})[m.name] = 0
                                    _INF.log_every(m.a, "p778b", 120, f"[P778] 队长位置 ({round(_ctx.lp['x'])},{round(_ctx.lp['y'])}) 走不到，追队 {m._p272_n} 次没走动，"
                                              f"炉石 / 飞行都用不了，登记 stuck_pick 让队长回头接（离队长 {round(_d)} 码）")
                        except Exception as ex778:   # noqa: BLE001
                            _INF.log_every(m.a, "p778err", 300, f"[P778] 出错：{repr(ex778)[:80]}")
                else:
                    m._p272_n = 0
            else:
                _B.goto(m.a, _ctx.lp["x"], _ctx.lp["y"], _ctx.lp["z"], tol=6, timeout=15, max_legs=2)   # short catch-up
    else:
        if not idle_chores(m, party):                # 用户 2026-11-24：全队在等（队长等人 / 等跑尸）时，原地做杂事
            town_hop(m, party)                       # 用户 2026-11-22：城镇平地偶尔原地跳一下（观赏用）
    time.sleep(0.8)
    return False


def stand_up(m):
    """P30：吃喝时是坐着的，施法一律 code 62。挪一小步就会站起来（会打断吃喝）。"""
    auras = {a.get("name") if isinstance(a, dict) else str(a) for a in m.st.get("auras", [])}
    if auras & {"Food", "Drink", "Food & Drink"}:
        x, y, z = m.pos
        _B.goto(m.a, x + 1.5, y, z, tol=0.5, timeout=3)
        m.status()


def _spot_crowd(m, p, view=None):
    """P98：classic.db 里 p 点 CROWD_R 码内、除这个点自己（3 码内）以外的敌对怪数（友方按名字排除），刷新点按 5 码格缓存。
    给了 view（从哪里看过去，一般是 m.pos）就只数视角锥里和贴身的怪（_cone_hit）；不给就数整圈（站位安全检查用）。"""
    key = (m.map, round(p[0] / 5), round(p[1] / 5), "lv")    # P769：缓存带等级的原始点，计数时再按 m.level 过滤；key 加 "lv" 避开热更新前的旧格式
    pts = _B._CROWD_PTS.get(key)
    if pts is None:
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT c.position_x, c.position_y, t.Name, MAX(t.MaxLevel, t.MinLevel) FROM creature c JOIN creature_template t ON t.Entry = c.id "
                "WHERE c.map = ? AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ? AND t.MinLevel > 1 "
                # P768：铁炉堡 Ironforge Guard（faction 57）、商人 / 训练师（NpcFlags≠0）、Coldmine Explorer（1216）被当怪，P158 等 123–234 秒；
                # 与 _line_high 同一过滤（友好阵营 + NpcFlags=0）
                f"AND t.NpcFlags = 0 AND t.Faction NOT IN ({','.join(map(str, _B.ALLY_FACTIONS))})",
                (m.map, p[0] - _B.CROWD_R, p[0] + _B.CROWD_R, p[1] - _B.CROWD_R, p[1] + _B.CROWD_R)).fetchall()
            db.close()
        except Exception as ex768:   # noqa: BLE001
            _INF.log_every(m.a, "p768err", 300, f"[P768] _spot_crowd 查询出错：{repr(ex768)[:80]}")
            return 0
        pts = [(x, y, lv or 0) for x, y, nm, lv in rows if 3 < _lib.dist((x, y), p) <= _B.CROWD_R and not _DOM_combat_hunting._friendly_mob(m.map, nm)]
        if len(_B._CROWD_PTS) > 5000:
            _B._CROWD_PTS.clear()
        _B._CROWD_PTS[key] = pts
    # P769：22–23 级队员被铁炉堡外 7–12 级灰怪（Frostmane / Tunnel Rat 等）算成「30 码内 3–4 只」，P158 / P440 / P729 互等 900 秒。
    # 灰怪不主动攻击、一刀一只，不计入扎堆；角色等级未知（0）时不过滤。所有调用入口（选点、P158、P271、P440、P255 的 _near_dense）共用此函数
    lvl769 = getattr(m, "level", 0) or 0
    live = [(x, y) for x, y, lv in pts if not lvl769 or lv > lvl769 - 8]
    if len(live) < len(pts):
        _INF.log_every(m.a, "p769gray", 300, f"[P769] {[round(p[0]), round(p[1])]} {_B.CROWD_R} 码内含灰怪 {len(pts) - len(live)} 只已忽略"
                                         f"（等级 ≤ {lvl769 - 8}，角色 {lvl769} 级）")
    if view is None:
        return len(live)
    o = _DOM_combat_hunting._pull_origin(view, p)
    return sum(1 for q in live if _DOM_common_helpers._cone_hit(o, p, q))


def _line_dense(m, party, a, b, step=40):
    """P126 第 3 条：从 a 到 b 每 step 码查一次 _near_dense，返回 (点, 原因) 或 None。"""
    d = _lib.dist(a, b)
    n = max(1, int(d // step))
    for i in range(1, n + 1):
        k = i / n
        p = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] if len(a) > 2 else 0)
        r = _DOM_combat_hunting._near_dense(m, party, p)
        if not r:
            # P154：路线点 60 码内近期（30 分钟）已有 ≥2 个死亡点（含不同的人）也算危险路段，只用于汇合 / 接人的直线
            try:
                _dn = sum(1 for dd in _danger0.death_spots(m.map) if _lib.dist(p, dd) <= DEATH_CLUSTER_R)
            except Exception:   # noqa: BLE001
                _dn = 0
            if _dn >= DEATH_CLUSTER_N:
                r = f"{DEATH_CLUSTER_R} 码内近期有 {_dn} 个死亡点"
        if r:
            return p, r
    return None


def idle_window(party, secs, why):
    """记下「全队在等」的时间窗（例如队长等掉队的人、等跑尸的人）。估计不到 IDLE_MIN_S 秒的不记。"""
    if party is None or secs < _B.IDLE_MIN_S:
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
        n = _DOM_logistics_bags_bank.open_containers(m)
        if n:
            done.append(f"打开 {n} 个容器")
        inv = m.bag_items()
        if not inv.get("_invalid") and inv.get("slots_free", 99) <= 2 and _B.field_drop_junk(m, why="闲时整理背包"):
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
        _INF.log_every(m.a, "idle_err", 600, f"[闲时] 出错：{repr(ex)[:100]}")
    if done:
        _lib.log(m.a, f"[闲时] {(win[1] if win else '原地等')}（约 {max(0, round(left))} 秒），顺手：{'、'.join(done)}")
    return len(done)


def town_hop(m, party):
    import random
    now = time.time()
    if now < getattr(m, "_hop_next", 0):
        return
    m._hop_next = now + random.uniform(_B.HOP_MIN, _B.HOP_MAX)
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
    h = [x for x in (_B._HIST.get(m.a.n) or []) if now - x["t"] < 8 and x.get("z") is not None]
    if len(h) < 2 or max(x["z"] for x in h) - min(x["z"] for x in h) > 0.6:
        return                                       # 不确定是平地（或刚在爬坡）就不跳
    if not _DOM_logistics_bags_bank._in_town(m):
        return
    r = m.a.call("jump", mode="up")
    if isinstance(r, dict) and r.get("ok"):
        _INF.log_every(m.a, "townhop", 600, "[观赏] 在城镇里原地跳了一下")
        time.sleep(1.2)                              # 等落地


def _nearest_healer(map_id, x, y):
    c = [h for h in _B._SH if h["map"] == map_id]
    return min(c, key=lambda h: _math.dist((h["x"], h["y"]), (x, y))) if c else None


def _p836_swarm(m, party):
    """P836：m 所在位置 P836_SWARM_R 码内、P836_SWARM_S 秒内有「全队打不过」的怪群记录就返回说明，否则 ""。"""
    try:
        import watch as _W836
        return _W836.swarm_active(m, party)
    except Exception:   # noqa: BLE001
        return ""


def _p530_unstick(m, party, lp, d):
    """P530：追队走不动时，自己读炉石（炉石点比现在离队长近 ≥500 码），否则再试一次追队飞行。每 5 分钟最多试一次。"""
    if time.time() - getattr(m, "_p530_try_t", 0) < P530_CHASE_S:
        return False
    m._p530_try_t = time.time()
    try:
        home = getattr(party, "home", None)
        lpp = (lp["x"], lp["y"])
        if home and _lib.dist(home, lpp) < d - 500 and not (getattr(m, "st", {}) or {}).get("combat"):
            if time.time() - getattr(m, "_p530_hearth_t", 0) > 1800:
                m._p530_hearth_t = time.time()
                if getattr(m, "_following", False):
                    m.a.call("stop_follow")
                    m._following = False
                r = m.a.call("use_item", item="Hearthstone")
                ok = not (isinstance(r, dict) and r.get("error"))
                _lib.log(m.a, f"[P530] 追了 5 分钟还离队长 {round(d)} 码，读炉石回 {party.home_name}"
                         f"（离队长 {round(_lib.dist(home, lpp))} 码）：{'读条中' if ok else str(r)[:80]}")
                if ok:
                    time.sleep(13)
                    m.status()
                    return True
        m._chase_fly_at = 0
        if _DOM_common_helpers.chase_fly(m, party, lp, d):
            _lib.log(m.a, f"[P530] 追了 5 分钟还离队长 {round(d)} 码，改追队飞行")
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p530err", 300, f"[P530] 脱困出错：{repr(ex)[:80]}")
    return False


def _p686_xmap(a, b):
    """P686：a、b 任一在地铁地图 369 里且 map 不同时返回 True（两张图的坐标不能比距离）。"""
    return a.map != b.map and 369 in (a.map, b.map)


def _p1011_xmap_note(m, f, tag):
    """P1011：f 和 m 不在同一张地图时写一行限频日志并返回 True（调用处据此不把 f 算进等人 / 拉怪门）；同图返回 False。"""
    try:
        if f.map != m.map:
            _INF.log_every(m.a, f"p1011x:{tag}:{f.name}", 120, f"[P1011] {tag} 不等 {f.name}：他在 map {f.map}，本人在 map {m.map}，"
                                                         f"坐标不可比，不计入（回到同图后自动恢复）")
            return True
    except Exception:   # noqa: BLE001
        pass
    return False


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
        want_m = _DOM_logistics_bags_bank.loot_method_for(party)
        if info.get("loot_method") != want_m:
            m.a.call("set_loot_method", method=want_m)
            _lib.log(m.a, f"拾取方式 {info.get('loot_method')} → {want_m}"
                     f"（{'当前任务要收集怪物掉落，暂时自由拾取' if want_m == 'free_for_all' else '轮流拾取，均衡分配'}）")
        return False
    _lib.log(m.a, f"游戏队长是 {info.get('leader')}，重新组队让 {m.name} 当队长")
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
        m.a.call("set_loot_method", method=_DOM_logistics_bags_bank.loot_method_for(party))
        info = m.a.call("party")
        _lib.log(m.a, f"重新组队完成：队长 {info.get('leader') if isinstance(info, dict) else '?'}")
        party._regroup_n = getattr(party, "_regroup_n", 0) + 1   # → roles & plan are recomputed
    finally:
        party.release(got)
    return True


def _p942_team_siege(party):
    """P942：全队（活着的人）40 码内攻击者按怪 id 去重的合计数，及触发全队撤的原因。
    返回 (合计只数, 原因或 None, 一只攻击者的位置)。原因：合计 ≥P942_SIEGE_N / ≥2 人各被 ≥3 只打 / 已有人倒地且合计 ≥4。
    只是触发条件，不封印任何行为；出错返回 (0, None, None)。"""
    try:
        ids, per, pos = set(), [], None
        for x in party.members:
            if not _DOM_survival_death_retreat._alive(x):
                continue
            mine = {a.get("id") for a in (x.st.get("attacker_details") or [])
                    if (a.get("distance") or 99) <= 40 and a.get("id") and not T.is_bad(a.get("id"))}
            for a in (x.st.get("attacker_details") or []):
                if a.get("id") in mine and pos is None and a.get("pos"):
                    pos = a["pos"]
            ids |= mine
            per.append(len(mine))
        n = len(ids)
        down = any(not _DOM_survival_death_retreat._alive(x) for x in party.members)
        why = None
        if n >= _B.P942_SIEGE_N:
            why = f"全队合计被 {n} 只怪围攻"
        elif sum(1 for v in per if v >= 3) >= 2:
            why = f"≥2 人各被 ≥3 只怪打（合计 {n} 只）"
        elif down and n >= 4:
            why = f"已有队友倒地且仍有 {n} 只怪在打"
        return n, why, pos
    except Exception:   # noqa: BLE001
        return 0, None, None


def _p965_help_gate(m, party, f, ok, ents):
    """P965：队长「过去帮忙」读 P600 同一套闸。入口范围内（队伍最低 <27 级、队友离入口 ≤550 码）且：冲入口模式有效、
    或撤退令有效、或队友 40 码内敌对怪 ≥4 只、或队友所在营地圈 30 分钟已死人且 ≥2 只怪在打 → 返回原因（调用方不过去，让被围的人往队长退）。
    每个队员最多拦 P965_HELP_BLOCK_S 秒（期限），到点返回 None 放回原逻辑；出错返回 None。"""
    try:
        fp = f.st.get("pos")
        if not fp or m.map != 0 or _DOM_common_helpers._min_lvl(party) >= 27 or _lib.dist((fp["x"], fp["y"]), P948_ENT) > P948_RING:
            return None
        now = time.time()
        reason = None
        if _DOM_questing_quests._p960_dash_ep(party):
            reason = "冲入口模式有效，队长也往入口走"
        else:
            ret = getattr(m.a, "_no_attack_until", 0) > now
            try:
                import watch as _W965
                ret = ret or _W965.retreat_active(m)
            except Exception:   # noqa: BLE001
                pass
            q = (fp["x"], fp["y"])
            n = len([o for o in (ents or []) if T.hostile_alive(o) and o.get("pos") and _lib.dist((o["pos"][0], o["pos"][1]), q) <= 40])
            n = max(n, len(ok))
            if ret:
                reason = "撤退令有效"
            elif n >= 4:
                reason = f"{f.name} 40 码内怪 {n} 只"
            elif len(ok) >= 2 and _DOM_survival_death_retreat._camp_hot(m.map, q) >= 1:
                reason = f"营地圈内 30 分钟已死人，{len(ok)} 只怪在打 {f.name}"
        t0d = party.__dict__.setdefault("_p965_help_t0", {})
        if not reason:
            t0d.pop(f.name, None)
            return None
        t0 = t0d.setdefault(f.name, now)
        if now - t0 > _B.P965_HELP_BLOCK_S:
            return None
        return reason
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p965helperr", 300, f"[P965] 过去帮忙判断出错：{repr(ex)[:80]}")
        return None


def _near_strong_spot(party, p, r):
    """P181：p（(x,y[,z]) 或 {'x','y'}）离 30 分钟内登记过的高级/稀有怪出没点 ≤r 码。"""
    try:
        if isinstance(p, dict):
            p = (p["x"], p["y"])
        now = time.time()
        return any(s[1] > now and _lib.dist(s[0], p) <= r for s in getattr(party, "_strong_spots", []))
    except Exception:   # noqa: BLE001
        return False


def too_low(party, level):
    """任务等级比队伍等级低 LOW_GAP 级以上（经验很少，不值得专程跑）。等级未知时不算。"""
    return bool(level) and level <= _DOM_common_helpers.party_level(party) - _B.LOW_GAP


def _cast_wait(self, name, target=None):
    if self.__dict__.get("_evt_block", {}).get(name, 0) > time.time():
        return False
    try:                                         # 2026-11-21：条件明显不满足就不发（不白白失败）
        why = _gate.check(self, name, target)
    except Exception:   # noqa: BLE001
        why = None
    if why == "公共冷却" and name in _B._HEAL_WAIT_GCD:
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
            _INF.log_every(self.a, "approach_err", 600, f"[观察] 走近判断出错：{repr(ex)[:80]}")
    ok = self._raw_cast(name, target)
    if ok:
        try:                                     # P362：_cast_stats 挂在 _M.cast 上，被本函数覆盖后治疗统计一直是 0，改在这里记
            if name in (C.HEALS.get(self.cls) or []) and name != "Power Word: Shield":
                _tg = self
                if target is not None:
                    for _y in _DOM_crafting_sessions._all_members():
                        if str(target) in (_y.name, str(_y.st.get("guid")), str(_y.st.get("id"))):
                            _tg = _y
                            break
                    else:                    # P389：party 接口的 id 和 st 的 guid 对不上，按 heal_party 记下的目标名找
                        _hn = getattr(self, "_last_heal_target", None)
                        _tg = next((_y for _y in _DOM_crafting_sessions._all_members() if _y.name == _hn), self)
                _sp = self.spell(name) or {}
                _stats.record_heal(self, name, _sp.get("id"), _tg.name, _tg.cls, _tg.level, _tg.st.get("hp_pct"))
        except Exception:   # noqa: BLE001
            pass
        try:
            _gate.on_success(self, name)
        except Exception:   # noqa: BLE001
            pass
        s = self.spell(name) or {}
        ct = _DOM_combat_hunting.cast_time(name, s.get("rank"))
        if ct:
            self._cast_busy = time.time() + ct + 0.08  # 队长那边 start_follow 看到就不给他开跟随
            try:                                 # 读条期间拍快照，供「读条被打断」诊断（castdiag）
                _cdiag.cast_and_watch(self, name, ct, target)
            except Exception:   # noqa: BLE001
                time.sleep(max(0.0, self._cast_busy - time.time()))
    return ok


def _emerg_defend(f, party, gen, mate=None):
    t_end = time.time() + EMERG_MAX_S
    try:
        if mate:
            _lib.log(f.a, f"[放手] [P717] {f.name} 在全队办事时 {mate} 被怪打且血量低，放手去治疗 / 协助")
        else:
            _lib.log(f.a, f"[放手] {f.name} 在全队办事时被怪攻击，先还手")
        while time.time() < t_end and not party.stop and _B._EMERG["gen"] == gen and party.hold:
            s = f.status()
            if (s.get("life") or {}).get("state") != "alive":
                break
            if not _DOM_combat_hunting._emerg_attackers(s) and not (mate and _emerg_mate_need(f, party)):   # P717：自己被打或队友被打都继续
                break
            if not _B.common_tick(f, party):
                time.sleep(0.5)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(f.a, "emerg_err", 300, f"[放手] 出错：{repr(ex)[:100]}")
    finally:
        _B._EMERG["busy"].discard(f.name)
        _B._EMERG["cnt"][f.name] = 0


def _p693_released(m, party):
    """P693：队长刚点名 [P530]「不再等」我（180 秒内）→ True，P493 / P494 / P440 不再原地等，交给 _p530_unstick（读炉石 / 追队飞行）。
    P799：我没有飞行 / 炉石出口时不放行（放行只会变成单人步行穿怪），继续原地等队长来接。"""
    try:
        t = (party.__dict__.get("_p530_gone") or {}).get(m.name, 0)
        if time.time() - t < 180:
            _lp799 = party.leader.st.get("pos")
            if _lp799 and not _DOM_common_helpers._p799_has_exit(m, party, (_lp799["x"], _lp799["y"]), _lib.dist(m.pos, (_lp799["x"], _lp799["y"]))) \
                    and time.time() - t < P799_WAIT_MAX:
                _INF.log_every(m.a, "p799rel", 120, f"[P799] 队长点名不再等我，但我没有飞行 / 炉石出口（离队长 {round(_lib.dist(m.pos, (_lp799['x'], _lp799['y'])))} 码），"
                                               f"不放行步行，继续原地等队长来接")
                return False
            if time.time() - getattr(m, "_p693_rel_t", 0) > 300:
                m._p693_rel_t = time.time()
                m._p530_try_t = 0                      # 解除 _p530_unstick 的 5 分钟节流，放行后立刻试
                _lib.log(m.a, "[P693] 队长已点名 [P530] 不再等我，放行：不再原地等，改读炉石 / 追队飞行")
            return True
    except Exception:   # noqa: BLE001
        pass
    return False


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
            _INF.log_every(m.a, f"p711ban:{f.name}", 120, f"[P711] 去接 {f.name}（{round(_lib.dist(m.pos, fp))} 码，{tag}）被高等级区打回 ≥{P711_BOUNCE_N} 次，"
                                                      f"{round(ban[f.name] - now)} 秒内不再发同一条接人路线，队长留下刷怪，{f.name} 自己飞 / 炉石 / 走安全路线")
            if _p558_wait(m, party, f"P711 {f.name}") == "hunt":
                return True
            time.sleep(3)
            return True
        party._p711_fetch_t = now        # 供 _high_zone_guard 判断打回是不是这次接人引起的
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p711err", 300, f"[P711] 出错：{repr(ex)[:80]}")
    return False


def common_tick_assist(m, party):  # common_tick 第 9 段（原语句 25–29），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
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
            _INF.log_every(m.a, "p657assist", 20, f"[P657] 撤退令有效（{_W657.retreat_source(m)}），不协助队友")
    except Exception:   # noqa: BLE001
        _ret657 = False
    # P964：22:25:06 虚弱期的队长「协助 Linyeshtwo：攻击 Young Fleshripper」、22:17:42 起「过去帮忙」后被打死。虚弱期且身上没怪时整段协助关闭
    # （近处 / 赶过去两支都含）；期限＝虚弱结束（res_sick_left 到 0）自动解除；被怪盯上走上面的撤退分支，不受影响
    _sick964 = _DOM_survival_death_retreat._p964_sick_idle(m)
    if _sick964:
        _INF.log_every(m.a, "p964assist", 60, f"[P964] 复活虚弱还剩 {round(_DOM_common_helpers.res_sick_left(m))} 秒，身上没怪，不协助队友（不走近、不赶过去）")
    if not _sick964 and not _ret657 and not _ctx.near_att and _ctx.st.get("hp_pct", 100) >= 25 and (not _DOM_survival_death_retreat._camp_hot(0, (m.pos[0], m.pos[1])) or _DOM_combat_hunting._p557_mate_pinned(m, party) or (_p948_stay_on(party) and _p948_scope(m, party))):   # P948：入口营清路时 P447 关闭，改向坦克靠拢；P447：营地危险区内不协助（同 P314）；P557：队友被打且全队打得过时例外
        # 用户 2026-11-21「进战延迟非常高」：原来按队伍名单顺序找第一个在战斗的队友，治疗被围也要排在后面；
        # 现在先帮治疗 / 血少 / 被多只打的人，同等时帮离我近的
        def _need(x):
            n_att = len([a for a in x.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 40])
            xp = x.st.get("pos")
            d = _lib.dist(m.pos, (xp["x"], xp["y"])) if xp else 999
            return (-(2 if x.cls == "priest" else 0) - n_att - (1 if (x.st.get("hp_pct") or 100) < 50 else 0), d)
        _cc = party.__dict__.get("cc", {}) if party is not None else {}
        for x in sorted(party.members, key=_need):
            if x is m or not x.st.get("combat"):
                continue
            if x.map != m.map:      # P968：队友在别的地图（如队长在副本 map 36），两张图的坐标不能比距离，不协助、不算「离怪 N 码」
                _INF.log_every(m.a, "p968assist", 120, f"[P968] 协助 {x.name}：他在 map {x.map}，本人在 map {m.map}，不同图不协助（队友回到同图后自动恢复）")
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
            if _DOM_logistics_bags_bank._p450_zone_block(m, party, atts, a):
                continue
            # P995：12-02 10:50 a5 在岸上协助坦克打水里的 Bluegill 下水，30 分钟内溺水 2 次（那片水道不在湖框里，P480 没拦）。
            # 自己在岸上、目标在游过时记下水面的水里（T.mob_in_water 已认这些水域），不去协助
            if a.get("pos") and not (m.st or {}).get("swimming") and T.mob_in_water(m.map, a["pos"]) \
                    and not T.in_wet_nogo(m.map, a["pos"]):
                _INF.log_every(m.a, "p995assist", 30, f"[P995] {x.name} 在打的 {a.get('name')} 在水里"
                                                 f"（z{round(a['pos'][2], 1) if len(a['pos']) > 2 and a['pos'][2] is not None else '?'}），我在岸上，不下水协助")
                continue
            # P480：目标怪在 Lake Everstill 湖框里、自己不在框内时不赶过去协助（22:29:54 在湖框内协助战斗，游泳 41 秒、呼吸 62%）
            if a.get("pos") and (T.in_wet_nogo(m.map, a["pos"]) or T.mob_in_water(m.map, a["pos"])) and not T.in_wet_nogo(m.map, m.pos):
                _INF.log_every(m.a, "p480assist", 60, f"[P480] {x.name} 在湖框内被 {a.get('name')} 打，不下水协助")
                continue
            if _DOM_common_helpers._strong_mob(party, a):
                _DOM_common_helpers._note_strong_alert(party, a.get("pos"), a.get("name") or "")   # P178
                # P121：16:51:31 牧师「协助 Linyeshone：攻击 Foe Reaper 4000」后被围死。高级/稀有怪不协助
                _INF.log_every(m.a, f"nohelp:{a.get('id')}", 30, f"[撤退] {x.name} 在被 {a.get('name')} 打（高级/稀有），不协助")
                continue
            # P194：协助的目标在高级/稀有怪（Dust Devil）出没点 STRONG_SPOT_R 码内，且自己没被它打，就不过去
            # （14:34 协助 Linyeshfour / Linyeshfive 打 Young Fleshripper / Goretusk 把人带进游荡圈，14:35 / 14:36 连死 2 人）
            # 用户 2026-11-23：我已经在被打的队友 45 码内（同一片怪里）还不协助，等于看着队友死（Redridge 14:38 起多次）；
            # 这条只拦「从远处过去会把自己带进出没圈」的协助
            if a.get("pos") and _near_strong_spot(party, a["pos"], _B.STRONG_SPOT_R) and _lib.dist(m.pos, a["pos"]) > 45 \
                    and not any(b.get("id") == a.get("id") for b in _ctx.st.get("attacker_details") or []) \
                    and not _DOM_combat_hunting._p557_mate_pinned(m, party):     # P557：全队打得过眼前的怪就协助，不看出没点距离
                _INF.log_every(m.a, f"nohelpspot:{a.get('id')}", 30,
                          f"[P194] {x.name} 在打 {a.get('name')}，位置在高级/稀有怪出没点 {_B.STRONG_SPOT_R} 码内，不协助")
                continue
            if a.get("pos") and _lib.dist(m.pos, a["pos"]) <= 45:
                _lib.log(m.a, f"协助 {x.name}：攻击 {a.get('name')}")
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
            _far_r = _B.ASSIST_FAR_R if len(atts) > 1 or _ctx.st.get("hp_pct", 100) < 80 else ASSIST_FAR_SOLO_R
            # P956：18:18 单怪 + 血 ≥80% 走 100 码半径，刚复活的战士从 98 码赶去，进了 60 分钟内已死过人的怪群，37 秒后死。
            # 目标 150 码内 60 分钟已死 ≥2 人次，或队伍最低 <27 级且怪等级 ≥队伍最低 −1 时，半径收回 ASSIST_FAR_R；
            # 期限：死亡登记 60 分钟自然过期；等级条件队伍最低到 27 级自动失效。出错只记日志，不改半径。
            if _far_r > _B.ASSIST_FAR_R and a.get("pos"):
                try:
                    _why956 = None
                    if _DOM_common_helpers._recent_deaths_near(a["pos"][0], a["pos"][1], 3600, 150) >= 2:
                        _why956 = "目标 150 码内 60 分钟已死 ≥2 人次"
                    else:
                        _ml956 = _DOM_common_helpers._min_lvl(party) or 99
                        if _ml956 < 27 and (a.get("level") or 0) >= _ml956 - 1:
                            _why956 = f"队伍最低 {_ml956} 级 <27，怪 {a.get('level')} 级"
                    if _why956:
                        _far_r = _B.ASSIST_FAR_R
                        _INF.log_every(m.a, "p956", 60, f"[P956] 协助 {x.name}：{a.get('name')} 离我 {round(_lib.dist(m.pos, a['pos']))} 码，{_why956}，半径收回 {_B.ASSIST_FAR_R}")
                except Exception as ex956:   # noqa: BLE001
                    _INF.log_every(m.a, "p956err", 600, f"[P956] 协助半径检查出错：{repr(ex956)[:80]}")
            if x is party.leader and a.get("pos") and not m.st.get("swimming") \
                    and not _DOM_survival_death_retreat._in_camp_zone(m.map, a["pos"]) \
                    and _lib.dist(m.pos, a["pos"]) <= _far_r and time.time() - getattr(m, "_farassist_t", 0) > 15:
                m._farassist_t = time.time()
                _lib.log(m.a, f"协助 {x.name}：他被 {a.get('name')} 打，离我 {round(_lib.dist(m.pos, a['pos']))} 码，赶过去")
                if getattr(m, "_following", False):
                    m.a.call("stop_follow")
                    m._following = False
                try:
                    _B.goto(m.a, a["pos"][0], a["pos"][1], a["pos"][2] if len(a["pos"]) > 2 else m.pos[2],
                         tol=25, timeout=40, max_legs=3)
                except Exception:   # noqa: BLE001
                    pass
                return True
    return False


def common_tick_buffs(m, party):  # common_tick 第 13 段（原语句 47–50），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
    m.events()
    S.keep_aura(m)
    S.buff_party(m, party)
    S.conjure_and_share(m, party)
    return False



# ---------------- Party 的方法（从 brain.Party 纯搬迁，类里留同名转发）----------------


# ---------- group orchestration ----------
def Party_grab_followers(self):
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
            if lp and f.map == 0 and _lib.dist(f.pos, (lp["x"], lp["y"])) >= 1500:
                _fd = _lib.dist(f.pos, (lp["x"], lp["y"]))
                _DOM_common_helpers._p545_hearth(f, self, lp, _fd)
                # P622：13:48:38 P158 才等 169 秒的盗贼 / 牧师被「全队办事」接管，改成步行 3480 码。
                # 离队长 ≥1500 码、仍在 P158 等待中的人，接管时先飞 / 炉石，不步行
                _w = getattr(f, "_p622_wait", None)
                if _w and time.time() - _w[1] < 30 and (f.st.get("life") or {}).get("state", "alive") == "alive" \
                        and not f.st.get("combat") and not f.st.get("flying"):
                    _fd2 = _lib.dist(f.pos, (lp["x"], lp["y"]))
                    if _fd2 >= 1500 and not (_DOM_common_helpers.chase_fly(f, self, lp, _fd2) or _DOM_common_helpers._p545_hearth(f, self, lp, _fd2, force=True)):
                        _INF.log_every(f.a, "p622grab", 120, f"[P622] 全队办事接管时 {f.name} 还在 P158 等待（已等 {round(time.time() - _w[0])} 秒，"
                                                        f"离队长 {round(_fd2)} 码），飞行 / 炉石都用不了")
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(self.leader.a, "p545g_err", 300, f"[P545] 接管时检查出错：{repr(ex)[:80]}")
    try:                                   # P924：全队办事（炉石等）接管时先让水里的人上岸
        _B._p924_ashore_first(self, got)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(self.leader.a, "p924g_err", 300, f"[P924] 接管时上岸出错：{repr(ex)[:80]}")
    return got


def Party_release(self, got):
    for f in self.followers:
        f.yield_now = False
        f.a._cancel = False
    for f in got:
        f.lock.release()
    self.hold = False


def Party__follow_all(self):
    """每个活着的队员都对队长开服务器跟随。返回开成功的人。"""
    ld, out = self.leader, []
    for f in self.followers:
        if not self._alive(f):
            continue
        try:      # P966 D：复活虚弱期的人不被长途赶路点名跟随（23:03:35 被点名后追队死；队长只点名健康的人，凑齐后在医者处带上）
            if _DOM_common_helpers.res_sick_left(f) > 0 or getattr(f, "_post_res", False):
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


def Party__unfollow_all(self):
    for f in self.followers:
        f.a._follow_watch = False
        if getattr(f, "_following", False):
            try:
                f.a.call("stop_follow")
            except Exception:   # noqa: BLE001
                pass
            f._following = False


def Party_gather(self, pos, tol=5):
    """Everyone walks to pos in parallel.
    长途（>150 码）：队员跟随队长、队长跑图，有人进战斗就全体解除跟随一起打（_follow_travel）。
    原 P31 是队长分段走、每段等全队跟到 30 码内再走，
    不再各走各的拉开 40–50 码（B 队 route_step 46 两次团灭）。"""
    ld = self.leader
    try:
        far = self.hold and len(self.members) > 1 and pos and _lib.dist(ld.pos, pos) > 150
    except Exception:   # noqa: BLE001
        far = False
    # P438：15:21 从铁炉堡一侧直接步行 3930 码去暴风城一侧，穿进 Searing Gorge（47–48 级）死 3 人。
    # 暴风城一侧 ↔ 铁炉堡一侧之间的长途不步行（要坐地铁 / 飞行）：地铁推迟、被停用或失败时，原地等而不是直走
    try:
        import tram as _tram_g
        if far and _tram_g.TRAM_ENABLED and ld.map == 0 and _lib.dist(ld.pos, pos) > 1500:
            _s1, _s2 = _tram_g.side(ld.pos), _tram_g.side(pos)
            if _s1 and _s2 and _s1 != _s2:
                _INF.log_every(ld.a, "p438xside", 300, f"[P438] 目的地在{'暴风城' if _s2 == 'SW' else '铁炉堡'}一侧"
                          f"（{round(_lib.dist(ld.pos, pos))} 码），不步行跨山，等地铁 / 飞行")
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
                _INF.log_every(ld.a, "p346wait", 120, f"[P346] {'/'.join(f.name for f in _gh)} 是死亡/灵魂，队长不出发长途行程，"
                                                 f"原地等他们复活（最多 {_B.GHOST_WAIT_S} 秒）")
                while time.time() - _t0 < _B.GHOST_WAIT_S:
                    time.sleep(5)
                    ld.status()
                    if (ld.st.get("combat") or getattr(self, "_retreat", None) and time.time() < self._retreat[0]
                            or (ld.st.get("life") or {}).get("state") not in (None, "alive")):
                        break
                    if len([f for f in self.followers
                            if (f.st.get("life") or {}).get("state") in ("dead", "ghost", "spirit")]) < 2:
                        break
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(ld.a, "p346err", 300, f"[P346] 等灵魂出错：{repr(ex)[:80]}")
        # P51 重开：有队员离队长 >400 码时不开始新的长途行程，队长先回头接他（每人 10 分钟最多一次，
        # 接不到就照常出发）。B 只有两个人，法师掉队 424–1039 码时等于半个队伍没在打
        try:
            _sp = getattr(self, "_stuck_pick", {})          # P68：困住的队员不管多远都回头接
            lost = [f for f in self.followers if f.st.get("pos")
                    and (_lib.dist(ld.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 400
                         or time.time() - _sp.get(f.name, 0) < 900)]
        except Exception:   # noqa: BLE001
            lost = []
        pick = self.__dict__.setdefault("_pickup_t", {})
        try:       # P679：回头接人期间全队被 grab_followers 冻住（P158 的 240 秒不在数），先接最近的一个，其余留给队员自己追
            lost.sort(key=lambda _f: _lib.dist(ld.pos, (_f.st["pos"]["x"], _f.st["pos"]["y"])))
        except Exception:   # noqa: BLE001
            pass
        _n679 = 0
        for f in lost:
            if time.time() - pick.get(f.name, 0) < 600:
                continue
            _noexit799 = False
            try:   # P679：一次行程只回头接一个，且 >600 码的不接（困住的除外），其余队员自己追
                _d679 = _lib.dist(ld.pos, (f.st["pos"]["x"], f.st["pos"]["y"]))
                # P799：没有飞行 / 炉石出口的人（≤P767_FETCH_MAX 码）不适用「>600 码不回头接」：他自己追只能步行穿怪
                if _d679 > 600 and _d679 <= _B.P767_FETCH_MAX:
                    _noexit799 = not _DOM_common_helpers._p799_has_exit(f, self, (ld.pos[0], ld.pos[1]), _d679)
                    if _noexit799:
                        _INF.log_every(ld.a, f"p799pick:{f.name}", 120, f"[P799] {f.name} 离队长 {round(_d679)} 码、没有飞行 / 炉石出口，P679 不跳过，回头接他")
                if _n679 >= 1 or (_d679 > 600 and not _noexit799 and time.time() - _sp.get(f.name, 0) >= 900):
                    _INF.log_every(ld.a, f"p679skip:{f.name}", 120, f"[P679] {f.name} 离队长 {round(_d679)} 码，"
                              f"{'本趟已回头接过一个' if _n679 >= 1 else '>600 码不回头接'}，让他自己追")
                    continue
            except Exception:   # noqa: BLE001
                pass
            # 用户 2026-11-25「改成潜行者自己潜行出来汇合」：13:53 Linyeshthree 在灯塔边（北岸 Murloc 营旁，今天团灭 3 次）
            # 等接，队长带全队回头往营地走。会潜行的盗贼（没被困住）自己潜行出来，队长不回头
            if _B._can_sneak(f) and time.time() - _sp.get(f.name, 0) >= 900:
                _INF.log_every(ld.a, f"sneakpick:{f.name}", 300, f"{f.name} 离队长 "
                          f"{round(_lib.dist(ld.pos, (f.st['pos']['x'], f.st['pos']['y'])))} 码，是盗贼，让他自己潜行过来，队长不回头接")
                continue
            pick[f.name] = time.time()
            fp = f.st["pos"]
            # P282：23:46–23:54 路线 177（2000+ 码）下队员在 Elwynn 侧离队长 1650–1935 码，队长反复「先回头接他」
            # 往危险路线走、13 分钟没离开 Westfall。>1500 码不回头接（队员自己飞行 / 炉石追队，P280 / P274），照常出发
            if _lib.dist(ld.pos, (fp["x"], fp["y"])) > _B.PICKUP_MAX_D and time.time() - _sp.get(f.name, 0) >= 900 \
                    and not (_lib.dist(ld.pos, (fp["x"], fp["y"])) <= _B.P767_FETCH_MAX and _noexit799):   # P799：无出口的人 ≤2200 码仍接
                _lib.log(ld.a, f"{f.name} 离队长 {round(_lib.dist(ld.pos, (fp['x'], fp['y'])))} 码，太远不回头接"
                          f"（>{_B.PICKUP_MAX_D}），让他自己飞行 / 炉石追，队长照常出发")
                continue
            _lib.log(ld.a, f"{f.name} 离队长 {round(_lib.dist(ld.pos, (fp['x'], fp['y'])))} 码，先回头接他再出发")
            _d678 = _lib.dist(ld.pos, (fp["x"], fp["y"]))
            _n679 += 1
            try:   # P679：goto 的 timeout 是每段的，实测一人走 534 秒。放线程里，90 秒没近 100 码就取消，最长 180 秒
                _t679 = threading.Thread(target=lambda: _B.goto(ld.a, fp["x"], fp["y"], fp["z"], tol=20, timeout=240), daemon=True)
                _s679 = time.time()
                _t679.start()
                while _t679.is_alive() and time.time() - _s679 < 180:
                    _t679.join(5)
                    if _t679.is_alive() and time.time() - _s679 >= 90:
                        ld.status()
                        _fn = f.st.get("pos") or fp
                        if _d678 - _lib.dist(ld.pos, (_fn["x"], _fn["y"])) < 100:
                            _lib.log(ld.a, f"[P679] 回头接 {f.name} 90 秒没近 100 码（{round(_d678)} → "
                                      f"{round(_lib.dist(ld.pos, (_fn['x'], _fn['y'])))}），放弃")
                            break
                if _t679.is_alive():
                    ld.a._cancel = True
                    _t679.join(10)
                    ld.a._cancel = False
                    _INF.log_every(ld.a, "p679cut", 60, f"[P679] 回头接 {f.name} 超时（{round(time.time() - _s679)} 秒），取消，照常出发")
            except Exception as ex679:   # noqa: BLE001
                ld.a._cancel = False
                _INF.log_every(ld.a, "p679err", 300, f"[P679] 回头接人出错：{repr(ex679)[:80]}")
            ld.status()
            try:       # P678：记下回头接人前后的距离，复查「先回头接他」有没有真往回走
                _fp2 = f.st.get("pos") or fp
                _lib.log(ld.a, f"[P678] 回头接 {f.name}：队长 {[round(v) for v in ld.pos[:2]]}，他 "
                          f"{[round(_fp2['x']), round(_fp2['y'])]}，距离 {round(_d678)} → "
                          f"{round(_lib.dist(ld.pos, (_fp2['x'], _fp2['y'])))} 码")
            except Exception:   # noqa: BLE001
                pass
        # P556：跟随赶路（_follow_travel）和下面的各自直走原来都不查路线穿不穿湖框；穿湖的行程不出发，
        # 交回调用方换目标（同 _route_hazard 的统一检查，只看湖框，营地按战力另判）
        try:
            _hz556 = _DOM_common_helpers._route_hazard(ld, pos, ignore_camps=True)
            if _hz556 and "湖框" in _hz556:
                _INF.log_every(ld.a, "p556ft", 120, f"[P556] 全队去 {[round(v) for v in pos[:2]]} 的路线穿湖框（{_hz556}），这趟不出发")
                return
        except Exception as ex556:   # noqa: BLE001
            _INF.log_every(ld.a, "p556fterr", 600, f"[P556] 行程路线查湖出错：{repr(ex556)[:80]}")
        _g489 = time.time()
        try:
            self._follow_travel(pos)
        finally:
            self._unfollow_all()
        if not self._alive(ld):
            return                                   # P163：队长阵亡，残余队员不各自直走去目的地
        if self._trip_aborted(_g489):                # P489：撤退后不交回「各自直走」，原目的地不再单走
            _lib.log(ld.a, f"[P489] 赶路途中全队撤退过（{self._trip_abort[1]}），取消这趟行程，不各自直走去 {[round(v) for v in pos[:2]]}")
            return
    ts = [threading.Thread(target=_DOM_movement_travel._goto_then_ashore, args=(m, pos, tol),    # P616：goto 因水里停下后继续上岸到出水
                           daemon=True) for m in self.members
          if (m.st.get("life") or {}).get("state", "alive") == "alive"]    # P76：灵魂不跟着全队走
    [t.start() for t in ts]
    deadline = time.time() + 150             # never wait forever for a stuck member
    for t in ts:
        t.join(max(0, deadline - time.time()))

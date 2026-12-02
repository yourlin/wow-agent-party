"""common / helpers：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401
import domains.common.constants as _CONST
import domains._infra as _INF
import domains.survival.water as _SVW
import json
import json as _json
import lib as _lib
import math as _math
import os as _os
import power as _power
import tactics as T
import threading
import time
import domains.combat.hunting as _DOM_combat_hunting  # noqa: E402  跨领域依赖
import domains.crafting.sessions as _DOM_crafting_sessions  # noqa: E402  跨领域依赖
import domains.logistics.bags_bank as _DOM_logistics_bags_bank  # noqa: E402  跨领域依赖
import domains.movement.travel as _DOM_movement_travel  # noqa: E402  跨领域依赖
import domains.party.regroup as _DOM_party_regroup  # noqa: E402  跨领域依赖
import domains.questing.quests as _DOM_questing_quests  # noqa: E402  跨领域依赖
import domains.survival.death_retreat as _DOM_survival_death_retreat  # noqa: E402  跨领域依赖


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
        if "Resurrection Sickness" not in names and _B.RES_SICK_SPELL not in ids \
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
                if _now992 - _ab992[1] < _B.P992_ABSENT_S:
                    try:
                        _INF.log_every(mem.a, "p992", 30, f"[P992] 状态里没读到复活虚弱光环（已连续 {round(_now992 - _ab992[1])} 秒），"
                                                     f"虚弱还剩 {round(left)} 秒，不清零，缺失满 {_B.P992_ABSENT_S} 秒才算结束")
                    except Exception:   # noqa: BLE001
                        pass
                    return left
            except Exception:   # noqa: BLE001
                pass
            mem._res_sick_until = 0
            return 0
        elif "Resurrection Sickness" in names or _B.RES_SICK_SPELL in ids:
            mem._p992_absent = None          # P992：光环读到了，缺失计时作废
    return left


def party_level(party):
    """队伍等级：取平均值向下取整，不再只看最低的人（一个人低 1 级会把全队 10 级任务都判成太高）。"""
    lv = [x.level for x in party.members if x.level]   # 断线时 status 的 level 是 None（15:27 全服掉线后队长卡死在这里）
    return int(sum(lv) / len(lv)) if lv else 1


def _flee_mob(party, e, gap=None):
    """P190：e（attacker_details / look 实体）是打不过的高级怪：等级 ≥ 队伍最低 +STRONG_FLEE_GAP，或稀有/精英。"""
    if not e:
        return False
    name = e.get("name") or ""
    lv = e.get("level") or (_B._mob_min(name) if name else 0) or 0
    mn = _min_lvl(party)
    # 主会话 2026-11-26 23:06：同 _strong_mob，比队伍低 ELITE_WEAK_GAP 级以上的普通精英（Defias Henchman 15 级）不触发全队撤
    if name and lv and mn and lv <= mn - _B.ELITE_WEAK_GAP and name in _B._elite_only():
        if _DOM_survival_death_retreat._p845_elite_danger(party, e):      # P845：这里没有 ents，只按等级接近判（簇判断在 _strong_mob / _p722_weak）
            return True
        return False
    if name and _B._rare_mob(name):
        return True
    return bool(lv and mn and lv >= mn + (_B.STRONG_FLEE_GAP if gap is None else gap))


def maybe_hearth(m, party, dest, hearth_ok=True):
    """Hearth the whole party home if dest is near the inn and far from here.
    P382：hearth_ok=False 时只飞行 / 坐地铁，不读炉石（交任务点离炉石点仍 >FAR_TURNIN 时，读了炉石也走不到，白白换了地方）。"""
    if _DOM_movement_travel.maybe_fly(m, party, dest):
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
                and _lib.dist(m.pos, _w[1]) > _B.FLY_MIN_SAVE and _DOM_movement_travel.maybe_fly(m, party, _w[1]):
            _lib.log(m.a, f"[地铁] 先飞到地铁口附近（离入口 {round(_lib.dist(m.pos, _w[1]))} 码）")
            return True
        _t766 = time.time()
        if _tram.maybe_tram(m, party, dest):
            if time.time() - _t766 > 30:      # P766：真坐了一趟（集合 / 坐车 / 出站要几分钟），记下出站时间，at_npc 刚下车的 goto 失败不当「无陆路」
                party._p766_tram_t = time.time()
                for _x in list(getattr(party, "members", None) or [m]):
                    _x._p765_tram = time.time()    # P765：坐完地铁，各人下一轮 common_tick 去附近药水商人补药水
            return True
    except Exception as ex:   # noqa: BLE001
        _lib.log(m.a, f"[地铁] 出错：{repr(ex)[:100]}")
    if not hearth_ok:
        return False
    try:                                        # P531：队长阵亡 / 灵魂时也不全队读炉石
        if party.leader and not party._alive(party.leader):
            _INF.log_every(m.a, "p531_ldh", 120, "[P531] 队长阵亡 / 灵魂，不读炉石")
            return False
    except Exception:   # noqa: BLE001
        pass
    if not party.home or time.time() - party.hearth_at < _CONST.HEARTH_CD:
        return False
    if getattr(party, "_hearth_block", None):
        # 用户 2026-11-20「不能因为使用炉石再回其他地方了」：B 转场中炉石还绑在别处（Thelsamar），一律不用炉石
        _INF.log_every(m.a, "hearthblock", 600, f"[炉石] {party._hearth_block}，先不用炉石")
        return False
    saved = _lib.dist(m.pos, dest) * (getattr(party, "_walk_slow", 1.0) or 1.0) - _lib.dist(party.home, dest)   # P96
    if saved < _B.HEARTH_MIN_TRIP:                 # only when it shortens the trip by ≥HEARTH_MIN_TRIP yd
        return False
    # P112：14:30 「[赶路太慢]」按「剩余 480 码 × 慢 17.1 倍 − 炉石后 1014 码」算出少走 7220 码，炉石后反而更远。
    # 慢倍数只用来判断走路成本够不够高；炉石点本身必须比现在离目标近 ≥HEARTH_GAIN_MIN 码（两边都是直线距离）
    d_here, d_home = _lib.dist(m.pos, dest), _lib.dist(party.home, dest)
    if d_home > d_here - _B.HEARTH_GAIN_MIN:
        _INF.log_every(m.a, "hearth_farther", 600, f"炉石点离目标 {round(d_home)} 码，现在离目标 {round(d_here)} 码，"
                  f"炉石不会更近（要近 ≥{_B.HEARTH_GAIN_MIN} 码），不用炉石")
        return False
    if party.home_name in _B.CAPITAL_INNS and _lib.dist(party.home, dest) > 400:
        # P60 / P61 第 3 条：炉石绑在主城时，只有目的地就在城里才用（14:39 炉石进城后什么也没做）
        _INF.log_every(m.a, "hearth_capital", 1800, f"炉石绑在主城 {party.home_name}，目的地不在城里，不用炉石")
        return False
    if any(x.st.get("combat") for x in party.members):
        # P77：B 21:23 两人炉石都被打断（kpi Hearthstone interrupted 各 1）：战斗中不读炉石
        _INF.log_every(m.a, "hearth_combat", 120, "有队员在战斗，先不读炉石")
        return False
    _lib.log(m.a, f"全队使用炉石回 {party.home_name}（少走约 {round(saved)} 码；现在离目标 {round(d_here)} 码，"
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
        _DOM_movement_travel._rehearth(party)
        _DOM_movement_travel._mark_hearth(party)
    finally:
        party.release(got)
    return True


def _gave_up(pos):
    """P67：lib.goto 对这个目的地已经「15 分钟内 ≥3 次 path unreachable，放弃这次行程」。"""
    try:
        return _lib.unreach_hits(pos[0], pos[1]) >= _lib.UNREACH_N     # P750：30 码内合计（原来只数同一 10 码格）
    except Exception:   # noqa: BLE001
        return False


def _p665_single_go(m, party, st=None):
    """P665：06:13 a2（战士）被 1 只 19 级 Redridge Mystic 打，P557 判「打得过」，但 P598 / P314「先走出方框，20 秒不还手」，背身被打死。
    正在打 m 的怪（10 码内）只有 1 只、不是高级 / 稀有、power.assess 判 go 时返回 True（调用方放行就地还手）。≥2 只或出错返回 False。"""
    try:
        st = st if st is not None else m.st
        atts = [x for x in (st.get("attacker_details") or []) if (x.get("distance") or 99) <= 10]
        if not atts or party is None:
            return False
        if _DOM_combat_hunting._p970_hot(m, m.pos[:2], "P665 "):      # P970：同圈 60 分钟 ≥2 人次死亡，不放行
            return False
        # P723：多只低威胁怪（≤ 队伍最低 −3 级且战力 ≥3 倍）围着打也放行就地还手；营地圈内已死 1 人也不拦。其它情况仍要求单只
        _multi723 = len({x.get("id") for x in atts}) != 1
        _lt723 = False
        if _multi723 or _DOM_survival_death_retreat._camp_hot(m.map, m.pos[:2]) >= 1:
            _ents723 = _DOM_combat_hunting._seen_ents(m)
            _byid723 = {x.get("id"): x for x in _ents723}
            _pa723 = _power.assess(m, party, _byid723.get(atts[0].get("id")) or atts[0], _ents723)
            _lt723 = _DOM_combat_hunting._p723_lowthreat(m, party, _pa723, _ents723, [m.pos[:2]])
        if _multi723 and not _lt723:
            return False
        # P699：13:38 a1 在营地圈内 P665 放行还手，35 秒后被 4 只围死；13:47 / 13:54 撤退令内、离队友 >100 码还手也死。
        # 营地热点圈（_camp_hot ≥1，含 freeze / 动态圈）、撤退令 / 撤退点未到（同 P657）、离最近活队友 >100 码：这是撤退，不放行
        try:
            _p = m.pos[:2]
            _why699 = None
            if _DOM_survival_death_retreat._camp_hot(m.map, _p) >= 1 and not _lt723:     # P723：低威胁怪不按「圈内已死人」拦
                _why699 = "营地圈内 30 分钟已有死亡"
            else:
                import watch as _W699
                if _W699.retreat_active(m):
                    _why699 = "撤退令有效"
                else:
                    _mates = [_lib.dist(_p, x.pos[:2]) for x in party.members
                              if x is not m and x.pos and (x.st.get("life") or {}).get("state", "alive") == "alive"]
                    if _mates and min(_mates) > 100:
                        _why699 = "离最近队友 %d 码" % min(_mates)
            if _why699:
                _INF.log_every(m.a, "p699", 30, f"[P699] 单怪不放行就地还手：{_why699}，走撤退")
                return False
        except Exception as ex699:   # noqa: BLE001
            _INF.log_every(m.a, "p699err", 300, f"[P699] 判断出错：{repr(ex699)[:80]}")
        ents = _DOM_combat_hunting._seen_ents(m)
        if any(_strong_mob(party, _a723, ents) for _a723 in atts):
            return False
        e = next((x for x in ents if x.get("id") == atts[0].get("id")), None) or atts[0]
        pa = _power.assess(m, party, e, ents)
        if pa["act"] == "go" and (len(pa["mobs"]) <= 1 or _lt723):
            _INF.log_every(m.a, "p665", 30, f"[P665] 单怪可打，放行就地还手：{pa['txt']}")
            return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p665err", 300, f"[P665] 判断出错：{repr(ex)[:80]}")
    return False


def _note_strong_alert(party, mob_pos, name=""):
    """P178：记下「高级/稀有怪在打队员」：10 分钟内不分头打怪，出没位置 30 分钟内当回避中心（见 _avoid_death_trips）。
    mob_pos 可以是 (x,y,z) 或 {'x','y'}。"""
    if party is None:
        return
    now = time.time()
    party._strong_alert_until = now + _B.STRONG_ALERT_S
    try:
        if isinstance(mob_pos, dict):
            mob_pos = (mob_pos["x"], mob_pos["y"], mob_pos.get("z", 0))
        if mob_pos:
            spots = [s for s in party.__dict__.setdefault("_strong_spots", []) if s[1] > now]
            if not any(_lib.dist(s[0], mob_pos) < 30 for s in spots):
                spots.append(((mob_pos[0], mob_pos[1], mob_pos[2] if len(mob_pos) > 2 else 0), now + _B.STRONG_SPOT_S, name))
                try:                                  # P181：留一行日志，验证出没点真的被登记
                    _lib.log(party.leader.a, f"[P178] 记下高级/稀有怪出没点 {name} ({round(mob_pos[0])},{round(mob_pos[1])})，"
                                        f"{round(_B.STRONG_SPOT_S / 60)} 分钟内刷怪/追队避开 {_B.STRONG_SPOT_R} 码")
                except Exception:   # noqa: BLE001
                    pass
            else:
                spots = [(s[0], now + _B.STRONG_SPOT_S, s[2]) if _lib.dist(s[0], mob_pos) < 30 else s for s in spots]
            party._strong_spots = spots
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
    hist = [h for h in getattr(m, "_hp_hist", []) if now - h[0] <= _B.STRONG_SAVE_WIN]
    hist.append((now, hp))               # P184：采样已在 tick 开头做；这里再补当前点，保证至少有一个样本
    strong = next((x for x in near_att if _strong_mob(party, x)), None)
    if not strong or not strong.get("pos"):
        return False
    drop = max(h[1] for h in hist) - hp
    if drop < _B.STRONG_SAVE_DROP:
        return False
    n = [t for t in getattr(m, "_selfsave_t", []) if now - t < 120]
    if len(n) >= 3:
        return False
    m._selfsave_t = n + [now]
    m._hp_hist = []
    _note_strong_alert(party, strong.get("pos"), strong.get("name") or "")
    _lib.log(m.a, f"[P179] 自己脱战：被 {strong.get('name')}（高级/稀有）打，{_B.STRONG_SAVE_WIN} 秒内血量 -{round(drop)}%"
             f"（现 {round(hp)}%），不等队长喊撤，背离怪跑 {_B.STRONG_SAVE_D} 码")
    _DOM_survival_death_retreat._seed_static_danger(m, party)                         # P354
    if hp < _CONST.P354_HP:
        _DOM_survival_death_retreat._p354_selfheal(m, hp)                             # P354：先盾 / 药水，再背离
    try:
        sp = strong["pos"]
        if isinstance(sp, dict):
            sp = (sp["x"], sp["y"], sp.get("z", 0))
        _retreat_from(m, party, sp, f"{m.name} 被 {strong.get('name')} 打掉 {round(drop)}% 血", d=_B.STRONG_SAVE_D)
    except Exception:   # noqa: BLE001
        return False
    return True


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
            _wet_known = _DOM_movement_travel._server_wet(m, dest, skip_r)      # 本地网格不可用：按服务器路线判断湖框，不按直线
        else:
            # 本地网格有路线：路线点带高度，只有落在湖框里、又低于水面 1 码以上（潜到水里）才算穿湖。
            # 湖畔镇整个在湖框里，原来按平面位置判断，从镇上出发的每条路都「穿湖」（2026-11-25 西部荒野交任务一直被拦）
            _wet_known = any(T.in_wet_nogo(m.map, p_) and len(p_) > 2 and (p_[2] or 99) < _DOM_movement_travel._wsurf(m.map, p_) - 1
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
        own = {i for i, (c, r) in enumerate(_B.CAMP_ZONES) if _lib.dist(src, c) <= r + 30}
        if _wet_known:
            return "路线穿过 Redridge 湖框（WET_NOGO），会溺水"
        for q in dense:
            far_src = _math.dist(q, src[:2]) >= skip_r
            if _wet_known is None and far_src and _math.dist(q, dest[:2]) >= skip_r and T.in_wet_nogo(m.map, q):
                return "路线穿过 Redridge 湖框（WET_NOGO），会溺水"
            if far_src and not ignore_camps:          # 用户 2026-11-24「让指令交任务不受避让圈限制」：指令交任务只看湖框
                for i, (c, r) in enumerate(_B.CAMP_ZONES):
                    if i not in own and c not in _B.CAMP_ROUTE_OK and _lib.dist(q, c) <= r + 30:
                        return f"路线穿过营地危险区 {[round(c[0]), round(c[1])]}（半径 {r}）怪营"
                # P780：冻结圈 / 动态圈（freeze_zones.json、DYN_CAMP_ZONES）原来只有选点读，赶路 / 办事路线照穿；
                # 起点已在圈内的那个圈不算（让人能走出来）。ignore_camps 的指令交任务同样放行
                for c, r in _DOM_survival_death_retreat._p649_zones():
                    if _lib.dist(src, c) > r + 30 and _lib.dist(q, c) <= r + 30:
                        _INF.log_every(m.a, "p780rh", 120, f"[P780] 路线穿过冻结圈 {[round(c[0]), round(c[1])]}（半径 {r}），拦下")
                        return f"路线穿过冻结圈 {[round(c[0]), round(c[1])]}（半径 {r}）"
    except Exception:   # noqa: BLE001
        return None
    return None


def _took(_value=None):
    """tick 段里 `return <表达式>` 改写成 `return _took(<表达式>)`：表达式照样求值，段返回 True（接管本 tick）。"""
    return True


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
    if name and lv and mn and lv <= mn - _B.ELITE_WEAK_GAP and name in _B._elite_only():
        if _DOM_survival_death_retreat._p845_elite_danger(party, e, ents):      # P845：精英簇 / 接近队伍等级的精英不算「低级小怪」
            _INF.log_every(_B._P845A, f"p845s:{name}", 120, f"[P845] {name}（{lv} 级精英，队伍最低 {mn}）60 码内有精英簇 / 等级接近，算打不过")
            return True
        return False
    if name and _B._rare_mob(name):
        return True
    return bool(lv and mn and lv >= mn + _B.STRONG_GAP)


def _line_high(m, party, a, b, step=60, above=5):
    """P132 第 3 条：a→b 每 step 码查 classic.db，LINE_HIGH_R 码内有 MinLevel ≥ 队伍最高等级 +above 的怪就返回 (点, 原因)。"""
    top = max((x.level or 1) for x in party.members)
    d = _lib.dist(a, b)
    n = max(1, int(d // step))
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{_B._DB_PATH}?mode=ro", uri=True)
    except Exception:   # noqa: BLE001
        return None
    try:
        for i in range(1, n + 1):
            k = i / n
            p = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
            key = (m.map, round(p[0] / 10), round(p[1] / 10))
            if key not in _B._HIGH:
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
                    f"AND t.Rank NOT IN (2, 4) AND t.NpcFlags = 0 AND t.Faction NOT IN ({','.join(map(str, _B.ALLY_FACTIONS))}) "
                    # P830：Mouth of Kel'Thuzad（16995，faction 127，ScriptName scourge_invasion_mouth）是不攻击的展示 NPC，P716 曾拿它封掉铁炉堡 Gryth 起飞点
                    "AND t.Faction NOT IN (114, 127) AND (t.ExtraFlags & 128) = 0 AND (t.UnitFlags & 258) = 0 AND t.Name NOT LIKE '%Trigger%' "
                    "AND t.ScriptName NOT LIKE 'scourge_invasion%'",
                    (m.map, p[0] - _B.LINE_HIGH_R, p[0] + _B.LINE_HIGH_R, p[1] - _B.LINE_HIGH_R, p[1] + _B.LINE_HIGH_R)).fetchall()
                _B._HIGH[key] = max((lv or 0 for nm, lv in rows if not _DOM_combat_hunting._friendly_mob(m.map, nm)), default=0)
            if _B._HIGH[key] >= top + above:
                return p, f"{_B.LINE_HIGH_R} 码内有 {_B._HIGH[key]} 级怪（队伍最高 {top} 级）"
    finally:
        db.close()
    return None


def _recent_deaths_near(x, y, secs=300, r=100, distinct=False, skip_water=False):
    """P176(b)：deaths.jsonl 里最近 secs 秒内、离 (x, y) r 码内的死亡记录数（同一进程时区，time 为本地时间）。
    P723：distinct=True 时同一个人只算 1 人次（营地圈判断用；同一人连死 3 次不是营地）。
    P841：skip_water=True 时 cause 含「溺水」「水中」的记录不计（刷怪点 / 探索点死亡圈用，水里死不是陆地怪群的危险）。"""
    now = time.time()
    n = 0
    _who = set()
    with open(_B.DEATHS, encoding="utf-8") as f:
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


def rescue_stranded_ghost(party):
    """P219：队里有灵魂跑了 ≥15 分钟还没复活（06:01–08:23 法师灵魂卡在 (-9169,569) 山脊，服务器寻路 reachable=false，
    寻路 424 次走不出来；队长一直在 at_npc 里「等 Linyeshfive」），就让能复活的牧师 / 圣骑去他的尸体放复活术，
    灵魂接受复活。每 1 分钟最多试一次，最多花 4 分钟。"""
    try:
        ghosts = [x for x in party.members if T._stranded_ghost(x)]
        if not ghosts or time.time() - party.__dict__.get("_rescue_t", 0) < 60:
            return False
        rez = [x for x in party.members if x not in ghosts and _DOM_survival_death_retreat._can_res_safe(x)]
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
            _INF.log_every(party.leader.a, "p226rot", 300,
                      f"[P226] {'/'.join(x.name for x in rez if x not in _ok)} 去尸体连续 3 次位置没动，换 "
                      f"{_ok[0].name} 去复活 {ghosts[0].name}")
        rez = _ok or rez
        party._rescue_t = t0 = time.time()
        g = ghosts[0]
        _lib.log(party.leader.a, f"[P219] {g.name} 灵魂 {round((t0 - g._ghost_since) / 60)} 分钟走不出来，"
                            f"{rez[0].name} 去尸体处复活他")
        while time.time() - t0 < 240 and T._stranded_ghost(g):
            r = rez[0]
            r.status()
            if not T.res_party(r, party):
                # P219b：尸体旁有上限内的普通怪（08:38 三只 Defias Bandit）挡着复活，队长在 300 码外清包，没人去清：
                # 队长和健康的队友直接走到尸体旁把它们打掉，然后回头继续复活
                if _DOM_survival_death_retreat._clear_corpse_foes(party, r, g) and time.time() - t0 < 200:
                    continue
                break
            g.a.call("accept_resurrect")
            if (g.status().get("life") or {}).get("state") == "alive":
                _lib.log(party.leader.a, f"[P219] {g.name} 已在尸体处复活")
                g._ghost_since = None
                g._post_res = True
                return True
    except Exception as ex:   # noqa: BLE001
        _lib.log(party.leader.a, "[P219] 救灵魂出错：", repr(ex)[:100])
    return False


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
                _INF.log_every(bad[0].a, "p248badlvl", 60,
                          f"[P248] 成员 {[(x.name, x.level) for x in bad]} 等级读数异常（队伍最高 {max(lv)} 级），忽略")
            except Exception:   # noqa: BLE001
                pass
            lv = [v for v in lv if v >= 5]
    return min(lv) if lv else 0


def _p545_hearth(m, party, lp, d, force=False):
    """P545：2026-11-26 12:03–12:29 盗贼离队长 2500–2900 码，追队飞行 / 潜行汇合都要穿 Duskwood 骷髅群和狼群，
    30 分钟死 6 次；每次复活 P530 的 5 分钟计时都重来，一直轮不到读炉石。30 分钟内自己 200 码内死过 ≥2 次、
    炉石点比现在离队长近 ≥500 码，就先读炉石（30 分钟最多一次）。返回 True 表示读了炉石。
    P654：另加条件——复活虚弱中、离队长 >1500 码、去最近飞行点的路线含高级刷新点（_p654_fp_walk_risky）。"""
    try:
        home = getattr(party, "home", None)
        lpp0 = (lp["x"], lp["y"])
        if home and _lib.dist(home, lpp0) < d - 500 and not m.st.get("combat") \
                and (m.st.get("life") or {}).get("state", "alive") == "alive" \
                and (force or len([x for x in getattr(m, "_death_spots", []) if time.time() - x[0] < 1800]) >= 2
                     or _DOM_movement_travel._p654_fp_walk_risky(m, party, d)) \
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
            _lib.log(m.a, f"[P545] 触发原因={_why}、离队长 {round(d)} 码，不走去飞行点，读炉石回 "
                     f"{getattr(party, 'home_name', '')}（离队长 {round(_lib.dist(home, lpp0))} 码）：{'读条中' if ok else str(r)[:80]}")
            if ok:
                time.sleep(13)
                m.status()
                return True
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p545err", 300, f"[P545] 读炉石出错：{repr(ex)[:80]}")
    return False


def _p920_drown_pts():
    """P920：deaths.jsonl 最后 80 条里 P920_WIN 秒内、cause 含「溺水」或「水中」的死亡点 (x, y)。缓存 30 秒。"""
    now = time.time()
    if now - _B._p920_cache[0] < 30:
        return _B._p920_cache[1]
    pts = []
    try:
        with open(_B.DEATHS, encoding="utf-8") as f:
            for ln in f.readlines()[-80:]:
                try:
                    d = json.loads(ln)
                    t = time.mktime(time.strptime(d["time"], "%Y-%m-%d %H:%M:%S"))
                    c = d.get("cause") or ""
                    if now - t <= _B.P920_WIN and ("溺水" in c or "水中" in c) and d.get("pos"):
                        pts.append((d["pos"][0], d["pos"][1]))
                except Exception:   # noqa: BLE001
                    continue
    except Exception:   # noqa: BLE001
        pass
    _B._p920_cache[0], _B._p920_cache[1] = now, pts
    return pts


def _recent_death_pts(secs=7200):
    """P724：deaths.jsonl 里最近 secs 秒内的死亡点 [(x, y)]（读法同 _recent_deaths_near）。"""
    now = time.time()
    out = []
    with open(_B.DEATHS, encoding="utf-8") as f:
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


def _cone_hit(origin, p, q):
    """q 算不算和 p 扎堆：q 在 p 的 CROWD_LINK_R 码内，或在 CROWD_R 码内且落在 origin→p 的视角锥里。"""
    dq = _lib.dist(q, p)
    if dq <= _B.CROWD_LINK_R:
        return True
    if dq > _B.CROWD_R:
        return False
    if origin is None:
        return True
    vx, vy = p[0] - origin[0], p[1] - origin[1]
    wx, wy = q[0] - origin[0], q[1] - origin[1]
    nv, nw = _math.hypot(vx, vy), _math.hypot(wx, wy)
    if nv < 1e-6 or nw < 1e-6:
        return True
    c = max(-1.0, min(1.0, (vx * wx + vy * wy) / (nv * nw)))
    return _math.degrees(_math.acos(c)) <= _B.CONE_HALF_DEG


def potion_stop(mem, where="", back=False):
    """P765：在城里、药水 < P487_POTION_TARGET、钱够时走去最近的药水商人买（buy_healing_potions，不再转）。
    back=True 时买完走回原地（清包流程接着在原商人那里卖东西）。返回买到的瓶数，出错只记日志。"""
    try:
        if mem.st.get("combat") or mem.map is None:
            return 0
        if time.time() - getattr(mem, "_p765_t", 0) < _B.P765_EVERY:
            return 0
        have = _DOM_logistics_bags_bank._potion_count(mem)
        if have >= _B.P487_POTION_TARGET:
            return 0
        if mem.bag_items().get("money", 0) - _DOM_crafting_sessions.class_reserve(mem) < 300 * (_B.P487_POTION_TARGET - have):
            _INF.log_every(mem.a, "p765money", 1800, f"[P765] 药水 {have} 瓶，钱不够（扣掉职业技能储备），不专程去买")
            return 0
        lv = mem.level or 1
        now = time.time()
        _vs = [v for v in _DOM_logistics_bags_bank.potion_vendors(mem.map) if (v[2] == 858 or lv >= 12)]
        _vr = _B.P765_VENDOR_R
        try:      # P972：复活虚弱期（不参加冲入口、在医者处干等）药水 0 且持金 ≥2 金：门槛放宽到 1000 码，买完走回医者处
            # 期限＝虚弱剩余 <150 秒 / 复活超 10 分钟自动不触发；路线穿营地 / 湖框或没有可买的商人时只记日志、照旧不去
            if _B.P972_ON and have == 0 and res_sick_left(mem) >= 150 and time.time() - getattr(mem, "_healer_res_t", 0) < 600 \
                    and mem.bag_items().get("money", 0) >= 20000:
                _vr = _B.P972_SICK_R
                _c972 = [v for v in _vs if now - _B._P765_OOS.get(v[0], 0) >= _CONST.P765_OOS_S
                         and _B.P765_VENDOR_R < _math.dist(v[1][:2], mem.pos[:2]) <= _vr]
                if _c972:
                    _hz = _route_hazard(mem, min(_c972, key=lambda v: _math.dist(v[1][:2], mem.pos[:2]))[1])
                    if _hz:
                        _INF.log_every(mem.a, "p972hz", 300, f"[P972] 虚弱期药水 0，去 {_c972[0][0]} 的路线有危险（{_hz}），不去")
                        _vr = _B.P765_VENDOR_R
                    else:
                        back = True
                        _INF.log_every(mem.a, "p972", 300, f"[P972] 虚弱期还剩 {round(res_sick_left(mem))} 秒、药水 0、持金够，"
                                                      f"趁虚弱去 {_c972[0][0]} 买药，买完回原地")
        except Exception as ex972:   # noqa: BLE001
            _vr = _B.P765_VENDOR_R
            _INF.log_every(mem.a, "p972err", 600, f"[P972] 虚弱期买药判断出错：{repr(ex972)[:80]}")
        cands = [v for v in _vs if now - _B._P765_OOS.get(v[0], 0) >= _CONST.P765_OOS_S
                 and _math.dist(v[1][:2], mem.pos[:2]) <= _vr]
        # P783：药水商人 250 码内也算「在城里」（原来只认银行职员 400 码内，Loch Modan 的 Thelsamar 没银行 → 永远不触发）
        in_city = any(b["map"] == mem.map and _math.dist((b["x"], b["y"]), mem.pos[:2]) <= _B.P765_CITY_R for b in _B._BANKERS)
        if not cands and not in_city and not _vs:
            return 0                                   # 不在城里：野外不专程去（下一个城再补）
        if not cands:
            if in_city or have == 0:
                _near = min(_vs, key=lambda v: _math.dist(v[1][:2], mem.pos[:2]), default=None)
                # P783：写明最近商人，免得角色 agent 误报「漏买」
                _INF.log_every(mem.a, "p765none", 1800, f"[P765][P783] 药水 {have} 瓶，{where} 附近 {_B.P765_VENDOR_R} 码内没有可买的药水商人"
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
            _lib.log(mem.a, f"[P765] 药水 {have} 瓶（{where}），去 {name}（{round(_math.dist(pos[:2], mem.pos[:2]))} 码）买")
            for _try796 in range(3):      # P796：被「停下来协助」打断时 goto 提前返回，人离商人还很远；打完再走，最多 3 次
                _B.goto(mem.a, *pos, tol=4, timeout=90)
                mem.status()
                if _math.dist(pos[:2], mem.pos[:2]) <= 15:
                    break
                _INF.log_every(mem.a, "p796potion", 30, f"[P796] 去 {name} 离商人还有 {round(_math.dist(pos[:2], mem.pos[:2]))} 码，"
                                                   f"{'被协助打断，等 4 秒再走' if getattr(mem.a, '_p796_t', 0) >= _t796 else '没走到'}（{_try796 + 1}/3）")
                time.sleep(4)
                mem.status()
            if _math.dist(pos[:2], mem.pos[:2]) > 30:
                _lib.log(mem.a, f"[P796] 没走到 {name}（离 {round(_math.dist(pos[:2], mem.pos[:2]))} 码），不买、不记缺货")
                if getattr(mem.a, "_p796_t", 0) >= _t796:
                    mem._p765_t = 0           # 被协助打断造成的没到：不占 5 分钟冷却，下一轮再试
                continue
            got = _DOM_logistics_bags_bank.buy_healing_potions(mem, name, _detour=False)
            _lib.log(mem.a, f"[P765] @ {name} 买到 {got} 瓶")
            if got:
                break
        if back:
            _B.goto(mem.a, *home, tol=4, timeout=90)
            mem.status()
        return got
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(mem.a, "p765err", 600, f"[P765] 专程买药水出错：{repr(ex)[:80]}")
        return 0


def _p597_park_task(m, party, qid, why):
    """P597：解除锁定行程，任务停 P597_PARK_S 秒，不再被 P385 恢复行程捡回。"""
    party.skip_focus[qid] = time.time() + _B.P597_PARK_S
    party.focus = None
    party._trip = None
    party._trip_prog = None
    party._src_lock_v = None
    party._src_arr = None
    party._last_trip = None
    _lib.log(m.a, f"[P597] 任务 {qid}：{why}，解除锁定行程，这个任务停 {_B.P597_PARK_S // 3600} 小时")


def _retreat_from(m, party, mob_pos, why, d=45):
    """P121：全队往远离强怪的方向撤 d 码（队员跟随队长）。"""
    try:      # P960：冲入口模式有效且自己在冲刺范围内：撤退点就是入口（common_tick 里 _p960_dash_tick 已在跑），不另发撤退令（P942 / P508 / P190 / P638 / P600 / P904 / P699 都经这里）
        _ep960 = _DOM_questing_quests._p960_dash_ep(party)
        if _ep960 and m.map == 0 and _lib.dist(m.pos, _ep960) <= _B.P960_DASH_FAR:
            _INF.log_every(m.a, "p960noret", 30, f"[P960] 冲入口模式中，不发撤退令（{why}），撤退点 = 入口（离入口 {round(_lib.dist(m.pos, _ep960))} 码）")
            return
    except Exception as _e960:   # noqa: BLE001
        _INF.log_every(m.a, "p960rerr", 300, f"[P960] 撤退入口判断出错：{repr(_e960)[:80]}")
    try:      # P963：副本里（队长不在本图）没有主世界营地圈 / 来路，不发撤退令、不选撤退点（dungeon.inside_hold 管这里）
        if _DOM_party_regroup._p966_in_dungeon(m) or _DOM_party_regroup._p963_alone_inside(m, party):      # P966 B：队长在本图也一样不发
            _INF.log_every(m.a, "p963ret", 30, f"[P963] 在副本里且队长不在本图，不发撤退令（{why}），由 inside_hold 原地还手")
            return
    except Exception as _e963:   # noqa: BLE001
        _INF.log_every(m.a, "p963rerr", 300, f"[P963] 撤退判断出错：{repr(_e963)[:80]}")
    if _DOM_party_regroup._p948_gate(m, party, why):      # P948：入口营围攻就地固守时不发撤退令（P942 / P190 / P508 / P638 / P649 / P905 等入口都经过这里）
        _INF.log_every(m.a, "p948skip", 30, f"[P948] 固守中，不发撤退令（{why}）")
        return
    _INF.log_every(m.a, f"strongret:{why}", 20, f"[撤退] {why}，不帮，全队撤")
    try:      # P576：喊撤的人自己先放职业脱离技能再跑（这里只放不 hold：撤退令已发，全队要走）
        _DOM_survival_death_retreat._p576_escape(m, [x for x in (m.st.get("attacker_details") or []) if (x.get("distance") or 99) <= 10], hold_ok=False)
    except Exception:   # noqa: BLE001
        pass
    _DOM_survival_death_retreat._seed_static_danger(m, party)                         # P354：撤退点避开 Hogger 刷新区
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
            if m.pos[2] < _B.P486_WATER_Z and d < _B.P486_COAST_D:
                _INF.log_every(m.a, "p486coast", 20, f"[P486] 自己在水边 / 水里（z={round(m.pos[2], 1)}），撤退距离 {d} → {_B.P486_COAST_D} 码")
                d = _B.P486_COAST_D
            _hs486 = getattr(m, "_hz_safe", None)
            if _rf and time.time() - _rf[0] < 60 and _hs486 and _lib.dist(m.pos, _hs486) > d \
                    and not _DOM_survival_death_retreat._in_camp_zone(m.map, (_hs486[0], _hs486[1])) \
                    and not _DOM_party_regroup._near_strong_spot(party, (_hs486[0], _hs486[1]), _B.STRONG_SPOT_R2) \
                    and _recent_deaths_near(_hs486[0], _hs486[1], 1800, 150) == 0:
                dx, dy = _hs486[0] - m.pos[0], _hs486[1] - m.pos[1]
                n = max(1.0, (dx * dx + dy * dy) ** 0.5)
                _INF.log_every(m.a, "p486safe", 20, f"[P486] 上次撤退点没走到，改朝安全位置 {[round(_hs486[0]), round(_hs486[1])]} 撤 {d} 码")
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
                if _DOM_survival_death_retreat._in_camp_zone(m.map, (_x, _y)) or _DOM_party_regroup._near_strong_spot(party, (_x, _y), _B.STRONG_SPOT_R2):
                    return True
                # P556：撤退点不落在湖框里（自己已在框内时不算，让人能往外撤）
                try:
                    if T.in_wet_nogo(m.map, (_x, _y)) and not T.in_wet_nogo(m.map, (m.pos[0], m.pos[1])):
                        _INF.log_every(m.a, "p556ret", 20, f"[P556] 撤退点 {[round(_x), round(_y)]} 在湖框里，换方向")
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
                    if m.map == 0 and any(_lib.dist((_x, _y), c) <= r + 100 for c, r in _B.CAMP_ZONES) \
                            and not any(_lib.dist(m.pos, c) <= r + 100 for c, r in _B.CAMP_ZONES):
                        return True
                except Exception:   # noqa: BLE001
                    pass
                # P634：撤退点 150 码内 ≥P634_DENS_N 只 10 级以上怪（Shadowhide 营旁 (-9395,-3055)）不选；自己这里更密时只要求不比自己更密
                try:
                    _dn634 = _DOM_logistics_bags_bank._hostile_density(m.map, (_x, _y), _CONST.P634_DENS_R, 10)
                    if _dn634 >= _B.P634_DENS_N and _dn634 > _own634:
                        _INF.log_every(m.a, "p634pt", 20, f"[P634] 撤退点 {[round(_x), round(_y)]} 150 码内 {_dn634} 只 10 级以上怪，换方向")
                        return True
                except Exception:   # noqa: BLE001
                    pass
                _al = _B._area_level(m.map, (_x, _y))
                return _al is not None and _al >= (party_level(party) if party is not None else (m.level or 1)) + _B.HIGH_ZONE_ABOVE
            try:
                _own634 = _DOM_logistics_bags_bank._hostile_density(m.map, (m.pos[0], m.pos[1]), _CONST.P634_DENS_R, 10) if _B.P634_DENS_N > 0 else 0
            except Exception:   # noqa: BLE001
                _own634 = 0
            if _bad_pt(tx, ty):
                _found = False
                for _deg in (35, -35, 70, -70, 105, -105, 140, -140):
                    _c, _s = _math.cos(_math.radians(_deg)), _math.sin(_math.radians(_deg))
                    _ex, _ey = dx * _c - dy * _s, dx * _s + dy * _c
                    _px, _py = m.pos[0] + _ex / n * d, m.pos[1] + _ey / n * d
                    if not _bad_pt(_px, _py):
                        _INF.log_every(m.a, "p228retreat", 20, f"[P228] 撤退点 {[round(tx), round(ty)]} 在危险区 / 高级怪出没点 / 高等级区内，"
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
                                _INF.log_every(m.a, "p508retreat", 20, f"[P508] 撤退点 {[round(tx), round(ty)]} 离出没点 / 危险区太近，"
                                                                  f"距离 ×{_mul} 改撤到 {[round(_px), round(_py)]}（转 {_deg}°）")
                                tx, ty, dx, dy = _px, _py, _ex, _ey
                                _found = True
                                break
                        if _found:
                            break
                _hs = getattr(m, "_hz_safe", None)
                # P427：兜底安全位置本身在营地 / 出没点内、或 30 分钟内 150 码已有死亡时不用（11:34 取到营地里的 (-10060,629)）
                if _hs and (_DOM_survival_death_retreat._in_camp_zone(m.map, (_hs[0], _hs[1])) or _DOM_party_regroup._near_strong_spot(party, (_hs[0], _hs[1]), _B.STRONG_SPOT_R2)
                            or _recent_deaths_near(_hs[0], _hs[1], 1800, 150) > 0):
                    _hs = None
                if not _found and _hs and _lib.dist(m.pos, _hs) > d:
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
                    _INF.log_every(m.a, "p330retreat", 20, f"[P330] 撤退 8 个方向都在危险区 / 高等级区，改朝安全位置 "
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
                for _dd in (_B.P427_FAR_D, _B.P427_FAR_D + 60):
                    for _deg in (0, 35, -35, 70, -70, 105, -105, 140, -140):
                        _c, _s = _math.cos(_math.radians(_deg)), _math.sin(_math.radians(_deg))
                        _ex, _ey = dx * _c - dy * _s, dx * _s + dy * _c
                        _en = max(1.0, (_ex * _ex + _ey * _ey) ** 0.5)
                        _px, _py = m.pos[0] + _ex / _en * _dd, m.pos[1] + _ey / _en * _dd
                        if _DOM_survival_death_retreat._in_camp_zone(m.map, (_px, _py)) or _DOM_party_regroup._near_strong_spot(party, (_px, _py), _B.STRONG_SPOT_R2) \
                                or _DOM_survival_death_retreat._p639_bad(m, (_px, _py)):      # P639：「220 码外」同时要圈外 +50
                            continue
                        _al = _B._area_level(m.map, (_px, _py))
                        if _al is not None and _al >= _lv427 + _B.HIGH_ZONE_ABOVE:
                            continue
                        if _recent_deaths_near(_px, _py, 1800, 150) > 0:
                            continue
                        _best427 = (_px, _py, _ex, _ey, _deg, _dd)
                        break
                    if _best427:
                        break
                if _best427:
                    _INF.log_every(m.a, "p427retreat", 20, f"[P427] 30 分钟内此处 200 码已死 {_dn427} 人次，撤退点改成 {_best427[5]} 码外的干净点 "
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
                _unreach639 = (not _DOM_survival_death_retreat._p639_bad(m, (tx, ty))) and not _DOM_movement_travel._p639_reach(m, (tx, ty))
                if _unreach639:
                    _INF.log_every(m.a, "p639unreach", 20, f"[P639] 撤退点 {[round(tx), round(ty)]} 本地网格走不到 / 路程 >直线 ×{_B.P639_ROUTE_K}，重选")
            except Exception:   # noqa: BLE001
                _unreach639 = False
            if _unreach639 or _DOM_survival_death_retreat._p639_bad(m, (tx, ty)):
                _hl639 = _DOM_party_regroup._nearest_healer(m.map, m.pos[0], m.pos[1])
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
                        if _DOM_survival_death_retreat._p639_bad(m, (_px, _py)) or _DOM_party_regroup._near_strong_spot(party, (_px, _py), _B.STRONG_SPOT_R2):
                            continue
                        _al = _B._area_level(m.map, (_px, _py))
                        if _al is not None and _al >= _lv639 + _B.HIGH_ZONE_ABOVE:
                            continue
                        _sc = _lib.dist((_px, _py), (_hl639["x"], _hl639["y"])) if _hl639 else _dd
                        _cands639.append((_sc, _px, _py, _a639, _dd))
                    _cands639.sort(key=lambda c: c[0])
                    for _c639 in _cands639[:8]:
                        if _DOM_movement_travel._p639_reach(m, (_c639[1], _c639[2])):
                            _bs639 = _c639
                            break
                    if _bs639:
                        break          # 近的距离已有走得到的干净点就不再加长
                if _bs639:
                    _INF.log_every(m.a, "p639retreat", 20, f"[P639] 撤退点 {[round(tx), round(ty)]} 在营地圈 +{_B.P639_RING} / 死亡点 / 密怪区内，"
                                                      f"改撤到圈外 {[round(_bs639[1]), round(_bs639[2])]}（{round(_bs639[4])} 码，朝灵魂医者方向优先）")
                    tx, ty = _bs639[1], _bs639[2]
                    dx, dy = _math.cos(_bs639[3]), _math.sin(_bs639[3])
                else:
                    _INF.log_every(m.a, "p639none", 20, f"[P639] 撤退点 {[round(tx), round(ty)]} 在危险区内，16 方向 ×5 距离找不到圈外干净点，退而求其次选最稀的点")
                    # P947：死亡矿井入口在 Moonbrook 营正中，找不到干净点时 P634「最稀的」仍落营内（14:42 撤退）。
                    # 队伍最低 <27 级、自己在入口 400 码内时撤到营南第一个无刷新点格 (-11200,1400)；走不到就走下面 P634 原逻辑。
                    # 解除：队伍最低 ≥27 级即不再生效；只改点，不拦任何行动
                    _p947 = False
                    try:
                        if m.map == 0 and _lib.dist(m.pos, (-11208.7, 1673.5)) <= 400 and _min_lvl(party) < 27:
                            if _DOM_movement_travel._p639_reach(m, (-11200, 1400)):
                                _INF.log_every(m.a, "p947ret", 20, f"[P947] 入口营内无干净撤退点，撤到营南 (-11200,1400)（原点 {[round(tx), round(ty)]}）")
                                _a947 = _math.atan2(1400 - m.pos[1], -11200 - m.pos[0])
                                tx, ty = -11200, 1400
                                dx, dy = _math.cos(_a947), _math.sin(_a947)
                                _p947 = True
                            else:
                                _INF.log_every(m.a, "p947ret", 60, "[P947] 营南 (-11200,1400) 走不到，沿用 P634 选点")
                    except Exception as _e947:   # noqa: BLE001
                        _INF.log_every(m.a, "p947err", 300, f"[P947] 选撤退点出错：{repr(_e947)[:80]}")
                    # P634：找不到「干净」点时不保持原点（原点就是被判危险的），在不进营地圈 / 强怪点的候选里取 150 码内敌对怪最少的，
                    # 且必须比原点稀才换；都不比原点稀才保持原点
                    try:
                        if _p947:
                            raise StopIteration      # P947：已选定营南点，跳过 P634

                        _o634 = _DOM_logistics_bags_bank._hostile_density(m.map, (tx, ty), _CONST.P634_DENS_R, 10)
                        _b634 = None
                        _dds634 = [x for x in (d, d * 1.5, d * 2, d * 3) if not (_cap997 and x > 150)] or [d, d * 1.5, d * 2, d * 3]   # P997
                        for _dd in _dds634:
                            for _deg in range(0, 360, 22):
                                _a634 = _math.atan2(dy, dx) + _math.radians(_deg)
                                _px, _py = m.pos[0] + _math.cos(_a634) * _dd, m.pos[1] + _math.sin(_a634) * _dd
                                if _DOM_survival_death_retreat._in_camp_zone(m.map, (_px, _py)) or _DOM_party_regroup._near_strong_spot(party, (_px, _py), _B.STRONG_SPOT_R2):
                                    continue
                                if _SVW.p997_wet_pt(m.map, (_px, _py)):   # P997：「最稀的点」先排除水 / 海底点
                                    continue
                                _al = _B._area_level(m.map, (_px, _py))
                                if _al is not None and _al >= _lv639 + _B.HIGH_ZONE_ABOVE:
                                    continue
                                _sc = _DOM_logistics_bags_bank._hostile_density(m.map, (_px, _py), _CONST.P634_DENS_R, 10) + (5 if _recent_deaths_near(_px, _py, 1800, 150) > 0 else 0)
                                if _b634 is None or _sc < _b634[0]:
                                    _b634 = (_sc, _px, _py, _a634)
                        if _b634 and _b634[0] < _o634:
                            _INF.log_every(m.a, "p634least", 20, f"[P634] 无干净撤退点，改撤到最稀的 {[round(_b634[1]), round(_b634[2])]}"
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
            _sh639 = _DOM_survival_death_retreat._p639_shared(m, party)
            if _sh639:
                _INF.log_every(m.a, "p639share", 20, f"[P639] 全队共用 {_sh639[2]} 定的撤退点 {[round(_sh639[0]), round(_sh639[1])]}"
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
                if _now657 - _last1005 < _B.P1005_RET_GAP and (round(tx), round(ty)) != (round(_p657[2]), round(_p657[3])):
                    _INF.log_every(m.a, "p1005pt", 10, f"[P1005] 撤退点 {round(_now657 - _last1005)} 秒前刚定，{_B.P1005_RET_GAP} 秒内不改选，沿用 "
                                                  f"{[round(_p657[2]), round(_p657[3])]}（本次想选 {[round(tx), round(ty)]}）")
                    tx, ty = _p657[2], _p657[3]
                if _p657[1] >= 2:
                    if (round(tx), round(ty)) != (round(_p657[2]), round(_p657[3])):
                        _INF.log_every(m.a, "p657pt", 20, f"[P657] 30 秒内撤退点已选 {_p657[1]} 次，沿用上一个 "
                                                     f"{[round(_p657[2]), round(_p657[3])]}（本次想选 {[round(tx), round(ty)]}）")
                    tx, ty = _p657[2], _p657[3]
                    m._p657_pt = (_p657[0], _p657[1] + 1, tx, ty, _last1005)
                else:
                    _chg1005 = (round(tx), round(ty)) != (round(_p657[2]), round(_p657[3]))
                    m._p657_pt = (_p657[0], _p657[1] + 1, tx, ty, _now657 if _chg1005 else _last1005)
            else:
                m._p657_pt = (_now657, 1, tx, ty, _now657)
        except Exception as ex657:   # noqa: BLE001
            _INF.log_every(m.a, "p657err", 300, f"[P657] 撤退点限次出错：{repr(ex657)[:80]}")
        # P760：自己已在湖水里（02:05:55 a3 在水里仍往 200 码外的点撤，被 Lake Thresher 追着打死）：撤退点改成最近的真陆地岸点
        # （_shore_pick，高度差 <5 码、非崖），再谈远处撤退点；没有岸点时保持原点
        try:
            if _DOM_survival_death_retreat._p663_in_water(m):
                _sp760 = T._shore_pick(m, {"x": m.pos[0], "y": m.pos[1], "z": m.pos[2]}, list(getattr(m, "_shore_ban", None) or []))
                if _sp760:
                    _INF.log_every(m.a, "p760shore", 20, f"[P760] 在水里（z={round(m.pos[2], 1)}），撤退点 {[round(tx), round(ty)]} 改用最近岸点 "
                                                    f"{[round(_sp760[0]), round(_sp760[1])]}（z={round(_sp760[2], 1)}）")
                    tx, ty = _sp760[0], _sp760[1]
                else:
                    _INF.log_every(m.a, "p760noshore", 20, f"[P760] 在水里但附近没有岸点，保持撤退点 {[round(tx), round(ty)]}")
        except Exception as ex760:   # noqa: BLE001
            _INF.log_every(m.a, "p760err", 300, f"[P760] 水里撤退选岸点出错：{repr(ex760)[:80]}")
        # P948：入口营内撤退点必须走得到且近：优先「来路点」（全队 60–180 秒前走通的位置），其次原点但路程 ≤150 码、≤直线 ×1.3、z 差 ≤25；
        # 都没有就不撤，改就地固守（收缩令）。范围外（队伍最低 ≥27 级 / 离入口 >550 码）不生效
        try:
            if _DOM_party_regroup._p948_scope(m, party):
                # P965：23:03:22 / 23:15:43 入口营同一轮撤退 P508 / P427 / P727 / P639 各改一次点（2 秒 3–4 次）后转固守。
                # 入口营范围内首次定下的撤退点锁 60 秒（party._camp_plan），后到的调用方直接沿用；
                # 期限 60 秒，且上次撤退没走到（_retreat_fail 晚于锁）、或锁点已不通（_p948_path_ok 否）时解除，改走下面原逻辑
                _cp965 = getattr(party, "_camp_plan", None) if party is not None else None
                _now965 = time.time()
                _lock965 = False
                if _cp965 and _now965 < _cp965[0]:
                    _rf965 = getattr(m, "_retreat_fail", None)
                    if not (_rf965 and _rf965[0] > _cp965[0] - 60) and _DOM_movement_travel._p948_path_ok(m, (_cp965[1], _cp965[2])):
                        if (round(tx), round(ty)) != (round(_cp965[1]), round(_cp965[2])):
                            _INF.log_every(m.a, "p965lock", 20, f"[P965] 入口营撤退点已由 {_cp965[3]} 定为 {[round(_cp965[1]), round(_cp965[2])]}"
                                                           f"（锁 {round(_cp965[0] - _now965)} 秒），不改选 {[round(tx), round(ty)]}")
                        tx, ty = _cp965[1], _cp965[2]
                        _lock965 = True
                if _lock965:
                    pass
                elif (_tp948 := _DOM_party_regroup._p948_trail_pt(m, party)):
                    _INF.log_every(m.a, "p948trail", 20, f"[P948] 撤退点 {[round(tx), round(ty)]} 改成来路点 {[round(_tp948[0]), round(_tp948[1])]}"
                                                    f"（全队 60–180 秒前走通的位置，路程 ≤{_CONST.P948_RUN_MAX} 码）")
                    tx, ty = _tp948[0], _tp948[1]
                elif not _DOM_movement_travel._p948_path_ok(m, (tx, ty)):
                    _INF.log_every(m.a, "p948nopt", 20, f"[P948] 撤退点 {[round(tx), round(ty)]} 路程 >{_CONST.P948_RUN_MAX} 码 / >直线 ×{_CONST.P948_RUN_K} / z 差 >{_CONST.P948_DZ}，"
                                                   f"又没有来路点，不撤")
                    _DOM_party_regroup._p948_start_hold(m, party, "没有合格撤退点")
                    return
                if party is not None and not _lock965:      # P965：首次定下的点写锁（60 秒）
                    party._camp_plan = (_now965 + 60, tx, ty, m.name)
        except Exception as _e948:   # noqa: BLE001
            _INF.log_every(m.a, "p948rerr", 300, f"[P948] 撤退点检查出错：{repr(_e948)[:80]}")
        # P343：14:30:27 赶路遇 16 只怪群喊撤，队员各自在自己的 goto 里走，没读到 party._retreat，
        # 14:30:28–37 先后「赶路时被攻击，停下来战斗 / 停下来协助」被拉回怪群，14:30:39、14:31:18 两死。
        # 赶路遇怪群 / 营地类撤退（why 以「赶路遇」开头）撤退窗口加到 30 秒，并直接给全队活着的成员设免打断期
        # P442：15:59:10–40 撤退令下 a1 / a5 五次「赶路时被攻击，停下来战斗」把撤退打断（第三次复现），3 人死。
        # 高级/稀有怪引起的撤退（why 含「高级/稀有」）也按 30 秒、全队免打断处理，不论喊撤的是不是队长
        _strong343 = any(k in str(why) for k in ("高级/稀有", "（围攻）打", "（精英）打", "（稀有）打"))      # P948：文字改实际 Rank 后这三种也算
        _dur343 = 30 if (str(why).startswith("赶路遇") or _strong343) else 15
        m.a._no_attack_until = time.time() + _dur343
        _DOM_combat_hunting._p533_goal(m.a, tx, ty)      # P533：撤退点登记，走到前被打也不停下来战斗（含 _no_attack_until 到期后）
        if party is not None and _strong343 and m is not party.leader:
            for _x in party.members:
                if _x is not m and _DOM_survival_death_retreat._alive(_x):
                    _x.a._no_attack_until = time.time() + _dur343
            _INF.log_every(m.a, "p442_noattack", 30, f"[P442] 高级/稀有怪撤退，全队 {_dur343} 秒内不停下战斗 / 协助，先撤到撤退点")
        if party is not None and m is party.leader:
            if _dur343 > 15:
                for _x in party.members:
                    if _x is not m and _DOM_survival_death_retreat._alive(_x):
                        _x.a._no_attack_until = time.time() + _dur343
                _INF.log_every(m.a, "p343_noattack", 30, f"[P343] 赶路遇怪群撤退，全队 {_dur343} 秒内不停下战斗 / 协助，先撤到撤退点")
            # P134 第 4 条：19:54:00「全队撤」后牧师还在原地放 Lesser Heal 被打死。记下撤退点，队员（含治疗）一起撤
            party._retreat = (time.time() + _dur343, tx, ty, m.pos[2], why)
            party._retreat_last = (time.time(), why)      # P377：撤退后 120 秒内队长不再「过去帮忙」
            party._trip_abort = (time.time(), why)        # P489：在途的「全队去 X 接 / 交」行程取消
        _p0639 = tuple(m.pos[:2])
        _B.goto(m.a, tx, ty, m.pos[2], tol=6, timeout=20, max_legs=2)
        try:
            _pn = _lib.pos(m.a)
            # P639 重开：走了一轮位移 <10 码且还在被打（卡山坡站 32 秒），不等下次撤退令换方向，立刻背离攻击者撤并记失败
            _att639 = [x for x in (m.st.get("attacker_details") or []) if (x.get("distance") or 99) <= 40 and x.get("pos")]
            if _lib.dist(_pn, (tx, ty)) > 25 and _lib.dist(_pn, _p0639) < 10 and _att639:
                _k1 = _rf[1] if _rf and time.time() - _rf[0] < 60 else 0
                m._retreat_fail = (time.time(), _k1 + 1)
                _INF.log_every(m.a, "p639stuck", 20, f"[P639] 撤退点 {[round(tx), round(ty)]} 走不动（位移 {round(_lib.dist(_pn, _p0639))} 码）"
                                                f"且被 {len(_att639)} 只攻击，立即换方向背离")
                # P628：先记「走不到」并试反方向备选点；备选没走成再背离攻击者
                if not _DOM_combat_hunting._p628_alt(m, party, tx, ty, _att639):
                    _DOM_survival_death_retreat._p357_back_off(m, party, _att639, (0, tx, ty))
                return
            if _lib.dist(_pn, (tx, ty)) > 25:
                _k0 = _rf[1] if _rf and time.time() - _rf[0] < 60 else 0
                m._retreat_fail = (time.time(), _k0 + 1)
                _INF.log_every(m.a, "retreatfail", 20, f"[P194] 撤退点 {[round(tx), round(ty)]} 没走到（离 {round(_lib.dist(_pn, (tx, ty)))} 码），"
                                                  f"下次换方向（第 {_k0 + 1} 次，转 {(70, -70, 140, -140)[_k0 % 4]}°）")
                try:      # P952：同一撤退点（60 码内）10 分钟内 P194「没走到」2 次就记 P628 走不到（30 分钟自动到期），之后 _p639_bad 剔除
                    _h952 = [h for h in getattr(m, "_p952_unr", []) if time.time() - h[2] < 600] + [(tx, ty, time.time())]
                    m._p952_unr = _h952[-6:]
                    if sum(1 for h in _h952 if _lib.dist((h[0], h[1]), (tx, ty)) <= 60) >= 2:
                        _DOM_movement_travel._p628_note(m, tx, ty)
                        _INF.log_every(m.a, "p952unr", 60, f"[P952] 撤退点 {[round(tx), round(ty)]} 10 分钟内没走到 2 次，记 30 分钟走不到，不再选")
                except Exception:   # noqa: BLE001
                    pass
                # P628：goto 因「连续两段走不动」放弃（60 秒内该目的地记过 STUCK）时不再停手：记走不到 + 备选点 / 脱离技能
                try:
                    _st628 = [s for s in getattr(_lib, "STUCK", []) if s[4] - 7200 > time.time() - 60 and _math.dist(s[:2], (tx, ty)) < 30]
                    if _st628:
                        _DOM_combat_hunting._p628_alt(m, party, tx, ty, _att639)
                except Exception:   # noqa: BLE001
                    pass
            else:
                m._retreat_fail = None
                # P634：到点后 100 码内仍有攻击者，不在点上站着，按 _p357_back_off 继续背离
                _att634 = [x for x in (m.st.get("attacker_details") or []) if (x.get("distance") or 99) <= 100 and x.get("pos")]
                if _att634:
                    _INF.log_every(m.a, "p634arr", 20, f"[P634] 到撤退点后 100 码内仍有 {len(_att634)} 只攻击者，继续背离")
                    _DOM_survival_death_retreat._p357_back_off(m, party, _att634, (0, tx, ty))
        except Exception:   # noqa: BLE001
            pass
    except Exception:   # noqa: BLE001
        pass


def _p713_find_path(m, src, dest):
    """P713：交任务路线检查用的 find_path 包装。①终点 >P713_MAX_DIST 码直接返回 None（走调用方「没有路线」分支）；
    ②放到后台线程里最多等 P713_TIMEOUT 秒，超时返回 None 并写 [P713] 日志（原生调用无法中断，线程自己跑完；
    它还占着锁时 _p713_busy 为真，后续调用直接返回 None，避免队长线程再被锁住）。"""
    try:
        if not _lib._nav:
            return None
        d = _math.dist(tuple(src[:2]), tuple(dest[:2]))
        if d > _B.P713_MAX_DIST:
            _INF.log_every(m.a, "p713far", 300, f"[P713] 终点 {round(d)} 码 > {_B.P713_MAX_DIST}，不算本地路线 "
                                           f"({round(dest[0])},{round(dest[1])})")
            return None
        if _B._p713_busy[0]:
            _INF.log_every(m.a, "p713busy", 60, "[P713] 上一次 find_path 还没返回，本次跳过本地路线")
            return None
        box = []
        _B._p713_busy[0] = True

        def _run():
            try:
                box.append(_lib._nav.find_path(m.map, tuple(src[:3]), tuple(dest[:3])))
            except Exception:   # noqa: BLE001
                box.append(None)
            finally:
                _B._p713_busy[0] = False
        t = threading.Thread(target=_run, daemon=True, name="p713-find-path")
        t.start()
        t.join(_B.P713_TIMEOUT)
        if t.is_alive():
            _INF.log_every(m.a, "p713to", 60, f"[P713] find_path 超时 {_B.P713_TIMEOUT}s 起点 ({round(src[0])},{round(src[1])}) "
                                         f"终点 ({round(dest[0])},{round(dest[1])})，按没有本地路线处理")
            return None
        return box[0] if box else None
    except Exception as ex:   # noqa: BLE001
        _B._p713_busy[0] = False
        _INF.log_every(getattr(m, "a", None), "p713err", 300, f"[P713] find_path 包装出错：{repr(ex)[:80]}")
        return None


def _p799_has_exit(m, party, lpp, d):
    """P799：落单者有没有不用步行穿怪群就能到队长身边的手段：炉石可读（冷却好、30 分钟内没读过、炉石点比现在近 ≥500 码），
    或追队飞行起点（≤P782_START_D）和终点（队长 FP_NEAR_DEST 内，或 P767 放宽的更近已开点）都 ≥1。出错或不在地图 0 时返回 True（不拦）。
    shortcut: 不查去起点的路线是否密集（_line_dense 太重），飞行点实际能不能走通仍由 chase_fly 判断。"""
    try:
        if m.map != 0:
            return True
        home = getattr(party, "home", None)
        if home and _lib.dist(home, lpp) < d - 500 and _DOM_movement_travel.hearth_left(party, m) <= 0 \
                and time.time() - getattr(m, "_p530_hearth_t", 0) > 1800:
            return True
        known = party.fp_known.get(m.name, set())
        fms = [x for x in _B._FMS if x.get("map") == m.map and x["npc"] in known and x["npc"] in party.fp_node]
        starts = [a for a in fms if _lib.dist(m.pos, (a["x"], a["y"])) <= max(_B.FP_NEAR_START, _B.P782_START_D)]
        ends = [b for b in fms if _lib.dist(lpp, (b["x"], b["y"])) <= _B.FP_NEAR_DEST
                or (_lib.dist(lpp, (b["x"], b["y"])) <= _CONST.P767_RELAX_D and _lib.dist(lpp, (b["x"], b["y"])) <= d - 500
                    and _lib.dist(m.pos, (b["x"], b["y"])) >= 300)]
        return bool(starts and ends and any(b is not a for a in starts for b in ends))
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "p799err", 300, f"[P799] 出口检查出错：{repr(ex)[:80]}")
        return True


def _p762_hold_active(m):
    """P762：落地留守是否还有效（未超时）。返回 (落地点, 开始时间) 或 None；超时清掉。"""
    h = getattr(m, "_p762_hold", None)
    if not h:
        return None
    if time.time() - h[1] > _CONST.P762_HOLD_S:
        m._p762_hold = None
        _INF.log_every(m.a, "p762end", 60, f"[P762] 在落地点等了 {_CONST.P762_HOLD_S} 秒队长没来，放行原追队逻辑")
        return None
    return h


def chase_fly(m, party, lp, d):
    """P280：追队的人自己坐飞行点（只动自己，不 grab 别人）。起点：自己开过的、离自己 ≤STRAGGLER_FP_WALK 码的最近飞行点；
    终点：自己开过的、离队长 ≤FP_NEAR_DEST 码且比现在近 ≥300 码的最近飞行点。返回 True 表示动过身（走过去 / 起飞）。"""
    now = time.time()
    if now - getattr(m, "_chase_fly_at", 0) < _B.CHASE_FLY_RETRY or m.map != 0:
        return False
    if (m.st.get("life") or {}).get("state", "alive") != "alive":
        return False
    if _p545_hearth(m, party, lp, d):
        return True
    known = party.fp_known.get(m.name, set())
    return _DOM_movement_travel._chase_fly_rest(m, party, lp, d, known, now)

"""movement / travel：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401


def eta_txt(d, speed=None):
    """'预计 N 秒，HH:MM:SS 到' for a walk of d yards (1.3× for non-straight routes).
    P832：speed 给了就按实测速度（码/秒，含战斗和绕路）算，不再乘 1.3。"""
    sec = max(1, int(d / speed)) if speed else max(1, int(d * 1.3 / _B.RUN_SPEED))
    return f"预计 {sec // 60} 分 {sec % 60} 秒，{_B.time.strftime('%H:%M:%S', _B.time.localtime(_B.time.time() + sec))} 到" \
        if sec >= 60 else f"预计 {sec} 秒，{_B.time.strftime('%H:%M:%S', _B.time.localtime(_B.time.time() + sec))} 到"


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
        if c and _B.time.time() - c[0] < 600:
            return c[1]
        plan = m.a.call("path_plan", x=dest[0], y=dest[1], z=dest[2] if len(dest) > 2 and dest[2] is not None else m.pos[2])
        cps = (plan.get("checkpoints") or []) if isinstance(plan, dict) else []
        pts = [tuple(m.pos[:2])] + [(p["x"], p["y"]) for p in cps if p.get("x") is not None]
        n = sum(_B.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) if len(pts) > 1 else None
        if n is not None and cps:
            n += _B.dist(pts[-1], dest[:2])
        else:
            n = None
        if len(_B._PATH_LEN) > 500:
            _B._PATH_LEN.clear()
        _B._PATH_LEN[key] = (_B.time.time(), n)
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
    fms = [e for e in ents if "flightmaster" in (e.get("roles") or []) and e.get("distance", 99) < _B.FP_DISCOVER_R]
    fms = [e for e in fms if not (all(e["name"] in party.fp_known.get(x.name, set()) for x in party.members)
                                  and e["name"] in party.fp_node)]
    _p844 = party.__dict__.setdefault("_p844_block", {})    # P844：开飞行点连续没走到 → {npc: 解封时间}，2 小时，或队长到 NPC ≤30 码解除
    def _p844_blocked(nm, pos):
        try:
            if _p844.get(nm, 0) <= _B.time.time():
                return False
            if pos and _B.dist(m.pos, (pos[0], pos[1])) <= 30:
                _p844.pop(nm, None)
                return False
            _B.log_every(m.a, "p844blk:" + nm, 600, f"[P844] {nm} 开飞行点 10 分钟内 2 次没走到，{round((_p844[nm] - _B.time.time()) / 60)} 分钟内不再专程去开")
            return True
        except Exception:   # noqa: BLE001
            return False
    fms = [e for e in fms if not _p844_blocked(e["name"], e.get("pos"))]
    if not fms:
        tried = party.__dict__.setdefault("_fp_try", {})
        for f in _B._FMS:
            if f.get("map") != m.map or _B.dist(m.pos, (f["x"], f["y"])) > _B.FP_GUIDE_R:
                continue
            if _p844_blocked(f["npc"], (f["x"], f["y"])):
                continue
            if all(f["npc"] in party.fp_known.get(x.name, set()) for x in party.members):
                continue
            if _B.time.time() - tried.get(f["npc"], 0) < 1800:
                continue
            tried[f["npc"]] = _B.time.time()
            fms = [{"name": f["npc"], "pos": [f["x"], f["y"], f["z"]]}]
            break
    if not fms:
        return False
    fm = fms[0]
    before = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) \
        if party.members else set()
    _B.log(m.a, f"全队去 {fm['name']} 开飞行点")
    first = {}

    def fn(mem, ent):
        r = mem.a.call("flight_map", target=ent["id"])
        if isinstance(r, dict) and r.get("error"):
            _B.log(mem.a, f"[飞行] {ent['name']} 开点失败: {str(r['error'])[:80]}")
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
            _h = [t for t in party.__dict__.setdefault("_p844_hist", {}).get(fm["name"], []) if _B.time.time() - t < 600] + [_B.time.time()]
            party._p844_hist[fm["name"]] = _h
            if len(_h) >= 2:
                _p844[fm["name"]] = _B.time.time() + 7200
                party._p844_hist[fm["name"]] = []
                _B.log(m.a, f"[P844] {fm['name']} 开飞行点 10 分钟内 {len(_h)} 次没走到，2 小时内不再专程去（到 ≤30 码解除）")
    except Exception as ex844:   # noqa: BLE001
        _B.log_every(m.a, "p844err", 300, f"[P844] 判断出错：{repr(ex844)[:80]}")
    if fm["name"] not in party.fp_node and first.get("r") is not None:
        _B.log(m.a, f"[飞行] {fm['name']} 的 flight_map 返回里没认出当前航点 id，原文: {str(first['r'])[:300]}")
    after = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) \
        if party.members else set()
    far = party.__dict__.get("_far_skip") or {}
    if after - before and far:
        # P60 第 4 条：开了新飞行点，之前因为「飞不过去」跳过的交任务重新判断（Return to Lewis 6285）
        _B.log(m.a, f"[飞行] 全队开了新飞行点 {', '.join(sorted(after - before))}，"
                 f"清掉 {len(far)} 个「太远不专程去」的任务跳过记录，重新判断")
        far.clear()
    party.save()
    return True


def _slow_trip_reroute(m, party, p):
    """P96：A 从暴风城回 Westfall 直线翻山，1407 码走了 25 分钟以上（约 45 码/分，正常约 400 码/分）。
    maybe_fly / maybe_hearth 按直线距离判断不划算。这里记下这一趟的起点和时间，用时超过预计 2 倍、
    还剩 400 码以上时，用「直线距离 × 实际变慢的倍数」当走路成本重试一次（每趟最多一次）。"""
    spot = (round(p[0]), round(p[1]))
    now = _B.time.time()
    try:
        # P684：人在地铁图 369 里坐标和主世界不可比（剩 9016 码是假距离），暂停计时；出站后重新开始
        if m.map == 369 or (getattr(m.a, "_last_status", None) or {}).get("map") == 369:
            party._walk_obs = None
            _B.log_every(m.a, "p684walk", 300, "[P684] 在地铁图 369 里，赶路太慢计时暂停，出站后重新计时")
            return False
    except Exception as ex684:   # noqa: BLE001
        _B.log_every(m.a, "p684err", 300, f"[P684] 判断出错：{repr(ex684)[:80]}")
    d = _B.dist(m.pos, p)
    obs = party.__dict__.get("_walk_obs")
    if not obs or _B.dist(obs[0], spot) > 50 or now - obs[4] > 600:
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
    if tried or (el < _B.SLOW_TRIP_X * est and el < _B.SLOW_TRIP_MAX_S) or d < _B.SLOW_TRIP_LEFT:
        return False
    party._walk_obs = (spot0, t0, d0, True, now, paused)
    speed = max((d0 - d) / el, 0.3)                      # 码/秒
    slow = max(1.0, _B.RUN_SPEED / 1.3 / speed)
    _B.log(m.a, f"[赶路太慢] 去 {list(spot)} 已走 {round(el / 60)} 分钟（预计 {round(est / 60)} 分钟，"
             f"另有 {round(paused / 60)} 分钟在打怪 / 办事 / 断线不算），"
             f"实际 {round(speed * 60)} 码/分，按慢 {slow:.1f} 倍重算，试飞行 / 炉石")
    party._walk_slow = slow
    try:
        return bool(_B.maybe_hearth(m, party, list(p)))
    finally:
        party._walk_slow = 1.0


def _p789_stuck_names(party):
    """P789：10 分钟内被标记「同一卡点 ≥2 次且离队长近」的队员名集合（队长不为他们等 / 补接）。"""
    try:
        return {n for n, t in (party.__dict__.get("_p789_stuck") or {}).items() if _B.time.time() - t < _B.P789_STUCK_S}
    except Exception:   # noqa: BLE001
        return set()


def _route_reachable_fast(m, party, dest):
    """P102：不全程步行也能到 dest 吗——dest FP_NEAR_DEST 内有全队开过的飞行点、而且同一张图上还有另一个开过的
    飞行点（先走过去再飞），或者炉石点就在 dest 400 码内。只判断，不动身。"""
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    fms = [f for f in _B._FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
    ends = [f for f in fms if _B.dist(dest, (f["x"], f["y"])) <= _B.FP_NEAR_DEST]
    if any(a is not b for a in fms for b in ends):
        return True
    return bool(party.home) and _B.dist(party.home, dest) < 400


def _route_step_too_far(m, party, i, s, pos):
    """P102：路线第 i 步的 NPC ≥ROUTE_WALK_MAX 码、飞不到也炉石不到，或者这个 NPC 已记为走不到：
    记进 route_skip（2 小时内 revisit 也不选回来），不步行去。
    12:39 B 的第 145 步 Return to Brock 从 Thelsamar 步行 1882 码去铁炉堡 Gryth Thurden，路上团灭。"""
    if not pos:
        return False
    npc = s.get("npc")
    d = _B.dist(m.pos, pos)
    unreach = npc and getattr(party, "_npc_skip", {}).get(npc, 0) > _B.time.time()
    if not unreach and (d < _B.ROUTE_WALK_MAX or _route_reachable_fast(m, party, pos)):
        return False
    party.route_skip.add(i)
    party.__dict__.setdefault("_revisit", {})[i] = _B.time.time()
    party.save()
    why = f"{npc} 已记为走不到" if unreach else f"{npc or ''} {round(d)} 码外，飞不到也炉石不到"
    _B.log(m.a, f"[路线] 第 {i} 步 {s.get('action')} {s.get('quest')}：{why}，不步行专程去，跳过")
    return True


def fly_budget_used(party):
    """P382：最近 60 分钟 maybe_fly 的起飞次数（所有起飞统一计数）。"""
    now = _B.time.time()
    return len([t for t in party.__dict__.get("_fly_ts", []) if now - t < 3600])


def maybe_fly(m, party, dest):
    """目的地很远、出发点和目的地附近都有全队开过的飞行点、而且能省 FLY_MIN_SAVE 码以上时，全队飞过去。"""
    if not dest or any(x.st.get("combat") for x in party.members):
        return False
    try:                                        # P531：队长阵亡 / 灵魂时不全队起飞（19:50:55 同秒「队长阵亡取消赶路」与「全队飞行」）
        if party.leader and not party._alive(party.leader):
            _B.log_every(m.a, "p531_ld", 120, "[P531] 队长阵亡 / 灵魂，不起飞（等队长复活再决定）")
            return False
    except Exception as ex531:   # noqa: BLE001
        _B.log_every(m.a, "p531_lderr", 600, f"[P531] 队长状态检查出错：{repr(ex531)[:80]}")
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    fms = [f for f in _B._FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
    if len(fms) < 2:
        return False
    here = lambda f: (f["x"], f["y"], f["z"])  # noqa: E731
    slow = getattr(party, "_walk_slow", 1.0) or 1.0      # P96：赶路实际变慢的倍数（默认 1）
    walk = _B.dist(m.pos, dest) * slow
    # 用户 2026-11-22「太远的，用飞行点的交通工具」：直线 ≥FLY_FAR_WALK 码的长途不再要求起飞点 900 码内、
    # 落地点离目的地 600 码内，只按总路程选；走路段按 WALK_DETOUR 折算绕路，省 FLY_MIN_SAVE_FAR 码以上就飞
    far_trip = _B.dist(m.pos, dest) >= _B.FLY_FAR_WALK
    # P294：去同一目的地（150 码内）3 小时内步行没走到过（Old Jug：01:08–01:10 两趟寻路都停在 [-8843,488]、
    # 23:34 也没走到），再去时按长途处理：不限起降点远近、不要求省 FLY_MIN_SAVE 码，只要落地点比现在近 FLY_MIN_SAVE_FAR 码
    _now = _B.time.time()
    walk_blocked = any(_B.dist(w[0], dest[:2]) <= 150 and _now - w[1] < 3 * 3600
                       for w in party.__dict__.get("_walk_fail", []))
    _trap830 = _B._p830_trapped(m.pos)
    if _trap830 and _B.dist(m.pos, dest) >= _B.FLY_MIN_SAVE_FAR and (dest[2] if len(dest) > 2 and dest[2] is not None else 0) <= 480:
        # P830：城内步行出口全是永久卡点，等同「步行没走到过」：不限起降点远近，落地点比现在近就飞，P528 不再用直线判走路
        walk_blocked = True
        _B.log_every(m.a, "p830trap", 600, f"[P830] 队长在山体内 {[round(v) for v in m.pos[:3]]}，附近永久卡点 {[round(v) for v in _trap830]}，步行出城视为不可达，按「步行没走到过」选飞行")
    else:
        _trap830 = None
    if walk_blocked:
        far_trip = True
    wk = _B.WALK_DETOUR if far_trip else 1.0
    walk *= wk
    # 用户 2026-11-25「飞行判断改用寻路实际路程」：12:00 暴风城去 Westfall 北边的 Rusty Harvest Golem，直线约 1070 码，
    # 按直线算「走路更近」，实际要绕 Elwynn 北坡，卡了 20 多分钟。直线 ≥FLY_PATH_MIN 码时问服务器寻路的实际路程，
    # 实际路程比直线（× 绕路系数）还长就按实际路程算，落地点的距离限制也放宽到「比现在近 200 码」
    _pl = _path_len(m, dest) if _B.dist(m.pos, dest) >= _B.FLY_PATH_MIN else None
    if _pl and _pl * slow > walk:
        walk = _pl * slow
    # P96：变慢时落地点的距离限制放宽到「比现在继续走近」
    try:      # P603：目的地在刚被 _high_zone_guard 退回的 30 级 / 25 级区（30 分钟内）时不发全队飞令，免得退回后又原样飞进去
        for _bx, _by, _bu, _br in party.__dict__.get("_hz_ban", []):
            if _bu > _B.time.time() and _B.dist(dest, (_bx, _by)) < _br:
                _B.log_every(m.a, f"p603fly:{round(_bx)}:{round(_by)}", 300,
                          f"[P603] 目的地 {[round(dest[0]), round(dest[1])]} 离刚退回的高等级区 ({round(_bx)},{round(_by)}) 只有 {round(_B.dist(dest, (_bx, _by)))} 码，30 分钟内不飞过去")
                return False
    except Exception as ex603f:   # noqa: BLE001
        _B.log_every(m.a, "p603ferr", 600, f"[P603] 飞行目的地检查出错：{repr(ex603f)[:80]}")
    near_dest = _B.FP_NEAR_DEST if slow <= 1.0 else max(_B.FP_NEAR_DEST, _B.dist(m.pos, dest) - 200)
    if _pl and _pl > _B.dist(m.pos, dest) * 1.2:
        near_dest = max(near_dest, _B.dist(m.pos, dest) - 200)
    if far_trip:
        near_dest = 1e9
    # 起降点组合按「走到起飞点 + 飞行折算 + 落地后走到目的地」最短来选，不再只看离自己最近的那个飞行点。
    # 2026-11-19：起飞点必须在 250 码内，全天只飞了 1 次；飞行速度约是跑步的 4 倍，飞行距离按 1/4 折算。
    best = None
    try:      # P805：离队长 ≤300 码就有已开飞行点时，不改选离队长 >600 码的起飞点（Thorgrum 被 P489/P619 冷却挡住后改选 1900 码外的 Gryth，步行爬山脊卡 17 分钟）
        _p805_near = [f for f in fms if _B.dist(m.pos, here(f)) <= 300]
    except Exception as ex805:   # noqa: BLE001
        _p805_near = []
        _B.log_every(m.a, "p805err", 300, f"[P805] 近点检查出错：{repr(ex805)[:80]}")
    for a in fms:
        wa = _B.dist(m.pos, here(a))
        if wa > _B.FP_NEAR_START and not far_trip:
            continue
        if wa > 600 and _p805_near and a not in _p805_near:      # P805
            _B.log_every(m.a, f"p805:{a['npc']}", 300,
                      f"[P805] 起飞点 {a['npc']} 离队长 {round(wa)} 码，而 {_p805_near[0]['npc']} 就在 {round(_B.dist(m.pos, here(_p805_near[0])))} 码内"
                      f"（冷却中则等冷却结束），不改选远处起飞点")
            continue
        try:      # P619：起飞点已被记为「连续走不到」（_npc_skip）时不当起飞点：at_npc 会直接返回 {}，全队没人起飞却照发飞令（21:01 Dungar 刚记 27 分钟不去又选它）
            if wa > 150 and party.__dict__.get("_npc_skip", {}).get(a["npc"], 0) > _B.time.time() and not _B._p724_unblock(party, a["npc"], wa):
                _B.log_every(m.a, f"p619skip:{a['npc']}", 300, f"[P619] 起飞点 {a['npc']} 记为走不到（离队长 {round(wa)} 码），不选它起飞，换其它起飞点或走路")
                continue
        except Exception:   # noqa: BLE001
            pass
        try:      # P716：去起飞点的步行路线有高级怪 / 死亡点时 at_npc 会 P590 当场拒绝，全队没人动却被记「没起飞」（16:16:38 Thor 1643 码外）；选点时就不选
            if wa > 300 and not getattr(party, "_hearthing", False):
                _r716 = party._p590_route_risk(a["npc"], here(a))
                if _r716 and "死亡点" in _r716 and "（1 人次）" in _r716:      # P791：只有 1 人次的死亡点不拦起飞点（Thorgrum 被 [-5348,-2637] 1 人次拦了 2 小时）
                    _B.log_every(m.a, f"p791d:{a['npc']}", 600, f"[P791] 起飞点 {a['npc']} 路线仅 1 人次死亡点，不拦：{_r716}")
                    _r716 = None
                if _r716:
                    _B.log_every(m.a, f"p716sel:{a['npc']}", 300, f"[P716] 起飞点 {a['npc']}（{round(wa)} 码）步行路线{_r716}，不选它起飞，换其它起飞点或走路")
                    continue
        except Exception as ex716s:   # noqa: BLE001
            _B.log_every(m.a, "p716err", 300, f"[P716] 起飞点路线检查出错：{repr(ex716s)[:80]}")
        try:                                             # P528：起飞点在高等级区（Darkshire 25 级）也不选，要先穿过去
            _alv = _B._area_level(m.map, here(a))
            _plv0 = min([x.level for x in party.members if x.level] or [m.level or 1])
            if _alv is not None and _alv >= _plv0 + _B.HIGH_ZONE_ABOVE and wa > 150:
                continue
        except Exception:   # noqa: BLE001
            pass
        for b in fms:
            if b is a or _B.dist(dest, here(b)) > near_dest:
                continue
            # P726：起飞点就在目的地旁（<150 码），或落地点不比起飞点更近目的地：不是真的省路（19:11 从 Dungar Longdrink 飞 Thor 去 Dungar 旁）
            # P791：起飞点在山体里（z>480，铁炉堡）时直线比较不成立（走路出不了山体），改由下面「落地点到目的地 ≤ 步行实际路程 − FLY_MIN_SAVE_FAR」判
            # P821：队长在铁炉堡城内但离 Gryth 319 码（>300）时，直线比较仍否决 Thelsamar 落地，队伍 40 分钟没出铁炉堡；城内范围放宽到 500 码
            _elev791 = (here(a)[2] or 0) > 480 and (m.pos[2] or 0) > 480 and wa <= 500
            if _elev791 and wa > 300:
                _B.log_every(m.a, f"p821:{a['npc']}:{b['npc']}", 600, f"[P821] 城内起飞点 {a['npc']} 离队长 {round(wa)} 码（>300），按山体内规则放行 → {b['npc']}")
            if _B.dist(here(a), dest) < 150 or (_B.dist(here(b), dest) >= _B.dist(here(a), dest) and not _elev791):
                _B.log_every(m.a, f"p726a:{a['npc']}:{b['npc']}", 600, f"[P726] 不选 {a['npc']} → {b['npc']}：起飞点离目的地 {round(_B.dist(here(a), dest))} 码，落地点不更近")
                continue
            try:      # P786：起飞点的 flight_map 目的地里没有 b（铁炉堡飞不到 Lakeshire）就不进候选，免得宣布全队飞行后每人「不能直飞」
                # P958：飞行网络固定，这里改读 12 小时的 _fp_dests_long（原 30 分钟 TTL 一过就又选这一对：Shellei → Thor / Gryth → Thor 隔 5 分钟失败一次）
                _d786 = party.__dict__.get("_fp_dests_long", {}).get(a["npc"])
                if _d786 and _B.time.time() - _d786[0] < 12 * 3600 and party.fp_node.get(b["npc"]) not in _d786[1]:
                    _B.log_every(m.a, f"p786:{a['npc']}:{b['npc']}", 600, f"[P786] {a['npc']} 的航线里没有 {b['npc']}，不选这一对")
                    continue
                _nd786 = party.__dict__.get("_p786_nodest", {}).get((a["npc"], b["npc"]), 0)      # P786：上次没拿到目的地列表就失败的一对
                if _B.time.time() - _nd786 < _B.P786_DESTS_TTL:
                    _B.log_every(m.a, f"p786nd:{a['npc']}:{b['npc']}", 600, f"[P786] {a['npc']} → {b['npc']} {round(_B.time.time() - _nd786)} 秒前没拿到航线列表就失败，不再选这一对")
                    continue
            except Exception as ex786:   # noqa: BLE001
                _B.log_every(m.a, "p786err2", 300, f"[P786] 航线过滤出错：{repr(ex786)[:80]}")
            try:      # P619：这条飞行刚有人「没起飞」，10 分钟内不再发同一道全队飞令（13:20–13:48 同一对飞行点发了 5 次）
                _t619 = party.__dict__.get("_p619_tried", {}).get((a["npc"], b["npc"]), 0)
                if _B.time.time() - _t619 < _B.P619_TRIED_S:
                    _B.log_every(m.a, f"p619:{a['npc']}:{b['npc']}", 300,
                              f"[P619] {a['npc']} → {b['npc']} {round(_B.time.time() - _t619)} 秒前有人没起飞，{_B.P619_TRIED_S // 60} 分钟内不再发全队飞令")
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
                if _blv is not None and _blv >= _plv + _B.HIGH_ZONE_ABOVE and _B.dist(dest, here(b)) > _B.FP_HZ_DEST_OK:
                    _B.log_every(m.a, f"fly_hz:{b['npc']}", 600,
                              f"[飞行] 不飞 {b['npc']}：落地点是 {_blv} 级区域（队伍最低 {_plv} 级）")
                    continue
            except Exception:   # noqa: BLE001
                pass
            # 11-22 18:01：去 Rolf's corpse 按「慢 17.9 倍」重算，算出从暴风城飞回哨兵岭「少走 38057 码」，落地点离目标更远。
            # 长途时落地点必须比现在离目标近 FLY_MIN_SAVE_FAR 码以上
            _p830ok = False
            try:      # P830 重开：队长在山体里（_trap830）时「比现在近多少」没有意义（山体里的直线距离不是步行路程）；落地点不在山体里且离目的地 ≤2500 码就放行
                _p830ok = bool(_trap830) and not _B._p830_trapped(here(b)) and _B.dist(here(b), dest) <= 2500
                if bool(_trap830) and not _p830ok and not _B._p830_trapped(here(b)) and _B.dist(here(b), dest) <= _B.P958_TRANSIT_MAX:
                    _d958 = _B._p958_next_hop(party, fms, b, dest)      # P958：落地点 2500–3500 码但它的航线里有 ≤2500 码的点（Dungar 2652 码 → Thor），当三段中转放行
                    if _d958:
                        _p830ok = True
                        _B.log_every(m.a, f"p958:{a['npc']}:{b['npc']}", 600,
                                  f"[P958] 三段飞行：{a['npc']} → {b['npc']}（离目的地 {round(_B.dist(here(b), dest))} 码，中转）→ {_d958['npc']}（{round(_B.dist(here(_d958), dest))} 码）→ 目的地，第一段放行")
                if _p830ok:
                    _B.log_every(m.a, f"p830ok:{a['npc']}:{b['npc']}", 600,
                              f"[P830] 山体内出城 {a['npc']} → {b['npc']}：落地点不在山体内、离目的地 {round(_B.dist(here(b), dest))} 码（≤2500），不比「现在近多少」，放行")
            except Exception as ex830o:   # noqa: BLE001
                _B.log_every(m.a, "p830oerr", 300, f"[P830] 放行检查出错：{repr(ex830o)[:80]}")
            if _p830ok:
                pass
            elif _elev791:      # P791：山体里起飞，参照物换成步行实际路程（_pl，查不到就不比），落地点到目的地的直线要比它短 FLY_MIN_SAVE_FAR 码
                if _pl and _B.dist(here(b), dest) > _pl - _B.FLY_MIN_SAVE_FAR:
                    continue
                _B.log_every(m.a, f"p791:{a['npc']}:{b['npc']}", 600,
                          f"[P791] 山体内起飞 {a['npc']} → {b['npc']}：落地点离目的地 {round(_B.dist(here(b), dest))} 码，步行路程 {round(_pl) if _pl else '?'} 码，放行")
            elif far_trip and _B.dist(here(b), dest) > _B.dist(m.pos, dest) - (_B.P512_MIN_CLOSER if walk_blocked else _B.FLY_MIN_SAVE_FAR):
                continue
            try:      # P830：落地点又在铁炉堡山体里（步行出口是卡点）而目的地在城外 600 码以上，不选（22:36 从 Thelsamar 飞回 Gryth）
                _p932c = None
                if _B.dist(here(b), dest) > 600 and _B._p830_trapped(here(b)):
                    try:      # P932：b 是中转点（b 的航线里有离目的地 ≤2500 码、不在山体内的起飞点 c）时放行第一段，落地后第二段由上面的 P830 放行 b → c
                        # 航线缓存 12 小时内有效；没有缓存（没读过 b 的 flight_map）仍按原规则不选。解除：缓存过期或 b 的航线里没有合格 c
                        _dl932 = party.__dict__.get("_fp_dests_long", {}).get(b["npc"])
                        if _dl932 and _B.time.time() - _dl932[0] < 12 * 3600:
                            _p932c = next((f for f in fms if f is not b and party.fp_node.get(f["npc"]) in _dl932[1]
                                           and _B.dist(here(f), dest) <= 2500 and not _B._p830_trapped(here(f))), None)
                    except Exception as ex932:   # noqa: BLE001
                        _B.log_every(m.a, "p932err", 300, f"[P932] 两段飞行检查出错：{repr(ex932)[:80]}")
                    if not _p932c:      # P958：c 本身 >2500 码但 c 的航线里有 ≤2500 码的 d（Gryth → Dungar → Thor），也当中转放行
                        try:
                            _dl958 = party.__dict__.get("_fp_dests_long", {}).get(b["npc"])
                            if _dl958 and _B.time.time() - _dl958[0] < 12 * 3600:
                                for _f958 in fms:
                                    if _f958 is not b and party.fp_node.get(_f958["npc"]) in _dl958[1] and _B.dist(here(_f958), dest) <= _B.P958_TRANSIT_MAX \
                                            and not _B._p830_trapped(here(_f958)) and _B._p958_next_hop(party, fms, _f958, dest):
                                        _p932c = _f958
                                        break
                        except Exception as ex958b:   # noqa: BLE001
                            _B.log_every(m.a, "p958err", 300, f"[P958] 三段飞行检查出错：{repr(ex958b)[:80]}")
                    if _p932c:
                        _B.log_every(m.a, f"p932:{a['npc']}:{b['npc']}", 600,
                                  f"[P932] 两段飞行：{a['npc']} → {b['npc']}（山体内中转）→ {_p932c['npc']}（离目的地 {round(_B.dist(here(_p932c), dest))} 码），第一段放行")
                if _B.dist(here(b), dest) > 600 and _B._p830_trapped(here(b)) and not _p932c:
                    _B.log_every(m.a, f"p830b:{b['npc']}", 600, f"[P830] 落地点 {b['npc']} 在山体内且离目的地 {round(_B.dist(here(b), dest))} 码，出城要步行，不选")
                    continue
            except Exception as ex830:   # noqa: BLE001
                _B.log_every(m.a, "p830err", 300, f"[P830] 落地点检查出错：{repr(ex830)[:80]}")
            cost = (wa + _B.dist(here(b), dest)) * wk + _B.dist(here(a), here(b)) * _B.FLY_COST
            if best is None or cost < best[0]:
                best = (cost, a, b)
    if best is None:
        _p758_mark_walk(m, party, dest, "没有可用的飞行组合")
        return False
    cost, a, b = best
    saved = walk - cost
    try:                                        # P531：「少走约」不能大于实际剩余路程（19:41 少走 8047 码、剩 1596 码；19:50 少走 34854 码、剩 1637 码）。
        # 慢倍数只用来判断走路成本够不够高；落地点不比现在近就是估算错误，不飞；否则日志里的少走码数封顶为剩余路程
        _rem = max(_B.dist(m.pos, dest), _pl or 0)
        if saved > _rem:
            if _B.dist(here(b), dest) >= _B.dist(m.pos, dest):
                _B.log_every(m.a, f"p531:{round(dest[0])}:{round(dest[1])}", 600,
                          f"[P531] {a['npc']} → {b['npc']} 估算少走 {round(saved)} 码 > 剩余 {round(_rem)} 码，且落地点不比现在近，当作估算错误，不飞")
                return False
            saved = _rem
    except Exception as ex531:   # noqa: BLE001
        _B.log_every(m.a, "p531err", 600, f"[P531] 少走码数封顶出错：{repr(ex531)[:80]}")
    if walk_blocked and saved <= 0 and not _trap830:      # P830：步行出城不可达时，直线省路比较无意义
        # P528：19:20 Blackrock Menace 只剩一个刷新点，「步行没走到过」选了 Felicia Maline → Ariena（少走 -1934 码），
        # 全队先往 Darkshire 走，队伍拆成三截，20 分钟 0 战斗。改飞也要比走路省
        _B.log_every(m.a, f"p528:{round(dest[0])}:{round(dest[1])}", 600,
                  f"[P528] 步行没走到过，但最好的飞法 {a['npc']} → {b['npc']} 比走路还远 {round(-saved)} 码，不飞")
        return False
    if walk_blocked:
        _B.log_every(m.a, f"p294:{round(dest[0])}:{round(dest[1])}", 300,
                  f"[P294] 步行去 {[round(dest[0]), round(dest[1])]} 没走到过，改飞：{a['npc']} → {b['npc']}"
                  f"（落地点离目的地 {round(_B.dist(here(b), dest))} 码，直接走约 {round(walk)} 码）")
    elif saved < (_B.FLY_MIN_SAVE_FAR if far_trip else _B.FLY_MIN_SAVE):
        _p758_mark_walk(m, party, dest, f"最好的飞法只省约 {round(saved)} 码")
        if far_trip:
            _B.log_every(m.a, f"nofly:{round(dest[0])}:{round(dest[1])}", 900,
                      f"[飞行] 去 {[round(dest[0]), round(dest[1])]}（{round(_B.dist(m.pos, dest))} 码）：最好的是 "
                      f"{a['npc']} → {b['npc']}，只省约 {round(saved)} 码，走路")
        return False
    # P267：22:08–22:14 全队在 Dungar Longdrink ↔ Thor 之间 4 次反向飞行（落地后目的地换到另一座城），没落地干活。
    # 5 分钟内不从刚降落的飞行点飞回刚起飞的飞行点；这时按当前目的地走路，不再反向飞
    _lf = getattr(party, "_last_fly", None)
    if _lf and _B.time.time() - _lf[2] < _B.FLY_REVERSE_BLOCK_S and a["npc"] == _lf[1] and b["npc"] == _lf[0]:
        _B.log_every(m.a, "fly_reverse", 120,
                  f"[飞行] 刚从 {b['npc']} 飞到 {a['npc']}（{round(_B.time.time() - _lf[2])} 秒前），不立刻飞回；"
                  f"目的地 {[round(dest[0]), round(dest[1])]}，走路")
        return False
    node = party.fp_node[b["npc"]]
    _B.log(m.a, f"全队从 {a['npc']} 飞到 {b['npc']}（少走约 {round(saved)} 码；目的地 {[round(dest[0]), round(dest[1])]}，"
             f"离落地点 {round(_B.dist(here(b), dest))} 码）")
    ok = {}      # P726：_last_fly / _fly_ts 挪到 at_npc 之后、有人起飞成功才记（原来选中就记，递归 262 层记了 262 次）

    def fn(mem, ent):
        try:      # P833：队员离飞行管理员 250–316 码就读 flight_map，服务器回「not a flight master in range」被当成没有航线（23:49:07）。
            # 先走到 8 码内再读；仍回 in range 错误就走近重试一次，不当成「没有目的地列表」
            _p734_close_in(mem.a, ent, "起飞")
        except Exception as ex833:   # noqa: BLE001
            _B.log_every(mem.a, "p833err", 300, f"[P833] 起飞前走近出错：{repr(ex833)[:80]}")
        r = mem.a.call("flight_map", target=ent["id"])
        _nr833 = "not a flight master in range" in str(r)
        if _nr833:
            try:
                _B.log_every(mem.a, f"p833:{a['npc']}", 120, f"[P833] {a['npc']} 的 flight_map 回「不在飞行管理员射程内」，再走近一次重读")
                _p734_close_in(mem.a, ent, "起飞(重试)")
                r = mem.a.call("flight_map", target=ent["id"])
                _nr833 = "not a flight master in range" in str(r)
            except Exception as ex833b:   # noqa: BLE001
                _B.log_every(mem.a, "p833err2", 300, f"[P833] 重读 flight_map 出错：{repr(ex833b)[:80]}")
        _, dests = _fp_nodes(r)
        _p786_note_dests(party, a["npc"], r)   # P786
        if _nr833 and not dests:
            # P833：仍在射程外只是人没到位，不是航线不存在：不写 _p786_nodest 封禁；返回 False 交 P619 重试 / P619 冷却
            _B.log_every(mem.a, f"p833b:{a['npc']}", 120, f"[P833] {a['npc']} 走近后 flight_map 仍回射程外，本次没起飞，不记「无航线」封禁")
            return False
        if not any(d.get("id") == node for d in dests):
            _B.log(mem.a, f"[飞行] 从 {a['npc']} 不能直飞 {b['npc']}，改走路")
            try:      # P786：复查无效（缓存只在 flight_map 有目的地列表时才写，返回错误 / 空列表时 maybe_fly 反复选同一对：18:37、18:57、19:08 三次）。
                # 没拿到目的地列表时记下这一对，P786_DESTS_TTL 内选 (a,b) 不再选它，并把原文写进日志查原因
                if not dests:
                    party.__dict__.setdefault("_p786_nodest", {})[(a["npc"], b["npc"])] = _B.time.time()
                    _B.log_every(mem.a, f"p786raw:{a['npc']}", 300, f"[P786] {a['npc']} 的 flight_map 没有目的地列表，原文: {str(r)[:200]}；{_B.P786_DESTS_TTL // 60} 分钟内不再选 {a['npc']} → {b['npc']}")
            except Exception as ex786b:   # noqa: BLE001
                _B.log_every(mem.a, "p786err3", 300, f"[P786] 记录无航线出错：{repr(ex786b)[:80]}")
            return False
        r = mem.a.call("fly", target=ent["id"], destination=node)
        ok[mem.name] = not (isinstance(r, dict) and r.get("error"))
        if not ok[mem.name]:
            _B.log(mem.a, f"[飞行] 起飞失败: {str(r.get('error'))[:80]}")
            _p739_flight_fail(mem, r)   # P739
        return ok[mem.name]
    _t716 = _B.time.time()
    party.at_npc(a["npc"], [a["x"], a["y"], a["z"]], fn)
    _unr706 = set()
    _refused716 = False
    try:      # P716：at_npc 几秒内就空手返回且起飞点已进 _npc_skip（P590 路线风险 / 连续没走到）：根本没人出发，不是没起飞，
        # 不进下面的「没起飞，重试」、不记 P619 tried（原来同一秒误判全队没起飞，还连带把起飞点记成走不到）
        if not any(ok.values()) and _B.time.time() - _t716 < 8 and party.__dict__.get("_npc_skip", {}).get(a["npc"], 0) > _B.time.time():
            _refused716 = True
            for x in party.members:
                x._p706_unreached = (a["npc"], _B.time.time())
            _B.log(m.a, f"[P716] at_npc 当场拒绝去 {a['npc']}（{round(_B.time.time() - _t716, 1)} 秒，起飞点已封），没人出发，不算没起飞、不重试")
    except Exception as ex716:   # noqa: BLE001
        _B.log_every(m.a, "p716err2", 300, f"[P716] 判断 at_npc 拒绝出错：{repr(ex716)[:80]}")
    try:      # P619：队长没起飞（ok 里没有他或起飞失败）时，先让没起飞的人重试一次；队长已飞走则不重试（at_npc 会把队长拉回来）
        _nf = {x.name for x in party.members if not ok.get(x.name)}
        # P706：没起飞的人里有「根本没走到起飞点」的（at_npc 里记了 _p706_unreached）：步行没到不算飞行失败，
        # 不受「有人在战斗就不重试」限制（at_npc 自己会先打完再走），也不记 P619 冷却
        try:      # P732：灵魂 / 死亡的人不进重试名单（他们走自己的复活流程）
            _gh732 = {x.name for x in party.members if x.name in _nf and (x.st.get("life") or {}).get("state", "alive") != "alive"}
            if _gh732:
                _B.log_every(m.a, "p732retry", 120, f"[P732] {', '.join(sorted(_gh732))} 是灵魂 / 死亡状态，不列入没起飞重试名单")
                _nf = _nf - _gh732
        except Exception as ex732:   # noqa: BLE001
            _B.log_every(m.a, "p732err2", 300, f"[P732] 重试名单剔除灵魂出错：{repr(ex732)[:80]}")
        _unr706 = {x.name for x in party.members if x.name in _nf and (getattr(x, "_p706_unreached", None) or ("",))[0] == a["npc"]}
        # P1003：P826 的 10 分钟从第一次「没走到」起算，每次重试前就查（原来只在飞行失败返回后查，跨两轮 14 分钟才触发）；
        # 超时这里不再重试，后面 P826 分支会记 P619 冷却换起飞点。只减少重试，不阻止任何行程
        _over826 = False
        try:
            _e1003 = party.__dict__.get("_p826_walk_first", {}).get(a["npc"])
            if _unr706 and _e1003 and _B.time.time() - _e1003[0] > 600 and _B.time.time() - _e1003[1] <= 900:
                _over826 = True
                _B.log(m.a, f"[P1003] {a['npc']} 「没走到再飞」已续 {round((_B.time.time() - _e1003[0]) / 60)} 分钟，重试前就停，记 P619 冷却")
        except Exception as ex1003:   # noqa: BLE001
            _B.log_every(m.a, "p1003err", 300, f"[P1003] 重试前超时判断出错：{repr(ex1003)[:80]}")
        if _nf and not _over826 and not _refused716 and party.leader.name in _nf and (_unr706 or not any(x.get("combat") for x in (y.st for y in party.members))):
            if _unr706:
                _B.log(m.a, f"[P706] {', '.join(sorted(_unr706))} 没走到 {a['npc']}（不是起飞失败），重新走过去再飞，不记 P619 冷却")
            try:      # P730：离起飞点 >1500 码或复活虚弱的队员不派去步行（19:48 a5 复活后步行 3000 码去 Dungar，死在 Bellygrub 营地边），交给 follower_tick 的 chase_fly 走最近飞行点
                _far730 = {x.name for x in party.members if x.name in _nf and x is not party.leader
                           and (_B.dist(x.pos, (a["x"], a["y"])) > _B.P730_RETRY_MAX_D or _B.res_sick_left(x) > 0)}
                if _far730:
                    _B.log(m.a, f"[P730] {', '.join(sorted(_far730))} 离 {a['npc']} 太远（>{_B.P730_RETRY_MAX_D} 码）或复活虚弱，不派去步行重试，"
                             f"交追队飞行（chase_fly）走最近飞行点")
                    _nf = _nf - _far730
            except Exception as ex730:   # noqa: BLE001
                _B.log_every(m.a, "p730err", 300, f"[P730] 剔除远处队员出错：{repr(ex730)[:80]}")
            _B.log(m.a, f"[P619] {', '.join(sorted(_nf))} 没起飞，重试一次（走到 {a['npc']} 旁再飞）")
            party.at_npc(a["npc"], [a["x"], a["y"], a["z"]], fn, only=_nf)
    except Exception as ex619:   # noqa: BLE001
        _B.log_every(m.a, "p619err", 300, f"[P619] 重试起飞出错：{repr(ex619)[:80]}")
    # P706：重试后仍没起飞的人里，哪些其实是没走到起飞点（步行没到，不是飞行失败）
    _unr706 = {x.name for x in party.members if not ok.get(x.name) and (getattr(x, "_p706_unreached", None) or ("",))[0] == a["npc"]}
    _walk706 = bool(_unr706) and all(x.name in _unr706 for x in party.members if not ok.get(x.name))
    if ok and any(ok.values()):
        party._last_fly = (a["npc"], b["npc"], _B.time.time())
        party._last_fly_ok = {n for n, v in ok.items() if v}     # P936：记下这趟谁飞上了，没飞上的人 follower_tick 自己飞同一落地点
        party.__dict__.setdefault("_fly_ts", []).append(_B.time.time())     # P382：60 分钟飞行预算（P726：成功起飞才记）
    if not ok or not any(ok.values()):
        # P826：「没走到，重新走过去再飞」同一起飞点最多续 10 分钟（原来 18:57–19:25 续了 28 分钟），超过就记 P619 冷却
        _w826 = party.__dict__.setdefault("_p826_walk_first", {})
        _f826 = None
        if _walk706:
            _e826 = _w826.get(a["npc"])
            if not _e826 or _B.time.time() - _e826[1] > 900:     # 两次之间隔 >15 分钟算新一轮
                _e826 = [_B.time.time(), _B.time.time()]
            _e826[1] = _B.time.time()
            _w826[a["npc"]] = _e826
            _f826 = _e826[0]
        if _walk706 and _B.time.time() - _f826 > 600:
            _B.log(m.a, f"[P826] {a['npc']} 「没走到再飞」已重试 {round((_B.time.time() - _f826) / 60)} 分钟，记 P619 冷却，不再续")
            _w826.pop(a["npc"], None)
            _walk706 = False
        if _walk706:
            _B.log(m.a, f"[P706] {', '.join(sorted(_unr706))} 重试后仍没走到 {a['npc']}，不记 P619 冷却（不是起飞失败）")
        else:
            party.__dict__.setdefault("_p619_tried", {})[(a["npc"], b["npc"])] = _B.time.time()     # P619：一个都没飞起来也记 tried
        return bool(ok) and any(ok.values())
    t_end = _B.time.time() + 600
    bp = (b["x"], b["y"], b["z"])
    while _B.time.time() < t_end:                 # 飞行中不能行动：等全队落地
        _B.time.sleep(5)
        _sts = [x.status() or {} for x in party.members]
        if not any(s.get("flying") for s in _sts):
            break
        # 11-22 18:01：全队已站在 Thor 旁、服务器 status 说没在飞，队长线程仍在这里等满 10 分钟（有人的 status
        # 读超时沿用了旧的 flying=True）。全队都在落地点 60 码内也算落地
        if all((s.get("pos") or {}) and _B.dist(((s.get("pos") or {}).get("x", 0), (s.get("pos") or {}).get("y", 0)),
                                             bp[:2]) < 60 for s in _sts):
            break
    # P122：法师比队长晚约 1 分钟起飞，队长落地时他还在空中或刚落地，核对太早。起飞成功的人离 B >150 码时
    # 最多再等 90 秒（每 5 秒各自查 status），等他们飞到或确定不再飞
    t_grace = _B.time.time() + 90
    while _B.time.time() < t_grace:
        far = []
        for x in party.members:
            if not ok.get(x.name):
                continue
            s = x.status() or {}
            p = s.get("pos") or {}
            if s.get("flying") or (p and _B.dist((p.get("x", 0), p.get("y", 0)), bp[:2]) > 150):
                far.append(x.name)
        if not far:
            break
        _B.log_every(m.a, "fly_grace", 30, f"[飞行] 等 {'/'.join(far)} 落地（最多 90 秒）")
        _B.time.sleep(5)
    # P119：16:33 全队飞铁炉堡，法师没到 Gryth Thurden，16:35:58 仍写「全队已到」，他一个人从 Thelsamar
    # 步行追 1600 码，穿 Stonesplinter 区被围死。落地后逐个核对：没起飞、起飞失败、或离 B >150 码的，
    # 记为没跟上，交给 straggler_fly（P116）让他自己飞过来，不让他步行追
    lag = []
    for x in party.members:
        st = x.status() or {}
        p = st.get("pos") or {}
        d = _B.dist((p.get("x", 0), p.get("y", 0)), bp[:2]) if p else 99999
        if not ok.get(x.name) or d > 150:
            lag.append((x, d))
    if not lag:
        _B.log(m.a, f"全队已到 {b['npc']}")
        try:      # P677：全队已落在 b：之前对 b 的「走不到」封禁作废，否则 P619 拒绝把它当起飞点
            if party.__dict__.get("_npc_skip", {}).pop(b["npc"], None):
                _B.log_every(m.a, f"p677c:{b['npc']}", 300, f"[P677] 全队已到 {b['npc']}，清掉它的「走不到」封禁")
        except Exception as ex677:   # noqa: BLE001
            _B.log_every(m.a, "p677err2", 600, f"[P677] 清封禁出错：{repr(ex677)[:80]}")
        return True
    lead_lag = next((d for x, d in lag if x is party.leader), None)
    try:      # P619：重试后仍有人没起飞，这对飞行点记 10 分钟 tried；队长没起飞时追队飞行也不飞他所在的起点
        if (any(not ok.get(x.name) for x, _d in lag) or lead_lag is not None) and not _walk706:   # P706：只是没走到不记冷却
            party.__dict__.setdefault("_p619_tried", {})[(a["npc"], b["npc"])] = _B.time.time()
            if lead_lag is not None:
                party._p619_leader_stuck = (a["npc"], _B.time.time())
            _B.log(m.a, f"[P619] {a['npc']} → {b['npc']} 重试后仍有人没起飞/没到，{_B.P619_TRIED_S // 60} 分钟内不再发全队飞令"
                     f"{'；队长没起飞，追队飞行不飞' + a['npc'] if lead_lag is not None else ''}")
    except Exception as ex619:   # noqa: BLE001
        _B.log_every(m.a, "p619err2", 300, f"[P619] 记录没起飞出错：{repr(ex619)[:80]}")
    for x, d in lag:
        if x is party.leader:
            continue
        why = "没起飞" if x.name not in ok else ("起飞失败" if not ok[x.name] else f"离 {b['npc']} {round(d)} 码")
        _B.log(m.a, f"[飞行] {x.name} 没跟上（{why}），让他自己飞过来，不步行追")
        if lead_lag is None and d < 99999:
            p = x.st["pos"]
            x._straggler_fly_at = 0                  # 立即允许掉队飞行
            try:
                straggler_fly(party.leader, party, x, (p["x"], p["y"], p.get("z", 0)), d, _B.STRAGGLER_STILL_S)
            except Exception as ex:   # noqa: BLE001
                _B.log(m.a, f"[飞行] 掉队飞行出错: {repr(ex)[:80]}")
    if lead_lag is not None:
        _B.log(m.a, f"[飞行] 队长自己离 {b['npc']} {round(lead_lag)} 码，没落到目的地")
    return True


def _p758_mark_walk(m, party, dest, why):
    """P758：maybe_hearth 判定这趟去 dest 实际是步行（飞行省不了路 / 没有飞行组合）时记一笔，_turnin_camp_risk 的 >1500 码豁免据此取消。"""
    try:
        lst = [w for w in party.__dict__.setdefault("_p758_walk", []) if _B.time.time() - w[2] < _B.P758_WALK_TTL
               and _B.dist(w[:2], dest[:2]) > 100]
        lst.append((dest[0], dest[1], _B.time.time()))
        party._p758_walk = lst
        _B.log_every(m.a, f"p758m:{round(dest[0] / 100)}:{round(dest[1] / 100)}", 600,
                  f"[P758] 去 {[round(dest[0]), round(dest[1])]} 飞行规划判走路（{why}），交任务路线按步行查营地圈")
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p758err", 300, f"[P758] 记录走路出错：{repr(ex)[:80]}")


def _p758_walking(party, dest):
    """P758：dest 在 P758_WALK_TTL 秒内被飞行规划判过「走路」。"""
    try:
        return any(_B.time.time() - w[2] < _B.P758_WALK_TTL and _B.dist(w[:2], dest[:2]) <= 100
                   for w in party.__dict__.get("_p758_walk", []))
    except Exception:   # noqa: BLE001
        return False


def _nav_escape(m, party, hits):
    """P74：用本地网格（namigator）从卡点规划去走得通的点：先刷怪/探索锚点和旅店，再试四周 30 码的 8 个方向。
    走出 20 码以上就算脱困，清掉这处的卡点记录。每 3 分钟最多试一次，每次最多 4 个目标。"""
    import math as _m
    now = _B.time.time()
    if now - getattr(party, "_nav_escape_t", 0) < _B.NAV_ESCAPE_CD:
        return False
    party._nav_escape_t = now
    me = tuple(m.pos)
    cands = []
    for p in (getattr(party, "anchor", None), party.home):
        if p and len(p) >= 3 and p[2] is not None and 40 < _B.dist(me, p) < 1500:
            cands.append(tuple(p[:3]))
    ring = [(me[0] + 30 * _m.cos(k * _m.pi / 4), me[1] + 30 * _m.sin(k * _m.pi / 4), me[2]) for k in range(8)]
    _B.random.shuffle(ring)
    tried = 0
    for c in cands + ring:
        if tried >= 4:
            break
        tried += 1
        try:
            r = _B._lib.nav_goto(m.a, *c, tol=6, timeout=45)
        except _B._lib.UnderAttack:
            return True
        except Exception:   # noqa: BLE001
            r = None
        if r is None and c in ring:
            continue        # 本地网格规划不到这一点（没花时间），换下一个方向
        m.status()
        if _B.dist(m.pos, me) > 20:
            _B.log(m.a, f"困在 {[round(v) for v in me]}：本地网格走出 {round(_B.dist(m.pos, me))} 码到 "
                     f"{[round(v) for v in m.pos]}，脱困")
            _B._lib.STUCK[:] = [s for s in _B._lib.STUCK if s not in hits]
            party._stranded_since = 0
            return True
    _B.log_every(m.a, "nav_escape_fail", 600, f"困在 {[round(v) for v in me]}：本地网格试了 {tried} 个点都没走出去")
    return False


def _mark_hearth(party):
    """P132 第 1 条：全队炉石后按人记冷却——活着的人都算用掉（被打断的 _rehearth 已重读），灵魂 / 尸体不算。"""
    hb = hearth_by(party)
    now = _B.time.time()
    for mem in party.members:
        if _B._alive(mem):
            hb[mem.name] = now
    party.save()


def _rehearth(party):
    """P58 第 2 条：炉石被打断（不是冷却）的人站定再读，最多再读 2 次；还没回到旅店才步行。
    12:52 牧师 Hearthstone (interrupted) 后步行 1921 码，60 分钟只打了 5 场灰怪。"""
    for n in range(3):
        for mem in party.members:
            mem.status()
        far = [mem for mem in party.members if party.home and _B.dist(mem.pos, party.home) > 60]
        if not far:
            return
        if n == 2:
            break
        for mem in far:
            _B.log(mem.a, f"炉石没回到旅店，站定再读一次（第 {n + 1} 次重读）")
        # P281：23:41 Linyeshtwo / Linyeshfive 炉石两次重读都没回到 Heather，日志只写「被打断或冷却中」。
        # 记下每次 use_item 的返回原文，最后一并写进日志，区分冷却 / 被打断 / 飞行中 / 绑定在别处
        for mem in far:
            mem.__dict__.setdefault("_rehearth_res", []).append(None)

        def _rh(mem=None):
            try:
                mem._rehearth_res[-1] = mem.a.call("use_item", item="Hearthstone")
            except Exception as ex:   # noqa: BLE001
                mem._rehearth_res[-1] = {"error": repr(ex)[:80]}
        ts = [_B.threading.Thread(target=_rh, kwargs={"mem": mem}) for mem in far]
        [t.start() for t in ts]
        [t.join() for t in ts]
        _B.time.sleep(13)
    for mem in far:
        _res = [str(r)[:70] for r in (getattr(mem, "_rehearth_res", None) or [])[-2:]]
        mem._rehearth_res = []
        # P304 重开：炉石 use_item 返回 ok、却落在 500 码外，且和上次落点离炉石点的距离相同 = 炉石绑在别处。
        # 记进 party._rebind，下次队长站在旅店老板旁时（bind_inn）单独给她补绑；不是每次绑定时才补
        try:
            _d = round(_B.dist(mem.pos, party.home))
            _last = party.__dict__.setdefault("_hearth_last_d", {})
            if _d >= 500 and _res and all("ok" in r and "error" not in r for r in _res):
                party.__dict__.setdefault("_rebind", {})[mem.name] = _B.time.time()
                _B.log(mem.a, f"[P304] 炉石落点固定在离 {party.home_name} {_d} 码处"
                           f"（上次 {_last.get(mem.name)}），判定炉石没绑在 {party.home_name}，下次在旅店补绑")
            _last[mem.name] = _d
        except Exception:   # noqa: BLE001
            pass
        _B.log(mem.a, f"炉石没回到旅店（被打断或冷却中），步行前往；离炉石点 {round(_B.dist(mem.pos, party.home))} 码，"
                   f"飞行中={bool((mem.st or {}).get('flying'))}，use_item 返回 {_res}")
        # P304 重开补充：已判定炉石绑在别处（上面记进 _rebind）的人，立刻按掉队处理（飞行点），不步行穿 Riverpaw 营地
        try:
            if mem.name in (party.__dict__.get("_rebind") or {}) and _B.dist(mem.pos, party.home) >= 500:
                mem._straggler_fly_at = 0
                straggler_fly(party.leader, party, mem, tuple(mem.pos[:3]), _B.dist(mem.pos, party.leader.pos),
                              _B.STRAGGLER_STILL_S)
        except Exception as ex:   # noqa: BLE001
            _B.log(mem.a, f"[炉石] P304 掉队飞行出错：{repr(ex)[:80]}")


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
            party.__dict__.setdefault("_fp_dests", {})[npc] = (_B.time.time(), {d.get("id") for d in dests})
            party.__dict__.setdefault("_fp_dests_long", {})[npc] = (_B.time.time(), {d.get("id") for d in dests})      # P932：不过期缓存，两段飞行判断用
            try:      # P958：新记 / 变化 / 超 10 分钟时落盘，bot 重启后不丢（见 Party.__init__ 的 fp_dests）
                if not _old958 or _old958[1] != {d.get("id") for d in dests} or _B.time.time() - _old958[0] > 600:
                    party.save()
                    _B.log_every(_la, f"p958save:{npc}", 600, f"[P958] 记下并落盘 {npc} 的航线 {sorted(i for i in {d.get('id') for d in dests} if i is not None)}")
            except Exception as ex958s:   # noqa: BLE001
                _B.log_every(_la, "p958saveerr", 600, f"[P958] 航线缓存落盘出错：{repr(ex958s)[:80]}")
    except Exception as ex:   # noqa: BLE001
        _B.log_every(_la, "p786note", 600, f"[P786] 记录航线出错：{repr(ex)[:80]}")


def _p958_edge_absent(party, a, b):
    """P958：飞行网络是固定的。a 的航线缓存（_fp_dests_long，12 小时内）读过且里面没有 b → True（直飞必失败）；没缓存返回 False（不拦）。"""
    try:
        _dl = party.__dict__.get("_fp_dests_long", {}).get(a["npc"])
        return bool(_dl and _B.time.time() - _dl[0] < 12 * 3600 and party.fp_node.get(b["npc"]) not in _dl[1])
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
            c = min(_cs, key=lambda x: _B.dist((x["x"], x["y"]), (b["x"], b["y"])))
            _B.log_every(m.a, f"p958rr:{tag}:{a['npc']}:{b['npc']}", 600, f"[P958] {tag}：{a['npc']} 直飞不到 {b['npc']}（航线缓存里没有），改飞中转点 {c['npc']}，落地后再飞 {b['npc']}")
            return c
        _B.log_every(m.a, f"p958nr:{tag}:{a['npc']}:{b['npc']}", 600, f"[P958] {tag}：{a['npc']} 直飞不到 {b['npc']}，也找不到一段中转，本次不飞（12 小时内缓存有效）")
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p958rrerr", 300, f"[P958] 中转检查出错：{repr(ex)[:80]}")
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
    return max(0.0, _B.HEARTH_CD - (_B.time.time() - hearth_by(party).get(x.name, 0)))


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
                if _B.dist(p, src) <= 100:
                    continue
                for g, px, py in db.execute(
                        "SELECT c.guid, c.position_x, c.position_y FROM creature c "
                        "LEFT JOIN (SELECT guid, MIN(entry) AS entry FROM creature_spawn_entry GROUP BY guid) se ON se.guid = c.guid "
                        "JOIN creature_template t ON t.entry = COALESCE(NULLIF(c.id, 0), se.entry) "
                        "WHERE c.map = ? AND t.Rank = 0 AND t.NpcFlags = 0 AND t.MinLevel >= ? "
                        f"AND t.Faction NOT IN ({_B._FRIENDLY_SQL}) "
                        "AND c.position_x BETWEEN ? AND ? AND c.position_y BETWEEN ? AND ?",
                        (x.map, lv - _B.P925_MOB_GAP, p[0] - _B.P925_MOB_R, p[0] + _B.P925_MOB_R, p[1] - _B.P925_MOB_R, p[1] + _B.P925_MOB_R)):
                    if (px - p[0]) ** 2 + (py - p[1]) ** 2 <= _B.P925_MOB_R ** 2:
                        seen.add(g)
        finally:
            db.close()
        if len(seen) >= _B.P925_MOB_N:
            return f"沿途[P925]（{_B.P925_MOB_R} 码内）有 {len(seen)} 只 ≥{lv - _B.P925_MOB_GAP} 级普通怪（≥{_B.P925_MOB_N}），单人走太险，排到下次"
    except Exception as ex:   # noqa: BLE001
        _B.log_every(x.a, "p925routeerr", 300, f"[P925] 路线怪密度检查出错，放行：{repr(ex)[:80]}")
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
    dd = _B.dist(lp, pos)
    # 30 分钟无进展诊断
    pg = party.__dict__.get("_p842_prog")
    now = _B.time.time()
    if not pg or dd < pg[0] - 300:
        party._p842_prog = (dd, now)
    elif now - pg[1] > 1800:
        _B.log_every(m.a, "p842diag", 1800, f"[P842][卡点诊断] 去 Wetlands 30 分钟离终点只剩 {round(dd)} 码没缩短 300 码以上，"
                                         f"队长在 {[round(v) for v in lp]}，交 supervisor")
    if not (-5700 <= lp[0] <= -4100 and -3200 <= lp[1] <= -2200) or dd < 800:
        return None
    wps = _B.P842_WET_WPS
    if _B.dist(lp, _B.P842_RIDGE) < 300:
        k = 0
    else:
        k = min(range(len(wps)), key=lambda j: _B.dist(lp, wps[j]))
        if _B.dist(lp, wps[k]) < 60:
            k += 1
    if k >= len(wps):
        return None
    _B.log_every(m.a, "p842wp", 120, f"[P842] 去 Wetlands 先走低地中间点 {k + 1}/{len(wps)} {wps[k]}（队长在 "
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
    cap = _B.party_level(party) + getattr(_B.RC.book(party), "MOB_LEVEL_ABOVE", 2)
    best = None
    for (kind, name) in needs:
        if kind == "collect":
            pts = _B._collect_db_spawns(m, party, qid, name)
        elif kind == "kill":
            if (_B._MOB_LV.get(name) or _B._mob_min(name) or 0) > cap or _B._rare_mob(name):
                continue
            pts = _B.db_spawns(m.map, name)
        else:
            continue
        for p in pts:
            d = _B.dist(m.pos, p)
            if d < _B.ROUTE_NEAR_SRC and (best is None or d < best[1]):
                best = (name, d)
    return best


def _route_area_overcap(m, party, area):
    """P97 第 2 条：目标区（半径 +50 码）里 DB 的怪全部超过等级上限 → 返回其中最低等级，否则 None。"""
    if not area or area.get("x") is None:
        return None
    cap = _B.party_level(party) + getattr(_B.RC.book(party), "MOB_LEVEL_ABOVE", 2)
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
    now = _B.time.time()
    if now - party.__dict__.get("_src_diag_t", 0) < _B.SRC_DIAG_EVERY:
        return
    party._src_diag_t = now
    last = party.__dict__.get("_src_last", {})
    diag = party.__dict__.get("_src_diag", {})
    seen = set()
    _lines709, _nostart709 = [], []   # P709：逐物品明细先收集，tick 末只写 1 行汇总
    for mem in party.members:
        for q in _B.Q.quest_log(mem):
            if q.get("status") != "incomplete" or q["id"] in seen:
                continue
            seen.add(q["id"])
            for o in q.get("objectives_progress") or []:
                if o.get("done") or not o.get("name") or o.get("type") != "collect":
                    continue
                # needs 里收集物品按来源怪记成 ("kill", 怪名)：按这个物品自己的来源对照出发记录和过滤点数
                try:
                    keys = [(k, n) for k, n, _c, _a in _B.Q.objective_targets(mem, dict(q, objectives_progress=[o]))]
                except Exception:   # noqa: BLE001
                    keys = []
                if not keys:
                    keys = [("collect", o["name"])]
                lt = max((last.get(k) or (None, 0))[1] for k in keys)
                if now - lt < _B.SRC_LOCK_WINDOW:
                    continue
                ds = [(k[1], diag[(q["id"], k[1])]) for k in keys if (q["id"], k[1]) in diag]
                stage = "；".join(f"{n} {round((now - d[0]) / 60)} 分钟前跑到，" + "→".join(f"{a}{b}" for a, b in d[1].items())
                                 for n, d in ds[:3]) if ds else "needs 循环从没跑到这个物品的来源"
                sk = party.skip_focus.get(q["id"], 0) - now
                if not ds:
                    _nostart709.append(o["name"])
                _lines709.append(f"[来源诊断] [{q.get('title')}] {o['name']} {o.get('have', '?')}/{o.get('need', '?')}"
                         f"（来源 {'/'.join(k[1] for k in keys[:4])}）：本 tick 任务 {qid}（focus {party.focus}，"
                         f"route_area {'有' if party.route_area else '无'}，锁定 {(_B._src_lock(party) or [None])[0]}），"
                         f"在本 tick needs 里 {'是' if any(k in needs for k in keys) else '否'}，"
                         f"退避 {round(sk / 60) if sk > 0 else 0} 分钟，{stage}")
    try:
        if _lines709:
            _B.log(m.a, f"[来源诊断] 汇总：{len(seen)} 个任务 {len(_lines709)} 个物品 30 分钟 0 趟，"
                     f"needs 循环没跑到：{'、'.join(_nostart709[:2]) or '无'}（逐物品明细 600 秒一次，见 [来源诊断明细]）")
            _B.log_every(m.a, "p709srcdetail", 600, "[来源诊断明细] " + " | ".join(l[len("[来源诊断] "):] for l in _lines709))
    except Exception as ex709:   # noqa: BLE001
        _B.log_every(m.a, "p709srcerr", 600, f"[P709] 来源诊断汇总出错：{repr(ex709)[:80]}")


def _p654_route_high(m, dst):
    """P654：m.pos→dst 的路线（含 safer_path 绕行）上 ≥ 自己等级 +HIGH_ZONE_ABOVE 的刷新点列表；规划不了 / 出错返回 []（放行）。
    潜行汇合（_sneak_chase）、灵魂医者复活后走去飞行点（_p545_hearth）和落单撤退（_p515_solo_run，P666）共用。"""
    try:
        if not _B._lib._nav or m.map != 0:
            return []
        _lv = m.level or 1
        _pth, _dsc, _nt = _B._danger0.safer_path(_B._lib._nav, m.map, tuple(m.pos[:3]),
                                              (dst[0], dst[1], dst[2] if len(dst) > 2 else m.pos[2]), _lv)
        if not _pth or len(_pth) < 2:
            return []
        return [h for h in _B._danger0.high_spawns(m.map, _pth, _lv) if h[1][3] >= _lv + _B.HIGH_ZONE_ABOVE]
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p654err", 300, f"[P654] 路线检查出错：{repr(ex)[:80]}")
        return []


def _idle_hearth(m, party, needs):
    """P105 第 3 条：B 13:11 后在 Dun Morogh 北门 32 分钟 0 战斗（整片落空 + 任务 314 需求点走不到），
    战略要它回 Thelsamar 但 bot 没有回据点的触发。到了「没有任务可做、只能刷怪」这一步时：
    IDLE_HEARTH_S 内一场都没开（party._hunt_t）、炉石点在 IDLE_HEARTH_MIN_D 码外、炉石不在冷却、没人在战斗，
    就全队炉石回据点，并把刷怪锚点改到据点。返回 True 表示这一 tick 用掉了。"""
    now = _B.time.time()
    t0 = party.__dict__.setdefault("_idle_t0", now)
    last = max(getattr(party, "_hunt_t", 0) or 0, t0)
    if now - last < _B.IDLE_HEARTH_S or not party.home or now - party.hearth_at < _B.HEARTH_CD or getattr(party, "_mig_flags", None):
        return False
    if _B.in_capital(m) or _B.dist(m.pos, party.home) < _B.IDLE_HEARTH_MIN_D:
        return False
    # P939：有用户指令（orders.json）时不炉石回据点。2026-12-01 11:28 全队在死亡矿井门口等牧师虚弱期，
    # 这里判成「15 分钟没开怪」要飞回 Wetlands（7000 码外），只因 Thor 不能直飞才没走成。
    _st = (_B._orders_load().get("steps") or [])
    if _st:
        _B.log_every(m.a, "p939", 300, f"[P939] 有用户指令（第一步 {_st[0].get('do')}），不炉石回据点")
        return False
    if any(x.st.get("combat") for x in party.members):
        return False
    # P468：20:43:13 全队炉石回据点时牧师离队长 442 码，被丢在 Thor（离队长 2400+ 码），之后单人追队连死 2 次。
    # 炉石前先看有没有人离炉石的人 >300 码：有就先等集合（最多等 STRAGGLER_GATHER_S 秒，免得互等），不炉石
    try:
        _far = [x.name for x in party.members
                if x is not m and x.map == m.map and (x.st.get("life") or {}).get("state", "alive") == "alive"
                and _B.HEARTH_GATHER_D < _B.dist(m.pos, x.pos) <= _B.HEARTH_GATHER_MAX_D]   # P629：>1000 码的落单者 300 秒内到不了，不等
    except Exception:   # noqa: BLE001
        _far = []
        _B.log_every(m.a, "p629err", 300, "[P629] 计算集合名单出错，按不等人处理")
    if _far:
        _g0 = party.__dict__.setdefault("_hearth_gather_t0", now)
        if now - _g0 < _B.HEARTH_GATHER_S and not _B._p693_depart_expired(m, party, "P468 先集合再炉石"):   # P693：共用出发等人累计
            _B.log_every(m.a, "p468gather", 60, f"[P468] 要全队炉石回据点，但 {'、'.join(_far)} 离我 >{_B.HEARTH_GATHER_D} 码，"
                                             f"先集合再炉石（已等 {round(now - _g0)} 秒，最多 {_B.HEARTH_GATHER_S}）")
            return False
    party.__dict__.pop("_hearth_gather_t0", None)
    try:   # P629：>1000 码的落单者不等，留一条日志供复查
        _lone = [x.name for x in party.members if x is not m and x.map == m.map
                 and (x.st.get("life") or {}).get("state", "alive") == "alive" and _B.dist(m.pos, x.pos) > _B.HEARTH_GATHER_MAX_D]
        if _lone:
            _B.log_every(m.a, "p629lone", 120, f"[P629] {'、'.join(_lone)} 离我 >{_B.HEARTH_GATHER_MAX_D} 码，不等集合，其余人直接炉石")
    except Exception:   # noqa: BLE001
        pass
    _B.log(m.a, f"[回据点] （60 分钟已飞 {fly_budget_used(party)} 次）{round((now - last) / 60)} 分钟一场没开，{'任务需求点走不到，' if needs else ''}"
             f"据点 {party.home_name} 在 {round(_B.dist(m.pos, party.home))} 码外，全队炉石回去刷怪")
    party._idle_t0 = now
    if _B.maybe_hearth(m, party, tuple(party.home)):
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
    if _B.dist(m.pos, p) < _B.P642_LONG_D:
        return _B.goto(m.a, *p, tol=10, timeout=150)
    t0, waited = _B.time.time(), 0.0
    while _B.time.time() - t0 < 150 + _B.P642_WAIT_MAX and _B.dist(m.pos, p) > 30 and not party.stop:
        try:
            for f in party.followers:
                f.status()
            lag = [f for f in party.followers if party._alive(f) and not getattr(f, "_hearthing", False)
                   and _B.dist(f.pos, m.pos) > _B.P642_LAG_D]
            if lag and waited < _B.P642_WAIT_MAX and not _B._p693_depart_expired(m, party, "P642 长途行程"):   # P693：共用出发等人累计
                _B.log_every(m.a, "p642wait", 30, f"[P642] 去刷怪点的长途行程：{'、'.join(f'{f.name}（{round(_B.dist(f.pos, m.pos))} 码）' for f in lag)}"
                                                 f" 落后 >{_B.P642_LAG_D} 码，队长原地等（已等 {round(waited)} 秒，上限 {_B.P642_WAIT_MAX}）")
                _B.time.sleep(5)
                waited += 5
                continue
        except Exception as ex:   # noqa: BLE001
            _B.log_every(m.a, "p642err", 600, f"[P642] 查队员距离出错：{repr(ex)[:100]}")
        before = m.pos
        _t0g = _B.time.time()
        _r642 = _B.goto(m.a, *p, tol=10, timeout=30)
        m.status()
        if _B.dist(before, m.pos) < 5:
            # 用户 2026-11-30「全体过几个小时都没经验」：03:20–09:05 每分钟「无任务，全队去刷 X」，队长一步没动、没有任何日志。
            # 记下 goto 的返回、用时和队员是否被占用，方便定位
            _B.log_every(m.a, "p642still", 120, f"[P642] 去刷怪点一段没走动：goto 返回 {_r642}，用时 {round(_B.time.time() - _t0g, 1)} 秒，"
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
    now = _B.time.time()
    me = m.pos
    lpos = (lp["x"], lp["y"], lp["z"])
    try:
        if _B._p669_same_target(m, party, lpos, now):
            return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p669err", 300, f"[P669] 同目标失败处理出错：{repr(ex)[:100]}")
    hits = [s for s in _B._lib.STUCK if s[4] - 7200 > now - _B.STRANDED_WIN and _B.dist(me, (s[2], s[3])) < 50]   # P715：30→50 码簇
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
            _B.log(m.a, f"在水里 {[round(v) for v in me]} 10 分钟卡了 {len(hits)} 次，改用本地网格直接规划去队长身边")
        else:
            _B.log(m.a, f"[P299] 陆地 {[round(v) for v in me]} 10 分钟卡了 {len(hits)} 次，改用本地网格直接规划去队长身边"
                     f"（离队长 {round(_B.dist(me, lpos))} 码）")
        try:
            if _B._lib.nav_goto(m.a, *lpos, tol=8, timeout=90):
                _B._lib.STUCK[:] = [s for s in _B._lib.STUCK if s not in hits]
                return True
        except _B._lib.UnderAttack:
            return True
        except Exception:   # noqa: BLE001
            pass
    if party.home and _B.dist(party.home, lpos) < 400 and now - getattr(m, "_solo_hearth_t", 0) > 3600:
        m._solo_hearth_t = now
        _B.log(m.a, f"困在 {[round(v) for v in me]}（10 分钟卡了 {len(hits)} 次），炉石点离队长 "
                 f"{round(_B.dist(party.home, lpos))} 码，自己读炉石回 {party.home_name}")
        r = m.a.call("use_item", item="Hearthstone")
        _B.time.sleep(13)
        m.status()
        if _B.dist(m.pos, party.home) < 60:
            _B._lib.STUCK[:] = [s for s in _B._lib.STUCK if s not in hits]
            return True
        _B.log(m.a, f"炉石没回去：{str(r)[:80]}")
    sp = party.__dict__.setdefault("_stuck_pick", {})
    if now - sp.get(m.name, 0) > 900:
        _B.log(m.a, f"困在 {[round(v) for v in me]}（10 分钟卡了 {len(hits)} 次），请队长下次出发前回头接")
        sp[m.name] = now
    return False


def _pickup_stuck(m, party):
    """P131 第 2 条：18:17:34 潜行者「困在 [-9865,1329]（10 分钟卡了 3 次），请队长下次出发前回头接」，
    18:18:07 队长照常「全队前往 Murloc Minor Oracle 刷新点」（186 码）。回头接（_stuck_pick）原来只在 gather 的
    长途分支（>150 码）里查，刷新点行程走 hop_toward 不经过那里。出发去刷新点前也查一次：
    15 分钟内请求过、10 分钟内没接过的，队长先走到他身边。返回 True 表示这一 tick 用来接人了。"""
    if m is not party.leader:
        return False
    now = _B.time.time()
    sp = party.__dict__.get("_stuck_pick", {})
    pick = party.__dict__.setdefault("_pickup_t", {})
    for f in party.followers:
        fp = f.st.get("pos")
        if not fp or now - sp.get(f.name, 0) > 900 or now - pick.get(f.name, 0) < 600:
            continue
        if (f.st.get("life") or {}).get("state", "alive") != "alive":
            continue
        pick[f.name] = now
        _B.log(m.a, f"{f.name} 困在 {[round(fp['x']), round(fp['y'])]}，先回头接他再出发"
                 f"（离队长 {round(_B.dist(m.pos, (fp['x'], fp['y'])))} 码）")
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
        d = _B.dist(m.pos, (lp["x"], lp["y"]))
        if d < 1500:
            m._p729_far_t = 0
            return False
        t0 = getattr(m, "_p729_far_t", 0) or _B.time.time()
        m._p729_far_t = t0
        if _B.time.time() - t0 < _B.P558_MUTUAL_MAX:
            return False
        if _B.chase_fly(m, party, lp, d):
            _B.log_every(m.a, "p729fly", 60, f"[P729] hold 期间离队长 {round(d)} 码，已等 {round(_B.time.time() - t0)} 秒，改走追队飞行")
            return True
        _B.log_every(m.a, "p729flyno", 300, f"[P729] hold 期间离队长 {round(d)} 码已等 {round(_B.time.time() - t0)} 秒，追队飞行用不了（附近无可用飞行点 / 冷却）")
        # P767：hold 满上限、追队飞行也没出口：炉石点比现在离队长近 ≥500 码就读炉石，否则写一行原因（原来静默等 30 分钟）
        _home = getattr(party, "home", None)
        if _home and _B.dist(_home, (lp["x"], lp["y"])) < d - 500:
            if _B._p545_hearth(m, party, lp, d, force=True):
                _B.log_every(m.a, "p767hearth", 120, f"[P767] hold 满 {round(_B.time.time() - t0)} 秒无飞行出口，已读炉石回 {getattr(party, 'home_name', '')}")
                return True
        _B.log_every(m.a, "p767nohearth", 300, f"[P767] 炉石点不比现在近（炉石点离队长 {round(_B.dist(_home, (lp['x'], lp['y']))) if _home else -1} 码，"
                                            f"我离队长 {round(d)} 码）或炉石 30 分钟内用过 / 冷却，留在原地等队长回头接")
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p729flyerr", 120, f"[P729] hold 期间追队飞行出错：{repr(ex)[:100]}")
    return False


def _p651_walk_selfsave(a, force=False):
    """P651：00:08:54 牧师撤退走路 17 秒 79%→12% 死亡，只放了一次盾，没有 Renew / 药水。撤退令（_retreat_goal / _no_attack_until）
    有效、走路中血 <P651_HP%、10 码内有攻击者：每 P651_EVERY_S 秒放一次瞬发自保，走路不停。
    牧师 Renew（身上没有时）→ Power Word: Shield（没有 Weakened Soul / 盾时）→ Healing Potion（120 秒一次，同 _p354_selfheal）；
    其它职业只用药水，不改 _p576_escape 的职业脱离表。由 lib.attacked 的包装（_p651_attacked）在走路轮询里调用。"""
    try:
        now = _B.time.time()
        if now - getattr(a, "_p651_t", 0) < _B.P651_EVERY_S:
            return
        st = getattr(a, "_last_status", None) or {}
        hp = st.get("hp_pct")
        if hp is None or not (0 < hp < _B.P651_HP) or (st.get("life") or {}).get("state") != "alive":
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
            n = _B.T.try_cast(m, sp[:1]) or (_B.T.try_cast(m, sp[1:]) if len(sp) > 1 else None)
            if n:
                used.append(n)
                if n == "Renew":
                    if not hasattr(m, "_renew_t"):
                        m._renew_t = {}
                    m._renew_t[m.name] = now
        if not used and m.cls in _B.P576_CLS and m.cls != "priest":
            # P971：法师 / 盗贼 / 圣骑撤退走路中血 <50% 被追，原先只列 Renew / 盾 / 药水，法师没药水就「没有可用」5 秒后死。
            # 先走 _p576_escape（法师 Frost Nova → Blink，盗贼 Vanish / 疾跑，圣骑圣盾）；hold_ok=False 不改走路行为，技能冷却中就照旧走
            try:
                _close = [x for x in st.get("attacker_details") or [] if (x.get("distance") or 99) <= 10 and x.get("pos")]
                if _B._p576_escape(m, _close, hold_ok=False) == "used":
                    used.append("脱离技能（P576）")
                    _B.log_every(a, "p971esc", 10, f"[P971] 撤退走路中 hp {round(hp)}% cls={m.cls}，先放脱离技能再走")
            except Exception as ex971:   # noqa: BLE001
                _B.log_every(a, "p971err", 300, f"[P971] 撤退走路放脱离技能出错：{repr(ex971)[:80]}")
        if not used and now - getattr(m, "_potion_t", 0) >= 120:
            for i in m.bag_items().get("items", []):
                if "Healing Potion" in i["name"]:
                    m.a.call("use_item", item=i["id"])
                    m._potion_t = now
                    used.append(i["name"])
                    break
        if used:
            _B.log(a, f"[P651] 撤退走路中 hp {round(hp)}% 被追，边走边放瞬发自保：{'、'.join(used)}")
        else:
            # P701：日志补 aura / 法力 / 药水数 / 距上次药水秒数，之后按数据再定
            try:
                _np = sum(int(i.get("count") or 1) for i in m.bag_items().get("items", []) if "Healing Potion" in i["name"])
            except Exception:   # noqa: BLE001
                _np = -1
            _B.log_every(a, "p651no", 20, f"[P651] 撤退走路中 hp {round(hp)}% 被追，没有可用的 Renew / 盾 / 药水"
                      f"（[P701] cls={m.cls} Renew={'Renew' in auras} WS={'Weakened Soul' in auras} PWS={'Power Word: Shield' in auras} "
                      f"mana={(st.get('power') or {}).get('pct')} 药水={_np} 距上次药水={round(now - getattr(m, '_potion_t', 0))}s）")
    except Exception as ex:   # noqa: BLE001
        _B.log_every(a, "p651err", 300, f"[P651] 撤退自保出错：{repr(ex)[:80]}")


def _p592_travel_selfsave(m, party, near_att):
    """P592：赶路被攻击后 brain 战斗分支一律 m.defend()，没有撤退令时不走任何自保（Linyeshfive 01:15 血 47%→0、Linyeshfour 约 15 次）。
    自己落单（离队长 >P592_LEADER_FAR 码 / 队长不在场 / 有队友倒地）且（hp<70% 或 ≥2 只怪贴身）时：
    先 _p576_escape 放职业脱离技能（法师新星 / 闪现、牧师尖啸 + 盾、盗贼消失 / 疾跑），hp<60% 再 _p354_selfheal 盾 / 药水，
    然后往队长（队长不在场则背离攻击者）撤，走路途中不因被打停下（_p533_goal）。120 秒内最多 3 次，之后恢复正常战斗。"""
    if party is None or not near_att:
        return False
    try:      # P963：副本里队长不在本图时，往队长（主世界坐标）撤没有意义；P960 冲入口途中（离入口 ≤P960_DASH_FAR）被零星怪打也不背离入口撤
        if _B._p966_in_dungeon(m) or _B._p963_alone_inside(m, party):      # P966 B
            _B.log_every(m.a, "p963p592", 60, "[P963] 在副本里且队长不在本图，P592 不往队长（主世界坐标）撤，原地还手")
            return False
        _ep963 = _B._p960_dash_ep(party)
        if _ep963 and m.map == 0 and _B.dist(m.pos, _ep963) <= _B.P960_DASH_FAR:
            _B.log_every(m.a, "p963g", 30, f"[P963] 冲入口途中（离入口 {round(_B.dist(m.pos, _ep963))} 码），P592 不背离入口撤")
            return False
    except Exception as _e963:   # noqa: BLE001
        _B.log_every(m.a, "p963p592e", 300, f"[P963] P592 判断出错：{repr(_e963)[:80]}")
    if _B._p776_holding(m, party):      # P776：P623 / P703 / P738 刚决定原地打，这里不再写撤退令
        _B.log_every(m.a, "p776p592", 20, "[P776] 刚决定原地打，P592 不再往队长撤")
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
        ld = _B.dist(m.pos, (lp["x"], lp["y"])) if lalive else 9999
        mate_down = any(x is not m and (x.st.get("life") or {}).get("state") not in (None, "alive") for x in party.members)
        if ld <= _B.P592_LEADER_FAR and not mate_down:
            return False
        if ld <= 80 and _B._p592_helper_near(m, party):
            return False                       # 队长 / 治疗就在身边：正常打
        if _B._p738_weak_att(m, party, near_att):   # P738：低级怪 ≤2 只追打，不往 900 码外的队长背身撤
            return False
        now = _B.time.time()
        n = [t for t in getattr(m, "_p592_t", []) if now - t < 120]
        if len(n) >= 3:
            return False
        m._p592_t = n + [now]
        used = _B._p576_escape(m, close or near_att, hold_ok=False, party=party)
        if hp < 60:
            _B._p354_selfheal(m, hp)
        _B.log_every(m.a, "p592", 20, f"[P592] 赶路被 {len(near_att)} 只怪打（hp {round(hp)}%，离队长 {round(ld) if lalive else '?'} 码"
                                   f"{'，有队友倒地' if mate_down else ''}），{'已放脱离技能，' if used == 'used' else ''}不硬打，"
                                   f"{'往队长方向撤' if lalive else '背离攻击者撤'}")
        if lalive and ld > 40:
            if getattr(m, "_following", False):
                m.a.call("stop_follow")
                m._following = False
            m.a._no_attack_until = now + 30
            _B._p533_goal(m.a, lp["x"], lp["y"])
            try:
                _B.goto(m.a, lp["x"], lp["y"], lp["z"], tol=15, timeout=30, max_legs=4)
            except Exception:   # noqa: BLE001
                pass
            return True
        return _B._p357_back_off(m, party, near_att, (0, m.pos[0], m.pos[1]))
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p592err", 300, f"[P592] 自保出错：{repr(ex)[:80]}")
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
        if not lf or _B.time.time() - lf[2] > _B.P936_WINDOW_S or getattr(m, "_p936_tried", None) == lf[2]:
            return False
        flew = getattr(party, "_last_fly_ok", None) or set()
        if m.name in flew or not any(n != m.name for n in flew):
            return False
        d = _B.dist(m.pos, (lp["x"], lp["y"]))
        if d <= _B.P936_MIN_D:
            return False
        m._p936_tried = lf[2]
        m._chase_fly_at = 0
        m._p936_dest = lf[1]
        try:
            r = _B.chase_fly(m, party, lp, d)
        finally:
            m._p936_dest = None
        _B.log(m.a, f"[P936] 队友 {', '.join(sorted(flew))} 已从 {lf[0]} 飞往 {lf[1]}，我没飞上（离队长 {round(d)} 码），"
                 f"不走路追，自己飞：{'已动身 / 起飞' if r else '飞不成，按原追队逻辑'}")
        return r
    except Exception as ex:   # noqa: BLE001
        m._p936_dest = None
        _B.log_every(m.a, "p936err", 300, f"[P936] 跟飞出错：{repr(ex)[:80]}")
        return False


def _p654_fp_walk_risky(m, party, d):
    """P654：灵魂医者复活后（虚弱中）、离队长 >1500 码，走去最近的已开飞行点（>300 码）的路线含高级刷新点时返回 True。
    01:00 复活后先步行 734 码去飞行点，绕到 Skeletal Horror 17 码处，38 秒后死；第一次复活 P545 要求 ≥2 次死亡所以不读炉石。"""
    try:
        if _B.res_sick_left(m) <= 0 or d <= 1500 or m.map != 0:
            return False
        known = party.fp_known.get(m.name, set())
        fms = [x for x in _B._FMS if x.get("map") == m.map and x["npc"] in known and x["npc"] in party.fp_node]
        if not fms:
            return False
        a = min(fms, key=lambda x: _B.dist(m.pos, (x["x"], x["y"])))
        _da = _B.dist(m.pos, (a["x"], a["y"]))
        if _da <= 300:
            return False
        _hi = _p654_route_high(m, (a["x"], a["y"], a.get("z", 0)))
        if _hi:
            _B.log_every(m.a, "p654fp", 120, f"[P654] 复活虚弱中、离队长 {round(d)} 码，去飞行点 {a['npc']}（{round(_da)} 码）的路线经过 "
                                          f"{len(_hi)} 个高级刷新点，不步行去，改读炉石")
        return bool(_hi)
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p654err", 300, f"[P654] 飞行点路线检查出错：{repr(ex)[:80]}")
        return False


def _p734_close_in(ag, ent, tag, max_s=150, leader=None):
    """P734：找到飞行管理员后核对距离再 flight_map。离它 >8 码就继续 goto(tol=3, timeout=30)，最多 4 次或累计 150 秒；
    被打 / 死亡交回战斗。返回 True=已走到 8 码内；False=走不到（调用方按「找不到」处理，不要发 flight_map）。"""
    try:
        _t_end = _B.time.time() + max_s    # P735：掉队飞行传 max_s=45，把队长线程被占的总时间压住
        _tgt = tuple(ent["pos"])
        _cur = _B._lib.pos(ag)
        _n = 0
        while _B.dist(_cur, _tgt[:2]) > _B.P734_FM_NEAR and _n < 4 and _B.time.time() < _t_end:
            _n += 1
            if leader is not None:    # P735：在队长线程里走近前后给队长写日志，避免 P680 报「日志停了」
                _B.log(leader.a, f"[P735] {tag} 第 {_n} 次走近飞行管理员，离 {round(_B.dist(_cur, _tgt[:2]))} 码")
            _B.goto(ag, *_tgt, tol=3, timeout=max(5, min(30, _t_end - _B.time.time())))
            _cur = _B._lib.pos(ag)
            _st = getattr(ag, "_last_status", None) or {}
            if _st.get("combat") or (_st.get("life") or {}).get("state", "alive") != "alive":
                break
        _dd = _B.dist(_cur, _tgt[:2])
        if _dd > _B.P734_FM_NEAR:
            _B.log_every(ag, "p734close", 60, f"[P734] {tag} 走了 {_n} 次仍离飞行管理员 {ent.get('name')} {round(_dd)} 码（>{_B.P734_FM_NEAR}），不发 flight_map")
            return False
        if _n:
            _B.log_every(ag, "p734ok", 60, f"[P734] {tag} 走近 {_n} 次，离飞行管理员 {ent.get('name')} {round(_dd)} 码，发 flight_map")
        return True
    except Exception as e:   # noqa: BLE001
        _B.log_every(ag, "p734err", 60, f"[P734] {tag} 走近飞行管理员出错 {e!r}，按原流程继续")
        return True


def _chase_fly_rest(m, party, lp, d, known, now):
    """chase_fly 的飞行部分（P545 拆出读炉石后剩下的原逻辑）。"""
    fms = [x for x in _B._FMS if x.get("map") == m.map and x["npc"] in known and x["npc"] in party.fp_node]
    lpp = (lp["x"], lp["y"])
    ends = [b for b in fms if _B.dist(lpp, (b["x"], b["y"])) <= _B.FP_NEAR_DEST and _B.dist(m.pos, (b["x"], b["y"])) >= 300]
    # P320：11:27–11:32 三人飞到 Felicia Maline（Darkshire，25–28 级区），落地就触发高等级区守卫、只能炉石回去。
    # 落点 150 码内有比自己高 ≥8 级的怪就不当终点
    _lvl = getattr(m, "level", 1) or 1
    _bad = [b for b in ends if _B._danger0.area_high_level(m.map, (b["x"], b["y"], b.get("z", 0)), _lvl) is not None]
    if _bad:
        _B.log_every(m.a, "chasefly_hi", 300, f"[P320] 追队飞行不飞 {', '.join(b['npc'] for b in _bad)}：落点附近有比我（{_lvl} 级）高 "
                                           f"{_B._danger0.LETHAL_GAP} 级以上的怪")
        ends = [b for b in ends if b not in _bad]
    _p936d = getattr(m, "_p936_dest", None)
    if _p936d:      # P936：队友已飞去 _p936d，终点就定在那里（自己开过才行），不按队长当前坐标挑
        _e936 = [b for b in fms if b["npc"] == _p936d and _B.dist(m.pos, (b["x"], b["y"])) >= 300]
        if _e936:
            ends = _e936
    # P283：起点上限由 STRAGGLER_FP_WALK(600) 改成 FP_NEAR_START(900)——Elwynn 灵魂医者离 Dungar Longdrink 约 600 码，卡在边界上
    starts = [a for a in fms if _B.dist(m.pos, (a["x"], a["y"])) <= _B.FP_NEAR_START]
    try:     # P782：落单者（队长不回头接）起点上限放宽到 P782_START_D；超出 FP_NEAR_START 的起点要求去那里的路线不经密集点 / 死亡簇
        _ext = getattr(m, "_p782_start", 0)
        if _ext:
            starts += [a for a in fms if _B.FP_NEAR_START < _B.dist(m.pos, (a["x"], a["y"])) <= _ext
                       and not _B._line_dense(m, party, m.pos, (a["x"], a["y"], a.get("z", 0)))]
    except Exception as ex782:   # noqa: BLE001
        _B.log_every(m.a, "p782startx", 300, f"[P782] 放宽起点出错：{repr(ex782)[:80]}")
    if _p936d:      # P936：队友已起飞时起点放宽到 P936_START_MAX（路线不经密集点 / 死亡簇），不按 900 / 1500 码上限改走路
        try:
            starts += [a for a in fms if a not in starts and a["npc"] != _p936d
                       and _B.dist(m.pos, (a["x"], a["y"])) <= _B.P936_START_MAX
                       and not _B._line_dense(m, party, m.pos, (a["x"], a["y"], a.get("z", 0)))]
        except Exception as ex936s:   # noqa: BLE001
            _B.log_every(m.a, "p936startx", 300, f"[P936] 放宽起点出错：{repr(ex936s)[:80]}")
    try:     # P827：走近起点失败（离它 >60 码 / 路线悬崖 / goto 停滞）的飞行点 20 分钟内不再当起点，改走后面的炉石 / 步行追队
        _bad827 = getattr(m, "_p827_bad_start", {})
        _skip827 = [a for a in starts if _bad827.get(a["npc"], 0) > now]
        if _skip827:
            starts = [a for a in starts if a not in _skip827]
            _B.log_every(m.a, "p827skip", 300, f"[P827] 追队飞行不选 {', '.join(a['npc'] for a in _skip827)}（走不到，20 分钟内不再试），"
                                            f"剩余起点 {len(starts)} 个，没有就改炉石 / 步行追队")
    except Exception as ex827:   # noqa: BLE001
        _B.log_every(m.a, "p827err", 300, f"[P827] 起点过滤出错：{repr(ex827)[:80]}")
    _nearest = min((_B.dist(m.pos, (x["x"], x["y"])) for x in fms), default=-1)
    if not ends and starts:
        # P767：队长去开新飞行点时，他附近 FP_NEAR_DEST 内必然没有已开点，终点候选恒为 0、落单者飞不了也不等人。
        # 放宽：取离队长最近的已开点（≤3500 码、比现在近 ≥500 码、落点无高 8 级以上的怪）
        try:
            _c767 = []
            for _b in fms:
                _bp = (_b["x"], _b["y"])
                _dl = _B.dist(lpp, _bp)
                if _dl > _B.P767_RELAX_D or _dl > d - 500 or _B.dist(m.pos, _bp) < 300:
                    continue
                if _B._danger0.area_high_level(m.map, (_b["x"], _b["y"], _b.get("z", 0)), _lvl) is not None:
                    continue
                _c767.append((_dl, _b))
            if _c767:
                _dl, _b = min(_c767, key=lambda t: t[0])
                ends = [_b]
                _B.log_every(m.a, "p767relax", 120, f"[P767] 队长附近没有已开点，改飞 {_b['npc']}（剩 {round(_dl)} 码，现在 {round(d)} 码）")
            elif not _c767 and fms:     # P767：候选为空也写原因（已开点没有比现在离队长更近 ≥500 码的）
                _nl = min(_B.dist(lpp, (_b["x"], _b["y"])) for _b in fms)
                _B.log_every(m.a, "p767empty", 300, f"[P767] 放宽后仍无终点：已开点里离队长最近 {round(_nl)} 码（现在我离队长 {round(d)} 码），"
                                                 f"没有比现在近 ≥500 码、≤{_B.P767_RELAX_D} 码且落点安全的，交给队长回头接 / 炉石")
        except Exception as ex767:   # noqa: BLE001
            _B.log_every(m.a, "p767err", 300, f"[P767] 放宽终点出错：{repr(ex767)[:100]}")
    if not ends or not starts:
        _B.log_every(m.a, "chasefly_skip", 120, f"[追队飞行] 不飞：已开飞行点 {len(fms)} 个，起点候选 {len(starts)}（最近 {round(_nearest)} 码，"
                                              f"上限 {max(_B.FP_NEAR_START, getattr(m, '_p782_start', 0))}），终点候选 {len(ends)}（队长附近 {_B.FP_NEAR_DEST} 码内）")
        return False
    a = min(starts, key=lambda x: _B.dist(m.pos, (x["x"], x["y"])))
    b = min((x for x in ends if x is not a), key=lambda x: _B.dist(lpp, (x["x"], x["y"])), default=None)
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
        if b is not None and _B.dist(lpp, (b["x"], b["y"])) >= d - 300 and _ldr788 is not None and _ldr788 is not m \
                and _ldr788.st.get("flying") and _B.dist(m.pos, (b["x"], b["y"])) >= 300:
            _p788_fly = True
            _B.log_every(m.a, "p788fly", 120, f"[P788] 队长还在飞行中（旧坐标离 {b['npc']} {round(_B.dist(lpp, (b['x'], b['y'])))} 码，我离队长 {round(d)} 码），"
                                           f"不按旧坐标比距离，照飞 {b['npc']}")
    except Exception as ex788:   # noqa: BLE001
        _B.log_every(m.a, "p788err", 300, f"[P788] 队长飞行中判断出错：{repr(ex788)[:80]}")
    if _p936d and b is not None and b["npc"] == _p936d:
        _p788_fly = True     # P936：队友就飞在去 b 的路上，不按队长当前坐标比「近 300 码」
    if b is None or (_B.dist(lpp, (b["x"], b["y"])) >= d - 300 and not _p788_fly and not _p958rr):      # P958：中转点不要求比现在离队长近
        _B.log_every(m.a, "chasefly_skip", 120, f"[追队飞行] 不飞：终点 {b['npc'] if b else None} 离队长 "
                                              f"{round(_B.dist(lpp, (b['x'], b['y']))) if b else -1} 码，没比现在（{round(d)} 码）近 300 码以上")
        return False
    try:      # P619：队长刚「没起飞」还停在 b 这个飞行点，追队飞行不飞过去（13:25–14:00 已落地的人被叫回暴风城，25 分钟互相追）
        _ls = party.__dict__.get("_p619_leader_stuck")
        if _ls and b["npc"] == _ls[0] and now - _ls[1] < _B.P619_TRIED_S:
            _B.log_every(m.a, "p619chase", 300, f"[P619] 队长 {round(now - _ls[1])} 秒前在 {b['npc']} 没起飞，追队飞行不飞过去，原地等队长")
            return False
    except Exception:   # noqa: BLE001
        pass
    m._chase_fly_at = now
    _B.log(m.a, f"[追队飞行] 离队长 {round(d)} 码，从 {a['npc']}（离自己 {round(_B.dist(m.pos, (a['x'], a['y'])))} 码）"
             f"飞 {b['npc']}（离队长 {round(_B.dist(lpp, (b['x'], b['y'])))} 码），不步行追")
    if getattr(m, "_following", True):
        m.a.call("stop_follow")
        m._following = False

    def _fm():
        # P374：19:37 Linyeshfive 离 Dungar Longdrink 40 码却「找不到」——斯托姆威德单位多，limit=40 会把它截掉。
        # 改成 limit=150，按名字优先、再按离自己的距离排序；找不到时 _fm_names 记下前 10 个单位名，方便核对
        _es = m.look(limit=150)
        _es = sorted(_es, key=lambda e: (e.get("name") != a["npc"], _B.dist(m.pos, tuple(e["pos"][:2])) if e.get("pos") else 1e9))
        m._fm_names = [str(e.get("name")) for e in _es[:10]]
        return next((e for e in _es if e.get("name") == a["npc"]
                     or "flightmaster" in (e.get("roles") or [])), None)
    ent = _fm()
    if not ent:
        # P288：00:19:07 Linyeshfive 要走 787 码去 Dungar Longdrink，原来只给 90 秒的一次 goto，走不到就「找不到飞行管理员」，
        # 还锁 10 分钟不再试。改成每段 ≤60 秒、累计 ≤300 秒循环走近到 40 码内；被打 / 死亡就交回战斗；
        # 走近失败只锁 60 秒（CHASE_FLY_RETRY 之内），真正起飞后才保持 10 分钟锁
        _t_walk = _B.time.time() + 300
        _cur = m.pos
        _p756_n = _p756_stall = 0
        _p756_locked = False
        while _B.time.time() < _t_walk:
            if _B.dist(_cur, (a["x"], a["y"])) <= 40:
                break
            _p756_t0, _p756_p0 = _B.time.time(), _cur
            _B.goto(m.a, a["x"], a["y"], a["z"], tol=4, timeout=60)
            _cur = _B._lib.pos(m.a)
            # P756：goto <3 秒返回且位置移动 <10 码（路线被危险圈挡 / 路径失败）连续 2 次就不再空转，直接走「找不到」分支并锁满 CHASE_FLY_RETRY
            try:
                _p756_n += 1
                if _B.time.time() - _p756_t0 < 3 and _B.dist(_p756_p0, _cur) < 10:
                    _p756_stall += 1
                else:
                    _p756_stall = 0
                if _p756_stall >= 2:
                    _p756_locked = True
                    _B.log_every(m.a, "p756", 60, f"[P756] 走近 {a['npc']} 的 goto 连续 {_p756_stall} 次 <3 秒返回且没动（共 {_p756_n} 次，"
                                               f"位置 {[round(_cur[0]), round(_cur[1])]}，离它 {round(_B.dist(_cur, (a['x'], a['y'])))} 码），放弃走近")
                    break
            except Exception as ex:   # noqa: BLE001
                _B.log_every(m.a, "p756err", 300, f"[P756] 走近停滞检查出错：{repr(ex)[:80]}")
            _st = getattr(m.a, "_last_status", None) or {}
            if _st.get("combat") or (_st.get("life") or {}).get("state", "alive") != "alive":
                break
            ent = _fm()
            if ent:
                break
        ent = ent or _fm()
    if not ent:
        # P374：连续 2 次找不到就锁满 CHASE_FLY_RETRY（10 分钟），交给炉石/掉队逻辑，不再每 60 秒原地重试
        _far827 = _B.dist(_cur, (a["x"], a["y"]))
        try:     # P827：离它 >60 码是「走不到」不是「它不在」：不累计「第 N 次」，起点记 20 分钟坏点（22:01–22:18 同一个 Thorgrum 选了 5 次）
            if _far827 > 60 or _p756_locked:
                if not hasattr(m, "_p827_bad_start"):
                    m._p827_bad_start = {}
                m._p827_bad_start[a["npc"]] = _B.time.time() + 1200
                _B.log_every(m.a, "p827bad", 120, f"[P827] 走不到起点 {a['npc']}（离它 {round(_far827)} 码），记 20 分钟坏点，改炉石 / 步行追队")
        except Exception as ex827:   # noqa: BLE001
            _B.log_every(m.a, "p827err", 300, f"[P827] 记坏点出错：{repr(ex827)[:80]}")
        _miss = getattr(m, "_chase_fly_miss", 0) + (1 if _far827 <= 60 else 0)
        m._chase_fly_miss = _miss
        m._chase_fly_at = _B.time.time() if (_miss >= 2 or _p756_locked or _far827 > 60) else _B.time.time() - _B.CHASE_FLY_RETRY + 60   # P756：走近停滞直接锁满；P827：走不到也锁满
        _B.log(m.a, f"[追队飞行] 身边找不到飞行管理员 {a['npc']}（离它 {round(_B.dist(_cur, (a['x'], a['y'])))} 码，"
                 f"第 {_miss} 次；附近单位 {getattr(m, '_fm_names', [])}），"
                 f"{'10 分钟后再试，改走炉石/步行' if (_miss >= 2 or _p756_locked or _far827 > 60) else '60 秒后再试'}")
        return True
    if not _p734_close_in(m.a, ent, "追队飞行"):
        # P734：走不到交互距离按「找不到」处理，锁 60 秒，不发 flight_map
        m._chase_fly_at = _B.time.time() - _B.CHASE_FLY_RETRY + 60
        return True
    m._chase_fly_miss = 0
    node = party.fp_node[b["npc"]]
    r = m.a.call("flight_map", target=ent["id"])
    _, dests = _fp_nodes(r)
    _p786_note_dests(party, a["npc"], r)   # P786
    if not any(x.get("id") == node for x in dests):
        _B.log(m.a, f"[追队飞行] {a['npc']} 不能直飞 {b['npc']}，原文: {str(r)[:160]}")
        _p739_flight_fail(m, r)   # P739：飞行管理员交互失败后探测是否卡在骑乘状态
        return True
    r = m.a.call("fly", target=ent["id"], destination=node)
    if isinstance(r, dict) and r.get("error"):
        _B.log(m.a, f"[追队飞行] 起飞失败: {str(r.get('error'))[:80]}")
        _p739_flight_fail(m, r)   # P739
        return True
    t_end = _B.time.time() + 600
    while _B.time.time() < t_end:
        _B.time.sleep(5)
        if not (m.status() or {}).get("flying"):
            break
    _B.log(m.a, f"[追队飞行] 已落地 {b['npc']}")
    try:      # P762：落地后队长还在 >150 码外、路线下水（湖框内 z<水面）：不步行追，留在落地点等队长来接（P754 ③）
        m.status()
        _lp762 = party.leader.pos if getattr(party, "leader", None) is not None else None
        if _lp762 and _B.dist(m.pos, _lp762[:2]) > _B.P762_FAR_D:
            _hz762 = _B._route_hazard(m, tuple(_lp762[:3]), ignore_camps=True)
            if _hz762 and "湖框" in _hz762:
                m._p762_hold = (tuple(m.pos[:3]), _B.time.time())
                _B.log(m.a, f"[P762] 落地 {b['npc']} 后离队长 {round(_B.dist(m.pos, _lp762[:2]))} 码（队长 {[round(_lp762[0]), round(_lp762[1])]}），"
                         f"路线下水（{_hz762}），不步行追，在落地点 {_B.P762_HOLD_R} 码内等队长来接（最多 {_B.P762_HOLD_S} 秒）")
    except Exception as ex762:   # noqa: BLE001
        _B.log_every(m.a, "p762err", 300, f"[P762] 落地后判断路线出错：{repr(ex762)[:100]}")
    return True


def straggler_fly(m, party, f, fp, d, still):
    """P116：法师 15:27 后被服务器回滚到铁炉堡飞行点 Gryth Thurden 旁边（fp_known 有 Gryth Thurden 和
    Thelsamar 的 Thorgrum Borrelson），bot 只会等 1 小时炉石，B 一小时 0 战斗。
    掉队的人自己开过的飞行点里：他身边 80 码内有一个、队长附近（FP_NEAR_DEST 内、比他现在近 ≥300 码）有一个，
    就让他一个人飞过去；炉石在冷却又不在飞行点旁时，600 码内有开过的飞行点就先走过去。返回 True 表示动过身。"""
    now = _B.time.time()
    if now - getattr(f, "_straggler_fly_at", 0) < _B.STRAGGLER_FLY_RETRY:
        return False
    known = party.fp_known.get(f.name, set())
    fms = [x for x in _B._FMS if x.get("map") == m.map and x["npc"] in known and x["npc"] in party.fp_node]
    ends = [b for b in fms if _B.dist(m.pos, (b["x"], b["y"])) <= _B.FP_NEAR_DEST
            and _B.dist(m.pos, (b["x"], b["y"])) < d - 300]
    if not ends:
        return False
    b = min(ends, key=lambda x: _B.dist(m.pos, (x["x"], x["y"])))
    starts = sorted((a for a in fms if a is not b), key=lambda a: _B.dist(fp, (a["x"], a["y"])))
    if not starts:
        return False
    a = starts[0]
    da = _B.dist(fp, (a["x"], a["y"]))
    if da > _B.STRAGGLER_FP_R:
        # 炉石能用就交给下面的炉石逻辑；冷却中、原地 5 分钟以上、飞行点不远：先走过去
        hearth_ready = now - getattr(f, "_solo_hearth_at", 0) >= \
            (_B.HEARTH_CD if getattr(f, "_solo_hearth_ok", False) else _B.STRAGGLER_RETRY_S)
        if hearth_ready or da > _B.STRAGGLER_FP_WALK or still < _B.STRAGGLER_STILL_S:
            return False
        f._straggler_fly_at = now - _B.STRAGGLER_FLY_RETRY + 120     # 走过去后 2 分钟再判断能不能飞
        _B.log(m.a, f"[掉队飞行] {f.name} 炉石冷却中，先走 {round(da)} 码到他开过的飞行点 {a['npc']}")
        got = party.grab_followers()
        try:
            party._unfollow_all()
            _B.log(m.a, f"[P735] 等 {f.name} 走到飞行点 {a['npc']}（最多 90 秒）")   # P735：原 150 秒无日志
            _B.goto(f.a, a["x"], a["y"], a["z"], tol=6, timeout=90)
            _B.log(m.a, f"[P735] {f.name} 走向飞行点段结束")
        finally:
            party.release(got)
        return True
    f._straggler_fly_at = now
    b = _p958_reroute(m, party, fms, a, b, "掉队飞行")      # P958：直飞不到 b 就改飞中转点；都不行本次不飞
    if b is None:
        return False
    node = party.fp_node[b["npc"]]
    _B.log(m.a, f"[掉队飞行] {f.name} 从 {a['npc']} 飞 {b['npc']}（离队长 {round(d)} 码，"
             f"落地后离队长 {round(_B.dist(m.pos, (b['x'], b['y'])))} 码）")
    got = party.grab_followers()
    try:
        party._unfollow_all()
        ent = next((e for e in f.look(limit=40) if e.get("name") == a["npc"]
                    or "flightmaster" in (e.get("roles") or [])), None)
        if not ent:
            # P735：这段在队长线程里同步走，原 timeout=60 + 后面 150 秒走近，a1 曾 182 秒无日志；
            # 现在前后写日志、总时限压到 ≤90 秒（45 + 走近 45）
            _B.log(m.a, f"[P735] 等 {f.name} 走到飞行管理员 {a['npc']}（最多 45 秒）")
            _B.goto(f.a, a["x"], a["y"], a["z"], tol=4, timeout=45)
            _B.log(m.a, f"[P735] {f.name} 走近飞行管理员段结束")
            ent = next((e for e in f.look(limit=40) if e.get("name") == a["npc"]
                        or "flightmaster" in (e.get("roles") or [])), None)
        if not ent:
            _B.log(f.a, f"[掉队飞行] 身边找不到飞行管理员 {a['npc']}")
            return False
        if not _p734_close_in(f.a, ent, "掉队飞行", max_s=45, leader=m):    # P735 限时+日志；P734：同追队飞行，走到 8 码内才发 flight_map
            return False
        r = f.a.call("flight_map", target=ent["id"])
        _, dests = _fp_nodes(r)
        _p786_note_dests(party, a["npc"], r)   # P786
        if not any(x.get("id") == node for x in dests):
            _B.log(f.a, f"[掉队飞行] {a['npc']} 不能直飞 {b['npc']}，原文: {str(r)[:160]}")
            _p739_flight_fail(f, r)   # P739
            return False
        r = f.a.call("fly", target=ent["id"], destination=node)
        if isinstance(r, dict) and r.get("error"):
            _B.log(f.a, f"[掉队飞行] 起飞失败: {str(r.get('error'))[:80]}")
            _p739_flight_fail(f, r)   # P739
            return False
        # P735：队长线程同步等落地最长 600 秒，期间队长 tick 停转（20:29→20:34 队长 4 分 17 秒无日志）。
        # 上限改成按飞行直线距离估的时长 + 60 秒（约 10 码/秒），队长被打就提前返回，等待期间每 30 秒给队长写一条日志
        try:
            _est = min(600, _B.dist((a["x"], a["y"]), (b["x"], b["y"])) / 10 + 60)
        except Exception:
            _est = 600
        t_beg = _B.time.time()
        t_end = t_beg + _est
        while _B.time.time() < t_end:
            _B.time.sleep(5)
            if not (f.status() or {}).get("flying"):
                break
            try:
                _B.log_every(m.a, "p735wait", 30, f"[P735] 等 {f.name} 飞 {b['npc']} 落地，已等 "
                                                f"{round(_B.time.time() - t_beg)}/{round(_est)} 秒")
                if m.st.get("combat"):
                    _B.log(m.a, f"[P735] 队长被打，不再等 {f.name} 落地（已等 {round(_B.time.time() - t_beg)} 秒）")
                    break
            except Exception as e:
                _B.log(m.a, f"[P735] 等落地检查出错 {e}")
        q = (f.status() or {}).get("pos") or {}
        f._still_pos = None
        _B.log(f.a, f"[掉队飞行] 已落地 {b['npc']}，离队长 "
                 f"{round(_B.dist((q.get('x', 0), q.get('y', 0)), m.pos)) if q else '?'} 码")
    finally:
        party.release(got)
    return True


def straggler_hearth(m, party, f, fp):
    """P109 第 3 条：法师 14:41 起卡在铁炉堡门外 (-5046,-837)，离队长 1600 码，P108 让队长走过去接，路上被打死。
    掉队的人卡在已知卡点（或 30 分钟内在他脚下 15 码记过「连续两段走不动」），炉石点比他现在离队长近 ≥300 码，
    炉石冷却好了：让他自己炉石回据点，队长不过去。返回 True 表示已经炉石。"""
    now = _B.time.time()
    d = _B.dist(m.pos, fp)
    if d <= _B.STRAGGLER_HEARTH_D or not party.home or f.st.get("combat"):
        f._still_pos = None
        return False
    # P113：记录掉队的人原地不动多久（15:01:47 起法师在铁炉堡里 13 分钟没动，卡点列表里没有那里）
    sp = getattr(f, "_still_pos", None)
    if not sp or _B.dist(sp, fp) > 15:
        f._still_pos, f._still_since = fp, now
    still = now - getattr(f, "_still_since", now)
    if straggler_fly(m, party, f, fp, d, still):   # P116：站在已开的飞行点旁边就直接飞回队长那边
        return True
    # P113：只有确认回到炉石点（_solo_hearth_ok）才按 1 小时冷却算。旧版代码读条被打断也记了 1 小时，
    # 热更新保留了这个值，这里一并按失败处理：2 分钟后重试
    solo_cd = _B.HEARTH_CD if getattr(f, "_solo_hearth_ok", False) else _B.STRAGGLER_RETRY_S
    if getattr(f, "_solo_hearth_ok", False) == "home" and _B.dist(fp, party.home) > _B.STRAGGLER_HEARTH_D:
        # 15:27:31 法师炉石已回到 Thelsamar，15:27:47 游戏服务器重启没存档，重进后回到了铁炉堡。
        # 回到过炉石点、现在又在 1000 码外：10 分钟后再试一次，游戏真在冷却会回 cooldown，再按 1 小时算
        solo_cd = 600
    if now - getattr(f, "_solo_hearth_at", 0) < solo_cd:
        return False
    if now - (getattr(party, "hearth_at", 0) or 0) < _B.HEARTH_CD and _B.dist(fp, party.home) < 200:
        return False                             # 全队炉石过、他也确实在炉石点附近：炉石真在冷却
    if _B.dist(party.home, m.pos) > d - 300:
        return False
    choke = any(_B.dist(fp, c) <= 150 for c in _B.STRAGGLER_CHOKES)
    if not choke and still >= _B.STRAGGLER_STILL_S:
        choke = True
        _B.log_every(m.a, f"still:{f.name}", 300, f"[掉队] {f.name} 在 {[round(v) for v in fp[:2]]} 原地 "
                  f"{round(still / 60)} 分钟没动，按卡住处理")
    if not choke:
        try:
            choke = any(_B.dist((sx, sy), fp) <= 15 and until - 7200 >= now - 1800
                        for _tx, _ty, sx, sy, until in _B._lib.STUCK)
        except Exception:   # noqa: BLE001
            choke = False
    if not choke:
        return False
    _B.log(m.a, f"[掉队炉石] {f.name} 离队长 {round(d)} 码、卡在 {[round(v) for v in fp[:2]]}，"
             f"让他炉石回 {party.home_name}（离队长 {round(_B.dist(party.home, m.pos))} 码），队长不过去接")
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
        _B.time.sleep(1.5)
        r = f.a.call("use_item", item="Hearthstone")
        _B.log(f.a, "[掉队炉石] 使用炉石:", str(r)[:80])
        _B.time.sleep(13)
        q = (f.status() or {}).get("pos") or {}
        f._solo_hearth_at = _B.time.time()
        if "cooldown" in str(r).lower() or "not ready" in str(r).lower():
            f._solo_hearth_ok = "cd"             # 游戏里炉石真在冷却：按 1 小时算，别每 2 分钟试一次
            _B.log(f.a, "[掉队炉石] 炉石在冷却，1 小时内不再试")
        elif q and _B.dist((q.get("x", 0), q.get("y", 0)), party.home) < 200:
            f._solo_hearth_ok = "home"
            f._still_pos = None
            _B.log(f.a, f"[掉队炉石] 已回到 {party.home_name}")
        else:
            # 读条被打断（没到炉石点）：冷却没走，STRAGGLER_RETRY_S 后再试
            f._solo_hearth_ok = False
            _B.log(f.a, f"[掉队炉石] 炉石没成功（读条被打断？），{_B.STRAGGLER_RETRY_S // 60} 分钟后再试")
    finally:
        party.release(got)
    return True


def _fly_reach(m, party, dest):
    """出发点 FP_NEAR_START、目的地 FP_NEAR_DEST 码内都有全队开过的飞行点（maybe_fly 会飞过去）。"""
    known = set.intersection(*[party.fp_known.get(x.name, set()) for x in party.members]) if party.members else set()
    fms = [f for f in _B._FMS if f.get("map") == m.map and f["npc"] in known and f["npc"] in party.fp_node]
    return any(_B.dist(m.pos, (a["x"], a["y"])) <= _B.FP_NEAR_START for a in fms) and \
        any(_B.dist(dest, (b["x"], b["y"])) <= _B.FP_NEAR_DEST for b in fms)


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
    d = _B.dist(m.pos, p)
    if d <= hop + 10:
        return _B.goto(m.a, *p, tol=10, timeout=90)
    path = None
    if d > _B._lib.TRAIL_MIN:
        # P82：长途行程先找之前走通的路线（含从中段接上），沿它分段走。原来每段只给 goto 一个 60 码的目标，
        # 短于 TRAIL_MIN，轨迹回放永远不触发；B 从 Thelsamar 去 Mangeclaw 两次直接翻山卡在 [-5321,-2642]
        try:
            tr = _B._lib.trail_route(m.map, m.pos, tuple(p))
            if tr and _B.res_sick_left(m) > 0:      # P931：虚弱期不沿轨迹分段走，改走下面的 safer_path / 寻路；虚弱结束自动解除
                _B.log_every(m.a, "p931hop", 120, f"[P931] 复活虚弱期（还剩 {round(_B.res_sick_left(m))} 秒），hop_toward 不用轨迹，改走寻路")
                tr = None
        except Exception:   # noqa: BLE001
            tr = None
        if tr:
            # P134 第 2 条：19:53:29 轨迹回放走 19:49 记下的 [-9968,1054]→[-10658,997]，不经过 safer_path，
            # 29 秒后被 19 级 Dust Devil 打、牧师死在离它刷新点 20 码处。轨迹点碰到高级游荡怪范围或最近的死亡点就不用轨迹
            try:
                rlv = (getattr(m, "level", 1) or 1) + _B._danger0.ROAMER_ABOVE
                spots = _B._danger0.death_spots(m.map)
                bad_pt = next((q for q in tr if _B._danger0.roamers_near(m.map, q, rlv) or any(
                    _B.dist(q, s) <= _B._danger0.DEATH_R and abs(q[2] - s[2]) < 25 for s in spots)), None)
                # P140 第 1 条：21:33 B 因轨迹经过 (-10185,826) 的游荡怪范围而弃用，改走的服务器寻路爬上 (-9258,621) 的陡坡，
                # 25 分钟走不出来。附近 30 分钟内已「连续两段走不动」≥2 次，说明绕行路线走不通，已走通的轨迹比绕行风险小，照用
                _now = _B.time.time()
                if bad_pt and sum(1 for s in _B._lib.STUCK if s[4] - 7200 > _now - 1800
                                  and _B.dist(m.pos, (s[2], s[3])) <= 150) >= 2:
                    _B.log_every(m.a, f"trailstuck:{round(p[0])},{round(p[1])}", 300,
                              f"[轨迹] 绕行路线在这附近已卡 ≥2 次，虽然轨迹经过 {[round(v) for v in bad_pt[:2]]} 的危险点，仍沿已走通的轨迹走")
                    bad_pt = None
            except Exception:   # noqa: BLE001
                bad_pt = None
            if bad_pt:
                _B.log_every(m.a, f"trailbad:{round(p[0])},{round(p[1])}", 300,
                          f"[轨迹] 之前走通的路线经过 {[round(v) for v in bad_pt[:2]]}（高级游荡怪范围或死亡点），"
                          f"不用轨迹，改走绕开危险的路线")
                tr = None
                try:
                    sp, _d, _n = _B._danger0.safer_path(_B._lib._nav, m.map, tuple(m.pos[:3]), tuple(p[:3]),
                                                     getattr(m, "level", 1) or 1) if _B._lib._nav else (None, 0, 0)
                    if sp:
                        path = list(sp)
                except Exception:   # noqa: BLE001
                    pass
        if tr:
            path = [tuple(m.pos)] + tr
            _B.log_every(m.a, f"trailhop:{round(p[0])},{round(p[1])}", 300,
                      f"[轨迹] 沿之前走通的路线分段去 ({round(p[0])},{round(p[1])})（接入点 "
                      f"{round(_B._math.dist(tr[0][:2], m.pos[:2]))} 码外，{len(tr)} 个点）")
    try:
        if path is None:
            path = _B._lib._nav.find_path(m.map, m.pos, tuple(p)) if _B._lib._nav else None
            # P137 第 1 条：没有轨迹时原来直接用最短路径，B 转场去 Thor 时路线绕进 Duskwood 北缘被 20 级狼杀死。
            # 长途改用 safer_path（避开游荡怪范围和死亡点），并检查路线上有没有比队伍高 ≥5 级的怪刷新点
            if path and d > _B._lib.TRAIL_MIN and _B._lib._nav:
                try:
                    _sp, _dg, _note = _B._danger0.safer_path(_B._lib._nav, m.map, tuple(m.pos[:3]), tuple(p[:3]),
                                                          getattr(m, "level", 1) or 1)
                    if _sp:
                        path = list(_sp)
                        if _note:
                            _B.log_every(m.a, f"hopsafe:{round(p[0])},{round(p[1])}", 300, f"[赶路] {_note}")
                except Exception:   # noqa: BLE001
                    pass
    except Exception:   # noqa: BLE001
        path = None
    target = None
    if path:
        acc = 0
        for a, b in zip(path, path[1:]):
            acc += _B._math.dist(a[:2], b[:2])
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
        if c and _B.time.time() - c[0] < 600:
            return c[1]
        plan = m.a.call("path_plan", x=dest[0], y=dest[1], z=dest[2] if len(dest) > 2 else src[2])
        cps = (plan.get("checkpoints") or []) if isinstance(plan, dict) else []
        if not cps:
            _B.log_every(m.a, "server_wet_none", 300, f"[湖框] 服务器路线查不到（{str(plan)[:120]}），按直线判断")
            return None
        wet = any(_B.T.in_wet_nogo(m.map, (p["x"], p["y"])) and (p.get("z") or 99) < _B._wsurf(m.map, (p["x"], p["y"])) - 1
                  and _B._math.dist((p["x"], p["y"]), src[:2]) >= skip_r and _B._math.dist((p["x"], p["y"]), dest[:2]) >= skip_r
                  for p in cps)
        _B._SW_CACHE[key] = (_B.time.time(), wet)
        return wet
    except Exception as ex:   # noqa: BLE001
        _B.log_every(getattr(m, "a", None), "server_wet_err", 300, f"[湖框] 服务器路线判断出错：{repr(ex)[:120]}，按直线判断")
        return None


def _route_through_wet(m, dest, skip_r=60):
    """P393：从当前位置到 dest 的路线（本地网格；没有就取直线）上，离起点和终点 skip_r 码以外有点落在 T.WET_NOGO 里。"""
    src = tuple(m.pos[:3])
    pts = None
    try:
        if _B._lib._nav:
            pts = _B._p713_find_path(m, src, tuple(dest[:3]))   # P713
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
        seg = max(1, int(_B._math.dist(a[:2], b[:2]) // 15))
        dense += [(a[0] + (b[0] - a[0]) * k / seg, a[1] + (b[1] - a[1]) * k / seg) for k in range(seg)]
    dense.append(tuple(pts[-1][:2]))
    # P644：起点本身在湖框内（Lakeshire 城在框里）时，路线从起点到第一次走出框之前的点不算穿湖，
    # 只看「走出框后再次进框」的点；否则城里向东的点全被判穿湖，触发 P457 / P607 连续换区。
    _in_prefix = False
    try:
        _in_prefix = bool(_B.T.in_wet_nogo(m.map, src[:2]))
    except Exception:   # noqa: BLE001
        _in_prefix = False
    for q in dense:
        if _in_prefix:
            if _B.T.in_wet_nogo(m.map, q):
                _B.log_every(getattr(m, "a", None), "p644", 300, f"[P644] 起点在湖框内，路线框内起始段 {[round(q[0]), round(q[1])]} 不算穿湖")
                continue
            _in_prefix = False
        if _B._math.dist(q, src[:2]) < skip_r or _B._math.dist(q, dest[:2]) < skip_r:
            continue
        if _B.T.in_wet_nogo(m.map, q):
            return True
    return False


def _p540_dry_pts(m, name, pts, near_r=150, max_check=8):
    """P540：2026-11-26 11:13–11:20 去 1032 码外的 Blackrock Outrunner 刷新点，路线穿 Redridge 湖框，
    全队下水被 Lake Thresher / Murloc 围死 5 人。P456 只去掉落在湖里的刷新点，没管去刷新点的路线穿不穿湖。
    near_r 码外的刷新点按 _route_hazard 查一遍（最近的 max_check 个），路线穿湖框的不选。人已经在水里时不查。"""
    try:
        if not pts or m.map != 0 or (m.st or {}).get("swimming"):
            return pts
        far = sorted([q for q in pts if _B.dist(m.pos, q) > near_r], key=lambda q: _B.dist(m.pos, q))[:max_check]
        wet = []
        for q in far:
            why = _B._route_hazard(m, q, ignore_camps=True)
            if why and "湖框" in why:
                wet.append(q)
        if wet:
            pts = [q for q in pts if q not in wet]
            _B.log_every(m.a, f"p540:{name}", 600,
                      f"[P540] {name} 有 {len(wet)} 个刷新点的路线穿 Redridge 湖框，不选（剩 {len(pts)} 个）")
        return pts
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p540err", 600, f"[P540] 刷新点路线查湖出错：{repr(ex)[:80]}")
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
            if _B.T.in_wet_nogo(m.map, q) or (_in100 and "湖框" in (_B._route_hazard(m, q, ignore_camps=True) or "")):
                _B.log_every(m.a, "p510exp", 120, f"[P510] 探索点 ({round(q[0])},{round(q[1])}) 在 Redridge 湖框内 / 湖框 100 码内路线穿湖，重选")
                return False
        if not _B._lib._nav:
            return True
        if (m.st or {}).get("swimming"):
            return True                                     # 人已经在水里，起点本身就找不到路，交给 breath_guard
        path = _B._lib._nav.find_path(m.map, tuple(m.pos[:3]), tuple(q[:3]))
        if path:
            return True
        _B.log_every(m.a, "p387wet", 120, f"[P387] 探索点 ({round(q[0])},{round(q[1])}) 从当前位置没有可走的路"
                                       f"（多半在水里），重选")
        return False
    except Exception:   # noqa: BLE001
        return True


def _through_stuck(src, q):
    """P52：q 离最近 2 小时「连续两段走不动」的目的地 300 码内，或从 src 去 q 要经过卡住的位置（150 码内，
    且卡住处比 q 更近），就算走不到。"""
    now = _B.time.time()
    for tx, ty, sx, sy, until in getattr(_B._lib, "STUCK", []):
        if until < now:
            continue
        if _B._math.dist((q[0], q[1]), (tx, ty)) < 300:
            return True
        if (_B._seg_dist((sx, sy), src, q) < 150 and _B._math.dist((src[0], src[1]), (sx, sy)) > 30
                and _B._math.dist((src[0], src[1]), (sx, sy)) < _B._math.dist((src[0], src[1]), (q[0], q[1]))):
            # P790：卡住位置离出发点 <P790_NEAR_SRC 码（队员在主城里自己卡的口袋，如 Ironforge (-4841,-1062)）不算「路上」：
            # 它在每个方向的路线上都「更近」，会把主城里所有候选刷怪点（含 1348 码外的 Dragonmaw 营）滤光；
            # 近处的卡点由 nav 的永久卡点绕行 / jump_out 处理。远处的卡点照旧拦
            try:
                if _B._math.dist((src[0], src[1]), (sx, sy)) < _B.P790_NEAR_SRC:
                    _k = (round(sx), round(sy))
                    if _k not in _B._P790_SEEN:
                        _B._P790_SEEN.add(_k)
                        print(f"[{_B.time.strftime('%H:%M:%S')}][sys] [P790] 卡点 {[round(sx), round(sy)]} 离出发点只有 "
                              f"{round(_B._math.dist((src[0], src[1]), (sx, sy)))} 码，不当「路上卡点」去滤刷怪点", flush=True)
                    continue
            except Exception:   # noqa: BLE001
                pass
            return True
    return False


def _stuck_escape(m, party, glv):
    """P95 第 2 条：B 05:20–05:48 卡在 Thelsamar 西坡 (-5555,-2988)，探索点 6 次都落在卡点/禁区里，
    原来照样用最后一个点，28 分钟围着卡点转。现在：先回炉石点（≤800 码，走路）或 anchor，再强制按 P86 换区。
    每 10 分钟最多一次。返回 True 表示已处理。"""
    now = _B.time.time()
    if now - getattr(party, "_stuck_esc_t", 0) < 600:
        return False
    party._stuck_esc_t = now
    # P663：a1 08:34 脱困点就在湖里 (-9312,-2059,54)：人在水里先走回旱地，再往下按炉石 / 换区
    try:
        if _B._p663_in_water(m):
            _B._p663_ashore(m, "卡点脱困：")
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p663err2", 300, f"[P663] 脱困上岸出错：{repr(ex)[:100]}")
    home = party.home if party.home and _B.dist(party.home, m.pos) < 800 else None
    _B.log(m.a, f"[卡点脱困] 探索点都落在卡点或禁区里（在 {[round(v) for v in m.pos]}），"
             f"{'先走回 ' + str(party.home_name) if home else '直接'}换区")
    if home:
        _B.goto(m.a, *home[:3], tol=10, timeout=120)
    party.grind_center = None
    party.explore_r = 60
    for _ in range(_B.REGION_HITS - 1):                         # 凑满 REGION_HITS 次，直接换区
        party.__dict__.setdefault("_region_hits", []).append((m.pos[0], m.pos[1], now))
    _B.region_fallback(m, party, m.pos[0], m.pos[1], glv)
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
        now = _B.time.time()
        _h = [x for x in getattr(m, "_p969_hist", []) if now - x[0] <= 4] + [(now, _hp)]
        m._p969_hist = _h
        _drop = _h[0][1] - _hp
        _atts = [x for x in (_s.get("attacker_details") or []) if (x.get("distance") or 99) <= 40]
        if not _atts:
            return False
        _caster = any(("Conjurer" in str(x.get("name")) or "Voidwalker" in str(x.get("name"))) for x in _atts)      # P973 ④
        if _caster or len(_atts) >= 3:
            try:
                _B._p576_escape(m, _atts, hold_ok=False, party=party)
            except Exception:   # noqa: BLE001
                pass
        if not (_drop >= 25 or (_hp < 50 and len(_atts) >= 3)):
            return False
        _tp = _B._p973_trail_pt(m, party, _atts)
        if not _tp:
            # P978：没有来路点时不再「继续冲」，改成背离攻击者
            return _B._p978_flee_no_trail(m, party, d, _hp, _atts)
        _B.log_every(m.a, "p969c", 15, f"[P969] {m.name} 冲入口途中离入口 {round(d)} 码，4 秒掉 {round(_drop)}% 攻击者 {len(_atts)}，"
                                  f"冲不到，沿来路点 {[round(_tp[0]), round(_tp[1])]} 出圈，队友进本后再冲")
        m.a.call("move_to", x=_tp[0], y=_tp[1], z=_tp[2])
        _B.time.sleep(2)
        return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p969cerr", 300, f"[P969] 冲入口复核出错：{repr(ex)[:80]}")
        return False


def _p948_path_ok(m, pt):
    """P948：到 pt 路程 ≤150 码、≤直线 ×1.3、z 差 ≤25。网格没加载时只看直线 ≤150。"""
    try:
        straight = _B.dist(m.pos, pt)
        nav = getattr(_B._lib, "_nav", None)
        if not nav:
            return straight <= _B.P948_RUN_MAX
        z = nav.find_height(m.map, pt[0], pt[1], m.pos[2])
        if z is None or abs(z - m.pos[2]) > _B.P948_DZ:
            return False
        path = nav.find_path(m.map, tuple(m.pos[:3]), (pt[0], pt[1], z))
        if not path or len(path) < 2 or _B.dist(path[-1], pt) > 15:
            return False
        ln = sum(_B._math.dist(path[i][:2], path[i + 1][:2]) for i in range(len(path) - 1))
        if not (ln <= _B.P948_RUN_MAX and ln <= max(30.0, straight * _B.P948_RUN_K)):
            return False
        try:      # P965：撤退路径折线（每 15 码采样）离某个营地圈 / 冻结圈中心 < 半径+30 码就拒（自己已在该圈内的圈不算，免得全拒）
            for c_, r_ in list(_B.CAMP_ZONES) + _B._p649_zones():
                if _B.dist(m.pos, c_) <= r_ + 30:
                    continue
                for i in range(len(path) - 1):
                    a_, b_ = path[i], path[i + 1]
                    seg = max(1.0, _B._math.dist(a_[:2], b_[:2]))
                    for k in range(int(seg // 15) + 1):
                        t_ = min(1.0, k * 15.0 / seg)
                        if _B._math.dist((a_[0] + (b_[0] - a_[0]) * t_, a_[1] + (b_[1] - a_[1]) * t_), c_) < r_ + 30:
                            _B.log_every(m.a, "p965path", 30, f"[P965] 撤退点 ({round(pt[0])},{round(pt[1])}) 的路径穿圈 {c_} r{r_}，不选")
                            return False
        except Exception:   # noqa: BLE001
            pass
        return True
    except Exception:   # noqa: BLE001
        return False


def _p639_reach(m, pt):
    """P639 重开：从自己位置到 pt 本地网格有路，且路程 ≤ 直线 ×P639_ROUTE_K。网格没加载 / 出错时放行。"""
    try:
        nav = getattr(_B._lib, "_nav", None)
        if not nav:
            return True
        z = nav.find_height(m.map, pt[0], pt[1], m.pos[2])
        if z is None:
            return False
        path = nav.find_path(m.map, tuple(m.pos[:3]), (pt[0], pt[1], z))
        if not path or len(path) < 2:
            return False
        if _B.dist(path[-1], pt) > 15:
            return False
        ln = sum(_B._math.dist(path[i][:2], path[i + 1][:2]) for i in range(len(path) - 1))
        try:   # P727：撤退点地面高度和自己差 >40 码是另一层台地，路程要接近直线（≤1.2 倍）才算连通，否则拒
            if abs(z - m.pos[2]) > 40 and ln > _B.dist(m.pos, pt) * 1.2:
                _B.log_every(m.a, "p727reach", 30, f"[P727] 撤退点 {[round(pt[0]), round(pt[1])]} z={round(z)} 与自己 z={round(m.pos[2])} 差 >40 码"
                                                f"且路程 {round(ln)} > 直线×1.2，疑似另一层台地，拒")
                return False
        except Exception:   # noqa: BLE001
            pass
        # P760：路线上有点在湖框内且 z<LAKE_LAND_Z（下水）就拒；自己已在水里时不查（先由 _retreat_from 的岸点处理）
        try:
            if m.map == 0 and not _B._p663_in_water(m):
                _wet760 = sum(1 for q in path if len(q) > 2 and _B.T.p510_wet_pt(m.map, q[0], q[1], q[2]))
                if _wet760:
                    _B.log_every(m.a, "p760reach", 30, f"[P760] 撤退点 {[round(pt[0]), round(pt[1])]} 的路线有 {_wet760} 个点下水（湖框内 z<{_B.T.LAKE_LAND_Z:.0f}），拒")
                    return False
        except Exception:   # noqa: BLE001
            pass
        # P952：撤退点 (-3714,-1524) 一路是水，P194 没走到、撤退中死亡。路线水面段（含 24 小时水中死亡点）>40 码就拒；
        # 自己已在水里时不查（同 P760）；候选全被拒时下游 _p628_alt 降级为原地脱离 / 背离攻击者，不阻止行动
        try:
            if m.map == 0 and not _B._p663_in_water(m):
                _w952 = _B._lib._p929_wet_len(path, m.map)
                if _w952 > 40:
                    _B.log_every(m.a, "p952wet", 30, f"[P952] 撤退点 {[round(pt[0]), round(pt[1])]} 的路线水面段 {round(_w952)} 码 >40，拒")
                    return False
        except Exception:   # noqa: BLE001
            pass
        return ln <= max(30.0, _B.dist(m.pos, pt) * _B.P639_ROUTE_K)
    except Exception:   # noqa: BLE001
        return True


def _stuck_area(party):
    now = _B.time.time()
    recent = [s for s in getattr(_B._lib, "STUCK", []) if s[4] - 7200 > now - 600]
    areas = party.__dict__.setdefault("_bad_areas", [])
    for s in recent:
        hits = [t for t in recent if _B._math.dist((t[2], t[3]), (s[2], s[3])) < 30]
        if len(hits) >= _B.STUCK_AREA_N and not any(_B._math.dist((a[0], a[1]), (s[2], s[3])) < 30 and a[2] > now
                                                 for a in areas):
            areas.append((s[2], s[3], now + _B.STUCK_AREA_PARK))
            _B.log(party.leader.a, f"卡点 {[round(s[2]), round(s[3])]} 10 分钟内卡了 {len(hits)} 次，"
                                f"这片 30 分钟内不探索")


def _stuck_mount_check(m):
    """P124：法师 16:44 起所有施法 code 57 NOT_MOUNTED（没有坐骑、status 里也没有坐骑光环，
    flying=false、transport.on=false），跨两次死亡复活都不消失。服务器没有下马 / 取消光环的接口；
    实测 leave_world + enter_world 后服务器先把没飞完的航线续上（code 58），落地后施法恢复正常。
    所以 120 秒内 code 57 ≥5 次、自己不在飞行 / 载具上时，重进世界一次。"""
    now = _B.time.time()
    ts = [t for t in m.__dict__.get("_m57", []) if now - t < _B.STUCK_MOUNT_WIN] + [now]
    m._m57 = ts
    # P739：飞行管理员交互刚失败（120 秒内）时 code 57 一次就够判卡骑乘，不等 5 次
    _need = 1 if now - m.__dict__.get("_p739_fail_t", 0) < _B.STUCK_MOUNT_WIN else _B.STUCK_MOUNT_N
    if len(ts) < _need or now - m.__dict__.get("_m57_relog", 0) < _B.STUCK_MOUNT_CD:
        return
    st = m.st or {}
    if st.get("flying") or (st.get("transport") or {}).get("on") or st.get("combat"):
        return
    m._m57_relog, m._m57 = now, []
    _B.log(m.a, f"[卡状态] {m.name} 骑乘状态清不掉（{_B.STUCK_MOUNT_WIN} 秒内 code 57 {len(ts)} 次），重进世界")
    try:
        r1 = m.a.call("leave_world")
        _B.time.sleep(3)
        r2 = m.a.call("enter_world", character=m.name)
        _B.log(m.a, f"[卡状态] leave_world: {str(r1)[:40]}；enter_world: {str(r2)[:60]}")
    except Exception as ex:   # noqa: BLE001
        _B.log(m.a, f"[卡状态] 重进世界出错：{repr(ex)[:80]}")
    m.status()


def _p739_flight_fail(m, r):
    """P739：追队飞行起飞失败（flight could not start / not a flight master in range）时角色可能已被放进骑乘状态，
    之后第一次开战 / 补 buff 才连续 code 57（20:34 a4 56 秒、a3 14 分钟）。这里立刻放一个自己的 buff 探测，
    读一次事件；code 57 就由 _stuck_mount_check（此时只需 1 次）重进世界。探测每人 60 秒最多一次，出错只记日志。"""
    try:
        txt = str(r)
        if "flight could not start" not in txt and "not a flight master in range" not in txt:
            return
        now = _B.time.time()
        if now - m.__dict__.get("_p739_probe_t", 0) < 60:
            return
        st = m.st or {}
        if st.get("flying") or (st.get("transport") or {}).get("on") or st.get("combat"):
            return
        m._p739_probe_t = m._p739_fail_t = now
        sp = next((n for n in _B.P739_PROBE_SPELLS if m.spell(n)), None)
        _B.log(m.a, f"[P739] 飞行交互失败（{txt[:60]}），放 {sp} 探测是否卡在骑乘状态")
        if not sp:
            return
        m.a.call("cast", spell=m.spell(sp)["id"])
        _B.time.sleep(1.5)
        m._ev_t = 0                     # events() 10 秒限频，探测要立刻读
        m.events()
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p739err", 120, f"[P739] 探测出错：{repr(ex)[:80]}")


def best_inn(m, party):
    """(旅店名, 坐标, 离任务中心距离, 任务中心, 点数)；算不出来返回 None。"""
    c, n = _B.quest_center(m, party)
    if c is None:
        return None
    inns = [(_B.dist(c, pos[:2]), name, pos) for hub, name, mp, pos in _B._INNS
            if mp == m.map and hub not in _B.CAPITAL_ZONES and name not in _B.CAPITAL_INNS]
    # P329：旅店所在子区域探索等级 ≥ 队伍等级 +HIGH_ZONE_ABOVE 就不绑（12:46 全队绑到 Darkshire（25 级），
    # 之后炉石每次都落在高等级区，_high_zone_guard 退回→追队/回炉石→再进来，60 分钟 ≈50 次循环）
    try:
        _plv = _B.party_level(party)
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
                if _B.dist(x.pos, pos) <= 10:
                    why = "已在旅店点但 look 看不到老板"
                    break
                _B.goto(x.a, *pos, tol=4, timeout=min(300, _B.dist(x.pos, pos) / 5 + 60))
            if ent and ent["distance"] > 4:
                _B.goto(x.a, *ent["pos"], tol=3.5)
            if ent:
                r = x.a.call("set_home", target=ent["id"])
                if r and not (isinstance(r, dict) and r.get("error")):
                    res[x.name] = r
                    _B.log(x.a, f"[{tag}] P304 补绑成功：{name}")
                    continue
                why = f"set_home 返回 {str(r)[:80]}"
            elif not why:
                x.status()
                why = f"走 4 段后仍离旅店 {round(_B.dist(x.pos, pos))} 码，看不到老板"
            _B.log(x.a, f"[{tag}] P304 补绑失败：{why}")
            party._unbound.append(x.name)
        except Exception as ex:   # noqa: BLE001
            party._unbound.append(x.name)
            _B.log(x.a, f"[{tag}] P304 补绑出错：{repr(ex)[:80]}")
    if party._unbound:
        _B.log(party.leader.a, f"[{tag}] 未绑定：{party._unbound}（炉石仍绑在旧处，读炉石会落到别的旅店，不要步行穿营地回队）")
    return res


def _sw_fly_member(f, party, frm=None, to=None):
    """从飞行管理员 frm 飞到 to（默认 Darkshire 的 Felicia Maline → 暴风城 Dungar Longdrink）。成功落地返回 True。
    2026-11-25：frm / to 可传，回城从 Lakeshire 的 Ariena Stormfeather 起飞，办完事从暴风城飞回去。"""
    frm, to = frm or _B.SW_FM_FROM, to or _B.SW_FM_TO
    fm = next((x for x in _B._FMS if x["npc"] == frm), None)
    node = party.fp_node.get(to)
    if not fm or node is None:
        _B.log(f.a, f"[指令] 缺 {frm} 或 {to} 的航点记录，不能飞")
        return False
    try:
        f.a.call("stop_follow")
    except Exception:   # noqa: BLE001
        pass
    if _B.dist(f.pos[:2], (fm["x"], fm["y"])) > 8:
        _B._lib_goto(f.a, fm["x"], fm["y"], fm["z"], tol=5, timeout=150, max_legs=8)
        f.status()
    ent = next((e for e in f.look(limit=40) if e.get("name") == frm or "flightmaster" in (e.get("roles") or [])), None)
    if not ent:
        _B.log(f.a, f"[指令] 身边找不到飞行管理员 {frm}")
        return False
    if ent.get("distance", 0) > 8:
        _B._lib_goto(f.a, *ent["pos"], tol=3, timeout=40)
    r = f.a.call("flight_map", target=ent["id"])
    _, dests = _fp_nodes(r)
    if not any(x.get("id") == node for x in dests):
        _B.log(f.a, f"[指令] {frm} 不能直飞 {to}，原文: {str(r)[:160]}")
        return False
    r = f.a.call("fly", target=ent["id"], destination=node)
    if isinstance(r, dict) and r.get("error"):
        _B.log(f.a, f"[指令] 起飞失败: {str(r.get('error'))[:80]}")
        _p739_flight_fail(f, r)   # P739
        return False
    _B.log(f.a, f"[指令] 从 {frm} 飞往暴风城 {to}")
    _B.time.sleep(4)
    t_end = _B.time.time() + 600
    while _B.time.time() < t_end:
        _B.time.sleep(5)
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
            _B.log(f.a, f"[指令] 炉石读不了（{str(r.get('error'))[:60]}），照原路去暴风城")
            return False
        _B.log(f.a, "[指令] 离暴风城太远 / 在 Duskwood，不步行穿怪区，读炉石回 Lakeshire 等队伍飞回来")
        _B.time.sleep(12)
        f.status()
        return True
    except Exception as ex:   # noqa: BLE001
        _B.log(f.a, f"[指令] 读炉石出错：{repr(ex)[:80]}")
        return False


def _to_redridge(m, party):
    """control.json {"to_redridge": true}：路线指针挪到第 SW_AFTER_ROUTE_I 步（去 Redridge Mountains），
    清掉这一步以前的重试记录和当前目标任务；到了新据点由 bind_new_hub 把炉石绑在 Lakeshire。"""
    party.route_i = _B.SW_AFTER_ROUTE_I
    party.route_tries = {k: v for k, v in party.route_tries.items() if k < _B.SW_AFTER_ROUTE_I}
    party.route_skip = {j for j in party.route_skip if j < _B.SW_AFTER_ROUTE_I}
    party.focus = None
    party.save()
    _B.log(m.a, f"[指令] 路线指针挪到第 {_B.SW_AFTER_ROUTE_I} 步（去 Redridge Mountains 的 Magistrate Solomon），到了据点把炉石绑到 Lakeshire")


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
    _B.log(m.a, f"[指令] 路线指针挪到第 {_B.WETLANDS_ROUTE_I} 步（去 Wetlands 的 Captain Stoutfist），坐地铁到铁炉堡后走大路")


def _bag_stuck(party):
    """有人背包 0 空格已持续 ≥BAG_STUCK_S 秒、且有东西能存银行 → 名字列表（满了就记开始时间，有空格就清掉）。"""
    out = []
    now = _B.time.time()
    for x in party.members:
        try:
            if x.bag_items().get("slots_free", 16) > 0:
                x._bagfull_since = None
                continue
            if not getattr(x, "_bagfull_since", None):
                x._bagfull_since = now
            if now - x._bagfull_since >= _B.BAG_STUCK_S and (_B._bank_surplus(x) or _B._bankable(x)):
                out.append(x.name)
        except Exception:   # noqa: BLE001
            continue
    return out


def _jump_toward(x, here, tgt):
    """朝 tgt 方向（正前、左右各偏 0.6 弧度）跳，直到 path_plan 到 tgt 不再是 no_path / partial 或跳不动。
    返回是否脱困（路通了）。"""
    import math as _m
    for _ in range(_B.JUMP_TRIES):
        st = x.a.call("status") or {}
        if (st.get("hp_pct") or 100) < _B.JUMP_HP_MIN or st.get("combat") or st.get("swimming"):
            return False
        p = st.get("pos") or {}
        cur = (p.get("x", here[0]), p.get("y", here[1]), p.get("z", here[2]))
        plan = x.a.call("path_plan", x=tgt[0], y=tgt[1], z=tgt[2])
        if isinstance(plan, dict) and plan.get("status") == "complete":
            return _B.dist(cur, here) > 3
        f = _m.atan2(tgt[1] - cur[1], tgt[0] - cur[0])
        moved = False
        for df in (0.0, 0.6, -0.6):
            x.a.call("jump", mode="forward", facing=f + df)
            _B.time.sleep(2.2)                                # 等落地（落得更低时要多一会儿）
            q = (x.a.call("status") or {}).get("pos") or {}
            if abs(q.get("z", cur[2]) - cur[2]) > 1 or _B.dist((q.get("x", cur[0]), q.get("y", cur[1])), cur[:2]) > 3:
                moved = True
                break
        if not moved:
            return False
    plan = x.a.call("path_plan", x=tgt[0], y=tgt[1], z=tgt[2])
    return isinstance(plan, dict) and plan.get("status") == "complete"


def _stuck_watch(m, party):
    if m is not party.leader or len(party.members) < 2 or _B.time.time() - party.__dict__.get("_stk_t", 0) < _B.STUCK_POLL_S:
        return
    party._stk_t = _B.time.time()
    if any(x.st.get("combat") for x in party.members):
        return
    seen = party.__dict__.setdefault("_stk_pos", {})
    now = _B.time.time()
    lp = m.pos
    # 只看活着、离队长 STUCK_NEAR 码内的人：08:24 队长在暴风城，牧师灵魂在 3000 码外的赤脊山，队长到「队伍中心」no_path，
    # 被当成卡住用了 unstuck。远处的人（跑尸、飞行、在别的城）不算「队伍」
    others = [x for x in party.members if x is not m and x.st.get("pos")
              and (x.st.get("life") or {}).get("state", "alive") == "alive"
              and _B.dist(lp, (x.st["pos"]["x"], x.st["pos"]["y"], x.st["pos"].get("z", 0))) <= _B.STUCK_NEAR]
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
        if not s or _B.dist(s[0], here) > 5:
            seen[x.name] = (here, now)
            continue
        if now - s[1] < _B.STUCK_S or now - x.__dict__.get("_stk_unstuck", 0) < 600:
            continue
        try:   # P702：判卡住前读一次真实位置：x.st 可能因队员在长 goto 里没刷新而冻结（13:57 误报 800 码）
            _rs = x.a.call("status")
            _rp = (_rs or {}).get("pos") if isinstance(_rs, dict) else None
            if _rp:
                _rh = (_rp["x"], _rp["y"], _rp.get("z", 0))
                if _B.dist(_rh, here) > 5:
                    _B.log_every(x.a, "p702_stk", 120, f"[P702] {x.name} 记录位置冻结 {round(now - s[1])} 秒（读数 {[round(v) for v in here]}，"
                                                    f"实际 {[round(v) for v in _rh]}），不当卡住")
                    x.st["pos"] = _rp
                    seen[x.name] = (_rh, now)
                    continue
        except Exception as _e702:   # noqa: BLE001
            _B.log_every(x.a, "p702_err", 600, f"[P702] 读真实位置出错：{repr(_e702)[:100]}")
        if x is not m and _B.dist(here, lp) > _B.STUCK_NEAR:
            continue                                   # 离队长太远的（跑尸 / 别的区）不按「走不到队长」处理
        if x is m:
            if not others:
                continue
            _op = [(o.st["pos"]["x"], o.st["pos"]["y"], o.st["pos"].get("z", 0)) for o in others]
            if all(_B.dist(here, q) <= _B.STUCK_SEP for q in _op):
                # 用户 2026-11-27「角色卡在山边了」：08:05–08:20 队长卡在 Redridge 山坡口袋 (-8975,-2545,164) 15 分钟，
                # 队友跟到身边（盗贼 17 码、低 14 码）就不算「走不到队伍」，一直没跳也没 unstuck。
                # 队友都在附近时，改看到最近那个队友有没有路：没有路就是自己困在口袋里
                tgt = min(_op, key=lambda q: _B.dist(here, q))
                if _B.dist(here, tgt) < 5:
                    continue
            else:
                tgt = (sum(q[0] for q in _op) / len(_op), sum(q[1] for q in _op) / len(_op), sum(q[2] for q in _op) / len(_op))
        else:
            if _B.dist(here, lp) <= _B.STUCK_SEP:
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
                                                       and _B.dist((_ae.get("x", 0), _ae.get("y", 0), _ae.get("z", 0)), tgt) > 15)
        if not _blocked:
            continue
        x._stk_unstuck = now
        try:   # P727：卡住处如果是撤退点附近，把撤退点作废并记 30 分钟「走不到」（80→P628 的 100 码内都不再选），共享点也清掉
            _rp727 = getattr(party, "_retreat_pt", None)
            if _rp727 and _B.dist(here, (_rp727[1], _rp727[2])) <= 150:
                party._retreat_pt = None
            if _rp727 and _B.dist(here, (_rp727[1], _rp727[2])) <= 150:
                _B._p628_note(x, _rp727[1], _rp727[2])
            _B._p628_note(x, here[0], here[1])
            _B.log_every(x.a, f"p727stk:{x.name}", 60, f"[P727] {x.name} 卡在 {[round(v) for v in here]} 走不到队伍，这点 100 码内 30 分钟不再选作撤退点")
        except Exception as ex727:   # noqa: BLE001
            _B.log_every(x.a, "p727err", 300, f"[P727] 作废撤退点出错：{repr(ex727)[:80]}")
        # 用户 2026-11-25「在山上往下跳，只要摔不死，也作为一种脱困的手段」：先朝队伍方向（左右各偏 35°）跳，
        # 每跳一次看落点：血量低于 JUMP_HP_MIN 就停；路通了就不用 unstuck。22:10 三人从 z 150 跳到谷底 59，血量 100%
        moved = _jump_toward(x, here, tgt)
        if moved:
            _B.log(x.a, f"[卡住] {x.name} 在 {[round(v) for v in here]} {round(now - s[1])} 秒没动、走不到队伍，朝队伍方向跳下脱困")
            seen.pop(x.name, None)
            continue
        r = x.a.call("unstuck")
        _B.log(x.a, f"[卡住] {x.name} 在 {[round(v) for v in here]} {round(now - s[1])} 秒没动、和队伍之间没有路（path_plan no_path），"
                 f"用 unstuck：{str(r)[:160]}")
        seen.pop(x.name, None)


def _p959_fetch_stuck(m, party, far):
    """P959：[等人] 队员掉队 >300 码、该队员卡住（_stuck_pick 15 分钟内 / P272 追队没走动 ≥2 次）：
    原地等满 P959_WAIT_S 秒后队长往他走到 ≤P959_NEAR_D 码（过 _line_high / _line_dense / P711，水面段 >40 码换更近的点）。
    累计满 P959_CAP_S 秒或所有候选点被挡，只写日志返回 False，原逻辑照旧。返回 True = 这一 tick 已处理。"""
    now = _B.time.time()
    sp = party.__dict__.get("_stuck_pick", {})
    cand = []
    prog = party.__dict__.setdefault("_p959_prog", {})
    for f in far:
        if f.map != m.map or _B._p686_xmap(m, f) or not f.st.get("pos") or f.name in _p789_stuck_names(party):
            continue
        d = _B.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"]))
        if d <= _B.P959_FAR_D:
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
        _B.log_every(m.a, "p959w", 30, f"[P959] {f.name} 离队长 {round(d)} 码且卡住，原地等 {round(waited)}/{_B.P959_WAIT_S} 秒后队长过去接")
        return False
    if waited >= _B.P959_WAIT_S + _B.P959_CAP_S:
        _B.log_every(m.a, "p959cap", 300, f"[P959] 队长去接 {f.name} 已 {round(waited - _B.P959_WAIT_S)} 秒 ≥{_B.P959_CAP_S}，不再干预，交给原逻辑")
        return False
    fp = (f.st["pos"]["x"], f.st["pos"]["y"], f.st["pos"].get("z", m.pos[2]))
    last_bad = None
    for k in (1.0, 0.75, 0.5):       # 第 1 个点 = 离落单者 NEAR_D 码处；水面多就换更靠近队长的岸点
        tgt_d = (d - _B.P959_NEAR_D) * k
        if tgt_d < 20:
            continue
        r = tgt_d / d
        tgt = (m.pos[0] + (fp[0] - m.pos[0]) * r, m.pos[1] + (fp[1] - m.pos[1]) * r, m.pos[2] + (fp[2] - m.pos[2]) * r)
        if _B._lib._p929_wet_len([m.pos, tgt], m.map) > _B.P959_WET_MAX:
            last_bad = "水面段 >%d 码" % _B.P959_WET_MAX
            continue
        _bad = _B._line_high(m, party, m.pos, tgt, above=_B.HIGH_ZONE_ABOVE) or _B._line_dense(m, party, m.pos, tgt)
        if _bad:
            last_bad = f"{[round(v) for v in _bad[0][:2]]}，{_bad[1]}"
            continue
        if _B._p711_fetch(m, party, f, fp, "P959 卡住落单者回头接"):
            return True
        _B.log_every(m.a, f"p959go:{f.name}", 60, f"[P959] {f.name} 离队长 {round(d)} 码且卡住，原地等满 {round(waited)} 秒，队长往他走到 ≤{_B.P959_NEAR_D} 码"
                                                 f"（目标点离我 {round(tgt_d)} 码）")
        hop_toward(m, tgt)
        return True
    _B.log_every(m.a, "p959bad", 300, f"[P959] 往 {f.name} 的接人路线都不可用（{last_bad}），队长不去，交给原逻辑")
    return False


def _lt_work_explore(m, party):  # _lt_work 第 7 段（原语句 71–96），返回 True = 接管本 tick
    _ctx = party._ltc
    if not _ctx.needs or _ctx.stuck_needs:
        _B._p840_drown_freeze(m)       # P840：10 分钟内同一片水域 ≥2 人次溺水，登记 30 分钟冻结圈
        areas = [a for a in party.__dict__.get("_bad_areas", []) if a[2] > _B.time.time()]
        party._bad_areas = areas

        def in_bad_area(q):
            return any(_B.dist(q, (a[0], a[1])) < _B._area_r(a) for a in areas)

        def _unreach_near(q):
            # P839：同一目标（200 码聚类）连续 3 次没走动，冷却 30 分钟内不选
            try:
                if any(_B.dist(q, c[:2]) < 200 and c[2] > _B.time.time() for c in party.__dict__.get("_p839_cool", [])):
                    return True
            except Exception:   # noqa: BLE001
                pass
            return _B._through_stuck(m.pos, q)

        crowd_lim = 1 if _B._no_healer(party) else 2
        crowd_rej = {}

        def _sparse(n, ps):
            # P110：无任务刷怪原来不查密度，14:12 把没治疗的 B 带进 Rockjaw（最近刷新点 30 码内 4 只别的怪）团灭，
            # 14:37 又去 Stonesplinter（30 码内 5–7 只）。和 P98 同一套规则：每种怪只看最近 8 个点，
            # 没治疗留 ≤1 只、有治疗 ≤2 只的点；一个都不满足就不选这种怪（宁可往外找，也不进密集点）
            near = sorted(ps, key=lambda q: _B.dist(m.pos, q))[:8]
            # P138 第 1 条：「无任务，全队去刷 X」兜底选点也要避开热死亡点（P136 只在 grind 行动里查）
            try:
                _dsp = _B._danger0.death_spots(m.map)
                # P139 第 1 条：半径 100 → 150（22:13 选的 Riverpaw Brute 离营地 131 码，100 码挡不住）
                near = [q for q in near if sum(1 for d in _dsp if _B.dist(d, q) <= 150) < 3]
            except Exception:   # noqa: BLE001
                pass
            near = [q for q in near if not _B._in_camp_zone(m.map, q)]      # P144 第 1 条
            # P553 重开：密度判断原来只接在 focus 任务的 _avoid_death_trips，无任务刷怪（07:17 Blackrock 营 / 08:29 gnoll 营）不经过它
            try:
                _dn553 = [(q, _B._camp_density_n(m, party, q)) for q in near]
                _bad553 = [(q, c) for q, c in _dn553 if c >= _B.CAMP_DENSITY_N]
                if _bad553:
                    _B.log_every(m.a, f"p553g:{n}", 600,
                              f"[P553] 无任务刷 {n}：{len(_bad553)} 个点 {_B.CAMP_DENSITY_R} 码内有 ≥{_B.CAMP_DENSITY_N} 只比队伍高的怪（怪营，如 "
                              f"{[round(v) for v in _bad553[0][0][:2]]} 有 {_bad553[0][1]} 只），不选")
                    near = [q for q, c in _dn553 if c < _B.CAMP_DENSITY_N]
            except Exception as ex553:   # noqa: BLE001
                _B.log_every(m.a, "p553err", 600, f"[P553] 无任务刷怪密度检查出错：{repr(ex553)[:80]}")
            ok = [q for q in near if _B._spot_crowd(m, q, view=m.pos) <= crowd_lim]
            if not ok and near:
                crowd_rej[n] = (near[0], _B._spot_crowd(m, near[0], view=m.pos))
            return ok

        _rej607 = {}     # P607：怪 → 选点被滤光的那一步，选点全空时写进诊断

        def spots(lo, hi, ok, use_db=False):
            # P52：刷怪目标也守 MOB_LEVEL_ABOVE（B 是 1），并按 mob_levels.json 的等级再挡一次
            # （world_memory 里看到的等级可能偏低，如 Stonesplinter Scout 记成 11、实际 11–12）
            cap = _ctx.glv + getattr(_B.RC.book(party), "MOB_LEVEL_ABOVE", 2)
            hi = min(hi, cap)
            out = []
            for n, ps in _B.world.mobs_in_level(m.map, lo, hi):
                if (_B._MOB_LV.get(n) or 0) > cap or _B._friendly_mob(m.map, n) or _B._rare_mob(n) or n in _B._p839_water_names():
                    continue
                # P840：P839 冷却过的怪名 30 分钟内整种不选（原来只按 200 码聚类，换到同湖另一簇就绕过冷却；所有选点入口共用 spots）
                if any(len(c) > 3 and c[3] == n and c[2] > _B.time.time() for c in party.__dict__.get("_p839_cool", [])):
                    continue
                if use_db:
                    # P607：world_memory 每种怪只记一个簇质心，被 bad / P602 / 湖框滤掉就整种怪不可用（同 P459）；
                    # 改用 classic.db 里这种怪的其它刷新点（最近 12 个），后面走同一串过滤
                    try:
                        ps = sorted((q for q in _B.db_spawns(m.map, n) if ok(q)), key=lambda q: _B.dist(m.pos, q))[:12]
                    except Exception:   # noqa: BLE001
                        ps = []
                # P689：原来 ok / 10 分钟不选 / 坏区 / 卡点四种拒绝都写成「bad/坏区/卡点」，看不出哪层滤光；拆开并计数
                _c689 = {"超出行程范围": 0, "10分钟不选": 0, "坏区": 0, "卡点": 0}
                _ps689 = []
                _near670 = None   # P670：被拒掉的最近 1 个点，写进诊断
                for q in ps:
                    try:
                        if not ok(q) or in_bad_area(q) or _unreach_near(q) or _ctx.bad.get((round(q[0]), round(q[1])), 0) >= _B.time.time():
                            if _near670 is None or _B.dist(m.pos, q) < _B.dist(m.pos, _near670):
                                _near670 = q
                    except Exception:   # noqa: BLE001
                        pass
                    if not ok(q):
                        _c689["超出行程范围"] += 1
                    elif _ctx.bad.get((round(q[0]), round(q[1])), 0) >= _B.time.time():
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
                    _ml = _B._min_lvl(party) or _ctx.glv
                    _ps2 = []
                    for q in ps:
                        _q2 = _B._p602_pick(m.map, n, q, _ml)
                        if _q2 is None:
                            continue
                        # P648：P602 换出来的点没再过 ok()，可能落进营地圈 / 撤退点硬过滤（_p639_bad）里
                        if _q2 is not q and (_B._in_camp_zone(m.map, _q2) or _B._p639_bad(m, _q2)):
                            _B.log_every(m.a, f"p648:{n}", 300, f"[P648] P602 给 {n} 换的点 {[round(_q2[0]), round(_q2[1])]} 在营地圈 / 危险点内，不选")
                            continue
                        if _q2 is not q:
                            _B.log_every(m.a, f"p602:{n}", 300, f"[P602] 刷 {n} 的点 {[round(q[0]), round(q[1])]} 150 码内有 "
                                      f"{_B._p602_hi(m.map, q, _ml)} 个高级刷新点，改去 {[round(_q2[0]), round(_q2[1])]}")
                        _ps2.append(_q2)
                    ps = _ps2
                    if not ps:
                        _rej607.setdefault(n, "P602 高级刷新点")
                    # P607：P457 / 落空把 bad 记在「改去」后的点上，但上面按原点 q 查 bad，改点后永远查不到，
                    # 每轮重选同一点、22 分钟没目标；改点之后再查一次 bad
                    _nb = len(ps)
                    ps = [q for q in ps if _ctx.bad.get((round(q[0]), round(q[1])), 0) < _B.time.time()]
                    if len(ps) < _nb:
                        _B.log_every(m.a, f"p607:{n}", 300, f"[P607] {n} 改点后的点还在 10 分钟不选里，跳过 {_nb - len(ps)} 个，换别的怪")
                except Exception as _ex:   # noqa: BLE001
                    _B.log_every(m.a, "p602err", 600, f"[P602] 判断出错：{repr(_ex)[:100]}")
                # P457（P456 重开）：18:27:07「无任务，全队去刷 Murloc Minor Tidecaller [-9384,-2453]」落在 T.WET_NOGO 框内，
                # 随后 18:28-18:29 死 2 人。兜底选点和任务刷新点一样不选框内的点
                _n607 = len(ps)
                ps = [q for q in ps if not _B.T.in_wet_water(m.map, q)]   # P579：湖岸点不拦
                if _n607 and not ps:
                    _rej607.setdefault(n, "湖框")
                # P398：集火判「够不到」的怪所在点 40 码内的刷怪点 15 分钟不选（原来只挡集火，「去刷 X」仍回同一点）
                _up = [u for u in party.__dict__.get("_unreach_pts", []) if u[2] > _B.time.time()]
                if _up:
                    ps = [q for q in ps if not any(_B.dist(q, u[:2]) < 40 for u in _up)]
                # P194：「无任务，全队去刷 X」兜底选点也要避开高级/稀有怪出没点 STRONG_SPOT_R 码
                # （14:39 选的 Young Goretusk 点 (-10407,1043) 离 Dust Devil 出没点 (-10351,1115) 约 90 码）
                _n607 = len(ps)
                ps = [q for q in ps if not _B._near_strong_spot(party, q, _B.STRONG_SPOT_R)]
                if _n607 and not ps:
                    _rej607.setdefault(n, "高级/稀有怪出没点")
                # P201：静态稀有怪刷新点（classic.db Rank 2/4）100 码内的点也不选
                _rr = [(q, _B._near_static_rare(m.map, q, _B._min_lvl(party) or _ctx.glv)) for q in ps]
                if any(r for _q, r in _rr):
                    _hit = next(r for _q, r in _rr if r)
                    _B.log_every(m.a, f"p201:{n}", 300, f"[P201] 刷 {n} 的点离稀有怪 {_hit[0]} 刷新点只有 {_hit[1]} 码，不选这些点")
                    ps = [q for q, r in _rr if not r]
                    if not ps:
                        _rej607.setdefault(n, "稀有怪刷新点")
                # P659：Ardo Dirtpaw（24 级 Rank 0，不算稀有）紧贴 Redridge 北侧点，拉任何一只都带来全簇；
                # 点 P659_R 码内有 MinLevel ≥ 队伍最低等级 +P659_GAP 的敌对怪刷新点就不选（沿用 _hostile_density，非稀有/非友方）
                if ps:
                    try:
                        _ml659 = _B._min_lvl(party) or _ctx.glv
                        _hi659 = [q for q in ps if _B._hostile_density(m.map, q, _B.P659_R, _ml659 + _B.P659_GAP) > 0]
                        if _hi659:
                            _B.log_every(m.a, f"p659s:{n}", 300, f"[P659] 刷 {n} 的点 {[round(_hi659[0][0]), round(_hi659[0][1])]} "
                                      f"{_B.P659_R} 码内有 ≥{_ml659 + _B.P659_GAP} 级怪刷新点，不选这 {len(_hi659)} 个点")
                            ps = [q for q in ps if q not in _hi659]
                            if not ps:
                                _rej607.setdefault(n, "P659 高级怪刷新点")
                    except Exception as _ex659:   # noqa: BLE001
                        _B.log_every(m.a, "p659err", 600, f"[P659] 选点判断出错：{repr(_ex659)[:100]}")
                # P625：目标点 200 码内 120 分钟 ≥3 人次死亡的点不选（Redridge Alpha/Basher 营一小时死 4 人次仍被选回）；
                # 队伍最低等级 ≥24 解除。共用 _recent_deaths_near（P176/P455 同一个死亡点查询）
                if ps and (_B._min_lvl(party) or _ctx.glv) < 24:
                    try:
                        # P625 重开：阈值改成 ≥2 人次 / 120 分钟（与 P600 的 ≥2 人次判据一致，原 ≥3 要死 3 人才挡，
                        # 22:35 选回 Basher 点时窗口内只有 1 人次）；再加 ≥3 人次 / 6 小时的长窗口（120 分钟窗口过期后又选回同一点）
                        # P841：按死者去重 + 不计溺水 / 水中死亡（同一人在水里连死两次挡掉了 Wetlands 唯一能打的 Mosshide 点）
                        _kw841 = dict(distinct=True, skip_water=True)
                        _hot = [q for q in ps if _B._recent_deaths_near(q[0], q[1], 7200, 200, **_kw841) >= 2
                                or _B._recent_deaths_near(q[0], q[1], 21600, 200, **_kw841) >= 3
                                # P696：加 48 小时长窗口（Blackrock Renegade 点 48 小时死 10 人次，最近一次 10 小时前，6 小时窗口漏掉）
                                or _B._recent_deaths_near(q[0], q[1], 172800, 200, **_kw841) >= 5
                                or _B._recent_deaths_near(q[0], q[1], 172800, 120, **_kw841) >= 3]
                        try:
                            _rel841 = [q for q in ps if q not in _hot and _B._recent_deaths_near(q[0], q[1], 7200, 200) >= 2]
                            if _rel841:
                                _B.log_every(m.a, f"p841:{n}", 300, f"[P841] 刷 {n} 的点 {len(_rel841)} 个：200 码内 120 分钟 ≥2 次死亡但是同一人 / 溺水，不算死亡圈，保留")
                        except Exception:   # noqa: BLE001
                            pass
                        if _hot:
                            _B.log_every(m.a, f"p625:{n}", 300, f"[P625] 刷 {n} 的点 {[round(_hot[0][0]), round(_hot[0][1])]} "
                                      f"200 码内 120 分钟 ≥2 / 6 小时 ≥3 / 48 小时 ≥5（120 码 ≥3）人次死亡，不选这 {len(_hot)} 个点")
                            ps = [q for q in ps if q not in _hot]
                            if not ps:
                                _rej607.setdefault(n, "P625 死亡点")
                    except Exception as _ex:   # noqa: BLE001
                        _B.log_every(m.a, "p625err", 600, f"[P625] 判断出错：{repr(_ex)[:100]}")
                # P638：营地圈 30 分钟 ≥2 人次死亡触发撤退后，该圈 250 码内的刷怪点 6 小时不选
                try:
                    _cool638 = [c for c in party.__dict__.get("_p638_cool", []) if c[2] > _B.time.time()]
                    if _cool638 and ps:
                        _n638 = len(ps)
                        ps = [q for q in ps if not any(_B.dist(q, c[:2]) <= c[3] for c in _cool638)]
                        if len(ps) < _n638:
                            _B.log_every(m.a, f"p638spot:{n}", 300, f"[P638] 刷 {n} 的点有 {_n638 - len(ps)} 个在冷却圈内，不选")
                        if not ps:
                            _rej607.setdefault(n, "P638 冷却圈")
                except Exception as _ex:   # noqa: BLE001
                    _B.log_every(m.a, "p638err", 600, f"[P638] 选点过滤出错：{repr(_ex)[:100]}")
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
        known = spots(_ctx.glv - 1, _ctx.glv + 2, lambda q: _B.dist(q, m.pos) < _B.GRIND_TRIP
                      or _B.dist(q, party.anchor) < _B.ZONE_RADIUS)
        if crowd_rej:
            # P125 第 2 条：记下刚跳过的密集点，DENSE_KEEP_S 内集火选怪 / 走近都排除这附近的怪
            _now = _B.time.time()
            ds = [d for d in party.__dict__.get("_dense_spots", []) if _now - d[2] < _B.DENSE_KEEP_S]
            for q, c in crowd_rej.values():
                if not any(_B.dist(q, d) < 5 for d in ds):
                    ds.append((q[0], q[1], _now))
            party._dense_spots = ds[-40:]
            _B.log_every(m.a, "grindcrowd", 300, "[选点] 无任务刷怪跳过密集点：" + "，".join(
                f"{n} {[round(v) for v in q[:2]]} {_B.CROWD_R} 码内 {c} 只" for n, (q, c) in list(crowd_rej.items())[:4])
                + f"（{'没有治疗' if crowd_lim == 1 else '有治疗'}上限 {crowd_lim}）")
        if not known and _ctx.low:
            return _B._took(_B.hunt(m, party, _B.T.pick_target(_ctx.low, _ctx.ents, m.pos)))
        known = known or spots(_ctx.glv - 2, _ctx.glv + 1, lambda q: _B.dist(q, party.anchor) < _B.ZONE_RADIUS)
        if not known:
            # P607 重做（上次只加诊断和 P457 计数，47 次命中仍 15–17 分钟/小时无目标）：world 点滤光后用 DB 刷新点再选一遍
            try:
                known = spots(_ctx.glv - 1, _ctx.glv + 2, lambda q: _B.dist(q, m.pos) < _B.GRIND_TRIP
                              or _B.dist(q, party.anchor) < _B.ZONE_RADIUS, use_db=True)
                if known:
                    _B.log_every(m.a, "p607db", 300, f"[P607] world 的点都被滤掉，改用 DB 刷新点：{'/'.join(k[0] for k in known[:4])}")
            except Exception as _ex:   # noqa: BLE001
                _B.log_every(m.a, "p607err", 600, f"[P607] DB 刷新点兜底出错：{repr(_ex)[:100]}")
        if not known:
            # P839：同级窗口 600 码内全空时，试低 2–4 级的点（Thelsamar 南的 Young Threshadon 19–20 级），不去 2500 码远点过卡点
            try:
                _near839 = lambda q: _B.dist(q, m.pos) < _B.GRIND_TRIP   # noqa: E731
                known = spots(_ctx.glv - 4, _ctx.glv - 2, _near839) or spots(_ctx.glv - 4, _ctx.glv - 2, _near839, use_db=True)
                # 09:42–09:43 Young Threshadon 点在湖里，Linyeshthree / Linyeshfive 溺水死亡；水中刷新的怪不进低级兜底（Young Threshadon 写死），
                # 冷却过的怪名 30 分钟内整种不选（原来只按 200 码聚类，换到同一片湖的另一个点就绕过了冷却）
                _cn839 = {c[3] for c in party.__dict__.get("_p839_cool", []) if c[2] > _B.time.time() and len(c) > 3}
                known = [(n, ps) for n, ps in known if n not in _cn839 and n not in _B.P839_WATER_MOBS]
                if known:
                    _B.log_every(m.a, "p839low", 300, f"[P839] 同级点 {_B.GRIND_TRIP} 码内全被滤掉，改刷低 2–4 级的怪：{'/'.join(k[0] for k in known[:4])}")
            except Exception as _ex:   # noqa: BLE001
                _B.log_every(m.a, "p839err", 600, f"[P839] 低级点兜底出错：{repr(_ex)[:100]}")
        if not known:
            # P752：600/450 圈和 DB 兜底都空时，放宽到 P752_FAR_R 码找更远的同级点（其余过滤照旧），能飞就飞过去再走近；
            # 选中后清 P214 的「全队探索」计数，不让 P214 把整队赶去路线点
            try:
                _far752 = lambda q: _B.dist(q, m.pos) < _B.P752_FAR_R   # noqa: E731
                _c752 = spots(_ctx.glv - 1, _ctx.glv + 2, _far752) or spots(_ctx.glv - 1, _ctx.glv + 2, _far752, use_db=True)
                _c752 = [(n, [q for q in ps if not _B._p752_bad_route(m, party, q, _ctx.glv)]) for n, ps in _c752]
                _c752 = [(n, ps) for n, ps in _c752 if ps]
                if _c752:
                    known = _c752
                    party._p214_hist = []
                    _B.log_every(m.a, "p752", 300, f"[P752] {_B.GRIND_TRIP} 码内没有可选点，放宽到 {_B.P752_FAR_R} 码："
                              f"{'/'.join(k[0] for k in known[:4])}（最近 {round(min(_B.dist(m.pos, p) for _n, _ps in known for p in _ps))} 码）")
            except Exception as _ex:   # noqa: BLE001
                _B.log_every(m.a, "p752err", 600, f"[P752] 远点兜底出错：{repr(_ex)[:100]}")
        known = _B._p945_filter(m, party, known)   # P945：兜底选点加距离上限 + 水域死亡点过滤；滤光后走下面 P607 的换区
        if not known:   # P607：选点全被滤掉时留一行诊断（每 60 秒），写明每种怪被哪一步拒
            # P689：在主城里每轮都没有可选点（出城由 leave_capital 处理），诊断降到 10 分钟一条
            _B.log_every(m.a, "p607diag", 600 if _B.in_capital(m) else 60, f"[P607] 无任务刷怪：没有可选点，逐种怪被拒原因 "
                      f"{dict(list(_rej607.items())[:8])}，密集点拒绝 "
                      f"{ {k: v[1] for k, v in list(crowd_rej.items())[:5]} }，10 分钟不选点 {len(_ctx.bad)} 个")
            # P664 c)：同片 400 码 60 分钟 ≥4 人次死亡且没有圈外可选点 → 全队回城 30 分钟只做城内事务；到期再试一次，再死继续留城
            try:
                if _B._p664_hold(m, party):
                    return True
            except Exception as _ex:   # noqa: BLE001
                _B.log_every(m.a, "p664err", 600, f"[P664] 留城判断出错：{repr(_ex)[:100]}")
            # P607：连续 3 分钟没有可选点，不再每轮落到「全队探索」：按落空走 region_fallback 换区（每 60 秒最多一次）
            try:
                _t0 = party.__dict__.get("_p607_nok") or _B.time.time()
                party._p607_nok = _t0
                if _B.time.time() - _t0 >= 180 and _B.time.time() - getattr(party, "_p607_rf", 0) >= 60:
                    party._p607_rf = _B.time.time()
                    _B.log(m.a, f"[P607] 连续 {round((_B.time.time() - _t0) / 60)} 分钟没有可选刷怪点，按整片落空处理，换区")
                    if _B.region_fallback(m, party, m.pos[0], m.pos[1], _ctx.glv):
                        party._p607_nok = None
                        return True
            except Exception as _ex:   # noqa: BLE001
                _B.log_every(m.a, "p607err", 600, f"[P607] 出错：{repr(_ex)[:100]}")
        else:
            party._p607_nok = None
        if known:
            # P125 重开第 2 条：18:06:30 跳过 Tunnel Rat Kobold / Forager 密集点后又选了同一片的 Tunnel Rat Vermin。
            # crowd_rej 只按同一种怪算，这里不分怪名去掉跳过的密集点 DENSE_EXCL_R 码内的点
            _dn = _B.time.time()
            _ds = [d for d in party.__dict__.get("_dense_spots", []) if _dn - d[2] < _B.DENSE_KEEP_S]
            if _ds:
                _k2 = [(n, [q for q in ps if not any(_B.dist(q, d) <= _B.DENSE_EXCL_R for d in _ds)]) for n, ps in known]
                _k2 = [(n, ps) for n, ps in _k2 if ps]
                if len(_k2) < len(known):
                    _B.log_every(m.a, "grinddense", 300, "[选点] 无任务刷怪排除密集点旁的怪："
                              + "，".join(n for n, _ in known if n not in {k for k, _ in _k2})[:200])
                known = _k2
        if known:
            name, pts = min(known, key=lambda k: min(_B.dist(m.pos, p) for p in k[1]))
            p = min(pts, key=lambda q: _B.dist(m.pos, q))
            if _B.dist(m.pos, p) > _B.GRIND_TRIP:
                # P110 第 2 条：14:37 「全队去刷 Stonesplinter Trogg（1486 码）」时法师在 1400 码外，战士一个人走过去被打死
                strag = [f.name for f in party.followers if f.st.get("pos")
                         and _B.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 100]
                try:     # P807：[等人] 已 expired 后队长继续行动，却在这里无限期「先等全队到齐」（22:07–22:19 反复等 12 分钟）。
                    # 离队长 >600 码的人已在走追队飞行 / P530 放行流程，不再拦出发；其余人和 [等人] / P468 / P642 共用 P693 累计计时，满上限不再等
                    _far807 = [f for f in party.followers if f.st.get("pos") and f.name in strag
                               and _B.dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > _B.P807_FETCH_D]
                    if _far807:
                        strag = [n for n in strag if n not in {f.name for f in _far807}]
                        _B.log_every(m.a, "p807gw1", 120, f"[P807] 出发前集合不等 >{_B.P807_FETCH_D} 码外的 {'/'.join(f.name for f in _far807)}（他们走追队飞行 / P530 放行），队长照常出发去刷 {name}")
                    if strag and _B._p693_depart_expired(m, party, "出发前集合"):
                        _B.log_every(m.a, "p807gw2", 120, f"[P807] 出发前集合已和 [等人] 共用累计满 {_B.P693_DEPART_MAX} 秒，不再等 {'/'.join(strag)}，去刷 {name}")
                        strag = []
                except Exception as _ex807:   # noqa: BLE001
                    _B.log_every(m.a, "p807gwerr", 600, f"[P807] 出发前集合等待判断出错：{repr(_ex807)[:100]}")
                if strag:
                    _B.log_every(m.a, f"grindwait:{name}", 120, f"去刷 {name} 要走 {round(_B.dist(m.pos, p))} 码，"
                              f"{'/'.join(strag)} 离队长超过 100 码，先等全队到齐再出发")
                    _B.time.sleep(2)
                    return True
                try:   # P752：远点先看能不能坐飞行点过去（maybe_fly 自带省路程判断），落地后下一轮再走近
                    if _B.maybe_fly(m, party, p):
                        _B.log_every(m.a, "p752fly", 120, f"[P752] 去刷 {name}（{round(_B.dist(m.pos, p))} 码）先飞行")
                        return True
                except Exception as _ex:   # noqa: BLE001
                    _B.log_every(m.a, "p752err", 600, f"[P752] 飞行判断出错：{repr(_ex)[:100]}")
            if _B.dist(m.pos, p) > 30:
                # P457：路线穿过 WET_NOGO 框（18:28:01 绕行路线仍穿框）就把这个点记 10 分钟不可选，下一轮换点
                try:
                    if _B._route_through_wet(m, p):
                        _ctx.bad[(round(p[0]), round(p[1]))] = _B.time.time() + 600
                        _B.log_every(m.a, f"p457:{name}", 300, f"[P457] 去刷 {name} {[round(p[0]), round(p[1])]} 的路线穿过 Lake Everstill 框（WET_NOGO），这个点 10 分钟不选")
                        # P607：3 分钟内 ≥3 次选点被挡，不再只 sleep 1 秒，按落空走 region_fallback 换区
                        _h607 = [t for t in party.__dict__.get("_p607_hist", []) if _B.time.time() - t < 180]
                        _h607.append(_B.time.time())
                        party._p607_hist = _h607
                        if len(_h607) >= 3:
                            party._p607_hist = []
                            _B.log(m.a, f"[P607] 3 分钟内 {len(_h607)} 次选点被 P457 挡，按落空处理，换区")
                            if _B.region_fallback(m, party, p[0], p[1], _ctx.glv):
                                return True
                            party.grind_center = None
                            party.explore_r = 60
                        _B.time.sleep(1)
                        return True
                except Exception as _ex:   # noqa: BLE001
                    _B.log_every(m.a, "p607err", 600, f"[P607] 出错：{repr(_ex)[:100]}")
                # P643：22:51 / 23:05 两次去刷 Dire Condor 都沿湖西岸走，14 分钟队长死 2 次；原来只有个人事务行程查 _p590_route_risk，
                # 这里选点后也查「队长 → 点」路线 150 码内 2 小时死亡点 / 高级怪，险就这个点 30 分钟不选，下一轮换点（全丢才落到原地刷 / 换区）
                try:
                    _hz643 = party._p590_route_risk(name, p)
                    if _hz643:
                        _ctx.bad[(round(p[0]), round(p[1]))] = _B.time.time() + 1800
                        _B.log_every(m.a, f"p643:{name}", 120, f"[P643] 去刷 {name} {[round(p[0]), round(p[1])]} 的路线{_hz643}，这个点 30 分钟不选，换点")
                        _B.time.sleep(1)
                        return True
                except Exception as _ex:   # noqa: BLE001
                    _B.log_every(m.a, "p643err", 600, f"[P643] 选点路线检查出错：{repr(_ex)[:100]}")
                _B.log_every(m.a, f"grind:{name}", 60, f"无任务，全队去刷 {name}（{round(_B.dist(m.pos, p))} 码，{[round(p[0]), round(p[1])]}）")
                party.grind_center = None
                _t643 = _B.time.time()
                _pos839 = m.pos
                _B._p642_walk(m, party, p)    # P642：长途分段走，队员落后 >300 码就等（原来一个 goto 走 150 秒不回头看）
                # P839：这趟没走动（绕行全否决 / goto 走不出去）累计 3 次，这个目标（200 码聚类）冷却 30 分钟；走动 ≥30 码清零
                try:
                    m.status()
                    _k839 = (name, round(p[0] / 200), round(p[1] / 200))
                    _f839 = party.__dict__.setdefault("_p839_fail", {})
                    if _B.dist(_pos839, m.pos) < 30:
                        # 11:05–11:23 队长卡在 (-4718,-2432,z430) 山坡，每个目标 3 次失败后换下一个，8 个目标轮着试，18 分钟 0 战斗：
                        # 同一位置（60 码内）10 分钟内累计 ≥6 次没走动（不分目标），调 unstuck 脱离卡点，每 2 分钟最多一次
                        _h839 = [h for h in party.__dict__.get("_p839_pos", []) if _B.time.time() - h[2] < 600
                                 and _B.dist(h[:2], m.pos) < 60] + [(m.pos[0], m.pos[1], _B.time.time())]
                        party._p839_pos = _h839[-20:]
                        if len(_h839) >= 6 and _B.time.time() - getattr(party, "_p839_us", 0) > 120:
                            party._p839_us = _B.time.time()
                            party._p839_pos = []
                            _r839 = m.a.call("unstuck")
                            _B.log(m.a, f"[P839] 同一位置 {[round(m.pos[0]), round(m.pos[1])]} 10 分钟内 {len(_h839)} 次没走动（换了多个目标），调 unstuck：{str(_r839)[:100]}")
                        _f839[_k839] = _f839.get(_k839, 0) + 1
                        if _f839[_k839] >= 3:
                            _f839[_k839] = 0
                            party._p839_cool = [c for c in party.__dict__.get("_p839_cool", []) if c[2] > _B.time.time()] \
                                + [(p[0], p[1], _B.time.time() + 1800, name)]
                            party.grind_center = None
                            _B.log(m.a, f"[P839] 目标 {name} {[round(p[0]), round(p[1])]} 连续失败 3 次，冷却 30 分钟，换别的刷怪点")
                    else:
                        _f839[_k839] = 0
                except Exception as _ex:   # noqa: BLE001
                    _B.log_every(m.a, "p839err2", 600, f"[P839] 失败计数出错：{repr(_ex)[:100]}")
                # P643：P556 / P510 拒绝一段（记 party._trip_abort）后原来没换目标，40 秒后继续走到岸边；这里把该点 30 分钟不选
                try:
                    _ab643 = getattr(party, "_trip_abort", None)
                    if _ab643 and _ab643[0] >= _t643:
                        _ctx.bad[(round(p[0]), round(p[1]))] = _B.time.time() + 1800
                        party.grind_center = None
                        _B.log_every(m.a, f"p643ab:{name}", 60, f"[P643] 去刷 {name} 的路上被拒绝一段（{_ab643[1]}），这个点 30 分钟不选，换目标")
                except Exception as _ex:   # noqa: BLE001
                    _B.log_every(m.a, "p643err2", 600, f"[P643] 拒绝后换目标出错：{repr(_ex)[:100]}")
                return True
            # P86：60 码外有同级怪（被 PULL_MAX 过滤掉）就走近，不算这个点落空
            if _B._approach_far(m, party, _ctx.raw_ents, _ctx.ents,
                             lambda e: _ctx.glv - 1 <= (e.get("level") or 0) <= min(_ctx.glv + 2, _ctx.glv + getattr(
                                 _B.RC.book(party), "MOB_LEVEL_ABOVE", 2)), name):
                return True
            # P86 重开第 1 条：01:22:58 / 01:23:18 诊断里「符合的怪 1 只（37 码）、过滤后 2」还判没有怪——
            # 有需求任务时 good 只有一半概率被打（上面的 random），这里到了刷怪点就一定打，不判落空
            if _ctx.good:
                _B.log(m.a, f"{name} 刷怪点附近有 {len(_ctx.good)} 只同级怪，直接打")
                return _B._took(_B.hunt(m, party, _B.T.pick_target(_ctx.good, _ctx.ents, m.pos)))
            # P21：到了已知刷怪点，60 码内却没有合适的怪：这个点 10 分钟不来，在它附近探索
            _ctx.bad[(round(p[0]), round(p[1]))] = _B.time.time() + 600
            party.grind_center = (p[0], p[1], p[2] if len(p) > 2 and p[2] is not None else m.pos[2])
            _B.log(m.a, f"{name} 刷怪点 {[round(v) for v in p[:2]]} 没有怪，10 分钟内换别的点，先在附近找")
            # P24：同一片 100 码内 10 分钟里落空 2 个点 → 整片 10 分钟不来（这些点共享同一批怪），
            # 下一个点从 150 码外选，也不在这片探索
            now = _B.time.time()
            miss = [q for q in party.__dict__.get("_spot_miss", []) if now - q[2] < 600]
            miss.append((p[0], p[1], now))
            party._spot_miss = miss
            near_miss = [q for q in miss if _B.dist(q, p) < 100]
            if len(near_miss) >= 2:
                cx = sum(q[0] for q in near_miss) / len(near_miss)
                cy = sum(q[1] for q in near_miss) / len(near_miss)
                party._bad_areas = areas + [(cx, cy, now + 600)]
                party._spot_miss = [q for q in miss if _B.dist(q, (cx, cy)) >= 100]
                party.grind_center = None
                party.explore_r = 60
                _B.log(m.a, f"附近 {len(near_miss)} 个刷怪点都没怪，整片区域 ({round(cx)}, {round(cy)}) "
                         f"10 分钟内不来，去 {_B.AREA_AVOID} 码外的同级点")
                _B.region_fallback(m, party, cx, cy, _ctx.glv)
                return True
    elif _ctx.low and _B.random.random() < 0.5:
        return _B._took(_B.hunt(m, party, _B.T.pick_target(_ctx.low, _ctx.ents, m.pos)))
    ra = party.route_area
    if ra and ra.get("x") is not None:
        # P499：搜索中心落在 WET_NOGO 湖框、focus 任务目标在湖底、或 80 码内 ≥2 个近期死亡点：清 route_area，改走下面的刷怪兜底
        _p499 = None
        try:
            if _B.T.in_wet_water(m.map, (ra["x"], ra["y"], ra["z"]) if ra.get("z") is not None else (ra["x"], ra["y"])):   # P579
                _p499 = "目标区在湖框内"
            elif _ctx.qid and _B._quest_underwater(m, _ctx.qid):
                _p499 = "任务目标在湖底"
            else:
                _h499 = sum(1 for d in _B._danger0.death_spots(m.map) if _B.dist(d, (ra["x"], ra["y"])) <= 80)
                if _h499 >= 2:
                    _p499 = f"目标区 80 码内有 {_h499} 个近期死亡点"
        except Exception:   # noqa: BLE001
            _p499 = None
        if _p499:
            party.route_area = None
            ra = None
            _B.log_every(m.a, "p499", 600, f"[P499] 不在目标区域内搜索：{_p499}，改刷同级怪")
    if ra and ra.get("x") is not None:
        x, y, z = _B.explore_point((ra["x"], ra["y"], ra.get("z") or m.pos[2]), ra.get("radius") or 60)
        _B.log(m.a, f"在目标区域内搜索 ({round(x)}, {round(y)})")
        _B.goto(m.a, x, y, z, tol=8, timeout=60)
        return True
    gc = getattr(party, "grind_center", None)               # P21：刷怪点落空时在那附近探索
    if gc and party.explore_r >= 120:
        # P24：探索半径到上限还没找到怪：这片放弃 10 分钟，换回 anchor 附近探索
        party._bad_areas = party.__dict__.get("_bad_areas", []) + [(gc[0], gc[1], _B.time.time() + 600)]
        party.grind_center = gc = None
        party.explore_r = 60
        _B.log(m.a, "原刷怪区域探索到 120 码仍没有怪，这片 10 分钟内不再来，回 anchor 附近探索")
    if _B.in_capital(m) and _B.leave_capital(m, party, _ctx.glv):      # P61：主城里没有怪，不在城里探索
        return True
    _B._stuck_area(party)
    try:                                                    # P668：留城计时中 / 满足留城条件时，兜底探索也不出门（原来只有「没有可选点」分支查）
        if _B._p664_hold(m, party):
            return True
    except Exception as _ex:   # noqa: BLE001
        _B.log_every(m.a, "p664err", 600, f"[P664] 留城判断出错：{repr(_ex)[:100]}")
    areas = [a for a in party.__dict__.get("_bad_areas", []) if a[2] > _B.time.time()]
    _ok = False
    _wet = 0
    _dead = 0                                               # P645
    for _try in range(6):                                   # P61 第 2 条：避开卡过的地方
        x, y, z = _B.explore_point(gc if gc and _B.dist(gc, m.pos) < _B.GRIND_TRIP else party.anchor, party.explore_r)
        if _B._gave_up((x, y)):      # P750：30 码内 15 分钟已 ≥3 次 path unreachable 的点不选（goto 必然放弃，原来每秒换相邻点再选）
            _B.log_every(m.a, "p750", 120, f"[P750] 探索点 ({round(x)}, {round(y)}) 30 码内 15 分钟 ≥{_B._lib.UNREACH_N} 次 path unreachable，重选")
            continue
        if not _B._through_stuck(m.pos, (x, y)) and not any(_B.dist((x, y), (a[0], a[1])) < _B._area_r(a) for a in areas):
            _ok = True
            # 用户 2026-11-25 17:24：「全队探索」选的 (-9352,-2592) → (-9257,-2442) 都在 Redridge 湖框里，
            # 全队下水被 Murloc 围死 5 人次。探索点（以及每次只走 60 码的中间点）落在湖框里就重选
            _hx, _hy = x, y
            if _B.dist(m.pos, (x, y)) > 60:
                _f = 60 / _B.dist(m.pos, (x, y))
                _hx, _hy = m.pos[0] + (x - m.pos[0]) * _f, m.pos[1] + (y - m.pos[1]) * _f
            if _B.T.in_wet_nogo(m.map, (x, y)) or _B.T.in_wet_nogo(m.map, (_hx, _hy)):
                _ok = False
                _wet += 1
                continue
            if not _B._explore_dry_ok(m, (x, y, z)):           # P387：探索点在水里（走不到）就重选
                _ok = False
                _wet += 1
                continue
            # P645：探索点在死亡聚集圈（与 P625 同一判断：200 码内 120 分钟 ≥2 人次或 6 小时 ≥3 人次）内就重选；
            # 原来只有 spots() 查，「全队探索」兜底把 P625/P638 拦掉的 (-8950,-2250) 圈又走回去
            try:
                _kw841 = dict(distinct=True, skip_water=True)    # P841：与 P625 同一判断，按人去重、不计水中死亡
                if (_B._min_lvl(party) or _ctx.glv) < 24 and (_B._recent_deaths_near(x, y, 7200, 200, **_kw841) >= 2
                                                      or _B._recent_deaths_near(x, y, 21600, 200, **_kw841) >= 3
                                                      or _B._recent_deaths_near(x, y, 172800, 200, **_kw841) >= 5     # P696：48 小时长窗口
                                                      or _B._recent_deaths_near(x, y, 172800, 120, **_kw841) >= 3):
                    _ok = False
                    _dead += 1
                    _B.log_every(m.a, "p645", 300, f"[P645] 探索点 ({round(x)}, {round(y)}) 在死亡聚集圈内（200 码 120 分钟 ≥2 人次），重选")
                    continue
            except Exception as _ex:   # noqa: BLE001
                _B.log_every(m.a, "p645err", 600, f"[P645] 探索点死亡圈判断出错：{repr(_ex)[:100]}")
            # P648：探索点（或 60 码中间点）落在静态 CAMP_ZONES / P649 动态圈内也重选（原来只查死亡聚集，
            # 队伍在 Blackrock 营圈里「全队探索」20 分钟、14 次 12 次在圈内）
            try:
                if _B._in_camp_zone(m.map, (x, y, z)) or _B._in_camp_zone(m.map, (_hx, _hy)):
                    _ok = False
                    _dead += 1
                    _B.log_every(m.a, "p648", 300, f"[P648] 探索点 ({round(x)}, {round(y)}) 在营地危险圈内，重选")
                    continue
            except Exception as _ex:   # noqa: BLE001
                _B.log_every(m.a, "p648err", 600, f"[P648] 探索点营地圈判断出错：{repr(_ex)[:100]}")
            break
    if not _ok and not _dead:                               # P645：6 次都被卡点/坏区拒掉时上面的圈检查被跳过，最后一个点仍要查，落圈内就按 _dead 处理（不 goto）
        try:
            if (_B._in_camp_zone(m.map, (x, y, z))
                    or ((_B._min_lvl(party) or _ctx.glv) < 24 and (_B._recent_deaths_near(x, y, 7200, 200, distinct=True, skip_water=True) >= 2    # P841
                                                           or _B._recent_deaths_near(x, y, 21600, 200, distinct=True, skip_water=True) >= 3))):
                _dead += 1
                _B.log_every(m.a, "p645b", 300, f"[P645] 6 次选点都被卡点/坏区拒，最后一个点 ({round(x)}, {round(y)}) 在营地/死亡圈内，不探索")
        except Exception as _ex:   # noqa: BLE001
            _B.log_every(m.a, "p645err", 600, f"[P645] 兜底点圈判断出错：{repr(_ex)[:100]}")
    if not _ok and _wet >= 3 and _B._explore_dry_fallback(m):   # P387：6 次选点里 ≥3 次落水
        return True
    if not _ok and _B._stuck_escape(m, party, _ctx.glv):            # P95 第 2 条
        return True
    if not _ok and _dead:                                   # P645：6 次选点最后一个仍落死亡圈：不探索，走回旱地点或原地不动
        try:                                                # P664 a)：兜底探索点全在圈内：改回城内待命（不再原地站在圈边）
            _h = party.home
            _B.log_every(m.a, "p664a", 300, f"[P664] 兜底探索点在 CAMP/冻结/死亡圈内（{_dead} 次），改留城")
            if _dead >= 3 and _B.time.time() >= getattr(party, "_p664_until", 0):    # P668 b)：6 次里 ≥3 次落圈内，启动留城计时（原来每轮重选，不留城）
                party._p664_until = _B.time.time() + 1800
                _B.log(m.a, f"[P668] 探索 6 次有 {_dead} 次落在圈内、{_wet} 次落水，没有圈外可探索的点，全队留城 30 分钟")
            if _h and _B.dist(m.pos, _h) > 60:
                # P996：起点已在营地 / 冻结圈内（11:27 起点在 Cursed 营 82 码内，整段路线被 nav 交给 P402 绕进营中心）：先走到圈外最近点再整段赶路
                _xp = _B._p996_exit_point(m.map, m.pos)
                if _xp:
                    _B.log_every(m.a, "p996exit", 60, f"[P996] 留城起点在营地/冻结圈内，先走到圈外 ({round(_xp[0])},{round(_xp[1])}) 再赶路")
                    _B.goto(m.a, _xp[0], _xp[1], m.pos[2], tol=20, timeout=60)
                    return True
                _B.goto(m.a, _h[0], _h[1], _h[2] if len(_h) > 2 else m.pos[2], tol=30, timeout=120)
                return True
        except Exception as _ex:   # noqa: BLE001
            _B.log_every(m.a, "p664err2", 600, f"[P664] 留城出错：{repr(_ex)[:100]}")
        if not _B._explore_dry_fallback(m):
            _B.log_every(m.a, "p645stay", 300, f"[P645] 6 次探索选点有 {_dead} 次落死亡圈，这次不探索")
        return True
    if not _ok and _wet:
        _B.log_every(m.a, "explore_wet", 300, "[探索] 6 次选点都落在 Redridge 湖框里，这次不探索（不下水）")
        return True
    # P214：19:47–20:04 focus 为空 + 补落后任务够不着时「全队探索」17 次，队伍在 Elwynn 刷 5 级灰怪，经验 0 持续约 3 小时，
    # 路线（Westfall 步骤）一直没有带队伍出发。10 分钟内「全队探索」≥5 次、路线当前步骤（或往后 12 步内第一个有位置的步骤）
    # 离队伍 >800 码：直接赶过去（能炉石 / 飞行就用），把 anchor 挪到那里
    try:
        _eh = [t for t in party.__dict__.get("_p214_hist", []) if _B.time.time() - t < 600]
        _eh.append(_B.time.time())
        party._p214_hist = _eh
        if len(_eh) >= 5 and _B.time.time() - getattr(party, "_p214_t", 0) > 900:
            _ri, _rs = _B.R.current(party)
            _rp = None
            if _rs is not None:
                _ss = _B.R.steps(party)
                for _j in range(_ri, min(_ri + 12, len(_ss))):
                    _rp = _B.R.at(_ss[_j])
                    if _rp is not None:
                        break
            if _rp is not None and _B.dist(m.pos, _rp) > 800:
                party._p214_t = _B.time.time()
                party._p214_hist = []
                _B.log(m.a, f"[P214] 10 分钟「全队探索」{len(_eh)} 次没有进展，路线位置 {[round(_rp[0]), round(_rp[1])]} "
                         f"离队伍 {round(_B.dist(m.pos, _rp))} 码，整队赶过去")
                party.anchor = (_rp[0], _rp[1], _rp[2] or m.pos[2])
                party.explore_r = 60
                party.grind_center = None
                if not _B.maybe_hearth(m, party, _rp):
                    # P748：目的地在地铁另一侧（Menethil 在 IF 侧）而地铁放行不了（或冷却中），陆路要穿 Burning Steppes / Searing Gorge
                    # （59 级区），不发长途陆路赶路，回本地刷怪
                    import tram as _tram
                    _sa, _sb = _tram.side(m.pos), _tram.side(_rp)
                    if _sa and _sb and _sa != _sb and (not _tram.allowed(party, m.pos, _rp)
                                                       or _B.time.time() < getattr(party, "_tram_park", 0)):
                        _B.log(m.a, f"[P748] [P214] 过不去，不赶：目的地在{_sb}侧、队伍在{_sa}侧，地铁不可用，陆路要穿高等级区")
                        return True
                    _B.goto(m.a, _rp[0], _rp[1], _rp[2] or m.pos[2], tol=15, timeout=300)
                return True
    except Exception as ex:   # noqa: BLE001
        _B.log_every(m.a, "p214err", 600, f"[P214] 判断出错：{repr(ex)[:100]}")
    party.explore_r = min(party.explore_r + 15, 120)        # 探索半径最大 120 码
    hop = _B.dist(m.pos, (x, y))
    if hop > 60:                                            # 每次只走一小段，等队员跟上
        f = 60 / hop
        x, y = m.pos[0] + (x - m.pos[0]) * f, m.pos[1] + (y - m.pos[1]) * f
    try:                                                    # P668 c)：最终要 goto 的点（含缩短后的中间点）再过一次营地 / 冻结圈
        if _B._in_camp_zone(m.map, (x, y, z)):
            _B.log_every(m.a, "p668c", 300, f"[P668] 全队探索的最终目标点 ({round(x)}, {round(y)}) 在营地/冻结圈内，不 goto，回据点待命")
            _h = party.home
            if _h and _B.dist(m.pos, _h) > 60:
                _xp = _B._p996_exit_point(m.map, m.pos)     # P996：同上，起点在圈内先出圈
                if _xp:
                    _B.log_every(m.a, "p996exit", 60, f"[P996] 回据点起点在营地/冻结圈内，先走到圈外 ({round(_xp[0])},{round(_xp[1])}) 再赶路")
                    _B.goto(m.a, _xp[0], _xp[1], m.pos[2], tol=20, timeout=60)
                else:
                    _B.goto(m.a, _h[0], _h[1], _h[2] if len(_h) > 2 else m.pos[2], tol=30, timeout=120)
            else:
                _B.time.sleep(2)
            return True
    except Exception as _ex:   # noqa: BLE001
        _B.log_every(m.a, "p668err", 600, f"[P668] 最终点圈判断出错：{repr(_ex)[:100]}")
    _B.log(m.a, f"全队探索 ({round(x)}, {round(y)}) 半径 {party.explore_r}")
    _B.goto(m.a, x, y, z, tol=8, timeout=60)
    return False

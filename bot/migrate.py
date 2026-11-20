"""小队 B 转场到西部荒野和小队 A 汇合（用户 2026-11-20）。

规则：B 全员 ≥ 12 级以后——
  1. clear：清理手上在铁炉堡一侧（丹莫罗 / 洛克莫丹）能做的任务，包括只差探索的（这时不受 1200 码探索上限限制）；
     这段时间不接新任务、不按 B 的路线走。手上没有能做的了、或 45 分钟没有任何任务进度、或满 3 小时，进下一段。
  2. travel：坐矿道地铁去暴风城（tram.maybe_tram 在 maybe_hearth 里），在暴风城一侧路过城镇时顺手学技能、卖垃圾、
     修装备、烹饪（at_npc 本来就会顺手修理 / 烹饪 / 收邮件；这里再强制一次清包和修理），然后走到西部荒野哨兵岭。
  3. merge：到哨兵岭 200 码内，B 先走 A 的路线（从等级合适的步骤开始），据点 / 炉石改到哨兵岭（bind_inn 会绑）；
     A 队长在 900 码内就走过去，60 码内解散 B、并入 A 组 5 人队（P107，用户 2026-11-20），编成写进 bot/roster.json。
状态写在 bot/migrate_B.json（跨重启保留）。
"""
import json
import os
import time

from lib import dist, log

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "migrate_B.json")
PARTY = "B"
MIN_LEVEL = 12
DEST = (-10653.3, 1166.4, 34.9)          # 哨兵岭 Innkeeper Heather（A 的炉石点）
DEST_NAME = "西部荒野哨兵岭"
CLEAR_MAX = 3 * 3600
STALL = 45 * 60
ARRIVE = 200


def _load():
    try:
        return json.load(open(STATE))
    except (OSError, ValueError):
        return {}


def _save(s):
    with open(STATE + ".tmp", "w") as f:
        json.dump(s, f, ensure_ascii=False)
    os.replace(STATE + ".tmp", STATE)


def _side_if(p):
    import tram
    return tram.side(p) == "IF"


def _doable(party):
    """手上在铁炉堡一侧、等级不太高、还没完成的任务（含只差探索的）。返回 [(qid, title)]。"""
    import brain as B
    import quests as Q
    import route as R
    giveup = R.giveup_quests(party)          # P128：战略放弃的任务不留下来清
    out = {}
    for x in party.members:
        for q in Q.quest_log(x):
            if q.get("status") == "complete":
                continue                      # 已完成的由 group_turn_in 交（交付人在暴风城的路上再交）
            if q["id"] in giveup:
                continue
            if B.quest_too_hard(party, q["id"]):
                continue
            g = Q.guide().get(q["id"]) or {}
            pts = [(s.get("x"), s.get("y")) for o in g.get("objectives") or [] for s in (o.get("sources") or [])
                   if s.get("x") is not None]
            for o in g.get("objectives") or []:      # 目标怪 / 掉落怪的数据库刷新点
                for n in [o.get("target")] + [s.get("name") for s in (o.get("sources") or []) if s.get("kind") == "kill_loot"]:
                    if n:
                        pts += [tuple(p[:2]) for p in B.db_spawns(0, n)[:20]]
            trig = B._TRIGGERS.get(str(q["id"])) or []
            pts += [(t["x"], t["y"]) for t in trig if t.get("map") == 0]
            if not pts or not any(_side_if(p) for p in pts):
                continue                      # 目标不在这一侧（矿道地铁里的、查不到位置的），不留下来做
            out[q["id"]] = q.get("title")
    return sorted(out.items())


def _progress(party, ids=None):
    """任务目标进度总和；ids 给了就只数这些任务（P128：clear 阶段只数 _doable 的，别的任务涨物品不重置 STALL）。"""
    import quests as Q
    return sum((o.get("have") or 0) for x in party.members for q in Q.quest_log(x)
               if ids is None or q["id"] in ids
               for o in q.get("objectives_progress") or [])


def tick(m, party):
    """队长每轮早早调用。返回 True 表示这一轮已处理（调用方直接 return）。"""
    if party.name != PARTY:
        return False
    s = _load()
    party._tram_ok = False
    if s.get("phase") == "merge":
        if s.get("route_key"):
            party.route_key = s["route_key"]
        party._mig_flags = None
        return _merge_tick(m, party, s)
    if s.get("phase") == "done":
        if s.get("route_key"):
            party.route_key = s["route_key"]
        party._mig_flags = None
        return False
    if s.get("phase") is None:
        if min(x.level for x in party.members) < MIN_LEVEL or not _tram_ready():
            return _stay_home(m, party)
        s = {"phase": "clear", "t": time.time(), "prog": _progress(party), "prog_t": time.time()}
        _save(s)
        log(m.a, f"[转场] 全队 {MIN_LEVEL} 级：先清理手上的任务（含探索），然后坐地铁去暴风城，到{DEST_NAME}和 A 汇合")
    now = time.time()
    if s["phase"] == "clear":
        party._mig_flags = {"no_accept", "no_route", "explore_any"}
        left = _doable(party)
        p = _progress(party, {q for q, _ in left})
        if p != s.get("prog"):
            s["prog"], s["prog_t"] = p, now
            _save(s)
        why = None
        if not left:
            why = "手上能做的任务都清完了"
        elif now - s["prog_t"] > STALL:
            why = f"{STALL // 60} 分钟没有任务进度（剩 {[t for _, t in left]}）"
        elif now - s["t"] > CLEAR_MAX:
            why = f"清任务满 {CLEAR_MAX // 3600} 小时（剩 {[t for _, t in left]}）"
        if not why:
            from brain import log_every
            log_every(m.a, "mig_clear", 900, f"[转场] 清理任务中，还剩：{[t for _, t in left]}")
            return False                      # 照常做任务（pick_focus / group_explore）
        log(m.a, f"[转场] {why}，出发去{DEST_NAME}")
        s.update(phase="travel", t_travel=now, errands=False)
        _save(s)
    if s["phase"] == "travel":
        party._mig_flags = {"no_accept", "no_route"}
        party._tram_ok = True                 # 只有转场时才坐地铁（tram.allowed）
        if any(x.st.get("combat") for x in party.members):
            return False                      # 先打完
        # 用户 2026-11-20：进了西部荒野就算到了，自己从西部荒野的任务做起（不必先走到哨兵岭、也不急着合队）
        if dist(m.pos, DEST) <= ARRIVE or m.st.get("zone") == "Westfall":
            _bind_sw(m, party, s)             # 只设炉石禁用；进了西部荒野后在 merge 阶段专门去绑
            return _arrive(m, party, s)
        import brain as B
        if _side_if(m.pos):
            if B.maybe_hearth(m, party, DEST):
                return True                   # 坐地铁去暴风城一侧
            # 地铁暂时坐不了（30 分钟冷却）：不翻山步行，先在这边照常刷怪 / 做任务，过会儿再试
            B.log_every(m.a, "mig_wait", 600, "[转场] 地铁暂时坐不了，先在这边活动，稍后再坐")
            return False
        if _bind_sw(m, party, s):             # 用户 2026-11-20：炉石和 A 绑在同一处（路上只设禁用，到附近才绑）
            return True
        if not s.get("errands"):
            # 到了暴风城一侧：顺手清包、修装备（at_npc 里会顺手烹饪、收邮件；缺技能时训练逻辑会去训练师）
            s["errands"] = True
            _save(s)
            party.force_sell = True
            party.cleanup = True
            for x in party.members:
                x._repair_now = True
                x._train_try = 0
            log(m.a, "[转场] 到暴风城一侧：顺路学技能、卖垃圾、修装备、烹饪")
            return False                      # 让本轮的清包 / 修理 / 训练逻辑跑
        party.anchor = DEST
        party.explore_r = 60
        if _route_fp(m, party):               # 用户 2026-11-20：去汇合的路上把顺路的飞行点都开了
            return True
        B.log_every(m.a, "mig_walk", 300, f"[转场] 前往{DEST_NAME}（{round(dist(m.pos, DEST))} 码）")
        if B.maybe_hearth(m, party, DEST):   # 开了暴风城飞行点就飞
            return True
        B.hop_toward(m, DEST, hop=150)
        return True
    return False


# ---------------- 用户 2026-11-20：去汇合的路上点亮飞行点 ----------------
FP_DETOUR = 2200         # 去这个飞行管理员比直接去目的地多走不超过这么多码，就算顺路（暴风城 Dungar Longdrink 必开：
                         # 没有它，从哨兵岭飞不回暴风城；湖畔镇 / 夜色镇绕 3000 码以上不算）
FP_TRIES = 3             # 同一个飞行管理员最多试这么多次（开不了就跳过，别卡住转场）


def _route_fp(m, party):
    """暴风城一侧、顺路（绕路 ≤ FP_DETOUR 码）、还有人没开过的飞行管理员：先过去开点（brain.discover_flight_points），
    离得远就全队往那边走。返回 True 表示这一轮已处理。"""
    import brain as B
    import tram
    tries = party.__dict__.setdefault("_mig_fp_tries", {})
    cands = []
    for f in B._FMS:
        if f.get("map") != m.map or tram.side((f["x"], f["y"])) != "SW" or tries.get(f["npc"], 0) >= FP_TRIES:
            continue
        if all(f["npc"] in party.fp_known.get(x.name, set()) for x in party.members):
            continue
        fp = (f["x"], f["y"], f["z"])
        detour = dist(m.pos, fp) + dist(fp, DEST) - dist(m.pos, DEST)
        if detour <= FP_DETOUR:
            cands.append((detour, f, fp))
    if not cands:
        return False
    _, f, fp = min(cands, key=lambda c: dist(m.pos, c[2]))     # 由近到远逐个开：先开远的会让近的变成「不顺路」
    d = dist(m.pos, fp)
    if d > B.FP_GUIDE_R - 40:
        B.log_every(m.a, f"mig_fp:{f['npc']}", 300, f"[转场] 顺路先去开飞行点 {f['npc']}（{round(d)} 码）")
        B.hop_toward(m, fp, hop=150)
        return True
    tries[f["npc"]] = tries.get(f["npc"], 0) + 1
    party.__dict__.setdefault("_fp_try", {}).pop(f["npc"], None)    # 绕开 discover 的 30 分钟冷却，这次一定试
    if B.discover_flight_points(m, party, m.look(limit=60)):
        party.save()
        return True
    log(m.a, f"[转场] {f['npc']} 这次没开成（第 {tries[f['npc']]}/{FP_TRIES} 次）")
    return False


# ---------------- 等转场期间留在 Loch Modan（用户 2026-11-20 15:00） ----------------
STAY_ZONE = "Loch Modan"
STAY_CD = 1800           # 被别的目标拉出去以后，最多 30 分钟拉回来一次（避免和路线来回拉扯）


def _tram_ready():
    """地铁能坐才开始转场（服务器新版本上线前 TRAM_ENABLED=False）：没地铁时 clear 阶段清完任务也走不了。"""
    try:
        import tram
        return bool(tram.TRAM_ENABLED)
    except Exception:   # noqa: BLE001
        return False


def _stay_home(m, party):
    """B 12 级前、或地铁还不能坐时：留在 Loch Modan（炉石点 Thelsamar）刷 11–13 级怪。
    13:00–15:00 B 被 P102 拉去铁炉堡后一直留在 Dun Morogh 打 7–10 级怪、做 6–7 级任务，经验从 2100/时掉到 200/时。
    不在 Loch Modan、没人在战斗时：炉石回 Thelsamar（炉石冷却就走回去），刷怪锚点改到 Thelsamar。"""
    import brain as B
    if m.st.get("zone") in (STAY_ZONE, None) or not party.home:
        party._stay_walk = False
        return False
    if any(x.st.get("combat") for x in party.members):
        return False
    if any((x.st.get("life") or {}).get("state") not in (None, "alive") for x in party.members):
        return False                          # 有人在跑尸
    now = time.time()
    home = tuple(party.home[:3])
    if now - party.__dict__.get("_stay_t", 0) < STAY_CD and not getattr(party, "_stay_walk", False):
        return False
    if not getattr(party, "_stay_walk", False):
        party._stay_t = now
        log(m.a, f"[留守] 等转场期间留在 {STAY_ZONE}：现在在 {m.st.get('zone')}，"
                 f"回炉石点 {party.home_name}（{round(dist(m.pos, home))} 码）刷 11–13 级怪")
    party.anchor = home
    party.grind_center = None
    party.explore_r = 60
    party.focus = None
    if B.maybe_hearth(m, party, home):
        party._stay_walk = False
        return True
    if dist(m.pos, home) <= 200:
        party._stay_walk = False
        return False
    party._stay_walk = True                   # 炉石冷却：走回去（Dun Morogh → Loch Modan 有山口隧道）
    B.log_every(m.a, "stay_walk", 300, f"[留守] 炉石冷却中，走回 {party.home_name}（{round(dist(m.pos, home))} 码）")
    B.hop_toward(m, home, hop=150)
    return True


# ---------------- 用户 2026-11-20：B 的炉石要和 A 绑在同一个地方；绑好之前不用炉石 ----------------
SW_INN = ("Innkeeper Allison", (-8867.8, 673.7, 98.0))      # A 的炉石点读不到时的备选：暴风城旧城区旅店
SW_BIND_TRIES = 3


def _a_home():
    """A 队现在的炉石点（bot/party_A.json）。"""
    try:
        d = json.load(open(os.path.join(os.path.dirname(STATE), "party_A.json")))
        if d.get("home") and d.get("home_name"):
            return d["home_name"], tuple(d["home"][:3])
    except (OSError, ValueError):
        pass
    return SW_INN


def _bind_sw(m, party, s, go=False):
    """下了地铁、人在暴风城一侧：炉石没和 A 绑在同一处（A 现在是哨兵岭 Innkeeper Heather）就去那里绑。
    绑好之前 party._hearth_block 禁止任何炉石（21:53 那次「炉石回据点」把 B 从暴风城送回了洛克莫丹）。
    返回 True 表示这一轮已处理。"""
    import brain as B
    name, pos = _a_home()
    same = party.home and party.home_name == name and dist(party.home, pos) < 50
    if s.get("sw_bound") or same:
        party._hearth_block = None
        return False
    party._hearth_block = f"炉石还绑在 {party.home_name}，和 A 队（{name}）不一样，转场中不用"
    tries = s.get("sw_bind_tries", 0)
    d = dist(m.pos, pos)
    if d > 250 and not (go and m.st.get("zone") == "Westfall"):
        return False                          # 还在路上：照常往西部荒野走（不为绑炉石掉头），进了西部荒野再去绑
    if tries >= SW_BIND_TRIES:
        return False
    s["sw_bind_tries"] = tries + 1
    _save(s)
    log(m.a, f"[转场] 去 A 队的炉石点 {name} 绑定炉石（{round(d)} 码；现在绑在 {party.home_name}）")
    res = party.at_npc(name, pos, lambda mem, ent: mem.a.call("set_home", target=ent["id"]) if ent else None)
    ok = any(isinstance(v, dict) and not v.get("error") for v in res.values())
    log(m.a, f"[转场] 绑定结果：{ {k: str(v)[:40] for k, v in res.items()} }")
    if ok:
        party.home, party.home_name = list(pos), name
        party.save()
        s["sw_bound"] = True
        _save(s)
        party._hearth_block = None
    return True


def _arrive(m, party, s):
    import route as R
    a = R._routes.get("A") or {}
    steps = a.get("steps", [])
    lvl = min(x.level for x in party.members)
    start = next((i for i, st in enumerate(steps) if st.get("action") == "accept" and (st.get("level") or 0) >= lvl - 2), 0)
    party.route_key = "A"
    party.route_i = start
    party.route_skip, party.route_done, party.route_tries = set(), set(), {}
    party.anchor = DEST
    party.explore_r = 60
    party._mig_flags = None
    party.save()
    s.update(phase="merge", t_done=time.time(), route_key="A", route_start=start)
    _save(s)
    log(m.a, f"[转场] 已到{DEST_NAME}，和 A 在同一区域；先走 A 的路线（第 {start} 步起），找到 A 队长就解散 B、并入 A")
    return False


# ---------------- P107：解散 B、并入 A（用户 2026-11-20 14:05） ----------------
MERGE_NEAR = 60          # B 队长离 A 队长这么近（看得见、能邀请）才合队
MERGE_SEEK = 900         # A 队长在这个距离内就主动走过去找


def _party_a():
    """run.py 的 parties 列表里正在运行的 A（brain 热更新会清空它自己的登记表，所以从 __main__ 取）。"""
    import sys
    for p in getattr(sys.modules.get("__main__"), "parties", None) or []:
        if p.name == "A" and not p.stop:
            return p
    return None


def _merge_tick(m, party, s):
    if _bind_sw(m, party, s, go=True):        # 用户 2026-11-20：进了西部荒野先去 A 的炉石点绑定，再做任务 / 合队
        return True
    A = _party_a()
    if A is None:
        import brain as B
        B.log_every(m.a, "mig_noA", 900, "[合队] 这个进程里没有在跑的小队 A，暂时不合队，B 先走 A 的路线")
        return False
    L = A.leader
    if L.map != m.map or not L.pos:
        return False
    d = dist(m.pos, L.pos)
    # 用户 2026-11-20：不急着合队，B 自己做西部荒野的任务；不再主动去找 A（原来 900 码内会走过去），
    # 只有两队做任务时自然碰上（60 码内）才合队
    if d > MERGE_NEAR:
        return False
    if any(x.st.get("combat") for x in party.members + A.members):
        return False
    merge(A, party)
    s.update(phase="done", t_merged=time.time())
    _save(s)
    return True


def merge(A, Bp):
    """把 B 的人并进 A：停掉 B 的线程，成员挂到 A 下面重新起线程；游戏里的组队由 A 的 ensure_leader 重组
    （它看到队员名单不全，会让大家退队、A 队长逐个邀请）。编成写进 roster.json，重启后保持。"""
    import threading
    import brain as B
    import roster
    names = [x.name for x in Bp.members]
    Bp.stop = True                        # B 的线程这一轮结束后退出（m.lock 保证不会和新线程同时跑）
    for x in Bp.members:
        try:
            x.a.call("leave_party")
        except Exception:   # noqa: BLE001
            pass
        x._following = False
    A.members.extend(Bp.members)
    A.followers = A.members[1:]
    A._lead_check = 0                     # 下一轮马上重组游戏里的队伍
    A._regroup_n = getattr(A, "_regroup_n", 0) + 1     # 定位 / 分工按 5 人重算
    ps = roster.parties()
    a_ids = ps.get("A", []) + [x.a.n for x in Bp.members if x.a.n not in ps.get("A", [])]
    roster.save({"A": a_ids}, f"{time.strftime('%m-%d %H:%M')} B（{'、'.join(names)}）到西部荒野后并入 A")
    for x in Bp.members:
        x._party = A
        threading.Thread(target=B.run_member, args=(x, A), daemon=True, name=x.name).start()
    log(A.leader.a, f"[合队] 小队 B 解散，{'、'.join(names)} 加入小队 A，现在 {len(A.members)} 人："
                    f"{'、'.join(x.name for x in A.members)}")

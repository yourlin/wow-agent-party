"""小队 B 转场到西部荒野和小队 A 汇合（用户 2026-11-20）。

规则：B 全员 ≥ 12 级以后——
  1. clear：清理手上在铁炉堡一侧（丹莫罗 / 洛克莫丹）能做的任务，包括只差探索的（这时不受 1200 码探索上限限制）；
     这段时间不接新任务、不按 B 的路线走。手上没有能做的了、或 45 分钟没有任何任务进度、或满 3 小时，进下一段。
  2. travel：坐矿道地铁去暴风城（tram.maybe_tram 在 maybe_hearth 里），在暴风城一侧路过城镇时顺手学技能、卖垃圾、
     修装备、烹饪（at_npc 本来就会顺手修理 / 烹饪 / 收邮件；这里再强制一次清包和修理），然后走到西部荒野哨兵岭。
  3. done：到哨兵岭 200 码内，B 改走 A 的路线（从等级合适的步骤开始），据点 / 炉石改到哨兵岭（bind_inn 会绑）。
状态写在 bot/migrate_B.json（跨重启保留）。两队仍然是各自的队伍，只是在同一片区域活动。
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
    out = {}
    for x in party.members:
        for q in Q.quest_log(x):
            if q.get("status") == "complete":
                continue                      # 已完成的由 group_turn_in 交（交付人在暴风城的路上再交）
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


def _progress(party):
    import quests as Q
    return sum((o.get("have") or 0) for x in party.members for q in Q.quest_log(x)
               for o in q.get("objectives_progress") or [])


def tick(m, party):
    """队长每轮早早调用。返回 True 表示这一轮已处理（调用方直接 return）。"""
    if party.name != PARTY:
        return False
    s = _load()
    party._tram_ok = False
    if s.get("phase") == "done":
        if s.get("route_key"):
            party.route_key = s["route_key"]
        party._mig_flags = None
        return False
    if s.get("phase") is None:
        if min(x.level for x in party.members) < MIN_LEVEL:
            return False
        s = {"phase": "clear", "t": time.time(), "prog": _progress(party), "prog_t": time.time()}
        _save(s)
        log(m.a, f"[转场] 全队 {MIN_LEVEL} 级：先清理手上的任务（含探索），然后坐地铁去暴风城，到{DEST_NAME}和 A 汇合")
    now = time.time()
    if s["phase"] == "clear":
        party._mig_flags = {"no_accept", "no_route", "explore_any"}
        p = _progress(party)
        if p != s.get("prog"):
            s["prog"], s["prog_t"] = p, now
            _save(s)
        left = _doable(party)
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
        if dist(m.pos, DEST) <= ARRIVE:
            return _arrive(m, party, s)
        import brain as B
        if _side_if(m.pos):
            if B.maybe_hearth(m, party, DEST):
                return True                   # 坐地铁去暴风城一侧
            # 地铁暂时坐不了（30 分钟冷却）：不翻山步行，先在这边照常刷怪 / 做任务，过会儿再试
            B.log_every(m.a, "mig_wait", 600, "[转场] 地铁暂时坐不了，先在这边活动，稍后再坐")
            return False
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
        B.log_every(m.a, "mig_walk", 300, f"[转场] 前往{DEST_NAME}（{round(dist(m.pos, DEST))} 码）")
        if B.maybe_hearth(m, party, DEST):   # 开了暴风城飞行点就飞
            return True
        B.hop_toward(m, DEST, hop=150)
        return True
    return False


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
    s.update(phase="done", t_done=time.time(), route_key="A", route_start=start)
    _save(s)
    log(m.a, f"[转场] 已到{DEST_NAME}，和 A 在同一区域；B 改走 A 的路线，从第 {start} 步开始")
    return False

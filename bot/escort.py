"""护送任务（用户 2026-11-24「护送任务能顺利完成吗？」）。bot/orders.json：
  {"do": "escort", "quest": 155, "npc": "The Defias Traitor"}

服务器护送脚本（cmangos escort_ai）：有人接任务时 NPC 开始走路线；它没在战斗、又没有接任务的人或其队友在 66 码内，
任务就失败、NPC 回原地重生。完成靠 NPC 走到终点时给「接任务的人和队友」记完成，所以全队都要先接好任务。原来 bot 没有护送逻辑：
接了以后当普通任务找目标，找不到就去别处刷怪，NPC 一个人走掉，任务必失败。这里：
  1. 全队去 NPC 那里，先让队员接、最后队长接（队长一接 NPC 就出发）；
  2. 队长跟随 NPC（follow），队员跟随队长；被打时照常战斗（common_tick 先处理）；跟丢了就走回 NPC 身边；
  3. 有人任务状态 failed：全队放弃这个任务，回去重接（最多 RETRY 次）；全队 complete / 交过 → 这一步完成。
"""
import time

from lib import dist, goto, log

RETRY = 2
KEEP_R = 30          # 码：离 NPC 超过这么远就走回去（服务器判失败是 66 码）


def _state(party, Q, qid):
    """{名字: incomplete / complete / failed / done / None}"""
    done = Q._done_map()
    out = {}
    for x in party.members:
        if qid in done.get(x.name, set()):
            out[x.name] = "done"
            continue
        q = next((q for q in Q.quest_log(x, fresh=True) if q.get("id") == qid), None)
        out[x.name] = q.get("status") if q else None
    return out


def _npc_pos(m, name):
    import brain as B
    p = None
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{B._DB_PATH}?mode=ro", uri=True)
        r = db.execute("SELECT c.position_x, c.position_y, c.position_z FROM creature c JOIN creature_template t "
                       "ON t.Entry = c.id WHERE t.Name = ? AND c.map = ? LIMIT 1", (name, m.map)).fetchone()
        p = r and (r[0], r[1], r[2])
    except Exception:   # noqa: BLE001
        pass
    return p


def tick(m, party, step, save):
    import brain as B
    import quests as Q
    qid, npc = step["quest"], step["npc"]
    st = _state(party, Q, qid)
    if all(v in ("complete", "done") for v in st.values()):
        step["done"] = True
        save()
        log(m.a, f"[护送] 任务 {qid} 全队完成")
        return False
    if any(v == "failed" for v in st.values()):
        step["retry"] = step.get("retry", 0) + 1
        save()
        log(m.a, f"[护送] 任务 {qid} 失败（第 {step['retry']} 次），全队放弃后回去重接")
        for x in party.members:
            if st.get(x.name) == "failed" or st.get(x.name) == "incomplete":
                x.a.call("abandon_quest", quest=qid)
                Q.invalidate(x)
        if step["retry"] > RETRY:
            step["done"] = True
            save()
            log(m.a, f"[护送] 任务 {qid} 失败 {step['retry']} 次，放弃这一步")
        return True
    ents = m.look(limit=60)
    ent = next((e for e in ents if e.get("name") == npc and e.get("alive", True)), None)
    # 1) 还有人没接：全队到 NPC 旁，队员先接，队长最后接
    if any(v is None for v in st.values()):
        pos = ent["pos"] if ent else _npc_pos(m, npc)
        if not pos:
            log(m.a, f"[护送] 找不到 {npc} 在哪")
            return False
        if dist(m.pos, pos) > 15 or not ent:
            if not B.maybe_hearth(m, party, list(pos)):
                party.gather(pos)
            goto(m.a, *pos, tol=4, timeout=30)
            return True
        got = party.grab_followers()
        try:
            order = [x for x in party.members if x is not party.leader] + [party.leader]
            for x in order:
                if st.get(x.name) is not None:
                    continue
                e2 = next((e for e in x.look(limit=40) if e.get("name") == npc), None)
                if not e2:
                    goto(x.a, *pos, tol=4, timeout=20)
                    e2 = next((e for e in x.look(limit=40) if e.get("name") == npc), None)
                if e2:
                    x.a.call("interact", target=e2["id"])
                    r = x.a.call("accept_quest", target=e2["id"], quest=qid)
                    Q.invalidate(x)
                    log(x.a, f"[护送] 接任务 {qid} ← {npc}：{str(r)[:80]}")
                    if isinstance(r, dict) and r.get("error"):
                        step["acc_fail"] = step.get("acc_fail", 0) + 1
                        save()
                        if step["acc_fail"] >= 3 * len(party.members):
                            step["done"] = True
                            save()
                            log(m.a, f"[护送] {npc} 一直接不到任务 {qid}（多半前置任务没交），放弃这一步")
                            return False
                    time.sleep(0.5)
        finally:
            party.release(got)
        return True
    # 2) 全队都接了：队长跟着 NPC
    if not ent:
        pos = _npc_pos(m, npc)
        B.log_every(m.a, "esc_lost", 30, f"[护送] 看不到 {npc}，在原地等它（可能在路上或刚重生）")
        if pos and dist(m.pos, pos) > 150 and not step.get("started"):
            goto(m.a, *pos, tol=8, timeout=40)
        time.sleep(2)
        return True
    step["started"] = True
    # NPC 被怪打：先帮它打（队员的协助逻辑只看队友身上的怪，看不到打 NPC 的）
    foes = [e for e in ents if e.get("alive", True) and e.get("reaction") == "hostile"
            and ((e.get("target") or {}).get("id") == ent["id"]) and dist(e["pos"], ent["pos"]) <= 40]
    if foes:
        log(m.a, f"[护送] {foes[0].get('name')} 在打 {npc}，先打它")
        B.hunt(m, party, foes[0])
        return True
    if dist(m.pos, ent["pos"]) > KEEP_R or getattr(m, "_esc_follow", None) != ent["id"] \
            or time.time() - getattr(m, "_esc_follow_t", 0) > 10:
        if dist(m.pos, ent["pos"]) > KEEP_R:
            goto(m.a, *ent["pos"], tol=6, timeout=15, max_legs=2)
        r = m.a.call("follow", target=ent["id"])
        m._esc_follow, m._esc_follow_t = ent["id"], time.time()
        B.log_every(m.a, "esc_follow", 30, f"[护送] 跟着 {npc} 走（离它 {round(dist(m.pos, ent['pos']))} 码）：{str(r)[:60]}")
    try:
        B.start_follow(party)                    # 队员跟队长
    except Exception:   # noqa: BLE001
        pass
    time.sleep(1.5)
    return True

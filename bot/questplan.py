"""Quest plan: read the guide when a quest is ACCEPTED and carry the plan while doing it.

For each quest in the log we build, once, a plan from guide/data/quests.json plus the server DB (data/classic.db):
  - every objective with where to get it: mob drops, object loot, or a VENDOR (items nobody drops, e.g. Rhapsody Malt);
  - the ender, and whether it is a gameobject that is not spawned by default (spawntimesecs < 0): such an ender only
    appears after a companion step;
  - companion quests: quests that are only offered while this one is active (PrevQuestId = -id) and quests given by an
    NPC standing next to the ender (Bitter Rivals 310 -> Distracting Jarven 308: buy Thunder Ale at Innkeeper Belm,
    give it to Jarven, then the Unguarded Thunder Ale Barrel appears and 310 can be handed in).
Companion quests that are missing from the guide are added to it in memory in the guide's own format, so the
existing objective / vendor-buy / turn-in code handles them like any other quest.

Plans are written to bot/quest_plans.json (agents read it) and logged once as "[攻略] 接任务 [X] 计划：...".
"""
import json
import math
import os
import sqlite3
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "..", "data", "classic.db")
OUT = os.path.join(HERE, "quest_plans.json")
NEAR_ENDER = 10            # yd: NPC quest givers this close to a gameobject ender count as companions
ALLIANCE = 77              # RequiredRaces mask the 5 characters satisfy (human/dwarf/gnome/night elf)

PLAN_VERSION = 4           # bump when a plan field is added, so plans cached across hot reloads are rebuilt
                           # v3（P65）：collect 来源按等级从低到高列（含 classic.db 补的低级掉落怪）
PLANS = {k: v for k, v in (globals().get("PLANS") or {}).items() if v.get("v") == PLAN_VERSION}
if not PLANS:
    # P64：热更新 / 重启后从文件读回两队的计划（原来重载就清空，_save 覆盖后只剩后来生成计划的那一队）
    try:
        with open(OUT, encoding="utf-8") as _f:
            PLANS.update({int(k): v for k, v in json.load(_f).items() if v.get("v") == PLAN_VERSION})
    except (OSError, ValueError):
        pass
_LOGGED = globals().get("_LOGGED") or set()


def _db():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def _guide():
    import quests as Q
    return Q.guide()


def _pos(row):
    return {"x": round(row[0], 1), "y": round(row[1], 1), "z": round(row[2], 1)}


def _vendors(db, item_id, map_id=0):
    rows = db.execute("SELECT DISTINCT t.entry, t.name, c.position_x, c.position_y, c.position_z FROM npc_vendor v "
                      "JOIN creature_template t ON t.entry = v.entry JOIN creature c ON c.id = v.entry "
                      "WHERE v.item = ? AND c.map = ?", (item_id, map_id)).fetchall()
    return [{"kind": "vendor", "id": r[0], "name": r[1], **_pos(r[2:])} for r in rows]


def _drops(db, item_id):
    n = db.execute("SELECT (SELECT COUNT(*) FROM creature_loot_template WHERE item=?) + "
                   "(SELECT COUNT(*) FROM gameobject_loot_template WHERE item=?)", (item_id, item_id)).fetchone()[0]
    return n > 0


def _ender(db, qid):
    r = db.execute("SELECT t.entry, t.name, c.position_x, c.position_y, c.position_z FROM creature_involvedrelation q "
                   "JOIN creature_template t ON t.entry = q.id JOIN creature c ON c.id = q.id WHERE q.quest = ? LIMIT 1",
                   (qid,)).fetchone()
    if r:
        return {"kind": "npc", "id": r[0], "name": r[1], **_pos(r[2:])}
    r = db.execute("SELECT t.entry, t.name, g.position_x, g.position_y, g.position_z, g.spawntimesecsmin "
                   "FROM gameobject_involvedrelation q JOIN gameobject_template t ON t.entry = q.id "
                   "JOIN gameobject g ON g.id = q.id WHERE q.quest = ? LIMIT 1", (qid,)).fetchone()
    if r:
        return {"kind": "object", "id": r[0], "name": r[1], **_pos(r[2:5]), "hidden_until_triggered": (r[5] or 0) < 0}
    return None


def _giver(db, qid):
    r = db.execute("SELECT t.entry, t.name, c.position_x, c.position_y, c.position_z FROM creature_questrelation q "
                   "JOIN creature_template t ON t.entry = q.id JOIN creature c ON c.id = q.id WHERE q.quest = ? LIMIT 1",
                   (qid,)).fetchone()
    if r:
        return {"kind": "npc", "id": r[0], "name": r[1], **_pos(r[2:])}
    r = db.execute("SELECT t.entry, t.name, g.position_x, g.position_y, g.position_z FROM gameobject_questrelation q "
                   "JOIN gameobject_template t ON t.entry = q.id JOIN gameobject g ON g.id = q.id WHERE q.quest = ? LIMIT 1",
                   (qid,)).fetchone()
    return {"kind": "object", "id": r[0], "name": r[1], **_pos(r[2:])} if r else None


def _item_name(db, iid):
    r = db.execute("SELECT name FROM item_template WHERE entry=?", (iid,)).fetchone()
    return r[0] if r else str(iid)


def _req_items(db, qid):
    row = db.execute("SELECT ReqItemId1, ReqItemId2, ReqItemId3, ReqItemId4, ReqItemCount1, ReqItemCount2, "
                     "ReqItemCount3, ReqItemCount4, SrcItemId FROM quest_template WHERE entry=?", (qid,)).fetchone()
    if not row:
        return []
    out = []
    for i in range(4):
        iid, cnt = row[i], row[4 + i]
        if iid and iid != row[8]:              # SrcItemId is handed to us on accept (a delivery), not collected
            out.append((iid, cnt))
    return out


def _drop_sources(db, item_id, limit=6):
    """怪掉落这个物品的来源（掉率从高到低）：[{kind, id, name, min_level, max_level, drop_chance}]。"""
    rows = db.execute("SELECT DISTINCT t.entry, t.name, t.MinLevel, t.MaxLevel, l.ChanceOrQuestChance "
                      "FROM creature_loot_template l JOIN creature_template t ON t.LootId = l.entry "
                      "WHERE l.item = ? ORDER BY ABS(l.ChanceOrQuestChance) DESC LIMIT ?", (item_id, limit)).fetchall()
    return [{"kind": "kill_loot", "id": r[0], "name": r[1], "min_level": r[2], "max_level": r[3],
             "drop_chance": abs(r[4] or 0)} for r in rows]


def _guide_entry(db, qid):
    """A guide-format entry for a quest the guide does not have (companion quests such as 308)."""
    r = db.execute("SELECT Title, QuestLevel, MinLevel, Objectives FROM quest_template WHERE entry=?", (qid,)).fetchone()
    if not r:
        return None
    objs = []
    for iid, cnt in _req_items(db, qid):
        src = _drop_sources(db, iid) if _drops(db, iid) else [dict(v) for v in _vendors(db, iid)]
        objs.append({"type": "collect", "target": _item_name(db, iid), "target_id": iid, "count": cnt,
                     "sources": src})
    return {"id": qid, "name": r[0], "level": r[1], "min_level": r[2], "giver": _giver(db, qid),
            "ender": _ender(db, qid), "objectives": objs, "objective_text": r[3] or "", "synthesized": True}


def _companions(db, qid, ender):
    ids = {r[0] for r in db.execute("SELECT entry FROM quest_template WHERE PrevQuestId = ? "
                                    "AND (RequiredRaces = 0 OR RequiredRaces & ?)", (-qid, ALLIANCE))}
    if ender and ender.get("kind") == "object":
        # an NPC standing at the ender object who both gives and takes a quest of its own (Jarven at the barrel);
        # class quests and breadcrumbs that merely start nearby are not part of this quest's flow
        for e, x, y in db.execute("SELECT q.quest, c.position_x, c.position_y FROM creature_questrelation q "
                                  "JOIN creature c ON c.id = q.id JOIN quest_template t ON t.entry = q.quest "
                                  "JOIN creature_involvedrelation i ON i.quest = q.quest AND i.id = q.id "
                                  "WHERE (t.RequiredRaces = 0 OR t.RequiredRaces & ?) AND t.RequiredClasses = 0 "
                                  "AND t.BreadcrumbForQuestId = 0", (ALLIANCE,)):
            if math.dist((x, y), (ender["x"], ender["y"])) <= NEAR_ENDER and e != qid:
                ids.add(e)
    out = []
    for cid in sorted(ids):
        g = _guide().get(cid) or _guide_entry(db, cid)
        if not g:
            continue
        needs = [(o.get("target"), o.get("count"), o.get("sources") or []) for o in g.get("objectives") or []]
        out.append({"id": cid, "name": g.get("name"), "giver": g.get("giver"), "ender": g.get("ender"),
                    "repeatable": bool((db.execute("SELECT SpecialFlags FROM quest_template WHERE entry=?",
                                                   (cid,)).fetchone() or [0])[0] & 1),
                    "needs": [{"item": n, "count": c, "from": [s.get("name") for s in src][:3]} for n, c, src in needs],
                    "guide_entry": g if g.get("synthesized") else None})
    return out


def build(qid, title=None):
    """Plan for one quest (cached)."""
    if qid in PLANS:
        return PLANS[qid]
    try:
        db = _db()
    except Exception:   # noqa: BLE001
        return None
    # 用户 2026-11-23「所有任务做之前都要先查攻略」：攻略表（guide/data/quests.json）没收的任务（如 Thunderbrew Lager 117，
    # 只给了「交给 Grimbooze」一步、没有 Hops 的来源）改用数据库合成目标和掉落来源，不再只剩交付一步
    g = _guide().get(qid) or _guide_entry(db, qid) or {}
    try:
        ender = g.get("ender") or _ender(db, qid)
        db_end = _ender(db, qid)
        if ender and db_end and db_end.get("hidden_until_triggered"):
            ender = {**ender, "hidden_until_triggered": True}
        objs = []
        for o in g.get("objectives") or []:
            src = sorted(o.get("sources") or [], key=lambda s: (s.get("min_level") or 0, -(s.get("drop_chance") or 0)))
            iid = o.get("target_id")
            if o.get("type") == "collect" and iid and not src and not _drops(db, iid):
                src = _vendors(db, iid)
            objs.append({"type": o.get("type"), "target": o.get("target"), "count": o.get("count"),
                         "from": [f"{s.get('kind')}:{s.get('name')}"
                                  + (f"({s['min_level']}-{s['max_level']})" if s.get("min_level") else "")
                                  for s in src][:6]})
        comps = _companions(db, qid, ender)
    finally:
        db.close()
    steps = []
    # P60 第 3 条：任务要先坐飞行（Return to Lewis：「Buy a gryphon ride to Sentinel Hill from the gryphon master
    # Dungar Longdrink」），计划第一步写明；执行由 brain 的开点（discover_flight_points）+ maybe_fly 完成
    import re
    fly = re.search(r"gryphon ride to ([A-Z][\w' ]+?) from the gryphon master ([A-Z][\w' ]+?)[,.]",
                    g.get("objective_text") or "")
    if fly:
        steps.append(f"在 {fly.group(2)} 开飞行点并坐飞行到 {fly.group(1)}")
    for c in comps:
        need = "；".join(f"{n['item']}×{n['count']}（{'/'.join(n['from']) or '?'}）" for n in c["needs"])
        steps.append(f"先做伴随任务 [{c['name']}]（{c['id']}）：找 {(c['giver'] or {}).get('name')} 接"
                     + (f"，准备 {need}" if need else "") + f"，交给 {(c['ender'] or {}).get('name')}")
    for o in objs:
        steps.append(f"{o['type']} {o['target']}×{o['count']}：" + ("、".join(o["from"]) or "看任务文本"))
    if ender:
        steps.append(f"交给 {ender.get('kind')} {ender.get('name')} @({ender.get('x')},{ender.get('y')},{ender.get('z')})"
                     + ("（平时不刷出，要先完成伴随任务）" if ender.get("hidden_until_triggered") else ""))
    plan = {"id": qid, "v": PLAN_VERSION, "title": title or g.get("name"), "text": g.get("objective_text", ""),
            "steps": steps, "objectives": objs, "ender": ender, "companions": comps,
            "wowhead": f"https://www.wowhead.com/classic/quest={qid}", "built": time.strftime("%Y-%m-%d %H:%M:%S")}
    PLANS[qid] = plan
    for c in comps:                          # let the normal quest code see companion quests the guide lacks
        if c.get("guide_entry"):
            _guide().setdefault(c["id"], c["guide_entry"])
    _save()
    return plan


def _save():
    try:
        tmp = OUT + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(PLANS, f, ensure_ascii=False, indent=1)
        os.replace(tmp, OUT)
    except OSError:
        pass


def ensure(m, quests, log):
    """Call with a member's quest log: builds and logs the plan of every quest seen for the first time."""
    for q in quests or []:
        qid = q.get("id")
        if not qid or qid in _LOGGED:
            continue
        p = build(qid, q.get("title"))
        _LOGGED.add(qid)
        if p:
            log(m.a, f"[攻略] 接任务 [{p['title']}] 计划：" + " → ".join(p["steps"]))


def companions_todo(qid):
    """Companion quests of an active quest (from its plan)."""
    p = PLANS.get(qid) or build(qid)
    return (p or {}).get("companions") or []


def after_turn_in(m, qid, log):
    """A companion quest was just handed in: its main quest's ender may only exist for a short while
    (Distracting Jarven 308 sends Jarven away, the Unguarded Thunder Ale Barrel 270 appears) — hand the main
    quest in right now, from where we stand, instead of going back to the normal queue (which may still hold a
    6-hour skip from the earlier failures, or pick a hearth bind first, as at 15:55)."""
    import time as _t

    import lib
    import quests as Q
    mains = [p for p in PLANS.values() if any(c["id"] == qid for c in p.get("companions") or [])]
    if not mains:
        return 0
    done = 0
    for p in mains:
        q = next((x for x in Q.quest_log(m, fresh=True) if x["id"] == p["id"] and x.get("status") == "complete"), None)
        if not q:
            continue
        end = p.get("ender") or {}
        log(m.a, f"[攻略] 伴随任务交掉了，马上去交 [{p['title']}]（{end.get('name')}）")
        for _ in range(6):                           # the ender may take a moment to spawn
            ent = next((e for e in lib.look(m.a, limit=60) if e.get("name") == end.get("name")), None)
            if ent:
                break
            _t.sleep(2)
        if not ent:
            log(m.a, f"[攻略] 等了 12 秒也没看到 {end.get('name')}")
            continue
        # P69：木桶只限时刷出。别的队员手上也有已完成的主任务（法师的 Bitter Rivals），一起直接去木桶交，
        # 不要再各自去找已经被支走的 Jarven（16:43 战士交掉 310，法师去找 Jarven 扑空，之后停 6 小时）
        others = []
        party = getattr(m, "_party", None)
        for x in (party.members if party else []):
            if x is m:
                continue
            try:
                if any(y["id"] == p["id"] and y.get("status") == "complete" for y in Q.quest_log(x, fresh=True)):
                    others.append(x)
            except Exception:   # noqa: BLE001
                pass
        if others:
            log(m.a, f"[攻略] {'/'.join(x.name for x in others)} 也有 [{p['title']}]，一起去 {end.get('name')} 交")
        import threading as _th
        res_ok = {}
        ts = [_th.Thread(target=lambda x=x: res_ok.__setitem__(x.name, _hand_in(x, p, ent, log)), daemon=True)
              for x in others]
        [t.start() for t in ts]
        ok = _hand_in(m, p, ent, log)
        [t.join(40) for t in ts]
        done += int(ok) + sum(1 for v in res_ok.values() if v)
    return done


def _hand_in(m, p, ent, log):
    """走到限时出现的交付点（物体 / NPC），25 秒内反复交主任务。"""
    import time as _t

    import lib
    import quests as Q
    end = p.get("ender") or {}
    lib.goto_entity(m.a, ent, tol=2.5)
    res = None
    ok = False
    t0 = _t.time()
    while _t.time() - t0 < 25:                   # the ender spawns ~1 s after the companion turn-in and lasts ~71 s
        if ent.get("kind") == "object":
            m.a.call("use_object", target=ent["id"])
        res = m.a.call("complete_quest", target=ent["id"], quest=p["id"])
        ok = not (isinstance(res, dict) and res.get("error"))
        if ok:
            break
        _t.sleep(2)
    log(m.a, f"交任务 [{p['title']}] → {end.get('name')}：{'成功' if ok else str(res)[:150]}")
    if ok:
        Q.mark_done(m.name, p["id"])
        Q.invalidate(m)
    return ok

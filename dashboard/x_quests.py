"""任务 tab: every character's quest log, per-objective progress, and which teammates share each quest.

Data: the poller's quest_log (data[n]["quests"], refreshed about once a minute) plus static facts from the
local world DB (data/classic.db, read-only): quest giver / turn-in NPC names and the suggested group size.
"""
import json
import re
import os
import sqlite3
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(os.path.dirname(HERE), "data", "classic.db")
try:   # 任务探索点（bot/quest_triggers.json，从 AreaTrigger.dbc 导出）
    _TRIGGERS = json.load(open(os.path.join(os.path.dirname(HERE), "bot", "quest_triggers.json")))
except (OSError, ValueError):
    _TRIGGERS = {}
PARTIES = [("A", 1, [1, 3, 4]), ("B", 2, [2, 5])]
_META = {}          # quest id -> {"g": giver, "e": ender, "sp": suggested players, "ty": type} (static)
_FAIL = {"t": 0.0}


def _npc_names(db, table, qid):
    rows = db.execute(f"SELECT DISTINCT ct.Name FROM {table} r JOIN creature_template ct ON ct.Entry = r.id "
                      "WHERE r.quest = ? LIMIT 3", (qid,)).fetchall()
    return [r[0] for r in rows if r[0]]


def _meta(ids):
    todo = [i for i in ids if i not in _META]
    if not todo or time.time() - _FAIL["t"] < 300 or not os.path.exists(DB):
        return
    try:
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=2)
        try:
            for qid in todo:
                row = db.execute("SELECT SuggestedPlayers, Type FROM quest_template WHERE entry = ?", (qid,)).fetchone()
                m = {"g": _npc_names(db, "creature_questrelation", qid),
                     "e": _npc_names(db, "creature_involvedrelation", qid)}
                if not m["e"]:
                    m["e"] = [r[0] for r in db.execute(
                        "SELECT DISTINCT gt.name FROM gameobject_involvedrelation r JOIN gameobject_template gt "
                        "ON gt.entry = r.id WHERE r.quest = ? LIMIT 2", (qid,)).fetchall() if r[0]]
                if row:
                    m["sp"], m["ty"] = row[0] or 0, row[1] or 0
                _META[qid] = m
        finally:
            db.close()
    except Exception:  # noqa: BLE001
        _FAIL["t"] = time.time()


def _done_count(name):
    try:
        import portal_score as _PS
        return len(_PS.quests_done(name))
    except Exception:   # noqa: BLE001
        return None


def collect(data):
    chars, ids = [], set()
    for n in sorted(data, key=lambda k: int(k) if str(k).isdigit() else 99):
        d = data[n] or {}
        st = d.get("status") or {}
        qs = []
        for q in d.get("quests") or []:
            if not isinstance(q, dict) or q.get("id") is None:
                continue
            ids.add(q["id"])
            obs = [[o.get("name") or o.get("text") or "?", o.get("have", 0) or 0, o.get("need", 0) or 0,
                    1 if o.get("done") or (o.get("need") and (o.get("have") or 0) >= o.get("need")) else 0,
                    (o.get("type") or "")[:1]]
                   for o in q.get("objectives_progress") or [] if isinstance(o, dict)]
            if str(q["id"]) in _TRIGGERS and (q.get("status") or "incomplete") != "complete" and all(o[3] for o in obs):
                # 服务器的 objectives_progress 不列「探索」目标：其他目标都满了还没完成，就是差探索，补一条 0/1
                m = re.search(r"Explore ((?:the )?[^,.]+?)(?:,| and |\.|$)", q.get("objectives") or "")
                place = m.group(1) if m else ""
                place = place[:1].upper() + place[1:]
                # 「Explore · 地点」：中文界面里 Explore 和地点名各自换成中文（探索 · 玉石矿洞）
                obs.append([f"Explore · {place}" if place else "Explore", 0, 1, 0, "e"])
            qs.append({"id": q["id"], "t": q.get("title") or f"#{q['id']}", "lv": q.get("level") or 0,
                       "s": q.get("status") or "incomplete", "o": obs,
                       "x": (q.get("objectives") or "")[:240]})
        chars.append({"n": d.get("n", n), "name": d.get("name", str(n)), "cls": d.get("class", ""),
                      "lvl": st.get("level_num") or 0, "ok": bool(d.get("ok")), "q": qs,
                      # 用户 2026-11-21「任务面板我需要看到每个角色都完成了多少个任务」：bot/quests_done.json 记的已交任务
                      "done": _done_count(d.get("name", str(n)))})
    _meta(sorted(ids))
    meta = {str(i): _META[i] for i in ids if i in _META}
    return {"chars": chars, "meta": meta,
            "parties": [{"key": k, "leader": ld, "members": m} for k, ld, m in PARTIES]}

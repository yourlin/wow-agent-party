"""只读：列出每个角色能做的职业任务（classic.db RequiredClasses，联盟种族），以及已在日志里的。"""
import json
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bot"))
import mcp  # noqa: E402

db = sqlite3.connect(os.path.join(HERE, "..", "data", "classic.db"))
CL = {1: ("Linyeshone", 2), 2: ("Linyeshtwo", 1), 3: ("Linyeshthree", 8), 4: ("Linyeshfour", 16), 5: ("Linyeshfive", 128)}
try:
    done_all = json.load(open(os.path.join(HERE, "..", "bot", "quests_done.json")))
except (OSError, ValueError):
    done_all = {}
for n, (nm, bit) in CL.items():
    s = mcp.Agent(n).call("status")
    lv = int(str(s.get("level")).split()[1]) if "level" in str(s.get("level")) else int(s.get("level") or 1)
    d = set()
    v = done_all.get(nm) if isinstance(done_all, dict) else None
    if isinstance(v, (list, dict)):
        d = {int(x) for x in v}
    ql = {q["id"] for q in (mcp.Agent(n).call("quest_log").get("quests") or [])}
    rows = db.execute("select entry, Title, MinLevel, QuestLevel, PrevQuestId from quest_template "
                      "where (RequiredClasses & ?) and RequiredClasses > 0 and MinLevel <= ? and QuestLevel >= ? "
                      "and (RequiredRaces = 0 or (RequiredRaces & 77) > 0) order by MinLevel",
                      (bit, lv, lv - 10)).fetchall()
    rows = [r for r in rows if bin(int(db.execute("select RequiredClasses from quest_template where entry=?", (r[0],)).fetchone()[0])).count("1") <= 3]
    rows = [r for r in rows if r[0] not in d and (r[4] <= 0 or r[4] in d or r[0] in ql)]
    print(f"{nm} {lv} 级")
    print("   日志里：", [(r[0], r[1]) for r in rows if r[0] in ql])
    print("   可接：", [(r[0], r[1], r[2]) for r in rows if r[0] not in ql][:8])

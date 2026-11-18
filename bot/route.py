"""Follow the guide's per-party route (guide/data/routes.json) step by step.

Each tick the leader asks `current(party)` for the first unfinished step:
  accept  → group walks to the NPC, everyone accepts what's offered
  do      → focus that quest; fight its targets around the step's area
  turnin  → group walks to the NPC, everyone turns in
  travel  → group walks to the next hub
  grind   → kill mobs around the area until the level is reached
Steps that keep failing are skipped (persisted), so a bad step never blocks the party.
"""
import json
import os
import time

import quests as Q
from lib import dist, log

ROUTES = os.path.join(os.path.dirname(__file__), "..", "guide", "data", "routes.json")
TRAINERS = os.path.join(os.path.dirname(__file__), "..", "guide", "data", "trainers.json")
_routes = json.load(open(ROUTES)) if os.path.exists(ROUTES) else {}
_trainers = json.load(open(TRAINERS)) if os.path.exists(TRAINERS) else {}
MAX_TRIES = {"accept": 2, "turnin": 3, "travel": 6, "do": 25, "grind": 10**6}


def steps(party):
    return (_routes.get(party.name) or {}).get("steps", [])


def at(step):
    a = step.get("at") or step.get("dest") or {}
    if a.get("x") is None:
        return None
    return (a["x"], a["y"], a["z"] if a.get("z") is not None else 0.0)


def logs(party):
    """quest id → list of (member, quest) currently in logs."""
    out = {}
    for m in party.members:
        for q in Q.quest_log(m):
            out.setdefault(q["id"], []).append((m, q))
    return out


def satisfied(party, i, s, ql):
    if i in party.route_skip:
        return True
    act, qid = s.get("action"), s.get("quest_id")
    if act == "accept":
        return qid in ql or qid in party.route_done
    if act == "do":
        if qid not in ql:
            return True          # done/turned in or never taken
        return all(q.get("status") == "complete" or not q.get("objectives_progress")
                   or all(o.get("done") for o in q["objectives_progress"]
                          if (o.get("name") or "").lower() == (s.get("target") or "").lower()
                          or not s.get("target"))
                   for _, q in ql[qid])
    if act == "turnin":
        return qid not in ql
    if act == "travel":
        p = at(s)
        return p is None or dist(party.leader.pos, p) < 120
    if act == "grind":
        return party.leader.level >= (s.get("until_level") or 0)
    return True


def current(party):
    """(index, step) of the first unfinished step, or (None, None)."""
    ql = logs(party)
    ss = steps(party)
    # anything accepted earlier than a quest we hold now was obviously already done
    held = [i for i, s in enumerate(ss) if s.get("action") == "accept" and s.get("quest_id") in ql]
    if held:
        frontier = max(held)
        for i, s in enumerate(ss[:frontier]):
            if s.get("quest_id") not in ql and s.get("action") in ("accept", "do", "turnin"):
                party.route_done.add(s["quest_id"]) if s.get("action") == "turnin" else None
                party.route_skip.add(i)
    for i in range(party.route_i, len(ss)):
        if not satisfied(party, i, ss[i], ql):
            if i != party.route_i:
                party.route_i = i
                party.save()
            return i, ss[i]
    return None, None


def note_try(party, i, s):
    """Count attempts; skip the step if it keeps failing."""
    party.route_tries[i] = party.route_tries.get(i, 0) + 1
    if party.route_tries[i] > MAX_TRIES.get(s.get("action"), 5):
        party.route_skip.add(i)
        party.save()
        log(party.leader.a, f"[路线] 第 {i} 步 {s.get('action')} {s.get('quest') or s.get('to')} 多次失败，跳过")


def too_low(party, s):
    """Quest above what the party can handle right now."""
    lvl = min(m.level for m in party.members)
    slack = 2                       # 低等级队伍别去比自己高 3 级以上的任务区（矿洞团灭的教训）
    return s.get("level") and s["level"] > lvl + slack


def describe(i, s):
    a = s.get("action")
    zh = {"accept": "接", "do": "做", "turnin": "交", "travel": "前往", "grind": "刷怪"}.get(a, a)
    what = s.get("quest") or s.get("to") or s.get("target") or ""
    extra = f" → {s['npc']}" if s.get("npc") else (f" 至 {s['until_level']} 级" if a == "grind" else "")
    return f"[路线 {i}] {zh} {what}{extra}"


# ---------------- trainers ----------------
def trainer_for(m):
    cls = m.cls.capitalize()
    ts = (_trainers.get(cls) or {}).get("trainers") or []
    ts = [t for t in ts if t.get("map", 0) == m.map and t.get("x") is not None]
    if not ts:
        return None
    t = min(ts, key=lambda t: dist(m.pos, (t["x"], t["y"])))
    return t if dist(m.pos, (t["x"], t["y"])) < 700 else None

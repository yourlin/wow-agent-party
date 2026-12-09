"""Turn bot/decisions.jsonl into Strands Decider rows (docs/decider-plan.md).

    python scripts/decider_rows.py [--out /home/ec2-user/decider-work/rows]

Writes, per decision, <task>.jsonl (rows in the decider format) and <task>.keys.jsonl
(row index, group id, timestamp) for the time split and the overlap check, then prints the
label distribution. Rows without a known outcome yet (a focus pick less than 30 min old) are
left out and picked up on the next run.
"""
import argparse
import bisect
import collections
import functools
import json
import os
import sys
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bot"))
import decisions as D  # noqa: E402

FOCUS_WINDOW = timedelta(minutes=60)      # D3: progress or turn-in within the hour after the pick
DEATH_AFTER = timedelta(seconds=60)      # a death this soon after a fight ends counts for that fight


@functools.lru_cache(maxsize=None)
def _t(s):
    # strptime is slow and build() parses the same timestamps again and again: parse each string once
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")


def _row(q, state, label):
    return {"kind": q["kind"], "state": state, "instructions": q["instructions"],
            "options": q["options"], "label": label, "task": q["task"],
            "instruction_variants": q["variants"]}


def danger_level(o):
    if o["died"] or (not o["killed"] and (o.get("hp_min") or 100) < 20):
        return 3
    if not o["killed"]:
        return None                       # neither won nor in trouble: target lost / evaded
    if o["hp_lost"] >= 50:
        return 2
    return 1 if o["hp_lost"] >= 25 else 0


def load(path):
    out = []
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


TASKS = ("d1_danger", "d2_retreat", "d3_focus")
SRC = os.path.join(ROOT, "bot", "decisions.jsonl")
DEATHS = os.path.join(ROOT, "bot", "deaths.jsonl")


def build(recs, death_rows):
    """Labelled rows per task: {task: [(row, key)]}, plus the count of focus picks still pending."""
    deaths = collections.defaultdict(list)
    for d in death_rows:
        try:
            deaths[d.get("name")].append(_t(d["time"]))
        except (KeyError, ValueError):
            pass
    last_ts = max((_t(r["ts"]) for r in recs), default=datetime.now())
    pending = 0

    rows = collections.defaultdict(list)          # task -> [(row, key)]
    for r in recs:
        if r["kind"] != "fight":
            continue
        o, snap = r["outcome"], r["snap"]
        if o["unreachable"] or not o["engaged"]:
            continue
        end = _t(r["ts"]) + timedelta(seconds=o.get("dur") or 0)
        if not o["died"] and any(end <= t <= end + DEATH_AFTER for t in deaths.get(r["name"], [])):
            o = {**o, "died": True}
        group = r["target_id"]                    # one mob fought by several members = one group
        lv = danger_level(o)
        if lv is not None:
            rows["d1_danger"].append((_row(D.Q_DANGER, D.render_fight(snap), lv),
                                      {"group": group, "ts": r["ts"], "id": r["id"]}))
        tr = r.get("trace") or []
        for cut in (60, 35):                       # D2: the first moment HP drops under 60% / 35%
            i = next((k for k, s in enumerate(tr) if s[1] is not None and s[1] < cut), None)
            if i is not None:
                rows["d2_retreat"].append((_row(D.Q_RETREAT, D.render_fight(snap, tr[:i + 1]), int(o["died"])),
                                           {"group": group, "ts": r["ts"], "id": f"{r['id']}@{cut}"}))

    # Looked up once per focus pick below; scanning every quest event and every focus record for each pick was
    # quadratic and took minutes on a week of logs. Quest events by quest id, sorted by time; focus picks by party,
    # sorted by time, so a window is a bisect.
    quest_by_id = collections.defaultdict(list)           # quest id -> [(time, event, who)]
    for e in recs:
        if e["kind"] == "quest":
            quest_by_id[e["quest"]].append((_t(e["ts"]), e["ev"], e["who"]))
    for lst in quest_by_id.values():
        lst.sort(key=lambda x: (x[0], x[1]))
    focus_by_party = collections.defaultdict(list)        # party -> [(time, record)], sorted by time
    for r in recs:
        if r["kind"] == "focus":
            focus_by_party[r.get("party")].append((_t(r["ts"]), r))
    focus_times = {}
    for party, lst in focus_by_party.items():
        lst.sort(key=lambda x: x[0])
        focus_times[party] = [x[0] for x in lst]

    def _have(cand):
        return sum((o.get("have") or 0) for objs in (cand.get("progress") or {}).values() for o in objs or []
                   if isinstance(o, dict))

    for r in recs:
        if r["kind"] != "focus":
            continue
        t0 = _t(r["ts"])
        if t0 + FOCUS_WINDOW > last_ts:
            pending += 1
            continue                               # outcome not known yet
        who = {m["name"] for m in r.get("members") or []} | {r.get("party")}
        qid = r["chosen"]
        cand = next((c for c in r["cands"] if c["id"] == qid), None)
        if not cand:
            continue
        evs = quest_by_id.get(qid) or []
        lo = bisect.bisect_left(evs, (t0,), key=lambda x: (x[0],))
        first = None
        for t, ev, w in evs[lo:]:
            if t > t0 + FOCUS_WINDOW:
                break
            if w in who:
                first = ev
                break
        # 进展：之后 15–60 分钟内同一小队的选择记录里，这个任务的目标计数变多
        h0, seen, grew = _have(cand), False, False
        times = focus_times.get(r.get("party"), [])
        lst = focus_by_party.get(r.get("party"), [])
        i0 = bisect.bisect_left(times, t0 + timedelta(minutes=15))
        i1 = bisect.bisect_right(times, t0 + FOCUS_WINDOW)
        for _, y in lst[i0:i1]:
            c1 = next((c for c in y["cands"] if c["id"] == qid), None)
            if c1:
                seen = True
                grew = grew or _have(c1) > h0
        if first == "turned_in" or grew:
            label = 1
        elif first == "parked" or seen:
            label = 0
        else:
            continue                               # nothing observed within the hour: unknown, left out
        rows["d3_focus"].append((_row(D.Q_FOCUS, D.render_focus(r, cand), label),
                                 {"group": r["id"], "ts": r["ts"], "id": r["id"]}))
    return rows, pending


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=SRC)
    ap.add_argument("--deaths", default=DEATHS)
    ap.add_argument("--out", default="/home/ec2-user/decider-work/rows")
    a = ap.parse_args()
    rows, pending = build(load(a.src), load(a.deaths))
    os.makedirs(a.out, exist_ok=True)
    if pending:
        print(f"d3_focus: {pending} picks younger than 60 min, outcome not known yet")
    for task in TASKS:
        items = rows.get(task, [])
        with open(os.path.join(a.out, f"{task}.jsonl"), "w", encoding="utf-8") as f, \
                open(os.path.join(a.out, f"{task}.keys.jsonl"), "w", encoding="utf-8") as g:
            for i, (row, key) in enumerate(items):
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                g.write(json.dumps({"row": i, **key}) + "\n")
        dist = collections.Counter(row["label"] for row, _ in items)
        print(f"{task}: {len(items)} rows, labels {dict(sorted(dist.items()))}, "
              f"groups {len({k['group'] for _, k in items})}")


if __name__ == "__main__":
    main()

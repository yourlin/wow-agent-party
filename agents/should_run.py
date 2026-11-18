"""Decide which agents need to run this cycle (to save tokens). Prints a JSON list of agent ids.

An agent runs when something new happened for it since its last run (journal.md mtime):
new death of its character(s), new errors, a report/advice/directive addressed to it, a worse KPI —
or when it hasn't run for MAX_IDLE seconds. The supervisor runs when any sub-agent reported something
new, a wipe happened, or MAX_IDLE passed.
"""
import json
import os
import time

A = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(A)
MAX_IDLE = 2 * 3600
CHARS = {"Linyeshone": "A", "Linyeshthree": "A", "Linyeshfour": "A", "Linyeshtwo": "B", "Linyeshfive": "B"}


def mt(p):
    try:
        return os.path.getmtime(p)
    except OSError:
        return 0


def last_run(agent):
    return mt(os.path.join(A, agent, "journal.md"))


def deaths_since(names, t):
    n = 0
    try:
        for ln in open(os.path.join(ROOT, "bot", "deaths.jsonl"), encoding="utf-8"):
            d = json.loads(ln)
            if d.get("name") in names and time.mktime(time.strptime(d["time"], "%Y-%m-%d %H:%M:%S")) > t:
                n += 1
    except OSError:
        pass
    return n


def kpi(agent):
    try:
        return json.load(open(os.path.join(A, agent, "kpi.json")))
    except (OSError, ValueError):
        return {}


def main():
    now = time.time()
    run, why = [], {}
    for name, pk in CHARS.items():
        t = last_run(name)
        k = (kpi(name).get("last_15m") or {})
        reasons = []
        if now - t > MAX_IDLE:
            reasons.append("超过 2 小时未运行")
        if deaths_since({name}, t):
            reasons.append("有新死亡")
        if k.get("errors", 0) >= 3:
            reasons.append("报错")
        if mt(os.path.join(A, f"party_{pk}", "advice.json")) > t or mt(os.path.join(A, "supervisor", "directives.json")) > t:
            reasons.append("收到新的指导")
        fresh = now - mt(os.path.join(A, name, "kpi.json")) < 600          # metrics pipeline is alive
        if fresh and now - t > 1800 and k.get("fights", 0) == 0 and (k.get("now") or {}).get("life") == "alive":
            reasons.append("15 分钟没有战斗")                              # at most every 30 min
        if reasons:
            run.append(name)
            why[name] = reasons
    for pk, names in (("A", ["Linyeshone", "Linyeshthree", "Linyeshfour"]), ("B", ["Linyeshtwo", "Linyeshfive"])):
        ag = f"party_{pk}"
        t = last_run(ag)
        reasons = []
        if now - t > MAX_IDLE:
            reasons.append("超过 2 小时未运行")
        if deaths_since(set(names), t) >= 2:
            reasons.append("多人死亡")
        if any(mt(os.path.join(A, n, "report.json")) > t for n in names):
            reasons.append("队员有新报告")
        if (kpi(ag).get("spread_now_yd") or 0) > 150:
            reasons.append("队伍分散")
        if reasons:
            run.append(ag)
            why[ag] = reasons
    t = last_run("supervisor")
    subs = list(CHARS) + ["party_A", "party_B"]
    reasons = []
    if now - t > MAX_IDLE:
        reasons.append("超过 2 小时未运行")
    if any(mt(os.path.join(A, s, "report.json")) > t for s in subs):
        reasons.append("下属有新报告")
    if any((kpi(f"party_{p}").get("wipes_60m") or 0) > 0 for p in "AB"):
        reasons.append("团灭")
    if reasons:
        run.append("supervisor")
        why["supervisor"] = reasons
    print(json.dumps({"run": run, "why": why}, ensure_ascii=False))


if __name__ == "__main__":
    main()

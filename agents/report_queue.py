#!/usr/bin/env python3
"""Report queue: processing status and deadlines for the agents' report.json entries.

Role agents and party commanders append issues to agents/<id>/report.json (they keep doing that,
the format does not change). This script keeps the status of every entry in
agents/supervisor/report_state.json, keyed by a stable id, so nothing is silently buried:

  open      -> not handled yet; overdue after DEADLINE[severity]
  proposal  -> turned into a proposal (ack --to Pxx); closed when that proposal is verified
  directive -> handled by a directive / guideline change (ack --directive "...")
  dup       -> same as another report or proposal (ack --dup Pxx|<report id>)
  skip      -> not acted on, with a reason (ack --skip "...")

Who handles what: scope core / strategy -> supervisor; scope party -> the party commander
(party_<X>); scope self -> the character itself (not tracked here).

Commands:
  open [--owner supervisor|party_A] [--limit 20]   unhandled entries, overdue first
  ack ID [ID ...] (--to Pxx | --directive TEXT | --dup REF | --skip REASON)
  stats                                            counts, overdue, handling times (last 24 h)
  overdue [--owner ...]                            just the overdue high ones (watchdog / should_run)
"""
import argparse
import calendar
import glob
import hashlib
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "agents")
STATE = os.path.join(A, "supervisor", "report_state.json")
PSTATE = os.path.join(A, "supervisor", "proposal_state.json")
DEADLINE = {"high": 60 * 60, "mid": 3 * 3600, "low": 12 * 3600}     # seconds from report time
# Entries up to this time were already handled the old way (supervisor memory.md: 「处理到 09:50」)
LEGACY_BEFORE = "2026-11-27 09:50"
SEV_ORDER = {"high": 0, "mid": 1, "low": 2}


def bj_epoch(s):
    """'YYYY-MM-DD HH:MM' Beijing time -> unix seconds."""
    try:
        return calendar.timegm(time.strptime(s[:16], "%Y-%m-%d %H:%M")) - 8 * 3600
    except (ValueError, TypeError):
        return None


def bj_now():
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 8 * 3600))


def rid(r):
    h = hashlib.sha1(f"{r.get('from')}|{r.get('time')}|{(r.get('issue') or '')[:80]}".encode()).hexdigest()
    return h[:7]


def owner_of(r, agent_dir):
    sc = r.get("scope")
    if sc in ("core", "strategy"):
        return "supervisor"
    if sc == "party":
        return agent_dir if agent_dir.startswith("party_") else "party_A"
    return None


def reports():
    out = []
    for f in sorted(glob.glob(os.path.join(A, "*", "report.json"))):
        d = os.path.basename(os.path.dirname(f))
        try:
            rs = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for r in rs if isinstance(rs, list) else []:
            if not isinstance(r, dict):
                continue
            own = owner_of(r, d)
            if own:
                out.append((rid(r), d, own, r))
    return out


def load():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except (OSError, ValueError):
        return {"items": {}}


def save(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE)


def sync(st):
    items = st["items"]
    legacy = bj_epoch(LEGACY_BEFORE)
    for i, d, own, r in reports():
        if i in items:
            continue
        t = bj_epoch(r.get("time"))
        it = {"agent": d, "owner": own, "time": r.get("time"), "severity": r.get("severity") or "mid",
              "issue": (r.get("issue") or "")[:160], "status": "open"}
        if t is None or t <= legacy:
            it["status"], it["note"], it["handled"] = "legacy", "队列建立前的旧报告", r.get("time")
        items[i] = it
    # a proposal-linked report is closed when its proposal is verified / skipped
    try:
        pst = json.load(open(PSTATE, encoding="utf-8"))["proposals"]
    except (OSError, ValueError, KeyError):
        pst = {}
    for it in items.values():
        if it["status"] == "proposal":
            p = pst.get(it.get("ref", ""))
            it["ref_status"] = p["status"] if p else "unknown"
    return st


def overdue(it, now=None):
    if it["status"] != "open":
        return False
    t = bj_epoch(it["time"])
    return t is not None and (now or time.time()) - t > DEADLINE.get(it["severity"], DEADLINE["mid"])


def age_min(it):
    t = bj_epoch(it["time"])
    return round((time.time() - t) / 60) if t else -1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--owner", default="")
    ap.add_argument("--limit", type=int, default=20)
    for k in ("to", "directive", "dup", "skip"):
        ap.add_argument("--" + k, default="")
    a = ap.parse_args()
    st = sync(load())
    items = st["items"]

    if a.cmd == "open":
        rows = [(i, it) for i, it in items.items() if it["status"] == "open" and (not a.owner or it["owner"] == a.owner)]
        rows.sort(key=lambda x: (not overdue(x[1]), SEV_ORDER.get(x[1]["severity"], 1), x[1]["time"]))
        od = sum(1 for _, it in rows if overdue(it))
        print(f"未处理 {len(rows)} 条，其中超时 {od} 条（high 60 分钟 / mid 3 小时 / low 12 小时）")
        for i, it in rows[: a.limit]:
            print(f"{'【超时】' if overdue(it) else ''}{i} {it['severity']} {it['agent']} {it['time']}（{age_min(it)} 分钟前）"
                  f" → {it['owner']}：{it['issue'][:110]}")
        if len(rows) > a.limit:
            print(f"……还有 {len(rows) - a.limit} 条，用 --limit 看更多")
        save(st)
        return
    if a.cmd == "overdue":
        rows = [it for it in items.values() if overdue(it) and it["severity"] == "high"
                and (not a.owner or it["owner"] == a.owner)]
        print(json.dumps({"n": len(rows), "oldest_min": max((age_min(it) for it in rows), default=0),
                          "agents": sorted({it["agent"] for it in rows})}, ensure_ascii=False))
        save(st)
        return
    if a.cmd == "stats":
        now = time.time()
        recent = [it for it in items.values() if it["status"] != "legacy"
                  and (bj_epoch(it["time"]) or 0) > now - 86400]
        cnt = {}
        for it in recent:
            cnt[it["status"]] = cnt.get(it["status"], 0) + 1
        waits = sorted((bj_epoch(it["handled"]) - bj_epoch(it["time"])) / 60 for it in recent
                       if it.get("handled") and bj_epoch(it["handled"]) and bj_epoch(it["time"]))
        od = [it for it in recent if overdue(it)]
        print("近 24 小时报告状态：", json.dumps(cnt, ensure_ascii=False))
        print(f"超时未处理：{len(od)}（high {sum(1 for it in od if it['severity'] == 'high')}）")
        if waits:
            print(f"从报告到处理：中位 {round(waits[len(waits) // 2])} 分钟，最长 {round(waits[-1])} 分钟（{len(waits)} 条）")
        pr = [it for it in recent if it["status"] == "proposal"]
        if pr:
            rs = {}
            for it in pr:
                rs[it.get("ref_status", "?")] = rs.get(it.get("ref_status", "?"), 0) + 1
            print("转成方案的报告，方案现在的状态：", json.dumps(rs, ensure_ascii=False))
        save(st)
        return
    if a.cmd == "ack":
        if not a.ids:
            sys.exit("ack needs report ids")
        if a.to:
            status, ref = "proposal", a.to.upper()
        elif a.directive:
            status, ref = "directive", a.directive
        elif a.dup:
            status, ref = "dup", a.dup
        elif a.skip:
            status, ref = "skip", a.skip
        else:
            sys.exit("ack needs one of --to / --directive / --dup / --skip")
        for i in a.ids:
            it = items.get(i)
            if not it:
                print(f"{i}: 没有这条报告")
                continue
            it.update(status=status, ref=ref, handled=bj_now())
            print(f"{i} -> {status} {ref}")
        save(st)
        return
    sys.exit("unknown command " + a.cmd)


if __name__ == "__main__":
    main()

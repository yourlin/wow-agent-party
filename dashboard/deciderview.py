"""Strands Decider sampling progress for the dashboard (docs/decider-plan.md).

Reads bot/decisions.jsonl and bot/deaths.jsonl (local files, no API calls), labels them with
scripts/decider_rows.build (the same rules the training rows use) and reports, per decision,
how far the data is from the phase-2 targets. Recomputed only when either file changes.
"""
import collections
import importlib.util
import os
import time
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET_ROWS = 500         # pilot (docs/decider-plan.md): 250 test + 250 calibration rows per decision
TARGET_MINOR = 50         # rows of the rare label(s) per decision; full run: 2000 / 200
RATE_HOURS = 6            # rows/hour is measured over this many recent hours
INFO = {
    "d1_danger": {"name": "D1 开打前危险度", "q": "score", "labels": ["安全", "吃力", "危险", "致命"], "minor": [2, 3],
                  "minor_name": "危险+致命"},
    "d2_retreat": {"name": "D2 战斗中撤退", "q": "noul", "labels": ["继续打", "该撤"], "minor": [1],
                   "minor_name": "该撤"},
    "d3_focus": {"name": "D3 任务选择", "q": "noul", "labels": ["没交上", "30 分钟内交"], "minor": None,
                 "minor_name": "较少的一类"},
}
_cache = {"sig": None, "val": None}


def _rows_mod():
    spec = importlib.util.spec_from_file_location("decider_rows", os.path.join(ROOT, "scripts", "decider_rows.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ep(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").timestamp()


def _sig(paths):
    out = []
    for p in paths:
        try:
            st = os.stat(p)
            out.append((st.st_mtime, st.st_size))
        except OSError:
            out.append(None)
    return tuple(out)


def collect():
    R = _rows_mod()
    sig = _sig([R.SRC, R.DEATHS, os.path.join(ROOT, "scripts", "decider_rows.py")])
    if sig == _cache["sig"] and _cache["val"] is not None:
        return _cache["val"]
    recs = R.load(R.SRC)
    rows, pending = R.build(recs, R.load(R.DEATHS))
    now = time.time()
    kinds = collections.Counter(r.get("kind") for r in recs)
    t_first = min((_ep(r["ts"]) for r in recs), default=None)
    tasks = {}
    for task in R.TASKS:
        items = rows.get(task, [])
        info = INFO[task]
        dist = collections.Counter(row["label"] for row, _ in items)
        if info["minor"] is None:
            minor = min(dist.get(0, 0), dist.get(1, 0))
        else:
            minor = sum(dist.get(i, 0) for i in info["minor"])
        ts = sorted(_ep(k["ts"]) for _, k in items)
        recent = [t for t in ts if t >= now - RATE_HOURS * 3600]
        span = min(RATE_HOURS * 3600, now - t_first) if t_first else 0
        rate = len(recent) / (span / 3600) if span >= 600 else None
        mrate = None
        if span >= 600:
            mi = set(info["minor"] or [min((0, 1), key=lambda k: dist.get(k, 0))])
            mrate = sum(1 for row, k in items if row["label"] in mi and _ep(k["ts"]) >= now - RATE_HOURS * 3600) \
                / (span / 3600)
        eta = None
        if rate:
            need = max(TARGET_ROWS - len(items), 0) / rate
            need_m = (max(TARGET_MINOR - minor, 0) / mrate) if mrate else (None if minor < TARGET_MINOR else 0)
            eta = None if need_m is None else max(need, need_m)
        # cumulative rows, one point per minute or coarser (at most 300 points), ending now
        series = {"t": [], "v": []}
        if ts:
            step = max(60, (now - ts[0]) / 300)
            i, t = 0, ts[0]
            while True:
                while i < len(ts) and ts[i] <= t:
                    i += 1
                series["t"].append(round(t))
                series["v"].append(i)
                if t >= now:
                    break
                t = min(t + step, now)
        tasks[task] = {"name": info["name"], "q": info["q"], "rows": len(items),
                       "groups": len({k["group"] for _, k in items}),
                       "labels": [[n, dist.get(i, 0)] for i, n in enumerate(info["labels"])],
                       "minor": minor, "minor_name": info["minor_name"],
                       "rate": round(rate, 1) if rate is not None else None,
                       "eta_h": round(eta, 1) if eta is not None else None, "series": series}
    val = {"targets": {"rows": TARGET_ROWS, "minor": TARGET_MINOR}, "tasks": tasks,
           "raw": {"fight": kinds.get("fight", 0), "focus": kinds.get("focus", 0), "quest": kinds.get("quest", 0),
                   "pending_focus": pending, "first": round(t_first) if t_first else None,
                   "size": sig[0][1] if sig[0] else 0},
           "rate_hours": RATE_HOURS, "built": round(now)}
    _cache.update(sig=sig, val=val)
    return val


if __name__ == "__main__":
    import json
    v = collect()
    for k, t in v["tasks"].items():
        t = {**t, "series": f"{len(t['series']['t'])} pts"}
        print(k, json.dumps(t, ensure_ascii=False))
    print(v["raw"])

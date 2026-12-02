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
    "d3_focus": {"name": "D3 任务选择", "q": "noul", "labels": ["1 小时内无进展", "1 小时内有进展"], "minor": None,
                 "minor_name": "较少的一类"},
}
_cache = {"sig": None, "val": None}

# ---- D4-D6: combat snapshots (bot/combat_decisions.jsonl, read incrementally) and LLM labels ----
CPATH = os.path.join(ROOT, "bot", "combat_decisions.jsonl")
LPATH = "/home/ec2-user/decider-work/labels/d4_llm.jsonl"
SITS = ["loose", "aoe", "cc", "low_hp", "mate_low", "normal"]
_C = {"off": 0, "ino": None}


def _sit(r):
    mobs = r.get("mobs") or []
    if any(m.get("loose") for m in mobs):
        return "loose"
    if r.get("aoe_near_me", 0) >= 3 or any((m.get("near") or 0) >= 2 for m in mobs):
        return "aoe"
    if (r.get("plan") or {}).get("cc"):
        return "cc"
    if ((r.get("me") or {}).get("hp") or 100) < 50:
        return "low_hp"
    if any((x.get("hp") or 100) < 50 for x in r.get("mates") or []):
        return "mate_low"
    return "normal"


def _creset():
    _C.update(off=0, ticks=0, fights=set(), roles=collections.Counter(), sits=collections.Counter(),
              why=collections.Counter(), casts=0, cast_err=0, errs=collections.Counter(), moves=collections.Counter(),
              loose=0, squishy_hit=0, near_aggro=0, hours=collections.Counter(), first=None, last=None)


def _cread():
    import json
    try:
        st = os.stat(CPATH)
    except OSError:
        _creset()
        return
    if _C["ino"] != st.st_ino or st.st_size < _C["off"]:
        _creset()
        _C["ino"] = st.st_ino
    with open(CPATH, "rb") as f:
        f.seek(_C["off"])
        data = f.read()
    end = data.rfind(b"\n") + 1                 # only whole lines; a half-written last line waits
    _C["off"] += end
    for ln in data[:end].splitlines():
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        me = r.get("me") or {}
        _C["ticks"] += 1
        _C["fights"].add(r.get("fight"))
        _C["roles"][f"{me.get('cls')}/{me.get('role')}"] += 1
        if r.get("mobs"):
            _C["sits"][_sit(r)] += 1
        _C["loose"] += any(m.get("loose") for m in r.get("mobs") or [])
        _C["squishy_hit"] += me.get("role") in ("healer", "ranged") and bool(me.get("hit_by"))
        mobs = r.get("mobs") or []
        _C["near_aggro"] += any(m.get("aggro_margin") is not None and m["aggro_margin"] < 0 for m in mobs)
        ts = r.get("ts") or ""
        _C["hours"][ts[:13]] += 1
        _C["first"] = _C["first"] or ts
        _C["last"] = ts
        for a in r.get("acts") or []:
            if a.get("tool") == "cast":
                _C["casts"] += 1
                _C["why"][a.get("why")] += 1
                if a.get("err"):
                    _C["cast_err"] += 1
                    _C["errs"][a["err"]] += 1
            elif a.get("tool") == "move_to":
                _C["moves"][a.get("why")] += 1


def _labels():
    import json
    out = {"n": 0, "valid": 0, "agree": 0, "compared": 0, "by_sit": {}, "abilities": collections.Counter(),
           "positions": collections.Counter(), "model": None}
    if not os.path.exists(LPATH):
        return out
    bs = collections.defaultdict(lambda: [0, 0, 0])
    for ln in open(LPATH, encoding="utf-8"):
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        out["n"] += 1
        out["model"] = r.get("model")
        if not r.get("valid"):
            continue
        out["valid"] += 1
        llm = r["llm"]
        out["abilities"][llm.get("ability")] += 1
        out["positions"][llm.get("position")] += 1
        b = bs[r.get("situation")]
        b[0] += 1
        bot = [a.get("spell") for a in r.get("bot_next") or [] if a.get("tool") == "cast" and not a.get("err")]
        if r.get("bot_next") is not None:
            pick = bot[0] if bot else "Auto attack"
            same = pick == llm.get("ability")
            out["compared"] += 1
            out["agree"] += same
            b[1] += 1
            b[2] += same
    out["by_sit"] = {k: {"n": v[0], "cmp": v[1], "agree": v[2]} for k, v in bs.items()}
    out["abilities"] = out["abilities"].most_common(8)
    out["positions"] = out["positions"].most_common()
    return out


def _combat(recs):
    try:
        if "ticks" not in _C:
            _creset()
        _cread()
        pulls = [r for r in recs if r.get("kind") == "fight" and (r.get("snap") or {}).get("pull")]
        ma = collections.Counter(min((r.get("outcome") or {}).get("max_attackers") or 0, 4) for r in pulls)
        hrs = sorted(_C["hours"].items())[-24:]
        return {"ticks": _C["ticks"], "fights": len(_C["fights"]), "first": _C["first"], "last": _C["last"],
                "roles": _C["roles"].most_common(), "sits": [[s, _C["sits"].get(s, 0)] for s in SITS],
                "why": _C["why"].most_common(10), "casts": _C["casts"], "cast_err": _C["cast_err"],
                "errs": _C["errs"].most_common(4), "moves": _C["moves"].most_common(6),
                "loose": _C["loose"], "squishy_hit": _C["squishy_hit"], "near_aggro": _C["near_aggro"],
                "hours": hrs, "size": _C["off"],
                "pulls": {"n": len(pulls), "dist": [[k, ma.get(k, 0)] for k in range(5)]},
                "labels": _labels()}
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {str(e)[:120]}"}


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


def _shadow(recs):
    """Shadow mode of the bot/dtree.py trees: what they flagged vs what the fight really did."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    R = _rows_mod()
    d1 = {"n": 0, "flag": 0, "flag_bad": 0, "bad": 0, "bad_flag": 0, "died": 0, "died_flag": 0, "since": None,
          "thr": None, "model": None}
    d2 = {"n": 0, "flag": 0, "flag_died": 0, "died": 0, "died_flag": 0, "thr": None}
    for r in recs:
        if r.get("kind") != "fight":
            continue
        sh = (r.get("snap") or {}).get("shadow")
        o = r.get("outcome") or {}
        if sh and not o.get("unreachable") and o.get("engaged"):
            lv = R.danger_level(o)
            bad = lv in (2, 3)
            d1["n"] += 1
            d1["since"] = d1["since"] or r["ts"]
            d1["thr"], d1["model"] = sh.get("d1_thr"), sh.get("model")
            d1["flag"] += bool(sh.get("d1_flag"))
            d1["bad"] += bad
            d1["flag_bad"] += bool(sh.get("d1_flag")) and bad
            d1["bad_flag"] += bad and bool(sh.get("d1_flag"))
            d1["died"] += bool(o.get("died"))
            d1["died_flag"] += bool(o.get("died")) and bool(sh.get("d1_flag"))
        for s in r.get("d2_shadow") or []:
            died = bool(o.get("died"))
            d2["n"] += 1
            d2["thr"] = s.get("thr")
            d2["flag"] += bool(s.get("flag"))
            d2["flag_died"] += bool(s.get("flag")) and died
            d2["died"] += died
            d2["died_flag"] += died and bool(s.get("flag"))
    return {"d1": d1, "d2": d2}


def collect():
    R = _rows_mod()
    sig = _sig([R.SRC, R.DEATHS, os.path.join(ROOT, "scripts", "decider_rows.py"), CPATH, LPATH])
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
           "combat": _combat(recs), "shadow": _shadow(recs),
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

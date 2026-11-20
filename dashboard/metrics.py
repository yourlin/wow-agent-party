"""Read-only access to metrics/metrics.db (written by metrics/recorder.py) for the 趋势 tab.

Opens the DB with mode=ro, last `hours` of data, ≤ MAX_PTS points per series.
Optional tables (fights / heals) are summarised generically when they exist.
"""
import os
import sqlite3
import time
from datetime import datetime

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "metrics", "metrics.db")
MAX_PTS = 300
CHAR_FIELDS = ("total_xp", "level", "money", "ilvl", "deaths", "score")


def _ep(ts):
    try:
        return datetime.strptime(ts[:19], "%Y-%m-%d %H:%M:%S").timestamp()
    except Exception:  # noqa: BLE001
        return None


def _down(rows, t0, t1):
    """rows sorted [(t, ...)] -> last row per bucket, ≤ MAX_PTS buckets."""
    if len(rows) <= MAX_PTS:
        return rows
    w = max(1.0, (t1 - t0) / MAX_PTS)
    out, last_b = [], None
    for r in rows:
        b = int((r[0] - t0) // w)
        if b == last_b:
            out[-1] = r
        else:
            out.append(r)
            last_b = b
    return out


def _tables(con):
    return {r[0] for r in con.execute("select name from sqlite_master where type='table'")}


def _summ_optional(con, table):
    """Per-character totals of numeric columns of an optional table (fights/heals)."""
    cols = [r[1] for r in con.execute(f"pragma table_info({table})")]
    if "name" not in cols:
        return None
    since = datetime.fromtimestamp(time.time() - 86400).strftime("%Y-%m-%d %H:%M:%S")
    where = " where ts >= ?" if "ts" in cols else ""
    rows = con.execute(f"select * from {table}{where}", (since,) if where else ()).fetchall()
    skip = {"ts", "name", "cls", "level", "zone", "raw", "id", "target", "targets", "attackers", "cause"}
    num = [c for i, c in enumerate(cols) if c not in skip
           and rows and all(isinstance(r[i], (int, float)) or r[i] is None for r in rows[:50])]
    agg = {}
    ni = cols.index("name")
    for r in rows:
        a = agg.setdefault(r[ni], {"n": 0})
        a["n"] += 1
        for c in num:
            v = r[cols.index(c)]
            if v is not None:
                a.setdefault(c, []).append(v)
    out = {}
    for name, a in agg.items():
        d = {"次数": a["n"]}
        for c in num:
            vs = a.get(c) or []
            if not vs:
                continue
            # rates (dps/hps/pct) are averaged, amounts are summed
            d[c] = round(sum(vs) / len(vs), 1) if any(k in c.lower() for k in ("ps", "pct", "rate", "avg")) else round(sum(vs))
        out[name] = d
    return {"cols": ["次数"] + num, "rows": out, "count": len(rows)}


KNOWN = {   # table -> [(label, SQL aggregate)] ; used when all referenced columns exist
    "fights": [("战斗", "count(*)", ()), ("击杀", "sum(killed)", ("killed",)),
               ("估算伤害", "round(sum(dmg_est))", ("dmg_est",)),
               ("DPS", "round(sum(dmg_est)/nullif(sum(coalesce(combat_dur,dur)),0),1)", ("dmg_est", "dur")),
               ("承伤", "sum(dmg_taken)", ("dmg_taken",)),
               ("平均失血%", "round(avg(hp_lost_pct),1)", ("hp_lost_pct",))],
    "heals": [("次数", "count(*)", ()), ("总治疗", "sum(heal)", ("heal",)),
              ("有效", "sum(effective)", ("effective",)), ("过量", "sum(overheal)", ("overheal",)),
              ("过量%", "round(100.0*sum(overheal)/nullif(sum(heal),0),1)", ("overheal", "heal"))],
}


def _summ_known(con, table):
    cols = {r[1] for r in con.execute(f"pragma table_info({table})")}
    spec = [(lab, ex) for lab, ex, need in KNOWN[table] if set(need) <= cols]
    if "name" not in cols or len(spec) < 2:
        return None
    since = datetime.fromtimestamp(time.time() - 86400).strftime("%Y-%m-%d %H:%M:%S")
    where = " where ts >= ?" if "ts" in cols else ""
    q = f"select name, {', '.join(ex for _, ex in spec)} from {table}{where} group by name"
    rows = con.execute(q, (since,) if where else ()).fetchall()
    return {"cols": [lab for lab, _ in spec], "rows": {r[0]: dict(zip([l for l, _ in spec], r[1:])) for r in rows},
            "count": sum((r[1] or 0) for r in rows)}


def load(hours=24):
    if not os.path.exists(DB):
        return None
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=2)
    except sqlite3.Error:
        return None
    try:
        now = time.time()
        since = datetime.fromtimestamp(now - hours * 3600).strftime("%Y-%m-%d %H:%M:%S")
        tabs = _tables(con)
        chars, cls = {}, {}
        t_min = now
        if "char_samples" in tabs:
            for ts, name, c, *vals in con.execute(
                    f"select ts, name, cls, {', '.join(CHAR_FIELDS)} from char_samples where ts >= ? order by ts", (since,)):
                t = _ep(ts)
                if t is None:
                    continue
                t_min = min(t_min, t)
                chars.setdefault(name, []).append((t, *vals))
                cls[name] = c
        t0 = t_min
        series = {}
        for name, rows in chars.items():
            rows = _down(rows, t0, now)
            series[name] = {"cls": cls.get(name), "t": [round(r[0]) for r in rows]}
            for i, f in enumerate(CHAR_FIELDS):
                series[name][f] = [r[i + 1] for r in rows]
        tok = None
        if "token_samples" in tabs:
            rows = [(_ep(r[0]), *r[1:]) for r in con.execute(
                "select ts, input, output, cache_create, cache_read, total from token_samples where ts >= ? order by ts", (since,))]
            rows = [r for r in rows if r[0]]
            if rows:
                t0 = min(t0, rows[0][0])
                d = _down(rows, rows[0][0], now)
                rate = []
                for i, r in enumerate(d):   # per-hour rate over a ≥5-minute look-back
                    j = i
                    while j > 0 and r[0] - d[j][0] < 300:
                        j -= 1
                    dt = r[0] - d[j][0]
                    rate.append(round((r[5] - d[j][5]) * 3600 / dt) if dt > 0 and r[5] >= d[j][5] else None)
                last = rows[-1]
                tok = {"t": [round(r[0]) for r in d], "total": [r[5] for r in d], "rate": rate,
                       "last": {"input": last[1], "output": last[2], "cache_create": last[3],
                                "cache_read": last[4], "total": last[5]}}
        credits = None
        if "credit_events" in tabs:
            base = con.execute("select coalesce(sum(credits),0) from credit_events where ts < ? and src in ('cron','sub')", (since,)).fetchone()[0]
            ev = [(_ep(r[0]), r[1], r[2]) for r in con.execute(
                "select ts, src, credits from credit_events where ts >= ? and src in ('cron','sub') order by ts", (since,))]
            ev = [e for e in ev if e[0]]
            cum, by = base, {}
            pts = [(t0, base)]
            for t, src, c in ev:
                cum += c
                by[src] = by.get(src, 0) + c
                pts.append((t, cum))
            pts.append((now, cum))
            d = _down(pts, t0, now)
            rate = []
            for i, r in enumerate(d):   # per-hour rate over a ≥30-minute look-back (turns are bursty)
                j = i
                while j > 0 and r[0] - d[j][0] < 1800:
                    j -= 1
                dt = r[0] - d[j][0]
                rate.append(round((r[1] - d[j][1]) * 3600 / dt, 2) if dt > 0 else None)
            hour = sum(c for t, _, c in ev if t >= now - 3600)
            credits = {"t": [round(r[0]) for r in d], "total": [round(r[1], 2) for r in d], "rate": rate,
                       "last": {"total": round(cum, 2), "window": round(cum - base, 2), "hour": round(hour, 2),
                                "turns": len(ev), "by": {k: round(v, 2) for k, v in by.items()}}}
        deaths = []
        if "deaths" in tabs:
            deaths = [{"ts": r[0], "t": _ep(r[0]), "name": r[1], "cls": r[2], "lv": r[3], "zone": r[4],
                       "cause": r[5], "att": r[6]}
                      for r in con.execute("select ts, name, cls, level, zone, cause, attackers from deaths "
                                           "order by ts desc limit 40")]
        extra = {}
        for t in ("fights", "heals"):
            if t in tabs:
                try:
                    extra[t] = _summ_known(con, t) or _summ_optional(con, t)
                except sqlite3.Error:
                    pass
        ledger = None
        if "ledger" in tabs:
            rows = [(_ep(r[0]), r[1], r[2], r[3]) for r in con.execute(
                "select ts, name, delta, cat from ledger where ts >= ? order by ts", (since,))]
            rows = [r for r in rows if r[0]]
            cin = cout = 0
            pts = [(t0, 0, 0)]
            per, cats = {}, {}
            for t, name, d, cat in rows:
                if d > 0:
                    cin += d
                else:
                    cout += -d
                pts.append((t, cin, cout))
                p = per.setdefault(name, {"in": 0, "out": 0, "cats": {}})
                p["in" if d > 0 else "out"] += abs(d)
                c = p["cats"].setdefault(cat or "其他", [0, 0])
                c[0 if d > 0 else 1] += abs(d)
                cats.setdefault(cat or "其他", [0, 0])[0 if d > 0 else 1] += abs(d)
            pts.append((now, cin, cout))
            pts = _down(pts, t0, now)
            ledger = {"t": [round(p[0]) for p in pts], "income": [p[1] for p in pts], "spend": [p[2] for p in pts],
                      "per": per, "cats": cats, "n": len(rows),
                      "recent": [{"ts": r[0], "name": r[1], "d": r[2], "cat": r[3]} for r in con.execute(
                          "select ts, name, delta, cat from ledger order by ts desc limit 30")]}
        return {"t0": round(t0), "t1": round(now), "hours": hours, "chars": series, "tokens": tok, "credits": credits,
                "deaths": deaths, "extra": extra, "ledger": ledger}
    except sqlite3.Error as e:
        return {"error": str(e)[:120]}
    finally:
        con.close()

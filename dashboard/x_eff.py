"""Efficiency tab (效率): per character, per party and for everyone, over the last 1 h, the last 6 h,
today and yesterday (Beijing calendar days). Ported from the portal's efficiency table
(wowwebapps core/efficiency.py), re-implemented on our own local data, all read-only:

  metrics/metrics.db  char_samples  XP (total_xp), level-ups, money, online minutes (a sample = logged in)
                      fights        kills, fights, party vs solo (participants), combat minutes
                      deaths        deaths
                      ledger        copper earned / spent (mail and money between our characters left out)
  bot/run.log         quests turned in ("交任务 [..] → ..: {.. 'ok': True"), time split, stuck minutes

The time split, stuck time and the party / solo split follow bot/telemetry_report.py (slot_counters),
done per minute instead of per 15-minute slot: an online minute is combat when a fight overlaps it,
otherwise the strongest kind of its log lines (combat > waiting > travel), carried forward until the
next line for at most 3 minutes (or the travel ETA the line announced), otherwise "other". Party vs solo:
solo time = online time x (solo fights' combat time / all combat time), solo XP = XP x solo kills / kills.
Those are estimates; XP, levels, kills, deaths, gold and quests are counted from records.

Recomputed at most once a minute and only when one of the source files changed.
"""
import bisect
import datetime as dt
import os
import re
import sqlite3
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "metrics", "metrics.db")
RUNLOG = os.path.join(ROOT, "bot", "run.log")
CST = dt.timezone(dt.timedelta(hours=8))
NAMES = {1: "Linyeshone", 2: "Linyeshtwo", 3: "Linyeshthree", 4: "Linyeshfour", 5: "Linyeshfive"}
CLASSES = {1: "paladin", 2: "warrior", 3: "rogue", 4: "priest", 5: "mage"}
PARTY = {"Linyeshone": "A", "Linyeshthree": "A", "Linyeshfour": "A", "Linyeshtwo": "B", "Linyeshfive": "B"}


def _party_map():
    """用户 2026-11-21「效率 tab 应该只有一个小队了」：按 bot/roster.json 的实际编成（合队后 5 人都在 A），读不到才用默认"""
    try:
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot"))
        import roster as _R
        out = {}
        for k, ns in _R.parties().items():
            for n in ns:
                out[_R.CHARS[n][0] if isinstance(n, int) else n] = k
        return out or PARTY
    except Exception:   # noqa: BLE001
        return PARTY
WINDOWS = ("1h", "6h", "12h", "24h", "today", "yesterday")   # 用户 2026-11-22：加最近 12 / 24 小时
SPARK_BINS = 12
SPARK_STEP_1H = 300      # 趋势柱：1 小时窗口每 5 分钟一根，其他窗口每个整点小时一根
MAX_LOG_BYTES = 40_000_000

# the same rules as bot/telemetry_report.py
NOT_EARNED = ("收邮件", "邮费/寄钱", "交易", "凑钱给队友")
_STUCK = re.compile(r"走不动|卡在|stuck", re.I)
_WAIT = re.compile(r"休息|吃|喝|等待|\[绷带\]|回血|回蓝|复活")
_FIGHT_LINE = re.compile(r"集火|战斗|协助|攻击|击杀|治疗|打断|控制")
_TRAVEL = re.compile(r"前往|赶路|\[nav\]|探索|路线|飞到|去 \(|全队去|离队长")
_ETA = re.compile(r"预计 (?:(\d+) 分 )?(\d+) 秒")
CARRY_MIN = 3
_HEAD = re.compile(r"\[(\d\d):(\d\d):(\d\d)\]\[a(\d)\] ")
_QUEST = re.compile(r"^交任务 \[.*?\] → .*'ok': True")
_QID = re.compile(r"\{'id': (\d+)")

_cache = {"t": 0.0, "key": None, "out": None}


def _ep(s):
    try:
        return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=CST).timestamp()
    except (TypeError, ValueError):
        return None


def _local(ts):
    return dt.datetime.fromtimestamp(ts, CST).strftime("%Y-%m-%d %H:%M:%S")


def _midnight(now):
    d = dt.datetime.fromtimestamp(now, CST).replace(hour=0, minute=0, second=0, microsecond=0)
    return d.timestamp()


def _log_lines(since, now):
    """[(epoch, agent n, msg)] for run.log lines at or after `since`. Lines carry only a time of day:
    the last line is dated by the file's mtime, and walking back, a jump forward of more than 6 hours
    means the previous day."""
    try:
        size = os.path.getsize(RUNLOG)
        mtime = os.path.getmtime(RUNLOG)
        with open(RUNLOG, "rb") as f:
            f.seek(max(0, size - MAX_LOG_BYTES))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    items = []                                     # (seconds of day, n, msg) in file order
    for ln in text.splitlines():
        hs = list(_HEAD.finditer(ln))
        for i, m in enumerate(hs):              # two writers can end up on one line
            end = hs[i + 1].start() if i + 1 < len(hs) else len(ln)
            sod = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
            items.append((sod, int(m.group(4)), ln[m.end():end].strip()))
    if not items:
        return []
    day = _midnight(mtime)
    if items[-1][0] > (mtime - day) + 120:          # the last line is from before midnight
        day -= 86400
    out, later, first = [], None, None
    for sod, n, msg in reversed(items):
        if later is not None and sod - later > 6 * 3600:
            day -= 86400
        later = sod
        t = day + sod
        if t < since:
            break
        first = t
        if t <= now + 60:
            out.append((t, n, msg))
    else:                                          # reached the start of the file: the log begins here
        _cache["log_from"] = first if size <= MAX_LOG_BYTES else None
    out.reverse()
    return out


def _rows(db, sql, args):
    try:
        return db.execute(sql, args).fetchall()
    except sqlite3.Error:
        return []


def _load(t_start, now):
    """Per character: sorted event lists since t_start (minus a margin)."""
    lo = _local(t_start - 1800)
    per = {nm: {"samples": [], "fights": [], "ledger": [], "deaths": [], "lines": [], "quests": []}
           for nm in NAMES.values()}
    try:
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
    except sqlite3.Error:
        db = None
    if db is not None:
        try:
            for ts, nm, lvl, txp, money in _rows(db, "SELECT ts,name,level,total_xp,money FROM char_samples "
                                                     "WHERE ts>=? ORDER BY ts", (lo,)):
                t = _ep(ts)
                if nm in per and t is not None:
                    per[nm]["samples"].append((t, int(lvl or 0), int(txp or 0), int(money or 0)))
            for ts, nm, cdur, dur, killed, parts in _rows(
                    db, "SELECT ts,name,combat_dur,dur,killed,participants FROM fights WHERE ts>=? ORDER BY ts", (lo,)):
                t = _ep(ts)
                if nm in per and t is not None:
                    per[nm]["fights"].append((t, float(cdur or dur or 0), bool(killed), int(parts or 1)))
            for ts, nm, delta, cat in _rows(db, "SELECT ts,name,delta,cat FROM ledger WHERE ts>=? ORDER BY ts", (lo,)):
                t = _ep(ts)
                if nm in per and t is not None and delta and cat not in NOT_EARNED:
                    per[nm]["ledger"].append((t, int(delta)))
            for ts, nm in _rows(db, "SELECT ts,name FROM deaths WHERE ts>=? ORDER BY ts", (lo,)):
                t = _ep(ts)
                if nm in per and t is not None:
                    per[nm]["deaths"].append(t)
        finally:
            db.close()
    seen = set()
    for t, n, msg in _log_lines(t_start - 1800, now):
        nm = NAMES.get(n)
        if not nm:
            continue
        per[nm]["lines"].append((t, msg))
        if _QUEST.match(msg):
            q = _QID.search(msg)
            k = (nm, q.group(1) if q else msg[:60], int(t) // 60)
            if k not in seen:                      # the same hand-in logged twice in one minute
                seen.add(k)
                per[nm]["quests"].append(t)
    return per


def _minutes(ev, m0, m1):
    """minute index -> (kind, stuck) for the online minutes in [m0, m1) (minute numbers since epoch)."""
    online = {int(t) // 60 for t, *_ in ev["samples"]} | {int(t) // 60 for t, _ in ev["lines"]}
    fight_min = set()
    for end, length, *_ in ev["fights"]:
        fight_min.update(range(int(end - length) // 60, int(end) // 60 + 1))
    rank = {"combat": 3, "wait": 2, "travel": 1}
    cls, carry, stuck = {}, {}, set()
    for t, msg in ev["lines"]:
        m = int(t) // 60
        if _STUCK.search(msg):
            stuck.add(m)
        kind = "combat" if _FIGHT_LINE.search(msg) else "wait" if _WAIT.search(msg) else \
            "travel" if _TRAVEL.search(msg) else None
        if kind and rank[kind] > rank.get(cls.get(m), 0):
            cls[m] = kind
            eta = _ETA.search(msg) if kind == "travel" else None
            carry[m] = -(-(int(eta.group(1) or 0) * 60 + int(eta.group(2))) // 60) if eta else CARRY_MIN
    out, last = {}, None
    for m in range(m0, m1):
        if m in cls:
            last = (m, cls[m], carry[m])
            kind = cls[m]
        elif last and m - last[0] <= last[2]:
            kind = last[1]
        else:
            kind = "other"
        if m in online:
            out[m] = ("combat" if m in fight_min else kind, m in stuck)
    return out


def _at(samples, ts, t):
    """(level, total_xp, money) of the last sample at or before t, or the first one after it."""
    i = bisect.bisect_right(ts, t) - 1
    return samples[max(i, 0)] if samples else None


def _window(ev, mins, t0, t1):
    s, ts = ev["samples"], [x[0] for x in ev["samples"]]
    inside = [x for x in s if t0 <= x[0] <= t1]
    if not inside:
        return None
    a, b = _at(s, ts, t0), inside[-1]
    if a[0] > t0:
        a = inside[0]
    xp = max(0, b[2] - a[2])
    ms = [mins[m] for m in range(int(t0) // 60, int(t1) // 60 + 1) if m in mins]
    online = len(ms) * 60
    split = {"combat": 0, "wait": 0, "travel": 0, "other": 0}
    for kind, _ in ms:
        split[kind] += 60
    stuck = sum(60 for _, st in ms if st)
    fights = [f for f in ev["fights"] if t0 <= f[0] < t1]
    kills = sum(1 for f in fights if f[2])
    solo_kills = sum(1 for f in fights if f[2] and f[3] <= 1)
    all_dur = sum(f[1] for f in fights)
    solo_dur = sum(f[1] for f in fights if f[3] <= 1)
    n_solo = sum(1 for f in fights if f[3] <= 1)
    solo_share = solo_kills / kills if kills else (n_solo / len(fights) if fights else 0)
    solo_s = round(online * solo_dur / all_dur) if all_dur else 0
    earned = sum(d for t, d in ev["ledger"] if t0 <= t < t1 and d > 0)
    spent = -sum(d for t, d in ev["ledger"] if t0 <= t < t1 and d < 0)
    spark = []
    step = SPARK_STEP_1H if t1 - t0 <= 3600 + 60 else 3600
    p = (t0 // step) * step                        # 对齐整点（1 小时窗口按 5 分钟对齐）
    while p < t1:
        q = p + step
        a0, a1 = max(p, t0), min(q, t1)
        on = sum(60 for m in range(int(a0) // 60, int(a1) // 60) if m in mins)
        x0, x1 = _at(s, ts, a0), _at(s, ts, a1)
        spark.append(round(max(0, x1[2] - x0[2]) * 3600 / on) if on >= 120 and x1[0] >= a0 else 0)
        p = q
    return {"online": online, "xp": xp, "xp_party": round(xp * (1 - solo_share)), "xp_solo": round(xp * solo_share),
            "party_s": online - solo_s, "solo_s": solo_s, "levels": max(0, b[1] - a[1]),
            "quests": sum(1 for t in ev["quests"] if t0 <= t < t1),
            "kills": kills, "fights": len(fights), "fights_solo": n_solo,
            "deaths": sum(1 for t in ev["deaths"] if t0 <= t < t1),
            "earned": earned, "spent": spent, "money": b[3] - a[3], "stuck": stuck,
            "split": [split["combat"], split["wait"], split["travel"], split["other"]], "spark": spark}


def _compute(data, now):
    mid = _midnight(now)
    bounds = {"1h": (now - 3600, now), "6h": (now - 6 * 3600, now), "12h": (now - 12 * 3600, now),
              "24h": (now - 24 * 3600, now), "today": (mid, now),
              "yesterday": (mid - 86400, mid)}
    start = min(b[0] for b in bounds.values())
    _cache["log_from"] = None
    per = _load(start, now)
    chars = []
    for n, nm in NAMES.items():
        a = (data or {}).get(n) or (data or {}).get(str(n)) or {}
        name = a.get("name") or nm
        ev = per.get(name) or per[nm]
        mins = _minutes(ev, int(start) // 60 - 30, int(now) // 60 + 1)
        chars.append({"n": n, "name": name, "cls": a.get("class") or CLASSES[n], "party": _party_map().get(name, "?"),
                      "w": {w: _window(ev, mins, *bounds[w]) for w in WINDOWS}})
    def _step(a, b):
        return SPARK_STEP_1H if b - a <= 3600 + 60 else 3600

    return {"now": round(now), "bounds": {w: [round(a), round(b)] for w, (a, b) in bounds.items()},
            "spark_step": {w: _step(a, b) for w, (a, b) in bounds.items()},
            "spark_from": {w: round((a // _step(a, b)) * _step(a, b)) for w, (a, b) in bounds.items()},
            "windows": list(WINDOWS), "spark_bins": SPARK_BINS, "chars": chars,
            "log_from": round(_cache["log_from"]) if _cache.get("log_from") else None}


def _key():
    out = []
    for p in (DB, DB + "-wal", RUNLOG):
        try:
            st = os.stat(p)
            out.append((st.st_mtime, st.st_size))
        except OSError:
            out.append(None)
    return tuple(out)


def collect(data):
    now = time.time()
    c = _cache
    if c["out"] is not None and now - c["t"] < 60:
        return c["out"]
    key = _key()
    # unchanged sources: still recompute when the day turns or the 1 h / 6 h windows have moved a lot
    if c["out"] is not None and key == c["key"] and now - c["t"] < 300 and _midnight(now) == _midnight(c["t"]):
        return c["out"]
    try:
        out = _compute(data, now)
    except Exception as e:  # noqa: BLE001 - never break the page
        out = c["out"] or {"error": f"{type(e).__name__}: {str(e)[:160]}"}
    c.update(t=now, key=key, out=out)
    return out


if __name__ == "__main__":
    import json
    import sys
    t = time.time()
    r = collect({})
    print(f"{time.time() - t:.2f}s, {len(json.dumps(r))} bytes", file=sys.stderr)
    print(json.dumps(r, ensure_ascii=False)[:3000])

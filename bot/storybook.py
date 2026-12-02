"""Adventure storybook (绘本) for the attendee portal, sent with the cmangos-mcp `report_storybook` tool.

Runs inside bot/telemetry_report.py (wow-telemetry.service): every loop (45 s) it samples where each
character is (dashboard/state.json) and which quests it turned in; every POST_EVERY seconds it builds
today's book for each character from those samples plus metrics.db (kills, deaths) and sends only the
chapters that changed. One MCP token = one character, so each character writes and sends its own book
(the portal shows it only to that player). Text and numbers only: no tokens, logs or memory files.

  one book per UTC day (the server accepts today or up to 3 days back)
  chapter = one character level ("L17"); scene = a stretch in one zone (new one after a 20-minute gap
            or 45 minutes), with its route (<= 48 points), kills, deaths, turned-in quests, a caption
  key     stable ids (L<level>, s<t0>) so a resent chapter / scene replaces the old one

    python3 bot/storybook.py --print 1    # build character 1's book from the samples, send nothing
    python3 bot/storybook.py --post 1     # send it now
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import sqlite3
import sys
import time

BOT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BOT)
sys.path.insert(0, BOT)

DIR = os.path.join(BOT, ".storybook")
STATE = os.path.join(DIR, "state.json")
NAMES = {1: "Linyeshone", 2: "Linyeshtwo", 3: "Linyeshthree", 4: "Linyeshfour", 5: "Linyeshfive"}
CST = dt.timezone(dt.timedelta(hours=8))          # metrics.db / deaths times are Beijing time
POST_EVERY = 1800            # a character's book is rebuilt and sent at most this often
MIN_MOVE = 6.0               # yards: a sample is stored when the character moved this far,
KEEP_EVERY = 300             # ...or changed zone / level, or 5 minutes passed
PAUSE_S = 20 * 60            # a gap this long starts a new scene
SCENE_MAX_S = 45 * 60        # so does a scene this long
ROUTE_MAX = 48               # the server allows 64 points
MAX_CALL_BYTES = 55_000      # the server allows 64 KB per call
KEEP_DAYS = 4
STALE_S = 150                # dashboard/state.json older than this is not sampled


def _utc_day(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d")


def _day_range(day):
    d = dt.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
    return d, d + 86400


def _bj_ts(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=CST).timestamp()


def _bj_str(t):
    return dt.datetime.fromtimestamp(t, CST).strftime("%Y-%m-%d %H:%M:%S")


def _part(t):
    h = dt.datetime.fromtimestamp(t, CST).hour
    for lim, name in ((5, "深夜"), (9, "清晨"), (12, "上午"), (14, "中午"), (18, "下午"), (20, "傍晚")):
        if h < lim:
            return name
    return "晚上"


# ---------------------------------------------------------------- the character's own words
STORY_DIR = os.path.join(ROOT, "agents")       # agents/<name>/story/<day>.json written by the role agent
MAX_TEXT = 600


def _story_path(name, day):
    return os.path.join(STORY_DIR, name, "story", f"{day}.json")


def overrides(name, day):
    """{chapter key: text} the character's role agent wrote for that day (voiced chapter texts)."""
    try:
        with open(_story_path(name, day), encoding="utf-8") as f:
            ch = (json.load(f) or {}).get("chapters") or {}
    except (OSError, ValueError, AttributeError):
        return {}
    return {str(k): str(v)[:MAX_TEXT] for k, v in ch.items() if isinstance(v, str) and v.strip()}


def pending_day(n, now=None):
    """The day whose chapter texts the role agent should write now: yesterday (UTC, a finished book), once,
    when it has chapters and no story file yet. None when there is nothing to write."""
    now = now or time.time()
    name = NAMES[n]
    day = _utc_day(now - 86400)
    if os.path.exists(_story_path(name, day)):
        return None
    t0, t1 = _day_range(day)
    return day if _read(name, "pos", t0, t1) else None


# ---------------------------------------------------------------- state / samples
def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(path, obj):
    os.makedirs(DIR, mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


def _append(name, kind, rec):
    os.makedirs(DIR, mode=0o700, exist_ok=True)
    with open(os.path.join(DIR, f"{name}.{kind}.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _read(name, kind, t0, t1):
    out = []
    try:
        with open(os.path.join(DIR, f"{name}.{kind}.jsonl"), encoding="utf-8") as f:
            for ln in f:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if t0 <= r.get("t", 0) < t1:
                    out.append(r)
    except OSError:
        pass
    return out


def _prune(now):
    """Drop sample lines older than KEEP_DAYS (the portal keeps books 14 days; we only rebuild recent days)."""
    for n, name in NAMES.items():
        for kind in ("pos", "quest"):
            path = os.path.join(DIR, f"{name}.{kind}.jsonl")
            try:
                with open(path, encoding="utf-8") as f:
                    lines = f.readlines()
            except OSError:
                continue
            keep = []
            for ln in lines:
                try:
                    if json.loads(ln).get("t", 0) >= now - KEEP_DAYS * 86400:
                        keep.append(ln)
                except ValueError:
                    pass
            if len(keep) != len(lines):
                tmp = path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    f.writelines(keep)
                os.replace(tmp, path)


def sample(game, updated, now, st):
    """Record each character's position (thinned) and the quests it turned in since the last sample."""
    if updated is not None and now - updated > STALE_S:
        return
    last = st.setdefault("last", {})
    snap = st.setdefault("quests", {})
    for n, name in NAMES.items():
        a = game.get(str(n)) or {}
        s = a.get("status") or {}
        pos = s.get("pos") or {}
        if not a.get("ok") or "x" not in pos or s.get("map") is None:
            continue
        rec = {"t": int(now), "x": round(pos["x"], 1), "y": round(pos["y"], 1), "map": int(s["map"]),
               "zone": (s.get("zone") or "")[:40], "lv": int(s.get("level_num") or 1)}
        prev = last.get(name)
        moved = prev is None or ((rec["x"] - prev["x"]) ** 2 + (rec["y"] - prev["y"]) ** 2) ** 0.5 >= MIN_MOVE
        if prev is None or moved or rec["zone"] != prev["zone"] or rec["lv"] != prev["lv"] \
                or rec["map"] != prev["map"] or rec["t"] - prev["t"] >= KEEP_EVERY:
            _append(name, "pos", rec)
            last[name] = rec
        # quests: one that was "complete" in the log and is gone now was turned in (an abandoned one was not complete)
        ql = a.get("quests")
        if isinstance(ql, list) and ql:                      # an empty list is probably a failed read
            cur = {str(q.get("id")): (q.get("status"), q.get("title")) for q in ql if isinstance(q, dict)}
            for qid, (status, title) in (snap.get(name) or {}).items():
                if status == "complete" and qid not in cur:
                    _append(name, "quest", {"t": int(now), "id": int(qid), "title": (title or "")[:60],
                                            "x": rec["x"], "y": rec["y"]})
            snap[name] = {k: list(v) for k, v in cur.items()}


# ---------------------------------------------------------------- building a book
def _thin(pts, k):
    if len(pts) <= k:
        return pts
    step = (len(pts) - 1) / (k - 1)
    return [pts[round(i * step)] for i in range(k)]


def _scenes(samples):
    out, cur = [], None
    for r in samples:
        new = cur is None or r["zone"] != cur["zone"] or r["lv"] != cur["lv"] or r["map"] != cur["map"] \
            or r["t"] - cur["t1"] > PAUSE_S or r["t"] - cur["t0"] > SCENE_MAX_S
        if new:
            cur = {"t0": r["t"], "t1": r["t"], "zone": r["zone"], "map": r["map"], "lv": r["lv"], "pts": []}
            out.append(cur)
        cur["t1"] = r["t"]
        cur["pts"].append([r["x"], r["y"]])
    return out


def _caption(sc, kills, deaths, quests, levelup):
    bits = [f"{_part(sc['t0'])}，我在 {sc['zone'] or '野外'} 待了 {sc['minutes']} 分钟"]
    if kills:
        bits.append(f"打倒了 {kills} 只怪")
    if deaths:
        killer = deaths[0].get("killer")
        bits.append(f"被 {killer} 放倒了" if killer else "倒下了一次")
    if quests:
        bits.append("交了任务《" + "》《".join(q["title"] for q in quests[:2]) + "》")
    if levelup:
        bits.append(f"升到了 {sc['lv']} 级")
    return "，".join(bits)[:200]


def build_book(n, day, db, facts=False):
    """The day's book of character n: {"title", "chapters": [...]} or None when nothing was sampled.
    facts=True keeps each chapter's figures under "facts" (for the role agent that writes the text; never sent)."""
    name = NAMES[n]
    t0, t1 = _day_range(day)
    samples = _read(name, "pos", t0, t1)
    if not samples:
        return None
    quests_all = _read(name, "quest", t0, t1)
    # kills and deaths from metrics.db (Beijing-time strings)
    kills_t = [round(_bj_ts(ts)) for (ts,) in db.execute(
        "SELECT ts FROM fights WHERE name=? AND killed=1 AND ts>=? AND ts<?", (name, _bj_str(t0), _bj_str(t1)))]
    deaths_all = []
    for ts, cause, att, raw in db.execute(
            "SELECT ts, cause, attackers, raw FROM deaths WHERE name=? AND ts>=? AND ts<?",
            (name, _bj_str(t0), _bj_str(t1))):
        d = {"ts": round(_bj_ts(ts)), "killer": ""}
        try:
            names = json.loads(att) if isinstance(att, str) and att.startswith("[") else [att]
            d["killer"] = str(names[0])[:48] if names and names[0] else ""
        except (ValueError, TypeError):
            d["killer"] = str(att or "")[:48]
        try:
            r = json.loads(raw or "{}")
            if isinstance(r.get("pos"), list) and len(r["pos"]) >= 2:
                d["x"], d["y"] = round(float(r["pos"][0]), 1), round(float(r["pos"][1]), 1)
        except (ValueError, TypeError):
            pass
        deaths_all.append(d)
    scenes = _scenes(samples)
    chapters, prev_lv = {}, None
    for sc in scenes:
        lo, hi = sc["t0"], sc["t1"] + KEEP_EVERY          # a sample stands for the next few minutes
        sc["minutes"] = max(1, round((sc["t1"] - sc["t0"]) / 60))
        k = sum(1 for t in kills_t if lo <= t < hi)
        ds = [d for d in deaths_all if lo <= d["ts"] < hi]
        qs = [q for q in quests_all if lo <= q["t"] < hi]
        levelup = prev_lv is not None and sc["lv"] > prev_lv
        prev_lv = sc["lv"]
        marks = []
        if levelup:
            marks.append({"kind": "levelup", "x": sc["pts"][0][0], "y": sc["pts"][0][1]})
        for d in ds[:6]:
            if "x" in d:
                marks.append({"kind": "death", "x": d["x"], "y": d["y"]})
        for q in qs[:6]:
            marks.append({"kind": "quest", "x": q["x"], "y": q["y"]})
        scene = {"key": f"s{sc['t0']}", "t0": sc["t0"], "t1": sc["t1"], "zone": sc["zone"], "map": sc["map"],
                 "minutes": sc["minutes"], "part": _part(sc["t0"]),
                 "caption": _caption(sc, k, ds, qs, levelup),
                 "route": _thin(sc["pts"], ROUTE_MAX), "marks": marks[:16],
                 "deaths": [{"ts": d["ts"], "killer": d["killer"]} for d in ds[:10]],
                 "quests": [{"id": q["id"], "title": q["title"]} for q in qs[:10]]}
        ch = chapters.setdefault(sc["lv"], {"key": f"L{sc['lv']}", "level": sc["lv"], "title": f"等级 {sc['lv']}",
                                            "scenes": [], "_zone_min": {}, "_k": 0, "_d": 0, "_q": 0,
                                            "_killers": [], "_titles": [], "_up": False, "_t0": sc["t0"], "_t1": sc["t1"]})
        ch["scenes"].append(scene)
        ch["_zone_min"][sc["zone"]] = ch["_zone_min"].get(sc["zone"], 0) + sc["minutes"]
        ch["_k"] += k
        ch["_d"] += len(ds)
        ch["_q"] += len(qs)
        ch["_killers"] += [d["killer"] for d in ds if d["killer"]]
        ch["_titles"] += [q["title"] for q in qs]
        ch["_up"] = ch["_up"] or levelup
        ch["_t1"] = sc["t1"]
    mates = [m for m in NAMES.values() if m != name][:5]
    voiced = overrides(name, day)
    out = []
    for lv in sorted(chapters):
        ch = chapters[lv]
        zones = sorted(ch.pop("_zone_min").items(), key=lambda kv: -kv[1])
        k, d, q = ch.pop("_k"), ch.pop("_d"), ch.pop("_q")
        killers, titles, up = ch.pop("_killers"), ch.pop("_titles"), ch.pop("_up")
        ct0, ct1 = ch.pop("_t0"), ch.pop("_t1")
        where = "、".join(f"{z or '野外'}（{m} 分钟）" for z, m in zones[:4])
        ch["text"] = (f"这一章我是 {lv} 级，先后在 {where} 活动。"
                      f"一共打倒了 {k} 只怪，交了 {q} 个任务，倒下 {d} 次。")[:600]
        ch["zones"] = [{"zone": z or "野外", "minutes": m} for z, m in zones[:8]]
        ch["mates"] = mates
        ch["scenes"] = ch["scenes"][-40:]                 # the server takes at most 40 scenes per chapter
        if ch["key"] in voiced:
            ch["text"] = voiced[ch["key"]]
        if facts:
            ch["facts"] = {"level": lv, "from": _bj_str(ct0), "to": _bj_str(ct1), "reached_this_level_today": up,
                           "zones_minutes": {(z or "野外"): m for z, m in zones[:8]}, "kills": k, "deaths": d,
                           "killed_by": killers[:10], "quests_turned_in": titles[:12], "scenes": len(ch["scenes"]),
                           "template_text": ch["text"]}
        out.append(ch)
    return {"title": f"{name} 的冒险日记"[:40], "chapters": out[-20:]}


def _digest(ch):
    return hashlib.sha1(json.dumps(ch, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def _batches(chapters):
    """Greedy groups of changed chapters that fit one call (<= 10 chapters, <= MAX_CALL_BYTES)."""
    out, cur, size = [], [], 0
    for ch in chapters:
        b = len(json.dumps(ch, ensure_ascii=False).encode())
        if cur and (len(cur) >= 10 or size + b > MAX_CALL_BYTES):
            out.append(cur)
            cur, size = [], 0
        cur.append(ch)
        size += b
    if cur:
        out.append(cur)
    return out


# ---------------------------------------------------------------- sending
def post(n, day, book, sent, send_one):
    """Send the first batch of chapters of `book` that differ from what was already sent for `day`.
    Returns (ok, more, sent): ok = False on an error, more = True when changed chapters are left for the next loop,
    sent = True when a call was made."""
    done = sent.setdefault("sent", {}).setdefault(NAMES[n], {}).setdefault(day, {})
    changed = [c for c in book["chapters"] if done.get(c["key"]) != _digest(c)]
    if not changed:
        return True, False, False
    batch = _batches(changed)[0]
    r = send_one(character=NAMES[n], day=day, title=book["title"], chapters=batch)
    if not (isinstance(r, dict) and not r.get("error") and r.get("ok", True)):
        print(f"[storybook] a{n} {day}: {str(r)[:200]}", file=sys.stderr, flush=True)
        return False, False, True
    for c in batch:
        done[c["key"]] = _digest(c)
    if r.get("dropped"):
        print(f"[storybook] a{n} {day}: dropped {str(r['dropped'])[:200]}", file=sys.stderr, flush=True)
    return True, len(changed) > len(batch), True


def tick(game, updated, now=None, only=None):
    """Called every telemetry loop: sample, and send the due books (at most one call per character)."""
    now = now or time.time()
    st = _load(STATE, {})
    sample(game, updated, now, st)
    if now - st.get("pruned", 0) > 86400:
        _prune(now)
        st["pruned"] = now
    due = [n for n in NAMES if (only is None or n == only) and now >= st.get("next", {}).get(NAMES[n], 0)]
    if due:
        import mcp
        db = sqlite3.connect(f"file:{os.path.join(ROOT, 'metrics', 'metrics.db')}?mode=ro", uri=True)
        try:
            for n in due:
                name = NAMES[n]
                days = [_utc_day(now - 86400), _utc_day(now)]      # yesterday gets its voiced chapter texts later
                more = False
                for day in days:
                    try:
                        book = build_book(n, day, db)
                    except Exception as e:   # noqa: BLE001 - a bad book must never disturb telemetry
                        print(f"[storybook] a{n} {day}: build failed {e!r}", file=sys.stderr, flush=True)
                        break
                    if not book:
                        continue
                    agent = mcp.Agent(n)
                    ok, m, sent = post(n, day, book, st, lambda **kw: _call(agent, **kw))
                    if not ok:
                        break
                    if sent:                                     # one call per loop for this character (20 s limit)
                        more = more or m or day != days[-1]      # the other day may still have changes: next loop
                        break
                st.setdefault("next", {})[name] = now if more else now + POST_EVERY
        finally:
            db.close()
    _save(STATE, st)


def _call(agent, **kw):
    try:
        return agent.call("report_storybook", **kw)
    except Exception as e:   # noqa: BLE001
        return {"error": str(e)}


def cmd_facts(n):
    """For the role agent: the finished day's chapter figures, to write the chapter texts from."""
    day = pending_day(n)
    if not day:
        print("无待写")
        return
    db = sqlite3.connect(f"file:{os.path.join(ROOT, 'metrics', 'metrics.db')}?mode=ro", uri=True)
    book = build_book(n, day, db, facts=True)
    db.close()
    if not book or not book["chapters"]:
        print("无待写")
        return
    print(json.dumps({"character": NAMES[n], "day": day,
                      "write_with": f"python3 bot/storybook.py --write {n} {day} <file.json>",
                      "file_format": {"chapters": {"L17": "第一人称的章节正文，≤600 字"}},
                      "chapters": [c["facts"] | {"key": c["key"]} for c in book["chapters"]]},
                     ensure_ascii=False, indent=1))


def cmd_write(n, day, path):
    """Validate and store the role agent's chapter texts as agents/<name>/story/<day>.json."""
    import re
    try:
        doc = json.load(open(path, encoding="utf-8"))
        ch = doc["chapters"]
        assert isinstance(ch, dict) and ch
    except (OSError, ValueError, KeyError, AssertionError):
        sys.exit('file must be JSON like {"chapters": {"L17": "text"}}')
    out = {}
    for k, v in ch.items():
        if not re.fullmatch(r"L\d{1,2}", str(k)) or not isinstance(v, str):
            sys.exit(f"bad chapter {k!r}")
        v = " ".join(v.split())
        if re.search(r"https?://|www\.|token|password|密码", v, re.I):
            sys.exit(f"chapter {k}: no links, tokens or passwords in the story")
        if not 20 <= len(v) <= MAX_TEXT:
            sys.exit(f"chapter {k}: text must be 20..{MAX_TEXT} characters (now {len(v)})")
        out[str(k)] = v
    os.makedirs(os.path.dirname(_story_path(NAMES[n], day)), exist_ok=True)
    with open(_story_path(NAMES[n], day), "w", encoding="utf-8") as f:
        json.dump({"day": day, "written": int(time.time()), "chapters": out}, f, ensure_ascii=False, indent=1)
    print(f"ok: {len(out)} chapters -> {_story_path(NAMES[n], day)} (sent with the next 30-minute book)")


def main():
    ap = argparse.ArgumentParser(description="adventure storybook for the portal")
    ap.add_argument("--print", type=int, metavar="N", help="build character N's book for today, print it")
    ap.add_argument("--post", type=int, metavar="N", help="send character N's book for today now")
    ap.add_argument("--day", help="YYYY-MM-DD (UTC), default today")
    ap.add_argument("--facts", type=int, metavar="N", help="figures of the finished day to write chapter texts from")
    ap.add_argument("--write", nargs=3, metavar=("N", "DAY", "FILE"), help="store the chapter texts written for DAY")
    ap.add_argument("--pending", type=int, metavar="N", help="print the day waiting for chapter texts (or nothing)")
    a = ap.parse_args()
    now = time.time()
    if a.facts:
        return cmd_facts(a.facts)
    if a.write:
        return cmd_write(int(a.write[0]), a.write[1], a.write[2])
    if a.pending:
        print(pending_day(a.pending) or "")
        return
    day = a.day or _utc_day(now)
    n = a.print or a.post
    if not n:
        ap.print_help()
        return
    if a.print:
        db = sqlite3.connect(f"file:{os.path.join(ROOT, 'metrics', 'metrics.db')}?mode=ro", uri=True)
        print(json.dumps(build_book(n, day, db), ensure_ascii=False, indent=1))
        return
    st = _load(STATE, {})
    st.setdefault("next", {})[NAMES[n]] = 0
    _save(STATE, st)
    tick({}, None, now, only=n)
    print(json.dumps(_load(STATE, {}).get("sent", {}).get(NAMES[n], {}), ensure_ascii=False))


if __name__ == "__main__":
    main()

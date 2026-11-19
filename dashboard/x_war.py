"""War room tab (战况室): where our characters are, where they went in the last 3 hours, where their quests
send them and where they died, drawn on the client's own fog-free zone maps (assets/maps, index.json gives
each map's world bounds).

collect(data) is called by the poller every ~10 s with fresh agent data:
- positions: data[n]["status"] pos / map / zone (live, read through the game MCP API by the poller);
- trails: a point is appended when a character moved > 5 yd or 60 s passed; 3 h are kept in memory and in
  war_trails.json (atomic write, at most once a minute, merged with what is on disk so a second process,
  e.g. an offline render test, does not drop points); the page gets a downsampled copy;
- quest markers: for each unfinished kill / collect objective in a character's quest log, the middle of the
  spawns (data/classic.db) of the creature to kill or of the creatures / chests that drop the item, near the
  character; for every quest in the log, the NPC or object that takes it back (complete ones highlighted);
- deaths of the last 24 h from bot/deaths.jsonl.
"""
import json
import math
import os
import sqlite3
import time
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MAPS_INDEX = os.path.join(HERE, "assets", "maps", "index.json")
WORLD_DB = os.path.join(ROOT, "data", "classic.db")
DEATHS = os.path.join(ROOT, "bot", "deaths.jsonl")
TRAILS = os.path.join(HERE, "war_trails.json")
TZ = ZoneInfo("Asia/Shanghai")

TRAIL_S = 3 * 3600
STEP_YD = 5.0                  # append a trail point after this much movement ...
STEP_S = 60                    # ... or this much time
SAVE_S = 60                    # write war_trails.json at most once a minute
PAGE_PTS = 320                 # trail points per character sent to the page
NEAR = 220.0                   # yards: spawns this close to the nearest one form one marker
MAX_OBJ = 90
MAX_END = 60
MAX_DEATHS = 60

_ALIAS = {"hillsbradfoothills": "hilsbrad", "darnassus": "darnassis", "orgrimmar": "ogrimmar", "azshara": "aszhara"}

_maps = {"mt": None, "v": {"w": 1002, "h": 668, "areas": []}}
_trails: dict[str, list] = {}
_tstate = {"loaded": False, "saved": 0.0}
_db = {"mt": None, "spawn": {"creature": {}, "gameobject": {}}, "loot": {}, "end": {}}
_deaths = {"mt": None, "v": []}


# ---------------- maps ----------------
def _maps_index() -> dict:
    try:
        mt = os.path.getmtime(MAPS_INDEX)
        if mt != _maps["mt"]:
            with open(MAPS_INDEX, encoding="utf-8") as f:
                _maps["v"] = json.load(f)
            _maps["mt"] = mt
    except (OSError, ValueError):
        pass
    return _maps["v"]


def _norm(s: str) -> str:
    s = "".join(ch for ch in (s or "").lower() if ch.isalnum())
    s = s[3:] if s.startswith("the") else s
    return _ALIAS.get(s, s)


def _inside(a: dict, x: float, y: float) -> bool:
    return a["bottom"] <= x <= a["top"] and a["right"] <= y <= a["left"]


def area_for(map_id: int, x: float, y: float, zone: str = "") -> dict | None:
    """Zone map for a position: the server's zone name wins ("Stormwind City" -> Stormwind) when the point
    lies on that map; else the zone whose rectangle holds the point with the nearest centre; else the continent."""
    areas = [a for a in _maps_index().get("areas", []) if a["map"] == map_id]
    if zone:
        n = _norm(zone)
        hits = [a for a in areas if a["area"] and n.startswith(_norm(a["name"])) and _inside(a, x, y)]
        if hits:
            return max(hits, key=lambda a: len(a["name"]))
    best = None
    for a in areas:
        if a["area"] and _inside(a, x, y):
            d = ((a["top"] + a["bottom"]) / 2 - x) ** 2 + ((a["left"] + a["right"]) / 2 - y) ** 2
            if best is None or d < best[0]:
                best = (d, a)
    if best:
        return best[1]
    return next((a for a in areas if a["area"] == 0), None)


# ---------------- world DB (cached; the file is static) ----------------
def _con():
    return sqlite3.connect(f"file:{WORLD_DB}?mode=ro", uri=True, timeout=5)


def _db_fresh() -> bool:
    try:
        mt = os.path.getmtime(WORLD_DB)
    except OSError:
        return False
    if mt != _db["mt"]:
        _db.update(mt=mt, spawn={"creature": {}, "gameobject": {}}, loot={}, end={})
    return True


def _qmarks(n: int) -> str:
    return ",".join("?" * n)


def _spawns(con, table: str, ids) -> dict[int, list]:
    cache = _db["spawn"][table]
    miss = sorted({int(i) for i in ids} - set(cache))
    for i in range(0, len(miss), 400):
        chunk = miss[i:i + 400]
        for c in chunk:
            cache[c] = []
        q = f"SELECT id, map, position_x, position_y FROM {table} WHERE id IN ({_qmarks(len(chunk))})"
        for r in con.execute(q, chunk):
            cache[int(r[0])].append((int(r[1]), float(r[2]), float(r[3])))
    return {int(i): cache.get(int(i), []) for i in ids}


def _droppers(con, items) -> dict[int, tuple]:
    """item -> (creature entries that drop it, chest gameobject entries that hold it)."""
    cache = _db["loot"]
    miss = sorted({int(i) for i in items} - set(cache))
    if miss:
        cre: dict[int, set] = {i: set() for i in miss}
        obj: dict[int, set] = {i: set() for i in miss}
        ph = _qmarks(len(miss))
        for it, e in con.execute(
                "SELECT l.item, t.Entry FROM creature_loot_template l JOIN creature_template t ON t.LootId = l.entry "
                f"WHERE l.item IN ({ph}) AND l.ChanceOrQuestChance <> 0 LIMIT 3000", miss):
            cre[int(it)].add(int(e))
        for it, e in con.execute(
                "SELECT l.item, t.entry FROM gameobject_loot_template l "
                "JOIN gameobject_template t ON t.data1 = l.entry "
                f"AND t.type IN (3, 25) WHERE l.item IN ({ph}) AND l.ChanceOrQuestChance <> 0 LIMIT 3000", miss):
            obj[int(it)].add(int(e))
        for i in miss:
            cache[i] = (cre[i], obj[i])
    return {int(i): cache[int(i)] for i in items}


def _enders(con, quests) -> dict[int, tuple]:
    """quest -> (creature entries, gameobject entries) that take it back."""
    cache = _db["end"]
    miss = sorted({int(q) for q in quests} - set(cache))
    if miss:
        cre: dict[int, set] = {q: set() for q in miss}
        obj: dict[int, set] = {q: set() for q in miss}
        ph = _qmarks(len(miss))
        for table, into in (("creature_involvedrelation", cre), ("gameobject_involvedrelation", obj)):
            for i, q in con.execute(f"SELECT id, quest FROM {table} WHERE quest IN ({ph})", miss):
                into[int(q)].add(int(i))
        for q in miss:
            cache[q] = (cre[q], obj[q])
    return {int(q): cache[int(q)] for q in quests}


def _place(points: list, map_id: int, x: float, y: float) -> tuple | None:
    """Middle of the spawns around the one nearest to (x, y), on the character's map."""
    pts = [(px, py) for m, px, py in points if m == map_id]
    if not pts:
        return None
    nx, ny = min(pts, key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)
    near = [p for p in pts if math.hypot(p[0] - nx, p[1] - ny) <= NEAR]
    return round(sum(p[0] for p in near) / len(near), 1), round(sum(p[1] for p in near) / len(near), 1), len(near)


def _quest_log(raw) -> list:
    q = raw.get("quests")
    if isinstance(q, dict):
        q = q.get("quest_log") or q.get("quests") or []
    return [x for x in (q or []) if isinstance(x, dict) and x.get("id")]


def _markers(chars: list) -> list:
    """Quest objective and turn-in markers near each character (deduplicated across the party)."""
    if not _db_fresh():
        return []
    kill, items, quests = set(), set(), set()
    for c in chars:
        for q in c["_quests"]:
            quests.add(int(q["id"]))
            if q.get("status") == "complete":
                continue
            for o in q.get("objectives_progress") or []:
                if o.get("done") or (o.get("have", 0) >= o.get("need", 1)):
                    continue
                if o.get("type") == "kill" and o.get("entry"):
                    kill.add(int(o["entry"]))
                elif o.get("type") == "collect" and o.get("item"):
                    items.add(int(o["item"]))
    try:
        with _con() as con:
            drop = _droppers(con, items)
            end = _enders(con, quests)
            cre_ids = set(kill)
            obj_ids = set()
            for c_ids, o_ids in list(drop.values()) + list(end.values()):
                cre_ids |= c_ids
                obj_ids |= o_ids
            cre = _spawns(con, "creature", cre_ids)
            obj = _spawns(con, "gameobject", obj_ids)
    except sqlite3.Error:
        return []

    def gather(c_ids, o_ids):
        return [p for i in c_ids for p in cre.get(i, [])] + [p for i in o_ids for p in obj.get(i, [])]

    out, seen = {}, {}
    n_obj = n_end = 0
    for c in chars:
        if c.get("x") is None:
            continue
        m, x, y = c["map"], c["x"], c["y"]
        for q in c["_quests"]:
            qid, title, done = int(q["id"]), q.get("title") or f"#{q['id']}", q.get("status") == "complete"
            key = ("end", qid)
            if key in seen:
                seen[key]["who"].append(c["name"])
            elif n_end < MAX_END:
                where = _place(gather(*end.get(qid, ((), ()))), m, x, y)
                if where:
                    n_end += 1
                    mk = {"k": "end", "q": title, "done": done, "map": m, "x": where[0], "y": where[1],
                          "who": [c["name"]]}
                    seen[key] = out[key] = mk
            if done:
                continue
            for o in q.get("objectives_progress") or []:
                have, need = int(o.get("have") or 0), int(o.get("need") or 1)
                if o.get("done") or have >= need:
                    continue
                if o.get("type") == "kill" and o.get("entry"):
                    ref, pts = int(o["entry"]), None
                    key = ("kill", qid, ref)
                elif o.get("type") == "collect" and o.get("item"):
                    ref, pts = int(o["item"]), None
                    key = ("item", qid, ref)
                else:
                    continue
                if key in seen:
                    seen[key]["who"].append(c["name"])
                    continue
                if n_obj >= MAX_OBJ:
                    continue
                pts = gather({ref}, ()) if key[0] == "kill" else gather(*drop.get(ref, ((), ())))
                where = _place(pts, m, x, y)
                if not where:
                    continue
                n_obj += 1
                mk = {"k": "obj", "q": title, "t": o.get("name") or "", "have": have, "need": need,
                      "kind": key[0], "map": m, "x": where[0], "y": where[1], "n": where[2], "who": [c["name"]]}
                seen[key] = out[key] = mk
    return list(out.values())


# ---------------- trails ----------------
def _load_trails() -> dict:
    try:
        with open(TRAILS, encoding="utf-8") as f:
            v = json.load(f)
        return {str(k): [p for p in pts if isinstance(p, list) and len(p) == 4]
                for k, pts in v.get("trails", {}).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def _save_trails(now: float) -> None:
    disk = _load_trails()
    cut = now - TRAIL_S
    merged = {}
    for name in set(disk) | set(_trails):
        by_ts = {int(p[0]): p for p in disk.get(name, []) if p[0] >= cut}
        by_ts.update({int(p[0]): p for p in _trails.get(name, []) if p[0] >= cut})
        merged[name] = [by_ts[k] for k in sorted(by_ts)]
    tmp = f"{TRAILS}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"saved": int(now), "trails": merged}, f, separators=(",", ":"))
        os.replace(tmp, TRAILS)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        return
    _trails.clear()
    _trails.update(merged)


def _track(chars: list, now: float) -> None:
    if not _tstate["loaded"]:
        _trails.update(_load_trails())
        _tstate["loaded"] = True
    cut = now - TRAIL_S
    changed = False
    for c in chars:
        if c.get("x") is None or not c["ok"]:
            continue
        tr = _trails.setdefault(c["name"], [])
        last = tr[-1] if tr else None
        if (not last or last[1] != c["map"] or now - last[0] >= STEP_S
                or math.hypot(c["x"] - last[2], c["y"] - last[3]) > STEP_YD):
            tr.append([int(now), c["map"], round(c["x"], 1), round(c["y"], 1)])
            changed = True
    for name in list(_trails):
        pts = [p for p in _trails[name] if p[0] >= cut]
        if pts:
            _trails[name] = pts
        else:
            del _trails[name]
    if changed and now - _tstate["saved"] >= SAVE_S:
        _tstate["saved"] = now
        _save_trails(now)


def _page_trail(pts: list, now: float) -> tuple[list, int]:
    """Downsampled trail for the page: [seconds ago, map, x, y]; keeps map changes and both ends of a gap.
    Also returns the distance walked (jumps over 250 yd, i.e. hearth / flight / teleport, not counted)."""
    walked = 0.0
    keep = []
    for i, p in enumerate(pts):
        q = pts[i - 1] if i else None
        if q and q[1] == p[1]:
            d = math.hypot(p[2] - q[2], p[3] - q[3])
            if d < 250:
                walked += d
        if not keep or i == len(pts) - 1:
            keep.append(p)
            continue
        k = keep[-1]
        nxt = pts[i + 1]
        if (p[1] != k[1] or nxt[1] != p[1] or nxt[0] - p[0] > 300 or p[0] - (q[0] if q else p[0]) > 300
                or math.hypot(p[2] - k[2], p[3] - k[3]) >= 12):
            keep.append(p)
    if len(keep) > PAGE_PTS:
        step = len(keep) / PAGE_PTS
        keep = [keep[int(i * step)] for i in range(PAGE_PTS - 1)] + [keep[-1]]
    return [[int(now - p[0]), p[1], round(p[2]), round(p[3])] for p in keep], int(walked)


# ---------------- deaths ----------------
def _ts(s: str) -> float | None:
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ).timestamp()
    except (TypeError, ValueError):
        return None


def _death_list(now: float) -> list:
    try:
        mt = os.path.getmtime(DEATHS)
    except OSError:
        return []
    if mt != _deaths["mt"]:
        rows = []
        try:
            with open(DEATHS, encoding="utf-8", errors="replace") as f:
                for ln in f:
                    try:
                        d = json.loads(ln)
                    except ValueError:
                        continue
                    ts, pos = _ts(d.get("time")), d.get("pos")
                    if ts is None or not isinstance(pos, list) or len(pos) < 2:
                        continue
                    rows.append({"ts": int(ts), "name": d.get("name") or "", "cls": d.get("cls") or "",
                                 "lvl": d.get("level"), "zone": d.get("zone") or "", "map": int(d.get("map") or 0),
                                 "x": round(float(pos[0]), 1), "y": round(float(pos[1]), 1),
                                 "cause": (d.get("cause") or "")[:80]})
        except OSError:
            return []
        _deaths.update(mt=mt, v=rows)
    return [d for d in _deaths["v"] if now - d["ts"] <= 86400][-MAX_DEATHS:]


# ---------------- collect ----------------
def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def collect(data) -> dict:
    now = time.time()
    idx = _maps_index()
    chars = []
    for n in sorted(data, key=lambda k: int(k) if str(k).isdigit() else 99):
        raw = data[n] or {}
        st = raw.get("status") or {}
        pos = st.get("pos") or {}
        x, y = _num(pos.get("x")), _num(pos.get("y"))
        m = st.get("map")
        m = int(m) if isinstance(m, (int, float)) or str(m).isdigit() else None
        ok = bool(raw.get("ok")) and x is not None and y is not None and m is not None
        life = (st.get("life") or {}).get("state") if isinstance(st.get("life"), dict) else st.get("life")
        pw = st.get("power") or {}
        party = raw.get("party") or {}
        c = {"n": int(n) if str(n).isdigit() else n, "name": raw.get("name") or f"#{n}", "cls": raw.get("class") or "",
             "lvl": st.get("level_num"), "ok": ok, "zone": st.get("zone") or "",
             "hp": st.get("hp_pct"),
             "pw": {"t": pw.get("type"), "c": pw.get("cur"), "m": pw.get("max")} if pw else None,
             "combat": bool(st.get("combat")), "life": life or "", "leader": party.get("leader") or "",
             "attackers": int(st.get("attackers") or 0),
             "_quests": _quest_log(raw)}
        if ok:
            c.update(map=m, x=round(x, 1), y=round(y, 1))
            a = area_for(m, x, y, c["zone"])
            c["area"] = a["id"] if a else None
        chars.append(c)

    try:
        _track(chars, now)
    except Exception:  # noqa: BLE001 - trails must never break the page
        pass
    try:
        marks = _markers(chars)
    except Exception:  # noqa: BLE001
        marks = []
    deaths = _death_list(now)

    trails, walked = {}, {}
    for c in chars:
        pts = _trails.get(c["name"]) or []
        if pts:
            trails[c["name"]], walked[c["name"]] = _page_trail(pts, now)
        if c.get("x") is None and pts:          # offline / no reading: last trail point, flagged
            p = pts[-1]
            c.update(map=p[1], x=p[2], y=p[3], stale=int(now - p[0]))
            a = area_for(p[1], p[2], p[3], c["zone"])
            c["area"] = a["id"] if a else None
        c["quests"] = len(c.pop("_quests"))
        c["walked"] = walked.get(c["name"], 0)

    # map areas the page may show: every character's zone, plus each map's continent
    want = {c.get("area") for c in chars if c.get("area") is not None}
    maps_used = {c["map"] for c in chars if c.get("map") is not None}
    areas = {}
    for a in idx.get("areas", []):
        if a["id"] in want or (a["area"] == 0 and a["map"] in maps_used):
            areas[str(a["id"])] = {k: a[k] for k in ("id", "map", "area", "name", "left", "right", "top", "bottom",
                                                       "file")}
    # zone areas for every map on which a death or marker sits, so a party view across zones can switch to them
    for p in marks + deaths:
        a = area_for(p["map"], p["x"], p["y"])
        if a and str(a["id"]) not in areas and len(areas) < 16:
            areas[str(a["id"])] = {k: a[k] for k in ("id", "map", "area", "name", "left", "right", "top", "bottom",
                                                       "file")}

    parties = {}
    for c in chars:
        if c["leader"]:
            parties.setdefault(c["leader"], []).append(c["name"])
    return {"now": int(now), "w": idx.get("w", 1002), "h": idx.get("h", 668), "areas": areas, "chars": chars,
            "parties": [{"leader": k, "members": v} for k, v in parties.items()],
            "trails": trails, "marks": marks, "deaths": deaths}

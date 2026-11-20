"""Danger-aware routing: avoid dense hostile spawns on long walks unless the destination is there.

Hostile = creatures whose DB faction matches the aggressive mobs we've actually met (Defias, kobolds,
gnolls, murlocs, wendigos, troggs, trolls, winter wolves, bears, leopards …) plus generic 'monster'
factions. Neutral beasts (Elwynn wolves, crag boars) are ignored.
"""
import math
import os
import sqlite3
import threading

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "classic.db")
HOSTILE_FACTIONS = {14, 16, 17, 18, 20, 21, 24, 25, 26, 36, 38, 44, 66, 107,
                    # P108（2026-11-20）：按今天的死亡记录和集火记录补上漏掉的主动攻击阵营——穴居人 59（Stonesplinter /
                    # Rockjaw）、Frostmane 巨魔 37、蜘蛛 22（Forest Lurker）、野猪 189 / 1094（Goretusk、Crag / Mountain Boar）、
                    # 秃鹫 73（Fleshripper）、麻风侏儒 63。原来赶路避怪、刷怪点密度都看不到这些怪，B 一路被它们围
                    22, 37, 59, 63, 73, 189, 1094}
CELL = 50.0
_lock = threading.Lock()
_grid = {}            # map → {(cx, cy): [(x, y, z, level)]}


def _load(map_id):
    with _lock:
        if map_id in _grid:
            return _grid[map_id]
        g = {}
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        q = ("SELECT c.position_x, c.position_y, c.position_z, t.MaxLevel, t.Faction FROM creature c "
             "JOIN creature_template t ON t.Entry = c.id WHERE c.map = ? AND t.\"Rank\" <= 1")
        for x, y, z, lv, fac in db.execute(q, (map_id,)):
            if fac in HOSTILE_FACTIONS:
                g.setdefault((int(x // CELL), int(y // CELL)), []).append((x, y, z, lv or 1))
        _grid[map_id] = g
        return g


def spawns_near(map_id, p, r):
    g = _load(map_id)
    cx, cy = int(p[0] // CELL), int(p[1] // CELL)
    out = []
    for i in range(cx - 1, cx + 2):
        for j in range(cy - 1, cy + 2):
            for s in g.get((i, j), ()):
                if math.dist(s[:2], p[:2]) <= r and abs(s[2] - p[2]) < 25:
                    out.append(s)
    return out


ROAMER_ABOVE = 5        # P80 重开第 3 条：比自己高这么多级的游荡怪（MovementType 1）
ROAMER_PAD = 40         # 危险半径 = spawndist + 这么多码
ROAMER_WEIGHT = 8.0     # 路线经过一个游荡高级怪的范围，危险度 +8（00:36 A 赶路被 19 级 Dust Devil 团灭）
_roam = {}              # map → [(x, y, z, MinLevel, spawndist)]


def _load_roamers(map_id):
    with _lock:
        if map_id in _roam:
            return _roam[map_id]
        out = []
        try:
            db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            q = ("SELECT c.position_x, c.position_y, c.position_z, t.MinLevel, c.spawndist, t.Faction "
                 "FROM creature c JOIN creature_template t ON t.Entry = c.id "
                 "WHERE c.map = ? AND c.MovementType = 1 AND t.\"Rank\" = 0 AND t.NpcFlags = 0")
            out = [(x, y, z, lv or 1, sd or 0) for x, y, z, lv, sd, fac in db.execute(q, (map_id,))
                   if fac in HOSTILE_FACTIONS]
        except Exception:   # noqa: BLE001
            out = []
        _roam[map_id] = out
        return out


def roamers_near(map_id, p, min_level):
    """P80 重开：p 在游荡高级怪的「spawndist + ROAMER_PAD」码内就返回这些刷新点。"""
    return [s for s in _load_roamers(map_id)
            if s[3] >= min_level and abs(s[0] - p[0]) < 150 and abs(s[1] - p[1]) < 150
            and math.dist(s[:2], p[:2]) <= s[4] + ROAMER_PAD]


def path_danger(map_id, path, my_level, skip_end=60):
    """Sum over route points of hostile spawns within their aggro radius (higher level = heavier).
    P31 第 3 条：最近的死亡点（见 death_spots）每个加 DEATH_WEIGHT。"""
    end = path[-1]
    seen = set()
    score = 0.0
    spots = death_spots(map_id)
    for p in path[::1]:
        if math.dist(p[:2], end[:2]) < skip_end:
            continue                    # the destination area itself is where we must go
        for s in spawns_near(map_id, p, 30):
            key = (round(s[0]), round(s[1]))
            if key in seen:
                continue
            r = max(5, min(45, 20 - (my_level - s[3])))
            if math.dist(s[:2], p[:2]) <= r:
                seen.add(key)
                score += 1.0 + max(0, s[3] - my_level) * 0.7
        for s in roamers_near(map_id, p, my_level + ROAMER_ABOVE):
            key = ("roam", round(s[0]), round(s[1]))
            if key not in seen:
                seen.add(key)
                score += ROAMER_WEIGHT
        for d in spots:
            key = ("death", round(d[0]), round(d[1]))
            if key not in seen and math.dist(d[:2], p[:2]) <= DEATH_R and abs(d[2] - p[2]) < 25:
                seen.add(key)
                score += DEATH_WEIGHT
    return score


# ---------------- P31 第 3 条：死亡点 ----------------
DEATHS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deaths.jsonl")
DEATH_R = 40            # 路线点离死亡点这么近就算经过
DEATH_WEIGHT = 6.0      # 一个死亡点的危险度（约等于 6 只同级怪）
DEATH_RECENT = 1800     # 30 分钟内的死亡点都算
DEATH_CLUSTER = (60, 3600, 7200)   # 60 码内 60 分钟死 ≥2 次：2 小时内都算
_deaths_cache = {"t": 0.0, "spots": {}}


def death_spots(map_id):
    """[(x, y, z)]：最近 30 分钟的死亡点，以及 60 分钟内同一片死过 2 次以上、2 小时内的死亡点。"""
    import json
    import time
    now = time.time()
    if now - _deaths_cache["t"] > 60:
        recs = []
        try:
            with open(DEATHS, encoding="utf-8") as f:
                lines = f.readlines()[-300:]
            for ln in lines:
                try:
                    r = json.loads(ln)
                    t = time.mktime(time.strptime(r["time"], "%Y-%m-%d %H:%M:%S"))
                except Exception:   # noqa: BLE001
                    continue
                if now - t <= DEATH_CLUSTER[2] and r.get("pos"):
                    recs.append((t, r.get("map", 0), tuple(r["pos"][:3])))
        except OSError:
            pass
        by_map = {}
        for t, mp, p in recs:
            hot = now - t <= DEATH_RECENT or any(
                o is not p and mp2 == mp and math.dist(p[:2], o[:2]) <= DEATH_CLUSTER[0]
                and abs(t - t2) <= DEATH_CLUSTER[1] for t2, mp2, o in recs)
            if hot:
                by_map.setdefault(mp, []).append(p)
        _deaths_cache.update(t=now, spots=by_map)
    return _deaths_cache["spots"].get(map_id, [])


def _length(path):
    return sum(math.dist(a[:2], b[:2]) for a, b in zip(path, path[1:]))


def safer_path(nav, map_id, start, end, my_level, max_detour=1.6):
    """Return (path, danger, note). Tries detour via-points beside the most dangerous part."""
    base = nav.find_path(map_id, start, end)
    if not base or len(base) < 2:
        return base, 0, ""
    d0 = path_danger(map_id, base, my_level)
    if d0 < 2:
        return base, d0, ""
    L0 = _length(base)
    # find the most dangerous point on the route
    worst, wscore = None, -1
    for p in base:
        if math.dist(p[:2], end[:2]) < 60:
            continue
        n = len(spawns_near(map_id, p, 25)) + 6 * sum(
            1 for d in death_spots(map_id) if math.dist(d[:2], p[:2]) <= DEATH_R)   # P31 第 3 条
        if n > wscore:
            worst, wscore = p, n
    best = (base, d0, "")
    if worst is None:
        return best
    dx, dy = end[0] - start[0], end[1] - start[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L                       # perpendicular to the overall direction
    for off in (60, -60, 100, -100, 150, -150):
        via = (worst[0] + nx * off, worst[1] + ny * off, worst[2])
        try:
            z = nav.find_height(map_id, via[0], via[1], near_z=worst[2])
        except Exception:   # noqa: BLE001
            z = None
        if z is None:
            continue
        via = (via[0], via[1], z)
        a = nav.find_path(map_id, start, via)
        b = nav.find_path(map_id, via, end)
        if not a or not b:
            continue
        cand = a + b[1:]
        if _length(cand) > L0 * max_detour:
            continue
        dc = path_danger(map_id, cand, my_level)
        if dc < best[1] * 0.6:
            best = (cand, dc, f"绕行避开怪群（危险度 {round(d0)} → {round(dc)}，路程 {round(L0)} → {round(_length(cand))} 码）")
    return best

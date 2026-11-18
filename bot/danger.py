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
HOSTILE_FACTIONS = {14, 16, 17, 18, 20, 21, 24, 25, 26, 36, 38, 44, 66, 107}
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


def path_danger(map_id, path, my_level, skip_end=60):
    """Sum over route points of hostile spawns within their aggro radius (higher level = heavier)."""
    end = path[-1]
    seen = set()
    score = 0.0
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
    return score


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
        n = len(spawns_near(map_id, p, 25))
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

"""Thin, thread-safe wrapper around namigator's `pathfind` Python module.

Usage (run with /opt/homebrew/bin/python3.12 or /opt/homebrew/bin/python3.15;
the compiled extension exists for exactly these two CPython versions):

    import sys; sys.path.insert(0, "/Users/linyesh/playground/wow/namigator")
    import navigate
    path = navigate.find_path(0, (-8949.95, -132.49, 83.53), (-8902.1, -181.6, 113.2))

Coordinates are server/game world coordinates (x, y, z).
"""

from __future__ import annotations

import math
import os
import sys
import threading
import time

_ROOT = os.path.dirname(os.path.abspath(__file__))
NAVDATA_DIR = os.path.join(_ROOT, "navdata")
# Compiled extensions: build/ -> CPython 3.12, build-py315/ -> CPython 3.15
_PATHFIND_DIR = os.path.join(
    _ROOT, "build-py315" if sys.version_info[:2] == (3, 15) else "build", "pathfind")
if _PATHFIND_DIR not in sys.path:
    sys.path.insert(0, _PATHFIND_DIR)

import pathfind  # noqa: E402  (compiled extension: pathfind.cpython-312-darwin.so)

MAP_NAMES = {0: "Azeroth", 1: "Kalimdor"}

# WoW ADT grid: 64x64 tiles of 533.333 yards, centred on (0, 0).
_ADT_SIZE = 533.0 + 1.0 / 3.0
_ADT_MARGIN = 1  # extra ADTs loaded around the start/end bounding box

_lock = threading.RLock()
_maps: dict[int, "pathfind.Map"] = {}
_loaded: dict[int, set] = {}
_all_loaded: set[int] = set()


def _world_to_adt(x: float, y: float) -> tuple[int, int]:
    # same as math::Convert::WorldToAdt in namigator
    adt_x = int(32 - y / _ADT_SIZE)
    adt_y = int(32 - x / _ADT_SIZE)
    return adt_x, adt_y


def _get_map(map_id: int) -> "pathfind.Map":
    m = _maps.get(map_id)
    if m is None:
        name = MAP_NAMES.get(map_id)
        if name is None:
            raise ValueError(f"unsupported map_id {map_id}")
        if not os.path.exists(os.path.join(NAVDATA_DIR, "Nav", name)):
            raise FileNotFoundError(f"no nav data for {name} in {NAVDATA_DIR}")
        m = pathfind.Map(NAVDATA_DIR, name)
        _maps[map_id] = m
        _loaded[map_id] = set()
    return m


def _ensure_adts(map_id: int, m, pts, margin: int = _ADT_MARGIN) -> None:
    """Load every ADT inside the bounding box of `pts` (+margin)."""
    if map_id in _all_loaded:
        return
    xs = [_world_to_adt(p[0], p[1]) for p in pts]
    ax0 = max(0, min(a for a, _ in xs) - margin)
    ax1 = min(63, max(a for a, _ in xs) + margin)
    ay0 = max(0, min(b for _, b in xs) - margin)
    ay1 = min(63, max(b for _, b in xs) + margin)
    done = _loaded[map_id]
    for ax in range(ax0, ax1 + 1):
        for ay in range(ay0, ay1 + 1):
            if (ax, ay) in done:
                continue
            done.add((ax, ay))
            try:
                m.load_adt(ax, ay)
            except RuntimeError:
                pass  # ADT not present in map (ocean) or not built


def load_all(map_id: int) -> int:
    """Eagerly load every built ADT of a map (more RAM, no box limit)."""
    with _lock:
        m = _get_map(map_id)
        if map_id not in _all_loaded:
            n = m.load_all_adts()
            _all_loaded.add(map_id)
            return n
        return 0


def find_path(map_id: int, start_xyz, end_xyz):
    """Return a list of (x, y, z) waypoints (start .. end) or None if unreachable.

    ADTs covering the start/end bounding box (+1 ADT margin, 1 ADT = 533 yd)
    are loaded lazily and cached. If no path is found, the box is widened to
    +3 ADTs and the query retried once (routes that must detour widely).
    Call load_all(map_id) up front if you prefer everything resident
    (Azeroth: ~100 s and several GB RAM).
    """
    sx, sy, sz = map(float, start_xyz)
    ex, ey, ez = map(float, end_xyz)
    with _lock:
        m = _get_map(map_id)
        _ensure_adts(map_id, m, [(sx, sy), (ex, ey)])
        path = m.find_path(sx, sy, sz, ex, ey, ez)
        if not path and map_id not in _all_loaded:
            before = len(_loaded[map_id])
            _ensure_adts(map_id, m, [(sx, sy), (ex, ey)], margin=3)
            if len(_loaded[map_id]) != before:
                path = m.find_path(sx, sy, sz, ex, ey, ez)
    if not path:
        return None
    return [(float(x), float(y), float(z)) for x, y, z in path]


def find_heights(map_id: int, x: float, y: float) -> list[float]:
    """All walkable/terrain Z values at (x, y) (multiple floors possible)."""
    with _lock:
        m = _get_map(map_id)
        _ensure_adts(map_id, m, [(x, y)])
        return [float(z) for z in m.query_heights(float(x), float(y))]


def find_height(map_id: int, x: float, y: float, near_z: float | None = None):
    """Single Z at (x, y): closest to `near_z` if given, else the highest. None if none."""
    hs = find_heights(map_id, x, y)
    if not hs:
        return None
    if near_z is None:
        return max(hs)
    return min(hs, key=lambda z: abs(z - near_z))


def query_z(map_id: int, start_xyz, stop_x: float, stop_y: float):
    """Z reached by walking from start to (stop_x, stop_y) on the mesh, or None."""
    sx, sy, sz = map(float, start_xyz)
    with _lock:
        m = _get_map(map_id)
        _ensure_adts(map_id, m, [(sx, sy), (stop_x, stop_y)])
        return m.query_z(sx, sy, sz, float(stop_x), float(stop_y))


def line_of_sight(map_id: int, a_xyz, b_xyz, doodads: bool = True) -> bool:
    with _lock:
        m = _get_map(map_id)
        _ensure_adts(map_id, m, [a_xyz[:2], b_xyz[:2]])
        return bool(m.line_of_sight(*map(float, a_xyz), *map(float, b_xyz), doodads))


def path_length(path) -> float:
    return sum(math.dist(a, b) for a, b in zip(path, path[1:]))


def _selftest() -> int:
    neals = (-8902.1, -181.6, 113.2)
    tests = [
        ("Northshire ground -> Brother Neals (upstairs)", (-8949.95, -132.49, 83.53), neals, 113.2),
        ("Long route -> Brother Neals", (-9758.2, 189.2, 51.7), neals, 113.2),
        # the exact cave target (-6512, 399) has no walkable floor (rock/doodad);
        # detour snaps to the nearest cave-floor poly ~4.4 yd away -> tolerance 5 yd
        ("Coldridge troll cave", (-6331.21, 502.435, 386.204), (-6512.0, 399.0, 385.0), 385.0),
    ]
    fails = 0
    for name, a, b, want_z in tests:
        t = time.time()
        p = find_path(0, a, b)
        dt = (time.time() - t) * 1000
        if not p:
            print(f"[FAIL] {name}: no path ({dt:.0f} ms)")
            fails += 1
            continue
        end = p[-1]
        d_end = math.dist(end, b)
        ok = d_end < 5.0 and abs(end[2] - want_z) < 4.0
        fails += 0 if ok else 1
        print(f"[{'OK' if ok else 'FAIL'}] {name}: {len(p)} pts, length {path_length(p):.1f} yd, "
              f"{dt:.0f} ms\n      first={tuple(round(v, 2) for v in p[0])} "
              f"last={tuple(round(v, 2) for v in end)} (dist to target {d_end:.2f})")
    print("heights @ Brother Neals x,y:", [round(z, 2) for z in find_heights(0, neals[0], neals[1])])
    return fails


if __name__ == "__main__":
    sys.exit(1 if _selftest() else 0)

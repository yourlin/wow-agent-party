"""Coordinate helpers for the WoW 1.12.1 guide.

World coords (server/DB): x, y, z on map 0 (Eastern Kingdoms) / 1 (Kalimdor).
Zone map percent (what addons/wowhead show, e.g. 48.2, 41.6):
    WorldMapArea.dbc gives per zone: left, right (WORLD Y bounds), top, bottom (WORLD X bounds)
    pct_x = (left - y) / (left - right) * 100
    pct_y = (top  - x) / (top  - bottom) * 100
z cannot be derived from %: use the nearest known spawn z from quests.json / npcs.json,
or let the bot's pathing/terrain snap it.

Usage:
    python3 coords.py pct2world "Elwynn Forest" 48.2 41.6
    python3 coords.py world2pct 0 -8949.95 -132.49
"""
import json, os, sys

_ZONES = None


def _zones():
    global _ZONES
    if _ZONES is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'zones.json')
        _ZONES = [z for z in json.load(open(p))['zones'] if z['area_id']]
    return _ZONES


def zone(name):
    for z in _zones():
        if z['name'].lower() == name.lower() or z['internal_name'].lower() == name.lower():
            return z
    raise KeyError(name)


def pct_to_world(zone_name, px, py):
    z = zone(zone_name)
    y = z['left'] - px / 100.0 * (z['left'] - z['right'])
    x = z['top'] - py / 100.0 * (z['top'] - z['bottom'])
    return {'map': z['map'], 'x': round(x, 1), 'y': round(y, 1), 'z': None}


def world_to_pct(map_id, x, y, zone_name=None):
    """Return (zone_name, pct_x, pct_y). If zone_name is None, pick the containing zone rect whose centre is nearest (rects overlap near borders)."""
    cands = [zone(zone_name)] if zone_name else [
        z for z in _zones() if z['map'] == map_id and z['right'] <= y <= z['left'] and z['bottom'] <= x <= z['top']]
    if not cands:
        return None
    def score(z):  # normalized distance from rect centre; cities win when the point is inside them
        cy = (z['left'] + z['right']) / 2; cx = (z['top'] + z['bottom']) / 2
        nd = max(abs(y - cy) / ((z['left'] - z['right']) / 2), abs(x - cx) / ((z['top'] - z['bottom']) / 2))
        return nd - (0.5 if z['area_id'] in (1519, 1537, 1657, 1638, 1637, 1497) else 0)
    z = min(cands, key=score)
    return (z['name'], round((z['left'] - y) / (z['left'] - z['right']) * 100, 1),
            round((z['top'] - x) / (z['top'] - z['bottom']) * 100, 1))


if __name__ == '__main__':
    if len(sys.argv) >= 5 and sys.argv[1] == 'pct2world':
        print(pct_to_world(sys.argv[2], float(sys.argv[3]), float(sys.argv[4])))
    elif len(sys.argv) >= 5 and sys.argv[1] == 'world2pct':
        print(world_to_pct(int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])))
    else:
        print(__doc__)

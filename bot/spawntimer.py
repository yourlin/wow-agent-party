"""刷新点计时（用户 2026-11-24「找怪应该记住怪的刷新点和刷新频率去找」）。

每个刷新点（classic.db creature 表里一行：坐标 + spawntimesecsmin）记一个「下次刷出来的时间」：
  - 我们在某个刷新点附近打死了这种怪 → 这个点 = 现在 + 它的重生秒数；
  - 走到刷新点上没看到这种怪（被别人打了，什么时候打的不知道）→ 这个点 = 现在 + 重生秒数的一半。
选点时先去「已经刷出来」的点（离得近的优先）；全都还没刷出来就去最快刷出来的那个，并告诉调用方还要等几秒。
记录写盘（bot/spawn_timers.json），重启后接着用。只用于普通刷新点，不改变「打不打」的判断。
"""
import json
import math
import os
import sqlite3
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "..", "data", "classic.db")
OUT = os.path.join(HERE, "spawn_timers.json")
NEAR = 40            # 码：击杀 / 落空的位置离刷新点这么近算这个点
EMPTY_FACTOR = 0.5   # 落空时按重生时间的一半估
_lock = threading.Lock()
_rows = {}
_T = None            # {"map|name": {"x,y": until}}


def _load():
    global _T
    if _T is None:
        try:
            _T = json.load(open(OUT, encoding="utf-8"))
        except (OSError, ValueError):
            _T = {}
    return _T


def _save():
    try:
        now = time.time()
        d = {k: {s: t for s, t in v.items() if t > now} for k, v in _T.items()}
        d = {k: v for k, v in d.items() if v}
        with open(OUT + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(OUT + ".tmp", OUT)
    except OSError:
        pass


def spawns(map_id, name):
    """[(x, y, z, 重生秒数)]（数据库，按地图 + 怪名缓存）。"""
    key = (map_id, name)
    if key not in _rows:
        try:
            db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            _rows[key] = [(x, y, z, rs or 0) for x, y, z, rs in db.execute(
                "SELECT c.position_x, c.position_y, c.position_z, c.spawntimesecsmin FROM creature c "
                "JOIN creature_template t ON t.entry = c.id WHERE t.name = ? AND c.map = ?", (name, map_id))]
            db.close()
        except Exception:   # noqa: BLE001
            _rows[key] = []
    return _rows[key]


def _k(x, y):
    return f"{round(x)},{round(y)}"


def _mark(map_id, name, pos, factor, near=NEAR):
    rows = spawns(map_id, name)
    if not rows or not pos:
        return 0
    now = time.time()
    n = 0
    with _lock:
        t = _load().setdefault(f"{map_id}|{name}", {})
        hit = [r for r in rows if math.dist(r[:2], pos[:2]) <= near]
        if not hit and factor == 1.0:                    # 击杀：怪会游荡，取最近的那个点
            hit = [min(rows, key=lambda r: math.dist(r[:2], pos[:2]))]
            if math.dist(hit[0][:2], pos[:2]) > 120:
                hit = []
        for x, y, _z, rs in hit:
            t[_k(x, y)] = max(t.get(_k(x, y), 0), now + (rs or 300) * factor)
            n += 1
        if n:
            _save()
    return n


def note_kill(map_id, name, pos):
    """在 pos 附近打死了一只 name。"""
    return _mark(map_id, name, pos, 1.0, near=25)


def note_empty(map_id, name, pos):
    """到了 pos（刷新点）没看到 name。"""
    return _mark(map_id, name, pos, EMPTY_FACTOR)


def ready_in(map_id, name, p):
    """这个点还要多少秒才刷出来（0 = 已经刷出来 / 没有记录）。"""
    t = _load().get(f"{map_id}|{name}", {})
    best = 0.0
    now = time.time()
    for s, until in t.items():
        sx, sy = (float(v) for v in s.split(","))
        if math.dist((sx, sy), p[:2]) <= NEAR and until > now:
            best = max(best, until - now)
    return best


def order(map_id, name, pts, here):
    """把候选点排序：已刷出来的按距离，没刷出来的按剩余秒数排在后面。返回 [(点, 还要等的秒数)]。"""
    out = [(p, ready_in(map_id, name, p)) for p in pts]
    return sorted(out, key=lambda x: (x[1] > 0, x[1], math.dist(here[:2], x[0][:2])))

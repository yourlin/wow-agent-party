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
HIGH_GAP = 4            # 比自己高这么多级以上的怪：打不过，路线上一只就很重
HIGH_WEIGHT = 12.0
HIGH_OFFSETS = (250, -250, 400, -400, 600, -600)   # 路线碰到高级怪时额外试的绕行偏移
HIGH_DETOUR = 2.0       # 碰到高级怪时允许绕远到 2 倍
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


# P368（2026-11-23 17:56 第 177 轮）：directives.json 的「禁入圈」只写给 agent 看，寻路不读。去 Wiley the Black 的路线
# 穿过 Redridge (-9500,-1890) 100 码圈，17:49 盗贼死在圈内 21 码处（该圈累计死 9 人次）。静态禁入圈：路线每有一个
# 点落在圈内就计 ZONE_WEIGHT 分（上限 ZONE_CAP），safer_path 会像绕死亡点一样往两侧绕。
# P434（2026-11-24 第 216 轮）：14:23 队长死在 Tidecaller 一带 (-9598,-2325)（Great Goretusk + Dire Condor），directives 里的
# 禁入框寻路不读。加 Tidecaller 圈 r110；湖面圈不加（Lakeshire 镇和 Goulash 交付点在湖边，大圈会让到镇上的路被罚分绕路，
# 水里的死亡由 P433 breath_guard 管）。
NO_GO_ZONES = {0: [((-9500, -1890), 100), ((-9598, -2325), 110),
                   # P492：P252 放弃回放后正常寻路仍穿 (-10840,1250) r200（回放危险圈）：00:50:38 复活 48 秒的潜行者死在 (-10672,1323)，
                   # 20:51 同样一次。加进静态禁入圈，寻路对圈内点罚分、往两侧绕（目的地 60 码内不罚）
                   ((-10840, 1250), 200)]}
ZONE_WEIGHT = 1.0
ZONE_CAP = 40.0


def _zone_score(map_id, path, end, skip_end):
    zs = NO_GO_ZONES.get(map_id)
    if not zs:
        return 0.0
    n = 0
    for p in path:
        if math.dist(p[:2], end[:2]) < skip_end:
            continue
        if any(math.dist(p[:2], c) <= r for c, r in zs):
            n += 1
    return min(ZONE_CAP, n * ZONE_WEIGHT)


def path_danger(map_id, path, my_level, skip_end=60):
    """Sum over route points of hostile spawns within their aggro radius (higher level = heavier).
    P31 第 3 条：最近的死亡点（见 death_spots）每个加 DEATH_WEIGHT。"""
    end = path[-1]
    seen = set()
    score = _zone_score(map_id, path, end, skip_end)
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
                # 用户 2026-11-22「绕路进高级区」：18:09 从哨兵岭去 Rolf's corpse，路线擦过暮色森林西北角（19–21 级狼、
                # 23–25 级骷髅），按 1+0.7×差级 只算 4.5 分，绕行后「危险度 35 → 5」仍穿过去，16 级队伍团灭 2 次。
                # 比自己高 HIGH_GAP 级以上的怪一只就算 HIGH_WEIGHT 分
                score += HIGH_WEIGHT if s[3] >= my_level + HIGH_GAP else 1.0 + max(0, s[3] - my_level) * 0.7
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
        # P593：5 分钟内刚死人的点，赶路路线也离它 ≥60 码（P427 只改了撤退点；01:33 / 01:37 同点 4 分钟死两人）
        for d in fresh_deaths(map_id):
            key = ("fresh", round(d[0]), round(d[1]))
            if key not in seen and math.dist(d[:2], p[:2]) <= FRESH_R:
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


FRESH_SECS = 300        # P593：这么久以内的死亡点算「刚死」
FRESH_R = 60            # P593：刚死的点，路线 / 绕行点要离它这么远（原 DEATH_R 只有 40）
_fresh_cache = {"t": 0.0, "spots": {}}


def fresh_deaths(map_id):
    """P593：最近 FRESH_SECS 秒内的死亡点 [(x, y, z)]（缓存 10 秒）。出错返回空列表。"""
    import json
    import time
    try:
        now = time.time()
        if now - _fresh_cache["t"] > 10:
            by_map = {}
            try:
                with open(DEATHS, encoding="utf-8") as f:
                    lines = f.readlines()[-60:]
            except OSError:
                lines = []
            for ln in lines:
                try:
                    r = json.loads(ln)
                    t = time.mktime(time.strptime(r["time"], "%Y-%m-%d %H:%M:%S"))
                    if 0 <= now - t <= FRESH_SECS and r.get("pos"):
                        by_map.setdefault(r.get("map", 0), []).append(tuple(r["pos"][:3]))
                except Exception:   # noqa: BLE001
                    continue
            _fresh_cache.update(t=now, spots=by_map)
        return _fresh_cache["spots"].get(map_id, [])
    except Exception:   # noqa: BLE001
        return []


def _length(path):
    return sum(math.dist(a[:2], b[:2]) for a, b in zip(path, path[1:]))


def high_spawns(map_id, path, my_level, skip_end=60, extra=0):
    """路线上（30 码内、在它的仇恨半径里）比自己高 HIGH_GAP 级以上的怪：[(路线点, 刷新点)]。"""
    end = path[-1]
    out, seen = [], set()
    for p in path:
        if math.dist(p[:2], end[:2]) < skip_end:
            continue
        for s in spawns_near(map_id, p, 30 + extra):
            if s[3] < my_level + HIGH_GAP:
                continue
            key = (round(s[0]), round(s[1]))
            if key not in seen and math.dist(s[:2], p[:2]) <= max(5, min(45, 20 - (my_level - s[3]))) + extra:
                seen.add(key)
                out.append((p, s))
    return out


LETHAL_GAP = 8           # P319：比自己高这么多级的怪还在（绕行后的）路线上，就不出发
LETHAL_HOME_R = 150      # 自己身边这么近就有这种怪，说明人已经在高级区里，不拦（否则出不来）


def area_high_level(map_id, p, my_level, r=LETHAL_HOME_R, gap=LETHAL_GAP):
    """P320：p 点 r 码内有比自己高 ≥gap 级的怪，返回其中最高等级，否则 None。"""
    try:
        g = _load(map_id)
        cx, cy, n = int(p[0] // CELL), int(p[1] // CELL), int(r // CELL) + 1
        best = None
        for i in range(cx - n, cx + n + 1):
            for j in range(cy - n, cy + n + 1):
                for s in g.get((i, j), ()):
                    if s[3] >= my_level + gap and math.dist(s[:2], p[:2]) <= r and (best is None or s[3] > best):
                        best = s[3]
        return best
    except Exception:   # noqa: BLE001
        return None


P1001_EXTRA = 10         # P1001：杂事再把怪的仇恨半径放宽这么多码（(-3760,-935)→Ironforge 的原路线离 29 级刷新点 26 码，半径只算 24 码，擦边漏掉）
P1001_HOME_R = 60        # P1001：杂事只有自己 60 码内就有这种怪才算「已在高级区」（原 150 码，Menethil 客栈离 29 级怪 ~100 码，整座镇都被豁免）
P1001_GAP = 4            # P1001：杂事（训练师 / 交任务 / 商人，lib 的 _p1001_errand 为真）路线上比自己高这么多级的怪就不出发；只对杂事，不影响副本 / 脱身


def lethal_on_route(map_id, path, here, my_level, gap=None, extra=0, home_r=None):
    """P319：路线（已经过 safer_path 绕行）仍经过高出 LETHAL_GAP 级以上的怪刷新点时，返回 (刷新点, 等级)；没有或人已在高级区返回 None。"""
    try:
        gap = LETHAL_GAP if gap is None else gap     # P1001：杂事传 P1001_GAP（原 8 级，29 级 Bluegill Raider 对 25 级只差 4 从没拦过）
        home_r = LETHAL_HOME_R if home_r is None else home_r
        hi = [s for _, s in high_spawns(map_id, path, my_level, extra=extra) if s[3] >= my_level + gap]
        if not hi:
            return None
        g = _load(map_id)
        cx, cy, n = int(here[0] // CELL), int(here[1] // CELL), int(home_r // CELL) + 1
        for i in range(cx - n, cx + n + 1):
            for j in range(cy - n, cy + n + 1):
                for s in g.get((i, j), ()):
                    if s[3] >= my_level + gap and math.dist(s[:2], here[:2]) <= home_r:
                        return None
        s = max(hi, key=lambda s: s[3])
        return s, s[3]
    except Exception:   # noqa: BLE001 — 检查出错不能挡住移动
        return None


def safer_path(nav, map_id, start, end, my_level, max_detour=1.6):
    """Return (path, danger, note). Tries detour via-points beside the most dangerous part."""
    base = nav.find_path(map_id, start, end)
    if not base or len(base) < 2:
        return base, 0, ""
    d0 = path_danger(map_id, base, my_level)
    if d0 < 2:
        return base, d0, ""
    L0 = _length(base)
    hi0 = high_spawns(map_id, base, my_level)
    # find the most dangerous point on the route
    worst, wscore = None, -1
    for p in base:
        if math.dist(p[:2], end[:2]) < 60:
            continue
        n = len(spawns_near(map_id, p, 25)) + 6 * sum(
            1 for d in death_spots(map_id) if math.dist(d[:2], p[:2]) <= DEATH_R)   # P31 第 3 条
        n += 6 * sum(1 for d in fresh_deaths(map_id) if math.dist(d[:2], p[:2]) <= FRESH_R)   # P593
        if any(math.dist(p[:2], c) <= r for c, r in NO_GO_ZONES.get(map_id, [])):
            n += 6                                                                   # P368：禁入圈内的点优先当绕行中心
        if n > wscore:
            worst, wscore = p, n
    best = (base, d0, "")
    if worst is None:
        return best
    dx, dy = end[0] - start[0], end[1] - start[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L                       # perpendicular to the overall direction
    tries = [(worst, off, max_detour) for off in (60, -60, 100, -100, 150, -150)]
    if hi0:
        # 路线碰到高级怪：以高级怪那一段的中点为中心，往两侧绕更远
        mid = hi0[len(hi0) // 2][0]
        tries += [(mid, off, HIGH_DETOUR) for off in (60, -60, 150, -150) + HIGH_OFFSETS]
    for ctr, off, lim in tries:
        via = (ctr[0] + nx * off, ctr[1] + ny * off, ctr[2])
        try:
            z = nav.find_height(map_id, via[0], via[1], near_z=ctr[2])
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
        if _length(cand) > L0 * lim:
            continue
        dc = path_danger(map_id, cand, my_level)
        if dc < best[1] * 0.6:
            best = (cand, dc, f"绕行避开怪群（危险度 {round(d0)} → {round(dc)}，路程 {round(L0)} → {round(_length(cand))} 码）")
    hi = high_spawns(map_id, best[0], my_level)
    if hi:
        lv = max(s[3] for _, s in hi)
        p = hi[0][0]
        best = (best[0], best[1], (best[2] + "；" if best[2] else "") +
                f"路线仍经过 {len(hi)} 个高级怪刷新点（最高 {lv} 级，第一个在 {[round(p[0]), round(p[1])]}）")
    return best


def spawn_of(map_id, p, within=20):
    """P687：离 p 最近（≤within 码）的游荡怪刷新点 (x, y, spawndist)；没有返回 None。出错返回 None。"""
    try:
        best = None
        for s in _load_roamers(map_id):
            if abs(s[0] - p[0]) > within or abs(s[1] - p[1]) > within:
                continue
            d = math.dist(s[:2], p[:2])
            if d <= within and (best is None or d < best[0]):
                best = (d, s[0], s[1], s[4])
        return best[1:] if best else None
    except Exception:   # noqa: BLE001
        return None

"""到了等级合适的新区域，先全队一起把地图迷雾解开（探索各个子区域），再开始做任务（用户 2026-11-20）。

探索点：bot/explore_points.json（scripts/export_explore_points.py 从 WorldMapOverlay / WorldMapArea / AreaTable.dbc 导出，
每块迷雾一个点）。服务器不报告哪些子区域已经探索过，所以自己记：任何队员走到探索点 VISIT_R 码内就算去过
（平时路过也会记上），记在 bot/explored.json。

规则：
  - 只在「新到的区域」主动探索：第一次看到这个区域时，队伍的炉石点不在这里才算新到（A 在西部荒野待了很久，不算）。
  - 区域等级要合适：子区域探索等级的中位数在 [队伍等级 - 6, 队伍等级 + 3] 之内。
  - 只去探索等级 ≤ 队伍等级 + 2 的子区域（更高的怪多，危险），一次一个，挑最近的，全队一起走（party.gather）。
  - 同一点 3 次没走到就跳过；整片区域主动探索最多 EXPLORE_MAX 秒，之后照常做任务（路过的照样记）。
"""
import json
import math
import os
import time

from lib import log

HERE = os.path.dirname(os.path.abspath(__file__))
POINTS = json.load(open(os.path.join(HERE, "explore_points.json"), encoding="utf-8"))
STATE = os.path.join(HERE, "explored.json")
VISIT_R = 60
LEVEL_ABOVE = 2
EXPLORE_MAX = 3600
TRIP_MAX = 1800
FAIL_MAX = 3
_BY_NAME = {v.get("zone_name"): k for k, v in POINTS.items() if v.get("zone_name")}


def _load():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(s):
    with open(STATE + ".tmp", "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False)
    os.replace(STATE + ".tmp", STATE)


def _d(a, b):
    return math.dist(a[:2], b[:2])


def zone_key(m):
    return _BY_NAME.get(m.st.get("zone"))


def mark_passing(party, s):
    """队员路过的探索点记为去过。返回有没有新记的。"""
    new = False
    for x in party.members:
        k = zone_key(x)
        if not k or x.map != POINTS[k]["map"]:
            continue
        seen = s.setdefault("visited", {}).setdefault(party.name, {}).setdefault(k, [])
        for p in POINTS[k]["points"]:
            if p["area"] not in seen and _d(x.pos, (p["x"], p["y"])) <= VISIT_R:
                seen.append(p["area"])
                new = True
                log(x.a, f"[探索] 解开地图：{POINTS[k].get('zone_name')} · {p['name']}")
    return new


def tick(m, party):
    """队长每轮早早调用。返回 True 表示这一轮已处理。"""
    if any(x.st.get("combat") for x in party.members) or m.map not in (0, 1):
        return False
    # P142（2026-11-20 23:14）：B 转场合队阶段只有 2 人、12/13 级，先别主动解迷雾（Molsen Farm 两人死），并入 A 之后再说
    if party.name == "B":
        try:
            import migrate as _mg
            if (_mg._load() or {}).get("phase") == "merge":
                return False
        except Exception:   # noqa: BLE001
            pass
    s = _load()
    changed = mark_passing(party, s)
    k = zone_key(m)
    if not k:
        if changed:
            _save(s)
        return False
    z = POINTS[k]
    ps = s.setdefault("zones", {}).setdefault(party.name, {})
    zs = ps.get(k)
    if zs is None:
        home = getattr(party, "home", None)
        old = bool(home) and any(_d(home, (p["x"], p["y"])) < 1500 for p in z["points"])
        zs = ps[k] = {"t": time.time(), "active": not old, "fails": {}}
        if not old:
            log(m.a, f"[探索] 到了新区域 {z.get('zone_name')}：先全队一起解开地图迷雾，再做任务")
        changed = True
    lvl = min(x.level for x in party.members)
    levels = sorted(p["level"] for p in z["points"] if p["level"])
    mid = levels[len(levels) // 2] if levels else 0
    fits = levels and lvl - 6 <= mid <= lvl + 3
    if not zs.get("active") or not fits or time.time() - zs["t"] > EXPLORE_MAX:
        if zs.get("active") and (not fits or time.time() - zs["t"] > EXPLORE_MAX):
            zs["active"] = False
            changed = True
            log(m.a, f"[探索] {z.get('zone_name')}：" + ("区域等级不合适" if not fits else "探索满 1 小时") + "，开始做任务")
        if changed:
            _save(s)
        return False
    # P461（19:25-19:30）：新成立的 B 队（战士 + 法师，无治疗，药剂 / 绷带 0）去探索 20 级的 Redridge Canyons，两人先后死；
    # 已解开的区域按所有小队合并（visited 按 party.name 存，新队会把 A 解开的重走一遍）；
    # 队伍不足 3 人或没有治疗时，只去等级 ≤ 队伍最低等级的子区域
    seen = set()
    for _pv in s.get("visited", {}).values():
        seen.update(_pv.get(k, []))
    above = LEVEL_ABOVE
    try:
        import tactics as _T
        if len(party.members) < 3 or not any(x.cls in _T.HEALERS for x in party.members):
            above = 0
    except Exception:   # noqa: BLE001
        pass
    todo = [p for p in z["points"] if p["area"] not in seen and p["level"] <= lvl + above
            and zs["fails"].get(str(p["area"]), 0) < FAIL_MAX and _d(m.pos, (p["x"], p["y"])) <= TRIP_MAX]
    if not todo:
        zs["active"] = False
        _save(s)
        n = len(seen)
        log(m.a, f"[探索] {z.get('zone_name')} 能去的子区域都探索过了（{n}/{len(z['points'])}），开始做任务")
        return False
    p = min(todo, key=lambda p: _d(m.pos, (p["x"], p["y"])))
    tgt = (p["x"], p["y"], m.pos[2])
    log(m.a, f"[探索] 全队去 {p['name']}（{p['level']} 级区域，{round(_d(m.pos, tgt))} 码；"
             f"还剩 {len(todo)} 处）")
    _save(s)
    import brain as B
    if _d(m.pos, tgt) > 300 and B.maybe_hearth(m, party, tgt):
        return True
    z_guess = None
    try:
        import lib as _lib
        if _lib._nav:
            z_guess = _lib._nav.find_height(m.map, tgt[0], tgt[1], near_z=m.pos[2])
    except Exception:   # noqa: BLE001
        z_guess = None
    party.gather((tgt[0], tgt[1], z_guess if z_guess is not None else m.pos[2]))
    m.status()
    if _d(m.pos, tgt) > VISIT_R:
        zs["fails"][str(p["area"])] = zs["fails"].get(str(p["area"]), 0) + 1
        log(m.a, f"[探索] 没走到 {p['name']}（还差 {round(_d(m.pos, tgt))} 码，第 {zs['fails'][str(p['area'])]} 次）")
    s2 = _load()
    s2.setdefault("zones", {}).setdefault(party.name, {})[k] = zs
    mark_passing(party, s2)
    _save(s2)
    return True

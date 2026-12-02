"""world 领域：水域区域（湖框）模型。从 tactics.py 搬来（docs/bot-domain-split.md 阶段 2），逻辑不变。
外部照旧用 T.in_wet_nogo / T.WET_NOGO / T.WET_OK 访问（tactics.__getattr__ 转发到这里）。"""
import time


# P394：Redridge 的 Lake Everstill 水面（map, x_min, x_max, y_min, y_max）。11-24 02:37 三人在这里水中被 Murloc 杀死，
# 服务器不给呼吸值时水面游泳 90 秒才超时。落在框里：游泳超时放宽改 40 秒、怪在框里不主动拉、炉石改绑的路线穿过框就不去
# P502：11-25 03:41–05:45 在框外 11 人次死亡（x -9580~-9276、y -2830~-2380，含 Tidecaller 营 (-9600,-2600) 和南段 (-9345,-2827)），框扩成 x -9650~-9200、y -2900~-2000
WET_NOGO = [(0, -9650.0, -9200.0, -2900.0, -2000.0),
            # 用户 2026-12-02「按这三条修机器人」第 3 条：Wetlands 中部沼泽水塘（米奈希尔港东）。12-02 08:18–09:22 四人困在
            # 这片水里 40 多分钟，08:32 Linyeshthree 在 (-3128,-1437) 水中被 Fen Creeper 打死。namigator 地形：塘底 z3–5、岸 z8–13
            (0, -3160.0, -3100.0, -1480.0, -1425.0)]


# P510：回干点 / 浅滩点必须是真陆地：湖框内地形高度要高于水面（z≈57）+ 3
LAKE_LAND_Z = 60.0
LAKE_SURFACE_Z = 57.0
# 每个湖框自己的高度（WET_NOGO 序号 -> (水面 z, 陆地 z, 岸边放行最低 z)）。没登记的框按 Lake Everstill：57 / LAKE_LAND_Z / WET_OK_MIN_Z。
# 原来这三个高度是全局常量，Everstill 以外的水域（水面 z≈7）整片都会被当成水下，所以别的水域一直没法登记成湖框
WET_Z = {1: (6.8, 8.0, 7.8)}


def _wet_box(map_id, pt):
    """pt 落在哪个湖框（WET_NOGO 序号），不在任何框里返回 None。不看 WET_OK 放行圈。"""
    for i, (mp, x0, x1, y0, y1) in enumerate(WET_NOGO):
        if mp == map_id and x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1:
            return i
    return None


def wet_surface_z(map_id, pt):
    """pt 所在湖框的水面高度；不在框里按 Lake Everstill（LAKE_SURFACE_Z）。"""
    i = _wet_box(map_id, pt)
    return WET_Z[i][0] if i in WET_Z else LAKE_SURFACE_Z


def wet_land_z(map_id, pt):
    """pt 所在湖框里算「真陆地」的最低高度；不在框里 / 没登记按 LAKE_LAND_Z。"""
    i = _wet_box(map_id, pt)
    return WET_Z[i][1] if i in WET_Z else LAKE_LAND_Z


def wet_ok_min_z(map_id, pt):
    """pt 所在湖框里岸边放行圈 / 水里的怪的分界高度；不在框里 / 没登记按 WET_OK_MIN_Z。"""
    i = _wet_box(map_id, pt)
    return WET_Z[i][2] if i in WET_Z else WET_OK_MIN_Z


def p510_wet_pt(map_id, x, y, z):
    """P510：这个点在湖框内且高度低于这个框的陆地高度（水面或水下），不能当回干点 / 浅滩点。"""
    try:
        return in_wet_nogo(map_id, (x, y)) and z < wet_land_z(map_id, (x, y))
    except Exception:   # noqa: BLE001
        return False


def in_wet_water(map_id, pt):
    """P579：终点 / 刷新点是否算「在湖里」：在 WET_NOGO 框内，且高度未知或低于 LAKE_LAND_Z（水面 + 3 码）。
    湖岸、湖畔镇的点地形高于水面，不再被整块矩形框掉。pt 只有 x,y（没有 z）时退回整块矩形判断。"""
    try:
        if not in_wet_nogo(map_id, pt):
            return False
        z = pt[2] if len(pt) > 2 else None
        return z is None or z < wet_land_z(map_id, pt)
    except Exception:   # noqa: BLE001
        return False


# 用户 2026-11-27「把卖鱼的任务做完」：用户指令步骤带 zone_ok 时，brain.cur_order 在这里登记岸边放行圈
# {(map, x, y): (r, until)}。圈内的点不算湖框：带 z 的要 z ≥ WET_OK_MIN_Z（陆地 / 浅水，水面 z≈57），不带 z 的平面点放行。
# 步骤结束后不再续期，最多 3 分钟自动失效
WET_OK = globals().get("WET_OK") or {}
WET_OK_MIN_Z = 58.5     # 主会话 10:37：55 太低，10:33 法师在 z55–57 的浅水里被打死；水面 z≈57，留 1.5 码


def _wet_ok(map_id, pt):
    now = time.time()
    for (mp, x, y), (r, until) in list(WET_OK.items()):
        if until < now:
            WET_OK.pop((mp, x, y), None)
            continue
        if mp == map_id and ((pt[0] - x) ** 2 + (pt[1] - y) ** 2) ** 0.5 <= r:
            return len(pt) < 3 or pt[2] is None or pt[2] >= wet_ok_min_z(map_id, pt)
    return False


def in_wet_nogo(map_id, pt):
    try:
        hit = any(mp == map_id and x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1 for mp, x0, x1, y0, y1 in WET_NOGO)
        return hit and not (WET_OK and _wet_ok(map_id, pt))
    except Exception:   # noqa: BLE001
        return False


def mob_in_water(map_id, pos):
    """P610：这只怪是否站在 Lake Everstill 水里。「选怪」「顺手打」「分头打怪」「集火 / 开战前分工」「协助放行（P557 战力）」共用。
    pos 带 z：在湖框内且 z < WET_OK_MIN_Z（水面 z≈57）就算水里，不吃 WET_OK 放行圈（圈只放行岸边的点）；没有 z 时退回 in_wet_nogo。
    P995：没登记湖框的水域，按队员游泳时记下的水面（learned_surface_z）判：z 低于水面 0.5 码以上算水里。"""
    try:
        if not pos:
            return False
        if len(pos) < 3 or pos[2] is None:
            return in_wet_nogo(map_id, pos)
        if _wet_box(map_id, pos) is not None and pos[2] < wet_ok_min_z(map_id, pos):
            return True
        _sz = learned_surface_z(map_id, pos)
        return _sz is not None and pos[2] < _sz - 0.5
    except Exception:   # noqa: BLE001
        return False


# P995：12-02 10:52–11:24 Wetlands 中部 (-3150,-1252) 一带的沼泽水道不在任何湖框里（湖框 1 在它南边 170 码），
# P480 / P610 的「水里的怪不协助 / 不拉」全没生效，a5 协助坦克打水里的 Bluegill 下水，30 分钟内溺水 2 次。
# 队员游泳时把所在 10 码格子的水面高度记下来（服务器让游泳的人停在水面下 SWIM_DEPTH 码），之后这些格子里 z 低于水面的
# 怪 / 尸体 / 目标点就算在水里。存 bot/water_seen.json，重启后仍有效。shortcut：只认游过的格子，没人游过的水域照旧不知道
SWIM_DEPTH = 2.0          # 日志：同一水塘里人类 / 矮人游泳 z 恒为 5.7 且没呼吸条，5.6 以下出呼吸条 → 水面 ≈ 7.7 = 游泳 z + 2.0
_WS_CELL = 10.0
_WS_PATH = None
try:
    import os as _os0
    _WS_PATH = _os0.path.join(_os0.path.dirname(_os0.path.dirname(_os0.path.dirname(_os0.path.abspath(__file__)))), "water_seen.json")
except Exception:   # noqa: BLE001
    _WS_PATH = None


def _ws_load():
    try:
        import json as _js
        with open(_WS_PATH) as f:
            return {tuple(int(v) for v in k.split(",")): tuple(x) for k, x in _js.load(f).items()}
    except Exception:   # noqa: BLE001
        return {}


WATER_SEEN = globals().get("WATER_SEEN") or {}     # {(map, gx, gy): (水面 z, 最近记录时间)}
for _k_ws, _v_ws in _ws_load().items():            # 热更新 / 重启都把文件里的格子并进来（文件里有、内存里没有的）
    WATER_SEEN.setdefault(_k_ws, _v_ws)
_ws_saved = globals().get("_ws_saved", 0.0)


def _ws_key(map_id, x, y):
    return (int(map_id or 0), int(x // _WS_CELL), int(y // _WS_CELL))


def note_swim(map_id, x, y, swim_z):
    """P995：游泳的人浮在水面高度（swim_z = 水面 - SWIM_DEPTH）时调用，记下这一格的水面。返回记下的水面 z。"""
    global _ws_saved
    k = _ws_key(map_id, x, y)
    sz = swim_z + SWIM_DEPTH
    old = WATER_SEEN.get(k)
    if old and old[0] >= sz - 0.05 and time.time() - old[1] < 3600:
        return old[0]
    WATER_SEEN[k] = (round(max(sz, old[0] if old else sz), 2), time.time())
    if time.time() - _ws_saved > 30 and _WS_PATH:
        _ws_saved = time.time()
        try:
            import json as _js
            tmp = _WS_PATH + ".tmp"
            with open(tmp, "w") as f:
                _js.dump({f"{a},{b},{c}": list(v) for (a, b, c), v in WATER_SEEN.items()}, f)
            _os0.replace(tmp, _WS_PATH)
        except Exception:   # noqa: BLE001
            pass
    return WATER_SEEN[k][0]


def learned_surface_z(map_id, pos):
    """P995：pos 所在格子（或相邻 8 格）记下的水面高度，没人游过返回 None。"""
    try:
        gm, gx, gy = _ws_key(map_id, pos[0], pos[1])
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                v = WATER_SEEN.get((gm, gx + dx, gy + dy))
                if v and (best is None or v[0] > best):
                    best = v[0]
        return best
    except Exception:   # noqa: BLE001
        return None

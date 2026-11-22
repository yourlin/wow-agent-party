"""Shared helpers: movement, perception, quest pickup/turn-in."""
import json
import math
import os
import time

from mcp import Agent


def log(a, *msg):
    print(f"[{time.strftime('%H:%M:%S')}][a{a.n}]", *msg, flush=True)


MATE_FIGHT = globals().get("MATE_FIGHT")      # brain 设置：(agent, 当前坐标) → 身边有队友正在被打（热更新保留）


class UnderAttack(Exception):
    """Raised inside a walk when something is hitting us — combat logic must take over."""


def pos(a):
    st = a.call("status")
    a._last_status = st
    p = st["pos"]
    tr = getattr(a, "_trace", None)          # P62：长途行程记轨迹，每 30 码一个点
    if tr is not None and (not tr or math.dist(tr[-1][:2], (p["x"], p["y"])) >= TRAIL_STEP):
        tr.append((round(p["x"], 1), round(p["y"], 1), round(p["z"], 1)))
    return p["x"], p["y"], p["z"]


def attacked(a):
    """True if a mob within 10 yd is attacking us (checked while walking)."""
    st = getattr(a, "_last_status", None) or {}
    if (st.get("life") or {}).get("state") == "dead":
        return True                      # dead (not ghost): stop walking, let death handling run
    if (st.get("life") or {}).get("state") in ("ghost", "spirit"):
        return False                     # ghosts must be able to walk to the corpse / spirit healer
    if time.time() < getattr(a, "_no_attack_until", 0):
        return False                     # combat logic just found nobody to fight — keep walking
    return bool(st.get("combat")) and any((x.get("distance") or 99) <= 10
                                          for x in st.get("attacker_details") or [])


def dist(p, q):
    return math.dist(p[:2], q[:2])


CLIFF_DROP = 12.0      # a single step down more than this many yards is treated as a cliff


def has_cliff(checkpoints):
    """True if consecutive route points drop sharply (falling off a ledge can kill)."""
    for p, q in zip(checkpoints, checkpoints[1:]):
        if q["z"] - p["z"] < -CLIFF_DROP and math.dist((p["x"], p["y"]), (q["x"], q["y"])) < 15:
            return True
    return False


WATER_Z = -8.0         # P114：海平面约 0，路线点低于这个高度算潜到海里
WATER_BELOW_ENDS = 15.0


def water_dip(checkpoints, start, end):
    """P114：路线中段有点在海平面 8 码以下、又比起点和终点都低 15 码以上，返回那个点 (x, y, z)，否则 None。
    （只看「中间下海」：起终点本来就在低处的地下城、矿洞不算）"""
    lo = min(start[2], end[2]) - WATER_BELOW_ENDS
    for p in checkpoints[1:-1]:
        z = p.get("z")
        if z is not None and z < WATER_Z and z < lo:
            return p["x"], p["y"], z
    return None


def _walk(a, x, y, z, tol, timeout):
    """One leg: move_to and wait until arrived / stuck. Returns final distance."""
    target = (x, y, z)
    for attempt in range(3):
        r = a.call("move_to", x=x, y=y, z=z)
        if isinstance(r, dict) and r.get("error"):
            return dist(pos(a), target)
        t0 = time.time()
        last, still = None, 0
        while time.time() - t0 < timeout:
            if getattr(a, "_cancel", False):
                return dist(pos(a), target)        # leader took over this member
            time.sleep(1.2)
            p = pos(a)
            if attacked(a):
                a.call("move_to", x=p[0], y=p[1], z=p[2])   # stop where we are
                raise UnderAttack()
            if MATE_FIGHT is not None and MATE_FIGHT(a, p):
                # 用户 2026-11-20「法师走到战士 40 码内、看到战士在打却不协助」：队员在赶路 / 追队长时整段 goto
                # 里只看自己有没有被打，走完才回到 tick 去协助（21:01 晚 6 秒、21:02 打完才到）。
                # 身边 45 码内有队友正在被打就停下，交回 tick 去协助
                a.call("move_to", x=p[0], y=p[1], z=p[2])
                a._mate_fight = True
                raise UnderAttack()
            if dist(p, target) <= tol:
                return dist(p, target)
            if last and dist(p, last) < 0.3:
                still += 1
                if still >= 3:
                    break
            else:
                still = 0
            last = p
    return dist(pos(a), target)


# ---- local navmesh (Namigator) -------------------------------------------------
import os as _os
import sys as _sys
_NAV_DIR = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "namigator")
try:
    if _NAV_DIR not in _sys.path:
        _sys.path.insert(0, _NAV_DIR)
    import navigate as _nav            # full-route planning incl. buildings / stairs / caves
except Exception as _ex:               # noqa: BLE001 — fall back to server pathing
    _nav = None
    print("[nav] Namigator unavailable:", repr(_ex)[:120], flush=True)


def _thin(path):
    """Keep waypoints ~25 yd apart, plus any point where height changes (stairs, ramps)."""
    out = [path[0]]
    for p in path[1:-1]:
        q = out[-1]
        if math.dist(p[:2], q[:2]) >= 25 or abs(p[2] - q[2]) >= 3:
            out.append(p)
    out.append(path[-1])
    return out[1:]


def _path_has_cliff(path):
    """Near-vertical drop only (ramps / stairs are fine): >12 yd down within 6 yd horizontally."""
    for p, q in zip(path, path[1:]):
        if q[2] - p[2] < -CLIFF_DROP and math.dist(p[:2], q[:2]) < 6:
            return True
    return False


CLIMB_SLOPE = 1.2      # rise/run ≈ 50°: the local navmesh treats such mountain faces as walkable
CLIMB_RISE = 25.0      # yd of continuous steep climb before we stop trusting the local route


def _path_steep_climb(path):
    """A sustained climb steeper than ~50° (mountain face). 2026-11-19 B was routed Thelsamar → Kharanos up the
    ridge over South Gate Pass to z 502 instead of through the pass, and the server could not path back down."""
    rise = 0.0
    for p, q in zip(path, path[1:]):
        h = math.dist(p[:2], q[:2])
        dz = q[2] - p[2]
        if dz > 3 and dz / max(h, 0.5) >= CLIMB_SLOPE:
            rise += dz
            if rise >= CLIMB_RISE:
                return (round(p[0]), round(p[1]), round(p[2]))
        elif dz < 1:
            rise = 0.0
    return None


def nav_goto(a, x, y, z, tol=4.0, timeout=90):
    """Plan the whole route locally, then walk it waypoint by waypoint.
    Returns True/False when it handled the move, None if local planning isn't available."""
    if _nav is None:
        return None
    try:
        st = a.call("status")
        mp = st.get("map", 0)
        here = (st["pos"]["x"], st["pos"]["y"], st["pos"]["z"])
        try:
            import danger as _danger
            lvl = st.get("level_num") or 1
            path, dscore, note = _danger.safer_path(_nav, mp, here, (x, y, z), lvl)
            if note:
                log(a, f"[nav] {note}")
        except Exception as _e:   # noqa: BLE001 — danger check must never block movement
            path = _nav.find_path(mp, here, (x, y, z))
    except Exception as ex:            # noqa: BLE001
        log(a, "[nav] 规划失败，改用服务器寻路:", repr(ex)[:100])
        return None
    if not path or len(path) < 2:
        return None
    try:
        path, _dn = detour_stuck(_nav, mp, here, (x, y, z), path)
        if _dn:
            log(a, f"[nav] {_dn}")
    except Exception:   # noqa: BLE001 — never block movement
        pass
    if math.dist(path[-1][:2], (x, y)) > 15:
        log(a, f"[nav] 本地网格到不了 ({round(x)},{round(y)})，终点差 {round(math.dist(path[-1][:2], (x, y)))} 码")
    if _path_has_cliff(path):
        log(a, f"[nav] 路线有悬崖落差，放弃 ({round(x)},{round(y)})")
        return False
    wd = water_dip([{"x": p[0], "y": p[1], "z": p[2]} for p in path], here, (x, y, z))
    if wd:                                         # P114：本地路线中段潜到海里
        log(a, f"[nav] 路线中段在 {[round(v) for v in wd]} 潜到水下，放弃 ({round(x)},{round(y)})（防溺水）")
        return False
    steep = _path_steep_climb(path)
    if steep:
        log(a, f"[nav] 本地路线在 {list(steep)} 爬很陡的山坡（可能翻山而不是走山口），改用服务器寻路")
        return None
    stuck = 0
    for wx, wy, wz in _thin(path):
        if getattr(a, "_cancel", False):
            return False
        before = pos(a)
        d = _walk(a, wx, wy, wz, 5, min(timeout, 45))
        if d > 12:
            stuck += 1
            if math.dist(pos(a)[:2], before[:2]) < 3 or stuck >= 3:
                return None            # can't follow the local route here — let server pathing try
    return dist(pos(a), (x, y, z)) <= max(tol * 3, 12)


# 楼房入口：目标在楼里、人在楼外时，先走到正门，再按室内路点走进去。
# Kharanos 的 Thunderbrew Distillery（Innkeeper Belm、Ragnar、Jarven、地窖木桶）：本地导航网格里后厅和地窖是孤岛，
# 从东边过来最后 40 码直线走会停在上层/屋顶（13:52 停在 z≈420，差 33 码）；10:27 从正门进去是能到 Belm 的。
# 正门 = game_tele「Kharanos」(-5597,-483,397)；门口 → 前厅有网格路；前厅 → 后厅隔着一道 3 码的网格缝，用短直线跨过去。
ENTRANCES = [
    {"name": "Thunderbrew Distillery", "map": 0, "box": (-5640, -5568, -562, -490, 385, 412),
     "door": (-5597.3, -483.4, 397.0),
     "path": [(-5597.5, -496.0, 399.5), (-5598.0, -509.0, 401.5), (-5596.6, -513.5, 401.5)]},
]


def _in_box(p, b):
    return b[0] <= p[0] <= b[1] and b[2] <= p[1] <= b[3] and b[4] <= p[2] <= b[5]


def _via_entrance(a, x, y, z, tol, timeout):
    """None = this target needs no entrance handling; otherwise True/False = walked in or not."""
    here = pos(a)
    for e in ENTRANCES:
        if not _in_box((x, y, z), e["box"]) or _in_box(here, e["box"]):
            continue
        log(a, f"[nav] 目标在 {e['name']} 里面，先走正门再进楼")
        d = e["door"]
        if math.dist(here[:2], d[:2]) > 6 and not goto(a, *d, tol=4, timeout=timeout):
            if math.dist(pos(a)[:2], d[:2]) > 10:
                log(a, f"[nav] 没走到 {e['name']} 正门（还差 {round(math.dist(pos(a)[:2], d[:2]))} 码）")
                return False
        for wp in e["path"]:
            if math.dist(pos(a)[:2], wp[:2]) < 3:
                continue
            if _walk(a, *wp, 2.5, 30) > 6:
                # 室内路点被挡住（15:51 a5 在前厅 (-5598,-504) 走不到 (-5598,-509)）：人已在楼里，直接交给服务器寻路
                log(a, f"[nav] 进 {e['name']} 时在 {[round(v) for v in pos(a)]} 走不到室内路点 {[round(v) for v in wp]}，"
                       f"改用服务器寻路走完")
                break
        r = _server_goto(a, x, y, z, tol, timeout, 4)
        if not r and dist(pos(a), (x, y, z)) > tol * 3:
            _walk(a, x, y, z, tol, timeout)       # 室内最后一段：服务器网格也可能断，直线补一次
        return True
    return None


def goto(a, x, y, z, tol=4.0, timeout=90, max_legs=12):
    """Walk somewhere. Stops early (returns False) if we get attacked or die on the way, so the
    caller's combat/death logic runs instead of us walking on while being hit."""
    if _via_entrance(a, x, y, z, tol, timeout) is not None:
        return dist(pos(a), (x, y, z)) <= max(tol * 3, 12)
    start = pos(a)
    far = math.dist(start[:2], (x, y))
    # P62 第 3 条：同一目的地 15 分钟内 path unreachable 3 次，这次行程直接放弃，不再绕行重试
    k = _ukey(x, y)
    now = time.time()
    hits = [t for t in UNREACH.get(k, []) if now - t < UNREACH_WIN]
    UNREACH[k] = hits
    if len(hits) >= UNREACH_N:
        log(a, f"去 ({round(x)},{round(y)}) 15 分钟内 {len(hits)} 次 path unreachable，放弃这次行程")
        return False
    own = far > TRAIL_MIN and getattr(a, "_trace", None) is None
    if own:
        a._trace = [tuple(round(v, 1) for v in start)]
    try:
        # P208：17:21 法师死后灵魂状态 33 分钟没复活：ghost 去灵魂医者 / 尸体时被轨迹回放拉去别处（先走轨迹起点、再倒着走回）。
        # 灵魂状态直接寻路，不走轨迹回放
        _ghost = ((getattr(a, "_last_status", None) or {}).get("life") or {}).get("state") in ("ghost", "spirit")
        if own and _ghost and time.time() - getattr(a, "_p208_t", 0) > 120:
            a._p208_t = time.time()
            log(a, "[P208] 灵魂状态，不走轨迹回放，直接寻路")
        if own and not _ghost:
            r = _replay_trail(a, start, (x, y, z), tol, timeout) or _forward_trail(a, start, (x, y, z), tol, timeout)
            if r:
                return True
        if math.dist(pos(a)[:2], (x, y)) > 40:
            r = nav_goto(a, x, y, z, tol, timeout)
            if r is not None:
                if r or dist(pos(a), (x, y, z)) <= tol * 3:
                    if r and own:
                        _save_trail(a, (x, y, z))
                    return r
        r = _server_goto(a, x, y, z, tol, timeout, max_legs)
        if r and own:
            _save_trail(a, (x, y, z))
        return r
    except UnderAttack:
        if getattr(a, "_mate_fight", False):
            a._mate_fight = False
            log(a, "赶路时看到身边的队友在战斗，停下来协助")
        else:
            log(a, "赶路时被攻击，停下来战斗")
        return False
    finally:
        if own:
            a._trace = None


# ---- P62：走通的长途轨迹（bot/trails.json），反方向照着倒序走 ----------------------
TRAIL_MIN = 600         # 起终点直线距离超过这么多码才记 / 才回放
TRAIL_STEP = 30         # 轨迹点间距
TRAIL_END_R = 150       # 轨迹两端离起点 / 目的地这么近才算同一条路
TRAIL_JOIN_R = 300      # P82：轨迹中段离起点这么近也可以从中段接上倒着走
UNREACH = globals().get("UNREACH") or {}     # 目的地(10 码格) → path unreachable 的时间
UNREACH_N = 3
UNREACH_WIN = 900


def _ukey(x, y):
    return (round(x / 10), round(y / 10))


def _trail_file():
    import os
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "trails.json")


def _load_trails():
    import json
    try:
        with open(_trail_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


# P162：同一条轨迹「走不到轨迹点 → 改用正常寻路」后停用 30 分钟（06:27–06:29 同一条轨迹回放循环 6 轮，
# 每轮 15 秒位置不变，11 分钟只前进 290 码）。键 = 两端点取整后排序（正反向共用）
TRAIL_BAN_S = 1800
_TRAIL_BAN = {}


def _trail_key(pts):
    a = (round(pts[0][0]), round(pts[0][1]))
    b = (round(pts[-1][0]), round(pts[-1][1]))
    return tuple(sorted([a, b]))


def _trail_banned(pts):
    try:
        return _TRAIL_BAN.get(_trail_key(pts), 0) > time.time()
    except Exception:   # noqa: BLE001
        return False


def _ban_trail(a, pts, why=""):
    try:
        _TRAIL_BAN[_trail_key(pts)] = time.time() + TRAIL_BAN_S
        log(a, f"[轨迹] 这条路线 {list(_trail_key(pts)[0])}↔{list(_trail_key(pts)[1])} {why}，{TRAIL_BAN_S // 60} 分钟内不再用")
    except Exception:   # noqa: BLE001
        pass


def _save_trail(a, target):
    import json
    import os
    tr = list(getattr(a, "_trace", None) or [])
    if len(tr) < 3:
        return
    tr.append(tuple(round(v, 1) for v in target))
    mp = (getattr(a, "_last_status", None) or {}).get("map", 0)
    trails = [t for t in _load_trails()
              if not (t["map"] == mp and math.dist(t["pts"][0][:2], tr[0][:2]) < TRAIL_END_R
                      and math.dist(t["pts"][-1][:2], tr[-1][:2]) < TRAIL_END_R)]
    trails.append({"map": mp, "pts": tr, "at": time.strftime("%Y-%m-%d %H:%M:%S")})
    try:
        tmp = _trail_file() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(trails[-60:], f)
        os.replace(tmp, _trail_file())
        log(a, f"[轨迹] 记下走通的路线 {[round(v) for v in tr[0][:2]]} → {[round(v) for v in tr[-1][:2]]}（{len(tr)} 个点）")
    except OSError:
        pass


TRAIL_LEAD = 1200     # 顺着走：轨迹起点离我们这么近（直线）以内，先用服务器寻路走到起点再沿轨迹走
TRAIL_FWD_START_MAX = 500   # P202：起点比这远就不先走去起点（走了 12 分钟没到）


def trail_route(mp, start, target):
    """P82：给分段行走（brain.hop_toward）用的走通路线。返回从离 start 最近的点开始、一直到 target 附近的点列表，
    没有合适的路线返回 None。正向（终点在目的地旁）和反向（起点在目的地旁）的轨迹都算，
    只要轨迹上有点离 start 不到 TRAIL_JOIN_R 码，且接入点比 start 离目的地更近一半以内。"""
    best = None
    for t in _load_trails():
        pts = t.get("pts") or []
        if t.get("map") != mp or len(pts) < 3 or _trail_banned(pts):
            continue
        for seq in (pts, list(reversed(pts))):
            if math.dist(seq[-1][:2], target[:2]) >= TRAIL_END_R:
                continue
            j = min(range(len(seq)), key=lambda i: math.dist(seq[i][:2], start[:2]))
            dj = math.dist(seq[j][:2], start[:2])
            if dj >= TRAIL_JOIN_R or len(seq) - j < 3 or dj >= math.dist(start[:2], target[:2]) / 2:
                continue
            if best is None or dj < best[0]:
                best = (dj, [tuple(p) for p in seq[j:]])
    return best[1] if best else None


def _forward_trail(a, start, target, tol, timeout):
    """有一条终点在目的地附近的轨迹（之前从别处走通到这里），而起点就在附近：先走到起点，再顺着轨迹走。
    15:10–15:14 B 从 Thelsamar 去 Kharanos，本地网格翻山被拒、服务器直线规划卡在隧道口 (-5377,-2644)；
    服务器朝 15:06 记下的轨迹起点 (-5673,-2106) 规划则能往西走低处。"""
    mp = (getattr(a, "_last_status", None) or {}).get("map", 0)
    cand = []
    for t in _load_trails():
        pts = t.get("pts") or []
        if t.get("map") != mp or len(pts) < 3 or _trail_banned(pts):
            continue
        # P202：16:50 「先走到之前走通路线的起点 (-8900,567)（1197 码）」走了 12 分钟没到、白走。起点离自己 >500 码不用
        if math.dist(pts[0][:2], start[:2]) > TRAIL_FWD_START_MAX:
            continue
        if math.dist(pts[-1][:2], target[:2]) < TRAIL_END_R and math.dist(pts[0][:2], start[:2]) < TRAIL_LEAD \
                and math.dist(pts[0][:2], start[:2]) < math.dist(start[:2], target[:2]):
            cand.append(pts)
    if not cand:
        return False
    pts = min(cand, key=lambda p: math.dist(p[0][:2], start[:2]))
    s = pts[0]
    log(a, f"[轨迹] 先走到之前走通路线的起点 ({round(s[0])},{round(s[1])})（{round(math.dist(s[:2], start[:2]))} 码），"
           f"再顺着走到 ({round(target[0])},{round(target[1])})")
    if math.dist(pos(a)[:2], s[:2]) > 15 and not _server_goto(a, *s, 6, timeout, 12):
        if math.dist(pos(a)[:2], s[:2]) > 25:
            log(a, f"[轨迹] 没走到轨迹起点（还差 {round(math.dist(pos(a)[:2], s[:2]))} 码），改用正常寻路")
            _ban_trail(a, pts, "起点走不到")
            return False
    i0 = min(range(len(pts)), key=lambda i: math.dist(pts[i][:2], pos(a)[:2]))
    for wx, wy, wz in pts[i0 + 1:]:
        if getattr(a, "_cancel", False):
            return False
        if _walk(a, wx, wy, wz, 6, min(timeout, 45)) > 15:
            if not _server_goto(a, wx, wy, wz, 6, min(timeout, 60), 2):
                log(a, f"[轨迹] 走不到轨迹点 ({round(wx)},{round(wy)})，改用正常寻路")
                _ban_trail(a, pts, "有走不到的点")
                return False
    if dist(pos(a), target) > tol * 3:
        _walk(a, *target, tol, timeout)
    return dist(pos(a), target) <= tol * 3


def _replay_trail(a, start, target, tol, timeout):
    """有一条从目的地附近走到这里附近的轨迹（之前走通的反方向）时，按倒序一个点一个点走回去。
    某个点走不到就放弃回放，交给正常寻路。"""
    mp = (getattr(a, "_last_status", None) or {}).get("map", 0)
    best = None
    for t in _load_trails():
        pts = t.get("pts") or []
        if t.get("map") != mp or len(pts) < 3 or _trail_banned(pts):
            continue
        if math.dist(pts[-1][:2], start[:2]) < TRAIL_END_R and math.dist(pts[0][:2], target[:2]) < TRAIL_END_R:
            best = list(reversed(pts))
            break
    joined = False
    if not best:
        # P82（2026-11-20）：从路线中段接上。B 从 Thelsamar (-5389,-2938) 去 Mangeclaw，第 3 条走通的路线
        # [-5064,-2124]→[-5128,-2996] 起点离 Mangeclaw 87 码、中段离出发点 56 码，但终点离出发点 268 码，
        # 原来的「两端都在 150 码内」不成立，bot 改去直线翻山，两次卡在 [-5321,-2642]
        cands = []
        for t in _load_trails():
            pts = t.get("pts") or []
            if t.get("map") != mp or len(pts) < 3 or _trail_banned(pts) or math.dist(pts[0][:2], target[:2]) >= TRAIL_END_R:
                continue
            rev = list(reversed(pts))
            j = min(range(len(rev)), key=lambda i: math.dist(rev[i][:2], start[:2]))
            dj = math.dist(rev[j][:2], start[:2])
            if dj < TRAIL_JOIN_R and len(rev) - j >= 3 and dj < math.dist(start[:2], target[:2]) / 2:
                cands.append((dj, rev))
        if not cands:
            return False
        best = min(cands, key=lambda c: c[0])[1]
        joined = True
    i0 = min(range(len(best)), key=lambda i: math.dist(best[i][:2], start[:2]))
    if joined and math.dist(best[i0][:2], pos(a)[:2]) > 15:
        log(a, f"[轨迹] 先走到之前走通路线的中段 ({round(best[i0][0])},{round(best[i0][1])})"
               f"（{round(math.dist(best[i0][:2], start[:2]))} 码），再倒着走")
        if not _server_goto(a, *best[i0], 6, min(timeout, 90), 4) and math.dist(pos(a)[:2], best[i0][:2]) > 25:
            log(a, f"[轨迹] 没走到路线中段（还差 {round(math.dist(pos(a)[:2], best[i0][:2]))} 码），改用正常寻路")
            _ban_trail(a, best, "中段走不到")
            return False
    log(a, f"[轨迹] 按之前走通的路线倒着走回 ({round(target[0])},{round(target[1])})（{len(best) - i0} 个点）")
    for wx, wy, wz in best[i0 + 1:]:
        if getattr(a, "_cancel", False):
            return False
        if _walk(a, wx, wy, wz, 6, min(timeout, 45)) > 15:
            if not _server_goto(a, wx, wy, wz, 6, min(timeout, 60), 2):
                log(a, f"[轨迹] 走不到轨迹点 ({round(wx)},{round(wy)})，改用正常寻路")
                _ban_trail(a, best, "有走不到的点")
                return False
    p = pos(a)
    if dist(p, target) > tol * 3:
        _walk(a, *target, tol, timeout)
    return dist(pos(a), target) <= tol * 3


def _server_goto(a, x, y, z, tol=4.0, timeout=90, max_legs=12):
    """Walk to a point. Long routes are split into legs: the server plans only ~500 yd at a
    time, so after each partial leg we re-plan from where we stand. If the last leg can't reach
    the exact floor (e.g. upstairs), we retry with a few other heights."""
    target = (x, y, z)
    no_prog = 0
    for leg in range(max_legs):
        if getattr(a, "_cancel", False):
            return False
        here = pos(a)
        if dist(here, target) <= tol:
            return True
        if dist(here, target) <= 40:
            return _walk(a, x, y, z, tol, timeout) <= tol * 3
        plan = a.call("path_plan", x=x, y=y, z=z)
        if not isinstance(plan, dict):
            return _walk(a, x, y, z, tol, timeout) <= tol * 3
        if has_cliff(plan.get("checkpoints") or []):
            log(a, f"路线 ({round(x)},{round(y)}) 有悬崖落差，放弃这条路")
            return False
        wd = water_dip(plan.get("checkpoints") or [], here, target)
        if wd:
            # P114：15:42 A 去暴风城训练师 Nara Meideros，路线从 Westfall 北岸直线下海，
            # 三人在 (-9301,1123,-19) 溺水。路线中段比起终点都低 15 码以上、又在海平面 8 码以下：当成走海路，不走
            log(a, f"路线 ({round(x)},{round(y)}) 中段在 {[round(v) for v in wd]} 潜到水下，放弃这条路（防溺水）")
            return False
        if plan.get("status") == "complete":
            return _walk(a, x, y, z, tol, timeout) <= tol * 3
        e = plan.get("actual_end")
        if not e or dist(here, (e["x"], e["y"])) < 8:
            # no progress toward this exact point — try other floor heights before giving up
            for dz in (-30, -15, 15, 30):
                alt = a.call("path_plan", x=x, y=y, z=z + dz)
                ae = isinstance(alt, dict) and alt.get("actual_end")
                if isinstance(alt, dict) and (alt.get("status") == "complete" or
                                              (ae and dist(here, (ae["x"], ae["y"])) >= 8)):
                    z = z + dz
                    target = (x, y, z)
                    break
            else:
                log(a, f"path to ({round(x)},{round(y)}) unreachable")
                UNREACH.setdefault(_ukey(x, y), []).append(time.time())   # P62 第 3 条
                return False
            continue
        before_leg = pos(a)
        _walk(a, e["x"], e["y"], e["z"], 6, timeout)      # partial leg, then re-plan
        if dist(pos(a), before_leg) < 3:
            no_prog += 1
            if no_prog >= 2:                                # 连续两段原地不动（卡在地形里）：别再空转 12 段
                # 用户 2026-11-22：牧师 09:00 前后卡在 (-9195,496,z120) 的山坡口袋里，服务器寻路 no_path；一次向前跳
                # 12.7 码就出来了。活着时先朝目标方向往前跳最多 3 次，跳出去就接着走
                if jump_out(a, (x, y, z)):
                    no_prog = 0
                    continue
                log(a, f"去 ({round(x)},{round(y)}) 连续两段走不动，放弃这次寻路"
                       f"（卡在 {[round(v) for v in pos(a)]}）")
                # P52：记下卡住的位置和目的地，2 小时内刷怪选点避开要穿过这里的点
                now = time.time()
                STUCK[:] = [s for s in STUCK if s[4] > now][-30:] + [(x, y, pos(a)[0], pos(a)[1], now + 7200)]
                try:
                    _p = pos(a)
                    note_perm_stuck(_p[0], _p[1], _p[2])
                except Exception:   # noqa: BLE001
                    pass
                return False
        else:
            no_prog = 0
    return dist(pos(a), target) <= tol * 3

# 服务器关机倒计时（benilla #23，api 0.0.1.001898 起）：events 里的 "server: shutdown in <N>s" /
# "server: shutdown cancelled"，以及 look.self.shutdown_in_sec。全进程共用一份；用 globals().get 保留，
# 热重载 lib 时不会把正在进行的倒计时清掉。
SHUTDOWN = globals().get("SHUTDOWN") or {"at": 0.0, "api": None}
# P52：寻路「连续两段走不动」的记录 (目的地 x, y, 卡住处 x, y, 失效时间)，热重载保留
STUCK = globals().get("STUCK") or []

# 用户 2026-11-22「卡点记成永久卡点，回城路线绕开」：11-22 06:00–08:00 全队在暴风城西南山坡 (-9169,569,z200)
# 反复「连续两段走不动」两小时。同一处（25 码内）累计卡 PERM_STUCK_N 次就记成永久卡点（写盘，重启保留），
# 本地寻路的路线经过它时先找绕行点。
PERM_STUCK_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stuck_spots.json")
PERM_STUCK_N = 3
PERM_STUCK_R = 25
PERM_AVOID_R = 20


def _perm_load():
    try:
        return json.load(open(PERM_STUCK_FILE))
    except (OSError, ValueError):
        return []


def note_perm_stuck(x, y, z):
    spots = _perm_load()
    hit = next((s for s in spots if math.dist((s["x"], s["y"]), (x, y)) < PERM_STUCK_R), None)
    if hit:
        hit["n"] = hit.get("n", 1) + 1
        hit["last"] = time.strftime("%Y-%m-%d %H:%M:%S")
    else:
        spots.append({"x": round(x, 1), "y": round(y, 1), "z": round(z, 1), "n": 1,
                      "last": time.strftime("%Y-%m-%d %H:%M:%S")})
    tmp = PERM_STUCK_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(spots, f, ensure_ascii=False)
    os.replace(tmp, PERM_STUCK_FILE)


def perm_stuck_spots():
    """[(x, y, z)]：累计卡了 PERM_STUCK_N 次以上的位置。"""
    return [(s["x"], s["y"], s.get("z", 0)) for s in _perm_load() if s.get("n", 0) >= PERM_STUCK_N]


def _path_hits_stuck(path, start, end):
    """路线经过的第一个永久卡点（起点 / 终点本身就在卡点旁的不算）。"""
    spots = [s for s in perm_stuck_spots() if math.dist(s[:2], start[:2]) > 40 and math.dist(s[:2], end[:2]) > 40]
    for p in path:
        for s in spots:
            if math.dist(p[:2], s[:2]) < PERM_AVOID_R and abs((p[2] if len(p) > 2 else s[2]) - s[2]) < 30:
                return s
    return None


def detour_stuck(nav, mp, start, end, path):
    """路线经过永久卡点时，在卡点两侧找绕行点；找到返回新路线和说明，找不到返回 (path, None)。"""
    s = _path_hits_stuck(path, start, end)
    if not s:
        return path, None
    dx, dy = end[0] - start[0], end[1] - start[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L
    for off in (60, -60, 100, -100, 150, -150, 220, -220):
        vx, vy = s[0] + nx * off, s[1] + ny * off
        try:
            vz = nav.find_height(mp, vx, vy, near_z=s[2])
        except Exception:   # noqa: BLE001
            vz = None
        if vz is None:
            continue
        a = nav.find_path(mp, start, (vx, vy, vz))
        b = nav.find_path(mp, (vx, vy, vz), end)
        if not a or not b:
            continue
        cand = a + b[1:]
        if math.dist(cand[-1][:2], end[:2]) > 15 or _path_hits_stuck(cand, start, end):
            continue
        return cand, f"绕开永久卡点 {[round(s[0]), round(s[1])]}（经 {[round(vx), round(vy)]}）"
    return path, f"路线经过永久卡点 {[round(s[0]), round(s[1])]}，没找到绕行点"


def jump_out(a, target, tries=3):
    """卡在地形口袋里时朝 target 方向向前跳（jump mode=forward），每次跳完看服务器能不能规划到 target。
    跳出 5 码以上且路线不再是 no_path 就算出来了。死了（灵魂）跳不了，返回 False。每人 2 分钟最多一轮。"""
    if time.time() - getattr(a, "_jump_out_t", 0) < 120:
        return False
    a._jump_out_t = time.time()
    p0 = pos(a)
    for _ in range(tries):
        here = pos(a)
        ang = math.atan2(target[1] - here[1], target[0] - here[0])
        r = a.call("jump", mode="forward", facing=ang)
        if not (isinstance(r, dict) and r.get("ok")):
            return False                         # 灵魂 / 飞行中 / 服务器不支持
        time.sleep(1.8)
        now = pos(a)
        pl = a.call("path_plan", x=target[0], y=target[1], z=target[2])
        st = pl.get("status") if isinstance(pl, dict) else None
        if dist(now, p0) > 5 and st in ("complete", "partial"):
            e = pl.get("actual_end") or {}
            if st == "complete" or (e and dist(now, (e.get("x", now[0]), e.get("y", now[1]))) > 15):
                log(a, f"[脱困] 往前跳出卡点 {[round(v) for v in p0]} → {[round(v) for v in now]}，接着走")
                return True
    return False


def note_shutdown(secs):
    at = time.time() + float(secs)
    if not SHUTDOWN["at"] or abs(SHUTDOWN["at"] - at) > 5:
        print(f"[shutdown] 服务器 {int(secs)} 秒后关机", flush=True)
    SHUTDOWN["at"] = at


def note_shutdown_cancel():
    if SHUTDOWN["at"]:
        print("[shutdown] 服务器取消了关机", flush=True)
    SHUTDOWN["at"] = 0.0


def look(a, **kw):
    r = a.call("look", **kw)
    if isinstance(r, dict):
        me = r.get("self")
        if isinstance(me, dict) and me.get("shutdown_in_sec") is not None:
            note_shutdown(me["shutdown_in_sec"])
    return r.get("entities", []) if isinstance(r, dict) else []


def goto_entity(a, e, tol=3.5):
    x, y, z = e["pos"]
    return goto(a, x, y, z, tol=tol)


def accept_all_quests(a, radius=80):
    """Visit every nearby NPC with available quests and accept them all."""
    accepted = []
    seen = set()
    while True:
        givers = [e for e in look(a, limit=60)
                  if e.get("quest_status") == "available" and e["id"] not in seen
                  and e["distance"] <= radius]
        if not givers:
            return accepted
        g = min(givers, key=lambda e: e["distance"])
        seen.add(g["id"])
        goto_entity(a, g)
        r = a.call("interact", target=g["id"])
        if isinstance(r, dict) and r.get("error"):
            log(a, g["name"], "interact error:", r["error"])
            continue
        for q in r.get("quests_available", []):
            res = a.call("accept_quest", target=g["id"], quest=q["id"])
            ok = not (isinstance(res, dict) and res.get("error"))
            log(a, f"accept {q.get('title', q['id'])} from {g['name']}:", "OK" if ok else res)
            if ok:
                accepted.append(q["id"])
        seen.discard(g["id"]) if r.get("quests_available") else None


def turn_in_all(a, radius=80):
    """Turn in every completable quest at nearby NPCs."""
    done = []
    for e in look(a, limit=60):
        if e.get("kind") != "npc" or e["distance"] > radius or "quest" not in e.get("can", []):
            continue
        if e.get("quest_status") not in ("completable", "complete", "reward"):
            continue
        goto_entity(a, e)
        r = a.call("interact", target=e["id"])
        for q in (r.get("quests_completable", []) if isinstance(r, dict) else []):
            kw = {}
            if q.get("reward_choices"):
                kw["reward"] = q["reward_choices"][0]["index"]
            res = a.call("complete_quest", target=e["id"], quest=q["id"], **kw)
            log(a, f"turn in {q.get('title', q['id'])}:", res)
            done.append(q["id"])
    return done

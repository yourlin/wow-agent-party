"""Shared helpers: movement, perception, quest pickup/turn-in."""
import math
import time

from mcp import Agent


def log(a, *msg):
    print(f"[{time.strftime('%H:%M:%S')}][a{a.n}]", *msg, flush=True)


class UnderAttack(Exception):
    """Raised inside a walk when something is hitting us — combat logic must take over."""


def pos(a):
    st = a.call("status")
    a._last_status = st
    p = st["pos"]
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
    if math.dist(path[-1][:2], (x, y)) > 15:
        log(a, f"[nav] 本地网格到不了 ({round(x)},{round(y)})，终点差 {round(math.dist(path[-1][:2], (x, y)))} 码")
    if _path_has_cliff(path):
        log(a, f"[nav] 路线有悬崖落差，放弃 ({round(x)},{round(y)})")
        return False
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


def goto(a, x, y, z, tol=4.0, timeout=90, max_legs=12):
    """Walk somewhere. Stops early (returns False) if we get attacked or die on the way, so the
    caller's combat/death logic runs instead of us walking on while being hit."""
    try:
        if math.dist(pos(a)[:2], (x, y)) > 40:
            r = nav_goto(a, x, y, z, tol, timeout)
            if r is not None:
                if r or dist(pos(a), (x, y, z)) <= tol * 3:
                    return r
        return _server_goto(a, x, y, z, tol, timeout, max_legs)
    except UnderAttack:
        log(a, "赶路时被攻击，停下来战斗")
        return False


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
                return False
            continue
        before_leg = pos(a)
        _walk(a, e["x"], e["y"], e["z"], 6, timeout)      # partial leg, then re-plan
        if dist(pos(a), before_leg) < 3:
            no_prog += 1
            if no_prog >= 2:                                # 连续两段原地不动（卡在地形里）：别再空转 12 段
                log(a, f"去 ({round(x)},{round(y)}) 连续两段走不动，放弃这次寻路"
                       f"（卡在 {[round(v) for v in pos(a)]}）")
                # P52：记下卡住的位置和目的地，2 小时内刷怪选点避开要穿过这里的点
                now = time.time()
                STUCK[:] = [s for s in STUCK if s[4] > now][-30:] + [(x, y, pos(a)[0], pos(a)[1], now + 7200)]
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

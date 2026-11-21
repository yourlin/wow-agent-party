"""坐矿道地铁（Deeprun Tram，map 369）在暴风城和铁炉堡之间赶路。

2026-11-20 api 0.0.1.001917（benilla#39）：上车用 board_transport {id}（车 state=docked、站在车旁 15 码内同一高度），
下车用 leave_transport（车停靠时）；look.transports 带 state / departs_in_sec。下面是旧办法（老服务器回退用）：
  - 上车：车停靠时 move_to 到车厢的 x/y、站台地面的 z（look 里车的 z 比地面高约 7）；status.transport.on 变 true。
  - 下车：车停在另一端时 move_to 到站台上车外的一点；事件「transport: stepping off」，transport.on 变 false。
  - 两端：暴风城端车停在 y≈2490.6、下车点 x=20；铁炉堡端车停在 y≈10.0、下车点 x=-1；站台地面 z≈-3.9。
进出口（AreaTrigger.dbc）：
  暴风城矮人区 2173 (-8346.5, 514.0, 96.6) r10 → 地铁暴风城端；出口 2171 (80.2, 2490.9, -1.9)
  铁炉堡侏儒区 2175 (-4840.3, -1330.5, 508.2) r10 → 地铁铁炉堡端；出口 2166 (76.0, 10.5, -4.3)
船和飞艇：服务器还没修好，不坐（用户 2026-11-20）。

maybe_tram(m, party, dest) 由 brain.maybe_hearth 在飞行之后、炉石之前调用：出发点和目的地分在暴风城一侧和铁炉堡一侧、
坐地铁比直线步行省 TRAM_MIN_SAVE 码以上才坐。全程最多 TRAM_TIMEOUT 秒；任何一步失败就走回出口、记录原因、
30 分钟内不再坐，并返回 False，让调用方照旧处理（不步行跨山）。
"""
import math
import threading
import time

from lib import goto, log

TRAM_MAP = 369
TRAM_ENABLED = True      # 2026-11-20 15:20：服务器 api 0.0.1.001917 上线了 board_transport / leave_transport（benilla#39），
# 用户说新版本上线后交通工具就能用。上下车改用这两个工具；第一趟由 B 转场时坐，失败会走回出口、30 分钟内不再坐。
# 船和飞艇服务器也修了（同一版本），但 bot 还没有坐船 / 飞艇的代码。
SW_IN, IF_IN = (-8346.5, 514.0, 96.6), (-4840.3, -1330.5, 508.2)
END = {   # 地铁里的两端：车停靠的 y、下车点 x、出口
    "SW": {"y": 2490.6, "off_x": 20.0, "exit": (80.2, 2490.9, -1.9)},
    "IF": {"y": 9.98, "off_x": -1.0, "exit": (76.0, 10.5, -4.3)},
}
FLOOR_Z = -3.9
TRAM_COST = 450          # 坐一趟（等车 + 车程约 1 分钟）折算成步行码数
TRAM_MIN_SAVE = 700
TRAM_TIMEOUT = 900
TRAM_PARK = 1800
DOCK_TOL = 30            # 列车 3 节车厢连着，停靠时车厢在停靠点 ±20 码（IF 端 y≈-10 / 10 / 30）
GATHER_OK = 30           # P129：进站前每个人离入口要在这么近内
GATHER_MAX = 6           # P129：连续这么多轮没走到入口才按失败处理
INDEP_R = 250            # 用户 2026-11-20：队长离地铁口这么近以内，进站 / 上下车 / 出站都各走各的，不跟随队长


def side(p):
    """'SW'：暴风城一侧（艾尔文、西部荒野、赤脊、暮色……）；'IF'：铁炉堡一侧（丹莫罗、洛克莫丹、湿地南部）；否则 None。"""
    x = p[0]
    if x < -7300:
        return "SW"
    if -6800 < x < -3000:
        return "IF"
    return None


def _d(a, b):
    return math.dist(a[:2], b[:2])


def worth(pos, dest):
    """(省多少码, 入口, 出站后在哪一侧出来)；不值得坐就返回 None。"""
    a, b = side(pos), side(dest)
    if not a or not b or a == b:
        return None
    ent, out = (SW_IN, IF_IN) if a == "SW" else (IF_IN, SW_IN)
    cost = _d(pos, ent) + TRAM_COST + _d(out, dest)
    saved = _d(pos, dest) - cost
    return (saved, ent, "IF" if a == "SW" else "SW") if saved >= TRAM_MIN_SAVE else None


def _st(x):
    s = x.a.call("status")
    return s if isinstance(s, dict) else {}


def _map(x):
    return _st(x).get("map")


def _on(x):
    return bool((_st(x).get("transport") or {}).get("on"))


def _cars(x):
    r = x.a.call("look", limit=40)
    ts = (r.get("transports") if isinstance(r, dict) else None) or []
    return [t for t in ts if t.get("type") == "tram" and t.get("pos")]


def _pos(t):
    p = t["pos"]
    return (p["x"], p["y"], p.get("z", 0)) if isinstance(p, dict) else tuple(p)


def _parallel(fn, xs):
    out = {}

    def run(x):
        try:
            out[x.name] = fn(x)
        except Exception as ex:   # noqa: BLE001
            out[x.name] = False
            log(x.a, f"[地铁] 出错：{repr(ex)[:100]}")
    ts = [threading.Thread(target=run, args=(x,), daemon=True) for x in xs]
    [t.start() for t in ts]
    [t.join(240) for t in ts]
    return out


def _enter(x, ent):
    goto(x.a, *ent, tol=3, timeout=240)
    end = time.time() + 40
    tries = 0
    while time.time() < end:
        if _map(x) == TRAM_MAP:
            return True
        tries += 1
        if tries >= 2:
            # api 001926（服务器 changelog）：enter_dungeon 能在车站入口直接进地铁，走不到传送点正中时用它
            r = x.a.call("enter_dungeon")
            if not (isinstance(r, dict) and r.get("error")):
                time.sleep(3)
                continue
            log_every_tram(x, "enter", f"[地铁] enter_dungeon 进站失败：{str(r.get('error'))[:100]}")
        x.a.call("move_to", x=ent[0], y=ent[1], z=ent[2])       # 站到传送点正中
        time.sleep(4)
    return False


def _exit(x, end):
    goto(x.a, *END[end]["exit"], tol=2, timeout=90)
    t = time.time() + 40
    tries = 0
    while time.time() < t:
        if _map(x) == 0:
            return True
        tries += 1
        if tries >= 2:
            # api 001926：在地铁地图里离出站传送门约 60 码内，enter_dungeon 直接出站（left:true）
            r = x.a.call("enter_dungeon")
            if not (isinstance(r, dict) and r.get("error")):
                time.sleep(3)
                continue
            log_every_tram(x, "exit", f"[地铁] enter_dungeon 出站失败：{str(r.get('error'))[:100]}")
        ex = END[end]["exit"]
        x.a.call("move_to", x=ex[0], y=ex[1], z=ex[2])
        time.sleep(4)
    return False


_TLOG = {}


def log_every_tram(x, key, msg, secs=120):
    k = (x.name, key)
    if time.time() - _TLOG.get(k, 0) >= secs:
        _TLOG[k] = time.time()
        log(x.a, msg)


def _docked(x, end):
    """这一端停着的车。api 0.0.1.001917 起 look.transports 带 state（docked / moving）；没有 state 时退回
    「两次看位置不变、y 在停靠点附近」的老办法。"""
    cars = [t for t in _cars(x) if abs(_pos(t)[1] - END[end]["y"]) < DOCK_TOL]
    if any("state" in t for t in cars):
        ok = [t for t in cars if t.get("state") == "docked" and (t.get("departs_in_sec") is None
                                                                  or t.get("departs_in_sec") >= 4)]
        return ok[0] if ok else None
    first = {t.get("id"): _pos(t) for t in cars}
    if not first:
        return None
    time.sleep(2)
    for t in _cars(x):
        p = _pos(t)
        q = first.get(t.get("id"))
        if q and _d(p, q) < 0.5 and abs(p[1] - END[end]["y"]) < DOCK_TOL:
            return t
    return None


def _board(x, car):
    """benilla#39（api 0.0.1.001917）：board_transport 一步上车。先站到车旁站台（15 码内、同一高度）。"""
    cx, cy, _ = _pos(car)
    off = END[_end_of(cy)]["off_x"]
    px = cx + max(-8.0, min(8.0, off - cx))            # 车厢往站台那边 8 码内（board_transport 要 15 码内、同一高度）
    x.a.call("move_to", x=px, y=cy, z=FLOOR_Z)
    time.sleep(3)
    r = x.a.call("board_transport", id=car["id"])
    if isinstance(r, dict) and r.get("error") and "unknown tool" in str(r.get("error")).lower():
        x.a.call("move_to", x=cx, y=cy, z=FLOOR_Z)       # 老服务器：走上车
        time.sleep(4)
    return _on(x)


def _end_of(y):
    return min(END, key=lambda k: abs(END[k]["y"] - y))


def _ride(members, start, end, deadline):
    """全队在 start 端上同一节车，坐到 end 端下车（board_transport / leave_transport）。"""
    lead = members[0]
    # 2026-11-20 20:31–20:36：进站后站在出口 (69,10)，离车厢约 65 码，look.transports 一直是空的（车厢只在近处才列出），
    # 等了 5 分钟一趟都没看到。先全队站到站台边（下车点 x、停靠点 y），再等车
    plat = (END[start]["off_x"], END[start]["y"], FLOOR_Z)
    _parallel(lambda x: x.a.call("move_to", x=plat[0], y=plat[1], z=plat[2]), members)
    time.sleep(8)
    while time.time() < deadline:
        car = _docked(lead, start)
        if not car:
            time.sleep(3)
            continue
        on = _parallel(lambda x, car=car: _board(x, car), members)
        if all(on.values()):
            log(lead.a, f"[地铁] 全队上车（{car.get('name') or car.get('id')}）")
            break
        log(lead.a, f"[地铁] 有人没上车（{[k for k, v in on.items() if not v]}），都下来等下一趟")
        _parallel(lambda x: x.a.call("leave_transport") if _on(x) else None, members)
        time.sleep(10)
    else:
        return False
    # 车开到另一端：look 里自己这节车 state=docked、在 end 端停靠点附近（没有 state 时看自己的 y 两次不变）
    last = None
    while time.time() < deadline:
        p = _st(lead).get("pos") or {}
        cur = (p.get("x", 0), p.get("y", 0))
        if abs(cur[1] - END[end]["y"]) < DOCK_TOL and _docked(lead, end) is not None:
            break
        if abs(cur[1] - END[end]["y"]) < DOCK_TOL and last and math.dist(cur, last) < 0.5 \
                and not any("state" in t for t in _cars(lead)):
            break
        last = cur
        time.sleep(3)
    else:
        return False
    for _ in range(4):
        _parallel(lambda x: x.a.call("leave_transport") if _on(x) else None, members)
        time.sleep(3)
        if not any(_parallel(_on, members).values()):
            log(lead.a, "[地铁] 全队下车")
            return True
    return False


def allowed(party, pos, dest):
    """只在这两种情况坐地铁（2026-11-20：A 为了 6000 码外的送信任务被地铁带去了铁炉堡，不是用户要的）：
    1) 转场中（migrate.py 设 party._tram_ok）；2) 回自己的一侧：炉石点在目的地那一侧、人在另一侧（走错了往回走）。
    TRAM_ENABLED=False 时一律不坐（用户 2026-11-20 10:20：地铁迟点再坐，还有问题）；rescue 出站照常。"""
    if not TRAM_ENABLED:
        return False
    if getattr(party, "_tram_ok", False):
        return True
    home = getattr(party, "home", None)
    return bool(home) and side(home) == side(dest) and side(pos) not in (None, side(home))


def _approach(lead, ent, back=18.0):
    """2026-11-20 20:17：集合点直接用传送点（AreaTrigger 半径 10 码），队长走到就被传进地铁，跟随的法师留在铁炉堡。
    集合点改成从队长到入口的寻路路线上、入口前 back 码的那一点（不在传送范围内）；规划不了就用入口本身。"""
    try:
        plan = lead.a.call("path_plan", x=ent[0], y=ent[1], z=ent[2])
        cps = [(c["x"], c["y"], c["z"]) for c in (plan.get("checkpoints") or [])] if isinstance(plan, dict) else []
    except Exception:   # noqa: BLE001
        cps = []
    if len(cps) < 2:
        return ent
    acc = 0.0
    for a, b in zip(reversed(cps[:-1]), reversed(cps[1:])):
        seg = _d(a, b)
        if acc + seg >= back:
            t = (back - acc) / seg if seg else 0
            return (b[0] + (a[0] - b[0]) * t, b[1] + (a[1] - b[1]) * t, b[2] + (a[2] - b[2]) * t)
        acc += seg
    return cps[0]


def maybe_tram(m, party, dest):
    w = worth(m.pos, dest) if dest and m.map == 0 else None
    if not w or not allowed(party, m.pos, dest):
        return False
    if time.time() < getattr(party, "_tram_park", 0) or any(x.st.get("combat") for x in party.members):
        return False
    saved, ent, out = w
    start = "SW" if ent == SW_IN else "IF"
    members = list(party.members)
    log(m.a, f"[地铁] 全队坐矿道地铁去{'铁炉堡' if out == 'IF' else '暴风城'}一侧（少走约 {round(saved)} 码）")
    deadline = time.time() + TRAM_TIMEOUT
    got = party.grab_followers()
    ok = False
    party._tram_active = True
    try:
        meet = _approach(m, ent)
        if _d(m.pos, ent) > INDEP_R:
            party.gather(meet)                    # 离地铁口还远：照常全队长途赶路，到附近再各自行动
            return True
        # 用户 2026-11-20：坐交通工具时每个人自己行动，不追队长。关掉服务器跟随，各自走到地铁口前的集合点
        try:
            party._unfollow_all()
        except Exception:   # noqa: BLE001
            pass
        _parallel(lambda x: goto(x.a, *meet, tol=5, timeout=120, max_legs=6) if _d(x.pos, meet) > 6 else True,
                  members)
        # P129 第 2 条：18:42 长途跟随到时限后各走各的，tram._enter 再走 4 分钟，两人离入口还有约 1000 码就判
        # 「没进地铁」、停 30 分钟。集合后先核对距离：有人离入口 >GATHER_OK 码就不进站、不记失败，
        # 下一轮接着集合（连续 GATHER_MAX 轮还没到才按失败处理）
        for x in members:
            x.status()
        far = [(x.name, round(_d(x.pos, ent))) for x in members if x.map != 0 or _d(x.pos, ent) > GATHER_OK]
        if far:
            n = getattr(party, "_tram_gather_n", 0) + 1
            party._tram_gather_n = n
            if n < GATHER_MAX:
                log(m.a, f"[地铁] 还没走到地铁口（{far}），先不进站，下一轮接着走（第 {n}/{GATHER_MAX} 次）")
                return True
            raise RuntimeError(f"连续 {n} 轮没走到地铁口：{far}")
        party._tram_gather_n = 0
        inside = _parallel(lambda x: _enter(x, ent), members)
        if not all(inside.values()):
            raise RuntimeError(f"没进地铁：{[k for k, v in inside.items() if not v]}")
        if not _ride(members, start, out, deadline):
            raise RuntimeError("超时没坐上 / 没到站")
        left = _parallel(lambda x: _exit(x, out), members)
        if not all(left.values()):
            raise RuntimeError(f"没走出地铁：{[k for k, v in left.items() if not v]}")
        for x in members:
            x.status()
        ok = True
        log(m.a, f"[地铁] 全队已到{'铁炉堡' if out == 'IF' else '暴风城'}")
    except Exception as ex:   # noqa: BLE001
        party._tram_park = time.time() + TRAM_PARK
        party._tram_gather_n = 0
        log(m.a, f"[地铁] 失败：{str(ex)[:120]}；30 分钟内不坐，先回地面")
        for x in members:          # 留在地铁里的人从最近的一端出去
            try:
                if _map(x) == TRAM_MAP:
                    if _on(x):
                        x.a.call("leave_transport")      # 只在停靠时成功；车在开就留在车上，交给 rescue 到站再下
                        time.sleep(3)
                    y = (_st(x).get("pos") or {}).get("y", 0)
                    _exit(x, "SW" if abs(y - END["SW"]["y"]) < abs(y - END["IF"]["y"]) else "IF")
            except Exception:   # noqa: BLE001
                pass
    finally:
        party._tram_active = False
        party.release(got)
    return ok


def rescue(x, party):
    """每个角色每轮调用：人在地铁地图里、又不是正在坐地铁，就走出去（坐在车上就等车停靠再下车）。
    出口选离自己近的一端。返回 True 表示这一轮已处理。"""
    st = _st(x)
    if st.get("map") != TRAM_MAP or getattr(party, "_tram_active", False):
        return False
    p = st.get("pos") or {}
    y = p.get("y", 0)
    end = "SW" if abs(y - END["SW"]["y"]) < abs(y - END["IF"]["y"]) else "IF"
    if (st.get("transport") or {}).get("on"):
        if abs(y - END[end]["y"]) < DOCK_TOL:
            r = x.a.call("leave_transport")          # api 001917：停靠时一步下到最近的站台
            if isinstance(r, dict) and r.get("error") and "unknown tool" in str(r.get("error")).lower():
                x.a.call("move_to", x=END[end]["off_x"], y=y, z=FLOOR_Z)
            log(x.a, f"[地铁] 车到{'暴风城' if end == 'SW' else '铁炉堡'}端，下车")
        time.sleep(3)
        return True
    log(x.a, f"[地铁] 人还在地铁里（y={round(y)}），从{'暴风城' if end == 'SW' else '铁炉堡'}端出去")
    _exit(x, end)
    return True

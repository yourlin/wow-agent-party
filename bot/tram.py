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
TRAM_PARK = 600    # 用户 2026-11-28：改成各自上车后失败少了，失败冷却 30 → 10 分钟（冷却期间路线不要再走进地铁口，见 brain P682）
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


ST_TIMEOUT = 10     # P747：地铁里 status 的读超时（秒），默认 60 秒会让队长线程 3 分钟无日志


def _st(x):
    # P747：status 在地铁地图里服务器偶尔慢，读超时 60 秒 + 重试一次会卡 3 分钟无日志；
    # 这里把当前线程这条连接的超时临时改成 ST_TIMEOUT，超时就记日志、返回空（不重试，调用方下一轮再读）
    c = None
    try:
        import mcp
        c = mcp._conn(x.a.n)
        c.timeout = ST_TIMEOUT
        if c.sock is not None:
            c.sock.settimeout(ST_TIMEOUT)
    except Exception:   # noqa: BLE001
        c = None
    try:
        s = x.a.call("status")
        return s if isinstance(s, dict) else {}
    except Exception as ex:   # noqa: BLE001
        if c is None:
            raise
        log_every_tram(x, "st_to", f"[P747][地铁] status {ST_TIMEOUT} 秒内没返回：{repr(ex)[:80]}，这一轮当作没读到", 30)
        return {}
    finally:
        if c is not None:
            try:
                c.timeout = 60
                if c.sock is not None:
                    c.sock.settimeout(60)
            except Exception:   # noqa: BLE001
                pass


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
    # P674：map 369 里本地和服务器寻路都不支持，goto 会盲走最长 30 分钟且无日志；这里只用 move_to + enter_dungeon，总时限 60 秒
    ex = END[end]["exit"]
    # P694：限时按离门距离算（实测走约 4 码/秒，60 秒只走 240 码，门在 500 码外就必超时）；上限 200 秒
    try:
        _p0 = _st(x).get("pos") or {}
        _d0 = math.dist((_p0.get("x", 0), _p0.get("y", 0)), ex[:2])
        _lim = min(200, max(60, _d0 / 4 + 20))
    except Exception:   # noqa: BLE001
        _lim = 60
    t = time.time() + _lim
    r = None
    called = False
    while time.time() < t:
        st = _st(x)
        if st.get("map") == 0:
            return True
        p = st.get("pos") or {}
        d = math.dist((p.get("x", 0), p.get("y", 0)), ex[:2])
        if d <= 60:
            # api 001926：在地铁地图里离出站传送门约 60 码内，enter_dungeon 直接出站（left:true）
            r = x.a.call("enter_dungeon")
            called = True
            if isinstance(r, dict) and not r.get("error") and r.get("left"):
                time.sleep(2)
                continue
            if isinstance(r, dict) and r.get("error"):
                log_every_tram(x, "exit", f"[地铁] enter_dungeon 出站失败：{str(r.get('error'))[:100]}")
            else:       # P674：left 不是 true 时原来静默，把完整返回记下来
                log_every_tram(x, "exit_r", f"[P674][地铁] enter_dungeon 未出站，返回 {str(r)[:200]}", 20)
        x.a.call("move_to", x=ex[0], y=ex[1], z=ex[2])
        time.sleep(3)
    try:
        p = _st(x).get("pos") or {}
        _dd = round(math.dist((p.get('x', 0), p.get('y', 0)), ex[:2]))
        # P694：没调用过 enter_dungeon 时不再写「返回 None」
        _tail = f"enter_dungeon 返回 {str(r)[:200]}" if called else "还没到 60 码内，未调用 enter_dungeon"
        log_every_tram(x, "exit_to", f"[P694][P674][地铁] 出站超时（限时 {round(_lim)} 秒）：位置 ({round(p.get('x', 0))},{round(p.get('y', 0))}) "
                                     f"离门 {_dd} 码，{_tail}", 30)
    except Exception:   # noqa: BLE001
        pass
    return _map(x) == 0


_TLOG = {}
_RESCUE_T0 = {}     # P674：角色名 → 进入 rescue 的起始时间
_HEARTH_T = {}      # P674：角色名 → 上次在 369 里读炉石的时间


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
    x._tram_err = str(r.get("error"))[:100] if isinstance(r, dict) and r.get("error") else None
    # P745（随 P748 放行地铁先做）：把 board_transport 返回写日志，区分车不在站 / 15 码外 / 高度不同 / 服务器拒绝
    try:
        log_every_tram(x, "p745_board", f"[P745] [地铁] {x.name} board_transport 返回 {str(r)[:200]}；车 {car.get('state')} "
                                         f"departs_in_sec={car.get('departs_in_sec')}", 60)
    except Exception:   # noqa: BLE001
        pass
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
        _errs = {x.name: getattr(x, "_tram_err", None) for x in members if not on.get(x.name)}
        log(lead.a, f"[地铁] 有人没上车（{[k for k, v in on.items() if not v]}，原因 {_errs}），都下来等下一趟")
        _parallel(lambda x: x.a.call("leave_transport") if _on(x) else None, members)
        # 用户 2026-11-28「坐完地铁出地铁站都在发呆」：22:05 第一次只有法师没上车，全队下车后 22:06–22:18 连续 11 趟
        # 五个人全都没上车，最后超时放弃、30 分钟不坐。下车后人停在车厢边 / 轨道上，不在站台（board_transport 要同一高度、
        # 15 码内）。下车后先全队走回站台再等下一趟
        _parallel(lambda x: x.a.call("move_to", x=plat[0], y=plat[1], z=plat[2]), members)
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


def _ride_one(x, start, end, deadline):
    """用户 2026-11-28「坐交通工具的时候，靠近交通工具应该分头行动」：每个人自己等车、上车、坐到另一端下车，
    不再「有一个人没上车全队都下来」（22:05–22:19 那样 12 趟都没走成）。没赶上这一趟的人等下一趟。"""
    plat = (END[start]["off_x"], END[start]["y"], FLOOR_Z)
    tries = 0
    while time.time() < deadline:
        # P747：等车 / 坐车循环每 30 秒一行日志，出现无日志卡顿时能看出卡在哪
        log_every_tram(x, "p747_ride", f"[P747][地铁] {x.name} 等车/坐车中，剩 {round(deadline - time.time())} 秒", 30)
        if not _on(x):
            car = _docked(x, start)
            if not car:
                _p = _st(x).get("pos") or {}
                if _d((_p.get("x", 0), _p.get("y", 0)), plat) > 12:
                    x.a.call("move_to", x=plat[0], y=plat[1], z=plat[2])
                time.sleep(3)
                continue
            if not _board(x, car):
                tries += 1
                if tries >= 6:      # P745：连续 6 次没赶上就放弃，交给 maybe_tram 记失败 + _tram_park，不转满 TRAM_TIMEOUT
                    log(x.a, f"[P745] [地铁] {x.name} 连续 {tries} 次没上车，放弃")
                    return False
                log_every_tram(x, "ride1", f"[地铁] {x.name} 没赶上这一趟（{getattr(x, '_tram_err', None)}），回站台等下一趟（第 {tries} 次）", 60)
                x.a.call("move_to", x=plat[0], y=plat[1], z=plat[2])
                time.sleep(5)
                continue
            log(x.a, f"[地铁] {x.name} 上车了")
        # 在车上：等车停到另一端再下车
        p = _st(x).get("pos") or {}
        if abs(p.get("y", 0) - END[end]["y"]) < DOCK_TOL and _docked(x, end) is not None:
            for _ in range(4):
                x.a.call("leave_transport")
                time.sleep(3)
                if not _on(x):
                    log(x.a, f"[地铁] {x.name} 到站下车")
                    return True
        time.sleep(3)
    return False


def allowed(party, pos, dest):
    """只在这两种情况坐地铁（2026-11-20：A 为了 6000 码外的送信任务被地铁带去了铁炉堡，不是用户要的）：
    1) 转场中（migrate.py 设 party._tram_ok）；2) 回自己的一侧：炉石点在目的地那一侧、人在另一侧（走错了往回走）。
    TRAM_ENABLED=False 时一律不坐（用户 2026-11-20 10:20：地铁迟点再坐，还有问题）；rescue 出站照常。"""
    if not TRAM_ENABLED:
        return False
    if getattr(party, "_tram_ok", False):
        return True
    # 用户 2026-12-01「不准不让去副本」：20:25 执行用户指令（去死亡矿井）时 _tram_ok=False、炉石在铁炉堡一侧，地铁被拒，
    # 改成从米奈希尔步行 7855 码。有用户指令在执行时，跨两侧就坐地铁
    if (party.__dict__.get("_order") or {}).get("do"):
        return True
    # P682：路线指针在第 399 步（前往 Wetlands，铁炉堡一侧）时 _tram_ok 旗已被 leader_tick 清掉 / 没再置位，
    # allowed 判假，队长改走路，寻路第一段穿过暴风城地铁口进 369（一个半小时 3 次）。不依赖旗：路线步骤目的地和人不在同一侧就放行
    try:
        # P748：原来写死 route_i == 399，指针过了 399/400 后一律拒绝，P214 改走陆路翻进 Burning Steppes。改成 >= 399（或 _wet_trip）
        _ri748 = getattr(party, "route_i", None)
        if (party.__dict__.get("_wet_trip") or (isinstance(_ri748, int) and _ri748 >= 399)) \
                and side(dest) == "IF" and side(pos) == "SW":
            if time.time() - getattr(party, "_p682_log", 0) > 300:
                party._p682_log = time.time()
                try:
                    log(party.leader.a, "[P682] 路线 399 去铁炉堡一侧、人在暴风城一侧，放行坐地铁（不看 _tram_ok）")
                except Exception:   # noqa: BLE001
                    pass
            return True
    except Exception as ex682:   # noqa: BLE001
        print("[P682] allowed 判断出错", repr(ex682)[:80])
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
    if not w:
        return False
    # P675：worth 有值却被 allowed / _tram_park 静默拒掉，复查时分不清队长走路进地铁口是不是因为这里。限频记一行原因
    try:
        _ok = allowed(party, m.pos, dest)
        _pk = getattr(party, "_tram_park", 0) - time.time()
        if (not _ok or _pk > 0) and time.time() - getattr(party, "_p675_log", 0) > 120:
            party._p675_log = time.time()
            _home = getattr(party, "home", None)
            log(m.a, f"[P675] [地铁] 不坐：TRAM_ENABLED={TRAM_ENABLED} _tram_ok={getattr(party, '_tram_ok', False)} "
                     f"home侧={side(_home) if _home else None} 我侧={side(m.pos)} 目的侧={side(dest)} "
                     f"_tram_park剩{max(0, round(_pk))}秒 省{round(w[0])}码")
    except Exception as ex675:   # noqa: BLE001
        log(m.a, f"[P675] 不坐原因记录出错：{repr(ex675)[:80]}")
    if not allowed(party, m.pos, dest):
        return False
    if time.time() < getattr(party, "_tram_park", 0):
        return False
    if any(x.st.get("combat") for x in party.members):
        # P438：15:18 战斗中直接 return False，行程退化成从铁炉堡一侧步行去暴风城，穿进 Searing Gorge（47–48 级）死 3 人。
        # 战斗中只推迟这趟地铁（返回 True 让上层本 tick 不往下走普通赶路），战斗结束后下一轮再坐
        if time.time() - getattr(party, "_tram_defer_log", 0) > 120:
            party._tram_defer_log = time.time()
            log(m.a, "[地铁] 有队员在战斗，推迟坐地铁，不退化成步行")
        return True
    saved, ent, out = w
    start = "SW" if ent == SW_IN else "IF"
    members = list(party.members)
    # P671：长途赶路去地铁口的出发段原来不查路线风险（P590 只查「走去飞行点」），orders 去 Wetlands 时 10 分钟 3 次
    # 走进 Redridge 营地死亡圈又被 P314/P573 撤回。出发前沿路线查死亡点 / 高级怪；险就先按「步行很慢」试飞，
    # 飞不了就停坐地铁 10 分钟；同一赶路 10 分钟内已被全队撤退 ≥2 次也不再第三次出发
    try:
        if _d(m.pos, ent) > INDEP_R:
            import sys
            _b = sys.modules.get("brain")
            _now = time.time()
            _ab = getattr(party, "_trip_abort", None)
            _hist = [t for t in getattr(party, "_p671_aborts", []) if _now - t < 600]
            if _ab and _now - _ab[0] < 600 and _ab[0] not in _hist:
                _hist.append(_ab[0])
            party._p671_aborts = _hist
            _why = None
            if len(_hist) >= 2:
                _why = f"10 分钟内已被全队撤退 {len(_hist)} 次"
            else:
                _why = party._p590_route_risk("地铁口", ent)
            if _why:
                party._walk_slow = 4.0
                try:
                    _flew = _b is not None and _b.maybe_fly(m, party, ent)
                finally:
                    party._walk_slow = 1.0
                if _flew:
                    log(m.a, f"[P671] 去地铁口的路线{_why}，改飞行")
                    return True
                party._tram_park = _now + 600
                party._p671_aborts = []
                log(m.a, f"[P671] 去地铁口的路线{_why}，飞行也到不了，10 分钟内不坐地铁、不步行去地铁口")
                return False
    except Exception as ex671:   # noqa: BLE001
        log(m.a, f"[P671] 地铁出发前路线检查出错：{repr(ex671)[:80]}")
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
        # P686：map != 0 的人坐标不同图，距离是假值，写 map 不写码数
        far = [(x.name, f"map {x.map}" if x.map != 0 else round(_d(x.pos, ent))) for x in members if x.map != 0 or _d(x.pos, ent) > GATHER_OK]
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
        # 用户 2026-11-28：每人各自坐车、各自出站；全部走出地铁（副本地图 369）之后，maybe_tram 的 finally
        # 才 release，恢复跟随
        rode = _parallel(lambda x: _ride_one(x, start, out, deadline) and _exit(x, out), members)
        if not any(rode.values()):
            raise RuntimeError("超时没坐上 / 没到站")
        if not all(rode.values()):
            raise RuntimeError(f"没走出地铁：{[k for k, v in rode.items() if not v]}")
        left = rode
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
    if st.get("map") != TRAM_MAP:
        _RESCUE_T0.pop(x.name, None)      # P674：已不在地铁地图，计时清零
        return False
    if getattr(party, "_tram_active", False):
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
    # P674：记录在 369 里待了多久；超过 120 秒每轮写一行，超过 300 秒仍没出去就 leave_transport 重试
    try:
        t0 = _RESCUE_T0.setdefault(x.name, time.time())
        n = int(time.time() - t0)
        if n > 120:
            log_every_tram(x, "rescue_n", f"[P674][地铁] 出站中 {n} 秒", 60)
        if n > 300:
            log_every_tram(x, "rescue_err", f"[P674][地铁] error: 在地铁里 {n} 秒仍未出站，leave_transport 后重试", 60)
            x.a.call("leave_transport")
        # P674（重开，对应 P686 b）：move_to + enter_dungeon 实测仍要 3–6 分钟才出站（12:08–12:14 a5 351 秒），
        # 在 369 里待满 120 秒、没在战斗、炉石没冷却就直接读炉石出站（读条 ~10 秒，不能再 move_to 打断它），90 秒内最多读一次
        if n > 120 and not (st.get("combat") or (st.get("life") or {}).get("state", "alive") != "alive") \
                and time.time() - _HEARTH_T.get(x.name, 0) > 90:
            _HEARTH_T[x.name] = time.time()
            r = x.a.call("use_item", item="Hearthstone")
            if isinstance(r, dict) and r.get("error"):
                log_every_tram(x, "rescue_hs", f"[P674][地铁] 在 369 里 {n} 秒未出站，炉石读不了：{str(r.get('error'))[:100]}，继续走出站门", 30)
            else:
                log(x.a, f"[P674][P686] 369 内 {n} 秒未出站，读炉石出站")
                time.sleep(13)
                if _map(x) != TRAM_MAP:
                    _RESCUE_T0.pop(x.name, None)
                return True
    except Exception as ex:   # noqa: BLE001
        log_every_tram(x, "rescue_p674", f"[P674] 出站计时出错：{repr(ex)[:100]}")
    ok = _exit(x, end)
    if ok:
        _RESCUE_T0.pop(x.name, None)
    return True

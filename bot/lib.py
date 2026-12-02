"""Shared helpers: movement, perception, quest pickup/turn-in."""
import json
import math
import os
import time

from mcp import Agent


_NAV_NOTE_T = globals().get("_NAV_NOTE_T") or {}   # P756：[nav] 绕行说明去重（热更新保留）
_LOG_DAY = globals().get("_LOG_DAY")          # P637：已写过「== 日期」行的日期（热更新保留，避免重复写）


def log(a, *msg):
    """a 是 mcp.Agent（行首写 [a<编号>]）；传 None 或没有 n 的对象时写 [a-]，不抛异常
    （2026-12-02：log(None, ...) 抛 AttributeError，让调用它的 except 分支本身又抛异常，中断了起飞）。"""
    global _LOG_DAY
    _an = getattr(a, "n", "-")
    _pre = ""
    try:
        # P637：run.log 行首只有时分，进程启动和跨 00:00 时写一行「== YYYY-MM-DD」（不以 [ 开头，不影响现有解析）
        _d = time.strftime("%Y-%m-%d")
        if _d != _LOG_DAY:
            _LOG_DAY = _d
            _pre = f"== 日期 {_d}\n"
    except Exception:
        pass
    # P772：print(prefix, *msg) 会分多次 write，多线程时被别的线程插进同一行；日期行、前缀和正文拼成一个字符串一次写出
    try:
        _s = _pre + f"[{time.strftime('%H:%M:%S')}][a{_an}] " + " ".join(str(x) for x in msg) + "\n"
        _sys.stdout.write(_s)
        _sys.stdout.flush()
    except Exception:   # noqa: BLE001
        print(f"[{time.strftime('%H:%M:%S')}][a{_an}]", *msg, flush=True)


MEMBER_OF = globals().get("MEMBER_OF")        # P702：brain 设置：agent → Member（热更新保留）
MATE_FIGHT = globals().get("MATE_FIGHT")      # brain 设置：(agent, 当前坐标) → 身边有队友正在被打（热更新保留）


class UnderAttack(Exception):
    """Raised inside a walk when something is hitting us — combat logic must take over."""


class PosUnavailable(KeyError):
    """P819：status 反复读不到 pos（502 / too many connections in flight）。继承 KeyError，旧的 except KeyError 照旧能接住。"""


def pos(a):
    st = a.call("status")
    # P819：502 / 「too many connections in flight」时 status 返回里没有 pos，原来直接 KeyError 让 goto / one 线程退出；
    # 间隔 1.5 秒重读最多 5 次，仍读不到抛 PosUnavailable，由 goto 当「这一段没走成」返回 False
    for _i in range(5):
        if isinstance(st, dict) and isinstance(st.get("pos"), dict):
            break
        time.sleep(1.5)
        try:
            st = a.call("status")
        except Exception:   # noqa: BLE001
            st = None
    a._last_status = st if isinstance(st, dict) else getattr(a, "_last_status", None)
    if isinstance(st, dict):
        a._last_status_t = time.time()   # P826：读数时间，at_npc 等人日志据此丢掉旧读数
    if not (isinstance(st, dict) and isinstance(st.get("pos"), dict)):
        raise PosUnavailable("pos")
    p = st["pos"]
    try:   # P702：长 goto / 轨迹回放里 lib.pos 读到的新位置同步回成员 st，队员看到的「队长位置」才会动（原来只在 common_tick 刷新）
        _mo = MEMBER_OF
        _mm = _mo(a) if _mo else None
        if _mm is not None and isinstance(_mm.st, dict) and isinstance(p, dict):
            _mm.st["pos"] = p
            _mm._pos_sync_t = time.time()
    except Exception:   # noqa: BLE001
        pass
    tr = getattr(a, "_trace", None)          # P62：长途行程记轨迹，每 30 码一个点
    if tr is not None and (not tr or math.dist(tr[-1][:2], (p["x"], p["y"])) >= TRAIL_STEP):
        tr.append((round(p["x"], 1), round(p["y"], 1), round(p["z"], 1)))
    return p["x"], p["y"], p["z"]


RETREAT_GOAL_R = 25      # P533：离撤退点这么近算撤到了，之后被打照常还手
# P533：撤退目标点由 brain._p533_goal 登记（a._retreat_goal = (到期 epoch, x, y)，默认保护 45 秒，防走不到时永远不还手）


def attacked(a):
    """True if a mob within 10 yd is attacking us (checked while walking)."""
    st = getattr(a, "_last_status", None) or {}
    if (st.get("life") or {}).get("state") == "dead":
        return True                      # dead (not ghost): stop walking, let death handling run
    if (st.get("life") or {}).get("state") in ("ghost", "spirit"):
        # P346：只有死亡处理（brain._handle_death，设了 a._ghost_walk）里的 goto 才让灵魂继续走；
        # 死前开始的别的行程（去训练师、追队长）在变成灵魂后立刻中止，交回 handle_death 去灵魂医者
        return not getattr(a, "_ghost_walk", False)
    if time.time() < getattr(a, "_no_attack_until", 0):
        return False                     # combat logic just found nobody to fight — keep walking
    if time.time() < getattr(a, "_stale_combat_until", 0):
        return False                     # P705：战斗标记残留（无攻击者）的走路保护，不算撤退令（watch.retreat_active 不读它）
    # P533：撤退被「赶路时被攻击，停下来战斗」盖掉（17:28、17:48 法师两次判撤仍停下打死）：撤退目标点登记后，
    # 在没走到（>RETREAT_GOAL_R 码）且没超时前，走路不因被打中断，不只靠 15–30 秒的 _no_attack_until
    try:
        _rg = getattr(a, "_retreat_goal", None)
        if _rg:
            _p = st.get("pos") or {}
            if time.time() < _rg[0] and _p and math.dist((_p["x"], _p["y"]), (_rg[1], _rg[2])) > RETREAT_GOAL_R:
                _t = getattr(a, "_p533_log_t", 0)
                if time.time() - _t > 20:
                    a._p533_log_t = time.time()
                    try:
                        log(a, f"[P533] 撤退中（离撤退点 {round(math.dist((_p['x'], _p['y']), (_rg[1], _rg[2])))} 码），"
                               f"被攻击也不停下来战斗，剩 {round(_rg[0] - time.time())} 秒")
                    except Exception:   # noqa: BLE001
                        pass
                return False
            a._retreat_goal = None
    except Exception:   # noqa: BLE001
        a._retreat_goal = None
    # P598：07:16:26 [P314]「在营地危险区内，不停下协助，先走出方框」后 07:16:28 又「赶路时被攻击，停下来战斗」，全队死。
    # 在营地危险区热点内被攻击：赶路先走出方框，不因被打中断，最多放行 20 秒（之后 60 秒内照常还手，避免永远不还手）
    try:
        if CAMP_HOT_FN and st.get("combat"):
            _p = st.get("pos") or {}
            _now = time.time()
            _w = getattr(a, "_p598_w", 0)
            # P665：被打的怪只有 1 只且 power.assess 判能打：不走这个「不还手」，落到下面照常「停下来战斗」
            if (_p and (_now - _w < 20 or _now - _w > 80) and CAMP_HOT_FN(st.get("map", 0), (_p["x"], _p["y"]))
                    and not (SINGLE_GO_FN and SINGLE_GO_FN(a, st))):
                if _now - _w > 80:
                    a._p598_w = _now
                    log(a, "[P598] 在营地危险区热点内被攻击，先走出方框，20 秒内不停下来战斗")
                return False
    except Exception:   # noqa: BLE001
        pass
    return bool(st.get("combat")) and any((x.get("distance") or 99) <= 10
                                          for x in st.get("attacker_details") or [])


def _p718_stuck_attack(a):
    """P718：17:27:16–57 a1 40 秒 15 次「赶路时被攻击，停下来战斗」却一场没打（tick 里没选到目标），hp 76%→0。
    30 秒内第 4 次起（此后每 6 秒一次）仍有 10 码内的攻击者在打：直接对最近的攻击者起手，打破空转。"""
    try:
        now = time.time()
        ts = [t for t in getattr(a, "_p718_ts", []) if now - t < 30] + [now]
        a._p718_ts = ts
        if len(ts) < 4 or now - getattr(a, "_p718_last", 0) < 6:
            return
        # P905：怪群点内（刚判打不过、已发撤退）不强制攻击最近的怪，免得把撤退打断成原地打；血 <50% 时 brain 返回 False，照旧还手
        if P905_NO_FORCE_FN and P905_NO_FORCE_FN(a):
            return
        st = getattr(a, "_last_status", None) or {}
        att = [x for x in st.get("attacker_details") or [] if (x.get("distance") or 99) <= 10 and x.get("id")]
        if not att:
            return
        tgt = min(att, key=lambda x: x.get("distance") or 99)
        # P949：目标等级 ≥ 队伍最低 +5 时不强制起手（15:46 四次强制攻击 29 级 Nightbane Dark Runner，hp 76%→39%），由 brain 改发一次全队撤
        try:
            if P949_HIGH_FN and P949_HIGH_FN(a, tgt):
                a._p718_last = now
                return
        except Exception:   # noqa: BLE001
            pass
        a._p718_last = now
        a.call("attack", target=tgt["id"])
        log(a, f"[P718] 30 秒内 {len(ts)} 次「赶路时被攻击」却没出手（hp {st.get('hp_pct')}%），"
               f"强制攻击最近的 {tgt.get('name')}（{round(tgt.get('distance') or 0)} 码）")
    except Exception as ex:   # noqa: BLE001
        log(a, f"[P718] 强制起手出错：{repr(ex)[:80]}")


CAMP_HOT_FN = globals().get("CAMP_HOT_FN")     # P598：brain 启动时注入 _camp_hot_long
SINGLE_GO_FN = globals().get("SINGLE_GO_FN")   # P665：brain 启动时注入 _p665_single_go_agent
P905_NO_FORCE_FN = globals().get("P905_NO_FORCE_FN")   # P905：brain 注入 _p905_no_force（怪群点内不强制攻击）
P949_HIGH_FN = globals().get("P949_HIGH_FN")           # P949：brain 注入 _p949_high_target（高 ≥5 级的怪不强制攻击，改发全队撤）


def dist(p, q):
    return math.dist(p[:2], q[:2])


CLIFF_DROP = 12.0      # a single step down more than this many yards is treated as a cliff


P626_Z_GAP = 40.0      # P626：目标比起点低这么多码以上才放宽悬崖判断
P626_DROP = 25.0       # P626：放宽后单段落差超过这个才算悬崖


def has_cliff(checkpoints, drop=None):
    """True if consecutive route points drop sharply (falling off a ledge can kill)."""
    drop = CLIFF_DROP if drop is None else drop
    for p, q in zip(checkpoints, checkpoints[1:]):
        if q["z"] - p["z"] < -drop and math.dist((p["x"], p["y"]), (q["x"], q["y"])) < 15:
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
    # P269 重开：23:03–23:11 队长在 (-9095..-9037, 840) 左右来回晃 58 码，离锚点 6 码的判定每次都被重置，
    # 又没有任何日志。再加一条「离目标的最近距离 120 秒没缩短 10 码就放弃」，记日志后交回外层
    best_d, best_t = dist(pos(a), target), time.time()
    _map0 = (getattr(a, "_last_status", None) or {}).get("map")      # P682：进门瞬间 map 才变 369
    _prog_p = None
    _sw_t, _sw_hp0 = None, None
    for attempt in range(3):
        r = a.call("move_to", x=x, y=y, z=z)
        if isinstance(r, dict) and r.get("error"):
            return dist(pos(a), target)
        t0 = time.time()
        last, still = None, 0
        anchor, anchor_t = None, t0
        while time.time() - t0 < timeout:
            if getattr(a, "_cancel", False):
                return dist(pos(a), target)        # leader took over this member
            time.sleep(1.2)
            p = pos(a)
            # P682：走路时被地铁口传进 369（原来 goto 只在入口判一次 map，之后在 369 坐标里「走不动」≥4 分钟、rescue 没被调到）。
            # 每次读到 map 从别的变成 369 就立刻停下返回，让 brain 下一 tick 的 tram.rescue 出站
            try:
                if _map0 != 369 and (getattr(a, "_last_status", None) or {}).get("map") == 369:
                    log(a, f"[P682] 走路时被传进地铁地图 369（在 {[round(v) for v in p]}），停止这一段，交给 tram.rescue 出站")
                    return dist(p, target) + 100000
            except Exception as ex682:   # noqa: BLE001
                log(a, f"[P682] 判断出错：{repr(ex682)[:80]}")
            # P269：22:29-22:47 队长在陡坡来回抖动，每次位移都 >0.3 码，上面的「连续 3 次几乎没动」判不出来，
            # 整段 goto 一直耗到 timeout（约 18 分钟、没有任何日志）。改看「离锚点 6 码内停留的时间」：
            # 45 秒没走出 6 码就当卡住，交给外层重新规划 / 跳出
            if anchor is None or dist(p, anchor) > 6.0:
                anchor, anchor_t = p, time.time()
            elif time.time() - anchor_t > 45 and dist(p, target) > 3:
                log(a, f"[walk] 45 秒内没走出 6 码（卡在 {[round(v) for v in p]}），放弃这一段")
                break
            _d = dist(p, target)
            # P275：23:24 队长绕行（避开永久卡点）路程 1438 码、直线却先变大再变小，被 120 秒规则误判卡住放弃。
            # 离上次记进展的位置挪出 80 码以上也算有进展（原地来回晃 58 码仍判卡住）
            if _prog_p is None:
                _prog_p = p
            if dist(p, _prog_p) > 80:
                _prog_p, best_t = p, time.time()
                best_d = min(best_d, _d)
            if _d < best_d - 10:
                best_d, best_t = _d, time.time()
            elif time.time() - best_t > 120 and _d > tol:
                log(a, f"[P269] 120 秒离目标没近过 10 码（最近 {round(best_d)} 码，现在 {round(_d)} 码，在 {[round(v) for v in p]}），放弃这一段")
                a.call("move_to", x=p[0], y=p[1], z=p[2])   # stop where we are
                return _d
            if attacked(a):
                a.call("move_to", x=p[0], y=p[1], z=p[2])   # stop where we are
                raise UnderAttack()
            # P376 重开（2026-11-24 13:13 Linyeshfive 溺水死）：队长放弃跟随赶路后各人自己走 nav 路线穿过 Duskwood 北缘湖，
            # _walk 一次最长 90 秒，期间不走 common_tick 的 breath_guard，呼吸 70%→48%→0 都没人管。
            # 在水里且呼吸 ≤70%（和 breath_guard 触发线一致）就停下交回 tick，由 breath_guard 找岸上点
            _sst = getattr(a, "_last_status", None) or {}
            # P781：灵魂 / 死亡状态不会溺水，下面两条游泳停步规则对它没有意义，还每次取消 goto（Linyeshthree 跑尸 28 码走不到医者）
            try:
                _gh781 = ((_sst.get("life") or {}).get("state")) in ("ghost", "spirit", "dead")
            except Exception:   # noqa: BLE001
                _gh781 = False
            if _gh781 and _sst.get("swimming"):
                if time.time() - getattr(a, "_p781_t", 0) > 120:
                    a._p781_t = time.time()
                    log(a, "[P781] 灵魂 / 死亡状态在水里赶路，不触发游泳停步（P376 / P506），继续走")
                _sst = dict(_sst, swimming=False)
            if _sst.get("swimming") and _sst.get("breath"):
                try:
                    import tactics as _T
                    _bp = _T._breath_pct(_sst)
                except Exception:   # noqa: BLE001
                    _bp = None
                if _bp is not None and _bp <= 70:
                    a.call("move_to", x=p[0], y=p[1], z=p[2])   # stop where we are
                    a._swim_stop = True
                    raise UnderAttack()
            # P506（P376 再重开）：07:15 Linyeshthree 在 Duskwood (-10541,666) 赶路溺水死（100→0 只有几秒，attackers 空），
            # 上面的判断要 status 里有 breath 才触发。没有氧气数据时，连续游泳 >8 秒、或游泳时血量掉过 10%
            # 且没有怪在打，也停下交回 tick，由 breath_guard 上岸
            if _sst.get("swimming"):
                _sw_t = _sw_t or time.time()
                _hp = _sst.get("hp_pct")
                _sw_hp0 = _hp if _sw_hp0 is None else _sw_hp0
                _no_att = not _sst.get("attacker_details")
                # 用户 2026-12-02「按这三条修机器人」第 1 条：服务器的呼吸条只在头潜到水下时出现，没有 breath = 浮在水面满氧，
                # 不再按「游泳 >8 秒」停步（上面呼吸 ≤70% 那条照旧）；只留「没怪打却掉血」。tactics.BREATH_TRUST=False 恢复旧判断
                try:
                    import tactics as _T506
                    _trust506 = bool(getattr(_T506, "BREATH_TRUST", False))
                except Exception:   # noqa: BLE001
                    _trust506 = False
                if _no_att and ((not _trust506 and time.time() - _sw_t > 8)
                                or (_hp is not None and _sw_hp0 is not None and _hp <= _sw_hp0 - 10)):
                    a.call("move_to", x=p[0], y=p[1], z=p[2])   # stop where we are
                    a._swim_stop = True
                    log(a, f"[P506] 赶路时游泳 {round(time.time() - _sw_t)} 秒（血量 {_sw_hp0}→{_hp}，没有怪在打），停下来上岸")
                    raise UnderAttack()
            else:
                _sw_t, _sw_hp0 = None, None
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
NAV_CHECK_YD = 800.0   # P933：悬崖 / 潜水 / 陡坡只查路线前这么多码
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
                # P756：同一人同一条绕行说明 30 秒内只写一次（追队飞行走近循环里每秒调一次 goto，曾刷 1084 行）
                _nk = (getattr(a, "name", None) or getattr(a, "n", None) or id(a), note)
                if time.time() - _NAV_NOTE_T.get(_nk, 0) >= 30:
                    _NAV_NOTE_T[_nk] = time.time()
                    log(a, f"[nav] {note}")
            # P319：Darkshire 的 28 级稀有怪 12 分钟杀了 5 人次，每次都是「路线仍经过高级怪刷新点」警告后照走。
            # 绕不开且高出 LETHAL_GAP 级以上的怪在路线上，就不出发（本人已经身处高级区时不拦，否则出不来）
            if path and not getattr(a, "_allow_lethal", False):
                # P1001：杂事（at_npc：训练师 / 商人 / 交任务）才用严格门槛；战斗中 / 被怪打时是脱身，用原门槛
                _err1001 = bool(getattr(a, "_p1001_errand", 0)) and not st.get("combat") and not st.get("attacker_details")
                if _err1001:
                    _lz = _danger.lethal_on_route(mp, path, here, lvl, gap=_danger.P1001_GAP, extra=_danger.P1001_EXTRA,
                                                  home_r=_danger.P1001_HOME_R)
                else:
                    _lz = _danger.lethal_on_route(mp, path, here, lvl)
                if _lz and _err1001:
                    a._p1001_refused = time.time()
                    _cb1001 = getattr(a, "_p1001_cb", None)
                    if _cb1001:
                        try:
                            _cb1001(f"P1001 杂事路线绕不开 {_lz[1]} 级怪刷新点 {[round(_lz[0][0]), round(_lz[0][1])]}")
                        except Exception:   # noqa: BLE001
                            pass
                    _t1001 = a.__dict__.setdefault("_p1001_log", {})
                    if time.time() - _t1001.get((round(x), round(y)), 0) > 120:
                        _t1001[(round(x), round(y))] = time.time()
                        log(a, f"[P1001] 杂事路线绕不开 {_lz[1]} 级怪刷新点 {[round(_lz[0][0]), round(_lz[0][1])]}（我 {lvl} 级，"
                               f"高 {_lz[1] - lvl} 级），不走这条路去 ({round(x)},{round(y)})，放弃这趟杂事")
                if _lz:
                    a._lethal_route = time.time()
                    _lk = f"{round(x)},{round(y)}"
                    _lt = a.__dict__.setdefault("_lethal_log", {})
                    if time.time() - _lt.get(_lk, 0) > 120:
                        _lt[_lk] = time.time()
                        log(a, f"[P319] 路线绕不开 {_lz[1]} 级怪刷新点 {[round(_lz[0][0]), round(_lz[0][1])]}"
                               f"（我 {lvl} 级），不走这条路去 ({round(x)},{round(y)})")
                    return False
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
            if _dn.startswith("[P926]"):      # P926：陡坡带封路，goto 见 _lethal_route 不再退回服务器路线
                a._lethal_route = time.time()
                return False
    except Exception:   # noqa: BLE001 — never block movement
        pass
    try:
        # P810：路线（含落单等待 / 追队步行）穿过 10 分钟内连死 ≥2 人的 150 码圈，30 分钟内不走；圈到期自动解除
        _zz = _p810_path_zone(path, here, (x, y, z))
        if _zz:
            _k810 = (getattr(a, "name", None) or id(a), "p810zone")
            if time.time() - _NAV_NOTE_T.get(_k810, 0) >= 60:
                _NAV_NOTE_T[_k810] = time.time()
                log(a, f"[P810] 路线穿过近期连死 ≥2 人的 {list(_zz)} 150 码圈，不走这条路去 ({round(x)},{round(y)})")
            return False
    except Exception:   # noqa: BLE001 — never block movement
        pass
    try:
        # P929：路线水面段累计 >P929_WET_YD 码就不出发（追队 / 赶路穿湖，13:21 Duskwood 满血直接溺水）。
        # 期限：同一人同一目的地最多拒 P929_REF_S 秒，之后 P929_ALLOW_S 秒内放行（只记日志，不让队伍停下），到点重新判
        _wl = _p929_wet_len(path, mp)
        # P986：自己 hp<P986_HP 且身边有怪时是在逃命（撤退 / 脱战），不拒走水面段，否则撤退点全被拒、原地被打死（09:23 Linyeshtwo 33%→0）。
        # 只对「低血且被打」生效，血量回升或怪消失就恢复 P929；不新增封印，拒走本身仍有 P929_REF_S 期限
        _s986 = st if isinstance(st, dict) else {}
        _esc986 = (_s986.get("hp_pct") or 100) < P986_HP and bool(_s986.get("attacker_details"))
        if _wl > P929_WET_YD and _esc986:
            if time.time() - _NAV_NOTE_T.get((getattr(a, "name", None) or id(a), "p986"), 0) >= 30:
                _NAV_NOTE_T[(getattr(a, "name", None) or id(a), "p986")] = time.time()
                log(a, f"[P986] hp {_s986.get('hp_pct')}% 且被打，路线水面段 {round(_wl)} 码 >{P929_WET_YD} 也照走（逃命不拒）")
        elif _wl > P929_WET_YD:
            _k929 = (getattr(a, "name", None) or id(a), _ukey(x, y))
            _now929 = time.time()
            _t929 = _P929_REF.get(_k929)
            if _t929 is None or _now929 - _t929 > P929_ALLOW_S:
                _t929 = _P929_REF[_k929] = _now929
            if _now929 - _t929 <= P929_REF_S:
                a._lethal_route = _now929          # goto 见到它不再退回服务器路线（同一条水路）
                if _now929 - _NAV_NOTE_T.get((_k929, "p929"), 0) >= 30:
                    _NAV_NOTE_T[(_k929, "p929")] = _now929
                    log(a, f"[P929] 路线水面段 {round(_wl)} 码 >{P929_WET_YD}，不走这条路去 ({round(x)},{round(y)})，"
                           f"最多拒 {P929_REF_S} 秒，之后放行")
                return False
            if _now929 - _NAV_NOTE_T.get((_k929, "p929ok"), 0) >= 120:
                _NAV_NOTE_T[(_k929, "p929ok")] = _now929
                log(a, f"[P929] 路线水面段 {round(_wl)} 码，已拒满 {P929_REF_S} 秒，降级放行（只记日志）")
    except Exception:   # noqa: BLE001 — never block movement
        pass
    if math.dist(path[-1][:2], (x, y)) > 15:
        log(a, f"[nav] 本地网格到不了 ({round(x)},{round(y)})，终点差 {round(math.dist(path[-1][:2], (x, y)))} 码")
    # P933：悬崖 / 潜水 / 陡坡只查路线前 NAV_CHECK_YD 码（4000 码路线第 2900 码处的陡坡拦住出发，2053 条日志、0 移动）；
    # 更远处的特征不拦出发，走完前段下一次规划会再查
    _pre, _acc = [path[0]], 0.0
    for _p, _q in zip(path, path[1:]):
        _acc += math.dist(_p[:2], _q[:2])
        if _acc > NAV_CHECK_YD:
            break
        _pre.append(_q)
    if _path_has_cliff(_pre):
        log(a, f"[nav] 路线有悬崖落差，放弃 ({round(x)},{round(y)})")
        return False
    wd = water_dip([{"x": p[0], "y": p[1], "z": p[2]} for p in _pre], here, (x, y, z))
    if wd:                                         # P114：本地路线中段潜到海里
        log(a, f"[nav] 路线中段在 {[round(v) for v in wd]} 潜到水下，放弃 ({round(x)},{round(y)})（防溺水）")
        return False
    steep = _path_steep_climb(_pre)
    if steep:
        _ks = (getattr(a, "name", None) or id(a), "p933steep", _ukey(x, y))
        if time.time() - _NAV_NOTE_T.get(_ks, 0) >= 60:      # P933：同一人同一目的地 60 秒最多 1 条
            _NAV_NOTE_T[_ks] = time.time()
            log(a, f"[nav] 本地路线在 {list(steep)} 爬很陡的山坡（可能翻山而不是走山口），改用服务器寻路")
        return None
    try:
        _far = _path_steep_climb(path)
        if _far:
            _kf = (getattr(a, "name", None) or id(a), "p933far", _ukey(x, y))
            if time.time() - _NAV_NOTE_T.get(_kf, 0) >= 60:
                _NAV_NOTE_T[_kf] = time.time()
                log(a, f"[P933] 本地路线 {round(NAV_CHECK_YD)} 码外 {list(_far)} 有陡坡，不拦出发，走到前段再规划")
    except Exception:   # noqa: BLE001
        pass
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
    """P819：读不到位置（PosUnavailable）按「没走成」返回 False，不让调用线程退出。"""
    try:
        return _goto_inner(a, x, y, z, tol, timeout, max_legs)
    except PosUnavailable:
        try:
            _k = ("p819", getattr(a, "name", id(a)))
            if time.time() - _GIVEUP_LOG.get(_k, 0) > 30:
                _GIVEUP_LOG[_k] = time.time()
                log(a, f"[P819] status 读不到位置（重试 5 次），这一段行程按没走成处理 → ({round(x)},{round(y)})")
        except Exception:   # noqa: BLE001
            pass
        return False


def _goto_inner(a, x, y, z, tol=4.0, timeout=90, max_legs=12):
    """Walk somewhere. Stops early (returns False) if we get attacked or die on the way, so the
    caller's combat/death logic runs instead of us walking on while being hit."""
    if _via_entrance(a, x, y, z, tol, timeout) is not None:
        return dist(pos(a), (x, y, z)) <= max(tol * 3, 12)
    start = pos(a)
    far = math.dist(start[:2], (x, y))
    # P436：人在地铁地图 369 里，目标是主世界坐标（离当前位置 >3000 码，比地铁全长 2500 码还远，两张图坐标不通用）：本地寻路不支持 369，
    # 服务器寻路也走不通（14:56–15:05 共 47 次 unsupported map_id 369）。不寻路，交给 brain 每 tick 的 tram.rescue 出站
    # P674：不再看 3000 码——369 里本地/服务器寻路都不支持，goto 会盲走最长 30 分钟；出站由 tram._exit 自己 move_to，不经 goto
    if (getattr(a, "_last_status", None) or {}).get("map") == 369:
        _k = ("p436", getattr(a, "name", id(a)))
        if time.time() - _GIVEUP_LOG.get(_k, 0) > 30:
            _GIVEUP_LOG[_k] = time.time()
            log(a, f"[P436] 人在地铁地图里，目标 ({round(x)},{round(y)}) 在主世界，不寻路，等出站")
        time.sleep(1)
        return False
    # P62 第 3 条：同一目的地 15 分钟内 path unreachable 3 次，这次行程直接放弃，不再绕行重试
    k = _ukey(x, y)
    now = time.time()
    hits = [t for t in UNREACH.get(k, []) if now - t < UNREACH_WIN]
    UNREACH[k] = hits
    _n750 = unreach_hits(x, y)      # P750：30 码内合计
    if _n750 >= UNREACH_N:
        hits = [0] * _n750
        _k = ("p406", getattr(a, "name", id(a)), k)      # P406：同一目的地这句每 30 秒最多一条
        if time.time() - _GIVEUP_LOG.get(_k, 0) > 30:
            _GIVEUP_LOG[_k] = time.time()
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
        # P931：复活虚弱期不走轨迹回放 / 顺着走（06:31 虚弱期被回放带离灵魂医者 500 码围死）。虚弱结束（_res_sick_until 到期）自动解除，
        # 跳过后走下面的正常寻路，不是停下
        _sick931 = False
        try:
            _mm = MEMBER_OF(a) if MEMBER_OF else None
            _sick931 = bool(_mm) and (getattr(_mm, "_res_sick_until", 0) or 0) > time.time() and not _ghost
            if own and _sick931 and time.time() - getattr(a, "_p931_t", 0) > 120:
                a._p931_t = time.time()
                log(a, f"[P931] 复活虚弱期（还剩 {round(_mm._res_sick_until - time.time())} 秒），不走轨迹回放，直接寻路")
        except Exception:   # noqa: BLE001
            _sick931 = False
        if own and not _ghost and not _sick931:
            r = _replay_trail(a, start, (x, y, z), tol, timeout) or _forward_trail(a, start, (x, y, z), tol, timeout)
            if r:
                return True
        if math.dist(pos(a)[:2], (x, y)) > 40:
            r = nav_goto(a, x, y, z, tol, timeout)
            if r is not None:
                # P1008：本地网格只看 xy，到了训练师正上 / 下方 z 差 >10 码时不算到，交给 _server_goto 查传送门
                if (r or dist(pos(a), (x, y, z)) <= tol * 3) and not (
                        dist(pos(a), (x, y, z)) <= 40 and abs(pos(a)[2] - z) > P1008_Z_GAP):
                    if r and own:
                        _save_trail(a, (x, y, z))
                    return r
            if time.time() - getattr(a, "_lethal_route", 0) < 5:
                return False                    # P319：nav_goto 因路线绕不开高级怪拒绝出发，不改走服务器寻路（同一条路）
        r = _server_goto(a, x, y, z, tol, timeout, max_legs)
        if r and own:
            _save_trail(a, (x, y, z))
        return r
    except UnderAttack:
        if getattr(a, "_swim_stop", False):
            a._swim_stop = False
            log(a, "[P376] 赶路时在水里呼吸不够，停下来上岸")
        elif getattr(a, "_mate_fight", False):
            a._mate_fight = False
            a._p796_t = time.time()      # P796：调用方据此区分「被队友战斗打断」和「真走不动」
            log(a, "赶路时看到身边的队友在战斗，停下来协助")
        else:
            # P650：attacked() 对 dead / 灵魂态也返回 True（让死亡处理接手），原来一律写成「被攻击，停下来战斗」，
            # 死亡 tick 被误读成撤退被盖掉。生死状态在这里读，行为不变，只改日志
            try:
                _life = ((getattr(a, "_last_status", None) or {}).get("life") or {}).get("state")
            except Exception:   # noqa: BLE001
                _life = None
            if _life == "dead":
                log(a, "[P650] 赶路时死亡，中止行程")
            elif _life in ("ghost", "spirit"):
                log(a, "[P650] 赶路时人是灵魂态，中止行程，交回死亡处理")
            else:
                log(a, "赶路时被攻击，停下来战斗")
                _p718_stuck_attack(a)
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
_GIVEUP_LOG = globals().get("_GIVEUP_LOG") or {}
UNREACH_WIN = 900
WATER_DIP_T = globals().get("WATER_DIP_T") or {}      # P270：目的地(10 码格) → 防溺水放弃的时间
WATER_DIP_COOL = globals().get("WATER_DIP_COOL") or {}  # P270：目的地 → 冷却到期时间
STUCK_COOL = globals().get("STUCK_COOL") or {}          # P340：目的地 → 「连续两段走不动」冷却到期时间
STUCK_COOL_N = 8        # 10 分钟内同一目的地累计这么多次（5 人各约 2 次）就冷却
STUCK_COOL_SECS = 1200


def _ukey(x, y):
    return (round(x / 10), round(y / 10))


UNREACH_R = 30      # P750：30 码内的目的地算同一处


def unreach_hits(x, y):
    """P750：(x, y) 30 码内所有 10 码格 UNREACH_WIN 内的 path unreachable 次数合计（原来只数同一格，坐标差 1–2 码就重新数）。"""
    try:
        now = time.time()
        n = 0
        for (kx, ky), ts in list(UNREACH.items()):
            if math.hypot(kx * 10 - x, ky * 10 - y) <= UNREACH_R + 5:
                n += sum(1 for t in ts if now - t < UNREACH_WIN)
        return n
    except Exception:   # noqa: BLE001
        return 0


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
# P931：brain 热更新会 reload(lib)，原来 _TRAIL_BAN = {} 把 30 分钟禁用清空：22:35:02 P246 禁用的路线 22:48:20（13 分钟后，期间 brain 热更新 v2/v3）又被回放。
# 三个模块级状态用 globals().get 跨重载保留（都带到期时间，不会永久封）
_TRAIL_BAN = globals().get("_TRAIL_BAN") or {}


def _trail_key(pts):
    a = (round(pts[0][0]), round(pts[0][1]))
    b = (round(pts[-1][0]), round(pts[-1][1]))
    return tuple(sorted([a, b]))


# P339：13:49–13:54 长途赶路 5 分钟内 3 次「[轨迹] 走不到」（起点/中段/轨迹点），每次禁一条路线又换下一条，
# 全日志这类行 86 条。30 分钟内「走不到」类禁用 ≥2 次，整体停用轨迹回放 30 分钟，直接走正常寻路
TRAIL_FAIL_N = 2
_TRAIL_FAILS = globals().get("_TRAIL_FAILS") or []      # P931：跨热更新保留
_TRAIL_ALL_OFF = globals().get("_TRAIL_ALL_OFF") or 0.0


# P436：14:55 回放路线 [-9118,839]↔[-8355,527] 的点 (-8354,509) 离暴风城地铁口 (-8346,514) 只有 10 码，全队走过去就被
# 传进 Deeprun Tram（map 369），本地寻路不支持这张图，18 分钟走不出来。轨迹点离地铁口 TRAM_DOOR_R 码内的路线一律不回放
TRAM_DOORS = ((-8346.5, 514.0), (-4840.3, -1330.5))
TRAM_DOOR_R = 25


def _trail_near_tram_door(pts):
    return any(math.dist(p[:2], d) <= TRAM_DOOR_R for p in pts for d in TRAM_DOORS)


P924_DROWN_R = 60       # P924③：轨迹点离 24 小时内溺水死亡点这么近，整条轨迹不回放 / 不记
P924_DROWN_WIN = 86400
_P924_DROWN = [0.0, []]


def _p924_drown_pts():
    """P924③：deaths.jsonl 最后 300 条里 24 小时内 cause 含「溺水」的死亡点 (map, x, y)，缓存 60 秒。"""
    import json
    import os
    now = time.time()
    if now - _P924_DROWN[0] < 60:
        return _P924_DROWN[1]
    pts = []
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "deaths.jsonl"), encoding="utf-8") as f:
            for ln in f.readlines()[-300:]:
                try:
                    d = json.loads(ln)
                    if "溺水" not in str(d.get("cause") or "") or not d.get("pos"):
                        continue
                    if now - time.mktime(time.strptime(d["time"], "%Y-%m-%d %H:%M:%S")) <= P924_DROWN_WIN:
                        pts.append((d.get("map", 0), d["pos"][0], d["pos"][1]))
                except Exception:   # noqa: BLE001
                    continue
    except OSError:
        pass
    _P924_DROWN[0], _P924_DROWN[1] = now, pts
    return pts


P929_WET_YD = 40        # P929：路线水面段累计超过这么多码就不出发
P929_REF_S = 120        # P929：同一人同一目的地最多拒这么久
P986_HP = 50            # P986：hp 低于这个百分比且身边有怪，P929 不拒水面段
P929_ALLOW_S = 900      # P929：拒满后放行这么久，再重新判
P929_WATER_R = 60       # P929：路线点离 24 小时内水中 / 溺水死亡点这么近算水面
_P929_REF = globals().get("_P929_REF") or {}
_P929_WPTS = globals().get("_P929_WPTS") or [0.0, []]


def _p929_water_pts():
    """P929：deaths.jsonl 24 小时内 cause 含「溺水 / 水中」的死亡点 (map, x, y)，缓存 60 秒；出错返回空。"""
    import json
    import os
    now = time.time()
    if now - _P929_WPTS[0] < 60:
        return _P929_WPTS[1]
    pts = []
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "deaths.jsonl"), encoding="utf-8") as f:
            for ln in f.readlines()[-400:]:
                try:
                    d = json.loads(ln)
                    c = str(d.get("cause") or "")
                    if ("溺水" in c or "水中" in c) and d.get("pos") \
                            and now - time.mktime(time.strptime(d["time"], "%Y-%m-%d %H:%M:%S")) <= P924_DROWN_WIN:
                        pts.append((d.get("map", 0), d["pos"][0], d["pos"][1]))
                except Exception:   # noqa: BLE001
                    continue
    except OSError:
        pass
    _P929_WPTS[0], _P929_WPTS[1] = now, pts
    return pts


def _p929_wet_len(path, mp=0):
    """P929：路线水面段累计码数。段中点在 WET_NOGO 湖框内且 z 低于岸（p510_wet_pt），或离 24 小时水中死亡点 ≤P929_WATER_R 码，算水面。
    只数前 2500 码；出错返回 0（不拦）。"""
    try:
        import tactics as _T
        dp = [(x, y) for m_, x, y in _p929_water_pts() if m_ == mp]
        tot, acc = 0.0, 0.0
        for p, q in zip(path, path[1:]):
            seg = math.dist(p[:2], q[:2])
            acc += seg
            if acc > 2500:
                break
            mx, my, mz = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2
            if _T.p510_wet_pt(mp, mx, my, mz) or any(math.dist((mx, my), d) <= P929_WATER_R for d in dp):
                tot += seg
        return tot
    except Exception:   # noqa: BLE001
        return 0.0


def _trail_through_drown(pts, mp=0):
    """P924③：Loch Modan 湖 trails 59 号轨迹 (-5298,-3181,z281)→(-5264,-3205,z269) 穿湖，回放按它走会再下水（19:47–20:11 5 人次溺水）。"""
    try:
        dp = [(x, y) for m_, x, y in _p924_drown_pts() if m_ == mp]
        return bool(dp) and any(math.dist(p[:2], q) <= P924_DROWN_R for p in pts for q in dp)
    except Exception:   # noqa: BLE001
        return False


def _trail_banned(pts):
    try:
        if _TRAIL_ALL_OFF > time.time():
            return True
        if _trail_near_tram_door(pts):
            return True
        if _trail_through_drown(pts):      # P924③：经过 24 小时内溺水点的轨迹不回放
            return True
        return _TRAIL_BAN.get(_trail_key(pts), 0) > time.time()
    except Exception:   # noqa: BLE001
        return False


def _ban_trail(a, pts, why=""):
    global _TRAIL_ALL_OFF
    try:
        _TRAIL_BAN[_trail_key(pts)] = time.time() + TRAIL_BAN_S
        if "走不到" in why:
            _now = time.time()
            _TRAIL_FAILS[:] = [t for t in _TRAIL_FAILS if _now - t < TRAIL_BAN_S] + [_now]
            if len(_TRAIL_FAILS) >= TRAIL_FAIL_N and _TRAIL_ALL_OFF <= _now:
                _TRAIL_ALL_OFF = _now + TRAIL_BAN_S
                log(a, f"[P339] {TRAIL_BAN_S // 60} 分钟内轨迹「走不到」{len(_TRAIL_FAILS)} 次，整体停用轨迹回放 {TRAIL_BAN_S // 60} 分钟，直接走正常寻路")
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
    if _trail_through_drown(tr, mp):      # P924③：经过 24 小时内溺水点的路线不记成「走通」
        log(a, f"[P924] 路线 {[round(v) for v in tr[0][:2]]} → {[round(v) for v in tr[-1][:2]]} 经过 24 小时内溺水点 {P924_DROWN_R} 码内，不记")
        return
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
TRAIL_FWD_START_MAX = 150   # P202：起点比这远就不先走去起点（走了 12 分钟没到）；P700：500 → 150（13:40 457 码、21:16 480 码仍走不到）


_P700_LOGGED = {}


def _p700_end_in_camp(a, mp, pt):
    """P700：回放终点是否落在 brain 的营地圈 / 冻结圈（CAMP_ZONES + 动态圈 + freeze_zones.json）内；出错按 False。"""
    try:
        _b = _sys.modules.get("brain")
        if _b is None or not hasattr(_b, "_in_camp_zone"):
            return False
        if _b._in_camp_zone(mp, (pt[0], pt[1], pt[2] if len(pt) > 2 else 0)):
            _k = (round(pt[0]), round(pt[1]))
            if time.time() - _P700_LOGGED.get(_k, 0) > 120:   # 限频 120 秒
                _P700_LOGGED[_k] = time.time()
                log(a, f"[P700] 回放终点 ({round(pt[0])},{round(pt[1])}) 在营地圈 / 冻结圈内，不回放这条轨迹，改走正常寻路")
            return True
    except Exception:   # noqa: BLE001
        pass
    return False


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
        if _p700_end_in_camp(a, mp, pts[-1]):   # P700：终点在冻结圈 / 营地圈内不顺着走
            continue
        if math.dist(pts[-1][:2], target[:2]) < TRAIL_END_R and math.dist(pts[0][:2], start[:2]) < TRAIL_LEAD \
                and math.dist(pts[0][:2], start[:2]) < math.dist(start[:2], target[:2]):
            cand.append(pts)
    if not cand:
        return False
    pts = min(cand, key=lambda p: math.dist(p[0][:2], start[:2]))
    s = pts[0]
    # P260：21:27 只扫了轨迹本身，没扫「先走到起点」这一段，a2 / a4 从 (-9966,441) 去起点 (-10073,857) 穿 Riverpaw 营地。
    # 去起点的直线和整条轨迹都扫静态危险圈，命中就放弃（禁用对整队生效：_TRAIL_BAN 是模块级）
    _hz = _seg_hits_zone(mp, pos(a), s) or _trail_hits_zone(mp, pts, pos(a), strict_start=True)
    if _hz:
        log(a, f"[P260] 去轨迹起点或轨迹本身经过危险圈 {list(_hz[0])} 半径 {_hz[1]}（点 ({round(_hz[2][0])},{round(_hz[2][1])})），"
               f"放弃顺着走，改走正常寻路")
        _ban_trail(a, pts, "去起点/轨迹穿危险营地")
        return False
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


TRAIL_CROWD_R = 60      # P246：回放路线点这么近内的活着的敌对怪数量
TRAIL_CROWD_N = 8       # P246：≥ 这么多只就不走这条路线


def _trail_crowd(a, wx, wy):
    """P246：当前视野里离路线点 TRAIL_CROWD_R 码内活着的敌对怪数量；查不到按 0。"""
    try:
        ents = look(a, limit=80)
    except Exception:   # noqa: BLE001
        return 0
    n = 0
    for e in ents:
        p = e.get("pos")
        if (e.get("kind", "creature") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile"
                and p and math.dist((p[0], p[1]), (wx, wy)) <= TRAIL_CROWD_R):
            n += 1
    return n


# P252：21:04 回放路线「倒着走回 (-10653,1166)」穿过 Riverpaw 营地，20:57–21:04 四次赶路遇袭、2 人死。
# P246 只看「下一个路点」视野里的怪，进营地才发现已经晚了。回放前先用静态危险圈（同 brain.CAMP_ZONES，地图 0）
# 扫整条剩余路线，路点落进危险圈（出发点自己所在的圈除外）就不走这条回放，交给正常寻路。
TRAIL_AVOID_ZONES = [((-10840, 1250), 200), ((-11050, 1500), 150), ((-9724, 1022), 100), ((-10040, 640), 170),
                     ((-9742, 1193), 70), ((-9910, 1210), 70),
                     ((-9900, 520), 130), ((-9290, 665), 70), ((-9470, 330), 100),
                     ((-9500, -1890), 100),      # P368：Redridge 禁入圈（累计死 9 人次）；danger.NO_GO_ZONES 管正常寻路
                     ((-9289, -1911), 90)]       # P730：Bellygrub 营地（19:50 a5 回放轨迹倒着走死在营地边 25 码）


def _trail_hits_zone(map_id, route, start, strict_start=False):
    """P252：route 里是否有路点落进静态危险圈；返回 (圈心, 半径, 路点) 或 None。起点所在的圈忽略。
    P257：strict_start=True 时起点所在的圈不整个忽略，只忽略「往外走」的点；比起点更靠近圈心 25 码以上的点照样算命中
    （21:33 全队站在 Riverpaw 圈内，圈被整个剔除，等于没有危险圈）。"""
    if map_id != 0:
        return None
    zones = [(c, r) for c, r in TRAIL_AVOID_ZONES if math.dist(start[:2], c) > r]
    inside = [(c, r) for c, r in TRAIL_AVOID_ZONES if math.dist(start[:2], c) <= r] if strict_start else []
    for p in route:
        for c, r in zones:
            if math.dist(p[:2], c) <= r:
                return c, r, p
        for c, r in inside:
            if math.dist(p[:2], c) <= r and math.dist(p[:2], c) < math.dist(start[:2], c) - 25:
                return c, r, p
    return None


def _seg_hits_zone(map_id, a_pt, b_pt):
    """P260：a_pt→b_pt 直线每 30 码取一点，扫静态危险圈（起点所在圈只算更靠近圈心的点）。"""
    d = math.dist(a_pt[:2], b_pt[:2])
    n = max(1, int(d // 30))
    pts = [(a_pt[0] + (b_pt[0] - a_pt[0]) * i / n, a_pt[1] + (b_pt[1] - a_pt[1]) * i / n, 0) for i in range(1, n + 1)]
    return _trail_hits_zone(map_id, pts, a_pt, strict_start=True)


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
    if _p700_end_in_camp(a, mp, best[-1]):   # P700：回放终点在冻结圈 / 营地圈内不回放
        return False
    _hz = _trail_hits_zone(mp, best[i0 + 1:], pos(a), strict_start=True)
    if _hz:
        log(a, f"[P252] 回放路线点 ({round(_hz[2][0])},{round(_hz[2][1])}) 在危险圈 {list(_hz[0])} 半径 {_hz[1]} 内，放弃回放，改走正常寻路")
        _ban_trail(a, best, "路线穿危险营地")
        return False
    if joined and math.dist(best[i0][:2], pos(a)[:2]) > 15:
        _hz = _seg_hits_zone(mp, pos(a), best[i0])
        if _hz:
            log(a, f"[P260] 去路线中段的直线经过危险圈 {list(_hz[0])} 半径 {_hz[1]}，放弃回放，改走正常寻路")
            _ban_trail(a, best, "去中段穿危险营地")
            return False
        log(a, f"[轨迹] 先走到之前走通路线的中段 ({round(best[i0][0])},{round(best[i0][1])})"
               f"（{round(math.dist(best[i0][:2], start[:2]))} 码），再倒着走")
        if not _server_goto(a, *best[i0], 6, min(timeout, 90), 4) and math.dist(pos(a)[:2], best[i0][:2]) > 25:
            log(a, f"[轨迹] 没走到路线中段（还差 {round(math.dist(pos(a)[:2], best[i0][:2]))} 码），改用正常寻路")
            _ban_trail(a, best, "中段走不到")
            return False
    _hz = _trail_hits_zone(mp, best[i0 + 1:], pos(a), strict_start=True)
    if _hz:
        log(a, f"[P252] 回放路线点 ({round(_hz[2][0])},{round(_hz[2][1])}) 在危险圈 {list(_hz[0])} 半径 {_hz[1]} 内，放弃回放，改走正常寻路")
        _ban_trail(a, best, "路线穿危险营地")
        return False
    log(a, f"[轨迹] 按之前走通的路线倒着走回 ({round(target[0])},{round(target[1])})（{len(best) - i0} 个点）")
    for wx, wy, wz in best[i0 + 1:]:
        if getattr(a, "_cancel", False):
            return False
        # P246：20:28–20:32 回放路线穿过 Riverpaw 营地，3 人 70 秒内死亡。路线点附近敌对怪太密就放弃回放，改走正常寻路
        _n = _trail_crowd(a, wx, wy)
        if _n >= TRAIL_CROWD_N:
            log(a, f"[P246] 轨迹点 ({round(wx)},{round(wy)}) {TRAIL_CROWD_R} 码内有 {_n} 只敌对怪，放弃回放这条路线")
            _ban_trail(a, best, "路线点怪群密集")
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


P1003_N = 2             # P1003：同一水点 P1003_WIN 秒内已被拒这么多次，第 3 次起换路 / 放行
P1003_WIN = 90
P1003_RINGS = (120, 200)    # 换路中转点候选圈半径（码），每圈 8 个
P1003_SWIM_YD = 80      # 换路失败后，水面段不超过这么多码、满足条件就放行游过
P1003_HP = 70
P1003_BREATH = 90       # 呼吸条低于这个百分比不放行（法师在水面下会掉呼吸，P995）
P1003_DETOUR_MAX = 2    # 同一终点 10 分钟内最多换路这么多次，防来回绕
P1003_TRY_COOL = 120    # 换路搜索失败后这么久内不再搜（每次最多 16 次 path_plan）
_P1003_T = globals().get("_P1003_T") or {}        # 水点(20 码格) → 被拒时间列表
_P1003_FAIL = globals().get("_P1003_FAIL") or {}  # 水点 → 换路搜索失败的冷却到期时间
_P1003_DET = globals().get("_P1003_DET") or {}    # 终点(10 码格) → 换路时间列表


def _p1003_wet_yd(cps):
    """P1003：路线里有一端低于 WATER_Z 的线段累计码数（偏保守：整段都算水面）。"""
    tot = 0.0
    for p, q in zip(cps, cps[1:]):
        if min(p.get("z", 0), q.get("z", 0)) < WATER_Z:
            tot += math.dist((p["x"], p["y"]), (q["x"], q["y"]))
    return tot


def _p1003_water(a, here, target, wd, cps):
    """P1003：同一水点被「防溺水」反复拒绝后的出路（见 _server_goto）。
    返回 ("via", (x,y,z)) 先走到这个陆地中转点；("swim", 水面段码数) 放行游过；None 仍按原逻辑拒绝。
    换路：水点周围 120 / 200 码两圈各 8 个候选，按离终点近到远试，第一个 path_plan 完整、无防溺水中段、
    不比起点低 15 码以上、不在湖框内的就是中转点（path_plan 只能从当前位置规划，所以只验证前一段，到中转点后外层重新规划）。
    放行：换路全失败时，水面段 ≤80 码、hp ≥70%、没被打、呼吸读数满（没有 breath = 浮在水面满氧）才放行。"""
    now = time.time()
    wk = (round(wd[0] / 20), round(wd[1] / 20))
    hist = [t for t in _P1003_T.get(wk, []) if now - t < P1003_WIN]
    _P1003_T[wk] = hist + [now]
    if len(hist) < P1003_N:
        return None
    tk = _ukey(target[0], target[1])
    det = [t for t in _P1003_DET.get(tk, []) if now - t < 600]
    if len(det) < P1003_DETOUR_MAX and now >= _P1003_FAIL.get(wk, 0):
        import tactics as _T
        mp = (getattr(a, "_last_status", None) or {}).get("map") or 0
        cands = []
        for r in P1003_RINGS:
            for k in range(8):
                ang = k * math.pi / 4
                cx, cy = wd[0] + r * math.cos(ang), wd[1] + r * math.sin(ang)
                if not _T.in_wet_nogo(mp, (cx, cy)):
                    cands.append((cx, cy))
        cands.sort(key=lambda c: math.dist(c, target[:2]))
        for cx, cy in cands:
            pl = a.call("path_plan", x=cx, y=cy, z=here[2])
            c1 = (pl.get("checkpoints") or []) if isinstance(pl, dict) else []
            if not c1 or pl.get("status") != "complete" or water_dip(c1, here, (cx, cy, here[2])):
                continue
            ez = c1[-1].get("z", here[2])
            if ez < here[2] - 15 or ez < WATER_Z:
                continue
            _P1003_DET[tk] = det + [now]
            log(a, f"[P1003] 水点 {[round(v) for v in wd]} 反复被拒，换路经陆地中转点 ({round(cx)},{round(cy)},{round(ez)}) 再去 ({round(target[0])},{round(target[1])})")
            return "via", (cx, cy, ez)
        _P1003_FAIL[wk] = now + P1003_TRY_COOL
        log(a, f"[P1003] 水点 {[round(v) for v in wd]} 换路：{len(cands)} 个候选都没有无水路线")
    st = getattr(a, "_last_status", None) or {}
    wl = _p1003_wet_yd(cps)
    bp = None
    try:
        from domains.survival import water as _W
        bp = _W._breath_pct(st)
    except Exception:   # noqa: BLE001
        pass
    hp = st.get("hp_pct") or 0
    ok = (wl <= P1003_SWIM_YD and hp >= P1003_HP and not st.get("attacker_details") and not st.get("combat")
          and (bp is None or bp >= P1003_BREATH))
    log(a, f"[P1003] 水面段 {round(wl)} 码，hp {hp}%，breath={st.get('breath')}（{'放行游过' if ok else '仍拒绝'}）")
    return ("swim", wl) if ok else None


P1008_Z_GAP = 10       # P1008：xy 近但 z 差超过这么多码，先问 path_plan 有没有传送门
P1008_MAX = 2          # P1008：一次 goto 最多走这么多次传送门


def _p1008_take_portal(a, pt, here, timeout):
    """P1008：path_plan 返回 portal 时走到传送门并走进去（area trigger），确认被传走（位置变 >15 码）才返回 True。
    先走到传送门前的一段用 _server_goto（portal 点本身 path_plan 是 complete，不会再递归进来）。出错只记日志返回 False。"""
    try:
        px, py, pz = float(pt["x"]), float(pt["y"]), float(pt["z"])
        rad = float(pt.get("radius") or 3)
        la = pt.get("lands_at")
        log(a, f"[P1008] 目标要走传送门 {[round(px), round(py), round(pz)]}（半径 {round(rad)}，落点 {la}）：{str(pt.get('hint') or '')[:80]}")
        if dist(here, (px, py, pz)) > rad and not _server_goto(a, px, py, pz, max(2.0, rad * 0.5), timeout, 6):
            if dist(pos(a), (px, py, pz)) > rad + 4:
                log(a, f"[P1008] 没走到传送门前（在 {[round(v) for v in pos(a)]}）")
                return False
        p0 = pos(a)
        if math.dist(p0, here) > 15 and math.dist(p0, (px, py, pz)) > rad + 4:
            return True                                  # 走到传送门前的路上就被传走了（落点离传送门远）
        _walk(a, px, py, pz, 1.5, 20)
        for _ in range(8):                               # area trigger 触发后位置突变，最多等 ~10 秒
            time.sleep(1.2)
            if math.dist(pos(a), p0) > 15:
                log(a, f"[P1008] 已过传送门，现在 {[round(v) for v in pos(a)]}")
                return True
        log(a, f"[P1008] 走进传送门后位置没变（{[round(v) for v in pos(a)]}），放弃")
    except UnderAttack:
        raise
    except Exception as ex:   # noqa: BLE001
        log(a, f"[P1008] 传送门处理出错：{repr(ex)[:100]}")
    return False


def _server_goto(a, x, y, z, tol=4.0, timeout=90, max_legs=12):
    """Walk to a point. Long routes are split into legs: the server plans only ~500 yd at a
    time, so after each partial leg we re-plan from where we stand. If the last leg can't reach
    the exact floor (e.g. upstairs), we retry with a few other heights."""
    target = (x, y, z)
    no_prog = 0
    if time.time() < WATER_DIP_COOL.get(_ukey(x, y), 0):      # P270：防溺水冷却中，不再请求 path_plan
        time.sleep(2)
        return False
    # P340：14:09–14:15 去 Redridge (-9219,-2222) 10 分钟内「连续两段走不动」19 次，炉石回城后重走同一路段仍卡。
    # 同一目的地短时间内被判走不动的次数够多，冷却 20 分钟：冷却内直接返回 False，调用方改做别的
    if time.time() < STUCK_COOL.get(_ukey(x, y), 0):
        time.sleep(2)
        return False
    # P269：22:29–22:47 整段行程卡了 18 分钟没有日志。整个 _server_goto 加总时限（每段 timeout 加 60 秒余量，最多 max_legs 段，
    # 至少 300 秒），超时就记日志放弃，交回外层重新判断
    _deadline = time.time() + max(300, (timeout + 60) * max_legs)
    best_td = dist(pos(a), target)
    _p1008_n = 0
    for leg in range(max_legs):
        if getattr(a, "_cancel", False):
            return False
        if time.time() > _deadline:
            log(a, f"[P269] 去 ({round(x)},{round(y)}) 行程超过总时限，放弃这次寻路（在 {[round(v) for v in pos(a)]}）")
            return False
        here = pos(a)
        # P741：20:58–20:59 a3 在飞（status.flying，z 先升后降）时虚弱期跟随每 1–3 秒重下 goto，位置在变但不是自己走的，
        # 被判「连续两段走不动」24 次。飞行中不规划不计卡点：等落地（最多 120 秒），返回 False 让调用方落地后重新判断
        try:
            if (getattr(a, "_last_status", None) or {}).get("flying"):
                _t741 = time.time()
                while time.time() - _t741 < 120 and not getattr(a, "_cancel", False):
                    if time.time() - _GIVEUP_LOG.get("p741", 0) > 60:
                        _GIVEUP_LOG["p741"] = time.time()
                        log(a, "[P741] 在空中，goto 等落地再寻路，不计走不动")
                    time.sleep(3)
                    pos(a)
                    if not (a._last_status or {}).get("flying"):
                        break
                return False
        except Exception as ex741:   # noqa: BLE001
            log(a, f"[P741] 飞行检查出错：{repr(ex741)[:80]}")
        # P1008：xy 已在 40 码内但楼层差 >10 码（Wizard's Sanctum 训练师在只有塔顶传送门能进的房间里），xy 到了不等于到了：
        # 先问 path_plan 有没有 portal；没有 portal 就照下面原逻辑（xy 到了就算到，不改变旧行为）
        if dist(here, target) <= 40 and abs(here[2] - z) > P1008_Z_GAP and _p1008_n < P1008_MAX:
            _pl = a.call("path_plan", x=x, y=y, z=z)
            if isinstance(_pl, dict) and isinstance(_pl.get("portal"), dict) and _pl.get("status") != "complete":
                _p1008_n += 1
                if _p1008_take_portal(a, _pl["portal"], here, timeout):
                    continue
                UNREACH.setdefault(_ukey(x, y), []).append(time.time())
                return False
        if dist(here, target) <= tol:
            return True
        if dist(here, target) <= 40:
            return _walk(a, x, y, z, tol, timeout) <= tol * 3
        plan = a.call("path_plan", x=x, y=y, z=z)
        if not isinstance(plan, dict):
            return _walk(a, x, y, z, tol, timeout) <= tol * 3
        # P1008：服务器在目标走不通时返回 portal {x,y,z,radius,lands_at}：先走进传送门，落地后从 lands_at 重新规划（最多 P1008_MAX 次，不死循环）
        if isinstance(plan.get("portal"), dict) and plan.get("status") != "complete" and _p1008_n < P1008_MAX:
            _p1008_n += 1
            if _p1008_take_portal(a, plan["portal"], here, timeout):
                continue
            UNREACH.setdefault(_ukey(x, y), []).append(time.time())
            return False
        _cps = plan.get("checkpoints") or []
        _cl = has_cliff(_cps)
        # P626：暴风城 Dungar（z100）去 Mage Quarter 法师训练师（z29.7），目标比起点低 40+ 码，服务器导航网格的下坡
        # 检查点稀疏、单段落差 >12，被当悬崖放弃，5 人 20:17 两趟都没走到。落差大的下坡行程里，服务器给的完整路线
        # 本来就要下降，单段落差放宽到 P626_DROP（真悬崖多为 >25 码的单段）；放宽后仍有悬崖才放弃
        if _cl and here[2] - z > P626_Z_GAP:
            try:
                if not has_cliff(_cps, P626_DROP):
                    _cl = False
                    _k626 = ("p626", _ukey(x, y))
                    if time.time() - _GIVEUP_LOG.get(_k626, 0) > 120:
                        _GIVEUP_LOG[_k626] = time.time()
                        log(a, f"[P626] 目标比现在低 {round(here[2] - z)} 码，路线单段落差 ≤{round(P626_DROP)}，"
                               f"不当悬崖，照服务器路线走 ({round(x)},{round(y)})")
            except Exception as ex626:   # noqa: BLE001
                log(a, "[P626] 悬崖放宽判断出错:", repr(ex626)[:80])
        if _cl:
            log(a, f"路线 ({round(x)},{round(y)}) 有悬崖落差，放弃这条路")
            return False
        wd = water_dip(plan.get("checkpoints") or [], here, target)
        # P1003：同一水点反复被拒时先换陆地路线，再按水面段 / 呼吸 / 血量放行；出错只记日志、走原拒绝逻辑
        _r1003 = None
        if wd and not getattr(a, "_p1003_busy", False):
            try:
                a._p1003_busy = True
                _r1003 = _p1003_water(a, here, target, wd, _cps)
                if _r1003 and _r1003[0] == "via":
                    _v = _r1003[1]
                    _server_goto(a, _v[0], _v[1], _v[2], 15, timeout, 4)
                    a._p1003_busy = False
                    if dist(pos(a), _v) <= 40:
                        continue                  # 到了中转点，下一轮从这里重新规划去终点
                    _r1003 = None
            except Exception as ex1003:   # noqa: BLE001
                log(a, f"[P1003] 出错：{repr(ex1003)[:100]}")
                _r1003 = None
            finally:
                a._p1003_busy = False
        if wd and _r1003 and _r1003[0] == "swim":
            wd = None                     # 放行：照服务器路线走，游泳由 breath_guard / P995 / P998 接管
        if wd:
            # P270：22:50:47–22:54:54 追队路线被「防溺水」放弃后，调用方每 2–3 秒原样重算（约 102 行），人原地不动。
            # 同一终点 120 秒内放弃 ≥3 次后进入 30 秒冷却：冷却内直接返回 False，不再请求 path_plan、不刷日志
            _now = time.time()
            _wk = _ukey(x, y)
            _wl = [t for t in WATER_DIP_T.get(_wk, []) if _now - t < 120]
            WATER_DIP_T[_wk] = _wl + [_now]
            if len(_wl) >= 3:
                WATER_DIP_COOL[_wk] = _now + 30
            if _now < WATER_DIP_COOL.get(_wk, 0):
                time.sleep(2)
                return False
            # P114：15:42 A 去暴风城训练师 Nara Meideros，路线从 Westfall 北岸直线下海，
            # 三人在 (-9301,1123,-19) 溺水。路线中段比起终点都低 15 码以上、又在海平面 8 码以下：当成走海路，不走
            log(a, f"路线 ({round(x)},{round(y)}) 中段在 {[round(v) for v in wd]} 潜到水下，放弃这条路（防溺水）")
            # P933：零移动的拒绝也记 UNREACH，同一目的地 15 分钟 3 次走 P62/P750 放弃分支（原来只有 path unreachable 才记）
            UNREACH.setdefault(_ukey(x, y), []).append(time.time())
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
        if (getattr(a, "_last_status", None) or {}).get("map") == 369:
            return False                    # P682：这一段被传进地铁地图，不再规划下一段，交 tram.rescue
        # P269 重开：来回晃（每段都挪了 >3 码）也算没进展：这一段后离终点没比之前最近的近 8 码
        _td = dist(pos(a), target)
        # P275：23:34 绕行路程 >1400 码时直线距离先变大再变小，不能只看直线：这一段挪出 40 码以上就不算「没进展」
        _stalled = _td > best_td - 8 and dist(pos(a), before_leg) < 40
        best_td = min(best_td, _td)
        if (getattr(a, "_last_status", None) or {}).get("flying"):
            continue                    # P741：这一段途中进了飞行，不算没进展，下一轮开头等落地
        if dist(pos(a), before_leg) < 3 or _stalled:
            no_prog += 1
            if no_prog >= 2 and (getattr(a, "_last_status", None) or {}).get("map") == 369:
                # P684：在地铁图 369 里坐标不同图，不算卡点、不写 STUCK / 永久卡点，交 tram.rescue 出站
                log(a, f"[P684] 在地铁地图 369（{[round(v) for v in pos(a)]}），不记卡点，交给 tram.rescue 出站")
                return False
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
                _recent = [s for s in STUCK if math.dist(s[:2], (x, y)) < 30 and s[4] - 7200 > now - 600]
                if len(_recent) >= STUCK_COOL_N and now >= STUCK_COOL.get(_ukey(x, y), 0):
                    STUCK_COOL[_ukey(x, y)] = now + STUCK_COOL_SECS
                    log(a, f"[P340] 去 ({round(x)},{round(y)}) 10 分钟内走不动 {len(_recent)} 次，"
                           f"{STUCK_COOL_SECS // 60} 分钟内不再请求这个目的地的寻路")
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
PERM_STUCK_R = 50   # P715：同一道坡卡点相距 30–45 码、z 差 20，25 码分不到一簇，放宽到 50 码（不看 z）
PERM_AVOID_R = 20
PERM_STUCK_TTL = 72 * 3600   # 永久卡点最后一次卡住后 72 小时不再生效（又卡住会续期）
PERM_BLOCK_N = 6     # 同一永久卡点 10 分钟内挡住这么多次（绕不开）就删掉
_PERM_BLOCK = globals().get("_PERM_BLOCK") or {}
P926_HITS = 3          # P926：陡坡带内同一永久卡点 10 分钟内「没找到绕行点」这么多次就不再走服务器路线
P926_BLOCK_S = 600     # P926：封 600 秒，之后 600 秒放行（降级，不永久）
_P926_STATE = globals().get("_P926_STATE") or {}


def _perm_load():
    try:
        return json.load(open(PERM_STUCK_FILE))
    except (OSError, ValueError):
        return []


P1003_NOREG_S = 600     # P1003：永久卡点因「必经之路」被删后，这么久内同一处不再登记（期限到自动恢复）
_P1003_NOREG = globals().get("_P1003_NOREG") or []    # [(x, y, 到期时间)]


def note_perm_stuck(x, y, z):
    try:
        _nw = time.time()
        if any(_nw < t and math.dist((px, py), (x, y)) < PERM_STUCK_R for px, py, t in _P1003_NOREG):
            return                      # P1003：刚被删的必经卡点，窗口内不再登记，免得删了又记
    except Exception:   # noqa: BLE001
        pass
    spots = _perm_load()
    # P715：取 50 码内最近的一个并入同一簇，而不是第一个
    # P727：按 z 分层，同一 (x,y) 但 z 差 >30 是台地和谷底两层，分开记
    _near = [s for s in spots if math.dist((s["x"], s["y"]), (x, y)) < PERM_STUCK_R and abs(s.get("z", z) - z) <= 30]
    hit = min(_near, key=lambda s: math.dist((s["x"], s["y"]), (x, y))) if _near else None
    if hit:
        hit["n"] = hit.get("n", 1) + 1
        hit["last"] = time.strftime("%Y-%m-%d %H:%M:%S")
        if hit["n"] == PERM_STUCK_N:
            try:
                print(f"[{time.strftime('%H:%M:%S')}][sys] [P715] 卡点簇 ({round(hit['x'])},{round(hit['y'])}) 合并到 {hit['n']} 次，记为永久卡点（半径 {PERM_STUCK_R} 码）", flush=True)
            except Exception:   # noqa: BLE001
                pass
    else:
        spots.append({"x": round(x, 1), "y": round(y, 1), "z": round(z, 1), "n": 1,
                      "last": time.strftime("%Y-%m-%d %H:%M:%S")})
    tmp = PERM_STUCK_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(spots, f, ensure_ascii=False)
    os.replace(tmp, PERM_STUCK_FILE)


def perm_stuck_spots():
    """[(x, y, z)]：累计卡了 PERM_STUCK_N 次以上的位置。"""
    # 用户 2026-11-30「规则库不要这么死板」：永久卡点原来一旦记上永不过期（11-30 共 120 个），连必经的隧道口都挡了 6 小时。
    # 改成有期限：最后一次卡住后 PERM_STUCK_TTL 内才生效；期间又卡住会刷新 last，真正的坏点会一直留着
    now = time.time()
    out = []
    for s in _perm_load():
        if s.get("n", 0) < PERM_STUCK_N:
            continue
        try:
            age = now - time.mktime(time.strptime(s.get("last", ""), "%Y-%m-%d %H:%M:%S"))
        except (ValueError, TypeError):
            age = 0
        if age <= PERM_STUCK_TTL:
            out.append((s["x"], s["y"], s.get("z", 0)))
    return out


def _path_hits_stuck(path, start, end):
    """路线经过的第一个永久卡点（起点 / 终点本身就在卡点旁的不算）。"""
    spots = [s for s in perm_stuck_spots() if math.dist(s[:2], start[:2]) > 40 and math.dist(s[:2], end[:2]) > 40]
    for p in path:
        for s in spots:
            if math.dist(p[:2], s[:2]) < PERM_AVOID_R and abs((p[2] if len(p) > 2 else s[2]) - s[2]) < 30:
                return s
    return None


P810_DEATH_R = 120       # P810：绕行点 120 码内 10 分钟内已有人死亡就否决
P810_DEATH_S = 600
P810_REPEAT_R = 100      # P810：同一永久卡点 3 分钟内再次绕行，新绕行点离上次 100 码内就换一个
P810_REPEAT_S = 180
_p810_last = {}          # {(卡点x, 卡点y): [(时间, vx, vy)]}


def _p810_recent_deaths(secs=P810_DEATH_S):
    """P810：bot/deaths.jsonl 里最近 secs 秒内的死亡点 [(x, y)]（time 为本地时间）。读不到返回空。"""
    out = []
    try:
        now = time.time()
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "deaths.jsonl"), encoding="utf-8") as f:
            lines = f.readlines()[-60:]
        for ln in lines:
            try:
                rec = json.loads(ln)
                t = time.mktime(time.strptime(rec["time"], "%Y-%m-%d %H:%M:%S"))
                p = rec.get("pos") or []
            except Exception:   # noqa: BLE001
                continue
            if 0 <= now - t <= secs and len(p) >= 2:
                out.append((p[0], p[1]))
    except Exception:   # noqa: BLE001
        pass
    return out


P810_ZONE_R = 150        # P810：同一 120 码 10 分钟内已死 ≥2 人，之后 30 分钟路线不穿这 150 码
P810_ZONE_S = 1800
_p810_zone_cache = (0.0, [])


def _p810_death_zones():
    """P810：deaths.jsonl 里「120 码内 10 分钟内 ≥2 人死亡」的簇，30 分钟内有效。返回 [(x, y, 最后一次死亡时间)]。5 秒缓存。"""
    global _p810_zone_cache
    now = time.time()
    if now - _p810_zone_cache[0] < 5:
        return _p810_zone_cache[1]
    ds = []
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "deaths.jsonl"), encoding="utf-8") as f:
            lines = f.readlines()[-80:]
        for ln in lines:
            try:
                rec = json.loads(ln)
                t = time.mktime(time.strptime(rec["time"], "%Y-%m-%d %H:%M:%S"))
                p = rec.get("pos") or []
                if 0 <= now - t <= P810_ZONE_S + P810_DEATH_S and len(p) >= 2 and rec.get("map", 0) == 0:
                    ds.append((t, p[0], p[1]))
            except Exception:   # noqa: BLE001
                continue
    except Exception:   # noqa: BLE001
        pass
    zones = []
    for t, x, y in ds:
        near = [d for d in ds if abs(d[0] - t) <= P810_DEATH_S and math.dist((d[1], d[2]), (x, y)) <= P810_DEATH_R]
        if len(near) >= 2:
            last = max(d[0] for d in near)
            if now - last <= P810_ZONE_S and not any(math.dist((z[0], z[1]), (x, y)) < 40 for z in zones):
                zones.append((x, y, last))
    _p810_zone_cache = (now, zones)
    return zones


def _p810_path_zone(path, start, end):
    """P810：路线穿过死亡簇动态圈时返回 (x, y)。起点 / 终点已在圈内的不算（跑尸、去救人要能进去）。"""
    for x, y, _t in _p810_death_zones():
        if math.dist((x, y), start[:2]) <= P810_ZONE_R + 30 or math.dist((x, y), end[:2]) <= P810_ZONE_R + 30:
            continue
        if any(math.dist((x, y), p[:2]) <= P810_ZONE_R for p in path):
            return (round(x), round(y))
    return None


def detour_stuck(nav, mp, start, end, path):
    """路线经过永久卡点时，在卡点两侧找绕行点；找到返回新路线和说明，找不到返回 (path, None)。"""
    s = _path_hits_stuck(path, start, end)
    if not s:
        return path, None
    dx, dy = end[0] - start[0], end[1] - start[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L
    _now = time.time()
    _hist = [h for h in _p810_last.get((round(s[0]), round(s[1])), []) if _now - h[0] < P810_REPEAT_S]
    _deaths = _p810_recent_deaths()
    # P810 重开：原来的「3 分钟内已绕过的点 100 码内不再选」会把仅有的几个绕行点锁死（03:20–09:00 全队原地 5h50m），
    # 重复否决整条删掉；「同一目标连续失败」由 brain 的 P839 目标冷却兜底。这里只留死亡否决
    for off in (60, -60, 100, -100, 150, -150, 220, -220):
        vx, vy = s[0] + nx * off, s[1] + ny * off
        # P810：绕行点 120 码内 10 分钟内有人死亡（Leech Stalker / Black Slime 簇连死 3 人）→ 换下一个偏移
        if any(math.dist((vx, vy), d) < P810_DEATH_R for d in _deaths):
            continue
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
        _p810_last[(round(s[0]), round(s[1]))] = _hist + [(_now, vx, vy)]
        return cand, f"绕开永久卡点 {[round(s[0]), round(s[1])]}（经 {[round(vx), round(vy)]}）"
    if _deaths:
        print(f"[{time.strftime('%H:%M:%S')}][sys] [P810] 永久卡点 {[round(s[0]), round(s[1])]} 的绕行点都被近期死亡否决（死亡点 {len(_deaths)}）", flush=True)
    # 用户 2026-11-30「为啥全体过几个小时都没经验」：Thelsamar 西口 (-5070,-2697) 是去湿地的唯一大路（Dun Algaz 隧道口），
    # 11-29 22:57 被记成永久卡点后，每次出发都「经过永久卡点，没找到绕行点」，03:20–08:57 全队一直原地，0 经验。
    # 同一个永久卡点 10 分钟内被「没找到绕行点」挡了 PERM_BLOCK_N 次，说明它是必经之路，删掉这个卡点
    try:
        k = (round(s[0]), round(s[1]))
        now = time.time()
        hits = [t for t in _PERM_BLOCK.get(k, []) if now - t < 600] + [now]
        _PERM_BLOCK[k] = hits
        # P926：Wetlands Dragonmaw 高地 16 个卡点连成陡坡带，绕开一个落到下一个，goto 仍回服务器路线（James Halloran 31 分钟）。
        # 150 码内 24 小时内 ≥5 个卡点 = 陡坡带；10 分钟内「没找到绕行点」≥3 次就让 nav_goto 返回 False（不再走服务器路线），
        # 封 600 秒后放行 600 秒（降级，不永久）；陡坡带的卡点不走下面「必经之路删卡点」
        _band = False
        try:
            # P926 重开：原来只数 s 周围 150 码，Dragonmaw 高地卡点散在 600 码里，每点周围不足 5 个 → 0 命中。
            # 改成单链接聚类：相邻 ≤150 码的卡点连成一簇（48 小时内），s 所在簇 ≥5 个就是陡坡带
            _pts = []
            for p in _perm_load():
                try:
                    if now - time.mktime(time.strptime(p.get("last", ""), "%Y-%m-%d %H:%M:%S")) <= 172800:
                        _pts.append((p["x"], p["y"]))
                except Exception:   # noqa: BLE001
                    pass
            _comp, _todo = {tuple(s[:2])}, [tuple(s[:2])]
            while _todo:
                _c = _todo.pop()
                for _q in _pts:
                    if _q not in _comp and math.dist(_q, _c) <= 150:
                        _comp.add(_q)
                        _todo.append(_q)
            _band = len(_comp) >= 8      # 含 s 自己；8 以上才算（Thelsamar 西口必经之路簇仅 6，仍走「删卡点」）
            if _band and len(hits) == P926_HITS:
                print(f"[{time.strftime('%H:%M:%S')}][sys] [P926] 卡点 {[round(s[0]), round(s[1])]} 属于 {len(_comp)} 点陡坡带簇", flush=True)
        except Exception:   # noqa: BLE001
            _band = False
        if _band and len(hits) >= P926_HITS:
            _st = _P926_STATE.get("t0", 0)
            if not _st or now - _st > 1200:
                _st = _P926_STATE["t0"] = now
            if now - _st <= P926_BLOCK_S:
                _P926_STATE["last"] = (now, k)
                return path, f"[P926] 陡坡带永久卡点 {list(k)} 10 分钟内 {len(hits)} 次没找到绕行点，不再走服务器路线"
        if len(hits) >= PERM_BLOCK_N and not _band:
            spots = [p for p in _perm_load() if math.dist((p["x"], p["y"]), s[:2]) > 5]
            tmp = PERM_STUCK_FILE + ".tmp"
            with open(tmp, "w") as f:
                json.dump(spots, f, ensure_ascii=False)
            os.replace(tmp, PERM_STUCK_FILE)
            _PERM_BLOCK.pop(k, None)
            _P1003_NOREG[:] = [e for e in _P1003_NOREG if e[2] > time.time()] + [(s[0], s[1], time.time() + P1003_NOREG_S)]
            print(f"[{time.strftime('%H:%M:%S')}][sys] [永久卡点] {list(k)} 10 分钟内挡住路线 {PERM_BLOCK_N} 次且绕不开，"
                  f"是必经之路，删掉这个卡点", flush=True)
            return path, None
    except Exception:   # noqa: BLE001
        pass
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

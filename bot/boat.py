"""坐船 / 飞艇（用户 2026-11-30「坐船已经有 api 的 tool 了，请检查 api 并利用」）。

服务器接口（cmangos-mcp）：
  look.transports  [{id, name, type, pos, distance, state: docked|moving, departs_in_sec, can:['board']}]，船从远处就能看到
  board_transport(id)   船停靠（docked）时，人站在码头、离甲板 40 码内（上下 15 码）才能上
  leave_transport()     船停靠在你的站时下船
上船后不要 move_to。

由 bot/orders.json 的 {"do":"boat","from":[x,y,z],"to":[x,y],"to_map":1} 驱动，每个队长 tick 调一次 tick()：
  1. 全队先走到出发码头（from）；
  2. 解除跟随，每人自己等船、上船（没赶上的等下一班，不全队下船重来）；
  3. 船停靠时如果到了 to 附近（to_map 上、TO_R 码内）就下船；停在别处就留在船上（船会开回来 / 开往下一站）。
  4. 全员到了 to 一侧：这一步完成（step["done"]=True）。
船名 → 停靠过的码头位置记在 bot/boat_routes.json，学到之后不再上开往别处的船。
"""
import json
import math
import os
import threading
import time

from lib import goto, log

HERE = os.path.dirname(os.path.abspath(__file__))
ROUTES = os.path.join(HERE, "boat_routes.json")
DOCK_NEAR = 35        # 码：离船这么近再上（接口要求 40 码内）
SHIP_SEEN_R = 250     # 码：出发码头这么远内的船才算「这个码头的船」
TO_R = 400            # 码：停靠点离目的地这么近算到站
RIDE_MAX_S = 1500     # 一个人坐船最多这么久


def _st(x):
    s = x.a.call("status")
    return s if isinstance(s, dict) else {}


def _pos(p):
    if isinstance(p, dict):
        return (p.get("x", 0), p.get("y", 0), p.get("z", 0))
    return tuple(p)


_TYPES = {"types": None}    # tick() 按步骤的 "type" 设置；None = 不限


def _ships(x):
    """用户 2026-11-30「坐船、电梯、地铁、飞船应该都是同一套 API」：look.transports 里的船 / 飞艇 / 地铁 / 电梯都一样处理，
    步骤可以用 "type" 限定（如 "ship"、"zeppelin"、"elevator"），不写就不限。"""
    r = x.a.call("look", limit=40)
    ts = (r.get("transports") if isinstance(r, dict) else None) or []
    want = _TYPES["types"]
    return [t for t in ts if t.get("pos") and (not want or t.get("type") in want)]


def _routes():
    try:
        return json.load(open(ROUTES, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _learn(name, mp, pos):
    if not name:
        return
    d = _routes()
    docks = d.setdefault(name, [])
    if not any(q[0] == mp and math.dist(q[1:3], pos[:2]) < 150 for q in docks):
        docks.append([mp, round(pos[0]), round(pos[1])])
        tmp = ROUTES + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, ROUTES)


def _goes_wrong(name, to, to_map):
    """学到过这艘船的所有码头，且没有一个在目的地附近 → 不是我们要的船。"""
    docks = _routes().get(name) or []
    return len(docks) >= 2 and not any(q[0] == to_map and math.dist(q[1:3], to[:2]) < TO_R for q in docks)


def _ride_one(x, frm, to, to_map, deadline):
    """一个人：在出发码头等船、上船、到站下船。返回是否到站。"""
    boarded, name, t_board = False, None, 0.0
    while time.time() < deadline:
        st = _st(x)
        on = bool((st.get("transport") or {}).get("on"))
        if not on:
            p = _pos(st.get("pos") or {})
            if st.get("map") == to_map and math.dist(p[:2], to[:2]) < TO_R:
                return True                                   # 已经在目的地一侧
            if boarded:                                       # 下错站（被挤下 / 停靠时掉下去）：回不来就报
                log(x.a, f"[坐船] {x.name} 不在船上，也不在目的地附近（{[round(v) for v in p[:2]]}），这趟坐船失败")
                return False
            if not boarded and math.dist(p[:2], frm[:2]) > 150:
                log(x.a, f"[坐船] {x.name} 不在出发码头（离 {round(math.dist(p[:2], frm[:2]))} 码），不在这里等船")
                return False
            ships = [t for t in _ships(x) if math.dist(_pos(t["pos"])[:2], frm[:2]) < SHIP_SEEN_R
                     and not _goes_wrong(t.get("name"), to, to_map)]
            dock = [t for t in ships if t.get("state") == "docked" and (t.get("departs_in_sec") is None or t["departs_in_sec"] >= 5)]
            if not dock:
                time.sleep(3)
                continue
            t = min(dock, key=lambda t: t.get("distance") or 99)
            sp = _pos(t["pos"])
            if (t.get("distance") or 99) > DOCK_NEAR:
                f = DOCK_NEAR * 0.6 / max(1.0, t.get("distance") or 1.0)
                tx, ty = sp[0] + (p[0] - sp[0]) * f, sp[1] + (p[1] - sp[1]) * f
                x.a.call("move_to", x=tx, y=ty, z=p[2])
                time.sleep(4)
            r = x.a.call("board_transport", id=t["id"])
            if isinstance(r, dict) and r.get("ok"):
                boarded, name, t_board = True, t.get("name"), time.time()
                _learn(name, st.get("map"), frm)
                log(x.a, f"[坐船] {x.name} 上了 {name}")
            else:
                log(x.a, f"[坐船] {x.name} 上 {t.get('name')} 没成功：{str((r or {}).get('error') if isinstance(r, dict) else r)[:80]}")
                time.sleep(4)
            continue
        # 在船上：停靠时看是不是到站
        if time.time() - t_board > RIDE_MAX_S:
            log(x.a, f"[坐船] {x.name} 坐了 {RIDE_MAX_S // 60} 分钟还没到，停靠时下船")
        mine = next((t for t in _ships(x) if t.get("name") == name), None)
        p = _pos(st.get("pos") or {})
        if mine and mine.get("state") == "docked":
            _learn(name, st.get("map"), p)
            arrived = st.get("map") == to_map and math.dist(p[:2], to[:2]) < TO_R
            if arrived or time.time() - t_board > RIDE_MAX_S:
                r = x.a.call("leave_transport")
                if isinstance(r, dict) and r.get("ok"):
                    log(x.a, f"[坐船] {x.name} 到站下船（{[round(v) for v in p[:2]]}）")
                    return arrived
        time.sleep(3)
    return False


def tick(m, party, step, save):
    """队长 tick：执行一次坐船步骤。做了事返回 True。"""
    frm, to = step["from"], step["to"]
    to_map = step.get("to_map", 1)
    _ty = step.get("type")
    _TYPES["types"] = set([_ty] if isinstance(_ty, str) else _ty) if _ty else None
    lst = _st(m)
    if lst.get("map") == to_map and math.dist(_pos(lst.get("pos") or {})[:2], to[:2]) < TO_R \
            and all(_st(x).get("map") == to_map for x in party.members):
        step["done"] = True
        save()
        log(m.a, f"[坐船] 全队到了 {step.get('to_name') or to}，这一步完成")
        return True
    # 2026-11-30 20:27：去程没坐成船（人还在东部王国），回程步骤 to_map=0 与当前地图相同，原来跳过「去码头」直接在洛克莫丹等船，
    # 队长线程卡在 join 里 20 多分钟。出发码头在别的大陆 / 人和目的地在同一张地图却不在码头：这一步不适用，直接完成
    if step.get("from_map") is not None and lst.get("map") != step["from_map"]:
        step["done"] = True
        save()
        log(m.a, f"[坐船] 人不在出发码头那张地图（map {lst.get('map')}），这一步不用坐，跳过")
        return True
    if lst.get("map") == to_map and step.get("from_map") is None and math.dist(_pos(lst.get("pos") or {})[:2], frm[:2]) > 300:
        step["done"] = True
        save()
        log(m.a, "[坐船] 已经在目的地那张地图、又不在出发码头，这一步不用坐，跳过")
        return True
    # 1) 走到出发码头（全队一起）
    if math.dist(_pos(lst.get("pos") or {})[:2], frm[:2]) > 60:
        log(m.a, f"[坐船] 全队去 {step.get('from_name') or '码头'} 等船（{round(math.dist(_pos(lst['pos'])[:2], frm[:2]))} 码）")
        try:
            party.gather(list(party.p907_leg(list(frm))))     # P907：绕开 Mosshide 营心
        except Exception as ex:   # noqa: BLE001
            log(m.a, f"[坐船] 去码头出错：{repr(ex)[:80]}")
        return True
    # 2) 到了码头：解除跟随，各自坐船
    got = party.grab_followers()
    try:
        try:
            party._unfollow_all()
        except Exception:   # noqa: BLE001
            pass
        deadline = time.time() + RIDE_MAX_S + 600
        res = {}

        def one(x):
            try:
                res[x.name] = _ride_one(x, frm, to, to_map, deadline)
            except Exception as ex:   # noqa: BLE001
                res[x.name] = False
                log(x.a, f"[坐船] 出错：{repr(ex)[:100]}")
        ts = [threading.Thread(target=one, args=(x,), daemon=True) for x in party.members]
        [t.start() for t in ts]
        for t in ts:
            t.join(max(1, deadline - time.time()))
        ok = [k for k, v in res.items() if v]
        log(m.a, f"[坐船] 这一趟到站：{ok or '没有人'}；没到：{[k for k, v in res.items() if not v] or '无'}")
        if len(ok) == len(party.members):
            step["done"] = True
        step["tries"] = step.get("tries", 0) + 1
        save()
    finally:
        party.release(got)
    return True

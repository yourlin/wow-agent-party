"""打副本（用户 2026-11-24「Atlas：规划副本」）。由 bot/orders.json 的 {"do":"dungeon","id":"TheDeadmines"} 步骤驱动，
资料在 guide/data/dungeons.json（Atlas 的首领顺序 + classic.db 坐标）。每个队长 tick 调一次 tick()：

  1. 不在副本地图：全队去入口（能飞 / 炉石就用），到了每人 enter_dungeon；
  2. 在副本里：附近（TRASH_R 码内）有活着的敌对怪先打；否则去下一个没打的首领点，
     首领在就打，到点上看不到活的就算打过了（死了或别人打了）；物体步骤（火药桶）就 use_object，再用 then 写的物体（炮）；
  3. 必打的首领都打过：全队炉石出副本，这一步完成。
进度写在指令步骤里（killed），重启后接着打。副本里精英怪不算「高级/稀有怪」（brain._rare_mob 看 in_dungeon），
否则队员不协助、看见就撤。
"""
import json
import os
import threading
import time

from lib import dist, goto, log

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "guide", "data", "dungeons.json")
TRASH_R = 35          # 码：这么近的活敌对怪先清
AT_BOSS_R = 25        # 码：走到首领点这么近、看不到活的首领就算打过了
_INSIDE = {"map": None, "names": set(), "t": 0.0}


def data(did):
    try:
        return json.load(open(DATA, encoding="utf-8")).get(did)
    except (OSError, ValueError):
        return None


def inside_names(map_id):
    """副本地图上所有怪的名字（brain._rare_mob 用：副本里这些精英不当高级/稀有怪）。"""
    if _INSIDE["map"] != map_id:
        import sqlite3
        names = set()
        try:
            db = sqlite3.connect(f"file:{os.path.join(HERE, '..', 'data', 'classic.db')}?mode=ro", uri=True)
            names = {r[0] for r in db.execute("SELECT DISTINCT t.Name FROM creature c JOIN creature_template t "
                                              "ON t.Entry = c.id WHERE c.map = ?", (map_id,))}
            db.close()
        except Exception:   # noqa: BLE001
            pass
        _INSIDE.update(map=map_id, names=names)
    return _INSIDE["names"]


def in_dungeon(name):
    """name 是当前所在副本里的怪，且最近 60 秒有人在副本里。"""
    return time.time() - _INSIDE["t"] < 60 and name in _INSIDE["names"]


def _pos(p):
    return (p["x"], p["y"], p.get("z", 0))


def _enter(m, party, d):
    import brain as B
    ent = d["entrance"]
    ep = _pos(ent)
    if dist(m.pos, ep) > 60:
        if B.maybe_hearth(m, party, list(ep)):
            return True
        log(m.a, f"[副本] 全队去 {d['zh']} 入口（{round(dist(m.pos, ep))} 码，{B.eta_txt(dist(m.pos, ep))}）")
        party.gather(ep)
        return True
    got = party.grab_followers()
    try:
        res = {}

        def one(x):
            res[x.name] = x.a.call("enter_dungeon")
        ts = [threading.Thread(target=one, args=(x,)) for x in party.members]
        [t.start() for t in ts]
        [t.join(30) for t in ts]
        log(m.a, f"[副本] 进 {d['zh']}：" + "；".join(f"{k} {str(v)[:60]}" for k, v in res.items()))
    finally:
        party.release(got)
    time.sleep(3)
    return True


def _leave(m, party, d):
    import brain as B
    log(m.a, f"[副本] {d['zh']} 必打首领都打过了，全队炉石出副本")
    try:
        party._unfollow_all()
    except Exception:   # noqa: BLE001
        pass
    time.sleep(1.5)
    ts = [threading.Thread(target=x.a.call, args=("use_item",), kwargs={"item": "Hearthstone"}) for x in party.members]
    [t.start() for t in ts]
    [t.join(20) for t in ts]
    try:
        B._mark_hearth(party)
    except Exception:   # noqa: BLE001
        pass
    time.sleep(12)


def tick(m, party, step, save):
    """执行一次。step 是 orders.json 里的这一步（dict，可写 killed / done）；save() 写盘。返回 True 表示这个 tick 用掉了。"""
    import brain as B
    import tactics as T
    d = data(step.get("id"))
    if not d:
        step["done"] = True
        save()
        log(m.a, f"[副本] 找不到副本资料 {step.get('id')}，跳过这一步")
        return False
    killed = step.setdefault("killed", [])
    must = [b for b in d["bosses"] if not b.get("optional")]
    if m.map != d["map"]:
        if all((b.get("name") or b.get("object")) in killed for b in must):
            step["done"] = True
            save()
            log(m.a, f"[副本] {d['zh']} 打完了")
            return False
        lo = min((x.level or 0) for x in party.members)
        if lo < d["min_level"]:
            log(m.a, f"[副本] 队伍最低 {lo} 级，{d['zh']} 要 {d['min_level']} 级，先不去")
            return False
        return _enter(m, party, d)
    _INSIDE["t"] = time.time()
    inside_names(d["map"])
    ents = m.look(limit=60)
    m.loot_nearby(30, ents)
    # 1) 先清身边的怪
    near = [e for e in ents if T.hostile_alive(e) and (e.get("distance") or 99) <= TRASH_R
            and e.get("reaction") == "hostile" and not T.sapped(e.get("id"))]
    if near:
        e = T.pick_target(near, ents, m.pos)
        B.hunt(m, party, e)
        return True
    # 2) 下一个首领 / 物体
    nxt = next((b for b in d["bosses"] if (b.get("name") or b.get("object")) not in killed), None)
    if nxt is None:
        _leave(m, party, d)
        step["done"] = True
        save()
        return True
    key = nxt.get("name") or nxt.get("object")
    bp = (nxt["x"], nxt["y"], nxt["z"])
    if nxt.get("name"):
        boss = next((e for e in ents if e.get("name") == key and e.get("alive", True)), None)
        if boss and (boss.get("distance") or 99) <= 60:
            log(m.a, f"[副本] 打首领 {key}（{nxt.get('level')} 级）")
            B.hunt(m, party, boss)
            return True
        if dist(m.pos, bp) <= AT_BOSS_R:
            killed.append(key)
            save()
            log(m.a, f"[副本] {key} 不在了（已打死），下一个")
            return True
    else:
        if dist(m.pos, bp) <= 8:
            for nm in (key, nxt.get("then")):
                o = next((e for e in m.look(limit=60) if e.get("kind") == "object" and e.get("name") == nm), None) if nm else None
                if o:
                    goto(m.a, *o["pos"], tol=2.5, timeout=20)
                    r = m.a.call("use_object", target=o["id"])
                    log(m.a, f"[副本] 使用 {nm}：{str(r)[:80]}")
                    time.sleep(2)
            killed.append(key)
            save()
            return True
    B.log_every(m.a, f"dgo:{key}", 30, f"[副本] 去 {key}（{round(dist(m.pos, bp))} 码）")
    goto(m.a, *bp, tol=6 if nxt.get("name") else 3, timeout=40, max_legs=4)
    return True

"""盗贼开锁（用户 2026-11-20 16:00：盗贼遇到附近要开锁的箱子就去开，练开锁技能）。

- Pick Lock 是 16 级在盗贼训练师学的（npc_trainer：spell 6480，18 银）；没学会之前这里什么都不做。
- 背包里的带锁物品（Lockbox / Junkbox 等，classic.db：Flags&4 且 lockid>0）：cast Pick Lock 到这个物品上
  （cast 的 item 参数），开锁后 use_item 打开、再 loot loot_id（benilla#45 的两步）。
- 附近的带锁箱子（gameobject_template type=3 且 data0=lockId>0）：35 码内、脱战、箱子 25 码内没有活着的敌对怪时
  走过去，cast Pick Lock 到箱子上，再 use_object 拿东西。
- 技能不够 / 接口不支持等失败：同一个箱子 30 分钟内不再试，原因写进日志（「[开锁] …」）。
- 带锁物品在队里有盗贼时不卖（brain._junk_ids 用 LOCKBOXES）。
"""
import sqlite3
import time
import os

from lib import dist, goto, log

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "classic.db")
PICK_LOCK = "Pick Lock"
NEAR = 35
SAFE_R = 25
RETRY = 1800
CAST_S = 5.5             # Pick Lock 读条 5 秒
_tried = globals().get("_tried") or {}      # (角色, 箱子 id / 物品 id) → 到这个时间前不再试
_cache = globals().get("_cache") or {}


def _db(q):
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        return list(c.execute(q))
    finally:
        c.close()


def lockboxes():
    if "items" not in _cache:
        _cache["items"] = {e: n for e, n in _db("SELECT entry, name FROM item_template WHERE (Flags & 4) AND lockid > 0")}
    return _cache["items"]


def chests():
    if "chests" not in _cache:
        _cache["chests"] = {n for (n,) in _db("SELECT DISTINCT name FROM gameobject_template WHERE type = 3 AND data0 > 0")}
    return _cache["chests"]


def _ok(m, key, name=None):
    if name and _tried.get((m.name, "name:" + name), 0) >= time.time():
        return False                      # P233：同名箱子 30 分钟内失败过，换了实体 id 也不重选
    return _tried.get((m.name, key), 0) < time.time()


LEARNED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lockpick_learned.json")


def _learned():
    """箱子名 → "ok"（开锁成功过）/ "no"（服务器说这种不用 / 不能开锁）。classic.db 里 type=3 带锁的箱子有 563 种，
    很多是任务箱子或只要「打开」的锁，哪些要 Lockpicking 得看 Lock.dbc（本地没有），所以试过一次就记住。"""
    try:
        import json
        return json.load(open(LEARNED))
    except (OSError, ValueError):
        return {}


def _learn(name, v):
    import json
    d = _learned()
    if d.get(name) != v:
        d[name] = v
        with open(LEARNED, "w") as f:
            json.dump(d, f, ensure_ascii=False, indent=0)


def _fail(m, key, what, why):
    _tried[(m.name, key)] = time.time() + RETRY
    _tried[(m.name, "name:" + str(what))] = time.time() + RETRY      # P233：同时按箱子名记
    log(m.a, f"[开锁] {what} 没开成（{str(why)[:100]}），30 分钟内不再试")


def _busy(m, secs):
    """用户 2026-11-21「剥皮中、开锁中收到全队前进，应完成手上动作后再执行」：开锁读条前先停跟随，
    并标记忙碌；队长的 _follow_all / 跟随补开都会跳过 _cast_busy 未到期的人，读完、拿完东西再跟上。"""
    if getattr(m, "_following", False):
        try:
            m.a.call("stop_follow")
        except Exception:   # noqa: BLE001
            pass
        m._following = False
    m._cast_busy = time.time() + secs


def _hostile_near(ents, p, r):
    return any(e.get("kind") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile"
               and dist(e["pos"], p) < r for e in ents)


def tick(m, party, ents):
    """返回 True 表示这一 tick 用掉了。"""
    if m.cls != "rogue":
        return False
    sp = m.spell(PICK_LOCK)
    if not sp:
        return False
    if (getattr(m, "_res_sick_until", 0) or 0) > time.time():
        return False                # P347：复活虚弱期不走去开锁（15:31 开 Briarthorn 走进怪群）
    st = m.st
    if st.get("combat") or st.get("attacker_details") or getattr(party, "target", None):
        return False
    if (st.get("life") or {}).get("state") not in (None, "alive"):
        return False
    # P611：12:08:25 Linyeshthree 在湖底（z46）去开 24 码外的 Glinting Mud，52 秒后溺水。人在 Redridge 湖框水面下 / 游泳时不开锁
    try:
        import tactics as _T611
        _p611 = st.get("pos") or {}
        if _p611 and (st.get("swimming") or _T611.p510_wet_pt(getattr(m, "map", 0), _p611["x"], _p611["y"], _p611["z"])):
            log_every_t611 = getattr(m, "_p611_lp_t", 0)
            if time.time() - log_every_t611 > 60:
                m._p611_lp_t = time.time()
                log(m.a, "[P611] 人在水里 / 湖框水面下，不开锁，先上岸")
            return False
    except Exception:   # noqa: BLE001
        pass
    # 1) 背包里的带锁物品
    inv = m.bag_items()
    boxes = lockboxes()
    for it in inv.get("items", []):
        if it["id"] not in boxes or not _ok(m, it["id"]):
            continue
        if inv.get("slots_free", 0) < 2:
            return False
        _busy(m, CAST_S + 3)
        r = m.a.call("cast", spell=sp["id"], item=it["id"])
        if isinstance(r, dict) and r.get("error"):
            _fail(m, it["id"], it["name"], r.get("error"))
            m._cast_busy = 0
            return True
        time.sleep(CAST_S)
        o = m.a.call("use_item", item=it["id"])
        if isinstance(o, dict) and o.get("loot_id"):
            got = m.a.call("loot", target=o["loot_id"])
            names = [i.get("name") for i in (got.get("items") or [])] if isinstance(got, dict) else []
            log(m.a, f"[开锁] 打开 {it['name']}：{names or o.get('contents') or '空'}（Lockpicking 练习）")
        else:
            _fail(m, it["id"], it["name"], (o or {}).get("error") if isinstance(o, dict) else o)
        return True
    # 2) 附近的带锁箱子
    names = chests()
    learned = _learned()
    objs = [e for e in ents if e.get("kind") == "object" and e.get("name") in names
            and not e.get("quest_objective") and learned.get(e.get("name")) != "no"
            and (e.get("distance") or 99) <= NEAR and _ok(m, e["id"], e.get("name"))]
    for e in sorted(objs, key=lambda x: x.get("distance") or 99):
        if _hostile_near(ents, e["pos"], SAFE_R):
            continue
        try:                                   # P611：水下的箱子（湖框内 z<60，如 Glinting Mud z≈42）不去开
            import tactics as _T611b
            if len(e["pos"]) > 2 and _T611b.p510_wet_pt(getattr(m, "map", 0), e["pos"][0], e["pos"][1], e["pos"][2]):
                continue
        except Exception:   # noqa: BLE001
            pass
        log(m.a, f"[开锁] 附近有带锁的 {e['name']}（{round(e.get('distance') or 0)} 码），去开锁")
        goto(m.a, *e["pos"], tol=4, timeout=30)
        try:   # P647：goto 被战斗 / 协助打断时没走到，不校验就 cast 会 ERR too far 并把箱子冷却 30 分钟；没到就不 cast、不 _fail，下个 tick 再来
            from lib import pos as _pos647
            _d647 = dist(_pos647(m.a), e["pos"])
            if _d647 > 8:
                from brain import log_every as _le647
                _le647(m.a, "p647_far", 30, f"[P647] 去开锁 {e['name']} 没走到（还差 {round(_d647)} 码），不 cast、不记冷却，下个 tick 再来")
                return False
        except Exception as _x647:   # noqa: BLE001
            log(m.a, f"[P647] 距离校验出错，照旧 cast：{_x647}")
        _busy(m, CAST_S + 3)
        r = m.a.call("cast", spell=sp["id"], target=e["id"])
        if isinstance(r, dict) and r.get("error") and "no such target" in str(r.get("error")).lower():
            # P388 后续：服务器 cast 的 target 只认单位（PlayerbotAI::PreflightCast 走 GetUnit），箱子 / 物体 id 一律
            # 「no such target」，Pick Lock 从没成功过（benilla issue 已提）。退一步直接 use_object，看服务器会不会自己处理开锁
            o0 = m.a.call("use_object", target=e["id"])
            log(m.a, f"[开锁] cast 不接受物体目标，改直接 use_object {e['name']} → {str(o0)[:140]}")
            if isinstance(o0, dict) and not o0.get("error"):
                _learn(e["name"], "ok")
                _tried[(m.name, e["id"])] = time.time() + RETRY
                m._cast_busy = 0
                return True
        if isinstance(r, dict) and r.get("error"):
            err = str(r.get("error")).lower()
            if any(k in err for k in ("not locked", "no lock", "invalid target", "bad target", "can't be", "cannot be")):
                _learn(e["name"], "no")              # 这种箱子不用 / 不能开锁（服务器 Lock.dbc 我们没有，靠试出来记住）
            _fail(m, e["id"], e["name"], "cast: " + str(r.get("error")))     # 开锁后续：标明是 cast 还是 use_object 报的 no such target
            m._cast_busy = 0
            return True
        time.sleep(CAST_S)
        o = m.a.call("use_object", target=e["id"])
        if isinstance(o, dict) and not o.get("error"):
            _learn(e["name"], "ok")
            log(m.a, f"[开锁] 打开 {e['name']}：{[i.get('name') for i in (o.get('items') or [])] or '空'}"
                     f"{'（背包满，有东西没拿到）' if o.get('all_stored') is False else ''}")
            _tried[(m.name, e["id"])] = time.time() + RETRY
        else:
            _fail(m, e["id"], e["name"], "use_object: " + str((o or {}).get("error") if isinstance(o, dict) else o))
        return True
    return False

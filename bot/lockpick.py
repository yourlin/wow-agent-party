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


def _ok(m, key):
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
    st = m.st
    if st.get("combat") or st.get("attacker_details") or getattr(party, "target", None):
        return False
    if (st.get("life") or {}).get("state") not in (None, "alive"):
        return False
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
            and (e.get("distance") or 99) <= NEAR and _ok(m, e["id"])]
    for e in sorted(objs, key=lambda x: x.get("distance") or 99):
        if _hostile_near(ents, e["pos"], SAFE_R):
            continue
        log(m.a, f"[开锁] 附近有带锁的 {e['name']}（{round(e.get('distance') or 0)} 码），去开锁")
        goto(m.a, *e["pos"], tol=4, timeout=30)
        _busy(m, CAST_S + 3)
        r = m.a.call("cast", spell=sp["id"], target=e["id"])
        if isinstance(r, dict) and r.get("error"):
            err = str(r.get("error")).lower()
            if any(k in err for k in ("not locked", "no lock", "invalid target", "bad target", "can't be", "cannot be")):
                _learn(e["name"], "no")              # 这种箱子不用 / 不能开锁（服务器 Lock.dbc 我们没有，靠试出来记住）
            _fail(m, e["id"], e["name"], r.get("error"))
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
            _fail(m, e["id"], e["name"], (o or {}).get("error") if isinstance(o, dict) else o)
        return True
    return False

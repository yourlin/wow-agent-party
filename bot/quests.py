"""Quest logic: accept, figure out targets, find the turn-in NPC, turn in."""
import json
import os
import re

import world
from lib import goto, log

GUIDE = os.path.join(os.path.dirname(__file__), "..", "guide", "data", "quests.json")
_guide = None
STOP = {"of", "the", "a", "an", "piece", "pieces", "tough", "small", "large", "chunk", "bundle",
        "sample", "samples", "pouch", "crate", "box"}


def guide():
    """Quest data compiled by the research agent (optional)."""
    global _guide
    if _guide is None and os.path.exists(GUIDE):
        try:
            data = json.load(open(GUIDE))
            data = data.get("quests", data) if isinstance(data, dict) else data
            _guide = {q["id"]: q for q in data if isinstance(q, dict) and "id" in q}
        except (ValueError, KeyError):
            _guide = {}
        try:
            _add_db_sources(_guide)
        except Exception:   # noqa: BLE001 — 攻略补全失败不能影响做任务
            pass
    return _guide or {}


def _add_db_sources(g):
    """P65：quests.json 的 collect 目标只留了掉率最高的 4 种怪（不分区域、不看等级），
    低级来源常被漏掉（Patrolling Westfall 的 Gnoll Paw 没有 Riverpaw Gnoll 11–12 级，
    Westfall Stew 的 Murloc Eye 没有 Murloc Raider 11–12 级）。从 classic.db 的 creature_loot_template
    补上目标区域 1500 码内有刷新点的全部掉落怪，并给每个来源记上等级（min_level/max_level）。"""
    import sqlite3
    db = sqlite3.connect(f"file:{_DB_FILE}?mode=ro", uri=True)
    try:
        for q in g.values():
            for o in q.get("objectives") or []:
                if o.get("type") != "collect" or not o.get("target_id"):
                    continue
                a = o.get("area") or q.get("giver") or {}
                if a.get("x") is None:
                    continue
                rows = db.execute(
                    "SELECT t.Entry, t.Name, t.MinLevel, t.MaxLevel, l.ChanceOrQuestChance FROM creature_loot_template l "
                    "JOIN creature_template t ON t.LootId = l.entry WHERE l.item = ? AND EXISTS ("
                    "SELECT 1 FROM creature c WHERE c.id = t.Entry AND c.map = ? AND ABS(c.position_x - ?) < 1500 "
                    "AND ABS(c.position_y - ?) < 1500)",
                    (o["target_id"], a.get("map", 0), a["x"], a["y"])).fetchall()
                srcs = o.setdefault("sources", [])
                have = {s.get("id"): s for s in srcs if s.get("kind") == "kill_loot"}
                for eid, name, lo, hi, ch in rows:
                    s = have.get(eid)
                    if s is None:
                        s = {"kind": "kill_loot", "id": eid, "name": name, "drop_chance": abs(ch or 0), "db_added": True}
                        srcs.append(s)
                    s["min_level"], s["max_level"] = lo, hi
    finally:
        db.close()


_QL = {}          # agent n → (time, quests)
QL_TTL = 6.0


def quest_log(m, fresh=False):
    """Cached quest log (each call costs ~0.6 s)."""
    import time
    hit = _QL.get(m.a.n)
    if hit and not fresh and time.time() - hit[0] < QL_TTL:
        return hit[1]
    r = m.a.call("quest_log")
    qs = r.get("quests", []) if isinstance(r, dict) else []
    _QL[m.a.n] = (time.time(), qs)
    return qs


def invalidate(m=None):
    if m is None:
        _QL.clear()
    else:
        _QL.pop(m.a.n, None)


_P764_T = {}


def log_every(a, key, secs, msg):   # P764：quests 里没有限频日志，本地一份（避免 import brain 循环）
    import time
    k = (getattr(a, "n", id(a)), key)
    if time.time() - _P764_T.get(k, 0) >= secs:
        _P764_T[k] = time.time()
        log(a, msg)


def ender_name(m, q, givers):
    g = guide().get(q["id"], {})
    if isinstance(g.get("ender"), dict) and g["ender"].get("name"):
        return g["ender"]["name"]
    txt = q.get("objectives", "")
    for pat in (r"[Ss]peak (?:with|to) ([A-Z][\w' ]+?)[\.,]", r"[Rr]eturn to ([A-Z][\w' ]+?)[\.,]",
                r"(?:to|for) ([A-Z][a-z]+ [A-Z][\w']+)(?: in| at| near|\.)",
                r"^([A-Z][\w']+(?: [A-Z][\w']+)+) (?:would like|wants|needs|has asked)"):
        mt = re.search(pat, txt)
        if mt:
            nm0 = mt.group(1).strip()
            # P764：正则懒匹配会把「Tinkmaster Overspark in Ironforge」整串吃进来，去掉尾部地名；
            # 攻略计划里有 DB 真名时优先用它
            try:
                nm1 = re.sub(r"\s+(?:in|at|near|on)\s+[A-Z].*$", "", nm0)
                if nm1 != nm0:
                    nm1 = _plan_ender_name(q["id"]) or nm1
                    log_every(m.a, f"p764_{q['id']}", 600, f"[P764] 交任务 NPC 名去地名后缀：{nm0!r} → {nm1!r}")
                    return nm1
            except Exception as ex:
                log(m.a, f"[P764] 去地名后缀出错：{ex}")
            return nm0
    nm = givers.get(q["id"])
    if nm:
        return nm
    return _plan_ender_name(q["id"])   # P432：quests.json 没收的任务（如 117）用 quest_plans.json 里攻略查到的交付人


_PLANS = {"mtime": 0, "data": {}}


def _plan_ender_name(qid):
    p = os.path.join(os.path.dirname(__file__), "quest_plans.json")
    try:
        mt = os.path.getmtime(p)
        if mt != _PLANS["mtime"]:
            d = json.load(open(p))
            _PLANS["data"] = d.get("plans", d) if isinstance(d, dict) else {}
            _PLANS["mtime"] = mt
        e = (_PLANS["data"].get(str(qid)) or {}).get("ender") or {}
        return e.get("name")
    except (OSError, ValueError, AttributeError):
        return None


def accept_nearby(m, party, radius=45):
    for _ in range(4):
        givers = [e for e in m.look(limit=60)
                  if e.get("quest_status") == "available" and e["distance"] <= radius]
        if not givers:
            return
        g = min(givers, key=lambda e: e["distance"])
        goto(m.a, *g["pos"], tol=3.5)
        r = m.a.call("interact", target=g["id"])
        if not isinstance(r, dict) or r.get("error"):
            return
        offered = [q for q in r.get("quests_available", []) if not skip_quest(q, getattr(m, "level", None))]
        if not offered:
            return
        for q in offered:
            res = m.a.call("accept_quest", target=g["id"], quest=q["id"])
            if not (isinstance(res, dict) and res.get("error")):
                party.givers[q["id"]] = g["name"]
                log(m.a, f"接任务 [{q.get('title')}] ← {g['name']}")
                try:
                    import questplan as QP
                    QP.ensure(m, [{"id": q["id"], "title": q.get("title")}], log)   # 接任务就看攻略
                except Exception as ex:   # noqa: BLE001
                    log(m.a, f"[攻略] 生成计划失败：{repr(ex)[:100]}")
            else:
                log(m.a, f"无法接 [{q.get('title')}]: {res['error']}")
                return


OBJ_FAIL = {}          # object quest enders the API wouldn't take a turn-in at → time


def is_object_ender(qid):
    """Guide says this quest is handed in at a gameobject (the API can't take those, P12)."""
    try:
        return ((guide().get(qid) or {}).get("ender") or {}).get("kind") == "object"
    except Exception:   # noqa: BLE001
        return False

# 主动放弃、以后也不再接的任务 id。
# 6 = Bounty on Garrick Padfoot（北郡 5 级）：2026-11-18 因唯一刷新点总被抢放弃；用户 2026-11-21：不是 bug 卡住的低级任务
#     都再去做，移出名单（还卡住的话 brain._stall_watch 45 分钟没进度会自动跳过并记原因）
SKIP_QUESTS = set()
# 一直完成不了、自动或手动标记跳过的任务（brain._stall_watch 写入，带原因）。热更新时也要保留
try:
    SKIP_QUESTS |= {int(k) for k in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                                "quest_skips.json"), encoding="utf-8"))}
except (OSError, ValueError):
    pass


def skip_quest(q, level=None):
    """Don't accept: on the skip list, or (when the character's level is given) a grey quest."""
    return q.get("id") in SKIP_QUESTS or (level is not None and is_gray(quest_level(q), level))


def gray_level(cl):
    """The highest quest level the game shows grey for a character of level cl (no XP): same rule as the
    client's quest log colours (GetQuestGreenRange / trivial level)."""
    if cl <= 5:
        return 0
    if cl <= 39:
        return cl - 5 - cl // 10
    if cl <= 59:
        return cl - 1 - cl // 5
    return cl - 9


def quest_level(q):
    """A quest's level: the quest log / offer carries it; otherwise the guide's."""
    lv = q.get("level")
    if not lv:
        lv = (guide().get(q.get("id")) or {}).get("level")
    try:
        return int(lv or 0)
    except (TypeError, ValueError):
        return 0


def is_gray(ql, cl):
    return bool(ql) and ql > 0 and bool(cl) and ql <= gray_level(cl)


GRAY_EVERY = 300      # 多久检查一次任务日志里的灰色任务


def abandon_gray(m):
    """用户 2026-11-23「自动放弃灰色任务」：任务日志里已经变灰（对这个角色没经验了）还没完成的任务直接放弃，
    之后也不再接（skip_quest 带等级时排除灰色任务）。已完成的灰色任务留着交（奖励照拿，不用再打怪）。返回放弃的个数。"""
    import time
    if time.time() - getattr(m, "_gray_t", 0) < GRAY_EVERY:
        return 0
    m._gray_t = time.time()
    lv = getattr(m, "level", None) or 0
    n = 0
    for q in quest_log(m, fresh=True):
        if q.get("status") == "complete" or not is_gray(quest_level(q), lv):
            continue
        r = m.a.call("abandon_quest", quest=q["id"])
        if isinstance(r, dict) and r.get("error"):
            log(m.a, f"放弃灰色任务 [{q.get('title')}] 失败：{str(r.get('error'))[:100]}")
            continue
        n += 1
        log(m.a, f"放弃灰色任务 [{q.get('title')}]（{quest_level(q)} 级，{lv} 级角色已经没经验）")
    if n:
        invalidate(m)
    return n


_DONE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "quests_done.json")
_DONE = globals().get("_DONE")


def _done_map():
    global _DONE
    if _DONE is None:
        try:
            _DONE = {k: set(v) for k, v in json.load(open(_DONE_FILE)).items()}
        except Exception:   # noqa: BLE001
            _DONE = {}
    return _DONE


def mark_done(name, qid):
    """P39：记下这个角色已经交掉的任务（写盘），补接任务时不再为他回去接。"""
    d = _done_map()
    if qid in d.setdefault(name, set()):
        return
    d[name].add(qid)
    try:
        import decisions as _DEC
        _DEC.quest_event(name, qid, "turned_in")   # Decider D3 的结果标签
    except Exception:   # noqa: BLE001
        pass
    try:
        json.dump({k: sorted(v) for k, v in d.items()}, open(_DONE_FILE, "w"))
    except Exception:   # noqa: BLE001
        pass


def has_done(name, qid):
    return qid in _done_map().get(name, set())


def _ok(res):
    return not (isinstance(res, dict) and res.get("error"))


def try_turn_in(m, npc_ent):
    if npc_ent.get("kind") == "object":
        return _turn_in_object(m, npc_ent)
    r = m.a.call("interact", target=npc_ent["id"])
    done = 0
    for q in (r.get("quests_completable", []) if isinstance(r, dict) else []):
        kw = {}
        choices = q.get("reward_choices") or []
        if choices:
            m._cur_quest = q["id"]
            kw["reward"] = pick_reward(m, choices)
        res = m.a.call("complete_quest", target=npc_ent["id"], quest=q["id"], **kw)
        log(m.a, f"交任务 [{q.get('title')}] → {npc_ent['name']}:", str(res)[:150])
        if isinstance(res, dict) and any(s in str(res.get("error") or "") for s in ("bag space", "free bag slots")):
            # P509：服务器现在报「need 1 free bag slots for the reward」，原来只认「bag space」，背包满的分支不触发
            import time as _tn
            m._turnin_nospace = _tn.time()                # brain.group_turn_in 看到就先清包
        if isinstance(res, dict) and "not rewardable" in str(res.get("error") or ""):
            # P521：同一人同一任务 not rewardable 记次数 + 当时收集物品的背包数，brain 交任务循环据此≥2 次后不再发令
            try:
                _nr = m.__dict__.setdefault("_notrew", {})
                _snap = tuple(sorted((int(o["item"]), sum(int(i.get("count") or 1) for i in (m.bag_items().get("items") or []) if i.get("id") == int(o["item"]))) for o in (q.get("objectives_progress") or [])
                                     if o.get("type") == "collect" and o.get("item")))
                _c, _s0 = _nr.get(q["id"], (0, None))
                _nr[q["id"]] = ((_c + 1) if _s0 in (None, _snap) else 1, _snap)
                log(m.a, f"[P521] {m.name} 的 [{q.get('title')}] not rewardable 第 {_nr[q['id']][0]} 次")
            except Exception as ex:   # noqa: BLE001
                log(m.a, f"[P521] 记录 not rewardable 出错：{repr(ex)[:100]}")
        if _ok(res):
            mark_done(m.name, q["id"])
            try:
                import questplan as QP
                QP.after_turn_in(m, q["id"], log)   # 伴随任务交掉：主任务的交付物体只出现一会儿，马上去交
            except Exception as ex:   # noqa: BLE001
                log(m.a, f"[攻略] 伴随任务后续交付出错：{repr(ex)[:100]}")
            done += 1       # P509：只数交成功的。原来失败也 +1，group_turn_in 当成交掉了，背包满的分支永远不走
    return done


def pick_reward(m, choices):
    """1) an upgrade for me  2) something I can wear (best score)  3) highest vendor price.
    The guide's per-class pick breaks ties."""
    import items as I
    eq = m.a.call("equipment")
    # 第 22 轮小问题：417 的奖励法师选了 Craftsman's Dagger，结果没学 Daggers 穿不上。
    # 没学会的武器技能对应的武器，选奖励时按「穿不上」算（学了以后再说）
    try:
        import professions as PR
        r = m.a.call("skills")
        have = {s["name"] for s in (r.get("skills") or []) if isinstance(r, dict) and s.get("category") == 6}
    except Exception:   # noqa: BLE001
        PR, have = None, None

    def _unskilled(inf):
        if not have or not PR or inf.get("class") != "weapon":
            return False
        sk = PR.SKILL_NAME.get(inf.get("subclass_id"))
        return bool(sk) and sk not in have
    guide_pick = None
    try:
        gp = (guide().get(getattr(m, "_cur_quest", None)) or {}).get("reward_pick") or {}
        guide_pick = (gp.get(m.cls.capitalize()) or {}).get("item_id")
    except Exception:   # noqa: BLE001
        pass

    def key(c):
        inf = I.info(m.a, c["id"]) or {}
        if inf and _unskilled(inf):
            return (0, 0, 0, 0, 0, 1 if c["id"] == guide_pick else 0, inf.get("sell_price", 0))
        up = I.upgrade_value(m.a, m.cls, m.level, eq, inf) if inf else 0
        usable = I.can_use(m.cls, max(m.level, (inf.get("required_level") or 0)), inf) if inf else False
        # P104：合不合本职业（主甲类型 + 主属性，gear_rules）排在「是不是升级」前面：
        # 12:57 潜行者在 The Killing Fields 选了布甲 Harvester's Robe（耐力），没选皮甲 Harvester's Pants（敏捷）
        fit = 1 if usable and I.suits(m.cls, inf) else 0
        return (fit, 1 if up > 0 else 0, up, 1 if usable else 0, I.score(m.cls, inf) if usable else 0,
                1 if c["id"] == guide_pick else 0, inf.get("sell_price", 0))
    best = max(choices, key=key)
    return best["index"]

def go_turn_in(m, q, party):
    """Walk to the quest's ender and turn in. Returns number turned in (0 = couldn't)."""
    name = ender_name(m, q, party.givers)
    ents = m.look(limit=80)
    here = [e for e in ents if e.get("kind") == "npc" and
            (e.get("quest_status") in ("completable", "complete", "reward") or e["name"] == name)]
    if here:
        e = min(here, key=lambda e: (e["name"] != name, e["distance"]))
        goto(m.a, *e["pos"], tol=3.5)
        n = try_turn_in(m, e)
        if n:
            return n
    if name:
        g = guide().get(q["id"], {}).get("ender") or {}
        pts, _ = world.find(m.map, name, "npcs")
        if not pts and g.get("x") is not None and g.get("map", m.map) == m.map:
            pts = [[g["x"], g["y"], g["z"]]]
        if pts:
            log(m.a, f"去找 {name} 交 [{q['title']}]")
            goto(m.a, *pts[0], tol=4, timeout=240)
            for e in m.look(limit=60):
                if e["name"] == name:
                    goto(m.a, *e["pos"], tol=3.5)
                    return try_turn_in(m, e)
    return 0


def item_words(name):
    return [w for w in re.findall(r"[A-Za-z']+", name) if w.lower() not in STOP and len(w) > 2]


def db_item_sources(item_id):
    """用户 2026-11-25「雷霆啤酒，盗贼还缺一个道具，想办法完成」：Thunderbrew Lager（117）不在攻略里，objective_targets
    拿不到 Hops 的来源，needs 只有 ("collect", "Hops")、没有刷新点，「需求点都走不到」→ P212 停 20 分钟，指令每个 tick 又选回来。
    攻略没有来源时按 classic.db 的掉落表补：掉这个物品的怪（kill_loot，带等级和掉率）和物体（object_loot）。结果缓存。"""
    if item_id in _DB_SRC:
        return _DB_SRC[item_id]
    out = []
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'classic.db')}?mode=ro",
                             uri=True)
        for e, n, lo, hi, ch in db.execute(
                "SELECT t.Entry, t.Name, t.MinLevel, t.MaxLevel, MAX(ABS(l.ChanceOrQuestChance)) FROM creature_loot_template l "
                "JOIN creature_template t ON t.LootId = l.entry OR (t.LootId = 0 AND t.Entry = l.entry) "
                "WHERE l.item = ? GROUP BY t.Entry ORDER BY 5 DESC LIMIT 12", (item_id,)):
            out.append({"kind": "kill_loot", "id": e, "name": n, "min_level": lo, "max_level": hi, "drop_chance": ch})
        for e, n, ch in db.execute(
                "SELECT g.entry, g.name, MAX(ABS(l.ChanceOrQuestChance)) FROM gameobject_loot_template l "
                "JOIN gameobject_template g ON g.data1 = l.entry WHERE l.item = ? AND g.type = 3 GROUP BY g.entry LIMIT 6", (item_id,)):
            out.append({"kind": "object_loot", "id": e, "name": n, "drop_chance": ch})
    except Exception:   # noqa: BLE001
        out = []
    _DB_SRC[item_id] = out
    return out


_DB_SRC = {}


def objective_targets(m, q):
    """Return a list of (kind, name, need_more, area) for unfinished objectives."""
    out = []
    g = guide().get(q["id"], {})
    gobj = g.get("objectives") or []
    for o in q.get("objectives_progress", []):
        if o.get("done"):
            continue
        typ = o.get("type")
        area = None
        for go in gobj:
            if isinstance(go, dict) and go.get("area") and (
                    go.get("target", "").lower() in (o.get("name") or "").lower()
                    or (o.get("name") or "").lower() in go.get("target", "").lower()):
                area = go["area"]
        if typ == "kill":
            out.append(("kill", o["name"], o["need"] - o["have"], area))
        elif typ == "gameobject":
            out.append(("object", o["name"], o["need"] - o["have"], area))
        elif typ == "collect":
            item = o.get("name") or ""
            srcs = []
            for go in gobj:
                if isinstance(go, dict) and go.get("type") == "collect" and (
                        go.get("target_id") == o.get("item") or go.get("target", "").lower() == item.lower()):
                    area = go.get("area") or area
                    srcs = go.get("sources") or []
            if not srcs and o.get("item"):
                srcs = db_item_sources(o["item"])      # 攻略里没有这个任务（Thunderbrew Lager 117）：按掉落表找来源怪
            # P65：等级在小队上限内的来源先打（低级的先，同级按掉率）；超过上限的排到最后（attackable 本来就不选）
            cap = getattr(m, "_mob_cap", 99)
            srcs = sorted(srcs, key=lambda x: ((x.get("max_level") or 0) > cap, x.get("min_level") or 0,
                                               -(x.get("drop_chance") or 0)))
            mobs = [x["name"] for x in srcs if x.get("kind") == "kill_loot"]
            objs = [x["name"] for x in srcs if x.get("kind") == "object_loot"]
            # P75：最低等级超过上限的来源怪（Greater Fleshripper 16、Great Goretusk 16）和稀有/精英怪
            # （Vultros 26 级稀有精英）不放进 needs，否则刷新点落空后会被当后备刷新点去
            rare = getattr(m, "_rare_src", None)
            lv = {x["name"]: x.get("min_level") or 0 for x in srcs}
            okm = [n for n in mobs if lv.get(n, 0) <= cap and not (rare and rare(n))]
            if not okm:              # 只能从稀有怪拿（任务指定的首领掉落）：仍要去打
                okm = [n for n in mobs if lv.get(n, 0) <= cap]
            if mobs and not okm and not objs:
                # P65 第 3 次重开：攻略只列了超上限的来源（Murloc Eye：Old Murk-Eye / Tidehunter / Oracle / Hunter
                # 17–20 级），整个物品被丢出 needs，95 分钟一趟没去。改用 classic.db 掉率 ≥10% 的上限内普通怪
                # （Murloc Raider 11–12 级 29.9%）；DB 里也没有才跳过
                okm = [n for n, lo in _db_loot_src(item) if lo <= cap and not (rare and rare(n))]
                if not okm:
                    continue      # 全部来源都超上限：quest_too_hard 会挡住整个任务，这里不给后备点
            mobs = okm
            for n in mobs:
                out.append(("kill", n, o["need"] - o["have"], area))
            for n in objs:
                out.append(("object", n, o["need"] - o["have"], area))
            if not mobs and not objs:
                if vendor_only(o.get("item")):
                    continue          # bought from a vendor (brain.group_buy_quest_items), nothing to farm
                out.append(("collect", item, o["need"] - o["have"], area))
    return out


_DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "classic.db")
_LOOT_SRC = globals().get("_LOOT_SRC") or {}


def _db_loot_src(item, chance=10.0):
    """P65 第 3 次重开：classic.db 里掉 item（掉率 ≥chance）的普通怪 → [(名字, 最低等级)]，低级的在前。"""
    if item not in _LOOT_SRC:
        rows = []
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_DB_FILE}?mode=ro", uri=True)
            rows = db.execute(
                "SELECT t.Name, MIN(t.MinLevel) FROM creature_loot_template l "
                "JOIN creature_template t ON t.LootId = l.entry JOIN item_template i ON i.entry = l.item "
                "WHERE i.name = ? AND l.ChanceOrQuestChance >= ? AND t.Rank = 0 GROUP BY t.Name",
                (item, chance)).fetchall()
            db.close()
        except Exception:   # noqa: BLE001
            rows = []
        _LOOT_SRC[item] = sorted(((n, lo or 0) for n, lo in rows), key=lambda r: r[1])
    return _LOOT_SRC[item]
_VENDOR_ONLY = {}


def vendor_only(item_id):
    """True when a quest item is sold by some NPC and nothing drops or contains it (e.g. Rhapsody Malt).
    Such items used to be treated as a spawn to farm, and the party walked to a meaningless point."""
    if not item_id:
        return False
    if item_id not in _VENDOR_ONLY:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_DB_FILE}?mode=ro", uri=True)
            sold = db.execute("SELECT 1 FROM npc_vendor WHERE item=? LIMIT 1", (item_id,)).fetchone()
            drop = db.execute("SELECT 1 FROM creature_loot_template WHERE item=? UNION "
                              "SELECT 1 FROM gameobject_loot_template WHERE item=? LIMIT 1",
                              (item_id, item_id)).fetchone()
            _VENDOR_ONLY[item_id] = bool(sold) and not drop
        except Exception:   # noqa: BLE001
            _VENDOR_ONLY[item_id] = False
    return _VENDOR_ONLY[item_id]


def _turn_in_object(m, ent):  # noqa: C901
    """Quest ender is a gameobject (e.g. 'A half-eaten body'): interact only talks to NPCs, so use the
    object and try complete_quest on it directly."""
    import time as _t
    m.a.call("use_object", target=ent["id"])
    done = 0
    errs = []
    for q in quest_log(m):
        if q.get("status") != "complete":
            continue
        res = m.a.call("complete_quest", target=ent["id"], quest=q["id"])
        if isinstance(res, dict) and res.get("error"):
            errs.append(str(res["error"])[:80])
            continue
        log(m.a, f"交任务 [{q.get('title')}] → {ent['name']}（物体）:", str(res)[:150])
        mark_done(m.name, q["id"])
        done += 1
    if not done and errs:                 # only members who actually had a quest to hand in count
        OBJ_FAIL[ent["name"]] = _t.time()
        log(m.a, f"{ent['name']} 是物体，接口交不了任务：{errs[:1]}")
    return done


# P559：交任务目标「走不到」的封印和人次计数，全队共用，写盘（热更新 / 重启都保留）。
# 原来 guide_turnin 不读 brain 的「2 小时不去」，Old Jug 被每个人各试 2 次。
SEAL_FILE = os.path.join(os.path.dirname(__file__), "turnin_seal.json")
SEAL_S = 7200
SEAL_N = 2             # 同一任务 2 人次没走到就封印


def _seal_load():
    try:
        with open(SEAL_FILE) as f:
            return json.load(f)
    except Exception:   # noqa: BLE001
        return {}


def turnin_sealed(qid):
    """P559：这个任务的交任务点是否在封印期内（返回到期时间，没封返回 0）。所有入口都读它。"""
    import time as _t
    try:
        until = (_seal_load().get(str(qid)) or {}).get("until", 0)
        return until if until > _t.time() else 0
    except Exception:   # noqa: BLE001
        return 0


def turnin_seal_note(qid, who, title=""):
    """P559：记一人次「没走到」；2 小时内满 SEAL_N 人次就封印 2 小时。返回是否已封。"""
    import time as _t
    try:
        now = _t.time()
        d = _seal_load()
        e = d.get(str(qid)) or {}
        fails = [f for f in e.get("fails", []) if f[1] > now - SEAL_S] + [[who, now]]
        e = {"fails": fails, "until": e.get("until", 0)}
        if len(fails) >= SEAL_N and e["until"] <= now:
            e["until"] = now + SEAL_S
            log_msg = f"[P559] [{title}] 交任务点 {len(fails)} 人次没走到，全队所有入口 2 小时内不再去"
            print(log_msg, flush=True)
        d[str(qid)] = e
        tmp = SEAL_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump(d, f)
        os.replace(tmp, SEAL_FILE)
        return e["until"] > now
    except Exception as ex:   # noqa: BLE001
        print(f"[P559] 写封印出错：{repr(ex)[:80]}", flush=True)
        return False


def guide_turnin(m, q):
    """Turn-in failed: read the guide for this quest and try what it says.
    Returns (done, notes). Steps: guide ender (kind/name/exact spot) → walk onto that spot →
    find it by name or by guide entity type → NPC: interact+complete; object: use_object+complete.
    Also logs the guide/server text so the supervisor agent can see why it failed."""
    until = turnin_sealed(q["id"])
    if until:
        log(m.a, f"[P559] [{q.get('title')}] 交任务点已封印（还剩 {round((until - __import__('time').time()) / 60)} 分钟），不再走攻略重试")
        return 0, []
    g = guide().get(q["id"]) or {}
    en = g.get("ender") or {}
    notes = []
    if en:
        notes.append(f"交付 {en.get('kind')} {en.get('name')} @({en.get('x')},{en.get('y')},{en.get('z')}) 来源 {en.get('source')}")
    for o in g.get("objectives") or []:
        notes.append(f"目标 {o.get('type')} {o.get('target')}×{o.get('count')}")
    try:
        d = m.a.call("quest_detail", quest=q["id"])
        if isinstance(d, dict) and not d.get("error"):
            txt = d.get("request_text") or d.get("offer_text") or d.get("details") or ""
            if txt:
                notes.append("任务文本：" + str(txt)[:140].replace("\n", " "))
    except Exception:   # noqa: BLE001
        pass
    log(m.a, f"[攻略] [{q.get('title')}] 交不了，查攻略：" + "；".join(notes)[:400])
    if en.get("x") is None or en.get("map", m.map) != m.map:
        return 0, notes
    goto(m.a, en["x"], en["y"], en.get("z") or m.pos[2], tol=2.5, timeout=120)
    ents = m.look(limit=80)
    want = (en.get("name") or "").lower()
    cand = [e for e in ents if e["name"].lower() == want] or \
           [e for e in ents if want and want in e["name"].lower()]
    if not cand and en.get("kind") == "object":
        cand = [e for e in ents if e.get("kind") == "object" and e.get("distance", 99) < 8]
    if not cand:
        import math as _m
        gap = _m.dist(m.pos[:2], (en["x"], en["y"])) if m.pos else 0
        if gap > 30:
            # P43：离攻略坐标还远就是"没走到"，不是"NPC 不在"
            log(m.a, f"[攻略] 没走到攻略坐标（还差 {round(gap)} 码，停在 {[round(v) for v in m.pos]}），"
                     f"{en.get('name')} 按走不到处理")
            notes.append(f"没走到攻略坐标，还差 {round(gap)} 码")
            _turnin_issue(m, q, en, False, notes)
            if turnin_seal_note(q["id"], m.name, q.get("title")):   # P559：全队人次计数，满 2 封印
                log(m.a, f"[P559] [{q.get('title')}] 已封印 2 小时（全队 {SEAL_N} 人次没走到）")
        else:
            log(m.a, f"[攻略] 走到攻略坐标也没看到 {en.get('name')}（可能刷新/移动了）")
        return 0, notes
    e = min(cand, key=lambda x: x.get("distance", 99))
    if e.get("distance", 99) > 3:
        goto(m.a, *e["pos"], tol=2.5, timeout=60)
    n = _turn_in_object(m, e) if e.get("kind") == "object" else try_turn_in(m, e)
    if not n and e.get("kind") != "object":
        # some enders take the hand-in without listing it: try complete_quest directly
        r = m.a.call("complete_quest", target=e["id"], quest=q["id"])
        if not (isinstance(r, dict) and r.get("error")):
            log(m.a, f"交任务 [{q.get('title')}] → {e['name']}（直接交）:", str(r)[:150])
            n = 1
        else:
            notes.append("complete_quest: " + str(r.get("error"))[:80])
    _turnin_issue(m, q, en, bool(n), notes)
    return n, notes


def _turnin_issue(m, q, en, ok, notes):
    import time as _t
    try:
        rec = {"time": _t.strftime("%Y-%m-%d %H:%M:%S"), "who": m.name, "quest": q["id"],
               "title": q.get("title"), "ender": en, "ok": ok, "notes": notes}
        with open(os.path.join(os.path.dirname(__file__), "turnin_issues.jsonl"), "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


# ---------------- 物品触发的任务（Westfall Deed、Gold Pickup Schedule …） ----------------
_START_ITEMS = None
_ITEM_TRY = globals().get("_ITEM_TRY", {})   # (角色, 物品) -> 下次再试的时间；热更新保留
ITEM_RETRY_S = 1800     # 服务器目前不支持（use_item 回 "no 'use' effect"），半小时试一次，支持了就自动生效


def start_items():
    """item entry -> (quest id, required level)，来自本地 data/classic.db 的 item_template.startquest。"""
    global _START_ITEMS
    if _START_ITEMS is None:
        _START_ITEMS = {}
        try:
            import sqlite3
            db = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "classic.db")
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            _START_ITEMS = {r[0]: (r[1], r[2] or 0) for r in con.execute(
                "SELECT entry, startquest, RequiredLevel FROM item_template WHERE startquest > 0")}
            con.close()
        except Exception:   # noqa: BLE001
            pass
    return _START_ITEMS


def start_item_quests(m, inv_items):
    """包里有「该物品将触发一个任务」的物品：等级够、任务没接过也没交过，就右键使用它接任务。"""
    import time
    S = start_items()
    if not S:
        return
    in_log = {q.get("id") for q in quest_log(m)}
    for it in inv_items or []:
        hit = S.get(it.get("id"))
        if not hit:
            continue
        qid, req = hit
        key = (m.name, it["id"])
        if m.level < req or qid in in_log or has_done(m.name, qid) or time.time() < _ITEM_TRY.get(key, 0):
            continue
        _ITEM_TRY[key] = time.time() + ITEM_RETRY_S
        r = m.a.call("use_item", item=it["id"])
        invalidate(m)
        if _ok(r) and any(q.get("id") == qid for q in quest_log(m, fresh=True)):
            log(m.a, f"用 [{it.get('name')}] 接到任务 {qid}")
            continue
        err = r.get("error") if isinstance(r, dict) else r
        if isinstance(err, dict):
            err = err.get("error")
        if "no 'use' effect" in str(err):
            # 第 12 轮小问题：服务器明确说这件物品没有 use 效果（Westfall Deed 75 分钟里试了 8 次），6 小时才再试一次
            _ITEM_TRY[key] = time.time() + 6 * 3600
        wait_m = round((_ITEM_TRY[key] - time.time()) / 60)
        log(m.a, f"[{it.get('name')}] 应该能触发任务 {qid}，但服务器没给：{str(err)[:80]}（{wait_m} 分钟后再试）")

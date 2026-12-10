"""副本 tab。用户 2026-12-10「小队观察的副本界面，应该和艾泽拉斯观察室的一样」：主体是门户（艾泽拉斯观察室）
副本进度页的同一张表，数据也直接用门户的 api/dungeons（服务器记的每人每个首领的击杀、当前存档、全服首杀、首领头像、
中文名）和 api/dungeons/loot（掉落和每次击杀的概率）。看板自己有、门户没有的内容挂在每个副本下面的「详情」里：

  guide/data/dungeons.json   副本资料：等级段、首领顺序、副本任务（Atlas 1.12 + classic.db）
  dashboard/state.json       data：每人等级、平均装等、任务日志、实时位置
  bot/quests_done.json       每人交过的任务
  bot/orders.json            正在打的副本步骤：killed（打过的首领）
  bot/deaths.jsonl           在副本地图（map）里的死亡，按最近的首领归类
  bot/dungeon.py BOSS_GUIDE  每个首领的打法要点
  门户 api/warroom + maps/dungeons/index.json  副本平面图（多层副本每层一张）和首领在图上的位置
"""
import copy
import hashlib
import json
import math
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "dashboard", "assets")
PORTAL = "https://wow.agentnumber47.com/leaderboard/"
PORTAL_MAPS = PORTAL + "maps/"
PORTAL_ICONS = PORTAL + "icons/"
CLS = {1: "warrior", 2: "paladin", 3: "hunter", 4: "rogue", 5: "priest", 7: "shaman", 8: "mage", 9: "warlock", 11: "druid"}


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


_GUIDE = {"mt": None, "v": {}}


def _norm(s):
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def boss_guide():
    """bot/dungeon.py 的 BOSS_GUIDE（打首领前按它喊打法、清周围小怪）：{规范化首领名: {notes, adds, clear_r}}。按修改时间缓存。"""
    import ast
    import re
    p = os.path.join(ROOT, "bot", "dungeon.py")
    try:
        mt = os.path.getmtime(p)
        if mt != _GUIDE["mt"]:
            src = open(p, encoding="utf-8").read()
            m = re.search(r"^BOSS_GUIDE = (\{.*?^\})", src, re.S | re.M)
            g = ast.literal_eval(m.group(1)) if m else {}
            _GUIDE.update(mt=mt, v={_norm(k): v for k, v in g.items()})
    except (OSError, ValueError, SyntaxError):
        pass
    return _GUIDE["v"]


def _by_name(table, name):
    """{规范化名: v} 里找首领：门户的名字和 Atlas / BOSS_GUIDE 的不完全一样（「Sneed」↔「Sneed's Shredder」）。"""
    k = _norm(name)
    if not k:
        return None
    if k in table:
        return table[k]
    return next((v for gk, v in table.items() if gk and (gk.startswith(k) or k.startswith(gk))), None)


def _floor_of(floors, x, y, z):
    """门户 warroom.floor_for 的同一规则：有坐标框的层看框（和高度带），都不中取第一层。"""
    for f in floors:
        bb = f.get("bbox")
        if bb and not (bb[0] <= x <= bb[1] and bb[2] <= y <= bb[3]):
            continue
        zz = f.get("z")
        if zz and z is not None and not (zz[0] <= z <= zz[1]):
            continue
        if bb or zz:
            return f["id"]
    return floors[0]["id"] if floors else None


# ---------------- 掉落：门户 api/dungeons/loot → assets/dungeon_loot.json（页面点开首领时才取） ----------------
# 门户的整张掉落表约 800 KB，不放进每 20 秒生成一次的 index.html：写成一个静态文件，文件名里的版本号随内容变，
# 浏览器和 CloudFront 按 assets/ 的规则缓存一天，内容变了版本号就变
LOOT_FILE = os.path.join(ASSETS, "dungeon_loot.json")
LOOT_EVERY = 600
_LF = {"key": None, "t": 0.0, "ver": None}


def _row(it):
    """门户的物品视图（core.party item view）→ view.tooltip 认的 item_template 行。"""
    r = {"name": it.get("name"), "Quality": it.get("quality", 1), "class": it.get("class", 0),
         "subclass": it.get("subclass", 0), "InventoryType": it.get("inv_type", 0), "ItemLevel": it.get("ilvl", 0),
         "RequiredLevel": it.get("req_level", 0), "bonding": it.get("bonding"), "armor": it.get("armor"),
         "block": it.get("block"), "ContainerSlots": it.get("slots")}
    if it.get("durability"):
        r["MaxDurability"] = it["durability"][1]
    for i, (st, v) in enumerate(it.get("stats") or [], 1):
        r[f"stat_type{i}"], r[f"stat_value{i}"] = st, v
    dmg = it.get("dmg") or []
    if len(dmg) >= 3:
        r["dmg_min1"], r["dmg_max1"], r["delay"] = dmg[0], dmg[1], dmg[2]
        r["dmg_type1"] = dmg[3] if len(dmg) > 3 else 0
    for k, v in (it.get("resist") or {}).items():
        r[f"{k}_res"] = v
    return r


def loot_tips(lt, icons):
    """{creature entry: [{id, q, p}]} 和 {物品 id: 悬停数据（和装备栏同一种，view.tooltip）}。
    本地 item_db.json 里有的物品用本地的（有装备特效），其余按门户的物品视图生成；图标用本地的，没有就用门户的公开图标。"""
    import view
    idb = _load(os.path.join(ASSETS, "item_db.json"), {})
    imap = _load(os.path.join(ASSETS, "icon_map.json"), {})
    bosses, items = {}, {}
    for entry, L in (lt or {}).items():
        bosses[entry] = [{"id": x["id"], "q": x.get("q", 1), "p": x.get("p")} for x in L]
        for x in L:
            k = str(x["id"])
            if k in items:
                continue
            it = x.get("item") or {}
            fb = {"n": x.get("name"), "q": x.get("q", 1)}
            if k in idb:
                t = view.tooltip(k, idb[k], fb)
            else:
                t = view.tooltip(k, _row(it), fb)
                t["sell"] = None                    # 门户的物品视图没有售价
            if x.get("name_zh"):
                t["nz"] = x["name_zh"]
            if imap.get(k):
                t["ic"] = imap[k]
            else:
                d = (icons or {}).get("d", {}).get(str(it.get("display")))
                if d is not None:
                    t["icu"] = PORTAL_ICONS + icons["n"][d] + ".webp"
            items[k] = t
    return bosses, items


def loot_file(loot_v):
    """生成 / 更新 assets/dungeon_loot.json，返回它的版本号（内容的 sha256 前 12 位）；取不到门户的掉落表时返回上一次的。"""
    import leaderboard
    now = time.time()
    if _LF["ver"] and _LF["key"] == loot_v and now - _LF["t"] < LOOT_EVERY:
        return _LF["ver"]
    lt, _ = leaderboard.get_api(f"api/dungeons/loot?v={loot_v}", 86400)
    icons, _ = leaderboard.get_public("icons/index.json", 86400)
    if not lt:
        return _LF["ver"]
    bosses, items = loot_tips(lt, icons)
    blob = json.dumps({"bosses": bosses, "items": items}, ensure_ascii=False, separators=(",", ":")).encode()
    ver = hashlib.sha256(blob).hexdigest()[:12]
    try:
        old = open(LOOT_FILE, "rb").read()
    except OSError:
        old = None
    if old != blob:
        tmp = LOOT_FILE + ".tmp"
        with open(tmp, "wb") as f:
            f.write(blob)
        os.replace(tmp, LOOT_FILE)
    _LF.update(key=loot_v, t=now, ver=ver)
    return ver


# ---------------- 门户的副本进度 + 看板的地图 / 实时位置 / 打法 / 死亡 ----------------
def portal_wall(agents, guide_maps, deaths_by):
    """门户 api/dungeons 原样（zones → dungeons → bosses，按区域分组、按等级排序），每个副本再加上：
    floors（平面图，多层副本每层一张）、here（bot 的实时位置）、guide（guide/data/dungeons.json 的副本 id），
    每个首领加上 x / y / area（图上的位置）、notes / adds（BOSS_GUIDE 打法）、deaths（在这个首领附近死了几次）。
    返回 (wall 或 None, 错误)。"""
    import leaderboard
    pd, e1 = leaderboard.get_api("api/dungeons", 300)
    pw, e2 = leaderboard.get_api("api/warroom", 300)
    plans, e3 = leaderboard.get_public("maps/dungeons/index.json", 86400)
    # 一次取失败时 get_api 仍返回上一次的数据：有数据就照常显示、不报错，只有完全没有数据才把错误交给页面
    err = (e1 if not pd else None) or (e2 if not pw else None) or (e3 if not plans else None)
    if not pd:
        return None, err
    wall = copy.deepcopy(pd)                     # get_api 的缓存对象不能改
    for c in wall.get("characters") or []:
        c["cls"] = CLS.get(c.get("class"), "?")
    spots = {d["map"]: d for d in (pw or {}).get("dungeons") or []}
    floors_of = {}
    for a in (plans or {}).get("areas") or []:
        floors_of.setdefault(a["map"], []).append({"id": a["id"], "floor": a.get("floor", 0), "name": a.get("name"),
                                                   "zh": a.get("name_zh"), "url": PORTAL_MAPS + "dungeons/" + a["file"],
                                                   "left": a["left"], "right": a["right"], "top": a["top"],
                                                   "bottom": a["bottom"], "bbox": a.get("bbox"), "z": a.get("z")})
    live = []
    for a in agents.values() if isinstance(agents, dict) else []:
        st = a.get("status") or {}
        p = st.get("pos") or {}
        if st.get("map") is not None and p.get("x") is not None:
            live.append({"name": a.get("name"), "cls": a.get("class"), "map": st.get("map"),
                         "x": p["x"], "y": p["y"], "z": p.get("z"), "dead": (st.get("life") or {}).get("state") not in (None, "alive")})
    bg = boss_guide()
    for z in wall.get("zones") or []:
        for g in z.get("dungeons") or []:
            m = g["map"]
            sp = {b.get("bit"): b for b in (spots.get(m) or {}).get("bosses") or []}
            fl = sorted(floors_of.get(m, []), key=lambda f: f["floor"])
            dth = {_norm(k): v for k, v in (deaths_by.get(m) or {}).items()}
            for b in g.get("bosses") or []:
                s = sp.get(b.get("bit")) or {}
                gd = _by_name(bg, b.get("name")) or {}
                b.update(x=s.get("x"), y=s.get("y"), area=s.get("area"), notes=gd.get("notes"), adds=gd.get("adds") or [],
                         deaths=_by_name(dth, b.get("name")) or 0)
            g["floors"] = fl
            g["here"] = [dict(p, area=_floor_of(fl, p["x"], p["y"], p["z"])) for p in live if p["map"] == m]
            g["guide"] = guide_maps.get(m)
    return wall, err


def collect(data):
    dg = {k: v for k, v in _load(os.path.join(ROOT, "guide", "data", "dungeons.json"), {}).items() if not k.startswith("_")}
    agents = (data or {}).get("agents") or _load(os.path.join(ROOT, "dashboard", "state.json"), {}).get("agents") or {}
    done = _load(os.path.join(ROOT, "bot", "quests_done.json"), {})
    orders = (_load(os.path.join(ROOT, "bot", "orders.json"), {}) or {}).get("steps") or []
    deaths = []
    try:
        for ln in open(os.path.join(ROOT, "bot", "deaths.jsonl"), encoding="utf-8").readlines()[-2000:]:
            try:
                deaths.append(json.loads(ln))
            except ValueError:
                pass
    except OSError:
        pass
    out = []
    for did, d in dg.items():
        chars = []
        for a in agents.values() if isinstance(agents, dict) else []:
            st = a.get("status") or {}
            lv = st.get("level_num") or st.get("level") or 0
            try:
                lv = int(str(lv).split()[-1]) if not isinstance(lv, int) else lv
            except ValueError:
                lv = 0
            log = {q.get("id"): q.get("status") for q in a.get("quests") or []}
            mine = set(done.get(a.get("name"), []))
            qs = {}
            for q in d.get("quests") or []:
                if q["id"] in mine:
                    s = "done"
                elif q["id"] in log:
                    s = "complete" if log[q["id"]] == "complete" else "have"
                elif q.get("prev") and q["prev"] not in mine:
                    s = "prev"
                elif lv and q.get("level") and lv < q["level"] - 5 + 1:   # 2026-11-30：ShadowfangKeep 的任务条目一度没写 level
                    s = "low"
                else:
                    s = "todo"
                qs[str(q["id"])] = s
            chars.append({"name": a.get("name"), "cls": a.get("class"), "lvl": lv, "ilvl": a.get("avg_ilvl"), "q": qs})
        lo, hi = d["level_range"]
        lv = [c["lvl"] for c in chars if c["lvl"]]
        st = next((s for s in orders if s.get("do") == "dungeon" and s.get("id") == did), None)
        bosses = [b.get("name") or b.get("object") for b in d["bosses"]]
        dd = [x for x in deaths if x.get("map") == d["map"]]
        by_boss = {}
        for x in dd:
            p = x.get("pos")
            if not p:
                continue
            b = min(d["bosses"], key=lambda b: math.dist((b["x"], b["y"]), p[:2]))
            k = b.get("name") or b.get("object")
            by_boss[k] = by_boss.get(k, 0) + 1
        out.append({"id": did, "name": d["name"], "zh": d.get("zh"), "range": [lo, hi], "min": d.get("min_level"),
                    "players": d.get("players"), "zone": d["entrance"].get("zone"),
                    "party_lo": min(lv) if lv else None, "party_avg": round(sum(lv) / len(lv), 1) if lv else None,
                    "in_range": sum(1 for x in lv if lo <= x <= hi), "n": len(lv),
                    "quests": d.get("quests") or [], "chars": chars, "bosses": bosses,
                    "killed": (st or {}).get("killed") or [], "active": bool(st and not st.get("done")),
                    "deaths": len(dd), "deaths_by": by_boss, "map": d["map"]})
    try:
        wall, err = portal_wall(agents, {g["map"]: g["id"] for g in out}, {g["map"]: g["deaths_by"] for g in out})
    except Exception as e:   # noqa: BLE001 — 门户取不到时副本页只显示错误
        wall, err = None, f"{type(e).__name__}: {str(e)[:120]}"
    loot_v = None
    if wall:
        try:
            loot_v = loot_file(wall.get("loot_v") or "0")
        except Exception as e:   # noqa: BLE001 — 掉落只是悬停提示，出错不影响副本页
            err = err or f"loot: {type(e).__name__}: {str(e)[:120]}"
    return {"dungeons": out, "wall": wall, "loot": loot_v, "portal_err": err,
            "generated": time.strftime("%Y-%m-%d %H:%M:%S")}

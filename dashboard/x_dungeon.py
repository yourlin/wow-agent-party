"""副本 tab（用户 2026-11-24「Atlas：规划副本」+「副本准备度页」）。只读：

  guide/data/dungeons.json   副本资料：等级段、首领顺序、副本任务（Atlas 1.12 + classic.db）
  dashboard/state.json       data：每人等级、平均装等、任务日志
  bot/quests_done.json       每人交过的任务
  bot/orders.json            正在打的副本步骤：killed（打过的首领）
  bot/deaths.jsonl           在副本地图（map）里的死亡，按最近的首领归类
每个副本给出：队伍等级 vs 推荐等级段、每人副本任务（已接 / 已完成 / 已交 / 缺前置）、平均装等、进度和死亡。
"""
import json
import math
import os
import sqlite3
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


DB = os.path.join(ROOT, "data", "classic.db")
_LOOT = {}
LOOT_TOP = 14            # 每个首领最多列这么多件（先按品质、再按概率排）
LOOT_MIN_P = 1.0         # 每次击杀掉落概率低于这个 % 的不列


def _rows(db, table, entry):
    return db.execute(f"SELECT item, ChanceOrQuestChance, groupid, mincountOrRef, maxcount FROM {table} WHERE entry=?",
                      (entry,)).fetchall()


def _expand(db, table, entry, mult, out, depth=0):
    """cmangos 掉落表 → {物品: 概率%}。ChanceOrQuestChance<0 是任务物品（取绝对值）；同一 groupid 里概率为 0 的条目
    平分「100 − 本组显式概率之和」；mincountOrRef<0 是引用 reference_loot_template，概率乘上引用的概率、次数乘 maxcount。"""
    if depth > 3:
        return
    rows = _rows(db, table, entry)
    groups = {}
    for item, ch, g, mc, mx in rows:
        if g:
            groups.setdefault(g, []).append((item, ch, mc, mx))
    for item, ch, g, mc, mx in rows:
        p = abs(ch or 0)
        if g and not ch:
            grp = groups[g]
            left = max(0.0, 100 - sum(abs(c or 0) for _, c, _, _ in grp if c))
            p = left / max(1, sum(1 for _, c, _, _ in grp if not c))
        if mc is not None and mc < 0:
            _expand(db, "reference_loot_template", -mc, mult * (p or 100) / 100 * max(1, mx or 1), out, depth + 1)
            continue
        if p <= 0:
            continue
        out[item] = out.get(item, 0) + mult * p


def boss_loot(entry):
    """首领的掉落：[{id, name, q, p}]（p = 每次击杀掉落的概率 %）。按品质高→低、概率高→低，最多 LOOT_TOP 件；灰色物品不列。"""
    if not entry or entry in _LOOT:
        return _LOOT.get(entry) or []
    out = []
    try:
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=2)
        try:
            lid = (db.execute("SELECT LootId FROM creature_template WHERE Entry=?", (entry,)).fetchone() or [0])[0] or entry
            probs = {}
            _expand(db, "creature_loot_template", lid, 1.0, probs)
            if probs:
                q = ",".join(str(int(i)) for i in probs)
                info = {r[0]: (r[1], r[2]) for r in db.execute(f"SELECT entry, name, Quality FROM item_template WHERE entry IN ({q})")}
                for i, p in probs.items():
                    nm, ql = info.get(i, (f"#{i}", 1))
                    if ql == 0 or p < LOOT_MIN_P:          # 灰色、世界掉落（引用表里 <1% 的蓝装绿装）不列
                        continue
                    out.append({"id": i, "name": nm, "q": ql, "p": round(min(100.0, p), 1)})
                    _LOOT_NAMES[i], _LOOT_Q[i] = nm, ql
                out.sort(key=lambda x: (-x["q"], -x["p"]))
                out = out[:LOOT_TOP]
        finally:
            db.close()
    except Exception:   # noqa: BLE001 — 掉落表只是提示，查不到不影响副本页
        out = []
    _LOOT[entry] = out
    return out


ASSETS = os.path.join(ROOT, "dashboard", "assets")
_ICON_BG = {"asked": set()}


def loot_items(ids):
    """掉落物的悬停数据（和装备栏同一种：名称 / 品质 / 图标 / 属性行，view.tooltip），给前端并进 D.items。
    item_db.json / icon_map.json 里还没有的物品，后台跑一次 icons.py（本地 MPQ）补上，下一轮刷新就有。"""
    import view
    idb = _load(os.path.join(ASSETS, "item_db.json"), {})
    imap = _load(os.path.join(ASSETS, "icon_map.json"), {})
    out, missing = {}, []
    for i in sorted(ids):
        k = str(i)
        if k not in idb and i not in _ICON_BG["asked"]:
            missing.append(i)
        t = view.tooltip(k, idb.get(k), {"n": _LOOT_NAMES.get(i), "q": _LOOT_Q.get(i, 1)})
        t["ic"] = imap.get(k)
        out[k] = t
    py = os.path.join(ROOT, "dashboard", ".venv", "bin", "python")
    if missing and os.path.exists(py):
        _ICON_BG["asked"].update(missing)
        import subprocess
        subprocess.Popen([py, "-I", os.path.join(ROOT, "dashboard", "icons.py"), *map(str, missing[:200])],
                         cwd=os.path.join(ROOT, "dashboard"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out


_LOOT_NAMES, _LOOT_Q = {}, {}


PORTAL_MAPS = "https://wow.agentnumber47.com/leaderboard/maps/"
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


def _guide_for(name):
    g = boss_guide()
    k = _norm(name)
    if k in g:
        return g[k]
    # 门户的名字和 Atlas 的不完全一样：「Sneed」↔「Sneed's Shredder」
    return next((v for gk, v in g.items() if gk.startswith(k) or k.startswith(gk)), None)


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


def portal_dungeons(agents, want=()):
    """用户 2026-12-08「小队观察里还没有副本地图和副本攻略情况」：艾泽拉斯观察室（门户）的同一份数据。
    api/dungeons：服务器记的每人每个首领的击杀（首次、次数、最近几次、当前存档），服务器首杀；
    api/warroom：副本平面图上每个首领的位置和所在层；maps/dungeons/index.json：平面图的层和坐标范围（图在门户公开地址）。
    再叠上 bot 的实时位置（status.map / pos）和 BOSS_GUIDE 的打法要点。返回 {地图 id: {...}}，取不到时 {}，带 _err。"""
    import leaderboard
    pd, e1 = leaderboard.get_api("api/dungeons", 300)
    pw, e2 = leaderboard.get_api("api/warroom", 300)
    plans, e3 = leaderboard.get_public("maps/dungeons/index.json", 86400)
    # 一次取失败时 get_api 仍返回上一次的数据：有数据就照常显示、不报错，只有完全没有数据才把错误交给页面
    out = {"_err": (e1 if not pd else None) or (e2 if not pw else None) or (e3 if not plans else None)}
    if not pd:
        return out
    names = {str(c.get("guid")): c.get("name") for c in (pd.get("characters") or []) + ((pw or {}).get("characters") or [])}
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
    for z in pd.get("zones") or []:
        for g in z.get("dungeons") or []:
            m = g["map"]
            sp = {b.get("bit"): b for b in (spots.get(m) or {}).get("bosses") or []}
            fl = sorted(floors_of.get(m, []), key=lambda f: f["floor"])
            bosses = []
            for b in g.get("bosses") or []:
                by = b.get("by") or {}
                who = {names.get(k, k): v for k, v in by.items() if v}
                firsts = [v.get("first") for v in who.values() if v.get("first")]
                lasts = [max(v.get("recent") or [0]) for v in who.values()]
                s = sp.get(b.get("bit")) or {}
                gd = _guide_for(b.get("name"))
                bosses.append({"name": b.get("name"), "zh": b.get("name_zh"), "tracked": b.get("tracked"),
                               "portrait": (PORTAL_MAPS.replace("maps/", "icons/") + b["portrait"] + ".webp") if b.get("portrait") else None,
                               "who": sorted(who), "now": any(v.get("now") for v in who.values()),
                               "first": min(firsts) if firsts else None, "last": max(lasts) if lasts and max(lasts) else None,
                               "runs": max([v.get("runs") or 0 for v in who.values()] or [0]),
                               "server_first": b.get("first_kill"),
                               "x": s.get("x"), "y": s.get("y"), "area": s.get("area"),
                               "notes": (gd or {}).get("notes"), "adds": (gd or {}).get("adds") or []})
            here = [dict(p, area=_floor_of(fl, p["x"], p["y"], p["z"])) for p in live if p["map"] == m]
            # 进去过的副本都列；guide/data/dungeons.json 里正在规划的副本（want）没打过也给地图和打法，方便事先看
            if m not in want and not (g.get("killed") or g.get("saved") or here or any(b["who"] for b in bosses)):
                continue
            out[m] = {"map": m, "name": g.get("name"), "zh": g.get("name_zh"), "level": g.get("level"),
                      "killed": sum(1 for b in bosses if b["who"]), "total": len(bosses), "now": sum(1 for b in bosses if b["now"]),
                      "saved": [dict(s, name=names.get(str(s.get("guid")), s.get("guid"))) for s in g.get("saved") or []],
                      "floors": fl, "bosses": bosses, "here": here}
    return out


def collect(data):
    dg = {k: v for k, v in _load(os.path.join(ROOT, "guide", "data", "dungeons.json"), {}).items() if not k.startswith("_")}
    if not dg:
        return {"error": "guide/data/dungeons.json 不存在"}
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
        killed = (st or {}).get("killed") or []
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
                    "optional": [b.get("name") for b in d["bosses"] if b.get("optional")],
                    # 用户 2026-11-24：鼠标停在首领名字上显示掉落物和概率
                    "loot": {(b.get("name") or b.get("object")): boss_loot(b.get("entry")) for b in d["bosses"] if b.get("entry")},
                    # 用户 2026-11-24：首领显示头像（冒险指南的首领头像，scripts/build_boss_portraits.py 生成）
                    "portrait": {(b.get("name") or b.get("object")): f"assets/icons/boss/{b['entry']}.png" for b in d["bosses"]
                                 if b.get("entry") and os.path.exists(os.path.join(ROOT, "dashboard", "assets", "icons", "boss", f"{b['entry']}.png"))},
                    "killed": killed, "active": bool(st and not st.get("done")), "deaths": len(dd), "deaths_by": by_boss,
                    "map": d["map"]})
    ids = {i["id"] for g in out for L in (g.get("loot") or {}).values() for i in L}
    try:
        items = loot_items(ids)
    except Exception:   # noqa: BLE001 — 悬停数据出错不影响副本页
        items = {}
    try:
        pm = portal_dungeons(agents, {g["map"] for g in out})
    except Exception as e:   # noqa: BLE001 — 门户取不到不影响副本页
        pm = {"_err": f"{type(e).__name__}: {str(e)[:120]}"}
    for g in out:
        g["pm"] = pm.get(g["map"])
    have = {g["map"] for g in out}
    extra = [v for k, v in pm.items() if k != "_err" and k not in have]
    return {"dungeons": out, "extra": sorted(extra, key=lambda v: (v.get("level") or [0])[0]), "portal_err": pm.get("_err"),
            "items": items, "generated": time.strftime("%Y-%m-%d %H:%M:%S")}

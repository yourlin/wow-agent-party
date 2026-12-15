"""Tabbed one-screen view for the observer dashboard (no scrollbars, no server).

render(data, ts, interval) -> full HTML string. Data is embedded as JSON and drawn by JS,
so the page is self-contained and works from file:// (icons are relative PNG paths under
assets/icons/). Everything besides `data` comes from LOCAL files only:
  bot/run.log, bot/party_A.json / party_B.json, guide/data/routes.json,
  assets/icon_map.json + assets/item_db.json (built by icons.py), item_cache.json,
  and `pgrep` for the bot process.
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta

import agentview
import charsheet
import deciderview
import itemextras
import leaderboard
import metrics

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOG = os.path.join(ROOT, "bot", "run.log")
PARTY_FILE = {"A": os.path.join(ROOT, "bot", "party_A.json"), "B": os.path.join(ROOT, "bot", "party_B.json")}
ROUTES = os.path.join(ROOT, "guide", "data", "routes.json")
ICON_MAP = os.path.join(HERE, "assets", "icon_map.json")
ITEM_DB = os.path.join(HERE, "assets", "item_db.json")
ITEM_CACHE = os.path.join(HERE, "item_cache.json")

sys.path.insert(0, os.path.join(ROOT, "bot"))
import roster as _roster  # noqa: E402


def _parties():
    """P107：编成按 bot/roster.json，每次渲染重读（合队 / 单刷后看板跟着变）。[(键, 标题, 队长编号, [编号…])]"""
    return [(k, _roster.title(k), v[0], v) for k, v in _roster.parties().items()]


PARTIES = _parties()
NOISE = ("loot:", "evt:", "buff", "aura on")
LOG_TAIL = 3_000_000   # bytes of run.log scanned per render
N_LINES = 30
# 只认真事件；"死亡点""死亡记录"之类是路线/统计日志，不算
EVENT_RE = re.compile(r"不在世界中|重新进入角色|重新登录|掉线|断线|死亡 —— 释放|Bad Gateway|团灭")
DEATH_RE = re.compile(r"\byou died\b")
EVENT_KEEP = 8


def _event_key(msg):
    return "net" if "Bad Gateway" in msg else re.sub(r"\d+", "#", msg)[:40]


def _is_net(msg):
    return bool(re.search(r"不在世界中|重新进入|重新登录|掉线|断线|502|Bad Gateway", msg))

# ---------------- item tooltip (Chinese labels) ----------------
QUALITY_ZH = ["粗糙", "普通", "优秀", "精良", "史诗", "传说", "神器"]
BIND_ZH = {1: "拾取后绑定", 2: "装备后绑定", 3: "使用后绑定", 4: "任务物品",
           "on_pickup": "拾取后绑定", "on_equip": "装备后绑定", "on_use": "使用后绑定", "quest": "任务物品"}
INV_ZH = {1: "头部", 2: "颈部", 3: "肩部", 4: "衬衣", 5: "胸部", 6: "腰部", 7: "腿部", 8: "脚", 9: "手腕",
          10: "手", 11: "手指", 12: "饰品", 13: "单手", 14: "副手", 15: "远程", 16: "背部", 17: "双手",
          18: "背包", 19: "战袍", 20: "胸部", 21: "主手", 22: "副手", 23: "副手物品", 24: "弹药",
          25: "投掷", 26: "远程", 27: "箭袋", 28: "圣物"}
WEAPON_ZH = {0: "斧", 1: "斧", 2: "弓", 3: "枪械", 4: "锤", 5: "锤", 6: "长柄武器", 7: "剑", 8: "剑",
             10: "法杖", 13: "拳套", 14: "杂项", 15: "匕首", 16: "投掷武器", 17: "矛", 18: "弩", 19: "魔杖",
             20: "鱼竿"}
ARMOR_ZH = {1: "布甲", 2: "皮甲", 3: "锁甲", 4: "板甲", 6: "盾牌", 7: "圣契", 8: "神像", 9: "图腾"}
CLASS_ZH = {0: "消耗品", 1: "容器", 5: "材料", 6: "弹药", 7: "商品", 9: "配方", 11: "箭袋", 12: "任务物品",
            13: "钥匙", 15: "杂项"}
STAT_ZH = {0: "法力值", 1: "生命值", 3: "敏捷", 4: "力量", 5: "智力", 6: "精神", 7: "耐力"}
SCHOOL_ZH = {0: "", 1: "神圣", 2: "火焰", 3: "自然", 4: "冰霜", 5: "暗影", 6: "奥术"}
RES_ZH = {"holy": "神圣", "fire": "火焰", "nature": "自然", "frost": "冰霜", "shadow": "暗影", "arcane": "奥术"}
TRIGGER_ZH = {0: "使用：", 1: "装备：", 2: "击中时可能：", 4: "使用：", 5: "使用："}
SPELL_ZH = {"Drink": "喝水，在 18 秒内恢复法力值。进食时必须保持坐姿。",
            "Food": "进食，在 18 秒内恢复生命值。进食时必须保持坐姿。",
            "Hearthstone": "返回你的炉石绑定地点。"}


LB_SNAP = os.path.join(ROOT, "metrics", "lb_snap.jsonl")
LB_SNAP_EVERY = 300


def _lb_snapshot(lb):
    """用户 2026-12-15「换一些方向的指标作为监控，目标是追上艾泽拉斯观察室的榜一大哥的积分」：
    每 5 分钟把排行榜上我方和榜一的总分 / 分项 / 名次追加到 metrics/lb_snap.jsonl，metrics/kpi.py 据此算积分速度和追赶指标。出错不影响看板。"""
    try:
        rows = (lb or {}).get("rows") or []
        mine = next((r for r in rows if r.get("you")), None)
        if not rows or not mine:
            return
        try:
            if time.time() - os.path.getmtime(LB_SNAP) < LB_SNAP_EVERY:
                return
        except OSError:
            pass
        top = rows[0]

        def _acc(r):
            return {a.get("user"): {"lv": (a.get("top") or {}).get("lv"), "score": (a.get("top") or {}).get("score"),
                                    "bosses": (a.get("top") or {}).get("bosses"), "clears": (a.get("top") or {}).get("clears"),
                                    "ach": (a.get("top") or {}).get("ach"), "qs": (a.get("top") or {}).get("qs"),
                                    "played": (a.get("top") or {}).get("played")} for a in r.get("accounts") or []}
        rec = {"t": round(time.time()), "lb_t": (lb or {}).get("t"), "n": len(rows),
               "me": {"rank": mine.get("rank"), "who": mine.get("who"), "score": mine.get("score"), "bd": mine.get("bd"), "acc": _acc(mine)},
               "top": {"rank": top.get("rank"), "who": top.get("who"), "score": top.get("score"), "bd": top.get("bd"), "acc": _acc(top)}}
        os.makedirs(os.path.dirname(LB_SNAP), exist_ok=True)
        with open(LB_SNAP, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def load_json(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {} if default is None else default


def tooltip(iid, r, fallback):
    """Item tooltip lines [left, right, css-class] from the item_template row (local DB)."""
    if not r:
        q = fallback.get("q", 1)
        return {"n": fallback.get("n") or f"物品 #{iid}", "q": q,
                "L": [[QUALITY_ZH[q] if 0 <= q < 7 else "", "", "d"], ["（本地数据库无此物品）", "", "d"]], "sell": None}
    L = []
    cls, sub, inv = r.get("class", 0), r.get("subclass", 0), r.get("InventoryType", 0)
    if r.get("bonding") in BIND_ZH:
        L.append([BIND_ZH[r["bonding"]], "", ""])
    if r.get("startquest"):
        L.append(["该物品将触发一个任务", "", ""])
    if cls == 2:
        L.append([INV_ZH.get(inv, ""), WEAPON_ZH.get(sub, "武器"), ""])
    elif cls == 4:
        typ = ARMOR_ZH.get(sub, "")
        L.append([INV_ZH.get(inv, "") if inv != 14 else "副手", typ, ""])
    elif cls == 1 and r.get("ContainerSlots"):
        L.append([f'{r["ContainerSlots"]} 格容器', "", ""])
    elif cls in CLASS_ZH:
        L.append([CLASS_ZH[cls], "", ""])
    dps_sum = 0.0
    speed = (r.get("delay") or 0) / 1000.0
    for i in (1, 2):
        lo, hi = r.get(f"dmg_min{i}") or 0, r.get(f"dmg_max{i}") or 0
        if hi:
            sch = SCHOOL_ZH.get(r.get(f"dmg_type{i}") or 0, "")
            txt = f"{lo:g} - {hi:g} {sch + '伤害' if sch else '伤害'}"
            L.append([("+" + txt) if i == 2 else txt, f"速度 {speed:.2f}" if i == 1 and speed else "", ""])
            dps_sum += (lo + hi) / 2
    if dps_sum and speed:
        L.append([f"（每秒伤害 {dps_sum / speed:.1f}）", "", ""])
    if r.get("armor"):
        L.append([f'{r["armor"]} 点护甲', "", ""])
    if r.get("block"):
        L.append([f'{r["block"]} 格挡', "", ""])
    for i in range(1, 11):
        t, v = r.get(f"stat_type{i}"), r.get(f"stat_value{i}")
        if v and t in STAT_ZH:
            L.append([f'{"+" if v > 0 else ""}{v} {STAT_ZH[t]}', "", ""])
    for k, zh in RES_ZH.items():
        if r.get(f"{k}_res"):
            L.append([f'+{r[k + "_res"]} {zh}抗性', "", ""])
    if r.get("MaxDurability"):
        L.append([f'耐久度 {r["MaxDurability"]} / {r["MaxDurability"]}', "", ""])
    if (r.get("RequiredLevel") or 0) > 1:
        L.append([f'需要等级 {r["RequiredLevel"]}', "", ""])
    for trig, name in r.get("spells") or []:
        if name:
            L.append([TRIGGER_ZH.get(trig, "使用：") + SPELL_ZH.get(name, name), "", "g"])
    if r.get("description"):
        L.append([f'“{r["description"]}”', "", "y"])
    q = r.get("Quality", 1)
    L.append([f'物品等级 {r.get("ItemLevel", 0)}', QUALITY_ZH[q] if 0 <= q < 7 else "", "d"])
    if (r.get("stackable") or 1) > 1:
        L.append([f'最多堆叠 {r["stackable"]}', "", "d"])
    return {"n": r.get("name") or fallback.get("n"), "q": q, "L": L, "sell": r.get("SellPrice") or 0}


# ---------------- run.log parsing ----------------
LINE_RE = re.compile(r"\[(\d\d):(\d\d):(\d\d)\]\[a(\d)\] (.*)")
HOT_RE = re.compile(r"\[hot\] (\w+) (已热更新 → v(\d+)|更新失败)")
KILL_RE = re.compile(r"(\w+) lv(\d+) hp(\d+) kills(\d+)")


def _epoch(h, m, s, now):
    t = now.replace(hour=int(h), minute=int(m), second=int(s), microsecond=0)
    if t > now + timedelta(minutes=5):        # line from before midnight
        t -= timedelta(days=1)
    return t.timestamp()


def parse_log():
    out = {"agents": {}, "hot": {}, "hot_fail": [], "kills": {}, "mtime": None, "size": 0}
    try:
        st = os.stat(LOG)
        out["mtime"], out["size"] = st.st_mtime, st.st_size
        with open(LOG, encoding="utf-8", errors="replace") as f:
            f.seek(max(0, st.st_size - LOG_TAIL))
            lines = f.read().splitlines()
    except OSError:
        return out
    now = datetime.now()
    for ln in lines:
        m = LINE_RE.match(ln)
        if not m:
            h = HOT_RE.search(ln)
            if h:
                if h.group(3):
                    out["hot"][h.group(1)] = int(h.group(3))
                else:
                    out["hot_fail"].append(ln.strip()[:160])
            elif ln.startswith("== 小队"):
                for k in KILL_RE.finditer(ln):
                    out["kills"][k.group(1)] = int(k.group(4))
            continue
        n, msg = int(m.group(4)), m.group(5)
        t = _epoch(m.group(1), m.group(2), m.group(3), now)
        a = out["agents"].setdefault(n, {"lines": [], "last": None, "last_any": None, "deaths": 0,
                                         "errors": [], "focus": None, "route": None})
        a["last_any"] = t
        if DEATH_RE.search(msg):
            a["deaths"] += 1
        if "error:" in msg:
            a["errors"].append([t, msg[:220]])
        if msg.startswith("当前目标任务"):
            mm = re.search(r"\[(.*)\]", msg)
            a["focus"] = mm.group(1) if mm else msg
        if msg.startswith("[路线"):
            a["route"] = msg
        if any(w in msg for w in NOISE):
            continue
        a["last"] = t
        a["lines"].append([t, msg[:240]])
        if EVENT_RE.search(msg):                     # 掉线重连、死亡复活、服务器断开：单独留着，不被刷屏挤掉
            ev = a.setdefault("events", [])
            if "Bad Gateway" in msg:
                msg = "服务器断开（502 Bad Gateway），等待恢复"
            if ev and _event_key(ev[-1][1]) == _event_key(msg) and t - ev[-1][0] < 300:
                ev[-1] = [t, msg[:160]]              # 同一件事 5 分钟内只留最后一条
            else:
                ev.append([t, msg[:160]])
            for net in (True, False):                # 掉线类和死亡类各留 EVENT_KEEP//2 条，死得多也挤不掉重连记录
                idx = [i for i, e in enumerate(ev) if _is_net(e[1]) == net]
                for i in reversed(idx[:-(EVENT_KEEP // 2)]):
                    del ev[i]
        if len(a["lines"]) > 60:
            del a["lines"][:30]
    for a in out["agents"].values():
        a["lines"] = a["lines"][-N_LINES:]
    return out


def bot_process():
    try:
        r = subprocess.run(["pgrep", "-f", "run.py AB"], capture_output=True, text=True, timeout=3)
        return [int(p) for p in r.stdout.split()]
    except Exception:  # noqa: BLE001
        return []


def describe(i, s):
    a = s.get("action")
    zh = {"accept": "接", "do": "做", "turnin": "交", "travel": "前往", "grind": "刷怪"}.get(a, a)
    what = s.get("quest") or s.get("to") or s.get("target") or ""
    extra = f" → {s['npc']}" if s.get("npc") else (f" 至 {s['until_level']} 级" if a == "grind" else "")
    return f"{zh} {what}{extra}"


def route_info(key, routes):
    p = load_json(PARTY_FILE[key])
    r = routes.get(key) or {}
    steps = r.get("steps") or []
    i = p.get("route_i")
    out = {"i": i, "n": len(steps), "done": len(p.get("route_done") or []), "home": p.get("home_name")}
    if isinstance(i, int) and 0 <= i < len(steps):
        s = steps[i]
        out["step"] = describe(i, s)
        seg = next((g for g in r.get("segments") or [] if g.get("id") == s.get("segment")), {})
        out["seg"] = f'{seg.get("id", "")} {seg.get("zone", "")}（{"-".join(map(str, seg.get("lv") or []))} 级）'
        out["next"] = [describe(j, steps[j]) for j in range(i + 1, min(len(steps), i + 4))
                       if j not in set(p.get("route_skip") or [])][:2]
    return out


def _sheets(data):
    try:
        return charsheet.compute(data)
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:160]}


def _agents2():
    try:
        return agentview.collect()
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:160]}


def _metrics():
    try:
        return metrics.load(24)
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:120]}


def _serverver():
    try:
        import serverver
        return serverver.get()
    except Exception as e:  # noqa: BLE001
        return {"main_err": str(e)[:200]}


def _decider():
    try:
        return deciderview.collect()
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:160]}


# ---------------- extension tabs ----------------
# dashboard/x_<name>.py: collect(data) -> JSON-able dict, embedded as D.x.<name>.
# dashboard/assets/js/<name>.js: registers the tab with WD.tab() (see assets/js/wd.js).
# A module is re-imported when its file changes, so editing one needs no poller restart.
_EXT_MODS = {}
_JS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "js")


def _ext_data(data):
    import glob
    import importlib.util
    out = {}
    here = os.path.dirname(os.path.abspath(__file__))
    for path in sorted(glob.glob(os.path.join(here, "x_*.py"))):
        name = os.path.basename(path)[2:-3]
        try:
            mt = os.path.getmtime(path)
            mod = _EXT_MODS.get(name)
            if not mod or mod[0] != mt:
                spec = importlib.util.spec_from_file_location(f"x_{name}", path)
                m = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(m)
                mod = _EXT_MODS[name] = (mt, m)
            out[name] = mod[1].collect(data)
        except Exception as e:  # noqa: BLE001
            out[name] = {"error": f"{type(e).__name__}: {str(e)[:160]}"}
    return out


def _ext_js():
    tags = []
    try:
        for f in sorted(os.listdir(_JS_DIR)):
            if f.endswith(".js") and f != "wd.js":
                v = int(os.path.getmtime(os.path.join(_JS_DIR, f)))
                tags.append(f'<script src="assets/v/{v}/js/{f}"></script>')
    except OSError:
        pass
    return "\n".join(tags)


def _js_ver(f):
    try:
        return str(int(os.path.getmtime(os.path.join(_JS_DIR, f))))
    except OSError:
        return "0"


# ---------------- render ----------------
def render(data, ts, interval):
    lg = parse_log()
    acts = lg["agents"]
    routes = load_json(ROUTES)
    imap, idb, icache = load_json(ICON_MAP), load_json(ITEM_DB), load_json(ITEM_CACHE)
    PARTIES = _parties()
    leader_of = {m: l for _, _, l, ms in PARTIES for m in ms}

    items = {}

    zn_map = _zn_load()[0] or {}

    def reg(it):
        if not it or not it.get("id"):
            return None
        iid = str(it["id"])
        if iid not in items:
            t = tooltip(iid, idb.get(iid), {"n": it.get("name"), "q": it.get("quality", 1)})
            if not idb.get(iid) and icache.get(iid, {}).get("item_level") is not None:
                t["L"].append([f'物品等级 {icache[iid]["item_level"]}', "", "d"])
            t["ic"] = imap.get(iid)
            items[iid] = t
        # 用户 2026-12-08「装备的前缀附带的属性也要能显示」：带随机后缀的按「id:后缀」另登记一份（名字 + 后缀属性）
        sk = itemextras.suffix_key(it)
        if sk:
            if sk not in items:
                items[sk] = itemextras.with_suffix(items[iid], it, zn_map)
            return sk
        return iid

    def reg_sets(s, n):
        """套装件按角色另登记一份「键@角色」：套装块里的件数按这个角色身上穿的算。"""
        worn = [int(str(k).split(":")[0]) for k, _c in s["eq"].values() if k]
        for coll in (list(s["eq"].values()), s["bag"]["slots"], list(s["bags"].values())):
            for cell in coll:
                k = cell[0]
                if not k or not itemextras.set_id(str(k).split(":")[0]):
                    continue
                pk = f"{k}@{n}"
                if pk not in items:
                    items[pk] = itemextras.with_set(items[k], str(k).split(":")[0], worn)
                cell[0] = pk

    _recipes = load_json(os.path.join(ROOT, "bot", "recipes.json"))

    def reg_recipes(cells, n, d):
        """配方按角色另登记一份「键@角色」：学习要求 + 这个角色已经学会 / 技能不足 / 未学习该专业。"""
        known = skills = None
        for cell in cells:
            k = cell[0]
            if not k or (idb.get(str(k).split(":")[0]) or {}).get("class") != 9:
                continue
            info = itemextras.recipe_info(str(k).split(":")[0])
            if not info:
                continue
            if known is None:
                known = itemextras.known_spells(d, _recipes)
                skills = {x.get("id"): x.get("value") or 0 for x in d.get("skills") or []}
            pk = f"{k}@{n}"
            if pk not in items:
                items[pk] = itemextras.with_recipe(items[k], info, itemextras.recipe_status(info, known, skills))
            cell[0] = pk

    agents = {}
    for n, d in data.items():
        a = acts.get(n) or {}
        la = acts.get(leader_of.get(n)) or {}
        mine = a.get("lines", [])[-1:] or [None]
        lead = la.get("lines", [])[-1:] or [None]
        mine, lead = mine[0], lead[0]
        if mine and (not lead or mine[0] >= lead[0] or leader_of.get(n) == n):
            act, follow = mine, False
        elif lead:
            act, follow = lead, True
        else:
            act, follow = None, False
        s = slim(d, reg)
        reg_sets(s, n)
        reg_recipes(s["bag"]["slots"], n, d)
        s["act"] = (datetime.fromtimestamp(act[0]).strftime("%H:%M:%S") + " " + ("随队 · " if follow else "") + act[1]) if act else ""
        s["act_t"], s["act_follow"] = (act[0] if act else None), follow
        recent = [e for e in a.get("errors", []) if e[0] >= time.time() - 600]
        s["log"] = {"lines": a.get("lines", []), "last": a.get("last"), "deaths": a.get("deaths", 0),
                    "err_n": len(recent), "err_last": recent[-1] if recent else None,
                    "err_total": len(a.get("errors", [])), "events": a.get("events", [])}
        s["kills"] = lg["kills"].get(d["name"])
        arm, stt = 0, {}
        for iid, _c in s["eq"].values():
            r = idb.get(str(iid).split("@")[0].split(":")[0]) or {}       # 键可能带「:后缀」「@角色」
            arm += r.get("armor") or 0
            for i in range(1, 11):
                t, v = r.get(f"stat_type{i}"), r.get(f"stat_value{i}")
                if v and t in STAT_ZH:
                    stt[STAT_ZH[t]] = stt.get(STAT_ZH[t], 0) + v
        _SZ = {"str": 4, "agi": 3, "sta": 7, "int": 5, "spi": 6}
        for it in ((d.get("equipment") or {}).get("slots") or {}).values():
            for k, v in itemextras.suffix_stats(it).items():                # 后缀属性也算进装备合计
                stt[STAT_ZH[_SZ[k]]] = stt.get(STAT_ZH[_SZ[k]], 0) + v
        s["eqsum"] = {"armor": arm, "stats": stt}
        agents[str(n)] = s

    parties = []
    for k, t, l, m in PARTIES:
        la = acts.get(l) or {}
        parties.append({"key": k, "title": t, "leader": l, "members": m, "route": route_info(k, routes),
                        "focus": la.get("focus"), "route_log": la.get("route")})
    pids = bot_process()
    try:
        import spell_icons as _si
        _smap = json.load(open(os.path.join(os.path.dirname(__file__), "assets", "spell_icon_map.json")))
    except Exception:  # noqa: BLE001
        _si, _smap = None, {}
    spells = {}
    for a in agents.values():
        for n, sid in zip(a.get("auras") or [], a.get("aura_ids") or []):
            z = _si.zh(n) if _si else {"zh": n, "en": n, "desc": ""}
            spells[str(sid)] = {**z, "ic": _smap.get(str(sid))}
    try:
        _rf = os.path.join(os.path.dirname(__file__), "..", "bot", "rates.json")
        _rates = json.load(open(_rf))
        _rates_age = time.time() - os.path.getmtime(_rf)
    except Exception:  # noqa: BLE001
        _rates, _rates_age = {}, None
    READ_ONLY = {"status", "look", "party", "inventory", "equipment", "quest_log", "events", "spellbook",
                 "path_plan", "item_info", "skills", "trade_status", "list_goods", "quest_detail"}
    for k, a in agents.items():
        r = (_rates.get("agents") or {}).get(str(a.get("n", k)))
        if r:
            acts = sum(c for t, c in r.get("top") or [] if t not in READ_ONLY)
            a["rate"] = {"calls": r.get("per_min"), "busy": r.get("busy_s"), "top": r.get("top"),
                         "acts": acts, "age": _rates_age}
    lb = leaderboard.get()
    _lb_snapshot(lb)
    # 用户 2026-11-21：角色资料里显示银行里放了什么（bot 每次打开银行后写的快照 bot/bank_memory.json）
    try:
        _bm = load_json(os.path.join(ROOT, "bot", "bank_memory.json")) or {}
    except Exception:  # noqa: BLE001
        _bm = {}
    _byname0 = {(d or {}).get("name"): d for d in data.values()} if isinstance(data, dict) else {}
    for a in agents.values():
        b = _bm.get(a.get("name"))
        if not b:
            continue
        nm = b.get("names") or {}
        slots = []
        for iid, cnt in sorted((b.get("items") or {}).items(), key=lambda kv: (nm.get(kv[0]) or "", kv[0])):
            if reg({"id": iid, "name": nm.get(iid)}):
                slots.append([str(iid), cnt])
        reg_recipes(slots, a.get("n"), _byname0.get(a.get("name")) or {})
        a["bank"] = {"t": b.get("t"), "cap": b.get("capacity"), "slots": slots}
    # 每个角色的评分和分项（等级 / 装等 / 金币 / 任务 / 副本 / 成就）以门户排行榜为准（门户 core/scoring.py）
    mine = next((r for r in lb.get("rows") or [] if r.get("you")), None)
    if mine:
        by_name = {(acc.get("top") or {}).get("name"): acc.get("top") for acc in mine.get("accounts") or []}
        for a in (agents.values() if isinstance(agents, dict) else agents):
            c = by_name.get(a.get("name"))
            if c and c.get("score") is not None:
                a["score"], a["bd"] = c["score"], c.get("bd")
                try:
                    import portal_score as _PS0
                    _PS0.note_portal(a.get("name"), (c.get("bd") or {}).get("quest"), c.get("bosses"), c.get("clears"), c.get("ach"))
                    a["bd"] = dict(a["bd"] or {}, quests_done=len(_PS0.quests_done(a.get("name"))), quest_share=c.get("qs"),
                                   dungeon_bosses=c.get("bosses"), dungeon_clears=c.get("clears"), ach_points=c.get("ach"))
                except Exception:   # noqa: BLE001
                    pass
    # 用户 2026-11-21「积分规则和参与端排行的算法同步」：门户排行榜没给到的角色用本地按同一算法算的分项；规则文字也从门户常数生成
    _byname = {(d or {}).get("name"): d for d in data.values()} if isinstance(data, dict) else {}
    for a in (agents.values() if isinstance(agents, dict) else agents):
        if not a.get("bd"):
            _lb = (_byname.get(a.get("name")) or {}).get("score_bd")
            if _lb:
                a["bd"], a["score"] = _lb, _lb.get("total", a.get("score"))
    try:
        import portal_score as _PS
        _w = _PS.scoring().weights()
        score_rule = {"zh": _PS.rule_text(True), "en": _PS.rule_text(False), "w": _w}
    except Exception:   # noqa: BLE001
        score_rule = None
    payload = {"ts": ts, "now": time.time(), "interval": interval, "parties": parties, "agents": agents,
               "spells": spells, "sheets": _sheets(data), "ag": _agents2(),
               "items": items, "metrics": _metrics(), "lb": lb, "dec": _decider(), "x": _ext_data(data),
               "sv": _serverver(), "score_rule": score_rule,
               "bot": {"pids": pids, "log_mtime": lg["mtime"], "log_size": lg["size"], "hot": lg["hot"],
                       "hot_fail": lg["hot_fail"][-2:]}}
    payload["zn"] = zh_names_for(payload)
    blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return (TEMPLATE.replace("__DATA__", blob).replace("__INTERVAL__", str(interval))
            .replace("__WDV__", _js_ver("wd.js")).replace("__EXT_JS__", _ext_js()))


# ---- 游戏名称中文对照（dashboard/zh_names.json，scripts/export_zh_names.py 从 locales_* 导出）----
_ZN = {"map": None, "first": None, "mt": None}
_ZN_MAXW = 8
# 对照表里一些名字被别的物体占用了（Mining 是一个物体「采矿及珠宝」）：专业名按游戏里的叫法
_ZN_FIX = {"Mining": "采矿", "Herbalism": "草药学", "Skinning": "剥皮", "Fishing": "钓鱼", "First Aid": "急救",
           "Explore": "探索"}


def _zn_ok(k):
    return len(k) >= 3 and any(c.isalpha() for c in k)


def _zn_load():
    """本地 locales 对照表 zh_names.json，再叠上 wowhead 中文站取到的 zh_web.json（网上百科的叫法优先）。"""
    p = os.path.join(HERE, "zh_names.json")
    w = os.path.join(HERE, "zh_web.json")
    try:
        mt = (os.path.getmtime(p), os.path.getmtime(w) if os.path.exists(w) else 0)
    except OSError:
        return None, None
    if _ZN["mt"] != mt:
        m = dict(load_json(p, {}) or {})
        m.update(load_json(w, {}) or {})
        first = {}
        for k in m:
            first.setdefault(k.split(" ", 1)[0], set()).add(k)
        _ZN.update(map=m, first=first, mt=mt)
    return _ZN["map"], _ZN["first"]


def zh_names_for(payload):
    """页面数据里出现过的游戏名称（整段字符串或其中连续几个词）→ 中文。只下发用得到的，页面不用加载整张表。"""
    m, first = _zn_load()
    if not m:
        return {}
    out = {}
    word = re.compile(r"[A-Za-z0-9'’:\-!.,]+(?: [A-Za-z0-9'’:\-!.,]+)*")

    def scan(s):
        # 整段字符串，或者文字里一整段连续的英文（「交任务 [Frostmane Hold] →」里的 Frostmane Hold）。
        # 不拆开取其中几个词：Devotion Aura 不能翻成「Devotion 光环」
        if s in m and _zn_ok(s):
            out[s] = _ZN_FIX.get(s, m[s])
        for run in word.findall(s):
            run = run.rstrip(".,!:")
            if run in m and _zn_ok(run):
                out[run] = _ZN_FIX.get(run, m[run])
            elif run in _ZN_FIX:
                out[run] = _ZN_FIX[run]

    def walk(o):
        if isinstance(o, str):
            if 2 < len(o) < 600:
                scan(o)
        elif isinstance(o, dict):
            for k, v in o.items():
                walk(v)
        elif isinstance(o, (list, tuple)):
            for v in o:
                walk(v)
    walk({k: v for k, v in payload.items() if k != "zn"})
    return out


def slim(d, reg):
    """Only what the view needs (keeps the page small)."""
    st = d.get("status") or {}
    inv = d.get("inventory") or {}
    eqd = d.get("equipment") or {}
    eq = eqd.get("slots") or {}
    pt = d.get("party") or {}
    slots = []      # every bag slot in container order: [item_id|null, count]
    conts = inv.get("containers") or []
    if conts:
        for c in conts:
            its = c.get("items") or []
            for it in its:
                slots.append([reg(it), it.get("count", 1)])
            size = c.get("size") or (len(its) + (c.get("free") or 0))
            slots.extend([[None, 0]] * max(0, size - len(its)))
    else:
        for it in inv.get("items") or []:
            slots.append([reg(it), it.get("count", 1)])
        slots.extend([[None, 0]] * max(0, (inv.get("slots_total") or 0) - len(slots)))
    return {
        "n": d["n"], "name": d["name"], "cls": d["class"], "ok": d["ok"], "err": d.get("errors", [])[:1],
        "lvl": st.get("level_num", 0), "xp": st.get("xp") or {}, "hp": st.get("hp_pct", 0),
        "pw": st.get("power") or {}, "zone": st.get("zone", "?"), "pos": st.get("pos") or {},
        "life": (st.get("life") or {}).get("state", "?"), "combat": bool(st.get("combat")),
        "attackers": [a.get("name") for a in st.get("attacker_details") or []][:3],
        "auras": [a.get("name") for a in st.get("auras") or [] if isinstance(a, dict)][:6],
        "aura_ids": [a.get("spell_id") for a in st.get("auras") or [] if isinstance(a, dict)][:6],
        "bag": {"used": inv.get("slots_used", 0), "total": inv.get("slots_total", 0), "slots": slots},
        "eq": {s: [reg(it), it.get("count", 1)] for s, it in eq.items() if it and it.get("id")},
        "bags": {b.get("slot"): [reg(b), 1] for b in eqd.get("bags") or [] if b and b.get("id")},
        "money": d.get("money", 0), "food": d.get("food", 0), "water": d.get("water", 0),
        "ilvl": d.get("avg_ilvl", 0), "score": d.get("score", 0),
        "xph": d.get("xph"), "gph": d.get("gph"),
        "quests": [{"id": q.get("id"), "t": q.get("title"), "s": q.get("status"), "lv": q.get("level"),
                    "p": [(o.get("have", 0), o.get("need", 0), o.get("name")) for o in q.get("objectives_progress") or []]}
                   for q in d.get("quests") or []],
        "party": {"in": pt.get("in_party"), "leader": pt.get("leader"), "loot": pt.get("loot_method"),
                  "members": [{"name": m.get("name"), "pos": m.get("pos"), "hp": m.get("hp_pct")}
                              for m in pt.get("members") or []]},
    }


TEMPLATE = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()

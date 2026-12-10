#!/usr/bin/env python3
"""WoW agent observer dashboard poller.

Read-only: only calls status / party / inventory / equipment / quest_log / item_info,
plus skills / talents / spellbook once every 5 minutes per agent.
Never calls `events` or any action tool. Opens no listening socket.
Writes dashboard/index.html (self-contained, auto-refresh) and dashboard/state.json.
Tokens are read from <repo>/.env at startup (same source as bot/mcp.py) and are
never written to any output file.
"""
import argparse
import html
import json
import os
import random
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://wow.agentnumber47.com/wowapi"
TIMEOUT = 15
INTERVAL = 20  # status / party every cycle. Each call is several sidecar reads on the game server, so the cadence stays low
QUEST_EVERY = 3  # fetch quest_log every N cycles (~1 min)
BAGS_EVERY_S = 60  # inventory / equipment change slowly: once a minute per agent (was every cycle)
SKILLS_EVERY_S = 300  # skills / talents / spellbook: once every 5 minutes per agent

AGENTS = {
    1: ("Linyeshone", "paladin"),
    2: ("Linyeshtwo", "warrior"),
    3: ("Linyeshthree", "rogue"),
    4: ("Linyeshfour", "priest"),
    5: ("Linyeshfive", "mage"),
}
PARTIES = [("A 队", 1, [1, 3, 4]), ("B 队", 2, [2, 5])]
CLASS_COLOR = {"paladin": "#F58CBA", "warrior": "#C79C6E", "rogue": "#FFF569",
               "priest": "#FFFFFF", "mage": "#69CCF0"}
CLASS_ZH = {"paladin": "圣骑士", "warrior": "战士", "rogue": "潜行者", "priest": "牧师", "mage": "法师"}
POWER_COLOR = {"mana": "#3b7de0", "rage": "#d03a3a", "energy": "#e6c229"}
POWER_ZH = {"mana": "法力", "rage": "怒气", "energy": "能量"}
QUALITY_COLOR = {0: "#9d9d9d", 1: "#ffffff", 2: "#1eff00", 3: "#0070dd", 4: "#a335ee", 5: "#ff8000"}
LIFE_ZH = {"alive": "存活", "dead": "死亡", "ghost": "灵魂"}
LOOT_ZH = {"free_for_all": "自由拾取", "round_robin": "轮流拾取", "master_loot": "队长分配",
           "group_loot": "队伍拾取", "need_before_greed": "需求优先"}
SKIP_ILVL_SLOTS = {"shirt", "tabard"}


def load_tokens():
    """Same source as bot/mcp.py: <repo>/.env, real WOW_* environment variables win. Never written to output."""
    env = {}
    try:
        with open(os.path.join(os.path.dirname(HERE), ".env"), encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k, v = ln.split("=", 1)
                    env[k.strip()] = v.strip()
    except OSError:
        pass
    env.update({k: v for k, v in os.environ.items() if k.startswith("WOW_")})
    tokens = {n: env.get(f"WOW_MCP_TOKEN_{n}", "") for n in range(1, 6)}
    if not all(tokens.values()):
        raise SystemExit("WOW_MCP_TOKEN_1..5 missing in .env")
    return tokens, env.get("WOW_MCP_URL") or URL


TOKENS, URL = load_tokens()


def call(n, tool, **args):
    body = json.dumps({"jsonrpc": "2.0", "id": random.randint(1, 10**9), "method": "tools/call",
                       "params": {"name": tool, "arguments": args}}).encode()
    req = urllib.request.Request(URL, data=body, headers={
        "Authorization": f"Bearer {TOKENS[n]}",
        "X-Client-Id": f"linyesh-agent-{n}",
        "content-type": "application/json",
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        resp = json.load(r)
    if "error" in resp:
        raise RuntimeError(f"{tool}: {resp['error'].get('message', resp['error'])}")
    res = resp["result"]
    out = res.get("structuredContent")
    if out is None:
        text = res["content"][0]["text"] if res.get("content") else ""
        try:
            out = json.loads(text)
        except ValueError:
            out = text
    if res.get("isError"):
        raise RuntimeError(f"{tool}: {str(out)[:120]}")
    return out


# ---------------- item_info cache (persistent, no secrets) ----------------
CACHE_FILE = os.path.join(HERE, "item_cache.json")
_cache_lock = threading.Lock()
try:
    ITEM_CACHE = {int(k): v for k, v in json.load(open(CACHE_FILE)).items()}
except Exception:
    ITEM_CACHE = {}


def item_info(n, item_id):
    with _cache_lock:
        if item_id in ITEM_CACHE:
            return ITEM_CACHE[item_id]
    try:
        r = call(n, "item_info", item=item_id)
    except Exception:
        return None
    if not isinstance(r, dict) or not r.get("ok"):
        return None
    slim = {"item_level": r.get("item_level"), "class": r.get("class"), "slot": r.get("slot"),
            "spells": [s.get("name") for s in r.get("spells") or []]}
    for k in ("bind", "armor", "dps", "speed", "damage", "stats", "required_level", "sell_price",
              "durability", "quality_id", "subclass_id", "resistances", "flavor"):
        if r.get(k) not in (None, "", [], {}):
            slim[k] = r[k]
    with _cache_lock:
        ITEM_CACHE[item_id] = slim
    return slim


def save_cache():
    with _cache_lock:
        data = {str(k): v for k, v in ITEM_CACHE.items()}
    atomic_write(CACHE_FILE, json.dumps(data, ensure_ascii=False))


def consumable_kind(inf, name):
    sp = " ".join(inf.get("spells") or []).lower() if inf else ""
    nm = (name or "").lower()
    if "drink" in sp or any(w in nm for w in ("water", "milk", "juice")):
        return "water"
    if "food" in sp or "eat" in sp.split():
        return "food"
    return None


# ---------------- polling ----------------
QUEST_CACHE = {}
BAG_CACHE = {}     # (n, "inventory"|"equipment") -> {"t": time of the last good read, "v": the reply}
SKILL_CACHE = {}   # n -> {"t": last attempt, "skills": [...], "talents": {...}}


def reenter(n):
    """Logged out of the world → re-enter our own character. Returns True if it worked."""
    name, _ = AGENTS[n]
    try:
        r = call(n, "enter_world", character=name)
        return "entered" in str(r)
    except Exception:  # noqa: BLE001
        return False


LAST_OK = {}        # n -> (time, 上一轮读到的 status / party / inventory / equipment)
STALE_OK_S = 180    # 服务器偶发「too many connections」时，最多沿用这么久以前的好数据


def poll_agent(n, cycle):
    name, cls = AGENTS[n]
    d = {"n": n, "name": name, "class": cls, "ok": True, "errors": []}
    for tool in ("status", "party"):
        try:
            d[tool] = call(n, tool)
        except Exception as e:  # noqa: BLE001
            d[tool] = None
            d["errors"].append(f"{tool}: {type(e).__name__}: {str(e)[:100]}")
    for tool in ("inventory", "equipment"):
        # reused for BAGS_EVERY_S; a failed read keeps the last good one (None until the first success)
        bc = BAG_CACHE.setdefault((n, tool), {"t": 0.0, "v": None})
        if bc["v"] is None or time.time() - bc["t"] >= BAGS_EVERY_S:
            try:
                bc["v"], bc["t"] = call(n, tool), time.time()
            except Exception as e:  # noqa: BLE001
                d["errors"].append(f"{tool}: {type(e).__name__}: {str(e)[:100]}")
        d[tool] = bc["v"]
    if cycle % QUEST_EVERY == 0 or n not in QUEST_CACHE:
        try:
            QUEST_CACHE[n] = call(n, "quest_log").get("quests", [])
        except Exception as e:  # noqa: BLE001
            d["errors"].append(f"quest_log: {str(e)[:80]}")
    d["quests"] = QUEST_CACHE.get(n, [])
    sc = SKILL_CACHE.setdefault(n, {"t": 0, "skills": None, "talents": None})
    if time.time() - sc["t"] >= SKILLS_EVERY_S:
        sc["t"] = time.time()            # also throttles retries after a failure
        for tool in ("skills", "talents", "spellbook", "reputation"):
            try:
                r = call(n, tool)
                key = {"skills": "skills", "spellbook": "spells", "reputation": "factions"}.get(tool)
                sc[tool] = (r.get(key) if key else r) if isinstance(r, dict) else sc.get(tool)
                sc[tool + "_ts"] = sc["t"]
            except Exception as e:  # noqa: BLE001
                d["errors"].append(f"{tool}: {str(e)[:80]}")
    d["skills"], d["talents"] = sc.get("skills"), sc.get("talents")
    d["spellbook"] = sc.get("spellbook")
    d["reputation"] = sc.get("reputation")
    d["skills_ts"] = sc.get("skills_ts")
    if not isinstance(d.get("status"), dict) or "pos" not in d["status"]:
        if reenter(n):                       # auto-reconnect after a drop
            try:
                d["status"] = call(n, "status")
            except Exception:  # noqa: BLE001
                pass
    # 用户 2026-11-29「为啥有个角色数据出错」：游戏服务器的 sidecar（127.0.0.1:8889）偶尔返回
    # 「too many connections in flight」（20:33–20:56 全队 28 次，单次几秒就好），看板这一轮就把整张卡片换成红字错误。
    # 先隔 1 秒重读一次 status；还不行就沿用 STALE_OK_S 秒内上一轮的好数据，卡片照常显示，只记一条提示
    if not isinstance(d.get("status"), dict) or "pos" not in d["status"]:
        time.sleep(1)
        try:
            d["status"] = call(n, "status")
        except Exception:  # noqa: BLE001
            pass
    if isinstance(d.get("status"), dict) and "pos" in d["status"]:
        LAST_OK[n] = (time.time(), {k: d.get(k) for k in ("status", "party", "inventory", "equipment")})
        d["errors"] = [e for e in d["errors"] if not e.startswith("status:")]
    elif n in LAST_OK and time.time() - LAST_OK[n][0] <= STALE_OK_S:
        for k, v in LAST_OK[n][1].items():
            if d.get(k) is None or k == "status":
                d[k] = v
        d["stale_s"] = round(time.time() - LAST_OK[n][0])
        d["errors"] = [e for e in d["errors"] if not e.startswith("status:")]
    if not isinstance(d.get("status"), dict) or "pos" not in d["status"]:
        d["ok"] = False

    # item level of equipment
    # avg_ilvl（看板显示）不算衬衣和战袍；score_ilvl 是门户排行榜的算法：身上 19 个装备栏的所有装备都算（core/models.py）
    ilvls, ilvls_all = [], []
    eq = (d.get("equipment") or {}).get("slots") or {}
    for slot, it in eq.items():
        if slot == "ammo" or not it or not it.get("id"):
            continue
        inf = item_info(n, it["id"])
        it["item_level"] = inf.get("item_level") if inf else None
        if inf and inf.get("item_level") is not None:
            ilvls_all.append(inf["item_level"])
            if slot not in SKIP_ILVL_SLOTS:
                ilvls.append(inf["item_level"])
    d["avg_ilvl"] = round(sum(ilvls) / len(ilvls), 1) if ilvls else 0.0
    d["score_ilvl"] = sum(ilvls_all) / len(ilvls_all) if ilvls_all else 0.0

    # food / water counts
    food = water = 0
    for it in (d.get("inventory") or {}).get("items") or []:
        kind = consumable_kind(item_info(n, it["id"]), it.get("name"))
        if kind == "food":
            food += it.get("count", 1)
        elif kind == "water":
            water += it.get("count", 1)
    d["food"], d["water"] = food, water

    st = d.get("status") or {}
    money = (d.get("inventory") or {}).get("money") or 0
    d["money"] = money
    # 用户 2026-11-21：和门户参与端排行榜同一套算法（dashboard/portal_score.py 直接加载门户的 core/scoring.py）
    try:
        import portal_score as _PS
        _bd = _PS.breakdown(d.get("name") or (st.get("name")), st.get("level_num") or 0, d["score_ilvl"], money)
        d["score"], d["score_bd"] = _bd["total"], _bd
    except Exception:   # noqa: BLE001
        d["score"] = round((st.get("level_num") or 0) * 1000 + d["avg_ilvl"] * 50 + money / 10000, 1)
    return d


def poll_all(cycle):
    with ThreadPoolExecutor(max_workers=5) as ex:
        res = list(ex.map(lambda n: poll_agent(n, cycle), AGENTS))
    return {d["n"]: d for d in res}


# ---------------- formatting ----------------
def money_fmt(c):
    c = int(c or 0)
    return f"{c // 10000}g {(c // 100) % 100}s {c % 100}c"


def esc(x):
    return html.escape(str(x))


def bar(pct, color, label):
    pct = max(0, min(100, pct or 0))
    return (f'<div class="bar"><div class="fill" style="width:{pct:.1f}%;background:{color}"></div>'
            f'<span>{esc(label)}</span></div>')


def card(d, leader_n):
    name, cls = d["name"], d["class"]
    color = CLASS_COLOR.get(cls, "#ccc")
    crown = ' <span class="crown" title="队长">★ 队长</span>' if d["n"] == leader_n else ""
    head = (f'<div class="head"><span class="name" style="color:{color}">{esc(name)}</span>'
            f'<span class="cls" style="border-color:{color};color:{color}">{CLASS_ZH.get(cls, cls)}</span>{crown}</div>')
    if not d["ok"]:
        errs = "<br>".join(esc(e) for e in d["errors"])
        return f'<div class="card off">{head}<div class="offline">离线 / 错误</div><div class="err">{errs}</div></div>'
    st = d["status"] or {}
    xp = st.get("xp") or {}
    cur, nxt = xp.get("cur", 0), xp.get("next") or 1
    xpp = 100.0 * cur / nxt if nxt else 0
    pw = st.get("power") or {}
    ptype = pw.get("type", "mana")
    life = (st.get("life") or {}).get("state", "?")
    life_cls = {"alive": "ok", "dead": "bad", "ghost": "ghost"}.get(life, "")
    combat = '<span class="tag bad">⚔ 战斗中</span>' if st.get("combat") else '<span class="tag dim">非战斗</span>'
    pos = st.get("pos") or {}
    rows = [head,
            f'<div class="meta">等级 <b>{st.get("level_num", "?")}</b> · '
            f'<span class="tag {life_cls}">{LIFE_ZH.get(life, life)}</span> {combat}</div>',
            '<div class="lbl">经验</div>' + bar(xpp, "#8a5cf6", f"{cur}/{nxt} ({xpp:.1f}%)"),
            '<div class="lbl">生命</div>' + bar(st.get("hp_pct", 0), "#2fae4a", f'{st.get("hp_pct", 0)}%'),
            f'<div class="lbl">{POWER_ZH.get(ptype, ptype)}</div>'
            + bar(pw.get("pct", 0), POWER_COLOR.get(ptype, "#888"), f'{pw.get("cur", 0)}/{pw.get("max", 0)}'),
            f'<div class="kv"><span>区域</span>{esc(st.get("zone", "?"))} '
            f'<small>(map {st.get("map", "?")}: {pos.get("x", 0):.1f}, {pos.get("y", 0):.1f}, {pos.get("z", 0):.1f})</small></div>']
    auras = [a.get("name") for a in st.get("auras") or [] if a.get("name")]
    if auras:
        rows.append(f'<div class="kv"><span>光环</span>{esc(", ".join(auras))}</div>')
    pt = d.get("party")
    if pt:
        if pt.get("in_party"):
            mem = ", ".join(("★" if m.get("leader") else "") + m["name"] + ("" if m.get("online") else "(离线)")
                            for m in pt.get("members") or [])
            rows.append(f'<div class="kv"><span>队伍</span>{esc(mem)}<br><small>队长 {esc(pt.get("leader"))} · '
                        f'{LOOT_ZH.get(pt.get("loot_method"), pt.get("loot_method"))}</small></div>')
        else:
            rows.append('<div class="kv"><span>队伍</span><i>未组队</i></div>')
    inv = d.get("inventory")
    if inv:
        used, tot = inv.get("slots_used", 0), inv.get("slots_total") or 1
        rows.append('<div class="lbl">背包</div>' + bar(100.0 * used / tot, "#b07a3a", f"{used}/{tot} 格"))
        rows.append(f'<div class="kv"><span>金钱</span><b class="gold">{money_fmt(inv.get("money"))}</b>'
                    f' · 食物 {d["food"]} · 饮料 {d["water"]}</div>')
        items = "".join(f'<li style="color:{QUALITY_COLOR.get(it.get("quality"), "#fff")}">{esc(it.get("name"))}'
                        f'{" ×" + str(it["count"]) if it.get("count", 1) > 1 else ""}</li>'
                        for it in inv.get("items") or [])
        rows.append(f'<details><summary>物品 ({len(inv.get("items") or [])})</summary><ul>{items}</ul></details>')
    eq = (d.get("equipment") or {}).get("slots") or {}
    if eq:
        lis = "".join(f'<li><small>{esc(s)}</small> <span style="color:{QUALITY_COLOR.get(it.get("quality"), "#fff")}">'
                      f'{esc(it.get("name"))}</span>'
                      f'{" <small>iLvl " + str(it["item_level"]) + "</small>" if it.get("item_level") is not None else ""}</li>'
                      for s, it in eq.items())
        rows.append(f'<details><summary>装备 ({len(eq)}) · 平均装等 {d["avg_ilvl"]}</summary><ul>{lis}</ul></details>')
    if d.get("quests"):
        qs = "".join(f'<li>{"✔ " if q.get("status") == "complete" else ""}{esc(q.get("title"))} <small>[{q.get("level")}] '
                     + esc("; ".join(f'{o.get("name")} {o.get("have")}/{o.get("need")}'
                                     for o in q.get("objectives_progress") or [])) + '</small></li>'
                     for q in d["quests"])
        rows.append(f'<details><summary>任务 ({len(d["quests"])})</summary><ul>{qs}</ul></details>')
    _bd = d.get("score_bd") or {}
    rows.append(f'<div class="score">评分 <b>{d["score"]:,}</b> <small>(等级 {_bd.get("level", "—"):,} + 装等 {_bd.get("ilvl", "—"):,} + 金 {_bd.get("gold", "—"):,} + 任务 {_bd.get("quest", "—"):,}，与门户同一算法)</small></div>'
                if _bd else f'<div class="score">评分估算 <b>{d["score"]:,}</b> <small>(等级×1000 + 装等×50 + 金)</small></div>')
    if d["errors"]:
        rows.append(f'<div class="err">{"<br>".join(esc(e) for e in d["errors"])}</div>')
    return '<div class="card">' + "".join(rows) + "</div>"


CSS = """
body{background:#14161b;color:#d8dae0;font:14px/1.45 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;padding:18px}
h1{font-size:20px;margin:0 0 10px}h2{font-size:16px;margin:18px 0 8px;color:#e8c060}
.summary{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:6px}
.stat{background:#1e2129;border:1px solid #2c303a;border-radius:8px;padding:8px 14px}
.stat small{display:block;color:#8a8f9c}.stat b{font-size:17px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:12px}
.card{background:#1e2129;border:1px solid #2c303a;border-radius:10px;padding:12px}
.card.off{opacity:.7;border-color:#7a2d2d}
.head{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.name{font-size:17px;font-weight:700}.cls{border:1px solid;border-radius:4px;padding:0 6px;font-size:12px}
.crown{color:#e8c060;font-size:12px}.meta{margin-bottom:6px}
.tag{border-radius:4px;padding:0 6px;font-size:12px;background:#2c303a}
.tag.ok{background:#1f4d2a;color:#8fe39f}.tag.bad{background:#5a1f1f;color:#ff9b9b}
.tag.ghost{background:#3a3f5a;color:#b8c4ff}.tag.dim{color:#8a8f9c}
.lbl{font-size:12px;color:#8a8f9c;margin-top:4px}
.bar{position:relative;height:16px;background:#2a2d36;border-radius:4px;overflow:hidden}
.fill{height:100%}.bar span{position:absolute;inset:0;text-align:center;font-size:12px;line-height:16px;color:#fff;text-shadow:0 0 2px #000}
.kv{margin-top:6px}.kv>span:first-child{color:#8a8f9c;margin-right:6px}
small{color:#8a8f9c}.gold{color:#e8c060}
details{margin-top:6px}summary{cursor:pointer;color:#a9b0c0}
ul{margin:4px 0 0;padding-left:18px;background:#181a20;border-radius:6px;padding:6px 6px 6px 22px}
.score{margin-top:8px;border-top:1px solid #2c303a;padding-top:6px}
.offline{color:#ff7b7b;font-weight:700;margin:6px 0}.err{color:#ff9b9b;font-size:12px;margin-top:6px;word-break:break-all}
.party-info{color:#8a8f9c;font-size:13px;margin:-4px 0 8px}
"""


def render_html(data, ts, interval):
    oks = [d for d in data.values() if d["ok"]]
    total_money = sum(d["money"] for d in oks)
    avg_lvl = sum((d["status"] or {}).get("level_num", 0) for d in oks) / len(oks) if oks else 0
    stats = [("最后更新", ts), ("在线", f"{len(oks)}/{len(data)}"), ("总金钱", money_fmt(total_money)),
             ("平均等级", f"{avg_lvl:.2f}")]
    summ = "".join(f'<div class="stat"><small>{k}</small><b>{esc(v)}</b></div>' for k, v in stats)
    scores = "".join(f'<div class="stat"><small style="color:{CLASS_COLOR[d["class"]]}">{esc(d["name"])} 评分</small>'
                     f'<b>{d["score"]:,}</b></div>' for d in data.values() if d["ok"])
    body = []
    for pname, leader, members in PARTIES:
        ld = data.get(leader)
        pt = (ld or {}).get("party") or {}
        info = (f'队长 {esc(pt.get("leader"))} · 拾取 {LOOT_ZH.get(pt.get("loot_method"), pt.get("loot_method"))}'
                if pt.get("in_party") else "队伍信息不可用")
        body.append(f'<h2>{pname}（{" / ".join(AGENTS[m][0] for m in members)}）</h2>'
                    f'<div class="party-info">{info}</div><div class="grid">'
                    + "".join(card(data[m], leader) for m in members if m in data) + "</div>")
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="{interval}"><title>WoW 观察面板</title><style>{CSS}</style></head>
<body><h1>WoW 代理观察面板</h1><div class="summary">{summ}</div><div class="summary">{scores}</div>
{"".join(body)}
<script>
document.querySelectorAll('details').forEach(function(d,i){{
  var k='wowdash-open-'+i; try{{ if(sessionStorage.getItem(k)==='1') d.open=true; }}catch(e){{}}
  d.addEventListener('toggle',function(){{ try{{ sessionStorage.setItem(k,d.open?'1':'0'); }}catch(e){{}} }});
}});
</script>
<p><small>每 {interval} 秒自动刷新 · 只读数据（status/party/inventory/equipment/quest_log/item_info）</small></p>
</body></html>"""


def text_table(data, ts):
    hdr = f"{'#':<2} {'名字':<13}{'职业':<8}{'Lv':>3} {'XP':>10} {'HP':>5} {'能量':>10} {'状态':<10}{'区域':<18}{'背包':>6} {'金钱':>12} {'评分':>8}"
    lines = [f"=== WoW 观察面板 {ts} ===", hdr]
    for d in data.values():
        if not d["ok"]:
            lines.append(f"{d['n']:<2} {d['name']:<13}{d['class']:<8} OFFLINE/ERR {d['errors'][:1]}")
            continue
        st = d["status"] or {}
        xp = st.get("xp") or {}
        pw = st.get("power") or {}
        inv = d.get("inventory") or {}
        life = (st.get("life") or {}).get("state", "?") + ("+战斗" if st.get("combat") else "")
        lines.append(f"{d['n']:<2} {d['name']:<13}{d['class']:<8}{st.get('level_num', 0):>3} "
                     f"{str(xp.get('cur', 0)) + '/' + str(xp.get('next', 0)):>10} {st.get('hp_pct', 0):>4}% "
                     f"{pw.get('type', '?')[:1]}{str(pw.get('cur', 0)) + '/' + str(pw.get('max', 0)):>9} "
                     f"{life:<10}{str(st.get('zone', '?'))[:17]:<18}"
                     f"{str(inv.get('slots_used', 0)) + '/' + str(inv.get('slots_total', 0)):>6} "
                     f"{money_fmt(d['money']):>12} {d['score']:>8.0f}")
    return "\n".join(lines)


def atomic_write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


RATE = {}   # n -> running totals since the poller started


def update_rates(data):
    """Hourly XP and gold gained, measured over this poller's session (positive gains only)."""
    now = time.time()
    for n, d in data.items():
        if not d.get("ok"):
            continue
        st = d.get("status") or {}
        xp = st.get("xp") or {}
        lvl, cur, nxt = st.get("level_num") or 0, xp.get("cur") or 0, xp.get("next") or 0
        money = d.get("money") or 0
        r = RATE.setdefault(n, {"t0": now, "xp": 0, "gold": 0, "prev": None})
        p = r["prev"]
        if p:
            if lvl > p["lvl"]:      # leveled up: finish the old bar, then the new progress
                dxp = max(0, p["nxt"] - p["cur"]) + cur
            else:
                dxp = cur - p["cur"]
            r["xp"] += max(0, dxp)
            r["gold"] += max(0, money - p["money"])
        r["prev"] = {"lvl": lvl, "cur": cur, "nxt": nxt, "money": money}
        elapsed = now - r["t0"]
        if elapsed >= 120:
            d["xph"] = round(r["xp"] * 3600 / elapsed)
            d["gph"] = round(r["gold"] * 3600 / elapsed)


# ---------------- icons (local MPQ/DB extraction in the dashboard venv) ----------------
ICON_MAP_FILE = os.path.join(HERE, "assets", "icon_map.json")
VENV_PY = os.path.join(HERE, ".venv", "bin", "python")
_icon_tried = set()


def ensure_icons(data):
    """Run icons.py (local files only) for item ids we have not mapped yet."""
    try:
        known = set(json.load(open(ICON_MAP_FILE)))
    except Exception:  # noqa: BLE001
        known = set()
    ids = set()
    for d in data.values():
        for it in (d.get("inventory") or {}).get("items") or []:
            ids.add(it.get("id"))
        eq = d.get("equipment") or {}
        for it in (eq.get("slots") or {}).values():
            ids.add((it or {}).get("id"))
        for b in eq.get("bags") or []:
            ids.add((b or {}).get("id"))
    new = sorted(str(i) for i in ids if i and str(i) not in known and i not in _icon_tried)
    if not new or not os.path.exists(VENV_PY):
        return
    _icon_tried.update(int(i) for i in new)
    try:
        subprocess.run([VENV_PY, "-I", os.path.join(HERE, "icons.py"), *new], timeout=120,
                       capture_output=True, cwd=HERE)
    except Exception as e:  # noqa: BLE001
        print(f"icons: {e}", file=sys.stderr, flush=True)


_spell_tried = set()


def ensure_spell_icons(data):
    """Buff icons: run spell_icons.py (local files only) for aura spell ids not seen before."""
    ids = set()
    for d in data.values():
        for a in ((d.get("status") or {}).get("auras") or []):
            if isinstance(a, dict) and a.get("spell_id"):
                ids.add(a["spell_id"])
    new = sorted(str(i) for i in ids if i not in _spell_tried)
    if not new or not os.path.exists(VENV_PY):
        return
    _spell_tried.update(int(i) for i in new)
    try:
        subprocess.run([VENV_PY, "-I", os.path.join(HERE, "spell_icons.py"), *new], timeout=120,
                       capture_output=True, cwd=HERE)
    except Exception as e:  # noqa: BLE001
        print(f"spell icons: {e}", file=sys.stderr, flush=True)


def cycle_once(cycle, interval):
    data = poll_all(cycle)
    try:
        ensure_spell_icons(data)
    except Exception as e:  # noqa: BLE001
        print(f"spell icons: {e}", file=sys.stderr, flush=True)
    update_rates(data)
    ensure_icons(data)
    # 游戏服务器可达性 + 版本：server_info 每轮都查（只到适配器，开销小）；main 版本由 serverver 后台拉
    import serverver
    sv, sv_err = None, None
    try:
        sv = (call(1, "server_info") or {}).get("api_version")
    except Exception as e:  # noqa: BLE001
        sv_err = f"{type(e).__name__}: {str(e)[:150]}"
        print(f"server_info: {sv_err}", file=sys.stderr, flush=True)
    serverver.note_server(sv, sv_err)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state = {"updated": ts, "agents": data}  # contains no tokens
    atomic_write(os.path.join(HERE, "state.json"), json.dumps(state, ensure_ascii=False, indent=1))
    import view
    atomic_write(os.path.join(HERE, "index.html"), view.render(data, ts, interval))
    save_cache()
    print(text_table(data, ts), flush=True)


def main():
    ap = argparse.ArgumentParser(description="WoW agent observer dashboard (read-only, no server)")
    ap.add_argument("--once", action="store_true", help="single refresh then exit")
    ap.add_argument("--interval", type=int, default=INTERVAL)
    a = ap.parse_args()
    cycle = 0
    while True:
        t0 = time.time()
        try:
            cycle_once(cycle, a.interval)
        except Exception as e:  # noqa: BLE001
            print(f"[{datetime.now():%H:%M:%S}] cycle error: {e}", file=sys.stderr, flush=True)
        if a.once:
            break
        cycle += 1
        try:
            time.sleep(max(1, a.interval - (time.time() - t0)))
        except KeyboardInterrupt:
            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass

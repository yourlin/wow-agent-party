"""从 wowhead 经典怀旧服中文站（nether.wowhead.com/classic/cn/tooltip）补游戏名称的中文，写进
dashboard/zh_web.json（英文名 → 中文名，按种类分组的缓存在 dashboard/zh_web_cache.json）。

补哪些：
  - 技能：5 个角色技能书和身上光环里的技能 id（本地数据库没有技能中文，全部从 wowhead 取）；
  - 任务 / 物品 / 怪物：看板数据里出现过、但 zh_names.json（本地 locales）里没有中文的名字，
    英文名先在 data/classic.db 查到 id 再取。
已经取过的 id 不再取；每次请求间隔 0.4 秒，单次最多 MAX 个。只读外网，不写数据库。

用法：python scripts/fetch_wowhead_zh.py [MAX=400]
"""
import json
import os
import re
import sqlite3
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASH = os.path.join(ROOT, "dashboard")
DB = os.path.join(ROOT, "data", "classic.db")
CACHE = os.path.join(DASH, "zh_web_cache.json")
OUT = os.path.join(DASH, "zh_web.json")
URL = "https://nether.wowhead.com/classic/cn/tooltip/{kind}/{id}"
MAX = int(sys.argv[1]) if len(sys.argv) > 1 else 400
CJK = re.compile(r"[\u4e00-\u9fff]")


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def save(p, o):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(p + ".tmp", p)


def page_data():
    try:
        h = open(os.path.join(DASH, "index.html"), encoding="utf-8").read()
    except OSError:
        return {}
    m = re.search(r'<script id="wd-data" type="application/json">(.*?)</script>', h, re.S)
    return json.loads(m.group(1).replace("<\\/", "</")) if m else {}


def wanted():
    """(kind, id, english) to look up."""
    state = load(os.path.join(DASH, "state.json"), {})
    agents = state.get("agents", state) if isinstance(state, dict) else {}
    spells = {}
    for a in (agents.values() if isinstance(agents, dict) else []):
        for s in (a or {}).get("spellbook") or []:
            if isinstance(s, dict) and isinstance(s.get("id"), int):
                spells[s["id"]] = s.get("name")
        st = (a or {}).get("status") or {}
        for au in st.get("auras") or []:
            if isinstance(au, dict) and isinstance(au.get("spell_id"), int):
                spells[au["spell_id"]] = au.get("name")
    out = [("spell", i, n) for i, n in spells.items()]
    # 看板里出现、本地没有中文的英文名：在 classic.db 里按名字找 id
    local = load(os.path.join(DASH, "zh_names.json"), {})
    words = set()
    word = re.compile(r"[A-Za-z0-9'’:\-!.,]+(?: [A-Za-z0-9'’:\-!.,]+)*")

    def walk(o):
        if isinstance(o, str):
            if 2 < len(o) < 600:
                words.add(o)
                words.update(r.rstrip(".,!:") for r in word.findall(o))
        elif isinstance(o, dict):
            [walk(v) for v in o.values()]
        elif isinstance(o, list):
            [walk(v) for v in o]
    walk(page_data())
    miss = {w for w in words if w not in local and len(w) >= 3 and not CJK.search(w) and " " in w or
            (w not in local and len(w) >= 4 and w[:1].isupper() and not CJK.search(w))}
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    for kind, sql in (("quest", "SELECT entry FROM quest_template WHERE Title=?"),
                      ("item", "SELECT entry FROM item_template WHERE name=?"),
                      ("npc", "SELECT entry FROM creature_template WHERE name=?"),
                      ("object", "SELECT entry FROM gameobject_template WHERE name=?")):
        for w in sorted(miss):
            r = con.execute(sql + " LIMIT 1", (w,)).fetchone()
            if r:
                out.append((kind, r[0], w))
    return out


def main():
    cache = load(CACHE, {})
    todo = [(k, i, n) for k, i, n in wanted() if str(i) not in cache.get(k, {})]
    print(f"要查 {len(todo)} 个（本次最多 {MAX}）")
    got = 0
    for k, i, n in todo[:MAX]:
        try:
            req = urllib.request.Request(URL.format(kind=k, id=i), headers={"User-Agent": "wow-agent-party-dashboard"})
            d = json.load(urllib.request.urlopen(req, timeout=15))
            zh = (d.get("name") or "").strip()
        except Exception as ex:   # noqa: BLE001
            print(f"  {k} {i} {n}: {repr(ex)[:60]}")
            zh = None
        if zh is not None:
            cache.setdefault(k, {})[str(i)] = [n, zh]
            got += 1
        time.sleep(0.4)
    save(CACHE, cache)
    out = {}
    for k, rows in cache.items():
        for en, zh in rows.values():
            if en and zh and zh != en and CJK.search(zh):
                out.setdefault(en, zh)
    save(OUT, out)
    print(f"取到 {got} 个；zh_web.json 共 {len(out)} 个英文名")


if __name__ == "__main__":
    main()

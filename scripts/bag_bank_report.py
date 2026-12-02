"""只读：各角色银行占用（bank_memory.json 快照）和背包里各类物品占的格子。"""
import collections
import json
import os
import sqlite3
import sys

BOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot")
sys.path.insert(0, BOT)
import mcp  # noqa: E402

db = sqlite3.connect(os.path.join(BOT, "..", "data", "classic.db"))
bm = json.load(open(os.path.join(BOT, "bank_memory.json")))
names = {1: "Linyeshone", 2: "Linyeshtwo", 3: "Linyeshthree", 4: "Linyeshfour", 5: "Linyeshfive"}
CLS = {0: "消耗品", 1: "容器", 2: "武器", 4: "护甲", 5: "材料", 7: "商品/材料", 9: "配方", 12: "任务", 15: "杂项"}
for n, nm in names.items():
    b = bm.get(nm, {})
    print(f"== {nm} 银行 {len(b.get('items', {}))}/{b.get('capacity')} 格（快照 {b.get('t')}）")
    inv = mcp.Agent(n).call("inventory")
    c, ex = collections.Counter(), collections.defaultdict(list)
    for con in inv["containers"]:
        for it in con["items"]:
            r = db.execute("select class from item_template where entry=?", (it["id"],)).fetchone() or (None,)
            k = CLS.get(r[0], str(r[0]))
            c[k] += 1
            ex[k].append(f"{it['name']}x{it['count']}")
    print(f"   背包 {inv['slots_used']}/{inv['slots_total']}：", dict(c.most_common()))
    for k in ("商品/材料", "杂项", "配方", "护甲", "武器", "消耗品"):
        if ex.get(k):
            print("   ", k, "：", "、".join(ex[k])[:300])

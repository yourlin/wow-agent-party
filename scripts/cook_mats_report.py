"""只读：按新规则估算每人背包里的生肉 / 蛋，哪些存银行（还有烹饪配方用得上）、哪些算垃圾卖掉。"""
import collections
import json
import os
import sys

BOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot")
sys.path.insert(0, BOT)
import brain as B  # noqa: E402
import mcp  # noqa: E402

bm = json.load(open(os.path.join(BOT, "bank_memory.json")))
top = 111     # 队里烹饪最高（Linyeshthree）
B._all_members = lambda: []
B._COOK_USE.clear()
d = B._crafting().data()


def useful(iid):
    return any(not s.startswith("_") and r.get("prof") == "Cooking" and r.get("grey", 0) > top
               and any(int(g[0]) == iid for g in r.get("reagents") or []) for s, r in d.items())


names = {1: "Linyeshone", 2: "Linyeshtwo", 3: "Linyeshthree", 4: "Linyeshfour", 5: "Linyeshfive"}
for n, nm in names.items():
    inv = mcp.Agent(n).call("inventory")
    use, junk = collections.Counter(), collections.Counter()
    for con in inv["containers"]:
        for it in con["items"]:
            if B._cook_raw(it["name"]):
                (use if useful(it["id"]) else junk)[it["name"]] += 1
    b = bm.get(nm, {})
    free = (b.get("capacity") or 0) - (b.get("used") or 0)
    print(f"{nm}: 生肉 {sum(use.values()) + sum(junk.values())} 格；有用 {sum(use.values())} 格（银行空 {free} 格，留 4 格后能存 {max(0, free - 4)}）；"
          f"没用 {sum(junk.values())} 格要卖：{dict(junk)}")

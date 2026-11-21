"""离线看法师现在的裁缝选择：读法师的真实背包、技能和法术书（只读接口），按 crafting.best 排序，
并列出附近卖缺的材料的商人。用法：python3 scripts/sim_tailoring.py [角色编号，默认 5]
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bot"))
import crafting as CR  # noqa: E402
from mcp import Agent  # noqa: E402


class M:
    def __init__(self, n):
        self.a = Agent(n)
        self.n = n

    def bag_items(self):
        inv = self.a.call("inventory")
        return {"items": [i for c in inv.get("containers", []) for i in c.get("items", [])]}


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    m = M(n)
    sk = m.a.call("skills")
    skills = {s["name"]: s["value"] for s in sk.get("skills", [])} if isinstance(sk, dict) else {}
    recipes = CR.known(m)
    have = CR._have(m.bag_items())
    vend = set(CR.data().get("_vendor_items", []))
    print("Tailoring", skills.get("Tailoring"), "布卷", have.get(2996, 0), "亚麻布", have.get(2589, 0), "粗线", have.get(2320, 0))
    print("包里现有材料能做（野外）：")
    for s, sid, r, k, buy in CR.best(recipes, skills, have)[:5]:
        print(f"  {s:.3f}  {r['name']} ×{k}")
    print("站在卖线的商人旁能做：")
    need = set()
    for s, sid, r, k, buy in CR.best(recipes, skills, have, vendor=vend)[:6]:
        print(f"  {s:.3f}  {r['name']} ×{k}  要买 {buy}")
        need |= set(buy)
    st = m.a.call("status")
    p = st["pos"]
    p = (p["x"], p["y"]) if isinstance(p, dict) else tuple(p[:2])
    if need:
        for d, nm in sorted((math.dist(p, (x, y)), nm) for nm, x, y, z in CR.suppliers(st.get("map", 0), sorted(need)))[:3]:
            print(f"  卖 {sorted(need)} 的商人：{nm} {round(d)} 码")


if __name__ == "__main__":
    main()

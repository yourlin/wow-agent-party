"""一次性：用户 2026-11-28「盗贼的这把武器（斩首之剑 Decapitating Sword）可以给圣骑士用」。
盗贼卸下主手剑当面交易给圣骑士，圣骑士装上；盗贼把副手匕首挪到主手，副手补一把 Fisherman Knife。"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot"))
import mcp  # noqa: E402

SWORD, DAGGER, KNIFE = 3740, 2020, 2763
rog, pal = mcp.Agent(3), mcp.Agent(1)


def eq(a):
    e = a.call("equipment")
    s = e.get("slots") or e
    return {k: (v or {}).get("name") for k, v in s.items() if k in ("main_hand", "off_hand")}


print("前：盗贼", eq(rog), "圣骑士", eq(pal))
print("卸主手", rog.call("unequip", slot="main_hand"))
print("卸副手", rog.call("unequip", slot="off_hand"))
time.sleep(1)
print("匕首上主手", rog.call("equip", item="Hollowfang Blade"))
time.sleep(1)
print("副手补小刀", rog.call("equip", item="Fisherman Knife"))
time.sleep(1)

look_r = rog.call("look", limit=30)
ents = look_r.get("entities", look_r) if isinstance(look_r, dict) else look_r
pid = next(e["id"] for e in ents if e.get("name") == "Linyeshone")
look_p = pal.call("look", limit=30)
ents = look_p.get("entities", look_p) if isinstance(look_p, dict) else look_p
rid = next(e["id"] for e in ents if e.get("name") == "Linyeshthree")
rog.call("interact", target=pid)
time.sleep(1)
pal.call("interact", target=rid)
for _ in range(6):
    time.sleep(1)
    if rog.call("trade_status").get("window_open"):
        break
print("放剑", rog.call("trade_offer_item", item=SWORD))
time.sleep(1.5)
rog.call("trade_accept")
time.sleep(0.5)
pal.call("trade_accept")
time.sleep(2)
st = rog.call("trade_status")
if st.get("trading"):
    rog.call("trade_cancel")
    print("交易没成，已取消", st)
else:
    print("交易完成")
    time.sleep(1)
    print("圣骑士装剑", pal.call("equip", item="Decapitating Sword"))
time.sleep(1)
print("后：盗贼", eq(rog), "圣骑士", eq(pal))

"""离线模拟法师近身应对（tactics.mage_close_defense）的出手顺序，不连服务器。
用法：python3 scripts/sim_mage_nova.py
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bot"))
import tactics as T  # noqa: E402


class A:
    def __init__(self, calls, jump_ok):
        self.calls, self.jump_ok = calls, jump_ok

    def call(self, tool, **kw):
        self.calls.append((tool, kw))
        if tool == "jump" and not self.jump_ok:
            return {"error": "unknown tool: jump"}
        return {"ok": True}


def run(jump_ok, hist=None):
    class M:
        pass
    m = M()
    m.cls, m.name, m.pos = "mage", "Linyeshfive", (0, 0, 0)
    m._cd = {}
    if hist:
        m._cc_hist = hist
    known = {"Polymorph": {"cooldown_ms": 0}, "Frost Nova": {"cooldown_ms": 25000}, "Fire Blast": {"cooldown_ms": 8000}}
    m.spell = known.get
    calls = []
    m.cast = lambda n, t=None: calls.append(("cast", n, t)) or True
    m.a = A(calls, jump_ok)
    T._JUMP.update(ok=None, t=0)
    ents = [{"id": "1", "name": "Defias Thug", "alive": True, "kind": "creature", "reaction": "hostile",
             "distance": 3, "pos": [2, 0, 0], "target": {"name": "Linyeshfive"}}]
    T.mage_close_defense(m, None, "1" if not hist else "9", ents, {})
    return calls


T.log = lambda a, *s: print("  LOG", *s)
T.time.sleep = lambda s: None
for title, kw in (("有跳跃接口", {"jump_ok": True}), ("没有跳跃接口", {"jump_ok": False}),
                  ("脱离控制走过来（能变羊）", {"jump_ok": True, "hist": {"1": time.time() - 10}})):
    print(title)
    for c in run(**kw):
        print("   ", c)

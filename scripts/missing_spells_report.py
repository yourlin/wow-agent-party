"""只读：按 brain.missing_spells 的规则列出每个角色现在缺的职业技能。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot"))
import brain as B  # noqa: E402
import mcp  # noqa: E402

CLS = {1: "paladin", 2: "warrior", 3: "rogue", 4: "priest", 5: "mage"}


class X:
    def __init__(self, n):
        self.a = mcp.Agent(n)
        self.cls = CLS[n]
        self.name = {1: "Linyeshone", 2: "Linyeshtwo", 3: "Linyeshthree", 4: "Linyeshfour", 5: "Linyeshfive"}[n]
        s = self.a.call("status")
        self.level = int(str(s.get("level")).split()[1]) if "level" in str(s.get("level")) else s.get("level")
        self.st = {"level_num": self.level}
        self._sp = self.a.call("spellbook").get("spells", [])

    def spells(self):
        return self._sp


for n in range(1, 6):
    x = X(n)
    try:
        ms = B.missing_spells(x)
    except Exception as ex:   # noqa: BLE001
        ms = repr(ex)
    print(x.name, x.cls, x.level, "缺：", [m[2] for m in ms] if isinstance(ms, list) else ms)

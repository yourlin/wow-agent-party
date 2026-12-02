"""拆分阶段 3-5：brain.py 里每个「已搬到 domains/...」的转发函数都指向领域模块里同名的函数，
而且领域模块里没有遗漏的 brain 名字（运行时才会暴露的 AttributeError）。"""
import ast
import os
import re
import sys
import unittest

BOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BOT)


class ForwarderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import brain  # noqa: F401
        cls.brain = sys.modules["brain"]
        with open(os.path.join(BOT, "brain.py")) as f:
            cls.src = f.read()
        cls.pairs = re.findall(r"def (\w+)\(\*a, \*\*k\):  # 已搬到 (domains/[\w/]+)\.py", cls.src)

    def test_every_forwarder_has_a_target(self):
        self.assertGreater(len(self.pairs), 300)
        for name, mod in self.pairs:
            m = sys.modules[mod.replace("/", ".")]
            self.assertTrue(callable(getattr(m, name, None)), f"{mod}: {name}")

    def test_every_B_name_exists_in_brain(self):
        """领域模块里所有 _B.xxx 在 brain 里都有（漏一个就是运行时 AttributeError）。"""
        missing = []
        for name, mod in set((None, m) for _, m in self.pairs):
            path = os.path.join(BOT, mod + ".py")
            with open(path) as f:
                tree = ast.parse(f.read())
            for x in ast.walk(tree):
                if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == "_B" \
                        and isinstance(x.ctx, ast.Load) and not hasattr(self.brain, x.attr):
                    missing.append(f"{mod}:{x.lineno} _B.{x.attr}")
        self.assertEqual(missing, [])

    def test_every_method_forwarder_has_a_target(self):
        """Party 类里「已搬到 domains/... 的 Party_x」的转发方法都指向领域模块里的 Party_x。"""
        pairs = re.findall(r"def (\w+)\(self, \*a, \*\*k\):  # 已搬到 (domains/[\w/]+)\.py 的 (\w+)（", self.src)
        self.assertGreaterEqual(len(pairs), 18)
        for name, mod, target in pairs:
            m = sys.modules[mod.replace("/", ".")]
            self.assertTrue(callable(getattr(m, target, None)), f"{mod}: {target}")
            self.assertTrue(callable(getattr(self.brain.Party, name, None)), name)

    def test_forwarder_calls_through(self):
        from domains.movement import travel
        self.assertEqual(self.brain.eta_txt(125)[:8], travel.eta_txt(125)[:8])   # eta_txt(码数)：转发和本体结果一致
        self.assertTrue(self.brain.eta_txt(125).startswith("预计"))


if __name__ == "__main__":
    unittest.main()

"""P976：副本（map 36）里个人撤退（P357 背离 / P515 队员分支 / P685 / P449）一律不走，不设 _no_attack_until。
运行：cd bot && PY -m unittest tests.test_survival_p976"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import brain  # noqa: E402
from domains.survival import death_retreat as DR  # noqa: E402


class FakeAgent:
    n = 99

    def __init__(self):
        self.calls = []
        self._no_attack_until = 0

    def call(self, op, **kw):
        self.calls.append((op, kw))
        return "OK"


class FakeMember:
    def __init__(self, map_id):
        self.a = FakeAgent()
        self.map = map_id
        self.name = "test"
        self.level = 20
        self.pos = (0.0, 0.0, 0.0)
        self.st = {"hp_pct": 40}


class P976Test(unittest.TestCase):
    def test_dungeon_no_retreat(self):
        m = FakeMember(36)
        att = [{"id": 1, "pos": (5.0, 0.0, 0.0)}, {"id": 2, "pos": (0.0, 5.0, 0.0)}]
        self.assertTrue(brain._p966_in_dungeon(m))

        class Party:
            leader = None
        self.assertFalse(DR._p357_back_off(m, Party(), att, (0, 0.0, 0.0)))
        self.assertFalse(DR._p515_power_escape(m, Party(), att))
        self.assertFalse(DR._p449_camp_escape(m, Party(), att))
        self.assertEqual(m.a.calls, [])
        self.assertEqual(m.a._no_attack_until, 0)


if __name__ == "__main__":
    unittest.main()

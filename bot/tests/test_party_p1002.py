"""P1002：落单者判「原地打」时喊人；坦克（非队长）读到喊人直接过去；日志带全队最近队友。
运行：cd bot && PY -m unittest tests.test_party_p1002"""
import os
import sys
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests._patch import patch_fn  # noqa: E402  函数搬进领域模块后要连领域模块一起替换
import brain  # noqa: E402
from domains.party import regroup as RG  # noqa: E402


class A:
    n = 1

    def __init__(self):
        self.calls = []

    def call(self, op, **kw):
        self.calls.append(op)


def mem(name, pos, cls="mage", hp=100, combat=False, lvl=25):
    m = types.SimpleNamespace(name=name, pos=pos, cls=cls, level=lvl, map=0, a=A(), _following=False)
    m.st = {"hp_pct": hp, "combat": combat, "life": {"state": "alive"}, "pos": {"x": pos[0], "y": pos[1], "z": pos[2]}}
    return m


class P1002Test(unittest.TestCase):
    def setUp(self):
        self.leader = mem("L", (-3585, -1964, 0))
        self.caller = mem("C", (-3246, -2127, 0))
        self.tank = mem("T", (-3246, -1850, 0), cls="warrior")
        self.party = types.SimpleNamespace(members=[self.leader, self.caller, self.tank], leader=self.leader)

    def call(self):
        self.party._help_call = {"name": "C", "pos": (-3246, -2127, 0), "t": time.time(), "d": 277, "logged": False}

    def test_nearest_counts_whole_party(self):
        self.assertIn("T", RG._p1002_nearest(self.caller, self.party))

    def test_tank_goes(self):
        self.call()
        with patch_fn("goto") as g:
            self.assertTrue(RG._p1002_help_tank(self.tank, self.party))
        self.assertTrue(g.called)

    def test_tank_in_combat_or_hurt_stays(self):
        self.call()
        self.tank.st["hp_pct"] = 50
        self.assertFalse(RG._p1002_help_tank(self.tank, self.party))

    def test_leader_and_caller_do_not_use_tank_path(self):
        self.call()
        self.assertFalse(RG._p1002_help_tank(self.leader, self.party))
        self.assertFalse(RG._p1002_help_tank(self.caller, self.party))

    def test_too_far_not_going(self):
        self.call()
        self.tank.pos = (-3246 + 480, -2127, 0)
        self.party._help_call["t"] = time.time() - 55      # 只剩 5 秒，480 码走不到
        with patch_fn("goto") as g:
            self.assertFalse(RG._p1002_help_tank(self.tank, self.party))
        self.assertFalse(g.called)


if __name__ == "__main__":
    unittest.main()

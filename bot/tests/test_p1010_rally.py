"""P1010：冲入口前先集合（dungeon._p1010_*）+ 队员侧汇合（regroup._p1010_member_rally）。
运行：cd bot && PY -m pytest tests/test_p1010_rally.py"""
import math
import os
import sys
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests._patch import patch_fn  # noqa: E402  函数搬进领域模块后要连领域模块一起替换
import brain  # noqa: E402
import dungeon as DG  # noqa: E402
from domains.party import regroup as RG  # noqa: E402

EP = (-11108.0, 1503.0, 40.0)


class A:
    n = 1

    def __init__(self):
        self.calls = []

    def call(self, op, **kw):
        self.calls.append((op, kw))


def mem(name, pos, state="alive", map_=0):
    m = types.SimpleNamespace(name=name, pos=pos, cls="mage", level=24, map=map_, a=A(), _following=False)
    m.st = {"hp_pct": 100, "combat": False, "life": {"state": state}, "pos": {"x": pos[0], "y": pos[1], "z": pos[2]}}
    return m


def party_of(*ms):
    p = types.SimpleNamespace(members=list(ms), leader=ms[0], gathered=[])
    p.gather = lambda pt, tol=5: p.gathered.append(pt)
    return p


class RallyTest(unittest.TestCase):
    def setUp(self):
        DG._JOIN.clear()
        self.L = mem("L", (-11000.0, 1500.0, 40.0))             # 离入口 ~108 码
        self.far = mem("F", (-10000.0, 1500.0, 40.0))           # 离队长 1000 码
        self.dead = mem("D", (-9000.0, 1500.0, 40.0), state="dead")
        self.sick = mem("S", (-9500.0, 1500.0, 40.0))
        self.sick._post_res = True
        self.p = party_of(self.L, self.far, self.dead, self.sick)
        self.pats = [patch_fn("_in_camp_zone", return_value=False),
                     patch_fn("res_sick_left", return_value=0),
                     mock.patch.object(DG.time, "sleep")]
        [x.start() for x in self.pats]

    def tearDown(self):
        [x.stop() for x in self.pats]
        DG._JOIN.clear()

    def test_lag_skips_dead_and_sick(self):
        lag = DG._p1010_lag(self.L, self.p)
        self.assertEqual([x.name for x, _ in lag], ["F"])

    def test_rally_point_outside_camp_and_avoids_zones(self):
        pt = DG._p1010_rally_point(self.L, EP)
        self.assertGreaterEqual(math.dist(pt[:2], EP[:2]), 350)
        pt2 = DG._p1010_rally_point(self.L, EP, ok=lambda q: math.dist(q[:2], pt[:2]) > 100)
        self.assertGreater(math.dist(pt2[:2], pt[:2]), 100)
        self.assertIsNone(DG._p1010_rally_point(self.L, EP, ok=lambda q: False))

    def test_rally_gathers_then_times_out(self):
        self.assertTrue(DG._p1010_rally(self.L, self.p, EP, 108))
        self.assertEqual(len(self.p.gathered), 1)
        self.assertGreaterEqual(math.dist(self.p.gathered[0][:2], EP[:2]), 350)
        self.assertIsNotNone(self.p._p1010_rally)
        DG._JOIN["p1010_t0"] = time.time() - DG.P1010_RALLY_S - 1       # 超时：照原逻辑出发
        self.assertFalse(DG._p1010_rally(self.L, self.p, EP, 108))
        self.assertFalse(DG._p1010_rally(self.L, self.p, EP, 108))      # 600 秒内不再集合，不会无限推迟

    def test_rally_done_when_all_close(self):
        DG._p1010_rally(self.L, self.p, EP, 108)
        self.far.pos = (-10990.0, 1500.0, 40.0)
        self.far.st["pos"]["x"] = -10990.0
        self.assertFalse(DG._p1010_rally(self.L, self.p, EP, 108))
        self.assertIn("p1010_done", DG._JOIN)

    def test_no_rally_when_under_attack(self):
        self.far.st["attacker_details"] = [{"id": 1}]
        self.assertFalse(DG._p1010_rally(self.L, self.p, EP, 108))
        self.assertEqual(self.p.gathered, [])


class MemberTest(unittest.TestCase):
    def setUp(self):
        self.L = mem("L", (-11000.0, 1500.0, 40.0))
        self.me = mem("M", (-10000.0, 1500.0, 40.0))
        self.p = party_of(self.L, self.me, mem("X", (-10010.0, 1500.0, 40.0)))
        self.p._p1010_rally = ((-10800.0, 1800.0, 40.0), time.time())
        self.pats = [mock.patch.object(RG._B, "goto"), mock.patch.object(RG._B, "log_every")]
        self.g = self.pats[0].start()
        self.pats[1].start()

    def tearDown(self):
        [x.stop() for x in self.pats]

    def test_far_alone_goes_to_rally(self):
        self.p.members[2].st["pos"]["x"] = -9000.0
        self.p.members[2].pos = (-9000.0, 1500.0, 40.0)
        d = RG._B.dist(self.me.pos, EP)
        self.assertTrue(RG._p1010_member_rally(self.me, self.p, self.me.st, EP, d))
        self.assertTrue(self.g.called)

    def test_mates_near_keeps_dash(self):
        d = RG._B.dist(self.me.pos, EP)
        self.assertFalse(RG._p1010_member_rally(self.me, self.p, self.me.st, EP, d))

    def test_within_250_keeps_p973(self):
        self.p.members[2].st["pos"]["x"] = -9000.0
        self.assertFalse(RG._p1010_member_rally(self.me, self.p, self.me.st, EP, 200))

    def test_time_cap(self):
        self.p.members[2].st["pos"]["x"] = -9000.0
        self.me.a._p1010_t0 = time.time() - RG.P1010_MEMBER_S - 5
        self.assertFalse(RG._p1010_member_rally(self.me, self.p, self.me.st, EP, 900))


if __name__ == "__main__":
    unittest.main()

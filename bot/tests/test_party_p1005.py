"""P1005：等人顺手打开怪前四条硬拦；撤退令下战斗循环退出；撤退点 10 秒内不改选。
运行：cd bot && PY -m unittest tests.test_party_p1005"""
import os
import sys
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests._patch import patch_fn  # noqa: E402  函数搬进领域模块后要连领域模块一起替换
import brain  # noqa: E402
import tactics as T  # noqa: E402
from domains.party import regroup as RG  # noqa: E402


class A:
    n = 1

    def __init__(self):
        self.calls = []

    def call(self, op, **kw):
        self.calls.append(op)


def mem(name, pos, cls="mage", lvl=24):
    m = types.SimpleNamespace(name=name, pos=pos, cls=cls, level=lvl, map=0, a=A(), _following=False)
    m.st = {"hp_pct": 100, "combat": False, "life": {"state": "alive"}, "pos": {"x": pos[0], "y": pos[1], "z": pos[2]}}
    return m


MOB = {"id": 1, "name": "Dragonmaw Raider", "level": 24, "pos": [-3391.0, -2432.0, 50.0], "distance": 60}


class HuntBlockTest(unittest.TestCase):
    def setUp(self):
        self.leader = mem("L", (-3300, -2400, 0))
        self.b = mem("B", (-3310, -2400, 0))
        self.party = types.SimpleNamespace(members=[self.leader, self.b], leader=self.leader, _strong_spots=[])
        self.pats = [patch_fn("_recent_deaths_near", return_value=0),
                     patch_fn("_overcap_near", return_value=[]),
                     patch_fn("_p664_freeze_zones", return_value=[])]
        for p in self.pats:
            p.start()
            self.addCleanup(p.stop)

    def test_clean_allows(self):
        self.assertIsNone(RG._p1005_hunt_block(self.leader, self.party, MOB))

    def test_far_straggler_blocks(self):
        self.b.st["pos"] = {"x": -3300 + 809, "y": -2400, "z": 0}
        self.assertIn("离队长", RG._p1005_hunt_block(self.leader, self.party, MOB))

    def test_recent_deaths_block(self):
        with patch_fn("_recent_deaths_near", return_value=2):
            self.assertIn("已死 2 人次", RG._p1005_hunt_block(self.leader, self.party, MOB))

    def test_high_spawn_blocks(self):
        with patch_fn("_overcap_near", return_value=[("Skeleton", 29)]):
            self.assertIn("高 ≥3 级", RG._p1005_hunt_block(self.leader, self.party, MOB))

    def test_high_level_target_blocks(self):
        mob = dict(MOB, level=27)
        self.assertIn("高 ≥3 级", RG._p1005_hunt_block(self.leader, self.party, mob))

    def test_strong_spot_blocks(self):
        self.party._strong_spots = [((-3378.0, -2420.0), time.time() + 600)]
        self.assertIn("出没点", RG._p1005_hunt_block(self.leader, self.party, MOB))

    def test_freeze_zone_blocks(self):
        with patch_fn("_p664_freeze_zones", return_value=[((-3420.0, -2400.0), 95.0)]):
            self.assertIn("冻结圈", RG._p1005_hunt_block(self.leader, self.party, MOB))

    def test_wait_group_hunt_does_not_fight_when_blocked(self):
        c = mem("C", (-3295, -2400, 0))
        self.party.members.append(c)
        self.leader.fight = mock.Mock()
        with patch_fn("_opp_target", return_value=(MOB, "t")), \
                patch_fn("_recent_deaths_near", return_value=3):
            self.assertFalse(RG._wait_group_hunt(self.leader, self.party, any_mob=True))
        self.leader.fight.assert_not_called()


class RetreatBailTest(unittest.TestCase):
    def setUp(self):
        self.leader = mem("L", (-3300, -2400, 0))
        self.w = mem("W", (-3390, -2430, 0), cls="warrior")
        self.party = types.SimpleNamespace(members=[self.leader, self.w], leader=self.leader)
        now = time.time()
        self.party._retreat = (now + 25, -3653.0, -2384.0, 0, "围攻")
        self.w.a._no_attack_until = now + 25
        for fn in ("_p963_alone_inside", "_p966_in_dungeon", "_p969_no_follow"):
            p = mock.patch.object(brain, fn, return_value=False)
            p.start()
            self.addCleanup(p.stop)

    def test_bails_when_retreat_active(self):
        self.assertTrue(T.p1005_retreat_bail(self.w, self.party, {}))

    def test_leader_never_bails(self):
        self.assertFalse(T.p1005_retreat_bail(self.leader, self.party, {}))

    def test_expired_order_does_not_bail(self):
        self.party._retreat = (time.time() - 1, -3653.0, -2384.0, 0, "围攻")
        self.assertFalse(T.p1005_retreat_bail(self.w, self.party, {}))

    def test_cancelled_order_does_not_bail(self):
        self.w.a._no_attack_until = 0
        self.assertFalse(T.p1005_retreat_bail(self.w, self.party, {}))

    def test_arrived_does_not_bail(self):
        self.w.pos = (-3650, -2384, 0)
        self.assertFalse(T.p1005_retreat_bail(self.w, self.party, {}))

    def test_p576_hold_does_not_bail(self):
        self.w._p576_last, self.w._p576_t = "hold", time.time()
        self.assertFalse(T.p1005_retreat_bail(self.w, self.party, {}))


if __name__ == "__main__":
    unittest.main()

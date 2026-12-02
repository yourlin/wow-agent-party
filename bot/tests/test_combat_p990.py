"""P990：P557 协助放行要「赶得到」：被打者血 <50%、围攻 ≥2 只、离协助者 >ASSIST_FAR_R 码不放行；近处 / 血量够照旧放行。
运行：cd bot && PY -m unittest tests.test_combat_p990"""
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests._patch import patch_fn  # noqa: E402  函数搬进领域模块后要连领域模块一起替换
import brain  # noqa: E402
from domains.combat import hunting as HU  # noqa: E402


class A:
    n = 1

    def call(self, *a, **k):
        pass


def mem(name, pos, hp=100, combat=False, atts=None):
    m = types.SimpleNamespace(name=name, pos=pos, map=0, a=A(), cls="warrior")
    m.st = {"hp_pct": hp, "combat": combat, "life": {"state": "alive"},
            "pos": {"x": pos[0], "y": pos[1], "z": pos[2]}, "attacker_details": atts or []}
    return m


class P990Test(unittest.TestCase):
    def run_pinned(self, dist_m, hp, n_att):
        me = mem("me", (0, 0, 0))
        atts = [{"id": i, "distance": 5, "pos": (dist_m, 0, 0)} for i in range(n_att)]
        hurt = mem("hurt", (dist_m, 0, 0), hp=hp, combat=True, atts=atts)
        party = types.SimpleNamespace(members=[me, hurt], leader=me)
        pa = {"act": "go", "mobs": atts, "now": 99.0, "txt": "t"}
        with patch_fn("_seen_ents", return_value=[]), \
                patch_fn("_strong_mob", return_value=False), \
                mock.patch.object(brain._power, "assess", return_value=pa), \
                patch_fn("_camp_hot", return_value=0), \
                patch_fn("_in_camp_zone", return_value=False):
            return HU._p557_mate_pinned(me, party)

    def test_far_low_hp_pack_not_released(self):
        self.assertFalse(self.run_pinned(150, 30, 3))

    def test_near_released(self):
        self.assertTrue(self.run_pinned(40, 30, 3))

    def test_healthy_far_released(self):
        self.assertTrue(self.run_pinned(150, 80, 3))

    def test_single_attacker_far_released(self):
        self.assertTrue(self.run_pinned(150, 30, 1))


if __name__ == "__main__":
    unittest.main()

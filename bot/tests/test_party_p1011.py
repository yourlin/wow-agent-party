"""P1011：外面的人先冲到入口再 enter_dungeon；副本里的队长不按跨图距离等外面的人（P575 / P798 / [等人]）。
运行：cd bot && PY -m unittest tests.test_party_p1011"""
import os
import sys
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests._patch import patch_fn  # noqa: E402  函数搬进领域模块后要连领域模块一起替换
import brain  # noqa: E402
import dungeon  # noqa: E402
import watch  # noqa: E402
from domains.combat import hunting as HU  # noqa: E402
from domains.party import regroup as RG  # noqa: E402

ENT = (-11208.7, 1673.5, 24.6)


class A:
    n = 3

    def __init__(self):
        self.calls = []

    def call(self, op, **kw):
        self.calls.append(op)
        return {}


def mem(name, pos, mp=0):
    m = types.SimpleNamespace(name=name, pos=pos, cls="rogue", level=22, a=A(), _following=False)
    m.st = {"hp_pct": 100, "combat": False, "life": {"state": "alive"}, "map": mp,
            "pos": {"x": pos[0], "y": pos[1], "z": pos[2]}}
    m.map = mp
    return m


class EntranceTest(unittest.TestCase):
    def test_deadmines_entrance(self):
        e = RG._p1011_entrance(36)
        self.assertIsNotNone(e)
        self.assertAlmostEqual(e[0], ENT[0], places=1)
        self.assertAlmostEqual(e[1], ENT[1], places=1)

    def test_unknown_map(self):
        self.assertIsNone(RG._p1011_entrance(99999))


class OutsideEnterTest(unittest.TestCase):
    def setUp(self):
        self.ld = mem("L", (-14.0, -368.0, 62.0), mp=36)
        self.party = types.SimpleNamespace(members=[self.ld], leader=self.ld, followers=[])
        for p in (mock.patch.object(RG, "_wait_spot_safe", return_value=False),
                  patch_fn("res_sick_left", return_value=0),
                  mock.patch.object(RG.time, "sleep", return_value=None)):
            p.start()
            self.addCleanup(p.stop)

    def _me(self, pos):
        m = mem("Linyeshthree", pos, mp=0)
        m._ftc = types.SimpleNamespace(leader=self.ld, lp=None)
        m._p977_wait0 = time.time() - 200
        m._p977_seen = time.time()
        self.party.members.append(m)
        return m

    def test_far_from_entrance_dashes_not_enter(self):
        m = self._me((-11100.0, 1493.0, 40.0))      # 15:38 现场：离入口约 210 码
        with mock.patch.object(dungeon, "enter_one") as eo:
            self.assertTrue(RG._ft_rest_regroup(m, self.party))
            eo.assert_not_called()
        dd = self.party._dng_dash
        self.assertGreater(dd[0], time.time())
        self.assertAlmostEqual(dd[1][0], ENT[0], places=1)
        # 冲入口期间不进这个分支，回来时不重新计 180 秒
        m._p977_seen = time.time() - 100
        with mock.patch.object(dungeon, "enter_one"):
            RG._ft_rest_regroup(m, self.party)
        self.assertLess(m._p977_wait0, time.time() - 150)

    def test_near_entrance_calls_enter(self):
        m = self._me((ENT[0] + 20, ENT[1], ENT[2]))
        with mock.patch.object(dungeon, "enter_one", return_value={"ok": True}) as eo:
            self.assertTrue(RG._ft_rest_regroup(m, self.party))
            eo.assert_called_once()
        self.assertIsNone(self.party.__dict__.get("_dng_dash"))

    def test_member_rally_skipped_when_alone_on_map(self):
        m = self._me((-10700.0, 1500.0, 40.0))
        self.party._p1010_rally = ((-10851.0, 1578.0, 40.0), time.time())
        with patch_fn("goto") as g:
            self.assertFalse(RG._p1010_member_rally(m, self.party, m.st, ENT, 600))
            g.assert_not_called()


class CrossMapGateTest(unittest.TestCase):
    def test_p575_ignores_member_on_other_map(self):
        ld = mem("L", (-14.0, -368.0, 62.0), mp=36)
        out = mem("Linyeshthree", (-11100.0, 1493.0, 40.0), mp=0)
        party = types.SimpleNamespace(members=[ld, out], leader=ld)
        e = {"id": 7, "name": "Defias Miner", "pos": [-10.0, -340.0, 62.0]}
        with mock.patch.object(watch, "retreat_source", return_value=None), \
                mock.patch.object(HU, "_seen_ents", return_value=[]), \
                patch_fn("_min_lvl", return_value=20):
            self.assertFalse(HU._p575_gate(ld, party, e))
            out.map = out.st["map"] = 36          # 同图且远：照旧等
            self.assertTrue(HU._p575_gate(ld, party, e))

    def test_xmap_note(self):
        a, b = mem("L", (0, 0, 0), mp=36), mem("B", (0, 0, 0), mp=0)
        self.assertTrue(RG._p1011_xmap_note(a, b, "t"))
        b.map = 36
        self.assertFalse(RG._p1011_xmap_note(a, b, "t"))
        tram = mem("C", (0, 0, 0), mp=369)
        self.assertTrue(RG._p686_xmap(mem("D", (0, 0, 0), mp=0), tram))      # 地铁仍按 P686 等


if __name__ == "__main__":
    unittest.main()

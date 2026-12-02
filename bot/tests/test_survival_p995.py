"""P995：Wetlands (-3150,-1252) 沼泽水道溺水。唯一的上岸驱动 p995_steer、岸点要高出真实水面、学到的水面格子。
运行：cd bot && PY -m unittest tests.test_survival_p995"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lib  # noqa: E402
from domains.survival import water as W  # noqa: E402
from domains.world import zones as Z  # noqa: E402

STUCK = (-3130.0, -1232.0, 5.7)         # 10:52 a5 卡住的位置一带（离 P924 锁的 (-3132,-1221) 12 码）
SURFACE = 7.7                           # 游泳 z 5.7 + 2.0


class FakeAgent:
    n = 99

    def __init__(self):
        self.calls = []

    def call(self, op, **kw):
        self.calls.append((op, kw))
        return "OK queued moveto"


class FakeMember:
    def __init__(self):
        self.a = FakeAgent()
        self.map = 0
        self.name = "test"
        self.st = {}


def swim_st(pos=STUCK, **extra):
    st = {"swimming": True, "map": 0, "hp_pct": 100, "pos": {"x": pos[0], "y": pos[1], "z": pos[2]}}
    st.update(extra)
    return st


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def time(self):
        return self.t

    def sleep(self, s):
        self.t += s


class LearnedWaterTest(unittest.TestCase):
    def setUp(self):
        self._saved = dict(Z.WATER_SEEN)
        self._path = Z._WS_PATH
        Z._WS_PATH = None                  # 不写真实的 water_seen.json
        Z.WATER_SEEN.clear()

    def tearDown(self):
        Z.WATER_SEEN.clear()
        Z.WATER_SEEN.update(self._saved)
        Z._WS_PATH = self._path

    def test_mob_in_unboxed_water(self):
        self.assertIsNone(Z._wet_box(0, STUCK))                     # 这片水道不在任何湖框里
        self.assertFalse(Z.mob_in_water(0, STUCK))                  # 没人游过：照旧不知道
        Z.note_swim(0, STUCK[0], STUCK[1], STUCK[2])
        self.assertAlmostEqual(Z.learned_surface_z(0, STUCK), SURFACE)
        self.assertTrue(Z.mob_in_water(0, STUCK))                   # 水里的 Bluegill
        self.assertFalse(Z.mob_in_water(0, (STUCK[0], STUCK[1], 9.0)))   # 岸上的怪


@unittest.skipIf(lib._nav is None, "namigator 不可用")
class SteerTest(unittest.TestCase):
    def test_land_pick_is_above_real_surface(self):
        m = FakeMember()
        m.st = swim_st()
        sp = W._p995_land_pick(m, m.st["pos"], SURFACE, [])
        self.assertIsNotNone(sp)
        self.assertGreaterEqual(sp[2], SURFACE + W.P995_LAND_UP)    # 原来 _shore_pick 挑的 z6–7 点在水面 7.7 下

    def test_stall_switches_to_straight_swim_then_bans(self):
        m = FakeMember()
        m._p995_zmax = STUCK[2]
        st = swim_st(breath={"remaining_sec": 36, "max_sec": 60})
        m.st = st
        clk = Clock()
        with mock.patch.object(W.time, "time", clk.time), mock.patch.object(W.time, "sleep", clk.sleep):
            for _ in range(6):                                       # 人不动：导航段 4 秒没进展
                self.assertTrue(W.p995_steer(m, st, 60, "test"))
            self.assertEqual(m._p995["stage"], "swim")
            mv = [kw for op, kw in m.a.calls if op == "move_to"]
            self.assertLess(mv[-1]["z"], STUCK[2])                   # 直线游：目标放到游泳高度以下（服务器走 3D 直线）
            for _ in range(6):
                W.p995_steer(m, st, 60, "test")
        self.assertEqual(m._p995_fails, 1)
        self.assertEqual(len(m._p995_ban), 1)

    def test_one_driver_while_locked(self):
        m = FakeMember()
        m._p995_zmax = STUCK[2]
        st = swim_st()
        m.st = st
        clk = Clock()
        with mock.patch.object(W.time, "time", clk.time), mock.patch.object(W.time, "sleep", clk.sleep):
            W.p995_steer(m, st, 60, "test")
            tgt = m._p995["tgt"]
            # P809（水里被打）和 _surf_shore 都走同一个目标，不另选
            st2 = dict(st, hp_pct=50, attacker_details=[{"id": 1, "distance": 3}])
            W.p809_shore_first(m, st2)
            self.assertEqual(m._p995["tgt"], tgt)
            m._breath_seen_t = clk.t
            W._surf_shore(m, st["pos"])
            self.assertEqual(m._p995["tgt"], tgt)

    def test_trail_after_two_fails(self):
        m = FakeMember()
        m._p995_zmax = STUCK[2]
        m._p995_fails = 2
        m._p995_entry = (-3131.0, -1271.0, 8.0)
        m._p995_trail = [(-3131.0, -1265.0, 5.7), (-3130.0, -1250.0, 5.7), (-3130.0, -1240.0, 5.7)]
        st = swim_st()
        m.st = st
        clk = Clock()
        with mock.patch.object(W.time, "time", clk.time), mock.patch.object(W.time, "sleep", clk.sleep):
            W.p995_steer(m, st, 60, "test")
        self.assertEqual(m._p995["kind"], "trail")
        mv = [kw for op, kw in m.a.calls if op == "move_to"]
        self.assertEqual((mv[-1]["x"], mv[-1]["y"]), (-3130.0, -1240.0))   # 先回最近的来路点

    def test_reset_on_land(self):
        m = FakeMember()
        m._p995 = {"t0": 0}
        m._p995_trail = [(1, 2, 3)]
        W.breath_guard(m, {"swimming": False, "pos": {"x": -3140.0, "y": -1210.0, "z": 9.0}})
        self.assertIsNone(m._p995)
        self.assertIsNone(m._p995_trail)


if __name__ == "__main__":
    unittest.main()

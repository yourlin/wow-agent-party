"""survival 领域：呼吸 / 上岸（domains/survival/water.py）和 world 领域的水域区域（domains/world/zones.py）。
场景来自 2026-12-02 Wetlands 水塘事件：四人浮在水面（z 5.7）游了 40 多分钟，旧的游泳计时规则每几秒拽一次「返回岸上」。
运行：cd bot && PY -m unittest discover -s tests -t ."""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lib  # noqa: E402
import tactics as T  # noqa: E402
from domains.survival import rules as R  # noqa: E402
from domains.survival import water as W  # noqa: E402
from domains.world import zones as Z  # noqa: E402

POND = (-3128.0, -1440.0, 5.7)          # Wetlands 水塘里，水面
EVERSTILL = (-9300.0, -2300.0)


class FakeAgent:
    n = 99

    def __init__(self):
        self.calls = []

    def call(self, op, **kw):
        self.calls.append((op, kw))
        return "OK"


class FakeMember:
    def __init__(self):
        self.a = FakeAgent()
        self.map = 0
        self.name = "test"
        self.st = {}


def swim_st(pos=POND, **extra):
    st = {"swimming": True, "map": 0, "hp_pct": 100, "pos": {"x": pos[0], "y": pos[1], "z": pos[2]}}
    st.update(extra)
    return st


BREATH_50 = {"remaining_sec": 30, "max_sec": 60, "state": "draining"}


class ZonesTest(unittest.TestCase):
    def test_pond_has_its_own_surface(self):
        self.assertEqual(Z._wet_box(0, POND), 1)
        self.assertAlmostEqual(Z.wet_surface_z(0, POND), 6.8)
        self.assertTrue(Z.p510_wet_pt(0, *POND))               # 水面 z 5.7：不是陆地
        self.assertFalse(Z.p510_wet_pt(0, POND[0], POND[1], 9))  # 岸 z 9：陆地
        self.assertTrue(Z.mob_in_water(0, POND))
        self.assertFalse(Z.mob_in_water(0, (POND[0], POND[1], 9)))

    def test_everstill_unchanged(self):
        self.assertEqual(Z._wet_box(0, EVERSTILL), 0)
        self.assertEqual(Z.wet_surface_z(0, EVERSTILL), 57.0)
        self.assertTrue(Z.p510_wet_pt(0, EVERSTILL[0], EVERSTILL[1], 55))
        self.assertFalse(Z.p510_wet_pt(0, EVERSTILL[0], EVERSTILL[1], 61))

    def test_outside_any_lake(self):
        self.assertIsNone(Z._wet_box(0, (-5000, 0)))
        self.assertFalse(Z.in_wet_nogo(0, (-5000, 0)))

    def test_wet_ok_circle_lets_shore_points_through(self):
        key = (0, EVERSTILL[0], EVERSTILL[1])
        Z.WET_OK[key] = (30, time.time() + 60)
        try:
            self.assertFalse(Z.in_wet_nogo(0, (EVERSTILL[0], EVERSTILL[1], 59)))   # 圈内岸边放行
            self.assertTrue(Z.in_wet_nogo(0, (EVERSTILL[0], EVERSTILL[1], 50)))    # 圈内水下照旧
        finally:
            Z.WET_OK.pop(key, None)


class TacticsFacadeTest(unittest.TestCase):
    """外部代码照旧写 T.xxx：转发到领域模块，而且是同一个对象（T.WET_OK[...] = ... 要写进 zones）。"""

    def test_names_forward(self):
        self.assertIs(T.breath_guard, W.breath_guard)
        self.assertIs(T.in_wet_nogo, Z.in_wet_nogo)
        self.assertIs(T.WET_OK, Z.WET_OK)
        self.assertEqual(T.BREATH_TRUST, W.BREATH_TRUST)

    def test_unknown_name_still_raises(self):
        with self.assertRaises(AttributeError):
            T.no_such_name_xyz
        self.assertFalse(hasattr(T, "no_such_name_xyz"))


class RulesTest(unittest.TestCase):
    def test_constants_come_from_rules(self):
        self.assertEqual(W.P924_LOCK_S, R.rule_param("P924", "lock_s"))
        self.assertEqual(W.P809_HP, R.rule_param("P809", "hp"))
        self.assertEqual(W.DIVE_RESERVE_S, R.rule_param("DIVE", "reserve_s"))
        self.assertTrue(W.BREATH_TRUST)

    def test_timer_rules_documented_as_off(self):
        for rid in ("P114", "P317", "P840", "P501", "P506", "P753"):
            self.assertFalse(R.enabled(rid), rid)
            self.assertIn("BREATH_TRUST", R.rule(rid).why_off)


class BreathGuardTest(unittest.TestCase):
    def setUp(self):
        self._sleep = W.time.sleep
        W.time.sleep = lambda s: None
        self.m = FakeMember()
        self.m._last_dry = (-3100.0, -1450.0, 9.0)

    def tearDown(self):
        W.time.sleep = self._sleep

    def test_surface_long_swim_does_not_take_over(self):
        st = swim_st()
        self.m.st = st
        self.m._swim_tot0 = (time.time() - 2400, 5.7)          # 已经游了 40 分钟
        self.m._swim_call_t = time.time()
        self.assertFalse(W.breath_guard(self.m, st))
        self.assertEqual(self.m.a.calls, [])

    def test_breath_50_rises_straight_up(self):
        st = swim_st(breath=BREATH_50)
        self.m.st = st
        self.assertTrue(W.breath_guard(self.m, st))
        ops = [c[0] for c in self.m.a.calls]
        self.assertEqual(ops, ["stop_follow", "move_to"])
        mv = self.m.a.calls[-1][1]
        self.assertEqual((mv["x"], mv["y"]), (POND[0], POND[1]))  # 原地往上
        self.assertGreater(mv["z"], POND[2] + 20)

    @unittest.skipIf(lib._nav is None, "namigator 不可用")
    def test_just_surfaced_swims_to_shore_on_the_surface(self):
        self.m.st = swim_st(breath=BREATH_50)
        W.breath_guard(self.m, self.m.st)                       # 先潜过水（记下 _breath_seen_t）
        self.m.a.calls.clear()
        st = swim_st()
        self.m.st = st
        self.assertTrue(W.breath_guard(self.m, st))
        op, kw = self.m.a.calls[-1]
        self.assertEqual(op, "move_to")
        self.assertGreaterEqual(kw["z"], POND[2] + 1.0)           # 终点不低于水面：不会再潜下去

    def test_fatigue_draining_goes_ashore(self):
        st = swim_st(fatigue={"remaining_sec": 20, "max_sec": 60, "state": "draining"})
        self.m.st = st
        self.m._breath_seen_t = 0
        self.assertTrue(W.breath_guard(self.m, st))
        self.assertIn("move_to", [c[0] for c in self.m.a.calls])

    def test_on_land_resets_state(self):
        self.m._surf_tgt = (1, 2, 3, 4, 5)
        st = {"swimming": False, "map": 0, "hp_pct": 100, "pos": {"x": -3100.0, "y": -1450.0, "z": 9.0}}
        self.assertFalse(W.breath_guard(self.m, st))
        self.assertIsNone(self.m._surf_tgt)
        self.assertEqual(self.m._last_dry, (-3100.0, -1450.0, 9.0))


if __name__ == "__main__":
    unittest.main()

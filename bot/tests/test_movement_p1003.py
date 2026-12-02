"""P1003：同一水点反复被防溺水拒绝后的换路 / 放行。运行：cd bot && PY -m unittest tests.test_movement_p1003"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lib  # noqa: E402

HERE = (-3000.0, -1000.0, 10.0)
TARGET = (-4800.0, -1100.0, 10.0)
WD = (-3766.0, -1265.0, -9.0)
SHORT_WET = [{"x": -3755, "y": -1260, "z": 5}, {"x": -3765, "y": -1265, "z": -9}, {"x": -3785, "y": -1265, "z": -9},
             {"x": -3795, "y": -1265, "z": 5}]
LONG_WET = [{"x": -3500, "y": -1260, "z": 5}, {"x": -3600, "y": -1265, "z": -9}, {"x": -3900, "y": -1265, "z": -9},
            {"x": -4000, "y": -1265, "z": 5}]


class FakeAgent:
    n = 98

    def __init__(self, plan_ok=True, **st):
        self.plan_ok = plan_ok
        self._last_status = {"map": 0, "hp_pct": 100}
        self._last_status.update(st)

    def call(self, op, **kw):
        if op != "path_plan":
            return {}
        if not self.plan_ok:
            return {"status": "partial", "checkpoints": []}
        return {"status": "complete", "checkpoints": [{"x": HERE[0], "y": HERE[1], "z": 10}, {"x": kw["x"], "y": kw["y"], "z": 9}]}


def fresh():
    lib._P1003_T.clear()
    lib._P1003_FAIL.clear()
    lib._P1003_DET.clear()


class P1003Test(unittest.TestCase):
    def test_first_two_rejections_unchanged(self):
        fresh()
        a = FakeAgent()
        self.assertIsNone(lib._p1003_water(a, HERE, TARGET, WD, SHORT_WET))
        self.assertIsNone(lib._p1003_water(a, HERE, TARGET, WD, SHORT_WET))

    def test_third_rejection_detours(self):
        fresh()
        a = FakeAgent()
        for _ in range(2):
            lib._p1003_water(a, HERE, TARGET, WD, SHORT_WET)
        r = lib._p1003_water(a, HERE, TARGET, WD, SHORT_WET)
        self.assertEqual(r[0], "via")

    def _third(self, a, cps):
        for _ in range(2):
            lib._p1003_water(a, HERE, TARGET, WD, cps)
        return lib._p1003_water(a, HERE, TARGET, WD, cps)

    def test_swim_when_short_and_breath_ok(self):
        fresh()
        r = self._third(FakeAgent(plan_ok=False), SHORT_WET)
        self.assertEqual(r[0], "swim")

    def test_no_swim_when_breath_low_long_wet_or_attacked(self):
        low = {"remaining_sec": 30, "max_sec": 60}
        for a, cps in ((FakeAgent(False, breath=low), SHORT_WET), (FakeAgent(False), LONG_WET),
                       (FakeAgent(False, attacker_details=[{"id": 1}]), SHORT_WET), (FakeAgent(False, hp_pct=50), SHORT_WET)):
            fresh()
            self.assertIsNone(self._third(a, cps))


if __name__ == "__main__":
    unittest.main()

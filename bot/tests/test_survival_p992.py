"""P992：res_sick_left 只在虚弱光环连续缺失 P992_ABSENT_S 秒后才清零（一次读数缺光环不清）。
运行：cd bot && PY -m unittest discover -s tests -t ."""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import brain  # noqa: E402


class FakeA:
    n = 99


class FakeMem:
    def __init__(self, auras):
        now = time.time()
        self.a = FakeA()
        self.st = {"auras": auras}
        self._res_sick_until = now + 400
        self._healer_res_t = now - 150
        self._st_fresh_t = now - 1


class P992Test(unittest.TestCase):
    def test_single_missing_read_keeps_sickness(self):
        m = FakeMem([{"name": "Frost Armor"}])
        self.assertGreater(brain.res_sick_left(m), 300)
        self.assertGreater(m._res_sick_until, 0)

    def test_aura_back_resets_timer(self):
        m = FakeMem([{"name": "Frost Armor"}])
        brain.res_sick_left(m)
        m.st["auras"] = [{"name": "Resurrection Sickness"}]
        brain.res_sick_left(m)
        self.assertIsNone(m._p992_absent)

    def test_long_missing_clears(self):
        m = FakeMem([{"name": "Frost Armor"}])
        brain.res_sick_left(m)
        until, t0 = m._p992_absent
        m._p992_absent = (until, t0 - brain.P992_ABSENT_S - 1)
        self.assertEqual(brain.res_sick_left(m), 0)
        self.assertEqual(m._res_sick_until, 0)


if __name__ == "__main__":
    unittest.main()

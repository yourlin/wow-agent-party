"""P996：Wetlands Cursed 营冻结圈 (-2890,-980) r125：圈内起点先出圈；classic.db 高级刷新点计数。
运行：cd bot && PY -m unittest discover -s tests -t ."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import brain  # noqa: E402


class P996Test(unittest.TestCase):
    def test_exit_point_outside_zone(self):
        here = (-2956.0, -1029.0, 50.0)          # 11:27 起点，离营心约 82 码
        if not brain._in_camp_zone(0, here[:2]):
            self.skipTest("冻结圈已到期")
        q = brain._p996_exit_point(0, here)
        self.assertIsNotNone(q)
        self.assertFalse(brain._in_camp_zone(0, q))

    def test_exit_point_none_outside(self):
        self.assertIsNone(brain._p996_exit_point(0, (-2000.0, -500.0, 50.0)))
        self.assertIsNone(brain._p996_exit_point(1, (-2956.0, -1029.0, 50.0)))

    def test_hi_spawns_camp_dense(self):
        n = brain._p996_hi_spawns(0, (-2890.0, -980.0), 26)
        if not os.path.exists(brain._DB_PATH):
            self.skipTest("无 classic.db")
        self.assertGreaterEqual(n, 5)


if __name__ == "__main__":
    unittest.main()

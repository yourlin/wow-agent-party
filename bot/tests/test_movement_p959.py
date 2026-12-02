"""movement 领域：P959 队长接落单者（domains/movement/travel.py _p959_fetch_stuck）。
场景：队员离队长 >300 码但没登记 stuck_pick，原来队长一直原地等；现在 45 秒没近 40 码就算卡住，再等 60 秒后队长走过去。
运行：cd bot && PY -m unittest discover -s tests -t ."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import brain  # noqa: E402,F401
from domains.movement import travel as TR  # noqa: E402
from tests._patch import patch_fn  # noqa: E402  函数搬进领域模块后要连领域模块一起替换


class A:
    n = 1

    def call(self, *a, **k):
        return "OK"


class M:
    def __init__(self, name, x, y=0.0):
        self.a = A()
        self.name = name
        self.map = 0
        self.pos = (x, y, 0.0)
        self.st = {"pos": {"x": x, "y": y, "z": 0.0}}


class P:
    pass


class P959Test(unittest.TestCase):
    def run_at(self, t, leader, f, party):
        B = TR._B
        with mock.patch.object(B.time, "time", return_value=t), \
                mock.patch.object(B, "hop_toward", create=True) as hop, \
                patch_fn("log_every"), \
                patch_fn("_line_high", return_value=None), \
                patch_fn("_line_dense", return_value=None), \
                patch_fn("_p711_fetch", return_value=False), \
                mock.patch.object(B._lib, "_p929_wet_len", return_value=0), \
                mock.patch.object(TR, "hop_toward", create=True) as hop2:
            r = TR._p959_fetch_stuck(leader, party, [f])
            return r, hop.called or hop2.called

    def test_unregistered_straggler_fetched_after_no_progress(self):
        leader, f, party = M("L", 0), M("F", 600), P()
        f.map = leader.map
        t0 = 1000.0
        res = {s: self.run_at(t0 + s, leader, f, party)[0] for s in range(0, 130, 10)}
        self.assertFalse(res[0])             # 刚开始：原地等
        self.assertFalse(res[60])            # 45 秒后进入 P959 的 60 秒等待
        self.assertTrue(res[120])            # 无进展 45 秒 + 等满 60 秒（约 105 秒）：队长往他走

    def test_progressing_straggler_not_fetched(self):
        leader, f, party = M("L", 0), M("F", 600), P()
        f.map = leader.map
        t0 = 1000.0
        for i, s in enumerate(range(0, 200, 20)):
            x = 600 - 50 * i                 # 每 20 秒近 50 码
            f.st["pos"]["x"] = x
            r, _ = self.run_at(t0 + s, leader, f, party)
            if x <= 300:
                break
            self.assertFalse(r)


if __name__ == "__main__":
    unittest.main()

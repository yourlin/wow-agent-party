"""movement 领域：P958 飞行网络固定，直飞不到的组合改走中转（domains/movement/travel.py _p958_edge_absent / _p958_reroute）。
场景：Gryth Thurden / Shellei Brondir 直飞 Thor 不通，航线缓存过了 30 分钟就又被选，全队隔几分钟失败一次。
运行：cd bot && PY -m unittest discover -s tests -t ."""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import brain  # noqa: E402,F401
from domains.movement import travel as TR  # noqa: E402


class A:
    n = 1

    def call(self, *a, **k):
        return "OK"


class M:
    a = A()


class P:
    def __init__(self, dests):
        self.fp_node = {"Gryth": 1, "Dungar": 2, "Thor": 3}
        self.__dict__["_fp_dests_long"] = dests


def fm(n, x):
    return {"npc": n, "x": x, "y": 0.0, "z": 0.0}


class TestP958(unittest.TestCase):
    def setUp(self):
        self.g, self.d, self.t = fm("Gryth", 0), fm("Dungar", 100), fm("Thor", 200)
        self.fms = [self.g, self.d, self.t]

    def test_absent_after_one_hour(self):
        p = P({"Gryth": (time.time() - 3600, {2})})      # 1 小时前读的，原 30 分钟 TTL 已失效，现在仍有效
        self.assertTrue(TR._p958_edge_absent(p, self.g, self.t))
        self.assertFalse(TR._p958_edge_absent(p, self.g, self.d))

    def test_no_cache_not_blocked(self):
        self.assertFalse(TR._p958_edge_absent(P({}), self.g, self.t))
        self.assertIs(TR._p958_reroute(M(), P({}), self.fms, self.g, self.t, "t"), self.t)

    def test_reroute_via_transit(self):
        p = P({"Gryth": (time.time(), {2}), "Dungar": (time.time(), {1, 3})})
        self.assertIs(TR._p958_reroute(M(), p, self.fms, self.g, self.t, "t"), self.d)

    def test_no_transit_returns_none(self):
        p = P({"Gryth": (time.time(), {2}), "Dungar": (time.time(), {1})})
        self.assertIsNone(TR._p958_reroute(M(), p, self.fms, self.g, self.t, "t"))


if __name__ == "__main__":
    unittest.main()

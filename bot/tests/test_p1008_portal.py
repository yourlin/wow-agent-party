"""P1008：path_plan 返回 portal 时 _server_goto 先走传送门，落地后再规划（暴风城 Wizard's Sanctum 法师训练师）。
运行：cd bot && PY -m unittest discover -s tests -t ."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lib  # noqa: E402

TRAINER = (-8990.0, 862.0, 30.0)
PORTAL = {"x": -9020.0, "y": 880.0, "z": 151.0, "radius": 3, "lands_at": {"x": -8995, "y": 865, "z": 30}, "hint": "up"}


class FakeAgent:
    n = 98
    name = "t"

    def __init__(self, start):
        self.p = list(start)
        self.taken = False
        self.calls = []

    def call(self, op, **kw):
        self.calls.append(op)
        if op == "status":
            return {"pos": {"x": self.p[0], "y": self.p[1], "z": self.p[2]}, "map": 0}
        if op == "path_plan":
            if self.taken or abs(kw["z"] - 151) < 5:
                return {"status": "complete", "checkpoints": []}
            return {"status": "no_path", "portal": PORTAL}
        return {}


class PortalTest(unittest.TestCase):
    def test_portal_taken_then_replanned(self):
        a = FakeAgent((-8988.0, 860.0, 160.0))       # xy 离训练师 2 码，z 差 130：楼层不对

        def fake_walk(ag, x, y, z, tol, timeout):
            if (x, y, z) == (PORTAL["x"], PORTAL["y"], PORTAL["z"]):
                ag.p = [-8995.0, 865.0, 30.0]
                ag.taken = True
            else:
                ag.p = [x, y, z]
            return 0.0

        with mock.patch.object(lib, "_walk", fake_walk), mock.patch.object(lib.time, "sleep", lambda s: None):
            ok = lib._server_goto(a, *TRAINER, tol=4)
        self.assertTrue(ok)
        self.assertTrue(a.taken)

    def test_no_portal_same_floor_walks_directly(self):
        a = FakeAgent((-8988.0, 860.0, 31.0))
        with mock.patch.object(lib, "_walk", lambda *k: 0.0):
            self.assertTrue(lib._server_goto(a, *TRAINER, tol=4))
        self.assertNotIn("path_plan", a.calls)


if __name__ == "__main__":
    unittest.main()

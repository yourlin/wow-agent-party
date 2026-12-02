"""P986：P929 水面段拒走不能拦低血被打时的逃命路线（nav_goto）。
运行：cd bot && PY -m unittest discover -s tests -t ."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lib  # noqa: E402

PATH = [(0.0, 0.0, 5.0), (30.0, 0.0, 5.0), (61.0, 0.0, 5.0)]


class Agent:
    name = "p986test"
    n = 986

    def __init__(self, hp, attackers):
        self.st = {"map": 0, "pos": {"x": 0, "y": 0, "z": 5}, "hp_pct": hp, "level_num": 20,
                   "attacker_details": attackers}

    def call(self, op, **kw):
        return self.st


class P986Test(unittest.TestCase):
    def run_goto(self, hp, attackers):
        lib._P929_REF.clear()
        lib._NAV_NOTE_T.clear()
        a = Agent(hp, attackers)
        logs = []
        fake_nav = mock.Mock()
        fake_nav.find_path.return_value = PATH
        import danger
        with mock.patch.object(lib, "_nav", fake_nav), \
                mock.patch.object(danger, "safer_path", return_value=(PATH, 0, None)), \
                mock.patch.object(lib, "_p929_wet_len", return_value=61.0), \
                mock.patch.object(lib, "_p810_path_zone", return_value=None), \
                mock.patch.object(lib, "detour_stuck", return_value=(PATH, None)), \
                mock.patch.object(lib, "_path_has_cliff", return_value=True), \
                mock.patch.object(lib, "log", side_effect=lambda ag, *m, **k: logs.append(" ".join(map(str, m)))):
            lib.nav_goto(a, 61.0, 0.0, 5.0)
        return "\n".join(logs)

    def test_low_hp_with_attackers_not_refused(self):
        out = self.run_goto(33, [{"name": "mob"}])
        self.assertIn("[P986]", out)
        self.assertNotIn("不走这条路", out)

    def test_full_hp_still_refused(self):
        out = self.run_goto(100, [])
        self.assertIn("[P929] 路线水面段", out)
        self.assertNotIn("[P986]", out)

    def test_low_hp_without_attackers_still_refused(self):
        out = self.run_goto(33, [])
        self.assertIn("不走这条路", out)


if __name__ == "__main__":
    unittest.main()

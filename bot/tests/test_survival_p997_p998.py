"""P998：水里被怪打先放自保；P997：撤退点 / 岸点不选水点、怪窝。
运行：cd bot && PY -m unittest tests.test_survival_p997_p998"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lib  # noqa: E402,F401
from tests._patch import patch_fn  # noqa: E402
import brain  # noqa: E402
from domains.survival import water as W  # noqa: E402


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


def st_(hp=40, att=True, **extra):
    st = {"swimming": True, "map": 0, "hp_pct": hp, "pos": {"x": 0, "y": 0, "z": 5},
          "attacker_details": [{"distance": 3}] if att else []}
    st.update(extra)
    return st


class P998Test(unittest.TestCase):
    def test_calls_selfsave_when_hit_in_water(self):
        m = FakeMember()
        with patch_fn("_p651_walk_selfsave", side_effect=lambda a, force=False: setattr(a, "_p651_t", 1.0)) as f:
            self.assertTrue(W.p998_selfsave(m, st_(), None))
            self.assertTrue(f.call_args.kwargs.get("force"))

    def test_skips(self):
        m = FakeMember()
        with patch_fn("_p651_walk_selfsave") as f:
            self.assertFalse(W.p998_selfsave(m, st_(hp=80), None))            # 血够
            self.assertFalse(W.p998_selfsave(m, st_(att=False), None))        # 没人打
            self.assertFalse(W.p998_selfsave(m, st_(), 20))                   # 快溺水，上岸优先
            f.assert_not_called()


class P997Test(unittest.TestCase):
    def test_sea_bed_is_wet(self):
        if lib._nav is None:
            self.skipTest("no nav")
        self.assertTrue(W.p997_wet_pt(0, (-2700, -872)))       # 海底 z-38
        self.assertFalse(W.p997_wet_pt(0, (-3000, -1000)))     # 陆地 z10

    def test_p639_bad_rejects_water(self):
        from domains.survival import death_retreat as DR
        m = FakeMember()
        with mock.patch.object(W, "p997_wet_pt", return_value=True), \
                patch_fn("_recent_deaths_near", return_value=0), \
                mock.patch.object(brain._lib, "unreach_hits", return_value=0):
            self.assertTrue(DR._p639_bad(m, (1.0, 1.0)))


if __name__ == "__main__":
    unittest.main()

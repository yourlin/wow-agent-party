"""P1012（冲入口分段 / 免伤 / 不往回撤 / P978 恐惧）+ P1015（出本接人按真实 map 判断）。
运行：cd bot && PY -m unittest tests.test_party_p1012"""
import os
import sys
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import brain  # noqa: E402,F401
import dungeon  # noqa: E402
import lib  # noqa: E402
from domains.movement import travel as TR  # noqa: E402
from domains.party import regroup as RG  # noqa: E402
from domains.survival import death_retreat as DR  # noqa: E402


class FA:
    """假 agent：call(op) 按 script 返回；记录调用。"""

    def __init__(self, status=None):
        self.calls = []
        self.status = status or {}
        self._last_status = self.status

    def call(self, op, **kw):
        self.calls.append((op, kw))
        if op == "status":
            return self.status
        if op == "enter_dungeon":
            return {"error": "you're not at a dungeon entrance"}
        return {}


def mem(a, pos=(-11100.0, 1500.0, 30.0), mp=0, cls="priest"):
    m = types.SimpleNamespace(name="T", a=a, cls=cls, level=22, _following=False)
    m.st = {"hp_pct": 100, "life": {"state": "alive"}, "map": mp, "pos": {"x": pos[0], "y": pos[1], "z": pos[2]}}
    m.map = mp
    m.pos = pos
    return m


class WaypointTest(unittest.TestCase):
    def test_clamp_to_20(self):
        wp = RG._p1012_clamp_wp((0.0, 0.0, 0.0), (100.0, 0.0, 10.0))
        self.assertAlmostEqual(wp[0], RG.P1012_SEG_YD, places=3)
        self.assertAlmostEqual(wp[2], 2.0, places=3)

    def test_short_unchanged(self):
        self.assertEqual(RG._p1012_clamp_wp((0.0, 0.0, 0.0), (10.0, 0.0, 1.0)), (10.0, 0.0, 1.0))

    def test_seg_single_move_and_bounded(self):
        a = FA({"pos": {"x": 0.0, "y": 0.0, "z": 0.0}})
        m = mem(a)
        t0 = time.time()
        with mock.patch.object(lib, "pos", return_value=(0.0, 0.0, 0.0)), mock.patch.object(RG.time, "sleep", return_value=None), mock.patch.object(RG, "P1012_SEG_S", 0.05):
            RG._p1012_seg(m, (20.0, 0.0, 0.0))
        self.assertEqual([c[0] for c in a.calls].count("move_to"), 1)
        self.assertLess(time.time() - t0, RG.P1012_SEG_S + 1)


class TrailBlockedTest(unittest.TestCase):
    def setUp(self):
        self.m = mem(FA())
        p = mock.patch.object(lib, "pos", return_value=(0.0, 0.0, 0.0))
        p.start()
        self.addCleanup(p.stop)

    def test_attacker_on_path(self):
        self.assertTrue(RG._p1012_trail_blocked(self.m, (-60.0, 0.0), [{"pos": [-30.0, 5.0, 0.0]}]))

    def test_attacker_behind_does_not_block(self):
        self.assertFalse(RG._p1012_trail_blocked(self.m, (-60.0, 0.0), [{"pos": [10.0, 0.0, 0.0]}]))

    def test_attacker_far_from_path(self):
        self.assertFalse(RG._p1012_trail_blocked(self.m, (-60.0, 0.0), [{"pos": [-30.0, 40.0, 0.0]}]))

    def test_no_pos_ignored(self):
        self.assertFalse(RG._p1012_trail_blocked(self.m, (-60.0, 0.0), [{"distance": 3}]))


class KeepDashingTest(unittest.TestCase):
    def test_immune_enough_hp(self):
        a = FA({"auras": [{"name": "Divine Protection"}]})
        m = mem(a)
        m._p1012_peak = (time.time(), 4.0)
        self.assertTrue(RG._p1012_keep_dashing(m, a.status, 100, 80, 0.0, "t"))      # 80/4=20 秒 > 100/6=16.7 秒
    def test_immune_not_enough(self):
        a = FA({"auras": [{"name": "Divine Protection"}]})
        m = mem(a)
        m._p1012_peak = (time.time(), 4.0)
        self.assertFalse(RG._p1012_keep_dashing(m, a.status, 100, 60, 0.0, "t"))      # 15 秒 < 16.7 秒

    def test_not_immune_and_dropping(self):
        a = FA({"auras": []})
        self.assertFalse(RG._p1012_keep_dashing(mem(a), a.status, 100, 40, 5.0, "t"))

    def test_zero_drop_no_history_continues(self):
        a = FA({"auras": []})
        self.assertTrue(RG._p1012_keep_dashing(mem(a), a.status, 100, 40, 0.0, "t"))


class P1016Test(unittest.TestCase):
    def test_stale_history_drop_counts(self):      # P1016：tick 开头 96%，nav 阻塞后现在 48%，不能算成没掉血
        a = FA({"auras": []})
        m = mem(a)
        m._hp_hist = [(time.time() - 11, 96), (time.time() - 9, 96)]
        d, r = RG._p1016_hp_drop(m, 48)
        self.assertEqual(d, 48)
        self.assertGreater(r, 4.0)
        self.assertFalse(RG._p1012_keep_dashing(m, a.status, 193, 48, 0.0, "t"))

    def test_many_attackers_zero_drop_not_released(self):
        atts = [{"name": "Defias", "distance": 8} for _ in range(4)]
        a = FA({"auras": [], "attacker_details": atts})
        self.assertFalse(RG._p1012_keep_dashing(mem(a), a.status, 193, 48, 0.0, "t"))

    def test_few_attackers_zero_drop_still_released(self):
        a = FA({"auras": [], "attacker_details": [{"distance": 8}]})
        self.assertTrue(RG._p1012_keep_dashing(mem(a), a.status, 100, 40, 0.0, "t"))


class Bail969Test(unittest.TestCase):
    def _status(self, hp, atts):
        return {"hp_pct": hp, "auras": [], "attacker_details": atts}

    def test_near_entrance_blocked_trail_keeps_dashing(self):
        atts = [{"name": "Defias", "distance": 8, "pos": [-30.0, 3.0, 0.0]} for _ in range(3)]
        a = FA(self._status(30, atts))
        m = mem(a)
        m._p969_hist = [(time.time() - 3, 80)]
        with mock.patch.object(lib, "pos", return_value=(0.0, 0.0, 0.0)), \
                mock.patch.object(RG, "_p973_trail_pt", return_value=(-60.0, 0.0, 0.0)), \
                mock.patch.object(DR, "_p576_escape", return_value=None), \
                mock.patch.object(TR.time, "sleep", return_value=None):
            self.assertFalse(TR._p969_dash_bail(m, None, 140))
        self.assertNotIn("move_to", [c[0] for c in a.calls])

    def test_far_from_entrance_still_retreats(self):
        atts = [{"name": "Defias", "distance": 8, "pos": [-30.0, 3.0, 0.0]} for _ in range(3)]
        a = FA(self._status(30, atts))
        m = mem(a)
        m._p969_hist = [(time.time() - 3, 80)]
        with mock.patch.object(lib, "pos", return_value=(0.0, 0.0, 0.0)), \
                mock.patch.object(RG, "_p973_trail_pt", return_value=(-60.0, 0.0, 0.0)), \
                mock.patch.object(DR, "_p576_escape", return_value=None), \
                mock.patch.object(TR.time, "sleep", return_value=None):
            self.assertTrue(TR._p969_dash_bail(m, None, 300))
        self.assertIn("move_to", [c[0] for c in a.calls])


class SelfSaveTest(unittest.TestCase):
    def test_three_close_hp_below_80(self):
        atts = [{"distance": 3}] * 3
        a = FA({"hp_pct": 70, "attacker_details": atts})
        with mock.patch.object(TR, "_p651_walk_selfsave") as f:
            RG._p1012_selfsave(mem(a))
            f.assert_called_once_with(a, force=True, hp_lt=80)

    def test_two_close_no_call(self):
        a = FA({"hp_pct": 70, "attacker_details": [{"distance": 3}] * 2})
        with mock.patch.object(TR, "_p651_walk_selfsave") as f:
            RG._p1012_selfsave(mem(a))
            f.assert_not_called()


class FearTest(unittest.TestCase):
    def test_hostile_count_uses_entities(self):
        m = mem(FA())
        ents = [{"alive": True, "reaction": "hostile", "pos": [-10.0, 0.0, 0.0]},
                {"alive": True, "reaction": "hostile", "pos": [500.0, 0.0, 0.0]},
                {"alive": False, "reaction": "hostile", "pos": [1.0, 0.0, 0.0]}]
        with mock.patch.object(lib, "pos", return_value=(0.0, 0.0, 0.0)), mock.patch.object(DR._DOM_combat_hunting, "_seen_ents", return_value=ents):
            self.assertEqual(DR._p1012_hostile_near(m), 1)

    def test_p978_fear_window_keeps_fleeing(self):
        """放过群体恐惧后 8 秒内，攻击者读成 0 不算解除：40 码内仍有 3 只怪就继续背离（走满 6 次 move_to）。"""
        a = FA({"hp_pct": 30, "auras": [], "attacker_details": []})
        m = mem(a, cls="rogue")
        m._p978_fear_t = time.time()
        m.bag_items = lambda: {"items": []}
        atts = [{"pos": [-11110.0, 1500.0, 30.0], "distance": 8}] * 3
        with mock.patch.object(lib, "pos", return_value=(-11100.0, 1500.0, 30.0)), \
                mock.patch.object(DR._DOM_combat_hunting, "_p533_goal", create=True), \
                mock.patch.object(DR, "_p576_escape", return_value=None), \
                mock.patch.object(DR, "_in_camp_zone", return_value=False), \
                mock.patch.object(DR._DOM_party_regroup, "_near_strong_spot", return_value=False), \
                mock.patch.object(DR._B, "_recent_deaths_near", return_value=0), \
                mock.patch.object(DR._danger0, "area_high_level", return_value=None), \
                mock.patch.object(DR, "_p1012_hostile_near", return_value=3), \
                mock.patch.object(DR.time, "sleep", return_value=None):
            DR._p978_flee_no_trail(m, mem(a), 300, 30, atts)
        self.assertEqual([c[0] for c in a.calls].count("move_to"), 6)

    def test_p978_no_fear_attackers_zero_releases(self):
        a = FA({"hp_pct": 30, "auras": [], "attacker_details": []})
        m = mem(a, cls="rogue")
        m.bag_items = lambda: {"items": []}
        atts = [{"pos": [-11110.0, 1500.0, 30.0], "distance": 8}] * 3
        with mock.patch.object(lib, "pos", return_value=(-11100.0, 1500.0, 30.0)), \
                mock.patch.object(DR, "_p576_escape", return_value=None), \
                mock.patch.object(DR, "_in_camp_zone", return_value=False), \
                mock.patch.object(DR._DOM_party_regroup, "_near_strong_spot", return_value=False), \
                mock.patch.object(DR._B, "_recent_deaths_near", return_value=0), \
                mock.patch.object(DR._danger0, "area_high_level", return_value=None), \
                mock.patch.object(DR.time, "sleep", return_value=None):
            DR._p978_flee_no_trail(m, mem(a), 300, 30, atts)
        self.assertEqual([c[0] for c in a.calls].count("move_to"), 1)


class P978AllBlockedTest(unittest.TestCase):
    def test_all_angles_blocked_still_backs_off(self):      # P978：5 个角度全在营地圈内时降级选点，不再「继续冲」
        a = FA({"hp_pct": 30, "auras": [], "attacker_details": []})
        m = mem(a, cls="rogue")
        m.bag_items = lambda: {"items": []}
        atts = [{"pos": [-11110.0, 1500.0, 30.0], "distance": 8}] * 3
        with mock.patch.object(lib, "pos", return_value=(-11100.0, 1500.0, 30.0)), \
                mock.patch.object(DR, "_p576_escape", return_value=None), \
                mock.patch.object(DR, "_in_camp_zone", return_value=True), \
                mock.patch.object(DR._DOM_party_regroup, "_near_strong_spot", return_value=True), \
                mock.patch.object(DR._B, "_recent_deaths_near", return_value=0), \
                mock.patch.object(DR._danger0, "area_high_level", return_value=object()), \
                mock.patch.object(DR.time, "sleep", return_value=None):
            r = DR._p978_flee_no_trail(m, mem(a), 300, 30, atts)
        self.assertTrue(r)
        self.assertGreaterEqual([c[0] for c in a.calls].count("move_to"), 1)


class P1016PotionTest(unittest.TestCase):
    def _run(self, hp):
        a = FA({"hp_pct": hp, "auras": [], "attacker_details": []})
        m = mem(a, cls="mage")
        m.bag_items = lambda: {"items": [{"name": "Healing Potion", "id": 1, "count": 3}]}
        atts = [{"pos": [-11110.0, 1500.0, 30.0], "distance": 8}] * 3
        with mock.patch.object(lib, "pos", return_value=(-11100.0, 1500.0, 30.0)), \
                mock.patch.object(DR, "_p576_escape", return_value=None), \
                mock.patch.object(DR, "_in_camp_zone", return_value=False), \
                mock.patch.object(DR._DOM_party_regroup, "_near_strong_spot", return_value=False), \
                mock.patch.object(DR._B, "_recent_deaths_near", return_value=0), \
                mock.patch.object(DR._danger0, "area_high_level", return_value=None), \
                mock.patch.object(DR.time, "sleep", return_value=None):
            DR._p978_flee_no_trail(m, mem(a), 300, hp, atts)
        return a, m

    def test_high_hp_keeps_potion(self):      # P1016：hp 高时不烧药水冷却
        a, m = self._run(95)
        self.assertNotIn("use_item", [c[0] for c in a.calls])
        self.assertFalse(hasattr(m, "_potion_t"))

    def test_low_hp_drinks(self):
        a, m = self._run(40)
        self.assertIn("use_item", [c[0] for c in a.calls])


class P1015Test(unittest.TestCase):
    def _party(self, m):
        out = mem(FA(), mp=0)
        out.name = "Out"
        out.st["life"] = {"state": "alive"}      # P1017：只接活着且卡在外面的人（死亡 / 灵魂不接）
        out.st["pos"] = {"x": -11200.0, "y": 1600.0, "z": 30.0}
        old = time.time() - 1000
        return types.SimpleNamespace(members=[m, out], leader=m,
                                     _p1017_book={"Out": (old, (-11200.0, 1600.0), time.time())})

    def test_real_map_0_stops_exit_loop(self):
        """16:01 现场：m.st 还是 map 36 的 [-98,-383]，真实 status 已在 map 0。"""
        a = FA({"pos": {"x": -11228.0, "y": 1616.0, "z": 34.0}, "map": 0, "hp_pct": 95, "life": {"state": "alive"}})
        m = mem(a, pos=(-98.0, -383.0, 60.0), mp=36)
        self.assertFalse(dungeon.inside_hold(m, self._party(m)))
        ops = [c[0] for c in a.calls]
        self.assertNotIn("move_to", ops)
        self.assertNotIn("enter_dungeon", ops)
        self.assertEqual(m.st["map"], 0)      # m.st 已刷新成真实状态

    def test_inside_far_from_exit_no_enter(self):
        a = FA({"pos": {"x": -98.0, "y": -383.0, "z": 60.0}, "map": 36, "hp_pct": 95, "life": {"state": "alive"}})
        m = mem(a, pos=(-98.0, -383.0, 60.0), mp=36)
        m._p977_t0 = time.time() - 20
        m._p977_stuck, m._p977_pos, m._p977_tchk, m._p977_calls = 2, ((-98.0, -383.0), 84.0), time.time() - 20, 0
        with mock.patch.object(dungeon.time, "sleep", return_value=None), mock.patch.object(dungeon, "log"):
            self.assertTrue(dungeon.inside_hold(m, self._party(m)))
        ops = [c[0] for c in a.calls]
        self.assertIn("move_to", ops)
        self.assertNotIn("enter_dungeon", ops)      # 离出口 84 码 >60：服务器只会回 not at a dungeon entrance

    def test_inside_near_exit_enters_and_logs_return(self):
        a = FA({"pos": {"x": -14.0, "y": -385.0, "z": 62.0}, "map": 36, "hp_pct": 95, "life": {"state": "alive"}})
        m = mem(a, pos=(-14.0, -385.0, 62.0), mp=36)
        with mock.patch.object(dungeon.time, "sleep", return_value=None), mock.patch.object(dungeon, "log") as lg:
            self.assertTrue(dungeon.inside_hold(m, self._party(m)))
        self.assertIn("enter_dungeon", [c[0] for c in a.calls])
        self.assertTrue(any("[P1015]" in str(c.args[1]) and "返回" in str(c.args[1]) for c in lg.call_args_list))


if __name__ == "__main__":
    unittest.main()

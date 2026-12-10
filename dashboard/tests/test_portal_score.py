"""2026-12-10「排行版的积分机制也要同步」：看板评分和门户 core/scoring.py 一致（dashboard/portal_score.py）。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import portal_score  # noqa: E402
import x_dungeon  # noqa: E402

PORTAL = "/home/ec2-user/wowwebapps/core/scoring.py"
ARGS = [(46, 39.6, 98.42, 22.451, 64, 10, 210), (32, 25.1, 40.24, 8.258, 17, 1, 120), (1, 0, 0, 0, 0, 0, 0)]


class PortalScoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = portal_score.DONE, portal_score.DB
        portal_score.DONE = os.path.join(self.tmp.name, "none.json")   # 没有本地任务记录：任务分只来自门户
        portal_score.DB = os.path.join(self.tmp.name, "none.db")
        portal_score._PORTAL.clear()
        portal_score._CREDIT.clear()

    def tearDown(self):
        portal_score.DONE, portal_score.DB = self.old
        portal_score._PORTAL.clear()
        portal_score._CREDIT.clear()
        self.tmp.cleanup()

    def test_fallback_matches_portal(self):
        fb = portal_score._fallback()
        if os.path.exists(PORTAL):
            live = portal_score.scoring()
            self.assertEqual(fb.weights(), live.weights())
            for a in ARGS:
                self.assertEqual(fb.char_breakdown(*a), live.char_breakdown(*a))
        bd = fb.char_breakdown(*ARGS[0])
        self.assertEqual(bd["dungeon"], 64 * 1000 + 10 * 5000)
        self.assertEqual(bd["ach"], 210 * 100)
        self.assertEqual(bd["total"], 46000 + 1980 + 98 + 112255 + 114000 + 21000)

    def test_breakdown_uses_portal_credit(self):
        portal_score.note_portal("A", 41289, 17, 1, 120)
        bd = portal_score.breakdown("A", 32, 25.08, 402400)
        self.assertEqual((bd["quest"], bd["dungeon"], bd["ach"]), (41289, 17 * 1000 + 5000, 12000))
        self.assertEqual(bd["total"], sum(bd[k] for k in portal_score.PARTS))
        self.assertEqual(bd["total"], 32000 + 1254 + 40 + 41289 + 22000 + 12000)

    def test_rule_text_names_every_part(self):
        for zh in (True, False):
            r = portal_score.rule_text(zh)
            for w in ("1,000", "50", "5,000", "100"):
                self.assertIn(w, r)
        self.assertIn("副本首领", portal_score.rule_text(True))
        self.assertIn("成就点", portal_score.rule_text(True))


class LootRowTest(unittest.TestCase):
    def test_portal_item_view_to_row(self):
        r = x_dungeon._row({"name": "Cruel Barb", "quality": 3, "ilvl": 24, "req_level": 19, "inv_type": 13, "class": 2,
                            "subclass": 7, "bonding": 1, "stats": [[4, 7]], "dmg": [30, 57, 2800, 0],
                            "durability": [75, 75], "resist": {"shadow": 10}})
        self.assertEqual((r["dmg_min1"], r["dmg_max1"], r["delay"], r["dmg_type1"]), (30, 57, 2800, 0))
        self.assertEqual((r["stat_type1"], r["stat_value1"], r["MaxDurability"], r["shadow_res"]), (4, 7, 75, 10))
        self.assertEqual((r["Quality"], r["ItemLevel"], r["RequiredLevel"], r["InventoryType"]), (3, 24, 19, 13))


if __name__ == "__main__":
    unittest.main()

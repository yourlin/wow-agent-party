"""2026-12-10 配方提示：「需要 制皮 (175)」+ 这个角色「已经学会 / 技能不足（当前 X）/ 未学习该专业」（dashboard/itemextras.py）。"""
import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import itemextras  # noqa: E402

BASE = {"n": "Pattern: Green Whelp Armor", "q": 2, "sell": 500,
        "L": [["配方", "", ""], ["使用：Pattern: Green Whelp Armor", "", "g"], ["物品等级 35", "优秀", "d"]]}


class RecipeTipTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db = os.path.join(cls.tmp.name, "classic.db")
        con = sqlite3.connect(cls.db)
        con.execute("create table item_template (entry, class, RequiredSkill, RequiredSkillRank, RequiredLevel, "
                    "spellid_1, spellid_2)")
        con.execute("create table spell_template (Id, SpellName, EffectTriggerSpell1)")
        con.executemany("insert into item_template values (?,?,?,?,?,?,?)",
                        [(7450, 9, 165, 175, 0, 9216, 0), (9001, 9, 171, 50, 20, 0, 9002), (25, 2, 0, 0, 0, 0, 0)])
        con.executemany("insert into spell_template values (?,?,?)",
                        [(9216, "Pattern: Green Whelp Armor", 9197), (9197, "Green Whelp Armor", 0),
                         (9002, "Recipe: X", 9003), (9003, "Potion X", 0)])
        con.commit()
        con.close()
        itemextras._RECIPE.clear()

    @classmethod
    def tearDownClass(cls):
        itemextras._RECIPE.clear()
        cls.tmp.cleanup()

    def test_info_from_db(self):
        self.assertEqual(itemextras.recipe_info(7450, self.db),
                         {"skill": 165, "rank": 175, "lvl": 0, "spell": 9197, "sname": "Green Whelp Armor"})
        self.assertEqual(itemextras.recipe_info(9001, self.db)["spell"], 9003)   # 学习法术在 spellid_2
        self.assertIsNone(itemextras.recipe_info(25, self.db))                   # 不是配方

    def test_status(self):
        info = itemextras.recipe_info(7450, self.db)
        self.assertEqual(itemextras.recipe_status(info, {9197}, {165: 200})[2], "d")
        self.assertEqual(itemextras.recipe_status(info, {"Green Whelp Armor"}, {})[0], "已经学会")
        self.assertEqual(itemextras.recipe_status(info, set(), {165: 11}),
                         ("技能不足（当前 11）", "Skill too low (current 11)", "rd"))
        self.assertEqual(itemextras.recipe_status(info, set(), {129: 150})[0], "未学习该专业")
        self.assertIsNone(itemextras.recipe_status(info, set(), {165: 175}))

    def test_tip_rows(self):
        info = itemextras.recipe_info(7450, self.db)
        t = itemextras.with_recipe(BASE, info, itemextras.recipe_status(info, set(), {165: 11}))
        self.assertEqual([r[0] for r in t["L"]],
                         ["配方", "需要 制皮 (175)", "技能不足（当前 11）", "使用：Pattern: Green Whelp Armor", "物品等级 35"])
        self.assertEqual(t["L"][1][3], "Requires Leatherworking (175)")
        self.assertEqual(len(BASE["L"]), 3)                                       # 原提示不被改
        t2 = itemextras.with_recipe(BASE, itemextras.recipe_info(9001, self.db), None)
        self.assertEqual([r[0] for r in t2["L"]][1:3], ["需要 炼金术 (50)", "需要等级 20"])

    def test_known_spells(self):
        d = {"name": "A", "spellbook": [{"id": 9197, "name": "Green Whelp Armor"}]}
        k = itemextras.known_spells(d, {"A": [{"id": "Potion X", "name": "Potion X"}]})
        self.assertTrue({9197, "Green Whelp Armor", "Potion X"} <= k)


if __name__ == "__main__":
    unittest.main()

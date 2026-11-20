"""导出制作类专业的配方数据到 bot/craft_skill.json（用户 2026-11-20：拿到材料就做东西练专业，同样材料优先练得多的）。

来源：
  SkillLineAbility.dbc（/home/ec2-user/cmangos-build/data/dbc）：配方属于哪个专业、学会要多少技能（MinSkillLineRank）、
    变黄（TrivialSkillLineRankLow）和变灰（TrivialSkillLineRankHigh）的技能值；变绿取两者中点（和 wowhead 一致：
    Bolt of Linen Cloth 1 / 25 / 37 / 50）。
  data/classic.db spell_template：材料 Reagent1–8 / ReagentCount1–8、产物 EffectItemType1、要不要站在火堆 / 铁砧旁
    RequiresSpellFocus；npc_vendor：哪些材料商人有卖（便宜）。
输出 {spell_id: {prof, req, yellow, green, grey, item, n, reagents: [[item, count]], focus}}，
另附 "_vendor_items": [商人卖的物品 id]。
"""
import json
import os
import sqlite3
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DBC = "/home/ec2-user/cmangos-build/data/dbc"
LINES = {164: "Blacksmithing", 165: "Leatherworking", 171: "Alchemy", 197: "Tailoring", 202: "Engineering",
         186: "Mining", 129: "First Aid", 185: "Cooking"}


def read(name):
    b = open(os.path.join(DBC, name), "rb").read()
    _, nr, nf, rs, _ = struct.unpack("<4s4i", b[:20])
    return [struct.unpack("<%di" % nf, b[20 + i * rs:20 + (i + 1) * rs]) for i in range(nr)]


def main():
    db = sqlite3.connect(os.path.join(ROOT, "data", "classic.db"))
    cols = [r[1] for r in db.execute("PRAGMA table_info(spell_template)")]
    out = {}
    for r in read("SkillLineAbility.dbc"):
        line, spell, req, grey, yellow = r[1], r[2], r[7], r[10], r[11]
        if line not in LINES or not grey:
            continue
        row = db.execute("SELECT * FROM spell_template WHERE Id = ?", (spell,)).fetchone()
        if not row:
            continue
        d = dict(zip(cols, row))
        item = d.get("EffectItemType1") or 0
        if not item:
            continue                                     # 只要做出物品的配方（附魔、找矿这类跳过）
        reag = [[d[f"Reagent{i}"], d[f"ReagentCount{i}"]] for i in range(1, 9) if d.get(f"Reagent{i}")]
        if not reag:
            continue
        out[str(spell)] = {"name": d.get("SpellName"), "prof": LINES[line], "req": req, "yellow": yellow,
                           "green": (yellow + grey) // 2, "grey": grey, "item": item,
                           "n": max(1, (d.get("EffectBasePoints1") or 0) + 1), "reagents": reag,
                           "focus": d.get("RequiresSpellFocus") or 0}
    used = {rid for v in out.values() for rid, _ in v["reagents"]}
    # 只算不限量供应的（maxcount = 0）：瓶子、线、染料这类；有些商人限量卖草药 / 布料，不能当「随时能买」
    vend = sorted({i for (i,) in db.execute("SELECT DISTINCT item FROM npc_vendor WHERE maxcount = 0")} & used)
    out["_vendor_items"] = vend
    p = os.path.join(ROOT, "bot", "craft_skill.json")
    json.dump(out, open(p, "w"), ensure_ascii=False, indent=0, sort_keys=True)
    print(f"{len(out) - 1} 个配方，商人卖的材料 {len(vend)} 种 → {p}")


if __name__ == "__main__":
    main()

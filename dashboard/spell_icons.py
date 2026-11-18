"""Buff/aura icons + Chinese tooltips for the dashboard (local files only).

spell id → spell_template.SpellIconID (classic.db) → SpellIcon.dbc texture → BLP → PNG
Run inside dashboard/.venv (Pillow + mpyq), same as icons.py. Results are cached in
assets/spell_icon_map.json; PNGs go to assets/icons/.
"""
import json
import os
import sqlite3
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import icons  # noqa: E402  (reuses its MPQ reader and BLP converter)

DB = os.path.join(os.path.dirname(HERE), "data", "classic.db")
MAP = os.path.join(HERE, "assets", "spell_icon_map.json")
OUT = os.path.join(HERE, "assets", "icons")

# Chinese names + short effect text for the auras we use (fallback: English name)
ZH = {
    "Devotion Aura": ("虔诚光环", "小队成员护甲提高"),
    "Retribution Aura": ("惩罚光环", "攻击小队成员的敌人受到神圣伤害"),
    "Blessing of Might": ("力量祝福", "近战攻击强度提高"),
    "Blessing of Wisdom": ("智慧祝福", "每 5 秒回复法力"),
    "Seal of Righteousness": ("正义圣印", "近战攻击附加神圣伤害"),
    "Seal of the Crusader": ("十字军圣印", "攻击速度提高"),
    "Righteous Fury": ("正义之怒", "神圣伤害造成的威胁提高"),
    "Power Word: Fortitude": ("真言术：韧", "耐力提高"),
    "Power Word: Shield": ("真言术：盾", "吸收伤害"),
    "Inner Fire": ("心灵之火", "护甲和攻击强度提高"),
    "Renew": ("恢复", "持续回复生命"),
    "Weakened Soul": ("虚弱灵魂", "短时间内不能再被真言术：盾保护"),
    "Arcane Intellect": ("奥术智慧", "智力提高"),
    "Frost Armor": ("霜甲术", "护甲提高，近战攻击者被减速"),
    "Ice Armor": ("冰甲术", "护甲和冰霜抗性提高"),
    "Mage Armor": ("魔甲术", "抗性和法力回复提高"),
    "Battle Shout": ("战斗怒吼", "小队近战攻击强度提高"),
    "Battle Stance": ("战斗姿态", "战士的进攻姿态"),
    "Defensive Stance": ("防御姿态", "受到伤害降低，威胁提高"),
    "Bloodrage": ("血性狂暴", "获得怒气"),
    "Stealth": ("潜行", "进入潜行状态"),
    "Slice and Dice": ("切割", "攻击速度提高"),
    "Sprint": ("疾跑", "移动速度提高"),
    "Evasion": ("闪避", "躲闪几率提高"),
    "Recently Bandaged": ("刚刚包扎过", "60 秒内不能再使用绷带"),
    "Resurrection Sickness": ("复活虚弱", "所有属性降低"),
    "Food": ("进食", "进食中，持续回复生命"),
    "Drink": ("喝水", "喝水中，持续回复法力"),
    "First Aid": ("急救", "绷带正在回复生命"),
    "Well Fed": ("进食充分", "耐力和精神提高"),
    "Honorless Target": ("无荣誉目标", "击杀不获得荣誉"),
    "Perception": ("感知", "潜行侦测提高"),
}


def _spell_icon_paths():
    b = icons.read_mpq("DBFilesClient\\SpellIcon.dbc")
    n, f, rs, ss = struct.unpack("<4I", b[4:20])
    strs = b[20 + n * rs:]
    out = {}
    for i in range(n):
        rid, off = struct.unpack("<2I", b[20 + i * rs:20 + i * rs + 8])
        if 0 < off < len(strs):
            out[rid] = strs[off:strs.index(b"\0", off)].decode("utf-8", "replace")
    return out


def build(spell_ids):
    """Ensure icons exist for these spell ids. Returns {spell_id: "assets/icons/x.png"}."""
    try:
        cache = json.load(open(MAP))
    except (OSError, ValueError):
        cache = {}
    todo = [str(s) for s in spell_ids if s and str(s) not in cache]
    if todo:
        os.makedirs(OUT, exist_ok=True)
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        paths = _spell_icon_paths()
        for sid in todo:
            row = db.execute("SELECT SpellIconID FROM spell_template WHERE Id=?", (int(sid),)).fetchone()
            tex = paths.get(row[0]) if row else None
            if not tex:
                cache[sid] = None
                continue
            name = tex.split("\\")[-1].lower()
            png = os.path.join(OUT, f"{name}.png")
            ok = icons.blp_to_png(tex + ".blp", png, size=32)
            cache[sid] = f"assets/icons/{name}.png" if ok else None
        json.dump(cache, open(MAP, "w"))
    return {k: v for k, v in cache.items() if v}


def zh(name):
    n, d = ZH.get(name, (name, ""))
    return {"zh": n, "en": name, "desc": d}


if __name__ == "__main__":
    print(build([int(a) for a in sys.argv[1:] if a.isdigit()]))

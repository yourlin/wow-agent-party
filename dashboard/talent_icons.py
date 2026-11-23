"""Talent tree layout + icons for the dashboard (local client files only).

Talent.dbc (1.12.1): ID, TabID, TierID, ColumnIndex, SpellRank[9], PrereqTalent[3], PrereqRank[3], Flags, RequiredSpellID
rank-1 spell → spell_template.SpellIconID (classic.db) → SpellIcon.dbc texture → BLP → PNG (assets/icons/).
TalentTab.dbc gives each tree's background art (Interface\\TalentFrame\\<file>-TopLeft.blp).

Writes assets/talent_map.json:
  {"talents": {talent_id: {"icon": png|null, "req": [prereq_talent_id, prereq_rank]|null}},
   "tabs": {tab_id: background png|null}}
Run inside dashboard/.venv (Pillow + mpyq), same as icons.py / spell_icons.py.
"""
import json
import os
import sqlite3
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import icons  # noqa: E402
import spell_icons  # noqa: E402

OUT = os.path.join(HERE, "assets", "icons")
MAP = os.path.join(HERE, "assets", "talent_map.json")


def _dbc(name):
    b = icons.read_mpq("DBFilesClient\\" + name)
    if not b or b[:4] != b"WDBC":
        raise SystemExit(f"{name}: not found in client MPQs")
    n, f, rs, ss = struct.unpack("<4I", b[4:20])
    rows = [struct.unpack(f"<{f}I", b[20 + i * rs:20 + i * rs + f * 4]) for i in range(n)]
    strs = b[20 + n * rs:]
    s = lambda off: strs[off:strs.index(b"\0", off)].decode("utf-8", "replace") if 0 < off < len(strs) else ""
    return rows, f, s


def build():
    os.makedirs(OUT, exist_ok=True)
    rows, f, _ = _dbc("Talent.dbc")
    if f < 21:
        raise SystemExit(f"Talent.dbc has {f} fields, expected 21 (1.12 layout)")
    db = sqlite3.connect(f"file:{spell_icons.DB}?mode=ro", uri=True)
    paths = spell_icons._spell_icon_paths()
    talents = {}
    for r in rows:
        tid, spell = r[0], r[4]
        req = [r[13], r[16] + 1] if r[13] else None      # PrereqRank is 0-based
        icon = None
        row = db.execute("SELECT SpellIconID FROM spell_template WHERE Id=?", (spell,)).fetchone() if spell else None
        tex = paths.get(row[0]) if row else None
        if tex:
            nm = tex.split("\\")[-1].lower()
            png = os.path.join(OUT, f"{nm}.png")
            if os.path.exists(png) or icons.blp_to_png(tex + ".blp", png, size=32):
                icon = f"assets/icons/{nm}.png"
        talents[str(tid)] = {"icon": icon, "req": req, "tab": r[1]}
    tabs = {}
    trows, tf, ts = _dbc("TalentTab.dbc")
    from PIL import Image
    for r in trows:
        bg = ts(r[tf - 1])          # BackgroundFile is the last field
        png = None
        if bg:
            png_path = os.path.join(OUT, f"talentbg_{bg.lower()}.png")
            if not os.path.exists(png_path):
                # 游戏里的背景分 4 块：TopLeft 256×256、TopRight 64×256、BottomLeft 256×128、BottomRight 64×128，拼成 320×384
                parts = {}
                for k in ("TopLeft", "TopRight", "BottomLeft", "BottomRight"):
                    tmp = os.path.join(OUT, f".tbg_{k}.png")
                    if icons.blp_to_png(f"Interface\\TalentFrame\\{bg}-{k}.blp", tmp, size=None):
                        parts[k] = Image.open(tmp).convert("RGB")
                        os.remove(tmp)
                if "TopLeft" in parts:
                    im = Image.new("RGB", (320, 384))
                    for k, xy in (("TopLeft", (0, 0)), ("TopRight", (256, 0)), ("BottomLeft", (0, 256)), ("BottomRight", (256, 256))):
                        if k in parts:
                            im.paste(parts[k], xy)
                    im.crop((0, 0, 298, 332)).save(png_path)   # 右边和下边是透明填充，游戏里只显示这一块
            if os.path.exists(png_path):
                png = f"assets/icons/talentbg_{bg.lower()}.png"
        tabs[str(r[0])] = png
    json.dump({"talents": talents, "tabs": tabs}, open(MAP, "w"))
    return len(talents), sum(1 for v in talents.values() if v["icon"]), sum(1 for v in tabs.values() if v)


if __name__ == "__main__":
    print("talents, with icon, tab backgrounds:", build())

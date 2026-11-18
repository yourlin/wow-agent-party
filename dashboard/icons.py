#!/usr/bin/env python3
"""Item icon + tooltip-data builder (local files only, no network).

Run with the dashboard venv (needs Pillow + mpyq):
    dashboard/.venv/bin/python dashboard/icons.py <item_id> [<item_id> ...]
    dashboard/.venv/bin/python dashboard/icons.py --from-state      # every id in state.json

For each new item id:
  classic.db item_template.displayid -> ItemDisplayInfo.dbc (field 5 = inventory icon)
  -> Interface\\Icons\\<icon>.blp from the client MPQs (patch-2 > patch > interface)
  -> assets/icons/<icon>.png   (Pillow reads BLP2)
Also stores the item_template row (tooltip fields) in assets/item_db.json.
Mapping id -> icon name is cached in assets/icon_map.json (null = no icon found).
"""
import json
import os
import sqlite3
import struct
import sys
from io import BytesIO

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
ICON_DIR = os.path.join(ASSETS, "icons")
MAP_FILE = os.path.join(ASSETS, "icon_map.json")
DB_FILE = os.path.join(ASSETS, "item_db.json")
MPQ_DIR = os.path.join(os.path.dirname(HERE), "wow_data", "wow_data_121", "Data") + os.sep
MPQS = ["patch-2.MPQ", "patch.MPQ", "interface.MPQ"]
CLASSIC_DB = os.path.join(os.path.dirname(HERE), "data", "classic.db")
# UI textures used by the page (empty paper-doll slots, fallback icon)
UI_TEX = {
    "slot_head": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Head.blp",
    "slot_neck": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Neck.blp",
    "slot_shoulder": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Shoulder.blp",
    "slot_back": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Chest.blp",
    "slot_chest": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Chest.blp",
    "slot_shirt": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Shirt.blp",
    "slot_tabard": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Tabard.blp",
    "slot_wrist": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Wrists.blp",
    "slot_hands": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Hands.blp",
    "slot_waist": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Waist.blp",
    "slot_legs": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Legs.blp",
    "slot_feet": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Feet.blp",
    "slot_finger": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Finger.blp",
    "slot_trinket": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Trinket.blp",
    "slot_main": "Interface\\PaperDoll\\UI-PaperDoll-Slot-MainHand.blp",
    "slot_off": "Interface\\PaperDoll\\UI-PaperDoll-Slot-SecondaryHand.blp",
    "slot_ranged": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Ranged.blp",
    "slot_bag": "Interface\\PaperDoll\\UI-PaperDoll-Slot-Bag.blp",
    "inv_misc_questionmark": "Interface\\Icons\\INV_Misc_QuestionMark.blp",
}
DB_COLS = ["entry", "name", "Quality", "class", "subclass", "InventoryType", "bonding", "ItemLevel",
           "RequiredLevel", "armor", "block", "delay", "SellPrice", "MaxDurability", "stackable",
           "AllowableClass", "description", "displayid", "startquest", "ContainerSlots"] + \
          [f"stat_type{i}" for i in range(1, 11)] + [f"stat_value{i}" for i in range(1, 11)] + \
          [f"dmg_{k}{i}" for i in (1, 2) for k in ("min", "max", "type")] + \
          [f"{r}_res" for r in ("holy", "fire", "nature", "frost", "shadow", "arcane")] + \
          [f"spellid_{i}" for i in range(1, 6)] + [f"spelltrigger_{i}" for i in range(1, 6)]

_arch = {}


def archives():
    import mpyq
    if not _arch:
        for f in MPQS:
            try:
                _arch[f] = mpyq.MPQArchive(os.path.join(MPQ_DIR, f), listfile=False)
            except Exception as e:  # noqa: BLE001
                print("mpq open failed", f, e, file=sys.stderr)
    return [_arch[f] for f in MPQS if f in _arch]


def read_mpq(path):
    for a in archives():
        try:
            b = a.read_file(path)
        except Exception:  # noqa: BLE001
            b = None
        if b:
            return b
    return None


def display_icons():
    """displayid -> icon name (from ItemDisplayInfo.dbc in the newest MPQ). Empty when no client MPQs."""
    b = read_mpq("DBFilesClient\\ItemDisplayInfo.dbc")
    if not b:
        return {}
    n, f, rs, ss = struct.unpack("<4I", b[4:20])
    strs = b[20 + n * rs:]
    out = {}
    for i in range(n):
        rec = struct.unpack("<%di" % f, b[20 + i * rs:20 + i * rs + f * 4])
        off = rec[5]
        if 0 < off < len(strs):
            out[rec[0]] = strs[off:strs.index(b"\0", off)].decode("utf-8", "replace")
    return out


def blp_to_png(mpq_path, out_png, size=None):
    if os.path.exists(out_png):
        return True
    b = read_mpq(mpq_path)
    if not b:
        return False
    from PIL import Image
    try:
        im = Image.open(BytesIO(b))
        im.load()
        im = im.convert("RGBA")
        if size:
            im = im.resize((size, size), Image.LANCZOS)
        im.save(out_png, optimize=True)
        return True
    except Exception as e:  # noqa: BLE001
        print("blp convert failed", mpq_path, e, file=sys.stderr)
        return False


def load_json(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def atomic_json(p, obj):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, p)


def ensure_ui():
    for key, path in UI_TEX.items():
        blp_to_png(path, os.path.join(ICON_DIR, key + ".png"))


def build(ids):
    os.makedirs(ICON_DIR, exist_ok=True)
    imap, idb = load_json(MAP_FILE), load_json(DB_FILE)
    ensure_ui()
    todo = sorted({int(i) for i in ids if str(i) not in imap})
    if not todo:
        return 0
    con = sqlite3.connect(f"file:{CLASSIC_DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    spell_name = {}
    disp = display_icons()
    if not disp:
        print(f"icons: client MPQs not found in {MPQ_DIR}; filling tooltips only, icons retried later", file=sys.stderr)
    made = 0
    for iid in todo:
        if str(iid) in idb and not disp:
            continue
        row = con.execute(f"select {','.join(DB_COLS)} from item_template where entry=?", (iid,)).fetchone()
        if not row:
            imap[str(iid)] = None
            continue
        r = {k: row[k] for k in DB_COLS if row[k] not in (None, "", 0) or k in ("Quality", "class", "subclass")}
        sp = []
        for i in range(1, 6):
            sid = row[f"spellid_{i}"]
            if sid and sid > 0:
                if sid not in spell_name:
                    s = con.execute("select SpellName from spell_template where Id=?", (sid,)).fetchone()
                    spell_name[sid] = s[0] if s else None
                sp.append([row[f"spelltrigger_{i}"] or 0, spell_name[sid]])
            r.pop(f"spellid_{i}", None)
            r.pop(f"spelltrigger_{i}", None)
        if sp:
            r["spells"] = sp
        idb[str(iid)] = r
        icon = disp.get(row["displayid"])
        if icon:
            key = icon.lower()
            if blp_to_png(f"Interface\\Icons\\{icon}.blp", os.path.join(ICON_DIR, key + ".png")):
                imap[str(iid)] = key
                made += 1
                continue
        if disp:   # only give up for good when the client data was actually there
            imap[str(iid)] = None
    atomic_json(DB_FILE, idb)
    atomic_json(MAP_FILE, imap)
    return made


def ids_from_state():
    s = load_json(os.path.join(HERE, "state.json"))
    ids = set()
    for a in (s.get("agents") or {}).values():
        for it in ((a.get("inventory") or {}).get("items") or []):
            ids.add(it.get("id"))
        eq = a.get("equipment") or {}
        for it in (eq.get("slots") or {}).values():
            ids.add((it or {}).get("id"))
        for b in eq.get("bags") or []:
            ids.add((b or {}).get("id"))
    return {i for i in ids if i}


if __name__ == "__main__":
    args = sys.argv[1:]
    ids = ids_from_state() if args == ["--from-state"] else [int(a) for a in args if a.isdigit()]
    n = build(ids)
    print(f"icons: {n} new, map size {len(load_json(MAP_FILE))}")

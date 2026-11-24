"""角色详情 tab: spellbook, recipes by profession, current buffs with time left.

Data sources (all read-only / local):
- data[n]["spellbook"]   poller, read-only `spellbook` tool every 5 minutes (missing until the poller has it)
- data[n]["skills"]      poller, read-only `skills` tool (profession levels)
- data[n]["status"]["auras"]  poller, buffs with remaining_sec
- bot/recipes.json       recipes the bot has seen per character (fallback when there is no spellbook yet)
- data/classic.db        spell_template / item_template (what a recipe creates)
- client MPQ (dashboard/.venv): SkillLineAbility.dbc + SkillLine.dbc, which skill line each spell belongs to
- icons: assets/spell_icon_map.json / assets/icon_map.json; missing ones are built in the background with
  spell_icons.py / icons.py (local files only, same as the poller does for buffs and bag items)
Reputation: no read-only tool or local file carries it, so nothing is returned for it.
"""
import json
import os
import sqlite3
import subprocess
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "data", "classic.db")
RECIPES = os.path.join(ROOT, "bot", "recipes.json")
SMAP = os.path.join(HERE, "assets", "spell_icon_map.json")
IMAP = os.path.join(HERE, "assets", "icon_map.json")
VENV_PY = os.path.join(HERE, ".venv", "bin", "python")
# profession / secondary skill lines (SkillLine ids, same ids as the `skills` tool)
PROF = {164, 165, 171, 182, 185, 186, 197, 202, 333, 356, 129, 393}
CRAFT_EFFECTS = {24, 53}          # SPELL_EFFECT_CREATE_ITEM, SPELL_EFFECT_ENCHANT_ITEM

_SLA_CODE = r"""
import json, struct, sys
sys.path.insert(0, sys.argv[1])
import icons
def rows(name):
    b = icons.read_mpq("DBFilesClient\\" + name)
    n, f, rs, ss = struct.unpack("<4I", b[4:20])
    return b, n, f, rs
b, n, f, rs = rows("SkillLineAbility.dbc")
sla = {}
for i in range(n):
    r = struct.unpack("<%dI" % f, b[20 + i * rs:20 + (i + 1) * rs])
    sla.setdefault(r[2], [r[1], r[7], r[11], r[10]])
b, n, f, rs = rows("SkillLine.dbc")
strs = b[20 + n * rs:]
names = {}
for i in range(n):
    r = struct.unpack("<%dI" % f, b[20 + i * rs:20 + (i + 1) * rs])
    off = r[3]
    if 0 < off < len(strs):
        names[r[0]] = strs[off:strs.index(b"\0", off)].decode("utf-8", "replace")
print(json.dumps({"sla": sla, "names": names}))
"""
_SLA = {"t": 0.0, "sla": {}, "names": {}}
_SPELL = {}       # spell id -> (name, effect1, item1, rank)
_REAG = {}        # spell id -> ([[item, count], ...] reagents, [item, ...] tools)
_ITEM = {}        # item id -> (name, quality)
_BG = {"busy": False, "spells": set(), "items": set()}
_JCACHE = {}      # path -> (mtime, data)
# what a recipe uses up (Reagent1-8 x ReagentCount1-8) and the tools it needs in the bags (Totem1-2)
_REAG_COLS = ", ".join([f"Reagent{n}" for n in range(1, 9)] + [f"ReagentCount{n}" for n in range(1, 9)]
                       + ["Totem1", "Totem2"])


def _reag_row(v):
    """(Reagent1..8, ReagentCount1..8, Totem1, Totem2) -> ([[item, count], ...], [tool item, ...])."""
    mats = [[int(v[n]), max(1, int(v[8 + n] or 0))] for n in range(8) if v[n] and int(v[n]) > 0]
    return mats, [int(t) for t in v[16:18] if t and int(t) > 0]


def _json(path):
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return {}
    c = _JCACHE.get(path)
    if c and c[0] == mt:
        return c[1]
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = c[1] if c else {}
    _JCACHE[path] = (mt, d)
    return d


def _skill_lines():
    """{spell id: [skill line, min, green, gray]} and {skill line: name}; loaded once, retried every 10 min."""
    if _SLA["sla"] or time.time() - _SLA["t"] < 600 or not os.path.exists(VENV_PY):
        return _SLA["sla"], _SLA["names"]
    _SLA["t"] = time.time()
    try:
        p = subprocess.run([VENV_PY, "-I", "-c", _SLA_CODE, HERE], capture_output=True, text=True,
                           timeout=60, cwd=HERE)
        d = json.loads(p.stdout)
        _SLA["sla"] = {int(k): v for k, v in d["sla"].items()}
        _SLA["names"] = {int(k): v for k, v in d["names"].items()}
    except Exception:  # noqa: BLE001
        pass
    return _SLA["sla"], _SLA["names"]


def _db_facts(spell_ids, names):
    """Fill _SPELL / _ITEM for these spell ids (and recipe names) from the world DB."""
    todo = [s for s in spell_ids if s not in _SPELL]
    by_name = {}
    if not os.path.exists(DB):
        return by_name
    try:
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=2)
    except sqlite3.Error:
        return by_name
    try:
        for i in range(0, len(todo), 400):
            chunk = todo[i:i + 400]
            q = ",".join("?" * len(chunk))
            for r in db.execute(f"SELECT Id, SpellName, Effect1, EffectItemType1, Rank1, {_REAG_COLS} FROM spell_template "
                                f"WHERE Id IN ({q})", chunk):
                _SPELL[r[0]] = (r[1], r[2], r[3], r[4])
                _REAG[r[0]] = _reag_row(r[5:])
            for s in chunk:
                _SPELL.setdefault(s, (None, 0, 0, ""))
        for nm in names:
            r = db.execute(f"SELECT Id, SpellName, Effect1, EffectItemType1, Rank1, {_REAG_COLS} FROM spell_template WHERE "
                           "SpellName = ? AND Effect1 IN (24, 53) ORDER BY Id LIMIT 1", (nm,)).fetchone()
            if r:
                _SPELL[r[0]] = (r[1], r[2], r[3], r[4])
                _REAG[r[0]] = _reag_row(r[5:])
                by_name[nm] = r[0]
        items = {v[2] for v in _SPELL.values() if v[2]}
        for mats, tools in _REAG.values():
            items.update(e for e, _ in mats)
            items.update(tools)
        items = sorted(items - set(_ITEM))
        for i in range(0, len(items), 400):
            chunk = items[i:i + 400]
            q = ",".join("?" * len(chunk))
            for r in db.execute(f"SELECT entry, name, Quality FROM item_template WHERE entry IN ({q})", chunk):
                _ITEM[r[0]] = (r[1], r[2])
    except sqlite3.Error:
        pass
    finally:
        db.close()
    return by_name


def _build_icons(spells, items):
    """Background: run spell_icons.py / icons.py (local MPQ only) for ids without an icon yet."""
    if _BG["busy"] or not os.path.exists(VENV_PY):
        return
    sp = sorted(s for s in spells if s not in _BG["spells"])[:300]
    it = sorted(i for i in items if i not in _BG["items"])[:200]
    if not sp and not it:
        return
    _BG["spells"].update(sp)
    _BG["items"].update(it)
    _BG["busy"] = True

    def run():
        try:
            if sp:
                subprocess.run([VENV_PY, "-I", os.path.join(HERE, "spell_icons.py"), *map(str, sp)],
                               timeout=300, capture_output=True, cwd=HERE)
            if it:
                subprocess.run([VENV_PY, "-I", os.path.join(HERE, "icons.py"), *map(str, it)],
                               timeout=300, capture_output=True, cwd=HERE)
        except Exception:  # noqa: BLE001
            pass
        finally:
            _BG["busy"] = False
    threading.Thread(target=run, daemon=True).start()


def _rank_num(r):
    d = "".join(ch for ch in str(r or "") if ch.isdigit())
    return int(d) if d else 0


def _zh():
    try:
        import spell_icons
        return spell_icons.zh
    except Exception:  # noqa: BLE001
        return lambda n: {"zh": n, "en": n, "desc": ""}


def collect(data):
    sla, lnames = _skill_lines()
    recipes_seen = _json(RECIPES)
    smap, imap = _json(SMAP), _json(IMAP)
    zh = _zh()
    spell_ids, rnames = set(), set()
    for d in data.values():
        d = d or {}
        for s in d.get("spellbook") or []:
            if isinstance(s, dict) and isinstance(s.get("id"), int):
                spell_ids.add(s["id"])
        for r in recipes_seen.get(d.get("name"), []) if isinstance(recipes_seen, dict) else []:
            rid = r.get("id") if isinstance(r, dict) else None
            if isinstance(rid, int):
                spell_ids.add(rid)
            elif isinstance(rid, str):
                rnames.add(rid)
    by_name = _db_facts(sorted(spell_ids), sorted(rnames))
    want_sp, want_it = set(), set()
    out = []
    for n in sorted(data, key=lambda k: int(k) if str(k).isdigit() else 99):
        d = data[n] or {}
        st = d.get("status") or {}
        sk = {s.get("id"): s for s in d.get("skills") or [] if isinstance(s, dict)}
        sb = [s for s in d.get("spellbook") or [] if isinstance(s, dict) and isinstance(s.get("id"), int)]
        # ---- recipes: spellbook craft spells, plus what bot/recipes.json saw ----
        rc_ids = {s["id"] for s in sb if _SPELL.get(s["id"], (0, 0))[1] in CRAFT_EFFECTS
                  and (sla.get(s["id"]) or [0])[0] in PROF}
        for r in recipes_seen.get(d.get("name"), []) if isinstance(recipes_seen, dict) else []:
            rid = r.get("id") if isinstance(r, dict) else None
            rid = by_name.get(rid, rid) if isinstance(rid, str) else rid
            if isinstance(rid, int) and _SPELL.get(rid, (0, 0))[1] in CRAFT_EFFECTS:
                rc_ids.add(rid)
        groups = {}
        # what the character carries in its bags (inventory poll), for the recipe tooltip's x / y counts
        conts = (d.get("inventory") or {}).get("containers") if isinstance(d.get("inventory"), dict) else None
        have = None
        if conts:
            have = {}
            for c in conts:
                for it in c.get("items") or []:
                    if isinstance(it, dict) and it.get("id"):
                        have[it["id"]] = have.get(it["id"], 0) + (it.get("count") or 1)
        for rid in rc_ids:
            nm, _e, item, _rk = _SPELL[rid]
            line = sla.get(rid) or [0, 0, 0, 0]
            iname, q = _ITEM.get(item, (None, 1))
            v = (sk.get(line[0]) or {}).get("value")
            col = ""
            if v is not None and line[3]:
                yellow = (line[1] + line[2]) // 2
                col = "g" if v >= line[3] else "n" if v >= line[2] else "y" if v >= yellow else "o"
            ic = imap.get(str(item)) if item else None
            if item and str(item) not in imap:
                want_it.add(item)
            if not item and not smap.get(str(rid)):
                want_sp.add(rid)
            mats, tools = _REAG.get(rid, ([], []))
            groups.setdefault(line[0], []).append(
                [rid, nm, item or 0, iname or "", q if q is not None else 1,
                 f"assets/icons/{ic}.png" if ic else (smap.get(str(rid)) or ""), col, line[1],
                 [[e, (_ITEM.get(e) or (f"#{e}",))[0], n, None if have is None else have.get(e, 0),
                   (_ITEM.get(e) or (None, 1))[1]] for e, n in mats],
                 [[e, (_ITEM.get(e) or (f"#{e}",))[0], None if have is None else bool(have.get(e))] for e in tools]])
        rc = []
        for line, lst in sorted(groups.items(), key=lambda kv: lnames.get(kv[0], "~")):
            s = sk.get(line) or {}
            lst.sort(key=lambda x: (x[7], x[1] or ""))
            rc.append({"sk": lnames.get(line) or (s.get("name") or ""), "id": line, "v": s.get("value"),
                       "m": s.get("max"), "r": [x[:7] + x[8:10] for x in lst]})
        # ---- spellbook: everything else, highest rank per name, grouped by skill line ----
        best = {}
        for s in sb:
            if s["id"] in rc_ids:
                continue
            nm = s.get("name") or ""
            if nm.startswith("zz") or "(DND)" in nm or nm.startswith("[") or nm.upper().startswith("TEST"):
                continue                         # 客户端内部 / 废弃法术（zzOLDHip Shot III 等）：没有中文名，也不是真技能
            k = s.get("name") or str(s["id"])
            cur = best.get(k)
            if cur is None or _rank_num(s.get("rank")) > _rank_num(cur[0].get("rank")):
                best[k] = (s, (cur[1] + 1) if cur else 1)
            else:
                best[k] = (cur[0], cur[1] + 1)
        sbg = {}
        for k, (s, cnt) in best.items():
            line = (sla.get(s["id"]) or [0])[0]
            if line in PROF:
                line = -1                        # all profession spells in one group
            elif "DND" in lnames.get(line, ""):
                line = 0                         # client-internal lines ("GENERIC (DND)") -> general
            ic = smap.get(str(s["id"]))
            if str(s["id"]) not in smap:
                want_sp.add(s["id"])
            sbg.setdefault(line, []).append(
                [s["id"], k, s.get("rank") or "", s.get("cost") or 0, s.get("power") or "",
                 s.get("range") or 0, s.get("cooldown_ms") or 0, ic or "", cnt])
        spellbook = []
        for line, lst in sorted(sbg.items(), key=lambda kv: (kv[0] == -1, kv[0] == 0, lnames.get(kv[0], ""))):
            lst.sort(key=lambda x: x[1])
            spellbook.append(["@prof" if line == -1 else lnames.get(line, "") if line else "", lst])
        # ---- buffs ----
        buffs = []
        for a in st.get("auras") or []:
            if not isinstance(a, dict):
                continue
            sid = a.get("spell_id")
            z = zh(a.get("name") or "")
            ic = smap.get(str(sid))
            if sid and str(sid) not in smap:
                want_sp.add(sid)
            buffs.append([sid, z.get("zh") or a.get("name"), a.get("name") or "", z.get("desc") or "",
                          a.get("remaining_sec"), a.get("type") or "buff", a.get("stacks") or 0, ic or ""])
        prof = [[s.get("name"), s.get("value"), s.get("max"), s.get("category"), s.get("id")]
                for s in d.get("skills") or [] if isinstance(s, dict) and s.get("id") in PROF]
        out.append({"n": d.get("n", n), "name": d.get("name", str(n)), "cls": d.get("class", ""),
                    "lvl": st.get("level_num") or 0, "ok": bool(d.get("ok")), "has_sb": "spellbook" in d and
                    d.get("spellbook") is not None, "nsb": len(sb), "sb": spellbook, "rc": rc, "prof": prof,
                    "buffs": buffs, "ts": d.get("skills_ts")})
    _build_icons(want_sp, want_it)
    return {"chars": out, "rep": None}

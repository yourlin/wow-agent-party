"""Computed character sheet (角色属性) — the game API does not expose stats.

Everything is local: data/player_base_stats.json (base stats by race/class/level),
data/classic.db (item_template + spell_template, opened read-only) for gear and buff bonuses.
Formulas are vanilla 1.12 approximations (see README "角色属性").
"""
import json
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = os.path.join(ROOT, "data", "player_base_stats.json")
DB = os.path.join(ROOT, "data", "classic.db")

RACE_OF = {1: 1, 2: 3, 3: 1, 4: 1, 5: 7}            # agent n -> race id (human 1, dwarf 3, gnome 7)
RACE_ZH = {1: "人类", 3: "矮人", 4: "暗夜精灵", 7: "侏儒"}
CLASS_ID = {"warrior": 1, "paladin": 2, "rogue": 4, "priest": 5, "mage": 8}
MANA_CLS = {"paladin", "priest", "mage"}
STATS = ["str", "agi", "sta", "int", "spi"]
ITEM_STAT = {4: "str", 3: "agi", 7: "sta", 5: "int", 6: "spi"}     # item_template stat_type
AURA_STAT = {0: "str", 1: "agi", 2: "sta", 3: "int", 4: "spi"}     # SPELL_AURA_MOD_STAT misc value
RES = ["holy", "fire", "nature", "frost", "shadow", "arcane"]
# estimate constants (agi per 1% crit / dodge, base %, int per 1% spell crit)
MCRIT = {"warrior": (5.0, 20), "paladin": (5.0, 20), "rogue": (5.0, 29), "priest": (5.0, 20), "mage": (5.0, 20)}
DODGE = {"warrior": (0.0, 20), "paladin": (0.65, 20), "rogue": (0.0, 14.5), "priest": (3.18, 20), "mage": (3.45, 20)}
SCRIT = {"paladin": (0.0, 54), "priest": (0.8, 59.2), "mage": (0.2, 59.5)}
TMAP = os.path.join(HERE, "assets", "talent_map.json")   # talent_icons.py：天赋图标、前置天赋、天赋树背景
TDESC = os.path.join(HERE, "assets", "talent_desc.json")  # scripts/fetch_talent_desc.py：每个天赋每一级的效果（中/英）
_tdesc = {"m": None, "d": {}}


def _talent_desc():
    try:
        m = os.path.getmtime(TDESC)
    except OSError:
        return {}
    if _tdesc["m"] != m:
        try:
            _tdesc["d"], _tdesc["m"] = json.load(open(TDESC, encoding="utf-8")), m
        except (OSError, ValueError):
            return _tdesc["d"]
    return _tdesc["d"]
_tmap = {"m": None, "d": {}}


def _talent_map():
    try:
        m = os.path.getmtime(TMAP)
    except OSError:
        return {}
    if _tmap["m"] != m:
        try:
            _tmap["d"], _tmap["m"] = json.load(open(TMAP)), m
        except (OSError, ValueError):
            return {}
    return _tmap["d"]


def _db():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def _rows(con, table, key, ids):
    ids = sorted({int(i) for i in ids if i})
    if not ids:
        return {}
    con.row_factory = sqlite3.Row
    q = f"select * from {table} where {key} in ({','.join('?' * len(ids))})"
    return {r[key]: dict(r) for r in con.execute(q, ids)}


def compute(data):
    """data = poller data {n: agent dict}. Returns {str(n): sheet}."""
    try:
        base = json.load(open(BASE, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return {"error": f"player_base_stats.json: {e}"}
    eq_ids, sp_ids = set(), set()
    for d in data.values():
        for it in ((d.get("equipment") or {}).get("slots") or {}).values():
            if it and it.get("id"):
                eq_ids.add(it["id"])
        for a in (d.get("status") or {}).get("auras") or []:
            if isinstance(a, dict) and a.get("spell_id"):
                sp_ids.add(a["spell_id"])
    try:
        con = _db()
        items, spells = _rows(con, "item_template", "entry", eq_ids), _rows(con, "spell_template", "Id", sp_ids)
        con.close()
    except Exception as e:  # noqa: BLE001
        return {"error": f"classic.db: {e}"}
    out = {}
    for n, d in data.items():
        if d.get("ok"):
            out[str(n)] = sheet(n, d, base, items, spells)
            if "error" not in out[str(n)]:
                out[str(n)].update(skills_talents(d))
    return out


def sheet(n, d, base, items, spells):
    st = d.get("status") or {}
    cls, lvl = d.get("class"), st.get("level_num") or 0
    race, cid = RACE_OF.get(n), CLASS_ID.get(cls)
    gaps = []
    bs = (base.get("levelstats", {}).get(f"{race}-{cid}") or {}).get(str(lvl))
    bc = (base.get("classlevel", {}).get(str(cid)) or {}).get(str(lvl))
    if not bs or not bc:
        return {"error": f"无基础属性数据（种族 {race} 职业 {cid} 等级 {lvl}）"}
    gear = {k: 0 for k in STATS}
    buff = {k: 0 for k in STATS}
    armor_g, res, wep, block = 0, {k: 0 for k in RES}, {}, 0
    for slot, it in ((d.get("equipment") or {}).get("slots") or {}).items():
        if not it or not it.get("id"):
            continue
        r = items.get(it["id"])
        if not r:
            gaps.append(f"物品 {it['id']} 不在本地数据库")
            continue
        armor_g += r.get("armor") or 0
        block += r.get("block") or 0
        for k in RES:
            res[k] += r.get(f"{k}_res") or 0
        for i in range(1, 11):
            t, v = r.get(f"stat_type{i}"), r.get(f"stat_value{i}")
            if v and t in ITEM_STAT:
                gear[ITEM_STAT[t]] += v
        # 随机后缀（"of the Owl" +6 智力 +6 精神）：接口 suffix.stats，2026-12-08 起算进装备属性
        for s in (it.get("suffix") or {}).get("stats") or []:
            k = {"strength": "str", "agility": "agi", "stamina": "sta", "intellect": "int", "spirit": "spi"}.get(s.get("stat"))
            if k and s.get("value"):
                gear[k] += s["value"]
        if slot in ("main_hand", "off_hand", "ranged") and r.get("dmg_max1"):
            lo = sum(r.get(f"dmg_min{i}") or 0 for i in range(1, 6))
            hi = sum(r.get(f"dmg_max{i}") or 0 for i in range(1, 6))
            wep[slot] = {"lo": lo, "hi": hi, "spd": (r.get("delay") or 0) / 1000.0, "name": r.get("name"), "sub": r.get("subclass")}
    # buffs from spell_template (aura 29 stat, 22 resistance/armor, 99 melee AP, 124 ranged AP)
    armor_b, ap_b, rap_b, used = 0, 0, 0, []
    for a in st.get("auras") or []:
        sp = spells.get((a or {}).get("spell_id")) if isinstance(a, dict) else None
        if not sp:
            continue
        eff = []
        for i in (1, 2, 3):
            au, v, mv = sp.get(f"EffectApplyAuraName{i}"), (sp.get(f"EffectBasePoints{i}") or 0) + 1, sp.get(f"EffectMiscValue{i}")
            if au == 29 and (mv in AURA_STAT or mv == -1):
                for k in ([AURA_STAT[mv]] if mv in AURA_STAT else STATS):
                    buff[k] += v
                eff.append(f"+{v} {'全属性' if mv == -1 else STAT_ZH[AURA_STAT[mv]]}")
            elif au == 22 and mv:
                if mv & 1:
                    armor_b += v; eff.append(f"+{v} 护甲")
                for j, k in enumerate(RES):
                    if mv & (2 << j):
                        res[k] += v; eff.append(f"+{v} {k}")
            elif au == 99:
                ap_b += v; eff.append(f"+{v} 攻击强度")
            elif au == 124:
                rap_b += v; eff.append(f"+{v} 远程攻击强度")
        if eff:
            used.append([a.get("spell_id"), " ".join(eff)])
    tot = {k: bs[k] + gear[k] + buff[k] for k in STATS}
    racial = None
    if race == 7:                       # gnome Expansive Mind: +5% intellect
        tot["int"] = int(tot["int"] * 1.05); racial = "侏儒 心灵之力：智力 +5%"
    elif race == 1:                     # human The Human Spirit: +5% spirit
        tot["spi"] = int(tot["spi"] * 1.05); racial = "人类 人类精魂：精神 +5%"
    sta, intel, agi, stre, spi = tot["sta"], tot["int"], tot["agi"], tot["str"], tot["spi"]
    hp = bc["hp"] + min(20, sta) + max(0, sta - 20) * 10
    mana = bc["mana"] + min(20, intel) + max(0, intel - 20) * 15 if cls in MANA_CLS else None
    armor = armor_g + agi * 2 + armor_b
    if cls in ("warrior", "paladin"):
        ap = stre * 2 + lvl * 3 - 20
    elif cls == "rogue":
        ap = stre + agi + lvl * 2 - 20
    else:
        ap = stre - 10
    ap = max(0, ap + ap_b)
    rap = max(0, lvl + agi - 10 + rap_b) if cls in ("warrior", "rogue") else None

    def wstat(w, apv):
        if not w or not w["spd"]:
            return None
        bonus = apv / 14.0 * w["spd"]
        return {"lo": round(w["lo"] + bonus), "hi": round(w["hi"] + bonus), "spd": w["spd"],
                "dps": round((w["lo"] + w["hi"]) / 2 / w["spd"] + apv / 14.0, 1),
                "raw": round((w["lo"] + w["hi"]) / 2 / w["spd"], 1), "name": w["name"]}
    mh = wstat(wep.get("main_hand"), ap)
    oh = wstat(wep.get("off_hand"), ap)
    if oh:
        oh = {**oh, "dps": round(oh["dps"] * 0.5, 1)}          # off-hand penalty 50%
    rg = wstat(wep.get("ranged"), rap if rap is not None else 0) if cls in ("warrior", "rogue") else None
    if not mh:
        mh = {"lo": round(1 + ap / 14 * 2), "hi": round(2 + ap / 14 * 2), "spd": 2.0, "dps": round(0.75 + ap / 14, 1), "raw": 0.8, "name": "徒手"}
    cb, cr = MCRIT[cls]
    db_, dr = DODGE[cls]
    out = {
        "race": RACE_ZH.get(race, "?"), "lvl": lvl, "racial": racial,
        "stats": {k: [bs[k], gear[k], buff[k], tot[k]] for k in STATS},
        "hp": hp, "hp_base": bc["hp"], "mana": mana, "mana_base": bc["mana"] if cls in MANA_CLS else None,
        "mana_live": (st.get("power") or {}).get("max") if (st.get("power") or {}).get("type") == "mana" else None,
        "armor": armor, "armor_gear": armor_g, "armor_buff": armor_b, "block": block, "res": res,
        "ap": ap, "ap_buff": ap_b, "rap": rap, "mh": mh, "oh": oh, "rg": rg,
        "crit": round(cb + agi / cr, 2), "dodge": round(max(0.0, db_ + agi / dr), 2),
        "parry": 5.0 if cls in ("warrior", "paladin", "rogue") else None,
        "buffs": used, "gaps": gaps,
    }
    if cls in SCRIT:
        b, r = SCRIT[cls]
        out["scrit"] = round(b + intel / r, 2)
    if cls in ("priest", "mage"):
        out["regen"] = round((12.5 + spi / 4) * 2.5, 1)
    elif cls == "paladin":
        out["regen"] = round((15 + spi / 5) * 2.5, 1)
    return out


STAT_ZH = {"str": "力量", "agi": "敏捷", "sta": "耐力", "int": "智力", "spi": "精神"}


# ---------------- skills / talents (polled every 5 min by poll.py) ----------------
SKILL_ZH = {"Axes": "单手斧", "Two-Handed Axes": "双手斧", "Maces": "单手锤", "Two-Handed Maces": "双手锤",
            "Swords": "单手剑", "Two-Handed Swords": "双手剑", "Staves": "法杖", "Daggers": "匕首",
            "Polearms": "长柄武器", "Fist Weapons": "拳套", "Bows": "弓", "Guns": "枪械", "Crossbows": "弩",
            "Thrown": "投掷武器", "Wands": "魔杖", "Unarmed": "徒手", "Defense": "防御",
            "Cooking": "烹饪", "First Aid": "急救", "Fishing": "钓鱼",
            "Mining": "采矿", "Herbalism": "草药学", "Skinning": "剥皮", "Alchemy": "炼金术", "Blacksmithing": "锻造",
            "Engineering": "工程学", "Leatherworking": "制皮", "Tailoring": "裁缝", "Enchanting": "附魔"}
TREES = {"warrior": ["武器", "狂怒", "防护"], "paladin": ["神圣", "防护", "惩戒"], "rogue": ["刺杀", "战斗", "敏锐"],
         "priest": ["戒律", "神圣", "暗影"], "mage": ["奥术", "火焰", "冰霜"]}
# the talents tool reports mage Arcane + Fire both as tab 0 → split Arcane out by name
MAGE_ARCANE = {"Arcane Subtlety", "Arcane Focus", "Improved Arcane Missiles", "Wand Specialization",
               "Magic Absorption", "Arcane Concentration", "Magic Attunement", "Improved Arcane Explosion",
               "Arcane Resilience", "Improved Mana Shield", "Improved Counterspell", "Arcane Meditation",
               "Presence of Mind", "Arcane Mind", "Arcane Instability", "Arcane Power"}


def skills_talents(d):
    sk = d.get("skills")
    out = {"skills_ts": d.get("skills_ts")}
    if isinstance(sk, list):
        def pick(cat):
            return [[SKILL_ZH.get(x.get("name"), x.get("name")), x.get("value") or 0, x.get("max") or 0, x.get("name")]
                    for x in sk if x.get("category") == cat
                    and not any(w in (x.get("name") or "") for w in ("Racial", "Language"))]
        wep = pick(6)
        wep.sort(key=lambda r: (r[3] == "Defense", r[3] == "Unarmed", -r[1]))
        out["weapons"] = wep
        out["prof"] = pick(11)
        out["prof2"] = pick(9)
        out["lines"] = [x.get("name") for x in sk if x.get("category") == 7]
    tl = d.get("talents")
    if isinstance(tl, dict):
        cls = d.get("class")
        pts, learned, grid = [0, 0, 0], [], []
        TM = _talent_map()
        TT, TB = TM.get("talents") or {}, TM.get("tabs") or {}
        TD = _talent_desc()

        def _desc(tid, r, m):
            """用户 2026-11-23「鼠标悬浮显示天赋效果」：[中文名, 当前级 [中,英], 下一级 [中,英]]（没点时当前级为空）。"""
            e = TD.get(str(tid)) or {}
            d = e.get("d") or []
            cur = d[r - 1] if 0 < r <= len(d) else None
            nxt = d[r] if r < m and r < len(d) else None
            return [e.get("zh"), cur, nxt]
        pos = {}                                     # talent_id -> (tier, col)，给前置箭头用
        for t in tl.get("talents") or []:
            pos[t.get("talent_id")] = (t.get("tier") or 0, t.get("col") or 0)
        bg = [None, None, None]
        for t in tl.get("talents") or []:
            tab = t.get("tab") or 0
            if cls == "mage":
                tab = 0 if t.get("name") in MAGE_ARCANE else (1 if tab == 0 else tab)
            r = t.get("rank") or 0
            if 0 <= tab < 3:
                # 用户 2026-11-23：天赋显示和游戏里的天赋树一致：行 × 列、游戏图标、前置箭头、树背景
                info = TT.get(str(t.get("talent_id"))) or {}
                req = info.get("req")
                rp = pos.get(req[0]) if req else None
                grid.append([tab, t.get("tier") or 0, t.get("col") or 0, t.get("name"), r, t.get("max_rank") or 0,
                             info.get("icon"), [rp[0], rp[1], req[1]] if rp else None,
                             _desc(t.get("talent_id"), r, t.get("max_rank") or 0)])
                if bg[tab] is None and info.get("tab") is not None:
                    bg[tab] = TB.get(str(info["tab"]))
            if 0 <= tab < 3 and r:
                pts[tab] += r
                learned.append([tab, t.get("name"), r, t.get("max_rank") or 0, t.get("tier") or 0,
                                _desc(t.get("talent_id"), r, t.get("max_rank") or 0)])
        learned.sort(key=lambda x: (x[0], x[4]))
        out["tal"] = {"trees": TREES.get(cls, ["1", "2", "3"]), "pts": pts, "free": tl.get("free_points") or 0,
                      "total": tl.get("total_points") or sum(pts), "lvl": tl.get("level"), "learned": learned, "grid": grid, "bg": bg}
    rp = d.get("reputation")
    if isinstance(rp, list):      # reputation 工具（每 5 分钟）：[中文名, 等级中文, 等级内进度, 等级上限, 英文名, 等级英文]
        out["rep"] = [[FACTION_ZH.get(f.get("name"), f.get("name")), RANK_ZH.get(f.get("rank"), f.get("rank")),
                       f.get("value") or 0, f.get("max") or 0, f.get("name"), f.get("rank")]
                      for f in sorted(rp, key=lambda f: -(f.get("standing") or 0)) if not f.get("inactive")]
    return out


RANK_ZH = {"hated": "仇恨", "hostile": "敌对", "unfriendly": "冷淡", "neutral": "中立", "friendly": "友善",
           "honored": "尊敬", "revered": "崇敬", "exalted": "崇拜"}
FACTION_ZH = {"Stormwind": "暴风城", "Ironforge": "铁炉堡", "Darnassus": "达纳苏斯", "Gnomeregan Exiles": "诺莫瑞根流亡者",
              "Alliance": "联盟", "Darkspear Trolls": "暗矛巨魔", "Orgrimmar": "奥格瑞玛", "Thunder Bluff": "雷霆崖",
              "Undercity": "幽暗城", "Booty Bay": "藏宝海湾", "Ratchet": "棘齿城", "Gadgetzan": "加基森",
              "Everlook": "永望镇", "Steamwheedle Cartel": "热砂港", "Argent Dawn": "银色黎明", "Timbermaw Hold": "木喉要塞",
              "Silverwing Sentinels": "银翼哨兵", "Stormpike Guard": "雷矛卫队", "The League of Arathor": "阿拉索联军",
              "Cenarion Circle": "塞纳里奥议会", "Thorium Brotherhood": "瑟银兄弟会", "Hydraxian Waterlords": "海达希亚水元素",
              "Wintersaber Trainers": "冬刃豹训练师", "Bloodsail Buccaneers": "血帆海盗", "Zandalar Tribe": "赞达拉部族"}

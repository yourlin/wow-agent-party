"""Class behaviour: auras, buffs (only useful ones), conjuring, combat spells, healing."""

from spells_util import best_rank  # noqa: E402

MANA_CLASSES = {"paladin", "priest", "mage", "warlock", "hunter", "druid", "shaman"}
MELEE_CLASSES = {"warrior", "rogue", "paladin"}

# (spell name, who should get it). "self" | "all" | "mana" | "melee"
BUFFS = {
    "priest": [("Power Word: Fortitude", "all"), ("Inner Fire", "self")],
    "mage": [("Arcane Intellect", "mana"), ("Frost Armor", "self"), ("Ice Armor", "self"),
             ("Mage Armor", "self")],
    "paladin": [("Blessing of Might", "melee"), ("Blessing of Wisdom", "caster")],
    "warrior": [("Battle Shout", "self")],
    "warlock": [("Demon Skin", "self"), ("Demon Armor", "self")],
}
AURAS = {"paladin": ["Devotion Aura", "Retribution Aura"]}
SEALS = {"paladin": ["Seal of Righteousness"]}

# opener / filler damage spells in priority order
DAMAGE = {
    "mage": ["Frostbolt", "Fireball", "Arcane Missiles"],
    "priest": ["Shadow Word: Pain", "Smite", "Mind Blast"],
    "warlock": ["Corruption", "Immolate", "Shadow Bolt"],
    "warrior": ["Heroic Strike"],
    "rogue": ["Sinister Strike"],
    "paladin": ["Judgement"],
}
HEALS = {"priest": ["Power Word: Shield", "Lesser Heal", "Heal", "Renew"],
         "paladin": ["Holy Light"]}
CONJURE = {"mage": ["Conjure Water", "Conjure Food"]}
DRINK_WORDS = ("Water", "Milk", "Juice", "Mana", "Ice Cold")
FOOD_WORDS = ("Bread", "Muffin", "Bleu", "Cheese", "Meat", "Jerky", "Apple", "Biscuit",
              "Melon", "Roll", "Ration", "Fish", "Mutton", "Venison", "Steak")


def best_rank(spellbook, name):
    """Highest-rank spell id for a name, or None."""
    cands = [s for s in spellbook if s["name"] == name]
    if not cands:
        return None

    def rank_num(s):
        r = "".join(ch for ch in (s.get("rank") or "") if ch.isdigit())
        return int(r) if r else 0
    return max(cands, key=rank_num)


def wants_buff(target_cls, who):
    if who == "all":
        return True
    if who == "mana":
        return target_cls in MANA_CLASSES
    if who == "melee":
        return target_cls in {"warrior", "rogue"} or target_cls == "paladin"
    if who == "caster":
        return target_cls in {"priest", "mage", "warlock"}
    return False

# seconds to wait after starting a cast (rank-1 values, a bit of slack)
CAST_TIME = {"Smite": 2.7, "Fireball": 1.8, "Frostbolt": 1.8, "Shadow Bolt": 2.0,
             "Mind Blast": 1.7, "Lesser Heal": 1.8, "Holy Light": 2.7, "Heal": 3.2,
             "Immolate": 2.2, "Arcane Missiles": 3.3}


# ---- skill rotation (priority, cooldown, combo) -------------------------
# (spell, cooldown_s when the spellbook has none, rule)
# rules: "combo5" = Eviscerate once 5 Sinister Strikes built combo; "dot" = once per target;
#        "mana70" = only when mana ≥ 70%; None = always.
ROTATION = {
    # 用户 2026-11-20：战士原来只有 Heroic Strike（还被怒气单位的 bug 挡住），补上 Rend（流血，同一目标不重复上）
    # 用户 2026-11-21「追求最大伤害」：怒气低时先 Bloodrage；身边 ≥2 只怪 Thunder Clap；Rend 只上在血多的怪上；
    # Heroic Strike 只花多余的怒气，不抢 Rend。Overpower 只有敌人躲闪后才能放，API 不给躲闪事件，没法预先判断
    # （上线 3 分钟 8 次里 7 次被拒），不放进循环
    "warrior": [("Bloodrage", 60, "bloodrage"), ("Thunder Clap", 4, "aoe2"),
                ("Rend", 0, "dot"), ("Heroic Strike", 0, "rage_dump")],
    # 用户 2026-11-21「盗贼多用背刺」：拿匕首、站在怪背后就用 Backstab 攒连击点（能量不够就等，不退回 Sinister Strike），
    # 不在背后或背刺刚被拒才用 Sinister Strike；血多的怪 2 星先上 Slice and Dice；5 星（或怪快死时 2 星以上）Eviscerate
    # 用户 2026-12-01「打精英怪，盗贼应该多用打晕到控制技能，例如肾击」：精英目标 3 星以上先 Kidney Shot（30 级学，20 秒冷却），
    # 晕住期间坦克少挨打；Cheap Shot（26 级）在 tactics.rogue_stealth_open 里给精英开场用
    "rogue":   [("Kidney Shot", 20, "elite_stun"), ("Slice and Dice", 0, "snd"), ("Eviscerate", 0, "finisher"),
                ("Backstab", 0, "behind"),
                ("Sinister Strike", 0, "notbehind")],
    # 用户 2026-11-20 21:3x：法师主力是寒冰箭（无冷却，一发接一发），一般不放奥术飞弹；瞬发的火焰冲击穿插在
    # 寒冰箭之后（冰环冻住时也是先寒冰箭、紧接火焰冲击、再继续寒冰箭）。"afterbolt" = 上一个循环技能是寒冰箭时才放
    "mage":    [("Fire Blast", 8, "afterbolt"), ("Frostbolt", 0, None), ("Fireball", 0, None)],
    # 牧师是 A 队治疗：输出只花多出来的蓝（SW:P ≥40%、Mind Blast ≥50%、Smite ≥70%），留蓝给治疗
    "priest":  [("Shadow Word: Pain", 18, "dot"), ("Mind Blast", 8, "mana50"), ("Smite", 0, "mana70")],
    "paladin": [("Seal of Righteousness", 0, "noseal"), ("Judgement", 10, "seal")],
}


def _has_seal(st):
    """True/False when status carries auras; None when it doesn't (then don't gate on seals)."""
    if "auras" not in st:
        return None
    return any((a.get("name") if isinstance(a, dict) else str(a)).startswith("Seal of")
               for a in st.get("auras") or [])


MELEE_SKILLS = {"Sinister Strike", "Eviscerate", "Gouge", "Backstab", "Heroic Strike", "Rend", "Hamstring",
                "Crusader Strike", "Overpower", "Revenge", "Sunder Armor", "Kidney Shot", "Cheap Shot"}
REACTIVE = {"Overpower", "Revenge"}          # 只有触发条件满足才能放：服务器拒绝时短暂退避，不算连续失败
DOT_DUR = {"Shadow Word: Pain": 18, "Rend": 12}
COMBO_BUILDERS = {"Sinister Strike", "Backstab"}
COMBO_SPENDERS = {"Eviscerate", "Slice and Dice", "Kidney Shot"}


def _aura_names(st):
    return {(a.get("name") if isinstance(a, dict) else str(a)) for a in st.get("auras") or []}


def target_hp(m):
    e = m.__dict__.get("_tgt_ent") or {}
    return (e.get("hp") or {}).get("pct", 100) or 0


def is_behind(m):
    """站在目标背后半圈里（目标朝向的反方向，留 ~10° 余量）。拿不到朝向时按不在背后算。"""
    import math
    e = m.__dict__.get("_tgt_ent") or {}
    f, tp = e.get("facing"), e.get("pos")
    try:
        me = m.pos
    except Exception:   # noqa: BLE001
        return False
    if f is None or not tp:
        return False
    dx, dy = me[0] - tp[0], me[1] - tp[1]
    d = math.hypot(dx, dy)
    if d < 0.3:
        return False
    return (math.cos(f) * dx + math.sin(f) * dy) / d < -0.17


def mh_is_dagger(m, now):
    """主手是不是匕首（item_info subclass 15），5 分钟缓存。"""
    c = m.__dict__.get("_mh_dagger")
    if c and now - c[0] < 300:
        return c[1]
    val = False
    try:
        eq = m.a.call("equipment") or {}
        slots = eq.get("slots", {}) if isinstance(eq, dict) else {}
        mh = slots.get("main_hand") or {}
        iid = mh.get("id") or mh.get("item") or mh.get("entry")
        if iid:
            inf = m.a.call("item_info", item=iid) or {}
            val = inf.get("subclass_id") == 15 or "dagger" in str(inf.get("subclass", "")).lower()
    except Exception:   # noqa: BLE001
        val = bool(c and c[1])
    m._mh_dagger = (now, val)
    return val


def _rule_ok(m, st, now, name, rule, eid, cur, scale):
    """Rules added 2026-11-21 (warrior / rogue / priest damage rotations). True = allowed."""
    combo = m.__dict__.get("_combo", 0)
    dots = m.__dict__.get("_dots", {})
    if rule == "bloodrage":          # 怒气低、血量够、在战斗中
        return st.get("combat") and cur < 20 and (st.get("hp_pct", 100) or 0) > 60
    if rule == "reactive":
        return True
    if rule == "aoe2":               # 8 码内 ≥2 只怪在打我
        # P236：Thunder Clap 只能在战斗姿态放（code 86 ONLY_SHAPESHIFT）；P222 让坦克战士站防御姿态，此时不放
        if "Defensive Stance" in _aura_names(st):
            return False
        n = len([a for a in st.get("attacker_details") or [] if (a.get("distance") or 99) <= 8])
        return n >= 2
    if rule == "rage_dump":          # 多余怒气：≥30，或 Rend 已经在目标身上时 ≥20
        return cur >= 30 or (cur >= 20 and dots.get(("Rend", eid), 0) > now)
    if rule == "snd":                # 2 星、身上没有 SnD、怪血还多（短战斗不值得）
        return combo >= 2 and "Slice and Dice" not in _aura_names(st) and target_hp(m) >= 70 \
            and m.__dict__.get("_snd_until", 0) < now
    if rule == "elite_stun":         # 精英（或 2 只以上在打队伍时的主目标）3 星以上、怪血 >25%、能被晕
        e = m.__dict__.get("_tgt_ent") or {}
        if not e.get("elite") or combo < 3 or target_hp(m) <= 25:
            return False
        try:
            import tactics as _T
            return _T.cc_allowed(e.get("name", ""), "Kidney Shot")
        except Exception:   # noqa: BLE001
            return True
    if rule == "finisher":           # 5 星；怪快死了（≤30%）2 星以上就收尾，别把连击点浪费在尸体上
        return combo >= 5 or (combo >= 2 and target_hp(m) <= 30)
    if rule in ("behind", "notbehind"):
        back = m.__dict__.get("_bs_fail_t", 0) < now - 4 and is_behind(m) and mh_is_dagger(m, now)
        return back if rule == "behind" else not back
    if rule == "mana50":
        mx = max(1, (st.get("power") or {}).get("max", 1))
        return cur / mx >= 0.5
    return True


def pick_spell(m, st, now, eid):
    """Highest-rank known spell that is off cooldown, affordable and whose rule allows it."""
    book = m.spells()
    cd = m.__dict__.setdefault("_cd", {})
    dots = m.__dict__.setdefault("_dots", {})
    pw = st.get("power", {})
    cur, mx = pw.get("cur", 0), max(1, pw.get("max", 1))
    # 用户 2026-11-20「战士打怪好像没怎么放技能」：spellbook 里怒气技能的 cost 是 1/10 怒气（Heroic Strike 150 =
    # 15 怒气），status.power 是实际怒气（0–100）。原来直接比，Heroic Strike / Thunder Clap 永远「不够怒气」，
    # Rend / Battle Shout 只有满怒气才放，战士基本只在平砍
    scale = 10 if pw.get("type") == "rage" else 1
    for name, cd_s, rule in ROTATION.get(m.cls, []):
        sp = best_rank(book, name)
        if not sp:
            continue
        if cd.get(name, 0) > now:
            continue
        if sp.get("cost", 0) / scale > cur:
            continue
        if rule == "combo5" and m.__dict__.get("_combo", 0) < 5:
            continue
        if rule == "dot" and dots.get((name, eid), 0) > now:
            continue
        if rule == "dot" and name == "Rend" and target_hp(m) < 50:
            continue                             # 快死的怪不上流血
        if rule == "dot" and name == "Shadow Word: Pain" and (cur / mx < 0.4 or target_hp(m) < 50):
            continue
        if rule == "mana70" and cur / mx < 0.7:
            continue
        if not _rule_ok(m, st, now, name, rule, eid, cur, scale):
            continue
        try:                                     # 冷却 / 能量 / 被控等预检不过的跳过，换下一个能放的
            import castgate as _g
            if _g.check(m, name) not in (None, "公共冷却", "正在读条"):
                continue
        except Exception:   # noqa: BLE001
            pass
        if rule == "afterbolt" and m.__dict__.get("_last_rot") != "Frostbolt":
            continue
        # 射程：目标在技能射程外时先不放（Judgement 只有 10 码，以前 30–50 码外就在放，一律失败）。
        # range 0 的近战技能按 5 码算；Seal 这类对自己放的 range 0 技能不受影响
        d = m.__dict__.get("_tgt_dist")
        if d is not None:
            rng = sp.get("range") or 0
            if (rng and d > rng + 1) or (not rng and name in MELEE_SKILLS and d > 5.5):
                continue
        # P22：Judgement 会消耗 Seal；身上没有 Seal 时先上 Seal，有 Seal 才 Judgement
        if rule in ("seal", "noseal"):
            hs = _has_seal(st)
            if hs is None:
                if rule == "noseal":
                    continue                     # 拿不到 auras：保持旧行为（开战时上一次 Seal）
            elif hs != (rule == "seal"):
                continue
        return name, sp, cd_s
    return None, None, 0


def mark_cast(m, name, sp, cd_s, eid, now):
    """Update cooldown / dot / combo bookkeeping after a successful cast."""
    cd = m.__dict__.setdefault("_cd", {})
    dots = m.__dict__.setdefault("_dots", {})
    cdms = sp.get("cooldown_ms") or 0
    if cdms or cd_s:
        cd[name] = now + (cdms / 1000 if cdms else cd_s)
    m._last_rot = name
    if name in DOT_DUR:
        dots[(name, eid)] = now + DOT_DUR[name]
    if name in COMBO_BUILDERS:
        m._combo = m.__dict__.get("_combo", 0) + 1
    if name == "Slice and Dice":
        m._snd_until = now + 6 + 3 * max(1, m.__dict__.get("_combo", 1))
    if name in COMBO_SPENDERS:
        m._combo = 0

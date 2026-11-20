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
    "warrior": [("Rend", 0, "dot"), ("Heroic Strike", 0, None)],
    "rogue":   [("Eviscerate", 0, "combo5"), ("Sinister Strike", 0, None)],
    # 用户 2026-11-20 21:3x：法师主力是寒冰箭（无冷却，一发接一发），一般不放奥术飞弹；瞬发的火焰冲击穿插在
    # 寒冰箭之后（冰环冻住时也是先寒冰箭、紧接火焰冲击、再继续寒冰箭）。"afterbolt" = 上一个循环技能是寒冰箭时才放
    "mage":    [("Fire Blast", 8, "afterbolt"), ("Frostbolt", 0, None), ("Fireball", 0, None)],
    "priest":  [("Shadow Word: Pain", 18, "dot"), ("Mind Blast", 8, None), ("Smite", 0, None)],
    "paladin": [("Seal of Righteousness", 0, "noseal"), ("Judgement", 10, "seal")],
}


def _has_seal(st):
    """True/False when status carries auras; None when it doesn't (then don't gate on seals)."""
    if "auras" not in st:
        return None
    return any((a.get("name") if isinstance(a, dict) else str(a)).startswith("Seal of")
               for a in st.get("auras") or [])


MELEE_SKILLS = {"Sinister Strike", "Eviscerate", "Gouge", "Backstab", "Heroic Strike", "Rend", "Hamstring",
                "Crusader Strike", "Overpower", "Revenge", "Sunder Armor"}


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
        if rule == "mana70" and cur / mx < 0.7:
            continue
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
    if name == "Shadow Word: Pain":
        dots[(name, eid)] = now + 18
    if name == "Sinister Strike":
        m._combo = m.__dict__.get("_combo", 0) + 1
    if name == "Eviscerate":
        m._combo = 0

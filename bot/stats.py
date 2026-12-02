"""Combat statistics estimates (the API has no combat log: damage/heal values are estimated).

damage dealt  ≈ mob max HP (server DB) split among party members who fought the same mob
damage taken  ≈ % of own HP lost during the fight × estimated max HP (class/level base HP + stamina)
healing       ≈ spell base heal (server DB); overheal = part above the target's missing HP
Records go to bot/combat.jsonl; metrics/recorder.py loads them into metrics.db (fights, heals).
"""
import json
import os
import time

_D = json.load(open(os.path.join(os.path.dirname(__file__), "combat_data.json")))
JOURNAL = os.path.join(os.path.dirname(__file__), "combat.jsonl")
CLASS_ID = {"warrior": 1, "paladin": 2, "hunter": 3, "rogue": 4, "priest": 5, "shaman": 7, "mage": 8,
            "warlock": 9, "druid": 11}
RACE_ID = {"Linyeshone": 1, "Linyeshtwo": 3, "Linyeshthree": 1, "Linyeshfour": 1, "Linyeshfive": 7}


def max_hp(name, cls, level):
    c, r = CLASS_ID.get(cls), RACE_ID.get(name, 1)
    base = (_D["base_hp"].get(str(c)) or {}).get(str(level)) or 50
    sta = (_D["stamina"].get(f"{r}-{c}") or {}).get(str(level)) or 20
    return base + min(20, sta) + max(0, sta - 20) * 10


def mob_hp(name):
    return _D["mob_hp"].get(name) or 0


# P733：spell_heal 表里没有 Renew（HoT，15 秒合计量），Renew 治疗一直不入账。1-10 级的 spell id → 总治疗量
_HOT_HEAL = {"139": 45.0, "6074": 100.0, "6075": 175.0, "6076": 245.0, "6077": 315.0, "6078": 400.0,
             "10927": 510.0, "10928": 650.0, "10929": 810.0, "25315": 970.0}


def heal_amount(spell_id):
    return _D["spell_heal"].get(str(spell_id)) or _HOT_HEAL.get(str(spell_id)) or 0


def _write(rec):
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def record_fight(m, eid, rec, killed):
    if not rec.get("target"):
        return
    dur = max(1.0, time.time() - rec["t0"])
    if killed and rec.get("gone") and not rec.get("t_hit"):
        killed = False                  # 没见它掉过血就从视野里消失了：不算击杀（以前会白送一份伤害）
    mhp = max_hp(m.name, m.cls, m.level)
    _write({"type": "fight", "ts": time.strftime("%Y-%m-%d %H:%M:%S"), "name": m.name, "cls": m.cls,
            "level": m.level, "target_id": eid, "target": rec["target"], "mob_level": rec["mob_level"],
            "mob_hp": mob_hp(rec["target"]), "dur": round(dur, 1), "killed": bool(killed),
            "hp_lost_pct": round(rec["lost"], 1), "dmg_taken": round(rec["lost"] / 100 * mhp),
            "max_hp_est": mhp, "engaged": bool(killed or rec.get("engaged") or rec["lost"] > 0),
            "unreachable": bool(rec.get("unreachable")),
            # 真正交手时间：怪第一次掉血 → 死亡/消失（dur 还含走过去的时间）
            "approach": round(rec["t_hit"] - rec["t0"], 1) if rec.get("t_hit") else None,
            "combat_dur": round((rec.get("t_end") or time.time()) - rec["t_hit"], 1) if rec.get("t_hit") else None,
            "hp_hit": rec.get("hp_hit"), "hp_end": 0 if killed and not rec.get("gone") else rec.get("hp_mob"),
            "gone": bool(rec.get("gone"))})


def record_heal(m, spell_name, spell_id, target_name, target_cls, target_level, target_hp_pct):
    amt = heal_amount(spell_id)
    if not amt:
        return
    mhp = max_hp(target_name, target_cls, target_level)
    missing = max(0.0, (100 - (target_hp_pct or 100)) / 100 * mhp)
    eff = min(amt, missing)
    _write({"type": "heal", "ts": time.strftime("%Y-%m-%d %H:%M:%S"), "name": m.name, "cls": m.cls,
            "spell": spell_name, "target": target_name, "heal": round(amt), "effective": round(eff),
            "overheal": round(amt - eff)})

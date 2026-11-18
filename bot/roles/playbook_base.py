"""Default party playbook: who plays which role, and the per-fight assignments.

A party file (roles/party_A.py / party_B.py) does `from roles.playbook_base import *` and overrides.
Owned by: the party's commander agent edits ONLY its own roles/party_<X>.py.
The leader thread calls assign_roles() whenever the roster changes (regroup, someone offline/dead/
revived, level-up) and fight_plan() at the start of each fight and when the battlefield changes.
"""
import time

HEALER_ORDER = ["priest", "druid", "shaman", "paladin"]
TANK_ORDER = ["warrior", "paladin", "druid"]
RANGED = {"mage", "priest", "warlock", "hunter"}
CC_BY_CLASS = {"mage": ["Polymorph"], "rogue": ["Gouge"], "paladin": ["Hammer of Justice"],
               "priest": ["Shackle Undead"]}
INTERRUPT_BY_CLASS = {"rogue": "Kick", "warrior": "Pummel", "mage": "Counterspell", "shaman": "Earth Shock"}
CASTER_WORDS = ("Mage", "Seer", "Shaman", "Geomancer", "Mystic", "Priest", "Shadowcaster", "Warlock",
                "Conjurer", "Necromancer", "Acolyte", "Oracle", "Witch", "Sorcer", "Cultist", "Magus",
                "Channeler", "Caster", "Druid", "Healer")

# temporary role switches
HEALER_OOM_PCT = 15          # healer below this mana % (or dead) → backup healer takes over
CC_ADDS_FROM = 2             # start crowd control when at least this many mobs are on us
HEALER_SAFE_RANGE = (20, 25)


def alive(x):
    return (x.st.get("life") or {}).get("state") == "alive"


def assign_roles(members):
    """{name: 'healer'|'tank'|'melee'|'ranged'} for the current roster (alive members first)."""
    roles = {}
    pool = [x for x in members if alive(x)] or list(members)
    healer = next((x for c in HEALER_ORDER for x in pool if x.cls == c), None)
    # a paladin only heals if there's no better healer
    if healer:
        roles[healer.name] = "healer"
    rest = [x for x in pool if x.name not in roles]
    tank = next((x for c in TANK_ORDER for x in rest if x.cls == c), None)
    if tank:
        roles[tank.name] = "tank"
    for x in members:
        roles.setdefault(x.name, "ranged" if x.cls in RANGED else "melee")
    return roles


def backup_healer(members, roles):
    """Who heals when the main healer is dead/out of mana (paladin/druid/shaman tank or dps)."""
    for c in ("paladin", "druid", "shaman"):
        for x in members:
            if x.cls == c and alive(x) and roles.get(x.name) != "healer":
                return x
    return None


def healer_down(members, roles):
    h = [x for x in members if roles.get(x.name) == "healer"]
    return not h or not alive(h[0]) or (h[0].st.get("power") or {}).get("pct", 100) < HEALER_OOM_PCT


def is_caster_mob(e):
    return any(w in e.get("name", "") for w in CASTER_WORDS)


def kill_priority(e):
    """Lower sorts first: caster/healer mobs, then the most damaged, then lowest level."""
    return (0 if is_caster_mob(e) else 1, (e.get("hp") or {}).get("pct", 100), e.get("level") or 0)


def puller(members, roles):
    """A ranged DPS pulls; healers never pull; with no ranged DPS the tank pulls (None)."""
    for x in members:
        if roles.get(x.name) == "ranged" and alive(x):
            return x
    return None


def heal_priority(members, roles):
    order = sorted(members, key=lambda x: {"tank": 0, "healer": 1}.get(roles.get(x.name), 2))
    return [x.name for x in order]


def fight_plan(members, roles, enemies, focus_id, cc_ok):
    """Per-fight assignments.
    enemies: hostile, alive mobs on us (from look), focus_id: current focus target.
    cc_ok(mob_name, spell) → bool (immunity check)."""
    plan = {"t": time.time(), "focus": focus_id, "kill_order": [], "cc": {}, "interrupter": None,
            "heal_priority": heal_priority(members, roles)}
    order = sorted(enemies, key=kill_priority)
    plan["kill_order"] = [e["id"] for e in order]
    if order and (focus_id is None or focus_id not in plan["kill_order"]):
        plan["focus"] = order[0]["id"]
    focus = next((e for e in order if e["id"] == plan["focus"]), None)
    adds = [e for e in order if e["id"] != plan["focus"]]
    if len(enemies) >= CC_ADDS_FROM and adds:
        # toughest add gets controlled; one controller per add, never the healer
        for e in sorted(adds, key=lambda e: -(e.get("level") or 0)):
            for x in members:
                if x.name in plan["cc"] or roles.get(x.name) == "healer" or not alive(x):
                    continue
                spell = next((s for s in CC_BY_CLASS.get(x.cls, []) if cc_ok(e["name"], s)), None)
                if spell:
                    plan["cc"][x.name] = (e["id"], spell)
                    break
    if focus and is_caster_mob(focus):
        for x in members:
            if x.cls in INTERRUPT_BY_CLASS and alive(x) and x.name not in plan["cc"]:
                plan["interrupter"] = x.name
                break
    return plan

MOB_LEVEL_ABOVE = 2    # skip quests whose mobs are more than this above the party's lowest level

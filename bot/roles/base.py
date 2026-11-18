"""Default per-character behaviour (shared by every role file).

A character file (roles/<Name>.py) does `from roles.base import *` and overrides only what differs.
The bot calls these hooks; anything not overridden keeps today's behaviour.
Owned by: the character's agent edits ONLY its own roles/<Name>.py (never this file).
"""

# --- resting / survival -----------------------------------------------------
REST_HP = 55            # eat below this HP % (out of combat)
REST_MANA = 35          # drink below this mana %
BANDAGE_HP = 40         # in combat, bandage below this HP % when nobody is hitting us
POTION_HP = 25          # healing potion below this HP %
POTION_MANA = 15        # mana potion below this mana %

# --- positioning --------------------------------------------------------------
RANGED_MIN = 18         # casters keep at least this distance from their target
RANGED_MAX = 27
BEHIND_TARGET = False   # melee: move behind the target (rogues)

# --- healing (only used when the playbook gives this character a healer role) --
HEAL_THRESHOLDS = {}    # spell → HP % threshold, e.g. {"Lesser Heal": 60}
SHIELD_TANK_BELOW = 75  # Power Word: Shield the tank below this HP %

# --- offence --------------------------------------------------------------------
ROTATION = None         # list of (spell, cooldown_s, rule) to override classes.ROTATION; None = default
OPENER = None           # spell to open with (e.g. "Charge"); None = default


def rotation(m, cls_default):
    """Return the rotation list used by this character."""
    return ROTATION if ROTATION is not None else cls_default


def notes():
    return ""

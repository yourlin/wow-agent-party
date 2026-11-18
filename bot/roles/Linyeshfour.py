"""Linyeshfour — human priest, Party A. Playbook role: main healer; damage only when everyone is safe.
Owned by: Linyeshfour's character agent."""
from roles.base import *  # noqa: F401,F403

REST_MANA = 45
RANGED_MIN = 20
RANGED_MAX = 28
HEAL_THRESHOLDS = {"Renew": 75, "Lesser Heal": 60, "Heal": 50}
SHIELD_TANK_BELOW = 75

"""Linyeshone — human paladin, Party A. Playbook role: tank + melee damage while a priest heals.
Owned by: Linyeshone's character agent."""
from roles.base import *  # noqa: F401,F403

REST_HP = 65            # 11:51 death: pulled 3 mobs at ~43% HP (g1: first hp <60 => rest issue)
REST_MANA = 30          # mana is for seals/judgement, not heals, while the priest is up

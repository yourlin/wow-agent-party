"""Linyeshone — human paladin, Party A. Playbook role: tank + melee damage while a priest heals.
Owned by: Linyeshone's character agent."""
from roles.base import *  # noqa: F401,F403

REST_HP = 50            # 11:51 death was P100 (hp_hit=86, 19-lvl Dust Devil), not a rest issue (g3); rolled back from 65
REST_MANA = 30          # mana is for seals/judgement, not heals, while the priest is up

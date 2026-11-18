"""Party B playbook (寒脊小队: warrior, mage). Owned by: Party B commander agent.
Roles: warrior = tank + melee damage, mage = ranged damage / puller / Polymorph & Frost Nova."""
from roles.playbook_base import *  # noqa: F401,F403

CC_ADDS_FROM = 2

MOB_LEVEL_ABOVE = 1    # skip quests whose mobs are more than this above the party's lowest level

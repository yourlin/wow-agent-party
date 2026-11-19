"""Party B playbook (寒脊小队: warrior, mage). Owned by: Party B commander agent.
Roles: warrior = tank + melee damage, mage = ranged damage / puller / Polymorph & Frost Nova."""
from roles.playbook_base import *  # noqa: F401,F403

CC_ADDS_FROM = 2

MOB_LEVEL_ABOVE = 2    # temp 1->2 (supervisor 14:45; revert to 1 if 2 deaths/60min or wipe, or mage reaches lv10) # skip quests whose mobs are more than this above the party's lowest level


def puller(members, roles):
    """Two-person team without a healer: the warrior tank opens fights, the mage never pulls from range."""
    return None

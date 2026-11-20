"""Party B playbook (寒脊小队: warrior, mage). Owned by: Party B commander agent.
Roles: warrior = tank + melee damage, mage = ranged damage / puller / Polymorph & Frost Nova."""
from roles.playbook_base import *  # noqa: F401,F403

CC_ADDS_FROM = 2

MOB_LEVEL_ABOVE = 1    # restored 2->1 (mage lv10, 0 deaths) # skip quests whose mobs are more than this above the party's lowest level

# 战略放弃、不当 focus 的任务（主 agent 第 32 轮按 supervisor 战略加）：
# 314 Protecting the Herd（Vagash 11 级精英，组队任务，两人没治疗打不了）；6392 Return to Brock
# 307 Filthy Paws（主 agent 第 36 轮 P123）：15 级，Miners' League Crates 在 Silver Stream Mine，
#     入口 (-4935,-2973) 80 码内 9 只 Tunnel Rat（10–11 级），矿洞里更多；两人没治疗，15:04 战士就在这一带被围死
# 287 Frostmane Hold（主 agent 第 37 轮 P127）：战略 09:05 起放弃（探索点在 Dun Morogh，B 合队前不回去做），
#     之前不在名单里，focus 和 314 每半分钟来回换
SKIP_QUESTS = {314, 6392, 307, 287}


def puller(members, roles):
    """Two-person team without a healer: the warrior tank opens fights, the mage never pulls from range."""
    return None

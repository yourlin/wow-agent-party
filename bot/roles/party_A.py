"""Party A playbook (北郡小队: paladin, rogue, priest). Owned by: Party A commander agent.
Roles: priest = main healer, paladin = tank + melee damage, rogue = melee damage / Kick / Gouge."""
from roles.playbook_base import *  # noqa: F401,F403

HEALER_OOM_PCT = 15

# 监督指令 02:50 放宽到3；牧师已到9级，按解除条件(09:40)调回2。
MOB_LEVEL_ABOVE = 2

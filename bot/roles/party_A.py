"""Party A playbook (北郡小队: paladin, rogue, priest). Owned by: Party A commander agent.
Roles: priest = main healer, paladin = tank + melee damage, rogue = melee damage / Kick / Gouge."""
from roles.playbook_base import *  # noqa: F401,F403

HEALER_OOM_PCT = 15

# 监督指令 02:50：牧师(最低级)7级会挡住10级任务，放宽到3。解除：湖边60分钟内死2次/团灭1次或牧师9级后调回2。
MOB_LEVEL_ABOVE = 3

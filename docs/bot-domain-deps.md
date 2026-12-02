# bot 领域依赖报告

由 `scripts/domain_deps_report.py` 生成，改了领域代码后重新运行。说明见 `docs/bot-domain-split.md`。

## 领域之间的调用

行是调用方，列是被调用的领域模块，数字是调用处数。

| 调用方 \ 被调用 | combat/hunting | crafting/sessions | logistics/bags_bank | movement/travel | party/regroup | questing/quests | survival/death_retreat | survival/rules | survival/water | world/zones |
|---|---|---|---|---|---|---|---|---|---|---|
| combat/hunting |  |  |  | 7 | 13 | 6 | 17 |  |  |  |
| crafting/sessions |  |  | 8 | 1 |  |  | 1 |  |  |  |
| logistics/bags_bank | 3 | 46 |  | 18 | 4 | 33 | 14 |  |  |  |
| movement/travel | 14 |  | 9 |  | 22 | 16 | 36 |  |  |  |
| party/regroup | 26 | 2 | 8 | 25 |  | 22 | 40 |  |  |  |
| questing/quests | 22 | 4 | 8 | 19 | 8 |  | 13 |  |  |  |
| survival/death_retreat | 31 | 1 | 11 | 14 | 33 | 6 |  |  |  |  |
| survival/rules |  |  |  |  |  |  |  |  |  |  |
| survival/water |  |  |  |  |  |  |  |  |  |  |
| world/zones |  |  |  |  |  |  |  |  |  |  |

## 还依赖 brain 的地方（`_B.xxx`）

| 模块 | 合计 | brain 函数 | 共用常量 | 全局状态 / 其他 | 用得最多的 |
|---|---|---|---|---|---|
| combat/hunting | 176 | 64 | 75 | 37 | `party_level`×11、`_min_lvl`×9、`_strong_mob`×6、`_DB_PATH`×5、`PULL_MAX`×5、`goto`×5、`_recent_deaths_near`×5、`ROAMER_ABOVE`×4 |
| crafting/sessions | 36 | 11 | 8 | 17 | `goto`×5、`_TRAIN_SPELLS`×4、`CRAFT_SESSION`×4、`SHARE_R`×2、`_NO_TEACH`×2、`_COOK_USE`×2、`_PARTY_OF_LEADER`×2、`_rank_num`×2 |
| logistics/bags_bank | 240 | 57 | 110 | 73 | `goto`×25、`_DB_PATH`×6、`P515_RUN_MAX`×6、`_open_fail`×6、`field_drop_junk`×5、`BANK_SLOTS_OK`×5、`BANK_FULL_FILE`×5、`STASH_TO`×5 |
| movement/travel | 455 | 179 | 237 | 39 | `goto`×30、`HIGH_ZONE_ABOVE`×14、`_recent_deaths_near`×13、`_area_level`×12、`_lw_member`×11、`_min_lvl`×10、`_FMS`×9、`res_sick_left`×8 |
| party/regroup | 333 | 124 | 192 | 17 | `res_sick_left`×35、`goto`×20、`P558_MUTUAL_MAX`×14、`CROWD_R`×12、`_recent_deaths_near`×8、`WAIT_SAFE_R`×7、`_p545_hearth`×7、`P925_CANCEL_R`×6 |
| questing/quests | 259 | 65 | 132 | 62 | `party_level`×18、`_DB_PATH`×10、`ORDER_TURNIN_TRIES`×9、`FILL_GIVEUP`×7、`ZONE_RADIUS`×7、`_took`×6、`LOW_PASSBY`×5、`NEAR_DONE_LEFT`×5 |
| survival/death_retreat | 311 | 108 | 177 | 26 | `goto`×23、`res_sick_left`×19、`DYN_CAMP_ZONES`×13、`_recent_deaths_near`×13、`CAMP_ZONES`×10、`P357_D`×8、`DEATHS`×8、`STRONG_SPOT_R`×6 |
| survival/water | 2 | 0 | 0 | 2 | `_hostile_density`×1、`_p651_walk_selfsave`×1 |

# bot 领域依赖报告

由 `scripts/domain_deps_report.py` 生成，改了领域代码后重新运行。说明见 `docs/bot-domain-split.md`。

## 领域之间的调用

行是调用方，列是被调用的领域模块，数字是调用处数。

| 调用方 \ 被调用 | combat/hunting | common/constants | common/helpers | crafting/sessions | logistics/bags_bank | movement/travel | party/regroup | questing/quests | survival/death_retreat | survival/rules | survival/water | world/zones |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| combat/hunting |  |  | 43 |  |  | 7 | 14 | 6 | 17 |  |  |  |
| common/constants |  |  |  |  |  |  |  |  |  |  |  |  |
| common/helpers | 8 |  |  | 1 | 7 | 15 | 13 | 1 | 26 |  |  |  |
| crafting/sessions |  |  | 1 |  | 8 | 1 |  |  | 1 |  |  |  |
| logistics/bags_bank | 3 |  | 12 | 46 |  | 18 | 4 | 33 | 14 |  |  |  |
| movement/travel | 14 |  | 88 |  | 9 |  | 27 | 16 | 36 |  |  |  |
| party/regroup | 26 |  | 94 | 2 | 8 | 26 |  | 23 | 40 |  |  |  |
| questing/quests | 22 |  | 42 | 4 | 8 | 19 | 8 |  | 13 |  |  |  |
| survival/death_retreat | 32 |  | 66 | 1 | 11 | 14 | 33 | 6 |  |  |  |  |
| survival/rules |  |  |  |  |  |  |  |  |  |  |  |  |
| survival/water |  |  |  |  |  |  |  |  |  |  |  |  |
| world/zones |  |  |  |  |  |  |  |  |  |  |  |  |

## 还依赖 brain 的地方（`_B.xxx`）

| 模块 | 合计 | brain 函数 | 共用常量 | 全局状态 / 其他 | 用得最多的 |
|---|---|---|---|---|---|
| combat/hunting | 124 | 21 | 66 | 37 | `_DB_PATH`×5、`PULL_MAX`×5、`goto`×5、`ROAMER_ABOVE`×4、`FAR_BLACKLIST_S`×4、`P575_WAIT_S`×4、`_OVERCAP_CACHE`×4、`_BC815`×3 |
| common/helpers | 116 | 13 | 85 | 18 | `STRONG_SPOT_R2`×6、`LINE_HIGH_R`×5、`P765_VENDOR_R`×5、`CAMP_ZONES`×4、`_HIGH`×4、`_p920_cache`×4、`_area_level`×4、`HIGH_ZONE_ABOVE`×4 |
| crafting/sessions | 34 | 10 | 7 | 17 | `goto`×5、`_TRAIN_SPELLS`×4、`CRAFT_SESSION`×4、`SHARE_R`×2、`_NO_TEACH`×2、`_COOK_USE`×2、`_PARTY_OF_LEADER`×2、`_rank_num`×2 |
| logistics/bags_bank | 221 | 45 | 103 | 73 | `goto`×25、`_DB_PATH`×6、`P515_RUN_MAX`×6、`_open_fail`×6、`field_drop_junk`×5、`BANK_SLOTS_OK`×5、`BANK_FULL_FILE`×5、`STASH_TO`×5 |
| movement/travel | 327 | 91 | 197 | 39 | `goto`×30、`HIGH_ZONE_ABOVE`×14、`_area_level`×12、`_lw_member`×11、`_FMS`×9、`P693_DEPART_MAX`×8、`FP_NEAR_DEST`×7、`GRIND_TRIP`×7 |
| party/regroup | 225 | 30 | 178 | 17 | `goto`×21、`P558_MUTUAL_MAX`×14、`CROWD_R`×12、`WAIT_SAFE_R`×7、`P925_CANCEL_R`×6、`P158_WAIT_S`×6、`LOW_PASSBY`×5、`P925_CALL_S`×5 |
| questing/quests | 210 | 23 | 125 | 62 | `_DB_PATH`×10、`ORDER_TURNIN_TRIES`×9、`FILL_GIVEUP`×7、`ZONE_RADIUS`×7、`LOW_PASSBY`×5、`NEAR_DONE_LEFT`×5、`FOCUS_FAR`×5、`_API`×5 |
| survival/death_retreat | 231 | 42 | 163 | 26 | `goto`×23、`DYN_CAMP_ZONES`×13、`CAMP_ZONES`×10、`P357_D`×8、`DEATHS`×8、`STRONG_SPOT_R`×6、`_camp_hot_cache`×6、`STRONG_SPOT_S`×6 |
| survival/water | 2 | 0 | 0 | 2 | `_hostile_density`×1、`_p651_walk_selfsave`×1 |

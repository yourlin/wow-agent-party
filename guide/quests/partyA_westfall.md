# Party A 任务路线：Westfall
成员：Human Paladin、NightElf Rogue、Human Priest
> 本文件由 cmangos classic-db（1.12.1）自动生成的路线 + 人工说明组成。所有坐标是**服务器世界坐标**（map, x, y, z），可直接给 bot 寻路；后面的 `≈ Zone px,py` 是换算出的地图百分比，方便人类对照 wowhead/Questie。`est_level` 是模拟估算（假设任务经验约占总经验55%，其余来自顺路杀怪），bot 应以真实等级为准：**任务等级 > 当前等级+3（两人队）/ +4（三人队）就先跳过**。

## A3 — Westfall（任务等级窗口 9-18，目标等级 17）
**枢纽**：Gryan Stoutmantle。模拟结束时预计等级 ≈ 17.0，完成任务累计 75 个。

**区域说明 / 危险区域**：Sentinel Hill（哨兵岭）枢纽：Gryan Stoutmantle、飞行点 Thor (-10628.3,1037.3)。危险：Moonbrook 村（Defias Pillager 施法者+Defias Taskmaster 成群）和 **The Deadmines（死亡矿井，副本入口在 Moonbrook 铁匠铺地下）**——不要进副本；Harvest Watcher/Harvest Reaper 田地怪；海岸 Murloc 会群拉；Dust Devil 龙卷风到处游走。Jangolode Mine / Gold Coast Quarry 里 Defias 很密。

**Sentinel Hill 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Thor | Gryphon Master flight_master | m0 (-10628.3, 1037.3, 34.2) |
| Innkeeper Heather | Innkeeper innkeeper,vendor | m0 (-10653.3, 1166.4, 34.9) |
| William MacGregor | Bowyer repair,vendor | m0 (-10658.5, 996.9, 33.0) |
| Gina MacGregor | Trade Supplies vendor | m0 (-10661.2, 999.4, 33.0) |

### 步骤（按顺序执行）

| # | 动作 | 任务 (id) | NPC / 目标 | 世界坐标 | 估计等级 | 备注 |
|---|---|---|---|---|---|---|
| 1 | **前往** | — | Westfall（Gryan Stoutmantle） | m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5 | 11.6 | From Goldshire walk west across the bridge into Westfall; follow the road south to Sentinel Hill. Grab FP at Thor (Sentinel Hill). Also get Stormwind FP (Dungar Longdrink) when visiting the city. |
| 2 | 接 | The People's Militia (12) [L12] | Gryan Stoutmantle | m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5 | 11.6 |  |
| 3 | 接 | Patrolling Westfall (102) [L14] | Captain Danuvin | m0 (-10511.2, 1041.8, 60.7) ≈ Westfall 56.4,47.6 | 11.6 |  |
| 4 | 接 | A Swift Message (6181) [L10] | Quartermaster Lewis | m0 (-10500.6, 1021.6, 60.6) ≈ Westfall 57.0,47.2 | 11.6 | 仅 Paladin/Priest |
| 5 | 交 | A Swift Message (6181) | Thor | m0 (-10628.3, 1037.3, 34.2) ≈ Westfall 56.6,52.6 | →11.6 | +210xp  |
| 6 | 接 | Continue to Stormwind (6281) [L10] | Thor | m0 (-10628.3, 1037.3, 34.2) ≈ Westfall 56.6,52.6 | 11.6 | 仅 Paladin/Priest |
| 7 | 接 | Red Leather Bandanas (153) [L15] | Scout Galiaan | m0 (-10636.3, 1127.3, 33.9) ≈ Westfall 54.0,53.0 | 11.6 |  |
| 8 | 做 | The People's Militia (12) | kill Defias Trapper ×15 | m0 (-10492.9, 1318.5, 42.7) ≈ Westfall 48.5,46.8 r=86 | 11.6 | |
| 9 | 接 | The Killing Fields (9) [L15] | Farmer Saldean | m0 (-10128.7, 1055.2, 36.4) ≈ Westfall 56.0,31.2 | 11.6 |  |
| 10 | 接 | Goretusk Liver Pie (22) [L12] | Salma Saldean | m0 (-10112.1, 1042.1, 37.6) ≈ Westfall 56.4,30.5 | 11.6 |  |
| 11 | 接 | Westfall Stew (36) [L10] | Verna Furlbrow | m0 (-9853.0, 919.5, 30.5) ≈ Westfall 59.9,19.4 | 11.6 |  |
| 12 | 接 | Poor Old Blanchy (151) [L14] | Verna Furlbrow | m0 (-9853.0, 919.5, 30.5) ≈ Westfall 59.9,19.4 | 11.6 |  |
| 13 | 接 | The Forgotten Heirloom (64) [L12] | Farmer Furlbrow | m0 (-9851.7, 918.3, 30.5) ≈ Westfall 60.0,19.4 | 11.6 |  |
| 14 | 做 | Poor Old Blanchy (151) | collect Handful of Oats ×8 | m0 (-9801.1, 1023.8, 29.1) ≈ Westfall 56.9,17.2 r=85 | 11.6 | |
| 15 | 交 | Poor Old Blanchy (151) | Verna Furlbrow | m0 (-9853.0, 919.5, 30.5) ≈ Westfall 59.9,19.4 | →11.9 | +1250xp  |
| 16 | 交 | Westfall Stew (36) | Salma Saldean | m0 (-10112.1, 1042.1, 37.6) ≈ Westfall 56.4,30.5 | →12.0 | +420xp  |
| 17 | 接 | Westfall Stew (38) [L13] | Salma Saldean | m0 (-10112.1, 1042.1, 37.6) ≈ Westfall 56.4,30.5 | 12.0 |  |
| 18 | 做 | Goretusk Liver Pie (22) | collect Goretusk Liver ×8 | m0 (-10383.2, 1146.7, 38.0) ≈ Westfall 53.4,42.1 r=145 | 12.0 | |
| 19 | 做 | Westfall Stew (38) | collect Goretusk Snout ×3 | m0 (-10383.2, 1146.7, 38.0) ≈ Westfall 53.4,42.1 r=145 | 12.0 | |
| 20 | 交 | Goretusk Liver Pie (22) | Salma Saldean | m0 (-10112.1, 1042.1, 37.6) ≈ Westfall 56.4,30.5 | →12.2 | +900xp  |
| 21 | 做 | The Forgotten Heirloom (64) | collect Furlbrow's Pocket Watch ×1 | m0 (-9849.8, 1290.2, 41.9) ≈ Westfall 49.3,19.3 r=25 | 12.2 | |
| 22 | 做 | Red Leather Bandanas (153) | collect Red Leather Bandana ×15 | m0 (-9924.0, 1403.5, 38.5) ≈ Westfall 46.1,22.5 r=108 | 12.2 | |
| 23 | 做 | The People's Militia (12) | kill Defias Smuggler ×15 | m0 (-9922.4, 1411.0, 38.5) ≈ Westfall 45.9,22.4 r=106 | 12.2 | |
| 24 | 交 | The Forgotten Heirloom (64) | Farmer Furlbrow | m0 (-9851.7, 918.3, 30.5) ≈ Westfall 60.0,19.4 | →12.3 | +900xp  |
| 25 | 交 | The People's Militia (12) | Gryan Stoutmantle | m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5 | →12.5 | +900xp  |
| 26 | 接 | The People's Militia (13) [L14] | Gryan Stoutmantle | m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5 | 12.5 |  |
| 27 | 交 | Red Leather Bandanas (153) | Scout Galiaan | m0 (-10636.3, 1127.3, 33.9) ≈ Westfall 54.0,53.0 | →12.7 | +1050xp Paladin→Greaves of the People's Militia; Rogue→Cloak of the People's Militia; Priest→Leggings of the People's Militia |
| 28 | 做 | The People's Militia (13) | kill Defias Looter ×15 | m0 (-11003.4, 1483.5, 50.7) ≈ Westfall 43.8,68.7 r=69 | 12.7 | |
| 29 | 做 | The People's Militia (13) | kill Defias Pillager ×15 | m0 (-11003.8, 1487.5, 44.0) ≈ Westfall 43.7,68.7 r=69 | 12.7 | |
| 30 | 做 | Westfall Stew (38) | collect Stringy Vulture Meat ×3 | m0 (-10906.5, 1648.3, 43.3) ≈ Westfall 39.1,64.6 r=129 | 12.7 | |
| 31 | 做 | The Killing Fields (9) | kill Harvest Watcher ×20 | m0 (-10600.6, 1667.1, 41.0) ≈ Westfall 38.6,51.5 r=79 | 12.7 | |
| 32 | 做 | Westfall Stew (38) | collect Okra ×3 | m0 (-10576.2, 1709.6, 42.3) ≈ Westfall 37.3,50.4 r=118 | 12.7 | |
| 33 | 交 | The People's Militia (13) | Gryan Stoutmantle | m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5 | →12.8 | +975xp  |
| 34 | 交 | The Killing Fields (9) | Farmer Saldean | m0 (-10128.7, 1055.2, 36.4) ≈ Westfall 56.0,31.2 | →13.0 | +1050xp Paladin→Harvester's Pants; Rogue→Harvester's Pants; Priest→Harvester's Robe |
| 35 | 接 | The People's Militia (14) [L17] | Gryan Stoutmantle | m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5 | 13.0 |  |
| 36 | 做 | Patrolling Westfall (102) | collect Gnoll Paw ×8 | m0 (-11123.6, 862.1, 39.3) ≈ Westfall 61.6,73.9 r=135 | 13.0 | |
| 37 | 做 | The People's Militia (14) | kill Defias Highwayman ×15 | m0 (-11189.0, 1206.7, 87.8) ≈ Westfall 51.7,76.7 r=83 | 13.0 | |
| 38 | 做 | The People's Militia (14) | kill Defias Pathstalker ×5 | m0 (-11190.4, 1267.9, 91.8) ≈ Westfall 50.0,76.7 r=124 | 13.0 | |
| 39 | 做 | The People's Militia (14) | kill Defias Knuckleduster ×5 | m0 (-11154.8, 1724.7, 42.2) ≈ Westfall 36.9,75.2 r=75 | 13.0 | |
| 40 | 接 | Keeper of the Flame (103) [L16] | Captain Grayson | m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0 | 13.0 |  |
| 41 | 做 | Westfall Stew (38) | collect Murloc Eye ×3 | m0 (-11092.7, 2066.4, 1.1) ≈ Westfall 27.2,72.5 r=79 | 13.0 | |
| 42 | 做 | Keeper of the Flame (103) | collect Flask of Oil ×5 | m0 (-10564.0, 1709.3, 42.3) ≈ Westfall 37.4,49.9 r=122 | 13.0 | |
| 43 | 交 | The People's Militia (14) | Gryan Stoutmantle | m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5 | →13.3 | +1600xp Paladin→Edge of the People's Militia; Rogue→Fist of the People's Militia; Priest→Spark of the People's Militia |
| 44 | 交 | Patrolling Westfall (102) | Captain Danuvin | m0 (-10511.2, 1041.8, 60.7) ≈ Westfall 56.4,47.6 | →13.4 | +975xp Paladin→Belt of the People's Militia; Rogue→Bracers of the People's Militia; Priest→Bracers of the People's Militia |
| 45 | 交 | Westfall Stew (38) | Salma Saldean | m0 (-10112.1, 1042.1, 37.6) ≈ Westfall 56.4,30.5 | →13.6 | +900xp  |
| 46 | 接 | Tome of Divinity (2998) [L12] | Brother Wilhelm | m0 (-9468.1, 109.0, 57.7) ≈ Elwynn Forest 41.1,66.0 | 13.6 | 仅 Paladin |
| 47 | 交 | Continue to Stormwind (6281) | Osric Strang | m0 (-8702.3, 382.1, 103.9) ≈ Stormwind City 74.3,47.2 | →13.7 | +420xp  |
| 48 | 接 | Dungar Longdrink (6261) [L10] | Osric Strang | m0 (-8702.3, 382.1, 103.9) ≈ Stormwind City 74.3,47.2 | 13.7 | 仅 Paladin/Priest |
| 49 | 交 | Dungar Longdrink (6261) | Dungar Longdrink | m0 (-8835.8, 490.1, 109.7) ≈ Stormwind City 66.3,62.1 | →13.7 | +210xp  |
| 50 | 接 | Return to Lewis (6285) [L10] | Dungar Longdrink | m0 (-8835.8, 490.1, 109.7) ≈ Stormwind City 66.3,62.1 | 13.7 | 仅 Paladin/Priest |
| 51 | 交 | Tome of Divinity (2998) | Duthorian Rall | m0 (-8545.8, 845.8, 106.6) ≈ Stormwind City 39.8,29.8 | →13.7 | +230xp  |
| 52 | 交 | Return to Lewis (6285) | Quartermaster Lewis | m0 (-10500.6, 1021.6, 60.6) ≈ Westfall 57.0,47.2 | →13.9 | +1050xp  |
| 53 | 交 | Keeper of the Flame (103) | Captain Grayson | m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0 | →14.1 | +1150xp Paladin→Minor Mana Potion; Rogue→Minor Mana Potion; Priest→Minor Mana Potion |
| 54 | 接 | The Defias Brotherhood (65) [L18] | Gryan Stoutmantle | m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5 | 14.1 |  |
| 55 | **刷怪** | — | Defias Digger (L15-16) | m0 (-11170.5, 1527.8, 19.8) ≈ Westfall 42.5,75.9 r=64 | 14.1 | 刷到 15 级再继续（任务不够时的补充） |
| 56 | 接 | The Coast Isn't Clear (152) [L19] | Captain Grayson | m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0 | 15.0 |  |
| 57 | 做 | The Coast Isn't Clear (152) | kill Murloc Tidehunter ×7 | m0 (-11093.5, 2070.4, 11.4) ≈ Westfall 27.0,72.6 r=72 | 15.0 | |
| 58 | 做 | The Coast Isn't Clear (152) | kill Murloc Oracle ×7 | m0 (-11084.4, 2068.1, 1.1) ≈ Westfall 27.1,72.2 r=79 | 15.0 | |
| 59 | 做 | The Coast Isn't Clear (152) | kill Murloc Warrior ×7 | m0 (-10139.4, 2002.7, 9.7) ≈ Westfall 29.0,31.7 r=128 | 15.0 | |
| 60 | 做 | The Coast Isn't Clear (152) | kill Murloc Coastrunner ×7 | m0 (-9624.2, 1474.7, 6.7) ≈ Westfall 44.1,9.6 r=84 | 15.0 | |
| 61 | 交 | The Coast Isn't Clear (152) | Captain Grayson | m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0 | →15.2 | +1450xp  |
| 62 | **刷怪** | — | Defias Digger (L15-16) | m0 (-11170.5, 1527.8, 19.8) ≈ Westfall 42.5,75.9 r=64 | 15.2 | 刷到 16 级再继续（任务不够时的补充） |
| 63 | 接 | The Coastal Menace (104) [L20] | Captain Grayson | m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0 | 16.0 |  |
| 64 | 做 | The Coastal Menace (104) | collect Scale of Old Murk-Eye ×1 | m0 (-11172.1, 1992.3, 11.4) ≈ Westfall 29.3,75.9 r=25 | 16.0 | |
| 65 | 交 | The Coastal Menace (104) | Captain Grayson | m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0 | →16.2 | +1550xp Paladin→Buckler of the Seas; Rogue→Grayson's Torch; Priest→Torchlight Wand |
| 66 | 接 | SI:7 (2300) [L16] | Keryn Sylvius | m0 (-9465.8, 12.6, 63.9) ≈ Elwynn Forest 43.9,65.9 | 16.2 | 仅 Rogue |
| 67 | 接 | Redridge Rendezvous (2281) [L16] | Renzik "The Shiv" | m0 (-8819.9, 362.5, 109.6) ≈ Stormwind City 75.8,60.4 | 16.2 | 仅 Rogue |
| 68 | 交 | SI:7 (2300) | Renzik "The Shiv" | m0 (-8819.9, 362.5, 109.6) ≈ Stormwind City 75.8,60.4 | →16.2 | +120xp  |
| 69 | **刷怪** | — | Defias Digger (L15-16) | m0 (-11170.5, 1527.8, 19.8) ≈ Westfall 42.5,75.9 r=64 | 16.2 | 刷到 17 级再继续（任务不够时的补充） |

### 任务详情

#### [12] The People's Militia（等级 12，最低 9）
- 给予：Gryan Stoutmantle m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5
- 交付：Gryan Stoutmantle m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5
- 任务链：前置 无，后续 13 (The People's Militia)
- 目标原文：*Gryan Stoutmantle wants you to kill 15 Defias Trappers and 15 Defias Smugglers then return to him on Sentinel Hill.*
  - kill **Defias Trapper** ×15 @ m0 (-10492.9, 1318.5, 42.7) ≈ Westfall 48.5,46.8 r=86
  - kill **Defias Smuggler** ×15 @ m0 (-9922.4, 1411.0, 38.5) ≈ Westfall 45.9,22.4 r=106
- 奖励金钱：500c；满经验 900 xp

#### [102] Patrolling Westfall（等级 14，最低 8）
- 给予：Captain Danuvin m0 (-10511.2, 1041.8, 60.7) ≈ Westfall 56.4,47.6
- 交付：Captain Danuvin m0 (-10511.2, 1041.8, 60.7) ≈ Westfall 56.4,47.6
- 目标原文：*Bring 8 Gnoll Paws to Captain Danuvin on Sentinel Hill.*
  - collect **Gnoll Paw** ×8 @ m0 (-11123.6, 862.1, 39.3) ≈ Westfall 61.6,73.9 r=135；来源：Riverpaw Brute(80%), Riverpaw Bandit(80%), Riverpaw Taskmaster(80%), Riverpaw Mystic(80%)
- 奖励选择：Paladin → Belt of the People's Militia；Rogue → Bracers of the People's Militia；Priest → Bracers of the People's Militia
- 满经验 975 xp

#### [6181] A Swift Message（等级 10，最低 10）
- 给予：Quartermaster Lewis m0 (-10500.6, 1021.6, 60.6) ≈ Westfall 57.0,47.2
- 交付：Thor m0 (-10628.3, 1037.3, 34.2) ≈ Westfall 56.6,52.6
- 任务链：前置 无，后续 6281 (Continue to Stormwind)
- 目标原文：*Bring Lewis' Note to Thor the gryphon master.*
  - deliver **Lewis' Note** ×1 @ — r=None
- 满经验 210 xp

#### [6281] Continue to Stormwind（等级 10，最低 10）
- 给予：Thor m0 (-10628.3, 1037.3, 34.2) ≈ Westfall 56.6,52.6
- 交付：Osric Strang m0 (-8702.3, 382.1, 103.9) ≈ Stormwind City 74.3,47.2
- 任务链：前置 6181 (A Swift Message)，后续 6261 (Dungar Longdrink)
- 目标原文：*Buy a gryphon ride from the gryphon master Thor, then bring Lewis' Note to Osric Strang, in the shop Limited Immunity, in the Old Town of Stormwind.*
  - deliver **Lewis' Note** ×1 @ — r=None
- 奖励金钱：175c；满经验 420 xp

#### [153] Red Leather Bandanas（等级 15，最低 10）
- 给予：Scout Galiaan m0 (-10636.3, 1127.3, 33.9) ≈ Westfall 54.0,53.0
- 交付：Scout Galiaan m0 (-10636.3, 1127.3, 33.9) ≈ Westfall 54.0,53.0
- 目标原文：*Bring 15 Red Leather Bandanas to Scout Galiaan at Sentinel Hill.*
  - collect **Red Leather Bandana** ×15 @ m0 (-9924.0, 1403.5, 38.5) ≈ Westfall 46.1,22.5 r=108；来源：Defias Trapper(80%), Defias Smuggler(80%), Defias Highwayman(80%), Defias Knuckleduster(80%)
- 奖励选择：Paladin → Greaves of the People's Militia；Rogue → Cloak of the People's Militia；Priest → Leggings of the People's Militia
- 满经验 1050 xp

#### [9] The Killing Fields（等级 15，最低 8）
- 给予：Farmer Saldean m0 (-10128.7, 1055.2, 36.4) ≈ Westfall 56.0,31.2
- 交付：Farmer Saldean m0 (-10128.7, 1055.2, 36.4) ≈ Westfall 56.0,31.2
- 目标原文：*Farmer Saldean wants you to kill 20 Harvest Watchers.*
  - kill **Harvest Watcher** ×20 @ m0 (-10600.6, 1667.1, 41.0) ≈ Westfall 38.6,51.5 r=79
- 奖励选择：Paladin → Harvester's Pants；Rogue → Harvester's Pants；Priest → Harvester's Robe
- 满经验 1050 xp

#### [22] Goretusk Liver Pie（等级 12，最低 9）
- 给予：Salma Saldean m0 (-10112.1, 1042.1, 37.6) ≈ Westfall 56.4,30.5
- 交付：Salma Saldean m0 (-10112.1, 1042.1, 37.6) ≈ Westfall 56.4,30.5
- 目标原文：*Salma Saldean needs 8 Goretusk livers to make a Goretusk Liver Pie.*
  - collect **Goretusk Liver** ×8 @ m0 (-10383.2, 1146.7, 38.0) ≈ Westfall 53.4,42.1 r=145；来源：Great Goretusk(37.0%), Goretusk(33.0%), Young Goretusk(32.4%)
- 满经验 900 xp

#### [36] Westfall Stew（等级 10，最低 9）
- 给予：Verna Furlbrow m0 (-9853.0, 919.5, 30.5) ≈ Westfall 59.9,19.4
- 交付：Salma Saldean m0 (-10112.1, 1042.1, 37.6) ≈ Westfall 56.4,30.5
- 任务链：前置 无，后续 38 (Westfall Stew)
- 目标原文：*Verna Furlbrow wants you to deliver her recipe for Westfall Stew to Salma Saldean.*
  - deliver **Verna's Westfall Stew Recipe** ×1 @ — r=None
- 满经验 420 xp

#### [151] Poor Old Blanchy（等级 14，最低 9）
- 给予：Verna Furlbrow m0 (-9853.0, 919.5, 30.5) ≈ Westfall 59.9,19.4
- 交付：Verna Furlbrow m0 (-9853.0, 919.5, 30.5) ≈ Westfall 59.9,19.4
- 目标原文：*Verna Furlbrow in Westfall wants you to bring her 8 Handfuls of Oats.*
  - collect **Handful of Oats** ×8 @ m0 (-9801.1, 1023.8, 29.1) ≈ Westfall 56.9,17.2 r=85；来源：Sack of Oats(100%)
- 满经验 1250 xp

#### [64] The Forgotten Heirloom（等级 12，最低 9）
- 给予：Farmer Furlbrow m0 (-9851.7, 918.3, 30.5) ≈ Westfall 60.0,19.4
- 交付：Farmer Furlbrow m0 (-9851.7, 918.3, 30.5) ≈ Westfall 60.0,19.4
- 目标原文：*Farmer Furlbrow wants you to retrieve his pocket watch from the wardrobe in his farmhouse at the pumpkin farm to the West.*
  - collect **Furlbrow's Pocket Watch** ×1 @ m0 (-9849.8, 1290.2, 41.9) ≈ Westfall 49.3,19.3 r=25；来源：Furlbrow's Wardrobe(100%)
- 满经验 900 xp

#### [38] Westfall Stew（等级 13，最低 9）
- 给予：Salma Saldean m0 (-10112.1, 1042.1, 37.6) ≈ Westfall 56.4,30.5
- 交付：Salma Saldean m0 (-10112.1, 1042.1, 37.6) ≈ Westfall 56.4,30.5
- 任务链：前置 36 (Westfall Stew)，后续 无
- 目标原文：*Salma Saldean wants 3 Stringy Vulture Meat, 3 Goretusk Snouts, 3 Murloc Eyes, 3 Okra.*
  - collect **Stringy Vulture Meat** ×3 @ m0 (-10906.5, 1648.3, 43.3) ≈ Westfall 39.1,64.6 r=129；来源：Greater Fleshripper(37.1%), Fleshripper(35.2%), Young Fleshripper(30.5%), Vultros(20%)
  - collect **Murloc Eye** ×3 @ m0 (-11092.7, 2066.4, 1.1) ≈ Westfall 27.2,72.5 r=79；来源：Old Murk-Eye(38.3%), Murloc Tidehunter(38.1%), Murloc Oracle(36.5%), Murloc Hunter(35.4%)
  - collect **Goretusk Snout** ×3 @ m0 (-10383.2, 1146.7, 38.0) ≈ Westfall 53.4,42.1 r=145；来源：Goretusk(39.2%), Young Goretusk(37.0%)
  - collect **Okra** ×3 @ m0 (-10576.2, 1709.6, 42.3) ≈ Westfall 37.3,50.4 r=118；来源：Harvest Reaper(36.5%), Harvest Watcher(33.2%), Harvest Golem(30.3%), Foe Reaper 4000(28.0%)
- 满经验 900 xp

#### [13] The People's Militia（等级 14，最低 9）
- 给予：Gryan Stoutmantle m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5
- 交付：Gryan Stoutmantle m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5
- 任务链：前置 12 (The People's Militia)，后续 14 (The People's Militia)
- 目标原文：*Gryan Stoutmantle wants you to kill 15 Defias Pillagers and 15 Defias Looters and return to him on Sentinel Hill.*
  - kill **Defias Pillager** ×15 @ m0 (-11003.8, 1487.5, 44.0) ≈ Westfall 43.7,68.7 r=69
  - kill **Defias Looter** ×15 @ m0 (-11003.4, 1483.5, 50.7) ≈ Westfall 43.8,68.7 r=69
- 奖励金钱：600c；满经验 975 xp

#### [14] The People's Militia（等级 17，最低 9）
- 给予：Gryan Stoutmantle m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5
- 交付：Gryan Stoutmantle m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5
- 任务链：前置 13 (The People's Militia)，后续 无
- 目标原文：*Gryan Stoutmantle wants you to kill 15 Defias Highwaymen, 5 Defias Pathstalkers and 5 Defias Knuckledusters then return to him on Sentinel Hill.*
  - kill **Defias Highwayman** ×15 @ m0 (-11189.0, 1206.7, 87.8) ≈ Westfall 51.7,76.7 r=83
  - kill **Defias Pathstalker** ×5 @ m0 (-11190.4, 1267.9, 91.8) ≈ Westfall 50.0,76.7 r=124
  - kill **Defias Knuckleduster** ×5 @ m0 (-11154.8, 1724.7, 42.2) ≈ Westfall 36.9,75.2 r=75
- 奖励选择：Paladin → Edge of the People's Militia；Rogue → Fist of the People's Militia；Priest → Spark of the People's Militia
- 满经验 1600 xp

#### [103] Keeper of the Flame（等级 16，最低 10）
- 给予：Captain Grayson m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0
- 交付：Captain Grayson m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0
- 目标原文：*Bring 5 Flasks of Oil to Captain Grayson at the Westfall Lighthouse.*
  - collect **Flask of Oil** ×5 @ m0 (-10564.0, 1709.3, 42.3) ≈ Westfall 37.4,49.9 r=122；来源：Harvest Reaper(38.2%), Harvest Watcher(34.8%), Harvest Golem(34.6%), Rusty Harvest Golem(34.3%)
- 奖励选择：Paladin → Minor Mana Potion；Rogue → Minor Mana Potion；Priest → Minor Mana Potion
- 奖励金钱：600c；满经验 1150 xp

#### [2998] Tome of Divinity（等级 12，最低 12）
- 给予：Brother Wilhelm m0 (-9468.1, 109.0, 57.7) ≈ Elwynn Forest 41.1,66.0
- 交付：Duthorian Rall m0 (-8545.8, 845.8, 106.6) ≈ Stormwind City 39.8,29.8
- 任务链：前置 无，后续 1641 ()
- 目标原文：*Speak to Duthorian Rall in Stormwind.*
  - talk **Duthorian Rall** ×1 @ m0 (-8545.8, 845.8, 106.6) ≈ Stormwind City 39.8,29.8 r=5
- 满经验 230 xp

#### [6261] Dungar Longdrink（等级 10，最低 10）
- 给予：Osric Strang m0 (-8702.3, 382.1, 103.9) ≈ Stormwind City 74.3,47.2
- 交付：Dungar Longdrink m0 (-8835.8, 490.1, 109.7) ≈ Stormwind City 66.3,62.1
- 任务链：前置 6281 (Continue to Stormwind)，后续 6285 (Return to Lewis)
- 目标原文：*Bring Osric's Crate to Dungar Longdrink the gryphon master.*
  - deliver **Osric's Crate** ×1 @ — r=None
- 满经验 210 xp

#### [6285] Return to Lewis（等级 10，最低 10）
- 给予：Dungar Longdrink m0 (-8835.8, 490.1, 109.7) ≈ Stormwind City 66.3,62.1
- 交付：Quartermaster Lewis m0 (-10500.6, 1021.6, 60.6) ≈ Westfall 57.0,47.2
- 任务链：前置 6261 (Dungar Longdrink)，后续 无
- 目标原文：*Buy a gryphon ride to Sentinel Hill from the gryphon master Dungar Longdrink, then take Osric's Crate to Lewis at Sentinel Hill.*
  - deliver **Osric's Crate** ×1 @ — r=None
- 奖励金钱：350c；满经验 1050 xp

#### [65] The Defias Brotherhood（等级 18，最低 14）
- 给予：Gryan Stoutmantle m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5
- 交付：Wiley the Black m0 (-9231.6, -2145.6, 71.4) ≈ Redridge Mountains 26.5,45.3
- 任务链：前置 无，后续 132 (The Defias Brotherhood)
- 目标原文：*Gryan Stoutmantle wants you to talk to Wiley in Lakeshire.*
  - talk **Wiley the Black** ×1 @ m0 (-9231.6, -2145.6, 71.4) ≈ Redridge Mountains 26.5,45.3 r=5
- 满经验 1350 xp

#### [152] The Coast Isn't Clear（等级 19，最低 10）
- 给予：Captain Grayson m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0
- 交付：Captain Grayson m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0
- 目标原文：*Kill 7 Tidehunters, 7 Warriors, 7 Oracles and 7 Coastrunners and return to Captain Grayson at the Westfall Lighthouse.*
  - kill **Murloc Coastrunner** ×7 @ m0 (-9624.2, 1474.7, 6.7) ≈ Westfall 44.1,9.6 r=84
  - kill **Murloc Warrior** ×7 @ m0 (-10139.4, 2002.7, 9.7) ≈ Westfall 29.0,31.7 r=128
  - kill **Murloc Tidehunter** ×7 @ m0 (-11093.5, 2070.4, 11.4) ≈ Westfall 27.0,72.6 r=72
  - kill **Murloc Oracle** ×7 @ m0 (-11084.4, 2068.1, 1.1) ≈ Westfall 27.1,72.2 r=79
- 奖励金钱：1100c；满经验 1450 xp

#### [104] The Coastal Menace（等级 20，最低 15）
- 给予：Captain Grayson m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0
- 交付：Captain Grayson m0 (-11407.1, 1966.2, 10.5) ≈ Westfall 30.0,86.0
- 目标原文：*Bring a scale of Old Murk-Eye to Captain Grayson at the Westfall Lighthouse.*
  - collect **Scale of Old Murk-Eye** ×1 @ m0 (-11172.1, 1992.3, 11.4) ≈ Westfall 29.3,75.9 r=25；来源：Old Murk-Eye(100%)
- 奖励选择：Paladin → Buckler of the Seas；Rogue → Grayson's Torch；Priest → Torchlight Wand
- 满经验 1550 xp

#### [2300] SI:7（等级 16，最低 16）
- 给予：Keryn Sylvius m0 (-9465.8, 12.6, 63.9) ≈ Elwynn Forest 43.9,65.9
- 交付：Renzik "The Shiv" m0 (-8819.9, 362.5, 109.6) ≈ Stormwind City 75.8,60.4
- 任务链：前置 无，后续 2281 (Redridge Rendezvous)
- 目标原文：*Travel to Stormwind and seek out Renzik "The Shiv." *
  - talk **Renzik "The Shiv"** ×1 @ m0 (-8819.9, 362.5, 109.6) ≈ Stormwind City 75.8,60.4 r=5
- 满经验 120 xp

#### [2281] Redridge Rendezvous（等级 16，最低 16）
- 给予：Renzik "The Shiv" m0 (-8819.9, 362.5, 109.6) ≈ Stormwind City 75.8,60.4
- 交付：Lucius m0 (-9328.5, -2180.0, 64.0) ≈ Redridge Mountains 28.1,52.0
- 任务链：前置 无，后续 2282 (Alther's Mill)
- 目标原文：*Venture forth to Lakeshire in the Redridge Mountains and speak with Lucius. *
  - talk **Lucius** ×1 @ m0 (-9328.5, -2180.0, 64.0) ≈ Redridge Mountains 28.1,52.0 r=5
- 满经验 120 xp

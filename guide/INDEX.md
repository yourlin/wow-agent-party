# WoW Classic 1.12.1 Alliance 升级指南（cmangos build 5875）— 总索引

> 面向两支 agent 队伍的“当前目标”指南。评分：等级×1000 + 平均物品等级×50 + 金币 → **升级优先**，金币次之。
> 所有坐标是**服务器世界坐标**（map 0 = Eastern Kingdoms，map 1 = Kalimdor；x, y, z 与 `.gps` / 数据库一致），可直接用于 bot 寻路。每个坐标带 `source`/`confidence`：`db`（cmangos classic-db 刷新点，精确）、`db_centroid`（多个刷新点聚类中心 + radius）、`dbc_areatrigger`（客户端 AreaTrigger.dbc）、`quest_poi`/`approx`（任务 POI 多边形中心，近似）、`converted_from_pct`（本版本未使用 —— 没有任何坐标是从百分比反推的）。
> 已核对：Northshire 起点 Deputy Willem = m0 (-8933.5, -136.5, 83.4)，Coldridge 起点 Sten Stoutarm = m0 (-6214.9, 328.2, 383.7)，与题目给出的参考点相差 < 30 码。

## 队伍
- **Party A**（Northshire Valley, Elwynn Forest）：Human Paladin、Night Elf Rogue（本服在 Northshire 出生）、Human Priest。路线：Northshire → Elwynn → Westfall → Redridge → Duskwood → Wetlands → Stranglethorn。
- **Party B**（Coldridge Valley, Dun Morogh）：Dwarf Warrior、Gnome Mage。路线：Coldridge → Dun Morogh → Loch Modan → (Wetlands 路过) → Darkshore → Ashenvale → Wetlands → Duskwood。

## 目录

### 任务路线（人类可读）
| 文件 | 内容 |
|---|---|
| [quests/partyA_northshire_elwynn.md](quests/partyA_northshire_elwynn.md) | A1 Northshire（1-6）+ A2 Elwynn / Goldshire / Stormwind（6-12） |
| [quests/partyA_westfall.md](quests/partyA_westfall.md) | A3 Westfall（12-17） |
| [quests/partyA_redridge.md](quests/partyA_redridge.md) | A4 Redridge Mountains（17-22） |
| [quests/partyA_duskwood.md](quests/partyA_duskwood.md) | A5 Duskwood（22-27） |
| [quests/partyA_wetlands.md](quests/partyA_wetlands.md) | A6 Wetlands（27-29） |
| [quests/partyA_stranglethorn.md](quests/partyA_stranglethorn.md) | A7 Stranglethorn Vale（29-33+） |
| [quests/partyB_coldridge_dunmorogh.md](quests/partyB_coldridge_dunmorogh.md) | B1 Coldridge（1-6）+ B2 Dun Morogh / Kharanos / Ironforge（6-11） |
| [quests/partyB_lochmodan.md](quests/partyB_lochmodan.md) | B3 Loch Modan（11-16） |
| [quests/partyB_darkshore.md](quests/partyB_darkshore.md) | B4 Darkshore（16-21，经 Menethil 坐船） |
| [quests/partyB_ashenvale.md](quests/partyB_ashenvale.md) | B5 Ashenvale（21-25） |
| [quests/partyB_wetlands.md](quests/partyB_wetlands.md) | B6 Wetlands（25-28） |
| [quests/partyB_duskwood.md](quests/partyB_duskwood.md) | B7 Duskwood（28-31） |

### 天赋（1.12 名称，逐级加点）
[talents/warrior.md](talents/warrior.md) · [talents/paladin.md](talents/paladin.md) · [talents/rogue.md](talents/rogue.md) · [talents/priest.md](talents/priest.md) · [talents/mage.md](talents/mage.md)

### 技能训练 / 训练师位置 / 升级循环
[skills/warrior.md](skills/warrior.md) · [skills/paladin.md](skills/paladin.md) · [skills/rogue.md](skills/rogue.md) · [skills/priest.md](skills/priest.md) · [skills/mage.md](skills/mage.md)

### 其他
| 文件 | 内容 |
|---|---|
| [gold_professions.md](gold_professions.md) | 专业推荐、卖商人价格、有利润的配方、无拍卖行赚钱方法 |
| [general_tips.md](general_tips.md) | 飞行点、旅店、银行、危险精英/区域、bot 行为建议 |
| [efficiency.md](efficiency.md) | 练级效率常识清单：每条对照 bot 现状（已有 / 刚加 / 未做）和检查方法，supervisor 每轮按它找差距 |
| [data/README.md](data/README.md) | 机器可读数据说明（字段定义） |
| [tools/coords.py](tools/coords.py) | 世界坐标 ↔ 地图百分比换算函数 |

### 机器可读数据（`data/`）
| 文件 | 内容 |
|---|---|
| `data/quests.json` | 552 个任务（路线中使用 352 个）：id、name、level、min_level、zone、party、giver/ender{name,map,x,y,z}、objectives[{type,target,count,area{map,x,y,z,radius}}]、prereq、next、reward_pick{class:item} |
| `data/routes.json` | 每队按顺序的步骤（travel/accept/do/turnin/grind），含估计等级 |
| `data/zones.json` | WorldMapArea 区域边界（left/right/top/bottom）+ 客户端 TaxiNodes 飞行节点 |
| `data/talents.json` | 5 个职业的完整 1.12 天赋树 + 推荐加点顺序（10-60 每级一点） |
| `data/trainers.json` | 5 个职业训练师坐标 + 按等级的可学技能（spell_id、rank、费用） |
| `data/npcs.json` | 各枢纽服务 NPC（innkeeper/flight_master/repair/vendor/trainer/banker）坐标 |
| `data/flight_masters.json` | 所有飞行管理员坐标 |
| `data/gather_nodes.json` | 各区域矿点/草药点刷新坐标 |
| `data/crafting_vendor_profit.json` | 所有可训练配方：产物卖店价 − 材料价值 |


## Party A — 当前目标（按等级）

| 等级范围 | 区域 | 枢纽 NPC（世界坐标） | 关键任务 (id) | 下一个枢纽 | 详细文件 |
|---|---|---|---|---|---|
| 1-6 | Northshire Valley | Marshal McBride m0 (-8902.6, -162.6, 82.0) | A Threat Within (783), Kobold Camp Cleanup (7), Wolves Across the Border (33), Brotherhood of Thieves (18), Bounty on Garrick Padfoot (6), Skirmish at Echo Ridge (21), Report to Goldshire (54) | Elwynn Forest（Marshal Dughan） | [partyA_northshire_elwynn.md](quests/partyA_northshire_elwynn.md) |
| 6-12 | Elwynn Forest | Marshal Dughan m0 (-9465.5, 74.0, 56.8) | The Fargodeep Mine (62), Gold Dust Exchange (47), Kobold Candles (60), A Fishy Peril (40), Further Concerns (35), Find the Lost Guards (37), Discover Rolf's Fate (45), Report to Thomas (71) | Westfall（Gryan Stoutmantle） | [partyA_northshire_elwynn.md](quests/partyA_northshire_elwynn.md) |
| 12-17 | Westfall | Gryan Stoutmantle m0 (-10508.8, 1045.2, 60.7) | The People's Militia (12), The People's Militia (13), The People's Militia (14), The Killing Fields (9), Goretusk Liver Pie (22), Westfall Stew (36), Westfall Stew (38), Patrolling Westfall (102) | Redridge Mountains（Magistrate Solomon） | [partyA_westfall.md](quests/partyA_westfall.md) |
| 17-22 | Redridge Mountains | Magistrate Solomon m0 (-9218.6, -2221.8, 67.6) | The Lost Tools (125), The Everstill Bridge (89), The Price of Shoes (118), Redridge Goulash (92), Blackrock Menace (20), Blackrock Bounty (128) | Duskwood（Lord Ello Ebonlocke） | [partyA_redridge.md](quests/partyA_redridge.md) |
| 22-27 | Duskwood | Lord Ello Ebonlocke m0 (-10552.2, -1108.8, 31.5) | The Night Watch (56), The Night Watch (57), The Night Watch (58), Raven Hill (163), Deliveries to Sven (164), Supplies from Darkshire (148), Ghost Hair Thread (149), Return the Comb (154) | Wetlands（Captain Stoutfist） | [partyA_duskwood.md](quests/partyA_duskwood.md) |
| 27-29 | Wetlands | Captain Stoutfist m0 (-3732.5, -797.3, 26.8) | Claws from the Deep (279), Young Crocolisk Skins (484), Tramping Paws (276), In Search of The Excavation Team (305), In Search of The Excavation Team (306), Reclaiming Goods (281), Ormer's Revenge (294), Ormer's Revenge (295) | Stranglethorn Vale（Lieutenant Doren） | [partyA_wetlands.md](quests/partyA_wetlands.md) |
| 29-33 | Stranglethorn Vale | Lieutenant Doren m0 (-11296.9, -206.7, 75.9) | Welcome to the Jungle (583), Tiger Mastery (185), Tiger Mastery (186), Panther Mastery (190), Panther Mastery (191), The Second Rebellion (203), Raptor Mastery (194) | 继续：Stranglethorn / Hillsbrad / Arathi（30+） | [partyA_stranglethorn.md](quests/partyA_stranglethorn.md) |

## Party B — 当前目标（按等级）

| 等级范围 | 区域 | 枢纽 NPC（世界坐标） | 关键任务 (id) | 下一个枢纽 | 详细文件 |
|---|---|---|---|---|---|
| 1-6 | Coldridge Valley | Sten Stoutarm m0 (-6214.9, 328.2, 383.7) | Dwarven Outfitters (179), Coldridge Valley Mail Delivery (233), Coldridge Valley Mail Delivery (234), A New Threat (170), The Boar Hunter (183), The Troll Cave (182), The Stolen Journal (218), Senir's Observations (282) | Dun Morogh（Innkeeper Belm） | [partyB_coldridge_dunmorogh.md](quests/partyB_coldridge_dunmorogh.md) |
| 6-11 | Dun Morogh | Innkeeper Belm m0 (-5601.6, -531.2, 399.7) | Beer Basted Boar Ribs (384), Tools for Steelgrill (400), The Grizzled Den (313), Stocking Jetsteam (317), The Perfect Stout (315), Bitter Rivals (310), Operation Recombobulation (412), Frostmane Hold (287) | Loch Modan（Mountaineer Kadrell） | [partyB_coldridge_dunmorogh.md](quests/partyB_coldridge_dunmorogh.md) |
| 11-16 | Loch Modan | Mountaineer Kadrell m0 (-5367.6, -2936.2, 327.6) | Rat Catching (416), Thelsamar Blood Sausages (418), The Trogg Threat (267), In Defense of the King's Lands (224), In Defense of the King's Lands (237), In Defense of the King's Lands (263), Filthy Paws (307), Crocolisk Hunting (385) | Darkshore（Sentinel Glynda Nal'Shea） | [partyB_lochmodan.md](quests/partyB_lochmodan.md) |
| 16-21 | Darkshore | Sentinel Glynda Nal'Shea m1 (6437.9, 472.2, 7.9) | Bashal'Aran (954), Tools of the Highborne (958), Deep Ocean, Vast Sea (982), How Big a Threat? (984), How Big a Threat? (985), The Fall of Ameth'Aran (953), Cave Mushrooms (947), WANTED: Murkdeep! (4740) | Ashenvale（Raene Wolfrunner） | [partyB_darkshore.md](quests/partyB_darkshore.md) |
| 21-25 | Ashenvale | Raene Wolfrunner m1 (2767.2, -411.6, 111.5) | Raene's Cleansing (991), Raene's Cleansing (1023), Raene's Cleansing (1024), The Ancient Statuette (1007), The Zoram Strand (1008), Bathran's Hair (1010), Elemental Bracers (1016), An Aggressive Defense (1025) | Wetlands（Captain Stoutfist） | [partyB_ashenvale.md](quests/partyB_ashenvale.md) |
| 25-28 | Wetlands | Captain Stoutfist m0 (-3732.5, -797.3, 26.8) | Claws from the Deep (279), Young Crocolisk Skins (484), Tramping Paws (276), In Search of The Excavation Team (305), In Search of The Excavation Team (306), Reclaiming Goods (281), Ormer's Revenge (294), Ormer's Revenge (295) | Duskwood（Lord Ello Ebonlocke） | [partyB_wetlands.md](quests/partyB_wetlands.md) |
| 28-31 | Duskwood | Lord Ello Ebonlocke m0 (-10552.2, -1108.8, 31.5) | The Night Watch (56), The Night Watch (57), The Night Watch (58), Deliveries to Sven (164), Supplies from Darkshire (148), Ghost Hair Thread (149), Return the Comb (154), Deliver the Thread (157) | 继续：Stranglethorn / Hillsbrad / Arathi（30+） | [partyB_duskwood.md](quests/partyB_duskwood.md) |

说明：等级范围来自路线模拟（假设任务约占经验 55%，其余来自顺路击杀）。真实情况下组队击杀经验会被平分，可能比模拟慢 —— 遇到“任务都太高”时按 `routes.json` 里的 `grind` 步骤在指定坐标刷怪 1 级再回来。

## 数据来源
1. **cmangos classic-db**（github.com/cmangos/classic-db，`Full_DB/ClassicDB_1_12_1_z2815.sql.gz`，即本服使用的 1.12.1 数据库）：`quest_template`、`creature`/`gameobject` 刷新点、`creature_questrelation`/`creature_involvedrelation`/`gameobject_*relation`、`creature_loot_template`/`gameobject_loot_template`、`npc_trainer`、`spell_template`、`item_template`、`quest_poi(_points)`、`areatrigger_involvedrelation`。
2. **本机 1.12.1 客户端 `Data/patch.MPQ`** 中的 DBC：`WorldMapArea.dbc`（区域边界）、`AreaTable.dbc`、`AreaTrigger.dbc`（探索任务坐标）、`TaxiNodes.dbc`、`Talent.dbc`/`TalentTab.dbc`（天赋树，名称与游戏内完全一致）。
3. 路线分段、危险区域、升级循环、天赋取舍、专业建议：基于经典 1.12 升级知识人工编写（中文说明）。

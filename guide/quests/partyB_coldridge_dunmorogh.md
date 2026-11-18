# Party B 任务路线：Coldridge Valley + Dun Morogh
成员：Dwarf Warrior、Gnome Mage
> 本文件由 cmangos classic-db（1.12.1）自动生成的路线 + 人工说明组成。所有坐标是**服务器世界坐标**（map, x, y, z），可直接给 bot 寻路；后面的 `≈ Zone px,py` 是换算出的地图百分比，方便人类对照 wowhead/Questie。`est_level` 是模拟估算（假设任务经验约占总经验55%，其余来自顺路杀怪），bot 应以真实等级为准：**任务等级 > 当前等级+3（两人队）/ +4（三人队）就先跳过**。

## B1 — Coldridge Valley（任务等级窗口 1-6，目标等级 6）
**枢纽**：Sten Stoutarm。模拟结束时预计等级 ≈ 6.0，完成任务累计 13 个。

**区域说明 / 危险区域**：新手谷（1-5级）。危险：Frostmane Troll 洞穴（Grik'nir the Cold 6级）、Rockjaw Trogg 在西北；Coldridge Valley 只有 Adlin Pridedrift（General Supplies）。北面隧道 Coldridge Pass 通 Kharanos。

**Coldridge Valley 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Marryk Nurribit | Mage Trainer class_trainer | m0 (-6056.1, 388.2, 392.9) |
| Thran Khorman | Warrior Trainer class_trainer | m0 (-6084.8, 382.1, 395.6) |
| Durnan Furcutter | Cloth & Leather Armor Merchant repair,vendor | m0 (-6056.4, 385.2, 392.8) |
| Grundel Harkin | Armorer repair,vendor | m0 (-6104.5, 384.0, 395.6) |
| Rybrad Coldbank | Weaponsmith repair,vendor | m0 (-6101.1, 390.6, 395.6) |
| Adlin Pridedrift | General Supplies vendor | m0 (-6225.2, 320.4, 383.3) |

### 步骤（按顺序执行）

| # | 动作 | 任务 (id) | NPC / 目标 | 世界坐标 | 估计等级 | 备注 |
|---|---|---|---|---|---|---|
| 1 | 接 | Dwarven Outfitters (179) [L1] | Sten Stoutarm | m0 (-6214.9, 328.2, 383.7) ≈ Dun Morogh 29.9,71.2 | 1.0 |  |
| 2 | 做 | Dwarven Outfitters (179) | collect Tough Wolf Meat ×8 | m0 (-6315.9, 384.2, 380.1) ≈ Dun Morogh 28.8,74.3 r=119 | 1.0 | |
| 3 | 交 | Dwarven Outfitters (179) | Sten Stoutarm | m0 (-6214.9, 328.2, 383.7) ≈ Dun Morogh 29.9,71.2 | →1.4 | +80xp Warrior→Boar Handler Gloves; Mage→Rabbit Handler Gloves |
| 4 | 接 | Coldridge Valley Mail Delivery (233) [L3] | Sten Stoutarm | m0 (-6214.9, 328.2, 383.7) ≈ Dun Morogh 29.9,71.2 | 1.4 |  |
| 5 | 接 | Simple Rune (3106) [L1] | Sten Stoutarm | m0 (-6214.9, 328.2, 383.7) ≈ Dun Morogh 29.9,71.2 | 1.4 | 仅 Warrior |
| 6 | 接 | Glyphic Memorandum (3114) [L1] | Sten Stoutarm | m0 (-6214.9, 328.2, 383.7) ≈ Dun Morogh 29.9,71.2 | 1.4 | 仅 Mage |
| 7 | 接 | A New Threat (170) [L2] | Balir Frosthammer | m0 (-6216.5, 339.0, 383.5) ≈ Dun Morogh 29.7,71.3 | 1.4 |  |
| 8 | 交 | Simple Rune (3106) | Thran Khorman | m0 (-6084.8, 382.1, 395.6) ≈ Dun Morogh 28.8,67.2 | →1.5 | +40xp  |
| 9 | 交 | Glyphic Memorandum (3114) | Marryk Nurribit | m0 (-6056.1, 388.2, 392.9) ≈ Dun Morogh 28.7,66.4 | →1.7 | +40xp  |
| 10 | 接 | The Boar Hunter (183) [L3] | Talin Keeneye | m0 (-6222.5, 689.0, 385.0) ≈ Dun Morogh 22.6,71.4 | 1.7 |  |
| 11 | 交 | Coldridge Valley Mail Delivery (233) | Talin Keeneye | m0 (-6222.5, 689.0, 385.0) ≈ Dun Morogh 22.6,71.4 | →2.3 | +190xp  |
| 12 | 接 | Coldridge Valley Mail Delivery (234) [L4] | Talin Keeneye | m0 (-6222.5, 689.0, 385.0) ≈ Dun Morogh 22.6,71.4 | 2.3 |  |
| 13 | 做 | The Boar Hunter (183) | kill Small Crag Boar ×12 | m0 (-6225.4, 727.5, 386.9) ≈ Dun Morogh 21.8,71.5 r=126 | 2.3 | |
| 14 | 交 | The Boar Hunter (183) | Talin Keeneye | m0 (-6222.5, 689.0, 385.0) ≈ Dun Morogh 22.6,71.4 | →2.8 | +250xp Warrior→Dwarven Leather Pants; Mage→Dwarven Cloth Britches |
| 15 | 做 | A New Threat (170) | kill Burly Rockjaw Trogg ×6 | m0 (-6303.7, 595.0, 387.5) ≈ Dun Morogh 24.5,73.9 r=150 | 2.8 | |
| 16 | 接 | The Troll Cave (182) [L4] | Grelin Whitebeard | m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7 | 2.8 |  |
| 17 | 交 | Coldridge Valley Mail Delivery (234) | Grelin Whitebeard | m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7 | →3.2 | +270xp  |
| 18 | 接 | A Refugee's Quandary (3361) [L3] | Felix Whindlebolt | m0 (-6098.1, 396.1, 395.5) ≈ Dun Morogh 28.5,67.6 | 3.2 |  |
| 19 | 做 | A New Threat (170) | kill Rockjaw Trogg ×6 | m0 (-6367.8, 282.6, 382.2) ≈ Dun Morogh 30.9,75.9 r=83 | 3.2 | |
| 20 | 交 | A New Threat (170) | Balir Frosthammer | m0 (-6216.5, 339.0, 383.5) ≈ Dun Morogh 29.7,71.3 | →3.4 | +170xp Warrior→Rustic Belt; Mage→Snow Boots |
| 21 | 做 | The Troll Cave (182) | kill Frostmane Troll Whelp ×14 | m0 (-6512.3, 398.6, 385.3) ≈ Dun Morogh 28.5,80.3 r=98 | 3.4 | |
| 22 | 做 | A Refugee's Quandary (3361) | collect Felix's Bucket of Bolts ×1 | m0 (-6480.0, 505.3, 386.0) ≈ Dun Morogh 26.3,79.3 r=25 | 3.4 | |
| 23 | 交 | The Troll Cave (182) | Grelin Whitebeard | m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7 | →3.9 | +360xp Warrior→Anvilmar Sledge; Mage→Anvilmar Knife |
| 24 | 接 | The Stolen Journal (218) [L5] | Grelin Whitebeard | m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7 | 3.9 |  |
| 25 | 做 | A Refugee's Quandary (3361) | collect Felix's Chest ×1 | m0 (-6503.9, 680.4, 387.3) ≈ Dun Morogh 22.8,80.0 r=25 | 3.9 | |
| 26 | 做 | A Refugee's Quandary (3361) | collect Felix's Box ×1 | m0 (-6374.8, 773.7, 386.2) ≈ Dun Morogh 20.9,76.1 r=25 | 3.9 | |
| 27 | 交 | A Refugee's Quandary (3361) | Felix Whindlebolt | m0 (-6098.1, 396.1, 395.5) ≈ Dun Morogh 28.5,67.6 | →4.1 | +250xp  |
| 28 | 接 | Scalding Mornbrew Delivery (3364) [L5] | Nori Pridedrift | m0 (-6371.1, 571.8, 385.8) ≈ Dun Morogh 25.0,76.0 | 4.1 | timed 300s |
| 29 | 交 | Scalding Mornbrew Delivery (3364) | Durnan Furcutter | m0 (-6056.4, 385.2, 392.8) ≈ Dun Morogh 28.8,66.4 | →4.3 | +230xp  |
| 30 | 接 | Bring Back the Mug (3365) [L5] | Durnan Furcutter | m0 (-6056.4, 385.2, 392.8) ≈ Dun Morogh 28.8,66.4 | 4.3 |  |
| 31 | 交 | Bring Back the Mug (3365) | Nori Pridedrift | m0 (-6371.1, 571.8, 385.8) ≈ Dun Morogh 25.0,76.0 | →4.7 | +450xp  |
| 32 | 做 | The Stolen Journal (218) | collect Grelin Whitebeard's Journal ×1 | m0 (-6508.8, 300.8, 370.3) ≈ Dun Morogh 30.5,80.2 r=25 | 4.7 | |
| 33 | 交 | The Stolen Journal (218) | Grelin Whitebeard | m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7 | →5.2 | +550xp Warrior→Dwarven Kite Shield; Mage→Smooth Walking Staff |
| 34 | 接 | Senir's Observations (282) [L5] | Grelin Whitebeard | m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7 | 5.2 |  |
| 35 | 交 | Senir's Observations (282) | Mountaineer Thalos | m0 (-6235.9, 153.0, 428.4) ≈ Dun Morogh 33.5,71.8 | →5.4 | +340xp  |
| 36 | 接 | Senir's Observations (420) [L5] | Mountaineer Thalos | m0 (-6235.9, 153.0, 428.4) ≈ Dun Morogh 33.5,71.8 | 5.4 |  |
| 37 | **刷怪** | — | Wendigo (L6-7) | m0 (-5515.3, -241.0, 353.6) ≈ Dun Morogh 41.5,49.9 r=117 | 5.4 | 刷到 6 级再继续（任务不够时的补充） |

### 任务详情

#### [179] Dwarven Outfitters（等级 1，最低 1）
- 给予：Sten Stoutarm m0 (-6214.9, 328.2, 383.7) ≈ Dun Morogh 29.9,71.2
- 交付：Sten Stoutarm m0 (-6214.9, 328.2, 383.7) ≈ Dun Morogh 29.9,71.2
- 目标原文：*Sten Stoutarm would like 8 pieces of Tough Wolf Meat.*
  - collect **Tough Wolf Meat** ×8 @ m0 (-6315.9, 384.2, 380.1) ≈ Dun Morogh 28.8,74.3 r=119；来源：Ragged Young Wolf(80%), Ragged Timber Wolf(80%), Timber Wolf(80%), Young Wolf(80%)
- 奖励选择：Warrior → Boar Handler Gloves；Mage → Rabbit Handler Gloves
- 满经验 80 xp

#### [233] Coldridge Valley Mail Delivery（等级 3，最低 1）
- 给予：Sten Stoutarm m0 (-6214.9, 328.2, 383.7) ≈ Dun Morogh 29.9,71.2
- 交付：Talin Keeneye m0 (-6222.5, 689.0, 385.0) ≈ Dun Morogh 22.6,71.4
- 任务链：前置 179 (Dwarven Outfitters)，后续 234 (Coldridge Valley Mail Delivery)
- 目标原文：*Deliver the stack of letters to Talin Keeneye.*
  - deliver **A Stack of Letters** ×1 @ — r=None
- 满经验 190 xp

#### [3106] Simple Rune（等级 1，最低 1）
- 给予：Sten Stoutarm m0 (-6214.9, 328.2, 383.7) ≈ Dun Morogh 29.9,71.2
- 交付：Thran Khorman m0 (-6084.8, 382.1, 395.6) ≈ Dun Morogh 28.8,67.2
- 任务链：前置 179 (Dwarven Outfitters)，后续 无
- 目标原文：*Read the Simple Rune and speak to Thran Khorman in Coldridge Valley.*
  - deliver **Simple Rune** ×1 @ — r=None
- 满经验 40 xp

#### [3114] Glyphic Memorandum（等级 1，最低 1）
- 给予：Sten Stoutarm m0 (-6214.9, 328.2, 383.7) ≈ Dun Morogh 29.9,71.2
- 交付：Marryk Nurribit m0 (-6056.1, 388.2, 392.9) ≈ Dun Morogh 28.7,66.4
- 任务链：前置 179 (Dwarven Outfitters)，后续 无
- 目标原文：*Read the Glyphic Memorandum and speak to Marryk Nurribit inside Anvilmar above Coldridge Valley.*
  - deliver **Glyphic Memorandum** ×1 @ — r=None
- 满经验 40 xp

#### [170] A New Threat（等级 2，最低 1）
- 给予：Balir Frosthammer m0 (-6216.5, 339.0, 383.5) ≈ Dun Morogh 29.7,71.3
- 交付：Balir Frosthammer m0 (-6216.5, 339.0, 383.5) ≈ Dun Morogh 29.7,71.3
- 任务链：前置 179 (Dwarven Outfitters)，后续 无
- 目标原文：*Balir Frosthammer wants you to kill 6 Rockjaw Troggs and 6 Burly Rockjaw Troggs.*
  - kill **Rockjaw Trogg** ×6 @ m0 (-6367.8, 282.6, 382.2) ≈ Dun Morogh 30.9,75.9 r=83
  - kill **Burly Rockjaw Trogg** ×6 @ m0 (-6303.7, 595.0, 387.5) ≈ Dun Morogh 24.5,73.9 r=150
- 奖励选择：Warrior → Rustic Belt；Mage → Snow Boots
- 满经验 170 xp

#### [183] The Boar Hunter（等级 3，最低 1）
- 给予：Talin Keeneye m0 (-6222.5, 689.0, 385.0) ≈ Dun Morogh 22.6,71.4
- 交付：Talin Keeneye m0 (-6222.5, 689.0, 385.0) ≈ Dun Morogh 22.6,71.4
- 目标原文：*Talin Keeneye would like you to kill 12 Small Crag Boars.*
  - kill **Small Crag Boar** ×12 @ m0 (-6225.4, 727.5, 386.9) ≈ Dun Morogh 21.8,71.5 r=126
- 奖励选择：Warrior → Dwarven Leather Pants；Mage → Dwarven Cloth Britches
- 满经验 250 xp

#### [234] Coldridge Valley Mail Delivery（等级 4，最低 1）
- 给予：Talin Keeneye m0 (-6222.5, 689.0, 385.0) ≈ Dun Morogh 22.6,71.4
- 交付：Grelin Whitebeard m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7
- 任务链：前置 233 (Coldridge Valley Mail Delivery)，后续 无
- 目标原文：*Deliver the letter to Grelin Whitebeard.*
  - deliver **A Letter to Grelin Whitebeard** ×1 @ — r=None
- 奖励金钱：7c；满经验 270 xp

#### [182] The Troll Cave（等级 4，最低 1）
- 给予：Grelin Whitebeard m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7
- 交付：Grelin Whitebeard m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7
- 任务链：前置 无，后续 218 (The Stolen Journal)
- 目标原文：*Grelin Whitebeard would like you to kill 14 Frostmane Troll Whelps.*
  - kill **Frostmane Troll Whelp** ×14 @ m0 (-6512.3, 398.6, 385.3) ≈ Dun Morogh 28.5,80.3 r=98
- 奖励选择：Warrior → Anvilmar Sledge；Mage → Anvilmar Knife
- 满经验 360 xp

#### [3361] A Refugee's Quandary（等级 3，最低 3）
- 给予：Felix Whindlebolt m0 (-6098.1, 396.1, 395.5) ≈ Dun Morogh 28.5,67.6
- 交付：Felix Whindlebolt m0 (-6098.1, 396.1, 395.5) ≈ Dun Morogh 28.5,67.6
- 目标原文：*Bring Felix's Box, Felix's Chest and Felix's Bucket of Bolts to Felix Whindlebolt in Anvilmar.*
  - collect **Felix's Box** ×1 @ m0 (-6374.8, 773.7, 386.2) ≈ Dun Morogh 20.9,76.1 r=25；来源：Felix's Box(100%)
  - collect **Felix's Chest** ×1 @ m0 (-6503.9, 680.4, 387.3) ≈ Dun Morogh 22.8,80.0 r=25；来源：Felix's Chest(100%)
  - collect **Felix's Bucket of Bolts** ×1 @ m0 (-6480.0, 505.3, 386.0) ≈ Dun Morogh 26.3,79.3 r=25；来源：Felix's Bucket of Bolts(100%)
- 奖励金钱：50c；满经验 250 xp

#### [218] The Stolen Journal（等级 5，最低 1）
- 给予：Grelin Whitebeard m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7
- 交付：Grelin Whitebeard m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7
- 任务链：前置 182 (The Troll Cave)，后续 282 (Senir's Observations)
- 目标原文：*Grelin Whitebeard wants you to kill Grik'nir the Cold, and retrieve his journal.*
  - collect **Grelin Whitebeard's Journal** ×1 @ m0 (-6508.8, 300.8, 370.3) ≈ Dun Morogh 30.5,80.2 r=25；来源：Grik'nir the Cold(100%)
- 奖励选择：Warrior → Dwarven Kite Shield；Mage → Smooth Walking Staff
- 满经验 550 xp

#### [3364] Scalding Mornbrew Delivery（等级 5，最低 4）
- 给予：Nori Pridedrift m0 (-6371.1, 571.8, 385.8) ≈ Dun Morogh 25.0,76.0
- 交付：Durnan Furcutter m0 (-6056.4, 385.2, 392.8) ≈ Dun Morogh 28.8,66.4
- 目标原文：*Take a Scalding Mornbrew to Durnan Furcutter inside Anvilmar before it gets cold in five minutes!*
  - deliver **Durnan's Scalding Mornbrew** ×1 @ — r=None
- 满经验 230 xp
- ⚠ 标记：timed 300s

#### [3365] Bring Back the Mug（等级 5，最低 4）
- 给予：Durnan Furcutter m0 (-6056.4, 385.2, 392.8) ≈ Dun Morogh 28.8,66.4
- 交付：Nori Pridedrift m0 (-6371.1, 571.8, 385.8) ≈ Dun Morogh 25.0,76.0
- 任务链：前置 3364 (Scalding Mornbrew Delivery)，后续 无
- 目标原文：*Return Nori's Mug to Nori Pridedrift.*
  - deliver **Nori's Mug** ×1 @ — r=None
- 奖励金钱：50c；满经验 450 xp

#### [282] Senir's Observations（等级 5，最低 1）
- 给予：Grelin Whitebeard m0 (-6363, 567.1, 385.9) ≈ Dun Morogh 25.1,75.7
- 交付：Mountaineer Thalos m0 (-6235.9, 153.0, 428.4) ≈ Dun Morogh 33.5,71.8
- 任务链：前置 218 (The Stolen Journal)，后续 420 (Senir's Observations)
- 目标原文：*Speak with Mountaineer Thalos.*
  - deliver **Grelin's Report** ×1 @ — r=None
- 满经验 340 xp

#### [420] Senir's Observations（等级 5，最低 1）
- 给予：Mountaineer Thalos m0 (-6235.9, 153.0, 428.4) ≈ Dun Morogh 33.5,71.8
- 交付：Senir Whitebeard m0 (-5644.4, -499.2, 396.8) ≈ Dun Morogh 46.7,53.8
- 任务链：前置 282 (Senir's Observations)，后续 无
- 目标原文：*Deliver Grelin's report to Senir Whitebeard in Kharanos.*
  - deliver **Grelin's Report** ×1 @ — r=None
- 满经验 340 xp

## B2 — Dun Morogh（任务等级窗口 1-12，目标等级 11）
**枢纽**：Innkeeper Belm。模拟结束时预计等级 ≈ 11.3，完成任务累计 45 个。

**区域说明 / 危险区域**：Kharanos（卡拉诺斯）枢纽：Thunderbrew Distillery 里 Innkeeper Belm 绑炉石；全部职业训练师在同一建筑及附近。Ironforge（铁炉堡）飞行点 Gryth Thurden (-4821.1,-1152.4)。危险：**Gnomeregan** 入口（西北，副本+Leper Gnome/Trogg 很多）；Frostmane Hold 洞（Frostmane 巨魔 Seer 施法），Shimmer Ridge 巨魔；**Vagash**（11级狼，Kharanos 东北山上）；The Grizzled Den 的 Wendigo；Gol'Bolar Quarry 的 Trogg 较密。

**Kharanos 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Granis Swiftaxe | Warrior Trainer class_trainer | m0 (-5605.7, -530.4, 399.7) |
| Magis Sparkmantle | Mage Trainer class_trainer | m0 (-5586.9, -537.2, 403.6) |
| Innkeeper Belm | Innkeeper innkeeper,vendor | m0 (-5601.6, -531.2, 399.7) |
| Milli Featherwhistle | Mechanostrider Merchant innkeeper,vendor | m0 (-5451.6, -617.3, 394.5) |
| Boran Ironclink | Armorer repair,vendor | m0 (-5576.2, -422.0, 397.4) |
| Gamili Frosthide | Cloth & Leather Armor Merchant repair,vendor | m0 (-5582.0, -423.1, 397.4) |
| Grawn Thromwyn | Weaponsmith repair,vendor | m0 (-5590.7, -428.4, 397.4) |
| Thrawn Boltar | Blacksmithing Supplies repair,vendor | m0 (-5569.0, -429.1, 397.4) |
| Kreg Bilmn | General Supplies vendor | m0 (-5597.7, -521.9, 399.7) |

**Ironforge 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Bailey Stonemantle | Banker banker | m0 (-4886.6, -997.6, 504.0) |
| Barnum Stonemantle | Banker banker | m0 (-4877.4, -990.0, 504.0) |
| Soleil Stonemantle | Banker banker | m0 (-4895.6, -1004.7, 504.0) |
| Bilban Tosslespanner | Warrior Trainer class_trainer | m0 (-5035.7, -1234.6, 507.8) |
| Bink | Mage Trainer class_trainer | m0 (-4613.0, -929.0, 501.2) |
| Dink | Mage Trainer class_trainer | m0 (-4614.5, -928.4, 501.2) |
| Juli Stormkettle | Mage Trainer class_trainer | m0 (-4604.9, -921.5, 501.2) |
| Kelstrum Stonebreaker | Warrior Trainer class_trainer | m0 (-5044.9, -1243.1, 507.8) |
| Kelv Sternhammer | Warrior Trainer class_trainer | m0 (-5047.5, -1269.7, 510.4) |
| Nittlebur Sparkfizzle | Mage Trainer class_trainer | m0 (-4601.8, -918.6, 524.8) |
| Gryth Thurden | Gryphon Master flight_master | m0 (-4821.1, -1152.4, 502.3) |
| Innkeeper Firebrew | Innkeeper innkeeper,vendor | m0 (-4840.7, -857.1, 502.0) |
| Bingus | Weapon Merchant repair,vendor | m0 (-4653.2, -893.6, 508.9) |
| Brenwyn Wintersteel | Blade Merchant repair,vendor | m0 (-5037.1, -1206.7, 502.3) |
| Bretta Goldfury | Gun Merchant repair,vendor | m0 (-4913.4, -1284.5, 505.4) |
| Bromiir Ormsen | Heavy Armor Merchant repair,vendor | m0 (-4876.7, -964.4, 511.8) |
| Dolkin Craghelm | Mail Armor Merchant repair,vendor | m0 (-5033.0, -1139.4, 505.4) |
| Dolman Steelfury | Weapon Merchant repair,vendor | m0 (-4916, -996.6, 502.1) |
| Grenil Steelfury | Weapon Merchant repair,vendor | m0 (-4914.1, -998.0, 502.1) |
| Harick Boulderdrum | Wands Merchant repair,vendor | m0 (-4653.3, -896.5, 502.3) |
| Hegnar Swiftaxe | Axe Merchant repair,vendor | m0 (-5034.4, -1205.3, 502.3) |
| Hjoldir Stoneblade | Blade Merchant repair,vendor | m0 (-4605.1, -1069.3, 503.7) |
| Ingrys Stonebrow | Cloth Armor Merchant repair,vendor | m0 (-4596.4, -1016.0, 512.0) |
| Kelomir Ironhand | Maces & Staves repair,vendor | m0 (-5037.3, -1208.1, 509.0) |
| Lissyphus Finespindle | Light Armor Merchant repair,vendor | m0 (-5033.4, -1146.1, 505.4) |
| Maeva Snowbraid | Robe Merchant repair,vendor | m0 (-4600.9, -1019.4, 505.4) |
| Mangorn Flinthammer | Heavy Armor Merchant repair,vendor | m0 (-4874.9, -966.2, 505.2) |
| Olthran Craghelm | Heavy Armor Merchant repair,vendor | m0 (-5030.4, -1147.3, 512.1) |
| Raena Flinthammer | Light Armor Merchant repair,vendor | m0 (-4872.0, -971.5, 505.2) |
| Skolmin Goldfury | Bow Merchant repair,vendor | m0 (-4921.1, -1281.0, 512.0) |
| Thalgus Thunderfist | Weapon Merchant repair,vendor | m0 (-5041.1, -1200.2, 502.3) |
| Thurgrum Deepforge | Blacksmithing Supplies repair,vendor | m0 (-4795.0, -1122.6, 498.9) |
| Barim Jurgenstaad | Reagent Vendor vendor | m0 (-4865.2, -865.3, 502.3) |
| Bruuk Barleybeard | Bartender vendor | m0 (-4975.2, -1287.0, 502.1) |
| Emrul Riknussun | Cooking Supplier vendor | m0 (-4766.4, -1187.0, 502.8) |
| Ginny Longberry | Reagent Vendor vendor | m0 (-4715.9, -961.3, 505.4) |

### 步骤（按顺序执行）

| # | 动作 | 任务 (id) | NPC / 目标 | 世界坐标 | 估计等级 | 备注 |
|---|---|---|---|---|---|---|
| 1 | **前往** | — | Dun Morogh（Innkeeper Belm） | m0 (-5601.6, -531.2, 399.7) ≈ Dun Morogh 47.4,52.5 | 6.0 | Walk out of Coldridge Valley through the north tunnel (Coldridge Pass) to Kharanos; set hearthstone at Innkeeper Belm (Thunderbrew Distillery). |
| 2 | 接 | Beer Basted Boar Ribs (384) [L7] | Ragnar Thunderbrew | m0 (-5596.2, -504.1, 400.7) ≈ Dun Morogh 46.8,52.4 | 6.0 |  |
| 3 | 接 | Tools for Steelgrill (400) [L5] | Tharek Blackstone | m0 (-5573.8, -464.5, 402.1) ≈ Dun Morogh 46.0,51.7 | 6.0 |  |
| 4 | 交 | Senir's Observations (420) | Senir Whitebeard | m0 (-5644.4, -499.2, 396.8) ≈ Dun Morogh 46.7,53.8 | →6.2 | +340xp  |
| 5 | 接 | Ammo for Rumbleshot (5541) [L6] | Loslor Rudge | m0 (-5499.7, -664.6, 395.4) ≈ Dun Morogh 50.1,49.4 | 6.2 |  |
| 6 | 交 | Tools for Steelgrill (400) | Beldin Steelgrill | m0 (-5489.0, -682.3, 394.4) ≈ Dun Morogh 50.4,49.1 | →6.2 | +100xp  |
| 7 | 接 | The Grizzled Den (313) [L7] | Pilot Stonegear | m0 (-5473.2, -641.8, 393.3) ≈ Dun Morogh 49.6,48.6 | 6.2 |  |
| 8 | 接 | Stocking Jetsteam (317) [L6] | Pilot Bellowfiz | m0 (-5466.5, -632.1, 393.9) ≈ Dun Morogh 49.4,48.4 | 6.2 |  |
| 9 | 做 | Ammo for Rumbleshot (5541) | collect Rumbleshot's Ammo ×1 | m0 (-5746.9, -371.4, 365.9) ≈ Dun Morogh 44.1,56.9 r=25 | 6.2 | |
| 10 | 做 | Beer Basted Boar Ribs (384) | collect Rhapsody Malt ×1 | m0 (-5726.7, -315.1, None) ≈ Dun Morogh 43.0,56.3 r=60 | 6.2 | |
| 11 | 做 | Stocking Jetsteam (317) | collect Thick Bear Fur ×2 | m0 (-5861.8, -186.0, 359.9) ≈ Dun Morogh 40.4,60.4 r=86 | 6.2 | |
| 12 | 交 | Ammo for Rumbleshot (5541) | Hegnar Rumbleshot | m0 (-6015.5, -201.5, 407.4) ≈ Dun Morogh 40.7,65.1 | →6.5 | +550xp  |
| 13 | 做 | Beer Basted Boar Ribs (384) | collect Crag Boar Rib ×6 | m0 (-5955.7, -463.4, 406.4) ≈ Dun Morogh 46.0,63.3 r=156 | 6.5 | |
| 14 | 交 | Beer Basted Boar Ribs (384) | Ragnar Thunderbrew | m0 (-5596.2, -504.1, 400.7) ≈ Dun Morogh 46.8,52.4 | →6.8 | +625xp  |
| 15 | 做 | The Grizzled Den (313) | collect Wendigo Mane ×8 | m0 (-5506.5, -242.8, 353.8) ≈ Dun Morogh 41.5,49.6 r=135 | 6.8 | |
| 16 | 做 | Stocking Jetsteam (317) | collect Chunk of Boar Meat ×4 | m0 (-5495.3, -92.2, 431.6) ≈ Dun Morogh 38.5,49.3 r=119 | 6.8 | |
| 17 | 接 | The Perfect Stout (315) [L9] | Rejold Barleybrew | m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7 | 6.8 |  |
| 18 | 接 | Bitter Rivals (310) [L6] | Marleth Barleybrew | m0 (-5372.0, 315.4, 394.4) ≈ Dun Morogh 30.2,45.5 | 6.8 |  |
| 19 | 接 | Supplies to Tannok (2160) [L5] | Hands Springsprocket | m0 (-6248.8, 135.0, 431.7) ≈ Dun Morogh 33.8,72.2 | 6.8 |  |
| 20 | 交 | Supplies to Tannok (2160) | Tannok Frosthammer | m0 (-5590.8, -523.3, 399.7) ≈ Dun Morogh 47.2,52.2 | →6.9 | +110xp Warrior→Tough Jerky; Mage→Tough Jerky |
| 21 | 交 | Bitter Rivals (310) | Unguarded Thunder Ale Barrel | m0 (-5607.2, -547.9, 393.0) ≈ Dun Morogh 47.7,52.7 | →6.9 | +140xp  |
| 22 | 接 | Return to Marleth (311) [L7] | Unguarded Thunder Ale Barrel | m0 (-5607.2, -547.9, 393.0) ≈ Dun Morogh 47.7,52.7 | 6.9 |  |
| 23 | 交 | The Grizzled Den (313) | Pilot Stonegear | m0 (-5473.2, -641.8, 393.3) ≈ Dun Morogh 49.6,48.6 | →7.2 | +625xp  |
| 24 | 交 | Stocking Jetsteam (317) | Pilot Bellowfiz | m0 (-5466.5, -632.1, 393.9) ≈ Dun Morogh 49.4,48.4 | →7.5 | +675xp  |
| 25 | 接 | Evershine (318) [L7] | Pilot Bellowfiz | m0 (-5466.5, -632.1, 393.9) ≈ Dun Morogh 49.4,48.4 | 7.5 |  |
| 26 | 接 | Operation Recombobulation (412) [L10] | Razzle Sprysprocket | m0 (-5497.9, -455.8, 395.4) ≈ Dun Morogh 45.8,49.4 | 7.5 |  |
| 27 | 接 | Frostmane Hold (287) [L9] | Senir Whitebeard | m0 (-5644.4, -499.2, 396.8) ≈ Dun Morogh 46.7,53.8 | 7.5 | scripted_event (explore/escort/script) |
| 28 | 做 | The Perfect Stout (315) | collect Shimmerweed ×6 | m0 (-5037.2, -257.5, 444.2) ≈ Dun Morogh 41.8,35.3 r=57 | 7.5 | |
| 29 | 交 | Return to Marleth (311) | Marleth Barleybrew | m0 (-5372.0, 315.4, 394.4) ≈ Dun Morogh 30.2,45.5 | →7.7 | +625xp  |
| 30 | 交 | The Perfect Stout (315) | Rejold Barleybrew | m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7 | →8.0 | +775xp Warrior→Goat Fur Cloak; Mage→Goat Fur Cloak |
| 31 | 接 | Shimmer Stout (413) [L10] | Rejold Barleybrew | m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7 | 8.0 |  |
| 32 | 交 | Evershine (318) | Rejold Barleybrew | m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7 | →8.1 | +160xp  |
| 33 | 接 | A Favor for Evershine (319) [L8] | Rejold Barleybrew | m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7 | 8.1 |  |
| 34 | 做 | A Favor for Evershine (319) | kill Ice Claw Bear ×6 | m0 (-5287.8, 324.3, 396.4) ≈ Dun Morogh 30.0,43.0 r=167 | 8.1 | |
| 35 | 做 | A Favor for Evershine (319) | kill Elder Crag Boar ×8 | m0 (-5292.8, 427.6, 388.0) ≈ Dun Morogh 27.9,43.1 r=140 | 8.1 | |
| 36 | 做 | Operation Recombobulation (412) | collect Restabilization Cog ×8 | m0 (-5271.3, 557.1, 384.4) ≈ Dun Morogh 25.3,42.5 r=88 | 8.1 | |
| 37 | 做 | Operation Recombobulation (412) | collect Gyromechanic Gear ×8 | m0 (-5271.3, 557.1, 384.4) ≈ Dun Morogh 25.3,42.5 r=88 | 8.1 | |
| 38 | 做 | Frostmane Hold (287) | kill Frostmane Headhunter ×5 | m0 (-5576.0, 641.2, 398.5) ≈ Dun Morogh 23.6,51.7 r=122 | 8.1 | |
| 39 | 做 | Frostmane Hold (287) | explore areatrigger 169 ×1 | m0 (-5586.5, 679.3, 385.0) ≈ Dun Morogh 22.8,52.1 r=8 | 8.1 | |
| 40 | 接 | Rejold's New Brew (415) [L10] | Tharek Blackstone | m0 (-5573.8, -464.5, 402.1) ≈ Dun Morogh 46.0,51.7 | 8.1 |  |
| 41 | 交 | Operation Recombobulation (412) | Razzle Sprysprocket | m0 (-5497.9, -455.8, 395.4) ≈ Dun Morogh 45.8,49.4 | →8.4 | +850xp Warrior→Driving Gloves; Mage→Oil-stained Cloak |
| 42 | 交 | Frostmane Hold (287) | Senir Whitebeard | m0 (-5644.4, -499.2, 396.8) ≈ Dun Morogh 46.7,53.8 | →8.6 | +600xp Warrior→Stone Buckler; Mage→Warm Winter Robe |
| 43 | 接 | The Reports (291) [L10] | Senir Whitebeard | m0 (-5644.4, -499.2, 396.8) ≈ Dun Morogh 46.7,53.8 | 8.6 |  |
| 44 | 交 | Rejold's New Brew (415) | Rejold Barleybrew | m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7 | →8.6 | +85xp  |
| 45 | 交 | The Reports (291) | Senator Barin Redstone | m0 (-4872.6, -1026.3, 505.8) ≈ Dun Morogh 57.4,30.3 | →8.7 | +420xp  |
| 46 | 接 | The Public Servant (433) [L11] | Senator Mehr Stonehallow | m0 (-5714.7, -1580, 383.3) ≈ Dun Morogh 68.7,56.0 | 8.7 |  |
| 47 | 接 | Those Blasted Troggs! (432) [L9] | Foreman Stonebrow | m0 (-5726.6, -1600.3, 386.1) ≈ Dun Morogh 69.1,56.3 | 8.7 |  |
| 48 | 做 | Those Blasted Troggs! (432) | kill Rockjaw Skullthumper ×6 | m0 (-5669.8, -1699.0, 360.8) ≈ Dun Morogh 71.1,54.6 r=135 | 8.7 | |
| 49 | 做 | The Public Servant (433) | kill Rockjaw Bonesnapper ×10 | m0 (-5604.9, -1715.4, 357.7) ≈ Dun Morogh 71.4,52.6 r=76 | 8.7 | |
| 50 | 交 | Those Blasted Troggs! (432) | Foreman Stonebrow | m0 (-5726.6, -1600.3, 386.1) ≈ Dun Morogh 69.1,56.3 | →9.0 | +600xp  |
| 51 | 交 | The Public Servant (433) | Senator Mehr Stonehallow | m0 (-5714.7, -1580, 383.3) ≈ Dun Morogh 68.7,56.0 | →9.1 | +650xp  |
| 52 | 接 | Protecting the Herd (314) [L12] | Rudra Amberstill | m0 (-5513.8, -1304.7, 404.6) ≈ Dun Morogh 63.1,49.8 | 9.1 | group/elite (suggested 0 players) |
| 53 | 做 | Protecting the Herd (314) | collect Fang of Vagash ×1 | m0 (-5389.0, -1282.0, 445.9) ≈ Dun Morogh 62.6,46.0 r=25 | 9.1 | |
| 54 | 交 | Protecting the Herd (314) | Rudra Amberstill | m0 (-5513.8, -1304.7, 404.6) ≈ Dun Morogh 63.1,49.8 | →9.4 | +900xp Warrior→Coldridge Hammer; Mage→Rancher's Trousers |
| 55 | 做 | A Favor for Evershine (319) | kill Snow Leopard ×8 | m0 (-5801.5, -1196.7, 382.9) ≈ Dun Morogh 60.9,58.6 r=110 | 9.4 | |
| 56 | 接 | The Lost Pilot (419) [L10] | Pilot Hammerfoot | m0 (-5163.7, -2329.6, 400.7) ≈ Dun Morogh 83.9,39.2 | 9.4 |  |
| 57 | 交 | The Lost Pilot (419) | A Dwarven Corpse | m0 (-5064.8, -2121.7, 404.4) ≈ Dun Morogh 79.7,36.2 | →9.5 | +420xp  |
| 58 | 接 | A Pilot's Revenge (417) [L11] | A Dwarven Corpse | m0 (-5064.8, -2121.7, 404.4) ≈ Dun Morogh 79.7,36.2 | 9.5 |  |
| 59 | 做 | A Pilot's Revenge (417) | collect Mangy Claw ×1 | m0 (-5116.9, -2054.6, 427.0) ≈ Dun Morogh 78.3,37.8 r=25 | 9.5 | |
| 60 | 交 | A Pilot's Revenge (417) | Pilot Hammerfoot | m0 (-5163.7, -2329.6, 400.7) ≈ Dun Morogh 83.9,39.2 | →9.7 | +650xp Warrior→Craftsman's Dagger; Mage→Craftsman's Dagger |
| 61 | 交 | Shimmer Stout (413) | Mountaineer Barleybrew | m0 (-5479.8, -2447.1, 400.7) ≈ Dun Morogh 86.3,48.8 | →9.8 | +420xp  |
| 62 | 接 | Stout to Kadrell (414) [L10] | Mountaineer Barleybrew | m0 (-5479.8, -2447.1, 400.7) ≈ Dun Morogh 86.3,48.8 | 9.8 |  |
| 63 | 交 | Stout to Kadrell (414) | Mountaineer Kadrell | m0 (-5367.6, -2936.2, 327.6) ≈ Dun Morogh 96.2,45.4 | →10.0 | +625xp  |
| 64 | 接 | Tundra MacGrann's Stolen Stash (312) [L12] | Tundra MacGrann | m0 (-5573.0, 99.3, 483.9) ≈ Dun Morogh 34.6,51.7 | 10.0 |  |
| 65 | 做 | Tundra MacGrann's Stolen Stash (312) | collect MacGrann's Dried Meats ×1 | m0 (-5647.7, -94.8, 418.1) ≈ Dun Morogh 38.5,53.9 r=25 | 10.0 | |
| 66 | 交 | Tundra MacGrann's Stolen Stash (312) | Tundra MacGrann | m0 (-5573.0, 99.3, 483.9) ≈ Dun Morogh 34.6,51.7 | →10.2 | +900xp Warrior→Ironwrought Bracers; Mage→Wooly Mittens |
| 67 | 交 | A Favor for Evershine (319) | Rejold Barleybrew | m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7 | →10.3 | +525xp  |
| 68 | 接 | Return to Bellowfiz (320) [L8] | Rejold Barleybrew | m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7 | 10.3 |  |
| 69 | 接 | Muren Stormpike (1679) [L10] | Granis Swiftaxe | m0 (-5605.7, -530.4, 399.7) ≈ Dun Morogh 47.4,52.6 | 10.3 | 仅 Warrior |
| 70 | 接 | Speak with Bink (1879) [L10] | Magis Sparkmantle | m0 (-5586.9, -537.2, 403.6) ≈ Dun Morogh 47.5,52.1 | 10.3 | 仅 Mage |
| 71 | 交 | Return to Bellowfiz (320) | Pilot Bellowfiz | m0 (-5466.5, -632.1, 393.9) ≈ Dun Morogh 49.4,48.4 | →10.5 | +875xp Warrior→Gnarled Short Staff; Mage→Gnarled Short Staff |
| 72 | 交 | Muren Stormpike (1679) | Muren Stormpike | m0 (-5045.5, -1273.1, 510.4) ≈ Dun Morogh 62.4,35.6 | →10.6 | +85xp  |
| 73 | 接 | Vejrek (1678) [L11] | Muren Stormpike | m0 (-5045.5, -1273.1, 510.4) ≈ Dun Morogh 62.4,35.6 | 10.6 | 仅 Warrior |
| 74 | 交 | Speak with Bink (1879) | Bink | m0 (-4613.0, -929.0, 501.2) ≈ Ironforge 27.2,8.3 | →10.6 | +85xp  |
| 75 | 接 | Mage-tastic Gizmonitor (1880) [L10] | Bink | m0 (-4613.0, -929.0, 501.2) ≈ Ironforge 27.2,8.3 | 10.6 | 仅 Mage |
| 76 | 做 | Mage-tastic Gizmonitor (1880) | collect Mage-tastic Gizmonitor ×1 | m0 (-5073.0, 436.8, 410.8) ≈ Dun Morogh 27.7,36.4 r=25 | 10.6 | |
| 77 | 做 | Vejrek (1678) | collect Vejrek's Head ×1 | m0 (-5780.0, 431.4, 426.6) ≈ Dun Morogh 27.8,58.0 r=25 | 10.6 | |
| 78 | 交 | Mage-tastic Gizmonitor (1880) | Bink | m0 (-4613.0, -929.0, 501.2) ≈ Ironforge 27.2,8.3 | →10.8 | +850xp Warrior→Arcane Orb; Mage→Arcane Staff |
| 79 | 交 | Vejrek (1678) | Muren Stormpike | m0 (-5045.5, -1273.1, 510.4) ≈ Dun Morogh 62.4,35.6 | →11.0 | +1100xp  |
| 80 | 接 | Tormus Deepforge (1680) [L11] | Muren Stormpike | m0 (-5045.5, -1273.1, 510.4) ≈ Dun Morogh 62.4,35.6 | 11.0 | 仅 Warrior |
| 81 | 交 | Tormus Deepforge (1680) | Tormus Deepforge | m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5 | →11.1 | +90xp  |
| 82 | 接 | Ironband's Compound (1681) [L11] | Tormus Deepforge | m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5 | 11.1 | 仅 Warrior |
| 83 | 做 | Ironband's Compound (1681) | collect Umbral Ore ×1 | m0 (-5918.1, -2037.6, 400.8) ≈ Dun Morogh 78.0,62.2 r=25 | 11.1 | |
| 84 | 交 | Ironband's Compound (1681) | Tormus Deepforge | m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5 | →11.2 | +650xp  |
| 85 | 接 | Grey Iron Weapons (1682) [L10] | Tormus Deepforge | m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5 | 11.2 | 仅 Warrior |
| 86 | 交 | Grey Iron Weapons (1682) | Tormus Deepforge | m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5 | →11.3 | +625xp Warrior→Umbral Axe; Mage→Umbral Sword |

### 任务详情

#### [384] Beer Basted Boar Ribs（等级 7，最低 5）
- 给予：Ragnar Thunderbrew m0 (-5596.2, -504.1, 400.7) ≈ Dun Morogh 46.8,52.4
- 交付：Ragnar Thunderbrew m0 (-5596.2, -504.1, 400.7) ≈ Dun Morogh 46.8,52.4
- 目标原文：*Ragnar Thunderbrew in Kharanos wants 6 Crag Boar Ribs and a mug of Rhapsody Malt.*
  - collect **Crag Boar Rib** ×6 @ m0 (-5955.7, -463.4, 406.4) ≈ Dun Morogh 46.0,63.3 r=156；来源：Large Crag Boar(52.8%), Crag Boar(52.4%), Elder Crag Boar(50.9%), Scarred Crag Boar(46.1%)
  - collect **Rhapsody Malt** ×1 @ m0 (-5726.7, -315.1, None) ≈ Dun Morogh 43.0,56.3 r=60
- 奖励金钱：175c；满经验 625 xp

#### [400] Tools for Steelgrill（等级 5，最低 2）
- 给予：Tharek Blackstone m0 (-5573.8, -464.5, 402.1) ≈ Dun Morogh 46.0,51.7
- 交付：Beldin Steelgrill m0 (-5489.0, -682.3, 394.4) ≈ Dun Morogh 50.4,49.1
- 目标原文：*Deliver Steelgrill's Tools to Beldin Steelgrill.*
  - deliver **Steelgrill's Tools** ×1 @ — r=None
- 奖励金钱：25c；满经验 100 xp

#### [5541] Ammo for Rumbleshot（等级 6，最低 5）
- 给予：Loslor Rudge m0 (-5499.7, -664.6, 395.4) ≈ Dun Morogh 50.1,49.4
- 交付：Hegnar Rumbleshot m0 (-6015.5, -201.5, 407.4) ≈ Dun Morogh 40.7,65.1
- 目标原文：*Bring Rumbleshot's Ammo to Hegnar Rumbleshot in Dun Morogh.*
  - collect **Rumbleshot's Ammo** ×1 @ m0 (-5746.9, -371.4, 365.9) ≈ Dun Morogh 44.1,56.9 r=25；来源：Ammo Crate(100%)
- 奖励金钱：125c；满经验 550 xp

#### [313] The Grizzled Den（等级 7，最低 4）
- 给予：Pilot Stonegear m0 (-5473.2, -641.8, 393.3) ≈ Dun Morogh 49.6,48.6
- 交付：Pilot Stonegear m0 (-5473.2, -641.8, 393.3) ≈ Dun Morogh 49.6,48.6
- 目标原文：*Gather 8 Wendigo Manes and bring them to Pilot Stonegear.*
  - collect **Wendigo Mane** ×8 @ m0 (-5506.5, -242.8, 353.8) ≈ Dun Morogh 41.5,49.6 r=135；来源：Wendigo(60%), Edan the Howler(60%), Young Wendigo(60%), Old Icebeard(60%)
- 奖励金钱：175c；满经验 625 xp

#### [317] Stocking Jetsteam（等级 6，最低 2）
- 给予：Pilot Bellowfiz m0 (-5466.5, -632.1, 393.9) ≈ Dun Morogh 49.4,48.4
- 交付：Pilot Bellowfiz m0 (-5466.5, -632.1, 393.9) ≈ Dun Morogh 49.4,48.4
- 任务链：前置 无，后续 318 (Evershine)
- 目标原文：*Gather 4 Chunks of Boar Meat and 2 Thick Bear Furs, and deliver them to Pilot Bellowfiz at Steelgrill's Depot.*
  - collect **Chunk of Boar Meat** ×4 @ m0 (-5495.3, -92.2, 431.6) ≈ Dun Morogh 38.5,49.3 r=119；来源：Mangy Mountain Boar(81.9%), Mountain Boar(81.2%), Large Crag Boar(45.2%), Elder Crag Boar(45.1%)
  - collect **Thick Bear Fur** ×2 @ m0 (-5861.8, -186.0, 359.9) ≈ Dun Morogh 40.4,60.4 r=86；来源：Young Black Bear(80%), Ice Claw Bear(80%)
- 奖励金钱：250c；满经验 675 xp

#### [315] The Perfect Stout（等级 9，最低 5）
- 给予：Rejold Barleybrew m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7
- 交付：Rejold Barleybrew m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7
- 任务链：前置 无，后续 413 (Shimmer Stout)
- 目标原文：*Bring 6 Shimmerweeds to Rejold Barleybrew in the Brewnall Village.*
  - collect **Shimmerweed** ×6 @ m0 (-5037.2, -257.5, 444.2) ≈ Dun Morogh 41.8,35.3 r=57；来源：Shimmerweed Basket(100%), Frostmane Seer(75%)
- 奖励选择：Warrior → Goat Fur Cloak；Mage → Goat Fur Cloak
- 满经验 775 xp

#### [310] Bitter Rivals（等级 6，最低 2）
- 给予：Marleth Barleybrew m0 (-5372.0, 315.4, 394.4) ≈ Dun Morogh 30.2,45.5
- 交付：Unguarded Thunder Ale Barrel m0 (-5607.2, -547.9, 393.0) ≈ Dun Morogh 47.7,52.7
- 任务链：前置 无，后续 311 (Return to Marleth)
- 目标原文：*In the basement of the Thunderbrew Distillery in Kharanos, replace a barrel of Thunder Ale with a Barrel of Barleybrew Scalder.*
  - deliver **Barrel of Barleybrew Scalder** ×1 @ — r=None
- 满经验 140 xp

#### [2160] Supplies to Tannok（等级 5，最低 1）
- 给予：Hands Springsprocket m0 (-6248.8, 135.0, 431.7) ≈ Dun Morogh 33.8,72.2
- 交付：Tannok Frosthammer m0 (-5590.8, -523.3, 399.7) ≈ Dun Morogh 47.2,52.2
- 目标原文：*Deliver the Crate of Inn Supplies to Tannok Frosthammer in Kharanos.*
  - deliver **Crate of Inn Supplies** ×1 @ — r=None
- 奖励选择：Warrior → Tough Jerky；Mage → Tough Jerky
- 满经验 110 xp

#### [311] Return to Marleth（等级 7，最低 2）
- 给予：Unguarded Thunder Ale Barrel m0 (-5607.2, -547.9, 393.0) ≈ Dun Morogh 47.7,52.7
- 交付：Marleth Barleybrew m0 (-5372.0, 315.4, 394.4) ≈ Dun Morogh 30.2,45.5
- 任务链：前置 310 (Bitter Rivals)，后续 无
- 目标原文：*Bring the barrel of Thunder Ale to Marleth Barleybrew at the Brewnall Village.*
  - deliver **Barrel of Thunder Ale** ×1 @ — r=None
- 奖励金钱：175c；满经验 625 xp

#### [318] Evershine（等级 7，最低 2）
- 给予：Pilot Bellowfiz m0 (-5466.5, -632.1, 393.9) ≈ Dun Morogh 49.4,48.4
- 交付：Rejold Barleybrew m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7
- 任务链：前置 317 (Stocking Jetsteam)，后续 319 (A Favor for Evershine)
- 目标原文：*Get a cask of Evershine from Rejold Barleybrew in Brewnall Village.*
  - talk **Rejold Barleybrew** ×1 @ m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7 r=5
- 满经验 160 xp

#### [412] Operation Recombobulation（等级 10，最低 7）
- 给予：Razzle Sprysprocket m0 (-5497.9, -455.8, 395.4) ≈ Dun Morogh 45.8,49.4
- 交付：Razzle Sprysprocket m0 (-5497.9, -455.8, 395.4) ≈ Dun Morogh 45.8,49.4
- 目标原文：*Bring Razzle Sprysprocket in Kharanos 8 Restabilization Cogs and 8 Gyromechanic Gears.*
  - collect **Restabilization Cog** ×8 @ m0 (-5271.3, 557.1, 384.4) ≈ Dun Morogh 25.3,42.5 r=88；来源：Leper Gnome(80%), Gibblewilt(80%)
  - collect **Gyromechanic Gear** ×8 @ m0 (-5271.3, 557.1, 384.4) ≈ Dun Morogh 25.3,42.5 r=88；来源：Leper Gnome(80%), Gibblewilt(80%)
- 奖励选择：Warrior → Driving Gloves；Mage → Oil-stained Cloak
- 满经验 850 xp

#### [287] Frostmane Hold（等级 9，最低 7）
- 给予：Senir Whitebeard m0 (-5644.4, -499.2, 396.8) ≈ Dun Morogh 46.7,53.8
- 交付：Senir Whitebeard m0 (-5644.4, -499.2, 396.8) ≈ Dun Morogh 46.7,53.8
- 任务链：前置 420 (Senir's Observations)，后续 291 (The Reports)
- 目标原文：*Explore Frostmane Hold, and kill 5 Frostmane Headhunters for Senir Whitebeard in Kharanos.*
  - kill **Frostmane Headhunter** ×5 @ m0 (-5576.0, 641.2, 398.5) ≈ Dun Morogh 23.6,51.7 r=122
  - explore **areatrigger 169** ×1 @ m0 (-5586.5, 679.3, 385.0) ≈ Dun Morogh 22.8,52.1 r=8
- 奖励选择：Warrior → Stone Buckler；Mage → Warm Winter Robe
- 满经验 600 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [413] Shimmer Stout（等级 10，最低 8）
- 给予：Rejold Barleybrew m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7
- 交付：Mountaineer Barleybrew m0 (-5479.8, -2447.1, 400.7) ≈ Dun Morogh 86.3,48.8
- 任务链：前置 315 (The Perfect Stout)，后续 414 (Stout to Kadrell)
- 目标原文：*Take the Barrel of Shimmer Stout to Mountaineer Barleybrew.*
  - deliver **Barrel of Shimmer Stout** ×1 @ — r=None
- 满经验 420 xp

#### [319] A Favor for Evershine（等级 8，最低 2）
- 给予：Rejold Barleybrew m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7
- 交付：Rejold Barleybrew m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7
- 任务链：前置 318 (Evershine)，后续 320 (Return to Bellowfiz)
- 目标原文：*Kill 6 Ice Claw Bears, 8 Elder Crag Boars, and 8 Snow Leopards, and then return to Rejold Barleybrew in Brewnall Village.*
  - kill **Ice Claw Bear** ×6 @ m0 (-5287.8, 324.3, 396.4) ≈ Dun Morogh 30.0,43.0 r=167
  - kill **Elder Crag Boar** ×8 @ m0 (-5292.8, 427.6, 388.0) ≈ Dun Morogh 27.9,43.1 r=140
  - kill **Snow Leopard** ×8 @ m0 (-5801.5, -1196.7, 382.9) ≈ Dun Morogh 60.9,58.6 r=110
- 满经验 525 xp

#### [415] Rejold's New Brew（等级 10，最低 8）
- 给予：Tharek Blackstone m0 (-5573.8, -464.5, 402.1) ≈ Dun Morogh 46.0,51.7
- 交付：Rejold Barleybrew m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7
- 任务链：前置 无，后续 413 (Shimmer Stout)
- 目标原文：*Speak with Rejold Barleybrew.*
  - talk **Rejold Barleybrew** ×1 @ m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7 r=5
- 满经验 85 xp

#### [291] The Reports（等级 10，最低 1）
- 给予：Senir Whitebeard m0 (-5644.4, -499.2, 396.8) ≈ Dun Morogh 46.7,53.8
- 交付：Senator Barin Redstone m0 (-4872.6, -1026.3, 505.8) ≈ Dun Morogh 57.4,30.3
- 任务链：前置 287 (Frostmane Hold)，后续 无
- 目标原文：*Deliver Senir's report to Senator Barin Redstone in Ironforge.*
  - deliver **Senir's Report** ×1 @ — r=None
- 奖励金钱：175c；满经验 420 xp

#### [433] The Public Servant（等级 11，最低 6）
- 给予：Senator Mehr Stonehallow m0 (-5714.7, -1580, 383.3) ≈ Dun Morogh 68.7,56.0
- 交付：Senator Mehr Stonehallow m0 (-5714.7, -1580, 383.3) ≈ Dun Morogh 68.7,56.0
- 目标原文：*Kill 10 Rockjaw Bonesnappers for Senator Mehr Stonehallow at the Gol'Bolar quarry.*
  - kill **Rockjaw Bonesnapper** ×10 @ m0 (-5604.9, -1715.4, 357.7) ≈ Dun Morogh 71.4,52.6 r=76
- 奖励金钱：300c；满经验 650 xp

#### [432] Those Blasted Troggs!（等级 9，最低 5）
- 给予：Foreman Stonebrow m0 (-5726.6, -1600.3, 386.1) ≈ Dun Morogh 69.1,56.3
- 交付：Foreman Stonebrow m0 (-5726.6, -1600.3, 386.1) ≈ Dun Morogh 69.1,56.3
- 目标原文：*Kill 6 Rockjaw Skullthumpers for Foreman Stonebrow at the Gol'Bolar quarry.*
  - kill **Rockjaw Skullthumper** ×6 @ m0 (-5669.8, -1699.0, 360.8) ≈ Dun Morogh 71.1,54.6 r=135
- 奖励金钱：200c；满经验 600 xp

#### [314] Protecting the Herd（等级 12，最低 6）
- 给予：Rudra Amberstill m0 (-5513.8, -1304.7, 404.6) ≈ Dun Morogh 63.1,49.8
- 交付：Rudra Amberstill m0 (-5513.8, -1304.7, 404.6) ≈ Dun Morogh 63.1,49.8
- 目标原文：*Rudra Amberstill wants you to slay Vagash and bring his fang to her at the Ram ranch.*
  - collect **Fang of Vagash** ×1 @ m0 (-5389.0, -1282.0, 445.9) ≈ Dun Morogh 62.6,46.0 r=25；来源：Vagash(100%)
- 奖励选择：Warrior → Coldridge Hammer；Mage → Rancher's Trousers
- 满经验 900 xp
- ⚠ 标记：group/elite (suggested 0 players)

#### [419] The Lost Pilot（等级 10，最低 8）
- 给予：Pilot Hammerfoot m0 (-5163.7, -2329.6, 400.7) ≈ Dun Morogh 83.9,39.2
- 交付：A Dwarven Corpse m0 (-5064.8, -2121.7, 404.4) ≈ Dun Morogh 79.7,36.2
- 任务链：前置 无，后续 417 (A Pilot's Revenge)
- 目标原文：*Find Pilot Hildelve.*
  - talk **A Dwarven Corpse** ×1 @ m0 (-5064.8, -2121.7, 404.4) ≈ Dun Morogh 79.7,36.2 r=5
- 满经验 420 xp

#### [417] A Pilot's Revenge（等级 11，最低 8）
- 给予：A Dwarven Corpse m0 (-5064.8, -2121.7, 404.4) ≈ Dun Morogh 79.7,36.2
- 交付：Pilot Hammerfoot m0 (-5163.7, -2329.6, 400.7) ≈ Dun Morogh 83.9,39.2
- 任务链：前置 419 (The Lost Pilot)，后续 无
- 目标原文：*Kill Mangeclaw.  Bring his Mangy Claw and Hildelve's Journal to Pilot Hammerfoot.*
  - collect **Mangy Claw** ×1 @ m0 (-5116.9, -2054.6, 427.0) ≈ Dun Morogh 78.3,37.8 r=25；来源：Mangeclaw(100%)
  - deliver **Hildelve's Journal** ×1 @ — r=None
- 奖励选择：Warrior → Craftsman's Dagger；Mage → Craftsman's Dagger
- 满经验 650 xp

#### [414] Stout to Kadrell（等级 10，最低 8）
- 给予：Mountaineer Barleybrew m0 (-5479.8, -2447.1, 400.7) ≈ Dun Morogh 86.3,48.8
- 交付：Mountaineer Kadrell m0 (-5367.6, -2936.2, 327.6) ≈ Dun Morogh 96.2,45.4
- 任务链：前置 413 (Shimmer Stout)，后续 无
- 目标原文：*Take the Cask of Shimmer Stout to Mountaineer Kadrell.*
  - deliver **Cask of Shimmer Stout** ×1 @ — r=None
- 满经验 625 xp

#### [312] Tundra MacGrann's Stolen Stash（等级 12，最低 7）
- 给予：Tundra MacGrann m0 (-5573.0, 99.3, 483.9) ≈ Dun Morogh 34.6,51.7
- 交付：Tundra MacGrann m0 (-5573.0, 99.3, 483.9) ≈ Dun Morogh 34.6,51.7
- 目标原文：*Retrieve Tundra MacGrann's dried meats from the stolen meat locker in Old Icebeard's cave.*
  - collect **MacGrann's Dried Meats** ×1 @ m0 (-5647.7, -94.8, 418.1) ≈ Dun Morogh 38.5,53.9 r=25；来源：MacGrann's Meat Locker(100%)
- 奖励选择：Warrior → Ironwrought Bracers；Mage → Wooly Mittens
- 满经验 900 xp

#### [320] Return to Bellowfiz（等级 8，最低 2）
- 给予：Rejold Barleybrew m0 (-5378.4, 315.3, 394.3) ≈ Dun Morogh 30.2,45.7
- 交付：Pilot Bellowfiz m0 (-5466.5, -632.1, 393.9) ≈ Dun Morogh 49.4,48.4
- 任务链：前置 319 (A Favor for Evershine)，后续 无
- 目标原文：*Give the cask of Evershine to Pilot Bellowfiz at Steelgrill's Depot.*
  - deliver **Cask of Evershine** ×1 @ — r=None
- 奖励选择：Warrior → Gnarled Short Staff；Mage → Gnarled Short Staff
- 满经验 875 xp

#### [1679] Muren Stormpike（等级 10，最低 10）
- 给予：Granis Swiftaxe m0 (-5605.7, -530.4, 399.7) ≈ Dun Morogh 47.4,52.6
- 交付：Muren Stormpike m0 (-5045.5, -1273.1, 510.4) ≈ Dun Morogh 62.4,35.6
- 任务链：前置 无，后续 1678 (Vejrek)
- 目标原文：*Speak with Muren Stormpike.*
  - talk **Muren Stormpike** ×1 @ m0 (-5045.5, -1273.1, 510.4) ≈ Dun Morogh 62.4,35.6 r=5
- 满经验 85 xp

#### [1879] Speak with Bink（等级 10，最低 10）
- 给予：Magis Sparkmantle m0 (-5586.9, -537.2, 403.6) ≈ Dun Morogh 47.5,52.1
- 交付：Bink m0 (-4613.0, -929.0, 501.2) ≈ Ironforge 27.2,8.3
- 任务链：前置 无，后续 1880 (Mage-tastic Gizmonitor)
- 目标原文：*Speak with Bink in Ironforge.*
  - talk **Bink** ×1 @ m0 (-4613.0, -929.0, 501.2) ≈ Ironforge 27.2,8.3 r=5
- 满经验 85 xp

#### [1678] Vejrek（等级 11，最低 10）
- 给予：Muren Stormpike m0 (-5045.5, -1273.1, 510.4) ≈ Dun Morogh 62.4,35.6
- 交付：Muren Stormpike m0 (-5045.5, -1273.1, 510.4) ≈ Dun Morogh 62.4,35.6
- 任务链：前置 1679 (Muren Stormpike)，后续 1680 (Tormus Deepforge)
- 目标原文：*Bring Vejrek's Head to Muren Stormpike in Ironforge.*
  - collect **Vejrek's Head** ×1 @ m0 (-5780.0, 431.4, 426.6) ≈ Dun Morogh 27.8,58.0 r=25；来源：Vejrek(100%)
- 满经验 1100 xp

#### [1880] Mage-tastic Gizmonitor（等级 10，最低 10）
- 给予：Bink m0 (-4613.0, -929.0, 501.2) ≈ Ironforge 27.2,8.3
- 交付：Bink m0 (-4613.0, -929.0, 501.2) ≈ Ironforge 27.2,8.3
- 任务链：前置 1879 (Speak with Bink)，后续 无
- 目标原文：*Bring Bink her Mage-tastic Gizmonitor.*
  - collect **Mage-tastic Gizmonitor** ×1 @ m0 (-5073.0, 436.8, 410.8) ≈ Dun Morogh 27.7,36.4 r=25；来源：Bink's Toolbox(100%)
- 奖励选择：Warrior → Arcane Orb；Mage → Arcane Staff
- 满经验 850 xp

#### [1680] Tormus Deepforge（等级 11，最低 10）
- 给予：Muren Stormpike m0 (-5045.5, -1273.1, 510.4) ≈ Dun Morogh 62.4,35.6
- 交付：Tormus Deepforge m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5
- 任务链：前置 1678 (Vejrek)，后续 1681 (Ironband's Compound)
- 目标原文：*Speak with Tormus Deepforge.*
  - talk **Tormus Deepforge** ×1 @ m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5 r=5
- 满经验 90 xp

#### [1681] Ironband's Compound（等级 11，最低 10）
- 给予：Tormus Deepforge m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5
- 交付：Tormus Deepforge m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5
- 任务链：前置 1680 (Tormus Deepforge)，后续 1682 (Grey Iron Weapons)
- 目标原文：*Bring a load of Umbral Ore to Tormus Deepforge in Ironforge.*
  - collect **Umbral Ore** ×1 @ m0 (-5918.1, -2037.6, 400.8) ≈ Dun Morogh 78.0,62.2 r=25；来源：Ironband's Strongbox(100%)
- 满经验 650 xp

#### [1682] Grey Iron Weapons（等级 10，最低 10）
- 给予：Tormus Deepforge m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5
- 交付：Tormus Deepforge m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5
- 任务链：前置 1681 (Ironband's Compound)，后续 无
  - talk **Tormus Deepforge** ×1 @ m0 (-4793.4, -1098.2, 498.9) ≈ Ironforge 48.6,42.5 r=5
- 奖励选择：Warrior → Umbral Axe；Mage → Umbral Sword
- 满经验 625 xp

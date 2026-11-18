# Party A 任务路线：Northshire Valley + Elwynn Forest
成员：Human Paladin、NightElf Rogue、Human Priest
> 本文件由 cmangos classic-db（1.12.1）自动生成的路线 + 人工说明组成。所有坐标是**服务器世界坐标**（map, x, y, z），可直接给 bot 寻路；后面的 `≈ Zone px,py` 是换算出的地图百分比，方便人类对照 wowhead/Questie。`est_level` 是模拟估算（假设任务经验约占总经验55%，其余来自顺路杀怪），bot 应以真实等级为准：**任务等级 > 当前等级+3（两人队）/ +4（三人队）就先跳过**。

## A1 — Northshire Valley（任务等级窗口 1-6，目标等级 6）
**枢纽**：Marshal McBride。模拟结束时预计等级 ≈ 6.0，完成任务累计 16 个。

**区域说明 / 危险区域**：新手村（1-5级）。Echo Ridge Mine（回音山矿洞）深处 Kobold Laborer 较密，三人一起进。Garrick Padfoot（5级，带2个 Defias Thug）在东南葡萄园木屋，建议4级后组队打。Northshire 只有 Brother Danil（General Supplies）可以卖垃圾/买水和食物。暗夜精灵盗贼在本服也出生在这里，但 Human 专属的 Encrypted Letter 不能接（脚本已过滤）。

**Northshire Valley 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Brother Sammuel | Paladin Trainer class_trainer | m0 (-8914.6, -215.0, 82.3) |
| Jorik Kerridan | Rogue Trainer class_trainer | m0 (-8863.5, -210.9, 80.8) |
| Priestess Anetta | Priest Trainer class_trainer | m0 (-8853.6, -193.3, 82.1) |
| Dermot Johns | Cloth & Leather Armor Merchant repair,vendor | m0 (-8897.7, -115.3, 82.0) |
| Godric Rothgar | Armorer & Shieldcrafter repair,vendor | m0 (-8898.2, -119.8, 82.0) |
| Janos Hammerknuckle | Weaponsmith repair,vendor | m0 (-8909.5, -104.2, 82.0) |
| Brother Danil | General Supplies vendor | m0 (-8901.6, -112.7, 82.0) |

**Goldshire 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Brother Wilhelm | Paladin Trainer class_trainer | m0 (-9468.1, 109.0, 57.7) |
| Keryn Sylvius | Rogue Trainer class_trainer | m0 (-9465.8, 12.6, 63.9) |
| Priestess Josetta | Priest Trainer class_trainer | m0 (-9460.8, 33.1, 63.9) |
| Innkeeper Farley | Innkeeper innkeeper,vendor | m0 (-9462.7, 16.2, 57.0) |
| Andrew Krighton | Armorer & Shieldcrafter repair,vendor | m0 (-9464.1, 87.9, 58.3) |
| Corina Steele | Weaponsmith repair,vendor | m0 (-9464.9, 94.0, 58.5) |
| Kurran Steele | Cloth & Leather Armor Merchant repair,vendor | m0 (-9457.6, 99.7, 58.4) |
| Barkeep Dobbins | Bartender vendor | m0 (-9460.0, 8.4, 57.1) |
| Brog Hamfist | General Supplies vendor | m0 (-9465.3, 9.6, 57.1) |
| Tharynn Bouden | Trade Supplies vendor | m0 (-9494.1, 83.9, 56.7) |
| Toddrick | Butcher vendor | m0 (-9466.4, 0.1, 57.0) |

### 步骤（按顺序执行）

| # | 动作 | 任务 (id) | NPC / 目标 | 世界坐标 | 估计等级 | 备注 |
|---|---|---|---|---|---|---|
| 1 | 接 | A Threat Within (783) [L1] | Deputy Willem | m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9 | 1.0 |  |
| 2 | 交 | A Threat Within (783) | Marshal McBride | m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 | →1.2 | +40xp  |
| 3 | 接 | Kobold Camp Cleanup (7) [L2] | Marshal McBride | m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 | 1.2 |  |
| 4 | 接 | Eagan Peltskinner (5261) [L2] | Deputy Willem | m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9 | 1.2 |  |
| 5 | 交 | Eagan Peltskinner (5261) | Eagan Peltskinner | m0 (-8869.2, -163.2, 81.0) ≈ Elwynn Forest 48.9,40.2 | →1.6 | +85xp  |
| 6 | 接 | Wolves Across the Border (33) [L2] | Eagan Peltskinner | m0 (-8869.2, -163.2, 81.0) ≈ Elwynn Forest 48.9,40.2 | 1.6 |  |
| 7 | 做 | Wolves Across the Border (33) | collect Tough Wolf Meat ×8 | m0 (-8868.2, -120.3, 81.2) ≈ Elwynn Forest 47.7,40.1 r=140 | 1.6 | |
| 8 | 交 | Wolves Across the Border (33) | Eagan Peltskinner | m0 (-8869.2, -163.2, 81.0) ≈ Elwynn Forest 48.9,40.2 | →2.2 | +170xp Paladin→Wolfskin Bracers; Rogue→Wolfskin Bracers; Priest→Soft Fur-lined Shoes |
| 9 | 接 | Brotherhood of Thieves (18) [L4] | Deputy Willem | m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9 | 2.2 |  |
| 10 | 接 | Milly Osworth (3903) [L4] | Deputy Willem | m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9 | 2.2 |  |
| 11 | 交 | Milly Osworth (3903) | Milly Osworth | m0 (-8850.3, -224.0, 81.8) ≈ Elwynn Forest 50.7,39.3 | →2.2 | +35xp  |
| 12 | 接 | Milly's Harvest (3904) [L4] | Milly Osworth | m0 (-8850.3, -224.0, 81.8) ≈ Elwynn Forest 50.7,39.3 | 2.2 |  |
| 13 | 做 | Kobold Camp Cleanup (7) | kill Kobold Vermin ×10 | m0 (-8779.0, -173.8, 81.7) ≈ Elwynn Forest 49.2,36.3 r=70 | 2.2 | |
| 14 | 交 | Kobold Camp Cleanup (7) | Marshal McBride | m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 | →2.6 | +170xp  |
| 15 | 接 | Investigate Echo Ridge (15) [L3] | Marshal McBride | m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 | 2.6 |  |
| 16 | 接 | Consecrated Letter (3101) [L1] | Marshal McBride | m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 | 2.6 | 仅 Paladin |
| 17 | 接 | Hallowed Letter (3103) [L1] | Marshal McBride | m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 | 2.6 | 仅 Priest |
| 18 | 交 | Consecrated Letter (3101) | Brother Sammuel | m0 (-8914.6, -215.0, 82.3) ≈ Elwynn Forest 50.4,42.1 | →2.6 | +40xp  |
| 19 | 交 | Hallowed Letter (3103) | Priestess Anetta | m0 (-8853.6, -193.3, 82.1) ≈ Elwynn Forest 49.8,39.5 | →2.7 | +40xp  |
| 20 | 做 | Investigate Echo Ridge (15) | kill Kobold Worker ×10 | m0 (-8739.8, -161.5, 85.6) ≈ Elwynn Forest 48.9,34.6 r=101 | 2.7 | |
| 21 | 交 | Investigate Echo Ridge (15) | Marshal McBride | m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 | →3.1 | +250xp  |
| 22 | 接 | Skirmish at Echo Ridge (21) [L5] | Marshal McBride | m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 | 3.1 |  |
| 23 | 做 | Brotherhood of Thieves (18) | collect Red Burlap Bandana ×12 | m0 (-9034.0, -347.5, 73.9) ≈ Elwynn Forest 54.2,47.3 r=117 | 3.1 | |
| 24 | 做 | Milly's Harvest (3904) | collect Milly's Harvest ×8 | m0 (-9070.6, -337.4, 73.5) ≈ Elwynn Forest 54.0,48.9 r=38 | 3.1 | |
| 25 | 交 | Brotherhood of Thieves (18) | Deputy Willem | m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9 | →3.6 | +360xp Paladin→Militia Warhammer; Rogue→Militia Dagger; Priest→Militia Quarterstaff |
| 26 | 接 | Bounty on Garrick Padfoot (6) [L5] | Deputy Willem | m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9 | 3.6 |  |
| 27 | 交 | Milly's Harvest (3904) | Milly Osworth | m0 (-8850.3, -224.0, 81.8) ≈ Elwynn Forest 50.7,39.3 | →3.9 | +180xp  |
| 28 | 接 | Grape Manifest (3905) [L4] | Milly Osworth | m0 (-8850.3, -224.0, 81.8) ≈ Elwynn Forest 50.7,39.3 | 3.9 |  |
| 29 | 交 | Grape Manifest (3905) | Brother Neals | m0 (-8902.1, -181.6, 113.2) ≈ Elwynn Forest 49.5,41.6 | →4.2 | +360xp Paladin→Latched Belt; Rogue→Wine-stained Cloak; Priest→Wine-stained Cloak |
| 30 | 做 | Skirmish at Echo Ridge (21) | kill Kobold Laborer ×12 | m0 (-8595.6, -160.7, 86.8) ≈ Elwynn Forest 48.9,28.3 r=65 | 4.2 | |
| 31 | 交 | Skirmish at Echo Ridge (21) | Marshal McBride | m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 | →4.6 | +450xp Paladin→Outfitter Boots; Rogue→Outfitter Belt; Priest→Outfitter Gloves |
| 32 | 接 | Report to Goldshire (54) [L5] | Marshal McBride | m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 | 4.6 |  |
| 33 | 做 | Bounty on Garrick Padfoot (6) | collect Garrick's Head ×1 | m0 (-9056.5, -460.9, 72.8) ≈ Elwynn Forest 57.5,48.3 r=25 | 4.6 | |
| 34 | 交 | Bounty on Garrick Padfoot (6) | Deputy Willem | m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9 | →4.9 | +340xp Paladin→Layered Tunic; Rogue→Layered Tunic; Priest→Tapered Pants |
| 35 | 交 | Report to Goldshire (54) | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | →5.1 | +230xp  |
| 36 | 接 | In Favor of the Light (5623) [L4] | Priestess Anetta | m0 (-8853.6, -193.3, 82.1) ≈ Elwynn Forest 49.8,39.5 | 5.1 | 仅 Priest |
| 37 | 交 | In Favor of the Light (5623) | Priestess Josetta | m0 (-9460.8, 33.1, 63.9) ≈ Elwynn Forest 43.3,65.7 | →5.1 | +90xp  |
| 38 | 接 | Garments of the Light (5624) [L4] | Priestess Josetta | m0 (-9460.8, 33.1, 63.9) ≈ Elwynn Forest 43.3,65.7 | 5.1 | 仅 Priest |
| 39 | 做 | Garments of the Light (5624) | kill Guard Roberts ×1 | m0 (-9514.6, -135.7, 60.4) ≈ Elwynn Forest 48.1,68.0 r=25 | 5.1 | |
| 40 | 交 | Garments of the Light (5624) | Priestess Josetta | m0 (-9460.8, 33.1, 63.9) ≈ Elwynn Forest 43.3,65.7 | →5.3 | +270xp  |
| 41 | **刷怪** | — | Murloc (L6-7) | m0 (-9483.1, -345.9, 59.7) ≈ Elwynn Forest 54.2,66.7 r=106 | 5.3 | 刷到 6 级再继续（任务不够时的补充） |

### 任务详情

#### [783] A Threat Within（等级 1，最低 1）
- 给予：Deputy Willem m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9
- 交付：Marshal McBride m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6
- 任务链：前置 无，后续 7 (Kobold Camp Cleanup)
- 目标原文：*Speak with Marshal McBride.*
  - talk **Marshal McBride** ×1 @ m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6 r=5
- 满经验 40 xp

#### [7] Kobold Camp Cleanup（等级 2，最低 1）
- 给予：Marshal McBride m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6
- 交付：Marshal McBride m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6
- 任务链：前置 783 (A Threat Within)，后续 无
- 目标原文：*Kill 10 Kobold Vermin, then return to Marshal McBride.*
  - kill **Kobold Vermin** ×10 @ m0 (-8779.0, -173.8, 81.7) ≈ Elwynn Forest 49.2,36.3 r=70
- 奖励金钱：25c；满经验 170 xp

#### [5261] Eagan Peltskinner（等级 2，最低 1）
- 给予：Deputy Willem m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9
- 交付：Eagan Peltskinner m0 (-8869.2, -163.2, 81.0) ≈ Elwynn Forest 48.9,40.2
- 任务链：前置 783 (A Threat Within)，后续 33 (Wolves Across the Border)
- 目标原文：*Speak with Eagan Peltskinner.*
  - talk **Eagan Peltskinner** ×1 @ m0 (-8869.2, -163.2, 81.0) ≈ Elwynn Forest 48.9,40.2 r=5
- 满经验 85 xp

#### [33] Wolves Across the Border（等级 2，最低 1）
- 给予：Eagan Peltskinner m0 (-8869.2, -163.2, 81.0) ≈ Elwynn Forest 48.9,40.2
- 交付：Eagan Peltskinner m0 (-8869.2, -163.2, 81.0) ≈ Elwynn Forest 48.9,40.2
- 任务链：前置 5261 (Eagan Peltskinner)，后续 无
- 目标原文：*Bring 8 pieces of Tough Wolf Meat to Eagan Peltskinner outside Northshire Abbey.*
  - collect **Tough Wolf Meat** ×8 @ m0 (-8868.2, -120.3, 81.2) ≈ Elwynn Forest 47.7,40.1 r=140；来源：Young Wolf(80%), Timber Wolf(80%), Ragged Timber Wolf(80%), Ragged Young Wolf(80%)
- 奖励选择：Paladin → Wolfskin Bracers；Rogue → Wolfskin Bracers；Priest → Soft Fur-lined Shoes
- 满经验 170 xp

#### [18] Brotherhood of Thieves（等级 4，最低 2）
- 给予：Deputy Willem m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9
- 交付：Deputy Willem m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9
- 任务链：前置 783 (A Threat Within)，后续 无
- 目标原文：*Bring 12 Red Burlap Bandanas to Deputy Willem outside the Northshire Abbey.*
  - collect **Red Burlap Bandana** ×12 @ m0 (-9034.0, -347.5, 73.9) ≈ Elwynn Forest 54.2,47.3 r=117；来源：Defias Thug(80%)
- 奖励选择：Paladin → Militia Warhammer；Rogue → Militia Dagger；Priest → Militia Quarterstaff
- 满经验 360 xp

#### [3903] Milly Osworth（等级 4，最低 2）
- 给予：Deputy Willem m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9
- 交付：Milly Osworth m0 (-8850.3, -224.0, 81.8) ≈ Elwynn Forest 50.7,39.3
- 任务链：前置 33 (Wolves Across the Border)，后续 3904 (Milly's Harvest)
- 目标原文：*Speak with Milly Osworth.*
  - talk **Milly Osworth** ×1 @ m0 (-8850.3, -224.0, 81.8) ≈ Elwynn Forest 50.7,39.3 r=5
- 满经验 35 xp

#### [3904] Milly's Harvest（等级 4，最低 2）
- 给予：Milly Osworth m0 (-8850.3, -224.0, 81.8) ≈ Elwynn Forest 50.7,39.3
- 交付：Milly Osworth m0 (-8850.3, -224.0, 81.8) ≈ Elwynn Forest 50.7,39.3
- 任务链：前置 3903 (Milly Osworth)，后续 3905 (Grape Manifest)
- 目标原文：*Bring 8 crates of Milly's Harvest to Milly Osworth at Northshire Abbey.*
  - collect **Milly's Harvest** ×8 @ m0 (-9070.6, -337.4, 73.5) ≈ Elwynn Forest 54.0,48.9 r=38；来源：Milly's Harvest(100%)
- 满经验 180 xp

#### [15] Investigate Echo Ridge（等级 3，最低 1）
- 给予：Marshal McBride m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6
- 交付：Marshal McBride m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6
- 任务链：前置 7 (Kobold Camp Cleanup)，后续 21 (Skirmish at Echo Ridge)
- 目标原文：*Kill 10 Kobold Workers, then report back to Marshal McBride.*
  - kill **Kobold Worker** ×10 @ m0 (-8739.8, -161.5, 85.6) ≈ Elwynn Forest 48.9,34.6 r=101
- 奖励金钱：40c；满经验 250 xp

#### [3101] Consecrated Letter（等级 1，最低 1）
- 给予：Marshal McBride m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6
- 交付：Brother Sammuel m0 (-8914.6, -215.0, 82.3) ≈ Elwynn Forest 50.4,42.1
- 任务链：前置 7 (Kobold Camp Cleanup)，后续 无
- 目标原文：*Read the Consecrated Letter and speak to Brother Sammuel in Northshire Abbey.*
  - deliver **Consecrated Letter** ×1 @ — r=None
- 满经验 40 xp

#### [3103] Hallowed Letter（等级 1，最低 1）
- 给予：Marshal McBride m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6
- 交付：Priestess Anetta m0 (-8853.6, -193.3, 82.1) ≈ Elwynn Forest 49.8,39.5
- 任务链：前置 7 (Kobold Camp Cleanup)，后续 无
- 目标原文：*Read the Hallowed Letter and speak to Priestess Anetta in Northshire Abbey.*
  - deliver **Hallowed Letter** ×1 @ — r=None
- 满经验 40 xp

#### [21] Skirmish at Echo Ridge（等级 5，最低 1）
- 给予：Marshal McBride m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6
- 交付：Marshal McBride m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6
- 任务链：前置 15 (Investigate Echo Ridge)，后续 无
- 目标原文：*Kill 12 Kobold Laborers, then return to Marshal McBride at Northshire Abbey.*
  - kill **Kobold Laborer** ×12 @ m0 (-8595.6, -160.7, 86.8) ≈ Elwynn Forest 48.9,28.3 r=65
- 奖励选择：Paladin → Outfitter Boots；Rogue → Outfitter Belt；Priest → Outfitter Gloves
- 满经验 450 xp

#### [6] Bounty on Garrick Padfoot（等级 5，最低 2）
- 给予：Deputy Willem m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9
- 交付：Deputy Willem m0 (-8933.5, -136.5, 83.4) ≈ Elwynn Forest 48.2,42.9
- 任务链：前置 18 (Brotherhood of Thieves)，后续 无
- 目标原文：*Kill Garrick Padfoot and bring his head to Deputy Willem at Northshire Abbey.*
  - collect **Garrick's Head** ×1 @ m0 (-9056.5, -460.9, 72.8) ≈ Elwynn Forest 57.5,48.3 r=25；来源：Garrick Padfoot(100%)
- 奖励选择：Paladin → Layered Tunic；Rogue → Layered Tunic；Priest → Tapered Pants
- 满经验 340 xp

#### [3905] Grape Manifest（等级 4，最低 2）
- 给予：Milly Osworth m0 (-8850.3, -224.0, 81.8) ≈ Elwynn Forest 50.7,39.3
- 交付：Brother Neals m0 (-8902.1, -181.6, 113.2) ≈ Elwynn Forest 49.5,41.6
- 任务链：前置 3904 (Milly's Harvest)，后续 无
- 目标原文：*Bring the Grape Manifest to Brother Neals in Northshire Abbey.*
  - deliver **Grape Manifest** ×1 @ — r=None
- 奖励选择：Paladin → Latched Belt；Rogue → Wine-stained Cloak；Priest → Wine-stained Cloak
- 满经验 360 xp

#### [54] Report to Goldshire（等级 5，最低 1）
- 给予：Marshal McBride m0 (-8902.6, -162.6, 82.0) ≈ Elwynn Forest 48.9,41.6
- 交付：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 任务链：前置 21 (Skirmish at Echo Ridge)，后续 无
- 目标原文：*Take Marshal McBride's Documents to Marshal Dughan in Goldshire.*
  - deliver **Marshal McBride's Documents** ×1 @ — r=None
- 满经验 230 xp

#### [5623] In Favor of the Light（等级 4，最低 5）
- 给予：Priestess Anetta m0 (-8853.6, -193.3, 82.1) ≈ Elwynn Forest 49.8,39.5
- 交付：Priestess Josetta m0 (-9460.8, 33.1, 63.9) ≈ Elwynn Forest 43.3,65.7
- 任务链：前置 无，后续 5624 (Garments of the Light)
- 目标原文：*Speak to Priestess Josetta in Elwynn Forest.*
  - talk **Priestess Josetta** ×1 @ m0 (-9460.8, 33.1, 63.9) ≈ Elwynn Forest 43.3,65.7 r=5
- 满经验 90 xp

#### [5624] Garments of the Light（等级 4，最低 5）
- 给予：Priestess Josetta m0 (-9460.8, 33.1, 63.9) ≈ Elwynn Forest 43.3,65.7
- 交付：Priestess Josetta m0 (-9460.8, 33.1, 63.9) ≈ Elwynn Forest 43.3,65.7
- 任务链：前置 5623 (In Favor of the Light)，后续 无
- 目标原文：*Find Guard Roberts and heal his wounds using Lesser Heal (Rank 2). Afterwards, grant him Power Word: Fortitude and then return to Priestess Josetta in Goldshire.*
  - kill **Guard Roberts** ×1 @ m0 (-9514.6, -135.7, 60.4) ≈ Elwynn Forest 48.1,68.0 r=25
- 满经验 270 xp

## A2 — Elwynn Forest（任务等级窗口 1-12，目标等级 11）
**枢纽**：Marshal Dughan。模拟结束时预计等级 ≈ 11.6，完成任务累计 55 个。

**区域说明 / 危险区域**：Goldshire（闪金镇）是枢纽：Lion's Pride Inn 的 Innkeeper Farley 绑炉石，镇上有全部职业训练师。危险：**Hogger**（11级精英豺狼人，西南 Forest's Edge 一带游走）——Party A 三人10-11级再做 Wanted: "Hogger"；Fargodeep / Jasperlode 矿洞里狗头人刷新快；Mother Fang（10级稀有蜘蛛，Jasperlode 矿）；东边 Brackwell Pumpkin Patch 的 Defias 和 Princess（9级猪 + 两只小猪）。Stormwind（暴风城）的 Dungar Longdrink（-8835.8, 490.1）是飞行点，第一次进城一定点亮。

**Goldshire 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Brother Wilhelm | Paladin Trainer class_trainer | m0 (-9468.1, 109.0, 57.7) |
| Keryn Sylvius | Rogue Trainer class_trainer | m0 (-9465.8, 12.6, 63.9) |
| Priestess Josetta | Priest Trainer class_trainer | m0 (-9460.8, 33.1, 63.9) |
| Innkeeper Farley | Innkeeper innkeeper,vendor | m0 (-9462.7, 16.2, 57.0) |
| Andrew Krighton | Armorer & Shieldcrafter repair,vendor | m0 (-9464.1, 87.9, 58.3) |
| Corina Steele | Weaponsmith repair,vendor | m0 (-9464.9, 94.0, 58.5) |
| Kurran Steele | Cloth & Leather Armor Merchant repair,vendor | m0 (-9457.6, 99.7, 58.4) |
| Barkeep Dobbins | Bartender vendor | m0 (-9460.0, 8.4, 57.1) |
| Brog Hamfist | General Supplies vendor | m0 (-9465.3, 9.6, 57.1) |
| Tharynn Bouden | Trade Supplies vendor | m0 (-9494.1, 83.9, 56.7) |
| Toddrick | Butcher vendor | m0 (-9466.4, 0.1, 57.0) |

**Stormwind City 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| John Burnside | Banker banker | m0 (-8939.3, 620.5, 99.6) |
| Newton Burnside | Banker banker | m0 (-8935.3, 613.1, 99.6) |
| Olivia Burnside | Banker banker | m0 (-8931.2, 605.8, 99.6) |
| Arthur the Faithful | Paladin Trainer class_trainer | m0 (-8573.1, 861.1, 106.6) |
| Brother Benjamin | Priest Trainer class_trainer | m0 (-8547.7, 814.7, 106.5) |
| Brother Joshua | Priest Trainer class_trainer | m0 (-8519.6, 862.8, 109.9) |
| Brother Wilhelm | Paladin Trainer class_trainer | m0 (-9468.1, 109.0, 57.7) |
| High Priestess Laurena | Priest Trainer class_trainer | m0 (-8512.4, 862.4, 109.9) |
| Katherine the Pure | Paladin Trainer class_trainer | m0 (-8564.4, 880.6, 106.6) |
| Keryn Sylvius | Rogue Trainer class_trainer | m0 (-9465.8, 12.6, 63.9) |
| Lord Grayson Shadowbreaker | Paladin Trainer class_trainer | m0 (-8577.5, 881.5, 106.6) |
| Lord Tony Romano | Rogue Trainer class_trainer | m0 (-8790.2, 328.0, 103.2) |
| Nara Meideros | Priest Trainer class_trainer | m0 (-8727.7, 1103.0, 92.6) |
| Osborne the Night Man | Rogue Trainer class_trainer | m0 (-8752.3, 377.6, 101.1) |
| Priestess Josetta | Priest Trainer class_trainer | m0 (-9460.8, 33.1, 63.9) |
| Dungar Longdrink | Gryphon Master flight_master | m0 (-8835.8, 490.1, 109.7) |
| Innkeeper Allison | Innkeeper innkeeper,vendor | m0 (-8867.8, 673.7, 98.0) |
| Innkeeper Farley | Innkeeper innkeeper,vendor | m0 (-9462.7, 16.2, 57.0) |
| Agustus Moulaine | Mail Armor Merchant repair,vendor | m0 (-8662.6, 793.2, 101.9) |
| Aldric Moore | Mail Armor Merchant repair,vendor | m0 (-8774.0, 647.3, 97.3) |
| Allan Hafgan | Staves Merchant repair,vendor | m0 (-8863.5, 801.8, 97.5) |
| Andrew Krighton | Armorer & Shieldcrafter repair,vendor | m0 (-9464.1, 87.9, 58.3) |
| Ardwyn Cailen | Wand Merchant repair,vendor | m0 (-8862.5, 804.5, 97.5) |
| Bryan Cross | Shield Merchant repair,vendor | m0 (-8663.5, 520.8, 101.5) |
| Carla Granger | Cloth Armor Merchant repair,vendor | m0 (-8781.1, 645.3, 97.3) |
| Corina Steele | Weaponsmith repair,vendor | m0 (-9464.9, 94.0, 58.5) |
| Dermot Johns | Cloth & Leather Armor Merchant repair,vendor | m0 (-8897.7, -115.3, 82.0) |
| Duncan Cullen | Light Armor Merchant repair,vendor | m0 (-8946.1, 798.8, 91.0) |
| Evan Larson | Hatter repair,vendor | m0 (-8965.2, 808.0, 109.6) |
| Frederick Stover | Bow & Arrow Merchant repair,vendor | m0 (-8795.5, 709.1, 102.4) |
| Gerik Koen | Two Handed Weapon Merchant repair,vendor | m0 (-8661.3, 454.4, 104.4) |
| Godric Rothgar | Armorer & Shieldcrafter repair,vendor | m0 (-8898.2, -119.8, 82.0) |
| Gregory Ardus | Staff & Mace Merchant repair,vendor | m0 (-8634.2, 886.7, 103.3) |
| Gunther Weller | Weapons Merchant repair,vendor | m0 (-8790.4, 607.3, 97.0) |
| Heinrich Stone | Blade Merchant repair,vendor | m0 (-8660.3, 381.2, 104.5) |
| Janos Hammerknuckle | Weaponsmith repair,vendor | m0 (-8909.5, -104.2, 82.0) |
| Kaita Deepforge | Blacksmithing Supplies repair,vendor | m0 (-8433, 623.7, 95.4) |
| Kathrum Axehand | Axe Merchant repair,vendor | m0 (-8387.6, 692.5, 95.4) |
| Kurran Steele | Cloth & Leather Armor Merchant repair,vendor | m0 (-9457.6, 99.7, 58.4) |
| Lara Moore | Leather Armor Merchant repair,vendor | m0 (-8777.4, 646.2, 97.3) |

### 步骤（按顺序执行）

| # | 动作 | 任务 (id) | NPC / 目标 | 世界坐标 | 估计等级 | 备注 |
|---|---|---|---|---|---|---|
| 1 | **前往** | — | Elwynn Forest（Marshal Dughan） | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | 6.0 | Walk south out of Northshire along the road to Goldshire (Lion's Pride Inn); set hearthstone at Innkeeper Farley. |
| 2 | 接 | The Fargodeep Mine (62) [L7] | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | 6.0 | scripted_event (explore/escort/script) |
| 3 | 接 | Gold Dust Exchange (47) [L7] | Remy "Two Times" | m0 (-9496.3, 72.8, 56.6) ≈ Elwynn Forest 42.1,67.3 | 6.0 |  |
| 4 | 接 | Kobold Candles (60) [L7] | William Pestle | m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7 | 6.0 |  |
| 5 | 接 | Rest and Relaxation (2158) [L5] | Falkhaan Isenstrider | m0 (-9044.6, -46.0, 88.4) ≈ Elwynn Forest 45.6,47.7 | 6.0 |  |
| 6 | 交 | Rest and Relaxation (2158) | Innkeeper Farley | m0 (-9462.7, 16.2, 57.0) ≈ Elwynn Forest 43.8,65.8 | →6.1 | +100xp Paladin→Small Pumpkin; Rogue→Small Pumpkin; Priest→Small Pumpkin |
| 7 | 接 | Lost Necklace (85) [L6] | "Auntie" Bernice Stonefield | m0 (-9889.7, 338.5, 36.6) ≈ Elwynn Forest 34.5,84.3 | 6.1 |  |
| 8 | 接 | Princess Must Die! (88) [L9] | Ma Stonefield | m0 (-9895, 332.4, 36.6) ≈ Elwynn Forest 34.7,84.5 | 6.1 |  |
| 9 | 做 | Gold Dust Exchange (47) | collect Gold Dust ×10 | m0 (-9811.4, 156.1, 26.2) ≈ Elwynn Forest 39.7,80.9 r=85 | 6.1 | |
| 10 | 做 | Kobold Candles (60) | collect Large Candle ×8 | m0 (-9811.4, 156.1, 26.2) ≈ Elwynn Forest 39.7,80.9 r=85 | 6.1 | |
| 11 | 做 | The Fargodeep Mine (62) | explore areatrigger 88 ×1 | m0 (-9843.5, 127.5, 5.4) ≈ Elwynn Forest 40.6,82.3 r=10 | 6.1 | |
| 12 | 交 | Lost Necklace (85) | Billy Maclure | m0 (-9923.7, 38.4, 32.6) ≈ Elwynn Forest 43.1,85.7 | →6.1 | +140xp  |
| 13 | 接 | Pie for Billy (86) [L6] | Billy Maclure | m0 (-9923.7, 38.4, 32.6) ≈ Elwynn Forest 43.1,85.7 | 6.1 |  |
| 14 | 接 | Young Lovers (106) [L6] | Maybell Maclure | m0 (-10014, 37.6, 35.3) ≈ Elwynn Forest 43.2,89.6 | 6.1 |  |
| 15 | 交 | Young Lovers (106) | Tommy Joe Stonefield | m0 (-9930.0, 499.7, 32.5) ≈ Elwynn Forest 29.8,86.0 | →6.2 | +140xp  |
| 16 | 接 | Speak with Gramma (111) [L6] | Tommy Joe Stonefield | m0 (-9930.0, 499.7, 32.5) ≈ Elwynn Forest 29.8,86.0 | 6.2 |  |
| 17 | 交 | Speak with Gramma (111) | Gramma Stonefield | m0 (-9880.6, 322.6, 37.8) ≈ Elwynn Forest 34.9,83.9 | →6.3 | +140xp  |
| 18 | 接 | Note to William (107) [L6] | Gramma Stonefield | m0 (-9880.6, 322.6, 37.8) ≈ Elwynn Forest 34.9,83.9 | 6.3 |  |
| 19 | 接 | Riverpaw Gnoll Bounty (11) [L10] | Deputy Rainer | m0 (-9662.8, 694.3, 36.9) ≈ Elwynn Forest 24.2,74.5 | 6.3 |  |
| 20 | 做 | Riverpaw Gnoll Bounty (11) | collect Painted Gnoll Armband ×8 | m0 (-10011.7, 614.1, 40.0) ≈ Elwynn Forest 26.5,89.5 r=122 | 6.3 | |
| 21 | 交 | Riverpaw Gnoll Bounty (11) | Deputy Rainer | m0 (-9662.8, 694.3, 36.9) ≈ Elwynn Forest 24.2,74.5 | →6.7 | +850xp Paladin→Militia Buckler; Rogue→Urchin's Pants; Priest→Urchin's Pants |
| 22 | 交 | Gold Dust Exchange (47) | Remy "Two Times" | m0 (-9496.3, 72.8, 56.6) ≈ Elwynn Forest 42.1,67.3 | →7.0 | +625xp  |
| 23 | 接 | A Fishy Peril (40) [L10] | Remy "Two Times" | m0 (-9496.3, 72.8, 56.6) ≈ Elwynn Forest 42.1,67.3 | 7.0 |  |
| 24 | 交 | The Fargodeep Mine (62) | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | →7.2 | +480xp  |
| 25 | 接 | The Jasperlode Mine (76) [L10] | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | 7.2 | scripted_event (explore/escort/script) |
| 26 | 交 | A Fishy Peril (40) | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | →7.2 | +85xp  |
| 27 | 接 | Further Concerns (35) [L10] | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | 7.2 |  |
| 28 | 交 | Kobold Candles (60) | William Pestle | m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7 | →7.4 | +480xp  |
| 29 | 接 | Shipment to Stormwind (61) [L7] | William Pestle | m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7 | 7.4 |  |
| 30 | 交 | Note to William (107) | William Pestle | m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7 | →7.5 | +140xp  |
| 31 | 接 | Collecting Kelp (112) [L7] | William Pestle | m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7 | 7.5 |  |
| 32 | 做 | Collecting Kelp (112) | collect Crystal Kelp Frond ×4 | m0 (-9478.1, -341.1, 58.6) ≈ Elwynn Forest 54.1,66.5 r=122 | 7.5 | |
| 33 | 交 | Collecting Kelp (112) | William Pestle | m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7 | →7.6 | +320xp  |
| 34 | 接 | The Escape (114) [L7] | William Pestle | m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7 | 7.6 |  |
| 35 | 交 | The Escape (114) | Maybell Maclure | m0 (-10014, 37.6, 35.3) ≈ Elwynn Forest 43.2,89.6 | →7.9 | +800xp  |
| 36 | 接 | Wanted:  "Hogger" (176) [L11] | Wanted Poster | m0 (-9668.2, 683.4, 36.3) ≈ Elwynn Forest 24.5,74.7 | 7.9 | group/elite (suggested 0 players) |
| 37 | 做 | Wanted:  "Hogger" (176) | collect Huge Gnoll Claw ×1 | m0 (-10032.5, 618.4, 39.1) ≈ Elwynn Forest 26.4,90.4 r=88 | 7.9 | |
| 38 | 交 | Wanted:  "Hogger" (176) | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | →8.2 | +875xp Paladin→Stormwind Guard Leggings; Rogue→Footman Tunic; Priest→Balanced Fighting Stick |
| 39 | 接 | Wine Shop Advert (332) [L2] | Renato Gallina | m0 (-8848.3, 615.0, 95.3) ≈ Stormwind City 57.0,63.5 | 8.2 |  |
| 40 | 交 | Shipment to Stormwind (61) | Morgan Pestle | m0 (-8857.7, 625.5, 96.2) ≈ Elwynn Forest 26.2,39.7 | →8.5 | +800xp Paladin→Elixir of Lion's Strength; Rogue→Elixir of Lion's Strength; Priest→Elixir of Lion's Strength |
| 41 | 交 | Wine Shop Advert (332) | Suzetta Gallina | m0 (-8884.9, 675.5, 100.3) ≈ Stormwind City 52.5,67.6 | →8.5 | +104xp  |
| 42 | 接 | Harlan Needs a Resupply (333) [L2] | Harlan Bagley | m0 (-8782.9, 640.2, 97.4) ≈ Stormwind City 55.1,56.2 | 8.5 |  |
| 43 | 接 | Package for Thurman (334) [L2] | Rema Schneider | m0 (-8777.6, 713.5, 99.6) ≈ Stormwind City 49.7,55.6 | 8.5 |  |
| 44 | 交 | Harlan Needs a Resupply (333) | Rema Schneider | m0 (-8777.6, 713.5, 99.6) ≈ Stormwind City 49.7,55.6 | →8.6 | +68xp  |
| 45 | 交 | Package for Thurman (334) | Thurman Schneider | m0 (-8961.8, 809.2, 109.6) ≈ Stormwind City 42.5,76.2 | →8.6 | +104xp  |
| 46 | 接 | Bounty on Murlocs (46) [L10] | Guard Thomas | m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2 | 8.6 |  |
| 47 | 接 | Protect the Frontier (52) [L10] | Guard Thomas | m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2 | 8.6 |  |
| 48 | 交 | Further Concerns (35) | Guard Thomas | m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2 | →8.7 | +420xp  |
| 49 | 接 | Find the Lost Guards (37) [L10] | Guard Thomas | m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2 | 8.7 |  |
| 50 | 接 | Red Linen Goods (83) [L9] | Sara Timberlain | m0 (-9531.8, -1222.4, 47.8) ≈ Elwynn Forest 79.5,68.8 | 8.7 |  |
| 51 | 接 | A Bundle of Trouble (5545) [L9] | Supervisor Raelen | m0 (-9469.8, -1289.2, 41.2) ≈ Elwynn Forest 81.4,66.1 | 8.7 |  |
| 52 | 做 | A Bundle of Trouble (5545) | collect Bundle of Wood ×8 | m0 (-9341.4, -1245.4, 66.4) ≈ Elwynn Forest 80.1,60.6 r=125 | 8.7 | |
| 53 | 交 | A Bundle of Trouble (5545) | Supervisor Raelen | m0 (-9469.8, -1289.2, 41.2) ≈ Elwynn Forest 81.4,66.1 | →9.0 | +775xp  |
| 54 | 交 | Find the Lost Guards (37) | A half-eaten body | m0 (-9336.2, -986.4, 67.2) ≈ Elwynn Forest 72.7,60.3 | →9.1 | +210xp  |
| 55 | 接 | Discover Rolf's Fate (45) [L10] | A half-eaten body | m0 (-9336.2, -986.4, 67.2) ≈ Elwynn Forest 72.7,60.3 | 9.1 |  |
| 56 | 做 | Red Linen Goods (83) | collect Red Linen Bandana ×6 | m0 (-9131.4, -1036.3, 71.4) ≈ Elwynn Forest 74.1,51.5 r=107 | 9.1 | |
| 57 | 交 | Discover Rolf's Fate (45) | Rolf's corpse | m0 (-9224.2, -1234.3, 73.4) ≈ Elwynn Forest 79.8,55.5 | →9.2 | +420xp  |
| 58 | 接 | Report to Thomas (71) [L10] | Rolf's corpse | m0 (-9224.2, -1234.3, 73.4) ≈ Elwynn Forest 79.8,55.5 | 9.2 |  |
| 59 | 做 | Bounty on Murlocs (46) | collect Torn Murloc Fin ×8 | m0 (-9049.0, -1207.1, 65.8) ≈ Elwynn Forest 79.0,47.9 r=143 | 9.2 | |
| 60 | 交 | Red Linen Goods (83) | Sara Timberlain | m0 (-9531.8, -1222.4, 47.8) ≈ Elwynn Forest 79.5,68.8 | →9.4 | +775xp  |
| 61 | 交 | Bounty on Murlocs (46) | Guard Thomas | m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2 | →9.6 | +850xp Paladin→Solid Metal Club; Rogue→Long Bayonet; Priest→Long Bayonet |
| 62 | 交 | Report to Thomas (71) | Guard Thomas | m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2 | →9.7 | +210xp  |
| 63 | 接 | Deliver Thomas' Report (39) [L10] | Guard Thomas | m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2 | 9.7 |  |
| 64 | 做 | Protect the Frontier (52) | kill Young Forest Bear ×5 | m0 (-9778.1, -1166.6, 37.8) ≈ Elwynn Forest 77.8,79.4 r=125 | 9.7 | |
| 65 | 做 | Protect the Frontier (52) | kill Prowler ×8 | m0 (-9778.6, -1228.4, 39.3) ≈ Elwynn Forest 79.6,79.5 r=138 | 9.7 | |
| 66 | 交 | Protect the Frontier (52) | Guard Thomas | m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2 | →9.9 | +625xp  |
| 67 | 做 | Princess Must Die! (88) | collect Brass Collar ×1 | m0 (-9773.9, -882.5, 39.6) ≈ Elwynn Forest 69.7,79.3 r=25 | 9.9 | |
| 68 | 做 | Pie for Billy (86) | collect Chunk of Boar Meat ×4 | m0 (-9729.1, -510.7, 53.4) ≈ Elwynn Forest 59.0,77.3 r=159 | 9.9 | |
| 69 | 交 | Deliver Thomas' Report (39) | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | →10.1 | +1050xp  |
| 70 | 接 | Cloth and Leather Armor (59) [L10] | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | 10.1 |  |
| 71 | 接 | Desperate Prayer (5637) [L10] | Priestess Josetta | m0 (-9460.8, 33.1, 63.9) ≈ Elwynn Forest 43.3,65.7 | 10.1 | 仅 Priest |
| 72 | 接 | Seek out SI: 7 (2205) [L10] | Keryn Sylvius | m0 (-9465.8, 12.6, 63.9) ≈ Elwynn Forest 43.9,65.9 | 10.1 | 仅 Rogue |
| 73 | 交 | Pie for Billy (86) | "Auntie" Bernice Stonefield | m0 (-9889.7, 338.5, 36.6) ≈ Elwynn Forest 34.5,84.3 | →10.2 | +410xp  |
| 74 | 接 | Back to Billy (84) [L6] | "Auntie" Bernice Stonefield | m0 (-9889.7, 338.5, 36.6) ≈ Elwynn Forest 34.5,84.3 | 10.2 |  |
| 75 | 交 | Princess Must Die! (88) | Ma Stonefield | m0 (-9895, 332.4, 36.6) ≈ Elwynn Forest 34.7,84.5 | →10.4 | +775xp Paladin→Brass-studded Bracers; Rogue→Weather-worn Boots; Priest→Farmer's Boots |
| 76 | 交 | Back to Billy (84) | Billy Maclure | m0 (-9923.7, 38.4, 32.6) ≈ Elwynn Forest 43.1,85.7 | →10.5 | +140xp  |
| 77 | 接 | Goldtooth (87) [L8] | Billy Maclure | m0 (-9923.7, 38.4, 32.6) ≈ Elwynn Forest 43.1,85.7 | 10.5 |  |
| 78 | 做 | Goldtooth (87) | collect Bernice's Necklace ×1 | m0 (-9745.6, 87.6, 12.8) ≈ Elwynn Forest 41.7,78.0 r=25 | 10.5 | |
| 79 | 交 | Goldtooth (87) | "Auntie" Bernice Stonefield | m0 (-9889.7, 338.5, 36.6) ≈ Elwynn Forest 34.5,84.3 | →10.7 | +875xp  |
| 80 | 接 | Report to Gryan Stoutmantle (109) [L10] | Farmer Saldean | m0 (-10128.7, 1055.2, 36.4) ≈ Elwynn Forest 13.8,94.6 | 10.7 |  |
| 81 | 交 | Report to Gryan Stoutmantle (109) | Gryan Stoutmantle | m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5 | →10.8 | +625xp  |
| 82 | 接 | Snatch and Grab (2206) [L10] | Master Mathias Shaw | m0 (-8815.3, 362.3, 109.6) ≈ Stormwind City 75.8,59.8 | 10.8 | 仅 Rogue |
| 83 | 交 | Seek out SI: 7 (2205) | Master Mathias Shaw | m0 (-8815.3, 362.3, 109.6) ≈ Stormwind City 75.8,59.8 | →10.9 | +210xp  |
| 84 | 交 | Desperate Prayer (5637) | High Priestess Laurena | m0 (-8512.4, 862.4, 109.9) ≈ Stormwind City 38.6,26.1 | →10.9 | +210xp  |
| 85 | 做 | The Jasperlode Mine (76) | explore areatrigger 87 ×1 | m0 (-9077.3, -552.9, 60.3) ≈ Elwynn Forest 60.2,49.2 r=30 | 10.9 | |
| 86 | 交 | The Jasperlode Mine (76) | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | →11.1 | +850xp  |
| 87 | 接 | Westbrook Garrison Needs Help! (239) [L10] | Marshal Dughan | m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 | 11.1 |  |
| 88 | 接 | Elmore's Task (1097) [L15] | Smith Argus | m0 (-9456.6, 87.9, 58.4) ≈ Elwynn Forest 41.7,65.5 | 11.1 |  |
| 89 | 交 | Westbrook Garrison Needs Help! (239) | Deputy Rainer | m0 (-9662.8, 694.3, 36.9) ≈ Elwynn Forest 24.2,74.5 | →11.1 | +210xp  |
| 90 | 接 | Humble Beginnings (399) [L15] | Baros Alexston | m0 (-8550.2, 719.7, 101.8) ≈ Stormwind City 49.2,30.3 | 11.1 |  |
| 91 | 接 | Stormpike's Delivery (353) [L15] | Grimand Elmore | m0 (-8387.1, 685.2, 95.4) ≈ Stormwind City 51.8,12.1 | 11.1 |  |
| 92 | 交 | Elmore's Task (1097) | Grimand Elmore | m0 (-8387.1, 685.2, 95.4) ≈ Stormwind City 51.8,12.1 | →11.2 | +110xp  |
| 93 | 做 | Snatch and Grab (2206) | collect Defias Shipping Schedule ×1 | m0 (-9952.4, -132.7, 25.5) ≈ Duskwood 35.8,13.1 r=25 | 11.2 | |
| 94 | 交 | Cloth and Leather Armor (59) | Sara Timberlain | m0 (-9531.8, -1222.4, 47.8) ≈ Elwynn Forest 79.5,68.8 | →11.2 | +210xp Paladin→Patched Pants; Rogue→Patched Pants; Priest→Well-stitched Robe |
| 95 | 交 | Snatch and Grab (2206) | Master Mathias Shaw | m0 (-8815.3, 362.3, 109.6) ≈ Stormwind City 75.8,59.8 | →11.4 | +850xp  |
| 96 | 做 | Humble Beginnings (399) | collect A Simple Compass ×1 | m0 (-10672.2, 1748.3, 40.6) ≈ Westfall 36.2,54.5 r=25 | 11.4 | |
| 97 | 交 | Humble Beginnings (399) | Baros Alexston | m0 (-8550.2, 719.7, 101.8) ≈ Stormwind City 49.2,30.3 | →11.6 | +1050xp  |

### 任务详情

#### [62] The Fargodeep Mine（等级 7，最低 4）
- 给予：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 交付：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 任务链：前置 无，后续 76 (The Jasperlode Mine)
- 目标原文：*Explore the Fargodeep Mine, then return to Marshal Dughan in Goldshire.*
  - explore **areatrigger 88** ×1 @ m0 (-9843.5, 127.5, 5.4) ≈ Elwynn Forest 40.6,82.3 r=10
- 奖励金钱：125c；满经验 480 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [47] Gold Dust Exchange（等级 7，最低 4）
- 给予：Remy "Two Times" m0 (-9496.3, 72.8, 56.6) ≈ Elwynn Forest 42.1,67.3
- 交付：Remy "Two Times" m0 (-9496.3, 72.8, 56.6) ≈ Elwynn Forest 42.1,67.3
- 目标原文：*Bring 10 Gold Dust to Remy "Two Times" in Goldshire.  Gold Dust is gathered from Kobolds in Elwynn Forest.*
  - collect **Gold Dust** ×10 @ m0 (-9811.4, 156.1, 26.2) ≈ Elwynn Forest 39.7,80.9 r=85；来源：Kobold Miner(50%), Kobold Tunneler(50%), Goldtooth(50%), Kobold Geomancer(50%)
- 奖励金钱：175c；满经验 625 xp

#### [60] Kobold Candles（等级 7，最低 3）
- 给予：William Pestle m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7
- 交付：William Pestle m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7
- 任务链：前置 无，后续 61 (Shipment to Stormwind)
- 目标原文：*Bring 8 Large Candles to William Pestle in Goldshire.*
  - collect **Large Candle** ×8 @ m0 (-9811.4, 156.1, 26.2) ≈ Elwynn Forest 39.7,80.9 r=85；来源：Kobold Miner(66%), Goldtooth(66%), Kobold Tunneler(66%), Kobold Geomancer(66%)
- 奖励金钱：125c；满经验 480 xp

#### [2158] Rest and Relaxation（等级 5，最低 1）
- 给予：Falkhaan Isenstrider m0 (-9044.6, -46.0, 88.4) ≈ Elwynn Forest 45.6,47.7
- 交付：Innkeeper Farley m0 (-9462.7, 16.2, 57.0) ≈ Elwynn Forest 43.8,65.8
- 目标原文：*Speak with Innkeeper Farley at the Lion's Pride Inn.*
  - talk **Innkeeper Farley** ×1 @ m0 (-9462.7, 16.2, 57.0) ≈ Elwynn Forest 43.8,65.8 r=5
- 奖励选择：Paladin → Small Pumpkin；Rogue → Small Pumpkin；Priest → Small Pumpkin
- 满经验 100 xp

#### [85] Lost Necklace（等级 6，最低 5）
- 给予："Auntie" Bernice Stonefield m0 (-9889.7, 338.5, 36.6) ≈ Elwynn Forest 34.5,84.3
- 交付：Billy Maclure m0 (-9923.7, 38.4, 32.6) ≈ Elwynn Forest 43.1,85.7
- 任务链：前置 无，后续 86 (Pie for Billy)
- 目标原文：*Speak with Billy Maclure.*
  - talk **Billy Maclure** ×1 @ m0 (-9923.7, 38.4, 32.6) ≈ Elwynn Forest 43.1,85.7 r=5
- 满经验 140 xp

#### [88] Princess Must Die!（等级 9，最低 6）
- 给予：Ma Stonefield m0 (-9895, 332.4, 36.6) ≈ Elwynn Forest 34.7,84.5
- 交付：Ma Stonefield m0 (-9895, 332.4, 36.6) ≈ Elwynn Forest 34.7,84.5
- 目标原文：*Kill Princess, grab her collar, then bring it back to Ma Stonefield at the Stonefield Farm.*
  - collect **Brass Collar** ×1 @ m0 (-9773.9, -882.5, 39.6) ≈ Elwynn Forest 69.7,79.3 r=25；来源：Princess(100%)
- 奖励选择：Paladin → Brass-studded Bracers；Rogue → Weather-worn Boots；Priest → Farmer's Boots
- 满经验 775 xp

#### [86] Pie for Billy（等级 6，最低 5）
- 给予：Billy Maclure m0 (-9923.7, 38.4, 32.6) ≈ Elwynn Forest 43.1,85.7
- 交付："Auntie" Bernice Stonefield m0 (-9889.7, 338.5, 36.6) ≈ Elwynn Forest 34.5,84.3
- 任务链：前置 85 (Lost Necklace)，后续 84 (Back to Billy)
- 目标原文：*Bring 4 Chunks of Boar Meat to Auntie Bernice Stonefield at the Stonefield's Farm.*
  - collect **Chunk of Boar Meat** ×4 @ m0 (-9729.1, -510.7, 53.4) ≈ Elwynn Forest 59.0,77.3 r=159；来源：Longsnout(80%), Rockhide Boar(77.7%), Great Goretusk(77.2%), Goretusk(76.3%)
- 满经验 410 xp

#### [106] Young Lovers（等级 6，最低 5）
- 给予：Maybell Maclure m0 (-10014, 37.6, 35.3) ≈ Elwynn Forest 43.2,89.6
- 交付：Tommy Joe Stonefield m0 (-9930.0, 499.7, 32.5) ≈ Elwynn Forest 29.8,86.0
- 任务链：前置 无，后续 111 (Speak with Gramma)
- 目标原文：*Give Maybell's Love Letter to Tommy Joe Stonefield.*
  - deliver **Maybell's Love Letter** ×1 @ — r=None
- 满经验 140 xp

#### [111] Speak with Gramma（等级 6，最低 5）
- 给予：Tommy Joe Stonefield m0 (-9930.0, 499.7, 32.5) ≈ Elwynn Forest 29.8,86.0
- 交付：Gramma Stonefield m0 (-9880.6, 322.6, 37.8) ≈ Elwynn Forest 34.9,83.9
- 任务链：前置 106 (Young Lovers)，后续 107 (Note to William)
- 目标原文：*Speak with Gramma Stonefield.*
  - talk **Gramma Stonefield** ×1 @ m0 (-9880.6, 322.6, 37.8) ≈ Elwynn Forest 34.9,83.9 r=5
- 满经验 140 xp

#### [107] Note to William（等级 6，最低 5）
- 给予：Gramma Stonefield m0 (-9880.6, 322.6, 37.8) ≈ Elwynn Forest 34.9,83.9
- 交付：William Pestle m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7
- 任务链：前置 111 (Speak with Gramma)，后续 112 (Collecting Kelp)
- 目标原文：*Take Gramma Stonefield's Note to William Pestle.*
  - deliver **Gramma Stonefield's Note** ×1 @ — r=None
- 满经验 140 xp

#### [11] Riverpaw Gnoll Bounty（等级 10，最低 6）
- 给予：Deputy Rainer m0 (-9662.8, 694.3, 36.9) ≈ Elwynn Forest 24.2,74.5
- 交付：Deputy Rainer m0 (-9662.8, 694.3, 36.9) ≈ Elwynn Forest 24.2,74.5
- 目标原文：*Bring 8 Painted Gnoll Armbands to Deputy Rainer at the Barracks.*
  - collect **Painted Gnoll Armband** ×8 @ m0 (-10011.7, 614.1, 40.0) ≈ Elwynn Forest 26.5,89.5 r=122；来源：Riverpaw Outrunner(40%), Riverpaw Runt(40%)
- 奖励选择：Paladin → Militia Buckler；Rogue → Urchin's Pants；Priest → Urchin's Pants
- 满经验 850 xp

#### [40] A Fishy Peril（等级 10，最低 7）
- 给予：Remy "Two Times" m0 (-9496.3, 72.8, 56.6) ≈ Elwynn Forest 42.1,67.3
- 交付：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 任务链：前置 无，后续 35 (Further Concerns)
- 目标原文：*Remy "Two Times" wants you to speak with Marshal Dughan in Goldshire.*
  - talk **Marshal Dughan** ×1 @ m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 r=5
- 满经验 85 xp

#### [76] The Jasperlode Mine（等级 10，最低 4）
- 给予：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 交付：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 任务链：前置 62 (The Fargodeep Mine)，后续 无
- 目标原文：*Explore the Jasperlode Mine, then report back to Marshal Dughan in Goldshire.*
  - explore **areatrigger 87** ×1 @ m0 (-9077.3, -552.9, 60.3) ≈ Elwynn Forest 60.2,49.2 r=30
- 奖励金钱：350c；满经验 850 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [35] Further Concerns（等级 10，最低 7）
- 给予：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 交付：Guard Thomas m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2
- 任务链：前置 40 (A Fishy Peril)，后续 37 (Find the Lost Guards)
- 目标原文：*Marshal Dughan wants you to speak with Guard Thomas.*
  - talk **Guard Thomas** ×1 @ m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2 r=5
- 满经验 420 xp

#### [61] Shipment to Stormwind（等级 7，最低 3）
- 给予：William Pestle m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7
- 交付：Morgan Pestle m0 (-8857.7, 625.5, 96.2) ≈ Elwynn Forest 26.2,39.7
- 任务链：前置 60 (Kobold Candles)，后续 无
- 目标原文：*Bring William's Shipment to Morgan Pestle in the Stormwind Trade District.*
  - deliver **William's Shipment** ×1 @ — r=None
- 奖励选择：Paladin → Elixir of Lion's Strength；Rogue → Elixir of Lion's Strength；Priest → Elixir of Lion's Strength
- 奖励金钱：350c；满经验 800 xp

#### [112] Collecting Kelp（等级 7，最低 5）
- 给予：William Pestle m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7
- 交付：William Pestle m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7
- 任务链：前置 107 (Note to William)，后续 无
- 目标原文：*Bring 4 Crystal Kelp Fronds to William Pestle in Goldshire.*
  - collect **Crystal Kelp Frond** ×4 @ m0 (-9478.1, -341.1, 58.6) ≈ Elwynn Forest 54.1,66.5 r=122；来源：Murloc(33%), Murloc Streamrunner(33%)
- 满经验 320 xp

#### [114] The Escape（等级 7，最低 5）
- 给予：William Pestle m0 (-9460.3, 31.9, 57.0) ≈ Elwynn Forest 43.3,65.7
- 交付：Maybell Maclure m0 (-10014, 37.6, 35.3) ≈ Elwynn Forest 43.2,89.6
- 任务链：前置 112 (Collecting Kelp)，后续 无
- 目标原文：*Take the Invisibility Liquor to Maybell Maclure.*
  - deliver **Invisibility Liquor** ×1 @ — r=None
- 满经验 800 xp

#### [176] Wanted:  "Hogger"（等级 11，最低 5）
- 给予：Wanted Poster m0 (-9668.2, 683.4, 36.3) ≈ Elwynn Forest 24.5,74.7
- 交付：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 目标原文：*Slay the gnoll Hogger and bring his Huge Gnoll Claw to Marshal Dughan.*
  - collect **Huge Gnoll Claw** ×1 @ m0 (-10032.5, 618.4, 39.1) ≈ Elwynn Forest 26.4,90.4 r=88；来源：Hogger(100%)
- 奖励选择：Paladin → Stormwind Guard Leggings；Rogue → Footman Tunic；Priest → Balanced Fighting Stick
- 满经验 875 xp
- ⚠ 标记：group/elite (suggested 0 players)

#### [332] Wine Shop Advert（等级 2，最低 1）
- 给予：Renato Gallina m0 (-8848.3, 615.0, 95.3) ≈ Stormwind City 57.0,63.5
- 交付：Suzetta Gallina m0 (-8884.9, 675.5, 100.3) ≈ Stormwind City 52.5,67.6
- 目标原文：*Go to the Gallina Winery, and bring Suzetta Gallina the Wine Ticket for a free bottle of wine.*
  - deliver **Wine Ticket** ×1 @ — r=None
- 满经验 130 xp

#### [333] Harlan Needs a Resupply（等级 2，最低 1）
- 给予：Harlan Bagley m0 (-8782.9, 640.2, 97.4) ≈ Stormwind City 55.1,56.2
- 交付：Rema Schneider m0 (-8777.6, 713.5, 99.6) ≈ Stormwind City 49.7,55.6
- 目标原文：*Go to the Canal Tailor Shop and bring Rema Schneider the Cloth Request from Harlan Bagley.*
  - deliver **Cloth Request** ×1 @ — r=None
- 奖励金钱：17c；满经验 85 xp

#### [334] Package for Thurman（等级 2，最低 1）
- 给予：Rema Schneider m0 (-8777.6, 713.5, 99.6) ≈ Stormwind City 49.7,55.6
- 交付：Thurman Schneider m0 (-8961.8, 809.2, 109.6) ≈ Stormwind City 42.5,76.2
- 目标原文：*Go to the Larson Clothiers in the Stormwind Mage Quarter, and give Thurman Schneider his Sewing Kit.*
  - deliver **Thurman's Sewing Kit** ×1 @ — r=None
- 满经验 130 xp

#### [46] Bounty on Murlocs（等级 10，最低 7）
- 给予：Guard Thomas m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2
- 交付：Guard Thomas m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2
- 目标原文：*Bring 8 Torn Murloc Fins to Guard Thomas at the east Elwynn bridge.*
  - collect **Torn Murloc Fin** ×8 @ m0 (-9049.0, -1207.1, 65.8) ≈ Elwynn Forest 79.0,47.9 r=143；来源：Murloc Lurker(50%), Murloc Forager(50%)
- 奖励选择：Paladin → Solid Metal Club；Rogue → Long Bayonet；Priest → Long Bayonet
- 满经验 850 xp

#### [52] Protect the Frontier（等级 10，最低 7）
- 给予：Guard Thomas m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2
- 交付：Guard Thomas m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2
- 目标原文：*Kill 8 Prowlers and 5 Young Forest Bears, and then return to Guard Thomas at the east Elwynn bridge.*
  - kill **Prowler** ×8 @ m0 (-9778.6, -1228.4, 39.3) ≈ Elwynn Forest 79.6,79.5 r=138
  - kill **Young Forest Bear** ×5 @ m0 (-9778.1, -1166.6, 37.8) ≈ Elwynn Forest 77.8,79.4 r=125
- 奖励金钱：250c；满经验 625 xp

#### [37] Find the Lost Guards（等级 10，最低 7）
- 给予：Guard Thomas m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2
- 交付：A half-eaten body m0 (-9336.2, -986.4, 67.2) ≈ Elwynn Forest 72.7,60.3
- 任务链：前置 35 (Further Concerns)，后续 45 (Discover Rolf's Fate)
- 目标原文：*Guard Thomas wants you to travel north up the river and search for the two lost guards, Rolf and Malakai.*
  - talk **A half-eaten body** ×1 @ m0 (-9336.2, -986.4, 67.2) ≈ Elwynn Forest 72.7,60.3 r=5
- 满经验 210 xp

#### [83] Red Linen Goods（等级 9，最低 4）
- 给予：Sara Timberlain m0 (-9531.8, -1222.4, 47.8) ≈ Elwynn Forest 79.5,68.8
- 交付：Sara Timberlain m0 (-9531.8, -1222.4, 47.8) ≈ Elwynn Forest 79.5,68.8
- 目标原文：*Bring 6 Red Linen Bandanas to Sara Timberlain at the Eastvale Logging Camp.*
  - collect **Red Linen Bandana** ×6 @ m0 (-9131.4, -1036.3, 71.4) ≈ Elwynn Forest 74.1,51.5 r=107；来源：Defias Bandit(66%), Defias Rogue Wizard(66%), Morgan the Collector(66%), Erlan Drudgemoor(66%)
- 满经验 775 xp

#### [5545] A Bundle of Trouble（等级 9，最低 5）
- 给予：Supervisor Raelen m0 (-9469.8, -1289.2, 41.2) ≈ Elwynn Forest 81.4,66.1
- 交付：Supervisor Raelen m0 (-9469.8, -1289.2, 41.2) ≈ Elwynn Forest 81.4,66.1
- 目标原文：*Bring 8 Bundles of Wood to Raelen at the Eastvale Logging Camp.*
  - collect **Bundle of Wood** ×8 @ m0 (-9341.4, -1245.4, 66.4) ≈ Elwynn Forest 80.1,60.6 r=125；来源：Bundle of Wood(100%)
- 奖励金钱：300c；满经验 775 xp

#### [45] Discover Rolf's Fate（等级 10，最低 7）
- 给予：A half-eaten body m0 (-9336.2, -986.4, 67.2) ≈ Elwynn Forest 72.7,60.3
- 交付：Rolf's corpse m0 (-9224.2, -1234.3, 73.4) ≈ Elwynn Forest 79.8,55.5
- 任务链：前置 37 (Find the Lost Guards)，后续 71 (Report to Thomas)
- 目标原文：*Search the murloc village for Rolf, or signs of his death.*
  - talk **Rolf's corpse** ×1 @ m0 (-9224.2, -1234.3, 73.4) ≈ Elwynn Forest 79.8,55.5 r=5
- 满经验 420 xp

#### [71] Report to Thomas（等级 10，最低 7）
- 给予：Rolf's corpse m0 (-9224.2, -1234.3, 73.4) ≈ Elwynn Forest 79.8,55.5
- 交付：Guard Thomas m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2
- 任务链：前置 45 (Discover Rolf's Fate)，后续 39 (Deliver Thomas' Report)
- 目标原文：*Deliver Rolf and Malakai's Medallions to Guard Thomas at the eastern Elwynn bridge.*
  - deliver **Rolf and Malakai's Medallions** ×1 @ — r=None
- 满经验 210 xp

#### [39] Deliver Thomas' Report（等级 10，最低 7）
- 给予：Guard Thomas m0 (-9610.2, -1032.0, 41.3) ≈ Elwynn Forest 74.0,72.2
- 交付：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 任务链：前置 71 (Report to Thomas)，后续 59 (Cloth and Leather Armor)
- 目标原文：*Report to Marshal Dughan in Goldshire.*
  - talk **Marshal Dughan** ×1 @ m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9 r=5
- 奖励金钱：700c；满经验 1050 xp

#### [59] Cloth and Leather Armor（等级 10，最低 7）
- 给予：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 交付：Sara Timberlain m0 (-9531.8, -1222.4, 47.8) ≈ Elwynn Forest 79.5,68.8
- 任务链：前置 39 (Deliver Thomas' Report)，后续 无
- 目标原文：*Give Sara Timberlain the Stormwind Armor Marker.*
  - deliver **Stormwind Armor Marker** ×1 @ — r=None
- 奖励选择：Paladin → Patched Pants；Rogue → Patched Pants；Priest → Well-stitched Robe
- 满经验 210 xp

#### [5637] Desperate Prayer（等级 10，最低 10）
- 给予：Priestess Josetta m0 (-9460.8, 33.1, 63.9) ≈ Elwynn Forest 43.3,65.7
- 交付：High Priestess Laurena m0 (-8512.4, 862.4, 109.9) ≈ Stormwind City 38.6,26.1
- 目标原文：*Speak to High Priestess Laurena in Stormwind.*
  - talk **High Priestess Laurena** ×1 @ m0 (-8512.4, 862.4, 109.9) ≈ Stormwind City 38.6,26.1 r=5
- 满经验 210 xp

#### [2205] Seek out SI: 7（等级 10，最低 10）
- 给予：Keryn Sylvius m0 (-9465.8, 12.6, 63.9) ≈ Elwynn Forest 43.9,65.9
- 交付：Master Mathias Shaw m0 (-8815.3, 362.3, 109.6) ≈ Stormwind City 75.8,59.8
- 目标原文：*Deliver Keryn Sylvius's package to Master Mathias Shaw at the Stormwind Barracks.*
  - deliver **Delivery to Mathias** ×1 @ — r=None
- 奖励金钱：85c；满经验 210 xp

#### [84] Back to Billy（等级 6，最低 5）
- 给予："Auntie" Bernice Stonefield m0 (-9889.7, 338.5, 36.6) ≈ Elwynn Forest 34.5,84.3
- 交付：Billy Maclure m0 (-9923.7, 38.4, 32.6) ≈ Elwynn Forest 43.1,85.7
- 任务链：前置 86 (Pie for Billy)，后续 87 (Goldtooth)
- 目标原文：*Bring the Pork Belly Pie to Billy Maclure at the Maclure Vineyards.*
  - deliver **Pork Belly Pie** ×1 @ — r=None
- 满经验 140 xp

#### [87] Goldtooth（等级 8，最低 5）
- 给予：Billy Maclure m0 (-9923.7, 38.4, 32.6) ≈ Elwynn Forest 43.1,85.7
- 交付："Auntie" Bernice Stonefield m0 (-9889.7, 338.5, 36.6) ≈ Elwynn Forest 34.5,84.3
- 任务链：前置 84 (Back to Billy)，后续 无
- 目标原文：*Bring Bernice's Necklace to "Auntie" Bernice Stonefield at the Stonefield Farm.*
  - collect **Bernice's Necklace** ×1 @ m0 (-9745.6, 87.6, 12.8) ≈ Elwynn Forest 41.7,78.0 r=25；来源：Goldtooth(100%)
- 满经验 875 xp

#### [109] Report to Gryan Stoutmantle（等级 10，最低 9）
- 给予：Farmer Saldean m0 (-10128.7, 1055.2, 36.4) ≈ Elwynn Forest 13.8,94.6
- 交付：Gryan Stoutmantle m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5
- 目标原文：*Talk to Gryan Stoutmantle.  He usually can be found in the stone tower on Sentinel Hill, just off the road, in the middle of Westfall.*
  - talk **Gryan Stoutmantle** ×1 @ m0 (-10508.8, 1045.2, 60.7) ≈ Westfall 56.3,47.5 r=5
- 奖励金钱：250c；满经验 625 xp

#### [2206] Snatch and Grab（等级 10，最低 10）
- 给予：Master Mathias Shaw m0 (-8815.3, 362.3, 109.6) ≈ Stormwind City 75.8,59.8
- 交付：Master Mathias Shaw m0 (-8815.3, 362.3, 109.6) ≈ Stormwind City 75.8,59.8
- 目标原文：*Find the Defias Dockmaster and recover the Shipping Schedule for Master Mathias Shaw. *
  - collect **Defias Shipping Schedule** ×1 @ m0 (-9952.4, -132.7, 25.5) ≈ Duskwood 35.8,13.1 r=25；来源：Defias Dockmaster(100%)
- 满经验 850 xp

#### [239] Westbrook Garrison Needs Help!（等级 10，最低 6）
- 给予：Marshal Dughan m0 (-9465.5, 74.0, 56.8) ≈ Elwynn Forest 42.1,65.9
- 交付：Deputy Rainer m0 (-9662.8, 694.3, 36.9) ≈ Elwynn Forest 24.2,74.5
- 任务链：前置 76 (The Jasperlode Mine)，后续 11 (Riverpaw Gnoll Bounty)
- 目标原文：*Go to the Westbrook Garrison and speak with Deputy Rainer.*
  - talk **Deputy Rainer** ×1 @ m0 (-9662.8, 694.3, 36.9) ≈ Elwynn Forest 24.2,74.5 r=5
- 满经验 210 xp

#### [1097] Elmore's Task（等级 15，最低 9）
- 给予：Smith Argus m0 (-9456.6, 87.9, 58.4) ≈ Elwynn Forest 41.7,65.5
- 交付：Grimand Elmore m0 (-8387.1, 685.2, 95.4) ≈ Stormwind City 51.8,12.1
- 任务链：前置 无，后续 353 (Stormpike's Delivery)
- 目标原文：*Speak with Grimand Elmore.*
  - talk **Grimand Elmore** ×1 @ m0 (-8387.1, 685.2, 95.4) ≈ Stormwind City 51.8,12.1 r=5
- 满经验 110 xp

#### [399] Humble Beginnings（等级 15，最低 10）
- 给予：Baros Alexston m0 (-8550.2, 719.7, 101.8) ≈ Stormwind City 49.2,30.3
- 交付：Baros Alexston m0 (-8550.2, 719.7, 101.8) ≈ Stormwind City 49.2,30.3
- 目标原文：*Go to Baros Alexston's house in Westfall and search for his compass, then return it to him in Cathedral Square of Stormwind.*
  - collect **A Simple Compass** ×1 @ m0 (-10672.2, 1748.3, 40.6) ≈ Westfall 36.2,54.5 r=25；来源：Alexston's Chest(100%)
- 奖励金钱：700c；满经验 1050 xp

#### [353] Stormpike's Delivery（等级 15，最低 9）
- 给予：Grimand Elmore m0 (-8387.1, 685.2, 95.4) ≈ Stormwind City 51.8,12.1
- 交付：Mountaineer Stormpike m0 (-4825.9, -2676.8, 341.2) ≈ Loch Modan 24.8,18.4
- 目标原文：*Deliver the Package for Stormpike to Mountaineer Stormpike in Loch Modan.*
  - deliver **Package for Stormpike** ×1 @ — r=None
- 奖励金钱：700c；满经验 1050 xp

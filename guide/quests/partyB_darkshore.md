# Party B 任务路线：Darkshore
成员：Dwarf Warrior、Gnome Mage
> 本文件由 cmangos classic-db（1.12.1）自动生成的路线 + 人工说明组成。所有坐标是**服务器世界坐标**（map, x, y, z），可直接给 bot 寻路；后面的 `≈ Zone px,py` 是换算出的地图百分比，方便人类对照 wowhead/Questie。`est_level` 是模拟估算（假设任务经验约占总经验55%，其余来自顺路杀怪），bot 应以真实等级为准：**任务等级 > 当前等级+3（两人队）/ +4（三人队）就先跳过**。

## B4 — Darkshore（任务等级窗口 11-22，目标等级 20）
**枢纽**：Sentinel Glynda Nal'Shea。模拟结束时预计等级 ≈ 20.7，完成任务累计 121 个。

**区域说明 / 危险区域**：Auberdine（奥伯丁）枢纽：Hippogryph Master Caylais Moonfeather (6343.2,561.7)、Innkeeper Shaussiy；去 Menethil 和 Darnassus 方向的船都在码头。危险：Blackwood 熊怪营地、Cliffspring River 的 Naga、Tower of Althalaxx 的 Dark Strand 法师；北面 Felwood 边境（45+）不要越过；海岸 Murloc（Murkdeep 事件会刷多波）。

**Auberdine 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Caylais Moonfeather | Hippogryph Master flight_master | m1 (6343.2, 561.7, 16.1) |
| Innkeeper Shaussiy | Innkeeper innkeeper,vendor | m1 (6406.5, 515.4, 8.7) |
| Elisa Steelhand | Blacksmithing Supplies repair,vendor | m1 (6538.3, 443.3, 7.2) |
| Harlon Thornguard | Armorer & Shieldsmith repair,vendor | m1 (6528.3, 515.1, 9.1) |
| Mavralyn | Leather Armor & Leatherworking Supplies repair,vendor | m1 (6534.4, 518.3, 9.1) |
| Naram Longclaw | Weaponsmith repair,vendor | m1 (6571.6, 480.5, 8.3) |
| Kyndri | Baker vendor | m1 (6385.8, 524.5, 8.7) |

### 步骤（按顺序执行）

| # | 动作 | 任务 (id) | NPC / 目标 | 世界坐标 | 估计等级 | 备注 |
|---|---|---|---|---|---|---|
| 1 | **前往** | — | Darkshore（Sentinel Glynda Nal'Shea） | m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4 | 16.4 | Walk Thelsamar -> Dun Algaz (north) -> Wetlands road -> Menethil Harbor (stay on road; level ~15 is OK if careful). FP: Shellei Brondir. Take the boat at the Menethil dock to Auberdine (Darkshore). FP: Caylais Moonfeather. |
| 2 | 接 | The Red Crystal (4811) [L14] | Sentinel Glynda Nal'Shea | m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4 | 16.4 | scripted_event (explore/escort/script) |
| 3 | 接 | Cave Mushrooms (947) [L17] | Barithras Moonshade | m1 (6427.7, 497.1, 8.1) ≈ Darkshore 37.3,43.6 | 16.4 |  |
| 4 | 接 | WANTED: Murkdeep! (4740) [L18] | WANTED: Murkdeep! | m1 (6402.2, 503.9, 8.1) ≈ Darkshore 37.2,44.2 | 16.4 |  |
| 5 | 接 | Washed Ashore (3524) [L13] | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | 16.4 |  |
| 6 | 接 | Fruit of the Sea (1138) [L17] | Gubber Blump | m1 (6371.3, 577.4, 0.2) ≈ Darkshore 36.1,44.9 | 16.4 |  |
| 7 | 接 | The Family and the Fishing Pole (1141) [L14] | Gubber Blump | m1 (6371.3, 577.4, 0.2) ≈ Darkshore 36.1,44.9 | 16.4 |  |
| 8 | 接 | For Love Eternal (963) [L16] | Cerellean Whiteclaw | m1 (6424.8, 600.5, 9.7) ≈ Darkshore 35.7,43.7 | 16.4 |  |
| 9 | 接 | Bashal'Aran (954) [L12] | Thundris Windweaver | m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1 | 16.4 | scripted_event (explore/escort/script) |
| 10 | 接 | Tools of the Highborne (958) [L12] | Thundris Windweaver | m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1 | 16.4 |  |
| 11 | 接 | Deep Ocean, Vast Sea (982) [L17] | Gorbold Steelhand | m1 (6535.8, 445.6, 7.1) ≈ Darkshore 38.1,41.2 | 16.4 |  |
| 12 | 接 | Plagued Lands (2118) [L14] | Tharnariun Treetender | m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4 | 16.4 |  |
| 13 | 接 | The Tower of Althalaxx (965) [L18] | Sentinel Elissa Starbreeze | m1 (6431.5, 384.2, 23.4) ≈ Darkshore 39.0,43.6 | 16.4 |  |
| 14 | 接 | How Big a Threat? (984) [L14] | Terenthis | m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5 | 16.4 | scripted_event (explore/escort/script) |
| 15 | 做 | The Family and the Fishing Pole (1141) | collect Darkshore Grouper ×6 | m1 (6255.8, 657.3, None) ≈ Darkshore 34.9,47.6 r=60 | 16.4 | |
| 16 | 交 | The Family and the Fishing Pole (1141) | Gubber Blump | m1 (6371.3, 577.4, 0.2) ≈ Darkshore 36.1,44.9 | →16.5 | +975xp  |
| 17 | 做 | Washed Ashore (3524) | collect Sea Creature Bones ×1 | m1 (6109.9, 559.7, 0.6) ≈ Darkshore 36.4,50.9 r=25 | 16.5 | |
| 18 | 交 | Washed Ashore (3524) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →16.6 | +675xp  |
| 19 | 接 | Washed Ashore (4681) [L14] | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | 16.6 |  |
| 20 | 做 | Washed Ashore (4681) | collect Sea Turtle Remains ×1 | m1 (6311.3, 857.4, -14.0) ≈ Darkshore 31.8,46.3 r=25 | 16.6 | |
| 21 | 交 | Washed Ashore (4681) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →16.7 | +975xp Warrior→Clamshell Bracers; Mage→Sandcomber Boots |
| 22 | 做 | How Big a Threat? (984) | explore areatrigger 231 ×1 | m1 (5996.6, 365.2, 21.9) ≈ Darkshore 39.3,53.5 r=40 | 16.7 | |
| 23 | 做 | How Big a Threat? (984) | explore areatrigger 232 ×1 | m1 (5980.2, 330.7, 21.8) ≈ Darkshore 39.9,53.9 r=40 | 16.7 | |
| 24 | 接 | The Fall of Ameth'Aran (953) [L12] | Sentinel Tysha Moonblade | m1 (5725.0, 301.9, 21.0) ≈ Darkshore 40.3,59.7 | 16.7 |  |
| 25 | 做 | For Love Eternal (963) | collect Anaya's Pendant ×1 | m1 (5681.3, 203.1, 26.8) ≈ Darkshore 41.8,60.7 r=25 | 16.7 | |
| 26 | 做 | Tools of the Highborne (958) | collect Highborne Relic ×7 | m1 (5696.2, 147.4, 34.5) ≈ Darkshore 42.7,60.4 r=115 | 16.7 | |
| 27 | 做 | The Fall of Ameth'Aran (953) | object The Lay of Ameth'Aran ×1 | m1 (5771.2, 105.8, 35.0) ≈ Darkshore 43.3,58.7 r=25 | 16.7 | |
| 28 | 做 | The Fall of Ameth'Aran (953) | object The Fall of Ameth'Aran ×1 | m1 (5576.1, 147.8, 28.9) ≈ Darkshore 42.7,63.1 r=25 | 16.7 | |
| 29 | 交 | The Fall of Ameth'Aran (953) | Sentinel Tysha Moonblade | m1 (5725.0, 301.9, 21.0) ≈ Darkshore 40.3,59.7 | →16.8 | +900xp  |
| 30 | 接 | Beached Sea Turtle (4722) [L13] | Beached Sea Turtle | m1 (5618.3, 512.2, 3.0) ≈ Darkshore 37.1,62.2 | 16.8 |  |
| 31 | 接 | Beached Sea Creature (4728) [L14] | Beached Sea Creature | m1 (5238.3, 583.0, 0.3) ≈ Darkshore 36.0,70.9 | 16.8 |  |
| 32 | 做 | WANTED: Murkdeep! (4740) | kill Murkdeep ×1 | m1 (4993.0, 617.0, None) ≈ Darkshore 35.5,76.5 r=60 | 16.8 | |
| 33 | 接 | Beached Sea Creature (4730) [L16] | Beached Sea Creature | m1 (4805.5, 800.4, 0.1) ≈ Darkshore 32.7,80.8 | 16.8 |  |
| 34 | 接 | Beached Sea Turtle (4731) [L19] | Beached Sea Turtle | m1 (4679.3, 867.0, 2.0) ≈ Darkshore 31.7,83.7 | 16.8 |  |
| 35 | 接 | Beached Sea Turtle (4732) [L19] | Beached Sea Turtle | m1 (4595.6, 896.4, 2.3) ≈ Darkshore 31.2,85.6 | 16.8 |  |
| 36 | 接 | Beached Sea Creature (4733) [L19] | Beached Sea Creature | m1 (4515.1, 894.1, 4.4) ≈ Darkshore 31.3,87.4 | 16.8 |  |
| 37 | 接 | Therylune's Escape (945) [L18] | Therylune | m1 (4519.7, 410.5, 33.9) ≈ Darkshore 38.6,87.3 | 16.8 | scripted_event (explore/escort/script) |
| 38 | 做 | How Big a Threat? (984) | explore areatrigger 235 ×1 | m1 (4554.6, 146.4, 59.5) ≈ Darkshore 42.7,86.5 r=70 | 16.8 | |
| 39 | 接 | One Shot. One Kill. (5713) [L15] | Sentinel Aynasha | m1 (4390.7, -67.3, 86.7) ≈ Darkshore 45.9,90.3 | 16.8 | scripted_event (explore/escort/script) |
| 40 | 做 | One Shot. One Kill. (5713) | explore area trigger ×1 | m1 (4165.0, -20.4, None) ≈ Darkshore 45.2,95.5 r=40 | 16.8 | |
| 41 | 做 | Therylune's Escape (945) | explore area trigger ×1 | m1 (3600.5, 328.5, None) ≈ Ashenvale 23.8,27.9 r=40 | 16.8 | |
| 42 | 交 | One Shot. One Kill. (5713) | Sentinel Onaeya | m1 (3261.2, 165.8, 9.4) ≈ Ashenvale 26.6,36.7 | →17.0 | +1050xp  |
| 43 | 交 | Beached Sea Turtle (4722) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →17.0 | +460xp  |
| 44 | 交 | Beached Sea Creature (4728) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →17.1 | +490xp  |
| 45 | 交 | Beached Sea Creature (4730) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →17.1 | +575xp  |
| 46 | 交 | Beached Sea Turtle (4731) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →17.2 | +750xp  |
| 47 | 交 | Beached Sea Turtle (4732) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →17.3 | +725xp  |
| 48 | 交 | Beached Sea Creature (4733) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →17.3 | +725xp  |
| 49 | 交 | For Love Eternal (963) | Cerellean Whiteclaw | m1 (6424.8, 600.5, 9.7) ≈ Darkshore 35.7,43.7 | →17.4 | +875xp  |
| 50 | 接 | The Absent Minded Prospector (729) [L20] | Archaeologist Hollee | m1 (6506.4, 489.3, 6.8) ≈ Darkshore 37.4,41.8 | 17.4 |  |
| 51 | 交 | WANTED: Murkdeep! (4740) | Sentinel Glynda Nal'Shea | m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4 | →17.6 | +1700xp Warrior→Breakwater Girdle; Mage→Timberland Armguards |
| 52 | 交 | How Big a Threat? (984) | Terenthis | m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5 | →17.7 | +750xp  |
| 53 | 接 | How Big a Threat? (985) [L14] | Terenthis | m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5 | 17.7 |  |
| 54 | 接 | Thundris Windweaver (4761) [L15] | Terenthis | m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5 | 17.7 |  |
| 55 | 交 | Tools of the Highborne (958) | Thundris Windweaver | m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1 | →17.8 | +900xp  |
| 56 | 交 | Thundris Windweaver (4761) | Thundris Windweaver | m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1 | →17.8 | +110xp  |
| 57 | 接 | The Cliffspring River (4762) [L15] | Thundris Windweaver | m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1 | 17.8 |  |
| 58 | 接 | Beached Sea Creature (4723) [L13] | Beached Sea Creature | m1 (6956.5, 195.5, 0.5) ≈ Darkshore 41.9,31.5 | 17.8 |  |
| 59 | 做 | Deep Ocean, Vast Sea (982) | collect Mist Veil's Lockbox ×1 | m1 (7134.3, 345.9, -42.0) ≈ Darkshore 39.6,27.5 r=25 | 17.8 | |
| 60 | 做 | Deep Ocean, Vast Sea (982) | collect Silver Dawning's Lockbox ×1 | m1 (7075.8, 437.3, -21.3) ≈ Darkshore 38.2,28.8 r=25 | 17.8 | |
| 61 | 接 | Beached Sea Turtle (4725) [L15] | Beached Sea Turtle | m1 (7433.7, 47.3, 2.5) ≈ Darkshore 44.2,20.6 | 17.8 |  |
| 62 | 接 | Beached Sea Turtle (4727) [L15] | Beached Sea Turtle | m1 (7543.9, -537.3, 0.6) ≈ Darkshore 53.1,18.1 | 17.8 |  |
| 63 | 做 | Fruit of the Sea (1138) | collect Fine Crab Chunks ×6 | m1 (7428.8, -457.6, 0.5) ≈ Darkshore 51.9,20.7 r=133 | 17.8 | |
| 64 | 交 | The Tower of Althalaxx (965) | Balthule Shadowstrike | m1 (7246.6, -659.0, 34.6) ≈ Darkshore 55.0,24.9 | →17.9 | +675xp  |
| 65 | 接 | The Tower of Althalaxx (966) [L18] | Balthule Shadowstrike | m1 (7246.6, -659.0, 34.6) ≈ Darkshore 55.0,24.9 | 17.9 |  |
| 66 | 做 | The Tower of Althalaxx (966) | collect Worn Parchment ×4 | m1 (7169.3, -747.5, 54.2) ≈ Darkshore 56.3,26.7 r=66 | 17.9 | |
| 67 | 交 | The Tower of Althalaxx (966) | Balthule Shadowstrike | m1 (7246.6, -659.0, 34.6) ≈ Darkshore 55.0,24.9 | →18.0 | +1350xp  |
| 68 | 接 | The Tower of Althalaxx (967) [L18] | Balthule Shadowstrike | m1 (7246.6, -659.0, 34.6) ≈ Darkshore 55.0,24.9 | 18.0 |  |
| 69 | 做 | The Cliffspring River (4762) | collect Cliffspring River Sample ×1 | m1 (7218.0, -386.0, None) ≈ Darkshore 50.8,25.5 r=60 | 18.0 | |
| 70 | 接 | Gyromast's Retrieval (2098) [L20] | Gelkak Gyromast | m1 (7744.5, -769.2, 5.4) ≈ Darkshore 56.7,13.5 | 18.0 |  |
| 71 | 做 | Gyromast's Retrieval (2098) | collect Bottom of Gelkak's Key ×1 | m1 (7652.0, -735.5, 9.1) ≈ Darkshore 56.1,15.6 r=136 | 18.0 | |
| 72 | 做 | Gyromast's Retrieval (2098) | collect Middle of Gelkak's Key ×1 | m1 (7799.2, -663.2, -23.3) ≈ Darkshore 55.0,12.2 r=30 | 18.0 | |
| 73 | 做 | Gyromast's Retrieval (2098) | collect Top of Gelkak's Key ×1 | m1 (7811.0, -1059.8, 39.9) ≈ Darkshore 61.1,12.0 r=139 | 18.0 | |
| 74 | 交 | Gyromast's Retrieval (2098) | Gelkak Gyromast | m1 (7744.5, -769.2, 5.4) ≈ Darkshore 56.7,13.5 | →18.1 | +1550xp  |
| 75 | 接 | Gyromast's Revenge (2078) [L20] | Gelkak Gyromast | m1 (7744.5, -769.2, 5.4) ≈ Darkshore 56.7,13.5 | 18.1 | group/elite (suggested 0 players) |
| 76 | 做 | Gyromast's Revenge (2078) | kill The Threshwackonator 4100 ×1 | m1 (7534.7, -713.6, 3.4) ≈ Darkshore 55.8,18.3 r=25 | 18.1 | |
| 77 | 交 | Gyromast's Revenge (2078) | Gelkak Gyromast | m1 (7744.5, -769.2, 5.4) ≈ Darkshore 56.7,13.5 | →18.2 | +1150xp  |
| 78 | 做 | Cave Mushrooms (947) | collect Scaber Stalk ×5 | m1 (6809.7, -704.6, 81.0) ≈ Darkshore 55.7,34.9 r=74 | 18.2 | |
| 79 | 做 | Cave Mushrooms (947) | collect Death Cap ×1 | m1 (6771.8, -713.4, 89.8) ≈ Darkshore 55.8,35.8 r=44 | 18.2 | |
| 80 | 做 | Bashal'Aran (954) | explore areatrigger 230 ×1 | m1 (6745.0, 41.1, 47.6) ≈ Darkshore 44.3,36.4 r=13 | 18.2 | |
| 81 | 交 | Bashal'Aran (954) | Asterion | m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3 | →18.3 | +540xp  |
| 82 | 接 | Bashal'Aran (955) [L12] | Asterion | m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3 | 18.3 |  |
| 83 | 做 | Bashal'Aran (955) | collect Grell Earring ×8 | m1 (6675.2, -69.0, 23.1) ≈ Darkshore 46.0,38.0 r=105 | 18.3 | |
| 84 | 交 | Bashal'Aran (955) | Asterion | m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3 | →18.4 | +720xp  |
| 85 | 接 | Bashal'Aran (956) [L13] | Asterion | m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3 | 18.4 |  |
| 86 | 做 | Bashal'Aran (956) | collect Ancient Moonstone Seal ×1 | m1 (6682.4, -117.3, 31.9) ≈ Darkshore 46.7,37.8 r=99 | 18.4 | |
| 87 | 交 | Bashal'Aran (956) | Asterion | m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3 | →18.5 | +900xp  |
| 88 | 接 | Bashal'Aran (957) [L13] | Asterion | m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3 | 18.5 |  |
| 89 | 交 | Deep Ocean, Vast Sea (982) | Gorbold Steelhand | m1 (6535.8, 445.6, 7.1) ≈ Darkshore 38.1,41.2 | →18.6 | +1250xp Warrior→Noosegrip Gauntlets; Mage→Welldrip Gloves |
| 90 | 交 | The Cliffspring River (4762) | Thundris Windweaver | m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1 | →18.6 | +800xp  |
| 91 | 接 | The Blackwood Corrupted (4763) [L18] | Thundris Windweaver | m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1 | 18.6 |  |
| 92 | 交 | Cave Mushrooms (947) | Barithras Moonshade | m1 (6427.7, 497.1, 8.1) ≈ Darkshore 37.3,43.6 | →18.8 | +1250xp  |
| 93 | 接 | Onu (948) [L17] | Barithras Moonshade | m1 (6427.7, 497.1, 8.1) ≈ Darkshore 37.3,43.6 | 18.8 |  |
| 94 | 交 | Beached Sea Creature (4723) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →18.8 | +460xp  |
| 95 | 交 | Beached Sea Turtle (4725) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →18.9 | +550xp  |
| 96 | 交 | Beached Sea Turtle (4727) | Gwennyth Bly'Leggonde | m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6 | →18.9 | +550xp  |
| 97 | 交 | Fruit of the Sea (1138) | Gubber Blump | m1 (6371.3, 577.4, 0.2) ≈ Darkshore 36.1,44.9 | →19.0 | +1250xp Warrior→Crustacean Boots; Mage→Crustacean Boots |
| 98 | 做 | How Big a Threat? (985) | kill Blackwood Pathfinder ×8 | m1 (5959.0, 350.2, 23.0) ≈ Darkshore 39.6,54.4 r=90 | 19.0 | |
| 99 | 做 | How Big a Threat? (985) | kill Blackwood Windtalker ×5 | m1 (5957.6, 340.0, 21.2) ≈ Darkshore 39.7,54.4 r=76 | 19.0 | |
| 100 | 做 | Bashal'Aran (957) | object Ancient Flame ×1 | m1 (5633.8, 166.2, 32.3) ≈ Darkshore 42.4,61.8 r=25 | 19.0 | |
| 101 | 接 | The Sleeper Has Awakened (5321) [L20] | Kerlonian Evershade | m1 (4995.8, 33.6, 51.6) ≈ Darkshore 44.4,76.4 | 19.0 | timed 1500s, scripted_event (explore/escort/script) |
| 102 | 做 | The Sleeper Has Awakened (5321) | collect Horn of Awakening ×1 | m1 (5001.3, 34.4, 50.7) ≈ Darkshore 44.4,76.3 r=25 | 19.0 | |
| 103 | 交 | Onu (948) | Onu | m1 (5002.0, 88.8, 52.8) ≈ Darkshore 43.6,76.3 | →19.1 | +625xp  |
| 104 | 接 | The Master's Glaive (944) [L17] | Onu | m1 (5002.0, 88.8, 52.8) ≈ Darkshore 43.6,76.3 | 19.1 | scripted_event (explore/escort/script) |
| 105 | 交 | The Absent Minded Prospector (729) | Prospector Remtravel | m1 (4678.6, 601.6, 18.5) ≈ Darkshore 35.7,83.7 | →19.2 | +1150xp  |
| 106 | 接 | The Absent Minded Prospector (731) [L20] | Prospector Remtravel | m1 (4678.6, 601.6, 18.5) ≈ Darkshore 35.7,83.7 | 19.2 | group/elite (suggested 2 players), scripted_event (explore/escort/script) |
| 107 | 做 | The Master's Glaive (944) | explore areatrigger 225 ×1 | m1 (4558.4, 421.4, 33.7) ≈ Darkshore 38.5,86.4 r=50 | 19.2 | |
| 108 | 做 | The Sleeper Has Awakened (5321) | explore area trigger ×1 | m1 (3870.3, 96.7, None) ≈ Ashenvale 27.8,20.9 r=40 | 19.2 | |
| 109 | 交 | The Sleeper Has Awakened (5321) | Liladris Moonriver | m1 (3305.2, 127.9, 16.2) ≈ Ashenvale 27.3,35.6 | →19.3 | +1550xp Warrior→Steelcap Shield; Mage→Jadefinger Baton |
| 110 | 交 | The Tower of Althalaxx (967) | Delgren the Purifier | m1 (3185.5, 189.4, 4.8) ≈ Ashenvale 26.2,38.7 | →19.4 | +1000xp  |
| 111 | 接 | The Tower of Althalaxx (970) [L21] | Delgren the Purifier | m1 (3185.5, 189.4, 4.8) ≈ Ashenvale 26.2,38.7 | 19.4 |  |
| 112 | 做 | The Tower of Althalaxx (970) | collect Glowing Soul Gem ×1 | m1 (3494.4, -111.4, 1.3) ≈ Ashenvale 31.4,30.7 r=55 | 19.4 | |
| 113 | 交 | The Tower of Althalaxx (970) | Delgren the Purifier | m1 (3185.5, 189.4, 4.8) ≈ Ashenvale 26.2,38.7 | →19.5 | +1650xp  |
| 114 | 做 | The Absent Minded Prospector (731) | explore area trigger ×1 | m1 (5553.5, 534.0, None) ≈ Darkshore 36.8,63.7 r=40 | 19.5 | |
| 115 | 交 | How Big a Threat? (985) | Terenthis | m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5 | →19.6 | +975xp  |
| 116 | 接 | A Lost Master (986) [L20] | Terenthis | m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5 | 19.6 |  |
| 117 | 交 | The Absent Minded Prospector (731) | Archaeologist Hollee | m1 (6506.4, 489.3, 6.8) ≈ Darkshore 37.4,41.8 | →19.8 | +1950xp  |
| 118 | 接 | The Absent Minded Prospector (741) [L20] | Archaeologist Hollee | m1 (6506.4, 489.3, 6.8) ≈ Darkshore 37.4,41.8 | 19.8 |  |
| 119 | 交 | Bashal'Aran (957) | Asterion | m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3 | →19.8 | +540xp Warrior→Explorer's Vest; Mage→Elven Wand |
| 120 | 做 | The Blackwood Corrupted (4763) | collect Talisman of Corruption ×1 | m1 (6756.8, -300.0, None) ≈ Darkshore 49.5,36.1 r=60 | 19.8 | |
| 121 | 做 | The Red Crystal (4811) | explore areatrigger 2486 ×1 | m1 (6207.5, -152.8, 79.8) ≈ Darkshore 47.2,48.7 r=15 | 19.8 | |
| 122 | 做 | Plagued Lands (2118) | kill Captured Rabid Thistle Bear ×1 | m1 (6223.9, -50.5, None) ≈ Darkshore 45.7,48.3 r=60 | 19.8 | |
| 123 | 交 | Plagued Lands (2118) | Tharnariun Treetender | m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4 | →19.9 | +975xp  |
| 124 | 接 | Cleansing of the Infected (2138) [L16] | Tharnariun Treetender | m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4 | 19.9 |  |
| 125 | 交 | The Red Crystal (4811) | Sentinel Glynda Nal'Shea | m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4 | →20.0 | +490xp  |
| 126 | 接 | As Water Cascades (4812) [L14] | Sentinel Glynda Nal'Shea | m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4 | 20.0 |  |
| 127 | 做 | As Water Cascades (4812) | collect Moonwell Water Tube ×1 | m1 (6409.0, 466.0, None) ≈ Darkshore 37.8,44.1 r=60 | 20.0 | |
| 128 | 交 | The Blackwood Corrupted (4763) | Thundris Windweaver | m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1 | →20.1 | +1700xp Warrior→Guststorm Legguards; Mage→Moonstone Wand |
| 129 | 交 | As Water Cascades (4812) | Mysterious Red Crystal | m1 (6207.8, -157.8, 81.0) ≈ Darkshore 47.3,48.7 | →20.1 | +392xp  |
| 130 | 接 | The Fragments Within (4813) [L14] | Mysterious Red Crystal | m1 (6207.8, -157.8, 81.0) ≈ Darkshore 47.3,48.7 | 20.1 |  |
| 131 | 交 | The Fragments Within (4813) | Sentinel Glynda Nal'Shea | m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4 | →20.2 | +780xp Warrior→Oakthrush Staff; Mage→Oakthrush Staff |
| 132 | 做 | Cleansing of the Infected (2138) | kill Rabid Thistle Bear ×20 | m1 (6892.0, -237.0, 38.5) ≈ Darkshore 48.5,33.0 r=132 | 20.2 | |
| 133 | 交 | Cleansing of the Infected (2138) | Tharnariun Treetender | m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4 | →20.3 | +1150xp  |
| 134 | 接 | Tharnariun's Hope (2139) [L18] | Tharnariun Treetender | m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4 | 20.3 |  |
| 135 | 做 | Tharnariun's Hope (2139) | kill Den Mother ×1 | m1 (6662.7, -430.5, 75.2) ≈ Darkshore 51.5,38.3 r=25 | 20.3 | |
| 136 | 交 | Tharnariun's Hope (2139) | Tharnariun Treetender | m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4 | →20.4 | +1350xp Warrior→Evergreen Gloves; Mage→Evergreen Gloves |
| 137 | 做 | A Lost Master (986) | collect Fine Moonstalker Pelt ×5 | m1 (4749.8, 99.5, 55.0) ≈ Darkshore 43.4,82.1 r=55 | 20.4 | |
| 138 | 交 | A Lost Master (986) | Terenthis | m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5 | →20.5 | +1550xp  |
| 139 | 接 | A Lost Master (993) [L20] | Terenthis | m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5 | 20.5 |  |
| 140 | 交 | A Lost Master (993) | Volcor | m1 (4608.4, -6.3, 69.7) ≈ Darkshore 45.0,85.3 | →20.6 | +775xp  |
| 141 | 接 | Escape Through Force (994) [L22] | Volcor | m1 (4608.4, -6.3, 69.7) ≈ Darkshore 45.0,85.3 | 20.6 | scripted_event (explore/escort/script) |
| 142 | 做 | Escape Through Force (994) | explore area trigger ×1 | m1 (5604.5, 286.5, None) ≈ Darkshore 40.5,62.5 r=40 | 20.6 | |
| 143 | 交 | Escape Through Force (994) | Terenthis | m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5 | →20.7 | +1750xp  |

### 任务详情

#### [4811] The Red Crystal（等级 14，最低 12）
- 给予：Sentinel Glynda Nal'Shea m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4
- 交付：Sentinel Glynda Nal'Shea m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4
- 任务链：前置 无，后续 4812 (As Water Cascades)
- 目标原文：*Travel east of Auberdine and look for a large, red crystal along Darkshore's eastern mountain range.  Report back what you find to Sentinel Glynda Nal'Shea in Auberdine.*
  - explore **areatrigger 2486** ×1 @ m1 (6207.5, -152.8, 79.8) ≈ Darkshore 47.2,48.7 r=15
- 奖励金钱：600c；满经验 490 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [947] Cave Mushrooms（等级 17，最低 12）
- 给予：Barithras Moonshade m1 (6427.7, 497.1, 8.1) ≈ Darkshore 37.3,43.6
- 交付：Barithras Moonshade m1 (6427.7, 497.1, 8.1) ≈ Darkshore 37.3,43.6
- 任务链：前置 无，后续 948 (Onu)
- 目标原文：*Bring 5 Scaber Stalks and 1 Death Cap to Barithras Moonshade in Auberdine.*
  - collect **Scaber Stalk** ×5 @ m1 (6809.7, -704.6, 81.0) ≈ Darkshore 55.7,34.9 r=74；来源：Scaber Stalk(100%)
  - collect **Death Cap** ×1 @ m1 (6771.8, -713.4, 89.8) ≈ Darkshore 55.8,35.8 r=44；来源：Death Cap(100%)
- 奖励金钱：900c；满经验 1250 xp

#### [4740] WANTED: Murkdeep!（等级 18，最低 15）
- 给予：WANTED: Murkdeep! m1 (6402.2, 503.9, 8.1) ≈ Darkshore 37.2,44.2
- 交付：Sentinel Glynda Nal'Shea m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4
- 目标原文：*Find and slay the murloc known as Murkdeep.  The creature is thought to be defending the murloc huts south of Auberdine along the water.  Report the death of Murkdeep to Sentinel Glynda Nal'Shea in Auberdine.*
  - kill **Murkdeep** ×1 @ m1 (4993.0, 617.0, None) ≈ Darkshore 35.5,76.5 r=60
- 奖励选择：Warrior → Breakwater Girdle；Mage → Timberland Armguards
- 满经验 1700 xp

#### [3524] Washed Ashore（等级 13，最低 11）
- 给予：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 无，后续 4681 (Washed Ashore)
- 目标原文：*Recover Sea Creature Bones from the beached sea creature just south of Auberdine, and then return with it to Gwennyth Bly'Leggonde in Auberdine.*
  - collect **Sea Creature Bones** ×1 @ m1 (6109.9, 559.7, 0.6) ≈ Darkshore 36.4,50.9 r=25；来源：Beached Sea Creature(100%)
- 奖励金钱：400c；满经验 675 xp

#### [1138] Fruit of the Sea（等级 17，最低 15）
- 给予：Gubber Blump m1 (6371.3, 577.4, 0.2) ≈ Darkshore 36.1,44.9
- 交付：Gubber Blump m1 (6371.3, 577.4, 0.2) ≈ Darkshore 36.1,44.9
- 目标原文：*Collect 6 Fine Crab Chunks for Gubber Blump in Auberdine.*
  - collect **Fine Crab Chunks** ×6 @ m1 (7428.8, -457.6, 0.5) ≈ Darkshore 51.9,20.7 r=133；来源：Reef Crawler(40%), Encrusted Tide Crawler(40%)
- 奖励选择：Warrior → Crustacean Boots；Mage → Crustacean Boots
- 满经验 1250 xp

#### [1141] The Family and the Fishing Pole（等级 14，最低 10）
- 给予：Gubber Blump m1 (6371.3, 577.4, 0.2) ≈ Darkshore 36.1,44.9
- 交付：Gubber Blump m1 (6371.3, 577.4, 0.2) ≈ Darkshore 36.1,44.9
- 目标原文：*Catch 6 Darkshore Grouper for Gubber Blump in Auberdine.*
  - collect **Darkshore Grouper** ×6 @ m1 (6255.8, 657.3, None) ≈ Darkshore 34.9,47.6 r=60
- 满经验 975 xp

#### [963] For Love Eternal（等级 16，最低 11）
- 给予：Cerellean Whiteclaw m1 (6424.8, 600.5, 9.7) ≈ Darkshore 35.7,43.7
- 交付：Cerellean Whiteclaw m1 (6424.8, 600.5, 9.7) ≈ Darkshore 35.7,43.7
- 目标原文：*Free the spirit of Anaya Dawnrunner and bring her pendant back to Cerellean Whiteclaw in Auberdine.*
  - collect **Anaya's Pendant** ×1 @ m1 (5681.3, 203.1, 26.8) ≈ Darkshore 41.8,60.7 r=25；来源：Anaya Dawnrunner(100%)
- 满经验 875 xp

#### [954] Bashal'Aran（等级 12，最低 7）
- 给予：Thundris Windweaver m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1
- 交付：Asterion m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3
- 任务链：前置 无，后续 955 (Bashal'Aran)
- 目标原文：*Find the source of the strange blue aura in the ruins of Bashal'Aran.*
  - explore **areatrigger 230** ×1 @ m1 (6745.0, 41.1, 47.6) ≈ Darkshore 44.3,36.4 r=13
- 满经验 675 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [958] Tools of the Highborne（等级 12，最低 9）
- 给予：Thundris Windweaver m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1
- 交付：Thundris Windweaver m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1
- 目标原文：*Retrieve 7 Highborne Relics for Thundris Windweaver in Auberdine.*
  - collect **Highborne Relic** ×7 @ m1 (5696.2, 147.4, 34.5) ≈ Darkshore 42.7,60.4 r=115；来源：Cursed Highborne(40%), Writhing Highborne(40%), Wailing Highborne(40%)
- 奖励金钱：500c；满经验 900 xp

#### [982] Deep Ocean, Vast Sea（等级 17，最低 13）
- 给予：Gorbold Steelhand m1 (6535.8, 445.6, 7.1) ≈ Darkshore 38.1,41.2
- 交付：Gorbold Steelhand m1 (6535.8, 445.6, 7.1) ≈ Darkshore 38.1,41.2
- 目标原文：*Recover the Silver Dawning's Lockbox and the Mist Veil's Lockbox for Gorbold Steelhand in Auberdine.  Both items should be found aboard the wreckage of the ships to the north of the village.*
  - collect **Silver Dawning's Lockbox** ×1 @ m1 (7075.8, 437.3, -21.3) ≈ Darkshore 38.2,28.8 r=25；来源：Silver Dawning's Lockbox(100%)
  - collect **Mist Veil's Lockbox** ×1 @ m1 (7134.3, 345.9, -42.0) ≈ Darkshore 39.6,27.5 r=25；来源：Mist Veil's Lockbox(100%)
- 奖励选择：Warrior → Noosegrip Gauntlets；Mage → Welldrip Gloves
- 奖励金钱：1800c；满经验 1250 xp

#### [2118] Plagued Lands（等级 14，最低 10）
- 给予：Tharnariun Treetender m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4
- 交付：Tharnariun Treetender m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4
- 任务链：前置 无，后续 2138 (Cleansing of the Infected)
- 目标原文：*Capture a living Rabid Thistle Bear and bring it back to Tharnariun.  Should you fail to capture a Rabid Thistle Bear and lose your trap, return to Tharnariun Treetender and request another trap.*
  - kill **Captured Rabid Thistle Bear** ×1 @ m1 (6223.9, -50.5, None) ≈ Darkshore 45.7,48.3 r=60
- 奖励金钱：600c；满经验 975 xp

#### [965] The Tower of Althalaxx（等级 18，最低 13）
- 给予：Sentinel Elissa Starbreeze m1 (6431.5, 384.2, 23.4) ≈ Darkshore 39.0,43.6
- 交付：Balthule Shadowstrike m1 (7246.6, -659.0, 34.6) ≈ Darkshore 55.0,24.9
- 任务链：前置 无，后续 966 (The Tower of Althalaxx)
- 目标原文：*Find Balthule Shadowstrike near the Tower of Althalaxx in Darkshore.*
  - talk **Balthule Shadowstrike** ×1 @ m1 (7246.6, -659.0, 34.6) ≈ Darkshore 55.0,24.9 r=5
- 满经验 675 xp

#### [984] How Big a Threat?（等级 14，最低 10）
- 给予：Terenthis m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5
- 交付：Terenthis m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5
- 任务链：前置 无，后续 985 (How Big a Threat?)
- 目标原文：*Find a corrupt furbolg camp in Darkshore and return to Terenthis in Auberdine.*
  - explore **areatrigger 231** ×1 @ m1 (5996.6, 365.2, 21.9) ≈ Darkshore 39.3,53.5 r=40
  - explore **areatrigger 232** ×1 @ m1 (5980.2, 330.7, 21.8) ≈ Darkshore 39.9,53.9 r=40
  - explore **areatrigger 235** ×1 @ m1 (4554.6, 146.4, 59.5) ≈ Darkshore 42.7,86.5 r=70
- 满经验 750 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [4681] Washed Ashore（等级 14，最低 11）
- 给予：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 3524 (Washed Ashore)，后续 无
- 目标原文：*Recover the Sea Turtle Remains from the Skeletal Sea Turtle in the waters west of Auberdine, and then speak with Gwennyth Bly'Leggonde back in Auberdine.*
  - collect **Sea Turtle Remains** ×1 @ m1 (6311.3, 857.4, -14.0) ≈ Darkshore 31.8,46.3 r=25；来源：Skeletal Sea Turtle(100%)
- 奖励选择：Warrior → Clamshell Bracers；Mage → Sandcomber Boots
- 满经验 975 xp

#### [953] The Fall of Ameth'Aran（等级 12，最低 9）
- 给予：Sentinel Tysha Moonblade m1 (5725.0, 301.9, 21.0) ≈ Darkshore 40.3,59.7
- 交付：Sentinel Tysha Moonblade m1 (5725.0, 301.9, 21.0) ≈ Darkshore 40.3,59.7
- 目标原文：*Study the tablets which tell of Ameth'Aran and of its fall, then return to Sentinel Tysha Moonblade in Darkshore.*
  - object **The Lay of Ameth'Aran** ×1 @ m1 (5771.2, 105.8, 35.0) ≈ Darkshore 43.3,58.7 r=25
  - object **The Fall of Ameth'Aran** ×1 @ m1 (5576.1, 147.8, 28.9) ≈ Darkshore 42.7,63.1 r=25
- 奖励金钱：500c；满经验 900 xp

#### [4722] Beached Sea Turtle（等级 13，最低 11）
- 给予：Beached Sea Turtle m1 (5618.3, 512.2, 3.0) ≈ Darkshore 37.1,62.2
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 4681 (Washed Ashore)，后续 无
- 目标原文：*Take the Sea Turtle Remains to Gwennyth Bly'Leggonde in Auberdine.*
  - deliver **Sea Turtle Remains** ×1 @ — r=None
- 奖励金钱：300c；满经验 460 xp

#### [4728] Beached Sea Creature（等级 14，最低 12）
- 给予：Beached Sea Creature m1 (5238.3, 583.0, 0.3) ≈ Darkshore 36.0,70.9
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 4681 (Washed Ashore)，后续 无
- 目标原文：*Take the Sea Creature Bones to Gwennyth Bly'Leggonde in Auberdine.*
  - deliver **Sea Creature Bones** ×1 @ — r=None
- 奖励金钱：300c；满经验 490 xp

#### [4730] Beached Sea Creature（等级 16，最低 12）
- 给予：Beached Sea Creature m1 (4805.5, 800.4, 0.1) ≈ Darkshore 32.7,80.8
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 4681 (Washed Ashore)，后续 无
- 目标原文：*Take the Sea Creature Bones to Gwennyth Bly'Leggonde in Auberdine.*
  - deliver **Sea Creature Bones** ×1 @ — r=None
- 奖励金钱：400c；满经验 575 xp

#### [4731] Beached Sea Turtle（等级 19，最低 13）
- 给予：Beached Sea Turtle m1 (4679.3, 867.0, 2.0) ≈ Darkshore 31.7,83.7
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 4681 (Washed Ashore)，后续 无
- 目标原文：*Take the Strangely Marked Box to Gwennyth Bly'Leggonde in Auberdine.*
  - deliver **Strangely Marked Box** ×1 @ — r=None
- 奖励金钱：500c；满经验 750 xp

#### [4732] Beached Sea Turtle（等级 19，最低 13）
- 给予：Beached Sea Turtle m1 (4595.6, 896.4, 2.3) ≈ Darkshore 31.2,85.6
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 4681 (Washed Ashore)，后续 无
- 目标原文：*Take the Sea Turtle Remains to Gwennyth Bly'Leggonde in Auberdine.*
  - deliver **Sea Turtle Remains** ×1 @ — r=None
- 奖励金钱：500c；满经验 725 xp

#### [4733] Beached Sea Creature（等级 19，最低 13）
- 给予：Beached Sea Creature m1 (4515.1, 894.1, 4.4) ≈ Darkshore 31.3,87.4
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 4681 (Washed Ashore)，后续 无
- 目标原文：*Take the Sea Creature Bones to Gwennyth Bly'Leggonde in Auberdine.*
  - deliver **Sea Creature Bones** ×1 @ — r=None
- 奖励金钱：500c；满经验 725 xp

#### [945] Therylune's Escape（等级 18，最低 10）
- 给予：Therylune m1 (4519.7, 410.5, 33.9) ≈ Darkshore 38.6,87.3
- 交付：Therysil m1 (2677.3, 394.2, 69.8) ≈ Ashenvale 22.6,51.9
- 目标原文：*Help Therylune escape, then tell Therysil at the Shrine of Aessina that her sister is safe.*
  - explore **area trigger** ×1 @ m1 (3600.5, 328.5, None) ≈ Ashenvale 23.8,27.9 r=40
- 奖励金钱：1000c；满经验 1350 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [5713] One Shot. One Kill.（等级 15，最低 10）
- 给予：Sentinel Aynasha m1 (4390.7, -67.3, 86.7) ≈ Darkshore 45.9,90.3
- 交付：Sentinel Onaeya m1 (3261.2, 165.8, 9.4) ≈ Ashenvale 26.6,36.7
- 目标原文：*Protect Sentinel Aynasha, then speak with Onaeya at Maestra's Post in Ashenvale.*
  - explore **area trigger** ×1 @ m1 (4165.0, -20.4, None) ≈ Darkshore 45.2,95.5 r=40
- 奖励金钱：1400c；满经验 1050 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [729] The Absent Minded Prospector（等级 20，最低 15）
- 给予：Archaeologist Hollee m1 (6506.4, 489.3, 6.8) ≈ Darkshore 37.4,41.8
- 交付：Prospector Remtravel m1 (4678.6, 601.6, 18.5) ≈ Darkshore 35.7,83.7
- 目标原文：*Travel south and check on Prospector Remtravel.*
  - talk **Prospector Remtravel** ×1 @ m1 (4678.6, 601.6, 18.5) ≈ Darkshore 35.7,83.7 r=5
- 满经验 1150 xp

#### [985] How Big a Threat?（等级 14，最低 10）
- 给予：Terenthis m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5
- 交付：Terenthis m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5
- 任务链：前置 984 (How Big a Threat?)，后续 无
- 目标原文：*Kill 8 Blackwood Pathfinders and 5 Windtalkers and return to Terenthis in Auberdine.*
  - kill **Blackwood Pathfinder** ×8 @ m1 (5959.0, 350.2, 23.0) ≈ Darkshore 39.6,54.4 r=90
  - kill **Blackwood Windtalker** ×5 @ m1 (5957.6, 340.0, 21.2) ≈ Darkshore 39.7,54.4 r=76
- 满经验 975 xp

#### [4761] Thundris Windweaver（等级 15，最低 11）
- 给予：Terenthis m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5
- 交付：Thundris Windweaver m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1
- 任务链：前置 984 (How Big a Threat?)，后续 4762 (The Cliffspring River)
- 目标原文：*Speak with Thundris Windweaver in Auberdine.*
  - talk **Thundris Windweaver** ×1 @ m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1 r=5
- 满经验 110 xp

#### [4762] The Cliffspring River（等级 15，最低 11）
- 给予：Thundris Windweaver m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1
- 交付：Thundris Windweaver m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1
- 任务链：前置 4761 (Thundris Windweaver)，后续 无
- 目标原文：*Travel north of Auberdine to the first waterfall along the Cliffspring River and draw a sample from the pool there.  Return to Thundris Windweaver in Auberdine with the Cliffspring River Sample.*
  - collect **Cliffspring River Sample** ×1 @ m1 (7218.0, -386.0, None) ≈ Darkshore 50.8,25.5 r=60
- 满经验 800 xp

#### [4723] Beached Sea Creature（等级 13，最低 11）
- 给予：Beached Sea Creature m1 (6956.5, 195.5, 0.5) ≈ Darkshore 41.9,31.5
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 4681 (Washed Ashore)，后续 无
- 目标原文：*Take the Sea Creature Bones to Gwennyth Bly'Leggonde in Auberdine.*
  - deliver **Sea Creature Bones** ×1 @ — r=None
- 奖励金钱：300c；满经验 460 xp

#### [4725] Beached Sea Turtle（等级 15，最低 12）
- 给予：Beached Sea Turtle m1 (7433.7, 47.3, 2.5) ≈ Darkshore 44.2,20.6
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 4681 (Washed Ashore)，后续 无
- 目标原文：*Take the Strangely Marked Box to Gwennyth Bly'Leggonde in Auberdine.*
  - deliver **Strangely Marked Box** ×1 @ — r=None
- 奖励金钱：350c；满经验 550 xp

#### [4727] Beached Sea Turtle（等级 15，最低 12）
- 给予：Beached Sea Turtle m1 (7543.9, -537.3, 0.6) ≈ Darkshore 53.1,18.1
- 交付：Gwennyth Bly'Leggonde m1 (6342.4, 543.0, 16.1) ≈ Darkshore 36.6,45.6
- 任务链：前置 4681 (Washed Ashore)，后续 无
- 目标原文：*Take the Sea Turtle Remains to Gwennyth Bly'Leggonde in Auberdine.*
  - deliver **Sea Turtle Remains** ×1 @ — r=None
- 奖励金钱：350c；满经验 550 xp

#### [966] The Tower of Althalaxx（等级 18，最低 13）
- 给予：Balthule Shadowstrike m1 (7246.6, -659.0, 34.6) ≈ Darkshore 55.0,24.9
- 交付：Balthule Shadowstrike m1 (7246.6, -659.0, 34.6) ≈ Darkshore 55.0,24.9
- 任务链：前置 965 (The Tower of Althalaxx)，后续 967 (The Tower of Althalaxx)
- 目标原文：*Collect 4 Worn Parchments for Balthule Shadowstrike near the Tower of Althalaxx.*
  - collect **Worn Parchment** ×4 @ m1 (7169.3, -747.5, 54.2) ≈ Darkshore 56.3,26.7 r=66；来源：Dark Strand Fanatic(45%)
- 奖励金钱：1000c；满经验 1350 xp

#### [967] The Tower of Althalaxx（等级 18，最低 13）
- 给予：Balthule Shadowstrike m1 (7246.6, -659.0, 34.6) ≈ Darkshore 55.0,24.9
- 交付：Delgren the Purifier m1 (3185.5, 189.4, 4.8) ≈ Ashenvale 26.2,38.7
- 任务链：前置 966 (The Tower of Althalaxx)，后续 970 (The Tower of Althalaxx)
- 目标原文：*Deliver Balthule's letter to Delgren the Purifier in Ashenvale Forest.*
  - deliver **Letter to Delgren** ×1 @ — r=None
- 满经验 1000 xp

#### [2098] Gyromast's Retrieval（等级 20，最低 14）
- 给予：Gelkak Gyromast m1 (7744.5, -769.2, 5.4) ≈ Darkshore 56.7,13.5
- 交付：Gelkak Gyromast m1 (7744.5, -769.2, 5.4) ≈ Darkshore 56.7,13.5
- 任务链：前置 无，后续 2078 (Gyromast's Revenge)
- 目标原文：*Find and return the three pieces of Gelkak's Key to Gelkak Gyromast.*
  - collect **Top of Gelkak's Key** ×1 @ m1 (7811.0, -1059.8, 39.9) ≈ Darkshore 61.1,12.0 r=139；来源：Giant Foreststrider(20%)
  - collect **Middle of Gelkak's Key** ×1 @ m1 (7799.2, -663.2, -23.3) ≈ Darkshore 55.0,12.2 r=30；来源：Greymist Oracle(10%), Greymist Tidehunter(10%), Greymist Netter(1%), Greymist Warrior(1%)
  - collect **Bottom of Gelkak's Key** ×1 @ m1 (7652.0, -735.5, 9.1) ≈ Darkshore 56.1,15.6 r=136；来源：Raging Reef Crawler(20%), Encrusted Tide Crawler(5%)
- 奖励金钱：1200c；满经验 1550 xp

#### [2078] Gyromast's Revenge（等级 20，最低 14）
- 给予：Gelkak Gyromast m1 (7744.5, -769.2, 5.4) ≈ Darkshore 56.7,13.5
- 交付：Gelkak Gyromast m1 (7744.5, -769.2, 5.4) ≈ Darkshore 56.7,13.5
- 任务链：前置 2098 (Gyromast's Retrieval)，后续 无
- 目标原文：*Find Gelkak's First Mate, the Threshwackonator 4100, and lead it back to Gelkak.*
  - kill **The Threshwackonator 4100** ×1 @ m1 (7534.7, -713.6, 3.4) ≈ Darkshore 55.8,18.3 r=25
- 奖励金钱：900c；满经验 1150 xp
- ⚠ 标记：group/elite (suggested 0 players)

#### [955] Bashal'Aran（等级 12，最低 7）
- 给予：Asterion m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3
- 交付：Asterion m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3
- 任务链：前置 954 (Bashal'Aran)，后续 956 (Bashal'Aran)
- 目标原文：*Acquire 8 Grell Earrings for Asterion in Bashal'Aran.*
  - collect **Grell Earring** ×8 @ m1 (6675.2, -69.0, 23.1) ≈ Darkshore 46.0,38.0 r=105；来源：Vile Sprite(48%), Wild Grell(48%)
- 满经验 900 xp

#### [956] Bashal'Aran（等级 13，最低 7）
- 给予：Asterion m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3
- 交付：Asterion m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3
- 任务链：前置 955 (Bashal'Aran)，后续 957 (Bashal'Aran)
- 目标原文：*Obtain the Ancient Moonstone Seal and bring it to Asterion in Bashal'Aran.*
  - collect **Ancient Moonstone Seal** ×1 @ m1 (6682.4, -117.3, 31.9) ≈ Darkshore 46.7,37.8 r=99；来源：Deth'ryll Satyr(36%)
- 满经验 900 xp

#### [957] Bashal'Aran（等级 13，最低 7）
- 给予：Asterion m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3
- 交付：Asterion m1 (6748.6, 48.6, 48.7) ≈ Darkshore 44.2,36.3
- 任务链：前置 956 (Bashal'Aran)，后续 无
- 目标原文：*Destroy the Ancient Moonstone Seal at the ancient flame in Ameth'Aran, then return to Asterion in Bashal'Aran.*
  - object **Ancient Flame** ×1 @ m1 (5633.8, 166.2, 32.3) ≈ Darkshore 42.4,61.8 r=25
- 奖励选择：Warrior → Explorer's Vest；Mage → Elven Wand
- 满经验 675 xp

#### [4763] The Blackwood Corrupted（等级 18，最低 15）
- 给予：Thundris Windweaver m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1
- 交付：Thundris Windweaver m1 (6581.0, 492.3, 8.3) ≈ Darkshore 37.4,40.1
- 任务链：前置 4762 (The Cliffspring River)，后续 无
- 目标原文：*Fill the Empty Cleansing Bowl at the Auberdine Moonwell.  Gather a sample of fruit, nut, and grain from the northern Blackwood furbolg camps.  Mix the bowl and place it near the bonfire closest to the Cliffspring River at the northern camp, thus summoning the satyr corruptor.  Take the Talisman of Corruption and bring it to Thundris Windweaver in Auberdine.*
  - collect **Talisman of Corruption** ×1 @ m1 (6756.8, -300.0, None) ≈ Darkshore 49.5,36.1 r=60
- 奖励选择：Warrior → Guststorm Legguards；Mage → Moonstone Wand
- 奖励金钱：2000c；满经验 1700 xp

#### [948] Onu（等级 17，最低 12）
- 给予：Barithras Moonshade m1 (6427.7, 497.1, 8.1) ≈ Darkshore 37.3,43.6
- 交付：Onu m1 (5002.0, 88.8, 52.8) ≈ Darkshore 43.6,76.3
- 任务链：前置 947 (Cave Mushrooms)，后续 944 (The Master's Glaive)
- 目标原文：*Speak with Onu at the Grove of the Ancients.*
  - talk **Onu** ×1 @ m1 (5002.0, 88.8, 52.8) ≈ Darkshore 43.6,76.3 r=5
- 满经验 625 xp

#### [5321] The Sleeper Has Awakened（等级 20，最低 17）
- 给予：Kerlonian Evershade m1 (4995.8, 33.6, 51.6) ≈ Darkshore 44.4,76.4
- 交付：Liladris Moonriver m1 (3305.2, 127.9, 16.2) ≈ Ashenvale 27.3,35.6
- 目标原文：*Escort Kerlonian Evershade to Liladris Moonriver at Maestra's Post in Ashenvale.*
  - collect **Horn of Awakening** ×1 @ m1 (5001.3, 34.4, 50.7) ≈ Darkshore 44.4,76.3 r=25；来源：Kerlonian's Chest(100%)
  - explore **area trigger** ×1 @ m1 (3870.3, 96.7, None) ≈ Ashenvale 27.8,20.9 r=40
- 奖励选择：Warrior → Steelcap Shield；Mage → Jadefinger Baton
- 满经验 1550 xp
- ⚠ 标记：timed 1500s, scripted_event (explore/escort/script)

#### [944] The Master's Glaive（等级 17，最低 12）
- 给予：Onu m1 (5002.0, 88.8, 52.8) ≈ Darkshore 43.6,76.3
- 交付：None —
- 任务链：前置 948 (Onu)，后续 949 (The Twilight Camp)
- 目标原文：*Gather information, then use the Phial of Scrying to create a Scrying Bowl.  Use the bowl to speak with Onu.*
  - explore **areatrigger 225** ×1 @ m1 (4558.4, 421.4, 33.7) ≈ Darkshore 38.5,86.4 r=50
- 满经验 625 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [731] The Absent Minded Prospector（等级 20，最低 15）
- 给予：Prospector Remtravel m1 (4678.6, 601.6, 18.5) ≈ Darkshore 35.7,83.7
- 交付：Archaeologist Hollee m1 (6506.4, 489.3, 6.8) ≈ Darkshore 37.4,41.8
- 任务链：前置 729 (The Absent Minded Prospector)，后续 741 (The Absent Minded Prospector)
- 目标原文：*Protect Prospector Remtravel as he searches for the mysterious fossil, then return to Archaeologist Hollee in Auberdine.*
  - explore **area trigger** ×1 @ m1 (5553.5, 534.0, None) ≈ Darkshore 36.8,63.7 r=40
- 满经验 1950 xp
- ⚠ 标记：group/elite (suggested 2 players), scripted_event (explore/escort/script)

#### [970] The Tower of Althalaxx（等级 21，最低 13）
- 给予：Delgren the Purifier m1 (3185.5, 189.4, 4.8) ≈ Ashenvale 26.2,38.7
- 交付：Delgren the Purifier m1 (3185.5, 189.4, 4.8) ≈ Ashenvale 26.2,38.7
- 任务链：前置 967 (The Tower of Althalaxx)，后续 无
- 目标原文：*Collect a Glowing Soul Gem and return it to Delgren the Purifier at Maestra's Post.*
  - collect **Glowing Soul Gem** ×1 @ m1 (3494.4, -111.4, 1.3) ≈ Ashenvale 31.4,30.7 r=55；来源：Dark Strand Cultist(2%), Dark Strand Excavator(2%), Dark Strand Enforcer(2%), Dark Strand Adept(2%)
- 满经验 1650 xp

#### [986] A Lost Master（等级 20，最低 10）
- 给予：Terenthis m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5
- 交付：Terenthis m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5
- 任务链：前置 985 (How Big a Threat?)，后续 无
- 目标原文：*Find 5 Fine Moonstalker Pelts and return them to Terenthis in Auberdine.*
  - collect **Fine Moonstalker Pelt** ×5 @ m1 (4749.8, 99.5, 55.0) ≈ Darkshore 43.4,82.1 r=55；来源：Moonstalker Sire(40%), Moonstalker Matriarch(40%)
- 满经验 1550 xp

#### [741] The Absent Minded Prospector（等级 20，最低 15）
- 给予：Archaeologist Hollee m1 (6506.4, 489.3, 6.8) ≈ Darkshore 37.4,41.8
- 交付：Chief Archaeologist Greywhisker m1 (9641.9, 2607.7, 1337.4) ≈ Darnassus 31.2,84.5
- 任务链：前置 731 (The Absent Minded Prospector)，后续 942 (The Absent Minded Prospector)
- 目标原文：*Take the mysterious fossil to Chief Archaeologist Greywhisker in Darnassus.*
  - deliver **Mysterious Fossil** ×1 @ — r=None
- 奖励选择：Warrior → Hammerfist Gloves；Mage → Relic Hunter Belt
- 满经验 1150 xp

#### [2138] Cleansing of the Infected（等级 16，最低 10）
- 给予：Tharnariun Treetender m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4
- 交付：Tharnariun Treetender m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4
- 任务链：前置 2118 (Plagued Lands)，后续 无
- 目标原文：*Cleanse the forest of 20 Rabid Thistle Bears and return to Tharnariun Treetender in Darkshore.*
  - kill **Rabid Thistle Bear** ×20 @ m1 (6892.0, -237.0, 38.5) ≈ Darkshore 48.5,33.0 r=132
- 满经验 1150 xp

#### [4812] As Water Cascades（等级 14，最低 12）
- 给予：Sentinel Glynda Nal'Shea m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4
- 交付：Mysterious Red Crystal m1 (6207.8, -157.8, 81.0) ≈ Darkshore 47.3,48.7
- 任务链：前置 4811 (The Red Crystal)，后续 4813 (The Fragments Within)
- 目标原文：*Fill the Empty Water Tube at the Auberdine moonwell, and then investigate the red crystal along Darkshore's eastern mountain wall.*
  - collect **Moonwell Water Tube** ×1 @ m1 (6409.0, 466.0, None) ≈ Darkshore 37.8,44.1 r=60
- 满经验 490 xp

#### [4813] The Fragments Within（等级 14，最低 12）
- 给予：Mysterious Red Crystal m1 (6207.8, -157.8, 81.0) ≈ Darkshore 47.3,48.7
- 交付：Sentinel Glynda Nal'Shea m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4
- 任务链：前置 4812 (As Water Cascades)，后续 无
- 目标原文：*Report back what you have found to Sentinel Glynda Nal'Shea in Auberdine.*
  - talk **Sentinel Glynda Nal'Shea** ×1 @ m1 (6437.9, 472.2, 7.9) ≈ Darkshore 37.7,43.4 r=5
- 奖励选择：Warrior → Oakthrush Staff；Mage → Oakthrush Staff
- 满经验 975 xp

#### [2139] Tharnariun's Hope（等级 18，最低 10）
- 给予：Tharnariun Treetender m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4
- 交付：Tharnariun Treetender m1 (6437.5, 397.5, 11.8) ≈ Darkshore 38.8,43.4
- 任务链：前置 2138 (Cleansing of the Infected)，后续 无
- 目标原文：*Find and kill the Den Mother.*
  - kill **Den Mother** ×1 @ m1 (6662.7, -430.5, 75.2) ≈ Darkshore 51.5,38.3 r=25
- 奖励选择：Warrior → Evergreen Gloves；Mage → Evergreen Gloves
- 满经验 1350 xp

#### [993] A Lost Master（等级 20，最低 10）
- 给予：Terenthis m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5
- 交付：Volcor m1 (4608.4, -6.3, 69.7) ≈ Darkshore 45.0,85.3
- 任务链：前置 986 (A Lost Master)，后续 无
- 目标原文：*Find Volcor in Darkshore and give him the Enchanted Moonstalker Cloak.*
  - deliver **Enchanted Moonstalker Cloak** ×1 @ — r=None
- 满经验 775 xp

#### [994] Escape Through Force（等级 22，最低 10）
- 给予：Volcor m1 (4608.4, -6.3, 69.7) ≈ Darkshore 45.0,85.3
- 交付：Terenthis m1 (6434.6, 362.8, 14.0) ≈ Darkshore 39.4,43.5
- 任务链：前置 993 (A Lost Master)，后续 无
- 目标原文：*Protect Volcor until you reach the road, then speak to Terenthis in Auberdine.*
  - explore **area trigger** ×1 @ m1 (5604.5, 286.5, None) ≈ Darkshore 40.5,62.5 r=40
- 奖励金钱：1400c；满经验 1750 xp
- ⚠ 标记：scripted_event (explore/escort/script)

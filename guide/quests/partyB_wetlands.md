# Party B 任务路线：Wetlands
成员：Dwarf Warrior、Gnome Mage
> 本文件由 cmangos classic-db（1.12.1）自动生成的路线 + 人工说明组成。所有坐标是**服务器世界坐标**（map, x, y, z），可直接给 bot 寻路；后面的 `≈ Zone px,py` 是换算出的地图百分比，方便人类对照 wowhead/Questie。`est_level` 是模拟估算（假设任务经验约占总经验55%，其余来自顺路杀怪），bot 应以真实等级为准：**任务等级 > 当前等级+3（两人队）/ +4（三人队）就先跳过**。

## B6 — Wetlands（任务等级窗口 20-30，目标等级 28）
**枢纽**：Captain Stoutfist。模拟结束时预计等级 ≈ 28.4，完成任务累计 177 个。

**区域说明 / 危险区域**：Menethil Harbor（米奈希尔港）枢纽，飞行点 Shellei Brondir (-3793.2,-782.1)，旅店 Innkeeper Helbrek；码头有去 Auberdine（黑海岸）的船。危险：东边 **Grim Batol** 与 Dragonmaw 营地（龙、精英，50+）；Mottled Raptor / Crocolisk 在大路两侧；Dun Modr 北面 Thandol Span 对面是 Arathi（Dark Iron 矮人30+）；Dragonmaw Retreat 里有精英。从 Loch Modan 来时走 Dun Algaz 隧道再沿大路向西北。

**Menethil Harbor 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Shellei Brondir | Gryphon Master flight_master | m0 (-3793.2, -782.1, 9.1) |
| Innkeeper Helbrek | Innkeeper innkeeper,vendor | m0 (-3827.9, -831.9, 10.1) |
| Brahnmar | Armorer repair,vendor | m0 (-3797.8, -866.9, 11.6) |
| Brak Durnad | Weaponsmith repair,vendor | m0 (-3793.0, -862.7, 11.6) |
| Edwina Monzor | Fletcher repair,vendor | m0 (-3755.3, -849.3, 10.0) |
| Jennabink Powerseam | Tailoring Supplies & Specialty Goods repair,vendor | m0 (-3687.1, -725.4, 16.1) |
| Murndan Derth | Gunsmith repair,vendor | m0 (-3790.2, -857.9, 11.6) |
| Naela Trance | Bowyer repair,vendor | m0 (-3758.3, -855.7, 10.0) |
| Falkan Armonis | Reagent Vendor vendor | m0 (-3704.2, -734.7, 10.8) |
| Gruham Rumdnul | General Supplies vendor | m0 (-3746.0, -888.6, 11.0) |
| Mikhail | Bartender vendor | m0 (-3822.9, -827.9, 10.3) |

### 步骤（按顺序执行）

| # | 动作 | 任务 (id) | NPC / 目标 | 世界坐标 | 估计等级 | 备注 |
|---|---|---|---|---|---|---|
| 1 | **前往** | — | Wetlands（Captain Stoutfist） | m0 (-3732.5, -797.3, 26.8) ≈ Wetlands 9.9,57.5 | 25.3 | Fly Astranaar -> Auberdine, boat Auberdine -> Menethil Harbor. |
| 2 | 接 | Fiora Longears (1132) [L20] | Red Jack Flint | m0 (-3745.6, -801.5, 11.6) ≈ Wetlands 10.0,58.0 | 25.3 |  |
| 3 | 接 | Report to Captain Stoutfist (473) [L28] | Valstag Ironjaw | m0 (-3716.1, -807.1, 10.1) ≈ Wetlands 10.1,56.9 | 25.3 |  |
| 4 | 交 | Report to Captain Stoutfist (473) | Captain Stoutfist | m0 (-3732.5, -797.3, 26.8) ≈ Wetlands 9.9,57.5 | →25.3 | +230xp  |
| 5 | 接 | War Banners (464) [L28] | Captain Stoutfist | m0 (-3732.5, -797.3, 26.8) ≈ Wetlands 9.9,57.5 | 25.3 |  |
| 6 | 接 | Fall of Dun Modr (472) [L25] | Harlo Barnaby | m0 (-3688.6, -838.1, 11.2) ≈ Wetlands 10.8,55.9 | 25.3 |  |
| 7 | 接 | Digging Through the Ooze (470) [L24] | Sida | m0 (-3746.3, -877.4, 10.1) ≈ Wetlands 11.8,58.0 | 25.3 |  |
| 8 | 接 | The Third Fleet (288) [L27] | First Mate Fitzsimmons | m0 (-3791.9, -840.3, 10.0) ≈ Wetlands 10.9,59.6 | 25.3 |  |
| 9 | 接 | The Greenwarden (463) [L21] | First Mate Fitzsimmons | m0 (-3791.9, -840.3, 10.0) ≈ Wetlands 10.9,59.6 | 25.3 |  |
| 10 | 接 | Claws from the Deep (279) [L22] | Karl Boran | m0 (-3762.4, -733.7, 8.0) ≈ Wetlands 8.3,58.6 | 25.3 |  |
| 11 | 接 | Young Crocolisk Skins (484) [L22] | James Halloran | m0 (-3684.2, -743.0, 10.1) ≈ Wetlands 8.5,55.7 | 25.3 |  |
| 12 | 接 | In Search of The Excavation Team (305) [L24] | Tarrel Rockweaver | m0 (-3586.0, -865.2, 12.9) ≈ Wetlands 11.5,52.2 | 25.3 |  |
| 13 | 做 | Claws from the Deep (279) | kill Bluegill Murloc ×12 | m0 (-3255.5, -978.8, 6.4) ≈ Wetlands 14.2,40.2 r=90 | 25.3 | |
| 14 | 做 | Claws from the Deep (279) | collect Gobbler's Head ×1 | m0 (-3245.9, -1136.7, 9.2) ≈ Wetlands 18.1,39.8 r=25 | 25.3 | |
| 15 | 交 | Claws from the Deep (279) | Karl Boran | m0 (-3762.4, -733.7, 8.0) ≈ Wetlands 8.3,58.6 | →25.4 | +1750xp  |
| 16 | 接 | Reclaiming Goods (281) [L25] | Karl Boran | m0 (-3762.4, -733.7, 8.0) ≈ Wetlands 8.3,58.6 | 25.4 |  |
| 17 | 交 | Reclaiming Goods (281) | Damaged Crate | m0 (-3288.3, -948.7, 8.9) ≈ Wetlands 13.5,41.4 | →25.5 | +500xp  |
| 18 | 接 | The Search Continues (284) [L25] | Damaged Crate | m0 (-3288.3, -948.7, 8.9) ≈ Wetlands 13.5,41.4 | 25.5 |  |
| 19 | 交 | The Search Continues (284) | Sealed Barrel | m0 (-3201.4, -952.2, 8.4) ≈ Wetlands 13.6,38.2 | →25.5 | +500xp  |
| 20 | 接 | Search More Hovels (285) [L25] | Sealed Barrel | m0 (-3201.4, -952.2, 8.4) ≈ Wetlands 13.6,38.2 | 25.5 |  |
| 21 | 交 | Search More Hovels (285) | Half-buried Barrel | m0 (-3107.4, -966.2, 7.9) ≈ Wetlands 13.9,34.8 | →25.5 | +1000xp  |
| 22 | 接 | Return the Statuette (286) [L25] | Half-buried Barrel | m0 (-3107.4, -966.2, 7.9) ≈ Wetlands 13.9,34.8 | 25.5 |  |
| 23 | 交 | Return the Statuette (286) | Karl Boran | m0 (-3762.4, -733.7, 8.0) ≈ Wetlands 8.3,58.6 | →25.6 | +1500xp Warrior→Icicle Rod; Mage→Icicle Rod |
| 24 | 接 | Ormer's Revenge (294) [L24] | Ormer Ironbraid | m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9 | 25.6 |  |
| 25 | 接 | Uncovering the Past (299) [L28] | Prospector Whelgar | m0 (-3591.8, -1994.5, 117.0) ≈ Wetlands 38.8,52.4 | 25.6 |  |
| 26 | 交 | In Search of The Excavation Team (305) | Merrin Rockweaver | m0 (-3590.5, -1998.6, 117.0) ≈ Wetlands 38.9,52.3 | →25.7 | +975xp  |
| 27 | 接 | In Search of The Excavation Team (306) [L24] | Merrin Rockweaver | m0 (-3590.5, -1998.6, 117.0) ≈ Wetlands 38.9,52.3 | 25.7 |  |
| 28 | 做 | Uncovering the Past (299) | collect Ados Fragment ×1 | m0 (-3502.5, -1815.7, 23.9) ≈ Wetlands 34.5,49.1 r=73 | 25.7 | |
| 29 | 做 | Uncovering the Past (299) | collect Modr Fragment ×1 | m0 (-3450.2, -1821.0, 17.9) ≈ Wetlands 34.6,47.2 r=77 | 25.7 | |
| 30 | 做 | Uncovering the Past (299) | collect Golm Fragment ×1 | m0 (-3418.2, -1835.6, 17.0) ≈ Wetlands 35.0,46.1 r=47 | 25.7 | |
| 31 | 做 | Uncovering the Past (299) | collect Neru Fragment ×1 | m0 (-3491.8, -1750.9, 34.5) ≈ Wetlands 32.9,48.8 r=67 | 25.7 | |
| 32 | 交 | Uncovering the Past (299) | Prospector Whelgar | m0 (-3591.8, -1994.5, 117.0) ≈ Wetlands 38.8,52.4 | →25.8 | +2300xp  |
| 33 | 做 | War Banners (464) | collect Dragonmaw War Banner ×8 | m0 (-3399.8, -2312.2, 52.0) ≈ Wetlands 46.5,45.4 r=129 | 25.8 | |
| 34 | 接 | Daily Delivery (469) [L21] | Einar Stonegrip | m0 (-3233.0, -2453.8, 15.5) ≈ Wetlands 49.9,39.4 | 25.8 |  |
| 35 | 做 | Young Crocolisk Skins (484) | collect Young Crocolisk Skin ×4 | m0 (-3132.8, -2557.5, 10.2) ≈ Wetlands 52.4,35.7 r=136 | 25.8 | |
| 36 | 接 | Tramping Paws (276) [L21] | Rethiel the Greenwarden | m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4 | 25.8 |  |
| 37 | 交 | The Greenwarden (463) | Rethiel the Greenwarden | m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4 | →25.8 | +825xp  |
| 38 | 交 | A Dark Threat Looms (161) | Ashlan Stonesmirk | m0 (-2648.6, -2459.2, 80.5) ≈ Wetlands 50.0,18.2 | →25.9 | +810xp  |
| 39 | 交 | Fall of Dun Modr (472) | Longbraid the Grim | m0 (-2651.2, -2449.2, 80.1) ≈ Wetlands 49.8,18.3 | →25.9 | +1000xp  |
| 40 | 做 | Digging Through the Ooze (470) | collect Sida's Bag ×1 | m0 (-2850.2, -2233.8, 16.3) ≈ Wetlands 44.6,25.5 r=75 | 25.9 | |
| 41 | 做 | Ormer's Revenge (294) | kill Mottled Raptor ×10 | m0 (-3511.1, -1370.3, 9.6) ≈ Wetlands 23.7,49.5 r=130 | 25.9 | |
| 42 | 做 | Ormer's Revenge (294) | kill Mottled Screecher ×10 | m0 (-3599.0, -1386.6, 10.1) ≈ Wetlands 24.1,52.6 r=126 | 25.9 | |
| 43 | 交 | In Search of The Excavation Team (306) | Tarrel Rockweaver | m0 (-3586.0, -865.2, 12.9) ≈ Wetlands 11.5,52.2 | →26.0 | +490xp  |
| 44 | 交 | Young Crocolisk Skins (484) | James Halloran | m0 (-3684.2, -743.0, 10.1) ≈ Wetlands 8.5,55.7 | →26.1 | +1750xp  |
| 45 | 接 | Apprentice's Duties (471) [L26] | James Halloran | m0 (-3684.2, -743.0, 10.1) ≈ Wetlands 8.5,55.7 | 26.1 |  |
| 46 | 交 | Daily Delivery (469) | James Halloran | m0 (-3684.2, -743.0, 10.1) ≈ Wetlands 8.5,55.7 | →26.1 | +825xp  |
| 47 | 交 | War Banners (464) | Captain Stoutfist | m0 (-3732.5, -797.3, 26.8) ≈ Wetlands 9.9,57.5 | →26.2 | +2300xp  |
| 48 | 交 | Digging Through the Ooze (470) | Sida | m0 (-3746.3, -877.4, 10.1) ≈ Wetlands 11.8,58.0 | →26.3 | +2400xp  |
| 49 | 接 | Iron Coral (1708) [L29] | Klockmort Spannerspan | m0 (-4812.5, -1250.6, 502.0) ≈ Ironforge 67.9,46.1 | 26.3 | 仅 Warrior |
| 50 | 做 | Iron Coral (1708) | collect Searing Coral ×20 | m0 (-4086.3, -744.9, -12.3) ≈ Wetlands 8.6,70.3 r=80 | 26.3 | |
| 51 | 交 | Iron Coral (1708) | Klockmort Spannerspan | m0 (-4812.5, -1250.6, 502.0) ≈ Ironforge 67.9,46.1 | →26.4 | +1750xp  |
| 52 | 接 | The Algaz Gauntlet (455) [L21] | Mountaineer Rockgar | m0 (-4678.5, -2695.4, 319.6) ≈ Wetlands 55.8,91.8 | 26.4 | scripted_event (explore/escort/script) |
| 53 | 做 | The Algaz Gauntlet (455) | kill Dragonmaw Scout ×8 | m0 (-4272.8, -2409.6, 252.5) ≈ Wetlands 48.8,77.1 r=77 | 26.4 | |
| 54 | 做 | The Algaz Gauntlet (455) | kill Dragonmaw Grunt ×6 | m0 (-4265.1, -2390.7, 234.1) ≈ Wetlands 48.4,76.8 r=72 | 26.4 | |
| 55 | 做 | The Algaz Gauntlet (455) | explore areatrigger 175 ×1 | m0 (-4086.4, -2610.9, 46.0) ≈ Wetlands 53.7,70.3 r=20 | 26.4 | |
| 56 | 做 | Tramping Paws (276) | kill Mosshide Mongrel ×10 | m0 (-4107.2, -2947.3, 11.7) ≈ Wetlands 61.8,71.1 r=84 | 26.4 | |
| 57 | 做 | Tramping Paws (276) | kill Mosshide Gnoll ×15 | m0 (-4111.9, -2951.7, 12.0) ≈ Wetlands 62.0,71.3 r=78 | 26.4 | |
| 58 | 交 | Tramping Paws (276) | Rethiel the Greenwarden | m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4 | →26.5 | +1250xp  |
| 59 | 接 | Fire Taboo (277) [L23] | Rethiel the Greenwarden | m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4 | 26.5 |  |
| 60 | 做 | Fire Taboo (277) | collect Crude Flint ×9 | m0 (-3071.0, -2178.1, 10.5) ≈ Wetlands 43.2,33.5 r=114 | 26.5 | |
| 61 | 交 | Ormer's Revenge (294) | Ormer Ironbraid | m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9 | →26.6 | +1950xp  |
| 62 | 接 | Ormer's Revenge (295) [L27] | Ormer Ironbraid | m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9 | 26.6 |  |
| 63 | 做 | Ormer's Revenge (295) | kill Mottled Scytheclaw ×10 | m0 (-3473.9, -1810.3, 22.4) ≈ Wetlands 34.4,48.1 r=116 | 26.6 | |
| 64 | 做 | Ormer's Revenge (295) | kill Mottled Razormaw ×10 | m0 (-3468.2, -1785.3, 17.3) ≈ Wetlands 33.8,47.9 r=53 | 26.6 | |
| 65 | 交 | Ormer's Revenge (295) | Ormer Ironbraid | m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9 | →26.7 | +2200xp  |
| 66 | 接 | Ormer's Revenge (296) [L29] | Ormer Ironbraid | m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9 | 26.7 |  |
| 67 | 做 | Ormer's Revenge (296) | collect Sarltooth's Talon ×1 | m0 (-3567.6, -1765.0, 80.7) ≈ Wetlands 33.3,51.5 r=25 | 26.7 | |
| 68 | 交 | Ormer's Revenge (296) | Ormer Ironbraid | m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9 | →26.8 | +2950xp Warrior→Raptorbane Armor; Mage→Excavation Rod |
| 69 | 交 | Fire Taboo (277) | Rethiel the Greenwarden | m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4 | →26.9 | +1850xp  |
| 70 | 接 | Blisters on The Land (275) [L26] | Rethiel the Greenwarden | m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4 | 26.9 |  |
| 71 | 做 | Blisters on The Land (275) | kill Fen Creeper ×8 | m0 (-3204.7, -2625.0, 3.5) ≈ Wetlands 54.1,38.3 r=62 | 26.9 | |
| 72 | 交 | Blisters on The Land (275) | Rethiel the Greenwarden | m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4 | →27.1 | +2650xp Warrior→Forest Chain; Mage→Fen Keeper Robe |
| 73 | 接 | The Dark Iron War (303) [L30] | Motley Garmason | m0 (-2650.4, -2443.5, 80.2) ≈ Wetlands 49.7,18.2 | 27.1 | group/elite (suggested 0 players) |
| 74 | 做 | The Dark Iron War (303) | kill Dark Iron Dwarf ×10 | m0 (-2613.0, -2381.8, 80.2) ≈ Wetlands 48.2,16.9 r=33 | 27.1 | |
| 75 | 做 | The Dark Iron War (303) | kill Dark Iron Saboteur ×5 | m0 (-2609.2, -2352.2, 84.3) ≈ Wetlands 47.5,16.7 r=46 | 27.1 | |
| 76 | 做 | The Dark Iron War (303) | kill Dark Iron Demolitionist ×5 | m0 (-2620.4, -2330.9, 77.1) ≈ Wetlands 46.9,17.1 r=62 | 27.1 | |
| 77 | 做 | The Dark Iron War (303) | kill Dark Iron Tunneler ×5 | m0 (-2613.9, -2324.0, 82.3) ≈ Wetlands 46.8,16.9 r=51 | 27.1 | |
| 78 | 交 | The Dark Iron War (303) | Motley Garmason | m0 (-2650.4, -2443.5, 80.2) ≈ Wetlands 49.7,18.2 | →27.2 | +2450xp  |
| 79 | 做 | Apprentice's Duties (471) | collect Giant Crocolisk Skin ×6 | m0 (-2864.3, -1128.1, 8.8) ≈ Wetlands 17.9,26.0 r=101 | 27.2 | |
| 80 | 交 | Apprentice's Duties (471) | James Halloran | m0 (-3684.2, -743.0, 10.1) ≈ Wetlands 8.5,55.7 | →27.3 | +2100xp Warrior→Malleable Chain Leggings; Mage→Resilient Poncho |
| 81 | 交 | The Algaz Gauntlet (455) | Valstag Ironjaw | m0 (-3716.1, -807.1, 10.1) ≈ Wetlands 10.1,56.9 | →27.3 | +1000xp  |
| 82 | 接 | Klockmort's Creation (1709) [L30] | Klockmort Spannerspan | m0 (-4812.5, -1250.6, 502.0) ≈ Ironforge 67.9,46.1 | 27.3 | 仅 Warrior |
| 83 | 交 | Klockmort's Creation (1709) | Klockmort Spannerspan | m0 (-4812.5, -1250.6, 502.0) ≈ Ironforge 67.9,46.1 | →27.5 | +3050xp  |
| 84 | **刷怪** | — | Dragonmaw Raider (L26-27) | m0 (-3387.6, -2266.3, 51.9) ≈ Wetlands 45.4,45.0 r=131 | 27.5 | 刷到 28 级再继续（任务不够时的补充） |
| 85 | 接 | The Thandol Span (631) [L31] | Rhag Garmason | m0 (-2650.7, -2453.3, 80.2) ≈ Wetlands 49.9,18.2 | 28.0 | group/elite (suggested 0 players) |
| 86 | 接 | MacKreel's Moonshine (647) [L30] | Foggy MacKreel | m0 (-2356.7, -2423.4, 74.9) ≈ Wetlands 49.2,7.6 | 28.0 | timed 900s |
| 87 | 交 | The Thandol Span (631) | Ebenezer Rustlocke's Corpse | m0 (-2367.1, -2510.3, 75.3) ≈ Wetlands 51.3,8.0 | →28.1 | +2500xp  |
| 88 | 接 | The Thandol Span (632) [L31] | Ebenezer Rustlocke's Corpse | m0 (-2367.1, -2510.3, 75.3) ≈ Wetlands 51.3,8.0 | 28.1 |  |
| 89 | 交 | The Thandol Span (632) | Rhag Garmason | m0 (-2650.7, -2453.3, 80.2) ≈ Wetlands 49.9,18.2 | →28.2 | +2500xp  |
| 90 | 接 | The Thandol Span (633) [L31] | Rhag Garmason | m0 (-2650.7, -2453.3, 80.2) ≈ Wetlands 49.9,18.2 | 28.2 |  |
| 91 | 做 | The Thandol Span (633) | object Cache of Explosives ×1 | m0 (-2246.4, -2623.2, 77.7) ≈ Wetlands 54.0,3.6 r=25 | 28.2 | |
| 92 | 交 | The Thandol Span (633) | Rhag Garmason | m0 (-2650.7, -2453.3, 80.2) ≈ Wetlands 49.9,18.2 | →28.3 | +2500xp Warrior→Swampland Trousers; Mage→Swampland Trousers |
| 93 | 接 | Plea To The Alliance (634) [L31] | Rhag Garmason | m0 (-2650.7, -2453.3, 80.2) ≈ Wetlands 49.9,18.2 | 28.3 |  |
| 94 | 接 | Nek'rosh's Gambit (465) [L31] | Captain Stoutfist | m0 (-3732.5, -797.3, 26.8) ≈ Wetlands 9.9,57.5 | 28.3 |  |
| 95 | 交 | Nek'rosh's Gambit (465) | Dragonmaw Catapult | m0 (-3443.7, -2352.2, 51.9) ≈ Wetlands 47.5,47.0 | →28.4 | +1900xp  |

### 任务详情

#### [1132] Fiora Longears（等级 20，最低 18）
- 给予：Red Jack Flint m0 (-3745.6, -801.5, 11.6) ≈ Wetlands 10.0,58.0
- 交付：Fiora Longears m1 (-3613.4, -4463.9, 13.6) ≈ Dustwallow Marsh 66.5,45.1
- 任务链：前置 无，后续 1133 (Journey to Astranaar)
- 目标原文：*Speak with Fiora Longears on the docks at Theramore in Dustwallow Marsh.*
  - talk **Fiora Longears** ×1 @ m1 (-3613.4, -4463.9, 13.6) ≈ Dustwallow Marsh 66.5,45.1 r=5
- 满经验 775 xp

#### [473] Report to Captain Stoutfist（等级 28，最低 23）
- 给予：Valstag Ironjaw m0 (-3716.1, -807.1, 10.1) ≈ Wetlands 10.1,56.9
- 交付：Captain Stoutfist m0 (-3732.5, -797.3, 26.8) ≈ Wetlands 9.9,57.5
- 任务链：前置 无，后续 464 (War Banners)
- 目标原文：*Speak with Captain Stoutfist.*
  - talk **Captain Stoutfist** ×1 @ m0 (-3732.5, -797.3, 26.8) ≈ Wetlands 9.9,57.5 r=5
- 满经验 230 xp

#### [464] War Banners（等级 28，最低 23）
- 给予：Captain Stoutfist m0 (-3732.5, -797.3, 26.8) ≈ Wetlands 9.9,57.5
- 交付：Captain Stoutfist m0 (-3732.5, -797.3, 26.8) ≈ Wetlands 9.9,57.5
- 任务链：前置 473 (Report to Captain Stoutfist)，后续 465 (Nek'rosh's Gambit)
- 目标原文：*Bring 8 Dragonmaw War Banners to Captain Stoutfist.*
  - collect **Dragonmaw War Banner** ×8 @ m0 (-3399.8, -2312.2, 52.0) ≈ Wetlands 46.5,45.4 r=129；来源：Dragonmaw Swamprunner(80%), Dragonmaw Raider(80%), Dragonmaw Bonewarder(80%), Dragonmaw Centurion(80%)
- 奖励金钱：2000c；满经验 2300 xp

#### [472] Fall of Dun Modr（等级 25，最低 25）
- 给予：Harlo Barnaby m0 (-3688.6, -838.1, 11.2) ≈ Wetlands 10.8,55.9
- 交付：Longbraid the Grim m0 (-2651.2, -2449.2, 80.1) ≈ Wetlands 49.8,18.3
- 目标原文：*Search for Longbraid near the town of Dun Modr.*
  - talk **Longbraid the Grim** ×1 @ m0 (-2651.2, -2449.2, 80.1) ≈ Wetlands 49.8,18.3 r=5
- 满经验 1000 xp

#### [470] Digging Through the Ooze（等级 24，最低 19）
- 给予：Sida m0 (-3746.3, -877.4, 10.1) ≈ Wetlands 11.8,58.0
- 交付：Sida m0 (-3746.3, -877.4, 10.1) ≈ Wetlands 11.8,58.0
- 目标原文：*One of the oozes at Ironbeard's Tomb has Sida's bag, retrieve it and bring it back to her in Menethil Harbor.*
  - collect **Sida's Bag** ×1 @ m0 (-2850.2, -2233.8, 16.3) ≈ Wetlands 44.6,25.5 r=75；来源：Black Ooze(15%), Monstrous Ooze(15%), Crimson Ooze(15%)
- 奖励金钱：3500c；满经验 2400 xp

#### [288] The Third Fleet（等级 27，最低 22）
- 给予：First Mate Fitzsimmons m0 (-3791.9, -840.3, 10.0) ≈ Wetlands 10.9,59.6
- 交付：First Mate Fitzsimmons m0 (-3791.9, -840.3, 10.0) ≈ Wetlands 10.9,59.6
- 任务链：前置 无，后续 289 (The Cursed Crew)
- 目标原文：*Buy First Mate Fitzsimmons a Flagon of Mead.*
  - collect **Flagon of Mead** ×1 @ m1 (-4082.7, -2402.4, 125.4) ≈ Dustwallow Marsh 27.2,58.6 r=25；来源：Malgin Barleybrew(75%)
- 满经验 220 xp

#### [463] The Greenwarden（等级 21，最低 20）
- 给予：First Mate Fitzsimmons m0 (-3791.9, -840.3, 10.0) ≈ Wetlands 10.9,59.6
- 交付：Rethiel the Greenwarden m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4
- 任务链：前置 无，后续 276 (Tramping Paws)
- 目标原文：*Find the Greenwarden.*
  - talk **Rethiel the Greenwarden** ×1 @ m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4 r=5
- 满经验 825 xp

#### [279] Claws from the Deep（等级 22，最低 20）
- 给予：Karl Boran m0 (-3762.4, -733.7, 8.0) ≈ Wetlands 8.3,58.6
- 交付：Karl Boran m0 (-3762.4, -733.7, 8.0) ≈ Wetlands 8.3,58.6
- 任务链：前置 无，后续 281 (Reclaiming Goods)
- 目标原文：*Kill 12 Bluegill Murlocs.  Slay Gobbler and take his head.  Bring Gobbler's Head to Karl Boran in Menethil Harbor.*
  - kill **Bluegill Murloc** ×12 @ m0 (-3255.5, -978.8, 6.4) ≈ Wetlands 14.2,40.2 r=90
  - collect **Gobbler's Head** ×1 @ m0 (-3245.9, -1136.7, 9.2) ≈ Wetlands 18.1,39.8 r=25；来源：Gobbler(100%)
- 奖励金钱：1400c；满经验 1750 xp

#### [484] Young Crocolisk Skins（等级 22，最低 18）
- 给予：James Halloran m0 (-3684.2, -743.0, 10.1) ≈ Wetlands 8.5,55.7
- 交付：James Halloran m0 (-3684.2, -743.0, 10.1) ≈ Wetlands 8.5,55.7
- 任务链：前置 无，后续 471 (Apprentice's Duties)
- 目标原文：*Obtain 4 Young Crocolisk Skins for James Halloran in Menethil Harbor.*
  - collect **Young Crocolisk Skin** ×4 @ m0 (-3132.8, -2557.5, 10.2) ≈ Wetlands 52.4,35.7 r=136；来源：Young Wetlands Crocolisk(30%)
- 奖励金钱：1400c；满经验 1750 xp

#### [305] In Search of The Excavation Team（等级 24，最低 21）
- 给予：Tarrel Rockweaver m0 (-3586.0, -865.2, 12.9) ≈ Wetlands 11.5,52.2
- 交付：Merrin Rockweaver m0 (-3590.5, -1998.6, 117.0) ≈ Wetlands 38.9,52.3
- 任务链：前置 无，后续 306 (In Search of The Excavation Team)
- 目标原文：*Tarrel Rockweaver wants you to travel to the Excavation Site and contact Merrin Rockweaver.*
  - talk **Merrin Rockweaver** ×1 @ m0 (-3590.5, -1998.6, 117.0) ≈ Wetlands 38.9,52.3 r=5
- 满经验 975 xp

#### [281] Reclaiming Goods（等级 25，最低 20）
- 给予：Karl Boran m0 (-3762.4, -733.7, 8.0) ≈ Wetlands 8.3,58.6
- 交付：Damaged Crate m0 (-3288.3, -948.7, 8.9) ≈ Wetlands 13.5,41.4
- 任务链：前置 279 (Claws from the Deep)，后续 284 (The Search Continues)
- 目标原文：*Search the crates and barrels at the coastal Murloc camps.*
  - talk **Damaged Crate** ×1 @ m0 (-3288.3, -948.7, 8.9) ≈ Wetlands 13.5,41.4 r=5
- 满经验 500 xp

#### [284] The Search Continues（等级 25，最低 20）
- 给予：Damaged Crate m0 (-3288.3, -948.7, 8.9) ≈ Wetlands 13.5,41.4
- 交付：Sealed Barrel m0 (-3201.4, -952.2, 8.4) ≈ Wetlands 13.6,38.2
- 任务链：前置 281 (Reclaiming Goods)，后续 285 (Search More Hovels)
- 目标原文：*Search for the Menethil Statuette.*
  - talk **Sealed Barrel** ×1 @ m0 (-3201.4, -952.2, 8.4) ≈ Wetlands 13.6,38.2 r=5
- 满经验 500 xp

#### [285] Search More Hovels（等级 25，最低 20）
- 给予：Sealed Barrel m0 (-3201.4, -952.2, 8.4) ≈ Wetlands 13.6,38.2
- 交付：Half-buried Barrel m0 (-3107.4, -966.2, 7.9) ≈ Wetlands 13.9,34.8
- 任务链：前置 284 (The Search Continues)，后续 286 (Return the Statuette)
- 目标原文：*Continue searching the Murloc hovels for the Menethil Statuette.*
  - talk **Half-buried Barrel** ×1 @ m0 (-3107.4, -966.2, 7.9) ≈ Wetlands 13.9,34.8 r=5
- 满经验 1000 xp

#### [286] Return the Statuette（等级 25，最低 20）
- 给予：Half-buried Barrel m0 (-3107.4, -966.2, 7.9) ≈ Wetlands 13.9,34.8
- 交付：Karl Boran m0 (-3762.4, -733.7, 8.0) ≈ Wetlands 8.3,58.6
- 任务链：前置 285 (Search More Hovels)，后续 无
- 目标原文：*Bring Karl Boran the Menethil Statuette.*
  - deliver **Menethil Statuette** ×1 @ — r=None
- 奖励选择：Warrior → Icicle Rod；Mage → Icicle Rod
- 满经验 1500 xp

#### [294] Ormer's Revenge（等级 24，最低 22）
- 给予：Ormer Ironbraid m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9
- 交付：Ormer Ironbraid m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9
- 任务链：前置 无，后续 295 (Ormer's Revenge)
- 目标原文：*Ormer Ironbraid at the Whelgar Excavation Site wants you to kill 10 Mottled Screechers and 10 Mottled Raptors.*
  - kill **Mottled Raptor** ×10 @ m0 (-3511.1, -1370.3, 9.6) ≈ Wetlands 23.7,49.5 r=130
  - kill **Mottled Screecher** ×10 @ m0 (-3599.0, -1386.6, 10.1) ≈ Wetlands 24.1,52.6 r=126
- 奖励金钱：1700c；满经验 1950 xp

#### [299] Uncovering the Past（等级 28，最低 25）
- 给予：Prospector Whelgar m0 (-3591.8, -1994.5, 117.0) ≈ Wetlands 38.8,52.4
- 交付：Prospector Whelgar m0 (-3591.8, -1994.5, 117.0) ≈ Wetlands 38.8,52.4
- 目标原文：*Prospector Whelgar wants you to scour the excavation site in search of the 4 missing tablet fragments: Ados, Modr, Golm and Neru.*
  - collect **Ados Fragment** ×1 @ m0 (-3502.5, -1815.7, 23.9) ≈ Wetlands 34.5,49.1 r=73；来源：Ancient Relic(100%)
  - collect **Modr Fragment** ×1 @ m0 (-3450.2, -1821.0, 17.9) ≈ Wetlands 34.6,47.2 r=77；来源：Ancient Relic(100%)
  - collect **Golm Fragment** ×1 @ m0 (-3418.2, -1835.6, 17.0) ≈ Wetlands 35.0,46.1 r=47；来源：Ancient Relic(100%)
  - collect **Neru Fragment** ×1 @ m0 (-3491.8, -1750.9, 34.5) ≈ Wetlands 32.9,48.8 r=67；来源：Loose Soil(100%)
- 奖励金钱：2500c；满经验 2300 xp

#### [306] In Search of The Excavation Team（等级 24，最低 21）
- 给予：Merrin Rockweaver m0 (-3590.5, -1998.6, 117.0) ≈ Wetlands 38.9,52.3
- 交付：Tarrel Rockweaver m0 (-3586.0, -865.2, 12.9) ≈ Wetlands 11.5,52.2
- 任务链：前置 305 (In Search of The Excavation Team)，后续 无
- 目标原文：*Return to Tarrel Rockweaver with Merrin's note.*
  - deliver **Merrin's Letter** ×1 @ — r=None
- 满经验 490 xp

#### [469] Daily Delivery（等级 21，最低 18）
- 给予：Einar Stonegrip m0 (-3233.0, -2453.8, 15.5) ≈ Wetlands 49.9,39.4
- 交付：James Halloran m0 (-3684.2, -743.0, 10.1) ≈ Wetlands 8.5,55.7
- 目标原文：*Deliver the Bundle of Crocolisk Skins to James Halloran, the tanner, in Menethil Harbor.*
  - deliver **Bundle of Crocolisk Skins** ×1 @ — r=None
- 奖励金钱：700c；满经验 825 xp

#### [276] Tramping Paws（等级 21，最低 20）
- 给予：Rethiel the Greenwarden m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4
- 交付：Rethiel the Greenwarden m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4
- 任务链：前置 无，后续 277 (Fire Taboo)
- 目标原文：*Kill 15 Mosshide Gnolls and 10 Mosshide Mongrels, then return to Rethiel the Greenwarden in the Wetlands.*
  - kill **Mosshide Gnoll** ×15 @ m0 (-4111.9, -2951.7, 12.0) ≈ Wetlands 62.0,71.3 r=78
  - kill **Mosshide Mongrel** ×10 @ m0 (-4107.2, -2947.3, 11.7) ≈ Wetlands 61.8,71.1 r=84
- 满经验 1250 xp

#### [471] Apprentice's Duties（等级 26，最低 18）
- 给予：James Halloran m0 (-3684.2, -743.0, 10.1) ≈ Wetlands 8.5,55.7
- 交付：James Halloran m0 (-3684.2, -743.0, 10.1) ≈ Wetlands 8.5,55.7
- 任务链：前置 484 (Young Crocolisk Skins)，后续 无
- 目标原文：*Collect 6 Giant Crocolisk Skins and bring them to James Halloran in Menethil Harbor.*
  - collect **Giant Crocolisk Skin** ×6 @ m0 (-2864.3, -1128.1, 8.8) ≈ Wetlands 17.9,26.0 r=101；来源：Giant Wetlands Crocolisk(80%)
- 奖励选择：Warrior → Malleable Chain Leggings；Mage → Resilient Poncho
- 满经验 2100 xp

#### [1708] Iron Coral（等级 29，最低 20）
- 给予：Klockmort Spannerspan m0 (-4812.5, -1250.6, 502.0) ≈ Ironforge 67.9,46.1
- 交付：Klockmort Spannerspan m0 (-4812.5, -1250.6, 502.0) ≈ Ironforge 67.9,46.1
- 目标原文：*Bring 20 loads of Searing Coral to Klockmort Spannerspan in Ironforge.*
  - collect **Searing Coral** ×20 @ m0 (-4086.3, -744.9, -12.3) ≈ Wetlands 8.6,70.3 r=80；来源：Iron Coral(100%)
- 满经验 1750 xp

#### [455] The Algaz Gauntlet（等级 21，最低 19）
- 给予：Mountaineer Rockgar m0 (-4678.5, -2695.4, 319.6) ≈ Wetlands 55.8,91.8
- 交付：Valstag Ironjaw m0 (-3716.1, -807.1, 10.1) ≈ Wetlands 10.1,56.9
- 目标原文：*Traverse Dun Algaz.  Kill 8 Dragonmaw Scouts and 6 Dragonmaw Grunts.  Report to Valstag Ironjaw in Menethil Harbor.*
  - kill **Dragonmaw Scout** ×8 @ m0 (-4272.8, -2409.6, 252.5) ≈ Wetlands 48.8,77.1 r=77
  - kill **Dragonmaw Grunt** ×6 @ m0 (-4265.1, -2390.7, 234.1) ≈ Wetlands 48.4,76.8 r=72
  - explore **areatrigger 175** ×1 @ m0 (-4086.4, -2610.9, 46.0) ≈ Wetlands 53.7,70.3 r=20
- 奖励金钱：1000c；满经验 1250 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [277] Fire Taboo（等级 23，最低 20）
- 给予：Rethiel the Greenwarden m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4
- 交付：Rethiel the Greenwarden m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4
- 任务链：前置 276 (Tramping Paws)，后续 275 (Blisters on The Land)
- 目标原文：*Bring Rethiel the Greenwarden 9 Crude Flints.*
  - collect **Crude Flint** ×9 @ m0 (-3071.0, -2178.1, 10.5) ≈ Wetlands 43.2,33.5 r=114；来源：Mosshide Trapper(80%), Mosshide Fenrunner(80%), Mosshide Mistweaver(80%), Mosshide Brute(80%)
- 满经验 1850 xp

#### [295] Ormer's Revenge（等级 27，最低 22）
- 给予：Ormer Ironbraid m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9
- 交付：Ormer Ironbraid m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9
- 任务链：前置 294 (Ormer's Revenge)，后续 296 (Ormer's Revenge)
- 目标原文：*Ormer Ironbraid wants you to kill 10 Mottled Scytheclaw raptors and 10 Mottled Razormaw raptors then return to him at the Whelgar Excavation Site.*
  - kill **Mottled Scytheclaw** ×10 @ m0 (-3473.9, -1810.3, 22.4) ≈ Wetlands 34.4,48.1 r=116
  - kill **Mottled Razormaw** ×10 @ m0 (-3468.2, -1785.3, 17.3) ≈ Wetlands 33.8,47.9 r=53
- 奖励金钱：2200c；满经验 2200 xp

#### [296] Ormer's Revenge（等级 29，最低 22）
- 给予：Ormer Ironbraid m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9
- 交付：Ormer Ironbraid m0 (-3550.6, -1968.4, 114.9) ≈ Wetlands 38.2,50.9
- 任务链：前置 295 (Ormer's Revenge)，后续 无
- 目标原文：*Ormer Ironbraid at the Whelgar Excavation Site wants you to kill Sarltooth and return to him with one of his talons once the task is fulfilled.*
  - collect **Sarltooth's Talon** ×1 @ m0 (-3567.6, -1765.0, 80.7) ≈ Wetlands 33.3,51.5 r=25；来源：Sarltooth(100%)
- 奖励选择：Warrior → Raptorbane Armor；Mage → Excavation Rod
- 满经验 2950 xp

#### [275] Blisters on The Land（等级 26，最低 20）
- 给予：Rethiel the Greenwarden m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4
- 交付：Rethiel the Greenwarden m0 (-3261.5, -2720.7, 9.5) ≈ Wetlands 56.4,40.4
- 任务链：前置 277 (Fire Taboo)，后续 无
- 目标原文：*Kill 8 Fen Creepers, then return to Rethiel the Greenwarden in the Wetlands.*
  - kill **Fen Creeper** ×8 @ m0 (-3204.7, -2625.0, 3.5) ≈ Wetlands 54.1,38.3 r=62
- 奖励选择：Warrior → Forest Chain；Mage → Fen Keeper Robe
- 满经验 2650 xp

#### [303] The Dark Iron War（等级 30，最低 25）
- 给予：Motley Garmason m0 (-2650.4, -2443.5, 80.2) ≈ Wetlands 49.7,18.2
- 交付：Motley Garmason m0 (-2650.4, -2443.5, 80.2) ≈ Wetlands 49.7,18.2
- 目标原文：*Motley Garmason at Dun Modr wants you to kill 10 Dark Iron Dwarves,  5 Dark Iron Tunnelers, 5 Dark Iron Saboteurs and 5 Dark Iron Demolitionists.*
  - kill **Dark Iron Dwarf** ×10 @ m0 (-2613.0, -2381.8, 80.2) ≈ Wetlands 48.2,16.9 r=33
  - kill **Dark Iron Tunneler** ×5 @ m0 (-2613.9, -2324.0, 82.3) ≈ Wetlands 46.8,16.9 r=51
  - kill **Dark Iron Saboteur** ×5 @ m0 (-2609.2, -2352.2, 84.3) ≈ Wetlands 47.5,16.7 r=46
  - kill **Dark Iron Demolitionist** ×5 @ m0 (-2620.4, -2330.9, 77.1) ≈ Wetlands 46.9,17.1 r=62
- 奖励金钱：2500c；满经验 2450 xp
- ⚠ 标记：group/elite (suggested 0 players)

#### [1709] Klockmort's Creation（等级 30，最低 20）
- 给予：Klockmort Spannerspan m0 (-4812.5, -1250.6, 502.0) ≈ Ironforge 67.9,46.1
- 交付：Klockmort Spannerspan m0 (-4812.5, -1250.6, 502.0) ≈ Ironforge 67.9,46.1
- 任务链：前置 1708 (Iron Coral)，后续 无
  - talk **Klockmort Spannerspan** ×1 @ m0 (-4812.5, -1250.6, 502.0) ≈ Ironforge 67.9,46.1 r=5
- 满经验 3050 xp

#### [631] The Thandol Span（等级 31，最低 28）
- 给予：Rhag Garmason m0 (-2650.7, -2453.3, 80.2) ≈ Wetlands 49.9,18.2
- 交付：Ebenezer Rustlocke's Corpse m0 (-2367.1, -2510.3, 75.3) ≈ Wetlands 51.3,8.0
- 任务链：前置 无，后续 632 (The Thandol Span)
- 目标原文：*Rhag Garmason wants you to locate Ol' Rustlocke.*
  - talk **Ebenezer Rustlocke's Corpse** ×1 @ m0 (-2367.1, -2510.3, 75.3) ≈ Wetlands 51.3,8.0 r=5
- 满经验 2500 xp
- ⚠ 标记：group/elite (suggested 0 players)

#### [647] MacKreel's Moonshine（等级 30，最低 28）
- 给予：Foggy MacKreel m0 (-2356.7, -2423.4, 74.9) ≈ Wetlands 49.2,7.6
- 交付：Brewmeister Bilger m0 (-853.0, -601.6, 4.5) ≈ Hillsbrad Foothills 52.1,58.7
- 目标原文：*Take MacKreel's Moonshine to Brewmeister Bilger in Southshore.*
  - deliver **MacKreel's Moonshine** ×1 @ — r=None
- 奖励金钱：5500c；满经验 3050 xp
- ⚠ 标记：timed 900s

#### [632] The Thandol Span（等级 31，最低 28）
- 给予：Ebenezer Rustlocke's Corpse m0 (-2367.1, -2510.3, 75.3) ≈ Wetlands 51.3,8.0
- 交付：Rhag Garmason m0 (-2650.7, -2453.3, 80.2) ≈ Wetlands 49.9,18.2
- 任务链：前置 631 (The Thandol Span)，后续 633 (The Thandol Span)
- 目标原文：*Report back to Rhag Garmason and show him the parchment you found on Rustlocke's corpse.*
  - deliver **Deepfury's Orders** ×1 @ — r=None
- 满经验 2500 xp

#### [633] The Thandol Span（等级 31，最低 28）
- 给予：Rhag Garmason m0 (-2650.7, -2453.3, 80.2) ≈ Wetlands 49.9,18.2
- 交付：Rhag Garmason m0 (-2650.7, -2453.3, 80.2) ≈ Wetlands 49.9,18.2
- 任务链：前置 632 (The Thandol Span)，后续 634 (Plea To The Alliance)
- 目标原文：*Destroy the cache of explosives.*
  - object **Cache of Explosives** ×1 @ m0 (-2246.4, -2623.2, 77.7) ≈ Wetlands 54.0,3.6 r=25
- 奖励选择：Warrior → Swampland Trousers；Mage → Swampland Trousers
- 满经验 2500 xp

#### [634] Plea To The Alliance（等级 31，最低 28）
- 给予：Rhag Garmason m0 (-2650.7, -2453.3, 80.2) ≈ Wetlands 49.9,18.2
- 交付：Captain Nials m0 (-1274.7, -2516.6, 21.5) ≈ Arathi Highlands 45.8,47.6
- 任务链：前置 633 (The Thandol Span)，后续 无
- 目标原文：*Seek out Captain Nials at Refuge Pointe.*
  - talk **Captain Nials** ×1 @ m0 (-1274.7, -2516.6, 21.5) ≈ Arathi Highlands 45.8,47.6 r=5
- 满经验 1250 xp

#### [465] Nek'rosh's Gambit（等级 31，最低 23）
- 给予：Captain Stoutfist m0 (-3732.5, -797.3, 26.8) ≈ Wetlands 9.9,57.5
- 交付：Dragonmaw Catapult m0 (-3443.7, -2352.2, 51.9) ≈ Wetlands 47.5,47.0
- 任务链：前置 464 (War Banners)，后续 474 (Defeat Nek'rosh)
- 目标原文：*Destroy the Dragonmaw catapults.*
  - deliver **Dwarven Tinder** ×1 @ — r=None
- 满经验 1900 xp

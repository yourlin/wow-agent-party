# Party B 任务路线：Duskwood
成员：Dwarf Warrior、Gnome Mage
> 本文件由 cmangos classic-db（1.12.1）自动生成的路线 + 人工说明组成。所有坐标是**服务器世界坐标**（map, x, y, z），可直接给 bot 寻路；后面的 `≈ Zone px,py` 是换算出的地图百分比，方便人类对照 wowhead/Questie。`est_level` 是模拟估算（假设任务经验约占总经验55%，其余来自顺路杀怪），bot 应以真实等级为准：**任务等级 > 当前等级+3（两人队）/ +4（三人队）就先跳过**。

## B7 — Duskwood（任务等级窗口 20-30，目标等级 31）
**枢纽**：Lord Ello Ebonlocke。模拟结束时预计等级 ≈ 31.0，完成任务累计 214 个。

**区域说明 / 危险区域**：Darkshire（夜色镇）枢纽，飞行点 Felicia Maline (-10513.8,-1258.8)，旅店 Innkeeper Trelayne。危险：**Stitches**（35级精英缝合怪，会从 Raven Hill 沿路巡逻到 Darkshire）；**Mor'Ladim**（35精英，Raven Hill 墓地）；Morbent Fel（Tranquil Gardens 墓地）；Naraxis（精英蜘蛛）；东边 Deadwind Pass（50+）。夜里很暗，按坐标走。

**Darkshire 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Felicia Maline | Gryphon Master flight_master | m0 (-10513.8, -1258.8, 41.5) |
| Innkeeper Trelayne | Innkeeper innkeeper,vendor | m0 (-10516, -1161.2, 28.1) |
| Avette Fellwood | Bowyer repair,vendor | m0 (-10516.2, -1138.5, 26.3) |
| Gavin Gnarltree | Weaponsmith repair,vendor | m0 (-10617.3, -1153.9, 27.1) |
| Morg Gnarltree | Armorer repair,vendor | m0 (-10596.6, -1163.8, 30.1) |
| Alyssa Eva | Reagent Vendor vendor | m0 (-10531.5, -1226.2, 28.6) |
| Barkeep Hann | Bartender vendor | m0 (-10509.6, -1155.5, 28.1) |
| Malissa | Poison Supplier vendor | m0 (-10514.6, -1311.5, 40.3) |

### 步骤（按顺序执行）

| # | 动作 | 任务 (id) | NPC / 目标 | 世界坐标 | 估计等级 | 备注 |
|---|---|---|---|---|---|---|
| 1 | **前往** | — | Duskwood（Lord Ello Ebonlocke） | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | 28.4 | Fly Menethil -> Ironforge, Deeprun Tram -> Stormwind, fly Stormwind -> Darkshire (needs FP discovered by walking once: Elwynn -> Duskwood road). |
| 2 | 接 | The Night Watch (56) [L24] | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | 28.4 |  |
| 3 | 接 | Deliveries to Sven (164) [L23] | Elaine Carevin | m0 (-10594.1, -1200.9, 28.5) ≈ Duskwood 75.3,48.7 | 28.4 |  |
| 4 | 接 | The Hermit (165) [L25] | Elaine Carevin | m0 (-10594.1, -1200.9, 28.5) ≈ Duskwood 75.3,48.7 | 28.4 |  |
| 5 | 接 | Worgen in the Woods (173) [L28] | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | 28.4 |  |
| 6 | 接 | The Legend of Stalvan (66) [L28] | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | 28.4 |  |
| 7 | 接 | The Totem of Infliction (101) [L25] | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | 28.4 |  |
| 8 | 接 | Seasoned Wolf Kabobs (90) [L25] | Chef Grual | m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5 | 28.4 |  |
| 9 | 交 | The Legend of Stalvan (66) | Clerk Daltry | m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9 | →28.4 | +230xp  |
| 10 | 接 | The Legend of Stalvan (67) [L28] | Clerk Daltry | m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9 | 28.4 |  |
| 11 | 接 | Look To The Stars (174) [L25] | Viktori Prism'Antras | m0 (-10581.1, -1321.3, 50.4) ≈ Duskwood 79.8,48.0 | 28.4 |  |
| 12 | 做 | The Totem of Infliction (101) | collect Skeleton Finger ×10 | m0 (-10957.0, -1315.6, 52.6) ≈ Duskwood 79.6,68.9 r=105 | 28.4 | |
| 13 | 做 | The Night Watch (56) | kill Skeletal Warrior ×8 | m0 (-10986.3, -1307.9, 53.0) ≈ Duskwood 79.3,70.5 r=72 | 28.4 | |
| 14 | 做 | The Night Watch (56) | kill Skeletal Mage ×6 | m0 (-10995.9, -1314.0, 52.8) ≈ Duskwood 79.5,71.1 r=70 | 28.4 | |
| 15 | 交 | The Night Watch (56) | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | →28.5 | +1450xp  |
| 16 | 接 | The Night Watch (57) [L26] | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | 28.5 |  |
| 17 | 做 | The Night Watch (57) | kill Skeletal Horror ×15 | m0 (-10782.4, -1343.0, 38.4) ≈ Duskwood 80.6,59.2 r=53 | 28.5 | |
| 18 | 做 | Worgen in the Woods (173) | kill Nightbane Shadow Weaver ×6 | m0 (-10982.1, -906.8, 65.9) ≈ Duskwood 64.4,70.3 r=87 | 28.5 | |
| 19 | 接 | Eight-Legged Menaces (245) [L21] | Watcher Dodds | m0 (-10923.2, -384.9, 39.4) ≈ Duskwood 45.1,67.0 | 28.5 |  |
| 20 | 做 | The Totem of Infliction (101) | collect Vial of Spider Venom ×5 | m0 (-10647.5, -17.5, 31.9) ≈ Duskwood 31.5,51.7 r=143 | 28.5 | |
| 21 | 接 | Supplies from Darkshire (148) [L24] | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | 28.5 |  |
| 22 | 交 | The Hermit (165) | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | →28.5 | +1000xp  |
| 23 | 做 | The Totem of Infliction (101) | collect Ghoul Fang ×10 | m0 (-10308.2, 205.5, 34.2) ≈ Duskwood 23.3,32.9 r=111 | 28.5 | |
| 24 | 做 | The Night Watch (57) | kill Skeletal Fiend ×15 | m0 (-10513.1, 295.1, 28.5) ≈ Duskwood 19.9,44.2 r=104 | 28.5 | |
| 25 | 接 | Sven's Revenge (95) [L25] | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | 28.5 |  |
| 26 | 交 | Deliveries to Sven (164) | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | →28.6 | +925xp  |
| 27 | 接 | Wolves at Our Heels (226) [L21] | Lars | m0 (-10314.2, 625.0, 26.6) ≈ Duskwood 7.7,33.2 | 28.6 |  |
| 28 | 做 | Wolves at Our Heels (226) | kill Rabid Dire Wolf ×8 | m0 (-10227.8, 373.6, 43.4) ≈ Duskwood 17.0,28.4 r=127 | 28.6 | |
| 29 | 做 | Wolves at Our Heels (226) | kill Starving Dire Wolf ×12 | m0 (-10155.2, -38.6, 26.8) ≈ Duskwood 32.3,24.4 r=130 | 28.6 | |
| 30 | 做 | Seasoned Wolf Kabobs (90) | collect Lean Wolf Flank ×10 | m0 (-10146.4, -121.6, 30.3) ≈ Duskwood 35.4,23.9 r=132 | 28.6 | |
| 31 | 交 | Wolves at Our Heels (226) | Lars | m0 (-10314.2, 625.0, 26.6) ≈ Duskwood 7.7,33.2 | →28.6 | +750xp  |
| 32 | 做 | Eight-Legged Menaces (245) | kill Pygmy Venom Web Spider ×15 | m0 (-10728.1, 553.5, 34.1) ≈ Duskwood 10.4,56.2 r=120 | 28.6 | |
| 33 | 交 | Eight-Legged Menaces (245) | Watcher Dodds | m0 (-10923.2, -384.9, 39.4) ≈ Duskwood 45.1,67.0 | →28.6 | +750xp  |
| 34 | 交 | Sven's Revenge (95) | Mound of loose dirt | m0 (-11115.5, -512.7, 32.6) ≈ Duskwood 49.9,77.7 | →28.7 | +1000xp  |
| 35 | 接 | Sven's Camp (230) [L25] | Mound of loose dirt | m0 (-11115.5, -512.7, 32.6) ≈ Duskwood 49.9,77.7 | 28.7 |  |
| 36 | 交 | The Night Watch (57) | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | →28.8 | +2100xp  |
| 37 | 接 | The Night Watch (58) [L30] | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | 28.8 |  |
| 38 | 交 | Worgen in the Woods (173) | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | →28.8 | +1150xp  |
| 39 | 接 | Worgen in the Woods (221) [L29] | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | 28.8 |  |
| 40 | 交 | The Totem of Infliction (101) | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | →28.9 | +2550xp  |
| 41 | 交 | Supplies from Darkshire (148) | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | →29.0 | +490xp  |
| 42 | 接 | Ghost Hair Thread (149) [L24] | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | 29.0 |  |
| 43 | 交 | Ghost Hair Thread (149) | Blind Mary | m0 (-10780.2, -1380.3, 39.7) ≈ Duskwood 82.0,59.1 | →29.0 | +490xp  |
| 44 | 接 | Return the Comb (154) [L24] | Blind Mary | m0 (-10780.2, -1380.3, 39.7) ≈ Duskwood 82.0,59.1 | 29.0 |  |
| 45 | 交 | Return the Comb (154) | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | →29.0 | +200xp  |
| 46 | 接 | Deliver the Thread (157) [L24] | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | 29.0 |  |
| 47 | 做 | Worgen in the Woods (221) | kill Nightbane Dark Runner ×12 | m0 (-11019.9, -908.1, 63.1) ≈ Duskwood 64.5,72.4 r=102 | 29.0 | |
| 48 | 交 | Worgen in the Woods (221) | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | →29.1 | +1750xp  |
| 49 | 接 | Worgen in the Woods (222) [L31] | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | 29.1 |  |
| 50 | 做 | Worgen in the Woods (222) | kill Nightbane Vile Fang ×8 | m0 (-10997.7, -1124.6, 38.7) ≈ Duskwood 72.5,71.2 r=50 | 29.1 | |
| 51 | 做 | Worgen in the Woods (222) | kill Nightbane Tainted One ×8 | m0 (-11196.5, -856.4, 77.1) ≈ Duskwood 62.6,82.2 r=38 | 29.1 | |
| 52 | 交 | Worgen in the Woods (222) | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | →29.1 | +1900xp  |
| 53 | 接 | Worgen in the Woods (223) [L31] | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | 29.1 |  |
| 54 | 交 | Worgen in the Woods (223) | Jonathan Carevin | m0 (-10599.1, -1200.4, 28.5) ≈ Duskwood 75.3,49.0 | →29.3 | +3150xp Warrior→Shield of the Faith; Mage→Cloak of the Faith |
| 55 | 做 | Seasoned Wolf Kabobs (90) | collect Stormwind Seasoning Herbs ×1 | m0 (-10083.0, -809.8, None) ≈ Duskwood 60.9,20.4 r=60 | 29.3 | |
| 56 | 交 | Seasoned Wolf Kabobs (90) | Chef Grual | m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5 | →29.3 | +2000xp  |
| 57 | 交 | Deliver the Thread (157) | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | →29.4 | +1450xp  |
| 58 | 接 | Zombie Juice (158) [L24] | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | 29.4 |  |
| 59 | 做 | The Night Watch (58) | kill Plague Spreader ×20 | m0 (-10312.0, 180.1, 34.2) ≈ Duskwood 24.2,33.1 r=68 | 29.4 | |
| 60 | 交 | Sven's Camp (230) | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | →29.5 | +1000xp  |
| 61 | 接 | The Shadowy Figure (262) [L25] | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | 29.5 |  |
| 62 | 交 | The Night Watch (58) | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | →29.6 | +2450xp Warrior→Bandolier of the Night Watch; Mage→Bandolier of the Night Watch |
| 63 | 交 | Zombie Juice (158) | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | →29.6 | +490xp  |
| 64 | 接 | Gather Rot Blossoms (156) [L24] | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | 29.6 |  |
| 65 | 交 | The Shadowy Figure (262) | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | →29.6 | +500xp  |
| 66 | 接 | The Shadowy Search Continues (265) [L25] | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | 29.6 |  |
| 67 | 交 | The Shadowy Search Continues (265) | Clerk Daltry | m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9 | →29.6 | +200xp  |
| 68 | 接 | Inquire at the Inn (266) [L25] | Clerk Daltry | m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9 | 29.6 |  |
| 69 | 交 | Inquire at the Inn (266) | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | →29.6 | +200xp  |
| 70 | 接 | Finding the Shadowy Figure (453) [L25] | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | 29.6 |  |
| 71 | 接 | The Rethban Gauntlet (1699) [L22] | Yorus Barleybrew | m0 (-9222.6, -2147.9, 63.8) ≈ Redridge Mountains 26.6,44.7 | 29.6 | 仅 Warrior timed 3600s, scripted_event (explore/escort/script) |
| 72 | 做 | The Rethban Gauntlet (1699) | explore areatrigger 482 ×1 | m0 (-8932.8, -1986.4, 139.9) ≈ Redridge Mountains 19.1,24.7 r=12 | 29.6 | |
| 73 | 交 | The Rethban Gauntlet (1699) | Yorus Barleybrew | m0 (-9222.6, -2147.9, 63.8) ≈ Redridge Mountains 26.6,44.7 | →29.6 | +780xp  |
| 74 | 接 | The Shieldsmith (1702) [L22] | Yorus Barleybrew | m0 (-9222.6, -2147.9, 63.8) ≈ Redridge Mountains 26.6,44.7 | 29.6 | 仅 Warrior |
| 75 | 交 | Finding the Shadowy Figure (453) | Jitters | m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4 | →29.7 | +1000xp  |
| 76 | 接 | Return to Sven (268) [L25] | Jitters | m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4 | 29.7 |  |
| 77 | 做 | Gather Rot Blossoms (156) | collect Rot Blossom ×8 | m0 (-10531.1, 304.6, 28.5) ≈ Duskwood 19.6,45.2 r=119 | 29.7 | |
| 78 | 交 | Return to Sven (268) | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | →29.7 | +500xp  |
| 79 | 接 | Proving Your Worth (323) [L28] | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | 29.7 |  |
| 80 | 做 | Proving Your Worth (323) | kill Skeletal Warder ×3 | m0 (-10330.5, 398.4, 16.0) ≈ Duskwood 16.1,34.1 r=74 | 29.7 | |
| 81 | 做 | Proving Your Worth (323) | kill Skeletal Healer ×3 | m0 (-10361.9, 395.2, 16.0) ≈ Duskwood 16.2,35.8 r=90 | 29.7 | |
| 82 | 做 | Proving Your Worth (323) | kill Skeletal Raider ×15 | m0 (-10365.2, 391.9, 58.5) ≈ Duskwood 16.3,36.0 r=71 | 29.7 | |
| 83 | 交 | Proving Your Worth (323) | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | →29.8 | +2300xp  |
| 84 | 接 | Seeking Wisdom (269) [L29] | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | 29.8 |  |
| 85 | 交 | Gather Rot Blossoms (156) | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | →29.8 | +975xp  |
| 86 | 接 | Juice Delivery (159) [L24] | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | 29.8 |  |
| 87 | 交 | Juice Delivery (159) | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | →29.9 | +975xp  |
| 88 | 接 | Ghoulish Effigy (133) [L27] | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | 29.9 |  |
| 89 | 做 | Ghoulish Effigy (133) | collect Ghoul Rib ×7 | m0 (-10301.3, 203.7, 34.2) ≈ Duskwood 23.3,32.5 r=101 | 29.9 | |
| 90 | 交 | Ghoulish Effigy (133) | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | →29.9 | +1650xp  |
| 91 | 接 | Ogre Thieves (134) [L30] | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | 29.9 |  |
| 92 | 做 | Ogre Thieves (134) | collect Abercrombie's Crate ×1 | m0 (-11091.0, -69.0, 15.5) ≈ Duskwood 33.4,76.4 r=25 | 29.9 | |
| 93 | 交 | Ogre Thieves (134) | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | →30.0 | +1200xp  |
| 94 | 接 | Note to the Mayor (160) [L30] | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | 30.0 |  |
| 95 | 交 | Note to the Mayor (160) | Lord Ello Ebonlocke | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | →30.0 | +600xp  |
| 96 | 接 | Translate Abercrombie's Note (251) [L30] | Lord Ello Ebonlocke | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | 30.0 |  |
| 97 | 交 | Translate Abercrombie's Note (251) | Sirra Von'Indi | m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6 | →30.0 | +250xp  |
| 98 | 接 | Wait for Sirra to Finish (401) [L30] | Sirra Von'Indi | m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6 | 30.0 |  |
| 99 | 交 | Wait for Sirra to Finish (401) | Sirra Von'Indi | m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6 | →30.1 | +1850xp  |
| 100 | 接 | Translation to Ello (252) [L30] | Sirra Von'Indi | m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6 | 30.1 |  |
| 101 | 交 | Translation to Ello (252) | Lord Ello Ebonlocke | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | →30.1 | +250xp  |
| 102 | 接 | Bride of the Embalmer (253) [L30] | Lord Ello Ebonlocke | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | 30.1 | group/elite (suggested 0 players) |
| 103 | 做 | Bride of the Embalmer (253) | collect The Embalmer's Heart ×1 | m0 (-10270.0, 54.0, None) ≈ Duskwood 28.9,30.7 r=60 | 30.1 | |
| 104 | 交 | Bride of the Embalmer (253) | Lord Ello Ebonlocke | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | →30.2 | +3650xp  |
| 105 | **刷怪** | — | Nightbane Vile Fang (L29-30) | m0 (-10997.7, -1124.6, 38.7) ≈ Duskwood 72.5,71.2 r=50 | 30.2 | 刷到 31 级再继续（任务不够时的补充） |

### 任务详情

#### [56] The Night Watch（等级 24，最低 18）
- 给予：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 交付：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 任务链：前置 无，后续 57 (The Night Watch)
- 目标原文：*Commander Althea Ebonlocke of Darkshire wants you to kill 8 Skeletal Warriors and 6 Skeletal Mages.*
  - kill **Skeletal Warrior** ×8 @ m0 (-10986.3, -1307.9, 53.0) ≈ Duskwood 79.3,70.5 r=72
  - kill **Skeletal Mage** ×6 @ m0 (-10995.9, -1314.0, 52.8) ≈ Duskwood 79.5,71.1 r=70
- 奖励金钱：1700c；满经验 1450 xp

#### [164] Deliveries to Sven（等级 23，最低 17）
- 给予：Elaine Carevin m0 (-10594.1, -1200.9, 28.5) ≈ Duskwood 75.3,48.7
- 交付：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 目标原文：*Deliver the supplies to Sven.*
  - deliver **Supplies for Sven** ×1 @ — r=None
- 奖励金钱：800c；满经验 925 xp

#### [165] The Hermit（等级 25，最低 17）
- 给予：Elaine Carevin m0 (-10594.1, -1200.9, 28.5) ≈ Duskwood 75.3,48.7
- 交付：Abercrombie m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5
- 目标原文：*Check on the old man in the shack near Raven Hill cemetery.*
  - talk **Abercrombie** ×1 @ m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 r=5
- 满经验 1000 xp

#### [173] Worgen in the Woods（等级 28，最低 23）
- 给予：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 交付：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 任务链：前置 无，后续 221 (Worgen in the Woods)
- 目标原文：*Kill 6 Nightbane Shadow Weaver worgen for Calor in Darkshire.*
  - kill **Nightbane Shadow Weaver** ×6 @ m0 (-10982.1, -906.8, 65.9) ≈ Duskwood 64.4,70.3 r=87
- 奖励金钱：1800c；满经验 1150 xp

#### [66] The Legend of Stalvan（等级 28，最低 22）
- 给予：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 交付：Clerk Daltry m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9
- 任务链：前置 无，后续 67 (The Legend of Stalvan)
- 目标原文：*Seek out the Clerk Daltry in the Darkshire Town Hall.*
  - talk **Clerk Daltry** ×1 @ m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9 r=5
- 满经验 230 xp

#### [101] The Totem of Infliction（等级 25，最低 18）
- 给予：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 交付：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 目标原文：*Bring 10 Ghoul Fangs, 10 Skeleton Fingers and 5 Vials of Spider Venom to Madame Eva in Darkshire.*
  - collect **Ghoul Fang** ×10 @ m0 (-10308.2, 205.5, 34.2) ≈ Duskwood 23.3,32.9 r=111；来源：Fetid Corpse(80%), Plague Spreader(80%), Brain Eater(80%), Flesh Eater(80%)
  - collect **Vial of Spider Venom** ×5 @ m0 (-10647.5, -17.5, 31.9) ≈ Duskwood 31.5,51.7 r=143；来源：Black Widow Hatchling(80%), Naraxis(80%), Venom Web Spider(80%), Green Recluse(80%)
  - collect **Skeleton Finger** ×10 @ m0 (-10957.0, -1315.6, 52.6) ≈ Duskwood 79.6,68.9 r=105；来源：Skeletal Horror(80%), Skeletal Mage(80%), Skeletal Warrior(80%), Skeletal Fiend(80%)
- 满经验 2550 xp

#### [90] Seasoned Wolf Kabobs（等级 25，最低 18）
- 给予：Chef Grual m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5
- 交付：Chef Grual m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5
- 目标原文：*Gather 10 Lean Wolf Flanks and Stormwind Seasoning Herbs and return to Chef Grual in Darkshire.*
  - collect **Lean Wolf Flank** ×10 @ m0 (-10146.4, -121.6, 30.3) ≈ Duskwood 35.4,23.9 r=132；来源：Young Black Ravager(57.7%), Black Ravager(57.2%), Rabid Dire Wolf(54.8%), Starving Dire Wolf(54.8%)
  - collect **Stormwind Seasoning Herbs** ×1 @ m0 (-10083.0, -809.8, None) ≈ Duskwood 60.9,20.4 r=60
- 奖励金钱：1800c；满经验 2000 xp

#### [67] The Legend of Stalvan（等级 28，最低 22）
- 给予：Clerk Daltry m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9
- 交付：Old Footlocker m0 (-10957, 1563.7, 45.6) ≈ Westfall 41.5,66.7
- 任务链：前置 66 (The Legend of Stalvan)，后续 68 (The Legend of Stalvan)
- 目标原文：*Travel to the Moonbrook Schoolhouse and bring back any updated information about Stalvan to Clerk Daltry.*
  - talk **Old Footlocker** ×1 @ m0 (-10957, 1563.7, 45.6) ≈ Westfall 41.5,66.7 r=5
- 满经验 1150 xp

#### [174] Look To The Stars（等级 25，最低 20）
- 给予：Viktori Prism'Antras m0 (-10581.1, -1321.3, 50.4) ≈ Duskwood 79.8,48.0
- 交付：Viktori Prism'Antras m0 (-10581.1, -1321.3, 50.4) ≈ Duskwood 79.8,48.0
- 任务链：前置 无，后续 175 (Look To The Stars)
- 目标原文：*Viktori Prism'Antras of Darkshire wants you to bring him a bronze tube.*
  - collect **Bronze Tube** ×1 @ m36 (-169.5, -636.0, 19.3) r=101；来源：Box of Assorted Parts(0%)
- 满经验 2000 xp

#### [57] The Night Watch（等级 26，最低 18）
- 给予：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 交付：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 任务链：前置 56 (The Night Watch)，后续 58 (The Night Watch)
- 目标原文：*Commander Althea Ebonlocke of Darkshire wants you to kill 15 Skeletal Fiends and 15 Skeletal Horrors.*
  - kill **Skeletal Fiend** ×15 @ m0 (-10513.1, 295.1, 28.5) ≈ Duskwood 19.9,44.2 r=104
  - kill **Skeletal Horror** ×15 @ m0 (-10782.4, -1343.0, 38.4) ≈ Duskwood 80.6,59.2 r=53
- 奖励金钱：2000c；满经验 2100 xp

#### [245] Eight-Legged Menaces（等级 21，最低 17）
- 给予：Watcher Dodds m0 (-10923.2, -384.9, 39.4) ≈ Duskwood 45.1,67.0
- 交付：Watcher Dodds m0 (-10923.2, -384.9, 39.4) ≈ Duskwood 45.1,67.0
- 目标原文：*Kill 15 Pygmy Venom Web Spiders, and then report back to Watcher Dodds in Duskwood.*
  - kill **Pygmy Venom Web Spider** ×15 @ m0 (-10728.1, 553.5, 34.1) ≈ Duskwood 10.4,56.2 r=120
- 满经验 1250 xp

#### [148] Supplies from Darkshire（等级 24，最低 20）
- 给予：Abercrombie m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5
- 交付：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 任务链：前置 无，后续 149 (Ghost Hair Thread)
- 目标原文：*Speak with Madame Eva.*
  - talk **Madame Eva** ×1 @ m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 r=5
- 满经验 490 xp

#### [95] Sven's Revenge（等级 25，最低 20）
- 给予：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 交付：Mound of loose dirt m0 (-11115.5, -512.7, 32.6) ≈ Duskwood 49.9,77.7
- 任务链：前置 无，后续 230 (Sven's Camp)
- 目标原文：*Go to Sven's Farm and find what was buried behind the old stump.*
  - talk **Mound of loose dirt** ×1 @ m0 (-11115.5, -512.7, 32.6) ≈ Duskwood 49.9,77.7 r=5
- 满经验 1000 xp

#### [226] Wolves at Our Heels（等级 21，最低 19）
- 给予：Lars m0 (-10314.2, 625.0, 26.6) ≈ Duskwood 7.7,33.2
- 交付：Lars m0 (-10314.2, 625.0, 26.6) ≈ Duskwood 7.7,33.2
- 目标原文：*Kill 12 Starving Dire Wolves and 8 Rabid Dire Wolves, then return to Lars at Sven's Camp on the western border of Duskwood.*
  - kill **Starving Dire Wolf** ×12 @ m0 (-10155.2, -38.6, 26.8) ≈ Duskwood 32.3,24.4 r=130
  - kill **Rabid Dire Wolf** ×8 @ m0 (-10227.8, 373.6, 43.4) ≈ Duskwood 17.0,28.4 r=127
- 满经验 1250 xp

#### [230] Sven's Camp（等级 25，最低 20）
- 给予：Mound of loose dirt m0 (-11115.5, -512.7, 32.6) ≈ Duskwood 49.9,77.7
- 交付：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 任务链：前置 95 (Sven's Revenge)，后续 262 (The Shadowy Figure)
- 目标原文：*Bring the Book from Sven's Farm to Sven.*
  - deliver **Book from Sven's Farm** ×1 @ — r=None
- 满经验 1000 xp

#### [58] The Night Watch（等级 30，最低 18）
- 给予：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 交付：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 任务链：前置 57 (The Night Watch)，后续 无
- 目标原文：*Commander Althea Ebonlocke of Darkshire wants you to kill 20 Plague Spreaders in the eastern Raven Hill mausoleum.*
  - kill **Plague Spreader** ×20 @ m0 (-10312.0, 180.1, 34.2) ≈ Duskwood 24.2,33.1 r=68
- 奖励选择：Warrior → Bandolier of the Night Watch；Mage → Bandolier of the Night Watch
- 奖励金钱：2500c；满经验 2450 xp

#### [221] Worgen in the Woods（等级 29，最低 23）
- 给予：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 交付：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 任务链：前置 173 (Worgen in the Woods)，后续 222 (Worgen in the Woods)
- 目标原文：*Kill 12 Nightbane Dark Runner worgen for Calor in Darkshire.*
  - kill **Nightbane Dark Runner** ×12 @ m0 (-11019.9, -908.1, 63.1) ≈ Duskwood 64.5,72.4 r=102
- 奖励金钱：1900c；满经验 1750 xp

#### [149] Ghost Hair Thread（等级 24，最低 20）
- 给予：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 交付：Blind Mary m0 (-10780.2, -1380.3, 39.7) ≈ Duskwood 82.0,59.1
- 任务链：前置 148 (Supplies from Darkshire)，后续 154 (Return the Comb)
- 目标原文：*Bring the Spectral Comb to Blind Mary.*
  - deliver **Spectral Comb** ×1 @ — r=None
- 满经验 490 xp

#### [154] Return the Comb（等级 24，最低 20）
- 给予：Blind Mary m0 (-10780.2, -1380.3, 39.7) ≈ Duskwood 82.0,59.1
- 交付：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 任务链：前置 149 (Ghost Hair Thread)，后续 157 (Deliver the Thread)
- 目标原文：*Return the Ghost Hair Comb to Madame Eva in Darkshire.*
  - deliver **Ghost Hair Comb** ×1 @ — r=None
- 奖励金钱：175c；满经验 200 xp

#### [157] Deliver the Thread（等级 24，最低 20）
- 给予：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 交付：Abercrombie m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5
- 任务链：前置 154 (Return the Comb)，后续 158 (Zombie Juice)
- 目标原文：*Bring the Ghost Hair Thread to Abercrombie, in his shack north of the Raven Hill Cemetery.*
  - deliver **Ghost Hair Thread** ×1 @ — r=None
- 奖励金钱：1300c；满经验 1450 xp

#### [222] Worgen in the Woods（等级 31，最低 23）
- 给予：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 交付：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 任务链：前置 221 (Worgen in the Woods)，后续 223 (Worgen in the Woods)
- 目标原文：*Kill 8 Nightbane Vile Fang and 8 Nightbane Tainted One worgen for Calor in Darkshire.*
  - kill **Nightbane Vile Fang** ×8 @ m0 (-10997.7, -1124.6, 38.7) ≈ Duskwood 72.5,71.2 r=50
  - kill **Nightbane Tainted One** ×8 @ m0 (-11196.5, -856.4, 77.1) ≈ Duskwood 62.6,82.2 r=38
- 奖励金钱：2200c；满经验 1900 xp

#### [223] Worgen in the Woods（等级 31，最低 23）
- 给予：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 交付：Jonathan Carevin m0 (-10599.1, -1200.4, 28.5) ≈ Duskwood 75.3,49.0
- 任务链：前置 222 (Worgen in the Woods)，后续 无
- 目标原文：*Bring Calor's note to Jonathan Carevin.*
  - deliver **Calor's Note** ×1 @ — r=None
- 奖励选择：Warrior → Shield of the Faith；Mage → Cloak of the Faith
- 满经验 3150 xp

#### [158] Zombie Juice（等级 24，最低 20）
- 给予：Abercrombie m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5
- 交付：Tavernkeep Smitts m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5
- 任务链：前置 157 (Deliver the Thread)，后续 156 (Gather Rot Blossoms)
- 目标原文：*Speak with Tavernkeep Smitts.*
  - talk **Tavernkeep Smitts** ×1 @ m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 r=5
- 满经验 490 xp

#### [262] The Shadowy Figure（等级 25，最低 20）
- 给予：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 交付：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 任务链：前置 230 (Sven's Camp)，后续 265 (The Shadowy Search Continues)
- 目标原文：*Take the book you found at Sven's farm and show it to townsfolk in Darkshire.*
  - deliver **Book from Sven's Farm** ×1 @ — r=None
- 满经验 500 xp

#### [156] Gather Rot Blossoms（等级 24，最低 20）
- 给予：Tavernkeep Smitts m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5
- 交付：Tavernkeep Smitts m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5
- 任务链：前置 158 (Zombie Juice)，后续 159 (Juice Delivery)
- 目标原文：*Gather 8 Rot Blossoms and bring them to Tavernkeep Smitts in Darkshire.*
  - collect **Rot Blossom** ×8 @ m0 (-10531.1, 304.6, 28.5) ≈ Duskwood 19.6,45.2 r=119；来源：Skeletal Horror(80%), Skeletal Fiend(80%)
- 满经验 975 xp

#### [265] The Shadowy Search Continues（等级 25，最低 20）
- 给予：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 交付：Clerk Daltry m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9
- 任务链：前置 262 (The Shadowy Figure)，后续 266 (Inquire at the Inn)
- 目标原文：*See if other townsfolk have clues about the shadowy figure.*
  - deliver **Book from Sven's Farm** ×1 @ — r=None
- 满经验 200 xp

#### [266] Inquire at the Inn（等级 25，最低 20）
- 给予：Clerk Daltry m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9
- 交付：Tavernkeep Smitts m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5
- 任务链：前置 265 (The Shadowy Search Continues)，后续 453 (Finding the Shadowy Figure)
- 目标原文：*Search the inn for clues about the shadowy figure.*
  - deliver **Book from Sven's Farm** ×1 @ — r=None
- 满经验 200 xp

#### [453] Finding the Shadowy Figure（等级 25，最低 20）
- 给予：Tavernkeep Smitts m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5
- 交付：Jitters m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4
- 任务链：前置 266 (Inquire at the Inn)，后续 268 (Return to Sven)
- 目标原文：*Find the Shadowy Figure.  Your clues:  He is not native to Darkshire.  He is a nervous, jittery person.  He left Darkshire and headed west.*
  - deliver **Book from Sven's Farm** ×1 @ — r=None
- 满经验 1000 xp

#### [1699] The Rethban Gauntlet（等级 22，最低 20）
- 给予：Yorus Barleybrew m0 (-9222.6, -2147.9, 63.8) ≈ Redridge Mountains 26.6,44.7
- 交付：Yorus Barleybrew m0 (-9222.6, -2147.9, 63.8) ≈ Redridge Mountains 26.6,44.7
- 目标原文：*Enter the Rethban Caverns, reach the first fork, and return to Yorus Barleybrew within the time allowed.  You must not die and release your spirit.*
  - explore **areatrigger 482** ×1 @ m0 (-8932.8, -1986.4, 139.9) ≈ Redridge Mountains 19.1,24.7 r=12
- 满经验 1300 xp
- ⚠ 标记：timed 3600s, scripted_event (explore/escort/script)

#### [1702] The Shieldsmith（等级 22，最低 20）
- 给予：Yorus Barleybrew m0 (-9222.6, -2147.9, 63.8) ≈ Redridge Mountains 26.6,44.7
- 交付：Furen Longbeard m0 (-8427.1, 600.1, 94.7) ≈ Stormwind City 58.1,16.5
- 任务链：前置 1699 (The Rethban Gauntlet)，后续 1701 (Fire Hardened Mail)
- 目标原文：*Bring the Cask of Scalder to Furen Longbeard.*
  - deliver **Cask of Scalder** ×1 @ — r=None
- 满经验 440 xp

#### [268] Return to Sven（等级 25，最低 20）
- 给予：Jitters m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4
- 交付：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 任务链：前置 453 (Finding the Shadowy Figure)，后续 323 (Proving Your Worth)
- 目标原文：*Return to Sven with Jitters' completed journal.*
  - deliver **Jitters' Completed Journal** ×1 @ — r=None
- 满经验 500 xp

#### [323] Proving Your Worth（等级 28，最低 20）
- 给予：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 交付：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 任务链：前置 268 (Return to Sven)，后续 269 (Seeking Wisdom)
- 目标原文：*Kill 15 Skeletal Raiders, 3 Skeletal Healers and 3 Skeletal Warders, and then return to Sven.*
  - kill **Skeletal Raider** ×15 @ m0 (-10365.2, 391.9, 58.5) ≈ Duskwood 16.3,36.0 r=71
  - kill **Skeletal Healer** ×3 @ m0 (-10361.9, 395.2, 16.0) ≈ Duskwood 16.2,35.8 r=90
  - kill **Skeletal Warder** ×3 @ m0 (-10330.5, 398.4, 16.0) ≈ Duskwood 16.1,34.1 r=74
- 奖励金钱：1800c；满经验 2300 xp

#### [269] Seeking Wisdom（等级 29，最低 20）
- 给予：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 交付：Bishop Farthing m0 (-8528.5, 855.3, 106.7) ≈ Stormwind City 39.1,27.9
- 任务链：前置 323 (Proving Your Worth)，后续 270 (The Doomed Fleet)
- 目标原文：*Give Jitters' Completed Journal to Bishop Farthing in Stormwind.*
  - deliver **Jitters' Completed Journal** ×1 @ — r=None
- 满经验 600 xp

#### [159] Juice Delivery（等级 24，最低 20）
- 给予：Tavernkeep Smitts m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5
- 交付：Abercrombie m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5
- 任务链：前置 156 (Gather Rot Blossoms)，后续 133 (Ghoulish Effigy)
- 目标原文：*Bring the Zombie Juice to Abercrombie at his shack.*
  - deliver **Bottle of Zombie Juice** ×1 @ — r=None
- 奖励金钱：1700c；满经验 975 xp

#### [133] Ghoulish Effigy（等级 27，最低 20）
- 给予：Abercrombie m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5
- 交付：Abercrombie m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5
- 任务链：前置 159 (Juice Delivery)，后续 134 (Ogre Thieves)
- 目标原文：*Gather 7 Ghoul Ribs and bring them to Abercrombie at his shack.*
  - collect **Ghoul Rib** ×7 @ m0 (-10301.3, 203.7, 34.2) ≈ Duskwood 23.3,32.5 r=101；来源：Brain Eater(80%), Bone Chewer(80%), Plague Spreader(80%), Rotted One(80%)
- 奖励金钱：2200c；满经验 1650 xp

#### [134] Ogre Thieves（等级 30，最低 20）
- 给予：Abercrombie m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5
- 交付：Abercrombie m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5
- 任务链：前置 133 (Ghoulish Effigy)，后续 160 (Note to the Mayor)
- 目标原文：*Return Abercrombie's Crate to Abercrombie.*
  - collect **Abercrombie's Crate** ×1 @ m0 (-11091.0, -69.0, 15.5) ≈ Duskwood 33.4,76.4 r=25；来源：Abercrombie's Crate(100%)
- 奖励金钱：1400c；满经验 1200 xp

#### [160] Note to the Mayor（等级 30，最低 20）
- 给予：Abercrombie m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5
- 交付：Lord Ello Ebonlocke m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4
- 任务链：前置 134 (Ogre Thieves)，后续 251 (Translate Abercrombie's Note)
- 目标原文：*Bring Abercrombie's Letter to Ello Ebonlocke, Mayor of Darkshire.*
  - deliver **Letter to Ello** ×1 @ — r=None
- 满经验 600 xp

#### [251] Translate Abercrombie's Note（等级 30，最低 20）
- 给予：Lord Ello Ebonlocke m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4
- 交付：Sirra Von'Indi m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6
- 任务链：前置 160 (Note to the Mayor)，后续 无
- 目标原文：*Bring the Letter to Ello to Sirra Von'Indi.*
  - deliver **Letter to Ello** ×1 @ — r=None
- 满经验 250 xp

#### [401] Wait for Sirra to Finish（等级 30，最低 20）
- 给予：Sirra Von'Indi m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6
- 交付：Sirra Von'Indi m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6
- 任务链：前置 251 (Translate Abercrombie's Note)，后续 252 (Translation to Ello)
- 目标原文：*Wait a moment, then speak with Sirra Von'Indi again.*
  - talk **Sirra Von'Indi** ×1 @ m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6 r=5
- 满经验 1850 xp

#### [252] Translation to Ello（等级 30，最低 20）
- 给予：Sirra Von'Indi m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6
- 交付：Lord Ello Ebonlocke m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4
- 任务链：前置 401 (Wait for Sirra to Finish)，后续 无
- 目标原文：*Bring the Translated Letter to Lord Ello Ebonlocke*
  - deliver **Translated Letter** ×1 @ — r=None
- 满经验 250 xp

#### [253] Bride of the Embalmer（等级 30，最低 20）
- 给予：Lord Ello Ebonlocke m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4
- 交付：Lord Ello Ebonlocke m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4
- 任务链：前置 252 (Translation to Ello)，后续 无
- 目标原文：*Find Eliza's grave.  Retrieve the Embalmer's Heart from her, then return to Ello Ebonlocke.*
  - collect **The Embalmer's Heart** ×1 @ m0 (-10270.0, 54.0, None) ≈ Duskwood 28.9,30.7 r=60
- 满经验 3650 xp
- ⚠ 标记：group/elite (suggested 0 players)

## 路线结束时仍未完成的任务

- [1338] Stormpike's Order（在 B3 接取，目标/交付在当前路线区域之外，可择机完成或放弃）
- [944] The Master's Glaive（在 B4 接取，目标/交付在当前路线区域之外，可择机完成或放弃）
- [741] The Absent Minded Prospector（在 B4 接取，目标/交付在当前路线区域之外，可择机完成或放弃）
- [1132] Fiora Longears（在 B6 接取，目标/交付在当前路线区域之外，可择机完成或放弃）
- [288] The Third Fleet（在 B6 接取，目标/交付在当前路线区域之外，可择机完成或放弃）
- [647] MacKreel's Moonshine（在 B6 接取，目标/交付在当前路线区域之外，可择机完成或放弃）
- [634] Plea To The Alliance（在 B6 接取，目标/交付在当前路线区域之外，可择机完成或放弃）
- [67] The Legend of Stalvan（在 B7 接取，目标/交付在当前路线区域之外，可择机完成或放弃）
- [174] Look To The Stars（在 B7 接取，目标/交付在当前路线区域之外，可择机完成或放弃）
- [1702] The Shieldsmith（在 B7 接取，目标/交付在当前路线区域之外，可择机完成或放弃）
- [269] Seeking Wisdom（在 B7 接取，目标/交付在当前路线区域之外，可择机完成或放弃）

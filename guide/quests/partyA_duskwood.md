# Party A 任务路线：Duskwood
成员：Human Paladin、NightElf Rogue、Human Priest
> 本文件由 cmangos classic-db（1.12.1）自动生成的路线 + 人工说明组成。所有坐标是**服务器世界坐标**（map, x, y, z），可直接给 bot 寻路；后面的 `≈ Zone px,py` 是换算出的地图百分比，方便人类对照 wowhead/Questie。`est_level` 是模拟估算（假设任务经验约占总经验55%，其余来自顺路杀怪），bot 应以真实等级为准：**任务等级 > 当前等级+3（两人队）/ +4（三人队）就先跳过**。

## A5 — Duskwood（任务等级窗口 17-30，目标等级 27）
**枢纽**：Lord Ello Ebonlocke。模拟结束时预计等级 ≈ 27.2，完成任务累计 141 个。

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
| 1 | **前往** | — | Duskwood（Lord Ello Ebonlocke） | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | 21.5 | From Lakeshire fly to Stormwind or walk via Elwynn south road (Stone Cairn Lake->Duskwood). Darkshire FP: Felicia Maline. |
| 2 | 接 | The Night Watch (56) [L24] | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | 21.5 |  |
| 3 | 接 | Raven Hill (163) [L20] | Elaine Carevin | m0 (-10594.1, -1200.9, 28.5) ≈ Duskwood 75.3,48.7 | 21.5 |  |
| 4 | 接 | Deliveries to Sven (164) [L23] | Elaine Carevin | m0 (-10594.1, -1200.9, 28.5) ≈ Duskwood 75.3,48.7 | 21.5 |  |
| 5 | 接 | The Hermit (165) [L25] | Elaine Carevin | m0 (-10594.1, -1200.9, 28.5) ≈ Duskwood 75.3,48.7 | 21.5 |  |
| 6 | 接 | The Totem of Infliction (101) [L25] | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | 21.5 |  |
| 7 | 接 | Seasoned Wolf Kabobs (90) [L25] | Chef Grual | m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5 | 21.5 |  |
| 8 | 接 | Look To The Stars (174) [L25] | Viktori Prism'Antras | m0 (-10581.1, -1321.3, 50.4) ≈ Duskwood 79.8,48.0 | 21.5 |  |
| 9 | 做 | The Totem of Infliction (101) | collect Skeleton Finger ×10 | m0 (-10957.0, -1315.6, 52.6) ≈ Duskwood 79.6,68.9 r=105 | 21.5 | |
| 10 | 做 | The Night Watch (56) | kill Skeletal Warrior ×8 | m0 (-10986.3, -1307.9, 53.0) ≈ Duskwood 79.3,70.5 r=72 | 21.5 | |
| 11 | 做 | The Night Watch (56) | kill Skeletal Mage ×6 | m0 (-10995.9, -1314.0, 52.8) ≈ Duskwood 79.5,71.1 r=70 | 21.5 | |
| 12 | 交 | The Night Watch (56) | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | →21.6 | +1450xp  |
| 13 | 做 | Seasoned Wolf Kabobs (90) | collect Stormwind Seasoning Herbs ×1 | m0 (-10083.0, -809.8, None) ≈ Duskwood 60.9,20.4 r=60 | 21.6 | |
| 14 | 接 | Supplies from Darkshire (148) [L24] | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | 21.6 |  |
| 15 | 交 | The Hermit (165) | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | →21.7 | +1000xp  |
| 16 | 做 | The Totem of Infliction (101) | collect Ghoul Fang ×10 | m0 (-10308.2, 205.5, 34.2) ≈ Duskwood 23.3,32.9 r=111 | 21.7 | |
| 17 | 接 | Sven's Revenge (95) [L25] | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | 21.7 |  |
| 18 | 交 | Deliveries to Sven (164) | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | →21.8 | +925xp  |
| 19 | 接 | Wolves at Our Heels (226) [L21] | Lars | m0 (-10314.2, 625.0, 26.6) ≈ Duskwood 7.7,33.2 | 21.8 |  |
| 20 | 做 | Wolves at Our Heels (226) | kill Rabid Dire Wolf ×8 | m0 (-10227.8, 373.6, 43.4) ≈ Duskwood 17.0,28.4 r=127 | 21.8 | |
| 21 | 接 | Jitters' Growling Gut (5) [L20] | Jitters | m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4 | 21.8 |  |
| 22 | 交 | Raven Hill (163) | Jitters | m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4 | →21.8 | +390xp  |
| 23 | 做 | The Totem of Infliction (101) | collect Vial of Spider Venom ×5 | m0 (-10647.5, -17.5, 31.9) ≈ Duskwood 31.5,51.7 r=143 | 21.8 | |
| 24 | 接 | Eight-Legged Menaces (245) [L21] | Watcher Dodds | m0 (-10923.2, -384.9, 39.4) ≈ Duskwood 45.1,67.0 | 21.8 |  |
| 25 | 交 | Sven's Revenge (95) | Mound of loose dirt | m0 (-11115.5, -512.7, 32.6) ≈ Duskwood 49.9,77.7 | →21.9 | +1000xp  |
| 26 | 接 | Sven's Camp (230) [L25] | Mound of loose dirt | m0 (-11115.5, -512.7, 32.6) ≈ Duskwood 49.9,77.7 | 21.9 |  |
| 27 | 交 | Jitters' Growling Gut (5) | Chef Grual | m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5 | →21.9 | +390xp  |
| 28 | 接 | Dusky Crab Cakes (93) [L20] | Chef Grual | m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5 | 21.9 |  |
| 29 | 交 | The Totem of Infliction (101) | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | →22.1 | +2550xp  |
| 30 | 交 | Supplies from Darkshire (148) | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | →22.1 | +490xp  |
| 31 | 接 | Ghost Hair Thread (149) [L24] | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | 22.1 |  |
| 32 | 接 | The Night Watch (57) [L26] | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | 22.1 |  |
| 33 | 交 | Ghost Hair Thread (149) | Blind Mary | m0 (-10780.2, -1380.3, 39.7) ≈ Duskwood 82.0,59.1 | →22.1 | +490xp  |
| 34 | 接 | Return the Comb (154) [L24] | Blind Mary | m0 (-10780.2, -1380.3, 39.7) ≈ Duskwood 82.0,59.1 | 22.1 |  |
| 35 | 做 | The Night Watch (57) | kill Skeletal Horror ×15 | m0 (-10782.4, -1343.0, 38.4) ≈ Duskwood 80.6,59.2 r=53 | 22.1 | |
| 36 | 交 | Return the Comb (154) | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | →22.1 | +200xp  |
| 37 | 接 | Deliver the Thread (157) [L24] | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | 22.1 |  |
| 38 | 交 | Deliver the Thread (157) | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | →22.2 | +1450xp  |
| 39 | 接 | Zombie Juice (158) [L24] | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | 22.2 |  |
| 40 | 做 | Wolves at Our Heels (226) | kill Starving Dire Wolf ×12 | m0 (-10155.2, -38.6, 26.8) ≈ Duskwood 32.3,24.4 r=130 | 22.2 | |
| 41 | 做 | Seasoned Wolf Kabobs (90) | collect Lean Wolf Flank ×10 | m0 (-10146.4, -121.6, 30.3) ≈ Duskwood 35.4,23.9 r=132 | 22.2 | |
| 42 | 做 | Dusky Crab Cakes (93) | collect Gooey Spider Leg ×6 | m0 (-10647.5, -17.5, 31.9) ≈ Duskwood 31.5,51.7 r=143 | 22.2 | |
| 43 | 做 | The Night Watch (57) | kill Skeletal Fiend ×15 | m0 (-10513.1, 295.1, 28.5) ≈ Duskwood 19.9,44.2 r=104 | 22.2 | |
| 44 | 交 | Sven's Camp (230) | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | →22.3 | +1000xp  |
| 45 | 接 | The Shadowy Figure (262) [L25] | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | 22.3 |  |
| 46 | 交 | Wolves at Our Heels (226) | Lars | m0 (-10314.2, 625.0, 26.6) ≈ Duskwood 7.7,33.2 | →22.4 | +1250xp  |
| 47 | 做 | Eight-Legged Menaces (245) | kill Pygmy Venom Web Spider ×15 | m0 (-10728.1, 553.5, 34.1) ≈ Duskwood 10.4,56.2 r=120 | 22.4 | |
| 48 | 交 | Eight-Legged Menaces (245) | Watcher Dodds | m0 (-10923.2, -384.9, 39.4) ≈ Duskwood 45.1,67.0 | →22.5 | +1250xp  |
| 49 | 交 | The Night Watch (57) | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | →22.6 | +2100xp  |
| 50 | 交 | Zombie Juice (158) | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | →22.6 | +490xp  |
| 51 | 接 | Gather Rot Blossoms (156) [L24] | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | 22.6 |  |
| 52 | 交 | Seasoned Wolf Kabobs (90) | Chef Grual | m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5 | →22.8 | +2000xp  |
| 53 | 交 | Dusky Crab Cakes (93) | Chef Grual | m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5 | →22.8 | +775xp  |
| 54 | 接 | Return to Jitters (240) [L20] | Chef Grual | m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5 | 22.8 |  |
| 55 | 交 | The Shadowy Figure (262) | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | →22.9 | +500xp  |
| 56 | 接 | The Shadowy Search Continues (265) [L25] | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | 22.9 |  |
| 57 | 交 | The Shadowy Search Continues (265) | Clerk Daltry | m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9 | →22.9 | +200xp  |
| 58 | 接 | Inquire at the Inn (266) [L25] | Clerk Daltry | m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9 | 22.9 |  |
| 59 | 交 | Inquire at the Inn (266) | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | →22.9 | +200xp  |
| 60 | 接 | Finding the Shadowy Figure (453) [L25] | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | 22.9 |  |
| 61 | 交 | Return to Jitters (240) | Jitters | m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4 | →22.9 | +775xp  |
| 62 | 交 | Finding the Shadowy Figure (453) | Jitters | m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4 | →23.0 | +1000xp  |
| 63 | 接 | Return to Sven (268) [L25] | Jitters | m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4 | 23.0 |  |
| 64 | 做 | Gather Rot Blossoms (156) | collect Rot Blossom ×8 | m0 (-10531.1, 304.6, 28.5) ≈ Duskwood 19.6,45.2 r=119 | 23.0 | |
| 65 | 交 | Return to Sven (268) | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | →23.0 | +500xp  |
| 66 | 交 | The Price of Shoes (118) | Smith Argus | m0 (-9456.6, 87.9, 58.4) ≈ Elwynn Forest 41.7,65.5 | →23.1 | +340xp  |
| 67 | 交 | Gather Rot Blossoms (156) | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | →23.1 | +975xp  |
| 68 | 接 | Juice Delivery (159) [L24] | Tavernkeep Smitts | m0 (-10517.4, -1158.7, 28.1) ≈ Duskwood 73.8,44.5 | 23.1 |  |
| 69 | 交 | Juice Delivery (159) | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | →23.2 | +975xp  |
| 70 | 接 | Ghoulish Effigy (133) [L27] | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | 23.2 |  |
| 71 | 做 | Ghoulish Effigy (133) | collect Ghoul Rib ×7 | m0 (-10301.3, 203.7, 34.2) ≈ Duskwood 23.3,32.5 r=101 | 23.2 | |
| 72 | 交 | Ghoulish Effigy (133) | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | →23.3 | +1650xp  |
| 73 | **刷怪** | — | Black Widow Hatchling (L24-25) | m0 (-10647.5, -17.5, 31.9) ≈ Duskwood 31.5,51.7 r=143 | 23.3 | 刷到 24 级再继续（任务不够时的补充） |
| 74 | 接 | Proving Your Worth (323) [L28] | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | 24.0 |  |
| 75 | 做 | Proving Your Worth (323) | kill Skeletal Warder ×3 | m0 (-10330.5, 398.4, 16.0) ≈ Duskwood 16.1,34.1 r=74 | 24.0 | |
| 76 | 做 | Proving Your Worth (323) | kill Skeletal Healer ×3 | m0 (-10361.9, 395.2, 16.0) ≈ Duskwood 16.2,35.8 r=90 | 24.0 | |
| 77 | 做 | Proving Your Worth (323) | kill Skeletal Raider ×15 | m0 (-10365.2, 391.9, 58.5) ≈ Duskwood 16.3,36.0 r=71 | 24.0 | |
| 78 | 交 | Proving Your Worth (323) | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | →24.1 | +2300xp  |
| 79 | 接 | The Legend of Stalvan (66) [L28] | Madame Eva | m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3 | 24.1 |  |
| 80 | 接 | Worgen in the Woods (173) [L28] | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | 24.1 |  |
| 81 | 交 | The Legend of Stalvan (66) | Clerk Daltry | m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9 | →24.1 | +230xp  |
| 82 | 接 | The Legend of Stalvan (67) [L28] | Clerk Daltry | m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9 | 24.1 |  |
| 83 | 做 | Worgen in the Woods (173) | kill Nightbane Shadow Weaver ×6 | m0 (-10982.1, -906.8, 65.9) ≈ Duskwood 64.4,70.3 r=87 | 24.1 | |
| 84 | 交 | Worgen in the Woods (173) | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | →24.2 | +1150xp  |
| 85 | **刷怪** | — | Black Widow Hatchling (L24-25) | m0 (-10647.5, -17.5, 31.9) ≈ Duskwood 31.5,51.7 r=143 | 24.2 | 刷到 25 级再继续（任务不够时的补充） |
| 86 | 接 | Seeking Wisdom (269) [L29] | Sven Yorgen | m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1 | 25.0 |  |
| 87 | 接 | Worgen in the Woods (221) [L29] | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | 25.0 |  |
| 88 | 做 | Worgen in the Woods (221) | kill Nightbane Dark Runner ×12 | m0 (-11019.9, -908.1, 63.1) ≈ Duskwood 64.5,72.4 r=102 | 25.0 | |
| 89 | 交 | Worgen in the Woods (221) | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | →25.1 | +1750xp  |
| 90 | **刷怪** | — | Black Widow Hatchling (L24-25) | m0 (-10647.5, -17.5, 31.9) ≈ Duskwood 31.5,51.7 r=143 | 25.1 | 刷到 26 级再继续（任务不够时的补充） |
| 91 | 接 | Ogre Thieves (134) [L30] | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | 26.0 |  |
| 92 | 做 | Ogre Thieves (134) | collect Abercrombie's Crate ×1 | m0 (-11091.0, -69.0, 15.5) ≈ Duskwood 33.4,76.4 r=25 | 26.0 | |
| 93 | 交 | Ogre Thieves (134) | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | →26.1 | +1200xp  |
| 94 | 接 | Note to the Mayor (160) [L30] | Abercrombie | m0 (-10283, 74.4, 38.9) ≈ Duskwood 28.1,31.5 | 26.1 |  |
| 95 | 接 | The Night Watch (58) [L30] | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | 26.1 |  |
| 96 | 交 | Note to the Mayor (160) | Lord Ello Ebonlocke | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | →26.1 | +600xp  |
| 97 | 接 | Translate Abercrombie's Note (251) [L30] | Lord Ello Ebonlocke | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | 26.1 |  |
| 98 | 交 | Translate Abercrombie's Note (251) | Sirra Von'Indi | m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6 | →26.1 | +250xp  |
| 99 | 接 | Wait for Sirra to Finish (401) [L30] | Sirra Von'Indi | m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6 | 26.1 |  |
| 100 | 交 | Wait for Sirra to Finish (401) | Sirra Von'Indi | m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6 | →26.2 | +1850xp  |
| 101 | 接 | Translation to Ello (252) [L30] | Sirra Von'Indi | m0 (-10573.9, -1127.3, 29.2) ≈ Duskwood 72.6,47.6 | 26.2 |  |
| 102 | 交 | Translation to Ello (252) | Lord Ello Ebonlocke | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | →26.2 | +250xp  |
| 103 | 接 | Bride of the Embalmer (253) [L30] | Lord Ello Ebonlocke | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | 26.2 | group/elite (suggested 0 players) |
| 104 | 做 | Bride of the Embalmer (253) | collect The Embalmer's Heart ×1 | m0 (-10270.0, 54.0, None) ≈ Duskwood 28.9,30.7 r=60 | 26.2 | |
| 105 | 做 | The Night Watch (58) | kill Plague Spreader ×20 | m0 (-10312.0, 180.1, 34.2) ≈ Duskwood 24.2,33.1 r=68 | 26.2 | |
| 106 | 交 | Bride of the Embalmer (253) | Lord Ello Ebonlocke | m0 (-10552.2, -1108.8, 31.5) ≈ Duskwood 71.9,46.4 | →26.4 | +3650xp  |
| 107 | 交 | The Night Watch (58) | Commander Althea Ebonlocke | m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8 | →26.5 | +2450xp Paladin→Bandolier of the Night Watch; Rogue→Bandolier of the Night Watch; Priest→Bandolier of the Night Watch |
| 108 | **刷怪** | — | Plague Spreader (L27-28) | m0 (-10312.0, 180.1, 34.2) ≈ Duskwood 24.2,33.1 r=68 | 26.5 | 刷到 27 级再继续（任务不够时的补充） |
| 109 | 接 | Worgen in the Woods (222) [L31] | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | 27.0 |  |
| 110 | 做 | Worgen in the Woods (222) | kill Nightbane Vile Fang ×8 | m0 (-10997.7, -1124.6, 38.7) ≈ Duskwood 72.5,71.2 r=50 | 27.0 | |
| 111 | 做 | Worgen in the Woods (222) | kill Nightbane Tainted One ×8 | m0 (-11196.5, -856.4, 77.1) ≈ Duskwood 62.6,82.2 r=38 | 27.0 | |
| 112 | 交 | Worgen in the Woods (222) | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | →27.1 | +1900xp  |
| 113 | 接 | Worgen in the Woods (223) [L31] | Calor | m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6 | 27.1 |  |
| 114 | 交 | Worgen in the Woods (223) | Jonathan Carevin | m0 (-10599.1, -1200.4, 28.5) ≈ Duskwood 75.3,49.0 | →27.2 | +3150xp Paladin→Shield of the Faith; Rogue→Cloak of the Faith; Priest→Cloak of the Faith |

### 任务详情

#### [56] The Night Watch（等级 24，最低 18）
- 给予：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 交付：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 任务链：前置 无，后续 57 (The Night Watch)
- 目标原文：*Commander Althea Ebonlocke of Darkshire wants you to kill 8 Skeletal Warriors and 6 Skeletal Mages.*
  - kill **Skeletal Warrior** ×8 @ m0 (-10986.3, -1307.9, 53.0) ≈ Duskwood 79.3,70.5 r=72
  - kill **Skeletal Mage** ×6 @ m0 (-10995.9, -1314.0, 52.8) ≈ Duskwood 79.5,71.1 r=70
- 奖励金钱：1700c；满经验 1450 xp

#### [163] Raven Hill（等级 20，最低 17）
- 给予：Elaine Carevin m0 (-10594.1, -1200.9, 28.5) ≈ Duskwood 75.3,48.7
- 交付：Jitters m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4
- 目标原文：*Find out what is haunting Raven Hill.*
  - talk **Jitters** ×1 @ m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4 r=5
- 满经验 390 xp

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

#### [174] Look To The Stars（等级 25，最低 20）
- 给予：Viktori Prism'Antras m0 (-10581.1, -1321.3, 50.4) ≈ Duskwood 79.8,48.0
- 交付：Viktori Prism'Antras m0 (-10581.1, -1321.3, 50.4) ≈ Duskwood 79.8,48.0
- 任务链：前置 无，后续 175 (Look To The Stars)
- 目标原文：*Viktori Prism'Antras of Darkshire wants you to bring him a bronze tube.*
  - collect **Bronze Tube** ×1 @ m36 (-169.5, -636.0, 19.3) r=101；来源：Box of Assorted Parts(0%)
- 满经验 2000 xp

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

#### [5] Jitters' Growling Gut（等级 20，最低 17）
- 给予：Jitters m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4
- 交付：Chef Grual m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5
- 任务链：前置 无，后续 93 (Dusky Crab Cakes)
- 目标原文：*Speak with Chef Grual.*
  - talk **Chef Grual** ×1 @ m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5 r=5
- 满经验 390 xp

#### [245] Eight-Legged Menaces（等级 21，最低 17）
- 给予：Watcher Dodds m0 (-10923.2, -384.9, 39.4) ≈ Duskwood 45.1,67.0
- 交付：Watcher Dodds m0 (-10923.2, -384.9, 39.4) ≈ Duskwood 45.1,67.0
- 目标原文：*Kill 15 Pygmy Venom Web Spiders, and then report back to Watcher Dodds in Duskwood.*
  - kill **Pygmy Venom Web Spider** ×15 @ m0 (-10728.1, 553.5, 34.1) ≈ Duskwood 10.4,56.2 r=120
- 满经验 1250 xp

#### [230] Sven's Camp（等级 25，最低 20）
- 给予：Mound of loose dirt m0 (-11115.5, -512.7, 32.6) ≈ Duskwood 49.9,77.7
- 交付：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 任务链：前置 95 (Sven's Revenge)，后续 262 (The Shadowy Figure)
- 目标原文：*Bring the Book from Sven's Farm to Sven.*
  - deliver **Book from Sven's Farm** ×1 @ — r=None
- 满经验 1000 xp

#### [93] Dusky Crab Cakes（等级 20，最低 17）
- 给予：Chef Grual m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5
- 交付：Chef Grual m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5
- 任务链：前置 5 (Jitters' Growling Gut)，后续 240 (Return to Jitters)
- 目标原文：*Gather 6 Gooey Spider Legs and bring them to Chef Grual in Darkshire.*
  - collect **Gooey Spider Leg** ×6 @ m0 (-10647.5, -17.5, 31.9) ≈ Duskwood 31.5,51.7 r=143；来源：Naraxis(39.6%), Black Widow Hatchling(36.4%), Carrion Recluse(35.4%), Green Recluse(34.4%)
- 满经验 775 xp

#### [149] Ghost Hair Thread（等级 24，最低 20）
- 给予：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 交付：Blind Mary m0 (-10780.2, -1380.3, 39.7) ≈ Duskwood 82.0,59.1
- 任务链：前置 148 (Supplies from Darkshire)，后续 154 (Return the Comb)
- 目标原文：*Bring the Spectral Comb to Blind Mary.*
  - deliver **Spectral Comb** ×1 @ — r=None
- 满经验 490 xp

#### [57] The Night Watch（等级 26，最低 18）
- 给予：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 交付：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 任务链：前置 56 (The Night Watch)，后续 58 (The Night Watch)
- 目标原文：*Commander Althea Ebonlocke of Darkshire wants you to kill 15 Skeletal Fiends and 15 Skeletal Horrors.*
  - kill **Skeletal Fiend** ×15 @ m0 (-10513.1, 295.1, 28.5) ≈ Duskwood 19.9,44.2 r=104
  - kill **Skeletal Horror** ×15 @ m0 (-10782.4, -1343.0, 38.4) ≈ Duskwood 80.6,59.2 r=53
- 奖励金钱：2000c；满经验 2100 xp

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

#### [240] Return to Jitters（等级 20，最低 17）
- 给予：Chef Grual m0 (-10499.3, -1158.0, 28.1) ≈ Duskwood 73.8,43.5
- 交付：Jitters m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4
- 任务链：前置 93 (Dusky Crab Cakes)，后续 无
- 目标原文：*Return to Jitters with the Dusky Crab Cakes.*
  - deliver **Dusky Crab Cakes** ×1 @ — r=None
- 奖励金钱：1200c；满经验 775 xp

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

#### [268] Return to Sven（等级 25，最低 20）
- 给予：Jitters m0 (-10731.3, 337.1, 38.5) ≈ Duskwood 18.4,56.4
- 交付：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 任务链：前置 453 (Finding the Shadowy Figure)，后续 323 (Proving Your Worth)
- 目标原文：*Return to Sven with Jitters' completed journal.*
  - deliver **Jitters' Completed Journal** ×1 @ — r=None
- 满经验 500 xp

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

#### [323] Proving Your Worth（等级 28，最低 20）
- 给予：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 交付：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 任务链：前置 268 (Return to Sven)，后续 269 (Seeking Wisdom)
- 目标原文：*Kill 15 Skeletal Raiders, 3 Skeletal Healers and 3 Skeletal Warders, and then return to Sven.*
  - kill **Skeletal Raider** ×15 @ m0 (-10365.2, 391.9, 58.5) ≈ Duskwood 16.3,36.0 r=71
  - kill **Skeletal Healer** ×3 @ m0 (-10361.9, 395.2, 16.0) ≈ Duskwood 16.2,35.8 r=90
  - kill **Skeletal Warder** ×3 @ m0 (-10330.5, 398.4, 16.0) ≈ Duskwood 16.1,34.1 r=74
- 奖励金钱：1800c；满经验 2300 xp

#### [66] The Legend of Stalvan（等级 28，最低 22）
- 给予：Madame Eva m0 (-10532.4, -1213.1, 28.1) ≈ Duskwood 75.8,45.3
- 交付：Clerk Daltry m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9
- 任务链：前置 无，后续 67 (The Legend of Stalvan)
- 目标原文：*Seek out the Clerk Daltry in the Darkshire Town Hall.*
  - talk **Clerk Daltry** ×1 @ m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9 r=5
- 满经验 230 xp

#### [173] Worgen in the Woods（等级 28，最低 23）
- 给予：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 交付：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 任务链：前置 无，后续 221 (Worgen in the Woods)
- 目标原文：*Kill 6 Nightbane Shadow Weaver worgen for Calor in Darkshire.*
  - kill **Nightbane Shadow Weaver** ×6 @ m0 (-10982.1, -906.8, 65.9) ≈ Duskwood 64.4,70.3 r=87
- 奖励金钱：1800c；满经验 1150 xp

#### [67] The Legend of Stalvan（等级 28，最低 22）
- 给予：Clerk Daltry m0 (-10560.3, -1125.2, 30.1) ≈ Duskwood 72.5,46.9
- 交付：Old Footlocker m0 (-10957, 1563.7, 45.6) ≈ Westfall 41.5,66.7
- 任务链：前置 66 (The Legend of Stalvan)，后续 68 (The Legend of Stalvan)
- 目标原文：*Travel to the Moonbrook Schoolhouse and bring back any updated information about Stalvan to Clerk Daltry.*
  - talk **Old Footlocker** ×1 @ m0 (-10957, 1563.7, 45.6) ≈ Westfall 41.5,66.7 r=5
- 满经验 1150 xp

#### [269] Seeking Wisdom（等级 29，最低 20）
- 给予：Sven Yorgen m0 (-10329.9, 623.2, 26.9) ≈ Duskwood 7.8,34.1
- 交付：Bishop Farthing m0 (-8528.5, 855.3, 106.7) ≈ Stormwind City 39.1,27.9
- 任务链：前置 323 (Proving Your Worth)，后续 270 (The Doomed Fleet)
- 目标原文：*Give Jitters' Completed Journal to Bishop Farthing in Stormwind.*
  - deliver **Jitters' Completed Journal** ×1 @ — r=None
- 满经验 600 xp

#### [221] Worgen in the Woods（等级 29，最低 23）
- 给予：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 交付：Calor m0 (-10572.9, -1212.0, 26.2) ≈ Duskwood 75.8,47.6
- 任务链：前置 173 (Worgen in the Woods)，后续 222 (Worgen in the Woods)
- 目标原文：*Kill 12 Nightbane Dark Runner worgen for Calor in Darkshire.*
  - kill **Nightbane Dark Runner** ×12 @ m0 (-11019.9, -908.1, 63.1) ≈ Duskwood 64.5,72.4 r=102
- 奖励金钱：1900c；满经验 1750 xp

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

#### [58] The Night Watch（等级 30，最低 18）
- 给予：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 交付：Commander Althea Ebonlocke m0 (-10559.5, -1152.2, 28.1) ≈ Duskwood 73.5,46.8
- 任务链：前置 57 (The Night Watch)，后续 无
- 目标原文：*Commander Althea Ebonlocke of Darkshire wants you to kill 20 Plague Spreaders in the eastern Raven Hill mausoleum.*
  - kill **Plague Spreader** ×20 @ m0 (-10312.0, 180.1, 34.2) ≈ Duskwood 24.2,33.1 r=68
- 奖励选择：Paladin → Bandolier of the Night Watch；Rogue → Bandolier of the Night Watch；Priest → Bandolier of the Night Watch
- 奖励金钱：2500c；满经验 2450 xp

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
- 奖励选择：Paladin → Shield of the Faith；Rogue → Cloak of the Faith；Priest → Cloak of the Faith
- 满经验 3150 xp

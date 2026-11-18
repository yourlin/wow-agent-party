# Party B 任务路线：Ashenvale
成员：Dwarf Warrior、Gnome Mage
> 本文件由 cmangos classic-db（1.12.1）自动生成的路线 + 人工说明组成。所有坐标是**服务器世界坐标**（map, x, y, z），可直接给 bot 寻路；后面的 `≈ Zone px,py` 是换算出的地图百分比，方便人类对照 wowhead/Questie。`est_level` 是模拟估算（假设任务经验约占总经验55%，其余来自顺路杀怪），bot 应以真实等级为准：**任务等级 > 当前等级+3（两人队）/ +4（三人队）就先跳过**。

## B5 — Ashenvale（任务等级窗口 18-30，目标等级 25）
**枢纽**：Raene Wolfrunner。模拟结束时预计等级 ≈ 25.3，完成任务累计 146 个。

**区域说明 / 危险区域**：Astranaar（阿斯特兰纳）枢纽：Daelyshia 飞行点 (2828.4,-284.2)、Innkeeper Kimlya、Raene Wolfrunner。危险：东部 **Splintertree Post / Warsong Lumber Camp 是部落据点**（高等级守卫），Zoram Strand 有 Horde 玩家/任务冲突；Felwood 北部边境 45+；Satyr（Night Run 东侧）；Forest Song 再往东 Azshara 边界 45+。

**Astranaar 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Daelyshia | Hippogryph Master flight_master | m1 (2828.4, -284.2, 106.7) |
| Innkeeper Kimlya | Innkeeper innkeeper,vendor | m1 (2781.2, -433.0, 116.7) |
| Aeolynn | Clothier repair,vendor | m1 (2769.5, -288.1, 111.2) |
| Tandaan Lightmane | Leather Armor Merchant repair,vendor | m1 (2754.8, -292.2, 111.2) |
| Xai'ander | Weaponsmith repair,vendor | m1 (2672.3, -363.6, 110.8) |
| Nantar | Baker vendor | m1 (2754.8, -441.9, 111.6) |

### 步骤（按顺序执行）

| # | 动作 | 任务 (id) | NPC / 目标 | 世界坐标 | 估计等级 | 备注 |
|---|---|---|---|---|---|---|
| 1 | **前往** | — | Ashenvale（Raene Wolfrunner） | m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 | 20.7 | From Auberdine walk south along the Darkshore road into Ashenvale (Maestra's Post) and on to Astranaar. FP: Daelyshia. |
| 2 | 接 | Raene's Cleansing (991) [L19] | Raene Wolfrunner | m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 | 20.7 |  |
| 3 | 接 | Journey to Stonetalon Peak (1056) [L18] | Faldreas Goeth'Shael | m1 (2785.5, -362.5, 107.4) ≈ Ashenvale 35.8,49.1 | 20.7 |  |
| 4 | 接 | On Guard in Stonetalon (1070) [L21] | Sentinel Thenysil | m1 (2759.0, -312.1, 110.9) ≈ Ashenvale 34.9,49.8 | 20.7 |  |
| 5 | 接 | The Zoram Strand (1008) [L19] | Shindrell Swiftfire | m1 (2795.8, -299.4, 107.2) ≈ Ashenvale 34.7,48.8 | 20.7 |  |
| 6 | 接 | Bathran's Hair (1010) [L20] | Orendil Broadleaf | m1 (3189.6, 175.5, 4.7) ≈ Ashenvale 26.4,38.6 | 20.7 |  |
| 7 | 交 | Raene's Cleansing (991) | Teronis' Corpse | m1 (3045.8, 528.7, 4.9) ≈ Ashenvale 20.3,42.3 | →20.8 | +1450xp  |
| 8 | 接 | Raene's Cleansing (1023) [L21] | Teronis' Corpse | m1 (3045.8, 528.7, 4.9) ≈ Ashenvale 20.3,42.3 | 20.8 |  |
| 9 | 做 | Raene's Cleansing (1023) | collect Glowing Gem ×1 | m1 (3031.8, 524.2, -2.1) ≈ Ashenvale 20.4,42.7 r=93 | 20.8 | |
| 10 | 交 | Therylune's Escape (945) | Therysil | m1 (2677.3, 394.2, 69.8) ≈ Ashenvale 22.6,51.9 | →20.9 | +1350xp  |
| 11 | 接 | The Ancient Statuette (1007) [L20] | Talen | m1 (3470.0, 847.1, 5.5) ≈ Ashenvale 14.8,31.3 | 20.9 |  |
| 12 | 做 | The Zoram Strand (1008) | collect Wrathtail Head ×20 | m1 (3592.4, 1074.8, -6.8) ≈ Ashenvale 10.8,28.1 r=145 | 20.9 | |
| 13 | 做 | The Ancient Statuette (1007) | collect Ancient Statuette ×1 | m1 (3879.5, 881.0, 0.7) ≈ Ashenvale 14.2,20.6 r=25 | 20.9 | |
| 14 | 交 | The Ancient Statuette (1007) | Talen | m1 (3470.0, 847.1, 5.5) ≈ Ashenvale 14.8,31.3 | →21.0 | +1150xp  |
| 15 | 交 | Journey to Stonetalon Peak (1056) | Keeper Albagorm | m1 (2652.9, 1434.0, 226.4) ≈ Ashenvale 4.6,52.6 | →21.1 | +675xp  |
| 16 | 交 | The Zoram Strand (1008) | Shindrell Swiftfire | m1 (2795.8, -299.4, 107.2) ≈ Ashenvale 34.7,48.8 | →21.2 | +1450xp  |
| 17 | 接 | Pridewings of Stonetalon (1134) [L21] | Shindrell Swiftfire | m1 (2795.8, -299.4, 107.2) ≈ Ashenvale 34.7,48.8 | 21.2 |  |
| 18 | 交 | Raene's Cleansing (1023) | Raene Wolfrunner | m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 | →21.2 | +1250xp  |
| 19 | 接 | Raene's Cleansing (1024) [L21] | Raene Wolfrunner | m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 | 21.2 |  |
| 20 | 接 | An Aggressive Defense (1025) [L24] | Raene Wolfrunner | m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 | 21.2 |  |
| 21 | 接 | Elemental Bracers (1016) [L24] | Sentinel Velene Starstrike | m1 (2089.5, -1171.6, 101.9) ≈ Ashenvale 49.8,67.2 | 21.2 |  |
| 22 | 做 | Elemental Bracers (1016) | collect Divined Scroll ×1 | m1 (1967.1, -1105.3, None) ≈ Ashenvale 48.6,70.4 r=60 | 21.2 | |
| 23 | 交 | Elemental Bracers (1016) | Sentinel Velene Starstrike | m1 (2089.5, -1171.6, 101.9) ≈ Ashenvale 49.8,67.2 | →21.4 | +1950xp  |
| 24 | 做 | An Aggressive Defense (1025) | kill Foulweald Den Watcher ×1 | m1 (2360.9, -1188.5, 89.3) ≈ Ashenvale 50.1,60.2 r=25 | 21.4 | |
| 25 | 做 | An Aggressive Defense (1025) | kill Foulweald Ursa ×2 | m1 (2372.4, -1195.8, 89.2) ≈ Ashenvale 50.2,59.9 r=25 | 21.4 | |
| 26 | 做 | An Aggressive Defense (1025) | kill Foulweald Warrior ×12 | m1 (2252.5, -1443.9, 89.2) ≈ Ashenvale 54.5,63.0 r=133 | 21.4 | |
| 27 | 做 | An Aggressive Defense (1025) | kill Foulweald Totemic ×10 | m1 (2231.5, -1447.4, 89.7) ≈ Ashenvale 54.6,63.5 r=67 | 21.4 | |
| 28 | 交 | Raene's Cleansing (1024) | Shael'dryn | m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2 | →21.4 | +825xp  |
| 29 | 交 | An Aggressive Defense (1025) | Raene Wolfrunner | m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 | →21.6 | +1950xp  |
| 30 | 做 | Bathran's Hair (1010) | collect Bathran's Hair ×5 | m1 (3785.8, -121.2, 0.6) ≈ Ashenvale 31.6,23.1 r=89 | 21.6 | |
| 31 | 交 | Bathran's Hair (1010) | Orendil Broadleaf | m1 (3189.6, 175.5, 4.7) ≈ Ashenvale 26.4,38.6 | →21.6 | +775xp  |
| 32 | 接 | Orendil's Cure (1020) [L20] | Orendil Broadleaf | m1 (3189.6, 175.5, 4.7) ≈ Ashenvale 26.4,38.6 | 21.6 |  |
| 33 | 交 | Orendil's Cure (1020) | Pelturas Whitemoon | m1 (2682.1, -454.8, 109.2) ≈ Ashenvale 37.4,51.8 | →21.8 | +1950xp  |
| 34 | 接 | Elune's Tear (1033) [L22] | Pelturas Whitemoon | m1 (2682.1, -454.8, 109.2) ≈ Ashenvale 37.4,51.8 | 21.8 |  |
| 35 | 做 | Elune's Tear (1033) | collect Elune's Tear ×1 | m1 (2889.8, -974.3, 199.6) ≈ Ashenvale 46.4,46.4 r=25 | 21.8 | |
| 36 | 交 | Elune's Tear (1033) | Pelturas Whitemoon | m1 (2682.1, -454.8, 109.2) ≈ Ashenvale 37.4,51.8 | →21.9 | +1750xp  |
| 37 | 接 | The Ruins of Stardust (1034) [L23] | Pelturas Whitemoon | m1 (2682.1, -454.8, 109.2) ≈ Ashenvale 37.4,51.8 | 21.9 |  |
| 38 | 做 | The Ruins of Stardust (1034) | collect Handful of Stardust ×5 | m1 (2066.9, -220.5, 97.1) ≈ Ashenvale 33.3,67.8 r=50 | 21.9 | |
| 39 | 交 | The Ruins of Stardust (1034) | Pelturas Whitemoon | m1 (2682.1, -454.8, 109.2) ≈ Ashenvale 37.4,51.8 | →22.0 | +1850xp  |
| 40 | 接 | Culling the Threat (1054) [L25] | Raene Wolfrunner | m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 | 22.0 |  |
| 41 | 做 | Culling the Threat (1054) | collect Dal Bloodclaw's Skull ×1 | m1 (3337.8, -476.5, 154.5) ≈ Ashenvale 37.7,34.7 r=25 | 22.0 | |
| 42 | 交 | Culling the Threat (1054) | Raene Wolfrunner | m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 | →22.2 | +2000xp  |
| 43 | 接 | Mage Summoner (1017) [L25] | Sentinel Velene Starstrike | m1 (2089.5, -1171.6, 101.9) ≈ Ashenvale 49.8,67.2 | 22.2 |  |
| 44 | 接 | On Guard in Stonetalon (1085) [L21] | Kaela Shadowspear | m1 (740.0, 320.8, 63.4) ≈ Stonetalon Mountains 59.9,66.8 | 22.2 |  |
| 45 | 交 | On Guard in Stonetalon (1070) | Kaela Shadowspear | m1 (740.0, 320.8, 63.4) ≈ Stonetalon Mountains 59.9,66.8 | →22.2 | +825xp  |
| 46 | 交 | On Guard in Stonetalon (1085) | Gaxim Rustfizzle | m1 (730.2, 339.5, 64.5) ≈ Stonetalon Mountains 59.5,67.1 | →22.2 | +170xp  |
| 47 | 做 | Pridewings of Stonetalon (1134) | collect Pridewing Venom Sac ×12 | m1 (1669.3, 615.1, 196.8) ≈ Ashenvale 18.8,78.1 r=89 | 22.2 | |
| 48 | 交 | Pridewings of Stonetalon (1134) | Shindrell Swiftfire | m1 (2795.8, -299.4, 107.2) ≈ Ashenvale 34.7,48.8 | →22.4 | +1650xp  |
| 49 | 接 | Ruuzel (1009) [L25] | Talen | m1 (3470.0, 847.1, 5.5) ≈ Ashenvale 14.8,31.3 | 22.4 |  |
| 50 | 做 | Ruuzel (1009) | collect Ring of Zoram ×1 | m1 (3722.4, 913.8, 1.0) ≈ Ashenvale 13.6,24.7 r=25 | 22.4 | |
| 51 | 交 | Ruuzel (1009) | Talen | m1 (3470.0, 847.1, 5.5) ≈ Ashenvale 14.8,31.3 | →22.5 | +2250xp  |
| 52 | 做 | Mage Summoner (1017) | collect Sarilus Foulborne's Head ×1 | m1 (319.0, -2263.8, 243.1) ≈ The Barrens 48.2,19.1 r=25 | 22.5 | |
| 53 | 交 | Mage Summoner (1017) | Sentinel Velene Starstrike | m1 (2089.5, -1171.6, 101.9) ≈ Ashenvale 49.8,67.2 | →22.7 | +2550xp  |
| 54 | **刷怪** | — | Windshear Digger (L21-22) | m1 (936.0, -311.8, 19.2) ≈ Stonetalon Mountains 72.9,60.8 r=67 | 22.7 | 刷到 23 级再继续（任务不够时的补充） |
| 55 | **刷怪** | — | Befouled Water Elemental (L23-25) | m1 (1974.7, -1090.8, 95.1) ≈ Ashenvale 48.4,70.2 r=143 | 23.0 | 刷到 24 级再继续（任务不够时的补充） |
| 56 | 接 | Raene's Cleansing (1026) [L27] | Shael'dryn | m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2 | 24.0 |  |
| 57 | 做 | Raene's Cleansing (1026) | collect Iron Shaft ×1 | m1 (3312.3, -1438.0, 176.3) ≈ Ashenvale 54.4,35.4 r=25 | 24.0 | |
| 58 | 交 | Raene's Cleansing (1026) | Shael'dryn | m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2 | →24.1 | +2200xp  |
| 59 | **刷怪** | — | Befouled Water Elemental (L23-25) | m1 (1974.7, -1090.8, 95.1) ≈ Ashenvale 48.4,70.2 r=143 | 24.1 | 刷到 25 级再继续（任务不够时的补充） |
| 60 | 接 | Raene's Cleansing (1027) [L28] | Shael'dryn | m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2 | 25.0 |  |
| 61 | 做 | Raene's Cleansing (1027) | collect Iron Pommel ×1 | m1 (1892.6, -2545.9, None) ≈ Ashenvale 73.6,72.3 r=60 | 25.0 | |
| 62 | 交 | Raene's Cleansing (1027) | Shael'dryn | m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2 | →25.1 | +2300xp  |
| 63 | 接 | Raene's Cleansing (1028) [L28] | Shael'dryn | m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2 | 25.1 |  |
| 64 | 交 | Raene's Cleansing (1028) | Hidden Shrine | m1 (2781.9, -1549.6, 261.6) ≈ Ashenvale 56.4,49.2 | →25.2 | +1700xp  |
| 65 | 接 | Raene's Cleansing (1055) [L28] | Hidden Shrine | m1 (2781.9, -1549.6, 261.6) ≈ Ashenvale 56.4,49.2 | 25.2 |  |
| 66 | 交 | Raene's Cleansing (1055) | Shael'dryn | m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2 | →25.2 | +230xp  |
| 67 | 接 | Raene's Cleansing (1029) [L28] | Shael'dryn | m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2 | 25.2 |  |
| 68 | 交 | Raene's Cleansing (1029) | Raene Wolfrunner | m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 | →25.2 | +230xp  |
| 69 | 接 | Raene's Cleansing (1030) [L28] | Raene Wolfrunner | m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 | 25.2 |  |
| 70 | 交 | Raene's Cleansing (1030) | Krolg | m1 (1787.1, -1232.0, 150.9) ≈ Ashenvale 50.8,75.1 | →25.3 | +1700xp  |

### 任务详情

#### [991] Raene's Cleansing（等级 19，最低 18）
- 给予：Raene Wolfrunner m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6
- 交付：Teronis' Corpse m1 (3045.8, 528.7, 4.9) ≈ Ashenvale 20.3,42.3
- 任务链：前置 无，后续 1023 (Raene's Cleansing)
- 目标原文：*Find Teronis in Ashenvale.*
  - talk **Teronis' Corpse** ×1 @ m1 (3045.8, 528.7, 4.9) ≈ Ashenvale 20.3,42.3 r=5
- 满经验 1450 xp

#### [1056] Journey to Stonetalon Peak（等级 18，最低 18）
- 给予：Faldreas Goeth'Shael m1 (2785.5, -362.5, 107.4) ≈ Ashenvale 35.8,49.1
- 交付：Keeper Albagorm m1 (2652.9, 1434.0, 226.4) ≈ Ashenvale 4.6,52.6
- 任务链：前置 无，后续 1057 ()
- 目标原文：*Travel to Keeper Albagorm on Stonetalon Peak.*
  - talk **Keeper Albagorm** ×1 @ m1 (2652.9, 1434.0, 226.4) ≈ Ashenvale 4.6,52.6 r=5
- 满经验 675 xp

#### [1070] On Guard in Stonetalon（等级 21，最低 17）
- 给予：Sentinel Thenysil m1 (2759.0, -312.1, 110.9) ≈ Ashenvale 34.9,49.8
- 交付：Kaela Shadowspear m1 (740.0, 320.8, 63.4) ≈ Stonetalon Mountains 59.9,66.8
- 任务链：前置 无，后续 1085 (On Guard in Stonetalon)
- 目标原文：*Find Kaela Shadowspear overlooking the valley entering Windshear Crag in the Stonetalon Mountains.*
  - talk **Kaela Shadowspear** ×1 @ m1 (740.0, 320.8, 63.4) ≈ Stonetalon Mountains 59.9,66.8 r=5
- 满经验 825 xp

#### [1008] The Zoram Strand（等级 19，最低 14）
- 给予：Shindrell Swiftfire m1 (2795.8, -299.4, 107.2) ≈ Ashenvale 34.7,48.8
- 交付：Shindrell Swiftfire m1 (2795.8, -299.4, 107.2) ≈ Ashenvale 34.7,48.8
- 目标原文：*Bring 20 Wrathtail Heads to Shindrell Swiftfire in Astranaar.*
  - collect **Wrathtail Head** ×20 @ m1 (3592.4, 1074.8, -6.8) ≈ Ashenvale 10.8,28.1 r=145；来源：Wrathtail Razortail(100%), Wrathtail Wave Rider(100%), Wrathtail Sorceress(100%), Wrathtail Sea Witch(100%)
- 奖励金钱：1100c；满经验 1450 xp

#### [1010] Bathran's Hair（等级 20，最低 20）
- 给予：Orendil Broadleaf m1 (3189.6, 175.5, 4.7) ≈ Ashenvale 26.4,38.6
- 交付：Orendil Broadleaf m1 (3189.6, 175.5, 4.7) ≈ Ashenvale 26.4,38.6
- 目标原文：*Bring 5 Bathran's Hair to Orendil Broadleaf in Ashenvale.*
  - collect **Bathran's Hair** ×5 @ m1 (3785.8, -121.2, 0.6) ≈ Ashenvale 31.6,23.1 r=89；来源：Plant Bundle(100%)
- 满经验 775 xp

#### [1023] Raene's Cleansing（等级 21，最低 18）
- 给予：Teronis' Corpse m1 (3045.8, 528.7, 4.9) ≈ Ashenvale 20.3,42.3
- 交付：Raene Wolfrunner m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6
- 任务链：前置 991 (Raene's Cleansing)，后续 无
- 目标原文：*Find the Glowing Gem and return to Raene Wolfrunner in Astranaar with Teronis' Journal.*
  - collect **Glowing Gem** ×1 @ m1 (3031.8, 524.2, -2.1) ≈ Ashenvale 20.4,42.7 r=93；来源：Saltspittle Oracle(10%), Saltspittle Muckdweller(10%), Saltspittle Puddlejumper(10%), Saltspittle Warrior(10%)
- 满经验 1250 xp

#### [1007] The Ancient Statuette（等级 20，最低 19）
- 给予：Talen m1 (3470.0, 847.1, 5.5) ≈ Ashenvale 14.8,31.3
- 交付：Talen m1 (3470.0, 847.1, 5.5) ≈ Ashenvale 14.8,31.3
- 目标原文：*Bring the Ancient Statuette to Talen, in his camp near the Zoram Strand.*
  - collect **Ancient Statuette** ×1 @ m1 (3879.5, 881.0, 0.7) ≈ Ashenvale 14.2,20.6 r=25；来源：Ancient Statuette(100%)
- 奖励金钱：900c；满经验 1150 xp

#### [1134] Pridewings of Stonetalon（等级 21，最低 18）
- 给予：Shindrell Swiftfire m1 (2795.8, -299.4, 107.2) ≈ Ashenvale 34.7,48.8
- 交付：Shindrell Swiftfire m1 (2795.8, -299.4, 107.2) ≈ Ashenvale 34.7,48.8
- 任务链：前置 1008 (The Zoram Strand)，后续 无
- 目标原文：*Bring 12 Pridewing Venom Sacs to Shindrell Swiftfire in Astranaar.*
  - collect **Pridewing Venom Sac** ×12 @ m1 (1669.3, 615.1, 196.8) ≈ Ashenvale 18.8,78.1 r=89；来源：Young Pridewing(40%), Pridewing Consort(40%), Pridewing Skyhunter(40%), Pridewing Patriarch(40%)
- 奖励金钱：1300c；满经验 1650 xp

#### [1024] Raene's Cleansing（等级 21，最低 18）
- 给予：Raene Wolfrunner m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6
- 交付：Shael'dryn m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2
- 任务链：前置 1023 (Raene's Cleansing)，后续 1026 (Raene's Cleansing)
- 目标原文：*Find Shael'dryn at the moonwell to the northeast.*
  - deliver **Glowing Gem** ×1 @ — r=None
- 满经验 825 xp

#### [1025] An Aggressive Defense（等级 24，最低 18）
- 给予：Raene Wolfrunner m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6
- 交付：Raene Wolfrunner m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6
- 任务链：前置 1023 (Raene's Cleansing)，后续 无
- 目标原文：*Kill 1 Den Watcher, 2 Ursas, 10 Totemics, and 12 Warriors of the Foulweald tribe, and then return to Raene Wolfrunner in Astranaar.*
  - kill **Foulweald Den Watcher** ×1 @ m1 (2360.9, -1188.5, 89.3) ≈ Ashenvale 50.1,60.2 r=25
  - kill **Foulweald Ursa** ×2 @ m1 (2372.4, -1195.8, 89.2) ≈ Ashenvale 50.2,59.9 r=25
  - kill **Foulweald Totemic** ×10 @ m1 (2231.5, -1447.4, 89.7) ≈ Ashenvale 54.6,63.5 r=67
  - kill **Foulweald Warrior** ×12 @ m1 (2252.5, -1443.9, 89.2) ≈ Ashenvale 54.5,63.0 r=133
- 奖励金钱：1700c；满经验 1950 xp

#### [1016] Elemental Bracers（等级 24，最低 20）
- 给予：Sentinel Velene Starstrike m1 (2089.5, -1171.6, 101.9) ≈ Ashenvale 49.8,67.2
- 交付：Sentinel Velene Starstrike m1 (2089.5, -1171.6, 101.9) ≈ Ashenvale 49.8,67.2
- 任务链：前置 无，后续 1017 (Mage Summoner)
- 目标原文：*Collect 5 Intact Elemental Bracers and use the Divining Scroll on them. Afterwards, bring the Divined Scroll to Sentinel Velene Starstrike at the Silverwind Refuge.*
  - collect **Divined Scroll** ×1 @ m1 (1967.1, -1105.3, None) ≈ Ashenvale 48.6,70.4 r=60
- 满经验 1950 xp

#### [1020] Orendil's Cure（等级 20，最低 20）
- 给予：Orendil Broadleaf m1 (3189.6, 175.5, 4.7) ≈ Ashenvale 26.4,38.6
- 交付：Pelturas Whitemoon m1 (2682.1, -454.8, 109.2) ≈ Ashenvale 37.4,51.8
- 任务链：前置 1010 (Bathran's Hair)，后续 无
- 目标原文：*Bring Orendil's Cure to Pelturas Whitemoon in Astranaar.*
  - deliver **Orendil's Cure** ×1 @ — r=None
- 奖励金钱：2500c；满经验 1950 xp

#### [1033] Elune's Tear（等级 22，最低 20）
- 给予：Pelturas Whitemoon m1 (2682.1, -454.8, 109.2) ≈ Ashenvale 37.4,51.8
- 交付：Pelturas Whitemoon m1 (2682.1, -454.8, 109.2) ≈ Ashenvale 37.4,51.8
- 任务链：前置 1020 (Orendil's Cure)，后续 无
- 目标原文：*Bring Elune's Tear to Pelturas in Astranaar.*
  - collect **Elune's Tear** ×1 @ m1 (2889.8, -974.3, 199.6) ≈ Ashenvale 46.4,46.4 r=25；来源：Elune's Tear(100%)
- 奖励金钱：1400c；满经验 1750 xp

#### [1034] The Ruins of Stardust（等级 23，最低 20）
- 给予：Pelturas Whitemoon m1 (2682.1, -454.8, 109.2) ≈ Ashenvale 37.4,51.8
- 交付：Pelturas Whitemoon m1 (2682.1, -454.8, 109.2) ≈ Ashenvale 37.4,51.8
- 任务链：前置 1033 (Elune's Tear)，后续 无
- 目标原文：*Bring 5 Handfuls of Stardust to Pelturas in Astranaar.*
  - collect **Handful of Stardust** ×5 @ m1 (2066.9, -220.5, 97.1) ≈ Ashenvale 33.3,67.8 r=50；来源：Stardust Covered Bush(100%)
- 奖励金钱：1500c；满经验 1850 xp

#### [1054] Culling the Threat（等级 25，最低 18）
- 给予：Raene Wolfrunner m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6
- 交付：Raene Wolfrunner m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6
- 目标原文：*Bring Dal Bloodclaw's Skull to Raene Wolfrunner in Astranaar.*
  - collect **Dal Bloodclaw's Skull** ×1 @ m1 (3337.8, -476.5, 154.5) ≈ Ashenvale 37.7,34.7 r=25；来源：Dal Bloodclaw(100%)
- 奖励金钱：1800c；满经验 2000 xp

#### [1017] Mage Summoner（等级 25，最低 20）
- 给予：Sentinel Velene Starstrike m1 (2089.5, -1171.6, 101.9) ≈ Ashenvale 49.8,67.2
- 交付：Sentinel Velene Starstrike m1 (2089.5, -1171.6, 101.9) ≈ Ashenvale 49.8,67.2
- 任务链：前置 1016 (Elemental Bracers)，后续 无
- 目标原文：*Slay Sarilus Foulborne and bring his head to Sentinel Velene Starstrike in Silverwind Refuge.*
  - collect **Sarilus Foulborne's Head** ×1 @ m1 (319.0, -2263.8, 243.1) ≈ The Barrens 48.2,19.1 r=25；来源：Sarilus Foulborne(100%)
- 满经验 2550 xp

#### [1085] On Guard in Stonetalon（等级 21，最低 17）
- 给予：Kaela Shadowspear m1 (740.0, 320.8, 63.4) ≈ Stonetalon Mountains 59.9,66.8
- 交付：Gaxim Rustfizzle m1 (730.2, 339.5, 64.5) ≈ Stonetalon Mountains 59.5,67.1
- 任务链：前置 无，后续 1071 ()
- 目标原文：*Speak to Gaxim.*
  - talk **Gaxim Rustfizzle** ×1 @ m1 (730.2, 339.5, 64.5) ≈ Stonetalon Mountains 59.5,67.1 r=5
- 满经验 170 xp

#### [1009] Ruuzel（等级 25，最低 20）
- 给予：Talen m1 (3470.0, 847.1, 5.5) ≈ Ashenvale 14.8,31.3
- 交付：Talen m1 (3470.0, 847.1, 5.5) ≈ Ashenvale 14.8,31.3
- 任务链：前置 1007 (The Ancient Statuette)，后续 无
- 目标原文：*Bring the Ring of Zoram to Talen near the Zoram Strand.*
  - collect **Ring of Zoram** ×1 @ m1 (3722.4, 913.8, 1.0) ≈ Ashenvale 13.6,24.7 r=25；来源：Lady Vespia(100%), Ruuzel(100%)
- 满经验 2250 xp

#### [1026] Raene's Cleansing（等级 27，最低 18）
- 给予：Shael'dryn m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2
- 交付：Shael'dryn m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2
- 任务链：前置 1024 (Raene's Cleansing)，后续 1027 (Raene's Cleansing)
- 目标原文：*Find the Wooden Key and a piece of Dartol's Rod before returning to Shael'dryn at the moonwell.*
  - collect **Iron Shaft** ×1 @ m1 (3312.3, -1438.0, 176.3) ≈ Ashenvale 54.4,35.4 r=25；来源：Worn Chest(100%)
- 满经验 2200 xp

#### [1027] Raene's Cleansing（等级 28，最低 18）
- 给予：Shael'dryn m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2
- 交付：Shael'dryn m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2
- 任务链：前置 1026 (Raene's Cleansing)，后续 1028 (Raene's Cleansing)
- 目标原文：*Find the final piece of Dartol's Rod and return to Shael'dryn at the moonwell.*
  - collect **Iron Pommel** ×1 @ m1 (1892.6, -2545.9, None) ≈ Ashenvale 73.6,72.3 r=60
- 满经验 2300 xp

#### [1028] Raene's Cleansing（等级 28，最低 18）
- 给予：Shael'dryn m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2
- 交付：Hidden Shrine m1 (2781.9, -1549.6, 261.6) ≈ Ashenvale 56.4,49.2
- 任务链：前置 1027 (Raene's Cleansing)，后续 1055 (Raene's Cleansing)
- 目标原文：*Find the hidden shrine and re-enchant Dartol's Rod.*
  - deliver **Reconstructed Rod** ×1 @ — r=None
- 满经验 1700 xp

#### [1055] Raene's Cleansing（等级 28，最低 18）
- 给予：Hidden Shrine m1 (2781.9, -1549.6, 261.6) ≈ Ashenvale 56.4,49.2
- 交付：Shael'dryn m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2
- 任务链：前置 1028 (Raene's Cleansing)，后续 1029 (Raene's Cleansing)
- 目标原文：*Return to Shael'dryn at the moonwell.*
  - talk **Shael'dryn** ×1 @ m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2 r=5
- 满经验 230 xp

#### [1029] Raene's Cleansing（等级 28，最低 18）
- 给予：Shael'dryn m1 (2896.5, -1387.2, 208.1) ≈ Ashenvale 53.5,46.2
- 交付：Raene Wolfrunner m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6
- 任务链：前置 1055 (Raene's Cleansing)，后续 1030 (Raene's Cleansing)
- 目标原文：*Return to Raene Wolfrunner in Astranaar.*
  - talk **Raene Wolfrunner** ×1 @ m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6 r=5
- 满经验 230 xp

#### [1030] Raene's Cleansing（等级 28，最低 18）
- 给予：Raene Wolfrunner m1 (2767.2, -411.6, 111.5) ≈ Ashenvale 36.6,49.6
- 交付：Krolg m1 (1787.1, -1232.0, 150.9) ≈ Ashenvale 50.8,75.1
- 任务链：前置 1029 (Raene's Cleansing)，后续 1045 (Raene's Cleansing)
- 目标原文：*Find an uncorrupted furbolg, and using the power of Dartol's Rod of Transformation, speak to him.*
  - talk **Krolg** ×1 @ m1 (1787.1, -1232.0, 150.9) ≈ Ashenvale 50.8,75.1 r=5
- 满经验 1700 xp

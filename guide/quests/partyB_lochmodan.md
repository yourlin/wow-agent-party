# Party B 任务路线：Loch Modan
成员：Dwarf Warrior、Gnome Mage
> 本文件由 cmangos classic-db（1.12.1）自动生成的路线 + 人工说明组成。所有坐标是**服务器世界坐标**（map, x, y, z），可直接给 bot 寻路；后面的 `≈ Zone px,py` 是换算出的地图百分比，方便人类对照 wowhead/Questie。`est_level` 是模拟估算（假设任务经验约占总经验55%，其余来自顺路杀怪），bot 应以真实等级为准：**任务等级 > 当前等级+3（两人队）/ +4（三人队）就先跳过**。

## B3 — Loch Modan（任务等级窗口 9-20，目标等级 16）
**枢纽**：Mountaineer Kadrell。模拟结束时预计等级 ≈ 16.4，完成任务累计 73 个。

**区域说明 / 危险区域**：Thelsamar（塞尔萨玛）枢纽：飞行点 Thorgrum Borrelson (-5424.9,-2929.9)、Innkeeper Hearthstove、Mountaineer Kadrell。危险：东边 **Mo'grosh Stronghold**（Mo'grosh 食人魔 18-21，Chok'sul 精英）；Stonesplinter Valley trogg 群；Ironband's Excavation 的 trogg；南边 Algaz Gate 去 Badlands（35+）；北面 Dun Algaz 隧道出口之后是 Wetlands（20+）。

**Thelsamar 服务 NPC**（innkeeper/飞行点/修理/训练师/杂货）：

| NPC | 职能 | 世界坐标 |
|---|---|---|
| Thorgrum Borrelson | Gryphon Master flight_master | m0 (-5424.9, -2929.9, 347.6) |
| Innkeeper Hearthstove | Innkeeper innkeeper,vendor | m0 (-5377.9, -2973.9, 323.3) |
| Morhan Coppertongue | Metalsmith repair,vendor | m0 (-5343.7, -2932.1, 324.4) |
| Vrok Blunderblast | Gunsmith repair,vendor | m0 (-5286.9, -2982.0, 341.8) |
| Honni Goldenoat | Baker vendor | m0 (-5402.3, -2968.1, 321.3) |
| Yanni Stoutheart | General Supplies vendor | m0 (-5381.9, -2952.5, 322.1) |

### 步骤（按顺序执行）

| # | 动作 | 任务 (id) | NPC / 目标 | 世界坐标 | 估计等级 | 备注 |
|---|---|---|---|---|---|---|
| 1 | **前往** | — | Loch Modan（Mountaineer Kadrell） | m0 (-5367.6, -2936.2, 327.6) ≈ Loch Modan 34.2,47.8 | 11.3 | Go east along the Dun Morogh road past the Gate (South Gate Outpost) into Loch Modan; follow road north to Thelsamar. Ironforge FP: Gryth Thurden; Thelsamar FP: Thorgrum Borrelson. |
| 2 | 接 | Rat Catching (416) [L11] | Mountaineer Kadrell | m0 (-5367.6, -2936.2, 327.6) ≈ Loch Modan 34.2,47.8 | 11.3 |  |
| 3 | 接 | Thelsamar Blood Sausages (418) [L11] | Vidra Hearthstove | m0 (-5394.1, -2954.4, 322.1) ≈ Loch Modan 34.8,49.3 | 11.3 |  |
| 4 | 接 | Honor Students (6387) [L10] | Brock Stoneseeker | m0 (-5366.9, -3014.9, 319.6) ≈ Loch Modan 37.0,47.8 | 11.3 |  |
| 5 | 交 | Honor Students (6387) | Thorgrum Borrelson | m0 (-5424.9, -2929.9, 347.6) ≈ Loch Modan 33.9,51.0 | →11.4 | +210xp  |
| 6 | 接 | Ride to Ironforge (6391) [L10] | Thorgrum Borrelson | m0 (-5424.9, -2929.9, 347.6) ≈ Loch Modan 33.9,51.0 | 11.4 |  |
| 7 | 做 | Thelsamar Blood Sausages (418) | collect Boar Intestines ×3 | m0 (-5127.9, -2996.2, 330.7) ≈ Loch Modan 36.3,34.8 r=95 | 11.4 | |
| 8 | 做 | Rat Catching (416) | collect Tunnel Rat Ear ×12 | m0 (-4830.4, -3024.4, 313.4) ≈ Loch Modan 37.4,18.6 r=137 | 11.4 | |
| 9 | 接 | Stormpike's Order (1338) [L14] | Mountaineer Stormpike | m0 (-4825.9, -2676.8, 341.2) ≈ Loch Modan 24.8,18.4 | 11.4 |  |
| 10 | 交 | Rat Catching (416) | Mountaineer Kadrell | m0 (-5367.6, -2936.2, 327.6) ≈ Loch Modan 34.2,47.8 | →11.5 | +875xp Warrior→Burnt Hide Bracers; Mage→Cavalier's Boots |
| 11 | 接 | The Trogg Threat (267) [L12] | Captain Rugelfuss | m0 (-5842.8, -2634.6, 323.1) ≈ Loch Modan 23.2,73.7 | 11.5 |  |
| 12 | 接 | In Defense of the King's Lands (224) [L12] | Mountaineer Cobbleflint | m0 (-5832.7, -2602.5, 314.1) ≈ Loch Modan 22.1,73.1 | 11.5 |  |
| 13 | 做 | In Defense of the King's Lands (224) | kill Stonesplinter Trogg ×10 | m0 (-5858.0, -2883.5, 366.8) ≈ Loch Modan 32.3,74.5 r=86 | 11.5 | |
| 14 | 做 | In Defense of the King's Lands (224) | kill Stonesplinter Scout ×10 | m0 (-5873.8, -2899.7, 366.9) ≈ Loch Modan 32.8,75.4 r=101 | 11.5 | |
| 15 | 做 | The Trogg Threat (267) | collect Trogg Stone Tooth ×8 | m0 (-5915.0, -2901.7, 367.5) ≈ Loch Modan 32.9,77.6 r=137 | 11.5 | |
| 16 | 交 | The Trogg Threat (267) | Captain Rugelfuss | m0 (-5842.8, -2634.6, 323.1) ≈ Loch Modan 23.2,73.7 | →11.7 | +900xp  |
| 17 | 交 | In Defense of the King's Lands (224) | Mountaineer Cobbleflint | m0 (-5832.7, -2602.5, 314.1) ≈ Loch Modan 22.1,73.1 | →11.9 | +900xp  |
| 18 | 做 | Thelsamar Blood Sausages (418) | collect Bear Meat ×3 | m0 (-5253.3, -3965.9, 329.0) ≈ Loch Modan 71.5,41.6 r=148 | 11.9 | |
| 19 | 做 | Thelsamar Blood Sausages (418) | collect Spider Ichor ×3 | m0 (-3838.4, -2407.5, 26.1) ≈ Wetlands 48.8,61.3 r=115 | 11.9 | |
| 20 | 交 | Ride to Ironforge (6391) | Golnir Bouldertoe | m0 (-4708.1, -1120.9, 504.5) ≈ Ironforge 51.5,26.3 | →12.0 | +420xp  |
| 21 | 接 | Gryth Thurden (6388) [L10] | Golnir Bouldertoe | m0 (-4708.1, -1120.9, 504.5) ≈ Ironforge 51.5,26.3 | 12.0 |  |
| 22 | 交 | Gryth Thurden (6388) | Gryth Thurden | m0 (-4821.1, -1152.4, 502.3) ≈ Ironforge 55.5,47.7 | →12.0 | +210xp  |
| 23 | 接 | Return to Brock (6392) [L10] | Gryth Thurden | m0 (-4821.1, -1152.4, 502.3) ≈ Ironforge 55.5,47.7 | 12.0 |  |
| 24 | 接 | Filthy Paws (307) [L15] | Mountaineer Stormpike | m0 (-4825.9, -2676.8, 341.2) ≈ Loch Modan 24.8,18.4 | 12.0 |  |
| 25 | 做 | Filthy Paws (307) | collect Miners' Gear ×4 | m0 (-4934.6, -2972.7, 317.7) ≈ Loch Modan 35.5,24.3 r=53 | 12.0 | |
| 26 | 交 | Filthy Paws (307) | Mountaineer Stormpike | m0 (-4825.9, -2676.8, 341.2) ≈ Loch Modan 24.8,18.4 | →12.3 | +1350xp Warrior→Ironplate Buckler; Mage→Robe of the Keeper |
| 27 | 接 | Mountaineer Stormpike's Task (1339) [L15] | Mountaineer Kadrell | m0 (-5367.6, -2936.2, 327.6) ≈ Loch Modan 34.2,47.8 | 12.3 |  |
| 28 | 交 | Thelsamar Blood Sausages (418) | Vidra Hearthstove | m0 (-5394.1, -2954.4, 322.1) ≈ Loch Modan 34.8,49.3 | →12.4 | +875xp  |
| 29 | 交 | Return to Brock (6392) | Brock Stoneseeker | m0 (-5366.9, -3014.9, 319.6) ≈ Loch Modan 37.0,47.8 | →12.6 | +1050xp  |
| 30 | 接 | In Defense of the King's Lands (237) [L15] | Mountaineer Gravelgaw | m0 (-5893.0, -2643.0, 311.0) ≈ Loch Modan 23.5,76.4 | 12.6 |  |
| 31 | 做 | In Defense of the King's Lands (237) | kill Stonesplinter Seer ×10 | m0 (-6049.3, -2894.0, 401.7) ≈ Loch Modan 32.6,84.9 r=128 | 12.6 | |
| 32 | 做 | In Defense of the King's Lands (237) | kill Stonesplinter Skullthumper ×10 | m0 (-6054.1, -2911.1, 402.3) ≈ Loch Modan 33.3,85.2 r=127 | 12.6 | |
| 33 | 交 | In Defense of the King's Lands (237) | Mountaineer Gravelgaw | m0 (-5893.0, -2643.0, 311.0) ≈ Loch Modan 23.5,76.4 | →12.8 | +1050xp  |
| 34 | 接 | In Defense of the King's Lands (263) [L15] | Mountaineer Wallbang | m0 (-5858.2, -2641.2, 309.2) ≈ Loch Modan 23.5,74.5 | 12.8 |  |
| 35 | 做 | In Defense of the King's Lands (263) | kill Stonesplinter Bonesnapper ×10 | m0 (-6176.8, -2976.2, 387.8) ≈ Loch Modan 35.6,91.8 r=65 | 12.8 | |
| 36 | 做 | In Defense of the King's Lands (263) | kill Stonesplinter Shaman ×10 | m0 (-6176.9, -2986.9, 388.6) ≈ Loch Modan 36.0,91.8 r=71 | 12.8 | |
| 37 | 交 | In Defense of the King's Lands (263) | Mountaineer Wallbang | m0 (-5858.2, -2641.2, 309.2) ≈ Loch Modan 23.5,74.5 | →13.0 | +1050xp  |
| 38 | 交 | Mountaineer Stormpike's Task (1339) | Mountaineer Stormpike | m0 (-4825.9, -2676.8, 341.2) ≈ Loch Modan 24.8,18.4 | →13.1 | +550xp  |
| 39 | 接 | Bingles' Missing Supplies (2038) [L15] | Bingles Blastenheimer | m0 (-5369.0, -3747.0, 304.8) ≈ Loch Modan 63.6,47.9 | 13.1 |  |
| 40 | 接 | Excavation Progress Report (298) [L15] | Prospector Ironband | m0 (-5694.6, -3812.4, 321.7) ≈ Loch Modan 65.9,65.6 | 13.1 |  |
| 41 | 接 | Crocolisk Hunting (385) [L15] | Marek Ironheart | m0 (-5621.8, -4248.9, 408.0) ≈ Loch Modan 81.8,61.7 | 13.1 |  |
| 42 | 接 | A Hunter's Boast (257) [L16] | Daryl the Youngling | m0 (-5691.6, -4296.1, 407.8) ≈ Loch Modan 83.5,65.5 | 13.1 | timed 900s |
| 43 | 做 | A Hunter's Boast (257) | kill Mountain Buzzard ×6 | m0 (-5812.4, -4067.3, 380.5) ≈ Loch Modan 75.2,72.0 r=133 | 13.1 | |
| 44 | 交 | A Hunter's Boast (257) | Daryl the Youngling | m0 (-5691.6, -4296.1, 407.8) ≈ Loch Modan 83.5,65.5 | →13.2 | +875xp Warrior→Daryl's Hunting Rifle; Mage→Daryl's Hunting Rifle |
| 45 | 做 | Crocolisk Hunting (385) | collect Crocolisk Meat ×5 | m0 (-5180.6, -3547.5, 299.2) ≈ Loch Modan 56.3,37.7 r=115 | 13.2 | |
| 46 | 做 | Crocolisk Hunting (385) | collect Crocolisk Skin ×6 | m0 (-5180.6, -3547.5, 299.2) ≈ Loch Modan 56.3,37.7 r=115 | 13.2 | |
| 47 | 做 | Bingles' Missing Supplies (2038) | collect Bingles' Blastencapper ×1 | m0 (-4976.8, -3489.2, 305.5) ≈ Loch Modan 54.2,26.6 r=25 | 13.2 | |
| 48 | 做 | Bingles' Missing Supplies (2038) | collect Bingles' Hammer ×1 | m0 (-4930.6, -3422.0, 304.5) ≈ Loch Modan 51.8,24.1 r=25 | 13.2 | |
| 49 | 做 | Bingles' Missing Supplies (2038) | collect Bingles' Screwdriver ×1 | m0 (-4864.8, -3328.1, 304.8) ≈ Loch Modan 48.4,20.5 r=25 | 13.2 | |
| 50 | 做 | Bingles' Missing Supplies (2038) | collect Bingles' Wrench ×1 | m0 (-5041.0, -3337.8, 299.2) ≈ Loch Modan 48.7,30.1 r=25 | 13.2 | |
| 51 | 交 | Excavation Progress Report (298) | Jern Hornhelm | m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4 | →13.3 | +270xp  |
| 52 | 接 | Report to Ironforge (301) [L15] | Jern Hornhelm | m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4 | 13.3 |  |
| 53 | 交 | Bingles' Missing Supplies (2038) | Bingles Blastenheimer | m0 (-5369.0, -3747.0, 304.8) ≈ Loch Modan 63.6,47.9 | →13.4 | +1050xp  |
| 54 | 交 | Crocolisk Hunting (385) | Marek Ironheart | m0 (-5621.8, -4248.9, 408.0) ≈ Loch Modan 81.8,61.7 | →13.6 | +1050xp  |
| 55 | 交 | Report to Ironforge (301) | Prospector Stormpike | m0 (-4631.2, -1303.7, 503.5) ≈ Ironforge 74.6,11.7 | →13.7 | +550xp  |
| 56 | 接 | Powder to Ironband (302) [L15] | Prospector Stormpike | m0 (-4631.2, -1303.7, 503.5) ≈ Ironforge 74.6,11.7 | 13.7 |  |
| 57 | 交 | Powder to Ironband (302) | Jern Hornhelm | m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4 | →13.7 | +270xp  |
| 58 | 接 | Resupplying the Excavation (273) [L15] | Jern Hornhelm | m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4 | 13.7 | scripted_event (explore/escort/script) |
| 59 | 交 | Resupplying the Excavation (273) | Huldar | m0 (-5762.8, -3433.4, 305.8) ≈ Loch Modan 52.2,69.3 | →13.8 | +270xp  |
| 60 | 接 | After the Ambush (454) [L15] | Huldar | m0 (-5762.8, -3433.4, 305.8) ≈ Loch Modan 52.2,69.3 | 13.8 |  |
| 61 | 交 | After the Ambush (454) | Miran | m0 (-5764.8, -3433.9, 305.9) ≈ Loch Modan 52.2,69.4 | →13.8 | +110xp  |
| 62 | 接 | Protecting the Shipment (309) [L15] | Miran | m0 (-5764.8, -3433.9, 305.9) ≈ Loch Modan 52.2,69.4 | 13.8 | scripted_event (explore/escort/script) |
| 63 | 做 | Protecting the Shipment (309) | explore area trigger ×1 | m0 (-5692.5, -3799.5, None) ≈ Loch Modan 65.5,65.5 r=40 | 13.8 | |
| 64 | 交 | Protecting the Shipment (309) | Prospector Ironband | m0 (-5694.6, -3812.4, 321.7) ≈ Loch Modan 65.9,65.6 | →14.0 | +1050xp Warrior→Mud Stompers; Mage→Foreman Belt |
| 65 | **刷怪** | — | Stonesplinter Seer (L13-14) | m0 (-6049.3, -2894.0, 401.7) ≈ Loch Modan 32.6,84.9 r=128 | 14.0 | 刷到 14 级再继续（任务不够时的补充） |
| 66 | 接 | In Defense of the King's Lands (217) [L17] | Captain Rugelfuss | m0 (-5842.8, -2634.6, 323.1) ≈ Loch Modan 23.2,73.7 | 14.0 |  |
| 67 | 做 | In Defense of the King's Lands (217) | kill Brawler ×1 | m0 (-6153.3, -2949.1, 411.8) ≈ Loch Modan 34.6,90.6 r=25 | 14.0 | |
| 68 | 做 | In Defense of the King's Lands (217) | kill Grawmug ×1 | m0 (-6151.4, -2952.8, 411.5) ≈ Loch Modan 34.8,90.4 r=25 | 14.0 | |
| 69 | 做 | In Defense of the King's Lands (217) | kill Gnasher ×1 | m0 (-6158.1, -2951.3, 410.7) ≈ Loch Modan 34.7,90.8 r=25 | 14.0 | |
| 70 | 交 | In Defense of the King's Lands (217) | Captain Rugelfuss | m0 (-5842.8, -2634.6, 323.1) ≈ Loch Modan 23.2,73.7 | →14.2 | +1600xp Warrior→Dwarven Defender; Mage→Lucky Trousers |
| 71 | 接 | A Hunter's Challenge (258) [L17] | Daryl the Youngling | m0 (-5691.6, -4296.1, 407.8) ≈ Loch Modan 83.5,65.5 | 14.2 | timed 720s |
| 72 | 做 | A Hunter's Challenge (258) | kill Elder Mountain Boar ×5 | m0 (-5200.2, -3745.0, 312.9) ≈ Loch Modan 63.5,38.7 r=98 | 14.2 | |
| 73 | 交 | A Hunter's Challenge (258) | Daryl the Youngling | m0 (-5691.6, -4296.1, 407.8) ≈ Loch Modan 83.5,65.5 | →14.4 | +950xp  |
| 74 | **刷怪** | — | Stonesplinter Seer (L13-14) | m0 (-6049.3, -2894.0, 401.7) ≈ Loch Modan 32.6,84.9 r=128 | 14.4 | 刷到 15 级再继续（任务不够时的补充） |
| 75 | 接 | Ironband's Excavation (436) [L18] | Jern Hornhelm | m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4 | 15.0 |  |
| 76 | 接 | Gathering Idols (297) [L18] | Magmar Fellhew | m0 (-5713.8, -3783.8, 323.0) ≈ Loch Modan 64.9,66.7 | 15.0 |  |
| 77 | 交 | Ironband's Excavation (436) | Magmar Fellhew | m0 (-5713.8, -3783.8, 323.0) ≈ Loch Modan 64.9,66.7 | →15.0 | +340xp  |
| 78 | 做 | Gathering Idols (297) | collect Carved Stone Idol ×8 | m0 (-5668.6, -3927.1, 325.2) ≈ Loch Modan 70.1,64.2 r=85 | 15.0 | |
| 79 | 交 | Gathering Idols (297) | Magmar Fellhew | m0 (-5713.8, -3783.8, 323.0) ≈ Loch Modan 64.9,66.7 | →15.2 | +1350xp Warrior→Trogg Slicer; Mage→Dwarven Flamestick |
| 80 | **刷怪** | — | Mangy Mountain Boar (L14-15) | m0 (-5611.0, -3704.4, 313.9) ≈ Loch Modan 62.0,61.1 r=115 | 15.2 | 刷到 16 级再继续（任务不够时的补充） |
| 81 | 接 | Mercenaries (255) [L19] | Magistrate Bluntnose | m0 (-5305.5, -2948.0, 334.2) ≈ Loch Modan 34.6,44.5 | 16.0 | group/elite (suggested 0 players) |
| 82 | 接 | A Dark Threat Looms (250) [L18] | Chief Engineer Hinderweir VII | m0 (-4737.9, -3263.9, 310.3) ≈ Loch Modan 46.0,13.6 | 16.0 |  |
| 83 | 交 | A Dark Threat Looms (250) | Suspicious Barrel | m0 (-4731.0, -3539.8, 302.7) ≈ Loch Modan 56.1,13.2 | →16.1 | +675xp  |
| 84 | 接 | A Dark Threat Looms (199) [L18] | Suspicious Barrel | m0 (-4731.0, -3539.8, 302.7) ≈ Loch Modan 56.1,13.2 | 16.1 |  |
| 85 | 交 | A Dark Threat Looms (199) | Chief Engineer Hinderweir VII | m0 (-4737.9, -3263.9, 310.3) ≈ Loch Modan 46.0,13.6 | →16.2 | +1350xp  |
| 86 | 接 | A Dark Threat Looms (161) [L18] | Chief Engineer Hinderweir VII | m0 (-4737.9, -3263.9, 310.3) ≈ Loch Modan 46.0,13.6 | 16.2 |  |
| 87 | 做 | Mercenaries (255) | kill Mo'grosh Ogre ×4 | m0 (-4961.5, -3899.8, 305.2) ≈ Loch Modan 69.1,25.8 r=152 | 16.2 | |
| 88 | 做 | Mercenaries (255) | kill Mo'grosh Enforcer ×4 | m0 (-4955.8, -3924.1, 306.7) ≈ Loch Modan 70.0,25.5 r=119 | 16.2 | |
| 89 | 做 | Mercenaries (255) | kill Mo'grosh Brute ×4 | m0 (-4804.7, -4090.7, 309.7) ≈ Loch Modan 76.0,17.2 r=111 | 16.2 | |
| 90 | 交 | Mercenaries (255) | Magistrate Bluntnose | m0 (-5305.5, -2948.0, 334.2) ≈ Loch Modan 34.6,44.5 | →16.4 | +1800xp  |

### 任务详情

#### [416] Rat Catching（等级 11，最低 10）
- 给予：Mountaineer Kadrell m0 (-5367.6, -2936.2, 327.6) ≈ Loch Modan 34.2,47.8
- 交付：Mountaineer Kadrell m0 (-5367.6, -2936.2, 327.6) ≈ Loch Modan 34.2,47.8
- 目标原文：*Bring 12 Tunnel Rat Ears to Mountaineer Kadrell in Thelsamar.*
  - collect **Tunnel Rat Ear** ×12 @ m0 (-4830.4, -3024.4, 313.4) ≈ Loch Modan 37.4,18.6 r=137；来源：Tunnel Rat Vermin(50%), Tunnel Rat Forager(50%), Tunnel Rat Kobold(50%), Tunnel Rat Scout(50%)
- 奖励选择：Warrior → Burnt Hide Bracers；Mage → Cavalier's Boots
- 奖励金钱：400c；满经验 875 xp

#### [418] Thelsamar Blood Sausages（等级 11，最低 7）
- 给予：Vidra Hearthstove m0 (-5394.1, -2954.4, 322.1) ≈ Loch Modan 34.8,49.3
- 交付：Vidra Hearthstove m0 (-5394.1, -2954.4, 322.1) ≈ Loch Modan 34.8,49.3
- 目标原文：*Bring 3 pieces of Bear Meat, 3 Boar Intestines, and 3 Spider Ichor to Vidra Hearthstove in Thelsamar.*
  - collect **Boar Intestines** ×3 @ m0 (-5127.9, -2996.2, 330.7) ≈ Loch Modan 36.3,34.8 r=95；来源：Elder Mountain Boar(38.7%), Mangy Mountain Boar(37.1%), Mountain Boar(31.6%)
  - collect **Bear Meat** ×3 @ m0 (-5253.3, -3965.9, 329.0) ≈ Loch Modan 71.5,41.6 r=148；来源：Black Bear Patriarch(44.6%), Grizzled Black Bear(44.3%), Elder Black Bear(41.9%), Ol' Sooty(38.1%)
  - collect **Spider Ichor** ×3 @ m0 (-3838.4, -2407.5, 26.1) ≈ Wetlands 48.8,61.3 r=115；来源：Leech Widow(46.7%), Cave Stalker(44.8%), Leech Stalker(44.5%), Wood Lurker(38.2%)
- 奖励金钱：400c；满经验 875 xp

#### [6387] Honor Students（等级 10，最低 10）
- 给予：Brock Stoneseeker m0 (-5366.9, -3014.9, 319.6) ≈ Loch Modan 37.0,47.8
- 交付：Thorgrum Borrelson m0 (-5424.9, -2929.9, 347.6) ≈ Loch Modan 33.9,51.0
- 任务链：前置 无，后续 6391 (Ride to Ironforge)
- 目标原文：*Bring Brock's List to Thorgrum Borrelson in Thelsamar.*
  - deliver **Brock's List** ×1 @ — r=None
- 满经验 210 xp

#### [6391] Ride to Ironforge（等级 10，最低 10）
- 给予：Thorgrum Borrelson m0 (-5424.9, -2929.9, 347.6) ≈ Loch Modan 33.9,51.0
- 交付：Golnir Bouldertoe m0 (-4708.1, -1120.9, 504.5) ≈ Ironforge 51.5,26.3
- 任务链：前置 6387 (Honor Students)，后续 6388 (Gryth Thurden)
- 目标原文：*Buy a gryphon to Ironforge from the gryphon master Thorgrum Borrelson, then bring Brock's List to Golnir Bouldertoe in Ironforge.*
  - deliver **Brock's List** ×1 @ — r=None
- 奖励金钱：175c；满经验 420 xp

#### [1338] Stormpike's Order（等级 14，最低 9）
- 给予：Mountaineer Stormpike m0 (-4825.9, -2676.8, 341.2) ≈ Loch Modan 24.8,18.4
- 交付：Furen Longbeard m0 (-8427.1, 600.1, 94.7) ≈ Stormwind City 58.1,16.5
- 目标原文：*Bring Stormpike's Request to Furen Longbeard in Stormwind.*
  - deliver **Stormpike's Request** ×1 @ — r=None
- 奖励金钱：600c；满经验 975 xp

#### [267] The Trogg Threat（等级 12，最低 10）
- 给予：Captain Rugelfuss m0 (-5842.8, -2634.6, 323.1) ≈ Loch Modan 23.2,73.7
- 交付：Captain Rugelfuss m0 (-5842.8, -2634.6, 323.1) ≈ Loch Modan 23.2,73.7
- 目标原文：*Bring 8 Trogg Stone Teeth to Captain Rugelfuss in the southern guard tower.*
  - collect **Trogg Stone Tooth** ×8 @ m0 (-5915.0, -2901.7, 367.5) ≈ Loch Modan 32.9,77.6 r=137；来源：Stonesplinter Scout(50%), Stonesplinter Trogg(50%), Stonesplinter Skullthumper(50%), Stonesplinter Seer(50%)
- 奖励金钱：500c；满经验 900 xp

#### [224] In Defense of the King's Lands（等级 12，最低 10）
- 给予：Mountaineer Cobbleflint m0 (-5832.7, -2602.5, 314.1) ≈ Loch Modan 22.1,73.1
- 交付：Mountaineer Cobbleflint m0 (-5832.7, -2602.5, 314.1) ≈ Loch Modan 22.1,73.1
- 目标原文：*Mountaineer Cobbleflint of the southern guard tower wants you to kill 10 Stonesplinter Troggs and 10 Stonesplinter Scouts.*
  - kill **Stonesplinter Trogg** ×10 @ m0 (-5858.0, -2883.5, 366.8) ≈ Loch Modan 32.3,74.5 r=86
  - kill **Stonesplinter Scout** ×10 @ m0 (-5873.8, -2899.7, 366.9) ≈ Loch Modan 32.8,75.4 r=101
- 奖励金钱：500c；满经验 900 xp

#### [6388] Gryth Thurden（等级 10，最低 10）
- 给予：Golnir Bouldertoe m0 (-4708.1, -1120.9, 504.5) ≈ Ironforge 51.5,26.3
- 交付：Gryth Thurden m0 (-4821.1, -1152.4, 502.3) ≈ Ironforge 55.5,47.7
- 任务链：前置 6391 (Ride to Ironforge)，后续 6392 (Return to Brock)
- 目标原文：*Bring the Honorary Picks to Gryth Thurden in Ironforge.*
  - deliver **Honorary Picks** ×1 @ — r=None
- 满经验 210 xp

#### [6392] Return to Brock（等级 10，最低 10）
- 给予：Gryth Thurden m0 (-4821.1, -1152.4, 502.3) ≈ Ironforge 55.5,47.7
- 交付：Brock Stoneseeker m0 (-5366.9, -3014.9, 319.6) ≈ Loch Modan 37.0,47.8
- 任务链：前置 6388 (Gryth Thurden)，后续 无
- 目标原文：*Buy a gryphon to Thelsamar from the gryphon master Gryth Thurden, then bring the Honorary Picks to Brock Stoneseeker in Thelsamar.*
  - deliver **Honorary Picks** ×1 @ — r=None
- 奖励金钱：350c；满经验 1050 xp

#### [307] Filthy Paws（等级 15，最低 9）
- 给予：Mountaineer Stormpike m0 (-4825.9, -2676.8, 341.2) ≈ Loch Modan 24.8,18.4
- 交付：Mountaineer Stormpike m0 (-4825.9, -2676.8, 341.2) ≈ Loch Modan 24.8,18.4
- 目标原文：*Go to the Silver Stream Mine and collect 4 loads of Miners' Gear.  Return to Mountaineer Stormpike.*
  - collect **Miners' Gear** ×4 @ m0 (-4934.6, -2972.7, 317.7) ≈ Loch Modan 35.5,24.3 r=53；来源：Miners' League Crates(100%)
- 奖励选择：Warrior → Ironplate Buckler；Mage → Robe of the Keeper
- 满经验 1350 xp

#### [1339] Mountaineer Stormpike's Task（等级 15，最低 9）
- 给予：Mountaineer Kadrell m0 (-5367.6, -2936.2, 327.6) ≈ Loch Modan 34.2,47.8
- 交付：Mountaineer Stormpike m0 (-4825.9, -2676.8, 341.2) ≈ Loch Modan 24.8,18.4
- 任务链：前置 无，后续 1338 (Stormpike's Order)
- 目标原文：*Speak with Mountaineer Stormpike.*
  - talk **Mountaineer Stormpike** ×1 @ m0 (-4825.9, -2676.8, 341.2) ≈ Loch Modan 24.8,18.4 r=5
- 满经验 550 xp

#### [237] In Defense of the King's Lands（等级 15，最低 10）
- 给予：Mountaineer Gravelgaw m0 (-5893.0, -2643.0, 311.0) ≈ Loch Modan 23.5,76.4
- 交付：Mountaineer Gravelgaw m0 (-5893.0, -2643.0, 311.0) ≈ Loch Modan 23.5,76.4
- 任务链：前置 224 (In Defense of the King's Lands)，后续 无
- 目标原文：*Mountaineer Gravelgaw in the southern guard tower wants you to kill 10 Stonesplinter Skullthumpers and 10 Stonesplinter Seers and report back to him.*
  - kill **Stonesplinter Skullthumper** ×10 @ m0 (-6054.1, -2911.1, 402.3) ≈ Loch Modan 33.3,85.2 r=127
  - kill **Stonesplinter Seer** ×10 @ m0 (-6049.3, -2894.0, 401.7) ≈ Loch Modan 32.6,84.9 r=128
- 奖励金钱：700c；满经验 1050 xp

#### [263] In Defense of the King's Lands（等级 15，最低 10）
- 给予：Mountaineer Wallbang m0 (-5858.2, -2641.2, 309.2) ≈ Loch Modan 23.5,74.5
- 交付：Mountaineer Wallbang m0 (-5858.2, -2641.2, 309.2) ≈ Loch Modan 23.5,74.5
- 任务链：前置 237 (In Defense of the King's Lands)，后续 无
- 目标原文：*Mountaineer Wallbang in the southern guard tower wants you to kill 10 Stonesplinter Shaman and 10 Stonesplinter Bonesnappers.*
  - kill **Stonesplinter Shaman** ×10 @ m0 (-6176.9, -2986.9, 388.6) ≈ Loch Modan 36.0,91.8 r=71
  - kill **Stonesplinter Bonesnapper** ×10 @ m0 (-6176.8, -2976.2, 387.8) ≈ Loch Modan 35.6,91.8 r=65
- 奖励金钱：700c；满经验 1050 xp

#### [2038] Bingles' Missing Supplies（等级 15，最低 12）
- 给予：Bingles Blastenheimer m0 (-5369.0, -3747.0, 304.8) ≈ Loch Modan 63.6,47.9
- 交付：Bingles Blastenheimer m0 (-5369.0, -3747.0, 304.8) ≈ Loch Modan 63.6,47.9
- 目标原文：*Find and return Bingles' supplies:  Bingles' Wrench, Bingles' Screwdriver, Bingles' Hammer, and Bingles' Blastencapper.*
  - collect **Bingles' Wrench** ×1 @ m0 (-5041.0, -3337.8, 299.2) ≈ Loch Modan 48.7,30.1 r=25；来源：Bingles's Toolbucket(100%)
  - collect **Bingles' Screwdriver** ×1 @ m0 (-4864.8, -3328.1, 304.8) ≈ Loch Modan 48.4,20.5 r=25；来源：Bingles's Toolbucket(100%)
  - collect **Bingles' Hammer** ×1 @ m0 (-4930.6, -3422.0, 304.5) ≈ Loch Modan 51.8,24.1 r=25；来源：Bingles's Toolbucket(100%)
  - collect **Bingles' Blastencapper** ×1 @ m0 (-4976.8, -3489.2, 305.5) ≈ Loch Modan 54.2,26.6 r=25；来源：Bingles's Blastencapper(100%)
- 奖励金钱：700c；满经验 1050 xp

#### [298] Excavation Progress Report（等级 15，最低 10）
- 给予：Prospector Ironband m0 (-5694.6, -3812.4, 321.7) ≈ Loch Modan 65.9,65.6
- 交付：Jern Hornhelm m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4
- 任务链：前置 无，后续 301 (Report to Ironforge)
- 目标原文：*Bring Ironband's Progress Report to Jern Hornhelm in Thelsamar.*
  - deliver **Ironband's Progress Report** ×1 @ — r=None
- 满经验 270 xp

#### [385] Crocolisk Hunting（等级 15，最低 10）
- 给予：Marek Ironheart m0 (-5621.8, -4248.9, 408.0) ≈ Loch Modan 81.8,61.7
- 交付：Marek Ironheart m0 (-5621.8, -4248.9, 408.0) ≈ Loch Modan 81.8,61.7
- 目标原文：*Get 5 pieces of Crocolisk Meat and 6 Crocolisk Skins for Marek Ironheart at the Farstrider Lodge.*
  - collect **Crocolisk Meat** ×5 @ m0 (-5180.6, -3547.5, 299.2) ≈ Loch Modan 56.3,37.7 r=115；来源：Loch Crocolisk(43.6%), Large Loch Crocolisk(26.9%), Young Wetlands Crocolisk(0.0%)
  - collect **Crocolisk Skin** ×6 @ m0 (-5180.6, -3547.5, 299.2) ≈ Loch Modan 56.3,37.7 r=115；来源：Loch Crocolisk(80%), Large Loch Crocolisk(80%), Young Wetlands Crocolisk(80%)
- 满经验 1050 xp

#### [257] A Hunter's Boast（等级 16，最低 11）
- 给予：Daryl the Youngling m0 (-5691.6, -4296.1, 407.8) ≈ Loch Modan 83.5,65.5
- 交付：Daryl the Youngling m0 (-5691.6, -4296.1, 407.8) ≈ Loch Modan 83.5,65.5
- 任务链：前置 无，后续 258 (A Hunter's Challenge)
- 目标原文：*Kill 6 Mountain Buzzards and return to Daryl the Youngling in the Farstrider Lodge within 15 minutes.*
  - kill **Mountain Buzzard** ×6 @ m0 (-5812.4, -4067.3, 380.5) ≈ Loch Modan 75.2,72.0 r=133
- 奖励选择：Warrior → Daryl's Hunting Rifle；Mage → Daryl's Hunting Rifle
- 满经验 875 xp
- ⚠ 标记：timed 900s

#### [301] Report to Ironforge（等级 15，最低 10）
- 给予：Jern Hornhelm m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4
- 交付：Prospector Stormpike m0 (-4631.2, -1303.7, 503.5) ≈ Ironforge 74.6,11.7
- 任务链：前置 298 (Excavation Progress Report)，后续 302 (Powder to Ironband)
- 目标原文：*Take Ironband's Progress Report to Prospector Stormpike.*
  - deliver **Ironband's Progress Report** ×1 @ — r=None
- 奖励金钱：175c；满经验 550 xp

#### [302] Powder to Ironband（等级 15，最低 10）
- 给予：Prospector Stormpike m0 (-4631.2, -1303.7, 503.5) ≈ Ironforge 74.6,11.7
- 交付：Jern Hornhelm m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4
- 任务链：前置 301 (Report to Ironforge)，后续 273 (Resupplying the Excavation)
- 目标原文：*Speak with Jern Hornhelm in Thelsamar.*
  - talk **Jern Hornhelm** ×1 @ m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4 r=5
- 满经验 270 xp

#### [273] Resupplying the Excavation（等级 15，最低 10）
- 给予：Jern Hornhelm m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4
- 交付：Huldar m0 (-5762.8, -3433.4, 305.8) ≈ Loch Modan 52.2,69.3
- 任务链：前置 302 (Powder to Ironband)，后续 454 (After the Ambush)
- 目标原文：*Speak with Huldar.*
  - talk **Huldar** ×1 @ m0 (-5762.8, -3433.4, 305.8) ≈ Loch Modan 52.2,69.3 r=5
- 满经验 270 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [454] After the Ambush（等级 15，最低 10）
- 给予：Huldar m0 (-5762.8, -3433.4, 305.8) ≈ Loch Modan 52.2,69.3
- 交付：Miran m0 (-5764.8, -3433.9, 305.9) ≈ Loch Modan 52.2,69.4
- 任务链：前置 273 (Resupplying the Excavation)，后续 无
- 目标原文：*Speak with Miran.*
  - talk **Miran** ×1 @ m0 (-5764.8, -3433.9, 305.9) ≈ Loch Modan 52.2,69.4 r=5
- 满经验 110 xp

#### [309] Protecting the Shipment（等级 15，最低 10）
- 给予：Miran m0 (-5764.8, -3433.9, 305.9) ≈ Loch Modan 52.2,69.4
- 交付：Prospector Ironband m0 (-5694.6, -3812.4, 321.7) ≈ Loch Modan 65.9,65.6
- 任务链：前置 454 (After the Ambush)，后续 无
- 目标原文：*Ensure Miran and the shipment arrive at the excavation site, then inform Prospector Ironband.*
  - explore **area trigger** ×1 @ m0 (-5692.5, -3799.5, None) ≈ Loch Modan 65.5,65.5 r=40
- 奖励选择：Warrior → Mud Stompers；Mage → Foreman Belt
- 满经验 1050 xp
- ⚠ 标记：scripted_event (explore/escort/script)

#### [217] In Defense of the King's Lands（等级 17，最低 10）
- 给予：Captain Rugelfuss m0 (-5842.8, -2634.6, 323.1) ≈ Loch Modan 23.2,73.7
- 交付：Captain Rugelfuss m0 (-5842.8, -2634.6, 323.1) ≈ Loch Modan 23.2,73.7
- 任务链：前置 263 (In Defense of the King's Lands)，后续 无
- 目标原文：*Kill the Trogg leader, Grawmug, and his two guards, Gnasher and Brawler then report back to Captain Rugelfuss in the southern guard tower.*
  - kill **Grawmug** ×1 @ m0 (-6151.4, -2952.8, 411.5) ≈ Loch Modan 34.8,90.4 r=25
  - kill **Gnasher** ×1 @ m0 (-6158.1, -2951.3, 410.7) ≈ Loch Modan 34.7,90.8 r=25
  - kill **Brawler** ×1 @ m0 (-6153.3, -2949.1, 411.8) ≈ Loch Modan 34.6,90.6 r=25
- 奖励选择：Warrior → Dwarven Defender；Mage → Lucky Trousers
- 满经验 1600 xp

#### [258] A Hunter's Challenge（等级 17，最低 11）
- 给予：Daryl the Youngling m0 (-5691.6, -4296.1, 407.8) ≈ Loch Modan 83.5,65.5
- 交付：Daryl the Youngling m0 (-5691.6, -4296.1, 407.8) ≈ Loch Modan 83.5,65.5
- 任务链：前置 257 (A Hunter's Boast)，后续 无
- 目标原文：*Kill 5 Elder Mountain Boars and return to Daryl the Youngling in the Farstrider Lodge within 12 minutes.*
  - kill **Elder Mountain Boar** ×5 @ m0 (-5200.2, -3745.0, 312.9) ≈ Loch Modan 63.5,38.7 r=98
- 满经验 950 xp
- ⚠ 标记：timed 720s

#### [436] Ironband's Excavation（等级 18，最低 13）
- 给予：Jern Hornhelm m0 (-5359.1, -3020.9, 319.6) ≈ Loch Modan 37.2,47.4
- 交付：Magmar Fellhew m0 (-5713.8, -3783.8, 323.0) ≈ Loch Modan 64.9,66.7
- 任务链：前置 无，后续 297 (Gathering Idols)
- 目标原文：*Speak with Explorer Fellhew.*
  - talk **Magmar Fellhew** ×1 @ m0 (-5713.8, -3783.8, 323.0) ≈ Loch Modan 64.9,66.7 r=5
- 满经验 340 xp

#### [297] Gathering Idols（等级 18，最低 13）
- 给予：Magmar Fellhew m0 (-5713.8, -3783.8, 323.0) ≈ Loch Modan 64.9,66.7
- 交付：Magmar Fellhew m0 (-5713.8, -3783.8, 323.0) ≈ Loch Modan 64.9,66.7
- 目标原文：*Bring Magmar Fellhew 8 Carved Stone Idols.*
  - collect **Carved Stone Idol** ×8 @ m0 (-5668.6, -3927.1, 325.2) ≈ Loch Modan 70.1,64.2 r=85；来源：Stonesplinter Digger(80%), Berserk Trogg(80%), Stonesplinter Geomancer(80%)
- 奖励选择：Warrior → Trogg Slicer；Mage → Dwarven Flamestick
- 满经验 1350 xp

#### [255] Mercenaries（等级 19，最低 15）
- 给予：Magistrate Bluntnose m0 (-5305.5, -2948.0, 334.2) ≈ Loch Modan 34.6,44.5
- 交付：Magistrate Bluntnose m0 (-5305.5, -2948.0, 334.2) ≈ Loch Modan 34.6,44.5
- 目标原文：*Magistrate Bluntnose of Thelsamar has hired you to kill 4 Mo'grosh Ogres, 4 Mo'grosh Brutes and 4 Mo'grosh Enforcers.*
  - kill **Mo'grosh Ogre** ×4 @ m0 (-4961.5, -3899.8, 305.2) ≈ Loch Modan 69.1,25.8 r=152
  - kill **Mo'grosh Brute** ×4 @ m0 (-4804.7, -4090.7, 309.7) ≈ Loch Modan 76.0,17.2 r=111
  - kill **Mo'grosh Enforcer** ×4 @ m0 (-4955.8, -3924.1, 306.7) ≈ Loch Modan 70.0,25.5 r=119
- 奖励金钱：1100c；满经验 1800 xp
- ⚠ 标记：group/elite (suggested 0 players)

#### [250] A Dark Threat Looms（等级 18，最低 16）
- 给予：Chief Engineer Hinderweir VII m0 (-4737.9, -3263.9, 310.3) ≈ Loch Modan 46.0,13.6
- 交付：Suspicious Barrel m0 (-4731.0, -3539.8, 302.7) ≈ Loch Modan 56.1,13.2
- 任务链：前置 无，后续 199 (A Dark Threat Looms)
- 目标原文：*Investigate the area near the eastern ramp of the Dam and bring Chief Engineer Hinderweir a clue that might reveal what the Dark Iron Dwarves are up to.*
  - talk **Suspicious Barrel** ×1 @ m0 (-4731.0, -3539.8, 302.7) ≈ Loch Modan 56.1,13.2 r=5
- 满经验 675 xp

#### [199] A Dark Threat Looms（等级 18，最低 16）
- 给予：Suspicious Barrel m0 (-4731.0, -3539.8, 302.7) ≈ Loch Modan 56.1,13.2
- 交付：Chief Engineer Hinderweir VII m0 (-4737.9, -3263.9, 310.3) ≈ Loch Modan 46.0,13.6
- 任务链：前置 250 (A Dark Threat Looms)，后续 161 (A Dark Threat Looms)
- 目标原文：*Return to Chief Engineer Hinderweir and show him the clue that you discovered.*
  - deliver **Strange Smelling Powder** ×1 @ — r=None
- 满经验 1350 xp

#### [161] A Dark Threat Looms（等级 18，最低 16）
- 给予：Chief Engineer Hinderweir VII m0 (-4737.9, -3263.9, 310.3) ≈ Loch Modan 46.0,13.6
- 交付：Ashlan Stonesmirk m0 (-2648.6, -2459.2, 80.5) ≈ Wetlands 50.0,18.2
- 任务链：前置 199 (A Dark Threat Looms)，后续 274 (A Dark Threat Looms)
- 目标原文：*Chief Engineer Hinderweir wants you to take the strange smelling powder to Ashlan Stonesmirk, the explosives expert in Dun Modr.*
  - deliver **Strange Smelling Powder** ×1 @ — r=None
- 满经验 1350 xp

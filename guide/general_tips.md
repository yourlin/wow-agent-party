# 通用提示：飞行点、旅店、危险精英区域

> 坐标均为服务器世界坐标（map 0 = 东部王国，map 1 = 卡利姆多），来源 cmangos classic-db（source=db）。完整服务 NPC 列表（每个枢纽的 innkeeper / 修理 / 杂货 / 训练师 / 银行）见 `data/npcs.json`；全部飞行管理员见 `data/flight_masters.json`；客户端 TaxiNodes（飞行节点）见 `data/zones.json → taxi_nodes`。

## 1. 飞行点（Alliance，按路线顺序）

**飞行点必须先步行到达、和飞行管理员对话“点亮”后才能飞过去。** 到达每个新枢纽时第一件事：和 Gryphon/Hippogryph Master 对话。

| 枢纽 | 飞行管理员 | 世界坐标 | 用途 |
|---|---|---|---|
| Stormwind | Dungar Longdrink | m0 (-8835.8, 490.1, 109.7) | Party A 主城；Deeprun Tram 去 Ironforge |
| Sentinel Hill（Westfall） | Thor | m0 (-10628.3, 1037.3, 34.2) | A3 |
| Lakeshire（Redridge） | Ariena Stormfeather | m0 (-9435.2, -2234.9, 69.2) | A4 |
| Darkshire（Duskwood） | Felicia Maline | m0 (-10513.8, -1258.8, 41.5) | A5 / B7 |
| Ironforge | Gryth Thurden | m0 (-4821.1, -1152.4, 502.3) | Party B 主城 |
| Thelsamar（Loch Modan） | Thorgrum Borrelson | m0 (-5424.9, -2929.9, 347.6) | B3 |
| Menethil Harbor（Wetlands） | Shellei Brondir | m0 (-3793.2, -782.1, 9.1) | A6 / B6；去 Auberdine 的船 |
| Southshore（Hillsbrad） | Darla Harris | m0 (-715.1, -512.1, 26.7) | 30+ 备选 |
| Booty Bay（STV） | Gyll | m0 (-14477.9, 464.1, 36.5) | A7 后期 |
| Auberdine（Darkshore） | Caylais Moonfeather | m1 (6343.2, 561.7, 16.1) | B4 |
| Astranaar（Ashenvale） | Daelyshia | m1 (2828.4, -284.2, 106.7) | B5 |
| Rut'theran Village（Teldrassil） | Vesprystus | m1 (8640.6, 841.1, 23.3) | 暗夜精灵主城方向 |

**船/传送**：Menethil Harbor 码头 ↔ Auberdine（黑海岸）；Auberdine ↔ Rut'theran Village（Teldrassil）。Stormwind ↔ Ironforge：**Deeprun Tram（矿道地铁）**，Stormwind 入口在 Dwarven District，Ironforge 入口在 Tinker Town。

> **交通工具（2026-11-20 15:20 更新）**：服务器 api 0.0.1.001917 修好了上下交通工具（benilla#39）：`look.transports` 的车 / 船 `state=docked` 时 `board_transport {id}` 上车，到站停靠后 `leave_transport` 下车。bot 的地铁已改用这两个工具并打开（`bot/tram.py` `TRAM_ENABLED=True`），B 转场去西部荒野不再等新版本；船和飞艇服务器能坐了，但 bot 还没写坐船的代码。服务器更新日志记在 `bot/server_changelog.jsonl`（有 changelog 工具后 bot 自动拉取）。

## 2. 旅店（炉石绑定点）

| 地点 | Innkeeper | 世界坐标 |
|---|---|---|
| Goldshire | Innkeeper Farley | m0 (-9462.7, 16.2, 57.0) |
| Stormwind（Trade District） | Innkeeper Allison | m0 (-8867.8, 673.7, 98.0) |
| Sentinel Hill | Innkeeper Heather | m0 (-10653.3, 1166.4, 34.9) |
| Lakeshire | Innkeeper Brianna | m0 (-9224.0, -2157.1, 64.0) |
| Darkshire | Innkeeper Trelayne | m0 (-10516.0, -1161.2, 28.1) |
| Kharanos | Innkeeper Belm | m0 (-5601.6, -531.2, 399.7) |
| Ironforge | Innkeeper Firebrew | m0 (-4840.7, -857.1, 502.0) |
| Thelsamar | Innkeeper Hearthstove | m0 (-5377.9, -2973.9, 323.3) |
| Menethil Harbor | Innkeeper Helbrek | m0 (-3827.9, -831.9, 10.1) |
| Southshore | Innkeeper Anderson | m0 (-857.1, -570.8, 11.3) |
| Booty Bay | Innkeeper Skindle | m0 (-14457.7, 495.3, 15.2) |
| Auberdine | Innkeeper Shaussiy | m1 (6406.5, 515.4, 8.7) |
| Astranaar | Innkeeper Kimlya | m1 (2781.2, -433.0, 116.7) |

建议：Party A 依次绑 Goldshire → Sentinel Hill → Lakeshire → Darkshire；Party B 绑 Kharanos → Thelsamar → Auberdine → Astranaar → Menethil。

银行：Stormwind（John/Newton/Olivia Burnside，约 -8935, 613, 99.6），Ironforge（Bailey/Barnum/Soleil Stonemantle，约 -4886, -998, 504.0）。

## 3. 危险精英 / 高等级区域（低级时避开）

| 名称 | 类型 | 区域 | 世界坐标（db 刷新点） | 说明 |
|---|---|---|---|---|
| Hogger | 11 级精英豺狼人 | Elwynn 西南 | m0 (-10107, 618, 38)（多个刷新点，-9946~-10107, 585~667） | Party A 三人 11 级再打（任务 176） |
| Gruff Swiftbite | 稀有 | Elwynn 西南 | m0 (-10017, 654, 37) | 与 Hogger 同区域 |
| Mother Fang | 稀有蜘蛛 | Jasperlode Mine | m0 (-9051.8, -621.3, 53.6) | |
| Princess | 9 级猪（带小猪） | Brackwell Pumpkin Patch | m0 (-9773.9, -882.5, 39.6) | 任务 88 |
| Garrick Padfoot | 5 级 + 守卫 | Northshire 东南小屋 | m0 (-9056.5, -460.9, 72.8) | 任务 6 |
| The Deadmines | 副本（精英） | Westfall Moonbrook | 入口约 m0 (-11208.5, 1685.3, 25.8)（AreaTrigger 78，approx） | 不要进入 |
| Sergeant Brashclaw | 稀有豺狼人 | Westfall | m0 (-10143.2, 1725.8, 32.9) | |
| Bellygrub | 24 级精英野猪 | Redridge（Lakeshire 西） | m0 (-9289.0, -1911.3, 74.9) | 路边！绕开 |
| Tharil'zun / Gath'Ilzogg | 精英兽人 | Redridge Stonewatch / Render's Valley | m0 (-9435, -3078, 137) / (-9383, -3082, 158) | 精英任务，两人队跳过 |
| Lieutenant Fangore | 稀有 | Redridge | m0 (-9111.6, -3311.3, 102.4) | |
| Stitches | 35 精英（事件召唤） | Duskwood 大路 | Raven Hill → Darkshire 路线巡逻 | 看到就跑 |
| Mor'Ladim | 35 精英 | Duskwood Raven Hill Cemetery | m0 (-10389.0, 383.1, 47.0) | |
| Morbent Fel | 精英 | Duskwood Raven Hill | m0 (-10317.9, 377.0, 65.4) | |
| Naraxis | 精英蜘蛛 | Duskwood | m0 (-10573.0, -1498.3, 91.5) | |
| Fenros | 稀有狼人 | Duskwood | m0 (-10565, -888, 47)（多刷新点） | |
| Grik'nir the Cold | 6 级 | Coldridge 巨魔洞 | m0 (-6508.8, 300.8, 370.3) | |
| Vagash | 11 级狼 | Dun Morogh（Kharanos 东北山上） | m0 (-5389.0, -1282.0, 445.9) | |
| Old Icebeard | 稀有雪人 | Dun Morogh Grizzled Den 附近 | m0 (-5656.0, -96.0, 419.1) | |
| Gnomeregan | 副本 | Dun Morogh 西北 | | 不要进入 |
| Chok'sul | 精英食人魔 | Loch Modan 东部 Mo'grosh | m0 (-4758.0, -4189.1, 303.1) | |
| Grim Batol / Dragonmaw | 50+ / 精英 | Wetlands 东部 | | 绝对避开 |
| Bhag'thera | 精英猎豹 | Stranglethorn | m0 (-12191.0, -944.7, 32.9) | 猎人任务目标，组队 |
| Horde 据点 | 高级守卫 | Ashenvale Splintertree Post、STV Grom'gol | | 不要靠近 |

区域边界危险：Redridge 南 → Burning Steppes（50+）；Loch Modan 南 → Badlands（35+）；Duskwood 东 → Deadwind Pass（50+）；Darkshore 北 → Felwood（45+）；Westfall 南端 Deadmines 一带。

## 4. Bot 行为建议
- **任务颜色规则**：任务等级 ≤ 当前等级 +2 (黄/绿) 正常做；+3 (橙) 三人队可做；+4 以上（红）跳过，等升级。怪等级比自己高 3 级以上的不要打。
- 两人队（Party B）不做标 `group/elite` 的任务（脚本已过滤 `SuggestedPlayers` 大于队伍人数的任务），`scripted_event`（脚本事件：探索/护送/特殊脚本，护送类需要跟随 NPC 且容易失败）可以放到最后。
- 每到偶数等级回训练师（`skills/*.md`）。每到 10/20/30 级做职业任务（已含在路线中，标注“仅 某职业”）。
- 背包满或耐久低于 30% 时回最近的枢纽卖垃圾+修理（`data/npcs.json`，roles 含 `repair`）。
- 服务器重启维护倒计时（用户 2026-11-20）：在战斗中就先打完当前的怪；然后挪到附近的安全处再下线（炉石旅店 250 码内就回旅店，否则在身边 160 码内找 45 码内没有敌对怪刷新点的地方，`brain._move_to_safe_spot`），不要在怪物刷新区下线，免得上线就死。
- 复活虚弱期（用户 2026-11-20）：不开怪的这几分钟用来练生活技能——虚弱还剩 90 秒以上、450 码内有商人就全队去清包、按材料买够瓶子 / 线再集中做（每次虚弱最多一趟，`brain._sick_town_trip`）；否则每人用包里材料做一轮（`brain._sick_craft`）。
- 生活职业练技能（用户 2026-11-20）：队友吃喝时、去商人清包前，用包里的材料做东西练制作类专业（裁缝、制皮、锻造、炼金、工程），同样材料优先做「每份材料期望涨技能最多」的配方（`bot/crafting.py`，配方颜色和材料来自 `bot/craft_skill.json`，由 `scripts/export_craft_skills.py` 从 SkillLineAbility.dbc 导出；日志「[练专业]」）。每种布料留 5 个做绷带。做出来没人用的白装照常卖掉，布卷 / 皮革这类队里配方用得上的中间品留着。采集：矿点 / 草药 60 码内、技能够才去（技能不够的点不白跑），剥皮按怪物等级算所需技能。专业工具每类（矿锄、剥皮刀、铁匠锤、鱼竿）只留品质最高的 1 个（品质相同比物品等级，比如留 Strong Fishing Pole），多的在商人处一件件卖掉（`brain.sell_extra_tools`）。
- 制作要商人材料（瓶子、线、染料）时（用户 2026-11-20）：野外不做、也不提前买；回城到商人旁按包里原材料能做几件，一次买够刚好的数量再集中做（`crafting.buy_for_crafting`，例：草药够做 5 瓶药水就买 5 个瓶子）。配方要 A、B 两种非商人材料、只有 A 时，路过银行（80 码内）把 A 存进仓库；仓库里的材料和包里的能凑齐配方时取出来做（`crafting.bank_moves`）。仓库内容每次开银行都记进 `bot/bank_memory.json`，按记忆判断，不为确认专门跑银行。
- 盗贼开锁（用户 2026-11-20）：盗贼 16 级在训练师学 Pick Lock 后，脱战时自己背包里的带锁物品（Lockbox / Junkbox）先开锁再打开，35 码内的带锁箱子（箱子 25 码内没有敌对怪）走过去开锁再拿东西，练 Lockpicking（`bot/lockpick.py`，日志「[开锁]」）。哪些箱子要开锁试过一次就记进 `bot/lockpick_learned.json`。盗贼自己的带锁物品不卖。
- 贝壳（Small Barnacled Clam 等）、补给箱、钱袋这类右键能打开的物品要先打开，不能直接卖（用户规则 2026-11-20）。开出来的蚌肉留着烹饪，珍珠没有专业用得上就卖。清单在 `bot/openable.json`，bot 拾取后脱战自动打开（`brain.open_containers`），卖东西前再补开一次；要开锁的箱子（Lockbox、Junkbox）不在清单里。
- 死亡：灵魂跑回尸体（最近墓地在 `world_safe_locs`，本指南未收录），尸体复活比灵魂医者（Spirit Healer）好（后者有复活虚弱和耐久惩罚）。
- 如果两个队都在同一个区（A5/B7 Duskwood、A6/B6 Wetlands），可以协调分别做不同任务链避免抢怪；也可以合并做精英任务（Party A 3 人 + Party B 2 人 = 满 5 人队）。

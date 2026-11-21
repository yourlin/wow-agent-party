# 监督记忆

## 团队战略
- 两个小队分别在艾尔文森林（A）和丹莫罗（B）练级，优先升级（评分以等级为主）
- 2026-11-18：暂不合并。B 队（战士+法师，没有治疗）到 10 级左右时，评估经铁炉堡矿道去西部荒野与 A 队会合，组成 5 人队（坦克/治疗都有）。
- 2026-11-19 04:45 更正：bot 不会坐 Deeprun Tram，跨暴风城 ↔ 丹莫罗只会直线步行（P43，战士走进 Searing Gorge）。合并计划取消，B 留在 Dun Morogh / Loch Modan 练级，等地铁或飞行点能用再评估。A 下一站是西部荒野（从 Elwynn 能步行）。
- 2026-11-20 13:45 用户：地铁等交通工具要等服务器新版本上线后才能用。在此之前按「暴风城 ↔ 铁炉堡走不通」做规划，B 转场去西部荒野、跨大陆交付都等新版本；不要为地铁问题报 bug、调参或提 issue。新版本上线后由主 agent 先单人试坐，正常后再开 TRAM_ENABLED。
- 2026-11-20 15:17 更新：服务器 15:14 升到 api 0.0.1.001917（board_transport / leave_transport，benilla#39），主 agent 15:13 把 tram.TRAM_ENABLED 改成 True（注释说第一趟由 B 转场时坐；用户原话是主 agent 先单人试坐，已在 P113 小问题里提醒）。B 转场条件是全员 ≥12 级，法师还是 11 级，所以 B 先留 Loch Modan 刷到法师 12 级。
- 2026-11-20 15:50 用户：检测到服务器新版本就按更新日志调整战略。更新日志在 `bot/server_changelog.jsonl`（服务器有 changelog 工具后 bot 每 10 分钟自动追加；现在的 4 条是主 agent 从 benilla issue 手工整理的：#38 暴风城银行、#45 打开贝壳要 use_item + loot、#39 交通工具、#46 changelog 工具待上线）。用户确认新版本上线后交通工具可以用：地铁不用再单人试坐，B 转场时第一趟就是实测，失败会走回出口、30 分钟内不再坐，看 run.log「[地铁]」。之前因为这些 bug 设的限制（不坐地铁、跨大陆交付放着）都按已修复处理。
- 2026-11-21 13:58 用户：服务器更新到 api 0.0.1.001928，按更新日志调整战略（`bot/server_changelog.jsonl` manual-6 ～ manual-13，主会话已改好 bot）：分解能完成了（001925，退避改 30 分钟）；盗贼双持，单手武器自动放副手，换掉副手里的法系物品 Beaded Orb（001925）；法师（附魔师）在城镇通过交易窗口给队友的高价值装备附魔（001927，brain._enchant_mate，看 run.log「[附魔]」）；地铁进出站走不到传送点时用 enter_dungeon（001926）；jump 能用（001921）；飞行中 follow 服务器也会拒（001922）。附魔材料不够时规划里可以让法师留着分解出的材料，不要卖。副本里死亡可用 enter_dungeon 复活（001928），以后打副本时用。
- 2026-11-20 15:50 用户：收到重启维护倒计时，在战斗中先打完当前的怪，再挪到附近安全处下线（旅店 250 码内回旅店，否则 160 码内找 45 码内没有敌对怪刷新点的地方），不在刷怪区下线（`brain._move_to_safe_spot`，看 run.log「[下线]」）。
- 2026-11-20 14:05 用户：合队方针改为「B 的人到了西部荒野就解散 B、加入 A，组 5 人队」（不再是 B 到了以后单独走 A 的路线）。判断时：
  - 现在 B（战士 12、法师 11）在丹莫罗，过不去，先留在 Loch Modan / Dun Morogh 练级，不要让 B 步行跨区去西部荒野。
  - 地铁能用、B 到西部荒野后，A 队长 Linyeshone 带 5 人，合队后的战略按 5 人队规划（战士当坦克、圣骑副坦兼治疗，可以接 5 人任务 / 精英任务），队长指挥 agent 只剩 party_A。
  - 合队代码已上线（P107，14:20）：B 到哨兵岭后 A 队长在 900 码内就自动走过去合队，不用在 strategy 里另外要求。编成看 `bot/roster.json`，小队指挥按编成自动增减（≥2 人才有），单刷角色没有小队指挥。
- 2026-11-20 14:05 用户：Princess Must Die!（9 级，艾尔文）保持现状，路过艾尔文再做，不专程回去；它不是卡住，也没有后续任务，不用再报。
- 主城相关：牧师钱够时去武器大师学 Staves（已有自动规则）；其他人暂不专程回城。
- 2026-11-19 10:20：A（10/9/9）先在 Elwynn 刷 9–10 级怪，潜行者和牧师都 10 级后去 Westfall，在 Sentinel Hill 绑炉石；MOB_LEVEL_ABOVE 已回 2。B（9/9）Dun Morogh 只剩 7 级怪，做完剩下的任务后去 Loch Modan（Thelsamar）。
- 2026-11-19 12:20：A（10/10/9）12:12 已出发去 Westfall，到了在 Sentinel Hill 绑炉石，不再回 Elwynn 刷怪。B 走不到 Loch Modan（P52），修好前留 Dun Morogh 刷 Frostmane Hold / Rockjaw 的 9–10 级怪。
- 2026-11-19 13:15：A 去 Westfall 后被送信任务 Continue to Stormwind 拉回（P57），现在在 Elwynn。新指导：先不交这个任务，在 Elwynn 刷 9–10 级怪到牧师 10 级，再去 Westfall 并在 Innkeeper Heather 绑炉石（取代「不回 Elwynn 刷怪」）。B（10/9）在 Dun Morogh 每人 29 场，法师 10 级后去 Loch Modan 并在 Thelsamar 绑炉石。
- 2026-11-19 14:45：A 交完 Continue to Stormwind / Dungar Longdrink，人在暴风城、炉石绑在 Innkeeper Allison、没开暴风城飞行点（P60）。新指导：P60 修好后在 Dungar 开点飞 Sentinel Hill，交 Return to Lewis，在 Innkeeper Heather 绑炉石，留 Westfall；修好前不步行进出暴风城。B 已绑 Thelsamar，留 Loch Modan，不回 Kharanos 交低级任务（P62）；建议 B MOB_LEVEL_ABOVE 临时 1→2（60 分钟死 2 人次 / 团灭 1 次或法师 10 级就回 1）。
- 2026-11-19 19:15：A（11/11/10）已到 Westfall，炉石在 Innkeeper Heather，飞行点 Dungar / Thor 都开了，留在 Westfall 做任务（P65 修好后 Westfall Stew / Goretusk Liver Pie / Patrolling Westfall）。B（10/10）回 Dun Morogh 交完 384 后留在那里打 5–10 级怪（700 经验/时），炉石绑在 Milli Featherwhistle（Steelgrill's Depot）。新指导：P66 修好后法师在 Kharanos 的 Magis Sparkmantle 学 10 级技能、做 Protecting the Herd，然后去 Loch Modan、在 Thelsamar 绑炉石并留下；不为法师的 Bitter Rivals 专程回来。
- 2026-11-19 20:45：A（12/11/11）留 Westfall 做 Bandanas / Militia 第二段 / Patrolling Westfall，13 级后 Killing Fields。B（10/10）还在 Dun Morogh 打 8–9 级怪，做完 The Public Servant 和 Frostmane Hold 后去 Loch Modan 绑 Innkeeper Hearthstove；Headhunter 再走不到就放弃 Frostmane Hold。
- 2026-11-19 22:15：A（12/11/11）留 Westfall，P75 修好前避开西南 Riverpaw 营地 (-10800,1330)，只打上限内来源；优先 Patrolling Westfall、Militia 第二段，13 级后 Killing Fields。B（11/10）已绑 Thelsamar Innkeeper Hearthstove，留 Loch Modan 做 The Lost Pilot / A Pilot's Revenge / Thelsamar Blood Sausages，不回 Dun Morogh。
- 2026-11-19 22:47：A（12/12/11）留 Westfall，P78 修好前不去南岸 (-11093,2066) 鱼人区和 (-10576,1710) 农场；Murloc Eye / Okra / Gnoll Paw 去 Sentinel Hill 东北 (-9600,1100) / (-9985,1092) / (-9709,991) 一起刷。B（11/10）留 Loch Modan，先做 A Pilot's Revenge（Mangeclaw (-5117,-2055)），再做 Thelsamar Blood Sausages 的 Bear Meat。
- 2026-11-19 23:46：A（12/12/11）留 Westfall，P80 修好前避开 Sentinel Hill 东侧 (-10351,1115) 的 Dust Devil（18–19 级游荡）；B（11/10）留 Loch Modan，A Pilot's Revenge 等 P81。
- 2026-11-20 00:16：A（12/12/11）留 Westfall，P83 修好前 Okra 拿不到，先做 Goretusk Liver Pie 和 Westfall Stew 的其他三样；B（11/10）留 Loch Modan，P82 修好前不往北出 Thelsamar、不回 Dun Morogh 打 Vagash，在 Thelsamar 周围刷 10–12 级怪。更正：417 / 433 / 314 都是 Dun Morogh 任务（ZoneOrSort 1），不是 Loch Modan 任务。
- 2026-11-20 00:46：A（12/12/11）留 Westfall，P80 重开修好前 Goretusk 只去 Sentinel Hill 西侧点（[-10479,1166]），不进 (-10300~-10400, 1050~1200)；Okra 已能拾取。B（11/10）P82 已修，先做完 433 The Public Servant（Gol'Bolar），再回 Thelsamar 做 Blood Sausages / Rat Catching，不打 Vagash。
- 2026-11-20 01:16：A（12/12/11）留 Westfall，P80 过滤已生效，撤掉「只去 Sentinel Hill 西侧点」的限制，主做 Westfall Stew（Murloc Raider 点 (-9664,1163)）。B（11/10）433 已交，留 Loch Modan 做 Blood Sausages / Rat Catching；P86 修好前 Thelsamar 东侧刷新点会全部「没找到」。
- 2026-11-20 01:46：A（12/12/11）留 Westfall 交 Westfall Stew（差 Murloc Eye）/ Goretusk Liver Pie；P89 修好后全队走大路去 Goldshire 学技能（牧师缺 Resurrection，潜行者缺 Kick），再回 Sentinel Hill。B（11/10）留 Loch Modan，P86 重开修好前不改参数、不回 Dun Morogh。
- 2026-11-20 02:46：A（12/12/12）02:00–02:45 在 Goldshire 学完技能（P89），炉石被误绑到 Innkeeper Farley（P91）；新指导：回 Westfall 在 Innkeeper Heather 重绑，顺路交 Westbrook Garrison Needs Help!，再一次刷够 Murloc Eye 交 Westfall Stew（P65 再开）。B（11/10）被 P89 带去 Ironforge 学 Rend Rank 2，80 分钟 0 战斗、现在在 Dun Morogh；新指导：不去 Ironforge，炉石回 Thelsamar 留 Loch Modan（P89 重开、P90）。B「不改参数」冻结到 03:45 或回 Loch Modan 刷满 30 分钟后撤掉。
- 2026-11-20 09:05：A（13/13/12）留 Westfall，炉石 Innkeeper Heather（P91 已验证）；Young Goretusk 一带有别的玩家在清（P92），先做 The Killing Fields / The People's Militia，Murloc Eye 去 Murloc Raider 点 (-9622,1118)（P65 重开第 2 次）。B（11/11）留 Loch Modan，交 Rat Catching 后做 Blood Sausages / Protecting the Herd，放弃 Frostmane Hold，不去 Ironforge。B「不改参数」冻结已撤。
- 2026-11-20 10:50：地铁用户 10:20 关闭（TRAM_ENABLED=False），规划时暴风城 ↔ 铁炉堡两侧仍按走不通算；跨大陆交付（A Stormpike's Delivery、B Stormpike's Order）放着。A（13/13/12）回 Westfall（P96：从暴风城一侧翻山走回来，应该飞 / 炉石）。B（11/11）留 Loch Modan，Blood Sausages 在 Thelsamar 300 码内做（Elder Black Bear (-5459,-3020)、Forest Lurker (-5459,-2977)、Mountain Boar (-5222,-3020)），P97 修好前不去路线目标区 (-5253,-3966)（16–18 级）。B 12 级转场在地铁关闭期间停在出发前。
- 2026-11-20 11:44：A（13/13/12）留 Westfall 做 Goretusk Liver Pie / Killing Fields，Goldshire / 暴风城的交付攒到一起再去（P96 补充：长途交任务翻山脊）。B（12/11）留 Loch Modan，先修理；P98 修好前避开 (-5045,-2912) 密集区，Bear Meat 打 Thelsamar 西南落单 Elder Black Bear (-5459,-3020) / (-5517,-3045) / (-5454,-3120)，Boar 打 (-5222,-3020)；战士 12 级技能等能到 Ironforge 再学。
- 2026-11-20 12:15：A（13/13/12）留 Westfall，Goretusk 一带有别队玩家在清，先做 Killing Fields（Golem [-9973,1080]）和 Young Goretusk，避开 Dust Devil (-10216,889) / (-10351,1115) 105 码（P100）。B（12/11）418 已交，留 Loch Modan 刷 Thelsamar 西南落单点；转场等地铁。圣骑 REST_HP 65 要回滚到 50（误诊）。
- 2026-11-20 13:20：A（14/13/13）留 Westfall，交完 Goretusk Liver Pie 后做 Westfall Stew 的 Murloc Eye（P65 第 3 次重开）。B（12/11）被路线 Return to Brock 拉去铁炉堡方向（P102），新指导：炉石回 Thelsamar，留 Loch Modan 刷到 13 级，放弃 Return to Brock / Protecting the Herd。
- 2026-11-20 13:45：A（14/13/13）留 Westfall，Goretusk 有别的玩家在清，Goretusk Liver Pie 先放，先做 Westfall Stew（Murloc Raider (-9622,1118)）/ Patrolling Westfall；The Defias Brotherhood（Lakeshire 交）放着。B（12/11）卡在 Dun Morogh 北门 (-5069,-2248)（P105，13:11 后 0 战斗），战略仍是炉石回 Thelsamar 留 Loch Modan，已请主 agent 方便时手动让 B 炉石。
- 2026-11-20 14:50：A（14/13/13）留 Westfall 做 Westfall Stew 的 Murloc Eye，P111 修好前去北岸别在 (-9880,1252) Harvest Watcher 农场边清怪；炉石 14:30 用过。B（12/11）战士在 Thelsamar 装备坏了（P109），法师卡在铁炉堡门外 (-5046,-837)：请主 agent 手动让战士在 Morhan Coppertongue (-5344,-2932) 修理、法师炉石回 Thelsamar；之后留 Loch Modan 刷 Thelsamar 西南落单怪到 13 级，放弃 314 / Return to Brock，Stonesplinter (-5375,-2713)、Rockjaw (-5645,-2119) 两片 P110 修好前不去。B 已开 Gryth Thurden 飞行点，铁炉堡门外 ↔ Loch Modan 这条路战士 14:37–14:41 走通过。
- 2026-11-20 16:16：A（14/13/13）留 Westfall 做 Westfall Stew 的 Murloc Eye；牧师的高 rank 技能等进城顺路再学，不专程步行去暴风城（P114 溺水团灭）；潜行者 15:46 起是灵魂（P115），16:30 还没复活请主 agent 手动在哨兵岭复活。B（12/11）法师在铁炉堡 Gryth Thurden 飞行点、已开 Thorgrum Borrelson，请主 agent 手动飞回 Thelsamar（P116），会合后刷到法师 12 级再转场。15:27–15:38 服务器故障、位置回滚（P117）。
- 2026-11-20 16:48：A（14/13/13）留 Westfall 做 Westfall Stew 的 Murloc Eye，北岸 Harvest Watcher 农场不停留；P120 修好前有人是灵魂时队长别一个人走长途。B（12/11）战士在铁炉堡 Gryth Thurden、法师在 Thelsamar 刚复活且耐久 <15%：请主 agent 让法师在 Morhan Coppertongue 修理、战士接 Return to Brock 后飞回 Thelsamar 交（飞行能用后不算长途，P118 是 revisit 不看 SKIP_QUESTS 的 bug）；会合后刷到法师 12 级再转场，不步行中点汇合（P119）。
- 2026-11-20 17:20：A（14/14/13）留 Westfall 做 Westfall Stew 的 Murloc Eye（1/3），Harvest Watcher 农场 (-10030,1120)~(-9880,1252) 不停留，看到 20 级稀有 Foe Reaper 4000 就撤（P121）。B（12/11）17:16 在 Thelsamar 会合、修好装备，刷 Thelsamar 西南落单点到法师 12 级再转场；不做路线第 147 步 Filthy Paws（Silver Stream Mine，P123），法师 12 级前不再飞铁炉堡（P122）。服务器 17:13 升到 0.0.1.001920，更新日志还没有新条目。
- 2026-11-20 17:49：A（14/14/13）留 Westfall 先刷完 Westfall Stew 的 Murloc Eye（修后已拾 5 个），农场不穿过（P126 牧师一个人追队长死在 (-10125,1140)）。B（12/11）17:18 后 29 分钟 27 / 28 场，留 Loch Modan 刷 Thelsamar 西南落单点，不去 (-4950,-3020) Tunnel Rat 区（P125 团灭）；放弃 307 / 314 / 6392 / 287；法师卡骑乘状态（P124）请主 agent 手动处理。
- 2026-11-20 18:18：A（14/14/13）留 Westfall，Westfall Stew 差 1 个 Murloc Eye（去北岸 Murloc Minor Oracle），然后 Goretusk Liver Pie。B（12/12）全员 12 级，17:53 进入转场 clear 阶段，但 `_doable` 不看放弃名单，卡在 Frostmane Hold / Protecting the Herd（P128）；修好前只在 Thelsamar 西南稀疏点刷，不去 (-5100,-3000) 和 Tunnel Rat 区。
- 2026-11-20 18:50：A（14/14/13）留 Westfall，19:32 前做 Goretusk Liver Pie / Patrolling Westfall，19:32 后回 Murloc Raider (-9622,1118) 拿最后 1 个 Murloc Eye；不走北岸穿 Riverpaw 营地 (-9730,1451)。B（12/12）18:34 转场进 travel，18:46 第一次地铁失败（P129：没走到地铁口就进站，该先飞 Gryth Thurden），约 19:16 再试；不步行去西部荒野。
- 2026-11-20 19:46：A（14/14/13）留 Westfall，0 死、交 2 个任务；先补队友 Patrolling Westfall，再拿最后 1 个 Murloc Eye 交 Westfall Stew。B（12/12）法师 18:48 按跨地图假距离追队进了 Wetlands，之后两人都困在 Wetlands 墓地 (-3299,-2430)（南边 80 码 26–29 级 Dragonmaw 营地），60 分钟 15 人次死亡（P132）；新指导：原地等炉石回 Thelsamar（已请主 agent 手动：法师现在、战士约 19:54 后），修理后再飞 Gryth Thurden 坐地铁；不穿 Dun Algaz。
- 2026-11-20 20:16：A（14/14/13）留 Westfall，先补完 Patrolling Westfall（Gnoll Paw 4/8）再拿最后 1 个 Murloc Eye；P134 修好前不走 Sentinel Hill 东侧 (-10300~-10400, 1050~1150) Dust Devil 区；合队后一起飞 Stormwind 学 14 级技能。B（12/12）P132 后 7 分钟内炉石回 Thelsamar、修好，20:03 起转场（飞 Gryth Thurden），20:15 在铁炉堡给法师学技能；之后坐地铁、在暴风城交 Stormpike's Order、开 Dungar 飞行点，再去哨兵岭合队。
- 2026-11-20 20:45：A（14/14/13）留 Westfall，The Defias Brotherhood 已完成，先做完附近任务再去 Lakeshire 交；队长别带头先走（P135）。B（12/12）第一次地铁转场成功（P129 有效），20:38 到暴风城、交 Stormpike's Order，之后学技能、开 Dungar 飞行点、飞哨兵岭并入 A。
- 2026-11-20 21:45：A（15/14/14）留 Westfall；21:19–21:41 在 Riverpaw 点 (-10850,1160) 又死 6 次（P138），离 Defias 点冷却的 30 分钟约束外的另一个营地。B（12/12）21:28 第二次地铁成功到暴风城、21:30 开 Dungar，赶路 Thor 中，21:15 后 0 死（P137 样本不足偏有效）；转场并入 A 不变。
- 2026-11-20 22:15：A（15/14/14）留 Westfall，P138 21:50 热更新后 21:55 起 0 死（修前 22 分钟 6 死）；23:15 前不选 Riverpaw (-10850,1160) 150 码内和 Defias (-11050,1500)，P139 修好（热死亡点半径 150、死亡循环等待点退避）后撤。B（12/12）卡 Elwynn (-9258,621) 陡坡 25 分钟、法师 22:00 死、22:02 坐了反方向地铁、22:08 起汇合互等（P140）：不翻山、不坐铁炉堡一侧地铁，炉石回安全点再汇合；合队方针不变。
- 2026-11-20 23:15：A（15/14/14）留 Westfall，60 分钟 0 死，营地回避到 23:45。B（13/12）23:13 到哨兵岭 merge，P141/P142：合队前直接走向队长，不探索，战士耐久 20% 先修理补绷带。
- 2026-11-20 22:45：A（15/14/14）留 Westfall，22:15 后 29 分钟 0 死（P139 倾向有效），23:15 前仍不选 Riverpaw / Defias 点。B（12/13）仍卡 Elwynn 山坡 (-9258,621)~(-9302,713)，22:25 P140 热更新后 6 人次死亡，escape_stranded 0 触发 → P140 重开；炉石可用且 30 分钟死 ≥3 时全队炉石回 Thelsamar；合队方针不变。
- 2026-11-21 00:45：A（15/14/14/13/12，5 人）留 Westfall，60 分钟 0 死；focus 被 Dun Morogh 的 Frostmane Hold（287）占住（P151），Westfall Stew 差 1 个 Murloc Eye 一直没做，队伍「无任务」刷怪并被 Dust Devil 范围拦下 10 次；指导：先拿 Murloc Raider (-9622,1118) 的 Murloc Eye 交 Westfall Stew，放弃 B 队遗留的 Dun Morogh 任务。Manhunt 147（P149）等用户决定；Riverpaw / Defias 回避区到 01:15 复核。
- 2026-11-21 02:45：A（15/15/14/13/12，5 人）留 Westfall，60 分钟 0 死；Westfall Stew 02:43 交掉（P155 有效）；下一步 Goretusk Liver Pie（-10479,1166），热死亡点 (-10090,890) 约 03:40 失效，Riverpaw Gnoll Bounty 不专程去。P150 重开（invalid target 重选 30 分钟 16 条仍失败）。

- 2026-11-21 07:15：A（15/15/14/13/12，5 人）60 分钟 7 死 0 团灭（经验 69–136/时）；06:53–07:08 三人游泳循环（breath_guard 07:08 已修，样本不足偏有效）；06:47–06:53 focus 任务 11 把全队送回 Riverpaw Runt 点，06:59 / 07:12 牧师再死两次（P165）；P159 重开（任务 11 本该被挡）。新指导：任务 11 先放，去 Westfall 近处；牧师自保优先于治疗队长（P166，Linyeshfour g6）。
- 2026-11-21 12:15：A（16/15/15/14/13，5 人）留 Westfall，60 分钟 1 死 0 团灭，11:21 后 0 死，经验/时 1425–1663。P184 / P186 / P187 没有触发样本；P185 self_cast 清零但 interrupted 22 → 33，重开为 P188（对已死目标起读条，待验证）。无冻结类指导；Riverpaw / Dust Devil 回避区沿用。
- 2026-11-21 08:45：A（15/15/14/13/12，5 人）回 Elwynn 做 7–10 级任务，08:33 整队去 Rolf's corpse 交 Discover Rolf's Fate（Murloc 村 (-9250,-1200)），08:36–08:39 8 死 5 团灭（P168），尸体旁复活又再死（P169）、锁定行程 / 等人退点不避死亡点（P170）、502 重进后余额读成负数（P171）。P167 / P159 / P165 判有效，P166 部分有效，Gouge 退避重开（低）。战略：队伍 13–15 级不该再为 7–10 级任务专程跑 1500 码以上（P174）；Murloc 村 (-9250,-1200) 100 码内不去；无冻结类指导。
- 2026-11-21 07:45：A（15/15/14/13/12，5 人）07:19:48 后 25 分钟 0 死，60 分钟 8 死 0 团灭；07:28 起长途赶路，单只低威胁怪触发全体解除跟随 10 次（P167）。P165 / P159 / P166 / Gouge 退避 / ledger / g9 / _follow_all 样本不足（队伍没选 focus 或刷怪点）；下一轮若 focus 仍是任务 11，P159 判无效。
- 2026-11-19 23:46：长期指导改放各下属的 guidelines.json（agents/guidelines.py），下属 memory.md 的「监督指导」小节已迁移并删除（第 20 轮）。
- 2026-11-18 23:50：每人有约 100 金（用户发的一次性资金），钱不再是限制。用途限在：包、急救 + 绷带、职业技能、武器技能、修理、按 P20 门槛的专业；不买配方和高价装备。A 队艾尔文任务基本做完（剩 10 级），到 10 级前以刷 7–9 级怪为主。

- 2026-11-20 21:15：A（14/14/14）20:59–21:07 在 Defias 点 (-11050,1500) / (-10850,1180) 团灭两轮，30 分钟（到 21:50）不选 Defias Digger；P135 重开（ASSIST_FAR_R 收到 60 码）、P136 营地冷却。B（12/12）20:38 到暴风城后步行去 Thor，穿 Elwynn / Duskwood 三次死亡（P137）；战略不变，仍并入 A。

## 基线（第 1 轮，13:40 的 60 分钟窗口）
- A：圣骑士 7 级 2169 经验/时，潜行者 6 级 1684，牧师 6 级 1372；1 死 / 0 团灭；spread 283 码；交任务 8 个
- B：战士 7 级 1036 经验/时，法师 6 级 861（受幽灵卡死影响，是坏数据）；4 死；spread 193 码；交任务 1 个
- 成本：claude_tokens 约 2600 万/时

## 教训（2026-11-18 用户排查施法失败后补充，长期有效）
- 施法失败先看翻译后的错误名（`bot/spell_fail_codes.json`、kpi 的 `cast_fails_by_reason`），不要按数字猜：
  code 26 = EQUIPPED_ITEM_CLASS_MAINHAND（不是"没学会"）、62 = NOT_STANDING（坐着吃喝时施法）、
  70 = NO_COMBO_POINTS、92 = REAGENTS、94 = REQUIRES_SPELL_FOCUS（烹饪不在火堆旁）。
- P22 判错了：圣骑士 Judgement 失败的主因是**射程**（10 码，20/24 次在 30–54 码外放），不是缺 Seal。
  判断时先看日志里 `[施法失败]` 行的「距离=」，再看技能书 `range`。已改为选技能前检查射程（classes.pick_spell）。
- P14 只修了一半：`move_to` 是异步的，发出后第一次读位置常常还没变，"位置没变"不能当成站稳；
  现在要连续两次读数不动才施法（tactics._fight）。主 agent 标"已实现"不等于有效，要按验收指标复查。
- 坐着（Food/Drink 光环）时所有施法都 code 62：buff、开战上 Seal 都要先等站起来（support.buff_party、tactics._fight）。
- 烹饪要在火堆半径内：用数据库里的现成火堆（城镇旅店旁都有），回城交任务/卖东西时顺手做（professions.cook_all）。
- 小问题（每场失败一两次、不影响死亡/经验）也要追：它们会持续拖慢 DPS 和节奏，而且 agent 只看经验/死亡时根本看不到。
- 冻结类指导（"不改 ROTATION / 不调参"）必须带期限，否则角色 agent 连能自己挡住的问题也不改。

## 已处理的报告截止时间
- 2026-11-21 12:15（report 新条目：Linyeshthree 11:33 / 11:54 分头闸门 → 闸门过期是设计，不立项；Linyeshfour 12:11 无集火目标 → 小问题；Linyeshfour 11:43、Linyeshtwo 11:38、party_A 11:43 已在上轮处理；run.log 处理到 12:12，文件约第 74487 行）
- 2026-11-21 09:15（report 新条目：Linyeshfive 09:03 统计整场丢弃 → P175；Linyeshtwo 09:09 拾取 18 码 → 小问题；Linyeshone 09:13 Gold Dust 重复日志 → 小问题；其他下属最后一条 ≤08:43，已处理；run.log 处理到 09:14，文件约第 67937 行）
- 2026-11-21 08:45（report 新条目：Linyeshone 08:13 / 08:43×3 → P170 / P172 / P173；Linyeshtwo 08:13 / 08:44×2 → P169 / P168 / P173；Linyeshthree 08:06 / 08:20 / 08:43×2 → P171 / P173 / P168；Linyeshfour 08:13 / 08:43×5 → P171 / P169 / P170 / P172 / P168；Linyeshfive 08:13 / 08:43×2 → P171 / P169 / P168；party_A 08:45 → P168 / P174；run.log 处理到 08:44，文件约第 67215 行）
- 2026-11-21 07:45（report 新条目：Linyeshone 07:43 全体解除跟随 10 次 → P167；party_A 07:45 Riverpaw 营地 4 死 + Hogger → P165 / P159 已处理，无新方案；07:23–07:33 的条目主 agent 第 61–63 轮已处理；run.log 处理到 07:44，文件约第 65812 行）
- 2026-11-21 07:15（report 新条目：Linyeshthree 06:45 / 06:50 / 07:04 ×2、Linyeshtwo 06:50 / 07:03、Linyeshfive 07:03 / 07:13、Linyeshfour 07:03 / 07:13、party_A 06:40 / 07:15 全部处理：游泳循环 → breath_guard / P162；Riverpaw 点死亡 → P165；牧师不自疗 → P166；Gouge 冷却 → 小问题；run.log 处理到 07:15，文件约第 65318 行）
- 2026-11-21 02:15（report 新条目：party_A 02:15 补接不成 → P152 有效 / P155；Linyeshone 01:53 赶路被 Dust Devil 拉进战斗 → P154 (c) 未做；Linyeshtwo 02:03 Beaded Wraps 分解失败 → 小问题 + g8；其他下属 ≤01:44 已处理；run.log 处理到 02:14，文件约第 59225 行）
- 2026-11-21 01:45（report 新条目：Linyeshone 01:33、Linyeshthree 01:33 / 01:43、Linyeshfour 01:33 / 01:43、Linyeshfive 01:30、Linyeshtwo 01:34 / 01:44、party_A 01:45 都是 (-10090,880) 一带 5 人次死亡 → P154；Linyeshfive 01:30 误报 you died、Linyeshfour 游泳 → 小问题；run.log 处理到 01:44，文件约第 58905 行）
- 2026-11-21 00:45（report 新条目：Linyeshthree 00:43 统计漏记 + Sinister Strike 重选目标仍失败 → P150 / 小问题；Linyeshfour 00:23 药剂检查空包 → 小问题；Linyeshfive 00:43 MCP 不能对物品施法 → 小问题；Linyeshone / Linyeshtwo / party_A 无新条目（最后 00:20 以前，已处理）；run.log 处理到 00:44，文件约第 58195 行）
- 2026-11-20 23:15（report 新条目：Linyeshtwo 22:53 / 23:03 / 23:13、Linyeshfive 23:04 / 23:10、party_B 23:04 / 23:14 → P140 复查、P141 _bind_sw、P142 赶路穿高级区、P143 脱离被轨迹回放覆盖；Linyeshthree 22:55 邮箱坐标、Linyeshfour 22:53 invalid target → 小问题）
- 2026-11-20 22:45（report 新条目：Linyeshtwo 22:43 战士无绷带战斗至死 → P140 重开补充；Linyeshthree 22:43 缺技能清单误判 → 小问题 + g7；Linyeshfour 22:23 loot too far、22:43 统计漏记 → 小问题；Linyeshfive 22:24 / 22:33 尸体旁复活连死 → P140 重开补充；party_B 22:44 仍卡山坡 → P140 重开；Linyeshone / party_A 无新条目（最后 22:15，已处理）；run.log 处理到 22:44，文件约第 56136 行）
- 2026-11-20 22:15（report 新条目：Linyeshone 21:33 同秒重复施法 → 小问题、21:53 复活后再死 → P138 / P139；Linyeshthree 21:43 / 21:53 修理费、等待点在死亡点 → P139；Linyeshfour 22:13 缺技能清单、修理费 → 小问题；party_A 22:05 / 22:15 营地连死、选点距营地 131 码 → P139；Linyeshtwo 22:04 / 22:12、Linyeshfive 22:01 / 22:13、party_B 22:04 → P140（22:08:53 误报死亡 → 小问题）；run.log 处理到 22:15，文件约第 55427 行）
- 2026-11-20 20:45（report 新条目：Linyeshone 20:43、Linyeshfour 20:44、party_A 20:45 队长被围杀 + 牧师等待时死 → P135；Linyeshtwo 20:43 Wetlands 原地等炉石（P132 已修）+ 绷带 code 92（小问题）；Linyeshthree / Linyeshfive / party_B 无新条目；run.log 处理到 20:45，文件约第 53679 行）
- 2026-11-20 20:16（report 新条目：Linyeshfour 20:14、party_A 20:15 牧师连死 3 次 → P134；party_B 20:12 Wetlands 死亡循环 → P132 已修、复查有效（攻击者等级判错 → party_B g20）；Linyeshfive 20:13 训练师 >700 码 → 已在铁炉堡去 Dink，Linyeshfive g5；Linyeshone / Linyeshtwo / Linyeshthree 无新条目；run.log 处理到 20:15，文件约第 53290 行）
- 2026-11-20 19:46（report 新条目：Linyeshtwo 19:14、Linyeshfive 19:14、party_B 19:14 法师 Wetlands 墓地死亡循环 → 主 agent 19:16 已修，复查有效；困在 Wetlands 的根因 → P132；Linyeshone / Linyeshthree / Linyeshfour / party_A 无新条目（最后 ≤18:44）；run.log 处理到 19:45，文件约第 52622 行）
- 2026-11-20 18:50（report 新条目：Linyeshthree 18:43、party_A 18:40 原地等跑尸被围死 → P130；Linyeshone 18:44 治疗死后照常开怪 → P130 第 2 条；Linyeshfour 18:40 落单被围 → P131；Linyeshtwo / Linyeshfive / party_B 无新条目；run.log 处理到 18:48，文件约第 51530 行）
- 2026-11-20 18:18（report 新条目：Linyeshtwo 18:13、party_B 18:14 Tunnel Rat 团灭 → P125 重开；Linyeshfive 18:13 同一次团灭 → P125 重开（code 57 已消失）；Linyeshone / Linyeshthree / Linyeshfour / party_A 无新条目；run.log 处理到 18:17，文件约第 50940 行）
- 2026-11-20 17:49（report 新条目：Linyeshtwo 17:44、party_B 17:44 Tunnel Rat 团灭 → P125；Linyeshfive 17:44 code 57 → P124；Linyeshfour 17:43、party_A 17:45 追队穿农场 → P126；Linyeshone / Linyeshthree 无新条目；run.log 处理到 17:47，文件约第 50282 行）
- 2026-11-20 17:20（report 新条目：Linyeshone 17:15、Linyeshthree 17:10、Linyeshfour 17:10、party_A 17:15 都是 16:51 Foe Reaper 4000 团灭 → P121；Linyeshfive 17:14、party_B 17:14 法师落单死 + 飞行没跟上 + code 57/58 → P122；Linyeshtwo 无新条目；run.log 处理到 17:18，文件约第 49404 行）
- 2026-11-20 16:48（report 新条目：Linyeshone 16:44 无治疗低血赶路被 Harvest Watcher 围死、Linyeshfour 16:44 落单被 Riverpaw 围死 → P120；Linyeshfive 16:44、party_B 16:44 法师在 Loch Modan 落单死 → P119（根因 P118 路线回头接 Return to Brock）；Linyeshtwo / Linyeshthree / party_A 无新条目；run.log 处理到 16:46，文件约第 47787 行）
- 2026-11-20 16:16（report 新条目：Linyeshone / Linyeshthree / Linyeshfour / party_A 15:43–15:45 溺水 → P114；Linyeshthree 16:14 跑尸循环 → P115；Linyeshfive 15:44 / 16:13、party_B 15:43 / 16:14、Linyeshtwo 16:13 法师卡铁炉堡 → P116；Linyeshtwo 15:44、Linyeshfive 15:44 TypeError → P117；run.log 处理到 16:15，文件约第 46680 行）
- 2026-11-20 15:17（report 新条目：Linyeshfive 15:10 铁炉堡卡点 → P113；Linyeshtwo 15:14 耐久不足后迟修 → P109 已修、复查有效；其他下属无新条目；run.log 处理到 15:17，文件约第 44100 行）
- 2026-11-20 14:50（report 新条目：party_B 14:45 长途赶路法师没跟上、战士独自死 → P108（主 agent 进行中）+ P109 / P110；其他下属无新条目；run.log 处理到 14:50，文件约第 43500 行）
- 2026-11-20 13:45（report 新条目：Linyeshtwo 13:44 48 码外被 40 码上限拦下原地空转 → P105；其他下属无新条目；run.log 处理到 13:45，文件约第 41130 行）
- 2026-11-20 13:15（report 新条目：Linyeshtwo 12:44 Blood Sausage code 94 → 小问题（实为野外烹饪新配方）；party_B 13:15 赶路穿 Tunnel Rat 区团灭 → P102；其他下属无新条目；run.log 处理到 13:15，文件约第 40289 行）
- 2026-11-20 12:16（report 新条目：Linyeshfive 12:14 追战士灵魂 → P99 已修；party_A 12:15 Dust Devil → P100；Linyeshone 12:14 journal 误调 REST_HP → directives 回滚；其他下属无新条目；run.log 处理到 12:16，文件约第 39319 行）
- 2026-11-20 11:44（report 新条目：Linyeshtwo 11:15 / 11:43 同点围攻 → P98；Linyeshfour 11:13 山脊走不动 → P96 补充；Linyeshfive 11:45 战士倒下后法师不撤 → P99；party_B 11:42 密集营地 → P98；Linyeshone / Linyeshthree / party_A 无新条目；run.log 处理到 11:44，文件约第 38286 行）
- 2026-11-20 10:50（report 新条目：Linyeshone 09:41 地铁 + NameError → 地铁已关、NameError 已自愈；Linyeshtwo 10:43 目标区走不到 → P97；Linyeshfive 10:43 追队长 2184 码 → 地铁失败 + P97；party_A 09:45 地铁 → 已关；party_B 09:40 / 10:15 / 10:42 → P92 重开、P97；Linyeshthree / Linyeshfour 无新条目；run.log 处理到 10:50，文件约第 36340 行）
- 2026-11-20 09:05（report 新条目：Linyeshfour 09:02 战斗标记残留 + 看不到集火目标 → 小问题，并进 P93 第 3 条；其他下属最后一条 ≤02:45，已处理；run.log 处理到 09:05，文件约第 34800 行）
- 2026-11-20 02:46（report 新条目：Linyeshtwo 02:10 背包 59/64 → 小问题；Linyeshthree 02:07 Sinister Strike → 已有小问题；Linyeshfour 02:12 Renew → 已修；party_B 02:45 来回去训练师 → P89 重开；其他下属无新条目；run.log 处理到 02:45，文件第 30570 行）
- 2026-11-20 01:46（report 新条目：Linyeshfour 01:44 热更新 NameError → 已自愈，不立项；party_B（无时间戳）01:24 后 20 分钟 0 战斗 → P86 重开；其他下属无新条目；run.log 处理到 01:46，文件第 30093 行）
- 2026-11-20 01:16（report 新条目：Linyeshtwo 01:14 Thelsamar 刷新点集体没找到 → P86；其他下属无新条目，最后一条 ≤00:44；run.log 处理到 01:15，文件第 29668 行）
- 2026-11-20 00:46（report 新条目：Linyeshone 00:43 刷点选在死亡点 100 码内 → 实为 P84；Linyeshthree 00:43 复活后立即再死 → P84；Linyeshfour 00:44 避让死后才标记 → P80 重开；party_A 00:45 P80 复发 → P80 重开；Linyeshtwo / Linyeshfive / party_B 无新条目；run.log 处理到 00:46，文件第 29208 行）
- 2026-11-20 00:16（report 新条目：Linyeshtwo 00:13 陡坡卡死 + 原地探索 → P82；Linyeshthree「16:13」条（实际是 00:13，时间写成了系统 UTC）战斗中吃 Food → 小问题；party_A 00:12 Dust Devil → P80 已修；其他下属无新条目；run.log 处理到 00:16，文件第 28786 行）
- 2026-11-19 23:46（report 新条目：Linyeshfour 23:43 两条（团灭建议调低 MOB_LEVEL_ABOVE → 纠正为 P80；code 141 刷屏 → 小问题）；其他下属最后一条 ≤22:47；run.log 处理到 23:46，文件第 28388 行）
- 2026-11-19 22:47（report 无新条目：各下属最后一条都 ≤22:15，已处理；party_B 的无时间戳 strategy 条目是旧的；run.log 处理到 22:46，文件第 27575 行）
- 2026-11-19 22:15（report 新条目：Linyeshone 21:13 / 22:13、Linyeshfour 21:43 / 22:13、Linyeshthree 22:13、party_A 22:15 都是 Riverpaw 营地连死 → P75；其他下属无新上报；run.log 处理到 22:17，文件第 27226 行）
- 2026-11-19 20:45（report 新条目：Linyeshtwo 20:13 卡在 [-5414,-233,439] 原地等炉石 → P74；其他下属无新上报；run.log 处理到 20:44，文件第 26211 行）
- 2026-11-19 19:15（report 新条目：Linyeshone 16:44 Riverpaw Outrunner 50 码 → 小问题；Linyeshtwo 18:44 / 19:14 协助循环 → P66；其他下属无新上报；run.log 处理到 19:18，文件第 25177 行）
- 2026-11-19 14:45（report 新条目：Linyeshone 14:14 暴风城探索卡点 → P61；其他下属无新上报；run.log 处理到 14:44，文件第 19618 行）
- 2026-11-19 13:15（report 新条目：Linyeshone 12:42 去 Osric Strang 卡住 → P57；其他下属无新上报；run.log 处理到 13:12，文件第 18941 行）
- 上一次：2026-11-19 12:20（report 新条目：party_A 11:45、Linyeshone 11:44 溺水 → P54；其他下属无新上报；run.log 处理到 12:14，文件第 18459 行）
- 上一次：2026-11-19 10:20（report 新条目：Linyeshfive 05:10 Deeprun Tram、09:40 物体交付 → P50；Linyeshfour 09:43 寻路卡死 → P48；Linyeshone 09:44 NOT_STANDING、Linyeshthree 09:45 code 26 → 都是 P47 统计错误，已在 directives 纠正；run.log 处理到 10:16，文件第 16018 行）

## 已提交的公共方案（等主 agent 处理）
- 第 1 轮 P1–P6：已处理（P3/P5 暂不改）
- 第 2 轮：P7、P8、P10 已修；P9 部分实现；P11 未做
- 第 3 轮：P12 物体交任务点冷却没生效（高）；P13 B 队接任务不同步（高）；P14 潜行者 code 26 / 法师边走边施法（中）；P15 金币/ token / 击杀计数指标（低）；无治疗队伍学急救、任务奖励按职业分配（低）
  - 主 agent 17:25 处理：P12、P13(2)、P14 已修且第 4 轮确认有效；P15 部分；急救/奖励分配未做
- 第 4 轮：P16 A 队任务退避失效 + 无刷怪兜底，70 分钟 0 战斗（高）；P17 B 队背包满长途存仓、买包/急救/烹饪原料（中）；P18 长途交任务穿过熊区死亡（中）；P15 token 仍为 0（低）；战略：A 队 MOB_LEVEL_ABOVE 2→3 供参考
  - 主 agent 10:30 UTC 处理：P16 已修且第 5 轮确认有效；P17 只做了第 4 条（有效）；P18 只做了第 1 条前半；P15 未改
- 第 5 轮：P19 刷怪被锁在 anchor 附近的 5–6 级怪（高）；P20 专业学习/配方/工具没有钱和用途门槛（中）；P21 B 队 Winter Wolf ↔ 探索来回切（中）；P22 Judgement 可能缺 Seal、code 26 复发（低）；P15（低）；附：物体交任务点 3 小时标记疑似没跨热重载
  - 主 agent 11:30 UTC 处理：P19、P20、P21 已实现；P22 只改了 Seal→Judgement；P12 跨热重载、P15 未做
  - 第 6 轮确认：P20 有效（0 支出）；P21 来回切消失；P19 对 B 有改善，A 看不出（被 P23 盖住）
- 第 6 轮：P23 A 队反复集火同一只够不到的怪，30 分钟 0 击杀（高）；P24 B 队刷怪点按单点退避、整片落空后原地扩大探索 + 背包满频繁回城（高）；P25 定位分配同秒抖动（低）；P22 补充 code 26 记距离/朝向；P15（低）
  - 主 agent 12:40 UTC 处理：P23 全做、P24 第 1–3 条；21:00 用户排查后又做了 P11、P14 重开、P22 重开（射程）、code 62、烹饪火堆、Sinister Strike 扣连击点、D2/D4/D6/A1/A2/A9/B5/D8 等 efficiency 条目
  - 第 7 轮复查：P23 有效（有副作用 P30）；P24 第 1–2 条有效、第 3 条被热更新清掉；P11 日志有效、kpi 字段没出现；P14、P22 有效；code 62 无效重开（P30）；烹饪部分有效（P32）；code 26 修理后消失；OBJ_ENDER_BUILD NameError 已修
- 第 7 轮：P26 热更新清掉 party 状态（高，也是 P25 根因）；P27 at_npc 被打断/超时就放弃，37 次「没看到 NPC」（高）；P28 B 队 Headhunter ↔ Ice Claw Bear 折返（高）；P29 有 100 金不采购：包/急救/Staves（高）；P30 「过去帮忙」不看 BAD_TARGETS、坐着施法（中）；P31 A 队长途拉开连死（中，P18 扩到所有小队）；P32 烹饪 interrupted 刷屏（低）；P33 自动修理没触发（低）；P15（低）
  - efficiency.md 状态建议写在 proposals 第 7 轮里（本轮不允许改那个文件）：A1/A2/B1/B2/D8→✅，B3/C5/D1/D4→⚠️，D2 实际 ❌
  - 主 agent 23:55 处理：P26、P27、P30、P32 已实现；P28 第 1–2 条、P29 第 1–2 条、P31 第 1 条、P33 部分
  - 第 8 轮复查：P26、P27、P30、P33 有效；P28 锁定有效但目标走不到（→P37）；P29 包和武器技能有效，战士买包失败、急救没做（→P36 重开）；P31 第 1 条样本不足，第 2–3 条重开为高；P32 interrupted 有效，缺材料仍试（P32 补充）；P11/P15 连续两轮样本不足（缺 recorder 重启）
- 第 8 轮：P34 潜行者反复打已死的 Murloc，160 次标记（高）；P35 去商人/武器大师前不查货单/教学单（中）；P36 战士包 + 急救（高，P29 重开）；P37 Frostmane Headhunter 走不到，68 次 0 到达（高）；P31 重开（高）；P32 补充（低）；P15/P11（低）
  - efficiency 状态建议：B3/D1/D4/E2→✅，B5→❌（6 瓶药剂从没用过），A9/C5/D2 保持
  - 主 agent 00:55 处理：P34、P37、P35、P32 补充已实现；P36 第 1–2 条；P31 重开第 1–2 条、第 3 条部分；B5 加了日志；efficiency 已按建议改
  - 第 9 轮复查：P34 有效；P36 包有效、急救无效（重开）；P31 第 1–2 条有效；P35 无效（重开，_WM_NO 没起作用）；P32 补充无效（重开）；P37 样本不足，且第 3 条在新行程开始时误判；B5 没有「[药剂]」日志，偏向没被调用；P11/P15 连续三轮样本不足
- 第 9 轮：P36 重开（高）、P35 重开（中→高）、P31 第 3 条湖边连死（高）、P38 又买学不了的配方（中）、P39 补接已交任务 / 补任务行程被截走（低）、P32 补充重开；需要用户决定：专业工具被「不买武器/护甲」规定拦下
  - efficiency 状态建议：D2→✅，C5/B5/A9/D6 保持
  - 主 agent 01:30 处理：P35 重开、P38、P31 第 3 条、P37 第 3 条、P39 第 1 条、牧师跳过已死队友、B5 日志已实现；P36 改为「诊断更正」（B 早已学急救，缺的是布）；P32 补充、复活重复、P11/P15 没做
  - 第 10 轮复查：P35 有效（写盘未走到）；P38、P31 第 3 条、P37、P34（关闭）、P39 第 1 条有效；P36 部分有效（法师 0 绷带）；B5 无效，根因是 P40；P32 补充、跳过已死队友样本不足；P11/P15 连续四轮样本不足
- 第 10 轮：P40 热更新漏掉 materials/tactics 最后的改动（高）；P41 物体交任务点 3 小时冷却后又白跑（高）；P42 被用户规定挡住的专业工具还专程去买（中）；P39 第 2 条补充：牧师 Gold Dust Exchange 被修前误判挡到 03:16（中）；小问题：友方 Guard Roberts 当刷怪点、Gouge 分控 facing、练武器时 Seal 失败无原因、邮箱找不到、单人长途交任务
  - efficiency 状态建议：A9 炉石部分→✅（飞行保持 🆕），B5 ❌ 加 P40 说明，A8/C5 ⚠、D6 🆕 保持
  - 下发：A 队 MOB_LEVEL_ABOVE 2→3（带解除条件：60 分钟湖边死 2 次或团灭 1 次就回 2；牧师 9 级后回 2）
  - 主 agent 02:55 处理：P40、P41、P42 已实现；P39 第 2 条改为一次性清理；分控 Gouge 失败 2 次后 60 秒不派
  - 第 11 轮复查：P40、P42、分控 Gouge 有效；P41 样本不足（obj_skip 04:47 / 04:59 才到期）；P39 第 2 条清理有效但 47 没做成（→P44）；MOB_LEVEL_ABOVE=3 有效、解除条件没触发；P32 补充倾向有效；P11/P15 连续五轮样本不足
- 第 11 轮：P43 B 直线步行去暴风城、战士进 Searing Gorge（高，紧急，请主 agent 决定是否现在炉石）；P44 A 来回换任务目标 40 分钟 0 战斗（高）；P45 Elixir 没用就不见了（中）；P46 背包没满就清包（低）；小问题：A 13 分钟无日志、Seal 练剑失败、邮箱、turnin_issues 不记走不到
  - efficiency 状态建议：B5 ❌ 加 P45 说明，A9 飞行 🆕 加 P43 说明，C5 ⚠ 再看一轮，D6 🆕 保持
  - 战略：取消 B 经矿道去西部荒野会合的计划（bot 不会坐地铁），B 留 Dun Morogh / Loch Modan；A 在 P44 修好后战斗仍 <15 场/人且牧师 8 级就去西部荒野

  - 主 agent 05:05 处理：P43、P44、P46 已实现；P45 找到原因（药剂被当食物吃）并修复
  - 第 12 轮复查：P43、P44、P41（物体交任务接口）、P32 补充、D6 有效；P44 产生新的两种怪来回跑（P44 补充）；P45、P46 样本不足；P11 字段出现但数值被 P47 污染；P15 连续六轮无效
- 第 12 轮：P47 kpi 日志字段跨日污染（高）；P48 A 在暴风城 1 小时 43 分钟 0 战斗：训练师反复去、at_npc 等队友 22 分钟、长途行程被城里杂事打断、学 Fishing（高）；P44 补充 两种怪互相冷却来回跑（中）；P49 Mining Pick 买 3 次（中）；P50 Bitter Rivals 物体交付 9 次失败、冷却没生效（中）；P51 B 法师掉队 40 分钟（低）；小问题：进程重启丢行程、Westfall Deed、HoJ 射程、code 62 残留、邮箱、credits 来源
  - efficiency 状态建议：D6、C5 → ✅；A8 ⚠、A9 🆕、B5 ❌ 加说明
  - 战略：A 潜行者和牧师 10 级后去 Westfall（Sentinel Hill 绑炉石）；B 做完 Dun Morogh 后去 Loch Modan

- 第 13 轮复查：P48、P49、P50 冷却、P51 第 1 条、code 62、Westfall Deed 有效；P47 未生效（recorder 没重启）；P51 重开（法师掉队）；P44 补充第 1 轮、P45 / P46 第 2 轮样本不足；P15 连续第 7 轮无效
- 第 13 轮：P52 B 走不到 Loch Modan + 刷怪选 12 级目标 + 7 级任务拉回 1820 码（高）；P50 补充 物体重试专程长途（中）；P51 重开（中）；P53 A 穿 Duskwood（中）；P54 水里分装备 / 绷带溺水（中）；P55 飞行 current_node 字典没解析（低）；P56 HoJ / Gouge 分控不看射程（低）；P47 需重启 recorder（高）
  - efficiency 状态建议：A9 飞行 🆕 补 P55，A8 ⚠ 补 P50 补充，B5 ❌ 补说明
  - 战略：A 去 Westfall 并在 Sentinel Hill 绑炉石；B 在 P52 修好前留 Dun Morogh 刷 Frostmane Hold / Rockjaw 9–10 级怪

- 第 14 轮复查：P52 选点、P51 重开（战斗数）、P50 补充、P54、P55、P46 有效；P51 无日志 >5 分钟仍 1 次（部分）；P52(3)、P53、P56 样本不足（第 1 轮）；P44 补充样本不足（第 2 轮）；P45 无药剂无法验证，建议关闭；P47 第 3 轮未生效（需用户重启 recorder）；P15 第 8 轮无效
- 第 14 轮：P57 送信任务步行进暴风城卡住、10 分钟后重试（高）；P58 到新据点不绑炉石、炉石被打断的人步行（中）；P59 友方 NPC 当刷怪点（低）；P36 补充 法师 0 绷带、任务物品反复交易（低）；P47 需重启（高）
  - efficiency 状态建议：A9 飞行 🆕 补 P57 说明，A3 ⚠ 补 P52，B5 ❌ 补说明，新增「到新据点先绑炉石」🆕
  - 主 agent 13:40 处理：P58、P59、P36 补充已实现；P57 第 1–2 条（第 3 条门口路点没做）
  - 第 15 轮复查：P57 任务交掉、走不动 18→0，有效（但第 2 条误判 Return to Lewis，见 P60）；P58 B 有效、A 绑在暴风城（部分）；_rehearth 有效；P59 有效；P36 补充 任务物品交易有效、法师绷带仍 0（无效第 1 轮）；P56、P52(3)、P53 样本不足第 2 轮；P44 补充第 3 轮，建议挂起；P51 无日志 >5 分钟 5 次（部分）；P47 第 4 轮未生效；P15 第 9 轮无效
- 第 15 轮：P60 没开暴风城飞行点 + 主城绑炉石 + Return to Lewis 计划缺「坐飞行」（高）；P61 A 在暴风城里探索、同一卡点 15 次（高）；P62 B 从 Loch Modan 走不回 Kharanos、走不到 Thelsamar 西边（高）；P63 at_npc 停在 Kharanos 酒馆外 33–39 码（中）；P64 quest_plans.json 热更新后只剩一队（低）；P47 需重启（高）
  - efficiency 状态建议：A10 🆕→⚠，A9 补 P60，新增「不在主城里找怪」🆕、「走通的路线反方向照着走」🆕

- 主 agent 14:55 处理：P60、P61、P63、P64 已实现；P62 第 1、3 条（第 2 条不做）
  - 第 16 轮复查：P60、P61、P62、P63、P64、P36 补充（b）有效；P56、P53、P52(3) 建议关闭；P41/P50 战士交掉、法师没交（→P69）；P44 补充挂起；P47 第 5 轮未生效；P15 第 10 轮无效
- 第 16 轮：P66 B 队长「过去帮忙 Frostmane Troll」死循环 43 分钟、法师几乎无日志（高，紧急）；P65 quest_too_hard 任一来源怪太高就搁置整个任务 + quests.json sources 只留 4 种（高）；P67 法师训练师选了翻山的 Marryk（中）；P68 潜行者水里卡 55 分钟、队长等 45 分钟（中）；P69 Bitter Rivals 法师没交掉（中）；P70 炉石绑在 Mechanostrider Merchant、省 306 码也炉石（低）；P47（高）
  - efficiency 状态建议：A9、A10、A12 → ✅，A11 保持 🆕，A3 ⚠ 补 P65，B5 ❌ 建议和 P45 一起关闭

- 主 agent 19:40 处理：P65、P66、P67、P69、P70 已实现；P68 第 1–2 条（第 3 条没做）
  - 第 17 轮复查：P66、P67、P69 有效；P68 队员侧有效，但「原地等炉石」用到了队长身上（→P74）；P65「太高」误判 6→0 有效，任务交掉样本不足（第 1 轮）；P70 炉石门槛有效、home_name 样本不足；P47 第 6 轮未生效；P15 第 11 轮无效
- 第 17 轮：P71 A 配方 / 灵魂绑定裤子来回交易（中）；P72 同一配方邮寄 6 次「成功」仍在包里（中）；P73 已完成任务被判「没有」白跑补接（中）；P74 B 队长卡山坡原地等炉石 12 分钟（中）；小问题：刷怪选稀有怪 Timber/Shorty、上限外的 Great Goretusk 当后备、热更新集中 25 次；P47（高）
  - efficiency 状态建议：A3 ⚠ 补说明（B 只剩 8–9 级怪），A6 ⚠ 补 P73，A11 🆕 保持，B5 ❌ 建议关闭

- 主 agent 21:45 处理：P71–P74、稀有怪过滤已实现（4c400c8，21:19 上线）；P47 重启 recorder；21:26 f6516d1 探索上限 1200 码；用户关闭 P15
  - 第 18 轮复查：P47、P70、P71、P72、P73、P74、探索上限有效；稀有怪过滤只在刷怪候选有效（任务需求没过滤 → P75）；P65 重开（3 个任务 3 小时 0 交）
- 第 18 轮：P75 上限外 / 稀有来源怪当后备刷新点，Vultros 路线穿 Riverpaw 营地 5 死 2 团灭（高）；P65 重开（高）；P76 灵魂跟着全队行程走，牧师 32 分钟才复活（中）；P77 B 长途放弃后反方向炉石、炉石被打断（低）
  - efficiency 状态建议：A3 ⚠ 补 P75，B8 ⚠ 补营地说明，A11 🆕 保持，B5 ❌ 建议关闭
  - 主 agent 22:40 处理：P75、P65 重开、P76 已实现；P77 部分（只改炉石被打断）
  - 第 19 轮复查：P75 上限外来源不进 needs 有效（第 1 轮）；P65 重开、P76、P77 样本不足（第 1 轮）
- 第 19 轮：P78 collect 任务的低级来源借用物品质心当刷新点，Murloc Raider → [-11093,2066] 17–20 级鱼人区、Rusty Harvest Golem → [-10576,1710] Harvest Watcher / Foe Reaper 区（高，紧急）；P79 B focus 选只差远处探索的 Frostmane Hold，A Pilot's Revenge 没被选（中）
  - efficiency 状态建议：A3 ⚠ 补 P78，B5 ❌→⚠（检查日志在跑、包里没药剂），新增「只差远处探索点的任务不占 focus」🆕，A11 🆕 保持

- 主 agent 22:56 处理：P78、P79 已实现
  - 第 20 轮复查：P78 目的地有效、任务样本不足（第 1 轮）；P79 选点有效、417 没交（部分，→P81）；P75、P76 有效；P77 炉石有效、跨区样本不足（第 2 轮）；P65 重开未达标（第 2 轮，还差 1 小时）
- 第 20 轮：P80 `_overcap_near` 数了友方 NPC、漏了单只游荡的 Dust Devil 19 级，A 4 死 3 团灭（高）；P81 Mangeclaw 只有 1 个 DB 刷新点没被用，B 探索 26 分钟（中）；小问题：ledger 修理合进卖物品、复活后 code 141 刷屏；观察：A focus 38 ↔ 22 来回换
  - efficiency 状态建议：A13 → ✅，A3 ⚠ 补 P80，A11 🆕 保持
  - 提示词演化第 1 轮：7 个下属各迁 1 条 strategic（g1 / party_B g3），新增 tactical：party_A g2、party_B g2、Linyeshfour g2、Linyeshfive g2
  - 主 agent 23:55 处理：P80 第 1–3 条、P81、ledger 修理拆分、code 141 退避已实现（brain v155–v162）
  - 第 21 轮复查：P80 有效（第 1 轮，修后 22 分钟 0 死）；P81 选点有效、417 卡在路上（部分，→P82）；ledger、code 141 样本不足；P65 重开第 3 轮 0 交（Okra 被 P83 卡住）；P78 第 2 轮、P77 第 3 轮样本不足（P77 建议并进 P82）
- 第 21 轮：P82 B 从 Thelsamar 往北卡在 [-5321,-2642]，掉回 Dun Morogh 任务后原地探索，44 分钟 0 战斗（高）；P83 Rusty Harvest Golem 尸体从不拾取、23:40–00:14 A 全部没拾取，Okra 0（高）；小问题：复活后战斗中吃 Food；观察：潜行者落单死亡、Goretusk 重生退避翻倍到第 14 次
  - efficiency 状态建议：A3 ⚠ 补 P83，A11 🆕 保持，新增「走通的路线能从中途接上」🆕
  - 提示词演化第 2 轮：verify ok party_A g2、Linyeshfour g2；drop party_B g2（P81 已修）；新增 party_B g4（P82 诊断）、party_A g3（拾取/击杀比）；Linyeshfive g2 条件没触发，留着

  - 主 agent 00:27 处理：P83、P82 第 1、3 条、战斗中吃 Food 已实现（brain v163–v167）
  - 第 22 轮复查：P83 拾取有效（0/35 → 11/12），Okra 2/3 任务样本不足；P82 有效；P77 有效关闭；ledger 修理、Food 战斗中吃有效；code 141 指标定错（积压事件）关闭；P80 重开（集火和路线不查游荡怪）；P65 重开第 4 轮未达标，从 00:24 重新算 2 小时；P78 第 3 轮样本不足
- 第 22 轮：P80 重开（高）；P84 灵魂医者复活带复活虚弱马上开怪（高）；P85 清包卖掉 Linen Bandage（中）；小问题：Seal 本地失败无原因、法师选了用不了的匕首奖励；观察：B「钱够了去学武器技能」是否长途
  - efficiency 状态建议：A14 → ✅，A3 ⚠ 补 P80 重开，C3 补 P85，新增 🆕 复活虚弱
  - 提示词演化第 3 轮：drop party_B g4（P82 已修）；新增 party_A g4、Linyeshthree g2（灵魂医者复活后的死亡按复活虚弱判断）；Linyeshfive g2 样本不足留着

  - 主 agent 00:55 处理：P80 重开第 1–3 条、P84 第 1–3 条、P85、Seal 日志带原因、法师匕首奖励已实现（brain v180）
  - 第 23 轮复查：P80 重开有效（第 1 轮，修后 20 分钟 0 死）；P85 不卖绷带有效，绷带 N>0 样本不足（不掉布）；P83 拾取有效（第 2 轮）；P82 路线有效；P78 目的地有效、任务样本不足（第 4 轮）；Seal 日志有效；P84、匕首奖励样本不足；P65 重开进行中（到 02:24）；B 学武器技能长途观察关闭
- 第 23 轮：P86 B 在 Thelsamar 东侧 15 分钟 0 战斗、刷新点全「没找到」而 DB 有怪，怀疑 `_safe_pull_ents` 覆盖了 ents（高）；P87 清包卖专业工具又专程去买（中）；P88 Seal 2.6 码报 ERR out of range（低）
  - efficiency 状态建议：A3 ⚠ 补说明，C3 补说明，C6 🆕 保持，新增 🆕「清包不卖已学专业的工具」
  - 提示词演化第 4 轮：verify ok party_A g4、Linyeshthree g2（conf 0.75，未升级）；新增 party_B g4（看最后一场时间）、Linyeshone g2（Seal ERR out of range → P88）、party_A g5（买了又卖 → P87）；party_A g3、Linyeshfive g2 到期自动删

  - 主 agent 01:25 处理：P86 第 1–3 条、P87、P88 已实现（brain v187，01:23:29）
  - 第 24 轮复查：P80 重开有效关闭（完整 60 分钟 0 死）；P83 拾取有效关闭；P88 有效（第 1 轮）；P86 A 有效、B 无效重开；P87 样本不足（没清包）；P84 第 2 轮、P85 N>0 第 2 轮、P78 第 5 轮样本不足；P65 重开进行中（到 02:24）
- 第 24 轮：P86 重开（高，B look 里没有目标怪 + 「符合 1 只」仍判没有怪 + 缺区域级换区）；P89 A 6 小时没去训练师，牧师缺 Resurrection、潜行者缺 Kick（高，trainer_for 700 码上限）；小问题：Sinister Strike 2.7 码 ERR out of range、Renew 同血量连发 8 次、热更新抓到半成品文件
  - efficiency 状态建议：A3 → ✅，C6 / C7 🆕 保持，新增 🆕「训练师远也要去学」「一片落空整片换区」
  - 提示词演化第 5 轮：verify ok party_B g4；drop Linyeshone g2（P88 已修）；新增 Linyeshthree g3（近战 <5 码 out of range）、Linyeshfour g3（Renew 同血量连发）、party_A g6（trained 落后）；party_A g3、Linyeshfive g2 这一轮内到期
  - 主 agent 02:05 处理：P89 第 1–3 条、P86 重开第 1–3 条、Sinister Strike 日志、Renew 跳过、hot.py SETTLE=10 已实现；wow-bot 02:00 重启
  - 第 25 轮复查：P89 A 有效（trained 12/12/11、牧师有 Resurrection）、B 回归（重开）；P86 重开样本不足（B 没刷怪）；P88、P85、热更新半成品关闭；Renew 有效（第 1 轮）；P87、P84、Sinister Strike 样本不足；P65 重开期限到 0 交 → 再开
- 第 25 轮：P89 重开（高，2000 码放宽把 B 带去 Ironforge 学 Rend r2，80 分钟 0 战斗）；P90 已学的高级 rank 仍判缺技能、去别的训练师白跑（中）；P91 去 Goldshire 学技能时绑了炉石（中）；P65 再开 Murloc Eye 被别的来源截走（高）；小问题：B 背包 59/64、B 队长和法师互等 12 分钟无日志、绑定物品重复分配
  - efficiency 状态建议：D5 ⚠ 补说明，A10 ✅→⚠（P91），A15 / C6 / C7 🆕 保持
  - 提示词演化第 6 轮：verify ok Linyeshthree g3、Linyeshfour g3；新增 Linyeshtwo g2（已学技能仍判缺 → 报 core）、party_B g5（放弃后又去同一目的地）、party_A g7（核对 home_name）、Linyeshfour g4（Resurrection 复活队友）
  - 主 agent 02:58 处理：P89 重开第 1、3、4 条（第 2 条部分）、P90、P91、P65 再开、Infantry Tunic 绑定已实现
  - 第 26 轮复查：P89 重开、P90、P91 有效（第 1 轮）；P87、P84、P78、Renew、B 背包、Sinister Strike 日志关闭；P86 重开部分有效；Infantry Tunic 部分有效（交易路径还重试）；P65 再开无效（Murloc 来源 0 趟，锁定没触发）
- 第 26 轮：P92 别的玩家清刷新点被当成等重生、退避翻倍（高）；P65 重开第 2 次 Murloc Eye 来源从没进 pts（高）；P93 res_party 静默不复活（中）；P94 灵魂医者复活后落单追队长被打死（中）；P95 B 卡 Thelsamar 西山坡 28 分钟（中）；小问题：Deeprun Tram、战斗标记残留 / 看不到集火、Tome of Divinity 日志
  - efficiency 状态建议：D5 / A10 / C6 / C7 → ✅，A15 🆕→⚠，新增 🆕「有别的玩家在清就换片」「先清尸体旁的怪再复活」
  - 提示词演化第 7 轮：上一轮 4 条 tactical 未复查就过期；新增 party_A g5（P92 诊断）、party_B g6（卡点诊断）、Linyeshfour g4（复活核对）、Linyeshthree g4（落单追队长死亡）
  - 主 agent 09:21 处理：P92、P65 重开第 2 次、P93、P94、P95 已实现（brain v15）；之后主会话 09:12–10:22 上线地铁 / B 转场 / 买包 / 探索 / 嘲讽 / 闷棍（PR #23–#27），用户 10:20 关地铁
  - 第 27 轮复查：P92 部分有效 → 重开；P65 重开第 2 次、P93、P94、P95 样本不足；「不知道 X 在哪」日志关闭；地铁关闭有效
- 第 27 轮：P96 飞行 / 炉石按直线距离判断，A 从暴风城翻山走回 Westfall（高）；P97 B 路线第 140 步目标区 16–18 级、Thelsamar 旁有同级来源不去，战士在那被打死（高）；P92 重开 自己的尸体被当成别人在清（中）；小问题：锁定来源把同一趟算 3 趟、502 约 75 秒、跨大陆交付任务挂着
  - efficiency 已改：A9 ✅→⚠，A16 🆕→⚠
  - 提示词演化第 8 轮：party_B g4+g6 → g10（长期），g7+g9 → g11；删 party_A g5；party_A g1 → g8；新增 party_A g7、party_B g12
  - 主 agent 11:00 处理：P96 第 1 条（只接在 needs 循环）、P97、P92 重开、锁定来源同一趟已实现；11:17 击飞运行时检测（_kb_check、deaths jump_10s）
  - 第 28 轮复查：P97 选点有效（26 场、0 次去目标区），418 样本不足；P94 有效（第 1 次）；P86 重开 B 战斗部分有效关闭；P96 第 1 条、P92 重开、锁定来源、击飞、P93、P95、P65 样本不足
- 第 28 轮：P98 B 无治疗队选进密集区 (-5045,-2912)、集火 40–85 码外的怪，5 死 2 团灭（高）；P99 法师追战士的灵魂被打死、坦克死后不撤（中）；P96 补充 at_npc 长途交任务翻山脊 16 分钟（高）；小问题：背包还空就专程进主城买包、日志来源名和目的地不符；观察：战士 12 级技能在 Ironforge
  - efficiency 状态建议：B8 ⚠ 补 P98，D2 补说明，C6 ✅、C8 🆕 保持
  - 提示词演化第 9 轮：party_A g7 → g9（加同一卡点 ≥3 次走不动）；新增 party_B g13（同级围攻数 80 码怪数）、Linyeshfive g2（追战士灵魂）；下属 memory.md 无「监督指导」小节
  - 主 agent 11:57 处理：P98、P99、P96 补充、专程买包已实现（brain / tactics v10）
  - 第 29 轮复查：P98 有效（第 1 轮，19 分钟 0 死、418 交掉，P97 一并关闭）；P92 重开有效（第 1 次）；跨大陆交付不出发有效；P99、P96 补充、买包、击飞样本不足（第 1–2 轮）；P93 / P95 连续两轮样本不足；P65 第 4 轮 36 分钟仍 0 趟（12:40 再判）
- 第 29 轮：P100 游荡高级怪只在选目的地 / 开怪时查，战斗中换目标和赶路不查，圣骑被 19 级 Dust Devil 打死（中）；P101 锁定来源和有人在清打架，A 10 分钟只打 4 场（中）；小问题：圣骑按 hp_last_30s 首值误调 REST_HP 50→65（directives 回滚）
  - efficiency 状态建议：B8 满 60 分钟后改 ✅，A3 补 P100 说明，C8 🆕 保持
  - 提示词演化第 10 轮：verify ok Linyeshfive g2、party_B g13、party_A g2；Linyeshone g1 → g3（看 combat.jsonl hp_hit）；新增 party_A g10（锁定和有人在清冲突报 core）；party_A g9、party_B g12 没样本留着；下属 memory.md 无「监督指导」小节
  - 主 agent 12:23 处理：P100、P101 已实现（brain v12、tactics v11）
  - 第 30 轮复查：P100 有效（第 1 轮，60 分钟 0 死、≥60 码集火 0）；P98 选点有效、死亡没达标（原因 P102）；P92 重开无效 → 再开；P65 第 2 次重开无效 → 第 3 次重开；P101、P99、P96 补充、击飞、P93、P95 样本不足（P93 / P95 已三轮，建议单元测试后关闭）；专程买包关闭
- 第 30 轮：P102 B 路线 Return to Brock 步行去铁炉堡、路上团灭（高）；P65 第 3 次重开（高，先加来源诊断）；P92 再开 玩家 无也判有人在清（中）；P103 清包选暴风城商人（低）；P104 潜行者选布甲奖励（低）；小问题：野外烹饪 Blood Sausage code 94、留给另一队的 Worn Mail Vest 被卖、法师 hp 采样
  - efficiency 状态建议：A3 ✅ 补 P100，B8 ⚠ 补 P102，C8 🆕 保持，新增 🆕「交完任务当场接同一 NPC 的后续任务并学飞行点」
  - 提示词演化第 11 轮：drop party_A g10（P101 已修）；party_A g8 → g7（最低等级 13）；party_B g13 扩成 g12 并 verify 升长期；新增 party_B g13（长途行程先对照战略）；supervisor g2+g4 冲突合并成 g4；下属 memory.md 无「监督指导」小节
  - 主 agent 13:40 处理：P102、P65 诊断 + 兜底、P92 再开、P103、P104、Blood Sausage、留给另一队的物品已实现（热更新）
  - 第 31 轮复查：P101 有效（第 1 次，解除到出发 11 秒）；P100 第 2 轮有效（第三项指标出现）；P65 诊断有效、任务没动（原因是任务 22 占着 needs 循环 → P106）；P92 再开倾向有效；P102、P103、P104、Blood Sausage、留物品、P99、P96 补充、击飞、P93、P95 样本不足
- 第 31 轮：P105 B 无治疗 40 码上限和 60 码走近之间有空档，48 码外的怪 32 分钟 0 战斗（高）；P106 A 锁定来源和等重生退避冲突、锁定期间被路线拉回、needs 循环不跟 focus（中，P65 的直接原因）；小问题：_src_diag_tick 热更新半成品、战士 Battle Shout 仍判缺技能
  - efficiency 状态建议：B8 ⚠ 补 P105，C9 🆕、A3 ✅ 保持
  - 提示词演化第 12 轮：新增 party_B g14（40 码空档诊断）、party_A g8（锁定 vs 退避）；party_B g13、Linyeshfive g2 没样本留着；下属 memory.md 无「监督指导」小节
  - 主 agent 13:58 处理：P105、P106 已实现（brain v26–v27、route v3）；14:20 P107 合队上线；14:4x 起用户要求分析死亡，主 agent 在做 P108（没治疗时队长掉头汇合、尸体高度差先走近再量、变羊先放、控制失败写原因），proposals.md 里还没有 P108 小节
  - 第 32 轮复查：P105 空档有效、B 战斗数没达标（原因转 P109 / P110）；P106 有效 4/5，Westfall Stew 没交（→P111）；P102 路线有效；P92 再开、P99、Blood Sausage 关闭；P103 有效；P104、留物品、P96 补充、击飞、P93、P95（第 6 轮）、P107 样本不足
- 第 32 轮：P109 B 装备坏了，修理被 P108 汇合压住，满血被单只同级怪打死（高，P108 补充）；P110 无任务刷怪 `spots()` 不查密度，Rockjaw / Stonesplinter 两次死（高）；P111 A 去北岸 Murloc 3 趟 0 到达（中，P65 下一层）；P112 「赶路太慢」炉石后更远（中）；小问题：战士学了用不上的武器技能、清包被 502 打断、B focus 一直是 314 请加 SKIP_QUESTS
  - efficiency 状态建议：D4 ✅→⚠、C6 ✅→⚠、A2 ✅→⚠，A9 补 P112，B8 补 P110
  - 提示词演化第 13 轮：drop party_B g14（P105 已修）、party_A g8（P106 已修）、Linyeshfive g2（P99 已修）；verify ok party_B g13；party_B g12 → g14（去掉「≥3 只围攻」前提，长期）；party_B g11 → g15、supervisor g4 改写成合队（P107）；新增 party_A g8（同一来源 3 趟没到达）、Linyeshtwo g3（装备坏了之后的死亡）、Linyeshfive g2（铁炉堡门外卡点），都是 tactical；下属 memory.md 无「监督指导」小节
  - 主 agent 15:10 处理：P109 第 1–3 条（+ 队长在据点不出镇接人）、P110、P111 第 1 条、P112、B SKIP_QUESTS {314, 6392} 已实现；15:13 地铁打开
  - 第 33 轮复查：P109 修理有效（上线 33 秒修好）、掉队炉石无效（→P113）、不出镇接人有效（15:09 后 0 死）；P110、P111、P112、P105、P107、P104 样本不足；P93 / P95 第 7 轮
  - 主 agent 15:47 处理：P113 第 1–4 条已实现（15:2x 热更新），补了 P108 小节；地铁单人试坐没做（交用户决定）
  - 第 34 轮复查：P113 部分有效（15:27:31 炉石回到 0 → 1，被 15:28 服务器回滚抵消；[掉队]、[据点等人] 日志有效；B 战斗 0 / 0 没达标 → P116）；P108 跑尸指标被 P115 污染、分控派冷却中技能 7/7；P109 B 0 死但 0 战斗；P111 第一趟走到并拿到 1 个 Murloc Eye，任务样本不足；P110、P112、P105、P107、P104、P96 补充、击飞样本不足；P93 / P95 第 8 轮
- 第 34 轮：P114 A 去暴风城训练师直线走进海里，三人溺水，溺水掉血被当成「赶路时被攻击」停在水下（高）；P115 潜行者灵魂在尸体和 949 码外灵魂医者间来回跑 28 分钟以上（高）；P116 法师站在已开的 Gryth Thurden 飞行点旁只会等炉石，B 1 小时 0 战斗（高）；P117 服务器故障时 status 为 None 抛 TypeError、kpi 经验被污染（中）；小问题：分控派给冷却中的技能、尸体处复活后回队穿 Murloc 营地
  - efficiency 状态建议：A9 ⚠ 补 P114 / P116，C6 ⚠ 补 P115，D4 / A2 / B8 ⚠ 保持
  - 提示词演化第 15 轮：verify ok party_B g16；drop party_B g13（地铁打开后过时）；新增 party_B g17（掉队者在已开飞行点旁）、party_A g9（跑尸循环），都是 tactical；下属 memory.md 无「监督指导」小节
  - 请主 agent 手动：法师从 Gryth Thurden 飞回 Thelsamar；潜行者 16:30 还是灵魂就手动在哨兵岭复活
  - 主 agent 16:34 处理：P114 第 1–4 条、P115 第 1–3 条、P116、P117、分控冷却已实现（16:33 重启 wow-bot / wow-recorder）；回队穿营地、P93 / P95 没做；sidecar fd 耗尽补到 benilla #11
  - 第 35 轮复查：P115 有效（第 1 轮，灵魂 2.5–6.4 分钟、每次 1 条）；P116 机制有效（[掉队飞行] 3 条、16:31 会合），B 战斗没达标（→P118 / P119）；P117 kpi 有效、故障保护样本不足；P114、分控冷却样本不足；P111 第 3 轮任务样本不足
- 第 35 轮：P118 路线 revisit 不看 SKIP_QUESTS，把 B 拉回已放弃的 Return to Brock（高）；P119 全队飞行不核对每个人到没到，法师留在 Thelsamar 步行追 1600 码、在 Stonesplinter 区死，中点汇合也该飞（高）；P120 灵魂计时全队共用，牧师刚死就判跑尸超 8 分钟，队长一个人长途被围死（高）；小问题：顺手修理没走过去、迟到事件刷 cast_fails
  - efficiency 状态建议：C6 再看一轮改 ✅，A9 ⚠ 补 P119，B8 ⚠ 补 P120，D4 / A2 ⚠ 保持
  - 提示词演化第 16 轮：drop party_B g17（P116 已修）、party_A g9（P115 已修）；新增 party_A g9（跑尸计时串用）、party_B g17（全队飞行后有人没到），都是 tactical；下属 memory.md 无「监督指导」小节
  - 请主 agent 手动：法师在 Morhan Coppertongue 修理；战士接 Return to Brock 后飞回 Thorgrum Borrelson 在 Thelsamar 交
  - 主 agent 16:58 处理：P118、P119 第 1–2 条、P120、顺手修理 too far、迟到事件不计 cast_fails 已实现（route v2、brain v6 热更新）；P119 第 3 条没做
  - 第 36 轮复查：P118 有效（第 1 轮，17:17:53 跳过 Return to Brock）；P120 有效（第 1 轮，误报 1 → 0）；P115 第 2 轮有效关闭；P117、迟到事件、分控冷却有效；P119 部分有效（落地核对在法师落地前做了 → P122）；顺手修理、P114 样本不足；P116 B 战斗 0 没达标；P111 / P65 第 4 轮任务样本不足
- 第 36 轮：P121 队长「过去帮忙」和路上清怪不看等级 / 稀有，A 被 20 级稀有 Foe Reaper 4000 团灭（高）；P122 法师起飞晚、空中被追队接管、落点不对，B 2 小时 0 战斗（高，P119 下一层）；P123 B 路线第 147 步 Filthy Paws 在 Silver Stream Mine 密集区（中）；小问题：服务器 001920 没有更新日志、等人时反复 Battle Shout、修理商没看到
  - efficiency 状态建议：C6 → ✅，A9 ⚠ 补 P122，B8 ⚠ 补 P121 / P123，D4 / A2 ⚠ 保持
  - 提示词演化第 17 轮：drop party_A g9（P120 已修）；verify ok party_A g2；party_B g17 改写成「先看 code 58 和空中追队」；新增 Linyeshfive g3（code 57 / 58 和空中追队，tactical）；下属 memory.md 无「监督指导」小节
  - 主 agent 17:30 处理：P121 第 1–2 条、P122、P123（SKIP 307）、Battle Shout 已实现（brain v12、support v2）；P121 第 3 条没做；001920 changelog 缺数据文件，记 manual-5
  - 第 37 轮复查：P123 有效（第 1 轮）；P116 有效关闭；P120 第 2 轮有效关闭；P109 修理有效；P121 没遇到强怪样本不足；P122 飞行样本不足、code 58 0，code 57 是另一个问题（P124）；Battle Shout 倾向有效
- 第 37 轮：P124 法师卡骑乘状态 1 小时、所有施法 code 57（高，请主 agent 先手动处理）；P125 P105「走近到上限内再找」不查密度，B 在 Tunnel Rat 密集区团灭（高）；P126 队长在灵魂医者处修理后不动，牧师一个人低血追 900 码穿农场死（中）；P127 路线 lows 不看放弃名单，focus 314 ↔ 287 来回换（低）；小问题：A 补落后任务打断 Murloc 锁定、绕路清怪不看回复，牧师 74 秒无日志
  - efficiency 状态建议：C6 ✅ 补 P126，B8 ⚠ 补 P125，A9 ⚠ 补 P124，D4 / A2 ⚠ 保持
  - 提示词演化第 18 轮：verify ok Linyeshone g3、party_B g14、Linyeshfour g2；Linyeshfive g3 改写成「57 不飞行连续 >5 分钟是卡状态」；新增 party_B g18（走近进密集区）、party_A g8（追队途中死亡）、Linyeshtwo g4（迟到 evt 不算死亡），都是 tactical；下属 memory.md 无「监督指导」小节
  - 主 agent 18:02 处理：P124（手动重进世界 + 自动 `_stuck_mount_check`，benilla #47）、P125 第 1–4 条、P126 第 1–2 条、P127 已实现（brain v17–v22）；P126 第 3 条、DETOUR 回复、锁定挡 lag 没做
  - 第 38 轮复查：P124 有效关闭（57 修后 0）；P127 日志有效、focus 仍 287（→P128）；P125 部分有效 → 重开；P126 第 1 条有效、第 3 条要做；P121 / P122 第 2 轮样本不足
- 第 38 轮：P128 B 全员 12 级后转场卡 clear，`_doable` 不看 SKIP_QUESTS（高）；P125 重开 `_approach_far` 和 `spots()` 换怪名不查密集点（高）；P126 第 3 条追队 / 中点汇合路线不查密度（中→高）；小问题：死亡点退避挡住全部 Murloc Raider 点、牧师被怪追时队长判够不到、战斗标记在时剥皮
  - efficiency 状态建议：B8 ⚠ 补 P125 重开 / P126 第 3 条，A9 ⚠ 改 P124 说明（不在飞行后），C6 ✅ 补，D4 / A2 ⚠ 保持
  - 提示词演化第 19 轮：verify ok party_B g18、Linyeshtwo g4；drop Linyeshfive g3（P124 已修）；party_B g18 改写（加 `_approach_far`、换怪名两个入口）；新增 party_B g19（转场清理卡放弃名单）、Linyeshfive g3（追队路线进密集区），都是 tactical；下属 memory.md 无「监督指导」小节
  - 第 39 轮复查：P128 有效关闭（clear → travel）；P125 重开第 1 轮有效（B 死亡 3 → 0）；P126 第 3 条、P121、P122 样本不足；P124 保持关闭
- 第 39 轮：P129 B 转场不先飞铁炉堡、`_follow_travel` 时限到期后各走各的、离地铁口约 1000 码就进站判失败停 30 分钟、战士事后进了地铁地图、法师按跨地图假距离 5467 码追（高）；P130 A 队长 / 治疗死后在怪群旁原地等、治疗是灵魂时照常过去帮忙（高）；P131 治疗被追判够不到不帮致死、潜行者卡点后队长没回头接（中）；小问题：Westfall Stew 19:32 前被死亡避让挡、北岸路线穿 Riverpaw 营地、「全队去刷」日志缺坐标
  - efficiency 状态建议：A9 ⚠ 补 P129，C6 ✅ → ⚠，B8 ⚠ 保持
  - 提示词演化第 20 轮：drop party_B g19（P128 已修）；verify ok party_A g8（tactical，conf 0.75 不升级）；新增 party_A g9（原地等跑尸在怪群旁）、Linyeshfour g4（够不到不帮时自疗）、party_B g19（没走到地铁口就进站）、Linyeshfive g4（跨地图假距离），都是 tactical；下属 memory.md 无「监督指导」小节
  - 主 agent 18:58 处理：P129 第 1–3 条、P130 第 1–2 条、P131 第 1–2 条、「全队去刷」日志坐标已实现（brain v4–v6）；19:17（agent-only 轮，supervisor 没跑）修了法师 Wetlands 墓地死亡循环（中点汇合去掉 `not _ldr_res` + `_death_spots` 兜底，brain v11）
  - 第 41 轮复查：死亡循环修复有效（同处 10 → 0）；P131 倾向有效（1 次够不到，没死）；P121 撤退机制有效（B 9 次）；P129、P130 样本不足；P126 第 3 条重开（队长去接人路线不查密度）；P125 重开第 2 轮无法判断
- 第 41 轮：P132 B 困在 Wetlands 墓地：全队炉石时法师是灵魂、`party.hearth_at` 照写挡 1 小时，队长从墓地发起去接人 / 回城修理被 26–29 级 Dragonmaw 围死（高，紧急，请主 agent 手动炉石）；P126 第 3 条重开（高）；小问题：修理决定拖 49 分钟才执行、B focus 是地铁里的 Deeprun Rat Roundup、A Westfall Stew 被补落后任务占着
  - efficiency 状态建议：A9 ⚠ 补 P132，C6 ⚠ 补 P126 第 3 条重开，B8 ⚠ 补 P132
  - 提示词演化第 21 轮：verify ok Linyeshfive g3（conf 0.7，不升级）；新增 party_B g20（高级区出发的行程被围死）、Linyeshtwo g5（死亡区域不是练级区不评估 REST_HP），都是 tactical；其他 tactical 没样本留着；下属 memory.md 无「监督指导」小节
  - 主 agent 19:57 处理：P132 第 1–3 条（含 P126 第 3 条重开）已实现（brain v12–v15，19:47–19:53）；20:03 重启 wow-bot；20:08 brain v2 修了 B 修理来回飞（proposals 里没小节，记为 P133）
  - 第 42 轮复查：P132 有效（第 1 轮，修后 Wetlands 0 死、7 分钟内两人回 Thelsamar）；P129 第 1 条、P122 有效（第 1 轮）；P130 倾向有效；P121 部分有效（撤退没带上治疗 → P134 第 4 条）；P100 重开（→P134）；P126 第 3 条、P131 样本不足
- 第 42 轮：P134 A 牧师 5 分钟死 3 次：`_avoid_death_trips` 只查前 3 个候选、`hop_toward` 轨迹回放不查游荡怪、尸体旁复活点不看游荡范围、撤退不带治疗、复活虚弱的人一个人追队（高）；P133 B 修理后来回飞（中，主 agent 已改代码待补处理结果）；小问题：party_B 把自己的 lv12 当攻击者等级、合队后当面交装备、Thelsamar 邮箱、Heavy Linen Bandage code 92
  - efficiency 状态建议：A3 ✅→⚠（P134），A9 ⚠ 补 P132 / P129 有效，C6 ⚠ 补 P134 第 5 条，B8 ⚠ 保持
  - 提示词演化第 22 轮：drop party_B g20（P132 已修）；verify ok Linyeshtwo g3 / g4 / g5、Linyeshfour g2、party_A g2 / g8；party_B g15 改写成 g21（全员 12 级转场中）；新增 party_A g10（撤退后治疗被打死）、party_B g20（攻击者等级查 classic.db）、Linyeshfive g5（转场途中缺技能不报），都是 tactical；下属 memory.md 无「监督指导」小节
- 第 33 轮：P113 法师卡在铁炉堡 13 分钟无日志、掉队炉石被旧版 1 小时冷却挡住、战士空等（高）；小问题：地铁打开没先单人试坐（提醒）、poll_server_updates 热更新半成品；P108 在 proposals 里没有小节
  - efficiency 状态建议：D4 ⚠ 补说明，C6 / A2 / A9 / B8 ⚠ 保持
  - 提示词演化第 14 轮：verify ok Linyeshtwo g3、Linyeshfive g2（tactical，conf <0.85 不升级）；supervisor g4、party_B g15 按地铁打开改写；新增 party_B g16（据点空等 ≥10 分钟、距离不变按 core 报）；下属 memory.md 无「监督指导」小节
## 主 agent 已处理（不再提）
- P1 连击点清零加 1.5s 冷却、P2 复活后先回满、P4 双手武器不配盾、P6 MOB_LEVEL_ABOVE 按小队设置；guide turn-in 的 NameError 和存仓参数看起来已修
- 幽灵走路中断（13:43 修好）、不能装备的物品记忆跨热重载保留、队长等人/帮队员打/60 码分段移动、跳过怪物高 2 级以上的任务、只在死亡后修理、专业材料不卖

## 下一轮要检查（从 run.log 约第 53290 行起）
- 提示词演化：先 `guidelines.py tick` / `show`；复查 tactical：party_A g10（撤退后治疗被打死）、party_B g20（攻击者等级查 classic.db）、Linyeshfive g5（转场途中缺技能不报）、party_B g19、Linyeshfive g4、party_A g9、Linyeshfour g4、party_B g18、Linyeshfive g2 / g3
- P134：A 被 Dust Devil 打死次数（修前 60 分钟 2）；「路线绕行后仍要经过 18 级游荡怪」同一秒之后选中的目的地有没有被查过；「[轨迹] 沿之前走通的路线分段去」之后 1 分钟内被高级游荡怪攻击；尸体旁复活后 3 分钟内同一处再死；「[撤退] … 全队撤」后 1 分钟内死亡；复活虚弱期间追队死亡
- P133：「[修理优先] 到了 X 附近却没看到修理商」次数；修理后有没有再「全队从 Gryth Thurden 飞到 Thorgrum Borrelson」；主 agent 有没有补 P133 处理结果
- P129 终点：「[地铁] 全队已到暴风城」、暴风城交 Stormpike's Order、开 Dungar、到哨兵岭；bot/roster.json 出现后只给还在的小队写指令（合队后没有 B 键）
- P132 第 2 轮：B 不再进 Wetlands；P126 第 3 条：「队长过去接」途中死亡
- P130 / P131：A「原地等…跑尸回来」期间死亡；「够不到」后 3 分钟内死亡
- A Patrolling Westfall（4/8）交掉后 Westfall Stew 回到 needs、Murloc Eye 3/3、交掉
- 顺手修理 too far、P114、P119 第 3 条、P110、P112、P105、P107、P104、P96 补充、击飞、P93 / P95（第 14 轮，建议关闭）、服务器更新日志新条目

## 教训
- 第 42 轮：「避开 X」类检查要看有没有数量上限。`_avoid_death_trips` 每次只查 3 个候选，第 4 个不查就当目的地，日志表现是同一秒先标了 3 个「路线绕行后仍要经过游荡怪」，接着「全队前往」第 4 个点。看到这种同一秒的标记之后，要核对被选中的那个点有没有被查过。
- 第 42 轮：移动有不止一条路线来源。选点检查用 `safer_path`，真正走的时候 `hop_toward` 先用旧轨迹（`[轨迹] 沿之前走通的路线分段去`），旧轨迹不查游荡怪。复查避让类修复时，把「检查用的路线」和「实际走的路线」分开对。
- 第 42 轮：修复上线后 kpi 60 分钟窗口里大半是修前的数据（B 14 人次死亡全在 19:53 之前）。判 P132 时按 deaths.jsonl 的时间切在上线那一刻，不按 kpi 判。
- 第 41 轮：「全队用炉石」类动作要看每个人当时是不是活着。18:53 法师是灵魂，炉石对他无效，`party.hearth_at` 照样写了，之后 1 小时「炉石还在冷却」挡住了全队，法师自己那块炉石其实一直能用。看到「炉石没回到旅店」时，先对一下那个人同一时刻的死亡 / 释放灵魂时间。
- 第 41 轮：一个「让队员原地等、队长过去接」的修复，把危险从队员身上转到了队长身上。复查汇合类修复时要看两边：队员 0 死不够，还要看队长去接的那段路（这次 19:00 Tunnel Rat 区、19:18 Dun Algaz 两次死）。人困在高级区时，安全的做法只有原地等炉石。
- 第 41 轮：墓地本身安全不代表能从墓地出去。Wetlands 墓地 (-3299,-2430) 60 码内只有 Spirit Healer，但往南 80 码是 26–29 级 Dragonmaw 营地。早先记下的修理决定（18:55）拖到 19:44 才执行，从墓地出发 25 秒就团灭。看死亡时要把当时执行的行程追到它是什么时候决定的。
- 第 39 轮：「已验证」只验证了状态机进了下一阶段（P128 clear → travel），不等于转场能走完。复查转场 / 长途类修复要一直看到终点（地铁到站、到哨兵岭、roster.json），中间每一段（步行到入口、时限、进站、出站、会合）都单独看日志。
- 第 39 轮：run.log 没有日期，`grep -n` 全文件按时间匹配会混进前一天同一分钟的行（第 24803 行那批 18:44 Frostmane Troll 就是昨天的）；一律只看本轮起点行号之后的结果。
- 第 38 轮：战略放弃名单（SKIP_QUESTS）要在每个「挑任务」的地方生效：pick_focus（已有）、路线 revisit（P118）、路线 lows / lag（P127）、转场清理 `migrate._doable`（P128 漏了）。给「放弃 X」的战略时，把这几处都对一遍；复查时除了看日志行没了，还要看「[来源诊断]」的 focus 和 deaths.jsonl 的 focus_quest 是不是真的换了。
- 第 38 轮：复查「避开密集点」类修复时，「[选怪] … 不走近」出现了不等于挡住了。同一分钟还有别的走近动词（「超过 60 码不主动开，全队走近再找」、换了怪名的「无任务，全队去刷」），要把死亡坐标离跳过点的距离也算出来。
- 第 37 轮：同一个施法失败码持续一小时、跨死亡复活都不消失（法师 code 57 NOT_MOUNTED，11 级没有坐骑），是角色状态卡住，不是「骑乘中补 buff」。上一轮我把 57 和 58 一起归到飞行中施法，P122 的验收指标就混进了另一个问题。看失败码时先按时间分布看：集中在一两分钟是时机问题，一直不断是状态问题。
- 第 37 轮：P123 只挡住了路线任务这一个入口，B 照样死在同一片。第 32 轮的教训要再加一条：「走近到上限内再找」（P105）也是选点入口，它直接 goto 目标坐标，不看密度。立项「不去 X 区」时，把路线、needs、`spots()`、集火走近、过去帮忙五条路都对一遍。
- 第 37 轮：P94 的汇合只写了「队员在灵魂医者处」的方向。队长在灵魂医者处、队员在尸体处时，修理优先（P109）和复活虚弱不开怪会让队长原地不动，队员自己低血追。复查汇合类修复时，把「谁在远处」两个方向都看。「X 没跟上（离目的地 N 码）」时，先看 X 自己同一分钟有没有 code 58 NOT_ON_TAXI。有的话他还在空中，落地核对做早了；空中出现「规划路线追上队长」说明追队逻辑没看飞行状态。两次飞行（16:34、17:07）都是法师线程在 at_npc 时做配方 / 附魔检查，起飞晚约 1 分钟。
- 第 36 轮：避开高级怪的修复只查 DB 里固定的游荡怪（Dust Devil）不够。稀有怪（Rank 4，如 Foe Reaper 4000，41 个可能刷新点）每次只刷一个，按 DB 看不出现在在哪，要看实时 look；「过去帮忙」这条路径也要单独查等级。
- 第 35 轮：战略放弃名单（playbook SKIP_QUESTS）只在选 focus 时生效，路线 revisit 2 小时后会把它拉回来。给「放弃 X」的战略时，要查 X 在路线里的步骤号，复查时看 `[路线] … 回头做` 有没有选中它。
- 第 35 轮：「全队 X」的日志只代表队长发起，不代表每个人都做到了。全队飞行、全队已到之后，要用队员自己的「离队长 N 码」核对，队长说到了而队员在 1600 码外。
- 第 35 轮：共用一个队伍级计时（`party._ghost_since`）的逻辑，在第二个人出事时会直接用第一个人的时长。复查「等 N 分钟后继续」类逻辑时，看清计时是按人还是按队。
- 第 34 轮：掉队 / 卡住的脱困方案不能只给一条路。P113 只靠炉石，服务器回滚后炉石有真实 1 小时冷却，法师就站在已开的飞行点旁边干等 1 小时。看掉队问题时先查 party_*.json 的 fp_known 和掉队者坐标附近的飞行管理员。
- 第 34 轮：deaths.jsonl cause=溺水、attackers 空时，同一时间的「赶路时被攻击」是溺水掉血被当成被打，不是有怪。要看当时的行程目的地（这次是去暴风城训练师），不是看刷怪选点。
- 第 34 轮：服务器故障（status 字段为 None、全员重进世界）会让位置回滚，修复上线后的「已回到」一类成功会被抵消。复查时把故障时间段单独列出来，kpi 60 分钟窗口里的经验值也可能变成累计值（xp_gained 71149）。
- 第 33 轮：一个修复上线后，热更新会保留旧代码写在对象上的状态（这次是旧版 `straggler_hearth` 写的 1 小时 `_solo_hearth_at`），新逻辑的重试被它挡住。复查「失败后 N 分钟重试」类修复时，先看修复上线前那次失败写了什么冷却、到什么时候过期。
- 第 33 轮：队员线程没日志不等于在走路。法师 15:01:47 后 15 分钟 0 行，队长那边的「掉队 N 码」7 分钟不变，两边对一下就知道是卡住了。
- 第 32 轮：一个「等队友 / 汇合」类修复（P108 第 1 条）会压住排在它后面的动作。B 战士装备坏了、修理商 40 码，汇合逻辑却把他带出镇子去接 1600 码外的法师，满血被单只同级怪打死。复查这类修复时，把修理、跑尸、炉石、清包这些「必须先做」的动作各对一遍，看有没有被它挡住。
- 第 32 轮：选点修复要把所有选点入口都列出来。P98 的密度过滤只接在 needs 循环的刷新点上，「无任务，全队去刷 X」走的是 `spots()`，两次把没治疗的队带进 80 码内 9–12 只怪的地方。下属 g12 又要求「≥3 只围攻」才数密度，2 只围攻的团灭就被判「不算密集」。
- 第 32 轮：「全队前往 X」的次数涨了不等于走到了。P106 修好后 Murloc 出发 0 → 3 趟，但 3 趟都停在 295–625 码外，被换来源、清包、502、炉石打断。复查行程类修复要数「到了 X 刷新点」，并记下每趟最近剩余距离。
- 第 32 轮：主 agent 可能在本轮同时改代码（brain 热更新 v28–v33，代码注释已用 P108）。新方案编号前先 `grep -n "P1[0-9][0-9]" bot/*.py`，避开代码里已经用掉的号。
- 第 31 轮：两个距离阈值之间会出现「既不打也不走近」的空档。P98 给无治疗队加了 40 码集火上限，而「走近再找」只在 60 码外触发，41–60 码的怪让 B 原地轮询 32 分钟。复查任何「加一个距离 / 数量上限」的修复，都要把它和已有的其他阈值（走近、刷新点「附近有怪」、整片落空）放在一起，看中间那段距离上 bot 会做什么。
- 第 31 轮：「[来源诊断]」里的「本 tick 任务」和 decisions.jsonl 的 focus chosen 可能不是同一个任务（任务 22 vs chosen 38）。判断「物品为什么轮不到」时先看这两个是否一致，不一致就查锁定 / 继续未完成任务这类覆盖 focus 的路径。
- 第 31 轮：战略写「炉石回 X」不会自己发生：bot 只在长途放弃、到新据点等少数场合用炉石。战略要求换区而 bot 没有对应触发时，直接请主 agent 手动操作一次，或写成 proposals 的触发条件。
- 第 30 轮：战略「留在 X 区」会被路线里的补接任务绕过。B 的 Return to Brock（6392）接任务人在铁炉堡，是飞行教学链（6391→6388→6392）的最后一步，bot 交 6388 时没当场接，几小时后从 Thelsamar 步行回去补接。下战略时要拿 party_*.json 的 route_i 和后面几步的 NPC 坐标对一下，看有没有步骤会把队伍拉出区域。
- 第 30 轮：「有人在清」判定要看括号里的玩家列表：「玩家 无」就是误判，尸体是自己杀的（拿 combat.jsonl 同一目标名的击杀时间对一下）。
- 第 29 轮：deaths.jsonl 的 hp_last_30s 是死前 30 秒，长战斗里第一个值已经在战斗中间（圣骑 43%），按它判「带低血开怪」会误诊；开打血量看 combat.jsonl 致死那一场的 hp_hit（86%）。下属照 g1 字面执行就调错了参数，写诊断类指导时要写清用哪个文件的哪个字段。
- 第 29 轮：两条各自有效的修复（锁定被截走的来源、有人在清就换片）会在同一个来源上互相抵消，日志表现为两种标记每 10–20 秒交替。复查「锁定 / 避让」类修复时，grep 同一来源在 10 分钟内有没有相反的两种标记。
- 第 28 轮：一个「改走近处同级来源」的修复（P97）验收时，只看等级上限不够，还要拿 classic.db 数新目的地 30 / 80 码内的怪。(-5045,-2912) 的怪全在上限内，但 80 码内 9 只三种怪，两人无治疗队 2 次团灭；同种怪在 Thelsamar 西南就有落单的点。
- 第 28 轮：修复接在哪条代码路径上要和日志动词对上。P96 的 `_slow_trip_reroute` 只接在「全队前往 X 刷新点」上，「全队去 X 交 [任务]」的 at_npc 长途行程照样翻山脊 16 分钟。复查移动类修复时，把所有长途动词（全队前往 / 全队去 … 交 / 全队去 … 买 / 去训练师）各数一遍。
- 第 28 轮：队员在队长死后马上「离队长 300 码，规划路线追上队长」，追的是灵魂。看第二个人的死亡时，先对一下队长「释放灵魂」的时间。
- 第 26 轮：「刷新点没找到」不一定是重生时间没到或过滤错了。服务器上有别的玩家（别的 bot 队伍），诊断「附近实体」里同名怪多数是 creature/死、还出现了不是 Linyesh 开头的玩家时，是有人在清这片。每轮用 `grep -o "[A-Za-z]*\[玩家"` 数一下非本队玩家。
- 第 26 轮：「锁定被截走的来源」这类修复只对出发过的来源有效。一个来源一次都没出发过（Murloc Eye 5 小时 0 趟），锁定永远不会触发。复查时先数每个缺的物品有几趟「全队前往」，0 趟就是选点阶段就丢了，要拿 classic.db 的刷新点坐标去核对 anchor 过滤。
- 第 26 轮：长间隔（6 小时）运行时先查主机和服务状态：`journalctl --user -u wow-bot` 能看到停止和重启的时间。这次 08:02–08:56 是主机重启，kpi 60 分钟窗口大半落在停机时段，不能按它判断。
- 第 26 轮：修复上线时已经在路上的行程不会被新逻辑拦下（B 02:51 出发去 Ironforge，02:58 才修好，拖到 03:44）。复查「不再去 X」类修复，要从修复后新发起的行程算起。
- 第 25 轮：一个放宽条件的修复（训练师 700 → 2000 码）要两队分别看。A 的训练师在走得通的 Goldshire，B 的在走不通的 Ironforge；放宽条件「trained 落后 ≥1 级」也会被不重要的 rank 升级触发。复查时先看每队「全队去训练师」的目的地坐标和能不能走到。
- 第 25 轮：「学习技能 [X]」之后又「缺技能 [X]」，说明缺技能判断按名字而不按 rank；`no_teach` 只管本级，升一级就失效。查训练师白跑时拿 trainers.json 的 rank 和 trainers 列表对一下训练师 entry。
- 第 25 轮：P58「到新据点先绑炉石」也会在办事路过的据点触发。任何「顺路去主城 / 训练师」的行程结束后，都要看 party_*.json 的 home_name。
- 第 24 轮：没有日志的「静默跳过」最难发现。`trainer_for` 超过 700 码就返回 None，`group_train` 不写日志，A 6 小时没学技能，日志里一条痕迹都没有。每轮拿 party_*.json 的 `trained` 和当前等级对一下，再看最后一次「学习技能」的时间。牧师缺 Resurrection 会让每次死亡都去灵魂医者，所以复活虚弱类问题也要先查这个。
- 第 24 轮：新加的诊断日志要先读它说了什么，再判修复有没有效。B 的「[刷新点诊断]」24/27 条是「符合的怪 0 只、可走近 0」，说明 look 里根本没有怪，P86 的「60 码外走近」没机会触发。不能只数「没找到」次数。
- 第 23 轮：一个修复如果在 leader_tick 里整份替换了 look 结果（`ents = _safe_pull_ents(...)`），下游所有用 ents 的判断都会跟着变，不只是选集火目标。复查这类过滤要同时看「刷新点没找到」「刷怪点没有怪」的次数有没有涨，并拿 classic.db 数刷新点核对（Thelsamar 东侧 100 码内 11 只 Mountain Boar，B 却 15 分钟 0 战斗）。
- 第 23 轮：下属写的「60 分钟战斗 ≈15 场」可能全在窗口前半段。B 13/15 场，最后一场 00:47:22，后面 28 分钟只有赶路和空转。按 15 分钟分段看 combat.jsonl，这条教训已经写进 party_B g4。
- 第 23 轮：「顺手买」类行为要和清包一起看：00:49 买的工具 00:53 就被清包卖了，00:54 又去买。查购买记录时，同时 grep 卖出清单里有没有同名物品。
- 第 22 轮：一种「避开 X」的修复要把所有能把队伍带到 X 的路都列出来再验：行程目的地、集火选目标（赶路途中顺手开的怪也算）、赶路路线、复活地点。P80 我只验了目的地就判有效，结果队长在路上开 90 码外的怪，把队伍拉进 Dust Devil 区。
- 第 22 轮：满血几秒内死、而且就在灵魂医者处复活后几分钟内，先算复活虚弱（≥11 级持续「等级 − 10」分钟，20 级起 10 分钟），把「灵魂医者复活: OK」的时间和死亡时间对一下。这类死亡下属会归到选点或拉怪上。
- 第 22 轮：复活那一秒一次冒出十几条同码施法失败，是读到的积压事件，不是真施法。给退避类修复定验收指标时，要数 kpi 的 cast_fails_by_reason，不要数 run.log 单秒行数。
- 第 21 轮：任务物品一直不涨时，除了查选点，还要数「loot:」行和击杀数。必掉铜币的怪（classic.db MinLootGold > 0）只要被拾取就一定有 loot 行，用它最好判断「尸体有没有被拾取」。这次就是这样发现 Rusty Harvest Golem 29 只 0 拾取的。
- 第 21 轮：写区域战略之前，先拿 quest_template.ZoneOrSort 核对任务属于哪个区。我把 417 / 433 当成 Loch Modan 任务，让 B「留 Loch Modan 做 A Pilot's Revenge」，其实 B 要翻回 Dun Morogh 东部才能做。
- 第 21 轮：一个修复让 bot 选对了目的地（「全队前往 Mangeclaw」），下一层问题往往是路走不通。复查选点类修复时，要接着看同一行程后面有没有「走不动 / 走不到」。
- 第 20 轮：复查「目的地附近有上限外的怪就不去」类修复，要拿 classic.db 的 Faction / NpcFlags 核对日志里列出的怪：Sentinel Hill 的 Gryan Stoutmantle、Protector Bialon 是友方 NPC，被算成了高等级怪；真正要命的是单只游荡的 Dust Devil（MovementType 1、spawndist 45），≥3 只的门槛挡不住它。
- 第 20 轮：「focus 选对了」不等于任务会动。focus=417 时要看后面的「全队前往 X 刷新点」有没有 X=任务怪；只有「全队探索」说明需求没找到去处（Mangeclaw 只有 1 个 DB 刷新点）。
- 第 19 轮：日志里「全队前往 X 刷新点 [坐标]」的名字不等于那个坐标真有 X。拿坐标去 classic.db 查 100 码内的刷新点：Murloc Raider 的「刷新点」是 Murloc Eye 物品质心，那里全是 17–20 级鱼人。复查「上限外来源不进 needs」类修复，要同时核对目的地坐标的怪物组成。
- 第 19 轮：focus 选了什么、候选有哪些，直接看 decisions.jsonl 的 kind=focus 行（cands + chosen），比从 run.log 猜快；B 的「无任务」就是这样查出 focus 被只差探索的任务占住了。
- 第 18 轮：P65 只验了「不再误判太高」就判部分有效，没验「上限内的来源真的被去刷、任务交掉」。修 A 的问题会顺带暴露下一层（排序把上限外来源放最后，但轮换时还是会轮到它们）。复查任务类方案要统计「去了哪些来源的刷新点」（按 `全队前往 X 刷新点` 计数）和任务交掉数。
- 第 18 轮：同一点 60 分钟死 3 次，先查当时的行程目的地（这次是 Vultros 26 级稀有精英），再拿 classic.db 的 Rank / MinLevel 核对；下属只会说「营地危险、要避让」，根因是目的地选错。
- 第 18 轮：灵魂状态的队员会被 `party.gather` 带走。死亡到复活的时间要看「释放灵魂」到「已在尸体处复活」，中间的 `[轨迹] 记下走通的路线` 起点能看出灵魂跑到哪去了。
- 第 18 轮：复活后马上出现的「evt: you died」和一批 CASTER_DEAD 施法失败是死前的事件迟到，不是又死了一次；以 deaths.jsonl 为准。
- 第 18 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json，efficiency 状态建议写进 proposals。
- 第 14 轮：「去新区域」的战略要配合任务链看：Westfall 第一站的 A Swift Message → Continue to Stormwind 是教坐飞行点的送信链，bot 没开过目的地飞行点时只能步行，会把全队拉出新区域。下指导前先看到达据点后会自动接哪些任务。
- 第 14 轮：run.log 里每条 `evt: cast failed` 打印两遍，按 grep 计数要除以 2 再和 kpi 比。
- 第 14 轮：`bind_inn` 只在旅店老板 60 码内触发，「到了某据点绑炉石」的指导不会自动发生，要看 party_*.json 的 home_name 确认。
- 第 14 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json，efficiency 状态建议写进 proposals。
- 第 13 轮：主 agent 标「已实现」但要重启常驻进程才生效的（kpi 被 recorder 缓存），先用 `ps` 看进程启动时间，早于修复时间就判「未生效」，不是「无效」。
- 第 13 轮：「连续两段走不动」的目标坐标要和 NPC / 城镇坐标对照：(-5368,-2936) 就是 Thelsamar，说明是整段去 Loch Modan 的路不通，不是某个刷怪点的问题。
- 第 13 轮：冷却生效不等于不浪费。物体交任务冷却到期后会从 1400–1750 码外专程回来，要看每次重试发起时离目标多远。
- 第 13 轮：刷怪目标要拿 mob_levels.json 核对等级和所在区域（Stonesplinter Scout 12 级、在 Loch Modan）。
- 第 13 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json，efficiency 状态建议写进 proposals。
- 第 12 轮：kpi 的日志字段只按「时:分:秒」截取，run.log 没有日期，会把前一天同一时段的行算进来（P47）。看到 kpi 里很大的施法失败数、交任务数时，先按 run.log 行号（从当天窗口开头那一行起）重新数，再判断。下属的上报也可能是被这个误导的。
- 第 12 轮：run.log 和 kpi 用的是北京时间（UTC+8），系统 `date` 是 UTC。memory 里的时间都按北京时间记。
- 第 12 轮：stacks.log 的线程栈能看出队长卡在哪里（这次是 at_npc 的 join 等队友 22 分钟）。队长长时间没日志时先看 stacks.log。
- 第 12 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json，efficiency 状态建议写进 proposals。
- 第 11 轮：经验/时正常（B 490/540）不代表在打怪。B 的经验全是窗口开头交任务给的，combat.jsonl 显示 2 小时 22 分钟 0 场。每轮先看每人最后一场战斗的时间。
- 第 11 轮：「没走到」的停留坐标要换算成区域。[-7288,-784] 在 Dun Morogh 以南的山里（Searing Gorge），说明是在直线走向另一个大区；目标在暴风城、出发点在丹莫罗/洛克莫丹时，bot 只会直线步行。
- 第 11 轮：日志里的「走到攻略坐标也没看到 X」要和当时离坐标的距离对照，这次离 1793 码也这样判了。
- 第 11 轮：「X 分钟后再来」冷却到期会让队长中途改目标；判断空转时要看每趟「全队前往」有没有走到，只数出发次数会看不出来。
- 第 11 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json，efficiency 状态建议写进 proposals。
- 第 1 轮所有下属 agent 都选择"不改"，这是对的（样本只有 1 小时，而且混着公共 bug）；不要让下属根据混了公共 bug 的数据去调参。
- deaths.jsonl 的坐标和 route_step 比 kpi 更能定位问题（B 队死亡全部在同一片区域）。
- 第 2 轮：只看 15 分钟、60 分钟的战斗数会被 metrics 断档误导，要和 run.log 的 "== 小队" 击杀计数、char_samples 的 total_xp 对照。一个角色的 total_xp 长时间不变，比 DPS 更能说明问题（不在队伍里或离得太远）。
- 第 2 轮：角色 agent 容易把"缺技能"提示误读成"一个技能都没学"（潜行者 code 26），给下属的结论要先核实。
- 队员凑钱后，要从 ledger 确认钱真的花在了技能上。
- 第 3 轮：同队两人经验差很大而击杀数接近时，先查任务是否共享（run.log "几人共享"），差距来自任务经验。
- 第 3 轮：日志写了"X 时间内不再去"不等于真的不去，要看后面有没有"全队去 X"。
- 第 3 轮：kpi 的 gold_copper_gained 不可靠，金币以 ledger 为准。
- 第 4 轮：kpi 60 分钟窗口里经验 500+ 但 fights=0 时，经验来自窗口开头的一次交任务，要看 combat.jsonl 每人最后一场战斗的时间，才知道空转了多久（A 队实际从 17:06 起没战斗）。
- 第 4 轮：下属调参前要核对死因和参数是否对得上：战士赶路途中被打死，却调高了开怪前的 REST_HP。
- 第 5 轮：战斗数恢复不等于效率恢复，要用 combat.jsonl 的 mob_level 和"经验/杀"判断；A 队 30 场/人却只有约 17 经验/杀。
- 第 5 轮：ledger 的 detail 是技能/物品 id（2550 = Cooking，6325 = Recipe: Brilliant Smallfish），要到 run.log 里对上名字再评估消费。
- 第 5 轮：父 agent 本次只允许写 agents/supervisor/ 下 4 个文件，长期指导没写进下属 memory.md，只放在 directives.json；以后按父 agent 的限制为准。
- 第 6 轮：kpi 的 fights 正常甚至偏高（37/62/52）而 xp=0 时，按 target_id 统计 combat.jsonl 的 killed，能直接看出是不是一直在打同一只打不到的怪。
- 第 6 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json。
- 第 7 轮：两次运行之间隔了 3.5 小时，只看 kpi 的 60 分钟窗口会漏掉中间的团灭（B 21:04）、收钱（21:04）、修复生效（20:30–21:30 A 队恢复击杀）。间隔长时按半小时统计 combat.jsonl，再分段看 run.log。
- 第 7 轮：同一行为反复出现时，先对照 `[hot] brain 已热更新` 的时间。清包冷却失效、定位分配抖动、「缺少武器熟练度」重复日志，都是热更新清掉了 party 状态。
- 第 7 轮：「到了 X 附近但没看到这个 NPC」里的坐标是 bot 自己停下的位置，不是 NPC 的位置。先拿 world_memory.json / npcs.json 的 NPC 坐标比距离，再判断是 NPC 不在还是根本没走到（这轮 37 次都是没走到）。
- 第 7 轮：run.log 里的「[人工指令]」是用户在手动干预（修理、收邮件）。看到它说明自动逻辑没做到，要追为什么。
- 第 7 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，efficiency.md 的状态建议写进了 proposals.md，长期指导只放在 directives.json。
- 第 8 轮：经验/时大涨时先看是不是任务奖励撑起来的。A 潜行者 1080 经验/时，实际 60 分钟只有 3 场战斗。
- 第 8 轮：「15 分钟内不选它」的 id 拿去 combat.jsonl 查 target 和 killed，能发现是在打一只早已死掉的怪（P34）。
- 第 8 轮：「走不到」要看剩余距离的变化。Headhunter 两趟都停在 735–800 码不动，全日志 68 次出发 0 次到达，说明是刷新点不可达，不是被别的目标拉走。
- 第 8 轮：死亡要看 hp_last_30s 的第一个值。以 33–37% 开头说明复活后没回血就打，和 REST_HP 无关。
- 第 8 轮：下属上报的结论要核对（法师说 4 个包只有 1 个有效，bag_total 64 说明 4 个都装上了）。
- 第 8 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件。
- 第 9 轮：run.log 只有「时:分:秒」没有日期，跨午夜时按字符串比时间会把 23:xx 算进 00:55 以后。按行号（从窗口开头那一行起）切日志再统计。
- 第 9 轮：主 agent 标「已实现」的「不再去」类记忆（`_WM_NO`），要找「记下不教」之后有没有再发起同一行程。本轮 4 分钟后就又去了。
- 第 9 轮：P37 的「3 分钟没进展就判走不到」在新行程开始的同一秒就判了，进度计时没在死亡/新行程时重置。新加的超时判断要看判定时间和行程开始时间的差。
- 第 9 轮：修复上线后只有约 20 分钟、而且两队都在主城时，战斗类指标都只能判「样本不足」，但采购、学技能、白跑这类行为指标可以判。
- 第 9 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json，efficiency 状态建议写进 proposals。
- 第 10 轮：主 agent 标「已实现」后，日志一条都没有出现时，先比文件修改时间和「[hot] X 已热更新」的时间。run.py 只监视 brain/route/support/quests/classes/items，tactics/materials/professions/danger 只跟着 brain 重载；在 brain 最后一次热更新之后才保存的这几个文件不会生效（B5 的药剂日志就是这样）。
- 第 10 轮：「走不到」写进 `skip_focus` / `bad_spots` 的时间要和当时在做的行程对照。01:16 A 在暴风城武器大师处被判 Kobold Miner 走不到，结果牧师的任务被挡 2 小时。
- 第 10 轮：kpi 的 `quests_turned_in_60m` 会把交不了的尝试也算进去，交任务数以 run.log「交任务 […] → … 'ok': True」为准。
- 第 10 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json，efficiency 状态建议写进 proposals。
- 第 15 轮：一个修复把任务交掉了，不等于全队回到正轨。P57 交掉送信任务后，链上的下一个任务（Return to Lewis）要「在飞行管理员处坐飞行」，bot 没开点、又在主城绑了炉石，A 整段困在暴风城。复查送信 / 教学链时要把整条链看到最后一个任务，并核对 fp_known、home_name。
- 第 15 轮：brain 里各个「顺手做」的检查有先后（bind_inn → discover_flight_points → accept → turn_in），前一个返回 True 会把全队带走，后一个就再也满足不了距离条件。看到「人到过 NPC 身边却没做某事」时，先看调用顺序。
- 第 15 轮：寻路能通常常是单向的。B 从 Dun Morogh 能走到 Thelsamar，反方向「path unreachable」20 次。判断「某条路能走」要两个方向分别看。
- 第 15 轮：quest_plans.json 是模块变量整份覆盖，热更新后只剩最后一个小队的计划（P64）；抽查 A 的计划要看 run.log 的「[攻略] 接任务 … 计划」行。
- 第 15 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json，efficiency 状态建议写进 proposals。
- 第 16 轮：run.log 没有日期，`grep -n` 整个文件会把前一天同一时段的行混进来（这轮差点把昨天 18:10–18:50 的 B 日志当成今天）。一律先 `awk 'NR>上次处理到的行号'` 再 grep，行号小于本轮起点的结果直接丢掉。
- 第 16 轮：「任务太高」的日志要拿 creature_loot_template 核对所有掉落来源的等级。quest_too_hard 只要一个来源超上限就整个搁置，而 quests.json 的 sources 只留了掉率最高的 4 种、不分区域，低级来源会被漏掉。
- 第 16 轮：kpi 的 fights 用的是 60 分钟窗口，窗口后半段的停摆会被前半段的战斗盖住（B 19 场，但 18:35 以后 0 场）。每轮看 combat.jsonl 每人最后一场的时间。
- 第 16 轮：伴随任务（Distracting Jarven）交掉会刷出限时物体，也会把 NPC 支走。两人队里第一个人交完，第二个人再去找 NPC 交就找不到了，要直接去物体。
- 第 17 轮：「邮寄成功」不等于寄出去了。拿拾取次数（loot 行）和邮寄次数对比：每件只拾取 1 次却寄了 6 次，说明附件没走；ledger 的 detail 就是物品 id，可以直接数同一物品的邮费次数。
- 第 17 轮：给队员写的脱困逻辑（等队长来接、原地等炉石）会被用到队长身上，队长没有人来接。复查这类修复时要分别看队长和队员。
- 第 17 轮：kpi 60 分钟战斗 ≥15 场也可能藏着前半段的空档（B 27 场，但 19:45–20:03 0 场），按 15 分钟分段看 combat.jsonl。
- 第 17 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json，efficiency 状态建议写进 proposals。
- 第 16 轮：本次父 agent 仍只允许写 agents/supervisor/ 下 4 个文件，长期指导只放在 directives.json，efficiency 状态建议写进 proposals。

## 2026-11-20 18:50 第 39 轮
- 数据：run.log 第 51067–51530 行（18:17–18:48）；kpi 18:40（窗口 17:40–18:40）。A 14/14/13，31 分钟 9 / 10 / 7 场，3 死 0 团灭（18:19 牧师队长判够不到；18:21 圣骑、18:26 潜行者在 Riverpaw 营地 (-9730,1451)），交任务 0，Murloc Eye 2/3。B 12/12，0 死；18:34:30 转场进 travel，步行 1738 码去地铁口，18:46:13 地铁失败（没走到），18:48 战士在地铁地图、法师在 Dun Morogh。更新日志没有新条目。Kiro credits 60 分钟 169.0。
- 复查：P128 有效关闭；P125 重开第 1 轮有效（B 死亡 3 → 0）；P126 第 3 条、P121、P122 样本不足；P124 保持关闭。
- 新方案：P129（高，转场不飞、时限到期后没走到就进站）、P130（高，原地等跑尸在怪群旁、治疗是灵魂时照常开怪）、P131（中，治疗被追判够不到、卡点后没回头接）；小问题：Westfall Stew 19:32 前被死亡避让挡、北岸路线穿 Riverpaw 营地、「全队去刷」日志缺坐标。
- 提示词演化第 20 轮：drop party_B g19；verify ok party_A g8；新增 party_A g9、Linyeshfour g4、party_B g19、Linyeshfive g4（tactical）。下属 memory.md 没有「监督指导」小节。memory.md 已 archive-rounds 只留 3 轮。
- 下发：directives.json 已更新；请主 agent 方便时手动让 B 飞 Gryth Thurden 再坐地铁；没有冻结类指导，没有重启，没有调用游戏接口。

## 2026-11-20 19:46 第 41 轮
- 数据：run.log 第 51530–52622 行（18:48–19:45）；kpi 19:45（窗口 18:45–19:45）。A 14/14/13，39 / 39 / 37 场，0 死，交 2 个任务，Murloc Eye 2/3。B 12/12，15 人次死亡 / 1 团灭，全部和 Wetlands 有关：法师 18:48 按跨地图假距离追队进了 Dun Algaz，全队炉石时他是灵魂，冷却按队记挡 1 小时；之后队长去接人、回城修理都从墓地出发被围死。两人现在都在 Wetlands 墓地。更新日志没有新条目。Kiro credits 60 分钟 105.7。
- 复查：死亡循环修复（主 agent 19:16）有效；P131 倾向有效；P121 撤退机制有效；P129、P130 样本不足；P126 第 3 条重开；P125 重开第 2 轮无法判断。
- 新方案：P132（高，紧急：炉石时有人是灵魂、冷却按队记；困在高级区时队长照常发起去接人和修理专程；请主 agent 手动炉石），P126 第 3 条重开（并进 P132 第 3 条）；小问题：修理决定拖 49 分钟、B focus 是 Deeprun Rat Roundup、A Westfall Stew 被补落后任务占着。
- 提示词演化第 21 轮：verify ok Linyeshfive g3；新增 party_B g20、Linyeshtwo g5（tactical）。下属 memory.md 没有「监督指导」小节。
- 下发：directives.json 已更新；没有冻结类指导，没有重启，没有调用游戏接口。

## 2026-11-20 20:16 第 42 轮
- 数据：run.log 第 52622–53290 行（19:45–20:15）；kpi 20:10（窗口 19:10–20:10）。A 14/14/13，27 / 23 / 24 场，3 死（都是牧师，19:54–19:59，两次 Dust Devil、一次复活虚弱追队时被 Defias 打死），交任务 0，Patrolling Westfall 4/8。B 12/12，P132 19:53 上线后 Wetlands 0 死，两人 19:54 / 20:00 炉石回 Thelsamar 修好，20:03 起转场，20:15 在铁炉堡去训练师 Dink。wow-bot 20:03:19 重启。更新日志没有新条目。Kiro credits 60 分钟 90.0。
- 复查：P132 有效；P129 第 1 条、P122 有效；P130 倾向有效；P121 部分有效；P100 重开（并入 P134）；P126 第 3 条、P131 样本不足。
- 新方案：P134（高，A 游荡怪检查 3 个上限 / 轨迹回放 / 尸体旁复活点 / 撤退不带治疗 / 复活虚弱追队），P133（中，B 修理后来回飞，主 agent 20:08 已改代码）；小问题 4 条。
- 提示词演化第 22 轮：drop party_B g20；verify ok Linyeshtwo g3 / g4 / g5、Linyeshfour g2、party_A g2 / g8；party_B g15 → g21；新增 party_A g10、party_B g20、Linyeshfive g5（tactical）。下属 memory.md 没有「监督指导」小节。
- 下发：directives.json 已更新；没有冻结类指导，没有重启，没有调用游戏接口。
- 2026-11-20 23:45：B 已并入 A，只剩小队 A（5 人）。A 回避区改为 Riverpaw (-10840,1250) 半径 200 码 + Defias (-11050,1500) 150 码，到 11-21 01:15 再评估；Manhunt 147 的 Morgan 在 (-9806,-932)（Elwynn 一侧），下一趟去 Goldshire 时顺路做。上次处理到的报告时间：23:43（Linyeshone / Linyeshtwo 最后一条）。
## 2026-11-21 00:15 第 50 轮
- 数据：run.log 第 56828–57878 行（23:45–00:14）；kpi 00:10。A 5 人（15/14/14/13/12），合队后 23:40–00:14 0 死，A 经验/时约 1445 / 1263 / 1263。更新日志无新条目。
- 复查：P144 有效、P145 有效、P146 无进展重开为 P149（Morgan 被 bad_spots 剔空）。新方案 P147（高频空转 71 条）、P148（invalid target）、P149；小问题 2 条。
- 提示词演化第 30 轮：verify ok party_A g15、g16；新增 party_A g17、Linyeshtwo g6、Linyeshfive g6、Linyeshthree g8（都是 tactical）。下属 memory.md 无「监督指导」小节。
- 下发：directives.json 已更新（分工以实际为准、空转换点、Goldshire 一趟办事）；没有冻结类指导。
- 上次处理到的报告时间：00:20（Linyeshtwo 最后一条）；下一轮从 run.log 第 57878 行起。

- 提示词演化第 51 轮：新增 party_A g18（Dust Devil 范围内不开 ≥5 次就换点，enhancement）、g19（focus 被别区任务占住，corrective），都是 tactical；Linyeshfive g6 改写（P148 重选 0/6）。下属 memory.md 无「监督指导」小节需迁移。

## 2026-11-21 01:15 第 52 轮
- 数据：run.log 第 58195–58550 行（00:45–01:14）；kpi 01:10。A 5 人（15/14/14/13/12）0 死 0 团灭，22–24 战，经验/时 600–656（上轮 1263–1445，掉了一半）。更新日志无新条目（manual-5）。
- 复查：P151 有效（focus 287 → 11）；P150 部分有效（计数对了，重选 7 次仍失败）；P144 回避期满有效，改由 CAMP_ZONES 长期负责；P145 有效；P149 等用户。
- 新方案：P152（中，补接循环：Militia 五次、Westfall Stew 两次）、P153（中，focus=11 赶路 13 次没到，Westfall Stew 的 Murloc Eye 排不上）。
- 提示词演化第 32 轮：verify ok party_A g18 / g19；Linyeshfive g6 改写（14 次仍失败）；新增 party_A g20（corrective，补接不成）、g21（enhancement，低等级远距离任务不专程），都是 tactical。下属 memory.md 无「监督指导」小节需迁移。
- 上次处理到的报告时间：01:13（Linyeshone 最后一条）；下一轮从 run.log 第 58550 行起。Riverpaw 回避的 01:15 期限已撤掉。

## 第 65 轮数据（10:20，数据 09:45–10:15，run.log 第 68977–70495 行；kpi 10:10）
- A 5 人队：60 分钟 5 死 0 团灭，经验/时 1554–2396；Dust Devil 在 10:08:40、10:09:11 又杀 2 人（分头打怪把法师、潜行者派到 36–45 码外）；复活走灵魂医者后 0 次再死（P176(b) 有效）。
- 复查：P176(b) 有效，(a)(c) 部分有效；P173 样本不足；P175 / P177 无新问题。新方案 P178（高，Dust Devil 区分头打怪 + 回避中心 + 撤退点）。
- 提示词演化第 45 轮：verify ok party_A g36；新增 party_A g37（分头打怪后死亡 → 报 core）、Linyeshfour g8（Lesser Heal 同秒 cooldown，tactical）；下属 memory.md 无「监督指导」小节。
- 更新日志无新条目；上次处理到的报告时间：10:15（party_A 最后一条）；下一轮从 run.log 第 70495 行起。战略不变：Westfall 就近刷，Dust Devil 出没点 (-10351,1115)/(-10609,1390) 150 码回避，Riverpaw / Defias / Murloc 村继续回避。

## 第 66 轮数据（10:45，数据 10:15–10:45，run.log 第 70495–71481 行；kpi 10:40）
- A 5 人队（15/15/15/14/13）：60 分钟 6 死 0 团灭，经验/时 1106–1956；10:15 后只有 10:24:36 战士被 Dust Devil 单杀（落单 118 码）。
- 复查：P178 (a) 有效但上线后 4 分钟缺口内仍死 1 人（样本不足偏有效），(b) 无标记行样本不足，(c) 无效；新方案 P179（高，被高级怪追打的落单者自己脱战）、P180（低，控制施法超距放弃整场）。
- 提示词演化第 46 轮：新增 party_A g38（corrective，落单者被高级怪打后死亡）、Linyeshone g6（corrective，Hammer of Justice 超距）；下属 memory.md 无「监督指导」小节。
- 更新日志无新条目；上次处理到的报告时间：10:45（party_A）/ 10:43（Linyeshone）；下一轮从 run.log 第 71481 行起。战略不变：Westfall 就近刷，Dust Devil 出没点 (-10351,1115)/(-10343,1161)/(-10609,1390) 150 码回避，Riverpaw / Defias / Murloc 村继续回避；无冻结类指导。

## 第 67 轮数据（11:15，数据 10:45–11:14，run.log 第 71481–72412 行；kpi 11:10）
- A 5 人队（16/15/15/14/13）：60 分钟 3 死 0 团灭，经验/时 1015–1269（上轮 1106–1956）；窗口内两死都是法师（11:02:07 Dust Devil、11:03:16 复活后追队 257 码被 Defias 围死）。
- 复查：P178(a) 有效，P178(b) 无效重开（标记行 0 条，并入 P181）；P179 样本不足偏无效（上线后「[P179] 自己脱战」0 条，法师血量缓降）；P180 样本不足偏有效。新方案 P181（高）、P182（低）、P183（中）；小问题 3 条。
- 提示词演化第 47 轮：新增 party_A g39（corrective，P179 不触发）、Linyeshfive g6（enhancement，self_cast 打断只报一次），均 tactical；下属 memory.md 无「监督指导」小节需迁移；无 verify 样本。
- 更新日志无新条目；上次处理到的报告时间：11:13（Linyeshfour / Linyeshone 最后一条）；下一轮从 run.log 第 72412 行起。战略不变：Westfall 就近刷，Dust Devil 出没点 (-10351,1115)/(-10343,1161)/(-10362,1151)/(-10609,1390) 150 码回避；若 1 小时后经验/时仍 <1300 考虑换更高级区域；无冻结类指导。

## 2026-11-21 11:45 第 68 轮
- 用到的 supervisor 指导：g3、g4（5 人队，roster 未变）。数据：run.log 第 72412–73343 行；kpi 11:40。更新日志无新条目。
- 复查：P181 样本不足偏有效（4 条「不开」，11:27 起 0 死，但「[P178] 记下」行 0 条）；P182 样本不足；P183 无效重开（P185）；P179 无效重开（P184，血量采样点问题）。新方案 P184（高）、P185（中）、P186（中）、P187（低）。
- 提示词演化第 48 轮：新增 party_A g40、Linyeshfour g9（均 tactical）；稳健视角无新的不重复候选；下属 memory.md 无「监督指导」小节；无 verify 样本。
- 下发：directives.json 已更新（150 码回避、复活虚弱不追队、低经验换高级怪）；无冻结类指导，没有重启，没有调用游戏接口。
- 2026-11-21 12:45：A（16/15/15/14/13，5 人）留 Westfall，60 分钟 0 死 0 团灭，经验 1532–1817/时；11:21 后 83 分钟 0 死。P188（12:17）有效（Mind Blast / Smite interrupted 33/30分钟 → 约 5/27分钟），P159 门槛 600 生效；P184 / P186 / P187 样本不足（没有 Dust Devil 事件）；P150 Judgement invalid target 补充证据；新提 P189（HS 目标死后重发，低）。回避区到 14:15 复核；无冻结类指导；quest 11 仍挂在 focus 但没有赶路，下轮看「全队前往 Riverpaw」。提示词演化第 49 轮：verify ok Linyeshfour g10；新增 Linyeshtwo g6、Linyeshthree g7（均 tactical）。

- 2026-11-21 13:15：A（16/15/15/14/13，5 人）留 Westfall，12:58–13:02 被 26 级稀有 Vultros 在 (-10434,1408) 团灭 4 人（P190 新，P178/P181/P184 重开：撤退只拦协助、不拦拉仇恨，被打到全队撤隔 80 秒）；P191 缺技能 2 小时没学（训练师 >700 码，钱够），P192 二次死亡缺记录。Vultros 点 150 码到 13:30 不去，无冻结类指导。已处理报告到 party_A 13:15、Linyeshfive 13:13。

## 第 72 轮数据（13:45，数据 13:15–13:44，run.log 第 77488–78530 行；kpi 13:40）
- A 5 人队：13:02 后 0 死 0 团灭，经验/时 1336–2229；60 分钟窗口 2 条死亡记录是 12:59–13:02 的 Vultros 旧数据。
- 复查：P190 / P191 / P192 样本不足（无 Vultros / 高级怪事件，P191 要到 ≥15:20 再看，`_miss_since` 重启会清零）；`NameError _note_hp` 13:33 是 tactics 热更新瞬态，不立项。新方案 P193（低）。
- 提示词演化第 72 轮：新增 Linyeshfour g11、Linyeshfive g6（均 tactical）；无 verify 样本；下属 memory.md 无「监督指导」小节。
- 更新日志无新条目；已处理到的报告：Linyeshfour 13:43、Linyeshtwo 13:43、Linyeshfive 13:43；下一轮从 run.log 第 78530 行起。战略不变：Westfall 就近刷 14–15 级怪，Dust Devil 圈 150 码回避，Vultros 点不去；无冻结类指导。

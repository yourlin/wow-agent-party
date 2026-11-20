# 小队A 指挥记忆

## 阵容
北郡小队：圣骑士(坦克/输出) 潜行者(输出/打断/凿击) 牧师(主治疗)

## 当前战术
（初始：沿用 bot/roles/party_A.py）

## 教训
- 首次运行(2026-11-18)：牧师落单(距队长362码)被杀；队伍长期分散(283码)，控制/打断指标为0。需观察 party_A.py 是否需要收拢规则，等更多样本再调参。

## 教训（第二次运行）
- 本轮 0 死亡，说明队长等人规则 + 任务以牧师为准在起作用；spread 654 仅是长途赶路瞬时值，不能直接判定为失败。
- 潜行者缺技能（Sinister Strike/Gouge 需 100 铜，只有 52）是控制/打断为 0 的主因，不是战术手册问题。
- 下轮观察：长途赶路时队员是否同步到达、潜行者学会技能后 interrupts 是否>0；仍无异常则继续不改 party_A.py。

## 教训（第三次运行）
- 连续两轮 0 死亡，spread 654→334 在改善；仍不改 party_A.py。
- 瓶颈是金币：潜行者 52 铜、牧师 108 铜，学技能需 100 铜；潜行者 39 经验/时拖累全队。建议圣骑士交易金币给潜行者（已写入 advice 无法跨角色，故留给监督）。

## 教训（第四次运行）
- 连续三轮 0 死亡，队长等人规则有效；仍不改 party_A.py。
- 定位分配有 1 秒内的抖动（roster_sig 含 life/等级，状态瞬变即重算）。若下轮在战斗中复现并导致目标/控制混乱，再考虑在 party_A.assign_roles 里加稳定性（沿用上一次分配）。
- 战斗次数太少(每人约2战/60分钟)，是经验低的主因，需关注任务选择/路线（core/strategy 问题）。

## 教训（第五次运行）
- 连续四轮 0 死亡；战斗数 2→14–21 场/人，spread 0，经验回升到 630–780/h，队伍协同已稳定，仍不改 party_A.py。
- 控制目标/集火目标在两个同类怪间每数秒切换（Miner/Tunneler），暂无危害；若出现重复控制被打破或死亡再考虑给 assign_fight_plan 加目标粘性。
- interrupts=0 需看对手是否施法再判断；潜行者学会 Gouge 2 级后继续观察。

## 教训（第六次运行）
- 连续五轮 0 死亡，spread 3，协同稳定；近15分钟 0 战斗是因为 Kobold Tunneler 退避未生效造成原地空转（core 问题，已上报）。仍不改 party_A.py。
- 下轮观察：退避修复后战斗数是否恢复到 14–21 场/人。

## 教训（第七次运行）
- 连续六轮 0 死亡，战斗 30 场/人，经验 527/h，协同稳定，不改 party_A.py。
- 定位分配 1 秒抖动第二次复现（18:55），出现在非战斗时刻，无影响；若出现在战斗中再给 assign_roles 加稳定性。

## 教训（第八次运行）
- 连续七轮 0 死亡，协同稳定；经验降到 330/h 是怪等级低（P19），不是手册问题，不改 party_A.py。
- 定位分配抖动第三次复现（19:20、19:39，间隔约 19 分钟，周期性）。仍无死亡无承伤；若下轮再出现且 19:20 前后有战斗，给 assign_roles 加稳定性（沿用上次分配几秒）。

## 教训（第九次运行）
- 0 经验不是战术手册问题：集火目标在 49–54 码外够不到，施法因距离失败，已上报 core。
- 抖动已第四次复现，周期约5分钟、仅1秒、无后果；若出现在战斗中导致目标混乱再给 ensure_roles 加稳定性。

## 教训（第十次运行）
- 首次出现死亡：潜行者23:20–23:28连死3次，原因是长途交任务时队伍拉开(379–1070码)，不是定位/控制参数问题；party_A.py 仍无改动，已上报 core。
- 下轮观察：队长等人规则在长途交任务时是否生效；复活后是否仍单独闯入同一刷怪区。

## 教训（第十一次运行）
- 湖边 Murloc 围攻致圣骑士/牧师连死、团灭 2 次，同点复活再死；party_A.py 只有 HEALER_OOM_PCT，无规则可调，已上报 core。之后队伍协同恢复，不改。
- 下轮观察：跑尸/复活后是否仍单独闯入同一刷怪区；样本充足(战斗≥15场)且问题在分配/控制时再改 party_A.py。

## 教训（第十二次运行）
- 圣骑士00:55湖边水中再死1次（Murloc），同区域第三次出事，属 P31/P34（公共问题，监督已提），party_A.py 无可调规则，不改。
- 战斗每人仅 6–11 场（<15），不调参。下轮观察：湖边任务（Bounty on Murlocs）是否继续出死亡；定位分配仍约每几分钟互换，无战斗影响。

## 教训（第十三次运行）
- KPI 与上轮完全一致、无新团灭，战斗 <15 场，不调参；party_A.py 保持仅 HEALER_OOM_PCT=15。

## 教训（第十四次运行）
- 连续一小时 0 死亡 0 团灭，spread 3，战斗仅 8–10 场（<15），经验低是怪等级低/炉石回城，非手册问题；party_A.py 保持仅 HEALER_OOM_PCT=15，不改。
- 查 run.log 时注意 a1/a2/a4/a5 是 B 队标签，别把 B 队的集火/分工当成 A 队数据。

## 教训（第十五次运行）
- 战斗 ≥15 场、0 死亡、承伤极低，说明队伍当前稳定，没有数据支持调 HEALER_OOM_PCT 或其他参数；party_A.py 保持仅 HEALER_OOM_PCT=15。
- 落后 318 码一次属赶路瞬时值，11–59 秒内归队；interrupts=0 仍未见对手施法，不判问题。

## 第十六次运行 (2026-11-19 03:15)
- 数据：60分钟 0 死/0 团灭；spread_now=50；cc=147、interrupts=0；经验 1526/1197/1070 每小时，战斗 41/33/26 场，承伤极低。
- 决定：按监督指令把 party_A.py 加 MOB_LEVEL_ABOVE=3（备份 versions/party_A.20261119_0315.py）。解除条件：湖边(-9500…-9420,-320…-210)60分钟内死2次或团灭1次→调回2；牧师到9级→调回2。
- 下轮观察：湖边死亡数、战斗/经验是否维持。

## 教训（第十七次运行）
- MOB_LEVEL_ABOVE=3 放行后一小时 0 死、经验升到 834–1286/h，说明放宽有效；继续观察湖边(-9500…-9420,-320…-210)死亡，触发解除条件才调回2；牧师到9级也调回2。

## 教训（第十八次运行）
- MOB_LEVEL_ABOVE=3 已稳定两小时：0 死、承伤 0、近15分钟经验约 1300–1600/h；解除条件仍未触发，保持不变。
- 牧师仍 7 级，到 9 级就把 MOB_LEVEL_ABOVE 调回 2。

## 教训（第十九次运行）
- 战斗 14–15 场、0 死、承伤 0；MOB_LEVEL_ABOVE=3 继续保持。近15分钟 0 战斗是长途赶路（826 码去 Murloc Lurker 点），不是手册问题。
- 下轮观察：赶往 (-9861,-713) 途中是否经过湖边 (-9500…-9420,-320…-210) 并出现死亡；牧师到 9 级调回 2。

## 教训（第二十次运行）
- 0 死、承伤 0、战斗仅 6–7 场（<15）、经验降到 205–233/h，属 P44（目标来回换、少战斗），不是 party_A.py 参数问题；不调参。
- MOB_LEVEL_ABOVE=3 保持；仍以湖边死亡/团灭或牧师到 9 级为调回 2 的条件。

## 第二十一次运行 (2026-11-19 09:40)
- 牧师到 9 级，解除条件触发，MOB_LEVEL_ABOVE 3→2（备份 versions/party_A.20261119_0940.py）。若之后战斗<15场/人且无怪可打再回看。
- 05:45/05:51 Kobold 围攻死2人（非湖边）；放宽期间曾有此类死亡，调回2后观察。

## 教训（第二十二次运行）
- 调回 MOB_LEVEL_ABOVE=2 后一小时 0 死，战斗仅 1–3 场（<15，大部分时间在学技能/赶路），样本不足不调参。
- 下轮观察：回到湖边（-9500…-9420,-320…-210）后是否出现死亡；Hammer of Justice 对远目标 out of range（20–76 码）是否持续，若持续且影响控制再考虑在 party_A 里限制控制目标距离或上报 core。

## 教训（第二十三次运行）
- 战斗 15–19 场、0 死、承伤 0，协同稳定，无参数问题；cast_fails 等 run.log 统计字段按 P47 含昨日数据，不作调参依据。
- party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15；下轮观察 Murloc Lurker 点（Westfall）有无死亡。

## 教训（第二十四次运行）
- 战斗 19/14/15 场、0 死、承伤 0，协同稳定；Gouge 对远目标 out of range 已有“本场不再尝试”保护，不改。party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：潜行者长距离掉队（1665 码）是否再现；interrupts=0 仍未见施法怪。

## 教训（第二十五次运行）
- 圣骑士 11:38 溺水（-9242,-1161）属寻路问题，已上报 core；复活后定位自动恢复为坦克，手册规则工作正常。party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。

## 教训（第二十六次运行）
- 战斗已 31–34 场/人、0 怪致死、定位分配稳定；role_changes_60m 偏高是重算计数，非抖动。参数保持不变。
- 下轮观察：集火目标常在 40–60 码外导致控制 out of range（目标选择问题，属 core），interrupts 仍 0。

## 2026-11-19 12:45 第二十七次运行
- 数据：60分钟 0 死/0 团灭；spread_now=138（赶路）；战斗 18/19/18 场（≥15），经验 1671/1521/2085 每小时，承伤 0；等级 10/10/9；interrupts=0。
- 监督(12:20)：MOB_LEVEL_ABOVE=2 保持；Westfall 战略已执行，无手册改动要求。cast_fails 仍含 P47 旧数。
- 决定：不改 party_A.py（无备份、无 advice、无新上报）。

## 教训（第二十八次运行）
- 战斗仅 5–6 场（<15）、0 死，赶路/转点期间 spread=716 属正常；不调参，party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。

## 教训（第二十九次运行）
- 潜行者 13:28 在圣骑士 324 码外被 Cutpurse 围攻死亡，属掉队，战斗仅 7 场不调参；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：牧师到 10 级后按监督战略去 Westfall；掉队死亡是否再现。

## 教训（第三十次运行）
- 战斗仅 3–8 场（<15）、近一小时无新死亡，spread 3；不调参，party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：牧师 10 级后去 Westfall、绑炉石后，队员是否同步到达；掉队死亡是否再现。

## 教训（第三十一次运行）
- 战斗仅 2–3 场（<15）、0 死，仍在暴风城赶路/转点，潜行者/牧师反复掉队 284–1112 码（公共问题 P57/P58）；不调参，party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：牧师 10 级后去 Westfall、绑炉石是否全队同步到达；掉队死亡是否再现。

## 教训（第三十二次运行）
- 战斗仅 0–1 场（<15）、0 死，潜行者在暴风城卡点走不动致 spread 238（公共寻路问题，已有 P57/P58/P60 覆盖）；不调参，party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：P60 修复后是否开 Dungar Longdrink 飞点并去 Westfall；潜行者是否脱困。

## 教训（第三十三次运行）
- 战斗 0 场（<15）、0 死，全队转点到 Thor，潜行者长期卡在离队长 238 码处；不调参，party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：到 Thor 后是否恢复刷怪并同步行动；潜行者 238 码卡点是否仍在。

## 教训（第三十四次运行）
- 战斗 5–7 场（<15）、0 死，全队回 Elwynn 刷 Riverpaw，控制分工正常；不调参，party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：战斗场次是否恢复 ≥15；牧师离队长 250+ 码是否再现。

## 教训（第三十五次运行）
- 战斗 24–29 场/人、0 死、承伤 0，协同稳定；无参数问题，party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 潜行者 code 26（主手武器类型）成批失败已由其自己上报 core；集火目标 50 码外够不到属 core。下轮观察这两项是否修复。

## 教训（第三十六次运行）
- 战斗 43–52 场/人、0 死、承伤 0、spread 2，协同稳定；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：interrupts 仍 0（无施法怪样本）；Gouge facing 失败是否增多；牧师/圣骑士 Westfall 战略是否执行。

## 教训（第三十七次运行）
- 战斗 55–64 场/人、0 死、承伤 0、spread 3，协同稳定；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。interrupts 仍 0（无施法怪样本）。

## 教训（第三十八次运行）
- 战斗 58–64 场/人、0 死、承伤 0、spread 4，协同稳定；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。interrupts 仍 0（无施法怪样本）。

## 教训（第三十九次运行）
- 战斗 29–37 场/人、0 死、承伤 0、spread 0，全队转到 Westfall 做任务；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。interrupts 仍 0（无施法怪样本）。
- 下轮观察：Westfall 刷怪后战斗场次是否恢复；赶路期间牧师/潜行者掉队是否再现。

## 教训（第四十次运行）
- 战斗 10–14 场（<15）、0 死、承伤 0、spread 67，Westfall 刷怪协同正常；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。interrupts 仍 0。
- 下轮观察：Westfall 战斗场次是否 ≥15；牧师追队长是否仍在 140 码内。

## 教训（第四十一次运行）
- 战斗 6–9 场（<15）、0 死、承伤 0、spread 82，队里多了法师 Linyeshfive（Polymorph 分工正常）；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：战斗场次是否 ≥15；法师「看不到队长集火目标」是否增多；定位分配是否纳入法师。

## 教训（第四十二次运行）
- 7 小时首次死亡：圣骑士赶路被动遇 Riverpaw Bandit+Brute 围攻 7 秒内死亡；单样本不调参，party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：Westfall 围攻（Riverpaw 多怪）是否再致死；若再现，考虑让坦克赶路前保持单手+盾、或调整 kill_priority/CC 分工。

## 教训（第四十三次运行）
- 战斗 8–9 场（<15）、60 分钟 2 死（圣骑 21:11、牧师 21:16，同点 [-10799,1324] 被 Riverpaw Bandit+Brute 击杀）、0 团灭；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：Riverpaw 围攻是否再致死；若再现，考虑复活后避开该点/赶路前集结、调整 kill_priority。

## 教训（第四十四次运行）
- 同一 Riverpaw 营地 [-10800,1325] 三小时内三次致死（含 21:57 全队团灭），根因是赶路路线穿营地，不是定位/控制参数；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15，已上报 core。
- 下轮观察：该点是否再致死；若仍无路线避让，考虑把 MOB_LEVEL_ABOVE 降到 1 或缩小全队刷怪范围。

## 教训（第四十五次运行）
- 战斗 16–17 场、营地事件后无新死亡，协同正常；监督确认 Riverpaw 营地致死属 P75（路线），不调参。party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：P75 修复后 (-10800,1330) 是否再致死；Westfall Stew 等任务 3 小时 0 交付属 P65，已在监督处。

## 教训（第四十六次运行）
- 战斗 ≥15 场、0 死、承伤≈0，协同正常；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：P78 修复前被带往南岸鱼人区是否致死；赶路时牧师/潜行者掉队是否仍在 340 码内。

## 教训（第四十七次运行）
- 23:15–23:17 在 Young Goretusk 刷新点 [-10356,1128] 团灭（Goretusk lv13+Dust Devil+Fleshripper 同时围攻，4 死 3 灭/小时）；战斗 40–46 场，协同其余正常；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：该点是否再致死；若再现，考虑在 fight_plan 里按「同时敌对 ≥3」限制拉怪，或让队长等牧师到 30 码内再开怪；MOB_LEVEL_ABOVE 降到 1 对 lv13 无效。

## 教训（第四十八次运行）
- 6 死 3 灭全与 19 级 Dust Devil/落单有关，属公共选点(P80)；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。

## 教训（第四十九次运行）
- P80 上线后 00:36/00:40 同一 Goretusk 区域仍团灭/双死，已上报 core 请检查避让半径；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：P80 修正后该区域是否再致死；若仍无修复，考虑在 fight_plan 里按同时敌对 ≥3 限制拉怪。

## 教训（第五十次运行）
- 60 分钟 8 死 4 灭全集中在 00:36–00:46（Goretusk/Dust Devil 区 + 复活虚弱），之后 27 分钟 0 死；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：P80/P84 修复后是否再致死；若无死亡则不动。

## 教训（第五十一次运行）
- P80/P84/P85 上线后约 45 分钟 0 死，kpi 窗口里的 2 死 1 灭是 00:40–00:46 修复前的；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：窗口滚过 00:46 后 deaths_60m 应为 0；若仍 0 死则不动。

## 教训（第五十二次运行）
- 60 分钟 0 死 0 灭，战斗 21–24 场；全队 02:04–02:06 已学完缺的技能（P89 生效），trained 与等级一致；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：学完技能后输出/治疗是否提升；若 0 死则不动。

## 教训（第五十三次运行）
- 60 分钟 0 死 0 灭，战斗约 12 场（<15）；协同正常；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：若 0 死则不动；战斗场数 ≥15 且出现死亡再考虑调参。

## 教训（第五十四次运行）
- 60 分钟战斗 0 场（样本不足）、0 死 0 灭，home_name 与 trained 核对正常；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：战斗场次是否 ≥15；06:22/06:30 潜行者单独死亡后是否再有落单。

## 教训（第五十五次运行）
- 主机重启后 60 分钟窗口战斗仅 5 场、0 死，样本不足；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：战斗 ≥15 场后牧师「看不到队长集火目标」/掉队是否持续；若 0 死则不动。

## 教训（第五十六次运行）
- 09:22 起全队因地铁路线卡在 Deeprun Tram/暴风城（map 369 nav 不支持），散开 8864 码、0 战斗；已上报 core；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察���队伍是否回到 Westfall 并重新集合；战斗 ≥15 场前不调参。

## 教训（第五十七次运行）
- 60 分钟 0 战斗 0 死，spread 已从 8864 降到 1689，地铁问题已上报 core；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：队伍是否重新集合并开战；战斗 ≥15 场前不调参。

## 教训（第五十八次运行）
- 60 分钟 0 战斗 0 死，spread 降到 102，队伍已重新集合并回 Westfall 方向；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：战斗 ≥15 场前不调参；确认到 Goretusk 点后是否正常开战。

## 教训（第五十九次运行）
- 60 分钟 0 死 0 灭，战斗样本不足，队伍已回 Westfall 正常交任务/开战；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：战斗 ≥15 场前不调参。

## 教训（第六十次运行）
- 60 分钟 0 死 0 灭，战斗 7 场样本不足，spread 86；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：战斗 ≥15 场前不调参。

## 教训（第六十一次运行）
- 60 分钟 1 死 0 灭（11:51 圣骑被 18–19 级 Dust Devil 围攻），战斗 ≥15 场但原因是公共选点，已上报 core；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：Westfall 再有 Dust Devil 死亡时看 core 是否已处理；无则不动参数。

## 教训（第六十二次运行）
- 60 分钟 1 死 0 灭（11:51 Dust Devil，P100 已立项），之后无新死亡；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：P100/P101 是否被 core 处理；无新死亡则不动。

## 教训（第六十三次运行）
- 60 分钟 0 死 0 灭，战斗 44+ 场，spread 3，全队在暴风城长途赶路；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：回 Westfall 后 Dust Devil 区域是否再有死亡；P100/P101 是否被 core 处理。无新死亡则不动。

## 教训（第六十四次运行）
- 60 分钟 0 死 0 灭，战斗样本充足但无问题；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：Westfall Stew 的 Murloc Eye（P65）是否去海岸点；无新死亡则不动。

## 教训（第六十五次运行）
- 60 分钟 0 死 0 灭，战斗 44–47 场无配合问题；P106（锁定/退避冲突）已立项，不重复上报；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：P106 是否被 core 处理；无新死亡则不动。

## 教训（第六十六次运行）
- 60 分钟 0 死 0 灭，战斗 43–51 场无配合问题；P106 仍在，不重复上报；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：P106 是否被 core 处理；无新死亡则不动。

## 教训（第六十七次运行）
- 60 分钟 1 死 0 灭（14:44 农场 Harvest Watcher 围攻，仅高 1–2 级，属 P111 范畴），交任务 0；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：P111 是否被 core 处理、队伍是否到北岸 Murloc Raider 点；无新死亡则不动。

## 教训（第六十八次运行）
- 15:42 全队在北岸水里溺水团灭（无攻击者，pos z≈-19.5），是寻路入水问题，已报 core/high；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。复活后有 Resurrection Sickness，短期内不据此调参。
- 下轮观察：北岸路线是否再溺水、core 是否处理；无新战斗死亡则不动。

## 教训（第六十九次运行）
- 60 分钟 4 死 2 灭：15:42 溺水团灭（已报），15:46 复活病期间潜行者在北岸被 Murloc 围攻；Murloc Raider 行程多趟未到（P111）；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：队伍是否到北岸点、是否再溺水；无新战斗死亡则不动。

## 教训（第七十次运行）
- 60 分钟 6 死 2 灭，但均在 Resurrection Sickness/溺水（P114）窗口内，战斗样本不足；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：虚弱期结束后（约 16:45 起）是否仍有 Harvest Watcher/Riverpaw 围攻死亡；无新战斗死亡则不动。

## 教训（第七十一次运行）
- 16:51–16:52 团灭于农场，攻击者含 20 级精英 Foe Reaper 4000，队伍 13–14 级，属公共选点/协助过滤（已报 core/high）；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：core 是否过滤高 5 级以上/精英目标；无新死亡则不动。

## 教训（第七十二次运行）
- 60 分钟 5 死 3 灭，均为北岸 Murloc 点(P111)与追队穿农场；战斗 <50 场不调参；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。已报 core/medium。
- 下轮观察：队伍是否再去北岸 Murloc Raider 点、追队路线是否仍穿农场；无新战斗死亡则不动。

## 教训（第七十三次运行）
- 17:42 之后本队无新死亡，kpi 窗口的 3 死是上轮已记的 17:30/17:32/17:42；战斗 <50 场不调参；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：队伍是否再去北岸 Murloc 点或穿农场追队；无新战斗死亡则不动。

## 教训（第七十四次运行）
- 18:19–18:26 连续 3 死（Defias 围牧师、Riverpaw 围圣骑和潜行者），均同级怪，战斗 <50 场不调参；潜行者在 ghost 队长尸体旁敌群处原地等待被杀，已报 core/medium；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：Riverpaw 点 (-9730,1451) 附近是否再有死亡；无新战斗死亡则不动。

## 教训（第七十五次运行）
- 18:26 后本队无新死亡，窗口内 3 死均已记并报（P130/P131）；战斗 <50 场不调参；party_A.py 保持 MOB_LEVEL_ABOVE=2、HEALER_OOM_PCT=15。
- 下轮观察：P130/P131 是否被 core 处理；无新战斗死亡则不动。

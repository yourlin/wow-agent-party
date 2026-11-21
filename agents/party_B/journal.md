# 小队B 运行日志

## 2026-11-18 首次运行
- 数据：Linyeshtwo(战士7级)1小时19杀/1死(被野猪+黑熊围攻)；Linyeshfive(法师6级)4战/3死(含1次被熊围攻)，走路被打断74次。
- 配合：两人经常分离(死亡时队友距离 130~271码，一度 885/934 码)，法师单独死亡；定位分配 战士=坦克/法师=远程，合理。
- 决定：样本少且主因是掉队/赶路，不是 party_B.py 的参数；本次不改代码。已备份基线。
- 动作：advice.json 给两人建议；report.json 向监督报告队伍分散问题。

## 2026-11-18 14:55 第二次运行
- 数据：近60分钟 0死/0团灭，spread 3码，两人各7杀；经验 318/277 每小时偏低(样本小)。13:30 之后无死亡。
- 配合：日志里法师仍在40-62码外"远程拉怪"，战士需跑过去接怪；法师 Fireball 常被打断(两份报告都提到)；监督指令也要求战士开怪。
- 决定：party_B.py 覆写 puller() 返回 None，让战士开怪。备份 versions/party_B.py.pre_puller_*。
- 观察指标：下一轮看死亡数、Fireball 被打断次数、经验/时是否变化；变差则回滚。

## 2026-11-18 17:45 第三次运行
- 数据：近60分钟 0死/0团灭，spread 3码；战士8级 2440经验/时 29杀，法师7级 951经验/时 28杀；法师承伤仅16，Frostbolt打断 interrupts_60m=0(kpi)。cc_casts 6次。
- 配合：集火/Polymorph分工(法师羊熊/狼)、协助正常；偶发离队长 70-236码(a3/a4 是 A 队角色，非本队)。
- 经验差(战士2440 vs 法师951)主因是任务不同步(P13)，不是 party_B.py 参数。
- 决定：puller()=None 的调整后0死亡，保留；样本少，本次不改代码。无需备份(未改)。

## 2026-11-18 18:15 第四次运行
- 数据：近60分钟 1死/0团灭；战士8级 18杀 652经验/时，被 Young Black Bear 击杀(17:46，位置 -5533,-382，route_step 4)；法师7级 17杀 1361经验/时 0死。spread 当前3码，法师有 8 次 lag_events，近15分钟两人经验都只有约 160-180/时。
- 配合：17:46 战士死亡时法师离队长 715 码(a5)，之后重新分配定位；18:06-18:08 法师多次离队长 78-110 码追赶，近期集火/Polymorph 分工正常。interrupts_60m=0。
- 死亡是单次、两人分离造成；样本少，puller=None 保留，本次不改 party_B.py(未备份)。
- 动作：memory.md 追加观察；不新增 report。

## 2026-11-18 18:40 第五次运行
- 数据：近60分钟 1死(战士 17:46，已知，route_step 46 熊区赶路)/0团灭；此后无死亡。战士8级 26杀 885经验/时，法师7级 24杀 1565经验/时；spread 19码，法师 lag_events 9，cc_casts 4，interrupts_60m=0。
- 配合：定位分配(战士坦克/法师远程)、Polymorph 分工、协助日志均正常；法师承伤仅61，战士承伤786。
- 决定：新死亡为0，样本小，puller()=None 保留，不改 party_B.py(未备份)。无新 advice/report。

## 2026-11-18 19:10 第六次运行
- 数据：近60分钟 0死/0团灭，spread 3码；战士8级 28杀 895经验/时，法师7级 27杀 791经验/时；法师 lag_events 1，cc_casts 3，interrupts_60m=0；承伤 763/61。
- 配合：18:55 定位分配 战士=坦克/法师=远程，正常；无新死亡、无新 party 级报告。
- 决定：样本稳定，puller()=None 保留，不改 party_B.py(未备份)。无新 advice/report。

## 2026-11-18 19:45 第七次运行
- 数据：近60分钟 0死/0团灭，spread 3码；战士8级 11杀 440经验/时，法师7级 10杀 391经验/时；法师 lag_events 1，cc_casts 1，interrupts_60m=0；承伤 31/0。
- 配合：19:39 定位分配 战士=坦克/法师=远程，正常；Polymorph 分工(Snow Leopard)正常；经验偏低来自空转(监督 P21)，非战术参数问题。
- 决定：puller()=None 保留，不改 party_B.py(未备份)。无新 advice/report。

## 2026-11-18 20:10 第八次运行
- 数据：近60分钟 0死/0团灭，spread 3码；战士8级 12杀 497经验/时，法师7级 10杀 388经验/时；法师 lag_events 4，cc_casts 3，interrupts_60m=0；承伤 129/17。近15分钟战士1杀、法师0战，空转"全队探索"。
- 配合：20:07 定位分配 战士=坦克/法师=远程，正常；19:30/19:50 Polymorph 分工正常；偶发法师离队长 64-94 码后自行追上。无新死亡。
- 决定：低经验来自公共空转(监督 P21)与怪等级偏低(P19)，非 party_B.py 参数；puller()=None 保留，不改 party_B.py(未备份)。无新 advice/report。

## 2026-11-18 20:45 第九次运行
- 数据：近60分钟 0死/0团灭，spread 24码；战士8级 14杀 489经验/时，法师7级 13杀 381经验/时；法师 lag_events 3，cc_casts 4，interrupts_60m=0；承伤 136/17；regroups 0。
- 配合：20:26 定位分配 战士=坦克/法师=远程，正常；20:34、20:43 Polymorph 分工正常；偶发法师离队长 64-73 码后自行追上。新死亡无（最近一次仍是 17:46）。
- 决定：低经验来自刷怪点落空/空转（监督 P24/P21），非 party_B.py 参数；puller()=None 保留，不改 party_B.py(未备份)。无新 advice/report。

## 2026-11-18 23:45 第十次运行
- 数据：近60分钟 0死/0团灭，spread 5码；战士/法师均8级，各1杀21经验/时(几乎空转，全队长途赶往 Frostmane Headhunter 刷新点872码)；cc_casts 1，interrupts_60m=0；regroups 0。
- 配合：23:22、23:26 定位分配 战士=坦克/法师=远程，正常；本队无新死亡(deaths.jsonl 近期死亡均为A队 Linyeshthree)。
- 决定：样本无死亡、低经验来自公共空转/赶路，非 party_B.py 参数；puller()=None 保留，不改 party_B.py(未备份)。无新 advice/report。

## 2026-11-19 00:45 第十一次运行
- 数据：近60分钟 2死/1团灭，spread 0码；战士/法师8级 11/9杀 427/316经验/时；cc_casts 3，interrupts_60m=0；承伤 369/121。
- 配合：00:18 两只狼(Winter Wolf、Snow Tracker Wolf)围攻，法师 Polymorph 延迟19秒，法师先死，战士被围攻随后死亡；复活后 00:20 Polymorph 分工正常。无治疗、绷带为0。
- 决定：战斗场数<15 且仅1次团灭，不改 party_B.py(未备份)；写 advice 给战士/法师；无新 report。

## 2026-11-19 01:10 第十二次运行
- 数据：近60分钟 2死/1团灭(均为00:18-00:19，已知)，之后无新死亡；两人在铁炉堡(买包/整备)，战斗 5/6 场，经验 243/174 每小时；spread 43，法师 lag_events 46(城内)，cc_casts 36，interrupts_60m=0。
- 监督指令：B 队团灭两次(21:04、00:18)均在 route_step 46 赶路，已归 P31/P36/P37，不要为此调参。
- 决定：战斗场数<15，不改 party_B.py(未备份)；advice.json 沿用上次内容；无新 report。

## 2026-11-19 01:45 第十三次运行
- 数据：近60分钟 0死/0团灭，spread 0码；战士/法师8级，仅2场战斗(经验75/74每小时)，全队在铁炉堡整备后出城；法师 lag_events 45(追队长 106 码)，cc_casts 31，interrupts_60m=0；承伤 0。
- 配合：01:43 Frostmane Seer 的 Polymorph 分工与打断分配正常、1 秒内施放；无新死亡(最近仍是 00:18-00:19 route_step 46 团灭，归 P31/P36/P37)。
- 决定：战斗场数<15，样本不足，不改 party_B.py(未备份)；puller()=None 保留；advice.json 沿用；无新 report。

## 2026-11-19 02:15 第十四次运行
- 数据：近60分钟 0死/0团灭，spread 24码；战士/法师8级，17/14杀 596/553经验/时；cc_casts 44，interrupts_60m=0；承伤 220/0；法师 lag_events 45(追队长 78 码)。
- 配合：Polymorph/打断分工在 Frostmane Seer 战斗中正常（02:09-02:13 多次下发）；无新死亡，最近仍是 00:18-00:19 route_step 46 团灭(P31/P36/P37)。
- 决定：战斗场数仅 14-17、无死亡且问题不在 party_B.py 参数，不调参(未备份)；puller()=None 保留；advice.json 沿用；无新 report。

## 2026-11-19 02:45 第十五次运行
- 数据：近60分钟 0死/0团灭，spread 39码；战士9级/法师8级，21/18杀 1682/1568经验/时（明显回升）；cc_casts 52，interrupts_60m=0；承伤 220/0；法师 lag_events 44（01:47-01:59 多次"看不到队长集火目标"，追队长 65-112 码）。
- 配合：02:00-02:21 多次 Polymorph 分工（Winter Wolf/Snow Tracker Wolf/Young Black Bear）正常；打断分工下发但 interrupts 仍 0（施法怪 Frostmane Seer）。无新死亡，最近仍为 00:18-00:19 团灭。
- 决定：战斗场数已≥15，但经验回升、无死亡，问题不在 party_B.py 参数；不调参(未备份)；puller()=None 保留；advice/report 沿用，无新增。

## 2026-11-19 03:10 第十六次运行
- 数据：近60分钟 0死/0团灭，spread 0码；战士9级/法师8级，战斗仅 6/6 场，经验 3066/2444（交任务所得）；cc_casts 39，interrupts_60m=0；承伤 0；法师 lag_events 38（追队长）。
- 配合：本队近期日志无定位/分工异常；最近死亡仍为 00:18-00:19 团灭(P31/P36/P37)。
- 决定：战斗场数<15，样本不足，不改 party_B.py(未备份)；puller()=None 保留；advice/report 沿用，无新增。

## 2026-11-19 03:40 第十七次运行
- 数据：近60分钟 0死/0团灭，战斗 0 场/0杀(赶路，Loch Modan)；战士9级/法师8级，经验 1950/1400(交任务)；法师 lag_events 38，战士赶路时停下等法师 21 次；interrupts_60m=0。
- 配合：日志无本队定位/分工异常；最近死亡仍为 00:18-00:19 route_step 46 团灭(P31/P36/P37)。
- 决定：战斗场数 0，样本不足，不改 party_B.py(未备份)；puller()=None 保留；advice/report 沿用，无新增。

## 2026-11-19 04:10 第十八次运行
- 数据：近60分钟 0死/0团灭，战斗 0 场/0杀(赶路/交任务，Searing Gorge)；战士9级/法师8级，经验 390/450；法师 lag_events 38，战士 walk_interrupted 21；interrupts_60m=0；spread 0。
- 配合：日志 B 队无定位/分工异常；最近死亡仍为 00:18-00:19 route_step 46 团灭(P31/P36/P37)。
- 决定：战斗场数 0，样本不足，不改 party_B.py(未备份)；puller()=None 保留；advice/report 沿用，无新增。

## 2026-11-19 04:45 第十九次运行
- 数据：近60分钟 0死/0团灭，战斗 0 场/0杀(赶路，战士 Searing Gorge、法师 Dun Morogh)；战士9级/法师8级，经验 490/540；法师 lag_events 38，战士 walk_interrupted 21；interrupts_60m=0。
- 配合：日志仅有 04:40-04:42 "离队长 93/118 码"追赶；无定位/分工异常；最近死亡仍为 00:18-00:19 route_step 46 团灭(P31/P36/P37)。
- 决定：战斗场数 0，样本不足，不改 party_B.py(未备份)；puller()=None 保留；advice/report 沿用，无新增。

## 2026-11-19 05:10 第二十次运行
- 数据：近60分钟 0死/0团灭，战斗 0 场/0杀；战士9级(Searing Gorge)、法师8级(Deeprun Tram)，spread 7324 码（两人分处不同区）；经验 100/90；法师 lag_events 38，战士 walk_interrupted 21、unreachable 3（没走到 Furen Longbeard，差 1793 码）；interrupts_60m=0，cc_casts 31。
- 配合：日志仅有"离队长 84-176 码追赶"；focus 为"先帮队友补落后任务 [A Favor for Evershine]"；无定位/分工异常；最近死亡仍是 00:18-00:19 团灭(P31/P36/P37)及 Elwynn 旧记录。
- 决定：战斗 0 场，样本不足，不改 party_B.py(未备份)；puller()=None 保留；advice/report 沿用，无新增。

## 2026-11-19 10:15 第二十一次运行
- 数据：近60分钟 0死/0团灭，战斗 5/3 场、0 杀以外无异常；两人9级，经验 160/160；spread 683 码（法师落后，lag_events 41，战士 walk_interrupted 23、"Linyeshfive 15 分钟还没走到，不再等"）；法师 Frostbolt interrupted 45 次（已是旧的核心问题）；interrupts_60m=0。
- 配合：日志中 09:20 Polymorph 分工因 out of range 失败一次，其余无定位/分工异常；最近死亡仍是 00:18 团灭(P31/P36/P37)。
- 决定：战斗场数 <15，样本不足，不改 party_B.py(未备份)；puller()=None 保留；advice/report 沿用，无新增。

## 2026-11-19 10:45 第二十二次运行
- 数据：近60分钟 0死/0团灭，战斗 0 场/0杀(赶路，全队前往 Loch Modan)；两人9级；战士 walk_interrupted 21，法师 lag_events 42、离队长 632→242 码自动追赶；spread 158；interrupts_60m=0，cc_casts 31。
- 配合：日志 B 队无定位/分工异常；监督指令：Frostbolt interrupted 与 interrupts 为 kpi 统计错误(P47)，距离问题为 P51，不用改参数；最近死亡仍是 00:18 团灭(P31/P36/P37)。
- 决定：战斗 0 场，样本不足，不改 party_B.py；puller()=None 保留；advice/report 无新增。

## 2026-11-19 11:45 第二十三次运行
- 数据：近60分钟 0死/0团灭，战斗 0 场/0杀(赶路去 Loch Modan 补任务)；两人9级；spread 463 码，法师 lag_events 42 自动追赶(P51)，战士 walk_interrupted 21；interrupts_60m=0(统计错误 P47)，cc_casts 31。
- 配合：B 队日志无定位/分工异常；最近死亡仍是 00:18 团灭(P31/P36/P37)；监督指令无新增。
- 决定：战斗 0 场，样本不足，不改 party_B.py(未备份)；puller()=None 保留；advice/report 无新增。

## 2026-11-19 12:10 第二十四次运行
- 数据：近60分钟 0死/0团灭，战斗 5/0 场（战士5杀，法师0），两人9级；spread 1518 码，法师离队长 627-1039 码反复追赶（lag_events 45，kpi 的 interrupted 为 P47 统计错误）；interrupts_60m=0。
- 配合：队长集火正常（Crag Boar/Ice Claw Bear/Snow Leopard），法师多次"看不到队长的集火目标，先回队长身边"；最近死亡仍是 00:18 团灭(P31/P36/P37)；监督指令无新增。
- 决定：战斗场数 <15 且问题属公共 P51（法师掉队），不改 party_B.py；puller()=None 保留；advice/report 无新增。

## 2026-11-19 12:45 第二十五次运行
- 数据：近60分钟 0死/0团灭，战士 7 场/7 杀，法师 0 场（掉队，lag 44，spread 481）；两人9级，经验 681/90；interrupts_60m=0、Frostbolt interrupted 为 P47 统计错误。
- 配合：日志 B 队仅 12:28 战士集火 Stonesplinter Trogg(lv11)，无定位/分工异常；监督指令：P52/P51 为公共问题，留在 Dun Morogh 刷 9-10 级怪，MOB_LEVEL_ABOVE=1 保持。
- 决定：战斗场数 <15，问题属公共，不改 party_B.py(未备份，py_compile 通过)；puller()=None 保留；advice/report 无新增。

## 2026-11-19 第二十六次运行
- 数据：近60分钟 0死，战士10场，法师样本少(<15)；监督14:45指令：P62/P63 为公共问题，Loch Modan 刷怪点因法师9级上限10落空4次。
- 决定：按监督建议 MOB_LEVEL_ABOVE 1→2（已备份 versions/party_B.py.20261119_0713，py_compile 通过）；puller()=None 保留。
- 回滚条件：60分钟内死2人次或团灭1次回1；法师10级后回1。

## 2026-11-19 15:45 第二十七次运行
- 数据：近60分钟 0死/0团灭，战士10级/法师9级，战斗 9/9 场(<15)；经验 1109/432；Polymorph 分工 14:51-14:54 正常；spread 475 码，法师仍多次追队长(15:25 离 1226 码、15:42 战士907/法师1060 码，P51/P62)。interrupts_60m=0、Frostbolt interrupted 为 P47 旧数。
- 决定：MOB_LEVEL_ABOVE=2 保持（0死，法师仍9级，未触发回滚条件）；样本不足不再调参；party_B.py 未改。

## 2026-11-19 19:10 第二十八次运行
- 数据：近60分钟 0死/0团灭，战斗 19/19 场；两人10级，经验 705/674；spread 34 码；法师 lag_events 20。Polymorph/打断分工 18:32-18:35 正常；interrupts_60m=0 为 P47 旧数。
- 决定：法师已10级，触发回滚条件，MOB_LEVEL_ABOVE 2→1（备份 versions/party_B.py.20261119_1910，py_compile 通过）；puller()=None 保留。

## 2026-11-19 19:45 第二十九次运行
- 数据：近60分钟 0死/0团灭，战斗 2/2 场(<15)，经验 34/174；两人10级，spread 0；法师 lag_events 19。Polymorph 分工 19:36 正常；队长"过去帮忙：Frostmane Troll"循环与法师"看不到队长的集火目标"重复出现（监督 P66，已立项）。interrupts_60m=0、Frostbolt interrupted 为 P47 旧数。
- 配合：全队正在去 Magis Sparkmantle 学法师10级技能（P67 后改走 Kharanos）；最近死亡仍是 00:18 团灭(P31/P36/P37)；监督指令无新增��
- 决定：战斗场数 <15，问题属公共 P66，不改 party_B.py；puller()=None、MOB_LEVEL_ABOVE=1 保持；advice/report 无新增。

## 2026-11-19 20:45 第三十次运行
- 数据：近60分钟 0死/0团灭，战斗 27/25 场，经验 1608/1541；两人10级，spread 57 码；法师 lag_events 29。Polymorph 分工与协助正常；Rockjaw Skullthumper 反复集火/换目标/过去帮忙，疑似 P66 余波，其他无定位/分工异常；最近死亡仍是 00:18 团灭。
- 决定：战斗已≥15场但 0 死且问题属公共，不改 party_B.py；puller()=None、MOB_LEVEL_ABOVE=1 保持；advice/report 无新增。

## 2026-11-19 23:45 第三十一次运行
- 应用的指导 id：无（guidelines.md 为「暂无」，无 [gN] 可套用）。
- 数据：近60分钟 0死/0团灭，战斗 20/21 场（战士20杀），两人 11/10 级，经验 1139/1054，spread 小；法师 lag_events 1、Arcane Missiles interrupted 2。最近死亡仍是 00:18 团灭。
- 配合：日志里 B 队（a2/a5）集火、Polymorph/控制分工无异常；监督指令 P79（focus 选了 Frostmane Hold 探索点，已选任务未选）属公共代码问题，不是自己的参数；MOB_LEVEL_ABOVE=1、留 Loch Modan 保持。
- 决定：战斗≥15场但 0 死且问题在公共代码，不改 party_B.py（py_compile 通过）；puller()=None 保留；advice/report 无新增。

## 2026-11-20 00:45 第三十二次运行
- 应用的指导 id：[g3]（puller=None、MOB_LEVEL_ABOVE=1 保持）、[g4]（核对：00:29 起已恢复战斗，最近一场战斗离现在不到 20 分钟，不触发 P82 上报）。
- 数据：近60分钟 0死/0团灭，战斗 5/5 场(<15)，经验 839/820，spread 6 码；00:04–00:22 全队在 (-53xx,-29xx) 原地探索（P82 余波），00:29 后恢复集火，已在 Rockjaw Bonesnapper 刷新点作战。
- 配合：Polymorph 分工在 00:40/00:42 有两次 "ERR out of range" 本场放弃，属零星、样本不足；定位/集火无其他异常；监督 B 指令：P82 修好前留 Loch Modan，注意本队现在在 Dun Morogh 北边刷怪，属公共寻路问题。
- 决定：战斗<15场，不改 party_B.py；advice/report 无新增。

## 2026-11-20 01:15 第三十三次运行
- 应用的指导 id：[g3]（puller=None、MOB_LEVEL_ABOVE=1 保持；60分钟 0 死，无需查 attackers 调参）。
- 数据：近60分钟 0死/0团灭，战斗 战士13/法师15 场(≈15)，经验 1990/1926，两人 11/10 级；法师 lag_events 5，反复"离队长 133–671 码追上队长"（公共 P51）。deaths.jsonl 最近死亡全是 A 队。
- 配合：Polymorph 分工（Rockjaw Bonesnapper/Backbreaker）和协助正常；定位无异常；监督 B 指令：先做 The Public Servant，MOB_LEVEL_ABOVE=1、puller=None 保持。kpi 显示 Loch Modan "无任务，全队去刷 Forest Lurker"，战士 unreachable 2，样本少。
- 决定：0 死且问题属公共法师追队，不改 party_B.py（py_compile 通过）；advice/report 无新增。

## 2026-11-20 01:45 第三十四次运行
- 应用的指导 id：[g3]（puller=None、MOB_LEVEL_ABOVE=1 保持）、[g4]（核对 combat.jsonl：两人最后一场 01:24:35，距今约 20 分钟 0 战斗，日志全是「刷新点没有怪/全队探索」；classic.db 100 码内：Tunnel Rat Vermin 6/12 只、Forest Lurker 4 只、Mountain Boar 3 只，已报 core）。
- 数据：kpi 60 分钟 0死/0团灭，战斗 12/14 场，经验 1347/1284；spread 3 码。属公共刷新点问题(P86)，不改 party_B.py（py_compile 通过）；advice 无新增。

## 2026-11-20 02:45 第三十五次运行
- 应用的指导 id：[g3]（puller=None、MOB_LEVEL_ABOVE=1 保持；60分钟 0 死）、[g4]（核对 combat.jsonl：两人最后一场 01:24:35，距今超过 75 分钟；但日志不是「刷新点没有怪」，而是 02:00–02:33 反复去训练师/武器大师，17 分钟和 15 分钟都没走到，已报 core）。
- 数据：kpi 60 分钟 0死/0团灭，战斗 0/0，spread 394 码，unreachable 3；法师反复追队长（P51）。
- 决定：问题属公共赶路/训练逻辑，不改 party_B.py（py_compile 通过）；advice 无新增。

## 2026-11-20 09:05 第三十六次运行
- 应用的指导 id：[g3]（puller=None、MOB_LEVEL_ABOVE=1 保持；60分钟 0 死，无需查 attackers）、[g4]（核对 combat.jsonl：两人最近一场 09:01:49/09:01:47，已恢复战斗，不触发上报；前 60 分钟 kpi 战斗仅 1/0 场，主因是此前整队去训练师赶路，已由上一轮报 core）。
- 数据：kpi 60 分钟 0死/0团灭，战斗 1/0 场(<15)，样本不足；09:00 起 Tunnel Rat Kobold/Forager 的 Polymorph 分工和协助正常；法师反复追队长（P51 公共）。
- 决定：不改 party_B.py（py_compile 通过）；advice/report 无新增。

## 2026-11-20 09:40 第三十七次运行
- 应用的指导 id：[g3]（puller=None、MOB_LEVEL_ABOVE=1 保持）、[g4]（combat.jsonl 最后一场 09:02:19，约 38 分钟 0 战斗；Mountain Boar 点实体全是尸体、玩家无，已报 core）、[g6]（07:55–07:59 在 (-4890,-2969) 附近 4 次「连续两段走不动」，已超过 10 分钟窗口，一并写入 core 报告）、[g5]/[g7]（09:26 全队坐地铁去暴风城一侧，但两人仅 11 级，疑似提前转场，已请 core 核对）。
- 数据：Polymorph 分工与协助 09:00–09:02 正常；法师离队长 137–917 码反复追赶（P51 公共）。0 死。
- 决定：不改 party_B.py（py_compile 通过）；advice 无新增；report 新增 1 条 core。

## 2026-11-20 10:15 第三十八次运行
- 应用的指导 id：[g3]（puller=None、MOB_LEVEL_ABOVE=1 保持，0 死）、[g4]（combat.jsonl 最后一场 09:02:19，约 70 分钟 0 战斗；日志不是刷新点没怪，而是 Thelsamar Blood Sausages 目标 900 码反复走不到，已报 core）、[g6]（10:06–10:07 在 (-5350,-2973)/(-5338,-3006) 轨迹点走不到，与 (-5555,-2988) 同一山坡，一并写入 report）、[g5]/[g7]（本轮无转场，未触发）。
- 数据：kpi 60 分钟 0死/0团灭，战斗 0/0，spread 416 码；法师追队长 P51 公共。
- 决定：不改 party_B.py（py_compile 通过）；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 10:42 第三十九次运行
- 应用的指导 id：[g3]（puller=None、MOB_LEVEL_ABOVE=1 保持，0 死）、[g4]（combat.jsonl 最后一场 09:02:19，约 100 分钟 0 战斗；原因是赶路走不到，不是刷新点缺怪）、[g6]（10:14 在 (-5335,-3107) 四次走不动，与 (-5555,-2988) 同一山坡，已追加 core 报告）、[g5]/[g7] 本轮未触发。
- 数据：kpi 60 分钟 0 战斗；10:19 定位分配 Linyeshtwo=坦克/Linyeshfive=远程输出正常；法师追队长 P51 公共。
- 决定：不改 party_B.py（py_compile 通过）；advice 无新增；report 追加 1 条 core high。

## 2026-11-20 11:15 第四十次运行
- 应用的指导 id：[g3]（puller=None、MOB_LEVEL_ABOVE=1 保持；60 分钟死 2 人次，先查 attackers：10:49 Black Bear Patriarch lv16 是路线带入高等级区，已按 P97 立项；11:12 Forest Lurker lv11 与战士同级，不是等级过高）、[g10]（本轮 11:10 起已恢复战斗，不触发）、[g12]/[g11] 本轮未触发。
- 数据：60 分钟死亡 2（均为战士），战斗 7 场（<15），样本不足。11:10–11:12 战士连打 Forest Lurker/Mountain Boar/Forest Lurker，每场掉 29–49% 血，第三只开打时只有约 77% 血，且 11:11:54「赶路时被攻击」同时被两只围攻；法师 Polymorph 控制的是另一只，法师本场受伤 38%。无治疗的两人队，连续拉怪间歇恢复不足，但样本少，不调参。
- 决定：不改 party_B.py（py_compile 通过）；advice/report 无新增。

## 2026-11-20 11:42 第四十一次运行
- 应用的指导 id：[g3]（60 分钟死 6 人次/团灭 2，先查 attackers：Elder Black Bear/Forest Lurker/Mountain Boar 均 lv11–12，与队伍同级，不是等级过高，故 MOB_LEVEL_ABOVE=1、puller=None 不动）、[g10]/[g11]/[g12] 未触发（有战斗、无转场）。
- 数据：11:24 和 11:39 同一地点 (-5040,-2910) 三只同级怪围攻，战士先死、法师 36 秒后死；Polymorph 分工晚 44 秒。26 场战斗。
- 决定：不改 party_B.py（py_compile 通过）；advice 写给战士（开怪前查周围怪数、一次一只、血量回满）和法师（先 Nova 再变羊、低血后撤）；report 新增 1 条 strategy high。

## 2026-11-20 12:13 第四十二次运行
- 应用的指导 id：[g3]（60 分钟死 5 人次/团灭 2，均为 11:24、11:39 同营地 lv11–12 同级怪围攻，等级未超上限，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g13]（上轮已按其报 core/strategy，本轮 11:39 后无新死亡，不重复上报）、[g12]（12:03:52 的「有人在清」有玩家 Yycthree，不是玩家 无，不触发）、[g10]/[g11] 未触发。
- 数据：战斗 39 场，11:39 后 33 分钟 0 死；12:11 起 Polymorph 分工与协助正常；spread 3 码。advice 生效迹象：本轮无新团灭。
- 决定：不改 party_B.py（py_compile 通过）；advice/report 无新增。

## 2026-11-20 12:45 第四十三次运行
- 应用的指导 id：[g3]（60 分钟 0 死/0 团灭，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g13]/[g12]/[g10]/[g11] 未触发（无死亡、有战斗、本队无「有人在清」、无转场）。
- 数据：kpi 战士 31 场/法师 28 场，经验 2336/2220，交任务 2 个，spread 45 码；12:34–12:42 Polymorph 分工与协助正常。战士 12:44 报的 Blood Sausage code 94（需要法术焦点）是公共物品使用逻辑问题，已在战士 report 里给 core，本队不重复上报。
- 决定：不改 party_B.py（py_compile 通过）；advice/report 无新增。

## 2026-11-20 13:15 第四十四次运行
- 应用的指导 id：[g3]（60 分钟死 2 人次/团灭 1，攻击者 Tunnel Rat lv10–11 不超上限，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g13]（死亡点 80 码内 Tunnel Rat Vermin 9 + Scout 7 共 16 只 ≥6，已报 core 附坐标/怪数）、[g8]/[g10]/[g11]/[g12] 未触发。
- 数据：12:45:29/31 两人同死，发生在长途赶路（去 Gryth Thurden）途中，5 次「赶路时被攻击」连续拉怪后在 (-5038,-2692) 被围攻；法师被 Scout 打、战士换目标拉不回。12:47 灵魂医者复活，13:13 恢复刷怪。
- 决定：不改 party_B.py（未修改，无需 py_compile）；report 新增 1 条 core high。

## 2026-11-20 13:45 第四十五次运行
- 应用的指导 id：[g3]（60 分钟死 2 人次/团灭 1，均为 12:45 赶路途中 Tunnel Rat lv10–11，不超上限；MOB_LEVEL_ABOVE=1、puller=None 保持）、[g13]（本轮无新的 ≥1000 码行程；12:39 去 Gryth Thurden 那次上轮已报，13:07 路线第 145 步 accept 失败后跳过，队伍已回到 Dun Morogh 刷 Scarred Crag Boar，不重复上报）、[g12]（13:15 已报，无新死亡）、[g8]/[g10]/[g11] 未触发。
- 数据：战士 13 场/法师 15–16 场（<15 或刚到），经验 563/578，spread 3 码；13:28–13:30 Hammer of Justice/集火分工正常（A 队日志）；B 队当前在 Dun Morogh 刷 Scarred Crag Boar，附近只剩 1 只可打怪、「可走近 0 只」。
- 决定：不改 party_B.py；advice/report 无新增。

## 2026-11-20 14:13 第四十六次运行
- 应用的指导 id：[g3]（60 分钟 0 死/0 团灭，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]（14:07:41 Mangeclaw 52 码被 40 码上限拦下，只出现 1 次，且 P105 已由主 agent 立项，不重复上报）、[g13]（本轮无 ≥1000 码行程，最长 330 码）、[g8]/[g10]/[g11]/[g12] 未触发（有战斗、无死亡、无转场）。
- 数据：战士 7 场/法师 7 场（<15，样本不足），经验 290/230，spread 7 码；14:07–14:13 Polymorph 分工与协助正常；任务 314（Frostmane Hold）需求点走不到，已按战略放着，队伍在刷 Scarred Crag Boar/Rockjaw。
- 决定：不改 party_B.py；advice/report 无新增。

## 2026-11-20 14:45 第四十七次运行
- 应用的指导 id：[g3]（60 分钟死 2 人次/团灭 1，先查 attackers：14:13 Rockjaw Backbreaker lv11 + Bonesnapper lv10，不超上限，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g13]（14:37:44 全队去刷 Stonesplinter Trogg 1486 码，目的地在 Loch Modan 符合战略，不违背；14:34 去 Gryth Thurden 开飞行点只有几十码）、[g12]（14:13 只 2 只围攻，不满 ≥3，不触发）、[g14]（14:11–14:12 Scarred Crag Boar 是「符合 0 只」而非 1 只/走近 0 只交替，不触发）、[g8]/[g10]/[g11] 未触发。
- 数据：战士 7 场/法师 8 场（<15）；14:13 在 (-5645,-2119) 赶路被两只同级 Rockjaw 围攻团灭（80 码内 Backbreaker 4 + Bonesnapper 3 + Boar 2，不算密集）；14:41:32 战士在 Loch Modan 单独被 Scout+Trogg 围攻死，法师距 1430 码（长途赶路卡在铁炉堡一侧山坡），属公共赶路/跟随问题。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high（赶路时队员掉队 1430 码）。

## 2026-11-20 15:13 第四十八次运行
- 应用的指导 id：[g3]（60 分钟战士死 5 人次+法师 1，先查 attackers：Forest Lurker/Stonesplinter Trogg/Tunnel Rat Vermin 均 lv10–12，不超上限；战斗 10 场 <15，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]（死亡点 (-5381,-2792)/(-5291,-2763) 在 Stonesplinter 密集区 80 码内 12 只，监督已按 P110 立项，不重复上报）、[g13]（本轮无新的 ≥1000 码行程）、[g15]（地铁暂停，不调参阻挡合队）、[g8]/[g10] 未触发。
- 数据：战士 14:46/14:59 耐久 <15%，15:01 修好（756 铜）；14:48、14:52 在装备坏时满血/半血被单只 Forest Lurker 杀死（P109），15:04 修好后仍单独被 Tunnel Rat 围攻死亡；法师卡在铁炉堡一侧，战士"掉队 1718 码，在据点等"。属公共赶路/汇合问题（14:45 已报 core、监督 P108–P110）。
- 决定：不改 party_B.py；advice/report 无新增。

## 2026-11-20 15:44 第四十九次运行
- 应用的指导 id：[g3]（60 分钟战士死 5 人次，攻击者 Forest Lurker/Trogg/Tunnel Rat lv10–12 不超上限；战斗 9 场 <15，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g16]（法师掉队 1631–1787 码，15:09 起超过 30 分钟，已报 core 附时间/坐标/时长，不建议队长出镇）、[g14]（死亡均在 14:48–15:04，已由 P109/P110 立项，不重复）、[g15]（法师未满 12 级且卡在铁炉堡一侧，不干预转场）、[g13]（无新的 ≥1000 码行程）、[g8]/[g10] 未触发。
- 数据：战士 15:04 后无新死亡，在据点待命；法师 15:37–15:38 连续 TypeError 并掉线重进，仍卡在 [-5064,-1306]。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 16:14 第五十次运行
- 应用的指导 id：[g16]（法师掉队 1836 码，15:09 起超过 1 小时，位置 [-4821,-1152]，炉石约 16:28 可用，已追加 core 报告，不改 party_B.py、不建议队长出镇）、[g3]（60 分钟 0 死、0 战斗，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g15]（法师 11 级，不干预转场）、[g13]/[g14]/[g8]/[g10] 未触发（无新行程、无死亡；0 战斗原因是法师掉队待命，不是缺怪/卡点）。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 16:44 第五十一次运行
- 应用的指导 id：[g3]（60 分钟战斗 0 场 <15，法师死亡攻击者 Stonesplinter Scout/Trogg lv≤11 不超上限；MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]（死亡点 (-5369,-2721) 距 P110 密集区 (-5381,-2792) 约 70 码，已报 core）、[g16]（掉队已于 16:29 飞回，16:31 起 78–229 码，已解决）、[g17]（法师按 [掉队飞行] 从飞行点飞回，生效）、[g15]（战士 12 级、法师 11 级，不干预转场）、[g8]/[g10] 未触发。
- 数据：16:33 定位分配重新确认 Linyeshtwo=坦克、Linyeshfive=远程输出；16:33 全队飞 Gryth Thurden 做 Return to Brock，16:36 起法师落后 229 码，16:41 单独在 Loch Modan 西南被围攻死亡，离战士 1658 码；16:43 去灵魂医者复活。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 17:14 第五十二次运行
- 应用的指导 id：[g3]（60 分钟战斗 0 场 <15，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]（16:49 死亡点 (-5130,-2028) 80 码内敌对怪仅 2 只，非密集区，攻击者 lv≤11）、[g17]（法师 17:09 起没跟上飞行，离 Thorgrum Borrelson 823 码，已报 core）、[g16]（17:12 掉队 824 码，时长短于 10 分钟，仅记录）、[g15]（战士 12 级、法师 11 级，不干预转场）、[g8]/[g10] 未触发。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

2026-11-20 17:44 第五十三次运行
- 应用的指导 id：[g14]（17:35 团灭点 (-4950,-3029) 80 码内敌对怪 13 只，≥6，属密集区，行程为「先做低等级任务 Protecting the Herd」/目标 Frostmane Hold，已报 core）、[g3]（60 分钟战斗 20/21 场，但死亡来自密集区选点而非参数，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g17]（17:20 后法师已落地并在 Loch Modan 与战士同行，未出现 NOT_ON_TAXI 追队问题）、[g16]（掉队已解决，未触发）、[g15]（战士 12 级、法师 11 级，不干预转场）、[g8]/[g10] 未触发。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 18:14 第五十四次运行
- 应用的指导 id：[g18]（18:06 [选点] 跳过密集点后仍去刷同种 Tunnel Rat Vermin，18:09/18:10 在 (-4960,-3023) 战士、法师先后被围攻死，已报 core）、[g14]（17:52 战士死于 (-5119,-2989) Mountain Boar+Forest Lurker，已查死亡点怪数并报）、[g3]（先查 attackers 均 lv≤12 不超上限；MOB_LEVEL_ABOVE=1、puller=None 保持）、[g15]（法师 12 级，转场由 migrate.py 处理，不干预）、[g8]/[g10]/[g16]/[g17] 未触发。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 18:44 第五十五次运行
- 应用的指导 id：[g15]（18:34:30 转场已出发，全队坐地铁去暴风城一侧，剩 1738→1492 码，战士/法师同行 12 级，不调参阻挡）、[g19]（17:53–18:34 转场清理列表 Frostmane Hold / Protecting the Herd 一直不变，已在 P128 立项，18:34 自行放行，不重复上报）、[g18]（18:28 跳过密集点后无新的走近密集区行为，无新死亡）、[g3]（60 分钟战士 2/法师 2 死均为 18:09–18:14 Tunnel Rat/Forest Lurker 围攻，已报 core；MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]/[g16]/[g17]/[g8]/[g10] 未触发（18:14 后无新死亡，无掉队）。
- 数据：战士/法师各 39/38 场战斗，赶路中途被打断后「全体解除跟随，一起打」正常，Polymorph 分工正常；账本只有拾取收入，无消费异常；无卡住任务。
- 决定：不改 party_B.py；advice/report 无新增。

## 2026-11-20 19:14 第五十六次运行
- 应用的指导 id：[g15]（转场进行中，18:48 地铁出站后法师误入 Wetlands，不调参阻挡合队）、[g16]（法师掉队 1600–2100 码超过 10 分钟，已报 core，不建议战士出镇去接）、[g19]（18:46 地铁失败已由 P129 立项，不重复）、[g14]（Wetlands 死亡点不在无治疗选点范围，作为死循环报 core）、[g3]（60 分钟死 9 人次，攻击者 Dragonmaw lv≤12 不超上限；战斗 <15 场相关，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g8]/[g10]/[g18] 未触发。
- 数据：法师 19:04:41–19:13:28 在 Wetlands 墓地 (-3299,-2430) 复活后每约 60 秒被围死，共 9 次；战士 19:00:40 在 Loch Modan (-4938,-2998) 死过 1 次；spread 1602 码。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 19:44 第五十七次运行
- 应用的指导 id：[g15]（转场中，两人都在 Wetlands，不调参阻挡合队）、[g16]（19:14 后法师不再掉队；19:41 战士复活，spread 已降到 287 码，不再触发）、[g3]（60 分钟死 13 人次，攻击者 Dragonmaw/Skeleton/Tunnel Rat 均 lv≤12，不超上限；战斗 <15 场相关，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]（Wetlands 墓地循环死亡 19:04–19:14 已在上轮报 core）、[g8]/[g10]/[g18]/[g19] 未触发。
- 数据：19:14 后只有战士 19:18:38 在 Wetlands (-4345,-2455) 被 Dragonmaw Scout 单只围攻死亡（尸体高度差 121 够不到，19:41 墓地复活，复活虚弱至约 19:43）；法师存活 100%；无新卡点、无新增 ≥1000 码行程；账本仅修理 747 铜，合理。
- 决定：不改 party_B.py；advice/report 无新增。

## 2026-11-20 20:12 第五十八次运行
- 应用的指导 id：[g20]（Wetlands 墓地 (-3299,-2430) 19:49–19:59 再次连死 6 次，炉石 19:54 后才用，已报 core，不改 party_B.py）、[g15]（两人 12 级，20:06 已在 Loch Modan 并「先飞到地铁口附近」，转场继续，不阻挡）、[g3]（60 分钟死 14 人次/团灭 5，攻击者 Dragonmaw lv≤12 不超上限，战斗 <15 场；MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]（死亡在 Wetlands 墓地，非无治疗选点，归入 g20）、[g8]/[g10]/[g16]/[g18]/[g19] 未触发（spread 8 码；20:10 回城清包、修理中）。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 20:43 第五十九次运行
- 应用的指导 id：[g15]（20:31 全队坐矿道地铁，20:38 已到暴风城，20:39 转场「顺路学技能、卖垃圾、修装备」，两人 12 级同行，不干预）、[g20]（60 分钟内 B 的 8 次死亡全是 19:49–19:53 Wetlands 墓地循环，攻击者 Dragonmaw Bonewarder/Swamprunner/Skeleton，已于 20:12 报 core，不重复）、[g3]（60 分钟战斗 3 场 <15，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]/[g8]/[g10]/[g16]/[g18]/[g19] 未触发（19:53 后 B 无新死亡，spread 约 160–300 码为转场中追队）。
- 数据：账本修理 750 铜、法师学技能 2160 铜，合理；无卡住任务。
- 决定：不改 party_B.py；advice/report 无新增。

## 2026-11-20 21:14 第六十次运行
- 应用的指导 id：[g21]（转场中，B 20:39 到暴风城一侧，20:52 起「顺路先去开飞行点 Thor」，未滞留 15 分钟，不改 party_B.py、不步行去哨兵岭）、[g14]（21:03 Elwynn (-10087,630) 80 码方框内非友好刷新 9 个，≥6，赶路途经密集区，已报 core）、[g20]（攻击者查 creature_template：Riverpaw Runt 8–9、Outrunner 9–10 不超上限；Rabid Dire Wolf 20–21 远超上限，赶路误入 Duskwood 北缘）、[g3]（60 分钟战斗 17/10 场，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g22]（暂未触发，阶段 travel）、[g8]/[g10]/[g16]/[g18] 未触发。
- 数据：战士 21:03 与法师双死、战士 21:10 再死；账本法师学技能 2160 铜合理；无卡住任务。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 21:44 第六十一次运行
- 应用的指导 id：[g24]（21:28 已回暴风城开 Dungar，21:33 起再「顺路先去开飞行点 Thor」1881→1768 码，转场继续，不改 party_B.py、不步行去哨兵岭）、[g23]（21:13:18–21:15:04 炉石失败 8 次 Duskwood (-10296,561)，上轮已报 core，不重复；21:14 后 B 无新死亡）、[g16]（21:38–21:43 法师掉队 155 码，约 5 分钟 <10 分钟，仅记录）、[g22]（phase=travel，未滞留 15 分钟）、[g3]（60 分钟战斗 19/法师少，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]/[g20] 上轮已覆盖，[g8]/[g10]/[g18] 未触发。
- 数据：战士 60 分钟死 2 次均为 21:03–21:10 赶路（已报）；账本战士学技能 3000、法师学技能 1000，合理；无卡住任务。
- 决定：不改 party_B.py；advice/report 无新增。

## 2026-11-20 22:04 第六十二次运行
- 应用的指导 id：[g10]（21:55–22:02 同一坐标 (-9258,621) 连续两段走不动 6 次，属卡点，已报 core）、[g16]（法师 21:38–21:53 掉队 155 码不变超 10 分钟，并入同一条报告）、[g24]（转场进行，21:53 已飞 Thorgrum，不改 party_B.py、不步行去哨兵岭；22:02 却改坐地铁去铁炉堡一侧，已一并报）、[g23]（炉石失败已报过，不重复）、[g3]（60 分钟战斗 <15 场，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]（22:00:58 法师被单只 Defias Bandit 打死，不属密集区）、[g8]/[g18]/[g20]/[g22] 未触发。
- 数据：战士 60 分钟死 2/法师 2；账本学技能合理；无卡住任务以外的问题。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 22:13 第六十三次运行
- 应用的指导 id：[g10]（22:02–22:08 仍卡 (-9258,621) 连续两段走不动，与 22:04 已报同一卡点，不重复）、[g24]（转场仍在进行，不改 party_B.py、不步行去哨兵岭）、[g16]（法师 22:00:58 死后跑尸，22:08–22:12 日志「Linyeshfive 原地等，队长过去接的路线不安全」每分钟重复，是复活/炉石等待，不是掉队卡住；已并入上一条 core 报告）、[g3]（60 分钟战斗 <15 场，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g14]/[g8]/[g18]/[g20]/[g22]/[g23] 未触发（22:04 后无新死亡）。
- 数据：22:08:30 法师跑尸 10 分钟，只剩队长活着，队长原地回血；战士 hp 100%，背包 32/64，无新增消费异常；无任务卡住。
- 决定：不改 party_B.py；advice 无新增；report 无新增（同一卡点已报）。

## 2026-11-20 22:44 第六十四次运行
- 应用的指导 id：[g26]（22:14:41–22:17:33 双方互等，464 码不变，已报 core）、[g10]（(-9258,621)→(-9302,668) 22:25–22:42 又 4 次「连续两段走不动」，卡点，已报）、[g14]（死亡点 80 码内 Defias Bandit lv8–9 共 10 只，赶路途经密集区，已附坐标）、[g24]（转场进行，不改 party_B.py、不步行去哨兵岭）、[g3]（战斗 <15 场，MOB_LEVEL_ABOVE=1、puller=None 保持；Defias lv8–9 未超上限）、[g16]/[g23]/[g25] 未新触发，[g8]/[g18]/[g22] 未触发。
- 数据：60 分钟死 6 人次/团灭 1（法师 5、战士 1，22:22–22:35 Elwynn Defias Bandit 围攻）；仍与 directives 一致（P140 公共寻路，不调参）。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 23:04 第六十五次运行
- 应用的指导 id：[g24]（转场进行，不改 party_B.py、不步行去哨兵岭）、[g10]（22:57 起已脱离 (-9258,621) 卡点，无新增卡点）、[g14]（22:54–22:55 两人在 (-9483,257) 被 Defias Cutpurse 杀死，单只/低等级，未判密集区）、[g3]（战斗 16 场，MOB_LEVEL_ABOVE=1、puller=None 保持，Cutpurse/Mangy Wolf 未超上限）、[g16]/[g26]（22:44 后无新触发）、[g8]/[g18]/[g20]/[g22]/[g23]/[g27] 未触发。
- 数据：60 分钟死 9 人次/团灭 2；账本修理 503/524 铜合理；23:01:50 [转场] NameError('_bind_sw')，转场中断，已报 core。
- 决定：不改 party_B.py；advice 无新增；report 新增 1 条 core high。

## 2026-11-20 23:14 第六十六次运行
- 应用的指导 id：[g24]（23:13:22 转场已到西部荒野哨兵岭，并入 A 流程，不改 party_B.py）、[g14]（23:06 Westfall (-10186,850) 两人死于单只 Dust Devil lv18-19，不是密集区，是赶路误撞高等级怪，已报 core）、[g3]（60 分钟战斗 20 场，攻击者 Dust Devil 超上限但属赶路遭遇，MOB_LEVEL_ABOVE=1、puller=None 保持）、[g23]（23:05 _bind_sw 后绑定失败「没走到 Innkeeper Allison」已报过，不重复）、[g8]/[g10]/[g16]/[g18]/[g26]/[g27] 未触发。
- 数据：60 分钟死 4 人次（Defias×3、Dust Devil×2 中法师战士各 1）；账本修理 503 铜合理；无卡住任务。
- 决定：不改 party_B.py（py_compile 通过）；advice 无新增；report 新增 1 条 core mid。

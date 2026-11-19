# 监督运行日志

## 2026-11-18 13:44 第 1 轮
- 读了：监督 kpi、2 个小队和 5 个角色的 report/journal/memory/advice；补充看了 deaths.jsonl 和 run.log（只读）。
- 状态：A 健康（1 死，经验 1372–2169/时）；B 差（4–5 死，经验 861–1036/时），死亡都在丹莫罗 (-5510,-420) 附近，法师大部分时间是幽灵。
- 发现：潜行者 150 次施法失败（连击点计数不同步）；复活后独自穿过怪区追队长；6 级法师被派去打 8 级熊；物件形式的交任务目标找不到；token 每小时约 2600 万。
- 下发：directives.json（team/A/B/5 个角色），在 7 个下属的 memory「监督指导」小节追加长期指导。
- 方案：proposals.md 写了 P1–P6 和成本备注。

## 2026-11-18 15:00 第 2 轮
- 读了：监督 kpi、7 个下属的 report（13:45 之后的新条目）、journal 最后 2 条；只读核对了 run.log 击杀计数、combat.jsonl、metrics.db char_samples、ledger.jsonl、turnin_issues.jsonl。
- 状态：两队都是 0 死（P2 有效）。但经验大跌：A 603/335/39，B 421/366；两队都没交任务。14:37–14:56 metrics 断档，所以战斗数偏低；经验按 total_xp 算，是准的。
- 发现：潜行者 13:40 起 XP 冻结，把队伍最低等级卡在 6，10 级任务被判太高；牧师凑够钱后训练行程被打断，没学到技能；两队都在单刷新点和空刷新点之间长途往返；7 个 agent 的运行多数是网络错误和 metrics 断档误触发的，token 涨到 3270 万/时。
- 下发：directives.json；7 个下属 memory 的「监督指导」各追加 1 条（纠正潜行者对 code 26 的误判；B 队战士开怪先观察一轮）。
- 方案：P7（高）、P8、P9（中）、P10、P11（低），另外列出了看起来已修好的项目和消费评估。

## 2026-11-18 17:15 第 3 轮
- 读了：监督 kpi（17:10）、7 个下属的 kpi、report（14:56 后只有潜行者 16:10 一条）、journal 最后 2 条；只读核对了 run.log、ledger.jsonl、turnin_issues.jsonl。
- 状态：两队 60 分钟都是 0 死亡。A 恢复：633–781 经验/时，近 15 分钟 1300–1650/时。B 战士 1989/时到 8 级，法师 557/时还是 7 级。
- 确认：P7（潜行者经验）和 P8（训练重试）有效，4 人在 16:57–17:11 学到技能；消费全部合理。
- 发现：两个物体交任务点的"3 小时内不再去"没生效，两队各被拉去 2 次以上；B 队任务只有战士接（"1 人共享"），法师拿不到任务经验；潜行者学了 Sinister Strike 后 code 26 反而增加；法师承伤只有 16 但 Frostbolt 常被打断（像是边走边施法）；kpi 的金币增量和 token 统计不对。
- 下发：directives.json；7 个下属 memory 的「监督指导」各追加 1 条。
- 方案：P12（高）、P13（高）、P14（中）、P15（低），另外两条低优先级建议（急救、任务奖励分配）。

## 2026-11-18 18:20 第 4 轮
- 读了：监督 kpi（18:10）、7 个下属的 kpi、report（16:10 之后的新条目）、journal 最后 2 条；只读核对了 run.log、combat.jsonl、deaths.jsonl、ledger.jsonl、turnin_issues.jsonl、MOB_LEVEL_ABOVE 设置。
- 确认：P12、P13、P14 有效（物体交任务点不再去；补接任务 5 次，法师 1361/时反超战士；潜行者 code 26 为 0，Frostbolt 被打断大降）。
- 状态：A 队 0 死，但 17:06 后 0 战斗约 70 分钟，经验 535–550/时全部来自 17:11 交的任务；B 队 1 死（战士 17:46 赶路死在熊区），战士 652/时、法师 1361/时。
- 发现：A 队 Kobold 刷新点退避每 3 秒重判一次（592 行），没有刷怪兜底；B 队背包满导致 903 码银行往返，8 分钟后又满；战士在 route_step 46 熊区第二次出现死亡；战士把 REST_HP 60→70，但死因是赶路，参数对不上。
- 下发：directives.json；7 个下属 memory 的「监督指导」各追加 1 条。
- 方案：P16（高）、P17（中）、P18（中），P15 仍未解决，另附 A 队 MOB_LEVEL_ABOVE 2→3 的战略建议和消费评估（全部合理，战士 785 铜、法师 339 铜闲置）。

## 2026-11-18 19:15 第 5 轮
- 读了：监督 kpi（19:10）、7 个下属的 kpi、report（18:15 之后的新条目）、journal 最后 2 条；只读核对了 run.log、combat.jsonl、deaths.jsonl、ledger.jsonl、turnin_issues.jsonl、brain.py 刷怪兜底、professions.py。
- 确认：P16 有效（A 队每人 24–31 场战斗）；P17 第 4 条有效；B 熊区没再死人。两队 60 分钟 0 死。
- 状态：A 506–527 经验/时（7/7/6 级），B 战士 895、法师 791（8/7 级）。
- 发现：两队打的几乎全是 5–6 级怪，A 约 17 经验/杀（刷怪兜底被锁在 anchor 附近）；A 三人学 Cooking 共 300 铜、圣骑士买用不上的钓鱼配方 40 铜；每 5 分钟去 Tharynn Bouden 买工具失败（多半是钱不够）；B 19:05 起 Winter Wolf ↔ 探索来回切；Judgement 疑似缺 Seal；code 26 18:24 后复发约 100 次；物体交任务点仍约 2 小时被拉去一次。
- 下发：directives.json。本次父 agent 限定只写 supervisor 目录，没有追加下属 memory.md。
- 方案：P19（高）、P20（中）、P21（中）、P22（低）、P15（低），附消费评估。

## 2026-11-18 20:15 第 6 轮
- 读了：监督 kpi（20:10）、7 个下属的 kpi、report（19:15 之后的新条目）、journal 最后 2 条；只读核对了 run.log、combat.jsonl、deaths.jsonl、ledger.jsonl、turnin_issues.jsonl、brain.py 的 hunt/follower_tick。
- 确认：P20 有效（0 支出）；P21 来回切消失；B 打的怪以 6–8 级为主；物体交任务点本窗口没去。
- 状态：两队 60 分钟 0 死。A 三人 0 经验/时，19:43 后 0 击杀；B 战士 497、法师 388 经验/时，各约 12 场。
- 发现：A 队 77 场战斗打同一只 49–54 码外够不到的 Kobold Tunneler（target_id …2270），退避只管任务刷新点不管选目标；B 队同一片区域的刷怪点轮流落空，探索半径涨到 120 仍无怪，背包满回城 5 次以上每次只卖 6–44 铜；A 队定位分配同秒抖动。
- 下发：directives.json（没有写下属 memory.md，按父 agent 限制）。
- 方案：P23（高）、P24（高）、P25（低）、P22 补充、P15（低），附消费评估。

## 2026-11-18 23:50 第 7 轮
- 读了：监督 kpi（23:40）、7 个下属的 kpi、report（20:15 之后的新条目）、journal 最后 2 条、guide/efficiency.md；只读核对了 20:15–23:40 的 run.log、combat.jsonl、deaths.jsonl、ledger.jsonl、turnin_issues.jsonl、world_memory.json / npcs.json / bankers.json、brain.py `at_npc`。
- 复查：P23、P14、P22、A1、A2、Sinister Strike 扣连击点有效；P24 第 1–2 条有效；P11 只有日志部分生效；code 62 无效（重开为 P30）；烹饪部分有效；潜行者修理后 code 26 消失；OBJ_ENDER_BUILD NameError 已修。
- 状态：60 分钟 A 132/260/364、B 21/21 经验/时；A 潜行者 3 死，B 21:04 团灭一次。每人收到 100 金，0 采购。
- 发现：热更新（3.5 小时 48 次）清掉清包冷却和定位分配；`at_npc` 走不到就放弃，37 次白跑；B 队 Headhunter ↔ Ice Claw Bear 折返 1 小时；有钱不买包、不学急救；「过去帮忙」循环不看 BAD_TARGETS 并坐着施法；A 队长途拉开连死；烹饪 interrupted 刷屏；自动修理没触发。
- 下发：directives.json（撤销第 6 轮的不调参冻结）。没有写下属 memory.md 和 efficiency.md，按父 agent 限制；efficiency 状态建议写进 proposals。
- 方案：P26、P27、P28、P29（高），P30、P31（中），P32、P33、P15（低）。

## 2026-11-19 00:45 第 8 轮
- 读了：监督 kpi（00:40）、7 个下属的 kpi、report（23:45 之后的新条目）、journal 最后 2 条、guide/efficiency.md；只读核对了 23:40–00:45 的 run.log、combat.jsonl、deaths.jsonl、ledger.jsonl、turnin_issues.jsonl、party_B.json。
- 复查：P26、P27、P30、P33 有效；P28 锁定有效但验收没达到（刷新点走不到）；P29 部分有效（战士的包、急救无效）；P31 第 1 条样本不足；P32 interrupted 有效、缺材料仍试；P11/P15 连续两轮样本不足。
- 状态：60 分钟 A 1027/1080/689、B 427/316 经验/时；A 3 死 2 团灭、B 1 次团灭；A 和法师已买包、学了武器技能。
- 发现：潜行者 47 分钟反复选一只已死的 Murloc（160 次标记，3 场战斗）；Frostmane Headhunter 68 次出发 0 次到达；战士买包失败没重试、没人学急救；5 次死亡都是复活后低血量或赶路拉开；工具商人和武器大师白跑 3 趟。
- 下发：directives.json（纠正法师「4 个包只有 1 个有效」的上报）。按父 agent 限制，没有写下属 memory.md 和 efficiency.md，efficiency 状态建议写进 proposals。
- 方案：P34、P36、P37、P31 重开（高），P35（中），P32 补充、P15/P11（低）。

## 2026-11-19 01:15 第 9 轮
- 读了：监督 kpi（01:10）、7 个下属的 kpi / report（00:45 之后都没有新条目）/ journal 最后 2 条、guide/efficiency.md；只读核对了 00:45–01:14 的 run.log、combat.jsonl、deaths.jsonl、ledger.jsonl、party_B.json。
- 复查：P34 有效（160 → 0）；P36 包有效、急救无效；P31 第 1–2 条有效；P35 无效（4 分钟后又去同一武器大师）；P32 补充无效；P37 样本不足且第 3 条误判；B5 没日志；P11/P15 连续三轮样本不足。
- 状态：60 分钟 A 1216/581/639、B 243/174 经验/时；00:55 以后五人合计 3 场战斗，时间花在主城采购和白跑武器大师；A 湖边 70 分钟死 4 次。
- 下发：directives.json。按父 agent 限制，没有写下属 memory.md 和 efficiency.md，efficiency 状态建议（D2→✅）写进 proposals。
- 方案：P36 重开、P35 重开、P31 第 3 条（高），P38（中），P39、P32 补充重开（低）；专业工具被「不买武器/护甲」规定拦下，需要用户决定。

## 2026-11-19 02:50 第 10 轮
- 读了：监督 kpi（02:40）、7 个下属的 kpi、report（01:15 之后的新条目：潜行者 02:15、02:44）、journal 最后 2 条、guide/efficiency.md；只读核对了 01:15–02:44 的 run.log、combat.jsonl、deaths.jsonl、ledger.jsonl、turnin_issues.jsonl、party_A/B.json、quests_done.json、run.py / hot.py 的热更新列表和相关文件的修改时间。
- 复查：P35、P38、P31 第 3 条、P37、P34（关闭）、P39 第 1 条有效；P36 部分有效（法师 0 绷带）；B5 无效，根因是 P40；P32 补充、跳过已死队友样本不足；P11/P15 连续四轮样本不足。
- 状态：60 分钟 A 541/562/605、B 1682/1568 经验/时；两队 0 死；支出 0。
- 发现：materials.py / tactics.py 在 brain 最后一次热更新之后才保存，没有被加载；A 去物体交任务点白跑 23 分钟、B 去木桶被截走 Headhunter 行程；三次专程买被用户规定挡住的专业工具；A 的 10 级任务被 MOB_LEVEL_ABOVE=2 挡住，Goldshire 刷怪点 20 分钟落空。
- 下发：directives.json（A 队 MOB_LEVEL_ABOVE 2→3，带解除条件）。按父 agent 限制，没有写下属 memory.md 和 efficiency.md，efficiency 状态建议写进 proposals。
- 方案：P40、P41（高），P42、P39 第 2 条补充（中），另有几条小问题。

## 2026-11-19 04:45 第 11 轮
- 读了：监督 kpi（04:40）、7 个下属的 kpi、report（02:50 之后的新条目：法师 04:10）、journal 最后 2 条、guide/efficiency.md；只读核对了 02:44–04:44 的 run.log（第 9843–10520 行）、combat.jsonl、deaths.jsonl、ledger.jsonl、turnin_issues.jsonl、party_A/B.json、quests_done.json、roles/party_A.py、materials.py。
- 复查：P40、P42、分控 Gouge 有效；P41 样本不足（物体冷却 04:47 / 04:59 才到期）；P39 第 2 条清理有效但 Gold Dust Exchange 没做成（转 P44）；MOB_LEVEL_ABOVE=3 有效、解除条件没触发；P32 补充倾向有效；P11/P15 连续五轮样本不足。
- 状态：60 分钟 A 558/502/440、B 490/540 经验/时；0 死；A 04:04 以后 0 场战斗，B 02:22 以后 0 场战斗。
- 发现：B 03:10 起直线步行去暴风城 Furen Longbeard，战士走进 Searing Gorge，两人相距 1401 码；A 在三个任务目标之间来回换，一趟都没走到；6 瓶 Elixir 没用就不见了；背包没满就去清包。
- 下发：directives.json（MOB_LEVEL_ABOVE=3 保持，解除条件不变；取消 B 去西部荒野会合的计划）。按父 agent 限制，没有写下属 memory.md 和 efficiency.md，efficiency 状态建议写进 proposals。
- 方案：P43（高，紧急）、P44（高），P45（中），P46（低），另有几条小问题。

## 2026-11-19 10:20 第 12 轮
- 读了：监督 kpi（10:10）、7 个下属的 kpi、report（04:45 之后的新条目：法师 05:10、09:40，牧师 09:43，圣骑士 09:44，潜行者 09:45）、journal 最后 2 条、guide/efficiency.md；只读核对了 04:45–10:16 的 run.log（第 10520–16018 行）、combat.jsonl、deaths.jsonl、ledger.jsonl、turnin_issues.jsonl、quests_done.json、stacks.log、metrics/kpi.py、roles/party_A.py。
- 复查：P43、P44、P41（物体交任务接口）、P32 补充、D6 有效；P44 带出两种怪来回跑；P45、P46 样本不足；P11 字段出现但数值错；P15 连续六轮无效。
- 状态：A 升到 10/9/9、B 9/9；05:45、05:51 A 各死 1 次，之后 0 死；A 08:13–10:03、B 09:20 以后 0 战斗。
- 发现：kpi 日志字段把前一天同一时段的日志算进来（潜行者 code 26 128 实际 0）；A 在暴风城训练师处反复去、队长等队友 22 分钟、学 Fishing；Mining Pick 买 3 次；Bitter Rivals 交 9 次失败且冷却没生效；B 法师掉队 40 分钟。
- 下发：directives.json（纠正圣骑士、潜行者、法师基于错误 kpi 的上报；A、B 下一步练级区域）。按父 agent 限制，没有写下属 memory.md 和 efficiency.md，efficiency 状态建议写进 proposals。
- 方案：P47、P48（高），P44 补充、P49、P50（中），P51（低），另有几条小问题。

## 2026-11-19 12:20 第 13 轮
- 数据：10:16–12:15（run.log 第 16018–18459 行）。A 10/10/9，2 小时每人 +3400–3800 经验，11:30 以后每人 20+ 场；B 战士 6 场、法师 0 场，+478 / +1555（全是任务）。圣骑士 11:38 溺水，其他 0 死。11:30–11:31 网关 502。
- kpi 日志字段仍被 P47 污染：recorder 是 11-18 启动的旧进程，没重启，修复没生效。全部按 run.log 重数。
- 复查：P48、P49、P50 冷却、P51 等人上限、code 62、Westfall Deed 有效；P47 未生效；P51 重开；P44 补充 / P45 / P46 样本不足；P15 仍无效。
- 新方案：P52（高，B 走不到 Loch Modan、选了 12 级刷怪目标、被 7 级任务拉回）、P50 补充、P51 重开、P53（A 穿 Duskwood）、P54（溺水）、P55（飞行点解析）、P56（分控射程）；P47 请重启 recorder。
- 下发：directives.json 更新；本轮只允许写 supervisor 下 4 个文件，没写下属 memory.md。

## 2026-11-19 13:15 第 14 轮
- 数据：12:10–13:10，run.log 第 18440–18941 行。A 10/10/9，每人 5–6 场；B 10/9，每人 29 场；0 死 0 团灭；支出 0。kpi 日志字段仍被 P47 污染（recorder 北京 07:13 启动，没重启）。
- 发现：A 到 Sentinel Hill 6 分钟就被送信任务 Continue to Stormwind 拉去步行进暴风城，卡在 (-9225,587)，10 分钟后重试（P57）；没在 Sentinel Hill 绑炉石，炉石回 Elwynn 时牧师被打断、步行 1921 码（P58）；B 选友方 NPC 当刷怪点（P59）；法师 0 绷带、任务物品反复交易（P36 补充）。
- 复查：P52、P51 重开（战斗数）、P50 补充、P54、P55、P46 有效；P53、P56、P52(3) 样本不足；P44 补充第 2 轮样本不足；P45 无药剂，建议关闭；P47 未生效；P15 第 8 轮无效。
- 下发：directives.json 更新；A 战略改为先在 Elwynn 刷到牧师 10 级再进 Westfall 并绑炉石，放弃 Continue to Stormwind；B 法师 10 级后去 Loch Modan 并在 Thelsamar 绑炉石。没有冻结类指导。
- 只写了 agents/supervisor/ 下 4 个文件。

## 2026-11-19 14:45 第 15 轮
- 数据：13:12–14:44，run.log 第 18941–19618 行；60 分钟窗口 13:40–14:40。A 10/10/9 每人 2–3 场（灰怪），B 10/9 每人 1 场；潜行者 13:28 死 1 次，团灭 0；支出合理（修理、麦芽、50 铜烹饪配方）。kpi 日志字段仍被 P47 污染（recorder 没重启，第 4 轮）。
- 发现：A 交完 Continue to Stormwind / Dungar Longdrink，没在 Dungar 开飞行点，炉石绑在暴风城，Return to Lewis 被判「飞不过去」（P60）；之后在城里探索、同一卡点 15 次（P61）。B 在 Thelsamar 绑上炉石，但从 Loch Modan 走不回 Kharanos（P62），在 Kharanos 酒馆外停 33 码，买不到麦芽、学不到 Rend/Bloodrage（P63）；quest_plans.json 热更新后只剩 B 的计划（P64）。
- 复查：P57（任务交掉）、P58 的 B 绑炉石和炉石重读、P59、P36 补充（a）有效；P58 A 部分有效；P36 补充（b）无效；P56 / P52(3) / P53 第 2 轮样本不足；P44 补充建议挂起；P47 未生效；P15 第 9 轮无效。
- 下发：directives.json 更新；A 战略改为 P60 修好后飞 Sentinel Hill 并绑 Innkeeper Heather；B 留 Loch Modan、不回 Kharanos，建议 MOB_LEVEL_ABOVE 临时 1→2（带解除条件）。没有冻结类指导。
- 只写了 agents/supervisor/ 下 4 个文件。

## 2026-11-19 19:15 第 16 轮
- 数据：14:44–19:18，run.log 第 19618–25177 行；60 分钟窗口 18:10–19:10。A 11/11/10，60 分钟经验约 3100–3260（Westfall 交任务）；B 10/10，约 700。4.5 小时 0 死 0 团灭。支出合理。kpi 日志字段仍被 P47 污染（recorder 没重启，第 5 轮）。
- 发现：B 18:35 起队长循环「过去帮忙 Frostmane Troll」43 分钟 0 场，法师几乎无日志（P66）；A 的 Westfall Stew / Goretusk Liver Pie / Patrolling Westfall 因为来源里有 16–17 级怪被整个搁置，其实有 10–13 级来源（P65）；法师去翻山的 Marryk 学 10 级技能走不到（P67）；潜行者 14:44–15:40 卡在暴风城外水里（P68）；Bitter Rivals 法师没交掉（P69）；B 炉石绑在 Mechanostrider Merchant（P70）。
- 复查：P60、P61、P62、P63、P64、P36 补充（b）有效；P56、P53、P52(3) 建议关闭；P41/P50 战士交掉、法师转 P69；P44 补充挂起；P47 未生效；P15 第 10 轮无效。
- 下发：directives.json 更新；A 留 Westfall 做任务；B 修好 P66 后学法师技能、做 Protecting the Herd、去 Loch Modan 绑 Thelsamar。没有冻结类指导。
- 只写了 agents/supervisor/ 下 4 个文件。

## 2026-11-19 20:45 第 17 轮
- 数据：19:18–20:44，run.log 第 25177–26211 行；60 分钟窗口 19:40–20:40。A 12/11/11，每人 21–25 场、经验约 1000–1100；B 10/10，每人 25–27 场、经验约 1550–1600（8–9 级怪 + Those Blasted Troggs）。0 死 0 团灭。支出合理，A 邮费 270 铜里有重复邮寄。kpi 日志字段仍被 P47 污染（第 6 轮）。
- 发现：A 的配方在圣骑士和牧师之间来回交易 7 趟、灵魂绑定的 Beaded Britches 分配 6 次（P71）；同一张配方邮寄 6 次都「成功」还在包里（P72）；潜行者 Bandanas 已满却被判「没有任务」，白跑补接（P73）；B 队长卡在山坡上原地等炉石 12 分钟，法师 30 分钟跟不上（P74）；B 刷怪选了稀有怪 Timber/Shorty。
- 复查：P66、P67、P69 有效；P68 队员侧有效；P65 误判消失，任务交掉样本不足；P70 部分；P47 未生效；P15 第 11 轮无效。
- 下发：directives.json 更新；A 留 Westfall；B 做完 433 / 287 后去 Loch Modan 绑 Thelsamar。没有冻结类指导。
- 只写了 agents/supervisor/ 下 4 个文件。

## 2026-11-19 22:15 第 18 轮
- 数据：20:44–22:17，run.log 第 26211–27226 行；60 分钟窗口 21:10–22:10。A 12/11/11，每人 13–14 场、经验 510–750，5 死 2 团灭；B 11/10，21:08–22:00 在去 Thelsamar 的路上，每人 2 场。支出只有邮费，合理。recorder 21:44 重启，kpi 日志字段恢复正常。
- 发现：A 的任务来源轮换到上限外的 Vultros（26 级稀有精英）、Greater Fleshripper / Great Goretusk（16–17），去 Vultros 的路穿过 Riverpaw 营地，5 次死亡都在同一点（P75）；Westfall Stew / Goretusk Liver Pie / Patrolling Westfall 3 小时 0 交，Murloc Eye / Okra / Riverpaw Gnoll 的来源从没去过（P65 重开）；牧师灵魂被「全队去探索点」带到 Elwynn，32 分钟才复活（P76）；B 长途放弃后往 Kharanos 炉石、炉石被打断（P77）。
- 复查：P47、P70、P71、P72、P73、P74、探索上限有效；稀有怪过滤只在刷怪候选有效；P65 重开。
- 下发：directives.json 更新；A 留 Westfall 并避开 Riverpaw 营地；B 留 Loch Modan。没有冻结类指导。
- 只写了 agents/supervisor/ 下 4 个文件。

## 2026-11-19 22:47 第 19 轮
- 数据：22:17–22:47，run.log 第 27226–27575 行；60 分钟窗口 21:40–22:40。A 12/12/11，每人 16–17 场、经验 820–940，22:15 以后 0 死，但 22:17–22:39 只打 1 场；B 11/10，交掉 The Lost Pilot ×2，13 场全杀。支出只有 B 邮费 150 铜。Kiro credits 60 分钟 91.8（上轮 33.4）。
- 发现：P75 修好后，低级来源怪借用物品质心当刷新点，A 22:42 起被带去 [-11093,2066]（17–20 级鱼人、Old Murk-Eye），Murloc Raider 真实刷新点在 (-9600,1100)；22:25 Rusty Harvest Golem 也被带去过 Harvest Watcher / Foe Reaper 4000 区（P78，高）。B focus 选了只差 3700 码外探索点的 Frostmane Hold，落到「无任务」刷怪，已接的 A Pilot's Revenge 没被选（P79，中）。
- 复查：P75 上限外来源不进 needs 有效（第 1 轮）；P65 重开、P76、P77 样本不足（第 1 轮）。
- 下发：directives.json 更新；A 不去南岸鱼人区和西南农场，改去 Sentinel Hill 东北一起刷 Murloc Eye / Okra / Gnoll Paw；B 先做 A Pilot's Revenge。没有冻结类指导。
- 只写了 agents/supervisor/ 下 4 个文件。

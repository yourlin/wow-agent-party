# Linyeshthree 运行日志

## 2026-11-18 13:45（首次运行）
- 数据：近15分钟 6 战 6 杀，经验 1716/时（近60分钟 1684/时），DPS 估算 2.5–3.0（偏低），0 死亡（11:12 有一次死因未知的死亡），承伤估算 0，错误 0，赶路被打断 2–4 次，api 37 次/分（status 22 次，偏多但可接受）。
- 日志：大量 "cast failed: Sinister Strike (code 26)" 和 "Eviscerate (code 70)"，同一秒成批出现；12:04 有 502 网关错误 + 掉线重进（环境问题）。
- 判断：连招失败可能来自 base 的连击点自己计数（成功施放 Sinister Strike 计 1，满 5 就放 Eviscerate，失败也不重置），与真实连击点/能量不同步，所以反复失败；这属于公共代码（classes.py / actions.py），我的角色文件只能覆盖 ROTATION，但规则只有 combo5 等，改不了同步问题。战斗仅 30 场且无死亡，不调参。
- 改动：无。已上报 core。

## 2026-11-18 14:25（第二次运行）
- 数据：近15分钟 0 战（errors 1：SSL 握手超时）；近60分钟 6 战 6 杀，经验 429/时，DPS 估算 2.5，0 死亡，承伤 0，赶路被打断 2。api 153 次/分，其中 look 100 次（空转偏多，疑似公共代码轮询）。
- 日志：cast failed（code 26/70）仍成批出现，到 13:46 仍在；14:18 "缺技能 Sinister Strike、Gouge，最便宜 100 铜，现有 52 铜"，说明技能书里没有这两个技能，code 26 可能就是"不会该技能"，不是连击点同步问题。
- 判断：战斗 <10 场，且监督指导要求修好公共问题前不改 ROTATION/REST_HP。
- 改动：无。上报 core（技能缺失 + look 轮询过多）。

## 2026-11-18 14:55（第三次运行）
- 数据：近15分钟 0 战；近60分钟 1 战 1 杀，经验 39/时，DPS 估算 2.8，0 死亡，errors 3（SSL/DNS 网络错误），赶路被打断 3。api 60 次/分，其中 look 38。钱 52 铜，仍缺 Sinister Strike/Gouge（需 100 铜）。
- 日志：14:35 仍有成批 cast failed code 26/70；14:18、14:35、14:47 反复提示缺技能。
- 判断：code 26 基本确认是未学会 Sinister Strike；战斗仅 1 场，且监督指导要求不改 ROTATION/REST_HP。经验几乎为零，说明角色大多在空转/赶路/等待，不是我的角色参数问题。
- 改动：无。上报 core：缺钱学技能，建议优先卖垃圾攒到 100 铜并去职业训练师学技能。

## 2026-11-18 16:10（第四次运行）
- 数据：近15分钟 0 战，经验 24/时；近60分钟 3 战 3 杀，经验 95/时，DPS 估算 2.4，0 死亡，errors 0，赶路被打断 1，api 78 次/分（status 32）。7 级，钱 13 铜。
- 日志：15:42 学会 Sinister Strike；15:53 仍有成批 cast failed code 26/70；15:27/15:28 离队长 76/177 码，追上队长；多次 nav 绕行；两次转钱给队友。
- 判断：战斗仅 3 场，且监督指导要求不改 ROTATION/REST_HP；经验低是跟队赶路和空跑造成，不是角色参数问题；已在队伍中。
- 改动：无。上报 core：学会技能后 code 26/70 仍成批失败、经验低、status 轮询偏多。

## 2026-11-18 17:41（第五次运行）
- 数据：近15分钟 0 战，经验 280/时；近60分钟 11 战 10 杀，经验 985/时，DPS 估算 2.9，0 死亡，承伤 0，errors 0，lag 8，赶路被打断 0，api 68 次/分（status 36）。7 级，125 铜。
- 日志：17:10 学会 Gouge 后，到 17:41 没有再出现 code 26/70（最后一批在 17:06，之前 17:00–17:06 每场都成批失败）。多次离队长 70–236 码追队。
- 主手武器：inventory 的背包里只有 Small Throwing Knife x199（远程投掷物），没有可见主手武器；装备栏接口读不到，无法确认。status 返回的 auras 像是别人的，不可靠。
- 判断：学 Gouge 后 code 26 消失，说明之前成批失败与技能/等级配置有关，公共侧已无异常；战斗 11 场，监督要求不改 ROTATION/REST_HP。
- 改动：无。

## 2026-11-18 18:45（第六次运行）
- 数据：近60分钟 16 战 16 杀，经验 218/时，DPS 估算 1.8–1.9（较上次 2.9 下降），0 死亡，errors 0，lag 3，api 105 次/分（look 47、status 21、inventory 17）。7 级，36 铜。
- 日志：17:25 后消失的 code 26 在 18:24 起又成批出现（Sinister Strike code 26，18:43 还有 Eviscerate code 70），每场都触发"反复出现，暂停10秒"。主手 Militia Dagger 已装备、energy=100，所以不是缺武器或能量不足。仍多次离队长 60–86 码追队。
- 判断：code 26 与武器/能量无关，原因在公共代码（站位/朝向/技能状态），DPS 下降与此相关。监督指导不改 ROTATION/REST_HP，不调参。
- 改动：无。上报 core。

## 2026-11-18 19:10（第七次运行）
- 数据：近60分钟 30 战 30 杀，经验 526/时，DPS 估算 2.1，0 死亡，承伤 0，errors 0，lag 4，api 92 次/分（look 39、status 23、inventory 21）。7 级，132 铜。近15分钟 4 战，经验 392/时。
- 日志：code 26 仍成批出现（18:24–19:10），每场触发暂停 10 秒；Eviscerate code 70 偶发；主手 Militia Dagger、energy=100，非缺武器/能量。追队长 60–401 码若干次；18:28–18:54 反复"买不起配方"并尝试买 Skinning Knife 失败（商人不卖）。
- 判断：战斗已 30 场，但 code 26 根因在公共层，指导仍要求不改 ROTATION/REST_HP；无死亡、无承伤，参数无明显问题。
- 改动：无。上报 core：重复尝试买 Skinning Knife / 配方的空转。

## 2026-11-18 19:45（第八次运行）
- 数据：近60分钟 41 战 24 杀，经验 328/时，DPS 估算 0.7（近15分钟 18 战 6 杀，DPS 0.3、经验 0），0 死亡、承伤 0，errors 0，api 92 次/分（look 24、status 20、move_to 19、cast 17）。7 级，135 铜。
- 日志：19:29–19:43 每场都是成批 Sinister Strike code 26 + Eviscerate code 70，并反复触发"暂停10秒"；主手 Militia Dagger、energy=100。F.Aid/Fishing 因"可用 -265 铜"（被预留）不学。
- 判断：近15分钟 18 战只 6 杀、DPS 0.3，基本打不出伤害，是 code 26 在公共层的问题，不是 ROTATION/REST_HP 参数；监督指导要求不改参数。
- 改动：无。上报 core（high）。

## 2026-11-18 20:40（第九次运行）
- 数据：近60分钟 62 战 9 杀，经验 46/时，DPS 估算 0.2，0 死亡，承伤 14，errors 0，api 38 次/分（status 31）。7 级，138 铜。近15分钟 10 战 6 杀，DPS 2.9。
- 日志：20:12–20:15 每场仍是成批 Sinister Strike code 26 + Eviscerate code 70；对照 spell_fail_codes.json，26=EQUIPPED_ITEM_CLASS_MAINHAND（主手需装备指定武器类型），70=NO_COMBO_POINTS，不是距离问题（纠正之前的猜测）。20:19 之后多个目标 47–62 码判定够不到；20:38 协助圣骑士打 Kobold Tunneler 又没交上手。
- 判断：问题在公共层（装备栏读取/连击点计数、够不到目标的集火 P23），不是 ROTATION/REST_HP；指导要求不改参数。
- 改动：无。上报 core（high）。

## 2026-11-18 23:40（第十次运行）
- 数据：近60分钟 4 战 3 杀，经验 260/时，DPS 估算 2.3，3 死（23:20、23:24、23:28），承伤 170，errors 0，赶路被打断 7，api 39 次/分（status 32）。7 级，现为幽灵，钱 1000966 铜。
- 日志：三次死亡都是单人追队长（距离 780–794 码）途中，在同一片区域（约 -9560,-250~-370）被 Mangy Wolf + Murloc Streamrunner 围攻，约 20 秒从满血到死；复活后又走同一路线。另有找不到 NPC、尸体够不到去墓地复活、背包满。code 26/70 本时段已不见。
- 判断：死亡来自公共层的追队路线/危险点规避，不是 REST_HP/ROTATION；样本仅 4 战，不调参。
- 改动：无。上报 core（high）。

## 2026-11-19 00:43（第十一次运行）
- 数据：近60分钟 1 战 1 杀，经验 1080/时（任务奖励为主），DPS 估算 5.8，0 死亡，承伤 0，errors 0，api 62 次/分（status 36），8 级。
- 日志：23:50 后无再死；00:12 学 Eviscerate/Evasion；00:42 Gouge 出现 2 次 "facing" 失败（单次，样本太少）；有一个目标被反复"15 分钟内不选它"刷屏（公共选怪）；00:13 邮箱找不到、烹饪 code 92 REAGENTS。
- 判断：战斗仅 1 场（<15），不满足调参条件；问题在公共层。
- 改动：无。

## 2026-11-19 01:13（第十二次运行）
- 数据：近60分钟 6 战 5 杀，经验 581/时，DPS 估算 2.7，0 死亡，承伤 0，errors 0，api 93 次/分（look 35、status 21、inventory 18），8 级，在 Stormwind，钱约 918121 铜。近15分钟 0 战，walk_interrupted 29。
- 日志：00:55 后 Gouge 偶发 out_of_range/facing（各 1 次）；00:51 烹饪 code 92 REAGENTS 暂停；01:09 Woo Ping 不教 Bows/Fist Weapons/Guns/Maces（已在 P35）；01:10 前后在主城无战斗，api 调用偏多（look/inventory）但样本不足以判空转。
- 判断：战斗 6 场 <15，且 P34（反复选已死目标）属公共层，监督指导不让据此调参。
- 改动：无。未新增上报（P34/P35 已提）。

## 2026-11-19 01:40（第十三次运行）
- 数据：近60分钟 6 战 5 杀，经验 150/时，DPS 估算 2.0，0 死亡，承伤 0，errors 0，api 27 次/分（status 26，正常），8 级，在 Stormwind，钱约 918029 铜。近15分钟 0 战、walk_interrupted 29、lag_events 38。
- 日志：01:32 学会 First Aid；01:09/01:16 Woo Ping 仍不教 Bows/Fist Weapons/Guns/Maces（P35 已提）；00:55 Gouge 偶发 out_of_range/facing 各 1 次；00:55 前后 Linyeshone 在湖边 Murloc 区死亡（P31 范围，我未死）。
- 判断：战斗 6 场 <15，不满足调参条件；全队在主城采购/学技能，问题在公共层，已有方案编号。
- 改动：无。未新增上报。

## 2026-11-19 02:15（第十四次运行）
- 数据：近60分钟 9 战 9 杀，经验 313/时（近15分钟 7 战 7 杀、856/时），DPS 估算 2.9，0 死亡，承伤 0，errors 0，api 73 次/分（look 18、status 12、inventory 12），8 级，钱约 918259 铜，在 Elwynn Forest。
- 日志：01:32 学会 First Aid；01:49 赶路被攻击停下来战斗；01:51/01:59 任务 Find the Lost Guards 的交付目标是物体 A half-eaten body，接口交不了（公共层）；02:00 起协助 Linyeshone 打狼/野猪，战斗顺畅；02:11 烹饪成功 5 份、邮箱找不到（已知）。code 26/70 与 Gouge 失败本时段均未出现。
- 判断：战斗 9 场 <15，不满足调参条件；无死亡、无承伤，参数无明显问题。
- 改动：无。上报：Find the Lost Guards 的交付物体问题属公共层，已写入 report。

## 2026-11-19 02:44（第十五次运行）
- 数据：近60分钟 16 战 16 杀，经验 562/时（近15分钟 1092/时），DPS 估算 2.8，0 死亡，承伤 0，errors 0，api 108 次/分（look 38、status 20），8 级，在 Elwynn Forest 协助 Linyeshone 打 Murloc。
- 日志：02:36–02:43 对 Murloc 的"按分工控制 Gouge"19 次里 facing 失败 11、out_of_range 5；失败发生在 tactics.py 的控制调用（没先绕背/靠近），不是 ROTATION/REST_HP。其余：追队长 63–318 码正常，Skinning Knife 被"不买武器"规定拦下（已知）。
- 判断：战斗 16 场虽 ≥15，但无死亡无承伤，参数无问题；Gouge 失败来自公共层控制调用，role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。上报 core（Gouge 控制失败）。

## 2026-11-19 03:10（第十六次运行）
- 数据：近60分钟 33 战 33 杀，经验 1197/时（近15分钟 2440/时），DPS 估算 3.4，0 死亡，承伤 0，errors 0，api 112 次/分（look 46、status 21、inventory 13），8 级，在 Elwynn Forest。
- 日志：02:36–03:06 对 Murloc 的分控 Gouge 仍有 facing/out_of_range 失败，03:05 一次 Eviscerate code 70 (NO_COMBO_POINTS)，03:06 Gouge cooldown 一次；这些来自公共层控制调用，指挥已把它写进 proposals（小问题）。追队长 63–230 码正常。
- 判断：战斗 ≥15 场但 0 死、0 承伤，role 文件仅 BEHIND_TARGET/REST_HP，无需调整；api 偏高以 look 为主，属公共层。
- 改动：无。未新增上报（Gouge 已被指挥收录）。

## 2026-11-19 03:41（第十七次运行）
- 数据：近60分钟 26 战 26 杀，经验 931/时，DPS 估算 3.6，0 死亡，承伤 0，errors 0，api 54 次/分（status 31），8 级，在 Elwynn Forest。近15分钟 0 战，在追队长（离 149 码），walk_interrupted 29。
- 日志：03:05–03:06 Gouge facing/cooldown 失败各一次、Eviscerate code 70 一次，属公共层分控（已被指挥收录）；无新错误。
- 判断：战斗 ≥15 场，但 0 死、0 承伤，role 文件只有 BEHIND_TARGET/REST_HP，无需调整。
- 改动：无。未新增上报。

## 2026-11-19 04:12（第十八次运行）
- 数据：近60分钟 16 战 16 杀，经验 537/时（近15分钟 11 战 11 杀、1448/时），DPS 估算 4.2，0 死亡，承伤 0，errors 0，api 120 次/分（look 63、inventory 21、status 17），8 级，在 Elwynn Forest。
- 日志：03:44 协助 Linyeshone 打 Defias Bandit；03:46 卖物烹饪；03:47 邮箱找不到（已知）；04:04 起打 Murloc Lurker；追队长 88–206 码正常；无新增施法失败（上次 03:06 的 Gouge facing/cooldown 之后未再出现）。
- 判断：0 死 0 承伤，role 文件只有 BEHIND_TARGET/REST_HP，无需调整；api 偏高以 look 为主，属公共层。指挥无新指导（advice 只有 P41 与 Gouge 已收录）。
- 改动：无。未新增上报。

## 2026-11-19 04:41（第十九次运行）
- 数据：近60分钟 15 战 15 杀，经验 502/时，DPS 估算 4.2，0 死亡，承伤 0，errors 0，api 29 次/分（status 26，正常），8 级，在 Elwynn Forest。近15分钟 0 战（卖物、耐久检查、追队长 93–190 码）。
- 日志：04:04 后协助 Linyeshone 打 Murloc Lurker；无新增施法失败；绷带 0 个（P36 范围）。指挥 advice 无新增指导。
- 判断：0 死 0 承伤，role 文件只有 BEHIND_TARGET/REST_HP，无需调整。
- 改动：无。未新增上报。

## 2026-11-19 05:10（第二十次运行）
- 数据：近60分钟 7 战 7 杀，经验 209/时（近15分钟 3 战、276/时），DPS 估算 4.0，0 死亡，承伤 0，errors 0，api 115 次/分（look 59、status 19、inventory 18），8 级，在 Elwynn Forest。
- 日志：04:51 起协助 Linyeshone 打 Murloc Lurker，05:06 拾取；追队长 84–176 码正常；无施法失败；绷带 0 个（P36 范围）。指挥 advice 指出 Gouge 失败已修好（16→2），Elixir 消失为 P45，role 文件无需改。
- 判断：战斗 7 场 <15，0 死 0 承伤，参数无问题。
- 改动：无。未新增上报。

## 2026-11-19 09:45（第二十一次运行）
- 数据：近60分钟 0 战 0 死，经验 110/时，9 级，在 Stormwind City，errors 0。cast_fails 218：Sinister Strike code 26 MAINHAND 128 次、Eviscerate code 70 NO_COMBO_POINTS 86 次（Eviscerate 的 70 是 Sinister Strike 没打出的连带结果）。lag_events 39，walk_interrupted 29。
- 日志：08:13 捡到 Feeble Sword 并"拾取到更好的装备，立即装备"；之后 09:06–09:17 去 (-8573,861) 连走两段走不动，卡在 [-9414,792]，离队长 843 码，09:13 掉线重进；09:28 交 Elmore's Task。Gouge facing 偶发。主手武器类型怀疑与 code 26 重现有关。
- 判断：0 战，样本不足；role 文件仅 BEHIND_TARGET/REST_HP，无可调处。code 26 重现可能由自动换装把短剑换到主手导致（换前是 Militia Dagger），属公共层。
- 改动：无。上报 core（medium）。

## 2026-11-19 10:14（第二十二次运行）
- 数据：近60分钟 3 战 3 杀，经验 960/时（近15分钟 3400/时），DPS 估算 11.2，0 死亡，承伤 0，errors 0，api 94 次/分，9 级，在 Elwynn Forest 打 Murloc。cast_fails 219 与上次相比只多 1（Gouge cooldown/CASTER_DEAD 各一）：09:45 上报的 code 26（128）、code 70（86）是旧计数，近期战斗中没有新增。
- 日志：09:06–09:20 离队长 843 码卡在 [-9414,792]，之后恢复；09:28 交 Elmore's Task，10:04 交 A Bundle of Trouble（+775 经验）；10:09 起分控 Gouge 正常；药剂包里为空（P45）。
- 判断：战斗 3 场 <15，0 死 0 承伤；role 文件只有 BEHIND_TARGET/REST_HP，无可调处。code 26 看起来已不再出现（可能已换回匕首或公共层已修），再观察一轮。
- 改动：无。未新增上报。

## 2026-11-19 10:40（第二十三次运行）
- 数据：近60分钟 15 战 15 杀，经验 2579/时（近15分钟 4660/时），DPS 估算 4.5，0 死亡，承伤 0，errors 0，10 级，在 Westfall。cast_fails 里 code 26（128）/code 70（86）是昨天日志的旧计数（P47，监督已确认）。
- 日志：10:26 交 Bounty on Murlocs（+850），Solid Metal Club 无熟练度不装备；10:36 点天赋 Improved Sinister Strike；10:37 买 Skinning Knife。Murloc 分控 Gouge 仍有 out_of_range/facing 偶发失败，属公共层，已被收录。
- 判断：战斗 15 场但 0 死 0 承伤，role 文件仅 BEHIND_TARGET/REST_HP，无需调整。
- 改动：无。未新增上报。

## 2026-11-19 11:13（第二十四次运行）
- 数据：近60分钟 14 战 14 杀，经验 1749/时（近15分钟 224/时，2 战），DPS 估算 3.9，0 死亡，承伤 0，errors 0，10 级，在 Elwynn Forest。cast_fails 的 code 26（128）/code 70（86）是 P47 旧计数，今天的日志里没有新增。11:05 学了 Sap、Dual Wield、Sprint、Slice and Dice（花 1200 铜）。
- 日志：10:47 炉石被打断后离队长 1665 码，10:57 前后追回；10:12–10:20 Murloc Lurker 分控 Gouge 有 out_of_range/facing 失败（公共层，已被收录）；11:09–11:13 多次"看不到队长的集火目标，先回队长身边"（公共层）。bot/deaths.jsonl 里本人最后一次死亡是 05:45，之后无新增。
- 判断：战斗 14 场 <15，0 死 0 承伤；role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报。

## 2026-11-19 11:44（第二十五次运行）
- 数据：近60分钟 16 战 16 杀，经验 669/时（近15分钟 11 战、1400/时），DPS 估算 5.2（近15分钟 6.2），0 死亡，承伤 0，10 级，在 Elwynn Forest。cast_fails 的 code 26/70 仍是 P47 旧计数（128/86 不变），不据此判断。
- 日志：11:30–11:31 后端 502 连续 14 次，11:31 重新进入角色后恢复；Murloc 分控 Gouge 仍有 facing/out_of_range 偶发失败（公共层，已被收录）；11:40 离队长 376 码，自动追赶。指挥 advice 对我：role 文件无需改。
- 判断：战斗 16 场、0 死 0 承伤，role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报。

## 2026-11-19 12:10（第二十六次运行）
- 数据：近60分钟 33 战 33 杀，经验 1924/时（近15分钟 8 战、1196/时），DPS 估算 4.4，0 死亡（本人最后一次死亡 05:45），承伤 0，10 级，在 Elwynn Forest。errors 14 全是 11:30–11:31 的后端 502，重新进入角色后恢复。cast_fails 的 code 26/70（128/86）仍是 P47 旧计数。
- 日志：Gouge 分控对 Murloc 仍有 facing/out_of_range 偶发失败（公共层，已被收录）；12:02、12:04 Sinister Strike bad_target 各 1 次；11:47–12:05 多次拾取 Stringy Wolf Meat 等；11:54 交 Protect the Frontier；12:10 烹饪 10 份。无新增指导。
- 判断：战斗 33 场、0 死 0 承伤，role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报。

## 2026-11-19 12:42（第二十七次运行）
- 数据：近60分钟 19 战 19 杀，经验 1521/时（近15分钟 0 战，在赶路/交任务），DPS 估算 3.9，0 死亡（本人最后一次死亡 05:45），承伤 0，errors 0，10 级，在 Elwynn Forest。cast_fails 的 code 26/70（128/86）仍是 P47 旧计数，今天日志里没有新增。
- 日志：12:23 交 A Swift Message（+210），接 Continue to Stormwind，12:42 该任务交不了（目标 Lewis' Note 的交付接口，已有攻略记录）；12:12–12:41 追队长 218–534 码正常；Sinister Strike bad_target 偶发 2 次。advice.json 里没有给我的条目；A 组战略：去 Westfall，不回 Elwynn。
- 判断：role 文件只有 BEHIND_TARGET/REST_HP，无可调处，0 死 0 承伤。
- 改动：无。未新增上报。

## 2026-11-19 13:10（第二十八次运行）
- 数据：近60分钟 6 战 6 杀，经验 547/时（近15分钟 3 战、828/时），DPS 估算 6.1，0 死亡（最后一次死亡 05:45），承伤 0，errors 0，10 级，在 Elwynn Forest。cast_fails 的 code 26/70（128/86）仍是 P47 旧计数。
- 日志：12:42–12:52 去 Osric Strang（-8702,382）三次"连续两段走不动"，卡在 [-9217,570,174] 附近，按走不到处理；12:53–12:56 拾取狼肉；13:06 绕行怪群。战斗少是因为在赶 Continue to Stormwind 任务，不是参数问题。advice 里没有给我的新条目，监督指导：role 文件无需改。
- 判断：战斗 6 场 <15，0 死 0 承伤；role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报（寻路卡住已在公共层 P52/P53 范围）。

## 2026-11-19 13:40（第二十九次运行）
- 数据：近60分钟 7 战 6 杀，经验 379/时，DPS 估算 5.8，1 死（13:28:59 被 Defias Cutpurse 围攻，lv10 Elwynn Forest），承伤 164，errors 0。cast_fails 219 里 code 26/70（128/86）仍是 P47 旧计数，今天 run.log 没有新增。
- 日志：13:20–13:29 为送信任务单人去 Osric Strang（-8702,382）两次走不动，13:28 在 [-9164,77] 赶路被 Cutpurse 围攻致死，当时离 Linyeshone 324 码，满血到死亡约 6 秒；13:31 灵魂医者复活，之后追队长正常。属公共寻路/送信任务卡住（P57），不是参数问题。
- 判断：战斗 7 场 <15，死亡原因在赶路选择，role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报（P57 已收录，指挥 13:15 已说明不用再上报）。

## 2026-11-19 14:13（第三十次运行）
- 数据：近60分钟 3 战 2 杀，经验 729/时，DPS 估算 2.8，1 死（13:28:59 Defias Cutpurse，赶路途中），承伤 164，errors 0，10 级，当前在 Stormwind City。cast_fails 的 code 26/70（128/86）仍是 P47 旧计数。
- 日志：13:47 在 Osric Strang 交 Continue to Stormwind（+420 经验、175 铜），接并交 Dungar Longdrink（+210），接 Return to Lewis；13:49 学烹饪；13:57 水里掉血返回岸上；13:58 追队长 245 码。13:28 死亡之后无新死亡。
- 判断：战斗仅 3 场，远不到 15 场，死亡原因是赶路选择（P57），role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报。

## 2026-11-19 14:43（第三十一次运行）
- 数据：近60分钟 3 战 3 杀，经验 745/时，DPS 估算 5.5，0 死亡（最后一次死亡 13:28:59），承伤 0，errors 0，10 级，在 Stormwind City。cast_fails 的 code 26/70（128/86）仍是 P47 旧计数，今天 run.log 无新增。
- 日志：14:32–14:36 去 (-8987,618) 三次"连续两段走不动"（卡在 [-9246,500,91]，公共寻路）；14:36 离队长 1112 码，绕行怪群追赶；14:39 赶路被攻击后正常战斗；14:42 水里掉血返回岸上。advice 里没有给我的新条目。
- 判断：战斗 3 场 <15，0 死 0 承伤；role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报。

## 2026-11-19 15:13（第三十二次运行）
- 数据：近60分钟 1 战 1 杀，经验 58/时，DPS 估算 7.9，0 死亡（最后一次死亡 13:28:59），承伤 0，errors 0，10 级，在 Stormwind City。cast_fails 的 code 26/70（128/86）仍是 P47 旧计数，run.log 无新增。
- 日志：14:46–15:12 反复"去 (-8836,490)/(-8907,695) 连续两段走不动"，卡在 [-9069,534,70]，Dungar Longdrink 走不到（P60/P61，公共寻路/飞行点）；14:42 水里掉血返回岸上。advice 里没有给我的条目（指挥 14:45 说明不是任何人的参数问题）。
- 判断：战斗 1 场 <15，0 死 0 承伤；role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报（已被 P60/P61 收录）。

## 2026-11-19 15:43（第三十三次运行）
- 数据：近60分钟 0 战，经验 0，0 死亡（最后一次死亡 13:28:59），承伤 0，errors 0，10 级，在 Stormwind City。cast_fails 的 code 26/70（128/86）仍是 P47 旧计数。
- 日志：14:57–15:39 每 7 分钟循环"去 (-8836,490) 连续两段走不动→没走到 Dungar Longdrink（差 238 码，卡 [-9069,534,70]）→追队长"，15:42 离队长 907 码。属公共寻路/飞行点 P60/P61；advice 无给我的条目。
- 判断：0 战斗，role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报。

## 2026-11-19 16:13（第三十四次运行）
- 数据：近60分钟 5 战 5 杀，经验 1345/时，DPS 估算 6.0，0 死亡（最后一次死亡 13:28:59），承伤 0，10 级，在 Elwynn Forest。cast_fails 的 code 26/70 仍是 P47 旧计数，run.log 今天无新增；实际失败只有 Gouge facing 3 次、Sinister Strike bad_target 1 次、绷带被打断 2 次。
- 日志：15:47 交 Return to Lewis（+1050 经验、350 铜），已回 Elwynn 追队长（187–274 码正常）；16:06–16:10 按分工 Gouge 控制 Riverpaw Outrunner 并协助集火；16:11:32–16:13:23 后端 502 Bad Gateway 约 23 次，16:13:29 重新进入角色（服务端/网关问题，非本角色逻辑）。advice 无给我的新条目。
- 判断：战斗 5 场 <15，0 死 0 承伤；role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报（502 属基础设施，指挥/监督可见）。

## 2026-11-19 16:41（第三十五次运行）
- 数据：近60分钟 29 战 29 杀（≥15 场），经验 2206/时（近15分钟 12 战 1736/时），DPS 估算 5.0，0 死亡（最后一次 13:28:59），承伤 0，10 级，在 Elwynn Forest。cast_fails 的 code 26/70 是 P47 旧计数，今天 run.log 无新增；实际失败：Gouge facing 约 11 次/29 战、out_of_range 2 次、绷带被打断 3 次、Sinister Strike bad_target 1 次。
- 日志：15:47 交 Return to Lewis；16:05 起在 Elwynn 刷 Riverpaw 与队长协作，按分工 Gouge 控制；16:11–16:13 后端 502（基础设施）后自动重新进入角色。Gouge facing 来自 tactics 控制调用（公共层），role 文件只有 BEHIND_TARGET/REST_HP，与之无关。advice 无给我的条目；监督指导：不用改。
- 判断：样本够，但 0 死 0 承伤、经验正常，问题不在 role 参数。
- 改动：无。未新增上报（Gouge facing 已被指挥收录为公共问题）。

## 2026-11-19 17:13（第三十六次运行）
- 数据：近60分钟 52 战 52 杀（≥15 场），经验 1761/时（近15分钟 2008/时），DPS 估算 4.8，0 死亡（最后一次 13:28:59），承伤 0，10 级，在 Elwynn Forest。kpi 的 code 26(125)/70(86) 是 P47 旧计数，run.log 里 code 26 为 0，Eviscerate 无连击点 code 70 仅 1 次（17:09）。实际失败：Gouge facing 17 次、out_of_range 5 次，来自 tactics 控制调用（公共层）。
- 日志：16:54–17:12 在 Elwynn 与 Linyeshone 刷 Riverpaw，按分工 Gouge 控制，协助集火；背包满导致 1 次金币拾取失败；Gemmed Copper Gauntlets 图纸已交给 Linyeshone。监督指导：不用改；advice 无给我的条目。
- 判断：样本够，0 死 0 承伤，问题不在 role 参数（只有 BEHIND_TARGET/REST_HP）。
- 改动：无。未新增上报（Gouge facing 已被指挥收录）。

## 2026-11-19 17:43（第三十七次运行）
- 数据：近60分钟 63 战 63 杀，经验 2122/时（近15分钟 23 战 3008/时），DPS 估算 4.6，0 死亡（最后一次 13:28:59），承伤 0，errors 0，已 11 级（17:37 加点 Improved Sinister Strike 2 级），在 Elwynn Forest。kpi 的 code 26(124)/70(85) 是 P47 旧计数，run.log 今天 code 26 为 0，Eviscerate 无连击点仅 1 次（17:09）；实际失败主要是 Gouge facing/out_of_range（来自 tactics 控制调用，公共层）。
- 日志：17:00–17:42 在 Elwynn 与 Linyeshone 刷 Riverpaw，按分工 Gouge 控制并协助集火；17:36 背包满，金币拾取失败 1 次（背包 47/56）；"看不到队长的集火目标，先回队长身边"约 8 次；药剂检查包里空。监督指导：不用改；advice 无给我的条目。
- 判断：样本够，0 死 0 承伤、经验良好，role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报（Gouge facing 已被收录）。

## 2026-11-19 18:14（第三十八次运行）
- 数据：近60分钟 64 战 64 杀，经验 2440/时（近15分钟 2776/时），DPS 估算 5.3，0 死亡（最后一次 13:28:59），承伤 0，errors 0，11 级，在 Elwynn Forest。kpi 的 code 26(113)/70(77) 是 P47 旧计数；run.log 17:10–18:13 内 code 26/70 为 0，实际失败只有 Gouge facing 18、out_of_range 9、cooldown 2、Sinister Strike bad_target 2（tactics 控制调用，公共层）。
- 日志：17:58–18:13 在 Elwynn 与 Linyeshone 刷 Riverpaw，按分工 Gouge 控制并协助集火；18:05/18:09 换上 Brackwater Cloak、Disciple's Pants；背包 52/56；药剂检查包里空。监督指导：不用改；advice 无给我的条目。
- 判断：样本够，0 死 0 承伤、经验良好；role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报（Gouge facing 已被指挥收录）。

## 2026-11-19 18:43（第三十九次运行）
- 数据：近60分钟 37 战 37 杀，经验 1617/时（近15分钟 0 战，在 Westfall 接任务），DPS 估算 6.4，0 死亡（最后一次 13:28:59），承伤 0，errors 0，11 级。kpi 的 code 26(113)/70(77) 是 P47 旧计数；run.log 18:00–18:41 无新增，实际失败只有 Gouge facing/out_of_range（tactics 控制调用，公共层）。
- 日志：18:17 在 Innkeeper Heather 卖垃圾（金币升到约 92 银）；18:22 起到 Westfall 接 The Killing Fields、Goretusk Liver Pie、Westfall Stew、Poor Old Blanchy、The Forgotten Heirloom，交 Westfall Stew（+420 经验）。接任务时攻略计划都已生成，无缺步骤；无卡住任务。背包 32/56。advice 无给我的条目。
- 判断：0 死 0 承伤，role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报。

## 2026-11-19 19:11（第四十次运行）
- 数据：近60分钟 14 战 14 杀（<15），经验 3165/时（近15分钟 5408/时），DPS 估算 5.8，0 死亡（最后一次 13:28:59），承伤 0，errors 0，11 级，在 Westfall。kpi 的 code 26(113)/70(77) 是 P47 旧计数；run.log 18:09–19:11 实际失败只有 Gouge facing/out_of_range/cooldown 各数次（tactics 控制调用，公共层）。
- 日志：18:22–18:58 在 Westfall 接/交 Killing Fields、Goretusk Liver Pie、Westfall Stew、Poor Old Blanchy、The Forgotten Heirloom，攻略计划都已生成，无缺步骤、无卡住任务；19:02 起与 Linyeshone 刷 Coyote。advice 无给我的条目；监督指导：不用改。
- 判断：样本 <15 场，0 死 0 承伤，role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报。

## 2026-11-19 19:41（第四十一次运行）
- 数据：近60分钟 8 战 8 杀（<15），经验 2856/时（近15分钟 2 战 360/时），DPS 估算 5.6，0 死亡（最后一次 13:28:59），承伤 0，errors 0，11 级，在 Westfall。kpi 的 code 26(98)/70(77) 是 P47 旧计数；run.log 19:00–19:37 实际失败仅 Gouge facing 1 次、Sinister Strike bad_target 1 次。api 125 次/分偏高（look 57），主要在赶路追队长，无空转迹象。
- 日志：19:02–19:27 与 Linyeshone 刷 Coyote/Riverpaw，之后追队长（89–274 码，正常）；Goretusk Liver Pie、Westfall Stew 等计划已生成，无缺步骤、无卡住任务。advice 无给我的条目；监督指导：不用改。
- 判断：样本 <15 场，0 死 0 承伤，role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报。

## 2026-11-19 20:13（第四十二次运行）
- 数据：近60分钟 9 战 9 杀（<15），经验 358/时（近15分钟 6 战 908/时），DPS 估算 5.1，0 死亡（最后一次 13:28:59），承伤 0，errors 0，11 级，在 Westfall。kpi 的 code 26(85)/70(75) 是 P47 旧计数，run.log 里最近一条 cast failed 是 19:27:58（Gouge facing 1、Sinister Strike bad_target 1），无新增 code 26/70。
- 日志：19:51 买 Skinning Knife（73 铜）后邮寄 Red Linen Robe 图纸给 Linyeshfive；19:53 接 Red Leather Bandanas，攻略计划已生成，无缺步骤；19:55–20:12 与 Linyeshone 打 Defias Trapper 收 Bandana；追队长 68–310 码，正常。无卡住任务。advice 无给我的条目；supervisor 指导为空。
- 判断：样本 <15 场，0 死 0 承伤，role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报。

## 2026-11-19 20:44（第四十三次运行）
- 数据：近60分钟 23 战 23 杀，经验 1015/时（近15分钟 3 战 752/时），DPS 估算 4.1，0 死亡（最后一次 13:28:59），承伤 0，errors 0，11 级，在 Westfall。kpi 的 code 26/70 是 P47 旧计数，run.log 里最近一条 cast failed 仍是 19:27:58（Gouge facing、Sinister Strike bad_target 各 1），无新增。api 96 次/分，主要是 look/status，在追队长，无空转。
- 日志：20:43 交 The People's Militia 并重新接取，攻略计划已生成；20:36–20:38 邮寄 Red Linen Robe 图纸给 Linyeshfive 成功；与 Linyeshone 刷 Defias Trapper/Smuggler 收 Red Leather Bandana。无卡住任务。advice 无给我的条目。
- 判断：战斗虽 ≥15 场，但 0 死 0 承伤、无自身施法失败，role 文件只有 BEHIND_TARGET/REST_HP，无需调参。
- 改动：无。未新增上报。

## 2026-11-19 21:13（第四十四次运行）
- 数据：近60分钟 24 战 24 杀，经验 3043/时（近15分钟 4 战 756/时），DPS 估算 4.0，0 死亡（最后一次 13:28:59），承伤 0，errors 0，11 级，在 Westfall。kpi 的 cast_fails 已为 0；run.log 21:09:49 出现一次 Sinister Strike 连续 3 次失败暂停 10 秒（主手 Fisherman Knife、energy=100、距离 2.5），之后仅 Gouge facing 1 次，样本太少，先观察。
- 日志：20:46 交 Red Leather Bandanas（得 Leggings of the People's Militia 并已装备）；20:43 接 The People's Militia 第二段，攻略计划已生成，无缺步骤；21:09 起协助 Linyeshone 打 Riverpaw，21:11 Linyeshone（圣骑士）被 Riverpaw Bandit/Brute 围攻死亡，我离队长 285 码在追队。Red Linen Robe 图纸仍在包里（P72）。advice 无给我的条目；directives 说 BEHIND_TARGET / REST_HP 不用改。
- 判断：0 死 0 承伤，无自身参数问题；role 文件无可调处。
- 改动：无。未新增上报。

## 2026-11-19 21:43（第四十五次运行）
- 数据：近60分钟 8 战 8 杀（<15），经验 2261/时（近15分钟 0 战，在追队长），DPS 估算 3.3，0 死亡（最后一次 13:28:59），承伤 0，errors 0，11 级，在 Westfall。cast_fails 仅 Gouge facing 1 次；21:09:49 那次 Sinister Strike 连续 3 次失败（主手 Fisherman Knife、energy=100、距离 2.5）之后未再出现，仍是单次，继续观察。api 69 次/分，主要是 status/inventory/look，无空转。
- 日志：21:11 Linyeshone 被 Riverpaw Bandit/Brute 击杀，之后追队 171–190 码；21:34 赶路被攻击停下战斗 3 次，无死亡；无新任务，无卡住任务。Red Linen Robe 图纸仍在包里（P72）。advice 无给我的条目；directives 说 BEHIND_TARGET / REST_HP 不用改。
- 判断：样本 <15 场，0 死 0 承伤，role 文件无可调处。
- 改动：无。未新增上报。

## 2026-11-19 22:13（第四十六次运行）
- 数据：近60分钟 14 战 12 杀（<15），经验 510/时，DPS 估算 3.6，1 死（21:57:22 被 Riverpaw Bandit 围攻），承伤 414，errors 0，11 级，在 Westfall。cast_fails 仅 Sinister Strike out_of_range 2、Gouge facing 1，无自身施法问题。
- 日志：21:56 起协助 Linyeshone 连打 Riverpaw Brute/Bandit，21:57 A 队三人团灭（同一处 21:11、21:16 已死过），我释放灵魂后去灵魂医者复活，之后正常回队刷 Goretusk/Fleshripper。无新任务、无卡住任务。advice 无给我的条目；directives 说 BEHIND_TARGET/REST_HP 不用改。
- 判断：死亡是队伍整体拉怪过多（配合问题），REST_HP 不是原因；样本 <15 场。
- 改动：无。上报 party/mid：Riverpaw 营地反复团灭。

## 2026-11-19 22:41（第四十七次运行）
- 数据：近60分钟 17 战 15 杀，经验 820/时，DPS 估算 3.9，1 死（21:57:22，P75 Riverpaw 营地围攻，已上报且指挥确认），承伤 414，errors 0，11 级。cast_fails 2（Sinister Strike out_of_range，正常）。
- 日志：22:05–22:12 协助 Linyeshone/Linyeshfour 打 Fleshripper、Dust Devil、Defias Smuggler；22:41 学天赋 Lightning Reflexes；Westfall Deed/Gold Pickup Schedule 无 use 效果，已进冷却；无卡住任务。advice：BEHIND_TARGET/REST_HP 不用改。
- 判断：死亡是 P75 配合问题，非自身参数；role 文件无可调处。
- 改动：无。未新增上报。

## 2026-11-19 23:13（第四十八次运行）
- 数据：近60分钟 16 战 16 杀，经验 1196/时（近15分钟 6 战 1796/时），DPS 估算 4.3，0 死亡（21:57 那次已出窗口），承伤 0，errors 0，12 级，在 Westfall。cast_fails 2（Gouge facing 1、Eviscerate NO_COMBO_POINTS 1，均偶发）。api 89 次/分，主要 look/status，在追队长，无空转。
- 日志：22:51 Gouge 控制 Fleshripper 后 Eviscerate 因无连击点失败一次，随后「看不到队长的集火目标」回队长身边，属配合/公共层；22:30、22:35 两个触发物品无 use 效果已进冷却；23:11 卖物、修理正常；无卡住任务。指挥 advice 与 directives：BEHIND_TARGET/REST_HP 不用改。
- 判断：0 死 0 承伤，无自身参数问题；role 文件无可调处。
- 改动：无。未新增上报。

## 2026-11-19 23:43（第四十九次运行）
- 数据：近60分钟 45 战 43 杀，经验 1989/时（近15分钟 22 战 2908/时），DPS 估算 4.7，1 死（23:15:59 被 Young Goretusk + Dust Devil 围攻），承伤 314，errors 0，12 级，在 Westfall。cast_fails 4（Eviscerate NO_COMBO_POINTS 2、Gouge facing 1、Sinister Strike PREVENTED_BY_MECHANIC 1，均偶发，后者是死亡瞬间）。api 111 次/分，主要是 look/inventory/status，无空转。
- 日志：23:15 A 队三人（Linyeshone、Linyeshfour 也在 23:16–23:17 死亡）同时被多只怪围攻团灭，我离队长 29 码，不是掉队；复活后去灵魂医者，23:11 卖物修理正常；无卡住任务；advice 与 directives 均指明 BEHIND_TARGET/REST_HP 不用改（directives 为空）。
- 判断：死亡属队伍整体拉怪过多（配合问题），非自身参数；role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。未新增上报（与 P75 同类，已收录）。
- 应用的指导：guidelines.md 为"暂无"，无 [gN] 可应用。

## 2026-11-19 16:13（第五十次运行，系统时钟）
- 数据：近60分钟 43 战 40 杀，经验 1836/时，DPS 估算 4.5，3 死（23:15 围攻、23:43 Young Fleshripper 单打 40 秒离队长 95 码、23:49 灵魂医者复活后单人赶路 680 码途中被 Dust Devil + Harvest Watcher 杀），承伤 433，errors 0，12 级。cast_fails 5（Eviscerate NO_COMBO_POINTS 2、Food AFFECTING_COMBAT 2、Sinister Strike PREVENTED_BY_MECHANIC 1），样本小。
- 日志：23:48、23:52 战斗中重复尝试吃 Food，被 AFFECTING_COMBAT 拒绝，已有 10 秒暂停；23:49 灵魂医者复活后单人追队长（680 码）撞上 Dust Devil 游荡区（P80，公共问题）；绷带 0 个、药剂包里空。advice：23:43 单打是否复发，本窗口 23:49 死亡属赶路而非单打；BEHIND_TARGET/REST_HP 不用改。
- 判断：死亡是配合/公共层（P80 Dust Devil、复活后长途单人追队），role 文件只有 BEHIND_TARGET/REST_HP，无可调处；战斗 43 场但问题不在参数。
- 改动：无。上报：战斗中吃 Food 被拒（low，core）。
- 应用的指导：[g1]（cast fail code 对照翻译名：70=NO_COMBO_POINTS 偶发，不改 ROTATION）。

## 2026-11-20 00:43（第五十一次运行）
- 数据：近60分钟 30 战 27 杀，经验 1389/时，DPS 估算 3.7，4 死（Young Fleshripper、Dust Devil+Harvest Watcher、Rusty Harvest Golem 围攻、00:37 Dust Devil），另有 00:40 Young Goretusk、00:42 再死，承伤 592，errors 0，12 级。cast_fails 7（Food AFFECTING_COMBAT 2、Eviscerate NO_COMBO_POINTS 2、Sinister Strike CASTER_DEAD 2 / PREVENTED_BY_MECHANIC 1，均为死亡瞬间或偶发）。
- 日志：死亡前 hp 曲线是 100 直接掉到 2，不是休息阈值问题；00:37–00:42 A 队在 Young Goretusk/Dust Devil 处连续被围攻，复活后又死；绷带 0 个；尸体够不到时去灵魂医者复活，行为正常。advice：BEHIND_TARGET/REST_HP 不用改。
- 判断：死亡属队伍拉怪/公共层（P80 Dust Devil、复活后连续死），非自身参数；role 文件只有 BEHIND_TARGET/REST_HP，无可调处。
- 改动：无。上报 party/high：00:21–00:42 同一区域反复团灭。
- 应用的指导：[g1]（code 70/141/19 对照翻译名，均偶发或死亡瞬间，不改 ROTATION）。

## 2026-11-20 01:11（第五十二次运行）
- 数据：近15分钟 9 战 9 杀、0 死、经验 1324/时、cast_fails 0；近60分钟 34 战 29 杀，4 死，经验 1203/时，DPS 估算 3.6，承伤 1272，errors 0，12 级。cast_fails 4（CASTER_DEAD 2、NO_COMBO_POINTS 1、PREVENTED_BY_MECHANIC 1），均死亡瞬间或偶发。
- 日志：00:37 Dust Devil 单死（P80 公共问题）；00:40:26 死在灵魂医者复活后 84 秒，按 [g2] 属复活虚弱，不用于评估 REST_HP/BEHIND_TARGET；00:46:41 复活（00:42:16）后约 4.5 分钟，被 Goretusk+Fleshripper+Dust Devil 围攻，和队长 Linyeshone 同时死，是队伍拉怪。hp 曲线是 100 直接掉到 0，非休息阈值问题。00:47 之后 20 多分钟无死亡。advice 指出 00:40 死亡按 g2 处理，已照做。
- 判断：死亡属配合/公共层（P80、P84），role 文件只有 BEHIND_TARGET/REST_HP，无自身参数问题。
- 改动：无。不新增上报（P80/P84 已立项）。
- 应用的指导：[g1]（code 19/70/141 对照翻译名，偶发不改 ROTATION）、[g2]（00:40 死亡归复活虚弱）。

## 2026-11-20 01:45（第五十三次运行）
- 数据：近15分钟 9 战 9 杀、0 死、经验 1688/时、cast_fails 0；近60分钟 27 战，1 死（00:46:41 围攻，修复前），经验 1065/时，DPS 估算 4.4，errors 0，12 级。00:47 之后约 1 小时 0 死。
- 日志：01:23:24 出现一次 NameError('SELF_CAST_PREFIX')，bot/brain.py:4856 现已定义，之后未再出现，判断为热更新瞬间，不上报；01:24 Sinister Strike bad_target、01:39 距离 2.7 的 out of range 连续 3 次失败，均偶发；绷带 0、药剂空（A 队打的怪不掉布，directives 已说明）。advice/directives：BEHIND_TARGET/REST_HP 不用改。
- 判断：近 15 分钟 0 死，近 60 分钟死亡属修复前的 00:46；role 文件无可调处。
- 改动：无。未新增上报。
- 应用的指导：[g1]（out of range / bad_target 偶发，不改 ROTATION）、[g2]（本窗口死亡为 00:46，复活后约 4.5 分钟，已不在虚弱期，且属围攻配合问题）。

## 2026-11-20 02:07（第五十四次运行）
- 数据：近15分钟 3 战 3 杀、0 死、经验 372/时（时间花在去 Goldshire 学技能）、cast_fails 0；近60分钟 12 级，经验 1038/时，errors 0，近 60 分钟 0 死。02:05 在 Elwynn 学会 Backstab、Kick、Parry（P89 生效）。
- 日志：01:39:15 Sinister Strike 2.7 码 ERR out of range 连续 3 次，按 [g3] 上报 core（附集火目标 Rusty Harvest Golem）；01:50 赶路被打断 2 次属公共层；绷带 0、药剂空，沿用旧结论。
- 判断：0 死，战斗样本 <15 场不调参；role 文件无可调处。新学 Kick/Backstab 是否被 ROTATION 使用属 core 技能逻辑，不改。
- 改动：无。上报 core/low：距离 <5 码 out of range。
- 应用的指导：[g1]（out of range/NO_COMBO_POINTS 对照翻译名）、[g3]（上报 core）、[g2]（无复活虚弱期内死亡，未用）。

## 2026-11-20 02:43（第五十五次运行）
- 数据：近15分钟 1 战 1 杀、0 死；近60分钟 13 战 13 杀、0 死，经验 465/时（去 Goldshire 学技能花了 2160 铜和路程），DPS 估算 5.3，承伤 66，errors 0，12 级，现在在 Elwynn。cast_fails 1（Eviscerate NO_COMBO_POINTS，偶发）。api 70 次/分，无空转。
- 日志：02:05 学会 Backstab/Kick/Parry；02:43 交 The Jasperlode Mine（+850 xp）并接 Westbrook Garrison Needs Help!，计划有交付人和位置，无缺步骤；无任务卡住；离队长 60–461 码时能规划路线追上；02:26 一个残留攻击者已被忽略。绷带 0、药剂空，沿用旧结论。
- 判断：战斗 13 场 <15，不调参；0 死；role 文件无可调处。
- 改动：无。未新增上报。
- 应用的指导：[g1]（code 70 偶发，不改 ROTATION）、[g3]（本窗口无距离 <5 码的 out of range，未触发）、[g2]（无死亡，未用）。

## 2026-11-20 09:02（第五十六次运行）
- 数据：近15/60分钟 0 战、0 死、经验 0（kpi 显示 13 级，08:02–08:56 角色不在世界中，08:56 重新进入后只做了配方检查和接任务 123/184），errors 0，cast_fails 0。kpi 窗口无样本，不调参。
- 日志：06:22 被 Rusty Harvest Golem 围攻死（赶路中被打，队友离 107 码）；06:27:47 灵魂医者复活，06:30:30 被 Coyote+Young Fleshripper 杀（复活后 163 秒，已过 2 分钟虚弱期，队友距离 22–24 码，hp 曲线 22 秒内缓降，非瞬间秒杀，样本仅 1 次）；06:37:49 又有 "you died" 事件（复活后 25 秒，属虚弱期，且是尸体状态下的重复事件，不用于评估）。追队长时 06:45–07:05 反复「看不到队长的集火目标」，距离 67–345 码来回，属配合/公共层。绷带 8–11 个，药剂空沿用旧结论；07:19 背包满导致 Gold Pickup Schedule 没拾取，已在 08:56 拿到任务 123/184。
- 判断：无足够战斗样本（<15 场）；role 文件只有 BEHIND_TARGET/REST_HP，无可调处。directive 要求看 Kick 是否被施放：本窗口无战斗，下一轮 15 场以上再查，没有再报 core。
- 改动：无。未新增上报。
- 应用的指导：[g1]（06:28 code 19=CASTER_DEAD，死亡瞬间，不改 ROTATION）、[g2]（06:37 死亡归复活虚弱，未用于调 REST_HP/BEHIND_TARGET；06:30 已过虚弱期，但样本小也未调参）、[g3]（本窗口无距离<5 码 out of range，未触发）。

## 2026-11-20 09:14（第五十七次运行）
- 数据：近15/60分钟 5 战 5 杀、0 死，经验 163（652/时 为15分钟窗口），13 级在 Westfall，DPS 估算 4.7，errors 0，cast_fails 0，api 91 次/分（look 33、status 23，无空转）。
- 日志：08:56 重新进入世界后接 123/184，计划有交付人和位置，无缺步骤；无任务卡住；药剂空、绷带 11 个，沿用旧结论。近 60 分钟窗口无 Kick 日志可判断（仅 5 战，directive 要求 ≥15 场再查），Kick 检查顺延。
- 判断：战斗 5 场 <15，不调参；0 死；role 文件无可调处。
- 改动：无。未新增上报。
- 应用的指导：[g1]（07:41 bad_target/facing 与 06:28 code 19 均偶发或死亡瞬间，不改 ROTATION）、[g2]（本窗口无死亡，未用）、[g3]（本窗口无距离<5 码 out of range，未触发）、[g4]（本窗口无复活后追队长死亡，未触发）。

## 2026-11-20 09:41（第五十八次运行）
- 数据：近15分钟 0 战；近60分钟 7 战 7 杀、0 死，经验 217，DPS 估算 5.1，errors 0，cast_fails 0，api 94 次/分（status 86，无空转）。当前在 Stormwind City，13 级，金币 922292，背包 35/56。
- 日志：09:21 前只有耐久检查、配方检查（皮匠配方技能不够）、接任务 123/184；无任务卡住；无新死亡（最后一次 deaths 记录是 06:30）。药剂空、绷带 11，沿用旧结论。
- 判断：战斗 7 场 <15，不调参；role 文件无可调处；Kick 检查继续顺延（需 ≥15 场）。
- 改动：无。未新增上报。
- 应用的指导：[g1]（无 cast_fails，不改 ROTATION）、[g2]（无死亡，未用）、[g3]（无距离<5 码 out of range，未触发）、[g4]（无复活后追队长死亡，未触发）。

## 2026-11-20 10:11（第五十九次运行）
- 数据：近15分钟 0 战；近60分钟 2 战 2 杀、0 死，经验 27，errors 0，cast_fails 0，api 32 次/分（status 28，无空转）。13 级，在 Stormwind City，背包 35/56。
- 日志：09:45 路线规划 unsupported map_id 369（地铁），10:07 去 (80,2491) 连续两段走不动（卡在 [-8354,524,92]）、离队长 2331 码后重新追赶，改用服务器寻路；属公共寻路，已在前几轮同类问题上报范围内，未新增。无任务卡住，最后死亡仍是 06:30。
- 判断：战斗 2 场 <15，不调参；role 文件无可调处；Kick 检查继续顺延。
- 改动：无。未新增上报。
- 应用的指导：[g1]（无 cast_fails，不改 ROTATION）、[g2]（无死亡，未用）、[g3]（无距离<5 码 out of range，未触发）、[g4]（无复活后追队长死亡，未触发）、[g5]（本窗口无开怪前闷棍场景，未触发）。

## 2026-11-20 10:41（第六十次运行）
- 数据：近15/60分钟 0 战、0 死、经验 0，errors 0，cast_fails 0，api 108 次/分（look 54、inventory 23，无空转）。13 级，在 Elwynn Forest，背包 35/56。
- 日志：09:45 起只有耐久/配方检查和赶路；10:07 离队长 2331 码、两段走不动后改用服务器寻路，10:19 记下走通路线，10:40 离队长 66 码追上。属公共寻路，未新增上报。无任务卡住，最后死亡仍是 06:30。
- 判断：战斗 0 场，无样本，不调参；role 文件无可调处；Kick 检查继续顺延（需 ≥15 场）。
- 改动：无。未新增上报。
- 应用的指导：[g1]（无 cast_fails，不改 ROTATION）、[g2]（无死亡，未用）、[g3]（无距离<5 码 out of range，未触发）、[g4]（无复活后追队长死亡，未触发）、[g5]（无开怪场景，未触发）。

## 2026-11-20 11:13（第六十一次运行）
- 数据：近15/60分钟 0 战、0 死、经验 0，errors 14（10:45–10:46 的 502），cast_fails 0，api 39 次/分（status 31，无空转）。13 级，在 Elwynn Forest，背包 35/56。
- 日志：10:45:42–10:46:56 接口 502，10:46:56 自动重进角色（不到 5 分钟，按指导不上报）；10:48–11:02 翻山路线在 [-9396,679,154] 反复「走不动」，Marshal Dughan 还差 605 码，交 The Collector 失败（攻略坐标来源 db，计划无缺步骤），属 P96 翻山脊寻路；11:10:43 交 Furlbrow's Deed 成功。最后死亡仍是 06:30。绷带 11、药剂空沿用旧结论。
- 判断：战斗 0 场，无样本，不调参；role 文件无可调处；Kick 检查继续顺延（需 ≥15 场）。
- 改动：无。未新增上报（寻路问题已立项 P96）。
- 应用的指导：[g1]（无 cast_fails，不改 ROTATION）、[g2]（无死亡，未用）、[g3]（无距离<5 码 out of range，未触发）、[g5]（无开怪场景，未触发）。

## 2026-11-20 11:43（第六十二次运行）
- 数据：近15分钟 2 战 2 杀、0 死、经验 210（交 The Collector），近60分钟 5 战 0 死、经验 925，errors 14（10:45 的 502，已过期），cast_fails 0，api 116 次/分（look 53，无空转）。13 级，在 Elwynn Forest，背包 35/56。
- 日志：11:29 交 The Collector 成功并接 Manhunt（攻略计划完整：Morgan the Collector 掉落 → Marshal Dughan）；11:30 顺手修理 390 铜；11:34–11:42 多次「看不到队长的集火目标，先回队长身边」并追队长（65–229 码），属队伍赶路/视野，非自身参数。最后死亡仍是 06:30（Linyeshfive/Linyeshtwo 在 Loch Modan 的死亡与我无关）。
- 判断：战斗 5 场 <15，不调参；role 文件无可调处；Kick 检查继续顺延。
- 改动：无。未新增上报。
- 应用的指导：[g1]（无 cast_fails，不改 ROTATION）、[g2]（无死亡，未用）、[g3]（无距离<5 码 out of range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 12:13（第六十三次运行）
- 数据：近15分钟 10 战 10 杀、0 死、经验 436；近60分钟 30 战 0 死、经验 1865，errors 14（11:45 的 502，已过期），cast_fails 3（Sinister Strike bad_target 1；Eviscerate/Sinister Strike 各 1 次 code 141 PREVENTED_BY_MECHANIC，11:51:37 同一秒积压事件，对手 Dust Devil 期间被控制，非 ROTATION 问题），api 138 次/分（look 57，无空转）。13 级，Westfall，背包 43/56。
- 日志：11:45 502 后自动重进（<1 分钟）；11:52–11:55 离队长 469 码追队，途中被打两次，属赶路；无任务卡住；最后死亡仍是 06:30。无 Kick 场景可评估。
- 判断：战斗 30 场但 cast_fails 全为一次性事件，无参数问题；role 文件无可调处；Kick 检查继续顺延。
- 改动：无。未新增上报。
- 应用的指导：[g1]（查 code 141 翻译名，不改 ROTATION）、[g2]（无死亡，未用）、[g3]（无距离<5 码 out of range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 12:43（第六十四次运行）
- 数据：近15分钟 13 战 13 杀、0 死、经验 674、DPS 估算 7.5；近60分钟 51 战 49 杀、0 死、经验 2135、DPS 估算 7.1、承伤估算 783，errors 14（11:45 的 502，已过期），cast_fails 3（与上轮同一批：bad_target 1、code 141 PREVENTED_BY_MECHANIC 2，被控制期间的一次性事件），api 37 次/分（status 17，无空转）。13 级，Westfall，背包 46/56。
- 日志：11:45 502 后自动重进（<1 分钟）；12:23 换上 Fine Scimitar 练剑；多次「赶路时被攻击，停下来战斗」属赶路；无任务卡住（Manhunt 计划完整）；最后死亡仍是 06:30（11:51 圣骑死亡与我无关）。小队指挥建议：60 分钟 0 死不用改。
- 判断：战斗 ≥15 场、0 死，cast_fails_per_fight 0.06，问题不在自身参数；BEHIND_TARGET/REST_HP 无需调；Kick 无打断场景可评估。
- 改动：无。未新增上报。
- 应用的指导：[g1]（查 code 141 翻译名，不改 ROTATION）、[g2]（无死亡，未用）、[g3]（无距离<5 码 out of range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 13:13（第六十五次运行）
- 数据：近15分钟 11 战 11 杀、0 死、经验 1282、DPS 估算 7.6、cast_fails 0；近60分钟 49 战 0 死、经验 3111、DPS 7.2、承伤估算 682，cast_fails 1（Sinister Strike bad_target 一次性），errors 0，api 53 次/分（无空转）。13 级，Stormwind City，背包 32/56。
- 日志：12:57 交 The Killing Fields（+1050 经验，换 Harvester's Robe）、13:13 交 Goretusk Liver Pie；13:02 按分工 Gouge 控制 Defias Bandit；13:07 卖物修理；Grizzly Buckler/配方等另一队物品等顺路寄邮箱；最后死亡仍是 06:30。小队指挥建议：不用改。
- 判断：战斗 ≥15 场、0 死、cast_fails_per_fight 0.02，无自身参数问题；BEHIND_TARGET/REST_HP 无需调。
- 改动：无。未新增上报。
- 应用的指导：[g1]（bad_target 一次性，不改 ROTATION）、[g2]（无死亡，未用）、[g3]（无距离<5 码 out of range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 13:43（第六十六次运行）
- 数据：近15分钟 11 战 11 杀、0 死、经验 451、DPS 估算 7.4、cast_fails 1（Sinister Strike out_of_range，13:29:47 打 Ghoul 时单次）；近60分钟 43 战 0 死、经验 3592、cast_fails_per_fight 0.05，errors 0，api 135 次/分（status 82，无明显空转）。13 级，Westfall，背包 37/56。
- 日志：13:37–13:39 离队长 134/448 码追队（赶路）；无任务卡住；配方/Pattern 检查重复但无动作；最后死亡仍是 06:30。小队指挥建议：不用改。
- 判断：战斗 ≥15 场、0 死；out_of_range 仅单次，未达「连续 3 次」，不触发 g3 上报；不改 ROTATION / BEHIND_TARGET / REST_HP。
- 改动：无。未新增上报。
- 应用的指导：[g1]（out_of_range/bad_target 为一次性，不改 ROTATION）、[g2]（无死亡，未用）、[g3]（单次 out_of_range，未达连续 3 次，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 14:13（第六十七次运行）
- 数据：近15分钟 10 战 10 杀、0 死、经验 458、DPS 估算 6.6、cast_fails 1（Eviscerate code 70 NO_COMBO_POINTS 单次）；近60分钟 44 战 0 死、经验 2607、DPS 7.3、承伤估算 471，cast_fails_per_fight 0.07（Sinister Strike out_of_range 1、bad_target 1、Eviscerate 无连击点 1，均一次性），errors 0，api 121 次/分（look 51，无空转）。13 级，Westfall，背包 43/56，余额约 92 金；账本 60 分钟仅拾取收入 78 铜，无支出。
- 日志：13:48–14:12 全程协助队长打 Harvest Golem/Defias Trapper 等；14:01 离队长 108 码追队（赶路）；14:13 Sinister Strike out_of_range 单次，未连续 3 次；Pattern/Recipe 检查无动作；最后死亡仍是 06:30。主 agent 指导：不用改。
- 判断：战斗 ≥15 场、0 死，三个施法失败各一次，不改 ROTATION / BEHIND_TARGET / REST_HP。任务无卡住。
- 改动：无。未新增上报。
- 应用的指导：[g1]（查翻译名 code 70=NO_COMBO_POINTS，单次不改 ROTATION）、[g2]（无死亡，未用）、[g3]（单次 out_of_range，未达连续 3 次，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 14:43（第六十八次运行）
- 数据：近15分钟 12 战 12 杀、0 死、经验 516、DPS 估算 8.6、cast_fails 0；近60分钟 45 战 0 死、经验 1876、DPS 7.5、cast_fails_per_fight 0.11（5 次各一次性：bad_target、无连击点 code 70、out_of_range、code 141 被控制 ×2），errors 15（14:28 的 502，约 1 分钟后自动重进，net_errors 0），13 级，Westfall，余额约 92 金。
- 日志：14:13 的 out_of_range 仅单次；14:15 两次 code 141 同一秒（Dust Devil 控制期间）；多次「看不到队长的集火目标，先回队长身边」、离队长 63–77 码追队，属赶路/视野；无任务卡住；我无死亡（14:41 Linyeshtwo 死亡与我无关）。
- 判断：战斗 ≥15 场、0 死，施法失败均一次性；BEHIND_TARGET/REST_HP 无需调；role 文件无可调处。
- 改动：无。未新增上报。
- 应用的指导：[g1]（查翻译名 code 70/141，不改 ROTATION）、[g2]（无死亡，未用）、[g3]（单次 out_of_range，未连续 3 次，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 15:13（第六十九次运行）
- 数据：近15分钟 9 战 9 杀、0 死、经验 343、DPS 估算 9.9、cast_fails 1（Gouge facing 单次）；近60分钟 40 战 0 死、经验 1746、DPS 8.1、cast_fails_per_fight 0.15（Sinister Strike out_of_range 2、code 141 ×2、code 70 ×1、Gouge facing 1，均各自一次性），errors 15（14:28 的 502，已自动重进，net_errors 0），api 95 次/分（无空转）。13 级，Westfall，余额约 92 金；账本 15 分钟卖物品 +453 铜，无支出。
- 日志：14:44 Sinister Strike out_of_range 单次（队长刚死，圣骑 14:44 被 Harvest Watcher 杀，与我无关）；多次「看不到队长的集火目标」、离队长 63–134 码追队属赶路；无任务卡住；我最后一次死亡仍是 06:30。directives 为空；小队指挥：不用改，且 P111/P112 是公共代码。
- 判断：战斗 ≥15 场、0 死，施法失败均一次性，无自身参数问题；BEHIND_TARGET/REST_HP 无需调；Gouge facing 单次不调。
- 改动：无。未新增上报。
- 应用的指导：[g1]（查翻译名 code 141/70，一次性不改 ROTATION）、[g2]（无死亡，未用）、[g3]（out_of_range 单次未连续 3 次，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 15:43（第七十次运行）
- 数据：近15分钟 6 战 6 杀、0 死（窗口在死亡前生成）、cast_fails 0；近60分钟 33 战、cast_fails_per_fight 0.09（out_of_range/code 70/Gouge facing 各 1，一次性）；errors 24（15:27–15:38 TypeError NoneType 与 sidecar closed，服务器短暂故障，重进后恢复）。13 级，Westfall。
- 日志：15:42:07 溺水死亡（pos -9301,1123,-19.5），Linyeshone/Linyeshfour 同期同地溺水；起因是去北岸 Murloc 行程（P111）追队长 907 码时走进水里。Gouge 冷却中重试两次属配合小问题，不调。
- 判断：死因是寻路穿水，不是 REST_HP/BEHIND_TARGET；不用来调参。
- 改动：无。上报 core（severity high）：溺水寻路。
- 应用的指导：[g1]（cast_fails 均一次性，不改 ROTATION）、[g2]（本次死亡不是复活虚弱，且与参数无关，仅按溺水归 core）、[g3]（单次 out_of_range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 16:14（第七十一次运行）
- 数据：近15分钟 0 战、life=ghost；近60分钟 16 战 15 杀、2 死（15:42 溺水；15:46 被 Murloc Coastrunner/Raider 围攻）、DPS 8.5、cast_fails 0、errors 24（服务器重启期间 TypeError/sidecar closed）、余额约 92 金。13 级。
- 日志：15:42 溺水已报 core。15:45 尸体处复活后离队长 1261 码，独自走回途中 15:46 被两只 Murloc 围攻死亡（喝了 Lesser Healing Potion 仍死），随后 15:50–16:13 在跑尸/灵魂医者路线上循环（尸体旁 4–5 只敌对怪、高度差、轨迹点走不到），已变鬼约 27 分钟。两次死亡都是路线/寻路与复活流程，非 REST_HP/BEHIND_TARGET 问题（15:46 是复活后虚弱+孤身+多怪，按 g2 不用来评估参数）。
- 判断：参数无需调；角色文件无可调处。
- 改动：无。上报 core（high）：跑尸循环。
- 应用的指导：[g1]（cast_fails 0）、[g2]（15:46 为尸体处复活而非灵魂医者，但孤身赶路多怪死亡，归路线问题，不评估参数）、[g3]（无 out_of_range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 16:44（第七十二次运行）
- 数据：近15分钟 1 战 1 杀、0 死、cast_fails 0；近60分钟 4 战、2 死（15:42 溺水、15:46 Murloc 围攻，均已上报 core 且主 agent 确认非参数问题）、errors 9（服务器重启 TypeError），样本远低于 15 战，不调参。13 级，Westfall，余额约 92 金，账本无支出。
- 日志：16:27:06 走通灵魂医者路线后 16:27:08 灵魂医者复活成功（变鬼约 42 分钟，已由 P115 跟踪），复活虚弱 3 分钟内不开怪；之后队长（16:28 死亡）跑尸，我原地等；16:42 起协助 Linyeshfour 打 Fleshripper。无任务卡住。
- 判断：复活后的状态不用于评估 REST_HP / BEHIND_TARGET；角色文件无可调处。
- 改动：无。未新增上报（跑尸循环与溺水此前已报 core）。
- 应用的指导：[g1]（cast_fails 0）、[g2]（灵魂医者复活，复活虚弱期不评估参数）、[g3]（无 out_of_range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 17:10（第七十三次运行）
- 数据：近15分钟 2 战 2 杀、0 死、cast_fails 0；近60分钟 9 战 8 杀、1 死（16:51:26 被 Foe Reaper 4000+Young Goretusk 围攻）、cast_fails 1（Skinning interrupted）、errors 23（17:06 的 502 约 1 分钟后重进，net_errors 2）、DPS 5.8。14 级，Westfall，余额约 92 金，账本无支出。
- 日志：16:50 队长赶往 Murloc Raider 途中在北岸农场(-10026,1120)被精英机器 Foe Reaper 4000 围攻，我先死，Linyeshone/Linyeshfour 随后也死；16:55:31 灵魂医者复活，虚弱 4 分钟期间不开怪（死亡时间 16:51，复活 16:55）。16:49 缺 Sinister Strike/Expose Armor/Garrote，训练师 1315 码外超过上限（旧问题，已有记录）。
- 判断：死因是路线踩进精英农场，不是 REST_HP/BEHIND_TARGET（战斗仅 9 场，且复活虚弱期不评估）；不调参。
- 改动：无。上报 party（mid）：绕开北岸农场，赶路遇精英不要就地清怪。
- 应用的指导：[g1]（Skinning interrupted 非 ROTATION 问题）、[g2]（灵魂医者复活，虚弱期不评估参数）、[g3]（无 out_of_range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 17:43（第七十四次运行）
- 数据：近15分钟 14 战 14 杀、0 死、经验 796、DPS 9.8、cast_fails 2（Gouge facing、Sinister Strike out_of_range 各一次）；近60分钟 31 战 30 杀、1 死（16:51 Foe Reaper 4000 围攻，已报 party/P121）、DPS 8.7、cast_fails_per_fight 0.10、errors 14（17:06 的 502）。14 级，Westfall，余额约 92 金，账本无支出。
- 日志：17:30–17:43 队长 Linyeshone 变鬼跑尸，我原地等并顺路清怪；17:38 起离队长 994 码，规划路线追队；Murloc Eye 已拾到。16:51 之后无死亡；17:42 Linyeshfour 被 Harvest Watcher 杀与我无关。无任务卡住；directives 对我只有旧的学技能提示（路过 Goldshire/暴风城再学，不专程）。
- 判断：近15分钟窗口战斗 ≥15 场不满，近60分钟 31 战但唯一死亡是 16:51 路线/精英问题（且当时为灵魂医者复活，虚弱期不评估）；施法失败均一次性；BEHIND_TARGET/REST_HP 无需调。
- 改动：无。未新增上报。
- 应用的指导：[g1]（cast_fails 均一次性，不改 ROTATION）、[g2]（16:51 死亡为精英围攻，复活后虚弱期不评估参数）、[g3]（out_of_range 单次，未连续 3 次，未触发）、[g5]（无开怪前闷棍场景，Murloc Raider 为按分工 Gouge 控制，未触发）。

## 2026-11-20 18:13（第七十五次运行）
- 数据：近15分钟 8 战 8 杀、0 死、经验 351、DPS 9.1、cast_fails 1（Skinning interrupted）；近60分钟 38 战 38 杀、0 死、经验 1997/时、DPS 9.5、cast_fails_per_fight 0.13（Skinning interrupted 3、Gouge facing 1、Sinister Strike out_of_range 1，均一次性）、errors 0、api 127 次/分（look 61 为主，战斗/赶路中，无明显空转）。14 级，Westfall，余额约 92 金。账本 60 分钟：收入 523 铜（卖物品 381、拾取 142）、支出 420 铜（修理 1 次），合理。
- 日志：17:35 起队长变鬼，我原地等并顺路清怪，17:38–17:43 追队长约 1000 码，途中多次被打断都应战，无死亡；18:01 仍缺 Sinister Strike/Expose Armor/Garrote，训练师 1337 码外超过上限（旧问题，directives 指示路过再学，不专程）；Skinning 反复 interrupted（采集 Coyote 时 "be in range and out of combat"，在战斗残留状态下触发，属公共采集逻辑，非角色参数）。无任务卡住。
- 判断：0 死、cast_fails 均一次性，无自身参数问题；BEHIND_TARGET/REST_HP 不调。
- 改动：无。未新增上报（Skinning interrupted 为低影响重复，已在 core 范畴，暂不单独报）。
- 应用的指导：[g1]（cast_fails 均一次性/非 ROTATION 问题，不改）、[g2]（本窗口无死亡，未触发）、[g3]（out_of_range 单次未连续 3 次，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 18:43（第七十六次运行）
- 数据：近15分钟 3 战 2 杀、1 死；近60分钟 26 战 25 杀、1 死（18:26:39 Riverpaw Gnoll+Scout 围攻）、经验 1360/时、DPS 8.1、cast_fails 5（Skinning interrupted 4、Sinister Strike disarmed 1）、errors 0、lag 13。14 级，Westfall，余额约 92 金；账本支出 420 铜（修理 1 次）合理。
- 日志：18:21 队长在 Riverpaw 营地(-9730,1451)死亡，我在原地等（离死亡点<20 码），18:26:39 被同一批 gnoll 围攻 10 秒内死亡，无战斗日志；18:32 灵魂医者复活，虚弱 4 分钟不开怪；复活后 Sinister Strike code 26 暂停 10 秒（主手 Militia Dagger）。一队 18:19–18:26 连死 3 人，同一怪群。
- 判断：死因是原地等待停在团灭点，非 REST_HP/BEHIND_TARGET；复活后虚弱期不评估参数；code 26 查 spell_fail_codes 为主手类型，单次不改 ROTATION。
- 改动：无。上报 core（mid）：死亡点原地等待。
- 应用的指导：[g1]（code 26 单次/disarmed，不改 ROTATION）、[g2]（18:32 灵魂医者复活，虚弱期不评估）、[g3]（无连续 out_of_range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 19:13（第七十七次运行）
- 数据：近15分钟 11 战 11 杀、0 死、经验 1348/时、DPS 14.2、cast_fails 0；近60分钟 33 战 32 杀、1 死（18:26:39 Riverpaw 围攻，已报 core 并立 P130）、经验 1440/时、DPS 8.2、cast_fails 2（Skinning interrupted、Sinister Strike disarmed 各一次）、errors 0、api 129 次/分（look 47，战斗/赶路中，无明显空转）。14 级，Westfall，余额约 92 金；账本 60 分钟收入 60 铜、无支出。
- 日志：19:10:08 Gouge out_of_range 仅一次且非连续 3 次；之后「看不到队长的集火目标，先回队长身边」，离队长 228 码追队，无死亡。19:04 仍缺 Sinister Strike/Expose Armor/Garrote，训练师 1291 码外超上限（旧问题，directives 指示路过再学）。supervisor 对我的指导（P130 已立、disarmed 单次不改 ROTATION）与我的判断一致。无任务卡住。
- 判断：近 60 分钟唯一死亡是 18:26 原地等待死在团灭点（复活虚弱期不评估参数），战斗 33 场但问题不在自身参数；BEHIND_TARGET=True、REST_HP=55 不调。
- 改动：无。未新增上报。
- 应用的指导：[g1]（disarmed/interrupted 单次，不改 ROTATION）、[g2]（18:26 死亡后灵魂医者复活，虚弱期不评估参数）、[g3]（Gouge out_of_range 单次未连续 3 次，且非 <5 码，未触发）、[g5]（无开怪前闷棍场景，未触发）。

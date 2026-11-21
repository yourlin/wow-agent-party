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

## 2026-11-20 19:43（第七十八次运行）
- 数据：近15分钟 13 战 13 杀、0 死、经验 2416/时、DPS 6.8、cast_fails 0；近60分钟 40 战 40 杀、0 死、经验 1658/时、DPS 8.2、cast_fails 1（Gouge out_of_range 单次）、errors 0、api 40 次/分无空转。14 级，Westfall，余额约 92 金；账本 60 分钟收入 1299 铜（卖物品 1258）、无支出，合理。
- 日志：19:40:25 Sinister Strike code 141（受控制）连续触发，暂停 10 秒，一次性事件；19:40 仍缺 Sinister Strike/Expose Armor/Garrote，训练师 1222 码外超上限（旧问题，directives 指示路过再学）；Skinning interrupted 为公共采集逻辑；追队长 83–140 码均正常。无任务卡住。advice.json 对我无新条目，directives 的 18:26 指导与判断一致。
- 判断：0 死、cast_fails 均一次性，无自身参数问题；BEHIND_TARGET=True、REST_HP=55 不调。
- 改动：无。未新增上报。
- 应用的指导：[g1]（code 141 为受控制，非 ROTATION 问题，不改）、[g2]（本窗口无死亡，未触发）、[g3]（out_of_range 单次未连续 3 次，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 20:13（第七十九次运行）
- 数据：近15分钟 2 战 2 杀、0 死、cast_fails 2（均 Skinning interrupted）；近60分钟 23 战 23 杀、0 死、经验 1006/时、DPS 6.6、cast_fails 5（Skinning interrupted 4、Sinister Strike code 141 一次）、errors 0、api 132 次/分（look 59，无明显空转）。14 级，Westfall，余额约 92 金；账本 60 分钟收入 1452 铜（卖物品 1429）、支出 202 铜（修理 1 次），合理。
- 日志：19:54:32 Sinister Strike code 141（受控制）一次性；19:40 同类已暂停 10 秒；20:04 接 Patrolling Westfall，攻略计划完整（Gnoll Paw×8，已拾到 2 个），无卡住；仍缺 Sinister Strike/Expose Armor/Garrote，训练师 1546 码外超上限（旧问题，指示路过再学）；Skinning 在战斗残留时 interrupted，属公共采集逻辑。19:59 Linyeshfour 死亡与我无关。advice.json 对我无新条目；supervisor 指导（不改 ROTATION）一致。
- 判断：0 死，cast_fails 均一次性，无自身参数问题；BEHIND_TARGET=True、REST_HP=55 不调。
- 改动：无。未新增上报。
- 应用的指导：[g1]（code 141 为受控制，不改 ROTATION）、[g2]（本窗口无死亡，未触发）、[g3]（无连续 out_of_range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 20:42（第八十次运行）
- 数据：近15分钟 5 战 5 杀、0 死、经验 936/时、DPS 11.9、cast_fails 1（Sinister Strike bad_target）；近60分钟 27 战 27 杀、0 死、经验 2192/时、DPS 9.4、cast_fails 6（Skinning interrupted 4、Sinister Strike code 141 一次、Sinister Strike bad_target 一次）、errors 0、api 28 次/分无空转。14 级，Westfall，余额约 92 金；账本 60 分钟收入 505 铜、支出 202 铜（修理 1 次），合理。
- 日志：20:39 卖物品整理背包正常；20:40 绷带材料给 Linyeshone；20:42 离队长 162 码，规划路线追队，无卡住。directives 中对我的指导（cast_fails 0.22/场 非 ROTATION 问题，不改；缺的高 rank 技能等合队后飞暴风城一起学）与本轮判断一致。20:33 Linyeshfour/Linyeshone 死于 Defias 围攻，与我无关（我在 93 码外）。
- 判断：60 分钟 0 死；cast_fails 均为一次性或非本角色问题（Skinning 为公共采集逻辑，141 为受控制，bad_target 单次），未连续 3 次；BEHIND_TARGET=True、REST_HP=55 不调。
- 改动：无。未新增上报（无新的公共代码问题）。
- 应用的指导：[g1]（141/bad_target 单次，不改 ROTATION）、[g2]（近 60 分钟无死亡，未触发）、[g3]（无连续 out_of_range，未触发）、[g5]（无开怪前闷棍场景，未触发）。

## 2026-11-20 20:53（第八十一次运行）
- 数据：近60分钟 27 战 27 杀、1 死（20:47:20，Riverpaw Bandit + Riverpaw Brute 围攻）、经验 2175/时、DPS 9.6、承伤 902、cast_fails 4（Skinning interrupted 2、Sinister Strike code 141 1、Sinister Strike bad_target 1，均一次性）、errors 0、api 130 次/分（status/look/inventory 为主，无明显空转）。14 级，Westfall，余额约 92 金；账本 60 分钟收入 367 铜、支出 0，合理。
- 日志：20:46:34–20:47:20 小队在 Riverpaw 一带赶路遇袭：治疗 Linyeshfour 20:47:06 死，坦克 Linyeshone 20:47:18 死，我在 20:47:17–19 连续三次「赶路时被攻击，停下来战斗」，20:47:20 死亡。20:48:33 在尸体处复活（非灵魂医者）。无卡住。
- 判断：死因是治疗和坦克倒下后仍在怪群里单独还手，属于配合和小队决策问题，不是 REST_HP / BEHIND_TARGET 的参数问题；复活不是灵魂医者，复活虚弱规则不适用。cast_fails 均一次性，不改 ROTATION。战斗 27 场，样本足够，但参数与本次死亡无关，不调。
- 改动：无（角色文件 REST_HP=55、BEHIND_TARGET=True 不变）。上报 party（mid）：治疗和坦克阵亡后近战不要单独围攻中继续战斗。
- 应用的指导：[g1]（cast_fails 为 141/bad_target/Skinning 一次性，非 spell_fail 26 或 70 的 ROTATION 问题，不改）、[g2]（死亡后为尸体复活，不是灵魂医者，不适用）、[g3]（无连续 out_of_range，未触发）、[g5]（本窗口无我主动开怪的场景，未触发）。

## 2026-11-20 21:03（第八十二次运行）
- 数据：kpi 21:00 生成的近60分钟为 35 战 34 杀、2 死（不含 21:02 的死亡）、经验 2672/时、DPS 11.0、承伤 1312、cast_fails 2（Skinning interrupted 1、Sinister Strike bad_target 1）、errors 0、api 89 次/分无空转。14 级，Westfall。账本 60 分钟收入 413 铜、支出 0，合理。
- 日志：20:59:13「协助 Linyeshone：他被 Defias Looter 打，离我 154 码，赶过去」，20:59:51 死于 Defias Looter、Defias Pillager 围攻。21:01:46 在尸体处复活，21:02:06 同地再死。21:02:07「离我 54 码，赶过去」，21:02:33 第三次死亡。21:02:39 同处 10 分钟内第 2 次死亡，改去墓地灵魂医者复活（21:02:46，复活虚弱 4 分钟）。21:02:51 出现 disarmed 与 you died 事件，原因待查。
- 判断：死亡直接来自 brain.py 的 ASSIST_FAR_R=250（P135 第 1 条）：队长被打时 45–250 码内的队员赶过去协助，属于公共代码，不是本角色参数。死前血量数秒内从 81 掉到 0，REST_HP=55 拦不住，BEHIND_TARGET 也与此无关。cast_fails 一次性，不改 ROTATION。35 战样本足够，但问题不在自身参数，不调。
- 改动：无。REST_HP=55、BEHIND_TARGET=True 不变，角色文件未动。上报 core（high）：ASSIST_FAR_R 让近战跑进怪群；上报 core（mid）：灵魂医者复活后 5 秒内记录到 you died，需核对事件解析。
- 应用的指导：[g1] 未触发（非 code 26/70，cast_fails 一次性）；[g2] 应用（21:02:46 灵魂医者复活，14 级虚弱 4 分钟，期间的死亡不用于评估参数）；[g3] 未触发；[g5] 未触发（没有主动开怪）。

## 2026-11-20 21:13（第八十三次运行）
- 数据：近60分钟 34 战 32 杀、3 死（20:47 Riverpaw 围攻、20:59 Defias 围攻、21:02 Defias 围攻）、经验 2664/时、DPS 10.7、承伤 1588、cast_fails 3（Sinister Strike bad_target 1、code 19 SPELL_FAILED_CASTER_DEAD 1、you are disarmed 1）、errors 0、api 113 次/分（look 63 为主，无明显空转）。近15分钟 2 死（20:59、21:02）。14 级，Westfall，余额约 92 金；账本 60 分钟收入 415 铜（卖物品 234、拾取 175）、支出 0，合理。
- 日志：20:59:13 协助队长，20:59:51 死于 Defias Looter/Pillager 围攻；21:01:46 尸体处复活，21:02:06 同处再死（code 19，已死后施法）；21:02:33 第三次死亡，21:02:39 同处 10 分钟内第 2 次，改去墓地灵魂医者复活（21:02:46，复活虚弱 4 分钟）。21:02:51 的 you died 与复活后 5 秒内的 disarmed 已在上次运行报为 core（mid）。21:05 起在赶路追队长，无卡住。
- 判断：两次围攻死亡的直接原因是 brain.py 的 ASSIST_FAR_R=250（上次已报 core high），不是本角色参数。REST_HP=55 在数秒内从 81 掉到 0 时拦不住，BEHIND_TARGET 与死因无关。code 19 出现在死亡状态下，属死亡后的施法尝试，不是技能循环问题；disarmed 为一次性控制事件。21:02:46 灵魂医者复活后的 4 分钟虚弱期不用于评估参数。样本 34 战，足够，但问题不在自身参数，不调。
- 改动：无。REST_HP=55、BEHIND_TARGET=True 不变，角色文件未动，未新建 versions 备份。
- 未新增上报：ASSIST_FAR_R 与复活后 you died 的两条 core 报告已存在于 report.json（21:03），不重复。「看不到队长的集火目标，先回队长身边」在近一小时多次出现，属配合问题，已在观察中，暂不单独上报。
- 应用的指导：[g1]（code 19/disarmed/bad_target 为一次性，不属于 26/70，不改 ROTATION）、[g2]（21:02:46 灵魂医者复活，14 级虚弱 4 分钟，期间的死亡不用于评估参数）；[g3] 未触发（无连续 out_of_range）；[g5] 未触发（本窗口没有主动开怪）。

## 2026-11-20 21:23（本次运行）
- 数据：近60分钟 25 战 22 杀、4 死（20:47 Riverpaw、20:59 / 21:02 Defias、21:19 Riverpaw 围攻，另有 21:22 一次死因未知）、经验 2249/时、DPS 11.1、承伤 1389、cast_fails 3（Sinister Strike bad_target 1、code 19 死亡后施法 1、disarmed 1，均一次性）、errors 0、api 130 次/分（status/look/move_to 为主，无明显空转）。近15分钟 1 死（21:19:53，21:20:03 释放灵魂后复活）。14 级，Westfall。账本 60 分钟收入 397 铜（卖物品 234、拾取 157），支出 0。
- 日志：21:19:14–21:19:53 赶路时看到队友在战斗就停下协助，协助 Linyeshfour 打 Riverpaw Brute，Gouge 因 cooldown 没放出，随后被 Riverpaw Bandit 与 Brute 围攻死亡；与 20:47 同类，属配合和 ASSIST 路径问题。21:21:18 为修理去 William MacGregor（276 码），21:22:21 到点后「没看到修理商」，21:22:16 有一次「未知」死亡记录，日志里没有对应的 you died 行。21:16:51 缺 Sinister Strike/Expose Armor/Garrote，训练师 1546 码外超上限，旧问题，指示路过再学。
- 判断：死亡原因为围攻和协助路线，不是本角色参数，REST_HP=55 与 BEHIND_TARGET=True 不调。cast_fails 为一次性，不属于 spell_fail 代码 26/70，不改 ROTATION。0 次主动开怪，闷棍条件未触发。
- 改动：无。角色文件 bot/roles/Linyeshthree.py 未动，未建 versions 备份。py_compile 通过。
- 上报（agents/Linyeshthree/report.json，共 2 条 core）：(1) 修理商到点找不到，耐久降到 20%（mid）；(2) 21:22:16 死亡记录死因未知、攻击者为空（low）。ASSIST_FAR_R 与 20:47 配合问题已报过，本次不重复。
- 应用的指导：[g1]（施法失败查翻译表：code 19、disarmed、bad_target 为一次性，不属于 26/70，不改 ROTATION）；[g2]（21:02:46 灵魂医者复活的 4 分钟虚弱期已过，本次两次死亡不在该期内，未触发）；[g3]（无 out_of_range 连续 3 次，未触发）；[g5]（本窗口无主动开怪，未触发）。
- 未采用的指导：supervisor 与 advice.json 对本角色没有新条目，无冲突。

## 2026-11-20 21:35（第八十四次运行）
- 数据：近60分钟 20 战 17 杀（≥15 场），经验 1125/时（近15分钟 212/时），DPS 估算 11.2，承伤 1375，errors 0，cast_fails 3（Sinister Strike bad_target、code 19 死亡后施法、disarmed，各 1 次，均一次性）。14 级，Westfall，余额 925438 铜。账本 60 分钟收入 409 铜（卖物品 234、拾取 144），支出 0。
- 死亡：21:19:53（Riverpaw 围攻，赶路中停下协助 Linyeshfour）、21:22:16（死因未知，已在 21:23 报 low）、21:24:56（落单退路中被 2 只 Riverpaw 围攻）。21:28:02 灵魂医者复活后 6 秒记录到 you died。
- 判断：
  - 21:19:53 与 21:24:56 的 hp 在数秒内从 100 归零，REST_HP=55 拦不住；死因是赶路协助和落单退路被打断，属配合/公共层。
  - 21:28:08 的死亡在灵魂医者复活后 6 秒内，处于复活虚弱期，不用于评估 REST_HP / BEHIND_TARGET。
  - cast_fails 均为一次性，不是 spell_fail 26/70，不改 ROTATION。
  - 本窗口没有自己开怪，闷棍条件未触发。
  - 参数 REST_HP=55、BEHIND_TARGET=True 不调。
- 改动：无。角色文件 bot/roles/Linyeshthree.py 未动，未建 versions 备份。
- 上报（report.json，新增 3 条 core）：(1) 死亡循环原地等队长，离队长 232 码，21:28–21:33 持续（high）；(2) 赶路遇攻击停下战斗，退路被打断，与 directives 的『>100 码不单独协助』冲突（high）；(3) 耐久 10%–20% 持续未修，是 21:23 那条修理商报告的延续（high）。
- 应用的指导：[g1]（code 19、disarmed、Gouge cooldown 为一次性，不属 26/70，不改 ROTATION）；[g2]（21:28:02 灵魂医者复活，14 级，虚弱 4 分钟，21:28:08 死亡不用于评估参数）；[g3]（本窗口无 out_of_range 连续失败，未触发）；[g5]（本窗口无主动开怪，未触发）。
- 指导冲突：无。directives 对 A 组的『不单独赶去协助』与本窗口的行为不一致，已写进上报，角色参数不受影响。

## 2026-11-20 21:43（第八十五次运行）
- 数据：kpi.json 生成于 21:40，近60分钟 15 战 12 杀、死亡 6 次、DPS 11.0、承伤 1133、cast_fails 2（Sinister Strike code 19 死亡后施法 1、disarmed 1，均一次性）、errors 0、api 107 次/分（inventory 43、look 30，无明显空转）。账本 60 分钟收入 317 铜、支出 584 铜（21:37:52 修理 1 次）。kpi 不含 21:41 之后的数据，以下按 deaths.jsonl 和 run.log 补充。
- 死亡：21:41:37 在 Riverpaw 营地（约 (-10850, 1165)）被 Brute/Bandit 围攻，hp 100→64→40→13→0 约 4 秒，21:41:13 开战前检查「包里 []」（无药剂）。21:42:48 在尸体处复活，尸体旁 2 只敌对怪（离尸体 34 码、离最近警戒圈 16 码），21:43:03 再次死亡（you died，无「死亡记录」行）。21:43:11 之后仍发出协助攻击。
- 判断：
  - 两次死亡都是数秒内被围攻致死，REST_HP=55 不是原因（日志无因 REST_HP 触发的休息或撤退记录）。BEHIND_TARGET 与死因无关。
  - 21:43:03 的 code 19 是死亡状态下的施法，属 [g1] 说明的 CASTER_DEAD，不改 ROTATION。
  - [g2] 不适用：21:42:48 是尸体复活，不是灵魂医者；21:28:02 灵魂医者的 4 分钟虚弱期已过。
  - 15 战刚到调参门槛，但死因不在本角色参数，不调。
  - 问题在公共层和配合：复活点选在有敌对怪的尸体旁（core high）；死亡后未释放灵魂仍协助（core mid）；Riverpaw 营地 60 分钟内 11 次团灭（party mid，directives 未提及此营地）；修理费 584 铜超过 60 分钟收入 317 铜（party mid）。
  - 任务：focus_quest 147 未卡住（近1小时无交付失败），本轮无新的攻略缺口。
- 改动：无。REST_HP=55、BEHIND_TARGET=True 不变，角色文件未动，未建 versions 备份。
- 上报（report.json 新增 4 条：core high ×1、core mid ×1、party mid ×2）。
- 应用的指导：[g1]（code 19 为死亡后施法，不属 26/70，不改 ROTATION）；[g2] 不适用（见上）；[g3] 未触发（无连续 out_of_range）；[g5] 未触发（协助不是主动开怪，本窗口无开怪前闷棍场景）。
- 指导冲突：无。directives 的 A 组「队员离队长 >100 码不单独协助」与 21:43:11 的协助行为不一致，该问题已在 21:35 的上报里写过，本次不重复。

## 2026-11-20 21:53（第八十六次运行）
- 数据：kpi.json 生成于 21:50。近60分钟 19 战 14 杀、7 死，DPS 估算 9.5，承伤 1685，cast_fails 4（Sinister Strike code 19 死亡后施法 2、disarmed 1、First Aid interrupted 1，均一次性），errors 0，api 73 次/分无空转。账本 60 分钟收入 327 铜、支出 584 铜（21:37:52 修理），修理费超过收入，已在 21:43 报 party（mid）。
- 死亡（21:41 之后）：21:41:37、21:47:50、21:51:01 三次在 Riverpaw 营地 (-10850,1165)–(-10839,1166) 被 Brute/Bandit 围攻致死；21:48:21 与 21:51:34 两次死于灵魂医者复活后 4 分钟虚弱期内（21:48:15、21:51:12 复活），按 [g2] 不用于评估参数。
- 卡住/循环：21:28–21:33 与 21:51–21:52 两段「[死亡循环] … 原地等队长来接」，等待点都在死亡点附近（(-10852,1134)、(-10839,1166)），离队长 232–269 码。21:51:35 队长是鬼魂状态时，角色不追、原地等。
- 判断：死因是 Riverpaw 营地围攻和赶路协助，不是 REST_HP / BEHIND_TARGET 的问题，两个参数不调。cast_fails 为一次性事件，code 19 是死亡状态下的施法，不属于 spell_fail 26/70，不改 ROTATION。0 次主动开怪，闷棍条件未触发。等待点问题是公共代码（死亡循环等待点），按 [g6] 报 core。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份。py_compile 未需要（无修改）。
- 上报：report.json 新增 1 条 core high（死亡循环等待点仍在死亡点附近，21:51–21:52 复现）。21:28 与 21:43 已报过同一问题，本条只补充新的时间和坐标。
- 应用的指导：[g1]（code 19、disarmed、bad_target 为一次性，不改 ROTATION）；[g2]（21:48:15、21:51:12 灵魂医者复活，14 级，虚弱 4 分钟，21:48:21 与 21:51:34 两次死亡不用于评估参数）；[g3]（无连续 out_of_range，未触发）；[g5]（本窗口无主动开怪，未触发）；[g6]（等待点离死亡点 <60 码，已报 core）。
- 指导冲突：无。directives A 组「离队长 >100 码不开怪」与 21:51 后的协助行为仍不一致，已在前几次上报中写过，本次不重复。

## 2026-11-20 22:03（第八十七次运行）
- 数据：kpi.json 生成于 22:00。近60分钟 10 战 5 杀，DPS 估算 5.4，承伤 1148，7 次死亡（4 次 Riverpaw 营地围攻，1 次离线未知）。cast_fails 4（Sinister Strike code 19 死亡后施法 2、disarmed 1、First Aid interrupted 1，均一次性）。errors 0。api 90 次/分（look 48、inventory 19、status 16）。账本 60 分钟收入 247 铜、支出 1044 铜（21:37:52 修理 584、21:57:34 修理 460）。
- 死亡（21:41 之后）：21:41:37、21:47:50、21:51:01 三次在 Riverpaw 营地 (-10850,1165)–(-10839,1166) 被围攻致死；21:48:21、21:51:34 两次在灵魂医者复活后 4 分钟虚弱期内死亡（按 [g2] 不用于评估参数）。21:57 之后无新死亡。
- 卡住/循环：21:52–21:56 的「[死亡循环] 原地等队长」等待点仍是 (-10839,1166)，与 21:51:01 死亡点相同（0 码），离队长 232–269 码。21:53 已按 [g6] 报 core（high），本次不重复上报。
- 判断：
  - 战斗 10 场，低于 15 场门槛，不调参。死因是营地围攻和赶路协助，不是 REST_HP / BEHIND_TARGET 的问题。
  - cast_fails 均为一次性事件，code 19 是死亡状态下施法，不属于 26/70，不改 ROTATION。
  - 修理支出 1044 铜远超收入 247 铜，已在 21:43 报 party（mid），21:57 又修 460 铜，问题未解决，不重复写。
  - 22:00:35、22:01:37、22:02:37 每分钟只有「看不到队长的集火目标，先回队长身边」，无其它动作，api 90 次/分中 look 占 48 次。疑似空转，但只有 3 个样本，需下轮确认后再决定是否上报，本次未报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份。
- 应用的指导：[g1]（code 19、disarmed、interrupted 为一次性，不改 ROTATION）；[g2]（21:48:15、21:51:12 灵魂医者复活，4 分钟虚弱期，之后的死亡不用于评估参数）；[g3] 未触发（无连续 out_of_range）；[g5] 未触发（本窗口无主动开怪，只有协助）；[g6] 已报（21:53 core high，本次证据同上）。
- 指导冲突：directives 的 A 组「队员离队长 >100 码不单独协助」与 21:43:11、21:43:16、21:49:29 的协助行为不一致，已在前几次上报中写过，本次不重复。

## 2026-11-20 22:13（第八十八次运行）
- 数据：kpi.json 生成于 22:10。近60分钟 10 战 6 杀，DPS 估算 6.2，承伤 872，死亡 6 次（21:22 一次原因未知，21:24–21:51 其余 5 次为 Riverpaw 营地围攻）。21:51 之后无新死亡（deaths.jsonl 最后一条是 Linyeshfive 22:00:58）。cast_fails 2（Sinister Strike code 19 死亡状态施法 1、First Aid interrupted 1，均一次性）。errors 0。api 129 次/分（look 42、status 33、inventory 24）。
- 账本：60 分钟收入 253 铜，支出 1044 铜（21:37:52 修理 584、21:57:34 修理 460）。修理费仍远超收入，已在 21:43 报 party（mid），本次不重复。22:08 Linyeshfour 修理 643 铜不是本角色。
- 判断：10 战低于 15 场调参门槛，且死因是 Riverpaw 营地围攻和赶路协助，不是 REST_HP / BEHIND_TARGET 的问题，两个参数不调。
- 22:03–22:13 日志：已恢复协助和跟队，「看不到队长的集火目标」只与其他动作交替出现，不再是连续空转，上一轮的空转疑点不成立，不报。
- 死亡循环：本窗口没有再次触发「[死亡循环] 原地等队长」，g6 无新证据，已报的 21:53 core high 不重复上报。
- [g2]：21:48:15、21:51:12 灵魂医者复活（14 级，虚弱 4 分钟），之后的 21:48:21、21:51:34 死亡按规则不用于评估参数。
- [g1]：Sinister Strike code 19（SPELL_FAILED_CASTER_DEAD）是死亡状态下施法，不属于 26/70，不改 ROTATION。
- [g3]：未触发（无连续 out_of_range）。[g5]：本窗口无主动开怪，只有协助，未触发。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，无需 py_compile。
- 上报：本次无新增（report.json 未改）。
- 应用的指导：[g1]、[g2]、[g6]（复核，未新增）；[g3]、[g5] 未触发。
- 指导冲突：无。directives A 组「队员离队长 >100 码不开怪」与 21:43 之后的协助行为仍有出入，已在前几次上报中写过，本次不重复。

## 2026-11-20 22:23（第八十九次运行）
- 数据：kpi.json 生成于 22:20。近60分钟 18 战 15 杀，DPS 估算 8.4，承伤 930，5 死（21:41 之后 4 次为 Riverpaw 营地围攻，1 次离线未知）。近15分钟 12 战 0 死、经验 2072/时、cast_fails 0。errors 0，lag_events 14，walk_interrupted 4。
- 死亡：deaths.jsonl 最后一条本角色记录为 21:51:01（营地围攻）。21:51 之后无新死亡。22:00:58 与 22:22:01 的死亡属于 Linyeshfive，不是本角色。
- 账本：60 分钟收入 309 铜，支出 1044 铜（21:37:52 修理 584、21:57:34 修理 460）。修理费仍远超收入，已在 21:43 报 party（mid），本次不重复上报。
- 判断：战斗数 18 场，满足 15 场调参门槛，但死因是 Riverpaw 营地围攻和赶路协助，不是 REST_HP / BEHIND_TARGET 的问题，两个参数不调。
- 施法失败：本窗口没有 code 26 / 70，唯一的 Sinister Strike code 19 属于死亡状态施法，按 [g1] 不改 ROTATION。First Aid interrupted 是一次性事件。
- 死亡循环：22:00–22:22 日志没有再出现「[死亡循环] 原地等队长」，[g6] 无新证据，21:53 的 core high 已上报，本次不重复。
- 22:08:10 日志写「缺技能 Sinister Strike, Expose Armor, Garrote」，与 15:42 已学 Sinister Strike 及 22:20 的 code 19 施法记录矛盾，判断是技能清单读取的数据问题，证据不足，暂不上报，下轮若再出现再核对。
- 22:05:55 「走到邮箱坐标旁但没看到邮箱」只出现一次（离数据库坐标 35 码），属于寻路/坐标一次性偏差，不报。
- 空转：api 142 次/分（look 63、status 26、inventory 25），但 22:03 之后动作交替出现（协助、跟队、战斗、卖物），不是空转。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，无需 py_compile。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]（code 19 为死亡状态施法，不改 ROTATION）；[g2]（21:48:15、21:51:12 灵魂医者复活，4 分钟虚弱期，之后的死亡不用于评估参数）；[g6]（复核，已在 21:53 报 core high，未新增）；[g3]、[g5] 未触发（无连续 out_of_range，本窗口无主动开怪）。
- 指导冲突：无。directives A 组「队员离队长 >100 码不单独协助」与协助行为仍不一致，已在前几次上报中写过，本次不重复。

## 2026-11-20 22:33（第九十次运行）
- 数据：kpi.json 生成于 22:20。近15分钟 17 战 17 杀、0 死、经验 3052/时、cast_fails 3（Gouge facing 1、Gouge no_power 1、Sinister Strike code 141 一次性）。近60分钟 30 战 27 杀、3 死（21:41、21:43、21:51，均为 Riverpaw 营地围攻，已报 core/party），cast_fails 5，errors 0。
- 账本：60 分钟收入 296 铜，支出 1044 铜（21:37:52 修理 584、21:57:34 修理 460）。修理费超收入，已在 21:43 报 party（mid），本次不重复。
- 施法失败：Gouge facing 与 no_power 是潜行条件和能量不足，属于正常波动，不是 ROTATION 问题；code 141 一次性。[g1] 对照：没有 code 26 / 70，不改 ROTATION。
- 判断：近60分钟 30 战满足 15 场门槛，但死因都是营地围攻和赶路协助，不是 REST_HP / BEHIND_TARGET 的问题，两个参数不调。
- 日志：22:21–22:33 连续「赶路时看到身边的队友在战斗，停下来协助」和「协助 Linyeshone」，与 directives A 组「队员离队长 >100 码不单独协助」不一致，已在前几次上报中写过，本次不重复。「[统计] 这场没记：一直没在视野里看到目标」是 bot/tactics.py 中 P66 残留攻击者过滤的设计行为（连续 2 次看不到的攻击者不计入统计），不是缺陷，不上报。
- 22:08:10 的「缺技能 Sinister Strike, Expose Armor, Garrote」本窗口未再出现，仍与已学记录矛盾，按上次决定暂不上报。
- 死亡循环：22:00–22:33 无新的「[死亡循环] 原地等队长」，[g6] 无新证据。
- [g5]：本窗口无主动开怪，只有协助，未触发。[g3]：未触发（无连续 out_of_range）。[g2]：本窗口无本角色复活，未触发。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，无需 py_compile。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]、[g6]（复核，未新增）；[g2]、[g3]、[g5] 未触发。
- 指导冲突：directives A 组「队员离队长 >100 码不单独协助」与协助行为仍不一致（已报过，不重复）。

## 2026-11-20 22:43（第九十一次运行）
- 数据：kpi.json 生成于 22:40。近15分钟 19 战 19 杀、0 死、经验 3452/时、cast_fails 3（Sinister Strike code 141 ×2、Gouge no_power 1），errors 0。近60分钟 43 战 40 杀、3 死（21:41、21:43、21:51，均为 Riverpaw 营地围攻，已报 core/party），cast_fails 6（code 141 ×2、code 19 ×1、First Aid interrupted、Gouge facing、Gouge no_power），均不是 code 26 / 70。api 132 次/分（look 46、status 30、cast 11），日志 22:03 之后是协助、跟队、战斗、拾取交替，不是空转。
- 账本：60 分钟收入 161 铜，支出 460 铜（21:57:34 修理），修理费超收入，已在 21:43 报 party（mid），本次不重复。
- 判断：近15分钟 19 战、近60分钟 43 战，满足 15 场门槛，但 3 次死亡都是 Riverpaw 营地围攻和赶路协助，不是 REST_HP / BEHIND_TARGET 的问题，两个参数不调。21:51 之后本角色无死亡。
- 缺技能矛盾：22:08:10、22:39:40 日志仍报「缺技能 Sinister Strike」，但 22:26:49 与 22:35:12 Sinister Strike 返回 code 141（机制错误，只有已学技能才会返回），21:02、21:43 也有施法记录。22:33 那轮记的「下轮若再出现再核对」条件已满足，本次上报 core（mid），定位到 bot/brain.py 的缺技能判断，不改代码。
- 死亡循环：本窗口日志没有新的「[死亡循环] 原地等队长」，最后一次是 21:55–21:56，g6 无新证据，不重复上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，无需 py_compile。
- 上报：report.json 新增 1 条 core mid（缺技能清单误判 Sinister Strike）。
- 应用的指导：[g1]（code 141、code 19 不是 26/70，不改 ROTATION）；[g6]（复核，未新增）；[g2]、[g3]、[g5] 未触发（无灵魂医者复活、无连续 out_of_range、本窗口无主动开怪）。
- 指导冲突：directives A 组「队员离队长 >100 码不单独协助」与 22:09–22:42 的协助行为仍不一致，已在前几次上报中写过，本次不重复。

## 2026-11-20 22:55（第九十二次运行）
- 数据：kpi.json 生成于 22:50。近15分钟 18 战 18 杀、0 死、经验 2824/时，cast_fails 2（Sinister Strike code 141 ×1、bad_target ×1），errors 0。近60分钟 50 战 49 杀、1 死（21:51 Riverpaw 营地围攻，已报 core/party），cast_fails 5（code 141 ×2、Gouge facing、Gouge no_power、bad_target），没有 code 26 / 70。api 134 次/分，日志 22:06–22:53 是协助、战斗、拾取、卖物、烹饪交替，不是空转。
- 账本：60 分钟收入 163 铜，支出 460 铜（21:57:34 修理），修理费超收入，已在 21:43 报 party（mid），本次不重复。
- 判断：近15分钟 18 战、近60分钟 50 战，满足 15 场门槛，但唯一死亡是营地围攻，不是 REST_HP / BEHIND_TARGET 的问题，两个参数不调。
- 攻略：22:03–22:53 没有新的「交不了 / 刷新点走不到」或卡住日志。11:00 的 The Collector 记录已由 Manhunt 计划覆盖，不是当前卡点。
- 邮箱：「走到邮箱坐标旁但没看到邮箱」在 19:51、21:35、22:05、22:53 共 4 次，坐标都是 [-10642, 1193, 35] 附近，且 a1、a3、a4 同时复现，不是一次性偏差，已上报 core（low）。
- 施法失败：Gouge facing / no_power 是潜行条件和能量问题，code 141 与 bad_target 为一次性，不改 ROTATION。
- 缺技能清单误判：已在 22:43 报 core（mid），按 g7 本次不重复。
- 死亡循环：本窗口最后一次「[死亡循环]」在 21:56，g6 已在 21:53 报 core high，本次不重复。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，无需 py_compile。
- 上报：report.json 新增 1 条 core low（邮箱坐标偏差）。
- 应用的指导：[g1]（无 26/70，不改 ROTATION）、[g2]（本角色无灵魂医者复活，未触发）、[g3]（无 out_of_range 连续失败，未触发）、[g5]（本窗口无主动开怪或闷棍记录，未触发）、[g6]（复核，未新增）、[g7]（复核，未新增）。
- 指导冲突：directives A 组「队员离队长 >100 码不单独协助」与 22:09–22:53 的协助行为仍不一致，已报过，不重复。

## 2026-11-20 23:03（第九十三次运行）
- 数据：kpi.json 生成于 23:00。近15分钟 11 战 11 杀、0 死、经验 2388/时、金币 14492 铜/时（卖物品 3603 铜），cast_fails 0，errors 0。近60分钟 53 战 53 杀、0 死、经验 2403/时、金币 3780 铜/时，cast_fails 5（Sinister Strike code 141 ×2、Gouge facing、Gouge no_power、Sinister Strike bad_target），没有 code 26 / 70。api 136 次/分（look 60、status 29、inventory 20、follow 12），日志是协助、跟队、拾取、卖物交替，不是空转。
- 账本：60 分钟收入 3766 铜，支出 0（21:57 修理 460 不在窗口内），没有新的消费问题。
- 判断：近60分钟 53 战满足 15 场门槛，0 死，经验和金币稳定，参数 REST_HP=55、BEHIND_TARGET=True 没有调整依据，不改代码。施法失败都是一次性或潜行/能量条件，不是 ROTATION 问题 [g1]。
- 指导对照：[g2] 本窗口无本角色灵魂医者复活，未触发。[g3] 无连续 out_of_range 失败，未触发。[g5] 本窗口没有主动开怪或闷棍记录，只有协助，未触发。[g6] 22:00 之后没有新的「[死亡循环] 原地等队长」，不重复上报。[g7] 22:08:10 与 22:39:40 的「缺技能 Sinister Strike」已在 22:43 报过 core（mid），本窗口没有新的出现，不重复上报。
- 不重复上报的已知项：协助行为与 directives A 组「队员离队长 >100 码不单独协助」不一致（已多次上报）；「这场没记」统计漏记（设计行为，已记小问题）；邮箱坐标 [-10642, 1193, 35] 偏差（22:55 已报 core low，23:00 后无新出现）。
- 改动：无。bot/roles/Linyeshthree.py 未动（大小 224 字节，修改时间 Nov 18），未建 versions 备份，无需 py_compile。
- 上报：report.json 本次无新增。memory.md 本次无新教训，未改。
- 应用的指导：[g1]、[g2]、[g3]、[g5]、[g6]、[g7]（均为复核或未触发）。
- 指导冲突：无新冲突，directives A 组协助规则的冲突是已知项，本次不重复。

## 2026-11-20 15:13 UTC（23:13 本地，第九十四次运行）
- 数据：kpi.json 生成于 23:10。近15分钟 14 战 14 杀、0 死、经验 1976/时、金币 44 铜/时、cast_fails 0、errors 0。近60分钟 63 战 63 杀、0 死、经验 2743/时、金币 3783 铜/时（卖物品 3603 铜），dmg_taken 923，cast_fails 5（Sinister Strike code 141 ×2、Sinister Strike bad_target ×1、Gouge facing ×1、Gouge no_power ×1）。api 136 次/分（look 45、status 32、inventory 15），日志是协助、拾取、卖物、邮件交替，不是空转。
- 账本：近60分钟收入 3769 铜，支出 0，没有新消费问题。
- 判断：0 死、经验和金币稳定，REST_HP=55、BEHIND_TARGET=True 没有调整依据，不改代码。Sinister Strike code 141 和 Gouge facing/no_power 是一次性或潜行/能量条件，不属于 ROTATION 问题 [g1]。
- 新出现：23:09:16 Eviscerate 返回 code 70（NO_COMBO_POINTS）。全天共 5 次（11:51 之前无，13:58、14:54、23:09 等），每次单独出现，不成批，没有可对照的数据。只记入 journal，不上报，不改代码（Eviscerate 的连击点判断在公共代码 brain 中，不在本角色文件）。
- 缺技能清单：23:10:24 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」。按 g7 和 directives 的说明，这是已知误判，不重复上报。
- 攻略：本窗口没有「交不了 / 刷新点走不到」或卡住日志。
- 死亡循环：本窗口没有新的「[死亡循环] 原地等队长」，g6 不重复上报。
- 邮箱：本窗口没有新的「走到邮箱坐标旁但没看到邮箱」，已在 22:55 报过 core low，不重复。
- 指导冲突：directives A 组「队员离队长 >100 码时不开怪」与本角色的「赶路时看到队友战斗就停下协助」仍有差异，已多次上报，本次不重复。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，无需 py_compile。
- 上报：report.json 本次无新增。memory.md 无新教训，未改。
- 应用的指导：[g1]（code 70/141 不改 ROTATION）、[g2] 未触发、[g3] 未触发（无连续 out_of_range）、[g5] 未触发（无主动开怪或闷棍）、[g6] 复核未新增、[g7] 复核未新增。

## 2026-11-20 15:23 UTC（23:23 本地，第九十五次运行）
- 数据：kpi.json 生成于 23:20。近15分钟 22 战 22 杀、0 死、经验 3384/时、cast_fails 0、errors 0。近60分钟 68 战 68 杀、0 死、经验 2947/时、金币 3752 铜/时（卖物品 3603 铜），dmg_taken 929，cast_fails 5（Sinister Strike code 141 ×2、Sinister Strike bad_target ×1、Gouge facing ×1、Gouge no_power ×1）。api 129 次/分（look 48、status 36、inventory 13），日志是协助、拾取、卖物、邮件交替，不是空转。
- 账本：近60分钟收入 3728 铜，支出 0，没有新消费问题。
- 判断：0 死、经验和金币稳定，REST_HP=55、BEHIND_TARGET=True 没有调整依据，不改代码。施法失败都是一次性或潜行/能量/距离条件，不是 ROTATION 问题 [g1]。
- 新出现（仅记入 journal，不上报）：23:18:40 Sinister Strike 连续 3 次返回「you are disarmed」（被缴械状态，属于控制效果，不是技能问题）；23:19:51 Gouge 返回「spell not ready (on cooldown)」，属正常冷却；23:19:38 拾取 Harvest Watcher 因距离 19 码失败，属拾取距离问题，影响小。
- 指导对照：[g1] 23:09:16 Eviscerate code 70 为单次，不改 ROTATION。[g2] 本窗口无灵魂医者复活，未触发。[g3] 无连续 out_of_range 失败，未触发。[g5] 本窗口没有主动开怪或闷棍，只有协助，未触发。[g6] 21:56 之后没有新的「[死亡循环] 原地等队长」，不重复上报。[g7] 23:10:24 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，按 g7 为已报过的误判，不重复上报。
- 不重复上报的已知项：协助行为与 directives A 组「队员离队长 >100 码不单独协助」的差异（已多次上报）；邮箱坐标 [-10642, 1193, 35] 偏差（22:55 已报 core low）。
- 指导冲突：无新冲突。
- 改动：无。bot/roles/Linyeshthree.py 未动（224 字节，修改时间 Nov 18），未建 versions 备份，无需 py_compile。
- 上报：report.json 本次无新增。memory.md 无新教训，未改。
- 应用的指导：[g1]、[g2]、[g3]、[g5]、[g6]、[g7]（均为复核或未触发）。

## 2026-11-20 15:33 UTC（23:33 本地，第九十六次运行）
- 数据：kpi.json 生成于 23:30，之后的死亡未计入。23:30 前近60分钟 62 战 62 杀、0 死、经验 2571、金币 4085 铜（卖物品 3940），cast_fails 2（Sinister Strike code 141 ×1、bad_target ×1）。23:32:01 本角色死亡一次，kpi 下次生成时才会更新。
- 死亡：23:31:53 队长 Linyeshone、23:32:01 本角色、23:33:31 Linyeshfour 三人先后在 Riverpaw 营地北段（(-10821,1320)–(-10817,1326)）被 Riverpaw Bandit / Brute 围攻死亡。23:32:01 死亡后正常写了死亡记录并释放灵魂（21:43 的「未释放灵魂」问题本次未出现）。23:32:48 在尸体旁有 5 只敌对怪，复活后 23:32:58 用绷带回血，未再死。
- 判断：死因是配合 / 公共代码，不是本角色参数。23:30:29 在离队长 97 码时赶去协助，之后随队长进入营地内部战斗。23:15 的回避圈（圆心 (-10850,1160)、半径 150 码）只到 y≈1310，三人死亡点在 156–169 码，圈外。REST_HP=55、BEHIND_TARGET=True 没有调整依据，不改代码。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 新增 1 条 party / high（回避圈未覆盖营地北段）。协助进入营地的问题已在 21:03 报为 core high，本次不重复。
- 指导对照：[g1] 23:09:16 Eviscerate code 70 为单次 NO_COMBO_POINTS，不改 ROTATION。[g2] 复活方式为尸体处复活，未触发。[g3] 无连续 out_of_range，未触发。[g5] 本窗口只有协助，无主动开怪或闷棍，未触发。[g6] 本窗口无「死亡循环 原地等队长」，未触发。[g7] 23:10:24 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，按 g7 为已报过的误判，不重复上报。
- 已知冲突（不重复上报）：赶路中看到队友战斗就停下协助，与 directives A 组「队员离队长 >100 码不单独协助」不一致（23:27:51 在 143 码、23:30:29 在 97 码都赶去协助）。
- 应用的指导：[g1]、[g2]、[g3]、[g5]、[g6]、[g7]（均为复核或未触发）。
## 2026-11-20 15:43 UTC（23:43 本地，第九十七次运行）
- 数据：kpi.json 生成于 23:40。近15分钟 6 战 4 杀、2 死（均为 23:31–23:33 Riverpaw 营地围攻）、经验 716/时、金币 444/时、cast_fails 0、errors 0。近60分钟 53 战 51 杀、2 死、经验 2195/时、金币 4154 铜/时（卖物品 4029 铜），dmg_taken 865，cast_fails 1（Sinister Strike bad_target ×1）。api 46 次/分，日志是协助、拾取、卖物、烹饪交替，不是空转。
- 死亡（23:31–23:43 窗口）：23:32:01 本角色在 Riverpaw 营地北段（(-10817.7,1326.2)）被围攻死亡，23:32:56 在尸体处复活，23:33:11 看到队友战斗后又赶去协助，23:33:31–23:33:38 在 (-10817.6,1311.7) 从 100% 掉到 0 约 6 秒，死因同为 Riverpaw Brute / Bandit 围攻。23:33:48 判定同点第 2 次死亡，改去灵魂医者 (-10559,1207) 复活，**复活时间 23:33:55**（等级 14，复活虚弱 4 分钟，窗口到 23:37:55）。复活虚弱期间没有开怪，23:34:00 有一条「evt: you died」，之后角色正常行动、绷带回血，判断是 23:33:38 那次死亡的延迟事件，不是新死亡。
- 判断：两次死亡都在营地围攻中，不是本角色参数的问题。第二次死亡时血量是 100%，REST_HP=55 不会触发撤退，所以不是阈值问题；BEHIND_TARGET 也不是原因。复活虚弱（23:33:55 之后）内没有死亡，按 g2 不用来评估 REST_HP / BEHIND_TARGET。23:33 的 party high 上报已覆盖 Riverpaw 营地回避圈不完整导致的三人死亡，本次不重复上报。「复活后尸体旁有敌对怪仍被协助逻辑拉回战场」与 21:43 已报的「尸体旁敌对怪仍复活导致再死」是同一类问题，本次只补充到 journal，不另报。
- 指导对照：[g1] 本窗口没有 code 26 / 70 失败，不改 ROTATION。[g2] 灵魂医者复活 23:33:55，复活虚弱 4 分钟，窗口内没有死亡，已按规则不用于评估参数，复活时间和死亡时间已写明。[g3] 无连续 out_of_range 失败，未触发。[g5] 本窗口只有协助和控制（Gouge 按分工），没有主动开怪或闷棍，未触发。[g6] 本窗口没有「[死亡循环] 原地等队长」，未触发。[g7] 23:40:57 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，同一小时内有 23:09:16 的 code 141 施法记录，按 g7 是已报过的误判（22:43 已报 core mid），不重复上报。
- 施法失败：近60分钟只有 Sinister Strike bad_target ×1，一次性，不改 ROTATION。
- 攻略：本窗口没有「交不了 / 刷新点走不到」或卡住日志，未补查攻略。
- 账本：近60分钟收入 4154 铜，支出 0（23:42:30 修理 257 铜在 kpi 之后，收入仍高于支出），没有新消费问题。
- 其他：23:19:38 拾取失败（19 码，too far to loot）和 23:33:42 拾取失败（32 码）属拾取距离问题，影响小，不上报。23:18:40 Sinister Strike 三次「you are disarmed」已在 23:33 记过，本次不重复。
- 改动：无。bot/roles/Linyeshthree.py 未动（内容仍为 BEHIND_TARGET=True、REST_HP=55 的初始值），未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增（23:33 party high 已覆盖；其余已报或一次性）。memory.md 加一条教训。
- 应用的指导：[g1]、[g2]、[g3]、[g5]、[g6]、[g7]（均为复核或未触发；g2 已应用）。
- 指导冲突：无新冲突。directives A 组「队员离队长 >100 码不单独协助」与赶路协助的差异仍在（23:27:51 在 143 码、23:30:29 在 97 码都赶去协助），已多次上报，本次不重复。

## 2026-11-20 23:53（本地，第九十八次运行）
- 数据：kpi.json 生成于 23:50。近60分钟 42 战 40 杀、2 死（23:31–23:33 Riverpaw 营地围攻）、经验 1670/时、金币 3877 铜/时（卖物品 4029 铜，收入 4134，支出 257 为 23:42 修理）、dmg_taken 710、cast_fails 0。近15分钟 1 战、0 死，cast_fails 0。
- 死亡：23:32:01 在 Riverpaw 营地北段（(-10817.7,1326.2)）被围攻；23:33:38 在 (-10817.6,1311.7) 从 100% 掉到 0 约 7 秒，同点第 2 次死亡，23:33:48 改去灵魂医者（(-10559,1207)）复活，23:33:55 复活，等级 14，复活虚弱 4 分钟（至 23:37:55），窗口内无死亡。按 g2 不用于评估 REST_HP / BEHIND_TARGET。两次死亡都是队友倒下后被整队围攻，死亡时 HP 不是逐步下降到阈值，REST_HP=55 无法阻止，不是参数问题。
- 判断：死因是营地选点和协助路线（已由 23:45 directives 的 Riverpaw 回避区覆盖，23:33 party high 已报），不是本角色参数。新出现：23:34–23:52 期间「看不到队长的集火目标，先回队长身边」约每分钟一次、连续约 18 分钟，中间无战斗动作，是等待/节奏问题，已报 party low。22:00 时曾疑似空转，当时只有 3 个样本，此次样本充足，才上报。
- 施法失败：本窗口无 cast_fails。23:09:16 Sinister Strike code 141、Eviscerate code 70、23:18:40 Sinister Strike disarmed、23:19:51 / 23:33:31 Gouge 冷却，均为一次性，不改 ROTATION（g1）。
- g3：无连续 out_of_range，未触发。g5：本窗口只有协助，无主动开怪或闷棍，未触发。g7：23:10:24 与 23:40:57 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，同小时内有 23:09:16 code 141 施法记录，已在 22:43 报 core（mid），本次不重复上报。
- 账本：近60分钟收入 4134 铜，支出 257，无异常消费。修理费占收入约 6%，不报。
- 攻略：没有卡住的任务日志（23:44:06 接 The Defias Brotherhood，未卡），未补查攻略。
- 改动：无。bot/roles/Linyeshthree.py 未动（REST_HP=55、BEHIND_TARGET=True），未建 versions 备份，未运行 py_compile。
- 上报：report.json 新增 1 条 party / low（队长不在视野时的空转等待）。
- 指导对照：directives A 组回避区（Riverpaw (-10840,1250) r200，到 2026-11-21 01:15）与「协助目标在回避区内不赶过去」已生效，本窗口无违反记录。「队员离队长 >100 码不单独协助」已不在当前 directives 中，原冲突条目不再重复上报。
- 应用的指导：[g1]、[g2]、[g3]、[g5]、[g7]（复核或未触发；g2 已应用）。

## 2026-11-21 00:03（本地，第九十九次运行）
- 数据：kpi.json 生成于 00:00。近60分钟 43 战 41 杀、2 死（23:32:01、23:33:38，Riverpaw 营地北段围攻，已报 party high）、经验 1585/时、金币 287 铜/时（收入 544 − 修理 257）、dmg_taken 815、cast_fails 0。近15分钟 6 战、0 死、cast_fails 0。
- 死亡：均在 23:31–23:33 营地围攻中，队长与队员先后倒下后被整队围攻。死亡时血量不是逐步降到 REST_HP=55 以下，阈值无法阻止。复活虚弱（23:33:55 起 4 分钟，至 23:37:55）内无死亡。判断：营地选点和协助路线问题，不是本角色参数。23:45 directives 的回避区（(-10840,1250) 半径 200）已覆盖，本次不重复上报。
- 空转：23:34–23:52 的「看不到队长的集火目标，先回队长身边」已在 23:53 报 party low。23:53 之后日志中未见新的同类消息（最后一次在 23:52:44），未新增上报。
- 施法失败：窗口内仅 23:09:16 Sinister Strike code 141、Eviscerate code 70（NO_COMBO_POINTS）、23:18:40 Sinister Strike disarmed、23:19:51 / 23:33:31 Gouge 冷却，均一次性。code 26 未出现。不改 ROTATION（g1）。
- 00:00:22 采集 Coyote 报「couldn't start gathering — be in range and out of combat」，随后 Skinning interrupted 两次，影响小，不上报。
- g3：无连续 out_of_range，未触发。g5：窗口内只有协助和控制，没有主动开怪或闷棍，未触发。g7：23:40:57 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，同小时内有 23:09:16 code 141 施法记录，已在 22:43 报 core（mid），本次不重复上报。
- 攻略：没有卡住的任务日志，未补查攻略。
- 账本：近60分钟收入 544 铜、支出 257 铜（修理），无异常消费。修理费占收入约 47%，但主要来自营地两次死亡后的修理，已由死亡问题覆盖，不另报。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]、[g2]、[g3]、[g5]、[g7]（复核或未触发；g2 已应用）。
- 指导冲突：无。

## 2026-11-21 00:13（本地，第一百次运行）
- 数据：kpi.json 生成于 00:10。近60分钟 37 战 35 杀、2 死（23:32:01、23:33:38，Riverpaw 营地北段围攻，已报 party high 和 core high）、经验 1263/时、金币 283/时（收入 540，支出 257 为 23:42 修理）、dmg_taken 776、cast_fails 1（Skinning interrupted，非技能失败）。近15分钟 9 战 9 杀、0 死、cast_fails 0、errors 0。
- 死亡：均为 23:31–23:33 营地围攻，23:33:55 灵魂医者复活，复活虚弱（至 23:37:55）内无死亡。23:45 directives 的回避区（(-10840,1250) 半径 200）生效后，00:00 之后无营地死亡。判断：不是本角色参数问题，不重复上报。
- 空转：23:52:44 之后日志中没有再出现「看不到队长的集火目标」，party low 已报，不重复上报。
- 施法失败：00:11:17 Sap 返回 code 102（目标在战斗中），单次，不改。00:00:29 Skinning interrupted 单次。code 26 / 70 本窗口未出现。
- g5：00:08:44 对 Defias Trapper（离拉怪目标 9 码）、00:10:40 对 Defias Smuggler（6 码）潜行闷棍，已按规则执行，未改。
- g2：本窗口无灵魂医者复活，未触发。g3：无连续 out_of_range，未触发。g6：无「[死亡循环] 原地等队长」，未触发。
- g7：00:12:45 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，同小时内有 23:09:16 Sinister Strike code 141 施法记录，属已报过的误判（22:43 已报 core mid），不重复上报。
- 攻略：没有卡住的任务日志，未补查攻略。
- 账本：近60分钟收入 540 铜，支出 257 铜（修理），无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。
- 指导冲突：无。
- 应用的指导：[g1]、[g2]、[g3]、[g5]、[g6]、[g7]（复核或未触发；g5 已应用）。

## 2026-11-21 00:23（本地，第一百零一次运行）
- 数据：kpi.json 生成于 00:20。近60分钟 25 战 23 杀、2 死（23:32:01、23:33:38，Riverpaw 营地北段围攻，已报 party high 和 core high）、经验 682/时、金币 232/时（收入 506，支出 257 为 23:42 修理）、dmg_taken 709、cast_fails 2（Skinning interrupted ×1，Sap code 102 ×1）。近15分钟 9 战 9 杀、0 死、dmg_taken 41、cast_fails 1（Sap 102）。
- 死亡：均在 23:31–23:33 营地围攻中，已由 23:45 directives 的 Riverpaw 回避区覆盖。23:34 之后到现在没有新死亡。不是本角色参数问题，不重复上报。
- 施法失败：00:11:17 Sap 返回 code 102（目标已在战斗中），单次，属潜行闷棍时机问题，样本不足，不改。00:21:55 Sinister Strike 返回 invalid target，先 target 再重试仍失败，单次，不是 out_of_range，不触发 g3，不改 ROTATION。code 26 / 70 本窗口未出现（g1 复核）。
- 空转：「看不到队长的集火目标，先回队长身边」仍每隔约 1 分钟出现，已在 23:53 报 party low，directives 也已给出换刷怪点的处理，本次不重复上报。api 128 次/分，主要是 look / inventory / status，属于这一空转。
- 统计：「这场没记：一直没在视野里看到目标」多次出现，kpi 的战斗场次可能偏少，只作为估算的注意事项，不据此调参。
- 判断：近60分钟战斗 25 场，未达到 directives 要求的 ≥15 场且问题在自身参数上的条件，参数没有依据调整。REST_HP=55 与 BEHIND_TARGET=True 维持初始值。
- 指导对照：[g1] 无 code 26/70，复核。[g2] 窗口内没有灵魂医者复活，未触发。[g3] 无连续 out_of_range，未触发。[g5] 00:08:44 与 00:10:40 两次潜行闷棍按规则执行；00:11:17 那次 Sap 返回 102，已记录。[g7] 00:12:45 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，同小时内有 23:09:16 code 141 施法记录，属已报过的误判（22:43 已报 core mid），不重复上报。[g8] 空转已报 party，不重复。
- 攻略：没有卡住的任务日志，未补查攻略。
- 账本：近60分钟收入 506 铜，支出 257 铜（修理），无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]、[g2]、[g3]、[g5]、[g7]、[g8]（复核或未触发）。
- 指导冲突：无。

## 2026-11-21 00:30
- 数据：近60分钟 26 战 24 杀，经验 610/时（近15分钟 8 战 8 杀、568/时），DPS 估算 4.7（近15分钟 3.8），2 死（23:32:01、23:33:38，均在 Riverpaw 营地被 Riverpaw Brute + Riverpaw Bandit 围攻），承伤 728，errors 0，14 级，在 Westfall。近60分钟收入 148 铜、修理 257 铜，净 -109 铜。api 140 次/分（look 59、inventory 33、status 25），主要是赶路和看队长，未见空转。
- 日志：23:18:40 Sinister Strike 连续 3 次「you are disarmed」失败（被缴械，非本角色参数）；00:00 与 00:25 Skinning 被打断；00:08:44、00:10:40 按 g5 潜行闷棍 Defias Trapper（9 码）与 Defias Smuggler（6 码）；00:11:17 对 Defias Smuggler 的 Sap 报 code 102 TARGET_AFFECTING_COMBAT，即闷棍目标已进入战斗，单次。2 次死亡的 hp 曲线都是 100 直接掉到 0（约 30 秒内），不是休息阈值问题。
- 判断：近60分钟 26 战 ≥15，但死亡来自营地围攻和队伍拉怪范围（P75/回避区，已在 23:53 前的 report 里立项：回避圈不覆盖 y 1310 以北）。REST_HP=55 不是原因；BEHIND_TARGET=True 的绕背与死亡无直接关系。Sap 的 102 错误是单次，目标是闷棍后才进入战斗，不改参数。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，未运行 py_compile。
- 消费：修理 257 铜超过本时段收入 148 铜，原因是 Riverpaw 死亡后的修理。与 21:53、22:03 已报 party 的「修理费超收入」为同一问题，不重复上报。
- 上报：report.json 本次无新增（营地围攻、回避区范围、空转、Sap 单次错误均已在前面记录中）。
- 应用的指导：[g5]（00:08、00:10 闷棍生效；00:11 Sap 失败单次）。[g1] 检查：本窗口 cast fail 为 disarmed、Skinning interrupted、Sap 102，不是 code 26/70，不改 ROTATION。[g2] 未用：两次死亡都不是灵魂医者复活后的短时间死亡。
- 指导冲突：无。

## 2026-11-21 00:43（本地，第一百零二次运行）
- 数据：kpi.json 生成于 00:40。近60分钟 27 战 27 杀、0 死、经验 634/时、金币 -216/时（收入 41，支出 257 为 23:42 修理）、dmg_taken 245、dps_est 4.8、cast_fails 3（Skinning interrupted ×2，Sap 102 ×1）。近15分钟 8 战 8 杀、0 死、dmg_taken 69、cast_fails 1（Skinning interrupted）。api 127 次/分（look 49、inventory 27、status 20）。
- 死亡：窗口内无死亡，23:33 之后无营地死亡，回避区生效。不调参。
- 空转：最后一次「看不到队长的集火目标」为 23:52:44，已报 party，本窗口未再出现，不重复上报。
- 施法失败：00:11:17 Sap 102 单次（闷棍目标已进入战斗）；Skinning interrupted 两次（00:00:29、00:25:26）。code 26 / 70 本窗口未出现，g1 复核，不改 ROTATION。00:21:55、00:25:06、00:40:00 三次 Sinister Strike「invalid target」重选后仍失败，但 kpi 的 cast_fails_by_reason 未计入，已新增 report（core low）。g3：无连续 out_of_range，未触发。
- 统计：「这场没记：一直没在视野里看到目标」本窗口 7 次，kpi 战斗场次偏低，已新增 report（core low）。调参不以场次为准。
- g5：00:08:44、00:10:40 两次潜行闷棍按规则执行。
- g7：00:12:45 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，同小时内有 23:09:16 code 141 施法记录，属已报过的误判（22:43 已报 core mid），不重复上报。
- g8：空转已报 party（23:53），不重复。
- g2：窗口内无灵魂医者复活，未触发。
- 攻略：没有卡住的任务日志，未补查攻略。
- 账本：近60分钟收入 41 铜，支出 257 铜（23:42 修理），无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，未运行 py_compile。
- 上报：report.json 新增 2 条 core / low（统计漏记、invalid target 失败未计数）。
- 指导冲突：无。
- 应用的指导：[g1]、[g2]、[g3]、[g5]、[g7]、[g8]（复核或未触发；g5 已应用）。

## 2026-11-21 00:53（本地，第一百零三次运行）
- 数据：kpi.json 生成于 00:50。近60分钟 29 战 29 杀、0 死、经验 728/时、金币 54 铜/时（收入 54，支出 0）、dmg_taken 328、dps_est 4.7、cast_fails 3（Skinning interrupted ×2，Sap 102 ×1）。近15分钟 7 战 7 杀、0 死、dmg_taken 163、cast_fails 0。api 136 次/分（look 62、inventory 29、status 25），与已报 party 的 g8 空转为同一问题，不重复上报。
- 死亡：最近一次死亡 23:33:38（Riverpaw 营地围攻，已报），之后 0 死。
- 施法失败：窗口内没有 code 26 / 70，g1 复核，不改 ROTATION。00:11:17 Sap 102 单次（闷棍目标已进入战斗）。Sinister Strike invalid target 三次（00:21:55、00:25:06、00:40:00）已在 P150 报过，不重复上报。
- 统计：「这场没记：一直没在视野里看到目标」本窗口 5 次，已在 report（core low）和 directives 中记过，不重复上报。
- 技能：00:12:45、00:43:35 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，与 23:09 施法记录矛盾，属已报过的误判（22:43 已报 core mid），不重复上报。
- 判断：近60分钟战斗 29 场 ≥15，但指标正常，没有问题出在本角色参数上，REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 攻略：没有卡住的任务日志，未补查攻略。
- 账本：近60分钟收入 54 铜，支出 0，无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]（复核，无 code 26/70）、[g2]（未触发，窗口内无灵魂医者复活）、[g3]（未触发，无连续 out_of_range）、[g5]（00:08:44、00:10:40 闷棍按规则执行，00:11:17 Sap 102 单次）、[g8]（空转已报 party，不重复）。
- 指导冲突：无。

## 2026-11-21 01:03（本地，第一百零四次运行）
- 数据：kpi.json 生成于 01:00。近60分钟 26 战 26 杀、0 死、经验 653/时、金币 40/时（收入 41，支出 0）、dmg_taken 223、dps_est 4.9、cast_fails 5（Skinning interrupted ×3，Sap 102 ×1，Sinister Strike invalid target ×1）。近15分钟 4 战 4 杀、0 死、cast_fails 2。api 133 次/分（look 60、inventory 37、status 20）。
- 死亡：最近一次死亡仍是 23:33:38（Riverpaw 营地围攻，已报），之后 0 死。
- 施法失败：窗口内没有 code 26 / 70，g1 复核，不改 ROTATION。Skinning interrupted 为采集时被打断，单次性，不是参数问题。Sinister Strike invalid target 的第 4 次出现（00:58:15），与 00:21:55、00:25:06、00:40:00 同类，已在 P150 报过，kpi 仍只计 1 次，不重复上报。
- 空转：api 以 look / inventory / status 为主，与已报 party 的 g8 空转为同一问题，不重复上报。
- 统计：「这场没记」本窗口 3 次（00:28:56、00:38:28、00:45:30 之后同类），已报 core（low），不重复上报。
- 技能：00:43:35 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，与已学记录矛盾，已报过（22:43 core mid），不重复上报。
- 判断：近60分钟战斗 26 场 ≥15，0 死，cast_fails 无连续 out_of_range，REST_HP=55、BEHIND_TARGET=True 不是问题来源，维持初始值，不调参。
- 指导对照：[g1] 复核，无 code 26/70。[g2] 未触发，窗口内无灵魂医者复活。[g3] 未触发，无连续 out_of_range。[g5] 本窗口没有新的闷棍记录，未触发。[g8] 空转已报 party，不重复。
- 攻略：没有卡住的任务日志，未补查攻略。
- 账本：近60分钟收入 41 铜，支出 0，无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，py_compile 通过（未改动，仅复核）。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]、[g2]、[g3]、[g5]、[g8]（复核或未触发；g8 已应用）。
- 指导冲突：无。

## 2026-11-21 01:13（本地，第一百零五次运行）
- 数据：kpi.json 生成于 01:10。近60分钟 23 战 23 杀、0 死、经验 600/时、金币 34 铜/时（收入 34，支出 0）、dmg_taken 223、dps_est 4.7、cast_fails 5（Skinning interrupted ×2，Sinister Strike invalid target ×2，Sap 102 ×1）。近15分钟 3 战 3 杀、0 死、cast_fails 3。api 151 次/分（look 63、inventory 45、status 22）。
- 死亡：近60分钟 0 死，最近一次死亡仍是 23:33:38（Riverpaw 营地围攻，已报）。
- 施法失败：没有 code 26 / 70 / out_of_range，g1、g3 复核，不改 ROTATION。Sinister Strike invalid target 的 01:06:29、01:12:30 两次重选后仍失败，与已报 P150 同类，不重复上报。
- 统计：「这场没记」01:06、01:12 各一次，已在 report（core low）中记过，不重复上报。
- 空转：api 以 look / inventory / status 为主，与已报 party 的 g8 空转为同一问题，不重复上报。
- 判断：近60分钟战斗 23 场 ≥15，0 死，经验 600/时（较上次 653/时 的波动在正常范围内，不到 30% 下降）。REST_HP=55、BEHIND_TARGET=True 不是问题来源，维持初始值，不调参。
- 攻略：没有卡住的任务日志，未补查攻略。
- 账本：近60分钟收入 34 铜，支出 0，无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，py_compile 未运行（未改动）。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]（复核，无 code 26/70）、[g2]（未触发，窗口内无灵魂医者复活）、[g3]（未触发，无连续 out_of_range）、[g5]（本窗口无新的闷棍记录）、[g8]（空转已报 party，不重复）。
- 指导冲突：无。

## 2026-11-21 01:24（本地，第一百零六次运行）
- 数据：kpi.json 生成于 01:20。近60分钟 23 战 23 杀、0 死、经验 613/时、金币 30/时（收入 30，支出 0）、dmg_taken 226、dps_est 4.7、cast_fails 5（Sinister Strike invalid target ×3，Skinning interrupted ×2）。近15分钟 5 战 5 杀、0 死、cast_fails 2（均为 Sinister Strike invalid target）。api 136 次/分（look 59、status 30、inventory 19）。
- 死亡：近60分钟 0 死，最近一次死亡仍是 23:33:38（Riverpaw 营地围攻，已报）。
- 施法失败：窗口内没有 code 26 / 70 / out_of_range，g1、g3 复核，不改 ROTATION。Sinister Strike invalid target 在 01:06:29、01:12:30 再次出现（重选后仍失败），与已报 P150 同类，不重复上报。Skinning interrupted 为采集被打断，单次性。
- 统计：「这场没记：一直没在视野里看到目标」01:06:35、01:12:34 两次，已在 report（core low）中记过，不重复上报。
- 技能：01:22:01 再次输出「缺技能 Sinister Strike / Expose Armor / Garrote」，与已学记录矛盾，已报过（22:43 core mid），不重复上报。
- 空转：api 以 look / status / inventory 为主，与已报 party 的 g8 空转为同一问题，不重复上报。
- 判断：近60分钟战斗 23 场 ≥15，0 死，经验 613/时（较上次 600/时 持平，较 653/时 的波动在正常范围内）。REST_HP=55、BEHIND_TARGET=True 不是问题来源，维持初始值，不调参。
- 攻略：没有卡住的任务日志（「离队长 N 码」为正常追队），未补查攻略。
- 账本：近60分钟收入 30 铜，支出 0，无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]（复核，无 code 26/70）、[g2]（未触发，窗口内无灵魂医者复活）、[g3]（未触发，无连续 out_of_range）、[g5]（本窗口无新的闷棍记录）、[g8]（空转已报 party，不重复）。
- 指导冲突：无。

## 2026-11-21 01:33（本地 01:33，第一百零七次运行）
- 数据：kpi.json 生成于 01:30。近60分钟 19 战 19 杀、1 死（01:27:11 Young Fleshripper）、经验 602/时、金币 17/时（收入 17，支出 0）、dmg_taken 232、dps_est 5.8、cast_fails 6（Sinister Strike invalid target ×4，Skinning interrupted ×2）。近15分钟 4 战 4 杀、1 死、cast_fails 2。api 135 次/分（status 35、look 35、inventory 27）。
- 死亡：01:27:11 在 Westfall (-10083, 893) 被 Young Fleshripper 击杀。之前 01:25:41 Linyeshfive、01:31:27 Linyeshtwo 也死在 (-10090, 899) 至 (-10054, 880) 一带。日志 01:29:11 出现一次「evt: you died」，紧跟 01:28:52 的尸体复活，疑似滞后事件，未计为新死亡。
- 行为：01:24:45–01:25:59 连续 5 次「赶路时被攻击，停下来战斗」，01:25:59 停在 (-10084, 895)，离 Salma Saldean 还差 150 码。赶路遇袭时 REST_HP 不生效（它只在脱战时吃东西），本角色以 37% 血量仍在赶路，之后死亡。
- 施法失败：Sinister Strike invalid target 在 01:06:29、01:12:30、01:24:13 出现（重选后仍失败），与已报 P150 同类，不重复上报。Skinning interrupted 为采集被打断，单次性。无 code 26 / 70 / out_of_range，g1、g3 复核，不改 ROTATION。
- 统计：「这场没记」01:06:35、01:12:34，已在 report（core low）中记过，不重复上报。「缺技能 Sinister Strike」01:22:01 再次出现，与已学记录矛盾，已报（22:43 core mid），不重复上报。
- 空转：api 以 status / look / inventory 为主，与已报 party 的 g8 空转为同一问题，不重复上报。
- 判断：近60分钟战斗 19 场 ≥15，死亡源于赶路遇怪群的路线问题，不是 REST_HP / BEHIND_TARGET 的参数问题。维持初始值，不调参。
- 攻略：没有卡住的任务（Salma Saldean 交任务路线在"没走到"里，属于路线问题，已写入 core high），未补查攻略。
- 账本：近60分钟收入 17 铜，支出 0，无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，py_compile 通过（仅复核）。
- 上报：report.json 新增 1 条（scope core，severity high）：赶往 Salma Saldean 的路线穿过 Young Fleshripper 怪群，赶路遇袭只会停下战斗。
- 应用的指导：[g1]（复核，无 code 26/70）、[g2]（未触发，无灵魂医者复活）、[g3]（未触发，无连续 out_of_range）、[g5]（本窗口无新的闷棍记录，未触发）、[g8]（空转已报 party，不重复）。
- 指导冲突：无。

## 2026-11-21 01:43（本地，第一百零八次运行）
- 数据：kpi.json 生成于 01:40。近60分钟 18 战 18 杀、1 死（01:27:11 Young Fleshripper，已报 core high）、经验 569/时、金币 10/时（收入 15，支出 0）、dmg_taken 202、dps_est 7.6、cast_fails 7（Sinister Strike invalid target ×4，Skinning interrupted ×2，Eviscerate code 70 ×1）。近15分钟 5 战 5 杀、1 死（同上）、cast_fails 2。api 114 次/分（look 58、inventory 23、status 20）。
- 死亡：本角色近60分钟仅 01:27:11 一次。01:34:51（Coyote Packleader）与 01:38:53（Young Fleshripper）死的是 Linyeshtwo（坦克），不是本角色。
- 施法失败：Sinister Strike invalid target 在 01:06:29、01:12:30、01:24:13 出现，与已报 P150 同类，不重复上报。01:34:54 Eviscerate code 70（NO_COMBO_POINTS，g1 对照 spell_fail_codes.json 复核）单次出现，推测是前面 Sinister Strike 失败未加连击点所致，不改 ROTATION。Skinning interrupted 为采集被打断，单次性。
- 统计：近60分钟没有新的「这场没记」，不重复上报。「缺技能 Sinister Strike」01:22:01 再次出现，已报（22:43 core mid），不重复上报。
- 判断：近60分钟战斗 18 场 ≥15，本角色 0 死的时段较长，唯一死亡源于赶路遇怪群，已报 core high。REST_HP=55、BEHIND_TARGET=True 不是问题来源，维持初始值，不调参。
- 配合：坦克 Linyeshtwo 01:34、01:38 两次在离队 131–165 码处被怪杀死，属于掉队单人作战，新上报 party（mid）。
- 攻略：没有卡住的任务（Salma Saldean 路线问题已报 core high），未补查攻略。
- 账本：近60分钟收入 15 铜，支出 0，无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，未运行 py_compile。
- 上报：report.json 新增 1 条（scope party，severity mid）：坦克 Linyeshtwo 01:34、01:38 掉队单人死亡。
- 应用的指导：[g1]（复核 code 70 与 code 26，无 code 26，单次 code 70）、[g2]（未触发，无灵魂医者复活）、[g3]（未触发，无连续 out_of_range）、[g5]（未触发，窗口内无闷棍记录，上次闷棍在 00:08–00:10）、[g8]（未触发，窗口内无「看不到队长的集火目标」）。
- 指导冲突：无。directives 中 Linyeshtwo 的条目仍有效（参数不动、绷带事项），本次上报的是新的掉队死亡。

## 2026-11-21 01:53（本地，第一百零九次运行）
- 数据：kpi.json 生成于 01:50。近60分钟 18 战 18 杀、1 死（01:27:11 Young Fleshripper，已报 core high）、经验 536/时（上次 569/时，下降约 6%，在波动内）、金币 3/时（收入 3 铜，支出 0）、dmg_taken 108、dps_est 7.8、cast_fails 7（Sinister Strike invalid target ×4，Skinning interrupted ×2，Eviscerate code 70 ×1）。近15分钟 5 战 5 杀、0 死、cast_fails 0。api 36 次/分（status 15、look 7）。
- 死亡：本角色近60分钟仅 01:27:11 一次。01:34:51（Coyote Packleader）与 01:38:53（Young Fleshripper）死的是 Linyeshtwo（坦克），不是本角色。
- 施法失败：Sinister Strike invalid target 在 00:58、01:06、01:12、01:24 出现，与已报 P150 同类，不重复上报。01:34:54 Eviscerate code 70（SPELL_FAILED_NO_COMBO_POINTS，g1 对照 spell_fail_codes.json 复核）单次，与前面 Sinister Strike 失败未加连击点相符，不改 ROTATION。Skinning interrupted 为采集被打断，单次性。窗口内无 code 26 / 141 / out_of_range。
- 统计：「这场没记」在 00:45–01:45 多次出现，已在 00:43 报 core（low），不重复上报。「缺技能 Sinister Strike」00:43、01:22 再次出现，已报（22:43 core mid），不重复上报。
- 判断：近60分钟战斗 18 场 ≥15，唯一死亡源于赶路遇怪群的路线问题，已报 core high。REST_HP=55、BEHIND_TARGET=True 不是问题来源，维持初始值，不调参。
- 配合：坦克掉队单人死亡已报 party（mid，01:43），本轮没有新的配合问题。
- 攻略：没有卡住的任务（日志中仅有「离队长 N 码」的正常追队），未补查攻略。
- 账本：近60分钟收入 3 铜，支出 0，无异常消费。日志 01:50:21 卖出 7 组拾取物给 Christopher Hewen（余额 929106 铜），在 kpi 生成之后，不计入本窗口。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]（复核 code 70 与 26，本窗口无 code 26）、[g2]（未触发，01:28:52 为尸体复活，不是灵魂医者复活）、[g3]（未触发，无 out_of_range）、[g5]（未触发，最近一次闷棍在 00:08–00:10，已超出 60 分钟窗口）、[g8]（未触发，窗口内无「看不到队长的集火目标」）。
- 指导冲突：无。directives 中 Linyeshthree 的条目（赶路遇攻击并入 P154、调参以击杀数和经验为准）已遵循。

## 2026-11-21 02:03（本地，第一百一十次运行）
- 数据：kpi.json 生成于 02:00。近60分钟 16 战 16 杀、1 死（01:27:11 Young Fleshripper，已报 core high）、经验 476/时（上次 536/时，下降约 11%，样本仍小）、金币 409 铜/时（收入 408，支出 0）、dmg_taken 108、dps_est 8.0、cast_fails 5（Sinister Strike invalid target ×3，Skinning interrupted ×1，Eviscerate code 70 ×1）。近15分钟 3 战 3 杀、0 死、cast_fails 0。api 139 次/分（look 64、inventory 31、status 26），上次为 36 次/分。
- 死亡：本角色近60分钟仅 01:27:11 一次，原因与路线已报 core high，不重复上报。
- 施法失败：Sinister Strike invalid target 与 01:06、01:12、01:24 同类，已报过，不重复上报。Eviscerate code 70（SPELL_FAILED_NO_COMBO_POINTS）单次，与前面 Sinister Strike 失败未加连击点相符，不改 ROTATION。Skinning interrupted 为采集被打断，单次性。窗口内无 code 26 / 141 / out_of_range。
- 日志：01:55 之后没有新的 [a3] 战斗或报错记录，直到 02:03 无异常。「缺技能 Sinister Strike」在 01:55 再次出现，已在 22:43 报 core（mid），不重复上报。
- 判断：近60分钟战斗 16 场 ≥15，参数问题未见。死亡源于赶路遇怪群，属公共路线问题，已报。REST_HP=55、BEHIND_TARGET=True 不是问题来源，维持初始值，不调参。
- 空转：api 调用 139 次/分，但近15分钟只有 3 战。日志里没有「看不到队长的集火目标」，原因未查清（不是 g8 的那种循环），本次只记在这里，不上报。若下轮仍高于 100 次/分且无战斗，再查 brain 的空闲循环。
- 配合：本窗口没有新的掉队或坦克死亡记录，不新增 party 上报。
- 攻略：没有卡住的任务信号（日志无「交不了 / 刷新点走不到」类记录），未补查攻略。Salma Saldean 路线问题已报 core high。
- 账本：近60分钟本角色收入 408 铜（其中卖物品 406、拾取 2），支出 0，无异常消费。ledger.jsonl 中 01:53 的修理 773 铜属于 Linyeshtwo，不计入本角色。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份。py_compile 通过（仅复核）。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]（复核 code 70 与 26，本窗口无 code 26）、[g2]（未触发，无灵魂医者复活，01:28:52 为尸体复活）、[g3]（未触发，无 out_of_range）、[g5]（未触发，窗口内无闷棍记录，日志中仅 2 条旧的「潜行过去闷棍」不在本窗口）、[g8]（未触发，窗口内无「看不到队长的集火目标」）。
- 指导冲突：无。directives 中 Linyeshthree 的条目（赶路遇攻击并入 P154、调参以击杀数和经验为准）已遵循。

## 2026-11-21 02:15（本地，第一百一十一次运行）
- 数据：kpi.json 生成于 02:10。近60分钟 17 战 17 杀、1 死（01:27:11 Young Fleshripper，已报 core high）、经验 487/时（上次 476/时）、金币 413 铜/时（收入 412：卖物品 406、拾取 2，支出 0）、dmg_taken 108、dps_est 7.8、cast_fails 4（Sinister Strike invalid target ×2，Skinning interrupted ×1，Eviscerate code 70 ×1）。近15分钟 3 战 3 杀、0 死、cast_fails 0。api 122 次/分（look 64、inventory 25、status 22），上次为 139 次/分。
- 死亡：本角色近60分钟仅 01:27:11 一次，路线问题已在 01:33 报 core high，不重复上报。
- 施法失败：Sinister Strike invalid target 与已报 P150 同类，不重复上报。Eviscerate code 70（SPELL_FAILED_NO_COMBO_POINTS）单次，日志译名与连击点不足相符，未改 ROTATION。Skinning interrupted 为采集被打断，单次性。
- 空转：上次留下的待查项（空闲时 api 超过 100 次/分）本窗口有战斗，不是空闲循环。日志「看不到队长的集火目标」最后一次在 23:52:44，已超出窗口，g8 未触发。api 偏高与战斗和拾取/背包检查相关，不再追查。
- 统计：「这场没记」01:33:35、01:45:38、02:06:05 再次出现，已在 00:43 报 core（low），不重复上报。「缺技能 Sinister Strike」01:55:24 再次出现，与已学记录矛盾，已在 22:43 报 core（mid），不重复上报。
- 判断：近60分钟战斗 17 场 ≥15，死亡源于赶路遇怪群的路线问题，不是 REST_HP / BEHIND_TARGET 的参数问题。维持初始值，不调参。
- 配合：本窗口没有新的掉队或坦克死亡，不新增 party 上报。
- 攻略：没有卡住的任务（日志无「交不了 / 刷新点走不到」类记录），未补查攻略。
- 账本：近60分钟收入 412 铜，支出 0，无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份。
- 上报：report.json 本次无新增。
- 应用的指导：[g1]（以日志译名核对 code 70，无 code 26）、[g2]（未触发，01:28:52 为尸体复活）、[g3]（未触发，本窗口无 ERR out of range 且距离 <5 码的记录）、[g5]（未触发，最近一次闷棍在 00:08–00:11，已超出窗口）、[g8]（未触发，最近一次「看不到队长」在 23:52）。
- 指导冲突：无。directives 中 Linyeshthree 的条目（赶路遇攻击并入 P154、调参以击杀数和经验为准）已遵循。

## 2026-11-21 02:23（本地，第一百一十二次运行）
- 数据：kpi.json 生成于 02:20。近60分钟 19 战 19 杀、1 死（01:27:11 Young Fleshripper，已报 core high）、经验 514/时（上次 487/时，上升约 6%）、金币 413 铜/时（收入 412：卖物品 406、拾取 2，支出 0）、dmg_taken 64、dps_est 6.9、cast_fails 6。近15分钟 8 战 8 杀、0 死、经验 652/时、cast_fails 3。api 142 次/分（look 62、inventory 36、status 23），上次为 122 次/分。
- 死亡：本角色近60分钟仅 01:27:11 一次，路线问题已报 core high，不重复上报。
- 施法失败：Sinister Strike invalid target（近15分钟 2 次，日志 02:15:50、02:17:23、02:22:12、02:23:25 可见）与已报 P150 同类，不重复上报。Eviscerate code 70（SPELL_FAILED_NO_COMBO_POINTS）只在 01:34:54 出现一次，窗口外。Skinning interrupted 为采集被打断，单次。窗口内无 code 26、无 ERR out of range。
- 空转：api 142 次/分，但近15分钟有 8 场战斗，不是空闲循环（上次留下的待查项已消除）。日志中 02:05–02:23 的 look/inventory 调用与战斗和拾取检查相符，不再追查。
- 统计：「这场没记：一直没在视野里看到目标」在 02:06、02:15、02:22 再次出现，已在 00:43 报 core（low），不重复上报。「缺技能 Sinister Strike」最后一次在 01:55:24，与已学记录矛盾，已在 22:43 报 core（mid），不重复上报。
- 判断：近60分钟战斗 19 场 ≥15，死亡只有赶路遇怪群那一次，参数问题未见。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口没有新的掉队或坦克死亡，不新增 party 上报。小队 advice 与 directives 中给 Linyeshthree 的条目（赶路遇攻击并入 P154、调参以击杀和经验为准）已遵循。
- 攻略：没有卡住的任务（日志无「交不了 / 刷新点走不到」类记录），未补查攻略。
- 账本：近60分钟收入 412 铜，支出 0，无异常消费。修理和拾取无异常。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 本次未改动（参数和教训无变化）。
- 应用的指导：[g1]（以日志译名核对 code 70 为 SPELL_FAILED_NO_COMBO_POINTS，无 code 26）、[g2]（未触发，无灵魂医者复活，01:28:52 为尸体复活）、[g3]（未触发，无 ERR out of range 记录）、[g5]（未触发，本窗口日志无闷棍记录）。
- 指导冲突：无。

## 2026-11-21 02:33（本地，第一百一十三次运行）
- 数据：kpi.json 生成于 02:30。近60分钟 24 战 24 杀、0 死（上次死亡 01:27:11 已超出窗口）、经验 566/时（上次 514/时，上升约 10%）、金币 423 铜/时（收入 422：卖物品 406、拾取 12，支出 0）、dmg_taken 39、dps_est 7.3、cast_fails 7。近15分钟 12 战 12 杀、0 死、经验 948/时、cast_fails 5。api 115 次/分（status 36、look 30、inventory 22），近期有战斗，不是空闲循环。
- 施法失败：近15分钟 5 次全部是 Sinister Strike invalid target（日志 02:15:50、02:17:23、02:22:12、02:23:25、02:26:18、02:30:36、02:32:56），与已报 P150 同类，不重复上报。Eviscerate code 70（SPELL_FAILED_NO_COMBO_POINTS）只在 01:34:54 出现一次，窗口外。Skinning interrupted 为采集被打断，单次性。窗口内无 code 26、无 ERR out of range，g3 未触发。
- 死亡：deaths.jsonl 本角色最后一条是 01:27:11，本窗口无死亡。
- 战斗：02:30:15 潜行闷棍 Murloc Coastrunner（离拉怪目标 10 码）正常执行，g5 生效。
- 日志问题：「缺技能 Sinister Strike」02:29:30 再次出现，与已学记录矛盾，已在 22:43 报 core（mid），不重复上报。「赶路时看到队友在战斗，停下来协助」多次出现，已并入 P154，不重复上报。
- 新问题：拾取失败「too far to loot」（02:30:45 Murloc Raider 19 码、02:30:49 Murloc Coastrunner 18 码、02:33:21 17 码、02:33:25 19 码；同时间段 a2、a4 也有 13–26 码的同类失败）。拾取前没有先走到尸体旁，属于公共拾取逻辑，上报 core（low）。本角色参数无关，不改。
- 攻略：没有卡住的任务（日志无「交不了 / 刷新点走不到」类记录），未补查攻略。
- 账本：近60分钟收入 422 铜，支出 0，无异常消费。
- 判断：近60分钟战斗 24 场 ≥15，0 死，经验和金币正常，无参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口没有掉队或坦克死亡记录，不新增 party 上报。
- 改动：无。bot/roles/Linyeshthree.py 未动（该文件只有 BEHIND_TARGET / REST_HP 两个常量，施法和拾取逻辑都在公共代码里），未建 versions 备份，未运行 py_compile。
- 上报：report.json 新增 1 条（core，拾取 too far to loot）。
- 应用的指导：[g1]（code 70 按 spell_fail_codes.json 复核，无 code 26）、[g2]（未触发，无死亡）、[g3]（未触发，无 out_of_range）、[g5]（已用，02:30:15 闷棍）。
- 指导冲突：无。directives 与 advice 中 Linyeshthree 的条目（赶路遇攻击并入 P154、调参以击杀数和经验为准）已遵循。

## 2026-11-21 02:43（本地，第一百一十四次运行）
- 数据：kpi.json 生成于 02:40。近60分钟 33 战 33 杀、0 死（上次死亡 01:27:11，已超出窗口）、经验 821/时（上次 566/时）、金币 456 铜/时（收入 455：卖物品 406、拾取 41，支出 0）、dmg_taken 144、dps_est 7.3、cast_fails 10。近15分钟 18 战 18 杀、0 死、经验 2004/时、cast_fails 5。api 128 次/分（look 38、inventory 27、status 24），近期有战斗，不是空闲循环。
- 施法失败：近60分钟 Sinister Strike invalid target 8 次、bad_target 1 次，均为「重选目标后仍失败」，与已报 P150 同类，不重复上报。Skinning interrupted 单次。窗口内无 code 26、无 ERR out of range，g1、g3 未触发。
- 死亡：本窗口无死亡。
- 控制：02:35:58 Gouge 报 ERR spell not ready (on cooldown)，单次，属于冷却时机，不改。
- 拾取：02:30–02:33 的 too far to loot 仍在，已在 02:33 报 core（low），不重复上报。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：近60分钟收入 455 铜，支出 0，无修理、无购买，无异常消费。
- 判断：近60分钟战斗 33 场 ≥15，0 死，经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。Sinister Strike 失败的根因在公共目标选择代码，本角色文件只有两个常量，无法修正。
- 配合：本窗口没有掉队或坦克死亡，不新增 party 上报。小队 advice 与 directives 中给 Linyeshthree 的条目（赶路遇攻击并入 P154、调参以击杀和经验为准）已遵循。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 未改动（参数和教训无变化）。
- 应用的指导：[g1]（code 70 与 code 26 对照 spell_fail_codes.json，本窗口无 code 26）、[g3]（未触发，无 out_of_range）、[g5]（本窗口未闷棍，最近一次 02:30:15 已在上轮记录）。[g2] 未触发（无灵魂医者复活）。
- 指导冲突：无。

## 2026-11-21 02:53（本地，第一百一十五次运行）
- 数据：kpi.json 生成于 02:50。近60分钟 33 战 33 杀、0 死（上次死亡 01:27，已超出窗口）、经验 806/时、dmg_taken 144、dps_est 7.5、cast_fails 12。近15分钟 8 战 8 杀、0 死、经验 804/时、cast_fails 2。api 120 次/分（look 44、status 27、inventory 24），有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 9 次、bad_target 1 次，Skinning interrupted 2 次。全部是「重选目标后仍失败」或一次性失败，与 P150 同类。按 g6 不改 ROTATION / BEHIND_TARGET，不单独上报，只记数量。窗口内无 code 26、无 ERR out of range。
- 死亡：本窗口无死亡。
- 控制：02:35:58 Gouge 报 ERR spell not ready（冷却），单次，不改。
- 拾取：too far to loot 仍在，已于 02:33 报 core（low），不重复上报。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：近60分钟收入 456 铜（卖物品 406、拾取 41），支出 0，无修理、无购买。kpi 的 gold_copper_gained 只统计 50 铜，与账本口径不同，本次以账本为准，无异常消费。
- 判断：近60分钟战斗 33 场 ≥15，0 死，经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口没有掉队或坦克死亡，不新增 party 上报。advice 与 directives 中给 Linyeshthree 的条目（拾取距离已报、invalid target 只记 journal、调参以击杀和经验为准）已遵循。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 未改动（参数和教训无变化）。
- 应用的指导：[g1]（施法失败对照 spell_fail_codes.json，本窗口无 code 26）、[g6]（60 分钟 invalid target 9 次 ≥8，只记数量）。[g3]（未触发，无 out_of_range）、[g5]（本窗口未见闷棍，未触发）、[g2]（未触发，无灵魂医者复活）。
- 指导冲突：无。

## 2026-11-21 03:03（本地，第一百一十六次运行）
- 数据：kpi.json 生成于 03:00。近60分钟 36 战 36 杀、0 死（上次死亡 01:31，已超出窗口）、经验 834/时、dmg_taken 144、dps_est 6.9、cast_fails 13。近15分钟 3 战 3 杀、0 死、经验 184/时、cast_fails 2。api 130 次/分（look 51、inventory 26、status 23），有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 10 次、bad_target 1 次，Skinning interrupted 2 次。invalid target 已达 g6 的 ≥8 次门槛，按 g6 不改 ROTATION / BEHIND_TARGET，不单独上报，只记数量（P150 已立项）。窗口内无 code 26、无 ERR out of range，g1、g3 未触发。
- 死亡：本窗口无死亡。
- 账本：近60分钟收入 52 铜（拾取 43、其他 9），支出 0，无修理、无购买，与 kpi 的 gold 口径一致。
- 日志：03:01:11 出现「缺技能 Sinister Strike、Expose Armor、Garrote，最近训练师超过 700 码上限」。Sinister Strike 实际能施放（失败码是 invalid target，不是未学会），与 22:43 已报 core（mid）的同一问题相同，不重复上报。Murloc 类目标「判定够不到」为常规跳过，不处理。
- 攻略：没有卡住的任务，未补查攻略。
- 判断：近60分钟战斗 36 场 ≥15，0 死，经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口没有掉队或坦克死亡，不新增 party 上报。directives 与 advice 中给 Linyeshthree 的条目（invalid target 只记 journal、调参以击杀和经验为准）已遵循。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 未改动（参数和教训无变化）。
- 应用的指导：[g1]（施法失败对照 spell_fail_codes.json，本窗口无 code 26）、[g6]（60 分钟 invalid target 10 次 ≥8，只记数量）。[g3]（未触发，无 out_of_range）、[g5]（最近 40 行 a3 日志未见闷棍，未触发）、[g2]（未触发，无灵魂医者复活）。
- 指导冲突：无。

## 2026-11-21 03:13（本地，第一百一十七次运行）
- 数据：kpi.json 生成于 03:10。近60分钟 42 战 42 杀、0 死（上次死亡 01:27，已超出窗口）、经验 983/时（上次 806/时）、金币 63 铜/时（kpi 口径；账本收入 63 铜：拾取 58、其他 5，支出 0）、dmg_taken 144、dps_est 7.2、cast_fails 15。近15分钟 9 战 9 杀、0 死、经验 956/时、cast_fails 2。api 124 次/分（look 46、status 32、inventory 15），有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 12 次、bad_target 1 次，Skinning interrupted 2 次。invalid target 已超过 g6 的 ≥8 次门槛，不改 ROTATION / BEHIND_TARGET，不单独上报，只记数量（P150 已立项）。窗口内无 code 26、无 ERR out of range，g1、g3 未触发。
- 死亡：本角色 60 分钟无死亡。03:09:14 的死亡是 Linyeshfive（法师）被 Murloc Coastrunner 围攻，不是本角色，不在本文件上报。
- 战斗标记：03:07:30、03:08:31 两次「战斗标记残留（无攻击者），继续行动」，单次且已自行恢复，不上报。
- 闷棍：近期日志最后一次潜行闷棍在 02:30:15（Murloc Coastrunner），之后未见，g5 本窗口未触发。
- 「缺技能 Sinister Strike」03:01:11 再次出现，与 22:43 已报 core（mid）的同一问题相同，不重复上报。
- 拾取：too far to loot 本窗口未出现，已报 core（low）的问题不再重复。
- 攻略：没有卡住的任务（日志无「交不了 / 刷新点走不到」类记录），未补查攻略。
- 账本：近60分钟收入 63 铜，支出 0，无修理、无购买，无异常消费。
- 判断：近60分钟战斗 42 场 ≥15，0 死，经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口本角色没有掉队，坦克 Linyeshtwo 未在本窗口死亡；小队其他人的死亡已由各自的 journal 处理，不新增 party 上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 未改动（参数和教训无变化）。
- 应用的指导：[g1]（施法失败对照 spell_fail_codes.json，本窗口无 code 26）、[g6]（60 分钟 invalid target 12 次 ≥8，只记数量）。[g3]（未触发，无 out_of_range）、[g5]（本窗口未闷棍，未触发）、[g2]（未触发，无自身灵魂医者复活或死亡）。
- 指导冲突：无。directives 与 advice 中给 Linyeshthree 的条目（拾取距离已报、invalid target 只记 journal、调参以击杀和经验为准）已遵循。

## 2026-11-21 05:05（本地，第一百一十八次运行）
- 数据：kpi.json 生成于 05:05。近60分钟 61 战 61 杀、0 死（本角色上次死亡 01:27，已超出窗口）、经验 1585/时、金币 160 铜/时（账本收入 160 铜：拾取 138、其他 22，支出 0）、dmg_taken 618、dps_est 6.7、cast_fails 20。近15分钟 23 战 23 杀、0 死、经验 2512/时、cast_fails 5。api 117 次/分（status 45、look 27），有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 15 次、Skinning interrupted 3 次、Gouge facing 1 次、Sinister Strike out_of_range 1 次（04:29:25）。invalid target 已由 bot 的 [重选目标] 逻辑处理并在 journal 只记数量（advice 与 directives 已要求，P150 已立项）。
- out_of_range 单次核对（g3）：04:29:25 的失败行只有 out_of_range，没有距离数据，无法确认是否 <5 码，g3 条件不成立，不上报、不改 ROTATION。
- 施法失败码（g1）：窗口内无 code 26 / 70，g1 未触发。
- 闷棍（g5）：近 60 分钟日志无「潜行过去闷棍」，g5 未触发。最近一次闷棍 02:30:15。
- 复活（g2）：本窗口无自身灵魂医者复活或死亡，g2 未触发。
- 拾取：too far to loot 本窗口只见已报的 core 问题，不重复上报。
- 缺技能「Sinister Strike」05:05:35 再次出现，与施法成功记录矛盾，已报 core（mid），不重复上报。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：近60分钟收入 160 铜，支出 0，无修理、无购买，无异常消费。
- 判断：近60分钟战斗 61 场 ≥15，0 死，经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口本角色没有掉队；坦克 Linyeshtwo 与队长 Linyeshone 本窗口未死亡。Linyeshfive 04:59 被 Riverpaw Gnoll 击杀，不是本角色，不在本文件上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 未改动（参数和教训无变化）。
- 应用的指导：[g1]（无 code 26/70，未触发）、[g2]（未触发）、[g3]（out_of_range 单次且无距离数据，未触发）、[g5]（近期无闷棍，未触发）。
- 指导冲突：无。guidelines.md 中已无 g6，invalid target 只记数量，按 directives 与 advice 执行。

## 2026-11-21 05:13（本地，第一百一十九次运行）
- 数据：kpi.json 生成于 05:10。近60分钟 69 战 69 杀、0 死（本角色上次死亡 01:27，已超出窗口）、经验 1814/时、金币 179 铜/时（账本收入 169 铜：拾取 147、其他 22，支出 0）、dmg_taken 636、dps_est 6.7、cast_fails 21、walk_interrupted 11。近15分钟 22 战 22 杀、0 死、经验 2508/时、cast_fails 4。api 129 次/分（status 40、look 31），有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 16 次、Skinning interrupted 3 次、Gouge facing 1 次、Sinister Strike out_of_range 1 次。invalid target 按 directives/advice 只记数量，已由 [重选目标] 逻辑处理（P150 已立项）。
- out_of_range 单次核对（g3）：该条失败行没有距离数据，无法确认是否 <5 码，g3 不成立，不改 ROTATION / BEHIND_TARGET，不上报。
- 施法失败码（g1）：窗口内无 code 26 / 70，未触发。
- 闷棍（g5）：最近一次潜行闷棍 02:30:15（Murloc Coastrunner），之后无，未触发。00:11 的 Sap code 102 为单次，已在上次 journal 记过。
- 复活（g2）：本窗口无自身灵魂医者复活或死亡，未触发。
- 缺技能「Sinister Strike, Expose Armor, Garrote」05:05:35 再次出现，与施法成功记录矛盾，已在 22:43、05:05 报过 core（mid），不重复上报。
- 拾取：too far to loot 05:07:33 出现一次，已报 core（low），不重复上报。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：近60分钟收入 169 铜，支出 0，无修理、无购买，无异常消费。
- 判断：近60分钟战斗 69 场 ≥15，0 死，经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口本角色没有掉队，无队友死亡需要配合上报（03:48 以后小队死亡均为 Riverpaw 营地围攻，已由各自 journal 与 report 处理）。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 未改动（参数和教训无变化）。
- 应用的指导：[g1]（无 code 26/70，未触发）、[g2]（未触发）、[g3]（out_of_range 无距离数据，未触发）、[g5]（近60分钟无闷棍，未触发）。
- 指导冲突：无。directives 与 advice 中给 Linyeshthree 的条目（invalid target 只记 journal、调参以击杀和经验为准）已遵循。

## 2026-11-21 05:22（本地）
- 数据：kpi.json 生成于 05:20。近60分钟 76 战 76 杀、0 死（本角色上次死亡 01:27，已超出窗口）、经验 2029/时、金币 195 铜/时（账本收入 185 铜：拾取 161、其他 24，支出 0）、dmg_taken 677、dps_est 6.8、cast_fails 20。近15分钟 18 战 18 杀、0 死、经验 1888/时、cast_fails 3。api 35 次/分，有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 16 次、Skinning interrupted 2 次、Gouge facing 1 次、Sinister Strike out_of_range 1 次（04:29:25，无距离数据）。invalid target 已由 [重选目标] 逻辑处理，按 directives 与 advice 只记数量（P150 已立项）。
- 施法失败码（g1）：窗口内无 code 26 / 70，未触发。
- out_of_range（g3）：04:29:25 的失败行没有距离数据，无法确认是否 <5 码，条件不成立，不改 ROTATION / BEHIND_TARGET，不上报。
- 闷棍（g5）：近60分钟日志无「潜行过去闷棍」，最近一次 02:30:15（Murloc Coastrunner），未触发。
- 复活（g2）：本窗口无自身灵魂医者复活或死亡，未触发。
- 攻略：没有卡住的任务（日志无「交不了 / 刷新点走不到」类记录），未补查攻略。
- 账本：近60分钟收入 185 铜，支出 0，无修理、无购买，无异常消费。
- 判断：近60分钟战斗 76 场 ≥15，0 死，经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口本角色没有掉队，无队友死亡需要配合上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 未改动（参数和教训无变化）。
- 应用的指导：[g1]（无 code 26/70，未触发）、[g2]（未触发）、[g3]（out_of_range 无距离数据，未触发）、[g5]（近60分钟无闷棍，未触发）。
- 指导冲突：无。directives 与 advice 中给 Linyeshthree 的条目（invalid target 只记 journal、调参以击杀和经验为准）已遵循。

## 2026-11-21 05:30（本地，第一百二十次运行）
- 数据：kpi.json 生成于 05:30:25。近60分钟 67 战 67 杀、0 死（本角色上次死亡 01:27，已超出窗口）、经验 2714/时、金币 167 铜/时（账本收入 158 铜：拾取 134、其他 24，支出 0）、dmg_taken 618、dps_est 6.7、cast_fails 17、walk_interrupted 10。近15分钟 7 战 7 杀、0 死、经验 4116/时、cast_fails 4。api 126 次/分（look 53、inventory 37、status 18），有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 13 次、Skinning interrupted 2 次、Backstab bad_target 1 次、Backstab invalid target 1 次。按 directives 只记数量，不改 ROTATION。
- 施法失败码（g1）：窗口内无 code 26 / 70，未触发。
- out_of_range（g3）：窗口内无 out_of_range，未触发。
- 闷棍（g5）：近60分钟日志无「潜行过去闷棍」，未触发。
- 复活（g2）：本窗口无自身灵魂医者复活或死亡，未触发。
- 拾取：too far to loot 05:07:33、05:13:56、05:16:46 出现，已在 report.json 报过 core（low），不重复上报。
- 缺技能「Sinister Strike, Expose Armor, Garrote」05:05:35 再次出现，已报 core（mid），不重复上报。
- 采集 Coyote 05:01、05:28 报 not in range / out of combat，属公共采集逻辑的单次错误，未达到上报门槛，未上报。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：近60分钟收入 158 铜，支出 0，无修理、无购买，无异常消费。
- 判断：近60分钟战斗 67 场 ≥15，0 死，经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口本角色没有掉队，无队友死亡需要配合上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 未改动（参数和教训无变化）。
- 应用的指导：[g1]（无 code 26/70，未触发）、[g2]（未触发）、[g3]（无 out_of_range，未触发）、[g5]（近60分钟无闷棍，未触发）。
- 指导冲突：无。directives 中给 Linyeshthree 的条目（invalid target 只记 journal、调参以击杀和经验为准）已遵循。

## 2026-11-21 05:45（本地）
- 数据：kpi.json 生成于 05:40:25。近60分钟 57 战 57 杀、0 死（上次死亡 01:27，已超出窗口）、经验 2357/时、金币 939 铜/时（账本收入 930 铜：卖物品 808、拾取 102、其他 20，支出 0）、dmg_taken 469、dps_est 6.4（估算）、cast_fails 14、walk_interrupted 6。近15分钟 5 战 5 杀、0 死、cast_fails 2。api 38 次/分，有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 10 次、Skinning interrupted 2 次、Backstab bad_target 1 次、Backstab invalid target 1 次。invalid target 按 directives 只记数量，已由 [重选目标] 逻辑处理，不改 ROTATION。
- 施法失败码（g1）：窗口内无 code 26 / 70，未触发。
- out_of_range（g3）：窗口内无 out_of_range，未触发。
- 闷棍（g5）：近60分钟日志无「潜行过去闷棍」，最近一次 02:30:15（Murloc Coastrunner），未触发。
- 复活（g2）：本窗口无自身死亡或灵魂医者复活，未触发。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：收入合理（卖物品为主），无修理、无购买，无异常消费。
- 判断：近60分钟战斗 57 场 ≥15，0 死，经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口本角色没有掉队，无队友死亡需要配合上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 未改动（参数和教训无变化）。
- 应用的指导：[g1]（无 code 26/70，未触发）、[g2]（未触发）、[g3]（无 out_of_range，未触发）、[g5]（近60分钟无闷棍，未触发）。
- 指导冲突：无。directives 中给 Linyeshthree 的条目（invalid target 只记 journal、调参以击杀和经验为准）已遵循。

## 2026-11-21 05:53（本地）
- 数据：kpi.json 生成于 05:50:26。近60分钟 47 战 47 杀、0 死、经验 2040/时、金币 910 铜/时（账本收入 904 铜：卖物品 808、拾取 86、其他 10，支出 0）、dmg_taken 361、dps_est 6.6（估算）、cast_fails 13、walk_interrupted 6。近15分钟 1 战 1 杀、0 死、经验 18（队伍赶往 Riverpaw Runt 刷新点途中，见队长指挥消息），cast_fails 2。api 129 次/分，busy 51.4s，有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 9 次、Skinning interrupted 2 次、Backstab bad_target 1 次、Backstab invalid target 1 次。invalid target 的目标已不在视野里，按 directives 只记数量，不改 ROTATION，不报 core。
- 施法失败码（g1）：窗口内无 code 26 / 70，未触发。
- out_of_range（g3）：窗口内无 out_of_range，未触发。g3 的 t 为 2026-11-19 17:50，已超出 2 小时有效期，本轮不适用。
- 闷棍（g5）：近60分钟日志无「潜行过去闷棍」（最近一次 02:30:15，超出窗口），未触发。
- 复活（g2）：本窗口无自身死亡或灵魂医者复活，未触发。g2 的 t 为 2026-11-19 16:47，已过期，本轮不适用。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：收入合理（卖物品为主），无修理、无购买，无异常消费。
- 判断：近60分钟战斗 47 场 ≥15，0 死，经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口本角色没有掉队，无队友死亡需要配合上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增。memory.md 未改动（参数和教训无变化）。
- 应用的指导：[g1]（无 code 26/70，未触发）、[g5]（近60分钟无闷棍，未触发）、[g6]（invalid target 9 次、0 死，只记 journal，未报 core）。[g2]、[g3] 已过期，未应用。
- 指导冲突：无。directives 中给 Linyeshthree 的条目（invalid target 只记 journal、调参以击杀和经验为准）已遵循。

## 2026-11-21 06:03（本地，第一百二十一次运行）
- 数据：kpi.json 生成于 06:00:26。近60分钟 35 战 35 杀、0 死（上次死亡 01:27，已超出窗口）、经验 1738/时、金币 871 铜/时（账本收入 864 铜：卖物品 808、拾取 54，支出 0）、dmg_taken 276、dps_est 6.8（估算）、cast_fails 11、walk_interrupted 5。近15分钟 3 战 3 杀、0 死、经验 112/时（队伍在 Westfall 整理和赶路阶段，无战斗），cast_fails 2。api 63 次/分，有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 6 次、Backstab invalid target 2 次、Skinning interrupted 2 次、Backstab bad_target 1 次。invalid target 按 directives 只记数量，不改 ROTATION，不报 core。06:01 出现一次 Eviscerate code 70（NO_COMBO_POINTS），属单次，不是 g1 所指的连击点不同步。
- 施法失败码（g1）：code 70 仅 1 次，未触发复查。
- 闷棍（g5）：近窗口日志未见开打前闷棍相关异常，未调整。
- 复活（g2）：已过期（t=2026-11-19 16:47），本窗口无自身死亡或灵魂医者复活，不适用。
- g3（out_of_range）：已过期（t=2026-11-19 17:50），本窗口无 out_of_range，不适用。
- g6（invalid target 不报 core）：已过期（t=2026-11-20 21:46），但本窗口 invalid target 6+2 次、0 死，结论与 g6 一致，仅记 journal。
- 攻略：没有卡住的任务。最近交任务 Westfall Stew 与 Patrolling Westfall 正常完成。
- 账本：收入合理（卖物品为主），无修理、无购买、无异常消费。
- 判断：近60分钟 35 战 0 死、经验和金币正常，没有参数问题。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：本窗口本角色没有掉队，无队友死亡需要配合上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 本次无新增，已报的邮箱坐标找不到、拾取距离、缺技能误判等问题仍是原状，不重复上报。memory.md 未改动。
- 应用的指导：[g1]（code 70 单次，未触发）、[g5]（未见异常，未触发）。[g2]、[g3]、[g6] 已超出 2 小时有效期，未作为本轮依据，只按同样结论记录。
- 指导冲突：无。directives 中给 Linyeshthree 的条目（invalid target 只记 journal、调参以击杀和经验为准）已遵循。

## 2026-11-21 06:13（本地，第一百二十二次运行）
- 数据：kpi.json 生成于 06:10:27。近60分钟 21 战 21 杀、0 死（上次死亡 01:27，已超出窗口）、经验 1312/时、金币 827 铜/时（账本收入 827 铜：卖物品 808、拾取 17、其他 2，支出 0）、dmg_taken 74、dps_est 6.4（估算）、cast_fails 9、walk_interrupted 0。近15分钟 3 战 3 杀、0 死、经验 37（赶往 Riverpaw Runt 刷新点途中，中间有战斗），cast_fails 1。api 5 次/分，有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 4 次、Backstab invalid target 2 次、Backstab bad_target 1 次、Skinning interrupted 1 次、Eviscerate code 70（NO_COMBO_POINTS）1 次。invalid target 目标已不在视野里，按 directives 只记数量，不改 ROTATION，不报 core。code 70 仅 1 次，不是连击点不同步，未触发 g1 复查。
- 本轮新事件：06:12 Riverpaw 团战，战斗分工 30 秒内改了 3 次（06:12:28 / 06:12:48 / 06:12:58），本角色分到的 Gouge（控制 Riverpaw Runt）报 ERR spell not ready (on cooldown)。06:12:59 队长在 2% 血时被 Outrunner 与 Runt 击杀。06:10:26 Linyeshfive 在同一刷新点 54→27→0 血死亡，当时本角色与队长距离 0–4 码、血量 100。
- 判断：本角色 0 死，经验和金币正常，没有参数问题。Gouge 失败是单次冷却报错，分工频繁改派属配合问题，不是本角色执行错误。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调参。
- 配合：分工重排和团战死亡已写进 report.json（scope party，mid），不重复报 core。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：收入 827 铜（卖物品为主），无修理、无购买、无异常消费。
- 闷棍（g5）：近60分钟日志无「潜行过去闷棍」，最近一次 02:30:15，超出窗口，未触发。
- 复活（g2）、out_of_range（g3）、invalid target 只记 journal（g6）：这三条的 2 小时有效期已过。invalid target 结论与 g6 一致，未另报 core。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。memory.md 未改动。
- 上报：report.json 新增 1 条（scope party，mid，06:12 分工重排与刷新点团战死亡）。
- 应用的指导：[g1]（code 70 单次，未触发）、[g5]（近60分钟无闷棍，未触发）。[g2]、[g3]、[g6] 已超出 2 小时有效期，未作为本轮依据，只按同样结论记录。
- 指导冲突：无。directives 中给 Linyeshthree 的条目（invalid target 只记 journal、调参以击杀和经验为准）已遵循。

## 2026-11-21 06:23（本地，第一百二十三次运行）
- 数据：kpi.json 生成于 06:20:27。近60分钟 14 战 14 杀、1 死（06:15:25，Riverpaw 营地）、经验 1069/时、金币 816 铜/时（账本收入 816 铜：卖物品 808、拾取 1、其他 7，支出 0）、dmg_est 623、dps_est 5.1（估算）、dmg_taken 33、cast_fails 7、walk_interrupted 4。近15分钟 4 战 4 杀、1 死、经验 0（死亡后处于复活虚弱与等待队长跑尸阶段）。api 125 次/分，主要是 look/status/inventory，有战斗，不是空转。
- 施法失败：近60分钟 Sinister Strike invalid target 2 次、Backstab invalid target 2 次、Backstab bad_target 1 次、Skinning interrupted 1 次、Eviscerate code 70（NO_COMBO_POINTS）1 次。invalid target 目标已不在视野里，按 directives 只记数量，不改 ROTATION，不报 core。code 70 仅 1 次（06:01），单次，未触发 g1 复查。
- 死亡经过：06:12:59 队长 Linyeshone 在 Riverpaw 刷新点阵亡；06:14:25 起本角色「赶路时被攻击，停下来战斗」，仍按任务路线朝 Guard Thomas 方向走（还差 1653 码，停在 (-9943,587)，即营地内）；06:15:25 被 Riverpaw Outrunner 击杀，坦克 Linyeshtwo 同一秒阵亡。死亡坐标离营地近期死亡点很近，路线本身穿过围攻区。这是公共代码的赶路路线问题，本角色参数不改，report 标 core。
- 复活（g2）：06:17 灵魂医者复活，复活虚弱 5 分钟。g2 的有效期已过（2 小时窗口），本次不作为判断依据。REST_HP 只在脱战时生效，赶路遇袭时不触发，与 journal 历史结论一致。
- 判断：死亡来自团灭后的赶路路线，不是 REST_HP / BEHIND_TARGET 的问题。两个参数维持初始值（REST_HP=55、BEHIND_TARGET=True），不调。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：收入合理（卖物品为主），无修理、无购买、无异常消费。
- 配合：06:12 团战分工和 Gouge 冷却问题已在 report.json 的 06:13 条目中上报（party），本次不重复。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 新增 1 条（scope core，high）：团灭后赶路穿过营地导致阵亡，补充 06:12 营地团灭与赶路遇袭两条 core 上报的新证据。
- 应用的指导：[g1]（code 70 单次，未触发）、[g5]（近60分钟日志无「潜行过去闷棍」，未触发）、[g6]（invalid target 6 次、已不在视野，只记 journal，未报 core）。[g2]、[g3] 已超出 2 小时有效期，未应用。
- 指导冲突：无。directives 中给 Linyeshthree 的条目（参数不动、Gouge 冷却中不接控制分工、只记 journal）已遵循。

## 2026-11-21 06:33（子代理单次运行）
- 观察到的数据：kpi 近 60 分钟 15 战、1 死（06:15:25，Riverpaw Outrunner 围攻，队长与坦克同时阵亡）、经验 119/时、估算 DPS 4.4、承伤 36、治疗 0；近 15 分钟 4 战、0 死。cast_fails 7 次（Sinister Strike invalid target 4、Backstab invalid target 2、Eviscerate code 70 1 次）。api_rate 39/分，主要是 status 调用 32 次。
- 本轮日志要点：06:12:30 Gouge 冷却中仍被分到控制（已在 report 06:13 上报 party）；06:15 团灭后赶路穿过营地阵亡（已在 report 06:23 上报 core high）；06:17 灵魂医者复活，复活虚弱 5 分钟；06:24:33 P150 诊断：Sinister Strike 重选后目标仍 alive、hp 6%、距离 3.0、可攻击，仍报 invalid target。
- 判断：死亡和团灭属于围攻与赶路路线问题（公共代码与配合），不是 REST_HP 或 BEHIND_TARGET 的问题。cast_fails 的 invalid target 按 g6 处理：目标已不在视野或已被队友打死时不算参数问题；06:24 的 P150 诊断属于已立项的 P150 问题，本次只记数量，不另报 core。Eviscerate code 70 为单次，不处理。样本 60 分钟 15 战，少于调参所需。
- 改动：不改 bot/roles/Linyeshthree.py。参数仍为 BEHIND_TARGET=True、REST_HP=55。
- 上报：本轮不新增 report.json 条目，相关问题已在 06:13（party）和 06:23（core high）上报。
- 应用的指导：[g1]（code 70 单次，未触发）、[g5]（日志无「潜行过去闷棍」，未触发）、[g6]（invalid target 按上面处理）。[g2]、[g3] 的复活虚弱和距离规则本轮不适用（死亡不在 out of range 情形，复活不属于 2 小时窗口内的新样本）。
- 指导冲突：无。指挥 advice 与 directives 中给 Linyeshthree 的条目（参数不动、Gouge 冷却中不接控制分工、只记 journal）已遵循。

## 2026-11-21 06:45（子代理单次运行）
- 观察到的数据：kpi.json 生成于 06:40:28。近60分钟 15 战 15 杀、1 死（06:15:25，Riverpaw Outrunner，队长与坦克同时阵亡）、估算 DPS 4.6、承伤 36、治疗 0、walk_interrupted 4。cast_fails 8 次（Sinister Strike invalid target 4、Backstab invalid target 2、Eviscerate code 70 1 次、Skinning interrupted 1 次）。近15分钟 3 战 3 杀、0 死。账本：收入 65 铜（卖物品 57），支出 0。kpi 显示近60分钟经验 83，与 15 场 15 杀不匹配，经验统计可能不准，不据此调参。
- 本轮日志要点：06:15 死亡后赶路穿过营地（已在 report 06:23 上报 core high）；06:17:21 灵魂医者复活，复活虚弱 5 分钟，之后 5 分钟内无死亡；06:24:33 Sinister Strike 重选后仍 invalid target，目标 alive=True hp 6% 距离 3.0（P150，已在 report 上报，本轮不重复）；06:25:47–06:29:02 全队在水里，本角色三次游泳 43/55/89 秒后返回岸上（新上报 core mid，见 report.json 06:45 条）。
- 判断：死亡来自团灭后的赶路与围攻路线，不是 REST_HP / BEHIND_TARGET 的问题。invalid target 中多数目标已不在视野，按 g6 只记数量；06:24 那次目标仍存活，属于已上报的 P150。Eviscerate code 70 单次，不处理。两个参数维持初始值（REST_HP=55、BEHIND_TARGET=True），不调。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：收入合理（卖物品为主），无修理、无购买、无异常消费。
- 配合：未新增分工问题。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile。
- 上报：report.json 新增 1 条（scope core，mid）：长途赶路穿水域，全队游泳返回岸上。
- 应用的指导：[g1]（code 70 单次，未触发）、[g5]（最近一次闷棍 02:30，超出窗口，未触发）、[g6]（invalid target 只记数量，目标已不在视野）。[g2]、[g3] 已超出 2 小时有效期；g2 的复活虚弱条件本轮也不满足（复活后 5 分钟内无死亡），结论一致。
- 指导冲突：无。directives 与 party_A advice 中给 Linyeshthree 的条目（参数不动、Gouge 冷却中不接控制分工、只记 journal）已遵循。

## 2026-11-21 06:50（子代理单次运行）
- 观察到的数据：kpi.json 生成于 06:50:29。近60分钟 13 战 13 杀、1 死（06:15:25，Riverpaw Outrunner，团灭后赶路穿营地，已报 core high）、估算 DPS 4.8、承伤 36、治疗 0、walk_interrupted 4。cast_fails 6 次（Sinister Strike invalid target 2、Backstab invalid target 2、Eviscerate code 70 1 次、Skinning interrupted 1 次）。近15分钟 2 战 2 杀、0 死。账本：收入 57 铜（卖物品），支出 0。kpi 经验 51/时 与 13 杀不匹配，经验统计仍待核，不据此调参。
- 本轮日志要点：06:26 Backstab invalid target 目标已不在视野，放弃重选；06:28–06:29 两次游泳 55/89 秒（已报 core mid）；06:31–06:38 多次「赶路时看到队友在战斗，停下来协助」；06:36–06:39 采集 Mangy Wolf 的 Skinning 多次 interrupted；06:40 卖物品 931663 余额不变（卖出 57 铜）；06:41 邮箱坐标偏差（已报）；06:43–06:47 反复「看不到队长的集火目标，先回队长身边」（已报 party/core）；06:46 与 06:48 缺技能清单含 Sinister Strike，但训练师在 1366–1546 码外，超过 700 码上限，未去训练。
- 判断：唯一死亡来自已报的团灭后赶路问题，不是 REST_HP / BEHIND_TARGET 的问题。invalid target 按 g6 处理：目标已不在视野，不算参数问题。Skinning interrupted 是采集被打断，不是施法参数问题。样本 13 战，少于调参所需。两个参数维持初始值（REST_HP=55、BEHIND_TARGET=True），不调。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：收入合理（卖物品为主），无修理、无购买、无异常消费。
- 配合：「看不到队长的集火目标」反复出现，已在 report 上报过，本次不重复。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未运行 py_compile 之外的操作（py_compile 通过）。
- 上报：report.json 新增 1 条（scope core，low）：缺技能时训练师超出 700 码上限，技能学不到，与「不专程去暴风城」的战略冲突。
- 应用的指导：[g1]（code 70 仅 1 次，未触发）、[g5]（近期日志无「潜行过去闷棍」，未触发）、[g6]（invalid target 目标已不在视野，只记 journal）。[g2]、[g3] 的条件本轮不满足（g2 无复活，g3 无 ERR out of range 且距离 <5 码的样本）。
- 指导冲突：无。directives 与 party_A advice 中给 Linyeshthree 的条目（参数不动、Gouge 冷却中不接控制分工、只记 journal）已遵循。

## 2026-11-21 07:04（子代理单次运行）
- 观察到的数据：kpi.json 生成于 07:00:29。近60分钟 16 战 16 杀、1 死（06:15:25，Riverpaw Outrunner，团灭后赶路，已报 core high）、估算 DPS 5.7、承伤 36、治疗 0、walk_interrupted 4。cast_fails 6 次（Sinister Strike invalid target 2、Backstab invalid target 1、Eviscerate code 70 1 次、Skinning interrupted 1 次、Gouge cooldown 1 次）。近15分钟 5 战 5 杀、0 死。账本：收入 81 铜（卖物品 57、拾取 17、其他 7），支出 0。kpi 经验 80/时 与 16 杀不匹配，经验统计仍待核，不据此调参。
- 本轮日志要点：06:58:34 潜行闷棍 Riverpaw Outrunner 成功；06:53:47–06:58:28 连续约 5 分钟，每 2–3 秒一次「游泳 N 秒（服务器没给呼吸值），返回岸上避免溺水」，游泳秒数从 43 累加到 327，是一个循环而非单次游泳（已报 core high）；06:59:17、06:59:32 按分工控制 Riverpaw Outrunner 时 Gouge 冷却中，07:00:11 cast failed Gouge (cooldown)，与队长 advice「Gouge 冷却中别接控制分工」冲突（已报 party mid）；06:59:23 与 07:03:23 的 invalid target 目标已不在视野，按 g6 放弃重选。
- 判断：死亡数据只有 06:15 那次，已在前面报告，且不是参数问题。水中循环是寻路/公共代码问题，本角色的参数改不了它。Gouge 冷却中接分工属于配合问题，不改代码。样本 16 战，两个参数维持初始值（REST_HP=55、BEHIND_TARGET=True），不调。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：收入合理（卖物品和拾取），无修理、无购买、无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动（仍为 BEHIND_TARGET=True、REST_HP=55），未建 versions 备份，未运行 py_compile。
- 上报：report.json 新增 2 条：core high（06:53–06:58 游泳返回岸上循环，约 5 分钟）；party mid（Gouge 冷却中仍被分到控制，违反 advice）。06:45 的游泳报告只写了 3 次，本次是持续循环，单独立条。
- 应用的指导：[g5]（06:58:34 闷棍生效，闷棍目标已有效）、[g6]（invalid target 目标已不在视野，只记数量）、[g1]（code 70 仅 1 次，未触发）。[g2]、[g3] 条件本轮不满足（无复活样本，无 ERR out of range 且距离 <5 码的样本）。
- 指导冲突：无。directives 与 party_A advice 中给 Linyeshthree 的条目（参数不动、Gouge 冷却中不接控制分工、只记 journal）：参数不动已遵循；Gouge 冷却条目未遵循，原因是分工由小队指挥下发，本角色只上报。

## 2026-11-21 07:14（子代理单次运行）
- 观察到的数据：kpi.json 生成于 07:10:00。近60分钟 20 战 20 杀、1 死（06:15 Riverpaw Outrunner，已报 core high）、估算 DPS 6.5、承伤 86、治疗 0、walk_interrupted 4、cast_fails 8（Sinister Strike invalid target 3、Backstab invalid target 2、Skinning interrupted 1、Gouge cooldown 1、Eviscerate code 70 1）。近15分钟 11 战 11 杀、0 死，cast_fails 4。账本：收入 104 铜（卖物品 57、拾取 40、其他 7），支出 0，无修理、无购买。
- 本轮日志要点（07:00–07:14）：Sinister Strike/Backstab invalid target 3 次，07:03:23、07:09:53 两次日志写明目标已不在视野，已放弃重选；Gouge 在 07:09:45 仍因冷却被分到 Riverpaw Outrunner 控制，与 07:04 已上报的 party mid 同一问题，仍未修复；07:10–07:13 多次「赶路时看到身边的队友在战斗，停下来协助」，07:12:40 去协助 Linyeshone 时离其 70 码。
- 判断：20 战样本充足，但死亡只有 06:15 那次（已报），近15分钟 0 死。两个参数维持初始值（REST_HP=55、BEHIND_TARGET=True），不调。invalid target 为目标已死或出视野，不是参数问题。Gouge 冷却分工属于配合问题，不改代码。赶路中协助停下的频率属于公共路线/协助逻辑（ASSIST_FAR_R 相关，已多次报 core），本角色无法修正。
- 攻略：近60分钟没有交付失败、没有目标 1 小时不动的记录，未判定为卡住，未补查攻略。
- 账本：收入合理（卖物品和拾取），无异常消费。
- 改动：无。bot/roles/Linyeshthree.py 未动（BEHIND_TARGET=True、REST_HP=55），未建 versions 备份。py_compile 通过（未改动，仅确认）。
- 上报：本轮无新问题，未新增 report.json 条目。Gouge 冷却分工（07:04 party mid）仍在复现，此前已报，不重复上报。
- 应用的指导：[g6]（07:03:23、07:09:53 的 invalid target 目标已不在视野，只记数量，不报 core）、[g1]（code 70 仅 1 次，按 spell_fail_codes 判为 NO_COMBO_POINTS，不是没学会）、[g5]（06:58:34 闷棍 Riverpaw Outrunner 生效，本窗口未再需要）。[g2] 本窗口无复活，不适用；[g3] 本窗口无 ERR out of range 且距离 <5 码的样本（最近一条 01:39:15 已超出 60 分钟窗口），不适用。
- 指导冲突：无。advice.json 中当前无 Linyeshthree 条目；Gouge 冷却条目不由本角色执行，仍只上报。

## 2026-11-21 07:23（子代理单次运行）
- 观察到的数据：kpi.json 生成于 07:20:01。近 15 分钟 12 战 11 杀、1 死（07:16:40，Riverpaw Runt + Riverpaw Outrunner 围攻）、DPS 估算 5.3、承伤 306、cast_fails 3（Sinister Strike invalid target 1、Backstab invalid target 1、Backstab not_behind 1）。近 60 分钟 27 战 26 杀、1 死、DPS 估算 6.7、承伤 342、cast_fails 10（invalid target 共 6、Skinning interrupted 1、Gouge cooldown 1、Eviscerate code 70 1、Backstab not_behind 1）。账本 60 分钟：收入 134 铜，修理支出 478 铜（07:18:42）。
- 本轮日志要点（06:57–07:22）：06:58:34 潜行闷棍 Riverpaw Outrunner 生效（离拉怪目标 3 码）；Gouge 冷却中被分到控制共 5 次（06:59:17、06:59:32、07:00:11 cast failed、07:09:45、07:16:13），已在 party 上报过，本次只记次数；07:04:01 Eviscerate code 70 NO_COMBO_POINTS 1 次；07:15:02 Backstab not_behind 1 次；07:03:23、07:09:53、07:13:51 的 invalid target 日志写明目标已不在视野，按 g6 放弃重选。
- 死亡：07:16:40 在 (-10071.9,638.2) 被 Riverpaw Outrunner、Riverpaw Runt 围攻，hp 从 100 降到 0 用时约 30 秒。07:16:50 释放灵魂，07:17:00 在墓地灵魂医者复活，复活虚弱 5 分钟（15 级减 10）。07:17:05 又记录 you died，发生在复活后 5 秒内，和 21:03、21:28 已报的事件解析问题是同一类，不重复上报。
- 判断：
  - 死亡发生在 07:15 队长禁区指令（Riverpaw Runt 点 150 码内）下达之后，死亡点距禁区中心约 12 码。队伍仍在禁区内战斗，这是小队执行问题，已写入 report（party high）。
  - REST_HP 只在脱战时生效，30 秒内从满血掉到 0，REST_HP=55 拦不住。BEHIND_TARGET 与死因无关，Backstab not_behind 只有 1 次，样本不足以调。
  - 07:17:05 的 you died 与复活虚弱期重合，按 g2 不用于评估 REST_HP 或 BEHIND_TARGET。
  - cast_fails 中 invalid target 的目标都已不在视野，不是参数问题。code 70 为 NO_COMBO_POINTS，偶发，不改 ROTATION。
  - 两个参数维持初始值（REST_HP=55、BEHIND_TARGET=True），不调。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：修理 478 铜超过 60 分钟收入 134 铜，主要因为本次死亡后耐久降到 10%。已写入 report（party mid）。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，py_compile 通过（仅确认）。
- 上报：report.json 新增 2 条：party high（07:15 禁区指令下达后队伍仍在禁区内战斗，07:12–07:17 四人阵亡）、party mid（修理费 478 铜超过收入 134 铜）。
- 应用的指导：[g5]（06:58:34 闷棍生效，本窗口没有新的开怪前闷棍场景）、[g1]（code 70 偶发、code 19 未出现，不改 ROTATION）、[g2]（07:17:00 复活，07:17:05 的死亡在虚弱期内，不用于评估参数）、[g6]（invalid target 目标不在视野，只记数量）。[g3] 本窗口无 ERR out of range 且距离 <5 码的样本，不适用。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge 冷却中不接控制分工、只记 journal）已遵循。

## 2026-11-21 07:33（子代理单次运行）
- 观察到的数据：kpi.json 生成于 07:30:01。近60分钟 25 战 24 杀、1 死（07:16:40，Riverpaw Runt + Riverpaw Outrunner 围攻，已报 party high）、估算 DPS 6.4、承伤 330、治疗 0、walk_interrupted 0、cast_fails 7。近15分钟 5 战 4 杀、1 死、cast_fails 1（Backstab not_behind 1）。账本：近60分钟收入 134 铜（卖物品 57、拾取 75、其他 2），支出 3718 铜（修理 478、学技能 3240）。
- 本窗口日志要点（07:23–07:33）：07:25:22 训练师可学 Sinister Strike、Garrote、Expose Armor，已全部学会，前面「缺 Sinister Strike」的问题在此解决；07:30:21 Sinister Strike invalid target，目标已不在视野，按 g6 放弃重选；07:32:09 按分工控制 Kobold Tunneler 时 Gouge 返回 invalid target（单次，不是冷却）。
- 死亡：07:16:40 为 Riverpaw 禁区围攻，已在 07:23 的 report 上报（party high），本轮不重复。07:17:05 的 you died 发生在灵魂医者复活后 5 秒内，属于复活虚弱期（15 级减 10，持续 5 分钟，至 07:22），按 g2 不用于评估 REST_HP / BEHIND_TARGET。
- 判断：死亡来自小队在禁区内的围攻，不是本角色参数问题。REST_HP 只在脱战时生效，围攻中 30 秒内从满血掉到 0，调它也拦不住。cast_fails 中 invalid target 目标都已不在视野，不是参数问题。Gouge invalid target 仅 1 次，不处理。两个参数维持初始值（REST_HP=55、BEHIND_TARGET=True），不调。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：学技能 3240 铜为 Sinister Strike、Garrote（核心）和 Expose Armor，属于合理消费。修理 478 铜超收入，已在 07:23 report（party mid）上报，本轮不重复。
- 配合：Gouge 冷却中被分到控制的次数，07:23 窗口内累计 5 次（06:59:17、06:59:32、07:00:11、07:09:45、07:16:13），本窗口为 0 次。已报 party mid，不重复上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份。
- 上报：本轮无新问题，report.json 未新增条目。
- 应用的指导：[g5]（06:58:34 闷棍 Riverpaw Outrunner 生效，本窗口没有开怪前闷棍场景）；[g6]（07:30:21 invalid target 目标已不在视野，只记数量）；[g2]（07:17:00 灵魂医者复活，07:17:05 死亡在虚弱期内，不用于评估参数）；[g1]（code 70 仅 07:04:01 一次，NO_COMBO_POINTS，不改 ROTATION）。[g3] 本窗口无 ERR out of range 且距离 <5 码的样本，不适用。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge 冷却中不接控制分工、只记 journal）已遵循。

## 2026-11-21 07:42（子代理单次运行）
- 观察到的数据：kpi.json 生成于 07:40:02。近60分钟 29 战 28 杀、1 死（07:16:40 Riverpaw 禁区围攻，已报 party high）、估算 DPS 6.9、承伤 330、治疗 0、walk_interrupted 0、cast_fails 7（invalid target 4、cooldown 1、code 70 1、not_behind 1）。近15分钟 6 战 6 杀、0 死、cast_fails 1。账本：近60分钟收入 138 铜、支出 3718 铜（修理 478、学技能 3240）；近15分钟无新消费。
- 本窗口日志要点（07:33–07:42）：07:36 配方仍提示 Leatherworking 不够，按规则未学；07:41:35 按分工控制 Gray Forest Wolf 时 Gouge 返回 cooldown；07:42:09 Backstab 返回 invalid target，目标已不在视野，放弃重选；07:42:09 按分工控制 Gray Forest Wolf 放出 Gouge（4s）。
- 判断：无死亡，无卡住。cast_fails 的 invalid target 目标都已不在视野，不是参数问题。REST_HP、BEHIND_TARGET 维持初始值，不调。
- 配合：Gouge 冷却中被分到控制的次数，本窗口新增 1 次（07:41:35），累计 6 次（06:59:17、06:59:32、07:00:11、07:09:45、07:16:13、07:41:35）。按 directives 的指示只记 journal，不另行上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份。
- 上报：本轮无新问题，report.json 未新增条目。
- 应用的指导：[g6]（07:42:09 Backstab invalid target，目标已不在视野，只记数量，未报 core）；[g1]（code 70 本窗口无新增，不改 ROTATION）；[g2]（本窗口无复活，不适用）；[g5]（本窗口无开怪前闷棍场景）；[g3]（本窗口无 ERR out of range 样本，不适用）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge 冷却中不接控制分工、只记 journal）已遵循，但 07:41:35 的冷却中分工仍是 party_A 分工代码的问题（已在 P165 / 07:23 report 中上报）。

## 2026-11-21 07:50（子代理单次运行）
- 观察到的数据：kpi.json 生成于 07:50:02。近15分钟 9 战 9 杀、0 死、承伤 0、cast_fails 2（Backstab invalid target 1、Sinister Strike invalid target 1）。近60分钟 36 战 35 杀、1 死（07:16:40 Riverpaw 禁区围攻，已报 party high）、估算 DPS 6.2、承伤 330、治疗 0、walk_interrupted 0、cast_fails 9（invalid target 6、Gouge cooldown 1、Eviscerate code 70 1、Backstab not_behind 1）。账本：近15分钟无消费，近60分钟支出 3718 铜（修理 478、学技能 3240，均已在 07:23、07:33 评估过）。
- 本窗口日志要点（07:42–07:50）：07:47:33 Sinister Strike invalid target，日志写明目标已不在视野，已放弃重选；07:48:30 一场「这场没记」，同样是目标不在视野；配方提示 Leatherworking 不够，未学。日志 07:49:42 有一行 [a1] 与 [a3] 串行，不是本角色的事件，忽略。
- 判断：近15分钟无死亡、无承伤，样本充足（9 战）。cast_fails 的 invalid target 目标都已不在视野或已死，不是参数问题。REST_HP 只在脱战时生效，死亡仍集中在 07:16 禁区围攻，与参数无关。BEHIND_TARGET 本窗口无 not_behind 以外的证据，不调。两个参数维持初始值（REST_HP=55、BEHIND_TARGET=True），不调。kpi 的 last_60m xp_per_hour 177 与 35 杀仍对不上，沿用上轮「经验统计待核」的结论，不据此调参。
- 攻略：近60分钟没有交付失败、没有目标 1 小时不动的记录，未判定为卡住，未补查攻略。
- 配合：Gouge 冷却中被分到控制的次数，本窗口新增 1 次（07:41:35，累计 6 次）。按 directives 与 party_A advice 只记 journal，不另行上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份。
- 上报：本轮无新问题，report.json 未新增条目。
- 应用的指导：[g6]（07:47:33、07:48:30 的 invalid target 目标已不在视野，只记数量，未报 core）；[g1]（code 70 本窗口仅 07:04 一次的旧记录，本窗口无新增，不改 ROTATION）；[g2]（本窗口无复活，不适用）；[g3]（本窗口无 ERR out of range 且距离 <5 码的样本，不适用）；[g5]（本窗口无开怪前闷棍场景，不适用）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge 冷却中不接控制分工、只记 journal）已遵循，Gouge 分工仍由 party_A 分工代码下发，已在前序 report 中上报。

## 2026-11-21 08:05（子代理单次运行）
- 观察到的数据：kpi.json 生成于 08:00:03。近15分钟 9 战 9 杀、0 死、承伤 0、cast_fails 5（Sinister Strike invalid target 2、Sinister Strike bad_target 1、Skinning interrupted 2）。近60分钟 38 战 37 杀、1 死（07:16:40 Riverpaw 禁区围攻，已报 party high）、估算 DPS 5.8、承伤 330、治疗 0、walk_interrupted 0、cast_fails 13。账本：近60分钟收入 71 铜、支出 3718 铜（修理 478、学技能 3240），学技能为核心技能（Sinister Strike、Garrote、Expose Armor），修理已在 07:23 report（party mid）上报，本轮不重复。
- 本窗口日志要点（07:50–08:03）：Mangy Wolf 战后采集（skinning）两次返回 couldn't start gathering（战斗中未脱战）后被 interrupted 两次；07:54–08:03 多次「这场没记」与 invalid target 均为目标已不在视野；07:55:19 Gouge 冷却中再次被分到控制（累计 7 次）。
- 判断：近15分钟无死亡、无承伤，样本充足。cast_fails 的 invalid target 目标都已不在视野，不是参数问题。Skinning interrupted 出现在战斗未结束时的采集，属于采集时机问题，不是本角色的参数，本轮不改、不另报（同类「这场没记」已报 core low）。REST_HP 只在脱战时生效，死亡仍集中在 07:16 禁区围攻，与参数无关。两个参数维持初始值（REST_HP=55、BEHIND_TARGET=True），不调。
- 攻略：近60分钟没有交付失败、没有目标 1 小时不动的记录，未判定为卡住，未补查攻略。
- 配合：Gouge 冷却中被分到控制，本窗口新增 1 次（07:55:19，累计 7 次）。按 directives 与 party_A advice 只记 journal，不另行上报。
- 改动：无。bot/roles/Linyeshthree.py 未动（REST_HP=55、BEHIND_TARGET=True 已核对），未建 versions 备份。
- 上报：本轮无新问题，report.json 未新增条目。
- 应用的指导：[g1]（code 70 近60分钟 1 次，NO_COMBO_POINTS，不改 ROTATION）；[g2]（07:16:40 死亡与 07:17:00 灵魂医者复活在虚弱期内，不用于评估 REST_HP / BEHIND_TARGET）；[g3]（本窗口无 ERR out of range 样本，不适用）；[g5]（本窗口无开怪前闷棍场景，不适用）；[g6]（07:30:21、07:42:09、07:47:33、07:57:34 的 invalid target 目标已不在视野，只记数量，未报 core）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge 冷却中报「没放出来」只记次数、不改 ROTATION）已遵循。

## 2026-11-21 08:13（子代理单次运行）
- 观察到的数据：kpi.json 生成于 08:10:04。近15分钟 8 战 8 杀、0 死、承伤 0、cast_fails 3（Skinning interrupted 2、Sinister Strike invalid target 1）。近60分钟 34 战 33 杀、1 死（07:16:40 Riverpaw 禁区围攻，已报 party high）、估算 DPS 5.6、承伤 256、治疗 0、cast_fails 9（invalid target 5、Backstab not_behind 1、Skinning interrupted 2、Sinister Strike bad_target 1）。API 约 138 次/分，其中 look 49、inventory 45，偏多但无卡死。
- 本窗口日志要点（07:50–08:12）：07:55:19 Gouge 冷却中再次被分到控制（累计 7 次，已在 07:50 journal 与 party 报告中记过，本轮不重复）；07:57:51、07:59:36 Mangy Wolf 战后采集报「be in range and out of combat」，07:57:57、07:59:41 为 Skinning interrupted，属于战斗未结束时采集，不改参数；08:04:25–08:04:59 连续 6 次 502，08:05 起多次「不在世界中，重新进入角色」，08:05:15、08:05:39 出现 KeyError('pos')；08:05:34–08:05:37 spare() 报可用 -5400 铜，与 kpi 的 money 928028 铜不一致。08:08 起恢复正常，08:12 起继续战斗。
- 判断：近15分钟无死亡、无承伤，样本充足。死亡仍集中在 07:16 禁区围攻，与参数无关。cast_fails 中 invalid target 目标都已不在视野，按 g6 只记数量，未报 core。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调。
- 上报：08:05 的重进角色与余额判断问题写入 report.json（scope core，severity mid）：502 后重进时余额读取失败，spare() 算出负的可用铜，并伴随 KeyError('pos')。spare() 的实现尚未核对，原因只是推断，report 中已注明。
- 攻略：没有卡住的任务，未补查攻略。
- 账本：近60分钟收入 44 铜，支出 3718 铜（修理 478、学技能 3240）。学技能为 Sinister Strike、Garrote、Expose Armor，属于核心技能，合理。修理已在 07:23 report（party mid）上报，本轮不重复。
- 改动：无。bot/roles/Linyeshthree.py 未动（REST_HP=55、BEHIND_TARGET=True 已核对），未建 versions 备份。py_compile 通过（仅确认）。
- 应用的指导：[g1]（code 70 近窗口无新增，不改 ROTATION）；[g2]（07:16:40 死亡与 07:17:00 复活在虚弱期内，不用于评估参数）；[g3]（本窗口无 ERR out of range 且距离 <5 码的样本，不适用）；[g5]（本窗口无开怪前闷棍场景，不适用）；[g6]（07:47:33、07:57:34、08:12:33 的 invalid target 目标已不在视野，只记数量）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge 冷却中只记次数、不改 ROTATION）已遵循。

## 2026-11-21 08:20（子代理单次运行）
- 观察到的数据：kpi.json 生成于 08:20:04。近15分钟 6 战 6 杀、0 死、承伤 0、cast_fails 3（Sinister Strike invalid target 2、bad_target 1）。近60分钟 29 战 29 杀、0 死（07:16 死亡已超出窗口）、估算 DPS 5.4、承伤 0、cast_fails 10（invalid target 6、bad_target 2、Skinning interrupted 2）。API 约 23 次/分，无卡死。
- 日志要点（08:05–08:20）：04:25–04:59 起连续 502，08:05 起多次「不在世界中，重新进入角色」，伴随 KeyError('pos') 和 spare() 算出可用 -5400 铜，已在 08:06 report（core mid）上报，本轮不重复。08:08 起恢复，08:12 起继续战斗。08:15:46 Sinister Strike bad_target 单次。
- 判断：近15分钟无死亡、无承伤，样本充足（6 战，近60分钟 29 战）。cast_fails 中 invalid target 均为目标已出视野，按 g6 只记数量，不报 core。Skinning interrupted 为战斗未结束时采集，与参数无关。REST_HP 只在脱战时生效，本窗口无死亡，不构成调参依据。参数仍为初始值（REST_HP=55、BEHIND_TARGET=True），不调。
- 经验统计：kpi 的 xp_gained 在 60 分钟窗口内为 0，与 29 次击杀不符；06:45 已记「经验统计待核」但之前未上报。本轮已写入 report.json（core low），原因未核实。
- 账本：近15分钟收入 1 铜、近60分钟收入 6 铜、支出 3240 铜（学技能 Sinister Strike/Garrote/Expose Armor，核心技能，合理）。kpi 的 gold_per_hour 3712124 铜为 502 后余额读取异常的假数据（余额 928031 铜与 08:05 spare() 的 -5400 矛盾），不作为收入依据。
- 攻略：本窗口无卡住的任务（无交付失败、无目标 1 小时不动），未补查攻略。
- 配合：Gouge 冷却中分到控制的记录仍为累计 7 次（07:55:19 为最后一次），本窗口无新增，不重复上报。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份。
- 上报：report.json 新增 1 条（core low，经验统计恒为 0）。
- 应用的指导：[g1]（code 70 本窗口无新增，不改 ROTATION）；[g2]（07:16 死亡与 07:17 复活不在本窗口，不适用）；[g3]（本窗口无 ERR out of range 且距离 <5 码的样本，不适用）；[g5]（本窗口无开怪前闷棍场景，不适用）；[g6]（invalid target 目标已不在视野，只记数量，未报 core）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge 冷却时只记次数、不改 ROTATION）已遵循。

## 2026-11-21 08:35
- 数据：kpi（08:30）近60分钟 30 战 30 杀、0 死，DPS 估算 7.2，承伤 6，errors 8（08:04–08:05 的 502），cast_fails 11（invalid target 6、bad_target 2、Skinning interrupted 2、Backstab invalid target 1），api 36 次/分（status 13、look 8，无空转）。近15分钟 5 战 5 杀、0 死。最后一次死亡 07:16:40（Riverpaw 营地围攻），已在 60 分钟窗口之外。
- 日志：07:16:40 死于 Riverpaw Runt + Outrunner 围攻（队长、牧师同点阵亡，已报 party/core high）；07:17:00 灵魂医者复活后 07:17:05 出现一次 "you died"，属同一次死亡的重复事件，不是新死亡，不计入。07:19 起 Hogger 撤退指令执行正常。Gouge 冷却时被分配控制 6 次（06:59、07:09、07:16、07:41、08:28 等），按指挥指示只记次数。invalid target 为目标出视野后的重选，与 g6 一致。08:31 Find the Lost Guards 交 A half-eaten body 对本角色返回 "this quest giver does not take that quest"，而 a2、a5 同时刻交付成功，判断是本角色任务状态问题，不是接口问题，不报。
- 判断：样本 30 战（≥15），0 死、承伤 6，参数（REST_HP=55、BEHIND_TARGET=True）无需调整；directives 与 advice 明确不动参数。cast_fails 为目标离开视野和冷却，属公共目标选择/指挥分工，不是本角色问题。
- 指标可信度：经验统计仍为 0（已在 08:20 报 core low），502 后金币读数异常（08:13 已报 core mid）；这两项不作为调参依据。
- Kick 检查：directive 要求确认 Kick 是否被施放。窗口内日志只记录施法失败，不记录成功施放，无法从本窗口确认 Kick 使用情况，顺延到有可判定日志的窗口。
- 改动：无。bot/roles/Linyeshthree.py 未改，未建 versions 备份。未新增 report。
- 应用的指导：[g1]（cast 失败按翻译名判断，无 code 26/70 新增）、[g2]（07:17:05 重复事件不是新死亡，未用于调 REST_HP）、[g6]（invalid target 只记数量，未报 core）。[g3]、[g5] 本窗口未触发。
- 指导冲突：无。

## 2026-11-21 08:43（本次运行）
- 数据：kpi 08:40 生成。近15分钟 9 战 9 杀、1 死（08:37:11，Elwynn 北侧鱼人围攻），cast_fails 3（Sinister Strike invalid target）。近60分钟 30 战 30 杀、1 死、DPS 估算 7.8、承伤估算 21（kpi 承伤偏低，未采信）、cast_fails 12（invalid target 8、bad_target 2、Skinning interrupted 2）、errors 8（08:04 的 502，已自动重进）。api 61 次/分（status 34，无明显空转）。14 级，Elwynn Forest，余额约 92.8 万铜。账本 60 分钟收入 15 铜、支出 0。kpi 经验字段仍不可信（已报 core low）。
- 死亡：08:36:47 Linyeshfive、08:37:11 本人与 Linyeshtwo、Linyeshfour、08:38:29 队长 Linyeshone 先后在 (-9235,-1191) 附近被 Murloc Forager/Lurker 围攻团灭。本人 08:36:46 赶路中停下协助，08:36:51 被攻击还手，20 秒内死亡。08:39:25 在尸体处复活（不是灵魂医者），08:39:33 撤到脱战点坐下恢复，之后正常。
- 日志：08:38:03、08:38:40 本人已释放灵魂（08:37:11「释放灵魂」）却仍记录「看到队友在战斗，停下来协助」，与 21:43 的同类问题相同，已报 core mid。08:40–08:43 追队长、卖物、烹饪正常。Gouge 冷却没放出两次（07:55、08:28），按 directive 只记次数。invalid target 8 次均为目标出视野后重选，之后正常。
- 判断：死亡发生在数秒内被多只怪围攻，REST_HP 只在脱战时生效，拦不住这种爆发；BEHIND_TARGET 与死因无关。尸体处复活不属于灵魂医者虚弱期，不用于评估参数。60 分钟 30 战、0 自身施法错误，样本足够，但问题不在角色参数。
- 改动：无。REST_HP=55、BEHIND_TARGET=True 不变，bot/roles/Linyeshthree.py 未动，未建 versions 备份。
- 上报（report.json 新增 2 条）：core mid（释放灵魂后仍协助，复现）；party mid（Elwynn 北侧鱼人点团灭 5 人，尸体旁怪多时的拉怪与集合点）。
- 应用的指导：[g6]（invalid target 目标出视野，非参数问题，不报 core）；[g1]（本窗口无 code 26/70，Skinning interrupted 与 Gouge 冷却为公共采集/技能冷却，不改 ROTATION）。未触发：[g2]（复活在尸体处，非灵魂医者）、[g3]（无 <5 码 out of range）、[g5]（没有主动开怪或闷棍场景，只是协助）。
- 指导冲突：无。directives 对本角色「参数不动，Gouge 冷却只记次数」与本次判断一致。

## 2026-11-21 08:53（子代理单次运行）
- 观察到的数据：kpi 08:50 生成。近15分钟 3 战 3 杀、0 死、承伤 0。近60分钟 23 战 23 杀、1 死（08:37:11，Elwynn 北侧鱼人围攻，已报），DPS 估算 8.5，cast_fails 11（invalid target 6、bad_target 2、Skinning interrupted 2、First Aid interrupted 1）。API 133 次/分（look 51、inventory 37、status 27），busy 49.6 秒，无卡死。账本：近60分钟收入 166 铜、支出 0。
- 日志要点（08:43–08:53）：无死亡、无承伤；08:44 绷带 20 个；08:51:32 Fleshripper 一次「这场没记」（目标未在视野）；08:51:58–08:52:00 三条 Leatherworking 配方因专业不足（1）未学，符合预期；08:53:24 Eviscerate 报 code 70 SPELL_FAILED_NO_COMBO_POINTS，单次，按 g1 不改 ROTATION。
- 判断：近15分钟 0 死、样本 3 战，60 分钟 23 战；死亡仍集中在 08:37 的围攻，与参数无关。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调。cast_fails 为目标出视野（g6，只记数量）和一次性 code 70，不是参数问题。
- 攻略：没有卡住的任务（无交付失败、无目标 1 小时不动），未补查攻略。
- 配合：Gouge / Hammer 冷却中被分到控制：08:28:32 Gray Forest Wolf「没放出来」、08:36:25 Murloc Forager 改为 Gouge（4s），按 directive 只记次数，不改 ROTATION，不另报。
- 改动：无。bot/roles/Linyeshthree.py 未动（REST_HP=55、BEHIND_TARGET=True 已核对），未建 versions 备份。py_compile 通过（仅确认）。
- 上报：本轮无新问题，report.json 未新增条目。邮箱坐标偏差（08:43:47）已在 22:55 报过 core low，不重复。
- 应用的指导：[g1]（code 70 单次，NO_COMBO_POINTS，不改 ROTATION；26 未出现）；[g2]（08:39:25 为尸体处复活，非灵魂医者，不适用）；[g3]（无 ERR out of range 且距离 <5 码的样本，不适用）；[g5]（无开怪前闷棍场景，不适用）；[g6]（本窗口 invalid target 目标已出视野，只记数量，未报 core）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge / Hammer 冷却只记次数、kpi 经验 0 不据此调参）已遵循。

## 2026-11-21 09:03（子代理单次运行）
- 观察到的数据：kpi 09:00 生成。近15分钟 5 战 5 杀、0 死、承伤 0，cast_fails 1（Eviscerate code 70）。近60分钟 21 战 21 杀、1 死（08:37:11，Elwynn 北侧鱼人围攻，已报），DPS 估算 7.8，cast_fails 8（invalid target 5、bad_target 1、First Aid interrupted 1、code 70 1）。API 113 次/分（look 52、inventory 30、status 18），busy 51 秒，无卡死。账本：近60分钟收入 166 铜、支出 0。
- 日志要点（08:53–09:03）：无死亡、无承伤；08:54–09:02 协助 Linyeshone 攻击 Goretusk 正常；09:01:07 Slice and Dice、09:02:23 Eviscerate 报 code 70 SPELL_FAILED_NO_COMBO_POINTS 各一次；09:02:16 一次「这场没记」（目标未在视野）；配方日志每 30 秒左右重复「等专业够了再学」，属于日志刷屏，不影响行为。
- 判断：样本 21 战，近15分钟 0 死。死亡仍集中在 08:37 的鱼人围攻，与参数无关。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调。code 70 与 invalid target 都是单次或目标出视野，不是参数问题。
- 攻略：没有卡住的任务（无交付失败、无目标 1 小时不动），未补查攻略。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份。py_compile 未重跑（文件未改）。
- 上报：本轮无新问题，report.json 未新增条目。释放灵魂后仍协助（08:43 已报 core mid）和 kpi 经验统计为 0（已报）未重复上报。
- 应用的指导：[g1]（code 70 为 NO_COMBO_POINTS，不改 ROTATION，26 未出现）；[g6]（invalid target 为目标出视野，只记数量，未报 core）。未触发：[g2]（无灵魂医者复活）、[g3]（无 ERR out of range 且距离 <5 码的样本）、[g5]（无开怪前闷棍场景）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge / Hammer 冷却只记次数、kpi 经验 0 不据此调参）已遵循。

## 2026-11-21 09:13（子代理单次运行）
- 观察到的数据：kpi 09:10 生成。近15分钟 11 战 11 杀、0 死、承伤 118，DPS 估算 5.1，cast_fails 3（Eviscerate 与 Slice and Dice 均为 code 70 SPELL_FAILED_NO_COMBO_POINTS）。近60分钟 28 战 28 杀、1 死（08:37 Elwynn 北侧鱼人围攻，已报），DPS 估算 6.7，cast_fails 11（Sinister Strike invalid target 5、code 70 共 4、bad_target 1、First Aid interrupted 1）。API 274 次/分（look 108、status 62、inventory 45），busy 43.7 秒，无卡死。账本：近60分钟收入 165 铜、支出 0。
- 日志要点（09:03–09:13）：无死亡、无承伤；协助 Linyeshone / Linyeshtwo / Linyeshfive 攻击 Fleshripper、Goretusk、Young Goretusk 正常；多次「这场没记：目标未在视野」（09:02、09:07、09:12，与 g6 同类）；09:11:04 出现一次 Backstab (not_behind)，同秒 Eviscerate code 70；Backstab 的不在背后分支由 bot/brain.py:8704 自动改用 Sinister Strike。近 60 分钟内 Backstab (not_behind) 共 2 次（07:15、09:11），单次偶发。Leatherworking 配方因专业不足反复「等专业够了再学」，属日志刷屏，不影响行为。
- 判断：死亡仍只有 08:37 的围攻，近15分钟 0 死，与参数无关。Eviscerate code 70 与 Sinister Strike invalid target 按 [g1] 为连击点与目标出视野的偶发，按 [g6] 只记数量、不报 core。Backstab not_behind 样本仅 2 次且已有回退，不构成 BEHIND_TARGET 的调参依据。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调。
- 攻略：没有卡住的任务（无交付失败、无目标 1 小时不动），未补查攻略。
- 配合：Gouge 冷却与控制分工未在本窗口出现新问题，directives 对本角色的「参数不动、Gouge 冷却只记次数」继续遵循。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile（文件未改）。
- 上报：本轮无新问题，report.json 未新增条目。
- 应用的指导：[g1]（code 70 为 NO_COMBO_POINTS，偶发，不改 ROTATION）、[g6]（invalid target 为目标出视野，只记数量，未报 core）。未触发：[g2]（本窗口无灵魂医者复活死亡）、[g3]（无 ERR out of range 且距离 <5 码）、[g5]（无开怪或闷棍场景，只是协助）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目已遵循。

## 2026-11-21 09:23（子代理单次运行）
- 观察到的数据：kpi 09:20 生成。近15分钟 16 战 16 杀、0 死、承伤 118，DPS 估算 5.6，cast_fails 7（Backstab not_behind 2、Eviscerate code 70 2、Slice and Dice code 70 1、Sinister Strike invalid target 1、Backstab bad_target 1）。近60分钟 34 战 34 杀、1 死（08:37 Elwynn 北侧鱼人围攻，已报），DPS 估算 6.2，cast_fails 15。API 188 次/分（look 96、status 47、inventory 34），busy 29 秒，无卡死。账本：近60分钟收入 165 铜、支出 0。
- 日志要点（09:05–09:22）：无死亡、无承伤；协助 Linyeshone 攻击 Goretusk / Young Goretusk / Young Fleshripper 正常；09:17–09:18 Linyeshfive、Linyeshfour 被 Dust Devil 打时按撤退规则不协助，队长喊撤后跟着撤到 [-10301, 1206]，没有再死；09:20:52 一次「怪开打前已被队友打死，不记」属统计正常。
- 判断：近15分钟 0 死，死亡仍只有 08:37 的围攻，与参数无关。Eviscerate / Slice and Dice 的 code 70 是连击点为 0 的偶发，按 [g1] 不改 ROTATION。Sinister Strike invalid target 是目标已出视野，按 [g6] 只记数量。Backstab not_behind 共 2 次，已有回退到 Sinister Strike，样本不足，不作为 BEHIND_TARGET 的调参依据。REST_HP=55、BEHIND_TARGET=True 维持初始值，不调。
- 攻略：没有卡住的任务，未补查攻略。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份。py_compile 未重跑（文件未改）。
- 上报：本轮无新问题，report.json 未新增条目。
- 应用的指导：[g1]（code 70 为 NO_COMBO_POINTS，偶发，不改 ROTATION）、[g6]（invalid target 为目标出视野，只记数量）。未触发：[g2]（无灵魂医者复活死亡）、[g3]（无 ERR out of range 且距离 <5 码）、[g5]（无开怪前闷棍场景）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge / Hammer 冷却只记次数）已遵循。

## 2026-11-21 09:33（子代理单次运行）
- 观察到的数据：kpi 09:30 生成。近15分钟 16 战 16 杀、0 死、承伤 275，DPS 估算 5.7，cast_fails 8（Backstab not_behind 3、Slice and Dice code 70 2、Backstab bad_target 1、Sinister Strike invalid target 1、Backstab out_of_range 1）。近60分钟 42 战 42 杀、1 死（08:37 Elwynn 北侧鱼人围攻，已报），cast_fails 19。API 259 次/分（look 102、status 56、inventory 51），busy 40.7 秒，无卡死。账本：近60分钟收入 182 铜、支出 0。经验字段本窗口有值（近15分钟 364），但 08:20 起报过的经验统计问题未复查，不作为调参依据。
- 日志要点（09:00–09:33）：无死亡、无承伤记录；协助 Linyeshone、Linyeshfive、Linyeshtwo、Linyeshfour 攻击 Goretusk、Fleshripper、Harvest Watcher、Defias Trapper/Smuggler 正常；09:17–09:18 Linyeshfive、Linyeshfour 被 Dust Devil 打时按撤退规则不协助，队长喊撤后跟撤，无人再死；多次「这场没记 / 怪开打前已被队友打死」属统计正常。
- 判断：近60分钟 0 死（最后死亡 08:37:11），与 08:37 的围攻已有记录，不是本窗口问题。cast_fails 为两类：code 70 SPELL_FAILED_NO_COMBO_POINTS（连击点为 0 的偶发，按 [g1] 不改 ROTATION，26 未出现）和 invalid target（目标出视野后重选，按 [g6] 只记数量，不报 core）。Backstab not_behind 在 09:11、09:18、09:21（两次）、09:30 共 5 次，集中在协助近战怪时；每次都有回退到 Sinister Strike，DPS 没有明显下滑。样本仍少、且不能确定是站位还是目标朝向导致，不据此改 BEHIND_TARGET，继续观察，若 60 分钟内 not_behind 持续超过约 1/3 战场再考虑调参。
- 攻略：没有卡住的任务（无交付失败、目标无 1 小时不动），未补查攻略。
- 配合：Gouge / Hammer 冷却中被分到控制的情况 directives 已说明只记次数，本窗口未出现新的冷却分配问题，不另报。
- 改动：无。REST_HP=55、BEHIND_TARGET=True 不变，bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile（文件未改）。未新增 report。
- 应用的指导：[g1]（code 70 为 NO_COMBO_POINTS，偶发，26 未出现，不改 ROTATION）；[g6]（invalid target 为目标出视野，只记数量，未报 core）。未触发：[g2]（无灵魂医者复活死亡）、[g3]（无 ERR out of range 且距离 <5 码的样本，Backstab out_of_range 只有 1 次且不是 Sinister Strike）、[g5]（本窗口没有主动开怪或闷棍场景，只是协助）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge / Hammer 冷却只记次数、kpi 经验不作为调参依据）已遵循。

## 2026-11-21 09:43（子代理单次运行）
- 观察到的数据：kpi 09:40 生成。近15分钟 25 战 25 杀、0 死、承伤 241，DPS 估算 8.0，cast_fails 8（invalid target 2、code 70 三次、Backstab out_of_range 1、not_behind 1、bad target 1）。近60分钟 55 战 55 杀、1 死（08:37 Elwynn 北侧鱼人围攻，已报），cast_fails 22，其中 not_behind 5 次。API 248 次/分，busy 38.5 秒，无卡死。账本：近60分钟收入 194 铜、支出 0。
- 日志要点（09:30–09:43）：无死亡；协助 Linyeshone、Linyeshfive、Linyeshtwo、Linyeshfour 正常；09:41–09:42 Linyeshfive、Linyeshfour 被 Dust Devil 打时按撤退规则不协助，队长喊撤后跟撤，没有人再死。09:43:16–09:43:23 出现 `NameError: name '_split_tick' is not defined`（a3、a4 各多次），来自公共代码 bot/brain.py，不是本角色逻辑。
- 判断：0 死与参数无关。code 70 为连击点为 0 的偶发，按 [g1] 不改 ROTATION；invalid target 是目标出视野，按 [g6] 只记数量。Backstab not_behind 近60分钟 5 次，占 55 战的不到 1/10，低于 journal 里设定的「超过约 1/3 战场再调参」线，BEHIND_TARGET 不调。REST_HP=55 不调。
- NameError 判断：brain.py 修改时间 01:43:16 与报错时间重合，检查时定义已存在且文件能解析，属于改文件过程中的状态。已在 report.json 以 scope core、severity mid 上报，并请下一轮复查是否消失。
- 攻略：没有卡住的任务，未补查攻略。
- 消费：近60分钟收入 194 铜、支出 0，无异常。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile（文件未改）。
- 上报：新增 1 条 core（mid）：_split_tick NameError。
- 应用的指导：[g1]（code 70 为 NO_COMBO_POINTS，偶发，不改 ROTATION）；[g6]（invalid target 只记数量）。未触发：[g2]（无灵魂医者复活死亡）、[g3]（无 ERR out of range 且距离 <5 码的样本）、[g5]（无主动开怪或闷棍场景）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge / Hammer 冷却只记次数）已遵循。

## 2026-11-21 09:51（子代理单次运行）
- 观察到的数据：kpi 09:50 生成。近15分钟 16 战 16 杀、0 死、承伤 273，DPS 估算 8.0，cast_fails 5（Slice and Dice code 70 三次、Backstab not_behind 1、Backstab invalid target 1）。近60分钟 63 战 63 杀、0 死（最后死亡 09:42:26 为 Linyeshtwo、Linyeshfive 的死亡，非本人），DPS 估算 6.5，cast_fails 24（code 70 共 12、Backstab not_behind 6、Sinister Strike invalid target 3、其他 3）。API 26 次/分，busy 4.3 秒，无卡死。账本：近60分钟收入 172 铜、支出 54 铜（修理，09:49:45），无异常。
- 日志要点（09:35–09:50）：无死亡、无承伤记录；协助 Linyeshone、Linyeshfive 攻击 Fleshripper、Goretusk、Defias Trapper 正常；09:41:57–09:42:51 Dust Devil 出现时按撤退规则不协助，跟随队长撤退，没有参与围攻；09:49 卖物、修理、烹饪正常。
- NameError 复查：`_split_tick` 报错共 4 次，最后一次在 09:43:23（a3、a4 各多次）。brain.py 修改时间为 09:48:25（本地），定义位于第 4840 行，调用位于第 4919 行。09:43:23 之后至今（约 7 分钟）run.log 中没有再出现，符合 [g7] 的瞬态判定，不重复上报 core。前一轮 report.json 的 09:43 条目可视为已解决。
- 判断：近60分钟 0 死，参数无需调整。code 70（连击点为 0）偶发，按 [g1] 不改 ROTATION。invalid target 是目标出视野后重选，按 [g6] 只记数量。Backstab not_behind 6 次占 63 战约 10%，低于「超过约 1/3 战场再调参」的观察线，BEHIND_TARGET 不调。REST_HP 在脱战时生效，本窗口无脱战后死亡，不据此调参。
- 攻略：没有卡住的任务（focus_quest 11，无交付失败，无目标 1 小时不动），未补查攻略。
- 改动：无。REST_HP=55、BEHIND_TARGET=True 不变，bot/roles/Linyeshthree.py 未动，未建 versions 备份。py_compile 通过（仅确认，文件未改）。未新增 report。
- 应用的指导：[g1]（code 70 为 NO_COMBO_POINTS，不改 ROTATION）；[g6]（invalid target 只记数量，未报 core）；[g7]（_split_tick NameError 为热更新瞬态，已记录，未报）。未触发：[g2]（无灵魂医者复活死亡）、[g3]（无 ERR out of range 且距离 <5 码）、[g5]（无开怪或闷棍场景，只是协助）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Gouge / Hammer 冷却只记次数、Backstab not_behind / NO_COMBO_POINTS 只记次数）已遵循。

## 2026-11-21 10:03（子代理单次运行）
- 观察到的数据：kpi 10:00 生成。近15分钟 25 战 0 死（本人 0 死；最后一次死亡为 09:42 的 Linyeshtwo、Linyeshfive，非本人）。近60分钟 59 战 59 杀、0 死，DPS 估算 7.0，承伤 737，cast_fails 24（code 70 共 11、Backstab not_behind 6、Sinister Strike invalid target 3、Backstab 其他 3、Sap 目标战斗中 1）。账本：近60分钟收入 174 铜、支出 54 铜（修理），无异常。经验 1726/时，金币 120 铜/时。
- 日志要点（09:50–10:03）：协助 Linyeshone、Linyeshfive、Linyeshfour 攻击 Defias Trapper、Coyote、Goretusk 等正常；09:55:58 与 10:00:25 两次潜行闷棍 Defias Trapper，其中 09:56:28 一次 Sap 报「目标战斗中」（code 102），10:00:51 同一怪又失败一次；09:58:39–09:59:25 连续 10 次 HTTP 502，09:59:30 本角色「不在世界中」并自动重进（血量 100%）。
- 判断：0 死与参数无关。code 70 为连击点为 0 的偶发，按 [g1] 不改 ROTATION。invalid target 为目标出视野，按 [g6] 只记数量。Backstab not_behind 近60分钟 6 次，占 59 战约 10%，低于「超过约 1/3 战场再调参」的观察线，BEHIND_TARGET 不调。REST_HP=55 不调。
- 闷棍：两次 Sap 失败都是怪已在战斗中。按 [g5] 闷棍应在开怪前完成，这两次说明怪在闷棍前已被其他人打上，是配合或拉怪时机问题，不是本角色参数问题；已记为观察，不改代码。
- NameError：_split_tick 最后一次出现在 09:43:23，此后 20 分钟没有再出现，按 [g7] 判定为热更新瞬态，已解决，不重复上报。
- 攻略：没有卡住的任务（focus_quest 11，无交付失败、无目标 1 小时不动），未补查攻略。
- 消费：近60分钟收入 174 铜、支出 54 铜，合理（修理）。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，py_compile 未重跑（文件未改）。
- 上报：report.json 新增 1 条 core（low）：09:58–09:59 连续 10 次 HTTP 502 导致角色掉出世界，自动重进。
- 应用的指导：[g1]（code 70 偶发，不改 ROTATION）、[g6]（invalid target 只记数量）、[g7]（_split_tick NameError 已消失，视为瞬态）。未触发：[g2]（无灵魂医者复活死亡）、[g3]（无 ERR out of range 且距离 <5 码）、[g5] 仅作为观察（闷棍目标已在战斗中）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Backstab not_behind / NO_COMBO_POINTS 只记次数）已遵循。

## 2026-11-21 10:13（子代理单次运行）
- 观察到的数据：kpi 10:10 生成。近15分钟 10 战 10 杀、1 死（10:09:11，被 Young Goretusk、Dust Devil 围攻），承伤 132，DPS 估算 14.1，cast_fails 5（Sap 目标战斗中 2、Sinister Strike invalid target 2、Backstab not_behind 1）。近60分钟 59 战 59 杀、1 死，承伤 742，cast_fails 25（Backstab not_behind 7、code 70 共 8、Sinister Strike invalid target 5）。API 109 次/分（status 65，无卡死）。账本：近60分钟收入 187 铜、支出 54 铜（修理），无异常。
- 日志要点（09:59–10:13）：09:59:30 因 502 掉线后自动重进（已报 core low，本轮不重复）；09:56:28、10:00:51 两次闷棍 Defias Trapper 都报「目标战斗中」（code 102）；10:08:20 Linyeshfive 被 Dust Devil 打，10:08:36 本人「分头打怪」单独去打 Young Goretusk（36 码）；10:08:55 队长喊撤，本人停手跟撤；10:09:11「赶路时被攻击，停下来战斗」后约 20 秒从满血掉到 0 死亡（deaths.jsonl hp_last_30s）。10:09:15 按 P176 不在尸体处复活，去灵魂医者复活（10:09:19，复活虚弱 5 分钟，期间不开怪）。
- 判断：死亡与 REST_HP、BEHIND_TARGET 无关。REST_HP 只在脱战时生效，这次死亡发生在撤退途中。两层原因都在公共代码：(1) 分头打怪在 Dust Devil 刚出现约 16 秒后，于它的游荡区内单独挑怪；(2) 撤退途中被攻击即停下战斗（lib.py「赶路时被攻击，停下来战斗」），与 P168(c) 已报的问题相同。
- 闷棍：两次 Sap 失败都是怪在闷棍前已被队友打上，属拉怪时机或配合问题，不改代码。
- 攻略：没有卡住的任务，未补查攻略。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未跑 py_compile（文件未改）。
- 上报：report.json 新增 1 条 core（mid）：分头打怪未避开刚出现的 Dust Devil，撤退途中被攻击后停下战斗。
- 应用的指导：[g1]（code 70 为 NO_COMBO_POINTS，偶发，不改 ROTATION）；[g5]（闷棍失败原因已记录，不改）；[g6]（invalid target 只记数量，未报 core）。未触发：[g2]（死亡不在灵魂医者复活后的虚弱期内）、[g3]（无距离 <5 码的 ERR out of range）、[g7]（_split_tick NameError 已 20 多分钟未出现）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Backstab not_behind / NO_COMBO_POINTS 只记次数）已遵循。

## 2026-11-21 10:24（子代理单次运行）
- 观察到的数据：kpi 10:20 生成。近15分钟 8 战 8 杀、1 死（10:09:11，被 Young Goretusk、Dust Devil 围攻，已在上一条 journal 和 report.json 上报），承伤 100，DPS 估算 10.5，cast_fails 4（Sinister Strike invalid target 2、Backstab not_behind 1、Eviscerate code 70 1）。近60分钟 50 战 50 杀、1 死，承伤 651，cast_fails 20（Backstab not_behind 5、Sinister Strike invalid target 5、Slice and Dice code 70 4、Eviscerate code 70 2、Sap code 102 2）。API 168 次/分（look 71、inventory 37、status 33），高于上一轮的 109 次/分，但无卡死。账本：近60分钟收入 191 铜、支出 54 铜（修理），无异常。
- 日志要点（10:08–10:23）：10:09:11 阵亡后按 P176 去灵魂医者复活（10:09:19，复活虚弱 5 分钟）；10:12 起多次「看不到队长的集火目标，先回队长身边」，与 g8 / 23:53 已报 party 的同一问题，本轮不重复上报；10:20:54 「分头打怪」去打 Young Goretusk（8 码），距 Dust Devil 最后一次出现（10:09）已 11 分钟，超过队长 10 分钟不分头打怪的指令窗口；10:20:08、10:21:04 的 Eviscerate / Slice and Dice 报 code 70。
- 攻略：查到的 quest 日志里没有当前卡住的任务。11:00 的 The Collector 交不了记录是之后的日志，不在本窗口，本轮不补查。
- 判断：死亡与 REST_HP、BEHIND_TARGET 无关，死因是 Dust Devil 围攻，已有 report。cast_fails 为 invalid target（目标出视野）和 code 70（连击点不足），都是偶发计数，不改 ROTATION。Sap 102 属拉怪时机问题，不改。参数样本充足（50 战），但 0 死的部分仍无调参依据，参数维持初始值。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，py_compile 通过（文件未改动）。
- 上报：无新增 report.json 条目。已有的 core（mid，分头打怪与撤退被攻击）和 core（low，502 掉线）仍有效，本轮不重复。
- 应用的指导：[g1]（code 70 记作 NO_COMBO_POINTS，不改 ROTATION）、[g6]（invalid target 只记数量，未报 core）、[g5]（Sap 102 只记录，不改代码）。未触发：[g2]（最近一次死亡发生在灵魂医者复活之前，之后无死亡）、[g3]（无 ERR out of range 且距离 <5 码的记录）、[g7]（最近 120 行 a3 日志无 NameError）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时不单独去远处打怪、Backstab not_behind / NO_COMBO_POINTS 只记次数）已遵循。注意：advice 的「10 分钟」窗口与 10:20 分头打怪的间隔是 11 分钟，属于边界情况，已记录，未判为违规。

## 2026-11-21 10:33（子代理单次运行）
- 观察到的数据：kpi 10:30 生成。近15分钟 9 战 9 杀、0 死，承伤 53，DPS 估算 8.0，cast_fails 4（Sinister Strike invalid target 2、Eviscerate / Slice and Dice code 70 各 1）。近60分钟 44 战 44 杀、1 死（10:09:11，Dust Devil 围攻，已报 core mid），承伤 505，cast_fails 17（invalid target 5、code 70 共 6、Backstab not_behind 3、Sap code 102 2）。API 201 次/分（look 110、status 41、inventory 38），无卡死。账本：近60分钟收入 171 铜、支出 54 铜（修理），无异常。
- 日志要点（10:18–10:33）：10:24 Dust Devil 出现后队长喊撤，本人停手跟撤；10:25、10:27、10:29、10:31、10:33 的分头打怪均因 10 分钟内有高级/稀有怪而留在队长身边，符合 advice。10:31 采集 Coyote 报「不在战斗中」失败、Skinning interrupted，属采集时机，不属本角色参数。
- 判断：近 15 分钟 0 死，近 60 分钟唯一死亡 10:09 的 Dust Devil 围攻已在 report.json 上报（core mid 分头打怪与撤退被攻击；core low 502）。REST_HP 只在脱战时生效，这次死亡发生在撤退途中，与 REST_HP、BEHIND_TARGET 无关。Backstab not_behind、invalid target、code 70 都是偶发计数，不改 ROTATION。Sap 102 两次（09:56、10:00）已记录，属拉怪时机问题。样本充足（44 战），但没有反映参数问题的证据，参数维持初始值。
- 公共代码：run.log 中 `_split_tick` NameError 最后一次出现在 09:43:23，此后无新增，确认为瞬态，已在 10:03 的 journal 中记为已解决。
- 攻略：没有卡住的任务（10:09 后无交付失败记录），未补查攻略。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile（文件未改）。
- 上报：无新增 report.json 条目。已有 core（mid，分头打怪与撤退被攻击）和 core（low，502）仍有效，本轮不重复。
- 应用的指导：[g1]（code 70 记作 NO_COMBO_POINTS，不改 ROTATION）、[g5]（Sap 102 只记录，不改代码）、[g6]（invalid target 只记数量，未报 core）、[g7]（_split_tick NameError 自 09:43 起未再出现，视为瞬态）。未触发：[g2]（10:09 灵魂医者复活的 5 分钟虚弱期已过，之后无死亡）、[g3]（无 ERR out of range 且距离 <5 码的记录）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时不单独去远处打怪）已遵循。

## 2026-11-21 10:43（子代理单次运行）
- 观察到的数据：kpi 10:40 生成。近15分钟 6 战 6 杀、0 死，承伤 0，DPS 估算 8.1，cast_fails 3（Backstab not_behind 2、Skinning interrupted 1）。近60分钟 32 战 32 杀、1 死（10:09:11，Dust Devil 围攻，已报 core mid），承伤 343，DPS 估算 9.9，cast_fails 14（Backstab not_behind 4、Sinister Strike invalid target 4、code 70 共 3、Sap code 102 2、Skinning interrupted 1）。API 247 次/分（look 115），无卡死。账本：近60分钟收入 170 铜、支出 54 铜（修理），无异常。
- 日志要点（10:24–10:43）：无死亡；10:24 Dust Devil 出现后队长喊撤，本人停手跟撤；10:25–10:33 分头打怪均因 10 分钟内有高级/稀有怪而留在队长身边，符合 advice；10:31 采集 Coyote 报「不在战斗中」与 Skinning interrupted，属采集时机；10:39 开战前使用 Scroll of Strength 成功。
- 判断：近15分钟 0 死、近60分钟唯一死亡 10:09 已在 report.json 上报（core mid，分头打怪与撤退被攻击；core low，502 掉线）。死因在撤退途中，REST_HP 只在脱战时生效，与本角色参数无关。Backstab not_behind 4 次占 32 战约 12%，低于「超过约 1/3 战场再调参」的观察线；invalid target 为目标出视野后重选，按 [g6] 只记数量；code 70 为 NO_COMBO_POINTS 偶发，不改 ROTATION。样本 32 战足够，但没有参数问题的证据，参数维持初始值。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile（文件未改）。
- 上报：无新增 report.json 条目，已有 core（mid）和 core（low）仍有效，本轮不重复。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g5]（Sap 102 仍为怪在闷棍前已被打上，属拉怪时机，本窗口未新增）；[g6]（invalid target 只记数量，未报 core）；[g7]（run.log 中 _split_tick NameError 最后一次在 09:43:23，此后未再出现，视为瞬态）。未触发：[g2]（10:09 的死亡发生在灵魂医者复活之前，复活后 5 分钟虚弱期内无死亡）、[g3]（无 ERR out of range 且距离 <5 码）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时不单独去远处打怪）已遵循。

## 2026-11-21 10:53（子代理单次运行）
- 观察到的数据：kpi 10:50 生成。近15分钟 17 战 17 杀、0 死，承伤 82，DPS 估算 9.3，cast_fails 4（Backstab not_behind 1、Slice and Dice / Eviscerate code 70 各 1、Sinister Strike invalid target 1）。近60分钟 39 战 39 杀、1 死（10:09:11，Dust Devil 围攻，已报 core mid），承伤 267，cast_fails 15（invalid target 5、not_behind 3、Sap code 102 2、code 70 共 4、Skinning interrupted 1）。账本：近60分钟收入 342 铜，支出仅 10:50 修理 203 铜（kpi 生成于修理前，未计入），无异常。
- 日志要点（10:39–10:53）：无死亡；10:45:53–10:46:15 分头打怪打 Young Goretusk 等，Dust Devil 最后一次出现在 10:24，距今 20 多分钟，不在 advice 的「10 分钟留身边」窗口内，符合规定；10:48 invalid target 为目标出视野后放弃重选；10:45 火堆掉血后挪开，属正常避让；10:52 离队长 155 码，自行规划追赶。
- 判断：近15分钟零死亡、承伤低，近60分钟唯一死亡已在 report.json 上报（core mid、core low）。REST_HP 只在脱战时生效，死亡发生在撤退途中，与参数无关。cast_fails 以 invalid target、code 70、not_behind 为主，均为偶发计数，未超过调参线。样本 39 战充足，但没有参数问题的证据，参数维持初始值（REST_HP=55、BEHIND_TARGET=True）。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile（文件未改）。
- 上报：无新增 report.json 条目。已有 core（mid，分头打怪与撤退被攻击）和 core（low，502 掉线）仍有效，本轮不重复。
- 攻略：没有卡住的任务，未补查攻略。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）、[g5]（本窗口无新 Sap 失败，未改代码）、[g6]（invalid target 只记数量，未报 core）、[g7]（run.log 中 NameError 最后一次在 09:43，之后未再出现）。未触发：[g2]（10:09 死亡发生在灵魂医者复活之前，之后无死亡）、[g3]（无 ERR out of range 且距离 <5 码的记录）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时留在队长身边）已遵循。

## 2026-11-21 11:03（子代理单次运行）
- 观察到的数据：kpi 11:00 生成。近15分钟 13 战 13 杀、0 死，承伤 61，DPS 估算 7.8，cast_fails 8（Slice and Dice / Eviscerate code 70 各 2，Backstab bad_target 2，Sinister Strike invalid target 1，Backstab not_behind 1）。近60分钟 44 战 44 杀、1 死（10:09:11，Dust Devil 围攻，已报 core mid），承伤 281，cast_fails 19。API 237 次/分（look 91），无卡死。账本：近60分钟收入 340 铜，支出 203 铜（修理），无异常。
- 日志要点（10:51–11:03）：无本人死亡。11:02:07 Linyeshfive、11:03:16 Linyeshfive 相继阵亡（非本人，由其自己的记录处理）。10:54 与 11:00 两次「这场不记」，属怪在开打前已被队友打死，不是本人问题。10:55–11:03 多次「看不到队长的集火目标，先回队长身边」，与已报 party 的 g8 同一问题，本轮不重复上报。11:02:36 Backstab out_of_range 一次，距离未知，不满足 [g3]「ERR out of range 且距离 <5 码」的条件，只记数量。
- 判断：死亡与 REST_HP、BEHIND_TARGET 无关。近15分钟 0 死、承伤低，cast_fails 以 code 70（连击点不足）、invalid target、not_behind 为主，均为偶发计数，未过调参线。样本 44 战，但没有参数问题的证据，参数维持初始值（REST_HP=55、BEHIND_TARGET=True）。
- 攻略：没有卡住的任务（当前 focus_quest 11，无交付失败记录），未补查攻略。
- 消费：近60分钟收入 340 铜，支出 203 铜（10:50 修理一次），合理。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile（文件未改）。
- 上报：无新增 report.json 条目。已有 core（mid，分头打怪与撤退被攻击）和 core（low，502 掉线）仍有效，本轮不重复。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g5]（本窗口无 Sap 失败，未改代码）；[g6]（invalid target 只记数量，未报 core）；[g7]（run.log 中 _split_tick NameError 最后一次在 09:43:23，之后未再出现，视为瞬态）。未触发：[g2]（无灵魂医者复活后的死亡）、[g3]（out_of_range 距离未知，不满足条件）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时留在队长身边、不单独去 30 码外打怪）已遵循。

## 2026-11-21 11:12
- 观察：近60分钟 47 战 0 死（最后死亡 10:09:11 Dust Devil 围攻）；近15分钟 15 战 0 死、15 杀。DPS 估算 8.3，承伤 179，经验 1247/时，金币 143 铜/时。
- 施法失败 18 次（0.38/战）：code 70 NO_COMBO_POINTS 6 次（Eviscerate、Slice and Dice）、Backstab not_behind 3、invalid target 5、out_of_range 1、Sap code 102 1 次（11:08:56，怪已进入战斗）。无 code 26；失败数未到调参线。
- 消费：近60分钟收入 350 铜，修理 203 铜（10:50:15 本人一次），占收入 58%，无死亡带动。
- 判断：参数不动（REST_HP=55、BEHIND_TARGET=True）。按 g1 不改 ROTATION。按 g6 invalid target 数量少且无死亡，不报 core。Sap 失败属拉怪时机，不改代码。
- 分头打怪：10 分钟内有 Dust Devil 记录，全程留在队长身边，符合 directives。撤退时跟随队长，符合 advice。
- 上报：修理费占收入偏高，记为 self low。
- 应用的指导：[g1]、[g5]、[g6]。未触发：[g2]（无灵魂医者复活死亡，且已超过 2 小时有效期）、[g3]（out_of_range 无距离数据，不满足条件）、[g7]（run.log 无新 NameError）。
- 指导冲突：无。

## 2026-11-21 11:23（子代理单次运行）
- 观察到的数据：kpi 11:20 生成。近15分钟 21 战 21 杀、0 死，承伤 302，DPS 估算 8.2，cast_fails 8（code 70 NO_COMBO_POINTS 2 次，Backstab not_behind 2，Sap code 102 1，invalid target 2，bad_target 1）。近60分钟 58 战 58 杀、0 死（最后死亡仍是 10:09:11 Dust Devil 围攻），承伤 448，经验 1566/时，金币 178 铜/时，cast_fails 22。API 111 次/分，无卡死。账本：近60分钟收入 381 铜，修理 203 铜（10:50:15，无新增支出）。
- 日志要点（11:03–11:22）：11:08:26 与 11:09:51 两次闷棍 Defias Smuggler 成功；11:08:56 Sap 返回 102（目标已进入战斗），属拉怪时机问题，未改代码。11:02:36 Backstab out_of_range，无距离数据，不满足 [g3] 条件。11:21:06 Linyeshfive 阵亡（非本人，由其自己的记录处理）。11:22:06 离队长 188 码自行追队，本人不是复活虚弱状态，不适用「原地等队长」建议。
- 判断：近15分钟 0 死、承伤低，参数没有问题的证据，REST_HP=55、BEHIND_TARGET=True 维持初始值。code 70 与 Backstab not_behind 为偶发计数，未过调参线，按 g1 不改 ROTATION。invalid target 为目标出视野，按 g6 只记数量。NameError 最后一次在 09:43:23，按 g7 视为已消失。
- 消费：近60分钟收入 381 铜，支出仅 10:50 修理 203 铜，无异常；修理占收入 58% 已在 report.json 以 self/low 上报，本轮不重复。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile。
- 上报：无新增 report.json 条目（已有 core mid 分头打怪、core low 502、core high 赶路/围攻等条目仍有效）。
- 攻略：没有卡住的任务（focus_quest 11，无交付失败），未补查攻略。
- 应用的指导：[g1]、[g5]、[g6]、[g7]。未触发：[g2]（本人无复活后死亡）、[g3]（out_of_range 无距离数据）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时留在队长身边）已遵循。

## 2026-11-21 11:33（子代理单次运行）
- 观察到的数据：kpi 11:30 生成。近15分钟 8 战 8 杀、0 死，承伤 225，DPS 估算 7.6，cast_fails 6。近60分钟 51 战 51 杀、0 死（最后死亡 10:09:11），承伤 407，经验 1417/时，金币 178 铜/时，cast_fails 21（0.41/战）。API 228 次/分，无卡死。账本：近60分钟收入 381 铜，修理 203 铜（10:50:15 一次），与上轮一致，无新增支出。
- 施法失败构成（近60分钟）：code 70 NO_COMBO_POINTS 6 次（Slice and Dice 3、Eviscerate 3），Backstab not_behind 6、bad_target 3、out_of_range 1，Sinister Strike invalid target 2，Sap code 102 1 次（目标已进入战斗），Skinning interrupted 1。无 code 26，失败数未到调参线。
- 日志要点（11:00–11:31）：11:08:26 与 11:09:51 两次潜行闷棍 Defias Smuggler 成功；11:08:56 Sap 报 102 一次。11:15:30 Sinister Strike invalid target 为目标出视野，属偶发。11:31 之后无新死亡。
- 异常（上报 core）：11:14:03 与 11:17:11 本人两次「分头打怪」单独去打 44 码外的怪。同一时段 brain.py 的分头闸门（`party._strong_alert_until`，由 `_note_strong_alert` 设 600 秒）在 11:09:14–11:09:37 有效（日志「10 分钟内出现过高级/稀有怪打人」），按 600 秒推算 11:14、11:17 仍应拦住分头，但没拦。directives 与 party_A advice 都要求 Dust Devil 在场时留在队长身边、不单独去 30 码外打怪，本轮未遵守。无死亡，只记为配合/公共代码问题。
- 判断：参数不动（REST_HP=55、BEHIND_TARGET=True）。近60分钟 0 死、承伤与施法失败数均属偶发，样本 51 战，没有参数问题的证据。
- 攻略：没有卡住的任务（focus_quest 11，无交付失败），未补查攻略。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile。
- 上报：新增 report.json 一条 core（mid）：分头闸门在 11:14、11:17 未拦住本人分头打怪。修理费占收入 58% 的条目已在 11:12 上报（self/low），本轮不重复。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g5]（11:08 两次闷棍成功，Sap 102 单次，不改代码）；[g6]（invalid target 只记数量，未报 core）；[g7]（最后一次 NameError 在 09:43:23，之后未再出现，视为已消失）。未触发：[g2]（本人无复活后死亡）、[g3]（out_of_range 无距离数据，不满足条件）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时留在队长身边）未被本轮的分头行为遵守，已如上报告。

## 2026-11-21 11:43（子代理单次运行）
- 观察到的数据：kpi 11:40 生成。近15分钟 12 战 12 杀、0 死，承伤 125，DPS 估算 9.2，cast_fails 1（invalid target）。近60分钟 58 战 58 杀、0 死（最后死亡仍是 10:09:11 Dust Devil 围攻），承伤 532，经验 1402/时，金币 180 铜/时，cast_fails 19（0.33/战）。API 209 次/分，无卡死。账本：近60分钟收入 383 铜，修理 203 铜（10:50:15 一次），与上轮一致。
- 施法失败构成（近60分钟）：code 70 NO_COMBO_POINTS 6 次（Slice and Dice 3、Eviscerate 3），Backstab not_behind 4、bad_target 3、out_of_range 1，Sinister Strike invalid target 3、bad_target 1，Sap code 102 1 次（目标已进入战斗）。无 code 26，失败数未到调参线。
- 日志要点（11:17–11:43）：11:34:21 本人「分头打怪」单独去打 34 码外的 Harvest Golem，brain.py 闸门没有输出拦截记录（11:22–11:30 每两分钟有「暂不分头」记录，11:30:28 后无记录）。这与 11:33 已上报的分头闸门问题（core mid）是同一问题，本轮不重复上报。11:38:45 Sinister Strike invalid target 为目标出视野，按 g6 不报 core。11:34:18 与 11:41:28 两条「这场不记」为队友先杀，属统计正常。
- 判断：参数不动（REST_HP=55、BEHIND_TARGET=True）。近60分钟 0 死，承伤和施法失败均属偶发，样本 58 战，没有参数问题的证据。
- 攻略：没有卡住的任务，未补查攻略。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile。
- 上报：无新增 report.json 条目。修理费占收入 58% 已在 11:12 上报（self/low），分头闸门已在 11:33 上报（core/mid）。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g5]（本窗口 Sap 仅 102 一次，闷棍成功记录在前一时段，不改代码）；[g6]（invalid target 只记数量，未报 core）；[g7]（最后一次 NameError 在 09:43:23，之后未再出现，视为已消失）。未触发：[g2]（本人无复活后死亡）、[g3]（out_of_range 无距离数据，不满足条件）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时留在队长身边、不单独去 30 码外打怪）：11:34:21 的分头打怪距离 34 码，未遵守，已如上记录。

## 2026-11-21 11:54（子代理单次运行）
- 观察到的数据：kpi 11:50 生成。近15分钟 19 战 19 杀、0 死，承伤 137，DPS 估算 9.8，cast_fails 5（code 70 ×3、invalid target 1、Backstab bad_target 1）。近60分钟 56 战 56 杀、0 死，承伤 488，经验 1349/时，金币 122 铜/时，cast_fails 20（0.36/战）。API 244 次/分，无卡死。账本：近60分钟收入 122 铜，无支出（修理仍是 10:50 的 203 铜）。
- 施法失败构成（近60分钟）：code 70 NO_COMBO_POINTS 7 次（Eviscerate 4、Slice and Dice 3），Backstab not_behind 4、bad_target 4、out_of_range 1，Sinister Strike invalid target 2、bad_target 1，Sap code 102 1 次（闷棍目标已进入战斗，11:08:56）。无 code 26，失败数未到调参线。
- 日志要点（11:26–11:54）：11:26–11:30 闸门每两分钟有「暂不分头」；11:30:28 后闸门无输出，之后 11:34:21、11:49:36、11:51:49 三次本人单独分头打怪（34–42 码），违反 directives/advice。11:08 与 11:09 两次潜行闷棍 Defias Smuggler 成功。11:38、11:40 的 invalid target 是目标出视野，按 g6 不报 core。
- 判断：参数不动（REST_HP=55、BEHIND_TARGET=True）。近60分钟 0 死，承伤和施法失败均属偶发，样本 56 战。Backstab not_behind/bad_target 各 4 次，未到调参线，继续观察。
- 攻略：没有卡住的任务，未补查攻略。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile。
- 上报：report.json 追加一条 core（mid），分头闸门 11:30 后失效并复现分头打怪（11:33 条目的新证据）。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g5]（11:08 闷棍成功、11:09 再成功，Sap 102 单次，不改代码）；[g6]（invalid target 目标出视野，未报 core）。未触发：[g2]（本人无复活后死亡）、[g3]（out_of_range 仅 1 次且无距离数据）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时留在队长身边、不单独去 30 码外打怪）未被 11:34–11:51 的分头行为遵守，已如上报告。

## 2026-11-21 12:03（子代理单次运行）
- 观察到的数据：kpi 12:00 生成。近15分钟 23 战 23 杀、0 死，承伤 164，DPS 估算 7.9，cast_fails 7（0.3/战）：Eviscerate code 70 ×2、Backstab bad_target ×2、Backstab invalid target ×1、Sinister Strike invalid target ×1、Skinning interrupted ×1，均偶发。近60分钟 65 战 65 杀、0 死（最后死亡仍是 10:09:11），承伤 591，经验 1595/时，金币 141 铜/时，cast_fails 20（0.31/战）。API 268 次/分，无卡死。账本：近60分钟收入 141 铜，无支出（10:50 的修理 203 铜已出窗口）。
- 日志要点（11:58–12:01）：11:59:42 本人「分头打怪」去打 Young Goretusk（10 码），12:00:59 再次「分头打怪」去打 Coyote（44 码）。12:00 时 Dust Devil 是否在场未能从 kpi 确认，因此不判定为违反 directives。
- 判断：参数不动（REST_HP=55、BEHIND_TARGET=True）。0 死，承伤与施法失败均属偶发，没有参数问题的证据。
- 配合问题：分头打怪仍在发生，与 11:54 已上报的 core（mid）为同一问题，本轮不重复上报。
- 攻略：没有卡住的任务，未补查攻略。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile。
- 上报：无新增 report.json 条目。
- 消费：近60分钟收入 141 铜、无支出，正常。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g6]（invalid target 只记数量，未报 core）。[g5] 本窗口无 Sap 失败，未触发。未触发：[g2]（本人无复活后死亡）、[g3]（out_of_range 无距离数据，不满足条件）。
- 指导冲突：无。

## 2026-11-21 12:13（子代理单次运行）
- 观察到的数据：kpi 12:10 生成。近15分钟 17 战 17 杀、0 死，承伤 200，DPS 估算 7.0，cast_fails 4（Backstab bad_target/invalid target 各 1、Eviscerate code 70 ×1、Skinning interrupted ×1）。近60分钟 63 战 63 杀、0 死（最后死亡仍是 10:09:11 Dust Devil 围攻），承伤 679，经验 1640/时，金币 125 铜/时，cast_fails 19（0.3/战）。API 2 次/分，无卡死。账本：近60分钟收入 130 铜，无支出。
- 施法失败构成（近60分钟）：code 70 NO_COMBO_POINTS 7 次（Eviscerate 5、Slice and Dice 2），Sinister Strike invalid target 3，Backstab not_behind 3、bad_target 3、invalid target 1，Skinning interrupted 2。无 code 26，失败数未到调参线。
- 日志要点（12:04 附近）：12:00:59 与 12:04:06 本人「分头打怪」分别去打 44 码的 Coyote、32 码的 Fleshripper；12:00 时 Dust Devil 是否在场无法从 kpi 确认，本轮不判定为违反 directives。11:54 已上报的分头闸门 core（mid）为同一问题，不重复上报。
- 判断：近60分钟 0 死，承伤与施法失败均属偶发，样本 63 战，参数（REST_HP=55、BEHIND_TARGET=True）没有需要调整的证据。
- 攻略：没有卡住的任务（focus_quest 11，无交付失败），未补查攻略。
- 消费：近60分钟收入 130 铜、无支出，正常。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile。
- 上报：无新增 report.json 条目。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g5]（本窗口无 Sap 失败，未触发）；[g6]（invalid target 只记数量，未报 core）。未触发：[g2]（本人无复活后死亡）、[g3]（out_of_range 无距离数据，不满足条件）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时留在队长身边）：12:00 与 12:04 的分头打怪是否违反，取决于 Dust Devil 当时是否在场，待下一轮核对。

## 2026-11-21 12:23（子代理单次运行）
- 观察到的数据：kpi 12:20 生成。近15分钟 5 战 5 杀、0 死，承伤 0，DPS 估算 8.8，cast_fails 1（Sinister Strike invalid target）。近60分钟 56 战 56 杀、0 死（最后死亡仍是 10:09 Dust Devil 围攻），承伤 398，经验 1434/时，金币 494 铜/时，cast_fails 14（0.25/战）。API 242 次/分（look 110、inventory 58、status 45），无卡死。账本：近60分钟收入 499 铜，支出 5 铜（12:13 修理），正常。
- 施法失败构成（近60分钟）：code 70 NO_COMBO_POINTS 5 次（Eviscerate 4、Slice and Dice 1），Sinister Strike invalid target 3，Backstab bad_target 2、not_behind 1、invalid target 1，Skinning interrupted 2。无 code 26，失败数未到调参线。
- 日志要点（11:59–12:22）：11:59:42、12:00:59、12:04:06、12:22:11 共 4 次「[分头打怪]」（10–44 码）。party_A advice 已写明：Dust Devil 最后出现 11:21，10 分钟内未出现时分头闸门放开是设计行为，不用报；本轮不重复上报 11:54 的 core（mid）条目。12:09–12:17 有多次「看不到队长的集火目标，先回队长身边」，属已报过的空转问题（advice 为 low，不重复上报）。
- 判断：近60分钟 0 死，承伤与施法失败均属偶发。code 70 是连击点为 0（NO_COMBO_POINTS），不是没学会，不改 ROTATION。参数没有需要调整的证据，保持 REST_HP=55、BEHIND_TARGET=True。
- 攻略：没有卡住的任务（focus_quest 11，无交付失败），未补查攻略。
- 消费：近60分钟收入 499 铜，修理 5 铜，正常。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile。
- 上报：无新增 report.json 条目。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g5]（本窗口无 Sap 失败，未触发）。guidelines.json 中 g2、g3、g6 的 t 时间戳均早于 2 小时（2026-11-19 / 2026-11-20），按 2 小时过期规则未作为有效指导使用；本轮的 invalid target 处理结论与 g6 一致（只记数量）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 10 分钟外分头闸门放开）已遵循。

## 2026-11-21 12:33（子代理单次运行）
- 观察到的数据：kpi 12:30:20 生成。近15分钟 13 战 0 死、承伤 44、cast_fails 5。近60分钟 67 战 67 杀、0 死（最后一次本人死亡是 10:09 Dust Devil 围攻），承伤 442，经验 1591/时，金币 494 铜/时，cast_fails 17（0.25/战）。API 252 次/分，无卡死。账本：近60分钟收入 499 铜，支出 5 铜（12:13 修理），正常。
- 施法失败构成（近60分钟）：code 70 NO_COMBO_POINTS 7 次（Eviscerate 5、Slice and Dice 2），Sinister Strike invalid target 5（日志 12:17:34、12:28:04、12:30:03 均为「目标已不在视野里」），Backstab bad_target 2、invalid target 1，Skinning interrupted 2。无 code 26，无 out_of_range，失败数未到调参线。
- 日志要点（11:59–12:33）：12:00:59、12:04:06、12:22:11、12:32:29 共 4 次「[分头打怪]」（32–44 码）。Dust Devil 最后出现 11:21，已超过 10 分钟，分头闸门放开是设计行为（advice 已写明），不报。12:02:42–12:17:09 多次「看不到队长的集火目标」，已在 advice 中定为 low 且不重复上报。12:30:05 一次「这场不记」（怪开打前已被队友打死，5 分钟累计 186）。
- 判断：近60分钟 0 死，承伤与施法失败均偶发。code 70 是连击点为 0（NO_COMBO_POINTS），不是没学会，不改 ROTATION。Sinister Strike invalid target 是目标出视野，只记数量。参数没有需要调整的证据，保持 REST_HP=55、BEHIND_TARGET=True。
- 攻略：没有卡住的任务，未补查攻略。
- 消费：近60分钟收入 499 铜，修理 5 铜，正常。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile。
- 上报：无新增 report.json 条目。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g5]（本窗口无 Sap 失败，未触发）。未应用：[g2]、[g3]、[g6]，guidelines.json 中三者的 t 均早于 2 小时（2026-11-19 / 2026-11-20），按 2 小时过期规则不再有效。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 10 分钟外分头闸门放开）已遵循。

## 2026-11-21 12:43（子代理单次运行）
- 观察到的数据：kpi 12:40 生成。近15分钟 25 战 25 杀、0 死，承伤 141，DPS 估算 9.4，cast_fails 7。近60分钟 72 战 72 杀、0 死（最后死亡仍是 10:09:11），承伤 458，经验 1755/时，金币 505/时，cast_fails 19（0.26/战）。API 93 次/分，无卡死。账本：近60分钟收入 510 铜，支出 5 铜（12:13 修理），正常。
- 施法失败构成（近60分钟）：code 70 NO_COMBO_POINTS 9 次（Eviscerate 6、Slice and Dice 3），Sinister Strike invalid target 4（目标已出视野），Backstab bad_target 2、invalid target 1、not_behind 1，Skinning interrupted 2。无 code 26，无 out_of_range，失败数未到调参线。
- 日志要点（11:49–12:43）：12:30:05、12:35:18、12:42:40 三次「这场不记」（怪开打前已被队友打死，5 分钟累计 186 → 192 → 208）；12:04:37 同类。12:15 指令后仍在发生，已报 party（mid）。12:37:57 按分工控制时 Gouge 报 invalid target 一次。12:02–12:17 多次「看不到队长的集火目标」已在 advice 中定为 low，不重复上报。12:22:11、12:32:29、12:34:24 三次「分头打怪」（32–45 码），Dust Devil 最后出现 11:21，超过 10 分钟，闸门放开是设计行为，不报。
- 判断：参数不动（REST_HP=55、BEHIND_TARGET=True）。0 死，承伤和施法失败均偶发。code 70 是连击点为 0，不是没学会，不改 ROTATION。invalid target 只记数量。
- 攻略：没有卡住的任务，未补查攻略。
- 消费：近60分钟收入 510 铜、支出 5 铜，正常。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile。
- 上报：report.json 追加 1 条 party（mid），「协助已死目标」在 12:15 指令后仍复现。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g6]（invalid target 只记数量，未报 core；该条目时间戳已过 2 小时，结论与 g6 一致）。未触发：[g5]（本窗口无 Sap 失败）、[g2]（本人无复活后死亡）、[g3]（out_of_range 为 0）。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、10 分钟外分头闸门放开）已遵循。

## 2026-11-21 12:53（子代理单次运行）
- 观察到的数据：kpi 12:50 生成。近15分钟 23 战 23 杀、0 死，承伤 147，DPS 估算 11.7，cast_fails 3（Eviscerate code 70 ×2、Backstab not_behind ×1）。近60分钟 72 战 72 杀、0 死（最后死亡仍是 10:09:11 Dust Devil 围攻），承伤 526，经验 1667/时，金币 477 铜/时，cast_fails 18（0.25/战）。API 256 次/分，无卡死。账本：近60分钟收入 487 铜，支出 5 铜（12:13 修理），正常。
- 日志要点（12:38–12:53）：12:42:40、12:51:22 两次「这场不记」（开打前已被队友打死，5 分钟累计 208、217）；12:44:16 与 12:45:12 两次「分头打怪」（43 码、4 码）；12:48:57 Dust Devil 再次出现，之后「暂不分头」生效，本人留在队长身边。12:51:47–12:53:04 连续 15 次 502，本人掉出世界，12:53:04 自动重进角色，血量 100%。
- 判断：参数不动（REST_HP=55、BEHIND_TARGET=True）。0 死，承伤与施法失败均偶发。code 70 是连击点为 0（NO_COMBO_POINTS），不是没学会，不改 ROTATION。Backstab not_behind 1 次，未到调参线。
- 上报：不新增 report.json 条目。「这场不记」只写 journal（g7）；60 分钟内无死亡，不报 party。12:51–12:53 的 502 掉线属短暂故障，已自动恢复；09:58 已就同类 502 掉出世界问题报过 core（low），本轮不重复。
- 攻略：没有卡住的任务（focus_quest 11，无交付失败），未补查攻略。
- 消费：近60分钟收入 487 铜、支出 5 铜，正常。
- 改动：无。bot/roles/Linyeshthree.py 未动，未建 versions 备份，未重跑 py_compile。
- 应用的指导：[g1]（code 70 记为 NO_COMBO_POINTS，不改 ROTATION）；[g7]（「这场不记」只记 journal，未上报）。未触发：[g5]（本窗口战斗无闷棍失败）。未应用：[g2]、[g3]、[g6]，guidelines.json 中三者的 t 均早于 2 小时（2026-11-19 / 2026-11-20），已过期。
- 指导冲突：无。directives 与 party_A advice 中给本角色的条目（参数不动、Dust Devil 在场时留在队长身边）已遵循。

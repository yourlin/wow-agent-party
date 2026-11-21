# Linyeshfive 运行日志

## 2026-11-18 13:41:50（首次运行）
- 数据：60分钟 lv6，战斗4场/击杀3，死亡3（2次未知，1次 Young Black Bear 围攻），xp/h 861，金币 175c/h，dps_est 3.8（样本太少），walk_interrupted 74，当前为 ghost。
- 日志：反复出现"尸体够不到（高度差 5-9）→去灵魂医者复活 -> 灵魂医者复活: OK queued"，但状态仍为 ghost，循环近1小时；赶路不断被打断。
- 判断：主因是公共逻辑（尸体高度差/灵魂医者复活未生效/赶路遇怪），不是技能循环。战斗样本<10，不调参。
- 改动：无（bot/roles/Linyeshfive.py 保持默认）。已上报 core。

## 2026-11-18 14:26（第二次运行）
- 数据：近15分钟 0 死、3场3杀、xp/h 568；近60分钟 1 死（Young Black Bear 围攻）、11场10杀、xp/h 504、金币185c/h、dps_est 5.4、walk_interrupted 46（上次74）。已脱离 ghost 循环，13:55 已修理，14:16 学会 Frostbolt。
- 日志：13:49–14:14 大量 Fireball (interrupted)；有 2 次 timeout 报错（网络）。
- 判断：战斗样本仍 <10（15m）/刚到 11（60m），且含幽灵循环脏数据，不据此调参；新学 Frostbolt 的效果需下一轮观察。
- 改动：无。上报一条 low/party：Fireball 频繁被打断。

## 2026-11-18 14:55（第三次运行）
- 数据：近15分钟 0 战斗；近60分钟 0 死、7场7杀、xp/h 277、金币166c/h、dps_est 4.6、walk_interrupted 0（上次46）、errors 2（网络超时）。api 56次/分，主要是 look/status，动作不少。
- 日志：14:24–14:40 Frostbolt 仍被打断约 10 次；14:28 学会 Fire Blast；14:42–14:44 掉队 73–213 码后追上。无死亡。
- 判断：死亡与赶路打断已消失，状态改善；但战斗样本 7 <10，xp/h 下降主要因任务/赶路而非技能循环，不据此调参。
- 改动：无（bot/roles/Linyeshfive.py 保持 REST_MANA=40, RANGED 20–28）。未新增上报（打断问题已于上次上报）。

## 2026-11-18 17:45（第四次运行）
- 数据：近15分钟 11场11杀、0死、xp/h 1104；近60分钟 39场28杀、0死、xp/h 951、dps_est 1.8、承伤 16、errors 0、walk_interrupted 0、lag 3。api 99次/分（look 53），动作正常。
- 日志：Frostbolt interrupted 15:16–17:35 约 70 条，几乎都成对出现，间隔与战斗/协助开怪重合；承伤极低，说明不是被怪打断，更像施法时同时有移动/跟随指令（follow 12次/分）。16:33 一次离队长 526 码，之后追上。任务不同步（P13）仍在。
- 判断：0 死、承伤低，RANGED 与 REST_MANA 没问题；打断来自公共层（施法时发 follow/移动），改参数无效。样本已够（39场），但无参数能解决，不改。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 core/mid：施法期间不应下发 follow/移动。

## 2026-11-18 18:40（第五次运行）
- 数据：近15分钟 14场13杀、0死、xp/h 1576；近60分钟 26场24杀、0死、xp/h 1565、dps_est 3.4、承伤 61、errors 0、walk_interrupted 0。api 71次/分，动作正常。
- 日志：17:35 后 Frostbolt 被打断仅约 5 次（此前约70次/2h），P14 生效。背包满时多次"没有可卖的东西"，属公共问题（P17 已提）。未单独拉怪，离队长多在 63–110 码内。
- 判断：指标全面好转，无参数需要调整。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-18 19:10（第六次运行）
- 数据：近15分钟 1场1杀、0死、xp/h 80（空档期）；近60分钟 28场27杀、0死、xp/h 791、dps_est 3.5、承伤 61、errors 0、walk_interrupted 0。api 102次/分（look 54），动作正常。背包 9/16，金钱 352 铜。
- 日志：18:40–19:10 仅 3 次 Frostbolt 被打断，离队长多在 60–110 码内，无单独拉怪。没有绷带（0 个）、背包卖不出东西属公共问题（P17）。
- 判断：0 死、低承伤，指标稳定；近15分钟低经验来自小队空档（任务/赶路），不是技能循环。无参数需要调。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-18 19:40（第七次运行）
- 数据：近15分钟 5场4杀、0死、xp/h 848；近60分钟 11场10杀、0死、xp/h 391、dps_est 3.1、承伤 0、errors 0、walk_interrupted 0。api 98次/分（look 54），动作正常。Lv7，背包 9/16，386 铜。
- 日志：19:29–19:36 Frostbolt 被打断 3 对，其余正常；离队长最远 68 码，无单独拉怪；绷带 0、背包卖不出东西属公共问题（P17）。
- 判断：0 死、零承伤，60 分钟战斗仅 11 场（<15），低经验来自小队空档/区域怪等级低（P19/P21），不是参数问题；指导（不在150码外拉怪、围攻先 Frost Nova+Polymorph）已符合。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-18 20:45（第八次运行）
- 数据：近15分钟 5场5杀、0死、xp/h 528；近60分钟 13场13杀、0死、xp/h 381、dps_est 3.7、承伤 17、errors 0、walk_interrupted 0。Lv7，背包 10/16，424→496 铜。api 97次/分，动作正常。
- 日志：20:40 Frostbolt 被打断 1 对，其余正常；离队长最远 94 码，已自行追上；绷带 0、卖不出东西属公共问题（P17）。
- 判断：0 死、低承伤；低经验来自小队刷怪点落空（P24），监督已明确本轮各角色不调参。战斗 13 场 <15。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-18 23:40（第九次运行）
- 数据：近15分钟 0场、0死；近60分钟 1场1杀、0死、xp/h 21、承伤 0、errors 0、walk_interrupted 0。Lv8，背包 10/16。23:07 收到邮件 1,000,000 铜（收邮件，非打怪收入），现有约 100 万铜。api 96次/分，动作正常。
- 日志：22:36–23:04 反复去 Gamili Frosthide 卖东西，没看到 NPC / 没有可卖的东西（公共问题 P17）；绷带 0；23:06 一次 Frostbolt 被打断（协助开怪）。离队长最远 65 码。21:04 与战士一起被 Winter Wolf 打死（60m 窗口外），之后恢复。
- 判断：战斗样本只有 1 场，不据此调参；低经验来自小队空档/跑商店（公共问题）。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 00:40（第十次运行）
- 数据：近15分钟 1场1杀、0死、xp/h 116；近60分钟 10场9杀、1死(Winter Wolf)、xp/h 316、dps_est 3.0、承伤 121、errors 0、walk_interrupted 0。Lv8，约60万铜，背包 9/64（00:05 连买4个 Huge Brown Sack）。api 83次/分，动作正常。
- 日志：00:18 赶路（route_step 46，去 Thrawn Boltar）被 Winter Wolf/Snow Tracker Wolf 连续打断，战士在 53 码外，HP 100→0 约 15 秒，期间只 Polymorph 一次后死亡；战士随后也在同地被 Snow Tracker Wolf 打死。这是赶路被围攻（同 21:04，P31），不是 REST_MANA/RANGED 能管的。00:06/00:09/00:27 烹饪 REAGENTS/interrupted 刷屏（P32）。00:05 同一背包重复购买装备 4 次（花 40 万铜，公共采购逻辑问题）。
- 判断：战斗 10 场 <15，不调参；死亡属赶路被围攻（公共问题）。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 core：重复买背包。

## 2026-11-19 01:10（第十一次运行）
- 数据：近15分钟 0场、0死；近60分钟 6场5杀、1死(00:18 Winter Wolf，赶路围攻)、xp/h 174、dps_est 2.7、承伤 121、errors 0、walk_interrupted 5。Lv8，在 Ironforge，约60万铜，背包 9/64。api 24次/分(status 22、move_to 2)，空转轻微。
- 日志：00:49–00:51 离队长 60 码反复规划追赶，随后正常；01:08/01:10 烹饪 REAGENTS/interrupted 刷屏（P32），01:10 学会 Tailoring。死亡同 P31/P37，不归我的参数管。
- 判断：战斗 6 场 <15，不调参。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 01:45（第十二次运行）
- 数据：近15/60分钟均 2场2杀、0死、xp/h 296/74、dps_est 3.2、承伤 0、errors 0、walk_interrupted 0。Lv8，Dun Morogh，约60万铜，背包 9/64。api 73次/分，动作正常。
- 日志：01:26 起离队长最远 106 码，已自行追上；01:37 Arcane Missiles 被打断 1 对；01:43 对 Frostmane Seer 按分工 Polymorph 正常。烹饪 REAGENTS 刷屏（P32）、武器大师不教（P35）属公共问题，已被指挥列为已知。
- 判断：战斗 2 场 <15，不调参；指标无异常。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 02:15（第十三次运行）
- 数据：近15分钟 8场8杀、0死、xp/h 1160；近60分钟 14场14杀、0死、xp/h 553、dps_est 3.6、承伤 0、errors 0、walk_interrupted 1。Lv8，Dun Morogh，约60万铜，背包 12/64。api 70次/分，动作正常。
- 日志：01:47–02:01 Frostbolt/Arcane Missiles 被打断各约 2 对，02:12 Drink(moving) 失败 1 次；离队长最远约 78 码，已自行追上。
- 判断：战斗 14 场 <15，0 死、零承伤，无参数问题。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 02:45（第十四次运行）
- 数据：近15分钟 0场、xp/h 260；近60分钟 18场18杀、0死、xp/h 1568、dps_est 3.5、承伤 0、errors 0、walk_interrupted 1。Lv8，Dun Morogh，约60万铜，背包 10/64。api 64次/分（status 59），动作正常。
- 日志：02:13/02:24 Frostbolt 被打断各 1 对，02:12 Drink(moving) 失败 1 次；离队长最远 78 码，已自行追上；02:18、02:43 交任务（Perfect Stout、Shimmer Stout）正常；绷带 0 属公共问题（P17）。无新死亡（最近一次死亡 00:18，赶路围攻 P31）。
- 判断：战斗 18 场 ≥15，但 0 死、零承伤，问题不在自己参数；指导（150码内、围攻先 Frost Nova+Polymorph）已符合。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 03:10（第十五次运行）
- 数据：近15分钟 0场、xp/h 3560（交任务）；近60分钟 6场6杀、0死、xp/h 2444、dps_est 3.4、承伤 0、errors 0、walk_interrupted 0。Lv8，Loch Modan，约60万铜，背包 9/64。api 65次/分（inventory 22、status 20），动作正常。
- 日志：02:24 Frostbolt 被打断 1 对；02:43、03:03 交 Shimmer Stout / Stout to Kadrell 正常；03:04 邮箱坐标处没看到邮箱（公共问题）；绷带 0（指挥已说明是战士优先，不用改）。最近一次死亡仍是 00:18（赶路围攻 P31）。
- 判断：0 死、零承伤，战斗 6 场 <15；指挥提示若赶路掉队再报，本轮没有新的掉队记录。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 03:45（第十六次运行）
- 数据：近15/60分钟 0场、0死、xp/h 0/1400、承伤 0、errors 0、walk_interrupted 0。Lv8，Loch Modan，约60万铜，背包 9/64。api 62次/分（status 57），动作正常。
- 日志：[a5] 最后动作为 03:10 绷带 0（公共问题，指挥说明战士优先）；03:04 邮箱坐标处没看到邮箱（已知公共问题）；无新死亡（最近一次 00:18 赶路围攻 P31）。
- 判断：战斗 0 场，样本为零，不调参；指导（150码内、围攻先 Frost Nova+Polymorph）已符合。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 04:10（第十七次运行）
- 数据：近15分钟 0场、0死、xp/h 0；近60分钟 0场、xp/h 450、承伤 0、errors 0、walk_interrupted 0。Lv8，zone 显示 Searing Gorge，约60万铜，背包 9/64。api 82次/分（look 48、status 24），动作偏空转。
- 日志：03:10 后 [a5] 几乎无动作；04:03 "没走到 Furen Longbeard（还差1793码，停在 [-7288,-784,297]）"。战士/小队在 Dun Morogh/Elwynn 一带活动，我的位置与小队相距很远。无新死亡（最近 00:18 P31）。
- 判断：0 场战斗，无样本，不调参；问题是掉队/任务目标走不到（公共寻路），不是自己参数。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 core：掉队到 Searing Gorge。

## 2026-11-19 04:40（第十八次运行）
- 数据：近15/60分钟 0场、0死、xp/h 360/540、承伤 0、errors 0、walk_interrupted 0。Lv8，已回到 Dun Morogh，约60万铜，背包 9/64。api 84次/分（status 74），动作正常。
- 日志：04:05 buff 正常，当前在协助 Linyeshtwo 打 Young Black Bear；无新死亡（最近 00:18 P31）。上轮的 Searing Gorge 掉队已恢复。
- 判断：0 场战斗无样本，不调参；指导（150码内、围攻先 Frost Nova+Polymorph）已符合。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 05:10（第十九次运行）
- 数据：近15分钟 0场、0死、xp/h 0；近60分钟 0场、xp/h 90、承伤 0、errors 0、walk_interrupted 0。Lv8，zone 显示 Deeprun Tram，约60万铜。api 33次/分（status 30），lag_events 38。
- 日志：05:11 "[nav] 规划失败，改用服务器寻路: unsupported map_id 369"（地铁地图寻路不支持）；04:05 后无其它动作，最近死亡仍是 00:18（P31）。
- 判断：0 场战斗无样本，不调参；位置进了地铁（P43 相关的公共寻路问题），不是自己参数。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 core：进入 Deeprun Tram，寻路不支持 map 369。

## 2026-11-19 09:40（第二十次运行）
- 数据：近15分钟 0场、0死；近60分钟 9场9杀、0死、xp/h 349、dps_est 4.2、承伤 0、errors 0、walk_interrupted 1。Lv9，Dun Morogh，约60万铜，背包 19/64。api 18次/分，动作正常。cast_fails 45（几乎全是 Frostbolt interrupted，且计入 15m 内 0 场战斗的窗口）。
- 日志：09:05–09:36 反复去 Unguarded Thunder Ale Barrel 交 Bitter Rivals，看不到目标/接口交不了（物体，P41）；09:21 Polymorph out of range 一次；离队长最远 118 码，已自行追上；无新死亡（本角色最近 00:18）。
- 判断：战斗 9 场 <15，0 死、零承伤，问题不在自己参数。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 core：物体交付反复重试。

## 2026-11-19 10:40（第二十一次运行）
- 数据：近15/60分钟 0场、0死、承伤 0、errors 0；xp/h 0/1400（交任务 A Favor for Evershine、Return to Bellowfiz）。Lv9，Dun Morogh，约60万铜，背包 20/64。api 88次/分（status 84），动作正常。kpi 的 cast_fails 45（Frostbolt interrupted）按 P47 是昨日日志重复统计，不采信。
- 日志：10:18、10:25 交任务正常；Bitter Rivals 物体交付仍反复失败（10:22–10:29，P50）；邮箱坐标处没看到邮箱；绷带 0；掉队 632 码（10:35）后 10:37 追到 242 码（P51）。无新死亡（本角色最近 00:18）。
- 判断：战斗 0 场，样本为零，不调参；问题是公共问题（P50/P51）。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报（P50、P51 已在 proposals）。

## 2026-11-19 11:45（第二十二次运行）
- 数据：近15/60分钟 0场、0死、承伤 0；xp/h 0/155。Lv9，Dun Morogh，约60万铜，背包 20/64。api 98次/分（status 57），kpi 的 cast_fails 45 仍是 P47 重复统计，不采信。
- 日志：11:30–11:31 连续 14 次 HTTP 502 Bad Gateway 后"不在世界中，重新进入角色"（服务端/网关问题，非本角色参数）；重进后离队长 851 码，11:43 追到 436 码（P51）；Bitter Rivals 物体交付仍反复失败（P50）；11:18 接 Protecting the Herd。无新死亡（本角色最近 00:18）。
- 判断：战斗 0 场，样本为零，不调参；问题是公共问题（P50/P51、502 掉线）。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报（P50、P51 已在 proposals）。

## 2026-11-19 12:45（第二十三次运行）
- 数据：近15分钟 0场、0死、xp/h 360；近60分钟 0场、xp/h 90、承伤 0、errors 0、walk_interrupted 0。Lv9，Dun Morogh，约60万铜，背包 20/64。api 31次/分，动作正常。kpi 的 cast_fails 45（Frostbolt interrupted）按 P47 是旧数，不采信。
- 日志：12:04 离队长 1039 码、12:26 743 码规划追赶，12:30 绕行避开怪群；11:40 "去(-5368,-2936)连续两段走不动"（P52 隧道段）；Bitter Rivals 物体交付仍失败（P50）。无新死亡（本角色最近 00:18）。
- 判断：战斗 0 场，样本为零，不调参；问题是公共问题（P51/P52/P50），与 RANGED/REST_MANA 无关。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报（均已在 proposals）。

## 2026-11-19 13:45（第二十四次运行）
- 数据：近15分钟 2场、0死、xp/h 332；近60分钟 31场31杀、0死、xp/h 1344、dps_est 4.7、承伤 0、errors 0、walk_interrupted 2。Lv9，Dun Morogh，约60万铜，背包 26/64。api 105次/分（look 54），动作正常。kpi 的 cast_fails 45/53 含 P47 旧数；run.log 今天 12:10–13:45 实际 interrupted：Arcane Missiles 5、Frostbolt 3、Polymorph 1。
- 日志：12:44 炉石回队后战斗正常，Polymorph 分工控制 Rockjaw 生效；13:22–13:28 去 Yanni Stoutheart 走不动（卡 [-5517,-2650,435]，公共寻路 P52）；13:34 离队长 112 码已追上。无新死亡（本角色最近 00:18）。
- 判断：战斗 31 场、0 死、零承伤，指标良好，打断多发生在站位/被怪打到时的偶发，无参数可调；指挥说明 advice 已符合（150码内、围攻先 Frost Nova+Polymorph）。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报（P52 已在 proposals）。

## 2026-11-19 15:10（第二十五次运行）
- 数据：近15分钟 0场、0死、xp/h 0；近60分钟 10场10杀、0死、xp/h 471、dps_est 4.2、承伤 0、errors 1、walk_interrupted 0。Lv9，Loch Modan，约60万铜，背包 30/64。kpi 的 cast_fails 45（Frostbolt interrupted）是 P47 旧数，run.log 14:00 后实际 interrupted 仅 Arcane Missiles 1 次。
- 日志：14:13–14:19 去 Kharanos 交 Beer Basted Boar Ribs 走不到（P62）；14:52 Polymorph 分工控制 Rockjaw Backbreaker 生效；14:54 一次 NameError(_via_entrance)，bot/lib.py 现已有该函数，疑似热更新瞬时问题，未再出现；15:07 接 Distracting Jarven、买 Thunder Ale（Bitter Rivals 流程）；绷带已从 Linyeshtwo 获得 2 个。无新死亡（最近 00:18）。
- 判断：战斗 10 场 <15，不调参；问题均为公共问题（P62 等），已在 proposals。advice 已符合（150码内）。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 17:45（第二十六次运行）
- 数据：近15分钟 0场、0死、xp/h 0；近60分钟 18场18杀、0死、xp/h 567、dps_est 5.1、承伤 0、errors 0、walk_interrupted 3。Lv9，Dun Morogh，约60万铜，背包 33/64，绷带 2 个。kpi 的 cast_fails 39 含 P47 旧数；run.log 16:45 后实际 interrupted：Arcane Missiles 约 8 次、Frostbolt 约 4 次。
- 日志：Polymorph 分工控制 Winter Wolf/Timber/Snow Leopard/Young Black Bear 生效；赶路被攻击 3 次均停下战斗，无死亡（最近 00:18）；Bitter Rivals 物体交付仍失败，Distracting Jarven 走到坐标没看到 NPC（公共问题，已在 proposals）；17:24 离队长 142 码，规划追上。
- 判断：战斗 18 场、0 死、零承伤，指标良好；打断偶发，无参数问题；advice 要求（150码内、先控制）已符合。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 19:10（第二十七次运行）
- 数据：近15分钟 0场、0死；近60分钟 19场19杀、0死、xp/h 674、dps_est 5.1、承伤 0、errors 0、walk_interrupted 4、unreachable 8。Lv10，Dun Morogh，约60万铜，背包 41/64。kpi 的 cast_fails 20（Frostbolt interrupted 16、Arcane Missiles 4），约 1 次/场。
- 日志：Polymorph 分工控制 Winter Wolf/Snow Leopard/Frostmane 系列生效；18:03 Leper Gnome Polymorph 超距失败后本场不再重试（逻辑正常）；18:16 Frostbolt 连续 3 次失败暂停（距离 24）；18:27–18:30 去 (-6056,388) 找 Marryk Nurribit 3 次 path unreachable 放弃（公共寻路）；赶路被攻击 4 次均停下战斗，无死亡（最近 00:18）。
- 判断：战斗 19 场、0 死、零承伤，指标良好；advice（150码内、围攻先 Frost Nova+Polymorph）已符合。打断偶发，无参数问题。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报（寻路 unreachable 属已知公共问题）。

## 2026-11-19 19:45（第二十八次运行）
- 数据：近60分钟 2场2杀、0死、xp/h 174（15m 696）、dps_est 4.9、承伤 0、errors 0、unreachable 4。Lv10，Dun Morogh，约60万铜，绷带 7 个。kpi 的 Frostbolt interrupted 14 含 P47 旧数；19:37 一次 Frostbolt 连续 3 次失败（距离 26.7）后暂停 10 秒，逻辑正常。
- 日志：19:38 交掉 Distracting Jarven 和 Bitter Rivals（Unguarded Thunder Ale Barrel 成功，对应 P69）；19:40 在 Magis Sparkmantle 学了 Frost Nova/Frost Armor/Conjure Water（按 B 队 advice）；19:41 离队长 145 码，追上中；邮箱走到但没看到（公共问题）。
- 判断：战斗仅 2 场 <15，不据此调参；0死零承伤。advice（150码内、围攻先 Frost Nova+Polymorph）符合，Frost Nova 刚学会，后续可用。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 21:10（第二十九次运行）
- 数据：近15分钟 10场、0死；近60分钟 51场51杀、0死、xp/h 2688、dps_est 4.7、承伤 0、errors 0、walk_interrupted 1。Lv10，Dun Morogh，约60万铜，背包 47/64，绷带 16 个。kpi cast_fails 8（Frostbolt 4、Arcane Missiles 4），约 0.16 次/场。
- 日志：Polymorph 分工控制 Rockjaw 系列生效，20:52、21:02 各一次 Polymorph out of range 后本场停试（逻辑正常）；多次「看不到队长的集火目标」属 P74；Recipe: Beer Basted Boar Ribs 需顺路寄给 Linyeshthree（P72 邮箱老问题）。本角色无新死亡（最近 00:18）；21:11 死亡的是 Linyeshone。
- 判断：战斗 51 场、0 死、零承伤，指标良好；Polymorph 超距偶发，不是参数问题；advice（150码内、先 Frost Nova+Polymorph）符合。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 21:45（第三十次运行）
- 数据：近15分钟 0场；近60分钟 28场28杀、0死、承伤0、xp/h 1141、dps_est 4.4、errors 0、walk_interrupted 1、unreachable 1。Lv10，Dun Morogh，约60万铜，背包 47/64。cast_fails 7（Frostbolt 3、Arcane Missiles 3 被打断，Hearthstone 1），约 0.25 次/场。
- 日志：21:24 炉石被打断后步行；21:40 离队长 122 码在追（<150码）；21:22 一条 path unreachable（公共寻路）；Polymorph 分工控制正常。本角色无新死亡（最近 00:18）。
- 判断：战斗 28 场、0 死、零承伤，指标良好，打断偶发，无自己参数问题；advice 符合。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-19 23:13（第三十一次运行）
- 数据：近15分钟 0场；近60分钟 10场10杀、0死、承伤0、xp/h 856、dps_est 7.1、errors 0、walk_interrupted 0、unreachable 0。Lv10，Loch Modan，约60万铜，背包 49/64。cast_fails 5（Arcane Missiles 4、Frostbolt 1 被打断），约 0.45 次/场。
- 日志：22:17 交 The Lost Pilot，接 A Pilot's Revenge（计划完整：Mangeclaw 掉 Mangy Claw）；22:28 离队长 379 码（队长长途），已追回；23:06 离队长 89 码追上中。本角色无新死亡（最近 00:18）。advice（150码内、先 Frost Nova+Polymorph）符合。
- 判断：战斗 10 场 <15，不据此调参；0死零承伤。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。

## 2026-11-20 00:13（第三十二次运行）
- 数据：近15分钟 0场、0死；近60分钟 17场17杀、0死、承伤0、xp/h 950、dps_est 4.2、errors 0、walk_interrupted 3、unreachable 0。Lv10，Loch Modan，约60万铜，背包 55/64。cast_fails 7（Arcane Missiles interrupted 4、Frostbolt interrupted 2、Drink moving 1），0.41 次/场，已低于 0.5。
- 日志：23:14–23:17 对 Tunnel Rat 分工 Polymorph 生效，一次 out of range 后本场停试（逻辑正常）；interrupted 与 zero 承伤并存，多为 Arcane Missiles 引导时被怪的近战/硬直打断，没有明显被近战围住的证据。23:15–23:16 赶路被攻击 3 次均停下战斗。最近死亡仍是 00:18（上一日）。advice（150码内、围攻先 Frost Nova+Polymorph）符合，离队长 ≤103 码。
- 判断：g2 触发条件（cast_fails_per_fight>0.5）当前不成立，且战斗 17 场、0 死、零承伤，不重排 ROTATION。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（150码内等战士拿仇恨再输出，符合）、g2（检查后条件不成立，不调）。

## 2026-11-20 00:43（第三十三次运行）
- 数据：近15/60分钟均 5场5杀、0死、承伤0、xp/h 820（15m 3280）、dps_est 5.5、errors 0、unreachable 0、lag_events 7。Lv10，Dun Morogh，约60万铜，背包 56/64。cast_fails 3（全为 Arcane Missiles interrupted），0.6 次/场（>0.5，但样本仅 5 场）。
- 日志：近 1 小时赶路无被打断；00:33 拿到 Mangy Claw，00:34 交 A Pilot's Revenge（奖励 Craftsman's Dagger 无武器熟练度，已不再尝试装备）；00:40–00:42 对 Rockjaw Backbreaker 分工 Polymorph 两次 out of range 后本场停试（逻辑正常）。Arcane Missiles 被打断时承伤为 0、日志中无被近战围住的记录，也无移动失败（Drink moving 为之前的单次）。无新死亡（最近 00:18 上一日）。
- 判断：g2 条件仅表面成立（0.6，但 5 场样本）；失败时无承伤，没有"被近战打"的证据，战斗<15 场，不重排 ROTATION。advice（150码内、围攻先 Frost Nova+Polymorph）符合。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（150码内等战士拿仇恨再输出，符合）、g2（检查失败时是否移动/被打：均无证据，样本太小，不调）。

## 2026-11-20 01:11（第三十四次运行）
- 数据：近15分钟 0场；近60分钟 15场15杀、0死、承伤0、xp/h 1926、dps_est 5.4、errors 0、unreachable 0、walk_interrupted 0。Lv10，Loch Modan，约60万铜，背包 57/64。cast_fails 7（Arcane Missiles interrupted 5、Frostbolt interrupted 2），0.47 次/场，低于 0.5。
- 日志：00:51–01:10 赶路掉队（306→671 码，最近 269 码），已按服务器寻路追赶，属公共寻路/赶路问题（P51 同类，已有上报，不重复）；00:34 交 A Pilot's Revenge；Polymorph 超距失败后本场停试（逻辑正常）。失败时承伤为 0，无被近战围住或移动的记录。
- 判断：g2 条件（>0.5）不成立，不重排 ROTATION；advice（150码内、围攻先 Frost Nova+Polymorph）符合战斗中表现，赶路阶段掉队属公共代码。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（战斗时在战士范围内、等其拿仇恨再输出，符合）、g2（cast_fails 0.47<0.5，条件不成立，不调）。

## 2026-11-20 01:45（第三十五次运行）
- 数据：近15分钟 0场；近60分钟 14场14杀、0死、承伤0、xp/h 1284、dps_est 5.3、errors 0、unreachable 0、walk_interrupted 0。Lv10，Loch Modan，约60万铜，背包 57/64。cast_fails 4（Arcane Missiles interrupted 2、Frostbolt interrupted 2），0.29 次/场。
- 日志：近期无新死亡（最近 00:18 上一日）；Polymorph 超距后本场停试（逻辑正常）；01:18 离队长 447 码在追，属公共寻路/赶路问题（已有上报，不重复）。advice（150码内、围攻先 Frost Nova+Polymorph）战斗中符合。
- 判断：战斗 14 场 <15，cast_fails 0.29<0.5，g2 不成立；无需调参。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（战斗时在战士范围内、等其拿仇恨再输出，符合）、g2（0.29<0.5，条件不成立，不调）。

## 2026-11-20 02:10（第三十六次运行）
- 数据：近15分钟 0场；近60分钟 4场4杀、0死、承伤0、xp/h 178、dps_est 5.2、errors 0、unreachable 0、walk_interrupted 0、cast_fails 0。Lv10，Dun Morogh，约60万铜，背包 57/64。api 调用 18/分，全是 status，无异常空转。
- 日志：01:46–02:00 只有 buff（Arcane Intellect/Frost Armor）和耐久检查，无战斗；01:18 离队长 447 码在追（公共赶路问题，已有上报）。最近死亡仍是 00:18。指挥说明 B 队 0 战斗是 P86 重开（公共代码），不重复上报。
- 判断：战斗仅 4 场（<15），cast_fails 0；g2 条件不成立；无自己参数问题。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（战斗时在战士范围内、等其拿仇恨再输出，近期无战斗，无违反）、g2（cast_fails 0<0.5，不调）。

## 2026-11-20 09:02（第三十七次运行）
- 数据：近15/60分钟 0场、0死、承伤0、xp/h 0、cast_fails 0、errors 0、unreachable 0。Lv11，Loch Modan，约60万铜，背包 30/64。api 82/分（look/inventory/status 为主），无异常空转。
- 日志：07:55–08:00 在 (-4890,-2969) 三次走不动，离队长最高 427 码，炉石未回成（公共寻路，已有上报）；08:56 掉线后重进角色；08:57 离队长 492 码在追；08:59 接 Rat Catching（计划完整）；09:00–09:01 对 Tunnel Rat 分工 Polymorph、喝蓝药，赶路被攻击停下战斗。最近死亡仍非本角色（最近为 Linyeshthree）。advice（先 Frost Nova+Polymorph、150码内）符合；离队长一度超 150 码属赶路寻路问题（P51 同类，不重复上报）。
- 判断：近 60 分钟 0 战斗（<15），无自己参数问题。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（战斗时靠近战士、等其拿仇恨再输出，无违反）。

## 2026-11-20 09:40（第三十八次运行）
- 数据：近15分钟 0场；近60分钟 2场2杀、0死、承伤0、xp/h 1200、dps_est 3.8、errors 0、unreachable 0、walk_interrupted 1、cast_fails 0。Lv11，Loch Modan，约60万铜，背包 33/64。api 26/分，无异常空转。
- 日志：09:05 交 Rat Catching（奖励 Cavalier's Boots 已装备）；09:00–09:01 对 Tunnel Rat 分工 Polymorph 正常；「看不到队长的集火目标」约 7 次，伴随离队长 137–917 码追赶，属 P51 同类公共寻路问题，指挥已说明不调参。无新死亡。
- 判断：战斗 2 场（<15），cast_fails 0，无自己参数问题。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报（离队长 917 码是否追上，下轮再看，>400 码且 10 分钟没追上才附坐标上报）。
- 应用的 guidelines：g1（战斗时靠近战士、等其拿仇恨再输出，无违反）。

## 2026-11-20 10:43（第三十九次运行）
- 数据：近15/60分钟 0场、0死、承伤0、xp/h 420/105、cast_fails 0（60m 仅 Hearthstone interrupted 1）、errors 0、unreachable 1/4、lag_events 5。Lv11，Loch Modan，约60万铜，背包 33/64。api 81/分，以 status 为主，无异常空转。
- 日志：09:53 离队长 2184 码，追了 40 分钟判走不到；之后 10:01 回到 87 码内，10:20 又掉到 640 码，10:30 仍在轨迹/绕行追赶；07:55–07:59 在 (-4890,-2969) 三次走不动。近 1 小时无战斗、无新死亡（最近死亡均为 Linyeshthree）。
- 判断：战斗 0 场（<15），无自己参数问题；掉队属公共寻路（P51），已满足监督“>400码且10分钟没追上附坐标上报”的条件。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 1 条 core（追队长 2184 码/卡点坐标）。
- 应用的 guidelines：g1（战斗时靠近战士、等其拿仇恨再输出；本段无战斗，无违反）。

## 2026-11-20 11:13（第四十次运行）
- 数据：近15/60分钟 0场、0死、承伤0、xp/h 0/105、cast_fails 0、errors 13（10:45 的 502，已知短暂故障）、unreachable 1/2。Lv11，Loch Modan，约60万铜，背包 33/64。api 97/分，以 status/look 为主，无异常空转。
- 日志：10:45–10:46 全员 502，10:46:56 自动重进；10:59 去 (-5253,-3966) 连续两段走不动（该点是 16–18 级熊/蜘蛛区，指挥已说明 P97 不要去）；11:11 起回到 Forest Lurker 一带，按分工 Polymorph，协助战士。11:12:13 战士被 Forest Lurker 打死，我方 100% 血、距战士 22 码，不是我违反 g1/建议的距离；Arcane Missiles 被打断 2 次（成对，1 次施法），样本太少。
- 判断：近 60 分钟战斗 0 场（<15），无自己参数问题；掉队与卡点属公共寻路（P51/P97），已上报过，不重复。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（战斗时靠近战士 22 码内、等其拿仇恨再输出，符合）。

## 2026-11-20 11:45（第四十一次运行）
- 数据：近15分钟 12场10杀、2死；近60分钟 26场23杀、2死、承伤估算488、xp/h 1037、dps_est 5.2、errors 13（10:45 的 502，已知）、cast_fails 7（0.27/场，Arcane Missiles interrupted 6、Frostbolt bad_target 1）。Lv11，Loch Modan，约60万铜，背包 41/64。api 59/分，无异常空转。
- 日志：11:24:01 战士先被 Elder Black Bear 打死，我 11:24:37 被 Bear+Forest Lurker 围攻打死（36 秒后，血量100%→0 约 17 秒；战死前在绷带，被打断）。11:39:05 战士先被 Mountain Boar/Bear/Lurker 打死，我 11:39:39 随后被打死（34 秒后）。两次都是战士先倒、我独自面对 2–3 只 lv10–12 的怪，仍在 Polymorph/输出，没有撤退。两次都在复活虚弱期，到墓地 (-5352,-2892) 复活。
- 判断：战斗 26 场（≥15），但死因是配合（战士一次拉 2–3 只 10–12 级熊/蜘蛛/野猪、血量掉光无人治疗），不是我的参数：REST_MANA/RANGED_MIN/MAX 不影响；cast_fails 0.27<0.5，g2 不成立。战士倒下后法师不逃，是公共战斗逻辑，不在我的角色文件里可改。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 1 条 party（战士一次扛多只、倒下后法师无撤退）。
- 应用的 guidelines：g1（两次战士被打死时我都在其 3–31 码内且满血，等仇恨再输出，符合）。

## 2026-11-20 12:14（第四十二次运行）
- 数据：近15分钟 6场6杀、0死、承伤120、xp/h 1028、cast_fails 0.17/场；近60分钟 39场36杀、2死、xp/h 1594、dps_est 5.5、cast_fails 10（0.26/场，Arcane Missiles interrupted 8）、errors 14（11:44–11:45 的 502，短暂故障）。Lv11，Loch Modan，约60万铜，背包 30/64。api 123/分，以 look/status 为主，无异常空转。
- 日志：11:24:03 战士释放灵魂，11:24:09 我「离队长 314 码，规划路线追上队长」，11:24:19 赶路被攻击，11:24:37 被 Bear+Lurker 打死，符合 g2 诊断（追战士的灵魂）；11:39 那次无追灵魂行（战士死后 34 秒我才死）。11:43:29 的 "you died" 是 502 前的积压事件，deaths.jsonl 无新记录。advice（被≥2只打时先 Frost Nova 再变羊、HP<50% 后撤到战士身边）已读；12:11 后分工 Polymorph 正常，12:00 后无死亡。
- 判断：战斗 39 场（≥15），但死因是追灵魂（公共代码）和战士被多怪围攻（配合），不是 REST_MANA/RANGED 参数；cast_fails 0.26<0.5。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 1 条 core（追战士灵魂，附 11:24:03 / 11:24:09 两行）。
- 应用的 guidelines：g1（战士被围攻时我在其 3–31 码内且满血，等仇恨再输出，符合）、g2（按其诊断报 core，不改参数）。

## 2026-11-20 12:44（第四十三次运行）
- 数据：近15分钟 7场7杀、0死、承伤130、xp/h 4844、cast_fails 0.29/场；近60分钟 28场27杀、0死、承伤456、xp/h 2220、dps_est 5.6、cast_fails 0.32/场（Arcane Missiles 5、Frostbolt 4，均 interrupted）、errors 14（11:44–11:45 的 502，已知）。Lv11，Loch Modan，约60万铜，背包 32/64。api 50/分，无异常空转。
- 日志：11:43 死后 502、重进角色后回队长身边，之后 12:44 前无死亡；12:36 交 Thelsamar Blood Sausages；12:11 起对 Tunnel Rat/Elder Black Bear 分工 Polymorph 正常；「看不到队长的集火目标」约 9 次、离队长最远 100 码内，未再出现追灵魂行。P99 的「不按他的位置追 / [脱离]」尚无样本（战士近1小时没死）。
- 判断：近60分钟 28 场（≥15）、0死，cast_fails 0.32<0.5，无自己参数问题；指挥建议的「先 Frost Nova 再变羊、HP<50% 后撤」属战斗逻辑，不在我的角色文件内（只有 REST_MANA/RANGED 参数），近 1 小时无死亡，暂无需上报。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（战斗时在队长附近、等战士拿仇恨再输出，无违反）；g2（眼下规则：本轮无追灵魂事件，不触发，不改 RANGED/REST_MANA）。

## 2026-11-20 13:12（第四十四次运行）
- 数据：近15分钟 9场9杀、0死、承伤204、xp/h 1408、cast_fails 0.33/场；近60分钟 29场28杀、1死（12:45:31 被 Tunnel Rat Scout 围攻）、xp/h 2204、dps_est 5.6、cast_fails 0.33/场（Arcane Missiles interrupted 6、Frostbolt 3、141 PREVENTED_BY_MECHANIC 1）、errors 0。Lv11，Dun Morogh，约60万铜，背包 35/64。api 81/分，以 status/look 为主，无异常空转。
- 日志：12:45:29 战士被 Tunnel Rat Vermin+Scout 打死，12:45:31 我随后死（hp_last_30s 前 8 秒一直 100%，9 秒内掉到 0，来不及反应）；战士死后 60 秒内没有「追上队长」日志行，P99 不追灵魂看起来生效。12:47:20「没走到 Gryth Thurden（还差 1563 码）」属公共寻路；12:47:52 复活虚弱期间又死一次，deaths.jsonl 无新记录（积压事件，不采信）。
- 判断：战斗 29 场（≥15），但死因是战士先倒后被围攻（配合/战斗逻辑），cast_fails 0.33<0.5，不是 REST_MANA/RANGED 参数问题。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报（战士被多怪围攻已在 party 报过）。
- 应用的 guidelines：g1（战士被围攻时我在其 12 码内、满血，等仇恨再输出，符合）；g2（眼下规则：本轮 12:45 战士死后我没有追灵魂，不触发，不改参数、不新报）。

## 2026-11-20 13:42（第四十五次运行）
- 数据：近15分钟 0场、0死；近60分钟 15场15杀、1死（12:45:31 被 Tunnel Rat Scout 围攻，战士 2 秒前先死）、承伤220、xp/h 578、dps_est 6.0、cast_fails 0.25/场（Arcane Missiles interrupted 3、141 PREVENTED_BY_MECHANIC 1）、errors 0。Lv11，Dun Morogh，约60万铜，背包 35/64。api 127/分，以 look/status 为主，无异常空转。
- 日志：12:45 后无新死亡；12:47:52 的 "you died" 是积压事件（deaths.jsonl 无新记录）。13:05–13:09 赶路被攻击多次、离队长 136–179 码，随后追上；「没走到 Gryth Thurden」属公共寻路。13:10 后无战斗，只剩配方/耐久检查。advice 读过：本轮无新增要求，g2 继续。
- 判断：战斗刚好 15 场，但死因是战士先倒后围攻（配合/战斗逻辑），cast_fails 0.25<0.5，不是 REST_MANA/RANGED 参数问题。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（战士被打死时我在其 12 码内、满血，等仇恨再输出，符合）；g2（本轮战士死后我没有追灵魂，不触发，不改参数、不新报）。

## 2026-11-20 14:13（第四十六次运行）
- 数据：近15分钟 5场5杀、0死、承伤7、xp/h 624、cast_fails 0；近60分钟 7场、0死、xp/h 230、dps_est 5.4、errors 0。Lv11，Dun Morogh，约60万铜，无收支。api 106/分，以 look/status 为主。
- 日志：13:08 离队长 179 码、14:00 离队长 251 码，均已追上；14:08 赶路被攻击后正常应战；14:13 按分工对 Rockjaw Backbreaker 变羊。无追战士灵魂事件。
- 判断：战斗 7 场（<15），无死亡、无施法失败，不调参。supervisor 指导（被≥2只围攻先 Frost Nova 再变羊、HP<50% 后撤）属战斗逻辑，不在角色文件的参数范围，本轮无死亡样本。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（战斗时在队长附近、等拿仇恨再输出，无违反）；g2（本轮无战士死后追灵魂事件，不触发，不改参数、不新报）。

## 2026-11-20 14:56（第四十七次运行）
- 数据：近15分钟 0场、0死；近60分钟 8场7杀、1死（14:14:07 被 Rockjaw Backbreaker+Bonesnapper 围攻，战士 26 秒前先死；死时战士已在灵魂医者处，距离 1328 码）、承伤169、xp/h 278、dps_est 4.6、cast_fails 0.25/场、errors 16（14:28 的 502，随后重进角色）。Lv11，Ironforge，约60万铜，无支出。
- 日志：14:13:33/14:13:57 按分工对 Backbreaker 变羊两次，14:14 被围攻死亡，灵魂医者复活。14:41:33 战士再死（Stonesplinter 围攻），我回应「不追死亡队长、原地等」，14:41:50 他在灵魂医者复活后我才规划追 1600 码——战士当时是复活状态而非灵魂，且我已在 18 秒后才追，不属 g2 的「追灵魂」模式；两次死亡后都无追灵魂路线日志，P99 保持有效。
- 判断：战斗 8 场(<15)，cast_fails 0.25，不调参。两次团灭都是战士先倒后围攻（配合，已在 party/supervisor 指导中），不是 REST_MANA/RANGED 参数问题。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新增上报。
- 应用的 guidelines：g1（战士被围攻时我在其 22 码内、满血，等仇恨后再输出，符合）；g2（本轮未出现「战士释放灵魂后 60 秒内追灵魂」，不触发，不改参数、不新报）。

## 2026-11-20 15:10（第四十八次运行）
- 数据：近15分钟 0场、0死；近60分钟 2场1杀、1死（14:14:07 被 Rockjaw Backbreaker+Bonesnapper 围攻）、xp/h 85、cast_fails 3（Arcane Missiles/Frostbolt/Hearthstone 各 interrupted 1）、errors 16（14:28 的 502，已重进角色）。Lv11，Ironforge，约60万铜，无支出。api 40/分，以 status 为主，无异常空转。
- 日志：14:41:51 离队长 1600 码，本地路线在 [-5046,-837] 爬陡坡改服务器寻路；14:58:27「追了 17 分钟还离队长 1599 码」按走不到处理；15:01:27 掉队炉石被 15:01:42 打断；15:01:45 离队长 1737 码，又在 [-5367,-2238] 爬陡坡。advice 读过：战士先修理、法师炉石回 Thelsamar，属公共/手动步骤（P109）。
- 判断：战斗 2 场（<15），不调参；掉队卡点是 g2 已知问题，离队长 >400 码且超 5 分钟没追近。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 1 条 core（卡点坐标、离队长距离、停留时长）。
- 应用的 guidelines：g1（无战斗，无违反）；g2（触发：按其要求报 core 附行、距离、时长，不改 RANGED/REST_MANA）。

## 2026-11-20 15:44（第四十九次运行）
- 数据：近15分钟、近60分钟均 0场、0死；xp 42713 来自升级/任务奖励；cast_fails 1（Hearthstone interrupted）、errors 24（15:27 起 TypeError 循环）。Lv11→，Ironforge，60万铜，无收支。api 39/分，以 status 为主。
- 日志：15:27:18 炉石回到 Innkeeper Hearthstove，15:27:37 离队长 70 码即规划追，但 15:27:45 起 goto 返回 None 导致 TypeError（brain.py:3890→lib.py:251）和 hp_pct None 导致 TypeError（brain.py:714）；之后三次「不在世界中，重新进入角色」，15:30–15:38 仍离队长 1631–1787 码，卡点 (-5046,-837)。advice 读过：法师炉石回 Thelsamar 需主 agent 手动（P113）；g16 条件（≥10 分钟距离不变）成立。
- 判断：战斗 0 场，不调参；问题全在公共代码。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 1 条 core（TypeError 栈 + 卡点 + 时长）。
- 应用的 guidelines：g1（无战斗，无违反）；g2（触发：已按其要求报 core 附坐标、距离、时长，不改 RANGED/REST_MANA）。

## 2026-11-20 16:13（第五十次运行）
- 数据：近15/60分钟 0场、0死、cast_fails 0；xp 42713 为升级奖励；errors 24（15:27–15:38 TypeError 循环，已报）。Lv11，Ironforge，60万铜，无收支。api 43/分，以 status 为主。
- 日志：15:54、16:11 追队长均 1836 码，「追了 17–24 分钟还离队长 1836 码」按走不到处理；卡点 (-5045,-843,508)，停留 >90 分钟。advice 无新增（最新 15:17）。
- 判断：战斗 0 场，不调参；问题在公共寻路。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 1 条 core（卡点、距离、时长）。
- 应用的 guidelines：g1（无战斗，无违反）；g2（触发：按要求报 core 附行、距离、时长，不改 RANGED/REST_MANA）。

## 2026-11-20 16:44（第五十一次运行）
- 数据：近15/60分钟 0场、0死（kpi 生成于 16:40）、xp 0、cast_fails 0；16:41:27 新死亡 1 次（被 Stonesplinter Scout+Trogg 围攻，hp 92→0 一秒内，落单离队长 1658 码，Loch Modan）。Lv11，errors 9（15:27 前后 TypeError/超时旧数）。api 40/分，以 status 为主。
- 日志：16:31 飞行落地 Thorgrum Borrelson 离队长 78 码，卡点已解；16:36 修理失败（too far，公共）；16:40 赶路被打，落单被 2 只围；16:43 去灵魂医者 (-5352,-2892) 复活。advice 读过：directives 要求会合后刷 (-5459,-3020)/(-5222,-3020)，避开 (-5385,-2799)；我死在 (-5368,-2721)，正是被要求避开的 Stonesplinter 一带（赶路路线，公共）。
- 判断：战斗 0 场，不调参；死因是赶路落单，非 REST_MANA/RANGED 问题。g2 的陡坡卡点本轮已解除，不再按 g2 报；另报一条 core（路线避开该区）。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 1 条 core。
- 应用的 guidelines：g1（无战斗，无违反）；g2（卡点已解除，不触发，不改参数）。

## 2026-11-20 17:14（第五十二次运行）
- 数据：近15分钟 0场、0死、cast_fails 4（Arcane Intellect/Frost Armor 在飞行中 code 58）；近60分钟 0场、2死（16:41 Stonesplinter 围攻、16:49 Snow Leopard+Mangeclaw 围攻，均赶路落单，离队长 1658/808 码）、xp 0、errors 23（17:06 起 14 次 502 后重进角色）。Lv11，Dun Morogh，约60万铜，无收入。api 62/分，以 status 为主。
- 日志：16:44 复活后骑乘中 First Aid/Food/buff 施法失败（code 57）；17:08 飞行中 buff 失败（code 58），已有「暂停 10 秒」保护；17:13 离队长 378 码继续追，(-5046,-837) 陡坡卡点已不再出现（仅 16:27 一次，之后飞行解开）。
- 判断：战斗 0 场，不调参；死因是落单赶路，不是 REST_MANA/RANGED 问题。g2 本轮不触发（距离已 <400，卡点已解）。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 1 条 core（落单死亡 + 骑乘/飞行中施法失败）。
- 应用的 guidelines：g1（无战斗，无违反）；g2（不触发，不改参数）。

## 2026-11-20 17:44（第五十三次运行）
- 数据：近15分钟 15场14杀、1死（17:35:22 战士先倒，14 秒后我被 Tunnel Rat Forager+Kobold 围攻，hp 86→0 约 8 秒）、dps_est 5.2、xp/h 2100、cast_fails 15（1.0/场，全是 code 57 NOT_MOUNTED）；近60分钟 21场、3死（16:41、16:49 赶路落单，17:35）、cast_fails 43（含 code 58 共 4）。Lv11 Loch Modan，60万铜，支出仅修理 362。
- 日志：17:21–17:43 每次战斗/buff/绷带都报 code 57（持续骑乘），Arcane Missiles/Frostbolt/Polymorph/Frost Nova 全失败；17:35:17 战士倒下后 Frost Nova 失败所以没能脱身。这是骑乘状态未解除，不是 REST_MANA/RANGED 的问题（g3：不改参数）。advice 读过（Polymorph 先 Frost Nova 再变羊）：骑乘下无法执行。
- 判断：战斗 15 场但失败原因是骑乘，不调参；已升级 core high。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 1 条 core。
- 应用的 guidelines：g1（战士先倒，我在其 20 码内，因骑乘无法输出，已报）；g2（不触发，距离 <400）；g3（触发：code 57 判为骑乘问题，报 core 不改参数）。

## 2026-11-20 18:13（第五十四次运行）
- 数据：近60分钟 43场42杀、1死（18:10:29 战士 18:09:56 先倒，33 秒后我被 Tunnel Rat Scout/Forager/Kobold 围攻死亡）、xp/h 1778、dps_est 5.7、承伤254、errors 0；近15分钟 11场、0死、cast_fails 0.27/场。cast_fails 64 中 59 条是 code 57（17:21–17:53），17:54 起不再出现；Lv12，Loch Modan，60万铜，支出仅修理 362。
- 日志：17:54 重进角色后 code 57 消失，战斗正常。18:09:57 Polymorph 对 Forager 超距失败，本场不再尝试；18:10:13 战士倒下后 Frost Nova 并后撤 35 码，仍被追上。advice 读过（Frost Nova 先手/血量<50% 后撤）：已执行，仍在 Tunnel Rat 区被三只围死，选点问题（directives 要求避开 (-4950,-3020)）。
- 判断：近60分钟战斗 43 场，问题出在选点/配合，不是 REST_MANA/RANGED；g3 的 57 已自行消失，不再重报。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。上报 1 条 party。
- 应用的 guidelines：g1（战士先倒，我在其 22 码内，已撤退）；g2（不触发）；g3（57 已于 17:54 消失，不触发，不改参数）。

## 2026-11-20 18:41（第五十五次运行）
- 数据：近60分钟 38场35杀、2死（18:10:29 Tunnel Rat 三只围攻，战士先倒；18:14:20 (-5126,-3029) 追队长途中被 Forest Lurker+Elder Black Bear 围死，均为上轮已记录的死亡）、xp/h 1664、dps_est 5.8、承伤433、errors 0；近15分钟 9场、0死、cast_fails 0.11/场。60m cast_fails 31 中 24 条是 17:54 前的 code 57，之后无；近15分钟只有 1 次 Arcane Missiles 被打断。Lv12 Loch Modan，60万铜，支出 0。
- 日志：18:15 后无死亡，按 advice 在 Elder Black Bear/Tunnel Rat Vermin 稀疏点刷，Polymorph/Frost Nova 正常使用；18:11 复活后 18:13 追队长（411 码）途中被围，已于 18:14 按 g3 上报 core，本轮不重复上报。
- 判断：18:15 起干净 9 场、0死；战斗<15（近15m），问题在追队路线/选点，不是 REST_MANA/RANGED。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新上报。
- 应用的 guidelines：g1（战士先倒时我在其 22 码内并撤退，之后均在战士附近）；g2（不触发，离队长 <400 码）；g3（18:14 死亡已报 core，不重复，不改参数）。

## 2026-11-20 19:14（第五十六次运行）
- 数据：近60分钟 21场18杀、8死、xp/h 1226、dps_est 5.2、cast_fails 0.43/场（6 条是死亡状态下 Honorless Target code 19，非战斗问题）；近15分钟 0场、5死。Lv12 Wetlands，60万铜，无支出。
- 日志：19:05–19:13 死亡循环：灵魂医者 (-3299,-2430) 复活→追离队长 1500–2000 码→20 秒内在 (-3375,-2421) 被 Dragonmaw Bonewarder+Skeleton+Swamprunner 围死，共 8 次。本地路线在 (-3542,-2312) 爬陡坡改用服务器寻路。advice/directives 读过（g4 跨图假距离：此处队长有可达路线，无地铁报错，不适用）。
- 判断：与 REST_MANA/RANGED 无关，属追队路线不查密度/复活后立即赶路（g3 同类），战斗 0 场不能调参。
- 改动：无。上报 1 条 core high。
- 应用的 guidelines：g1（无战士可配合，未触发）；g2（不触发，坐标不是铁炉堡门外）；g3（触发：复活后追队长被围死，报 core 附起点和死亡坐标，不改参数）；g4（核对后不适用）。

## 2026-11-20 19:41（第五十七次运行）
- 数据：近60分钟 6场5杀、11死（均为 19:05–19:14 Wetlands (-3375,-2421) 死亡循环，上轮已报）、xp/h 472、cast_fails 12（11 条是死亡状态下 Honorless Target code 19，1 条 Frostbolt 被打断）；近15分钟 0场、0死、0 xp。Lv12 Wetlands，60万铜，支出 0。
- 日志：19:14:55 最后一次死后，bot 改为「去队长那边要经过密集点，原地等队长来接」（离队长 1288→1164 码），之后 19:18 队长被 Dragonmaw Scout 打死，19:18–19:41 一直「队长是 ghost，原地等他跑尸回来」，我在 Wetlands 满血待命，没再死。advice 读过（Polymorph/Frost Nova 先手，仍有效，但这段无战斗）。
- 判断：近15分钟无战斗、无死亡，没有新问题；死亡循环已于 19:14 自行停止，报告已在 19:14 上报 core，不重复。战斗 6 场，不调参。队长 ghost 已 20+ 分钟，若继续超过很久才算新问题，目前不重报。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新上报。
- 应用的 guidelines：g1（无战士可配合，未触发）；g2（不触发，离队长约 1164 码但非铁炉堡门外卡点）；g3（死亡循环已报，不重复）；g4（无地铁/map 369 报错，不适用）。

## 2026-11-20 20:13（第五十八次运行）
- 数据：近60分钟 5场0杀、9死（均为 19:50–19:54 Wetlands 墓地出口 (-3377,-2420) 被 Dragonmaw Bonewarder+Skeleton 围死，同一死亡循环）、xp 0、cast_fails 8（全是死亡状态 Honorless Target code 19）；近15分钟 0场0死，支出 774 铜（其他 1 笔，修理类，合理）。现在在 Loch Modan 满血，60万铜。
- 日志：19:54 后原地等队长；20:02 起已离开 Wetlands 到 Loch Modan/铁炉堡一带，卖垃圾 601588 铜、做饭、绷带 6 个；「缺技能 Fireball 等，最近训练师 Bink 在 2139 码外超过 700 码上限」属 core 的训练师范围，非本角色参数。20:02/20:07 两次「到了修理商附近没看到修理商」，已在上轮同类处理，仅记录。advice 读过（群怪先 Frost Nova 再 Polymorph，近期无战斗）。
- 判断：死亡循环属 P132/墓地出口行程问题，已报 core，不重复；战斗 5 场不调参。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。新上报 1 条 core low（缺核心法术训练距离上限，Fireball 缺失）。
- 应用的 guidelines：g1（无战士配合，未触发）；g2（不触发，非铁炉堡门外卡点）；g3（死亡循环已报，不重复）；g4（无地铁/map 369 报错，不适用）。

## 2026-11-20 20:43（第五十九次运行）
- 数据：近15分钟 0场、0死、cast_fails 0、xp 1060（kpi 生成于 20:40）；近60分钟 4场、4死（均为 19:45–19:53 Wetlands 墓地出口循环，已报 core）、承伤397、cast_fails 3（全是死亡状态下 Honorless Target code 19）、walk_interrupted 6、unreachable 0。Lv12，Stormwind，60万铜。
- 日志：20:16:59 在铁炉堡训练师 Dink 处学会 Fireball/Conjure Food/Slow Fall/Dampen Magic；20:29 离队长 262 码、20:41 离队长 294 码，都在追回中；20:37 nav「unsupported map_id 369」为公共寻路问题（P43），本轮离队长 294 码，不满足 g4 的 N>3000 条件，不适用。20:38 交 Stormpike's Order 成功。
- 账本：60分钟支出 3033 铜（学技能 2160 合理；「其他」873 铜两笔 774 与 99，明细为空，无法判断是否合理，未上报；20:15 Linyeshtwo/Linyeshfive 各 -99 的重复项若再出现且有明细，再查）。
- 判断：近15分钟无战斗无死亡，19:45–19:53 死亡循环已在 20:13 上报并由 P132 修复，不重复上报。战斗 4 场不足 15，不调参。
- 改动：无（REST_MANA=40, RANGED 20–28 不变）。无新上报。20:13 那条「缺 Fireball 等技能」的 core low 已由 bot 在 20:16 自行解决，不再跟进。
- 应用的 guidelines：g1（近期无战斗，未触发）；g2（离队长 <400 码，不触发）；g3（死亡已报，不重复，不触发）；g4（map 369 报错但距离 294 码，不适用）；g5（转场中缺技能，20:16 已自行学会，不触发）。

## 2026-11-20 20:54（第六十次运行）
- 数据：kpi 生成于 20:50。近15分钟 0场、0死、xp 1060、cast_fails 0。近60分钟 2场、2死（均为 19:45 之后 Wetlands 墓地出口循环，已报 core）、承伤 90、cast_fails 2（全是死亡状态下 Honorless Target code 19）。Lv12，Stormwind，60万铜，60分钟支出 3033（学技能 2160 合理，其他 873 明细为空，沿用上轮判断）。
- 日志：20:46:30 离队长 836 码，20:51:07 记录走通路线 [-8427,600]→[-9249,446]，已追到队长附近；20:53:30 协助 Linyeshtwo 攻击 Mangy Wolf。836 码不在铁炉堡门外卡点 (-5046,-837)，且 5 分钟内追近，不触发 g2。
- 死亡：20:47、20:52 的 Westfall 死亡是 Linyeshone/Linyeshthree/Linyeshfour（Riverpaw 围攻），不是本角色，属配合问题，不写入本 journal 的上报。
- 判断：近15分钟无战斗无死亡，战斗 <15 场，不调参。REST_MANA=40、RANGED 20–28 不变。
- 改动：无。无新上报（20:13 那条缺技能 core low 已由 20:16 学会 Fireball 等解决，不再跟进）。
- 应用的 guidelines：g1（近期无战士开怪，未触发）；g2（836 码但非铁炉堡门外且 5 分钟内追近，不触发）；g3（墓地死亡循环已报，不重复，不触发）；g5（缺技能已在 20:16 解决，不触发）。

## 2026-11-20 21:05（第六十一次运行）
- 数据：kpi 生成于 21:00。近15分钟 4场、0死、xp 52（208/h）、cast_fails 0、承伤6。近60分钟 4场、0死、承伤6、xp 1112、cast_fails 0。Lv12，Elwynn Forest，血量100%，60万铜。
- 账本：60分钟收入 1286（任务奖励 600、卖物品 686），支出 3033（学技能 2160 合理，「其他」873 两笔明细为空，沿用上轮判断，未上报）。
- 日志：20:53–21:03 协助 Linyeshtwo 打 Mangy Wolf / Riverpaw Outrunner；21:01:40 Arcane Missiles 被打断 2 次（偶发）。反复出现「看不到队长的集火目标，先回队长身边」共 6 次（20:56–21:03），每次回队长后又被队友的怪叫去协助。该日志全队共 604 条（a3/a4/a5 都有），属配合/行为问题，已报 core low。
- 死亡：21:02–21:03 的 Westfall 死亡是 Linyeshone/Linyeshthree/Linyeshfour（Defias 围攻），不是本角色，不写入上报。
- 判断：近60分钟战斗 4 场（<15），不调参；cast_fails 为 0，g2/g3/g5 条件均不成立。REST_MANA=40、RANGED 20–28 不变。
- 改动：无。上报 1 条 core low（集火目标不可见时的回队长循环）。
- 应用的 guidelines：g1（小队无战士，未触发）；g2（离队长最远 836 码，20:51 已追近，非铁炉堡门外卡点，不触发）；g3（墓地死亡已报，本轮无死亡，不触发）；g5（Fireball 等已于 20:16 学会，不触发）。

## 2026-11-20 21:13（第六十二次运行）
- 数据：kpi 生成于 21:10。近15分钟 8场、1死（21:04:12，Elwynn Forest，被 Riverpaw Runt、Riverpaw Outrunner 围攻）、承伤156、cast_fails 3（Arcane Missiles 打断 2、Polymorph 打断 1）、dps_est 5.4。近60分钟 10场、1死、xp 1447、dps_est 6.0（战斗场次不足 15）。当前 Elwynn Forest，满血，60万铜。
- 日志：20:56–21:03 反复「看不到队长的集火目标，先回队长身边」，已在 21:05 上报，本次不重复。21:02:23 在离战士 82 码处「赶过去」协助，21:03:44 在 60 码处再次赶去；21:03:59 战士 Linyeshtwo 倒下（身边 4 只怪），法师 Frost Nova 后撤 35 码，21:04:10 对 Outrunner 用 Polymorph，21:04:12 死亡（血量 67%→0 约 2 秒）。
- 复活后：21:06:44 在尸体旁 34 码处复活，离最近敌对怪警戒圈 9 码；21:07:10 离战士 49 码又去协助，21:07:22 日志出现 evt: you died。deaths.jsonl 与 kpi 只记录了 21:04:12 一次，21:07:22 是否为第二次死亡待核对。
- 判断：死亡链有两处配合/公共逻辑问题。(1) 协助范围：bot/brain.py 的 ASSIST_FAR_R=250（P135 第 1 条）让法师在 60–82 码外赶去协助，违反 g1 的「不在离战士 40 码以外输出」，且战士倒下后仍继续输出。(2) 复活后身边有敌对怪仍立即去协助（g3 同类）。两处都在公共代码，不在本角色文件。REST_MANA、RANGED 与这两个死因无关，战斗 10 场（<15），不调参。
- 改动：无。Linyeshfive.py 未改（REST_MANA=40, RANGED 20–28）。
- 上报：2 条 core，协助距离（high）、复活后即协助（mid）。
- 应用的 guidelines：g1（适用于判断，违反 40 码规则的是公共协助范围，已报 core）；g2（离队长最远 189 码，不触发）；g3（适用，复活后行动穿怪群，已报 core）；g5（20:16 已学会 Fireball 等，不触发）。

## 2026-11-20 21:23（第六十三次运行）
- 数据：kpi 生成于 21:20。近60分钟 11场、1死（记录在 deaths.jsonl 的 21:04:12）、承伤262、dps_est 6.6、xp 1525、cast_fails 3（Arcane Missiles 打断 2、Polymorph 打断 1，0.27/场）。近15分钟 3场、0死、cast_fails 0.67/场。当前 Elwynn Forest 满血，60万铜。
- 数据缺口：run.log 21:07:22 有「evt: you died」，但 deaths.jsonl 和 kpi 都没有这次死亡（kpi 近15分钟仍写 deaths 0）。这次死亡是否真发生待核对，前次报告 21:13 已标「待核对」，本轮不重复上报。
- 日志：21:02:23 在离战士 82 码、21:03:44 在 60 码处赶去协助，21:03:59 战士倒下后法师 Frost Nova 后撤 35 码，21:04:12 死亡。21:06:44 复活时尸体旁 9 码内有敌对怪，21:07:10 离战士 49 码又去协助。21:08–21:17 无死亡。「看不到队长的集火目标」循环已在 21:05 报过，本轮不重复。
- 死亡归因：两次死亡都是协助范围（bot/brain.py ASSIST_FAR_R=250）和复活后即协助，属公共代码，已在 21:13 上报 core（high、mid）。21:19、21:22 的 Linyeshthree 死亡是队友，不计入本角色。
- 判断：近60分钟战斗 11 场（<15），不满足调参条件。死因不是 REST_MANA（40）或 RANGED（20–28），不调参。
- 改动：无。Linyeshfive.py 未改。
- 上报：无新增。21:13 的两条 core 上报仍然有效。
- 应用的 guidelines：g1（违反 40 码配合的是 ASSIST_FAR_R 协助范围，已报 core，不在角色文件内处理）；g2（离队长最远 189 码，21:12 已在追，不触发）；g3（复活后即协助导致第二次死亡，已报 core mid）；g5（缺技能不适用，Fireball 等已于 20:16 学会）。

## 2026-11-20 21:33（第六十四次运行）
- 数据：kpi 生成于 21:30。近60分钟 11场、1死（21:04:12，被 Riverpaw 围攻，已报）、承伤262、dps_est 6.6、xp 1525、cast_fails 3（0.27/场，Arcane Missiles 打断 2、Polymorph 打断 1）。近15分钟 0场、0死、xp 0（当前在暴风城，等待/整理，属空档）。60万铜，满血，Stormwind City。
- 核对 21:13 遗留的待核对项（21:07:22 evt: you died）：run.log 中 21:07:22 有 evt: you died，但 deaths.jsonl 和 kpi 都没有记录，且没有「释放灵魂」，之后 21:07:24 buff、21:07:33 拾取、21:08 绷带计数、21:08:33 协助攻击，角色一直在行动。结论：这不是第二次死亡，是事件误报或死亡统计漏计。已在 report.json 上报 core low（只影响统计，不影响战斗）。
- 日志：21:09 起反复「看不到队长的集火目标，先回队长身边」，与 21:05 上报的同一循环，本次不重复上报。21:12:52 离队长 189 码，已按规划追上，未超过 400 码。21:27:39 nav 报 unsupported map_id 369，属公共寻路，已在前次上报里（P43），本次不重复。
- 判断：近60分钟战斗 11 场（<15），不满足调参条件。死因（21:04）是协助距离与配合问题，不在参数范围。REST_MANA=40、RANGED 20–28 不变。
- 改动：无。Linyeshfive.py 未改。
- 上报：1 条 core low（evt: you died 误报/统计漏计）。
- 应用的 guidelines：g1（战士开怪与 40 码规则，本窗口无战士开怪样本，21:04 死因已报 core，不触发）；g2（离队长最远 189 码且已追近，非铁炉堡门外卡点，不触发）；g3（墓地出口循环已修，本窗口无复活后死亡，不触发）；g5（Fireball 等已于 20:16 学会，不触发）。
- 与 agents/supervisor/directives.json 的 21:15 指导一致：B 转场与公共寻路问题不调参。

## 2026-11-20 21:43（第六十五次运行）
- 数据：kpi 生成于 21:40。近15分钟 0场、0死、xp 51（204/h）、cast_fails 0。近60分钟 11场、1死（21:04，已报）、承伤262、dps_est 6.6、xp 516、cast_fails 3（0.27/场，Arcane Missiles 打断 2、Polymorph 打断 1）。60万铜（598886），满血，Elwynn Forest。
- 账本：近15分钟支出 1000 铜，为 21:33 学 One-Handed Swords（合理，非重复购买）；近60分钟「其他」支出 99 铜（4 笔），明细完整，无异常。
- 日志：21:38–21:43 离队长 155 码，四次「规划路线追上队长（预计 28 秒）」都没追近；三次「去 (-9255,706) 连续两段走不动，放弃这次寻路（卡在 [-9275, 552, 119]）」；21:42:51 记为「困在」（10 分钟卡 3 次），并请队长回头接。
- 判断：卡住在寻路层（公共代码），距离 155 码，未达 g2 的 400 码阈值，也不在铁炉堡门外 (-5046,-837)，g2 不触发；但这是新的寻路卡点，按公共寻路问题上报 core（mid）。「看不到队长的集火目标，先回队长身边」循环仍在出现（21:09 至 21:43 约 20 次），已在 21:05 上报过，本轮不重复。战斗 11 场（<15），不调参。
- 改动：无。Linyeshfive.py 未改（REST_MANA=40, RANGED 20–28）。
- 上报：1 条 core mid（Duskwood 边缘 (-9275,552,119) 寻路反复卡死）。
- 应用的 guidelines：g1（近 15 分钟无战士开怪，未触发）；g2（离队长 155 码 <400 码，卡点不在铁炉堡门外，不触发）；g3（复活后死亡未出现，不触发）；g5（Fireball 等已于 20:16 学会，不触发）。
- 与 agents/supervisor/directives.json 的 21:15 指导一致：寻路问题属公共代码，不调参。

## 2026-11-20 21:53（第六十六次运行）
- 数据：kpi 生成于 21:50。近60分钟 11场、1死（21:04，已报）、承伤262、dps_est 6.6、xp 516、cast_fails 3（0.27/场）。近15分钟 0场、0死、xp 51。60万铜（598886），满血，Elwynn Forest。api_rate 61/分，其中 status 44 次、busy 21.5 秒，主要是卡住时的状态轮询。
- 日志：21:08 之后没有远距离协助。21:38 起「看不到队长的集火目标，先回队长身边」和「离队长 155 码，规划路线追上队长」反复出现；21:39–21:53 共 7 次「去 (-9255,706) 连续两段走不动，放弃这次寻路（卡在 [-9275, 552, 119]）」，仍未解决。21:33 学 One-Handed Swords 花 1000 铜，属于一次性学技能，账本无重复购买。
- 核对 21:13 上报：上报写的 ASSIST_FAR_R=250 已过期。bot/brain.py 现在对多怪或血量低于 80% 用 ASSIST_FAR_R=60，单怪且血量 ≥80% 才用 ASSIST_FAR_SOLO_R=250。brain.py 修改时间为 13:47 UTC（北京 21:47）。已在 report.json 追加一条 core low 更正，并建议若要对齐 g1 的 40 码可把多怪值降到 40。
- 判断：战斗 11 场（<15），不满足调参条件。死因、协助距离和寻路卡死都在公共代码，不调 REST_MANA（40）、RANGED（20–28）。
- 改动：无。Linyeshfive.py 未改。
- 上报：1 条 core low（ASSIST_FAR_R 更正）。寻路卡死已在 21:43 上报 mid，本轮不重复；仍在持续，需要 core 处理。
- 应用的 guidelines：g1（40 码规则与 ASSIST_FAR_R=60 有差距，已在更正里写明；无战士开怪样本，不改角色）；g2（离队长最远 155 码，未到 400 码阈值，且不在铁炉堡门外，不触发）；g3（本窗口无复活后死亡，不触发）；g5（Fireball 等已于 20:16 学会，不触发）。
- 与 agents/supervisor/directives.json 的 21:45 指导一致：B 不做参数调整，公共代码问题只上报。

## 2026-11-20 22:04（第六十七次运行）
- 数据：kpi 生成于 22:00。近60分钟 7 场、1 死（22:00:58，被 Defias Bandit 击杀，Elwynn Forest，已在 deaths.jsonl 记录）、承伤 256、dps_est 6.4、xp 464、cast_fails 3（0.43/场，Arcane Missiles 打断 2、Polymorph 打断 1）。近15分钟 0 场、0 死、xp 0。60 万铜（598886），当前 Elwynn Forest，满血。api_rate 23/分，主要是 status 轮询。
- 日志：22:00:03 起「赶路时被攻击，停下来战斗」，22:00:58 死亡，22:01:21 报「没走到 Dungar Longdrink（还差 467 码，停在 [-9301, 533, 83]）」。死亡时队长 Linyeshtwo 距约 98 码。21:56 起跟随队长长途赶路（剩 451 码），21:56:26 出现「跟随中被 move_to 打断」诊断。
- 判断：战斗仅 7 场（<15），不调参。死因是赶路途中被打后原地停下战斗、未回队友身边，属赶路/战斗切换的公共逻辑，不在本角色文件。(-9258,621)、(-9301,533) 一带的「连续两段走不动」与 21:43 已报的 Duskwood 边缘寻路卡死是同一区域，不重复上报，只补充位置。
- 账本：近60分钟支出 1099 铜，其中学技能 1000（One-Handed Swords，21:33，合理），「其他」99 铜（4 笔）已在上轮核对，无异常。
- 改动：无。Linyeshfive.py 未改（REST_MANA=40, RANGED 20–28）。
- 上报：1 条 core mid（赶路中被攻击后原地停下战斗，落单被杀）。
- 应用的 guidelines：g1（无战士开怪样本，未触发）；g2（离队长距离 98 码，不满足 >400 码阈值，卡点也不在 (-5046,-837)，未触发）；g3（复活后无死亡，未触发）；g5（Fireball 等已于 20:16 学会，未触发）。
- 与 supervisor directives 21:45 指导一致：不调参，公共问题只上报。

## 2026-11-20 22:13（第六十八次运行）
- 数据：kpi 生成于 22:10。近60分钟 1 场（dps 9.3，20 秒）、1 死（22:00:58，被 Defias Bandit 击杀，已记录）、承伤 106、xp 129、cast_fails 0。近15分钟 0 场。当前 Elwynn Forest，hp 100，背包 29/64，60 万铜（598886）。api 69/分，主要是 look/status。
- 账本：近60分钟收入 23 铜（拾取），支出 1099 铜：学技能 One-Handed Swords 1000（21:33，已在上轮核对为合理），其他 99 铜。无异常。
- 日志：22:08:32 灵魂医者复活（hp 63%），22:08:36 绷带，22:08:53「evt: you died」，但 deaths.jsonl 没有对应记录，kpi 死亡数仍为 1，22:10 起 alive、hp 100。与 21:07:22 的误报同类，已上报 core low。22:08:57 起离队长 464 码，「去队长那边要经过密集点，原地等队长来接」，到 22:13 仍在等（约 5 分钟）。未满 10 分钟，暂不按 >400 码规则附坐标上报，下轮若仍在等且超过 10 分钟再报。「看不到队长的集火目标」约每分钟一次，属 P74 已知问题。
- 判断：战斗 1 场（<15），死亡发生在赶路途中（已报 core mid），不是 REST_MANA/RANGED 参数问题。本轮无需调参。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40, RANGED 20–28），未建 versions 副本。
- 上报：1 条 core low（22:08:53 误报死亡）。
- 应用的 guidelines：g1（无战士配合的战斗样本，未触发；死亡不在战斗中）；g2（离队长 464 码，但未满 10 分钟，且卡点不是 (-5046,-837)，未触发）；g3（22:08 复活后未追队长，未触发）；g5（Fireball 等已于 20:16 学会，未触发）。
- 与 supervisor directives 指导一致：法师不调参，公共问题只上报。

## 2026-11-20 22:24（第六十九次运行）
- 数据：kpi 生成于 22:20。近60分钟 1 场（dps 9.3）、2 死（22:00:58 Defias Bandit，22:22:01 Defias Bandit，后者 kpi 生成后才发生，deaths.jsonl 已记录）、承伤 106（kpi 时点）、xp 129。cast_fails 0。当前 22:23 复活于 (-9247,518) 附近的尸体处，hp 约 40% 起，Elwynn Forest。api 62/分，主要是 look/status。
- 日志：22:08:32 灵魂医者复活后，22:08:57 起「去队长那边要经过密集点，原地等队长来接（离队长 464 码）」连续 9 分 39 秒，22:18:36 才出发追队长。22:21:09「赶路时被攻击，停下来战斗」，22:21:17 Polymorph 对 Defias Bandit 报 ERR out of range 后本场不再尝试，22:22:01 死亡，坐标 (-9278.4, 505.3)。死亡时队长 Linyeshtwo 距 118 码。
- 核对：22:08:53 的 evt: you died 误报已在 report.json 的 22:13 条上报过，本轮不重复。
- 判断：战斗 1 场（<15），不满足调参条件。两次死亡都在 Defias 区域赶路中，原地停下战斗，是赶路/战斗切换的公共逻辑，不在角色参数内。REST_MANA=40、RANGED 20–28 不变。原地等队长 9 分 39 秒未满 g2 的 10 分钟阈值，且离队长 464 码未到 400 码外的卡点条件之外的新情况，只在本条里补充，不单独上报。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本。
- 上报：1 条 core mid（22:22 死亡，合并 g3 证据：追队长途经 Defias 区域被单独攻击、原地战斗，并附等待 9 分钟的无超时问题）。
- 应用的 guidelines：g1（无战士开怪样本，未触发）；g2（死亡时离队长 118 码，不满足 >400 码；不在铁炉堡门外 (-5046,-837)，未触发）；g3（复活后追队长途中被围死，已报 core，附起点 (-9341,165) 与死亡坐标 (-9278.4,505.3)、汇合那一行 22:18:36，触发）；g5（缺技能不适用，Fireball 已于 20:16 学会）。
- 与 supervisor directives 22:15 指导一致：B 不调参，寻路/战斗切换问题只上报。与 party_B g26「互等超过 3 分钟」相关的等待问题已写进上报 suggestion。

## 2026-11-20 22:33（第七十次运行）
- 数据：kpi 生成于 22:30。近15分钟 4 场、死亡 3（kpi 口径）、承伤 335、dps_est 2.7、xp 364/h、cast_fails 0；近60分钟 4 场、xp 142、支出 1000（学技能 One-Handed Swords，21:33，合理，非重复购买）。账户 598904 铜，背包 30/64。日志截至 22:31，角色仍存活，正在 Polymorph 控制 Defias Bandit。
- 日志与死亡：22:22:01 死亡后，22:24:27、22:26:58 又两次死亡（deaths.jsonl 有记录）。每次都在 Defias 区域（x≈-9280..-9306，y≈500..640）：尸体旁仍有 2–3 只敌对怪，角色却在 34 码外的警戒圈外复活，随即被围攻致死。22:29:30 再一次死亡前后的读条被打断、Fire Blast/Polymorph 报 code 141（SPELL_FAILED_PREVENTED_BY_MECHANIC），与死亡循环同时出现。
- 误报：22:25:55 与 22:29:30 的 evt: you died 后没有「释放灵魂」，之后仍在行动，属误报，与 21:07:22、22:08:53 同类，kpi 的 deaths 计数也偏高。
- 判断：近60分钟战斗 4 场（<15），不满足调参条件。死因是复活点选择（尸体旁有怪仍复活）和赶路/战斗切换，属公共代码和配合，不在 REST_MANA（40）、RANGED（20–28）范围。code 141 的具体前置状态未从日志确认，不据此改技能循环。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本。
- 上报：1 条 core high（尸体旁有怪仍复活的死亡循环，含 22:23–22:29 三次证据）。误报不另开条目，已在 journal 记录。
- 应用的 guidelines：g1（无战士开怪样本，未触发）；g2（死亡时离队长 9–118 码，非 >400 码，卡点不是 (-5046,-837)，未触发）；g3（复活后被围死，已报 core，触发：上报含复活点、尸体坐标和死亡坐标）；g5（Fireball 已于 20:16 学会，未触发）。
- 与 supervisor directives 22:15 指导一致：B 不调参，公共问题只上报。

## 2026-11-20 22:43（第七十一次运行）
- 数据：kpi 生成于 22:40。近60分钟 7 场、5 死（22:00:58、22:22:01、22:24:27、22:26:58、22:34:05，均已在 deaths.jsonl 记录）、xp/h 157、dps_est 3.2、承伤 700。近15分钟 5 场、2 死、xp 92。cast_fails 0，但日志 22:24:08、22:29:30 有 code 141（SPELL_FAILED_PREVENTED_BY_MECHANIC）失败，kpi 的 cast_fails 未计入，不采信该 0。账户 598913 铜，Elwynn Forest，当前 ghost（22:35:54 释放灵魂，22:40:25 因尸体高度差 37 去墓地灵魂医者 (-9341,165) 复活）。
- 日志：22:35:25–22:35:39 赶路轨迹「先走到中段再倒着走」，途中 3 次「赶路时被攻击，停下来战斗」，没走到 William MacGregor（还差 1394 码）。22:40:26 绕行 514→541 码。22:42:45 寻路「连续两段走不动」。这些都是已报过的赶路/寻路/死亡点问题（g3、P51、22:33 core high），本轮不重复上报。
- 判断：战斗 7 场（<15），不满足调参条件。5 次死亡全部在 Elwynn Defias 区域赶路或尸体点，属赶路/战斗切换和复活点选择的公共逻辑，不在 REST_MANA（40）、RANGED（20–28）范围。g1 不触发（无战士开怪样本）；g2 不触发（最近一次记录的离队长距离为 118 码，且卡点不是 (-5046,-837)）；g3 已由 22:33 的 core high 覆盖，本轮不重复；g5 不触发（Fireball 已于 20:16 学会）。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40, RANGED_MIN=20, RANGED_MAX=28），未建 versions 副本。
- 上报：无新增。
- 应用的 guidelines：g1、g2、g3、g5（均按上条说明判断）。
- 与 supervisor directives 22:15 指导一致：B 不调参，公共问题只上报。

## 2026-11-20 22:53（第七十二次运行）
- 数据：kpi 生成于 22:50。近60分钟 7场、5死（kpi 口径，均在 Elwynn Defias 区域，已在 deaths.jsonl 记录）、xp 157、dps_est 3.2、承伤 700、cast_fails 0（kpi 漏计 code 141，见下）。近15分钟 0场、0死。当前 Elwynn Forest，hp 100，60万铜（598917），背包 30/64。22:53:26 在 Kurran Steele 修理 524 铜，合理。
- 日志：22:35–22:43 Defias 区域赶路中 3 次「赶路时被攻击，停下来战斗」，22:40 去墓地灵魂医者 (-9341,165) 复活；22:44:04 灵魂医者复活（hp 63%，虚弱 2 分钟不开怪）；22:44:25 出现 evt: you died，同行 evt: cast failed Linen Bandage（code 19 CASTER_DEAD），但 deaths.jsonl 与 kpi 都没有 22:44 的记录，且 22:44:26 起又有 buff 施法；需要下轮核对是否真死亡。22:44:30 起「队长 Linyeshtwo 是 ghost，原地等他跑尸回来」，到 22:53 仍在等（约 9 分钟）；「看不到队长的集火目标，先回队长身边」每 1–2 分钟一次（P74 已报）。22:43:34 战士死亡，ghost 距离 351 码。
- 判断：近60分钟战斗 7 场（<15），不满足调参条件。死亡全部发生在 Defias 尸体点和赶路途中，已由 22:33 core high（尸体旁怪仍复活）、22:24 mid（赶路/原地等队长无超时）覆盖，本轮只补充证据，不新开条目。原地等待 351 码、未到 g2 的 400 码阈值，不触发。REST_MANA=40、RANGED 20–28 与死因无关，不改。
- 指挥指导核对：supervisor directives B 条款「同片区 30 分钟内死亡 ≥3 人次且炉石可用时，全队炉石回 Thelsamar」在本窗口条件已满足（22:24、22:26、22:34、22:44 共 4 次），但当前队伍仍在原地等 ghost 队长，执行权在主 agent/队长，本 agent 不改动。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40, RANGED_MIN=20, RANGED_MAX=28），未建 versions 副本。
- 上报：无新增（22:24、22:33 两条 core 仍有效）。
- 待核对：22:44:25 是否真实死亡（deaths.jsonl 无记录，kpi 显示 alive）。
- 应用的 guidelines：g1（战士 22:35 死亡时法师在 3 码内，未违反 40 码规则；本段无战士开怪，不触发）；g2（离队长 351 码、未到 400 码阈值，卡点不在铁炉堡门外，不触发）；g3（复活后未主动追队长，等待行为已由 22:24 上报覆盖，不重复上报，本轮不触发新条目）；g5（Fireball 已于 20:16 学会，不触发）。

## 2026-11-20 23:04（第七十三次运行）
- 数据：kpi 生成于 23:00。近60分钟 15场、6死（kpi 口径）、xp 197、dps_est 3.8、承伤 769、cast_fails 0。近15分钟 8场、1死（22:55:49）、承伤 69。当前 Elwynn Forest，hp 100，59.8 万铜（598395），背包 32/64。kpi 的 cast_fails 为 0，但 run.log 22:57:38 有 Linen Bandage 两次 interrupted、23:03:04 有 Frostbolt 两次 interrupted（unknown），kpi 未计入，不采信该 0。
- 死亡核对：deaths.jsonl 有 22:34:05、22:55:49 两条真实死亡。22:57:38 的 evt: you died 无释放灵魂，之后 22:57:39 起仍施放 buff，属误报（与 21:07、22:08、22:44 同类，已多次上报 core low），不重复上报。
- 22:55 死亡过程：22:54:20 Polymorph 对 Defias Cutpurse 报 ERR out of range，本场不再尝试；22:55:20 坦克 Linyeshtwo 倒下，身边 2 只怪，冰霜新星后撤 35 码；随后 22:55:25–22:55:50 连续 4 次「[轨迹] 先走到中段 (-9486,367) 再倒着走」与「赶路时被攻击，停下来战斗」交替，后撤被轨迹回放覆盖，走回怪群，22:55:49 被 Defias Cutpurse / Mangy Wolf 围死。死亡坐标 (-9474.5, 310.3)，坦克在 53 码外。
- 判断：近60分钟战斗 15 场（达到 15 场门槛），但死因不是参数：后撤被轨迹回放覆盖、赶路与战斗来回切换，属公共逻辑（brain.py 轨迹与脱离步骤的先后），不在 REST_MANA（40）、RANGED（20–28）范围。Polymorph 超距失败已有本场不再重试的保护。参数不改。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40, RANGED_MIN=20, RANGED_MAX=28），未建 versions 副本。
- 上报：1 条 core mid（脱离后撤被轨迹回放覆盖，走回怪群致死）。
- 应用的 guidelines：g1（坦克 22:55:20 已倒，Polymorph 在 22:55:41 对怪施放时无战士在场，不适用；未触发）；g2（死亡时离队长 53 码，远低于 400 码，卡点不是 (-5046,-837)，未触发）；g3（死亡发生在坦克倒下后的后撤途中，不是复活后追队长途中，未触发新条目；复活后 22:56:54 在尸体处复活，未追队长）；g5（Fireball 已于 20:16 学会，未触发）。
- 与 supervisor directives 22:45 指导一致：B 不调参；P140 与 Defias 尸体点问题仍是公共项，只补充证据。

## 2026-11-20 23:15（第七十四次运行）
- 数据：kpi 生成于 23:10。近60分钟 19 场、6 死（kpi 口径）、xp 308、dps_est 3.8、承伤 966、cast_fails 1（Frostbolt interrupted，日志 23:03:04 为 2 次，kpi 只计 1）。近15分钟 11 场、2 死。账户 598395 铜，Westfall，当前存活（23:09:48 灵魂医者复活，hp 63%）。
- 死亡核对：deaths.jsonl 有 23:06:09 一条（Dust Devil，Westfall，离战士 5 码，hp 100→0 约 30 秒）。23:10:11 的 evt: you died 后没有释放灵魂，之后正常施法，属误报，与 21:07、22:08、22:44、22:57 同类，不重复上报。
- 判断：近60分钟战斗 19 场，达到调参门槛，但两次死亡的主因不是参数：23:06 是战士未接住仇恨（配合），23:07 释放灵魂前仍在轨迹回放（公共逻辑）。法师开怪距离在战士 5 码内，未违反 g1 的 40 码规则。REST_MANA=40、RANGED 20–28 不改，原因同 22:33 和 23:04 条。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40, RANGED_MIN=20, RANGED_MAX=28），未建 versions 副本。
- 上报：2 条。party mid（23:06 Dust Devil 团灭，战士仇恨与法师脱战节奏）；core mid（死亡后 ghost 状态仍进入轨迹回放，需核对）。
- 应用的 guidelines：g1（法师在战士 5 码内输出，未在 40 码外拉怪，符合）；g2（离队长 5–53 码，不触发）；g3（死亡发生在复活之前，不是复活后追队长途中，不触发）；g5（Fireball 已于 20:16 学会，不触发）。
- 与 supervisor directives 22:45 指导一致：B 不调参，公共问题只上报。

## 2026-11-20 23:24（第七十五次运行）
- 数据：kpi 生成于 23:20。近60分钟 21 场、7 死（kpi 口径）、xp 459、dps_est 5.0、承伤 1106、cast_fails 0.13/场（Frostbolt 2 次、Polymorph 1 次，均 interrupted）。近15分钟 3 场、2 死、xp 151、走路被打断 5 次。当前 Westfall，hp 100，账户 598407 铜，背包 35/64。
- 死亡核对：deaths.jsonl 有 23:06:09、23:14:54 两条真实死亡。23:10:11、23:16:04 的 evt: you died 无释放灵魂记录，之后正常施法，属已多次上报的误报（同 21:07、22:08、22:44、22:57、23:10 类），不重复上报。
- 判断：近60分钟战斗 21 场，达到调参门槛，但两次死亡都不是参数问题。23:14 死亡发生在战士 Linyeshtwo 先倒（23:14:36）之后，法师在 5 码内被 Trapper / Smuggler 围攻，死亡坐标 (-10490,1206) 正是指挥 23:15 指导要求 B 不停留的营地，属配合和路线问题。法师开怪距战士 5 码，未违反 g1 的 40 码规则。REST_MANA=40、RANGED 20–28 不改。
- 消费：近60分钟支出 524 铜（修理 1 次），收入 45 铜。修理属合理类别，死亡偏多但未见重复买同一物品，不上报。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40, RANGED_MIN=20, RANGED_MAX=28），未建 versions 副本。
- 上报：1 条 party mid（23:14 在 Defias 营地团灭，战士先倒后法师被围，与指挥 23:15 指导的区域冲突）。未新增 core 条目，23:04、23:10 两条 core 仍有效。
- 应用的 guidelines：g1（法师在战士 5 码内输出，符合）；g2（离队长 255 码，未到 400 码阈值，不触发）；g3（死亡不发生在复活后追队长途中，不触发）；g5（Fireball 已于 20:16 学会，不触发）。无与任务说明冲突的 guideline。

## 2026-11-20 23:33（第七十六次运行）
- 数据：kpi 生成于 23:30。近60分钟 20 场、kpi 记 4 死，其中真实死亡 2 次（23:07:02 释放灵魂；23:14:54 释放灵魂，deaths.jsonl 有记录）。23:10:11、23:16:04 的 evt: you died 无释放灵魂，属已多次上报的误报，不计。xp 511、dps_est 6.0、承伤 771、cast_fails 3（Frostbolt×2、Polymorph×1，均 interrupted）。近15分钟 4 场、0 死，当前 Elwynn Forest，hp 100，账户 598407 铜，背包 35/64。
- 消费：近60分钟支出 524 铜（修理 1 次），收入 27 铜。修理属合理类别，无重复购买，不上报。
- 死亡分析：
  - 23:07:02 死亡：战士 23:06:09 被 Dust Devil 打死后，法师仍在轨迹回放和「赶路时被攻击，停下来战斗」之间切换。已有 23:10 core 条目，本次不重复。
  - 23:14:54 死亡：法师 23:09:48 在灵魂医者 (-10559,1207) 复活，23:14:08 起在 Defias 营地 (-10490,1206) 附近「赶路时被攻击，停下来战斗」，战士 23:14:36 先倒，法师 18 秒内被围死。死亡坐标 (-10489.9,1205.8)。与指挥 23:15 指导「B 不在该营地停留」冲突，已有 23:24 party 条目，不重复。
- 判断：近60分钟战斗 20 场，达到调参门槛，但两次真实死亡都是配合、路线和赶路逻辑问题，不是参数问题。法师开怪距战士 5 码内，未违反 g1 的 40 码规则。REST_MANA=40、RANGED 20–28 不改。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本。
- 上报：本次未新增 report 条目。23:10 core、23:24 party 两条已覆盖这两次死亡。
- 应用的 guidelines：g1（符合）；g2（离队长 255 码，未到 400 码阈值，不触发）；g3（23:14 死亡发生在复活后 5 分钟、赶路途中，与「复活后追队长途中被围死」部分吻合，但主因是战士先倒后的配合和营地路线，且 23:10 core 已附同一段赶路证据，不另报，不改 RANGED、REST_MANA）；g5（Fireball 已于 20:16 学会，不触发）。无与任务说明冲突的 guideline。

## 2026-11-20 23:43（第七十七次运行）
- 数据：kpi 生成于 23:40。近60分钟 21 场（kpi fights_all 23）、kpi 记 3 死，其中 2 次为真实死亡（23:06:09 Dust Devil、23:14:54 Defias 营地，deaths.jsonl 有记录），第 3 条「Defias Cutpurse, Mangy Wolf」为旧数据，不计。xp 740、dps_est 6.2、承伤 406、cast_fails 3（Frostbolt×2、Polymorph×1，均 interrupted）、cast_fails/场 0.13。近15分钟 7 场、0 死、xp 404，当前 Westfall，hp 100，账户 598492 铜，背包 37/64。
- 死亡核对：deaths.jsonl 近一小时法师自身记录只有 23:06:09、23:14:54；23:31–23:33 的 Riverpaw 死亡是 Linyeshone、Linyeshthree、Linyeshfour，不是法师。
- 消费：近60分钟支出 524 铜（修理 1 次，23:42 城镇修理 345 铜），收入 103 铜。修理属合理类别，无重复购买，不上报。
- 判断：战斗 21 场已达调参门槛，但近一小时法师的两次死亡都已在 23:06、23:14 条目里上报（战士先倒、赶路被围、轨迹回放），主因是配合和路线，不是 REST_MANA 或 RANGED 参数。cast_fails 0.13/场远低于 0.5，偶发打断（23:33:55 Frostbolt 4 个快照，攻击者 Mangy Wolf 24.5 / 28 码，单次施法，样本少，不据此调 RANGED）。参数不改。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40, RANGED_MIN=20, RANGED_MAX=28），未建 versions 副本。
- 上报：本次未新增 report 条目。「看不到队长的集火目标，先回队长身边」重复出现（23:21 至 23:42 约 10 次）已在第 61 次运行报 core low，不重复。
- 应用的 guidelines：g1（战斗中距战士的开怪距离在本轮日志里无直接字段，23:14 死亡时法师与战士距离 38 码，战士已倒；未见 40 码外开怪，无违反）；g2（离队长最高 94 码，未到 400 码阈值，不触发）；g3（本轮无法师在复活后追队长途中被围死的记录，23:14 条目已由 23:24 party 与 23:10 core 覆盖，不另报）；g5（Fireball 已于 20:16 学会，不触发）。无与任务说明冲突的 guideline。

## 2026-11-20 23:53（第七十八次运行）
- 数据：kpi 生成于 23:50。近60分钟 21 场（fights_all 23）、kpi 记 3 死，其中真实死亡 2 次（23:06:09 Dust Devil、23:14:54 Defias 营地，deaths.jsonl 有记录）。第 3 条「Defias Cutpurse, Mangy Wolf」为旧数据，不计。xp 1365、dps_est 6.2、承伤 406、cast_fails 3（Frostbolt×2、Polymorph×1，均 interrupted）、cast_fails/场 0.13。近15分钟 0 场 0 死，当前 Westfall，hp 100，账户 598397 铜，背包 37/64。
- 死亡核对：deaths.jsonl 中法师自身只有 23:06:09、23:14:54；23:10:11、23:16:04 的 evt: you died 无释放灵魂记录，属已多次上报的误报，不计。23:31–23:33 的 Riverpaw 死亡是 Linyeshone、Linyeshthree、Linyeshfour，不是法师。
- 消费：近60分钟支出 869 铜（修理 2 次：约 524 铜、23:42 城镇修理 345 铜），收入 349 铜。修理费超过收入，但根源是两次死亡，已在 23:06、23:14 条目上报。无重复购买，不另报。
- 判断：战斗 21 场已达调参门槛，但近一小时两次真实死亡都是配合和赶路路线问题（战士先倒、赶路被围、轨迹回放），不是 REST_MANA 或 RANGED 参数。23:33:55 Frostbolt 连续 4 个打断快照，攻击者 Mangy Wolf 距离 24.5 / 28 码，属单次偶发，样本少，不据此调 RANGED。
- 日志新增：23:44 起「看不到队长的集火目标，先回队长身边」仍在重复（23:16–23:50 约 15 次），已在第 61 次运行报 core low，不重复。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40, RANGED_MIN=20, RANGED_MAX=28），未建 versions 副本。
- 上报：本次未新增 report 条目。
- 应用的 guidelines：g1（23:28–23:33 的协助和开怪距离无 40 码外输出的记录，符合）；g2（离队长最高 255 码，未到 400 码阈值，不触发）；g3（本窗口无复活后追队长途中被围死记录，不触发）；g5（Fireball 已于 20:16 学会，不触发）。无与任务说明冲突的 guideline。
- 指导执行：directives 中给 Linyeshfive 的「合队后留在坦克身后、等战士拿仇恨再输出」在 23:28–23:33 的协助场次中未见违反，无需改动。

## 2026-11-21 00:03（第七十九次运行）
- 数据：kpi 生成于 00:00。近60分钟 21 场、真实死亡 2 次（23:06:09 Dust Devil、23:14:54 Defias 营地，deaths.jsonl 有记录，均已上报）。xp 1466/h、dps_est 6.7、承伤 349、cast_fails 4（0.19/场，Frostbolt×3、Polymorph×1，均 interrupted）。近15分钟 6 场、0 死、xp 564/h。当前 Westfall，hp 100，账户 598410 铜，背包 38/64。
- 死亡核对：deaths.jsonl 中法师自身只有 23:06:09、23:14:54；23:31–23:33 的 Riverpaw 死亡属 Linyeshone、Linyeshthree、Linyeshfour。
- 消费：近60分钟支出 345 铜（23:42 城镇修理 1 次），收入 355 铜（任务奖励 335）。修理属合理类别，无重复购买，不上报。
- 判断：战斗 21 场已达调参门槛，但两次真实死亡是配合和赶路路线问题（战士先倒、营地选点、赶路被围），不是 REST_MANA 或 RANGED 参数。cast_fails 0.19/场远低于 0.5，打断偶发，不据此调 RANGED。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40, RANGED_MIN=20, RANGED_MAX=28），未建 versions 副本。
- 上报：本次未新增 report 条目。23:10 core、23:24 party 已覆盖两次死亡；「看不到队长的集火目标，先回队长身边」已在第 61 次运行报 core low，近一小时仍反复出现，不重复。
- 应用的 guidelines：g1（日志无法师与战士距离字段，未见 40 码外开怪或拉怪的记录，符合）；g2（离队长 >400 码的最后一次记录在 22:18，本窗口未触发）；g3（23:14 死亡发生在复活后 5 分钟、赶路途中，但 23:10 core 已附赶路与复活时间，23:24 party 已附死亡坐标，不另报，不改 RANGED、REST_MANA）；g5（Fireball 已于 20:16 学会，不触发）。无与任务说明冲突的 guideline。

## 2026-11-21 00:13（第八十次运行）
- 数据：kpi 生成于 00:10。近60分钟 20 场（fights_all 22）、真实死亡 1 次（23:14:54 Defias 营地，deaths.jsonl 有记录，已报）。23:16:04 的 evt: you died 无释放灵魂，属已多次上报的误报，不计。xp 1441、dps_est 8.0、承伤 152、cast_fails 3（0.14/场，Frostbolt×2、Polymorph×1，均 interrupted）。近15分钟 9 场、0 死、xp 660/h，当前 Westfall，hp 100，账户 598417 铜，背包 40/64。
- 消费：近60分钟收入 367 铜（任务奖励 335），支出 345 铜（23:42 城镇修理 1 次），属合理类别，无重复购买。
- 新现象：00:09:21 Frostbolt 连续 3 次返回 ERR invalid target for that spell，服务器目标为 None，但目标距离 13.1 码在射程内。run.log 全文共 9 条（含 a4 的 Mind Blast / Smite / Shadow Word: Pain）。属公共代码的目标同步问题，已报 core mid。不是距离或参数问题，不调 RANGED。
- 判断：战斗 20 场已达调参门槛，但近一小时唯一真实死亡（23:14）已在 23:10 core、23:24 party 条目中覆盖（战士先倒、营地选点、赶路被围）。cast_fails 0.14/场远低于 0.5，打断偶发。REST_MANA=40、RANGED 20–28 不改。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，无需 py_compile。
- 上报：1 条 core mid（invalid target / 服务器目标 None）。「看不到队长的集火目标，先回队长身边」已在第 61 次运行报 core low，仍在重复，不重复上报。
- 应用的 guidelines：g1（法师在战士身后输出，日志无 40 码外开怪或拉怪记录，符合）；g2（近一小时离队长最高 255 码，未到 400 码阈值，不触发）；g3（本窗口无复活后追队长途中被围死记录，23:14 已由既有条目覆盖，不触发）；g5（Fireball 已于 20:16 学会，不触发）。无与任务说明冲突的 guideline。

## 2026-11-21 00:23（第八十一次运行）
- 数据：kpi 生成于 00:20。近60分钟 22 场、0 死（kpi 窗口从 23:20 起，23:06、23:14 两次真实死亡已在窗口外，已在既有条目上报）。xp 1381/h、dps_est 6.6、承伤 28、cast_fails 1（0.05/场，Frostbolt×1，interrupted）。近15分钟 9 场、0 死、xp 708/h、cast_fails 0。当前 Westfall，hp 100，账户 598421 铜，背包 40/64。
- 消费：近60分钟收入 359 铜（任务奖励 335、拾取 24），支出 345 铜（23:42 城镇修理 1 次）。修理属合理类别，无重复购买，不上报。
- 判断：战斗已超过 15 场调参门槛，但近 60 分钟没有自己参数导致的问题。死亡率已降到 0，施法失败 0.05/场，远低于 0.5。REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28 不改。
- 日志核对：`看不到队长的集火目标` 最后一次出现在 23:49:49，之后没有重复，不再上报。`invalid target` 全文从 9 条增到 11 条（新增的两条是 a3、a4 的 21:55 重选目标），距离上次报 core 的基线只增加 2 条，未达到 g6 规定的 +5 补报门槛，不补报。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。
- 上报：本次未新增 report 条目。
- 指导执行：directives 给 Linyeshfive 的「合队后留在坦克身后施法，战士倒下时先 Frost Nova 再远离」在 23:14:38–23:14:54 的一次战斗中只部分执行：Frost Nova 冻住后撤了 15 码，随后被 Defias Smuggler 追上并 Polymorph，最终死亡。这一死亡已由 23:10 core 与 23:24 party 条目覆盖，本次不重复。
- 应用的 guidelines：g1（日志未见 40 码外开怪或拉怪，符合）；g2（近一小时离队长最大距离 255 码，未到 400 码，不触发）；g3（无复活后追队长途中被围死记录，不触发）；g5（Fireball 已于 20:16 学会，近期日志无缺技能提示，不触发）；g6（见上方日志核对，未达补报门槛）。无与任务说明冲突的 guideline。

## 2026-11-21 00:33（第八十二次运行）
- 数据：kpi 生成于 00:30。近60分钟 26 场（fights_all 26）、0 死。xp 1361/h、dps_est 6.0、承伤 112、cast_fails 3（0.12/场，Frostbolt×3，均 interrupted）。近15分钟 8 场、0 死、dps_est 5.3、cast_fails 2（Frostbolt×2，interrupted）。当前 Westfall，hp 100，账户 598434 铜，背包 40/64。
- 消费：近60分钟收入 372 铜（任务奖励 335、拾取 37），支出 345 铜（23:42 城镇修理 1 次）。修理属合理类别，无重复购买，不上报。
- 判断：近60分钟没有真实死亡，承伤和施法失败都低（0.12/场，远低于 0.5，打断偶发）。样本已过 15 场门槛，但没有问题指向自己的参数，REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28 不改。
- 日志核对：「看不到队长的集火目标，先回队长身边」自 23:49:49 后没有再出现。「invalid target」全文 13 条，比上次报 core 时的 9 条多 4 条，未达到 g6 规定的 +5 补报门槛，不补报。00:27:33 那条（a5 Frostbolt 先 target 再重试仍失败）计入同一问题。「[统计] 这场没记」来自 bot/tactics.py，每个进程 300 秒才打一条，不能用它数漏计场次；本小时 kpi 的 fights 与 fights_all 同为 26，未见漏计，不上报。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。
- 上报：本次未新增 report 条目。
- 指导执行：directives 给的「合队后留在坦克身后施法，战士倒下时先 Frost Nova 再远离」在 00:12:22、00:26:03、00:30:38 的近身场次中执行（冰霜新星冻住后撤 15 码），符合。
- 应用的 guidelines：g1（本次日志片段 23:28 起未见 40 码外开怪或拉怪，符合）；g2（日志片段内无离队长 >400 码记录，不触发）；g3（无复活后追队长途中被围死记录，不触发）；g5（Fireball 已于 20:16 学会，近期日志无缺技能提示，不触发）；g6（见日志核对，未达补报门槛）。无与任务说明冲突的 guideline。

## 2026-11-21 00:43（第八十三次运行）
- 数据：kpi 生成于 00:40。近60分钟 27 场（fights_all 27）、0 死、xp/h 1169、dps_est 6.3、承伤 144、cast_fails 3（0.11/场，Frostbolt×3，均 interrupted）。近15分钟 8 场、0 死、xp/h 668、cast_fails 2（0.25/场，Frostbolt×2，interrupted）。当前 Westfall，hp 100，账户 598438 铜，背包 40/64。
- 消费：近60分钟收入 291 铜（任务奖励 250、拾取 41），支出 345 铜（修理 1 次，合理类别）。无重复购买，不上报。
- 判断：战斗已超过 15 场，但近 60 分钟 0 死、承伤可控、施法失败 0.11/场（远低于 0.5），没有问题指向自己的参数。REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28 不改。
- 日志核对：run.log 中 `invalid target` 全文 14 条，比上次报 core 时的 9 条多 5 条，但新增的 00:40:00 是 a3 的 Sinister Strike，a5 自己的仅 00:27:33 一条。按 g6 的规则，只统计 a5 的 Frostbolt 失败；该数不到 +5 门槛，不补报。「看不到队长的集火目标」自 23:49 后未再出现。
- 新现象：00:02:05 与 00:33:12 两次出现「[分解] … MCP 还不能对物品施法，先留着」，00:02:08、00:33:15 出现「[附魔] 可做（等 MCP 支持对物品施法）」。这是公共 MCP 能力缺口，不是参数问题，尚未上报过，本次补报 core low。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。
- 上报：report.json 新增 1 条 core low（物品目标施法缺口，分解/附魔被阻塞）。
- 指导执行：directives 的「合队后留在坦克身后施法，战士倒下时先 Frost Nova 再远离」在 00:12:22、00:30:38 的近身场次执行（冰霜新星冻住后撤 15 码），符合。没有新的 Coyote 营地或 Defias 围攻死亡。
- 应用的 guidelines：g1（日志中 a5 的动作是「赶路时看到身边的队友在战斗，停下来协助」和「协助 …：攻击」，没有 40 码外开怪或拉怪记录，符合）；g2（日志窗口内没有离队长距离记录，kpi 也未给出距离，未判定，未触发上报）；g3（23:33 后无复活后追队长途中被围死，不触发）；g5（Fireball 已于 20:16 学会，不触发）；g6（见上方日志核对，未达补报门槛）。无与任务说明冲突的 guideline。

## 2026-11-21 00:51（第八十四次运行）
- 数据：kpi 生成于 00:50。近60分钟 29 场、0 死、承伤 144、xp/h 628、dps_est 6.1、cast_fails 3（0.10/场，Frostbolt×3，均 interrupted）。近15分钟 7 场、0 死、承伤 0、cast_fails 0。当前 Westfall，hp 100，账户 598451 铜，背包 40/64。
- 消费：近60分钟收入 54 铜（拾取），支出 0 铜，无重复购买。23:42 的修理 345 铜已超出窗口，属合理类别。
- 判断：0 死、施法失败 0.10/场（远低于 0.5），没有问题指向自己的参数。战斗 29 场已过调参门槛，但指标不需要调整。REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28 不改。
- 日志核对：「看不到队长的集火目标」自 23:49 后未再出现。「invalid target」a5 本身只有 00:09:21（3 次连续失败，已在 00:13 上报 core）和 00:27:33 两条，未达 g6 的 +5 补报门槛。
- 新上报（core low）：20:11:59 与 23:20:44 两次走到邮箱坐标找不到邮箱，偏差 35–39 码；开战前检查多次显示背包无药剂。两条都是公共代码或补给问题，写入 report.json。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。
- 指导执行：directives 的「合队后留在坦克身后施法，战士倒下时先 Frost Nova 再远离」在 00:51:18 的近身场次执行（冰霜新星冻住后撤 15 码），符合。
- 应用的 guidelines：g1（日志未见 40 码外开怪或拉怪，符合）；g2（近60分钟没有离队长 >400 码的记录，不触发）；g3（无复活后追队长途中被围死记录，不触发）；g5（Fireball 已于 20:16 学会，不触发）；g6（见上方日志核对，未达补报门槛）。无与任务说明冲突的 guideline。

## 2026-11-21 01:03（第八十五次运行，本地时间 UTC+8）
- 数据：kpi 生成于 01:00。近60分钟 26 场、0 死、承伤 140、xp/h 663、dps_est 5.9、cast_fails 2（0.08/场，Frostbolt×2，均 interrupted）。近15分钟 4 场、0 死、xp/h 668、cast_fails 0。当前 Westfall，hp 100，账户 598451 铜，背包 40/64。
- 消费：近60分钟收入 46 铜（拾取），支出 0 铜，无购买、无修理，不上报。
- 判断：0 死、施法失败 0.08/场（远低于 0.5），没有问题指向自己的参数。战斗 26 场已过门槛，但指标不需要调整。REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28 不改。
- 日志核对（00:51–01:03 增量）：
  - 「invalid target」：a5 的 Frostbolt 本窗口无新增（00:09:21、00:27:33 两条已计入）。01:01:11 出现一次 Fire Blast invalid target（先 target 再重试仍失败），是另一个法术、单次出现，未达 g6 对 Frostbolt 的补报门槛（+5），不补报。
  - 「[统计] 这场没记」仍偶发，是已知统计问题，不用它数场次。
  - 「药剂：包里 []」开战前检查仍有，公共补给问题，已在 00:51 报 core，不重复。
  - 本窗口无离队长 >400 码记录，无复活后追队长被围死，无 Fireball 缺失提示。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。
- 上报：本次未新增 report 条目。
- 指导执行：directives 的「合队后留在坦克身后施法，战士倒下时先 Frost Nova 再远离」在 01:01 的近身场次执行（Young Fleshripper 战斗中协助，未见开怪过远）。
- 应用的 guidelines：g1（日志未见 40 码外开怪或拉怪，协助攻击按队友目标执行，符合）；g2（窗口内无离队长 >400 码记录，不触发）；g3（无复活后追队长途中被围死，不触发）；g5（Fireball 已于 20:16 学会，不触发）；g6（见上方日志核对，未达补报门槛）。无与任务说明冲突的 guideline。

## 第八十六次运行 (2026-11-21 01:13)
- 观察到的数据：60m 23 场、0 死、承伤 146、xp/h 618、dps_est 5.4、cast_fails 3（0.13/场：Frostbolt 被打断 2、Fire Blast invalid target 1）；15m 3 场、0 死、cast_fails 1。api_rate 130/min，主要是 look/status/inventory，无空转迹象。ledger 本时段收入 34 铜（拾取），无支出。
- 判断：死亡为 0，承伤与经验稳定，施法失败率低于 g2 的 0.5/场阈值。1:01:11 的 Fire Blast invalid target 和 01:12:31 的 Frostbolt invalid target 是 P150 已记录的公共问题（先 target 再重试仍失败），本时段单次，未达补报门槛（g6）。战斗 23 场但无参数相关问题，参数仍默认。
- 改动：无。理由：指标稳定，问题不在 RANGED_MIN/MAX、REST_MANA、REST_HP 或施法循环；不改代码。
- 上报：本次未新增 report 条目。已有 core 条目（药剂、邮箱坐标、分解/附魔对物品施法、统计漏记、[读条诊断] 等）仍有效，未重复上报。
- 指导执行：directives 中「合队后留在坦克身后施法」在 00:58–01:06 的协助战斗中有执行（协助 Linyeshone 攻击 Young Fleshripper，未见开怪过远）。advice「合队后留在坦克身后施法」同样执行。「X 在 Dust Devil 游荡范围内」类指令本时段无相关场景。
- 应用的 guidelines：g1（协助攻击按队友目标执行，日志未见 40 码外开怪或拉怪，符合）；g2（近 60 分钟无离队长 >400 码且 10 分钟未追近的记录，不触发）；g3（无复活后追队长途中被围死，不触发）；g5（Fireball 已于 20:16 学会，不触发）；g6（Frostbolt invalid target 本时段 1 次，未达 6 次补报条件，不报）。无与任务说明冲突的 guideline。

## 第八十七次运行 (2026-11-21 01:23)
- 观察到的数据：kpi 生成于 01:20。60m 22 场、0 死、承伤 130、xp/h 568、dps_est 5.1、cast_fails 4（0.18/场：Frostbolt 被打断 2、Fire Blast invalid target 1、Frostbolt invalid target 1）。15m 4 场、0 死、cast_fails 1（Frostbolt invalid target）。api_rate 131/min，主要是 look/status/follow，无空转。ledger 本时段收入 30 铜（拾取），无支出。deaths.jsonl 无新增记录。
- 判断：0 死，施法失败 0.18/场，远低于 0.5，问题不在 RANGED_MIN/MAX、REST_MANA。战斗 22 场已过门槛，但无参数相关问题，参数仍默认不改。
- 日志核对（01:13–01:23 增量）：01:17:12 离队长 148 码，01:17:39 追上；01:23:20 离队长 82 码，远低于 400 码，g2 不触发。无复活后追队长被围死，g3 不触发。无 Fireball 等缺技能提示，g5 不触发。invalid target 的 Frostbolt 本时段 1 次（01:12:31），Fire Blast 1 次（01:01:11），合计未超过 g6 的补报条件（出现「成功」或 60 分钟 >10 次），不补报。药剂「包里 []」在 00:58:08 再次出现，已在 00:51 报 core，不重复。邮箱找不到仅 2 次（20:11、23:20），未到指导要求的第 3 次，不报。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。
- 上报：本次未新增 report 条目。
- 指导执行：directives 的「合队后留在坦克身后施法」在本窗口无可判定的近身场次（01:12 起以协助 Linyeshone 攻击 Young Fleshripper 为主，未见开怪过远），不据此调参。directives 中 Riverpaw Gnoll Bounty 赶路问题属于配合/任务选择，不由本角色参数处理。
- 应用的 guidelines：g1（协助攻击按队友目标执行，日志未见 40 码外开怪或拉怪，符合）；g2（离队长最大 148 码，未到 400 码，不触发）；g3（无复活后追队长途中被围死，不触发）；g5（Fireball 已于 20:16 学会，不触发）；g6（Frostbolt invalid target 本时段 1 次，未达补报条件，不报）。无与任务说明冲突的 guideline。

## 第八十八次运行 (2026-11-21 01:30)
- 观察到的数据：kpi 生成于 01:30。60m 17 场、真实死亡 1 次（01:25:41，Young Fleshripper，(-10090,899)）、承伤 82、xp/h 490、cast_fails 2（invalid target 1 + Fire Blast/Frostbolt 失败各 1，kpi 漏计 bad_target/interrupted）。15m 2 场、1 次死亡（同上）。ledger 60m 收入 17 铜（拾取），支出 0。
- 判断：死因不是参数。01:23:42 起在离队长 200 码追赶途中连续 5 次「赶路时被攻击，停下来战斗」，单人被围死，属赶路逻辑（与第 67、69 次已报的 core mid 同类，新样本）。RANGED_MIN/MAX、REST_MANA 不改。战斗 17 场，但死因与参数无关。
- 日志核对：01:29:32 的 evt: you died 无 deaths.jsonl 记录，复活后角色仍在行动，判为误报，按既有做法不计入死亡。a5 的 Frostbolt invalid target 在过去 60 分钟仅 01:12:31 一次，未达 g6 补报条件。离队长最大 200 码，g2（>400 码）不触发。g3 的「复活后追队长被围死」不触发（死亡发生在复活前的赶路中），本条按 core mid 上报。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。
- 上报：report.json 新增 2 条 core：(1) mid，赶路被攻击停下战斗致死（附时间线和坐标）；(2) low，01:29:32 evt: you died 误报。
- 指导执行：directives 的「合队后留在坦克身后施法」本窗口无近身战斗可判，不据此调参。「邮箱找不到」未再出现，不报。「药剂：包里 []」01:33 仍出现，已在 00:51 报过 core，不重复。
- 应用的 guidelines：g1（协助攻击按队友目标执行，日志未见 40 码外开怪或拉怪，符合）；g2（最大离队长 200 码，不触发）；g3（死亡非复活后追队长，不触发，但按 core 上报赶路问题）；g5（Fireball 已于 20:16 学会，不触发）；g6（Frostbolt invalid target 本时段 1 次，不补报）。无与任务说明冲突的 guideline。

## 第八十九次运行 (2026-11-21 01:53)
- 观察到的数据：kpi 生成于 01:50。60m 15 场、真实死亡 1 次（01:25:41，Young Fleshripper，(-10090,899)，已在 01:30 上报 core mid）、承伤 68、xp/h 431、dps_est 4.8；15m 4 场、0 死。施法失败：01:00–01:53 共 8 次（Frostbolt invalid target 3、Fire Blast invalid target 1、Fire Blast bad_target 1、Frostbolt bad_target 1、Frostbolt 被打断 2），约 0.5/场，主要是目标无效，不是参数问题。api_rate 43/min，主要是 status/look，无空转。ledger 60m 收入 2 铜（拾取），支出 0，无购买、修理。
- 判断：唯一死亡发生在离队长 200 码追赶途中连续「赶路时被攻击，停下来战斗」，属赶路/路线逻辑（P154 与 core mid 已报，directives 也已并入 P154），不是 RANGED_MIN/MAX、REST_MANA 的问题，不调参。战斗 15 场已过门槛，但死因与参数无关，参数保持默认。
- 日志核对（00:51–01:53 增量）：离队长最大 200 码，g2（>400 码）不触发；死亡在复活前赶路中，不是复活后追队长，g3 不触发；无 Fireball 缺失提示，g5 不触发；Frostbolt invalid target 在本窗口 3 次、Fire Blast 2 次，未达 g6 补报条件（需出现「成功」或 60 分钟 >10 次），不补报；「药剂：包里 []」01:33 再次出现，已在 00:51 报过 core，不重复。01:29:32 的 evt: you died 误报已在 01:30 报过，本次不重复。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：死因在公共赶路逻辑，指标无参数相关问题。
- 上报：本次未新增 report 条目。
- 指导执行：directives 的「合队后留在坦克身后施法」在 01:45 的协助 Linyeshone 攻击 Young Fleshripper 中执行，未见开怪过远；「灵魂医者复活后不单人追队」「赶路被怪围攻已并入 P154」本窗口与本角色无新增样本。
- 应用的 guidelines：g1（协助攻击按队友目标执行，日志未见 40 码外开怪或拉怪，符合）；g2（不触发）；g3（不触发）；g5（不触发）；g6（Frostbolt invalid target 未达补报条件，不报）。与任务说明无冲突的 guideline。

## 第九十次运行 (2026-11-21 02:03)
- 观察到的数据：kpi 生成于 02:00。60m 13 场、真实死亡 1 次（01:25:41，Young Fleshripper，(-10090,899)，已在 01:30 上报 core mid）、承伤 60、xp 279、dps_est 4.7；15m 3 场、0 死、xp/h 208。施法失败：60m 5 次（Frostbolt invalid target 3、Fire Blast invalid target 1、Frostbolt bad_target 1），15m 1 次（01:48:08 Frostbolt invalid target）。api_rate 128/min，主要是 look 62、status 34，无空转。ledger 60m 收入 776 铜（卖物品 774、拾取 2），支出 0。
- 判断：唯一死亡是 01:23–01:25 的赶路被攻击问题，属赶路逻辑，已报 core mid，不是参数。战斗 13 场，低于 15 场的调参门槛；施法失败集中在 invalid target（P150 公共问题），不是 RANGED_MIN/MAX 或 REST_MANA 的问题。RANGED_MIN/MAX、REST_MANA 保持默认，不改代码。
- 日志核对（01:53–02:03）：01:53:56 离队长 162 码、01:55:25 离队长 124 码，最大 200 码，g2（>400 码）不触发；无复活后追队长被围死，g3 不触发；无 Fireball 缺失提示，g5 不触发；Frostbolt invalid target 在 60 分钟内 3 次，远低于 g6 的补报条件（出现「成功」或 60 分钟 >10 次），不补报。01:33:24 的「药剂：包里 []」已在 00:51 报过 core，不重复。01:45:37 等「这场没记：一直没在视野里看到目标」是统计问题，已有 kpi 漏计记录，不重复上报。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题，战斗场数未到 15。
- 上报：本次未新增 report 条目。
- 指导执行：directives 的「合队后留在坦克身后施法」在 01:45 协助 Linyeshone 攻击 Young Fleshripper 中执行，日志未见开怪过远；「灵魂医者复活后离队长 >300 码在墓地等」本窗口无复活样本；advice.json 为空，无指挥指令。
- 应用的 guidelines：g1（协助攻击按队友目标执行，日志未见 40 码外开怪或拉怪，符合）；g2（最大离队长 200 码，不触发）；g3（不触发）；g5（Fireball 已于 20:16 学会，不触发）；g6（Frostbolt invalid target 60 分钟 3 次，不补报）。无与任务说明冲突的 guideline。

## 第九十一次运行 (2026-11-21 02:13，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 02:10。60m 13 场、真实死亡 1 次（01:25:41，Young Fleshripper，(-10090,899)，已在 01:30 上报 core mid）、承伤 72、xp/h 284、dps_est 4.9、cast_fails 4（0.31/场：Frostbolt invalid target 3、Frostbolt bad_target 1）。15m 2 场、0 死、cast_fails 0、xp/h 184。ledger 60m 收入 780 铜（卖物品 774、拾取 2、其他 4），支出 0。api_rate 107/min，主要是 look 61、status 31，无空转。deaths.jsonl 无新增记录。
- 判断：0 新死亡，施法失败 0.31/场（低于 g2 的 0.5 阈值），失败集中在 invalid target（P150 公共问题），不是 RANGED_MIN/MAX 或 REST_MANA 的问题。战斗 13 场，低于 15 场的调参门槛。参数仍默认，不改代码。
- 日志核对（02:03–02:13 增量）：02:10:33 Frostbolt invalid target 一次，60 分钟内 3 次，远低于 g6 补报条件（需出现「成功」或 60 分钟 >10 次），不补报。02:10:05「药剂：包里 []」为已报 core 的旧问题，不重复。02:10:42「战斗标记残留（无攻击者）」与 02:11:41「看不到队长的集火目标，先回队长身边」均为已有上报（21:05 low、公共战斗逻辑），本次不重复。窗口内最大离队长 200 码（01:24:22），g2（>400 码）不触发；死亡在复活前的赶路中，不是复活后追队长，g3 不触发；无 Fireball 缺失提示，g5 不触发。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题，战斗场数未到 15。
- 上报：本次未新增 report 条目。
- 指导执行：directives 的「合队后留在坦克身后施法」在 01:45 与 02:10 的协助 Linyeshone、Linyeshfour 攻击 Young Fleshripper 中执行，日志未见开怪过远。directives 中「复活后离队长 >300 码在墓地等（guidelines g7）」本窗口无复活样本；guidelines.md 中并没有 g7 条目，这里以 directives 的文字为准，未据此判断。
- 应用的 guidelines：g1（协助攻击按队友目标执行，日志未见 40 码外开怪或拉怪，符合）；g2（窗口内最大离队长 200 码，不触发）；g3（死亡发生在复活前赶路中，不触发）；g5（Fireball 已于 20:16 学会，不触发）；g6（Frostbolt invalid target 60 分钟 3 次，不补报）。与任务说明无冲突的 guideline。

## 第九十二次运行 (2026-11-21 02:23，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 02:20。60m 15 场、真实死亡 1 次（01:25:41，Young Fleshripper，已在 01:30 上报 core mid）、承伤 80、xp/h 362、dps_est 5.0、cast_fails 5（0.33/场：Frostbolt invalid target 4、Frostbolt bad_target 1）。15m 6 场、0 死、承伤 8、xp/h 536、cast_fails 2（Frostbolt invalid target 2）。api_rate 121/min，主要是 look 55、status 30，无空转。ledger 60m 收入 780 铜（卖物品 774），支出 0。
- 判断：0 新死亡，施法失败 0.33/场（低于 0.5 阈值），失败集中在 invalid target（P150 公共问题）。战斗 15 场已到门槛，但指标无参数相关问题，死亡已归因于赶路逻辑，RANGED_MIN/MAX、REST_MANA 保持默认，不改代码。
- 日志核对（02:10–02:23 增量）：02:10:33、02:15:33 的 Frostbolt invalid target 各一次，60 分钟内未出现「成功」且未超过 10 次，不补报。02:15:39「赶路时被攻击，停下来战斗」为已并入 P154 的赶路逻辑，本次无死亡，不重复上报。02:11:41「看不到队长的集火目标」已在 21:05 报过，不重复。最大离队长 200 码（01:24:22），g2 不触发；死亡在复活前赶路中，g3 不触发；无 Fireball 缺失提示，g5 不触发。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。
- 上报：本次未新增 report 条目。
- 指导执行：directives 的「合队后留在坦克身后施法」在 02:10–02:23 的协助 Linyeshone、Linyeshfour 攻击 Young Fleshripper 与 Coyote 中执行，日志未见开怪过远。directives 的「灵魂医者复活后离队长 >300 码在墓地等（g7）」本窗口无复活样本。
- 应用的 guidelines：g1（协助攻击按队友目标执行，未见 40 码外开怪或拉怪，符合）；g2、g3、g5（本窗口均不触发）。g6、g7、g8 在 directives 和前几次 journal 中被引用，但 guidelines.json/guidelines.md 中并不存在，未据此判断，只按 journal 已记的核对口径执行。与任务说明无冲突的 guideline。

## 第九十三次运行 (2026-11-21 02:33，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 02:30。60m 19 场、0 死、承伤 144、xp/h 654、dps_est 5.0、cast_fails 5（0.26/场：Frostbolt invalid target 4、Frostbolt bad_target 1）。15m 1 场、0 死、cast_fails 1（invalid target）、xp/h 1528。ledger 60m 收入 790 铜（卖物品 774），支出 0。api_rate 105/min，主要是 status 42、look 19，无空转。
- 判断：0 死、承伤低，施法失败 0.26/场（低于 g2 的 0.5 阈值）。失败集中在 Frostbolt invalid target，属 P150 公共问题，60 分钟内 4 次，未达补报条件。02:30:58、02:32:01 的 Frostbolt interrupted 为 unknown 快照，偶发，不是参数问题。战斗 19 场（≥15），但指标没有参数相关的问题，RANGED_MIN/MAX、REST_MANA 保持默认。
- 日志核对（01:30–02:33）：最大离队长 200 码（01:24:22，已追回），g2（>400 码）不触发。01:25:41 的死亡在复活前的赶路中，不是复活后追队长，g3 不触发。无 Fireball 缺失提示，g5 不触发。「赶路时被攻击，停下来战斗」（P154）、「看不到队长的集火目标」、「药剂：包里 []」、「战斗标记残留」均为已报的公共问题，本次不重复上报。01:29:32 的 evt: you died 无 deaths.jsonl 记录，已在 01:30 报过 core low。
- 指导执行：directives 的「合队后留在坦克身后施法」在 01:45–02:33 协助 Linyeshone、Linyeshfour、Linyeshthree 攻击 Young Fleshripper、Coyote、Murloc Raider 时执行，日志未见开怪过远。「复活后离队长 >300 码在墓地等」本窗口无复活样本。advice.json 仅有对 Linyeshone 的指令，与本角色无关。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 上报：本次未新增 report 条目。
- 应用的 guidelines：g1（协助攻击按队友目标执行，日志未见 40 码外开怪或拉怪，符合）；g2、g3、g5 本窗口均不触发。g6、g7、g8 在 directives 和旧 journal 中被引用，但不在 guidelines.md 中，未据此判断。与任务说明无冲突的 guideline。

## 第九十四次运行 (2026-11-21 02:43，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 02:40。60m 24 场、0 死、承伤 243、xp/h 853、dps_est 5.9、cast_fails 6（0.25/场：Frostbolt invalid target 4、Frostbolt interrupted 2）。15m 12 场、0 死、承伤 174、xp/h 1604、cast_fails 3（0.25/场）。ledger 60m 收入 823 铜（卖物品 774），支出 0。api_rate 124/min，主要是 look 36、status 31、inventory 19，同时有 say 8、cast 6、follow 5，有实际动作，不算空转。
- 判断：0 死，承伤稳定，施法失败 0.25/场（低于 g2 的 0.5 阈值）。战斗 24 场（≥15），但指标没有参数相关问题，RANGED_MIN/MAX、REST_MANA 保持默认，不改代码。
- 日志核对（01:43–02:43）：Frostbolt invalid target 在 60 分钟内 4 次（02:10:33、02:15:33、02:39:54、02:41:53），属 P150 公共问题，directive 写明「已报、不再重复上报」，不补报。02:30:58、02:32:01 的 Frostbolt interrupted 为 unknown 快照，偶发，且同一行在日志里各重复出现一次，属日志问题，不是参数。日志中可见的离队长距离最大 162 码（01:53:56），g2（>400 码）不触发。无死亡，g3 不触发（死亡记录最近一次为 01:25:41，早于窗口）。无 Fireball 缺失提示，g5 不触发。
- 上报：本次未新增 report 条目。以下已有上报，本次不重复：「药剂：包里 []」（02:10、02:41，00:51 已报 core）；「看不到队长的集火目标」（21:05 已报 low）；「赶路时被攻击/看到队友战斗就停下来」（P154，02:22–02:33 多次出现，属赶路逻辑）；「这场没记：一直没在视野里看到目标」（统计问题）。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 指导执行：directives 的「合队后留在坦克身后施法」在 02:22–02:33 协助 Linyeshone、Linyeshthree、Linyeshtwo 攻击 Murloc Raider、Murloc Coastrunner 时执行，日志未见开怪过远。站位距离日志无直接记录，未据此判断。「灵魂医者复活后离队长 >300 码在墓地等」本窗口无复活样本。
- 应用的 guidelines：g1（协助攻击按队友目标执行，日志未见 40 码外开怪或拉怪，符合）；g2、g3、g5（本窗口均不触发）。directives 中引用的 g7、g8 在 guidelines.json 和 guidelines.md 中都不存在（只有 g1、g2、g3、g5），未据此判断，只按 directives 原文理解。与任务说明无冲突的 guideline。

## 第九十五次运行 (2026-11-21 02:53，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 02:50。60m 25 场、0 死、承伤 263、xp/h 844、dps_est 6.4、cast_fails 6（0.24/场：Frostbolt invalid target 4、Frostbolt interrupted 2）。15m 7 场、0 死、cast_fails 2（invalid target）、xp/h 668。ledger 60m 收入 824 铜（卖物品 774），支出 0。api_rate 107/min，主要是 look 53、status 28，同时有 follow、cast 等实际动作，不算空转。
- 判断：0 死，承伤稳定，施法失败 0.24/场（低于 g2 的 0.5 阈值）。战斗 25 场（≥15），指标没有参数相关问题，RANGED_MIN/MAX、REST_MANA 保持默认，不改代码。
- 日志核对（01:53–02:52）：最大离队长 162 码（01:53:56，已追回），g2（>400 码）不触发。最近一次死亡为 01:25:41，早于本窗口，复活后追队长（g3）不触发。无 Fireball 缺失提示，g5 不触发。g1 符合：协助攻击按队友目标执行，日志未见 40 码外开怪或拉怪。
- 上报：本次未新增 report 条目。Frostbolt invalid target（P150）60 分钟 4 次，directive 写明已并入 P150 不再单独上报；「这场没记」统计问题、「赶路时被攻击/看到队友战斗就停下来」（P154）、「药剂：包里 []」、「看不到队长的集火目标」均为已报的公共问题，本次不重复。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 指导执行：directives 的「invalid target 重选仍失败已并入 P150，不再重复上报」「不改 RANGED_MIN/MAX」「合队后留在坦克身后施法」本窗口均按此执行，日志见协助 Linyeshone/Linyeshfour 攻击 Murloc Raider、Coyote 时未见开怪过远。「灵魂医者复活后离队长 >300 码在墓地等（g7）」本窗口无复活样本。
- 应用的 guidelines：g1（符合）；g2、g3、g5 本窗口均不触发。directives 和旧 journal 中引用的 g6、g7、g8 不在 guidelines.md 中，未据此判断，只按 directives 原文理解。与任务说明无冲突的 guideline。

## 第九十六次运行 (2026-11-21 03:03，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 03:00。60m 28 场、0 死、承伤 263、xp/h 872、dps_est 6.2、cast_fails 6（0.21/场：Frostbolt invalid target 4、Frostbolt interrupted 2）。15m 4 场、0 死、cast_fails 0、xp/h 172。ledger 60m 收入 52 铜（拾取/其他），支出 0。api_rate 99/min，主要是 look 49、status 20，同时有实际动作，不算空转。
- 判断：0 死，承伤稳定，施法失败 0.21/场（低于 g2 的 0.5 阈值）。失败集中在 Frostbolt invalid target（P150 公共问题，60 分钟 4 次，未达补报条件）。Frostbolt interrupted 2 次，其中 02:30:58、02:32:01 为 unknown 快照，偶发。战斗 28 场（≥15），但指标没有参数相关问题，RANGED_MIN/MAX、REST_MANA 保持默认，不改代码。
- 日志核对（02:53–03:03）：最大离队长 162 码（01:53:56，已追回），g2（>400 码）不触发；最近一次死亡为 01:25:41，早于本窗口，g3 不触发；无 Fireball 缺失提示，g5 不触发。协助攻击按队友目标执行，日志未见开怪过远，g1 符合。03:00:35「看不到队长的集火目标」、02:57:29「Murloc Raider 走了 9 秒距离只从 57.9 到 74.1 码，判定够不到」为已有的公共战斗逻辑，本次不新增上报。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 上报：本次未新增 report 条目。
- 指导执行：directives 的「合队后留在坦克身后施法」「invalid target 已并入 P150，不再重复上报」「不改 RANGED_MIN/MAX」本窗口均按此执行。「灵魂医者复活后离队长 >300 码在墓地等（g7）」本窗口无复活样本。
- 应用的 guidelines：g1（符合）；g2、g3、g5 本窗口均不触发。与任务说明无冲突的 guideline。

## 第九十七次运行 (2026-11-21 03:13，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 03:10。60m 32 场、1 死、承伤 428、xp/h 976、dps_est 5.8、cast_fails 8（0.24/场：Frostbolt invalid target 5、Frostbolt interrupted 3）。15m 6 场、1 死、cast_fails 2（0.29/场）、xp/h 704。ledger 60m 收入 62 铜（拾取/其他），支出 0。api_rate 68/min，主要是 status 38、accept_resurrect 12，同时有 cast/move_to 等实际动作，不算空转。
- 死亡（03:09:14，Westfall，坐标 (-9679,1117)，lv12）：03:08:56 冰霜新星冻住两只 Murloc Coastrunner 后撤 15 码；03:09:05 其中一只脱离变羊走过来，再变羊；03:09:07 Frostbolt 返回 invalid target，目标已不在视野，放弃重选；03:09:13「赶路时被攻击，停下来战斗」；03:09:14 死亡，被 Murloc Coastrunner 围攻。hp 从 100 降到 0 用了约 40 个采样点。与 P154（赶路时被攻击就停下来战斗）同一机制，已有上报，本次不重复上报。
- 判断：60 分钟仅 1 死，且死因是近身被多只怪围攻，属于赶路/近身撤离逻辑，不是 RANGED_MIN/MAX、REST_MANA 的问题。战斗 32 场（≥15），指标没有参数相关问题。invalid target 与 Frostbolt interrupted 仍是 P150 与 unknown 快照问题，directives 写明已并入 P150，不补报。
- 日志核对（02:53–03:13）：最大离队长仍是 162 码（01:53:56，已追回），g2（>400 码）不触发；上次死亡 03:09:14 之后的复活是在尸体处完成（03:13:06），没有灵魂医者路线，g3 不触发；无 Fireball 缺失提示，g5 不触发。协助攻击按队友目标执行，未见 40 码外开怪或拉怪，g1 符合。
- 上报：本次未新增 report 条目。以下已有上报，本次不重复：赶路时被攻击/看到队友战斗就停下来（P154）、Frostbolt invalid target（P150）、「药剂：包里 []」、「看不到队长的集火目标」、「这场没记」统计问题。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：1 死样本不足以据参数调整，死因属于 P154 公共逻辑。
- 指导执行：directives 的「invalid target 并入 P150 不再重复上报」「不改 RANGED_MIN/MAX」「合队后留在坦克身后施法」本窗口按此执行。
- 应用的 guidelines：g1（符合）；g2、g3、g5 本窗口均不触发。directives 引用的 g7、g8 不在 guidelines.md（当前只有 g1、g2、g3、g5），未据此判断，只按 directives 原文理解。与任务说明无冲突的 guideline。

## 第九十八次运行 (2026-11-21 05:05，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 05:05。60m 47 场、1 死、承伤 282、xp/h 1100、dps_est 6.6、cast_fails 11（0.23/场：Frostbolt invalid target 5、Frostbolt interrupted 3、Fire Blast invalid target 2、Polymorph interrupted 1）。15m 12 场、1 死、cast_fails 3（0.23/场）、xp/h 1148。ledger 60m 收入 134 铜（拾取/其他），支出 0。api_rate 51/min，主要是 status 37、move_to 11，有实际动作，不算空转。
- 死亡（04:59:27，Westfall，坐标 (-9726.9,1017.1)，lv12）：04:55 起多次「赶路时看到身边的队友在战斗，停下来协助」（04:56:08–04:56:51 共 6 次），04:56:47、04:57:41「赶路时被攻击，停下来战斗」。死亡时 deaths.jsonl 记录的队友距离为 31–37 码，本角色单独被 Riverpaw Gnoll 击杀。
- 判断：死因是落单后被单个怪持续消耗，机制与已上报的 P154（赶路时被攻击/看到队友战斗就停下来）相同，不是 RANGED_MIN/MAX、REST_MANA 的问题。战斗 47 场（≥15），参数无相关问题，不调参。
- 日志核对：离队长最远未超过 400 码，g2 不触发；死后在尸体处复活（05:04:51 附近），没有灵魂医者路线，g3 不触发；无「缺技能」提示，g5 不触发；开怪由队长/坦克拉起，未见 40 码外开怪或拉怪，g1 符合。
- 指导执行：directives 的「invalid target 并入 P150，不再重复上报」「不改 RANGED_MIN/MAX」「合队后留在坦克身后施法」本窗口按此执行。
- 上报：本次未新增 report 条目。以下已有上报，本次不重复：赶路时被攻击/看到队友战斗就停下来（P154）、Frostbolt invalid target（P150）、「药剂：包里 []」、「看不到队长的集火目标」、「这场没记」统计问题。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。
- 应用的 guidelines：g1（符合）；g2、g3、g5 本窗口均不触发。与任务说明无冲突。

## 第九十九次运行 (2026-11-21 05:14，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 05:10。60m 53 场、1 死（04:59:27，Westfall，被 Riverpaw Gnoll 单独击杀）、承伤 318、xp/h 1281、dps_est 6.2、cast_fails 13（0.24/场：Frostbolt invalid target 5、Frostbolt interrupted 4、Fire Blast invalid target 3、Polymorph interrupted 1）。15m 11 场、1 死、cast_fails 4（0.36/场）、xp 303。ledger 60m 收入 136 铜，支出 0。api_rate 101/min，以 status 54、look 16 为主，同时有 cast、move_to、loot 等实际动作，不算空转。
- 死亡复核（04:59:27）：04:55 起 6 次「赶路时看到身边的队友在战斗，停下来协助」，04:56:47、04:57:41 两次「赶路时被攻击，停下来战斗」。死亡时距战士 Linyeshtwo 32 码、其余队友 31–37 码，本角色被单个 Riverpaw Gnoll 持续消耗至死。与第九十八次运行记录的是同一次死亡。
- 判断：死因是赶路/落单时停下来战斗（P154 同一机制），不是 RANGED_MIN/MAX 或 REST_MANA 的问题。60 分钟施法失败 0.24/场，低于 g2 的 0.5 阈值，不触发。失败多为 P150 的 invalid target 和 unknown 快照打断，directives 已说明并入 P150，不补报。战斗 53 场（≥15），但指标没有参数相关问题。
- 日志核对（04:55–05:13）：离队长最远未超过 400 码，g2 不触发；复活在尸体处完成（05:04:49，沿轨迹回到尸体），没有灵魂医者路线，g3 不触发；无「缺技能」提示，g5 不触发；开怪由队友拉起，死亡时距战士 32 码（<40 码），g1 未违反。05:07:57 Fire Blast invalid target（距离 21.2，目标 hp 7%）属 P150 已知问题，不重复上报。05:08:43「这场没记」为统计已知问题。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：1 死由赶路时被单怪消耗所致，属公共赶路逻辑（P154），没有参数相关证据。
- 上报：本次未新增 report 条目。以下问题已有上报，本次不重复：赶路时被攻击或看到队友战斗就停下来（P154）、Frostbolt invalid target（P150）、「看不到队长的集火目标」、「这场没记」统计问题。
- 指导执行：directives 的「invalid target 并入 P150，不再重复上报」「不改 RANGED_MIN/MAX」「合队后留在坦克身后施法」本窗口按此执行。directives 引用的 g6、g7、g8 不在 guidelines.md 中，只按 directives 原文理解。
- 应用的 guidelines：g1（符合）；g2、g3、g5 本窗口均不触发。与任务说明无冲突。

## 第一百次运行 (2026-11-21 05:23，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 05:20。60m 60 场、1 死（04:59:27，Westfall，被 Riverpaw Gnoll 单独消耗致死）、承伤 367、xp/h 1453、dps_est 6.5、cast_fails 17（0.28/场：Frostbolt invalid target 9、Frostbolt interrupted 4、Fire Blast invalid target 3、Polymorph interrupted 1）。15m 16 场、0 死、cast_fails 6（0.38/场）、xp 381。ledger 60m 收入 150 铜（拾取 126、其他 24），支出 0。api_rate 34/min，以 status 18、look 9 为主，同时有 say、move_to、cast 等实际动作，不算空转。
- 判断：60 分钟 1 死。死因是 04:55–04:57 赶路中「看到队友战斗就停下协助」「赶路时被攻击就停下战斗」，导致落单被单个 Riverpaw Gnoll 持续消耗（死亡时距战士 32 码），与 P154 同一机制，不是参数问题。施法失败 0.28/场，低于 g2 的 0.5 阈值，不触发。Frostbolt invalid target 9 次（日志写明「目标已不在视野里」），按 directive 只记数量，不补报。战斗 60 场（≥15），但指标没有参数相关问题，RANGED_MIN/MAX、REST_MANA 不动。
- g6 触发：04:44:47 Fire Blast 距离 23.4 码、05:07:57 距离 21.2 码，目标均 alive=True，属射程外被报成 invalid target。按 g6 不当作 P150 上报，不改 RANGED_MAX，判定为射程问题（应先走近到 ≤18 码再放）。
- 日志核对：日志未记录离队长距离，但没有「离队长 >400 码」或追不上的记录，g2 不触发。04:59 死亡后在尸体处复活（05:04:49），没有灵魂医者路线，g3 不触发。无「缺技能」提示，g5 不触发。开怪由队友拉起，死亡时距战士 32 码，未见 g1 违反。
- 上报：本次未新增 report 条目。以下已有上报，本次不重复：赶路时被攻击或看到队友战斗就停下（P154）、「药剂：包里 []」（00:51 已报 core）、「看不到队长的集火目标」（21:05 已报 low）、「这场没记」统计问题、分解/附魔因 MCP 不能对物品施法（00:51 已报 core）。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 指导执行：directive 的「RANGED_MIN/MAX 不动」「Fire Blast 距离 >20 码先走近、不报 P150（g6）」「invalid target 只在 journal 记数量」本次按此执行。Goretusk Liver Pie 任务和第二个 Riverpaw 营地换点属队长与队伍层面，本角色不改代码。
- 应用的 guidelines：g1（符合）、g6（已应用）；g2、g3、g5 本窗口不触发。directives 中引用的 g4、g23、g24 不在本角色 guidelines.md 中，未据此判断。与任务说明无冲突。

## 第一百零一次运行 (2026-11-21 05:33，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 05:30。60m 51 场、1 死（04:59:27，Westfall，被 Riverpaw Gnoll 单独消耗致死）、承伤 306、xp/h 1244、dps_est 6.2、cast_fails 18（0.35/场：Frostbolt invalid target 8、Frostbolt interrupted 4、Fire Blast invalid target 4、Polymorph interrupted 1、Fire Blast bad_target 1）。15m 7 场、0 死、cast_fails 4（0.57/场：Frostbolt invalid target 2、Fire Blast invalid target 1、Fire Blast bad_target 1）、xp/h 436。ledger 60m 收入 124 铜（拾取 99、其他 25），支出 0。api_rate 117/min，以 look 48、inventory 28、status 24 为主，同时有 cast、move_to、loot 等实际动作，不算空转。
- 判断：60 分钟 1 死，死因与 04:55–04:57 赶路中「看到队友战斗就停下协助」「赶路时被攻击就停下战斗」相同，即 P154 已上报的公共逻辑，不是参数问题。近 15 分钟 0 死。施法失败 0.35/场，低于 g2 的 0.5 阈值，不触发。Frostbolt invalid target 为目标已不在视野（日志原文），按 directive 只记数量，不补报。战斗 51 场（≥15），但指标没有参数相关问题，RANGED_MIN/MAX、REST_MANA 保持默认，不改代码。
- 日志核对（05:09–05:33）：未见离队长 >400 码的记录，g2 不触发；无复活样本，g3 不触发；无「缺技能」提示，g5 不触发；协助攻击按队友目标执行，未见 40 码外开怪或拉怪，g1 符合。05:28:31 Fire Blast bad_target 与 05:33:18 Frostbolt bad_target 日志没有记录距离，无法判断是否射程外，不套用 g6，不改 RANGED_MAX。
- 上报：本次未新增 report 条目。以下已有上报，本次不重复：赶路时被攻击或看到队友战斗就停下（P154）、Frostbolt invalid target（P150）、「药剂：包里 []」（00:51 已报 core）、「看不到队长的集火目标」（21:05 已报 low）、「这场没记」统计问题、分解/附魔因 MCP 不能对物品施法（00:51 已报 core）、站在火堆上（05:15 日志，属移动/环境，本轮未单独上报）。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 指导执行：directive 的「RANGED_MIN/MAX 不动」「invalid target 只在 journal 记数量」「Fire Blast 距离 >20 码先走近（g6）」本次按此执行；Goretusk Liver Pie 交付和第二个 Riverpaw 营地换点属队长与队伍层面，本角色不改代码。
- 应用的 guidelines：g1（符合）；g2、g3、g5 本窗口均不触发；g6 因距离数据缺失不适用。directives 中引用的 g4、g23、g24 不在本角色 guidelines.md 中，未据此判断，只按 directives 原文理解。与任务说明无冲突。

## 第一百零二次运行 (2026-11-21 05:43，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 05:40。60m 41 场、1 死（04:59:27，Westfall，被 Riverpaw Gnoll 单独消耗致死，已上报）、承伤 296、xp/h 957、dps_est 5.8、cast_fails 16（0.38/场：Frostbolt invalid target 6、Fire Blast invalid target 4、Frostbolt interrupted 3、Polymorph interrupted 1、Fire Blast bad_target 1、Frostbolt bad_target 1）。15m 4 场、0 死、承伤 14、cast_fails 3（0.75/场，样本少）、xp/h 284。ledger 60m 收入 310 铜（拾取 74、卖物品 211、其他 25），支出 0。api_rate 7/min，有实际动作，不算空转。
- 判断：近 15 分钟 0 死，60 分钟的 1 死与 P154（赶路时被攻击或看到队友战斗就停下）同一机制，参数不是原因。施法失败中 invalid target 多为「目标已不在视野里」（日志原文），按 directive 只记数量，不补报 P150。战斗 41 场（≥15），但指标没有参数相关问题，RANGED_MIN/MAX、REST_MANA 保持默认，不改代码。
- g6 检查：05:07:57 Fire Blast 距离 21.2 码（alive=True，hp 7%）仍是已知射程外案例，已在第一百次运行记录，不重复上报，不改 RANGED_MAX。05:26:54 的 Fire Blast invalid target 日志写明目标已不在视野，不套用 g6。05:28:31 Fire Blast bad_target、05:33:18 Frostbolt bad_target 日志未记录距离，无法判断是否射程外，本次不套用 g6。
- 日志核对：未见离队长 >400 码的记录（g2 不触发）；死亡后在尸体处复活，没有灵魂医者路线（g3 不触发）；无「缺技能」提示（g5 不触发）；开怪由队友拉起，未见 40 码外开怪（g1 符合）。05:15:44 站在火堆上属移动/环境问题，已在第一百零一次记录，本次不再上报。
- 上报：本次未新增 report 条目。以下已有上报，本次不重复：赶路时被攻击或看到队友战斗就停下（P154）、Frostbolt invalid target（P150）、「看不到队长的集火目标」、「这场没记」统计问题。
- 改动：无。bot/roles/Linyeshfive.py 未改（当前参数 REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 指导执行：directives 的「RANGED_MIN/MAX 不动」「Fire Blast 距离 >20 码先走近、不报 P150（g6）」「invalid target 只在 journal 记数量」本次按此执行。Linyeshthree 的 directive 写「近 60 分钟 69 场 1814 经验/时」，与本角色数据无关，本角色不据此调参。
- 应用的 guidelines：g1（符合）、g6（已应用，距离数据仅 05:07:57 一条可用）；g2、g3、g5 本窗口均不触发。与任务说明无冲突。

## 第一百零三次运行 (2026-11-21 05:53，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 05:50。60m 33 场、1 死（04:59:27，Westfall，被 Riverpaw Gnoll 单独消耗致死，已上报）、承伤 211、xp 702（kpi 60m xp/h 702）、dps_est 5.5、cast_fails 12（0.35/场：Frostbolt invalid target 5、Fire Blast invalid target 3、Frostbolt interrupted 2、Fire Blast bad_target 1、Frostbolt bad_target 1）。15m 1 场、0 死、xp 14。ledger 60m 收入 274 铜（卖物品 211、拾取 46、其他 17），支出 0。api_rate 112/min，以 look 50、status 30、inventory 14 为主，同时有 say、loot 等实际动作，不算空转。
- 判断：60 分钟 1 死，死因是 04:55–04:57 赶路中「看到队友战斗就停下协助」「赶路时被攻击就停下战斗」，与 P154 同一机制，参数不是原因。15 分钟内 0 死。施法失败 0.35/场，低于 g2 的 0.5 阈值。invalid target 多为日志写明的「目标已不在视野里」，按 directive 只记数量，不补报 P150。战斗 33 场（≥15），但指标没有参数相关问题，RANGED_MIN/MAX、REST_MANA 保持默认，不改代码。
- 日志核对（04:55–05:52）：05:07:57 Fire Blast 距离 21.2 码、alive=True，是已处理的 g6 案例（第一百次运行已记录），不重复上报，不改 RANGED_MAX。之后 05:26:54、05:28:31、05:33:18 的 invalid target / bad_target 日志没有距离，或写明目标已不在视野，不套用 g6。未见离队长 >400 码的记录（g2 不触发）；04:59 死亡后在尸体处复活，没有灵魂医者路线（g3 不触发）；无「缺技能」提示（g5 不触发）；协助攻击按队友目标执行，未见 40 码外开怪或拉怪（g1 符合）。
- 新现象（非本角色参数）：05:51–05:52 分解 Beaded Wraps / Infantry Shield 等反复「读条被打断」或 cooldown，属公共生活技能逻辑，不算消费问题（ledger 支出 0）。已有的分解/附魔 MCP 限制（00:51 已报 core）仍在，本次不另报。
- 上报：本次未新增 report 条目。已有上报覆盖：赶路时被攻击或看到队友战斗就停下（P154）、Frostbolt invalid target（P150）、「看不到队长的集火目标」、「这场没记」统计问题、分解/附魔 MCP 限制。
- 改动：无。bot/roles/Linyeshfive.py 未改（当前参数 REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题；directives 明确 RANGED_MIN/MAX 不动。
- 指导执行：directives 的「RANGED_MIN/MAX 不动」「Fire Blast 距离 >20 码先走近、不报 P150（g6）」「invalid target 只在 journal 记数量」本次按此执行。directives 引用的 g4、g7、g8、g23、g24 不在本角色 guidelines.md 中，未据此判断，只按 directives 原文理解。
- 应用的 guidelines：g1（符合）、g6（已应用，距离数据仅 05:07:57 一条可用）；g2、g3、g5 本窗口均不触发。与任务说明无冲突。

## 第一百零四次运行 (2026-11-21 06:03，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 06:00。60m 24 场、0 死、承伤 107、xp 908（xp/h 908）、dps_est 6.1、cast_fails 11（0.46/场：Frostbolt invalid target 4、Fire Blast invalid target 3、Frostbolt interrupted 1、Fire Blast bad_target 1、Frostbolt bad_target 1、Disenchant cooldown 1）。15m 3 场、0 死、xp/h 1768、cast_fails 2（样本少）。ledger 60m 收入 237 铜（卖物品 211、拾取 19、其他 7），支出 0。api_rate 58/min，以 look 23、status 21 为主，同时有 inventory、quest_log、follow 等动作，不算空转。
- 判断：60 分钟无死亡，上次 04:59 的死亡（赶路落单，P154）已报，本窗口没有重复。施法失败 0.46/场，低于 g2 的 0.5 阈值，主体是 invalid target，日志写明「目标已不在视野里」，不是射程问题。24 场（≥15），但指标没有参数相关问题，RANGED_MIN/MAX、REST_MANA 保持默认，不改代码。
- 日志核对（05:07–06:03 的 [a5] 记录）：未见离队长 >400 码（g2 不触发）；无灵魂医者路线追队（g3 不触发）；无「缺技能」提示（g5 不触发）；协助攻击按队友目标执行，未见 40 码外开怪（g1 符合）。05:26:54、05:54:24 的 Fire Blast invalid target 日志没有距离且写明目标已不在视野，不套用 g6；05:28:31、05:33:18 的 bad_target 也没有距离。05:07:57 Fire Blast 21.2 码仍是第一百次已记录的 g6 案例，不重复。
- 新现象（非本角色参数）：05:55–05:56 分解 Beaded Wraps 等报「服务器没完成分解，6 小时后再试」，属 MCP 不能对物品施法的同一公共限制（00:51 已报 core），本次不另报。开战前「包里 []」两次（05:16、05:50），00:51 已报「开战前背包无药剂」，不重复。
- 上报：本次未新增 report 条目。已有上报覆盖：赶路时被攻击或看到队友战斗就停下（P154）、Frostbolt/Fire Blast invalid target（P150）、分解/附魔 MCP 限制、「这场没记」统计问题。
- 改动：无。bot/roles/Linyeshfive.py 未改（当前参数 REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 指导执行：directives 的「RANGED_MIN/MAX 不动」「Fire Blast 距离 >20 码先走近、不报 P150（g6）」「invalid target 只在 journal 记数量」本次按此执行。
- 应用的 guidelines：g1（符合）、g6（检查过，本窗口无可用距离数据，不适用）；g2、g3、g5 本窗口均不触发。g2–g6 是「眼下规则」，guidelines.md 标注 2 小时后过期，本次仍按其内容检查，结果不影响结论。与任务说明无冲突。

## 第一百零五次运行 (2026-11-21 06:13，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 06:10。60m 20 场（kpi 的 fights），1 次真实死亡（06:10:26，Elwynn Forest，被 Riverpaw Runt 击杀，已由 Linyeshfour 复活，deaths.jsonl 有记录）、承伤 81、xp/h 762、dps_est 6.9、cast_fails 10（0.5/场：Frostbolt invalid target 4、Fire Blast invalid target 2、Fire Blast bad_target 1、Frostbolt bad_target 1、Disenchant cooldown 1、Frostbolt interrupted 1）。15m 3 场、1 死（同一次）、xp 35。ledger 60m 收入 229 铜（卖物品 211）、支出 0。api_rate 42/min，以 inventory、trade_status、status 为主，同时有 trade_offer_item、interact 等实际动作，不算空转。
- 死亡复核：06:08:21 [a1] 远程拉怪 Riverpaw Outrunner（队长集火距离 51.8 码），06:08:29 战士 Linyeshtwo 才开始与目标交战，目标先打盗贼 Linyeshthree。06:09:07–06:09:53 分装备，法师与战士之间反复 trade（4 件 Beaded/Infantry 类物品，后 4 次均失败、多半已绑定），全队停 56 秒。06:08:44–06:10:26 法师没有任何战斗动作，06:10:26 被 Riverpaw Runt 从 54% 打到 0。死因是交易期间没有响应受击，以及拉怪先于战士仇恨，不是 RANGED_MIN/MAX 或 REST_MANA 的问题。
- 06:11:10 的 evt: you died 为误报：deaths.jsonl 无记录，没有「释放灵魂」日志，之后 buff、战斗仍在进行。按 journal 既有规则不计入死亡。
- 判断：参数不改（战斗 20 场，指标没有参数相关问题）。拉怪违反 g1，但拉怪判断在 bot/tactics.py 的 pull()，不在角色文件里，所以不改 roles/Linyeshfive.py，只上报 core。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile。
- 上报：report.json 新增 2 条（scope core、mid）：(1) 战士仇恨前远程拉怪，g1；(2) 分装备交易期间法师无反应被打死。
- 指导执行：directives 的「RANGED_MIN/MAX 不动」「invalid target 只记数量，不套 P150」「Fire Blast 距离 >20 码先走近（g6）」按此执行；g6 本窗口 Fire Blast 距离数据缺失，不适用。
- 应用的 guidelines：g1（检查，违反：拉怪先于战士仇恨，已上报 core）；g2、g3、g5 不触发（离队长最大 90 码，死后未追灵魂，无缺技能提示）；g6 不适用（Frostbolt invalid target 日志写明「目标已不在视野里」）。directives 中引用的 g4 不在本角色 guidelines.md 中，未据此判断。与任务说明无冲突。

## 第一百零六次运行 (2026-11-21 06:23，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 06:20。近 60 分钟 20 场、1 次真实死亡（06:10:26，Elwynn Forest，被 Riverpaw Runt 击杀，deaths.jsonl 有记录）、承伤 155、xp/h 759、dps_est 6.1、cast_fails 8（0.4/场：invalid target 4、bad_target 2、Disenchant cooldown 1、Frostbolt interrupted 1）。近 15 分钟 11 场、0 死、cast_fails 2（0.18/场）、xp/h 812。ledger 60 分钟收入 249 铜（卖物品 211），支出 0。api_rate 86/min，以 status 49 为主，同时有 say、move_to、cast 等实际动作，不算空转。
- 判断：近 15 分钟无死亡，60 分钟的 1 死是 06:10:26 的分装备交易期间被打死，已在 report 上报（core）。06:12:59 Linyeshone 倒下、06:15:25 Linyeshtwo 与 Linyeshthree 倒下，本角色在 26–129 码外单独赶路，之后多次「赶路时被攻击，停下来战斗」，属 P154，不是参数问题。施法失败 0.4/场，低于 g2 的 0.5 阈值。invalid target 日志均写明「目标已不在视野里」，按 directive 只记数量，不套 P150。
- 06:22:51 Fire Blast invalid target 日志无距离，不套 g6。
- 规则检查：
  - g1：06:08 前后的远程拉怪已在 report 上报；06:08 之后日志无新的远程拉怪，g1 本窗口未再违反。
  - g2：06:18:39 离队长 510 码，06:18:40 出现「本地路线爬很陡的山坡」，改用服务器寻路后 06:19:33 已降到 269 码。离队长 >400 码约 1 分钟，未达 10 分钟的深查门槛。已按 g2 报 core low，附原始日志行与坐标。
  - g3：死亡后未在追队途中被围死（06:10 后复活，06:12–06:22 无死亡），不触发。
  - g5：未出现「缺技能」提示，不触发。
  - g7：directive 中的战士仇恨规则（06:08 那次拉怪）已上报，本窗口无新拉怪。
- 指导执行：directive 的「RANGED_MIN/MAX 不动」「invalid target 只记数量」「Fire Blast 距离 >20 码先走近（g6）」按此执行。directive 中的队长 g27/g28 和战士控制规则属队长和队伍层面，本角色不改代码。
- 上报：report.json 新增 1 条（core、low，g2 复现）。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 应用的 guidelines：g1（检查，无新违反）、g2（已应用，上报）；g3、g5、g6、g7 本窗口不触发。与任务说明无冲突。

## 第一百零七次运行 (2026-11-21 06:33，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 06:30。60m 22 场、1 真死（06:10:26，Elwynn Forest，被 Riverpaw Runt 击杀，deaths.jsonl 有记录）、承伤 167、xp/h 718、dps_est 5.8、cast_fails 7（0.32/场：Fire Blast invalid target 2、Frostbolt invalid target 2、Frostbolt bad_target 1、Disenchant cooldown 1、Frostbolt interrupted 1）。15m 11 场、0 死、承伤 149、xp/h 420、cast_fails 2（0.18/场）。ledger 60m 收入 248 铜（卖物品 211、拾取 29、其他 8），支出 0。api_rate 42/min，以 status 33 为主，同时有 say、move_to、follow 等动作，不算空转。
- 死亡复核：06:10:26 的死亡与第一百零五次记录一致，分装备交易期间被 Riverpaw Runt 从 54% 打到 0。06:11:10 的 evt: you died 在 deaths.jsonl 中无记录，属误报。之后 06:12–06:15 队长与战士相继倒下，本角色在 26–138 码外单独赶路。
- 判断：参数不改。近 15 分钟 0 死，60 分钟 1 死的原因（交易期间不响应受击、分装备时附近有怪）已在 report 上报（core, mid），与参数无关。施法失败 0.32/场，低于 g2 的 0.5 阈值。invalid target 日志写明「目标已不在视野里」，按 directive 只记数量，不补报 P150。战斗 22 场（≥15），但指标没有参数相关问题。
- 日志观察（06:14–06:33）：多次「赶路时被攻击，停下来战斗」（06:14、06:16、06:17、06:19、06:20、06:31 等），与 P154 同一机制，已有上报，本次不重复。06:17:10 去 Guard Thomas 的路线停在 (-9868,191)，还差 1250 码，属 Further Concerns 任务的走不到问题，已在「配合 / 公共寻路」范畴，不另报。06:29、06:32、06:32:51 三次 [轨迹] 倒着回放被战斗打断后重新开始，单次窗口内重复出现，属轨迹回放与战斗逻辑的交互，已由 P154 覆盖，本次不另报。
- 规则检查：
  - g1：本窗口没有远程拉怪，无违反。
  - g2：离队长最大距离未超过 400 码（06:18:39 的 510 码已在 06:23 报 low），本窗口不再上报。
  - g3：06:10 后无复活后追队途中被围死，不触发。
  - g5：无「缺技能」提示，不触发。
  - g6：Frostbolt/Fire Blast invalid target 的日志均无距离或写明目标已不在视野，不适用。
- 上报：本次未新增 report 条目。以下已有上报覆盖：分装备交易期间被打（core mid，06:15 报）、赶路被攻击停下（P154）、远程拉怪先于战士仇恨（core）、Frostbolt invalid target（P150）、开战前包里无药剂（00:51 已报）、追队长爬坡（06:23 已报 low）。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题；directives 明确 RANGED_MIN/MAX 不动。
- 指导执行：directives 的「RANGED_MIN/MAX 不动」「战士没进战斗前不远程拉怪（g7）」「invalid target 只记数量」按此执行。directives 中队长的「长途赶路前清 100 码内的怪」（g27）和「分装备遇 soulbound 直接跳过」（g28）属队长与队伍层面，本角色不改代码。
- 应用的 guidelines：g1（检查，无违反）、g2（检查，本窗口未超 400 码）；g3、g5、g6 本窗口不触发。与任务说明无冲突。

## 第一百零八次运行 (2026-11-21 06:43，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 06:40。近 60 分钟 24 场、2 次记为死亡（06:10:26 分装备期间被 Riverpaw Runt 打死，deaths.jsonl 有记录；06:36:04 赶路/追队被 Riverpaw Runt 击杀，deaths.jsonl 有记录）、承伤 222、xp/h 753、dps_est 5.9、cast_fails 6（0.25/场：Fire Blast invalid target 2、Frostbolt invalid target 2、Disenchant cooldown 1、Frostbolt interrupted 1）。近 15 分钟 5 场、1 次死亡计数（06:36 那次）、xp/h 260。ledger 60 分钟收入 739 铜（卖物品 702），支出 0。api_rate 75/min，以 look/status 为主，同时有 cast、trade、equipment 等动作，不算空转。
- 死亡复核：06:36:04 死亡有 deaths.jsonl 记录，06:36:05 释放灵魂，06:38:10 在尸体处复活。06:38:32 的 evt: you died 没有 deaths.jsonl 记录，也没有「释放灵魂」日志，但紧跟一条 SPELL_FAILED_CASTER_DEAD（You are dead）的施法失败，状态不确定，记为未核实，不计入真实死亡。
- 判断：参数不改。战斗 24 场（≥15），但指标没有参数相关问题。死因是赶路被怪围（P154）和 Riverpaw 刷新点一带的配合，已在 report 上报。施法失败 0.25/场，低于 g2 的 0.5 阈值。
- 日志检查（06:33–06:43）：
  - g1：本窗口无远程拉怪记录，未违反。
  - g2：离队长 >400 码只出现在 06:18（已报），本窗口最大 329 码，未触发。
  - g3：06:38 复活后的死亡不明确（见上），不按 g3 上报，待 deaths.jsonl 出现记录再判断。
  - g5：无「缺技能」提示，不触发。
  - g6：Fire Blast invalid target 日志无距离，不套 g6。
  - g7：本窗口无远程拉怪，不触发。
- 上报：本次未新增 report 条目（所有可报问题已在 06:13、06:23 及之前的条目中）。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 应用的 guidelines：g1（检查，无违反）、g2（检查，未触发）、g3（检查，未触发）、g5、g6、g7（检查，未触发）。与任务说明无冲突。

## 第一百零九次运行 (2026-11-21 06:50)
- 观察（kpi 60m）：22 场、2 死（06:10:26、06:36:04，均有 deaths.jsonl 记录）、xp/h 728、承伤 222、dps_est 6.1。15m：1 场、1 死（06:36 那次）、xp 0。cast_fails 60m 6 次（0.27/场）：invalid target 4、打断 1、冷却 1；15m 为 0。api_rate 117/min，以 look/status 为主，同时有 cast、trade、quest 等动作，不算空转。
- 消费：60m 收入 739 铜（卖物品 702），支出 318（1 次修理）。修理费占收入约 43%，根源是 06:36 死亡后的耐久损耗，已在 report 中上报（死亡根因），不另报。
- 死亡复核：06:38:32 的 evt: you died 仍无 deaths.jsonl 记录、无「释放灵魂」日志，同时紧跟 SPELL_FAILED_CASTER_DEAD（code 19）。状态未确定，继续记为未核实，不计真实死亡。
- 06:48 之后无新死亡、无新报错。
- 判断：参数不改。战斗 22 场（≥15），但死因是 Riverpaw 刷新点一带赶路被围和配合问题（P154、06:13 等已上报），不是 REST_MANA、RANGED_MIN/MAX 的问题。
- 日志检查（06:43–06:48）：
  - g1：本窗口无远程拉怪，未违反。
  - g2：未见离队长 >400 码的记录，未触发。
  - g3：06:38 复活后的死亡未核实，不触发。
  - g5：无「缺技能」提示，不触发。
  - g6：Fire Blast / Frostbolt invalid target 日志无距离或为「不在视野」，不套 g6。
  - g7：无远程拉怪，不触发。
  - g8：无 502 掉线重进，不触发。
- 上报：本次未新增 report 条目（06:43 之前的条目已覆盖当前问题）。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile。理由：指标无参数相关问题。
- 应用的 guidelines：g1、g2、g3、g5、g6、g7、g8（均检查，未触发）。与任务说明无冲突。

## 第一百零九次运行之后 (2026-11-21 07:03，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 07:00。60 分钟 20 场、2 次真实死亡（06:10:26、06:36:04，均有 deaths.jsonl 记录，均为 Riverpaw Runt 击杀，已报）、承伤 214、xp/h 496、dps_est 6.1。15 分钟 0 场、0 死。cast_fails 60 分钟 4 次（0.2/场）：Frostbolt invalid target 2、Frostbolt 打断 1、Fire Blast invalid target 1，均 <0.5/场。ledger 60 分钟收入 739 铜（卖物品 702），支出 318（修理，已报）。
- 判断：参数不改。战斗 20 场（≥15），指标无参数问题；两次死亡的原因是赶路/分装备期间被怪围，属配合和公共逻辑，已在 report 中上报。
- 新现象：06:53:45 起法师持续「游泳」，日志计数到 07:03:28 已 624 秒，「返回岸上」始终未生效，期间没有位置变化的记录。这是游泳回岸逻辑（公共代码）问题，不是参数。已报 core high（见 report.json 07:03 条目）。
- 日志检查：
  - g1：本窗口无远程拉怪，未违反。
  - g2：未见离队长 >400 码的记录，未触发。
  - g3：未见复活后追队途中被围死，未触发。
  - g5：无「缺技能」提示，未触发。
  - g6：Frostbolt invalid target 无距离记录，不套 g6。
  - g7：本窗口无远程拉怪，未触发。
  - g8：无 502 掉线重进，未触发。
- 指导核对：directives 中队长的 g29（有炉石且离目的地 >1000 码时用炉石）针对的是队长的赶路决策，不属于本角色代码，本角色不改代码。directives 的「RANGED_MIN/MAX 不动」「战士没进战斗前不远程拉怪」按此执行。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile。
- 应用的 guidelines：g1、g2、g3、g5、g6、g7、g8（均检查，未触发）。与任务说明无冲突。

## 第一百一十次运行 (2026-11-21 07:13，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 07:10。60 分钟 18 场、3 次记为死亡，其中 2 次真实（07:09:14 赶路被狼围死，07:12:07 复活后水中被 Starving Dire Wolf 击杀）；1 次误报（07:11:30 evt: you died，deaths.jsonl 无记录，紧随 SPELL_FAILED_CASTER_DEAD，剔除）。xp/h 472（kpi），15 分钟 0 经验。cast_fails 60m 3 次（0.17/场，全部 invalid target，P150 公共问题，不补报）。ledger 60m 收入 739 铜，支出 318（修理）。
- 当前状态：07:12 在 Duskwood 水中，hp 0，灵魂状态，离队长约 640 码。
- 判断：参数不改（g3 条件触发）。复活后虚弱期间立即追队长，途经狼群区，原地「停下来战斗」再次被围。这是复活后追队路线问题，不是 REST_MANA 或 RANGED_MIN/MAX 的问题。
- 游泳：07:06–07:08 仍在「游泳 N 秒，返回岸上」循环（第 31 次原地卡住后改走 (-10239,742)），与已报的 07:03 core high 同一问题，不重复上报。
- 日志检查：
  - g1：本窗口无远程拉怪，未违反。
  - g2：离队长最大 203 码，未超 400 码，未触发。
  - g3：触发。07:12:07 死亡前为复活后 1 分钟内追队途中被围，已按 g3 上报 core high（report.json 07:13 条目，附汇合行、起点 (-10262,555) 和死亡坐标 (-10209.5,536.9)）。
  - g5：无「缺技能」提示，未触发。
  - g6：invalid target 日志无距离记录，不套 g6。
  - g7：本窗口无远程拉怪，未触发。
  - g8：无 502 掉线重进，未触发。
- 指导核对：directives 中 A 队长的 g29（有炉石且离目的地 >1000 码直接炉石）和 g30（队长阵亡后不带残余队员穿过 (-9950,600) 100 码内）属队长/队伍层面，本角色不改代码，不写 report。directives 的「RANGED_MIN/MAX 不动」「战士没进战斗前不远程拉怪」「掉线重进先等队长 30 秒（g8）」按此执行。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile。
- 应用的 guidelines：g1、g2、g3（触发，已上报）、g5、g6、g7、g8（均检查）。与任务说明无冲突。

## 第一百一十一次运行 (2026-11-21 07:23，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 07:20。60 分钟 17 场、3 次死亡（06:36:04 被 Riverpaw Runt 击杀；07:09:14、07:12:07 两次在 Duskwood 边界被狼群击杀；三次均有 deaths.jsonl 记录）。15 分钟内 0 场新死亡（07:12 后未再死）。xp/h 482（60m）、15m 内 9 场 dps_est 7.1、承伤 38。cast_fails 60m 5 次（0.29/场）：Honorless Target（SPELL_FAILED_CASTER_DEAD）2 次，均在两次死亡附近；Fire Blast invalid target 1、Frostbolt invalid target 1、Frostbolt interrupted 1。ledger 60m 收入 743 铜（卖物品 702）、支出 318（修理）。
- 判断：参数不改。战斗 17 场（≥15）但指标无参数问题；07:09 与 07:12 两次狼群死亡分别是赶路途中被围和复活后追队途经狼群区，属公共追队路线和赶路决策，不是 REST_MANA 或 RANGED_MIN/MAX 的问题。07:17–07:22 的「轨迹走不到」「离队长 865–879 码」是公共寻路问题，已有多次上报，不重复。
- 日志检查：
  - g1：本窗口无远程拉怪，未违反。
  - g2：离队长最大约 879 码，但卡点不在 [-5046,-837] 铁炉堡门外；按规则不套用。
  - g3：已在 07:13 report 上报（07:12:07 死亡），本次不重复。
  - g5：无「缺技能」提示，未触发。
  - g6：invalid target 日志均为「目标已不在视野」，无距离记录，不套用。
  - g7：本窗口无远程拉怪，未触发。
  - g8：无 502 掉线重进，未触发。
  - g9：触发。07:10:52 在 Duskwood 尸体约 (-10262,555) 复活，07:11:35 即规划追队，07:12:07 在 (-10209.5,536.9) 死亡。与 07:13 report 中的死亡坐标同一事件，已附坐标，本次不重复上报。
- 指导核对：supervisor directives 中「复活后别立即追队，原地等血蓝满，(-10260,550) 绕开 100 码（g9）」与本次观察一致，按此执行；「RANGED_MIN/MAX 不动」「战士没进战斗前不远程拉怪」同样遵守。advice.json 只给 Linyeshone，与本角色无关。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本次无新 report 条目（所有问题已在 07:03、07:13 条目中覆盖）。
- 应用的 guidelines：g1、g2、g3、g5、g6、g7、g8、g9（g9 触发且已在 07:13 上报覆盖）。与任务说明无冲突。

## 第一百一十二次运行 (2026-11-21 07:33，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 07:30。60 分钟 13 场、3 次真实死亡（06:36:04、07:09:14、07:12:07，均有 deaths.jsonl 记录）、xp/h 543（kpi）、承伤 93、dps_est 6.8。15 分钟 7 场、0 死、xp/h 992、承伤 38。cast_fails 60m 4 次（0.31/场）：Honorless Target（死亡状态）2 次，Frostbolt invalid target 1，Frostbolt 打断 1；均 <0.5/场。ledger 60m 收入 743 铜（卖物品 702），支出 318（修理 1 次，约占收入 43%，根源是死亡）。
- 日志 07:14–07:31：
  - 07:13:39 复活后 18 秒即规划追队（157 码），07:14:12 落单被 2 只怪围，险些再死，属 g9 复发。
  - 07:16:25 圣骑、07:16:40 盗贼、07:17:17 牧师相继倒在 Riverpaw 营地 (-10070,635)；法师在 9–19 码内停留协助约 1 分钟，07:19:48 战士被 Hogger 击杀。
  - 07:17:13 离队长 879 码，最长约 5 分钟后于 07:22:06 追到 118 码，未超过 10 分钟，不按 g2 上报。[轨迹] 的 (-10041,557)、(-9442,217) 走不到属已有的 P51。
  - 07:14:27 开战前包里无药剂；07:26–07:27 队友附魔需交易窗口，接口不支持。两项均已在 core 上报过，本次不重复。
- 判断：参数不改。战斗 13 场（<15），且 cast_fails 集中在 invalid target 和死亡状态，不是 REST_MANA、RANGED_MIN/MAX 能解决的问题。cast_fails 的 invalid target 为 P150 公共问题，不补报。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 新增 2 条：core mid（g9 复发，07:13:39–07:14:12）、party mid（Riverpaw 营地团灭链与 Hogger 拉入，法师未及时脱离战圈）。
- 指导核对：advice.json 对本角色的要求（RANGED_MIN/MAX 不动、复活后别立即追队原地等血蓝满、Duskwood (-10260,550) 绕开 100 码（g9）、战士没进战斗前不远程拉怪）已遵守。directives 中 g29/g30 属队长层面，不写 report。
- 应用的 guidelines：g1（未违反，法师始终在战士 40 码内）、g2（未触发，离队长 879 码未满 10 分钟，且卡点不是铁炉堡门外）、g3（触发，已上报覆盖）、g5（未触发）、g6（invalid target 不套用）、g7（本窗口无远程拉怪，未触发）、g8（无 502，未触发）、g9（再次触发，已上报）。与任务说明无冲突。

## 第一百一十三次运行 (2026-11-21 07:43，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 07:40。60 分钟 14 场、2 次死亡（07:09:14 Duskwood 狼群围攻；07:12:07 水中被 Starving Dire Wolf 击杀，均有 deaths.jsonl 记录）。xp/h 681（60m），15 分钟 5 场、0 死、xp/h 1056、承伤 0、dps_est 5.7。cast_fails 60m 4 次（0.29/场）：Honorless Target（SPELL_FAILED_CASTER_DEAD）2 次，Frostbolt invalid target 1，Frostbolt 打断 1。ledger 60m 收入 747 铜（卖物品 702、拾取 41），支出 318（修理 1 次）。lag_events 9，walk_interrupted 6，unreachable 6。
- 判断：参数不改。15 分钟窗口 0 死、承伤 0，60 分钟内两次死亡都在 Duskwood (-10260,550) 附近狼群区，原因是复活后追队和赶路途中被围，属 g9 / g3 已上报的公共追队路线问题，不是 REST_MANA 或 RANGED_MIN/MAX 的问题。样本 14 场（≥10 但 <15），且指标无参数相关异常，不调参。
- 日志检查：
  - g1：本窗口无远程拉怪相关违规，法师在战士 40 码内。
  - g2：未触发，离队长最远约 879 码（07:17），未达 10 分钟，卡点不在铁炉堡门外。
  - g3：07:09–07:12 的追队途中被围已在 07:13 report 上报，本次不重复。
  - g5：无「缺技能」提示。
  - g6：invalid target 日志为「目标已不在视野」，无距离记录，不套用。
  - g7：本窗口无远程拉怪，未触发。
  - g8：无 502 掉线重进，未触发。
  - g9：07:13:39 在 Duskwood 尸体复活，07:13:57 紧接「离队长 157 码」规划追队，与 report 中 07:14 条目相同事件，已覆盖，不重复上报。07:13:57 的 evt: you died 无 deaths.jsonl 记录，已在 report 第 404 行附近标为误报或未核实，本次不重复。
- 指导核对：supervisor directives 与 advice.json 对本角色的要求（RANGED_MIN/MAX 不动、复活后原地等血蓝满、绕开 (-10260,550) 100 码、战士未进战斗前不远程拉怪）已遵守。directives 中 A 队长的 g29/g30 属队长层面，不写 report。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本次无新 report 条目。
- 应用的 guidelines：g1、g2、g3、g5、g6、g7、g8、g9。与任务说明无冲突。

## 第一百一十四次运行 (2026-11-21 07:53，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 07:50。60 分钟 21 场、2 次真死（07:09:14、07:12:07，均有 deaths.jsonl 记录）、xp/h 764、承伤 44、dps_est 6.5。15 分钟 8 场、0 死、xp/h 916、承伤 6、dps_est 5.6、cast_fails 1（Frostbolt invalid target）。ledger 60m 收入 46 铜（拾取 41、其他 5），支出 0。当前 Elwynn Forest，hp 100%，存活。
- 日志 07:33–07:53：
  - 07:42:09 Polymorph 对 Gray Forest Wolf 报 ERR out of range，按既有保护本场不再尝试，属已知偶发（第二十九次运行已记）。
  - 07:46:17、07:14:27 开战前包里无药剂，已在 core 上报过，本次不重复。
  - 07:51:01 练 Tailoring 做了 2 件（Tailoring +2），正常。
  - 07:36 接任务 Bounty on Murlocs、Protect the Frontier，攻略计划已生成，未见卡住。
  - 07:13:57 的 evt: you died 无 deaths.jsonl 记录，属误报，已在 07:13 与 07:43 条目中标注，本次不重复。
- 判断：参数不改。战斗 21 场（60m）满足 ≥15，但 60m 两次死亡都发生在 07:09–07:12 Duskwood 狼群区，原因是复活后追队和赶路被围，属 g9 / g3 已上报的公共追队路线问题，不是 REST_MANA、RANGED_MIN/MAX 能解决的问题。15 分钟窗口 0 死、承伤 6，指标稳定，无参数相关异常，不调参。cast_fails 0.12/场（<0.5）。
- 日志检查：
  - g1：日志未见远程拉怪或脱离战士 40 码的违规记录。
  - g2：未触发。离队长最远 879 码（07:17:13），07:22:06 追到 118 码，未满 10 分钟，且不是铁炉堡门外卡点。
  - g3：07:09–07:12 追队途中被围已在 07:13 report 上报，本次不重复。
  - g5：窗口内无「缺技能」提示。
  - g6：Frostbolt invalid target 日志为「目标已不在视野」，无距离记录，不套用。
  - g7：窗口内无远程拉怪，未触发。
  - g8：无 502 掉线重进，未触发。
  - g9：07:13 之后 Duskwood (-10260,550) 附近无新死亡，已覆盖的 07:13 上报不重复。
- 指导核对：directives 与 advice.json 对本角色的要求（RANGED_MIN/MAX 不动、复活后原地等血蓝满、队友到 80 码内再跟、战士没进战斗前不远程拉怪）已遵守。directives 中 A 队长层面的 P167、Gouge 等不写本角色 report。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本次无新 report 条目（所有问题已在 07:13、07:43 条目中覆盖）。
- 应用的 guidelines：g1、g2、g3、g5、g6、g7、g8、g9。与任务说明无冲突。

## 第一百一十五次运行 (2026-11-21 08:03，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 08:00。60 分钟 27 场、2 次真死（07:09 前后 Duskwood 狼群区，属已上报的追队路线问题，本窗口之后无死亡）、xp/h 554、承伤 46、dps_est 6.0。15 分钟 7 场、0 死、承伤 2、dps_est 4.1、cast_fails 2（均为 Frostbolt invalid target，0.29/场，<0.5）。ledger 60m 收入 46 铜，支出 0。当前 Elwynn Forest，hp 100%，存活。
- 日志 07:53–08:03：
  - 07:54–08:03 反复出现「赶路时看到身边的队友在战斗，停下来协助」「协助 Linyeshone/Linyeshtwo：攻击 Mangy Wolf」约 12 次，目标是 Mangy Wolf，同时拾取两次失败（too far to loot 11/12 yd）。没有死亡，属于 07:54 之前已记录的「赶路见队友战斗就停下协助」现象，本次不重复上报。
  - 07:59:48 Frostbolt 重选后仍 invalid target，目标 alive=True、hp 3%、距离 24.2，属 P150 已知的 invalid target，与 cast_fails 0.26 的历史水平一致，不是参数问题。
  - 07:42:09 Polymorph ERR out of range 与 07:46:17 开战前包里无药剂，均为已上报项，本次不重复。
  - 无 502 掉线，无远程拉怪违规，无「缺技能」提示，无新的卡住任务。
- 判断：参数不改。战斗 27 场（60m）满足 ≥15，但近 15 分钟 0 死、承伤 2，指标稳定；60m 的死亡已归入 g9/g3 的追队路线问题，REST_MANA、RANGED_MIN/MAX 不能解决。cast_fails 未超阈值。
- 日志检查：
  - g1：未见远程拉怪或脱离战士 40 码的违规记录。
  - g2：未出现「爬很陡的山坡」日志，离队长距离未超 400 码，未触发。
  - g3：未出现复活后被围死的新事件，未触发。
  - g5：窗口内无「缺技能」提示。
  - g6：Frostbolt invalid target 与距离无关，不套用。
  - g7：窗口内无远程拉怪，未触发。
  - g8：无 502 掉线重进，未触发。
  - g9：07:53 之后 Duskwood (-10260,550) 附近无新死亡，未触发。
- 指导核对：directives 与 advice.json 对本角色的要求（RANGED_MIN/MAX 不动、复活后原地等血蓝满、队友到 80 码内再跟、战士没进战斗前不远程拉怪）已遵守。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本次无新 report 条目。「赶路见队友战斗就停下协助」已在 report 中多次上报，本次只在 journal 记录。
- 应用的 guidelines：g1、g2、g3、g5、g6、g7、g8、g9。与任务说明无冲突。

## 第一百一十六次运行 (2026-11-21 08:13，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 08:10。60 分钟 28 场、1 次真死（07:12:07 水中被 Starving Dire Wolf 击杀，已上报）、xp/h 554、承伤 46、dps_est 6.1。15 分钟 6 场、0 死、承伤 2、dps_est 4.4、cast_fails 2（均为 Frostbolt invalid target，0.33/场，<0.5）。当前 Elwynn Forest，hp 100%，存活。
- 日志 08:04–08:12：
  - 08:04:26–08:04:57 连续 502/504，08:05:02 起 6 次「不在世界中，重新进入角色」，每次都是「等了 0 秒」就继续动作。
  - 08:05:16 报「现有 0 铜」，08:05:35 起报「可用 -8311 铜」，但 kpi 的 money 为 600445 铜，金钱读数不一致。
  - 08:05:12 KeyError('items')，08:05:38 KeyError('pos')。
  - 08:12 起多次「赶路时看到身边的队友在战斗，停下来协助」，属 07:54 已记录的赶路协助现象，本次不重复上报。
  - 07:31、07:54、07:59 的「这场没记」和 Frostbolt invalid target 为已记录的统计或 P150 问题，不重复。
- 判断：参数不改。战斗 28 场（60 分钟）满足 ≥15，15 分钟窗口 0 死、承伤 2，指标稳定。死亡归于已上报的 g9/g3 追队路线问题，不是 REST_MANA、RANGED_MIN/MAX 能解决的。502 重进流程与金钱读数问题属公共代码，不是角色参数。
- 日志检查：
  - g1：未见远程拉怪或脱离战士 40 码的违规记录。
  - g2：未出现「爬很陡的山坡」，离队长最远未超 400 码，未触发。
  - g3：未出现复活后被围死的新事件，未触发。
  - g5：无「缺技能」的转场问题，本次的缺技能与 502 后金钱读数相关，见下。
  - g7：窗口内无远程拉怪，未触发。
  - g8：触发。502 后重进角色 6 次，每次等待 0 秒。已报 core mid。
  - g9：07:13 之后 Duskwood (-10260,550) 附近无新死亡，未触发。
- 指导核对：directives 与 advice.json 对本角色的要求（RANGED_MIN/MAX 不动、复活后原地等血蓝满、队友到 80 码内再跟、战士没进战斗前不远程拉怪）已遵守。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：新增 1 条 report（scope core，mid）：502 重进后不等待、金钱读数为负。
- 应用的 guidelines：g1、g2、g3、g5、g7、g8、g9。与任务说明无冲突。

## 第一百一十七次运行 (2026-11-21 08:23，本地时间 UTC+8)
- 观察到的数据：kpi 生成于 08:20。60 分钟 21 场、0 死、承伤 8、xp/h 347、dps_est 5.0、cast_fails 3 场（0.14/场，全为 Frostbolt invalid target）。15 分钟 2 场、0 死、承伤 0。当前 Elwynn Forest，hp 100%，存活。
- 日志 07:42–08:19：
  - 07:42:09、07:59:19、07:59:48 出现 Frostbolt invalid target。07:59:48 的 P150 诊断记录距离 24.2 码、目标 alive、hp 3%，属 P150 已上报的公共问题，不重复上报。
  - 07:42:09 Polymorph 连续 ERR out of range，本场已有不再重试的保护，单次，不上报。
  - 08:04:26–08:05:52 连续 502/504，6 次「不在世界中，重新进入角色」，每次「等了 0 秒」。这是 08:13 已上报的 g8 问题，不重复上报。
  - 08:05:16 起「现有 0 铜」「可用 -8311 铜」与 kpi 的 money 600448 不一致，同样已在 08:13 上报。
  - 07:46、08:17「开战前检查：包里 []」，已在 00:51 上报，不重复。
  - 07:54–08:12 多次「赶路时看到身边的队友在战斗，停下来协助」，属 P154 已报的赶路逻辑。本窗口无死亡。
- 判断：参数不改。战斗 21 场（60 分钟）满足 ≥15，15 分钟 0 死、承伤 0，指标稳定。cast_fails 0.14/场，低于 0.5 阈值。Frostbolt invalid target 是公共代码问题，不是 REST_MANA、RANGED_MIN/MAX 能解决的。
- 日志检查：
  - g1：未见远程拉怪或脱离战士 40 码的违规记录。Frostbolt 最近一次是 24.2 码，在射程内。
  - g2：离队长最远 154 码，未超 400 码，未触发。
  - g3：窗口内无复活后被围死的新事件，未触发。
  - g5：08:05 的缺技能是 502 后金钱读数异常，已在 08:13 上报。08:17 起无「缺技能」转场问题。未触发新上报。
  - g8：触发，但与 08:13 的 report 为同一事件，未重复上报。
  - g9：本窗口无复活后尸体 100 码内的死亡，未触发。
- 指导核对：directives 与 advice.json 对本角色的要求（RANGED_MIN/MAX 不动、复活后原地等血蓝满、队友到 80 码内再跟、战士没进战斗前不远程拉怪）已遵守。本窗口无远程拉怪。
- 消费记录：kpi ledger 60 分钟收入 9 铜、支出 0，仅学技能 1 笔。无异常消费，无需上报。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本次无新 report 条目。
- 应用的 guidelines：g1、g2、g3、g5、g8、g9。guidelines.md 无 g4、g6、g7，但 directives 与旧 journal 引用了 g6（Frostbolt invalid target 不按距离套用）和 g7（远程拉怪），本次以 directives 原文为准。与任务说明无冲突。

## 2026-11-21 08:33
- 观察（kpi 08:30 生成）：60m 22 场、0 死、承伤 8、xp/h 750、dps_est 5.1、cast_fails 0.18/场（Frostbolt invalid target 3、打断 1）。15m 2 场、0 死。errors 7 来自 08:04–08:05 的 502/504 和 KeyError，与 08:13 已上报的 core 条目相同。
- 日志核对（run.log [a5]）：07:59:48 Frostbolt invalid target 在距离 24.2 码仍失败，属 P150 已有记录，不补报；07:17:56、08:25:38 打断各 1 次，偶发。08:05:16 缺技能与负金钱读数是 08:13 已报的 core 问题。07:11–08:10 的离队长距离最大 879 码（07:17、07:18，追队途中），未达 g2 的 10 分钟阈值；08:10 离队长 154 码，已追回。
- 判断：死亡 0、cast_fails 远低于 0.5、无新的配合或参数问题。参数（REST_MANA=40，RANGED 20–28）维持默认，战斗 22 场，指标稳定，不调参。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本次无新 report 条目。
- 应用的 guidelines：g1（战斗距离）、g2（离队长 >400 码的追队检查）、g3（追队途中被围检查）、g5（缺技能，08:05 已上报）、g8（502 重进后的等待，已在 08:13 上报）、g9（复活后追队，本窗口无死亡）。未见 guidelines.md 与任务说明的冲突。

## 2026-11-21 08:43（本地 UTC+8，窗口 07:43–08:43）
- 观察（kpi 08:40 生成）：60m 20 场、2 死、承伤 247、xp/h 935、dps_est 4.2、cast_fails 5（Frostbolt invalid target 3、打断 2）。15m 2 场、2 死、承伤 239、cast_fails 0.5/场（打断）。当前 Elwynn Forest，hp 100%，存活。
- 日志（run.log [a5]）：
  - 08:36:17 近身冰霜新星冻住 7 只鱼人（Forager/Lurker 混编）；08:36:25 Polymorph 控 1 只。
  - 08:36:47 死亡，释放灵魂 08:37:11；尸体旁 08:38:04 有 9 只敌对怪在警戒圈外 [-9297,-1199] 复活，法师 08:38:09 仍在尸体处复活。
  - 08:38:46 再次死亡，释放灵魂 08:39:29；10 分钟内同点第 2 次死，08:39:34 改去灵魂医者 (-9554,-1367) 复活，hp 71%。
  - 08:40:01「evt: you died」无释放灵魂日志、无 deaths.jsonl 记录，08:40:02 起 buff 照常执行，判为误报，不计死亡。
  - 08:37–08:39 多次「赶路时被攻击，停下来战斗」，属 P154 已报的赶路逻辑。
  - 08:41:09 修理 -371 铜（ledger.jsonl），同组 Linyeshfour 修理 -578 铜；08:42 卖物品合计约 +1000 铜。
  - 08:17 起 Frostbolt invalid target（距离 24.2 码仍失败）属 P150，已报，不补报。08:25:38 打断 2 次为偶发。
  - 08:25 接 Find the Lost Guards、08:31 接 Discover Rolf's Fate。08:38:10 攻略坐标 (-9224,-1234) 还差 73 码走不到，08:36:53 Rolf's corpse 物体交不了任务，属已有的交付问题，不重复上报，已在 08:38:05 的攻略查询中记录。
- 判断：参数不改。战斗 20 场（60 分钟）满足 ≥15，但 2 次死亡都发生在鱼人营地和尸体点，死因是拉怪/围攻、尸体点复活怪和赶路逻辑，不是 REST_MANA、RANGED_MIN/MAX 能解决的。cast_fails 0.25/场，低于 0.5 阈值。
- 日志/死亡检查：
  - g1：08:36 冰霜新星时 7 只鱼人已在身边，拉怪人不是本角色，未见本角色在战士 40 码外开怪。
  - g2：离队长最远未报 >400 码的卡住，未触发。
  - g3：复活后追队被围死，触发（08:36–08:40 死亡链）。已报 core high（尸体点复活怪、复活后不回尸体）。
  - g5：缺技能未在本窗口出现，未触发。
  - g8：未见 502 掉线，未触发。
  - g9：尸体 100 码内有敌对怪复活，触发（08:38:04 复活怪；尸体 (-9288,-1191)，不是 Dire Wolf 坐标，g9 原文的 Dire Wolf 条件不满足，按同一规则报 core 而非改参数）。
- 指导核对：directives（07:45）对本角色的要求（RANGED_MIN/MAX 不动、复活后原地等血蓝满、队友到 80 码内再跟、战士没进战斗前不远程拉怪）已遵守，本窗口没有远程拉怪记录。directives 引用的 g7 不在 guidelines.md 中，已以 directives 原文为准。
- 消费：ledger 08:40–08:42 修理 -578、-371，卖物品 +104 至 +215/人。修理费高于本窗口卖出收入，根源是 2 次死亡，已写入 party 上报，不单独调参。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：新增 2 条。core high（尸体点复活怪与复活后回尸体）、party mid（7 鱼人近身围攻、修理费）。
- 应用的 guidelines：g1、g2、g3、g5、g8、g9。与任务说明无冲突（g9 的 Dire Wolf 条件不满足，按同规则上报，已写明）。

## 2026-11-21 08:53（本地 UTC+8，窗口 07:53–08:53）
- 观察（kpi 最近 60m）：20 场中 14 场计入、2 死、承伤 241、xp/h 908、dps_est 3.9、cast_fails 4（0.29/场，打断为主，低于 0.5 阈值）。15m：2 死（与 08:36、08:38 同一鱼人围攻链，不是新死亡）、xp/h 528、金币 -1044/h。当前 Westfall，存活，hp 100%。
- 日志（run.log [a5]，最新到 08:52）：08:43 之后无新死亡、无新拉怪。08:44 绷带 20 个；08:50 耐久正常；08:51 开战前「包里 []」（无药剂，法师靠 Conjure Water，不影响，不改）；08:51 近身冰霜新星冻住 Fleshripper；08:52 配方检查，Tailoring/Enchanting 未达，按既有逻辑等专业。
- 消费：窗口内 spend 371 铜（08:41 修理），income 118 铜（卖物品 104）。修理费根源仍是 08:36–08:40 的两次死亡，已写进 report（core high、party mid），不重复上报。
- 判断：参数不改。死亡来自围攻和尸体点复活，不是 REST_MANA、RANGED_MIN/MAX 能解决的问题；cast_fails 未超阈值。
- 指导核对：directives（08:45）与 advice.json 中对本角色的要求（复活虚弱期不开怪、尸体旁敌对怪多时去灵魂医者复活）本窗口未见违反。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本窗口无新增问题，report.json 不追加。
- 应用的 guidelines：g1（无远程拉怪记录）、g2（未出现 >400 码卡住）、g3（已在 08:43 报过，本窗口无新事件）、g9（已在 08:38 报过，本窗口无新尸体复活事件）。g5、g8 未触发。与任务说明无冲突。

## 2026-11-21 09:03（本地 UTC+8，窗口 08:03–09:03）
- 观察（kpi 最近 60m）：20 场、2 死（08:36:47、08:38:46，同一鱼人营地围攻链，已在 08:43 报过）、承伤 239、xp/h 1054、dps_est 5.3、cast_fails 2（均为打断，0.15/场，低于 0.5 阈值）。15m：5 场、0 死、承伤 0、xp/h 584。当前 Westfall，hp 100%，存活，bag 41/64。
- 日志（run.log [a5]，08:03–09:02）：08:40 之后无新死亡；08:42 卖物品 +104 铜；08:41 修理 -371 铜；08:44 绷带 20 个；08:51、09:00 开战前包里无药剂（法师靠 Conjure Water，不改）；08:52–08:58 配方检查，专业未达，按既有逻辑等待。
- 施法失败：09:01:14 Frostbolt (bad_target)，09:02:12 Fire Blast (invalid target)，目标 #17379390964656857301 已不在视野，程序已放弃并重选。这是两条新的错误名，各只出现 1 次，属于目标选择问题（公共代码），不是本角色参数能解决的，不报。
- 统计：08:35:34、08:54:40、09:02:20 三次「这场没记：一直没在视野里看到目标」，属战斗统计的公共问题，已报 core low。08:54 与 09:02 的目标 ID 相同（17379390964656857301），与 08:35 的目标不同。
- 判断：死亡与承伤与 08:36–08:40 事件一致，没有新的死亡链。参数（REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28）维持默认，不调参。战斗样本 20 场，满足 ≥15。
- 指导核对：directives（08:45）和 advice.json 对本角色的要求（复活后虚弱期不开怪、尸体旁敌对怪多时去灵魂医者复活）本窗口未见违反。09:00 之后未出现远程拉怪。
- 应用的 guidelines：g1（未见在战士 40 码外开怪）、g2（无 >400 码卡住记录）、g3（08:36–08:40 已报，本窗口无新事件）、g9（08:38 已报，本窗口无新尸体复活事件）。g5、g8 未触发。g9 的 Dire Wolf 坐标条件不满足（尸体在 Murloc 营地，(-9288,-1191)），与上次一致。与任务说明无冲突。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：新增 1 条 core low（战斗统计对目标离开视野的场次整场丢弃）。

## 2026-11-21 09:13（本地 UTC+8，窗口 08:13–09:13）
- 观察（kpi 09:10 生成）：60m 21 场、2 死（08:36:47、08:38:46，均为鱼人营地围攻链，已在 08:43 报过）、承伤 260、xp/h 1332、dps_est 6.5、cast_fails 6（0.29/场：Frostbolt bad_target 3、打断 2、Fire Blast invalid target 1）。15m 11 场、0 死、承伤 21、xp/h 1344、cast_fails 0.36/场。当前 Westfall，hp 100%，存活。
- 日志（run.log [a5]，08:31–09:13）：08:40:01 的「evt: you died」无释放灵魂日志、无 deaths.jsonl 记录，08:40:02 起 buff 照常执行，判为误报，不计死亡。08:41 修理 -371 铜、08:42 卖物品 +104 铜，与上次一致。09:01:14、09:05:19、09:09:23 出现 Frostbolt (bad_target)，09:02:12 Fire Blast (invalid target)，属 P150 已有记录，不补报。09:08 之后无死亡、无拉怪记录。
- 判断：参数不改。近 60 分钟死亡全部在 08:36–08:38 的鱼人营地，之后 35 分钟无死亡；15m 战斗 11 场、cast_fails 0.36/场，低于 0.5 阈值。战斗场数已 ≥15，指标无参数问题。
- 指导核对：directives（08:45）与 advice.json 对本角色的要求（RANGED_MIN/MAX 不动、复活后原地等血蓝满、队友到 80 码内再跟、战士没进战斗前不远程拉怪）本窗口未见违反。09:09:43–09:09:48 对 Goretusk 的「协助」连续触发 9 次，无伤害/死亡后果，记为日志噪声，不上报。
- 应用的 guidelines：g1（未见本角色在战士 40 码外开怪）、g2（日志中无 >400 码追队卡住的记录，kpi unreachable 1 次未达阈值）、g3（本窗口无复活后追队被围）、g5（无「缺技能」条目）、g9（本窗口无复活后尸体 100 码内敌对怪事件）。guidelines.md 无 g4、g6、g7、g8 条目，directives 中引用的 g6/g7 以 directives 原文为准（同前几次记录）。与任务说明无冲突。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本窗口无新增问题，report.json 不追加。

## 2026-11-21 09:23（本地 UTC+8，窗口 08:23–09:23）
- 观察（kpi 09:20 生成）：15m 17 场、0 死、承伤 110、xp/h 2060、dps_est 8.2、cast_fails 5（0.29/场：Frostbolt bad_target 2、打断 1、141 SPELL_FAILED_PREVENTED_BY_MECHANIC 2，均低于 0.5 阈值）。60m 30 场、2 死（08:36:47、08:38:46，同一鱼人营地围攻链，已在 08:43 报过）、xp/h 1708、承伤 349、walk_interrupted 5、unreachable 1。当前 Westfall，hp 100%，存活。
- 日志（run.log [a5]，08:23–09:21）：08:40:01「evt: you died」无释放灵魂日志、无 deaths.jsonl 记录，属 memory 已记的误报，不计死亡。09:18:44 队长喊撤，法师停手跟撤，属正常。09:19:00 离队长 131 码、预计 24 秒追上，远低于 400 码。09:20:01、09:20:10 与队长交易 OK。09:20:48 施法预检 Frostbolt ×7、Frost Nova ×1 因公共冷却未发出，属正常节奏。09:12–09:21 多次「赶路时看到队友在战斗，停下来协助」，无伤亡后果。
- 消费：窗口内 ledger 无新增修理，08:41 修理 -371 铜为既往记录，已报 party mid。
- 判断：参数不改。死亡全部在 08:36–08:38 的鱼人营地，之后 45 分钟无死亡；15m 战斗 17 场，cast_fails 0.29/场，dps 与 xp/h 稳定，没有参数问题。战斗样本 ≥15，结论可用。
- 指导核对：directives（09:15）与 advice.json 对本角色的要求（RANGED_MIN/MAX 不动、复活后原地等血蓝满、队友 80 码内再跟、战士未进战斗前不远程拉怪）本窗口未见违反。
- 应用的 guidelines：g1（未见本角色在战士 40 码外开怪，战斗中协助链路正常）、g2（未出现 >400 码追队卡住，unreachable 仅 1 次，未达阈值）、g3（本窗口无复活后追队被围，08:36–08:40 已报 core）、g5（本窗口无「缺技能」条目，08:05 的一条属于缺钱而非训练师距离，不适用）。无与任务说明冲突的 guideline。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本窗口无新增问题，report.json 不追加。

## 2026-11-21 09:33（本地 UTC+8，窗口 09:23–09:33）
- 观察（kpi 09:30 生成）：15m 15 场、0 死、承伤 111、xp/h 1692、dps_est 7.1、cast_fails 7（0.47/场，低于 0.5 阈值）：Frostbolt interrupted 4、Fire Blast 141 PREVENTED_BY_MECHANIC 1、Frostbolt 141 PREVENTED_BY_MECHANIC 1、Fireball invalid target 1。walk_interrupted 1、unreachable 0。当前 Westfall，hp 100%，存活。
- 日志（run.log [a5]，09:23–09:32）：无死亡；deaths.jsonl 最后一条为 08:39:33，距今 54 分钟。09:25:47 战士在 128 码外被 Coyote 攻击，法师赶去协助，未远程拉怪。09:26:28 Fireball invalid target，目标已离开视野，程序放弃并重选，属已记录的目标选择问题。09:26:31 与 09:26:32 等处的「这场不记」属于 P175 已记录的统计问题。
- 施法打断：09:21:14、09:27:54、09:28:24、09:29:39、09:30:15 共 5 次 Frostbolt 被打断，09:31:25 1 次 Fireball 被打断（读条诊断显示 self_cast 2.6s）。Frostbolt 打断此前已报 core（18 日、P14 之后有所减少），本窗口频率回升但仍未达报告阈值。
- 判断：参数不改。窗口内无死亡、承伤可控，cast_fails 0.47/场接近阈值但未超；打断多在战斗中协助、移动时发生，原因在公共读条/移动逻辑，不在 REST_MANA/RANGED 参数。战斗 15 场 ≥15，样本可用，但指标无需调参。
- 指导核对：directives（09:15）与 advice.json 对本角色的要求（RANGED_MIN/MAX 不动、复活后原地等血蓝满、队友 80 码内再跟、战士未进战斗不远程拉怪）本窗口未见违反。g1 未见 40 码外开怪；g2 未见 >400 码追队卡住；g3、g9 本窗口无复活后追队或尸体被围事件；g5 无「缺技能」条目。
- 应用的 guidelines：g1、g2、g3、g5、g9。无与任务说明冲突的 guideline。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本窗口无新增问题，report.json 不追加。memory.md 未改。

## 2026-11-21 09:43（本地 UTC+8，窗口 09:33–09:43）
- 观察（kpi 09:40 生成，之后的死亡以 deaths.jsonl 为准）：09:40 时 15m 22 场、0 死、承伤 120、xp/h 2224、dps_est 9.9、cast_fails 0.32/场（Frostbolt 打断 5、Fireball invalid target 1）；60m 52 场、0 死、xp/h 1506、修理 371 铜（既往记录）。
- 真实死亡 1 次：09:42:57 被 Dust Devil（高级/稀有）击杀，位置 (-10608, 1420)，Westfall，lv13。hp 从 80 降到 0 用时约 27 秒。死亡前一分钟：战士 Linyeshtwo 09:42:26 先倒；09:41:57 起四人的日志反复写「Linyeshfive 在被 Dust Devil 打，不协助」，队长 09:42:31、09:42:51 喊撤并停手跟撤。
- 日志缺口：09:42:32 冰霜新星冻住 Dust Devil 之后到 09:42:57 死亡，[a5] 无任何动作日志，无法判断法师是在打、在脱离，还是处于撤退判定里未动作。
- 误报核对：09:43:00 之后的「死亡 —— 释放灵魂」对应本次真实死亡，已记录。
- 判断：不改参数。死因是小队撤退判定把落单的法师留在精英怪旁边，属公共撤退/协助逻辑（core），不是 RANGED_MIN/MAX、REST_MANA 的问题。战斗 ≥15 场，但这一次样本是配合问题。
- 指导核对：directives（09:15）与 advice.json 的要求（RANGED 不动、复活后原地等血蓝满、队友 80 码内再跟、战士未进战斗不远程拉怪）本窗口未见违反。Linyeshtwo 死后法师没有追灵魂，未触发复活后追队问题。
- 应用的 guidelines：g1（未见 40 码外开怪，09:31 的 Polymorph 与近身冰霜新星都在近距离）、g2（unreachable 0，无 >400 码追队）、g3（死亡发生在战斗撤退中，不是复活后追队，不触发）、g5（无缺技能条目）。directives 中引用的 g9 在 guidelines.md 中不存在，以 directives 原文为准，本次未据此行动，已在 memory 记下。
- 改动：无。bot/roles/Linyeshfive.py 未改，未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 追加 1 条（scope core，severity mid，撤退判定留落单法师、[a5] 缺动作日志）。

## 2026-11-21 09:53（本地 UTC+8，窗口 09:43–09:53）
- 观察（kpi 09:50 生成，之后的 09:51 事件以 run.log 为准）：15m 15 场、2 死（09:42:57 Dust Devil、09:48:19 围攻，均已在 09:43 或本条上报）、承伤 381、xp/h 2040、dps_est 4.7、cast_fails 1（0.07/场，打断）。60m 60 场、2 死、承伤 566、xp/h 1790、cast_fails 0.25/场（打断 7、invalid target 4、code 141 两次），均低于 0.5 阈值。当前 Westfall，09:50:44 灵魂医者复活，hp 71%。
- 日志（run.log [a5]，09:43–09:52）：
  - 09:43:44 尸体处复活，09:44:04 三次施法失败（code 141）后「evt: you died」，09:44:05 已规划追队长（离 211 码）。
  - 09:46:33–09:46:42 协助 Linyeshone 攻击 Fleshripper。
  - 09:47:35「[分头打怪] 自己去打 Goretusk（lv15，38 码）」，09:47:40–09:48:06 对 Fleshripper、Defias Smuggler 施放三次 Polymorph。
  - 09:48:19 倒地，被 Defias Trapper、Goretusk、Defias Smuggler 围攻（deaths.jsonl 已记录）。等待复活术期间 09:49:40–09:50:12 出现「赶路时被攻击，停下来战斗」。
  - 09:50:36 释放灵魂，尸体 100 码内有 3 个近期死亡点，去灵魂医者复活（按上轮指导，未在尸体旁复活）。09:50:44 复活，hp 71%，复活虚弱期未开怪。
  - 09:51:00「evt: you died」，同秒 Linen Bandage 返回 CASTER_DEAD，服务器认为已死，但无释放灵魂日志、无 deaths.jsonl 记录。09:51:01 起 buff 正常，状态不明。
- 消费：窗口内无新修理。kpi 的 ledger 只有拾取和其他收入。
- 判断：参数不改。两次死亡都发生在分头打怪（brain.py `_split_tick`，公共代码）和围攻/复活链上，不是 RANGED_MIN/MAX、REST_MANA 能解决的问题。cast_fails 远低于 0.5 阈值。
- 指导核对：directives（09:15）要求的「RANGED 不动、冰霜新星后撤到队友身边」在 09:47:28 的后撤只有 15 码，未回到队友身边，之后转入分头打怪。这是公共逻辑与指导的冲突，已在 report 中写明，不改代码。09:50 尸体点处理符合「复活后先看尸体附近有没有 Dust Devil/敌对怪再起身」。
- 应用的 guidelines：g1（09:47 距离 38 码，未在战士 40 码外拉怪；战士已于 09:42 死亡，g1 不再适用）、g2（离队长最远约 227 码，未超过 400 码阈值）、g3（09:50 复活后未追队，改去灵魂医者，未触发）、g5（无「缺技能」条目）。guidelines.md 中没有 g8、g9，directives 引用的 g9 不在 guidelines.md 中，本次未据此行动，以 directives 原文为准。与任务说明无冲突。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 追加 2 条 core：mid（分头打怪在多怪营地触发）、low（09:51:00 死亡状态与统计不一致）。

## 2026-11-21 10:03（本地 UTC+8，窗口 09:53–10:03）
- 观察（kpi 10:00 生成）：15m 9 场、1 死（09:48:19 围攻，已报）、承伤 147、xp/h 624、dps_est 5.5、cast_fails 1（0.17/场）。60m 57 场、2 死（09:42:57 Dust Devil、09:48:19 围攻，均已报）、承伤 566、xp/h 1697、cast_fails 16（0.28/场，Frostbolt 打断 7、Frostbolt bad_target 3、Fireball/Fire Blast invalid target 3）。均低于 0.5 阈值。当前 Westfall，hp 100%，存活。
- 日志（run.log [a5]，09:53–10:03）：无新死亡，deaths.jsonl 最后一条为 09:48:19。09:58:39–09:59:25 连续 10 次 502，09:59:30 重新进入角色，09:59:33 血量 100%、等待 0 秒（g8 相关，已于 08:13 报 core mid，不重复）。10:00:44 Frostbolt invalid target（P150，不补报）。10:02:50 施法预检把 Arcane Intellect、Frost Armor 标为「已死亡」，角色实际存活，新报 core low。
- 判断：参数不改。窗口内无死亡，cast_fails 与承伤在可接受范围，战斗 ≥15 场但无参数问题。
- 指导核对：directives（09:45）要求的「冰霜新星后撤到队友身边」在 09:53 之后的日志仍是固定 15 码后撤（09:57 之后未见冰霜新星记录，本窗口样本不足），已在 09:53 的 report 中写明，不重复上报。「复活后先看尸体附近有没有 Dust Devil」在 09:50 已执行。RANGED_MIN/MAX 不动，未违反。
- 应用的 guidelines：g1（未见 40 码外开怪）、g2（离队长最远约 227 码，未到 400 码阈值）、g3（09:50 复活后未追队，改去灵魂医者，未触发）、g5（无「缺技能」条目）。guidelines.md 中无 g8、g9 条目，directives 引用的 g6、g7、g8、g9 以 directives 原文为准，本次未据此行动。与任务说明无冲突。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 追加 1 条 core low（502 重进后预检误标「已死亡」）。

## 2026-11-21 10:13（本地 UTC+8，窗口 10:03–10:13）
- 观察（kpi 10:10 生成）：15m 9 场、1 死（10:08:40 Dust Devil + Coyote 围攻）、承伤 308、xp/h 4656、dps_est 7.1、cast_fails 3（0.33/场）。60m 55 场、3 死（09:42:57、09:48:19、10:08:40）、承伤 853、xp/h 2503、cast_fails 14（0.25/场，打断 8、invalid target 4、code 141 两次），均低于 0.5 阈值。当前 Westfall，10:09:33 灵魂医者复活，10:12 修理完成（花 593 铜），hp 100%。
- 日志（run.log [a5]，10:03–10:13）：10:07:01「分头打怪」去打 Young Goretusk（42 码），10:08:12「分头打怪」去打 Coyote（45 码）；10:08:22 Frost Nova 冻住 Dust Devil 后只撤 15 码；10:08:40 被 Dust Devil、Coyote 围攻死亡（战士 65 码、队长 71 码）。10:09:25 释放灵魂，10:09:29 按 P176 不在尸体旁复活，去灵魂医者（符合 directives）。10:09:49「evt: you died」之后无释放灵魂日志、无 deaths.jsonl 记录，buff 正常（10:09:50 起），判为误报。10:12 起「看不到队长的集火目标」为 P74，不重复上报。
- 判断：参数不改。死亡发生在分头打怪（brain.py `_split_tick`，公共代码），不是 RANGED_MIN/MAX 或 REST_MANA 能解决的问题。同一机制 25 分钟内导致 2 次死亡（09:48:19、10:08:40）。
- 指导核对：directives（09:45）要求「Dust Devil 出现时等落单的人汇合再停」「冰霜新星冻住后要继续后撤到队友身边」「复活后先看尸体附近有没有 Dust Devil」。10:08 违反第一条，分头打怪在 Dust Devil 游荡时仍然执行；第二条仍是固定 15 码后撤；第三条（10:09 去灵魂医者）已执行。
- 应用的 guidelines：g1（10:08 法师离战士约 65 码、独自开怪，违反「不在离战士 40 码以外输出或拉怪」，已报 core high）；g2（离队长最远未超过 400 码，未触发）；g3（10:09 复活后未追队，去灵魂医者，未触发）；g5（无「缺技能」条目）。guidelines.md 中没有 g6、g8、g9，directives 中引用它们，以 directives 原文为准，本次未据此行动。与任务说明无冲突。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，py_compile 通过，未重启任何进程。
- 上报：report.json 追加 1 条 core high（分头打怪在 Dust Devil 游荡期间派法师单独开怪，附 10:07–10:08 日志与死亡坐标，共 2 次同机制死亡）。

## 2026-11-21 10:23（本地 UTC+8，窗口 10:13–10:23）
- 观察（kpi 10:20 生成）：15m 7 场、1 死（10:08:40 Dust Devil + Coyote 围攻，已报）、承伤 278、xp/h 676、dps_est 7.3、cast_fails 1（0.14/场，Fireball invalid target）。60m 47 场、3 死（09:42:57、09:48:19、10:08:40，均已报）、承伤 764、xp/h 2203、cast_fails 12（0.26/场，Frostbolt 打断 7、invalid target 4、Fireball 打断 1），均低于 0.5 阈值。ledger 60m：收入 569 铜，支出 593 铜（10:12:24 修理）。当前 Westfall，hp 100%，存活。
- 日志（run.log [a5]，10:13–10:23）：无新死亡，deaths.jsonl 本角色最后一条为 10:08:40。10:09:49「evt: you died」无释放灵魂日志、无 deaths.jsonl 记录，之后 buff 正常，判为误报。10:10–10:21 多次「看不到队长的集火目标，先回队长身边」，属 P74，已报，不重复。10:18:26 Fireball、10:21:02 Frostbolt 为「目标已不在视野」的 invalid target，只计数。10:22:19 拾取 13 码外失败（too far to loot），公共小问题，不补报。10:23:18「分头打怪」去打 Young Goretusk，距离 37 码。
- 判断：参数不改。窗口内无死亡，cast_fails 0.14/场，承伤与 xp 在正常范围，无参数问题。修理 593 铜超过 60 分钟收入 569 铜，根源是 10:08 分头打怪导致的死亡，已在 10:13 的 core high 上报覆盖，这里补一条 ledger 记录。
- 指导核对：directives（10:20）要求的「RANGED_MIN/MAX 不动」未违反。「Dust Devil 在场时不单独去 40 码外打怪」：10:23 那次开怪距离 37 码，符合；日志没记 Dust Devil 是否在场，继续观察。「冰霜新星冻住后后撤到队友身边」：本窗口无冰霜新星记录，样本不足。
- 应用的 guidelines：g1（10:23 开怪 37 码，未见 40 码外开怪；战士距离日志未记，未能逐条核对）、g2（kpi unreachable 0，无离队长 >400 码记录，未触发）、g3（10:09 复活后未追队，改去灵魂医者，未触发）、g5（窗口内无「缺技能」条目，未触发）。眼下规则（g2/g3/g5）条目没有写入时间戳；按其内容指向的事件时间，已超过 2 小时，视为过期参考，本窗口均未触发。directives 引用的 g6、g7、g8、g9 不在 guidelines.md 中，以 directives 原文为准，本次未据此行动。与任务说明无冲突。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 追加 1 条 core low（60 分钟修理费 593 铜高于收入 569 铜，根源为分头打怪死亡，见 10:13 的上报）。

## 2026-11-21 10:33（本地 UTC+8，窗口 10:23–10:33）
- 观察（kpi 10:30 生成）：15m 9 场、0 死、承伤 25、xp/h 600、dps_est 8.1、cast_fails 5（0.56/场，Fireball/Frostbolt/Fire Blast invalid target 各 1，Frostbolt 打断 1，Polymorph cooldown 1）。60m 42 场、3 死（均为 10:08 之前，已报）、承伤 767、xp/h 2104、cast_fails 11（0.26/场）。ledger 60m：收入 549 铜，支出 593 铜（10:12 修理）。当前 Westfall，hp 100%，存活。
- 日志（run.log [a5]，10:23–10:33）：10:23:18「分头打怪」自己去打 Young Goretusk（37 码）；10:23:39 Frostbolt 被 Young Goretusk 近身打断（读条诊断：攻击者血量 100→90）；10:24:12 起 Dust Devil 出现，队长 10:24:16 喊撤，我停手跟撤；10:24:52 冰霜新星冻住 Young Fleshripper 后固定后撤 15 码；10:24:36 战士 Linyeshtwo 被 Dust Devil 击杀（不是本角色死亡）。10:25 起「10 分钟内出现过高级/稀有怪打人，暂不分头」，之后 10:27、10:29、10:31、10:33 均保持留在队长身边，分头已被禁用。10:30 后协助攻击 Young Fleshripper / Coyote，无死亡。deaths.jsonl 本角色最后一条为 10:08:40。
- 判断：参数不改。窗口内本角色无死亡。15m 施法失败 0.56/场 高于 0.5，但战斗 9 场 < 15 场，按 g2 的门槛（战斗≥15 场且仍 >0.5）不触发，也没有移动中施法的证据（失败原因多为目标离开视野和打断）。Frostbolt 打断 1 次发生在近身被攻击时，属站位问题，样本少不调参。RANGED_MIN/MAX 与 REST_MANA 仍保持默认。
- 指导核对（directives 10:20）：「RANGED_MIN/MAX 不动」遵守；「Dust Devil 在场时不单独去 40 码外打怪」：10:23:18 的单独开怪距离 37 码，当时日志未记录 Dust Devil 在场，Dust Devil 在 10:24:12 才出现，因此记为未能确认，但 10:25 起已禁用分头，未再违反；「冰霜新星冻住后继续后撤到队友身边」：10:24:52 仍是固定 15 码后撤（brain.py 公共逻辑，已在 10:13 的 core high 中上报，不重复上报）。
- 应用的 guidelines：g1（10:23 开怪 37 码，战士距离日志未记，未能逐条核对）、g2（kpi unreachable 0，无离队长 >400 码记录，未触发；施法失败率门槛未满足）、g3（无复活后追队记录，未触发）、g5（窗口内无「缺技能」条目，未触发）。眼下规则 g2/g3/g5 无时间戳，按其指向的事件已超过 2 小时，视为过期参考。directives 引用的 g6、g7、g8、g9 不在 guidelines.md 中，以 directives 原文为准，本次未据此行动。与任务说明无冲突。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本窗口无新问题，report.json 未追加（分头打怪、冰霜新星后撤、修理超收入均已有上报）。

## 2026-11-21 10:43（本地 UTC+8，窗口 10:33–10:43）
- 观察到的数据：kpi 近 15 分钟 0 死、13 场、承伤 38、cast_fails 4（Frostbolt 被打断 2、Polymorph 冷却 1、Fire Blast 无效目标 1）。近 60 分钟 3 死（均为 Dust Devil 相关，已在 report 中上报）、39 场、dps_est 6.2、承伤 707、cast_fails 11（被打断 4、无效目标 4、冷却 1）。修理 593 铜高于收入 548 铜，已在 report 中上报。
- 判断：
  - 近 15 分钟无死亡，施法失败主要是被打断（配合/站位问题）和无效目标（已在 report 中上报 3 条，属 brain.py 公共逻辑），都不是参数能解决的问题。
  - 指导核对（directives 10:20）：「Dust Devil 出现后 10 分钟内不分头打怪」遵守，10:25 起已禁用分头，窗口内未再单独开怪；「复活后尸体 100 码内 5 分钟已有 ≥2 条死亡就去灵魂医者」：10:27–10:30 复活后走灵魂医者和中点汇合，有效。
  - 10:27:58 与 10:30:07 的「离队长 337/309 码，全队往中点汇合，原地等」：距离未超过 400 码，中点路线因密集怪被判不安全，队长也未硬接，没有死亡，g2、g3 不满足触发条件。
  - 10:32:25「缺技能 Demoralizing Shout、Revenge，训练师在 1505 码外」：仍在 Westfall 转场途中，按 g5 不需上报，未到铁炉堡/暴风城 30 分钟，不触发。
- 应用的 guidelines：g1（复活后按规则先回满血蓝再跟队，10:33 之后未见追队死亡；开怪距离日志未逐条记录，未能逐条核对）；g2、g3、g5 按上面判断均未触发，未据此行动。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本窗口无新问题，report.json 未追加（分头、无效目标、修理超收入均已有上报）。
- 指导冲突：无。directives 引用的 g6–g9 不在 guidelines.md 中，以 directives 原文为准，本次未据此行动。

## 2026-11-21 10:53（本地 UTC+8，窗口 10:43–10:53）
- 观察到的数据（kpi 10:50 生成）：近 15 分钟 19 场、0 死、承伤 131、dps_est 7.4、xp/h 1680、cast_fails 7（0.37/场：Frostbolt 被打断 3、Fireball 被打断 2、Fire Blast 无效目标 1、Frostbolt 无效目标 1）。近 60 分钟 45 场、1 死（10:08:40，已上报）、承伤 481、xp/h 1954、cast_fails 16（0.36/场）。ledger 近 60 分钟：收入 2420 铜（含 10:50 卖物品 1852 铜），支出 593 铜（10:12 修理）。
- 日志（run.log [a5]，10:43–10:53）：窗口内无死亡，无「释放灵魂」和 deaths.jsonl 新记录。10:45:51 自己去打 Young Goretusk（7 码）；10:46:59 拾取并装备 Spellbinder Boots；10:47 连续 Polymorph 控制 Defias Smuggler。
- 判断：参数不改。近 15 分钟无死亡；施法失败 0.37/场，低于 g2 的 0.5 门槛；失败主要是打断和无效目标，属站位和公共代码问题，已有上报。RANGED_MIN/MAX、REST_MANA 保持默认。
- 指导核对（directives 10:45）：「RANGED_MIN/MAX 不动」遵守。「Dust Devil 在场时留在战士 40 码内」：窗口内日志无 Dust Devil 记录（最后一次 10:24:12），未触发。「Dust Devil 出现后 10 分钟内留在队长身边」：10:24 的高级怪命中已过 10 分钟，10:39:29 与 10:45:51 的分头开怪在窗口外。
- 应用的 guidelines：g1（开怪前等战士拿仇恨、不在 40 码外开怪）：日志未记录战士距离和仇恨时间，无法逐条核对；两次分头开怪记录的是己方到目标的距离（17 码、7 码），未见 40 码外开怪。g2：近 15 分钟施法失败 0.37/场，无 unreachable，未触发。g3：10:09 复活后未追队，改在队长身边，未触发。g5：窗口内无「缺技能」条目，未触发。
- 指导冲突：无。directives 引用的 g6–g9 不在 guidelines.md 中，以 directives 原文为准，本次未据此行动。
- 改动：无。bot/roles/Linyeshfive.py 未改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：本窗口无新问题，report.json 未追加。

## 2026-11-21 11:03（本地 UTC+8，窗口 10:53–11:03）
- 观察到的数据：deaths.jsonl 新增 2 条。11:02:07 在 (-10362.6,1151.0) 被 Dust Devil、Young Goretusk 围攻致死（释放灵魂 11:02:08）；11:03:16 在 (-10475.3,1274.4) 被 Defias Smuggler、Defias Trapper 围死。两次都在 Westfall。kpi.json 生成于 03:00 UTC（11:00 本地），未包含 11:03 的死亡。
- 日志（run.log [a5]）：
  - 11:00:07–11:00:41 赶路时看到队友（Linyeshone）战斗，停下来协助攻击 Young Goretusk，期间离队友约 85–93 码（11:02:07 快照：Linyeshone 93、Linyeshthree 88、Linyeshfour 85、Linyeshtwo 93 码）。
  - 10:59:09 与 11:01:10 两次写「10 分钟内出现过高级/稀有怪打人，暂不分头，留在队长身边」，但 11:01:24、11:01:51 仍在 Dust Devil 身边用冰霜新星「近身」，离队友约 90 码。
  - 11:02:12 尸体够不到，去灵魂医者 (-10559,1207) 复活；11:02:17 复活，71%。
  - 11:02:33「离队长 257 码，规划路线追上队长（预计 47 秒，11:03:20 到）」；11:02:34 nav「绕行避开怪群（危险度 2 → 0，路程 276 → 280 码）」。
  - 11:03:08「赶路时被攻击，停下来战斗」；11:03:10「落单被 3 只怪围，离队长 176 码，先往队长那边退」；11:03:16 死亡。
  - 11:02:32 起的施法失败行（Frost Nova、Fire Blast 的 code 19 CASTER_DEAD）是死亡后延迟到达的事件，不是复活后的开怪。
- 判断：
  - 第二次死亡符合 g3 的情形（复活后追队长途中被围死）。directives（10:45，「A」组）已写明「复活后先在原地等队长接，不自己追队」，本次没有遵守，原因在追队路线的规划，不在本角色参数。
  - 11:00–11:01 的「协助」和「近身」没有检查与队长的距离，与 10:55、10:59 的留队规则冲突。这是公共协助逻辑的问题，不是参数问题。
  - 样本少，DPS、承伤是估算值，不据此调参。RANGED_MIN/MAX（20/28）、REST_MANA（40）保持不变。
- 应用的 guidelines：
  - g3：命中，已报 core high，附汇合那一行、起点 (-10559,1207)、死亡坐标 (-10475.3,1274.4)，不改 RANGED、REST_MANA。
  - g2：未触发，窗口内没有「爬很陡的山坡」和 unreachable。
  - g5：未触发，窗口内没有「缺技能」记录（grep 无结果）。
  - g1：开怪前的仇恨等待在日志里无法逐条核对，未据此行动。
- 指导冲突：无。directives 中引用的 g6–g9 不在 guidelines.md 中，以 directives 原文为准；本次只据 10:45 directives 的「复活后原地等队长接」和「Dust Devil 在场时留在队长身边」做核对。
- 改动：无。bot/roles/Linyeshfive.py 未修改（未建 versions 副本，未运行 py_compile），未重启任何进程。
- 上报：report.json 追加 2 条 scope=core（追队路线被围死 high；协助/近身不检查队长距离 mid）。

## 2026-11-21 11:10（本地 UTC+8，窗口 11:03–11:10）
- 观察到的数据：deaths.jsonl 最新一条是 11:03:16（Defias 围攻，已报）。11:04:36 的 evt: you died 无「释放灵魂」日志、无 deaths.jsonl 记录，判为误报。kpi 15 分钟窗口的 2 死都是 11:02、11:03 那两次。近 15 分钟 13 场、承伤 329、dps_est 5.9、cast_fails 5（0.38/场，低于 0.5）。Lv13，Westfall，约 60 万铜，背包 43/64。
- 日志（run.log [a5]，11:04–11:10）：
  - 11:04:22 在尸体处复活，11:04:38 P158：离队长 133 码、路线经过 3 只怪，选择「不单人追，原地等队长来接」，但日志写「已等 0 秒，满 240 秒照样追」。11:05:19 已在「离队长 126 码，规划路线追上队长」，等待未满 240 秒。之后 11:05–11:10 没有死亡。
  - 11:07–11:10 多次「赶路时看到身边的队友在战斗，停下来协助」（协助 Linyeshone、Linyeshtwo、Linyeshthree、Linyeshfour），与 11:03 已报的 core mid 相同，未重复上报。
  - 11:10:19 同一秒内 Fireball 打断 2 次、Frostbolt 打断 2 次，且 Frostbolt 的读条诊断写「self_cast cast {spell 118}@1.9s」，攻击者为空。怀疑是读条未结束时又发出了新施法，需要查公共施法逻辑。
- 判断：
  - 参数不改。近 15 分钟的死亡都在复活后追队、协助和近身的路线（core，已上报），不是 REST_MANA 或 RANGED 能解决的。施法失败 0.38/场 低于 g2 的 0.5 门槛，窗口内没有移动中施法的证据。
  - 11:10:19 的 self_cast 是新证据，单次出现，报 core low，不据此改角色文件。
- 指导核对（directives 10:45）：「RANGED_MIN/MAX 不动」遵守。「Dust Devil 在场时留在战士 40 码内」：窗口内日志无 Dust Devil 在场的开怪记录，未能逐条核对，但没有 40 码外单独开怪。「复活后原地等队长接」：11:04 复活后 P158 启动等待，未满 240 秒就追（见上），已并入 11:03 的 core high，不另报。
- 应用的 guidelines：g1（开怪前等战士拿仇恨、不在 40 码外输出；窗口内战士距离未在日志中记录，未能逐条核对，无明确违反）；g2（近 15 分钟 unreachable 0，无离队长超过 400 码且 10 分钟没追近的记录，未触发）；g3（11:02–11:03 的复活后追队死亡已在 11:03 报过；本窗口 11:04 复活后按 P158 等待，之后未死，不重复上报）；g5（窗口内 Linyeshfive 没有「缺技能」记录，grep 只有其他角色的条目，未触发）。
- 指导冲突：无。directives 引用的 g6–g9 不在 guidelines.md 中，以 directives 原文为准，本次未据此行动。
- 改动：无。bot/roles/Linyeshfive.py 未修改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 末尾追加 1 条 scope=core、severity=low（施法读条期间重复发施法，附 11:10:19 证据）。
- 本轮应用的 guidelines：g1、g2、g3、g5（均未触发或仅核对，无行动）。

## 2026-11-21 11:23（本地 UTC+8，窗口 11:10–11:23）
- 观察到的数据：deaths.jsonl 新增 2 条真死：11:03:16（已报）、11:21:06（Dust Devil 击杀，离战士 70 码，坐标 (-10410.4,1109.2)）。11:22:47 的「evt: you died」无 deaths.jsonl 记录、无「释放灵魂」日志，判为误报，不计死亡。kpi.json（生成于 11:20）：近 15 分钟 20 场、0 死、dps_est 9.3、cast_fails 0.4/场（Frostbolt interrupted 4、invalid target 2、Fireball invalid target 1），低于 g2 的 0.5 门槛。Lv13，Westfall，约 60 万铜，背包 43/64。
- 日志（run.log [a5] 11:10–11:22）：
  - 11:15–11:18 多次「赶路时看到身边的队友在战斗，停下来协助」，11:19:55「协助 Linyeshone：离我 58 码，赶过去」。与 11:03 已报的 core mid 同类，本轮不重复上报。
  - 11:19:03「[分头打怪] 自己去打 Young Goretusk（lv13，43 码）」：分头打怪在 Dust Devil 活跃期（10 分钟内有高级怪打人）出现，已有 core high 报告（brain.py _split_tick）。本轮不重复。
  - 11:20:36、11:21:02「[近身] 冰霜新星冻住 Dust Devil，后撤 15 码」，11:21:06 被 Dust Devil 击杀；死亡时离战士 70 码，离其他队友 70–87 码。
  - 11:21:07 倒地，等 75 秒不释放灵魂；11:22:22 释放灵魂；11:22:26「尸体够不到（高度差 13），去墓地灵魂医者处复活 (-10559,1207)」；11:22:31 复活，hp 71%，日志写「复活虚弱 3 分钟，期间不开怪」。
  - 11:22:51「离队长 160 码，规划路线追上队长（预计 29 秒，11:23:20 到）」。复活虚弱期间已规划追队，违反 directives（11:15）「复活虚弱期间不追队，原地等」「离队长 >150 码不自己追队」。
- 判断：
  - 参数不改。REST_MANA=40、RANGED 20–28 与近身死亡无关；directives 也明确「RANGED_MIN/MAX 不动」。
  - 死因一是 Dust Devil 近身时法师站在队伍外侧（离战士 70 码）；二是复活后立即追队。两者都在公共近身、追队逻辑，不在角色文件。
  - 11:22:51 的追队尚未导致死亡，但正是 g3 同类路径；按 g3 报 core high，附起点（灵魂医者 (-10559,1207)）、死亡坐标 (-10410.4,1109.2)、追队那一行。
- 应用的 guidelines：
  - g1：11:21 死亡时离战士 70 码、且 Dust Devil 在场，违反「不在离战士 40 码以外输出」。原因是近身后撤逻辑，不是输出距离参数，已在 memory 记下。复活后是否先回满血蓝，日志只写 hp 71% 与 11:22:34 的绷带，未见蓝量数据，无法核对，不据此行动。
  - g2：未触发。窗口内无「爬很陡的山坡」「unreachable」记录，离队长最远 160 码。
  - g3：触发。已报 core high（2026-11-21 11:22），不改 RANGED、REST_MANA。
  - g5：未触发。日志 11:10–11:22 没有 Linyeshfive 的「缺技能」记录（缺技能记录只属于 Linyeshtwo、Linyeshone 等其他角色）。
- 指导冲突：无。directives 中引用的 g6–g9 不在 guidelines.md 中，以 directives 原文为准。
- 改动：无。bot/roles/Linyeshfive.py 未修改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 末尾追加 1 条 scope=core、severity=high（复活虚弱期追队长）。

## 2026-11-21 11:33（本地 UTC+8，窗口 11:23–11:33）
- 观察到的数据：kpi.json（生成于 11:30）近 15 分钟 11 场、1 死（11:21:06 Dust Devil，已报）、dps_est 7.1、承伤 326、cast_fails 3（0.27/场，低于 g2 的 0.5）；近 60 分钟 56 场、3 死（均已报）、dps_est 7.2、承伤 803、cast_fails 0.34/场（Frostbolt interrupted 10、invalid target 3，Fire Blast invalid target 2）。11:24:01 修理 512 铜；近 60 分钟收入 1953 铜（卖物品 1852）。Lv13，Westfall，约 60 万铜，背包 43/64。api 188/分，look 85、status 48，有偏高的查询量，但动作不断，未判为空转。
- 日志（run.log [a5] 11:23–11:33）：
  - 11:22:47 的「evt: you died」无 deaths.jsonl 记录、无「释放灵魂」日志，判为误报，不计死亡。
  - 11:22:51 规划追队长（离队长 160 码）这一行已在 11:22 的 core high 报告中，本窗口未再出现复活后追队的死亡。
  - 11:24–11:30 日志反复写「10 分钟内出现过高级/稀有怪打人，暂不分头，留在队长身边」，但 11:31:30 仍写「[分头打怪] 自己去打 Goretusk（lv15，31 码）」，11:32:21 又「自己去打 Goretusk（lv14，44 码）」。11:31 距上一次 Dust Devil 打人不到 10 分钟，分头条件没有拦住。
  - 11:31:30 Frostbolt 两次被打断，其中一次 hit 攻击者 Dust Devil(1.5)，血量 62→52。
  - 11:19:03 同样在 Dust Devil 活跃期「自己去打 Young Goretusk（43 码）」，协助 Linyeshtwo 时也在 11:19:57 攻击 Young Goretusk。
  - 11:17:35 Frostbolt 被打断：self_cast（spell 118，1.9s），原因标为 moved（位置变了 1.1 码），与 11:10:19 同一 spell id 的读条诊断同类。
- 判断：
  - 参数不改。死亡已全部在 report 中（11:02、11:03、11:21 为追队、近身或分头的公共逻辑），与 REST_MANA/RANGED 无关。directives（11:15）也明确 RANGED_MIN/MAX 不动。
  - 11:31 分头打怪与日志里的「暂不分头」矛盾，说明 brain.py _split_tick 的 10 分钟高级怪门槛没有生效。这与 10:13 已报的 core high 为同一根因，补充证据，不重复上报。
  - 11:31:30 的 31–44 码距离超过本角色 RANGED_MAX=28，但分头是公共逻辑决定的，不是本文件能改的。战士与本角色的距离在日志中没有记录，无法核对 g1 的 40 码条件。
  - 11:17 的 self_cast 打断原因是 moved，不是攻击者为空且血量不变的情形，g6 不完全适用；本次只写 journal，不新报（11:10 的 core low 已覆盖同一 spell id 的 self_cast 问题）。
  - 样本：近 15 分钟 11 场，不足以据 dps/承伤调参。
- 应用的 guidelines：
  - g1：11:31 分头打怪的距离（31–44 码）与日志的战士距离无法核对，未据此行动。复活后是否先回满血蓝，日志只有 11:22:31 的 hp 71%，无蓝量记录。
  - g2：未触发。窗口内 unreachable 0，离队长最远 160 码，且已追回。
  - g3：窗口内无复活后追队死亡，11:22 的 core high 已覆盖，不重复上报。
  - g5：未触发。日志中没有 Linyeshfive 的「缺技能」记录。
  - g6：11:17:35 的 self_cast 打断按 moved 归因，只写 journal（见上）。
- 指导核对（directives 11:15）：「RANGED_MIN/MAX 不动」遵守；「Dust Devil 在场时留在战士 40 码内」无法逐条核对战士距离，11:31 分头距离可能违反，已在上面说明；「复活虚弱期间不追队」在 11:22 已报。directives 中引用的 g6–g9 在 guidelines.md 中仍不存在（g6 与 g7/g8/g9 的编号没有对上），以 directives 原文为准。
- 改动：无。bot/roles/Linyeshfive.py 未修改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 本轮未追加。原因：分头条件失效已在 10:13 的 core high（brain.py _split_tick）中报告，本轮只是补证据；其余事项均已在 11:03、11:10、11:22 上报。

## 2026-11-21 11:43（本地 UTC+8，窗口 11:33–11:43）
- 观察到的数据：kpi.json（生成于 11:40）近 15 分钟 10 场、0 死、承伤 73、dps_est 6.5、cast_fails 4（0.36/场，低于 g2 的 0.5）；近 60 分钟 54 场、3 死（均已报）、承伤 838、cast_fails 0.36/场。修理 512 铜（11:24），收入 1955 铜。Lv13，Westfall，约 60 万铜。
- 日志（run.log [a5] 11:33–11:43）：
  - 11:34:20、11:43:38 多次「[分头打怪] 自己去打 Harvest Golem / Harvest Watcher（30–44 码）」，而 11:31 之后日志仍写「10 分钟内出现过高级/稀有怪打人，暂不分头」。这与 10:13 和 11:31 已报的 core high（brain.py _split_tick）是同一根因，本轮只补证据，不重复上报。
  - 11:38:25 Linen Bandage 两次 interrupted；11:40:19 Frostbolt 同秒 4 次 interrupted（原因 unknown），疑为日志重复写入，未据此调参。
  - 11:40:20–11:40:21 离队长 129 码规划追队，途中 nav 绕行避开怪群，追队距离远低于 400 码，g2 未触发。
  - 11:22:47 之后无真实死亡（11:22:47 的 evt: you died 无释放灵魂日志、无 deaths.jsonl 记录，判为误报）。
  - 11:43:07 Frostbolt bad_target 单次，未达补报门槛。
- 判断：
  - 参数不改。REST_MANA=40、RANGED 20–28 与本窗口的 cast_fails、承伤无直接关联；无死亡。
  - 分头打怪在 31–44 码开怪，与 g1「不在离战士 40 码以外输出」冲突，但战士距离日志未记录，无法逐条核对，且分头是公共逻辑决定的。本角色文件无法修正，不改。
  - 战斗样本 10 场（近 15 分钟），不足以据 dps 调参。
- 应用的 guidelines：
  - g1：分头 31–44 码开怪无法核对战士距离，未据此行动；复活后回蓝无数据（本窗口无复活）。
  - g2：未触发（追队 129 码，无 unreachable，无爬坡卡点）。
  - g3：未触发（本窗口无复活后追队死亡）。
  - g5：未触发（日志无 Linyeshfive「缺技能」记录）。
  - g6：本窗口无 self_cast 打断，不适用。
- 指导核对（directives 11:15）：「RANGED_MIN/MAX 不动」「REST_MANA 不动」遵守；「Dust Devil 在场时留在队长身边、不单独去 30 码外打怪」本窗口仍有分头 30–44 码开怪，属已报的公共问题。directives 中引用的 g7/g8/g9 在 guidelines.md 中不存在，以 directives 原文为准。
- 改动：无。bot/roles/Linyeshfive.py 未修改（REST_MANA=40，RANGED_MIN=20，RANGED_MAX=28），未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 本轮未追加，理由同上：分头问题已在 10:13、11:31 上报，其余事项无新证据或已在 11:22 上报。

## 2026-11-21 11:53（本地 UTC+8，窗口 11:43–11:53）
- 观察到的数据：kpi.json（生成于 11:50）近 15 分钟 13 级、19 场、0 死、承伤 36、dps_est 7.7、cast_fails 7（0.37/场）。近 60 分钟 53 场、3 死（均已报：11:02、11:03、11:21）、承伤 756、dps_est 6.7、cast_fails 21（0.39/场）。修理 512 铜（11:24，已在 10:13 和 11:22 相关报告中覆盖）。
- 日志（run.log [a5] 11:49–11:53）：Frostbolt 被打断 6 条，多为 unknown 快照，同秒成对出现（同 g6 的重复写入现象，已在 11:10 报过 core low，不重复上报）；11:49:23 Frostbolt invalid target 一次，已自动重选目标；11:50:35「[分头打怪] 自己去打 Harvest Watcher（36 码）」再次出现分头，属 _split_tick 已报问题。
- 判断：
  - 参数不改。REST_MANA=40、RANGED 20–28。memory 中的条件「战斗 ≥10 场且打断仍多则 RANGED_MIN 20→24」满足战斗场数，但本窗口打断多发生在协助队友、分头 30–40 码开怪与目标靠近时，且 unknown 快照无法证明是怪物近身打断；把 RANGED_MIN 上调未必减少打断，且分头问题改参数无效。本轮不调。
  - 死亡全部由 Dust Devil 和 Defias 围攻、分头或追队引起（已报公共问题），与自身参数无直接关系。
  - 指导（directives 11:45）：「Dust Devil 10 秒掉 ≥20% 血时直接朝战士跑，不只冰霜新星后撤 15 码」「复活虚弱期原地等」属于近身/追队逻辑，不是 RANGED/REST 参数，角色文件里只有常量，本次不在此文件实现。本窗口无复活后死亡，也无新的 Dust Devil 追打死亡。
  - 距离：分头 36 码开怪，离战士距离日志未记录，无法核对 g1 的 40 码条件，不据此行动。
- 应用的 guidelines：
  - g1：长期规则。离战士距离无法从日志核对，本窗口无复活，未据此行动。
  - g2：未触发（离队长 ≤ 90 码，无 unreachable、无爬坡卡点）。
  - g3：未触发（本窗口无复活后追队死亡；11:22:47 的 evt: you died 无 deaths.jsonl 记录，已按既有规则判为误报）。
  - g5：未触发（本窗口无「缺技能」记录）。
  - g6：未触发（打断攻击者非空或为 unknown，且本窗口不是 self_cast；同秒成对现象沿用 11:10 已报结论）。
- 指导核对（directives 11:45）：「RANGED_MIN/MAX 不动」「Dust Devil 在场时离开战士 30 码外单独打怪」「复活虚弱原地等」。前两条遵守（参数不动，分头仍是公共逻辑）；第三条本窗口无复活，不适用。
- 改动：无。bot/roles/Linyeshfive.py 未修改（py_compile 通过，未建 versions 副本），未重启任何进程。
- 上报：report.json 本轮未追加，理由：分头、追队、修理与死亡相关问题均已在 10:13、11:03、11:10、11:22、11:31 上报，本窗口无新证据。

## 2026-11-21 12:03（本地 UTC+8，窗口 11:53–12:03；kpi 生成于 12:00）
- 观察到的数据：kpi.json 近 15 分钟 22 场、0 死、承伤 72、dps_est 7.7、cast_fails 13（0.59/场），其中 Frostbolt interrupted 10、invalid target 3。近 60 分钟 61 场、3 死（均为 11:02、11:03、11:21，已全部上报）、承伤 813、xp/h 1335、cast_fails 27（0.44/场）。修理 512 铜（11:24，收入 135 铜）。Lv13，Westfall，约 60 万铜。
- 日志（run.log [a5] 11:49–12:03）：
  - Frostbolt 被打断 9 次，其中同秒成对 5 组，原因都是 unknown 快照（攻击者为空，同一 spell 重复写两条）。
  - 12:00:25 有一次命名攻击者（Coyote 0.9，血量 91→91）；12:02:39 Fleshripper(12.7) 和 12:03:24 Goretusk(1.0) 各一次，攻击者都在 21–27 码的分头开怪距离上。
  - 12:03:07 「[分头打怪] 自己去打 Goretusk（lv14，21 码）」，11:59:43 与 12:02:22 也有分头开怪。分头问题已在 10:13、11:31 上报（core high，brain.py _split_tick），本轮不重复。
  - 12:02:42「看不到队长的集火目标，先回队长身边」，属 21:05 已报的配合问题，不重复。
  - 12:02:20、11:54:47 Frostbolt invalid target 各一次，已按重选目标处理（目标离开视野），不计入 g6。
  - 无死亡，无 unreachable，无掉队，无复活，无 evt: you died 记录（deaths.jsonl 最后一条为 11:21:06）。
- 判断：
  - 参数不改。RANGED_MIN=20、RANGED_MAX=28、REST_MANA=40 不动。
  - 15 分钟窗口 cast_fails 0.59/场超过 0.5，但失败主要是 unknown 快照的打断，并且与分头开怪、协助队友同时发生。11:53 的判断仍成立：把 RANGED_MIN 上调到 24 不能解决分头和协助导致的打断。
  - 样本 22 场，已满足 ≥15 场的条件。如果下轮 60 分钟内打断仍多、且命名攻击者占多数（而不是 unknown），再考虑 RANGED_MIN 20→24。
  - 本窗口没有可归因到本角色参数的死亡，dps/承伤不据此调参。
- 应用的 guidelines：
  - g1：长期规则。离战士距离日志无记录，无法核对 40 码条件，未据此行动。
  - g2：未触发（无 unreachable，离队长最远 90 码以内，无长途卡点）。
  - g3：未触发（本窗口无复活后追队）。
  - g5：未触发（日志无 Linyeshfive「缺技能」记录）。
  - g6：适用于 unknown 快照的同秒成对打断（攻击者为空），只写 journal，不调 RANGED_MIN/MAX、REST_MANA，也不新报（11:10 core low 已覆盖）。12:00:25 与 12:03:24 有命名攻击者，g6 不适用。
- 指导核对（directives 11:45）：「RANGED_MIN/MAX 不动」遵守。「Dust Devil 10 秒掉 ≥20% 血时直接朝战士跑」「复活虚弱期原地等」在本窗口没有触发，不适用。directives 中引用的 g6–g9 在 guidelines.md 中仍不存在，以 directives 原文为准。
- 改动：无。bot/roles/Linyeshfive.py 未修改，未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 本轮未追加。分头、协助打断、追队、Dust Devil 围攻的问题都已在 10:13、11:03、11:21、11:22、11:31 上报，本窗口没有新证据。

## 2026-11-21 12:13（本地 UTC+8，窗口 12:03–12:13；kpi 生成于 12:10）
- 观察到的数据：kpi.json 近 15 分钟 19 场、0 死、承伤 227、dps_est 9.0（样本 18 场，估算）、cast_fails 10（0.56/场），其中 Frostbolt interrupted 5、invalid target 3、bad_target 1，Polymorph cooldown 1。近 60 分钟 62 场、1 死（11:21，Dust Devil 围攻，已上报）、承伤 669、xp/h 1425、cast_fails 29（0.46/场）。Lv13，Westfall，约 60 万铜，背包 47/64。
- 日志（run.log [a5] 12:03–12:11）：Frostbolt 被打断 9 次，其中 unknown 快照的同秒成对 5 组；命名攻击者 3 次（Coyote 0.9 血量 91→91；Fleshripper 12.7 血量 100→100；Goretusk 1.0 血量 86→74），攻击者都在 21–27 码的分头开怪距离上。12:05:12 Fireball 被 Young Fleshripper(2.1) 打断一次。
- 「看不到队长的集火目标，先回队长身边」12:02 至 12:10 在 a2–a5 多人同时出现，属小队集火信息丢失（配合问题），已在 report.json 的旧条目中上报过，本轮不重复。
- 无死亡，无 unreachable，无掉队，无复活，无 self_cast 打断，无缺技能记录（g5 未触发）。
- 判断：
  - 参数不改。REST_MANA=40、RANGED_MIN=20、RANGED_MAX=28 不动。战斗样本 62 场已满足 ≥15 场，但打断仍以 unknown 快照和分头 21–27 码开怪为主，把 RANGED_MIN 上调到 24 不能解决分头和协助导致的打断。memory 中的 RANGED_MIN 20→24 条件（命名攻击者占多数）本窗口仍未满足，不调。
  - 距离：分头 21–27 码开怪，离战士距离日志未记录，无法核对 g1 的 40 码条件，不据此行动。
- 应用的 guidelines：
  - g1：长期规则。离战士距离无法核对，本窗口无复活，未据此行动。
  - g2：未触发（无 unreachable，无爬坡卡点记录）。
  - g3：未触发（本窗口无复活后追队）。
  - g5：未触发（无「缺技能」记录）。
  - g6：适用于 unknown 快照的同秒成对打断（攻击者为空），只写 journal，不调参数，不新报（11:10 core low 已覆盖）。12:00:25、12:02:39、12:03:24 有命名攻击者，g6 不适用。
- 指导核对（directives 11:45）：「RANGED_MIN/MAX 不动」遵守。「Dust Devil 10 秒掉 ≥20% 血时直接朝战士跑」属于近身逻辑，角色文件只有常量，本次无法在此文件实现，不改；本窗口无 Dust Devil 追打，不适用。「复活虚弱期原地等」本窗口无复活，不适用。
- 改动：无。bot/roles/Linyeshfive.py 未修改（py_compile 通过，未建 versions 副本），未重启任何进程。
- 上报：report.json 本轮未追加，理由：分头开怪、协助打断、集火信息丢失均已上报，本窗口无新证据。

## 2026-11-21 12:23（本地 UTC+8，窗口 12:13–12:23；kpi 生成于 12:20）
- 观察到的数据：kpi.json 近 15 分钟 7 场、0 死、cast_fails 2（0.29/场，Frostbolt bad_target 1、invalid target 1）、承伤 119、dps_est 9.4（样本 7 场，估算）、xp/h 544。近 60 分钟 56 场、1 死（11:21，Dust Devil，已上报）、承伤 591、xp/h 1226、cast_fails 27（0.47/场，其中 interrupted 17、invalid target 7、bad_target 2、Polymorph cooldown 1）。修理 512 铜（11:24），收入 177 铜。Lv13，Westfall，约 60 万铜，背包 42/64。
- 日志（run.log [a5] 11:23–12:23）：读条诊断 共 59 条，其中 unknown 快照 42 条、命名攻击者 17 条（同秒成对写两行，属 g6 已知现象）。命名攻击者多为分头开怪或协助时的 Goretusk、Fleshripper、Coyote（12:00:25、12:02:39、12:03:24、12:05:12、12:22:13）。
- 死亡核对：deaths.jsonl 最后一条为 11:21:06，之后无真实死亡。12:20 前后 kpi 与 deaths.jsonl 一致。
- 判断：
  - 参数不改。RANGED_MIN=20、RANGED_MAX=28、REST_MANA=40 不动。
  - memory 中 RANGED_MIN 20→24 的条件是「战斗 ≥10 场，且打断仍多且命名攻击者占多数」。战斗场数满足，但命名攻击者只有 17 条，远少于 unknown 快照的 42 条，条件不成立，不调。
  - 12:13 之后 15 分钟内无死亡、无掉队、无 unreachable、无复活。
- 应用的 guidelines：
  - g1：长期规则。分头开怪距离 4–45 码，离战士距离日志未记录，无法核对 40 码条件，不据此行动。
  - g2：未触发（无 unreachable，无爬坡卡点，离队长最远未超过 400 码）。
  - g3：未触发（本窗口无复活后追队）。
  - g5：未触发（日志无「缺技能」记录）。
  - g6：适用于 12:00:25 之外的 unknown 快照同秒成对打断，只写 journal，不调 RANGED_MIN/MAX、REST_MANA，不新报（11:10 core low 已覆盖）。12:22:13 有命名攻击者 Young Goretusk，g6 不适用。
- 指导核对（directives 11:45）：「RANGED_MIN/MAX 不动」遵守。「Dust Devil 10 秒掉 ≥20% 血时直接朝战士跑」本窗口无 Dust Devil 追打，不适用。「复活虚弱期原地等」本窗口无复活，不适用。
- 改动：无。bot/roles/Linyeshfive.py 未修改，未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 本轮未追加。「看不到队长的集火目标，先回队长身边」12:02–12:21 重复出现，已在 21:05 上报并按 partyA advice 归为 journal 记录；分头开怪和协助打断均为已报的 _split_tick 与协助逻辑问题。本窗口没有新证据。
- 应用的 guidelines 汇总：g1、g2、g3、g5、g6（均未触发或仅记录）。

## 2026-11-21 12:33（本地 UTC+8，窗口 12:23–12:33；kpi 生成于 12:30）
- 观察到的数据：kpi.json 近 15 分钟 12 场、0 死、承伤 36、dps_est 7.2（估算）、xp/h 716、cast_fails 4（0.33/场，全为 Frostbolt interrupted）。近 60 分钟 64 场、0 死、承伤 379、xp/h 1363、cast_fails 30（0.46/场：interrupted 18、invalid target 7、Fireball interrupted 2、bad_target 2、Polymorph cooldown 1）。收入 177 铜，无支出。Lv13，Westfall，背包 46/64。
- 日志（run.log [a5] 12:23–12:33）：施法被打断 约 8 次，其中 Frostbolt unknown 快照 4 次、Frostbolt interrupted 与 Arcane Missiles interrupted 无攻击者名。无 Frostbolt 命名攻击者成对记录。
- 死亡核对：deaths.jsonl 最后一条为 11:21:06，之后无死亡。
- 判断：
  - 参数不改。RANGED_MIN=20、RANGED_MAX=28、REST_MANA=40 不动。RANGED_MIN 20→24 的条件是命名攻击者占多数，本窗口未满足（无命名攻击者记录），不调。
  - 打断多为 unknown 快照，且 12:18、12:20 已有 P188 闸门（目标低血量或队友在打时不起读条），本窗口未见新的失败模式。
- 应用的 guidelines：
  - g1：长期规则。本窗口无掉队或拉怪记录，不据此行动。
  - g2：未触发（无 unreachable，无爬坡卡点记录）。
  - g3：未触发（本窗口无复活后追队）。
  - g5：未触发（日志无「缺技能」记录）。
  - g6：适用于 12:26:25、12:28:05、12:28:32 的 unknown 快照打断，只写 journal，不调 RANGED_MIN/MAX、REST_MANA，不新报（Frostbolt 已在 11:10 报 core）。
- 指导核对（directives 12:15）：「RANGED_MIN/MAX 不动」遵守。「Dust Devil 10 秒掉 ≥20% 血直接朝战士跑」本窗口无 Dust Devil 追打，不适用。「复活虚弱期原地等」本窗口无复活，不适用。
- 改动：无。bot/roles/Linyeshfive.py 未修改，未建 versions 副本，未重启任何进程。
- 上报：report.json 本轮未追加，本窗口无新证据。

## 2026-11-21 12:43（本地 UTC+8，窗口 12:33–12:43；kpi 生成于 12:40）
- 观察到的数据：kpi 近 15 分钟 21 场、0 死、承伤 113、dps_est 8.7（估算）、xp/h 1976、cast_fails 4（0.19/场：Frostbolt interrupted 3、Fire Blast invalid target 1）。近 60 分钟 68 场、0 死、承伤 419、xp/h 1532、cast_fails 27（0.4/场：Frostbolt interrupted 17、invalid target 5、bad_target 2、Polymorph cooldown 1、Fireball interrupted 1、Fire Blast invalid target 1）。收入 188 铜，无支出。
- 死亡核对：deaths.jsonl 最后一条为 11:21，之后无真实死亡。
- 日志（run.log [a5] 12:33–12:43）：无 Frostbolt 等施法打断记录，无「读条诊断」条目。分头开怪 12:33:07（43 码）、12:33:26（32 码）、12:34:22（7 码）；12:36–12:43 多次「赶路时看到身边的队友在战斗，停下来协助」。
- 判断：
  - 参数不改。RANGED_MIN=20、RANGED_MAX=28、REST_MANA=40 不动。
  - RANGED_MIN 20→24 的条件是打断仍多且命名攻击者占多数。11:23–12:23 窗口为 unknown 快照 42 条、命名攻击者 17 条，条件不成立；本窗口无新打断，不调。
  - 分头开怪和赶路中停下协助属 _split_tick 与赶路逻辑的已报问题（公共代码），本窗口没有新证据，不重复上报。
- 应用的 guidelines：
  - g1（长期）：分头开怪的 43 码是到怪的距离，日志未记录离战士距离，无法核对 40 码条件，不据此行动。
  - g2：未触发（无 unreachable，无爬坡卡点）。
  - g3：未触发（本窗口无复活后追队）。
  - g5：未触发（无「缺技能」记录）。
  - g6：12:26、12:28 的 unknown 快照同秒打断只写 journal，不调 RANGED_MIN/MAX、REST_MANA。
- 指导核对（directives 12:15）：「RANGED_MIN/MAX 不动」遵守。「Dust Devil 10 秒掉 ≥20% 血直接朝战士跑」本窗口无 Dust Devil 追打，不适用。「复活虚弱期原地等」本窗口无复活，不适用。
- 改动：无。未修改 bot/roles/Linyeshfive.py，未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 本轮未追加，本窗口无新证据。

## 2026-11-21 12:53（本地 UTC+8，窗口 12:43–12:53；kpi 生成于 12:50）
- 观察到的数据：kpi 近 15 分钟 16 场、0 死、承伤 121、dps_est 7.8（估算）、xp/h 1748、cast_fails 2（0.12/场：Fire Blast、Frostbolt 各 invalid target 1）。近 60 分钟 65 场、0 死、承伤 463、xp/h 1455、cast_fails 22（0.33/场：Frostbolt interrupted 13、invalid target 5，其余 1–2 次）。收入 165 铜，无支出。Lv13，Westfall，背包 49/64。
- 死亡核对：deaths.jsonl 最后一条为 11:21:06，之后无真实死亡。
- 日志（run.log [a5] 12:43–12:53）：
  - 12:46:45 Frostbolt 被打断，一次命名攻击者 Defias Trapper、一次 unknown 快照。
  - 12:48–12:51 分头打怪被 10 分钟内的 Dust Devil 禁用，留在队长身边；12:48:37 Linyeshone 被 Dust Devil 打，本角色不协助（撤退逻辑，非本角色行为）。
  - 12:51:47–12:52:58 连续 15 次 HTTPError 502，12:53:03 「不在世界中，重新进入角色」，12:53:06 重进后血量 100%，「等了 0 秒」即恢复配方检查。该 502 后立即重进的问题已在 2026-11-21 08:13 报过 core mid（g8 未执行），本次不重复上报。
  - 「看不到队长的集火目标，先回队长身边」12:14–12:21 多次，已在 21:05 报过 core low，本次不重复。
- 判断：
  - 参数不改。RANGED_MIN=20、RANGED_MAX=28、REST_MANA=40 不动。
  - 打断仍以 unknown 快照为主，命名攻击者仅 1 次，RANGED_MIN 20→24 的条件（命名攻击者占多数）不成立，不调。
  - 战斗场数已≥15，但指标没有参数问题；死亡为 0。
- 应用的 guidelines：
  - g1（长期）：本窗口无拉怪记录，12:45 的分头开怪距离 17 码无法核对离战士 40 码条件，不据此行动。
  - g2：未触发（无 unreachable，无爬坡卡点，无离队长 >400 码记录）。
  - g3：未触发（12:53 之前无复活后追队；502 重进后未见追队路线）。
  - g5：未触发（日志无「缺技能」记录）。
  - g6：12:26:25、12:28:05、12:28:32、12:46:45 的 unknown 快照同秒打断只写 journal，不调 RANGED_MIN/MAX、REST_MANA，不新报。
- 指导核对（directives 12:45）：「RANGED_MIN/MAX 不动」遵守。「被 Dust Devil 追打且 10 秒掉 ≥20% 血直接朝战士跑」本窗口无 Dust Devil 追本角色，不适用。「复活虚弱期原地等」本窗口无复活，不适用。「协助时目标已被队友打死」只记次数（12:31、12:37、12:44、12:51 共 4 次），不报。
- 改动：无。未修改 bot/roles/Linyeshfive.py，未建 versions 副本，未运行 py_compile，未重启任何进程。
- 上报：report.json 本轮未追加，本窗口无新证据。

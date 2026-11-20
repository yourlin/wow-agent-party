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

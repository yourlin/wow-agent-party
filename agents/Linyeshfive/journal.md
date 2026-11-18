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

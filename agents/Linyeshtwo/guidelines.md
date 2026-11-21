# Linyeshtwo 的演化指导（agents/guidelines.py 生成，不要手改）

先读这里再做其他事。这些是从你过去的执行记录里总结出来的规则：长期规则一直有效；
眼下规则只针对最近一段时间，2 小时后自动过期。和任务说明冲突时以任务说明为准，并在 journal 里写明。

## 长期规则
### 战斗
- [g2] 嘲讽类技能（Taunt / Mocking Blow）只在怪去打队友时用（bot 的 tank_guard 会做），不要在参数里把它加进技能循环按冷却乱放；战士还没学 Taunt，下次到训练师要学。

## 眼下规则（待复查）
- [g3·诊断判断] 日志有「装备耐久不足 15%（或武器已坏）」之后的死亡（14:48:13 满血被单只 10 级 Forest Lurker 打死，怪还剩 90%），原因是装备坏了，不用来评估 REST_HP / BANDAGE_HP：报 core 附「[耐久]」那一行、「全队回城修理」之后做了什么和死亡时间。
- [g4·诊断判断] 复活后几秒内出现「evt: you died」而 deaths.jsonl 没有新记录时，是死前事件迟到，不算又死一次（17:38:26 那条就是）；死亡次数和时间以 deaths.jsonl 为准，上报不要写成「复活后再死」。
- [g5·诊断判断] 死亡记录的区域不是 Loch Modan / Dun Morogh（如 19:18、19:44 的「lv12 Wetlands」，攻击者 19–29 级 Dragonmaw）时，是行程把你带进了高级区，不用来评估 REST_HP / BANDAGE_HP：报 core 附出发那一行（汇合 / 回城修理 / 清包）和死亡时间。
- [g6·诊断判断] 日志同秒 ≥3 条「cast failed: Heroic Strike (interrupted)」且 combat.jsonl 2–8 秒前刚记 killed=true 时（12:30:14、12:32:53、12:38:37 三次）是目标已死后重发，不是被怪打断：同一类只在 journal 记次数，不再报 core（12:43 已报），不改 rage / Heroic Strike 参数。


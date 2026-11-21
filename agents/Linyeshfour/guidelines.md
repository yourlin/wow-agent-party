# Linyeshfour 的演化指导（agents/guidelines.py 生成，不要手改）

先读这里再做其他事。这些是从你过去的执行记录里总结出来的规则：长期规则一直有效；
眼下规则只针对最近一段时间，2 小时后自动过期。和任务说明冲突时以任务说明为准，并在 journal 里写明。

## 长期规则
### 治疗
- [g1] 死亡先看是掉队、围攻还是治疗不及时；治疗样本（heal_est>0 的战斗）不到 50 场不调 Renew/Lesser Heal/Heal 阈值和 REST_MANA。

## 眼下规则（待复查）
- [g2·诊断判断] 给 party 写建议前先核对 deaths.jsonl 的 attackers 等级：23:16 团灭里有 19 级 Dust Devil，调低 MOB_LEVEL_ABOVE 挡不住它，不要这样建议，改报 core 选点。
- [g3·治疗] 同一个人同一血量连续 ≥3 条「治疗 X（N%）：Renew」（如 01:39:12–01:39:23 自己 72% 连发 8 次）时，是 Renew 已在身上还在重复下指令，不是阈值问题：报 core 附时间段和次数，不调 Renew 阈值。
- [g9·治疗] P183 上线后仍出现「读条诊断 … self_cast cast {'spell': 6074…}」而日志无「[P183]」行时（11:20:07、11:31:48、11:40:02）：报 core 附这几行，advice 写 Renew 下发没走 _cast_until 检查；不调治疗阈值。
- [g10·诊断判断] 「读条诊断 Smite/Mind Blast 被打断：unknown 快照 1 个」且 15 秒内队友刚杀死同一目标（12:05:10 Goretusk 死，12:05:12 你和 Linyeshfive 同秒被打断）时，是对已死目标起读条，不是 self_cast：报 core 附这几行，advice 写「协助」到达时先查目标是否活着；不改 Smite/Mind Blast 参数。


# Linyeshthree 的演化指导（agents/guidelines.py 生成，不要手改）

先读这里再做其他事。这些是从你过去的执行记录里总结出来的规则：长期规则一直有效；
眼下规则只针对最近一段时间，2 小时后自动过期。和任务说明冲突时以任务说明为准，并在 journal 里写明。

## 长期规则
### 战斗
- [g5] 开打前用潜行 + 闷棍（Sap，只对人形怪）控住拉怪目标旁边的怪，免得它加进战斗（bot 的 rogue_sap 会做，日志「潜行过去闷棍」）；闷棍中的怪不要先打。巡逻怪靠近时也优先闷棍。
### 诊断判断
- [g1] 施法失败先查 bot/spell_fail_codes.json 的翻译名：code 26=EQUIPPED_ITEM_CLASS_MAINHAND（主手类型），不是没学会；70=NO_COMBO_POINTS。kpi 失败数大时先确认是不是旧计数，再决定改不改 ROTATION。

## 眼下规则（待复查）
- [g2·诊断判断] 复活方式是灵魂医者（不是尸体处）且 ≥11 级时，复活后「等级−10」分钟内（12 级 2 分钟）的死亡算复活虚弱，不用来评估 REST_HP / BEHIND_TARGET；上报时写清复活时间和死亡时间。
- [g3·诊断判断] 「[施法失败] X 连续 3 次失败」里 返回=ERR out of range 且距离 <5 码时（01:39:15 Sinister Strike 2.7 码），不算偶发：报 core 附这一行和当时的集火目标，不改 ROTATION / BEHIND_TARGET。
- [g4·诊断判断] 在灵魂医者处复活后，离队长 >300 码时一个人追队长的路上死了（如 06:28 离 691 码、06:30 被 Coyote+Young Fleshripper 打死），是公共跟随问题：报 core 附复活时间、离队长距离和攻击者，不改 REST_HP / BEHIND_TARGET。


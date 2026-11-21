# Linyeshone 的演化指导（agents/guidelines.py 生成，不要手改）

先读这里再做其他事。这些是从你过去的执行记录里总结出来的规则：长期规则一直有效；
眼下规则只针对最近一段时间，2 小时后自动过期。和任务说明冲突时以任务说明为准，并在 journal 里写明。

## 长期规则
### 配合
- [g2] 当坦克时：有怪转去打牧师或潜行者就换目标去打它（圣骑士没有嘲讽，bot 的 tank_guard 会做）；不要为了提高 DPS 去调低这类换目标的条件。
### 诊断判断
- [g3] 死亡后判断是不是回血问题：看 combat.jsonl 里致死那一场（killed=false）的 hp_hit（开打时血量），不要看 deaths.jsonl 的 hp_last_30s 第一个值（那是死前 30 秒，常在战斗中间）。hp_hit ≥60% 或攻击者比队伍最低等级高 5 级以上（如 11:51 的 19 级 Dust Devil，hp_hit=86）都不是 REST_HP/REST_MANA 问题，不调参，按选点报 core。
- [g4] 查刷新点用 classic.db 的 creature_spawn_entry（guid→entry）关联 creature，不能只查 creature.id：Riverpaw Runt(97) / Outrunner(478) 有 170 个刷新点（x -10147~-8819，y -1130~711）。


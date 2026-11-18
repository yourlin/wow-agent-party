# Warrior（战士）技能训练与升级循环

所属队伍：Party B（Dwarf）。

> 法术名称、等级、训练费用来自 cmangos classic-db `npc_trainer` + `spell_template`（1.12.1）。**每到偶数级就回训练师**（新技能都在偶数级）。费用单位：铜币 copper（100c = 1s，10000c = 1g）。机器可读：`data/trainers.json`。

## 训练师位置（世界坐标，source=db）

| 训练师 | 地点 | 世界坐标 |
|---|---|---|
| Thran Khorman | Coldridge Valley（Anvilmar） | m0 (-6084.8, 382.1, 395.6) |
| Granis Swiftaxe | Kharanos（Thunderbrew Distillery） | m0 (-5605.7, -530.4, 399.7) |
| Kelv Sternhammer | Ironforge（Hall of Arms） | m0 (-5047.5, -1269.7, 510.4) |
| Kelstrum Stonebreaker | Ironforge（Hall of Arms） | m0 (-5044.9, -1243.1, 507.8) |
| Bilban Tosslespanner | Ironforge（Hall of Arms） | m0 (-5035.7, -1234.6, 507.8) |
| Ander Germaine | Stormwind（Old Town, Barracks） | m0 (-8705.4, 329.6, 111.7) |
| Wu Shen | Stormwind（Old Town, Barracks） | m0 (-8689.3, 323.2, 109.5) |
| Ilsa Corbin | Stormwind（Old Town, Barracks） | m0 (-8688.6, 325.8, 109.5) |
| Lyria Du Lac | Goldshire | m0 (-9461.9, 109.4, 57.9) |

## 武器技能

开局会：Two-Handed Axes/One-Handed Axes/Maces/Guns（矮人）。武器大师：Stormwind Woo Ping (-8796.1,613.0,96.9)：One-Handed Swords, Two-Handed Swords, Daggers, Staves, Polearms(10s), Crossbows；Ironforge Buliwyf Stonehand (-5041.5,-1197.3,509.0)：Axes, Maces(1H/2H), Fist Weapons, Guns；Bixi Wobblebonk (-5042.1,-1205.6,508.9)：Daggers, Crossbows, Thrown。每项 10s。建议学 Two-Handed Swords/Maces 以便吃任务奖励。

## 升级循环（Arms，单体）
1. 远程 **Shoot Gun/Bow**（有远程武器时）或直接 **Charge**（4级起，Battle Stance，8-25码，生成怒气+眩晕）。
2. 开战：**Battle Shout**（buff 常驻）→ **Rend**（对非亡灵/元素，4级）→ **Heroic Strike** 有怒气就按（主要泄怒）。
3. **Overpower**（12级）：目标躲闪后立刻使用（Battle Stance，高伤害不能被格挡/闪避）。
4. 多个怪：**Thunder Clap**（6级，Battle Stance，减速+AOE）+ **Demoralizing Shout**（14级）；20级后 **Cleave** 代替 Heroic Strike；30 级 **Sweeping Strikes**。
5. 逃跑/斩杀：**Hamstring**（8级，防跑）；目标20%血以下 **Execute**（24级）。40级 **Mortal Strike** 冷却好就用。
6. 紧急：**Bloodrage**（10级，开怪前攒怒）、**Retaliation**（20级）、**Intimidating Shout**（22级），**Defensive Stance** + **Shield Wall**（28级，需要盾）。
7. 战士没有自愈：每场战后吃食物（Party B 有法师 **Conjure Food/Water** 可省钱），学 **First Aid**（急救）做绷带。
8. 10级做 Defensive Stance 任务（Ironforge/Stormwind 战士训练师处：本服数据中 Party B 路线已包含 1679 Muren Stormpike → 1678 Vejrek → 1680/1681/1682 链，奖励武器），30级 Berserker Stance 任务（1718 The Islander → Klannoc Macleod）。

## 按等级训练列表（1-60）

| 等级 | 技能 Spell | Rank | 费用(c) | spell_id |
|---|---|---|---|---|
| 1 | Battle Shout | Rank 1 | 10 | 6673 |
| 4 | Charge | Rank 1 | 100 | 100 |
| 4 | Rend | Rank 1 | 100 | 772 |
| 6 | Parry | Passive | 100 | 3127 |
| 6 | Thunder Clap | Rank 1 | 100 | 6343 |
| 8 | Hamstring | Rank 1 | 200 | 1715 |
| 8 | Heroic Strike | Rank 2 | 200 | 284 |
| 10 | Bloodrage |  | 600 | 2687 |
| 10 | Rend | Rank 2 | 600 | 6546 |
| 12 | Battle Shout | Rank 2 | 1000 | 5242 |
| 12 | Overpower | Rank 1 | 1000 | 7384 |
| 12 | Shield Bash | Rank 1 | 1000 | 72 |
| 14 | Demoralizing Shout | Rank 1 | 1500 | 1160 |
| 14 | Revenge | Rank 1 | 1500 | 6572 |
| 16 | Heroic Strike | Rank 3 | 2000 | 285 |
| 16 | Mocking Blow | Rank 1 | 2000 | 694 |
| 16 | Shield Block |  | 2000 | 2565 |
| 18 | Disarm |  | 3000 | 676 |
| 18 | Thunder Clap | Rank 2 | 3000 | 8198 |
| 20 | Cleave | Rank 1 | 4000 | 845 |
| 20 | Dual Wield | Passive | 4000 | 674 |
| 20 | Intimidating Shout |  | 6000 | 5246 |
| 20 | Rend | Rank 3 | 4000 | 6547 |
| 20 | Retaliation |  | 4000 | 20230 |
| 22 | Battle Shout | Rank 3 | 6000 | 6192 |
| 22 | Sunder Armor | Rank 2 | 6000 | 7405 |
| 24 | Demoralizing Shout | Rank 2 | 8000 | 6190 |
| 24 | Execute | Rank 1 | 8000 | 5308 |
| 24 | Heroic Strike | Rank 4 | 8000 | 1608 |
| 24 | Revenge | Rank 2 | 8000 | 6574 |
| 26 | Challenging Shout |  | 10000 | 1161 |
| 26 | Charge | Rank 2 | 10000 | 6178 |
| 26 | Mocking Blow | Rank 2 | 10000 | 7400 |
| 28 | Overpower | Rank 2 | 11000 | 7887 |
| 28 | Shield Wall |  | 11000 | 871 |
| 28 | Thunder Clap | Rank 3 | 11000 | 8204 |
| 30 | Cleave | Rank 2 | 12000 | 7369 |
| 30 | Rend | Rank 4 | 12000 | 6548 |
| 30 | Slam | Rank 1 | 12000 | 1464 |
| 32 | Battle Shout | Rank 4 | 14000 | 11549 |
| 32 | Berserker Rage |  | 14000 | 18499 |
| 32 | Execute | Rank 2 | 14000 | 20658 |
| 32 | Hamstring | Rank 2 | 14000 | 7372 |
| 32 | Heroic Strike | Rank 5 | 14000 | 11564 |
| 32 | Shield Bash | Rank 2 | 14000 | 1671 |
| 34 | Demoralizing Shout | Rank 3 | 16000 | 11554 |
| 34 | Revenge | Rank 3 | 16000 | 7379 |
| 34 | Sunder Armor | Rank 3 | 16000 | 8380 |
| 36 | Mocking Blow | Rank 3 | 18000 | 7402 |
| 36 | Whirlwind |  | 18000 | 1680 |
| 38 | Pummel | Rank 1 | 20000 | 6552 |
| 38 | Slam | Rank 2 | 20000 | 8820 |
| 38 | Thunder Clap | Rank 4 | 20000 | 8205 |
| 40 | Cleave | Rank 3 | 22000 | 11608 |
| 40 | Execute | Rank 3 | 22000 | 20660 |
| 40 | Heroic Strike | Rank 6 | 22000 | 11565 |
| 40 | Plate Mail |  | 22000 | 750 |
| 40 | Rend | Rank 5 | 22000 | 11572 |
| 42 | Battle Shout | Rank 5 | 32000 | 11550 |
| 42 | Intercept | Rank 2 | 32000 | 20616 |
| 44 | Demoralizing Shout | Rank 4 | 34000 | 11555 |
| 44 | Overpower | Rank 3 | 34000 | 11584 |
| 44 | Revenge | Rank 4 | 34000 | 11600 |
| 46 | Charge | Rank 3 | 36000 | 11578 |
| 46 | Mocking Blow | Rank 4 | 36000 | 20559 |
| 46 | Slam | Rank 3 | 36000 | 11604 |
| 46 | Sunder Armor | Rank 4 | 36000 | 11596 |
| 48 | Bloodthirst | Rank 2 | 2000 | 23892 |
| 48 | Execute | Rank 4 | 40000 | 20661 |
| 48 | Heroic Strike | Rank 7 | 40000 | 11566 |
| 48 | Mortal Strike | Rank 2 | 200 | 21551 |
| 48 | Shield Slam | Rank 2 | 200 | 23923 |
| 48 | Thunder Clap | Rank 5 | 40000 | 11580 |
| 50 | Cleave | Rank 4 | 42000 | 11609 |
| 50 | Recklessness |  | 42000 | 1719 |
| 50 | Rend | Rank 6 | 42000 | 11573 |
| 52 | Battle Shout | Rank 6 | 54000 | 11551 |
| 52 | Intercept | Rank 3 | 54000 | 20617 |
| 52 | Shield Bash | Rank 3 | 54000 | 1672 |
| 54 | Bloodthirst | Rank 3 | 2800 | 23893 |
| 54 | Demoralizing Shout | Rank 5 | 56000 | 11556 |
| 54 | Hamstring | Rank 3 | 56000 | 7373 |
| 54 | Mortal Strike | Rank 3 | 2800 | 21552 |
| 54 | Revenge | Rank 5 | 56000 | 11601 |
| 54 | Shield Slam | Rank 3 | 2800 | 23924 |
| 54 | Slam | Rank 4 | 56000 | 11605 |
| 56 | Execute | Rank 5 | 58000 | 20662 |
| 56 | Heroic Strike | Rank 8 | 58000 | 11567 |
| 56 | Mocking Blow | Rank 5 | 58000 | 20560 |
| 58 | Pummel | Rank 2 | 60000 | 6554 |
| 58 | Sunder Armor | Rank 5 | 60000 | 11597 |
| 58 | Thunder Clap | Rank 6 | 60000 | 11581 |
| 60 | Bloodthirst | Rank 4 | 3100 | 23894 |
| 60 | Cleave | Rank 5 | 62000 | 20569 |
| 60 | Mortal Strike | Rank 4 | 3100 | 21553 |
| 60 | Overpower | Rank 4 | 62000 | 11585 |
| 60 | Rend | Rank 7 | 62000 | 11574 |
| 60 | Shield Slam | Rank 4 | 3100 | 23925 |

训练总费用（估算，铜币）：1-10级 2010，11-20级 40000，21-30级 143000，31-40级 338000，41-50级 558400，51-60级 943700。

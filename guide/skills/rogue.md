# Rogue（盗贼）技能训练与升级循环

所属队伍：Party A（Night Elf）。

> 法术名称、等级、训练费用来自 cmangos classic-db `npc_trainer` + `spell_template`（1.12.1）。**每到偶数级就回训练师**（新技能都在偶数级）。费用单位：铜币 copper（100c = 1s，10000c = 1g）。机器可读：`data/trainers.json`。

## 训练师位置（世界坐标，source=db）

| 训练师 | 地点 | 世界坐标 |
|---|---|---|
| Jorik Kerridan | Northshire Abbey 后面马厩 | m0 (-8863.5, -210.9, 80.8) |
| Keryn Sylvius | Goldshire（Lion's Pride Inn 二楼） | m0 (-9465.8, 12.6, 63.9) |
| Osborne the Night Man | Stormwind（Old Town, SI:7） | m0 (-8752.3, 377.6, 101.1) |
| Lord Tony Romano | Stormwind（Old Town, SI:7） | m0 (-8790.2, 328.0, 103.2) |
| Hogral Bakkan | Kharanos | m0 (-5604.4, -540.3, 399.2) |
| Hulfdan Blackbeard | Ironforge | m0 (-4647.6, -1124.4, 502.0) |

## 武器技能

开局：Daggers（暗夜精灵另有 Thrown）。在 Woo Ping（Stormwind）学 One-Handed Swords；Buliwyf Stonehand（Ironforge）学 One-Handed Maces / Fist Weapons；远程 Bows/Crossbows/Guns/Thrown 任意一种用于拉怪。Combat 剑天赋 → 主手慢速剑，副手快速剑或匕首（10级学 Dual Wield）。

## 升级循环（Combat 剑）
1. 开怪：**Stealth**（1级）潜近 → 背后 **Ambush**（18级，匕首）/ **Cheap Shot**（26级）或直接 **Sinister Strike**；也可远程武器 Shoot 拉到身边。
2. 主循环：**Sinister Strike** 攒连击点 → 1-2 点时上 **Slice and Dice**（10级）→ 4-5 点 **Eviscerate**（终结技）。
3. 打断：**Kick**（12级）打断施法怪；**Gouge**（6级）争取时间/打断。
4. 危险：**Evasion**（8级）、**Sprint**（10级）逃跑、**Vanish**（22级）、**Blade Flurry**（30级，2个怪时）、**Adrenaline Rush**（41级）。**Sap**（10级）潜行状态控一个人型怪。
5. 20级 **Poisons**：在 Stormwind/Ironforge 盗贼训练师处学（20级盗贼毒药任务链 2359/2607-2609 在 Party A 路线 Duskwood 段，**Klaven's Tower** / **The Touch of Zanzil**）；Instant Poison 买 Sloan McCoy（Stormwind Old Town Poison Supplier）材料。
6. **Pick Pocket**（4级）：潜行状态对人型怪偷钱（额外金币！），**Pick Lock**（16级）开 Lockbox 和宝箱。
7. 盗贼无自愈：学 **First Aid**，Linen/Wool 绷带；队伍里靠牧师。

## 按等级训练列表（1-60）

| 等级 | 技能 Spell | Rank | 费用(c) | spell_id |
|---|---|---|---|---|
| 1 | Stealth | Rank 1 | 10 | 1784 |
| 4 | Backstab | Rank 1 | 100 | 53 |
| 4 | Pick Pocket |  | 100 | 921 |
| 6 | Gouge | Rank 1 | 100 | 1776 |
| 6 | Sinister Strike | Rank 2 | 100 | 1757 |
| 8 | Evasion |  | 200 | 5277 |
| 8 | Eviscerate | Rank 2 | 200 | 6760 |
| 10 | Dual Wield | Passive | 300 | 674 |
| 10 | Sap | Rank 1 | 300 | 6770 |
| 10 | Slice and Dice | Rank 1 | 300 | 5171 |
| 10 | Sprint | Rank 1 | 300 | 2983 |
| 12 | Backstab | Rank 2 | 800 | 2589 |
| 12 | Kick | Rank 1 | 800 | 1766 |
| 12 | Parry | Passive | 800 | 3127 |
| 14 | Expose Armor | Rank 1 | 1200 | 8647 |
| 14 | Garrote | Rank 1 | 1200 | 703 |
| 14 | Sinister Strike | Rank 3 | 1200 | 1758 |
| 16 | Eviscerate | Rank 3 | 1800 | 6761 |
| 16 | Feint | Rank 1 | 1800 | 1966 |
| 16 | Pick Lock |  | 1800 | 1804 |
| 18 | Ambush | Rank 1 | 2900 | 8676 |
| 18 | Gouge | Rank 2 | 2900 | 1777 |
| 20 | Backstab | Rank 3 | 3000 | 2590 |
| 20 | Crippling Poison | Rank 1 | 3000 | 3420 |
| 20 | Rupture | Rank 1 | 3000 | 1943 |
| 20 | Stealth | Rank 2 | 3000 | 1785 |
| 22 | Distract |  | 4000 | 1725 |
| 22 | Garrote | Rank 2 | 4000 | 8631 |
| 22 | Sinister Strike | Rank 4 | 4000 | 1759 |
| 22 | Vanish | Rank 1 | 4000 | 1856 |
| 24 | Detect Traps | Passive | 5000 | 2836 |
| 24 | Eviscerate | Rank 4 | 5000 | 6762 |
| 24 | Mind-numbing Poison | Rank 1 | 5000 | 5763 |
| 26 | Ambush | Rank 2 | 6000 | 8724 |
| 26 | Cheap Shot |  | 6000 | 1833 |
| 26 | Expose Armor | Rank 2 | 6000 | 8649 |
| 26 | Kick | Rank 2 | 6000 | 1767 |
| 28 | Backstab | Rank 4 | 8000 | 2591 |
| 28 | Feint | Rank 2 | 8000 | 6768 |
| 28 | Instant Poison II | Rank 2 | 8000 | 8687 |
| 28 | Rupture | Rank 2 | 8000 | 8639 |
| 28 | Sap | Rank 2 | 8000 | 2070 |
| 30 | Deadly Poison | Rank 1 | 10000 | 2835 |
| 30 | Disarm Trap |  | 10000 | 1842 |
| 30 | Garrote | Rank 3 | 10000 | 8632 |
| 30 | Kidney Shot | Rank 1 | 10000 | 408 |
| 30 | Sinister Strike | Rank 5 | 10000 | 1760 |
| 32 | Eviscerate | Rank 5 | 12000 | 8623 |
| 32 | Gouge | Rank 3 | 12000 | 8629 |
| 32 | Wound Poison | Rank 1 | 12000 | 13220 |
| 34 | Ambush | Rank 3 | 14000 | 8725 |
| 34 | Blind |  | 14000 | 2094 |
| 34 | Blinding Powder |  | 14000 | 6510 |
| 34 | Sprint | Rank 2 | 14000 | 8696 |
| 36 | Backstab | Rank 5 | 16000 | 8721 |
| 36 | Expose Armor | Rank 3 | 16000 | 8650 |
| 36 | Instant Poison III | Rank 3 | 16000 | 8691 |
| 36 | Rupture | Rank 3 | 16000 | 8640 |
| 38 | Deadly Poison II | Rank 2 | 18000 | 2837 |
| 38 | Garrote | Rank 4 | 18000 | 8633 |
| 38 | Mind-numbing Poison II | Rank 2 | 18000 | 8694 |
| 38 | Sinister Strike | Rank 6 | 18000 | 8621 |
| 40 | Eviscerate | Rank 6 | 20000 | 8624 |
| 40 | Feint | Rank 3 | 20000 | 8637 |
| 40 | Safe Fall | Passive | 20000 | 1860 |
| 40 | Stealth | Rank 3 | 20000 | 1786 |
| 40 | Wound Poison II | Rank 2 | 20000 | 13228 |
| 42 | Ambush | Rank 4 | 27000 | 11267 |
| 42 | Kick | Rank 3 | 27000 | 1768 |
| 42 | Slice and Dice | Rank 2 | 27000 | 6774 |
| 42 | Vanish | Rank 2 | 27000 | 1857 |
| 44 | Backstab | Rank 6 | 29000 | 11279 |
| 44 | Instant Poison IV | Rank 4 | 29000 | 11341 |
| 44 | Rupture | Rank 4 | 29000 | 11273 |
| 46 | Deadly Poison III | Rank 3 | 31000 | 11357 |
| 46 | Expose Armor | Rank 4 | 31000 | 11197 |
| 46 | Garrote | Rank 5 | 31000 | 11289 |
| 46 | Gouge | Rank 4 | 31000 | 11285 |
| 46 | Hemorrhage | Rank 2 | 7750 | 17347 |
| 46 | Sinister Strike | Rank 7 | 31000 | 11293 |
| 48 | Eviscerate | Rank 7 | 33000 | 11299 |
| 48 | Sap | Rank 3 | 33000 | 11297 |
| 48 | Wound Poison III | Rank 3 | 33000 | 13229 |
| 50 | Ambush | Rank 5 | 35000 | 11268 |
| 50 | Crippling Poison II | Rank 2 | 35000 | 3421 |
| 50 | Kidney Shot | Rank 2 | 35000 | 8643 |
| 52 | Backstab | Rank 7 | 46000 | 11280 |
| 52 | Feint | Rank 4 | 46000 | 11303 |
| 52 | Instant Poison V | Rank 5 | 46000 | 11342 |
| 52 | Mind-numbing Poison III | Rank 3 | 46000 | 11400 |
| 52 | Rupture | Rank 5 | 46000 | 11274 |
| 54 | Deadly Poison IV | Rank 4 | 48000 | 11358 |
| 54 | Garrote | Rank 6 | 48000 | 11290 |
| 54 | Sinister Strike | Rank 8 | 48000 | 11294 |
| 56 | Eviscerate | Rank 8 | 50000 | 11300 |
| 56 | Expose Armor | Rank 5 | 50000 | 11198 |
| 56 | Wound Poison IV | Rank 4 | 50000 | 13230 |
| 58 | Ambush | Rank 6 | 52000 | 11269 |
| 58 | Hemorrhage | Rank 3 | 13000 | 17348 |
| 58 | Kick | Rank 4 | 52000 | 1769 |
| 58 | Sprint | Rank 3 | 52000 | 11305 |
| 60 | Backstab | Rank 8 | 54000 | 11281 |
| 60 | Gouge | Rank 5 | 54000 | 11286 |
| 60 | Instant Poison VI | Rank 6 | 54000 | 11343 |
| 60 | Rupture | Rank 6 | 54000 | 11275 |
| 60 | Stealth | Rank 4 | 54000 | 1787 |

训练总费用（估算，铜币）：1-10级 2010，11-20级 29200，21-30级 145000，31-40级 328000，41-50级 561750，51-60级 963000。

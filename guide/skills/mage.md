# Mage（法师）技能训练与升级循环

所属队伍：Party B（Gnome）。

> 法术名称、等级、训练费用来自 cmangos classic-db `npc_trainer` + `spell_template`（1.12.1）。**每到偶数级就回训练师**（新技能都在偶数级）。费用单位：铜币 copper（100c = 1s，10000c = 1g）。机器可读：`data/trainers.json`。

## 训练师位置（世界坐标，source=db）

| 训练师 | 地点 | 世界坐标 |
|---|---|---|
| Marryk Nurribit | Coldridge Valley（Anvilmar） | m0 (-6056.1, 388.2, 392.9) |
| Magis Sparkmantle | Kharanos | m0 (-5586.9, -537.2, 403.6) |
| Bink | Ironforge（Hall of Mysteries） | m0 (-4613.0, -929.0, 501.2) |
| Juli Stormkettle | Ironforge（Hall of Mysteries） | m0 (-4604.9, -921.5, 501.2) |
| Dink | Ironforge（Hall of Mysteries） | m0 (-4614.5, -928.4, 501.2) |
| Khelden Bremen | Northshire Abbey | m0 (-8851.6, -188.2, 89.5) |
| Zaldimar Wefhellt | Goldshire | m0 (-9471.7, 34.5, 63.9) |
| Jennea Cannon | Stormwind（Mage Quarter, Wizard's Sanctum） | m0 (-8989.7, 861.9, 29.7) |
| Elsharin | Stormwind（Mage Quarter） | m0 (-9006.1, 885.4, 29.7) |
| Maginor Dumas | Stormwind（Mage Quarter） | m0 (-9012.5, 867.1, 29.7) |

## 武器技能

开局：Staves。Woo Ping 学 Daggers / One-Handed Swords。**Wands** 无需学习。

## 升级循环（Frost）
1. 常驻：**Frost Armor**（1级，10/20级升级）或之后 **Ice Armor**（30级）；**Arcane Intellect**（1级）给全队。
2. 单体：**Frostbolt**（4级，减速）×2-3 → 怪近身时 **Frost Nova**（10级）→ 后退 → 继续 Frostbolt；收尾 **Fire Blast**（6级，瞬发）。1-3级用 **Fireball**。
3. 群怪：20级起 **Blizzard**（Improved Blizzard 减速），配合 Frost Nova；**Arcane Explosion**（14级）近身 AOE；**Cone of Cold**（26级）。
4. 控制：**Polymorph**（8级）变羊第二个怪（人型/野兽）；**Counterspell**（24级）打断。
5. 保命：**Mana Shield**（20级），**Blink**（20级），**Ice Block**（天赋30级），**Ice Barrier**（天赋40级）。
6. 省钱：**Conjure Water**（4级）/ **Conjure Food**（6级）给自己和战士用，几乎不需要买食物饮料；回蓝 **Evocation**（20级）。
7. 职业任务：Gnome 法师 10级 **Speak with Bink → Mage-tastic Gizmonitor**（Ironforge），15 级 **Report to Jennea → Investigate the Blue Recluse → Gathering Materials → Manaweave Robe**（Stormwind，奖励布甲）。20 级在 Ironforge/Stormwind 学 Teleport（需要 Rune of Teleportation 材料）。

## 按等级训练列表（1-60）

| 等级 | 技能 Spell | Rank | 费用(c) | spell_id |
|---|---|---|---|---|
| 1 | Arcane Intellect | Rank 1 | 10 | 1459 |
| 1 | Frost Armor | Rank 1 | 1 | 168 |
| 4 | Conjure Water | Rank 1 | 100 | 5504 |
| 4 | Frostbolt | Rank 1 | 100 | 116 |
| 6 | Conjure Food | Rank 1 | 100 | 587 |
| 6 | Fire Blast | Rank 1 | 100 | 2136 |
| 6 | Fireball | Rank 2 | 100 | 143 |
| 8 | Arcane Missiles | Rank 1 | 200 | 5143 |
| 8 | Frostbolt | Rank 2 | 200 | 205 |
| 8 | Polymorph | Rank 1 | 200 | 118 |
| 10 | Conjure Water | Rank 2 | 400 | 5505 |
| 10 | Frost Armor | Rank 2 | 400 | 7300 |
| 10 | Frost Nova | Rank 1 | 400 | 122 |
| 12 | Conjure Food | Rank 2 | 600 | 597 |
| 12 | Dampen Magic | Rank 1 | 600 | 604 |
| 12 | Fireball | Rank 3 | 600 | 145 |
| 12 | Slow Fall |  | 600 | 130 |
| 14 | Arcane Explosion | Rank 1 | 900 | 1449 |
| 14 | Arcane Intellect | Rank 2 | 900 | 1460 |
| 14 | Fire Blast | Rank 2 | 900 | 2137 |
| 14 | Frostbolt | Rank 3 | 900 | 837 |
| 16 | Arcane Missiles | Rank 2 | 1500 | 5144 |
| 16 | Detect Magic |  | 1500 | 2855 |
| 16 | Flamestrike | Rank 1 | 1500 | 2120 |
| 18 | Amplify Magic | Rank 1 | 1800 | 1008 |
| 18 | Fireball | Rank 4 | 1800 | 3140 |
| 18 | Remove Lesser Curse |  | 1800 | 475 |
| 20 | Blink |  | 2000 | 1953 |
| 20 | Blizzard | Rank 1 | 2000 | 10 |
| 20 | Conjure Water | Rank 3 | 2000 | 5506 |
| 20 | Evocation |  | 2000 | 12051 |
| 20 | Fire Ward | Rank 1 | 2000 | 543 |
| 20 | Frost Armor | Rank 3 | 2000 | 7301 |
| 20 | Frostbolt | Rank 4 | 2000 | 7322 |
| 20 | Mana Shield | Rank 1 | 2000 | 1463 |
| 20 | Polymorph | Rank 2 | 2000 | 12824 |
| 22 | Arcane Explosion | Rank 2 | 3000 | 8437 |
| 22 | Conjure Food | Rank 3 | 3000 | 990 |
| 22 | Fire Blast | Rank 3 | 3000 | 2138 |
| 22 | Frost Ward | Rank 1 | 3000 | 6143 |
| 22 | Scorch | Rank 1 | 3000 | 2948 |
| 24 | Arcane Missiles | Rank 3 | 4000 | 5145 |
| 24 | Counterspell |  | 4000 | 2139 |
| 24 | Dampen Magic | Rank 2 | 4000 | 8450 |
| 24 | Fireball | Rank 5 | 4000 | 8400 |
| 24 | Flamestrike | Rank 2 | 4000 | 2121 |
| 24 | Pyroblast | Rank 2 | 200 | 12505 |
| 26 | Cone of Cold | Rank 1 | 5000 | 120 |
| 26 | Frost Nova | Rank 2 | 5000 | 865 |
| 26 | Frostbolt | Rank 5 | 5000 | 8406 |
| 28 | Arcane Intellect | Rank 3 | 7000 | 1461 |
| 28 | Blizzard | Rank 2 | 7000 | 6141 |
| 28 | Conjure Mana Agate |  | 7000 | 759 |
| 28 | Mana Shield | Rank 2 | 7000 | 8494 |
| 28 | Scorch | Rank 2 | 7000 | 8444 |
| 30 | Amplify Magic | Rank 2 | 8000 | 8455 |
| 30 | Arcane Explosion | Rank 3 | 8000 | 8438 |
| 30 | Conjure Water | Rank 4 | 8000 | 6127 |
| 30 | Fire Blast | Rank 4 | 8000 | 8412 |
| 30 | Fire Ward | Rank 2 | 8000 | 8457 |
| 30 | Fireball | Rank 6 | 8000 | 8401 |
| 30 | Ice Armor | Rank 1 | 8000 | 7302 |
| 30 | Pyroblast | Rank 3 | 400 | 12522 |
| 32 | Arcane Missiles | Rank 4 | 10000 | 8416 |
| 32 | Conjure Food | Rank 4 | 10000 | 6129 |
| 32 | Flamestrike | Rank 3 | 10000 | 8422 |
| 32 | Frost Ward | Rank 2 | 10000 | 8461 |
| 32 | Frostbolt | Rank 6 | 10000 | 8407 |
| 34 | Cone of Cold | Rank 2 | 12000 | 8492 |
| 34 | Mage Armor | Rank 1 | 13000 | 6117 |
| 34 | Scorch | Rank 3 | 12000 | 8445 |
| 36 | Blast Wave | Rank 2 | 650 | 13018 |
| 36 | Blizzard | Rank 3 | 13000 | 8427 |
| 36 | Dampen Magic | Rank 3 | 15000 | 8451 |
| 36 | Fireball | Rank 7 | 13000 | 8402 |
| 36 | Mana Shield | Rank 3 | 13000 | 8495 |
| 36 | Pyroblast | Rank 4 | 650 | 12523 |
| 38 | Arcane Explosion | Rank 4 | 14000 | 8439 |
| 38 | Conjure Mana Jade |  | 14000 | 3552 |
| 38 | Fire Blast | Rank 5 | 14000 | 8413 |
| 38 | Frostbolt | Rank 7 | 14000 | 8408 |
| 40 | Arcane Missiles | Rank 5 | 15000 | 8417 |
| 40 | Conjure Water | Rank 5 | 15000 | 10138 |
| 40 | Fire Ward | Rank 3 | 15000 | 8458 |
| 40 | Flamestrike | Rank 4 | 15000 | 8423 |
| 40 | Frost Nova | Rank 3 | 15000 | 6131 |
| 40 | Ice Armor | Rank 2 | 15000 | 7320 |
| 40 | Polymorph | Rank 3 | 15000 | 12825 |
| 40 | Scorch | Rank 4 | 15000 | 8446 |
| 42 | Amplify Magic | Rank 3 | 18000 | 10169 |
| 42 | Arcane Intellect | Rank 4 | 22750 | 10156 |
| 42 | Cone of Cold | Rank 3 | 22750 | 10159 |
| 42 | Conjure Food | Rank 5 | 22750 | 10144 |
| 42 | Fireball | Rank 8 | 22750 | 10148 |
| 42 | Frost Ward | Rank 3 | 18000 | 8462 |
| 42 | Pyroblast | Rank 5 | 900 | 12524 |
| 44 | Blast Wave | Rank 3 | 1150 | 13019 |
| 44 | Blizzard | Rank 4 | 23000 | 10185 |
| 44 | Frostbolt | Rank 8 | 23000 | 10179 |
| 44 | Mana Shield | Rank 4 | 23000 | 10191 |
| 46 | Arcane Explosion | Rank 5 | 26000 | 10201 |
| 46 | Fire Blast | Rank 6 | 26000 | 10197 |
| 46 | Ice Barrier | Rank 2 | 6500 | 13031 |
| 46 | Mage Armor | Rank 2 | 28000 | 22782 |
| 46 | Scorch | Rank 5 | 26000 | 10205 |
| 48 | Arcane Missiles | Rank 6 | 28000 | 10211 |
| 48 | Conjure Mana Citrine |  | 28000 | 10053 |
| 48 | Dampen Magic | Rank 4 | 28000 | 10173 |
| 48 | Fireball | Rank 9 | 28000 | 10149 |
| 48 | Flamestrike | Rank 5 | 28000 | 10215 |
| 48 | Pyroblast | Rank 6 | 900 | 12525 |
| 50 | Cone of Cold | Rank 4 | 32000 | 10160 |
| 50 | Conjure Water | Rank 6 | 32000 | 10139 |
| 50 | Fire Ward | Rank 4 | 32000 | 10223 |
| 50 | Frostbolt | Rank 9 | 32000 | 10180 |
| 50 | Ice Armor | Rank 3 | 32000 | 10219 |
| 52 | Blast Wave | Rank 4 | 1750 | 13020 |
| 52 | Blizzard | Rank 5 | 35000 | 10186 |
| 52 | Conjure Food | Rank 6 | 35000 | 10145 |
| 52 | Frost Ward | Rank 4 | 35000 | 10177 |
| 52 | Ice Barrier | Rank 3 | 8750 | 13032 |
| 52 | Mana Shield | Rank 5 | 35000 | 10192 |
| 52 | Scorch | Rank 6 | 35000 | 10206 |
| 54 | Amplify Magic | Rank 4 | 36000 | 10170 |
| 54 | Arcane Explosion | Rank 6 | 36000 | 10202 |
| 54 | Fire Blast | Rank 7 | 36000 | 10199 |
| 54 | Fireball | Rank 10 | 36000 | 10150 |
| 54 | Frost Nova | Rank 4 | 36000 | 10230 |
| 54 | Pyroblast | Rank 7 | 1800 | 12526 |
| 56 | Arcane Intellect | Rank 5 | 38000 | 10157 |
| 56 | Arcane Missiles | Rank 7 | 38000 | 10212 |
| 56 | Flamestrike | Rank 6 | 38000 | 10216 |
| 56 | Frostbolt | Rank 10 | 38000 | 10181 |
| 58 | Cone of Cold | Rank 5 | 40000 | 10161 |
| 58 | Conjure Mana Ruby |  | 40000 | 10054 |
| 58 | Ice Barrier | Rank 4 | 9000 | 13033 |
| 58 | Mage Armor | Rank 3 | 40000 | 22783 |
| 58 | Scorch | Rank 7 | 40000 | 10207 |
| 60 | Blast Wave | Rank 5 | 2100 | 13021 |
| 60 | Blizzard | Rank 6 | 42000 | 10187 |
| 60 | Dampen Magic | Rank 5 | 42000 | 10174 |
| 60 | Fire Ward | Rank 5 | 42000 | 10225 |
| 60 | Fireball | Rank 11 | 42000 | 10151 |
| 60 | Ice Armor | Rank 4 | 42000 | 10220 |
| 60 | Mana Shield | Rank 6 | 42000 | 10193 |
| 60 | Polymorph | Rank 4 | 42000 | 12826 |
| 60 | Pyroblast | Rank 8 | 1890 | 18809 |

训练总费用（估算，铜币）：1-10级 2311，11-20级 33900，21-30级 141600，31-40级 318300，41-50级 611450，51-60级 986290。

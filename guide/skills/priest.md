# Priest（牧师）技能训练与升级循环

所属队伍：Party A（Human）。

> 法术名称、等级、训练费用来自 cmangos classic-db `npc_trainer` + `spell_template`（1.12.1）。**每到偶数级就回训练师**（新技能都在偶数级）。费用单位：铜币 copper（100c = 1s，10000c = 1g）。机器可读：`data/trainers.json`。

## 训练师位置（世界坐标，source=db）

| 训练师 | 地点 | 世界坐标 |
|---|---|---|
| Priestess Anetta | Northshire Abbey | m0 (-8853.6, -193.3, 82.1) |
| Priestess Josetta | Goldshire（Lion's Pride Inn 二楼） | m0 (-9460.8, 33.1, 63.9) |
| High Priestess Laurena | Stormwind（Cathedral of Light） | m0 (-8512.4, 862.4, 109.9) |
| Brother Joshua | Stormwind（Cathedral of Light） | m0 (-8519.6, 862.8, 109.9) |
| Brother Benjamin | Stormwind（Cathedral of Light） | m0 (-8547.7, 814.7, 106.5) |
| Maxan Anvol | Kharanos | m0 (-5590.6, -529.7, 399.7) |
| Braenna Flintcrag | Ironforge（Mystic Ward） | m0 (-4617.6, -906.7, 501.2) |

## 武器技能

开局：One-Handed Maces。在 Woo Ping 学 Staves、Daggers（各10s）。**Wands 魔杖**不用学，直接装备就能用 Shoot。低级牧师最重要的武器是魔杖（Lesser Magic Wand / Greater Magic Wand 由附魔制作，或任务奖励）。

## 升级循环（Shadow + 魔杖）
1. 常驻 buff：**Power Word: Fortitude**（1级）给全队，**Inner Fire**（12级）给自己。
2. 单刷：**Power Word: Shield**（6级）→ **Shadow Word: Pain**（4级）→ **Mind Blast**（10级）→ 用**魔杖 Shoot** 打完（不耗蓝，配合 Spirit Tap 回蓝）。1-5级没有魔杖时用 **Smite**。
3. 30级起：**Mind Flay**（天赋）减速 + 输出；36级 **Vampiric Embrace** 组队时给全队回血；45级 **Shadowform**。
4. 组队（Party A 唯一治疗）：优先 **Renew**（8级）/ **Lesser Heal**（1级）/ **Heal**（16级）/ **Flash Heal**（20级）保坦（Paladin），自己只用 SW:P + 魔杖输出保持蓝量；**Psychic Scream**（14级）群体恐惧救场；**Fade**（8级）降仇恨。
5. **Resurrection**（10级）复活队友，省跑尸时间。
6. 职业任务：5级 **In Favor of the Light → Garments of the Light**（Human 牧师治疗 Guard Roberts，奖励布甲）；10级 **Desperate Prayer**（Human/Dwarf 种族技能，Stormwind/Ironforge）；20级 Human 牧师 **Arcane Feedback**、Dwarf **Fear Ward**（本队无）。

## 按等级训练列表（1-60）

| 等级 | 技能 Spell | Rank | 费用(c) | spell_id |
|---|---|---|---|---|
| 1 | Power Word: Fortitude | Rank 1 | 10 | 1243 |
| 4 | Lesser Heal | Rank 2 | 100 | 2052 |
| 4 | Shadow Word: Pain | Rank 1 | 100 | 589 |
| 6 | Power Word: Shield | Rank 1 | 100 | 17 |
| 6 | Smite | Rank 2 | 100 | 591 |
| 8 | Fade | Rank 1 | 200 | 586 |
| 8 | Renew | Rank 1 | 200 | 139 |
| 10 | Lesser Heal | Rank 3 | 300 | 2053 |
| 10 | Mind Blast | Rank 1 | 300 | 8092 |
| 10 | Resurrection | Rank 1 | 300 | 2006 |
| 10 | Shadow Word: Pain | Rank 2 | 300 | 594 |
| 12 | Inner Fire | Rank 1 | 800 | 588 |
| 12 | Power Word: Fortitude | Rank 2 | 800 | 1244 |
| 12 | Power Word: Shield | Rank 2 | 800 | 592 |
| 14 | Cure Disease |  | 1200 | 528 |
| 14 | Psychic Scream | Rank 1 | 1200 | 8122 |
| 14 | Renew | Rank 2 | 1200 | 6074 |
| 14 | Smite | Rank 3 | 1200 | 598 |
| 16 | Heal | Rank 1 | 1600 | 2054 |
| 16 | Mind Blast | Rank 2 | 1600 | 8102 |
| 18 | Desperate Prayer (种族专属，需职业任务) | Rank 2 | 100 | 19236 |
| 18 | Dispel Magic | Rank 1 | 2000 | 527 |
| 18 | Power Word: Shield | Rank 3 | 2000 | 600 |
| 18 | Shadow Word: Pain | Rank 3 | 2000 | 970 |
| 20 | Fade | Rank 2 | 3000 | 9578 |
| 20 | Flash Heal | Rank 1 | 3000 | 2061 |
| 20 | Holy Fire | Rank 1 | 3000 | 14914 |
| 20 | Inner Fire | Rank 2 | 3000 | 7128 |
| 20 | Mind Soothe | Rank 1 | 3000 | 453 |
| 20 | Renew | Rank 3 | 3000 | 6075 |
| 20 | Shackle Undead | Rank 1 | 3000 | 9484 |
| 22 | Heal | Rank 2 | 4000 | 2055 |
| 22 | Mind Blast | Rank 3 | 4000 | 8103 |
| 22 | Mind Vision | Rank 1 | 4000 | 2096 |
| 22 | Resurrection | Rank 2 | 4000 | 2010 |
| 22 | Smite | Rank 4 | 4000 | 984 |
| 24 | Holy Fire | Rank 2 | 5000 | 15262 |
| 24 | Mana Burn | Rank 1 | 5000 | 8129 |
| 24 | Power Word: Fortitude | Rank 3 | 5000 | 1245 |
| 24 | Power Word: Shield | Rank 4 | 5000 | 3747 |
| 26 | Desperate Prayer (种族专属，需职业任务) | Rank 3 | 300 | 19238 |
| 26 | Flash Heal | Rank 2 | 6000 | 9472 |
| 26 | Renew | Rank 4 | 6000 | 6076 |
| 26 | Shadow Word: Pain | Rank 4 | 6000 | 992 |
| 28 | Heal | Rank 3 | 8000 | 6063 |
| 28 | Holy Nova | Rank 2 | 400 | 15430 |
| 28 | Mind Blast | Rank 4 | 8000 | 8104 |
| 28 | Mind Flay | Rank 2 | 400 | 17311 |
| 28 | Psychic Scream | Rank 2 | 8000 | 8124 |
| 30 | Elune's Grace (种族专属，需职业任务) | Rank 2 | 500 | 19289 |
| 30 | Fade | Rank 3 | 10000 | 9579 |
| 30 | Feedback (种族专属，需职业任务) | Rank 2 | 450 | 19271 |
| 30 | Holy Fire | Rank 3 | 10000 | 15263 |
| 30 | Inner Fire | Rank 3 | 10000 | 602 |
| 30 | Mind Control | Rank 1 | 10000 | 605 |
| 30 | Power Word: Shield | Rank 5 | 10000 | 6065 |
| 30 | Prayer of Healing | Rank 1 | 10000 | 596 |
| 30 | Shadow Protection | Rank 1 | 10000 | 976 |
| 30 | Smite | Rank 5 | 10000 | 1004 |
| 32 | Abolish Disease |  | 11000 | 552 |
| 32 | Flash Heal | Rank 3 | 11000 | 9473 |
| 32 | Mana Burn | Rank 2 | 11000 | 8131 |
| 32 | Renew | Rank 5 | 11000 | 6077 |
| 34 | Desperate Prayer (种族专属，需职业任务) | Rank 4 | 600 | 19240 |
| 34 | Heal | Rank 4 | 12000 | 6064 |
| 34 | Levitate |  | 12000 | 1706 |
| 34 | Mind Blast | Rank 5 | 12000 | 8105 |
| 34 | Resurrection | Rank 3 | 12000 | 10880 |
| 34 | Shadow Word: Pain | Rank 5 | 12000 | 2767 |
| 36 | Dispel Magic | Rank 2 | 14000 | 988 |
| 36 | Holy Fire | Rank 4 | 14000 | 15264 |
| 36 | Holy Nova | Rank 3 | 700 | 15431 |
| 36 | Mind Flay | Rank 3 | 700 | 17312 |
| 36 | Mind Soothe | Rank 2 | 14000 | 8192 |
| 36 | Power Word: Fortitude | Rank 4 | 14000 | 2791 |
| 36 | Power Word: Shield | Rank 6 | 14000 | 6066 |
| 38 | Flash Heal | Rank 4 | 16000 | 9474 |
| 38 | Renew | Rank 6 | 16000 | 6078 |
| 38 | Smite | Rank 6 | 16000 | 6060 |
| 40 | Divine Spirit | Rank 2 | 900 | 14818 |
| 40 | Elune's Grace (种族专属，需职业任务) | Rank 3 | 900 | 19291 |
| 40 | Fade | Rank 4 | 18000 | 9592 |
| 40 | Feedback (种族专属，需职业任务) | Rank 3 | 810 | 19273 |
| 40 | Greater Heal | Rank 1 | 18000 | 2060 |
| 40 | Inner Fire | Rank 4 | 18000 | 1006 |
| 40 | Mana Burn | Rank 3 | 18000 | 10874 |
| 40 | Mind Blast | Rank 6 | 18000 | 8106 |
| 40 | Prayer of Healing | Rank 2 | 18000 | 996 |
| 40 | Shackle Undead | Rank 2 | 18000 | 9485 |
| 42 | Desperate Prayer (种族专属，需职业任务) | Rank 5 | 1100 | 19241 |
| 42 | Holy Fire | Rank 5 | 22000 | 15265 |
| 42 | Power Word: Shield | Rank 7 | 22000 | 10898 |
| 42 | Psychic Scream | Rank 3 | 22000 | 10888 |
| 42 | Shadow Protection | Rank 2 | 22000 | 10957 |
| 42 | Shadow Word: Pain | Rank 6 | 22000 | 10892 |
| 44 | Flash Heal | Rank 5 | 24000 | 10915 |
| 44 | Holy Nova | Rank 4 | 1200 | 27799 |
| 44 | Mind Control | Rank 2 | 24000 | 10911 |
| 44 | Mind Flay | Rank 4 | 1200 | 17313 |
| 44 | Mind Vision | Rank 2 | 24000 | 10909 |
| 44 | Renew | Rank 7 | 24000 | 10927 |
| 46 | Greater Heal | Rank 2 | 26000 | 10963 |
| 46 | Mind Blast | Rank 7 | 26000 | 10945 |
| 46 | Resurrection | Rank 4 | 26000 | 10881 |
| 46 | Smite | Rank 7 | 26000 | 10933 |
| 48 | Holy Fire | Rank 6 | 28000 | 15266 |
| 48 | Mana Burn | Rank 4 | 28000 | 10875 |
| 48 | Power Word: Fortitude | Rank 5 | 28000 | 10937 |
| 48 | Power Word: Shield | Rank 8 | 28000 | 10899 |
| 50 | Desperate Prayer (种族专属，需职业任务) | Rank 6 | 1500 | 19242 |
| 50 | Divine Spirit | Rank 3 | 1500 | 14819 |
| 50 | Elune's Grace (种族专属，需职业任务) | Rank 4 | 1500 | 19292 |
| 50 | Fade | Rank 5 | 30000 | 10941 |
| 50 | Flash Heal | Rank 6 | 30000 | 10916 |
| 50 | Inner Fire | Rank 5 | 30000 | 10951 |
| 50 | Lightwell | Rank 2 | 1200 | 27870 |
| 50 | Prayer of Healing | Rank 3 | 30000 | 10960 |
| 50 | Renew | Rank 8 | 30000 | 10928 |
| 50 | Shadow Word: Pain | Rank 7 | 30000 | 10893 |
| 52 | Greater Heal | Rank 3 | 38000 | 10964 |
| 52 | Holy Nova | Rank 5 | 1900 | 27800 |
| 52 | Mind Blast | Rank 8 | 38000 | 10946 |
| 52 | Mind Flay | Rank 5 | 1900 | 17314 |
| 52 | Mind Soothe | Rank 3 | 38000 | 10953 |
| 54 | Holy Fire | Rank 7 | 40000 | 15267 |
| 54 | Power Word: Shield | Rank 9 | 40000 | 10900 |
| 54 | Smite | Rank 8 | 40000 | 10934 |
| 56 | Flash Heal | Rank 7 | 42000 | 10917 |
| 56 | Mana Burn | Rank 5 | 42000 | 10876 |
| 56 | Psychic Scream | Rank 4 | 42000 | 10890 |
| 56 | Renew | Rank 9 | 42000 | 10929 |
| 56 | Shadow Protection | Rank 3 | 42000 | 10958 |
| 58 | Desperate Prayer (种族专属，需职业任务) | Rank 7 | 2200 | 19243 |
| 58 | Greater Heal | Rank 4 | 44000 | 10965 |
| 58 | Mind Blast | Rank 9 | 44000 | 10947 |
| 58 | Mind Control | Rank 3 | 44000 | 10912 |
| 58 | Resurrection | Rank 5 | 44000 | 20770 |
| 58 | Shadow Word: Pain | Rank 8 | 44000 | 10894 |
| 60 | Divine Spirit | Rank 4 | 2300 | 27841 |
| 60 | Elune's Grace (种族专属，需职业任务) | Rank 5 | 2070 | 19293 |
| 60 | Fade | Rank 6 | 46000 | 10942 |
| 60 | Holy Fire | Rank 8 | 46000 | 15261 |
| 60 | Holy Nova | Rank 6 | 2300 | 27801 |
| 60 | Inner Fire | Rank 6 | 46000 | 10952 |
| 60 | Lightwell | Rank 3 | 1500 | 27871 |
| 60 | Mind Flay | Rank 6 | 2300 | 18807 |
| 60 | Power Word: Fortitude | Rank 6 | 46000 | 10938 |
| 60 | Power Word: Shield | Rank 10 | 46000 | 10901 |
| 60 | Prayer of Healing | Rank 4 | 46000 | 10961 |
| 60 | Prayer of Spirit | Rank 1 | 2300 | 27681 |

训练总费用（估算，铜币）：1-10级 2010，11-20级 37500，21-30级 164050，31-40级 352610，41-50级 611200，51-60级 958770。

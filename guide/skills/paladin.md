# Paladin（圣骑士）技能训练与升级循环

所属队伍：Party A（Human）。

> 法术名称、等级、训练费用来自 cmangos classic-db `npc_trainer` + `spell_template`（1.12.1）。**每到偶数级就回训练师**（新技能都在偶数级）。费用单位：铜币 copper（100c = 1s，10000c = 1g）。机器可读：`data/trainers.json`。

## 训练师位置（世界坐标，source=db）

| 训练师 | 地点 | 世界坐标 |
|---|---|---|
| Brother Sammuel | Northshire Abbey | m0 (-8914.6, -215.0, 82.3) |
| Brother Wilhelm | Goldshire（Lion's Pride Inn 旁铁匠铺） | m0 (-9468.1, 109.0, 57.7) |
| Lord Grayson Shadowbreaker | Stormwind（Cathedral of Light） | m0 (-8577.5, 881.5, 106.6) |
| Arthur the Faithful | Stormwind（Cathedral of Light） | m0 (-8573.1, 861.1, 106.6) |
| Katherine the Pure | Stormwind（Cathedral of Light） | m0 (-8564.4, 880.6, 106.6) |
| Azar Stronghammer | Kharanos | m0 (-5586.8, -542.2, 403.6) |
| Brandur Ironhammer | Ironforge（Mystic Ward） | m0 (-4601.6, -896.5, 502.9) |

## 武器技能

开局：One-Handed Maces, Two-Handed Maces。可在 Woo Ping（Stormwind）学 One-Handed / Two-Handed Swords、Polearms；在 Buliwyf Stonehand（Ironforge）学 Axes。升级用双手武器，Two-Handed Swords/Axes 很值得（10s）。

## 升级循环（Retribution，单体）
1. 常驻：**Devotion Aura**（1级）或 **Retribution Aura**（16级）；**Blessing of Might**（4级）给自己（队伍里给盗贼 Might，给牧师 **Blessing of Wisdom**，14级）。
2. 拉怪前上 **Seal of Righteousness**（1级自带）→ 近战 → 打到一半 **Judgement**（4级）把 Seal 打出去 → 再上 Seal。
3. 20级后：**Seal of Command**（天赋）替代 SoR；在 Seal of the Crusader 已 Judgement 后挂 SoC 普攻（经典做法：先 SotC Judgement 给 debuff，再 SoC 打）。
4. 低血量：**Holy Light**（1级/6级 R2），20级 **Flash of Light**（省蓝）；紧急 **Divine Protection**（6级）后喝药/读 Holy Light；10级 **Lay on Hands**。
5. 控制：**Hammer of Justice**（8级，打断施法/逃跑怪）。亡灵/恶魔：**Exorcism**（20级）。群怪：Consecration（天赋，本 build 在 53 级）。
6. 12级 Paladin 职业任务 **The Tome of Divinity**（Human：Brother Wilhelm Goldshire → Duthorian Rall Stormwind，链 1641-1644/1780-1781/1786-1788）奖励 **Redemption**（复活）。20级 **The Tome of Valor**（Party A 路线中 1794/1649-1654 链，奖励 Verigan's Fist 双手锤）。

## 按等级训练列表（1-60）

| 等级 | 技能 Spell | Rank | 费用(c) | spell_id |
|---|---|---|---|---|
| 1 | Devotion Aura | Rank 1 | 10 | 465 |
| 4 | Blessing of Might | Rank 1 | 100 | 19740 |
| 4 | Judgement |  | 100 | 20271 |
| 6 | Divine Protection | Rank 1 | 100 | 498 |
| 6 | Holy Light | Rank 2 | 100 | 639 |
| 6 | Seal of the Crusader | Rank 1 | 100 | 21082 |
| 8 | Hammer of Justice | Rank 1 | 100 | 853 |
| 8 | Parry | Passive | 100 | 3127 |
| 8 | Purify |  | 100 | 1152 |
| 10 | Blessing of Protection | Rank 1 | 300 | 1022 |
| 10 | Devotion Aura | Rank 2 | 300 | 10290 |
| 10 | Lay on Hands | Rank 1 | 300 | 633 |
| 10 | Seal of Righteousness | Rank 2 | 300 | 20287 |
| 12 | Blessing of Might | Rank 2 | 1000 | 19834 |
| 12 | Seal of the Crusader | Rank 2 | 1000 | 20162 |
| 14 | Blessing of Wisdom | Rank 1 | 2000 | 19742 |
| 14 | Holy Light | Rank 3 | 2000 | 647 |
| 16 | Retribution Aura | Rank 1 | 3000 | 7294 |
| 16 | Righteous Fury |  | 3000 | 25780 |
| 18 | Blessing of Freedom |  | 3500 | 1044 |
| 18 | Divine Protection | Rank 2 | 3500 | 5573 |
| 18 | Seal of Righteousness | Rank 3 | 3500 | 20288 |
| 20 | Devotion Aura | Rank 3 | 4000 | 643 |
| 20 | Exorcism | Rank 1 | 4000 | 879 |
| 20 | Flash of Light | Rank 1 | 4000 | 19750 |
| 22 | Blessing of Might | Rank 3 | 4000 | 19835 |
| 22 | Concentration Aura |  | 4000 | 19746 |
| 22 | Holy Light | Rank 4 | 4000 | 1026 |
| 22 | Seal of Justice |  | 4000 | 20164 |
| 22 | Seal of the Crusader | Rank 3 | 4000 | 20305 |
| 24 | Blessing of Protection | Rank 2 | 5000 | 5599 |
| 24 | Blessing of Wisdom | Rank 2 | 5000 | 19850 |
| 24 | Hammer of Justice | Rank 2 | 5000 | 5588 |
| 24 | Redemption | Rank 2 | 5000 | 10322 |
| 24 | Turn Undead | Rank 1 | 5000 | 2878 |
| 26 | Blessing of Salvation |  | 6000 | 1038 |
| 26 | Flash of Light | Rank 2 | 6000 | 19939 |
| 26 | Retribution Aura | Rank 2 | 6000 | 10298 |
| 26 | Seal of Righteousness | Rank 4 | 6000 | 20289 |
| 28 | Exorcism | Rank 2 | 9000 | 5614 |
| 28 | Shadow Resistance Aura | Rank 1 | 9000 | 19876 |
| 30 | Consecration | Rank 2 | 200 | 20116 |
| 30 | Devotion Aura | Rank 4 | 11000 | 10291 |
| 30 | Divine Intervention |  | 11000 | 19752 |
| 30 | Holy Light | Rank 5 | 11000 | 1042 |
| 30 | Lay on Hands | Rank 2 | 11000 | 2800 |
| 30 | Seal of Command | Rank 2 | 200 | 20915 |
| 30 | Seal of Light | Rank 1 | 11000 | 20165 |
| 32 | Blessing of Might | Rank 4 | 12000 | 19836 |
| 32 | Frost Resistance Aura | Rank 1 | 12000 | 19888 |
| 32 | Seal of the Crusader | Rank 4 | 12000 | 20306 |
| 34 | Blessing of Wisdom | Rank 3 | 13000 | 19852 |
| 34 | Divine Shield | Rank 1 | 13000 | 642 |
| 34 | Flash of Light | Rank 3 | 13000 | 19940 |
| 34 | Seal of Righteousness | Rank 5 | 13000 | 20290 |
| 36 | Exorcism | Rank 3 | 14000 | 5615 |
| 36 | Fire Resistance Aura | Rank 1 | 14000 | 19891 |
| 36 | Redemption | Rank 3 | 14000 | 10324 |
| 36 | Retribution Aura | Rank 3 | 14000 | 10299 |
| 38 | Blessing of Protection | Rank 3 | 16000 | 10278 |
| 38 | Holy Light | Rank 6 | 16000 | 3472 |
| 38 | Seal of Wisdom | Rank 1 | 16000 | 20166 |
| 38 | Turn Undead | Rank 2 | 16000 | 5627 |
| 40 | Blessing of Light | Rank 1 | 20000 | 19977 |
| 40 | Blessing of Sanctuary | Rank 2 | 900 | 20912 |
| 40 | Consecration | Rank 3 | 1000 | 20922 |
| 40 | Devotion Aura | Rank 5 | 20000 | 1032 |
| 40 | Hammer of Justice | Rank 3 | 20000 | 5589 |
| 40 | Plate Mail |  | 20000 | 750 |
| 40 | Seal of Command | Rank 3 | 1000 | 20918 |
| 40 | Seal of Light | Rank 2 | 20000 | 20347 |
| 40 | Shadow Resistance Aura | Rank 2 | 20000 | 19895 |
| 42 | Blessing of Might | Rank 5 | 21000 | 19837 |
| 42 | Cleanse |  | 21000 | 4987 |
| 42 | Flash of Light | Rank 4 | 21000 | 19941 |
| 42 | Seal of Righteousness | Rank 6 | 21000 | 20291 |
| 42 | Seal of the Crusader | Rank 5 | 21000 | 20307 |
| 44 | Blessing of Wisdom | Rank 4 | 22000 | 19853 |
| 44 | Exorcism | Rank 4 | 22000 | 10312 |
| 44 | Frost Resistance Aura | Rank 2 | 22000 | 19897 |
| 44 | Hammer of Wrath | Rank 1 | 22000 | 24275 |
| 46 | Blessing of Sacrifice | Rank 1 | 24000 | 6940 |
| 46 | Holy Light | Rank 7 | 24000 | 10328 |
| 46 | Retribution Aura | Rank 4 | 24000 | 10300 |
| 48 | Fire Resistance Aura | Rank 2 | 26000 | 19899 |
| 48 | Holy Shock | Rank 2 | 1170 | 20929 |
| 48 | Redemption | Rank 4 | 26000 | 20772 |
| 48 | Seal of Wisdom | Rank 2 | 26000 | 20356 |
| 50 | Blessing of Light | Rank 2 | 28000 | 19978 |
| 50 | Blessing of Sanctuary | Rank 3 | 1260 | 20913 |
| 50 | Consecration | Rank 4 | 1400 | 20923 |
| 50 | Devotion Aura | Rank 6 | 28000 | 10292 |
| 50 | Divine Shield | Rank 2 | 28000 | 1020 |
| 50 | Flash of Light | Rank 5 | 28000 | 19942 |
| 50 | Holy Shield | Rank 2 | 1260 | 20927 |
| 50 | Holy Wrath | Rank 1 | 28000 | 2812 |
| 50 | Lay on Hands | Rank 3 | 28000 | 10310 |
| 50 | Seal of Command | Rank 4 | 1260 | 20919 |
| 50 | Seal of Light | Rank 3 | 28000 | 20348 |
| 50 | Seal of Righteousness | Rank 7 | 28000 | 20292 |
| 52 | Blessing of Might | Rank 6 | 34000 | 19838 |
| 52 | Exorcism | Rank 5 | 34000 | 10313 |
| 52 | Greater Blessing of Might | Rank 1 | 46000 | 25782 |
| 52 | Hammer of Wrath | Rank 2 | 34000 | 24274 |
| 52 | Seal of the Crusader | Rank 6 | 34000 | 20308 |
| 52 | Shadow Resistance Aura | Rank 3 | 34000 | 19896 |
| 52 | Turn Undead | Rank 3 | 34000 | 10326 |
| 54 | Blessing of Sacrifice | Rank 2 | 40000 | 20729 |
| 54 | Blessing of Wisdom | Rank 5 | 40000 | 19854 |
| 54 | Greater Blessing of Wisdom | Rank 1 | 40000 | 25894 |
| 54 | Hammer of Justice | Rank 4 | 40000 | 10308 |
| 54 | Holy Light | Rank 8 | 40000 | 10329 |
| 56 | Frost Resistance Aura | Rank 3 | 42000 | 19898 |
| 56 | Holy Shock | Rank 3 | 2100 | 20930 |
| 56 | Retribution Aura | Rank 5 | 42000 | 10301 |
| 58 | Flash of Light | Rank 6 | 44000 | 19943 |
| 58 | Seal of Righteousness | Rank 8 | 44000 | 20293 |
| 58 | Seal of Wisdom | Rank 3 | 44000 | 20357 |
| 60 | Blessing of Light | Rank 3 | 46000 | 19979 |
| 60 | Blessing of Sanctuary | Rank 4 | 2070 | 20914 |
| 60 | Consecration | Rank 5 | 2300 | 20924 |
| 60 | Devotion Aura | Rank 7 | 46000 | 10293 |
| 60 | Exorcism | Rank 6 | 46000 | 10314 |
| 60 | Fire Resistance Aura | Rank 3 | 46000 | 19900 |
| 60 | Greater Blessing of Kings |  | 2070 | 25898 |
| 60 | Greater Blessing of Light | Rank 1 | 46000 | 25890 |
| 60 | Greater Blessing of Might | Rank 2 | 41400 | 25916 |
| 60 | Greater Blessing of Salvation |  | 46000 | 25895 |
| 60 | Greater Blessing of Sanctuary | Rank 1 | 2070 | 25899 |
| 60 | Greater Blessing of Wisdom | Rank 2 | 46000 | 25918 |
| 60 | Hammer of Wrath | Rank 3 | 46000 | 24239 |
| 60 | Holy Shield | Rank 3 | 2070 | 20928 |
| 60 | Holy Wrath | Rank 2 | 46000 | 10318 |
| 60 | Redemption | Rank 5 | 46000 | 20773 |
| 60 | Seal of Command | Rank 5 | 2070 | 20920 |
| 60 | Seal of Light | Rank 4 | 46000 | 20349 |

训练总费用（估算，铜币）：1-10级 2010，11-20级 34500，21-30级 142400，31-40级 330900，41-50级 573350，51-60级 1228150。

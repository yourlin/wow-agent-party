# 专业与赚钱（不依赖拍卖行）

> 评分 = 等级×1000 + 平均物品等级×50 + 金币。**一级 = 1000 分，相当于 1000 金的“价值”**，所以永远是**升级 > 装备 > 金币**。专业和赚钱只做“顺手”的部分，不要为了刷钱拖慢升级。
> 所有物品售价来自 cmangos classic-db `item_template.SellPrice`（卖给商人的价格，单位铜币 c；100c=1s，10000c=1g）。配方利润表：`data/crafting_vendor_profit.json`（全部可训练配方：产物售价 − 材料价值，材料按商人售价/可购买材料按买价计）。

## 1. 推荐专业组合

| 角色 | 主专业推荐 | 理由 |
|---|---|---|
| Party A Human Paladin | **Mining + Blacksmithing**（备选 Mining + Skinning） | 铁匠可做 Rough Sharpening Stone / Rough Weightstone 给自己和盗贼加伤害；铜/青铜武器卖商人利润高（见下表）。Human 用剑/锤专精无关专业。 |
| Party A Night Elf Rogue | **Skinning + Mining**（纯采集，最适合 bot） | 盗贼杀野兽多；剥皮不需要寻找资源点，杀完野兽直接 Skin。Pick Pocket 额外拿钱。 |
| Party A Human Priest | **Tailoring + Enchanting** | 裁缝用人型怪掉的 Linen/Wool Cloth 做自己的布甲和 **Linen Bag**（背包空间！）；附魔可分解绿装并制作 **Lesser Magic Wand / Greater Magic Wand**（牧师升级核心武器，Greater Magic Wand 卖店 1535c）。 |
| Party B Dwarf Warrior | **Mining + Blacksmithing** | 自制 Sharpening Stone；Heavy Copper Maul / Rough Bronze Leggings 等卖商人赚钱；矿点坐标见 `data/gather_nodes.json`。 |
| Party B Gnome Mage | **Tailoring + Enchanting**（备选 Tailoring + Skinning） | 同牧师；也可自制魔杖。法师 Conjure Food/Water 让整个 Party B 几乎不花钱买补给。 |

**所有人：First Aid（急救）+ Cooking（烹饪）**。急救是战士/盗贼/法师唯一的战斗外自愈（Linen Bandage 用 1 Linen Cloth），训练师：Goldshire **Michelle Belle**（Physician）、Kharanos **Thamner Pol**（Physician）。烹饪：Goldshire **Tomas**（Cook），Kharanos **Gremlock Pilsnor**；Boar Ribs / Wolf Meat 等可做食物，省钱+Well Fed。

### 专业训练师位置（世界坐标，db）
- Goldshire：Smith Argus（Journeyman Blacksmith）、Adele Fielder（Leatherworker）、Helene Peltskinner（Skinner）、Lee Brown（Fisherman）、Michelle Belle（First Aid）、Tomas（Cook） —— 坐标见 `data/npcs.json` → `Goldshire`。
- Kharanos：Tognus Flintfire（Blacksmith）、Yarr Hammerstone（Mining）、Bronk Guzzlegear（Engineer）、Thamner Pol（First Aid）、Gremlock Pilsnor（Cooking） —— `data/npcs.json` → `Kharanos`。
- Thelsamar：Brock Stoneseeker（Mining Trainer, -5366.9, -3014.9, 319.6）。
- Stormwind / Ironforge：全部专业（`data/npcs.json` → `Stormwind City` / `Ironforge`，按 `subname` 过滤 Tailor/Enchanter/Miner/Herbalist 等）。
- Mining 需要 **Mining Pick**（杂货商/Trade Supplies 有卖），Skinning 需要 **Skinning Knife**。

## 2. 卖商人价格参考（采集品）

| 物品 | 卖店价(c) | 物品 | 卖店价(c) |
|---|---|---|---|
| Copper Ore | 5 | Light Leather | 15 |
| Copper Bar | 10 | Medium Leather | 50 |
| Tin Ore | 25 | Heavy Leather | 150 |
| Tin Bar | 35 | Thick Leather | 300 |
| Bronze Bar | 50 | Light Hide | 50 |
| Silver Ore | 75 | Medium Hide | 125 |
| Iron Ore | 150 | Linen Cloth | 13 |
| Gold Ore | 500 | Wool Cloth | 33 |
| Malachite | 15 | Silk Cloth | 150 |
| Tigerseye | 100 | Peacebloom / Silverleaf | 10 |
| Shadowgem | 250 | Briarthorn / Bruiseweed | 25 |
| Small Lustrous Pearl | 200 | Fadeleaf | 125 |

结论：**低级时单卖原材料很便宜**（铜矿 5c、亚麻布 13c）；把材料做成成品再卖商人能翻几倍：

## 3. 卖商人有利润的低级配方（数据库计算）

| 专业 | 技能 | 产物 | 卖店价(c) | 材料 | 材料价值(c) | 利润(c) |
|---|---|---|---|---|---|---|
| Blacksmithing | 65 | Heavy Copper Maul | 595 | 12 Copper Bar, 2 Weak Flux, 2 Light Leather | 350 | 245 |
| Blacksmithing | 70 | Thick War Axe | 937 | 10 Copper Bar, 2 Weak Flux, 2 Silver Bar, 2 Rough Grinding Stone, 2 Light Leather | 540 | 397 |
| Blacksmithing | 90 | Heavy Copper Broadsword | 1498 | 14 Copper Bar, 2 Weak Flux, 2 Tigerseye, 2 Medium Leather | 940 | 558 |
| Blacksmithing | 105 | Rough Bronze Leggings | 962 | 6 Bronze Bar | 300 | 662 |
| Blacksmithing | 120 | Patterned Bronze Bracers | 807 | 5 Bronze Bar, 2 Coarse Grinding Stone | 270 | 537 |
| Leatherworking | 95 | Light Leather Pants | 599 | 10 Light Leather, 1 Cured Light Hide, 1 Fine Thread | 360 | 239 |
| Engineering | 100 | Flying Tiger Goggles | 408 | 6 Light Leather, 2 Tigerseye | 290 | 118 |
| Tailoring | 45 | Linen Bag | 200 | 3 Bolt of Linen Cloth, 3 Coarse Thread | 150 | 50（更重要是 6 格背包） |
| Enchanting | 70 | Greater Magic Wand | 1535 | 1 Simple Wood, 1 Greater Magic Essence | 38 | 1497（先给牧师/法师自用） |

（Bronze Bar = 1 Copper Bar + 1 Tin Bar 熔炼；Weak Flux / Coarse Thread / Simple Wood 在 Trade Supplies 商人处购买。）

## 4. 不靠拍卖行的低级赚钱方法（按优先级）

1. **任务金币奖励**：每个任务交付都给钱（`quests.json` 的 `reward_money_copper`），按路线做任务就是最大收入；**选奖励时如果没人能用，选卖店价最高的**（`reward_pick.why = highest_vendor_price`）。
2. **卖所有灰色物品（Poor 品质）和用不上的白/绿装**：每次回城清包，修理装备。背包满是最大的浪费 → 尽早买/做 6 格包（Linen Bag）。
3. **Skinning（剥皮）**：杀的野兽顺手剥，Light Leather/Hide 卖店；Westfall（Goretusk/Coyote）、Loch Modan（Mountain Boar/Bear）、Redridge、Wetlands（Crocolisk/Raptor）野兽很多。
4. **盗贼 Pick Pocket**：每个人型怪偷一次（铜币 + 可卖物品），盗贼 16 级 **Pick Lock** 后可开 Lockbox。
5. **法师 Conjure Food/Water**：Party B 战士和法师都不用买吃喝，至少省 1-3 金到 30 级。
6. **节省训练费**：训练费随等级快速上涨（法师 21-30 级约 14 金、31-40 级约 32 金，见 `skills/*.md` 底部）。高等级只学核心技能（主攻法术/治疗/关键技能的新 Rank），不常用的低优先级技能（Dampen Magic、Detect Magic、Slow Fall、Mocking Blow、Disarm 等）可以不学。
7. **不要买**：低级蓝装/白装、宠物、拍卖行物品；20 级前不要攒坐骑（40 级才能骑）。

## 5. 采集点坐标
`data/gather_nodes.json`：按区域列出所有矿点（Copper/Tin/Silver/Iron/Gold）与草药点的世界坐标（cmangos `gameobject` 表，同一时间只有部分刷新）。`skill_required` 字段给出采集所需技能（Copper 1、Tin 65、Silver 75、Iron 125、Gold 155；Peacebloom/Silverleaf 1、Earthroot 15、Mageroyal 50、Briarthorn 70……）。

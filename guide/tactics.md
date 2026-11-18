# 小队（2–5 人）PvE 战斗战术 —— Vanilla 1.12 / cmangos-classic

> 适用：Party A = Human Paladin + Human Rogue + Human Priest；Party B = Dwarf Warrior + Gnome Mage。等级 5→60。
> 机器可读版本：`data/tactics.json`（规则 id 与本文一一对应）。
> 数据来源标注：**[cm]** = cmangos mangos-classic 源码/默认配置（服务器真实行为，最可信）；**[wiki]** = warcraft.wiki.gg / wowpedia；**[wh]** = wowhead classic；**[magey]** = github.com/magey/classic-warrior wiki（1.13 实测，与 1.12 基本一致）；**[经验]** = 社区通用经验，未逐条核实。

---

## 1. 仇恨（Aggro）机制

### 1.1 仇恨半径（cmangos 源码，`Unit::GetAttackDistance`）[cm]

```
leveldif   = playerLevel - mobLevel
leveldif   = max(leveldif, -25)            # 怪比你高 25 级以上不再增长
radius     = DetectionRange(默认 20) - leveldif
radius    += 光环修正（潜行、侦测等）
radius     = max(radius, 5)               # 最小 5 码（近战距离）
radius    *= Rate.Creature.Aggro (默认 1)
宠物（非玩家控制的召唤物）× 0.65
```

- 同级怪：**20 码**；怪每比你高 1 级 +1 码，低 1 级 -1 码。
- 最小 **5 码**（比你低 15 级以上的怪基本只在贴身时才攻击）；最大 **45 码**（20+25）。注意：`creature_template.Detection` 字段可单独改某些怪的基础值（个别精英/巡逻怪更大）。
- wiki 同样给出“同级约 20 码、每级约 1 码、最低 5 码、最高 45 码”，并指出**高度差的权重比水平距离更大**（楼上 4 码的怪可能不仇恨，平地 4 码一定仇恨）[wiki: Aggro_radius]。
- 刷新的怪有 **5 秒**无法被“走近”激活（`CreatureRespawnAggroDelay=5000`）[cm]。
- 计算时用的是**队伍中离怪最近、等级最低者**的视角——低级队员（例如 5 级法师跟 10 级战士）会让怪更远就仇恨。机器人应按**全队最低等级**估算危险半径。

### 1.2 社交仇恨 / 链接（Social aggro）[cm]

cmangos 默认配置：

| 配置 | 默认 | 含义 |
|---|---|---|
| `CreatureFamilyAssistanceRadius` | **5 码** | 怪进入战斗时，**同阵营（faction 相同）**、未在战斗中的怪在 5 码内会被叫来帮忙（若 `creature_template.CallForHelp>0` 则用该值，部分怪更大） |
| `CreatureFamilyAssistanceDelay` | 1.5 s | 呼救反应延迟 |
| `CreatureCheckForHelpRadius` | 5 码 | 战斗中的怪从同伴旁边**跑过**时，5 码内同伴会加入 |
| `CreatureCheckForHelpAggroDelay` | 2 s | 开战后头 2 秒不做“路过求助”检查 |
| `CreatureLinkingAggroDelay` | 2 s | `creature_linking` / spawn_group 链接组在 2 s 后一起激活（营地、Boss 小弟） |
| `CreatureFamilyFleeAssistanceRadius` | **30 码** | 低血逃跑的怪会搜索 30 码内同伴并**跑过去拉来** |
| `CreatureFamilyFleeDelay` | 10 s | 找不到援军时逃跑最长 10 秒 |

结论：cmangos 的“基础社交半径”只有 5 码，但**呼救判断按阵营（faction）而不是种类**，营地常有链接组，逃跑会带人（30 码）。保守估算用 **10 码**作为“同伴半径”。

### 1.3 脱战 / Leash / Evade [cm: CombatManager.cpp]

- 怪能够到你时有 **15 秒 leash 计时器**；你或它造成**直接伤害**就重置。计时器到期且目标离“最后刷新位置”超过 `LeashRadius = 30` 码 → 怪回家（evade，回满血）。
- 怪够不到你（地形、悬崖）时不计时，显示为闪避（evade）状态，**无法对它造成伤害**；超过约 90 码直接脱战。
- 个别怪在 `creature_template.Leash` 有固定拉扯距离。
- 机器人含义：拉怪到安全点的距离不要超过 ~30 码且途中保持伤害；如果怪进入 evade（伤害全部 "Evade"），停止攻击、等它回家，再重拉。

### 1.4 判断“落单”怪（isolated）

对目标 T，统计其他敌对、活着、未战斗的怪 M：

1. `dist(T, M) <= 10` 且 `M.faction == T.faction` → **会被带上**（社交）。
2. `dist(拉怪路径/战斗点, M) <= aggroRadius(M, 全队最低等级) + 3`（3 码缓冲）→ **会被拉到**。
3. 巡逻怪（有 waypoint / 正在移动）：预测 10 秒内路径，若进入第 2 条范围也算危险。
4. 两条都没有 → 落单，可直接拉。有 1 只额外 → 需要 CC 计划（见 §4）；≥2 只额外且全队 < 3 人 → 放弃或用 LoS 拉/分拉。

---

## 2. 拉怪（Pulling）

### 2.1 谁来拉

| 队伍 | 首选拉怪 | 说明 |
|---|---|---|
| B（Warrior+Mage） | Warrior **Charge**（4 级，8–25 码，15 s CD，生成 9 怒[1.12 R1]，晕 1 s）或 **Shoot Gun/Bow/Throw**（远程拉，带回） | 冲锋后战斗在怪原地发生 —— 只有原地周围安全时才冲；否则用远程武器拉回来 |
| A（Paladin+Rogue+Priest） | Paladin 走近（body pull 有风险）或 **Rogue 远程射击/投掷**；Priest **SW:Pain/Smite** 拉也可，但治疗拉怪 = 治疗吃仇恨 | Paladin 在 16 级前没有远程拉手段；Exorcism（20 级，只对 Undead/Demon）、Judgement（10 码）也可当拉怪手段 |
| 有法师时 | 不要让法师用大伤害开怪，除非是“法师单拉 + Frost Nova 交给战士”的计划 | 法师先开 → 战士永远追不上仇恨 |

### 2.2 原则

- **拉到安全点**：先确认战斗点（tank 站位）周围 `aggroRadius+5` 内没有其他怪，再拉。远程拉后后退到已清空区域。
- **LoS 拉（绕墙拉施法怪）**：施法者（Geomancer、Shadowcaster、Mystic）会站着读条。远程打一下后立即退到墙/岩石后，施法怪因视线丢失必须走过来 → 全部聚到 tank 身边。Bot 规则：目标为施法者且 `distance > 10` 时，开怪后移动到 `LoS 断开`点（目标与我之间有障碍物）等待 3 秒。
- **不要拉进人堆**：远程拉回时返回路径不能穿过其他怪的仇恨半径（§1.4 第 2 条按路径检查）。
- **Body pull 风险**：走近激活怪时会同时激活半径内所有怪——只适用于“只有目标在半径内”的情况；不能用于控制拉一只（vanilla 怪没有“只拉一只”的近身方法）。
- **开怪前资源检查**：治疗/法师 mana < 60%（低级可 < 50%）不拉；tank HP < 70% 不拉；战士进战需 0 怒冲锋也可。全队任何人在吃喝时**不拉**。
- **等 CC 就位**：多怪拉之前，CC 施法者先选好目标（法师 Polymorph 目标标月亮/羊），Rogue Sap 必须在**开战前**完成。
- **不要追逃跑的怪进入新怪群**（见 §6.5）。

---

## 3. 仇恨/坦克（Threat）

### 3.1 通用公式 [magey][wiki]

- 1 点伤害 = 1 点仇恨（再乘职业/姿态系数）。
- 治疗：每点**有效治疗 0.5 仇恨**，在所有与治疗者交战的怪之间**平分**。
- 获得能量（怒气/法力）也会产生少量分摊仇恨（不受姿态系数影响）。
- **OT 规则**：近战超过当前仇恨目标 **110%**、远程超过 **130%** 才会转仇恨。Taunt 例外。
- Warrior：Battle/Berserker Stance ×0.8；Defensive Stance ×1.3；Defiance 5/5 再 ×1.15（合计 ×1.495）[magey]。

### 3.2 战士（Party B tank）

| 技能 | 学习 | 仇恨要点 [magey] |
|---|---|---|
| Heroic Strike | 1 | 下一次普攻加伤害 + 固定仇恨（R9 173；低等级小很多）；“排队”技能，怒多时用 |
| Battle Shout | 1 | 每个受影响的队员给少量仇恨（R7 60，分摊到怪）——开场多怪时可以先喊 |
| Charge | 4 | 开怪 |
| Rend | 4 | 流血 DoT，低级时单体主要输出 |
| Thunder Clap | 6 | 伤害 ×2.5 仇恨，Battle Stance，多怪 |
| Hamstring | 8 | 减速，防逃跑 |
| Sunder Armor | 10 | 固定仇恨（R5 261），5 层 30 s；**10 级后单体主要坦克技能** |
| Taunt | 10（Defensive Stance，任务获得） | 10 s CD，使你的仇恨等于最高者并强制 3 s |
| Bloodrage | 10 | 无怒时开战 |
| Overpower | 12 | 目标躲闪后 5 s 内可用，Battle Stance |
| Shield Bash | 12 | 打断 + 仇恨（R3 156） |
| Revenge | 14 | Defensive，格挡/躲闪/招架后 5 s 内可用；性价比最高的仇恨（R6 270） |
| Demoralizing Shout | 14 | 每只怪 43 仇恨，多怪开场 |
| Mocking Blow | 16 | Battle Stance，强制 6 s，2 min CD；Taunt 被抵抗时的后备 |
| Cleave | 20 | 两目标 + 固定额外仇恨 |
| Shield Slam | 40（Prot 天赋） | 高仇恨 |

**远程何时全力输出**：
- 单怪：战士 Sunder ≥ 2 层**或**开战后 ≥ 3 秒（低级无 Sunder 时：Charge 后 2 次普攻/1 次 Rend + 1 次 Heroic Strike）。
- 多怪：只打战士当前目标（骷髅标记）；不要 AoE 直到每只怪都被战士碰过（Thunder Clap/Demoralizing Shout/Cleave）≥ 1 次且已过 3 秒。
- 法师暴击很大（Frostbolt/Fire Blast 暴击可一次超过 130%）：法师当前对该怪仇恨估计 > 战士的 90% 时停止 1 个 GCD 或改用 wand。

### 3.3 Paladin（Party A tank）

- **Righteous Fury**（16 级）：神圣伤害仇恨 +60%（Improved RF 天赋再提高），持续 30 min [wiki][经验]。16 级前 Paladin 坦克只能靠普攻 + Seal of Righteousness（神圣伤害）。
- Seal of Righteousness（1 级）+ Judgement（4 级，10 s CD，10 码）为主。Seal of the Crusader（6 级）提高攻速，配合 Judgement of the Crusader。
- Consecration（20 级，Holy 天赋）为 AoE 仇恨，多怪首选（vanilla 中它是 Holy 天赋第 2 层技能）。
- Blessing of Salvation（26 级）给 Rogue/Priest（降低 30% 仇恨）——**Party A 关键 buff**；Paladin 自己当坦克时**不要**给自己。
- Paladin 治疗也产生 0.5×仇恨（Righteous Fury 不加治疗仇恨）。

### 3.4 Rogue

- 输出仇恨 = 伤害。**Feint**（16 级，10 s CD，20 能量）降低仇恨（R1 约 −150，最高 R5 −800）[wiki 1.12 法术说明][经验]。
- 当前目标的 tank 不是自己、并且自己是第 2 仇恨且差距 < 10%（无仇恨表可估算：Rogue 总伤害 > tank 总伤害 ×0.9）→ Feint。
- **Vanish**（22 级，5 min CD）：清除仇恨并进入潜行，紧急逃生用。
- Evasion（8 级，5 min CD，15 s +50% 躲闪）：Rogue 被怪打时开。

### 3.5 Mage

- 仇恨 = 伤害；Frost Channeling（−10% 冰霜仇恨）、Arcane Subtlety（−20% 奥术仇恨）、Burning Soul（−15% 火焰仇恨，1.12）[wiki]。
- 拿到仇恨时：**Frost Nova**（10 级，8 s 冻结，25 s CD，伤害会提前打破）→ 后退至 ≥ 10 码（离开近战）→ 继续 Frostbolt 但让战士 Taunt。**不要**在冻结怪身上用会打破冻结的伤害除非战士已接手。
- 30 级 Ice Block（天赋）可完全清除威胁。

### 3.6 Priest

- 治疗 0.5 仇恨/点，平分给所有怪。多怪大量治疗时极易拉怪。
- **PW:Shield**（6 级）：施放时产生仇恨（护盾吸收按治疗算的社区经验，数量级与等量治疗相当）[经验，未核实精确值]。加 **Weakened Soul** 15 s，同一目标 15 s 内不能再套盾。
- **Fade**（8 级，30 s CD，10 s）：临时降低仇恨（R1 −55，到 R6 −820），结束后恢复 [wiki 1.12 说明]。被怪攻击时立即 Fade，配合 tank Taunt。
- Silent Resolve（Discipline 天赋）−4%/级 仇恨。
- 战斗开始 3 秒内除非有人 < 40% HP 否则不要加血。

---

## 4. 控制（CC）与多怪

### 4.1 CC 表（vanilla 1.12）

| 职业 | 技能 | 学习 | 持续 | 目标 | 受伤打破 | 备注 |
|---|---|---|---|---|---|---|
| Mage | **Polymorph** | R1 8 / R2 20 / R3 40 / R4 60 | 20 / 30 / 40 / 50 s | Humanoid / Beast / Critter | 是 | 同时只能羊 1 只；羊会快速回血；**不能羊 Undead、Mechanical、Elemental、Demon、Dragonkin、Giant**；1.5 s 施法，30 码 [wiki][wh] |
| Rogue | **Sap** | R1 10 / R2 28 / R3 48 | 25 / 35 / 45 s | Humanoid | 是 | 须潜行、目标**不在战斗**；65 能量；Sap 后 Rogue 仍潜行 |
| Rogue | **Gouge** | 6（R1–R5 至 60） | 4 s（Improved Gouge +0.5/级，最多 5.5 s） | 非 Boss 均可 | 是 | 10 s CD，45 能量，需面前；打断施法；用后需走到背后，否则 Gouge 结束怪立即攻击 Rogue |
| Rogue | **Blind** | 34 | 10 s | 大多数 | 是 | 5 min CD，需 Blinding Powder，10 码 |
| Rogue | Kidney Shot / Cheap Shot | 30 / 26 | 1+1/CP s / 4 s | 非 Boss | 否（stun） | stun 也打断施法 |
| Priest | **Shackle Undead** | R1 20 / R2 40 / R3 60 | 30 / 40 / 50 s | Undead | 是 | 同时 1 只 |
| Priest | **Psychic Scream** | R1 14（R2 28/R3 42/R4 56） | 8 s | 8 码内 2/3/4/5 只 | 受伤可能提前打破 | 30 s CD；**危险：被恐惧的怪乱跑会激活更多怪** |
| Paladin | **Hammer of Justice** | R1 8 / R2 24 / R3 40 / R4 54 | 3 / 4 / 5 / 6 s stun | 非 Boss | 否 | 60 s CD，10 码；可打断施法 |
| Paladin | Turn Undead | 24 | 10 / 15 / 20 s | Undead | 是 | 恐惧，同样乱跑 |
| Mage | **Frost Nova** | R1 10 / R2 26 / R3 40 / R4 54 | 8 s 冻结（root） | 10 码内全部 | 是（约达一定伤害后） | 25 s CD；冻结怪仍可施法！ |
| Mage | Cone of Cold | 26 | 8 s 减速 | 锥形 | — | 10 s CD |
| Warrior | **Intimidating Shout** | 22 | 主目标 8 s 畏缩、周围 5 只恐惧 8 s | 非 Boss | 受伤打破（恐惧部分） | 25 怒，3 min CD；同样乱跑危险 |
| Warrior | Hamstring | 8 | 15 s 减速 | 全部 | — | 防逃跑 |
| Druid | Hibernate（我们队伍没有） | 18 | 20/30/40 s | Beast / Dragonkin | 是 | 参考 |

> 不确定：Polymorph 各级“最高目标等级”在 1.12 DBC 中存在（R1 对高等级怪会抵抗），具体数值未核实；Psychic Scream 1.12 每级的目标数（2/3/4/5）来自记忆。

### 4.2 击杀顺序（Kill order）

1. **治疗者**（Mystic、Seer、Oracle、Shaman 类——会读 Healing Wave / Heal）
2. **控制型施法者**（会 Fear、Net、Polymorph、Frost Nova 的）
3. **高伤害施法者**（Shadowcaster、Geomancer、Pillager —— Fireball/Shadow Bolt）
4. **血量最低 / 快死的**（≤ 20% 先收割，防止逃跑带怪）
5. 远程物理（弓箭手、投掷者）
6. 近战普通怪
7. 最后：被 CC 的怪

CC 选择：**CC 最难打的那个**（血最多/伤害最高但不是治疗者的），或者无法打断的施法者；最先杀治疗者。

### 4.3 CC 维护

- 羊快结束（剩 ≤ 3 s）且当前目标还没死 → 法师重新 Polymorph（羊同一目标会刷新）。
- 羊被打破（AoE、DoT、误伤）→ 法师立即重新羊；若 Polymorph 正在冷却/被打断 → Frost Nova（10 码）或 Rogue Gouge 4 s 缓冲。
- **禁止对 CC 中的怪：** 范围技能（Thunder Clap、Cleave 副目标、Arcane Explosion、Blizzard、Consecration、Holy Nova、Flamestrike）、DoT（SW:Pain、Rend、Rupture、Garrote）、Blade Flurry / Sweeping Strikes 的副目标。
- **Rend/SW:Pain 等 DoT 不要上在将要被羊/Sap 的怪身上**，否则立即打破。
- 恐惧类（Psychic Scream / Intimidating Shout / Turn Undead）只在“周围 30 码内无其他怪”时使用，或作为救命手段。

---

## 5. 打断（Interrupts）

| 职业 | 技能 | 学习 | CD | 消耗 | 射程 | 锁定 |
|---|---|---|---|---|---|---|
| Rogue | **Kick** | 12 | 10 s | 25 能量 | 近战 | 5 s 该系法术 |
| Rogue | Gouge / Kidney Shot / Cheap Shot | 6 / 30 / 26 | — | — | 近战 | 打断当前读条 |
| Warrior | **Shield Bash** | 12 | 12 s | 10 怒 | 近战 | 6 s；需要盾，Battle/Defensive |
| Warrior | **Pummel** | 38 | 10 s | 10 怒 | 近战 | 4 s；Berserker Stance |
| Warrior | Charge/Intercept stun、Concussion Blow（天赋） | | | | | stun 打断 |
| Mage | **Counterspell** | 24 | 30 s | 约 100 mana | 30 码 | 10 s 该系法术 |
| Paladin | **Hammer of Justice** | 8 | 60 s | | 10 码 | stun 打断 |
| Priest | Silence（Shadow 天赋） | ~30 | 45 s | | 20 码 | 5 s |
| Shaman | Earth Shock（无） | 4 | 6 s | | 20 码 | 2 s（参考，Alliance 1.12 无萨满） |

**优先打断**：治疗（Heal / Healing Wave / Lesser Heal / Renew）> 恐惧/控制（Fear、Polymorph、Frost Nova、Net）> 大伤害（Fireball、Shadow Bolt、Lightning Bolt）> 其他。

**时机**：读条已进行 ≥ 50%（或剩 ≤ 0.7 s）时打断，避免白交；治疗读条**一看到就打断**。多个打断者按 CD 轮流（Rogue Kick 先，Warrior Shield Bash 后，Mage Counterspell 留给治疗/危险施法）。

**没有打断时**：
1. **LoS**：远程施法怪对 tank 读条时，tank 后退到障碍物后 → 怪中断读条走过来。
2. **stun**：Hammer of Justice、Kidney Shot、Gouge、Charge。
3. **Frost Nova + 走出射程**不能阻止施法（冻结的怪仍能读条）；但近战怪被冻住后法师可后退。
4. 低级被治疗怪：集火打断后再打掉。

---

## 6. 站位（Positioning）

- **Rogue：背后**。Backstab（4 级）、Ambush、Garrote 需在目标背后；在背后怪无法招架/格挡（正面时会被 parry/dodge，而且被招架会加快怪下次攻击）。距离 ≤ 5 码，角度在目标背后 180° 内（偏差 ≤ 90°）。
- **Warrior / Paladin tank：怪的正面**，让怪背对队伍（避免 Cleave、正面锥形技能打到队友，并让 Rogue 自然站到背后）。拉到后原地停住，不要来回移动。
- **Mage：距目标 20–30 码**（Frostbolt/Fireball 30/35 码，带 Arctic Reach 更远），与其它未战斗怪保持 ≥ 其仇恨半径 + 5。离近战怪 ≥ 10 码（Frost Nova 半径 10 码，冻结后要走出）。
- **Priest：距 tank 15–30 码**（治疗 40 码），距任何敌人 ≥ 10 码（避开 Thunder Clap 类 AoE、怪的 cleave 锥），能看见全队（LoS）。
- **不要站在**：火焰/毒池/暴风雪等地面效果；施法怪 AoE（Arcane Explosion 10 码，Frost Nova 10 码）范围。
- **放风筝（Mage solo）**：Frost Nova → 后退至 ≥ 15 码 → Frostbolt（减速）→ 怪靠近再 Frostbolt/Fire Blast；Frost Nova 冷却中时 Cone of Cold（26）/Blink（20，15 s CD）。
- **逃跑的怪**：vanilla 很多人形怪 ≤ 15% HP 时“runs away in fear”（由数据库脚本决定，Murloc、Gnoll、Kobold、Defias 常见），它会跑到 30 码内同伴处带人。对策：HP ≤ 25% 时预先 Hamstring / 准备 Hammer of Justice / Kidney Shot / Frost Nova / Frostbolt；逃跑开始立即 stun 或 root 并集火；不要追进未清理区域超过 20 码。

---

## 7. 治疗与法力管理

- **饮食阈值**（战后）：mana < 50% 或 HP < 60% → 吃喝；低等级（< 20）喝水 18 s 回满，推荐每 2–3 场一次。全队都满（HP ≥ 90%，mana ≥ 80%）再拉下一组。
- **五秒规则**：施法后 5 秒内法力不按精神回复。Priest/Paladin 不要在小伤害时零碎治疗；能战后补就战后补。
- **PW:Shield**：tank 进战前或吃到大伤害时套；套盾后 Weakened Soul 15 s。低级（6–20）是 Priest 最高效的“治疗”，但费蓝。不对满血且无威胁的人套。
- **Renew**（8 级）适合 tank 持续掉血；Lesser Heal/Heal 补大缺口；Flash Heal（20）应急；Desperate Prayer（Human/Dwarf 种族，10 级）自救。
- **Paladin**：战斗中靠 Seal/Judgement 输出，Party A 里由 Priest 主治疗，Paladin 只在 Priest 被打/没蓝时用 Holy Light/Flash of Light；战后由 Paladin 用 Holy Light 补血节省 Priest 的蓝；Lay on Hands（10 级，60 min CD）救命。
- **Party B 无治疗**：Warrior 靠急救（First Aid 绷带，60 s Recently Bandaged）和吃饭；Mage 战后喝水并 Conjure Food/Water（6/4 级）分给战士。战士 HP < 60% 必须吃。
- 治疗优先级：tank < 40% > 其他人 < 30% > tank < 70% > 其他人 < 60%。自己被打 → PW:Shield 自己 → Fade。

---

## 8. 职业循环（1–60，Vanilla 1.12 技能名）

> 学习等级为训练师可学等级；CD/持续为 1.12 基础值，不计天赋。

### 8.1 Warrior（Dwarf，Party B tank）

- 1：Battle Shout、Heroic Strike；4：Charge、Rend；6：Thunder Clap；8：Hamstring；10：Sunder Armor、Bloodrage、（任务）Defensive Stance + Taunt；12：Overpower、Shield Bash；14：Revenge、Demoralizing Shout；16：Mocking Blow、Shield Block；18：Disarm；20：Cleave、Retaliation；22：Intimidating Shout；24：Execute；26：Challenging Shout；28：Shield Wall；30：（任务）Berserker Stance、Intercept、Slam；32：Berserker Rage；36：Whirlwind；38：Pummel；40：Shield Slam（天赋）/ Mortal Strike（天赋）；50：Recklessness。
- **5–10 级（Battle Stance）**：Battle Shout（无 buff）→ Charge → Rend（怪 > 50% HP 且非 Undead/Elemental/Mechanical）→ 自动攻击 → 怒 ≥ 15 时 Heroic Strike → 怪 ≤ 20% 防逃跑 Hamstring。
- **10–30（Defensive tank）**：Charge（Battle）→ 切 Defensive → Sunder Armor ×2–3 → Revenge（可用就用）→ Sunder 维持到 5 层 → 怒 > 40 Heroic Strike；多怪：Battle Stance Thunder Clap + Demoralizing Shout，然后 Defensive 下 Tab Sunder；Shield Bash 打断。
- **单练/两人时**（Mage 负责输出）也可 Battle Stance：Overpower（目标躲闪后）> Execute（≤ 20%）> Rend > Heroic Strike。
- Bloodrage：开战 0 怒时用（扣血）。Shield Wall/Last Stand：HP < 20%。

### 8.2 Paladin（Human，Party A tank）

- 1：Seal of Righteousness、Holy Light、Devotion Aura；4：Judgement、Blessing of Might；6：Seal of the Crusader、Divine Protection；8：Hammer of Justice、Purify；10：Lay on Hands、Blessing of Protection；12：Redemption；14：Blessing of Wisdom；16：Righteous Fury、Retribution Aura；20：Exorcism、Flash of Light、Consecration（Holy 天赋）、Seal of Command（Ret 天赋）；22：Seal of Justice、Concentration Aura；24：Turn Undead；26：Blessing of Salvation；30：Divine Intervention、Seal of Light；34：Divine Shield；38：Seal of Wisdom；40：Blessing of Kings（天赋）；42：Cleanse；44：Hammer of Wrath；50：Holy Wrath。
- **循环**：Devotion Aura（坦克）/ Retribution Aura 常驻 → 16 级起 Righteous Fury（tank 时常驻）→ Seal of Righteousness（无 Seal 时）→ 近战 → Judgement（10 s CD，10 码）→ 立即重新上 Seal of Righteousness。对付需要更高单体伤害时：Seal of the Crusader → Judgement（上 Judgement of the Crusader）→ Seal of Righteousness/Command。
- 多怪：Consecration（20+，若点天赋）。Undead/Demon：Exorcism（15 s CD）。Hammer of Justice：打断治疗/危险施法或阻止逃跑。
- Buff：Blessing of Might 给 Rogue（Salvation 26 级后给 Rogue/Priest），Wisdom 给 Priest。

### 8.3 Rogue（Human）

- 1：Sinister Strike、Eviscerate、Stealth；4：Backstab、Pick Pocket；6：Gouge；8：Evasion；10：Sap、Slice and Dice、Sprint；12：Kick；14：Garrote、Expose Armor；16：Feint；18：Ambush；20：Rupture、Poisons（任务）；22：Distract、Vanish；26：Cheap Shot；30：Kidney Shot；34：Blind；40：Safe Fall 等；天赋：Riposte、Blade Flurry、Adrenaline Rush、Cold Blood、Hemorrhage。
- 能量：每 2 s +20（≈10/s），上限 100。连击点在目标身上，换目标消失。
- **循环（小队，tank 已在拉）**：等 tank 第 1 次 Sunder / 2 s 后 → 站背后 → 能 Backstab（背后 + 匕首）则 Backstab，否则 Sinister Strike（45 能量）→ 2 CP 时 Slice and Dice（10 级后，无 SnD 或剩 < 2 s）→ 5 CP Eviscerate（目标血少于 Eviscerate 伤害时更早用）→ 目标长时间存活（> 20 s）且不会被 CC 时 Rupture。
- 有能量 ≥ 25 且目标读条 → Kick（12）。被怪打 → Evasion / Feint。
- **潜行开局**（单拉或配合 Sap）：Sap 额外目标 → 主目标 Cheap Shot（26+）或 Ambush/Garrote（背后）。
- 低级（5–10）：Sinister Strike 到 3 CP → Eviscerate；10 级后 SnD。

### 8.4 Priest（Human，Party A healer）

- 1：Smite、Lesser Heal、Power Word: Fortitude；4：Shadow Word: Pain；6：Power Word: Shield；8：Renew、Fade；10：Mind Blast、Resurrection、Desperate Prayer（Human 种族）；12：Inner Fire；14：Psychic Scream、Cure Disease；16：Heal；18：Dispel Magic；20：Flash Heal、Holy Fire、Shackle Undead、Mind Soothe、Feedback（Human 种族）；22：Mind Vision；24：Mana Burn；30：Mind Control、Prayer of Healing、（天赋）Shadowform 在 40；40：Greater Heal。
- **小队循环（治疗为主）**：Fortitude / Inner Fire 常驻 → tank 开怪前 PW:Shield tank（低级）→ 治疗按 §7 阈值 → mana > 70% 且无人需治疗时：SW:Pain（目标预期存活 > 12 s 且不会被 CC）→ Wand（有魔杖时）打主目标；**不用 Mind Blast**（仇恨高、破五秒规则）除非 mana > 80%。
- **单练 / 两人**：SW:Pain → Mind Blast（8 s CD）→ Smite/Wand → PW:Shield 自己。
- 被打：PW:Shield 自己 → Fade → 必要时 Psychic Scream（周围无其他怪时）。

### 8.5 Mage（Gnome）

- 1：Fireball、Frost Armor、Arcane Intellect；4：Frostbolt、Conjure Water；6：Fire Blast、Conjure Food；8：Polymorph、Arcane Missiles；10：Frost Nova；12：Dampen Magic、Slow Fall；14：Arcane Explosion；16：Flamestrike、Detect Magic；18：Remove Lesser Curse、Amplify Magic；20：Blink、Blizzard、Evocation、Fire Ward、Mana Shield；22：Scorch、Frost Ward；24：Counterspell；26：Cone of Cold；28：Conjure Mana Agate；30：Ice Armor（Frost Armor 升级）、Ice Block（天赋）；34：Mage Armor；40：Ice Barrier（天赋）。
- **小队循环（Frost 升级流）**：Frost Armor/Ice Armor + Arcane Intellect 常驻 → 等 tank 仇恨（§3.2）→ Frostbolt 连发（主力，减速）→ 近战时 Fire Blast（8 s CD，瞬发）→ 目标 ≤ 10% 时 Fire Blast/Wand 收尾节省蓝 → mana < 30% 用 Wand。
- **多怪**：第 2 只人形/野兽 → Polymorph；怪贴身 → Frost Nova → 后退 ≥ 10 码；4+ 怪聚在 tank 身上且 tank 仇恨稳定 → Arcane Explosion（贴近）/ Blizzard（20+）；危险读条 → Counterspell（24+）。
- 5–10 级：Fireball（伤害高）开怪仅在 solo 时；组队用 Frostbolt。

---

## 9. 低等级危险怪（Elwynn / Westfall / Dun Morogh / Loch Modan / Redridge / Duskwood）

> 以下为社区经验 + 记忆，数值未逐一核实；技能以 cmangos 数据库为准。

| 怪 | 区域 / 等级（约） | 危险点 | 对策 |
|---|---|---|---|
| Kobold Geomancer | Elwynn（Fargodeep / Jasperlode Mine）7–8 | Fireball、Frost Armor；矿洞里成群、密集 | LoS 拉到矿道拐角；先杀；Kick/Pummel 打断 Fireball |
| Kobold Tunneler / Miner | Elwynn 矿洞 | 矿洞怪密集、刷新快 | 一次只拉 1–2 只，背靠已清理区域 |
| Defias Thug / Footpad / Bandit | Northshire / Elwynn 5–10 | 成对出现 | 落单检查 10 码 |
| Defias Rogue Wizard | Elwynn 9–11 | Fireball、Frost Armor | 优先击杀，LoS 拉 |
| Defias Pillager | Westfall 14–15 | Fireball 高伤害（施法者） | 先杀，打断 |
| Defias Highwayman / Looter / Smuggler | Westfall | 营地链接组，一次 3–4 只 | 拉单只用远程 + 后退 |
| Murloc Streamrunner / Forager / Coastrunner / Oracle / Netter | Elwynn 湖边、Westfall 海岸、Loch Modan | **成群（3–6）**、跑得快、低血逃跑带人；Oracle 治疗/冰箭，Netter 用 Net 定身 | 只从边缘拉；Oracle 先杀并打断；逃跑必 stun |
| Riverpaw Gnoll（Mystic / Overseer / Herbalist） | Westfall / Elwynn 边界 | Mystic 治疗，营地密集 | 先杀 Mystic |
| Redridge Gnoll（Mystic / Poacher / Brute） | Redridge 16–20 | Mystic 治疗+闪电；Poacher 远程；数量大 | LoS 拉，集火 Mystic |
| Harvest Watcher / Harvest Golem / Harvest Reaper | Westfall 13–19 | **Mechanical：不能 Polymorph / Sap / Shackle**，血厚 | 只单拉；不要在群拉时依赖羊 |
| Frostmane Troll Whelp | Coldridge 3–6 | 成群 | — |
| Frostmane Seer | Dun Morogh 8–10 | 施法者（Shaman 类，闪电/治疗） | 先杀 / 打断 |
| Frostmane Shadowcaster | Dun Morogh 9–11 | Shadow Bolt、Curse of Weakness | 先杀，LoS |
| Frostmane Headhunter | Dun Morogh | 远程投掷 | 拉到掩体后 |
| Rockjaw Trogg / Burly Rockjaw Trogg | Coldridge / Dun Morogh | 群居 | — |
| Leper Gnome | Dun Morogh 西南 | 成群 | — |
| Stonesplinter Seer / Shaman / Geomancer（Tunnel Rat） | Loch Modan 13–17 | 施法者 + 治疗 | 先杀，打断 |
| Skeletal Mage / Skeletal Warrior | Duskwood 25+ | **Undead：不能羊，可 Shackle / Turn Undead / Exorcism** | Priest Shackle |
| Elementals（Water / Fire Elemental 等） | 各地 | 不能 Polymorph / Sap / 流血 | — |
| Blackrock Shadowcaster / Renegade | Redridge 20+ | 营地链接，施法 | LoS 拉 |
| 野兽群（Prowler / Wolf / Boar packs） | 各地 | 群居社交，Beast 可羊不可 Sap | 一次 1–2 只 |

**通用**：人形怪普遍会逃跑（≤ 15%）；施法者 + 近战成组时永远先杀施法者；矿洞/营地默认“链接组”，按 3 只以上准备。

---

## 10. 决策规则（摘要，详见 `tactics.json.rules`）

1. 拉怪前：全员 HP ≥ 70%、healer/mage mana ≥ 50%（低级 ≥ 40%），无人在吃喝。
2. 目标周围 10 码内有同阵营怪 → 视为同时拉到；路径经过其他怪仇恨半径 → 换路径或 LoS 拉。
3. 多怪：tank 拿主目标，Mage 羊第 2 只（可羊类型），Rogue Sap 第 3 只（开战前、人形），Priest Shackle（Undead）。
4. 远程/Rogue 等 tank 2 次 Sunder 或 3 秒后全力输出；只打 tank 目标。
5. 任何非 tank 被怪打 → tank Taunt；被打者 Fade/Feint/Frost Nova+后退。
6. 治疗/恐惧读条 → 打断（Kick > Shield Bash/Pummel > Counterspell > Hammer of Justice）。
7. 怪 ≤ 25% 且属可逃跑类型 → 准备 stun/root；开始逃跑 → 立即控制。
8. 禁止对 CC 目标使用 AoE/DoT；CC 剩 ≤ 3 s 且主目标未死 → 重新施放。
9. 恐惧类技能只在周围 30 码无其他怪时使用（或救命）。
10. 怪进入 evade（伤害显示 Evade）→ 停手，等回家后重拉。
11. 队员 HP < 20% 且治疗来不及 → 紧急技能（Lay on Hands、Desperate Prayer、Evasion、Ice Block、Shield Wall、Vanish）。
12. 全灭风险（≥ 3 只怪未控制且 tank HP < 30%）→ 撤退：Rogue Vanish、Mage Frost Nova + Blink、其他人朝已清理方向跑（超过 leash ~30 码 + 15 s 无伤害怪会回家）。

---

## 不确定 / 待验证

- cmangos 默认 `CreatureFamilyAssistanceRadius = 5`，但单个怪的 `CallForHelp` 字段可更大；实际社交范围可能比 5 码大，本文取 10 码保守值。
- 1.12 各 rank 的精确仇恨值（Sunder/HS/Revenge）来自 1.13 实测 [magey]，cmangos 用 `spell_threat` 表，可能略有差异。
- Polymorph 各 rank 最大目标等级、Psychic Scream 各 rank 目标数、Feint/Fade 各 rank 仇恨值、PW:Shield 的施放仇恨为记忆/社区值。
- 低级怪的具体技能（Seer、Oracle 等）以服务器 `creature_ai_scripts` / `creature_spells` 为准。
- 逃跑阈值（15%）由每个怪的脚本定义，不是所有人形怪都会逃。

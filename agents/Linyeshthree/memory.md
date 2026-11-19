# Linyeshthree 的记忆

## 定位
潜行者，北郡小队 A。近战输出；绕到怪背后；负责打断（脚踢）和凿击控制

## 目标
- 少死、多拿经验和金币；按定位把自己的事做好

## 当前参数的理由
BEHIND_TARGET=True（潜行者绕背）、REST_HP=55，均为初始值，未改。

## 教训
- 首次观察（13:45）：技能连发失败多（code 26/70），疑似 base 连击点本地计数不同步，已上报 core；等公共代码改后再看 DPS。

- 14:25：日志显示缺 Sinister Strike/Gouge（需 100 铜，仅 52 铜），code 26 失败可能是未学会技能，已上报 core。

- 16:10：15:42 已学 Sinister Strike，之后仍有 code 26/70 成批失败（原因待主 agent 查）；Gouge 仍缺（100 铜）。60 分钟仅 3 战，经验 95/时，在队伍里、离队长约 76–177 码时会追队。样本不足，不调参。

## 监督指导
- 2026-11-18：DPS 低的原因是公共代码的连击点计数（已提交方案），修好之前不要改 ROTATION/REST_HP。

- 14:55：code 26 基本确认为未学会 Sinister Strike（钱 52 铜 < 100）。凑够钱学技能前不要调 ROTATION；战斗样本仍 <10 场，不调参。
- 2026-11-18 15:00：6 级潜行者一定会 Sinister Strike 1 级，提示缺的是 2 级，所以 code 26 不等于没学会，原因待主 agent 查。你最大的问题是 13:40 后几乎拿不到经验（60 分钟 39），很可能不在队伍里或离击杀点太远，已提公共方案 P7。修好之前不改 ROTATION/REST_HP；下轮重点报告离队长的码数和是否还在队伍里。
- 2026-11-18 17:15：P7 已修（"远程拉怪"标志卡住），经验恢复到 633/时；15:42 学了 Sinister Strike、17:10 学了 Gouge，但 code 26 失败反而增加，原因在公共代码，已提 P14。不要改 ROTATION/REST_HP。

- 17:41：学 Gouge（17:10）后 code 26/70 在 17:10–17:41 没再出现，之前 17:00–17:06 每场成批失败。60 分钟 985 经验/时、11 战、0 死亡。主手武器读不到（背包只有 199 把投掷飞刀）。仍不改 ROTATION/REST_HP。
- 2026-11-18 18:20（监督）：17:25 之后 code 26 为 0 次，这个问题已解决。17:06 后 0 战斗是公共问题 P16。继续不改 ROTATION/REST_HP，恢复战斗后再积累样本。

- 19:10：60 分钟 30 战、0 死亡、526 经验/时、DPS 估算 2.1；code 26 仍成批（非武器/能量问题），公共层待查；新上报重复买 Skinning Knife 空转。仍不改参数。
- 18:45：code 26 在 18:24 后又成批出现（17:25–18:20 为 0），主手 Militia Dagger、energy=100，非缺武器/能量；已再次上报 core。DPS 估算 1.8。继续不改 ROTATION/REST_HP。
- 19:45：code 26/70 仍每场成批，近15分钟 DPS 估算 0.3、18 战仅 6 杀、经验 0；主手/能量正常，根因在公共层，已再上报 high。不改 ROTATION/REST_HP。

- 20:40：对照 spell_fail_codes.json，code 26=EQUIPPED_ITEM_CLASS_MAINHAND（主手武器类型），code 70=NO_COMBO_POINTS；不是距离问题。主手 Militia Dagger 已装备仍失败，已上报 core。60 分钟 62 战 9 杀，多因集火够不到的目标（P23）。仍不改 ROTATION/REST_HP。

- 23:40：60 分钟 3 死，全是单人追队长（780+ 码）途中在同一片区被狼+鱼人围攻致死，复活后原路再走；code 26/70 已消失。已报 core。不改 ROTATION/REST_HP。

- 00:43：已 8 级，23:50 后 0 死亡；近 60 分钟仅 1 战，不满足"≥15 场才调参"，ROTATION/REST_HP 不动。Gouge 偶发 facing 失败（背后绕行相关），待样本。
- 01:13：60 分钟 6 战、0 死亡、581 经验/时；近 15 分钟在主城 0 战，api 93 次/分偏高但已属 P35/P36 范围。不改 ROTATION/REST_HP。

- 01:40：60 分钟 6 战、0 死亡、150 经验/时；01:32 学会 First Aid；api 27 次/分已正常。样本 <15 场，不改 ROTATION/REST_HP。

- 02:15：60 分钟 9 战 0 死亡，code 26/70 与 Gouge 失败均未再出现，经验 313/时（近15分钟 856/时）。样本 <15 场，仍不改 ROTATION/REST_HP。新上报：任务交付目标为物体（Find the Lost Guards）接口交不了。

- 02:44：60 分钟 16 战 0 死亡 562 经验/时。Gouge 控制 Murloc 时 facing/out_of_range 失败 16 次（tactics.py 控制调用，公共层），已上报。role 文件无可调参数，不改 ROTATION/REST_HP。

- 03:10：60 分钟 33 战 0 死 1197 经验/时；Gouge 分控失败已被指挥收录为公共问题，role 文件无可调处，不改 BEHIND_TARGET/REST_HP。

- 03:41：60 分钟 26 战 0 死 931 经验/时，DPS 估算 3.6；Gouge 分控失败属公共层已被收录。仍不改 BEHIND_TARGET/REST_HP。

- 05:10：60 分钟 7 战 0 死 209 经验/时；Gouge 失败已修好（指挥确认），Elixir 消失为 P45。样本 <15 场，不改 BEHIND_TARGET/REST_HP。

- 09:45：9 级，60 分钟 0 战。code 26 重现（128 次），时间上紧随 08:13 自动换装 Feeble Sword，已上报 core（换装应按职业武器类型判断）。role 文件仍无可调参数。

- 10:14：code 26 在近期战斗里未再新增（累计 128 为旧计数），观察一轮；60 分钟 3 战 0 死 960 经验/时，样本 <15 场，不改 BEHIND_TARGET/REST_HP。

- 10:40：监督确认 code 26/70 的 128/86 是 P47 旧计数；不要按 kpi 的 cast_fails 判断。10 级，0 死，不改 BEHIND_TARGET/REST_HP。

- 11:13：10 级，11:05 学会 Sap/Dual Wield/Sprint/Slice and Dice；60 分钟 14 战 0 死 1749 经验/时。cast_fails 里 code 26/70 仍是 P47 旧计数。role 文件无可调参数，不改 BEHIND_TARGET/REST_HP。

- 13:10：60 分钟 6 战 0 死 547 经验/时；12:42–12:52 去 Osric Strang 三次走不动（公共寻路，已被收录）。role 文件无可调处，不改 BEHIND_TARGET/REST_HP。

- 13:40：13:28 死 1 次（单人赶路送信任务途中被 Cutpurse 围攻，P57 公共问题）；仍不改 BEHIND_TARGET/REST_HP。

- 14:13：13:47 终于在暴风城交了 Continue to Stormwind，之后 0 死；60 分钟 3 战，样本不足，不改 BEHIND_TARGET/REST_HP。

- 16:13：5 战 0 死 1345 经验/时；Return to Lewis 已交；16:11 起后端 502 约 2 分钟后重新进入角色。不改 BEHIND_TARGET/REST_HP。

- 17:13：60 分钟 52 战 0 死 1761 经验/时；code 26/70 是 P47 旧计数；Gouge facing 属公共层。不改 BEHIND_TARGET/REST_HP。

- 18:43：11 级，60 分钟 37 战 0 死 1617 经验/时；已转到 Westfall 接任务，攻略计划正常。code 26/70 仍是旧计数，不改 BEHIND_TARGET/REST_HP。

- 19:11：11 级，60 分钟 14 战 0 死 3165 经验/时；code 26/70 仍是 P47 旧计数。样本 <15 场，不改 BEHIND_TARGET/REST_HP。

- 21:43：60 分钟 8 战 0 死 2261 经验/时；21:09 Sinister Strike 单次连续 3 败（主手 Fisherman Knife）后未复现，观察。样本 <15 场，不改 BEHIND_TARGET/REST_HP。

- 22:41：60 分钟 17 战 1 死（P75 营地团灭，非参数问题），cast_fails 正常（现为真实数据）。指挥确认 BEHIND_TARGET/REST_HP 不用改。

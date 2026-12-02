# 进城办事与花钱

## 目标
进城（主要是暴风城）一趟把个人事务办完：卖垃圾、修理、练专业、存取银行、学技能、取任务物品，然后尽快飞回练级区。
花钱按用户规定分级：学技能、施法材料、专业材料直接花；背包、装备先问用户（便宜的包除外）；坐骑只由用户决定。

## 用户规定（权威，代码和本 SOP 冲突时以这里为准）
1. 学技能（职业技能、专业技能、武器技能）**无论多贵都学**。
2. 施法材料、生活技能材料（线、瓶子、布、矿等）**可以直接买**。
3. 买装备（武器、护甲）**先问用户**。
4. 买背包**先问用户**；例外：每格 ≤ 30 银（ASK_SLOT_COPPER）且单价 ≤ 5 金（ASK_PRICE）的包可以自动买。
5. 买坐骑**由用户判断**，bot 不自己决定。
6. 银行背包栏每人买到第 2 格（BANK_SLOTS_OK），再往后先问。
7. 到了暴风城**每个人立刻办自己的事**，不等全队；办完一起用飞行点飞回去继续做任务。

## 识别信号
- 日志 `[指令] 全队回暴风城…`、`[指令] 到暴风城了，先办自己的事`、`[指令] 自己的事办完（N 秒）`。
- `party._swtrip` 存在（phase = move）；control.json 的 `stormwind_back` 决定办完飞去哪或留下。
- 花钱相关：`[待批准] …`、`blocked: 买装备 / 坐骑要先经用户批准`、`学 X 钱不够（…）30 分钟后再试`、`[银行] 买了第 N 格银行背包栏`。
- 修理相关：`_needs_repair` / `_repair_now` 为真，或 `durability_low`；日志 `[修理优先]`、`[P262]`、`经过城镇顺手修理`。

## 做法梯子
1. **去城里**：1500 码内有全队开过的飞行点就飞（_sw_near_fm → _sw_fly_member），否则 3500 码内走路；
   飞失败只试一次就改走路。整趟超过 SW_TRIP_MAX_S（目标 20 分钟；玩家飞一趟暴风城训练、存银行、飞回约 10–15 分钟）放弃。
   进城时机：逢双数级（职业训练）顺带办完所有杂事，不为单件小事专程进城，恢复正常行为。
2. **到了就办自己的事**（_sw_personal，每人在自己的线程里）：
   商人处买配方、卖垃圾、修理 → 用包里和银行的材料练专业（预算 180 秒）→ 银行存取、买银行背包栏 → 穿上升级 → 回商人卖掉银行里取出的没用东西。
   办完记进 `st["done"]`。出错不重试，记日志后照样算办完，保证有进展（原则 2）。
3. **全队的事**（_sw_town）：城里的人都办完、路上的人最多再等 SW_OTHERS_WAIT_S（4 分钟），死的人最多再等 SW_DEAD_WAIT_S（8 分钟）；
   然后分材料、清包存银行、一起练专业（每轮最多 SW_CRAFT_MAX_S = 12 分钟）、处理做出来的装备、
   学职业技能和专业（各最多 SW_TRAIN_ROUNDS = 4 个训练师）、从银行取任务物品。
4. **飞回去**：从 Dungar Longdrink 飞到 SW_BACK_TO（默认 Ariena Stormfeather / Lakeshire），或按 `stormwind_back` 改目的地 / 留下。
5. **兜底**：飞不了就走路；50 分钟总时限到了就放弃，回到正常任务和刷怪。

### 花钱时每一笔怎么判
- 学技能：直接学。class_reserve 先留够职业技能的钱，队友可以 give_gold 凑钱；专业技能用 spare()（扣掉职业技能储备后的钱）。
- 材料 / 施法材料 / 线 / 药水：直接买（buy_thread、craft prepare、buy_healing_potions、group_buy_quest_items）。
- 背包：buy_bag 先挑每格 ≤ 30 银、单价 ≤ 5 金里格数最多的；只有贵的就 approved() 写 `bag:<id>` 进 pending 等用户；
  买前确认换得下（P423），买完留够 class_reserve。
- 装备 / 坐骑：所有 `buy` 最后都过 mcp.py Agent.call，_is_gear / _is_mount 为真就查 `buy:<id>` 是否批准，没批准返回 blocked。
- 银行背包栏：≤ BANK_SLOT_MAX_COST（1 金）且没到第 2 格才买；第 3 格（10 金）不买。
- 修理：总是修，不问。

### 用户怎么批准
bot/approvals.json：`{"pending": {...}, "approved": [...], "denied": [...]}`。用户把 key 从 pending 挪进 approved 就放行，挪进 denied 就不再问。
key 有两种：背包 `bag:<物品 id>`（brain.py approved()），装备 / 坐骑 `buy:<物品 id>`（mcp.py _approval）。同一件事只写一次 pending。

## 取舍
- 修理：路过能修理的商人就修（不等耐久报警）；耐久 < 15% 时先修再追（原则 1 高于原则 3，P109、P292 重开）。
- 进城杂事 vs 经验：进城一趟要有上限，不为一件小事专程长途进城（原则 2、4；P48、P478）。买包专程不该比买包省下的回城次数更贵。
- 等队友 vs 自己先办：个人事务不等；只有分材料、一起学技能、一起飞回去这类需要全队在场的才等，而且有 4 / 8 分钟上限（原则 2、3）。
- 省钱 vs 学技能：学技能优先于一切非必须的购买（用户规定 1）。买包、配方、工具都要留够 class_reserve。
- 被用户规定挡住的购买：不要再专程去（P42），每小时最多记一行日志。

## 放弃 / 升级
- `[待批准]` 写进 approvals.json 后就不再做这件事，继续正常行为；不要每次路过都重新发起行程。
- 整趟超过 50 分钟、或同一训练师 / 商人走不到（_trainer_fail 30 分钟、`N 分钟还没走到，不再等`）：放弃这一项，换下一项或回去练级。
- 坐骑、第 3 格银行背包栏、贵背包、任何装备：只能由用户在 approvals.json 决定，supervisor 不要替用户批。
- 钱够但学不到技能、学完又判「缺技能」：交给 supervisor 查（参考 P8、P89、P90）。

## 代码入口
bot/brain.py：
- `_swtrip_tick`（17100）主流程；`_sw_worker`（16872）队员赶路；`_sw_near_fm`（16861）；`_sw_fly_member`（bot/domains/movement/travel.py）；`_sw_fly_back`（17184）
- `_sw_personal`（17021）个人事务；`_sw_town`（bot/domains/logistics/bags_bank.py）全队的事；`_sw_craft_all`（bot/domains/crafting/sessions.py）；`_sw_quest_items`（bot/domains/questing/quests.py）
- 常量：SW_VENDOR_NAME / SW_TRIP_MAX_S / SW_DEAD_WAIT_S（16780–16785），SW_TRAIN_ROUNDS / SW_OTHERS_WAIT_S（17017–17018），SW_BACK_TO（17180）
- 学技能：`class_reserve`（bot/domains/crafting/sessions.py）、`give_gold`（bot/domains/logistics/bags_bank.py）、`group_train`（4130）、`missing_trainer_ids`（bot/domains/crafting/sessions.py）
- 修理：`town_repair`（11735）、`self_repair_first`（bot/domains/logistics/bags_bank.py）、`repair_first`（bot/domains/logistics/bags_bank.py）
- 审批与背包：`approved`（12855）、ASK_SLOT_COPPER / ASK_PRICE（12840–12841）、`buy_bag`（bot/domains/logistics/bags_bank.py）、`buy_thread`（bot/domains/logistics/bags_bank.py）、
  `group_bag_trip`（12610，17680 重定义）、`_buy_bank_bags`（bot/domains/logistics/bags_bank.py）、BANK_SLOTS_OK / BANK_SLOT_MAX_COST（10626–10627）、`_bank_bag_slots`（bot/domains/logistics/bags_bank.py）、`town_bank`（10830）
- 其它购买：`group_buy_quest_items`（bot/domains/questing/quests.py）、`buy_healing_potions`（20470，清包商人不卖 / 缺货时转 `potion_stop`）、`potion_stop`（20544，P765：城里药水 <3 专程去 250 码内药水商人；入口还有 at_npc「经过城镇」银行后、`_sw_personal` 银行后、`common_tick` 地铁出站）、`potion_vendors`（bot/domains/logistics/bags_bank.py）、`craft_session`（15851，回城练裁缝、做银行包）
bot/mcp.py：`_is_mount`（87）、`_approval`（110）、`_is_gear`（141）、`Agent.call` 里的购买拦截（175–182）
bot/professions.py：`spare`（124）、`todo`（188）、`group_learn`（296，内部 `learn` 373）、`group_buy_tools`（638）、`buy_recipes`（896）、`group_weapon_master`（1036）
已并入：P8、P20、P36、P42、P48、P63、P89、P90、P262、P292、P361、P423、P478。

## 已知的坑
- **P804**：`leader_tick`「装备要修，全队回城修理」发令前，队长 600 码内没有修理商（world 里 roles 含 repair）就写 `party._p360_until = now+1800` 并不发令（日志 `[P804]`），`_repair_now` 保留，等路过修理商时由 `town_repair` 修。原来最近商人 Kixxle 不能修理，每 2 分钟全队去清包一次，还绕过清包退避。入口：bot/brain.py `leader_tick` 的 `broken` 判断。
- **P29 → P36 重开（包、急救）**：第一次修完战士买包失败没重试、没人学急救；重开后包有效，急救仍无效。教训：一次失败要有重试，不要每小时才一次。
- **P36 / P429 / 2026-11-25 用户规定**：法师、战士各花 40 金买 Huge Brown Sack（每格 83 银），另三人只花 8 金买 Heavy Brown Bag（每格 20 银）；
  后来又出现刚买的包被当垃圾卖掉（P429）、买了换不上（P423）。所以改成按每格单价判断，贵的先问。approvals.json 里现在挂着 `bag:4499`（Huge Brown Sack）等用户。
- **P958**：Menethil → 死亡矿井 16 分钟原地反复「不能直飞 Thor」。原因：`_fp_dests`/`_fp_dests_long`（航线缓存）只在内存，bot 每 7–8 分钟重启就丢，P786 过滤失效又选 Shellei → Thor。现在随 `Party.save` 落盘（state 键 `fp_dests`，`_p786_note_dests` 写入时保存）；`maybe_fly` 的 P830ok / P932 另放行三段飞行（落地点 ≤3500 码且其航线缓存里有 ≤2500 码、不在山体内的 d，helper `_p958_next_hop`，日志 `[P958]`）。入口：brain.py `maybe_fly`、`_p786_note_dests`、`Party.__init__/save`。
- **P35 重开（武器大师）**：训练师回应带 error 时没记「教不了」，4 分钟后又专程去；现在写盘到 bot/wm_no.json。
- **P765（药水只在清包商人身上买）**：P487 只在 sell_at 的杂货商身上 list_goods，杂货商不卖药水就不买；暴风城 Keldric Boucher / Charys Yserian 限量 3 瓶（五人抢不够），铁炉堡 Soolie Berryfizz 不限量。现在缺货记 30 分钟（`_P765_OOS`），城里（银行职员 400 码内）药水 <3 就去 250 码内的药水商人（不限量优先），每人 5 分钟最多专程一次。directive 里「去买药水」bot 不执行，别靠 directive。
- **P757（训练师不教按角色整级屏蔽）**：`train_fn` 的 P48 `short` 分支原把「本训练师 id 不在该技能 trainers 里」也写进 `_NO_TEACH[名]["names"]`，导致别的训练师（铁炉堡 Milstaff）22 级内也不去。现在这种情况只记 `[P757]` 日志、不屏蔽；`missing_trainer_ids` 仍只指向 sp.trainers 里的训练师。
- **P89 重开（训练师太远）**：把上限放宽到 2000 码后为不重要的 rank 2 长途跑 Ironforge，进了 Deeprun Tram 丢 55 分钟；收紧放宽条件后有效。
- **P48**：暴风城一趟 1 小时 43 分钟 0 战斗：训练师反复去、等掉队的人、杂事打断长途行程。这是「到了先办个人事、等人有上限」的来源。
- **P42**：被用户规定挡住的专业工具每次「钱够了」还专程去买。专业工具现在不算装备（mcp.py PROF_TOOLS）。
- **P478**：买包专程 2694 码、20 分钟 0 战斗。买包行程要有距离 / 时间上限。
- **P292 重开、P361 重开（修理）**：耐久 2–12% 还在追队；走 433 码只用 47 秒就报「没看到修理商」。现在 < 15% 放宽到 800 码先修，goto 后量实际距离再修。
- **P8**：训练行程被战斗打断也设 10 分钟冷却，队友凑的钱白给。只有真学到或确实没得学才设冷却。

## 和用户规定还没对齐的地方（待 supervisor 立项）
- 学技能等全队：职业技能 / 专业训练在 _sw_town 里，要等城里的人办完、路上的人最多 4 分钟才开始，不是到了就学（规定 7）。
  专业技能受 spare() 限制，钱不够就「30 分钟后再试」，队友只给职业技能凑钱（规定 1「无论多贵都学」）。
- 审批两套 key：背包走 brain.py approved()（`bag:<id>`），装备 / 坐骑走 mcp.py _approval（`buy:<id>`）。
  _is_gear 查不到物品信息时当装备拦下，材料、施法材料可能被误拦并写进 pending（违反规定 2）。
- 银行背包栏第 3 格：代码直接不买，也不写 pending，用户看不到「要不要买」（规定 6 是「先问」）。

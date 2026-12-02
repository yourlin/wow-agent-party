# 背包、银行与物品

## 目标
每个人背包常年留 ≥3 个空格，交任务、拾取、制作都不因为没格子失败。银行要用满：现在用不到的材料、暂时学不了的配方存进去，
银行里的垃圾、任务要的东西、要寄出的东西取出来。背包或银行满了也要有出路，不能「满着等」。

## 识别信号
- 背包：`bag_items()["slots_free"]` ≤2；kpi `bag_used == bag_total`；日志 `[P386] 占格`、`[P386] 背包满且无垃圾可丢`、
  「没有可丢的低价值垃圾，不专程回城」、`[P416] 清包退避中`、`[背包满] … 30 分钟以上`。
- 交任务：服务器返回 `need N free bag slots for the reward`（P239 / P509 / P519）。
- 银行：`deposit` 返回 `no room`；日志 `[P384] 银行满了`、`[银行] 背包和银行都没空格了`、`[银行] 边取边存`。
- 制作：`craft` 返回 `no bag room` / code 119 `TOO_MANY_OF_ITEM`、`[练专业] … 做不了（背包满）`。
- 任务物品在银行：日志「X 0/8（其余在银行），先不去交」（P521 / P526 的 Murloc Fin、Flask of Oil）。

## 做法梯子
背包紧（≤2 格）：
1. 就地丢最不值钱的灰 / 白垃圾到 3 格（`field_drop_junk`，FIELD_FREE=3）。不丢材料、配方、任务物品、食物、绿装。立即生效，不算失败。
2. 没垃圾可丢：丢最便宜的半堆食物（P386 第二步）。每人身上的买来的食物饮料不用多带，法师造的水和面包能补（每人留 1–2 组即可）。仍满就写一次 `[P386] 占格` 日志，进下一步。
3. 300 码内（CLEANUP_NEAR）有商人：顺路清包。卖 `junk_ids`（含穿不上、没队友能穿的白 / 绿装，蓝装留着），
   再卖 `_sell_extra_junk`：没人用得上的配方、做完任务留下的任务物品（卖不掉的直接丢）。
   清包趟腾出 <3 格会设 30 分钟退避（P416）；交任务缺格的那一趟不受退避限制（P519 建议，见已知的坑）。
4. 近处（40 码）有邮箱：把 `bot/mail_out.json` 里本人 `send` 的物品逐件寄给 Linainverse（`mail_out`），寄成一件扣一件；
   多余食物（每人留 2 组吃的、1 组喝的，法师造的不算）也一起寄（`food_surplus`）。
   用户 2026-11-27：**生活技能材料不寄**（`mail_stash` 已停，材料走银行）；**配方只寄两队里有这个专业的人都已学会的**，
   还没学会、技能不够的留着（`_recipe_all_learned`）。
5. 去银行（`group_bank`）：存现在用不到的材料（`_bank_surplus` + `_maker_unused`）、亚麻布多于 2 组的部分、暂时学不了的配方、
   附魔棒。0 格持续 30 分钟（`_bag_stuck`）时不按「专心做任务」暂缓。
6. 兜底：还是满，就让该人在下次进城时必到银行；交任务按 P239 丢最低价值的一件腾格，不为一件奖励等 10 分钟。

生肉 / 蛋（用户 2026-11-28）：bot 不做饭，生肉原来「留给厨师」只会越攒越多（五人背包各 25–36 格）。现在：
还有烹饪配方用得上（对全队烹饪最高者没变灰，`_cook_useful`）的存银行，排在其它材料后面、存到银行剩 4 格就停；
一个配方都用不上的（Small Spider Leg、Sharp Claw、Crag Boar Rib 等）算垃圾卖掉。任务要的、做好的食物不动。

到了银行（每次打开都先跑 `_bank_maint`）：
1. 取出：要寄出的（`mail_out.json` 的 `withdraw`）、任何人手上任务还要的、银行里的垃圾（`_bank_junk`：没人用得上的配方、
   做完任务的任务物品、灰色物品）。
2. 银行空格 < BANK_FREE_KEEP（4）：把最占地方的白色烹饪生料按「数量少的先取」取出来，之后清包时卖掉。
3. 边取边存：取一组（背包 −1、银行 +1）、存一组（背包 +1、银行 −1）交替，最多 80 步。两边都满时先就地丢 1 件垃圾腾 1 格。
   `no room` 只说明这一步存不进，不代表放弃，继续取。
4. 买银行背包栏到第 2 格（BANK_SLOTS_OK=2，每格 ≤1 金），闲置的包放进去；第 3 格（10 金）先问用户。
5. 记下银行快照（`remember_bank`），之后 `bank_moves` 按快照决定取哪些材料出来做东西。

制作（`crafting.py`）：背包 0 格也照样试，材料用掉 / 产物叠堆时服务器能做；返回 `no bag room` 或 `too many` 才停这个配方
（`too many` / `unique` 停 1 小时）。做完能分解的当场分解，做出来没用的卖掉。

## 取舍
- 原则 2（一直有进展）高于「不专程回城」：满包满 30 分钟、或交任务卡在缺格时，可以专程去商人 / 银行。平时只顺路。
- 原则 4（经验）：清包和存仓不截断锁定的来源 / 行程（P111），除非有人 0 格。
- 原则 5（省钱）：买包、买银行栏按「进城办事与花钱」SOP。
- 任务物品（任务要收集的，包括还没接的同等级任务要的）不存银行：服务器任务进度算银行里的，交任务只从背包扣，
  存进去会 `quest not rewardable`。布、矿、草、皮这些制作材料不受这条限制。
- 用户规则「银行要用满」「用不到的生活技能材料存银行」优先于「材料不算垃圾、留在身上交给制作者」：
  自己专业但当前配方都不用的材料存银行（`_maker_unused`）；不是自己专业的材料照旧交给队里的制作者。
- 「银行满」要边取边存，不能整整 60 分钟不去银行（与 P384 冲突，见已知的坑）。
- 用户规则「用不到的配方和多余背包寄给 Linainverse」：只对 `mail_out.json` 里登记的物品生效。2026-11-25 用户改主意，
  三个闲置背包不寄了，放进银行背包栏（`mail_out.json` 的 `_doc`）。没登记的没用配方现在仍被卖掉（见已知的坑）。

## 放弃 / 升级
- 同一人 0 格超过 60 分钟、且银行和商人都去过：交给 supervisor，附 `[P386] 占格` 日志。
- 寄件收件人不存在 / 阵营不对：`mail_out` 记一次就停，交给用户，不反复寄。
- 买第 3 格银行栏、买单价超线的背包：先问用户。
- 想把某类材料改成「可卖」或「可丢」（P525）：先问用户，因为会和「材料存银行」冲突。

## 代码入口
bot/brain.py：
- `field_drop_junk` 3048（FIELD_FREE 3041，CLEANUP_NEAR 3042）；P386 丢半堆食物 3138、`_log_bag_occupancy` 3177；P239 腾奖励格 3193
- `group_cleanup` 3627（P416 退避读 3679、写 3733/3742/3760/3777/3833）
- `_junk_ids` 10327、`_bank_junk` 10432、`_quest_items` 10318、`_quest_bank_take` 10560、`_bank_unskip` 10576
- `_maker_unused` 10597（`_bank_surplus` 10767 里调用，10796）
- `_bank_maint` 10630（BANK_SLOTS_OK / BANK_SLOT_MAX_COST 上方；BANK_FREE_KEEP、`_cook_raw` 紧随其后）、`_bank_bag_slots` 10731
- `town_bank` 10830（P384 10835；调 `_bank_maint` 10922）、`_bankable` 10973 / 11410、`group_bank` 11042（P384 11044）、
  覆盖版 `group_bank` 17718 + `_bag_stuck` 17700
- `equip_bags` 11484、`mail_stash` 11617（STASH_TO="Linainverse" 11586）、`mail_bags` 12962（调用 11189）
- `recipes_to_bank` 12368、`recipe_useless` 12379、`recipes_from_bank` 12399
- `MAIL_OUT` 12406、`mail_out_ids` 12428、`mail_out_withdrawn` 12434、`mail_out` 12446（文件 bot/mail_out.json）
- `_CANT_WEAR` 13373、`_junk_ids_keep_reserved` 15177（覆盖 `Member.junk_ids`）、`_mate_can_wear` 紧随其后
- `_quest_item_done` 15970、`_sell_extra_junk` 15994（调用 16060）、`_buy_bank_bags` 16026
bot/crafting.py：`bank_mem` 481、`bank_names` 490、`remember_bank` 499、`bank_moves` 521；练专业循环 0 格照试 573–592
bot/materials.py：`mail_ok` 40、`mail_out`（另一队材料，邮箱就在旁边才寄）111、`mail_in` 164
已并入：P239、P384、P386、P416、P509、P832；P519 / P522 / P525 只有建议，代码里没有标记。

## 已知的坑
- P832：清包选商人时，修理商（need_rep）偏好把队伍带去铁炉堡 1509 码外（实际走 30 分钟以上），而炉石点旁的旅店老板（带 vendor 标志）只有 1176 码。现在 `group_cleanup`（brain.py 5048 起）远途（>600 码）不偏好远 200 码以上的修理商；炉石可用且家 150 码内有商人时改去那个商人，让 `maybe_hearth` 先读炉石；读完仍 >1000 码且没人 0 格时 30 分钟退避，不全队长途步行。`eta_txt(d, 0.5)` 远途按 0.5 码/秒估时间。日志 [P832]。
- P17 / P46 / P416：清包太勤。每 20 分钟一趟、每趟只腾 1–2 格；`_cleanup_backoff` 原来只写不读。现在 30 分钟退避。
- P519（重开过）：P416 退避挡住了交任务缺格时的清包，Dry Times 连败 27 分钟，最后靠 P239 丢物才交成。
  退避不该管「交任务缺格」这一趟。未实现。
- P522：练专业把背包做满（一次 7 条 code 119）。提案要求制作前 ≥6 空格；但 2026-11-26 用户查法师的布后，
  `crafting.py` 改成 0 格也照做。两者冲突，按用户较新的规则做，code 119 出现就结束这一趟。
- P525（P523 复查时重开，升为中高）：Linyeshfive 64/64 超过 2 小时，51 格是布和线，「没有可丢垃圾，不专程回城」。
  根因是材料不算垃圾、又不触发去银行 / 邮寄。`_bag_stuck` + `_maker_unused` + `_bank_maint` 是后来的出路，P525 本身未标已实现。
- P384：银行 `no room` 后 60 分钟内不再专程存仓。11-26 五个人银行都 24/24 满（多是白色烹饪生料），存全失败；
  `_bank_maint` 才加了取出 / 边取边存。但 `group_bank` 11044 的 60 分钟锁还在，`_bag_stuck` 路径也会被它挡。
- P503：proposals.md 里的 P503 是追队等待（Linyeshtwo 03:50 死），不是背包问题；第 277 轮复查里写的
  「P503 以来的设计内取银行逻辑」指任务物品在银行、要进城取（Flask of Oil / Murloc Fin）。任务收集物别再存银行。
- P721：`mail_out` / `_recipe_member` / 背包邮寄 / `_mail_item` 的 `goto` 邮箱后不检查就 send_mail，被战斗打断会报 not at a mailbox。现在 goto 后 `_mailbox(x, 5)` 复核，没到就不寄并写 [P721] 日志。
- P72：配方邮寄显示「成功」物品还在包里，寄完要核对背包里真的少了。
- P87：清包卖掉了专业工具。`tool_family` 认得的工具不卖不存，附魔棒除外（存银行）。
- 没人用得上的配方：用户说寄给 Linainverse，代码（`_bank_junk`、`_sell_extra_junk`）是卖掉，只有登记在 `mail_out.json` 的才寄。
- P708：银行 no room 冷却。`_bank_full_mark` 写 `bot/bank_full.json`；`_bank_full_until` 开头先看 P710 `_bank_expand`（能扩容就放行，保留不动），到期后用 `bank_memory.json` 各人 `used`（占格，crafting.remember_bank 写）≥ 容量-2 判仍满、延长 24 小时。坑：失败的那趟也会刷新 bank_memory 的 t，所以 t 更新不能当「有人腾出空位」。
- P743：`_junk_ids` 的白色杂物兜底分支把 Healing / Lesser Healing Potion 当杂物卖光。`KEEP_WORDS`（brain.py 13010）加了 "Potion"，所有药水清包不卖（热更新覆盖版 `_junk_ids` 没带旧 actions 的「药水不卖」）。`materials.py` 开战前检查日志现在带药水数量。
- P667：存仓循环（`group_bank` 内 `deposit` 闭包、town_bank 路 `info = m.a.call("bank"...)` 之后的 `for iid in items+food_put`）原来遇到第一个 no room / aren't carrying 就 break，一次进城存 0 组。现在 no room 换下一件试（连续 3 件才停，同一物品不重试），aren't carrying / blocked 跳过；只有一件都没存进去才 `_bank_full_mark`（否则误冷却 60 分钟）。日志 `[P667]`。
- P792：`mail_out` 里 send_mail 按 id 返回 ok 但 item 为空（空信、照扣 30 铜）时，先试一次按物品名；仍为空就把该 iid 记入 `_MAIL_EMPTY_UNTIL` 12 小时不寄（热更新会清空），日志 [P792] 带工具返回原文。根因（服务器为什么不附食物）未查明，需要时按 README「游戏问题反馈」提给 Benilla。
- P818：`mail_out` 到邮箱旁（P721 复核之后）再读一次 inventory，只寄 containers 各包 items 里现在还有的物品（已装备的包不算）；send_mail 报 `you aren't carrying` 的 iid 记入 `_MAIL_EMPTY_UNTIL` 2 小时。日志 `[P818]`。根因推测：goto 期间 equip_bags 装上了包（未证实）。

# 任务推进

## 目标
全队手上一直有一个能做、做得完的任务当目标（focus），做完就近交掉，日志不堵、已完成的不长期挂着。
任务经验占比（KR3）要 ≥0.3；「无任务，全队去刷 X」每小时 ≤1 次。

## 识别信号
- 选目标：`[指令] 当前目标任务改为`、`先帮队友补落后的任务 [X]`、`[P153] … 只差 N 个目标`、`[来源诊断] 本 tick 任务 None（focus None）`、`无任务，全队去刷 X`。
- 日志满：`[腾日志] … 放弃 [X]`、到了 NPC 面前接不了；`[日志压力] … 任务日志 N/20、已完成没交 M 个`。
- 交不掉：`quest not rewardable`、`need N free bag slots for the reward`、`[交任务] … 其余在银行，先不去交`、`[攻略] 没走到攻略坐标`、`[P168/P382] 放弃去 …`。
- 来源找不到：`[来源诊断] … needs 里 否，退避 N 分钟`、`[P459] … 见过的点都被过滤掉了`、`[P212] 任务 N 的需求点走不到`。
- 太高 / 精英：`[X] 的怪 Y 有 N 级，太高，等队伍升级再做`；来源点 100 码内多数是 rank≥1 的怪。
- 跳过：`[任务跳过] [X] 一直完成不了，标记跳过`（写进 `bot/quest_skips.json`）。
- 换片 / 换区：`[换区] (x, y) 一带 15 分钟内 N 次整片落空 … 全队去 X`。
- 顺手打：`[顺手打] N 码外有 X（… [任务] 要的），全队打得过，先过去杀掉`。

## 做法梯子
选目标（每个 tick 由 pick_focus 决定）：
1. 用户指令（`bot/orders.json`）里的任务先做。被停（skip_focus）或在 quest_skips 的这次不选，全被停了才退回下面的选法；步骤带 `force` 才无视停用。
2. 快做完的任务（剩 ≤2 个目标、目标点 700 码内，P153）优先，保持 10 分钟。进度 ≥70% 的任务不应被来源退避挡掉（P527）。
3. 队里持有人数最多、等级合适的未完成任务。排除：只差探索点（交给 group_explore）、湖底目标（P397）、怪比队伍高 >2 级或任务等级高 >2 级（QUEST_ABOVE；5 人都在场时放到 3 级，按 pulling.md 一次拉 1–2 只）、怪都低 5 级以上且 300 码外、交付人 3000 码外（P213）、来源在别的区域走不到（P212）。
4. 帮队友补落后任务：同样过 P213 / P207（低 ≥LAG_LOW_GAP 级不补）/ 1500 码距离过滤。只差一两个目标、只有 1 人落后的任务不当全队目标，等路过再补（P551）。
5. 都没有：去接附近合适等级的新任务（发任务 NPC 800 码内、等级 −3…+2，group_pickup_fit）。
6. 附近也没有：先刷同级怪保持经验，同时把「本区没有安全任务」写进方案，提出换区（见下面「换区」）。不允许 focus 长时间为 None 而不报。

接任务：
1. 接之前 can_take：等级够、日志有空位或有可放弃的。日志满就 make_room：先放已失败的，再放比队伍高 ≥4 级的，再放目标在 1500 码外又只给经验的。已完成的、当前目标、指令里的、任务链中间一环、副本任务不放。放过的 6 小时内不接回来。
2. 日志满又放不掉、或等级不够的人，不算「缺这个任务」，不为他全队回去补接。
3. 接任务前看发任务 NPC 和交付点有没有怪营 / 热死亡点（P488 / P497 / P490）。精英任务本来就是给 3–5 人设计的：全员在场、均级 ≥ 任务等级 −1 时可以当目标，按 pulling.md 单只拉；精英群、高 3 级以上的精英首领、人不齐时不当目标（P554 按此放宽）。
4. 可重复任务交完，奖励物品包里已有或没任务要它，就放弃重接（drop_spare_repeatables），不当 focus（P518）。

交任务：
1. 已完成没交的 ≥4 个（DONE_MAX），或日志 ≥19 且已完成 ≥3，或有一个挂了 40 分钟（log_pressure）：按价值的「不专程去」规则（只给经验、低级、跨区、飞行预算）不拦，安排一趟专门交任务。安全和可达性规则（怪营、热死亡点、步行太远、物体终点失败，_far_hard）照旧拦。
2. 只派「这个人自己已完成、背包里物品够」的人去交（_bag_short，P521）。日志显示完成但物品在银行的，等下次进城取了再交；quest_skips 里标 `bank_unskip` 的，物品凑齐后自动恢复。
3. 奖励放不下（`need N free bag slots`）：先就地丢最低价值垃圾，再 free_reward_slot（丢一组食物饮料），再去商人卖；这一步不受清包退避限制（P519）。仍不行就先交别的不要格子的任务，最多再试 1 次。
4. 同一任务同一人 `not rewardable` ≥2 次：当天不再当交任务目标，除非这人的收集数增加。
5. 长途交付先比较飞行 / 炉石，陆路走不动（同一山脊连续两段走不动）就把该点记为走不到，攻略重试也要读这个记录（P547）。
6. 兜底：留着，下次进城或路过时一并交；在方案里列出「挂着没交」的清单。

来源找不到（交不了、目标不动、刷新点走不到、物品拿不到）：
1. 先查攻略再动手（`agents/round_prompt.md` 第 4 步「任务卡住类方案」）：`guide/data/quests.json` 的 objective_text / ender / sources；`data/classic.db` 的 PrevQuestId、交付人、npc_vendor / creature_loot_template、物体 spawntimesecsmin（负数＝要先触发）；探索点 `bot/quest_triggers.json`；再用 web_fetch 查 wowhead 或 warcraft.wiki.gg。
2. 攻略没写来源的，按 db_item_sources 从掉落表补（掉这个物品的怪和物体）。
3. 见过的点都被过滤掉，改用 DB 刷新点（P459）。被禁圈排除时选圈外下一个刷新簇，不要整个任务退避（P527）。
4. 按查到的真实流程补 bot 缺的步骤。只加冷却、跳过或「不专程去」不算解决。
5. 当目标累计 45 分钟全队进度不涨（STALL_S）：_stall_watch 自动写进 quest_skips，换下一个目标。

顺手打（_opp_hunt）：
1. 队长赶路中（含长途行程），100 码内看到队里未完成任务要的怪（击杀目标或收集物掉落怪），每 3 秒查一次。
2. 打不过的不去：高级 / 稀有 / 精英（_strong_mob）、湖框里、营地危险区里、全队战力评估不是 go。
3. 同一只怪试过一次 180 秒内不再追。全队有人在战斗或正在清场时不触发。

换区：
1. 同一片 15 分钟内 3 次整片落空：region_fallback 把这片 30 分钟不来，去最近的已知同级刷怪点。新点还要查湖框 / 营地、170 码内 4 小时死亡点、路线是否穿湖框（P555，未实现前人工核对）。
2. 本区同级安全任务不够（本区未交、等级合适、来源不在营里 / 水里的任务 <5 个）：在方案里写盘点（各区未交任务数和经验），交给 supervisor / 用户定。
3. 跨大区（经 Ironforge 去 Loch Modan / Wetlands，在 Menethil 坐船去 Darkshore，去 Ashenvale）要用户同意，由用户改 orders；没结论前 bot 不自己搬迁。

## 取舍
- 交任务的安全规则高于日志压力（原则 1 > 4）：怪营、热死亡点、湖框路线一律不去，即使已完成没交 ≥4 个。
- 日志压力高于「不专程去」类价值规则（原则 4 内部）：已完成的任务是最便宜的经验，DONE_MAX 一到就排一趟交任务。
- 快做完的任务高于新任务；但「快做完」的来源在禁圈里时，去圈外的簇，圈外也没有就停用（原则 1 > 4）。
- 用户指令高于 P213 / far_skip 的距离停用，但不高于湖底、quest_skips 和安全规则（原则 1、5）。
- 顺手打让位给撤退、追队和战斗中的队友（原则 1、3 > 4）。
- 停用要有到期或解除条件：skip_focus / far_skip 有时限；quest_skips 是长期的，写原因，能用 bank_unskip 这类条件解除的就带上（README「永久禁止要有解除条件」）。

## 放弃 / 升级
- 同一任务交付失败 2 次、或同一行程 30 分钟 0 进展：停这个任务，写方案，附攻略查到的流程。
- focus 为 None 或「无任务刷怪」持续 30 分钟：写方案，查是哪条过滤把候选全挡掉（看 `[来源诊断]`、`[指令诊断]`）。
- 本区没有安全任务、要跨大区或坐船：交给用户，不写进 directives 自己执行。
- 要放弃用户指令里的任务、或 orders 里 tries 用完：交给用户决定。

## 代码入口
- `bot/brain.py`
  - `_p945_filter` / `_p945_water_pts`（`_my_killers` 前）：pick_focus 无任务刷怪 `known` 的距离上限 + 水域过滤（P945）。
  - pick_focus 原版 4575（count / 太高 / 低级 / QUEST_ABOVE 4606 / P213 4678）；包装版 16415（orders 优先 + _stall_watch 16144 + quest_skips）。
  - follow_route 4217：路线「do」步骤的低等级任务 / 补落后任务（P213 过滤 4365，「先帮队友补落后的任务」4406）。
  - _src_diag_tick 4964（`[来源诊断]`）；leader_tick 5078 内 P459 DB 刷新点兜底 5925、可重复任务放弃 5091。
  - QUEST_LOG_MAX / DROP_TOO_HIGH / LOG_PRESSURE / DONE_PRESSURE / DONE_MAX / DONE_AGE_S 1737–1743；_droppable 1768；make_room 1814；can_take 1832；log_pressure 1840。
  - fit_quests_nearby 1857；group_pickup_fit 1889；group_catch_up 1993；_p490_block 2023；group_fill_missing 2042；group_accept 1695。
  - drop_spare_repeatables 1184（P518 方向）；group_turn_in 3226（_bag_short 10547 在 3277，`[日志压力]` 3285，奖励放不下 3542）；free_reward_slot 3088；_turnin_order 16277。
  - _turnin_camp_risk 14337（P168 / P463 / P467 / P497）；maybe_hearth 2529；trip_locked 157。
  - quest_too_hard 14220（只看怪等级，不看 rank）；lagging_quests 13343；_quest_too_far_abs 13270；_quest_underwater 4549；_needs_explore 15532。
  - region_fallback 14127；_bank_unskip 10576；cur_order 16199；order_step 16340。
  - _opp_names 17785；_opp_target 17805；_opp_hunt 17829（OPP_R=100、OPP_RETRY_S=180、OPP_EVERY_S=3，17780）。
  - `_through_stuck` 17836（P52 + P790：卡点离出发点 <150 码不算路上卡点）。
  - `_p560_park_cluster`（`_avoid_overcap_spots` 后面）：只停一簇不停任务；leader_tick 内 P276 停任务处和「刷新点走不到」处调用（P560）。
- `bot/quests.py`：db_item_sources 369；objective_targets 398；guide_turnin 525（「没走到攻略坐标」约 560）；_turnin_issue 583；skip_quest 173；accept_nearby 122；try_turn_in 270。
- `bot/route.py`：revisit（回头做之前跳过的同级任务）内 `worth()` 调 `_prereq_missing`（P604：前置任务没人交过也不在任务栏就不回头）。
- `bot/questplan.py`：build 160、ensure 227、companions_todo 239、after_turn_in 245（读 `bot/quest_plans.json`）。
- 已并入：P153、P168、P207、P212、P213、P397、P459、P463、P467、P476、P488、P490、P497；DONE_MAX / log_pressure / _bag_short / bank_unskip 是用户 2026-11-25 的要求。
- 长途赶路遇单只低威胁怪：`brain.py` Party `_low_threat`（P167 / P569 / P246 / P927）→ `_travel_skirmish`（只拆 2 人打）；`_travel_fight` 里其它情况才 `_unfollow_all`。P927 把等级门槛从「≤最低−3」放宽到「≤最低−2」。
- 代码里没有标记（未实现或待核）：P518、P519、P521（只做了 _bag_short / bank_unskip 部分）、P526、P527（P153 已让 focus 不为 None，选点仍错）、P547、P554、P555。

## 已知的坑
- P945：无任务刷怪（pick_focus 内 `known` 选点）最后一道 `_p945_filter`：离队长 ≤3000 码，没有放宽到 6000（`[P945]` 日志）；点在 24 小时水中死亡点 100 码内不选；候选连续 900 秒被拒光就停止过滤（降级）。滤光后落到 P607 的「3 分钟无点 → region_fallback 换区」。原因：`ok()` 里 `dist(q, party.anchor)<450` 在队伍离 anchor 7000 码时仍放行远点。未覆盖：leave_capital（有 LEAVE_CAPITAL_MAX）、region_fallback（REGION_MOVE_MAX 1500）。
- P934：group_pickup_fit 和 pick_focus 包装版会调 `_p934_water_risk`，来源怪刷新点 100 码内 24 小时 ≥2 人次水中死亡的任务 30 分钟不选（`[P934]`）；其它接任务入口未覆盖。
- P604：路线第 213 步「接 Alther's Mill」前置 2281 没人做过，revisit 每 2 小时专程炉石回 Lakeshire 失败一次。现在 `route._prereq_missing` 查 `quest_template.PrevQuestId`，前置没人交过也不在任务栏就不回头（日志 `[P604]`）。路线正常前进到这一步仍走原逻辑（2 次失败后跳过）。
- P521（重开升高）：Murloc Poachers 按「队里任一人完成」发全队去交，Linyeshthree 的 Fin 在银行，服务器算完成、交时只扣背包，9 次 `not rewardable`，每 13–14 分钟一次（10 分钟「找不到 NPC」冷却一到就发）。错在只看日志状态、不按每人背包核对。quest_skips + bank_unskip 止住了循环，但任务至今没交成。
- P527（更新后仍中高）：P511 把山坡圈半径改到 200，圈内 12 个刷新点被排除，Battleworn Axe 8/10 的任务整个退避 75 分钟，focus None，全队刷无关怪 1 小时。修了 focus 后，P459 只取「6 个里剩 1 个」，选到 1120 码外湖边，圈外近的簇没进候选。错在禁区和退避按任务整体生效，不按刷新簇。
- P560：P276（路线 150 码内 ≥2 个死亡点 / 行程超时）和「刷新点走不到」原来把整个任务停 90 分钟 / 2 小时，圈外别的簇、同任务别的来源怪没机会选。现在 `_p560_park_cluster`（brain.py，`P560_R=150`）只停该点 150 码内一簇，有备选就不停任务；没备选才按原样停。日志 `[P560]`。其它整任务停用（P174 / P399 / P433 / 有人在清）未改。
- P547（第三次）：Old Jug 链三次吞掉 30–50 分钟。brain 记了「2 小时不去」，quests.py guide_turnin 的攻略重试不读 brain 的 skip 表，每人各试两次；炉石只近 97 码被「要近 ≥300 码」门槛拒了，陆路其实走不通。
- P551：「帮队友补落后任务」选中了 P213 刚判过「别区遗留」的 Wolves（3000+ 码），focus 空转。follow_route 的 lag 路径虽有 P213（_quest_too_far_abs），但目标点查不到距离、或只差 1–2 只仅 1 人落后时仍被选中。现在 `_p551_lag_skip`（brain.py）统一过滤：只 1 人落后且剩 ≤NEAR_DONE_LEFT 个目标（目标点不在 700 码内）、或交任务 NPC >1500 码且目标点查不到 / >1500 码，都不补。follow_route 的 lag 和 pick_focus 的 lag0 两处都用它，日志 `[P551]`。
- P518：可重复任务 Thunderbrew Lager 交完立刻重接、又被放弃，orders 和补落后任务又把 focus 指回去，每次约 3 分钟 0 经验。
- P519：奖励要 2 格，P416 清包退避挡住清包，27 分钟连败 3 次，最后靠 P239 丢物才交成。交任务清包要跳过退避。
- P554：Tharil'zun / Shadow Magic 的来源 100 码内 30 只怪 25 只精英，quest_too_hard 只看等级不看 rank。
- P168 / P463：交物体任务（Rolf's corpse 在 Murloc 村中央）不看怪密度，3 分钟 8 死；之后路线 turnin 步骤又绕过了 P168，补了 P463。每加一个「全队去 NPC」入口都要接 _turnin_camp_risk。
- P526：每人挂 4–5 个已完成没交，3 小时任务经验 0%；起因是多条「不专程去」叠在一起。DONE_MAX / log_pressure 是对它的回应。
- P555：region_fallback 选的新点不查死亡点和湖框，选了离湖西岸四人死点不到 100 码的 Dire Condor。
- supervisor 自己写错过备选点（第 292 轮 directive 让走湖西岸、第 294 轮点名已交完的任务）：点名任务和地点前先核对 `quests_done.json` 和死亡点。
- P513：orders 的 quest 步骤原来刷完物品才在 group_turn_in 被 [高等级区] 拒绝（35 分钟白刷）。现在 cur_order 的 quest 分支先调 `_order_turnin_blocked`（同一个 `_line_high`，缓存 10 分钟），被拒的任务从 left 剔除并写 `[P513]` 日志；全剔除则整步出队（日志仍写「完成」）。步骤带 `"force": true` 不预检。预检用当前位置到交付点的直线，队伍位置变了路线结论可能不同；稀有怪（Vultros）已不算拦路怪。
- P597：锁定行程后目标簇 / 路线才变危险（03:39 刚标「30 分钟不去」，03:40 又锁定去同一簇，路线穿湖框，5 人死；P560 轮换簇路线仍同一片；45 分钟才标跳过）。现在 `_p597_trip_check`（leader_tick 去刷新点行程内，每 60 秒）复查，命中停任务 2 小时；`_p560_park_cluster` 2 小时内停簇 ≥3 次改停任务；`_stall_watch` 有死亡时 15 分钟 / 累计 ≥2 人次提前标跳过。日志 `[P597]`。
- P672：quests.json 没条目的任务（副本任务 386 What Comes Around…，17 次/7 小时选中又被 P212 清掉）过滤器全放行。现在 `brain._p672_dungeon_only(qid)` 用 classic.db 查（ReqItem 掉落怪 / ReqCreature 的刷新点只在 map 0/1 之外 → 副本），`pick_focus` 首个循环和 lag0（补落后）两处都挡，日志 `[P672]`。查不到来源不拦；Type 81 本身不拦。orders 指令路径（cur_order）未加。
- P689：队伍在主城、无任务刷怪 `spots()` 全空时，`[P607] 没有可选点` 每分钟一条、12:53 已连续 27 分钟；主城出口是 `leave_capital`（唯一入口，在兜底探索前），候选被 P653（高等级区 / 24 小时 ≥3 人次死亡圈）滤光。现在 `spots()` 的拒绝原因拆成 超出行程范围 / 10分钟不选 / 坏区 / 卡点 并计数；`leave_capital(relax689)` 无候选时放宽死亡圈（24 小时 ≥3 → 6 小时 ≥3，60 分钟内有死亡的圈、高等级区、坏区不放宽）再选一次，日志 `[P689]`；主城内 P607 诊断降到 10 分钟一条。若仍出不了城，说明候选被高等级区或 60 分钟内死亡圈滤光，要换区 / 等升级。
- P696：「无任务，全队去刷 X」选点的 P625 `_hot` 原来只看 120 分钟 ≥2 / 6 小时 ≥3 人次，Blackrock Renegade 点 48 小时死 10 人次仍被选（最近一次在 10 小时前）。现在加 48 小时长窗口：200 码 ≥5 或 120 码 ≥3 人次不选（队伍最低 <24 级），P645 探索点同一判断；`_recent_deaths_near` 48 小时窗口读 6000 行。日志 `[P625] … 48 小时 ≥5`。freeze_zones.json 的 Blackrock 圈（建议 r≥260 覆盖 (-8848,-2540)）是数据改动，未动，需主 agent 处理。
- P752：无任务刷怪（brain.py 的 `spots(...)`，P607 DB 兜底之后）600/450 圈和 DB 兜底都空时，原来落到「全队探索」，5 次后 P214 整队赶去路线点（一小时零经验）。现在再放宽到 `P752_FAR_R`=2500 码找同级点（其余过滤照旧），`_p752_bad_route` 排除目的地 ≥队伍+4 级区、直线路径有 ≥队伍+10 级区、隔地铁而地铁不可用的点；选中后清 P214 计数，远点（>GRIND_TRIP）先 `maybe_fly`，再走原「去刷 X」+ `_p642_walk`。日志 `[P752]`。入口只有这一处（region_fallback 仍限 1500 码，没改）。
- P787：长途交任务的 `_line_high` 拒绝（brain.py 约 4560 行）和 P786 飞行前终点过滤（约 3735 行）原先只写 `_far_skip`、没写 `_far_hard`，日志压力（skip_ok=False）下「2 小时内不再考虑」被放开，队长放弃刚到的刷怪点又飞回交任务。现在两处都同步写 `_far_hard`（日志 `[高等级区] … 不走这趟` / `[P786]`）。安全类拒绝一律要同时写 far 和 hard。
- P790：队长在主城（Ironforge）时无任务刷怪 / `leave_capital` 候选全空，13 分钟 0 战斗、全队「探索」。原因：`_through_stuck(src, q)` 的「路上卡点」规则把队员在城里自己卡的口袋 (-4841,-1062)（离队长 56 码）当成每个方向路线上的卡点，所有候选（含 1348 码外 Dragonmaw 营）被 `_unreach_near` / leave_capital 的 `_through_stuck` 静默滤光（leave_capital 这一步不写 P653 汇总行，所以看不出）。现在卡点离出发点 <`P790_NEAR_SRC`=150 码不算路上卡点（日志 `[P790]`，每个卡点一次）；远处卡点与「目的地 300 码内」规则不变。入口：`_through_stuck`（被 spots 的 `_unreach_near`、leave_capital、探索点选择共用）。
- P816：补接（`group_fill_missing`）原先不过 pick_focus 的「太高」过滤，Gnogaine（任务等级 27，队伍 23）1 小时被补接 4 次。现在入口 `_p816_skip_fill`（brain.py 约 19308）：quest_too_hard、任务等级 > 队伍 + QUEST_ABOVE、任一人 FILL_GIVEUP 次接不到 → 该任务 2 小时全队不补接（日志 `[P816]`）。`group_pickup_fit` / `group_catch_up` 仍只按人计 FILL_GIVEUP，没套这条。
- P812：orders 的 accept 步骤原来两次发令就耗尽 tries，`left` 为空被写「完成」出队，后面依赖它的步骤全丢（2360 没人接过）。现在 `cur_order` accept 分支：tries 耗尽但 `_order_need_accept` 仍真 → 步骤保留，写 `retry_at`（30 分钟），到点清 tries 重试，`until` 到了才按「超时放弃」出队；出队统一调 `_order_dropped` 写 `bot/orders_dropped.jsonl`，quest / turn_in / accept 步骤出队时若 ids 里仍有没人接过的任务，日志写「放弃（任务 N 没人接过）」而非「完成」。局限：tries 仍按发令次数 +1（没回退 at_npc 的到达结果）。
- P932：两段飞行 + orders 退避。`brain.py` `maybe_fly` 的 P830 落地点检查处：落地点 b 在山体内（Gryth Thurden）但 `party._fp_dests_long[b]`（`_p786_note_dests` 写的 12 小时缓存）里有离目的地 ≤2500 码、不在山体内的起飞点时放行第一段（日志 `[P932] 两段飞行`），第二段走原 P830 放行。b 的航线没读过就仍按原规则不选（坑：要有人先在 b 读过 flight_map）。orders `accept` 步骤 P812 retry_at：第 2 次起 30 分钟升 3 小时（`s["retry_n"]`，日志 `[P932] 步骤第 N 次`）。

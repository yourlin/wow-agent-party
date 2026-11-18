# 机器可读数据说明

所有坐标都是服务器世界坐标：`map`（0 = Eastern Kingdoms，1 = Kalimdor），`x`、`y`、`z`。很多坐标对象还额外带了：
- `zone_guess`：坐标所在的最小 WorldMapArea 矩形（区域边界附近可能判错）
- `pct`：`[pct_x, pct_y]` 地图百分比（和 wowhead / Questie 一样的 0-100 坐标）
- `source`：`db`（cmangos classic-db 刷新点）| `dbc_areatrigger`（客户端 AreaTrigger.dbc）| `quest_poi`（任务 POI 多边形中心）
- `confidence`：`db`（精确的单个刷新点）| `db_centroid`（多个刷新点的聚类中心，配合 `radius`、`spawn_count`、`cluster_count`）| `approx`（近似值）。本数据中没有从百分比反推的坐标（`converted_from_pct`），所以 `z` 都来自数据库；只有 `quest_poi` 类型的 `z` 为 null。

## quests.json —— 任务列表
```
{
  id, name, level, min_level, zone_sort, zone, required_races, required_classes,
  party: ["A"|"B"],            // 路线中会做这个任务的队伍（不在路线中的任务为 []）
  in_route: bool,
  giver: {kind: npc|object|item, id, name, map, x, y, z, source, confidence, zone_guess, pct},
  ender: {kind, id, name, map, x, y, z, ...},
  objectives: [{type: kill|collect|object|talk|explore|deliver|spell_on_npc,
                target, target_id, count,
                sources: [{kind: kill_loot|object_loot, id, name, drop_chance}],   // 仅 collect
                area: {map, x, y, z, radius, source, confidence}}],
  objective_text,              // 游戏内任务目标原文
  prereq, next, exclusive_group, breadcrumb_for,
  xp_full,                     // 满经验（等级差 ≤5 时获得；更高等级会递减）
  reward_money_copper, required_money_copper,
  reward_items: [{id, name, count}],
  reward_choices: [{id, name, type, sell_copper}],
  reward_pick: {Warrior|Paladin|Rogue|Priest|Mage: {item_id, name, why}},  // why=best_stats 或 highest_vendor_price(...)
  reward_spell, flags: ["group/elite (suggested N players)", "scripted_event (explore/escort/script)", "timed Ns", ...]
}
```
`type` 说明：`kill` 击杀；`collect` 收集物品（看 `sources` 掉落来源）；`object` 使用/点击游戏物体；`talk` 与 NPC 对话（或无目标的送信任务，直接找 ender）；`explore` 走到区域（areatrigger）；`deliver` 接任务时获得物品，交给 ender 即可；`spell_on_npc` 对 NPC 施放法术。

## routes.json —— 路线
```
{ "A": { members, segments: [{id, zone, sorts, lv:[min,max], hub, R, until}],
         steps: [ ... ], leftover_active_quests, sim_log: [[segment, est_level_at_end, quests_done]] },
  "B": {...} }
```
步骤（按顺序执行）：
- `{action: "travel", segment, to, hub, dest{map,x,y,z}, notes[], est_level}` 前往下一个区域
- `{action: "accept", quest_id, quest, for:[classes], level, flags, npc, at{map,x,y,z}, est_level}` 接任务（`for` 为可以接的成员职业）
- `{action: "do", quest_id, quest, objective, target, count, at{map,x,y,z,radius}, est_level}` 完成一个目标
- `{action: "turnin", quest_id, quest, npc, at, xp, est_level_after, reward_pick{class: item}}` 交任务
- `{action: "grind", until_level, target, target_id, mob_level, at{...}}` 任务不够时在此刷怪到 `until_level`

bot 用法建议：取第一个未完成步骤为“当前目标”；如果真实等级 < 任务等级 − 3（两人队）/ − 4（三人队）就跳到 grind 或下一条；完成/交付后标记。

## zones.json
`zones[]`：`{worldmaparea_id, map, area_id, name, left, right, top, bottom}`（来自 1.12.1 客户端 WorldMapArea.dbc）。
- `left/right` 是世界 **Y** 坐标范围，`top/bottom` 是世界 **X** 坐标范围。
- `pct_x = (left - y) / (left - right) * 100`，`pct_y = (top - x) / (top - bottom) * 100`
- 反算：`y = left - pct_x/100 * (left - right)`，`x = top - pct_y/100 * (top - bottom)`（`z` 用附近已知刷新点的 z）
- 换算函数：`../tools/coords.py`（`pct_to_world(zone, px, py)`、`world_to_pct(map, x, y)`）。

`taxi_nodes[]`：客户端 TaxiNodes.dbc 的飞行节点（node_id, map, x, y, z, name）。

## talents.json
`classes.<Class>`：`build`、`final_points`、`order[]`（每级一条：level, tree, talent, rank, talent_id, row, col, spell_id）、`trees[]`（完整天赋树：tab 名称、每个天赋的 row/col/max_rank/前置）。

## trainers.json
`<Class>.trainers[]`（npc, npc_id, map, x, y, z），`<Class>.spells[]`（spell_id = 学会的法术 id，trainer_spell_id = 训练师教学法术 id，name, rank, level, cost_copper, trainers[] = 教这个技能的 npc_id）。

## 其他
- `npcs.json`：各枢纽（Goldshire、Kharanos、Stormwind City、Ironforge、Sentinel Hill、Thelsamar、Lakeshire、Darkshire、Menethil Harbor、Auberdine、Astranaar、Booty Bay 等）服务 NPC：roles ∈ innkeeper, flight_master, banker, repair, vendor, class_trainer, profession_trainer, mount_trainer, pet_trainer。
- `flight_masters.json`：所有飞行管理员（faction 12/55/80/… = Alliance，69/474/… 为中立/部落，Thalon/Bragok 等部落飞行员勿用）。
- `gather_nodes.json`：`zones.<Zone>.<Node name>` = `[[map,x,y,z], ...]`；`skill_required`。
- `crafting_vendor_profit.json`：`{prof, skill, recipe, item, count, sell_each, reagents, reagent_value, profit, train_cost}`。

# bot 代码按领域拆分：设计文档（草案）

状态：草案，等用户确认后再动代码。
起草：2026-12-02。下文的数字都是当天在实盘工作区 `/home/ec2-user/wow-agent-party/bot` 实测的结果。

## 1. 为什么要拆

### 1.1 现状

| 文件 | 行数 | 顶层函数 | 不同的 P 编号 | `except Exception` |
|---|---|---|---|---|
| `bot/brain.py` | 29,112 | 666 | 641 | 979 |
| `bot/tactics.py` | 2,696 | 73 | 72 | 66 |
| `bot/lib.py` | 1,602 | 52 | 57 | 44 |
| bot 其余 30 多个模块 | 约 13,500 | | | |

整个 bot 约 4.7 万行，其中 62% 在 `brain.py`。

`brain.py` 内部的情况：

- 超大函数：`leader_tick` 2,045 行，`follower_tick` 911 行，`Party.at_npc` 709 行，`_handle_death_impl` 509 行，`group_turn_in` 486 行，`maybe_fly` 422 行，`_retreat_from` 418 行。`Party` 类一共 1,650 行。
- 靠包装层层叠加：`leader_tick` 在文件里定义了 13 次。第一次是主体（第 7350 行），后面 12 次都是先 `_leader_tick_raw_xxx = leader_tick`，再定义一个新的包一层（清包存银行、跑图顺手打怪、卡住 unstuck、P638、P649、P905、P921、P928、P925、P944、P948、P966）。`follower_tick` 包了 3 次，`hunt`、`pick_focus`、`group_bank`、`group_cleanup`、`group_materials`、`hearth_to_quests`、`bind_inn` 等各定义 2 次，一共 26 处 `noqa: F811`。真正的执行顺序要从文件末尾往前逐层追。
- 全局状态：顶层可变容器（dict / list / set）69 个，大写常量 707 个，挂在角色和小队对象上的动态私有属性（`m._xxx`、`party._xxx`）380 种。为了在热更新后保住这些状态，有 31 处写成 `globals().get(...)`。
- 按关键词粗分顶层函数（只是估计）：后勤（背包、银行、邮寄、商人、飞行、炉石）90 个、3,077 行；生存（溺水、上岸、死亡、撤退）45 个、2,482 行；任务 49 个、1,913 行；编队和跟随 12 个、1,579 行；战斗 25 个、1,066 行；分不出类的 439 个、13,955 行。

### 1.2 这些问题实际造成了什么

- **同一类规则散在各处、互相打架。** 2026-12-02 08:18 到 09:22，四个角色浮在 Wetlands 水塘的水面上游了 40 多分钟出不来。起因是 P114、P317、P367、P840、P394、P929、P506、P753 这些「游泳计时」规则分散在 `tactics.py`、`brain.py`、`lib.py` 三个文件里，一起把人往岸上拽，同时有 P955、P754、P510、P376、P924 五套选上岸点的逻辑轮流改方向，`[P955] 换方向` 日志一共出了 326 次。
- **一个领域概念被写死在十几处。** 「哪里算水里」原来用的是全局常量 57、58.5、60，加上 55、54 这些字面量，分布在三个文件里。给 Wetlands 加一个湖框，要改 10 处。危险区、冻结圈、营地圈、湖框也各有一套自己的判断。
- **「已实现」又「重开」。** `agents/prompts/implement.md` 自己写着：同一类行为在 brain.py 往往有好几个入口，只改一个入口是过去「已实现」又「重开」最常见的原因。
- **出了错看不出来。** 979 处 `except Exception` 大多只记一行日志就继续跑。逻辑写错了表现为「角色行为奇怪」，而不是报错。
- **没有测试。** 仓库里只有 `bot/test_p608.py` 一个测试文件。每次改动只能热更新后看实盘日志，一旦出错就直接影响 5 个在线角色。
- **代码没进版本库。** 实盘工作区相对 `origin/main`：`brain.py` 差 2.7 万行，`lib.py` 差 895 行，`tactics.py` 差 1,253 行，整个工作区有 593 个文件未提交。多个会话和实现 agent 直接在实盘文件上热改。只要改到这三个文件，就只能热更新、开不了 PR。

### 1.3 根本原因

主要在流程，不在某一个人写的代码：

1. `agents/prompts/implement.md` 要求实现 agent「最小改动、沿用现有函数和常量、不要顺手重构」「接到 SOP 列出的代码入口上，不再新开入口」「不要 git commit」。每条方案都在调用点附近加一个 `if`，没有地方可以把同类规则合并起来。
2. 热更新是按模块整体 reload（`bot/hot.py`）。往 `brain.py` 里加代码最省事，新模块还得手动加进 `run.py` 的热更新列表。
3. 想给某个行为插一个前置检查时，最简单的办法是再包一层 `leader_tick`。

所以拆分必须连流程一起改（见第 7 节）。只拆文件不改流程，几周后会长回原样。

## 2. 目标和非目标

**目标**

- 每个领域一个包，对外只暴露少量函数，规则集中在领域里，不散在调用点上。
- `leader_tick` / `follower_tick` 改成一张显式的「行为优先级表」，不再层层包装。
- 领域概念（区域、水域、危险区）只有一份模型，换一个地方只加数据，不改代码。
- 每个领域有场景测试，改完先跑测试再热更新。
- 迁移期间机器人一直在线，每一步都能单独热更新、单独回退。

**非目标**

- 不改游戏行为。拆分本身是纯重构，每一步迁移前后的日志和决策应该一致；行为上的修复另开方案。
- 不换语言、不引入框架，不改 `mcp.py`、`actions.py` 的接口。
- 不一次性重写。整个过程分阶段进行，见第 6 节。
- `bot/roles/*.py`（角色 agent 维护的职业打法）不在这次范围内。

## 3. 领域划分

按「谁拥有这条规则」来划分，参考 `agents/sop/` 里已有的 7 个场景（bags_bank、danger_route、pulling、questing、regroup_retreat、stuck、town_spending）。

| 领域包 | 负责的事 | 主要来源 | 对应 SOP |
|---|---|---|---|
| `world` | 地图、区域、坐标、NPC 和刷新点查询、导航封装。**区域模型**：湖框 / 水域（带各自的水面高度）、营地圈、冻结圈、动态危险区、高等级区，统一成 `Zone` | `world.py`、`danger.py`、`route.py`，`tactics.py` 的 `WET_NOGO` / `WET_Z` / `CAMP_ZONES`，`brain.py` 的 `_route_hazard`、`_p649_zones`、`DYN_CAMP_ZONES`、`freeze_zones.json` | danger_route |
| `survival` | 呼吸和溺水、上岸、深海疲劳、死亡和跑尸、复活虚弱、撤退和脱战 | `tactics.breath_guard`、`_shore_pick`，`brain.py` 的 `_handle_death_impl`、`_retreat_from`、P663 / P964 等，`lib.goto` 里的 P376 / P506 | regroup_retreat（撤退部分） |
| `combat` | 选怪、拉怪、集火、分工、控制、嘲讽、打断、治疗优先级、施法预检 | `tactics.py`、`power.py`、`castgate.py`、`castdiag.py`，`brain.py` 的 `hunt`、`_safe_pull_ents`、`_tapped_by_other` 等 | pulling |
| `party` | 编队和合队、跟随、汇合、等人、长途赶路、落单接人 | `brain.Party` 的跟随 / 汇合方法、`_follow_travel`、P925 / P944 / P948 | regroup_retreat（汇合部分） |
| `movement` | 走路、卡住检测和 unstuck、交通工具、飞行、炉石 | `lib.goto`、`tram.py`、`boat.py`、`brain.maybe_fly`、`maybe_hearth`、P981 / P840 脱困 | stuck |
| `questing` | 选目标任务、接 / 交任务、用户指令（`orders.json`）、护送、副本、放弃和跳过 | `quests.py`、`questplan.py`、`escort.py`、`dungeon.py`，`brain.py` 的 `pick_focus`、`group_turn_in`、`cur_order` | questing |
| `logistics` | 背包、银行和快照、邮寄、商人买卖修理、装备分配、开物品 | `items.py`、`actions.py` 的交易部分，`brain.py` 的 `group_bank`、`group_cleanup`、`mail_stash`、`Party.at_npc` | bags_bank、town_spending |
| `crafting` | 专业、配方、材料计划、急救、开锁、剥皮 | `crafting.py`、`professions.py`、`materials.py`、`lockpick.py`，`brain.py` 里的裁缝 / 急救调度 | town_spending（材料部分） |
| `strategy` | 经验 OKR、编成选择、换区、升级路线 | `xpokr.py`、`route.py` 的选区部分、`roster.py` | 无 |
| `brain`（编排层） | 每个 tick 按优先级表调用各领域的行为；线程、热更新、日志 | `brain.start`、tick 主循环 | |

依赖方向只允许往下：

```
brain（编排）
  ├─ strategy, questing, logistics, crafting
  │     └─ party, combat
  │           └─ survival, movement
  │                 └─ world
  └─ infra：mcp / actions / lib.log / hot / stats
```

下层不 import 上层。需要上层信息时，由编排层把信息作为参数传下去。

## 4. 关键设计

### 4.1 行为优先级表，替换包装链

每个 tick 依次询问一张表里的行为，第一个返回「接管」的行为执行，后面的不再运行。

```python
# brain/behaviors.py
@dataclass
class Behavior:
    name: str                 # "survival.breath"
    roles: set                # {"leader", "follower"}
    every_s: float = 0        # 限频；0 = 每个 tick 都问
    def run(self, ctx) -> bool: ...   # True = 接管本 tick

LEADER = [
    survival.breath,          # 溺水 / 上岸（原 common_tick 里的 breath_guard）
    survival.death,           # 死亡、跑尸、虚弱期
    combat.defend,            # 正在被打
    survival.retreat,         # P638 / P905：打不过就撤
    world.zone_watch,         # P649 / P921 / P928：登记危险区（只记录，返回 False）
    party.regroup,            # P925 / P944：接落单的人
    movement.unstuck,         # 卡住
    questing.orders,          # 用户指令
    logistics.bag_full,       # 背包满：寄、存、清
    crafting.session,         # 练专业
    questing.focus,           # 做任务 / 刷怪（原 leader_tick 主体）
]
```

- 顺序就是优先级，一眼能看清。现在要从文件末尾往前逐层追包装才知道。
- 「只记录、不接管」的行为（比如登记危险区、记轨迹）返回 False，不影响后面的行为。
- 每个行为的耗时和接管次数由编排层统一记日志，日志里能直接看到「这一分钟是谁在控制角色」。上一轮被困在水塘里时，正需要这个信息。
- 迁移期间，表的最后一项是 `legacy.leader_tick`，也就是旧的整条包装链。迁出一个行为，就从旧链里删掉对应的那一层，再把它加进表里。

### 4.2 规则写成数据，不写成散落的 if

每个领域有一个 `rules.py`，规则集中登记：

```python
# survival/rules.py
RULES = [
    Rule("P433", "呼吸条 ≤70% 先垂直上浮", params={"breath_pct": 70, "tries": 4}),
    Rule("P924", "上浮无效后锁定最近陆地", params={"lock_s": 40}),
    Rule("P929", "离岸预算", enabled=False, why="2026-12-02 BREATH_TRUST：没有呼吸条不算预算"),
    ...
]
```

- 一条规则带编号、一句话原因、参数、开关和期限。`agents/sop/README.md`「灵活规则的写法」要求的期限和解除条件也写在这里。
- 代码里用 `R("P433").params["breath_pct"]` 读取，不再出现字面量。
- 看板可以直接列出某个领域现在有哪些规则、哪些关掉了、哪些到期了。
- supervisor 立新方案时先查同领域的规则表，避免再出现 8 条游泳计时规则同时生效的情况。

### 4.3 领域模型：先从 `Zone` 开始

```python
# world/zones.py
@dataclass(frozen=True)
class Zone:
    id: str                       # "lake:everstill"、"lake:wetlands-pond-1"、"camp:defias-moonbrook"
    kind: str                     # lake / camp / freeze / dynamic / highlevel
    map: int
    shape: Rect | Circle
    surface_z: float | None = None   # 水域专用
    land_z: float | None = None
    until: float | None = None       # 临时区的到期时间
    source: str = ""                 # 哪条 P 规则或哪次死亡登记的

def zones_at(map_id, pt, kinds=None) -> list[Zone]: ...
def in_water(map_id, pt) -> bool: ...          # 替换 in_wet_nogo / p510_wet_pt / mob_in_water / in_wet_water
def route_hazard(map_id, path, ignore=()) -> str | None: ...
```

- 静态数据放 `world/zones.json`，动态区（死亡登记、冻结圈）放运行时状态，两者用同一个类型。
- 现在的 `WET_NOGO`、`WET_Z`、`CAMP_ZONES`、`DYN_CAMP_ZONES`、`freeze_zones.json` 和 P649 / P921 / P928 登记的圈，都收进这一个模型。

其他领域模型按迁移顺序逐个加：`Breath`（呼吸状态）、`QuestFocus`、`BagState`、`BankSnapshot`。

### 4.4 状态：从动态属性收进领域状态

现在有 380 种 `m._xxx` 动态属性。迁移后每个领域在角色上只挂一个状态对象：

```python
m.state.survival.swim_since
m.state.survival.shore_ban
```

- 状态对象用 `types.SimpleNamespace` 或普通 dict，不用自定义类。原因是热更新后自定义类会换成新的类对象，旧实例就要像现在 P385 那样手动改 `__class__`。
- 离开某个场景（比如上岸）时，由领域自己的 `reset()` 统一清空，不再像 `breath_guard` 那样一行行写 20 个 `m._xxx = None`。

### 4.5 热更新

`bot/hot.py` 的机制保持不变，只做三处调整：

1. 热更新列表改为自动发现：`run.py` 把 `bot/domains/` 下的所有模块都加进去，不再手动维护。
2. 重载顺序按依赖从下往上：先 `world`，最后 `brain`。现在是按列表顺序。
3. 调用方一律写 `survival.breath.run(ctx)` 这种「模块.函数」形式，不用 `from x import f`。否则重载以后，调用方手里还是旧函数。

`lib.py` 现在不能热更新，改了要用 `safe_restart.py` 重启。迁移时把 `goto` 里的游泳停步、交手判断这类业务规则移到 `survival` / `movement`，`lib.py` 只留 MCP 调用和日志这些基础设施，以后改业务规则就不用重启了。

### 4.6 错误处理

- 编排层给每个行为包一层 try/except。一个行为出错会记录完整堆栈，并把这个行为暂停 5 分钟，其他行为照常运行，角色不会停下。
- 领域内部不再到处写 `except Exception: pass`。只在调用外部系统（MCP、namigator 导航）的地方捕获具体的异常。
- 同一个行为 1 小时内报错 3 次以上，写进 `supervisor/kpi.json`，下一轮 supervisor 能看到。

## 5. 测试

- 用假角色做场景测试，做法和 2026-12-02 测 `breath_guard` 时一样：`FakeAgent` 记录发出的 MCP 调用，`FakeStatus` 给出 `status` 的返回，测试断言「接管 / 不接管」和发出的调用。
- 每个领域至少覆盖它 SOP 里写的「已知的坑」。例如 survival 要测：水面游 40 分钟不接管、呼吸 50% 先上浮、刚浮上来游向岸、疲劳条在掉回岸、在 Everstill 和 Wetlands 两种水面高度下判断都对。
- 从 `run.log` 和 `deaths.jsonl` 回放：挑出过去的死亡和卡住事件，把当时的状态存成测试数据。修一个 bug 就加一条回放测试。
- 测试用 bot 的解释器跑（`/home/ec2-user/.local/share/uv/python/cpython-3.12-linux-aarch64-gnu/bin/python3.12 -m pytest bot/tests`），实现 agent 提交前必须通过。

## 6. 迁移计划

用「绞杀」的方式：新代码一块块接管，旧代码一块块删掉，任何时候机器人都在跑。

### 阶段 0：先把代码收进版本库（前提，约半天）

- 把实盘工作区的改动整理提交进 `main`。593 个未提交文件里大部分是运行数据，先补 `.gitignore`，再按文件提交代码。
- 这一步要所有会话和实现 agent 暂停改 `bot/` 大约 1 小时，需要用户安排时间。
- 完成标准：`git diff origin/main -- bot/*.py` 为空。

### 阶段 1：骨架（约半天）

- 建 `bot/domains/` 和第 3 节列出的各个包、`brain/behaviors.py`、`rules.py` 的基础类型、`bot/tests/`。
- `leader_tick` / `follower_tick` 改成优先级表，表里只有一项 `legacy.leader_tick`，也就是现在完整的包装链。行为完全不变。
- 完成标准：热更新成功，30 分钟内日志里的决策和改之前一致。

### 阶段 2：world 的区域模型 + survival（约 1 天）

- `Zone` 模型接管湖框、营地圈、冻结圈、动态区。
- `breath_guard`、`_shore_pick`、P663 / P964 和 `lib.goto` 里的游泳停步迁进 `survival`。五套选上岸点逻辑合并成一套，8 条游泳计时规则在规则表里只留还生效的。
- 测试：第 5 节列出的 survival 场景，加上从 12-02 水塘事件和 11-25 赤脊山湖事件回放的数据。
- 完成标准：24 小时内水中死亡和「游泳超过 120 秒」的次数都不高于迁移前 24 小时。

### 阶段 3：movement + party（约 1 天）

- 卡住、unstuck、飞行、炉石、跟随、汇合、落单接人，对应包装链里的 P925、P944、P948、P966 和「卡住自动 unstuck」。
- 完成标准：包装链少 5 层。「追队连续 N 次没走动」和「原地等队长来接」的次数不高于迁移前。

### 阶段 4：combat + 撤退（约 1 天）

- 选怪、拉怪、集火、别人在打的怪、水里的怪、撤退判断（P638、P905）。
- 完成标准：包装链再少 2 层。KR1（效率）和死亡次数不比迁移前差。

### 阶段 5：questing + logistics + crafting（约 2 天）

- `pick_focus`、`group_turn_in`、用户指令、背包和银行、邮寄、商人、练专业。`Party.at_npc` 拆成「去 NPC」（movement）和「在 NPC 那做什么」（各领域）两部分。
- 完成标准：`leader_tick` 主体只剩 `questing.focus`，包装链清空，`legacy` 从表里删掉。

### 阶段 6：收尾（约半天）

- `brain.py` 只留编排层，目标是 2,000 行以内。删除重复定义，清掉 `noqa: F811`。
- 更新 `agents/sop/*.md` 的「代码入口」，指到新模块。

总计约 6 到 7 个工作日。每个阶段单独开 PR 合并，每个阶段结束都是一个能长期运行的状态，中途停下也不会留下半成品。

### 回退

- 每个阶段一个 PR。出问题就把这个 PR 的合并提交 revert 掉，等热更新生效。
- 优先级表里每个行为都有开关（`behaviors.json`），可以单独关掉某个新行为，退回 `legacy`，不用回退代码。阶段 5 删掉 `legacy` 之前一直保留这条退路。

## 7. 流程要同步改

| 文件 | 现在 | 改成 |
|---|---|---|
| `agents/prompts/implement.md` | 最小改动、不要重构、接到现有入口、不要 commit | 先查对应领域的 `rules.py`，同类规则合并或修改参数，不再新加入口；新行为加进优先级表；必须带场景测试；在独立 worktree 里提交 PR |
| `agents/prompts/supervisor.md` | 立方案时写现象和建议改法 | 方案要标出所属领域，并列出这个领域里相关的现有规则编号 |
| `agents/sop/*.md` | 「代码入口」列的是 `brain.py` 里的函数 | 改为领域模块和规则编号 |
| 实盘工作区 | 多个会话直接热改 | 只从 `main` 部署；热修可以先做，但当天必须补 PR |

## 8. 风险

| 风险 | 对策 |
|---|---|
| 迁移时漏掉某个入口，行为悄悄变了 | 每一步迁移前后对比 30 分钟日志里的决策；场景测试先在旧代码上跑通，迁移后再跑一遍 |
| 迁移期间实现 agent 还在往旧代码里加规则 | 阶段 0 之后，`implement.md` 先要求新规则写进对应领域；还没迁的领域暂时照旧，但必须提交 PR |
| 热更新换了函数对象，旧线程还拿着旧函数 | 统一写「模块.函数」调用；编排层每个 tick 重新从模块取行为表 |
| 状态从 `m._xxx` 迁到 `m.state.xxx` 时丢了 | 迁移期间新旧属性双写，下一阶段再删旧属性 |
| 工作量超出估计 | 阶段 2 是最大的一块，做完先评估一次，再决定后面是否继续，或者调整顺序 |

## 9. 需要用户决定的事

1. 阶段 0 要所有会话和实现 agent 暂停改 `bot/` 大约 1 小时，什么时候做。
2. 是否接受第 7 节对实现 agent 的规则调整：允许它在领域内合并和重构规则，并要求它提交 PR。
3. 迁移顺序是否按第 6 节（survival 先做），还是先做出问题更多的领域。

## 10. 实施状态（2026-12-02 更新）

| 阶段 | PR | 结果 |
|---|---|---|
| 0 实盘代码进 main | #185 | 83 个代码文件三方合并，冲突取实盘版本；之后 `bot/` 代码与 main 逐字节一致 |
| 1 行为优先级表 | #186 | 12 层 `leader_tick` + 2 层 `follower_tick` 包装改成 `LEADER_BEHAVIORS` / `FOLLOWER_BEHAVIORS`，执行器 `bot/orchestrator.py`，`bot/behaviors.json` 可单独关 |
| 2 world 水域 + survival 水下 | #187 | `domains/world/zones.py`、`domains/survival/water.py`、`domains/survival/rules.py`；`tactics.py` 2,696 → 1,785 行 |
| 3-5 其余领域 | #188 | 383 个函数纯搬迁到 movement / party / survival / combat / questing / logistics / crafting，brain 留同名转发；`brain.py` 29,112 → 16,753 行 |
| 6 流程 | 本 PR | `implement.md`：改领域模块不改转发、加行为不再包 tick、先查规则表、必须过 ruff F821 和测试；SOP 代码入口指到领域模块 |

| 7 拆 `leader_tick` 主体 | 本 PR | 2,050 行的主体按「没有局部变量跨过去」的切点拆成 13 段行为 + 1 个 final 段（`lt_work`，再按 7 段拆、跨段变量放在 `party._ltc`），逐段登记进 `LEADER_BEHAVIORS`；18 段搬进对应领域模块。`brain.py` 16,753 → 14,907 行 |

| 8 拆 `follower_tick` | 本 PR | 911 行拆成 6 段 + `ft_rest`（再拆 7 段，跨段变量放在每个队员自己的 `m._ftc`，因为每个队员一个线程同时跑），逐段登记进 `FOLLOWER_BEHAVIORS`；12 段搬进 party / combat / logistics。`brain.py` → 14,255 行 |

| 9 去重 + `common_tick` + `Party` + 常量 | 本 PR | 11 个重复定义清掉（10 个是包装，第一个改名为别名；1 个真重复删掉）；`common_tick` 拆成 13 段（跨段变量放线程局部存储 `_CTX_TL.ct`，因为 `_emerg_defend` 会在别的线程替队员跑它），两张行为表里展开成 `ct_*`；再搬 163 个函数和 `Party` 的 18 个方法；212 个只被一个领域用的常量搬进那个领域。`brain.py` → 8,062 行 |

| 10 理清领域依赖（第 1 步） | 本 PR | 领域模块里借道 brain 的引用改成直接引用：brain 导入的模块直接 import（`time`、`T`、`MAT`、`Q`、`world` 等）、`dist` / `log` 用 `lib`、本模块的函数直接调、别的领域的函数写成 `_DOM_<领域>_<模块>.f` 并在 import 里写明；`log_every` 搬进 `domains/_infra.py`。运行时核对 4,512 处改写取到的对象和原来相同。`_B.xxx` 7,638 → 1,812 处。依赖矩阵见 `docs/bot-domain-deps.md` |

| 11 共用工具和常量 | 本 PR | 新建 `domains/common/`：被 ≥2 个领域用的 26 个工具函数搬进 `helpers.py`（`res_sick_left`、`party_level`、`_recent_deaths_near`、`_min_lvl`、`_route_hazard`、`maybe_hearth` 等），33 个常量搬进 `constants.py`；领域模块改成直接引用。另修副本里「[开战前分工]」每秒一行的刷屏 |

和原计划的差别（还没做的）：

- **`brain.py` 还有 8,062 行。** 剩下的是：413+163 个转发函数（调用方改成直接调领域模块后才能删）、69 个不能机械搬迁的函数（导入时被调用、用 `global` / `globals()` / `__file__`、默认参数引用 brain 名字）、
  `Party` 的 `__init__` / `_alive` / `focus` 属性、约 500 个被多个领域共用的常量、模块级的初始化代码（线程启动、猴子补丁、缓存加载）。
- 阶段 3-5 是**机械搬迁**：领域模块里的代码仍然通过 `_B.xxx` 读 brain 的常量和状态，领域之间还没有清晰的接口，规则也只有 survival 一个领域建了规则表。
- `Zone` 模型只覆盖了湖框；营地圈、冻结圈、动态危险区还在 brain / danger.py 里各管各的。
- 五套选上岸点的逻辑（P376 / P504 / P510 / P754 / P924 / P955）还没合并，因为合并会改行为，要另开方案。
- 实现 agent 仍然直接改实盘文件（热更新），没有改成走 PR；改成 PR 需要同时改 `agents/round_prompt.md` 里主 agent 的部署步骤。
- 测试 24 个，只覆盖行为表、水域和转发；其他领域还没有场景测试。

# WoW 代理观察面板

只读的本地观察面板：轮询 5 个角色的 `status / party / inventory / equipment`（每 ~1 分钟一次 `quest_log`，每 5 分钟一次 `skills` + `talents`，装备/物品首次出现时调用一次 `item_info` 并缓存到 `item_cache.json`），生成静态页面。
**不开任何端口/服务器**，不调用 `events` 或任何动作类工具，复用 bot 的 `X-Client-Id: linyesh-agent-<n>`。
Token 在启动时从 `../bot/mcp.py` 的 `TOKENS` 读取（ast 解析，不 import），不会写入任何输出文件。

## 运行

```bash
cd /Users/linyesh/playground/wow
python3 dashboard/poll.py            # 每 10 秒刷新一次，终端打印表格
python3 dashboard/poll.py --once     # 只刷新一次
python3 dashboard/poll.py --interval 20
```

浏览器打开 `file:///Users/linyesh/playground/wow/dashboard/index.html`，页面每 10 秒自动重新加载。

## 停止

前台运行时按 `Ctrl+C`。若放在后台运行：`pkill -f dashboard/poll.py`。

## 输出文件

- `index.html`：单文件页面（无外部 CDN），按队伍分组，显示等级/经验/生命/能量条、区域坐标、存活/战斗状态、队伍与拾取方式、背包占用与物品（按品质着色）、食物/饮料数量、金钱、装备与任务。
- `state.json`：每轮原始数据（不含 token）。
- `item_cache.json`：`item_info` 缓存（装等、是否食物/饮料）。

## 评分估算

`等级×1000 + 平均装等×50 + 金币数`；平均装等取已装备物品（不含衬衣/战袍）的 item_level 平均值，金币 = copper/10000。

## v2：标签页 / 图标 / 趋势

页面顶部有 5 个标签（选择记在 localStorage，10 秒刷新后保持）：**小队总览 · 团队状态 · Agent 工作状态 · 角色资料 · 趋势**（原「装备与背包」已并入「角色资料」，旧选择自动落到角色资料）。悬停任意物品图标显示中文 WoW 风格属性提示。

- **图标**：`icons.py`（用 `dashboard/.venv` 里的 Pillow + mpyq 运行）按需处理新出现的物品 id：
  `/tmp/wowtools/classic.db` item_template.displayid → 客户端 `ItemDisplayInfo.dbc`（第 5 字段）→ 从 `patch-2/patch/interface.MPQ` 取 `Interface\Icons\*.blp` → `assets/icons/<名>.png`。
  映射缓存在 `assets/icon_map.json`，提示数据（护甲/伤害/属性/绑定/售价/耐久等）在 `assets/item_db.json`。轮询器每轮只对新 id 调一次 `icons.py`（纯本地）。
  手动补全：`dashboard/.venv/bin/python -I dashboard/icons.py --from-state`。重建 venv：`python3 -m venv dashboard/.venv && dashboard/.venv/bin/pip install Pillow mpyq`。
- **本地数据**（不增加 API 调用）：`bot/run.log`（动作、错误、死亡、热更新版本、击杀）、`bot/party_A/B.json` + `guide/data/routes.json`（路线步骤）、`pgrep -f "run.py AB"`（进程存活）、`metrics/metrics.db`（只读打开，趋势图，≤300 点/序列，近 24 小时；`fights`/`heals` 表存在时自动显示战斗统计）。
- 修改 `template.html` / `view.py` / `metrics.py` 后需重启轮询器（模块只在启动时加载）。

## v3：角色资料（属性计算值 / 技能 · 天赋 / 装备 · 背包）

游戏接口不提供角色属性，`charsheet.py` 用本地数据计算后嵌入页面（标签 **角色资料** →「属性」子页，标注“计算值，可能与游戏内略有差异”；悬停每一行可看公式与明细）。不增加任何 API 调用。

- **基础属性**：`data/player_base_stats.json` → `levelstats["<种族>-<职业>"][等级]`（力/敏/耐/智/精）与 `classlevel["<职业>"][等级]`（基础生命/法力）。种族按角色固定：1/3/4 人类，2 矮人，5 侏儒。
- **种族百分比天赋**：侏儒 智力 ×1.05，人类 精神 ×1.05（向下取整；levelstats 不含这两项）。
- **装备**：`data/classic.db`（只读）`item_template` 汇总已装备物品的 stat_type/stat_value（3 敏 4 力 5 智 6 精 7 耐）、armor、block、*_res、武器 dmg_min/max（1-5）与 delay。
- **增益**：当前光环按 `spell_template` 计入：aura 29 属性（misc 0-4 / -1 全属性）、22 抗性（misc 位 1 = 护甲）、99 近战攻强、124 远程攻强；数值 = EffectBasePoints + 1。
- **公式（1.12）**
  - 生命上限 = 基础生命 + min(20, 耐) + max(0, 耐−20)×10
  - 法力上限 = 基础法力 + min(20, 智) + max(0, 智−20)×15（与 `status.power.max` 对照显示“实时”，相等为绿色）
  - 护甲 = 装备护甲 + 敏×2 + 增益护甲
  - 近战攻强：战士/圣骑士 力×2 + 等级×3 − 20；潜行者 力 + 敏 + 等级×2 − 20；其他 力 − 10（再加增益）
  - 远程攻强（战士/潜行者）= 等级 + 敏 − 10
  - 武器伤害 = 武器伤害 + 攻强/14×速度；DPS = 均伤/速度 + 攻强/14（副手 ×0.5；无武器按徒手 2.0 速度）
  - 估算：近战暴击 = 5% + 敏/比率（潜行者 29，其他 20）；躲闪 = 职业基础（圣 0.65、牧 3.18、法 3.45、战/贼 0）+ 敏/比率（潜行者 14.5，其他 20）；招架 = 5%（战/圣/贼）；法术暴击 = 基础（法 0.2、牧 0.8、圣 0）+ 智/比率（法 59.5、牧 59.2、圣 54）；
    回蓝/5 秒（非施法）= 法师/牧师 (12.5 + 精/4)×2.5，圣骑士 (15 + 精/5)×2.5。比率取 60 级数值，低等级时实际暴击/躲闪会偏高。
- 未计入：天赋、武器技能、防御技能、等级差、实时生命上限（接口只给百分比）。

### 角色资料的两个子页：属性 · 装备 · 背包 / 技能 · 天赋

每张角色卡上方有「属性 · 装备 · 背包 / 技能 · 天赋」切换（全部角色同步，记在 localStorage `wowdash-sheetview`）。
「属性 · 装备 · 背包」像游戏里打开背包的角色窗口：纸娃娃左右两列 16 个装备栏（空栏显示客户端空槽贴图，悬停看物品属性），中间是属性/资源/近战/远程/法术/防御，下方一行是 3 个武器栏 + 平均装等 + 4 个背包栏 + 行囊占用，再下面是完整背包格（12 列，60–72 格也能放下，超出时框内滚动）。原「装备与背包」标签已删除。
属性行、抗性格、技能条、天赋行悬停时用自定义提示框即时显示（`data-st` → 由内嵌的 `D.sheets` 生成的 `STT` 列表）：名称、当前值、基础/装备/增益/种族明细、公式，估算项附灰色“估算值（60 级换算比例）”。
- 数据：`poll.py` 每个角色每 5 分钟调用一次只读 `skills` 和 `talents`（失败也按 5 分钟节流），两次之间用内存缓存；重启轮询器会立即重新取一次。
- 武器熟练度 = skills category 6（含防御，值/上限条）；专业技能 = category 11；辅助技能 = category 9（去掉含 Racial / Language 的条目）；category 7/8/10（职业技能线、护甲、语言）不显示。
- 天赋：按 tab 0/1/2 统计每系已用点数（战士 武器/狂怒/防护，圣骑士 神圣/防护/惩戒，潜行者 刺杀/战斗/敏锐，牧师 戒律/神圣/暗影，法师 奥术/火焰/冰霜）、可用点数、rank>0 的天赋；10 级前显示“10 级开放天赋”。
  注意：`talents` 接口把法师的奥术和火焰天赋都标为 tab 0，`charsheet.py` 按奥术天赋名单拆出奥术系。
- 声望：游戏接口不提供，显示“接口未提供声望数据”。

### 小队总览底部数据条 / 趋势金币单位

- 角色卡任务日志下方是 2×2 徽章：经验/时（含“约 N 分钟升级” = 剩余经验 ÷ 经验/时）、金币/时（金/银/铜硬币）、平均装等（盾牌图标）、评分（金色大字）；增益图标单独一行放在卡片底部。
- 趋势「金钱（金）」图：坐标轴和图例用紧凑格式 —— ≥1 金显示 “1.23金”（最多 2 位小数），<1 金显示 “47银”，<1 银显示 “5铜”；图例悬停可看各角色金币/时。

## v4：Agent 工作状态（3 层监督 agent）

`agentview.py` 只读本地文件，嵌入页面（`D.ag`），不调用游戏接口：
- `agents/<id>/journal.md`（mtime = 上次运行，最后一个 `## ` 小节 = 最近日志；“决定/改动/判断”开头的行作为最近决策）、`report.json`、`kpi.json`、`advice.json`、`versions/`（文件数 = 版本备份/代码改动数）；
  `agents/supervisor/directives.json`、`proposals.md`（`### Pn` 计方案数，「主 agent 处理结果」里的 `- Pn` 计已处理数）。
- `agents/should_run.py`：轮询器最多每 3 分钟本地运行一次（`python -I`，超时 20 秒），显示“下一轮运行 + 原因”。
- `bot/roles/<Name>.py`、`party_<X>.py`：用 ast 解析模块级常量赋值（REST_HP=50 …）及行尾注释。
- `bot/run.log` 末尾：最近的 `小队X定位分配：…` 和 `战斗分工：…`（按 a1/a3/a4 → A、a2/a5 → B 归队）。

页面布局：顶部架构条（监督 → 2 个小队指挥 → 5 个角色 agent，外加机器人进程节点；每个节点显示上次运行、下一轮是否运行及原因、报告数（高严重度红色）、版本备份数和时间）；
中间一行是监督面板（最新 team/A/B 指令、最近日志前 4 行、代码方案处理情况）和两个小队面板（定位分配、战斗分工、小队 KPI、焦点、指挥日志、给队员的建议）；
底部 5 个角色面板（线程状态、最后动作/空闲、行动频率、错误/死亡/击杀、agent 上次运行与决策、报告标签、角色参数、代码改动、动作日志）。
长文本都用自定义即时提示框（`data-tt` → `TT` 列表）。

动作日志：最新在上，每条最多 2 行（时间固定宽度列 + 悬挂缩进），超出框高直接裁掉；悬停看全文。
按行为着色的规则在 template.html 的 `LOGC`（按顺序匹配第一条）：死亡（亮红）、警告（暗琥珀：钱不够/找不到/不能/error/失败）、战斗（橙红）、装备（绿）、任务（金黄）、移动（蓝）、背包/商人（灰棕）、专业/训练（青）、小队/agent 控制（淡紫），其余默认色。

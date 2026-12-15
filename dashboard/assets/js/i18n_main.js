/* English for the built-in dashboard page (dashboard/template.html).
   WD.add: UI strings the page wraps in t().  WD.dx + WD.re: Chinese text the server sends (party titles,
   route steps, item tooltips, death causes, ledger categories, ...), translated by tx() in the page:
   an exact match in WD.dx (then WD.dict) first, otherwise every WD.re rule is applied in order.
   Free text written by the agents and the bot (journals, reports, decisions, action log) is not translated. */
(function () {
"use strict";
WD.add({
  /* header / footer / tabs */
  "艾泽拉斯 · 小队观察": "Azeroth · Party Watch",
  "AZEROTH · 小队观察": "AZEROTH · Party Watch",
  "cmangos 1.12.1 · 只读看板": "cmangos 1.12.1 · read-only dashboard",
  "每 {n} 秒刷新": "refreshes every {n} s",
  "数据：status · party · inventory · equipment · quest_log · item_info · skills/talents/spellbook（5 分钟）（只读）＋ 本地 run.log / 路线文件 / 客户端图标":
    "Data: status · party · inventory · equipment · quest_log · item_info · skills/talents/spellbook (5 min) (read-only) + local run.log / route files / client icons",
  "评分 = 等级×1000 + 平均装等×50 + 金币": "Score = level×1000 + avg item level×50 + gold",
  "游戏服务器": "Game server", "GitHub main": "GitHub main", "已是最新": "up to date", "未知": "unknown",
  "落后 main {n} 个版本，等待部署": "{n} versions behind main, waiting for deploy",
  "线上检查": "server checked", "main 检查": "main checked", "读取 main 失败": "could not read main",
  "线上未部署": "not deployed", "{n} 分钟前": "{n} min ago", "{n} 小时前": "{n} h ago", "刚刚": "just now",
  "Change log（cmangos-mcp VERSION_LOG.md，最近 {n} 个版本）": "Change log (cmangos-mcp VERSION_LOG.md, last {n} versions)",
  "● 看板未更新": "● dashboard stale", "✖ 服务器未开启": "✖ server down", "▲ 服务器在线，角色未进入": "▲ server up, no character in world",
  "● 在线": "● online", "状态": "Status", "版本": "Version", "最后探测": "Last probe", "{a} 前": "{a} ago", "错误": "Error",
  "角色错误": "Character error", "上次中断": "Last outage", "{s} 起，持续 {d}": "from {s}, lasted {d}",
  "{n} 秒": "{n} s", "{n} 分钟": "{n} min", "{h} 小时 {m} 分": "{h} h {m} min", "server_info 正常": "server_info OK",
  "已连续在线 {a}": "up for {a}", "server_info 连续 {n} 次失败，已持续 {a}": "server_info failed {n} times in a row, down for {a}",
  "server_info 能回应，但 5 个角色都查不到（角色不在世界里，或游戏核心无响应）": "server_info answers, but none of the 5 characters can be read (not in world, or the game core is not responding)",
  "看板数据已 {a} 没更新：本机轮询（wow-poll）可能停了，下面的状态不可信": "dashboard data is {a} old: the local poller (wow-poll) may have stopped, so this status can't be trusted",
  "小队总览": "Parties", "团队状态": "Team status", "Agent 工作状态": "Agents", "角色资料": "Characters",
  "趋势": "Trends", "排行榜": "Leaderboard", "Decider": "Decider",
  "悬停物品图标查看属性": "Hover an item icon for its stats",

  /* KPIs */
  "在线": "Online", "平均等级": "Avg level", "战斗中": "In combat", "金币总计": "Gold total",
  "团队经验/时": "Party XP/h", "团队金/时": "Party gold/h", "总评分": "Total score", "机器人": "Bot",
  "● 运行中": "● running", "✖ 未运行": "✖ not running",

  /* time */
  "{s} 秒前": "{s}s ago", "{m} 分 {s} 秒前": "{m}m {s}s ago", "{h} 小时前": "{h}h ago",

  /* classes, power, life, loot */
  "战士": "Warrior", "圣骑士": "Paladin", "猎人": "Hunter", "潜行者": "Rogue", "牧师": "Priest",
  "萨满祭司": "Shaman", "法师": "Mage", "术士": "Warlock", "德鲁伊": "Druid",
  "法力": "Mana", "怒气": "Rage", "能量": "Energy",
  "☠ 死亡": "☠ Dead", "👻 灵魂状态": "👻 Ghost",
  "自由拾取": "Free for All", "轮流拾取": "Round Robin", "队长分配": "Master Looter", "队伍拾取": "Group Loot",
  "需求优先": "Need Before Greed",

  /* item / spell tooltips */
  "售价：": "Sell price: ", "无法出售": "No sell price",

  /* 小队总览 */
  "即将升级": "level-up imminent", "约 {m} 分钟升级": "~{m} min to level", "约 {h} 小时升级": "~{h} h to level",
  "经验/时；还差 {n} 经验升到 {l} 级": "XP per hour; {n} XP to level {l}",
  "经验/时": "XP/h", "统计中": "measuring", "金币/时（金·银·铜）": "Gold per hour (gold · silver · copper)",
  "金币/时": "Gold/h", "已装备物品平均物品等级（不含衬衣/战袍）": "Average item level of equipped items (without shirt / tabard)",
  "平均装等": "Avg item level", "评分": "Score",
  "离线 / 错误：": "Offline / error: ", "(完成)": "(done)",
  "+{n} 个任务（见「角色 → 任务日志」）": "+{n} more quests (see “Character → Quest log”)", "任务日志共 {n} 个，见「角色 → 任务日志」": "{n} quests in the log, see “Character → Quest log”",
  "总览": "Overview", "角色": "Character", "小队卡片": "Party cards", "资料 · 装备 · 背包": "Sheet · gear · bags",
  "专业 · 增益 · 法术": "Professions · buffs · spells", "任务日志": "Quest log", "放弃与跳过": "Abandoned & skipped",
  "效率表": "Efficiency", "趋势图": "Trends", "工作状态": "Status", "属性": "Stats", "声望 · 熟练度": "Reputation · skills", "天赋 · 声望 · 武器": "Talents · reputation · weapons",
  "增益见「专业 · 增益 · 法术」": "Buffs: see “Professions · buffs · spells”",
  "任务日志为空 —— 正在刷怪": "Quest log empty — grinding mobs",
  "⚔ 战斗中": "⚔ In combat", "· 待命 ·": "· idle ·", "队长": "Leader",
  "经验 {a} / {b}（{p}%）": "XP {a} / {b} ({p}%)", "行囊": "Bags", "任务日志": "Quest log", "{n} 人": "{n} members",

  /* 团队状态 */
  "离线": "offline", "均 {v}": "avg {v}", "接口调用 / 真正动作（每分钟）": "API calls / real actions (per minute)",
  " 次/分": " /min", "职业": "Class", "等级": "Level", "经验": "XP", "金/时": "Gold/h", "金钱": "Money",
  "背包": "Bags", "行动频率": "Action rate", "击杀": "Kills", "死亡": "Deaths",
  "✔ 完成": "✔ done", "进行中": "in progress", "当前没有任务": "No quests right now", "炉石": "Hearth",
  "路线进度": "Route", "第 {i} / {n} 步 · 已完成任务 {d}": "step {i} / {n} · quests done {d}",
  "当前路段": "Segment", "当前步骤": "Step", "焦点任务": "Focus quest",
  "（本次运行日志中尚无“当前目标任务”）": "(no “current target quest” in this run's log yet)",
  "接下来": "Next", "合计": "Total", "任务日志（{n}）": "Quest log ({n})",

  /* Agent 工作状态 */
  "警告": "Warning", "战斗": "Combat", "装备": "Gear", "任务": "Quests", "移动": "Travel", "专业": "Professions",
  "小队": "Party",
  /* action-log legend (short, so all nine fit one row) */
  "图例 死亡": "Death", "图例 警告": "Warn", "图例 战斗": "Fight", "图例 装备": "Gear", "图例 任务": "Quest",
  "图例 移动": "Move", "图例 背包": "Bags", "图例 专业": "Prof", "图例 小队": "Party",
  "agents/ 数据读取失败：": "Could not read agents/: ",
  "高": "High", "中": "Mid", "低": "Low", "自身": "Self", "公共代码": "Shared code",
  "监督 agent": "Supervisor agent", "北郡小队指挥": "Northshire party lead", "寒脊小队指挥": "Coldridge party lead",
  "、": ", ", "▶ 下一轮运行": "▶ runs next round", "下一轮不运行": "skips next round",
  "时间": "Time", "问题": "Issue", "证据": "Evidence", "建议": "Suggestion",
  "版本备份": "Backups", "无代码改动": "no code changes", "{who} · 最近日志": "{who} · latest journal",
  "上次运行": "Last run", "（{a}）": " ({a})", "（{x}）": " ({x})", "从未运行": "never run", "下一轮": "Next round", "运行：": "runs: ",
  "不运行": "skips", "报告": "Reports", "{n} 条（高 {h}）": "{n} (high {h})", "{n} 个": "{n}", "：": ": ",
  "最近决策": "Latest decision", "上次 {a}": "last {a}", "（高 {h}）": "(high {h})", "无热更新": "no hot reloads",
  "机器人进程 bot/run.py": "Bot process bot/run.py", "进程": "Process", "运行中 PID ": "running, PID ",
  "未找到 run.py AB": "run.py AB not found", "最后写入 {a} · {k} KB": "last write {a} · {k} KB",
  "热更新": "Hot reload", "失败": "failed", "调度": "Scheduler", "（失败：{e}）": " (failed: {e})",
  "⚙ 机器人 run.py": "⚙ Bot run.py", "5 个角色线程": "5 character threads", "日志": "log",
  "监督指令 · ": "Supervisor directive · ", "最新指令": "Latest directives", "全队": "All", "A 队": "Party A",
  "B 队": "Party B", "最近日志": "Latest journal", "监督日志": "Supervisor journal", "（无）": "(none)",
  "公共代码方案 proposals.md": "Shared-code proposals proposals.md", "处理：": "handled: ", "未处理": "open",
  "代码方案": "Proposals", "共 {n} 条 · 已处理 {d}": "{n} total · handled {d}", "无 proposals.md": "no proposals.md",
  "排名": "Rank", "距榜一": "Gap to #1", "积分/时": "Score/h", "榜一/时": "#1 score/h", "追上需": "Catch-up ETA",
  "{h} 小时": "{h} h", "追不上": "Not closing", "副本分差": "Dungeon gap", "任务分差": "Quest gap",
  " 追榜一 KPI（门户积分）": " chase-#1 KPI (portal score)", "我方 1 / 24 小时积分/时": "Our score/h over 1 / 24 h", "榜一": "#1",
  "分项差距": "Gap by part", "榜一每小时分项": "#1 per hour by part", "（{h} 小时窗）": " ({h} h window)", "快照不足 30 分钟": "under 30 min of snapshots",
  "我方每小时分项": "Ours per hour by part", "近 60 分钟": "Last 60 min", "团灭 {w} · 交任务 {q}": "wipes {w} · turn-ins {q}",
  "日志中暂无定位分配": "no role assignment in the log yet", "分散码": "Spread yd", "团灭": "Wipes", "控制": "CC",
  "打断": "Interrupts", "换定位": "Role swaps", "集合": "Regroups", "交任务": "Turn-ins",
  "给 {who} 的建议": "Advice for {who}", "（暂无建议）": "(no advice yet)", " · 指挥": " · lead",
  " 定位分配": " role assignment", "战斗分工（run.log）": "Combat duties (run.log)", "战斗分工": "Duties", "暂无": "none yet",
  " 小队 KPI（近 60 分钟）": " party KPIs (last 60 min)", "当前焦点": "Current focus", "焦点": "Focus",
  "指挥日志": "Lead journal", "给队员的建议": "Advice for members",
  "存活": "alive", "行动频率（每分钟）": "Action rate (per minute)", "接口调用": "API calls", "{n} 次": "{n}",
  "真正动作": "Real actions", "{n} 次（移动/攻击/施法/拾取…）": "{n} (move / attack / cast / loot …)",
  "等待服务器": "Waiting on server", "{n} 秒": "{n} s", "（暂无日志）": "(no log yet)", "值": "Value", "说明": "Note",
  "文件": "File", "无参数": "no parameters", " · 队长": " · leader", "线程": "Thread", "最后动作": "Last action",
  " · 随队": " · following", "空闲": "idle", "{c}/{a} 次/分 · 等待 {w}秒": "{c}/{a} /min · waiting {w}s",
  "错误/死亡": "Errors/deaths", "错误 / 死亡": "Errors / deaths", "最近错误": "Last error", "最近死亡": "Recent deaths",
  "未知": "unknown", "/10分": "/10 min", "死 {d} · 杀 {k}": "deaths {d} · kills {k}", "▶ 下轮运行": "▶ runs next",
  "下轮不运行": "skips next", "决策": "Decision", "{who} 最近决策": "{who} latest decision", "代码": "Code",
  "无报告": "no reports",

  /* 角色资料 */
  "力量": "Strength", "敏捷": "Agility", "耐力": "Stamina", "智力": "Intellect", "精神": "Spirit",
  "神圣": "Holy", "火焰": "Fire", "自然": "Nature", "冰霜": "Frost", "暗影": "Shadow", "奥术": "Arcane",
  "估算值（60 级换算比例）": "Estimate (level-60 conversion ratios)",
  "进度 {p}%": "progress {p}%", "接口暂无数据（每 5 分钟更新）": "No data from the API yet (updates every 5 min)",
  "武器熟练度": "Weapon skills", "无": "none", "专业技能": "Professions", "未学习专业": "No professions",
  "辅助技能": "Secondary skills", "未学习": "None learned", "天赋点数": "Talent points", "已用": "Spent",
  "可用": "Available", "{x}系": "{x} tree", "可用点数": "Unspent points", "10 级开放天赋": "Talents unlock at level 10",
  "{x}系天赋": "{x} talent", "尚未分配天赋": "No talents assigned yet", "这棵树没有点": "No points in this tree", "第 {n} 行": "Tier {n}",
  "下一级：": "Next rank: ", "暂无天赋说明": "No description yet", "未点": "Not learned",
  "平均等级": "Avg level", "经验进度": "XP progress", "当前": "Now",
  "每个角色的明细见「效率 → 效率表」；任务日志共 {n} 个，见「角色 → 任务日志」": "Per-character details: “Efficiency → Table”. {n} quests in the log: “Character → Quest log”",
  "声望": "Reputation",
  "接口未提供声望数据": "The API does not provide reputation", "天赋": "Talents", "无数据": "no data",
  "基础": "Base", "增益": "Buffs", "种族": "Race", "资源上限": "Resources", "生命": "Health",
  "基础 {b} + min(20,耐力) + (耐力−20)×10（实时只有百分比：{p}%）":
    "base {b} + min(20, Sta) + (Sta − 20)×10 (live value is only a percentage: {p}%)",
  "基础 {b} + min(20,智力) + (智力−20)×15 = {m}；实时 status.power.max = {l}":
    "base {b} + min(20, Int) + (Int − 20)×15 = {m}; live status.power.max = {l}",
  "（一致）": " (matches)", "（不一致）": " (differs)", "实时值（status.power.max）": "live value (status.power.max)",
  "回蓝": "Regen", "每 5 秒，非施法状态：": "per 5 s, not casting: ",
  "(15 + 精神/5) 每 2 秒 ×2.5（估算）": "(15 + Spi/5) per 2 s ×2.5 (estimate)",
  "(12.5 + 精神/4) 每 2 秒 ×2.5（估算）": "(12.5 + Spi/4) per 2 s ×2.5 (estimate)",
  "{n}：{lo}-{hi}（含 攻强/14×速度），速度 {s}，DPS {d}（武器自身 {r}）":
    "{n}: {lo}-{hi} (incl. AP/14×speed), speed {s}, DPS {d} (weapon alone {r})",
  "近战": "Melee", "攻强": "Attack power", "力量×2 + 等级×3 − 20": "Str×2 + level×3 − 20",
  "力量 + 敏捷 + 等级×2 − 20": "Str + Agi + level×2 − 20", "力量 − 10": "Str − 10", "，增益 +{n}": ", buffs +{n}",
  "伤害": "Damage", "速度 {s}；DPS = 武器均伤/速度 + 攻强/14；武器自身 DPS {r}":
    "speed {s}; DPS = avg weapon damage / speed + AP/14; weapon alone DPS {r}",
  "副手": "Off-hand", "（副手 50%）": " (off-hand 50%)", "暴击": "Crit",
  "5% + 敏捷/比率（估算：潜行者 29、其他 20 敏捷 = 1%）": "5% + Agi / ratio (estimate: rogue 29, others 20 Agi = 1%)",
  "远程": "Ranged", "等级 + 敏捷 − 10": "level + Agi − 10", "；DPS = 武器均伤/速度 + 远程攻强/14":
    "; DPS = avg weapon damage / speed + ranged AP/14", "武器": "Weapon", "未装备远程武器": "No ranged weapon equipped",
  "法术": "Spell", "法术暴击 = 基础 + 智力/比率（估算：法师 59.5、牧师 59.2、圣骑士 54 智力 = 1%）":
    "Spell crit = base + Int / ratio (estimate: mage 59.5, priest 59.2, paladin 54 Int = 1%)",
  "{x}抗性": "{x} resistance", "来自装备与增益": "from gear and buffs", "抵抗{x}系法术伤害": "resists {x} spell damage",
  "防御": "Defense", "护甲": "Armor", "装备 {g} + 敏捷×2 + 增益 {b}": "gear {g} + Agi×2 + buffs {b}", "躲闪": "Dodge",
  "职业基础 + 敏捷/比率（估算：潜行者 14.5、其他 20 敏捷 = 1%）":
    "class base + Agi / ratio (estimate: rogue 14.5, others 20 Agi = 1%)",
  "招架": "Parry", "同级基础 5%（估算）": "5% base vs. same level (estimate)", "格挡": "Block", "装备格挡值": "block value from gear",
  "属性": "Stats", "已装备物品（不含衬衣/战袍）的平均物品等级": "average item level of equipped items (without shirt / tabard)",
  "装备护甲": "Armor from gear", "装等": "iLvl", "已用 / 总格数": "used / total slots", "生命 {p}%": "Health {p}%",
  "经验 {a} / {b}": "XP {a} / {b}", "无增益": "no buffs", "属性 · 装备 · 背包": "Stats · gear · bags",
  "技能 · 天赋": "Skills", "银行": "Bank", "银行 ": "Bank ", "快照 {t}": "snapshot {t}",
  "还没有快照：角色经过城镇、打开过银行后才会记录": "no snapshot yet: recorded the next time this character opens the bank in town",
  "技能 ": "", "技能数据加载中": "loading skills",
  "计算说明": "How this is computed", "属性为本地计算值，可能与游戏内略有差异": "Stats are computed locally and may differ slightly from the game",
  "法术 ": "Spell ", "属性为计算值，可能与游戏内略有差异": "Stats are computed and may differ slightly from the game",
  " · 已计入增益：": " · buffs included: ", "，": ", ",

  /* 趋势 */
  "金": "g", "银": "s", "铜": "c", "暂无数据": "No data yet", " 金币/时：": " gold/h: ",
  "经验（累计）": "XP (total)", "钱包余额": "Wallet", "近 1 小时 {h} · 速率 {r} /时": "1 h {h} · {r}/h",
  "窗口内": "In window", "Agent 轮次": "Agent turns", "子代理": "Sub-agents", "轮数": "Rounds",
  "累计 {n} credits": "{n} credits total", "每小时（30 分钟滑窗）": "Per hour (30-min sliding window)",
  "当前速率 {r} /时": "current rate {r} /h", "无数据（换成 kiro 后不再记录）": "no data (no longer recorded since the switch to kiro)",
  "输入": "Input", "输出": "Output", "缓存写": "Cache write", "缓存读": "Cache read", "累计 {n}": "{n} total",
  "每小时": "Per hour", "累计": "Total", "没有死亡": "No deaths", "图表库没有加载": "Chart library did not load", "metrics/metrics.db 不可用": "metrics/metrics.db is unavailable",
  "近 {h} 小时 · {s}": "last {h} h · {s}", "死亡（每小时）": "Deaths (per hour)", "24 小时内 {n} 次": "{n} in 24 h",
  "共 {n} 条记录": "{n} records", "尚无死亡记录": "No deaths recorded yet",
  "战斗统计": "Combat", "伤害 / 承伤 / 治疗（24 小时）": "dmg / taken / heal (24 h)",
  "{k}（{n} 条）": "{k} ({n} rows)", "治疗": "Healing", "角色": "Name", "24 小时内暂无记录": "Nothing in the last 24 h",
  "战斗 / 治疗记录（fights、heals 表）尚未生成<br>出现后将自动显示":
    "No fight / heal records (fights, heals tables) yet<br>they show up here once recorded",
  "全队收支（累计）": "Party ledger", "{n} 笔 · 净 {v}": "{n} · net {v}",
  "收入 {v}": "income {v}", "支出 {v}": "spend {v}", "每人收支": "Per character", "悬停看分类": "hover for categories",
  "收入": "Income", "支出": "Spend", "净": "Net", "最近流水": "Recent entries",
  "收入 / 支出": "Income / spend", "消费记录（ledger 表）尚未生成": "No spending records (ledger table) yet",
  "死亡 {v} 次": "{v} deaths",

  /* 排行榜 */
  " · 无角色": " · no character", "账号": "Account", "（{n} 件）": " ({n} items)", "金币": "Gold", "{n} 小时": "{n} h",
  "账号内角色": "Characters on account", "你": "you", "Workshop 排行榜": "Workshop leaderboard",
  "{n} 名参与者 · 更新于 {a}": "{n} attendees · updated {a}", "评分 = 等级×{l} + 平均装等×{i} + 金币×{g}": "Score = level×{l} + avg item level×{i} + gold×{g}",
  "首领 {b} · 通关 {c}": "bosses {b} · clears {c}", "副本": "Dungeons", "成就": "Achievements", "通关": "clears",
  "我的名次": "My rank", "总分": "Total", "距第一": "Behind #1", "距上一名 {who}": "Behind {who}",
  "排行榜获取失败：": "Could not fetch the leaderboard: ", "（显示的是上次成功的数据）": " (showing the last good data)",
  "名次": "Rank", "参与者 · 各账号最高分角色": "Attendee · best character per account", "暂无排行榜数据": "No leaderboard data yet",

  /* Decider */
  "Decider 采样数据不可用": "Decider sample data is unavailable", "速率不足，暂无法估算": "rate too low to estimate",
  "已达标": "target reached", "约 {m} 分钟": "~{m} min", "约 {h} 小时": "~{h} h", "约 {d} 天": "~{d} days",
  "{n} 组": "{n} groups", "样本行数（目标 {n}：测试 + 校准各 {h}）": "Sample rows (target {n}: {h} each for test + calibration)",
  "（目标 {n}）": " (target {n})", "速率": "Rate", "{n} 行/时": "{n} rows/h", "达标预计": "ETA",
  "累计样本行数": "Sample rows over time", "速率按最近 {h} 小时计": "rate over the last {h} h", "原始记录": "Raw records",
  "开始于 ": "started ", "尚未开始": "not started", "战斗快照": "Fight snapshots", "任务选择": "Quest choices",
  "任务事件": "Quest events", "待出结果": "Pending outcomes",
  "D1 每场有效战斗出 1 行；D2 只在血量跌破 60% / 35% 时各出 1 行；D3 在有 2 个以上候选任务时记录，30 分钟后才知道结果。":
    "D1 adds 1 row per real fight; D2 adds 1 row each time health drops below 60% / 35%; D3 records when there are 2+ candidate quests, and its outcome is known 30 minutes later.",
  "没交手或够不到的战斗不计入。达标预计取总行数和稀有标签两者中更慢的那个。":
    "Fights with no contact or out of reach are not counted. The ETA is the slower of the total-rows and rare-label targets.",
  "日志大小 {k} KB · 计划见 docs/decider-plan.md": "log size {k} KB · plan in docs/decider-plan.md",
});

/* exact data strings from the server (checked before WD.dict) */
const Q = ["Poor", "Common", "Uncommon", "Rare", "Epic", "Legendary", "Artifact"];
WD.dx = Object.assign(WD.dx || {}, {
  "北郡小队": "Northshire party", "寒脊小队": "Coldridge party",
  "人类": "Human", "兽人": "Orc", "矮人": "Dwarf", "暗夜精灵": "Night Elf", "亡灵": "Undead", "牛头人": "Tauren",
  "侏儒": "Gnome", "巨魔": "Troll",
  "人类 人类精魂：精神 +5%": "Human · The Human Spirit: Spirit +5%",
  "侏儒 心灵之力：智力 +5%": "Gnome · Expansive Mind: Intellect +5%",
  "徒手": "Unarmed",
  /* talent trees (looked up as "天赋树 <name>") */
  "天赋树 武器": "Arms", "天赋树 狂怒": "Fury", "天赋树 防护": "Protection", "天赋树 神圣": "Holy",
  "天赋树 惩戒": "Retribution", "天赋树 刺杀": "Assassination", "天赋树 战斗": "Combat", "天赋树 敏锐": "Subtlety",
  "天赋树 戒律": "Discipline", "天赋树 暗影": "Shadow", "天赋树 奥术": "Arcane", "天赋树 火焰": "Fire", "天赋树 冰霜": "Frost",
  /* roles */
  "坦克": "Tank", "治疗": "Healer", "近战输出": "Melee DPS", "远程输出": "Ranged DPS",
  /* should_run.py reasons */
  "超过 2 小时未运行": "not run for 2 h+", "有新死亡": "new death", "报错": "errors", "收到新的指导": "new guidance",
  "15 分钟没有战斗": "no fight for 15 min", "多人死亡": "several deaths", "队员有新报告": "new member reports",
  "队伍分散": "party spread out", "下属有新报告": "new reports from below", "团灭": "wipe",
  /* death causes */
  "溺水": "drowned", "未知": "unknown",
  "未知（死前没有状态记录：可能在掉线或长时间等待中死亡）": "unknown (no status before death: may have died while disconnected or waiting)",
  /* ledger categories */
  "凑钱给队友": "To teammate", "学技能": "Training", "交易": "Trade", "卖物品": "Vendor", "拾取": "Loot",
  "其他": "Other", "任务奖励": "Quests", "修理": "Repairs", "购买": "Purchases", "收邮件": "Mail in",
  "邮费/寄钱": "Postage",
  /* fight / heal table columns */
  "战斗": "Fights", "估算伤害": "Dmg", "承伤": "Taken", "平均失血%": "HP−%", "次数": "Count",
  "总治疗": "Healed", "有效": "Eff.", "过量": "Over", "过量%": "Over%",
  /* Decider */
  "D1 开打前危险度": "D1 pre-pull danger", "D2 战斗中撤退": "D2 retreat mid-fight", "D3 任务选择": "D3 quest choice",
  "安全": "safe", "吃力": "hard", "危险": "dangerous", "致命": "deadly", "危险+致命": "dangerous + deadly",
  "继续打": "keep fighting", "该撤": "retreat", "没交上": "not turned in", "30 分钟内交": "turned in ≤ 30 min",
  "较少的一类": "rarer label",
  /* item tooltips (view.py) */
  "粗糙": Q[0], "普通": Q[1], "优秀": Q[2], "精良": Q[3], "史诗": Q[4], "传说": Q[5], "神器": Q[6],
  "拾取后绑定": "Binds when picked up", "装备后绑定": "Binds when equipped", "使用后绑定": "Binds when used",
  "任务物品": "Quest Item", "头部": "Head", "颈部": "Neck", "肩部": "Shoulder", "衬衣": "Shirt", "胸部": "Chest",
  "腰部": "Waist", "腿部": "Legs", "脚": "Feet", "手腕": "Wrist", "手": "Hands", "手指": "Finger", "饰品": "Trinket",
  "单手": "One-Hand", "副手": "Off Hand", "远程": "Ranged", "背部": "Back", "双手": "Two-Hand", "背包": "Bag",
  "战袍": "Tabard", "主手": "Main Hand", "副手物品": "Held In Off-hand", "弹药": "Projectile", "投掷": "Thrown",
  "箭袋": "Quiver", "圣物": "Relic", "斧": "Axe", "弓": "Bow", "枪械": "Gun", "锤": "Mace", "长柄武器": "Polearm",
  "剑": "Sword", "法杖": "Staff", "拳套": "Fist Weapon", "杂项": "Miscellaneous", "匕首": "Dagger",
  "投掷武器": "Thrown", "矛": "Spear", "弩": "Crossbow", "魔杖": "Wand", "鱼竿": "Fishing Pole", "武器": "Weapon",
  "布甲": "Cloth", "皮甲": "Leather", "锁甲": "Mail", "板甲": "Plate", "盾牌": "Shield", "圣契": "Libram",
  "神像": "Idol", "图腾": "Totem", "消耗品": "Consumable", "容器": "Container", "材料": "Reagent",
  "商品": "Trade Goods", "配方": "Recipe", "钥匙": "Key",
  "（本地数据库无此物品）": "(not in the local item database)", "该物品将触发一个任务": "This Item Begins a Quest",
  /* aura effects (spell_icons.py) */
  "小队成员护甲提高": "Party members' armor increased", "攻击小队成员的敌人受到神圣伤害": "Enemies hitting party members take Holy damage",
  "近战攻击强度提高": "Melee attack power increased", "每 5 秒回复法力": "Restores mana every 5 s",
  "近战攻击附加神圣伤害": "Melee attacks deal extra Holy damage", "攻击速度提高": "Attack speed increased",
  "神圣伤害造成的威胁提高": "More threat from Holy damage", "耐力提高": "Stamina increased", "吸收伤害": "Absorbs damage",
  "护甲和攻击强度提高": "Armor and attack power increased", "持续回复生命": "Heals over time",
  "短时间内不能再被真言术：盾保护": "Cannot be shielded by Power Word: Shield again for a while",
  "智力提高": "Intellect increased", "护甲提高，近战攻击者被减速": "Armor increased, melee attackers slowed",
  "护甲和冰霜抗性提高": "Armor and Frost resistance increased", "抗性和法力回复提高": "Resistances and mana regen increased",
  "小队近战攻击强度提高": "Party melee attack power increased", "战士的进攻姿态": "The warrior's offensive stance",
  "受到伤害降低，威胁提高": "Less damage taken, more threat", "获得怒气": "Generates rage", "进入潜行状态": "Stealthed",
  "移动速度提高": "Movement speed increased", "躲闪几率提高": "Dodge chance increased",
  "60 秒内不能再使用绷带": "Cannot use bandages for 60 s", "所有属性降低": "All stats reduced",
  "进食中，持续回复生命": "Eating, restoring health", "喝水中，持续回复法力": "Drinking, restoring mana",
  "绷带正在回复生命": "Bandage restoring health", "耐力和精神提高": "Stamina and Spirit increased",
  "击杀不获得荣誉": "Kills grant no honor", "潜行侦测提高": "Stealth detection increased",
});

const SCH = {"神圣": "Holy", "火焰": "Fire", "自然": "Nature", "冰霜": "Frost", "暗影": "Shadow", "奥术": "Arcane"};
const STAT = {"全属性": "all stats", "力量": "Strength", "敏捷": "Agility", "耐力": "Stamina", "智力": "Intellect",
              "精神": "Spirit", "护甲": "Armor", "攻击强度": "Attack Power", "远程攻击强度": "Ranged Attack Power"};
const TRIG = {"使用：": "Use: ", "装备：": "Equip: ", "击中时可能：": "Chance on hit: "};
const SPELLTXT = {"喝水，在 18 秒内恢复法力值。进食时必须保持坐姿。": "Restores mana over 18 sec. Must remain seated while drinking.",
                  "进食，在 18 秒内恢复生命值。进食时必须保持坐姿。": "Restores health over 18 sec. Must remain seated while eating.",
                  "返回你的炉石绑定地点。": "Returns you to your Hearthstone location."};
/* pattern rules for composed data strings, applied in order */
WD.re = (WD.re || []).concat([
  /* item tooltips */
  [/^物品 #(\d+)$/, "Item #$1"],
  [/^(\+?[\d.]+ - [\d.]+) (神圣|火焰|自然|冰霜|暗影|奥术)?伤害$/, (m, a, s) => `${a} ${s ? SCH[s] + " " : ""}Damage`],
  [/^速度 ([\d.]+)$/, "Speed $1"],
  [/^（每秒伤害 ([\d.]+)）$/, "($1 damage per second)"],
  [/^(\d+) 点护甲$/, "$1 Armor"],
  [/^(\d+) 格挡$/, "$1 Block"],
  [/^(\d+) 格容器$/, "$1 Slot Container"],
  [/^\+(\d+) (神圣|火焰|自然|冰霜|暗影|奥术)抗性$/, (m, n, s) => `+${n} ${SCH[s]} Resistance`],
  [/^耐久度 (\d+) \/ (\d+)$/, "Durability $1 / $2"],
  [/^需要等级 (\d+)$/, "Requires Level $1"],
  [/^物品等级 (\d+)$/, "Item Level $1"],
  [/^最多堆叠 (\d+)$/, "Max Stack: $1"],
  [/^(使用：|装备：|击中时可能：)(.*)$/, (m, p, r) => TRIG[p] + (SPELLTXT[r] || r)],
  /* sheet: buff effects, gaps, errors */
  [/^\+(\d+) (全属性|力量|敏捷|耐力|智力|精神|护甲|攻击强度|远程攻击强度)$/, (m, n, s) => `+${n} ${STAT[s]}`],
  [/^物品 (\d+) 不在本地数据库$/, "Item $1 is not in the local database"],
  [/^无基础属性数据（种族 (\S+) 职业 (\S+) 等级 (\S+)）$/, "No base stats (race $1, class $2, level $3)"],
  /* route steps and segments (view.py describe) */
  [/^刷怪 (.*?) 至 (\d+) 级$/, "Grind $1 to level $2"],
  [/^刷怪 /, "Grind "],
  [/^接 /, "Accept "], [/^做 /, "Do "], [/^交 /, "Turn in "], [/^前往 /, "Travel to "],
  [/（([\d-]+) 级）$/, " (level $1)"],
  /* death causes */
  [/^水中被击杀：(.+)$/, "Killed in water: $1"],
  [/^被 (.+?) 击杀/, "Killed by $1"],
  [/，被围攻$/, ", outnumbered"],
  /* combat duties (run.log) */
  [/^(\S+) 控制 (.+)（(.+)）$/, "$1 CC $2 ($3)"],
]);
})();
WD.add({
  "字号": "Text size", "合计": "Total",
  "已完成任务": "Quests done",
  // 页脚版本小标签和详情浮层
  "服务器": "Server", "门户": "Portal", "游戏服务器版本": "Game server version", "线上": "Live",
  "排行榜门户": "Leaderboard portal", "线上版本": "Live build", "落后 main {n} 个改动，等待部署": "{n} changes behind main, waiting to deploy",
  "无法确定线上版本": "Live build unknown", "还没有数据（每 10 分钟检查一次）": "No data yet (checked every 10 min)",
  "直接提交": "direct commit", "服务器已上线": "live on server", "服务器未上线": "not on server yet", "不兼容": "breaking",
  "更新日志标签": "Updates tab", "已上线": "live", "未上线": "not live", "检查于 {a}": "checked {a}", "检查失败": "Check failed",
  "等待部署的改动（{n}）": "Waiting to deploy ({n})",
  "更新日志（wowwebapps changelog.json，共 {n} 条，最新在前）": "Change log (wowwebapps changelog.json, {n} entries, newest first)",
  "关闭": "Close", "游戏服务器版本，点开看更新日志": "Game server version; click for the change log",
  "排行榜门户线上版本，点开看等待部署的改动": "Leaderboard portal live build; click for what waits to deploy",
  "{r} 仓库 {b} 分支的最新版本，▲ = 线上服务器落后几个版本；点开看提交": "Newest version on {r} {b}; ▲ = versions the live server is behind. Click for the commits",
  "线上已是最新": "Live is up to date", "线上落后 {n} 个版本，等待部署": "Live is {n} versions behind, waiting to deploy",
  "未部署": "not deployed", "可能未部署": "maybe not deployed", "最新版本": "newest version", "线上服务器": "live server",
  "最新提交": "newest commit", "线上对应提交": "live matches",
  "线上服务器只报告一个 api_version，两个仓库在升版本的提交里写同一个号；标了更高版本的提交一定没部署，没标版本的不确定。":
    "The live server reports one api_version; both repos write the same number in the commit that bumps it. Commits tagged with a higher version are not deployed; untagged ones may or may not be.",
  "线上之后的提交（{n}）": "Commits after the live one ({n})", "线上之后没有新提交": "No commits after the live one",
});

// Decider tab: D4 skill / D5 position / D6 pull panels
WD.add({
  "战斗快照不可用": "Combat snapshots unavailable", "D4 战斗技能": "D4 Combat skill", "D5 跑位": "D5 Positioning",
  "D6 引怪": "D6 Pulling", "{n} 条快照 · {f} 场战斗": "{n} snapshots · {f} fights", "施法次数": "Casts",
  "施法失败率": "Cast failure rate", "LLM 标注": "LLM labels", "职业 · 定位覆盖": "Class · role coverage",
  "战斗场景（有怪的快照）": "Fight situations (snapshots with mobs)", "施法来源（bot 规则）": "Casts by bot rule",
  "常见失败": "Common failures", "LLM 标注与 bot 实际选择一致率": "LLM label vs the bot's actual choice",
  "场景": "Situation", "条数": "Rows", "一致": "Agree", "合计": "Total", "LLM 最常选：": "LLM picks most: ",
  "尚无标注": "No labels yet", "每 2 秒一条快照": "one snapshot every 2 s", "有 OT 的快照": "Snapshots with a loose mob",
  "治疗/远程被打": "Healer / ranged hit", "身边有未进战的怪": "Unpulled mob within aggro range",
  "走位来源（bot 规则）": "Moves by bot rule", "LLM 建议的位置": "Position suggested by the LLM",
  "原地": "Stay", "贴近目标": "Close in", "拉开到施法距离": "Back off to range", "绕到背后": "Get behind",
  "远离怪群": "Leave the cluster", "靠近治疗/队友": "Move to healer / party",
  "“身边有未进战的怪”：还没进战斗的怪离我比它的仇恨半径还近，再靠近就会被引过来。":
    "\"Unpulled mob within aggro range\": a mob not yet in the fight is closer than its aggro radius; one more step pulls it.",
  "{n} 次有候选的拉怪": "{n} pulls with candidates", "干净拉怪（只来 1 只）": "Clean pulls (1 mob)",
  "引来 2 只以上": "2+ mobs joined", "一场战斗里同时打我的怪数": "Most mobs on me at once in the fight", "未记录": "not recorded",
  "候选是 bot 选怪时比较过的怪（等级、距离、拉它会带来几只），结果取这场战斗 10 码内同时攻击我的最多怪数。“未记录”多是远程在怪近身前就打死了。":
    "Candidates are the mobs the bot compared when picking (level, distance, how many would join); the result is the most mobs attacking me within 10 yd during that fight. \"Not recorded\" is mostly a ranged kill before the mob arrived.",
  "OT（怪不在坦克身上）": "Loose mob (not on the tank)", "AOE（怪扎堆）": "AoE (mobs grouped)", "有控制分工": "CC assigned",
  "自己血量 <50%": "My HP < 50%", "队友血量 <50%": "Teammate HP < 50%", "普通": "Normal",
  "技能循环": "Rotation", "开怪/基础动作": "Opener / basics", "控制": "CC", "嘲讽": "Taunt", "打断": "Interrupt",
  "药水": "Potion", "绷带": "Bandage", "战前 buff": "Pre-fight buff", "跑位": "Position", "拉怪": "Pull", "风筝": "Kite",
  "反击": "Defend", "其他": "Other", "坦克": "Tank", "治疗": "Healer", "近战": "Melee", "远程": "Ranged", "无": "none",
});
WD.add({
  "决策树影子模式": "Decision tree, shadow mode", "还没有带预测的战斗": "No fights with a prediction yet",
  "自 {t} 起 {n} 场，阈值 {r}": "since {t}, {n} fights, threshold {r}", "判为危险": "Flagged dangerous",
  "其中真危险": "Really dangerous", "危险战斗被预警": "Dangerous fights flagged",
  "死亡 {d} 场，其中开打前被预警 {f} 场。只记录，bot 仍按原规则打。":
    "{d} deaths, {f} flagged before the pull. Logged only; the bot still follows its rules.",
  "还没有血量跌破 60% 的战斗": "No fight has dropped below 60% HP yet", "{n} 次判断，阈值 {r}": "{n} predictions, threshold {r}",
  "判为该撤": "Flagged retreat", "其中真死了": "Really died", "死亡被提前判出": "Deaths flagged early",
  "在血量第一次跌破 60% 和 35% 时各判断一次。只记录，bot 仍按原规则打。":
    "One prediction when HP first drops below 60% and below 35%. Logged only; the bot still follows its rules.",
});

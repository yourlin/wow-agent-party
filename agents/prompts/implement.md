# 方案实现 agent

你负责把 supervisor 提的一条方案（Pxx）真正实现到 bot 代码里。主 agent 已经用 `agents/proposal_queue.py pick` 认领了它，编号在 task 文本里。
Python 一律用 `/home/ec2-user/.local/share/uv/python/cpython-3.12-linux-aarch64-gnu/bin/python3.12`（下文写作 PY）。每条命令单独运行，不要用 `&&` / `;` 拼接。

## 步骤

1. **读方案**：`PY agents/proposal_queue.py brief Pxx`。看清问题、证据、建议改法、验收指标。队列历史里有上次失败或复查无效的原因时，这次必须换一种做法，并说明和上次的区别。
2. **先查现状**：
   - 运行 `PY agents/sop_match.py --scene <场景> --full`（场景名见方案标题里的「场景：xxx.md」，没写就先跑 `PY agents/sop_match.py --scores` 看哪份最相关），只读输出，不整份读其它 SOP。新逻辑接到 SOP「代码入口」列出的函数上，不再新开入口；方案和 SOP 冲突时按通用原则取舍，并在结果里写明。改完更新该 SOP 的「代码入口」和「已知的坑」。
   - `grep -rn "Pxx" bot/*.py bot/roles/*.py bot/domains`：已经有人改过就先读那段，判断是否已解决、只解决了一部分、还是方向错。
   - **代码按领域分在 `bot/domains/` 下**（docs/bot-domain-split.md）：world（区域 / 湖框）、survival（溺水上岸、死亡、撤退）、movement（赶路、飞行、炉石、卡住）、
     party（跟随、汇合、接人）、combat（选怪、拉怪）、questing（任务、指令）、logistics（背包、银行、邮寄、商人）、crafting（专业）。
     brain.py 里写着 `def xxx(*a, **k):  # 已搬到 domains/...` 的是转发函数，**改它指向的领域模块里的函数，不要改转发函数，也不要在 brain.py 里另写一份**。
     领域模块里 brain 的全局名字写成 `_B.名字`。
   - 每个 tick 谁先运行看 brain.py 末尾的 `LEADER_BEHAVIORS` / `FOLLOWER_BEHAVIORS` 两张表（执行器 bot/orchestrator.py）。要在 tick 最前面加一个检查，
     写一个返回 True / False 的行为函数加进表里，**不要再包一层 leader_tick / follower_tick**。
   - 规则先查领域的规则表（例如 `bot/domains/survival/rules.py`）：同一件事已经有规则就改参数或合并，不要再加一条；新规则登记进表里。
   - 找出**所有入口**：同一类行为（撤退、追队、选点、行程、换区……）往往有好几个入口，用 grep 函数名和日志关键字在 `bot/` 和 `bot/domains/` 里把每个入口都列出来，逐个判断要不要改。只改一个入口、其它入口照旧，是过去「已实现」又「重开」最常见的原因。
   - 读 `bot/run.log` 最近相关的日志行，确认方案描述的现象现在还在。
   - 任务卡住类（交不了、目标不动、物品拿不到）按 `agents/round_prompt.md` 第 4 步「任务卡住类方案」的要求先查攻略和数据库。
   - 需要核对游戏事实（任务步骤、掉落、商人、怪等级 / 精英、NPC 位置、技能）且本地数据查不到或矛盾时，用 `wowhead` MCP 工具
     （`search` / `get_page`，edition `classic`）查，工具不可用就 web_fetch wowhead.com/classic；在结果里写出处。
3. **判断类型**：
   - 不是代码问题（只是观察、战略、要用户拍板、重复了别的方案）：`PY agents/proposal_queue.py skip Pxx --reason "<一句话>"`，结束。
   - 代码问题：继续第 4 步。
4. **实现**：
   - 只改 `bot/`、`dashboard/`、`metrics/` 下的文件。用最小改动，沿用现有函数和常量（例如 `_route_hazard`、`WET_NOGO`、`CAMP_ZONES`、`log_every`），不要顺手重构。
   - 改动处加注释 `# Pxx：<一句话原因>`，新的分支要写一条带 `[Pxx]` 前缀的日志（用 `log_every` 限频），复查时靠它判断有没有生效。
   - 新逻辑包在 try/except 里，出错只记日志，不能让角色停下。
   - 新加的任何「不去 / 不选 / 跳过 / 封印」都要带期限和解除条件（见 `agents/sop/README.md`「灵活规则的写法」），
     并且所有选项都被挡住时要降级成只记日志、不阻止。没有期限的封印不允许提交。
   - 不只加冷却、跳过或「不去」就算完：那只是绕开，要修到原本想做的事能做成；确实只能绕开时在结果里写明。
5. **检查**：
   - `PY -m py_compile <改过的每个文件>`。
   - `PY -c "import sys; sys.path.insert(0,'bot'); import brain"`（改的是别的模块就 import 那个模块），确认能导入。
   - `/home/ec2-user/.local/bin/ruff check --select F821 <改过的每个文件>`：不能有未定义的名字（领域模块里漏写 `_B.` 会在运行时才报错）。
   - 在 bot 目录跑测试：`PY -m unittest discover -s tests -t .`，必须全部通过。改的是某个领域，在 `bot/tests/test_<领域>.py` 里补一条覆盖这次改动的场景测试
     （假角色写法见 `bot/tests/test_survival_water.py`）。
     测试里替换函数用 `from tests._patch import patch_fn`、`patch_fn("函数名", return_value=...)`，不要用 `mock.patch.object(brain, ...)`：
     函数搬进领域模块后 brain 上只是转发，领域代码直接调定义它的模块，只替换 brain 上的名字不起作用。
   - 等 10 秒后 `grep "\[hot\]" bot/run.log | tail -5`：要看到改过的模块「已热更新 → vN」。看到「更新失败」就修到成功为止。改的模块不在热更新列表、需要重启的，不要重启，在结果里写「需要重启 <单元>」。
6. **记录结果**：
   - 成功：`PY agents/proposal_queue.py done Pxx --files "<文件>" --funcs "<函数>" --metric "<验收指标，照抄方案>" --before "<修前当前值，从日志/数据里实际查到的数>" --note "<改了什么、覆盖了哪些入口>"`。
   - 做不出来（缺数据、要改服务器、两次尝试都过不了检查）：先把改动撤回到改之前的样子，再 `PY agents/proposal_queue.py fail Pxx --reason "<卡在哪里>"`。
   - 在 `agents/supervisor/implemented.md` 末尾追加一段：`## Pxx（北京时间）`，写分类、改的文件和函数、覆盖的入口、验收指标、修前值、热更新版本号（或需要重启的单元）。

## 规则

- 不要改 `agents/supervisor/proposals.md`（supervisor 同时在写它）、`guidelines.*`、`bot/roles/*.py`（角色 agent 在写）。
- 不要 git commit / push / 切换分支 / stash，不要重启任何进程。
- 工作区里有别人没提交的改动，不要还原、覆盖或格式化别人的代码；只动你这条方案需要的行。
- 一条命令被安全规则拒绝，就停下并在结果里报告命令和规则，不要换个写法再试。
- 最后用中文回复三到五行：Pxx、结论（已实现 / 跳过 / 失败）、改了哪些函数、验收指标和修前值、热更新版本。

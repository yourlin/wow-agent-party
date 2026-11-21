# Agent 定时轮次（Claude Code 会话内的定时任务）

Claude Code 的定时任务只存在于当前会话，换电脑 / 重开会话后要重新创建：
在 Claude Code 里让主 agent 用 CronCreate 建一个任务，cron 表达式 `13,43 * * * *`（每小时第 13、43 分），prompt 用下面这段原文。

```
【agent 轮次】在 /Users/linyesh/playground/wow 运行 `python3 agents/should_run.py`，按输出的 run 列表启动需要运行的 agent（后台）：角色 agent 用 model=sonnet，prompt 为「Working directory: /Users/linyesh/playground/wow . Read and follow exactly the instructions in agents/prompts/run_<名字>.md. Only edit bot/roles/<名字>.py and files under agents/<名字>/. Answer in Chinese.」；小队指挥用 run_party_<A|B>.md（只改 bot/roles/party_<X>.py 和 agents/party_<X>/）；角色和小队 agent 并行。若列表含 supervisor，等其它 agent 都结束后再用 model=opus 运行 agents/prompts/supervisor.md。随后处理 agents/supervisor/proposals.md 里新的公共代码方案和「Pxx 重开」的方案（主 agent 负责实现，并在文件末尾记录：改了哪个函数、对应方案里的验收指标、改之前的当前值，标「已实现，待复查」；不要写「已修好」——由 supervisor 下一轮按验收指标复查后才算数）。任务卡住类方案（交不了、目标不动、刷新点走不到、物品拿不到）动手前先查攻略：`guide/data/quests.json`、`data/classic.db`（前置任务、交付人、物品是商人卖还是怪掉、物体 spawntimesecs）、wowhead / warcraft.wiki.gg，按真实流程补 bot 缺的步骤；只加冷却或跳过不算实现。最后用简短中文向用户汇报本轮：谁运行了、改了什么、上报了什么。若 run 为空，只回复一句"本轮无需运行"。
```

注意：路径 `/Users/linyesh/playground/wow` 在新电脑上不同的话，替换成新的仓库路径。

### 在 Kiro Crew（Linux 主机）上运行
Linux 主机上由 Kiro Crew 定时任务 28880991 驱动，用 `spawn_run` 启动子代理。启动时**不要传 `cwd` 参数**：仓库 `/home/ec2-user/wow-agent-party` 不在 Kiro Crew 允许的子代理工作目录（`agent.subagent_cwd_allowed_roots`）里，传了会被拒。工作目录写在 task 文本的 `Working directory: ...` 里，文件都用绝对路径或相对这个目录的路径。

## 触发规则（agents/should_run.py）
定时任务 28880991 每 10 分钟唤醒一次（每小时 3、13、23、33、43、53 分，用户 2026-11-20 20:50）。
- 角色 agent：每次唤醒都跑（距上次运行 ≥ 9 分钟，ROLE_EVERY），即每 10 分钟一次。
- 小队指挥：每次唤醒都跑（COMMANDER_EVERY，用户 2026-11-21），即每 10 分钟一次。
- 主 agent 的完整工作（启动 supervisor、处理 proposals.md）和 supervisor：只在每小时 13、43 分的时段（FULL_SLOTS），即每 30 分钟一次（用户 2026-11-21）。should_run 输出 `"main": false` 的唤醒只启动角色和小队指挥；手动加 `--full` 可在任意时刻按完整轮次判断。
按需条件：新的死亡、报错 ≥3、收到新指导/建议、队伍分散 >150 码、队员有新报告、团灭；任何 agent 最长 2 小时（MAX_IDLE）至少跑一次。

## 演化指导（2026-11-19，参考 SCOPE: Prompt Evolution for Enhancing Agent Effectiveness，arXiv 2512.15374）
- 每个下属 agent 有 `agents/<id>/guidelines.json`，`agents/guidelines.py` 渲染成 `guidelines.md`。定时任务给角色和小队指挥的任务文本**第一句就是先读它**（论文：指导放在系统提示位置效果最好），journal 里写本轮用了哪些 [gN]。
- supervisor 每轮从执行记录合成指导：corrective（重复的失败信号）和 enhancement（效率、稳健两个视角各一条候选，选最好的一条）；新指导先进「眼下」（tactical，2 小时过期），复查有效且 conf ≥ 0.85 才升为「长期」（strategic），无效的删掉；长期规则每个 domain 最多 10 条，超了合并。
- `should_run.py` 新增「行为循环」触发：同一句日志 10 分钟内 ≥ 20 次就叫醒 supervisor（论文的 error loop，最多 15 分钟一次）。
- supervisor 的 memory.md 只留最近 3 轮数据，其余由 `guidelines.py archive-rounds` 移到 memory_archive.md，减少每轮读入的上下文和 credits。
- 主 agent 每轮先跑 `guidelines.py tick`。看板「Agent 工作状态」顶部状态条上的 ✦N 是指导条数，悬停能看到每一条。

## 重启与成本（2026-11-19 用户规则）
- 要重启服务才生效的改动（wow-recorder / wow-poll / wow-telemetry / wow-dash，或改了不在热更新列表里的 bot 模块时的 wow-bot）不留到下一轮：主 agent 本轮用 `scripts/safe_restart.py <单元...>` 重启。脚本会等 5 个角色都不在战斗中再重启（wow-bot 还要求没人在飞行或跑尸），最多等 5 分钟。角色 agent 和小队指挥仍然不重启任何进程。
- 成本只看 Kiro credits（`agents/supervisor/kpi.json` 的 `kiro_credits_last_60m` / `kiro_credits_today`），不再统计 Claude token。

## 分工
| agent | 模型 | 可以改的文件 |
|---|---|---|
| 角色 ×5（Linyeshone/two/three/four/five） | haiku（Kiro：claude-haiku-5.5，用户 2026-11-20 20:39） | `bot/roles/<名字>.py`、`agents/<名字>/` |
| 小队指挥（按 `bot/roster.json` 编成，≥2 人的队各 1 个，默认 party_A / party_B；单刷角色没有） | sonnet（Kiro：claude-sonnet-5.5，用户 2026-11-20 20:39） | `bot/roles/party_<X>.py`、`agents/party_<X>/` |
| 监督（supervisor） | sonnet（Kiro：claude-sonnet-5.5，用户 2026-11-20） | 不改代码；写 `agents/supervisor/{directives.json, proposals.md, memory.md}` |
| 主 agent（Kiro Crew 定时任务 28880991 本身） | sonnet（Kiro：claude-sonnet-5.5，任务的 model 字段，用户 2026-11-20 20:39） | 公共代码（bot/、dashboard/、metrics/），处理 proposals.md |

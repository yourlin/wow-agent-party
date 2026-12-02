# Agent 定时轮次

轮次由 Kiro Crew 的门控脚本 `~/.kiro/crew/crons/wow_rounds.py` 驱动（每小时 3、13、23、33、43、53 分）：脚本本地运行
`agents/guidelines.py tick` 和 `agents/should_run.py`，有 agent 要运行时才把 `agents/round_prompt.md` 交给会话
「wow-agent-party agent 轮次」，由它用 `spawn_run` 启动子代理。每轮要做的事以 `agents/round_prompt.md` 为准。
（早期在 Mac 上用 Claude Code 会话定时任务跑的那套已经不用了，原文见 git 历史。）

### 在 Kiro Crew（Linux 主机）上运行
报告处理状态（2026-11-27 加）：`agents/report_queue.py` 给每条 report.json 记录处理状态（open / proposal / directive / dup / skip），
存在 `agents/supervisor/report_state.json`。core / strategy 归 supervisor，party 归小队指挥。high 60 分钟、mid 3 小时、low 12 小时算超时；
high 超时 90 分钟还没人处理，看门狗报警并把下一轮变成带 supervisor 的完整轮次。转成方案的报告随方案复查结果关闭。
备用轮次任务 df3a53ec（同一份 round_prompt.md，独立会话，2026-11-27 加）：门控脚本触发后 40 分钟没有新的轮次记录（rounds.jsonl，不算「无需运行」），
就改触发备用任务并发通知；备用也卡住再换回主任务。状态在 `agents/.gate_state.json`。起因：11-27 02:43–08:13 主任务卡住 5.5 小时一轮没跑。
定时任务 28880991 自己的时间表已停用，由上面的门控脚本触发，用 `spawn_run` 启动子代理。启动时**不要传 `cwd` 参数**：仓库 `/home/ec2-user/wow-agent-party` 不在 Kiro Crew 允许的子代理工作目录（`agent.subagent_cwd_allowed_roots`）里，传了会被拒。工作目录写在 task 文本的 `Working directory: ...` 里，文件都用绝对路径或相对这个目录的路径。

## 触发规则（agents/should_run.py）
定时任务 28880991 每 10 分钟唤醒一次（每小时 3、13、23、33、43、53 分，用户 2026-11-20 20:50）。
2026-11-21 16:30（用户）：取消「角色和小队指挥每次唤醒都跑」，恢复按需触发。依据：journal 统计 1,149 轮里 74% 没有改动也没有新上报。
- 角色 agent，立即触发：自己有新死亡；15 分钟报错 ≥3；行为循环（同一句日志 10 分钟 ≥20 次）；收到新指导（directives / advice）；超过 2 小时未运行（MAX_IDLE 兜底）。
- 角色 agent，持续性指标（距上次运行 ≥30 分钟才再触发，RECHECK）：15 分钟施法失败 ≥0.35/战（≥5 战）；15 分钟经验/时不到 60 分钟的一半；15 分钟够不到目标 ≥3 次；15 分钟没有战斗；当前死亡/灵魂状态；脱战血量 <30%；背包 ≥95%。
- 小队指挥：多人死亡（≥2）；团灭；队员有新报告；收到新指导；超过 2 小时未运行；持续性（≥30 分钟）：队伍分散 >150 码、队员经验效率差距 >50%、60 分钟定位变动 ≥3 次。
- 主 agent 的完整工作（启动 supervisor、处理 proposals.md）和 supervisor：只在每小时 13、43 分的时段（FULL_SLOTS），即每 30 分钟一次（用户 2026-11-21）。supervisor 在下属有新报告、团灭、行为循环或 2 小时兜底时运行。should_run 输出 `"main": false` 的唤醒只启动 run 里的 agent；run 为空就只回复一句「本轮无需运行」。手动加 `--full` 可在任意时刻按完整轮次判断。
- 死亡时间（deaths.jsonl）是北京时间，按 UTC+8 换算（11-21 修：原来按本机时区，UTC 主机上每次死亡都被当成新死亡 8 小时）。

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
| 小队指挥（按 `bot/roster.json` 编成，≥2 人的队各 1 个，默认 party_A / party_B；单刷角色没有） | haiku（Kiro：claude-haiku-5.5，用户 2026-11-30 为省成本从 sonnet 改） | `bot/roles/party_<X>.py`、`agents/party_<X>/` |
| 监督（supervisor） | sonnet（Kiro：claude-sonnet-5.5，用户 2026-11-20） | 不改代码；写 `agents/supervisor/{directives.json, proposals.md, memory.md}` |
| 主 agent（Kiro Crew 定时任务 28880991 本身） | sonnet（Kiro：claude-sonnet-5.5，任务的 model 字段，用户 2026-11-20 20:39） | 公共代码（bot/、dashboard/、metrics/），处理 proposals.md |

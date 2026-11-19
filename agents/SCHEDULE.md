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
按需运行，每个 agent 满足任一条件才跑：新的死亡、报错 ≥3、收到新指导/建议、15 分钟没有战斗、队伍分散 >150 码、队员有新报告、团灭；任何 agent 最长 2 小时（MAX_IDLE）至少跑一次。

## 重启与成本（2026-11-19 用户规则）
- 要重启服务才生效的改动（wow-recorder / wow-poll / wow-telemetry / wow-dash，或改了不在热更新列表里的 bot 模块时的 wow-bot）不留到下一轮：主 agent 本轮用 `scripts/safe_restart.py <单元...>` 重启。脚本会等 5 个角色都不在战斗中再重启（wow-bot 还要求没人在飞行或跑尸），最多等 5 分钟。角色 agent 和小队指挥仍然不重启任何进程。
- 成本只看 Kiro credits（`agents/supervisor/kpi.json` 的 `kiro_credits_last_60m` / `kiro_credits_today`），不再统计 Claude token。

## 分工
| agent | 模型 | 可以改的文件 |
|---|---|---|
| 角色 ×5（Linyeshone/two/three/four/five） | sonnet | `bot/roles/<名字>.py`、`agents/<名字>/` |
| 小队指挥 ×2（party_A / party_B） | sonnet | `bot/roles/party_<X>.py`、`agents/party_<X>/` |
| 监督（supervisor） | opus | 不改代码；写 `agents/supervisor/{directives.json, proposals.md, memory.md}` |
| 主 agent（Claude Code 会话本身） | — | 公共代码（bot/、dashboard/、metrics/），处理 proposals.md |

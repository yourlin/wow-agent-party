# WoW Agent Party（cmangos 1.12.1 workshop）

用程序 + 多层 Claude agent 驱动 5 个角色（两个小队）在 workshop 的 cmangos 1.12.1 服务器上组队升级。
评分 = 等级×1000 + 平均装等×50 + 金币。

```
监督 agent（opus，按需）── 指导 / 公共代码方案 ──► 主 agent（Claude Code 会话）
   │                                                    │ 实现公共代码（bot/ dashboard/ metrics/）
   ▼                                                    ▼
小队指挥 ×2（sonnet）── bot/roles/party_X.py ──►  bot/run.py（1 进程 · 5 线程 · 热更新）
角色 agent ×5（sonnet）── bot/roles/<名字>.py ──►      │  MCP JSON-RPC（HTTPS）
                                                        ▼
                                              workshop 游戏服务器
本地：dashboard/（file:// 静态看板，每 10 秒重生成）· metrics/（SQLite 时序库 + KPI）
```

## 目录

| 路径 | 内容 |
|---|---|
| `bot/` | 机器人：`run.py` 入口，`brain.py` 小队逻辑，`tactics.py` 战斗，`lib.py` 移动/寻路，`quests.py`、`professions.py`、`materials.py`、`danger.py`…；`roles/` 是 agent 可改的角色文件和小队战术手册；`hot.py` / `rolectl.py` 热更新 |
| `agents/` | agent 提示词（`prompts/`）、按需调度 `should_run.py`、各 agent 的 memory / journal / report、定时规则 `SCHEDULE.md` |
| `dashboard/` | 观察面板生成器（`poll.py` → `index.html`），`template.html`、`view.py`、`agentview.py`、图标 `assets/` |
| `metrics/` | `recorder.py`（每 30 秒采样写 `metrics.db`）、`kpi.py`（每 5 分钟写 `agents/*/kpi.json`） |
| `guide/` | 本地攻略：任务路线、训练师、天赋、战术 |
| `namigator/` | 本地寻路封装 `navigate.py` + 补丁；上游源码、构建产物和导航网格不在 git 里 |
| `scripts/s3_sync.sh` | 大文件备份 / 恢复（S3） |
| `docs/` | 操作手册 `OPERATIONS.md`、新电脑部署 `SETUP.md` |

## 不在 git 里的东西

| 内容 | 去哪儿拿 |
|---|---|
| `.env`（MCP token、隧道密钥、观察者账号） | 手动安全拷贝；模板见 `.env.example` |
| `namigator/navdata/`（7 GB）、`namigator/build*/`、`data/`、`metrics/metrics.db` | S3：`scripts/s3_sync.sh pull` |
| `wow_data/`（游戏客户端数据 5 GB） | workshop 提供的下载链接重新下载 |
| `benilla/`、`namigator/src/`、`warcraft-tunnel/` | 重新 clone，见 `docs/SETUP.md` |

## 快速开始

```bash
cp .env.example .env && chmod 600 .env     # 填好 token 等
scripts/s3_sync.sh pull                    # 拉导航网格和数据库
cd bot && nohup python3 -u run.py AB > run.log 2>&1 &
cd ../dashboard && nohup python3 -u poll.py > poll.log 2>&1 &
cd ../metrics && nohup python3 -u recorder.py > recorder.log 2>&1 &
open ../dashboard/index.html
```

详细步骤见 [docs/SETUP.md](docs/SETUP.md)，日常操作见 [docs/OPERATIONS.md](docs/OPERATIONS.md)。

## 游戏问题反馈

运行中发现的**游戏本身的问题**提交到 Benilla 项目的 issue：[DamonDeng/benilla/issues](https://github.com/DamonDeng/benilla/issues)。

- 属于这里的：服务器 / MCP 接口返回错误或与文档不符、游戏数据或机制异常（任务、NPC、物品、技能、寻路点等）、workshop 服务端或隧道故障。
- 不属于这里的：本项目 bot / agent / 看板自己的 bug，在本仓库修。
- 内容写清：MCP 工具名和参数、返回原文（去掉 token）、角色和坐标（map, x, y, z）、发生时间（北京时间）、能否复现；相关 `bot/run.log` 片段贴上。
- 提交前先搜一下有没有重复的 issue。

```bash
gh issue create -R DamonDeng/benilla --title "<一句话描述>" --body-file issue.md
```

## 代码风格

`pyproject.toml` 里是 ruff 配置（行宽 120），`.editorconfig` 统一缩进和换行：

```bash
pip install ruff
ruff check bot dashboard metrics agents     # lint
ruff format --diff bot                      # 先看 diff 再决定是否格式化
```

注意：`brain.py` 等模块会在运行时热更新并互相打补丁（有意的重定义、延迟 import），lint 规则已对此放宽。格式化运行中的 bot 文件会立即触发热更新。

## 安全

- 看板服务 `dashboard/serve.py` 只绑定实例私网 IP:8790，只放行 `index.html` 和 `assets/`，并校验 CloudFront 回源头 `X-Origin-Verify`；安全组 `wow-dashboard-cloudfront-8790` 只允许 CloudFront 回源前缀列表访问 8790；对外入口是 CloudFront（HTTPS + Basic Auth，CloudFront Function `wow-dashboard-basic-auth`）。不设 `WOW_DASH_BIND` 时只绑 127.0.0.1。指标是本地 SQLite。
- 密钥只在 `.env`（被 `.gitignore` 排除），代码里不写死 token。
- S3 备份桶：私有、Block Public Access 全开、SSE-S3 加密、开启版本控制。

# 操作手册

## 启动 / 停止

| 进程 | 启动（在 `$ROOT` 下） | 日志 |
|---|---|---|
| bot（5 个角色） | `cd bot && nohup python3 -u run.py AB > run.log 2>&1 &` | `bot/run.log` |
| 看板生成器 | `cd dashboard && nohup python3 -u poll.py > poll.log 2>&1 &` | `dashboard/poll.log` |
| 指标记录 | `cd metrics && nohup python3 -u recorder.py > recorder.log 2>&1 &` | `metrics/recorder.log` |

- 只跑一个小队：`python3 -u run.py A` 或 `run.py B`。
- 查看：`pgrep -fl "run.py|poll.py|recorder.py"`；每种进程只能有 **一个**（尤其 poll.py，重复会互相覆盖 index.html）。
- 停止：`pkill -f "run.py AB"` 等。bot 被停止后角色会停在原地（掉线由服务器处理）。
- 看板：`index.html` 由 poll.py 每 10 秒重生成；本地可直接 file:// 打开，远程经 CloudFront 访问（`dashboard/serve.py`，配置见 `.env` 的 `WOW_DASH_*`），手机浏览器自动切成单列布局。改了 `template.html` / `view.py` 后要 **重启 poll.py**。
- Linux 服务器上用 Python 3.12（与 namigator 扩展一致）并以 `systemd-run --user --setenv=TZ=Asia/Shanghai` 启动：单元 `wow-bot` / `wow-poll` / `wow-recorder` / `wow-dash` / `wow-telemetry`，`systemctl --user status <单元>` 查看。所有时间（run.log、metrics.db、看板）都按进程本地时区写入，**四个进程必须同为北京时间**，否则趋势和日志时间会错位。
- 看板中文名：`dashboard/zh_names.json` 是从世界库 `locales_*` 导出的任务 / 物品 / 怪物 / 物体中文名（`scripts/export_zh_names.py`，一次性）；`dashboard/zh_web.json` 是从 wowhead 经典怀旧服中文站补的技能和本地缺的名字（`scripts/fetch_wowhead_zh.py`），两者冲突时用 wowhead 的。定时器 `wow-zhfetch.timer` 每小时第 7 分钟补一次，日志 `dashboard/zhfetch.log`。中文界面里 `esc()` 按 `D.zn` 替换整段英文名称。

## 热更新（不中断角色）
- `bot/` 里 `brain.py`、`route.py`、`support.py`、`quests.py`、`classes.py`、`items.py`（以及 brain 重新加载的 actions/tactics/professions/materials）保存后自动热更新，日志出现 `[hot] xxx 已热更新 → vN（角色未中断）`。
- `bot/roles/*.py`（角色文件 / 小队战术手册）由 `rolectl` 热加载，先编译检查，失败自动回滚，日志 `[hot] roles.*`。
- `bot/mcp.py`、`run.py`、`hot.py` 不热更新，改了要重启 bot。
- 新函数里用到的 import 要放在模块顶部（热更新是重新执行整个模块）。

## 常见检查
```bash
tail -f bot/run.log | grep -E "\]\[a1\]"          # 看小队 A 队长
grep -E "死亡记录" bot/run.log | tail               # 死亡
python3 agents/should_run.py                       # 哪些 agent 本轮该跑、为什么
cat bot/rates.json                                 # 每个角色每分钟 API 调用
sqlite3 metrics/metrics.db "select * from ledger order by ts desc limit 20"   # 收支流水
```

## 数据文件
| 文件 | 写入者 | 用途 |
|---|---|---|
| `bot/party_A.json` / `party_B.json` | bot | 小队进度（路线步骤、炉石、已学等级） |
| `bot/deaths.jsonl` | bot | 每次死亡：原因、攻击者、死前血量 |
| `bot/combat.jsonl` | bot | 每场战斗 / 每次治疗 |
| `bot/ledger.jsonl` | bot | 每笔金钱变化及类别 |
| `bot/turnin_issues.jsonl` | bot | 交不了的任务 + 攻略重试结果 |
| `metrics/metrics.db` | recorder | 以上数据 + 角色采样 + token 用量 |
| `agents/*/kpi.json` | kpi.py | agent 每轮读取的 15 / 60 分钟指标 |

## agent 体系
见 [agents/SCHEDULE.md](../agents/SCHEDULE.md)。角色 / 小队 agent 只能改自己的 `bot/roles/*.py`；公共代码改动由监督 agent 写进 `agents/supervisor/proposals.md`，主 agent 实现后在文件末尾记录「处理结果」。

## 备份
```bash
scripts/s3_sync.sh push      # 大文件 → S3（navdata、data、metrics.db、namigator 构建）
git add -A && git commit -m "..." && git push   # 代码、提示词、agent 记忆
```
提交前确认 `git status` 里没有 `.env` 或 `linyesh_info*.md`。

## 安全约定
- 唯一的监听端口是看板 `serve.py`（私网 IP:8790，只读、只放行 index.html 和 assets/、校验回源密钥），入口只走 CloudFront（公开只读，不设密码，所以页面里不能出现 token 或其他密钥）；不要再开其他端口，也不要改成 0.0.0.0。
- 不要让外部工具读取 `events`（会把 bot 的事件队列取空）。
- 密钥只放 `.env`；S3 桶保持私有。

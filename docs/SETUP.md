# 新电脑部署

以 macOS / Apple Silicon 为例。路径以仓库根目录 `$ROOT` 为准。

## 1. 代码
```bash
git clone git@github.com:yourlin/wow-agent-party.git && cd wow-agent-party
```

## 2. 密钥
从安全渠道拿到 `.env`（或按 `.env.example` 填写）：
```bash
cp .env.example .env && chmod 600 .env
```
需要：`WOW_MCP_TOKEN_1..5`、`BENILLA_TUNNEL_*`、`WOW_USER/WOW_PASS`、`WOW_S3_BUCKET`。

## 3. 大文件（S3）
需要能访问备份桶的 AWS 凭证（只读即可）：
```bash
scripts/s3_sync.sh pull
```
拉下 `namigator/navdata/`、`namigator/build*/`、`data/classic.db`、`data/player_base_stats.json`、`metrics/metrics.db`。

## 4. 第三方代码
```bash
git clone git@github.com:DamonDeng/benilla.git            # 客户端（记录用的 commit：5c44a14）
git clone git@github.com:DamonDeng/warcraft-tunnel.git    # 服务端桥接，仅参考
git clone --recursive https://github.com/namreeb/namigator.git namigator/src   # commit 54eae69
cd namigator/src && git apply ../patches/namigator-local.diff \
  && (cd recastnavigation && git apply ../../patches/recastnavigation-local.diff)
```
S3 里的 `namigator/build*/` 是本机（arm64，Python 3.12 / 3.15）编译好的扩展；
如果新电脑的 Python 版本不同，按 `namigator/README.md` 重新编译 `pathfind`。

## 5. 游戏客户端数据（只有要开图形客户端时才需要）
按 workshop 文档下载 `wow_data_121` 解压到 `wow_data/`，然后 `./run_client.sh`（需要 Rust 1.98.1）。

## 6. Python
bot / metrics 只用标准库（Python ≥ 3.12，推荐 Homebrew `python3.15`）。
看板图标提取需要 `dashboard/.venv`（Pillow、mpyq），只在重建图标时用：
```bash
python3 -m venv dashboard/.venv && dashboard/.venv/bin/pip install pillow mpyq
```

## 7. 启动
见 [OPERATIONS.md](OPERATIONS.md) 的「启动 / 停止」。

## 8. 定时 agent 轮次
在 Claude Code 里按 [agents/SCHEDULE.md](../agents/SCHEDULE.md) 重新创建定时任务（路径换成新的 `$ROOT`）。

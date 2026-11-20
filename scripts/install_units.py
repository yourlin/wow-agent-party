"""把 wow-agent-party 的常驻服务写成 systemd --user 单元文件（~/.config/systemd/user/），开机自动启动、异常退出自动重启。

原来这些服务都用 `systemd-run --user` 启动，是临时单元，机器重启就没了（2026-11-20 00:03 UTC 重启后全部没起来）。
用户启用了 linger，所以 enable 过的单元开机就会启动，不用登录。

用法：python3 scripts/install_units.py            # 写单元文件
      systemctl --user daemon-reload && systemctl --user enable --now wow-bot wow-poll ...
"""
import os

HOME = os.path.expanduser("~")
REPO = os.path.join(HOME, "wow-agent-party")
PY = os.path.join(HOME, ".local/share/uv/python/cpython-3.12-linux-aarch64-gnu/bin/python3.12")
PATH = ":".join([f"{HOME}/.local/bin", f"{HOME}/.nvm/versions/node/v24.22.1/bin", "/usr/local/bin", "/usr/bin", "/bin"])
DEST = os.path.join(HOME, ".config/systemd/user")

UNITS = {
    "wow-bot": ("机器人：5 个角色线程", f"{REPO}/bot", f"{PY} -u run.py AB", f"{REPO}/bot/run.log", []),
    "wow-poll": ("看板数据轮询，生成 index.html", f"{REPO}/dashboard", f"{PY} -u poll.py", f"{REPO}/dashboard/poll.log", []),
    "wow-dash": ("看板 HTTP（CloudFront 回源）", f"{REPO}/dashboard", f"{PY} -u serve.py", f"{REPO}/dashboard/serve.log", []),
    "wow-recorder": ("指标记录 metrics.db / kpi.json", f"{REPO}/metrics", f"{PY} -u recorder.py", f"{REPO}/metrics/recorder.log", []),
    "wow-telemetry": ("向门户上报 telemetry", REPO, f"{PY} -u bot/telemetry_report.py", f"{REPO}/bot/telemetry.log", []),
    "wow-portal-db": ("门户本地开发 MariaDB", f"{HOME}/wow-portal-dev",
                      f"{HOME}/wow-portal-dev/mariadb/usr/libexec/mariadbd --defaults-file={HOME}/wow-portal-dev/my.cnf",
                      None, []),
    "wow-portal-web": ("门户本地开发 Web（127.0.0.1:8373）", f"{HOME}/wowwebapps",
                       f"{HOME}/wowwebapps/.venv/bin/python -m uvicorn attendee_app.main:app --host 127.0.0.1 --port 8373",
                       None, [f"{HOME}/wow-portal-dev/secrets/portal.env"]),
    "wow-portal-sampler": ("门户本地开发采样器", f"{HOME}/wowwebapps", f"{HOME}/wowwebapps/.venv/bin/python -m attendee_app.sampler",
                           None, [f"{HOME}/wow-portal-dev/secrets/sampler.env"]),
}
AFTER = {"wow-portal-web": "wow-portal-db.service", "wow-portal-sampler": "wow-portal-db.service"}

os.makedirs(DEST, exist_ok=True)
for name, (desc, wd, cmd, log, envf) in UNITS.items():
    L = ["[Unit]", f"Description=wow-agent-party: {desc}", "After=network-online.target" +
         (f" {AFTER[name]}" for _ in [0]).__next__() if name in AFTER else "After=network-online.target", "",
         "[Service]", f"WorkingDirectory={wd}", "Environment=TZ=Asia/Shanghai", "Environment=PYTHONUNBUFFERED=1",
         f"Environment=HOME={HOME}", f"Environment=PATH={PATH}"]
    L += [f"EnvironmentFile={e}" for e in envf]
    L.append(f"ExecStart={cmd}")
    if log:
        L += [f"StandardOutput=append:{log}", f"StandardError=append:{log}"]
    L += ["Restart=on-failure", "RestartSec=10", "", "[Install]", "WantedBy=default.target", ""]
    p = os.path.join(DEST, f"{name}.service")
    with open(p, "w") as f:
        f.write("\n".join(L))
    print("写入", p)

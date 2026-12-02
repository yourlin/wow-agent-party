"""在 5 个角色都不在战斗中时重启 systemd --user 服务（用户规则 2026-11-19：要重启才能生效的改动，非战斗时就重启）。

用法：python scripts/safe_restart.py wow-recorder [wow-poll ...] [--wait 300]
  - 每个角色查一次 MCP status：combat / 飞行中 / 死亡跑尸都算「不能重启」（只对 wow-bot 要求不在飞行和跑尸）。
  - 不满足就每 15 秒再查一次，最多等 --wait 秒（默认 300），超时不重启，退出码 2。
  - 只允许重启本项目的服务。
"""
import argparse
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bot"))
import mcp  # noqa: E402

UNITS = {"wow-bot", "wow-poll", "wow-recorder", "wow-dash"}   # 用户 2026-11-29「停掉上报服务」：wow-telemetry 已停用，不再由 agent 重启


def blockers(strict, allow_ghost=False):
    out = []
    for n in range(1, 6):
        try:
            s = mcp.Agent(n).call("status")
        except Exception as ex:   # noqa: BLE001
            out.append(f"a{n}: status 失败 {repr(ex)[:60]}")
            continue
        if not isinstance(s, dict):
            out.append(f"a{n}: status 返回异常")
            continue
        if s.get("combat"):
            out.append(f"a{n}: 战斗中（攻击者 {s.get('attackers', 0)}）")
        if strict and s.get("flying"):
            out.append(f"a{n}: 飞行中")
        st = (s.get("life") or {}).get("state")
        if allow_ghost and st == "ghost":
            continue   # P732：灵魂卡在旧栈里复活不了时，重启才能解开，跑尸不再算阻塞
        if strict and st not in (None, "alive"):
            out.append(f"a{n}: {(s.get('life') or {}).get('state')}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("units", nargs="+")
    ap.add_argument("--wait", type=int, default=300)
    ap.add_argument("--allow-ghost", action="store_true",
                    help="灵魂状态不算阻塞（战斗、飞行仍阻塞）")
    a = ap.parse_args()
    bad = [u for u in a.units if u not in UNITS]
    if bad:
        print(f"不允许重启：{bad}（只能是 {sorted(UNITS)}）")
        return 1
    strict = "wow-bot" in a.units
    end = time.time() + a.wait
    while True:
        b = blockers(strict, a.allow_ghost)
        if not b:
            break
        if time.time() >= end:
            print("超时，没重启：" + "；".join(b))
            return 2
        print("等待：" + "；".join(b))
        time.sleep(15)
    for u in a.units:
        r = subprocess.run(["systemctl", "--user", "restart", u], capture_output=True, text=True)
        st = subprocess.run(["systemctl", "--user", "is-active", u], capture_output=True, text=True).stdout.strip()
        print(f"重启 {u}：{'成功' if r.returncode == 0 else r.stderr.strip()[:120]}，现在 {st}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

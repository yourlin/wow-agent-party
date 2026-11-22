"""定时轮次第 1 步（用户 2026-11-22「为什么这几个小时所有 agent 都没发现并处理」）。

13:23–20:07 定时任务每 10 分钟照常触发，但主 agent 把 guidelines.py tick、should_run.py、date、tail 拼成一条
shell 命令，被安全策略拦下 / 卡在没人确认的审批上，这一轮就结束了，6 个多小时一个子代理都没启动，
暮色森林连死 200 多次没人管。这个脚本把第 1 步要跑的都放在一个进程里：主 agent 只调用这一条命令，不拼接。

输出：should_run.py 的 JSON，外加 "now"（北京时间）和 "alerts"（不需要 LLM 判断的紧急情况，见 alerts()）。
"""
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
os.environ["TZ"] = "Asia/Shanghai"          # deaths.jsonl / rounds.jsonl 都是北京时间，机器本身是 UTC
time.tzset()


def _run(args):
    r = subprocess.run([PY] + args, cwd=ROOT, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout, r.stderr


def alerts():
    """30 分钟内死亡 ≥8 次、或上一条轮次记录超过 40 分钟：写进输出，主 agent 本轮必须处理 / 汇报。"""
    out = []
    now = time.time()
    try:
        n = 0
        with open(os.path.join(ROOT, "bot", "deaths.jsonl"), encoding="utf-8") as f:
            for ln in f.readlines()[-400:]:
                try:
                    t = time.mktime(time.strptime(json.loads(ln)["time"], "%Y-%m-%d %H:%M:%S"))
                except Exception:   # noqa: BLE001
                    continue
                if 0 <= now - t <= 1800:
                    n += 1
        if n >= 8:
            out.append(f"30 分钟内死亡 {n} 次（连续死亡 / 团灭），本轮先查原因并处理")
    except OSError:
        pass
    try:
        with open(os.path.join(ROOT, "agents", "rounds.jsonl"), encoding="utf-8") as f:
            last = json.loads(f.readlines()[-1])["ts"]
        gap = now - time.mktime(time.strptime(last, "%Y-%m-%d %H:%M:%S"))
        if gap > 2400:
            out.append(f"上一条轮次记录是 {last}，已经 {round(gap / 60)} 分钟没有完成的轮次，本轮汇报里写明原因")
    except Exception:   # noqa: BLE001
        pass
    return out


def main():
    rc, o, e = _run(["agents/guidelines.py", "tick"])
    tick = (o or e).strip().splitlines()[-1:] if (o or e) else []
    rc2, o2, e2 = _run(["agents/should_run.py"] + sys.argv[1:])
    try:
        d = json.loads(o2)
    except ValueError:
        d = {"run": [], "error": (e2 or o2)[-400:]}
    d["now"] = time.strftime("%Y-%m-%d %H:%M:%S")
    d["guidelines_tick"] = tick[0] if tick else ("ok" if rc == 0 else f"exit {rc}")
    d["alerts"] = alerts()
    if d["alerts"]:
        d["main"] = True                     # 有紧急情况：不管是不是 13/43 分的时段，都按完整轮次处理
        if "supervisor" not in d.get("run", []):
            d.setdefault("run", []).append("supervisor")
            d.setdefault("why", {})["supervisor"] = d["alerts"]
    print(json.dumps(d, ensure_ascii=False))


if __name__ == "__main__":
    main()

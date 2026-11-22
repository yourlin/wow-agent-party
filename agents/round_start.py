"""定时轮次第 1 步（用户 2026-11-22「为什么这几个小时所有 agent 都没发现并处理」）。

13:23–20:07 定时任务每 10 分钟照常触发，但主 agent 把 guidelines.py tick、should_run.py、date、tail 拼成一条
shell 命令，被安全策略拦下 / 卡在没人确认的审批上，这一轮就结束了，6 个多小时一个子代理都没启动，
暮色森林连死 200 多次没人管。这个脚本把第 1 步要跑的都放在一个进程里：主 agent 只调用这一条命令，不拼接。

输出：should_run.py 的 JSON，外加 "now"（北京时间）和 "alerts"（不需要 LLM 判断的紧急情况，见 alerts()）。
"""
import calendar
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
BJ = 8 * 3600     # deaths.jsonl / rounds.jsonl / metrics.db 都是北京时间，机器本身是 UTC；按固定 +8 换算，
                  # 不改进程的全局时区（门控脚本在 Kiro Crew 进程里加载本文件）


def _ep(s):
    """北京时间字符串 → epoch"""
    return calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S")) - BJ


def _bj(t):
    """epoch → 北京时间字符串"""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t + BJ))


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
                    t = _ep(json.loads(ln)["time"])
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
        gap = now - _ep(last)
        if gap > 2400:
            out.append(f"上一条轮次记录是 {last}，已经 {round(gap / 60)} 分钟没有完成的轮次，本轮汇报里写明原因")
    except Exception:   # noqa: BLE001
        pass
    out += _metric_alerts(now)
    return out


# 用户 2026-11-22「扩大看门狗检查范围」：没有死人、但经验很低 / 全队不动 / 指标断了，原来都发现不了
XP_LOW_RATIO = 0.3       # 最近 60 分钟全队经验低于「正常每小时」的这个比例
XP_NORMAL_MIN = 3000     # 正常每小时太低（刚上线、数据不够）时不判
IDLE_S = 600             # 全队这么久没有任何动作（live.json）
STALE_S = 900            # 指标库这么久没有新采样


def _metric_alerts(now):
    import sqlite3
    out = []
    db = os.path.join(ROOT, "metrics", "metrics.db")
    try:
        c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        last = c.execute("SELECT max(ts) FROM char_samples").fetchone()[0]
        lt = _ep(last) if last else 0
        if now - lt > STALE_S:
            out.append(f"指标库最后一次采样是 {last}（{round((now - lt) / 60)} 分钟前），记录服务可能停了，agent 看到的指标是旧的")
        else:
            fmt = _bj
            q = ("SELECT name, max(total_xp) - min(total_xp) FROM char_samples WHERE ts >= ? AND ts < ? GROUP BY name")
            cur = sum(v or 0 for _, v in c.execute(q, (fmt(now - 3600), fmt(now))))
            hours = []
            for h in range(1, 49):                    # 之前 48 个整小时，去掉 0（离线 / 重启）
                v = sum(x or 0 for _, x in c.execute(q, (fmt(now - 3600 * (h + 1)), fmt(now - 3600 * h))))
                if v > 0:
                    hours.append(v)
            if len(hours) >= 6:
                # 用上四分位数当「正常每小时」：连续几个小时都很差时，中位数会被拉低，报警就失效了（19:50 实测）
                normal = sorted(hours)[(len(hours) * 3) // 4]
                if normal >= XP_NORMAL_MIN and cur < normal * XP_LOW_RATIO:
                    out.append(f"最近 60 分钟全队经验 {cur}，只有正常每小时（前 48 小时有经验时段的上四分位 {normal}）的 "
                               f"{round(100 * cur / normal)}%，本轮查原因（卡住 / 走错区域 / 在等什么）")
    except Exception:   # noqa: BLE001
        pass
    try:
        with open(os.path.join(ROOT, "dashboard", "live.json"), encoding="utf-8") as f:
            lv = json.load(f)
        acts = [a[0] for v in (lv.get("agents") or {}).values() for a in v if a and isinstance(a[0], (int, float))]
        if now - (lv.get("ts") or 0) > STALE_S:
            out.append(f"实时动作文件 {round((now - (lv.get('ts') or 0)) / 60)} 分钟没更新，bot 可能停了")
        elif acts and now - max(acts) > IDLE_S:
            out.append(f"全队 {round((now - max(acts)) / 60)} 分钟没有任何动作（移动 / 施法 / 交互），可能都卡住了")
    except (OSError, ValueError):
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
    d["now"] = _bj(time.time())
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

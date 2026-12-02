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
    out += _focus_alerts(now)
    out += _report_alerts()
    return out


REPORT_OVERDUE_ALERT_MIN = 90   # high 报告超过这么多分钟没人处理 → 报警（本轮变成带 supervisor 的完整轮次）


def _report_alerts():
    """用户 2026-11-27「会不会出现有报告，迟迟没有响应和处理」：high 报告 60 分钟算超时，
    超时 90 分钟还没人处理就报警，强制下一轮跑 supervisor。"""
    try:
        import subprocess
        p = subprocess.run([sys.executable, os.path.join(ROOT, "agents", "report_queue.py"), "overdue"],
                           capture_output=True, text=True, timeout=30)
        d = json.loads(p.stdout)
        if d["n"] and d["oldest_min"] >= REPORT_OVERDUE_ALERT_MIN:
            return [f"{d['n']} 条 high 报告超时未处理（最久 {d['oldest_min']} 分钟，来自 {'、'.join(d['agents'])}），"
                    f"本轮 supervisor 先处理（agents/report_queue.py open）"]
    except Exception:   # noqa: BLE001
        pass
    return []


# 用户 2026-11-23「这种问题以后要主动发现」：队伍 17 级却一直以 21 级的 Selling Fish 为目标，进度 0/10 好几个小时没人发现。
FOCUS_ABOVE = 2          # 目标任务等级比队伍平均等级高这么多级以上就报警
FOCUS_STUCK_S = 3600     # 同一个目标任务这么久进度一点没涨就报警


def _focus_alerts(now):
    """看门狗：run.log 最近的「当前目标任务: [X]」配合 state.json 的任务日志 —— 目标任务比队伍高 FOCUS_ABOVE 级以上，
    或同一目标 FOCUS_STUCK_S 秒内全队进度没变。进度快照存在 agents/.focus_watch.json。"""
    import re
    out = []
    try:
        with open(os.path.join(ROOT, "bot", "run.log"), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 400000))
            tail = f.read().decode("utf-8", "ignore")
        # 指令步骤（orders）选的目标写成「[指令] 当前目标任务改为 <任务id>」，普通选择写成「当前目标任务: [标题]」；
        # 取两种里最新的一条，id 用 quest_plans.json 换成标题（2026-11-25 看门狗只认后一种，拿 01:47 的旧目标误报「Underground Assault 卡住」）
        ms = list(re.finditer(r"当前目标任务: \[([^\]]+)\]|当前目标任务改为 (\d+)", tail))
        if not ms:
            return out
        title, qid = ms[-1].groups()
        # P646：最新目标行之后出现过「[focus 清空]」或「[P597] 任务 … 停」、且没有新的目标行，说明现在没有目标
        # （P597 用内存里的 skip_focus 搁置，不进 quest_skips.json），不报，并删掉 .focus_watch.json 免得 since 一直累计
        if re.search(r"\[focus 清空\]|\[P597\] 任务 \d+：.*这个任务停", tail[ms[-1].end():]):
            try:
                os.remove(os.path.join(ROOT, "agents", ".focus_watch.json"))
            except OSError:
                pass
            return out
        if not title:
            plans = json.load(open(os.path.join(ROOT, "bot", "quest_plans.json"), encoding="utf-8"))
            title = (plans.get(qid) or {}).get("title") or ""
            if not title:
                return out
        # 2026-11-25：Underground Assault（2040，副本任务）18:55 后已进 quest_skips、不再被选，run.log 里最后一条
        # 「当前目标任务」还是它，看门狗每轮都报「N 分钟进度没变」。跳过表里的任务不报
        try:
            _sk = json.load(open(os.path.join(ROOT, "bot", "quest_skips.json"), encoding="utf-8"))
            if any((v or {}).get("title") == title for v in _sk.values()):
                return out
        except (OSError, ValueError):
            pass
        st = json.load(open(os.path.join(ROOT, "dashboard", "state.json"), encoding="utf-8"))["agents"]
        lvs = [a["status"].get("level_num") or 0 for a in st.values()]
        plv = int(sum(lvs) / len(lvs)) if lvs else 0
        qs = [q for a in st.values() for q in a.get("quests", []) if q.get("title") == title]
        if not qs:
            return out
        qlv = qs[0].get("level") or 0
        if plv and qlv > plv + FOCUS_ABOVE:
            out.append(f"目标任务 [{title}] {qlv} 级，比队伍平均 {plv} 级高 {qlv - plv} 级，太难：查 pick_focus 为什么选它，"
                       f"并查攻略附近有没有合适等级的任务")
        prog = sorted(str(q.get("objectives_progress")) for q in qs)
        p = os.path.join(ROOT, "agents", ".focus_watch.json")
        try:
            w = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            w = {}
        if w.get("title") != title or w.get("prog") != prog:
            json.dump({"title": title, "prog": prog, "since": now}, open(p, "w", encoding="utf-8"), ensure_ascii=False)
        elif now - w.get("since", now) > FOCUS_STUCK_S:
            out.append(f"目标任务 [{title}] {round((now - w['since']) / 60)} 分钟进度没变：查卡在哪一步（攻略 / 来源怪 / 寻路），"
                       f"不要只加冷却")
    except Exception:   # noqa: BLE001 — 看门狗不能因为这里出错就停
        pass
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

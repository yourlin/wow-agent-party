"""成本 tab（用户 2026-11-20：统计每个 agent 的 credit 消耗，分别在哪些环节，单独做个成本界面）。

数据：metrics/metrics.db（metrics/recorder.py 从 ~/.kiro/sessions 的 usage_summary 增量导入，只读）
  credit_events  每一轮（turn）的 credits、时间、来源（cron 定时轮次 / sub 子代理 / chat 主会话）、会话 id
  credit_agent   会话 → agent（角色 5 个、小队指挥、监督、主 agent、主会话、其他子代理）
  credit_detail  这一轮用了哪些工具（按类别计数）、耗时
Kiro 只按「一轮」给 credits，不拆到每次工具调用，所以「环节」按这一轮里各类工具调用的次数比例分摊（标「估」）；
没调用工具的轮次全部记为「思考 / 回复」。
"""
import datetime as dt
import json
import os
import sqlite3
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "metrics", "metrics.db")
CST = dt.timezone(dt.timedelta(hours=8))
WINDOWS = ("1h", "6h", "today", "yesterday", "all")
ORDER = ["main", "supervisor", "party_A", "party_B", "Linyeshone", "Linyeshthree", "Linyeshfour", "Linyeshtwo",
         "Linyeshfive", "other_sub", "chat"]
_cache = {"t": 0.0, "mt": None, "out": None}


def _bounds(now):
    d0 = dt.datetime.fromtimestamp(now, CST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    return {"1h": (now - 3600, now), "6h": (now - 6 * 3600, now), "today": (d0, now),
            "yesterday": (d0 - 86400, d0), "all": (0, now)}


def _fmt(t):
    return dt.datetime.fromtimestamp(t, CST).strftime("%Y-%m-%d %H:%M:%S")


def _cron_expr():
    """优先读 Kiro Crew 定时任务 28880991 的实际配置（改了频率看板自动跟上），读不到再用 SCHEDULE.md 里写的。"""
    try:
        d = json.load(open(os.path.expanduser("~/.kiro/crew/crons.json"), encoding="utf-8"))
        jobs = d.get("jobs", d) if isinstance(d, dict) else d
        for j in (jobs.values() if isinstance(jobs, dict) else jobs):
            if str(j.get("id")) == "28880991":
                e = (j.get("schedule") or {}).get("cron_expr")
                if e:
                    return e
    except (OSError, ValueError, AttributeError):
        pass
    import re
    try:
        txt = open(os.path.join(ROOT, "agents", "SCHEDULE.md"), encoding="utf-8").read()
    except OSError:
        return None
    m = re.search(r"cron 表达式 `([^`]+)`", txt)
    return m.group(1) if m else None


def _schedule():
    """定时轮次的 cron 表达式，换成「每 N 分钟」的说法。"""
    expr = _cron_expr()
    if not expr:
        return None
    mins = expr.split()[0].split(",")
    every = 60 // len(mins) if all(x.isdigit() for x in mins) and 60 % len(mins) == 0 else None
    return {"cron": expr, "every_min": every, "at": [int(x) for x in mins if x.isdigit()]}


def collect(data):
    try:
        mt = os.path.getmtime(DB)
    except OSError:
        return {"error": "metrics.db 不存在"}
    now = time.time()
    if _cache["out"] and _cache["mt"] == mt and now - _cache["t"] < 60:
        return _cache["out"]
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    tabs = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "credit_agent" not in tabs:
        return {"error": "recorder 还没升级（重启 wow-recorder 后生成 credit_agent / credit_detail）"}
    has_model = "model" in {r[1] for r in con.execute("PRAGMA table_info(credit_agent)")}
    rows = con.execute(
        "SELECT e.ts, e.src, e.session, e.credits, COALESCE(a.agent, CASE e.src WHEN 'cron' THEN 'main' "
        "WHEN 'chat' THEN 'chat' ELSE 'other_sub' END), COALESCE(a.kind, ''), d.tools, d.elapsed_ms, %s "
        "FROM credit_events e LEFT JOIN credit_agent a ON a.session = e.session "
        "LEFT JOIN credit_detail d ON d.id = e.id ORDER BY e.ts" % ("a.model" if has_model else "NULL")).fetchall()
    con.close()
    B = _bounds(now)
    ev = []
    for ts, src, sess, cr, ag, kind, tools, ms, model in rows:
        try:
            t = dt.datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=CST).timestamp()
        except (TypeError, ValueError):
            continue
        ev.append((t, ag, kind, sess, cr or 0, json.loads(tools) if tools else None, ms or 0, model))
    out = {"bounds": {k: [round(a), round(b)] for k, (a, b) in B.items()}, "windows": {}, "order": ORDER,
           "first": _fmt(ev[0][0]) if ev else None, "generated": _fmt(now)}
    for w, (a, b) in B.items():
        agents = {}
        hourly = {}
        for t, ag, kind, sess, cr, tools, ms, model in ev:
            if not (a <= t < b):
                continue
            x = agents.setdefault(ag, {"credits": 0.0, "turns": 0, "runs": set(), "phase": {}, "ms": 0,
                                       "kind": kind, "max": 0.0, "detail": 0, "models": {}})
            x["credits"] += cr
            x["turns"] += 1
            x["runs"].add(sess)
            x.setdefault("starts", {}).setdefault(sess, t)
            x["ms"] += ms
            x["max"] = max(x["max"], cr)
            for mdl in (model or "未记录").split(","):         # 一个会话中途换过模型时，credits 平分到各模型（估）
                x["models"][mdl] = x["models"].get(mdl, 0) + cr / max(1, len((model or "未记录").split(",")))
            if tools is not None:
                x["detail"] += 1
                n = sum(tools.values())
                if n:
                    for k, v in tools.items():
                        x["phase"][k] = x["phase"].get(k, 0) + cr * v / n
                else:
                    x["phase"]["思考 / 回复"] = x["phase"].get("思考 / 回复", 0) + cr
            else:
                x["phase"]["未记录"] = x["phase"].get("未记录", 0) + cr
            step = 3600 if w not in ("1h",) else 300
            if w == "all":
                step = 86400
            hb = int((t - a) // step) if w != "all" else int(t // 86400)
            hourly.setdefault(hb, {})
            hourly[hb][ag] = hourly[hb].get(ag, 0) + cr
        for x in agents.values():
            st = sorted((x.pop("starts", {}) or {}).values())
            gaps = [b2 - a2 for a2, b2 in zip(st, st[1:])]
            # 用户 2026-11-20「agent 轮训的频次也要显示」：这段时间里每次运行（会话）的平均间隔、每小时几次
            x["interval_min"] = round(sum(gaps) / len(gaps) / 60, 1) if gaps else None
            span = (min(b, now) - a) / 3600 if w != "all" else max(1e-9, (st[-1] - st[0]) / 3600 if len(st) > 1 else 0)
            x["runs_per_h"] = round(len(st) / span, 2) if span else None
            x["runs"] = len(x["runs"])
            x["credits"] = round(x["credits"], 2)
            x["max"] = round(x["max"], 2)
            x["phase"] = {k: round(v, 2) for k, v in sorted(x["phase"].items(), key=lambda kv: -kv[1])}
            x["models"] = {k: round(v, 2) for k, v in sorted(x["models"].items(), key=lambda kv: -kv[1])}
        tot = round(sum(x["credits"] for x in agents.values()), 2)
        hrs = max(1e-9, (b - a) / 3600) if w != "all" else None
        out["windows"][w] = {"agents": agents, "total": tot,
                             "per_hour": round(tot / hrs, 2) if hrs else None,
                             "series": sorted([[k, {ag: round(v, 2) for ag, v in d.items()}] for k, d in hourly.items()]),
                             "step": 300 if w == "1h" else (86400 if w == "all" else 3600)}
    out["schedule"] = _schedule()
    rts = []
    try:
        for ln in open(os.path.join(ROOT, "agents", "rounds.jsonl"), encoding="utf-8"):
            try:
                r = json.loads(ln)
                tt = dt.datetime.strptime(r["ts"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=CST).timestamp()
                rts.append((tt, len(r.get("ran") or [])))
            except (ValueError, KeyError):
                pass
    except OSError:
        pass
    for w, (a, b) in B.items():
        rr = [r for r in rts if a <= r[0] < b]
        out["windows"][w]["rounds"] = {"n": len(rr), "agents_per_round": round(sum(k for _, k in rr) / len(rr), 1) if rr else None}
    _cache.update(t=now, mt=mt, out=out)
    return out

#!/usr/bin/env python3
"""Daily evolution digest: what the agent system changed about itself in one (Beijing) day.

Collects facts only (no LLM): rounds run, proposals implemented / verified / reopened, guideline
changes, SOP edits (diff against the previous day's snapshot), report handling, code-marker growth,
hot reloads, and the game outcome numbers (deaths, levels). Writes

  docs/evolution/<date>.data.md          the digest (input for the daily narrative)
  docs/evolution/snapshots/<date>/       copies of agents/sop/*.md and agents/*/guidelines.md

The daily cron (「wow-agent-party 每日进化总结」) runs this, then writes docs/evolution/<date>.md
(the narrative used for the workshop summary) and updates docs/evolution/README.md.

  daily_digest.py [YYYY-MM-DD]     default: today in Beijing time
"""
import calendar
import difflib
import glob
import json
import os
import re
import shutil
import sys
import time
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "agents")
OUT = os.path.join(ROOT, "docs", "evolution")


def bj_today():
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + 8 * 3600))


def on_day(ts, day):
    return isinstance(ts, str) and ts.startswith(day)


def jl(path):
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for l in f:
                try:
                    out.append(json.loads(l))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def rounds(day):
    rs = [r for r in jl(os.path.join(A, "rounds.jsonl")) if on_day(r.get("ts"), day)]
    llm = [r for r in rs if r.get("gate") != "script"]
    ran = Counter(a for r in llm for a in (r.get("ran") or []))
    gl = Counter()
    for r in llm:
        for k, v in (r.get("guidelines") or {}).items():
            if isinstance(v, int):
                gl[k] += v
    hours = sorted({r["ts"][11:13] for r in llm})
    gaps, prev = [], None
    now_bj = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() + 8 * 3600))
    bad = [r for r in llm if r["ts"] > now_bj]            # 时间写错（例如写成了 UTC+8 两次）的行不参与空档计算
    for r in sorted((r for r in llm if r["ts"] <= now_bj), key=lambda r: r["ts"]):
        t = calendar.timegm(time.strptime(r["ts"], "%Y-%m-%d %H:%M:%S"))
        if prev and t - prev > 2400:
            gaps.append(f"{time.strftime('%H:%M', time.gmtime(prev))}–{r['ts'][11:16]}（{round((t - prev) / 60)} 分钟）")
        prev = t
    if bad:
        gaps.append(f"另有 {len(bad)} 条轮次记录的时间晚于现在（时间戳写错）")
    return {"total": len(rs), "llm": len(llm), "skipped": len(rs) - len(llm), "ran": ran,
            "guidelines": gl, "active_hours": len(hours), "gaps": gaps,
            "summaries": [f"{r['ts'][11:16]} {(r.get('summary') or '')[:140]}" for r in llm]}


def proposals(day):
    try:
        st = json.load(open(os.path.join(A, "supervisor", "proposal_state.json"), encoding="utf-8"))["proposals"]
    except (OSError, ValueError, KeyError):
        return {}
    ev = Counter()
    done, verified, invalid, reopened, failed = [], [], [], [], []
    for pid, p in st.items():
        for h in p.get("history", []):
            if not on_day(h[0], day):
                continue
            kind = h[1]
            if kind == "verify":
                v = str(h[2]).split()[0]
                ev["verify:" + v] += 1
                if v == "有效":
                    verified.append((pid, p["title"]))
                elif v == "无效":
                    invalid.append((pid, p["title"], str(h[2])[3:90]))
            else:
                ev[kind] += 1
                if kind == "done":
                    done.append((pid, p["title"], (p.get("impl") or {}).get("funcs", "")))
                elif kind == "reopen":
                    reopened.append((pid, p["title"]))
                elif kind == "fail":
                    failed.append((pid, p["title"], str(h[2])[:80]))
    status = Counter(p["status"] for p in st.values())
    return {"events": ev, "done": done, "verified": verified, "invalid": invalid, "reopened": reopened,
            "failed": failed, "status": status}


def new_proposals(day):
    """### Pxx headings written inside this day's supervisor rounds (## 第 N 轮（YYYY-MM-DD HH:MM …）)."""
    out, inday = [], False
    try:
        with open(os.path.join(A, "supervisor", "proposals.md"), encoding="utf-8") as f:
            for l in f:
                if l.startswith("## "):
                    inday = day in l
                elif inday and re.match(r"^### P\d+", l):
                    out.append(l[4:].strip()[:110])
    except OSError:
        pass
    return out


def guideline_log(day):
    c, rows = Counter(), []
    for f in glob.glob(os.path.join(A, "*", "guidelines.log")):
        who = os.path.basename(os.path.dirname(f))
        try:
            for l in open(f, encoding="utf-8", errors="replace"):
                if l.startswith(f"[{day}"):
                    m = re.match(r"\[[^\]]+\]\s*(\S+)", l)
                    kind = m.group(1) if m else "?"
                    c[(who, kind)] += 1
                    if kind not in ("过期",):
                        rows.append(f"{who} {l[12:17]} {l[22:160].strip()}")
        except OSError:
            pass
    # 新增的指导不写日志：按 guidelines.json 里每条的创建时间 t 统计
    for f in glob.glob(os.path.join(A, "*", "guidelines.json")):
        who = os.path.basename(os.path.dirname(f))
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for g in (d.get("items") if isinstance(d, dict) else d) or []:
            if isinstance(g, dict) and on_day(str(g.get("t", "")), day):
                c[(who, "新增")] += 1
                rows.append(f"{who} 新增 {g.get('id')}（{g.get('kind')}/{g.get('scope')}）{(g.get('text') or '')[:110]}")
    return c, rows


def reports(day):
    try:
        items = json.load(open(os.path.join(A, "supervisor", "report_state.json"), encoding="utf-8"))["items"]
    except (OSError, ValueError, KeyError):
        items = {}
    today = [it for it in items.values() if on_day(it.get("time"), day)]
    st = Counter(it["status"] for it in today)
    sev = Counter(it["severity"] for it in today)
    waits = []
    for it in today:
        if it.get("handled") and it["status"] != "legacy":
            try:
                a = calendar.timegm(time.strptime(it["time"][:16], "%Y-%m-%d %H:%M"))
                b = calendar.timegm(time.strptime(it["handled"][:16], "%Y-%m-%d %H:%M"))
                waits.append((b - a) / 60)
            except ValueError:
                pass
    waits.sort()
    # raw count straight from report.json (works before the queue existed)
    raw = Counter()
    for f in glob.glob(os.path.join(A, "*", "report.json")):
        try:
            for r in json.load(open(f, encoding="utf-8")):
                if isinstance(r, dict) and on_day(r.get("time"), day):
                    raw[r.get("severity") or "?"] += 1
        except (OSError, ValueError):
            pass
    return {"status": st, "severity": sev, "raw": raw,
            "median_wait": round(waits[len(waits) // 2]) if waits else None,
            "max_wait": round(waits[-1]) if waits else None}


def outcomes(day):
    deaths = [d for d in jl(os.path.join(ROOT, "bot", "deaths.jsonl")) if on_day(d.get("time"), day)]
    by = Counter(d.get("name") for d in deaths)
    zone = Counter(d.get("zone") for d in deaths)
    lv = {}
    for d in jl(os.path.join(ROOT, "bot", "deaths.jsonl"))[-300:]:
        if d.get("name") and d.get("level"):
            lv[d["name"]] = d["level"]
    try:
        k = json.load(open(os.path.join(A, "supervisor", "kpi.json"), encoding="utf-8"))
        for p in (k.get("parties") or {}).values():
            for n, m in (p.get("members") or {}).items():
                if m.get("level"):
                    lv[n] = m["level"]
        credits = {x: k.get(x) for x in ("kiro_credits_today", "kiro_credits_last_60m") if x in k}
    except (OSError, ValueError):
        credits = {}
    hot = 0
    try:
        with open(os.path.join(ROOT, "bot", "run.log"), encoding="utf-8", errors="replace") as f:
            hot = sum(1 for l in f if "[hot]" in l and "已热更新" in l)
    except OSError:
        pass
    return {"deaths": len(deaths), "by": by, "zone": zone, "levels": lv, "credits": credits, "hot_total": hot}


def markers():
    found = set()
    for d in ("bot", "dashboard", "metrics"):
        for f in glob.glob(os.path.join(ROOT, d, "**", "*.py"), recursive=True):
            try:
                found.update(re.findall(r"\bP\d+\b", open(f, encoding="utf-8", errors="replace").read()))
            except OSError:
                pass
    return found


def user_asks(day):
    """代码和 SOP 里写着「用户 <day>」的注释：当天用户直接提出、由主会话改进去的要求（和 agent 自己发现的区分开）。"""
    out, seen = [], set()
    pat = re.compile(r"用户 ?" + re.escape(day) + r"[^\n]{0,120}")
    files = glob.glob(os.path.join(ROOT, "bot", "*.py")) + glob.glob(os.path.join(A, "sop", "*.md")) + \
        glob.glob(os.path.join(A, "*.py")) + glob.glob(os.path.join(ROOT, "bot", "*.json"))
    for f in files:
        try:
            txt = open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for m in pat.finditer(txt):
            q = re.search(r"「([^」]{4,80})」", m.group(0))
            key = q.group(1) if q else m.group(0)[:60]
            if key in seen:
                continue
            seen.add(key)
            out.append(f"{os.path.relpath(f, ROOT)}：{m.group(0).strip()[:130]}")
    return out


def snapshot(day):
    dst = os.path.join(OUT, "snapshots", day)
    os.makedirs(dst, exist_ok=True)
    for f in glob.glob(os.path.join(A, "sop", "*.md")):
        shutil.copy2(f, os.path.join(dst, "sop_" + os.path.basename(f)))
    for f in glob.glob(os.path.join(A, "*", "guidelines.md")):
        shutil.copy2(f, os.path.join(dst, "guidelines_" + os.path.basename(os.path.dirname(f)) + ".md"))
    with open(os.path.join(dst, "markers.json"), "w") as f:
        json.dump(sorted(markers()), f)
    prev = sorted(d for d in os.listdir(os.path.join(OUT, "snapshots")) if d < day)
    return dst, (os.path.join(OUT, "snapshots", prev[-1]) if prev else None)


def diff_dirs(old, new):
    rows = []
    if not old:
        return ["（第一天，没有前一天的快照可比）"]
    for f in sorted(set(os.listdir(old)) | set(os.listdir(new))):
        if not f.endswith(".md"):
            continue
        a = open(os.path.join(old, f), encoding="utf-8").read().splitlines() if os.path.exists(os.path.join(old, f)) else []
        b = open(os.path.join(new, f), encoding="utf-8").read().splitlines() if os.path.exists(os.path.join(new, f)) else []
        if a == b:
            continue
        d = list(difflib.unified_diff(a, b, lineterm="", n=0))
        add = sum(1 for l in d if l.startswith("+") and not l.startswith("+++"))
        rm = sum(1 for l in d if l.startswith("-") and not l.startswith("---"))
        state = "新增" if not a else ("删除" if not b else "修改")
        rows.append(f"- {f}：{state}，+{add} / -{rm} 行")
        for l in [l for l in d if l[:1] in "+-" and l[:3] not in ("+++", "---")][:6]:
            rows.append(f"    {l[:150]}")
    return rows or ["（没有变化）"]


def main():
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    backfill = "--backfill" in sys.argv          # 补过去的日子：不拍快照（快照只能反映现在的文件）
    day = args[0] if args else bj_today()
    os.makedirs(OUT, exist_ok=True)
    r, p, rep, o = rounds(day), proposals(day), reports(day), outcomes(day)
    gc, grows = guideline_log(day)
    newp = new_proposals(day)
    if backfill:
        snap = prev = None
        mk_now, mk_prev = markers(), None
    else:
        snap, prev = snapshot(day)
        mk_now = set(json.load(open(os.path.join(snap, "markers.json"))))
        mk_prev = set(json.load(open(os.path.join(prev, "markers.json")))) if prev and os.path.exists(os.path.join(prev, "markers.json")) else None
    L = [f"# Agent 自我进化日报数据 · {day}（北京时间）", "",
         "> 本文件由 `agents/daily_digest.py` 自动汇总，只有事实和数字；当天的叙述总结在同目录的 "
         f"`{day}.md`。", ""]
    L += ["## 1. 轮次与调度",
          f"- 门控唤醒 {r['total']} 次，其中真正启动大模型的轮次 {r['llm']} 次、门控判断无需运行 {r['skipped']} 次；有轮次的小时数 {r['active_hours']}/24。",
          "- 各 agent 运行次数：" + ("、".join(f"{k} {v}" for k, v in r["ran"].most_common()) or "无"),
          "- 超过 40 分钟没有轮次的空档：" + ("；".join(r["gaps"]) or "无"), ""]
    L += ["## 2. 方案闭环（发现问题 → 实现 → 复查）",
          f"- 当天新提方案 {len(newp)} 条；队列事件：" + "、".join(f"{k} {v}" for k, v in sorted(p.get('events', {}).items())),
          f"- 队列总状态：" + json.dumps(dict(p.get("status", {})), ensure_ascii=False),
          f"- 代码里的 Pxx 标记：{len(mk_now)} 个" + (f"（比前一天 +{len(mk_now - mk_prev)}）" if mk_prev is not None else ""),
          ""]
    if p.get("done"):
        L.append("### 当天实现的方案")
        L += [f"- {pid} {t[:80]}（{f[:60]}）" for pid, t, f in p["done"]]
        L.append("")
    if p.get("verified") or p.get("invalid") or p.get("reopened") or p.get("failed"):
        L.append("### 复查结论")
        L += [f"- ✅ 有效 {pid} {t[:80]}" for pid, t in p.get("verified", [])]
        L += [f"- ❌ 无效 {pid} {t[:60]}：{n}" for pid, t, n in p.get("invalid", [])]
        L += [f"- 🔁 重开 {pid} {t[:80]}" for pid, t in p.get("reopened", [])]
        L += [f"- ⚠ 实现失败 {pid} {t[:60]}：{n}" for pid, t, n in p.get("failed", [])]
        L.append("")
    if newp:
        L.append("### 当天新提的方案")
        L += [f"- {t}" for t in newp]
        L.append("")
    L += ["## 3. 提示词与规则的演化",
          "- 演化指导（guidelines.log）：" + ("、".join(f"{w} {k} {n}" for (w, k), n in sorted(gc.items())) or "无"),
          f"- 轮次记录里的指导变化合计：" + json.dumps(dict(r["guidelines"]), ensure_ascii=False)]
    if grows:
        L += [f"  - {g}" for g in grows[:20]]
    L += ["", "### 场景 SOP 和各 agent 指导的变化（与前一天快照比）"] + \
        (["（补录的日子没有快照）"] if backfill else diff_dirs(prev, snap)) + [""]
    L += ["## 4. 报告响应",
          "- 当天各 agent 写的报告：" + json.dumps(dict(rep["raw"]), ensure_ascii=False),
          "- 处理状态（报告队列）：" + json.dumps(dict(rep["status"]), ensure_ascii=False),
          f"- 从报告到处理：中位 {rep['median_wait']} 分钟，最长 {rep['max_wait']} 分钟" if rep["median_wait"] is not None
          else "- 从报告到处理：当天没有带处理时间的记录", ""]
    L += ["## 5. 游戏结果",
          f"- 死亡 {o['deaths']} 人次：" + "、".join(f"{k} {v}" for k, v in o["by"].most_common()),
          "- 死亡地区：" + "、".join(f"{k} {v}" for k, v in o["zone"].most_common(5)),
          "- 当前等级：" + "、".join(f"{k} {v}" for k, v in sorted(o["levels"].items())),
          f"- Kiro credits：{json.dumps(o['credits'], ensure_ascii=False)}；bot 热更新累计 {o['hot_total']} 次（run.log 当前文件）", ""]
    ua = user_asks(day)
    L += ["## 6. 用户直接提出的改动（代码 / SOP 里标「用户 " + day + "」的注释，主会话改入）",
          f"- 共 {len(ua)} 处（与上面 agent 自己发现、自己实现的方案区分开）"] + [f"- {u}" for u in ua[:40]] + [""]
    L += ["## 7. 当天轮次摘要（时间顺序）"] + [f"- {s}" for s in r["summaries"]]
    path = os.path.join(OUT, f"{day}.data.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print(path)


if __name__ == "__main__":
    main()

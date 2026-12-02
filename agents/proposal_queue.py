#!/usr/bin/env python3
r"""Proposal queue: turns agents/supervisor/proposals.md into a tracked work queue.

proposals.md stays the supervisor's free-form notebook. This script keeps the
machine-readable status of each proposal in agents/supervisor/proposal_state.json,
so a proposal is either picked and implemented by a worker, or visibly escalated,
instead of being re-reported every round.

Status flow:
  open -> implementing (pick) -> implemented (done) -> verified (verify 有效)
                              \-> open (fail, attempts+1)   \-> open (verify 无效 / reopen)
  attempts >= MAX_ATTEMPTS -> needs_user (shown in the round report)

Commands:
  sync                       re-read proposals.md (new proposals, mentions, 重开 headings)
  pick [--n 1]               claim the best open proposal(s); prints JSON list
  brief Pxx                  print everything proposals.md says about Pxx (for the worker)
  done Pxx --files F --funcs F --metric M --before B [--note N]
  fail Pxx --reason R        the worker could not implement it
  verify Pxx 有效|无效|样本不足 [--note N]     (supervisor)
  reopen Pxx --reason R      (supervisor: implemented but the problem is back)
  skip Pxx --reason R        not a code task (observation / strategy / duplicate)
  pending-verify             implemented, not yet verified (supervisor reads this)
  show                       counts plus the top of the open queue and needs_user
"""
import argparse
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROP = os.path.join(ROOT, "agents", "supervisor", "proposals.md")
STATE = os.path.join(ROOT, "agents", "supervisor", "proposal_state.json")
CODE_DIRS = ["bot", "dashboard", "metrics"]

MAX_ATTEMPTS = 2          # failed implementations / 无效 verifications before asking the user
CLAIM_TTL_S = 45 * 60     # an unfinished claim is released after this (implementers finish in <30 min)
VERIFY_MAX_INSUFF = 4     # 样本不足 this many times ...
VERIFY_MAX_AGE_S = 6 * 3600   # ... or this long after implementation -> must conclude (see verify-due)
RUN_LOG = os.path.join(ROOT, "bot", "run.log")


def log_hits(pid, off):
    """How many bot/run.log lines carry the [Pxx] tag since byte offset `off` (taken at `done`), and the last one."""
    try:
        size = os.path.getsize(RUN_LOG)
        with open(RUN_LOG, "rb") as f:
            f.seek(off if 0 <= off <= size else 0)
            n, last, tag = 0, "", f"[{pid}]".encode()
            for l in f:
                if tag in l:
                    n += 1
                    last = l[:110].decode("utf-8", "replace").strip()
        return n, last
    except OSError:
        return 0, ""
FRESH_LINES = 1500        # only pick proposals mentioned in the last N lines of proposals.md
PRIO = {"最高": 5, "高": 4, "中高": 3, "中": 2, "中低": 1, "低": 0}
NON_CODE = ("观察", "战略", "不立项", "设计讨论")

HEAD = re.compile(r"^###\s+(P\d+)\b(.*)$")
ROUND = re.compile(r"^##\s+第\s*(\d+)\s*轮")


def now():
    # 北京时间，和 rounds.jsonl / proposals.md 一致（主机是 UTC）
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() + 8 * 3600))


def load():
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    return {"proposals": {}, "synced_lines": 0}


def save(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE)


def lines():
    with open(PROP, encoding="utf-8") as f:
        return f.read().splitlines()


def prio_of(text):
    best = None
    for m in re.finditer(r"(最高|中高|中低|高|中|低)", text):
        v = PRIO[m.group(1)]
        best = v if best is None else max(best, v)
    return best


def sections(ls):
    """Yield (pid, start, end, heading_rest, round_no) for every ### Pxx heading."""
    heads, rnd = [], None
    for i, l in enumerate(ls):
        m = ROUND.match(l)
        if m:
            rnd = int(m.group(1))
        m = HEAD.match(l)
        if m:
            heads.append((m.group(1), i, m.group(2).strip(), rnd))
    bounds = [i for i, l in enumerate(ls) if l.startswith("## ") or l.startswith("### ")] + [len(ls)]
    for pid, i, rest, rnd in heads:
        end = next(b for b in bounds if b > i)
        yield pid, i, end, rest, rnd


def code_markers():
    found = set()
    for d in CODE_DIRS:
        p = os.path.join(ROOT, d)
        for dp, _, fs in os.walk(p):
            for fn in fs:
                if fn.endswith(".py"):
                    try:
                        with open(os.path.join(dp, fn), encoding="utf-8") as f:
                            found.update(re.findall(r"\bP\d+\b", f.read()))
                    except OSError:
                        pass
    return found


def sync(st):
    ls = lines()
    props = st["proposals"]
    first = not props
    markers = code_markers() if first else set()
    mention = {}
    for i, l in enumerate(ls):
        for pid in set(re.findall(r"\bP\d+\b", l)):
            mention[pid] = i
    for pid, s, e, rest, rnd in sections(ls):
        body = "\n".join(ls[s:e])
        p = props.get(pid)
        if p is None:
            pr = prio_of(rest)
            if pr is None:
                pr = prio_of("\n".join(x for x in ls[s:e] if "优先级" in x)) or PRIO["中"]
            p = props[pid] = {
                "title": rest[:120], "prio": pr, "line": s, "round": rnd,
                "status": "open", "attempts": 0, "reopens": 0, "history": [],
            }
            if any(k in rest for k in NON_CODE):
                p["status"] = "skipped"
                p["history"].append([now(), "skip", "标题是观察 / 战略类"])
            elif first and pid in markers:
                p["status"] = "legacy"   # already has a code marker before this queue existed
            continue
        # Later headings about an existing proposal: 重开 / 升级 / 补证
        if s < st.get("synced_lines", 0) and not first:
            continue
        pr = prio_of(rest)
        if pr is not None and ("升" in rest or "重开" in rest):
            p["prio"] = max(p["prio"], pr)
        if "重开" in rest and p["status"] in ("implemented", "verified", "legacy", "skipped"):
            p["status"] = "open"
            p["reopens"] += 1
            p["history"].append([now(), "reopen", f"proposals.md 第 {s+1} 行：{rest[:80]}"])
        elif "重开" in rest and p["status"] == "open":
            p["reopens"] += 1
        p["round"] = rnd or p.get("round")
    for pid, i in mention.items():
        if pid in props:
            props[pid]["last_mention"] = i
    # release stale claims
    for pid, p in props.items():
        if p["status"] == "implementing" and time.time() - p.get("claimed_at", 0) > CLAIM_TTL_S:
            p["status"] = "open"
            p["history"].append([now(), "release", f"认领超过 {CLAIM_TTL_S // 60} 分钟未完成（实现 agent 没跑 done/fail/skip）"])
            p["attempts"] += 1
            if p["attempts"] >= MAX_ATTEMPTS:
                p["status"] = "needs_user"
    st["synced_lines"] = len(ls)
    st["total_lines"] = len(ls)
    st["synced_at"] = now()
    return st


def _verify_due(p):
    im = p.get("impl") or {}
    t = im.get("t")
    if not t and im.get("ts"):
        try:
            import calendar
            t = calendar.timegm(time.strptime(im["ts"], "%Y-%m-%d %H:%M:%S")) - 8 * 3600   # ts 是北京时间
        except ValueError:
            t = None
    ins = sum(1 for h in p["history"] if h[1] == "verify" and str(h[2]).startswith("样本不足"))
    return ins >= VERIFY_MAX_INSUFF or bool(t and time.time() - t > VERIFY_MAX_AGE_S)


def score(p, total):
    age = total - p.get("last_mention", p["line"])
    return (p["prio"], -age, p["reopens"])


def candidates(st):
    total = st.get("total_lines", 0)
    out = []
    for pid, p in st["proposals"].items():
        if p["status"] != "open":
            continue
        if total - p.get("last_mention", p["line"]) > FRESH_LINES:
            continue
        out.append((score(p, total), pid))
    out.sort(reverse=True)
    return [pid for _, pid in out]


def brief(pid, max_lines=220):
    ls = lines()
    out, seen = [], set()
    for p, s, e, rest, rnd in sections(ls):
        if p == pid:
            out.append(f"--- proposals.md 第 {s+1}-{e} 行（第 {rnd} 轮）")
            out.extend(ls[s:e])
            seen.update(range(s, e))
    extra = [i for i, l in enumerate(ls) if re.search(rf"\b{pid}\b", l) and i not in seen]
    if extra:
        out.append(f"--- 其它提到 {pid} 的行（最近 30 条）")
        out.extend(f"{i+1}: {ls[i]}" for i in extra[-30:])
    return "\n".join(out[:max_lines])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("pid", nargs="?")
    ap.add_argument("verdict", nargs="?")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--extra-min", type=int, default=PRIO["高"])
    for k in ("files", "funcs", "metric", "before", "note", "reason", "by"):
        ap.add_argument("--" + k, default="")
    a = ap.parse_args()
    st = load()
    pid = (a.pid or "").upper()
    props = st["proposals"]

    if a.cmd == "sync":
        sync(st)
        save(st)
        print(f"synced {len(props)} proposals")
        return
    if a.cmd == "pick":
        sync(st)
        picked = []
        # 用户 2026-11-30 成本优化：第 2 条起只认领优先级 ≥ --extra-min 的（默认高），中低优先的一轮只做 1 条
        cs = candidates(st)
        cs = cs[:1] + [c for c in cs[1:a.n] if props[c]["prio"] >= a.extra_min]
        for c in cs:
            p = props[c]
            p["status"] = "implementing"
            p["claimed_at"] = time.time()
            p["history"].append([now(), "pick", a.by or "round"])
            picked.append({"pid": c, "prio": p["prio"], "title": p["title"], "attempts": p["attempts"]})
        save(st)
        print(json.dumps(picked, ensure_ascii=False))
        return
    if a.cmd == "brief":
        print(brief(pid))
        p = props.get(pid)
        if p and p["history"]:
            print("--- 队列历史")
            for h in p["history"][-10:]:
                print(" ".join(map(str, h)))
        return
    if a.cmd == "pending-verify":
        rows = [(k, p) for k, p in props.items() if p["status"] == "implemented"]
        for k, p in sorted(rows):
            im = p.get("impl", {})
            n, last = log_hits(k, im.get("log_off", -1))
            ins = sum(1 for h in p["history"] if h[1] == "verify" and str(h[2]).startswith("样本不足"))
            due = "【必须下结论】" if _verify_due(p) else ""
            print(f"{due}{k} 实现于 {im.get('ts')}｜日志 [{k}] 命中 {n} 次{('，最后：' + last) if last else ''}｜"
                  f"样本不足已 {ins} 次｜函数 {im.get('funcs')}｜验收 {im.get('metric')}｜修前 {im.get('before')}｜{p['title'][:50]}")
        if not rows:
            print("（没有待复查的方案）")
        return
    if a.cmd == "show":
        sync(st)
        save(st)
        cnt = {}
        for p in props.values():
            cnt[p["status"]] = cnt.get(p["status"], 0) + 1
        print("状态计数:", json.dumps(cnt, ensure_ascii=False))
        print("待实现队列前 8:", " ".join(candidates(st)[:8]) or "空")
        nu = [k for k, p in props.items() if p["status"] == "needs_user"]
        print("需要用户决定:", " ".join(nu) or "无")
        for k in nu:
            last = props[k]["history"][-1] if props[k]["history"] else ""
            print(f"  {k} {props[k]['title'][:60]}｜{last}")
        return

    if pid not in props:
        sys.exit(f"unknown proposal {pid}; run sync first")
    p = props[pid]
    if a.cmd == "done":
        p["status"] = "implemented"
        try:
            off = os.path.getsize(RUN_LOG)
        except OSError:
            off = 0
        p["impl"] = {"ts": now(), "t": time.time(), "files": a.files, "funcs": a.funcs, "metric": a.metric,
                     "before": a.before, "note": a.note, "line_at": st.get("total_lines", 0), "log_off": off}
        p["history"].append([now(), "done", f"{a.files} {a.funcs}"])
    elif a.cmd == "fail":
        p["attempts"] += 1
        p["status"] = "needs_user" if p["attempts"] >= MAX_ATTEMPTS else "open"
        p["history"].append([now(), "fail", a.reason])
    elif a.cmd == "verify":
        v = a.verdict or ""
        if v not in ("有效", "无效", "样本不足"):
            sys.exit("verdict must be 有效 / 无效 / 样本不足")
        if v == "样本不足" and _verify_due(p):
            n, _ = log_hits(pid, (p.get("impl") or {}).get("log_off", -1))
            sys.exit(f"{pid} 已到复查期限（样本不足 ≥{VERIFY_MAX_INSUFF} 次或实现超过 {VERIFY_MAX_AGE_S // 3600} 小时，"
                     f"日志命中 {n} 次）：只能下 有效 / 无效 结论；分支一次都没触发就用 无效 并写「未触发」，"
                     f"场景已不再出现就用 skip --reason")
        p["history"].append([now(), "verify", v + " " + a.note])
        if v == "有效":
            p["status"] = "verified"
        elif v == "无效":
            p["attempts"] += 1
            p["status"] = "needs_user" if p["attempts"] >= MAX_ATTEMPTS else "open"
    elif a.cmd == "reopen":
        p["reopens"] += 1
        p["status"] = "needs_user" if p["attempts"] >= MAX_ATTEMPTS else "open"
        p["history"].append([now(), "reopen", a.reason])
    elif a.cmd == "skip":
        p["status"] = "skipped"
        p["history"].append([now(), "skip", a.reason])
    else:
        sys.exit("unknown command " + a.cmd)
    save(st)
    print(f"{pid} -> {p['status']}")


if __name__ == "__main__":
    main()

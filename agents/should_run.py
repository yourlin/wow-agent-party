"""Decide which agents need to run this cycle (to save tokens). Prints a JSON list of agent ids.

An agent runs when something new happened for it since its last run (journal.md mtime):
new death of its character(s), new errors, a report/advice/directive addressed to it, a worse KPI —
or when it hasn't run for MAX_IDLE seconds. The supervisor runs when any sub-agent reported something
new, a wipe happened, or MAX_IDLE passed.
"""
import json
import os
import time

A = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(A)
MAX_IDLE = 2 * 3600
import sys  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "bot"))
import roster  # noqa: E402
# P107：编成按 bot/roster.json（合队 / 单刷后自动变）。角色名 → 小队键；≥2 人的队才有小队指挥 party_<键>
CHARS = {roster.name(n): k for k, v in roster.parties().items() for n in v}
COMMANDED = roster.commanded()


def mt(p):
    try:
        return os.path.getmtime(p)
    except OSError:
        return 0


def last_run(agent):
    return mt(os.path.join(A, agent, "journal.md"))


def deaths_since(names, t):
    n = 0
    try:
        for ln in open(os.path.join(ROOT, "bot", "deaths.jsonl"), encoding="utf-8"):
            d = json.loads(ln)
            if d.get("name") in names and time.mktime(time.strptime(d["time"], "%Y-%m-%d %H:%M:%S")) > t:
                n += 1
    except OSError:
        pass
    return n


def kpi(agent):
    try:
        return json.load(open(os.path.join(A, agent, "kpi.json")))
    except (OSError, ValueError):
        return {}


LOOP_WIN = 600       # 最近 10 分钟
LOOP_N = 20          # 同一句（数字抹掉）重复这么多次算「行为循环」
NAMES = {1: "Linyeshone", 2: "Linyeshtwo", 3: "Linyeshthree", 4: "Linyeshfour", 5: "Linyeshfive"}


def loops(now):
    """SCOPE 的 corrective 触发：执行记录里有明确的失败信号却一直重复（error loop）。
    返回 {角色名: (次数, 那句日志)}；run.log 的时间是北京时间，和本进程时区无关地按 UTC+8 换算。"""
    import collections
    import re
    p = os.path.join(ROOT, "bot", "run.log")
    try:
        with open(p, "rb") as f:
            f.seek(max(0, os.path.getsize(p) - 2_000_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return {}
    bj = time.gmtime(now + 8 * 3600)
    sod_now = bj.tm_hour * 3600 + bj.tm_min * 60 + bj.tm_sec
    cnt = collections.Counter()
    head = re.compile(r"\[(\d\d):(\d\d):(\d\d)\]\[a(\d)\] (.*)")
    for ln in lines[-6000:]:
        m = head.match(ln)
        if not m:
            continue
        sod = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        age = (sod_now - sod) % 86400
        if age > LOOP_WIN:
            continue
        msg = m.group(5)
        if msg.startswith(("loot:", "集火", "buff ", "evt: cast failed")):   # 正常的高频行
            continue
        cnt[(int(m.group(4)), re.sub(r"-?\d+(\.\d+)?", "#", msg)[:80])] += 1
    out = {}
    for (n, msg), c in cnt.items():
        if c >= LOOP_N and NAMES.get(n) and c > out.get(NAMES[n], (0, ""))[0]:
            out[NAMES[n]] = (c, msg)
    return out


ROLE_EVERY = 600     # 用户 2026-11-20 20:50：角色 agent 每 10 分钟运行一次（定时任务改为每 10 分钟唤醒）
FULL_SLOTS = (13, 43)  # supervisor 和主 agent 处理方案只在每小时 13、43 分的时段（每 30 分钟一次）
COMMANDER_EVERY = 600  # 用户 2026-11-21：小队指挥每 10 分钟运行一次


def full_slot(now):
    m = time.localtime(now).tm_min
    return any(0 <= m - s < 10 for s in FULL_SLOTS)


def main():
    now = time.time()
    full = full_slot(now) or "--full" in sys.argv
    run, why = [], {}
    for name, pk in CHARS.items():
        t = last_run(name)
        k = (kpi(name).get("last_15m") or {})
        reasons = []
        if now - t >= ROLE_EVERY - 60:              # 留 1 分钟余量：唤醒时间略有抖动
            reasons.append("每 10 分钟定时")
        if now - t > MAX_IDLE:
            reasons.append("超过 2 小时未运行")
        if deaths_since({name}, t):
            reasons.append("有新死亡")
        if k.get("errors", 0) >= 3:
            reasons.append("报错")
        if (pk in COMMANDED and mt(os.path.join(A, f"party_{pk}", "advice.json")) > t) \
                or mt(os.path.join(A, "supervisor", "directives.json")) > t:
            reasons.append("收到新的指导")
        fresh = now - mt(os.path.join(A, name, "kpi.json")) < 600          # metrics pipeline is alive
        if fresh and now - t > 1800 and k.get("fights", 0) == 0 and (k.get("now") or {}).get("life") == "alive":
            reasons.append("15 分钟没有战斗")                              # at most every 30 min
        if reasons:
            run.append(name)
            why[name] = reasons
    for pk, names in COMMANDED.items():
        # 用户 2026-11-21：小队指挥改为每 10 分钟运行（和角色一样每次唤醒都跑），不再只在 13、43 分判断
        ag = f"party_{pk}"
        t = last_run(ag)
        reasons = []
        if now - t >= COMMANDER_EVERY - 60:
            reasons.append("每 10 分钟定时")
        if now - t > MAX_IDLE:
            reasons.append("超过 2 小时未运行")
        if deaths_since(set(names), t) >= 2:
            reasons.append("多人死亡")
        if any(mt(os.path.join(A, n, "report.json")) > t for n in names):
            reasons.append("队员有新报告")
        if (kpi(ag).get("spread_now_yd") or 0) > 150:
            reasons.append("队伍分散")
        if reasons:
            run.append(ag)
            why[ag] = reasons
    t = last_run("supervisor")
    subs = list(CHARS) + [f"party_{k}" for k in COMMANDED]
    reasons = []
    if now - t > MAX_IDLE:
        reasons.append("超过 2 小时未运行")
    if any(mt(os.path.join(A, s, "report.json")) > t for s in subs):
        reasons.append("下属有新报告")
    if any((kpi(f"party_{p}").get("wipes_60m") or 0) > 0 for p in COMMANDED):
        reasons.append("团灭")
    lp = loops(now)
    if lp and now - t > 900:                       # 最多 15 分钟一次
        reasons.append("行为循环：" + "；".join(f"{k} {c} 次「{m[:30]}」" for k, (c, m) in lp.items()))
    if reasons and full:
        run.append("supervisor")
        why["supervisor"] = reasons
    roster.write_prompts()                          # 编成变了：run_*.md 跟着更新（没变不写）
    rs = roster.load()
    print(json.dumps({"run": run, "why": why,
                      # 用户 2026-11-21：主 agent 改为每 30 分钟一次。main=false 的唤醒只启动 run 里的 agent，
                      # 不处理 proposals.md、不跑 supervisor（第 4 步跳过）
                      "main": full,
                      "roster": {"parties": {k: [roster.name(n) for n in v] for k, v in rs["parties"].items()},
                                 "commanders": [f"party_{k}" for k in COMMANDED], "solo": roster.solo(),
                                 "note": rs.get("note")}}, ensure_ascii=False))


if __name__ == "__main__":
    main()

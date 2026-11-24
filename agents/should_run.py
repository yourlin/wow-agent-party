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


# 2026-11-24 唤醒去抖：原来按文件修改时间判断「收到新的指导」「队员有新报告」，supervisor 每次重写 directives.json、
# 队员每次往 report.json 追加 core 报告，都会把全部 5 个角色和小队指挥叫醒；它们又写报告 / advice，再互相叫醒，
# 13:24–14:28 连续 7 轮里 6 个 agent「均无代码改动」。改成：
#  - 指导：只有「发给这个 agent 的那几条」内容变了才算新（team + 小队键 + 自己的名字；advice 只看自己的键）
#  - 报告：只有新追加的、scope 是 party / strategy（小队指挥要处理的）或 severity=high 的条目才叫醒小队指挥；
#    core 报告由 supervisor / 主 agent 处理，不叫醒小队指挥
SEEN = os.path.join(A, ".wake_seen.json")


def _seen():
    try:
        return json.load(open(SEEN, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_seen(seen):
    try:
        with open(SEEN + ".tmp", "w", encoding="utf-8") as f:
            json.dump(seen, f)
        os.replace(SEEN + ".tmp", SEEN)
    except OSError:
        pass


def guidance_new(seen, agent, g):
    """agent 上次运行之后，发给它的指导内容有没有变。agent 每跑完一次（journal.md 更新）就把当时的内容记成「已读」；
    判断本身不改状态，所以门控脚本和 round_start 先后调用结果一致。"""
    t = last_run(agent)
    s = seen.get(agent)
    if not s or t > s.get("ran_t", 0):
        seen[agent] = {"g": g, "ran_t": t}
        return False
    return s.get("g") != g


def _digest(obj):
    import hashlib
    return hashlib.sha1(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def guidance_for(agent, party_key):
    """这个 agent 要读的指导内容（directives 的 team / 小队 / 自己 + 小队 advice 里自己的键）。"""
    out = {}
    try:
        d = json.load(open(os.path.join(A, "supervisor", "directives.json"), encoding="utf-8"))
        out["d"] = [d.get("team"), d.get(party_key) if party_key else None, d.get(agent)]
    except (OSError, ValueError, AttributeError):
        pass
    if party_key:
        try:
            out["a"] = json.load(open(os.path.join(A, f"party_{party_key}", "advice.json"), encoding="utf-8")).get(agent)
        except (OSError, ValueError, AttributeError):
            pass
    return _digest(out)


def _bj_ts(s):
    """报告里的北京时间字符串 → epoch 秒（与本进程时区无关）。"""
    import calendar
    return calendar.timegm(time.strptime(s if len(s) > 16 else s + ":00", "%Y-%m-%d %H:%M:%S")) - 8 * 3600


def new_reports(names, t, scopes=("party", "strategy")):
    """names 里各 agent 的 report.json 在 t 之后新追加、要小队指挥处理的条目数。"""
    n = 0
    for nm in names:
        try:
            rs = json.load(open(os.path.join(A, nm, "report.json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for r in rs[-30:] if isinstance(rs, list) else []:
            try:
                ts = _bj_ts(r["time"])
            except (KeyError, ValueError, TypeError, AttributeError):
                continue
            if ts > t and (r.get("scope") in scopes or r.get("severity") == "high" and r.get("scope") != "core"):
                n += 1
    return n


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
    seen = _seen()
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
        if guidance_new(seen, name, guidance_for(name, pk if pk in COMMANDED else None)):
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
        nr = new_reports(names, t)
        if nr:
            reasons.append(f"队员有新报告（要小队处理的 {nr} 条）")
        if guidance_new(seen, ag, guidance_for(ag, pk)):
            reasons.append("收到新的指导")
        if (kpi(ag).get("spread_now_yd") or 0) > 150:
            reasons.append("队伍分散")
        # 2026-11-24：全队长时间不打怪（不是死亡 / 跑尸）也叫醒小队指挥：近 3 小时有 70% 的时间不在战斗，
        # 最长一段 25 分钟没有一场战斗，原来没有任何触发。最多每 30 分钟一次
        idle = [n for n in names if (kpi(n).get("last_15m") or {}).get("fights", 1) == 0
                and ((kpi(n).get("last_15m") or {}).get("now") or {}).get("life") == "alive"]
        if names and len(idle) == len(names) and now - t > 1800:
            reasons.append("全队 15 分钟没有战斗")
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
    _save_seen(seen)                                # 状态先落盘再输出，门控和 round_start 两次调用结果一致
    print(json.dumps({"run": run, "why": why,
                      # 用户 2026-11-21：主 agent 改为每 30 分钟一次。main=false 的唤醒只启动 run 里的 agent，
                      # 不处理 proposals.md、不跑 supervisor（第 4 步跳过）
                      "main": full,
                      "roster": {"parties": {k: [roster.name(n) for n in v] for k, v in rs["parties"].items()},
                                 "commanders": [f"party_{k}" for k in COMMANDED], "solo": roster.solo(),
                                 "note": rs.get("note")}}, ensure_ascii=False))


if __name__ == "__main__":
    main()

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


def bj_ts(s):
    """Beijing-time string from the bot's logs -> epoch seconds, whatever this process's TZ is.
    (time.mktime used the local zone: on the UTC host every death looked 8 h newer and always counted as new.)"""
    import calendar
    return calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S")) - 8 * 3600


def deaths_since(names, t):
    n = 0
    try:
        for ln in open(os.path.join(ROOT, "bot", "deaths.jsonl"), encoding="utf-8"):
            d = json.loads(ln)
            if d.get("name") in names and bj_ts(d["time"]) > t:
                n += 1
    except (OSError, ValueError, KeyError):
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
    except (OSError, ValueError):
        pass
    if party_key:
        try:
            out["a"] = json.load(open(os.path.join(A, f"party_{party_key}", "advice.json"), encoding="utf-8")).get(agent)
        except (OSError, ValueError, AttributeError):
            pass
    return _digest(out)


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
                ts = bj_ts(r["time"] if len(r["time"]) > 16 else r["time"] + ":00")
            except (KeyError, ValueError, TypeError):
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


# 用户 2026-11-21 16:30：恢复按需触发（journal 统计 74% 的轮次什么都没改），按各项指标综合判断。
# 每 10 分钟固定运行取消；一项指标持续偏高时最多每 RECHECK 秒触发一次，避免同一个问题每轮都叫醒 agent。
RECHECK = 1800
SUP_OPEN_N = 3          # 用户 2026-11-30 成本优化：未处理报告攒到这么多条（或有 high）才叫 supervisor
SUP_MIN_GAP = 50 * 60   # 两次 supervisor 至少隔这么久（团灭 / 行为循环 / 报警不受限）
COST_60M_CAP = 45       # 近 60 分钟 Kiro credits 超过这个数：本轮不做完整轮次（不跑 supervisor / 实现代理），报警除外
FULL_SLOTS = (13, 43)  # supervisor 和主 agent 处理方案只在每小时 13、43 分的时段（每 30 分钟一次）
# 角色 agent 的指标阈值（kpi.json last_15m / last_60m）
CAST_FAIL_RATE = 0.35      # 15 分钟施法失败 / 战斗
MIN_FIGHTS = 5             # 比率类指标至少这么多场才算
XP_DROP = 0.5              # 15 分钟经验/时低于 60 分钟的一半
UNREACH_15M = 3            # 15 分钟够不到的目标
LOW_HP = 30                # 当前血量 %（不在战斗中）
BAG_FULL = 0.95            # 背包占用


def char_reasons(name, t, now, lp):
    k15 = kpi(name).get("last_15m") or {}
    k60 = kpi(name).get("last_60m") or {}
    nw = k15.get("now") or {}
    since = now - t
    fresh = now - mt(os.path.join(A, name, "kpi.json")) < 600       # 指标管线还活着
    r = []
    if since > MAX_IDLE:
        r.append("超过 2 小时未运行")
    d = deaths_since({name}, t)
    if d:
        r.append(f"有新死亡 {d} 次")
    if k15.get("errors", 0) >= 3:
        r.append(f"15 分钟报错 {k15['errors']} 次")
    if name in lp:
        r.append(f"行为循环 {lp[name][0]} 次「{lp[name][1][:30]}」")
    if not fresh or since < RECHECK:
        return r
    # 以下是持续性指标：距上次运行满 30 分钟才再触发
    f15 = k15.get("fights", 0)
    if f15 >= MIN_FIGHTS and (k15.get("cast_fails_per_fight") or 0) >= CAST_FAIL_RATE:
        r.append(f"施法失败率 {k15['cast_fails_per_fight']}/战")
    x15, x60 = k15.get("xp_per_hour") or 0, k60.get("xp_per_hour") or 0
    if x60 >= 300 and k60.get("fights", 0) >= 10 and x15 < x60 * XP_DROP:
        r.append(f"经验效率下降（15 分钟 {x15}/时，60 分钟 {x60}/时）")
    if (k15.get("unreachable") or 0) >= UNREACH_15M:
        r.append(f"15 分钟够不到目标 {k15['unreachable']} 次")
    if f15 == 0 and nw.get("life") == "alive":
        r.append("15 分钟没有战斗")
    if nw.get("life") in ("dead", "ghost"):
        r.append("现在是死亡状态")
    if nw.get("life") == "alive" and (nw.get("hp_pct") or 100) < LOW_HP and f15 == 0:
        r.append(f"脱战血量只有 {nw.get('hp_pct')}%")
    if nw.get("bag_total") and nw.get("bag_used", 0) / nw["bag_total"] >= BAG_FULL:
        r.append(f"背包 {nw['bag_used']}/{nw['bag_total']}")
    return r


def full_slot(now):
    m = time.localtime(now).tm_min
    return any(0 <= m - s < 10 for s in FULL_SLOTS)


def main():
    now = time.time()
    full = full_slot(now) or "--full" in sys.argv
    cost_skip = None
    try:                     # 用户 2026-11-30 成本优化：近 60 分钟花得太多，本轮不做完整轮次（--full / 报警时 round_start 照样强制）
        c60 = (kpi("supervisor").get("kiro_credits_last_60m") or 0)
        if full and "--full" not in sys.argv and c60 > COST_60M_CAP:
            full, cost_skip = False, f"近 60 分钟 {c60} credits > {COST_60M_CAP}，跳过本轮完整轮次"
    except Exception:   # noqa: BLE001
        pass
    run, why = [], {}
    lp = loops(now)
    seen = _seen()
    for name, pk in CHARS.items():
        t = last_run(name)
        reasons = char_reasons(name, t, now, lp)
        try:                # 用户 2026-11-23：每天一次，角色 agent 把前一天（UTC）绘本的章节正文改写成自己的口吻
            import storybook
            n = next((k for k, v in NAMES.items() if v == name), None)
            if n and now - t >= RECHECK and storybook.pending_day(n, now):
                reasons.append("每日绘本：昨天的章节正文待写")
        except Exception:   # noqa: BLE001 — 绘本不能影响其它触发
            pass
        g = guidance_for(name, pk if pk in COMMANDED else None)
        if guidance_new(seen, name, g):
            reasons.append("收到新的指导")
        if reasons:
            run.append(name)
            why[name] = reasons
    for pk, names in COMMANDED.items():
        # 用户 2026-11-21 16:30：小队指挥也改回按需触发
        ag = f"party_{pk}"
        t = last_run(ag)
        kp = kpi(ag)
        reasons = []
        if now - t > MAX_IDLE:
            reasons.append("超过 2 小时未运行")
        d = deaths_since(set(names), t)
        if d >= 2:
            reasons.append(f"多人死亡 {d} 次")
        if (kp.get("wipes_60m") or 0) > 0 and d:
            reasons.append("团灭")
        nr = new_reports(names, t)
        if nr:
            reasons.append(f"队员有新报告（要小队处理的 {nr} 条）")
        g = guidance_for(ag, pk)
        if guidance_new(seen, ag, g):
            reasons.append("收到新的指导")
        if now - t >= RECHECK:                      # 持续性指标：最多每 30 分钟一次
            if (kp.get("spread_now_yd") or 0) > 150:
                reasons.append(f"队伍分散 {round(kp['spread_now_yd'])} 码")
            # 2026-11-24：全队长时间不打怪（不是死亡 / 跑尸）也叫醒小队指挥：近 3 小时有 70% 的时间不在战斗，
            # 最长一段 25 分钟没有一场战斗，原来没有任何触发
            idle = [n for n in names if (kpi(n).get("last_15m") or {}).get("fights", 1) == 0
                    and ((kpi(n).get("last_15m") or {}).get("now") or {}).get("life") == "alive"]
            if names and len(idle) == len(names):
                reasons.append("全队 15 分钟没有战斗")
            mem = kp.get("members") or {}
            xs = [m.get("xp_per_hour") or 0 for m in mem.values()]
            if mem and max(xs) - min(xs) > 0.5 * max(1, max(xs)) and max(xs) >= 500:
                reasons.append("队员经验效率差距大")
            if (kp.get("role_changes_60m") or 0) >= 3:
                reasons.append(f"60 分钟定位变动 {kp['role_changes_60m']} 次")
        if reasons:
            run.append(ag)
            why[ag] = reasons
    t = last_run("supervisor")
    subs = list(CHARS) + [f"party_{k}" for k in COMMANDED]
    reasons = []
    if now - t > MAX_IDLE:
        reasons.append("超过 2 小时未运行")
    # 用户 2026-11-30「优化一下成本消耗」：supervisor 占子代理 credits 的 45%（24 小时 25 次、平均 10.9），
    # 原来任何 report.json 有改动就叫醒。改成看报告队列：有 high 未处理、或未处理 ≥ SUP_OPEN_N 条才算；
    # 低优先的攒着，最多等 MAX_IDLE 兜底。同时两次 supervisor 至少隔 SUP_MIN_GAP（团灭 / 行为循环不受限）
    if any(mt(os.path.join(A, s, "report.json")) > t for s in subs):
        try:
            import subprocess
            r = subprocess.run([sys.executable, os.path.join(A, "report_queue.py"), "open", "--owner", "supervisor", "--limit", "50"],
                               capture_output=True, text=True, timeout=30).stdout
            n_open = len([l for l in r.splitlines()[1:] if " high " in l or " mid " in l or " low " in l])
            n_high = len([l for l in r.splitlines()[1:] if " high " in l])
        except Exception:   # noqa: BLE001
            n_open, n_high = SUP_OPEN_N, 1
        if (n_high or n_open >= SUP_OPEN_N) and now - t >= SUP_MIN_GAP:
            reasons.append(f"未处理报告 {n_open} 条（high {n_high}）")
    if any((kpi(f"party_{p}").get("wipes_60m") or 0) > 0 for p in COMMANDED) \
            and any(deaths_since(set(n), t) for n in COMMANDED.values()):
        reasons.append("团灭")
    if lp and now - t > 900:                       # 最多 15 分钟一次
        reasons.append("行为循环：" + "；".join(f"{k} {c} 次「{m[:30]}」" for k, (c, m) in lp.items()))
    if reasons and full:
        run.append("supervisor")
        why["supervisor"] = reasons
    roster.write_prompts()                          # 编成变了：run_*.md 跟着更新（没变不写）
    rs = roster.load()
    try:
        with open(SEEN + ".tmp", "w", encoding="utf-8") as f:
            json.dump(seen, f)
        os.replace(SEEN + ".tmp", SEEN)
    except OSError:
        pass
    print(json.dumps({"run": run, "why": why,
                      # 用户 2026-11-21：主 agent 改为每 30 分钟一次。main=false 的唤醒只启动 run 里的 agent，
                      # 不处理 proposals.md、不跑 supervisor（第 4 步跳过）
                      "main": full, "cost_skip": cost_skip,
                      "roster": {"parties": {k: [roster.name(n) for n in v] for k, v in rs["parties"].items()},
                                 "commanders": [f"party_{k}" for k in COMMANDED], "solo": roster.solo(),
                                 "note": rs.get("note")}}, ensure_ascii=False))


if __name__ == "__main__":
    main()

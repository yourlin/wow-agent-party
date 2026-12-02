"""Follow the guide's per-party route (guide/data/routes.json) step by step.

Each tick the leader asks `current(party)` for the first unfinished step:
  accept  → group walks to the NPC, everyone accepts what's offered
  do      → focus that quest; fight its targets around the step's area
  turnin  → group walks to the NPC, everyone turns in
  travel  → group walks to the next hub
  grind   → kill mobs around the area until the level is reached
Steps that keep failing are skipped (persisted), so a bad step never blocks the party.
"""
import json
import os
import time

import quests as Q
from lib import dist, log

ROUTES = os.path.join(os.path.dirname(__file__), "..", "guide", "data", "routes.json")
TRAINERS = os.path.join(os.path.dirname(__file__), "..", "guide", "data", "trainers.json")
_routes = json.load(open(ROUTES)) if os.path.exists(ROUTES) else {}
_trainers = json.load(open(TRAINERS)) if os.path.exists(TRAINERS) else {}
MAX_TRIES = {"accept": 2, "turnin": 3, "travel": 6, "do": 25, "grind": 10**6}


def steps(party):
    # 小队可以改走别队的路线（B 转场到西部荒野后走 A 的路线，见 migrate.py）
    return (_routes.get(getattr(party, "route_key", None) or party.name) or {}).get("steps", [])


def at(step):
    a = step.get("at") or step.get("dest") or {}
    if a.get("x") is None:
        return None
    return (a["x"], a["y"], a["z"] if a.get("z") is not None else 0.0)


def logs(party):
    """quest id → list of (member, quest) currently in logs."""
    out = {}
    for m in party.members:
        for q in Q.quest_log(m):
            out.setdefault(q["id"], []).append((m, q))
    return out


def giveup_quests(party):
    """战略放弃的任务：Q.SKIP_QUESTS 全局 + 队伍 playbook 的 SKIP_QUESTS（和 brain 选 focus 用同一个集合）。"""
    try:
        import rolectl as RC                     # 延迟导入，避免和 brain/rolectl 循环
        own = getattr(RC.book(party), "SKIP_QUESTS", ()) or ()
    except Exception:
        own = ()
    return set(Q.SKIP_QUESTS) | set(own)


def _giveup_step(party, i, s):
    """P118：接任务步骤的任务在战略放弃名单里：路线正常前进和 revisit 都跳过，每步只写一次日志。"""
    if s.get("action") != "accept" or s.get("quest_id") not in giveup_quests(party):
        return False
    said = party.__dict__.setdefault("_giveup_logged", set())
    if i not in said:
        said.add(i)
        log(party.leader.a, f"[路线] 第 {i} 步 {s.get('quest')} 在战略放弃名单里，跳过")
    return True


def satisfied(party, i, s, ql):
    if i in party.route_skip:
        return True
    act, qid = s.get("action"), s.get("quest_id")
    if act == "accept":
        return qid in ql or qid in party.route_done or _giveup_step(party, i, s)
    if act == "do":
        if qid not in ql:
            return True          # done/turned in or never taken
        return all(q.get("status") == "complete" or not q.get("objectives_progress")
                   or all(o.get("done") for o in q["objectives_progress"]
                          if (o.get("name") or "").lower() == (s.get("target") or "").lower()
                          or not s.get("target"))
                   for _, q in ql[qid])
    if act == "turnin":
        return qid not in ql
    if act == "travel":
        p = at(s)
        return p is None or dist(party.leader.pos, p) < 120
    if act == "grind":
        return party.leader.level >= (s.get("until_level") or 0)
    return True


def current(party):
    """(index, step) of the first unfinished step, or (None, None)."""
    ql = logs(party)
    ss = steps(party)
    # 比手上任务更早的步骤：只有确实交掉过（有人记在 quests_done 里）才算做过。
    # 2026-11-19：B 顺手接了第 146 步的 Filthy Paws，原规则把第 124–145 步洛克莫丹 10–12 级的任务
    # （一个都没接过）全标成跳过，之后路线停在 15 级任务上，B 一下午都在刷怪。
    held = [i for i, s in enumerate(ss) if s.get("action") == "accept" and s.get("quest_id") in ql]
    if held:
        frontier = max(held)
        for i, s in enumerate(ss[:frontier]):
            if s.get("quest_id") not in ql and s.get("action") in ("accept", "do", "turnin") \
                    and done_by_any(party, s.get("quest_id")):
                party.route_done.add(s["quest_id"]) if s.get("action") == "turnin" else None
                party.route_skip.add(i)
    for i in range(party.route_i, len(ss)):
        if not satisfied(party, i, ss[i], ql):
            if i != party.route_i:
                party.route_i = i
                party.save()
            return i, ss[i]
    return None, None


def done_by_any(party, qid):
    d = Q._done_map()
    return any(qid in d.get(m.name, ()) for m in party.members)


def _prereq_missing(party, i, s, ql):
    """P604：接任务步骤的前置任务（quest_template.PrevQuestId > 0）没人交过、也不在任何人的任务栏里 → 回头也接不到
    （第 213 步 Alther's Mill 要先做 Redridge Rendezvous，每 2 小时专程炉石回 Lakeshire 失败一次）。
    出错一律当作没缺前置，不影响原有行为。"""
    try:
        import sqlite3
        db = sqlite3.connect("file:" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "classic.db")
                             + "?mode=ro", uri=True)
        try:
            r = db.execute("SELECT PrevQuestId FROM quest_template WHERE entry = ?", (s.get("quest_id"),)).fetchone()
        finally:
            db.close()
        prev = r[0] if r else 0
        if not prev or prev <= 0 or prev in ql or done_by_any(party, prev):
            return False
        said = party.__dict__.setdefault("_prereq_logged", {})
        if time.time() - said.get(i, 0) > 3600:
            said[i] = time.time()
            log(party.leader.a, f"[P604] [路线] 第 {i} 步 前置 {prev} 未做，跳过（接 {s.get('quest')}）")
        return True
    except Exception as e:   # noqa: BLE001
        log(party.leader.a, f"[P604] 查前置任务出错：{e}")
        return False


REVISIT_EVERY = 7200    # 同一个被跳过的步骤，2 小时内最多回头再试一次


def revisit(party):
    """当前步骤等级太高、只能刷怪时：回头找前面被跳过、等级合适、还没人交过也没在做的接任务步骤，
    取消跳过并把路线指针挪回去。接不到的话 note_try 会再把它跳过（2 次），2 小时后才会再试。
    返回挪回去的步骤号，没有就返回 None。"""
    ss = steps(party)
    ql = logs(party)
    lvl = min(m.level for m in party.members)
    seen = party.__dict__.setdefault("_revisit", {})
    now = time.time()
    lk = getattr(party, "_src_lock_v", None)
    if lk and lk[2] > now:
        # P106 第 2 条：13:34 锁定 Goretusk 期间回头补接 Humble Beginnings，被拉回 Sentinel Hill 约 8 分钟
        return None

    giveup = giveup_quests(party)              # P118：16:33 revisit 把 B 拉回已放弃的 Return to Brock（6392）

    def worth(j):
        s = ss[j]
        if s.get("action") == "accept" and _prereq_missing(party, j, s, ql):
            return False
        return s.get("action") == "accept" and s.get("quest_id") not in ql \
            and s.get("quest_id") not in giveup \
            and not done_by_any(party, s.get("quest_id")) and not too_low(party, s) \
            and lvl - 1 <= (s.get("level") or 0) <= lvl + 1 \
            and getattr(party, "_npc_skip", {}).get(s.get("npc"), 0) <= now   # P102：NPC 记为走不到的不回头
    redo = [j for j in sorted(party.route_skip) if j < min(party.route_i, len(ss)) and worth(j)]
    first = next((j for j in redo if now - seen.get(j, 0) >= REVISIT_EVERY), None)
    if first is None:
        return None
    qids = {ss[j].get("quest_id") for j in redo if j >= first}
    for j in redo:
        seen[j] = now
    party.route_skip -= {j for j in party.route_skip if first <= j < party.route_i
                         and ss[j].get("quest_id") in qids}
    party.route_tries = {k: v for k, v in party.route_tries.items() if k < first}
    party.route_i = first
    party.save()
    log(party.leader.a, f"[路线] 当前步骤等级太高，回头做之前跳过的 {len(qids)} 个同级任务，"
                        f"从第 {first} 步（接 {ss[first].get('quest')}，{ss[first].get('level')} 级）开始")
    return first


def note_try(party, i, s):
    """Count attempts; skip the step if it keeps failing."""
    party.route_tries[i] = party.route_tries.get(i, 0) + 1
    if party.route_tries[i] > MAX_TRIES.get(s.get("action"), 5):
        party.route_skip.add(i)
        # P102：刚因多次失败跳过的步骤，REVISIT_EVERY 内 revisit 不再选回来（13:07 跳过 145 后 6 秒又选回 145）
        party.__dict__.setdefault("_revisit", {})[i] = time.time()
        party.save()
        log(party.leader.a, f"[路线] 第 {i} 步 {s.get('action')} {s.get('quest') or s.get('to')} 多次失败，跳过")


def too_low(party, s):
    """Quest above what the party can handle right now."""
    lvl = min(m.level for m in party.members)
    slack = 2                       # 低等级队伍别去比自己高 3 级以上的任务区（矿洞团灭的教训）
    return s.get("level") and s["level"] > lvl + slack


def describe(i, s):
    a = s.get("action")
    zh = {"accept": "接", "do": "做", "turnin": "交", "travel": "前往", "grind": "刷怪"}.get(a, a)
    what = s.get("quest") or s.get("to") or s.get("target") or ""
    extra = f" → {s['npc']}" if s.get("npc") else (f" 至 {s['until_level']} 级" if a == "grind" else "")
    return f"[路线 {i}] {zh} {what}{extra}"


# ---------------- trainers ----------------
def nearest_trainer(m):
    """P89：同地图最近的本职业训练师和距离（不管上限），用于「超过上限」日志。"""
    ts = [t for t in ((_trainers.get(m.cls.capitalize()) or {}).get("trainers") or [])
          if t.get("map", 0) == m.map and t.get("x") is not None]
    if not ts:
        return None, None
    t = min(ts, key=lambda t: dist(m.pos, (t["x"], t["y"])))
    return t, dist(m.pos, (t["x"], t["y"]))


_P683_T = [0.0]


def _p683_log(m, msg):
    """P683：每 10 分钟最多写一条。"""
    if time.time() - _P683_T[0] > 600:
        _P683_T[0] = time.time()
        log(m.a, msg)


def trainer_for(m, skip=None, max_d=700, want=None):
    """最近的本职业训练师（max_d 码内，默认 700）。P67：skip（npc 名 → 到期时间，即 party._npc_skip）里还没到期的跳过，
    换下一个；有更近的训练师被跳过时放宽到 1500 码（Coldridge 的 Marryk 翻山走不到 → Kharanos 的 Sparkmantle）。
    P89：落后一级以上或缺关键技能时调用方传 max_d=2000（Westfall → Goldshire 约 1200 码）。
    P90 第 3 条：want=教所缺 rank 的训练师 npc_id 集合，不在里面的训练师跳过（Jorik Kerridan 不教 Backstab Rank 2）。"""
    import time as _t
    cls = m.cls.capitalize()
    ts = (_trainers.get(cls) or {}).get("trainers") or []
    ts = [t for t in ts if t.get("map", 0) == m.map and t.get("x") is not None]
    if want:
        ts = [t for t in ts if t.get("npc_id") is None or t.get("npc_id") in want]
    if not ts:
        return None
    ts.sort(key=lambda t: dist(m.pos, (t["x"], t["y"])))
    now = _t.time()
    skipped = False
    for t in ts:
        if skip and skip.get(t.get("npc"), 0) > now:
            skipped = True
            continue
        try:    # P683：同点（60 码内）已有训练师被封（未到期）时，这一个也跳过，不依赖封禁时有没有把同点的一并写进 skip
            if skip and any(skip.get(o.get("npc"), 0) > now and dist((o["x"], o["y"]), (t["x"], t["y"])) <= 60
                            for o in ts if o is not t):
                skipped = True
                _p683_log(m, f"[P683] {t.get('npc')} 与已封训练师同点（60 码内），一并跳过")
                continue
        except Exception as ex683:   # noqa: BLE001
            _p683_log(m, f"[P683] 同点封禁判断出错：{repr(ex683)[:80]}")
        return t if dist(m.pos, (t["x"], t["y"])) < max(max_d, 1500 if skipped else 0) else None
    return None

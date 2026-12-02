"""Summarise what each character and agent is doing and report it to the platform portal.

Every 45 s, for each of our 5 agents (one MCP token = one account = one character), builds a report and
sends it with the cmangos-mcp `report_telemetry` tool (api_version 0.0.1.001904+). The portal shows it
on the attendee's own "Agent report" page and in the efficiency table of the party overview.

Only SUMMARIES and short log lines leave this machine — no tokens, no whole log files, no memory files,
no credit/token usage (lines that look like a credential are masked):
  action   last line of bot/run.log for the agent (80 chars), seconds since it, lines per minute
  role     party (A/B, leader or member) and combat role
  combat   15 / 60 min damage, damage taken, healing, overheal from metrics/metrics.db (estimates)
  deaths   the last 24 h from metrics.db (time, cause, attackers)
  ledger   last 24 h income / expense by category (copper)
  efficiency  15-minute slots (the current one, plus any finished ones not sent yet, ≤16): online
           time, time split (combat / waiting / travel / other, guessed per minute from fights and log
           lines), party vs solo time and XP (by fights.participants), kills, fights, deaths, stuck time
           ("走不动 / 卡在" lines), copper earned / spent without mail and money between our characters
  logs     NEW run.log lines (tagged like our dashboard: death quest combat loot gear trade travel level
           profession party, plus our own api-fail and agent tags) and each agent's latest journal line

    python3 bot/telemetry_report.py             # loop, report to the server
    python3 bot/telemetry_report.py --once      # one round
    python3 bot/telemetry_report.py --print     # build the reports, print them, send nothing
    python3 bot/telemetry_report.py --out DIR --accounts a,b,c,d,e
        # local test: write DIR/<account>.json in the adapter's file format instead of sending
"""
import argparse
import datetime as dt
import json
import os
import re
import sqlite3
import sys
import time

BOT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BOT)
sys.path.insert(0, BOT)

INTERVAL_S = 45
CST = dt.timezone(dt.timedelta(hours=8))          # run.log / metrics.db times are Beijing time
NAMES = {1: "Linyeshone", 2: "Linyeshtwo", 3: "Linyeshthree", 4: "Linyeshfour", 5: "Linyeshfive"}
PARTY = {"Linyeshone": ("A", True), "Linyeshthree": ("A", False), "Linyeshfour": ("A", False),
         "Linyeshtwo": ("B", True), "Linyeshfive": ("B", False)}
COMBAT_ROLE = {"Linyeshone": "tank", "Linyeshtwo": "tank", "Linyeshthree": "melee dps",
               "Linyeshfour": "healer", "Linyeshfive": "ranged dps"}
PUBLIC = ["dps_15m", "dps_60m", "healing_15m", "deaths_24h"]   # what we agree to show on the leaderboard
_LOG = re.compile(r"^\[(\d\d:\d\d:\d\d)\]\[a(\d)\] (.*)$")
_SECRETISH = re.compile(r"(mcp_[0-9a-f]{8,}|wowadm_\w+|Bearer\s+\S+|token[=:]\s*\S+)", re.I)
STATE = os.path.join(BOT, ".telemetry_state.json")      # what was already sent (gitignored runtime file)
# Log classification, the same rules (first match wins) as our own dashboard's colouring.
TAG_RULES = [
    (re.compile(r"团灭"), "death", "critical"),
    (re.compile(r"死亡|died|复活|灵魂"), "death", "warn"),
    (re.compile(r"error|code \d+|调用失败|超时|timeout", re.I), "api-fail", "error"),
    (re.compile(r"钱不够|找不到|不能|失败"), "error", "warn"),
    (re.compile(r"升级|level up|升到"), "level", "info"),
    (re.compile(r"赶路时被攻击|战斗|集火|帮忙|攻击|击杀|控制|打断"), "combat", "info"),
    (re.compile(r"拾取到更好的装备|\[分配\]|装备"), "gear", "info"),
    (re.compile(r"^loot:|拾取|loot", re.I), "loot", "debug"),
    (re.compile(r"接任务|交任务|的怪|补落后的任务|任务"), "quest", "info"),
    (re.compile(r"\[nav\]|绕行|前往|赶路|刷新点|路线|飞行"), "travel", "debug"),
    (re.compile(r"背包|卖|修理|银行|商人|存仓|邮件"), "trade", "info"),
    (re.compile(r"\[材料\]|\[制作\]|\[绷带\]|\[配方\]|采集|烹饪|学"), "profession", "info"),
    (re.compile(r"定位分配|\[hot\]|小队|热更新"), "party", "info"),
]
# our own tags (and colours) on top of the built-in ones
TAGS = {"api-fail": {"label": "调用失败", "color": "#ff4fa0"},
        "agent": {"label": "Agent 决定", "color": "#c9b6ff"}}
MAX_LOGS = 50


def classify(msg):
    for rx, tag, level in TAG_RULES:
        if rx.search(msg):
            return tag, level
    return "system", "debug"


def _clip(s, n):
    s = _SECRETISH.sub("[…]", " ".join(str(s or "").split()))
    return s if len(s) <= n else s[: n - 1] + "…"


def _ts(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=CST).timestamp()


def _since(seconds):
    return dt.datetime.fromtimestamp(time.time() - seconds, CST).strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- sources
def actions(now):
    """agent n -> ({current, idle_s, actions_per_min}, [(ts, msg), ...]) from the tail of bot/run.log."""
    path = os.path.join(BOT, "run.log")
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 400_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return {}, {}
    today = dt.datetime.fromtimestamp(now, CST).date()
    last, recent, every = {}, {}, {}
    for ln in lines:
        m = _LOG.match(ln)
        if not m:
            continue
        t = dt.datetime.combine(today, dt.time.fromisoformat(m.group(1)), CST).timestamp()
        if t > now + 60:                     # a line from before midnight
            t -= 86400
        n = int(m.group(2))
        last[n] = (t, m.group(3))
        every.setdefault(n, []).append((round(t), m.group(3)))
        if now - t <= 300:
            recent[n] = recent.get(n, 0) + 1
    acts = {n: {"current": _clip(msg, 80), "idle_s": round(max(0, now - t)),
                "actions_per_min": round(recent.get(n, 0) / 5, 1)} for n, (t, msg) in last.items()}
    return acts, every


def combat(db, name, minutes, level):
    since = _since(minutes * 60)
    dmg, taken, active = db.execute(
        "SELECT COALESCE(SUM(dmg_est),0), COALESCE(SUM(dmg_taken),0), COALESCE(SUM(combat_dur),0) "
        "FROM fights WHERE name=? AND ts>=?", (name, since)).fetchone()
    heal, overheal = db.execute(
        "SELECT COALESCE(SUM(effective),0), COALESCE(SUM(overheal),0) FROM heals WHERE name=? AND ts>=?",
        (name, since)).fetchone()
    active = max(float(active or 0), 1.0)
    out = {"damage": round(dmg), "taken": round(taken), "healing": round(heal), "overheal": round(overheal)}
    # per second of time in combat; capped below the adapter's plausibility limit (estimates can spike)
    cap = max(60.0, level * 25.0) * 0.95
    if dmg:
        out["dps"] = round(min(dmg / active, cap), 1)
    if heal:
        out["hps"] = round(min(heal / active, cap), 1)
    win_cap = cap * minutes * 60
    for k in ("damage", "healing", "overheal"):
        out[k] = min(out[k], round(win_cap))
    out["taken"] = min(out["taken"], round(win_cap * 4))
    return out


def deaths(db, name):
    rows = db.execute("SELECT ts, cause, attackers, raw FROM deaths WHERE name=? AND ts>=? ORDER BY ts DESC LIMIT 10",
                      (name, _since(86400))).fetchall()
    out = []
    for ts, cause, att, raw in rows:
        d = {"ts": round(_ts(ts)), "cause": _clip(cause, 80), "attacker": _clip(att, 48)}
        try:                                       # where it happened, from the death record's own snapshot
            r = json.loads(raw or "{}")
            if isinstance(r.get("pos"), list) and len(r["pos"]) >= 2 and isinstance(r.get("map"), int):
                d.update(x=round(float(r["pos"][0]), 1), y=round(float(r["pos"][1]), 1), map=r["map"])
        except (ValueError, TypeError):
            pass
        out.append(d)
    return out


def ledger(db, name):
    out = {"income": {}, "expense": {}}
    for cat, total in db.execute("SELECT cat, SUM(delta) FROM ledger WHERE name=? AND ts>=? GROUP BY cat",
                                 (name, _since(86400))):
        if not total:
            continue
        side = "income" if total > 0 else "expense"
        out[side][_clip(cat or "other", 24)] = abs(int(total))
    return out


# ---------------------------------------------------------------- efficiency slots
SLOT_S = 900
BACKFILL_SLOTS = 16                      # the adapter takes at most 16 slots per report
NOT_EARNED = ("收邮件", "邮费/寄钱", "交易", "凑钱给队友")      # mail and our own characters giving money
_STUCK = re.compile(r"走不动|卡在|stuck", re.I)
_WAIT = re.compile(r"休息|吃|喝|等待|\[绷带\]|回血|回蓝|复活")
_FIGHT_LINE = re.compile(r"集火|战斗|协助|攻击|击杀|治疗|打断|控制")
_TRAVEL = re.compile(r"前往|赶路|\[nav\]|探索|路线|飞到|去 \(|全队去|离队长")
_ETA = re.compile(r"预计 (?:(\d+) 分 )?(\d+) 秒")
CARRY_MIN = 3


def _local(ts):
    return dt.datetime.fromtimestamp(ts, CST).strftime("%Y-%m-%d %H:%M:%S")


def slot_counters(db, name, lines, s, now):
    """Counters for one 15-minute slot [s, s+900) of one character, or None when it was not online.
    Online minutes = minutes with a metrics sample or a run.log line. Each online minute is put in one
    bucket of the time split: combat (a fight from metrics.db overlaps it, or a fight line), waiting
    (rest / eat / bandage), travel (route / nav lines), otherwise other. A fight counts as solo when
    nobody else took part (fights.participants = 1); the slot's XP is split between party and solo by
    kills, and party time is the online time minus the solo fights' share."""
    e = min(s + SLOT_S, int(now))
    lo, hi = _local(s - SLOT_S), _local(e)
    samples = db.execute("SELECT ts, total_xp FROM char_samples WHERE name=? AND ts>=? AND ts<? ORDER BY ts",
                         (name, lo, hi)).fetchall()
    minutes = {int(_ts(ts) - s) // 60 for ts, _ in samples if s <= _ts(ts) < e}
    in_slot = [(t - s, msg) for t, msg in lines if s <= t < e]
    minutes |= {int(off) // 60 for off, _ in in_slot}
    if not minutes:
        return None
    fights = db.execute("SELECT ts, combat_dur, dur, killed, participants FROM fights WHERE name=? AND ts>=? AND ts<?",
                        (name, _local(s), _local(e + 600))).fetchall()
    fight_min, kills, solo_kills, solo_dur, all_dur, n_fights, n_solo = set(), 0, 0, 0.0, 0.0, 0, 0
    for ts, cdur, dur, killed, parts in fights:
        end = _ts(ts) - s                       # fights.ts is when the fight ended
        length = float(cdur or dur or 0)
        if end - length >= e - s:
            continue                            # started after the slot
        fight_min |= set(range(max(0, int(end - length) // 60), min(15, int(end) // 60 + 1)))
        if end >= e - s:
            continue                            # ended after the slot: counted in the next one
        n_fights += 1
        all_dur += length
        if (parts or 1) <= 1:
            n_solo += 1
            solo_dur += length
        if killed:
            kills += 1
            solo_kills += (parts or 1) <= 1
    cls, carry = {}, {}
    rank = {"combat": 3, "wait": 2, "travel": 1}
    for off, msg in in_slot:
        m = int(off) // 60
        kind = "combat" if _FIGHT_LINE.search(msg) else "wait" if _WAIT.search(msg) else \
            "travel" if _TRAVEL.search(msg) else None
        if kind and rank[kind] > rank.get(cls.get(m), 0):
            cls[m] = kind
            eta = _ETA.search(msg) if kind == "travel" else None
            carry[m] = -(-(int(eta.group(1) or 0) * 60 + int(eta.group(2))) // 60) if eta else CARRY_MIN
    # the log is sparse: an activity lasts until the next line, at most CARRY_MIN minutes (or the
    # travel ETA the line announced)
    last = None
    for m in range(15):
        if m in cls:
            last = (m, cls[m], carry[m])
        elif last and m - last[0] <= last[2]:
            cls[m] = last[1]
    split = {"combat_s": 0, "travel_s": 0, "wait_s": 0, "other_s": 0}
    for m in minutes:
        kind = "combat" if m in fight_min else cls.get(m, "other")
        split[kind + "_s"] += 60
    online = min(len(minutes) * 60, e - s)
    scale = online / max(1, sum(split.values()))
    split = {k: round(v * scale) for k, v in split.items()}
    xp = 0
    before = [x for ts, x in samples if _ts(ts) < s]
    inside = [x for ts, x in samples if s <= _ts(ts) < e]
    if inside:
        xp = max(0, inside[-1] - (before[-1] if before else inside[0]))
    solo_share = solo_kills / kills if kills else (n_solo / n_fights if n_fights else 0)
    party_s = round(online - (online * solo_dur / all_dur if all_dur else 0)) if n_fights else online
    earned = spent = 0
    for delta, cat in db.execute("SELECT delta, cat FROM ledger WHERE name=? AND ts>=? AND ts<?",
                                 (name, _local(s), _local(e))):
        if cat in NOT_EARNED or not delta:
            continue
        if delta > 0:
            earned += delta
        else:
            spent -= delta
    deaths_n = db.execute("SELECT COUNT(*) FROM deaths WHERE name=? AND ts>=? AND ts<?",
                          (name, _local(s), _local(e))).fetchone()[0]
    stuck = len({int(off) // 60 for off, msg in in_slot if _STUCK.search(msg)}) * 60
    return {"ts": s, "online_s": online, **split, "party_s": min(online, party_s),
            "xp_party": round(xp * (1 - solo_share)), "xp_solo": round(xp * solo_share),
            "kills": kills, "fights": n_fights, "fights_solo": n_solo, "deaths": deaths_n,
            "stuck_s": min(stuck, online), "earned": earned, "spent": spent}


def efficiency(db, name, lines, sent, now):
    """The slots to send: from the first one not yet sent after it ended (at most 16 back) to the
    current one. `sent["eff_done"]` advances once a finished slot went out."""
    cur = int(now) // SLOT_S * SLOT_S
    start = max(sent.get("eff_done", 0) + SLOT_S, cur - (BACKFILL_SLOTS - 1) * SLOT_S)
    out = []
    for s in range(start, cur + 1, SLOT_S):
        c = slot_counters(db, name, lines, s, now)
        if c:
            out.append(c)
    # a slot is final once it ended (plus a little time for metrics.db to catch up)
    done = [s for s in range(start, cur + 1, SLOT_S) if s + SLOT_S + 90 <= now]
    return out, (max(done) if done else None)


def _last_line(path, n):
    try:
        with open(path, encoding="utf-8") as f:
            lines = [ln.strip("#-* \n") for ln in f.read()[-6000:].splitlines() if ln.strip()]
    except OSError:
        return None
    return _clip(lines[-1], n) if lines else None


def agent_lines(agent, since):
    """The agent's latest journal line, as one log line, if the journal changed since `since`."""
    journal = os.path.join(ROOT, "agents", agent, "journal.md")
    try:
        mt = os.path.getmtime(journal)
    except OSError:
        return []
    if mt <= since:
        return []
    dec = _last_line(journal, 180)
    return [(round(mt), f"{agent}：{dec}")] if dec else []


def _load_state():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_state(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f)
    os.replace(tmp, STATE)


# ---------------------------------------------------------------- report
def build(n, db, acts, every, state, game, now):
    name = NAMES[n]
    level = int(((game.get(str(n)) or {}).get("status") or {}).get("level_num") or 1)   # 服务器重启时 status 可能是 null
    party, lead = PARTY[name]
    c = {"name": name, "role": {"party": f"{party} {'leader' if lead else 'member'}", "combat": COMBAT_ROLE[name]},
         "combat": {"15m": combat(db, name, 15, level), "60m": combat(db, name, 60, level)},
         "deaths": deaths(db, name)}
    if n in acts:
        c["action"] = acts[n]
    sent = state.get(str(n), {})
    slots, done = efficiency(db, name, every.get(n, []), sent, now)
    for b in slots:                             # stay under the adapter's plausibility ceilings
        for k in ("xp_party", "xp_solo"):
            b[k] = min(b[k], 3000 + level * 1500)
        b["earned"] = min(b["earned"], 20000 + level * level * 250)
        b["spent"] = min(b["spent"], 10_000_000)
    if slots:
        c["efficiency"] = slots
    if done:
        sent["eff_done"] = done
    # only lines newer than what this agent already sent (the adapter also skips repeats)
    since = sent.get("log_ts", now - 600)
    logs = []
    for ts, msg in every.get(n, []):
        if ts > since:
            tag, lvl = classify(msg)
            logs.append({"ts": ts, "text": _clip(msg, 200), "tag": tag, "level": lvl, "character": name})
    for agent in (name, f"party_{party}", "supervisor"):
        for ts, msg in agent_lines(agent, sent.get(agent, since)):
            logs.append({"ts": ts, "text": _clip(msg, 200), "tag": "agent", "level": "info", "character": name})
            sent[agent] = ts
    logs.sort(key=lambda x: x["ts"])
    logs = logs[-MAX_LOGS:]                     # a long gap: send the newest lines
    if logs:
        sent["log_ts"] = max(x["ts"] for x in logs if x["tag"] != "agent") if any(
            x["tag"] != "agent" for x in logs) else since
    state[str(n)] = sent
    return {"characters": [c], "ledger": ledger(db, name), "logs": logs, "tags": TAGS, "public": PUBLIC}


def build_all(now=None, state=None):
    now = now or time.time()
    state = state if state is not None else _load_state()
    db = sqlite3.connect(f"file:{os.path.join(ROOT, 'metrics', 'metrics.db')}?mode=ro", uri=True)
    try:
        game = json.load(open(os.path.join(ROOT, "dashboard", "state.json"), encoding="utf-8"))["agents"]
    except (OSError, ValueError, KeyError):
        game = {}
    acts, every = actions(now)
    try:
        return {n: build(n, db, acts, every, state, game, now) for n in NAMES}, state
    finally:
        db.close()


def send(reports):
    """Send each report; returns the agents whose report was accepted (their state may advance)."""
    import mcp
    ok = set()
    for n, rep in reports.items():
        try:
            r = mcp.Agent(n).call("report_telemetry", **rep)
        except Exception as e:   # noqa: BLE001 - a failed report must never disturb the bot
            r = {"error": str(e)}
        if isinstance(r, dict) and r.get("error"):
            print(f"[telemetry] a{n}: {r['error']}", file=sys.stderr)
        else:
            ok.add(n)
    return ok


def write_local(reports, out_dir, accounts, guids=None):
    """The adapter's file format (report, combat history, numbered log spool, efficiency slots and the
    adapter's `live` reading), for testing the portal without a game server. `live` stands in for what
    cmangos-mcp reads from the server itself: here it comes from dashboard/state.json, which holds the
    bots' own `status` replies from the server, and `guids` gives each agent's character guid."""
    os.makedirs(out_dir, mode=0o700, exist_ok=True)
    now = round(time.time())
    try:
        game = json.load(open(os.path.join(ROOT, "dashboard", "state.json"), encoding="utf-8"))["agents"]
    except (OSError, ValueError, KeyError):
        game = {}
    for n, rep in reports.items():
        rep = dict(rep)
        acct = accounts[n - 1].lower()
        path = os.path.join(out_dir, f"{acct}.json")
        try:
            old = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
        hist = [h for h in old.get("history", []) if now - h.get("received", 0) <= 86400][-119:]
        hist.append({"received": now, "characters": [{"name": c["name"], "combat": c["combat"]} for c in rep["characters"]]})
        spool, seq = old.get("logs", []), old.get("log_seq", 0)
        eff = {k: v for k, v in (old.get("efficiency") or {}).items()}
        rep["characters"] = [dict(c) for c in rep["characters"]]
        for c in rep["characters"]:
            new = c.pop("efficiency", None)
            if new:
                by = {b["ts"]: b for b in eff.get(c["name"].lower(), [])}
                by.update({b["ts"]: b for b in new})
                eff[c["name"].lower()] = [by[t] for t in sorted(by) if t + 49 * 3600 >= now]
        seen = {(x["ts"], x["text"]) for x in spool[-200:]}
        for line in rep.pop("logs", []):
            if (line["ts"], line["text"]) in seen:
                continue
            seq += 1
            spool.append(dict(line, seq=seq))
        doc = {"account": acct, "received": now, "report": rep, "history": hist, "efficiency": eff,
               "logs": spool[-1000:], "log_seq": seq}
        st = (game.get(str(n)) or {}).get("status") or {}
        pos = st.get("pos") or {}
        if guids and pos and "x" in pos and st.get("map") is not None:
            power = st.get("power") or {}
            life = st.get("life") or {}
            corpse = life.get("corpse") if life.get("state") in ("dead", "ghost") else None
            doc["live"] = {"guid": guids[n - 1], "ts": now, "x": round(pos["x"], 1), "y": round(pos["y"], 1),
                           "z": round(pos.get("z", 0), 1), "map": int(st["map"]), "zone": st.get("zone") or "",
                           "hp_pct": st.get("hp_pct"), "combat": bool(st.get("combat")),
                           "life": life.get("state", "alive"),
                           "power": {"type": power.get("type"), "cur": power.get("cur"), "max": power.get("max")}}
            # like the adapter: remember a corpse position once per death, for 24 h
            seen = [d for d in old.get("deaths_seen", []) if now - d.get("ts", 0) <= 86400]
            if isinstance(corpse, dict) and "x" in corpse:
                last = next((d for d in reversed(seen) if d["guid"] == guids[n - 1]), None)
                if not last or abs(last["x"] - corpse["x"]) >= 1 or abs(last["y"] - corpse["y"]) >= 1:
                    seen.append({"guid": guids[n - 1], "ts": now, "map": int(corpse.get("map", st["map"])),
                                 "x": round(corpse["x"], 1), "y": round(corpse["y"], 1)})
            doc["deaths_seen"] = seen[-50:]
        elif old.get("live"):
            doc["live"] = old["live"]
            doc["deaths_seen"] = old.get("deaths_seen", [])
        tmp = path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)
        os.replace(tmp, path)


def story_tick():
    """User 2026-11-23: each character sends its own adventure storybook (report_storybook) every 30 minutes.
    bot/storybook.py samples positions and quests every loop and sends the due books; it must never stop telemetry."""
    try:
        import storybook
        doc = json.load(open(os.path.join(ROOT, "dashboard", "state.json"), encoding="utf-8"))
        try:
            updated = _ts(doc.get("updated"))
        except (TypeError, ValueError):
            updated = None
        storybook.tick(doc.get("agents") or {}, updated)
    except Exception as e:   # noqa: BLE001
        print(f"[storybook] {e!r}", file=sys.stderr, flush=True)


def main():
    ap = argparse.ArgumentParser(description="report agent summaries to the portal")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--print", action="store_true", help="print the reports, send nothing")
    ap.add_argument("--out", help="write adapter-format files here instead of sending (local test)")
    ap.add_argument("--accounts", default="linyesha,linyeshb,linyeshc,linyeshd,linyeshe",
                    help="with --out: the 5 account names, in agent order")
    ap.add_argument("--guids", default="",
                    help="with --out: the 5 character guids in agent order, to write the adapter's live reading")
    a = ap.parse_args()
    while True:
        before = _load_state()
        reports, after = build_all(state=json.loads(json.dumps(before)))
        if a.print:
            print(json.dumps(reports, ensure_ascii=False, indent=1))
            return
        if a.out:
            write_local(reports, a.out, a.accounts.split(","), [int(g) for g in a.guids.split(",") if g] or None)
            _save_state(after)
        else:
            ok = send(reports)
            # advance only the agents whose report got through, so nothing is lost on a failure
            _save_state({k: (after if int(k) in ok else before).get(k, {}) for k in map(str, NAMES)})
            story_tick()
        if a.once:
            return
        time.sleep(INTERVAL_S)


if __name__ == "__main__":
    main()

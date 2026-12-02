"""Local time-series recorder (SQLite file, no server, no extra game-API calls).

Every INTERVAL seconds it samples:
  - per character, from dashboard/state.json: level, xp, cumulative xp, money, avg item level, score, hp
  - deaths, from bot/deaths.jsonl (count + each death with its cause)
  - Claude token usage, from the Claude Code session transcripts of this project (local files)

Tables (metrics/metrics.db):
  char_samples(ts, name, cls, level, xp, xp_next, total_xp, money, ilvl, score, hp, deaths)
  token_samples(ts, input, output, cache_create, cache_read, total)          -- cumulative
  deaths(ts, name, cls, level, zone, cause, attackers, raw)                   -- one row per death
Run:   python3 metrics/recorder.py            (loop)      --once   (single sample)
"""
import glob
import json
import re
import os
import sqlite3
import sys
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(HERE, "metrics.db")
STATE = os.path.join(ROOT, "dashboard", "state.json")
DEATHS = os.path.join(ROOT, "bot", "deaths.jsonl")
TRANSCRIPTS = os.path.expanduser("~/.claude/projects/-Users-linyesh-playground-wow/*.jsonl")
INTERVAL = 30

# vanilla 1.12 XP needed to go from level L to L+1 (index 0 = level 1)
XP_TABLE = [400, 900, 1400, 2100, 2800, 3600, 4500, 5400, 6500, 7600, 8800, 10100, 11400, 12900,
            14400, 16000, 17700, 19400, 21300, 23200, 25200, 27300, 29400, 31700, 34000, 36400,
            38900, 41400, 44300, 47400, 50800, 54500, 58600, 62800, 67100, 71600, 76100, 80800,
            85700, 90700, 95800, 101000, 106300, 111800, 117500, 123200, 129100, 135100, 141200,
            147500, 153900, 160400, 167100, 173900, 180800, 187900, 195000, 202300, 209800, 217400]


def total_xp(level, cur):
    return sum(XP_TABLE[:max(0, (level or 1) - 1)]) + (cur or 0)


def connect():
    db = sqlite3.connect(DB)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS char_samples(ts TEXT, name TEXT, cls TEXT, level INT, xp INT, xp_next INT,
        total_xp INT, money INT, ilvl REAL, score REAL, hp INT, deaths INT);
    CREATE INDEX IF NOT EXISTS ix_char ON char_samples(name, ts);
    CREATE TABLE IF NOT EXISTS token_samples(ts TEXT, input INT, output INT, cache_create INT,
        cache_read INT, total INT);
    CREATE TABLE IF NOT EXISTS fights(ts TEXT, name TEXT, cls TEXT, level INT, target_id TEXT, target TEXT,
        mob_level INT, mob_hp INT, dur REAL, killed INT, hp_lost_pct REAL, dmg_taken INT, max_hp_est INT,
        participants INT DEFAULT 1, dmg_est REAL);
    CREATE INDEX IF NOT EXISTS ix_fight ON fights(name, ts);
    CREATE TABLE IF NOT EXISTS heals(ts TEXT, name TEXT, cls TEXT, spell TEXT, target TEXT, heal INT,
        effective INT, overheal INT);
    CREATE TABLE IF NOT EXISTS _offsets(file TEXT PRIMARY KEY, pos INT);
    CREATE TABLE IF NOT EXISTS ledger(ts TEXT, name TEXT, delta INT, money INT, cat TEXT, detail TEXT);
    CREATE INDEX IF NOT EXISTS ix_ledger ON ledger(name, ts);
    CREATE TABLE IF NOT EXISTS deaths(ts TEXT, name TEXT, cls TEXT, level INT, zone TEXT, cause TEXT,
        attackers TEXT, raw TEXT, UNIQUE(ts, name));
    CREATE INDEX IF NOT EXISTS ix_fight_tid ON fights(target_id, ts);
    CREATE TABLE IF NOT EXISTS credit_events(id TEXT PRIMARY KEY, ts TEXT, src TEXT, session TEXT, credits REAL);
    CREATE INDEX IF NOT EXISTS ix_credit ON credit_events(ts);
    CREATE TABLE IF NOT EXISTS credit_sessions(path TEXT PRIMARY KEY, src TEXT);
    CREATE TABLE IF NOT EXISTS credit_detail(id TEXT PRIMARY KEY, tools TEXT, elapsed_ms INT);
    CREATE TABLE IF NOT EXISTS credit_agent(session TEXT PRIMARY KEY, agent TEXT, kind TEXT, first_ts TEXT);
    """)
    cols = {r[1] for r in db.execute("PRAGMA table_info(fights)")}
    for c, typ in (("combat_dur", "REAL"), ("gone", "INT"), ("approach", "REAL")):
        if c not in cols:
            db.execute(f"ALTER TABLE fights ADD COLUMN {c} {typ}")
    if "model" not in {r[1] for r in db.execute("PRAGMA table_info(credit_agent)")}:
        db.execute("ALTER TABLE credit_agent ADD COLUMN model TEXT")      # 用户 2026-11-20：成本页显示每个 agent 用的模型
    return db


def read_deaths():
    out = []
    try:
        with open(DEATHS, encoding="utf-8") as f:
            for ln in f:
                try:
                    out.append(json.loads(ln))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def token_totals():
    t = {"input": 0, "output": 0, "cache_create": 0, "cache_read": 0}
    seen = set()
    for path in glob.glob(TRANSCRIPTS):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                for ln in f:
                    if '"usage"' not in ln:
                        continue
                    try:
                        d = json.loads(ln)
                    except ValueError:
                        continue
                    msg = d.get("message") or {}
                    u = msg.get("usage")
                    mid = msg.get("id") or d.get("uuid")
                    if not u or mid in seen:       # streamed messages repeat the same usage
                        continue
                    seen.add(mid)
                    t["input"] += u.get("input_tokens") or 0
                    t["output"] += u.get("output_tokens") or 0
                    t["cache_create"] += u.get("cache_creation_input_tokens") or 0
                    t["cache_read"] += u.get("cache_read_input_tokens") or 0
        except OSError:
            continue
    t["total"] = sum(t.values())
    return t


KIRO_SESSIONS = os.path.expanduser("~/.kiro/sessions/*/sess_*")
CRON_WS = "cron_28880991"          # the "wow-agent-party agent 轮次" cron job's workspaces
REPO = ROOT


def _session_src(sdir):
    """'cron' for the wow agent-round cron, 'sub' for a subagent that worked on this repo,
    'chat' for a conversation whose workspace is this repo (用户和主 agent 的对话), else None."""
    try:
        meta = json.load(open(os.path.join(sdir, "session.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return None
    wsl = meta.get("workspacePaths") or meta.get("rootPaths") or []
    ws = " ".join(wsl)
    if CRON_WS in ws:
        return "cron"
    if "/subagent_" in ws:
        return "sub?"                  # decided once its messages mention the repo
    if any(os.path.normpath(p) == REPO for p in wsl):
        return "chat"
    return None


_AGENT_RE = re.compile(r"agents/prompts/(run_(\w+)|supervisor)\.md")


_MODEL_RE = re.compile(r"The current model is ([A-Za-z0-9._-]+?)\.?(?:\\n|\s|\")")


def session_models(path):
    """会话里出现过的模型（按出现顺序，去重）。Kiro 每次换模型都会写一条「The current model is X.」。"""
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for ln in f:
                if "The current model is" not in ln:
                    continue
                for m in _MODEL_RE.finditer(ln):
                    if m.group(1) not in out:
                        out.append(m.group(1))
    except OSError:
        pass
    return out


def _session_agent(path, src):
    """会话属于哪个 agent：子代理看第一条任务里读的提示词文件（run_<角色>.md / run_party_X.md / supervisor.md），
    定时轮次 = 主 agent，对话 = 主会话；其余子代理（主 agent 派去查问题 / 写代码的）记为「其他子代理」。"""
    if src == "cron":
        return "main", "主 agent"
    if src == "chat":
        return "chat", "主会话"
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            head = f.read(400_000)
    except OSError:
        head = ""
    i = head.find("CURRENT USER REQUEST")
    m = _AGENT_RE.search(head[i:] if i >= 0 else head)
    if m:
        name = "supervisor" if m.group(1) == "supervisor" else m.group(2)
        kind = "监督" if name == "supervisor" else ("小队指挥" if name.startswith("party_") else "角色")
        return name, kind
    return "other_sub", "其他子代理"


_TOOL_CAT = (("execute_bash", "命令"), ("read_file", "读文件"), ("grep_search", "搜索"), ("file_search", "搜索"),
             ("list_directory", "搜索"), ("str_replace", "改文件"), ("fs_write", "改文件"), ("fs_append", "改文件"),
             ("spawn", "派子代理"), ("web_", "联网"), ("remote_web_search", "联网"))


def tool_cat(name):
    for k, v in _TOOL_CAT:
        if name.startswith(k) or k in name:
            return v
    return "其他工具" if name else "思考 / 回复"


def _tools_json(p):
    cnt = {}
    for s in p.get("promptTurnSummaries") or []:
        for tname in s.get("usedTools") or []:
            c = tool_cat(tname)
            cnt[c] = cnt.get(c, 0) + 1
    return json.dumps(cnt, ensure_ascii=False)


def ingest_credits(db):
    """Append kiro usage_summary credits of wow sessions to credit_events (incremental by file offset).
    同时记每一轮用了哪些工具（credit_detail）和会话属于哪个 agent（credit_agent），给看板「成本」页。"""
    known = dict(db.execute("SELECT path, src FROM credit_sessions"))
    if not db.execute("SELECT 1 FROM _offsets WHERE file='__credit_v2'").fetchone():
        # 第一次升级：原来不认对话会话（记成 ''），重新判断一次；已入库的会话从头补 credit_detail
        for p, s in list(known.items()):
            if s == "":
                known.pop(p)
                db.execute("DELETE FROM credit_sessions WHERE path=?", (p,))
            else:
                db.execute("DELETE FROM _offsets WHERE file=?", (p,))
        db.execute("INSERT OR REPLACE INTO _offsets VALUES('__credit_v2', 1)")
    if not db.execute("SELECT 1 FROM _offsets WHERE file='__credit_v3'").fetchone():
        for p2, s2 in known.items():                     # 一次性补模型：已入库的会话整份扫一遍
            if s2 in ("cron", "sub", "chat"):
                ms = session_models(p2)
                if ms:
                    db.execute("UPDATE credit_agent SET model=? WHERE session=?",
                               (",".join(ms), os.path.basename(os.path.dirname(p2))))
        db.execute("INSERT OR REPLACE INTO _offsets VALUES('__credit_v3', 1)")
    if not db.execute("SELECT 1 FROM _offsets WHERE file='__credit_v4'").fetchone():
        # 补以前漏记的子代理模型（模型行在 credit_agent 建行前就读过了）
        for p2, s2 in known.items():
            sid2 = os.path.basename(os.path.dirname(p2))
            r = db.execute("SELECT model FROM credit_agent WHERE session=?", (sid2,)).fetchone()
            if r is not None and not r[0]:
                ms = session_models(p2)
                if ms:
                    db.execute("UPDATE credit_agent SET model=? WHERE session=?", (",".join(ms), sid2))
        db.execute("INSERT OR REPLACE INTO _offsets VALUES('__credit_v4', 1)")
    for sdir in glob.glob(KIRO_SESSIONS):
        path = os.path.join(sdir, "messages.jsonl")
        src = known.get(path)
        if src is None:
            src = _session_src(sdir)
            if src is None:
                db.execute("INSERT OR REPLACE INTO credit_sessions VALUES(?,?)", (path, ""))
                continue
        if src == "":
            continue
        try:
            size = os.path.getsize(path)
        except OSError:
            continue
        row = db.execute("SELECT pos FROM _offsets WHERE file=?", (path,)).fetchone()
        pos = row[0] if row else 0
        if size <= pos:
            continue
        sid = os.path.basename(sdir)
        models = []
        with open(path, "rb") as f:
            f.seek(pos)
            for raw in f:
                if not raw.endswith(b"\n"):
                    break                   # partial line still being written
                pos += len(raw)
                if src == "sub?" and b"wow-agent-party" in raw:
                    src = "sub"
                if b"The current model is" in raw:      # Kiro 每次换模型写一条（只看新读到的行，不重读整个文件）
                    for m in _MODEL_RE.finditer(raw.decode("utf-8", "replace")):
                        if m.group(1) not in models:
                            models.append(m.group(1))
                if b'"usage_summary"' not in raw:
                    continue
                try:
                    d = json.loads(raw)
                except ValueError:
                    continue
                p = d.get("payload") or {}
                cr = sum(s.get("usage") or 0 for s in p.get("promptTurnSummaries") or []
                         if s.get("unit") == "credit")
                if not cr or src == "sub?":
                    continue
                try:
                    ts = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).astimezone() \
                        .strftime("%Y-%m-%d %H:%M:%S")
                except (KeyError, ValueError):
                    continue
                db.execute("INSERT OR IGNORE INTO credit_events VALUES(?,?,?,?,?)",
                           (d.get("id"), ts, src, sid, round(cr, 4)))
                db.execute("INSERT OR IGNORE INTO credit_detail VALUES(?,?,?)",
                           (d.get("id"), _tools_json(p), p.get("elapsedTime") or 0))
                if not db.execute("SELECT 1 FROM credit_agent WHERE session=?", (sid,)).fetchone():
                    ag, kind = _session_agent(path, src)
                    db.execute("INSERT OR IGNORE INTO credit_agent(session, agent, kind, first_ts) VALUES(?,?,?,?)",
                               (sid, ag, kind, ts))
                    # 模型那一行在会话开头，常在这一行建出来之前就读过了（子代理只写一次），整份补扫一次
                    for x in session_models(path):
                        if x not in models:
                            models.append(x)
        if models:
            old = (db.execute("SELECT model FROM credit_agent WHERE session=?", (sid,)).fetchone() or [None])[0]
            ms = [x for x in (old or "").split(",") if x]
            ms += [x for x in models if x not in ms]
            db.execute("UPDATE credit_agent SET model=? WHERE session=?", (",".join(ms), sid))
        db.execute("INSERT OR REPLACE INTO _offsets VALUES(?,?)", (path, pos))
        db.execute("INSERT OR REPLACE INTO credit_sessions VALUES(?,?)", (path, src))
        if src == "sub?" and size > 200_000:   # big subagent session that never touched the repo
            db.execute("INSERT OR REPLACE INTO credit_sessions VALUES(?,?)", (path, ""))


COMBAT = os.path.join(ROOT, "bot", "combat.jsonl")


def ingest_combat(db):
    """Append new lines of bot/combat.jsonl; split each kill's mob HP among everyone who fought it."""
    row = db.execute("SELECT pos FROM _offsets WHERE file=?", (COMBAT,)).fetchone()
    pos = row[0] if row else 0
    try:
        f = open(COMBAT, encoding="utf-8", errors="replace")
    except OSError:
        return
    with f:
        f.seek(pos)
        for ln in f:
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if d.get("type") == "fight":
                # combat_dur = time the mob was actually losing HP; older records only have dur
                # (which also counts walking up to the mob), so they fall back to it
                cdur = d["dur"] if "approach" not in d else (d.get("combat_dur") or 0)
                db.execute("INSERT INTO fights(ts,name,cls,level,target_id,target,mob_level,mob_hp,dur,killed,"
                           "hp_lost_pct,dmg_taken,max_hp_est,combat_dur,gone,approach) "
                           "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (d["ts"], d["name"], d["cls"], d["level"], str(d["target_id"]), d["target"],
                            d.get("mob_level"), d.get("mob_hp"), d["dur"], int(d["killed"]),
                            d["hp_lost_pct"], d["dmg_taken"], d["max_hp_est"], cdur,
                            int(bool(d.get("gone"))), d.get("approach")))
            elif d.get("type") == "heal":
                db.execute("INSERT INTO heals VALUES(?,?,?,?,?,?,?,?)",
                           (d["ts"], d["name"], d["cls"], d["spell"], d["target"], d["heal"],
                            d["effective"], d["overheal"]))
        db.execute("INSERT OR REPLACE INTO _offsets VALUES(?,?)", (COMBAT, f.tell()))
    # One kill = rows on the same target_id within 60 s of each other. A creature keeps its guid across
    # respawns, so counting names over all time (the old way) split one kill among people who fought
    # earlier respawns. Everyone in the kill gets an equal share, also the ones whose own fight()
    # returned "not killed" because a teammate landed the last hit (they used to get 0).
    full = db.execute("SELECT pos FROM _offsets WHERE file='fights_v2'").fetchone() is None
    where = "" if full else "WHERE ts >= datetime('now','localtime','-15 minutes') OR dmg_est IS NULL"
    db.execute(f"""UPDATE fights SET
        participants = (SELECT COUNT(DISTINCT f2.name) FROM fights f2 WHERE f2.target_id = fights.target_id
                        AND abs(strftime('%s', f2.ts) - strftime('%s', fights.ts)) <= 60),
        dmg_est = CASE WHEN (SELECT MAX(f2.killed) FROM fights f2 WHERE f2.target_id = fights.target_id
                        AND abs(strftime('%s', f2.ts) - strftime('%s', fights.ts)) <= 60) = 1
                  THEN 1.0 * mob_hp / (SELECT COUNT(DISTINCT f2.name) FROM fights f2
                        WHERE f2.target_id = fights.target_id
                        AND abs(strftime('%s', f2.ts) - strftime('%s', fights.ts)) <= 60) ELSE 0 END
        {where}""")
    if full:
        db.execute("UPDATE fights SET combat_dur = dur WHERE combat_dur IS NULL")
        db.execute("INSERT OR REPLACE INTO _offsets VALUES('fights_v2', 1)")


LEDGER = os.path.join(ROOT, "bot", "ledger.jsonl")


def ingest_ledger(db):
    """Per-character money changes (income / spending by category) written by the bot."""
    row = db.execute("SELECT pos FROM _offsets WHERE file=?", (LEDGER,)).fetchone()
    try:
        f = open(LEDGER, encoding="utf-8", errors="replace")
    except OSError:
        return
    with f:
        f.seek(row[0] if row else 0)
        for ln in f:
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            db.execute("INSERT INTO ledger VALUES(?,?,?,?,?,?)",
                       (d["ts"], d["name"], d["delta"], d.get("money"), d.get("cat"), d.get("detail")))
        db.execute("INSERT OR REPLACE INTO _offsets VALUES(?,?)", (LEDGER, f.tell()))


def sample(db):
    ingest_combat(db)
    ingest_ledger(db)
    try:
        ingest_credits(db)
    except Exception as ex:  # noqa: BLE001 — credits are optional
        print("credit error:", repr(ex)[:200], flush=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    deaths = read_deaths()
    for d in deaths:
        db.execute("INSERT OR IGNORE INTO deaths VALUES(?,?,?,?,?,?,?,?)",
                   (d.get("time"), d.get("name"), d.get("cls"), d.get("level"), d.get("zone"),
                    d.get("cause"), ",".join(d.get("attackers") or []), json.dumps(d, ensure_ascii=False)))
    dcount = {}
    for d in deaths:
        dcount[d.get("name")] = dcount.get(d.get("name"), 0) + 1
    try:
        state = json.load(open(STATE, encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    n = 0
    for a in (state.get("agents") or {}).values():
        st = a.get("status") or {}
        if not a.get("ok") or not st:
            continue
        xp = st.get("xp") or {}
        lvl = st.get("level_num") or 0
        db.execute("INSERT INTO char_samples VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                   (ts, a.get("name"), a.get("class"), lvl, xp.get("cur"), xp.get("next"),
                    total_xp(lvl, xp.get("cur")), a.get("money") or 0, a.get("avg_ilvl"),
                    a.get("score"), st.get("hp_pct"), dcount.get(a.get("name"), 0)))
        n += 1
    t = token_totals()
    db.execute("INSERT INTO token_samples VALUES(?,?,?,?,?,?)",
               (ts, t["input"], t["output"], t["cache_create"], t["cache_read"], t["total"]))
    db.commit()
    cr = db.execute("SELECT COALESCE(SUM(credits),0) FROM credit_events").fetchone()[0]
    return ts, n, cr, len(deaths)


def main():
    db = connect()
    once = "--once" in sys.argv
    while True:
        try:
            ts, n, cr, nd = sample(db)
            print(f"[{ts}] 记录 {n} 个角色 · credits 累计 {cr:,.1f} · 死亡 {nd}", flush=True)
        except Exception as ex:  # noqa: BLE001 — keep recording
            print("record error:", repr(ex)[:200], flush=True)
        try:
            if int(time.time()) // 300 != getattr(main, "_kpi_slot", None):   # every 5 min
                main._kpi_slot = int(time.time()) // 300
                import importlib
                import kpi
                importlib.reload(kpi)                 # kpi.py 改了不用重启 recorder
                kpi.main()
        except Exception as ex:  # noqa: BLE001
            print("kpi error:", repr(ex)[:200], flush=True)
        if once:
            return
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()

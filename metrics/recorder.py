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
    """)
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
                db.execute("INSERT INTO fights(ts,name,cls,level,target_id,target,mob_level,mob_hp,dur,killed,"
                           "hp_lost_pct,dmg_taken,max_hp_est) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (d["ts"], d["name"], d["cls"], d["level"], str(d["target_id"]), d["target"],
                            d.get("mob_level"), d.get("mob_hp"), d["dur"], int(d["killed"]),
                            d["hp_lost_pct"], d["dmg_taken"], d["max_hp_est"]))
            elif d.get("type") == "heal":
                db.execute("INSERT INTO heals VALUES(?,?,?,?,?,?,?,?)",
                           (d["ts"], d["name"], d["cls"], d["spell"], d["target"], d["heal"],
                            d["effective"], d["overheal"]))
        db.execute("INSERT OR REPLACE INTO _offsets VALUES(?,?)", (COMBAT, f.tell()))
    # participants per mob → estimated damage share
    db.execute("""UPDATE fights SET participants = (SELECT COUNT(DISTINCT f2.name) FROM fights f2
                  WHERE f2.target_id = fights.target_id) WHERE dmg_est IS NULL OR participants IS NULL
                  OR ts >= datetime('now','localtime','-10 minutes')""")
    db.execute("UPDATE fights SET dmg_est = CASE WHEN killed=1 THEN 1.0*mob_hp/participants ELSE 0 END")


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
    return ts, n, t["total"], len(deaths)


def main():
    db = connect()
    once = "--once" in sys.argv
    while True:
        try:
            ts, n, tok, nd = sample(db)
            print(f"[{ts}] 记录 {n} 个角色 · token 累计 {tok:,} · 死亡 {nd}", flush=True)
        except Exception as ex:  # noqa: BLE001 — keep recording
            print("record error:", repr(ex)[:200], flush=True)
        try:
            if int(time.time()) // 300 != getattr(main, "_kpi_slot", None):   # every 5 min
                main._kpi_slot = int(time.time()) // 300
                import kpi
                kpi.main()
        except Exception as ex:  # noqa: BLE001
            print("kpi error:", repr(ex)[:200], flush=True)
        if once:
            return
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()

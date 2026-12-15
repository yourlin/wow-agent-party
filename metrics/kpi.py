"""Per-character / per-party / team KPI summaries for the supervising agents (local files only).

Writes every run (called by recorder.py every 5 min):
  agents/<Name>/kpi.json, agents/party_A/kpi.json, agents/party_B/kpi.json, agents/supervisor/kpi.json
Windows: last 15 min and last 60 min. Combat numbers (damage/DPS/healing) are ESTIMATES.
"""
import json
import math
import os
import re
import sqlite3
import time
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "metrics", "metrics.db")
LOG = os.path.join(ROOT, "bot", "run.log")
RATES = os.path.join(ROOT, "bot", "rates.json")
STATE = os.path.join(ROOT, "dashboard", "state.json")
AG = os.path.join(ROOT, "agents")
import sys  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "bot"))
import roster as _roster  # noqa: E402


def _parties():
    """P107：编成按 bot/roster.json（合队 / 单刷后跟着变）。"""
    return {k: [_roster.name(n) for n in v] for k, v in _roster.parties().items()}


PARTIES = _parties()
N = {"Linyeshone": 1, "Linyeshtwo": 2, "Linyeshthree": 3, "Linyeshfour": 4, "Linyeshfive": 5}


NET_ERR = ("SSL", "URLError", "timed out", "timeout", "nodename", "Connection", "RemoteDisconnected",
           "handshake", "Temporary failure", "Name or service")


def _ts(minutes):
    return (datetime.now() - timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")


def _log_lines(minutes):
    """(hh:mm:ss, agent n, text) for the last `minutes` minutes of run.log.
    P47：run.log 只有「时:分:秒」没有日期。从文件末尾往前读，时间比后一行大 1 小时以上就认为跨到了前一天，
    给每行补上完整日期再和 now - minutes 比较，早于截止时间就停（不再把前一天同一时段的行算进来）。"""
    now = datetime.now()
    cut = now - timedelta(minutes=minutes)
    try:
        with open(LOG, encoding="utf-8", errors="replace") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 3_000_000))
            raw = f.readlines()
    except OSError:
        return []
    out, day, later = [], now.date(), None
    for ln in reversed(raw):
        m = re.match(r"\[(\d\d):(\d\d):(\d\d)\]\[a(\d)\] (.*)", ln)
        if not m:
            continue
        hh, mm, ss = int(m.group(1)), int(m.group(2)), int(m.group(3))
        full = datetime.combine(day, datetime.min.time()).replace(hour=hh, minute=mm, second=ss)
        if later is None:
            if full > now + timedelta(minutes=5):      # 最后一行就是前一天的
                day -= timedelta(days=1)
                full -= timedelta(days=1)
        elif full > later + timedelta(hours=1):        # 往前读时间反而变大很多：跨天
            day -= timedelta(days=1)
            full -= timedelta(days=1)
        later = full
        if full < cut:
            break
        out.append((m.group(1) + ":" + m.group(2) + ":" + m.group(3), int(m.group(4)), m.group(5)))
    out.reverse()
    return out


_TRADE_WORDS = ("Meat", "Smallfish", "Egg", "Ribs", "Bandage", "Bolt of", "Roasted", "Charred", "Spiced",
                "Herb Baked", "Boiled", "Smoked", "Crab Cake", "Fillet", "Cooked", "Campfire", "Bag")


def _cast_fails(lines, n):
    """施法失败：按 技能 + 原因 计数。同一秒里重复出现的同一条只算一次（服务器事件会重复上报）。
    原因用 bot/spell_fail_codes.json 翻译（code 26 → EQUIPPED_ITEM_CLASS_MAINHAND），非数字原因如 interrupted 原样保留。"""
    seen, out = set(), {}
    # P785：原来同一秒 ≥3 条施法失败整秒丢弃（当作服务器补发的旧事件），60 分钟 evt 179 条只记到 3 条
    # （09:19:28 一秒 19 条 Lesser Heal，丢光）。这些是真实上报，只是一批一起到；同一秒同一条已由下面的
    # (ts, 文本) 去重只算一次，补发旧事件也最多记「技能|原因」各一条，不再整秒丢弃。
    for ts, who, t in lines:
        if who != n or "cast failed: " not in t:
            continue
        m = re.search(r"cast failed: (.+?) \((?:code )?([^)]+)\)", t)
        if not m or (ts, m.group(0)) in seen:
            continue
        seen.add((ts, m.group(0)))
        skill, why = m.group(1), m.group(2)
        if any(w in skill for w in _TRADE_WORDS):
            continue                                  # P32：烹饪/急救等专业制作不算施法失败
        if why.isdigit():
            why = f"{why} {(_FAIL_CODES.get(why) or {}).get('name', '?')}"
        k = f"{skill} | {why}"
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


try:
    _FAIL_CODES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot",
                                              "spell_fail_codes.json"), encoding="utf-8"))
except (OSError, ValueError):
    _FAIL_CODES = {}


def char_kpi(db, name, minutes, lines, state):
    # P117：服务器故障时 recorder 写进 level=0 / total_xp=0 的样本（15:33 / 15:35），MIN(total_xp) 变成 0，
    # 一小时经验算成累计值 71149。只用 level、total_xp 都有效的样本
    q = db.execute("SELECT MIN(total_xp), MAX(total_xp), MIN(money), MAX(money), MAX(level), MAX(ilvl) "
                   "FROM char_samples WHERE name=? AND ts>=? AND level > 0 AND total_xp > 0",
                   (name, _ts(minutes))).fetchone()
    xp = (q[1] or 0) - (q[0] or 0)
    # P15: money is not monotonic (spending) — use last sample minus first, not max-min
    mny = db.execute("SELECT money FROM char_samples WHERE name=? AND ts>=? AND money IS NOT NULL AND level > 0 "
                     "ORDER BY ts", (name, _ts(minutes))).fetchall()
    gold = (mny[-1][0] - mny[0][0]) if mny else 0
    # P23：fights 只算真正交上手的（打死了或自己掉了血）；fights_all 是全部记录，含够不到的空战斗
    f = db.execute("SELECT SUM(CASE WHEN killed=1 OR hp_lost_pct>0 THEN 1 ELSE 0 END), SUM(killed), "
                   "SUM(dmg_est), SUM(dur), SUM(dmg_taken), COUNT(*) FROM fights "
                   "WHERE name=? AND ts>=?", (name, _ts(minutes))).fetchone()
    h = db.execute("SELECT SUM(heal), SUM(effective), SUM(overheal) FROM heals WHERE name=? AND ts>=?",
                   (name, _ts(minutes))).fetchone()
    d = db.execute("SELECT ts, cause FROM deaths WHERE name=? AND ts>=? ORDER BY ts", (name, _ts(minutes))).fetchall()
    mine = [t for _, n, t in lines if n == N[name]]
    try:
        led = db.execute("SELECT cat, SUM(CASE WHEN delta>0 THEN delta ELSE 0 END), "
                         "SUM(CASE WHEN delta<0 THEN -delta ELSE 0 END), COUNT(*) FROM ledger "
                         "WHERE name=? AND ts>=? GROUP BY cat", (name, _ts(minutes))).fetchall()
    except sqlite3.Error:
        led = []
    ledger = {"income_copper": sum(r[1] or 0 for r in led), "spend_copper": sum(r[2] or 0 for r in led),
              "by_category": {r[0]: {"in": r[1] or 0, "out": r[2] or 0, "n": r[3]} for r in led}}
    a = (state.get("agents") or {}).get(str(N[name])) or {}
    st = a.get("status") or {}
    cf = _cast_fails(lines, N[name])
    n_cf = sum(cf.values())
    return {
        "window_min": minutes, "level": q[4], "xp_gained": xp, "xp_per_hour": round(xp * 60 / minutes),
        "gold_copper_gained": gold, "gold_per_hour_copper": round(gold * 60 / minutes),
        "ledger": ledger,
        "deaths": len(d), "death_causes": [c for _, c in d][-5:],
        "fights": f[0] or 0, "fights_all": f[5] or 0, "kills": f[1] or 0, "dmg_est": round(f[2] or 0), "fight_time_s": round(f[3] or 0),
        "dps_est": round((f[2] or 0) / (f[3] or 1), 1), "dmg_taken_est": f[4] or 0,
        "heal_est": h[0] or 0, "heal_effective_est": h[1] or 0, "overheal_est": h[2] or 0,
        "errors": sum(1 for t in mine if "error:" in t and not any(w in t for w in NET_ERR)),
        "net_errors": sum(1 for t in mine if "error:" in t and any(w in t for w in NET_ERR)),
        "lag_events": sum(1 for t in mine if "离队长" in t),
        "walk_interrupted": sum(1 for t in mine if "赶路时被攻击" in t),
        "unreachable": sum(1 for t in mine if "unreachable" in t or "走不到" in t),
        # 施法失败：总数、每场战斗平均几次、按「技能 | 原因」分类（原因已翻译成服务器错误名）
        "cast_fails": n_cf, "cast_fails_per_fight": round(n_cf / max(1, f[5] or 0), 2),
        "cast_fails_by_reason": dict(list(cf.items())[:8]),
        "last_action": next((t for t in reversed(mine) if not t.startswith(("loot:", "evt:", "buff"))), ""),
        "now": {"hp_pct": st.get("hp_pct"), "life": (st.get("life") or {}).get("state"), "zone": st.get("zone"),
                "money": a.get("money"), "bag_used": (a.get("inventory") or {}).get("slots_used"),
                "bag_total": (a.get("inventory") or {}).get("slots_total")},
    }


LB_SNAP = os.path.join(ROOT, "metrics", "lb_snap.jsonl")


def _score_at(db, names, ts):
    """names 在 ts 之后第一次采样时的总分（char_samples.score 就是门户算法的每角色分）。"""
    r = db.execute("SELECT ts FROM char_samples WHERE ts>=? ORDER BY ts LIMIT 1", (ts,)).fetchone()
    if not r:
        return None, None
    s = db.execute("SELECT SUM(score) FROM char_samples WHERE ts=? AND name IN (%s)" % ",".join("?" * len(names)),
                   (r[0], *names)).fetchone()[0]
    return r[0], s


def chase_kpi(db, names):
    """用户 2026-12-15「换一些方向的指标作为监控，目标是追上艾泽拉斯观察室的榜一大哥的积分」：
    我方积分速度（char_samples，门户算法）、榜一积分速度（metrics/lb_snap.jsonl，看板每 5 分钟记一次）、差距和分项差距、
    按当前速度追上要多久；再加 60 分钟内的积分来源（任务 / 副本 / 等级 / 成就）。"""
    out = {}
    now_ts, now_s = db.execute("SELECT ts, SUM(score) FROM char_samples WHERE ts=(SELECT MAX(ts) FROM char_samples) "
                               "AND name IN (%s)" % ",".join("?" * len(names)), names).fetchone()
    out["score"] = round(now_s or 0)
    for h in (1, 6, 24):
        t0, s0 = _score_at(db, names, _ts(60 * h))
        if s0 is not None and now_s is not None and t0 and t0 < now_ts:
            dt = (datetime.strptime(now_ts, "%Y-%m-%d %H:%M:%S") - datetime.strptime(t0, "%Y-%m-%d %H:%M:%S")).total_seconds() / 3600
            out[f"per_h_{h}h"] = round((now_s - s0) / max(dt, 0.1))
    snaps = []
    try:
        with open(LB_SNAP, encoding="utf-8") as f:
            for ln in f.readlines()[-2000:]:
                try:
                    snaps.append(json.loads(ln))
                except ValueError:
                    pass
    except OSError:
        pass
    if snaps:
        last = snaps[-1]
        me, top = last.get("me") or {}, last.get("top") or {}
        out.update({"rank": me.get("rank"), "n": last.get("n"), "top_who": top.get("who"), "top_score": top.get("score"),
                    "gap": (top.get("score") or 0) - (me.get("score") or 0), "lb_t": last.get("t")})
        bd_me, bd_top = me.get("bd") or {}, top.get("bd") or {}
        out["gap_by_part"] = {k: (bd_top.get(k) or 0) - (bd_me.get(k) or 0) for k in ("dungeon", "quest", "level", "ach", "ilvl", "gold")}
        # 榜一的速度：同一个 who 的快照，取 6 小时窗（不够 6 小时就用已有的最长跨度，至少 30 分钟）
        same = [s for s in snaps if (s.get("top") or {}).get("who") == top.get("who")]
        old = next((s for s in same if last["t"] - s["t"] <= 6 * 3600), None)
        if old and last["t"] - old["t"] >= 1800:
            hrs = (last["t"] - old["t"]) / 3600
            out["top_per_h"] = round(((top.get("score") or 0) - ((old.get("top") or {}).get("score") or 0)) / hrs)
            out["top_window_h"] = round(hrs, 1)
            # 榜一各分项的速度：知道他靠什么涨分
            ob = (old.get("top") or {}).get("bd") or {}
            out["top_per_h_by_part"] = {k: round(((bd_top.get(k) or 0) - (ob.get(k) or 0)) / hrs) for k in bd_top}
            ombd = (old.get("me") or {}).get("bd") or {}
            out["me_per_h_by_part"] = {k: round(((bd_me.get(k) or 0) - (ombd.get(k) or 0)) / hrs) for k in bd_me}
        mine_h = out.get("per_h_6h")
        if mine_h is not None and out.get("top_per_h") is not None:
            diff = mine_h - out["top_per_h"]
            out["closing_per_h"] = diff
            out["eta_h"] = round(out["gap"] / diff, 1) if diff > 0 else None     # None：按现在的速度追不上
    return out


def main():
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        state = json.load(open(STATE))
    except (OSError, ValueError):
        state = {}
    try:
        rates = json.load(open(RATES)).get("agents", {})
    except (OSError, ValueError):
        rates = {}
    lines60 = _log_lines(60)
    lines15 = _log_lines(15)                          # P47：同样按完整时间截取，不按「时:分:秒」字符串比较
    team = {"generated": time.strftime("%Y-%m-%d %H:%M:%S"), "parties": {}}
    for pk, names in _parties().items():
        pdata = {"members": {}}
        for nm in names:
            k = {"last_15m": char_kpi(db, nm, 15, lines15, state), "last_60m": char_kpi(db, nm, 60, lines60, state),
                 "api_rate_last_min": rates.get(str(N[nm]))}
            k["generated"] = team["generated"]
            os.makedirs(os.path.join(AG, nm), exist_ok=True)
            json.dump(k, open(os.path.join(AG, nm, "kpi.json"), "w"), ensure_ascii=False, indent=1)
            pdata["members"][nm] = k["last_60m"]
        # party-level signals
        txt = [t for _, n, t in lines60 if n in [N[x] for x in names]]
        deaths = db.execute("SELECT ts, name FROM deaths WHERE ts>=? AND name IN (%s) ORDER BY ts"
                            % ",".join("?" * len(names)), (_ts(60), *names)).fetchall()
        wipes = 0
        for i in range(len(deaths)):
            t0 = datetime.strptime(deaths[i][0], "%Y-%m-%d %H:%M:%S")
            group = {n for t, n in deaths if 0 <= (datetime.strptime(t, "%Y-%m-%d %H:%M:%S") - t0).total_seconds() <= 120}
            if len(group) >= len(names) - (0 if len(names) <= 2 else 1):
                wipes += 1
        pos = []
        for nm in names:
            st = ((state.get("agents") or {}).get(str(N[nm])) or {}).get("status") or {}
            if st.get("pos"):
                pos.append((st["pos"]["x"], st["pos"]["y"]))
        spread = max((math.dist(a, b) for a in pos for b in pos), default=0)
        pdata.update({
            "generated": team["generated"],
            "deaths_60m": len(deaths), "wipes_60m": wipes, "spread_now_yd": round(spread),
            "cc_casts_60m": sum(1 for t in txt if "按分工控制" in t or "控制 " in t),
            "interrupts_60m": sum(1 for t in txt if t.startswith("打断")),
            "role_changes_60m": sum(1 for t in txt if "定位分配" in t),
            "regroups_60m": sum(1 for t in txt if "重新组队完成" in t),
            "quests_turned_in_60m": sum(1 for t in txt if t.startswith("交任务")),
            "focus_now": next((t for t in reversed(txt) if "当前目标任务" in t or "先帮队友" in t or "先做低等级" in t), ""),
        })
        try:
            pdata["chase"] = chase_kpi(db, names)
        except Exception as ex:   # noqa: BLE001
            pdata["chase"] = {"error": repr(ex)[:160]}
        os.makedirs(os.path.join(AG, f"party_{pk}"), exist_ok=True)
        json.dump(pdata, open(os.path.join(AG, f"party_{pk}", "kpi.json"), "w"), ensure_ascii=False, indent=1)
        team["parties"][pk] = pdata
    # 成本：agent 改跑在 Kiro Crew 上以后只有 credits（credit_events：定时轮次 cron + 子代理 sub），
    # 原来的 Claude token（token_samples）已经没有数据源，不再统计（P15 关闭）
    cr = db.execute("SELECT COALESCE(SUM(credits),0), COUNT(DISTINCT session) FROM credit_events WHERE ts>=? AND src IN ('cron','sub')",
                    (_ts(60),)).fetchone()
    day = db.execute("SELECT COALESCE(SUM(credits),0) FROM credit_events WHERE ts>=? AND src IN ('cron','sub')",
                     (time.strftime("%Y-%m-%d 00:00:00"),)).fetchone()
    team["kiro_credits_last_60m"] = round(cr[0], 1)
    team["kiro_sessions_last_60m"] = cr[1]
    team["kiro_credits_today"] = round(day[0], 1)
    # 经验 OKR（用户 2026-11-24「团队经验获取效率优先」）：bot/xpokr.py 算 KR、按实测效率选打法，写 bot/okr.json；
    # 摘要放进 supervisor/kpi.json，监督 agent 一起看
    try:
        import importlib
        import xpokr
        importlib.reload(xpokr)
        okr = xpokr.evaluate()
        team["xp_okr"] = {k: okr.get(k) for k in ("label", "why", "action", "krs", "segment")}
    except Exception as ex:   # noqa: BLE001
        team["xp_okr"] = {"error": repr(ex)[:200]}
    os.makedirs(os.path.join(AG, "supervisor"), exist_ok=True)
    json.dump(team, open(os.path.join(AG, "supervisor", "kpi.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
    print("kpi written")

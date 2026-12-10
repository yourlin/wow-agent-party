"""看板评分和门户排行榜用同一套算法（用户 2026-11-21「积分规则和参与端排行的算法同步」）。

直接加载门户仓库的 core/scoring.py（/home/ec2-user/wowwebapps，参与端和管理端都用它），文件一改下次调用就重新加载，
常数不在这里抄一份。门户：每个角色 = 等级 × W_LEVEL + 平均装等 × W_ILVL + 金币 × W_GOLD
+ Σ(已完成任务的经验 / 任务等级升级所需经验) × W_QUEST + 击杀过的副本首领数 × W_BOSS + 通关的副本数 × W_CLEAR
+ 成就点 × W_ACH（首领和通关都只计第一次）；每个账号取最高分的角色，各账号相加（排行榜分数本身由门户算，看板直接显示）。
平均装等按门户的算法：身上 19 个装备栏（含衬衣、战袍）里所有装备的物品等级平均（poll.py 的 score_ilvl）。

副本分和成就分：看板没有服务器的击杀记录和成就表，用门户排行榜上次给的首领数 / 通关数 / 成就点（note_portal），
两者都只增不减，所以门户暂时取不到时沿用上次的值。

已完成任务：门户读服务器的 character_queststatus（rewarded=1）。看板没有那张表，用 bot 自己记的
bot/quests_done.json（交任务成功时写），任务等级和 RewMoneyMaxLevel 从 data/classic.db 的 quest_template 取。
bot 开始记录之前交的任务不在里面，所以任务分可能比门户略低。
"""
import importlib.util
import json
import os
import sqlite3
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORTAL_SCORING = os.environ.get("PORTAL_SCORING", "/home/ec2-user/wowwebapps/core/scoring.py")
DONE = os.path.join(ROOT, "bot", "quests_done.json")
DB = os.path.join(ROOT, "data", "classic.db")

_S = {"mod": None, "mt": None, "qinfo": {}, "done": None, "done_mt": None}


def _fallback():
    """门户仓库不在时用的同一套公式（2026-12-10 门户 main 197dda5 core/scoring.py 的常数）。"""
    import types
    m = types.SimpleNamespace(W_LEVEL=1000, W_ILVL=50, W_GOLD=1, W_QUEST=5000, W_BOSS=1000, W_CLEAR=5000, W_ACH=100)
    xp = [0, 400, 900, 1400, 2100, 2800, 3600, 4500, 5400, 6500, 7600, 8800, 10100, 11400, 12900, 14400, 16000,
          17700, 19400, 21300, 23200, 25200, 27300, 29400, 31700, 34000, 36400, 38900, 41400, 44300, 47400, 50800,
          54500, 58600, 62800, 67100, 71600, 76100, 80800, 85700, 90700, 95800, 101000, 106300, 111800, 117500,
          123200, 129100, 135100, 141200, 147500, 153900, 160400, 167100, 173900, 180800, 187900, 195000, 202300,
          209800, 217400]

    def quest_full_xp(q, rm):
        q, rm = int(q or 0), float(rm or 0)
        if rm <= 0 or q <= 0:
            return 0.0
        return rm / 6.0 if q >= 65 else rm / {64: 4.8, 63: 3.6, 62: 2.4, 61: 1.2}.get(q, 0.6)

    def quest_ratio(q, x):
        q = min(int(q or 0), len(xp) - 1)
        return float(x) / xp[q] if q > 0 and x else 0.0

    def char_breakdown(level, avg_ilvl, gold, qr=0.0, bosses=0, clears=0, ach_points=0):
        p = {"level": int(round(int(level or 0) * 1000)), "ilvl": int(round(float(avg_ilvl or 0) * 50)),
             "gold": int(round(float(gold or 0))), "quest": int(round(float(qr or 0) * 5000)),
             "dungeon": int(bosses or 0) * 1000 + int(clears or 0) * 5000, "ach": int(ach_points or 0) * 100}
        p["total"] = sum(p.values())
        return p
    m.quest_full_xp, m.quest_ratio, m.char_breakdown = quest_full_xp, quest_ratio, char_breakdown
    m.weights = lambda: {"level": m.W_LEVEL, "ilvl": m.W_ILVL, "gold": m.W_GOLD, "quest": m.W_QUEST,
                         "boss": m.W_BOSS, "clear": m.W_CLEAR, "ach": m.W_ACH}
    m.SOURCE = "fallback"
    return m


def scoring():
    try:
        mt = os.path.getmtime(PORTAL_SCORING)
    except OSError:
        mt = None
    if _S["mod"] is None or mt != _S["mt"]:
        mod = None
        if mt is not None:
            try:
                spec = importlib.util.spec_from_file_location("portal_scoring", PORTAL_SCORING)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                mod.SOURCE = PORTAL_SCORING
            except Exception:   # noqa: BLE001
                mod = None
        _S["mod"], _S["mt"] = mod or _fallback(), mt
    return _S["mod"]


def _done():
    try:
        mt = os.path.getmtime(DONE)
    except OSError:
        return {}
    if _S["done"] is None or mt != _S["done_mt"]:
        try:
            _S["done"] = json.load(open(DONE, encoding="utf-8"))
        except (OSError, ValueError):
            _S["done"] = {}
        _S["done_mt"] = mt
    return _S["done"] or {}


def _qinfo(ids):
    miss = [int(q) for q in ids if int(q) not in _S["qinfo"]]
    if miss:
        try:
            c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            for i in range(0, len(miss), 500):
                part = miss[i:i + 500]
                for e, lv, rm in c.execute(f"SELECT entry, QuestLevel, RewMoneyMaxLevel FROM quest_template "
                                           f"WHERE entry IN ({','.join('?' * len(part))})", part):
                    _S["qinfo"][int(e)] = (lv, rm)
        except Exception:   # noqa: BLE001
            pass
        for q in miss:
            _S["qinfo"].setdefault(q, (0, 0))
    return {int(q): _S["qinfo"][int(q)] for q in ids}


def quests_done(name):
    return [int(q) for q in (_done().get(name) or [])]


# 门户排行榜给的每个角色的任务分（view.py 读到排行榜时写进来）。门户按服务器 character_queststatus 算，
# 比 quests_done.json 全（bot 开始记录前交的任务也在），所以有就用门户的任务分，只补上之后本地新交的任务
_PORTAL = globals().get("_PORTAL") or {}
_CREDIT = globals().get("_CREDIT") or {}      # 名字 → (首领数, 通关数, 成就点)：门户排行榜上次给的


def note_portal(name, quest_pts, bosses=None, clears=None, ach_points=None):
    if name and quest_pts is not None:
        _PORTAL[name] = (time.time(), int(quest_pts), len(quests_done(name)), quest_ratio_sum(name))
    if name and bosses is not None:
        _CREDIT[name] = (int(bosses or 0), int(clears or 0), int(ach_points or 0))


def quest_points(name):
    """(任务分, 来源)。门户 2 小时内给过就以门户为准，加上之后本地新记的任务；否则按本地记录算。"""
    s = scoring()
    local = quest_ratio_sum(name) * s.W_QUEST
    p = _PORTAL.get(name)
    if p and time.time() - p[0] < 7200:
        return int(round(p[1] + max(0.0, local - p[3] * s.W_QUEST))), "portal"
    return int(round(local)), "local"


def quest_ratio_sum(name):
    s = scoring()
    qi = _qinfo(quests_done(name))
    return sum(s.quest_ratio(lv, s.quest_full_xp(lv, rm)) for lv, rm in qi.values())


PARTS = ("level", "ilvl", "gold", "quest", "dungeon", "ach")


def breakdown(name, level, avg_ilvl, money_copper):
    """和门户 char_breakdown 一样的分项：{level, ilvl, gold, quest, dungeon, ach, total, quests_done, quest_share,
    dungeon_bosses, dungeon_clears, ach_points}。avg_ilvl 要按门户的算法（19 个装备栏全算）。"""
    s = scoring()
    qr = quest_ratio_sum(name)
    b, c, a = _CREDIT.get(name, (0, 0, 0))
    p = dict(s.char_breakdown(level, avg_ilvl, (money_copper or 0) / 10000, 0, b, c, a))
    p["quest"], p["quest_src"] = quest_points(name)
    p["total"] = sum(p.get(k, 0) for k in PARTS)
    p["quests_done"] = len(quests_done(name))
    p["quest_share"] = round(qr, 3)
    p["dungeon_bosses"], p["dungeon_clears"], p["ach_points"] = b, c, a
    return p


def rule_text(zh=True):
    """门户参与端 i18n 的 score.how 同一句话（attendee_app/frontend/i18n.js），权重取门户 core/scoring.py 的常数。"""
    w = scoring().weights()
    f = {k: f"{v:,}" for k, v in w.items()}
    if zh:
        return (f"评分 = 等级 × {f['level']} + 平均装等 × {f['ilvl']} + 金币 × {f['gold']} "
                f"+ 每个完成的任务 × {f['quest']} × （任务经验 / 任务等级升级所需经验） + 每击败一个副本首领 × {f['boss']}（只计首次） "
                f"+ 每通关一个副本 × {f['clear']}（击败全部首领，包括可选首领；只计首次） + 每个成就点 × {f['ach']}"
                f"（每个账号取最高分的角色，各账号相加；与门户排行榜同一算法）")
    return (f"Score = level × {f['level']} + avg item level × {f['ilvl']} + gold × {f['gold']} "
            f"+ each completed quest × {f['quest']} × (quest XP / XP to level up at the quest's level) "
            f"+ each dungeon boss killed × {f['boss']} (first kill only) + each dungeon cleared × {f['clear']} "
            f"(every boss, optional ones too; first clear only) + each achievement point × {f['ach']} "
            f"(best character per account, accounts added up; same as the portal leaderboard)")

"""D1 / D2 decision trees (docs/decider-plan.md): features from the raw fight snapshot, pure-Python inference.

Trained with scripts/train_dtree.py (scikit-learn HistGradientBoostingClassifier), exported to
bot/models/dtree_<task>.json and evaluated here without numpy / sklearn, so the bot's interpreter needs nothing new.
Shadow mode only: decisions.py logs the predictions next to the outcome; nothing here changes what the bot does.
"""
import json
import math
import os

CLS = ["warrior", "paladin", "rogue", "priest", "mage", "hunter", "warlock", "druid", "shaman"]
MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
NAN = float("nan")


def _f(v, d=NAN):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else d


def fight_features(snap):
    """D1: the state before the first swing (decisions.fight_start snapshot)."""
    me, tg = snap.get("me") or {}, snap.get("target") or {}
    lv = _f(me.get("level"))
    adds = snap.get("adds") or []
    mates = snap.get("mates") or []
    alive = [x for x in mates if x.get("alive", True)]
    near = [x for x in alive if _f(x.get("dist"), 999) <= 40]
    pf = snap.get("prev_fight") or {}
    add_diff = [_f(a.get("level")) - lv for a in adds if isinstance(a.get("level"), int)]
    return [
        float(CLS.index(me["cls"])) if me.get("cls") in CLS else -1.0,
        lv, _f(me.get("hp")), _f(me.get("power")), 1.0 if me.get("combat") else 0.0,
        _f(tg.get("level")) - lv, 1.0 if tg.get("elite") else 0.0, _f(tg.get("hp")), _f(tg.get("dist")),
        float(len(adds)), max(add_diff) if add_diff else NAN,
        float(sum(1 for a in adds if _f(a.get("to_target"), 99) <= 10)),
        float(len(snap.get("attackers") or [])),
        float(len(mates)), float(len(near)),
        1.0 if any(x.get("role") == "healer" for x in near) else 0.0,
        min([_f(x.get("hp"), 100) for x in alive] or [NAN]),
        _f(pf.get("hp_lost")), (1.0 if pf.get("killed") else 0.0) if pf else NAN,
    ]


FIGHT_NAMES = ["cls", "level", "hp", "power", "in_combat", "tgt_lvl_diff", "tgt_elite", "tgt_hp", "tgt_dist",
               "adds", "adds_max_lvl_diff", "adds_within_10", "attackers", "mates", "mates_within_40",
               "healer_within_40", "mate_min_hp", "prev_hp_lost", "prev_killed"]


def retreat_features(snap, trace):
    """D2: D1's features plus the fight so far (trace samples [t, hp, power, target hp, mobs on me, dist])."""
    tr = [s for s in trace if s[1] is not None]
    last = tr[-1] if tr else [NAN] * 6
    first = tr[0] if tr else last
    prev = tr[-3] if len(tr) >= 3 else first
    dt = max(1.0, _f(last[0], 0) - _f(prev[0], 0))
    return fight_features(snap) + [
        _f(last[0]), _f(last[1]), _f(last[2]), _f(last[3]), _f(last[4]), _f(last[5]),
        _f(first[1]) - _f(last[1]),                       # my HP lost so far
        (_f(prev[1]) - _f(last[1])) / dt,                 # my HP lost per second, last few samples
        (_f(prev[3]) - _f(last[3])) / dt,                 # target HP lost per second
        max([_f(s[4], 0) for s in tr] or [0.0]),
    ]


RETREAT_NAMES = FIGHT_NAMES + ["t", "now_hp", "now_power", "now_tgt_hp", "now_on_me", "now_dist",
                               "hp_lost_so_far", "my_hp_drop_s", "tgt_hp_drop_s", "max_on_me"]


# ---- inference over the exported trees ----
_MODELS = {}


def _load(task):
    p = os.path.join(MODEL_DIR, f"dtree_{task}.json")
    try:
        mt = os.path.getmtime(p)
    except OSError:
        return None
    m = _MODELS.get(task)
    if m is None or m["_mt"] != mt:
        m = json.load(open(p, encoding="utf-8"))
        m["_mt"] = mt
        _MODELS[task] = m
    return m


def _tree(nodes, x):
    i = 0
    while True:
        n = nodes[i]
        if n[0]:                                   # leaf: [1, value]
            return n[1]
        _, feat, thr, miss_left, left, right = n
        v = x[feat]
        go_left = miss_left if v != v else v <= thr   # NaN check
        i = left if go_left else right


def predict(task, x):
    """Class probabilities (list, in the model's class order) or None when the model is missing."""
    m = _load(task)
    if m is None:
        return None
    raw = [float(b) for b in m["baseline"]]
    for it in m["trees"]:                           # one list of trees per iteration (one tree per class score)
        for k, nodes in enumerate(it):
            raw[k] += _tree(nodes, x)
    if len(raw) == 1:                               # binary: one score
        p = 1 / (1 + math.exp(-raw[0]))
        return [1 - p, p]
    mx = max(raw)
    e = [math.exp(r - mx) for r in raw]
    s = sum(e)
    return [v / s for v in e]


def meta(task):
    m = _load(task)
    return {k: m[k] for k in ("classes", "threshold", "trained", "rows", "test") if k in m} if m else None

"""Decision snapshots for training a Strands Decider (docs/decider-plan.md).

D1  before a fight: how dangerous is attacking this target now      -> kind "fight" (snap + outcome)
D2  during a fight: should this character retreat now                -> kind "fight" (trace + outcome)
D3  quest focus: which quest the party should work on                -> kind "focus" + kind "quest"

Everything here only writes bot/decisions.jsonl; a failure must never break combat or the
leader loop, so every public function swallows its own errors.
"""
import json
import os
import threading
import time
import uuid

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decisions.jsonl")
ADD_R = 20            # hostiles this close to the target are recorded as possible adds
TRACE_EVERY = 2.0     # seconds between D2 trace samples
TRACE_MAX = 90        # cap on samples per fight (3 min)
_lock = threading.Lock()


def _write(rec):
    try:
        line = json.dumps(rec, ensure_ascii=False)
        with _lock, open(PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:   # noqa: BLE001
        pass


def _ts():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _d(a, b):
    try:
        return round(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5, 1)
    except Exception:   # noqa: BLE001
        return None


def _pos(st):
    p = st.get("pos") or {}
    if isinstance(p, dict):
        return (p.get("x", 0), p.get("y", 0), p.get("z", 0))
    return tuple(p)[:3] if p else None


def _party_of(m, party):
    if party is not None:
        return party
    try:
        import brain
        for p in brain._PARTY_OF_LEADER.values():
            if m in p.members:
                return p
    except Exception:   # noqa: BLE001
        pass
    return None


def _member(x, ref_pos=None, party=None):
    st = x.st or {}
    pw = st.get("power") or {}
    role = None
    try:
        role = (getattr(party, "roles", None) or {}).get(x.name)
    except Exception:   # noqa: BLE001
        pass
    return {"name": x.name, "cls": x.cls, "level": st.get("level_num"), "role": role,
            "hp": st.get("hp_pct"), "power_type": pw.get("type"), "power": pw.get("pct"),
            "alive": (st.get("life") or {}).get("state", "alive") == "alive",
            "combat": bool(st.get("combat")),
            "dist": _d(_pos(st), ref_pos) if ref_pos else None}


def _ent(e, ref=None):
    return {"name": e.get("name"), "level": e.get("level"), "hp": (e.get("hp") or {}).get("pct"),
            "dist": round(e.get("distance") or 0, 1), "elite": bool(e.get("elite")),
            "aggressive": e.get("aggressive"), "reaction": e.get("reaction"),
            "to_target": _d(e.get("pos"), ref) if ref else None}


def fight_start(m, eid, ents, party=None):
    """D1 snapshot, taken before the first swing. Stored in rec['dsnap'] by the caller."""
    try:
        st = m.st or {}
        tgt = next((x for x in ents if x.get("id") == eid), None)
        if not tgt:
            return None
        tpos = tgt.get("pos")
        adds = [_ent(o, tpos) for o in ents
                if o is not tgt and o.get("kind") == "creature" and o.get("alive", True)
                and o.get("reaction") == "hostile" and tpos and (_d(o.get("pos"), tpos) or 99) <= ADD_R]
        party = _party_of(m, party)
        mates = [_member(x, _pos(st), party) for x in (party.members if party else []) if x is not m]
        attackers = [{"name": a.get("name"), "level": a.get("level"), "dist": a.get("distance")}
                     for a in st.get("attacker_details") or []]
        last = getattr(m, "_dec_last", None)
        _MEMBER_OF[m.a.n] = m
        pick = _LAST_PICK if _LAST_PICK and time.time() - _LAST_PICK["t"] < 20 and _LAST_PICK["chosen"] == eid else None
        snap = {"id": uuid.uuid4().hex[:12], "ts": _ts(), "t0": time.time(),
                "party": getattr(party, "name", None), "zone": st.get("zone"), "map": st.get("map"),
                "me": _member(m, None, party), "target": _ent(tgt), "adds": adds,
                "attackers": attackers, "mates": mates,
                "prev_fight": last, "pull": pick["cands"] if pick else None}
        snap["shadow"] = _shadow_d1(snap)
        return snap
    except Exception:   # noqa: BLE001
        return None


def fight_tick(m, rec, st, e):
    """D2 trace sample: [t, my hp, my power, target hp, attackers within 10 yd, target dist]."""
    try:
        now = time.time()
        if now - rec.get("_dtr_t", 0) < TRACE_EVERY:
            return
        tr = rec.setdefault("dtrace", [])
        if len(tr) >= TRACE_MAX:
            return
        rec["_dtr_t"] = now
        pw = st.get("power") or {}
        n = len([a for a in st.get("attacker_details") or [] if (a.get("distance") or 99) <= 10])
        tr.append([round(now - rec["t0"], 1), st.get("hp_pct"), pw.get("pct"),
                   (e.get("hp") or {}).get("pct"), n, round(e.get("distance") or 0, 1)])
        _shadow_d2(rec, tr)
    except Exception:   # noqa: BLE001
        pass


# ---- shadow mode (bot/dtree.py decision trees): predictions are logged, never acted on ----
D2_CUTS = (60, 35)
try:
    import importlib as _ilT

    import dtree as _dtree0
    _ilT.reload(_dtree0)          # dtree 不在热更新列表里：decisions 重载时一起刷新（模型文件按 mtime 自动重读）
except Exception:   # noqa: BLE001
    pass


def _dt():
    import dtree
    return dtree


def _shadow_d1(snap):
    try:
        dt = _dt()
        p = dt.predict("d1_danger", dt.fight_features(snap))
        if p is None:
            return None
        mt = dt.meta("d1_danger")
        risk = sum(p[i] for i, c in enumerate(mt["classes"]) if c in (2, 3))
        return {"d1": [round(v, 3) for v in p], "d1_risk": round(risk, 3), "d1_flag": risk >= mt["threshold"],
                "d1_thr": mt["threshold"], "model": mt["trained"]}
    except Exception:   # noqa: BLE001
        return None


def _shadow_d2(rec, tr):
    """At the first sample under each HP cut (same points as the D2 training rows), predict P(dies)."""
    hp = tr[-1][1]
    if hp is None:
        return
    done = rec.setdefault("_d2_cuts", set())
    for cut in D2_CUTS:
        if hp < cut and cut not in done:
            done.add(cut)
            dt = _dt()
            p = dt.predict("d2_retreat", dt.retreat_features(rec.get("dsnap") or {}, tr))
            if p is not None:
                mt = dt.meta("d2_retreat")
                rec.setdefault("d2_shadow", []).append({"cut": cut, "t": tr[-1][0], "hp": hp, "p": round(p[1], 3),
                                                        "flag": p[1] >= mt["threshold"], "thr": mt["threshold"]})


def fight_end(m, eid, rec, killed):
    try:
        snap = rec.get("dsnap")
        if not snap or not rec.get("target"):
            return
        st = m.st or {}
        died = (st.get("life") or {}).get("state", "alive") != "alive"
        tr = rec.get("dtrace") or []
        out = {"killed": bool(killed), "died": died, "hp_lost": round(rec.get("lost", 0), 1),
               "hp_min": min([s[1] for s in tr if s[1] is not None] or [st.get("hp_pct")]),
               "hp_end": st.get("hp_pct"), "dur": round(time.time() - rec["t0"], 1),
               "engaged": bool(rec.get("engaged")), "unreachable": bool(rec.get("unreachable")),
               "gone": bool(rec.get("gone")), "final_target": rec.get("target"),
               "max_attackers": max([s[4] for s in tr if s[4] is not None] or [0])}
        m._dec_last = {"target": rec.get("target"), "hp_lost": out["hp_lost"], "killed": out["killed"],
                       "ago": 0, "t": time.time()}
        _write({"kind": "fight", "id": snap["id"], "ts": snap["ts"], "name": m.name, "target_id": eid,
                "snap": {k: v for k, v in snap.items() if k not in ("id", "ts", "t0")},
                "trace": tr, "outcome": out, "d2_shadow": rec.get("d2_shadow")})
    except Exception:   # noqa: BLE001
        pass


def focus_pick(m, party, count, titles, levels, cls_of, lag, hard, chosen, kept=False):
    """D3: the candidate quests pick_focus saw and the one it chose (or kept)."""
    try:
        import quests as Q
        g = Q.guide()
        cands = []
        for k in sorted(set(count) | set(hard)):
            info = g.get(k) or {}
            cands.append({"id": k, "title": titles.get(k) or info.get("title"), "level": levels.get(k),
                          "shared": count.get(k, 0), "lagging": k in lag, "class_quest": bool(cls_of.get(k)),
                          "too_hard": hard.get(k), "progress": _progress(party, k)})
        _write({"kind": "focus", "id": uuid.uuid4().hex[:12], "ts": _ts(), "party": party.name,
                "zone": (m.st or {}).get("zone"),
                "members": [_member(x, None, party) for x in party.members],
                "cands": cands, "chosen": chosen, "kept": kept})
    except Exception:   # noqa: BLE001
        pass


def _progress(party, qid):
    out = {}
    try:
        import quests as Q
        for mem in party.members:
            for q in Q.quest_log(mem):
                if q.get("id") == qid:
                    out[mem.name] = q.get("objectives_progress")
    except Exception:   # noqa: BLE001
        pass
    return out


def quest_event(who, qid, ev, **kw):
    """D3 outcome: ev in turned_in / parked (skip_focus backoff) / abandoned."""
    _write({"kind": "quest", "ts": _ts(), "who": who, "quest": qid, "ev": ev, **kw})


def route_pick(m, party, step, cands, chosen, why):
    """D3 from brain.follow_route: the guide route usually sets the focus, so pick_focus rarely sees a choice.

    cands: {quest_id: {"title", "level", "role", "too_hard"?}} with role in route / low / lag / far.
    Logged only when the focus actually changes to `chosen` and there were 2+ candidates.
    Same row shape as focus_pick (kind "focus"), plus "src" and each candidate's "role".
    """
    try:
        if not chosen or len(cands) < 2 or getattr(party, "focus", None) == chosen:
            return
        import quests as Q
        g = Q.guide()
        held = {}
        for mem in party.members:
            for q in Q.quest_log(mem):
                held.setdefault(q.get("id"), []).append(q)
        rows = []
        for k, c in sorted(cands.items()):
            info = g.get(k) or {}
            rows.append({"id": k, "title": c.get("title") or info.get("title"), "level": c.get("level"),
                         "shared": len(held.get(k, [])), "lagging": c.get("role") == "lag",
                         "class_quest": bool(info.get("required_classes")), "too_hard": c.get("too_hard"),
                         "progress": _progress(party, k), "role": c.get("role")})
        _write({"kind": "focus", "src": "route", "why": why, "step": step, "id": uuid.uuid4().hex[:12],
                "ts": _ts(), "party": party.name, "zone": (m.st or {}).get("zone"),
                "members": [_member(x, None, party) for x in party.members],
                "cands": rows, "chosen": chosen, "kept": False})
    except Exception:   # noqa: BLE001
        pass


# ---------------------------------------------------------------------------------------------
# Question text and state rendering. Shared by scripts/decider_rows.py (training/eval rows) and,
# later, by the bot when it asks the served model: training text and serving text must match.
# Character names are left out on purpose so the model learns classes, levels and numbers.
# ---------------------------------------------------------------------------------------------

Q_DANGER = {
    "kind": "score", "task": "d1_danger",
    "instructions": "If this character attacks the target now, how dangerous is the fight for this character?",
    "variants": ["How risky is it for this character to start this fight right now?",
                 "Rate the danger of attacking this target now, for this character."],
    "options": [["0", "safe: wins and loses under 25% HP"], ["1", "hard: wins but loses 25-50% HP"],
                ["2", "dangerous: survives but loses more than half its HP"],
                ["3", "deadly: dies, or cannot win and is left below 20% HP"]],
}
Q_RETREAT = {
    "kind": "noul", "task": "d2_retreat",
    "instructions": "Should this character stop attacking and retreat now?",
    "variants": ["Will this character die if it keeps fighting?",
                 "Is it time for this character to run away from this fight?"],
    "options": [["false", "keep fighting: the character survives this fight"],
                ["true", "retreat: staying in this fight gets the character killed"]],
}
Q_FOCUS = {
    "kind": "noul", "task": "d3_focus",
    "instructions": ("If the party works on this quest now, will it make progress on it (or turn it in) "
                     "within the next hour?"),
    "variants": ["Is this quest a good one for the party to work on right now?",
                 "Will working on this quest move it forward in the next hour?"],
    "options": [["false", "no: no objective progress within the hour, or it gets parked"],
                ["true", "yes: an objective count goes up or the quest is turned in within the hour"]],
}


def _pw(x):
    t, p = x.get("power_type"), x.get("power")
    return f"{t} {p}%" if t and p is not None else ""


def _who(x):
    s = f"{x.get('cls')} level {x.get('level')}"
    return s + (f" ({x['role']})" if x.get("role") else "")


def _mob(e, my_level):
    lv = e.get("level")
    rel = f" ({lv - my_level:+d} vs me)" if isinstance(lv, int) and isinstance(my_level, int) else ""
    tags = [t for t, on in (("elite", e.get("elite")), ("aggressive", e.get("aggressive"))) if on]
    return f"{e.get('name')} level {lv}{rel}" + (f", {', '.join(tags)}" if tags else "")


def render_fight(snap, trace=None):
    """State text for D1 (trace=None) and D2 (trace = samples up to the decision time)."""
    me, tgt = snap.get("me") or {}, snap.get("target") or {}
    lv = me.get("level")
    lines = [f"Character: {_who(me)}, HP {me.get('hp')}%" + (f", {_pw(me)}" if _pw(me) else "")
             + (", already in combat" if me.get("combat") else "") + "."]
    lines.append(f"Target: {_mob(tgt, lv)}, HP {tgt.get('hp')}%, {tgt.get('dist')} yd away.")
    adds = sorted(snap.get("adds") or [], key=lambda a: a.get("to_target") or 99)
    if adds:
        lines.append(f"Other hostiles within 20 yd of the target ({len(adds)}): "
                     + "; ".join(f"{_mob(a, lv)}, {a.get('to_target')} yd from target" for a in adds[:8]) + ".")
    else:
        lines.append("Other hostiles within 20 yd of the target: none.")
    att = snap.get("attackers") or []
    lines.append(f"Mobs attacking me now: {len(att)}"
                 + (f" ({', '.join(str(a.get('name')) for a in att[:5])})" if att else "") + ".")
    mates = snap.get("mates") or []
    if mates:
        lines.append("Party: " + "; ".join(
            f"{_who(x)}, " + ("dead" if not x.get("alive", True) else
                              f"HP {x.get('hp')}%" + (f", {_pw(x)}" if _pw(x) else ""))
            + f", {round(x['dist']) if x.get('dist') is not None else '?'} yd away" for x in mates) + ".")
        near_heal = any(x.get("role") == "healer" and x.get("alive", True) and (x.get("dist") or 999) <= 40
                        for x in mates)
        lines.append(f"Healer within 40 yd: {'yes' if near_heal else 'no'}.")
    else:
        lines.append("Party: solo.")
    lines.append(f"Zone: {snap.get('zone')}.")
    pf = snap.get("prev_fight")
    if pf:
        lines.append(f"Previous fight: {pf.get('target')}, lost {pf.get('hp_lost')}% HP, "
                     + ("won." if pf.get("killed") else "not won."))
    if trace:
        lines.append("This fight so far (seconds: my HP% / target HP% / mobs on me): "
                     + ", ".join(f"{s[0]}s: {s[1]}/{s[3]}/{s[4]}" for s in trace[-12:]) + ".")
    return "\n".join(lines)


def render_focus(row, cand):
    """State text for D3: the party, one candidate quest, and the other candidates."""
    mem = row.get("members") or []
    names = {m.get("name"): m.get("cls") for m in mem}
    hard = cand.get("too_hard")
    lines = ["Party: " + "; ".join(f"{_who(m)}" + ("" if m.get("alive", True) else ", dead") for m in mem) + ".",
             f"Zone: {row.get('zone')}.",
             f"Quest: {cand.get('title')} (level {cand.get('level')}).",
             f"Members holding it: {cand.get('shared')} of {len(mem)}."
             + (" It is a class quest." if cand.get("class_quest") else "")
             + (" A teammate is behind on it." if cand.get("lagging") else "")
             + (f" A required mob ({hard[0]}) is level {hard[1]}." if hard else "")]
    role = {"route": "It is the next step of the leveling route.",
            "low": "It is lower level than the route's next quest.",
            "lag": "A teammate is behind on it.",
            "far": "Its objectives are far away (over 800 yd for a low quest, 1500 yd for a lagging one)."}
    if cand.get("role") in role and not (cand.get("role") == "lag" and cand.get("lagging")):
        lines.append(role[cand["role"]])
    prog = cand.get("progress") or {}
    if prog:
        lines.append("Progress: " + "; ".join(f"{names.get(n, '?')}: {p}" for n, p in prog.items()) + ".")
    others = [c for c in row.get("cands") or [] if c.get("id") != cand.get("id")]
    if others:
        lines.append("Other quests the party could do instead: "
                     + "; ".join(f"{c.get('title')} (level {c.get('level')})" for c in others[:8]) + ".")
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------
# D4-D6: combat snapshots for skill choice (D4), positioning (D5) and pulling (D6), with the team
# context: roles (tank / healer / melee / ranged), who each mob is hitting (off-tank aggro), the
# fight plan (focus, CC assignments, interrupter), CC and AoE opportunities.
#
# Written to bot/combat_decisions.jsonl (separate file: about 1-2 MB per hour of fighting):
#   kind "tick": every TICK_EVERY s per fighting character - full state + every action the rules
#                took since the previous tick (casts with the rule that issued them, moves, target
#                switches). Outcomes come from the next ticks of the same fight and the fight row.
#   Pull choice: the candidates pick_target compared are attached to the fight row (kind "fight",
#                snap.pull) in bot/decisions.jsonl; outcome.max_attackers says how many mobs joined.
# Log-only: nothing here changes what the bot does.
# ---------------------------------------------------------------------------------------------
import sys as _sys

CPATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "combat_decisions.jsonl")
TICK_EVERY = 2.0
NEAR_R = 30          # hostiles within this range of me are listed
AOE_R = 8            # mobs this close together count as an AoE cluster
_MEMBER_OF = {}      # agent number -> Member, filled by fight_start / combat_tick
_ACT_TOOLS = {"cast", "move_to", "attack", "stop_attack", "target", "use_item", "follow", "stop_follow"}
_CALLERS = {"_use_skill": "rotation", "heal_party": "heal", "control_adds": "cc", "tank_guard": "taunt",
            "maybe_interrupt": "interrupt", "use_potions": "potion", "use_bandage": "bandage",
            "pre_fight_buffs": "prebuff", "safe_caster_spot": "position", "behind_point": "position",
            "pull": "pull", "train_weapon_start": "weapon_swap", "breath_guard": "breath", "_fight": "fight",
            "_defend": "defend", "kite": "kite"}


def _cwrite(rec):
    try:
        line = json.dumps(rec, ensure_ascii=False, separators=(",", ":"))
        with _lock, open(CPATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:   # noqa: BLE001
        pass


def _why():
    """Name of the bot rule that issued the current API call (walks a few frames up)."""
    try:
        f = _sys._getframe(2)
        for _ in range(8):
            if f is None:
                break
            w = _CALLERS.get(f.f_code.co_name)
            if w:
                return w
            f = f.f_back
    except Exception:   # noqa: BLE001
        pass
    return "other"


def act(agent_n, tool, args, res):
    """Called from brain._counted_call for every API call; keeps combat actions of fighting members."""
    if tool not in _ACT_TOOLS:
        return
    m = _MEMBER_OF.get(agent_n)
    if m is None or not getattr(m, "_fighting", False):
        return
    try:
        err = res.get("error") if isinstance(res, dict) else None
        a = {"t": round(time.time(), 1), "tool": tool, "why": _why()}
        if tool == "cast":
            sp = args.get("spell")
            a["spell"] = next((s.get("name") for s in (getattr(m, "_spells", None) or []) if s.get("id") == sp), sp)
            a["tgt"] = args.get("target")
        elif tool == "move_to":
            a["to"] = [round(args.get("x", 0), 1), round(args.get("y", 0), 1)]
        elif args.get("target"):
            a["tgt"] = args.get("target")
        if err:
            a["err"] = str(err)[:60]
        acts = m.__dict__.setdefault("_dec_acts", [])
        if len(acts) < 40:
            acts.append(a)
    except Exception:   # noqa: BLE001
        pass


# ---- spell tags from the server DB (cached per spell id) ----
_TAGS = {}
_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "classic.db")
_AREA_ENEMY = {8, 15, 16, 22, 24, 28, 52, 54}            # enemy area / cone implicit targets (not party areas)
_CC_MECH = {1, 2, 5, 7, 10, 12, 13, 14, 17, 18, 20, 24, 26}            # charm disorient fear root sleep snare stun...
_NAME_TAGS = {"Taunt": "taunt", "Growl": "taunt", "Mocking Blow": "taunt", "Righteous Fury": "threat",
              "Sunder Armor": "threat", "Revenge": "threat", "Kick": "interrupt", "Pummel": "interrupt",
              "Shield Bash": "interrupt", "Earth Shock": "interrupt", "Counterspell": "interrupt",
              "Fade": "threat_drop", "Feign Death": "threat_drop", "Vanish": "threat_drop",
              "Evasion": "defensive", "Divine Protection": "defensive", "Power Word: Shield": "defensive",
              "Frost Nova": "cc", "Sap": "cc", "Gouge": "cc", "Polymorph": "cc", "Hammer of Justice": "cc",
              "Hamstring": "snare", "Thunder Clap": "aoe", "Arcane Explosion": "aoe", "Consecration": "aoe",
              "Battle Shout": "party_buff", "Bloodrage": "resource", "Charge": "gap_close",
              "Holy Light": "heal", "Flash of Light": "heal", "Judgement": "damage", "Escape Artist": "defensive",
              "Slice and Dice": "buff"}
_SKIP = ("Attack", "Honorless Target", "Perception", "Find ", "Fishing", "Cooking", "First Aid", "Smelt",
         "Basic Campfire", "Disenchant", "Enchant", "Conjure", "Resurrection", "Redemption", "Pick Pocket",
         "Engineering", "Blacksmithing", "Leatherworking", "Tailoring", "Alchemy", "Skinning", "Mining",
         "Herbalism", "zzOLD", "Elemental Fury", "Stoneform")


def spell_tags(sp):
    """Tags for one spellbook entry; None for crafting / utility spells that are never a combat choice."""
    sid, name = sp.get("id"), sp.get("name") or ""
    if sid in _TAGS:
        return _TAGS[sid]
    tags = None
    if not any(name.startswith(p) or name == p.strip() for p in _SKIP):
        tags = set()
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{_DB}?mode=ro", uri=True)
            r = db.execute("SELECT Effect1,Effect2,Effect3,EffectImplicitTargetA1,EffectImplicitTargetA2,"
                           "EffectImplicitTargetA3,Mechanic,EffectApplyAuraName1 FROM spell_template WHERE Id=?",
                           (sid,)).fetchone()
            db.close()
        except Exception:   # noqa: BLE001
            r = None
        if r:
            eff, tgt, mech, aura = set(r[0:3]), set(r[3:6]), r[6], r[7]
            hostile = bool(tgt & ({6} | _AREA_ENEMY))
            if 24 in eff:                                 # CREATE_ITEM: crafting / food / bandage recipes
                tags = None
            else:
                if eff & {2, 7, 9, 17, 31, 58, 121} or aura in (3, 23):   # direct, weapon, dot, channel damage
                    tags.add("damage")
                if eff & {10, 67} or aura == 8:            # heal / heal over time
                    tags.add("heal")
                if eff & {38}:
                    tags.add("dispel")
                if tgt & _AREA_ENEMY:
                    tags.add("aoe")
                if mech in _CC_MECH or aura in (5, 6, 7, 12, 26, 27):    # confuse charm fear stun root silence
                    tags.add("cc")
                if (6 in eff or 35 in eff) and not tags:
                    tags.add("debuff" if hostile else ("party_buff" if tgt & {20, 31, 37} else "buff"))
        if tags is not None:
            if name in _NAME_TAGS:
                tags.add(_NAME_TAGS[name])
            tags = sorted(tags) or ["other"]
    _TAGS[sid] = tags
    return tags


def _spell_options(m, st):
    """Combat spells the character knows: [name, rank, tags, cost, range, ready(off cooldown), affordable]."""
    try:
        book = m.spells() or []
    except Exception:   # noqa: BLE001
        return []
    pw = st.get("power") or {}
    cur = pw.get("cur", 0) or 0
    cd = m.__dict__.get("_cd", {})
    now = time.time()
    best = {}
    for sp in book:
        tags = spell_tags(sp)
        if not tags:
            continue
        nm = sp.get("name")
        if nm not in best or (sp.get("id") or 0) > (best[nm].get("id") or 0):
            best[nm] = sp
    out = []
    sc = 10 if sp_power_rage(m) else 1        # 怒气技能的 cost 是 1/10 怒气（Heroic Strike 150 = 15 怒气）
    for nm, sp in sorted(best.items()):
        out.append([nm, sp.get("rank"), spell_tags(sp), sp.get("cost", 0), sp.get("range", 0),
                    cd.get(nm, 0) <= now, (sp.get("cost") or 0) / sc <= cur])
    return out


def sp_power_rage(m):
    return ((getattr(m, "st", None) or {}).get("power") or {}).get("type") == "rage"


def _attacked_by(party):
    """mob id -> names of party members it is attacking (from each member's attacker_details)."""
    out = {}
    for x in (party.members if party else []):
        for a in (x.st or {}).get("attacker_details") or []:
            out.setdefault(a.get("id"), []).append(x.name)
    return out


def combat_tick(m, party, st, e, ents, rec):
    """Every TICK_EVERY s while this character fights: one full snapshot plus the actions since the last."""
    try:
        _MEMBER_OF[m.a.n] = m
        now = time.time()
        if now - rec.get("_ctk_t", 0) < TICK_EVERY:
            return
        rec["_ctk_t"] = now
        import tactics as T
        party = _party_of(m, party)
        me_pos = _pos(st)
        low = min([x.level for x in party.members] if party else [m.level])
        hit = _attacked_by(party)
        plan = (getattr(party, "plan", None) or {}) if party else {}
        cc = {t: [n, s] for n, (t, s) in (plan.get("cc") or {}).items()}
        roles = (getattr(party, "roles", None) or {}) if party else {}
        tank = next((n for n, r in roles.items() if r == "tank"), None)
        mobs = []
        hostile = [o for o in ents if T.hostile_alive(o) and o.get("distance", 99) <= NEAR_R]
        for o in sorted(hostile, key=lambda o: o.get("distance", 99))[:10]:
            on = hit.get(o["id"], [])
            mobs.append({"id": o["id"], "name": o.get("name"), "lvl": o.get("level"),
                         "hp": (o.get("hp") or {}).get("pct"), "d": round(o.get("distance", 0), 1),
                         "elite": bool(o.get("elite")) or None, "caster": T.is_caster(o) or None,
                         "focus": o["id"] == plan.get("focus") or None, "target": o["id"] == e.get("id") or None,
                         "on": on or None,
                         # OT：打着治疗 / 远程，或队里有坦克但它打的不是坦克
                         "loose": bool(on) and (any(roles.get(n) in ("healer", "ranged") for n in on)
                                                or (tank is not None and tank not in on)) or None,
                         "cc": cc.get(o["id"]),
                         "aggro_margin": round(o.get("distance", 0) - T.aggro_radius(o.get("level"), low), 1)
                         if not on else None,
                         "near": sum(1 for p in hostile
                                     if p is not o and (_d(p.get("pos"), o.get("pos")) or 99) <= AOE_R)})
        near_me = sum(1 for o in hostile if o.get("distance", 99) <= AOE_R)
        mates = []
        for x in (party.members if party else []):
            if x is m:
                continue
            row = _member(x, me_pos, party)
            row["hit_by"] = len((x.st or {}).get("attacker_details") or [])
            mates.append(row)
        me = _member(m, None, party)
        me.update({"combo": m.__dict__.get("_combo"), "stance": st.get("stance"),
                   "auras": sorted({(a.get("name") if isinstance(a, dict) else str(a))
                                    for a in st.get("auras") or []})[:12],
                   "hit_by": len(st.get("attacker_details") or []), "moving": bool(st.get("moving")) or None,
                   "swim": bool(st.get("swimming")) or None})
        acts = m.__dict__.get("_dec_acts") or []
        m._dec_acts = []
        snap = rec.get("dsnap") or {}
        _cwrite({"kind": "tick", "fight": snap.get("id"), "ts": _ts(), "t": round(now - rec["t0"], 1),
                 "name": m.name, "party": getattr(party, "name", None), "zone": st.get("zone"),
                 "me": me, "tgt": e.get("id"), "mobs": mobs, "aoe_near_me": near_me, "mates": mates,
                 "plan": {"focus": plan.get("focus"), "order": (plan.get("order") or [])[:6],
                          "interrupter": plan.get("interrupter"), "cc": plan.get("cc") or None} if plan else None,
                 "spells": _spell_options(m, st), "acts": acts})
    except Exception:   # noqa: BLE001
        pass


def note_pick(cands, ents, chosen):
    """tactics.pick_target: remember what was compared; fight_start attaches it to the fight row (D6)."""
    try:
        import tactics as T
        rows = []
        for o in sorted(cands, key=lambda o: o.get("distance", 99))[:8]:
            rows.append({"id": o.get("id"), "name": o.get("name"), "lvl": o.get("level"),
                         "d": round(o.get("distance", 0), 1), "iso": T.isolation(o, ents),
                         "elite": bool(o.get("elite")) or None, "caster": T.is_caster(o) or None})
        global _LAST_PICK
        _LAST_PICK = {"t": time.time(), "chosen": chosen.get("id") if chosen else None, "cands": rows}
    except Exception:   # noqa: BLE001
        pass


_LAST_PICK = None


# ---- D4 / D5 question text and tick rendering (shared by labelling, training rows and serving) ----
Q_SKILL = {
    "kind": "choice", "task": "d4_skill",
    "instructions": "Which ability should this character use right now, given its role in the party and the fight?",
    "variants": ["What is the best action for this character this global cooldown?",
                 "Pick this character's next ability for the fight as it stands."],
}
POSITIONS = [["stay", "keep the current position"],
             ["close_in", "move into melee range of the target"],
             ["back_off", "move back to casting range (18-27 yd), away from the mobs"],
             ["get_behind", "move behind the target"],
             ["leave_cluster", "move away from a group of mobs or from mobs that are not in the fight yet"],
             ["to_healer", "move toward the healer / the party so mobs on me can be picked up"]]
Q_POS = {
    "kind": "choice", "task": "d5_position",
    "instructions": "Where should this character move right now?",
    "variants": ["What should this character do about its position this moment?"],
    "options": POSITIONS,
}
ROLE_TXT = {"tank": "tank (holds aggro)", "healer": "healer", "melee": "melee damage", "ranged": "ranged damage"}


def skill_options(row):
    """Ready and affordable spells of a tick, plus auto attack: [[name, description], ...]."""
    out = [["Auto attack", "no ability, just keep auto attacking (saves power for later)"]]
    for s in row.get("spells") or []:
        if s[5] and s[6]:
            out.append([s[0], f"{'/'.join(s[2])}; cost {s[3]}; range {s[4] or 'melee'}"])
    return out


def render_tick(row):
    """State text of one combat tick (character, mobs with who they hit / CC / clusters, party, plan)."""
    me = row.get("me") or {}
    roles = {x.get("name"): x.get("role") for x in row.get("mates") or []}
    roles[me.get("name")] = me.get("role")
    alias = {me.get("name"): "me"}
    for i, x in enumerate(row.get("mates") or []):
        alias[x.get("name")] = f"{x.get('cls')}{i + 1}"
    lv = me.get("level")
    L = [f"Me: {me.get('cls')} level {lv}, role {ROLE_TXT.get(me.get('role'), me.get('role') or 'none')}, "
         f"HP {me.get('hp')}%" + (f", {_pw(me)}" if _pw(me) else "")
         + (f", combo points {me['combo']}" if me.get("combo") else "")
         + f", {me.get('hit_by', 0)} mob(s) attacking me" + (", swimming" if me.get("swim") else "") + "."]
    if me.get("auras"):
        L.append("My auras: " + ", ".join(me["auras"]) + ".")
    tgt = row.get("tgt")
    mobs = row.get("mobs") or []
    L.append(f"Hostiles within 30 yd ({len(mobs)}), {row.get('aoe_near_me', 0)} of them within 8 yd of me:")
    for i, o in enumerate(mobs):
        on = [alias.get(n, n) for n in o.get("on") or []]
        bits = [f"M{i + 1} {o.get('name')} level {o.get('lvl')}"
                + (f" ({o['lvl'] - lv:+d})" if isinstance(o.get("lvl"), int) and isinstance(lv, int) else ""),
                f"HP {o.get('hp')}%", f"{o.get('d')} yd"]
        if o.get("elite"):
            bits.append("elite")
        if o.get("caster"):
            bits.append("caster")
        if o.get("id") == tgt:
            bits.append("MY TARGET")
        if o.get("focus"):
            bits.append("party focus")
        bits.append("attacking " + ", ".join(on) if on else
                    (f"not in the fight, {o['aggro_margin']} yd outside its aggro range"
                     if o.get("aggro_margin") is not None and o["aggro_margin"] >= 0 else
                     "not in the fight yet, inside its aggro range" if o.get("aggro_margin") is not None else "idle"))
        if o.get("loose"):
            bits.append("LOOSE (not on the tank)")
        if o.get("cc"):
            bits.append(f"assigned to {alias.get(o['cc'][0], o['cc'][0])} for {o['cc'][1]}")
        if o.get("near"):
            bits.append(f"{o['near']} other mob(s) within 8 yd of it")
        L.append("  " + "; ".join(bits) + ".")
    mates = row.get("mates") or []
    if mates:
        L.append("Party:")
        for x in mates:
            L.append(f"  {alias.get(x.get('name'))}: {x.get('cls')} level {x.get('level')}, role "
                     f"{ROLE_TXT.get(x.get('role'), x.get('role') or 'none')}, "
                     + ("dead" if not x.get("alive", True) else f"HP {x.get('hp')}%"
                        + (f", {_pw(x)}" if _pw(x) else "") + f", {x.get('hit_by', 0)} mob(s) on them")
                     + f", {round(x['dist']) if x.get('dist') is not None else '?'} yd from me.")
    else:
        L.append("Party: solo.")
    p = row.get("plan") or {}
    if p.get("interrupter"):
        L.append(f"Interrupts are assigned to {alias.get(p['interrupter'], p['interrupter'])}.")
    return "\n".join(L)

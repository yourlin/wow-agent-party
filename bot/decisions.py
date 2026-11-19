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
        return {"id": uuid.uuid4().hex[:12], "ts": _ts(), "t0": time.time(),
                "party": getattr(party, "name", None), "zone": st.get("zone"), "map": st.get("map"),
                "me": _member(m, None, party), "target": _ent(tgt), "adds": adds,
                "attackers": attackers, "mates": mates,
                "prev_fight": last}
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
    except Exception:   # noqa: BLE001
        pass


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
               "gone": bool(rec.get("gone")), "final_target": rec.get("target")}
        m._dec_last = {"target": rec.get("target"), "hp_lost": out["hp_lost"], "killed": out["killed"],
                       "ago": 0, "t": time.time()}
        _write({"kind": "fight", "id": snap["id"], "ts": snap["ts"], "name": m.name, "target_id": eid,
                "snap": {k: v for k, v in snap.items() if k not in ("id", "ts", "t0")},
                "trace": tr, "outcome": out})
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
    "instructions": "If the party works on this quest now, will it be turned in within 30 minutes?",
    "variants": ["Is this quest a good one for the party to work on right now?",
                 "Can the party finish and hand in this quest in the next half hour?"],
    "options": [["false", "no: it is not finished in 30 minutes, gets parked, or is too hard"],
                ["true", "yes: the party finishes it and turns it in within 30 minutes"]],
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

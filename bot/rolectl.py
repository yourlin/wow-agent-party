"""Load / hot-reload role files and party playbooks; keep party roles & per-fight plans up to date.

roles/<Name>.py           → character behaviour (owned by that character's agent)
roles/party_<X>.py        → party playbook (owned by that party's commander agent)
roles/base.py, roles/playbook_base.py → defaults (owned by the main agent)
"""
import importlib
import os
import py_compile
import sys
import threading
import time

from lib import log

ROOT = os.path.dirname(__file__)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
_lock = threading.Lock()
_mods = {}            # module name → (module, mtime)
_last_check = [0.0]


def _load(name):
    path = os.path.join(ROOT, *name.split(".")) + ".py"
    if not os.path.exists(path):
        return None
    mt = os.path.getmtime(path)
    cur = _mods.get(name)
    if cur and cur[1] == mt:
        return cur[0]
    try:
        py_compile.compile(path, doraise=True)
        mod = importlib.reload(cur[0]) if cur else importlib.import_module(name)
        if cur:
            log(None, f"[hot] {name} 已热更新（角色未中断）") if False else print(
                f"[hot] {name} 已热更新（角色未中断）", flush=True)
        _mods[name] = (mod, mt)
        return mod
    except Exception as ex:   # noqa: BLE001 — keep the previous good version
        if cur:
            print(f"[hot] {name} 更新失败，保留旧版本: {str(ex)[:150]}", flush=True)
            _mods[name] = (cur[0], mt)
            return cur[0]
        return None


def check():
    """Reload changed role files (bases first so dependents pick up new defaults)."""
    if time.time() - _last_check[0] < 2:
        return
    with _lock:
        _last_check[0] = time.time()
        base_changed = False
        for b in ("roles.base", "roles.playbook_base"):
            before = _mods.get(b, (None, None))[1]
            _load(b)
            base_changed |= before is not None and before != _mods.get(b, (None, None))[1]
        for name in list(_mods):
            if name in ("roles.base", "roles.playbook_base"):
                continue
            if base_changed:
                _mods[name] = (_mods[name][0], -1)       # force dependents to reload
            _load(name)


def char(m):
    """Character role module (falls back to roles.base)."""
    return _load(f"roles.{m.name}") or _load("roles.base")


def book(party):
    return _load(f"roles.party_{party.name}") or _load("roles.playbook_base")


def param(m, key, default):
    mod = char(m)
    return getattr(mod, key, default) if mod else default


# ---------------- party roles & plan ----------------
def roster_sig(party):
    return tuple(sorted((x.name, (x.st.get("life") or {}).get("state"), x.level) for x in party.members)) + \
        (getattr(party, "_regroup_n", 0),)


_role_lock = threading.Lock()


def ensure_roles(party):
    """Recompute roles when the roster changes (regroup, offline, death/revive, level-up)."""
    with _role_lock:                 # P25：队长和队员线程会同时调用，同一秒算出不同结果
        sig = roster_sig(party)
        if getattr(party, "_role_sig", None) == sig and getattr(party, "roles", None):
            return party.roles
        if getattr(party, "roles", None) and any(s[1] is None for s in sig[:-1]):
            return party.roles       # 刚启动/刚热更新，还有人状态没读到：先沿用旧分配
        # P145：23:33 一场战斗里 30 秒改派 4 次（队员接连倒下/复活，roster_sig 里的 life 状态一变就重算）。
        # 只是 life 状态变、名单/等级/regroup 没变，且距上次分配不到 15 秒，就沿用旧分配
        _old = getattr(party, "_role_sig", None)
        if getattr(party, "roles", None) and _old and time.time() - getattr(party, "_role_t", 0) < 15 \
                and [(s[0], s[2]) for s in _old[:-1]] == [(s[0], s[2]) for s in sig[:-1]] and _old[-1] == sig[-1]:
            return party.roles
        return _assign_roles(party, sig)


def _assign_roles(party, sig):
    b = book(party)
    roles = b.assign_roles(party.members) if b else {}
    old = getattr(party, "roles", None)
    party.roles = roles
    party._role_sig = sig
    party._role_t = time.time()
    if roles != old:
        zh = {"tank": "坦克", "healer": "治疗", "melee": "近战输出", "ranged": "远程输出"}
        print(f"[{time.strftime('%H:%M:%S')}][a{party.leader.a.n}] 小队{party.name}定位分配："
              + "，".join(f"{n}={zh.get(r, r)}" for n, r in roles.items()), flush=True)
    return roles


def role(party, m):
    return (getattr(party, "roles", None) or {}).get(m.name) or ensure_roles(party).get(m.name)


def update_plan(party, ents, focus_id):
    """Leader: refresh the fight plan (≤ every 2 s)."""
    if time.time() - (getattr(party, "plan", None) or {}).get("t", 0) < 2:
        return party.plan
    b = book(party)
    import tactics as T
    roles = ensure_roles(party)
    enemies = [e for e in ents if e.get("kind") == "creature" and e.get("alive", True)
               and e.get("reaction") == "hostile" and (e.get("distance") or 99) <= 30
               and (e.get("aggressive") or e["id"] == focus_id)]
    plan = b.fight_plan(party.members, roles, enemies, focus_id, T.cc_allowed)
    old = getattr(party, "plan", None) or {}
    plan = _fix_cc(party, plan, old, enemies, focus_id)
    party.plan = plan
    if plan.get("cc") != old.get("cc") or plan.get("interrupter") != old.get("interrupter"):
        if plan.get("cc") or plan.get("interrupter"):
            names = {e["id"]: e["name"] for e in enemies}
            parts = [f"{n} 控制 {names.get(t, '?')}（{s}）" for n, (t, s) in plan["cc"].items()]
            if plan.get("interrupter"):
                parts.append(f"{plan['interrupter']} 负责打断")
            print(f"[{time.strftime('%H:%M:%S')}][a{party.leader.a.n}] 战斗分工：" + "；".join(parts), flush=True)
    return plan

# P56：分控技能的射程（码）。不在表里的按 30 码算
CC_RANGE = {"Hammer of Justice": 10, "Gouge": 5, "Sap": 5, "Kidney Shot": 5, "Blind": 10,
            "Polymorph": 30, "Fear": 20, "Psychic Scream": 8, "Frost Nova": 10, "Hibernate": 30,
            "Entangling Roots": 30, "Freezing Trap": 30, "Shackle Undead": 30, "Intimidating Shout": 8}


def _fix_cc(party, plan, old, enemies, focus_id):
    """P56：同一场里控制对象还活着就沿用旧分配（原来几秒一换）；目标在技能射程外时换成射程内最近的
    非集火目标，找不到就这次不控。"""
    cc = dict(plan.get("cc") or {})
    if not cc:
        return plan
    if len(enemies) <= 1:
        # 第 61 轮：07:41:33 只有 1 只 Gray Forest Wolf 也派了 Gouge + Polymorph 控制，控制唯一的目标没有意义，
        # 还反复撞冷却（没放出来）
        plan = dict(plan)
        plan["cc"] = {}
        return plan
    import math
    alive = {e["id"]: e for e in enemies}
    pos_of = {x.name: x.st.get("pos") for x in party.members}

    def d(name, e):
        p, q = pos_of.get(name), e.get("pos")
        if not p or not q:
            return 0
        q = (q["x"], q["y"]) if isinstance(q, dict) else (q[0], q[1])
        return math.dist((p["x"], p["y"]), q)
    old_cc = old.get("cc") or {}
    out = {}
    redo = []
    mem_of = {x.name: x for x in party.members}
    now = time.time()
    for name, (tid, spell) in cc.items():               # 第一遍：沿用/保留射程内的分配
        # 第 34 轮小问题：分控把 Gouge / Hammer of Justice 派给还在冷却的人，7 次全「spell not ready」。
        # 冷却中（tactics 记在成员 _cd 里）就这次不派给他
        mx = mem_of.get(name)
        if mx is not None and (getattr(mx, "_cd", None) or {}).get(spell, 0) > now:
            continue
        prev = old_cc.get(name)
        if prev and prev[1] == spell and prev[0] in alive and prev[0] != focus_id:
            tid = prev[0]                                   # 控制对象没变：不重新分配
        rng = CC_RANGE.get(spell, 30) + 5                   # 5 码余量：施法前会走近一点
        taken = {t for t, _ in out.values()}
        if tid in alive and d(name, alive[tid]) <= rng and tid not in taken:
            out[name] = (tid, spell)
        else:
            redo.append((name, spell, rng))
    for name, spell, rng in redo:                         # 第二遍：射程外的换射程内最近的
        taken = {t for t, _ in out.values()}
        cands = [e for e in enemies if e["id"] != focus_id and e["id"] not in taken and d(name, e) <= rng]
        if cands:
            out[name] = (min(cands, key=lambda e: d(name, e))["id"], spell)
    plan = dict(plan)
    plan["cc"] = out
    return plan

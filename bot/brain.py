"""Party brain — the leader orchestrates everything as a group:

1. 接任务: 队长带全队到每个可接任务的 NPC，所有人各自接完。
2. 做任务: 一次聚焦一个任务，全队一起打；队员跟随 + 协助队长目标。
3. 交任务: 全队一起到交任务 NPC，各自交。
4. 清包: 每次交完任务，全队一起去商人处卖垃圾、穿装备，再继续。
5. 没任务: 全队找等级接近的怪刷。
"""
import random
import threading
import time
import traceback

import json as _json
import math as _math
import os as _os
import classes as C
import importlib as _il
import lib as _lib
_il.reload(_lib)
import stats as _st0
_il.reload(_st0)
import tactics as T                    # combat tactics live in their own file
_il.reload(T)
import professions as P
_il.reload(P)
import rolectl as RC
_il.reload(RC)
import materials as MAT
_il.reload(MAT)                       # lib isn't hot-watched: refresh it whenever brain reloads
goto, dist, log = _lib.goto, _lib.dist, _lib.log          # rebind our own names to the fresh lib
for _mname in ("actions", "quests", "support", "tactics", "professions", "materials", "route"):
    try:
        _mod = __import__(_mname)
    except Exception:   # noqa: BLE001
        continue
    for _fn in ("goto", "dist", "log"):
        if hasattr(_mod, _fn):
            setattr(_mod, _fn, getattr(_lib, _fn))
import faulthandler, signal  # DEBUG-TRACE
import hot
faulthandler.register(signal.SIGUSR1, all_threads=True)  # DEBUG-TRACE
import quests as Q
import route as R
import support as S
import world
from actions import buy_supplies, explore_point, supply_need
from lib import dist, goto, log

ZONE_RADIUS = 450       # ignore remembered spots farther than this from the party's home
DETOUR_DIST = 150       # 任务点比这远时，路上先打附近合适等级的怪
GRIND_TRIP = 600        # P19：附近没有同级怪时，最远去这么远的已知同级刷怪点
AREA_AVOID = 150        # P24：整片落空的刷怪区域，这个半径内的点 10 分钟不选
_LOG_T = {}


def log_every(a, key, secs, msg):
    """Same message key at most once per `secs` seconds (keeps repeated decisions out of run.log)."""
    k = (getattr(a, "name", id(a)), key)
    if time.time() - _LOG_T.get(k, 0) >= secs:
        _LOG_T[k] = time.time()
        log(a, msg)
DETOUR_MAX = 6          # 每趟最多顺路打几只，免得永远走不到任务点
HEARTH_CD = 3600 + 30   # hearthstone cooldown (s)
HEARTH_MIN_TRIP = 300   # only hearth when the walk would be longer than this (yd)
HEARTH_NEAR_HOME = 200  # ...and the destination is this close to the inn

import json, os  # noqa: E401,E402
STATE_DIR = os.path.dirname(__file__)


def load_state(name):
    try:
        return json.load(open(os.path.join(STATE_DIR, f"party_{name}.json")))
    except (OSError, ValueError):
        return {}


def save_state(name, data):
    json.dump(data, open(os.path.join(STATE_DIR, f"party_{name}.json"), "w"))



RUN_SPEED = 7.0     # yd/s on foot (1.12 run speed)


def eta_txt(d):
    """'预计 N 秒，HH:MM:SS 到' for a walk of d yards (1.3× for non-straight routes)."""
    sec = max(1, int(d * 1.3 / RUN_SPEED))
    return f"预计 {sec // 60} 分 {sec % 60} 秒，{time.strftime('%H:%M:%S', time.localtime(time.time() + sec))} 到" \
        if sec >= 60 else f"预计 {sec} 秒，{time.strftime('%H:%M:%S', time.localtime(time.time() + sec))} 到"


class Party:
    def __init__(self, name, members):
        self.name = name
        self.members = members          # first = leader
        self.leader = members[0]
        self.followers = members[1:]
        self.givers = {}                # quest id → giver name
        self.assigned = {}              # member name → item ids already decided
        self.target = None              # leader's current target id
        self.hold = False               # followers pause their own logic during group actions
        self.resting = set()
        self.cleanup = False
        self.anchor = None
        self.explore_r = 60
        self.focus = None               # quest id we're working on
        self.done_givers = {}           # npc name → time we last emptied it
        self.bad_spots = {}             # (x,y) → time until which it's considered unreachable
        self.skip_focus = {}            # quest id → time until which we don't focus it
        self.stop = False
        self.claimed = set()            # mob ids someone in the party is already fighting
        self.cur_needs = {}             # what the focus quest still needs (shared with followers)
        self.last_plan = 0
        st = load_state(name)
        self.home = st.get("home")            # [x,y,z] of the inn we're bound to
        self.home_name = st.get("home_name")
        self.hearth_at = st.get("hearth_at", 0)
        self.route_i = st.get("route_i", 0)
        self.route_skip = set(st.get("route_skip", []))
        self.route_done = set(st.get("route_done", []))
        # quest id → unix time until which we don't walk to its object ender (P12; persisted,
        # so a hot reload of quests.py / brain.py can't lose it)
        self.obj_skip = {int(k): v for k, v in (st.get("obj_skip") or {}).items() if v > time.time()}
        self.route_tries = {}
        self.route_area = None
        self.trained = st.get("trained", {})     # member name → level last trained at

    def save(self):
        save_state(self.name, {"home": self.home, "home_name": self.home_name,
                               "hearth_at": self.hearth_at, "route_i": self.route_i,
                               "route_skip": sorted(self.route_skip),
                               "route_done": sorted(self.route_done), "trained": self.trained,
                               "obj_skip": {str(k): v for k, v in getattr(self, "obj_skip", {}).items()
                                            if v > time.time()}})

    # ---------- group orchestration ----------
    def grab_followers(self):
        """Lock all followers so their threads stay idle during a group action."""
        self.hold = True
        for f in self.followers:
            f.yield_now = True                 # break out of eating/looting loops now
            f.a._cancel = True                 # ...and out of any long walk they're doing
        got = []
        for f in self.followers:
            if f.lock.acquire(timeout=60):
                f.a._cancel = False            # now it's ours: let our own walking run
                got.append(f)
        return got

    def release(self, got):
        for f in self.followers:
            f.yield_now = False
            f.a._cancel = False
        for f in got:
            f.lock.release()
        self.hold = False

    def gather(self, pos, tol=5):
        """Everyone walks to pos in parallel."""
        ts = [threading.Thread(target=goto, args=(m.a, *pos), kwargs={"tol": tol, "timeout": 60},
                               daemon=True) for m in self.members]
        [t.start() for t in ts]
        deadline = time.time() + 150             # never wait forever for a stuck member
        for t in ts:
            t.join(max(0, deadline - time.time()))

    def at_npc(self, npc_name, pos, fn):
        """Bring the group to an NPC and run fn(member, npc_entity) for each member."""
        if pos and not getattr(self, "_hearthing", False):
            self._hearthing = True
            try:
                maybe_hearth(self.leader, self, pos)      # 长途先用炉石（省路才用）
            finally:
                self._hearthing = False
        got = self.grab_followers()
        try:
            self.gather(pos)
            results = {}

            def one(m):
                ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                if not ent:                       # still too far (long route): walk the rest
                    goto(m.a, *pos, tol=4, timeout=180)
                    ent = next((e for e in m.look(limit=60) if e["name"] == npc_name), None)
                if not ent:
                    log(m.a, f"到了 {npc_name} 附近但没看到这个 NPC（{[round(v) for v in m.pos]}）")
                    return
                if ent["distance"] > 4:
                    goto(m.a, *ent["pos"], tol=3.5)
                try:
                    results[m.name] = fn(m, ent)
                except Exception as ex:      # one member failing must not stall the rest
                    log(m.a, "npc action error:", repr(ex)[:120])
                # 交任务 / 卖东西 / 学技能时人在城镇 NPC 旁，旅店火堆一般就在附近：顺手把肉做成食物
                try:
                    P.cook_all(m, in_town=True)
                except Exception as ex:   # noqa: BLE001
                    log(m.a, "cook error:", repr(ex)[:80])
                # 城镇里一般都有邮箱：顺手收邮件（另一队寄来的材料等）
                try:
                    MAT.mail_in(m)
                except Exception as ex:   # noqa: BLE001
                    log(m.a, "mail error:", repr(ex)[:80])
            ts = [threading.Thread(target=one, args=(m,)) for m in self.members]
            [t.start() for t in ts]
            [t.join() for t in ts]
            return results
        finally:
            self.release(got)

    def needs_for(self, qid):
        """Unfinished objectives for one quest, unioned over members."""
        out = {}
        for m in self.members:
            for q in Q.quest_log(m):
                if q["id"] != qid or q.get("status") != "incomplete":
                    continue
                for kind, name, more, area in Q.objective_targets(m, q):
                    c, a = out.get((kind, name), (0, None))
                    out[(kind, name)] = (c + more, a or area)
        return out



_DB_PATH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "data", "classic.db")
_SPAWN_CACHE = {}


def _db_rows(map_id, name):
    key = (map_id, name)
    if key not in _SPAWN_CACHE:
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
            _SPAWN_CACHE[key] = db.execute(
                "SELECT c.position_x, c.position_y, c.position_z, c.spawntimesecsmin FROM creature c "
                "JOIN creature_template t ON t.entry = c.id WHERE t.name = ? AND c.map = ?",
                (name, map_id)).fetchall()
        except Exception:   # noqa: BLE001
            _SPAWN_CACHE[key] = []
    return _SPAWN_CACHE[key]


def db_spawns(map_id, name):
    """Server DB spawn points of a creature (by exact name) on this map."""
    return [[x, y, z] for x, y, z, _ in _db_rows(map_id, name)]


def db_respawn(map_id, name):
    rows = _db_rows(map_id, name)
    return min((r[3] or 0) for r in rows) if rows else 0



def loot_method_for(party):
    """轮流拾取让掉落在队员之间均衡；但任务收集品（蜡烛、金粉…）在轮流拾取下只有轮到的人能拿，
    所以当前目标任务需要收集怪物掉落时临时用自由拾取。"""
    needs = getattr(party, "cur_needs", None) or {}
    if any(kind == "collect" for (kind, _n) in needs):
        return "free_for_all"
    return "round_robin"


_LOOT_SRC = {}


def loot_sources(item):
    """攻略里掉落这个任务物品的怪（kill_loot），按物品名小写缓存。
    例：Garrick's Head ← Garrick Padfoot。光靠物品名里的词去匹配怪名会漏掉这类"某某的东西"。"""
    k = item.lower()
    if k not in _LOOT_SRC:
        _LOOT_SRC[k] = {s["name"].lower() for q in Q.guide().values() for o in q.get("objectives") or []
                        if str(o.get("target", "")).lower() == k
                        for s in o.get("sources") or [] if s.get("kind") == "kill_loot" and s.get("name")}
    return _LOOT_SRC[k]


def matches(e, kind, name):
    n = e["name"].lower()
    if kind == "kill":
        return n == name.lower()
    if kind == "object":
        return e.get("kind") == "object" and (e.get("quest_objective") or name.lower() in n)
    if kind == "collect":
        if e.get("kind") == "object":
            return bool(e.get("quest_objective"))
        return n in loot_sources(name) or any(w.lower() in n for w in Q.item_words(name)) or n == name.lower()
    return False


MAX_MOB_ABOVE = 2          # don't pull mobs more than this many levels above the party level (party_level)
_PARTY_MIN_LVL = {"v": 99}


def attackable(e):
    return e.get("kind") == "creature" and e.get("alive", True) and "attack" in e.get("can", []) \
        and e.get("reaction") in ("hostile", "neutral") and not e.get("elite") \
        and (e.get("level") or 0) <= _PARTY_MIN_LVL["v"] + MAX_MOB_ABOVE \
        and not T.is_bad(e.get("id"))                       # P23：够不到/打不动的怪 15 分钟不选


def common_tick(m, party):
    """Survival + class duties. Returns True if the tick was consumed."""
    st = m.status()
    if m.handle_death():
        return True
    if T.breath_guard(m, st):            # 防溺水
        return True
    if post_res_recover(m, party):       # 复活后先回满再追队伍
        return True
    near_att = [x for x in (st.get("attacker_details") or []) if (x.get("distance") or 99) <= 40]
    if st.get("combat") and near_att:
        m.defend()
        m.loot_nearby(40)
        return True
    # attackers far away (stuck / leashing mob) don't keep us frozen in "combat"
    # 治疗职业：脱战时也给受伤的队友加血
    if T.heal_party(m, party):
        return True
    # 遭遇战：队友被怪打了，我没进战斗也要去帮他清怪
    if not st.get("combat") and st.get("hp_pct", 100) >= 25:
        for x in party.members:
            if x is m or not x.st.get("combat"):
                continue
            atts = [a for a in x.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 40]
            if not atts:
                continue
            a = min(atts, key=lambda a: a.get("distance") or 99)
            if a.get("pos") and dist(m.pos, a["pos"]) <= 45:
                log(m.a, f"协助 {x.name}：攻击 {a.get('name')}")
                m.fight(a["id"], timeout=45)
                m.loot_nearby(40)
                return True
    if st.get("combat"):                  # 战斗标记残留但没有攻击者：不能卡住，继续正常行动
        m.a._no_attack_until = time.time() + 20   # and don't let the walk keep aborting for it
        if time.time() - getattr(m, "_stale_log", 0) > 60:
            m._stale_log = time.time()
            log(m.a, "战斗标记残留（无攻击者），继续行动")
    # 战斗结束：先拾取附近所有尸体（不管是谁打死的），再做别的事
    m.loot_nearby(40)                       # also equips upgrades deferred from combat
    if getattr(m, "_set_on", False):
        wear_tank_set(m, False)
    if time.time() - getattr(m, "_bag_check", 0) > 30:
        m._bag_check = time.time()
        equip_bags(m)                       # 捡到背包立即装上（脱战后）
    if time.time() - getattr(m, "_eq_check", 0) > 120 and not m.st.get("combat"):
        m._eq_check = time.time()
        m.equip_upgrades()                  # 定时检查：包里有更好的装备就换上
    if P.gather_nearby(m):                 # 路过的矿点 / 草药 / 可剥皮的尸体
        return True
    MAT.apply_buff_items(m)                # 近战：磨刀石 / 护甲片
    # 有人在吃喝时，其他人也趁机把血蓝补满，全队都恢复后再继续
    others_resting = bool(party.resting - {m.name}) and not low_level_mode(party)
    hp_th, mana_th = RC.param(m, "REST_HP", 55), RC.param(m, "REST_MANA", 35)
    if m.rest(*((85, 80) if others_resting else (hp_th, mana_th))):
        party.resting.add(m.name)
        return True
    party.resting.discard(m.name)
    m.events()
    S.keep_aura(m)
    S.buff_party(m, party)
    S.conjure_and_share(m, party)
    return False


# ---------------- leader ----------------
def accept_fn(party):
    def fn(m, ent):
        r = m.a.call("interact", target=ent["id"])
        got = []
        for q in (r.get("quests_available", []) if isinstance(r, dict) else []):
            if Q.skip_quest(q):
                continue
            res = m.a.call("accept_quest", target=ent["id"], quest=q["id"])
            if not (isinstance(res, dict) and res.get("error")):
                party.givers[q["id"]] = ent["name"]
                got.append(q.get("title"))
        if got:
            log(m.a, f"接任务 {got} ← {ent['name']}")
        return got
    return fn


def turnin_fn(m, ent):
    n = Q.try_turn_in(m, ent)
    Q.invalidate(m)
    if n:
        m.equip_upgrades()                 # quest rewards land in the bags: wear them now
    return n


def turnin_accept_fn(party):
    acc = accept_fn(party)

    def fn(m, ent):
        n = turnin_fn(m, ent)
        acc(m, ent)                    # the ender usually offers the follow-up right away
        Q.invalidate(m)
        return n
    return fn


def group_accept(m, party, ents):
    givers = [e for e in ents if e.get("kind") == "npc" and e.get("quest_status") == "available"
              and time.time() - party.done_givers.get(e["name"], 0) > 60]
    if not givers:
        return False
    g = min(givers, key=lambda e: e["distance"])
    log(m.a, f"全队去 {g['name']} 接任务")
    party.at_npc(g["name"], g["pos"], accept_fn(party))
    party.done_givers[g["name"]] = time.time()
    return True


FILL_RADIUS = 300      # P13: only detour this far to let a teammate pick up a quest they missed


def group_fill_missing(m, party):
    """P13: a teammate lacks a quest the others are doing (wasn't there when it was accepted):
    if its giver is close, take the group back so they get it too — otherwise they earn no quest XP."""
    if len(party.members) < 2:
        return False
    held = {}
    for mem in party.members:
        for q in Q.quest_log(mem):
            if q.get("status") == "incomplete":
                held.setdefault(q["id"], (q.get("title"), set()))[1].add(mem.name)
    tries = party.__dict__.setdefault("_fill_try", {})
    for qid, (title, names) in held.items():
        missing = [x.name for x in party.members if x.name not in names]
        if not missing or time.time() - tries.get(qid, 0) < 900:
            continue
        g = Q.guide().get(qid) or {}
        if g.get("required_classes"):
            continue                              # class quest: others can't have it anyway
        gv = g.get("giver") if isinstance(g.get("giver"), dict) else {}
        giver = party.givers.get(qid) or (gv.get("name") if gv.get("kind") != "object" else None)
        if not giver:
            continue
        pos = next((e["pos"] for e in m.look(limit=80) if e["name"] == giver), None)
        if not pos:
            pts, _ = world.find(m.map, giver, "npcs")
            pos = min(pts, key=lambda p: dist(m.pos, p)) if pts else None
        if not pos or dist(m.pos, pos) > FILL_RADIUS:
            continue
        tries[qid] = time.time()
        log(m.a, f"{'/'.join(missing)} 没有 [{title}]，全队回 {giver} 补接（{round(dist(m.pos, pos))} 码）")
        party.at_npc(giver, pos, accept_fn(party))
        party.done_givers[giver] = time.time()
        return True
    return False


def maybe_hearth(m, party, dest):
    """Hearth the whole party home if dest is near the inn and far from here."""
    if not party.home or time.time() - party.hearth_at < HEARTH_CD:
        return False
    saved = dist(m.pos, dest) - dist(party.home, dest)
    if saved < HEARTH_MIN_TRIP:                 # only when it shortens the trip by ≥300 yd
        return False
    log(m.a, f"全队使用炉石回 {party.home_name}（少走约 {round(saved)} 码）")
    got = party.grab_followers()
    try:
        ts = [threading.Thread(target=mem.a.call, args=("use_item",), kwargs={"item": "Hearthstone"})
              for mem in party.members]
        [t.start() for t in ts]
        [t.join() for t in ts]
        time.sleep(13)
        party.hearth_at = time.time()
        party.save()
        for mem in party.members:
            mem.status()
            if dist(mem.pos, party.home) > 60:
                log(mem.a, "炉石没回到旅店（被打断或冷却中），步行前往")
    finally:
        party.release(got)
    return True


def bind_inn(m, party, ents):
    """When the group is at an inn we're not bound to, everyone sets home there."""
    inns = [e for e in ents if e.get("kind") == "npc" and "innkeeper" in (e.get("roles") or [])
            and e["distance"] < 60]
    if not inns or inns[0]["name"] == party.home_name:
        return False
    inn = inns[0]
    log(m.a, f"全队在 {inn['name']} 处绑定炉石")
    res = party.at_npc(inn["name"], inn["pos"],
                       lambda mem, ent: mem.a.call("set_home", target=ent["id"]))
    log(m.a, "绑定结果:", {k: str(v)[:40] for k, v in res.items()})
    party.home, party.home_name = list(inn["pos"]), inn["name"]
    party.anchor = tuple(inn["pos"])          # new hub → search around here
    party.explore_r = 60
    party.save()
    return True


def turnin_ready(party, qid):
    """True when no teammate still has this quest incomplete (or we've waited long enough)."""
    waits = party.__dict__.setdefault("turnin_wait", {})
    pending = any(q["id"] == qid and q.get("status") == "incomplete"
                  for mem in party.members for q in Q.quest_log(mem))
    if not pending:
        waits.pop(qid, None)
        return True
    first = waits.setdefault(qid, time.time())
    if time.time() - first > 600:          # give the team up to 10 min to help the teammate catch up
        return True
    return False


def group_turn_in(m, party):
    """If any member has a complete quest, take the group to its ender."""
    for mem in party.members:
        for q in Q.quest_log(mem):
            if q.get("status") != "complete":
                continue
            if not turnin_ready(party, q["id"]):     # 等全队同任务的人都完成再交
                continue
            obj_skip = party.__dict__.setdefault("obj_skip", {})
            if obj_skip.get(q["id"], 0) > time.time():
                continue                              # object ender the API can't use (P12, persisted)
            name = Q.ender_name(mem, q, party.givers)
            failed = party.__dict__.setdefault("npc_fail", {})
            if name and failed.get(name, 0) > time.time() + 600 and name not in Q.OBJ_FAIL:
                failed.pop(name, None)               # long ban came from an old false negative
            if name and time.time() - failed.get(name, 0) < 600:
                continue                              # this NPC was unreachable a moment ago
            pos = None
            for e in m.look(limit=80):
                if e["name"] == name:
                    pos = e["pos"]
            if not pos and name:
                pts, _ = world.find(m.map, name, "npcs")
                pts = [p for p in pts if dist(p, party.anchor) < ZONE_RADIUS * 2]
                g = (Q.guide().get(q["id"]) or {}).get("ender") or {}
                if not pts and g.get("x") is not None:
                    pts = [[g["x"], g["y"], g["z"]]]
                pos = pts[0] if pts else None
            if not pos:
                log(m.a, f"[{q['title']}] 已完成，但不知道 {name} 在哪")
                continue
            if maybe_hearth(m, party, pos):
                return True
            # P18：没有治疗的 ≤2 人小队，单程 >500 码先等队员到 30 码内再出发（最多等 60 秒）
            if dist(m.pos, pos) > 500 and len(party.members) <= 2 \
                    and not any(x.cls in C.HEALS for x in party.members):
                apart = [f for f in party.followers if f.st.get("pos")
                         and dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 30]
                ws = party.__dict__.setdefault("_turnin_wait", {})
                if apart:
                    ws.setdefault(q["id"], time.time())
                    if time.time() - ws[q["id"]] < 60:
                        if time.time() - getattr(party, "_turnin_wait_log", 0) > 30:
                            party._turnin_wait_log = time.time()
                            log(m.a, f"长途交 [{q['title']}]（{round(dist(m.pos, pos))} 码），先等队员到身边再出发")
                        time.sleep(2)
                        return True
                ws.pop(q["id"], None)
            log(m.a, f"全队去 {name} 交 [{q['title']}]（{round(dist(m.pos, pos))} 码，{eta_txt(dist(m.pos, pos))}）")
            res = party.at_npc(name, pos, turnin_accept_fn(party))
            if any(res.values()):
                party.route_done.add(q["id"])
                party.save()
                party.focus = None
                party.cleanup = True
                return True
            # turn-in failed → consult the guide and try what it says (exact spot / object / direct)
            fixed = False
            for mem in party.members:
                if any(x["id"] == q["id"] and x.get("status") == "complete" for x in Q.quest_log(mem, fresh=True)):
                    try:
                        n, _ = Q.guide_turnin(mem, q)
                    except Exception as ex:   # noqa: BLE001
                        log(mem.a, "guide turn-in error:", repr(ex)[:100])
                        n = 0
                    fixed = fixed or bool(n)
            if fixed:
                party.route_done.add(q["id"])
                party.save()
                party.cleanup = True
                return True
            if name in Q.OBJ_FAIL or Q.is_object_ender(q["id"]):   # object ender the API can't use
                party.npc_fail[name] = time.time() + 3 * 3600
                obj_skip[q["id"]] = time.time() + 3 * 3600         # keyed by quest, survives reloads
                party.save()
                log(m.a, f"{name} 是物体交任务点，接口不支持，3 小时内不再去（先做别的任务）")
                continue
            if failed.get(name, 0) <= time.time():    # don't shorten an existing longer ban
                party.npc_fail[name] = time.time()    # NPC not reachable/visible: back off
            log(m.a, f"找不到 {name}，10 分钟内不再去这个 NPC")
    return False


def group_cleanup(m, party):
    """After a turn-in: everyone equips upgrades, leader shares gear, group sells junk."""
    party.cleanup = False
    import items as I
    bags = {mem.name: mem.bag_items() for mem in party.members}
    new_gear = any(I.is_equipment(I.info(m.a, it["id"])) and it["id"] not in party.assigned.get(n, set())
                   for n, b in bags.items() for it in b.get("items", []))
    tight = any(b.get("slots_free", 16) < 6 for b in bags.values()) or getattr(party, "force_sell", False)
    party.force_sell = False
    if not new_gear and not tight:
        return                                   # nothing to sort out — keep questing
    got = party.grab_followers()
    try:
        if new_gear:
            for mem in party.members:
                mem.equip_upgrades()
            S.distribute_gear(m, party)
        if not has_mage(party):          # 没有法师：从战利品里分配食物和水（不再找 NPC 买）
            S.share_consumables(m, party)
    finally:
        party.release(got)
    junk = sum(len(mem.junk_ids()) for mem in party.members)
    if not tight and junk < 5:
        group_materials(m, party)                # nothing to sell yet — still route mats & craft
        return                                   # sell later, when bags fill up
    v = m.nearest_vendor()
    vs = [x for x in world.npcs_with_role(m.map, "vendor") if dist(x[1], party.anchor) < ZONE_RADIUS]
    if not vs:
        log(m.a, "附近还没发现商人，暂不清包")
        return
    rep_vs = [v for v in vs if "repair" in (world._mem["npcs"].get(f"{m.map}:{v[0]}", {}).get("roles") or [])]
    name, pos = min(rep_vs or vs, key=lambda v: dist(m.pos, v[1]))   # 优先能修理的商人
    if party.home and maybe_hearth(m, party, pos):
        m.status()
        vs2 = [x for x in world.npcs_with_role(m.map, "vendor") if dist(x[1], party.home) < 150]
        if vs2:
            name, pos = min(vs2, key=lambda v: dist(m.pos, v[1]))
    log(m.a, f"全队去商人 {name} 清理背包（{round(dist(m.pos, pos))} 码，{eta_txt(dist(m.pos, pos))}）")
    def sell_and_repair(mem, ent):
        try:
            P.buy_recipes(mem, ent)               # 顺便看看有没有用得上的配方
        except Exception as ex:   # noqa: BLE001
            log(mem.a, "recipe error:", repr(ex)[:80])
        j = mem.junk_ids()
        if not j:
            log(mem.a, f"在 {name} 没有可卖的东西")
        mem.sell_at(name)
        if "repair" in (ent.get("roles") or []) and getattr(mem, "_needs_repair", False):
            r = mem.a.call("repair", target=ent["id"])     # 只在死过之后修理（耐久主要在死亡时损失）
            mem._needs_repair = False
            log(mem.a, f"修理装备 @ {name}:", str(r)[:80])
    party.at_npc(name, pos, sell_and_repair)
    group_materials(m, party)                     # 材料交给对应的制作者，然后制作
    group_bank(m, party)                          # 卖完还满：去银行存仓


def has_mage(party):
    return any(x.cls == "mage" for x in party.members)


def short_on_supplies(party):
    """No mage in the party and someone is low on food/water."""
    if has_mage(party):
        return False
    def low(x):
        f, d = supply_need(x)          # shortfall vs SUPPLY_TARGET (15)
        return (f >= 10 or d >= 10) and x.bag_items().get("money", 0) >= 50
    return any(low(x) for x in party.members)


def group_resupply(m, party):
    """Party without a mage: go to a food vendor together and everyone buys food/water."""
    party.last_resupply = time.time()
    vendors = [v for v in world.npcs_with_role(m.map, "vendor") if dist(v[1], party.anchor) < ZONE_RADIUS]
    known = getattr(party, "food_vendors", None)
    if known is None:
        known = party.food_vendors = {}
    # known food vendors first, then untested ones, nearest first
    vendors = [v for v in vendors if known.get(v[0]) is not False]
    vendors.sort(key=lambda v: (not known.get(v[0]), dist(m.pos, v[1])))
    for name, pos in vendors[:4]:
        log(m.a, f"全队去 {name} 买水和面包")
        res = party.at_npc(name, pos, lambda mem, ent: buy_supplies(mem, ent))
        sells = any(res.values())
        known[name] = sells
        if sells:
            return True
    log(m.a, "附近没找到卖食物和水的商人")
    return False


# 学技能的先后：输出/保命/治疗核心技能优先，便利类（造水造面包、被动）最后
SPELL_PRIORITY = {
    "mage": ["Frostbolt", "Fire Blast", "Fireball", "Arcane Missiles", "Frost Nova", "Polymorph",
             "Counterspell", "Frost Armor", "Arcane Intellect", "Conjure Water", "Conjure Food"],
    "priest": ["Power Word: Shield", "Lesser Heal", "Renew", "Heal", "Shadow Word: Pain", "Smite",
               "Power Word: Fortitude", "Psychic Scream", "Mind Blast", "Inner Fire", "Fade"],
    "paladin": ["Seal of Righteousness", "Judgement", "Holy Light", "Blessing of Might", "Devotion Aura",
                "Hammer of Justice", "Divine Protection", "Purify", "Lay on Hands"],
    "warrior": ["Heroic Strike", "Rend", "Thunder Clap", "Charge", "Hamstring", "Overpower",
                "Battle Shout", "Victory Rush", "Parry"],
    "rogue": ["Sinister Strike", "Eviscerate", "Backstab", "Gouge", "Evasion", "Kick", "Slice and Dice",
              "Sprint", "Pick Pocket"],
}


def spell_rank_key(cls, name):
    lst = SPELL_PRIORITY.get(cls, [])
    return lst.index(name) if name in lst else len(lst)


def train_fn(party):
    def fn(mem, ent):
        if mem.name not in party.to_train:
            return None
        mem._train_try = time.time()                 # never loop on a bad trainer
        lst = mem.a.call("train", target=ent["id"])
        if not isinstance(lst, dict) or lst.get("error"):
            return None
        cands = [sp for sp in lst.get("learnable", []) if sp.get("req_level", 0) <= mem.level]
        cands.sort(key=lambda sp: (spell_rank_key(mem.cls, sp.get("name")), sp.get("cost", 0)))
        ids = [sp.get("spell") or sp.get("id") for sp in cands]
        if ids:                                     # server learns in this order until money runs out
            r = mem.a.call("train", target=ent["id"], spells=ids)
            learned = [x.get("name") for x in (r.get("learned") or [])] if isinstance(r, dict) else r
            skipped = [x.get("name") for x in (r.get("skipped") or [])] if isinstance(r, dict) else []
            log(mem.a, f"学习技能 {learned}" + (f"；钱不够没学：{skipped}" if skipped else ""))
            mem._spells_t = 0
        party.trained[mem.name] = mem.level
        party.save()
        return ids
    return fn


def missing_spells(x):
    """Class spells x could learn at its level but doesn't know: [(priority, cost, name)]."""
    spells = (_TRAIN_SPELLS.get(x.cls.capitalize()) or {}).get("spells") or []
    known = {(sp.get("name"), sp.get("rank")) for sp in x.spells()}
    return sorted((spell_rank_key(x.cls, sp["name"]), sp["cost_copper"], sp["name"]) for sp in spells
                  if sp.get("level", 99) <= x.level and (sp.get("name"), sp.get("rank")) not in known
                  and sp.get("rank") != "Passive")


def class_reserve(x):
    """P20: copper to keep for class spells — everything still missing up to level+2 (the next
    trainer visit). Professions, recipes and tools only spend what's above this."""
    spells = (_TRAIN_SPELLS.get(x.cls.capitalize()) or {}).get("spells") or []
    known = {(sp.get("name"), sp.get("rank")) for sp in x.spells()}
    return sum(sp.get("cost_copper") or 0 for sp in spells
               if sp.get("level", 99) <= x.level + 2 and (sp.get("name"), sp.get("rank")) not in known
               and sp.get("rank") != "Passive")


def give_gold(giver, receiver, amount):
    """Trade copper from giver to receiver (both nearby)."""
    from actions import trade as _tr  # noqa: F401  (same locking convention)
    for mem in (giver, receiver):
        if not mem.lock.acquire(timeout=20):
            if mem is receiver:
                giver.lock.release()
            return False
    try:
        giver.status()
        goto(receiver.a, *giver.pos, tol=3)
        gid = next((e["id"] for e in receiver.look(limit=30) if e["name"] == giver.name), None)
        rid = next((e["id"] for e in giver.look(limit=30) if e["name"] == receiver.name), None)
        if not gid or not rid:
            return False
        giver.a.call("interact", target=rid)
        time.sleep(1)
        receiver.a.call("interact", target=gid)
        for _ in range(6):
            time.sleep(1)
            if giver.a.call("trade_status").get("window_open"):
                break
        else:
            giver.a.call("trade_cancel")
            return False
        giver.a.call("trade_offer_gold", amount=int(amount))
        _MONEY_CTX.setdefault(giver.a.n, []).append(("凑钱给队友", f"→ {receiver.name}"))
        _MONEY_CTX.setdefault(receiver.a.n, []).append(("队友凑钱", f"← {giver.name}"))
        time.sleep(1.2)
        giver.a.call("trade_accept")
        time.sleep(0.5)
        receiver.a.call("trade_accept")
        time.sleep(2)
        ok = not giver.a.call("trade_status").get("trading")
        if not ok:
            giver.a.call("trade_cancel")
        log(giver.a, f"[凑钱] 给 {receiver.name} {amount} 铜学技能:", "OK" if ok else "失败")
        return ok
    finally:
        giver.lock.release()
        receiver.lock.release()


TRAIN_PRIORITY = {"rogue": 0, "mage": 0, "warlock": 1, "hunter": 1, "warrior": 2, "druid": 3,
                  "shaman": 3, "paladin": 4, "priest": 5}   # 凑钱学技能的先后（数字小的先）


def pool_money_for_training(party):
    """队友凑钱：谁的核心技能差钱，就由钱多的队友补上差额（自己也要学的先留够自己的）。"""
    plans = []
    for x in party.members:
        ms = missing_spells(x)
        if ms:
            plans.append((ms[0][0], x, ms[0][1]))
    if not plans:
        return False
    # 钱先给输出公认高的职业（潜行者、法师……），治疗和坦克排后面；同一档再看技能重要程度
    plans.sort(key=lambda p: (TRAIN_PRIORITY.get(p[1].cls, 9), p[0]))
    money = {y.name: y.bag_items().get("money", 0) for y in party.members}
    keep = {y.name: (missing_spells(y)[0][1] if missing_spells(y) else 0) for y in party.members}
    for _pri, x, cost in plans:
        short = cost - money[x.name]
        if short <= 0:
            continue
        donors = sorted((y for y in party.members if y is not x), key=lambda y: -(money[y.name] - keep[y.name]))
        spare_total = sum(max(0, money[y.name] - keep[y.name]) for y in donors)
        if spare_total < short:
            first = plans[0][1] is x
            if not (first and sum(money[y.name] for y in donors) >= short):
                continue
            keep = {k: 0 for k in keep}          # 最重要的一位（输出职业优先）：大家把钱都凑给他
        for y in donors:
            give = min(short, max(0, money[y.name] - keep[y.name]))
            if give > 0 and give_gold(y, x, give):
                money[y.name] -= give
                money[x.name] += give
                short -= give
            if short <= 0:
                break
        if short <= 0:
            log(x.a, f"[凑钱] 队友帮 {x.name} 凑够 {cost} 铜去学技能")
            return True
    return False


_TRAIN_SPELLS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "..", "guide", "data", "trainers.json")))


def can_afford_training(x):
    """Cheapest not-yet-known class spell for x's level vs x's money (guide's trainer price list).
    Returns (affordable, cheapest_cost)."""
    spells = (_TRAIN_SPELLS.get(x.cls.capitalize()) or {}).get("spells") or []
    known = {(sp.get("name"), sp.get("rank")) for sp in x.spells()}
    costs = [sp["cost_copper"] for sp in spells
             if sp.get("level", 99) <= x.level and (sp.get("name"), sp.get("rank")) not in known]
    if not costs:
        return False, 0                        # nothing new to learn at this level
    cheapest = min(costs)
    return x.bag_items().get("money", 0) >= cheapest, cheapest


def group_train(m, party):
    """Whole group visits the class trainer of any member who is missing spells for their level
    and can pay for at least one (teammates chip in if needed). Each member at most every 10 min."""
    need = []
    for x in party.members:
        if time.time() - getattr(x, "_train_try", 0) < 600:
            continue
        ms = missing_spells(x)
        if not ms:
            party.trained[x.name] = x.level
            continue
        cheapest = min(c for _p, c, _n in ms)
        if x.bag_items().get("money", 0) >= cheapest:
            need.append(x)
        elif time.time() - getattr(x, "_poor_log", 0) > 600:
            x._poor_log = time.time()
            log(x.a, f"缺技能 {[n for _p, _c, n in ms][:4]}，最便宜 {cheapest} 铜，现有 "
                     f"{x.bag_items().get('money', 0)} 铜")
            if time.time() - getattr(party, "_pool_t", 0) > 600:
                party._pool_t = time.time()
                got = party.grab_followers()
                try:
                    if pool_money_for_training(party):
                        need.append(x)
                finally:
                    party.release(got)
    if not need:
        return False
    need.sort(key=lambda y: missing_spells(y)[0][0] if missing_spells(y) else 99)
    x = need[0]
    t = R.trainer_for(x)
    if not t:
        x._train_try = time.time()
        return False
    party.to_train = {y.name for y in need if R.trainer_for(y) and R.trainer_for(y)["npc"] == t["npc"]}
    log(m.a, f"全队去训练师 {t['npc']}（{'/'.join(party.to_train)} 缺技能：{[n for _p, _c, n in missing_spells(x)][:4]}）")
    res = party.at_npc(t["npc"], (t["x"], t["y"], t["z"]), train_fn(party)) or {}
    for y in party.members:
        if y.name in party.to_train and res.get(y.name) is None:
            y._train_try = time.time() - 480              # 没走到训练师（被打断）：2 分钟后再去
    party.save()
    return True


def follow_route(m, party):
    """Execute the current step of the guide route. Returns True if the tick was used."""
    i, s = R.current(party)
    party.route_area = None
    if s is None:
        return False
    act = s.get("action")
    if getattr(party, "last_step", None) != i:
        party.last_step = i
        log(m.a, R.describe(i, s))
    pos = R.at(s)
    if pos is not None and (pos[2] is None or pos[2] == 0.0):
        pos = (pos[0], pos[1], m.pos[2])          # guide point without height: use ours
    if pos is None and act in ("accept", "turnin", "travel"):
        R.note_try(party, i, s)
        return False
    if act in ("accept", "do") and R.too_low(party, s):
        party.route_tries[i] = party.route_tries.get(i, 0)   # wait: grind instead
        return False
    if act == "accept":
        R.note_try(party, i, s)
        if pos and dist(m.pos, pos) > 30 and maybe_hearth(m, party, pos):
            return True
        party.at_npc(s["npc"], pos, accept_fn(party))
        return True
    if act == "turnin":
        if not turnin_ready(party, s["quest_id"]):   # teammates still working on it: keep going
            return False
        R.note_try(party, i, s)
        if pos and maybe_hearth(m, party, pos):
            return True
        res = party.at_npc(s["npc"], pos, turnin_accept_fn(party))
        if any(res.values()):
            party.route_done.add(s["quest_id"])
            party.cleanup = True
            party.focus = None
            party.save()
        return True
    if act == "travel":
        R.note_try(party, i, s)
        log(m.a, f"全队前往 {s.get('to')}（{s.get('hub', '')}）")
        party.gather(pos)
        party.anchor = pos
        party.explore_r = 60
        return True
    if act == "do":
        # a lower-level unfinished quest in anyone's log comes first
        lows = []
        for mem in party.members:
            for q in Q.quest_log(mem):
                if q.get("status") == "incomplete" and q.get("objectives_progress") \
                        and party.skip_focus.get(q["id"], 0) < time.time() \
                        and (q.get("level") or 99) < (s.get("level") or 99):
                    lows.append(q)
        lag = {k: v for k, v in lagging_quests(party).items() if not quest_too_hard(party, k)}
        lows = [q for q in lows if not quest_too_hard(party, q["id"])]
        if quest_too_hard(party, s.get("quest_id")) and not lag and not lows:
            hard = quest_too_hard(party, s.get("quest_id"))
            log_every(m.a, f"high:{s.get('quest')}", 300,
                      f"路线任务 [{s.get('quest')}] 的怪 {hard[0]} 有 {hard[1]} 级，太高，先刷怪升级")
            party.skip_focus[s.get("quest_id")] = time.time() + 1200
            return False
        if lag:
            qid = min(lag, key=lambda k: (lag[k][0], k))
            if party.focus != qid:
                log(m.a, f"先帮队友补落后的任务 [{lag[qid][1]}]")
            party.focus = qid
            party.route_area = None
            return False
        if lows:
            low = min(lows, key=lambda q: (q.get("level") or 99, q["id"]))
            if party.focus != low["id"]:
                log(m.a, f"先做低等级任务 [{low['title']}]（{low.get('level')} 级），路线第 {i} 步稍后")
            party.focus = low["id"]
            party.route_area = None
            return False
        if party.skip_focus.get(s.get("quest_id"), 0) >= time.time():
            # P16：路线任务在退避中（刷新点落空/走不到），不要每轮重新把它设为目标，
            # 交给 pick_focus 选别的任务；没有就走下面的刷怪兜底
            if party.focus == s.get("quest_id"):
                party.focus = None
            return False
        party.focus = s["quest_id"]
        party.route_area = s.get("at")
        if party.route_area and dist(m.pos, pos) > (party.route_area.get("radius") or 60) + 20:
            R.note_try(party, i, s)
            log(m.a, f"全队前往 [{s['quest']}] 目标区域（{round(dist(m.pos, pos))} 码，{eta_txt(dist(m.pos, pos))}）")
            party.gather(pos)
            return True
        return False          # fall through: the focus/hunt logic does the killing
    if act == "grind":
        party.route_area = s.get("at")
        if pos and dist(m.pos, pos) > (party.route_area.get("radius") or 60) + 20:
            log(m.a, f"全队去刷怪点（{s.get('target') or '附近的怪'}，刷到 {s.get('until_level')} 级）")
            party.gather(pos)
            return True
        return False
    return False


def pick_focus(m, party):
    """Choose one quest to work on: the incomplete quest most members share."""
    count = {}
    titles = {}
    for mem in party.members:
        for q in Q.quest_log(mem):
            if q.get("status") == "incomplete" and q.get("objectives_progress") \
                    and party.skip_focus.get(q["id"], 0) < time.time():
                count[q["id"]] = count.get(q["id"], 0) + 1
                titles[q["id"]] = q["title"]
    for k in list(count):
        hard = quest_too_hard(party, k)
        if hard:
            count.pop(k)
            if time.time() - party.__dict__.setdefault("_hard_log", {}).get(k, 0) > 600:
                party._hard_log[k] = time.time()
                log(m.a, f"[{titles.get(k)}] 的怪 {hard[0]} 有 {hard[1]} 级，太高，等队伍升级再做")
    if not count:
        return None
    lag0 = lagging_quests(party)
    if party.focus in count and (not lag0 or party.focus in lag0):
        return party.focus                       # keep the focus unless a teammate needs help
    if not count:
        return None
    levels = {q["id"]: q.get("level", 1) for mem in party.members for q in Q.quest_log(mem)}
    # 职业任务优先：谁的职业任务，全队先帮他做（即使只有一个人持有）
    cls_of = {q["id"]: (Q.guide().get(q["id"]) or {}).get("required_classes", 0) for mem in party.members
              for q in Q.quest_log(mem)}
    # 先帮落后的队友；其次低等级任务优先；同等级里职业任务优先，再看共享人数
    lag = lagging_quests(party)
    party.focus = min(count, key=lambda k: (0 if k in lag else 1, levels.get(k, 1),
                                            0 if cls_of.get(k) else 1, -count[k], k))
    log(m.a, f"当前目标任务: [{titles[party.focus]}]（{count[party.focus]} 人共享）")
    return party.focus


def leader_tick(m, party):
    _PARTY_OF_LEADER[m.a.n] = party
    _PARTY_MIN_LVL["v"] = party_level(party)
    RC.ensure_roles(party)                       # 名单变化（重组/掉线/死亡/升级）就重新分配定位
    if common_tick(m, party):
        return
    if party.anchor is None:
        party.anchor = m.pos
    if party.resting - {m.name} and not low_level_mode(party):   # ≥10: wait for teammates eating/drinking
        time.sleep(2)
        return
    # 队员在战斗：队长过去帮忙，绝不自己走开
    for f in party.followers:
        att = [a for a in f.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 40]
        if f.st.get("combat") and att and f.st.get("life", {}).get("state") == "alive":
            a = min(att, key=lambda a: a.get("distance") or 99)
            if a.get("pos") and dist(m.pos, a["pos"]) <= 200:
                log(m.a, f"{f.name} 在战斗，队长过去帮忙：{a.get('name')}")
                m.fight(a["id"], timeout=45)
                m.loot_nearby(40)
            else:
                time.sleep(2)
            return
    # keep the group together
    far = [f for f in party.followers if f.st.get("pos") and f.st.get("life", {}).get("state") == "alive"
           and dist(m.pos, (f.st["pos"]["x"], f.st["pos"]["y"])) > 40]
    if far:
        # 队员掉队：最多等 25 秒，之后队长继续行动，不能永远原地等
        party.far_since = getattr(party, "far_since", None) or time.time()
        very_far = True                           # anyone > 40 yd: wait up to 3 min for them
        if time.time() - party.far_since < (180 if very_far else 25):   # 队员落后太多：队长停下来等
            time.sleep(2)
            return
        if time.time() - party.far_since < (182 if very_far else 27):
            log(m.a, "队员掉队太久，队长继续行动（队员会规划路线追上来）")
    else:
        party.far_since = None
    if not party.cleanup and time.time() - getattr(party, "last_bag_check", 0) > 60:
        party.last_bag_check = time.time()
        tight = [x.name for x in party.members if x.bag_items().get("slots_free", 16) < 3]
        # P24：能卖的不到 4 格时回城也卖不了多少钱；只有背包全满时才每 30 分钟回去一次（存仓）
        if tight:
            sell = {x.name: len(x.junk_ids()) for x in party.members if x.name in tight}
            full = [x.name for x in party.members if x.name in tight and x.bag_items().get("slots_free", 16) == 0]
            if not any(n >= 4 for n in sell.values()):
                if full and time.time() - getattr(party, "_full_trip", 0) > 1800:
                    party._full_trip = time.time()
                else:
                    log_every(m.a, "bagtight", 600, f"背包快满（{'/'.join(tight)}），但能卖的只有 "
                              f"{max(sell.values())} 格，先不回城")
                    tight = []
        if tight and time.time() - getattr(party, "last_cleanup_try", 0) > 120:
            log(m.a, f"背包快满（{'/'.join(tight)}），回城清理")
            party.cleanup = True
            party.force_sell = True
    if ensure_leader(m, party):                  # 游戏队长要和机器人的队长一致
        return
    if not party.cleanup and any(getattr(x, "_share_gear", False) for x in party.members) \
            and not any(x.st.get("combat") for x in party.members):
        for x in party.members:
            x._share_gear = False
        log(m.a, "队员拾取到别人能用的装备，队长马上分配")
        party.cleanup = True
    if party.cleanup:
        party.last_cleanup_try = time.time()
        return group_cleanup(m, party)
    # 有新技能先学（在快速打怪通道之前）
    if group_train(m, party):
        return
    # 生活职业 / 工具：只在顺路时做；手上有该做的任务时，任务优先
    if not _has_doable_quest(party) or getattr(party, "_prof_ok", 0) > time.time():
        if P.group_learn(m, party, party.at_npc):
            return
        if P.group_buy_tools(m, party, party.at_npc):
            return
        if P.group_weapon_master(m, party, party.at_npc):   # 武器大师：学会就能用上的武器
            return
    ents = m.look(limit=80)
    m.loot_nearby(30, ents)
    # fast path: keep killing visible quest mobs; re-plan at most every 15 s
    if party.cur_needs and time.time() - party.last_plan < 15:
        mobs = [e for e in ents if attackable(e) and e["id"] not in party.claimed and any(
            matches(e, k, n) for (k, n) in party.cur_needs if k != "object")]
        if mobs:
            return hunt(m, party, T.pick_target(mobs, ents, m.pos))
    party.last_plan = time.time()
    if bind_inn(m, party, ents):
        return
    if group_accept(m, party, ents):
        return
    if group_turn_in(m, party):
        return
    if group_fill_missing(m, party):
        return
    lvl = m.level
    if follow_route(m, party):
        return
    qid = party.focus if party.route_area else pick_focus(m, party)
    needs = party.needs_for(qid) if qid else {}
    party.cur_needs = needs
    # 1) quest objects in view
    for (kind, name) in needs:
        if kind in ("object", "collect"):
            objs = [e for e in ents if e.get("kind") == "object" and matches(e, kind, name)]
            if objs:
                o = min(objs, key=lambda e: e["distance"])
                party.at_npc(o["name"], o["pos"], lambda mem, ent: mem.a.call("use_object", target=ent["id"]))
                log(m.a, f"全队使用 {o['name']}")
                return
    # 2) focus-quest mobs in view
    mobs = [e for e in ents if attackable(e) and any(matches(e, k, n) for (k, n) in needs if k != "object")]
    if mobs:
        return hunt(m, party, T.pick_target(mobs, ents, m.pos))
    # 3) go where they were seen / guide area
    for (kind, name), (cnt, area) in needs.items():
        pts = []
        if kind == "kill":
            pts, _ = world.find(m.map, name, "mobs")
        else:
            for w in Q.item_words(name):
                pts, _ = world.find(m.map, w, "mobs")
                if pts:
                    break
        pts = [p for p in pts if dist(p, party.anchor) < ZONE_RADIUS]
        if kind == "kill":
            dbp = db_spawns(m.map, name)
            if 0 < len(dbp) <= 3:            # rare / named mob: its real DB spawn beats "where seen"
                pts = [p for p in dbp if dist(p, party.anchor) < ZONE_RADIUS * 2] or pts
                area = dict(area or {}, spawn_count=len(dbp))
        if not pts and area and area.get("x") is not None and area.get("map", m.map) == m.map:
            pts = [[area["x"], area["y"], area["z"]]]
        bad = party.bad_spots
        pts = [q for q in pts if bad.get((round(q[0]), round(q[1])), 0) < time.time()]
        pts = [[q[0], q[1], q[2] if len(q) > 2 and q[2] is not None else m.pos[2]] for q in pts]
        if pts:
            p = min(pts, key=lambda q: dist(m.pos, q))
            single = bool(area) and (area.get("spawn_count") == 1)
            if single and 3 < dist(m.pos, p) <= 40:
                # single spawn point (often indoors): look is line-of-sight limited, so walk
                # right onto the spot before deciding the target isn't there
                log(m.a, f"{name} 只有一个刷新点，走到刷新点上确认（可能在建筑里）")
                goto(m.a, *p, tol=2.5, timeout=60)
                return
            if single and dist(m.pos, p) <= 3.5:
                # 单刷新点稀有怪：服务器上还有很多别的玩家在抢，常常刚被杀。
                # 重生时间短（≤10 分钟）就守在刷新点等它刷出来，而不是走开再回来扑空。
                mob = name
                if kind != "kill":                        # 收集品：从攻略找掉落它的怪
                    for o in (Q.guide().get(qid) or {}).get("objectives") or []:
                        if o.get("target") == name:
                            src = [s for s in o.get("sources") or [] if s.get("kind") == "kill_loot"]
                            if src:
                                mob = src[0]["name"]
                rs = db_respawn(m.map, mob)
                camp = party.__dict__.setdefault("_camp", {})
                if rs and rs <= 600 and camp.get(qid, 0) < time.time() - (rs + 90) * 2:
                    camp[qid] = time.time()
                    log(m.a, f"{mob} 刚被别人杀了（重生 {round(rs / 60, 1)} 分钟），全队守在刷新点等它刷新")
                    t_end = time.time() + rs + 60
                    while time.time() < t_end and not party.stop:
                        es = m.look(limit=60)
                        tgt = [e for e in es if e["name"] == mob and e.get("alive", True)]
                        if tgt:
                            log(m.a, f"{mob} 刷新了，开打")
                            return hunt(m, party, tgt[0])
                        foes = [e for e in es if attackable(e) and e.get("distance", 99) < 25
                                and e.get("reaction") == "hostile"]
                        if m.st.get("combat") and foes:
                            return hunt(m, party, T.pick_target(foes, es, m.pos))    # 守点时有怪上来就打
                        time.sleep(5)
                        m.status()
                    log(m.a, f"守了 {round(rs / 60 + 1)} 分钟 {mob} 还没刷新（可能被别人抢先），先做别的")
            if dist(m.pos, p) <= (3.5 if single else 40):
                party.__dict__.setdefault("_detour", {}).pop(qid, None)     # 到了：下次再出发重新计数
                # we're at the spawn point and the target isn't here (rare / single spawn, or
                # killed by someone else): after 2 misses, park this quest for 15 min
                miss = party.__dict__.setdefault("spawn_miss", {})
                miss[qid] = miss.get(qid, 0) + 1
                if miss[qid] >= 2:
                    rs = db_respawn(m.map, name)
                    nmiss = party.__dict__.setdefault("_miss_n", {})
                    nmiss[qid] = nmiss.get(qid, 0) + 1
                    base = max(240, rs + 60) if rs else 900
                    park = min(1800, base * (2 ** (nmiss[qid] - 1)))     # 4 → 8 → 15 → 30 分钟
                    party.skip_focus[qid] = time.time() + park
                    party.focus = None
                    miss[qid] = 0
                    log(m.a, f"{name} 刷新点连续 2 次没找到（可能在等重生），这个任务 {round(park/60)} 分钟后再来，先做别的")
                    return
            if dist(m.pos, p) > 25:
                # 目标点很远：路上先把附近合适等级的怪打掉（每个任务最多绕 DETOUR_MAX 只，免得一直走不到）
                det = party.__dict__.setdefault("_detour", {})
                if dist(m.pos, p) > DETOUR_DIST and det.get(qid, 0) < DETOUR_MAX:
                    near = [e for e in ents if attackable(e) and e["distance"] < 40
                            and lvl - 1 <= (e.get("level") or 0) <= lvl + 2]
                    if near:
                        det[qid] = det.get(qid, 0) + 1
                        log(m.a, f"去 {name} 还有 {round(dist(m.pos, p))} 码，先打掉附近的怪（{det[qid]}/{DETOUR_MAX}）")
                        return hunt(m, party, T.pick_target(near, ents, m.pos))
                log(m.a, f"全队前往 {name} 刷新点 {[round(v) for v in p]}（{round(dist(m.pos, p))} 码，{eta_txt(dist(m.pos, p))}）")
                before = m.pos
                hop_toward(m, p)                     # 分段走，每段后检查队员
                m.status()
                if dist(before, m.pos) < 5:
                    bad[(round(p[0]), round(p[1]))] = time.time() + 600
                    log(m.a, f"{name} 刷新点走不到，10 分钟内换别的目标")
                    party.focus = None
                    party.skip_focus[qid] = time.time() + 600
                return
    # 4) no quest work: grind mobs near our level
    # P19：刷怪等级按队伍最低等级算。优先打 glv-1 … glv+2 的怪（低 2 级以上的怪经验只有同级的六成）；
    # 附近没有时先去 GRIND_TRIP 码内已知的同级刷怪点，找不到才退回 glv-3 … glv+1
    glv = min(x.level for x in party.members)
    near = [e for e in ents if attackable(e) and e["distance"] < 60]
    good = [e for e in near if glv - 1 <= (e.get("level") or 0) <= glv + 2]
    low = [e for e in near if glv - 3 <= (e.get("level") or 0) <= glv + 1]
    if good and (not needs or random.random() < 0.5):
        return hunt(m, party, T.pick_target(good, ents, m.pos))
    bad = party.bad_spots
    if not needs:
        areas = [a for a in party.__dict__.get("_bad_areas", []) if a[2] > time.time()]
        party._bad_areas = areas

        def in_bad_area(q):
            return any(dist(q, (a[0], a[1])) < AREA_AVOID for a in areas)

        def spots(lo, hi, ok):
            out = []
            for n, ps in world.mobs_in_level(m.map, lo, hi):
                ps = [q for q in ps if ok(q) and bad.get((round(q[0]), round(q[1])), 0) < time.time()
                      and not in_bad_area(q)]
                if ps:
                    out.append((n, ps))
            return out
        known = spots(glv - 1, glv + 2, lambda q: dist(q, m.pos) < GRIND_TRIP
                      or dist(q, party.anchor) < ZONE_RADIUS)
        if not known and low:
            return hunt(m, party, T.pick_target(low, ents, m.pos))
        known = known or spots(glv - 2, glv + 1, lambda q: dist(q, party.anchor) < ZONE_RADIUS)
        if known:
            name, pts = min(known, key=lambda k: min(dist(m.pos, p) for p in k[1]))
            p = min(pts, key=lambda q: dist(m.pos, q))
            if dist(m.pos, p) > 30:
                log_every(m.a, f"grind:{name}", 60, f"无任务，全队去刷 {name}（{round(dist(m.pos, p))} 码）")
                party.grind_center = None
                goto(m.a, *p, tol=10, timeout=150)
                return
            # P21：到了已知刷怪点，60 码内却没有合适的怪：这个点 10 分钟不来，在它附近探索
            bad[(round(p[0]), round(p[1]))] = time.time() + 600
            party.grind_center = (p[0], p[1], p[2] if len(p) > 2 and p[2] is not None else m.pos[2])
            log(m.a, f"{name} 刷怪点 {[round(v) for v in p[:2]]} 没有怪，10 分钟内换别的点，先在附近找")
            # P24：同一片 100 码内 10 分钟里落空 2 个点 → 整片 10 分钟不来（这些点共享同一批怪），
            # 下一个点从 150 码外选，也不在这片探索
            now = time.time()
            miss = [q for q in party.__dict__.get("_spot_miss", []) if now - q[2] < 600]
            miss.append((p[0], p[1], now))
            party._spot_miss = miss
            near_miss = [q for q in miss if dist(q, p) < 100]
            if len(near_miss) >= 2:
                cx = sum(q[0] for q in near_miss) / len(near_miss)
                cy = sum(q[1] for q in near_miss) / len(near_miss)
                party._bad_areas = areas + [(cx, cy, now + 600)]
                party._spot_miss = [q for q in miss if dist(q, (cx, cy)) >= 100]
                party.grind_center = None
                party.explore_r = 60
                log(m.a, f"附近 {len(near_miss)} 个刷怪点都没怪，整片区域 ({round(cx)}, {round(cy)}) "
                         f"10 分钟内不来，去 {AREA_AVOID} 码外的同级点")
                return
    elif low and random.random() < 0.5:
        return hunt(m, party, T.pick_target(low, ents, m.pos))
    ra = party.route_area
    if ra and ra.get("x") is not None:
        x, y, z = explore_point((ra["x"], ra["y"], ra.get("z") or m.pos[2]), ra.get("radius") or 60)
        log(m.a, f"在目标区域内搜索 ({round(x)}, {round(y)})")
        goto(m.a, x, y, z, tol=8, timeout=60)
        return
    gc = getattr(party, "grind_center", None)               # P21：刷怪点落空时在那附近探索
    if gc and party.explore_r >= 120:
        # P24：探索半径到上限还没找到怪：这片放弃 10 分钟，换回 anchor 附近探索
        party._bad_areas = party.__dict__.get("_bad_areas", []) + [(gc[0], gc[1], time.time() + 600)]
        party.grind_center = gc = None
        party.explore_r = 60
        log(m.a, "原刷怪区域探索到 120 码仍没有怪，这片 10 分钟内不再来，回 anchor 附近探索")
    x, y, z = explore_point(gc if gc and dist(gc, m.pos) < GRIND_TRIP else party.anchor, party.explore_r)
    party.explore_r = min(party.explore_r + 15, 120)        # 探索半径最大 120 码
    hop = dist(m.pos, (x, y))
    if hop > 60:                                            # 每次只走一小段，等队员跟上
        f = 60 / hop
        x, y = m.pos[0] + (x - m.pos[0]) * f, m.pos[1] + (y - m.pos[1]) * f
    log(m.a, f"全队探索 ({round(x)}, {round(y)}) 半径 {party.explore_r}")
    goto(m.a, x, y, z, tol=8, timeout=60)


def low_level_mode(party):
    """<10 and fighting non-elites: don't wait for teammates to finish eating/drinking."""
    return min(x.level for x in party.members) < 10


def wait_engaged(m, party, eid, timeout=12):
    """Ranged waits until a melee teammate is on the target (or the target took damage)."""
    t0 = time.time()
    melee = [x for x in party.members if x.cls in C.MELEE_CLASSES]
    while time.time() - t0 < timeout and party.target == eid:
        e = m.entity(eid)
        if not e or not e.get("alive", True):
            return False
        if (e.get("hp") or {}).get("pct", 100) < 100:
            return True
        for x in melee:
            p = x.st.get("pos")
            if p and dist((p["x"], p["y"]), e["pos"]) < 5 and x.st.get("combat"):
                return True
        time.sleep(0.8)
    return party.target == eid


def hunt(m, party, e):
    """Leader picks ONE target; the whole party kills it before the next.
    A melee member opens (the leader if melee, otherwise a melee follower); no melee → just go."""
    if not e:
        time.sleep(1)
        return
    party.target = e["id"]
    party.claimed.add(e["id"])
    log(m.a, f"集火 {e['name']} (lv{e.get('level')}, {e['distance']}码)")
    try:
        if m.cls in T.MELEE and T.choose_puller(party) is not None:
            T.pull(m, party, e)                           # 远程 DPS 先拉；没有远程 DPS 时坦克自己拉
        if m.cls not in C.MELEE_CLASSES and any(x.cls in C.MELEE_CLASSES for x in party.members):
            wait_engaged(m, party, e["id"], timeout=15)   # let the melee pull first
        m.fight(e["id"])
    finally:
        party.claimed.discard(e["id"])
        party.target = None
    m.loot_nearby(30)


# ---------------- followers ----------------
def follower_tick(m, party):
    if party.hold:
        time.sleep(1)
        return
    if common_tick(m, party):
        return
    if T.puller_tick(m, party):
        return
    if getattr(party, "pulling", None) and m.cls in T.MELEE:
        if time.time() - getattr(party, "pulling_t", 0) > 20:
            party.pulling = None                          # stale pull flag: never block melee
        else:
            time.sleep(0.8)                               # 近战等远程把怪拉过来
            return
    leader = party.leader
    lp = leader.st.get("pos")
    ents = m.look(limit=50)
    m.loot_nearby(30, ents)                    # everyone loots every corpse for their own quest items
    if party.target:
        # 集火：全队只打队长指定的这一只；远程等近战先贴上怪再出手
        if m.cls not in C.MELEE_CLASSES and any(x.cls in C.MELEE_CLASSES for x in party.members):
            if not wait_engaged(m, party, party.target):
                return
        m.fight(party.target, timeout=40)
        m.loot_nearby(30)
        return
    def _fighting(x):        # combat flag can be stale — require a real attacker close by
        return x.st.get("combat") and any((a.get("distance") or 99) <= 40 for a in x.st.get("attacker_details") or [])
    if _fighting(m) or _fighting(leader):
        if getattr(m, "_following", True):
            m.a.call("stop_follow")                    # 战斗中不跟随
            m._following = False
        time.sleep(0.5)
        return
    if lp and dist(m.pos, (lp["x"], lp["y"])) > 8:
        lid = next((e["id"] for e in m.look(limit=60) if e["name"] == leader.name), None)
        if lid and not party.target:
            m.a.call("follow", target=lid)              # 只在不打架的时候跟随
            m._following = True
        else:
            if dist(m.pos, (lp["x"], lp["y"])) > 60:
                _d = dist(m.pos, (lp['x'], lp['y']))
                log(m.a, f"离队长 {round(_d)} 码，规划路线追上队长（{eta_txt(_d)}）")
                goto(m.a, lp["x"], lp["y"], lp["z"], tol=8, timeout=60)        # full route (navmesh)
            else:
                goto(m.a, lp["x"], lp["y"], lp["z"], tol=6, timeout=15, max_legs=2)   # short catch-up
    time.sleep(0.8)


def run_member(m, party):
    m._party = party
    _PARTY_OF_LEADER[party.leader.a.n] = party
    _NAMES[m.a.n] = m.name
    while not party.stop:
        hot.tick_check()                    # apply code updates between ticks, never mid-action
        try:
            RC.check()                      # role files / party playbooks (owned by the agents)
        except Exception:   # noqa: BLE001
            pass
        tick = leader_tick if m is party.leader else follower_tick   # global lookup → reloaded code
        if party.hold and m is not party.leader:
            time.sleep(1)          # idle outside the lock so the leader can grab us
            continue
        try:
            with m.lock:
                tick(m, party)
        except Exception as ex:   # keep going on transient API errors
            log(m.a, "error:", repr(ex)[:200])
            traceback.print_exc(limit=4)
            time.sleep(5)


def start(parties):
    threads = []
    for p in parties:
        for m in p.members:
            t = threading.Thread(target=run_member, args=(m, p), daemon=True, name=m.name)
            t.start()
            threads.append(t)
    return threads


# ---------------- death handling (hot-patched onto Member) ----------------
import json as _json
import math as _math
import os as _os
_SH = _json.load(open(_os.path.join(_os.path.dirname(__file__), "spirit_healers.json")))


def _nearest_healer(map_id, x, y):
    c = [h for h in _SH if h["map"] == map_id]
    return min(c, key=lambda h: _math.dist((h["x"], h["y"]), (x, y))) if c else None


def _handle_death(self):
    """Dead → release. Ghost → corpse run; if the corpse can't be reached (height gap / repeated
    failures), resurrect at the nearest graveyard's Spirit Healer instead."""
    life = self.st.get("life", {})
    state = life.get("state")
    if state == "dead":
        self._needs_repair = True
        log(self.a, "死亡 —— 释放灵魂")
        self.a.call("release_spirit")
        self._corpse_fails = 0
        time.sleep(3)
        self.status()
        return True
    if state not in ("ghost", "spirit"):
        return False
    st = self.status()
    corpse = (st.get("life") or {}).get("corpse") or {}
    p = st.get("pos") or {}
    fails = getattr(self, "_corpse_fails", 0)
    gap = abs((corpse.get("z") or 0) - (p.get("z") or 0)) if corpse else 99
    hostile_near = 0
    if corpse:
        try:
            hostile_near = sum(1 for e in self.look(limit=60) if e.get("kind") == "creature"
                               and e.get("alive", True) and e.get("reaction") == "hostile"
                               and _math.dist(e["pos"][:2], (corpse["x"], corpse["y"])) < 25)
        except Exception:   # noqa: BLE001
            hostile_near = 0
    if hostile_near:
        log(self.a, f"尸体旁有 {hostile_near} 只敌对怪，不回尸体，去灵魂医者处复活")
        fails = 99
    if corpse and fails < 2 and gap < 20:
        goto(self.a, corpse["x"], corpse["y"], corpse["z"], tol=8, timeout=180)
        for _ in range(4):
            r = self.a.call("reclaim_corpse")
            if self.status().get("life", {}).get("state") == "alive":
                log(self.a, "已在尸体处复活")
                self._post_res = True
                return True
            time.sleep(6)
        self._corpse_fails = fails + 1
        return True
    # 尸体够不到：去墓地灵魂医者处复活
    h = _nearest_healer(st.get("map", 0), p.get("x", 0), p.get("y", 0))
    if not h:
        return True
    log(self.a, f"尸体够不到（高度差 {round(gap)}），去墓地灵魂医者处复活 ({round(h['x'])},{round(h['y'])})")
    goto(self.a, h["x"], h["y"], h["z"], tol=6, timeout=240)
    ent = next((e for e in self.look(limit=40) if "spirit_healer" in (e.get("roles") or [])
                or e.get("name") == "Spirit Healer"), None)
    if ent:
        goto(self.a, *ent["pos"], tol=3)
        r = self.a.call("resurrect_at_spirit_healer", target=ent["id"])
        log(self.a, "灵魂医者复活:", str(r)[:100])
        self._corpse_fails = 0
        self._post_res = True
    return True


import actions as _actions  # noqa: E402
_actions.Member.handle_death = _handle_death


def _fight(self, eid, timeout=75):
    return T.fight(self, eid, timeout, party=getattr(self, "_party", None))


_actions.Member.fight = _fight


# ---------------- death journal (hot-patched) ----------------
DEATHS = _os.path.join(_os.path.dirname(__file__), "deaths.jsonl")
_M = _actions.Member
if not hasattr(_M, "_raw_status"):
    _M._raw_status = _M.status            # keep the original once, re-wrap on every reload
    _M._raw_events = _M.events


_HIST = {}     # agent n → recent status samples from EVERY status call (walking code calls the API directly)


def _hist_add(n, st):
    if not (isinstance(st, dict) and st.get("pos")):
        return
    h = _HIST.setdefault(n, [])
    h.append({"t": time.time(), "hp": st.get("hp_pct"), "z": st["pos"].get("z"),
              "pos": [round(st["pos"]["x"], 1), round(st["pos"]["y"], 1), round(st["pos"]["z"], 1)],
              "att": [(a.get("name"), round(a.get("distance") or 0)) for a in st.get("attacker_details") or []],
              "swim": st.get("swimming"), "breath": st.get("breath"),
              "combat": st.get("combat"), "state": (st.get("life") or {}).get("state")})
    del h[:-80]


def _status_hist(self):
    st = _M._raw_status(self)             # the API wrapper already recorded it in _HIST
    h = _HIST.get(self.a.n) or []
    self._hist = h
    if h and isinstance(st, dict) and st.get("pos"):
        if h[-1]["state"] == "dead" and not getattr(self, "_death_logged", False):
            self._death_logged = True
            _record_death(self, st)
        elif h[-1]["state"] == "alive":
            self._death_logged = False
    return st


def _events_hist(self):
    evs = _M._raw_events(self)
    eh = self.__dict__.setdefault("_evhist", [])
    eh.extend((time.time(), e) for e in evs)
    del eh[:-60]
    return evs


def _death_cause(hist, st):
    recent = [x for x in hist if time.time() - x["t"] < 60]
    att = {}
    for x in recent:
        for name, d in x["att"]:
            if d <= 60:
                att[name] = att.get(name, 0) + 1
    if not att:                     # nothing in the last minute: whoever had us in combat last
        for x in reversed(hist[-20:]):
            if x["att"]:
                att = {name: 1 for name, _d in x["att"]}
                break
    if recent and any(x.get("swim") for x in recent[-5:]):
        return "溺水" if not att else f"水中被击杀：{', '.join(att)}"
    zs = [x["z"] for x in recent[-6:] if x.get("z") is not None]
    if zs and max(zs) - zs[-1] > 15 and not att:
        return f"摔死（高度下降 {round(max(zs) - zs[-1])} 码）"
    if att:
        n = max((len([a for a in x["att"] if a[1] <= 40]) for x in recent), default=0)
        tag = "，被围攻" if n >= 2 else ""
        return f"被 {', '.join(att)} 击杀{tag}"
    if recent and all(not x.get("combat") for x in recent) and len(recent) >= 3:
        return "未知（死前一分钟没有战斗记录：可能是离线/掉线期间死亡）"
    if len(recent) <= 1:
        return "未知（死前没有状态记录：可能在掉线或长时间等待中死亡）"
    return "未知"


def _record_death(m, st):
    party = getattr(m, "_party", None)
    lvl = st.get("level_num")
    recent_att = [a for x in getattr(m, "_hist", [])[-10:] for a in x["att"]]
    names = {a[0] for a in recent_att}
    lv = {}
    if party:
        for e in m.look(limit=40) if False else []:
            pass
    rec = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"), "name": m.name, "cls": m.cls, "level": lvl,
        "zone": st.get("zone"), "map": st.get("map"), "pos": (getattr(m, "_hist", [{}])[-1] or {}).get("pos"),
        "cause": _death_cause(getattr(m, "_hist", []), st),
        "attackers": sorted(names),
        "hp_last_30s": [x["hp"] for x in getattr(m, "_hist", []) if time.time() - x["t"] < 60],
        "events": [e for t, e in getattr(m, "_evhist", []) if time.time() - t < 45][-15:],
        "focus_quest": getattr(party, "focus", None) if party else None,
        "route_step": getattr(party, "route_i", None) if party else None,
        "party": [{"name": x.name, "hp": x.st.get("hp_pct"), "state": (x.st.get("life") or {}).get("state"),
                   "dist": round(dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"]))) if x.st.get("pos") else None}
                  for x in (party.members if party else []) if x is not m],
    }
    with open(DEATHS, "a", encoding="utf-8") as f:
        f.write(_json.dumps(rec, ensure_ascii=False) + "\n")
    log(m.a, f"[死亡记录] {rec['cause']}（lv{lvl} {rec['zone']}）")


_M.status = _status_hist
_M.events = _events_hist


# ---------------- heal statistics (hot-patched) ----------------
import stats as _stats
_il.reload(_stats)
if not hasattr(_M, "_raw_cast"):
    _M._raw_cast = _M.cast


def _cast_stats(self, name, target=None):
    ok = _M._raw_cast(self, name, target)
    if ok and name in (C.HEALS.get(self.cls) or []) and name != "Power Word: Shield":
        try:
            sp = self.spell(name)
            tgt = self
            party = getattr(self, "_party", None)
            if target and party:
                info = self.a.call("party") if False else None
            _stats.record_heal(self, name, (sp or {}).get("id"), tgt.name, tgt.cls, tgt.level,
                               tgt.st.get("hp_pct"))
        except Exception:   # noqa: BLE001
            pass
    return ok


_M.cast = _cast_stats


# ---------------- bag cleanup rules (hot-patched) ----------------
_ITEM_CLASS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "item_class.json")))
COOK_MAT_WORDS = ("Meat", "Egg", "Flank", "Haunch", "Rib", "Wing", "Leg", "Tail", "Fin", "Claw",
                  "Snout", "Steak", "Clam", "Fish", "Spice", "Venison", "Mutton")   # everyone cooks
KEEP_WORDS = ("Hearthstone",)
QUEST_KEEP = set()


def _quest_items(m):
    names = set()
    for q in Q.quest_log(m):
        for o in q.get("objectives_progress") or []:
            if o.get("type") == "collect" and o.get("name"):
                names.add(o["name"])
    return names


def _junk_ids(self, keep_ids=()):
    """Sell: grey items, white/green gear nobody can use (see items rules), and white trade goods /
    materials that no current quest needs. Keep food, drink, conjured items, quest items, Hearthstone."""
    import items as I
    import classes as CC
    inv = self.bag_items()
    keep_names = _quest_items(self)
    party = getattr(self, "_party", None)
    if party:
        for x in party.members:
            keep_names |= _quest_items(x)
    eq = None
    junk = []
    for it in inv.get("items", []):
        n = it["name"]
        if it["id"] in keep_ids or n in keep_names or any(w in n for w in KEEP_WORDS):
            continue
        if n.startswith("Conjured") or any(w in n for w in CC.FOOD_WORDS + CC.DRINK_WORDS):
            continue
        if it.get("quality") == 0:
            junk.append(it["id"])
            continue
        inf = I.info(self.a, it["id"]) or {}
        if inf.get("bind") == "quest" or inf.get("class") == "quest":
            continue
        if I.is_equipment(inf):
            eq = eq or self.a.call("equipment")
            worn = {v.get("id") for v in eq.get("slots", {}).values()}
            if it["id"] in worn or I.upgrade_value(self.a, self.cls, self.level, eq, inf) > 0:
                continue
            q = inf.get("quality_id", 1)
            if q <= 1 or (q == 2 and (inf.get("required_level") or 0) < 10):
                junk.append(it["id"])
            continue
        icls = _ITEM_CLASS.get(str(it["id"]))
        if icls == 7:
            # 生活职业材料：队伍里有人的专业用得上就全部保留（交给制作者 / 存银行 / 以后拍卖），
            # 没人用得上的商业材料才卖给商人
            if MAT.category(n) or any(w in n for w in COOK_MAT_WORDS) or (inf.get("sell_price") or 0) == 0:
                continue
            junk.append(it["id"])
            continue
        if icls == 12:
            continue                        # 12 = 任务物品: keep
        if inf.get("quality_id", 1) <= 1 and (inf.get("sell_price") or 0) > 0:
            junk.append(it["id"])           # white misc / consumables nobody needs
    return junk


_M.junk_ids = _junk_ids


# ---------------- bank (hot-patched) ----------------
_BANKERS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "bankers.json")))


def _bankable(mem):
    """Items worth keeping but not needed in the bags right now."""
    import items as I
    import classes as CC
    keep = _quest_items(mem)
    out = []
    eq = mem.a.call("equipment")
    worn = {v.get("id") for v in eq.get("slots", {}).values()}
    junk = set(mem.junk_ids())
    for it in mem.bag_items().get("items", []):
        n = it["name"]
        if it["id"] in junk or it["id"] in worn or n in keep or n == "Hearthstone" \
                or n.startswith("Conjured") or any(w in n for w in CC.FOOD_WORDS + CC.DRINK_WORDS):
            continue
        inf = I.info(mem.a, it["id"]) or {}
        if I.is_equipment(inf) and I.upgrade_value(mem.a, mem.cls, mem.level, eq, inf) > 0:
            continue                                   # will equip it
        out.append(it["id"])
    return out


def group_bank(m, party):
    """After selling, if bags are still nearly full, the group walks to the nearest banker."""
    tight = [x for x in party.members if x.bag_items().get("slots_free", 16) < 4]
    if not tight or not any(_bankable(x) for x in tight):
        return False
    here = m.pos
    bs = [b for b in _BANKERS if b["map"] == m.map]
    if not bs:
        return False
    b = min(bs, key=lambda b: _math.dist((b["x"], b["y"]), here[:2]))
    if _math.dist((b["x"], b["y"]), here[:2]) > 2500:
        log(m.a, "最近的银行太远，暂不存仓")
        return False
    bd = _math.dist((b["x"], b["y"]), here[:2])
    if bd > 300:
        # P17：银行不在附近时，长途存仓每 30 分钟最多一次（卖过东西仍满时才走这里）
        last = getattr(party, "_far_bank_t", 0)
        if time.time() - last < 1800:
            if time.time() - getattr(party, "_far_bank_log", 0) > 600:
                party._far_bank_log = time.time()
                log(m.a, f"银行 {b['name']} 在 {round(bd)} 码外，30 分钟内去过一次，先不存仓")
            return False
        party._far_bank_t = time.time()
    log(m.a, f"背包卖完仍然快满，全队去银行 {b['name']} 存仓（{round(_math.dist((b['x'], b['y']), here[:2]))} 码）")

    def deposit(mem, ent):
        items = _bankable(mem)
        if not items:
            return 0
        mem.a.call("bank", target=ent["id"])
        n = 0
        for iid in items:
            r = mem.a.call("deposit", target=ent["id"], item=str(iid))   # schema wants a string
            if isinstance(r, dict) and r.get("error"):
                log(mem.a, "存仓失败:", r["error"][:80])
                break
            n += 1
        log(mem.a, f"存入银行 {n} 组")
        return n
    party.at_npc(b["name"], (b["x"], b["y"], b["z"]), deposit)
    return True


# ---------------- rest: cook first, eat real food only (hot-patched) ----------------
def _rest(self, hp_th=55, mana_th=35):
    hp = self.st.get("hp_pct", 100)
    pw = self.st.get("power", {})
    low_mana = pw.get("type") == "mana" and pw.get("pct", 100) < mana_th
    if hp >= hp_th and not low_mana:
        return False
    if hp < hp_th and self.cls in C.HEALS and pw.get("pct", 0) > 30:
        for h in C.HEALS[self.cls][1:]:
            if self.cast(h):
                time.sleep(3)
                break
    if hp < hp_th and not self.st.get("combat") and MAT.use_bandage(self):
        self.status()                               # 绷带先回血，省食物
        hp = self.st.get("hp_pct", 100)
    try:
        P.cook_all(self)                            # 烹饪材料先做成食物
    except Exception as ex:   # noqa: BLE001
        log(self.a, "cook error:", repr(ex)[:80])
    items = self.bag_items().get("items", [])
    edible = [i for i in items if P.is_food(i)]
    used = False
    if hp < hp_th:
        food = [i for i in edible if not any(w in i["name"] for w in C.DRINK_WORDS)]
        if food:
            self.a.call("use_item", item=food[0]["id"])
            used = True
    if low_mana:
        drink = [i for i in edible if any(w in i["name"] for w in C.DRINK_WORDS)]
        if drink:
            self.a.call("use_item", item=drink[0]["id"])
            used = True
    for _ in range(12 if used else 6):
        if self.yield_now:
            return True
        time.sleep(2.5)
        st = self.status()
        if st.get("combat"):
            return True
        pw = st.get("power", {})
        if st.get("hp_pct", 100) > 90 and (pw.get("type") != "mana" or pw.get("pct", 100) > 85):
            break
    return True


_M.rest = _rest


def group_materials(m, party):
    """布/矿/草药/皮/附魔材料：同队直接交易，跨队在邮箱寄出；然后各自用学会的配方制作。"""
    from actions import trade
    got = party.grab_followers()
    try:
        MAT.hand_over(m, party, trade)
        MAT.mail_out(m, party)
        MAT.bandage_upkeep(m, party, trade)      # 每人一组绷带，没布的由队友赠送
        ts = [threading.Thread(target=MAT.craft_all, args=(x,), daemon=True) for x in party.members]
        [t.start() for t in ts]
        [t.join(75) for t in ts]
        MAT.share_products(m, party, trade)       # 成品分给队友
        share_bags(m, party, trade)               # 多余的背包给有空栏位的队友
        S.distribute_gear(m, party)               # 做出来的装备/武器按"谁穿上能提升"分配
    except Exception as ex:   # noqa: BLE001
        log(m.a, "materials error:", repr(ex)[:120])
    finally:
        party.release(got)


# ---------------- loot → equip upgrades immediately (hot-patched) ----------------
def _loot_nearby(self, radius=30, ents=None):
    """Loot every corpse around (any killer); equip anything better right away."""
    import items as I
    got_gear = False
    for e in (ents if ents is not None else self.look(limit=60)):
        if self.yield_now:
            break
        if e.get("kind") == "creature" and not e.get("alive", True) and e["distance"] <= radius \
                and e["id"] not in self.looted_ids:
            self.looted_ids.add(e["id"])
            goto(self.a, *e["pos"], tol=3)
            r = self.a.call("loot", target=e["id"])
            if isinstance(r, dict) and (r.get("items") or r.get("gold")):
                log(self.a, "loot:", [i.get("name") for i in r.get("items", [])], r.get("gold", ""))
                for it in r.get("items", []):
                    iid = it.get("id")
                    if iid and I.is_equipment(I.info(self.a, iid)):
                        got_gear = True
    if got_gear and (self.st.get("combat") or self.status().get("combat")):
        self._pending_equip = True             # can't change gear in combat — do it right after
        got_gear = False
    if got_gear or (getattr(self, "_pending_equip", False) and not self.st.get("combat")):
        self._pending_equip = False
        eq = self.a.call("equipment")
        for it in self.bag_items().get("items", []):
            inf = I.info(self.a, it["id"])
            if (self.name, it["id"]) in _M._cant_wear:
                cw = True                            # known: can't wear (proficiency / 2H conflict)
            else:
                cw = False
            if not cw and I.is_equipment(inf) and I.upgrade_value(self.a, self.cls, self.level, eq, inf) > 0:
                r = self.a.call("equip", item=it["id"])
                err = str(r.get("error")) if isinstance(r, dict) and r.get("error") else ""
                if err:
                    _M._cant_wear[(self.name, it["id"])] = "缺少熟练度" if "proficiency" in err else err[:40]
                    self._share_gear = True           # maybe a teammate can use it
                else:
                    log(self.a, f"拾取到更好的装备，立即装备 {it['name']}")
                eq = self.a.call("equipment")
            elif I.is_equipment(inf) and inf.get("bind") != "on_pickup" and not inf.get("stackable"):
                self._share_gear = True          # not for me → leader hands it to a teammate who can use it


_M.loot_nearby = _loot_nearby


# ---------------- warrior / paladin: keep a 1-hand + shield set (hot-patched) ----------------
SET_CLASSES = {"warrior", "paladin"}


def tank_set(m):
    """Best usable one-hand weapon and shield we own (bags + worn). Returns {slot: item}."""
    import items as I
    if m.cls not in SET_CLASSES:
        return {}
    eq = m.a.call("equipment")
    owned = list(m.bag_items().get("items", [])) + [v for v in (eq.get("slots") or {}).values() if v]
    best = {}
    for it in owned:
        inf = I.info(m.a, it.get("id"))
        if not inf or not I.can_use(m.cls, m.level, inf):
            continue
        kind = "shield" if inf.get("class") == "armor" and inf.get("subclass_id") == 6 else \
               "onehand" if inf.get("class") == "weapon" and inf.get("slot") in ("one_hand", "main_hand") else None
        if kind and (kind not in best or I.score(m.cls, inf) > I.score(m.cls, best[kind][1])):
            best[kind] = (it, inf)
    return {k: v[0] for k, v in best.items()}


_prev_junk = _M.junk_ids


def _junk_ids_keep_set(self, keep_ids=()):
    keep = {it["id"] for it in tank_set(self).values()} if self.cls in SET_CLASSES else set()
    return [i for i in _junk_ids(self, keep_ids) if i not in keep]


_M.junk_ids = _junk_ids_keep_set
_prev_bankable = _bankable


def _bankable(mem):  # noqa: F811 — redefine to keep the tank set in the bags
    keep = {it["id"] for it in tank_set(mem).values()} if mem.cls in SET_CLASSES else set()
    return [i for i in _prev_bankable(mem) if i not in keep]


def wear_tank_set(m, on):
    """on=True: one-hand + shield; on=False: back to the best two-hander."""
    import items as I
    if m.cls not in SET_CLASSES or getattr(m, "_set_on", False) == on:
        return
    if on:
        ts = tank_set(m)
        if "shield" not in ts:
            return
        for k in ("onehand", "shield"):
            if k in ts:
                m.a.call("equip", item=ts[k]["id"])
        m._set_on = True
        log(m.a, "换上单手武器 + 盾牌（多怪 / 精英）")
    else:
        eq = m.a.call("equipment")
        twoh = [it for it in m.bag_items().get("items", [])
                if (I.info(m.a, it["id"]) or {}).get("slot") == "two_hand"
                and I.can_use(m.cls, m.level, I.info(m.a, it["id"]))]
        if twoh:
            best = max(twoh, key=lambda it: I.score(m.cls, I.info(m.a, it["id"])))
            m.a.call("equip", item=best["id"])
            log(m.a, f"战斗结束，换回双手武器 {best['name']}")
        m._set_on = False


# ---------------- bags: equip right away, swap for bigger, share spares (hot-patched) ----------------
_BAGS = _json.load(open(_os.path.join(_os.path.dirname(__file__), "bag_sizes.json")))


def _bag_size(iid):
    v = _BAGS.get(str(iid))
    return v[0] if v and v[1] == 0 else 0          # subclass 0 = normal bag (not quiver / soul bag)


def equip_bags(m):
    """Put any bag we carry into an empty bag slot; replace a smaller EMPTY bag with a bigger one."""
    if m.st.get("combat"):
        return False
    spares = sorted((it for it in m.bag_items().get("items", []) if _bag_size(it["id"])),
                    key=lambda it: -_bag_size(it["id"]))
    if not spares:
        return False
    changed = False
    for it in spares:
        eq = m.a.call("equipment")
        slots = eq.get("bags") or []
        if any(b.get("empty") for b in slots):
            r = m.a.call("equip", item=it["id"])
            log(m.a, f"装上背包 {it['name']}（{_bag_size(it['id'])} 格）:", str(r)[:60])
            changed = True
            continue
        worn = [b for b in slots if not b.get("empty") and b.get("id")]
        small = min(worn, key=lambda b: _bag_size(b["id"]), default=None)
        if small and _bag_size(it["id"]) > _bag_size(small["id"]):
            r = m.a.call("unequip_bag", bag=small["id"])
            if not (isinstance(r, dict) and r.get("error")):
                m.a.call("equip", item=it["id"])
                log(m.a, f"换上更大的背包 {it['name']}（{_bag_size(it['id'])} 格）")
                changed = True
    return changed


def share_bags(m, party, trade_fn):
    """A bag we can't use goes to the teammate with an empty bag slot and the fewest slots."""
    for x in party.members:
        if not any(b.get("empty") for b in (x.a.call("equipment").get("bags") or [])):
            spare = [it for it in x.bag_items().get("items", []) if _bag_size(it["id"])]
            for it in spare:
                need = [y for y in party.members if y is not x and
                        any(b.get("empty") for b in (y.a.call("equipment").get("bags") or []))]
                if not need:
                    return
                y = min(need, key=lambda y: y.bag_items().get("slots_total", 16))
                if trade_fn(x, y, [it["id"]]):
                    log(m.a, f"[背包] {it['name']} {x.name} → {y.name}")
                    equip_bags(y)


# ---------------- keep the game party leader = our leader (hot-patched) ----------------
def ensure_leader(m, party):
    """The API has no 'promote': if the game's leader isn't ours, everyone leaves and we re-invite."""
    if time.time() - getattr(party, "_lead_check", 0) < 20:
        return False
    party._lead_check = time.time()
    if any(x.st.get("combat") for x in party.members):
        return False
    info = m.a.call("party")
    if not isinstance(info, dict):
        return False
    names = {x.get("name") for x in info.get("members") or []}
    want = {x.name for x in party.members}
    if info.get("in_party") and info.get("leader") == m.name and want <= names:
        want_m = loot_method_for(party)
        if info.get("loot_method") != want_m:
            m.a.call("set_loot_method", method=want_m)
            log(m.a, f"拾取方式 {info.get('loot_method')} → {want_m}"
                     f"（{'当前任务要收集怪物掉落，暂时自由拾取' if want_m == 'free_for_all' else '轮流拾取，均衡分配'}）")
        return False
    log(m.a, f"游戏队长是 {info.get('leader')}，重新组队让 {m.name} 当队长")
    got = party.grab_followers()
    try:
        for x in party.members:
            x.a.call("leave_party")
        time.sleep(2)
        for x in party.followers:
            m.a.call("invite", name=x.name)
        time.sleep(2)
        for x in party.followers:
            x.a.call("accept_invite")
        time.sleep(2)
        m.a.call("set_loot_method", method=loot_method_for(party))
        info = m.a.call("party")
        log(m.a, f"重新组队完成：队长 {info.get('leader') if isinstance(info, dict) else '?'}")
        party._regroup_n = getattr(party, "_regroup_n", 0) + 1   # → roles & plan are recomputed
    finally:
        party.release(got)
    return True


# ---------------- API call counters (hot-patched, for tuning) ----------------
import collections as _col
import mcp as _mcp
if not hasattr(_mcp.Agent, "_raw_call"):
    _mcp.Agent._raw_call = _mcp.Agent.call
_RATE = {"t0": time.time(), "calls": _col.defaultdict(_col.Counter), "lat": _col.defaultdict(float)}


# ---- per-character money ledger (bot/ledger.jsonl): every money change, with its likely cause ----
# No extra API calls: whenever an 'inventory' result shows a different amount of money, the
# difference is booked to the last money-relevant action this character did since the previous read.
MONEY_CAT = {"sell": "卖物品", "batch_sell": "卖物品", "buy": "购买", "buyback": "购买", "train": "学技能",
             "repair": "修理", "send_mail": "邮费/寄钱", "take_mail": "收邮件", "loot": "拾取",
             "complete_quest": "任务奖励", "trade_accept": "交易", "trade_offer_gold": "交易",
             "auction_sell": "拍卖", "auction_bid": "拍卖", "bank": "银行", "set_home": "旅店"}
_MONEY = {}            # agent n → last seen money
_MONEY_CTX = {}        # agent n → [(category, detail)] since last read
_NAMES = {1: "Linyeshone", 2: "Linyeshtwo", 3: "Linyeshthree", 4: "Linyeshfour", 5: "Linyeshfive"}
_LEDGER = _os.path.join(_os.path.dirname(__file__), "ledger.jsonl")


def _ledger_note(n, tool, args, res):
    cat = MONEY_CAT.get(tool)
    if cat:
        det = args.get("item") or args.get("spells") or args.get("quest") or args.get("to") or ""
        _MONEY_CTX.setdefault(n, []).append((cat, str(det)[:60]))
    if tool == "inventory" and isinstance(res, dict) and isinstance(res.get("money"), int):
        cur = res["money"]
        prev = _MONEY.get(n)
        _MONEY[n] = cur
        ctx = _MONEY_CTX.pop(n, [])
        if prev is None or cur == prev:
            return
        d = cur - prev
        # spending → the last spend-type action; income → the last income-type action
        spend = ("购买", "学技能", "修理", "邮费/寄钱", "拍卖", "交易", "旅店", "银行", "凑钱给队友")
        income = ("卖物品", "拾取", "任务奖励", "收邮件", "交易", "拍卖", "队友凑钱")
        pick = [c for c in ctx if c[0] in (spend if d < 0 else income)]
        cat, det = (pick[-1] if pick else (ctx[-1] if ctx else ("其他", "")))
        rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "name": _NAMES.get(n, str(n)), "delta": d,
               "money": cur, "cat": cat, "detail": det, "actions": [c[0] for c in ctx][-6:]}
        try:
            with open(_LEDGER, "a") as f:
                f.write(_json.dumps(rec, ensure_ascii=False) + "\n")
        except OSError:
            pass


def _counted_call(self, tool, **args):
    t = time.time()
    res = None
    try:
        res = _mcp.Agent._raw_call(self, tool, **args)
        return res
    finally:
        try:
            _ledger_note(self.n, tool, args, res)
            if tool == "status":
                _hist_add(self.n, res)
        except Exception:   # noqa: BLE001
            pass
        _RATE["calls"][self.n][tool] += 1
        _RATE["lat"][self.n] += time.time() - t
        if time.time() - _RATE["t0"] >= 60:
            out = {str(n): {"per_min": sum(c.values()), "busy_s": round(_RATE["lat"][n], 1),
                            "top": c.most_common(6)} for n, c in _RATE["calls"].items()}
            _json.dump({"window_s": round(time.time() - _RATE["t0"]), "agents": out},
                       open(_os.path.join(_os.path.dirname(__file__), "rates.json"), "w"), ensure_ascii=False)
            _RATE["t0"] = time.time()
            _RATE["calls"].clear()
            _RATE["lat"].clear()


_mcp.Agent.call = _counted_call


def _has_doable_quest(party):
    """An unfinished quest at or below party level + 2 that isn't being skipped."""
    low = min(x.level for x in party.members)
    for mem in party.members:
        for q in Q.quest_log(mem):
            if q.get("status") == "incomplete" and (q.get("level") or 99) <= low + 2 \
                    and party.skip_focus.get(q["id"], 0) < time.time():
                return True
    return False


def lagging_quests(party):
    """Quests where a teammate is behind: someone done & someone not, or held only by followers.
    Returns {quest_id: (level, title)}."""
    held = {}
    for mem in party.members:
        for q in Q.quest_log(mem):
            held.setdefault(q["id"], []).append((mem, q))
    out = {}
    for qid, lst in held.items():
        if party.skip_focus.get(qid, 0) >= time.time():
            continue
        inc = [mm for mm, q in lst if q.get("status") == "incomplete" and q.get("objectives_progress")]
        done = [mm for mm, q in lst if q.get("status") == "complete"]
        followers_only = all(mm is not party.leader for mm, _ in lst)
        if inc and (done or followers_only):
            q0 = lst[0][1]
            out[qid] = (q0.get("level") or 99, q0.get("title"))
    return out


# ---------------- equip upgrades, remembering why an item can't be worn (hot-patched) ----------------
if not hasattr(_M, "_cant_wear"):
    _M._cant_wear = {}    # survives hot reloads (lives on the class, not in this module)
_CANT_WEAR = _M._cant_wear          # (member name, item id) → reason


def _equip_upgrades(self):
    import items as I
    eq = self.a.call("equipment")
    for it in self.bag_items().get("items", []):
        key = (self.name, it["id"])
        if key in _CANT_WEAR:
            continue
        inf = I.info(self.a, it["id"])
        if not I.is_equipment(inf) or I.upgrade_value(self.a, self.cls, self.level, eq, inf) <= 0:
            continue
        r = self.a.call("equip", item=it["id"])
        err = str(r.get("error")) if isinstance(r, dict) and r.get("error") else ""
        if "proficiency" in err:
            _CANT_WEAR[key] = "缺少熟练度"
            log(self.a, f"{it['name']} 缺少武器熟练度，以后不再尝试装备")
        elif "conflicts" in err:
            _CANT_WEAR[key] = "与双手武器冲突"          # shields: handled by the 1H+shield set swap
        elif err:
            _CANT_WEAR[key] = err[:40]
        else:
            log(self.a, "equip", it["name"], str(r)[:60])
            eq = self.a.call("equipment")


_M.equip_upgrades = _equip_upgrades


_MOB_LV = _json.load(open(_os.path.join(_os.path.dirname(__file__), "mob_levels.json")))


def hop_toward(m, p, hop=60):
    """Leader long moves: walk at most `hop` yd along the route, so the party check runs between hops."""
    d = dist(m.pos, p)
    if d <= hop + 10:
        return goto(m.a, *p, tol=10, timeout=90)
    try:
        path = _lib._nav.find_path(m.map, m.pos, tuple(p)) if _lib._nav else None
    except Exception:   # noqa: BLE001
        path = None
    target = None
    if path:
        acc = 0
        for a, b in zip(path, path[1:]):
            acc += _math.dist(a[:2], b[:2])
            if acc >= hop:
                target = b
                break
    if target is None:
        f = hop / d
        target = (m.pos[0] + (p[0] - m.pos[0]) * f, m.pos[1] + (p[1] - m.pos[1]) * f, m.pos[2])
    return goto(m.a, *target, tol=6, timeout=45)


def party_level(party):
    """队伍等级：取平均值向下取整，不再只看最低的人（一个人低 1 级会把全队 10 级任务都判成太高）。"""
    lv = [x.level for x in party.members]
    return int(sum(lv) / len(lv)) if lv else 1


def quest_too_hard(party, qid):
    """Any kill target of this quest more than MOB_LEVEL_ABOVE (playbook, default 2) levels above
    the party level (see party_level)."""
    low = party_level(party)
    margin = getattr(RC.book(party), "MOB_LEVEL_ABOVE", 2)
    g = Q.guide().get(qid) or {}
    for o in g.get("objectives") or []:
        names = [o.get("target")] + [s.get("name") for s in (o.get("sources") or []) if s.get("kind") == "kill_loot"]
        for n in names:
            if n and (_MOB_LV.get(n) or 0) > low + margin:
                return n, _MOB_LV.get(n)
    return None


# ---------------- supervisor proposals P1 / P2 (hot-patched) ----------------
def _use_skill(self, eid, st):
    """P1: combo points aren't exposed by the API — reset our count on target change and when a
    finisher fails, and give failing spells a short cooldown so we don't spam them."""
    now = time.time()
    if getattr(self, "_combo_target", None) != eid:
        self._combo_target = eid
        self._combo = 0
    name, sp, cd_s = C.pick_spell(self, st, now, eid)
    if name:
        fails = self.__dict__.setdefault("_skill_fails", {})
        if self.cast(name, eid):
            fails.pop(name, None)
            C.mark_cast(self, name, sp, cd_s, eid, now)
            return
        cd = self.__dict__.setdefault("_cd", {})
        cd[name] = now + 1.5                       # failed: back off briefly
        if name == "Eviscerate":
            self._combo = 0                        # our combo count was wrong
        # P14: same skill failing again and again (e.g. rogue Sinister Strike code 26) → pause it
        # 10 s and log the context once so the cause can be checked (main hand / power / range).
        fails[name] = fails.get(name, 0) + 1
        if fails[name] >= 3:
            fails[name] = 0
            cd[name] = now + 10
            try:
                eq = self.a.call("equipment") or {}
                slots = eq.get("slots", {}) if isinstance(eq, dict) else {}
                mh = next((v.get("name") or v.get("id") for k, v in slots.items()
                           if "main" in str(k).lower() and isinstance(v, dict)), None)
                e = next((x for x in self.look(limit=10) if x["id"] == eid), {})
                pw = st.get("power") or {}
                last = self.__dict__.get("_skill_fail_log", 0)
                if now - last > 120:
                    self._skill_fail_log = now
                    log(self.a, f"[施法失败] {name} 连续 3 次失败，暂停 10 秒；主手={mh} "
                                f"{pw.get('type')}={pw.get('cur', pw.get('pct'))} 距离={e.get('distance')}")
            except Exception:   # noqa: BLE001
                pass
    self.a.call("attack", target=eid)


_M._use_skill = _use_skill


if not hasattr(_actions.Member, "_raw_events"):
    _actions.Member._raw_events = _actions.Member.events


def _events_watch(self):
    """P14: the server reports failed casts as events ("cast failed: Sinister Strike (code 26)"),
    while the cast call itself returned OK. Count them; 3 in a row → pause that skill 10 s and log
    the context (main hand, power) once every 2 min so the code's meaning can be checked."""
    evs = self._raw_events()
    for e in evs:
        if not (isinstance(e, str) and e.startswith("cast failed: ") and "(code " in e):
            continue
        sk = e[len("cast failed: "):].split(" (code ")[0]
        # cast 调用当时返回了成功，所以那一下已经被算成了一个连击点；服务器事后说失败了，就把它扣回来，
        # 免得攒到"5 点"去放 Eviscerate 结果 code 70（没有连击点）
        if sk == "Sinister Strike":
            self._combo = max(0, self.__dict__.get("_combo", 0) - 1)
        elif sk == "Eviscerate":
            self._combo = 0
        fails = self.__dict__.setdefault("_skill_fails", {})
        fails[sk] = fails.get(sk, 0) + 1
        if fails[sk] < 3:
            continue
        fails[sk] = 0
        self.__dict__.setdefault("_cd", {})[sk] = time.time() + 10
        if time.time() - self.__dict__.get("_skill_fail_log", 0) < 120:
            continue
        self._skill_fail_log = time.time()
        try:
            eq = self.a.call("equipment") or {}
            slots = eq.get("slots", {}) if isinstance(eq, dict) else {}
            mh = next((v.get("name") or v.get("id") for k, v in slots.items()
                       if "main" in str(k).lower() and isinstance(v, dict)), None)
            pw = self.st.get("power") or {}
            log(self.a, f"[施法失败] {e[13:70]} 反复出现，暂停 10 秒；主手={mh} "
                        f"{pw.get('type')}={pw.get('cur', pw.get('pct'))} 装备槽={list(slots)[:8]}")
        except Exception:   # noqa: BLE001
            pass
    return evs


_actions.Member.events = _events_watch

def post_res_recover(m, party):
    """P2: after resurrecting, recover to full before chasing the party through mob areas."""
    if not getattr(m, "_post_res", False):
        return False
    st = m.st
    pw = st.get("power") or {}
    full = st.get("hp_pct", 100) >= 90 and (pw.get("type") != "mana" or pw.get("pct", 100) >= 80)
    if full or st.get("combat"):
        m._post_res = False
        return False
    m.rest(95, 90)
    return True



# ---------------- casts with a cast time: don't interrupt ourselves (hot-patched) ----------------
# The cast API returns at once; the fight loop used to re-cast / move ~1 s later and cancel the
# spell ("Fireball (interrupted)"). After a successful cast we now wait out the cast time.
CAST_TIME = {   # spell → {rank number: seconds}; missing rank → last listed value
    "Fireball": {1: 1.5, 2: 2.0, 3: 2.5, 4: 3.0}, "Frostbolt": {1: 1.5, 2: 1.8, 3: 2.2, 4: 2.5},
    "Smite": {1: 1.5, 2: 2.0, 3: 2.5}, "Lesser Heal": {1: 1.5, 2: 2.0, 3: 2.5}, "Heal": {1: 3.0},
    "Greater Heal": {1: 3.0}, "Flash Heal": {1: 1.5}, "Mind Blast": {1: 1.5}, "Holy Light": {1: 2.5},
    "Polymorph": {1: 1.5}, "Arcane Missiles": {1: 3.0, 2: 4.0, 3: 5.0}, "Conjure Water": {1: 3.0},
    "Conjure Food": {1: 3.0}, "Shadow Bolt": {1: 1.7, 2: 2.2, 3: 2.8, 4: 3.0}, "Resurrection": {1: 10.0},
    "Redemption": {1: 10.0}, "Healing Wave": {1: 1.5, 2: 2.0, 3: 2.5, 4: 3.0}, "Lightning Bolt": {1: 1.5, 2: 2.0, 3: 2.5},
}


def cast_time(name, rank):
    t = CAST_TIME.get(name)
    if not t:
        return 0
    try:
        r = int(str(rank or "1").split()[-1])
    except ValueError:
        r = 1
    return t.get(r) or t[max(t)]


if not hasattr(_actions.Member, "_raw_cast"):
    _actions.Member._raw_cast = _actions.Member.cast


def _cast_wait(self, name, target=None):
    ok = self._raw_cast(name, target)
    if ok:
        s = self.spell(name) or {}
        ct = cast_time(name, s.get("rank"))
        if ct:
            time.sleep(ct + 0.2)                 # let it finish before the next action
    return ok


_actions.Member.cast = _cast_wait


# ---------------- leader moves: followers start /follow first, then the leader walks (hot-patched) ----
def start_follow(party):
    """Before the leader sets off (after a fight / between steps): every nearby, idle follower
    starts server-side follow, so the party moves as one instead of chasing the leader later."""
    if party.hold:
        return                                       # group action: members walk on their own
    L = party.leader
    lp = L.st.get("pos")
    started = []
    for f in party.followers:
        if getattr(f, "_following", False) and time.time() - getattr(f, "_follow_t", 0) < 20:
            continue
        st = f.st
        if (st.get("life") or {}).get("state") != "alive" or \
                any((a.get("distance") or 99) <= 40 for a in st.get("attacker_details") or []):
            continue
        fp = st.get("pos")
        if not (lp and fp) or dist((fp["x"], fp["y"]), (lp["x"], lp["y"])) > 45:
            continue                                  # too far: its own catch-up route handles it
        lid = next((e["id"] for e in f.look(limit=40) if e["name"] == L.name), None)
        if lid:
            f.a.call("follow", target=lid)
            f._following, f._follow_t = True, time.time()
            started.append(f.name)
    if started:
        time.sleep(0.6)                               # let the follow take hold before we walk


_PARTY_OF_LEADER = {}
_lib_goto = goto


def goto(a, *args, **kw):  # noqa: F811 — leader walks: followers first
    p = _PARTY_OF_LEADER.get(a.n)
    if p is not None and p.leader.a is a:
        try:
            start_follow(p)
        except Exception:   # noqa: BLE001
            pass
    return _lib_goto(a, *args, **kw)

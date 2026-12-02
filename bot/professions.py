"""Professions: who learns what, group trips to trainers, cook-before-eat, food detection.

Assignment (1 gathering + 1 crafting each; Cooking / Fishing / First Aid for everyone):
  Linyeshone  paladin  Mining     + Blacksmithing
  Linyeshthree rogue   Skinning   + Leatherworking
  Linyeshfour priest   Herbalism  + Alchemy
  Linyeshtwo  warrior  Mining     + Engineering
  Linyeshfive mage     Herbalism  + Alchemy
Fishing is learned but not used for now.
"""
import json
import math
import os
import time

from lib import dist, goto, log

PLAN = {
    "Linyeshone": ["Mining", "Blacksmithing"],
    "Linyeshthree": ["Skinning", "Leatherworking"],
    "Linyeshfour": ["Herbalism", "Alchemy"],
    "Linyeshtwo": ["Mining", "Engineering"],
    "Linyeshfive": ["Tailoring", "Enchanting"],
}
EVERYONE = ["Cooking", "First Aid"]       # P48：Fishing 不在用户允许的用途里，bot 也不会钓鱼，不学

# trainers (server DB, map 0). Several per profession; the nearest one is used.
TRAINERS = {
    "Cooking": [("Tomas", -9467, -5, 57), ("Stephen Ryback", -8611, 365, 100),
                ("Gremlock Pilsnor", -5594, -546, 399), ("Daryl Riknussun", -4761, -1189, 509)],
    "First Aid": [("Shaina Fuller", -8513, 802, 107), ("Nissa Firestone", -4877, -1149, 513),
                  # 用户 2026-11-22：急救冲 75。闪金镇的 Michelle Belle（Physician）也教 Heavy Linen / Journeyman / Wool
                  ("Michelle Belle", -9457, 29, 64)],
    "Fishing": [("Arnold Leland", -8803, 767, 96), ("Grimnur Stonebrand", -4606, -1094, 512)],
    "Herbalism": [("Herbalist Pomeroy", -9060, 149, 115), ("Tannysa", -8970, 780, 96),
                  ("Reyna Stonebranch", -4881, -1156, 506)],
    "Alchemy": [("Alchemist Mallory", -9056, 153, 115), ("Tel'Athir", -8988, 759, 98),
                ("Vosur Brakthel", -4863, -1238, 502)],
    "Mining": [("Yarr Hammerstone", -5529, -661, 393), ("Geofram Bouldertoe", -4708, -1109, 505),
               # 用户 2026-11-20「采矿为啥上不去」：暴风城一侧原来没有采矿训练师，圣骑士一直学不到 Mining（classic.db）
               ("Gelman Stonehand", -8434, 693, 103), ("Matt Johnson", -10610, -1166, 27),
               ("Brock Stoneseeker", -5367, -3015, 320), ("Dank Drizzlecut", -5698, -1612, 383)],
    "Blacksmithing": [("Smith Argus", -9457, 88, 58), ("Dane Lindgren", -8425, 609, 95),
                      ("Tognus Flintfire", -5582, -431, 397), ("Groum Stonebeard", -4791, -1127, 499)],
    "Skinning": [("Maris Granger", -8716, 469, 99), ("Balthus Stoneflayer", -4741, -1029, 505)],
    "Leatherworking": [("Adele Fielder", -9376, -74, 65), ("Randal Worth", -8724, 469, 99),
                       ("Gretta Finespindle", -4743, -1020, 505)],
    "Engineering": [("Bronk Guzzlegear", -5531, -669, 393), ("Jemma Quikswitch", -4802, -1249, 502)],
    # 2026-11-25：Lawrence Schneider 只教初级（上限 75）；暴风城的中级 / 高级裁缝是同一间屋里的 Georgio Bolero
    "Tailoring": [("Lawrence Schneider", -8940, 794, 91), ("Georgio Bolero", -8938, 801, 91), ("Uthrar Threx", -4716, -1060, 504)],
    "Enchanting": [("Betty Quin", -8850, 801, 96), ("Thonys Pillarstone", -4809, -1190, 506)],
}
# profession tools, sold by general / trade supplies vendors
TOOLS = {"Mining": "Mining Pick", "Skinning": "Skinning Knife", "Blacksmithing": "Blacksmith Hammer"}
PLAN_PROFS = {p for ps in PLAN.values() for p in ps}
SUPPLIERS = [("Brog Hamfist", -9465, 10, 57), ("Tharynn Bouden", -9494, 84, 57),
             ("Brother Danil", -8902, -113, 82), ("Kreg Bilmn", -5598, -522, 400)]
_NO_SELL = globals().get("_NO_SELL", set())   # (vendor, tool) pairs that turned out not to stock it（热更新保留）
_TOOL_VENDORS = {}
_TOOL_BLOCKED = set()   # 被「不从商人买武器/护甲」规则拦下的工具（热更新保留）


def _tool_is_gear(tool):
    """P42：数据库 item_template.class 是 2（武器）或 4（护甲）的工具会被 mcp.py 的用户规定拦下，出发前就判断。
    专业工具（矿锄、剥皮刀、铁匠锤、鱼竿）在 mcp.PROF_TOOLS 里放行，不算装备。"""
    import mcp as _mcp
    if tool in _mcp.PROF_TOOLS.values():
        return False
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'classic.db')}"
                             "?mode=ro", uri=True)
        try:
            r = db.execute("SELECT class FROM item_template WHERE name = ? LIMIT 1", (tool,)).fetchone()
        finally:
            db.close()
    except Exception:   # noqa: BLE001
        return False
    return bool(r) and r[0] in (2, 4)


def tool_vendors(map_id, tools):
    """P35：数据库里卖这些工具的商人：[(名字, (x, y, z), {卖的工具})]。"""
    key = (map_id, tuple(sorted(tools)))
    if key not in _TOOL_VENDORS:
        import sqlite3
        out = {}
        try:
            db = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'classic.db')}"
                                 "?mode=ro", uri=True)
            qs = ",".join("?" * len(tools))
            for name, x, y, z, item in db.execute(
                    "SELECT DISTINCT ct.name, c.position_x, c.position_y, c.position_z, i.name FROM npc_vendor v "
                    "JOIN item_template i ON i.entry = v.item JOIN creature_template ct ON ct.entry = v.entry "
                    f"JOIN creature c ON c.id = v.entry WHERE i.name IN ({qs}) AND c.map = ?",
                    (*sorted(tools), map_id)):
                ent = out.setdefault(name, [(x, y, z), set()])
                ent[1].add(item)
        except Exception:   # noqa: BLE001
            out = {}
        _TOOL_VENDORS[key] = [(n, p, s) for n, (p, s) in out.items()]
    return _TOOL_VENDORS[key]
GATHER_SKILL = {"Mining": "mining", "Herbalism": "herbalism", "Skinning": "skinning"}
MAX_TRIP = 250          # only "on the way": trainers/vendors this close to the party (yd)
FIRST_AID_TRIP = 1800   # P36：有钱窗口里专程去主城学急救的最远距离
FISHING_TRIP = 100      # fishing isn't used yet — learn it only if the trainer is right here

_ITEM_CLASS = json.load(open(os.path.join(os.path.dirname(__file__), "item_class.json")))
PROF_MIN_COST = 100     # P20: apprentice training seen at 100 copper; below this spare, don't travel
FISH_WORDS = ("Smallfish", "Longjaw", "Mud Snapper", "Mightfish", "Loch Frenzy", "Rainbow Fin",
              "Bristle Whisker", "Catfish", "Slitherskin", "Mackerel", "Grouper", "Snapper",
              "Salmon", "Yellowtail", "Rockscale Cod", "Smoked Sagefish", "Sagefish", "Eel")
_TOOL_PRICE = {}        # tool name → last seen vendor price (copper)
_LOG_T = {}


def _log_every(a, key, secs, *msg):
    k = (getattr(a, "name", id(a)), key)
    if time.time() - _LOG_T.get(k, 0) >= secs:
        _LOG_T[k] = time.time()
        log(a, *msg)


def spare(mem, money=None):
    """P20: copper this member may spend on professions after keeping class-spell money."""
    if money is None:
        money = mem.bag_items().get("money", 0)
    try:
        import brain as _b
        return money - _b.class_reserve(mem)
    except Exception:   # noqa: BLE001
        return money


def _known(m):
    r = m.a.call("skills")
    sk = r.get("skills", []) if isinstance(r, dict) else []
    return {s.get("name") for s in sk}


REVISIT_GAIN = 10       # 制作类专业技能比上次见训练师时涨了这么多，就回去学新配方（如裁缝 45 级的 Linen Bag）
REVISIT_TRIP = 300      # 回去学新配方最多走这么远（升级优先）
CRAFT_PROFS = ("Tailoring", "Blacksmithing", "Leatherworking", "Alchemy", "Engineering", "Enchanting",
               "First Aid", "Cooking")


def _prof_values(x):
    r = x.a.call("skills")
    return {s["name"]: s.get("value") or 0 for s in ((r.get("skills") or []) if isinstance(r, dict) else [])}


PROF_SKILL_ID = {"Tailoring": 197, "Leatherworking": 165, "Blacksmithing": 164, "Alchemy": 171, "Engineering": 202,
                 "Enchanting": 333, "First Aid": 129, "Cooking": 185}
REVISIT_MISSING = 3     # 训练师那里够等级、还没学的配方达到这么多，就专程回去学（不管技能涨了多少）
_TRAINER_RECIPES = globals().get("_TRAINER_RECIPES") or {}


def trainer_recipes(prof):
    """数据库 npc_trainer：这个专业训练师教的 [(技能要求, 学到的配方名)]（教学法术 → EffectTriggerSpell1 的名字）。"""
    if prof not in _TRAINER_RECIPES:
        out = []
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'classic.db')}"
                                 "?mode=ro", uri=True)
            for rv, name in db.execute(
                    "SELECT DISTINCT t.reqskillvalue, COALESCE(s2.SpellName, s1.SpellName) FROM npc_trainer t "
                    "JOIN spell_template s1 ON s1.Id = t.spell LEFT JOIN spell_template s2 ON s2.Id = s1.EffectTriggerSpell1 "
                    "WHERE t.reqskill = ?", (PROF_SKILL_ID.get(prof, -1),)):
                if name:
                    out.append((rv or 0, name))
            db.close()
        except Exception:   # noqa: BLE001
            out = []
        _TRAINER_RECIPES[prof] = out
    return _TRAINER_RECIPES[prof]


def missing_trainer_recipes(x, prof, value, known_names=None):
    """训练师那里技能够了（≤ value）但 x 还没学的配方名。专业等级（学徒 / 熟练…）本身不算。"""
    if known_names is None:
        known_names = {s.get("name") for s in x.spells()}
    ranks = {"Apprentice", "Journeyman", "Expert", "Artisan", prof}
    return sorted({n for rv, n in trainer_recipes(prof) if rv <= value and n not in known_names
                   and not any(n.startswith(r) for r in ranks)})


def todo(party):
    """[(profession, [member names])] still to learn — or to revisit for new recipes after skill-ups."""
    need = {}
    for x in party.members:
        if time.time() - getattr(x, "_skills_t", 0) > 300 or not hasattr(x, "_skills"):
            x._skills = _known(x)
            x._skills_t = time.time()
            vals = _prof_values(x)
            base = x.__dict__.setdefault("_prof_base", {})
            due = x.__dict__.setdefault("_prof_due", {})
            try:
                _r = x.a.call("skills")
                _mx = {s["name"]: s.get("max") or 0 for s in (_r.get("skills") or [])} if isinstance(_r, dict) else {}
                _kn = {s.get("name") for s in x.spells()}
            except Exception:   # noqa: BLE001
                _mx, _kn = {}, None
            for p in CRAFT_PROFS:
                if p in vals:
                    base.setdefault(p, vals[p])          # 第一次看到时记下当前值，不因为重启就跑一趟
                    # 用户 2026-11-22「法师应该可以学新的裁缝图纸了」：_prof_base 每次重启都按当前值重记，
                    # 涨够 10 点的条件永远到不了（法师裁缝 44，训练师 40 级以下还有 11 个配方没学）。
                    # 改按数据库判断：够等级没学的训练师配方 ≥ REVISIT_MISSING 个，或技能快到上限要学下一级
                    miss = missing_trainer_recipes(x, p, vals[p], _kn) if _kn is not None else []
                    _seen = (x.__dict__.get("_prof_seen") or {}).get(p) or set()
                    miss = [n for n in miss if n not in _seen]      # 去过训练师还是没学到的（他不教）不再算
                    cap_due = _mx.get(p) and vals[p] >= _mx[p] - 25 and vals[p] >= 50
                    if p in PROF_SKILL_ID and (len(miss) >= REVISIT_MISSING or cap_due):
                        due[p] = (miss, bool(cap_due))
                        need.setdefault(p, []).append(x.name)
                    elif vals[p] - base[p] >= REVISIT_GAIN:
                        due.pop(p, None)
                        need.setdefault(p, []).append(x.name)
                    else:
                        due.pop(p, None)
        for prof in PLAN.get(x.name, []) + EVERYONE:
            if prof not in x._skills:
                need.setdefault(prof, []).append(x.name)
    # 用户 2026-11-22「圣骑士也要学习采矿」：PLAN 里还没学的采集 / 制作专业，不等「手上没任务」，像急救一样放行
    party._new_prof = sorted({p for p, ns in need.items() if p in PLAN_PROFS and p != "Fishing"
                              and any(p not in (getattr(x, "_skills", None) or set())
                                      for x in party.members if x.name in ns)})
    try:                                         # 会采集专业却没有工具：也放行（group_buy_tools 专程去买）
        party._new_prof += [t for _, t in missing_tools(party) if t in ("Mining Pick", "Skinning Knife")]
    except Exception:   # noqa: BLE001
        pass
    # 用户 2026-11-22：急救有能学的新东西就专程去学（Heavy Linen Bandage 要 40，Journeyman 要 50、上限 75 时学）
    fa = set()
    for x in party.members:
        try:
            r = x.a.call("skills")
            s = next((s for s in (r.get("skills") or []) if s.get("name") == "First Aid"), None)
            known = {sp.get("name") for sp in x.spells()}
        except Exception:   # noqa: BLE001
            continue
        if not s:
            continue
        v, mx = s.get("value") or 0, s.get("max") or 0
        if (v >= 40 and "Heavy Linen Bandage" not in known) or (v >= 50 and mx <= 75) \
                or (v >= 80 and "Wool Bandage" not in known):
            fa.add(x.name)
    party._fa_train = fa
    # 用户 2026-11-22：攒了够等级没学的训练师配方 / 要升下一级的专业，不等手上没任务就去（brain 里的放行条件看这个）
    party._prof_due_any = sorted({x.name for x in party.members if x.__dict__.get("_prof_due")})
    for n in fa:
        if n not in need.get("First Aid", []):
            need.setdefault("First Aid", []).append(n)
    return need


def _trainer_ranks(tname):
    """用户 2026-11-25「让法师用亚麻布练裁缝」：法师裁缝 50/75 要学中级（上限 150），队长带去最近的 Lawrence Schneider，
    他只教初级，学了个空（日志还写成「钱不够，需要 0 铜」）。classic.db 里这个训练师教的「段位」：npc_trainer 里
    reqlevel ≥ 10 且 reqskillvalue ∈ {50, 125, 200} 的行（中级 / 高级 / 专家），返回这些 reqskillvalue。查不到返回 None（不过滤）。"""
    c = _RANKS.get(tname)
    if c is not None or tname in _RANKS:
        return c
    out = None
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'classic.db')}?mode=ro", uri=True)
        r = db.execute("SELECT Entry, TrainerTemplateId FROM creature_template WHERE Name=?", (tname,)).fetchone()
        if r:
            rows = db.execute("SELECT reqskillvalue, reqlevel FROM npc_trainer WHERE entry=?", (r[0],)).fetchall()
            if r[1]:
                rows += db.execute("SELECT reqskillvalue, reqlevel FROM npc_trainer_template WHERE entry=?", (r[1],)).fetchall()
            out = {v for v, lv in rows if (lv or 0) >= 10 and v in (50, 125, 200)}
    except Exception:   # noqa: BLE001
        out = None
    _RANKS[tname] = out
    return out


_RANKS = {}


def _rank_needed(mem, prof):
    """这个人这个专业要升段位时，训练师必须会教的 reqskillvalue（50 / 125 / 200）；不用升段位返回 None。"""
    try:
        r = mem.a.call("skills")
        s = next((x for x in (r.get("skills") or []) if x.get("name") == prof), None)
    except Exception:   # noqa: BLE001
        return None
    if not s or (s.get("max") or 0) not in (75, 150, 225):
        return None
    need = s["max"] - 25
    return need if (s.get("value") or 0) >= need else None


def _p828_solo(m, party, x, prof, tname, pos, learn, tried):
    """P828：学专业只让缺的那个队员 x 单人走到训练师，队长和其他人留在原刷怪点（原来五个人为一人走 1200–2100 码，
    20:12–22:25 四趟耗掉刷怪时间）。路线险（P590 / 湖框 / 营地圈，从 x 自己位置起算）就不去，30 分钟后再看。"""
    import brain as _b
    hz = _b._route_hazard(x, (pos[0], pos[1], pos[2]))
    d = math.dist(x.pos[:2], pos[:2])
    log(m.a, f"[P828] {x.name} 缺 {prof}，单人去 {tname}（{round(d)} 码，{_b.eta_txt(d)}），队长和其他人留在原地"
             + (f"；路线{hz}，这趟不去" if hz else ""))
    if hz:
        tried[(x.name, prof)] = time.time() + 1800
        return True
    x.yield_now = True
    x.a._cancel = True
    if not x.lock.acquire(timeout=60):
        x.yield_now = False
        x.a._cancel = False
        return True
    x.a._cancel = False
    try:
        _b.goto(x.a, *pos, tol=4, timeout=min(600, d / 5 + 60))
        x.status()
        ent = next((e for e in x.look(limit=60) if e["name"] == tname), None)
        if not ent:
            log(x.a, f"[P828] 单人去 {tname} 没走到（停在 {[round(v) for v in x.pos[:2]]}），30 分钟内换别的训练师")
            party.__dict__.setdefault("_trainer_fail", {})[tname] = time.time() + 1800
            return True
        if ent["distance"] > 4:
            _b.goto(x.a, *ent["pos"], tol=3.5)
        learn(x, ent)
        log(x.a, f"[P828] 单人学 {prof} @ {tname} 结束")
    finally:
        x.yield_now = False
        x.lock.release()
    party.save()
    return True


def group_learn(m, party, at_npc):
    """Leader: take the group to the nearest trainer someone still needs (one trainer per call)."""
    if time.time() - getattr(party, "_prof_t", 0) < 120:
        return False
    party._prof_t = time.time()
    need = todo(party)
    tried = party.__dict__.setdefault("_prof_tried", {})        # (name, prof) → retry after
    if not _RANKS.get("_cleared_1125"):
        # 2026-11-25：11:53 Linyeshfive 在只教初级的 Lawrence Schneider 那里学了个空，被记成 30 分钟后再试；
        # 训练师按段位过滤后清掉这条，马上去 Georgio Bolero 学中级
        _RANKS["_cleared_1125"] = True
        tried.pop(("Linyeshfive", "Tailoring"), None)
    need = {p: [n for n in ns if tried.get((n, p), 0) < time.time()] for p, ns in need.items()}
    # P20：职业技能优先。付完专业学费后余额不够下一次职业技能的成员先不去
    by_name = {x.name: x for x in party.members}
    for p, ns in need.items():
        for n in list(ns):
            if by_name[n].bag_items().get("_invalid"):     # P171：502 重进后背包读不到，本轮跳过，不计 30 分钟退避
                ns.remove(n)
                continue
            sp = spare(by_name[n])
            if sp < PROF_MIN_COST:
                ns.remove(n)
                tried[(n, p)] = time.time() + 1800
                _log_every(by_name[n].a, f"prof:{p}", 1800,
                           f"先留钱学职业技能，暂不学 {p}（可用 {sp} 铜，至少要 {PROF_MIN_COST}）")
    need = {p: ns for p, ns in need.items() if ns}
    best = None
    rich = getattr(party, "_prof_ok", 0) > time.time()
    for prof, names in need.items():
        _rk = {r for r in (_rank_needed(by_name[n], prof) for n in names) if r}
        for tname, x, y, z in TRAINERS.get(prof, []):
            if party.__dict__.get("_trainer_fail", {}).get(tname, 0) > time.time():
                continue                          # 刚没走到这个训练师：先试别的
            if _rk:
                _tr = _trainer_ranks(tname)
                if _tr is not None and not _rk <= _tr:
                    continue                      # 要升段位，这个训练师教不了（只教初级）
            d = math.dist(m.pos[:2], (x, y))
            lim = FISHING_TRIP if prof == "Fishing" else MAX_TRIP
            if prof == "First Aid" and rich:
                lim = FIRST_AID_TRIP          # P36：急救训练师只在主城（≈1000 码外），有钱的窗口里专程去
            fa_now = prof == "First Aid" and set(names) & set(getattr(party, "_fa_train", ()) or ())
            if all(prof in (by_name[n].__dict__.get("_skills") or set()) for n in names) and not fa_now:
                lim = min(lim, REVISIT_TRIP)      # 已经会的专业回去学新配方：升级优先，只在训练师就在附近时去
                if any(prof in (by_name[n].__dict__.get("_prof_due") or {}) for n in names):
                    lim = FIRST_AID_TRIP          # 用户 2026-11-22：攒了 ≥3 个能学的配方 / 要升下一级，专程去
            if fa_now:
                lim = FIRST_AID_TRIP          # 用户 2026-11-22：急救有新配方 / 等级可学，专程去
            if getattr(party, "_local_busy", False) and d > 1500:
                continue                          # 用户 2026-11-23：本区还有任务能做，不为学专业跨区（brain.local_work）
            # 用户 2026-11-22「圣骑士也要学习采矿」：PLAN 里的专业有人还完全没学（不是回去学新配方），
            # 原来只在训练师 250 码内顺路学，暴风城 / 暮色镇的采矿训练师离西部荒野、艾尔文的刷怪点都远，圣骑士一直没学。
            # 没学过的专业像急救一样专程去（≤FIRST_AID_TRIP），但训练师所在区域比队伍高 3 级以上的不去
            new_learn = prof != "Fishing" and any(prof not in (by_name[n].__dict__.get("_skills") or set()) for n in names)
            if new_learn:
                try:
                    import brain as _bl
                    _alv = _bl._area_level(m.map, (x, y))
                    _plv = _bl.party_level(party)
                except Exception:   # noqa: BLE001
                    _alv, _plv = None, None
                if _alv is not None and _plv and _alv > _plv + 3:
                    continue
                lim = max(lim, FIRST_AID_TRIP)
            # P36：有钱的窗口里急救排第一（B 队没有治疗，绷带一直是 0）
            # 主城里的训练师（暴风城 / 铁炉堡）路远、从西部荒野走常绕进水里；城外的（闪金镇 Michelle Belle）优先
            dd = d + (500 if fa_now and tname in ("Shaina Fuller", "Nissa Firestone") else 0)
            rank = (0 if prof == "First Aid" and (rich or fa_now) else 1, dd)
            if d <= lim and (best is None or rank < best[0]):
                best = (rank, prof, names, tname, (x, y, z))
    if not best:
        return False
    (_, d), prof, names, tname, pos = best
    import brain as _b
    _p828 = None      # P828：非队长的缺技能者单人去，其他人留在刷怪点（learn 定义后再走单人分支）
    try:
        _lrn = [by_name[n] for n in names if n in by_name]
        _cand = [x for x in _lrn if x is not m and x in party.followers
                 and (x.st.get("life") or {}).get("state", "alive") == "alive"]
        if _cand and len(_cand) == len(_lrn):
            _p828 = _cand[0]                      # 多人缺同一专业：一次送一个，其余 2 分钟后下一轮再去
        elif time.time() - party.__dict__.get("_p828_full_t", 0) < 3600:
            _log_every(m.a, f"p828cap:{prof}", 600, f"[P828] 1 小时内已发过一趟全队学专业，{prof}（{'/'.join(names)}）这趟先不去，30 分钟后再看")
            for n in names:
                tried[(n, prof)] = time.time() + 1800
            return False
        else:
            party._p828_full_t = time.time()      # 队长自己要学（别人只能跟着走）：每小时最多一趟全队行程
    except Exception as ex828:   # noqa: BLE001
        _p828 = None
        _log_every(m.a, "p828err", 300, f"[P828] 单人学专业判断出错，照旧全队去：{repr(ex828)[:80]}")
    if _p828 is None:
        log(m.a, f"全队去 {tname} 学 {prof}（{'/'.join(names)}，{round(d)} 码，{_b.eta_txt(d)}）")

    def learn(mem, ent):
        if mem.name not in names:
            return None
        lst = mem.a.call("train", target=ent["id"])
        if not isinstance(lst, dict) or lst.get("error"):
            log(mem.a, f"{tname} 不能学: {str(lst)[:80]}")
            return None
        money = lst.get("money", 0)
        tried[(mem.name, prof)] = time.time() + 3600   # 见过训练师：1 小时内不为这个专业再专程来（教不了的配方不反复跑）
        try:                                     # 记下这个训练师教不了 / 学完还剩的配方，之后不再为它们专程来
            _v = _prof_values(mem).get(prof, 0)
            _left = set(missing_trainer_recipes(mem, prof, _v))
            _names = {sp.get("name") for sp in lst.get("learnable", [])}
            mem.__dict__.setdefault("_prof_seen", {})[prof] = {n for n in _left if n not in _names}
        except Exception:   # noqa: BLE001
            pass
        try:                                     # 见过训练师了：以现在的技能值为新基准，涨够 REVISIT_GAIN 再回来
            mem.__dict__.setdefault("_prof_base", {})[prof] = _prof_values(mem).get(prof, 0)
        except Exception:   # noqa: BLE001
            pass
        avail = spare(mem, money)                                # P20：保留职业技能的钱
        cands = [sp for sp in lst.get("learnable", []) if (sp.get("req_level") or 0) <= mem.level]
        ids, cost = [], 0
        for sp in sorted(cands, key=lambda x: x.get("cost", 0)):
            if cost + (sp.get("cost") or 0) <= avail:
                ids.append(sp.get("spell") or sp.get("id"))
                cost += sp.get("cost") or 0
        if not ids:
            need_c = min((sp.get("cost") or 0) for sp in cands) if cands else 0
            log(mem.a, f"学 {prof} 钱不够（需要 {need_c} 铜，现有 {money} 铜，可用 {avail} 铜），30 分钟后再试")
            tried[(mem.name, prof)] = time.time() + 1800
            return None
        if ids:
            r = mem.a.call("train", target=ent["id"], spells=ids)
            log(mem.a, f"学会 {prof}: {[s.get('name') for s in (r.get('learned') or [])] if isinstance(r, dict) else r}")
            try:
                import materials
                materials.remember_recipes(mem, (r.get("learned") or []) if isinstance(r, dict) else [])
            except Exception:   # noqa: BLE001
                pass
            mem._skills_t = 0
            mem._spells_t = 0
            try:
                mem.__dict__.setdefault("_prof_base", {})[prof] = _prof_values(mem).get(prof, 0)
            except Exception:   # noqa: BLE001
                pass
        return ids
    if _p828 is not None:
        try:
            return _p828_solo(m, party, _p828, prof, tname, pos, learn, tried)
        except Exception as ex828:   # noqa: BLE001
            _log_every(m.a, "p828err2", 300, f"[P828] {_p828.name} 单人去 {tname} 出错：{repr(ex828)[:80]}")
            tried[(_p828.name, prof)] = time.time() + 600
            return True
    res = at_npc(tname, pos, learn, only=set(names))   # P237：只有缺技能的人必须走到，其他人最多再等 3 分钟
    if not res:                                  # 没走到 / 被跳过：这个训练师 30 分钟内不再选，换别的（用户 2026-11-22 急救）
        party.__dict__.setdefault("_trainer_fail", {})[tname] = time.time() + 1800
    return True


# ---------------- food ----------------
_FOOD_CAT = None       # P45：数据库里 spellcategory_1 = 11（食物）/ 59（饮料）的物品 id


def _food_ids():
    global _FOOD_CAT
    if _FOOD_CAT is None:
        import sqlite3
        db = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "classic.db")
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            _FOOD_CAT = {str(r[0]) for r in con.execute(
                "SELECT entry FROM item_template WHERE class = 0 AND spellcategory_1 IN (11, 59)")}
        except Exception:   # noqa: BLE001
            _FOOD_CAT = set()
    return _FOOD_CAT


def is_food(item):
    """Edible: real food / drink only. P45：原来只看物品大类 0（消耗品），药剂、药水、卷轴、绷带也是大类 0，
    休息时会被当成食物吃掉（6 瓶 Elixir of Lion's Strength 就是这样没的）。改为按数据库里的食物/饮料法术类别判断；
    数据库读不到时退回旧判断，但名字是药剂/药水/卷轴/绷带的一律不算。"""
    iid = str(item["id"])
    ids = _food_ids()
    if ids:
        return iid in ids
    n = item.get("name", "")
    if n.startswith(("Elixir", "Scroll of")) or any(w in n for w in ("Potion", "Bandage", "Flask", "Oil")):
        return False
    return _ITEM_CLASS.get(iid) == 0


_FIRES = {}            # map → [(x, y, z, radius, name)]：数据库里的烹饪火堆（spell focus 4）
FIRE_WALK = 50         # 附近这么远内有现成火堆就走过去做饭
# 用户 2026-11-20：不能站在篝火上（会掉血，掉血会打断烹饪等生活技能），和篝火至少保持 1 码。
# 火本身占约 1.5 码，所以站在离火中心 FIRE_STAND 码处、至少 FIRE_KEEP 码
FIRE_STAND = 3.5
FIRE_KEEP = 2.5


def fire_guard(m):
    """站在火堆上就挪开（common_tick 每轮调用）：数据库里的火堆 + 自己刚生的篝火。返回 True 表示挪了。"""
    p = m.pos
    if not p or m.st.get("combat"):
        return False
    fires = [f[:3] for f in cooking_fires(m.st.get("map", 0)) if dist(p, f[:3]) < FIRE_KEEP]
    mine = getattr(m, "_my_fire", None)
    if mine and time.time() - mine[1] < 180 and dist(p, mine[0]) < FIRE_KEEP:
        fires.append(mine[0])
    # P843：挪不开（室内火炉贴墙等）时不无限重试。同一火堆连续 3 次挪完仍在 FIRE_KEEP 内，就 15 分钟不管它，
    # 否则 common_tick 每轮返回 True，全队原地空转（11-30 13:18-13:45 Menethil Potbelly Stove，27 分钟 0 战斗）
    now = time.time()
    ign = getattr(m, "_p843_fire_ign", None)
    if ign is None:
        ign = m._p843_fire_ign = {}
    fires = [f for f in fires if ign.get((round(f[0]), round(f[1])), 0) < now]
    if not fires:
        return False
    f = min(fires, key=lambda f: dist(p, f))
    key = (round(f[0]), round(f[1]))
    fails = getattr(m, "_p843_fire_fail", None)
    if fails is None:
        fails = m._p843_fire_fail = {}
    n = fails.get(key, 0)
    _log_every(m.a, "fireguard", 60, f"站在火堆上（离火 {dist(p, f):.1f} 码，会掉血、打断生活技能），挪开到 {FIRE_STAND} 码外")
    # 每次失败换一个方向（0°、120°、240°），第一次沿“火→自己”方向
    _stand_by_fire(m, f, FIRE_STAND, turn=n * 2.094)
    q = m.pos
    if q and dist(q, f) < FIRE_KEEP:
        fails[key] = n + 1
        if n + 1 >= 3:
            ign[key] = now + 900
            fails.pop(key, None)
            _log_every(m.a, "p843", 120, f"[P843] 火堆 {key} 连挪 3 次仍在 {dist(q, f):.1f} 码内，15 分钟内不再挪开它")
            return False
    else:
        fails.pop(key, None)
    return True


def _stand_by_fire(m, fire, r, turn=0.0):
    """走到火堆旁 r 码处（从火往自己现在的方向取点；正好站在火中心就往 +x 方向挪）。turn：方向再转这么多弧度（P843 换方向重试）。"""
    p = m.pos
    dx, dy = p[0] - fire[0], p[1] - fire[1]
    d = math.hypot(dx, dy)
    if d < 0.3:
        dx, dy, d = 1.0, 0.0, 1.0
    if turn:
        c, s = math.cos(turn), math.sin(turn)
        dx, dy = dx * c - dy * s, dx * s + dy * c
    tx, ty = fire[0] + dx / d * r, fire[1] + dy / d * r
    goto(m.a, tx, ty, fire[2] if len(fire) > 2 and fire[2] is not None else p[2], tol=0.8, timeout=40)


def cooking_fires(map_id):
    """服务器数据库里的烹饪火堆（gameobject type 8 = SPELL_FOCUS，data0 4 = Cooking Fire，data1 = 有效半径）。
    城镇旅店边一般都有（闪金镇 Cozy Fire、卡拉诺斯 Dwarven Fire、哨兵岭 Campfire）。"""
    if map_id not in _FIRES:
        import sqlite3
        db = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "classic.db")
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            _FIRES[map_id] = con.execute(
                "SELECT g.position_x, g.position_y, g.position_z, t.data1, t.name FROM gameobject g "
                "JOIN gameobject_template t ON t.entry = g.id WHERE t.type = 8 AND t.data0 = 4 AND g.map = ?",
                (map_id,)).fetchall()
        except Exception:   # noqa: BLE001
            _FIRES[map_id] = []
    return _FIRES[map_id]


_RECIPE_MATS = {}


def _recipe_mats(spell_id):
    """P32：配方的材料 [(物品 id, 数量)]、成品 id、成品携带上限（0 = 不限）。查不到返回 (None, None, 0)。"""
    if spell_id in _RECIPE_MATS:
        return _RECIPE_MATS[spell_id]
    out = (None, None, 0)
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'classic.db')}"
                             "?mode=ro", uri=True)
        row = None
        if isinstance(spell_id, int) or str(spell_id).isdigit():
            row = db.execute("SELECT Reagent1, Reagent2, Reagent3, Reagent4, ReagentCount1, ReagentCount2, ReagentCount3, "
                             "ReagentCount4, EffectItemType1 FROM spell_template WHERE Id = ?", (int(spell_id),)).fetchone()
        elif spell_id:
            # recipes.json 里有些配方按名字记（学配方图纸时只拿到名字），原来 int("Red Linen Robe") 抛错、查不到材料，
            # craft_all 不做材料检查就开做，法师缺 Red Dye / Coarse Thread 时反复 code 92 SPELL_FAILED_REAGENTS（118 次）
            row = db.execute("SELECT Reagent1, Reagent2, Reagent3, Reagent4, ReagentCount1, ReagentCount2, ReagentCount3, "
                             "ReagentCount4, EffectItemType1 FROM spell_template WHERE SpellName = ? AND Reagent1 > 0 "
                             "ORDER BY Id LIMIT 1", (str(spell_id),)).fetchone()
        if row:
            mats = [(row[k], row[k + 4]) for k in range(4) if row[k] and row[k + 4]]
            product = row[8] or None
            cap = 0
            if product:
                r2 = db.execute("SELECT maxcount FROM item_template WHERE entry = ?", (product,)).fetchone()
                cap = (r2[0] or 0) if r2 else 0
            out = (mats, product, cap)
    except Exception:   # noqa: BLE001
        out = (None, None, 0)
    _RECIPE_MATS[spell_id] = out
    return out


def cook_all(m, in_town=False):
    """If we know Cooking and carry raw cooking materials, cook everything at a fire.
    in_town=True：在 NPC 旁边顺手做（不受"野外没火堆"的 10 分钟退避限制，但附近没火堆也不自己生火）。"""
    book = m.spells()
    recipes = [s for s in book if s.get("name") and any(
        w in s["name"] for w in ("Roasted", "Charred", "Spiced", "Herb Baked", "Boiled", "Smoked",
                                 "Crab Cake", "Beer Basted", "Kaldorei", "Goretusk", "Coyote",
                                 "Crispy", "Cooked", "Fillet", "Murloc", "Seasoned", "Gooey", "Egg", "Sausage"))]
    if not recipes:
        return False
    raw = [i for i in m.bag_items().get("items", []) if _ITEM_CLASS.get(str(i["id"])) == 7
           and any(w in i["name"] for w in ("Meat", "Egg", "Flank", "Haunch", "Rib", "Wing", "Leg",
                                            "Tail", "Fin", "Claw", "Snout", "Steak", "Clam", "Fish"))]
    if not raw:
        return False
    # 烹饪要站在火堆的有效半径内（否则 code 94 "Requires Cooking Fire"）。先找现成的火堆：
    # 已经在范围内就直接做；FIRE_WALK 码内有就走过去；都没有才用 Simple Wood 自己生火（没木头 code 92）；
    # 再不行就先不做，等之后路过城镇火堆再做。失败过 30 分钟内不再试
    if m.st.get("combat") or (not in_town and time.time() < getattr(m, "_cook_backoff", 0)):
        return False
    pos = m.pos
    fires = sorted(cooking_fires(m.st.get("map", 0)), key=lambda f: dist(pos, f[:3]))
    fire = fires[0] if fires and dist(pos, fires[0][:3]) <= FIRE_WALK else None
    if in_town and not fire:
        return False                                 # 这个 NPC 附近没火堆：留到下次
    if fire:
        if dist(pos, fire[:3]) > max(2.0, (fire[3] or 8) - 2) or dist(pos, fire[:3]) < FIRE_KEEP:
            _stand_by_fire(m, fire[:3], min(FIRE_STAND, max(FIRE_KEEP, (fire[3] or 8) - 2)))
            m.status()
        if dist(m.pos, fire[:3]) > (fire[3] or 8):
            fire = None                              # 没走到（路不通）：退回自己生火
    if not fire:
        names = {i["name"] for i in m.bag_items().get("items", [])}
        if not (m.spell("Basic Campfire") and "Simple Wood" in names):
            m._cook_backoff = time.time() + 600     # 附近没火堆也没木头：10 分钟后（可能已到城镇）再看
            return False
        here = tuple(m.pos)
        m.cast("Basic Campfire")
        m._my_fire = (here, time.time())
        time.sleep(3)
        _stand_by_fire(m, here, FIRE_STAND)          # 篝火生在脚下：挪开再做，不站在火上掉血
    made = 0
    # P32：先按数据库配方材料对一遍背包，缺材料或成品已到上限的配方不做（原来每道各失败一次 code 92 / 119）
    have = {}
    for i in m.bag_items().get("items", []):
        have[i["id"]] = have.get(i["id"], 0) + (i.get("count") or 1)
    for rc in recipes:
        mats, product, cap = _recipe_mats(rc.get("id"))
        if mats is None:
            n_can = 20                               # 数据库查不到：照旧做到报错为止
        else:
            n_can = min([have.get(it, 0) // c for it, c in mats] or [0])
            if cap and product:
                n_can = min(n_can, max(0, cap - have.get(product, 0)))
        for _ in range(min(20, n_can)):
            r = m.a.call("craft", recipe=rc["id"])
            if isinstance(r, dict) and r.get("error"):
                break                                # 缺材料（code 92）等：这道菜不再做
            made += 1
            if mats:
                for it, c in mats:
                    have[it] = have.get(it, 0) - c
            time.sleep(3.2)                          # P32：等上一份读条结束再做下一份，2.2 秒会打断上一份（interrupted）
    if made:
        log(m.a, f"在 {fire[4] if fire else '自己生的营火'} 旁烹饪了 {made} 份食物")
    else:
        m._cook_backoff = time.time() + 1800
    return made > 0


# ---------------- tools ----------------
TOOL_IDS = {"Mining Pick": 2901, "Skinning Knife": 7005, "Blacksmith Hammer": 5956}


def missing_tools(party):
    """用户 2026-11-21：银行里（按本地快照）有的工具也算有，不重复买；要随身带的由 town_bank 路过时取出来。"""
    out = []
    for x in party.members:
        skills = getattr(x, "_skills", set())
        names = {i["name"] for i in x.bag_items().get("items", [])}
        try:
            import crafting as _cr
            banked = set(_cr.bank_mem(x))
        except Exception:   # noqa: BLE001
            banked = set()
        for prof, tool in TOOLS.items():
            if prof in skills and tool not in names and TOOL_IDS.get(tool) not in banked:
                out.append((x.name, tool))
    return out


def group_buy_tools(m, party, at_npc):
    if time.time() - getattr(party, "_tools_t", 0) < 300:
        return False
    party._tools_t = time.time()
    tried = party.__dict__.setdefault("_tool_tried", {})        # (name, tool) → retry after
    by_name = {x.name: x for x in party.members}
    for _n, t in missing_tools(party):
        if t not in _TOOL_BLOCKED and _tool_is_gear(t):
            _TOOL_BLOCKED.add(t)
    blocked = sorted({t for _, t in missing_tools(party) if t in _TOOL_BLOCKED})
    if blocked:
        _log_every(m.a, "toolblocked", 3600, f"[工具] {blocked} 被用户规定（不从商人买武器/护甲）挡住，不去买")
    # P20：退避中的、或已知价格超过可用钱的，不发起全队行程
    need = [(n, t) for n, t in missing_tools(party) if tried.get((n, t), 0) < time.time()
            and t not in _TOOL_BLOCKED and spare(by_name[n]) >= _TOOL_PRICE.get(t, 0)]
    if not need:
        return False
    # P35：按数据库 npc_vendor 只去确实卖这件工具的商人（原来写死的 Brog Hamfist / Kreg Bilmn 都不卖）
    cands = []
    for vname, pos, sold in tool_vendors(getattr(m, "map", 0), {t for _, t in need}):
        if all((vname, t) in _NO_SELL for t in sold):
            continue
        cands.append((vname, *pos, sold))
    if not cands:
        _log_every(m.a, "notoolvendor", 1800, f"数据库里没有卖 {sorted({t for _, t in need})} 的商人，不去买")
        return False
    v = min(cands, key=lambda s: math.dist(m.pos[:2], s[1:3]))
    # 用户 2026-11-22：刚学的采集专业（圣骑士采矿）没有工具就采不了，矿锄 / 剥皮刀可以专程去买（同急救的距离上限）
    lim = MAX_TRIP
    if any(t in ("Mining Pick", "Skinning Knife") for _, t in need):
        try:
            import brain as _bt
            _alv, _plv = _bt._area_level(m.map, v[1:3]), _bt.party_level(party)
        except Exception:   # noqa: BLE001
            _alv, _plv = None, None
        if not (_alv is not None and _plv and _alv > _plv + 3):
            lim = FIRST_AID_TRIP
    if math.dist(m.pos[:2], v[1:3]) > lim:
        return False
    need = [(n, t) for n, t in need if t in v[4]]
    v = v[:4]
    log(m.a, f"全队去 {v[0]} 买专业工具 {need}")

    def buy(mem, ent):
        try:
            buy_recipes(mem, ent)
        except Exception:   # noqa: BLE001
            pass
        want = [t for n, t in need if n == mem.name]
        if not want:
            return None
        goods = mem.a.call("list_goods", target=ent["id"])
        goods = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
        for t in want:
            g = next((g for g in goods if g.get("name") == t), None)
            if not g:
                log(mem.a, f"{v[0]} 不卖 {t}")
                _NO_SELL.add((v[0], t))
                continue
            price = g.get("price") or 0
            _TOOL_PRICE[t] = price
            sp = spare(mem)
            if price > sp:
                tried[(mem.name, t)] = time.time() + 1800
                log(mem.a, f"{t} 要 {price} 铜，可用 {sp} 铜（已留职业技能的钱），30 分钟后再看")
                continue
            r = mem.a.call("buy", target=ent["id"], item=g["id"], count=1)
            if isinstance(r, dict) and "blocked" in str(r.get("error")):
                _TOOL_BLOCKED.add(t)                 # 用户规定不从商人买武器类物品，工具也算：不再为它跑
            if not isinstance(r, dict) or r.get("error"):
                tried[(mem.name, t)] = time.time() + 1800
            log(mem.a, f"购买 {t}:", str(r)[:80])
    at_npc(v[0], v[1:], buy)
    return True


# ---------------- gathering on the way ----------------
def skin_req(level):
    """经典版剥皮所需技能：≤10 级的怪 1；11–20 级（等级 − 10）× 10；20 级以上 等级 × 5。"""
    lv = level or 1
    if lv <= 10:
        return 1
    return (lv - 10) * 10 if lv <= 20 else lv * 5


def _skin_value(m):
    """Skinning 当前技能值（5 分钟缓存）。"""
    return _gather_value(m, "Skinning")


def _gather_value(m, prof):
    """采集技能当前值（5 分钟缓存，采集成功后清掉重读）。"""
    if time.time() - getattr(m, "_gv_t", 0) > 300:
        m._gv = _prof_values(m)
        m._gv_t = time.time()
    return (getattr(m, "_gv", None) or {}).get(prof, 0)


# 用户 2026-11-20「采药为啥一直上不去」：牧师 Herbalism 11 在 Westfall 反复跑去采 Earthroot（15）、Mageroyal（50）、
# Bruiseweed（100），每次「your skill is too low」。按经典版采集所需技能先挡掉够不着的点
NODE_REQ = {"Copper Vein": 1, "Tin Vein": 65, "Incendicite Mineral": 65, "Silver Vein": 75, "Lesser Bloodstone Deposit": 75,
            "Iron Deposit": 125, "Indurium Mineral Vein": 150, "Gold Vein": 155, "Mithril Deposit": 175,
            "Truesilver Deposit": 230, "Dark Iron Deposit": 230, "Small Thorium Vein": 245, "Rich Thorium Vein": 275,
            "Peacebloom": 1, "Silverleaf": 1, "Earthroot": 15, "Mageroyal": 50, "Briarthorn": 70, "Stranglekelp": 85,
            "Bruiseweed": 100, "Wild Steelbloom": 115, "Grave Moss": 120, "Kingsblood": 125, "Liferoot": 150,
            "Fadeleaf": 160, "Goldthorn": 170, "Khadgar's Whisker": 185, "Wintersbite": 195, "Firebloom": 205,
            "Purple Lotus": 210, "Arthas' Tears": 220, "Sungrass": 230, "Blindweed": 235, "Ghost Mushroom": 245,
            "Gromsblood": 250, "Golden Sansam": 260, "Dreamfoil": 270, "Mountain Silversage": 280, "Plaguebloom": 285,
            "Icecap": 290, "Black Lotus": 300}
NODE_RADIUS = 60         # 矿点 / 草药点：原来和剥皮一样只看 30 码，look 里的点多在 40–60 码，路过也不去
NODE_SAFE = 20           # 点 20 码内有活着的敌对怪就不去


def _hostile_near(ents, p, r):
    return any(e.get("kind") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile"
               and math.dist(e["pos"][:2], p[:2]) < r for e in ents)


def gather_nearby(m, ents=None, radius=30):
    """Mine / pick herbs / skin corpses that are close and that this member has the skill for."""
    skills = getattr(m, "_skills", None)
    if skills is None:
        return False
    mine = "Mining" in skills
    herb = "Herbalism" in skills
    skin = "Skinning" in skills
    if not (mine or herb or skin):
        return False
    # P327：12:01–12:34 Linyeshthree「couldn't start gathering — be in range and out of combat」+ Skinning (interrupted) 10 次。
    # 队友还在打、或上次因战斗失败不满 60 秒：先不起手，打完/冷却后再剥
    if time.time() < getattr(m, "_gather_combat_block", 0):
        return False
    _pt = getattr(m, "_party", None)
    if any(x is not m and (x.st or {}).get("combat") for x in (getattr(_pt, "members", None) or [])):
        return False
    ents = ents if ents is not None else m.look(limit=60)
    # cmangos 的矿点 / 草药重生后沿用同一个 GUID：按 id 永久记「采过」会让重生的点再也不去，改成 15 分钟冷却
    _gt = m.__dict__.setdefault("_gathered_t", {})
    _now = time.time()
    done = {k for k, t in _gt.items() if _now - t < 900}
    skin_v = _gather_value(m, "Skinning") if skin else 0
    for e in sorted(ents, key=lambda e: e.get("distance", 99)):
        if e["id"] in done:
            continue
        gs = (e.get("gather_skill") or "").lower()
        node = e.get("kind") == "object" and ((mine and "min" in gs) or (herb and "herb" in gs))
        if e.get("distance", 99) > (max(radius, NODE_RADIUS) if node else radius):
            continue
        # 用户 2026-11-20「盗贼一直没有剥皮」：look 里的尸体不再带 skinnable 字段，能剥皮的尸体是 can 里有 "gather"
        # （Young Goretusk：skinnable None、can ['gather']），原来只认 skinnable，盗贼一次都没剥过（Skinning 还是 1）
        corpse = skin and e.get("kind") == "creature" and not e.get("alive", True) and \
            (e.get("skinnable") or "gather" in (e.get("can") or []))
        if corpse and skin_req(e.get("level")) > skin_v:
            _gt[e["id"]] = _now                  # 技能不够剥这只（比如 Skinning 1 剥 12 级野猪要 20），不去
            continue
        if node:
            prof = "Mining" if "min" in gs else "Herbalism"
            if NODE_REQ.get(e.get("name"), 1) > _gather_value(m, prof):
                _gt[e["id"]] = _now              # 技能不够采这个点，不白跑
                continue
            if _hostile_near(ents, e["pos"], NODE_SAFE) or m.st.get("combat"):
                continue
        if not (node or corpse):
            continue
        try:
            m.status()                         # 21:0x 分析：m.st 是几秒前的缓存，协助打怪中途剥皮被打断（interrupted 10 次/6h）
        except Exception:   # noqa: BLE001
            pass
        if m.st.get("combat") or m.st.get("attacker_details") or \
                any(x.get("id") == getattr(getattr(m, "_party", None), "target", None) and x.get("alive", True)
                    for x in ents):
            return False                       # 16:45 盗贼一边协助打 Coyote 一边剥皮：读条被打断。打完再剥
        _gt[e["id"]] = _now
        # 用户 2026-11-20「盗贼在等剥皮但没工具么」：有剥皮刀，失败原因是读条被打断——队长的服务器跟随
        # （start_follow）在剥皮读条时把人拉走（「couldn't start gathering — be in range」+「Skinning (interrupted)」）。
        # 采集前先停跟随、标记读条中（start_follow 会跳过 _cast_busy 的人），站稳再采
        m._cast_busy = time.time() + 8
        if getattr(m, "_following", False):
            m.a.call("stop_follow")
            m._following = False
        goto(m.a, *e["pos"], tol=2.5, timeout=30)
        time.sleep(0.8)                        # move_to 是异步的：等站稳
        r = m.a.call("gather", target=e["id"])
        m._cast_busy = time.time() + 4.5         # 2026-11-21：保护从真正开始读条算起（原来走路前就设 8 秒，走到时已快过期）
        for _try in range(2):                  # 19:20「too far — move_to the corpse first」：再走近一次重试
            if not (isinstance(r, dict) and "too far" in str(r.get("error"))):
                break
            m.a.call("move_to", x=e["pos"][0], y=e["pos"][1], z=e["pos"][2])
            time.sleep(2.0)
            r = m.a.call("gather", target=e["id"])
            m._cast_busy = time.time() + 4.5
        log(m.a, f"采集 {e['name']}:", str(r)[:160])
        if "out of combat" in str(r):
            m._gather_combat_block = time.time() + 60      # P327：战斗中起手失败，60 秒内不再试
        m._gv_t = 0                            # 采集可能涨了技能：下次重读
        time.sleep(3.5 if corpse else 2.5)     # 读条期间不动
        # 用户 2026-11-23「牧师采集过草药，但背包里找不到」：服务器 gather 只施放采集法术，读条结束后打开拾取窗口，
        # 并不会自动放进背包（工具说明写的「loot into your bags」不对）；人一走动拾取窗口就被释放，东西留在点上。
        # Herbalism 48、Skinning 31 涨了，背包和银行里却一棵草药、一张皮都没有。读条结束后对同一个目标调 loot 拿走
        if isinstance(r, dict) and r.get("ok"):
            got = None
            for _ in range(5):                 # 采草药 / 采矿读条较长：每 1.5 秒试一次，最多约 7.5 秒
                lr = m.a.call("loot", target=e["id"])
                its = (lr.get("items") or []) if isinstance(lr, dict) else []
                if its or (isinstance(lr, dict) and lr.get("remaining")):
                    got = lr
                    break
                if any(x is not m and (x.st or {}).get("combat") for x in (getattr(_pt, "members", None) or [])):
                    break                      # 队友开打了：先去协助（进战延迟），东西下次路过再拿
                time.sleep(1.5)
            log(m.a, f"拾取 {e['name']} 的采集物：" + (
                "、".join(f"{i.get('name')}×{i.get('count', 1)}" for i in got.get("items") or []) +
                (f"；背包满，留在点上：{got.get('remaining')}" if got.get("remaining") else "")
                if got else "什么都没拿到"))
        m._cast_busy = 0
        return True
    return False


# ---------------- buy & learn recipes from vendors we visit ----------------
RECIPE_PREFIX = {"Recipe:": "Cooking", "Pattern:": ("Leatherworking", "Tailoring"),
                 "Plans:": "Blacksmithing", "Schematic:": "Engineering", "Formula:": "Enchanting",
                 "Manual:": "First Aid"}
ALCHEMY_HINTS = ("Potion", "Elixir", "Oil", "Flask", "Transmute")


def _recipe_prof(name):
    for pre, prof in RECIPE_PREFIX.items():
        if name.startswith(pre):
            if pre == "Recipe:" and any(h in name for h in ALCHEMY_HINTS):
                return ("Alchemy",)
            return prof if isinstance(prof, tuple) else (prof,)
    return ()


SKILL_ID_NAME = {185: "Cooking", 129: "First Aid", 197: "Tailoring", 165: "Leatherworking", 164: "Blacksmithing",
                 171: "Alchemy", 202: "Engineering", 333: "Enchanting"}
_RECIPE_REQ = globals().get("_RECIPE_REQ", {})


def recipe_req(item_id):
    """P38：数据库 item_template 里配方要求的 (专业名, 技能等级)；查不到返回 None。"""
    if item_id not in _RECIPE_REQ:
        import sqlite3
        out = None
        try:
            db = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'classic.db')}"
                                 "?mode=ro", uri=True)
            row = db.execute("SELECT RequiredSkill, RequiredSkillRank FROM item_template WHERE entry = ?",
                             (item_id,)).fetchone()
            if row and row[0]:
                out = (SKILL_ID_NAME.get(row[0], str(row[0])), row[1] or 0)
        except Exception:   # noqa: BLE001
            out = None
        _RECIPE_REQ[item_id] = out
    return _RECIPE_REQ[item_id]


def buy_recipes(mem, ent):
    """At a vendor: buy recipes this member can use, hasn't learned, and can afford; learn them.
    P38：先按数据库查专业和技能等级，够不上的不买；包里已有同一张配方不再买；要鱼做原料的不买（没人钓鱼）。"""
    goods = mem.a.call("list_goods", target=ent["id"])
    goods = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
    skills = getattr(mem, "_skills", None) or _known(mem)
    known = {s.get("name") for s in mem.spells()}
    vals = None
    in_bag = {i.get("id") for i in mem.bag_items().get("items", [])}
    bought = 0
    for g in goods:
        profs = _recipe_prof(g.get("name", ""))
        if not profs or not any(p in skills for p in profs):
            continue
        teaches = g["name"].split(":", 1)[1].strip()
        if teaches in known or g.get("id") in in_bag:
            continue
        if any(w in teaches for w in FISH_WORDS):
            continue
        req = recipe_req(g.get("id"))
        if req:
            if vals is None:
                vals = _prof_values(mem)
            if req[0] not in vals or vals[req[0]] < req[1]:
                _log_every(mem.a, f"recipe:{g['name']}", 3600,
                           f"[配方] {g['name']} 不买：要 {req[0]} {req[1]}，现在 {vals.get(req[0], '没学')}")
                continue
        money = mem.bag_items().get("money", 0)
        avail = spare(mem, money)                    # P20：保留职业技能的钱
        if (g.get("price") or 0) > avail:
            _log_every(mem.a, f"recipe:{g['name']}", 1800,
                       f"[配方] {g['name']} 买不起（{g.get('price')} 铜，现有 {money}，可用 {avail}）")
            continue
        r = mem.a.call("buy", target=ent["id"], item=g["id"], count=1)
        if isinstance(r, dict) and r.get("error"):
            continue
        u = mem.a.call("use_item", item=g["id"])
        log(mem.a, f"[配方] 买下并学习 {g['name']}:", str(u)[:60])
        try:
            import materials
            materials.remember_recipes(mem, [{"id": teaches, "name": teaches}])
        except Exception:   # noqa: BLE001
            pass
        mem._spells_t = 0
        bought += 1
    return bought


# ---------------- weapon masters (learn a weapon skill we own an upgrade for) ----------------
WEAPON_MASTERS = [("Woo Ping", -8796, 613, 97), ("Buliwyf Stonehand", -5042, -1197, 509),
                  ("Bixi Wobblebonk", -5042, -1206, 509)]
WEAPON_TRAIN_COST = 1000          # 10 silver per weapon skill in 1.12
WM_TRIP = 900
SKILL_NAME = {0: "Axes", 1: "Two-Handed Axes", 4: "Maces", 5: "Two-Handed Maces", 6: "Polearms",
              7: "Swords", 8: "Two-Handed Swords", 10: "Staves", 13: "Fist Weapons", 15: "Daggers",
              2: "Bows", 3: "Guns", 18: "Crossbows", 16: "Thrown", 19: "Wands"}


def weapon_skill_wanted(x):
    """A weapon in x's bags that x's class can use, x lacks the skill for, and that would be an
    upgrade once learned. Returns (skill name, item) or None."""
    import items as I
    r = x.a.call("skills")
    have = {s["name"] for s in (r.get("skills") or []) if isinstance(r, dict) and s.get("category") == 6}
    eq = x.a.call("equipment")
    for it in x.bag_items().get("items", []):
        inf = I.info(x.a, it["id"]) or {}
        if inf.get("class") != "weapon" or inf.get("subclass_id") not in I.WEAPON.get(x.cls, set()):
            continue
        name = SKILL_NAME.get(inf.get("subclass_id"))
        if not name or name in have:
            continue
        if I.upgrade_value(x.a, x.cls, x.level, eq, inf) > 0:
            return name, it
    return None


def missing_weapon_skills(x):
    """本职业能用、但还没学的武器技能名（按 items.WEAPON 里本职业的武器子类）。"""
    import items as I
    r = x.a.call("skills")
    have = {s["name"] for s in (r.get("skills") or []) if isinstance(r, dict) and s.get("category") == 6}
    return {SKILL_NAME[s] for s in I.WEAPON.get(x.cls, set()) if s in SKILL_NAME and SKILL_NAME[s] not in have}


WM_ALL_MIN_SPARE = 10000   # 留够职业技能钱后还有 1 金以上，就在武器大师处把能学的武器技能全学了
WM_PASSBY = 200            # P35 重开：只为「顺便全学」时，武器大师要在这个距离内才去（不专程）
_WM_NO_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wm_no.json")


def _wm_no_load():
    try:
        return {tuple(t) for t in json.load(open(_WM_NO_FILE))}
    except Exception:   # noqa: BLE001
        return set()


def _wm_no_save():
    try:
        json.dump(sorted(_WM_NO), open(_WM_NO_FILE, "w"), ensure_ascii=False)
    except Exception:   # noqa: BLE001
        pass


# P35：(武器大师, 职业, 技能) 确认不教（热更新保留；P35 重开：写盘，重启后也保留）
_WM_NO = globals().get("_WM_NO") or _wm_no_load()
_WM_TEACH = globals().get("_WM_TEACH", {})   # 武器大师名 → {技能名: 需要等级}（数据库 npc_trainer）
_WM_DB_NAME = {"One-Handed Swords": "Swords", "One-Handed Axes": "Axes", "One-Handed Maces": "Maces"}


def wm_teaches(name):
    """P35 重开：数据库 npc_trainer 里这位武器大师教的武器技能 {技能名: 需要等级}。查不到返回 None。"""
    if name not in _WM_TEACH:
        import sqlite3
        out = None
        try:
            db = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'classic.db')}"
                                 "?mode=ro", uri=True)
            out = {}
            for sname, lvl in db.execute(
                    "SELECT s.SpellName, t.reqlevel FROM creature_template ct "
                    "JOIN npc_trainer t ON t.entry = ct.Entry JOIN spell_template s ON s.Id = t.spell "
                    "WHERE ct.Name = ?", (name,)):
                out[_WM_DB_NAME.get(sname, sname)] = lvl or 1
        except Exception:   # noqa: BLE001
            out = None
        _WM_TEACH[name] = out or None
    return _WM_TEACH[name]


def _wm_can(wm_name, x, skill):
    """这位武器大师会教 x 这个技能吗（数据库 + 已确认不教的记录）。"""
    if (wm_name, x.cls, skill) in _WM_NO:
        return False
    t = wm_teaches(wm_name)
    if t is None:
        return True                      # 数据库查不到时不挡，靠 _WM_NO 记录
    return skill in t and x.level >= t[skill]


def group_weapon_master(m, party, at_npc):
    """武器大师：包里有学了就能用上的武器时专程去（WM_TRIP 内）；
    手头宽裕时，正好在武器大师附近（WM_PASSBY 内）才顺便把本职业还没学的武器技能全部学了。
    P35 重开：按数据库只为这位武器大师确实教的技能发起，清单为空就不去。"""
    if time.time() - getattr(party, "_wm_t", 0) < 600:
        return False
    party._wm_t = time.time()
    best = None
    for wm in sorted(WEAPON_MASTERS, key=lambda t: math.dist(m.pos[:2], t[1:3])):
        d = math.dist(m.pos[:2], wm[1:3])
        if d > WM_TRIP:
            break
        want = {}
        for x in party.members:
            w = weapon_skill_wanted(x)
            if w and not _wm_can(wm[0], x, w[0]):
                w = None
            miss = {s for s in missing_weapon_skills(x) if _wm_can(wm[0], x, s)} if d <= WM_PASSBY else set()
            if w and x.bag_items().get("money", 0) >= WEAPON_TRAIN_COST:
                want[x.name] = (w, miss)
            elif miss and spare(x) >= WM_ALL_MIN_SPARE:
                want[x.name] = (None, miss)
            elif w:
                log(x.a, f"想学武器技能 {w[0]}（为了 {w[1]['name']}），钱不够 10 银，先攒钱")
        if want:
            best = (wm, d, want)
            break
    if not best:
        return False
    wm, d, want = best
    log(m.a, f"全队去武器大师 {wm[0]} 学武器技能 "
             f"{[(n, ([v[0][0]] if v[0] else []) + sorted(v[1])) for n, v in want.items()]}（{round(d)} 码）")

    def learn(mem, ent):
        if mem.name not in want:
            return None
        w, miss = want[mem.name]
        lst = mem.a.call("train", target=ent["id"])
        learnable = (lst.get("learnable") or []) if isinstance(lst, dict) else []
        names = set(miss) | ({w[0]} if w else set())
        # P35 重开：原来训练列表带 error（例如「没有可学的」）时不记，导致 4 分钟后又专程去；
        # 只要拿到了回应（不是连接失败），没出现在可学列表里的技能都记为不教，并写盘
        if isinstance(lst, dict):
            for n in names:
                if not any(n.rstrip("s") in (sp.get("name") or "") for sp in learnable):
                    _WM_NO.add((wm[0], mem.cls, n))
            _wm_no_save()
        cand = [sp for sp in learnable if any(n.rstrip("s") in (sp.get("name") or "") for n in names)]
        if not cand:
            log(mem.a, f"{wm[0]} 不教 {sorted(names)}")
            return None
        avail = spare(mem)
        ids, cost = [], 0
        for sp in sorted(cand, key=lambda s: s.get("cost") or 0):
            if cost + (sp.get("cost") or 0) <= max(avail, WEAPON_TRAIN_COST if w else 0):
                ids.append(sp.get("spell") or sp.get("id"))
                cost += sp.get("cost") or 0
        if not ids:
            return None
        r = mem.a.call("train", target=ent["id"], spells=ids)
        log(mem.a, f"学会武器技能 {[s.get('name') for s in cand[:len(ids)]]}（{cost} 铜）:", str(r)[:80])
        if w:
            try:
                import brain as _b
                _b._CANT_WEAR.pop((mem.name, w[1]["id"]), None)
            except Exception:   # noqa: BLE001
                pass
        mem.equip_upgrades()
        return True
    at_npc(wm[0], wm[1:], learn)
    return True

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
EVERYONE = ["Cooking", "First Aid", "Fishing"]

# trainers (server DB, map 0). Several per profession; the nearest one is used.
TRAINERS = {
    "Cooking": [("Tomas", -9467, -5, 57), ("Stephen Ryback", -8611, 365, 100),
                ("Gremlock Pilsnor", -5594, -546, 399), ("Daryl Riknussun", -4761, -1189, 509)],
    "First Aid": [("Shaina Fuller", -8513, 802, 107), ("Nissa Firestone", -4877, -1149, 513)],
    "Fishing": [("Arnold Leland", -8803, 767, 96), ("Grimnur Stonebrand", -4606, -1094, 512)],
    "Herbalism": [("Herbalist Pomeroy", -9060, 149, 115), ("Tannysa", -8970, 780, 96),
                  ("Reyna Stonebranch", -4881, -1156, 506)],
    "Alchemy": [("Alchemist Mallory", -9056, 153, 115), ("Tel'Athir", -8988, 759, 98),
                ("Vosur Brakthel", -4863, -1238, 502)],
    "Mining": [("Yarr Hammerstone", -5529, -661, 393), ("Geofram Bouldertoe", -4708, -1109, 505)],
    "Blacksmithing": [("Smith Argus", -9457, 88, 58), ("Dane Lindgren", -8425, 609, 95),
                      ("Tognus Flintfire", -5582, -431, 397), ("Groum Stonebeard", -4791, -1127, 499)],
    "Skinning": [("Maris Granger", -8716, 469, 99), ("Balthus Stoneflayer", -4741, -1029, 505)],
    "Leatherworking": [("Adele Fielder", -9376, -74, 65), ("Randal Worth", -8724, 469, 99),
                       ("Gretta Finespindle", -4743, -1020, 505)],
    "Engineering": [("Bronk Guzzlegear", -5531, -669, 393), ("Jemma Quikswitch", -4802, -1249, 502)],
    "Tailoring": [("Lawrence Schneider", -8940, 794, 91), ("Uthrar Threx", -4716, -1060, 504)],
    "Enchanting": [("Betty Quin", -8850, 801, 96), ("Thonys Pillarstone", -4809, -1190, 506)],
}
# profession tools, sold by general / trade supplies vendors
TOOLS = {"Mining": "Mining Pick", "Skinning": "Skinning Knife", "Blacksmithing": "Blacksmith Hammer"}
SUPPLIERS = [("Brog Hamfist", -9465, 10, 57), ("Tharynn Bouden", -9494, 84, 57),
             ("Brother Danil", -8902, -113, 82), ("Kreg Bilmn", -5598, -522, 400)]
_NO_SELL = set()          # (vendor, tool) pairs that turned out not to stock it
GATHER_SKILL = {"Mining": "mining", "Herbalism": "herbalism", "Skinning": "skinning"}
MAX_TRIP = 250          # only "on the way": trainers/vendors this close to the party (yd)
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


def todo(party):
    """[(profession, [member names])] still to learn."""
    need = {}
    for x in party.members:
        if time.time() - getattr(x, "_skills_t", 0) > 300 or not hasattr(x, "_skills"):
            x._skills = _known(x)
            x._skills_t = time.time()
        for prof in PLAN.get(x.name, []) + EVERYONE:
            if prof not in x._skills:
                need.setdefault(prof, []).append(x.name)
    return need


def group_learn(m, party, at_npc):
    """Leader: take the group to the nearest trainer someone still needs (one trainer per call)."""
    if time.time() - getattr(party, "_prof_t", 0) < 120:
        return False
    party._prof_t = time.time()
    need = todo(party)
    tried = party.__dict__.setdefault("_prof_tried", {})        # (name, prof) → retry after
    need = {p: [n for n in ns if tried.get((n, p), 0) < time.time()] for p, ns in need.items()}
    # P20：职业技能优先。付完专业学费后余额不够下一次职业技能的成员先不去
    by_name = {x.name: x for x in party.members}
    for p, ns in need.items():
        for n in list(ns):
            sp = spare(by_name[n])
            if sp < PROF_MIN_COST:
                ns.remove(n)
                tried[(n, p)] = time.time() + 1800
                _log_every(by_name[n].a, f"prof:{p}", 1800,
                           f"先留钱学职业技能，暂不学 {p}（可用 {sp} 铜，至少要 {PROF_MIN_COST}）")
    need = {p: ns for p, ns in need.items() if ns}
    best = None
    for prof, names in need.items():
        for tname, x, y, z in TRAINERS.get(prof, []):
            d = math.dist(m.pos[:2], (x, y))
            lim = FISHING_TRIP if prof == "Fishing" else MAX_TRIP
            if d <= lim and (best is None or d < best[0]):
                best = (d, prof, names, tname, (x, y, z))
    if not best:
        return False
    d, prof, names, tname, pos = best
    import brain as _b
    log(m.a, f"全队去 {tname} 学 {prof}（{'/'.join(names)}，{round(d)} 码，{_b.eta_txt(d)}）")

    def learn(mem, ent):
        if mem.name not in names:
            return None
        lst = mem.a.call("train", target=ent["id"])
        if not isinstance(lst, dict) or lst.get("error"):
            log(mem.a, f"{tname} 不能学: {str(lst)[:80]}")
            return None
        money = lst.get("money", 0)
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
        return ids
    at_npc(tname, pos, learn)
    return True


# ---------------- food ----------------
def is_food(item):
    """Edible: consumables (item class 0) whose name looks like food/drink — never raw materials."""
    return _ITEM_CLASS.get(str(item["id"])) == 0


_FIRES = {}            # map → [(x, y, z, radius, name)]：数据库里的烹饪火堆（spell focus 4）
FIRE_WALK = 50         # 附近这么远内有现成火堆就走过去做饭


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


def cook_all(m, in_town=False):
    """If we know Cooking and carry raw cooking materials, cook everything at a fire.
    in_town=True：在 NPC 旁边顺手做（不受"野外没火堆"的 10 分钟退避限制，但附近没火堆也不自己生火）。"""
    book = m.spells()
    recipes = [s for s in book if s.get("name") and any(
        w in s["name"] for w in ("Roasted", "Charred", "Spiced", "Herb Baked", "Boiled", "Smoked",
                                 "Crab Cake", "Beer Basted", "Kaldorei", "Goretusk", "Coyote",
                                 "Crispy", "Cooked", "Fillet", "Murloc", "Seasoned", "Gooey", "Egg"))]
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
        if dist(pos, fire[:3]) > max(2.0, (fire[3] or 8) - 2):
            goto(m.a, fire[0], fire[1], fire[2], tol=max(2.0, (fire[3] or 8) - 3), timeout=40)
            m.status()
        if dist(m.pos, fire[:3]) > (fire[3] or 8):
            fire = None                              # 没走到（路不通）：退回自己生火
    if not fire:
        names = {i["name"] for i in m.bag_items().get("items", [])}
        if not (m.spell("Basic Campfire") and "Simple Wood" in names):
            m._cook_backoff = time.time() + 600     # 附近没火堆也没木头：10 分钟后（可能已到城镇）再看
            return False
        m.cast("Basic Campfire")
        time.sleep(3)
    made = 0
    for rc in recipes:
        for _ in range(20):
            r = m.a.call("craft", recipe=rc["id"])
            if isinstance(r, dict) and r.get("error"):
                break
            made += 1
            time.sleep(2.2)
    if made:
        log(m.a, f"在 {fire[4] if fire else '自己生的营火'} 旁烹饪了 {made} 份食物")
    else:
        m._cook_backoff = time.time() + 1800
    return made > 0


# ---------------- tools ----------------
def missing_tools(party):
    out = []
    for x in party.members:
        skills = getattr(x, "_skills", set())
        names = {i["name"] for i in x.bag_items().get("items", [])}
        for prof, tool in TOOLS.items():
            if prof in skills and tool not in names:
                out.append((x.name, tool))
    return out


def group_buy_tools(m, party, at_npc):
    if time.time() - getattr(party, "_tools_t", 0) < 300:
        return False
    party._tools_t = time.time()
    tried = party.__dict__.setdefault("_tool_tried", {})        # (name, tool) → retry after
    by_name = {x.name: x for x in party.members}
    # P20：退避中的、或已知价格超过可用钱的，不发起全队行程
    need = [(n, t) for n, t in missing_tools(party) if tried.get((n, t), 0) < time.time()
            and spare(by_name[n]) >= _TOOL_PRICE.get(t, 0)]
    if not need:
        return False
    cands = [s for s in SUPPLIERS if not all((s[0], t) in _NO_SELL for _, t in need)]
    if not cands:
        return False
    v = min(cands, key=lambda s: math.dist(m.pos[:2], s[1:3]))
    if math.dist(m.pos[:2], v[1:3]) > MAX_TRIP:
        return False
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
            if not isinstance(r, dict) or r.get("error"):
                tried[(mem.name, t)] = time.time() + 1800
            log(mem.a, f"购买 {t}:", str(r)[:80])
    at_npc(v[0], v[1:], buy)
    return True


# ---------------- gathering on the way ----------------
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
    ents = ents if ents is not None else m.look(limit=60)
    done = m.__dict__.setdefault("_gathered", set())
    for e in sorted(ents, key=lambda e: e.get("distance", 99)):
        if e["id"] in done or e.get("distance", 99) > radius:
            continue
        gs = (e.get("gather_skill") or "").lower()
        ok = (e.get("kind") == "object" and ((mine and "min" in gs) or (herb and "herb" in gs))) or \
             (skin and e.get("kind") == "creature" and not e.get("alive", True) and e.get("skinnable"))
        if not ok:
            continue
        done.add(e["id"])
        goto(m.a, *e["pos"], tol=2.5, timeout=30)
        r = m.a.call("gather", target=e["id"])
        log(m.a, f"采集 {e['name']}:", str(r)[:90])
        time.sleep(2.5)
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


def buy_recipes(mem, ent):
    """At a vendor: buy recipes this member can use, hasn't learned, and can afford; learn them."""
    goods = mem.a.call("list_goods", target=ent["id"])
    goods = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
    skills = getattr(mem, "_skills", None) or _known(mem)
    known = {s.get("name") for s in mem.spells()}
    bought = 0
    for g in goods:
        profs = _recipe_prof(g.get("name", ""))
        if not profs or not any(p in skills for p in profs):
            continue
        teaches = g["name"].split(":", 1)[1].strip()
        if teaches in known:
            continue
        if any(w in teaches for w in FISH_WORDS):   # P20：现在没人钓鱼，要鱼做原料的配方不买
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


def group_weapon_master(m, party, at_npc):
    if time.time() - getattr(party, "_wm_t", 0) < 600:
        return False
    party._wm_t = time.time()
    want = {}
    for x in party.members:
        w = weapon_skill_wanted(x)
        if w and x.bag_items().get("money", 0) >= WEAPON_TRAIN_COST:
            want[x.name] = w
        elif w:
            log(x.a, f"想学武器技能 {w[0]}（为了 {w[1]['name']}），钱不够 10 银，先攒钱")
    if not want:
        return False
    wm = min(WEAPON_MASTERS, key=lambda t: math.dist(m.pos[:2], t[1:3]))
    d = math.dist(m.pos[:2], wm[1:3])
    if d > WM_TRIP:
        return False
    log(m.a, f"全队去武器大师 {wm[0]} 学武器技能 {[(n, w[0]) for n, w in want.items()]}（{round(d)} 码）")

    def learn(mem, ent):
        if mem.name not in want:
            return None
        lst = mem.a.call("train", target=ent["id"])
        cand = [sp for sp in (lst.get("learnable") or []) if isinstance(lst, dict)
                and want[mem.name][0].rstrip("s") in (sp.get("name") or "")]
        if not cand:
            log(mem.a, f"{wm[0]} 不教 {want[mem.name][0]}")
            return None
        r = mem.a.call("train", target=ent["id"], spells=[cand[0].get("spell") or cand[0].get("id")])
        log(mem.a, f"学会武器技能 {want[mem.name][0]}:", str(r)[:80])
        try:
            import brain as _b
            _b._CANT_WEAR.pop((mem.name, want[mem.name][1]["id"]), None)
        except Exception:   # noqa: BLE001
            pass
        mem.equip_upgrades()
        return True
    at_npc(wm[0], wm[1:], learn)
    return True

"""Route crafting materials to the character who uses them, then craft with known recipes.

Same party → trade during bag cleanup. Other party → mail from a nearby mailbox (banks are per
character, so mail is the only way to hand items across towns); if no mailbox / no money, keep it.
"""
import json
import os
import time

from lib import dist, goto, log

CLOTH = ("Linen Cloth", "Wool Cloth", "Silk Cloth", "Mageweave Cloth", "Runecloth", "Felcloth")
ORE = ("Ore", " Bar", "Rough Stone", "Coarse Stone", "Heavy Stone", "Solid Stone", "Dense Stone",
       "Malachite", "Tigerseye", "Shadowgem", "Moss Agate", "Lesser Moonstone", "Jade", "Citrine")
HERBS = ("Peacebloom", "Silverleaf", "Earthroot", "Mageroyal", "Briarthorn", "Stranglekelp",
         "Bruiseweed", "Wild Steelbloom", "Grave Moss", "Kingsblood", "Liferoot", "Fadeleaf",
         "Goldthorn", "Khadgar's Whisker", "Wintersbite", "Firebloom", "Purple Lotus",
         "Arthas' Tears", "Sungrass", "Blindweed", "Ghost Mushroom", "Gromsblood", "Golden Sansam",
         "Dreamfoil", "Mountain Silversage", "Plaguebloom", "Icecap", "Black Lotus", "Swiftthistle")
LEATHER = ("Light Leather", "Medium Leather", "Heavy Leather", "Thick Leather", "Rugged Leather",
           "Ruined Leather Scraps", "Light Hide", "Medium Hide", "Heavy Hide", "Thick Hide", "Rugged Hide")
ENCHANT = ("Strange Dust", "Soul Dust", "Vision Dust", "Dream Dust", "Illusion Dust",
           "Magic Essence", "Astral Essence", "Mystic Essence", "Nether Essence", "Eternal Essence",
           "Small Glimmering Shard", "Large Glimmering Shard", "Small Glowing Shard",
           "Large Glowing Shard", "Small Radiant Shard", "Large Radiant Shard", "Small Brilliant Shard")

# category → crafter per party (A = Northshire/Elwynn, B = Dun Morogh)
ROUTES = {
    "cloth":   {"A": "Linyeshfive", "B": "Linyeshfive"},
    "ore":     {"A": "Linyeshone", "B": "Linyeshtwo"},
    "herb":    {"A": "Linyeshfour", "B": "Linyeshfour"},
    "leather": {"A": "Linyeshthree", "B": "Linyeshthree"},
    "enchant": {"A": "Linyeshfive", "B": "Linyeshfive"},
}
KEEP_CLOTH_FOR_FIRST_AID = 20     # one stack of bandages
POSTAGE = 30            # copper per mail
RECIPES = os.path.join(os.path.dirname(__file__), "recipes.json")


def mail_ok(r, want_item=True):
    """P72：send_mail 成功 = 没有 error、ok 为真，并且要寄物品时返回的 item 不为空。
    原来 item 传的是整数 id，cmangos-mcp 用 as_str() 读 item，整数被当成没传：服务器寄出一封没有附件的空信、
    照扣 30 铜邮费、返回 ok:true / item:""，bot 记「成功」，物品还在包里，下次又寄。"""
    if not isinstance(r, dict) or r.get("error") or r.get("ok") is False:
        return False
    return bool(r.get("item")) if want_item else True


def category(name):
    if any(c == name for c in CLOTH):
        return "cloth"
    # P36 补充：原来 " Bar" 按子串匹配，任务物品 Barrel of Barleybrew Scalder（" Barleybrew"）被当成矿交易，
    # 每次都「cannot be traded (soulbound/quest item)」。金属锭只认以 " Bar" 结尾的名字
    if name.endswith(" Bar") or any(w in name for w in ORE if w != " Bar"):
        return "ore"
    if name in HERBS:
        return "herb"
    if name in LEATHER:
        return "leather"
    if name in ENCHANT:
        return "enchant"
    return None


def plan(party):
    """{giver: [(item, recipient_name, same_party)]}"""
    names = {x.name for x in party.members}
    out = {}
    for x in party.members:
        items = x.bag_items().get("items", [])
        cloth_kept = 0
        # 只有学了急救（会做绷带）的人才留布做绷带；其他人的布全部交给裁缝（裁缝会急救时也留一组，
        # 再由 bandage_upkeep 交易给同队没布的人）
        # P36 重开：原来「没学急救也先留 20 块」让 A 队的 13/12 块布一直扣在手里，B 队两人会急救却 0 布、0 绷带
        keep_cloth = KEEP_CLOTH_FOR_FIRST_AID if best_bandage_recipe(x) else 0
        for it in items:
            cat = category(it["name"])
            if not cat:
                continue
            to = ROUTES[cat].get(party.name)
            if not to or to == x.name:
                continue
            # 用户 2026-11-21：全队的亚麻布都给法师练裁缝，不再留着做绷带
            # 用户 2026-11-22：急救冲到 FA_GOAL 之前亚麻布先留着冲急救，不交给裁缝
            if cat == "cloth" and it["name"] == "Linen Cloth" and fa_hold(x):
                continue
            if cat == "cloth" and it["name"] != "Linen Cloth" and cloth_kept < keep_cloth:
                cloth_kept += it["count"]
                continue                            # keep some cloth for own bandages
            out.setdefault(x.name, []).append((it, to, to in names))
    return out


def hand_over(m, party, trade_fn):
    """Same-party materials: trade them over (up to 6 stacks per trade)."""
    moved = 0
    by = {x.name: x for x in party.members}
    for giver, lst in plan(party).items():
        same = {}
        for it, to, inside in lst:
            if inside:
                same.setdefault(to, []).append(it["id"])
        for to, ids in same.items():
            for i in range(0, len(ids), 6):
                if trade_fn(by[giver], by[to], ids[i:i + 6]):
                    moved += len(ids[i:i + 6])
                    log(m.a, f"[材料] {giver} → {to}：{len(ids[i:i + 6])} 组")
    return moved


def mail_out(m, party):
    """Other-party materials: send by mail if a mailbox is right here."""
    sent = 0
    for x in party.members:
        lst = [(it, to) for it, to, inside in plan(party).get(x.name, []) if not inside]
        if not lst:
            continue
        box = next((e for e in x.look(limit=40) if e.get("kind") == "object"
                    and ("Mailbox" in e.get("name", "") or e.get("go_type") == 19)), None)
        if not box:
            continue
        goto(x.a, *box["pos"], tol=3)
        for it, to in lst:
            if x.bag_items().get("money", 0) < POSTAGE:
                log(x.a, "[材料] 邮费不够，材料先留在包里")
                break
            r = x.a.call("send_mail", target=box["id"], to=to, subject=f"材料 {it['name']}",
                         body="自动转交生活职业材料", item=str(it["id"]))
            ok = mail_ok(r)
            log(x.a, f"[材料] 邮寄 {it['name']}×{it['count']} → {to}:", "OK" if ok else str(r)[:80])
            sent += ok
    return sent


_BOXES = {}             # map → [(x, y, z)]：数据库里的邮箱（gameobject type 19）
MAIL_WALK = 80          # 在城镇 NPC 旁时，这么远内有邮箱就去收一次信
MAIL_EVERY = 600        # 每人最多 10 分钟查一次（邮件本身有约 1 小时投递延迟，查太勤没用）


def mailboxes(map_id):
    if map_id not in _BOXES:
        import sqlite3
        db = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "classic.db")
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            _BOXES[map_id] = con.execute(
                "SELECT g.position_x, g.position_y, g.position_z FROM gameobject g JOIN gameobject_template t "
                "ON t.entry = g.id WHERE t.type = 19 AND g.map = ?", (map_id,)).fetchall()
        except Exception:   # noqa: BLE001
            _BOXES[map_id] = []
    return _BOXES[map_id]


def _mail_list(r):
    if isinstance(r, list):
        return r
    if isinstance(r, dict):
        for k in ("mails", "inbox", "mail", "items"):
            if isinstance(r.get(k), list):
                return r[k]
    return []


def mail_in(x, force=False):
    """回城时收邮件：附近有邮箱就走过去，把每封信里的钱和物品都取出来，再删掉空信。
    货到付款（COD）的信不收，免得被扣钱；包满了剩下的留在信里，下次再取。
    force=True：人工指令触发，不受 MAIL_EVERY 间隔限制。"""
    if (not force and time.time() - getattr(x, "_mail_at", 0) < MAIL_EVERY) or x.st.get("combat"):
        return 0
    x._mail_at = time.time()
    x.status()                                  # 位置要用最新的（全队刚走到邮箱旁，缓存的位置可能还是出发点）
    boxes = mailboxes(x.st.get("map", 0))
    now = time.time()
    # P232：某个邮箱坐标走到旁边看不到邮箱（数据库坐标和实体对不上），全队 30 分钟内不再白跑这个坐标
    near = [b for b in boxes if dist(x.pos, b) <= MAIL_WALK
            and _NOBOX.get((x.st.get("map", 0), round(b[0]), round(b[1])), 0) < now]
    if not near:
        if force:
            log(x.a, "[邮件] 附近 80 码内没有邮箱")
        return 0
    b = min(near, key=lambda q: dist(x.pos, q))
    if dist(x.pos, b) > 4:
        goto(x.a, *b, tol=3, timeout=45)
    x.status()

    def _box(r):
        return next((e for e in x.look(limit=60) if e.get("kind") == "object"
                     and (e.get("go_type") == 19 or "Mailbox" in e.get("name", "")) and e.get("distance", 99) < r), None)
    box = _box(8)
    if not box:
        # 本地寻路常停在邮箱 17–38 码外（邮箱贴墙，坐标点走不到）：视野里能看到邮箱就按它的实体位置再走一次
        far = _box(60)
        if far:
            goto(x.a, *far["pos"], tol=3, timeout=45)
            box = _box(8)
    if not box:
        _NOBOX[(x.st.get("map", 0), round(b[0]), round(b[1]))] = time.time() + 1800
        log(x.a, f"[邮件] 走到邮箱坐标旁但没看到邮箱（{[round(v) for v in x.pos]}，离数据库坐标 {round(dist(x.pos, b))} 码），"
                 f"这个坐标 30 分钟内全队不再去")
        return 0
    mails = _mail_list(x.a.call("check_mail", target=box["id"]))
    if not mails and force:
        log(x.a, "[邮件] 邮箱是空的")
    got = 0
    for ml in mails:
        if not isinstance(ml, dict) or ml.get("id") is None:
            continue
        if ml.get("cod"):
            log(x.a, f"[邮件] 跳过货到付款的信：{ml.get('subject', '')}（{ml.get('cod')} 铜）")
            continue
        has_stuff = ml.get("money") or ml.get("items")
        if has_stuff:
            r = x.a.call("take_mail", target=box["id"], mail=ml["id"])
            ok = not (isinstance(r, dict) and r.get("error"))
            names = [i.get("name") for i in ml.get("items") or [] if isinstance(i, dict)]
            log(x.a, f"[邮件] 收取 {ml.get('sender', '?')} 的信 {names or ''} {ml.get('money') or 0} 铜:",
                "OK" if ok else str(r)[:80])
            if not ok:
                continue
            got += 1
        if ml["id"] in _UNDELETABLE:
            continue                                   # 服务器删不掉的空信：不再每次都删一遍
        r = x.a.call("delete_mail", target=box["id"], mail=ml["id"])
        if isinstance(r, dict) and "take_mail first" in str(r.get("error") or ""):
            # 用户 2026-11-21「这个动作出错」：check_mail 显示 items=[]、money=0，take_mail 也回 took_items=[]、items_left=0，
            # delete_mail 却一直报「still has money or items」（服务器问题，benilla issue）。收取一次再删，还不行就记下不再删
            x.a.call("take_mail", target=box["id"], mail=ml["id"])
            r2 = x.a.call("delete_mail", target=box["id"], mail=ml["id"])
            if isinstance(r2, dict) and r2.get("error"):
                _UNDELETABLE.add(ml["id"])
                log(x.a, f"[邮件] {ml.get('sender', '?')} 的信「{ml.get('subject', '')}」（#{ml['id']}）已是空信但服务器不让删，"
                         f"以后跳过它")
    return got


_NOBOX = globals().get("_NOBOX") or {}   # (地图, 邮箱 x, y) → 到这个时间前不再去（P232，热更新保留）
_UNDELETABLE = globals().get("_UNDELETABLE") or set()   # 服务器删不掉的空信 id（热更新保留）


# ---------------- crafting ----------------
def known_recipes(m):
    try:
        allr = json.load(open(RECIPES))
    except (OSError, ValueError):
        allr = {}
    return allr.get(m.name, [])


def remember_recipes(m, learned):
    try:
        allr = json.load(open(RECIPES))
    except (OSError, ValueError):
        allr = {}
    cur = allr.setdefault(m.name, [])
    for sp in learned or []:
        sid = sp.get("spell") or sp.get("id")
        if sid and sid not in [c["id"] for c in cur]:
            cur.append({"id": sid, "name": sp.get("name")})
    json.dump(allr, open(RECIPES, "w"), ensure_ascii=False, indent=1)


_COOK_WORDS = ("Roasted", "Charred", "Spiced", "Herb Baked", "Boiled", "Smoked", "Crab Cake", "Beer Basted",
               "Kaldorei", "Goretusk", "Coyote", "Crispy", "Cooked", "Fillet", "Murloc", "Seasoned", "Gooey",
               "Smallfish", "Egg", "Meat", "Steak")


_FOCUS_CACHE = {}


def _needs_focus(rc):
    """小问题（第 30 轮）：配方要站在火堆/铁砧旁（spell_template.RequiresSpellFocus > 0）。
    Blood Sausage 不在 _COOK_WORDS 里，战士在野外反复做，code 94 60 分钟 5 次。"""
    key = rc.get("id")
    if key in _FOCUS_CACHE:
        return _FOCUS_CACHE[key]
    v = False
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'classic.db')}?mode=ro",
                             uri=True)
        if isinstance(key, int) or str(key).isdigit():
            row = db.execute("SELECT RequiresSpellFocus FROM spell_template WHERE Id = ?", (int(key),)).fetchone()
        else:
            row = db.execute("SELECT MAX(RequiresSpellFocus) FROM spell_template WHERE SpellName = ?",
                             (rc.get("name") or key,)).fetchone()
        v = bool(row and row[0])
        db.close()
    except Exception:   # noqa: BLE001
        pass
    _FOCUS_CACHE[key] = v
    return v


def craft_all(m, budget_s=60):
    """Make everything our recipes allow with what's in the bags (skill-ups + useful items).
    裁缝：先把亚麻布织成布卷，再优先做包（每个包 3 布卷 + 3 粗线），剩下的布卷才拿去做别的冲技能。"""
    t0 = time.time()
    made = 0
    first = ("Bolt of Linen Cloth", "Linen Bag", "Bolt of Woolen Cloth", "Woolen Bag")
    recipes = sorted(known_recipes(m), key=lambda rc: first.index(rc.get("name")) if rc.get("name") in first else 99)
    # P32：烹饪要站在火堆旁，由 professions.cook_all 负责；这里做会在野外报 code 94 / 缺材料 code 92
    recipes = [rc for rc in recipes if not any(w in (rc.get("name") or "") for w in _COOK_WORDS)
               and not _needs_focus(rc)]
    if fa_hold(m):                               # 用户 2026-11-22：急救冲 75 之前亚麻布不做布卷 / 衣服
        recipes = [rc for rc in recipes if "Linen" not in (rc.get("name") or "")]
    # 绷带只由 fa_train / bandage_upkeep 做（到 75 后不做不涨熟练度的，用户 2026-11-22）
    recipes = [rc for rc in recipes if not (rc.get("name") or "").endswith("Bandage")]
    # P245：先按数据库配方材料对一遍背包，材料不够的配方直接跳过（原来 craft 调用不报错、事后才 code 92 REAGENTS）
    try:
        import professions as _P
        have = {}
        for i in m.bag_items().get("items", []):
            have[i["id"]] = have.get(i["id"], 0) + (i.get("count") or 1)
    except Exception:   # noqa: BLE001
        _P, have = None, None
    skipped = []
    for rc in recipes:
        n_can = 999
        mats = None
        if _P is not None:
            mats = _P._recipe_mats(rc.get("id"))[0]
            if mats is not None:
                n_can = min([have.get(it, 0) // c for it, c in mats] or [0])
                if n_can <= 0:
                    skipped.append(rc.get("name"))
                    continue
        n_done = 0
        while time.time() - t0 < budget_s and n_done < n_can:
            r = m.a.call("craft", recipe=rc["id"])
            if isinstance(r, dict) and r.get("error"):
                break
            made += 1
            n_done += 1
            if mats:                                  # P351：配方之间共用布卷 / 线 / 染料，做完一件要把用掉的材料从 have 里扣掉，否则后面的配方按旧数量判断、被服务器拒（code 92）
                for it, c in mats:
                    have[it] = have.get(it, 0) - c
            time.sleep(3.2)
    if skipped:
        log_once = getattr(m, "_craft_skip_log", 0)
        if time.time() - log_once > 600:
            m._craft_skip_log = time.time()
            log(m.a, f"[制作] 材料不够，跳过：{', '.join(str(s) for s in skipped[:6])}")
    if made:
        log(m.a, f"[制作] 用配方做了 {made} 件")
    return made


# ---------------- bandages ----------------
BANDAGES = ("Runecloth Bandage", "Heavy Mageweave Bandage", "Mageweave Bandage", "Heavy Silk Bandage",
            "Silk Bandage", "Heavy Wool Bandage", "Wool Bandage", "Heavy Linen Bandage", "Linen Bandage")
BANDAGE_CLOTH = {"Linen Bandage": "Linen Cloth", "Heavy Linen Bandage": "Linen Cloth",
                 "Wool Bandage": "Wool Cloth", "Heavy Wool Bandage": "Wool Cloth",
                 "Silk Bandage": "Silk Cloth", "Heavy Silk Bandage": "Silk Cloth",
                 "Mageweave Bandage": "Mageweave Cloth", "Heavy Mageweave Bandage": "Mageweave Cloth",
                 "Runecloth Bandage": "Runecloth"}
BANDAGE_CLOTH_PER = {"Linen Bandage": 1, "Heavy Linen Bandage": 2, "Wool Bandage": 1, "Heavy Wool Bandage": 2,
                     "Silk Bandage": 1, "Heavy Silk Bandage": 2, "Mageweave Bandage": 1, "Heavy Mageweave Bandage": 2,
                     "Runecloth Bandage": 1}
BANDAGE_TARGET = 20


# ---------------- 急救冲技能（用户 2026-11-22：所有人急救冲到 75，再去学下一级；缺布就刷西部荒野掉布的怪） ----------------
FA_GOAL = 75
# (配方, 每个要几块亚麻布, 变黄, 变灰)；classic SkillLineAbility
FA_RECIPES = (("Heavy Linen Bandage", 2, 50, 100), ("Linen Bandage", 1, 30, 60))
FA_CRAFT_S = 90          # 每人每次最多做这么久
_FA = globals().get("_FA", {})       # 名字 → (时间, 技能值)


def fa_value(x, fresh=False):
    c = _FA.get(x.name)
    if c and not fresh and time.time() - c[0] < 120:
        return c[1]
    try:
        r = x.a.call("skills")
        s = next((s for s in (r.get("skills") or []) if s.get("name") == "First Aid"), None)
        v = (s.get("value") or 0) if s else 0
        mx = (s.get("max") or 0) if s else 0
    except Exception:   # noqa: BLE001
        return c[1] if c else FA_GOAL
    _FA[x.name] = (time.time(), v, mx)
    return v


def fa_max(x):
    fa_value(x)
    c = _FA.get(x.name)
    return c[2] if c and len(c) > 2 else 0


def fa_can_gain(x, recipe_name):
    """用这个配方做绷带还能不能涨急救（到了上限，或配方变灰，都不能）。"""
    v, mx = fa_value(x), fa_max(x)
    if mx and v >= mx:
        return False
    rc = next((r for r in FA_RECIPES if r[0] == recipe_name), None)
    return rc is None or _fa_chance(v, rc[2], rc[3]) > 0


def _fa_chance(v, yellow, grey):
    if v >= grey:
        return 0.0
    return 1.0 if v < yellow else (grey - v) / max(1, grey - yellow)


def fa_recipe(x, v):
    """涨技能最划算（每块布期望涨的点数最高）且会做的绷带：(名字, 每个几块布, 变黄, 变灰) 或 None。"""
    known = {s.get("name") for s in x.spells()}
    best = None
    for name, per, y, g in FA_RECIPES:
        if name in known:
            p = _fa_chance(v, y, g) / per
            if p > 0 and (best is None or p > best[0]):
                best = (p, (name, per, y, g))
    return best[1] if best else None


def fa_cloth_need(x, v=None):
    """从现在的技能值冲到 FA_GOAL 期望要几块亚麻布（没有能涨技能的配方时按 Heavy Linen 算）。"""
    v = fa_value(x) if v is None else v
    rc = FA_RECIPES[0] if v >= 40 else (fa_recipe(x, v) or FA_RECIPES[0])   # 40 级以上按要去学的 Heavy Linen 算
    _n, per, y, g = rc
    need = 0.0
    for s in range(v, FA_GOAL):
        p = _fa_chance(s, y, g)
        need += per / p if p else per * 3
    return int(need + 0.999)


def fa_hold(x):
    """这个人的亚麻布要留着冲急救（自己或队友还没到 FA_GOAL）：裁缝 / 做布卷先别用。"""
    party = getattr(x, "_party", None)
    members = party.members if party is not None else [x]
    return any(fa_value(y) < FA_GOAL for y in members)


def fa_train(m, party, trade_fn):
    """急救没到 FA_GOAL 的人：先从队友那里拿亚麻布（队友留够自己冲技能要的），再做涨技能最快的绷带。"""
    lagging = [x for x in party.members if fa_value(x, fresh=True) < FA_GOAL]
    if not lagging:
        return False
    did = False
    for x in sorted(lagging, key=lambda y: -fa_value(y)):
        v = fa_value(x)
        if v >= 40 and "Heavy Linen Bandage" not in {s.get("name") for s in x.spells()}:
            log_every_fa(x, f"[急救] {x.name} 急救 {v}，先去训练师学 Heavy Linen Bandage 再做（亚麻绷带快变灰，做了浪费布）")
            continue
        rc = fa_recipe(x, v)
        if not rc:
            log_every_fa(x, f"[急救] {x.name} 急救 {v}，会的绷带都不涨技能了，要去训练师学 Heavy Linen Bandage")
            continue
        name, per, _y, _g = rc
        need = fa_cloth_need(x, v)
        mine = count(x, ("Linen Cloth",))
        if mine < need:
            for y in sorted((y for y in party.members if y is not x), key=lambda y: -count(y, ("Linen Cloth",))):
                spare_y = count(y, ("Linen Cloth",)) - (fa_cloth_need(y) if fa_value(y) < FA_GOAL else 0)
                if spare_y <= 0:
                    continue
                stacks = [i["id"] for i in y.bag_items().get("items", []) if i["name"] == "Linen Cloth"]
                if stacks and trade_fn(y, x, stacks[:6]):
                    log(x.a, f"[急救] {y.name} 给了亚麻布（{x.name} 冲急救还要约 {need} 块）")
                    did = True
                if count(x, ("Linen Cloth",)) >= need:
                    break
        t0, made, v0 = time.time(), 0, v
        # P306：02:15 Linyeshthree 赶路被攻击后在 Westfall 野外做了 11 个绷带（35 秒），2 分钟后被 Fleshripper 打死。
        # 在战斗中 / 身边有人在打自己时不做绷带，做的过程中每 2 个检查一次，进战斗立刻停手
        try:
            _s = x.status() or {}
        except Exception:   # noqa: BLE001
            _s = {}
        if _s.get("combat") or _s.get("attacker_details"):
            log_every_fa(x, f"[急救] P306 {x.name} 在战斗中 / 被攻击，不做绷带")
            continue
        while time.time() - t0 < FA_CRAFT_S and count(x, ("Linen Cloth",)) >= per:
            r = x.a.call("craft", recipe=name)
            if isinstance(r, dict) and r.get("error"):
                log(x.a, f"[急救] 做 {name} 失败：{str(r.get('error'))[:80]}")
                break
            made += 1
            time.sleep(3.2)
            if made % 2 == 0:
                try:
                    _s = x.status() or {}
                except Exception:   # noqa: BLE001
                    _s = {}
                if _s.get("combat") or _s.get("attacker_details"):
                    log(x.a, f"[急救] P306 做到第 {made} 个时进入战斗，停手去还击")
                    break
            if made % 4 == 0:
                v = fa_value(x, fresh=True)
                if v >= FA_GOAL:
                    break
                nrc = fa_recipe(x, v)
                if not nrc:
                    break
                name, per = nrc[0], nrc[1]
        if made:
            v = fa_value(x, fresh=True)
            log(x.a, f"[急救] 做了 {made} 个 {name}，急救 {v0} → {v}（目标 {FA_GOAL}，还剩亚麻布 {count(x, ('Linen Cloth',))}）")
            did = True
    return did


# ---------------- 急救 75 以后接着冲（用户 2026-11-26「其他角色的布料刷急救」）----------------
# 法师（ROUTES["cloth"]，裁缝）的布留给裁缝，其他人用自己包里的布做绷带冲急救，直到上限（学了 Journeyman 是 150）：
#   1. 75–79：Wool Bandage 要 80 才能学，先用 Heavy Linen Bandage 冲到 80。自己没亚麻布就从队友（含法师）那拿，
#      只拿冲到 80 期望要的块数（法师裁缝 62 级时卡在粗线不够，亚麻布有富余）；
#   2. ≥80 且会 Wool Bandage / Heavy Wool Bandage：用自己的毛料做涨技能最快的那种，做到不涨或布用完。
# 学 Wool Bandage 由 professions.todo 的急救训练（v >= 80 且没学）安排。
FA2_RECIPES = (("Heavy Wool Bandage", "Wool Cloth", 2, 140, 180), ("Wool Bandage", "Wool Cloth", 1, 115, 150),
               ("Heavy Linen Bandage", "Linen Cloth", 2, 50, 100))
FA2_WOOL_AT = 80


def fa2_recipe(x, v, known=None):
    """75 以后：会做、还能涨、身上有布的配方里，每块布期望涨得最多的 (名字, 布, 每个几块, 变黄, 变灰)。"""
    known = known if known is not None else {s.get("name") for s in x.spells()}
    best = None
    for rc in FA2_RECIPES:
        name, cloth, per, y, g = rc
        if name not in known or count(x, (cloth,)) < per:
            continue
        p = _fa_chance(v, y, g) / per
        if p > 0 and (best is None or p > best[0]):
            best = (p, rc)
    return best[1] if best else None


def _fa2_linen_need(v):
    """Heavy Linen Bandage 从 v 冲到 FA2_WOOL_AT 期望要几块亚麻布。"""
    return int(sum(2 / max(_fa_chance(s, 50, 100), 0.05) for s in range(v, FA2_WOOL_AT)) + 0.999)


def fa2_linen_reserve(party):
    """队友（法师以外）冲急救到 FA2_WOOL_AT 还缺的亚麻布块数：法师纺布卷时留着这么多。"""
    tailor = ROUTES["cloth"].get(party.name)
    n = 0
    for x in party.members:
        if x.name == tailor:
            continue
        v = fa_value(x)
        if FA_GOAL <= v < FA2_WOOL_AT and "Heavy Linen Bandage" in {s.get("name") for s in x.spells()}:
            n += max(0, _fa2_linen_need(v) - count(x, ("Linen Cloth",)))
    return n


def fa2_share(party, trade_fn):
    """75–79、会 Heavy Linen、身上亚麻布不够冲到 80 的人，从法师（裁缝）或已经 ≥80 的队友那拿刚好够的亚麻布（按块数拆）。"""
    tailor = ROUTES["cloth"].get(party.name)
    moved = 0
    for x in party.members:
        if x.name == tailor:
            continue
        v = fa_value(x, fresh=True)
        if not (FA_GOAL <= v < FA2_WOOL_AT) or "Heavy Linen Bandage" not in {s.get("name") for s in x.spells()}:
            continue
        need = _fa2_linen_need(v) - count(x, ("Linen Cloth",))
        if need <= 0:
            continue
        donors = [y for y in party.members if y is not x and (y.name == tailor or fa_value(y) >= FA2_WOOL_AT)]
        for y in sorted(donors, key=lambda y: -count(y, ("Linen Cloth",))):
            st = sorted((i for i in y.bag_items().get("items", []) if i["name"] == "Linen Cloth"),
                        key=lambda i: -(i.get("count") or 1))
            if not st:
                continue
            n = min(need, st[0].get("count") or 1)
            if trade_fn(y, x, [(st[0]["id"], n)]):
                log(x.a, f"[急救] {y.name} 给了 {n} 块亚麻布（{x.name} 急救 {v}，冲到 {FA2_WOOL_AT} 学 Wool Bandage）")
                moved += n
                need -= n
            if need <= 0:
                break
    # 会 Wool Bandage、毛料不够的人（2026-11-26 09:30：战士急救 92、会 Wool Bandage，身上 0 块毛料；
    # 盗贼 / 牧师 / 圣骑士 78，还用不了毛料，身上 83 块）：从现在用不了毛料的队友（法师除外）那拿，
    # 拿到 Wool Bandage 变黄（115）前必涨的块数为止
    for x in party.members:
        if x.name == tailor:
            continue
        v, mx = fa_value(x), fa_max(x)
        known = {s.get("name") for s in x.spells()}
        if "Wool Bandage" not in known or v >= 115 or (mx and v >= mx):
            continue
        need = (115 - v) - count(x, ("Wool Cloth",))
        if need <= 0:
            continue
        donors = [y for y in party.members if y is not x and y.name != tailor
                  and (fa_value(y) < FA2_WOOL_AT or "Wool Bandage" not in {s.get("name") for s in y.spells()})]
        for y in sorted(donors, key=lambda y: -count(y, ("Wool Cloth",))):
            st = sorted((i for i in y.bag_items().get("items", []) if i["name"] == "Wool Cloth"),
                        key=lambda i: -(i.get("count") or 1))
            if not st:
                continue
            n = min(need, st[0].get("count") or 1)
            if trade_fn(y, x, [(st[0]["id"], n)]):
                log(x.a, f"[急救] {y.name} 给了 {n} 块毛料（{y.name} 急救还用不了毛料；{x.name} 急救 {v}，用 Wool Bandage 冲）")
                moved += n
                need -= n
            if need <= 0:
                break
    return moved


TAILOR_LINEN_GREY = 125      # 裁缝到这个值，亚麻布配方都不再涨裁缝
TAILOR_LINEN_KEEP = 6        # 法师留这么多亚麻布（3 块亚麻布卷，够做一个 Linen Bag）


def _skill_value(x, name):
    try:
        r = x.a.call("skills")
        s = next((s for s in (r.get("skills") or []) if s.get("name") == name), None)
        return (s.get("value") or 0) if s else 0
    except Exception:   # noqa: BLE001
        return 0


def fa2_craft(x, party, budget_s=FA_CRAFT_S):
    """一个人用自己的布做绷带冲急救（见上）。返回做了几个。调用方持有 x.lock。
    用户 2026-12-01「法师可以做这个（厚亚麻绷带）」：法师（裁缝）急救 75、会 Heavy Linen Bandage、身上 60 块亚麻布，
    原来因为「布留给裁缝」一律跳过，全队 17:47 起每轮都报「没人能用自己的布冲急救」。裁缝 ≥TAILOR_LINEN_GREY 时
    亚麻布已经练不了裁缝：法师只用亚麻布做 Heavy Linen Bandage，留 TAILOR_LINEN_KEEP 块，毛料照旧留给裁缝。"""
    linen_only = False
    if x.name == ROUTES["cloth"].get(party.name):
        if _skill_value(x, "Tailoring") < TAILOR_LINEN_GREY:
            return 0
        linen_only = True
    v, mx = fa_value(x, fresh=True), fa_max(x)
    if v < FA_GOAL or (mx and v >= mx):
        return 0
    try:
        _s = x.status() or {}
    except Exception:   # noqa: BLE001
        _s = {}
    if _s.get("combat") or _s.get("attacker_details") or (_s.get("life") or {}).get("state", "alive") != "alive":
        return 0
    known = {s.get("name") for s in x.spells()}

    def _pick(v):
        if not linen_only:
            return fa2_recipe(x, v, known)
        rc = FA2_RECIPES[2]                                  # Heavy Linen Bandage
        if (rc[0] in known and count(x, ("Linen Cloth",)) - TAILOR_LINEN_KEEP >= rc[2]
                and _fa_chance(v, rc[3], rc[4]) > 0):
            return rc
        return None
    rc = _pick(v)
    if not rc:
        if linen_only:
            return 0
        if v >= FA2_WOOL_AT and "Wool Bandage" not in known and count(x, ("Wool Cloth",)):
            log_every_fa(x, f"[急救] {x.name} 急救 {v}，要去训练师学 Wool Bandage 才能用毛料冲")
        return 0
    t0, made, v0 = time.time(), 0, v
    while time.time() - t0 < budget_s:
        name, cloth, per = rc[0], rc[1], rc[2]
        r = x.a.call("craft", recipe=name)
        if isinstance(r, dict) and r.get("error"):
            log(x.a, f"[急救] 做 {name} 失败：{str(r.get('error'))[:80]}")
            break
        made += 1
        time.sleep(3.2)
        if made % 2 == 0:
            try:
                _s = x.status() or {}
            except Exception:   # noqa: BLE001
                _s = {}
            if _s.get("combat") or _s.get("attacker_details"):
                log(x.a, f"[急救] P306 做到第 {made} 个时进入战斗，停手去还击")
                break
        if made % 3 == 0 or count(x, (cloth,)) < per + (TAILOR_LINEN_KEEP if linen_only else 0):
            v = fa_value(x, fresh=True)
            if mx and v >= mx:
                break
            rc = _pick(v)
            if not rc:
                break
    if made:
        v = fa_value(x, fresh=True)
        log(x.a, f"[急救] 用自己的布做了 {made} 个绷带，急救 {v0} → {v}"
                 f"（还剩亚麻布 {count(x, ('Linen Cloth',))}、毛料 {count(x, ('Wool Cloth',))}）")
    return made


def fa_cloth_deficit(party):
    """全队冲到 FA_GOAL 还缺几块亚麻布（<=0 表示够了）。"""
    lag = [x for x in party.members if fa_value(x) < FA_GOAL]
    if not lag:
        return 0
    have = sum(count(x, ("Linen Cloth",)) for x in party.members)
    return sum(fa_cloth_need(x) for x in lag) - have


def log_every_fa(x, msg, every=900):
    k = "_fa_log_" + msg[:30]
    if time.time() - x.__dict__.get(k, 0) > every:
        x.__dict__[k] = time.time()
        log(x.a, msg)


def count(m, names):
    return sum(i["count"] for i in m.bag_items().get("items", []) if i["name"] in names)


def best_bandage_recipe(m):
    known = {s.get("name") for s in m.spells()}
    for b in BANDAGES:
        if b in known:
            return b
    return None


def bandage_upkeep(m, party, trade_fn):
    """Everyone keeps a stack of bandages; cloth comes from teammates if we have none."""
    try:
        if fa_train(m, party, trade_fn):          # 用户 2026-11-22：急救没到 FA_GOAL 的先用布冲技能
            pass
    except Exception as ex:   # noqa: BLE001
        log(m.a, f"[急救] 冲技能出错：{repr(ex)[:100]}")
    # P36 补充：B 的战士每次都从法师那拿走布（战士 12→18 个绷带，法师一直 0 个）。改成绷带少的人先补，
    # 会急救的人只有自己绷带 ≥10 个、并且比接收的人多时才把布让出去
    for x in sorted(party.members, key=lambda y: count(y, BANDAGES)):
        rc = best_bandage_recipe(x)
        if not rc:
            continue
        if fa_value(x) >= FA_GOAL and not fa_can_gain(x, rc):
            continue                            # 用户 2026-11-22：急救到 75 后不做不涨熟练度的绷带
        have = count(x, BANDAGES)
        if have >= BANDAGE_TARGET:
            continue
        cloth = BANDAGE_CLOTH[rc]
        if cloth == "Linen Cloth" and x.name == ROUTES["cloth"].get(party.name):
            continue                            # 用户 2026-11-21：法师的亚麻布全拿去练裁缝，不做绷带
        per = BANDAGE_CLOTH_PER.get(rc, 1)
        need = BANDAGE_TARGET - have
        mine = count(x, (cloth,))
        if mine < need * per:
            donors = sorted((y for y in party.members if y is not x
                             and not (cloth == "Linen Cloth" and y.name == ROUTES["cloth"].get(party.name))
                             and (not best_bandage_recipe(y)
                                  or (count(y, BANDAGES) >= 10 and count(y, BANDAGES) > have))),
                            key=lambda y: -count(y, (cloth,)))
            for y in donors:
                stacks = [i["id"] for i in y.bag_items().get("items", []) if i["name"] == cloth]
                if stacks and trade_fn(y, x, stacks[:1]):
                    log(x.a, f"[绷带] {y.name} 给了 {cloth}")
                    break
        # 每个绷带要几块布：Heavy 系列要 2 块。原来按 1 块算，布不够时服务器报 code 92 REAGENTS（6 小时 8 次）；
        # craft 是排队成功就返回 ok，缺材料是事后的事件，所以要在这里先算好能做几个
        for _ in range(min(need, count(x, (cloth,)) // per)):
            r = x.a.call("craft", recipe=rc)
            if isinstance(r, dict) and r.get("error"):
                break
            time.sleep(3.2)
        log(x.a, f"[绷带] 现在有 {count(x, BANDAGES)} 个")


def use_bandage(m):
    """Apply our best bandage to ourselves unless recently bandaged. Returns True if used."""
    auras = {a.get("name") for a in m.st.get("auras", []) if isinstance(a, dict)}
    if "Recently Bandaged" in auras or time.time() - getattr(m, "_bandaged", 0) < 61:
        return False
    # 绷带是引导技能，挨一下打就断（First Aid interrupted，6 小时 12 次，都在「赶路时被攻击」之后）。
    # 有怪在打自己时不用，先打完
    try:
        m.status()
    except Exception:   # noqa: BLE001
        pass
    if m.st.get("attackers") or m.st.get("attacker_details"):
        return False
    for i in m.bag_items().get("items", []):
        if i["name"] in BANDAGES:
            m.a.call("use_item", item=i["id"])
            m._bandaged = time.time()
            log(m.a, f"使用 {i['name']} 回血")
            time.sleep(8.5)            # bandages channel ~8 s
            return True
    return False


# ---------------- crafted products → teammates ----------------
PRODUCTS = [
    # (name substring, who wants it, how many each)
    ("Healing Potion", "all", 5),
    ("Mana Potion", "mana", 5),
    ("Sharpening Stone", "melee", 3),
    ("Weightstone", "melee", 3),
    ("Armor Kit", "melee", 3),
    ("Elixir of Lion's Strength", "melee", 2),
    ("Elixir of Minor Agility", "melee", 2),
    ("Elixir of Minor Fortitude", "all", 2),
    ("Elixir of Wisdom", "mana", 2),
]
MELEE = {"warrior", "rogue", "paladin"}
MANA = {"paladin", "priest", "mage", "warlock", "druid", "shaman", "hunter"}


def _wants(cls, who):
    return who == "all" or (who == "melee" and cls in MELEE) or (who == "mana" and cls in MANA)


def share_products(m, party, trade_fn):
    """Give crafted consumables to the teammates who benefit (keeps the crafter's own share)."""
    for giver in party.members:
        for it in giver.bag_items().get("items", []):
            if ":" in it.get("name", "") or it.get("name") in getattr(giver, "_untradable", set()):
                continue   # P71：「Recipe: Elixir of Minor Agility」也含「Elixir of Minor Agility」，配方被当成药剂来回交易
            rule = next((r for r in PRODUCTS if r[0] in it["name"]), None)
            if not rule:
                continue
            _, who, each = rule
            spare = it["count"] - (each if _wants(giver.cls, who) else 0)
            for x in party.members:
                if spare <= 0:
                    break
                if x is giver or not _wants(x.cls, who):
                    continue
                if count(x, (it["name"],)) >= each:
                    continue
                if trade_fn(giver, x, [it["id"]]):        # whole stack moves; it's re-split next time
                    log(m.a, f"[成品] {it['name']} {giver.name} → {x.name}")
                    spare = 0


def use_potions(m, st):
    """In combat: healing potion < 25% HP, mana potion < 15% mana (2 min shared cooldown)."""
    if time.time() - getattr(m, "_potion_t", 0) < 120:
        return False
    hp = st.get("hp_pct", 100)
    pw = st.get("power", {})
    want = None
    try:
        import rolectl as RC
        ph, pm = RC.param(m, "POTION_HP", 25), RC.param(m, "POTION_MANA", 15)
    except Exception:   # noqa: BLE001
        ph, pm = 25, 15
    if hp < ph:
        want = "Healing Potion"
    elif pw.get("type") == "mana" and pw.get("pct", 100) < pm:
        want = "Mana Potion"
    if not want:
        return False
    for i in m.bag_items().get("items", []):
        if want in i["name"]:
            m.a.call("use_item", item=i["id"])
            m._potion_t = time.time()
            log(m.a, f"喝 {i['name']}")
            return True
    return False


# ---------------- buff elixirs / scrolls: before a fight ----------------
# 法术名里的关键词 → 适合的职业（None = 所有职业都有用）
BUFF_FIT = (
    ("Strength", {"warrior", "paladin", "rogue", "shaman", "druid", "hunter"}),
    ("Agility", {"rogue", "hunter", "warrior", "druid"}),
    ("Intellect", {"mage", "priest", "warlock", "paladin", "shaman", "druid"}),
    ("Wisdom", {"mage", "priest", "warlock", "paladin", "shaman", "druid"}),
    ("Spirit", {"priest", "mage", "druid"}),
    ("Stamina", None), ("Fortitude", None), ("Armor", None), ("Defense", None), ("Protection", None),
)


def _buff_fit(cls, spell):
    for kw, classes in BUFF_FIT:
        if kw in spell:
            return classes is None or cls in classes
    return False                                  # 认不出效果的（如 Regeneration）不在开战前用


_BUFF_GROUPS = (("Stamina", "Fortitude"),)    # P197：同组 buff 互相顶替（更强的已在身上就不重复用）
_BUFF_SKIP_T = {}


def _skip_note(m, item, why):
    """B5 排查：包里有药剂/卷轴但没用时，每 30 分钟记一次原因。"""
    k = (m.name, item)
    if time.time() - _BUFF_SKIP_T.get(k, 0) > 1800:
        _BUFF_SKIP_T[k] = time.time()
        log(m.a, f"[药剂] 有 {item} 但开战前不用：{why}")


def pre_fight_buffs(m, st):
    """开战前：包里有 buff 类药剂（Elixir）或卷轴（Scroll of …），且身上没有对应效果，就先用掉。
    只用适合本职业的（力量给近战、智力给施法者，耐力/护甲人人可用），回血回蓝的药水不在这里用。"""
    import items as I
    auras = {a.get("name") if isinstance(a, dict) else str(a) for a in st.get("auras", [])}
    used = []
    bag = m.bag_items().get("items", [])
    # B5 复查：确认 pre_fight_buffs 确实被调用，并列出包里的药剂/卷轴（每 30 分钟一行）
    if time.time() - getattr(m, "_prebuff_log_t", 0) > 1800:
        m._prebuff_log_t = time.time()
        log(m.a, f"[药剂] 开战前检查：包里 {[f"{i.get('name')}×{i.get('count') or 1}" if 'Potion' in str(i.get('name', '')) else i.get('name') for i in bag if str(i.get('name', '')).startswith(('Elixir', 'Scroll of')) or 'Potion' in str(i.get('name', ''))]}")   # P743：药水也列出来，日志看得出缺药
    for it in bag:
        n = it.get("name", "")
        if not (n.startswith("Elixir") or n.startswith("Scroll of")):
            continue
        inf = I.info(m.a, it["id"]) or {}
        if inf.get("class") != "consumable" or (inf.get("required_level") or 0) > (m.level or 1):
            _skip_note(m, n, f"class={inf.get('class')} 需要等级={inf.get('required_level')}")
            continue
        spell = next((s.get("name") for s in inf.get("spells") or [] if s.get("trigger") == "on_use"), None)
        if not spell or spell in auras or not _buff_fit(m.cls, spell):
            if spell not in auras:
                _skip_note(m, n, f"效果={spell} 不适合 {m.cls}" if spell else "没有使用效果")
            continue
        # P197：Stamina 与 Power Word: Fortitude 等同组，身上已有更强的同组效果时用卷轴会被弹回（code 7 AURA_BOUNCED）
        _grp = next((g for g in _BUFF_GROUPS if any(k in spell for k in g)), None)
        if _grp and any(any(k in a for k in _grp) for a in auras if isinstance(a, str)):
            _skip_note(m, n, f"身上已有同组效果（{spell}）")
            continue
        # P197：同一效果 30 分钟内只用一次（卷轴持续 30 分钟；被弹回时也不要每场重发）
        _pt = m.__dict__.setdefault("_prebuff_used_t", {})
        if time.time() - _pt.get(spell, 0) < 1700:
            continue
        r = m.a.call("use_item", item=it["id"])
        ok = not (isinstance(r, dict) and r.get("error"))
        log(m.a, f"开战前使用 {n}（{spell}）:", "OK" if ok else str(r)[:60])
        _pt[spell] = time.time()
        if ok:
            auras.add(spell)                      # 同效果的第二瓶（同名卷轴）这次不再用
            used.append(n)
    return used


# ---------------- weapon stones / armor kits (melee, out of combat) ----------------
BUFF_ITEMS = ("Sharpening Stone", "Weightstone", "Armor Kit")
_UNSUPPORTED = set()
_BUFF_TRY = {}
BUFF_RETRY_S = 6 * 3600

def apply_buff_items(m):
    """Melee: apply a stone / armor kit every ~30 min. If the server says it needs a target item we
    can't give, remember and stop trying."""
    if m.cls not in MELEE or m.st.get("combat"):
        return False
    t = m.__dict__.setdefault("_buff_item_t", {})
    # P350：use_item 只能自用，磨刀石 / 护甲片要点在装备上，服务器返回 ok 但随后事件报 code 38 ITEM_GONE（物品没消耗）。
    # 以前计时器挂在 Member 上，重进角色 / 重载后清零，15:30–15:47 同一人 6 次；改成模块级按角色记，失败后 6 小时内不再试
    _who = str(getattr(m, "name", None) or getattr(m.a, "n", None) or id(m))
    for i in m.bag_items().get("items", []):
        kind = next((k for k in BUFF_ITEMS if k in i["name"]), None)
        if not kind or kind in _UNSUPPORTED or time.time() - t.get(kind, 0) < 1800:
            continue
        if time.time() - _BUFF_TRY.get((_who, kind), 0) < BUFF_RETRY_S:
            continue
        # P719：api 001939 起 use_item 要带 item_slot（磨刀石/护甲片用在身上的装备上），不带返回 "pass item"
        # 且随后记 cast failed (interrupted)。护甲片挑身上有的 chest/legs/feet/hands，磨刀石用 main_hand；没有合适部位就跳过。
        _slot = None
        try:
            _worn = (m.a.call("equipment") or {}).get("slots") or {}
            _cands = ("main_hand",) if kind != "Armor Kit" else ("chest", "legs", "feet", "hands")
            _slot = next((s for s in _cands if _worn.get(s)), None)
        except Exception as e:   # noqa: BLE001
            log_every_fa(m, f"[P719] 读装备失败：{str(e)[:60]}", 600)
        if not _slot:
            log_every_fa(m, f"[P719] {i['name']} 身上没有可用部位，跳过", 1800)
            continue
        _BUFF_TRY[(_who, kind)] = time.time()
        r = m.a.call("use_item", item=i["id"], item_slot=_slot)
        log_every_fa(m, f"[P719] {i['name']} → {_slot}：{str(r)[:60]}", 600)
        if isinstance(r, dict) and r.get("error"):
            _UNSUPPORTED.add(kind)
            log(m.a, f"{i['name']} 不能自动使用（{str(r.get('error'))[:60]}），只做分配")
            continue
        t[kind] = time.time()
        log(m.a, f"使用 {i['name']}")
        time.sleep(3.5)
        return True
    return False

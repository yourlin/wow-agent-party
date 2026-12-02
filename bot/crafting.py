"""用材料练制作类专业（用户 2026-11-20 16:40：裁缝拿到布料就做东西练技能；同样材料优先练得多的配方；
做出来没用的低阶物品卖掉；其他生活职业也一样）。

数据：bot/craft_skill.json（scripts/export_craft_skills.py 从 SkillLineAbility.dbc + classic.db 导出）：
配方的专业、变黄 / 变灰的技能值、材料和产物。
选配方：对自己会的、还没变灰、包里材料够的配方，按「每份材料期望涨多少技能」排序——
  涨技能概率：技能 < 变黄 → 1；变黄到变灰之间 →（变灰 − 技能）/（变灰 − 变黄）。
  材料成本：原材料 1 / 个；商人卖的（线、染料、瓶子）0.25 / 个；中间品（布卷、皮革）按做它的配方折算回原材料。
  得分 = 概率 / 成本，挑最高的做一件，重读技能再挑下一件（技能涨了，颜色会变）。
不做：烹饪（professions.cook_all 在火堆旁做）、急救（materials.bandage_upkeep）、要站在铁砧 / 熔炉旁的配方（附近没有）。
留着：每种布料至少 BANDAGE_KEEP 个做绷带；当前任务要收集的物品。
做出来的东西照常走清包规则：没人穿的白装卖掉，绿装先分给队友，布卷 / 皮革这类中间品只要队里有配方用得上就留着（reagents_for）。
"""
import json
import math
import os
import time

from lib import log

HERE = os.path.dirname(os.path.abspath(__file__))
_DATA = globals().get("_DATA") or {}
CRAFT_PROFS = ("Tailoring", "Leatherworking", "Blacksmithing", "Alchemy", "Engineering", "Cooking")
# 用户 2026-11-28「加上做饭，用掉生肉」：烹饪配方要烹饪火（spell focus 4）。脱战做饭前先放 Basic Campfire（818，
# 消耗 1 根 Simple Wood 4470，商人卖 38 铜），火在旁边的这段时间里 focus 4 的配方才算能做
COOK_FOCUS = 4
CAMPFIRE_SPELL = 818
SIMPLE_WOOD = 4470
WOOD_KEEP = 3                     # 会烹饪的人身上留几根木头
FIRE_S = 50                       # 篝火能用这么久（游戏里约 1 分钟）
_FIRE = globals().get("_FIRE", {})   # {角色名: 篝火点着的时间}
BANDAGE_KEEP = 5                  # 每种布料留这么多做绷带（B 没治疗，绷带要紧）
CLOTH = {2589: "Linen Cloth", 2592: "Wool Cloth", 4306: "Silk Cloth", 4338: "Mageweave Cloth", 14047: "Runecloth"}
EVERY = 600                       # 同一个人最多 10 分钟做一轮
CAST_S = 3.3
_HOLD_LINEN = {"on": False}       # 用户 2026-11-22：急救冲 75 期间亚麻布不用于裁缝（tick 里按 materials.fa_hold 设）


def _set_hold(m):
    try:
        import materials as _mt
        _HOLD_LINEN["on"] = _mt.fa_hold(m)
    except Exception:   # noqa: BLE001
        _HOLD_LINEN["on"] = False


def data():
    p = os.path.join(HERE, "craft_skill.json")
    mt = os.path.getmtime(p)
    if _DATA.get("_mt") != mt:
        d = json.load(open(p))
        _DATA.clear()
        _DATA.update(d)
        _DATA["_mt"] = mt
        _DATA["_by_item"] = {}
        for sid, v in d.items():
            if not sid.startswith("_"):
                _DATA["_by_item"].setdefault(v["item"], []).append(sid)
    return _DATA


def _cost(item, depth=0):
    d = data()
    if item in d.get("_vendor_items", []):
        return 0.25
    if depth < 2:
        for sid in d["_by_item"].get(item, []):
            r = d[sid]
            return sum(c * _cost(i, depth + 1) for i, c in r["reagents"]) / r["n"]
    return 1.0


def chance(r, skill):
    if skill >= r["grey"]:
        return 0.0
    if skill < r["yellow"]:
        return 1.0
    return (r["grey"] - skill) / max(1, r["grey"] - r["yellow"])


def known(m):
    """自己法术书里有的、属于制作类专业的配方 → {spell_id: 配方数据}。"""
    d = data()
    sb = m.a.call("spellbook")
    ids = {str(s.get("id")) for s in (sb.get("spells") or [])} if isinstance(sb, dict) else set()
    return {sid: d[sid] for sid in ids if sid in d and d[sid]["prof"] in CRAFT_PROFS}


def reagents_for(party):
    """队里有人会的配方用得上的材料 id（清包时留着，比如布卷、皮革）。10 分钟缓存。"""
    c = getattr(party, "_reag_cache", None)
    if c and time.time() - c[0] < 600:
        return c[1]
    out = set()
    for x in party.members:
        try:
            for r in known(x).values():
                out |= {i for i, _ in r["reagents"]}
        except Exception:   # noqa: BLE001
            pass
    party._reag_cache = (time.time(), out)
    return out


_GREEN_LOG = globals().get("_GREEN_LOG") or {}


def _log_green_skip(r, sk):
    """P564：限频（每配方 30 分钟一条）记录因技能 ≥ green 不买料。best() 没有 m / agent，直接 print 到 run.log。"""
    try:
        if time.time() - _GREEN_LOG.get(r["name"], 0) < 1800:
            return
        _GREEN_LOG[r["name"]] = time.time()
        print(f"[{time.strftime('%H:%M:%S')}] [P564] 技能 {sk}，{r['name']} green {r.get('green')}（≥green 涨点概率低），不为它买料", flush=True)
    except Exception:   # noqa: BLE001
        pass


def best(recipes, skills, have, vendor=None, cap=True, owned=None, fire=True):
    """[(得分, spell_id, 配方, 能做几件, 要买的 {物品: 数量})]，按得分从高到低。
    vendor：商人卖的物品 id 集合（站在商人旁时传入）——这些材料缺了可以现买，只买刚好够做的数量；
    不在商人旁（野外）就只用包里现有的材料，不为了做东西提前买瓶子 / 线。
    cap：最多做到这个配方变灰（再做不涨技能）。
    owned：背包 + 银行（按记录）里已有的专业工具 id。用户 2026-11-21：附魔棒这类工具每个等级有一个就够，
    在银行里也算有，不再做"""
    out = []
    vend = set(vendor or ())
    owned = owned or set()
    for sid, r in recipes.items():
        if r.get("focus") and not (r.get("focus") == COOK_FOCUS and fire):
            continue
        if r.get("item") in TOOL_IDS and r.get("item") in owned:
            continue
        sk = skills.get(r["prof"], 0)
        p = chance(r, sk)
        if p <= 0 or sk < r["req"]:
            continue
        k = None
        for i, c in r["reagents"]:
            if i in vend:
                continue                               # 商人现买，不限件数
            keep = BANDAGE_KEEP if i in CLOTH and i != 2589 else 0   # 亚麻布全拿来练裁缝（用户 2026-11-21）
            if i == 2589 and _HOLD_LINEN.get("on"):
                keep = 10 ** 6                         # 用户 2026-11-22：急救冲 75 之前亚麻布留着做绷带
            k_i = max(0, have.get(i, 0) - keep) // c
            k = k_i if k is None else min(k, k_i)
        if k is None:
            k = r["grey"] - sk                         # 全是商人卖的材料：最多做到变灰
        if cap:
            k = min(k, max(1, r["grey"] - sk))
        if k < 1:
            continue
        buy = {}
        for i, c in r["reagents"]:
            if i in vend and have.get(i, 0) < c * k:
                buy[i] = c * k - have.get(i, 0)
        # P564：技能 ≥ green（灰绿之间涨点概率很低）的配方，不为它去商人买料（包里 / 银行里现成的材料照常做）
        if buy and sk >= r.get("green", 10 ** 6):
            _log_green_skip(r, sk)
            continue
        cost = sum(c * _cost(i) for i, c in r["reagents"]) or 1.0
        out.append((p / cost, sid, r, k, buy))
    return sorted(out, key=lambda t: (-t[0], -_sell_price(t[2].get("item"))))


_SELL = globals().get("_SELL", {})


def _sell_price(item):
    """产物卖店价（铜）。涨技能效率一样时做更值钱的那件（用户 2026-11-21：选性价比最高的；做出来没用的卖店）。"""
    if item not in _SELL:
        try:
            import sqlite3
            db = sqlite3.connect(f"file:{os.path.join(HERE, '..', 'data', 'classic.db')}?mode=ro", uri=True)
            r = db.execute("SELECT SellPrice FROM item_template WHERE entry = ?", (item,)).fetchone()
            db.close()
            _SELL[item] = (r[0] or 0) if r else 0
        except Exception:   # noqa: BLE001
            _SELL[item] = 0
    return _SELL[item]


def _have(inv):
    have = {}
    for it in inv.get("items", []):
        have[it["id"]] = have.get(it["id"], 0) + (it.get("count") or 1)
    return have


# 专业工具：附魔棒（铜 / 银 / 金 / 真银 / 奥金）、工程扳手、微调器、矿锄、剥皮刀、铁匠锤、火石
TOOL_IDS = {6218, 6339, 11130, 11145, 16207, 6219, 10498, 2901, 7005, 5956, 4471}


def owned_tools(m):
    """背包里 + 银行记录里已有的专业工具 id（银行按上次开银行的记录，不专门跑去确认）。"""
    ids = {it["id"] for it in m.bag_items().get("items", []) if it["id"] in TOOL_IDS}
    return ids | {i for i in bank_mem(m) if i in TOOL_IDS}


def buy_for_crafting(m, vendor_ent, money_keep=0):
    """站在商人旁：按包里的原材料能做几件，把缺的商人材料（瓶子、线、染料）一次买够（用户 2026-11-20：
    比如现在的草药能做 5 瓶药水，就一次买 5 个瓶子，不提前买）。返回买了几样。"""
    _set_hold(m)
    if _buy_blocked(m, "商人旁补材料"):
        return 0
    recipes = _drop_nogain(m, known(m))
    if not recipes:
        return 0
    g = m.a.call("list_goods", target=vendor_ent["id"])
    goods = {x.get("id"): x for x in ((g.get("items") or g.get("goods") or []) if isinstance(g, dict) else [])}
    if not goods:
        return 0
    import professions as P
    have = _have(m.bag_items())
    skills = P._prof_values(m)
    st = m.status() or {}
    money = st.get("money") or 0
    bought, spent, plan = 0, 0, {}
    for score, sid, r, k, buy in best(recipes, skills, have, vendor=set(goods), owned=owned_tools(m)):
        if not buy:
            continue
        for i, n in buy.items():
            plan[i] = max(plan.get(i, 0), n)
    # 用户 2026-11-28「加上做饭」：会做饭的人路过卖 Simple Wood 的商人就补到 WOOD_KEEP 根（点篝火用）
    if SIMPLE_WOOD in goods and any(r.get("prof") == "Cooking" for r in recipes.values()) \
            and have.get(SIMPLE_WOOD, 0) < WOOD_KEEP:
        plan[SIMPLE_WOOD] = max(plan.get(SIMPLE_WOOD, 0), WOOD_KEEP - have.get(SIMPLE_WOOD, 0))
    for i, n in plan.items():
        price = (goods[i].get("price") or 0) * n
        if money - spent - price < money_keep:
            continue
        r = m.a.call("buy", target=vendor_ent["id"], item=i, count=n)
        if isinstance(r, dict) and r.get("ok"):
            bought += 1
            spent += r.get("spent") or price
    if bought:
        log(m.a, f"[练专业] 按现有材料买够商人材料 {bought} 样（{', '.join(goods[i].get('name', str(i)) for i in plan)}），"
                 f"花 {spent} 铜")
    return bought


# ---------------- 专程去买线（用户 2026-11-21：法师有布卷却做不了衣服——路过的商人不卖粗线） ----------------
SUPPLY_WALK = 600                 # 这么远内有卖材料的商人就去买（用户 2026-11-23：回城做药水只差瓶子就去买；原 350 码，城里常够不着）
_SUPPLIERS = globals().get("_SUPPLIERS", {})
_SUPPLY_GAP = globals().get("_SUPPLY_GAP", {})      # P336：{(角色, 缺口物品 id 元组): 上次去买的时间}


def suppliers(map_id, item_ids):
    """数据库里卖这些材料的商人 [(名字, x, y, z)]（按地图缓存）。"""
    key = (map_id, tuple(sorted(item_ids)))
    if key not in _SUPPLIERS:
        import sqlite3
        out = []
        try:
            db = sqlite3.connect(f"file:{os.path.join(HERE, '..', 'data', 'classic.db')}?mode=ro", uri=True)
            q = ("SELECT DISTINCT ct.Name, c.position_x, c.position_y, c.position_z FROM npc_vendor v "
                 "JOIN creature_template ct ON ct.Entry = v.entry JOIN creature c ON c.id = ct.Entry "
                 f"WHERE c.map = ? AND v.item IN ({','.join('?' * len(item_ids))})")
            out = [tuple(r) for r in db.execute(q, (map_id, *item_ids))]
            # 用户 2026-11-23「缺瓶子就去买，哪里买查攻略」：很多商人的货单在 npc_vendor_template（按 VendorTemplateId），
            # 原来只查 npc_vendor，卖 Empty Vial 的 56 个刷新点漏掉 3 个（西部荒野 / 赤脊山的都在 npc_vendor 里，一起查保险）
            q2 = ("SELECT DISTINCT ct.Name, c.position_x, c.position_y, c.position_z FROM npc_vendor_template v "
                  "JOIN creature_template ct ON ct.VendorTemplateId = v.entry JOIN creature c ON c.id = ct.Entry "
                  f"WHERE c.map = ? AND v.item IN ({','.join('?' * len(item_ids))})")
            out = sorted(set(out) | {tuple(r) for r in db.execute(q2, (map_id, *item_ids))})
            db.close()
        except Exception:   # noqa: BLE001
            pass
        _SUPPLIERS[key] = out
    return _SUPPLIERS[key]


def _names(ids):
    """物品 id → 名字（classic.db），日志用。"""
    import sqlite3
    try:
        db = sqlite3.connect(f"file:{os.path.join(HERE, '..', 'data', 'classic.db')}?mode=ro", uri=True)
        out = [(db.execute("SELECT name FROM item_template WHERE entry = ?", (i,)).fetchone() or [str(i)])[0]
               for i in sorted(ids)]
        db.close()
        return "、".join(out)
    except Exception:   # noqa: BLE001
        return ", ".join(str(i) for i in sorted(ids))


def fetch_supplies(m, money_keep=0):
    """包里的材料能做出涨技能的东西、只差商人卖的线 / 染料时，去附近卖它们的商人那里一次买够。
    选哪件做照旧按「每份材料涨技能最多」排（best），布卷是中间品，按两块布折算成本。返回是否去买了。"""
    _set_hold(m)
    if _buy_blocked(m, "专程去买线 / 染料"):
        return False
    recipes = _drop_nogain(m, known(m))
    if not recipes:
        return False
    import professions as P
    d = data()
    vend = set(d.get("_vendor_items", []))
    have = _have(m.bag_items())
    skills = P._prof_values(m)
    need = set()
    for _s, _sid, _r, _k, buy in best(recipes, skills, have, vendor=vend, owned=owned_tools(m))[:3]:
        need |= set(buy)
    if not need:
        return False
    if time.time() - getattr(m, "_supply_t", 0) < 900:
        return False
    # P336：11:38 / 13:33 / 13:42 同一缺口（线 / 染料）买了 3 次、技能没涨。同一缺口 30 分钟内买过就不再去
    _gap = (m.name, tuple(sorted(need)))
    if time.time() - _SUPPLY_GAP.get(_gap, 0) < 1800:
        return False
    _SUPPLY_GAP[_gap] = time.time()
    m._supply_t = time.time()
    p = m.pos
    cands = sorted(((math.dist(p[:2], (x, y)), n, (x, y, z)) for n, x, y, z in suppliers(m.map, sorted(need))))
    if not cands or cands[0][0] > SUPPLY_WALK:
        if cands:
            log(m.a, f"[练专业] 有材料只差 {_names(need)}，最近卖的商人 {cands[0][1]} 在 {round(cands[0][0])} 码外"
                     f"（>{SUPPLY_WALK}），这次不去")
        return False
    dd, name, pos = cands[0]
    from lib import goto
    log(m.a, f"[练专业] 有材料只差商人卖的 {_names(need)}，攻略（classic.db 商人货单）查到 {round(dd)} 码外的 {name} 有卖，去买")
    goto(m.a, *pos, tol=4)
    ent = next((e for e in m.look(limit=40) if e["name"] == name), None)
    if not ent:
        return False
    return buy_for_crafting(m, ent, money_keep=money_keep) > 0


# ---------------- 制作计划（用户 2026-11-25） ----------------
# 「要制造物品的时候，查好配方，要先生成制作计划，检查背包和银行的材料数量，和附近材料商人的补给点。
#   去购买对应的材料，然后再制造物品。一般在主城材料都能买到。」
# 原来三段各管各的：fetch_supplies / buy_for_crafting 只看背包，bank_moves 只在路过银行时顺手取，tick 只用背包里的。
# 结果是材料一半在银行、一半在包里时什么都做不了；只差线 / 染料时又不知道银行里有没有。
# 现在先按「背包 + 银行记录 + 商人能买」排出要做的配方和件数，再按计划：从银行取 → 去商人买 → 回来做（tick）。
PLAN_TOP = 3                      # 一份计划最多排这么多个配方（按得分从高到低，共用材料依次扣减）
PLAN_EACH = 10                    # 每个配方一份计划最多做这么多件（做完重新排；免得一次买 100 多根线占满背包）
PLAN_GAP = 1800                   # 同一份计划（同样的取 / 买清单）30 分钟内只执行一次，防止买了不做又去买（P336）
BANK_NEAR = 200                   # 银行职员在这么远内才去取（主城里银行和商人隔一两百码）
_PLAN_T = globals().get("_PLAN_T", {})
try:
    _BANKERS = json.load(open(os.path.join(HERE, "bankers.json")))
except (OSError, ValueError):
    _BANKERS = []


def make_plan(m):
    """制作计划 {"items": [(配方名, 件数), ...], "bank": {物品 id: 数量}, "buy": {物品 id: 数量}, "line": 日志}。
    材料按 背包 → 银行（上次开仓库的记录）→ 商人现买 的顺序用；没有能做的返回 None。"""
    _set_hold(m)
    recipes = _drop_nogain(m, known(m))
    if not recipes:
        return None
    import professions as P
    vend = set(data().get("_vendor_items", []))
    bag = _have(m.bag_items())
    bank = bank_mem(m)
    left_bag, left_bank = dict(bag), dict(bank)
    skills = P._prof_values(m)
    both = {i: bag.get(i, 0) + bank.get(i, 0) for i in set(bag) | set(bank)}
    items, take, buy = [], {}, {}
    for _s, sid, r, k, _b in best(recipes, skills, both, vendor=vend, owned=owned_tools(m)):
        if len(items) >= PLAN_TOP:
            break
        # 前面的配方已经用掉一部分材料：按剩下的重新算能做几件
        k = min(k, PLAN_EACH)
        for i, c in r["reagents"]:
            if i in vend:
                continue
            k = min(k, (left_bag.get(i, 0) + left_bank.get(i, 0)) // c)
        if k < 1:
            continue
        for i, c in r["reagents"]:
            need = c * k
            use_bag = min(need, left_bag.get(i, 0))
            left_bag[i] = left_bag.get(i, 0) - use_bag
            need -= use_bag
            if need and i not in vend:
                use_bank = min(need, left_bank.get(i, 0))
                left_bank[i] = left_bank.get(i, 0) - use_bank
                if use_bank:
                    take[i] = take.get(i, 0) + use_bank
                need -= use_bank
            if need and i in vend:
                buy[i] = buy.get(i, 0) + need
        items.append((r["name"], k))
    if not items:
        return None
    def _fmt(d):
        return "、".join(f"{n}×{d[i]}" for i, n in zip(sorted(d), _names(d).split("、")))
    line = ("、".join(f"{n}×{k}" for n, k in items)
            + (f"；从银行取 {_fmt(take)}" if take else "")
            + (f"；去商人买 {_fmt(buy)}" if buy else "")
            + ("；材料都在包里" if not take and not buy else ""))
    return {"items": items, "bank": take, "buy": buy, "line": line}


def _withdraw(m, take):
    """按计划从银行取材料：一次取一组，取到包里够数为止。返回取了几组。"""
    if not take:
        return 0
    from lib import goto
    bs = [b for b in _BANKERS if b.get("map") == m.map and math.dist((b["x"], b["y"]), m.pos[:2]) <= BANK_NEAR]
    if not bs:
        log(m.a, f"[制作计划] 要从银行取 {_names(take)}，但 {BANK_NEAR} 码内没有银行，这次只用包里的和能买的")
        return 0
    b = min(bs, key=lambda b: math.dist((b["x"], b["y"]), m.pos[:2]))
    goto(m.a, b["x"], b["y"], b["z"], tol=3.5, timeout=60)
    ent = next((e for e in m.look(limit=30) if "banker" in (e.get("roles") or [])), None)
    if not ent:
        return 0
    info = m.a.call("bank", target=ent["id"])
    got = 0
    for i, n in take.items():
        base = _have(m.bag_items()).get(i, 0)
        for _ in range(12):
            if _have(m.bag_items()).get(i, 0) - base >= n or m.bag_items().get("slots_free", 0) < 1:
                break
            r = m.a.call("withdraw", target=ent["id"], item=str(i))
            if isinstance(r, dict) and r.get("error"):
                log(m.a, f"[制作计划] 从银行取 {_names({i})} 失败：{str(r['error'])[:80]}")
                break
            got += 1
    try:
        remember_bank(m, m.a.call("bank", target=ent["id"]) or info)
    except Exception:   # noqa: BLE001
        pass
    if got:
        log(m.a, f"[制作计划] 从银行 {ent['name']} 取出 {got} 组材料（{_names(take)}）")
    return got


def _buy_plan(m, buy, money_keep=0):
    """按计划去附近卖这些材料的商人那里买够；一个商人没有全部的，再去下一个。返回买了几样。"""
    if not buy:
        return 0
    if _buy_blocked(m, "制作计划去商人买"):
        return 0
    from lib import goto
    left = dict(buy)
    bought, tried = 0, set()
    for _ in range(3):
        need = [i for i, n in left.items() if n > 0]
        if not need:
            break
        p = m.pos
        cands = sorted((math.dist(p[:2], (x, y)), n, (x, y, z)) for n, x, y, z in suppliers(m.map, sorted(need))
                       if n not in tried)
        if not cands or cands[0][0] > SUPPLY_WALK:
            log(m.a, f"[制作计划] 要买 {_names(need)}，{SUPPLY_WALK} 码内没有卖的商人"
                     + (f"（最近 {cands[0][1]} 在 {round(cands[0][0])} 码外）" if cands else "") + "，主城再买")
            break
        dd, name, pos = cands[0]
        tried.add(name)
        log(m.a, f"[制作计划] 去 {round(dd)} 码外的 {name} 买 {_names(need)}（classic.db 商人货单）")
        goto(m.a, *pos, tol=4)
        ent = next((e for e in m.look(limit=40) if e["name"] == name), None)
        if not ent:
            continue
        g = m.a.call("list_goods", target=ent["id"])
        goods = {x.get("id"): x for x in ((g.get("items") or g.get("goods") or []) if isinstance(g, dict) else [])}
        # 2026-11-25：m.status() 不返回金钱（Linyeshfour 82 金被判「低于保留金」），金钱从背包接口读
        try:
            money = (m.bag_items() or {}).get("money") or 0
        except Exception:   # noqa: BLE001
            money = (m.status() or {}).get("money") or 0
        spent = 0
        for i in need:
            if i not in goods:
                continue
            n = left[i]
            price = (goods[i].get("price") or 0) * n
            if money - spent - price < money_keep:
                log(m.a, f"[制作计划] {goods[i].get('name', i)}×{n} 要 {price} 铜，买了会低于保留金，不买")
                left[i] = 0
                continue
            r = m.a.call("buy", target=ent["id"], item=i, count=n)
            if isinstance(r, dict) and r.get("ok"):
                bought += 1
                spent += r.get("spent") or price
                left[i] = 0
        if spent:
            log(m.a, f"[制作计划] 在 {name} 买了 {bought} 样材料，花 {spent} 铜")
    return bought


def prepare(m, money_keep=0):
    """生成制作计划并备齐材料（银行取 + 商人买）。返回计划（没有能做的返回 None）；之后照常 tick 制作。"""
    try:
        plan = make_plan(m)
    except Exception as ex:   # noqa: BLE001
        log(m.a, f"[制作计划] 生成计划出错：{repr(ex)[:80]}")
        return None
    if not plan:
        return None
    key = (m.name, tuple(sorted(plan["bank"].items())), tuple(sorted(plan["buy"].items())))
    if (plan["bank"] or plan["buy"]) and time.time() - _PLAN_T.get(key, 0) < PLAN_GAP:
        return dict(plan, bank={}, buy={})             # 30 分钟内按同一份计划取过 / 买过：这次不再跑，直接用包里的做
    _PLAN_T[key] = time.time()
    log(m.a, f"[制作计划] {plan['line']}")
    try:
        _withdraw(m, plan["bank"])
        _bought = _buy_plan(m, plan["buy"], money_keep=money_keep)
        if plan["buy"] and not _bought:
            # 2026-11-25：11:33 Linyeshfive 在赤脊山想买 Coarse Thread，商人没货、600 码内也没别的卖家，一样都没买到，
            # 这份计划却照样记成「30 分钟内执行过」，到了暴风城也不再去买。一样都没买到时不记，下次路过商人就再试
            _PLAN_T.pop(key, None)
    except Exception as ex:   # noqa: BLE001
        log(m.a, f"[制作计划] 备材料出错：{repr(ex)[:80]}")
    return plan


# ---------------- 银行里的材料（用户 2026-11-20：做东西也看仓库；缺另一种材料的先存仓；不老跑仓库确认） ----------------
BANK_MEM = os.path.join(HERE, "bank_memory.json")


def bank_mem(m):
    """上次开银行时记下的仓库内容 {物品 id: 数量}（每次 bank 调用都会刷新，不为确认专门跑银行）。"""
    try:
        d = json.load(open(BANK_MEM)).get(m.name) or {}
        return {int(k): v for k, v in (d.get("items") or {}).items()}
    except (OSError, ValueError):
        return {}


def bank_names(m):
    """上次快照里仓库物品的名字 {物品 id: 名字}。"""
    try:
        d = json.load(open(BANK_MEM)).get(m.name) or {}
        return {int(k): v for k, v in (d.get("names") or {}).items() if v}
    except (OSError, ValueError):
        return {}


def remember_bank(m, info):
    """bank 接口的返回（stored items）记下来。"""
    if not isinstance(info, dict):
        return
    items = info.get("items") or info.get("stored") or []
    cnt, names = {}, {}
    for it in items:
        if it.get("id"):
            cnt[str(it["id"])] = cnt.get(str(it["id"]), 0) + (it.get("count") or 1)
            names[str(it["id"])] = it.get("name") or names.get(str(it["id"]))
    try:
        d = json.load(open(BANK_MEM))
    except (OSError, ValueError):
        d = {}
    # names：看板「角色资料 → 银行」显示用；配方存取按名字认专业
    d[m.name] = {"items": cnt, "names": names, "t": time.strftime("%Y-%m-%d %H:%M:%S"),
                 "capacity": info.get("capacity") or info.get("slots_total"),
                 "used": len(items)}   # P708：占格数（接口 items 一条一格），冷却到期时判「仓库是不是还满」，不再拿访问时间当新证据
    with open(BANK_MEM + ".tmp", "w") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(BANK_MEM + ".tmp", BANK_MEM)


def bank_moves(m):
    """(要存进仓库的物品 id, 要从仓库取出的物品 id)。
    取：仓库里的材料和包里的合起来能做某个还没变灰的配方（商人材料不算缺）。
    存：自己配方的材料，包里 + 仓库都凑不齐别的非商人材料（只有 A 没有 B）——先存着，等凑齐再取。"""
    _set_hold(m)
    recipes = known(m)
    if not recipes:
        return [], []
    import professions as P
    d = data()
    vend = set(d.get("_vendor_items", []))
    bag = _have(m.bag_items())
    bank = bank_mem(m)
    both = {i: bag.get(i, 0) + bank.get(i, 0) for i in set(bag) | set(bank)}
    skills = P._prof_values(m)
    live = {sid: r for sid, r in recipes.items()
            if r.get("focus") in (None, 0, COOK_FOCUS) and r["req"] <= skills.get(r["prof"], 0) < r["grey"]}
    ok_both = best(live, skills, both, vendor=vend, owned=owned_tools(m))
    ok_bag = {sid for _s, sid, *_ in best(live, skills, bag, vendor=vend, owned=owned_tools(m))}
    take = set()
    for _s, sid, r, _k, _b in ok_both:
        if sid in ok_bag:
            continue
        take |= {i for i, _c in r["reagents"] if i not in vend and bank.get(i)}
    usable = {i for _s, sid, r, *_ in ok_both for i, _c in r["reagents"]}
    mine = {i for r in live.values() for i, _c in r["reagents"] if i not in vend}
    put = [i for i in bag if i in mine and i not in usable and i not in CLOTH]
    return put, sorted(take)


NOGAIN_N = 3                                       # 同一配方连做这么多件技能没涨就停
_NOGAIN = globals().get("_NOGAIN") or {}            # (角色, 配方) → 到这个时间前不拿它练（热更新时保留）
# P564（用户 2026-11-26「练专业不涨技能就不买材料」）：法师 17:07 起 7 批 Tailoring 全没涨，买线 / 染料花了 8000 多铜。
# 一轮做了 NOGAIN_N 件以上、一点没涨 → 这个人 1 小时内不为练专业买任何材料（包里 / 银行里的照样能做）
NOBUY_S = 3600
_NOBUY = globals().get("_NOBUY") or {}              # 角色 → 到这个时间前不为练专业买材料


def _drop_nogain(m, recipes):
    """去掉这个人 1 小时内练了不涨的配方（不为它们排计划、买材料）。"""
    now = time.time()
    return {sid: r for sid, r in (recipes or {}).items() if _NOGAIN.get((m.name, sid), 0) < now}


def _buy_blocked(m, where):
    """P564：最近一轮练专业不涨，不买材料。返回 True 表示拦下（日志 10 分钟一次）。"""
    until = _NOBUY.get(m.name, 0)
    if until <= time.time():
        return False
    if time.time() - getattr(m, "_p564_log", 0) > 600:
        m._p564_log = time.time()
        log(m.a, f"[P564] 上一轮练专业一点没涨，{round((until - time.time()) / 60)} 分钟内不为练专业买材料（{where}）")
    return True


def _fire_ready(m, have):
    """烹饪火：FIRE_S 秒内自己点过就算有；否则身上有 Simple Wood 就放 Basic Campfire。返回能不能做饭。"""
    if time.time() - _FIRE.get(m.name, 0) < FIRE_S:
        return True
    if have.get(SIMPLE_WOOD, 0) < 1 or not m.spell("Basic Campfire"):
        if time.time() - _FIRE.get(m.name + ":nowood", 0) > 1800:
            _FIRE[m.name + ":nowood"] = time.time()
            log(m.a, "[做饭] 身上没有 Simple Wood（或不会 Basic Campfire），点不了篝火，这次不做饭；路过商人时会补木头")
        return False
    r = m.a.call("cast", spell=CAMPFIRE_SPELL)
    if isinstance(r, dict) and r.get("error"):
        log(m.a, f"[做饭] 点篝火失败：{str(r.get('error'))[:80]}")
        _FIRE[m.name] = 0
        return False
    time.sleep(CAST_S + 1)
    _FIRE[m.name] = time.time()
    log(m.a, "[做饭] 点了篝火，用身上的生肉做饭")
    return True


def tick(m, party, budget_s=40, force=False):
    """做一轮。返回做了几件。"""
    _set_hold(m)
    if not force and time.time() - getattr(m, "_craft_t", 0) < EVERY:
        return 0
    m._craft_t = time.time()
    st = m.st
    if st.get("combat") or st.get("attacker_details"):
        return 0
    recipes = known(m)
    if not recipes:
        return 0
    recipes = {sid: r for sid, r in recipes.items() if _NOGAIN.get((m.name, sid), 0) < time.time()}
    stale = {}
    import professions as P
    t0, made, gained, names = time.time(), 0, {}, {}
    while time.time() - t0 < budget_s:
        inv = m.bag_items()
        full = inv.get("slots_free", 0) < 1
        # 2026-11-26「查法师的布」：法师 64/64，其中 10 组亚麻布、8 组布卷，原来背包满就一件都不做（越满越不做）。
        # 满了也照样试：材料用掉腾出格子、产物叠到已有的堆上时服务器会做；做不了（no bag room）再停
        have = {}
        for it in inv.get("items", []):
            have[it["id"]] = have.get(it["id"], 0) + (it.get("count") or 1)
        skills = P._prof_values(m)
        cand = best(recipes, skills, have, owned=owned_tools(m), fire=True)
        if not cand:
            break
        score, sid, r, _k, _buy = cand[0]
        if r.get("focus") == COOK_FOCUS and not _fire_ready(m, have):
            recipes = {k: v for k, v in recipes.items() if v.get("focus") != COOK_FOCUS}   # 点不了火：这一轮不做饭
            continue
        before = skills.get(r["prof"], 0)
        res = m.a.call("craft", recipe=int(sid))
        if isinstance(res, dict) and res.get("error"):
            recipes.pop(sid, None)                    # 这一轮不再试这个配方
            err = str(res.get("error"))
            # Linen Bag 法师 04:05–07:17 报「You have too many of that item already」十几次，每轮都先挑它：这类拒绝停 1 小时
            if any(w in err.lower() for w in ("too many", "unique")):
                _NOGAIN[(m.name, sid)] = time.time() + 3600
            log(m.a, f"[练专业] {r['name']} 做不了：{err[:80]}" + ("（背包满）" if full else ""))
            continue
        time.sleep(CAST_S)
        made += 1
        names[r["name"]] = names.get(r["name"], 0) + 1
        after = P._prof_values(m).get(r["prof"], 0)
        if after > before:
            gained[r["prof"]] = gained.get(r["prof"], 0) + (after - before)
            stale.pop(sid, None)
        else:
            # 2026-11-24：13:54 一轮做了 24 块 Rough Sharpening Stone、Blacksmithing 一点没涨，做完又因背包满丢掉。
            # 同一配方连续 NOGAIN_N 次没涨就停下，1 小时内不再拿它练
            stale[sid] = stale.get(sid, 0) + 1
            if stale[sid] >= NOGAIN_N:
                _NOGAIN[(m.name, sid)] = time.time() + 3600
                recipes.pop(sid, None)
                log(m.a, f"[练专业] {r['name']} 连做 {NOGAIN_N} 件 {r['prof']} 没涨，1 小时内不再拿它练")
        if m.st.get("combat"):
            break
    if made:
        g = "、".join(f"{k} +{v}" for k, v in gained.items()) or "技能没涨"
        log(m.a, f"[练专业] 做了 {made} 件（{'、'.join(f'{k}×{v}' for k, v in names.items())}），{g}")
        if gained:
            _NOBUY.pop(m.name, None)
        elif made >= NOGAIN_N:
            _NOBUY[m.name] = time.time() + NOBUY_S
            log(m.a, f"[P564] 这一轮 {made} 件一点没涨，{NOBUY_S // 60} 分钟内不为练专业买材料")
    return made

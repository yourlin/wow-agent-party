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
import os
import time

from lib import log

HERE = os.path.dirname(os.path.abspath(__file__))
_DATA = globals().get("_DATA") or {}
CRAFT_PROFS = ("Tailoring", "Leatherworking", "Blacksmithing", "Alchemy", "Engineering")
BANDAGE_KEEP = 5                  # 每种布料留这么多做绷带（B 没治疗，绷带要紧）
CLOTH = {2589: "Linen Cloth", 2592: "Wool Cloth", 4306: "Silk Cloth", 4338: "Mageweave Cloth", 14047: "Runecloth"}
EVERY = 600                       # 同一个人最多 10 分钟做一轮
CAST_S = 3.3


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


def best(recipes, skills, have):
    """[(得分, spell_id, 配方)]，按得分从高到低；只要包里材料够做一件的。"""
    out = []
    for sid, r in recipes.items():
        if r.get("focus"):
            continue
        p = chance(r, skills.get(r["prof"], 0))
        if p <= 0 or skills.get(r["prof"], 0) < r["req"]:
            continue
        ok = True
        for i, c in r["reagents"]:
            keep = BANDAGE_KEEP if i in CLOTH else 0
            if have.get(i, 0) - keep < c:
                ok = False
                break
        if not ok:
            continue
        cost = sum(c * _cost(i) for i, c in r["reagents"]) or 1.0
        out.append((p / cost, sid, r))
    return sorted(out, key=lambda t: -t[0])


def tick(m, party, budget_s=40, force=False):
    """做一轮。返回做了几件。"""
    if not force and time.time() - getattr(m, "_craft_t", 0) < EVERY:
        return 0
    m._craft_t = time.time()
    st = m.st
    if st.get("combat") or st.get("attacker_details"):
        return 0
    recipes = known(m)
    if not recipes:
        return 0
    import professions as P
    t0, made, gained, names = time.time(), 0, {}, {}
    while time.time() - t0 < budget_s:
        inv = m.bag_items()
        if inv.get("slots_free", 0) < 1:
            break
        have = {}
        for it in inv.get("items", []):
            have[it["id"]] = have.get(it["id"], 0) + (it.get("count") or 1)
        skills = P._prof_values(m)
        cand = best(recipes, skills, have)
        if not cand:
            break
        score, sid, r = cand[0]
        before = skills.get(r["prof"], 0)
        res = m.a.call("craft", recipe=int(sid))
        if isinstance(res, dict) and res.get("error"):
            recipes.pop(sid, None)                    # 这一轮不再试这个配方
            log(m.a, f"[练专业] {r['name']} 做不了：{str(res.get('error'))[:80]}")
            continue
        time.sleep(CAST_S)
        made += 1
        names[r["name"]] = names.get(r["name"], 0) + 1
        after = P._prof_values(m).get(r["prof"], 0)
        if after > before:
            gained[r["prof"]] = gained.get(r["prof"], 0) + (after - before)
        if m.st.get("combat"):
            break
    if made:
        g = "、".join(f"{k} +{v}" for k, v in gained.items()) or "技能没涨"
        log(m.a, f"[练专业] 做了 {made} 件（{'、'.join(f'{k}×{v}' for k, v in names.items())}），{g}")
    return made

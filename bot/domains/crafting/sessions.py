"""crafting / sessions：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。
逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""
import brain as _B  # noqa: F401
import domains.common.constants as _CONST
import domains.common.helpers as _DOM_common_helpers  # noqa: E402  跨领域依赖
import domains._infra as _INF
import actions as _actions
import importlib as _il
import json as _json
import lib as _lib
import materials as MAT
import os as _os
import professions as P
import support as S
import threading
import time
import world
import domains.logistics.bags_bank as _DOM_logistics_bags_bank  # noqa: E402  跨领域依赖
import domains.movement.travel as _DOM_movement_travel  # noqa: E402  跨领域依赖
import domains.survival.death_retreat as _DOM_survival_death_retreat  # noqa: E402  跨领域依赖


# ---------------- 常量（从 brain.py 搬来：只有本模块用）----------------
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
              "Sprint", "Pick Pocket", "Pick Lock"],     # Pick Lock 16 级学（用户 2026-11-20：练开锁）
}
COOK_RAW = ("Egg", "Rib", "Snout", "Spider Leg", "Murloc Fin", "Murloc Eye", "Okra", "Flank", "Haunch", "Meat", "Claw", "Wing")
RECIPE_EVERY = 120      # 每 2 分钟检查一次背包里的配方（用户 2026-11-21：空闲时主动学掉）
DISENCHANT_SPELL = 13262
BLUE_FROM_LEVEL = 30     # 到这个等级后绿装不再算高价值，只有蓝装及以上才值得附魔、才值得专门保留
HV_ILVL_GAP = 5          # 物品等级比穿戴者等级低这么多以上，很快会被换掉，也不算高价值
DE_RETRY_S = 1800      # api 001925 起服务器修好了分解；失败后 30 分钟再试（原来按服务器 bug 退避 6 小时）
TOOL_FAMILY = (("Fishing Pole", "鱼竿"), ("Mining Pick", "矿锄"), ("Skinning Knife", "剥皮刀"),
               ("Blacksmith Hammer", "铁匠锤"), ("Rod", "附魔棒"),
               # 用户 2026-11-21「其他生活职业的道具也标记成不可售卖」：工程扳手 / 微调器、烹饪的火石
               ("Arclight Spanner", "工程扳手"), ("Gyromatic Micro-Adjustor", "微调器"),
               ("Flint and Tinder", "火石"))
SESSION_MAX_S = 15 * 60
SHIRT_RECIPES = ("Red Linen Shirt", "Blue Linen Shirt", "White Linen Shirt", "Brown Linen Shirt")
STARTER_SHIRTS = {38, 39, 45, 49, 53, 127, 148, 2105, 6096, 6097, 6117, 6120, 6125, 6129, 6134, 6136, 6139, 6142}
SW_CRAFT_MAX_S = 12 * 60         # 每一轮「用完材料练专业」最多这么久
# ---------------- 用户 2026-11-26「法师用背包里的材料刷裁缝技能」「其他角色的布料刷急救」----------------
# 裁缝：bot/craft_session.json 里有这个人（回城练裁缝，见 craft_session）时，原来要等下一次「专程清包」到商人那才跑。
# 现在 CRAFT_NOW_R 码内有商人就直接带队过去，卖完垃圾跑一轮（做出来没用的当场卖掉，腾出格子接着做）。
# 急救：每 FA2_EVERY 秒，脱战、身边没怪时，除法师（裁缝，布留给裁缝）外的人用自己的布做绷带冲急救（materials.fa2_*）
CRAFT_NOW_R = 400
CRAFT_NOW_RETRY = 1800
FA2_EVERY = 600


def bandage_cloth_share(m, party):
    """用户 2026-11-25（Linyeshtwo 19:11 死前绷带 0、药剂 0）：专心做任务时「分材料」整段暂缓，法师包里十几组亚麻布，
    战士 / 别人做不出绷带。有急救、身上绷带 0、亚麻布 <2 的人，从队里亚麻布最多的人那里整组拿一组（SHARE_R 内、都没在战斗）。
    每 120 秒最多一次。"""
    if time.time() - getattr(party, "_bcs_t", 0) < 120:
        return False
    party._bcs_t = time.time()
    if any(x.st.get("combat") for x in party.members):
        return False
    inv = {x.name: (x.bag_items().get("items") or []) for x in party.members}

    def cnt(x, pred):
        return sum(int(it.get("count") or 0) for it in inv[x.name] if pred(it.get("name") or ""))
    for x in party.members:
        if "First Aid" not in (getattr(x, "_skills", None) or set()) or not x.pos or _lib.dist(x.pos, m.pos) > _B.SHARE_R:
            continue
        if cnt(x, lambda n: "Bandage" in n) > 0 or cnt(x, lambda n: n == "Linen Cloth") >= 2:
            continue
        givers = [y for y in party.members if y is not x and y.pos and _lib.dist(y.pos, m.pos) <= _B.SHARE_R
                  and cnt(y, lambda n: n == "Linen Cloth") >= 40]
        if not givers:
            continue
        y = max(givers, key=lambda y: cnt(y, lambda n: n == "Linen Cloth"))
        st = max((it for it in inv[y.name] if it.get("name") == "Linen Cloth"), key=lambda it: int(it.get("count") or 0))
        ok = _actions.trade(y, x, [st["id"]])
        _lib.log(m.a, f"[绷带布] {x.name} 绷带 0、没亚麻布，{y.name} 给他一组 Linen Cloth×{st.get('count')}：{'成功' if ok else '没成功'}")
        return True
    return False


def train_fn(party):
    def fn(mem, ent):
        if mem.name not in party.to_train:
            return None
        mem._train_try = time.time()                 # never loop on a bad trainer
        before = [n for _p, _c, n in missing_spells(mem)]
        lst = mem.a.call("train", target=ent["id"])
        if not isinstance(lst, dict) or lst.get("error"):
            _lib.log(mem.a, f"训练师回应：{str(lst)[:160]}")
            return None
        offered = [sp.get("name") for sp in lst.get("learnable", [])]
        _lib.log(mem.a, f"训练师 {ent.get('name')} 可学：{offered[:8]}")
        cands = [sp for sp in lst.get("learnable", []) if sp.get("req_level", 0) <= mem.level]
        cands.sort(key=lambda sp: (spell_rank_key(mem.cls, sp.get("name")), sp.get("cost", 0)))
        ids = [sp.get("spell") or sp.get("id") for sp in cands]
        learned = []
        if ids:                                     # server learns in this order until money runs out
            r = mem.a.call("train", target=ent["id"], spells=ids)
            learned = [x.get("name") for x in (r.get("learned") or [])] if isinstance(r, dict) else r
            skipped = [x.get("name") for x in (r.get("skipped") or [])] if isinstance(r, dict) else []
            _lib.log(mem.a, f"学习技能 {learned}" + (f"；钱不够没学：{skipped}" if skipped else ""))
            mem._spells_t = 0
        # P48：数据表里算「缺」、但训练师没列出来也没学到的技能，本级别内不再因为它去训练师
        # P90 第 2 条：这位训练师按 trainers.json 本该教这一 rank 却不教 → 本地判断错了，记到下一个有新 rank 的等级
        no = sorted({n for n in before if n not in offered and n not in (learned or [])})
        if no:
            rec = _B._NO_TEACH.setdefault(mem.name, {"lvl": mem.level, "names": []})
            if rec.get("lvl") != mem.level:
                rec.update(lvl=mem.level, names=[])
            tid = next((t.get("npc_id") for t in (_B._TRAIN_SPELLS.get(mem.cls.capitalize()) or {}).get("trainers") or []
                        if t.get("npc") == ent.get("name")), None)
            rows = (_B._TRAIN_SPELLS.get(mem.cls.capitalize()) or {}).get("spells") or []
            until = rec.setdefault("until", {})
            short, long_ = [], []
            for n in no:
                mine = [sp for sp in rows if sp["name"] == n and sp.get("level", 99) <= mem.level]
                if tid is not None and any(tid in (sp.get("trainers") or []) for sp in mine):
                    nxt = min([sp.get("level", 99) for sp in rows if sp["name"] == n
                               and sp.get("level", 99) > mem.level] or [99])
                    until[n] = nxt
                    long_.append(f"{n}→{nxt}级")
                else:
                    # P757：本训练师 id 不在该技能 trainers 里，只是「这位不教」，别的训练师（如铁炉堡 Milstaff）仍能教，
                    # 不能按角色整级屏蔽；missing_trainer_ids 对它仍只指向 sp.trainers 里的训练师
                    try:
                        _cand = sorted({t for sp in rows if sp["name"] == n and sp.get("level", 99) <= mem.level
                                        for t in (sp.get("trainers") or [])})
                        if tid is not None and _cand and tid not in _cand:
                            _INF.log_every(mem.a, f"p757_{n}", 600,
                                      f"[P757] 训练师 {tid}（{ent.get('name')}）不教 {n}，不整级屏蔽；候选训练师 {_cand}")
                            continue
                    except Exception as e:
                        _lib.log(mem.a, f"[P757] 判断失败：{e}")
                    short.append(n)
            rec["names"] = sorted(set(rec["names"]) | set(short))
            _lib.log(mem.a, f"训练师没有教 {no}（技能书里也没有），"
                       + (f"{mem.level} 级内不再为 {short} 去训练师" if short else "")
                       + (f"；{ent.get('name')} 本该教却不教，到下一个 rank 前不再去：{long_}" if long_ else ""))
        party.trained[mem.name] = mem.level
        party.save()
        return ids
    return fn


def missing_spell_rows(x):
    """P90：x 现在能学但没学的职业技能条目（trainers.json 原条目，含 spell_id / trainers）。"""
    spells = (_B._TRAIN_SPELLS.get(x.cls.capitalize()) or {}).get("spells") or []
    idx = _book_index(x.spells())
    no = _no_teach_names(x)
    # 用户 2026-11-29「最近升级后，是否都有去学习新技能」：牧师（人类）05:04 起一直报「缺 Starshards」。Starshards 是暗夜精灵
    # 牧师的种族技能，第 1 级靠种族任务学，trainers.json 只列 Rank 2 起、而且只有达纳苏斯的训练师教。这类「训练师从不教第一级、
    # 自己也没有任何一级」的技能（种族 / 任务技能）不算缺
    _book = {s.get("name") for s in (x.spells() or []) if isinstance(s, dict)}
    _rank1 = {sp["name"] for sp in spells if sp.get("rank") in (None, "", "Rank 1")}
    return [sp for sp in spells if sp.get("level", 99) <= x.level and not _spell_known(sp, idx)
            and sp.get("rank") != "Passive" and sp["name"] not in no
            and (sp["name"] in _book or sp["name"] in _rank1)]


def missing_trainer_ids(x):
    """P90 第 3 条：教 x 所缺 rank 的训练师 npc_id 集合（Jorik Kerridan 915 不教 Backstab Rank 2）。"""
    out = set()
    for sp in missing_spell_rows(x):
        out |= set(sp.get("trainers") or [])
    return out


def class_reserve(x):
    """P20: copper to keep for class spells — everything still missing up to level+2 (the next
    trainer visit). Professions, recipes and tools only spend what's above this."""
    spells = (_B._TRAIN_SPELLS.get(x.cls.capitalize()) or {}).get("spells") or []
    idx = _book_index(x.spells())
    return sum(sp.get("cost_copper") or 0 for sp in spells
               if sp.get("level", 99) <= x.level + 2 and not _spell_known(sp, idx)
               and sp.get("rank") != "Passive")


def can_afford_training(x):
    """Cheapest not-yet-known class spell for x's level vs x's money (guide's trainer price list).
    Returns (affordable, cheapest_cost)."""
    costs = [sp["cost_copper"] for sp in missing_spell_rows(x)]
    if not costs:
        return False, 0                        # nothing new to learn at this level
    cheapest = min(costs)
    return x.bag_items().get("money", 0) >= cheapest, cheapest


def _p678_solo_train(m, party, x, t):
    """P678：缺技能的队员 x 单人走到训练师学技能，队长和其他人不动。只锁 x 一个人的线程。
    路线穿湖框 / 营地危险区（_route_hazard，x 自己的位置起算）就不去，排到下次。返回 True 表示这一拍用掉了。"""
    pos = (t["x"], t["y"], t["z"])
    hz = _DOM_common_helpers._route_hazard(x, pos)
    if not hz:
        hz = _DOM_movement_travel._p925_route_mobs(x, pos)      # P925：普通怪密度 × 单人战力（hz 非空时下面排 5 分钟后重试）
    _lib.log(m.a, f"[P678] {x.name} 缺技能 {[n for _p, _c, n in missing_spells(x)][:4]}，离队长 {round(_lib.dist(m.pos, x.pos))} 码，"
             f"不发全队去训练师，由他单人去 {t['npc']}（队长 {[round(v) for v in m.pos[:2]]}，他 {[round(v) for v in x.pos[:2]]}，"
             f"目标 {[round(v) for v in pos[:2]]}）" + (f"；路线{hz}" if hz else ""))
    if hz:
        x._train_try = time.time() - 300                # 5 分钟后再试
        return False
    x.yield_now = True
    x.a._cancel = True
    if not x.lock.acquire(timeout=60):
        x.yield_now = False
        x.a._cancel = False
        return False
    x.a._cancel = False
    try:
        _B.goto(x.a, *pos, tol=4, timeout=min(600, _lib.dist(x.pos, pos) / 5 + 60))
        x.status()
        ent = next((e for e in x.look(limit=60) if e["name"] == t["npc"]), None)
        if not ent:
            _lib.log(x.a, f"[P678] 单人去 {t['npc']} 没走到（停在 {[round(v) for v in x.pos[:2]]}），5 分钟后再试")
            x._train_try = time.time() - 300
            return True
        if ent["distance"] > 4:
            _B.goto(x.a, *ent["pos"], tol=3.5)
        party.to_train = {x.name}
        train_fn(party)(x, ent)
        _lib.log(x.a, f"[P678] 单人训练 {t['npc']} 结束，剩余缺技能 {[n for _p, _c, n in missing_spells(x)][:4]}")
    finally:
        x.yield_now = False
        x.lock.release()
    party.save()
    return True


def _cook_useful(iid):
    """有烹饪配方用这个材料，且配方对队里烹饪最高的人还没变灰（以后做饭 / 练烹饪用得上）。按 10 分钟缓存。"""
    now = time.time()
    c = _B._COOK_USE.get(iid)
    if c and now - c[1] < 600:
        return c[0]
    ok = False
    try:
        import professions as _Pc
        _cr = _crafting()
        # 只算队里有人会的配方（Small Egg 的 Egg Nog / Gingerbread Cookie 没人会，Herb Baked Egg 对全队已灰 → 没用）
        for y in _all_members():
            top = _Pc._prof_values(y).get("Cooking", 0)
            for sid, r in _cr.known(y).items():
                if r.get("prof") != "Cooking":
                    continue
                if any(int(rg[0]) == int(iid) for rg in r.get("reagents") or []) and r.get("grey", 0) > top:
                    ok = True
                    break
            if ok:
                break
    except Exception:   # noqa: BLE001
        ok = True                                    # 查不到就当有用，存银行（不误卖）
    _B._COOK_USE[iid] = (ok, now)
    return ok


def _cook_raw(name):
    """白色生肉 / 烹饪材料（不是做好的食物）。"""
    return any(w in name for w in COOK_RAW) and not name.startswith(("Roasted", "Charred", "Cooked", "Smoked", "Herb Baked",
                                                                     "Crispy", "Spiced", "Coyote Steak"))


def _knows_recipe(x, teaches):
    return any(s.get("name") == teaches for s in x.spells())


# 用户 2026-11-21「暂时用不上的配方要存银行」「放银行的配方，能学习了，要记得拿出来学习」
def recipe_learnable_now(item_id, name, exclude=None):
    """两队里有人现在就能学这张配方（有这个专业、等级够、还没学会）。"""
    profs = P._recipe_prof(name or "")
    if not profs or ":" not in (name or ""):
        return False
    teaches = name.split(":", 1)[1].strip()
    prof, rank = P.recipe_req(item_id) or (profs[0], 0)
    for y in _all_members():
        if y is exclude:
            continue
        v = P._prof_values(y)
        if prof in v and v[prof] >= rank and not _knows_recipe(y, teaches):
            return True
    return False


def recipe_useless(item_id, name):
    """两队里没有一个人以后能学这张配方：会这个专业的人都已经学会了，或者没人有这个专业。"""
    profs = P._recipe_prof(name or "")
    if not profs or ":" not in (name or ""):
        return False
    teaches = name.split(":", 1)[1].strip()
    prof = (P.recipe_req(item_id) or (profs[0], 0))[0]
    owners = [y for y in _all_members() if prof in P._prof_values(y)]
    return all(_knows_recipe(y, teaches) for y in owners)


def _recipe_all_learned(item_id, name):
    """两队里有这个专业的人至少一个，而且都已经学会了这张配方（用户 2026-11-27：只寄这种）。"""
    profs = P._recipe_prof(name or "")
    if not profs or ":" not in (name or ""):
        return False
    teaches = name.split(":", 1)[1].strip()
    prof = (P.recipe_req(item_id) or (profs[0], 0))[0]
    owners = [y for y in _all_members() if prof in P._prof_values(y)]
    return bool(owners) and all(_knows_recipe(y, teaches) for y in owners)


def _crafting():
    """crafting 不在热更新监视列表里：文件改过就重新加载（和卖东西那里同一个做法）。"""
    import crafting as _cr
    if _os.path.getmtime(_cr.__file__) != getattr(_cr, "_mt", None):
        _cr = _il.reload(_cr)
        _cr._mt = _os.path.getmtime(_cr.__file__)
    return _cr


def group_recipes(m, party):
    """拿到配方就用掉（学会）；自己已经会了、或者没有这个专业，就交给会这个专业又没学过的队友，队友拿到也立即学。
    同队当面交易；只有另一队的人能用，旁边有邮箱就寄过去。专业等级还不够的先留着，等够了再学（每 5 分钟检查）。
    2026-11-19：one 背包里放着 Formula: Enchant Chest - Minor Mana 和 Pattern: Fine Leather Gloves，
    two/five 各有一张 Recipe: Beer Basted Boar Ribs，都没人用。"""
    if time.time() - getattr(party, "_recipe_t", 0) < RECIPE_EVERY:
        return False
    if party.cleanup:
        return False
    party._recipe_t = time.time()
    did = False
    for x in party.members:
        # 用户 2026-11-21「背包中可以使用的配方，空闲时主动用掉」：原来只要有一个人在战斗全队都不查，
        # 改成只跳过自己在战斗 / 不是活着的人
        if x.st.get("combat") or (x.st.get("life") or {}).get("state", "alive") != "alive":
            continue
        try:
            did = bool(_DOM_logistics_bags_bank.mail_out(x)) or did
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(x.a, "mail_out_err", 600, f"[寄出] 出错：{repr(ex)[:100]}")
        try:
            did = _recipe_member(x, party) or did
        except Exception as ex:   # noqa: BLE001
            # P465：_recipe_member 的远程读取超时（TimeoutError）会中断整个队长 tick，只跳过这个成员
            _INF.log_every(x.a, "p465", 600, f"[P465] {x.name} 的配方检查出错，跳过：{repr(ex)[:80]}")
    return did


def _recipe_member(x, party, mail_r=40):
    """One member's recipes: learn / trade to a teammate / mail to the other party when a mailbox is
    within mail_r yards (otherwise keep it until we pass one)."""
    others = [y for p in _B._PARTY_OF_LEADER.values() if p is not party for y in p.members]
    vals = {}

    def val(y):
        if y.name not in vals:
            vals[y.name] = P._prof_values(y)
        return vals[y.name]
    did = False
    if True:
        for it in x.bag_items().get("items", []):
            profs = P._recipe_prof(it.get("name", ""))
            if not profs:
                continue
            teaches = it["name"].split(":", 1)[1].strip()
            req = P.recipe_req(it["id"]) or (profs[0], 0)
            prof, rank = req

            def can_use(y):
                return prof in val(y) and not _knows_recipe(y, teaches) and \
                    not any(i.get("id") == it["id"] for i in y.bag_items().get("items", []) if y is not x)
            if can_use(x) and val(x)[prof] >= rank:
                r = x.a.call("use_item", item=it["id"])
                ok = not (isinstance(r, dict) and r.get("error"))
                _lib.log(x.a, f"[配方] 学习 {it['name']}：{'成功' if ok else str(r)[:100]}")
                if ok:
                    MAT.remember_recipes(x, [{"id": teaches, "name": teaches}])
                    x._spells_t = 0
                    did = True
                continue
            mates = [y for y in party.members if y is not x and can_use(y)]
            far = [y for y in others if can_use(y)]
            # 专业等级够的人优先；都不够就给专业最高的人先留着
            pick = max(mates + far, key=lambda y: (val(y)[prof] >= rank, y in mates, val(y)[prof]), default=None)
            if pick is None:
                if not can_use(x):
                    _INF.log_every(x.a, f"recipe_none:{it['id']}", 3600,
                              f"[配方] {it['name']}：两队都没人有 {prof}（或都已学会），先留在包里")
                else:
                    _INF.log_every(x.a, f"recipe_wait:{it['id']}", 3600,
                              f"[配方] {it['name']} 要 {prof} {rank}，现在 {val(x).get(prof)}，等专业够了再学")
                continue
            if can_use(x) and val(x)[prof] >= val(pick)[prof] and val(pick)[prof] < rank:
                continue                                    # 自己就是最合适的人，留着等专业升上来
            if pick in mates:
                # 用户 2026-11-25 Linyeshthree 上报：16:47–16:56 Red Linen Vest 交给背包 64/64 的 Linyeshfive 27 次，
                # 每次回报「成功」，物品却还在自己包里。对方背包没空格就不交；交完自己包里还有就判为没交成，30 分钟不再给他
                _rt = party.__dict__.setdefault("_recipe_trade_bad", {})
                if time.time() < _rt.get((it["id"], pick.name), 0):
                    continue
                if (pick.bag_items().get("slots_free", 1) or 0) <= 0:
                    _INF.log_every(x.a, f"recipe_full:{it['id']}:{pick.name}", 1800,
                              f"[配方] {it['name']} 要交给 {pick.name}，但对方背包满了，先不交")
                    continue
                ok = _actions.trade(x, pick, [it["id"]])
                if ok and any(i.get("id") == it["id"] for i in x.bag_items().get("items", [])):
                    ok = False
                if not ok:
                    # 2026-11-26 Linyeshthree 上报：10:28–10:37 Elixir of Minor Agility 交易失败 5 次，日志写「30 分钟内不再给他」，
                    # 但冷却只在「交易回报成功、物品还在」时才记，交易本身返回失败时没记，于是每 2–3 分钟又交一次
                    _rt[(it["id"], pick.name)] = time.time() + 1800
                _lib.log(x.a, f"[配方] {it['name']} 交给 {pick.name}（{prof} {val(pick)[prof]}）：{'成功' if ok else '失败（物品还在包里，30 分钟内不再给他）'}")
                if ok:
                    pick._spells_t = 0
                    party._recipe_t = 0                     # 马上再跑一次：对方拿到就学
                    did = True
            else:
                box = next((e for e in x.look(limit=60) if e.get("kind") == "object"
                            and (e.get("go_type") == 19 or "Mailbox" in e.get("name", "")) and e.get("distance", 99) < mail_r), None)
                if not box or x.bag_items().get("money", 0) < MAT.POSTAGE:
                    _INF.log_every(x.a, f"recipe_mail:{it['id']}", 1800,
                              f"[配方] {it['name']} 只有另一队的 {pick.name} 能用，下次顺路经过邮箱时寄过去")
                    continue
                _B.goto(x.a, *box["pos"], tol=3)
                if not _DOM_logistics_bags_bank._mailbox(x, 5):      # P721：没走到邮箱旁就不寄
                    _INF.log_every(x.a, "p721", 600, f"[P721] {x.name} 没走到邮箱旁，配方这次不寄")
                    continue
                r = x.a.call("send_mail", target=box["id"], to=pick.name, subject=f"配方 {it['name']}",
                             body="自动转交配方，收到后马上学习", item=str(it["id"]))
                ok = MAT.mail_ok(r)
                _lib.log(x.a, f"[配方] 邮寄 {it['name']} → {pick.name}（另一队）：{'成功' if ok else str(r)[:100]}")
                did = did or ok
    return did


def _disenchant_pending(x, eqs):
    """附魔师包里两队都穿不了的绿装及以上：分解。接口不支持对物品施法时先留着（会存银行）。"""
    import items as I
    if not any(s.get("id") == DISENCHANT_SPELL for s in x.spells()):
        return
    worn = {v.get("id") for v in (x.a.call("equipment").get("slots") or {}).values()}
    for it in x.bag_items().get("items", []):
        inf = I.info(x.a, it["id"])
        if not I.is_equipment(inf) or it["id"] in worn or (inf.get("quality_id") or 0) < 2 \
                or inf.get("bind") == "quest" or any(_DOM_logistics_bags_bank._gear_gain(y, inf, eqs) > 0 for y in _all_members()):
            continue
        if not _CONST.ITEM_SPELL_API:
            _INF.log_every(x.a, f"de_wait:{it['id']}", 3600,
                      f"[分解] {it['name']} 两队都穿不了，该分解；MCP 还不能对物品施法，先留着")
            continue
        if x.st.get("combat"):
            return
        fails = x.__dict__.setdefault("_de_fail", {})
        if not x.__dict__.get("_de_fail_reset_1925"):
            # api 001925（服务器 changelog）：分解读条结束后服务器自动拿走战利品，物品被分解掉，修好了 001920 的「没完成」。
            # 之前按 6 小时记下的失败清掉，以后失败只退避 30 分钟
            x._de_fail_reset_1925 = True
            fails.clear()
        if fails.get(it["id"], 0) > time.time():
            continue                                   # 刚失败过：30 分钟内不再试（不反复失败）
        r = x.a.call("cast", spell=DISENCHANT_SPELL, item=it["id"])
        if not (isinstance(r, dict) and r.get("ok")):
            fails[it["id"]] = time.time() + DE_RETRY_S
            _INF.log_every(x.a, f"de_fail:{it['id']}", 3600, f"[分解] {it['name']} 分解不了：{str(r)[:100]}")
            continue
        time.sleep((r.get("cast_ms") or 3000) / 1000 + 1.0)   # 读条 3 秒：期间不动，不放别的技能
        left = any(i["id"] == it["id"] for i in x.bag_items().get("items", []))
        if left:
            fails[it["id"]] = time.time() + DE_RETRY_S
        _lib.log(x.a, f"[分解] {it['name']}：{'失败（物品还在，30 分钟后再试）' if left else '成功'}")


def enchant_fits(cls, effect_stat):
    import items as I
    if effect_stat in ("sta", "any"):
        return True
    if effect_stat == "def":
        return cls in _B._TANKS
    if effect_stat == "melee":
        return cls in _B._MELEE
    return effect_stat in I.WANTS.get(cls, set())


def enchant_plan(ench):
    """附魔师会的附魔 × 两队成员身上的高价值装备：只挑属性符合穿戴者职业的组合。返回 [(人, 部位, 物品名, 附魔)]。"""
    import items as I
    plan = []
    for s in ench.spells():
        n = s.get("name", "")
        if not n.startswith("Enchant ") or " - " not in n:
            continue
        slot_word, effect = n[len("Enchant "):].split(" - ", 1)
        stat = next((v for k, v in _B._ENCH_STAT.items() if k in effect), None)
        slots = _B._ENCH_SLOT.get(slot_word)
        if not stat or not slots:
            continue
        for y in _all_members():
            if not enchant_fits(y.cls, stat):
                continue
            worn = (y.a.call("equipment").get("slots") or {})
            for sl in slots:
                w = worn.get(sl)
                inf = I.info(y.a, w["id"]) if w else None
                if not inf or not high_value(inf, y.level):
                    continue
                if w.get("enchant"):
                    continue                     # api 001927 起 equipment 显示永久附魔：已经附过的不再附
                if slot_word == "Shield" and "shield" not in str(inf.get("slot")):
                    continue
                if slot_word == "2H Weapon" and inf.get("slot") != "two_hand":
                    continue
                plan.append((y.name, sl, w.get("name"), n))
    return plan


def _enchant_mate(x, y, slot, iname, spell):
    """api 001927：附魔师 x 给队友 y 身上 slot 的装备附魔。流程同游戏客户端：
    y 先卸下这件 → 两人互相 interact 开交易 → y 把它放进「不会被交易」格（not_traded）→ x 对交易格施法
    → 双方确认，附魔生效、材料扣掉，装备留在 y 手里 → y 按原来的部位穿回去。"""
    sp = x.spell(spell) or {}
    if not sp.get("id"):
        return False
    got = []
    for mem in (x, y):
        if not mem.lock.acquire(timeout=20):
            for g in got:
                g.lock.release()
            return False
        got.append(mem)
    iid = None
    try:
        y.status()
        if _lib.dist(x.pos, y.pos) > 30:
            _lib.log(x.a, f"[附魔] {y.name} 离我 {round(_lib.dist(x.pos, y.pos))} 码，这次不给 {iname} 附魔")
            return False
        _B.goto(x.a, *y.pos, tol=3)
        w = (y.a.call("equipment").get("slots") or {}).get(slot) or {}
        if w.get("name") != iname or w.get("enchant"):
            return False
        iid = w.get("id")
        r = y.a.call("unequip", slot=slot)
        if isinstance(r, dict) and r.get("error"):
            _lib.log(x.a, f"[附魔] {y.name} 卸不下 {iname}：{str(r.get('error'))[:80]}")
            iid = None
            return False
        xid = next((e["id"] for e in y.look(limit=30) if e["name"] == x.name), None)
        yid = next((e["id"] for e in x.look(limit=30) if e["name"] == y.name), None)
        if not xid or not yid:
            return False
        y.a.call("interact", target=xid)
        time.sleep(1)
        x.a.call("interact", target=yid)
        for _ in range(6):
            time.sleep(1)
            if y.a.call("trade_status").get("window_open"):
                break
        else:
            _lib.log(x.a, f"[附魔] 和 {y.name} 开不了交易窗口")
            return False
        r = y.a.call("trade_offer_item", item=iid, not_traded=True)
        if isinstance(r, dict) and r.get("error"):
            _lib.log(x.a, f"[附魔] {y.name} 放不进「不会被交易」格：{str(r.get('error'))[:80]}")
            return False
        time.sleep(0.8)
        r = x.a.call("cast", spell=sp["id"], item_slot="trade")
        if not (isinstance(r, dict) and r.get("ok")):
            if "code 120" in str(r) or "required tool" in str(r):    # P338：缺附魔棒，60 分钟内这个附魔不再试（原来只有给自己附魔的路径记）
                x.__dict__.setdefault("_ench_notool", {})[spell] = time.time() + 3600
            _B._ench_noreagent(x, spell, r)                     # P742
            _lib.log(x.a, f"[附魔] {iname} ← {spell}：做不了 {str((r or {}).get('error') or r)[:100]}")
            return False
        time.sleep((r.get("cast_ms") or 5000) / 1000 + 0.8)
        y.a.call("trade_accept")
        time.sleep(0.5)
        x.a.call("trade_accept")
        time.sleep(2)
        ok = not y.a.call("trade_status").get("trading")
        _lib.log(x.a, f"[附魔] 通过交易窗口给 {y.name} 的 {iname} 附魔 {spell}：{'成功' if ok else '没完成'}")
        return ok
    finally:
        try:
            if y.a.call("trade_status").get("trading"):
                y.a.call("trade_cancel")
        except Exception:   # noqa: BLE001
            pass
        if iid:                                           # 无论成败都按原部位穿回去
            r = y.a.call("equip", item=iid, slot=slot)
            if isinstance(r, dict) and r.get("error"):
                _lib.log(y.a, f"[附魔] {iname} 穿回 {slot} 失败：{str(r.get('error'))[:80]}")
        for g in got:
            g.lock.release()


def tool_family(name):
    """专业工具属于哪一类（按名字：Strong Fishing Pole、Big Iron Fishing Pole 都算鱼竿）。不是工具返回 None。
    用户 2026-11-21：附魔棒（Runed Copper Rod、Runed Silver Rod……）也算专业工具，不卖；附魔回城才做，所以存银行"""
    n = name or ""
    for key, _zh in TOOL_FAMILY:
        if key == "Rod":
            if n.startswith("Runed ") and n.endswith(" Rod"):
                return key
        elif key in n:
            return key
    return None


def _craft_n(x, sid, n, why):
    """做 n 件配方 sid（每件等施法完），返回做成几件。"""
    import crafting as _cr
    done = 0
    for _ in range(n):
        if x.st.get("combat") or x.bag_items().get("slots_free", 0) < 1:
            break
        r = x.a.call("craft", recipe=int(sid))
        if isinstance(r, dict) and r.get("error"):
            _lib.log(x.a, f"[回城练裁缝] {why} 做不了：{str(r.get('error'))[:80]}")
            break
        time.sleep(_cr.CAST_S)
        done += 1
    return done


def craft_session(self, vendor_name):
    import crafting as _cr
    want = _session_want(self.name)
    if not want:
        return False
    party = getattr(self, "_party", None)
    t0 = time.time()
    _lib.log(self.a, "[回城练裁缝] 清完垃圾，开始：纺布卷 → 给队友做衬衣 → 用剩下的材料练技能")
    recipes = _cr.known(self)
    by_name = {r["name"]: (sid, r) for sid, r in recipes.items()}
    # 1. 亚麻布纺成布卷
    bolt = by_name.get("Bolt of Linen Cloth")
    if bolt:
        _fa_res = 0
        try:
            _fa_res = MAT.fa2_linen_reserve(party) if party is not None else 0   # 用户 2026-11-26：队友冲急救到 80 要的亚麻布留着
        except Exception:   # noqa: BLE001
            pass
        n = max(0, (_bag_count(self, 2589) - _cr.BANDAGE_KEEP - _fa_res) // 2)
        if n:
            k = _craft_n(self, bolt[0], n, "亚麻布卷")
            _lib.log(self.a, f"[回城练裁缝] 纺了 {k} 个亚麻布卷（留 {_cr.BANDAGE_KEEP} 个亚麻布做绷带）")
    # 2. 每人一件衬衣
    shirts = [by_name[n] for n in SHIRT_RECIPES if n in by_name]
    if want.get("shirts", True) and shirts and party is not None:
        vend = set(_cr.data().get("_vendor_items", []))
        k = 0
        for mem in party.members:
            if time.time() - t0 > SESSION_MAX_S or self.st.get("combat"):
                break
            try:
                cur = ((mem.a.call("equipment") or {}).get("slots") or {}).get("shirt")
            except Exception:   # noqa: BLE001
                cur = None
            if cur and cur.get("id") not in STARTER_SHIRTS:
                continue                                        # 已经穿着不是初始衬衣的，不换
            made = None
            for j in range(len(shirts)):
                sid, r = shirts[(k + j) % len(shirts)]
                lack = {i: c - _bag_count(self, i) for i, c in r["reagents"] if _bag_count(self, i) < c}
                if any(i not in vend for i in lack):
                    continue                                    # 缺的不是商人卖的（布卷不够）：换一种
                if lack:
                    _cr._buy_plan(self, lack, money_keep=class_reserve(self))
                    if any(_bag_count(self, i) < c for i, c in r["reagents"]):
                        continue
                if _craft_n(self, sid, 1, r["name"]):
                    made = r
                    break
            if not made:
                _lib.log(self.a, f"[回城练裁缝] 给 {mem.name} 做衬衣：材料不够，跳过")
                continue
            k += 1
            iid = made["item"]
            ok = True
            if mem is not self:
                ok = _DOM_logistics_bags_bank._session_trade(self, mem, [iid])
            if not ok:
                _lib.log(self.a, f"[回城练裁缝] {made['name']} 交易给 {mem.name} 失败，留在包里")
                continue
            r = mem.a.call("equip", item=iid)
            if isinstance(r, dict) and r.get("error"):
                _lib.log(mem.a, f"[回城练裁缝] 穿 {made['name']} 失败：{str(r.get('error'))[:80]}")
                continue
            if cur and cur.get("id") in STARTER_SHIRTS:
                mem.a.call("destroy_item", item=cur["id"])     # 初始衬衣不值钱，换下来直接丢掉
            _lib.log(mem.a, f"[回城练裁缝] 穿上 {self.name} 做的 {made['name']}"
                       + (f"（换下 {cur.get('name')}）" if cur else ""))
    # 2b. 用户 2026-11-25「买第 1 格银行背包栏，闲置包放银行」「第二个格也买了」：闲置的包已经寄走了，
    #     法师做亚麻布包（6 格，也涨裁缝）给每人放满 BANK_SLOTS_OK 格银行背包栏；队友的交易过去，到银行时自动放进去
    lb = by_name.get("Linen Bag")
    if lb and party is not None:
        for mem in party.members:
            if time.time() - t0 > SESSION_MAX_S or self.st.get("combat"):
                break
            need = getattr(mem, "_bank_bag_need", None)
            need = _B.BANK_SLOTS_OK if need is None else need
            have_b = sum(1 for it in mem.bag_items().get("items", []) if _DOM_logistics_bags_bank._bag_size(it["id"]))
            n = max(0, need - have_b)
            for _ in range(n):
                lack = {i: c - _bag_count(self, i) for i, c in lb[1]["reagents"] if _bag_count(self, i) < c}
                if lack:
                    _cr._buy_plan(self, {i: c for i, c in lack.items() if i in set(_cr.data().get("_vendor_items", []))},
                                  money_keep=class_reserve(self))
                if not _craft_n(self, lb[0], 1, "Linen Bag"):
                    break
                if mem is not self and not _DOM_logistics_bags_bank._session_trade(self, mem, [lb[1]["item"]]):
                    _lib.log(self.a, f"[回城练裁缝] Linen Bag 交易给 {mem.name} 失败，留在包里")
                    break
                _lib.log(self.a, f"[回城练裁缝] 做了 Linen Bag 给 {mem.name} 放银行背包栏")
    # 3. 用剩下的材料练技能，做出来没用的在这里卖掉
    total = 0
    for _round in range(12):
        if time.time() - t0 > SESSION_MAX_S or self.st.get("combat"):
            break
        for key in [kk for kk in _cr._PLAN_T if kk[0] == self.name]:
            _cr._PLAN_T.pop(key, None)                          # 这一轮里每次都重新按需要买线
        try:
            _cr.prepare(self, money_keep=class_reserve(self))
        except Exception as ex:   # noqa: BLE001
            _lib.log(self.a, f"[回城练裁缝] 备材料出错：{repr(ex)[:80]}")
        v = next((e for e in self.look(limit=60) if e["name"] == vendor_name), None)
        if v:
            _B.goto(self.a, *v["pos"], tol=4)
        n = _cr.tick(self, party, budget_s=min(240, SESSION_MAX_S - (time.time() - t0)), force=True)
        total += n
        _B._prev_sell_at(self, vendor_name)                        # 没用的产物照常卖掉，腾出格子接着做
        if not n:
            break
    try:
        import professions as _Pf
        sk = _Pf._prof_values(self).get("Tailoring")
    except Exception:   # noqa: BLE001
        sk = None
    _lib.log(self.a, f"[回城练裁缝] 结束：练技能做了 {total} 件，裁缝现在 {sk}，用时 {round((time.time() - t0) / 60)} 分钟")
    _session_done(self.name)
    return True


def _sw_craft_all(m, party, label):
    """全队每人把包里能练专业（涨技能）的材料用完：先去商人补线 / 瓶子等，再一件件做，直到做不了或超时。"""
    cr = _crafting()
    got = party.grab_followers()
    t_end = time.time() + SW_CRAFT_MAX_S
    made = {}

    def one(mem):
        n = 0
        try:
            # 用户 2026-11-25：先生成制作计划（背包 + 银行 + 附近商人），从银行取、去商人买齐，再做
            cr.prepare(mem, money_keep=class_reserve(mem))
        except Exception as ex:   # noqa: BLE001
            _lib.log(mem.a, f"[指令] 补制作材料出错：{repr(ex)[:80]}")
        while time.time() < t_end:
            try:
                k = cr.tick(mem, party, budget_s=120, force=True)
            except Exception as ex:   # noqa: BLE001
                _lib.log(mem.a, f"[指令] 练专业出错：{repr(ex)[:80]}")
                break
            n += k
            if not k:
                break
        made[mem.name] = n
    try:
        ts = [threading.Thread(target=one, args=(x,), daemon=True) for x in party.members]
        for t in ts:
            t.start()
        for t in ts:
            t.join(max(1, t_end - time.time() + 30))
    finally:
        party.release(got)
    _lib.log(m.a, f"[指令] {label}：把能练专业的材料用完，做了 " + "、".join(f"{k} {v} 件" for k, v in made.items()))


def craft_fa_tick(m, party):
    now = time.time()
    if any(x.st.get("combat") or x.st.get("attacker_details") for x in party.members):
        return False
    for x in party.members:
        if not _session_want(x.name) or now - getattr(x, "_craft_now_t", 0) < CRAFT_NOW_RETRY or not _DOM_survival_death_retreat._alive(x):
            continue
        vs = [v for v in world.npcs_with_role(m.map, "vendor") if _lib.dist(v[1], x.pos) <= CRAFT_NOW_R]
        if not vs:
            _INF.log_every(m.a, f"craftnow:{x.name}", 900, f"[练裁缝] {x.name} 要练裁缝，{CRAFT_NOW_R} 码内没有商人，到城镇再练")
            continue
        x._craft_now_t = now
        name, pos = min(vs, key=lambda v: _lib.dist(v[1], x.pos))
        _lib.log(m.a, f"[练裁缝] {x.name} 用背包里的材料练裁缝：带队去 {round(_lib.dist(pos, x.pos))} 码外的商人 {name}")
        party.at_npc(name, pos, lambda mem, ent: mem.sell_at(name), only=[x.name])
        return True
    if now - getattr(party, "_fa2_t", 0) < FA2_EVERY:
        return False
    party._fa2_t = now
    seen = getattr(m, "_seen", None)
    if seen and any(e.get("kind") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile"
                    and (e.get("distance") or 99) <= 30 for e in seen[1].values()):
        party._fa2_t = now - FA2_EVERY + 60              # 身边有怪：1 分钟后再看
        return False
    try:
        MAT.fa2_share(party, _actions.trade)
    except Exception as ex:   # noqa: BLE001
        _INF.log_every(m.a, "fa2share_err", 600, f"[急救] 分亚麻布出错：{repr(ex)[:100]}")
    made = [0]

    def one(x):
        # 用户 2026-12-01「法师可以做厚亚麻绷带」：20:57 法师 60 块亚麻布做 Heavy Linen Bandage 报
        # couldn't craft（缺材料 / 技能低 / 背包没格），她背包常年剩 0–2 格。做之前先就地丢垃圾腾 1 格
        def _room():
            try:
                _B.field_drop_junk(x, want=1, why="做绷带前腾格子")
            except Exception:   # noqa: BLE001
                pass
        try:
            if x is m:
                _room()
                made[0] += MAT.fa2_craft(x, party)
            elif x.lock.acquire(timeout=5):
                try:
                    _room()
                    made[0] += MAT.fa2_craft(x, party)
                finally:
                    x.lock.release()
        except Exception as ex:   # noqa: BLE001
            _INF.log_every(x.a, "fa2_err", 600, f"[急救] 冲技能出错：{repr(ex)[:100]}")
    ts = [threading.Thread(target=one, args=(x,), daemon=True) for x in party.members]
    [t.start() for t in ts]
    [t.join(MAT.FA_CRAFT_S + 30) for t in ts]
    if not made[0]:
        _INF.log_every(m.a, "fa2_none", 1800, "[急救] 这轮没人能用自己的布冲急救：" + "、".join(
            f"{x.name} {MAT.fa_value(x)}（亚麻布 {MAT.count(x, ('Linen Cloth',))}、毛料 {MAT.count(x, ('Wool Cloth',))}）"
            for x in party.members))
    return made[0] > 0


def _lt_train(m, party):  # leader_tick 第 13 段（语句 46–46），返回 True = 接管本 tick
    # 有新技能先学（在快速打怪通道之前）
    try:
        if _B.group_train(m, party):
            return True
    except TimeoutError as ex:   # P437：15:09:45 / 15:10:56 读调用超时抛穿 leader_tick（浪费约 70 秒）；按「未知，这轮跳过训练」处理
        _INF.log_every(m.a, "group_train_to", 120, f"[P437] 训练检查读超时，这一轮跳过训练：{repr(ex)[:80]}")
    return False


def spell_rank_key(cls, name):
    lst = SPELL_PRIORITY.get(cls, [])
    return lst.index(name) if name in lst else len(lst)


def _book_index(book):
    """P90：技能书 → (已知 spell id 集合, 名字 → 已知最高 rank 数字, (名字, rank) 集合)。"""
    ids, top, pairs = set(), {}, set()
    for sp in book or []:
        if sp.get("id") is not None:
            ids.add(sp.get("id"))
        n = sp.get("name")
        pairs.add((n, sp.get("rank")))
        top[n] = max(top.get(n, 0), _B._rank_num(sp.get("rank")))
    return ids, top, pairs


def _spell_known(sp, idx):
    """P90：按 spell_id 判断这一 rank 学没学；同名已有更高（或相同）rank 也算会了
    （服务器技能书只列最高 rank，学了 Backstab Rank 2 后 Rank 1 原来被当成缺，又去 Northshire 学）。"""
    ids, top, pairs = idx
    if sp.get("spell_id") in ids or (sp.get("name"), sp.get("rank")) in pairs:
        return True
    return sp.get("name") in top and top[sp["name"]] >= max(1, _B._rank_num(sp.get("rank")))


def _no_teach_names(x):
    """P48 / P90：训练师确认不教的技能。旧格式只在记录的等级内有效；新格式 until[名字] = 到这一级前都不算缺。"""
    nt = _B._NO_TEACH.get(x.name) or {}
    no = set(nt.get("names") or []) if nt.get("lvl") == x.level else set()
    no |= {n for n, lv in (nt.get("until") or {}).items() if lv > x.level}
    return no


def missing_spells(x):
    """Class spells x could learn at its level but doesn't know: [(priority, cost, name)].
    P48：训练师这一级没教的（_NO_TEACH）不算缺。P90：按 spell_id / 最高 rank 判断。"""
    return sorted((spell_rank_key(x.cls, sp["name"]), sp["cost_copper"], sp["name"]) for sp in missing_spell_rows(x))


def _group_materials_raw_fm(m, party):  # 原来叫 group_materials，被第 13454 行的同名包装覆盖；包装通过这个名字调它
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
        _DOM_logistics_bags_bank.share_bags(m, party, trade)               # 多余的背包给有空栏位的队友
        _DOM_logistics_bags_bank.mail_bags(m, party)                       # 还有多余的包：寄给另一队有空栏位的人
        S.distribute_gear(m, party)               # 做出来的装备/武器按"谁穿上能提升"分配
    except Exception as ex:   # noqa: BLE001
        _lib.log(m.a, "materials error:", repr(ex)[:120])
    finally:
        party.release(got)


def high_value(inf, level):
    """装备对当前等级是否算高价值：<30 级绿装及以上，≥30 级蓝装及以上；且物品等级不能落后太多。"""
    q = inf.get("quality_id") or 0
    need = 3 if level >= BLUE_FROM_LEVEL else 2
    return q >= need and (inf.get("item_level") or 0) >= level - HV_ILVL_GAP


def _all_members():
    return [y for p in _B._PARTY_OF_LEADER.values() for y in p.members]


def _session_want(name):
    try:
        return (_json.load(open(_B.CRAFT_SESSION, encoding="utf-8")) or {}).get(name)
    except (OSError, ValueError):
        return None


def _session_done(name):
    try:
        d = _json.load(open(_B.CRAFT_SESSION, encoding="utf-8")) or {}
    except (OSError, ValueError):
        return
    d.pop(name, None)
    if d:
        _json.dump(d, open(_B.CRAFT_SESSION, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    else:
        _os.remove(_B.CRAFT_SESSION)


def _bag_count(x, iid):
    return sum((it.get("count") or 1) for it in (x.bag_items().get("items") or []) if it.get("id") == iid)


def common_tick_gather(m, party):  # common_tick 第 11 段（原语句 39–41），返回 True = 接管本 tick
    _ctx = _B._CTX_TL.ct
    if P.fire_guard(m):                    # 用户 2026-11-20：不站在篝火上（掉血会打断生活技能）
        return True
    if P.gather_nearby(m):                 # 路过的矿点 / 草药 / 可剥皮的尸体
        return True
    MAT.apply_buff_items(m)                # 近战：磨刀石 / 护甲片
    return False

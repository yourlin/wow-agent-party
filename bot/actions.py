"""Per-member primitive actions: combat, rest, death recovery, loot, trade, vendor."""
import random
import threading
import time

import classes as C
import world
from lib import dist, goto, log, look

import json as _json
import os as _os
import re as _re

# 服务器的施法失败码（SpellCastResult），用来把 "cast failed: X (code 26)" 翻译成看得懂的原因
try:
    _FAIL_CODES = _json.load(open(_os.path.join(_os.path.dirname(__file__), "spell_fail_codes.json"), encoding="utf-8"))
except (OSError, ValueError):
    _FAIL_CODES = {}


def explain_cast_fail(e):
    """'cast failed: Sinister Strike (code 26)' → ' = EQUIPPED_ITEM_CLASS_MAINHAND（Must have a %s equipped…）'"""
    m = _re.search(r"\(code (\d+)\)", e or "")
    c = _FAIL_CODES.get(m.group(1)) if m and "cast failed" in e else None
    return f" = {c['name']}（{c['msg']}）" if c else ""


_p568_last = {}


def log_every_p568(a, name, msg, secs=15):
    if time.time() - _p568_last.get(name, 0) >= secs:
        _p568_last[name] = time.time()
        log(a, msg, name)


class Member:
    def __init__(self, agent, name, cls):
        self.a, self.name, self.cls = agent, name, cls
        self.lock = threading.RLock()     # held while acting; trades grab both locks
        self.st = {}
        self._spells, self._spells_t = [], 0
        self.last_buff = 0
        self.kills = 0
        self.looted_ids = set()
        self.yield_now = False
        self._ev_t = 0

    # ---------- state ----------
    def status(self):
        if getattr(self, "_offline", False):
            return self.st                    # 关服前已安全下线：不要自动重新进世界
        st = self.a.call("status")
        # P817：502 时 status 可能返回 {"pos": None}，原来 "pos" in st 为真就存进 self.st，之后 lp / m.pos 取到 None 抛 TypeError
        if not isinstance(st, dict) or not isinstance(st.get("pos"), dict):
            # logged out of the world (session dropped): re-enter our own character, then retry once
            if "not in world" in str(st) or not isinstance(st, dict):
                # P318：10:54 网关 502 让 4 人 status 读失败，被误判成掉线而重进角色（第 4 次）。不是明确的 "not in world"
                # 时先退避 3 秒、再读最多 2 次，读得到 pos 就当没掉线
                if "not in world" not in str(st):
                    for _ in range(2):
                        time.sleep(3)
                        st = self.a.call("status")
                        if isinstance(st, dict) and isinstance(st.get("pos"), dict):
                            log(self.a, "status 读失败后退避重读成功，不重进角色", self.name)
                            self.st = st
                            return self.st
            if "not in world" in str(st) or not isinstance(st, dict):
                # P568：接口 502 连续时全队每 2–7 秒重进一次。2 分钟内重进 ≥3 次后按 10→20→40→60 秒退避，
                # 退避期间返回上一次的 st 并标 stale，不调 enter_world（缺全队同时退避时暂停炉石/组队重建：未做）
                try:
                    now = time.time()
                    ts = [t for t in getattr(self, "_reenter_ts", []) if now - t < 120]
                    self._reenter_ts = ts
                    if ts and now - ts[-1] < 60:      # P817：同一角色 60 秒内最多重进一次
                        self.st_stale = True
                        log_every_p568(self.a, self.name, "[P817] 60 秒内刚重进过，暂不再 enter_world，沿用上次状态（stale）")
                        return self.st
                    if len(ts) >= 3:
                        wait = (10, 20, 40, 60)[min(len(ts) - 3, 3)]
                        if now - ts[-1] < wait:
                            self.st_stale = True
                            log_every_p568(self.a, self.name, f"[P568] 2 分钟内已重进 {len(ts)} 次，退避 {wait} 秒，"
                                           f"暂不 enter_world，沿用上次状态（stale）")
                            return self.st
                    ts.append(now)
                except Exception as e:
                    log(self.a, f"[P568] 退避判断出错 {e!r}", self.name)
                self.st_stale = False
                log(self.a, "不在世界中，重新进入角色", self.name)
                self.a.call("enter_world", character=self.name)
                time.sleep(2)
                st = self.a.call("status")
                # P164：06:31 掉线重进后法师落单，06:36:04 被单只 Runt 一击死（hp_last_30s 直接 0）。重进后先站 20 秒
                # 读血量 / 状态：hp <70% 就多等（最多 20 秒），期间有人打我就停止等待交给战斗逻辑
                t0 = time.time()
                while isinstance(st, dict) and "pos" in st and time.time() - t0 < 20:
                    if (st.get("hp_pct") or 100) >= 70 or st.get("combat") or st.get("attacker_details"):
                        break
                    time.sleep(3)
                    st2 = self.a.call("status")
                    if isinstance(st2, dict) and "pos" in st2:
                        st = st2
                log(self.a, f"重新进入角色后血量 {st.get('hp_pct') if isinstance(st, dict) else '?'}%，"
                            f"等了 {round(time.time() - t0)} 秒", self.name)
        if isinstance(st, dict) and isinstance(st.get("pos"), dict):     # P817：pos 为 None 不覆盖旧状态
            self.st = st
            self.st_stale = False
        return self.st

    @property
    def pos(self):
        p = self.st.get("pos") or self.status().get("pos")
        if not isinstance(p, dict):       # P817：读不到位置按 KeyError 抛（调用方已接），不再抛 TypeError
            raise KeyError("pos")
        return p["x"], p["y"], p["z"]

    @property
    def level(self):
        return self.st.get("level_num", 1)

    @property
    def map(self):
        return self.st.get("map", 0)

    def spells(self):
        if time.time() - self._spells_t > 120:
            r = self.a.call("spellbook")
            self._spells = r.get("spells", []) if isinstance(r, dict) else []
            self._spells_t = time.time()
        return self._spells

    def spell(self, name):
        return C.best_rank(self.spells(), name)

    def cast(self, name, target=None):
        s = self.spell(name)
        if not s:
            return False
        kw = {"spell": s["id"]}
        if target:
            kw["target"] = target
        r = self.a.call("cast", **kw)
        return not (isinstance(r, dict) and r.get("error"))

    def look(self, **kw):
        ents = look(self.a, **kw)
        world.record(self.map, ents)
        return ents

    def events(self):
        if time.time() - self._ev_t < 10:
            return []
        self._ev_t = time.time()
        r = self.a.call("events")
        evs = r.get("events", []) if isinstance(r, dict) else []
        for e in evs:
            if isinstance(e, str) and e.startswith("server: shutdown"):
                import lib as _lib
                mm = _re.search(r"shutdown in (\d+)\s*s", e)
                if mm:
                    _lib.note_shutdown(int(mm.group(1)))
                elif "cancel" in e:
                    _lib.note_shutdown_cancel()
                log(self.a, "evt:", e[:160])
                continue
            if isinstance(e, str) and e.startswith("chat:"):
                continue                   # 队友的旁白（Looting…/Turning in quest…）不当成拾取/任务事件记
            if any(k in e for k in ("you died", "level", "quest", "loot", "trade", "cast failed",
                                    "learned", "reward")):
                # P203：复活后迟到的「you died」事件（17:10:44 复活 5 秒后出现，deaths.jsonl 无新条目）标出来，免得被当成又死一次
                _late = ""
                try:
                    if "you died" in e and (self.st.get("life") or {}).get("state", "alive") == "alive" \
                            and (self.st.get("hp_pct") or 0) > 50:
                        _late = "（P203 复活后迟到事件，当前存活且血量 >50%，不是新死亡）"
                except Exception:   # noqa: BLE001
                    pass
                log(self.a, "evt:", e[:160] + _late + explain_cast_fail(e))
        return evs

    # ---------- death ----------
    def handle_death(self):
        life = self.st.get("life", {})
        state = life.get("state")
        if state == "dead":
            log(self.a, "died — releasing spirit")
            self.a.call("release_spirit")
            time.sleep(3)
            self.status()
            return True
        if state in ("ghost", "spirit"):
            corpse = self.status().get("life", {}).get("corpse")
            if corpse:
                cx, cy, cz = (corpse["x"], corpse["y"], corpse["z"]) if isinstance(corpse, dict) else corpse[:3]
                goto(self.a, cx, cy, cz, tol=10, timeout=180)
            for _ in range(8):
                r = self.a.call("reclaim_corpse")
                if not (isinstance(r, dict) and r.get("error")) and "too far" not in str(r):
                    if self.status().get("life", {}).get("state") == "alive":
                        log(self.a, "resurrected at corpse")
                        return True
                time.sleep(6)
            return True
        return False

    # ---------- rest ----------
    def bag_items(self):
        inv = self.a.call("inventory")
        return inv if isinstance(inv, dict) else {"items": [], "slots_free": 0}

    def rest(self, hp_th=55, mana_th=35):
        hp = self.st.get("hp_pct", 100)
        pw = self.st.get("power", {})
        low_mana = pw.get("type") == "mana" and pw.get("pct", 100) < mana_th
        if hp >= hp_th and not low_mana:
            return False
        # healers top themselves up with a spell first
        if hp < hp_th and self.cls in C.HEALS and pw.get("pct", 0) > 30:
            for h in C.HEALS[self.cls][1:]:
                if self.cast(h):
                    time.sleep(3)
                    break
        items = self.bag_items()["items"]
        used = False
        if hp < hp_th:
            food = [i for i in items if any(w in i["name"] for w in C.FOOD_WORDS)]
            if food:
                self.a.call("use_item", item=food[0]["id"])
                used = True
        if low_mana:
            drink = [i for i in items if any(w in i["name"] for w in C.DRINK_WORDS)]
            if drink:
                # P425：跟随 / 走路中喝水报 "Drink (moving)"，之后没人重喝（Linyeshfour 10:30 起一小时没回蓝）。
                # 先停止跟随站定，喝完看光环里有没有 Drink，没有就再喝一次。
                try:
                    self.a.call("stop_follow")
                except Exception:   # noqa: BLE001
                    pass
                time.sleep(0.8)
                self.a.call("use_item", item=drink[0]["id"])
                used = True
                time.sleep(1.5)
                st2 = self.status()
                names = {a.get("name") if isinstance(a, dict) else str(a) for a in st2.get("auras", [])}
                if not st2.get("combat") and not (names & {"Drink", "Food & Drink"}):
                    time.sleep(1.0)
                    self.a.call("use_item", item=drink[0]["id"])
        # wait while regenerating (food/drink last up to ~18-27s)
        for _ in range(12 if used else 6):
            if self.yield_now:
                return True              # leader needs us for a group action
            time.sleep(2.5)
            st = self.status()
            if st.get("combat"):
                return True
            pw = st.get("power", {})
            if st.get("hp_pct", 100) > 90 and (pw.get("type") != "mana" or pw.get("pct", 100) > 85):
                break
        return True

    # ---------- combat ----------
    def entity(self, eid):
        for e in self.look(limit=40):
            if e["id"] == eid:
                return e
        return None

    def fight(self, eid, timeout=75):
        """Kill an entity; returns True if it died."""
        t0 = time.time()
        melee = self.cls in C.MELEE_CLASSES
        if self.cls == "paladin":
            self.cast("Seal of Righteousness")
        opened = False
        while time.time() - t0 < timeout:
            e = self.entity(eid)
            if not e or not e.get("alive", True):
                if e is not None or opened:
                    self.kills += 1
                    return True
                return False
            loops = getattr(self, "_loops", 0) + 1
            self._loops = loops
            st = self.status() if loops % 2 or not self.st else self.st
            if st.get("life", {}).get("state") != "alive":
                return False
            d = e["distance"]
            self._tgt_dist = d                        # 给选技能用：射程外的技能先不放
            if melee:
                if d > 4.5:
                    self.a.call("move_to", x=e["pos"][0], y=e["pos"][1], z=e["pos"][2])
                if not opened:
                    self.a.call("attack", target=eid)
                    opened = True
                self._use_skill(eid, st)
            else:
                if d > 28:
                    self.a.call("move_to", x=e["pos"][0], y=e["pos"][1], z=e["pos"][2])
                    time.sleep(1.5)
                    continue
                if not opened:
                    self.a.call("stop_follow")
                self._use_skill(eid, st)
                opened = True
            if st.get("hp_pct", 100) < 40 and self.cls in C.HEALS:
                for h in C.HEALS[self.cls]:
                    if self.cast(h):
                        break
            time.sleep(1.1)
        return False

    def _use_skill(self, eid, st):
        """One GCD: pick the best off-cooldown skill for this class; fall back to auto attack."""
        import classes as C
        now = time.time()
        name, sp, cd_s = C.pick_spell(self, st, now, eid)
        if name and self.cast(name, eid):
            C.mark_cast(self, name, sp, cd_s, eid, now)
            return
        self.a.call("attack", target=eid)

    def _melee_ability(self, eid, st):
        pw = st.get("power", {})
        cur = pw.get("cur", 0)
        if self.cls == "warrior" and cur >= 15:
            self.cast("Heroic Strike", eid)
        elif self.cls == "rogue" and cur >= 45:
            self.cast("Sinister Strike", eid)
        elif self.cls == "paladin" and pw.get("pct", 0) > 40:
            self.cast("Judgement", eid)

    def defend(self):
        """Fight back while in combat."""
        for _ in range(6):
            st = self.status()
            if not st.get("combat"):
                return
            att = st.get("attacker_details") or []
            if not att:
                time.sleep(2)
                continue
            tgt = min(att, key=lambda x: x.get("distance", 99))
            self.fight(tgt["id"])
            self.loot_nearby()

    # ---------- loot ----------
    def loot_nearby(self, radius=30, ents=None):
        """Loot every corpse around that we haven't looted yet (quest items are per player)."""
        for e in (ents if ents is not None else self.look(limit=60)):
            if self.yield_now:
                return
            if e.get("kind") == "creature" and not e.get("alive", True) and e["distance"] <= radius \
                    and e["id"] not in self.looted_ids:   # any corpse, not just our own kills
                self.looted_ids.add(e["id"])
                goto(self.a, *e["pos"], tol=3)
                r = self.a.call("loot", target=e["id"])
                if isinstance(r, dict) and (r.get("items") or r.get("gold")):
                    log(self.a, "loot:", [i.get("name") for i in r.get("items", [])], r.get("gold", ""))

    # ---------- vendor ----------
    def nearest_vendor(self):
        vs = world.npcs_with_role(self.map, "vendor")
        if not vs:
            return None
        return min(vs, key=lambda v: dist(self.pos, v[1]))

    def junk_ids(self, keep_ids=()):
        """Grey items + gear nobody wears (computed for this member)."""
        import items as I
        inv = self.bag_items()
        junk = []
        for it in inv["items"]:
            if it["id"] in keep_ids or it["name"] == "Hearthstone":
                continue
            if it.get("quality") == 0:
                junk.append(it["id"])
                continue
            inf = I.info(self.a, it["id"])
            if inf and (inf.get("stackable") or inf.get("class") == "consumable"):
                continue                                  # P45：药剂/药水/卷轴等消耗品不卖
            if I.is_equipment(inf) and inf.get("bind") != "quest":
                eq = self.a.call("equipment")
                worn = {v.get("id") for v in eq.get("slots", {}).values()}
                if it["id"] in worn or I.upgrade_value(self.a, self.cls, self.level, eq, inf) > 0:
                    continue
                q = inf.get("quality_id", 1)
                req = inf.get("required_level") or 0
                # (gear has already been offered to teammates by the leader's distribution)
                if q <= 1:
                    junk.append(it["id"])                 # white gear nobody uses
                elif q == 2 and req < 10:
                    junk.append(it["id"])                 # green below lvl 10 nobody uses
                # greens ≥10 and blues+ are kept for later
        return junk

    def sell_at(self, vendor_name):
        junk = self.junk_ids()
        if not junk:
            return
        ent = next((e for e in self.look(limit=40) if e["name"] == vendor_name), None)
        if not ent:
            return
        goto(self.a, *ent["pos"], tol=4)
        names = [it["name"] for it in self.bag_items().get("items", []) if it["id"] in junk]
        r = self.a.call("batch_sell", target=ent["id"], items=junk)
        log(self.a, f"卖出 {len(junk)} 组 @ {vendor_name}（{'、'.join(names)[:160]}）:",
            str(r.get("money_after", r) if isinstance(r, dict) else r)[:80])

    def sell_junk(self):
        junk = self.junk_ids()
        if not junk:
            return
        v = self.nearest_vendor()
        if not v:
            log(self.a, "no vendor known yet; keep junk")
            return
        name, p = v
        goto(self.a, *p, tol=4, timeout=180)
        ent = next((e for e in self.look(limit=40) if e["name"] == name), None)
        if not ent:
            return
        r = self.a.call("batch_sell", target=ent["id"], items=junk)
        log(self.a, f"sold {len(junk)} stacks at {name}:", str(r)[:120])

    def equip_upgrades(self):
        import items as I
        eq = self.a.call("equipment")
        for it in self.bag_items()["items"]:
            inf = I.info(self.a, it["id"])
            if I.is_equipment(inf) and I.upgrade_value(self.a, self.cls, self.level, eq, inf) > 0:
                r = self.a.call("equip", item=it["id"])
                log(self.a, "equip", it["name"], str(r)[:80])
                eq = self.a.call("equipment")


SPLIT_TRADE = True    # trade() 接受 (id, count)（brain 看这个判断加载的是不是新版本）


def trade(giver, receiver, item_ids):
    """Move items from giver to receiver (both must be online & nearby).
    item_ids: item ids (whole stack) or (id, count) tuples (only that many: MCP trade_offer_item count)."""
    got = []
    for mem in (giver, receiver):
        if not mem.lock.acquire(timeout=20):
            for g in got:
                g.lock.release()
            return False
        got.append(mem)
    try:
        return _trade(giver, receiver, item_ids)
    finally:
        for g in got:
            g.lock.release()


def _trade(giver, receiver, item_ids):
    if True:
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
        for iid in item_ids[:6]:
            # 用户 2026-11-25：(物品 id, 数量) 只交易这么多（MCP trade_offer_item count，服务端先拆组）
            if isinstance(iid, (tuple, list)):
                giver.a.call("trade_offer_item", item=iid[0], count=iid[1])
            else:
                giver.a.call("trade_offer_item", item=iid)
        time.sleep(1.5)
        # 拆组交易：确认交易窗口里放的正好是要的数量再确认（服务端 / MCP 还没部署 count 时会整组放进去，那就取消）
        want_n = {int(i[0]): int(i[1]) for i in item_ids[:6] if isinstance(i, (tuple, list))}
        if want_n:
            mine = (giver.a.call("trade_status").get("mine") or {}).get("items") or []
            got_n = {}
            for x in mine:
                got_n[int(x.get("id") or 0)] = got_n.get(int(x.get("id") or 0), 0) + int(x.get("count") or 0)
            if any(got_n.get(k, 0) != v for k, v in want_n.items()):
                log(giver.a, f"trade -> {receiver.name}: 交易窗口里的数量 {got_n} 不是要的 {want_n}（服务器还不支持拆组？），取消")
                giver.a.call("trade_cancel")
                return False
        giver.a.call("trade_accept")
        time.sleep(0.5)
        receiver.a.call("trade_accept")
        time.sleep(2)
        ok = not giver.a.call("trade_status").get("trading")
        log(giver.a, f"trade -> {receiver.name} {item_ids[:6]}:", "OK" if ok else "failed")
        if not ok:
            giver.a.call("trade_cancel")
        return ok


def explore_point(center, radius):
    ang = random.uniform(0, 6.283)
    r = random.uniform(radius * 0.4, radius)
    import math
    return center[0] + r * math.cos(ang), center[1] + r * math.sin(ang), center[2]


SUPPLY_TARGET = 15   # keep this many food (and drinks for mana users) in bags


def supply_need(m):
    """(food_short, drink_short) for one member."""
    items = m.bag_items()["items"]
    food = sum(i["count"] for i in items if any(w in i["name"] for w in C.FOOD_WORDS))
    drink = sum(i["count"] for i in items if any(w in i["name"] for w in C.DRINK_WORDS))
    need_drink = m.cls in C.MANA_CLASSES
    return max(0, SUPPLY_TARGET - food), max(0, SUPPLY_TARGET - drink) if need_drink else 0


def buy_supplies(m, vendor_ent):
    """Buy the best food/water this vendor sells that we can use. Returns True if it sells any."""
    import items as I
    goods = m.a.call("list_goods", target=vendor_ent["id"])
    goods = (goods.get("items") or goods.get("goods") or []) if isinstance(goods, dict) else []
    food_short, drink_short = supply_need(m)
    sells_any = False
    for words, short in ((C.FOOD_WORDS, food_short), (C.DRINK_WORDS, drink_short)):
        cands = []
        for g in goods:
            if not any(w in g["name"] for w in words):
                continue
            inf = I.info(m.a, g["id"]) or {}
            if (inf.get("required_level") or 0) <= m.level:
                cands.append(g)
        if cands:
            sells_any = True
        if not cands or short <= 0:
            continue
        money = m.bag_items().get("money", 0)
        # best tier we can buy at least 5 of; otherwise the cheapest
        ok = [g for g in cands if g.get("price", 1) * 5 <= money]
        best = max(ok, key=lambda g: g.get("price", 0)) if ok else min(cands, key=lambda g: g.get("price", 0))
        afford = money // max(1, best.get("price", 1))
        count = int(min(short, afford))
        if count <= 0:
            log(m.a, f"钱不够买 {best['name']}")
            continue
        r = m.a.call("buy", target=vendor_ent["id"], item=best["id"], count=count)
        log(m.a, f"购买 {best['name']} x{count}:", str(r)[:80])
    return sells_any

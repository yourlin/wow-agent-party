"""旁白：角色做动作之前用 /say 说出要做什么，方便观察者在客户端里看（用户 2026-11-20）。

所有动作最后都走 mcp.Agent.call，那里在发出动作前调 before()，拿到结果后调 learn()。
- 说话由每个角色自己的后台线程发出，动作调用不等它返回，不拖慢行动；
  入队在动作请求之前，所以客户端里基本是先看到这句话再看到动作。
- 节流：同一角色两句话至少隔 MIN_GAP 秒，来不及说的只保留最新一句，排队超过 STALE 秒就丢掉；
  同一句话 REPEAT 秒内不重复；单纯赶路 TRAVEL_GAP 秒最多说一次。
- 名字来自角色自己看到的数据（look / inventory / quest_log / spellbook 的返回），查不到就用编号。
- 语言由 LANG 控制，默认中文：用户 2026-12-01 确认客户端已支持中文字体（原来 FRIZQT__.TTF 没有中文字形才用英文）。
本模块在热更新列表里，改措辞不用重启。ENABLED = False 可以整体关掉。
"""
import math
import queue
import threading
import time

ENABLED = True
# 用户 2026-12-01「放技能的时候会说话，改成说中文」：LANG = "zh" 说中文（怪 / 物品 / 技能名仍是服务器给的英文原名）；
# 客户端字体若显示不出中文，改回 "en"
LANG = "zh"
MIN_GAP = 4.0       # 同一角色两句话的最小间隔（秒）
REPEAT = 20.0       # 同一句话多少秒内不重复
TRAVEL_GAP = 30.0   # 「赶路」类句子的最小间隔
NEAR_ENTITY = 6.0   # move_to 目的地离某个已知单位这么近，就说「走向 <它>」
MAX_LEN = 120

# 不说话的工具：只读查询、聊天本身、太细碎的操作
QUIET = {
    "look", "status", "events", "inventory", "equipment", "quest_log", "quest_detail", "skills", "jump",
    "spellbook", "talents", "item_info", "list_goods", "party", "who", "friends", "path_plan",
    "trade_status", "check_mail", "flight_map", "inspect", "ask_directions", "transport_status",
    "say", "whisper", "channel_say", "party_chat", "guild_chat", "join_channel", "leave_channel",
    "add_friend", "remove_friend", "move_item", "face", "target", "stop_attack", "stop_follow",
    "set_stance", "set_loot_method", "accept_invite", "accept_duel", "decline_duel",
    "trade_offer_item", "trade_offer_gold", "trade_accept", "report_telemetry",
    "enter_world", "leave_world", "unequip_bag",
}
LEARN = {"look", "inventory", "quest_log", "quest_detail", "spellbook", "equipment"}

# 全部角色共用的名字表（热更新时保留）
NAMES = globals().get("NAMES", {"ent": {}, "item": {}, "quest": {}, "spell": {}})


def _st(a):
    s = a.__dict__.get("_narr")
    if s is None:
        s = a._narr = {"q": queue.Queue(maxsize=1), "sent_t": 0.0, "said": {},
                       "travel_t": 0.0, "pos": None}
    return s


# ---------------- 名字缓存 ----------------
def learn(a, tool, out):
    if not isinstance(out, dict):
        return
    try:
        if tool == "look":
            for e in out.get("entities", []) or []:
                if isinstance(e, dict) and e.get("id") and e.get("name"):
                    NAMES["ent"][str(e["id"])] = (e["name"], e.get("level"), e.get("pos"), e.get("kind"))
                    if e.get("distance") == 0.0 and e.get("pos"):
                        _st(a)["pos"] = e["pos"]
            me = out.get("self")
            if isinstance(me, dict) and me.get("pos"):
                _st(a)["pos"] = me["pos"]
            if len(NAMES["ent"]) > 5000:
                NAMES["ent"].clear()
        elif tool in ("inventory", "equipment"):
            def walk(x):
                if isinstance(x, dict):
                    if x.get("id") is not None and x.get("name") and ("count" in x or "quality" in x):
                        NAMES["item"][str(x["id"])] = x["name"]
                    for v in x.values():
                        walk(v)
                elif isinstance(x, list):
                    for v in x:
                        walk(v)
            walk(out)
        elif tool == "quest_log":
            for q in out.get("quests", []) or []:
                if q.get("id") is not None and q.get("title"):
                    NAMES["quest"][str(q["id"])] = q["title"]
        elif tool == "quest_detail":
            if out.get("id") is not None and out.get("title"):
                NAMES["quest"][str(out["id"])] = out["title"]
        elif tool == "spellbook":
            for s in out.get("spells", []) or []:
                if s.get("id") is not None and s.get("name"):
                    NAMES["spell"][str(s["id"])] = s["name"]
    except Exception:   # noqa: BLE001
        pass


def _ent(t):
    tgt = "目标" if LANG == "zh" else "target"
    if t is None:
        return tgt
    e = NAMES["ent"].get(str(t))
    if not e:
        return str(t) if not str(t).isdigit() else tgt
    name, lvl, _pos, kind = e
    if lvl and kind == "creature":
        return f"{name}（{lvl}级）" if LANG == "zh" else f"{name} (lv{lvl})"
    return name


def _item(i):
    return NAMES["item"].get(str(i), f"物品 {i}" if LANG == "zh" else f"item {i}")


def _quest(q):
    t = NAMES["quest"].get(str(q))
    if LANG == "zh":
        return f"任务[{t}]" if t else f"任务 {q}"
    return f'"{t}"' if t else f"quest {q}"


def _spell(s):
    return NAMES["spell"].get(str(s), str(s))


def _compass(dx, dy):
    # 游戏坐标：+x 朝北，+y 朝西
    ang = math.degrees(math.atan2(-dy, dx)) % 360
    names = ["北", "东北", "东", "东南", "南", "西南", "西", "西北"] if LANG == "zh" else \
        ["north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"]
    return names[int((ang + 22.5) // 45) % 8]


def describe(a, tool, args):
    """返回 (句子, 是否赶路类)；不该说的返回 (None, False)。"""
    if LANG != "zh":
        return _describe_en(a, tool, args)
    g = args.get
    if tool == "move_to":
        x, y = g("x"), g("y")
        if x is None or y is None:
            return None, False
        best = None
        for _id, (name, _lvl, p, _k) in list(NAMES["ent"].items()):
            if p and abs(p[0] - x) < NEAR_ENTITY and abs(p[1] - y) < NEAR_ENTITY:
                d = math.dist(p[:2], (x, y))
                if d < NEAR_ENTITY and (best is None or d < best[0]):
                    best = (d, name)
        if best:
            return f"走向 {best[1]}", False
        me = _st(a)["pos"]
        if me:
            d = math.dist(me[:2], (x, y))
            if d < 15:
                return None, False
            return f"往{_compass(x - me[0], y - me[1])}走，{round(d)} 码到 ({round(x)}, {round(y)})", True
        return f"赶路去 ({round(x)}, {round(y)})", True
    t = g("target")
    simple = {
        "attack": lambda: f"攻击 {_ent(t)}",
        "loot": lambda: f"拾取 {_ent(t)}",
        "gather": lambda: f"采集 {_ent(t)}",
        "interact": lambda: f"和 {_ent(t)} 对话",
        "use_object": lambda: f"使用 {_ent(t)}",
        "accept_quest": lambda: f"接{_quest(g('quest'))}",
        "complete_quest": lambda: f"交{_quest(g('quest'))}",
        "buy": lambda: f"从 {_ent(t)} 买 {g('count') or 1} 个 {_item(g('item'))}",
        "sell": lambda: f"把 {_item(g('item'))} 卖给 {_ent(t)}",
        "batch_sell": lambda: f"卖 {len(g('items') or [])} 件东西给 {_ent(t)}",
        "repair": lambda: f"在 {_ent(t)} 修装备",
        "train": lambda: f"在 {_ent(t)} 学新技能",
        "fly": lambda: f"坐飞行坐骑去 {g('destination')}",
        "set_home": lambda: f"在 {_ent(t)} 绑定炉石",
        "use_item": lambda: f"使用 {_item(g('item'))}",
        "equip": lambda: f"装备 {_item(g('item'))}",
        "destroy_item": lambda: f"丢掉 {_item(g('item'))}",
        "craft": lambda: f"制作 {_spell(g('recipe'))}",
        "follow": lambda: f"跟随 {_ent(t)}",
        "invite": lambda: f"邀请 {g('name')} 入队",
        "leave_party": lambda: "离开队伍",
        "release_spirit": lambda: "我死了，释放灵魂",
        "reclaim_corpse": lambda: "回到尸体，复活",
        "resurrect_at_spirit_healer": lambda: "在灵魂医者处复活",
        "accept_resurrect": lambda: "接受复活",
        "send_mail": lambda: f"把 {_item(g('item')) if g('item') else '一封信'} 寄给 {g('to')}",
        "take_mail": lambda: "收邮件",
        "delete_mail": lambda: "清理邮箱",
        "bank": lambda: "打开银行",
        "deposit": lambda: f"把 {_item(g('item'))} 存进银行",
        "withdraw": lambda: f"从银行取出 {_item(g('item'))}",
        "learn_talent": lambda: "点天赋",
        "reset_talents": lambda: "重置天赋",
        "trade_cancel": lambda: "取消交易",
        "duel": lambda: f"向 {_ent(t)} 发起决斗",
        "board_transport": lambda: "上船 / 上车",
        "leave_transport": lambda: "下船 / 下车",
    }
    if tool in simple:
        return simple[tool](), False
    if tool == "cast":
        sp = _spell(g("spell"))
        if t is None:
            return f"施放 {sp}", False
        return f"对 {_ent(t)} 施放 {sp}", False
    return f"执行 {tool}", False


# ---------------- 动作 → 一句话（英文版，LANG = "en" 时用） ----------------
def _describe_en(a, tool, args):
    g = args.get
    if tool == "move_to":
        x, y = g("x"), g("y")
        if x is None or y is None:
            return None, False
        best = None
        for _id, (name, _lvl, p, _k) in list(NAMES["ent"].items()):
            if p and abs(p[0] - x) < NEAR_ENTITY and abs(p[1] - y) < NEAR_ENTITY:
                d = math.dist(p[:2], (x, y))
                if d < NEAR_ENTITY and (best is None or d < best[0]):
                    best = (d, name)
        if best:
            return f"Heading to {best[1]}", False
        me = _st(a)["pos"]
        if me:
            d = math.dist(me[:2], (x, y))
            if d < 15:
                return None, False
            return f"Traveling {_compass(x - me[0], y - me[1])}, {round(d)} yd to ({round(x)}, {round(y)})", True
        return f"Traveling to ({round(x)}, {round(y)})", True
    t = g("target")
    simple = {
        "attack": lambda: f"Attacking {_ent(t)}",
        "loot": lambda: f"Looting {_ent(t)}",
        "gather": lambda: f"Gathering from {_ent(t)}",
        "interact": lambda: f"Talking to {_ent(t)}",
        "use_object": lambda: f"Using {_ent(t)}",
        "accept_quest": lambda: f"Accepting {_quest(g('quest'))}",
        "complete_quest": lambda: f"Turning in {_quest(g('quest'))}",
        "buy": lambda: f"Buying {g('count') or 1}x {_item(g('item'))} from {_ent(t)}",
        "sell": lambda: f"Selling {_item(g('item'))} to {_ent(t)}",
        "batch_sell": lambda: f"Selling {len(g('items') or [])} items to {_ent(t)}",
        "repair": lambda: f"Repairing gear at {_ent(t)}",
        "train": lambda: f"Training new skills at {_ent(t)}",
        "fly": lambda: f"Taking a flight to {g('destination')}",
        "set_home": lambda: f"Setting my hearthstone at {_ent(t)}",
        "use_item": lambda: f"Using {_item(g('item'))}",
        "equip": lambda: f"Equipping {_item(g('item'))}",
        "destroy_item": lambda: f"Throwing away {_item(g('item'))}",
        "craft": lambda: f"Crafting {_spell(g('recipe'))}",
        "follow": lambda: f"Following {_ent(t)}",
        "invite": lambda: f"Inviting {g('name')} to the group",
        "leave_party": lambda: "Leaving the group",
        "release_spirit": lambda: "I died. Releasing my spirit",
        "reclaim_corpse": lambda: "Back at my body, reviving",
        "resurrect_at_spirit_healer": lambda: "Reviving at the spirit healer",
        "accept_resurrect": lambda: "Accepting the resurrection",
        "send_mail": lambda: f"Mailing {_item(g('item')) if g('item') else 'a letter'} to {g('to')}",
        "take_mail": lambda: "Collecting my mail",
        "delete_mail": lambda: "Clearing my mailbox",
        "bank": lambda: "Opening the bank",
        "deposit": lambda: f"Putting {_item(g('item'))} in the bank",
        "withdraw": lambda: f"Taking {_item(g('item'))} from the bank",
        "learn_talent": lambda: "Spending a talent point",
        "reset_talents": lambda: "Resetting my talents",
        "trade_cancel": lambda: "Cancelling the trade",
        "duel": lambda: f"Challenging {_ent(t)} to a duel",
        "board_transport": lambda: "Boarding the transport",
        "leave_transport": lambda: "Getting off the transport",
    }
    if tool in simple:
        return simple[tool](), False
    if tool == "cast":
        sp = _spell(g("spell"))
        if t is None:
            return f"Casting {sp}", False
        return f"Casting {sp} on {_ent(t)}", False
    return f"Doing {tool.replace('_', ' ')}", False


# ---------------- 发送 ----------------
STALE = 6.0         # 排队超过这么多秒还没说出去的句子丢掉（动作早做完了）


def _sender(a, s):
    q = s["q"]
    while True:
        t0, text = q.get()
        wait = s["sent_t"] + MIN_GAP - time.time()
        if wait > 0:
            time.sleep(wait)
            try:                       # 等的时候来了更新的句子：说最新的
                t0, text = q.get_nowait()
            except queue.Empty:
                pass
        if time.time() - t0 > STALE:
            continue
        s["sent_t"] = time.time()
        try:
            a.call("say", text=text)
        except Exception:   # noqa: BLE001
            time.sleep(2)


def _ensure_thread(a, s):
    th = s.get("th")
    if th is None or not th.is_alive():
        th = s["th"] = threading.Thread(target=_sender, args=(a, s), daemon=True,
                                        name=f"narrate-{getattr(a, 'n', '?')}")
        th.start()


def before(a, tool, args):
    if not ENABLED or tool in QUIET:
        return
    text, travel = describe(a, tool, args or {})
    if not text:
        return
    text = text[:MAX_LEN]
    s = _st(a)
    now = time.time()
    if now - s["said"].get(text, 0) < REPEAT:
        return
    if travel and now - s["travel_t"] < TRAVEL_GAP:
        return
    s["said"][text] = now
    if travel:
        s["travel_t"] = now
    if len(s["said"]) > 200:
        s["said"] = {k: v for k, v in s["said"].items() if now - v < REPEAT}
    _ensure_thread(a, s)
    item = (now, text)
    try:
        s["q"].put_nowait(item)
    except queue.Full:                 # 上一句还没发出去：换成最新这句
        try:
            s["q"].get_nowait()
        except queue.Empty:
            pass
        try:
            s["q"].put_nowait(item)
        except queue.Full:
            pass

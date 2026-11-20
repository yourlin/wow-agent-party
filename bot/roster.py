"""小队编成（P107，用户 2026-11-20）。

bot、看板、kpi、agent 调度都从这里读当前编成，不再各自写死「A 3 人 + B 2 人」。
- `bot/roster.json` 不存在时用默认编成 DEFAULT。
- parties：小队键 → 角色编号列表（第一个是队长）。只有 1 个人的队就是单刷。
- 至少 2 人的队才配小队指挥 agent（party_<键>）；单刷角色由自己的角色 agent 负责路线和任务。
合队（migrate.merge）或拆队时写 roster.json，并重新生成 agents/prompts/run_*.md。
"""
import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FILE = os.path.join(HERE, "roster.json")
CHARS = {1: ("Linyeshone", "paladin"), 2: ("Linyeshtwo", "warrior"), 3: ("Linyeshthree", "rogue"),
         4: ("Linyeshfour", "priest"), 5: ("Linyeshfive", "mage")}
CLASS_ZH = {"paladin": "圣骑士", "warrior": "战士", "rogue": "潜行者", "priest": "牧师", "mage": "法师"}
DEFAULT = {"A": [1, 3, 4], "B": [2, 5]}
TITLES = {"A": "北郡小队", "B": "寒脊小队"}


def load():
    """{"parties": {键: [编号…]}, "note": str, "t": 时间}；文件坏了也回到默认编成。"""
    try:
        d = json.load(open(FILE, encoding="utf-8"))
        ps = {k: [int(n) for n in v] for k, v in (d.get("parties") or {}).items() if v}
        if sorted(n for v in ps.values() for n in v) == sorted(CHARS):
            return {"parties": ps, "note": d.get("note", ""), "t": d.get("t")}
    except (OSError, ValueError, TypeError):
        pass
    return {"parties": {k: list(v) for k, v in DEFAULT.items()}, "note": "默认编成", "t": None}


def parties():
    return load()["parties"]


def name(n):
    return CHARS[n][0]


def names(key):
    return [name(n) for n in parties().get(key, [])]


def commanded():
    """有小队指挥的队（≥2 人）：{键: [角色名…]}。"""
    return {k: [name(n) for n in v] for k, v in parties().items() if len(v) >= 2}


def solo():
    """单刷的角色名。"""
    return [name(v[0]) for v in parties().values() if len(v) == 1]


def key_of(char_name):
    for k, v in parties().items():
        if any(name(n) == char_name for n in v):
            return k
    return None


def title(key):
    v = parties().get(key) or []
    if len(v) == 1:
        return f"单刷 · {name(v[0])}"
    return TITLES.get(key, f"小队{key}")


def save(ps, note):
    d = {"parties": ps, "note": note, "t": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(FILE + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(FILE + ".tmp", FILE)
    write_prompts()


SOLO_NOTE = """
## 单刷（当前没有小队）
你现在单独升级，没有小队指挥。路线、任务选择、拉怪节奏都由你自己判断；原来写给小队指挥的「配合」类问题，
改成写进 report（`scope: "strategy"`）给监督 agent。`bot/roles/party_{PARTY}.py` 现在只管你一个人。
"""


def write_prompts():
    """按当前编成重新生成 agents/prompts/run_<角色>.md 和 run_party_<键>.md（内容没变就不写）。"""
    pdir = os.path.join(ROOT, "agents", "prompts")
    try:
        ch = open(os.path.join(pdir, "character.md"), encoding="utf-8").read()
        pt = open(os.path.join(pdir, "party.md"), encoding="utf-8").read()
    except OSError:
        return
    out = {}
    for k, v in parties().items():
        for n in v:
            nm, cls = CHARS[n]
            txt = (ch.replace("{NAME}", nm).replace("{CLASS}", CLASS_ZH[cls]).replace("{N}", str(n))
                   .replace("{PARTY_NAME}", title(k)).replace("{PARTY}", k))
            if len(v) == 1:
                txt += SOLO_NOTE.replace("{PARTY}", k)
            out[f"run_{nm}.md"] = txt
        if len(v) >= 2:
            members = " / ".join(f"{CHARS[n][0]} {CLASS_ZH[CHARS[n][1]]}" for n in v)
            out[f"run_party_{k}.md"] = (pt.replace("{PARTY_NAME}", title(k)).replace("{MEMBERS}", members)
                                         .replace("{PARTY}", k))
    for fn, txt in out.items():
        p = os.path.join(pdir, fn)
        try:
            if open(p, encoding="utf-8").read() == txt:
                continue
        except OSError:
            pass
        with open(p, "w", encoding="utf-8") as f:
            f.write(txt)

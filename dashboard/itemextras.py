"""小队观察看板的装备提示：随机后缀（"of the Owl" / 中文前缀「夜枭之」）和套装（套装名 n/N、成员、各档效果）。

用户 2026-12-08「装备的前缀附带的属性也要能显示」「单件套装要显示套装效果和凑齐了几件的效果」「在小队观察里也要做同样的处理」。

数据：
  * 后缀：游戏接口 equipment / inventory 每件物品自带 suffix {id, name, full_name, lines, stats}；中文用
    艾泽拉斯观察室（wowwebapps）生成的 core/data/enchants.json（客户端 ItemRandomProperties / SpellItemEnchantment）。
  * 套装：wowwebapps 的 core/data/itemsets.json（客户端 ItemSet / ItemSetSpell / Spell，数值按服务器 spell_template 代入；
    成员按服务器 item_template.itemset）。
两份文件不复制进本仓库，按 WOWWEBAPPS_DATA（默认 /home/ec2-user/wowwebapps/core/data）读，读不到就不显示这两块。

提示行沿用 view.tooltip 的 [左, 右, css 类] 格式，后面多一个英文：[中文, 右, 类, 英文]，模板的 tipHTML 在英文界面用第 4 项。
"""
import copy
import json
import os

DATA = os.environ.get("WOWWEBAPPS_DATA", "/home/ec2-user/wowwebapps/core/data")
_CACHE = {"mt": None, "suffix": {}, "ench": {}, "sets": {}, "item_set": {}}
# 插在这些行之前（模板属性、抗性之后；耐久度、需要等级、装备效果之前）
_BEFORE = ("耐久度", "需要等级", "装备：", "使用：", "击中时可能：", "“", "物品等级", "最多堆叠")


def _load():
    paths = [os.path.join(DATA, f) for f in ("enchants.json", "itemsets.json")]
    try:
        mt = tuple(os.path.getmtime(p) for p in paths)
    except OSError:
        return _CACHE
    if mt != _CACHE["mt"]:
        try:
            e = json.load(open(paths[0], encoding="utf-8"))
            s = json.load(open(paths[1], encoding="utf-8"))
        except (OSError, ValueError):
            return _CACHE
        _CACHE.update(mt=mt, suffix={int(k): v for k, v in (e.get("suffixes") or {}).items()},
                      ench={int(k): v for k, v in (e.get("enchants") or {}).items()},
                      sets={int(k): v for k, v in s.items()},
                      item_set={m[0]: int(k) for k, v in s.items() for m in v.get("items") or []})
    return _CACHE


def _insert(L, rows, before=_BEFORE):
    i = next((k for k, l in enumerate(L) if str(l[0]).startswith(before)), len(L))
    L[i:i] = rows


def suffix_key(it):
    """装备 / 背包里一件物品的登记键：带后缀的是「id:后缀id」（两枚 Cobalt Ring 可以一个 +3、一个 +4），否则 None。"""
    sx = (it or {}).get("suffix") or {}
    return f"{it['id']}:{sx['id']}" if it and it.get("id") and sx.get("id") else None


def with_suffix(base, it, zn_map):
    """base（view.tooltip 的结果）复制一份，加上后缀：名字、中文名、后缀属性行（白字，和物品本身属性一样）。"""
    c = _load()
    sx = it.get("suffix") or {}
    t = copy.deepcopy(base)
    row = c["suffix"].get(int(sx.get("id") or 0))
    en_suffix = sx.get("name") or (row[0] if row else "")
    zh_suffix = row[1] if row else None
    t["n"] = sx.get("full_name") or f"{base['n']} {en_suffix}".strip()
    base_zh = (zn_map or {}).get(it.get("name") or base.get("n") or "")
    if base_zh and zh_suffix:
        t["nz"] = f"{zh_suffix}{base_zh}"                 # 中文客户端把后缀放在名字前面
    lines = []
    ids = row[2] if row else []
    for k, en in enumerate(sx.get("lines") or []):
        e = c["ench"].get(ids[k]) if k < len(ids) else None
        lines.append([(e[1] if e and e[1] else en), "", "", en])
    _insert(t["L"], lines)
    return t


def set_id(entry):
    return _load()["item_set"].get(int(entry or 0))


def with_set(base, entry, worn_entries):
    """base 复制一份，加上套装块：套装名（已穿 a/b）、成员（穿着的白字，没穿的灰字）、各档效果（凑齐的绿字）。"""
    c = _load()
    sid = c["item_set"].get(int(entry or 0))
    S = c["sets"].get(sid) if sid else None
    if not S:
        return base
    worn = set(worn_entries)
    have = sum(1 for m in S["items"] if m[0] in worn)
    n = len(S["items"])
    zh = S.get("name_zh") or S["name"]
    rows = [[f"{zh}（{have}/{n}）", "", "y", f"{S['name']} ({have}/{n})"]]
    for e, en, z in S["items"]:
        rows.append([f"\u3000{z or en}", "", "" if e in worn else "d", f"\u3000{en}"])
    for th, en, z in S["bonus"]:
        rows.append([f"({th}) 套装：{z or en}", "", "g" if have >= th else "d", f"({th}) Set: {en}"])
    t = copy.deepcopy(base)
    _insert(t["L"], rows, ("物品等级", "最多堆叠"))
    return t


def suffix_stats(it):
    """后缀给的属性（接口 suffix.stats），算进看板计算属性：{"int": 6, ...}。"""
    out = {}
    key = {"strength": "str", "agility": "agi", "stamina": "sta", "intellect": "int", "spirit": "spi"}
    for s in ((it or {}).get("suffix") or {}).get("stats") or []:
        k = key.get(s.get("stat"))
        if k and s.get("value"):
            out[k] = out.get(k, 0) + s["value"]
    return out

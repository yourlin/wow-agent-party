"""天赋说明：从 wowhead 经典怀旧服（nether.wowhead.com/classic[/cn]/tooltip/spell）取每个天赋每一级的效果文字，
写进 dashboard/assets/talent_desc.json：{talent_id: {"zh": 中文名, "en": 英文名, "d": [[中文说明, 英文说明], ...每级一条]}}。
天赋和每级的法术 id 来自 guide/data/talents.json（rank_spell_ids）。已取过的不再取；每次请求间隔 0.4 秒。
看板 charsheet.py 读这个文件，鼠标悬停天赋时显示当前级和下一级的效果。只读外网。

用法：python scripts/fetch_talent_desc.py [职业名 ...]   （默认 5 个职业全取）
"""
import html
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "guide", "data", "talents.json")
OUT = os.path.join(ROOT, "dashboard", "assets", "talent_desc.json")
URL = {"zh": "https://nether.wowhead.com/classic/cn/tooltip/spell/{id}",
       "en": "https://nether.wowhead.com/classic/tooltip/spell/{id}"}
DESC = re.compile(r'<div class="q">(.*?)</div>', re.S)
SOD = re.compile(r"\[S\d+ - [^:\]]*: [^\]]*? / ([^\]]*)\]")    # [S03 - …: 赛季服效果 / 经典服效果]
SOD_ADD = re.compile(r"\s*\[S\d+ - [^:\]]*: [^\]]*\]")          # [S03 - …: 赛季服才有的附加效果]


def clean(s):
    """wowhead 把赛季服（S03）改动写进说明（可能在句中）：有「赛季服 / 经典服」两半的只留经典服，只有赛季服附加的整段删掉。"""
    return SOD_ADD.sub("", SOD.sub(lambda m: m.group(1).strip(), s or "")).strip()


def get(lang, sid):
    req = urllib.request.Request(URL[lang].format(id=sid), headers={"User-Agent": "wow-agent-party-dashboard"})
    d = json.load(urllib.request.urlopen(req, timeout=15))
    m = DESC.search(d.get("tooltip") or "")
    txt = re.sub(r"<br\s*/?>", "\n", m.group(1)) if m else ""
    return (d.get("name") or "").strip(), clean(html.unescape(re.sub(r"<[^>]+>", "", txt)).strip())


def main():
    want = set(sys.argv[1:])
    try:
        out = json.load(open(OUT, encoding="utf-8"))
    except (OSError, ValueError):
        out = {}
    classes = json.load(open(SRC, encoding="utf-8"))["classes"]
    for v in out.values():                       # 旧版取到的赛季服混合文字也清一遍
        v["d"] = [[clean(a), clean(b)] for a, b in v.get("d") or []]
    n = 0
    for cls, c in classes.items():
        if want and cls not in want:
            continue
        for tree in c.get("trees") or []:
            for tl in tree.get("talents") or []:
                key = str(tl["talent_id"])
                ids = tl.get("rank_spell_ids") or []
                cur = out.get(key) or {"en": tl.get("name"), "zh": None, "d": []}
                if len(cur["d"]) == len(ids) and all(a or b for a, b in cur["d"]) and cur.get("zh"):
                    continue
                d = []
                for sid in ids:
                    try:
                        zn, zd = get("zh", sid)
                        time.sleep(0.4)
                        en, ed = get("en", sid)
                        time.sleep(0.4)
                    except Exception as ex:   # noqa: BLE001
                        print(f"  {cls} {tl.get('name')} {sid}: {repr(ex)[:60]}", flush=True)
                        zn = zd = en = ed = ""
                    cur["zh"] = cur.get("zh") or zn or None
                    d.append([zd, ed])
                cur["d"] = d
                out[key] = cur
                n += 1
                with open(OUT + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
                os.replace(OUT + ".tmp", OUT)
                print(f"{cls} {tl.get('name')} → {cur['zh']}：{d[0][0][:40] if d else ''}", flush=True)
    with open(OUT + ".tmp", "w", encoding="utf-8") as f:     # 清理过的旧数据也要写回
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(OUT + ".tmp", OUT)
    print(f"新取 {n} 个天赋，共 {len(out)} 个")


if __name__ == "__main__":
    main()

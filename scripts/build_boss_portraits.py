#!/usr/bin/env python3
"""Boss portraits for the dashboard's 副本 tab (offline, dev only).

    uv run --no-project --with Pillow python scripts/build_boss_portraits.py [--force]

用户 2026-11-24「要完整版」：每个首领都要有头像。按顺序取：
  1. 冒险指南头像：客户端 JournalEncounterCreature 表（wago.tools）里同名首领的 128×64 ui-ej-boss 贴图。
     只覆盖约 3/4 的经典首领（死亡矿井的 Miner Johnson、怒焰裂谷、影牙城堡、监狱、通灵学院等没有）；
  2. 没有的用 Wowhead 经典版模型缩略图补：https://www.wowhead.com/classic/npc=<entry> 页面里的 displayId →
     https://wow.zamimg.com/modelviewer/classic/webthumbs/npc/<displayId % 256>/<displayId>.webp
     （300×300 透明背景的全身模型），按不透明区域裁成 2:1 的头肩像（横向的野兽取整个模型），缩到 128×64；
  3. 物件（Defias Gunpowder 火药桶，没有模型缩略图）用游戏图标（OBJECT_ICON）。
Writes dashboard/assets/icons/boss/<entry>.png. displayIds are cached in scripts/boss_display_ids.json.
"""
import io
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dashboard" / "assets" / "icons" / "boss"
CACHE = ROOT / "scripts" / "boss_display_ids.json"
JEC = "https://wago.tools/db2/JournalEncounterCreature/csv"
CASC = "https://wago.tools/api/casc/{}?download"
PAGE = "https://www.wowhead.com/classic/{kind}={entry}"
THUMB = "https://wow.zamimg.com/modelviewer/classic/webthumbs/{kind}/{mod}/{did}.webp"
W, H = 128, 64


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})   # Wowhead 对非浏览器 UA 回空页
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def display_id(kind, entry, cache):
    k = f"{kind}:{entry}"
    if k not in cache:
        html = _get(PAGE.format(kind=kind, entry=entry)).decode("utf-8", "replace")
        m = re.search(r'displayId(?:&quot;|")\s*:\s*(\d+)', html) or re.search(r'data-mv-display-id="(\d+)"', html)
        if not html:
            raise RuntimeError("empty page")      # 空页不写缓存，下次重试
        cache[k] = int(m.group(1)) if m else 0
        time.sleep(0.5)
    return cache[k]


def portrait(png):
    """全身模型 → 2:1 头肩像。竖长的（人形）取上部，横宽的（野兽、物件）取整个模型。"""
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    box = im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    if not box:
        return None
    l, t, r, b = box
    bw, bh = r - l, b - t
    if bw >= bh * 0.9:                       # 横宽：整个模型，补成 2:1
        h = max(bh, bw / 2) * 1.08
        cx, cy = (l + r) / 2, (t + b) / 2
    else:                                    # 竖长：从头顶往下约 1/3（头和肩）
        h = max(bh * 0.32, bw * 0.42)
        cx, cy = (l + r) / 2, t + h / 2 - bh * 0.015
    w = 2 * h
    crop = im.crop((round(cx - w / 2), round(cy - h / 2), round(cx + w / 2), round(cy + h / 2)))
    return crop.resize((W, H), Image.LANCZOS)


def journal_rows():
    """冒险指南：小写的首领名 → FileDataID（同名取 JournalEncounterID 最大的，经典版首领是最新加的）。"""
    import csv
    rows = {}
    for r in csv.DictReader(io.StringIO(_get(JEC).decode("utf-8"))):
        n = r["Name_lang"].strip().lower()
        if n and r["FileDataID"] not in ("", "0") and int(r["JournalEncounterID"]) > rows.get(n, (-1, 0))[0]:
            rows[n] = (int(r["JournalEncounterID"]), r["FileDataID"])
    return {k: v[1] for k, v in rows.items()}


def icon_tile(path):
    """物件（没有模型缩略图）：游戏图标居中放进 2:1 的框。"""
    ic = Image.open(path).convert("RGBA").resize((H - 8, H - 8), Image.LANCZOS)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    im.alpha_composite(ic, ((W - ic.width) // 2, 4))
    return im


OBJECT_ICON = {17155: "inv_misc_bomb_06"}       # Defias Gunpowder（死亡矿井的火药桶）


def main(force=False):
    dg = json.loads((ROOT / "guide" / "data" / "dungeons.json").read_text(encoding="utf-8"))
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    ej = journal_rows()
    OUT.mkdir(parents=True, exist_ok=True)
    made, miss, src = 0, [], {"journal": 0, "wowhead": 0, "icon": 0}
    for key, d in dg.items():
        if key.startswith("_"):
            continue
        for b in d["bosses"]:
            entry = b.get("entry")
            kind = "object" if b.get("object") else "npc"
            name = b.get("name") or b.get("object")
            p = OUT / f"{entry}.png"
            if not entry or (p.exists() and not force):
                continue
            im = None
            try:
                fid = ej.get((name or "").lower()) if kind == "npc" else None
                if fid:                                  # 1) 冒险指南头像（128×64，构图最好）
                    im, how = Image.open(io.BytesIO(_get(CASC.format(fid)))).convert("RGBA"), "journal"
                elif kind == "object" and entry in OBJECT_ICON:
                    im, how = icon_tile(ROOT / "dashboard" / "assets" / "icons" / f"{OBJECT_ICON[entry]}.png"), "icon"
                else:                                    # 2) Wowhead 经典版模型缩略图裁成头肩像
                    did = display_id(kind, entry, cache)
                    im, how = (portrait(_get(THUMB.format(kind=kind, mod=did % 256, did=did))) if did else None), "wowhead"
            except Exception as ex:   # noqa: BLE001
                print(f"  {name}: {ex!r}")
            if im is None:
                miss.append(name)
                continue
            im.save(p, optimize=True)
            made += 1
            src[how] += 1
    CACHE.write_text(json.dumps(cache, indent=0, sort_keys=True) + "\n")
    print(f"{made} written to {OUT} {src}; no portrait: {', '.join(miss) or '-'}")


if __name__ == "__main__":
    main("--force" in sys.argv)

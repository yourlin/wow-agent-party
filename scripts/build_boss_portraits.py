#!/usr/bin/env python3
"""Boss portraits for the dashboard's 副本 tab (offline, dev only).

    uv run --with Pillow python scripts/build_boss_portraits.py

For every boss in guide/data/dungeons.json, looks up its Encounter Journal portrait (the client's
JournalEncounterCreature table: creature name -> FileDataID of a 128x64 "ui-ej-boss-*" texture; classic
bosses have their own rows, JournalEncounterID 2613+) on wago.tools, downloads the BLP and writes
dashboard/assets/icons/boss/<creature entry>.png. Bosses without a journal row (Miner Johnson, Defias
Gunpowder, ...) get no file; the page shows the name only. Existing files are kept (pass --force to redo).
"""
import csv
import io
import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dashboard" / "assets" / "icons" / "boss"
JEC = "https://wago.tools/db2/JournalEncounterCreature/csv"
CASC = "https://wago.tools/api/casc/{}?download"


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "wow-agent-party build_boss_portraits"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main(force=False):
    dg = json.loads((ROOT / "guide" / "data" / "dungeons.json").read_text(encoding="utf-8"))
    rows = {}
    for r in csv.DictReader(io.StringIO(_get(JEC).decode("utf-8"))):
        n = r["Name_lang"].strip().lower()
        # 同名多条（经典版和后来的重制版）时取 JournalEncounterID 最大的那条：经典旧世的首领是最新加的
        if n and r["FileDataID"] not in ("", "0") and int(r["JournalEncounterID"]) > int(rows.get(n, {}).get("JournalEncounterID", -1)):
            rows[n] = r
    OUT.mkdir(parents=True, exist_ok=True)
    made, miss = 0, []
    for key, d in dg.items():
        if key.startswith("_"):
            continue
        for b in d["bosses"]:
            name, entry = b.get("name") or b.get("object"), b.get("entry")
            r = rows.get((name or "").lower())
            if not entry or not r:
                miss.append(name)
                continue
            p = OUT / f"{entry}.png"
            if p.exists() and not force:
                continue
            im = Image.open(io.BytesIO(_get(CASC.format(r["FileDataID"])))).convert("RGBA")
            im.save(p, optimize=True)
            made += 1
    print(f"{made} written to {OUT}; no portrait: {', '.join(miss) or '-'}")


if __name__ == "__main__":
    main("--force" in sys.argv)

#!/usr/bin/env python3
"""Pick the scenario SOPs that match what a character / party is doing right now.

Instead of every agent reading all of agents/sop/*.md (~60 KB), this script scans
the recent bot/run.log lines for the signals each SOP lists under 「识别信号」
(backticked log fragments, [Pxxx] tags) and prints only the matching SOPs.

  sop_match.py --tag a1            recent lines of character a1 (role agents)
  sop_match.py                     recent lines of everyone (party / supervisor)
  sop_match.py --scene stuck       one SOP by name, no matching
  sop_match.py --full              also print 代码入口 / 已知的坑 (implementer, supervisor)
  sop_match.py --scores            only print the score per SOP

Default output: the 通用决策原则 section of README.md plus 目标 / 做法梯子 / 取舍 /
放弃 sections of at most 2 SOPs with a non-zero score.
"""
import argparse
import os
import re
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOP = os.path.join(ROOT, "agents", "sop")
LOG = os.path.join(ROOT, "bot", "run.log")
DEATHS = os.path.join(ROOT, "bot", "deaths.jsonl")
DEV_ONLY = ("代码入口", "已知的坑")   # only with --full
MIN_SCORE = 2


def sections(path):
    out, cur = {}, None
    with open(path, encoding="utf-8") as f:
        for l in f:
            if l.startswith("## "):
                cur = l[3:].strip()
                out[cur] = [l]
            elif cur:
                out[cur].append(l)
    return out


def signals(secs):
    text = "".join(next((v for k, v in secs.items() if k.startswith("识别信号")), []))
    sig = set()
    for tok in re.findall(r"`([^`]+)`", text):
        for frag in re.split(r"…|\.\.\.|\bN\b|\bX\b|<[^>]*>", tok):
            frag = frag.strip(" ：:，,()（）[]")
            if len(frag) >= 2 and not frag.isdigit():
                sig.add(frag)
    sig.update(re.findall(r"\[P\d+\]", text))
    return sig


def recent(tag, n):
    lines = deque(maxlen=n)
    try:
        with open(LOG, encoding="utf-8", errors="replace") as f:
            for l in f:
                if not tag or f"[{tag}]" in l:
                    lines.append(l)
    except OSError:
        pass
    try:
        with open(DEATHS, encoding="utf-8", errors="replace") as f:
            lines.extend(deque(f, maxlen=20))
    except OSError:
        pass
    return "".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="")
    ap.add_argument("--lines", type=int, default=400)
    ap.add_argument("--scene", default="")
    ap.add_argument("--top", type=int, default=2)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--scores", action="store_true")
    a = ap.parse_args()

    sops = {fn[:-3]: sections(os.path.join(SOP, fn))
            for fn in sorted(os.listdir(SOP)) if fn.endswith(".md") and fn != "README.md"}
    if a.scene:
        pick = [s for s in a.scene.split(",") if s in sops]
        scores = {}
    else:
        text = recent(a.tag, a.lines)
        scores = {}
        for name, secs in sops.items():
            scores[name] = sum(min(text.count(s), 5) for s in signals(secs))
        ranked = sorted(scores, key=scores.get, reverse=True)
        pick = [s for s in ranked[: a.top] if scores[s] >= MIN_SCORE]
    print("SOP 匹配分数：" + "  ".join(f"{k}={v}" for k, v in sorted(scores.items(), key=lambda x: -x[1]))
          if scores else f"SOP 指定：{','.join(pick)}")
    if a.scores:
        return
    readme = sections(os.path.join(SOP, "README.md"))
    print("".join(next((v for k, v in readme.items() if k.startswith("通用决策原则")), [])))
    if not pick:
        print("（最近日志没有命中任何场景信号：按通用原则判断即可；需要时用 --scene <名字> 读某一份）")
        print("场景：" + "、".join(sops))
        return
    for name in pick:
        secs = sops[name]
        print(f"======== agents/sop/{name}.md ========")
        for k, v in secs.items():
            if k.startswith("识别信号"):
                continue
            if not a.full and k.startswith(DEV_ONLY):
                continue
            print("".join(v).rstrip() + "\n")


if __name__ == "__main__":
    main()

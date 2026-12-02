"""生成领域依赖报告 docs/bot-domain-deps.md（docs/bot-domain-split.md「收依赖」）：
- 领域之间：每个领域模块 import 了哪些别的领域模块、调用了几处；
- 对 brain 的剩余依赖：每个模块还有多少处 _B.xxx，分成 brain 里剩下的函数 / 共用常量 / 全局状态，并列出用得最多的名字。
用法：python scripts/domain_deps_report.py（在仓库根目录）。改了领域代码后重新生成。"""
import ast
import collections
import glob
import os
import re

BOT = "bot"
bsrc = open(os.path.join(BOT, "brain.py")).read()
bt = ast.parse(bsrc)
bL = bsrc.split("\n")
fns = set()
for n in bt.body:
    if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and "# 已搬到" not in bL[n.lineno - 1]:
        fns.add(n.name)
mods = sorted(p for p in glob.glob(os.path.join(BOT, "domains", "*", "*.py")) if not p.endswith("__init__.py"))
short = {p: os.path.relpath(p, os.path.join(BOT, "domains"))[:-3] for p in mods}
cross = collections.defaultdict(collections.Counter)
brain_dep = {}
top_names = {}
for p in mods:
    s = open(p).read()
    me = short[p]
    for alias, nm in re.findall(r"\b(_DOM_[a-z]+_[a-z_]+)\.([A-Za-z_]\w*)", s):
        other = alias[len("_DOM_"):].replace("_", "/", 1)
        if other != me:
            cross[me][other] += 1
    for m in re.findall(r"^from domains\.(\w+)\.(\w+) import|^import domains\.(\w+)\.(\w+)", s, flags=re.M):
        pass
    c = collections.Counter(re.findall(r"_B\.([A-Za-z_]\w*)", s))
    cat = collections.Counter()
    for nm, k in c.items():
        if nm in fns:
            cat["brain 函数"] += k
        elif re.fullmatch(r"[A-Z][A-Z0-9_]*", nm):
            cat["共用常量"] += k
        else:
            cat["全局状态 / 其他"] += k
    brain_dep[me] = (sum(c.values()), cat, c.most_common(8))

out = ["# bot 领域依赖报告", "",
       "由 `scripts/domain_deps_report.py` 生成，改了领域代码后重新运行。说明见 `docs/bot-domain-split.md`。", "",
       "## 领域之间的调用", "",
       "行是调用方，列是被调用的领域模块，数字是调用处数。", ""]
cols = [short[p] for p in mods]
out.append("| 调用方 \\ 被调用 | " + " | ".join(cols) + " |")
out.append("|---|" + "---|" * len(cols))
for r in cols:
    out.append(f"| {r} | " + " | ".join(str(cross[r][c]) if cross[r][c] else "" for c in cols) + " |")
out += ["", "## 还依赖 brain 的地方（`_B.xxx`）", "",
        "| 模块 | 合计 | brain 函数 | 共用常量 | 全局状态 / 其他 | 用得最多的 |", "|---|---|---|---|---|---|"]
for me, (tot, cat, top) in brain_dep.items():
    if not tot:
        continue
    out.append(f"| {me} | {tot} | {cat['brain 函数']} | {cat['共用常量']} | {cat['全局状态 / 其他']} | "
               + "、".join(f"`{n}`×{k}" for n, k in top) + " |")
out.append("")
open("docs/bot-domain-deps.md", "w").write("\n".join(out))
print("\n".join(out))

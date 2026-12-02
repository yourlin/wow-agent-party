"""拆分阶段 6：SOP「代码入口」里写成 `bot/brain.py` `fn` / `fn`（brain.py）/ `bot/tactics.py` `fn` 的，改成函数现在所在的领域模块。
只改「## 代码入口」小节；行号（括号里的数字）去掉，因为搬迁后不再准确。"""
import ast
import glob
import os
import re

BOT = "bot"
where = {}
for path in glob.glob(os.path.join(BOT, "domains", "**", "*.py"), recursive=True):
    rel = os.path.relpath(path, ".")
    for n in ast.parse(open(path).read()).body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            where[n.name] = rel
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    where.setdefault(t.id, rel)

changed = 0
for sop in sorted(glob.glob("agents/sop/*.md")):
    if sop.endswith("README.md"):
        continue
    txt = open(sop).read()
    m = re.search(r"^## 代码入口\n(.*?)(?=^## |\Z)", txt, flags=re.S | re.M)
    if not m:
        continue
    sec = m.group(1)

    def fix(mo):
        name = mo.group(2)
        if name in where:
            return f"`{where[name]}` `{name}`"
        return mo.group(0)

    new = re.sub(r"`bot/(?:brain|tactics)\.py` `([A-Za-z_]\w*)`(?:（\d+）)?".replace("([A-Za-z_]\\w*)", "(x)?([A-Za-z_]\\w*)"),
                 fix, sec)

    def fix2(mo):                                           # `fn`（brain.py）/ `fn`（tactics.py）
        name = mo.group(1)
        return f"`{where[name]}` `{name}`" if name in where else mo.group(0)
    new = re.sub(r"`([A-Za-z_]\w*)`（(?:brain|tactics)\.py[^）]*）", fix2, new)

    def fix3(mo):                                           # 同一行后面的 `fn`（1173）这类：只在已经指向领域模块的行里补
        name = mo.group(1)
        return f"`{name}`（{where[name]}）" if name in where else mo.group(0)
    new = re.sub(r"`([A-Za-z_]\w*)`（\d+）", fix3, new)
    if new != sec:
        txt = txt[:m.start(1)] + new + txt[m.end(1):]
        open(sop, "w").write(txt)
        changed += 1
        print("updated", sop)
print("changed", changed)

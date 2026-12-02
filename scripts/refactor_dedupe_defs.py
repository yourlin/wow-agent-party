"""清掉 brain.py 里的重复定义（docs/bot-domain-split.md 第 10 节「不能机械搬迁的函数」）。

两种情况：
1. 包装：第一个 def f 之后有一行 `_alias = f`，第二个 def f 调 _alias。运行时生效的是第二个，第一个只通过 _alias 被调用。
   -> 第一个 def 改名为 _alias，删掉别名那一行。名字到对象的绑定和原来完全一样（f 是第二个，_alias 是第一个）。
2. 真重复：两次定义之间顶层没有引用 f。运行时生效的是第二个（函数里的 f 都是运行时按名字查），第一个从来不会被调用。
   -> 删掉第一个。
安全检查：第一个和第二个之间，除了那一行别名，顶层代码不能引用 f（否则导入时会拿到第一个）；改完能编译、ruff F821 / F811 不新增。
"""
import ast
import re
import sys

PATH = "bot/brain.py"
src = open(PATH).read()
L = src.split("\n")
tree = ast.parse(src)
defs = {}
for n in tree.body:
    if isinstance(n, ast.FunctionDef):
        defs.setdefault(n.name, []).append(n)

edits = []      # (start, end, new_lines)
report = []
for name, ns in defs.items():
    if len(ns) < 2:
        continue
    assert len(ns) == 2, name
    a, b = ns
    refs = []
    for n in tree.body:
        if not (a.end_lineno < n.lineno < b.lineno) or isinstance(n, ast.FunctionDef):
            continue
        if any(isinstance(x, ast.Name) and x.id == name for x in ast.walk(n)):
            refs.append(n)
    # 第一个 def 上方紧挨的注释也算它的一部分
    s0 = a.lineno - 1
    while s0 > 0 and L[s0 - 1].startswith("#"):
        s0 -= 1
    if not refs:
        edits.append((s0, a.end_lineno, []))
        report.append(f"{name}: 真重复，删掉第 {a.lineno} 行的第一个定义（运行时一直用第 {b.lineno} 行的）")
        continue
    assert len(refs) == 1, (name, [r.lineno for r in refs])
    r = refs[0]
    assert isinstance(r, ast.Assign) and len(r.targets) == 1 and isinstance(r.targets[0], ast.Name) \
        and isinstance(r.value, ast.Name) and r.value.id == name and r.lineno == r.end_lineno, (name, r.lineno)
    alias = r.targets[0].id
    assert alias not in defs, alias
    line = L[a.lineno - 1]
    assert line.startswith(f"def {name}("), line
    edits.append((a.lineno - 1, a.lineno, [line.replace(f"def {name}(", f"def {alias}(", 1)
                  + ("" if "#" in line else f"  # 原来叫 {name}，被第 {b.lineno} 行的同名包装覆盖；包装通过这个名字调它")]))
    edits.append((r.lineno - 1, r.lineno, []))
    report.append(f"{name}: 包装，第一个定义改名为 {alias}，删掉 `{alias} = {name}`")

for s, e, new in sorted(edits, key=lambda x: -x[0]):
    L[s:e] = new
open(PATH, "w").write("\n".join(L))
print("\n".join(report))

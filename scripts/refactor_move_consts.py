"""把 brain.py 里只被一个领域模块用到的常量搬进那个模块（docs/bot-domain-split.md 第 6 节「收依赖」的第一步）。

条件（都满足才搬）：
- brain 顶层的 `NAME = <字面量>`（大写名字，只赋值一次，值是常量 / 由常量组成的 tuple、list、set、dict、一元负号、简单算术），
  不依赖其他名字；
- brain 自己（除了这一行）不读它；
- bot/ 下其他所有 .py（含 roles、tests）、agents/、dashboard/、metrics/ 里都不出现这个名字；
- 恰好一个领域模块用 `_B.NAME` 读它，而且没有对它赋值。
做法：赋值连同紧挨在上面的注释行搬到该领域模块顶部的常量区；模块里的 `_B.NAME` 改成 `NAME`。
"""
import ast
import glob
import os
import re
import sys

# --shared：只搬被 ≥2 个领域模块用的常量，放进 domains/common/constants.py，各模块里 _B.NAME -> _CONST.NAME
SHARED = "--shared" in sys.argv
SHARED_MOD = "bot/domains/common/constants.py"

BRAIN = "bot/brain.py"
src = open(BRAIN).read()
L = src.split("\n")
tree = ast.parse(src)


def literal(v):
    for x in ast.walk(v):
        if isinstance(x, ast.Name) or isinstance(x, ast.Call) or isinstance(x, ast.Attribute) \
                or isinstance(x, (ast.Lambda, ast.ListComp, ast.DictComp, ast.SetComp, ast.GeneratorExp, ast.Subscript)):
            return False
    return True


assign_count = {}
cands = {}
for n in tree.body:
    if isinstance(n, ast.Assign):
        for tg in n.targets:
            if isinstance(tg, ast.Name):
                assign_count[tg.id] = assign_count.get(tg.id, 0) + 1
    elif isinstance(n, (ast.AugAssign, ast.AnnAssign)) and isinstance(n.target, ast.Name):
        assign_count[n.target.id] = assign_count.get(n.target.id, 0) + 2
for n in tree.body:
    if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
        nm = n.targets[0].id
        if re.fullmatch(r"[A-Z][A-Z0-9_]*", nm) and assign_count.get(nm) == 1 and literal(n.value):
            cands[nm] = n
# brain 里除定义外的读取
loads = {}
for x in ast.walk(tree):
    if isinstance(x, ast.Name) and x.id in cands and isinstance(x.ctx, ast.Load):
        loads[x.id] = loads.get(x.id, 0) + 1
    if isinstance(x, ast.Name) and x.id in cands and isinstance(x.ctx, ast.Store) and x.lineno != cands[x.id].lineno:
        loads[x.id] = loads.get(x.id, 0) + 99          # 函数里也写它（global）：不搬
dom_files = [p for p in glob.glob("bot/domains/**/*.py", recursive=True)]
dom_src = {p: open(p).read() for p in dom_files}
other = []
for pat in ("bot/*.py", "bot/roles/*.py", "bot/tests/*.py", "agents/*.py", "dashboard/*.py", "metrics/*.py", "scripts/*.py"):
    for p in glob.glob(pat):
        if p != BRAIN and not p.startswith("scripts/refactor_"):
            other.append(open(p).read())
other_txt = "\n".join(other)

moves = {}     # module -> [names]
shared_users = {}
for nm, node in cands.items():
    if loads.get(nm):
        continue
    if re.search(rf"\b{nm}\b", other_txt):
        continue
    users = [p for p, s in dom_src.items() if re.search(rf"\b{nm}\b", s)]
    if (len(users) < 2) if SHARED else (len(users) != 1):
        continue
    if any(re.search(rf"_B\.{nm}\s*(=[^=]|\+=|-=)", dom_src[u]) or re.search(rf"(?<!_B\.)\b{nm}\b", dom_src[u]) for u in users):
        continue        # 模块里写它，或者不经 _B. 直接用了同名（可能是局部变量），不碰
    moves.setdefault(SHARED_MOD if SHARED else users[0], []).append(nm)
    if SHARED:
        shared_users.setdefault(nm, users)

# 从 brain 剪下（连同上方紧挨的注释）
cut = []
blocks = {}
for mod, names in moves.items():
    for nm in names:
        n = cands[nm]
        s0 = n.lineno - 1
        while s0 > 0 and L[s0 - 1].startswith("#"):
            s0 -= 1
        blocks[nm] = L[s0:n.end_lineno]
        cut.append((s0, n.end_lineno))
# 注释块被两个常量共享时不要重复剪：按区间合并
cut.sort()
merged = []
for a, b in cut:
    if merged and a < merged[-1][1]:
        merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
    else:
        merged.append((a, b))
for a, b in reversed(merged):
    del L[a:b]
open(BRAIN, "w").write("\n".join(L))
total = 0
if SHARED and moves:
    names = moves[SHARED_MOD]
    os.makedirs(os.path.dirname(SHARED_MOD), exist_ok=True)
    init = os.path.join(os.path.dirname(SHARED_MOD), "__init__.py")
    if not os.path.exists(init):
        open(init, "w").write('"""领域共用的工具函数和常量（docs/bot-domain-split.md）。"""\n')
    head = '"""多个领域共用的常量（从 brain.py 搬来，脚本 scripts/refactor_move_consts.py --shared）。"""\n\n'
    old_txt = open(SHARED_MOD).read() if os.path.exists(SHARED_MOD) else head
    open(SHARED_MOD, "w").write(old_txt.rstrip() + "\n\n" + "\n".join("\n".join(blocks[nm]) for nm in names) + "\n")
    for u in sorted({u for nm in names for u in shared_users[nm]}):
        s = open(u).read()
        for nm in names:
            s = re.sub(rf"\b_B\.{nm}\b", f"_CONST.{nm}", s)
        if not re.search(r"^import domains\.common\.constants as _CONST", s, flags=re.M):
            i = s.index("import brain as _B")
            j = s.index("\n", i) + 1
            s = s[:j] + "import domains.common.constants as _CONST\n" + s[j:]
        compile(s, u, "exec")
        open(u, "w").write(s)
    print(f"{SHARED_MOD}: {len(names)} 个，{len({u for nm in names for u in shared_users[nm]})} 个模块改了引用")
    moves = {}
for mod, names in moves.items():
    s = dom_src[mod]
    for nm in names:
        s = re.sub(rf"\b_B\.{nm}\b", nm, s)
    # 插在 `import brain as _B` 那一行后面
    head = "\n\n# ---------------- 常量（从 brain.py 搬来：只有本模块用）----------------\n"
    body = "\n".join("\n".join(blocks[nm]) for nm in names) + "\n"
    i = s.index("import brain as _B")
    j = s.index("\n", i) + 1
    s = s[:j] + head + body + s[j:]
    open(mod, "w").write(s)
    total += len(names)
    print(f"{mod}: {len(names)} 个")
print("共搬", total, "个常量")

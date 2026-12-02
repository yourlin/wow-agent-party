"""理清领域依赖第 1 步（docs/bot-domain-split.md）：领域模块里那些「借道 brain」的 _B.xxx 改成直接引用。

只处理三类，其余 _B.xxx（brain 里剩下的函数、共用常量、全局状态）不动：
1. brain 顶层 `import X as Y` / `import X` 绑定、之后从不重新赋值的模块别名：模块顶部加同样的 import，`_B.Y` -> `Y`。
   `goto` / `dist` / `log`（brain 从 lib 取来、每次 brain 重载都重新绑定）-> `_lib.goto` 等（`import lib as _lib`，取的是同一个对象）。
2. brain 里的转发函数、目标就在本模块：`_B.f` -> `f`。
3. 转发函数、目标在别的领域模块：`_B.f` -> `_DOM_<领域>_<模块>.f`，模块顶部加 `import domains.a.b as _DOM_a_b`。
   这样跨领域依赖在 import 里写明了，不再藏在 brain 里。
跳过：所在函数有同名局部变量（会被局部变量遮住）、模块顶层已有同名但不是同一个东西、在赋值左边（_B.x = ...）。
运行时取到的对象和原来一样：原来 _B.f 是转发函数，转发函数调用的就是 <模块>.f。
"""
import ast
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "wow-agent-party", "scripts"))
ROOT = sys.argv[1]                       # 仓库根目录（worktree）
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from refactor_move_fns_lib import local_names  # noqa: E402

BOT = os.path.join(ROOT, "bot")
bsrc = open(os.path.join(BOT, "brain.py")).read()
bL = bsrc.split("\n")
bt = ast.parse(bsrc)
imp = {}
for n in bt.body:
    if isinstance(n, ast.Import):
        for a in n.names:
            if a.asname:
                imp[a.asname] = f"import {a.name} as {a.asname}"
            elif "." not in a.name:
                imp[a.name] = f"import {a.name}"
stores = set()
glob_w = set()
for x in ast.walk(bt):
    if isinstance(x, ast.Name) and isinstance(x.ctx, (ast.Store, ast.Del)):
        stores.add(x.id)
    if isinstance(x, ast.Global):
        glob_w |= set(x.names)
imp = {k: v for k, v in imp.items() if k not in stores and k not in glob_w and not k.startswith("_DOM_")}
# brain 从 lib 取来的函数；brain 自己又 def 了同名包装的（goto：队长走路前先让队员跟随）不算，照旧走 _B.
LIB_FN = {"goto", "dist", "log"} - {n.name for n in bt.body if isinstance(n, ast.FunctionDef)}
fwd = {}
for n in bt.body:
    if isinstance(n, ast.FunctionDef):
        m = re.search(r"# 已搬到 (domains/[\w/]+)\.py", bL[n.lineno - 1])
        if m:
            fwd[n.name] = m.group(1)


def alias_of(mod):
    return "_DOM_" + mod[len("domains/"):].replace("/", "_")


total = {}
for path in sorted(glob.glob(os.path.join(BOT, "domains", "*", "*.py"))):
    rel = os.path.relpath(path, BOT)[:-3]          # domains/x/y
    src = open(path).read()
    if "_B." not in src or not re.search(r"^import brain as _B\b", src, flags=re.M):
        continue          # 没有顶层 import brain 的（如 water.py 在函数里临时 import）不动
    L = src.split("\n")
    tree = ast.parse(src)
    top = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            top[n.name] = "def"
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                top[a.asname or a.name.split(".")[0]] = "import:" + (a.name if isinstance(n, ast.Import) else n.module + "." + a.name)
        elif isinstance(n, ast.Assign):
            for tg in n.targets:
                for x in ast.walk(tg):
                    if isinstance(x, ast.Name):
                        top[x.id] = "assign"
    # 每个 _B.xxx 所在的最内层函数的局部名字
    scopes = []

    def walk(node, locs):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            locs = locs | local_names(node)
        elif isinstance(node, ast.Lambda):
            a = node.args
            locs = locs | {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs}
        elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            locs = locs | {x.id for g in node.generators for x in ast.walk(g.target) if isinstance(x, ast.Name)}
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "_B":
            scopes.append((node, locs))
        for ch in ast.iter_child_nodes(node):
            walk(ch, locs)
    walk(tree, frozenset())
    edits = []
    need_imp = set()
    need_dom = set()
    cnt = {"导入": 0, "本模块": 0, "跨领域": 0, "跳过": 0}
    for node, locs in scopes:
        nm = node.attr
        if not isinstance(node.ctx, ast.Load):
            continue
        new = None
        if nm in LIB_FN:
            if "_lib" in locs or top.get("_lib", "import:lib") != "import:lib":
                cnt["跳过"] += 1
                continue
            new, kind = f"_lib.{nm}", "导入"
            need_imp.add("import lib as _lib")
        elif nm in imp:
            want = imp[nm]
            mod = want.split()[1]
            if nm in locs or (nm in top and top[nm] != "import:" + mod):
                cnt["跳过"] += 1
                continue
            new, kind = nm, "导入"
            need_imp.add(want)
        elif nm in fwd and fwd[nm] == rel:
            if nm in locs or top.get(nm) != "def":
                cnt["跳过"] += 1
                continue
            new, kind = nm, "本模块"
        elif nm in fwd:
            a = alias_of(fwd[nm])
            if a in locs:
                cnt["跳过"] += 1
                continue
            new, kind = f"{a}.{nm}", "跨领域"
            need_dom.add(fwd[nm])
        else:
            continue
        ln = node.lineno
        assert node.end_lineno == ln
        raw = L[ln - 1].encode("utf-8")
        c0 = len(raw[:node.col_offset].decode("utf-8"))
        c1 = len(raw[:node.end_col_offset].decode("utf-8"))
        assert L[ln - 1][c0:c1] == f"_B.{nm}", (path, ln, L[ln - 1][c0:c1])
        edits.append((ln, c0, c1, new))
        cnt[kind] += 1
    for ln, c0, c1, new in sorted(edits, reverse=True):
        L[ln - 1] = L[ln - 1][:c0] + new + L[ln - 1][c1:]
    out = "\n".join(L)
    # 在 `import brain as _B` 后面补 import（已有的不重复）
    adds = sorted(i for i in need_imp if not re.search(rf"^{re.escape(i)}\b", out, flags=re.M))
    adds += [f"import {m.replace('/', '.')} as {alias_of(m)}  # noqa: E402  跨领域依赖" for m in sorted(need_dom)
             if not re.search(rf"^import {re.escape(m.replace('/', '.'))} as ", out, flags=re.M)]
    if adds:
        i = out.index("import brain as _B")
        j = out.index("\n", i) + 1
        out = out[:j] + "\n".join(adds) + "\n" + out[j:]
    compile(out, path, "exec")
    open(path, "w").write(out)
    total[rel] = cnt
for k, v in total.items():
    print(k, v)

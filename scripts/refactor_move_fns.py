"""把 brain.py 的一组顶层函数纯搬迁到领域模块（docs/bot-domain-split.md 阶段 3-5）。

用法：python scripts/refactor_move_fns.py plan.json [--dry]
plan.json：{"domains/movement/ops.py": ["fn1", "fn2", ...], ...}（路径相对 bot/）

对每个函数：
- 连同紧挨在上面的注释块一起从 brain.py 剪下，原位置换成同名转发函数
  `def fn(*a, **k): return _DOM_<x>.fn(*a, **k)`（模块在 brain 末尾导入，转发在调用时才查，热更新后拿到新代码）。
- 在新模块里，函数体内读到的、新模块自己没定义的 brain 全局名字加 `_B.` 前缀（按 AST 的 Name 节点精确定位）；
  标准库 / brain 顶部 import 的模块别名照样加 `_B.`（统一、零歧义：取的就是 brain 当时绑定的对象）。
- 不搬（留在 brain，打印原因）：重复定义的、有别名赋值（X = fn）的、函数里有 global / globals() / locals() / __file__ 的、
  默认参数或装饰器引用了 brain 名字的、在 brain 导入时就会被调用的（模块顶层代码里调用）。
核对：新模块里每个函数去掉 `_B.` 后与原源码逐字相同（脚本自己检查，不同就中止）。
"""
import ast
import builtins
import json
import os
import re
import sys

BOT = "bot"
BRAIN = os.path.join(BOT, "brain.py")
plan = json.load(open(sys.argv[1]))
# "__force__"：这些名字虽然在模块顶层被引用（例如行为表里），照样搬；表里拿到的是转发函数，调用时才查领域模块
FORCE = set(plan.pop("__force__", []))
dry = "--dry" in sys.argv

src = open(BRAIN).read()
lines = src.split("\n")
tree = ast.parse(src)
BUILTINS = set(dir(builtins))

defs = {}
count = {}
for n in tree.body:
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
        count[n.name] = count.get(n.name, 0) + 1
        defs[n.name] = n
top_names = set()
for n in tree.body:
    for x in ast.walk(n) if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Import, ast.ImportFrom,
                                           ast.FunctionDef, ast.ClassDef, ast.For, ast.With, ast.Try, ast.If)) else []:
        pass
for n in ast.walk(tree):
    pass
# brain 模块级绑定的所有名字（含 import、for/with/try/if 里的顶层赋值）
for n in tree.body:
    stack = [n]
    while stack:
        x = stack.pop()
        if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            top_names.add(x.name)
            continue
        if isinstance(x, (ast.Import, ast.ImportFrom)):
            for a in x.names:
                top_names.add((a.asname or a.name).split(".")[0])
        if isinstance(x, ast.Name) and isinstance(x.ctx, (ast.Store, ast.Del)):
            top_names.add(x.id)
        stack.extend(ast.iter_child_nodes(x))

# 别名赋值：顶层 X = fn / 容器里放 fn 都算（fn 作为值出现在顶层非 def 语句里）
aliased = set()
called_at_import = set()
for n in tree.body:
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
        continue
    for x in ast.walk(n):
        if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load) and x.id in defs:
            aliased.add(x.id)
        if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id in defs:
            called_at_import.add(x.func.id)
# 类体里引用的函数（Party 方法里调用是运行时的，没关系；类体顶层引用才是导入时）
for n in tree.body:
    if isinstance(n, ast.ClassDef):
        for b in n.body:
            if not isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for x in ast.walk(b):
                    if isinstance(x, ast.Name) and x.id in defs:
                        aliased.add(x.id)


def local_names(fn):
    """函数里所有局部绑定的名字（参数、赋值、for、with、except、import、推导式、嵌套 def / lambda 参数）。"""
    out = set()
    a = fn.args
    for arg in a.posonlyargs + a.args + a.kwonlyargs:
        out.add(arg.arg)
    if a.vararg:
        out.add(a.vararg.arg)
    if a.kwarg:
        out.add(a.kwarg.arg)
    for x in ast.walk(fn):
        if x is fn:
            continue
        if isinstance(x, ast.Name) and isinstance(x.ctx, (ast.Store, ast.Del)):
            out.add(x.id)
        elif isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(x.name)
            if not isinstance(x, ast.ClassDef):
                for arg in x.args.posonlyargs + x.args.args + x.args.kwonlyargs:
                    out.add(arg.arg)
                if x.args.vararg:
                    out.add(x.args.vararg.arg)
                if x.args.kwarg:
                    out.add(x.args.kwarg.arg)
        elif isinstance(x, ast.Lambda):
            for arg in x.args.posonlyargs + x.args.args + x.args.kwonlyargs:
                out.add(arg.arg)
            if x.args.vararg:
                out.add(x.args.vararg.arg)
            if x.args.kwarg:
                out.add(x.args.kwarg.arg)
        elif isinstance(x, ast.ExceptHandler) and x.name:
            out.add(x.name)
        elif isinstance(x, (ast.Import, ast.ImportFrom)):
            for al in x.names:
                out.add((al.asname or al.name).split(".")[0])
        elif isinstance(x, ast.arg):
            out.add(x.arg)
    return out


def unsafe(fn):
    if count.get(fn.name, 0) != 1:
        return "重复定义"
    if fn.name in aliased and fn.name not in FORCE:
        return "有别名赋值 / 在顶层被引用"
    if fn.name in called_at_import:
        return "导入时被调用"
    if fn.decorator_list:
        return "有装饰器"
    for d in fn.args.defaults + fn.args.kw_defaults:
        if d is None:
            continue
        for x in ast.walk(d):
            if isinstance(x, ast.Name) and x.id not in BUILTINS:
                return "默认参数引用 brain 名字"
    for x in ast.walk(fn):
        if isinstance(x, (ast.Global, ast.Nonlocal)) and isinstance(x, ast.Global):
            return "有 global 语句"
        if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id in ("globals", "locals", "vars", "exec", "eval"):
            return f"调用了 {x.func.id}()"
        if isinstance(x, ast.Name) and x.id in ("__file__", "__name__", "__builtins__"):
            return f"用了 {x.id}"
        if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id == "super":
            return "super()"
    return None


def block_start(fn):
    """函数上方紧挨着的注释行也一起搬。"""
    i = fn.lineno - 1
    while i - 1 >= 0 and lines[i - 1].lstrip().startswith("#") and not lines[i - 1].startswith(" "):
        i -= 1
    return i


moving = {}
skipped = {}
for mod, names in plan.items():
    for nm in names:
        fn = defs.get(nm)
        if fn is None:
            skipped[nm] = "不存在"
            continue
        why = unsafe(fn)
        if why:
            skipped[nm] = why
            continue
        moving[nm] = mod

alias_of = {mod: "_DOM_" + re.sub(r"\W", "_", mod[len("domains/"):-3]) for mod in plan}
mod_src = {mod: [] for mod in plan}
fwd = {}
for nm, mod in moving.items():
    fn = defs[nm]
    s0, s1 = block_start(fn), fn.end_lineno
    seg = lines[s0:s1]
    loc = local_names(fn)
    moved_here = {k for k, v in moving.items() if v == mod}
    ins = []           # (行, 列) 需要插入 "_B."
    for x in ast.walk(fn):
        if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load):
            if x.id in loc or x.id in BUILTINS or x.id in moved_here:
                continue
            if x.id in top_names:
                # col_offset 是 UTF-8 字节偏移，中文行要换算成字符偏移
                raw = lines[x.lineno - 1].encode("utf-8")
                ins.append((x.lineno, len(raw[:x.col_offset].decode("utf-8"))))
            else:
                raise SystemExit(f"{nm}: 名字 {x.id} 在 brain 里找不到定义（第 {x.lineno} 行）")
    # 从后往前插入，避免列号偏移
    seg2 = list(seg)
    for (ln, col) in sorted(ins, reverse=True):
        k = ln - 1 - s0
        seg2[k] = seg2[k][:col] + "_B." + seg2[k][col:]
    # 核对：去掉插入的 _B. 后逐字相同
    chk = list(seg2)
    for (ln, col) in sorted(ins, reverse=True):
        k = ln - 1 - s0
        pos = col + 3 * sum(1 for (l2, c2) in ins if l2 == ln and c2 < col)
        assert chk[k][pos:pos + 3] == "_B.", (nm, ln, col)
        chk[k] = chk[k][:pos] + chk[k][pos + 3:]
    assert chk == seg, nm
    # 再核对：新源码能解析，且搬过去的 Name 节点都落在 _B. 后面
    ast.parse("\n".join(seg2))
    mod_src[mod].append("\n".join(seg2))
    a = alias_of[mod]
    sig = lines[fn.lineno - 1]
    fwd[nm] = (s0, s1, [f"def {nm}(*a, **k):  # 已搬到 {mod}（拆分阶段 3-5），这里转发",
                        f"    return {a}.{nm}(*a, **k)"])

print(f"搬 {len(moving)} 个函数，跳过 {len(skipped)} 个")
for k, v in sorted(skipped.items(), key=lambda kv: kv[1]):
    print("  跳过", k, "：", v)
if dry:
    sys.exit(0)

# 改 brain：从后往前替换
for nm, (s0, s1, new) in sorted(fwd.items(), key=lambda kv: -kv[1][0]):
    lines[s0:s1] = new
tail = ["", "", "# ---------------- 领域模块（拆分阶段 3-5）：上面的转发函数调用这些模块；放在文件末尾导入，"
        "此时 brain 的名字都已定义 ----------------"]
for mod in plan:
    if any(v == mod for v in moving.values()):
        dotted = mod[:-3].replace("/", ".")
        tail.append(f"import {dotted} as {alias_of[mod]}  # noqa: E402")
tail.append("if _hw is not None:")
tail.append("    for _m in (" + ", ".join(alias_of[m] for m in plan if any(v == m for v in moving.values())) + ",):")
tail.append("        if _m.__name__ not in _hw.mtime:")
tail.append("            _hw.mods.append(_m)")
tail.append("            _hw.version[_m.__name__] = 1")
tail.append("            _hw.log(f\"[hot] 开始监视 {_m.__name__}（拆分）\")")
tail.append("        _hw.mtime[_m.__name__] = _hw._mt(_m)")
_have = "\n".join(lines)
_new_imports = [t for t in tail if t.startswith("import ") and t not in _have]
if _new_imports:
    lines += tail[:3] + _new_imports + tail[3 + sum(1 for t in tail if t.startswith("import ")):] + [""]
open(BRAIN, "w").write("\n".join(lines))

for mod, parts in mod_src.items():
    if not parts:
        continue
    path = os.path.join(BOT, mod)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pkg = os.path.dirname(path)
    while pkg != BOT:
        init = os.path.join(pkg, "__init__.py")
        if not os.path.exists(init):
            open(init, "w").write('"""领域包（docs/bot-domain-split.md）。"""\n')
        pkg = os.path.dirname(pkg)
    head = (f'"""{mod[len("domains/"):-3].replace("/", " / ")}：从 brain.py 纯搬迁的函数（docs/bot-domain-split.md 阶段 3-5）。\n'
            f'逻辑和原来逐字相同，只是 brain 的全局名字改成 _B.xxx（运行时取）；brain 里同名函数转发到这里。"""\n'
            f"import brain as _B  # noqa: F401\n")
    existing = open(path).read() if os.path.exists(path) else head
    open(path, "w").write(existing.rstrip() + "\n\n\n" + "\n\n\n".join(parts) + "\n")
print("done")

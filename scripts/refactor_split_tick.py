"""把 brain.py 里一个很长的 tick 函数（leader_tick / follower_tick）按「没有局部变量跨过去」的切点切成几段行为函数。

用法：python scripts/refactor_split_tick.py <函数名> <前缀> '<段名>:<起始语句号>,<段名>:<起始语句号>,...'
例：  python scripts/refactor_split_tick.py leader_tick lt 'prelude:0,common:13,...,quest:47'

- 第 i 段 = 顶层语句 [起点_i, 起点_{i+1})，连同语句之间的注释，原样成为 `def _<前缀>_<段名>(m, party):` 的函数体（缩进不变）。
- 段里的 `return`（不在嵌套函数里的）：裸 `return` -> `return True`；`return <表达式>` -> `return _took(<表达式>)`（照样求值，返回 True）。
  段末尾补 `return False`（没接管，继续下一段）。
- 原函数保留同名，改成按顺序跑这些段（兼容旧调用）：`for seg in _<前缀>_SEGMENTS: if seg(m, party): return`。
- 安全检查（不满足就中止，不写文件）：
  1. 每个切点处没有活跃的局部变量跨过去（作用域敏感的活跃变量分析：段里第一次出现是读的名字，不能是前面的段写过的局部变量）；
  2. 段里读到、但段里没写的名字，不能是原函数的局部变量（否则拆开后会变成读 brain 的全局变量）；
  3. 拆出来的每个函数都能单独编译。
"""
import ast
import sys

PATH = "bot/brain.py"
FN, PFX, SPEC = sys.argv[1], sys.argv[2], sys.argv[3]
segs = [(p.split(":")[0], int(p.split(":")[1])) for p in SPEC.split(",")]
src = open(PATH).read()
L = src.split("\n")
tree = ast.parse(src)
fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == FN]
assert len(fns) == 1, f"{FN} 定义了 {len(fns)} 次"
fn = fns[0]
B = fn.body
assert segs[0][1] == 0 and all(segs[i][1] < segs[i + 1][1] for i in range(len(segs) - 1)) and segs[-1][1] < len(B)

SCOPES = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Lambda, ast.FunctionDef, ast.AsyncFunctionDef)


def bound_in(scope):
    b = set()
    if isinstance(scope, (ast.Lambda, ast.FunctionDef, ast.AsyncFunctionDef)):
        a = scope.args
        for x in a.posonlyargs + a.args + a.kwonlyargs:
            b.add(x.arg)
        if a.vararg:
            b.add(a.vararg.arg)
        if a.kwarg:
            b.add(a.kwarg.arg)
        body = scope.body if isinstance(scope.body, list) else [scope.body]
        for s in body:
            for x in ast.walk(s):
                if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store):
                    b.add(x.id)
    else:
        for g in scope.generators:
            for x in ast.walk(g.target):
                if isinstance(x, ast.Name):
                    b.add(x.id)
    return b


def occ(node):
    out = []

    def inner(n, hid, scope):
        if isinstance(n, SCOPES):
            hid = hid | bound_in(n)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in hid:
            out.append((scope.lineno, scope.col_offset, n.id, True))
        for ch in ast.iter_child_nodes(n):
            inner(ch, hid, scope)

    def visit(n):
        if isinstance(n, SCOPES) and n is not node:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append((n.lineno, n.col_offset, n.name, False))
                for d in n.args.defaults + [d for d in n.args.kw_defaults if d]:
                    visit(d)
                for ch in n.body:
                    inner(ch, bound_in(n), n)
            else:
                inner(n, set(), n)
            return
        if isinstance(n, ast.Name):
            out.append((n.lineno, n.col_offset, n.id, isinstance(n.ctx, ast.Load)))
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.append((n.lineno, n.col_offset, n.name, False))
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                out.append((n.lineno, n.col_offset, (a.asname or a.name).split(".")[0], False))
        for ch in ast.iter_child_nodes(n):
            visit(ch)
    visit(node)
    return sorted(out)


UE, ST, LD = [], [], []
for s in B:
    first, stores, loads = {}, set(), set()
    for _, _, n, isl in occ(s):
        first.setdefault(n, isl)
        (loads if isl else stores).add(n)
    UE.append({n for n, l in first.items() if l})
    ST.append(stores)
    LD.append(loads)
params = {a.arg for a in fn.args.args}
assert params == {"m", "party"}, params
locs = set().union(*ST) - params

bounds = [s for _, s in segs] + [len(B)]
for i in range(1, len(segs)):
    k = bounds[i]
    live, dead = set(), set()
    for j in range(k, len(B)):
        live |= (UE[j] - dead)
        dead |= ST[j]
    cross = live & locs & set().union(*ST[:k])
    assert not cross, f"切点 {segs[i][0]}（语句 {k}）有局部变量跨过去：{sorted(cross)}"
for i, (name, a) in enumerate(segs):
    b = bounds[i + 1]
    st = set().union(*ST[a:b])
    ld = set().union(*LD[a:b])
    leak = (ld - st) & locs
    assert not leak, f"段 {name} 读了原函数的局部变量但自己没写：{sorted(leak)}"


def char_col(lineno, col):
    return len(L[lineno - 1].encode("utf-8")[:col].decode("utf-8"))


def returns_of(stmts):
    out = []

    def visit(n):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            return
        if isinstance(n, ast.Return):
            out.append(n)
        for ch in ast.iter_child_nodes(n):
            visit(ch)
    for s in stmts:
        visit(s)
    return out


new_funcs = []
for i, (name, a) in enumerate(segs):
    b = bounds[i + 1]
    start = (B[a - 1].end_lineno) if a > 0 else fn.body[0].lineno - 1
    # 段从上一条语句结束后的下一行开始（带上中间的注释），第一段从函数体第一行开始
    if a == 0:
        start = fn.lineno          # def 行之后
        # 跳过 docstring 之类没有：直接从 def 下一行
    end = B[b - 1].end_lineno
    seg = L[start:end]
    edits = []
    for r in returns_of(B[a:b]):
        ln, col = r.lineno, char_col(r.lineno, r.col_offset)
        if r.value is None:
            edits.append((ln, col, col + len("return"), "return True"))
        else:
            vs = char_col(r.value.lineno, r.value.col_offset)
            ve_ln, ve = r.value.end_lineno, char_col(r.value.end_lineno, r.value.end_col_offset)
            edits.append((ve_ln, ve, ve, ")"))
            edits.append((ln, col, vs, "return _took("))
    for ln, c0, c1, txt in sorted(edits, key=lambda e: (e[0], e[1]), reverse=True):
        k = ln - 1 - start
        seg[k] = seg[k][:c0] + txt + seg[k][c1:]
    body = "\n".join(seg).rstrip()
    fname = f"_{PFX}_{name}"
    code = (f"def {fname}(m, party):  # {FN} 第 {i + 1} 段（语句 {a}–{b - 1}），返回 True = 接管本 tick\n"
            f"{body}\n    return False\n")
    compile(code, fname, "exec")
    new_funcs.append((fname, name, code))

seg_list = ", ".join(f for f, _, _ in new_funcs)
wrapper = (f"def {FN}(m, party):\n"
           f"    \"\"\"拆成 {len(new_funcs)} 段（见 _{PFX.upper()}_SEGMENTS，行为表里逐段登记）。这里按顺序跑一遍，兼容直接调用 {FN} 的代码。\"\"\"\n"
           f"    for _seg in _{PFX.upper()}_SEGMENTS:\n"
           f"        if _seg(m, party):\n"
           f"            return\n")
helper = "" if "def _took(" in src else (
    "def _took(_value=None):\n"
    "    \"\"\"tick 段里 `return <表达式>` 改写成 `return _took(<表达式>)`：表达式照样求值，段返回 True（接管本 tick）。\"\"\"\n"
    "    return True\n\n\n")
block = helper + "\n\n".join(c for _, _, c in new_funcs) + "\n\n" + \
    f"_{PFX.upper()}_SEGMENTS = [{seg_list}]\n\n\n" + wrapper
L[fn.lineno - 1:fn.end_lineno] = block.rstrip("\n").split("\n")
open(PATH, "w").write("\n".join(L))
print("segments:", [(n, f) for f, n, _ in new_funcs])

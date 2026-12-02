"""把一个已经是「行为段」的函数（返回 True = 接管）继续切成几段；跨切点活跃的局部变量放进本 tick 的上下文对象 c。

用法：python scripts/refactor_split_ctx.py <函数名> '<段名>:<起始语句号>,...'
- 只处理 brain.py 顶层函数，参数必须是 (m, party)，最后一条语句必须是 `return False`。
- 跨任一切点活跃的局部变量集合 V：函数作用域里（含内层推导式 / lambda 对外层名字的读）对 V 里名字的每次出现都改写成 `_ctx.<名字>`；
  内层作用域自己绑定的同名变量不动。
- 第一段开头新建 `_ctx = party._ltc = _types.SimpleNamespace()`；后面每段开头 `_ctx = party._ltc`。
- 原函数名保留为按顺序跑这些段的函数。
- 检查：except ... as / := / import / def / global 不能绑定 V 里的名字（这些不能改成属性）；改写后每段都能编译；
  把 `_ctx.` 去掉后，所有段拼起来和原函数体逐字相同（除了新加的开头和结尾行）。
"""
import ast
import sys

PATH = "bot/brain.py"
FN, SPEC = sys.argv[1], sys.argv[2]
# 上下文挂在哪：leader_tick 只有队长线程跑，用 party._ltc；follower_tick 每个队员一个线程同时跑，必须用 m._ftc（每人一份）
HOLDER = sys.argv[3] if len(sys.argv) > 3 else "party._ltc"
segs = [(p.split(":")[0], int(p.split(":")[1])) for p in SPEC.split(",")]
src = open(PATH).read()
L = src.split("\n")
tree = ast.parse(src)
fn = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == FN]
assert len(fn) == 1
fn = fn[0]
assert [a.arg for a in fn.args.args] == ["m", "party"]
B = fn.body
last = B[-1]
assert isinstance(last, ast.Return) and isinstance(last.value, ast.Constant) and last.value.value is False
B = B[:-1]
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


def names_in_fn_scope(node):
    """函数作用域里的名字出现：(Name 节点, 是读, 位置用于活跃分析)。内层作用域只收对外层名字的读。"""
    out = []

    def inner(n, hid, scope):
        if isinstance(n, SCOPES):
            hid = hid | bound_in(n)
        if isinstance(n, ast.Name) and n.id not in hid:
            out.append((n, True, (scope.lineno, scope.col_offset)))
        for ch in ast.iter_child_nodes(n):
            inner(ch, hid, scope)

    def visit(n):
        if isinstance(n, SCOPES):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in n.args.defaults + [d for d in n.args.kw_defaults if d]:
                    visit(d)
                for ch in n.body:
                    inner(ch, bound_in(n), n)
            else:
                # 推导式第一个 iter 在外层作用域求值，其余在内层：保守地都按内层处理（只收读）
                inner(n, set(), n)
            return
        if isinstance(n, ast.Name):
            out.append((n, isinstance(n.ctx, ast.Load), (n.lineno, n.col_offset)))
        for ch in ast.iter_child_nodes(n):
            visit(ch)
    visit(node)
    return out


per = [names_in_fn_scope(s) for s in B]
UE, ST = [], []
for occ in per:
    first, st = {}, set()
    for nd, isl, pos in sorted(occ, key=lambda o: o[2]):
        first.setdefault(nd.id, isl)
        if not isl:
            st.add(nd.id)
    UE.append({n for n, l in first.items() if l})
    ST.append(st)
locs = set().union(*ST) - {"m", "party"}
bounds = [s for _, s in segs] + [len(B)]
V = set()
for i in range(1, len(segs)):
    k = bounds[i]
    live, dead = set(), set()
    for j in range(k, len(B)):
        live |= (UE[j] - dead)
        dead |= ST[j]
    V |= live & locs & set().union(*ST[:k])
# 段里读了、段里没写的局部变量（条件赋值留下的）也进 V，保证拆开后不会读到 brain 的全局变量
for i, (_, a) in enumerate(segs):
    b = bounds[i + 1]
    rd = {nd.id for occ in per[a:b] for nd, isl, _ in occ if isl}
    V |= (rd - set().union(*ST[a:b])) & locs
assert "_ctx" not in locs, "函数里已经有叫 _ctx 的变量"
for x in ast.walk(fn):
    if isinstance(x, ast.ExceptHandler) and x.name in V:
        raise SystemExit(f"except as {x.name} 在 V 里")
    if isinstance(x, ast.NamedExpr) and x.target.id in V:
        raise SystemExit(f":= {x.target.id}")
    if isinstance(x, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name).split(".")[0] in V for a in x.names):
        raise SystemExit("import 绑定了 V 里的名字")
    if isinstance(x, (ast.FunctionDef, ast.ClassDef)) and x is not fn and x.name in V:
        raise SystemExit(f"def {x.name}")
    if isinstance(x, (ast.Global, ast.Nonlocal)):
        raise SystemExit("global / nonlocal")


def char_col(lineno, col):
    return len(L[lineno - 1].encode("utf-8")[:col].decode("utf-8"))


ins = sorted({(nd.lineno, char_col(nd.lineno, nd.col_offset)) for occ in per for nd, _, _ in occ if nd.id in V}, reverse=True)
body_start = fn.lineno          # def 的下一行（0 基下标）
body_end = last.lineno - 1      # 不含最后的 return False
seg_lines = L[body_start:body_end]
orig = list(seg_lines)
for ln, col in ins:
    k = ln - 1 - body_start
    seg_lines[k] = seg_lines[k][:col] + "_ctx." + seg_lines[k][col:]
chk = list(seg_lines)
for ln, col in ins:
    k = ln - 1 - body_start
    pos = col + 5 * sum(1 for (l2, c2) in ins if l2 == ln and c2 < col)
    assert chk[k][pos:pos + 5] == "_ctx.", (ln, col)
    chk[k] = chk[k][:pos] + chk[k][pos + 5:]
assert chk == orig

out_funcs = []
for i, (name, a) in enumerate(segs):
    b = bounds[i + 1]
    s0 = (B[a - 1].end_lineno if a > 0 else fn.lineno) - body_start
    s1 = B[b - 1].end_lineno - body_start
    part = seg_lines[s0:s1]
    fname = f"{FN}_{name}"
    head = f"    _ctx = {HOLDER} = _types.SimpleNamespace()   # 本 tick 的上下文：跨段共用的局部变量" if i == 0 else \
        f"    _ctx = {HOLDER}"
    code = (f"def {fname}(m, party):  # {FN} 第 {i + 1} 段（原语句 {a}–{b - 1}），返回 True = 接管本 tick\n"
            f"{head}\n" + "\n".join(part).rstrip() + "\n    return False\n")
    compile(code, fname, "exec")
    out_funcs.append((fname, code))
runner = (f"def {FN}(m, party):\n"
          f"    \"\"\"拆成 {len(out_funcs)} 段（{', '.join(f for f, _ in out_funcs)}），按顺序跑；本 tick 的共用变量在 {HOLDER}。\"\"\"\n"
          + "".join(f"    if {f}(m, party):\n        return True\n" for f, _ in out_funcs) + "    return False\n")
block = "\n\n".join(c for _, c in out_funcs) + "\n\n" + runner
L[fn.lineno - 1:fn.end_lineno] = block.rstrip("\n").split("\n")
if "import types as _types" not in "\n".join(L):
    for i, ln in enumerate(L):
        if ln.startswith("import threading"):
            L.insert(i + 1, "import types as _types")
            break
open(PATH, "w").write("\n".join(L))
print("V =", sorted(V))
print("segments:", [f for f, _ in out_funcs])

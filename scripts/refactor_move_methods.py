"""把 brain.py 里一个类的方法纯搬迁到领域模块（docs/bot-domain-split.md 第 6 节阶段 5：Party 类）。

用法：python scripts/refactor_move_methods.py <类名> '{"方法名": "domains/xxx/yyy.py", ...}'
- 方法体原样搬成领域模块里的顶层函数 `<类名>_<方法名>(self, ...)`（参数表不变），缩进去掉 4 格；
  函数里读到、自己没定义的 brain 全局名字改成 `_B.<名字>`（和 refactor_move_fns.py 同样的规则）。
- 类里原位置换成同名转发方法：`def m(self, *a, **k): return _DOM_x.<类名>_<方法名>(self, *a, **k)`。
- 不搬：带装饰器的（property 等）、用了 super() / __class__ / 名字改编（self.__x）的、用了 globals() / __file__ 的。
- 核对：去掉 _B. 再加回 4 格缩进后，和原方法逐字相同。
"""
import ast
import builtins
import json
import os
import re
import sys

BOT = "bot"
BRAIN = os.path.join(BOT, "brain.py")
CLS = sys.argv[1]
plan = json.loads(sys.argv[2])
src = open(BRAIN).read()
L = src.split("\n")
tree = ast.parse(src)
BUILTINS = set(dir(builtins))
cls = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == CLS]
assert len(cls) == 1
cls = cls[0]

top_names = set()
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from refactor_move_fns_lib import local_names  # noqa: E402


def char_col(lineno, col):
    return len(L[lineno - 1].encode("utf-8")[:col].decode("utf-8"))


methods = {b.name: b for b in cls.body if isinstance(b, ast.FunctionDef)}
moved, skipped, fwd = {}, {}, []
mod_parts = {}
for name, mod in plan.items():
    fn = methods.get(name)
    if fn is None:
        skipped[name] = "不存在"
        continue
    if fn.decorator_list:
        skipped[name] = "有装饰器"
        continue
    bad = None
    for x in ast.walk(fn):
        if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id in ("super", "globals", "locals", "vars"):
            bad = x.func.id + "()"
        if isinstance(x, ast.Name) and x.id in ("__class__", "__file__"):
            bad = x.id
        if isinstance(x, ast.Attribute) and x.attr.startswith("__") and not x.attr.endswith("__"):
            bad = "名字改编"
        if isinstance(x, (ast.Global, ast.Nonlocal)):
            bad = "global"
    for d in fn.args.defaults + [d for d in fn.args.kw_defaults if d]:
        if any(isinstance(x, ast.Name) and x.id not in BUILTINS for x in ast.walk(d)):
            bad = "默认参数引用 brain 名字"
    if bad:
        skipped[name] = bad
        continue
    s0 = fn.lineno - 1
    while L[s0 - 1].strip().startswith("#") and L[s0 - 1].startswith("    #"):
        s0 -= 1
    s1 = fn.end_lineno
    seg = L[s0:s1]
    loc = local_names(fn)
    ins = []
    for x in ast.walk(fn):
        if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load) and x.id not in loc and x.id not in BUILTINS:
            if x.id in top_names:
                ins.append((x.lineno, char_col(x.lineno, x.col_offset)))
            else:
                raise SystemExit(f"{name}: 名字 {x.id} 在 brain 里找不到定义（第 {x.lineno} 行）")
    seg2 = list(seg)
    for ln, col in sorted(ins, reverse=True):
        k = ln - 1 - s0
        seg2[k] = seg2[k][:col] + "_B." + seg2[k][col:]
    for i, ln in enumerate(seg2):
        assert ln == "" or ln.startswith("    "), (name, i, ln[:40])
    new = [ln[4:] for ln in seg2]
    fl = fn.lineno - 1 - s0
    assert new[fl].startswith(f"def {name}("), new[fl]
    new[fl] = new[fl].replace(f"def {name}(", f"def {CLS}_{name}(", 1)
    # 核对：改回方法名、加回缩进、去掉 _B. 后和原来逐字相同
    chk = ["    " + ln if ln else ln for ln in new]
    chk[fl] = chk[fl].replace(f"def {CLS}_{name}(", f"def {name}(", 1)
    for ln, col in sorted(ins, reverse=True):
        k = ln - 1 - s0
        pos = col + 3 * sum(1 for (l2, c2) in ins if l2 == ln and c2 < col)
        assert chk[k][pos:pos + 3] == "_B.", (name, ln)
        chk[k] = chk[k][:pos] + chk[k][pos + 3:]
    assert chk == seg, name
    ast.parse("\n".join(new))
    alias = "_DOM_" + re.sub(r"\W", "_", mod[len("domains/"):-3])
    mod_parts.setdefault(mod, []).append("\n".join(new))
    fwd.append((s0, s1, [f"    def {name}(self, *a, **k):  # 已搬到 {mod} 的 {CLS}_{name}（拆分），这里转发",
                         f"        return {alias}.{CLS}_{name}(self, *a, **k)"]))
    moved[name] = mod

for s0, s1, new in sorted(fwd, key=lambda x: -x[0]):
    L[s0:s1] = new
have = "\n".join(L)
for mod in set(moved.values()):
    alias = "_DOM_" + re.sub(r"\W", "_", mod[len("domains/"):-3])
    assert f"import {mod[:-3].replace('/', '.')} as {alias}" in have, f"brain 末尾还没导入 {mod}"
open(BRAIN, "w").write("\n".join(L))
for mod, parts in mod_parts.items():
    path = os.path.join(BOT, mod)
    open(path, "a").write("\n\n\n" + f"# ---------------- {CLS} 的方法（从 brain.{CLS} 纯搬迁，类里留同名转发）----------------\n\n\n"
                          + "\n\n\n".join(parts) + "\n")
print("搬了", moved)
print("跳过", skipped)

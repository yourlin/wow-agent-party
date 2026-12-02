"""refactor_move_fns.py / refactor_move_methods.py 共用：求一个函数里所有局部绑定的名字。"""
import ast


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

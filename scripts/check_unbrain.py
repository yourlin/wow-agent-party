"""核对 refactor_unbrain.py 的改写：每处 `_B.x` 改成的新写法，运行时取到的对象和原来的 `_B.x` 是同一个（或转发函数背后的同一个函数）。
用法（在 bot 目录）：python ../scripts/check_unbrain.py <改写前的 domains 目录副本>"""
import difflib
import glob
import os
import re
import sys

sys.path.insert(0, ".")
import brain as B  # noqa: E402

before = sys.argv[1]
src = open("brain.py").read()
fwd = dict(re.findall(r"def (\w+)\(\*a, \*\*k\):  # 已搬到 (domains/[\w/]+)\.py", src))
bad, checked = [], 0
for p in glob.glob("domains/*/*.py"):
    rel = p[:-3]
    mod = sys.modules.get(rel.replace("/", "."))
    old_p = os.path.join(before, p[len("domains/"):])
    if mod is None or not os.path.exists(old_p):
        continue
    old = open(old_p).read().split("\n")
    new = open(p).read().split("\n")
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "replace":
            continue
        for o, n in zip(old[i1:i2], new[j1:j2]):
            for nm in set(re.findall(r"_B\.([A-Za-z_]\w*)", o)) - set(re.findall(r"_B\.([A-Za-z_]\w*)", n)):
                checked += 1
                orig = getattr(B, nm)
                if nm in fwd:
                    tgt = getattr(sys.modules[fwd[nm].replace("/", ".")], nm)
                    if fwd[nm] == rel:
                        newobj = getattr(mod, nm, None)
                    else:
                        newobj = getattr(getattr(mod, "_DOM_" + fwd[nm][len("domains/"):].replace("/", "_")), nm)
                    if newobj is not tgt:
                        bad.append((p, nm, "转发"))
                elif nm in ("goto", "dist", "log"):
                    if getattr(mod._lib, nm) is not orig:
                        bad.append((p, nm, "lib"))
                elif getattr(mod, nm) is not orig:
                    bad.append((p, nm, "导入"))
print("核对的名字", checked, "不一致", bad[:10])

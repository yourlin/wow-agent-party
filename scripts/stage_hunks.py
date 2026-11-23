"""只把含指定关键词的 diff 片段放进暂存区（工作区里混着别的会话的改动时用）。
用法：python3 scripts/stage_hunks.py <文件> <关键词> [<关键词> ...]

做法：取 HEAD 版本的文件，按 `git diff -U0` 的片段（旧文件里的行号范围）只替换选中的那些，
把结果写进暂存区（git hash-object + update-index）。不依赖上下文行，相邻的别人改动不会被带进来。
"""
import re
import subprocess
import sys

path, keys = sys.argv[1], sys.argv[2:]
run = lambda *a, **k: subprocess.run(list(a), capture_output=True, text=True, check=True, **k).stdout  # noqa: E731
diff = run("git", "diff", "-U0", "HEAD", "--", path)
old = run("git", "show", f"HEAD:{path}").splitlines(keepends=True)
hunks, cur = [], None
for ln in diff.splitlines(keepends=True):
    m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@", ln)
    if m:
        s, n = int(m[1]), int(m[2]) if m[2] is not None else 1
        cur = {"start": s, "n": n, "add": [], "text": ""}
        hunks.append(cur)
    elif cur is not None and not ln.startswith(("---", "+++", "\\")):
        cur["text"] += ln
        if ln.startswith("+"):
            cur["add"].append(ln[1:])
keep = [h for h in hunks if any(k in h["text"] for k in keys)]
if not keep:
    sys.exit("没有匹配的片段")
out, pos = [], 0
for h in sorted(keep, key=lambda h: h["start"]):
    # n == 0：纯插入，插在旧文件第 start 行之后；否则替换旧文件 start..start+n-1 行
    a = h["start"] if h["n"] == 0 else h["start"] - 1
    out += old[pos:a]
    out += h["add"]
    pos = a + h["n"]
out += old[pos:]
mode = run("git", "ls-files", "-s", "--", path).split()[0] if run("git", "ls-files", "-s", "--", path) else "100644"
sha = subprocess.run(["git", "hash-object", "-w", "--stdin"], input="".join(out), capture_output=True, text=True,
                     check=True).stdout.strip()
run("git", "update-index", "--cacheinfo", f"{mode},{sha},{path}")
print(f"{path}: 暂存 {len(keep)}/{len(hunks)} 个片段")

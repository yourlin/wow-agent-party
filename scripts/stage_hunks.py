"""只把含指定关键词的 diff 片段放进暂存区（工作区里混着别的会话的改动时用）。
用法：python3 scripts/stage_hunks.py <文件> <关键词> [<关键词> ...]
"""
import subprocess
import sys

path, keys = sys.argv[1], sys.argv[2:]
diff = subprocess.run(["git", "diff", "-U0", "--", path], capture_output=True, text=True, check=True).stdout
lines = diff.splitlines(keepends=True)
head, hunks, cur = [], [], None
for ln in lines:
    if ln.startswith("@@"):
        cur = [ln]
        hunks.append(cur)
    elif cur is None:
        head.append(ln)
    else:
        cur.append(ln)
keep = [h for h in hunks if any(k in "".join(h) for k in keys)]
if not keep:
    sys.exit("没有匹配的片段")
patch = "".join(head) + "".join("".join(h) for h in keep)
subprocess.run(["git", "apply", "--cached", "--unidiff-zero", "-"], input=patch, text=True, check=True)
print(f"{path}: 暂存 {len(keep)}/{len(hunks)} 个片段")

"""施法失败分析：按真实日期切分 bot/run.log，统计今天（或最近 N 小时）的 cast failed，并打印每类失败前的日志上下文。

用法：python3 scripts/cast_fail_report.py [--hours 6] [--ctx 3]
run.log 每行只有 HH:MM:SS，这里从文件尾往前推：时间往回跳 3 小时以上就算前一天。
"""
import collections
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RX = re.compile(r"^\[(\d\d):(\d\d):(\d\d)\]\[a(\d)\] evt: cast failed: (.+?) \((?:code (\d+)|([^)]+))")
NAMES = {"1": "Linyeshone", "2": "Linyeshtwo", "3": "Linyeshthree", "4": "Linyeshfour", "5": "Linyeshfive"}


def lines_with_age():
    L = open(os.path.join(ROOT, "bot", "run.log"), errors="replace").read().splitlines()
    bj = time.gmtime(time.time() + 8 * 3600)
    sod_now = bj.tm_hour * 3600 + bj.tm_min * 60 + bj.tm_sec
    day, nxt, out = 0, None, [None] * len(L)
    for i in range(len(L) - 1, -1, -1):
        m = re.match(r"^\[(\d\d):(\d\d):(\d\d)", L[i])
        if m:
            s = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
            if nxt is not None and s > nxt + 3 * 3600:
                day += 1
            nxt = s
            out[i] = sod_now - s + day * 86400            # 距现在多少秒
    return L, out


def main():
    hours = float(sys.argv[sys.argv.index("--hours") + 1]) if "--hours" in sys.argv else 6
    nctx = int(sys.argv[sys.argv.index("--ctx") + 1]) if "--ctx" in sys.argv else 0
    L, age = lines_with_age()
    cnt, shown, seen = collections.Counter(), collections.Counter(), set()
    for i, ln in enumerate(L):
        m = RX.match(ln)
        if not m or ln in seen or age[i] is None or age[i] > hours * 3600:
            continue
        seen.add(ln)
        k = (NAMES[m[4]], m[6] or m[7], m[5])
        cnt[k] += 1
        if shown[k] < nctx:
            shown[k] += 1
            ctx = [x for x in L[max(0, i - 80):i] if f"][a{m[4]}]" in x and "cast failed" not in x][-6:]
            print("=====", k, ln[:10])
            for x in ctx:
                print("   ", x[:170])
    print(f"\n最近 {hours} 小时共 {sum(cnt.values())} 次：")
    for k, v in cnt.most_common():
        print(f"{v:5d}  {k[0]:13s} {k[1]:14s} {k[2]}")


if __name__ == "__main__":
    main()

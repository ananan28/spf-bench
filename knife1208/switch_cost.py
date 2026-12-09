"""只算时间差，不做任何页型判定：换一副浏览器（= 换一条出口）到底花多少秒。"""
import glob
import os
import re
import statistics
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"C:\Users\AQ28n\Desktop\_1208\ab"
TS = re.compile(r"\[\+\s*(\d+)s W(\d+)\]")
OPEN_RE = re.compile(r"开浏览器 sid=")

for fn in sorted(glob.glob(os.path.join(BASE, "live_*.txt"))):
    arm = os.path.basename(fn)[5:-4]
    per_lane = {}
    for line in open(fn, encoding="utf-8"):
        m = TS.search(line)
        if not m:
            continue
        t, w = int(m.group(1)), m.group(2)
        if OPEN_RE.search(line):
            per_lane.setdefault(w, []).append(t)
    # 只量「判撞页要换口」到「下一副开出来」这一段，才是不含读页的纯换口成本
    lines = [l.rstrip("\n") for l in open(fn, encoding="utf-8") if l.strip()]
    drops = []
    for i, l in enumerate(lines):
        if "重开浏览器换 sid" not in l:
            continue
        m0 = TS.search(l)
        if not m0:
            continue
        t0, w0 = int(m0.group(1)), m0.group(2)
        for nxt in lines[i + 1:]:
            m1 = TS.search(nxt)
            if m1 and m1.group(2) == w0 and OPEN_RE.search(nxt):
                drops.append(int(m1.group(1)) - t0)
                break
    gaps = sorted(drops)
    if not gaps:
        print("%s 臂：没有连续两次开浏览器，算不出间隔" % arm)
        continue
    print("%s 臂 纯换口成本（判撞页→下一副开出来）：中位 %4.1fs  P90 %5.1fs  最长 %5.1fs  样本 %d 次（总开道 %d）"
          % (arm, statistics.median(gaps), gaps[int(len(gaps) * 0.9)], gaps[-1], len(gaps),
             sum(len(v) for v in per_lane.values())))

"""等 arm U2 落盘，立刻把「本次导航增量字节」按判死/出水分开算清楚。"""
import glob
import json
import os
import statistics
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCR = r"C:\Users\AQ28n\Desktop\_1208\ab"
before = set(glob.glob(os.path.join(SCR, "navtiming_*.jsonl")))
t0 = time.time()
while time.time() - t0 < 1500:
    now = set(glob.glob(os.path.join(SCR, "navtiming_*.jsonl")))
    if now - before:
        f = sorted(now - before, key=os.path.getmtime)[-1]
        time.sleep(1.0)
        break
    time.sleep(5)
else:
    print("等超时，navtiming 没出现")
    raise SystemExit(1)

rows = [json.loads(l) for l in open(f, encoding="utf-8")]
print("文件", os.path.basename(f), "行", len(rows))
print("字段=[车道id, idx, 秒, 判死, 本次增量字节, 累计字节, 活隧道数, IP首字]")
dead = [r for r in rows if r[3]]
live = [r for r in rows if not r[3]]


def rep(lbl, v):
    if not v:
        print(lbl, "无样本")
        return
    dl = [(r[4] if isinstance(r[4], int) else -1) for r in v]
    ok = [x for x in dl if x >= 0]
    if not ok:
        print(lbl, "增量为 None，探针没读到")
        return
    print("\n== %s  n=%d" % (lbl, len(v)))
    print("   本次导航增量字节: =0 的 %d 条 (%.1f%%)  ≤2KB 的 %d 条  中位 %d B  P90 %d  最大 %d KB" % (
        sum(1 for y in ok if y == 0), 100 * sum(1 for y in ok if y == 0) / len(ok),
        sum(1 for y in ok if y <= 2048), statistics.median(ok),
        sorted(ok)[int(len(ok) * 0.9)], max(ok) // 1024))
    print("   用时秒: 中位 %.1f  活隧道中位 %s" % (
        statistics.median([r[2] for r in v]),
        statistics.median([r[6] or 0 for r in v])))


rep("判死（他说的小窗口白页）", dead)
rep("出水（页面正常进）", live)
if dead:
    print("\n判死逐条:", [[r[2], r[4], r[6], r[7]] for r in dead][:24])

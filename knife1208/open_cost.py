"""每副浏览器的下场与耗时（纯读活日志，不联网、不花钱）。

分类口径：从「开浏览器 sid=」那一行起，到该车道下一行判定/下一次开浏览器为止，
按中间出现的判死词归类，并记录这一段占用车道多少秒。
"""
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LINE = re.compile(r"^\[\+\s*([\d.]+)s W(\d+)\]\s*(.*)$")
OPEN = re.compile(r"开浏览器 sid=")
SID = re.compile(r"sid=([A-Za-z0-9]+)")


def classify(txt):
    if "判出口死口" in txt:
        return "死口(导航零提交)"
    if "出口IP=没读到" in txt:
        return "出口IP读不到"
    if "断连/证书页" in txt:
        return "断连/证书页"
    if "CF挑战页" in txt:
        return "撞CF题"
    if "限流" in txt or "黑名单" in txt:
        return "限流/黑名单"
    if "无住户" in txt or "没人" in txt:
        return "无住户地址页"
    if "卡片" in txt or "person" in txt or "入库" in txt or "✓ 完成" in txt:
        return "读到内容"
    return "其它"


def run(path, tag):
    events = []          # (t, lane, kind, text)
    for raw in open(path, encoding="utf-8", errors="replace"):
        m = LINE.match(raw.strip())
        if not m:
            continue
        t, lane, txt = float(m.group(1)), int(m.group(2)), m.group(3)
        events.append((t, lane, txt))

    per_lane = defaultdict(list)
    for t, lane, txt in events:
        per_lane[lane].append((t, txt))

    rows = []
    for lane, seq in per_lane.items():
        opens = [i for i, (_, s) in enumerate(seq) if OPEN.search(s)]
        for n, i in enumerate(opens):
            t0 = seq[i][0]
            nxt = opens[n + 1] if n + 1 < len(opens) else len(seq)
            t1 = seq[nxt - 1][0]
            body = " || ".join(s for _, s in seq[i:nxt])
            rows.append((lane, t0, round(t1 - t0, 1), classify(body)))

    agg = defaultdict(lambda: [0, 0.0])
    for _, _, dur, kind in rows:
        agg[kind][0] += 1
        agg[kind][1] += dur
    total_s = sum(v[1] for v in agg.values())
    print("== %s  副数=%d  有记录的占用秒合计=%.0f ==" % (tag, len(rows), total_s))
    print("%-18s %5s %8s %7s %7s" % ("下场", "副", "占用秒", "秒/副", "占比"))
    for k, (c, s) in sorted(agg.items(), key=lambda kv: -kv[1][1]):
        print("%-18s %5d %8.0f %7.1f %6.1f%%" % (k, c, s, s / c, 100.0 * s / total_s))
    dead = sum(agg[k][1] for k in ("死口(导航零提交)", "出口IP读不到", "断连/证书页"))
    deadc = sum(agg[k][0] for k in ("死口(导航零提交)", "出口IP读不到", "断连/证书页"))
    print(">> 死口三合计: %d 副 / %.0f 秒 = 副数 %.1f%%、车道时间 %.1f%%"
          % (deadc, dead, 100.0 * deadc / len(rows), 100.0 * dead / total_s))
    return rows, agg


if len(sys.argv) > 1:
    run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else sys.argv[1])

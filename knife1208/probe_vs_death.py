"""交叉表：探针读到出口 IP 与否  ×  这副浏览器的下场（纯离线读日志，不联网）。

如果「探针读不到 IP」的浏览器绝大多数直接死口，那就该在读不到时丢掉这条 sid，
连 Chrome 都不用开——这是白页/死口最便宜的一刀。
"""
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LINE = re.compile(r"^\[\+\s*([\d.]+)s W(\d+)\]\s*(.*)$")
OPEN = re.compile(r"开浏览器 sid=")


def outcome(seq, i, nxt):
    body = " || ".join(s for _, s in seq[i:nxt])
    if "判出口死口" in body:
        return "死口(零提交)"
    if "断连/证书页" in body:
        return "断连/证书页"
    if "出口IP=没读到" in body and "✓ 完成" not in body:
        return "开完就废"
    if "CF挑战页" in body:
        return "撞CF题"
    if "限流" in body or "黑名单" in body:
        return "限流/拉黑"
    if "✓ 完成" in body or "卡片" in body or "person" in body:
        return "读到内容"
    return "其它"


def run(path, tag):
    per_lane = defaultdict(list)
    for raw in open(path, encoding="utf-8", errors="replace"):
        m = LINE.match(raw.strip())
        if m:
            per_lane[int(m.group(2))].append((float(m.group(1)), m.group(3)))

    tab = defaultdict(lambda: defaultdict(int))
    dur = defaultdict(lambda: defaultdict(list))
    for lane, seq in per_lane.items():
        opens = [i for i, (_, s) in enumerate(seq) if OPEN.search(s)]
        for n, i in enumerate(opens):
            nxt = opens[n + 1] if n + 1 < len(opens) else len(seq)
            probe = seq[i][1]
            read = "没读到" not in probe
            oc = outcome(seq, i, nxt)
            d = seq[nxt - 1][0] - seq[i][0]
            tab["读到IP" if read else "读不到IP"][oc] += 1
            dur["读到IP" if read else "读不到IP"][oc].append(max(0.0, d))

    print("== %s ==" % tag)
    kinds = sorted({k for v in tab.values() for k in v})
    print("%-10s" % "探针", "".join("%12s" % k for k in kinds), "%10s" % "合计")
    for row in ("读不到IP", "读到IP"):
        tot = sum(tab[row].values())
        print("%-10s" % row, "".join("%7d/%4.0fs" % (tab[row][k], sum(dur[row][k]))
                                     for k in kinds), "%10d" % tot)
        if tot:
            dead = sum(tab[row][k] for k in kinds if k in ("死口(零提交)", "断连/证书页", "开完就废"))
            ds = sum(sum(dur[row][k]) for k in ("死口(零提交)", "断连/证书页", "开完就废") if k in dur[row])
            print("           死口率 %.1f%%  死口白等 %.0f 秒  平均 %.1f 秒/副"
                  % (100.0 * dead / tot, ds, ds / dead if dead else 0))
    for row in ("读不到IP", "读到IP"):
        for k in kinds:
            v = dur[row][k]
            if k in ("死口(零提交)", "断连/证书页", "开完就废") and v:
                v = sorted(v)
                print("  %s / %-12s n=%d 中位=%.1fs 最大=%.1fs" % (row, k, len(v), v[len(v) // 2], v[-1]))


for p, t in ((sys.argv[1], sys.argv[2]), (sys.argv[3], sys.argv[4])):
    run(p, t)

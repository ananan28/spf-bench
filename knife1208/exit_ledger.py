"""把每副浏览器的下场按出口网段汇总：只用自家日志，不外查、不上传任何 IP。"""
import glob, os, re, sys, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
OPEN = re.compile(r"开浏览器 sid=(\S+) 出口IP=(\S+?)(?:（探针正常）)?归属=(.*?)(?:\[自报\]|\[缓存库\]| 用时)")
FATE = re.compile(r"(第(\d+)/12次 person 撞页 ([^，]+))|入库 ")
files = sorted(glob.glob("ab/live_*.txt")) + [r"E:\2.txt"]
rows = []
for fn in files:
    lines = open(fn, encoding="utf-8", errors="replace").read().split("\n")
    cur = None
    for ln in lines:
        m = OPEN.search(ln)
        if m:
            if cur: rows.append(cur)
            ip = m.group(2)
            cur = {"file": os.path.basename(fn), "ip": ip, "p8": ip.split(".")[0] if ip[:1].isdigit() else "无",
                   "geo": m.group(3).strip(), "fate": "未收尾", "people": 0}
            continue
        if cur is None: continue
        if "入库 " in ln: cur["fate"] = "入库"; cur["people"] += 1
        elif "撞页 CF挑战页" in ln: cur["fate"] = "CF挑战页"
        elif "撞页 断连/证书页" in ln: cur["fate"] = "断连/证书"
        elif "撞页 other" in ln: cur["fate"] = "other"
        elif "非美出口放弃" in ln: cur["fate"] = "非美被闸"
        elif "没读到" in ln and "出口IP" in ln: cur["fate"] = "探针没读到"
    if cur: rows.append(cur)
print("汇总浏览器副数:", len(rows))
bad = [r for r in rows if "探针没读到" in r["geo"] or r["ip"] == "没读到" ]
print("其中 IP 没读到的:", len(bad))
agg = collections.defaultdict(lambda: [0, 0, 0, 0])  # 副数, CF, 入库副, 死口/断连
for r in rows:
    if r["p8"] == "无": continue
    a = agg[r["p8"]]
    a[0] += 1
    if r["fate"] == "CF挑战页": a[1] += 1
    if r["people"]: a[2] += 1
    if r["fate"] in ("断连/证书",): a[3] += 1
print("\n/8 段    副数   CF率    出货副   出货副占比")
tab = sorted(((p, v) for p, v in agg.items() if v[0] >= 12), key=lambda x: -x[1][0])
for p, v in tab:
    print("  %-4s %6d  %5.1f%%  %5d    %5.1f%%" % (p, v[0], 100*v[1]/v[0], v[2], 100*v[2]/v[0]))
tot = sum(v[0] for p, v in agg.items()); cft = sum(v[1] for p, v in agg.items())
pk = sum(v[2] for p, v in agg.items())
print("\n全体: %d 副  CF率 %.1f%%  出货副 %d (%.1f%%)" % (tot, 100*cft/tot, pk, 100*pk/tot))
# 归属地含"市/州"里出现云相的段：只按自家日志现象标，不外查
print("\n疑似机房相（同一 /8 内归属州横跨≥6 且副数≥20）:")
byc = collections.defaultdict(set)
for r in rows:
    if r["p8"] != "无":
        g = r["geo"].split()
        st = next((i for i, w in enumerate(g) if "州" in w or "省" in w), None)
        byc[r["p8"]].add(g[st-1] if st else r["geo"][:10])
for p, v in sorted(byc.items()):
    n = agg[p][0]
    if len(v) >= 6 and n >= 20:
        print("   %-4s 副 %-5d 跨 %d 个地名  CF率 %.1f%%  出货副 %d" % (p, n, len(v), 100*agg[p][1]/n, agg[p][2]))

"""把 E/A 两臂的 jsonl 逐条地址对齐，算「等待换来自过」的真实次数。

自过的判据必须是硬的：一次「原地等」之后、在下一次「撞页/重开」之前，读到了列表页/人页。
"""
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"C:\Users\AQ28n\Desktop\_1208\ab"


def load(arm):
    p = sorted(glob.glob(os.path.join(BASE, "run2_%s_*.jsonl" % arm)))[-1]
    return p, [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def selfpass_from_live(arm):
    """扫 live 日志：每次『原地等最多』后面，先等到『撞页』还是先等到『卡片/入库』。"""
    lp = os.path.join(BASE, "live_%s.txt" % arm)
    if not os.path.exists(lp):
        return 0, 0
    lines = [l.strip() for l in open(lp, encoding="utf-8") if l.strip()]
    waits = passed = 0
    for i, l in enumerate(lines):
        if "原地等最多" not in l:
            continue
        waits += 1
        for nxt in lines[i + 1:]:
            if "撞页" in nxt or "重开浏览器" in nxt or "预算用尽" in nxt:
                break
            if "卡片" in nxt or "入库" in nxt or "无住户" in nxt or "照收" in nxt:
                passed += 1
                break
    return waits, passed


tot = {}
for arm in ("E", "A"):
    p, recs = load(arm)
    waits, passed = selfpass_from_live(arm)
    tot[arm] = dict(
        n=len(recs),
        wall=round(sum(r["wall_s"] for r in recs), 1),
        people=sum(r["people"] or 0 for r in recs),
        phones=sum(r["phones"] or 0 for r in recs),
        opens=sum(r["opens"] or 0 for r in recs),
        reopens=sum(r["reopens_in_log"] or 0 for r in recs),
        chal=sum(r["chal_mentions"] or 0 for r in recs),
        kb=sum(r.get("traffic_kb") or 0 for r in recs),
        ok=sum(1 for r in recs if r.get("ok")),
        waits=waits, passed=passed,
        per_addr=[(r["address"].split(",")[0][:22], r["wall_s"], r["people"], r["opens"],
                   r["reopens_in_log"]) for r in sorted(recs, key=lambda x: x["i"])],
    )
    print("%s 臂文件 %s" % (arm, os.path.basename(p)))

print("\n%-26s %12s %12s %10s" % ("指标", "E(等20秒)", "A(1207出厂)", "差"))
def row(name, k, fmt="%8.1f", better_low=True):
    e, a = tot["E"][k], tot["A"][k]
    d = e - a
    print("%-26s %12s %12s %10s" % (name, fmt % e, fmt % a, ("%+.1f" % d)))

for k in ("n", "ok", "people", "phones", "opens", "reopens", "chal", "waits", "passed", "kb"):
    row({"n": "地址数", "ok": "地址成功", "people": "入库人数", "phones": "带号人数", "opens": "开浏览器副数",
         "reopens": "重开次数", "chal": "撞挑战提及", "waits": "认真等挑战次数", "passed": "等来自过次数",
         "kb": "流量KB"}[k], k, "%8d")
wallE = 1311.5
wallA = 1074.0
print("%-26s %12.1f %12.1f %+10.1f" % ("墙钟秒(并发跨度)", wallE, wallA, wallE - wallA))
print("%-26s %12.2f %12.2f %+10.2f" % ("人/分钟", tot["E"]["people"] * 60 / wallE, tot["A"]["people"] * 60 / wallA,
                                       tot["E"]["people"] * 60 / wallE - tot["A"]["people"] * 60 / wallA))
print("%-26s %12.2f %12.2f %+10.2f" % ("秒/人", wallE / tot["E"]["people"], wallA / tot["A"]["people"],
                                       wallE / tot["E"]["people"] - wallA / tot["A"]["people"]))
for arm in ("E", "A"):
    print("\n%s 臂逐条：地址 / 秒 / 人 / 开 / 重开" % arm)
    for a in tot[arm]["per_addr"]:
        print("   %-24s %7.1f  %3d  %3d  %3d" % a)

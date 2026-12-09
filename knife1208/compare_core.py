"""同一批靶子：SPF(arm U / arm V) vs 换核心(FPS / TPS) 逐地址对平。

只从原始 jsonl 现算，不信任何 summary 字段。
"""
import glob
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except BaseException:
    pass

AB = r"C:\Users\AQ28n\Desktop\_1208\ab"
T = json.load(open(os.path.join(AB, "targets.json"), encoding="utf-8"))
HEAD = re.compile(r"\[\+\s*([\d.]+)s W(\d+)\]")


def load(pattern):
    f = sorted(glob.glob(os.path.join(AB, pattern)))
    if not f:
        return None, None, 0.0
    fn = f[-1]
    rows = [json.loads(l) for l in open(fn, encoding="utf-8") if l.strip()]
    live = fn.replace("run2_", "live_").replace("core_", "livecore_").replace(".jsonl", ".txt")
    if not os.path.exists(live):
        cand = sorted(glob.glob(os.path.join(AB, os.path.basename(live))))
        live = cand[-1] if cand else None
    wall = 0.0
    if live:
        stamps = [float(m.group(1)) for m in
                  (HEAD.search(l) for l in open(live, encoding="utf-8", errors="replace")) if m]
        if stamps:
            wall = round(max(stamps) - min(stamps), 1)
    return fn, rows, wall


def pick(rows, i):
    addr = T[i][:20]
    for r in rows or []:
        if (r.get("address") or "")[:20] == addr:
            return r
    return None


arms = {}
for name, pat in (("SPF-U", "run2_U_*.jsonl"), ("SPF-V", "run2_V_*.jsonl"),
                  ("FPS", "core_fps_*.jsonl"), ("TPS", "core_core_*.jsonl")):
    fn, rows, wall = load(pat)
    arms[name] = (fn, rows, wall)

print("== 逐地址（人 / 用时秒 / 页或记录）==")
hdr = "%-4s %-34s" % ("#", "地址")
for n in arms:
    hdr += " %-20s" % n
print(hdr)
tot = {n: [0, 0.0, 0] for n in arms}
for i in range(len(T)):
    line = "%-4d %-34s" % (i + 1, T[i][:34])
    for n, (fn, rows, wall) in arms.items():
        r = pick(rows, i)
        if r is None:
            line += " %-20s" % "-"
            continue
        ppl = r.get("people")
        recs = r.get("records") if r.get("records") is not None else r.get("pages")
        cell = "%s/%ss/%s" % (ppl, r.get("wall_s"), recs)
        if r.get("error"):
            cell += "!"
        line += " %-20s" % cell[:20]
        if ppl:
            tot[n][0] += ppl
        if r.get("wall_s"):
            tot[n][1] += r["wall_s"]
        if (ppl or 0) > 0:
            tot[n][2] += 1
    print(line)

print("\n== 合计（这 8 条靶子）==")
print("%-8s %-8s %-12s %-12s %-14s %s" % ("臂", "出货址", "总人数", "车道秒合计", "秒/人", "墙钟(现算)"))
for n, (fn, rows, wall) in arms.items():
    p, s, ok = tot[n]
    print("%-8s %-8d %-12d %-12.1f %-14s %s  [%s]" % (
        n, ok, p, s, ("%.0f" % (s / p)) if p else "—", wall, os.path.basename(fn or "无")))

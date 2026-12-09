# -*- coding: utf-8 -*-
"""逐地址耗时表：读台架 jsonl，一条址一行，谁快谁慢、慢在哪一步，一眼看完。

  python peraddr1208.py                 # 自动挑最新的几臂
  python peraddr1208.py ab/run2_P_094140.jsonl ...
"""
import glob
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(HERE, "ab")


def live_counters(live_path):
    """从实时日志按地址段数落地/重开（台架只留了最后 10 行，完整口径在这）。"""
    n_land = n_to = n_renav = 0
    if not os.path.exists(live_path):
        return None
    for line in open(live_path, encoding="utf-8", errors="replace"):
        n_land += line.count("落进 真档案页") + line.count("落进 地址列表页")
        n_to += line.count("没标记消失")
        n_renav += line.count("原地重新导航")
    return n_land, n_to, n_renav


def show(path):
    recs = [json.loads(l) for l in open(path, encoding="utf-8", errors="replace") if l.strip()]
    if not recs:
        print("%s 空" % path)
        return
    summ = path + ".summary"
    tot = json.load(open(summ, encoding="utf-8")) if os.path.exists(summ) else {}
    stamp = re.search(r"_(\d{6})", os.path.basename(path)).group(1)
    live = os.path.join(AB, "live_P_%s.txt" % stamp)
    if not os.path.exists(live):
        c = sorted(glob.glob(os.path.join(AB, "live_*.txt")), key=os.path.getmtime)
        live = c[-1] if c else ""
    lc = live_counters(live)
    print("\n== %s ｜刀=%s 车道=%s 墙钟=%ss 人=%s 号=%s 活址=%s/%s 落地=%s 等超时=%s 重导航=%s" % (
        os.path.basename(path), tot.get("arm"), tot.get("lane_count"), tot.get("wall_s"),
        tot.get("people"), tot.get("phones"), tot.get("addr_ok"), tot.get("addr_count"),
        lc[0] if lc else "-", lc[1] if lc else "-", lc[2] if lc else "-"))
    print("  %-4s %-46s %7s %5s %5s %4s %4s %4s %8s  %s" % (
        "#", "地址", "秒", "人", "号", "开", "重开", "页", "KB", "备注"))
    done = 0
    for r in sorted(recs, key=lambda x: -(x.get("wall_s") or 0)):
        st = (r.get("error") or "")[:22]
        if st:
            st = "err:" + st
        print("  %-4s %-46s %7.1f %5s %5s %4s %4s %4s %8s  %s" % (
            r.get("i"), (r.get("address") or "")[:46], r.get("wall_s") or 0,
            r.get("people") or 0, r.get("phones") or 0, r.get("opens") or 0,
            r.get("reopens_in_log") or 0, r.get("pages") or 0, r.get("traffic_kb") or 0, st))
        if (r.get("people") or 0) > 0:
            done += 1
    ws = sorted(r.get("wall_s") or 0 for r in recs)
    hits = [r.get("wall_s") or 0 for r in recs if (r.get("people") or 0) > 0]
    print("  小计：出货址 %d/%d 中位 %ss 最快 %ss 最慢 %s%s" % (
        done, len(recs), "%.1f" % (ws[len(ws) // 2] if ws else 0),
        "%.1f" % (ws[0] if ws else 0), "%.1f" % (ws[-1] if ws else 0),
        "  出货址中位 %.1fs" % (sorted(hits)[len(hits) // 2]) if hits else ""))


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        args = sorted(glob.glob(os.path.join(AB, "run2_P_*.jsonl")), key=os.path.getmtime)[-4:]
    for a in args:
        show(a if os.path.isabs(a) else os.path.join(HERE, a))

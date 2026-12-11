# -*- coding: utf-8 -*-
"""刀 W 同靶配对读数：两臂读同一批靶的前 N 条，逐靶比「带号人数」做符号检验。
只输出计数与标签，绝不打印地址/姓名/号码/URL。

  python analyze_W_pair.py W4A W4B
"""
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(HERE, "ab")
URL = re.compile(r"https?://\S+")


def load(tag):
    p = os.path.join(AB, "实测_prod_%s.csv" % tag)
    per = defaultdict(lambda: [0, 0])          # 靶 -> [人数, 带号人数]
    if not os.path.exists(p):
        return per, p
    with open(p, encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            k = (row.get("地址") or row.get("查询地址") or row.get("address") or "").strip().lower()
            if not k:
                continue
            per[k][0] += 1
            if (row.get("电话") or row.get("phones") or "").strip():
                per[k][1] += 1
    return per, p


def arm_row(tag):
    for line in open(os.path.join(AB, "prod_pair.jsonl"), encoding="utf-8"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("tag") == tag:
            return r
    return {}


def main(a, b):
    pa, f1 = load(a)
    pb, f2 = load(b)
    ra, rb = arm_row(a), arm_row(b)
    keys = sorted(set(pa) | set(pb))
    win_a = win_b = tie = 0
    for k in keys:
        x, y = pa.get(k, [0, 0])[1], pb.get(k, [0, 0])[1]
        if x > y:
            win_a += 1
        elif y > x:
            win_b += 1
        else:
            tie += 1
    n = win_a + win_b
    print("靶集：%s=%d 条 / %s=%d 条（两臂有数据的靶并集 %d）" % (a, len(pa), b, len(pb), len(keys)))
    print("带号人数合计：%s=%d ｜ %s=%d" % (a, sum(v[1] for v in pa.values()),
                                             b, sum(v[1] for v in pb.values())))
    print("总行数（含无号）：%s=%d ｜ %s=%d" % (a, sum(v[0] for v in pa.values()),
                                                 b, sum(v[0] for v in pb.values())))
    print("逐靶胜负：%s 赢 %d 靶 ｜ %s 赢 %d 靶 ｜ 打平 %d 靶（有效对 %d）" % (a, win_a, b, win_b, tie, n))
    if n:
        # 双侧符号检验（正态近似，n 小时只当参考）
        import math
        z = abs(win_a - win_b) / max(1e-9, math.sqrt(n))
        p = math.erfc(z / math.sqrt(2))
        print("符号检验 z=%.2f 双侧 p=%.3f" % (z, p))
    for tag, r in ((a, ra), (b, rb)):
        if not r:
            print("%s：没找到臂记录" % tag)
            continue
        wall = float(r.get("墙钟s") or 0) / 60.0
        mb = float(r.get("流量KB") or 0) / 1024.0
        people = int(r.get("人") or 0)
        print("%s：车道=%s 靶=%s 刀=%s 人=%d 带号=%s 人/分=%.2f MB/人=%.2f 墙钟=%.0fs 状态=%s 原因=%s" % (
            tag, r.get("车道"), r.get("靶"), r.get("刀"), people, r.get("带号"),
            people / max(0.1, wall), mb / max(1, people), float(r.get("墙钟s") or 0),
            r.get("状态"), {URL.sub("<URL>", k): v for k, v in (r.get("原因") or {}).items()}))
        w = r.get("W计数")
        if w:
            st = w if isinstance(w, dict) else {}
            keep = ("真开", "留会话", "复用", "复用死窗", "会话用尽", "弃于坏页", "弃于超龄",
                    "中途弃会话", "摘池收窗", "池内在飞", "收窗失败", "err")
            print("   W 计数：%s ｜ 每会话址数=%s" % ({k: st.get(k) for k in keep}, st.get("每会话址数")))
        else:
            print("   W 计数：无（这一臂没挂 W 或没解析到）")
    print("CSV：%s ｜ %s" % (f1 if os.path.exists(f1) else "缺", f2 if os.path.exists(f2) else "缺"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

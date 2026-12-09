# -*- coding: utf-8 -*-
"""把今天所有臂的落盘数据并成一张判决表（纯离线，不开网）。"""
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
arms = []


def load(fn, name, key_fam="first_fam", key_pass="pass_s"):
    p = os.path.join(HERE, fn)
    if not os.path.exists(p):
        return
    rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    if not rows:
        return
    gate = [r for r in rows if r.get(key_fam) not in (None, "DATA")]
    ok = [r for r in rows if r.get(key_pass)]
    tk = [r for r in rows if r.get("cleared") or r.get("cleared_at")]
    ifr = [r for r in rows if (r.get("max_ifr") or 0) > 0]
    ppl = sum(int(r.get("cards") or r.get("plinks") or 0) for r in rows)
    n429 = sum(1 for r in rows if any((s == 429) for _, s in (r.get("doc") or [])))
    wall = sum(float(r.get("wall") or 0) for r in rows) / len(rows)
    arms.append([name, len(rows), len(rows) - len(gate), len(gate), len(ok), len(tk), len(ifr), n429,
                 ppl, round(wall, 0)])


load("hold_wait.jsonl", "playwright+老补丁 挂60s")
load("hold2_clean.jsonl", "干净指纹 挂110s")
load("hold3_clear.jsonl", "刀:票到手立刻重打")
load("hold3_retry.jsonl", "刀:每10s重打×9")
load("hold5_cold.jsonl", "入口:冷启深页")
load("hold5_warm.jsonl", "入口:先首页10s")
load("hold5_gref.jsonl", "入口:带Google来源")
load("hold_nd.jsonl", "nodriver 挂页")
print("%-24s %5s %5s %5s %6s %5s %6s %5s %6s %7s" % (
    "臂", "事件", "裸进", "拦门", "自过", "带票", "渲染过挂件", "429", "人链", "均墙秒"))
for a in arms:
    print("%-24s %5d %5d %5d %6d %5d %10d %5d %6d %7.0f" % tuple(a))
tot_ev = sum(a[1] for a in arms)
tot_gate = sum(a[3] for a in arms)
tot_ok = sum(a[4] for a in arms)
print("\n合计：事件 %d，撞门 %d，同出口自过 %d（%.1f%%）" % (tot_ev, tot_gate, tot_ok, 100.0 * tot_ok / max(1, tot_gate)))
for fn in ("chase.jsonl",):
    p = os.path.join(HERE, fn)
    if os.path.exists(p):
        for l in open(p, encoding="utf-8"):
            r = json.loads(l)
            print("chase: 摇%d次(%.1fs) 中第%d次 出口%s 连读%d页 人链%d 副%d" % (
                r["rolls"], r["roll_s"], r["hit"], r["ip"], len(r["chain"]), r["people"], r["browsers"]))

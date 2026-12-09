# -*- coding: utf-8 -*-
"""给本地 C40/M6/M6F 三臂造一批全新靶：排除所有 targets*.json + 当前结果表里的地址。"""
import glob
import io
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(HERE, "ab")
DB = os.path.join(AB, "ab2_P.db")
SRC = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"

used = set()
for f in glob.glob(os.path.join(AB, "targets*.json")):
    try:
        for a in json.load(io.open(f, encoding="utf-8")):
            used.add((a if isinstance(a, str) else a.get("addr", "")).strip().lower())
    except Exception as e:
        print("跳过", os.path.basename(f), e)
try:
    con = sqlite3.connect("file:" + DB.replace("\\", "/") + "?mode=ro", uri=True)
    used |= {r[0].strip().lower() for r in con.execute("select address from addresses")}
    con.close()
except Exception as e:
    print("结果表读不到，跳过:", e)

con = sqlite3.connect("file:" + SRC.replace("\\", "/") + "?mode=ro", uri=True)
rows = [r[0].strip().lower() for r in con.execute("select address from addresses")]
con.close()
free, seen = [], set()
for r in rows:
    if r and r not in used and r not in seen:
        seen.add(r)
        free.append(r)
N = 24
pick = free[:N]
if len(pick) < N:
    # 全新不够：从 targets24c 补（那批只被中途砍掉的臂浅碰过一次，三臂同池、口径不变）
    t24c = os.path.join(AB, "targets24c.json")
    old = [a.strip().lower() for a in json.load(io.open(t24c, encoding="utf-8"))
           if isinstance(a, str)]
    for r in old:
        if len(pick) >= N:
            break
        if r not in pick:
            pick.append(r)
fresh_n = len(free)
assert len(pick) == N, "总数不够 %d，只剩 %d" % (N, len(pick))
out = os.path.join(AB, "targets24d.json")
json.dump(pick, io.open(out, "w", encoding="utf-8"), ensure_ascii=False)
print("库内 %d ｜已占 %d ｜全新剩 %d ｜新池 %d 条（全新%d + 复用24c %d）-> %s" % (
    len(rows), len(used), fresh_n, len(pick), min(fresh_n, N), N - min(fresh_n, N), out))

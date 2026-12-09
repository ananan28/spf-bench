# -*- coding: utf-8 -*-
"""建一批和已排队各臂完全不重叠的新靶：从只读库里挑没打过的地址。"""
import glob
import io
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(HERE, "ab")
SRC = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
used = set()
for f in glob.glob(os.path.join(AB, "targets*.json")):
    try:
        for a in json.load(io.open(f, encoding="utf-8")):
            used.add((a if isinstance(a, str) else a.get("addr", "")).strip().lower())
    except Exception as e:
        print("跳过", f, e)
con = sqlite3.connect("file:" + SRC.replace("\\", "/") + "?mode=ro", uri=True)
rows = [r[0].strip().lower() for r in con.execute("select address from addresses")]
con.close()
free = []
seen = set()
for r in rows:
    if r and r not in used and r not in seen:
        seen.add(r)
        free.append(r)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 24
pick = free[:N]
out = os.path.join(AB, "targets24c.json")
json.dump(pick, io.open(out, "w", encoding="utf-8"), ensure_ascii=False)
print("库内地址 %d ｜ 各靶池已占 %d ｜ 还没打过的 %d ｜ 新池取 %d 条 -> %s" % (
    len(rows), len(used), len(free), len(pick), out))

"""从只读副本里挑 10 条历史失败地址（排除已用掉的 5 条），给并发阶梯用。"""
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
con = sqlite3.connect("file:C:/Users/AQ28n/AppData/Local/Temp/_ro2.db?mode=ro", uri=True)
used = set()
for fn in ("targets5.json", "targets.json", "targets2.json"):
    p = os.path.join(r"C:\Users\AQ28n\Desktop\_1208\ab", fn)
    if os.path.exists(p):
        used |= set(json.load(open(p, encoding="utf-8")))
rows = [r[0] for r in con.execute(
    "select address from addresses where status='failed' order by id").fetchall()
    if r[0] not in used and r[0]]
out = rows[:10]
p = r"C:\Users\AQ28n\Desktop\_1208\ab\targets10.json"
json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("候选失败地址 %d 条，取 %d 条写入 %s" % (len(rows), len(out), p))
print("州分布：", {})
d = {}
for a in out:
    d[a.split(",")[-2].strip()] = d.get(a.split(",")[-2].strip(), 0) + 1
print(" ", d)

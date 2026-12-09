"""把刚跑完那一臂的临时库存档并按档出 CSV（两臂都叫 A，不存档会被下一臂清掉）。

用法：python archive_run.py <标签>
"""
import os
import shutil
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"C:\Users\AQ28n\Desktop\_1208\ab"
tag = sys.argv[1] if len(sys.argv) > 1 else "run"
src = os.path.join(BASE, "ab2_A.db")
dst = os.path.join(BASE, "ab2_A_%s.db" % tag)
for ext in ("", "-wal", "-shm"):
    p = src + ext
    if os.path.exists(p):
        shutil.copy2(p, dst + ext)
con = sqlite3.connect("file:%s?mode=ro" % dst.replace("\\", "/"), uri=True)
rows = con.execute("select name, age, location, phones, emails from results order by id").fetchall()
addrs = con.execute("select status, count(*) from addresses group by status").fetchall()
con.close()
out = os.path.join(BASE, "实测_A_%s_%d人.csv" % (tag, len(rows)))
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    f.write("姓名,年龄,地区,电话,邮箱\n")
    for r in rows:
        f.write(",".join('"%s"' % str(x or "").replace('"', '""') for x in r) + "\n")
print("档 %s：结果 %d 行，带电话 %d 行，地址状态 %s → %s"
      % (tag, len(rows), sum(1 for r in rows if (r[3] or "").strip()), addrs, out))

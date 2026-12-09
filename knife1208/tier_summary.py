"""单档汇总：从库出数字——results 增量、每条用时（updated_at-开始时刻）、状态/人数分布。

用法：python tier_summary.py <档名> <开始时刻 HH:MM:SS>
"""
import sqlite3
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
tier = sys.argv[1]
t_start = datetime.strptime("2026-12-07 " + sys.argv[2], "%Y-%m-%d %H:%M:%S")
DB = r"C:\Users\AQ28n\Desktop\_1208\smoke_prod\tps_data.db"

con = sqlite3.connect(DB)
cur = con.cursor()
n = cur.execute("SELECT COUNT(*) FROM results").fetchone()[0]
tmin, tmax = cur.execute("SELECT MIN(created_at), MAX(created_at) FROM results").fetchone()
rows = cur.execute("SELECT id, status, people, updated_at FROM addresses ORDER BY id").fetchall()
con.close()

print("===== %s 档 =====" % tier)
print("results 行数: %d（%s -> %s）" % (n, tmin, tmax))
st = {}
for _, s, _, _ in rows:
    st[s] = st.get(s, 0) + 1
print("状态分布: " + " ".join("%s=%d" % (k, v) for k, v in sorted(st.items())))
print("每条用时（秒）/人数:")
for i, s, people, upd in rows:
    if s in ("done", "failed", "nodata") and upd:
        dt = datetime.strptime(upd, "%Y-%m-%d %H:%M:%S")
        secs = max(0, int((dt - t_start).total_seconds()))
        print("  addr%d %-6s %4d 秒 people=%s" % (i, s, secs, people))
    else:
        print("  addr%d %s（未终态）" % (i, s))

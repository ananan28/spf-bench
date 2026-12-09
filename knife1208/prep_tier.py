"""多并发档位准备：从生产库挑未采过的新地址进冒烟库，改并发，清 results 基线。

用法：python prep_tier.py <条数> <并发道数>
生产库只读，冒烟库才写。
"""
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PROD = r"C:\Users\AQ28n\Desktop\127\tps_data.db"
SMK = r"C:\Users\AQ28n\Desktop\_1208\smoke_prod\tps_data.db"

n_new = int(sys.argv[1])
conc = sys.argv[2]

con = sqlite3.connect(PROD)
cur = con.cursor()
rows = cur.execute(
    "SELECT id, address FROM addresses WHERE status='pending' AND address NOT IN "
    "(SELECT DISTINCT address FROM results) ORDER BY id LIMIT ?", (n_new,)).fetchall()
con.close()
if len(rows) < n_new:
    print("生产库未采过的 pending 只剩 %d 条，不够 %d" % (len(rows), n_new))
    sys.exit(1)
print("从生产库拿到 %d 条新地址" % len(rows))

con = sqlite3.connect(SMK)
cur = con.cursor()
cur.execute("DELETE FROM addresses")
cur.execute("DELETE FROM results")
cur.executemany(
    "INSERT INTO addresses (id, address, status, people, error, updated_at) "
    "VALUES (?,?, 'pending', 0, NULL, datetime('now','localtime'))", rows)
cur.execute("UPDATE settings SET value=? WHERE key='concurrency'", (conc,))
con.commit()
print("冒烟库：%d 条新地址 pending，并发=%s，results 已清 0" % (len(rows), conc))
con.close()

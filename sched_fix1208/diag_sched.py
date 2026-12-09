import sqlite3, sys, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DB = r"C:\Users\AQ28n\Desktop\_1208\smoke\tps_data.db"
c = sqlite3.connect(DB); cur = c.cursor()
print("tables:", [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")])
print("addr cols:", [r[1] for r in cur.execute("PRAGMA table_info(addresses)")])
print("total:", cur.execute("SELECT COUNT(*) FROM addresses").fetchone()[0])
for st, n in cur.execute("SELECT status, COUNT(*) FROM addresses GROUP BY status ORDER BY 2 DESC"):
    print("  status=%-8s %d" % (st, n))
print("\n-- 非终态行明细 --")
for r in cur.execute("SELECT id,status,address,updated_at FROM addresses WHERE status NOT IN ('done','failed','skipped','dup') ORDER BY updated_at"):
    print(r)
print("\n-- 最后 8 条状态写入时间 --")
for r in cur.execute("SELECT status, MAX(updated_at) mx, COUNT(*) FROM addresses GROUP BY status ORDER BY mx DESC LIMIT 8"):
    print(r)

"""把两臂的实测结果导出成他能直接打开的 CSV（人数=表行数，不虚报）。"""
import glob
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"C:\Users\AQ28n\Desktop\_1208\ab"
for arm in ("E", "A"):
    db = os.path.join(BASE, "ab2_%s.db" % arm)
    if not os.path.exists(db):
        print("%s 没有库" % arm)
        continue
    con = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True)
    rows = con.execute("select name, age, location, phones, emails from results order by id").fetchall()
    out = os.path.join(BASE, "实测_%s臂_%d人.csv" % (arm, len(rows)))
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        f.write("姓名,年龄,地区,电话,邮箱\n")
        for r in rows:
            f.write(",".join('"%s"' % str(x or "").replace('"', '""') for x in r) + "\n")
    n_phone = sum(1 for r in rows if (r[3] or "").strip())
    print("%s 臂：%d 行 → %s（带电话 %d 行）" % (arm, len(rows), out, n_phone))
    con.close()

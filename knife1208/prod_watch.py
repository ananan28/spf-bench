"""生产线冒烟监控：3 秒轮询 results 行数 + 20 条地址状态时间线。"""
import re
import sqlite3
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DB = r"C:\Users\AQ28n\Desktop\_1208\smoke_prod\tps_data.db"
tier = sys.argv[1] if len(sys.argv) > 1 else "x"
LOG = r"C:\Users\AQ28n\Desktop\_1208\smoke_prod\prod_watch_%s.out" % tier


def _ids():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    ids = [r[0] for r in cur.execute("SELECT id FROM addresses ORDER BY id")]
    con.close()
    return ids


IDS = _ids()
t0 = time.time()
lines = []
state = {i: "pending" for i in IDS}
start = {i: None for i in IDS}
results0 = None


def snap():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    rows = {r[0]: (r[1], r[2], r[3]) for r in
            cur.execute("SELECT id, status, people, updated_at FROM addresses")}
    n = cur.execute("SELECT COUNT(*) FROM results").fetchone()[0]
    con.close()
    return rows, n


while True:
    rows, n = snap()
    if results0 is None:
        results0 = n
    now = time.time()
    for i in IDS:
        st, people, upd = rows[i]
        if state[i] != st:
            dt = now - t0
            if st != "pending" and start[i] is None:
                start[i] = dt
                lines.append("t+%5.1fs addr%d %s（开始）results=%d" % (dt, i, st, n))
            else:
                lines.append("t+%5.1fs addr%d %s people=%d results=%d" % (dt, i, st, people, n))
            state[i] = st
    if all(state[i] in ("done", "failed", "nodata") for i in IDS):
        break
    if time.time() - t0 > 2700:
        lines.append("超时 45 分钟，强制退出监控")
        break
    time.sleep(3)

lines.append("===== 汇总 =====")
lines.append("results: %d -> %d（新增 %d）" % (results0, snap()[1], snap()[1] - results0))
walls = {}
for ln in lines:
    m = re.match(r"t\+(\d+\.\d+)s addr(\d+) (\w+)（开始）", ln)
    if m:
        start[int(m.group(2))] = float(m.group(1))
    m = re.match(r"t\+(\d+\.\d+)s addr(\d+) (done|failed|nodata) people=(\d+)", ln)
    if m:
        walls[int(m.group(2))] = (float(m.group(1)), int(m.group(4)))
lines.append("每条用时（开始->终态，秒）/人数:")
for i in IDS:
    if i in walls and i in start and start[i] is not None:
        e, people = walls[i]
        lines.append("  addr%d: %.0f 秒 people=%d" % (i, e - start[i], people))
    else:
        lines.append("  addr%d: 未终态" % i)

open(LOG, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))

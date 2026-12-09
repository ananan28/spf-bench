"""重跑监控：每 2 秒轮询 smoke db，记 4 条地址的状态时间线与 results 行数。"""
import sqlite3
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DB = r"C:\Users\AQ28n\Desktop\_1208\smoke\tps_data.db"
LOG = r"C:\Users\AQ28n\Desktop\_1208\smoke\run_watch.log"
IDS = (151, 152, 156, 157)
t0 = time.time()
lines = []
state = {i: "pending" for i in IDS}
start = {i: None for i in IDS}
results0 = None


def snap():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    rows = {r[0]: (r[1], r[2], r[3]) for r in
            cur.execute("SELECT id, status, people, updated_at FROM addresses WHERE id IN (%s)"
                        % ",".join("?" * len(IDS)), IDS)}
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
                start[i] = now
                lines.append("t+%5.1fs addr%d %s（开始）people=%d results=%d" % (dt, i, st, people, n))
            else:
                lines.append("t+%5.1fs addr%d %s people=%d results=%d updated=%s" % (dt, i, st, people, n, upd))
            state[i] = st
    if all(state[i] in ("done", "failed") for i in IDS):
        break
    if time.time() - t0 > 1500:
        lines.append("超时 25 分钟，强制退出监控")
        break
    time.sleep(2)

lines.append("===== 汇总 =====")
lines.append("results: %d -> %d" % (results0, snap()[1]))
for i in IDS:
    st, people, upd = snap()[0][i]
    wall = (time.time() - t0) if start[i] is None else None
    if start[i] is not None:
        # done 时刻由最后一行状态行给
        pass
    lines.append("addr%d: %s people=%d updated=%s" % (i, st, people, upd))

# 各地址用时：从开始行里解析
import re
walls = {}
for ln in lines:
    m = re.match(r"t\+(\d+\.\d)s addr(\d+) (done|failed)", ln)
    if m:
        walls[int(m.group(2))] = float(m.group(1))
for ln in lines:
    m = re.match(r"t\+(\d+\.\d)s addr(\d+) (\w+)（开始）", ln)
    if m and int(m.group(2)) in walls:
        walls[int(m.group(2))] = (walls[int(m.group(2))] - float(m.group(1)),
                                  float(m.group(1)), walls[int(m.group(2))])
lines.append("用时（开始->done，秒）:")
for i in IDS:
    if i in walls and isinstance(walls[i], tuple):
        w, s, e = walls[i]
        lines.append("  addr%d: %.0f 秒（t+%.0f -> t+%.0f）" % (i, w, s, e))

open(LOG, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))

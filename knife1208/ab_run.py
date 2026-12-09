"""真流量配对跑手：A 臂 = 1207 原样（已证明与我 import 的字节码 sha256 相同），B 臂 = 装 1208 成功率刀。

隔离：库复制到桌面 scratch，spf.DB_PATH / spf.BASE 全指向 scratch，绝不碰他真库和交付盘。
串行：一次一条地址一个车道（两臂之间不可能互相踩，也不并发争出口）。
凭据：代理串只在运行期从 scratch 库读，脚本/日志里一律不落。
"""
import json
import os
import shutil
import sqlite3
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except BaseException:
    pass

SCRATCH = r"C:\Users\AQ28n\Desktop\_1208\ab"
SRC_DB = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
MODDIR = r"C:\Users\AQ28n\Desktop\_1208\mod"

arm = (sys.argv[1] if len(sys.argv) > 1 else "B").upper()
n_addr = int(sys.argv[2]) if len(sys.argv) > 2 else 3
chal_wait = float(sys.argv[3]) if len(sys.argv) > 3 else 180.0
logname = os.path.join(SCRATCH, "run_%s_%s.jsonl" % (arm, time.strftime("%H%M%S")))

os.makedirs(SCRATCH, exist_ok=True)
db = os.path.join(SCRATCH, "ab_%s.db" % arm)
if os.path.exists(db):
    os.remove(db)
shutil.copyfile(SRC_DB, db)

sys.path.insert(0, MODDIR)
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402
import engine_spf as spf  # noqa: E402
import engine_tps182 as tps182  # noqa: E402

# connect() 读的是 engine_core.DB_PATH，四个模块各自还有一份副本 —— 必须全换，
# 否则一个字节都会写进他真库
for m in (core, spf, fps, tps182):
    m.DB_PATH = db
    if hasattr(m, "BASE"):
        m.BASE = os.path.join(SCRATCH, "base_%s" % arm)
spf.DB_PATH = db
spf.BASE = os.path.join(SCRATCH, "base_%s" % arm)
os.makedirs(spf.BASE, exist_ok=True)

if arm == "B":
    sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208")
    import succ1208
    succ1208.CHAL_WAIT_S = chal_wait
    okk = succ1208.install(spf)
else:
    okk = None

con = sqlite3.connect(db)
con.execute("delete from addresses")
con.execute("delete from results")
con.commit()
src = sqlite3.connect("file:///" + SRC_DB.replace("\\", "/") + "?mode=ro", uri=True)
rows = [r[0] for r in src.execute(
    "select address from addresses where status='failed' order by id limit ?", (n_addr,))]
src.close()
for a in rows:
    con.execute("insert into addresses(address, status) values(?, 'pending')", (a,))
con.commit()
# 窗口放屏幕外，别抢他的屏幕；真 Chrome、非无头（无头过不了挑战）
con.execute("insert or replace into settings(key,value) values('spf_hide_window','1')")
con.execute("insert or replace into settings(key,value) values('spf_headless','0')")
con.commit()
st = dict(con.execute("select key, value from settings"))
con.close()
tmpl, pw = st.get("proxy", ""), st.get("proxy_pass", "")

print("ARM=%s knife_applied=%s chal_wait=%.0f addrs=%d db=%s" % (arm, okk, chal_wait, len(rows), db))
print("TRANSIENT=%s CHAL_WAIT_S=%s" % (spf.TRANSIENT, getattr(spf, "CHAL_WAIT_S", "-")))

with open(logname, "w", encoding="utf-8") as lf:
    def emit(obj):
        lf.write(json.dumps(obj, ensure_ascii=False) + "\n")
        lf.flush()

    for i, addr in enumerate(rows):
        lines = []

        def cb(*a, **k):
            try:
                s = " ".join(str(x) for x in a if x is not None)[:400]
            except BaseException:
                return
            if pw and pw in s:
                s = s.replace(pw, "***")
            if tmpl and tmpl in s:
                s = s.replace(tmpl, "***")
            lines.append(s)

        t0 = time.time()
        try:
            summ = spf.process_address(addr, tmpl, pw, "", worker_id=1, max_pages=None,
                                       progress_cb=cb, max_attempts=int(st.get("max_attempts") or 12),
                                       solve_captcha=0, max_persons=None,
                                       keep_genders=None, inner_lanes=1)
        except BaseException as ex:
            summ = {"error": type(ex).__name__ + ":" + str(ex)[:150], "status": "crash"}
        el = round(time.time() - t0, 1)
        ok_flag = None
        if isinstance(summ, tuple):
            parts = list(summ)
            ok_flag = parts[0] if parts else None
            summ = next((p for p in parts[1:] if isinstance(p, dict)), {})
            if not isinstance(summ, dict):
                summ = {}
            if not summ and isinstance(parts[-1], dict):
                summ = parts[-1]
        elif not isinstance(summ, dict):
            summ = {}
        summ["_ok"] = ok_flag
        txt = "\n".join(lines)
        reopens = txt.count("重开浏览器")
        chal_hits = txt.count("CF挑战页")
        rec = {"arm": arm, "i": i, "address": addr, "wall_s": el,
               "status": (summ or {}).get("status"), "people": (summ or {}).get("people"),
               "phones": (summ or {}).get("phones"), "records": (summ or {}).get("records"),
               "dup": (summ or {}).get("dup"), "pages": (summ or {}).get("pages"),
               "opens": (summ or {}).get("opens"), "reads": (summ or {}).get("reads"),
               "renav": (summ or {}).get("renav"), "sids": (summ or {}).get("sids"),
               "us_skips": (summ or {}).get("us_skips"), "traffic_kb": (summ or {}).get("traffic_kb"),
               "reopens_in_log": reopens, "chal_mentions": chal_hits,
               "error": spf._safe_error((summ or {}).get("error") or "", tmpl, pw),
               "log": [l for l in lines][-14:]}
        emit(rec)
        print("[%-8s] #%d %-42s %6.1fs people=%s phones=%s opens=%s renav=%s 重开=%d 挑战提及=%d err=%s" % (
            arm, i, addr[:42], el, rec["people"], rec["phones"], rec["opens"], rec["renav"],
            reopens, chal_hits, (rec["error"] or "")[:40]))
        if pw:
            for j, l in enumerate(lines):
                if pw in l:
                    lines[j] = l.replace(pw, "***")

print("LOG", logname)
try:
    con = sqlite3.connect(db)
    print("DB results rows =", con.execute("select count(*) from results").fetchone()[0],
          " addresses =", list(con.execute("select status, count(*) from addresses group by status")))
    con.close()
except BaseException as ex:
    print("db readback fail", ex)

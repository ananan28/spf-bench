"""同靶换核心：SPF 这条地址 12 次耗尽判 failed 时，别的站点能不能出货。

用法: python ab_core.py <fps|core> <targets.json> <lanes>
靶子与 arm U/V 完全同一批，好直接对平。
"""
import json
import os
import shutil
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except BaseException:
    pass

SCRATCH = r"C:\Users\AQ28n\Desktop\_1208\ab"
SRC_DB = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
MODDIR = r"C:\Users\AQ28n\Desktop\_1208\mod"

core_name = (sys.argv[1] if len(sys.argv) > 1 else "fps").lower()
tgt_file = sys.argv[2] if len(sys.argv) > 2 else os.path.join(SCRATCH, "targets.json")
lanes = int(sys.argv[3]) if len(sys.argv) > 3 else 4

sys.path.insert(0, MODDIR)
sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208")
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402

mod = fps if core_name == "fps" else core
db = os.path.join(SCRATCH, "core_%s.db" % core_name)
if os.path.exists(db):
    os.remove(db)
shutil.copyfile(SRC_DB, db)
BASE = os.path.join(SCRATCH, "corebase_%s" % core_name)
os.makedirs(BASE, exist_ok=True)
for m in (core, fps):
    m.DB_PATH = db
    if hasattr(m, "BASE"):
        m.BASE = BASE

# 库路径不在各核心自己的 DB_PATH 上：engine_fps 的 connect 是 engine_tps182 借来的，
# 真正生效的是 engine_tps182.DB_PATH。直接把 connect.__globals__ 里那个名字改掉，
# 并在开跑前用 connect() 数一遍地址条数，改错了一律不跑。
def set_db(m, path):
    m.DB_PATH = path
    home = getattr(getattr(m, "connect", None), "__globals__", None)
    if isinstance(home, dict):
        home["DB_PATH"] = path
        return home.get("__name__", "?")
    return None


seam_owner = set_db(mod, db)
_seam = [seam_owner]
print("SEAM %s.DB_PATH -> %s" % (seam_owner, os.path.basename(db)), flush=True)

addrs = json.load(open(tgt_file, encoding="utf-8"))
con = sqlite3.connect(db)
con.execute("delete from addresses")
con.execute("delete from results")
con.commit()
for a in addrs:
    con.execute("insert into addresses(address, status) values(?, 'pending')", (a,))
con.execute("insert or replace into settings(key,value) values('fps_hide_window','1')")
con.execute("insert or replace into settings(key,value) values('spf_hide_window','1')")
con.commit()
st = dict(con.execute("select key, value from settings"))
con.close()
try:
    _c = mod.connect()
    _n = _c.execute("select count(*) from addresses").fetchone()[0]
    _c.close()
except BaseException as _ex:
    _n = -1
    print("!! 预检 connect 失败: %s:%s" % (type(_ex).__name__, str(_ex)[:120]), flush=True)
if _n != len(addrs):
    print("!! 预检不过：connect() 读到 %s 条地址（应为 %d）——没接到副本库，停。" % (_n, len(addrs)), flush=True)
    sys.exit(2)
print("PREFLIGHT ok connect() 读到 %d 条地址 via %s" % (_n, seam_owner), flush=True)
tmpl, pw = st.get("proxy", ""), st.get("proxy_pass", "")
max_attempts = int(st.get("max_attempts") or 12)


def scrub(s):
    if pw:
        s = s.replace(pw, "***")
    if tmpl:
        s = s.replace(tmpl.split("://", 1)[-1].split("@")[-1], "***host***")
    return s


lock = threading.Lock()
logname = os.path.join(SCRATCH, "core_%s_%s.jsonl" % (core_name, time.strftime("%H%M%S")))
livename = os.path.join(SCRATCH, "livecore_%s_%s.txt" % (core_name, os.path.basename(logname).split("_")[-1][:6]))
lf = open(logname, "w", encoding="utf-8")
vf = open(livename, "w", encoding="utf-8")
t_start = time.time()
def host_of(m):
    import re as _re
    hits = set()
    for k, v in vars(m).items():
        if isinstance(v, str) and "http" in v:
            hits.update(_re.findall(r"https?://([^/\"' ]+)", v))
        elif isinstance(v, (list, tuple)):
            for it in v:
                if isinstance(it, str):
                    hits.update(_re.findall(r"https?://([^/\"' ]+)", it))
    return ",".join(sorted(hits)[:4]) or "?"


print("CORE=%s lanes=%d addrs=%d hide=1 headless=%s" % (core_name, lanes, len(addrs), getattr(fps, "HEADLESS", "?")))
print("SELFPROOF db=%s base=%s tmpl_set=%s attempts=%d hosts=%s seam=%s" % (
    os.path.basename(mod.DB_PATH), os.path.basename(str(getattr(mod, "BASE", "-"))),
    bool(tmpl), max_attempts, host_of(mod), _seam or "NONE"), flush=True)
if not _seam:
    print("!! 接缝没挂上：核心里没有 sqlite3 这个名字，本次跑会写到拼装路径，停。", flush=True)
    sys.exit(2)


def one(idx, addr):
    lines = []
    wid = idx + 1

    def cb(*a, **k):
        try:
            s = " ".join(str(x) for x in a if x is not None)[:300]
        except BaseException:
            return
        s = scrub(s)
        with lock:
            vf.write("[+%5.0fs W%d] %s\n" % (time.time() - t_start, wid, s))
            vf.flush()
        lines.append(s)

    t0 = time.time()
    kw = {"worker_id": wid, "max_pages": None, "progress_cb": cb, "max_attempts": max_attempts}
    if core_name == "fps":
        kw.update(solve_captcha=0, max_persons=None, keep_genders=None)
    else:
        kw.update(male_only=False, keep_genders=None)
    try:
        summ = mod.process_address(addr, tmpl, pw, "", **kw)
    except BaseException as ex:
        summ = (False, {"error": "%s:%s" % (type(ex).__name__, str(ex)[:150])})
    el = round(time.time() - t0, 1)
    ok_flag, d = None, {}
    if isinstance(summ, tuple):
        parts = list(summ)
        ok_flag = parts[0] if parts else None
        d = next((p for p in parts if isinstance(p, dict)), {})
    elif isinstance(summ, dict):
        d = summ
    rec = {"core": core_name, "i": idx, "address": addr, "wall_s": el, "ok": ok_flag, "keys": sorted(d.keys()),
           "people": d.get("people"), "phones": d.get("phones"), "records": d.get("records"),
           "pages": d.get("pages"), "reads": d.get("reads"), "error": scrub(str(d.get("error") or ""))[:200],
           "log": lines[-8:]}
    with lock:
        lf.write(json.dumps(rec, ensure_ascii=False) + "\n")
        lf.flush()
    print("[%-4s #%02d] %-40s %6.1fs 人=%-3s 号=%-3s 页=%-3s err=%s" % (
        core_name, idx, addr[:40], el, rec["people"], rec["phones"], rec["pages"], rec["error"][:40]))
    return rec


with ThreadPoolExecutor(max_workers=lanes) as ex:
    recs = list(ex.map(lambda p: one(*p), enumerate(addrs)))
wall = round(time.time() - t_start, 1)
lf.close()
vf.close()
people = sum(r["people"] or 0 for r in recs)
phones = sum(r["phones"] or 0 for r in recs)
try:
    con = sqlite3.connect(db)
    nres = con.execute("select count(*) from results").fetchone()[0]
    con.close()
except BaseException:
    nres = -1
tot = {"core": core_name, "lane_count": lanes, "addr_count": len(recs), "wall_s": wall,
       "addr_ok": sum(1 for r in recs if (r["people"] or 0) > 0), "people": people,
       "phones": phones, "db_result_rows": nres,
       "people_per_min": round(people / (wall / 60.0), 2) if wall else 0,
       "keys_seen": sorted({k for r in recs for k in (r["keys"] or [])})}
with open(logname + ".summary", "w", encoding="utf-8") as f:
    json.dump(tot, f, ensure_ascii=False, indent=1)
print("SUMMARY", json.dumps(tot, ensure_ascii=False))
print("LOG", logname)

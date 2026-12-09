"""真流量配对跑手 v2：并发放外层（线程），inner_lanes=1，两臂同靶同参数同车道数。

用法: python ab_run2.py <A|B> <targets.json> <lanes> <chal_wait>
靶子来自同一个 targets.json —— 保证两臂打的是完全相同的地址。
"""
import json
import hashlib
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

SCRATCH = os.environ.get("SCRATCH", r"C:\Users\AQ28n\Desktop\_1208\ab")
SRC_DB = os.environ.get("SRC_DB", r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db")
BASEMODDIR = os.environ.get("BASEMODDIR", r"C:\Users\AQ28n\Desktop\_1208\mod")
MODDIR = os.environ.get("MODDIR") or BASEMODDIR

arm = (sys.argv[1] if len(sys.argv) > 1 else "B").upper()
tgt_file = sys.argv[2] if len(sys.argv) > 2 else os.path.join(SCRATCH, "targets.json")
lanes = int(sys.argv[3]) if len(sys.argv) > 3 else 5
chal_wait = float(sys.argv[4]) if len(sys.argv) > 4 else 165.0

os.makedirs(SCRATCH, exist_ok=True)
addrs = json.load(open(tgt_file, encoding="utf-8"))
db = os.path.join(SCRATCH, "ab2_%s.db" % arm)
if os.path.exists(db):
    os.remove(db)
shutil.copyfile(SRC_DB, db)

sys.path.insert(0, BASEMODDIR)
sys.path.insert(0, MODDIR)
sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208")
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402
import engine_spf as spf  # noqa: E402
import engine_tps182 as tps182  # noqa: E402


def _sha(p):
    try:
        return hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
    except OSError:
        return "读不到"


PROV = {m.__name__: (getattr(m, "__file__", "?"), _sha(getattr(m, "__file__", "") or ""))
        for m in (core, fps, spf, tps182)}
print("引擎装载自:", json.dumps(PROV, ensure_ascii=False), flush=True)

BASE = os.path.join(SCRATCH, "base2_%s" % arm)
for m in (core, spf, fps, tps182):
    m.DB_PATH = db
    if hasattr(m, "BASE"):
        m.BASE = BASE
spf.BASE = BASE
os.makedirs(BASE, exist_ok=True)

knife = None
nav_new = None
NAV_DEFAULT = float(getattr(spf, "NAV_STOP_S", 0.0))
if arm in ("B", "C", "E"):
    import succ1208
    succ1208.CHAL_WAIT_S = chal_wait
    succ1208.CHAL_TOTAL_S = chal_wait + 60.0
    knife = succ1208.install(spf)
if arm in ("C", "D"):
    sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208")
    import succ1208 as _k
    nav_new = float(os.environ.get("NAV_NEW", "30"))
    _k.install_nav(spf, nav_new)

NAVTIMING = []
if arm in ("T", "R"):
    _orig_nr = spf.Lane._nav_race

    async def _timed_nr(self, target):
        t0 = time.time()
        hung = await _orig_nr(self, target)
        dt = round(time.time() - t0, 1)
        rl = getattr(self, "relay", None)
        bt = getattr(rl, "bytes_transferred", None)
        live = None
        try:
            live = len(getattr(rl, "_live_socks") or [])
        except BaseException:
            pass
        row = [self.idx, dt, bool(hung), bt, live]
        if arm == "R":
            row += [len(getattr(self, "upstream") or ""), (getattr(self, "ip") or "")[:1]]
        NAVTIMING.append(row)
        return hung

    spf.Lane._nav_race = _timed_nr

if arm in ("U", "V"):
    import probe_nav
    NAVTIMING = probe_nav.install(spf)
if arm == "V":
    fps.BLOCK_URL_PATTERNS = ()

# arm P = 挂外部刀（knife_1208.py 的 install），别的窗口给的补丁形状填那里，不改生产代码也不改台架。
# arm W = 同一把刀 + person 重试上限刀 + MAXA 覆盖每条地址的尝试配额（生产代码仍未动，只在这个进程里换方法对象）。
PATCH_NOTE = []
if arm in ("P", "W"):
    import importlib
    pm = importlib.import_module(os.environ.get("PATCH_MOD", "knife_1208"))
    PATCH_NOTE = pm.install(spf, core, fps, tps182) or []
    print("PATCH 装载自证:", json.dumps(PATCH_NOTE, ensure_ascii=False), flush=True)
    if not PATCH_NOTE:
        print("!! knife_1208.install 没报任何改动，这臂等于空跑，停。", flush=True)
        sys.exit(2)

# arm X = 出厂原样复跑（只挂秒表），用来抵消时段漂移；arm Y = person 页重试上限压到 PERSON_CAP。
PERSON_CAP = int(os.environ.get("PERSON_CAP", "3"))
CAPSTAT = {"person": 0, "capped": 0, "over_cap": 0, "listing": 0, "nopt": 0}
if arm in ("X", "Y"):
    import probe_nav
    NAVTIMING = probe_nav.install(spf)
if arm in ("Y", "W"):
    import inspect
    _of = spf.Lane.fetch
    _is_async = inspect.iscoroutinefunction(_of)
    _sig = list(inspect.signature(_of).parameters)

    def _kind_of(args, kwargs):
        if "kind" in kwargs:
            return kwargs["kind"]
        i = _sig.index("kind") - 1 if "kind" in _sig else -1
        return args[i] if 0 <= i < len(args) else None

    def _swap(self, new):
        o = getattr(self, "opt", None)
        if isinstance(o, dict) and "max_attempts" in o:
            old = o["max_attempts"]
            o["max_attempts"] = new
            return old
        CAPSTAT["nopt"] += 1
        return None

    if _is_async:
        async def _cap_fetch(self, *a, **k):
            if _kind_of(a, k) == "person":
                CAPSTAT["person"] += 1
                old = _swap(self, PERSON_CAP)
                try:
                    return await _of(self, *a, **k)
                finally:
                    if old is not None:
                        _swap(self, old)
            else:
                CAPSTAT["listing"] += 1
            return await _of(self, *a, **k)
    else:
        def _cap_fetch(self, *a, **k):
            if _kind_of(a, k) == "person":
                CAPSTAT["person"] += 1
                old = _swap(self, PERSON_CAP)
                try:
                    return _of(self, *a, **k)
                finally:
                    if old is not None:
                        _swap(self, old)
            else:
                CAPSTAT["listing"] += 1
            return _of(self, *a, **k)

    spf.Lane.fetch = _cap_fetch
    print("ARM %s 装刀：person 上限=%d（listing 不动）异步=%s 签名=%s"
          % (arm, PERSON_CAP, _is_async, _sig[:4]))

con = sqlite3.connect(db)
con.execute("delete from addresses")
con.execute("delete from results")
con.commit()
for a in addrs:
    con.execute("insert into addresses(address, status) values(?, 'pending')", (a,))
HIDEWIN = "0" if (os.environ.get("SHOWWIN") or "").strip() in ("1", "true", "yes") else "1"
con.execute("insert or replace into settings(key,value) values('spf_hide_window',?)", (HIDEWIN,))
con.execute("insert or replace into settings(key,value) values('spf_headless','0')")
con.commit()
st = dict(con.execute("select key, value from settings"))
con.close()
tmpl, pw = st.get("proxy", ""), st.get("proxy_pass", "")
max_attempts = int(os.environ.get("MAXA") or st.get("max_attempts") or 12)

print("ARM=%s knife=%s nav_stop=%s->%s chal_wait=%.0f lanes=%d addrs=%d TRANSIENT=%s" %
      (arm, knife, NAV_DEFAULT, nav_new, chal_wait, lanes, len(addrs), spf.TRANSIENT))

lock = threading.Lock()
logname = os.path.join(SCRATCH, "run2_%s_%s.jsonl" % (arm, time.strftime("%H%M%S")))
livename = os.path.join(SCRATCH, "live_%s_%s.txt" % (arm, os.path.basename(logname).split("_")[-1][:6]))
lf = open(logname, "w", encoding="utf-8")
vf = open(livename, "w", encoding="utf-8")
t_start = time.time()


def scrub(s):
    if pw:
        s = s.replace(pw, "***")
    if tmpl:
        s = s.replace(tmpl.split("://", 1)[-1].split("@")[-1], "***host***")
    return s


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
        if "sid=" in s or "入口" in s or "出口" in s or "挑战" in s or "撞页" in s or "重开" in s:
            with lock:
                lines.append(s)

    t0 = time.time()
    try:
        summ = spf.process_address(addr, tmpl, pw, "", worker_id=wid, max_pages=None,
                                   progress_cb=cb, max_attempts=max_attempts,
                                   solve_captcha=0, max_persons=None, keep_genders=None,
                                   inner_lanes=1)
    except BaseException as ex:
        summ = {"error": "%s:%s" % (type(ex).__name__, str(ex)[:150]), "status": "crash"}
    el = round(time.time() - t0, 1)
    ok_flag, d = None, {}
    if isinstance(summ, tuple):
        parts = list(summ)
        ok_flag = parts[0] if parts else None
        d = next((p for p in parts if isinstance(p, dict)), {})
    elif isinstance(summ, dict):
        d = summ
    txt = "\n".join(lines)
    rec = {"arm": arm, "i": idx, "address": addr, "wall_s": el, "ok": ok_flag,
           "people": d.get("people"), "phones": d.get("phones"), "records": d.get("records"),
           "dup": d.get("dup"), "pages": d.get("pages"), "opens": d.get("opens"),
           "reads": d.get("reads"), "renav": d.get("renav"), "sids": d.get("sids"),
           "us_skips": d.get("us_skips"), "traffic_kb": d.get("traffic_kb"),
           "skipped_age": d.get("skipped_age"), "skipped_female": d.get("skipped_female"),
           "skipped_deceased": d.get("skipped_deceased"),
           "reopens_in_log": txt.count("重开浏览器"), "chal_mentions": txt.count("CF挑战页"),
           "chal_waits": txt.count("原地等最多"), "chal_budget_out": txt.count("等待预算用尽"),
           "rate_mentions": txt.count("限流") + txt.count("黑名单"),
           "error": scrub(str(d.get("error") or ""))[:160], "log": lines[-10:]}
    with lock:
        lf.write(json.dumps(rec, ensure_ascii=False) + "\n")
        lf.flush()
    print("[%-1s #%02d] %-40s %6.1fs 人=%-3s 号=%-3s 开=%-2s 重开=%-2s 撞页=%-2s 限黑=%d err=%s" % (
        arm, idx, addr[:40], el, rec["people"], rec["phones"], rec["opens"],
        rec["reopens_in_log"], rec["chal_mentions"], rec["rate_mentions"], rec["error"][:34]))
    return rec


with ThreadPoolExecutor(max_workers=lanes) as ex:
    recs = list(ex.map(lambda p: one(*p), enumerate(addrs)))

wall = round(time.time() - t_start, 1)
lf.close()
vf.close()
people = sum(r["people"] or 0 for r in recs)
phones = sum(r["phones"] or 0 for r in recs)
okn = sum(1 for r in recs if (r["people"] or 0) > 0)
try:
    con = sqlite3.connect(db)
    nres = con.execute("select count(*) from results").fetchone()[0]
    dist = list(con.execute("select status, count(*) from addresses group by status"))
    con.close()
except BaseException:
    nres, dist = -1, []
tot = {"arm": arm, "lane_count": lanes, "addr_count": len(recs), "wall_s": wall,
       "addr_ok": okn, "people": people, "phones": phones, "db_result_rows": nres,
       "addr_status_dist": dist,
       "sum_opens": sum(r["opens"] or 0 for r in recs),
       "sum_reopens_log": sum(r["reopens_in_log"] for r in recs),
       "sum_chal_mentions": sum(r["chal_mentions"] for r in recs),
       "traffic_kb": sum(r["traffic_kb"] or 0 for r in recs), "patch": PATCH_NOTE}
tot["people_per_min"] = round(people / (wall / 60.0), 2) if wall else 0
tot["sec_per_person"] = round(wall / people, 2) if people else None
if arm in ("T", "R", "U", "V", "X", "Y"):
    with open(os.path.join(SCRATCH, "navtiming_%s.jsonl" % os.path.basename(logname).split("_")[-1][:6]),
              "w", encoding="utf-8") as f:
        for row in NAVTIMING:
            f.write(json.dumps(row) + "\n")
    tot["nav_race_n"] = len(NAVTIMING)
    tot["nav_race_hung"] = sum(1 for r in NAVTIMING if (r[3] if arm in ("U", "V", "X", "Y") else r[2]))
    _zr = [r[4] for r in NAVTIMING if r[3] and isinstance(r[4], int)]
    if arm in ("U", "V", "X", "Y"):
        tot["dead_zero_bytes"] = sum(1 for y in _zr if y == 0)
        tot["dead_le_2k"] = sum(1 for y in _zr if y <= 2048)
        tot["dead_n"] = len(_zr)
if arm == "Y" or arm == "W":
    import re as _re
    _pk = [int(m.group(1)) for m in
           (_re.search(r"第(\d+)/\d+次 person", l) for l in open(livename, encoding="utf-8", errors="replace")) if m]
    tot["cap_person_calls"] = CAPSTAT["person"]
    tot["cap_listing_calls"] = CAPSTAT["listing"]
    tot["cap_nopt"] = CAPSTAT["nopt"]
    tot["cap_person_lines"] = len(_pk)
    tot["cap_person_max_k"] = max(_pk) if _pk else 0
    tot["cap_selfproof"] = ("PASS 无一次 person 尝试序号>%d" % PERSON_CAP) if (not _pk or max(_pk) <= PERSON_CAP) \
        else ("FAIL 仍出现第%d次 person" % max(_pk))
    print("SELFPROOF", json.dumps({k: tot[k] for k in
          ("cap_person_calls", "cap_listing_calls", "cap_nopt", "cap_person_lines", "cap_person_max_k", "cap_selfproof")},
          ensure_ascii=False))
with open(logname + ".summary", "w", encoding="utf-8") as f:
    json.dump(tot, f, ensure_ascii=False, indent=1)
print("SUMMARY", json.dumps(tot, ensure_ascii=False))
print("LOG", logname)

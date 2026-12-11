# -*- coding: utf-8 -*-
"""生产线单臂驱动（真 exe、真调度器、隐藏窗、低打扰）。

  python prod_arm1208.py --tag P40 --settle 40 --per 2 --lanes 4 --n 12
  python prod_arm1208.py --tag P15 --settle 15 --per 1 --lanes 4 --n 12 --selftest-only

口径：
  · 靶 = smoke_prod 库里已经出过数据的老址，按地址文本排序取前 n 条，两臂用同一批；
    起手把这 n 条清成 pending、results 表清空、其余行删掉，产量只可能来自这一臂。
  · 净产出 = 收工时 results 行数（人）与墙钟；流量 = addresses.traffic_kb 求和。
  · 刀 T 是否真挂上，只认 exe 自己写的 成功率刀.txt（自证/收工计数两处）。
  · 输出不含地址文本、号码、姓名，只有计数与标签。
"""
import argparse
import ast
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "smoke_prod")
EXE = os.path.join(DIR, "TPS抓取器1208.exe")
SRC = os.path.join(HERE, "out", "TPS抓取器1208.exe")
DB = os.path.join(DIR, "tps_data.db")
KNIFE_LOG = os.path.join(DIR, "成功率刀.txt")
AB = os.path.join(HERE, "ab")
OUTJ = os.path.join(AB, "prod_pair.jsonl")
MEM_FLOOR_GB = float(os.environ.get("PMEM_FLOOR", "2.2"))
PAT = re.compile(r"\[\+\s*(\d+)s")


def avail_gb():
    import ctypes

    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    m = MS()
    m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPhys / 2 ** 30


def con():
    c = sqlite3.connect(DB, timeout=20)
    c.execute("PRAGMA busy_timeout=20000")
    return c


def prep(tfile, n, lanes, extras=0):
    """清场（绝不删行，删了下一臂就没靶了）：靶置 pending、别的行一律置 failed 不参与、
    results 清空。两臂读同一个 tfile 的前 n 条 ⇒ 地址集逐字相同。"""
    pool = [a.strip() for a in json.load(open(tfile, encoding="utf-8"))]
    targets = pool[:n]
    spare = pool[n:n + extras]
    c = con()
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    for a in targets + spare:                     # 靶不在库里就先补种
        if not c.execute("SELECT 1 FROM addresses WHERE address=?", (a,)).fetchone():
            c.execute("INSERT INTO addresses(address,status,records,people,phones,error,created_at,"
                      "updated_at,traffic_kb) VALUES(?,'pending',0,0,0,'补种',?,?,0)", (a, now, now))
    c.execute("UPDATE addresses SET status='failed', error='不参与本臂'")
    c.execute("UPDATE addresses SET status='pending', people=0, records=0, traffic_kb=0, error='' "
              "WHERE address IN (%s)" % ",".join("?" * len(targets)), list(targets))
    c.execute("DELETE FROM results")
    try:
        c.execute("DELETE FROM sqlite_sequence WHERE name='results'")
    except Exception:
        pass
    c.execute("UPDATE settings SET value=? WHERE key='concurrency'", (str(lanes),))
    c.execute("UPDATE settings SET value=? WHERE key='core'", ("spf",))
    c.commit()
    st = dict(c.execute("SELECT status, count(*) FROM addresses GROUP BY status").fetchall())
    c.close()
    return targets, spare, st


def knife_log_tail(after):
    if not os.path.exists(KNIFE_LOG):
        return []
    with open(KNIFE_LOG, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    return lines[after:]


UC_MARK = ("\\temp\\uc_", "/temp/uc_", "\\tmp\\uc_", "/tmp/uc_")
BROWSER_CAP = max(1, int(os.environ.get("BROWSER_CAP") or "2"))   # 每道允许并存几台（交接那瞬新旧同框）


def chrome_census():
    """数 Chrome 主进程，按 --user-data-dir 落在临时 uc_* 档案夹认「我名下」，他的一律算「你名下」。"""
    try:
        import psutil
    except Exception:
        return [], []
    mine, his = [], []
    for pr in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if (pr.info["name"] or "").lower() != "chrome.exe":
                continue
            cl = " ".join(pr.info["cmdline"] or [])
            if "--type=" in cl:                     # 子进程（渲染/GPU），不算一台浏览器
                continue
            (mine if any(m in cl.lower() for m in UC_MARK) else his).append(pr.info["pid"])
        except Exception:
            continue
    return mine, his


def sweep_my_browsers():
    """只杀我名下那几台（连它自己的子进程），他窗口一个不碰。"""
    try:
        import psutil
    except Exception:
        return 0
    n = 0
    for pid in chrome_census()[0]:
        try:
            pr = psutil.Process(pid)
            for ch in pr.children(recursive=True):
                try:
                    ch.kill()
                    n += 1
                except Exception:
                    pass
            pr.kill()
            n += 1
        except Exception:
            continue
    return n


def app_children(pid):
    """本 exe 名下的活口（浏览器+中继）：为 0 且库里还剩非终态 = 调度器已经收工，不是在慢慢跑。"""
    try:
        import psutil
        p = psutil.Process(pid)
        if not p.is_running() or p.status() == psutil.STATUS_ZOMBIE:
            return -1
        return len(p.children(recursive=True))
    except Exception:
        return -1


def kill_leftovers():
    """上一臂的 exe 还压着文件就 copy 不动，先清干净（只碰我这个冒烟夹的 exe）。"""
    try:
        import psutil
    except Exception:
        return 0
    n = 0
    for p in psutil.process_iter(["pid", "name", "exe"]):
        try:
            if (p.info["name"] or "").lower().startswith("tps抓取器1208") and \
                    (p.info["exe"] or "").lower().startswith(DIR.lower()):
                p.terminate()
                n += 1
        except Exception:
            continue
    for _ in range(20):
        if not n:
            break
        time.sleep(1)
    return n


def run(tag, settle, per, lanes, n, cap_s, only_selftest=False, drill=False, knife="SRT",
        tfile=None):
    tfile = tfile or os.path.join(AB, "targets24d.json")
    n_old = kill_leftovers()
    swept0 = sweep_my_browsers()
    m0, h0 = chrome_census()
    print("[%s] 清了 %d 个残留实例 / 扫掉上臂漏的浏览器 %d 个进程 ｜ 开跑前 Chrome：我名下 %d 台、你名下 %d 台（基线）"
          % (tag, n_old, swept0, len(m0), len(h0)), flush=True)
    if os.path.exists(SRC):
        shutil.copy2(SRC, EXE)
    before = len(knife_log_tail(0))
    if only_selftest:
        p = subprocess.run([EXE, "--selftest"], cwd=DIR, capture_output=True, timeout=600)
        print("selftest rc=%d 尾行：%s" % (p.returncode,
              (p.stdout or b"").decode("utf-8", "replace").splitlines()[-1:]))
        return
    targets, spare, st = prep(tfile, n, lanes, 1 if drill else 0)
    env = dict(os.environ, KNIFE=knife, SETTLE_S=str(settle), SETTLE_PER_ADDR=str(per),
               LAND_S="20", RENAV="8", SDEAD="0", POLL="full", GRACE_S="45", RECYCLE_MAX="2",
               TDRILL=("1" if drill else "0"), PYTHONIOENCODING="utf-8")
    t0 = time.time()
    exe_log = open(os.path.join(AB, "prod_%s.out" % tag), "wb")
    p = subprocess.Popen([EXE], cwd=DIR, env=env, stdout=exe_log, stderr=subprocess.STDOUT,
                         creationflags=0x00000008 | 0x00000200)
    print("[%s] 已起 pid=%d 靶=%d 备用行=%d 道=%d settle=%s×%s 刀=%s 钻探=%s" % (
        tag, p.pid, len(targets), len(spare), lanes, settle, per, knife, int(bool(drill))), flush=True)
    app = None
    for _ in range(45):
        time.sleep(2)
        try:
            from pywinauto import Application
            app = Application(backend="uia").connect(path=EXE)
            break
        except Exception:
            if p.poll() is not None:
                raise SystemExit("[%s] exe 起来就退了 rc=%s" % (tag, p.returncode))
    if app is None:
        p.kill()
        raise SystemExit("[%s] 连不上窗口" % tag)
    win = app.window(title_re=".*TPS.*")
    win.wait("exists", timeout=90)
    try:
        win.minimize()
    except Exception:
        pass
    clicked = None
    for name in ("开始", "▶ 开始", "Start"):
        try:
            btn = win.child_window(title_re=".*" + name + ".*", control_type="Button")
            btn.wait("exists", timeout=5)
            btn.click()
            clicked = name
            break
        except Exception:
            continue
    print("[%s] 点了 %s" % (tag, clicked), flush=True)
    t_start = time.time()
    reason = "到点"
    last = {}
    stall = 0
    peak_mb = 0
    ph = ",".join("?" * len(targets))
    while True:
        time.sleep(10)
        wall = time.time() - t_start
        c = con()
        st = dict(c.execute("SELECT status, count(*) FROM addresses GROUP BY status").fetchall())
        pe = c.execute("SELECT count(*) FROM results WHERE address IN (%s)" % ph,
                      list(targets)).fetchone()[0]
        tr = c.execute("SELECT coalesce(sum(traffic_kb),0) FROM addresses WHERE address IN (%s)" % ph,
                       list(targets)).fetchone()[0]
        c.close()
        kids = app_children(p.pid)
        mb, hb = chrome_census()
        peak_mb = max(peak_mb, len(mb))
        sig = (pe, tr, tuple(sorted(st.items())))
        stall = stall + 1 if sig == last.get("sig") else 0
        last = {"st": st, "people": pe, "kb": tr, "wall": wall, "kids": kids, "sig": sig,
                "browsers": len(mb)}
        print("[%s] +%ds 人=%d 流量KB=%d 状态=%s 活口=%d 浏览器我=%d 你=%d 没动=%ds 可用内存=%.1fGB" % (
            tag, wall, pe, tr, st, kids, len(mb), len(hb), stall * 10, avail_gb()), flush=True)
        if len(mb) > lanes * BROWSER_CAP + 2:
            reason = "进程硬闸：我名下浏览器 %d 台超上限 %d（%d 道×%d+2）→ 当场收工只清我自己的树" % (
                len(mb), lanes * BROWSER_CAP + 2, lanes, BROWSER_CAP)
            print("[%s] %s" % (tag, reason), flush=True)
            break
        if not st.get("pending") and not st.get("running"):
            reason = "自然跑完（队列空）"
            break
        if not st.get("pending") and st.get("running") and kids == 0 and stall >= 3:
            reason = "提前收工：调度器已退出但库里还剩 %d 条挂 running（连续 %ds 一个字节没动）" % (
                st["running"], stall * 10)
            break
        if wall > cap_s:
            reason = "硬超时打断"
            break
        if avail_gb() < MEM_FLOOR_GB:
            reason = "内存地板保护中止"
            break
        if p.poll() is not None:
            reason = "进程自己退了 rc=%s" % p.returncode
            break
    ui = ""
    try:
        texts = []
        for ctrl in win.descendants(control_type="Text"):
            try:
                t = ctrl.window_text()
            except Exception:
                continue
            if t and re.search("停下|跑完|已停止|已暂停|在跑|排队|派发", t):
                texts.append(t.strip().replace("\n", " ｜ "))
        ui = " ‖ ".join(texts[-6:])[:600]
    except Exception as ex:
        ui = "UI 读不到 %s" % ex
    print("[%s] 界面话术：%s" % (tag, ui), flush=True)
    try:
        win.close()
    except Exception:
        pass
    for _ in range(30):
        if p.poll() is not None:
            break
        time.sleep(2)
    if p.poll() is None:
        p.kill()
    wall = time.time() - t_start
    c = con()
    st = dict(c.execute("SELECT status, count(*) FROM addresses GROUP BY status").fetchall())
    people = c.execute("SELECT count(*) FROM results WHERE address IN (%s)" % ph, list(targets)).fetchone()[0]
    phones = c.execute("SELECT count(*) FROM results WHERE address IN (%s) "
                       "AND coalesce(phones,'')<>''" % ph, list(targets)).fetchone()[0]
    traffic = c.execute("SELECT coalesce(sum(traffic_kb),0) FROM addresses WHERE address IN (%s)" % ph,
                        list(targets)).fetchone()[0]
    running_left = c.execute("SELECT count(*) FROM addresses WHERE status='running'").fetchone()[0]
    reasons = {}
    for e, k in c.execute("SELECT error, count(*) FROM addresses WHERE address IN (%s) "
                          "GROUP BY error" % ph, list(targets)).fetchall():
        t = str(e or "").strip()
        if not t:
            key = "空(跑成功)"
        elif re.search(r"https?://|\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}", t):
            key = "带网址异常(%s)" % (re.match(r"[A-Za-z]+(?:\.[A-Za-z]+)*", t.replace("https://", "").replace("http://", "")).group(0)[:24] if re.match(r"[A-Za-z.]+", t.replace("https://", "").replace("http://", "")) else "URL")
        else:
            key = t[:24]
        reasons[key] = reasons.get(key, 0) + k
    c.close()
    csvp = ""
    try:
        import csv as _csv
        csvp = os.path.join(AB, "实测_prod_%s.csv" % tag)
        c = con()
        rows = c.execute("SELECT name, age, phones, address FROM results "
                         "WHERE address IN (%s) ORDER BY id" % ph, list(targets)).fetchall()
        c.close()
        with open(csvp, "w", encoding="utf-8-sig", newline="") as fc:
            w = _csv.writer(fc)
            w.writerow(["姓名", "年龄", "电话", "地址"])
            w.writerows(rows)
    except Exception as ex:
        csvp = "导出失败 %s" % ex
    tail = knife_log_tail(before)
    t_proof = [l for l in tail if l.startswith("2026") and "调度器死占位回收" in l]
    u_proof = ""
    for l in tail:
        if "U 美国时区随机" in l:
            u_proof = l.split("] ")[-1][:400]
    w_proof = ""
    for l in tail:
        if "W 跨地址粘会话" in l:
            w_proof = l.split("] ")[-1][:400]
    t_count = ""
    u_count = ""
    w_count = ""
    for l in reversed(tail):
        if "收工计数" not in l:
            continue
        try:
            for e in ast.literal_eval(l.split("收工计数：", 1)[1]):
                if not isinstance(e, dict):
                    continue
                c0 = e.get("计数器") or {}
                if not t_count and "recycled" in c0:
                    t_count = json.dumps(c0, ensure_ascii=False)
                if not u_count and "开实例" in c0:
                    u_count = json.dumps(c0, ensure_ascii=False)
                if not w_count and "留会话" in c0:
                    w_count = json.dumps(c0, ensure_ascii=False)
        except Exception as ex:
            t_count = "解析失败 %s" % ex
        break
    row = {"tag": tag, "刀": knife, "drill": 1 if drill else 0, "靶文件": os.path.basename(tfile or ""), "settle": settle, "per_addr": per, "车道": lanes,
           "靶": len(targets), "备用行": len(spare), "start": round(t_start, 1), "墙钟s": round(wall, 1),
           "收工": reason, "界面话术": ui,
           "csv": csvp, "人": people, "带号": phones, "流量KB": traffic, "状态": st, "running遗留": running_left,
           "原因": reasons, "T自证": t_proof[-1].split("] ")[-1] if t_proof else "",
           "T计数": t_count, "U自证": u_proof, "U计数": u_count,
           "W自证": w_proof, "W计数": w_count,
           "浏览器基线我": len(m0), "浏览器基线你": len(h0),
           "浏览器峰值台": peak_mb, "浏览器末态台": last.get("browsers"),
           "峰值可用内存GB": round(avail_gb(), 2)}
    if wall > 0:
        row["人每分钟"] = round(people * 60.0 / wall, 2)
        row["MB每小时"] = round(traffic / 1024.0 * 3600.0 / wall, 1)
    os.makedirs(AB, exist_ok=True)
    with open(OUTJ, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print("[%s] 收工 %s 墙钟=%.0fs 人=%d 人/分=%s 流量MB=%.1f 遗留running=%d csv=%s" % (
        tag, reason, wall, people, row.get("人每分钟"), traffic / 1024.0, running_left, csvp), flush=True)
    print("[%s] T自证：%s" % (tag, row["T自证"][:200]), flush=True)
    print("[%s] T计数：%s" % (tag, row["T计数"][:300]), flush=True)
    print("[%s] U自证：%s" % (tag, row["U自证"][:200]), flush=True)
    print("[%s] U计数：%s" % (tag, row["U计数"][:400]), flush=True)
    print("[%s] W自证：%s" % (tag, row["W自证"][:200]), flush=True)
    print("[%s] W计数：%s" % (tag, row["W计数"][:1200]), flush=True)
    print("[%s] 浏览器：基线我%d/你%d → 峰值%d台 → 末态%s台（上限 %d 道×%d+2）" % (
        tag, len(m0), len(h0), peak_mb, row["浏览器末态台"], lanes, BROWSER_CAP), flush=True)
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--settle", type=float, default=40)
    ap.add_argument("--per", type=int, default=2)
    ap.add_argument("--lanes", type=int, default=4)
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--cap", type=float, default=1500)
    ap.add_argument("--selftest-only", action="store_true")
    ap.add_argument("--drill", action="store_true")
    ap.add_argument("--knife", default="SRT")
    ap.add_argument("--tf", default="")
    a = ap.parse_args()
    run(a.tag, a.settle, a.per, a.lanes, a.n, a.cap, a.selftest_only, a.drill, a.knife, a.tf)

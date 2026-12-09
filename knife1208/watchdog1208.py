# -*- coding: utf-8 -*-
"""跑批安全哨：只盯四件会出事的东西——内存地板、浏览器孤儿、磁盘水位、双臂同跑。

  python watchdog1208.py --once    # 只报当前水位，不动手
  python watchdog1208.py           # 常驻，每 30 秒一轮，出事写 ALERT

名单收紧到只认台架自己造的浏览器：主进程命令行里必须带 Temp\\uc_ 资料夹。
Playwright 的资料夹、他默认的 User Data、Qoder 内置浏览器一律不进名单，一个都不碰。
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PS = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
TASKKILL = r"C:\Windows\System32\taskkill.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(HERE, "ab")
LOGF = os.path.join(AB, "watchdog.jsonl")
OUTF = os.path.join(AB, "watchdog.out")
INTERVAL = int(os.environ.get("WD_INTERVAL", "30"))
FLOOR_HARD = float(os.environ.get("WD_FLOOR", "1.2"))  # 可用物理内存低于这个数：宁掉一臂，不冻整机
DISK_MIN_GB = float(os.environ.get("WD_DISK", "8.0"))  # C 盘空闲低于这个数，清已完结臂留下的浏览器资料夹
STALE_DIR_S = 1800      # 资料夹 30 分钟没被写过 = 那一臂早结束了
RX_TESTDIR = re.compile(r"--user-data-dir=\\?\"?([^\" ]*\\Temp\\uc_[^\" ]*)", re.I)

PS_SNIPPET = """
function W($n) { Get-CimInstance Win32_Process -Filter "name='$n'" | ForEach-Object { "{0}|{1}|{2}" -f $_.ProcessId, $_.ParentProcessId, ($_.CommandLine -replace '[\\r\\n|]', ' ') } }
W 'chrome.exe' | ForEach-Object { "C$_" }
W 'python.exe' | ForEach-Object { "P$_" }
"MEM|{0}" -f [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB, 2)
"""


def census():
    o = subprocess.run([PS, "-NoProfile", "-NonInteractive", "-Command", PS_SNIPPET],
                       capture_output=True, text=True, errors="replace").stdout
    chrome, pythons, avail = [], [], -1.0
    for line in o.splitlines():
        if line.startswith("C"):
            p = line[1:].split("|", 2)
            if len(p) == 3:
                try:
                    chrome.append({"pid": int(p[0]), "ppid": int(p[1]), "cl": p[2]})
                except Exception:
                    pass
        elif line.startswith("P"):
            p = line[1:].split("|", 2)
            if len(p) == 3:
                try:
                    pythons.append({"pid": int(p[0]), "ppid": int(p[1]), "cl": p[2]})
                except Exception:
                    pass
        elif line.startswith("MEM|"):
            try:
                avail = float(line.split("|", 1)[1])
            except Exception:
                pass
    return chrome, pythons, avail


def log(ev, **kw):
    row = {"t": time.strftime("%H:%M:%S"), "ev": ev}
    row.update(kw)
    for path in (LOGF, OUTF):
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n" if path == LOGF else
                    "[%s] %s %s\n" % (row["t"], ev, " ".join("%s=%s" % (k, v) for k, v in kw.items())))
            f.flush()
    print("[%s] %s %s" % (row["t"], ev, " ".join("%s=%s" % (k, v) for k, v in kw.items())), flush=True)


def kill_tree(pid):
    subprocess.run([TASKKILL, "/F", "/T", "/PID", str(pid)], capture_output=True, text=True,
                   errors="replace")


def stale_dirs():
    temp = os.environ.get("TEMP", "")
    out = []
    if not temp or not os.path.isdir(temp):
        return out
    now = time.time()
    for d in os.listdir(temp):
        if not d.startswith("uc_"):
            continue
        p = os.path.join(temp, d)
        try:
            if os.path.isdir(p) and now - os.path.getmtime(p) > STALE_DIR_S:
                out.append(p)
        except Exception:
            pass
    return out


def sweep(dry=False):
    chrome, pythons, avail = census()
    arms = {p["pid"] for p in pythons if "ab_run2.py" in p["cl"]}
    alive = {p["pid"] for p in pythons}
    tb, other = [], 0
    for c in chrome:
        if "--type=" in c["cl"]:
            continue
        m = RX_TESTDIR.search(c["cl"])
        if m:
            c["dir"] = m.group(1).strip('"')
            tb.append(c)
        else:
            other += 1
    live = sorted([b for b in tb if b["ppid"] in alive], key=lambda x: x["pid"])
    orphan = [b for b in tb if b["ppid"] not in alive]
    kill, why = list(orphan), ("孤儿回收%d副" % len(orphan) if orphan else "")
    if 0 <= avail < FLOOR_HARD and live:
        kill += live[: max(1, len(live) // 2)]
        why = (why + " +硬地板%sGB<%sGB 放掉一半在跑浏览器" % (round(avail, 2), FLOOR_HARD)).strip()
    killed = []
    if not dry and kill:
        for b in kill:
            kill_tree(b["pid"])
            killed.append(b["pid"])
    cleaned = 0
    cfree = shutil.disk_usage("C:\\").free / 2**30
    if not dry and cfree < DISK_MIN_GB:
        for d in stale_dirs():
            shutil.rmtree(d, ignore_errors=True)
            cleaned += 1
    log("水位", avail_gb=round(avail, 2), 臂=len(arms), 测试浏览器=len(tb), 孤儿=len(orphan),
        别人浏览器=other, C盘GB=round(cfree, 1), 已杀=len(killed), 清夹=cleaned,
        告警=("|".join(x for x in (why, "双臂同跑" if len(arms) > 1 else "") if x)))
    if len(arms) > 1:
        log("ALERT", 说明="同一时刻 %d 个台架进程，串行锁失效" % len(arms), pids=sorted(arms))
    return {"killed": killed, "tb": [b["pid"] for b in tb], "orphan": [b["pid"] for b in orphan],
            "others": other, "avail": avail, "arms": sorted(arms)}


if __name__ == "__main__":
    if "--once" in sys.argv:
        sweep(dry=True)
    else:
        log("哨起", 间隔=INTERVAL, 地板GB=FLOOR_HARD, 磁盘线GB=DISK_MIN_GB)
        while True:
            try:
                sweep()
            except Exception as ex:
                log("ALERT", 说明="哨自己炸了:%s" % type(ex).__name__, err=str(ex)[:120])
            time.sleep(INTERVAL)

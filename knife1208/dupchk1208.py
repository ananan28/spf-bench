# -*- coding: utf-8 -*-
r"""数一数：现在活着的测试浏览器里，同一份资料夹挂了几副（>1 = 旧的没真关）。"""
import collections
import datetime
import json
import os
import subprocess
import sys
BS = chr(92)
ALLPID = r"Get-CimInstance Win32_Process | Select-Object ProcessId | ForEach-Object { $_.ProcessId }"
TEMP_TAG = BS + "Temp" + BS + "uc_"
PS = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
q = ("Get-CimInstance Win32_Process -Filter \"name='chrome.exe'\" | "
     "Select-Object ProcessId,ParentProcessId,CreationDate,CommandLine | ConvertTo-Json -Depth 3")
raw = subprocess.run([PS, "-NoProfile", "-Command", q], capture_output=True, text=True).stdout
ap = subprocess.run([PS, "-NoProfile", "-Command", ALLPID], capture_output=True, text=True).stdout
rows = json.loads(raw)
if isinstance(rows, dict):
    rows = [rows]
now = datetime.datetime.now()


def prof_of(cl):
    i = cl.find("--user-data-dir=")
    if i < 0:
        return None
    tok = cl[i + 16:].split('"')[0].split(" ")[0].strip().lower().rstrip(BS)
    return tok if TEMP_TAG.lower() in tok else None


main, alive = [], set(int(x) for x in ap.split() if x.strip().isdigit())
for r in rows:
    cl = r.get("CommandLine") or ""
    if "--type=" in cl:
        continue
    p = prof_of(cl)
    if not p:
        continue
    try:
        cd = datetime.datetime.strptime(r["CreationDate"][:14], "%Y%m%d%H%M%S")
        age = (now - cd).total_seconds()
    except Exception:
        age = -1
    main.append((p, r["ProcessId"], r.get("ParentProcessId"), int(age), len(cl)))
by = collections.defaultdict(list)
for p, pid, ppid, age, _ in main:
    by[p].append((pid, ppid, age))
print("测试浏览器主进程 %d 副｜不同资料夹 %d 个" % (len(main), len(by)))
dup = {k: v for k, v in by.items() if len(v) > 1}
print("同一资料夹挂了多副的资料夹: %d 个" % len(dup))
for k, v in sorted(dup.items(), key=lambda x: -len(x[1]))[:12]:
    print("  %s -> %d 副, 存活秒 %s, 父死=%s" % (
        os.path.basename(k), len(v), [a for _, _, a in v],
        [ppid not in alive for _, ppid, _ in v]))
orph = [(pid, age) for p, pid, ppid, age, _ in main if ppid not in alive]
print("父进程已死的孤儿副: %d 个 %s" % (len(orph), orph[:8]))
ages = sorted(a for *_x, a, _c in main)
if ages:
    print("存活秒数: 最短 %d 中位 %d 最长 %d" % (ages[0], ages[len(ages) // 2], ages[-1]))

"""只读取证（不删不改不杀）：
1) 正在跑的 Chrome 里，有没有哪副的 --user-data-dir 指向已经不存在/被改名的目录；
2) %TEMP% 里 nodriver 临时档案（uc_*/extension_*）现存量与年龄，有没有顶着 .__gc__ 尾巴的残骸；
3) 磁盘钩子.txt 最近几轮记了什么。
用来判「profile error occurred」是不是我们自己把正在用的档案抽走了。"""
import os
import sys
import glob
import time
import subprocess
import re

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
now = time.time()

out = subprocess.run(
    ["powershell", "-NoProfile", "-Command",
     "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | ForEach-Object { $_.CommandLine }"],
    capture_output=True, text=True, errors="replace").stdout or ""
rows = [l.strip() for l in out.splitlines() if l.strip()]
print("机器上 chrome 进程数:", len(rows))

pat = re.compile(r'--user-data-dir=(".*?"|[^\s"]+)')
seen = {}
for cl in rows:
    m = pat.search(cl)
    if not m:
        seen.setdefault("<没有 user-data-dir 参数>", []).append(cl[:1])
        continue
    d = m.group(1).strip('"')
    seen.setdefault(d, []).append(cl)
bad = 0
for d, lst in sorted(seen.items(), key=lambda x: -len(x[1])):
    if d.startswith("<"):
        print("  %s  进程 %d" % (d, len(lst)))
        continue
    exists = os.path.isdir(d)
    print("  %s  进程 %d  目录存在=%s" % (d, len(lst), exists))
    if not exists:
        bad += len(lst)
        parent = os.path.dirname(d)
        near = glob.glob(os.path.join(parent, os.path.basename(d) + "*"))
        print("      ↑ 目录已不在！同前缀现存:", [os.path.basename(x) for x in near][:5])
print("⇒ 攥着已消失档案的 chrome 进程数:", bad)

tmp = os.environ.get("TEMP", "")
uds = sorted(glob.glob(os.path.join(tmp, "uc_*")), key=lambda p: os.path.getmtime(p))
gcs = [p for p in uds if ".__gc__" in os.path.basename(p)]
print("\n%TEMP% 下 uc_* 目录: %d 个" % len(uds))
for p in uds[-8:]:
    age = (now - os.path.getmtime(p)) / 60.0
    sz = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs) / 1e6
    print("   %-26s 龄 %6.1f 分钟  %6.1f MB" % (os.path.basename(p), age, sz))
print("   带 .__gc__ 尾巴的残骸:", len(gcs))

for cand in [r"C:\Users\AQ28n\Desktop\214\磁盘钩子.txt", r"C:\Users\AQ28n\Desktop\TPS抓取器\磁盘钩子.txt"]:
    if os.path.exists(cand):
        print("\n磁盘钩子:", cand)
        ls = [l.rstrip() for l in open(cand, encoding="utf-8", errors="replace")]
        for l in ls[-6:]:
            print("   ", l[:130])
        break
else:
    hits = glob.glob(r"C:\Users\AQ28n\Desktop\*\磁盘钩子.txt") + glob.glob(r"C:\Users\AQ28n\Desktop\*\*\磁盘钩子.txt")
    print("\n磁盘钩子.txt 找到:", hits[:4])

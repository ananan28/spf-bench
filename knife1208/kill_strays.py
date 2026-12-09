"""只杀我这次跑手起的 Chrome（命令行里带 Temp 下 uc_/extension_ 临时档案的），
绝不碰他自己开着的 52 个 chrome 进程。"""
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
QS = ("Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
      "ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }")
try:
    out = subprocess.run(["powershell", "-NoProfile", "-Command", QS],
                         capture_output=True, timeout=120).stdout.decode("utf-8", "replace")
except BaseException as ex:
    print("query fail", type(ex).__name__, str(ex)[:150])
    sys.exit(1)

mine = []
other = 0
for line in out.splitlines():
    if "\t" not in line:
        continue
    pid, cmd = line.split("\t", 1)
    if re.search(r"[Uu]ser-data-dir=.*[Tt]emp.{0,80}(uc_|extension_|nodriver)", cmd):
        mine.append((pid, cmd[:120]))
    else:
        other += 1
print("总 chrome =", other + len(mine), " 其中我的临时档案 =", len(mine), " 他的 =", other)
for pid, cmd in mine[:12]:
    print("   kill", pid, cmd[:90])
if "--go" in sys.argv and mine:
    for pid, _ in mine:
        subprocess.run(["taskkill", "/F", "/T", "/PID", pid], capture_output=True)
    print("已清理", len(mine), "副")
elif mine:
    print("（没加 --go，只列不杀）")

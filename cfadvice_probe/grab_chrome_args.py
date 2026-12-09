"""抓参冒烟：起 1208、点开始、轮询等 nodriver 起的 chrome 主进程，抓全量命令行存盘，杀 exe 树收尾。"""
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DIR = r"C:\Users\AQ28n\Desktop\_1208\smoke"
EXE = DIR + r"\TPS抓取器1208.exe"
OUT = r"C:\Users\AQ28n\Desktop\_1208\chrome_args_snapshot.txt"
PS = ("Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
      "ForEach-Object { \"{0}|{1}|{2}\" -f $_.ProcessId, $_.ParentProcessId, $_.CommandLine }")


def chrome_rows():
    r = subprocess.run(["powershell", "-NoProfile", "-Command", PS],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    rows = []
    for line in r.stdout.splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3 and parts[0].strip().isdigit():
            rows.append((int(parts[0]), int(parts[1]), parts[2]))
    return rows


p = subprocess.Popen([EXE], cwd=DIR)
print("exe pid=%d" % p.pid)
from pywinauto import Application
app = None
for _ in range(60):
    time.sleep(2)
    try:
        app = Application(backend="uia").connect(path=EXE)
        break
    except Exception:
        continue
win = app.window(title_re=".*TPS.*")
win.wait("exists", timeout=60)
win.minimize()
for name in ("开始", "▶ 开始"):
    try:
        btn = win.child_window(title_re=".*" + name + ".*", control_type="Button")
        btn.wait("exists", timeout=5)
        btn.click()
        print("点了开始")
        break
    except Exception:
        continue

main_pid = None
deadline = time.time() + 150
while time.time() < deadline:
    if p.poll() is not None:
        print("exe 提前退出 code=%s" % p.returncode)
        break
    for pid, ppid, cmd in chrome_rows():
        if "--type=" not in cmd and "--remote-debugging-port=" in cmd and ppid == p.pid:
            main_pid = pid
            break
    if main_pid:
        print("第 %.0f 秒抓到浏览器主进程 pid=%d" % (150 - (deadline - time.time()), main_pid))
        break
    time.sleep(2)

rows = chrome_rows()
if main_pid:
    tree = [r for r in rows if r[0] == main_pid or r[1] == main_pid]
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("# exe_pid=%d chrome主进程=%d 树内进程=%d\n" % (p.pid, main_pid, len(tree)))
        for pid, ppid, cmd in sorted(tree, key=lambda x: (x[1], x[0])):
            f.write("%d <- %d | %s\n" % (pid, ppid, cmd))
    print("抓到浏览器主进程+子进程 %d 个，存 %s" % (len(tree), OUT))
else:
    print("150 秒内没等到浏览器主进程，落全部 chrome 行")
    with open(OUT, "w", encoding="utf-8") as f:
        for pid, ppid, cmd in rows:
            f.write("%d <- %d | %s\n" % (pid, ppid, cmd))

subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
               capture_output=True, text=True, encoding="utf-8", errors="replace")
time.sleep(4)
left = [r for r in chrome_rows() if r[1] == p.pid or r[0] == main_pid]
for pid, ppid, cmd in left:
    subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
print("收尾完成，残留 %d 个" % len(left))

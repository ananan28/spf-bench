"""生产线冒烟启动：换 exe、起 1208、UIA 点「开始」、最小化窗口。"""
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SRC = r"C:\Users\AQ28n\Desktop\_1208\out\TPS抓取器1208.exe"
DIR = r"C:\Users\AQ28n\Desktop\_1208\smoke_prod"
EXE = DIR + r"\TPS抓取器1208.exe"

shutil.copy2(SRC, EXE)
print("已换 exe")
p = subprocess.Popen([EXE], cwd=DIR)
print("已启动 pid=%d" % p.pid)

from pywinauto import Application
app = None
for _ in range(60):
    time.sleep(2)
    try:
        app = Application(backend="uia").connect(path=EXE)
        break
    except Exception:
        continue
if app is None:
    print("连不上窗口")
    sys.exit(1)
win = app.window(title_re=".*TPS.*")
win.wait("exists", timeout=60)
print("窗口已连上:", win.window_text())
win.minimize()
clicked = False
for name in ("开始", "▶ 开始", "Start"):
    try:
        btn = win.child_window(title_re=".*" + name + ".*", control_type="Button")
        btn.wait("exists", timeout=5)
        btn.click()
        clicked = True
        print("点了:", name)
        break
    except Exception:
        continue
if not clicked:
    print("没找到开始按钮，按钮列表：")
    for b in win.descendants(control_type="Button")[:10]:
        print("  ", repr(b.window_text()))
print("pid=%d" % p.pid)

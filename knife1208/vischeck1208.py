# -*- coding: utf-8 -*-
r"""屏幕上到底有没有窗 —— 只认 Win32 的 IsWindowVisible + 窗口矩形，不数进程、不问调试端口。

  python vischeck1208.py          # 只报数：几副窗、可不可见、在不在屏内
  python vischeck1208.py --fix    # 顺手把屏幕外的搬进来排格子（不改抓取，只挪位置）

只动测试浏览器：命令行里必须同时有 --user-data-dir=...\uc_ 和本地中继 --proxy-server=http://127.0.0.1，
他自己的 Chrome（默认资料目录、无中继）一律不碰。
"""
import ctypes as C
import subprocess
import sys
import time
from ctypes import wintypes as W

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
u32 = C.windll.user32
ENUMPROC = C.WINFUNCTYPE(C.c_bool, W.HWND, C.POINTER(None))
u32.EnumWindows.argtypes = [ENUMPROC, C.POINTER(None)]
u32.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
u32.IsWindowVisible.restype = W.BOOL
u32.GetWindowRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
u32.GetWindowTextW.restype = C.c_int
u32.GetClassNameW.restype = C.c_int
SW_RESTORE, SWP_NOZORDER, SWP_SHOWWINDOW = 9, 0x0004, 0x0040
SCREEN_W = u32.GetSystemMetrics(0)
SCREEN_H = u32.GetSystemMetrics(1)


def test_browser_pids():
    PS = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
    cmd = ('Get-CimInstance Win32_Process -Filter "name=\'chrome.exe\'" | '
           'ForEach-Object { "{0}`t{1}" -f $_.ProcessId, $_.CommandLine }')
    o = subprocess.run([PS, "-NoProfile", "-NonInteractive", "-Command", cmd],
                       capture_output=True, text=True, errors="replace").stdout
    pids = set()
    for line in o.splitlines():
        low = line.lower()
        if "--proxy-server=http://127.0.0.1" in low and "--user-data-dir=" in low \
                and "--type=" not in low:
            try:
                pids.add(int(line.split("\t", 1)[0]))
            except Exception:
                pass
    return pids


def windows_of(pids):
    got = []
    Proc = ENUMPROC

    def _cb(hwnd, _lParam):
        pid = W.DWORD(0)
        u32.GetWindowThreadProcessId(hwnd, C.byref(pid))
        if pid.value in pids:
            r = W.RECT()
            u32.GetWindowRect(hwnd, C.byref(r))
            cls = C.create_unicode_buffer(128)
            u32.GetClassNameW(hwnd, cls, 128)
            if cls.value != "Chrome_MessageWindow":
                ttl = C.create_unicode_buffer(256)
                u32.GetWindowTextW(hwnd, ttl, 256)
                got.append({"hwnd": hwnd, "pid": pid.value, "cls": cls.value,
                            "vis": bool(u32.IsWindowVisible(hwnd)), "title": ttl.value[:40],
                            "x": r.left, "y": r.top, "w": r.right - r.left, "h": r.bottom - r.top})
        return True

    u32.EnumWindows(Proc(_cb), None)
    return got


def main():
    fix = "--fix" in sys.argv
    pids = test_browser_pids()
    ws = windows_of(pids)
    print("屏幕 %dx%d｜测试浏览器主进程 %d 副｜顶层窗口 %d 个" % (SCREEN_W, SCREEN_H, len(pids), len(ws)))
    onscreen = 0
    for i, w in enumerate(ws):
        inside = w["vis"] and w["x"] >= 0 and w["y"] >= 0 and w["x"] < SCREEN_W - 60
        onscreen += 1 if inside else 0
        if fix and not inside:
            cols = 4
            cw, ch = min(1024, SCREEN_W // cols - 12), min(700, SCREEN_H // 2 - 20)
            x, y = 8 + (i % cols) * cw, 8 + (i // cols) * ch
            u32.ShowWindow(w["hwnd"], SW_RESTORE)
            u32.SetWindowPos(w["hwnd"], 0, x, y, cw, ch, SWP_NOZORDER | SWP_SHOWWINDOW)
        print("  %s hwnd=%-10s pid=%-7s vis=%-5s rect=(%6d,%6d)%4dx%-4d %s %s" % (
            "屏内" if inside else "屏外", w["hwnd"], w["pid"], w["vis"], w["x"], w["y"], w["w"], w["h"],
            w["cls"][:18], w["title"]))
    if fix:
        time.sleep(0.6)
        ws2 = windows_of(pids)
        n = sum(1 for w in ws2 if w["vis"] and 0 <= w["x"] < SCREEN_W - 60)
        print("搬完复查：屏内可见 %d/%d" % (n, len(ws2)))
    print("结论：屏内可见 %d 个窗口" % onscreen)


if __name__ == "__main__":
    main()

"""内存闸：可用物理内存跌破阈值就只杀我自己的台架进程（命令行含 ab_run2），绝不碰你的浏览器和其他程序。

用途：探并发顶时，宁可这一臂作废，也不能把机器打死。
"""
import ctypes as c
import subprocess
import sys
import time

THRESH = float(sys.argv[1]) if len(sys.argv) > 1 else 2.5


def avail_gb():
    class MS(c.Structure):
        _fields_ = [('l', c.c_uint32), ('m', c.c_uint32), ('tp', c.c_ulonglong), ('ap', c.c_ulonglong),
                    ('tf', c.c_ulonglong), ('af', c.c_ulonglong), ('tv', c.c_ulonglong),
                    ('av', c.c_ulonglong), ('ae', c.c_ulonglong)]
    b = c.create_string_buffer(c.sizeof(MS))
    c.cast(b, c.POINTER(MS))[0].l = c.sizeof(MS)
    c.windll.kernel32.GlobalMemoryStatusEx(b)
    return c.cast(b, c.POINTER(MS))[0].ap / 2 ** 30


t0 = time.time()
low_since = None
while True:
    av = avail_gb()
    if av < THRESH:
        if low_since is None:
            low_since = av
        pids = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
             "Where-Object { $_.CommandLine -like '*ab_run2*' } | ForEach-Object { $_.ProcessId }"],
            capture_output=True, text=True).stdout.split()
        if not pids:
            print("闸：可用 %.2f GB 低于 %.1f，但台架进程已不在" % (av, THRESH), flush=True)
            sys.exit(0)
        for pid in pids:
            subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True, text=True)
        subprocess.run([sys.executable, r"C:\Users\AQ28n\Desktop\_1208\kill_strays.py", "--go"],
                       capture_output=True, text=True)
        print("闸触发：可用内存 %.2f GB < %.1f GB，已收手（杀台架 PID %s），这一臂作废"
              % (av, THRESH, ",".join(pids)), flush=True)
        sys.exit(0)
    if time.time() - t0 > 3600:
        print("闸：一小时到点自动退", flush=True)
        sys.exit(0)
    time.sleep(5)

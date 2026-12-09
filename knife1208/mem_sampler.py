"""并发实测的内存采样器：每 15 秒记一行「可用物理内存 / 我起的临时档案 Chrome 副数与 RSS / 他的 Chrome 数」。

判「每车道真实 MB」必须用这个，不能拿总内存倒推：他的 49 副 Chrome 一直挂在机器上。
我起的 Chrome 的识别口径 = 命令行里带 Temp 下的 uc_/extension_ 临时档案目录（和 kill_strays 同一把尺子）。
"""
import csv
import os
import subprocess
import sys
import time

OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\AQ28n\Desktop\_1208\ab\mem_sample.csv"
STOP = OUT + ".stop"
PS = ("Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
      "ForEach-Object { $cl = $_.CommandLine; if ($null -eq $cl) { $cl = '' }; "
      "\"$($_.WorkingSetSize)|$cl\" }")


def avail_gb():
    import ctypes as c
    class MS(c.Structure):
        _fields_ = [('l', c.c_uint32), ('m', c.c_uint32), ('tp', c.c_ulonglong), ('ap', c.c_ulonglong),
                    ('tf', c.c_ulonglong), ('af', c.c_ulonglong), ('tv', c.c_ulonglong),
                    ('av', c.c_ulonglong), ('ae', c.c_ulonglong)]
    b = c.create_string_buffer(c.sizeof(MS))
    c.cast(b, c.POINTER(MS))[0].l = c.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(b)
    p = c.cast(b, c.POINTER(MS))[0]
    return p.ap / 2 ** 30, p.tf / 2 ** 30, p.af / 2 ** 30


import ctypes  # noqa: E402

with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["t", "avail_gb", "pagefile_avail_gb", "my_chrome_procs", "my_rss_gb", "all_chrome_procs"])
    t0 = time.time()
    while not os.path.exists(STOP):
        try:
            raw = subprocess.run(["powershell", "-NoProfile", "-Command", PS],
                                 capture_output=True, text=True, timeout=60).stdout
            mine = alln = 0
            myrss = 0.0
            for line in raw.splitlines():
                if "|" not in line or "chrome" not in line.lower() and "|" not in line:
                    continue
                a, _, b = line.partition("|")
                if not a.strip().isdigit():
                    continue
                alln += 1
                if ("uc_" in b) or ("extension_" in b and "Temp" in b):
                    mine += 1
                    myrss += int(a)
            av, pft, pfa = avail_gb()
            w.writerow([round(time.time() - t0, 1), round(av, 2), round(pfa, 2), mine,
                        round(myrss / 2 ** 30, 2), alln])
            f.flush()
        except BaseException as ex:
            w.writerow([round(time.time() - t0, 1), "ERR", type(ex).__name__, "", "", ""])
            f.flush()
        for _ in range(15):
            if os.path.exists(STOP):
                break
            time.sleep(1)
print("采样结束 →", OUT)

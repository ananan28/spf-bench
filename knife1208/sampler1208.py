# -*- coding: utf-8 -*-
"""独立体检进程：每 2 秒记一次 Chrome 副数 / Chrome 总内存 / 可用内存。
不依赖 psutil，纯 ctypes + PSAPI（本机 psutil 曾把界面拖卡，这里连库都不用）。
进程名不用 PROCESSENTRY32W：那个结构体在本机 ctypes 里算出 560 字节（真值 568），
名字整列静默读空 ⇒ 改用 EnumProcesses + QueryFullProcessImageNameW。
用法: python -X utf8 sampler1208.py <输出jsonl> [间隔秒] [总时长秒]
"""
import ctypes as C
import ctypes.wintypes as W
import json
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class EX(C.Structure):
    _fields_ = [("cb", W.DWORD), ("PageFaultCount", W.DWORD), ("PeakWorkingSetSize", C.c_size_t),
                ("WorkingSetSize", C.c_size_t), ("QuotaPeakPagedPoolUsage", C.c_size_t),
                ("QuotaPagedPoolUsage", C.c_size_t), ("QuotaPeakNonPagedPoolUsage", C.c_size_t),
                ("QuotaNonPagedPoolUsage", C.c_size_t), ("PagefileUsage", C.c_size_t),
                ("PeakPagefileUsage", C.c_size_t)]


class MSS(C.Structure):
    _fields_ = [("dwLength", W.DWORD), ("dwMemoryLoad", W.DWORD), ("ullTotalPhys", C.c_ulonglong),
                ("ullAvailPhys", C.c_ulonglong), ("ullTotalPageFile", C.c_ulonglong),
                ("ullAvailPageFile", C.c_ulonglong), ("ullTotalVirtual", C.c_ulonglong),
                ("ullAvailVirtual", C.c_ulonglong), ("ullAvailExtendedVirtual", C.c_ulonglong)]


k32 = C.WinDLL("kernel32", use_last_error=True)
ps = C.WinDLL("psapi", use_last_error=True)
k32.OpenProcess.restype = C.c_void_p
k32.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
k32.CloseHandle.argtypes = [C.c_void_p]
k32.QueryFullProcessImageNameW.restype = W.BOOL
k32.QueryFullProcessImageNameW.argtypes = [C.c_void_p, W.DWORD, C.c_wchar_p, C.POINTER(W.DWORD)]
ps.EnumProcesses.argtypes = [C.c_void_p, W.DWORD, C.POINTER(W.DWORD)]
ps.EnumProcesses.restype = W.BOOL
ps.GetProcessMemoryInfo.restype = W.BOOL
ps.GetProcessMemoryInfo.argtypes = [C.c_void_p, C.POINTER(EX), W.DWORD]
BROWSERS = ("chrome.exe", "chromium.exe", "msedge.exe")


def browser_pids():
    arr = (W.DWORD * 16384)()
    need = W.DWORD(0)
    if not ps.EnumProcesses(C.byref(arr), C.sizeof(arr), C.byref(need)):
        return []
    out = []
    for pid in arr[:need.value // 4]:
        h = k32.OpenProcess(0x1010, False, pid)      # QUERY_LIMITED | VM_READ
        if not h:
            continue
        buf = C.create_unicode_buffer(4096)
        size = W.DWORD(4095)
        if k32.QueryFullProcessImageNameW(h, 0, buf, C.byref(size)):
            if str(buf.value or "").rsplit("\\", 1)[-1].lower() in BROWSERS:
                out.append(pid)
        k32.CloseHandle(h)
    return out


def snapshot():
    pids = browser_pids()
    rss = pf = 0
    got = 0
    for pid in pids:
        h = k32.OpenProcess(0x0410, False, pid)      # QUERY_INFORMATION | VM_READ
        if not h:
            continue
        e = EX()
        e.cb = C.sizeof(EX)
        if ps.GetProcessMemoryInfo(h, C.byref(e), e.cb):
            got += 1
            rss += e.WorkingSetSize
            pf += e.PagefileUsage
        k32.CloseHandle(h)
    m = MSS()
    m.dwLength = C.sizeof(MSS)
    k32.GlobalMemoryStatusEx(C.byref(m))
    return {"t": round(time.time(), 1), "browser_n": len(pids), "browser_measured": got,
            "browser_rss_mb": round(rss / 1048576.0, 1), "browser_pf_mb": round(pf / 1048576.0, 1),
            "mem_load_pct": m.dwMemoryLoad, "avail_gb": round(m.ullAvailPhys / 1073741824.0, 2)}


def main():
    out = sys.argv[1]
    iv = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
    life = float(sys.argv[3]) if len(sys.argv) > 3 else 3600.0
    t0 = time.time()
    peak = {"browser_n": 0, "browser_rss_mb": 0.0, "avail_gb_min": 999.0}
    ns = 0
    with open(out, "w", encoding="utf-8") as f:
        while time.time() - t0 < life:
            s = snapshot()
            if s:
                ns += 1
                f.write(json.dumps(s) + "\n")
                f.flush()
                peak["browser_n"] = max(peak["browser_n"], s["browser_n"])
                peak["browser_rss_mb"] = max(peak["browser_rss_mb"], s["browser_rss_mb"])
                peak["avail_gb_min"] = min(peak["avail_gb_min"], s["avail_gb"])
            time.sleep(iv)
    with open(out + ".peak", "w", encoding="utf-8") as f:
        json.dump(dict(peak, samples=ns, out=out), f, ensure_ascii=False, indent=1)
    print("PEAK", json.dumps(peak, ensure_ascii=False))


if __name__ == "__main__":
    main()

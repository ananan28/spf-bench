"""把 exe 里 PYZ 的指定模块原样抽成 .pyc（16 字节头 + marshal 正文），只读 exe。

用法: python pyz_pull.py <exe路径> <输出目录> [模块名 ...]
"""
import hashlib
import marshal
import os
import struct
import sys
import time

from PyInstaller.archive.readers import CArchiveReader

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except BaseException:
    pass

WANT = ["app_tps", "engine_spf", "engine_fps", "engine_tps182", "engine_core", "egress_ip",
        "mem_audit", "disk1207", "tps214_mem1204", "tps214_boot", "succ1208"]


def main():
    exe, outdir = sys.argv[1], sys.argv[2]
    want = sys.argv[3:] or WANT
    os.makedirs(outdir, exist_ok=True)
    a = CArchiveReader(exe)
    z = a.open_embedded_archive("PYZ.pyz")
    names = set(z.toc.keys())
    ref = os.path.join(r"C:\Users\AQ28n\Desktop\_1208\mod", "engine_spf.pyc")
    h16 = open(ref, "rb").read(16)
    print("exe=%s PYZ模块数=%d 头部取自=%s" % (os.path.basename(exe), len(names), os.path.basename(ref)))
    for m in want:
        if m not in names:
            print("   %-18s (不在 PYZ 里)" % m)
            continue
        data = z.extract(m)
        raw = data if isinstance(data, (bytes, bytearray)) else marshal.dumps(data)
        p = os.path.join(outdir, m + ".pyc")
        with open(p, "wb") as f:
            f.write(h16)
            f.write(raw)
        try:
            marshal.loads(open(p, "rb").read()[16:])
            ok = "marshal-ok"
        except BaseException as ex:
            ok = "FAIL:%s" % type(ex).__name__
        print("   %-18s %9d  %s  %s" % (m, len(raw) + 16, hashlib.md5(raw).hexdigest()[:12], ok))
    print("OUT", outdir)


main()

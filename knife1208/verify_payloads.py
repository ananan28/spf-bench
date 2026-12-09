"""证明 mod/*.pyc 的 payload == E:\\1207 exe 里 PYZ 中同名模块的 payload（逐模块 sha256）。
这样 harness 跑的 A 臂就等于他手上那个 exe 的 SPF 核心，不是我自己写的东西。"""
import hashlib
import io
import marshal
import os
import sys
import tempfile
import zipfile

from PyInstaller.archive.readers import CArchiveReader, ZlibArchiveReader

EXE = r"E:\1207\TPS抓取器1207.exe"
MODDIR = r"C:\Users\AQ28n\Desktop\_1208\mod"
MODS = ["app_tps", "engine_spf", "engine_fps", "engine_tps182", "engine_core",
        "egress_ip", "mem_audit"]

if not os.path.exists(EXE):
    print("NO EXE", EXE)
    sys.exit(1)

a = CArchiveReader(EXE)
z = a.open_embedded_archive("PYZ.pyz")
names = sorted(z.toc.keys())
print("PYZ entries:", len(names))
mine = [n for n in names if n in MODS or n in ("disk1207", "tps214_mem1204", "tps214_boot", "succ1208")]
print("relevant:", mine)

print("\n%-18s %-18s %-18s %s" % ("module", "exe-sha(marshal)", "mod-dir-sha", "EQUAL"))
for m in MODS:
    if m not in z.toc:
        print("%-18s MISSING in PYZ" % m)
        continue
    ispkg = z.toc[m]
    data = z.extract(m)
    # PyInstaller stores either raw marshal or a code object; extract() gives bytes-ish
    exe_hash = None
    try:
        code = marshal.loads(data) if isinstance(data, (bytes, bytearray)) else data
        payload = marshal.dumps(code)
        exe_hash = hashlib.sha256(payload).hexdigest()[:16]
    except BaseException as ex:
        print("%-18s unpack fail %s" % (m, str(ex)[:60]))
        p = os.path.join(MODDIR, m + ".pyc")
        if os.path.exists(p):
            mh = hashlib.sha256(open(p, "rb").read()[16:]).hexdigest()[:16]
            print("   mod-dir marshal sha:", mh)
        continue
    p = os.path.join(MODDIR, m + ".pyc")
    mh = "-"
    if os.path.exists(p):
        blob = open(p, "rb").read()
        mh = hashlib.sha256(blob[16:]).hexdigest()[:16]
    print("%-18s %-18s %-18s %s" % (m, exe_hash, mh, "YES" if exe_hash == mh else "NO"))

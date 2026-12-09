# -*- coding: utf-8 -*-
"""从 E:\214\TPS抓取器.exe 抽出七个引擎模块的原样字节码，落本机 .pyc（只读，不改任何东西）。"""
import importlib.util, io, marshal, os, struct, sys, tempfile, zlib
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
EXE = r"E:\214\TPS抓取器.exe"
DST = r"C:\Users\AQ28n\Desktop\_cf\pyc"
os.makedirs(DST, exist_ok=True)

from PyInstaller.archive.readers import CArchiveReader, ZlibArchiveReader
arch = CArchiveReader(EXE)
pyz_name = next((n for n in arch.toc.keys() if n.endswith(".pyz")), None)
print("PYZ:", pyz_name, "| CArchive 条目:", len(arch.toc))
zdata = arch.extract(pyz_name)
tmp = os.path.join(tempfile.gettempdir(), "x_214_cf.pyz")
io.open(tmp, "wb").write(zdata)
zr = ZlibArchiveReader(tmp)
names = sorted(zr.toc.keys())
print("PYZ 顶层模块（无点的）:", [n for n in names if "." not in n and not n.startswith("_")])
print()

MAGIC = importlib.util.MAGIC_NUMBER
def head():
    return MAGIC + struct.pack("<III", 0, 0, 0)

want = ["app_tps","engine_fps","engine_spf","engine_tps182","engine_core",
        "egress_ip","mem_audit","browser_path","address_pool","proxy_relay",
        "ip_pool","engine_tps","pw_engine","hub_client","tps214_boot"]
for m in want:
    cd = None
    try:
        if m in zr.toc:
            c = zr.extract(m)
            cd = c[1] if isinstance(c, tuple) else c
    except Exception as e:
        print("  %-16s PYZ 读失败 %r" % (m, e))
    if cd is None:
        try:
            raw = arch.extract(m)
            try:
                cd = marshal.loads(raw)
            except Exception:
                cd = marshal.loads(zlib.decompress(raw))
        except Exception:
            pass
    if cd is None:
        print("  %-16s 拿不到" % m)
        continue
    p = os.path.join(DST, m + ".pyc")
    io.open(p, "wb").write(head() + marshal.dumps(cd))
    print("  %-16s -> %d 字节" % (m, os.path.getsize(p)))
print("\n落:", DST)

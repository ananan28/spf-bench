"""对平验证：out\\TPS抓取器1208.exe 相对 1207 源 exe，只改了 tps214_boot 入口壳一条。

口径（与 build1208.py 校验段一致，另加前缀/归档级证据）：
  A  PE 前缀逐字节一致
  B  归档 15 条条目：除 tps214_boot 外 14 条（5 模块 + 6 rth + bootstrap + PYZ + 选项）逐字节一致
  C  内存刀 tps214_mem1204 / 磁盘刀 disk1207 / 七个 214 模块：随 PYZ 整体逐字节一致（它们在 PYZ 内）
  D  入口壳：唯一改动，替换后字节数
  E  cookie 的 pylib / pyvers 与原一致；选项条目一致
"""
import hashlib
import marshal
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from PyInstaller.archive.readers import CArchiveReader

SRC = r"C:\Users\AQ28n\Desktop\_1208\src1207\TPS抓取器1207.exe"
NEW = r"C:\Users\AQ28n\Desktop\_1208\out\TPS抓取器1208.exe"
MAGIC = b"MEI\014\013\012\013\016"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def parse_toc(path):
    size = __import__("os").path.getsize(path)
    with open(path, "rb") as f:
        f.seek(size - 88)
        cookie = f.read(88)
    _m, _al, toc_off, toc_len, pyvers, pylib = struct.unpack("!8sIIII64s", cookie)
    start = size - _al
    with open(path, "rb") as f:
        f.seek(start + toc_off)
        data = f.read(toc_len)
    rows, cur = [], 0
    while cur < len(data):
        el, off, stored, uncomp, flg, tc = struct.unpack("!IIIIBc", data[cur:cur + 18])
        cur += 18
        name = data[cur:cur + el - 18].rstrip(b"\x00").decode("utf-8")
        cur += el - 18
        rows.append((name, tc.decode(), off, stored, uncomp, flg))
    return start, rows, pyvers, pylib.rstrip(b"\x00").decode()


def main():
    a_start, a_rows, a_pv, a_pl = parse_toc(SRC)
    b_start, b_rows, b_pv, b_pl = parse_toc(NEW)
    a = CArchiveReader(SRC)
    b = CArchiveReader(NEW)

    print("源 1207 exe sha256 =", sha256(SRC))
    print("新 1208 exe sha256 =", sha256(NEW))
    print("源 %d 字节 / 新 %d 字节" % (__import__("os").path.getsize(SRC),
                                       __import__("os").path.getsize(NEW)))
    print("A PE 前缀（%d 字节）逐字节一致:" % a_start,
          open(SRC, "rb").read(a_start) == open(NEW, "rb").read(b_start))

    def raw_blob(path, start, off, stored):
        with open(path, "rb") as f:
            f.seek(start + off)
            return f.read(stored)

    a_by = {r[0]: r for r in a_rows}
    b_by = {r[0]: r for r in b_rows}
    names = [r[0] for r in a_rows]
    print("B 归档条目 %d 条（源）/ %d 条（新）" % (len(a_rows), len(b_rows)))
    bad = 0
    for name in names:
        if name == "tps214_boot":
            blen = len(b.extract(name))
            print("  %-28s 入口壳（唯一改动）新 %d 字节" % (name, blen))
        else:
            ra = a_by[name]
            rb = b_by[name]
            if ra[1] == "o":
                same = raw_blob(NEW, b_start, rb[2], rb[3]) == raw_blob(SRC, a_start, ra[2], ra[3])
            else:
                same = b.extract(name) == a.extract(name)
            tag = "一致" if same else "不一致 !!!"
            if not same:
                bad += 1
            print("  %-28s %-4s %s" % (name, rb[1], tag))
    print("  非入口项不一致数 =", bad)

    pyz_a = a.extract("PYZ.pyz")
    pyz_b = b.extract("PYZ.pyz")
    print("C PYZ.pyz 逐字节一致:", pyz_a == pyz_b,
          "（sha256 %s…）" % hashlib.sha256(pyz_a).hexdigest()[:16])
    print("  内含 内存刀 tps214_mem1204 / 磁盘刀 disk1207 / 七个 214 模块，随 PYZ 一并锁定")
    print("D 入口壳 = 原 tps214_boot 壳原样内嵌 + 刀 marshal 内嵌；新壳字节码 %d 字节" %
          len(marshal.dumps(marshal.loads(b.extract("tps214_boot")))))
    print("E cookie pylib=%s（原 %s） pyvers=%d（原 %d） 选项条目一致: %s" %
          (b_pl, a_pl, b_pv, a_pv, b.options == a.options))
    return 0 if bad == 0 and b.options == a.options and b_pv == a_pv and b_pl == a_pl else 1


if __name__ == "__main__":
    sys.exit(main())

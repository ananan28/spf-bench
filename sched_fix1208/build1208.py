"""把 1208 成功率刀拼进 1207.exe —— 只替换 CArchive 里 tps214_boot 那一条入口脚本，
PYZ、disk1207、tps214_mem1204、七个 214 模块、_internal 全部原封不动。

原理（已实测确认）：PyInstaller 的 CArchive 直接追加在 PE 尾部，
  E:\\1207\\TPS抓取器1207.exe = 前缀 369,664 字节 + CArchive(13,190,804 字节)
新 exe = 原前缀字节 + 用同样 flags/typecode 重写的 CArchive。

入口壳里不写死任何路径、账号、IP。刀和 1207 壳都以 marshal 字节码原样内嵌，
运行期 exec —— 保证 exe 里跑的就是我离线测过的那两份字节码。
"""
import marshal
import os
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from PyInstaller.archive.readers import CArchiveReader

SRC_EXE = r"C:\Users\AQ28n\Desktop\_1208\smoke1207\TPS抓取器1207.exe"
KNIFE_PY = r"C:\Users\AQ28n\Desktop\_1208\knife_1208.py"
OUT_DIR = r"C:\Users\AQ28n\Desktop\_1208\out"
OUT_EXE = os.path.join(OUT_DIR, "TPS抓取器1208.exe")
MAGIC = b"MEI\014\013\012\013\016"


def archive_start(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        f.seek(max(0, size - 4096))
        tail = f.read()
    i = tail.rfind(MAGIC)
    if i < 0:
        raise RuntimeError("找不到 CArchive cookie")
    _, arch_len, toc_off, toc_len, pyvers, pylib = struct.unpack("!8sIIII64s", tail[i:i + 148])
    return size, size - arch_len, pylib.rstrip(b"\x00").decode(), pyvers


def compile_to_code(path):
    src = open(path, encoding="utf-8").read()
    return compile(src, os.path.basename(path), "exec")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    size, start, pylib, pyvers = archive_start(SRC_EXE)
    print("原 exe size=%d 归档起点=%d pylib=%s pyvers=%d" % (size, start, pylib, pyvers))
    with open(SRC_EXE, "rb") as f:
        prefix = f.read(start)

    a = CArchiveReader(SRC_EXE)
    knife_code = compile_to_code(KNIFE_PY)
    boot_code = marshal.loads(a.extract("tps214_boot"))
    print("刀字节码 %d 字节 / 1207 壳 %d 函数对象" %
          (len(marshal.dumps(knife_code)), len([c for c in boot_code.co_consts if hasattr(c, "co_name")])))

    tmpl = (
        '"""1208 入口：在 1207 的两把刀之前先挂上第三把——成功率刀（settle15）。\n'
        '\n'
        '  knife_1208 = 12-05/12-06 台架实测那同一份 knife_1208.py 的字节码，env 预设\n'
        '                KNIFE=SRT SETTLE_S=15 LAND_S=20 SETTLE_PER_ADDR=1 RENAV=8 SDEAD=0，\n'
        '                运行期 exec 成模块；engine_spf 一被导入就 install，只换 Lane.read/\n'
        '                Lane.fetch 两个方法对象，不写任何生产模块的一个字节。挑战页/白页\n'
        '                （断连/证书页）都原地等自过，不秒切换。\n'
        '                T＝调度器死占位回收：认领后超过 GRACE_S 还没进 process_address、\n'
        '                库里又挂着 running 的行，捡回 pending 重排；回锅 RECYCLE_MAX 次仍\n'
        '                不落状态就判 failed，保证队列没空时调度器不提前收工。\n'
        '                外部已设的同名环境变量优先（测档用），没设才用出厂预设。\n'
        '  tps214_boot = 1207 的入口壳字节码原样内嵌，exec 时 __name__=__main__，\n'
        '                所以 --sweep-disk / --selftest 两个口子照旧可用。\n'
        '  PYZ、七个 214 模块、disk1207、tps214_mem1204、_internal：一个字节都没动。\n'
        '"""\n'
        'import builtins as _builtins\n'
        'import marshal as _marshal\n'
        'import sys as _sys\n'
        'import types as _types\n'
        'import threading as _threading\n'
        'import atexit as _atexit\n'
        '\n'
        'VERSION = "1208"\n'
        '_KNIFE = %(knife)r\n'
        '_BOOT = %(boot)r\n'
        '_NOTE = []\n'
        '_PROOF = []\n'
        '\n'
        '\n'
        'def _tell(text):\n'
        '    _NOTE.append(text)\n'
        '    try:\n'
        '        import os as _os\n'
        '        base = _os.path.dirname(_os.path.abspath(_sys.executable if _sys.argv[0].endswith(".exe") else __file__))\n'
        '        with open(_os.path.join(base, "成功率刀.txt"), "a", encoding="utf-8") as fp:\n'
        '            import time as _t\n'
        '            fp.write("%%s [1208] %%s\\n" %% (_t.strftime("%%Y-%%m-%%d %%H:%%M:%%S"), text))\n'
        '    except BaseException:\n'
        '        pass\n'
        '\n'
        '\n'
        'def _mount():\n'
        '    try:\n'
        '        import os as _os\n'
        '        for _k, _v in (("KNIFE", "SRT"), ("SETTLE_S", "15"), ("LAND_S", "20"),\n'
        '                       ("SETTLE_PER_ADDR", "1"), ("RENAV", "8"), ("SDEAD", "0"), ("POLL", "full")):\n'
        '            if not (_os.environ.get(_k) or "").strip():\n'
        '                _os.environ[_k] = _v\n'
        '        mod = _types.ModuleType("knife_1208")\n'
        '        mod.__file__ = "knife_1208.py"\n'
        '        _exec = _builtins.exec\n'
        '        _exec(_marshal.loads(_KNIFE), mod.__dict__)\n'
        '        # 台架开关（TDRILL/GRACE_S/RECYCLE_MAX）出厂不注入：留外部已设的透传，\n'
        '        # 没设就用模块里的默认值（TDRILL=0，绝不制造卡死行）。\n'
        '        for _k in ("TDRILL", "GRACE_S", "RECYCLE_MAX"):\n'
        '            if not (_os.environ.get(_k) or "").strip():\n'
        '                _os.environ[_k] = str(getattr(mod, _k, ""))\n'
        '        _sys.modules["knife_1208"] = mod\n'
        '        _kn = str(getattr(mod, "KNIFE", "") or "")\n'
        '        if not set("SR") <= set(_kn) or float(getattr(mod, "SETTLE_S", 0)) <= 0:\n'
        '            return False, ("成功率刀参数没吃上（KNIFE=%%r SETTLE_S=%%r），不给抓取挂刀。"\n'
        '                           %% (_kn, getattr(mod, "SETTLE_S", None)))\n'
        '        _done = [False]\n'
        '        _real = _builtins.__import__\n'
        '\n'
        '        def _apply(spf_mod):\n'
        '            import engine_core as _core\n'
        '            import engine_fps as _fps\n'
        '            import engine_tps182 as _tps182\n'
        '            global _PROOF\n'
        '            _PROOF = mod.install(spf_mod, _core, _fps, _tps182) or []\n'
        '            for _p in _PROOF:\n'
        '                if isinstance(_p, dict) and "刀" in _p:\n'
        '                    _tell("自证：%%s" %% _p["刀"])\n'
        '\n'
        '        def _patched(name, *a, **k):\n'
        '            m = _real(name, *a, **k)\n'
        '            if name == "engine_spf" and not _done[0]:\n'
        '                _done[0] = True\n'
        '                try:\n'
        '                    _apply(m)\n'
        '                except BaseException as _ex:\n'
        '                    _tell("成功率刀没挂上：%%s（%%s）—— 抓取照 1207 的老路子跑。" %% (type(_ex).__name__, _ex))\n'
        '            return m\n'
        '\n'
        '        _builtins.__import__ = _patched\n'
        '\n'
        '        def _watch():\n'
        '            import time as _t\n'
        '            for _ in range(180):\n'
        '                _t.sleep(2.0)\n'
        '                if _done[0]:\n'
        '                    return\n'
        '                spf_mod = _sys.modules.get("engine_spf")\n'
        '                if spf_mod is not None:\n'
        '                    _done[0] = True\n'
        '                    try:\n'
        '                        _apply(spf_mod)\n'
        '                        _tell("成功率刀已挂（watchdog 补挂）")\n'
        '                    except BaseException as _ex:\n'
        '                        _tell("成功率刀没挂上（watchdog）：%%s（%%s）" %% (type(_ex).__name__, _ex))\n'
        '                    return\n'
        '\n'
        '        _threading.Thread(target=_watch, daemon=True).start()\n'
        '        _atexit.register(_flush)\n'
        '        return True, ("成功率刀已通电（等 CF 挑战页/白页最多 %%g 秒/页、每页 %%d 次，标记消失后原地落地"\n'
        '                      "（落地窗 %%g 秒、%%g 秒不落地/白页不恢复就原地重导航、等满交回上层换出口照 1207 重试）＋跑完0人标失败可重试，"\n'
        '                      "参数=短等快换档（每页等满 1 次就换出口，不再等第 2 次））"\n'
        '                      %% (float(mod.SETTLE_S), int(mod.SETTLE_PER_ADDR), float(mod.LAND_S), float(mod.RENAV_AFTER)))\n'
        '    except BaseException as exc:\n'
        '        return False, "成功率刀没挂上：%%s（%%s）—— 抓取照 1207 的老路子跑。" %% (type(exc).__name__, exc)\n'
        '\n'
        '\n'
        'def _flush():\n'
        '    try:\n'
        '        _tell("收工计数：%%s" %% str(_PROOF))\n'
        '    except BaseException:\n'
        '        pass\n'
        '\n'
        '\n'
        'if __name__ == "__main__":\n'
        '    _ok, _msg = _mount()\n'
        '    _tell(_msg)\n'
        '    _g = {"__name__": "__main__", "__file__": __file__, "__builtins__": __builtins__}\n'
        '    _exec = _builtins.exec\n'
        '    _exec(_marshal.loads(_BOOT), _g)\n'
    ) % {"knife": marshal.dumps(knife_code), "boot": marshal.dumps(boot_code)}

    entry_code = compile(tmpl, "tps214_boot.py", "exec")
    entry_blob = marshal.dumps(entry_code)
    open(os.path.join(OUT_DIR, "boot1208marshal.bin"), "wb").write(entry_blob)
    print("新入口壳字节码 %d 字节（1207 原样 %d 字节）" % (len(entry_blob), len(marshal.dumps(boot_code))))

    # —— 手写 CArchive 写出器：原条目数据区逐字节照抄（含压缩字节流原样），只换 tps214_boot 一条。
    # TOC 逐条 18 字节定长头 + 名字（16 字节对齐补零），末尾 148 字节 cookie，格式与 PyInstaller 写入器一致。
    toc_fmt = "!IIIIBc"
    toc_head = struct.calcsize(toc_fmt)
    with open(SRC_EXE, "rb") as f:
        f.seek(size - 88)
        cookie = f.read(88)
    _m, _arch_len, toc_off, toc_len, _pyvers, _pylib = struct.unpack("!8sIIII64s", cookie)
    raw_toc = []
    with open(SRC_EXE, "rb") as f:
        f.seek(start + toc_off)
        data = f.read(toc_len)
    cur = 0
    while cur < len(data):
        entry_len, off, stored, uncomp, flg, tc = struct.unpack(toc_fmt, data[cur:cur + toc_head])
        cur += toc_head
        name_len = entry_len - toc_head
        name = data[cur:cur + name_len].rstrip(b"\x00").decode("utf-8")
        cur += name_len
        raw_toc.append((name, tc.decode("ascii"), off, stored, uncomp, flg))
    print("原 TOC %d 条（含选项）" % len(raw_toc))

    blobs = []
    with open(SRC_EXE, "rb") as f:
        for name, tc, off, stored, uncomp, flg in raw_toc:
            if name == "tps214_boot":
                blobs.append((name, tc, entry_blob, 0, len(entry_blob), len(entry_blob)))
            else:
                f.seek(start + off)
                blobs.append((name, tc, f.read(stored), flg, stored, uncomp))

    with open(OUT_EXE, "wb") as f:
        f.write(prefix)
        toc_rows = []
        for name, tc, payload, flg, stored, uncomp in blobs:
            off = f.tell() - start
            f.write(payload)
            toc_rows.append((off, stored, uncomp, flg, tc, name))
        toc_offset = f.tell() - start
        toc_data = b""
        for off, stored, uncomp, flg, tc, name in toc_rows:
            nb = name.encode("utf-8") + b"\x00"
            entry_len = toc_head + len(nb)
            if entry_len % 16:
                nb += b"\x00" * (16 - entry_len % 16)
                entry_len = toc_head + len(nb)
            toc_data += struct.pack(toc_fmt + "%ds" % len(nb),
                                    entry_len, off, stored, uncomp, flg, tc.encode("ascii"), nb)
        f.write(toc_data)
        arch_len = (f.tell() - start) + 88
        f.write(struct.pack("!8sIIII64s", MAGIC, arch_len, toc_offset, len(toc_data), _pyvers, _pylib))
    print("新归档 %d 字节（原归档 %d 字节）" % (os.path.getsize(OUT_EXE) - start, size - start))
    print("写出", OUT_EXE, os.path.getsize(OUT_EXE), "字节")

    b = CArchiveReader(OUT_EXE)
    print("\n%-32s %-4s %s" % ("entry", "type", "与原 1207 逐字节"))
    bad = 0
    for name, tc, off, stored, uncomp, flg in raw_toc:
        if tc == "o":
            continue
        if name == "tps214_boot":
            tag = "入口壳（本次唯一改动，%d 字节）" % len(entry_blob)
        else:
            same = (b.extract(name) == a.extract(name))
            tag = "一致" if same else "不一致 !!!"
            if not same:
                bad += 1
        print("%-32s %-4s %s" % (name, b.toc[name][4], tag))
    print("选项条目与原一致:", b.options == a.options)
    print("非入口项不一致数 =", bad)
    return 0 if bad == 0 and b.options == a.options else 1


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""盘点桌面/E 盘上各版本包里到底有没有 spf 引擎、以及和 1207 的出厂模块比是不是同一份字节。"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BS = chr(92)
HOME = BS.join(["C:", "Users", os.environ.get("USERNAME", "")])
ROOTS = [BS.join([HOME, "Desktop"]), BS.join(["E:", "214"]),
         BS.join(["E:", "9废脚本 富人"]), BS.join(["E:", "隐形内存"])]
MODS = ("engine_spf", "engine_core", "engine_fps", "engine_tps182", "app_tps")
BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mod")

found = []
for root in ROOTS:
    if not os.path.isdir(root):
        continue
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "node_modules", "venv", ".git")]
        if dirpath.replace(root, "").count(BS) > 6:
            dirs[:] = []
        for fn in files:
            stem = os.path.splitext(fn)[0]
            if stem in MODS and fn.endswith((".pyc", ".py")):
                p = os.path.join(dirpath, fn)
                try:
                    data = io.open(p, "rb").read()
                    h = hashlib.sha256(data).hexdigest()[:12]
                except OSError:
                    continue
                top = os.path.relpath(dirpath, root).split(BS)[0]
                found.append((stem, top, p, h, len(data)))

base = {}
for stem in MODS:
    p = os.path.join(BASE_DIR, stem + ".pyc")
    if os.path.exists(p):
        base[stem] = hashlib.sha256(io.open(p, "rb").read()).hexdigest()[:12]
print("1207 出厂模块指纹:", base)
print("共扫到 %d 份引擎文件" % len(found))
for stem in MODS:
    g = [x for x in found if x[0] == stem]
    print("")
    print("== %s: %d 份" % (stem, len(g)))
    for _s, top, p, h, sz in sorted(g, key=lambda x: x[3]):
        same = "同1207" if h == base.get(stem) else "不同"
        rel = p.replace(HOME + BS, "").replace(root + BS, "") if False else p
        print("   %s %9d B [%s] {%s} %s" % (h, sz, same, top, rel.replace(HOME + BS, "")))

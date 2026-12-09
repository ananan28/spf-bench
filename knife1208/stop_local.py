# -*- coding: utf-8 -*-
"""停掉本机所有台架：驱动/臂/采样器进程树 + 只认 Temp\\uc_ 的测试浏览器，两轮扫尾后重新计数自证。
绝不碰他自己的 Chrome（profile 不是 Temp\\uc_ 的一个都不动）。"""
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208")
import watchdog1208 as wd  # noqa: E402

RX_ARM = re.compile(r"marathon1208\.py|ab_run2\.py|sampler1208\.py", re.I)

chrome, pythons, avail = wd.census()
mine = [p for p in pythons if RX_ARM.search(p["cl"] or "")]
print("杀之前：python 台架 %d 个 ｜ chrome 总 %d ｜ 可用内存 %.2fGB" % (len(mine), len(chrome), avail))
for p in mine:
    print("  kill tree pid=%s %s" % (p["pid"], (p["cl"] or "")[:90]))
    wd.kill_tree(p["pid"])

for rnd in (1, 2, 3):
    n = wd.sweep()
    ch, py, av = wd.census()
    test = [c for c in ch if wd.RX_TESTDIR.search(c["cl"] or "")]
    print("第%d轮 sweep=%s ｜ 测试浏览器剩 %d ｜ chrome 总 %d ｜ 台架 python 剩 %d ｜ 可用 %.2fGB"
          % (rnd, n, len(test), len(ch), len([p for p in py if RX_ARM.search(p["cl"] or "")]), av))
    if not test:
        break

ch, py, av = wd.census()
print("终态：chrome 总 %d（其中 Temp\\uc_ 测试夹 %d）｜台架 python %d｜可用内存 %.2fGB" % (
    len(ch), len([c for c in ch if wd.RX_TESTDIR.search(c["cl"] or "")]),
    len([p for p in py if RX_ARM.search(p["cl"] or "")]), av))

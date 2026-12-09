# -*- coding: utf-8 -*-
"""drv7：只补跑 C40 / M6 / M6F 三臂（40 秒上限 + 每址尝试上限 12→6），排在 drv6 后面等锁。"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
env = dict(os.environ)
env.update(SHOWWIN="1", QLOCK_MAX="21600", PYTHONIOENCODING="utf-8")
out = open(os.path.join(HERE, "ab", "drv7.out"), "w", encoding="utf-8")
p = subprocess.Popen([sys.executable, "-u", "marathon1208.py", "--only", "M6F,C40,M6"],
                     cwd=HERE, stdout=out, stderr=subprocess.STDOUT, env=env)
print("drv7 pid", p.pid)

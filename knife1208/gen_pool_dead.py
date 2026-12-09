# -*- coding: utf-8 -*-
"""死池 targets_dead.json：库里 failed 状态取 8 条，专测弃页刀预算烧光的尾巴。"""
import io
import json
import os
import random
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(HERE, "ab")
SRC = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"

con = sqlite3.connect("file:" + SRC.replace("\\", "/") + "?mode=ro", uri=True)
rows = [r[0].strip() for r in con.execute(
    "select address from addresses where lower(status)='failed'")]
con.close()
random.seed(1206)
random.shuffle(rows)
N = 8
pick = rows[:N]
out = os.path.join(AB, "targets_dead.json")
json.dump(pick, io.open(out, "w", encoding="utf-8"), ensure_ascii=False)
print("failed 共 %d 条，取 %d -> %s" % (len(rows), len(pick), out))

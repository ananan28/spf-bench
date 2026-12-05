# -*- coding: utf-8 -*-
"""跑完把日志/汇总里的地址、人名、电话号码、邮箱、IP 打码，输出到 work/scrub/。
原件不动；数据库与图片不进脱敏目录。"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
WORK = sys.argv[1] if len(sys.argv) > 1 else "work"
addrs = []
tgt = os.path.join(WORK, "targets.json")
if os.path.exists(tgt):
    try:
        addrs = [a for a in json.load(open(tgt, encoding="utf-8")) if isinstance(a, str)]
    except Exception:
        pass
RX_PHONE = re.compile(r"\(?\d{3}\)?[ .\-]\d{3}[ .\-]\d{4}")
RX_AGE_NAME = re.compile(r"[\w.']+(?: [\w.']+)?(?= \d{1,3}岁)")
RX_IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
RX_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def scrub(s):
    for i, a in enumerate(addrs):
        s = s.replace(str(a), "#地址%02d" % (i + 1))
        s = s.replace(str(a).lower(), "#地址%02d" % (i + 1))
    s = RX_PHONE.sub("###-###-####", s)
    s = RX_AGE_NAME.sub("#人", s)
    s = RX_IP.sub("#ip", s)
    s = RX_EMAIL.sub("#邮箱", s)
    return s


outdir = os.path.join(WORK, "scrub")
os.makedirs(outdir, exist_ok=True)
n = 0
for root, _, files in os.walk(WORK):
    if "scrub" in root:
        continue
    for f in files:
        if f.endswith((".db", ".db-wal", ".db-shm", ".pyc", ".png", ".jpg", ".ico")):
            continue
        p = os.path.join(root, f)
        try:
            txt = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        out = os.path.join(outdir, os.path.relpath(p, WORK).replace(os.sep, "_"))
        open(out, "w", encoding="utf-8").write(scrub(txt))
        n += 1
print("scrubbed %d files -> %s" % (n, outdir))

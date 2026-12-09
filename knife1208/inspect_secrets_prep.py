# -*- coding: utf-8 -*-
"""读本机台架正在用的代理配置与靶池，只打掩码，绝不打真凭据。"""
import json
import os
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(HERE, "ab")
DB = os.path.join(AB, "ab2_P.db")

con = sqlite3.connect("file:" + DB.replace("\\", "/") + "?mode=ro", uri=True)
tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
print("tables:", tables)
for t in ("settings", "addresses", "results"):
    if t in tables:
        print(t, con.execute("select count(*) from %s" % t).fetchone()[0], "rows")
settings = {}
if "settings" in tables:
    for k, v in con.execute("select key, value from settings"):
        settings[k] = v
print("settings keys:", sorted(settings.keys()))
px = settings.get("proxy", "")
if px:
    m = re.search(r"//([^@]*)@([^/]*)", px)
    user = m.group(1) if m else "?"
    host = m.group(2) if m else "?"
    print("proxy mask: user=%s host=%s len=%d" % (user[:6] + "***", host, len(px)))
    print("proxy_pass set:", bool(settings.get("proxy_pass")))
else:
    print("proxy: EMPTY")
con.close()

tc = os.path.join(AB, "targets24c.json")
if os.path.exists(tc):
    arr = json.load(open(tc, encoding="utf-8"))
    print("targets24c.json:", len(arr), "addresses; first masked:", "#地址")
else:
    print("targets24c.json: MISSING")

mj = os.path.join(AB, "marathon.jsonl")
if os.path.exists(mj):
    rows = [json.loads(l) for l in open(mj, encoding="utf-8") if l.strip()]
    print("marathon.jsonl rows:", len(rows))
    for r in rows[-4:]:
        s = r.get("summary") or {}
        print("  %-6s wall=%ss 人/分=%s 流量KB=%s" % (
            r.get("tag"), s.get("wall_s"), r.get("人每分钟"), r.get("流量KB")))

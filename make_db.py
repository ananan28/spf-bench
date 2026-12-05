# -*- coding: utf-8 -*-
"""从环境变量造一把台架用的设置库（只有 settings/addresses/results 三张空表）。
任何凭证、靶子都不落仓库，只从 CI 环境变量进这个库。"""
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
out = os.environ.get("SRC_DB", os.path.join("work", "scratch.db"))
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
if os.path.exists(out):
    os.remove(out)
con = sqlite3.connect(out)
con.execute("create table settings(key text primary key, value text)")
con.execute("create table addresses(id integer primary key autoincrement, address text, status text)")
con.execute("create table results(id integer primary key autoincrement, address text, name text, age text, phone text)")
for k in ("proxy", "proxy_pass"):
    v = os.environ.get(k)
    if v:
        con.execute("insert into settings(key,value) values(?,?)", (k, v))
con.execute("insert into settings(key,value) values('spf_hide_window','1')")
con.execute("insert into settings(key,value) values('spf_headless','0')")
con.execute("insert into settings(key,value) values('max_attempts',?)",
            (os.environ.get("MAXA", "12"),))
con.commit()
con.close()
print("db ok", out)

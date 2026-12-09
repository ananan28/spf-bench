"""只读普查：他库里历史 SPF 地址到底死在哪一类页上，决定两把刀各能救回多少。

不写任何东西（sqlite URI mode=ro），只输计数和占比。
"""
import os
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SRC = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
con = sqlite3.connect("file:%s?mode=ro" % SRC.replace("\\", "/"), uri=True)
con.row_factory = sqlite3.Row

tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
print("表：", tables)
for t in ("addresses", "results", "logs"):
    if t in tables:
        cols = [r[1] for r in con.execute("pragma table_info(%s)" % t)]
        n = con.execute("select count(*) from %s" % t).fetchone()[0]
        print("  %s(%d 行) 列=%s" % (t, n, cols))

reason_col = None
for c in (["last_error", "error", "note", "remark", "fail_reason", "msg"] if "addresses" in tables else []):
    try:
        got = con.execute("select %s from addresses limit 1" % c)
        reason_col = c
        break
    except sqlite3.Error:
        continue
print("\n地址表用的原因列 =", reason_col)

PATS = [
    ("CF挑战页", r"CF挑战|挑战页|Just a moment|_cf_chl"),
    ("断连/证书页(9秒判死口)", r"断连|证书页|零提交"),
    ("限流页", r"限流|Rate Limit|exceeded"),
    ("黑名单页(CF拒绝)", r"黑名单|拒绝|Attention Required"),
    ("空壳/白页", r"空壳|白页|other"),
    ("无住户地址页", r"无住户"),
]
rows = con.execute("select status, %s as r from addresses" % reason_col).fetchall() if reason_col else []
print("地址总数 = %d" % len(rows))
by_status = {}
for x in rows:
    by_status[x["status"]] = by_status.get(x["status"], 0) + 1
print("按状态：", by_status)

bucket = {}
for x in rows:
    txt = (x["r"] or "")
    hit = None
    for name, pat in PATS:
        if re.search(pat, txt):
            hit = name
            break
    bucket[hit or "其它/无原因"] = bucket.get(hit or "其它/无原因", 0) + 1
print("\n按死因归类（只看地址表最后一句原因）：")
for k, v in sorted(bucket.items(), key=lambda kv: -kv[1]):
    print("  %-26s %7d  %5.1f%%" % (k, v, 100.0 * v / max(1, len(rows))))

print("\n原因原文 top 12（已截断）：")
cnt = {}
for x in rows:
    t = re.sub(r"\d+", "N", (x["r"] or "").strip())[:90]
    cnt[t] = cnt.get(t, 0) + 1
for k, v in sorted(cnt.items(), key=lambda kv: -kv[1])[:12]:
    print("  %7d  %s" % (v, k))
con.close()

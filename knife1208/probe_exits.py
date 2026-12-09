"""出口质量普查：20 个随机 sid 走代理打 ip-api.com，一次调用就知道这个出口是不是机房口。
ip-api 免费档直接给 hosting / proxy / type / asname —— 这就是"挑战为什么必出"的分水岭。
"""
import json
import random
import sqlite3
import string
import sys
import time
from collections import Counter

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DB = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
con = sqlite3.connect("file:///" + DB.replace("\\", "/") + "?mode=ro", uri=True)
st = dict(con.execute("select key, value from settings"))
con.close()
tmpl, pw = st["proxy"], st["proxy_pass"]

FIELDS = "status,country,regionName,city,isp,as,asname,proxy,type,hosting,query"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20


def sid_new():
    return "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(12))


def mkproxy(s):
    p = tmpl.replace("{session}", s)
    host = p.split("://", 1)[1]
    if "@" not in host:
        p = p.split("://", 1)[0] + "://" + pw + "@" + host
    return p


rows = []
for i in range(N):
    s = sid_new()
    prox = mkproxy(s)
    t0 = time.time()
    try:
        r = requests.get("http://ip-api.com/json/?fields=" + FIELDS,
                         proxies={"http": prox, "https": prox}, timeout=25)
        d = r.json()
        rows.append(d)
        print("%2d %-6s %-16s hosting=%-5s proxy=%-5s type=%-8s %s | %s %.1fs" % (
            i + 1, d.get("country"), (d.get("city") or "-")[:16], d.get("hosting"),
            d.get("proxy"), (d.get("type") or "-")[:8],
            (d.get("asname") or "-")[:18], str(d.get("query"))[:7] + "***", time.time() - t0))
    except BaseException as ex:
        rows.append({"error": type(ex).__name__})
        print("%2d 请求失败 %s %.1fs" % (i + 1, type(ex).__name__, time.time() - t0))

ok = [d for d in rows if "error" not in d]
c = Counter(("机房/云" if d.get("hosting") else ("代理/VPN" if d.get("proxy") else "住宅")) for d in ok)
print("\n=== 出口性质分布（成功 %d / 尝试 %d，失败即死口 %d）" % (len(ok), N, N - len(ok)))
for k, v in c.most_common():
    print("   %-8s %2d 个  = %.0f%%" % (k, v, 100.0 * v / max(1, len(ok))))
print("   死口/超时 %d 个 = %.0f%%" % (N - len(ok), 100.0 * (N - len(ok)) / N))
asnames = Counter(str(d.get("asname")) for d in ok)
print("=== ASN 构成")
for k, v in asnames.most_common(10):
    print("   %-16s %d" % (k, v))
json.dump(rows, open(r"C:\Users\AQ28n\Desktop\_1208\ab\exit_census.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("明细存 ab/exit_census.json")

"""第二刀的判据（裸 HTTP，不开浏览器，几十秒）：
   同一 session 先打首页（200）再打 /address/，看挑战是否还出现；
   对照：同一 session 直接打 /address/。
用 requests 只能看 CF 的「路径规则 + cookie 摊薄」趋势，真结论仍要浏览器复测。"""
import re
import sqlite3
import sys
import time

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208\mod")
import engine_spf as spf  # noqa: E402

DB = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
con = sqlite3.connect("file:///" + DB.replace("\\", "/") + "?mode=ro", uri=True)
st = dict(con.execute("select key, value from settings"))
addrs = [r[0] for r in con.execute("select address from addresses order by id limit 6")]
con.close()
tmpl, pw = st["proxy"], st["proxy_pass"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36")


def mk(sid):
    p = tmpl.replace("{session}", sid)
    host = p.split("://", 1)[1]
    if "@" not in host:
        p = p.split("://", 1)[0] + "://" + pw + "@" + host
    return {"http": p, "https": p}


def famof(body):
    fam, _ = spf.fam_of(body)
    return fam


def hit(s, url, prox, label):
    t0 = time.time()
    try:
        r = s.get(url, proxies=prox, timeout=30)
        b = r.text or ""
        print("   %-14s http=%s bytes=%-6d fam=%s cookies=%d %.1fs" %
              (label, r.status_code, len(b), famof(b), len(s.cookies), time.time() - t0))
        return r.status_code, famof(b)
    except BaseException as ex:
        print("   %-14s FAIL %s" % (label, type(ex).__name__))
        return None, "FAIL"


print("=== 对照：直接打地址页（sid 5001-5003）")
for i, a in enumerate(addrs[:3]):
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    print(" addr:", a)
    hit(s, spf.build_url(a), mk(str(5001 + i)), "address直接")

print("=== 实验：同 session 同出口先首页再地址页（sid 9101-9103）")
for i, a in enumerate(addrs[3:6]):
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    prox = mk(str(9101 + i))
    print(" addr:", a)
    hit(s, "https://www.searchpeoplefree.com/", prox, "首页预热")
    hit(s, "https://www.searchpeoplefree.com/about-us", prox, "第二页")
    time.sleep(2)
    hit(s, spf.build_url(a), prox, "地址页(预热后)")

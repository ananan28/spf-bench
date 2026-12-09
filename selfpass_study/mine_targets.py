# -*- coding: utf-8 -*-
"""裸 HTTP（走同一条住宅代理）挖 SPF 真靶子：sitemap -> group 索引 -> people 子图 -> /find/<first>-<last>
不碰 1207，只是准备靶子。输出 targets.json（含 listing 与 name 两类）。
"""
import io
import json
import os
import re
import sys
import gzip
import time
import random
import socket
import base64
import urllib.request as U

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))

PH = "98.98.176.182"
PP = 1080
PU = "QMhwzRMYO2Y7-region-US-sid-SPFR%s-t-30"
PW = "uLN9GQyYzLdL"
BASE = "https://www.searchpeoplefree.com"


def opener(sid):
    p = "http://%s:%s@%s:%d" % (PU % sid, PW, PH, PP)
    return U.build_opener(U.ProxyHandler({"http": p, "https": p}))


def get(op, url, timeout=25):
    req = U.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                              "(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
                                   "Accept": "text/html,application/xhtml+xml,*/*", "Accept-Encoding": "gzip"})
    t0 = time.time()
    try:
        with op.open(req, timeout=timeout) as r:
            raw = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            return r.status, raw, round(time.time() - t0, 2)
    except Exception as e:
        return -1, (str(e)[:120]).encode(), round(time.time() - t0, 2)


def main():
    op = opener(str(random.randint(100000, 999999)))
    st, body, dt = get(op, BASE + "/sitemap.xml")
    print("首页 sitemap.xml ->", st, len(body), dt, "s")
    if st != 200:
        print("前 200 字:", body[:200])
        return
    locs = re.findall(r"<loc>(.*?)</loc>", body.decode("utf-8", "replace"))
    print("子索引 %d 个" % len(locs))
    grp = [l for l in locs if "addrindex" not in l]
    print("people 组索引 %d 个，抓前 3 个" % len(grp))
    subs = []
    for g in grp[:3]:
        st2, b2, dt2 = get(op, g)
        ls = re.findall(r"<loc>(.*?)</loc>", b2.decode("utf-8", "replace"))
        print("  %s -> %d 片 (%s)" % (g.split("/")[-1], len(ls), st2))
        subs += ls
        if len(subs) > 6:
            break
    listings = []
    for s in subs[:4]:
        st3, b3, dt3 = get(op, s)
        ls = re.findall(r"<loc>(.*?)</loc>", b3.decode("utf-8", "replace"))
        print("  片 %s -> %d 条 /find (%s %s)" % (s.split("/")[-1], len(ls), st3, dt3))
        listings += ls
        if len(listings) > 400:
            break
    lst = [u for u in listings if re.search(r"/find/[a-z0-9][a-z0-9\-]*$", u)]
    print("列表页靶子 %d 条" % len(lst))
    random.shuffle(lst)
    out = lst[:120]
    json.dump(out, open(os.path.join(HERE, "targets.json"), "w"), indent=0)
    for x in out[:6]:
        print(" ", x)


if __name__ == "__main__":
    main()

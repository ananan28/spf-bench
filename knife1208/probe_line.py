"""最便宜的判据：裸 HTTP 走代理，不开浏览器。几十秒定性线路是否可用、CF 是否直接硬拦。
URL 用生产函数 build_url 生成，不自己拼。"""
import re
import sqlite3
import sys
import time

import requests

sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208\mod")
import engine_spf as spf  # noqa: E402

DB = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
con = sqlite3.connect("file:///" + DB.replace("\\", "/") + "?mode=ro", uri=True)
st = dict(con.execute("select key, value from settings"))
fails = [r[0] for r in con.execute(
    "select address from addresses where status='failed' order by id limit 4")]
con.close()
tmpl, pw = st.get("proxy", ""), st.get("proxy_pass", "")
print("proxy template len=%d sid_placeholder=%s pass_len=%d" %
      (len(tmpl), "{session}" in tmpl, len(pw)))
print("max_attempts=%s concurrency=%s solve_captcha=%s spf_headless=%s hide=%s nav_stop=%s" %
      (st.get("max_attempts"), st.get("concurrency"), st.get("solve_captcha"),
       st.get("spf_headless"), st.get("spf_hide_window"), st.get("nav_stop")))

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36")
S = requests.Session()
S.headers.update({"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})


def mk(sid):
    p = tmpl.replace("{session}", sid)
    host = p.split("://", 1)[1]
    if "@" not in host:
        p = p.split("://", 1)[0] + "://" + pw + "@" + host
    return {"http": p, "https": p}


def probe(sid, url, label):
    t0 = time.time()
    try:
        r = S.get(url, proxies=mk(sid), timeout=35, allow_redirects=True)
        body = r.text or ""
        fam, mark = spf.fam_of(body)
        print("%-26s http=%s bytes=%d fam=%s %.1fs" %
              (label, r.status_code, len(body), fam, time.time() - t0))
        return fam
    except BaseException as ex:
        print("%-26s FAIL %s %s %.1fs" %
              (label, type(ex).__name__, str(ex)[:110], time.time() - t0))
        return None


probe("7001", "https://www.searchpeoplefree.com/", "home")
for i, a in enumerate(fails):
    u = spf.build_url(a)
    print("   url%d = %s" % (i, (u or "")[:110]))
    if u:
        probe(str(7101 + i), u, "addr%d" % i)
print("addr samples:", len(fails))

# -*- coding: utf-8 -*-
"""批量站点探针 v1：同一把中继打各站主页，只报状态/字节/挑战标志，不报任何内容细节。
阳性对照 = SPF 主页（已知能通 200）。"""
import os
import re
import sqlite3
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
RO2 = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"

sys.path.insert(0, os.path.join(HERE, "mod"))
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402

con = sqlite3.connect(RO2)
st = dict(con.execute("select key, value from settings"))
con.close()
fps.DB_PATH = core.DB_PATH = RO2

relay = core.start_relay(fps._sticky_template(st.get("proxy", "") or ""), st.get("proxy_pass", "") or "", "probe3")
server = relay.server.split("://")[-1]
opener = urllib.request.build_opener(urllib.request.ProxyHandler(
    {"http": "http://" + server, "https": "http://" + server}))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}

CHAL = re.compile(r"just a moment|cf-chl|checking your browser|captcha|access denied|attention required|enable javascript|robot", re.I)

SITES = [
    ("SPF(对照)", "https://www.searchpeoplefree.com/"),
    ("ThatsThem", "https://thatsthem.com/"),
    ("FamilyTreeNow", "https://www.familytreenow.com/"),
    ("USPhoneBook", "https://www.usphonebook.com/"),
    ("ClustrMaps", "https://clustrmaps.com/"),
    ("Whitepages", "https://www.whitepages.com/"),
    ("ZabaSearch", "https://www.zabasearch.com/"),
    ("Radaris", "https://radaris.com/"),
    ("Nuwber", "https://nuwber.com/"),
]


def get(url, tries=2, timeout=20):
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with opener.open(req, timeout=timeout) as r:
                body = r.read(120000).decode("utf-8", "replace")
                return r.status, len(body), body
        except urllib.error.HTTPError as e:
            return e.code, 0, ""
        except Exception as e:
            last = e
            time.sleep(1)
    return None, 0, str(last)[:80]


print("=== 主页可达性矩阵（经代理）===")
for name, url in SITES:
    code, size, body = get(url)
    if code is None:
        print("%-14s 不通  %s" % (name, body))
        continue
    chal = "挑战/拦截" if (isinstance(body, str) and CHAL.search(body)) else "-"
    print("%-14s HTTP=%s 字节=%d 拦截=%s" % (name, code, size, chal))

# -*- coding: utf-8 -*-
"""探针 v4：USPhoneBook 真 POST /address-search；Whitepages GET /search/address。
只打印状态/字节/结果特征计数/号码形状计数，不打印人名电话。"""
import http.cookiejar
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
RO2 = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
ADDR = "101 Cherokee Trl, Alvarado, TX 76009"
SCR = os.path.join(HERE, "ab")

sys.path.insert(0, os.path.join(HERE, "mod"))
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402

con = sqlite3.connect(RO2)
st = dict(con.execute("select key, value from settings"))
con.close()
fps.DB_PATH = core.DB_PATH = RO2

relay = core.start_relay(fps._sticky_template(st.get("proxy", "") or ""), st.get("proxy_pass", "") or "", "probe6")
server = relay.server.split("://")[-1]
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": "http://" + server, "https": "http://" + server}),
    urllib.request.HTTPCookieProcessor(cj))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}


def report(name, body):
    feats = {}
    for pat, tag in [(r"showing\s+[\d,]+", "showing"), (r"[\d,]+ results?", "results"),
                     (r"no results|nothing found|no records|no one found", "no-results")]:
        feats[tag] = len(re.findall(pat, body, re.I))
    feats["人页类链接"] = len(re.findall(r'href="([^"]*(?:person|people|profile|/p/|/name/)[^"]*)"', body, re.I))
    feats["电话形状"] = len(re.findall(r"\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}", body))
    feats["paywall词"] = len(re.findall(r"premium|unlock|subscribe|upgrade", body, re.I))
    print("  %s -> 字节=%d %s" % (name, len(body), feats))


# ---- USPhoneBook POST ----
code, form = None, ""
for _ in range(3):
    try:
        req = urllib.request.Request("https://www.usphonebook.com/address-search", headers=UA)
        with opener.open(req, timeout=25) as r:
            form = r.read().decode("utf-8", "replace")
            code = r.status
        break
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception:
        time.sleep(2)
print("USPhoneBook 表单页 HTTP=%s" % code)
m = re.search(r'name="_token" value="([^"]+)"', form)
if not m:
    print("  拿不到 _token，停")
else:
    data = urllib.parse.urlencode({"_token": m.group(1), "searchType": "address",
                                   "heroInput": ADDR}).encode()
    for _ in range(3):
        try:
            req = urllib.request.Request("https://www.usphonebook.com/address-search",
                                         data=data, headers=UA)
            with opener.open(req, timeout=30) as r:
                body = r.read().decode("utf-8", "replace")
                code = r.status
            break
        except urllib.error.HTTPError as e:
            code, body = e.code, ""
        except Exception:
            time.sleep(2)
    print("USPhoneBook POST 结果 HTTP=%s" % code)
    if isinstance(body, str) and body:
        with open(os.path.join(SCR, "site_uspb2.html"), "w", encoding="utf-8") as f:
            f.write(body)
        report("USPhoneBook POST", body)

# ---- Whitepages GET ----
wp = ("https://www.whitepages.com/search/address?street=" + urllib.parse.quote("101 Cherokee Trl")
      + "&city=Alvarado&state=TX&zip=76009")
code, body = None, ""
for _ in range(3):
    try:
        req = urllib.request.Request(wp, headers=UA)
        with opener.open(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
            code = r.status
        break
    except urllib.error.HTTPError as e:
        code, body = e.code, ""
    except Exception:
        time.sleep(2)
print("Whitepages GET 结果 HTTP=%s" % code)
if isinstance(body, str) and body:
    with open(os.path.join(SCR, "site_wp2.html"), "w", encoding="utf-8") as f:
        f.write(body)
    report("Whitepages GET", body)

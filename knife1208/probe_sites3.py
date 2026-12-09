# -*- coding: utf-8 -*-
"""探针 v3：细看 USPhoneBook / Whitepages 两个 200 页面是真结果还是表单。
只打印结构统计与字段标签，不打印任何人名电话地址。"""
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

relay = core.start_relay(fps._sticky_template(st.get("proxy", "") or ""), st.get("proxy_pass", "") or "", "probe5")
server = relay.server.split("://")[-1]
opener = urllib.request.build_opener(urllib.request.ProxyHandler(
    {"http": "http://" + server, "https": "http://" + server}))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}


def get(url, tries=2, timeout=25):
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with opener.open(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, ""
        except Exception:
            time.sleep(1)
    return None, ""


def analyze(name, url, path):
    code, body = get(url)
    if code != 200:
        print("%s: HTTP=%s 到此为止" % (name, code))
        return
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)
    print("== %s == 字节=%d" % (name, len(body)))
    # 结果页特征
    for pat, tag in [(r"showing\s+[\d,]+", "showing-N"), (r"[\d,]+ results?", "results-N"),
                     (r"we found", "we-found"), (r"no results|nothing found|no records", "no-results")]:
        m = re.findall(pat, body, re.I)
        print("  特征[%s]: %d 处" % (tag, len(m)))
    # 表单
    forms = re.findall(r"<form[^>]*>", body)
    for f in forms[:5]:
        act = re.search(r'action="([^"]*)"', f)
        ins = re.findall(r'<input[^>]*name="([^"]+)"', body[max(0, body.find(f)):body.find(f) + 4000])
        print("  表单 action=%s inputs=%s" % (act.group(1) if act else "?", ins[:8]))
    # 人页链接类
    plink = re.findall(r'href="([^"]*(?:person|people|profile|/p/|/name/)[^"]*)"', body, re.I)
    print("  人页类链接: %d 个" % len(plink))
    # 号码：只统计
    digits = re.findall(r"\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}", body)
    print("  电话号码形状命中: %d 个" % len(digits))
    # 号码旁边的标签（Home/Mobile/Landline 等），只打标签
    labels = re.findall(r"\b(home|mobile|landline|cell|phone|wireless|tel)\b", body, re.I)
    from collections import Counter
    print("  电话类标签词频:", dict(Counter(x.lower() for x in labels)))
    # 付费墙特征
    for pat, tag in [(r"premium|unlock|subscribe|upgrade", "paywall词"),
                     (r"datadome", "datadome")]:
        print("  [%s]: %d 处" % (tag, len(re.findall(pat, body, re.I))))


analyze("USPhoneBook", "https://www.usphonebook.com/address-search?address=" + urllib.parse.quote(ADDR),
        os.path.join(SCR, "site_uspb.html"))
analyze("Whitepages", "https://www.whitepages.com/reverse-address",
        os.path.join(SCR, "site_wp.html"))

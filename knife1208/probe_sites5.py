# -*- coding: utf-8 -*-
"""探针 v5：
1) Whitepages 地址详情页直拼 GET（urllib）
2) USPhoneBook 无头 Chrome 渲染 GET /address-search?heroInput=...
3) ThatsThem 从首页挖地址查询参数后无头渲染
只打印状态/字节/结果特征计数，不打印人名电话。"""
import os
import re
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
RO2 = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
ADDR = "101 Cherokee Trl, Alvarado, TX 76009"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROF = os.path.join(os.environ.get("TEMP", r"C:\Users\AQ28n\AppData\Local\Temp"), "uc_probe5")
SCR = os.path.join(HERE, "ab")

sys.path.insert(0, os.path.join(HERE, "mod"))
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402

con = sqlite3.connect(RO2)
st = dict(con.execute("select key, value from settings"))
con.close()
fps.DB_PATH = core.DB_PATH = RO2

relay = core.start_relay(fps._sticky_template(st.get("proxy", "") or ""), st.get("proxy_pass", "") or "", "probe7")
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


def dump(url, budget=25000):
    args = [CHROME, "--headless=new", "--dump-dom",
            "--user-data-dir=" + PROF, "--proxy-server=" + server,
            "--no-first-run", "--no-default-browser-check",
            "--virtual-time-budget=%d" % budget, url]
    try:
        r = subprocess.run(args, capture_output=True, timeout=90)
        return r.stdout.decode("utf-8", "replace")
    except Exception as e:
        return "EXC:" + str(e)[:60]


def report(name, body, path=None):
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
    feats = {
        "showing": len(re.findall(r"showing\s+[\d,]+", body, re.I)),
        "results": len(re.findall(r"[\d,]+ results?", body, re.I)),
        "no-res": len(re.findall(r"no results|nothing found|no records|no one found", body, re.I)),
        "人页链接": len(re.findall(r'href="[^"]*(?:person|people|profile|/p/|/name/)[^"]*"', body, re.I)),
        "电话形状": len(re.findall(r"\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}", body)),
        "paywall": len(re.findall(r"premium|unlock|subscribe|upgrade", body, re.I)),
    }
    print("  %s -> 字节=%d %s" % (name, len(body), feats))


# 1) Whitepages 地址详情页
slug = "101-Cherokee-Trl-Alvarado-TX-76009"
code, body = get("https://www.whitepages.com/address/" + slug)
print("Whitepages /address/slug HTTP=%s" % code)
if isinstance(body, str) and body:
    report("Whitepages 地址页", body, os.path.join(SCR, "site_wp3.html"))

# 2) USPhoneBook 无头渲染
u2 = "https://www.usphonebook.com/address-search?heroInput=" + urllib.parse.quote(ADDR)
h2 = dump(u2, budget=30000)
print("USPhoneBook 无头渲染:", "EXC" if h2.startswith("EXC:") else "ok")
if not h2.startswith("EXC:") and h2:
    report("USPhoneBook 渲染页", h2, os.path.join(SCR, "site_uspb3.html"))

# 3) ThatsThem 挖参数 + 无头渲染
code, tt = get("https://thatsthem.com/")
print("ThatsThem 首页 HTTP=%s" % code)
q = "?"
if isinstance(tt, str) and tt:
    m = re.search(r'action="([^"]*address[^"]*)"', tt, re.I)
    if m:
        q = " " + (m.group(1) if m.group(1).startswith("http") else "https://thatsthem.com" + m.group(1))
    else:
        q = " /reverse-address-lookup"
    ins = re.findall(r'<input[^>]*name="([^"]+)"', tt)
    print("ThatsThem 输入框:", ins[:10])
u3 = "https://thatsthem.com/reverse-address-lookup?address=" + urllib.parse.quote(ADDR)
h3 = dump(u3, budget=45000)
print("ThatsThem 无头渲染:", "EXC" if h3.startswith("EXC:") else "ok")
if not h3.startswith("EXC:") and h3:
    report("ThatsThem 渲染页", h3, os.path.join(SCR, "site_tt.html"))

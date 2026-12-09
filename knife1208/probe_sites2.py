# -*- coding: utf-8 -*-
"""批量站点探针 v2：对主页能通的站，挖地址反查入口表单，试抓地址页。
输出只有状态/字节/链接计数，不含人名电话。"""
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
PROF = os.path.join(os.environ.get("TEMP", r"C:\Users\AQ28n\AppData\Local\Temp"), "uc_probe2")

sys.path.insert(0, os.path.join(HERE, "mod"))
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402

con = sqlite3.connect(RO2)
st = dict(con.execute("select key, value from settings"))
con.close()
fps.DB_PATH = core.DB_PATH = RO2

relay = core.start_relay(fps._sticky_template(st.get("proxy", "") or ""), st.get("proxy_pass", "") or "", "probe4")
server = relay.server.split("://")[-1]
opener = urllib.request.build_opener(urllib.request.ProxyHandler(
    {"http": "http://" + server, "https": "http://" + server}))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}
CHAL = re.compile(r"just a moment|cf-chl|checking your browser|access denied|attention required|enable javascript|robot check", re.I)

SITES = [
    ("ThatsThem", "https://thatsthem.com/"),
    ("USPhoneBook", "https://www.usphonebook.com/"),
    ("Whitepages", "https://www.whitepages.com/"),
    ("ClustrMaps", "https://clustrmaps.com/"),
]


def get(url, tries=2, timeout=20):
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with opener.open(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, ""
        except Exception as e:
            last = e
            time.sleep(1)
    return None, str(last)[:80]


def dump(url, budget=20000):
    args = [CHROME, "--headless=new", "--dump-dom",
            "--user-data-dir=" + PROF, "--proxy-server=" + server,
            "--no-first-run", "--no-default-browser-check",
            "--virtual-time-budget=%d" % budget, url]
    try:
        r = subprocess.run(args, capture_output=True, timeout=60)
        return r.stdout.decode("utf-8", "replace")
    except Exception as e:
        return "EXC:" + str(e)[:60]


for name, home in SITES:
    print("===== %s =====" % name)
    code, body = get(home)
    if not isinstance(body, str):
        print("  主页: %s %s" % (code, body))
        continue
    chal = "挑战" if CHAL.search(body) else "无挑战标志"
    print("  主页: HTTP=%s 字节=%d %s" % (code, len(body), chal))
    # 找地址反查入口：表单 + 带 address/search 的链接
    forms = re.findall(r"<form[^>]*>", body)
    cand = set()
    for f in forms[:6]:
        act = re.search(r'action="([^"]+)"', f)
        if act and re.search(r"address", act.group(1), re.I):
            cand.add(act.group(1))
    for h in re.findall(r'href="([^"]+)"', body):
        if re.search(r"address", h, re.I):
            cand.add(h)
    print("  地址类入口(前8):", list(cand)[:8] or "没找到")

    # 候选地址页 URL：入口 + 地址参数
    tries = []
    for c in cand:
        c = c if c.startswith("http") else home.rstrip("/") + c
        tries.append(c)
    tries += [
        home.rstrip("/") + "/address-search?address=" + urllib.parse.quote(ADDR),
        home.rstrip("/") + "/search/address?street=101+Cherokee+Trl&city=Alvarado&state=TX&zip=76009",
        home.rstrip("/") + "/address?address=" + urllib.parse.quote(ADDR),
    ]
    seen = set()
    last_bad = None
    for u in tries[:4]:
        if u in seen:
            continue
        seen.add(u)
        code, b2 = get(u, tries=1, timeout=20)
        if code is None:
            print("  试 %s -> 不通 %s" % (u[:70], b2[:60]))
            last_bad = u
            continue
        if isinstance(b2, str):
            flag = "挑战" if CHAL.search(b2) else "-"
            print("  试 %s -> HTTP=%s 字节=%d %s" % (u[:70], code, len(b2), flag))
            if code == 200 and len(b2) > 3000 and not CHAL.search(b2):
                print("    tel:链接数=%d" % len(re.findall(r"tel:", b2)))
                last_bad = None
                break
            last_bad = u
        else:
            print("  试 %s -> HTTP=%s" % (u[:70], code))
            last_bad = u
    # 若 urllib 全败，用无头 Chrome 补一次最像的入口
    if last_bad:
        h = dump(last_bad)
        if h.startswith("EXC:"):
            print("  无头补抓: %s -> %s" % (last_bad[:60], h))
        else:
            print("  无头补抓: %s -> 字节=%d 挑战=%s" % (last_bad[:60], len(h),
                  "是" if CHAL.search(h) else "否"))

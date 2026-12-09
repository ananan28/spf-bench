# -*- coding: utf-8 -*-
"""一次性探针 v2：无头 Chrome 走代理抓 SPF 列表页 + 第一个人页，找房子价值类字段。
只打印字段标签/金额/键名，不打印人名电话。"""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
RO2 = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
ADDR = sys.argv[1] if len(sys.argv) > 1 else "101 Cherokee Trl, Alvarado, TX 76009"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROF = os.path.join(os.environ.get("TEMP", r"C:\Users\AQ28n\AppData\Local\Temp"), "uc_probehv")

sys.path.insert(0, os.path.join(HERE, "mod"))
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402
import engine_spf as spf  # noqa: E402

con = sqlite3.connect(RO2)
st = dict(con.execute("select key, value from settings"))
con.close()
fps.DB_PATH = core.DB_PATH = RO2

relay = core.start_relay(fps._sticky_template(st.get("proxy", "") or ""), st.get("proxy_pass", "") or "", "view1")
server = relay.server.split("://")[-1]

SRC_PROF = os.path.join(os.environ.get("TEMP", r"C:\Users\AQ28n\AppData\Local\Temp"), "uc_spfview")
if os.path.exists(PROF):
    shutil.rmtree(PROF, ignore_errors=True)
try:
    shutil.copytree(SRC_PROF, PROF, ignore_dangling_symlinks=True,
                    ignore=shutil.ignore_patterns("Singleton*", "*.tmp", "Crashpad"))
except OSError as e:
    print("复制窗口 profile 失败（继续用干净 profile）:", str(e)[:80])


def dump(url, tag, budget=15000, timeout=90):
    args = [CHROME, "--headless=new", "--dump-dom",
            "--user-data-dir=" + PROF, "--proxy-server=" + server,
            "--no-first-run", "--no-default-browser-check",
            "--virtual-time-budget=%d" % budget, url]
    try:
        r = subprocess.run(args, capture_output=True, timeout=timeout)
        html = r.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return ""
    print("%s 字节=%d 挑战=%s" % (tag, len(html),
          "是" if re.search(r"just a moment|cf_chl|checking your browser", html, re.I) else "否"), flush=True)
    return html


import time as _t
h1 = dump(spf.SPF_HOST + "/", "主页")
url = spf.build_url(ADDR)
html = ""
for i in range(3):
    html = dump(url, "列表页#%d" % (i + 1), budget=60000, timeout=150)
    if re.search(spf.H2, html):
        break
    _t.sleep(15)

links = re.findall(spf.H2, html)
print("人页链接数:", len(links))
m = spf.SHOW_TOTAL.search(html) or spf.SHOW.search(html)
print("Showing:", m.group(0) if m else "没找到")

if not links:
    print("列表页没人页链接，探针到此。")
    sys.exit(0)

phtml = ""
purl = "https://www.searchpeoplefree.com" + links[0][0]
for i in range(3):
    phtml = dump(purl, "人页#%d" % (i + 1), budget=60000, timeout=150)
    if re.search(spf.LD, phtml, re.S) or "value" in phtml.lower():
        break
    _t.sleep(15)
text = re.sub(spf.TAG, " ", phtml)
text = re.sub(r"\s+", " ", text)

pat = re.compile(
    r".{0,50}(estimated|home|property|tax|mortgage|assessed|valuation|value|price|worth|est\.?)\s*(value|price|worth)?[\"':> ]{1,10}\$?\d[\d,]{2,}",
    re.I)
flat = set()
for h in pat.finditer(text):
    frag = h.group(0).strip()
    # 只保留含金额的，且洗掉可能夹带的人名（金额前后 50 字符内的内容只留关键词+金额）
    m2 = re.search(r"(estimated|home|property|tax|mortgage|assessed|valuation|value|price|worth)[\"':> ]{0,10}\$?\d[\d,]{2,}", frag, re.I)
    if m2:
        flat.add(m2.group(0)[:80])
print("价值类字段+金额 命中:", len(flat))
for s in sorted(flat)[:15]:
    print("  ", s)
print("美元金额出现总次数:", len(re.findall(r"\$\d[\d,]{2,}", text)))
print("含 value/price/estimated 等字样的文本片段（无金额）:")
lbl = set()
for h in re.finditer(r"(estimated\s*value|home\s*value|property\s*value|market\s*value|assessed\s*value|tax\s*value|valuation|net\s*worth)", text, re.I):
    lbl.add(h.group(0).lower())
print("  ", sorted(lbl) if lbl else "无")

ld = re.search(spf.LD, phtml, re.S)
if ld:
    try:
        j = json.loads(ld.group(1))
        print("ld+json 键:", list(j.keys()) if isinstance(j, dict) else type(j).__name__)
    except Exception:
        print("ld+json 解析失败")
else:
    print("人页无 ld+json")

shutil.rmtree(PROF, ignore_errors=True)

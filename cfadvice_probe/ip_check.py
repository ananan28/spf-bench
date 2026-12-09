"""出口 IP 体检：经生产库代理连 ip-api.com 与 ipinfo.io，只报 ASN 类型/风险，不打印 IP 与凭证。"""
import json
import sqlite3
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DB = r"C:\Users\AQ28n\Desktop\127\tps_data.db"

con = sqlite3.connect(DB)
cur = con.cursor()
s = dict(cur.execute("SELECT key, value FROM settings"))
con.close()
proxy_url = (s.get("proxy") or "").strip()
proxy_pass = (s.get("proxy_pass") or "").strip()
if not proxy_url:
    print("没有 proxy 设置")
    sys.exit(1)
# proxy 可能带 user:pass 或需要 proxy_pass 拼接，全部走环境变量形式给 urllib
import urllib.parse
from urllib.request import ProxyHandler, build_opener

if proxy_pass and proxy_url and "://" in proxy_url and "@" not in proxy_url:
    u = urllib.parse.urlsplit(proxy_url)
    proxy_url = "%s://%s:%s@%s:%s" % (u.scheme, u.username or proxy_pass.split(":")[0],
                                      u.password or (proxy_pass.split(":", 1)[1] if ":" in proxy_pass else ""),
                                      u.hostname, u.port)
opener = build_opener(ProxyHandler({"http": proxy_url, "https": proxy_url}))


def fetch(url, tries=2):
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            return json.loads(opener.open(req, timeout=20).read().decode())
        except Exception as e:
            last = e
    return {"err": str(last)}


out = []
for i in range(4):
    d = fetch("http://ip-api.com/json?fields=status,country,regionName,city,as,org,proxy,hosting,mobile,timezone")
    if "err" in d:
        out.append({"err": d["err"]})
        continue
    d2 = fetch("https://ipinfo.io/json")
    asn = (d2.get("org") or "") if isinstance(d2, dict) else ""
    out.append({
        "country": d.get("country"), "region": d.get("regionName"), "city": d.get("city"),
        "as": d.get("as"), "org": d.get("org"), "proxy": d.get("proxy"), "hosting": d.get("hosting"),
        "mobile": d.get("mobile"), "timezone": d.get("timezone"), "ipinfo_org": asn,
    })

for i, o in enumerate(out):
    if "err" in o:
        print("出口%d: 请求失败 %s" % (i + 1, o["err"]))
        continue
    kind = "住宅ISP" if not o["hosting"] else "机房/HOSTING"
    if o["mobile"]:
        kind = "移动网络"
    print("出口%d: %s %s %s | 类型=%s | as=%s | org=%s | ipinfo_org=%s | 时区=%s"
          % (i + 1, o["country"], o["region"], o["city"], kind, o["as"], o["org"], o["ipinfo_org"], o["timezone"]))

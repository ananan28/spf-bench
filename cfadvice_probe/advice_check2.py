"""建议验证：①出口粘性与请求频率（ip_geo 时间线，只报计数）②原生 urllib 走生产代理直连 SPF 对照。"""
import re
import sqlite3
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SMOKE_DB = r"C:\Users\AQ28n\Desktop\_1208\smoke\tps_data.db"
PROD_DB = r"C:\Users\AQ28n\Desktop\127\tps_data.db"


def say(x):
    print(x)


# ---------- ① 出口粘性与频率 ----------
con = sqlite3.connect(SMOKE_DB)
cur = con.cursor()
rows = cur.execute("SELECT ip, ts FROM ip_geo WHERE ip IS NOT NULL ORDER BY ts").fetchall()
con.close()
say("== 冒烟库出口时间线（%d 条记录，只报计数）==" % len(rows))
if rows:
    ips = [r[0] for r in rows]
    uniq = set(ips)
    say("  不同出口数 = %d" % len(uniq))
    # 最大连续同出口段
    best = cur_run = 1
    for i in range(1, len(ips)):
        if ips[i] == ips[i - 1]:
            cur_run += 1
            best = max(best, cur_run)
        else:
            cur_run = 1
    say("  最长连续同出口 = %d 条" % best)
    # 换出口次数
    swaps = sum(1 for i in range(1, len(ips)) if ips[i] != ips[i - 1])
    say("  出口切换次数 = %d" % swaps)
    # 时间跨度与频率
    t0, t1 = rows[0][1], rows[-1][1]
    span = max(1, t1 - t0)
    say("  时间跨度 = %.1f 分钟，平均频率 = %.1f 次/分钟" % (span / 60, len(rows) * 60 / span))
    # 每分钟密度峰值
    buckets = {}
    for ip, ts in rows:
        buckets.setdefault(ts // 60, []).append(ip)
    peak = max(len(v) for v in buckets.values())
    say("  单分钟峰值 = %d 次" % peak)
    # 每出口使用次数分布（前5）
    from collections import Counter
    c = Counter(ips)
    say("  出口复用次数分布（次数:出口数）=%s" %
        sorted(Counter(c.values()).items()))

# ---------- ② 原生 urllib 对照 ----------
con = sqlite3.connect(PROD_DB)
cur = con.cursor()
s = dict(cur.execute("SELECT key, value FROM settings"))
con.close()
proxy_url = (s.get("proxy") or "").strip()
proxy_pass = (s.get("proxy_pass") or "").strip()
import urllib.parse
if proxy_pass and proxy_url and "://" in proxy_url and "@" not in proxy_url:
    u = urllib.parse.urlsplit(proxy_url)
    proxy_url = "%s://%s:%s@%s:%s" % (u.scheme, u.username or proxy_pass.split(":")[0],
                                      u.password or (proxy_pass.split(":", 1)[1] if ":" in proxy_pass else ""),
                                      u.hostname, u.port)
opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36")


def fetch_raw(url, tries=2, timeout=25):
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                       "Accept-Language": "en-US,en;q=0.9"})
            resp = opener.open(req, timeout=timeout)
            body = resp.read(200000).decode("utf-8", "replace")
            return resp.status, body
        except Exception as e:
            last = e
    return None, str(type(last).__name__) if last else "?"


say("== 原生 urllib（Python 标准库 TLS）走生产出口直连 SPF ==")
for url, tag in (( "https://www.searchpeoplefree.com/", "SPF 首页"),
                 ("https://api.ipify.org?format=json", "ipify 对照（证明代理本身通）")):
    st, body = fetch_raw(url)
    if st is None:
        say("  %s：请求失败（%s）" % (tag, body))
        continue
    snip = re.sub(r"\d{1,3}(?:\.\d{1,3}){3}", "[IP]", body).replace("\n", " ")[:160]
    if tag.startswith("SPF"):
        t = re.search(r"<title>(.*?)</title>", body, re.S)
        title = (t.group(1).strip()[:80] if t else "无")
        scrub = re.sub(r"\d{1,3}(?:\.\d{1,3}){3}", "[IP]", body)
        marks = [k for k in ("challenge-platform", "cf-turnstile", "Just a moment", "cf-chl")
                 if k in scrub]
        if st == 403 or marks:
            say("  %s：HTTP %d 标题=%s 盾特征=%s —— 判：撞盾/挑战页" % (tag, st, title, marks))
        elif st == 200 and len(body) > 3000:
            say("  %s：HTTP %d —— 判：正常落地" % (tag, st))
        else:
            say("  %s：HTTP %d —— 判：异常/空" % (tag, st))
    else:
        say("  %s：HTTP %d 内容=%s" % (tag, st, snip))

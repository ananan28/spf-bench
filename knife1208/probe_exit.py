"""出口预筛探针：不开浏览器，只用裸 HTTPS 请求，测同一批 sid 的两层信号。

L1 隧道存活 = 能不能出一个能用的出口（gstatic 204）
L2 站点口径 = searchpeoplefree 对这个出口答 200 还是 403/挑战

凭证只在运行时从他的库里读，绝不写进本文件、日志或 CSV。
用法: python probe_exit.py <条数> <并发>
"""
import concurrent.futures as cf
import json
import random
import re
import sqlite3
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
try:
    import requests
except BaseException as ex:
    print("NO_REQUESTS", ex)
    raise SystemExit(1)

DB = r"C:\Users\AQ28n\Desktop\_1208\ab\ab2_A_12道.db"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 24
LANES = int(sys.argv[2]) if len(sys.argv) > 2 else 8
PROBE_URL = "https://www.gstatic.com/generate_204"
SITE_URL = "https://www.searchpeoplefree.com/"
CHAL = re.compile(r"cf_chl_opt|Just a moment|_fd_hook_", re.I)

tmpl = dict(sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True).execute(
    "select key,value from settings"))["proxy"]
assert "{session}" in tmpl


def one(_):
    sid = "%09d" % random.randint(0, 999999999)
    url = tmpl.replace("{session}", sid)
    out = {"sid": sid}
    for tag, target, cap in (("l1", PROBE_URL, 4.0), ("l2", SITE_URL, 6.0)):
        t0 = time.time()
        try:
            r = requests.get(target, proxies={"http": url, "https": url}, timeout=cap,
                             allow_redirects=False,
                             headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                                                    "Chrome/141.0.0.0 Safari/537.36"})
            body = r.text[:4000] if r.status_code == 200 else ""
            out[tag] = {"code": r.status_code, "s": round(time.time() - t0, 2),
                        "chal": bool(CHAL.search(body)), "bytes": len(r.content)}
        except Exception as ex:
            out[tag] = {"code": None, "s": round(time.time() - t0, 2),
                        "err": type(ex).__name__, "chal": False, "bytes": 0}
    return out


t_start = time.time()
with cf.ThreadPoolExecutor(max_workers=LANES) as ex:
    res = list(ex.map(one, range(N)))
wall = round(time.time() - t_start, 1)

l1_dead = sum(1 for r in res if not (r["l1"].get("code") == 204 or r["l1"].get("code") == 200))
l2 = {}
for r in res:
    k = (r["l2"].get("code"), r["l2"].get("chal"))
    l2[k] = l2.get(k, 0) + 1
lat = sorted(x["l1"]["s"] for x in res)
lat2 = sorted(x["l2"]["s"] for x in res)
print("样本=%d 并发=%d 墙钟=%.1fs" % (len(res), LANES, wall))
print("L1 隧道不通: %d/%d = %.1f%%   用时 中位=%.2fs P90=%.2fs 最大=%.2fs"
      % (l1_dead, len(res), 100.0 * l1_dead / len(res), lat[len(lat) // 2],
         lat[int(len(lat) * .9)], lat[-1]))
print("L2 (code, 带挑战词) 分布:", json.dumps({str(k): v for k, v in sorted(l2.items(), key=lambda kv: -kv[1])}, ensure_ascii=False))
print("L2 用时 中位=%.2fs P90=%.2fs 最大=%.2fs" % (lat2[len(lat2) // 2], lat2[int(len(lat2) * .9)], lat2[-1]))
print("L1不通 且 L2也不通:", sum(1 for r in res if r["l1"].get("code") not in (200, 204)
                              and r["l2"].get("code") not in (200, 301, 302, 403)))
print("L1通 但 L2 超时/不通:", sum(1 for r in res if r["l1"].get("code") in (200, 204)
                              and r["l2"].get("code") is None))
with open(r"C:\Users\AQ28n\Desktop\_1208\ab\probe_exit.jsonl", "w", encoding="utf-8") as f:
    for r in res:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("WROTE ab/probe_exit.jsonl (无凭证)")

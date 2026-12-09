# -*- coding: utf-8 -*-
"""出口预筛（裸 HTTP，1 秒级）：同一 sid 问 SPF 靶页，看拒绝页里到底是哪种门。
关键：CF 的 403/429 正文里已经带 flow 线索 —— precursor(静默取证) vs orchestrate/chl_page+Turnstile(要挂件)。
如果裸 HTTP 就能分辨门型，就能"先挑软门出口再开浏览器"。
用法: python prescreen.py <样本数>
"""
import gzip
import json
import os
import random
import re
import string
import sys
import time
import urllib.request as U

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "https://www.searchpeoplefree.com"
PH, PP, PW = "98.98.176.182", 1080, "uLN9GQyYzLdL"
PUSER = "QMhwzRMYO2Y7-region-US-sid-%s-t-30"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 30
HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
       "Chrome/143.0.0.0 Safari/537.36", "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
       "Accept-Language": "en-US,en;q=0.9", "Accept-Encoding": "gzip"}


def sid():
    return "S" + "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(11))


def fetch(url, s):
    op = U.build_opener(U.ProxyHandler({"http": "http://%s:%s@%s:%d" % (PUSER % s, PW, PH, PP),
                                       "https": "http://%s:%s@%s:%d" % (PUSER % s, PW, PH, PP)}))
    t0 = time.time()
    try:
        with op.open(U.Request(url, headers=HDR), timeout=20) as r:
            b = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                try:
                    b = gzip.decompress(b)
                except Exception:
                    pass
            return r.status, b, round(time.time() - t0, 2), ""
    except U.HTTPError as e:
        b = b""
        try:
            b = e.read()
            if "gzip" in (e.headers.get("Content-Encoding") or ""):
                try:
                    b = gzip.decompress(b)
                except Exception:
                    pass
        except Exception:
            pass
        return e.code, b, round(time.time() - t0, 2), ""
    except Exception as e:
        return -1, b"", round(time.time() - t0, 2), type(e).__name__


def main():
    tg = json.load(open(os.path.join(HERE, "targets.json"), encoding="utf-8"))
    random.seed(777)
    random.shuffle(tg)
    out = []
    for i in range(N):
        s = sid()
        st, body, dt, err = fetch(tg[i], s)
        h = body.decode("utf-8", "replace")
        flow = "precursor" if "precursor" in h else ("turnstile" if ("orchestrate/chl_page" in h or
                "challenges.cloudflare.com" in h) else ("block1020" if "attention required" in h.lower() else
                ("data" if re.search(r"Showing\s+\d+\s*-|/find/[^/]+/[A-Z0-9]{8,}", h) else "other")))
        m = re.search(r'cRay[\'"]?\s*[:=]\s*[\'"]?([0-9a-f]{12,20})', h) or \
            re.search(r"cf-ray[^0-9a-f]*([0-9a-f]{12,20})", h, re.I)
        rec = {"i": i, "sid": s, "slug": tg[i].rsplit("/", 1)[-1], "st": st, "len": len(h), "dt": dt,
               "err": err, "flow": flow, "ray": m.group(1) if m else ""}
        out.append(rec)
        print("  %2d %-22s HTTP%-5s %7dB %5.2fs flow=%-10s %s" % (
            i, rec["slug"][:22], st, len(h), dt, flow, err), flush=True)
        time.sleep(0.4)
    json.dump(out, open(os.path.join(HERE, "prescreen.json"), "w"), indent=0)
    print("\n=== 裸 HTTP 门型分布（%d 个新出口）===" % N)
    for k in ("precursor", "turnstile", "block1020", "data", "other"):
        print("  %-10s %d" % (k, sum(1 for r in out if r["flow"] == k)))
    print("  状态码:", {s: sum(1 for r in out if r["st"] == s) for s in {r["st"] for r in out}})


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""出口能不能摸到 CF 的验证脚本：逐 sid 量「出口IP + 抓 challenges.cloudflare.com/turnstile/v0/api.js 成不成」。
不碰 1207 生产代码、不开浏览器；每条落盘一行，边跑边写。
凭证只在运行时从库里取，绝不写进本文件或输出。
用法: python -X utf8 cf_cdn_probe.py <输出jsonl> <条数>
"""
import json
import socket
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208\mod")
import sqlite3

import engine_tps182 as tps
import egress_ip as egress

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36")
URL = "https://challenges.cloudflare.com/turnstile/v0/api.js"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\AQ28n\Desktop\_1208\ab\cf_cdn_probe.jsonl"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 12

st = dict(sqlite3.connect(r"C:\Users\AQ28n\Desktop\_1208\ab\ab2_P.db").execute("select key,value from settings"))
TMPL, PW = st.get("proxy", ""), st.get("proxy_pass", "")


def fetch(up, url, timeout=15):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": up, "https": up}))
    t0 = time.time()
    try:
        r = op.open(urllib.request.Request(url, headers={"user-agent": UA}), timeout=timeout)
        body = r.read()
        return {"ok": True, "code": r.status, "bytes": len(body), "s": round(time.time() - t0, 1), "err": ""}
    except urllib.error.HTTPError as ex:
        return {"ok": False, "code": ex.code, "bytes": 0, "s": round(time.time() - t0, 1), "err": "HTTP%s" % ex.code}
    except Exception as ex:
        msg = str(ex)
        if PW:
            msg = msg.replace(PW, "***")
        kind = "SSLEOF" if "EOF occurred" in msg else ("TIMEOUT" if "timed out" in msg.lower() else type(ex).__name__)
        return {"ok": False, "code": 0, "bytes": 0, "s": round(time.time() - t0, 1), "err": kind}


def main():
    ok = bad = 0
    with open(OUT, "a", encoding="utf-8") as f:
        for i in range(N):
            sid = "Q%011d" % (int(time.time()) % 10**11 + i)
            up = tps.build_upstream_proxy(TMPL, PW, sid)
            g = ""
            try:
                r = egress.read_geo_via_proxy(up, 4.0)
                g = "%s|%s" % (r[0], r[1])
            except Exception as ex:
                g = "探针失败:%s" % type(ex).__name__
            a = fetch(up, URL)
            b = fetch(up, URL)
            row = {"t": round(time.time(), 1), "i": i, "exit": g, "first": a, "again": b,
                   "both_ok": bool(a["ok"] and b["ok"])}
            ok += 1 if a["ok"] else 0
            bad += 1 if not a["ok"] else 0
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            print("[%02d] 出口=%-30s 首次=%s%s %.1fs 二次=%s%s %.1fs" % (
                i, g, "OK" if a["ok"] else a["err"], a["bytes"], a["s"],
                "OK" if b["ok"] else b["err"], b["bytes"], b["s"]), flush=True)
    print("小计 成=%d 败=%d 败率=%.0f%%" % (ok, bad, 100.0 * bad / max(1, ok + bad)))


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
import json, os, re, ssl, string, sys, time, random
import urllib.request as U
D = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PH, PP, PWD = "98.98.176.182", 1080, "uLN9GQyYzLdL"
PUF = "QMhwzRMYO2Y7-region-US-sid-%s-t-30"
BASE = "https://www.searchpeoplefree.com"
S = random.SystemRandom()


def newsid(p):
    return p + "".join(S.choice(string.ascii_uppercase + string.digits) for _ in range(11))


def fetch(url, sid):
    pu = U.ProxyHandler({"http": "http://%s:%s@%s:%d" % (PUF % sid, PWD, PH, PP)})
    op = U.build_opener(pu, U.HTTPSHandler(context=ssl._create_unverified_context()))
    req = U.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
                                  "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                                  "Accept-Language": "en-US,en;q=0.9"})
    t0 = time.time()
    try:
        with op.open(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace"), round(time.time() - t0, 2)
    except U.HTTPError as e:
        try:
            b = e.read().decode("utf-8", "replace")
        except Exception:
            b = ""
        return e.code, b, round(time.time() - t0, 2)
    except Exception as e:
        return 0, type(e).__name__ + str(e)[:60], round(time.time() - t0, 2)


MARKS = ("attention required", "just a moment", "_cf_chl_opt", "turnstile", "/precursor/", "<form", 'name="q"', "search")
for path in ["/", "/find/john-smith", "/people/john-smith", "/phone/5551234567", "/sitemap.xml", "/api/v1/search"]:
    st, body, dt = fetch(BASE + path, newsid("Q"))
    low = str(body).lower()
    print("%-24s st=%-4s %5.2fs %7dB %s" % (path, st, dt, len(str(body)),
                                            ",".join(m for m in MARKS if m in low) or "-"), flush=True)
    if path == "/":
        open(os.path.join(D, "home.html"), "w", encoding="utf-8").write(str(body))

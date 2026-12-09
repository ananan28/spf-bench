# -*- coding: utf-8 -*-
"""不再猜分类：把 403 页面里的 CF 标记逐个统计，看真正的分野在哪。
用法: python marks.py <摇号数>
"""
import json, os, re, ssl, string, sys, time, random, threading, collections
import urllib.request as U
from concurrent.futures import ThreadPoolExecutor

N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
TH = int(sys.argv[2]) if len(sys.argv) > 2 else 5
D = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PH, PP, PWD = "98.98.176.182", 1080, "uLN9GQyYzLdL"
PUF = "QMhwzRMYO2Y7-region-US-sid-%s-t-30"
TARGETS = json.load(open(os.path.join(D, "targets.json"), encoding="utf-8"))
SRND = random.SystemRandom()
SEEN = set()
LP = os.path.join(D, "sid_ledger.txt")
if os.path.exists(LP):
    for ln in open(LP, encoding="utf-8"):
        SEEN.add(ln.split()[0])
LK = threading.Lock()

MARKS = {
    "precursor": r"/precursor/",
    "orchestrate": r"orchestrate",
    "api_js": r"turnstile/[^\"']*api\.js|/turnstile/v\d/",
    "render_explicit": r"render[\"']?\s*[:=]\s*[\"']?explicit",
    "chl_opt": r"_cf_chl_opt",
    "cTpl": r"cTpl",
    "md_field": r"\bid=[\"']cf-chl[^\"']*[\"']",
    "challenge_platform": r"challenge-platform",
    "ray_id": r"cf-ray",
    "data_plink": r"href=\"[^\"]*/find/[^\"/]+/[^\"/]+\"",
    "showing": r"Showing\s+\d+\s*-",
    "just_a_moment": r"just a moment",
    "checking_conn": r"Checking your connection",
    "attention": r"attention required",
}
RX = {k: re.compile(v, re.I) for k, v in MARKS.items()}


def new_sid(pre):
    while True:
        s = pre + "".join(SRND.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        with LK:
            if s not in SEEN:
                SEEN.add(s)
                open(LP, "a", encoding="utf-8").write("%s marks %s\n" % (s, int(time.time())))
                return s


def get(url, sid, ua):
    pu = U.ProxyHandler({"http": "http://%s:%s@%s:%d" % (PUF % sid, PWD, PH, PP)})
    op = U.build_opener(pu, U.HTTPSHandler(context=ssl._create_unverified_context()))
    req = U.Request(url, headers={"User-Agent": ua, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                                  "Accept-Language": "en-US,en;q=0.9", "Upgrade-Insecure-Requests": "1",
                                  "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document", "Sec-Fetch-Site": "none"})
    t0 = time.time()
    try:
        with op.open(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace"), round(time.time() - t0, 2), dict(r.headers)
    except U.HTTPError as e:
        try:
            b = e.read().decode("utf-8", "replace")
        except Exception:
            b = ""
        return e.code, b, round(time.time() - t0, 2), dict(e.headers)
    except Exception as e:
        return 0, "", round(time.time() - t0, 2), {"err": type(e).__name__}


UA_CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"


def roll(i):
    sid = new_sid("M")
    st, body, dt, hd = get(TARGETS[i % len(TARGETS)], sid, UA_CHROME)
    hits = [k for k, r in RX.items() if r.search(body)]
    rec = {"i": i, "sid": sid, "st": st, "s": dt, "kb": len(body) // 1024, "marks": hits,
           "server": hd.get("server", ""), "cf_ray": (hd.get("cf-ray") or "")[:20], "cookies": ";".join(
               c.split(";")[0].split("=")[0] for c in (hd.get("set-cookie") or "").split(", "))[:120]}
    with LK:
        open(os.path.join(D, "marks.jsonl"), "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
        if i in (0, 1):
            open(os.path.join(D, "mark_sample_%d.html" % i), "w", encoding="utf-8").write(body)
    print("%2d %s st=%-4s %5.2fs %-6dKB %s" % (i, sid, st, dt, len(body) // 1024, ",".join(hits) or "-"), flush=True)
    return rec


def main():
    t0 = time.time()
    with ThreadPoolExecutor(TH) as EX:
        rows = list(EX.map(roll, range(N)))
    rows = [r for r in rows if r]
    print("\n=== %d 次 / %.0fs ===" % (len(rows), time.time() - t0))
    st = collections.Counter(r["st"] for r in rows)
    print("状态:", dict(st))
    cnt = collections.Counter()
    for r in rows:
        cnt.update(r["marks"])
    for k in MARKS:
        print("  %-20s %3d/%d" % (k, cnt[k], len(rows)))
    combo = collections.Counter(tuple(sorted(set(r["marks"]) & {"precursor", "orchestrate", "api_js", "just_a_moment", "checking_conn", "data_plink", "attention"})) for r in rows)
    print("组合:")
    for k, v in combo.most_common(8):
        print("  %3d  %s" % (v, "+".join(k) or "(空)")
              )


main()

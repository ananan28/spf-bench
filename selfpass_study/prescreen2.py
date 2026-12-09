# -*- coding: utf-8 -*-
"""裸 HTTP 大批量摇号：每个新 sid 打一次靶页，分类出口状态。
目的：量当前账号出口池里"干净口"的真实比例，以及脏口在几分钟内会不会自己转干净。
用法: python prescreen2.py <摇号数> <线程数>
"""
import json, os, re, ssl, string, sys, time, random, threading
import urllib.request as U
from concurrent.futures import ThreadPoolExecutor

N = int(sys.argv[1]) if len(sys.argv) > 1 else 60
TH = int(sys.argv[2]) if len(sys.argv) > 2 else 6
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
LEDGER = open(LP, "a", encoding="utf-8")
RX_PLINK = re.compile(r'href="[^"]*/find/[^"/]+/[^"/]+"')
OUT = os.path.join(D, "pre2.jsonl")


def new_sid():
    while True:
        s = "P" + "".join(SRND.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        with LK:
            if s not in SEEN:
                SEEN.add(s)
                LEDGER.write("%s pre2 %s\n" % (s, int(time.time())))
                LEDGER.flush()
                return s


def fetch(url, sid, timeout=20):
    pu = U.ProxyHandler({"http": "http://%s:%s@%s:%d" % (PUF % sid, PWD, PH, PP)})
    op = U.build_opener(pu, U.HTTPSHandler(context=ssl._create_unverified_context()))
    req = U.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
                                  "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                                  "Accept-Language": "en-US,en;q=0.9"})
    t0 = time.time()
    try:
        with op.open(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace"), round(time.time() - t0, 2), ""
    except U.HTTPError as e:
        try:
            b = e.read().decode("utf-8", "replace")
        except Exception:
            b = ""
        return e.code, b, round(time.time() - t0, 2), ""
    except Exception as e:
        return 0, "", round(time.time() - t0, 2), type(e).__name__ + ":" + str(e)[:60]


def classify(st, body):
    low = body.lower()
    if RX_PLINK.search(body) or re.search(r"Showing\s+\d+\s*-", body):
        return "DATA"
    if "precursor" in low and "challenge-platform" in low:
        return "PRECURSOR"
    if "turnstile" in low or "_cf_chl_opt" in low:
        return "TURNSTILE"
    if "attention required" in low:
        return "BLOCK1020"
    if st == 429:
        return "L429"
    if st == 0:
        return "NETERR"
    return "OTHER%d" % st


def roll(i):
    sid = new_sid()
    url = TARGETS[i % len(TARGETS)]
    st, body, dt, err = fetch(url, sid)
    r = {"i": i, "sid": sid, "st": st, "fam": classify(st, body), "s": dt, "kb": len(body) // 1024, "err": err,
         "ray": (re.search(r"cf-ray[\"']?\s*[:=]\s*[\"']?([0-9a-f\-]{10,20})", body, re.I) or [None, ""])[1]}
    with LK:
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("%3d %s st=%-4s %-10s %5.2fs %s" % (i, sid, st, r["fam"], dt, err[:40]), flush=True)
    return r


def main():
    t0 = time.time()
    with ThreadPoolExecutor(TH) as EX:
        rows = list(EX.map(roll, range(N)))
    from collections import Counter
    c = Counter(r["fam"] for r in rows)
    print("\n=== 摇号 %d 次 / 墙钟 %.0fs / 线程%d ===" % (len(rows), time.time() - t0, TH))
    for k, v in c.most_common():
        print("  %-10s %3d  %5.1f%%" % (k, v, 100.0 * v / len(rows)))
    print("  干净率(DATA+PRECURSOR) = %d/%d = %.1f%%  单次均值 %.2fs" % (
        c["DATA"] + c["PRECURSOR"], len(rows), 100.0 * (c["DATA"] + c["PRECURSOR"]) / len(rows),
        sum(r["s"] for r in rows) / len(rows)))
    json.dump([r for r in rows if r["fam"] in ("DATA", "PRECURSOR")], open(os.path.join(D, "pre2_clean.json"), "w"))
    print("干净口 sid 已存 pre2_clean.json: %d 条" % len(json.load(open(os.path.join(D, "pre2_clean.json")))))


main()

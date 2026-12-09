# -*- coding: utf-8 -*-
"""从 SPF sitemap 里挖 /address/ 形状的 URL（生产入口形状），单独存 addr_targets.json。"""
import gzip, io, json, os, re, ssl, string, sys, time, random
import urllib.request as U
D = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PH, PP, PWD = "98.98.176.182", 1080, "uLN9GQyYzLdL"
PUF = "QMhwzRMYO2Y7-region-US-sid-%s-t-30"
BASE = "https://www.searchpeoplefree.com"
S = random.SystemRandom()


def newsid(p):
    return p + "".join(S.choice(string.ascii_uppercase + string.digits) for _ in range(11))


def get(url, sid):
    pu = U.ProxyHandler({"http": "http://%s:%s@%s:%d" % (PUF % sid, PWD, PH, PP)})
    op = U.build_opener(pu, U.HTTPSHandler(context=ssl._create_unverified_context()))
    req = U.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"})
    try:
        with op.open(req, timeout=30) as r:
            b = r.read()
            if r.headers.get("content-encoding") == "gzip" or b[:2] == b"\x1f\x8b":
                b = gzip.GzipFile(fileobj=io.BytesIO(b)).read()
            return r.status, b.decode("utf-8", "replace")
    except Exception as e:
        return 0, type(e).__name__ + str(e)[:80]


sid = newsid("A")
st, sm = 0, ""
for k in range(6):
    st, sm = get(BASE + "/sitemap.xml", newsid("A"))
    print("  try",k,st,len(sm)); 
    if st==200: break
print("sitemap", st, len(sm))
locs = re.findall(r"<loc>(.*?)</loc>", sm)
print("子图 %d 个，样例: %s" % (len(locs), locs[:3]))
cands = [l for l in locs if re.search(r"address|addr", l, re.I)]
print("含 address 的子图:", cands[:6])
pool = cands or locs
addrs = []
for g in pool[:6]:
    st2, body = get(g, sid)
    u = re.findall(r"<loc>(.*?)</loc>", body)
    a = [x for x in u if re.search(r"/address/", x)]
    print("  %s -> %s 条，其中 /address/ %d 条 例:%s" % (g.rsplit("/", 1)[-1][:40], len(u), len(a), a[:2]))
    addrs += a
    if len(addrs) >= 400:
        break
addrs = list(dict.fromkeys(addrs))
S.shuffle(addrs)
json.dump(addrs[:120], open(os.path.join(D, "addr_targets.json"), "w"), indent=0)
print("存 addr_targets.json: %d 条" % min(len(addrs), 120))

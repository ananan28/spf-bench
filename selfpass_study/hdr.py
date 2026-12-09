# -*- coding: utf-8 -*-
"""谁在拒：抓 SPF 挑战页每个文档响应的响应头（server / cf-ray / retry-after / set-cookie），
以及页内所有 >=400 的子资源；再用同一条出口打对照站，判断是出口被整体拉黑还是只有 SPF 拦。
用法: python hdr.py <事件数> <单事件等待秒>
"""
import asyncio, json, os, re, string, sys, time, random
from playwright.async_api import async_playwright

NEV = int(sys.argv[1]) if len(sys.argv) > 1 else 4
HOLD = float(sys.argv[2]) if len(sys.argv) > 2 else 45.0
D = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PH, PP, PWD = "98.98.176.182", 1080, "uLN9GQyYzLdL"
PUF = "QMhwzRMYO2Y7-region-US-sid-%s-t-30"
BASE = "https://www.searchpeoplefree.com"
TARGETS = json.load(open(os.path.join(D, "targets.json"), encoding="utf-8"))
S = random.SystemRandom()
SEEN = set()
LP = os.path.join(D, "sid_ledger.txt")
if os.path.exists(LP):
    for ln in open(LP, encoding="utf-8"):
        SEEN.add(ln.split()[0])


def newsid():
    while True:
        s = "D" + "".join(S.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        if s not in SEEN:
            SEEN.add(s)
            open(LP, "a", encoding="utf-8").write("%s hdr %s\n" % (s, int(time.time())))
            return s


ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1366,860",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
KEEP = ("server", "cf-ray", "cf-cache-status", "retry-after", "content-type", "x-trace", "via",
        "x-amz-cf-id", "x-envoy-upstream-service-time", "x-transaction-id", "set-cookie", "location")
CTRL = [BASE + "/robots.txt", "https://www.cloudflare.com/", "https://www.reuters.com/",
        "https://www.cnbc.com/", "https://api.ipify.org?format=json"]
OUT = os.path.join(D, "hdr.jsonl")


async def one(br, url, sid, i):
    rec = {"ev": i, "sid": sid, "docs": [], "bad": [], "ctrl": [], "err": ""}
    try:
        ctx = await br.new_context(viewport={"width": 1300, "height": 840}, locale="en-US",
                                   proxy={"server": "http://%s:%d" % (PH, PP),
                                          "username": PUF % sid, "password": PWD})
        pg = await ctx.new_page()

        async def on_resp(r):
            try:
                st = r.status
                if st >= 400:
                    rec["bad"].append([st, r.request.resource_type, r.url[:90]])
                if r.request.resource_type == "document":
                    h = await r.all_headers()
                    rec["docs"].append([st, {k: v for k, v in h.items() if k in KEEP}])
            except Exception:
                pass
        pg.on("response", lambda r: asyncio.ensure_future(on_resp(r)))
        await pg.goto(url, timeout=45000, wait_until="domcontentloaded")
        t0 = time.time()
        while time.time() - t0 < HOLD:
            await asyncio.sleep(5)
        for cu in CTRL:
            try:
                resp = await ctx.request.get(cu, timeout=20000)
                hh = resp.headers
                rec["ctrl"].append([cu.replace("https://", "")[:34], resp.status,
                                    {k: hh[k][:40] for k in ("server", "cf-ray", "content-type") if k in hh}])
            except Exception as e:
                rec["ctrl"].append([cu[:26], "ERR", str(e)[:40]])
        await ctx.close()
    except Exception as e:
        rec["err"] = type(e).__name__ + ":" + str(e)[:100]
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("ev%d %s" % (i, sid), flush=True)
    for st, h in rec["docs"]:
        print("   文档 %s server=%s cf-ray=%s retry-after=%s cookie=%s" % (
            st, h.get("server"), (h.get("cf-ray") or "")[-6:], h.get("retry-after"),
            ",".join(c.split("=")[0] for c in (h.get("set-cookie") or "").split(", ") if "=" in c)[:70]), flush=True)
    seen = {}
    for st, rt, u in rec["bad"]:
        seen[(st, u.split("?")[0][:60])] = seen.get((st, u.split("?")[0][:60]), 0) + 1
    for (st, u), n in sorted(seen.items(), key=lambda x: -x[1])[:8]:
        print("   失败 %s x%-2d %s" % (st, n, u), flush=True)
    for c in rec["ctrl"]:
        print("   对照 %-34s %s %s" % (c[0], c[1], c[2]), flush=True)
    if rec["err"]:
        print("   err", rec["err"], flush=True)


async def main():
    async with async_playwright() as P:
        br = await P.chromium.launch(channel="chrome", headless=False, args=ARGS,
                                     ignore_default_args=["--enable-automation"])
        for i in range(NEV):
            await one(br, TARGETS[i], newsid(), i)
        await br.close()


asyncio.run(main())

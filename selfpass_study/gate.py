# -*- coding: utf-8 -*-
"""门身份验尸：429 那张页到底是不是带 _cf_chl_opt 的真挑战页。
每个出口只导航一次、等 16 秒，把整页存盘并统计标记。
用法: python gate.py <副数>
"""
import asyncio, json, os, re, string, sys, time, random
from playwright.async_api import async_playwright

N = int(sys.argv[1]) if len(sys.argv) > 1 else 4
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
ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1366,860",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
MARKS = ["_cf_chl_opt", "cType", "cf-chl-widget", "turnstile", "challenges.cloudflare.com",
         "Just a moment", "Checking your connection", "Rate Limit", "rate-limit", "attention required",
         "Sorry, you have been blocked", "cf_chl_rc_ni", "window.location.reload", "cTpl"]
OUT = os.path.join(D, "gate.jsonl")


def newsid():
    while True:
        s = "G" + "".join(S.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        if s not in SEEN:
            SEEN.add(s)
            open(LP, "a", encoding="utf-8").write("%s gate %s\n" % (s, int(time.time())))
            return s


async def one(br, url, sid, i):
    rec = {"ev": i, "sid": sid, "seq": [], "marks": [], "ip": ""}
    ctx = None
    try:
        ctx = await br.new_context(viewport={"width": 1300, "height": 840}, locale="en-US",
                                   proxy={"server": "http://%s:%d" % (PH, PP),
                                          "username": PUF % sid, "password": PWD})
        pg = await ctx.new_page()
        t0 = time.time()
        hdr = {}

        async def onr(r):
            try:
                if r.request.resource_type == "document" and "searchpeoplefree" in r.url:
                    rec["seq"].append([round(time.time() - t0, 1), r.status])
                    if r.status >= 400 and not hdr:
                        hdr.update(await r.all_headers())
            except Exception:
                pass
        pg.on("response", lambda r: asyncio.ensure_future(onr(r)))
        rec["ip"] = await pg.evaluate("async () => { try { const r = await fetch('https://api.ipify.org?format=json'); return (await r.text()).replace(/[^0-9.]/g,''); } catch(e) { return 'ERR'; } }")
        await pg.goto(url, timeout=45000, wait_until="domcontentloaded")
        await asyncio.sleep(16)
        h = await pg.content()
        rec["kb"] = len(h) // 1024
        rec["marks"] = [m for m in MARKS if m.lower() in h.lower()]
        rec["hdr"] = {k: hdr.get(k, "")[:60] for k in ("server", "cf-ray", "retry-after", "content-length", "cache-control", "x-trace")}
        rec["title"] = await pg.title()
        open(os.path.join(D, "gate_%d.html" % i), "w", encoding="utf-8").write(h)
        await ctx.close()
    except Exception as e:
        rec["err"] = type(e).__name__ + str(e)[:80]
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("ev%d %-13s ip=%-15s 序%s %dKB 标题%r" % (i, sid, rec["ip"], [s for _, s in rec["seq"]], rec.get("kb", 0), rec.get("title", "")[:34]), flush=True)
    print("    标记: %s" % ",".join(rec["marks"]), flush=True)
    print("    头: %s" % rec.get("hdr"), flush=True)
    return rec


async def main():
    async with async_playwright() as P:
        br = await P.chromium.launch(channel="chrome", headless=False, args=ARGS,
                                     ignore_default_args=["--enable-automation"])
        for i in range(N):
            await one(br, TARGETS[i * 3 % len(TARGETS)], newsid(), i + 1)
        await br.close()


asyncio.run(main())

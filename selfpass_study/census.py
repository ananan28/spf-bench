# -*- coding: utf-8 -*-
"""出口门色普查：每隔几分钟摇一批新粘性出口，只导航一次、等 14 秒，记首响是 429/403/200。
用来回答「429 是暂时的还是长期的、什么时候值得跑 SPF」。
用法: python census.py <每批几条> <几批> <批间隔秒>
"""
import asyncio, json, os, re, string, sys, time, random, collections
from playwright.async_api import async_playwright

K = int(sys.argv[1]) if len(sys.argv) > 1 else 8
R = int(sys.argv[2]) if len(sys.argv) > 2 else 4
GAP = float(sys.argv[3]) if len(sys.argv) > 3 else 420.0
PAR = 4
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
OUT = os.path.join(D, "census.jsonl")


def newsid():
    while True:
        s = "C" + "".join(S.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        if s not in SEEN:
            SEEN.add(s)
            open(LP, "a", encoding="utf-8").write("%s census %s\n" % (s, int(time.time())))
            return s


async def probe(br, url, sid, rnd, i, res):
    rec = {"rnd": rnd, "i": i, "sid": sid, "first": 0, "seq": [], "kb": 0, "ip": "", "fam": ""}
    ctx = None
    try:
        ctx = await br.new_context(viewport={"width": 1300, "height": 840}, locale="en-US",
                                   proxy={"server": "http://%s:%d" % (PH, PP),
                                          "username": PUF % sid, "password": PWD})
        pg = await ctx.new_page()

        def on(r):
            try:
                if r.request.resource_type == "document" and "searchpeoplefree" in r.url:
                    rec["seq"].append(r.status)
            except Exception:
                pass
        pg.on("response", on)
        rec["ip"] = await pg.evaluate("async () => { try { const r = await fetch('https://api.ipify.org?format=json'); return (await r.text()).replace(/[^0-9.]/g,''); } catch(e) { return 'ERR'; } }")
        await pg.goto(url, timeout=40000, wait_until="domcontentloaded")
        await asyncio.sleep(14)
        try:
            h = await pg.content()
        except Exception:
            h = ""
        rec["kb"] = len(h) // 1024
        rec["first"] = rec["seq"][1] if len(rec["seq"]) > 1 else (rec["seq"][0] if rec["seq"] else 0)
        rec["fam"] = ("DATA" if re.search(r'href="[^"]*/find/[^"/]+/[^"/]+"', h) or re.search(r"Showing\s+\d+\s*-", h)
                      else "CHAL" if re.search(r"_cf_chl_opt|just a moment|Checking your connection", h, re.I) else "OTHER")
        if rec["fam"] == "DATA":
            rec["plink"] = len(set(re.findall(r'href="[^"]*/find/[^"/]+/[^"/]+"', h)))
        await ctx.close()
    except Exception as e:
        rec["fam"] = "ERR:" + type(e).__name__
    res.append(rec)
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("  批%d ev%-2d %-13s ip=%-15s 首响%-4s 序列%s %dKB %s" % (
        rnd, i, sid, rec["ip"], rec["first"], rec["seq"][:4], rec["kb"], rec["fam"]), flush=True)


async def main():
    async with async_playwright() as P:
        br = await P.chromium.launch(channel="chrome", headless=False, args=ARGS,
                                     ignore_default_args=["--enable-automation"])
        alltally = collections.Counter()
        for rnd in range(1, R + 1):
            t0 = time.time()
            res = []
            sem = asyncio.Semaphore(PAR)

            async def g(i, u, sid):
                async with sem:
                    await probe(br, u, sid, rnd, i, res)
            sids = [(i, TARGETS[(rnd * 7 + i) % len(TARGETS)], newsid()) for i in range(1, K + 1)]
            await asyncio.gather(*[g(i, u, s) for i, u, s in sids])
            c = collections.Counter(r["first"] for r in res)
            alltally.update(c)
            print("批%d 墙钟%.0fs 首响分布 %s 可解门(403/200)=%d/%d" % (
                rnd, time.time() - t0, dict(c), sum(c[k] for k in (403, 200)), K), flush=True)
            if rnd < R:
                left = GAP - (time.time() - t0)
                if left > 0:
                    print("  歇 %.0fs" % left, flush=True)
                    await asyncio.sleep(left)
        await br.close()
    print("\n=== 合计 %d 副：首响 %s ===" % (sum(alltally.values()), dict(alltally)))
    ok = sum(alltally[k] for k in (403, 200))
    print("可解门占比 %.1f%%  弃口成本 %.1fs/副" % (100.0 * ok / sum(alltally.values()), 14))


asyncio.run(main())

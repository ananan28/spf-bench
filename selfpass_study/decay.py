# -*- coding: utf-8 -*-
"""429 会不会自己退：拿刚才被 429 的那几条粘性出口（t-30 会锁同一个 IP），
间隔若干分钟后各只打一次，看首响有没有从 429 翻回 403/200。
用法: python decay.py <源jsonl> <最多几条> <轮间隔秒> <总轮数>
"""
import asyncio, json, os, re, sys, time
from playwright.async_api import async_playwright

SRC = sys.argv[1] if len(sys.argv) > 1 else "shape_find.jsonl"
NMAX = int(sys.argv[2]) if len(sys.argv) > 2 else 6
GAP = float(sys.argv[3]) if len(sys.argv) > 3 else 480.0
ROUNDS = int(sys.argv[4]) if len(sys.argv) > 4 else 3
D = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PH, PP, PWD = "98.98.176.182", 1080, "uLN9GQyYzLdL"
PUF = "QMhwzRMYO2Y7-region-US-sid-%s-t-30"
BASE = "https://www.searchpeoplefree.com"
ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1366,860",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
RX_PLINK = re.compile(r'href="[^"]*/find/[^"/]+/[^"/]+"')
CHAL_RE = re.compile(r"_cf_chl_opt|just a moment|Checking your connection|attention required", re.I)
OUT = os.path.join(D, "decay.jsonl")

rows = [json.loads(l) for l in open(os.path.join(D, SRC), encoding="utf-8")]
bad = [r for r in rows if r.get("first") == 429][:NMAX]
print("复用被 429 的出口 %d 条: %s" % (len(bad), [r["sid"] for r in bad]), flush=True)


async def one(br, r, rnd):
    rec = {"sid": r["sid"], "url": r["url"], "rnd": rnd, "t": round(time.time(), 1), "doc": [], "st": ""}
    ctx = None
    try:
        ctx = await br.new_context(viewport={"width": 1300, "height": 840}, locale="en-US",
                                   proxy={"server": "http://%s:%d" % (PH, PP),
                                          "username": PUF % r["sid"], "password": PWD})
        pg = await ctx.new_page()

        def on_resp(x):
            try:
                if x.request.resource_type == "document" and "searchpeoplefree" in x.url:
                    rec["doc"].append(round(time.time() - rec["t"], 1) and x.status)
            except Exception:
                pass
        pg.on("response", on_resp)
        rec["ip"] = await pg.evaluate("async () => { try { const r = await fetch('https://api.ipify.org?format=json'); return (await r.text()).replace(/[^0-9.]/g,''); } catch(e) { return 'ERR'; } }")
        await pg.goto(r["url"], timeout=45000, wait_until="domcontentloaded")
        await asyncio.sleep(12)
        try:
            h = await pg.content()
        except Exception:
            h = ""
        rec["kb"] = len(h) // 1024
        rec["st"] = ("DATA" if (RX_PLINK.search(h) or re.search(r"Showing\s+\d+\s*-", h))
                     else "CHAL" if CHAL_RE.search(h[:5000] + str(len(h))) else "OTHER")
        await ctx.close()
    except Exception as e:
        rec["st"] = "ERR:" + type(e).__name__ + str(e)[:60]
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("  轮%d %s ip=%-15s 首响%s 状态%-5s %dKB" % (
        rnd, r["sid"], rec.get("ip", "?"), rec["doc"][:3], rec["st"], rec.get("kb", 0)), flush=True)
    return rec


async def main():
    async with async_playwright() as P:
        br = await P.chromium.launch(channel="chrome", headless=False, args=ARGS,
                                     ignore_default_args=["--enable-automation"])
        for rnd in range(1, ROUNDS + 1):
            t0 = time.time()
            print("=== 第 %d 轮（距上次 %.0f 秒后开打）===" % (rnd, time.time() - t0 if rnd == 1 else 0), flush=True)
            await asyncio.gather(*[one(br, r, rnd) for r in bad])
            if rnd < ROUNDS:
                left = GAP - (time.time() - t0)
                if left > 0:
                    print("  歇 %.0fs 再打下一轮" % left, flush=True)
                    await asyncio.sleep(left)
        await br.close()
    by = {}
    for l in open(OUT, encoding="utf-8"):
        r = json.loads(l)
        by.setdefault(r["sid"], []).append((r["rnd"], r["doc"][0] if r["doc"] else 0, r["st"]))
    print("\n=== 同一条出口跨轮首响 ===")
    for s, v in by.items():
        print("  %-13s %s" % (s, " → ".join("轮%d:%s/%s" % x for x in sorted(v))), flush=True)


asyncio.run(main())

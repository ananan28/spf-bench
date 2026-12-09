# -*- coding: utf-8 -*-
"""把 429 打成可解门？同一条粘性出口上做「前测→处置→后测」配对：
前测=裸深页（先确认它确实 429），处置=四种候选姿势之一，后测=再裸深页一次。
每条出口只用来测一种处置，处置后不再复用，避免互相污染。
用法: python paired.py <处置:ref|warm|cool|ua> <每种几个出口>
"""
import asyncio, json, os, re, string, sys, time, random
from playwright.async_api import async_playwright

TREAT = sys.argv[1] if len(sys.argv) > 1 else "ref"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 4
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
RX_PLINK = re.compile(r'href="[^"]*/find/[^"/]+/[^"/]+"')
CHAL_RE = re.compile(r"_cf_chl_opt|just a moment|Checking your connection|attention required", re.I)
ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1366,860",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
OUT = os.path.join(D, "paired_%s.jsonl" % TREAT)
UA_ALT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:132.0) Gecko/20100101 Firefox/132.0"


def newsid():
    while True:
        s = "T" + "".join(S.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        if s not in SEEN:
            SEEN.add(s)
            open(LP, "a", encoding="utf-8").write("%s paired_%s %s\n" % (s, TREAT, int(time.time())))
            return s


async def nav(ctx, url, wait=14.0, referer=None):
    pg = await ctx.new_page()
    docs = []
    pg.on("response", lambda r: docs.append(r.status) if r.request.resource_type == "document" and "searchpeoplefree" in r.url else None)
    fam = "ERR"
    try:
        await pg.goto(url, timeout=40000, wait_until="domcontentloaded", referer=referer)
        await asyncio.sleep(wait)
        try:
            h = await pg.content()
        except Exception:
            h = ""
        fam = ("DATA" if (RX_PLINK.search(h) or re.search(r"Showing\s+\d+\s*-", h))
               else "CHAL" if CHAL_RE.search(h) else "SHELL" if len(h) < 400 else "OTHER")
        kb = len(h) // 1024
    except Exception as e:
        docs.append("E")
        fam = "NAVERR:" + type(e).__name__
        kb = 0
    finally:
        await pg.close()
    return fam, docs, kb


async def one(br, url, i):
    sid = newsid()
    rec = {"i": i, "sid": sid, "treat": TREAT, "pre": None, "post": None}
    try:
        ctx = await br.new_context(viewport={"width": 1300, "height": 840}, locale="en-US",
                                   proxy={"server": "http://%s:%d" % (PH, PP),
                                          "username": PUF % sid, "password": PWD},
                                   user_agent=UA_ALT if TREAT == "ua" else None)
        rec["pre"] = await nav(ctx, url)
        if rec["pre"][0] != "CHAL" and 429 not in rec["pre"][1]:
            print("ev%d %s 前测没拿到 429（%s %s）跳过" % (i, sid, rec["pre"][0], rec["pre"][1]), flush=True)
            await ctx.close()
            return rec
        if TREAT == "ref":
            rec["post"] = await nav(ctx, url, referer="https://www.google.com/")
        elif TREAT == "warm":
            rec["mid"] = await nav(ctx, BASE + "/", wait=12)
            await asyncio.sleep(8)
            rec["post"] = await nav(ctx, url)
        elif TREAT == "cool":
            await asyncio.sleep(60)
            rec["post"] = await nav(ctx, url)
        elif TREAT == "ua":
            rec["post"] = await nav(ctx, url)
        await ctx.close()
    except Exception as e:
        rec["err"] = type(e).__name__ + str(e)[:80]
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("ev%d %-13s 前%s%s → 后%s%s" % (
        i, sid, rec["pre"][0] if rec["pre"] else "-", rec["pre"][1] if rec["pre"] else "",
        rec["post"][0] if rec.get("post") else "-", rec["post"][1] if rec.get("post") else ""), flush=True)
    return rec


async def main():
    async with async_playwright() as P:
        br = await P.chromium.launch(channel="chrome", headless=False, args=ARGS,
                                     ignore_default_args=["--enable-automation"])
        rows = []
        for i in range(N):
            rows.append(await one(br, TARGETS[i], i + 1))
        await br.close()
    done = [r for r in rows if r.get("post")]
    print("\n[%s] 前测429 %d 条，处置后变 DATA/过门 %d 条" % (
        TREAT, len(done), sum(1 for r in done if r["post"][0] == "DATA")))
    for r in rows:
        print("  ev%d pre=%s post=%s" % (r["i"], (r["pre"] or ["-"])[0], (r.get("post") or ["-"])[0]), flush=True)


asyncio.run(main())

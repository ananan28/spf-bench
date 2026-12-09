# -*- coding: utf-8 -*-
"""组合刀 warmhold：新出口 → 打靶页 14s → 若首响 429 就先打首页 12s 再打靶页一次（只补这一刀）
→ 之后纯原地等到底，绝不再重打。量：翻转率、自过率、过人秒、出货人链/手机、副/人。
用法: python warmhold.py <副数> <并发> <上限秒>
"""
import asyncio, json, os, re, string, sys, time, random
from playwright.async_api import async_playwright

N = int(sys.argv[1]) if len(sys.argv) > 1 else 8
PAR = int(sys.argv[2]) if len(sys.argv) > 2 else 4
CAP = float(sys.argv[3]) if len(sys.argv) > 3 else 240.0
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
RX_PHONE = re.compile(r"\(?[2-9]\d{2}\)?[-.\s]\d{3}[-.\s]\d{4}")
CHAL_RE = re.compile(r"_cf_chl_opt|just a moment|Checking your connection|attention required", re.I)
ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1366,860",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
OUT = os.path.join(D, "warmhold.jsonl")


def newsid():
    while True:
        s = "W" + "".join(S.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        if s not in SEEN:
            SEEN.add(s)
            open(LP, "a", encoding="utf-8").write("%s warmhold %s\n" % (s, int(time.time())))
            return s


async def fam_of(pg):
    try:
        h = await pg.content()
    except Exception:
        return "NAV", 0
    return ("DATA" if (RX_PLINK.search(h) or re.search(r"Showing\s+\d+\s*-", h))
            else "CHAL" if CHAL_RE.search(h[:6000]) else "OTHER"), len(h)


async def event(br, url, sid, i, res):
    rec = {"ev": i, "sid": sid, "url": url, "seq": [], "first": 0, "flip": 0, "pass": 0,
           "pass_t": None, "n429": 0, "max_ifr": 0, "err": ""}
    ctx = None
    try:
        ctx = await br.new_context(viewport={"width": 1300, "height": 840}, locale="en-US",
                                   proxy={"server": "http://%s:%d" % (PH, PP),
                                          "username": PUF % sid, "password": PWD})
        pg = await ctx.new_page()
        t0 = time.time()

        def on(r):
            try:
                if r.request.resource_type == "document" and "searchpeoplefree" in r.url:
                    rec["seq"].append([round(time.time() - t0, 1), r.status])
                    if r.status == 429:
                        rec["n429"] += 1
            except Exception:
                pass
        pg.on("response", on)
        rec["ip"] = await pg.evaluate("async () => { try { const r = await fetch('https://api.ipify.org?format=json'); return (await r.text()).replace(/[^0-9.]/g,''); } catch(e) { return 'ERR'; } }")
        await pg.goto(url, timeout=45000, wait_until="domcontentloaded")
        await asyncio.sleep(10)
        f0, kb0 = await fam_of(pg)
        rec["first"] = rec["seq"][-1][1] if rec["seq"] else 0
        if f0 == "DATA":
            rec["pass"] = 1
            rec["pass_t"] = round(time.time() - t0, 1)
            rec["bare"] = 1
        elif 429 in [s for _, s in rec["seq"]]:
            await pg.goto(BASE + "/", timeout=40000, wait_until="domcontentloaded")
            await asyncio.sleep(12)
            await pg.goto(url, timeout=40000, wait_until="domcontentloaded")
            await asyncio.sleep(10)
            rec["flip"] = 1
            rec["after_warm"] = rec["seq"][-1][1] if rec["seq"] else 0
            f1, _ = await fam_of(pg)
            if f1 == "DATA":
                rec["pass"] = 1
                rec["pass_t"] = round(time.time() - t0, 1)
        deadline = t0 + CAP
        while not rec["pass"] and time.time() < deadline:
            await asyncio.sleep(5)
            try:
                n_ifr = await pg.evaluate("""() => { let n=0; const w=(r,d)=>{ if(d>6||!r.querySelectorAll) return;
                  for (const e of r.querySelectorAll('*')) { if (e.tagName==='IFRAME') n++; if (e.shadowRoot) w(e.shadowRoot,d+1);} };
                  w(document,0); return n; }""")
                rec["max_ifr"] = max(rec["max_ifr"], n_ifr or 0)
            except Exception:
                continue
            f, kb = await fam_of(pg)
            if f == "DATA":
                rec["pass"] = 1
                rec["pass_t"] = round(time.time() - t0, 1)
                try:
                    h = await pg.content()
                    rec["plink"] = len(set(RX_PLINK.findall(h)))
                    rec["phones"] = len(set(RX_PHONE.findall(h)))
                    rec["bytes"] = len(h)
                except Exception:
                    pass
        if not rec["pass"]:
            f, kb = await fam_of(pg)
            rec["endfam"] = f
            rec["bytes"] = kb
    except Exception as e:
        rec["err"] = type(e).__name__ + str(e)[:90]
    finally:
        try:
            if ctx:
                await ctx.close()
        except Exception:
            pass
    rec["dur"] = round(time.time() - t0, 1)
    res.append(rec)
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("ev%-3d %-13s ip=%-15s 首响%-4s 翻%s 后响%-4s PASS=%s t=%-6s ifr=%d 副%.0fs %s" % (
        i, sid, rec.get("ip", ""), rec["first"], rec["flip"], rec.get("after_warm", "-"),
        rec["pass"], rec["pass_t"], rec["max_ifr"], rec["dur"], rec.get("err", "")), flush=True)


async def main():
    res = []
    async with async_playwright() as P:
        br = await P.chromium.launch(channel="chrome", headless=False, args=ARGS,
                                     ignore_default_args=["--enable-automation"])
        sem = asyncio.Semaphore(PAR)
        evs = [(TARGETS[i], newsid(), i + 1) for i in range(N)]

        async def g(u, s, i):
            async with sem:
                await event(br, u, s, i, res)
        t0 = time.time()
        await asyncio.gather(*[g(u, s, i) for u, s, i in evs])
        wall = time.time() - t0
        await br.close()
    n = len(res)
    f429 = [r for r in res if r["first"] == 429]
    print("\n[warmhold] 副%d 并发%d 墙钟%.0fs 裸进%d 首响429%d 上刀%d 翻转后首响%s 自过%d" % (
        n, PAR, wall, sum(1 for r in res if r.get("bare")), len(f429), sum(r["flip"] for r in res),
        [r.get("after_warm") for r in res if r["flip"]], sum(r["pass"] for r in res)))
    pt = sorted(r["pass_t"] for r in res if r["pass"])
    print("  过人秒: %s" % (",".join("%.0f" % x for x in pt) or "-"))
    print("  出货: 人链%d 手机%d → 副/人 %.1f  秒/人 %.1f" % (
        sum(r.get("plink", 0) for r in res), sum(r.get("phones", 0) for r in res),
        n / max(sum(r.get("plink", 0) for r in res), 1),
        wall * PAR / max(sum(r.get("plink", 0) for r in res), 1)))
    for r in res:
        print("  ev%-3d %s 序%s %s" % (r["ev"], r["sid"], [s for _, s in r["seq"]][:7],
                                       (r.get("err") or "")), flush=True)


asyncio.run(main())

# -*- coding: utf-8 -*-
"""交错 A/B：老姿势（navigator.webdriver=true）vs 抹痕姿势（AutomationControlled 关掉 + en-US 头）
同一时间窗、每副全新粘性出口、副序奇偶交替分配，消除池子漂移。
每副：只导航一次 → 首响若 429 立刻弃口；否则原地等到上限。
用法: python ab.py <副数> <并发> <上限秒>
"""
import asyncio, json, os, re, string, sys, time, random, collections
from playwright.async_api import async_playwright

N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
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
OUT = os.path.join(D, "ab_pose.jsonl")
COMMON = ["--no-first-run", "--no-default-browser-check", "--window-size=1366,860",
          "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
          "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/143.0.0.0 Safari/537.36")


def newsid():
    while True:
        s = "K" + "".join(S.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        if s not in SEEN:
            SEEN.add(s)
            open(LP, "a", encoding="utf-8").write("%s abpose %s\n" % (s, int(time.time())))
            return s


async def event(P, url, sid, i, arm, res):
    args = COMMON if arm == "base" else COMMON + ["--disable-blink-features=AutomationControlled"]
    rec = {"ev": i, "arm": arm, "sid": sid, "first": 0, "seq": [], "pass": 0, "pass_t": None,
           "n429": 0, "max_ifr": 0, "wd": None, "err": ""}
    br = None
    try:
        br = await P.chromium.launch(channel="chrome", headless=False, args=args,
                                     ignore_default_args=["--enable-automation"])
        ctx = await br.new_context(viewport={"width": 1300, "height": 840}, locale="en-US",
                                   user_agent=None if arm == "base" else UA,
                                   extra_http_headers=None if arm == "base" else
                                   {"Accept-Language": "en-US,en;q=0.9"},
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
        await pg.goto("about:blank")
        rec["wd"] = await pg.evaluate("() => String(navigator.webdriver)")
        await pg.goto(url, timeout=45000, wait_until="domcontentloaded")
        rec["first"] = rec["seq"][-1][1] if rec["seq"] else 0
        deadline = t0 + (14.0 if rec["first"] == 429 else CAP)
        while time.time() < deadline:
            await asyncio.sleep(5)
            if rec["n429"] >= 1:
                rec["disc"] = 1
                break
            try:
                q = await pg.evaluate("""() => { let n=0; const w=(r,d)=>{ if(d>6||!r.querySelectorAll) return;
                    for (const e of r.querySelectorAll('*')) { if (e.tagName==='IFRAME') n++; if (e.shadowRoot) w(e.shadowRoot,d+1);} };
                    w(document,0);
                    return {n: n, ti: document.title, tx: (document.body?document.body.innerText:'').replace(/\\s+/g,' ').slice(0,110)}; }""")
            except Exception:
                continue
            rec["max_ifr"] = max(rec["max_ifr"], q.get("n") or 0)
            if not CHAL_RE.search((q.get("ti") or "") + (q.get("tx") or "")):
                try:
                    h = await pg.content()
                except Exception:
                    continue
                if RX_PLINK.search(h) or re.search(r"Showing\s+\d+\s*-", h):
                    rec["pass"] = 1
                    rec["pass_t"] = round(time.time() - t0, 1)
                    rec["plink"] = len(set(RX_PLINK.findall(h)))
                    rec["phones"] = len(set(RX_PHONE.findall(h)))
                    rec["bytes"] = len(h) // 1024
                    break
        if not rec["pass"]:
            try:
                rec["endkb"] = len(await pg.content()) // 1024
            except Exception:
                pass
        await ctx.close()
        await br.close()
    except Exception as e:
        rec["err"] = type(e).__name__ + str(e)[:90]
        if br:
            try:
                await br.close()
            except Exception:
                pass
    rec["dur"] = round(time.time() - t0, 1)
    res.append(rec)
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("ev%-3d %-5s wd=%-5s 首响%-4s PASS=%s t=%-6s ifr=%d 429x%d %dKB %.0fs %s" % (
        i, arm, rec["wd"], rec["first"], rec["pass"], rec["pass_t"], rec["max_ifr"], rec["n429"],
        rec.get("bytes") or rec.get("endkb") or 0, rec["dur"], rec["err"][:30]), flush=True)


async def main():
    res = []
    async with async_playwright() as P:
        sem = asyncio.Semaphore(PAR)
        evs = [(TARGETS[i], newsid(), i + 1, "base" if i % 2 == 0 else "clean") for i in range(N)]

        async def g(u, s, i, a):
            async with sem:
                await event(P, u, s, i, a, res)
        t0 = time.time()
        await asyncio.gather(*[g(u, s, i, a) for u, s, i, a in evs])
        wall = time.time() - t0
    print("\n=== 交错 A/B，副%d 墙钟%.0fs ===" % (len(res), wall))
    for arm in ("base", "clean"):
        g = [r for r in res if r["arm"] == arm]
        if not g:
            continue
        n = len(g)
        c = collections.Counter(r["first"] for r in g)
        pt = sorted(r["pass_t"] for r in g if r["pass"])
        print("  %-6s wd=%s 副%d 首响分布%s 自过%d(%.0f%%) 过人秒%s 人链%d 手机%d 秒/副%.1f" % (
            arm, ",".join(sorted({str(r["wd"]) for r in g})), n, dict(c),
            sum(r["pass"] for r in g), 100.0 * sum(r["pass"] for r in g) / n,
            ",".join("%.0f" % x for x in pt) or "-",
            sum(r.get("plink", 0) for r in g), sum(r.get("phones", 0) for r in g),
            sum(r["dur"] for r in g) / n))


asyncio.run(main())

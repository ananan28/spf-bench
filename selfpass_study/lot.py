# -*- coding: utf-8 -*-
"""真流量测 SPF 自过：1 个有头 Chrome，每个上下文一条新的粘性住宅出口。
靶页只导航一次，之后纯原地等（不重打、不刷、不清 cookie），轻轮询 5s 一次。
用法: python lot.py <并发上下文数> <事件数> <单事件上限秒>
"""
import asyncio, json, os, re, string, sys, time, random
from playwright.async_api import async_playwright

PAR = int(sys.argv[1]) if len(sys.argv) > 1 else 3
NEV = int(sys.argv[2]) if len(sys.argv) > 2 else 12
CAP = float(sys.argv[3]) if len(sys.argv) > 3 else 240.0
POLL = 5.0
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
LEDGER = open(LP, "a", encoding="utf-8")


def new_sid():
    while True:
        s = "L" + "".join(SRND.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        if s not in SEEN:
            SEEN.add(s)
            LEDGER.write("%s lot %s\n" % (s, int(time.time())))
            LEDGER.flush()
            return s


RX_PLINK = re.compile(r'href="[^"]*/find/[^"/]+/[^"/]+"')
RX_PHONE = re.compile(r"\(?[2-9]\d{2}\)?[-.\s]\d{3}[-.\s]\d{4}")
CHAL_RE = re.compile(r"_cf_chl_opt|just a moment|Checking your connection|attention required|verify you are human", re.I)
PROBE = """() => {
  const o = {href: location.href, title: document.title, n: 0, srcs: [], resp: 0, txt: ''};
  const walk = (root, d) => {
    if (d > 6 || !root.querySelectorAll) return;
    for (const el of root.querySelectorAll('*')) {
      if (el.tagName === 'IFRAME') { o.n++; o.srcs.push(String(el.src||'').slice(0,55)); }
      if (el.tagName === 'INPUT') { const nm = String(el.name||''); if (nm.indexOf('cf-') === 0 || nm.indexOf('turnstile') >= 0) { if (el.value) o.resp = Math.max(o.resp, el.value.length); } }
      if (el.shadowRoot) walk(el.shadowRoot, d + 1);
    }
  };
  walk(document, 0);
  o.txt = (document.body ? (document.body.innerText || '') : '').replace(/\\s+/g, ' ').slice(0, 130);
  return o;
}"""
ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1366,860",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
OUT = os.path.join(D, "lot.jsonl")


def write(rec):
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


async def event(br, url, sid, i, Q):
    rec = {"ev": i, "sid": sid, "url": url, "t0": round(time.time(), 1), "gated": 0, "gate_t": None,
           "cleared": 0, "pass": 0, "pass_t": None, "doc": [], "max_ifr": 0, "resp": 0, "n429": 0,
           "tl": [], "err": "", "flow": ""}
    ctx = None
    try:
        ctx = await br.new_context(viewport={"width": 1300, "height": 840}, locale="en-US",
                                   proxy={"server": "http://%s:%d" % (PH, PP),
                                          "username": PUF % sid, "password": PWD})
        pg = await ctx.new_page()

        def on_resp(r):
            try:
                if r.request.resource_type == "document" and "searchpeoplefree" in r.url:
                    st = r.status
                    rec["doc"].append([round(time.time() - rec["t0"], 1), st])
                    if st == 429:
                        rec["n429"] += 1
                    if st >= 400 and "challenges.cloudflare.com" in r.url:
                        rec["flow"] = "cf403"
            except Exception:
                pass
        pg.on("response", on_resp)
        rec["ip"] = await pg.evaluate("async () => { try { const r = await fetch('https://api.ipify.org?format=json'); return (await r.text()).replace(/[^0-9.]/g,''); } catch(e) { return 'ERR'; } }")
        await pg.goto(url, timeout=60000, wait_until="domcontentloaded")
        d0 = await pg.evaluate(PROBE)
        html0 = ""
        try:
            html0 = await pg.content()
        except Exception:
            pass
        if "precursor" in html0:
            rec["flow"] = "precursor"
        elif "turnstile" in html0.lower():
            rec["flow"] = rec["flow"] or "turnstile"
        if CHAL_RE.search((d0.get("title") or "") + (d0.get("txt") or "")):
            rec["gated"] = 1
            rec["gate_t"] = 0.0
        print("ev%-3d %s ip=%-15s goto %.1fs doc=%s flow=%s" % (
            i, sid, rec["ip"], time.time() - rec["t0"], [s for _, s in rec["doc"]], rec["flow"]), flush=True)
        deadline = rec["t0"] + CAP
        while time.time() < deadline:
            await asyncio.sleep(POLL)
            try:
                p = await pg.evaluate(PROBE)
            except Exception:
                rec["tl"].append([round(time.time() - rec["t0"], 1), "NAV"])
                continue
            txt = (p.get("txt") or "") + " " + (p.get("title") or "")
            chal = bool(CHAL_RE.search(txt))
            st = "CHAL" if chal else ("BLANK" if len(txt.strip()) < 5 else "FREE")
            rec["tl"].append([round(time.time() - rec["t0"], 1), st, p.get("n"), p.get("resp")])
            rec["max_ifr"] = max(rec["max_ifr"], p.get("n") or 0)
            rec["resp"] = max(rec["resp"], p.get("resp") or 0)
            if chal and not rec["gated"]:
                rec["gated"] = 1
                rec["gate_t"] = round(time.time() - rec["t0"], 1)
            if rec["gated"] and st != "CHAL" and not rec["cleared"]:
                rec["cleared"] = 1
                rec["clear_t"] = round(time.time() - rec["t0"], 1)
            if st == "FREE":
                try:
                    h = await pg.content()
                except Exception:
                    continue
                if RX_PLINK.search(h) or re.search(r"Showing\s+\d+", h):
                    rec["pass"] = 1
                    rec["pass_t"] = round(time.time() - rec["t0"], 1)
                    rec["plinks"] = len(set(RX_PLINK.findall(h)))
                    rec["phones"] = len(set(RX_PHONE.findall(h)))
                    rec["bytes"] = len(h)
                    rec["ptitle"] = (p.get("title") or "")[:70]
                    break
        if not rec["pass"]:
            try:
                h = await pg.content()
                rec["bytes"] = len(h)
                rec["ptitle"] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))[:80]
            except Exception:
                pass
    except Exception as e:
        rec["err"] = type(e).__name__ + ":" + str(e)[:110]
        print("! ev%d %s" % (i, rec["err"]), flush=True)
    finally:
        try:
            if ctx:
                await ctx.close()
        except Exception:
            pass
    rec["dur"] = round(time.time() - rec["t0"], 1)
    write(rec)
    print("ev%-3d %s gated=%s clr=%s PASS=%s ifr=%d resp=%d doc429=%d dur=%.0f" % (
        i, sid, rec["gated"], rec["cleared"], rec["pass"], rec["max_ifr"], rec["resp"], rec["n429"], rec["dur"]), flush=True)


async def main():
    evs = []
    i = 0
    for u in TARGETS:
        i += 1
        evs.append((u, new_sid(), i))
        if i >= NEV:
            break
    async with async_playwright() as P:
        br = await P.chromium.launch(channel="chrome", headless=False, args=ARGS,
                                     ignore_default_args=["--enable-automation"])
        sem = asyncio.Semaphore(PAR)

        async def guarded(a, b, c):
            async with sem:
                await event(br, a, b, c, None)
        t0 = time.time()
        await asyncio.gather(*[guarded(a, b, c) for a, b, c in evs])
        wall = time.time() - t0
        await br.close()
    rows = [json.loads(l) for l in open(OUT, encoding="utf-8")]
    rows = rows[-len(evs):]
    n = len(rows)
    print("\n[lot] N=%d 并发%d 墙钟%.0fs 拦门%d 门开%d 自过%d 带票%d 有429%d 人链%d 手机%d" % (
        n, PAR, wall, sum(r["gated"] for r in rows), sum(r["cleared"] for r in rows),
        sum(r["pass"] for r in rows), sum(1 for r in rows if r["resp"] > 0),
        sum(1 for r in rows if r["n429"] > 0), sum(r.get("plinks", 0) for r in rows),
        sum(r.get("phones", 0) for r in rows)), flush=True)
    for r in rows:
        print("ev%-3d %-13s ip=%-15s gate=%-5s clr=%-6s pass=%-6s doc=%s %s" % (
            r["ev"], r["sid"], r.get("ip"), r["gate_t"], r.get("clear_t"), r["pass_t"],
            ",".join(str(s) for _, s in r["doc"])[-24:], (r.get("ptitle") or r.get("err") or "")[:44]), flush=True)


asyncio.run(main())

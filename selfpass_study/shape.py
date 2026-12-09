# -*- coding: utf-8 -*-
"""形状 A/B + 首响判别：同一条轮子，只换入口形状。
每个事件：新粘性出口 → 只导航一次 → 纯原地等（零重打），5s 轻轮询穿透 shadow root。
记录首个文档响应是 429 还是 403，看它能不能预测自过。
用法: python shape.py <find|address|home|person> <事件数> <并发> <上限秒>
"""
import asyncio, json, os, re, string, sys, time, random
from playwright.async_api import async_playwright

MODE = sys.argv[1] if len(sys.argv) > 1 else "find"
NEV = int(sys.argv[2]) if len(sys.argv) > 2 else 12
PAR = int(sys.argv[3]) if len(sys.argv) > 3 else 4
CAP = float(sys.argv[4]) if len(sys.argv) > 4 else 200.0
POLL = 5.0
D = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PH, PP, PWD = "98.98.176.182", 1080, "uLN9GQyYzLdL"
PUF = "QMhwzRMYO2Y7-region-US-sid-%s-t-30"
BASE = "https://www.searchpeoplefree.com"
SRND = random.SystemRandom()
SEEN = set()
LP = os.path.join(D, "sid_ledger.txt")
if os.path.exists(LP):
    for ln in open(LP, encoding="utf-8"):
        SEEN.add(ln.split()[0])
LEDGER = open(LP, "a", encoding="utf-8")

STATES = ["al", "az", "ca", "co", "fl", "ga", "il", "in", "mi", "nc", "oh", "pa", "tn", "tx", "va", "wa", "wi", "nv", "ut", "md"]


def newsid():
    while True:
        s = "X" + "".join(SRND.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        if s not in SEEN:
            SEEN.add(s)
            LEDGER.write("%s shape_%s %s\n" % (s, MODE, int(time.time())))
            LEDGER.flush()
            return s


def mkurls(n):
    if MODE == "addr4":
        a = json.load(open(os.path.join(D, "addr_targets.json"), encoding="utf-8"))
        r = list(a); SRND.shuffle(r)
        return (r * (n // max(len(r), 1) + 1))[:n]
    if MODE == "address":
        return [BASE + "/address/" + s for s in SRND.sample(STATES, min(n, len(STATES)))] * (n // len(STATES) + 1)
    if MODE == "home":
        return [BASE + "/"] * n
    if MODE == "person":
        p = json.load(open(os.path.join(D, "person_urls.json"), encoding="utf-8"))
        return (p * (n // max(len(p), 1) + 1))[:n]
    t = json.load(open(os.path.join(D, "targets.json"), encoding="utf-8"))
    r = list(t); SRND.shuffle(r)
    return r[:n]


RX_PLINK = re.compile(r'href="[^"]*/find/[^"/]+/[^"/]+"')
RX_PHONE = re.compile(r"\(?[2-9]\d{2}\)?[-.\s]\d{3}[-.\s]\d{4}")
CHAL_RE = re.compile(r"_cf_chl_opt|just a moment|Checking your connection|attention required|verify you are human", re.I)
PROBE = """() => {
  const o = {title: document.title, n: 0, resp: 0, txt: ''};
  const walk = (root, d) => {
    if (d > 6 || !root.querySelectorAll) return;
    for (const el of root.querySelectorAll('*')) {
      if (el.tagName === 'IFRAME') { o.n++; }
      if (el.tagName === 'INPUT') { const nm = String(el.name||''); if (nm.indexOf('cf-') === 0 || nm.indexOf('turnstile') >= 0) { if (el.value) o.resp = Math.max(o.resp, el.value.length); } }
      if (el.shadowRoot) walk(el.shadowRoot, d + 1);
    }
  };
  walk(document, 0);
  o.txt = (document.body ? (document.body.innerText || '') : '').replace(/\\s+/g, ' ').slice(0, 120);
  return o;
}"""
ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1366,860",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
OUT = os.path.join(D, "shape_%s.jsonl" % MODE)


async def event(br, url, sid, i, res):
    rec = {"ev": i, "mode": MODE, "sid": sid, "url": url, "t0": round(time.time(), 1), "gated": 0,
           "gate_t": None, "cleared": 0, "pass": 0, "pass_t": None, "doc": [], "max_ifr": 0,
           "resp": 0, "n429": 0, "first": 0, "err": "", "disc": 0}
    ctx = None
    try:
        ctx = await br.new_context(viewport={"width": 1300, "height": 840}, locale="en-US",
                                   proxy={"server": "http://%s:%d" % (PH, PP),
                                          "username": PUF % sid, "password": PWD})
        pg = await ctx.new_page()

        def on_resp(r):
            try:
                if r.request.resource_type == "document" and "searchpeoplefree" in r.url:
                    rec["doc"].append([round(time.time() - rec["t0"], 1), r.status])
                    if r.status == 429:
                        rec["n429"] += 1
            except Exception:
                pass
        pg.on("response", on_resp)
        await pg.goto(url, timeout=60000, wait_until="domcontentloaded")
        rec["first"] = rec["doc"][-1][1] if rec["doc"] else 0
        deadline = rec["t0"] + CAP
        while time.time() < deadline:
            await asyncio.sleep(POLL)
            if rec["n429"] >= 1:
                rec["disc"] = 1
                break
            try:
                p = await pg.evaluate(PROBE)
            except Exception:
                continue
            txt = (p.get("txt") or "") + " " + (p.get("title") or "")
            chal = bool(CHAL_RE.search(txt))
            rec["max_ifr"] = max(rec["max_ifr"], p.get("n") or 0)
            rec["resp"] = max(rec["resp"], p.get("resp") or 0)
            if chal and not rec["gated"]:
                rec["gated"] = 1
                rec["gate_t"] = round(time.time() - rec["t0"], 1)
            if rec["gated"] and not chal and not rec["cleared"]:
                rec["cleared"] = 1
                rec["clear_t"] = round(time.time() - rec["t0"], 1)
            if not chal:
                try:
                    h = await pg.content()
                except Exception:
                    continue
                good = bool(RX_PLINK.search(h)) or bool(re.search(r"Showing\s+\d+\s*-", h))
                if MODE in ("find", "person", "addr4") and not good:
                    good = len(h) > 40000 and "People" in h
                if good or (MODE in ("address", "home") and len(h) > 25000 and not CHAL_RE.search(h[:4000])):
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
                rec["ptitle"] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))[:70]
            except Exception:
                pass
    except Exception as e:
        rec["err"] = type(e).__name__ + ":" + str(e)[:100]
    finally:
        try:
            if ctx:
                await ctx.close()
        except Exception:
            pass
    rec["dur"] = round(time.time() - rec["t0"], 1)
    res.append(rec)
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("ev%-3d %s first=%-4s gated=%s clr=%s PASS=%s t=%-6s ifr=%d plink=%s 用时%.0fs" % (
        i, sid, rec["first"], rec["gated"], rec["cleared"], rec["pass"], rec["pass_t"], rec["max_ifr"],
        rec.get("plinks", "-"), rec["dur"]), flush=True)


async def main():
    urls = mkurls(NEV)[:NEV]
    evs = [(u, newsid(), i + 1) for i, u in enumerate(urls)]
    res = []
    async with async_playwright() as P:
        br = await P.chromium.launch(channel="chrome", headless=False, args=ARGS,
                                     ignore_default_args=["--enable-automation"])
        sem = asyncio.Semaphore(PAR)

        async def g(a, b, c):
            async with sem:
                await event(br, a, b, c, res)
        t0 = time.time()
        await asyncio.gather(*[g(a, b, c) for a, b, c in evs])
        wall = time.time() - t0
        await br.close()
    n = len(res)
    p429 = [r for r in res if r["first"] == 429]
    p403 = [r for r in res if r["first"] == 403]
    p200 = [r for r in res if r["first"] == 200]
    print("\n[%s] N=%d 并发%d 墙钟%.0fs 自过%d (%.0f%%) 拦门%d 门开%d 挂件出现过%d" % (
        MODE, n, PAR, wall, sum(r["pass"] for r in res), 100.0 * sum(r["pass"] for r in res) / n,
        sum(r["gated"] for r in res), sum(r["cleared"] for r in res), sum(1 for r in res if r["max_ifr"] > 0)))
    for lbl, grp in (("首响429", p429), ("首响403", p403), ("首响200", p200), ("其他", [r for r in res if r["first"] not in (429, 403, 200)])):
        if grp:
            pt = sorted(r["pass_t"] for r in grp if r["pass"])
            print("  %-7s n=%-3d 自过=%-3d (%.0f%%) 过人秒=%s" % (
                lbl, len(grp), sum(r["pass"] for r in grp), 100.0 * sum(r["pass"] for r in grp) / len(grp),
                ",".join("%.0f" % x for x in pt) or "-"))
    print("  出货：人链%d 手机%d  副数(事件)=%d  秒/副=%.1f" % (
        sum(r.get("plinks", 0) for r in res), sum(r.get("phones", 0) for r in res), n, wall * PAR / n))


asyncio.run(main())

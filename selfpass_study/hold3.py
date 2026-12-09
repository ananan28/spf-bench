# -*- coding: utf-8 -*-
"""SPF 同出口自救三刀（真流量，正版Chrome 干净指纹，不换 IP 不重开浏览器）：
  none    纯等 120s（空白对照，复现今天的 0/9）
  reload  挂到 20s 还没渲染出勾选框 -> 同一浏览器 reload，最多 3 次，之后继续等
  clear   一旦拿到 cf_clearance 就立刻重新导航靶页（票已到手，主动用它进门）
用法: python hold3.py <none|reload|clear> <车道> <事件数> <上限秒>
"""
import asyncio
import json
import os
import random
import re
import string
import sys
import time

from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "https://www.searchpeoplefree.com"
PH, PP, PW = "98.98.176.182", 1080, "uLN9GQyYzLdL"
PUSER = "QMhwzRMYO2Y7-region-US-sid-%s-t-30"

ARM = (sys.argv[1] if len(sys.argv) > 1 else "none").lower()
LANES = int(sys.argv[2]) if len(sys.argv) > 2 else 2
NEV = int(sys.argv[3]) if len(sys.argv) > 3 else 8
CAP = float(sys.argv[4]) if len(sys.argv) > 4 else 120.0

ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1280,900",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
RX_CHAL = re.compile(r"_cf_chl_opt|Just a moment|challenges\.cloudflare\.com", re.I)
RX_PLINK = re.compile(r'href="[^"]*/find/[^"/]+/[^"/]+"')
PROBE = """() => ({vis:document.visibilityState, ifr:document.querySelectorAll('iframe').length,
 cb:!!document.querySelector('input[type=checkbox],.cf-turnstile'),
 body:(document.body?document.body.innerText:'').replace(/\\s+/g,' ').slice(0,60)})"""

logf = open(os.path.join(HERE, "hold3_%s.jsonl" % ARM), "a", buffering=1, encoding="utf-8")


def fam_of(html, title, cards):
    low = (html or "").lower()
    if "attention required" in low:
        return "BLOCK"
    if cards or re.search(r"Showing\s+\d+\s*-", html or "") or "Confirmed on" in (html or ""):
        return "DATA"
    if RX_CHAL.search(html or "") or "just a moment" in (title or "").lower():
        return "CHAL"
    if len(html or "") < 300:
        return "SHELL"
    return "OTHER"


async def info(ctx):
    ip, org = "", ""
    try:
        p = await ctx.new_page()
        await p.goto("https://api.ipify.org?format=json", timeout=20000)
        ip = (re.search(r"([\d.]{7,15})", await p.inner_text("body")) or [None, "?"])[1]
        org = ""
        await p.close()
    except Exception as e:
        ip = "?" + type(e).__name__
    return ip, org


async def one(pw, url):
    sid = "S" + "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(11))
    t0 = time.time()
    tl, reloads, renav, flow, ip, org = [], 0, 0, "", "", ""
    browser = await pw.chromium.launch(headless=False, channel="chrome", args=ARGS,
                                       ignore_default_args=["--enable-automation"],
                                       proxy={"server": "http://%s:%d" % (PH, PP),
                                              "username": PUSER % sid, "password": PW})
    try:
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
        pg = await ctx.new_page()
        ip, org = await info(ctx)
        print("   .步 launch+ip ok %.1fs" % (time.time() - t0), flush=True)
        st = {}

        def on_resp(r):
            u = r.url
            if "searchpeoplefree" in u:
                if "precursor" in u:
                    st["flow"] = "precursor"
                if "orchestrate/chl_page" in u:
                    st["flow"] = "turnstile"
                if re.search(r"/find/[^/]+$", u.split("?")[0]) and r.status in (307, 429, 403):
                    st.setdefault("doc", []).append([round(time.time() - t0, 1), r.status])
        pg.on("response", on_resp)
        try:
            await pg.goto(url, timeout=25000, wait_until="domcontentloaded")
        except Exception as e:
            tl.append([round(time.time() - t0, 1), "NAVERR", type(e).__name__])
        print("   .步 goto 返回 %.1fs" % (time.time() - t0), flush=True)
        cleared_at = None
        last_renav = []
        fam_first = t_first = t_pass = None
        while time.time() - t0 < CAP:
            try:
                html = await pg.content()
                title = await pg.title()
                pb = await pg.evaluate(PROBE)
                cks = {c["name"] for c in await ctx.cookies(BASE)}
            except Exception:
                html, title, pb, cks = "", "", {}, set()
            cards = len(RX_PLINK.findall(html))
            f = fam_of(html, title, cards)
            tl.append([round(time.time() - t0, 1), f, len(html), pb.get("ifr"), pb.get("cb"), cards])
            if len(tl) <= 3 or len(tl) % 10 == 0:
                print("   .步 poll%d %s %.0fs len%d ifr%s" % (len(tl), f, time.time() - t0, len(html),
                                                              pb.get("ifr")), flush=True)
            if t_first is None:
                t_first, fam_first = round(time.time() - t0, 1), f
            if f == "DATA":
                t_pass = round(time.time() - t0, 1)
                break
            now = round(time.time() - t0, 1)
            if "cf_clearance" in cks and cleared_at is None:
                cleared_at = now
                if ARM == "clear":
                    try:
                        await pg.goto(url, timeout=25000, wait_until="domcontentloaded")
                        renav += 1
                    except Exception:
                        pass
            if ARM == "backoff" and cleared_at is not None and renav < 2 and 45 + 60 * renav <= now - cleared_at <= 49 + 60 * renav:
                try:
                    await pg.goto(url, timeout=25000, wait_until="domcontentloaded")
                    renav += 1
                except Exception:
                    pass
            if ARM == "retry" and (not last_renav or now - last_renav[-1] >= 10) and len(last_renav) < 9:
                last_renav.append(now)
                try:
                    await pg.goto(url, timeout=25000, wait_until="domcontentloaded")
                    renav += 1
                except Exception:
                    pass
            if ARM == "reload" and not pb.get("ifr") and now >= 20 * (reloads + 1) and reloads < 3:
                reloads += 1
                try:
                    await pg.reload(timeout=45000)
                except Exception:
                    pass
            await asyncio.sleep(2.0)
        cards_final = tl[-1][5] if tl else 0
        rec = {"arm": ARM, "sid": sid, "slug": url.rsplit("/", 1)[-1], "ip": ip, "org": org,
               "flow": st.get("flow", ""), "doc": st.get("doc", []), "first_fam": fam_first,
               "first_s": t_first, "pass_s": t_pass, "cleared_at": cleared_at, "reloads": reloads,
               "renav": renav, "cards": cards_final, "tl": tl, "wall": round(time.time() - t0, 1)}
        logf.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("  [%s] %-22s %-15s %-30s %-9s 首%s@%.0fs %s 票%s 挂%.0fs 人链%d" % (
            ARM, rec["slug"][:22], ip, (org or "")[:30], rec["flow"], fam_first, t_first or -1,
            ("进门@%.0fs" % t_pass) if t_pass else "未进",
            ("%.0fs" % cleared_at) if cleared_at else "-", rec["wall"], cards_final), flush=True)
        return rec
    finally:
        await browser.close()


async def worker(pw, q, out):
    for u in q:
        try:
            out.append(await one(pw, u))
        except Exception as e:
            print("  炸 %r" % (e,), flush=True)


async def main():
    tg = json.load(open(os.path.join(HERE, "targets.json"), encoding="utf-8"))
    random.seed(20261205)
    random.shuffle(tg)
    tg = tg[:NEV]
    out = []
    per = [tg[i::LANES] for i in range(LANES)]
    print("臂=%s 车道=%d 事件=%d 上限=%.0fs" % (ARM, LANES, len(tg), CAP), flush=True)
    async with async_playwright() as pw:
        await asyncio.gather(*[worker(pw, x, out) for x in per])
    gate = [r for r in out if r["first_fam"] in ("CHAL", "SHELL", "BLOCK")]
    ok = [r for r in gate if r["pass_s"]]
    tk = [r for r in gate if r["cleared_at"]]
    print("\n=== %s：事件%d 拦门%d 同出口进门%d/%d 拿到票%d/%d ===" % (
        ARM, len(out), len(gate), len(ok), len(gate), len(tk), len(gate)))
    if ok:
        ds = sorted(r["pass_s"] for r in ok)
        print("   进门耗时 中位%.0fs 全部%s" % (ds[len(ds) // 2], ds))
    print("   流型:", {f: sum(1 for r in out if r["flow"] == f) for f in {r["flow"] for r in out}})
    print("   文档429:", sum(1 for r in out if any(s == 429 for _, s in r["doc"])), "/", len(out))
    print("   reload 总次数:", sum(r["reloads"] for r in out))


if __name__ == "__main__":
    asyncio.run(main())

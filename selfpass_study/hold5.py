# -*- coding: utf-8 -*-
"""入口姿势三臂（同进程串行跑，同 6 个靶，新 sid 新 Chrome）：
  cold      直接深页（今天的基线复现，量文档 429 率）
  warm      先首页停 10s 再进深页（真人是从首页进来的）
  gref      带 Google referer 进深页（站点常给搜索来源放行）
每事件记录：文档请求状态序列、门流型(precursor/turnstile)、有没有票、进门秒数、出货。
用法: python hold5.py <cold|warm|gref> <车道> <事件数> <挂页秒>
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
ARM = (sys.argv[1] if len(sys.argv) > 1 else "cold").lower()
LANES = int(sys.argv[2]) if len(sys.argv) > 2 else 2
NEV = int(sys.argv[3]) if len(sys.argv) > 3 else 6
CAP = float(sys.argv[4]) if len(sys.argv) > 4 else 150.0

ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1280,900",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
RX_PLINK = re.compile(r'href="[^"]*/find/[^"/]+/[^"/]+"')
RX_CHAL = re.compile(r"_cf_chl_opt|Just a moment|challenges\.cloudflare\.com", re.I)
PROBE = "()=>({ifr:document.querySelectorAll('iframe').length,v:document.visibilityState})"
logf = open(os.path.join(HERE, "hold5_%s.jsonl" % ARM), "a", buffering=1, encoding="utf-8")
SRND = random.SystemRandom()
LEDGER = open(os.path.join(HERE, "sid_ledger.txt"), "a", buffering=1, encoding="utf-8")


def new_sid():
    for _ in range(50):
        v = "R" + "".join(SRND.choice(string.ascii_uppercase + string.digits) for _ in range(11))
        if v not in SEEN:
            SEEN.add(v)
            LEDGER.write("%s %s %s\n" % (ARM, v, time.strftime("%H:%M:%S")))
            return v
    raise RuntimeError("sid 撞了")


SEEN = set()
for _l in open(os.path.join(HERE, "sid_ledger.txt"), encoding="utf-8"):
    _p = _l.split()
    if len(_p) > 1:
        SEEN.add(_p[1])


def fam(h, t):
    low = (h or "").lower()
    if "attention required" in low:
        return "BLOCK"
    if RX_PLINK.findall(h or "") or re.search(r"Showing\s+\d+\s*-", h or "") or "Confirmed on" in (h or ""):
        return "DATA"
    if RX_CHAL.search(h or "") or "just a moment" in (t or "").lower():
        return "CHAL"
    return "SHELL" if len(h or "") < 300 else "OTHER"


async def one(pw, url):
    sid = new_sid()
    t0 = time.time()
    doc, flow, ip = [], [""], "?"
    renav, last_renav = 0, []
    browser = await pw.chromium.launch(headless=False, channel="chrome", args=ARGS,
                                       ignore_default_args=["--enable-automation"],
                                       proxy={"server": "http://%s:%d" % (PH, PP),
                                              "username": PUSER % sid, "password": PW})
    try:
        hdr = {"referer": "https://www.google.com/"} if ARM == "gref" else None
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US",
                                       extra_http_headers=hdr)
        pg = await ctx.new_page()
        try:
            p = await ctx.new_page()
            await p.goto("https://api.ipify.org?format=json", timeout=20000)
            ip = (re.search(r"([\d.]{7,15})", await p.inner_text("body")) or [None, "?"])[1]
            await p.close()
        except Exception:
            pass

        def on_resp(r):
            u = r.url
            if "searchpeoplefree" not in u:
                return
            if "precursor" in u:
                flow[0] = "precursor"
            elif "orchestrate/chl_page" in u:
                flow[0] = "turnstile"
            if re.search(r"/find/[^/?]+$", u.split("?")[0]):
                doc.append([round(time.time() - t0, 1), r.status])
        pg.on("response", on_resp)
        if ARM in ("warm", "warmclear"):
            try:
                await pg.goto(BASE + "/", timeout=25000, wait_until="domcontentloaded")
            except Exception:
                pass
            fam_home = fam(await pg.content(), await pg.title())
            await asyncio.sleep(10)
        else:
            fam_home = "-"
        try:
            await pg.goto(url, timeout=25000, wait_until="domcontentloaded")
        except Exception:
            pass
        t_first = fam_first = t_pass = cleared = None
        tl = []
        while time.time() - t0 < CAP:
            try:
                h = await pg.content()
                t = await pg.title()
                pb = await pg.evaluate(PROBE)
                cks = {c["name"] for c in await ctx.cookies(BASE)}
            except Exception:
                h, t, pb, cks = "", "", {}, set()
            f = fam(h, t)
            n = len(RX_PLINK.findall(h))
            tl.append([round(time.time() - t0, 1), f, len(h), pb.get("ifr"), n, "cf_clearance" in cks])
            if t_first is None:
                t_first, fam_first = round(time.time() - t0, 1), f
            if cleared is None and "cf_clearance" in cks:
                cleared = round(time.time() - t0, 1)
            now = round(time.time() - t0, 1)
            if ARM == "warmclear" and cleared is not None and renav < 4 and                     (not last_renav or now - last_renav[-1] >= 8):
                last_renav.append(now)
                try:
                    await pg.goto(url, timeout=25000, wait_until="domcontentloaded")
                    renav += 1
                except Exception:
                    pass
            if f == "DATA":
                t_pass = round(time.time() - t0, 1)
                break
            await asyncio.sleep(3.0)
        rec = {"arm": ARM, "sid": sid, "slug": url.rsplit("/", 1)[-1], "ip": ip, "flow": flow[0],
               "home_fam": fam_home, "doc": doc, "first_fam": fam_first, "first_s": t_first,
               "pass_s": t_pass, "cleared": cleared, "renav": renav, "cards": tl[-1][4] if tl else 0,
               "max_ifr": max([x[3] or 0 for x in tl] or [0]), "n429": sum(1 for _, s in doc if s == 429),
               "wall": round(time.time() - t0, 1), "tl": tl[:60]}
        logf.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("  [%s] %-21s %-15s %-9s 文档%s 票%s %s 挂件峰值%d 人链%d 墙%.0fs" % (
            ARM, rec["slug"][:21], ip, rec["flow"],
            "%d次429" % rec["n429"] if rec["n429"] else ("无429" if doc else "无记录"),
            ("%.0fs" % cleared) if cleared else "-",
            ("进门@%.0fs" % t_pass) if t_pass else "未进", rec["max_ifr"], rec["cards"], rec["wall"]), flush=True)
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
    async with async_playwright() as pw:
        await asyncio.gather(*[worker(pw, tg[i::LANES], out) for i in range(LANES)])
    gate = [r for r in out if r["first_fam"] != "DATA"]
    ok = [r for r in out if r["pass_s"]]
    print("\n=== %s：事件%d 拦门%d 进门%d 带票%d 出现429的事件%d 挂件渲染过的事件%d ===" % (
        ARM, len(out), len(gate), len(ok), sum(1 for r in out if r["cleared"]),
        sum(1 for r in out if r["n429"]), sum(1 for r in out if r["max_ifr"])))


if __name__ == "__main__":
    asyncio.run(main())

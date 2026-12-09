# -*- coding: utf-8 -*-
"""SPF 自过研究 v2：把门的"死活证据"采全 —— 可见性、错误、iframe 渲染、逐秒长度曲线。

臂:
  clean   正版Chrome，不打任何 navigator 补丁，加防遮挡节流开关，纯等
  stealth 同上但打老补丁（隔离补丁本身是不是元凶）
  raw     老姿势（打补丁 + 无防遮挡开关）= 今天 wait 臂的复现
  click   clean + 检测到勾选框就真鼠标点
  warm    clean + 先首页预热再进靶页
用法: python hold2.py <臂> <车道> <事件数> <挂页上限秒>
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

ARM = (sys.argv[1] if len(sys.argv) > 1 else "clean").lower()
LANES = int(sys.argv[2]) if len(sys.argv) > 2 else 1
NEV = int(sys.argv[3]) if len(sys.argv) > 3 else 4
CAP = float(sys.argv[4]) if len(sys.argv) > 4 else 120.0

PATCH = ("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
         "window.chrome={runtime:{}};navigator.plugins=[1,2,3,4,5];")
UNTHROTTLE = ["--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
              "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
BASE_ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1280,900"]

STEEL = ARM in ("stealth", "raw")
NOOTH = ARM == "raw"
ARGS = BASE_ARGS + ([] if NOOTH else UNTHROTTLE)
IGN = ["--enable-automation", "--disable extensions"] if ARM != "raw" else ["--disable extensions"]

RX_CHLOPT = re.compile(r"_cf_chl_opt")
RX_TURNS = re.compile(r"challenges\.cloudflare\.com|/turnstile/|cf-turnstile", re.I)
PROBE_JS = """() => ({
  vis: document.visibilityState, hid: document.hidden,
  ifr: document.querySelectorAll('iframe').length,
  iu: Array.from(document.querySelectorAll('iframe')).map(f=>(f.src||'').slice(0,60)),
  ts: !!document.querySelector('.cf-turnstile,#cf-turnstile,input[type=checkbox]'),
  frm: !!document.querySelector('#challenge-form,form[action*="challenge"]'),
  opt: typeof window._cf_chl_opt === 'object' ? Object.keys(window._cf_chl_opt).length : 0,
  done: (window._cf_chl_opt && (window._cf_chl_opt._a||window._cf_chl_opt.ended)) ? 1 : 0,
  body: (document.body?document.body.innerText:'').replace(/\\s+/g,' ').slice(0,90)
})"""

logf = open(os.path.join(HERE, "hold2_%s.jsonl" % ARM), "a", buffering=1, encoding="utf-8")


def new_sid():
    return "S" + "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(11))


def fam_of(html, title):
    t = (title or "").lower()
    h = html or ""
    low = h.lower()
    n_people = len(re.findall(r'href="/find/[^"/]+/[^"/]+"', h))
    n_cards = len(re.findall(r'<h2[^>]*class="[^"]*h2[^"]*"', h))
    if "attention required" in low or "error 1020" in low:
        return "BLOCK", n_cards, n_people
    if n_people >= 1 or re.search(r"Showing\s+\d+\s*-", h) or "Confirmed on" in h:
        return "DATA", n_cards, n_people
    if RX_CHLOPT.search(h) or RX_TURNS.search(h) or "just a moment" in t:
        return "CHAL", n_cards, n_people
    if len(h) < 300:
        return "SHELL", n_cards, n_people
    return "OTHER", n_cards, n_people


async def one_event(pw, url, ev_id):
    sid = new_sid()
    t0 = time.time()
    errs, cons = [], []
    tl = []
    ip = ""
    fam_first = t_first = t_pass = None
    p_first = {}
    clicks = []
    browser = await pw.chromium.launch(headless=False, channel="chrome", args=ARGS,
                                       ignore_default_args=IGN,
                                       proxy={"server": "http://%s:%d" % (PH, PP),
                                              "username": PUSER % sid, "password": PW})
    try:
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
        if STEEL:
            await ctx.add_init_script(PATCH)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(("perr", round(time.time() - t0, 1), str(e)[:140])))
        pg.on("console", lambda m: cons.append((m.type, round(time.time() - t0, 1), (m.text or "")[:140]))
              if m.type in ("error", "warning") else None)
        try:
            p = await ctx.new_page()
            await p.goto("https://api.ipify.org?format=json", timeout=20000)
            ip = re.sub(r'\D', '', (await p.inner_text("body")))[-15:]
            await p.close()
        except Exception:
            ip = "?"
        if ARM == "warm":
            try:
                await pg.goto(BASE + "/", timeout=45000)
                await asyncio.sleep(6)
            except Exception:
                pass
        try:
            await pg.goto(url, timeout=45000)
        except Exception as e:
            tl.append([round(time.time() - t0, 1), "NAVERR", type(e).__name__])
        fam_last = None
        while time.time() - t0 < CAP:
            try:
                html = await pg.content()
                title = await pg.title()
                probe = await pg.evaluate(PROBE_JS)
            except Exception as e:
                html, title, probe = "", "", {"err": type(e).__name__}
            f, cards, plinks = fam_of(html, title)
            fam_last = f
            tl.append([round(time.time() - t0, 1), f, len(html), probe.get("vis"), probe.get("ifr"),
                       probe.get("ts"), cards, plinks])
            if t_first is None:
                t_first, fam_first, p_first = round(time.time() - t0, 1), f, probe
                if f != "DATA":
                    try:
                        open(os.path.join(HERE, "d2_%s_%s.html" % (ARM, sid)), "w",
                             encoding="utf-8", errors="replace").write(html)
                    except Exception:
                        pass
            if f == "DATA":
                t_pass = round(time.time() - t0, 1)
                break
            if ARM == "click" and (probe.get("ts") or probe.get("ifr")):
                try:
                    box = None
                    for fr in pg.frames:
                        if "challenges.cloudflare.com" in (fr.url or ""):
                            el = await fr.query_selector('input[type="checkbox"]') or await fr.query_selector("label")
                            if el:
                                box = await el.bounding_box()
                                if box:
                                    await pg.mouse.click(box["x"] + box["width"] / 2,
                                                          box["y"] + box["height"] / 2, steps=8)
                                    clicks.append([round(time.time() - t0, 1), "frame"])
                except Exception:
                    pass
            await asyncio.sleep(2.0)
        rec = {"ev": ev_id, "arm": ARM, "sid": sid, "slug": url.rsplit("/", 1)[-1], "ip": ip,
               "first_fam": fam_first, "first_s": t_first, "pass_s": t_pass, "last_fam": fam_last,
               "p_first": p_first, "clicks": clicks, "tl": tl, "wall": round(time.time() - t0, 1),
               "errs": errs[:8], "cons": cons[:8]}
        logf.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("  [%s] %s ip%s 首%s@%.0fs %s 挂%.0fs vis=%s ifr=%s ts=%s 错%d" % (
            ARM, rec["slug"][:20], ip, fam_first, t_first or -1,
            ("自过@%.0fs" % t_pass) if t_pass else "未过", rec["wall"],
            p_first.get("vis"), p_first.get("ifr"), p_first.get("ts"), len(errs)), flush=True)
        return rec
    finally:
        await browser.close()


async def worker(pw, q):
    out = []
    for u in q:
        try:
            out.append(await one_event(pw, u, len(out)))
        except Exception as e:
            print("  炸: %r" % (e,), flush=True)
    return out


async def main():
    tg = json.load(open(os.path.join(HERE, "targets.json"), encoding="utf-8"))
    random.shuffle(tg)
    tg = tg[:NEV]
    per = [tg[i::LANES] for i in range(LANES)]
    print("臂=%s 车道=%d 事件=%d 上限=%.0fs 补丁=%s 防遮挡=%s 剥automation=%s" % (
        ARM, LANES, len(tg), CAP, STEEL, not NOOTH, ARM != "raw"), flush=True)
    async with async_playwright() as pw:
        res = await asyncio.gather(*[worker(pw, x) for x in per])
    rows = [r for x in res for r in x]
    gate = [r for r in rows if r["first_fam"] in ("CHAL", "SHELL", "BLOCK")]
    pas = [r for r in gate if r["pass_s"]]
    print("\n=== %s: 事件%d 裸进%d 拦门%d 自过%d/%d ===" % (
        ARM, len(rows), len(rows) - len(gate), len(gate), len(pas), len(gate)))
    if pas:
        ds = sorted(r["pass_s"] for r in pas)
        print("自过耗时 中位%.0fs 区间%s-%s" % (ds[len(ds) // 2], ds[0], ds[-1]))
    for r in rows[:3]:
        print("  %s 首探=%s" % (r["slug"], r["p_first"]))
        print("   曲线=", r["tl"][:12])
        print("   报错=", r["errs"][:3], r["cons"][:3])


if __name__ == "__main__":
    asyncio.run(main())

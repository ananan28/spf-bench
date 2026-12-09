# -*- coding: utf-8 -*-
"""SPF 自过研究（真流量，不碰 1207）：正版Chrome + 直连粘性住宅代理。

一次导航后死挂同一页，逐秒记录页族指纹，看 CF 门到底会不会自己开、要多久、需不需要动作。

用法: python hold.py <wait|human|click|warm|plain> <车道数> <每组事件数> <挂页上限秒>
每事件 = 新 sid + 新 Chrome（生产姿势），进门后不再换口、不再重导航。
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

ARM = (sys.argv[1] if len(sys.argv) > 1 else "wait").lower()
LANES = int(sys.argv[2]) if len(sys.argv) > 2 else 4
NEV = int(sys.argv[3]) if len(sys.argv) > 3 else 12
CAP = float(sys.argv[4]) if len(sys.argv) > 4 else 120.0

CHROME_ARGS = ["--disable-blink-features=AutomationControlled", "--no-first-run",
               "--no-default-browser-check", "--disable-infobars", "--window-size=1280,900"]
STEALTH = ("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
           "window.chrome={runtime:{}};navigator.plugins=[1,2,3,4,5];")

RX_TURNS = re.compile(r"challenges\.cloudflare\.com|/turnstile/|cf-turnstile", re.I)
RX_SITEKEY = re.compile(r"(?:sitekey|data-sitekey)[=\"']\s*:?\s*[\"']?([A-Za-z0-9\-_]{14,})")
RX_CHLOPT = re.compile(r"_cf_chl_opt")
RX_CP = re.compile(r"cdn-cgi/challenge-platform", re.I)

logf = open(os.path.join(HERE, "hold_%s.jsonl" % ARM), "a", buffering=1, encoding="utf-8")


def new_sid():
    return "S" + "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(11))


def fam_of(html, title, url):
    """(族, 指纹dict)"""
    t = (title or "").lower()
    h = html or ""
    fp = {"len": len(h), "chl_opt": bool(RX_CHLOPT.search(h)), "cp": bool(RX_CP.search(h)),
          "turnstile": bool(RX_TURNS.search(h)), "iframe": h.lower().count("<iframe"),
          "checkbox": ('type="checkbox"' in h.lower()), "verifier": ("verify you are human" in t or
                                                                     "verify you are human" in h.lower()),
          "justamoment": ("just a moment" in t or "请稍候" in t), "sitekey": bool(RX_SITEKEY.search(h))}
    low = h.lower()
    if "attention required" in low or '"error code": 1020' in low or "error 1020" in low:
        return "BLOCK", fp
    n_people = len(re.findall(r'href="/find/[^"/]+/[^"/]+"', h))
    n_cards = len(re.findall(r'<h2[^>]*class="[^"]*h2[^"]*"', h))
    shows = bool(re.search(r"Showing\s+\d+\s*-", h))
    fp["cards"] = n_cards
    fp["plinks"] = n_people
    if n_people >= 1 or shows or "Confirmed on" in h:
        return "DATA", fp
    if fp["chl_opt"] or fp["cp"] or fp["turnstile"] or fp["justamoment"]:
        return "CHAL", fp
    if len(h) < 300:
        return "SHELL", fp
    return "OTHER", fp


async def egress(ctx):
    try:
        p = await ctx.new_page()
        await p.goto("https://api.ipify.org?format=json", timeout=20000)
        ip = (await p.inner_text("body")).strip().strip('"{}').replace('"ip":', "").strip('"').strip()
        await p.close()
        return ip
    except Exception as e:
        return "ERR:" + type(e).__name__


async def human_move(pg):
    try:
        await pg.mouse.move(random.randint(120, 1100), random.randint(120, 700), steps=8)
        await pg.mouse.wheel(0, random.choice([120, 240, -120]))
    except Exception:
        pass


async def try_click(pg):
    """点 Cloudflare 勾选框：优先 iframe 包围盒中心，退而求其次点文案。"""
    hits = []
    try:
        for fr in pg.frames:
            u = (fr.url or "").lower()
            if "challenges.cloudflare.com" in u or "turnstile" in u:
                try:
                    el = await fr.query_selector('input[type="checkbox"]')
                    if el is None:
                        el = await fr.query_selector("label")
                    if el is not None:
                        bb = await el.bounding_box()
                        if bb:
                            await pg.mouse.click(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2, steps=6)
                            hits.append("frame-el")
                except Exception:
                    pass
    except Exception:
        pass
    if not hits:
        try:
            el = await pg.query_selector("#challenge-stage input[type=checkbox], .cf-turnstile input")
            if el is not None:
                await el.click()
                hits.append("dom")
        except Exception:
            pass
    return hits


async def one_event(pw, url, ev_id):
    sid = new_sid()
    t0 = time.time()
    t_nav = t_first = t_pass = None
    fam_first = None
    tl = []
    fams = {}
    clicks = []
    ip = ""
    aux = {"egress": ip}
    browser = await pw.chromium.launch(headless=False, channel="chrome", args=CHROME_ARGS,
                                       proxy={"server": "http://%s:%d" % (PH, PP),
                                              "username": PUSER % sid, "password": PW})
    try:
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
        await ctx.add_init_script(STEALTH)
        pg = await ctx.new_page()
        ip = await egress(ctx)
        aux["egress"] = ip
        if ARM == "warm":
            try:
                await pg.goto(BASE + "/", timeout=45000)
            except Exception:
                pass
            await asyncio.sleep(5)
        try:
            await pg.goto(url, timeout=45000)
        except Exception as e:
            tl.append([round(time.time() - t0, 1), "NAVERR", type(e).__name__])
        t_nav = round(time.time() - t0, 1)
        deadline = t0 + CAP
        fp = {}
        while time.time() < deadline:
            try:
                html = await pg.content()
                title = await pg.title()
            except Exception:
                html, title = "", ""
            f, fp = fam_of(html, title, pg.url)
            fams[f] = fams.get(f, 0) + 1
            tl.append([round(time.time() - t0, 1), f, fp["len"]])
            if t_first is None:
                t_first, fam_first = round(time.time() - t0, 1), f
                fam_first_fp = fp
                if f in ("CHAL", "SHELL", "OTHER", "BLOCK"):
                    try:
                        open(os.path.join(HERE, "dump_%s_%s.html" % (ARM, sid)), "w",
                             encoding="utf-8", errors="replace").write(html)
                    except Exception:
                        pass
            if f == "DATA":
                t_pass = round(time.time() - t0, 1)
                break
            if ARM == "human":
                await human_move(pg)
                await asyncio.sleep(2.0)
            elif ARM == "click":
                if fp.get("turnstile") or fp.get("iframe") or fp.get("checkbox"):
                    c = await try_click(pg)
                    if c:
                        clicks.append([round(time.time() - t0, 1), c])
                await asyncio.sleep(3.0)
            else:
                await asyncio.sleep(1.5)
        rec = {"ev": ev_id, "arm": ARM, "sid": sid, "url": url.rsplit("/", 1)[-1], "ip": ip,
               "nav_s": t_nav, "first_fam": fam_first, "first_s": t_first,
               "first_fp": locals().get("fam_first_fp", {}), "pass_s": t_pass,
               "fams": fams, "clicks": clicks, "cards": fp.get("cards", 0), "plinks": fp.get("plinks", 0),
               "wall": round(time.time() - t0, 1)}
        logf.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("  [%s ev%d] %s 出口%s 首族=%s@%.1fs -> %s 用时%.1fs 卡%s 人链%s" % (
            ARM, ev_id, url.rsplit("/", 1)[-1][:22], ip, fam_first, (t_first or -1),
            ("自过@%.1fs" % t_pass) if t_pass else "未过", rec["wall"], rec["cards"], rec["plinks"]), flush=True)
        return rec
    finally:
        await browser.close()


async def worker(pw, q, wid):
    out = []
    while q:
        url = q.pop(0)
        try:
            out.append(await one_event(pw, url, wid * 1000 + len(out)))
        except Exception as e:
            print("  [%s] 事件炸: %r" % (ARM, e), flush=True)
    return out


async def main():
    targets = json.load(open(os.path.join(HERE, "targets.json"), encoding="utf-8"))
    random.shuffle(targets)
    q = targets[: NEV * LANES] if False else targets[:NEV]
    per = [q[i::LANES] for i in range(LANES)]
    print("臂=%s 车道=%d 事件=%d 挂页上限=%.0fs" % (ARM, LANES, len(q), CAP), flush=True)
    async with async_playwright() as pw:
        res = await asyncio.gather(*[worker(pw, p, i) for i, p in enumerate(per)])
    rows = [r for x in res for r in x]
    n = len(rows)
    chal = [r for r in rows if r["first_fam"] in ("CHAL", "SHELL", "BLOCK")]
    gate = [r for r in rows if r["first_fam"] == "CHAL"]
    blk = [r for r in rows if r["first_fam"] == "BLOCK"]
    pas = [r for r in gate if r["pass_s"]]
    print("\n=== 臂 %s 汇总 ===" % ARM)
    print("事件 %d | 裸进(首族=DATA) %d | 托管挑战 %d | 硬拦BLOCK %d | 空壳 %d" % (
        n, sum(1 for r in rows if r["first_fam"] == "DATA"), len(gate), len(blk),
        sum(1 for r in rows if r["first_fam"] == "SHELL")))
    if gate:
        ds = sorted(r["pass_s"] for r in pas)
        print("挑战页自过 %d/%d  中位 %.1fs  最快 %s  最慢 %s" % (
            len(pas), len(gate), (ds[len(ds) // 2] if ds else -1), ds[:1], ds[-1:]))
    fp0 = {}
    for r in gate:
        for k, v in (r.get("first_fp") or {}).items():
            if v:
                fp0[k] = fp0.get(k, 0) + 1
    print("挑战页指纹命中计数:", fp0)
    print("点击动作发生次数:", sum(len(r["clicks"]) for r in rows))


if __name__ == "__main__":
    asyncio.run(main())

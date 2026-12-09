# -*- coding: utf-8 -*-
"""摇干净出口 + 吃满这条出口（真流量，一把 Chrome 到底）：
阶段1 摇号：新 sid 新 Chrome，导航后只看文档状态——出现 429 = 脏口立刻丢；先出 DATA = 干净口。
阶段2 吃满：在干净口上连读 N 页（姓名列表页 + 个人页混编），记每页秒数/人链/手机/有没有再撞门。
输出：摇中率、每次摇的秒数、一条干净口白吃几页、副/人。
用法: python chase.py <最多摇几次> <连读页数>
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
ROLLS = int(sys.argv[1]) if len(sys.argv) > 1 else 14
CHAIN = int(sys.argv[2]) if len(sys.argv) > 2 else 8
ROLL_WAIT = 28.0
ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1280,900",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
RX_PLINK = re.compile(r'href="[^"]*/find/[^"/]+/[^"/]+"')
RX_PHONE = re.compile(r"\(?[2-9]\d{2}\)?[-.\s]\d{3}[-.\s]\d{4}")
log = open(os.path.join(HERE, "chase.jsonl"), "a", buffering=1, encoding="utf-8")


def fam(h, t):
    low = (h or "").lower()
    if "attention required" in low:
        return "BLOCK"
    if RX_PLINK.findall(h or "") or re.search(r"Showing\s+\d+\s*-", h or ""):
        return "DATA"
    if "_cf_chl_opt" in low or "just a moment" in low or "challenges.cloudflare.com" in low:
        return "CHAL"
    return "SHELL" if len(h or "") < 300 else "OTHER"


async def roll(pw, url):
    """一次摇号：返回 (是否干净, 秒, sid, ip, 文档状态序列, 浏览器句柄或 None)"""
    sid = "S" + "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(11))
    doc = []
    browser = await pw.chromium.launch(headless=False, channel="chrome", args=ARGS,
                                       ignore_default_args=["--enable-automation"],
                                       proxy={"server": "http://%s:%d" % (PH, PP),
                                              "username": PUSER % sid, "password": PW})
    t0 = time.time()
    try:
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
        pg = await ctx.new_page()
        ip = "?"

        def on_resp(r):
            if "searchpeoplefree" in r.url and re.search(r"/find/[^/?]+$", r.url.split("?")[0]):
                doc.append([round(time.time() - t0, 1), r.status])
        pg.on("response", on_resp)
        try:
            await pg.goto(url, timeout=20000, wait_until="domcontentloaded")
        except Exception:
            pass
        while time.time() - t0 < ROLL_WAIT:
            if any(s == 429 for _, s in doc):
                await browser.close()
                return False, round(time.time() - t0, 1), sid, ip, list(doc), None
            try:
                f = fam(await pg.content(), await pg.title())
            except Exception:
                f = "ERR"
            if f == "DATA":
                try:
                    p2 = await ctx.new_page()
                    await p2.goto("https://api.ipify.org?format=json", timeout=15000)
                    ip = (re.search(r"([\d.]{7,15})", await p2.inner_text("body")) or [None, "?"])[1]
                    await p2.close()
                except Exception:
                    pass
                return True, round(time.time() - t0, 1), sid, ip, list(doc), (browser, ctx, pg)
            await asyncio.sleep(1.5)
        await browser.close()
        return False, round(time.time() - t0, 1), sid, ip, list(doc) + [["timeout", 0]], None
    except Exception:
        try:
            await browser.close()
        except Exception:
            pass
        return False, round(time.time() - t0, 1), sid, "?", list(doc) + [["crash", 0]], None


async def main():
    tg = json.load(open(os.path.join(HERE, "targets.json"), encoding="utf-8"))
    pers = json.load(open(os.path.join(HERE, "person_urls.json"), encoding="utf-8")) if \
        os.path.exists(os.path.join(HERE, "person_urls.json")) else []
    random.seed(112233)
    random.shuffle(tg)
    async with async_playwright() as pw:
        rolls = []
        clean = None
        for i in range(ROLLS):
            ok, dt, sid, ip, doc, handle = await roll(pw, tg[i])
            rolls.append({"i": i, "clean": ok, "s": dt, "ip": ip, "doc": doc})
            print("  摇%2d %-22s %-14s %5.1fs %s 文档%s" % (
                i, tg[i].rsplit("/", 1)[-1][:22], ip, dt, "干净" if ok else "脏",
                ",".join(str(s) for _, s in doc) or "-"), flush=True)
            if ok:
                clean = (handle, tg[i], i)
                break
        n_ok = sum(1 for r in rolls if r["clean"])
        print("\n摇号：共 %d 次，中 %d 次，累计 %.1fs（均值 %.1fs/次）" % (
            len(rolls), n_ok, sum(r["s"] for r in rolls), sum(r["s"] for r in rolls) / max(1, len(rolls))))
        if not clean:
            json.dump({"rolls": rolls, "chain": []}, open(os.path.join(HERE, "chase_fail.json"), "w"))
            await pw.chromium.close() if False else None
            return
        (browser, ctx, pg), first_url, hit_i = clean
        urls = [first_url] + tg[ROLLS:ROLLS + CHAIN - 1]
        rows = []
        T0 = time.time()
        for u in urls:
            t0 = time.time()
            try:
                await pg.goto(u, timeout=30000, wait_until="domcontentloaded")
            except Exception:
                pass
            f = "ERR"
            while time.time() - t0 < 60:
                try:
                    h = await pg.content()
                    t = await pg.title()
                except Exception:
                    h, t = "", ""
                f = fam(h, t)
                if f == "DATA":
                    break
                await asyncio.sleep(2.0)
            pl = RX_PLINK.findall(h) if f == "DATA" else []
            rows.append({"u": u.rsplit("/", 1)[-1][:26], "f": f, "s": round(time.time() - t0, 1),
                         "plinks": len(pl), "cards": len(re.findall(r'<h2[^>]*class="[^"]*h2', h)),
                         "phones": len(set(RX_PHONE.findall(h))), "kb": len(h) // 1024})
            print("    页%-26s %-5s %5.1fs 人链%-3d 卡%-3d 手机%-3d %dKB" % (
                rows[-1]["u"], f, rows[-1]["s"], rows[-1]["plinks"], rows[-1]["cards"],
                rows[-1]["phones"], rows[-1]["kb"]), flush=True)
            if f != "DATA":
                break
            await asyncio.sleep(1.0)
        rec = {"rolls": len(rolls), "roll_s": round(sum(r["s"] for r in rolls), 1), "hit": hit_i,
               "ip": rolls[hit_i]["ip"], "chain": rows, "chain_wall": round(time.time() - T0, 1),
               "browsers": len(rolls) + 1, "people": sum(r["plinks"] for r in rows)}
        log.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("\n=== 一条干净口：白吃 %d 页 / %.1fs，出货人链 %d，本轮副数 %d ===" % (
            len(rows), rec["chain_wall"], rec["people"], rec["browsers"]))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())

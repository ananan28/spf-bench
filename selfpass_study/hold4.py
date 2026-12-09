# -*- coding: utf-8 -*-
"""一票吃几页：同一出口同一浏览器，进门后连读 N 页，逐页记门型/秒数/出货。
这回答"自过值不值钱"——一次自过能白吃几页，才算 副/人 与 人/分钟。
用法: python hold4.py <连读页数> <车道> <事件数>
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
PAGES = int(sys.argv[1]) if len(sys.argv) > 1 else 6
LANES = int(sys.argv[2]) if len(sys.argv) > 2 else 2
NEV = int(sys.argv[3]) if len(sys.argv) > 3 else 3
HOLD = 90.0
ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1280,900",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]
RX_PLINK = re.compile(r'href="[^"]*/find/[^"/]+/[^"/]+"')
RX_PHONE = re.compile(r"\(?[2-9]\d{2}\)?[-.\s]\d{3}[-.\s]\d{4}")


def fam_of(h, t):
    low = (h or "").lower()
    if "attention required" in low:
        return "BLOCK"
    if RX_PLINK.findall(h or "") or re.search(r"Showing\s+\d+\s*-", h or "") or "Confirmed on" in (h or ""):
        return "DATA"
    if "_cf_chl_opt" in low or "just a moment" in low or "challenges.cloudflare.com" in low:
        return "CHAL"
    return "SHELL" if len(h or "") < 300 else "OTHER"


async def nav_hold(pg, ctx, url, hold):
    """导航 + 挂页等到 DATA 或超时；返回 (族, 秒, html, 是否付过挑战)"""
    t0 = time.time()
    try:
        await pg.goto(url, timeout=45000)
    except Exception:
        pass
    saw_chal = False
    while time.time() - t0 < hold:
        try:
            h = await pg.content()
            t = await pg.title()
        except Exception:
            h, t = "", ""
        f = fam_of(h, t)
        if f == "CHAL":
            saw_chal = True
        if f == "DATA":
            return f, round(time.time() - t0, 1), h, saw_chal
        await asyncio.sleep(2.0)
    return f, round(time.time() - t0, 1), h, saw_chal


async def one(pw, urls, k):
    sid = "S" + "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(11))
    T0 = time.time()
    rows = []
    browser = await pw.chromium.launch(headless=False, channel="chrome", args=ARGS,
                                       ignore_default_args=["--enable-automation"],
                                       proxy={"server": "http://%s:%d" % (PH, PP),
                                              "username": PUSER % sid, "password": PW})
    try:
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
        pg = await ctx.new_page()
        for u in urls:
            f, dt, h, chal = await nav_hold(pg, ctx, u, HOLD)
            pl = RX_PLINK.findall(h)
            rows.append({"url": u.rsplit("/", 1)[-1][:30], "fam": f, "s": dt, "chal": chal,
                         "plinks": len(pl), "cards": len(re.findall(r'<h2[^>]*class="[^"]*h2', h)),
                         "phones": len(set(RX_PHONE.findall(h))), "bytes": len(h)})
            print("    页%-28s %-5s %5.1fs 挑战%s 人链%-3d 手机%-3d %dKB" % (
                rows[-1]["url"], f, dt, "有" if chal else "-", len(pl), rows[-1]["phones"],
                len(h) // 1024), flush=True)
            if f != "DATA":
                break
        rec = {"sid": sid, "rows": rows, "wall": round(time.time() - T0, 1),
               "ok": sum(1 for r in rows if r["fam"] == "DATA"), "chal": sum(1 for r in rows if r["chal"])}
        open(os.path.join(HERE, "hold4.jsonl"), "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("  [副%d] 连读出货 %d/%d 页，撞门 %d 次，墙钟 %.1fs" % (k, rec["ok"], len(rows), rec["chal"],
                                                              rec["wall"]), flush=True)
        return rec
    finally:
        await browser.close()


async def main():
    tg = json.load(open(os.path.join(HERE, "targets.json"), encoding="utf-8"))
    random.seed(4242)
    random.shuffle(tg)
    jobs = [tg[i * PAGES:(i + 1) * PAGES] for i in range(NEV)]
    async with async_playwright() as pw:
        res = await asyncio.gather(*[one(pw, j, i) for i, j in enumerate(jobs) if len(j) == PAGES])
    if not res:
        return
    tot_pages = sum(len(r["rows"]) for r in res)
    ok = sum(r["ok"] for r in res)
    ch = sum(r["chal"] for r in res)
    ppl = sum(r["rows"][0]["plinks"] for r in res if r["rows"])
    print("\n=== 一票吃几页 ===")
    print("副数 %d｜尝试页 %d｜出货页 %d｜其中撞过门 %d｜入口列表页人链合计 %d" % (len(res), tot_pages, ok, ch, ppl))
    for r in res:
        print("  副: %s" % " ".join("%s%s" % (x["fam"][0], int(x["s"])) for x in r["rows"]))


if __name__ == "__main__":
    asyncio.run(main())

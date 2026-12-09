# -*- coding: utf-8 -*-
"""钉死 SPF 挑战页的死因：逐请求记状态码，看 CF challenge-platform 那几个脚本/PAT 到底是不是被 429。
用法: python why.py <事件数> <挂页秒> [homepage]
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
NEV = int(sys.argv[1]) if len(sys.argv) > 1 else 3
CAP = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
WANT = (sys.argv[3] if len(sys.argv) > 3 else "")

ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1280,900",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]


async def one(pw, url, idx):
    sid = "S" + "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(11))
    t0 = time.time()
    reqs = []
    browser = await pw.chromium.launch(headless=False, channel="chrome", args=ARGS,
                                       ignore_default_args=["--enable-automation"],
                                       proxy={"server": "http://%s:%d" % (PH, PP),
                                              "username": PUSER % sid, "password": PW})
    try:
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
        pg = await ctx.new_page()

        def on_resp(r):
            try:
                u = r.url
            except Exception:
                return
            if "searchpeoplefree" in u or "challenges.cloudflare" in u or "cloudflare" in u:
                reqs.append([round(time.time() - t0, 1), r.status, u.replace(BASE, "")[:110]])
        pg.on("response", on_resp)
        try:
            await pg.goto(url, timeout=45000)
        except Exception as e:
            reqs.append([round(time.time() - t0, 1), "NAV_" + type(e).__name__, url[:80]])
        await asyncio.sleep(CAP)
        title = await pg.title()
        html = await pg.content()
        ck = [c["name"] for c in await ctx.cookies(BASE)]
        rec = {"i": idx, "sid": sid, "url": url[-34:], "title": title[:40], "len": len(html),
               "plinks": len(re.findall(r'href="/find/[^"/]+/[^"/]+"', html)),
               "cookies": ck, "reqs": reqs, "wall": round(time.time() - t0, 1)}
        open(os.path.join(HERE, "why_%d.html" % idx), "w", encoding="utf-8", errors="replace").write(html)
        print("\n### 事件%d sid=%s 标题=%r 正文%d 人链%d cookies=%s" % (
            idx, sid, title[:34], rec["len"], rec["plinks"], ",".join(ck) or "-"), flush=True)
        for r in reqs[:26]:
            if r[1] != 200 or "challenge" in r[2] or "pat" in r[2]:
                print("   %6.1fs %5s %s" % (r[0], r[1], r[2]))
        print("   非200 计数:", sum(1 for r in reqs if r[1] not in (200, 204, 301, 302, 304)))
        open(os.path.join(HERE, "why.jsonl"), "a", buffering=1, encoding="utf-8").write(
            json.dumps(rec, ensure_ascii=False) + "\n")
        return rec
    finally:
        await browser.close()


async def main():
    tg = json.load(open(os.path.join(HERE, "targets.json"), encoding="utf-8"))
    random.shuffle(tg)
    async with async_playwright() as pw:
        for i in range(NEV):
            await one(pw, BASE + "/" if WANT == "homepage" else tg[i], i)


if __name__ == "__main__":
    asyncio.run(main())

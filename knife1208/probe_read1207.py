# -*- coding: utf-8 -*-
"""用真常量 + 真 Lane.read 记录导航/页族时间线，钉死「谁在重置 CF 挑战」。不开网。"""
import asyncio
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "mod"))
import engine_fps as fps  # noqa: E402
import engine_spf as spf  # noqa: E402

print("出厂常量: BLANK_WAIT=%s BLANK_RETRY=%s PAGE_CAP_S=%s EMPTY_SETTLE_S=%s TRANSIENT=%s"
      % (spf.BLANK_WAIT, spf.BLANK_RETRY, spf.PAGE_CAP_S, spf.EMPTY_SETTLE_S, spf.TRANSIENT))
CHAL = "<html><title>Just a moment...</title><script>window._cf_chl_opt={x:1}</script>"
LIST_OK = ('<html><head><title>People at 1 Main St</title></head><body>'
           '<h2 class="h2"><a href="/find/tx/austin-st/ABCDEFGH">John D</a></h2>'
           '<h3>Age <span>44</span></h3><div>(512) 555-0100 - Wireless Phone</div>'
           '<p>Showing 1 - 20 of 30 People</p></body></html>')
BLOCK = "<html><h1>Attention Required! | Cloudflare</h1></html>"


def mk(script, delay):
    ev = []
    t0 = time.time()

    class Tab:
        async def get(self, url):
            ev.append(("get", round(time.time() - t0, 2)))

    class Lane:
        def __init__(self):
            self.tab = Tab()
            self.opt = {"nav_stop": 9.0}
            self.stat = {"opens": 0, "us_skips": 0, "reads": 0, "navs": 0, "renav": 0, "mem_wait_s": 0.0}

        def log(self, m):
            ev.append(("log", round(time.time() - t0, 2), m[:40]))

        async def _nav_race(self, url):
            ev.append(("nav", round(time.time() - t0, 2)))
            return False

    async def content(tab):
        await asyncio.sleep(delay)
        k = min(len([e for e in ev if e[0] == "poll"]), len(script) - 1)
        v = script[k]
        ev.append(("poll", round(time.time() - t0, 2), spf.fam_of(v)[0]))
        return v

    fps._content = content
    return Lane(), ev


async def run(name, script, delay=0.30):
    lane, ev = mk(script, delay)
    t0 = time.time()
    fam, body = await spf.Lane.read(lane, "u", "listing")
    navs = [e[1] for e in ev if e[0] == "nav"]
    fams = []
    for e in ev:
        if e[0] == "poll":
            if not fams or fams[-1][0] != e[2]:
                fams.append((e[2], e[1]))
    print("%-26s 用时%.1fs 导航%d次%s 返回=%s" % (name, time.time() - t0, len(navs), navs, fam))
    print("      页族变化:", fams)
    print("      统计:", lane.stat)


async def main():
    await run("一直挑战页", [CHAL] * 60)
    await run("一直黑名单页", [BLOCK] * 60)
    await run("空壳后长成真页", ["", "", "", "", "", "", "", "", "", LIST_OK] * 6)
    await run("一直空壳", [""] * 60)
    await run("挑战 8s 后自过", [CHAL] * 24 + [LIST_OK] * 30)


asyncio.run(main())

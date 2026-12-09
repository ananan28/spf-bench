# -*- coding: utf-8 -*-
"""刀 K（撞挑战页原地等）离线自证：真 fam_of + 真 Lane.read + 假页面流，不开网不花钱。"""
import asyncio
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "mod"))
sys.path.insert(0, HERE)
import engine_fps as fps  # noqa: E402
import engine_spf as spf  # noqa: E402

CHAL = "<html><title>Just a moment...</title><script>window._cf_chl_opt={x:1}</script>"
LIST_OK = ('<html><head><title>People at 1 Main St</title></head><body>'
           '<h2 class="h2"><a href="/find/tx/austin-st/ABCDEFGH">John D</a></h2>'
           '<h3>Age <span>44</span></h3><div>(512) 555-0100 - Wireless Phone</div>'
           '<p>Showing 1 - 20 of 30 People</p></body></html>')
BLOCK = "<html><h1>Attention Required! | Cloudflare</h1></html>"
fails = []


def mk(script, pass_at, cheap_state=None):
    box = {"navs": 0, "poll": 0, "logs": [], "evals": 0}

    class Tab:
        async def get(self, url):
            box["navs"] += 1

        async def evaluate(self, js):
            box["evals"] += 1
            return cheap_state or (CHAL + "\u0001https://x\u00011\u000198000")

    class Lane:
        def __init__(self):
            self.tab = Tab()
            self.idx = 3
            self.opt = {"nav_stop": 9.0}
            self.stat = {"opens": 0, "us_skips": 0, "reads": 0, "navs": 0, "renav": 0, "mem_wait_s": 0.0}
            self._settle_left = 1

        def log(self, m):
            box["logs"].append(m)

        async def _nav_race(self, url):
            box["navs"] += 1
            return False

    async def content(tab):
        box["poll"] += 1
        await asyncio.sleep(0.2)
        return script if box["poll"] >= pass_at else CHAL

    fps._content = content
    return Lane(), box


async def case(name, script, pass_at, want):
    for m in list(sys.modules):
        if m == "knife_1208":
            del sys.modules[m]
    os.environ["KNIFE"] = "K"
    os.environ["SETTLE_S"] = "3"
    import knife_1208 as k
    st = k.install(spf, None, fps, None)[1]["计数器"]
    for key in want.get("_reset", {}):
        st[key] = want["_reset"][key]
    lane, box = mk(script, pass_at, want.get("_cheap"))
    for a, b in want.get("_pre", ()):
        setattr(lane, a, b)
    t0 = time.time()
    fam, body = await spf.Lane.read(lane, "u", "listing")
    dt = round(time.time() - t0, 1)
    got = {"fam": fam, "navs": box["navs"], "chal_ret": st["chal_ret"], "pass": st["settle_pass"],
           "timeout": st["settle_timeout"], "budget_off": st["budget_off"], "secs": dt,
           "cheap": st["poll_cheap"], "full": st["poll_full"], "logs": len(box["logs"])}
    ok = all((v[0] <= got[k2] <= v[1]) if isinstance(v, tuple) else got[k2] == v
             for k2, v in want.items() if not k2.startswith("_"))
    print("  %s %-26s %s" % ("OK  " if ok else "FAIL", name, {x: y for x, y in got.items() if x != "logs"}))
    if not ok:
        print("        期望:", {x: y for x, y in want.items() if not x.startswith("_")})
        fails.append(name)


async def main():
    print("出厂基线（不挂刀）：")
    lane, box = mk(CHAL, 99)
    t0 = time.time()
    fam, _b = await spf.Lane.read(lane, "u", "listing")
    print("  出厂 read 撞挑战页：返回=%s 用时=%.2fs 导航%d次 轮询%d次  ← 一次都不等"
          % (fam, time.time() - t0, box["navs"], box["poll"]))
    if box["poll"] != 1 or time.time() - t0 > 1.0:
        fails.append("出厂基线形态变了")

    print("挂刀 K：")
    await case("挑战 2 跳后自过", LIST_OK, 3, {"fam": "地址列表页", "pass": 1, "timeout": 0, "navs": 1, "budget_off": 0})
    await case("等满不过 判撞页", CHAL, 99, {"fam": "CF挑战页", "pass": 0, "timeout": 1, "navs": 1})
    await case("黑名单不许等", BLOCK, 1, {"fam": "黑名单页(CF拒绝)", "chal_ret": 0, "pass": 0, "timeout": 0})
    await case("真列表页不动", LIST_OK, 1, {"fam": "地址列表页", "chal_ret": 0, "pass": 0})
    await case("预算用尽不再等", CHAL, 99, {"fam": "CF挑战页", "budget_off": 1, "timeout": 0, "_pre": [("_settle_left", 0)]})
    print("挂刀 K + 便宜轮询（POLL=c）：")
    os.environ["POLL"] = "c"
    GONE = "People at 1 Main St\u0001https://www.searchpeoplefree.com/x\u00010\u000170123"
    await case("便宜层说过了并确认", LIST_OK, 2, {"fam": "地址列表页", "cheap": (1, 1), "pass": 1, "timeout": 0,
                                                 "navs": 1, "_cheap": GONE})
    await case("便宜层说还在等", CHAL, 99, {"fam": "CF挑战页", "cheap": (2, 6), "pass": 0, "timeout": 1, "navs": 1})
    os.environ["POLL"] = "full"
    print()
    print("总结:", "刀K 控制流成立，可以上真站" if not fails else "有 %d 条不过：%s" % (len(fails), fails))
    return 0 if not fails else 1


sys.exit(asyncio.run(main()))

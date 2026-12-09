# -*- coding: utf-8 -*-
"""离线自证刀 S：假页面剧本复现 12-05 解剖量到的真实时间线，看谁能在自过后拿到数据页。

  python proof_S1208.py K   → 旧刀 K 的姿势（标记一消失就返回，落进 other）
  python proof_S1208.py S   → 新刀 S 的姿势（原地等落地 / 原地重导航）

剧本不是随手编的：每个台阶都对应 ab/autopsy_093641.jsonl 里量到的秒位（4s 装 turnstile、
8s 建隐藏 input、16s 摘组件+整页正文变 0KB、随后才长回真页）。
先自证剧本本身（fam_of 对各台阶的判族），再比两把刀，否则测的是空气。
"""
import asyncio
import os
import sys
import time

os.environ.setdefault("SETTLE_S", "60")
os.environ.setdefault("LAND_S", "30")
os.environ.setdefault("RENAV", "8")
os.environ.setdefault("SETTLE_PER_ADDR", "1")
MODE = (sys.argv[1] if len(sys.argv) > 1 else "S").upper()

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "mod"))

import engine_fps as fps        # noqa: E402
import engine_spf as spf        # noqa: E402
import knife_1208 as knife      # noqa: E402

TRANS = ("空壳", "other")
CHAL = ('<html><head><title>Just a moment...</title></head><body>'
        '<script>window._cf_chl_opt={cType:"managed"};</script>'
        '<div>Checking your connection</div>' + 'x' * 6000 + '</body></html>')
CHAL_TS = CHAL.replace('cType:"managed"', 'cType:"managed",k:"v"') + \
    '<script src="https://challenges.cloudflare.com/turnstile/v0/g/7f8c/api.js"></script>'
CHAL_RESP = CHAL_TS + '<input name="cf-turnstile-response" id="cf-chl-widget-a1_response" value="">'
JUMP = ""                                        # 解剖里 pass 行的整页正文 = 0KB
SHELL = "<html><head><title>searchpeoplefree</title></head><body><div class='app'></div></body></html>"
LIST_OK = ('<html><head><title>People at 1 Main St</title></head><body>'
           '<h2 class="h2"><a href="/find/tx/austin-st/ABCDEFGH">John D</a></h2>'
           '<h3>Age <span>44</span></h3><div>(512) 555-0100 - Wireless Phone</div>'
           '<p>Showing 1 - 20 of 30 People</p></body></html>')

STEPS = [(0, CHAL, "t<4 纯挑战页"), (4, CHAL_TS, "4s turnstile api.js 到位"),
         (8, CHAL_RESP, "8s 隐藏 input 建好(value 空)"), (10, JUMP, "10s 标记消失/整页 0KB"),
         (12, SHELL, "12s 站点外壳"), (14, LIST_OK, "14s 真列表页")]

print("== 剧本自证：各台阶出厂 fam_of 判族 ==")
for _s, body, tag in STEPS:
    f, m = spf.fam_of(body)
    print("  %-28s len=%-6d fam=%s%s" % (tag, len(body), f, "  ←TRANS" if f in TRANS else ""))
assert spf.fam_of(CHAL)[0] == "CF挑战页", "剧本没造出挑战页，测不得"
assert spf.fam_of(LIST_OK)[0] not in TRANS + ("CF挑战页",), "剧本没造出真页"
assert spf.fam_of(JUMP)[0] in TRANS, "跳转中的 0KB 页必须被判成 TRANS（这正是解剖看到的）"
print("  PASS 剧本自证")

t0 = [0.0]
ncontent = [0]


def page_now():
    el = time.time() - t0[0]
    body = STEPS[0][1]
    for s, b, _tag in STEPS:
        if el >= s:
            body = b
    return body


async def fake_content(tab):
    ncontent[0] += 1
    return page_now()


fps._content = fake_content
CLOSES = [0]
NAV = [0]


class Tab:
    async def get(self, url):
        NAV[0] += 1


class Lane:
    idx = 0

    def __init__(self):
        self.tab = Tab()
        self.opt = {"nav_stop": 9.0}
        self.stat = {"opens": 0, "us_skips": 0, "reads": 0, "navs": 0, "renav": 0, "mem_wait_s": 0.0}

    def log(self, m):
        print("      log:", str(m)[:110])

    async def close(self):
        CLOSES[0] += 1

    async def _nav_race(self, url):
        NAV[0] += 1
        return False


async def main():
    if MODE == "S":
        proof = knife._install_S(spf, None, fps, None)
    else:
        os.environ["AUTOPSY"] = ""
        proof = knife._install_K(spf, None, fps, None, auto=False)
    st = knife.STATS[MODE]
    print("== 挂载 %s: %s" % (MODE, str(proof[0])[:150]))
    lane = Lane()
    t0[0] = time.time()
    if MODE == "S":
        lane._s_left = 1
        fam, body = await spf.Lane.read(lane, "u", "listing")
    else:
        lane._settle_left = 1
        fam, body = await spf.Lane.read(lane, "u", "listing")
    el = round(time.time() - t0[0], 1)
    ok = fam not in TRANS + ("CF挑战页",)
    print("== %s 结果: 返回族=%s 用时%.1fs 正文%d字 取页%d次 导航%d次 close%d次 计数器=%s" % (
        MODE, fam, el, len(body or ""), ncontent[0], NAV[0], CLOSES[0], st))
    print("   判定: %s" % ("拿到真页，没重开浏览器" if ok and CLOSES[0] == 0 else
                        "没落地（%s）" % ("返回的就是 TRANSIENT，上层会重开" if fam in TRANS else fam)))
    return 0 if (ok == (MODE == "S")) else 1


sys.exit(asyncio.run(main()))

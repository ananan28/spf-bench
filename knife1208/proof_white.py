# -*- coding: utf-8 -*-
"""离线自证刀 S 的白页等待：断连/证书页不再 0.3s 交回上层秒切，而是原地重导航等恢复。

  python proof_white.py 1   → 白页重导航后恢复真列表页（落地，没重开浏览器）
  python proof_white.py 2   → 白页重导航变挑战页 → 挑战等待等满 → 交回上层换出口
  python proof_white.py 3   → 白页一直不恢复 → 等满交回上层换出口（1207 老重试）

orig_read 用真 engine_spf.Lane.read（出厂流程：导航 + fam_of 判族），
页面由假 Tab.get + 假 fps._content 按时间剧本供给。先自证剧本判族，再跑刀 S。
"""
import asyncio
import os
import sys
import time

SCENE = (sys.argv[1] if len(sys.argv) > 1 else "1")
os.environ.setdefault("SETTLE_S", "8" if SCENE == "1" else "6")
os.environ.setdefault("LAND_S", "4")
os.environ.setdefault("RENAV", "3")
os.environ.setdefault("SETTLE_PER_ADDR", "2")

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "mod"))

import engine_fps as fps        # noqa: E402
import engine_spf as spf        # noqa: E402
import knife_1208 as knife      # noqa: E402

DEAD = ("<html><head><title>无法访问此网站</title></head><body>"
        "net::err_connection_reset 该网页无法正常运作</body></html>")
CHAL = ('<html><head><title>Just a moment...</title></head><body>'
        '<script>window._cf_chl_opt={cType:"managed"};</script>'
        '<div>Checking your connection</div>' + 'x' * 6000 + '</body></html>')
LIST_OK = ('<html><head><title>People at 1 Main St</title></head><body>'
           '<h2 class="h2"><a href="/find/tx/austin-st/ABCDEFGH">John D</a></h2>'
           '<h3>Age <span>44</span></h3><div>(512) 555-0100 - Wireless Phone</div>'
           '<p>Showing 1 - 20 of 30 People</p></body></html>')

print("== 剧本自证（真 fam_of 判族）==")
for name, b in (("断连/证书页", DEAD), ("CF挑战页", CHAL), ("地址列表页", LIST_OK)):
    f, m = spf.fam_of(b)
    print("  %-14s -> %s" % (name, f))
assert spf.fam_of(DEAD)[0] == "断连/证书页", "剧本没造出断连/证书页"
assert spf.fam_of(CHAL)[0] == "CF挑战页"
assert spf.fam_of(LIST_OK)[0] == "地址列表页"
print("  PASS")

# 时间剧本：STEPS = [(秒位, 页面, 标签)]，el 过了秒位就切到该页
if SCENE == "1":
    STEPS = [(0, DEAD, "断连页"), (6, LIST_OK, "6s 恢复真列表页")]
elif SCENE == "2":
    STEPS = [(0, DEAD, "断连页"), (3, CHAL, "3s 变挑战页")]
else:
    STEPS = [(0, DEAD, "一直断连页")]

t0 = [0.0]
ncontent = [0]
NAV = [0]
CLOSES = [0]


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
    proof = knife._install_S(spf, None, fps, None)
    st = knife.STATS["S"]
    print("== 挂载 S: %s" % str(proof[0])[:120])
    lane = Lane()
    t0[0] = time.time()
    lane._s_left = int(os.environ["SETTLE_PER_ADDR"])
    fam, body = await spf.Lane.read(lane, "u", "listing")
    el = round(time.time() - t0[0], 1)
    print("== 结果: 返回族=%s 用时%.1fs 导航%d次 取页%d次 close%d次" % (
        fam, el, NAV[0], ncontent[0], CLOSES[0]))
    print("   计数器 dead_renav=%d dead_recover=%d dead_timeout=%d dead_to_chal=%d settle_timeout=%d"
          % (st["dead_renav"], st["dead_recover"], st["dead_timeout"],
             st["dead_to_chal"], st["settle_timeout"]))
    ok = {"1": fam == "地址列表页" and st["dead_recover"] >= 1 and CLOSES[0] == 0,
          "2": fam == "CF挑战页" and st["dead_to_chal"] == 1 and st["settle_timeout"] == 1,
          "3": fam == "断连/证书页" and st["dead_timeout"] == 1 and st["dead_recover"] == 0}[SCENE]
    print("   判定: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


sys.exit(asyncio.run(main()))

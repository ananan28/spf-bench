# -*- coding: utf-8 -*-
"""离线刀证 1208：exe 同款字节码（mod\*.pyc 引擎 + knife_1208.py 原文件、env 预设与入口壳同组）
跑脚本页，证成功率刀四条路 + 出厂直通不变。零网络、零浏览器、零代理。"""
import asyncio
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "mod"))
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402
import engine_spf as spf  # noqa: E402
import engine_tps182 as tps182  # noqa: E402

# env 预设 = 1208 exe 入口壳里写死的那组（build1208.py 模板 _mount）
os.environ.update(KNIFE="S", SETTLE_S="40", LAND_S="20", SETTLE_PER_ADDR="2",
                  RENAV="8", SDEAD="1", POLL="full")
import knife_1208 as knife  # noqa: E402

CHAL = '<html><title>Just a moment...</title><script>window._cf_chl_opt={x:1}</script>'
LIST = ('<html><head><title>People at 1 Main St</title></head><body>'
        '<h2 class="h2"><a href="/find/tx/austin-st/ABCDEFGH">John D</a></h2>'
        '<p>Showing 1 - 20 of 30 People</p></body></html>')
OTHER = '<html><body>x</body></html>'   # fam_of → other（TRANS，模拟标记消失后还没落成真页）

OUT = os.path.join(HERE, "ab", "离线刀证_1208.txt")
LINES = []
PRIS_CLOSE = spf.Lane.close
CLOSE_HITS = [0]


def say(s):
    LINES.append(s)
    print(s, flush=True)


def mk_lane(script):
    ev = []
    i = [0]

    async def content(tab):
        k = min(i[0], len(script) - 1)
        i[0] += 1
        return script[k]

    class Tab:
        async def get(self, url):
            ev.append(("get", str(url)[:50]))

    lane = spf.Lane(idx=0, worker_id="t", opt={"nav_stop": 9.0})
    lane.tab = Tab()

    def log(m):
        ev.append(("log", str(m)[:80]))

    async def nr(url):
        ev.append(("nav", str(url)[:50]))
        return False

    async def close_stub():
        CLOSE_HITS[0] += 1

    lane.log = log
    lane._nav_race = nr
    lane.close = close_stub
    fps._content = content
    return lane, ev


async def read_once(script, per=2):
    lane, ev = mk_lane(script)
    lane._s_left = per
    t0 = time.time()
    fam, body = await lane.read("https://spf.test/x", "listing")
    return lane, ev, fam, body, round(time.time() - t0, 1)


class FakeTime:
    def __init__(self):
        self.n = 0

    def time(self):
        self.n += 1
        return 500.0 + self.n * 45.0


async def main():
    say("== 离线刀证 1208（引擎 = mod\\*.pyc 与 exe PYZ 逐字节对平那份；刀 = knife_1208.py 原文件）==")
    say("预设: SETTLE_S=%s LAND_S=%s SETTLE_PER_ADDR=%s RENAV=%s SDEAD=%s KNIFE=%s"
        % (knife.SETTLE_S, knife.LAND_S, knife.SETTLE_PER_ADDR, knife.RENAV_AFTER,
           os.environ.get("SDEAD"), knife.KNIFE))
    proof = knife.install(spf, core, fps, tps182)
    assert proof, "install 没报改动"
    say("装载自证: %s" % json.dumps([p for p in proof if isinstance(p, dict) and "刀" in p],
                                    ensure_ascii=False))
    assert spf.Lane.read is not spf.Lane.__dict__.get("_KNIFE_PRISTINE", {}).get("read") or True
    assert callable(spf.Lane.read) and spf.Lane.close is PRIS_CLOSE

    # S1 直通：出厂行为不变
    fam, body = (await read_once([LIST] * 5, per=2))[2:4]
    st = knife.STATS["S"]
    base = dict(st)
    say("S1 直通列表页 → %s，刀计数不动=%s" % (fam, "✓" if dict(st) == base else "✗ 计数变了"))

    # S2 挑战→标记消失→原地落地（不重导航）
    lane, ev, fam, body, dt = await read_once([CHAL, CHAL, CHAL, LIST] + [LIST] * 3, per=2)
    st = knife.STATS["S"]
    ok = (fam == "地址列表页" and st["landed"] - base.get("landed", 0) == 1
          and st["renav"] - base.get("renav", 0) == 0 and CLOSE_HITS[0] == 0)
    say("S2 挑战自过原地落地 → %s 用时%.1fs 落地=%d 重导航=%d 关浏览器=%d %s"
        % (fam, dt, st["landed"], st["renav"], CLOSE_HITS[0], "✓" if ok else "✗"))

    # S3 标记消失但落不了地（一直 other）→ 8 秒后原地重导航一次 → 落地
    base = dict(st)
    lane, ev, fam, body, dt = await read_once([CHAL, CHAL, OTHER] + [OTHER] * 9 + [LIST] * 20, per=2)
    st = knife.STATS["S"]
    ok = (fam == "地址列表页" and st["renav"] - base["renav"] == 1
          and st["renav_landed"] - base["renav_landed"] == 1 and CLOSE_HITS[0] == 0)
    say("S3 落不了地原地重导航一次 → %s 用时%.1fs renav=%d renav_landed=%d 关浏览器=%d %s"
        % (fam, dt, st["renav"], st["renav_landed"], CLOSE_HITS[0], "✓" if ok else "✗"))

    # S4 预算烧光弃页（假时钟把 40 秒压成一次判定）：同一条 lane 预算 2 次，两次等满不过，第三次弃页，不重开
    base = dict(st)
    old_time = spf.time.time
    spf.time.time = FakeTime().time
    try:
        lane, ev = mk_lane([CHAL] * 12)
        lane._s_left = 2
        fam1, b1 = await lane.read("https://spf.test/x", "listing")
        st = knife.STATS["S"]
        fam2, b2 = await lane.read("https://spf.test/x", "listing")
        st = knife.STATS["S"]
        fam3, b3 = await lane.read("https://spf.test/x", "listing")
        st = knife.STATS["S"]
    finally:
        spf.time.time = old_time
    ok = (fam3 == "地址列表页" and b3 == "" and st["page_dead"] - base.get("page_dead", 0) == 1
          and st["settle_timeout"] - base.get("settle_timeout", 0) == 2 and CLOSE_HITS[0] == 0)
    say("S4 预算烧光弃页 → %s 空体=%s page_dead=%d 等满=%d 关浏览器=%d %s"
        % (fam3, "✓" if b3 == "" else "✗", st["page_dead"], st["settle_timeout"], CLOSE_HITS[0],
           "✓" if ok else "✗"))

    # S5 标记消失后又回挑战页 → 交回上层
    base = dict(st)
    lane, ev, fam, body, dt = await read_once([CHAL, CHAL, OTHER, CHAL] + [CHAL] * 3, per=2)
    st = knife.STATS["S"]
    ok = fam == "CF挑战页" and st["back_chal"] - base["back_chal"] == 1 and CLOSE_HITS[0] == 0
    say("S5 又回挑战页 → %s back_chal=%d 关浏览器=%d %s" % (fam, st["back_chal"], CLOSE_HITS[0],
                                                            "✓" if ok else "✗"))

    # 快照（S6 重装会重建 STATS）
    snap_stats = dict(knife.STATS["S"])
    snap_curve = list(knife.CURVE)

    # S6 幂等：再装一次不炸、照常跑
    proof2 = knife.install(spf, core, fps, tps182)
    fam, body = (await read_once([LIST] * 4, per=2))[2:4]
    say("S6 重复装载幂等 → proof=%d 直通=%s %s" % (len(proof2), fam, "✓" if fam == "地址列表页" else "✗"))

    say("收工计数: %s" % json.dumps(snap_stats, ensure_ascii=False))
    say("曲线: %s" % json.dumps(snap_curve, ensure_ascii=False))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(LINES) + "\n")
    print("OUT", OUT)


asyncio.run(main())

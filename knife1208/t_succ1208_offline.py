"""成功率刀离线自证：同一个 214 的 engine_spf，跑「原版」和「装刀版」两条臂。

不联网、不走代理、一个窗口都不弹。时间轴按 1:300 压缩（原版 BLANK_WAIT=12 秒 → 测里 0.6 秒），
两条臂用同一套压缩常数，所以唯一的差别只可能是那一把刀造成的。

夹具自证：每个 body 在开跑前都先过一遍真·fam_of，确认它被判成我以为的那个页族；
判错就整条 FAIL，不允许「拿我以为是挑战页的字符串」当证据。
"""

import asyncio
import os
import sys
import time
import types

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "mod"))
sys.path.insert(1, r"E:\214\_internal")

import engine_spf as spf  # noqa: E402

# ---- 压缩时间轴（两条臂共用）----
T = {"BLANK_WAIT": 0.6, "EMPTY_SETTLE_S": 0.2, "PAGE_CAP_S": 1.4, "BLANK_RETRY": 2,
     "CHAL_WAIT_S": 2.0, "CHAL_TOTAL_S": 3.0}

CHAL_BODY = ('<html><head><title>Just a moment...</title></head><body><div>'
             'window._cf_chl_opt = {"cRay":"7f0a"};</div><p>Checking your browser'
             '</p></body></html>')
LIST_HEAD = ('<html><body><title>people living at 424 Main Rd</title>'
             '<h1>424 Main Rd</h1><p>people living at 424 Main Rd</p>'
             '<div>Showing 1 - 30 of 120 People</div>')
CARD = ('<h2 class="h2"><a href="/find/jane-a{i}-doe/AARDVARK{i:04d}">Jane A{i} Doe</a></h2>'
        '<h3>Age <span>4{i}</span></h3>')
LIST_BODY = LIST_HEAD + "".join(CARD.format(i=i) for i in range(1, 6)) + "</body></html>"
BLANK_BODY = "<html><head><title></title></head><body>  </body></html>"
RATE_BODY = ("<html><body><title>Rate Limited</title><p>You have exceeded the amount of "
             "requests allowed in the allotted time limit.</p></body></html>")
BLOCK_BODY = ("<html><body><title>Attention Required! | Cloudflare</title><p>Sorry, you have "
              "been blocked and are unable to access this resource.</p></body></html>")

EXPECT = {"CHAL": "CF挑战页", "LIST": "地址列表页", "BLANK": None, "RATE": "限流页", "BLOCK": "黑名单页(CF拒绝)"}

PASS, FAIL = [], []


def chk(name, ok, detail):
    (PASS if ok else FAIL).append(name)
    print(("  [OK]  " if ok else "  [!!]  ") + name + "  " + detail)


class FakeTab:
    def __init__(self, script):
        self.script = script
        self.gets = 0
        self.t0 = None

    async def get(self, url):
        self.gets += 1
        return None


class FakeSelf:
    """只造 Lane.read 真正碰到的那几样东西。"""

    def __init__(self, script, hung=False):
        self.tab = FakeTab(script)
        self.opt = {"nav_stop": 9.0}
        self.stat = {"navs": 0, "renav": 0, "reads": 0}
        self.logs = []
        self._hung = hung

    def log(self, s):
        self.logs.append(str(s))

    async def _nav_race(self, url):
        return self._hung


def make_stub_fps(fake):
    """替掉 engine_fps._content：按已用时间吐编排好的正文。"""
    mod = types.ModuleType("stub_fps")

    async def _content(tab):
        if tab.t0 is None:
            tab.t0 = time.time()
        return fake(time.time() - tab.t0)

    mod._content = _content
    return mod


def timeline(events):
    """events = [(截止秒, body), ...]  最后一条兜底。"""
    def f(elapsed):
        for stop, body in events:
            if elapsed < stop:
                return body
        return events[-1][1]
    return f


def run(read_fn, script, hung=False, fake=None):
    for k, v in T.items():
        if hasattr(spf, k):
            setattr(spf, k, v)
    if fake is None:
        fake = FakeSelf(script, hung)
    else:
        fake.tab.t0 = None          # 新一次导航 = 新时间轴
        fake.stat = {"navs": 0, "renav": 0, "reads": 0}
    real_fps = spf.fps
    spf.fps = make_stub_fps(script)
    t0 = time.time()
    try:
        fam, body = asyncio.run(read_fn(fake, "https://x/address/424-main-rd", "listing"))
    finally:
        spf.fps = real_fps
    return {"family": fam, "body": body, "secs": time.time() - t0,
            "navs": fake.stat["navs"], "renav": fake.stat["renav"], "logs": fake.logs}


def main():
    print("== 0. 夹具自证（每个 body 必须被真 fam_of 判成我声称的页族）")
    for tag, body in [("CHAL", CHAL_BODY), ("LIST", LIST_BODY), ("RATE", RATE_BODY), ("BLOCK", BLOCK_BODY)]:
        fam, mark = spf.fam_of(body)
        chk("夹具 %s" % tag, fam == EXPECT[tag], "fam_of 判成 %r（要求 %r）判据=%r" % (fam, EXPECT[tag], mark))
    fam, mark = spf.fam_of(BLANK_BODY)
    chk("夹具 BLANK", fam not in spf.GOOD_FAMILIES and fam != "CF挑战页",
        "空壳判成 %r，且不在 TRANSIENT=%s" % (fam, fam in spf.TRANSIENT or "可接受"))

    print("\n== 1. 原版（214 出厂行为）")
    orig_read = spf.Lane.read
    print("   TRANSIENT =", spf.TRANSIENT)
    a = run(orig_read, timeline([(0.0, CHAL_BODY), (T["BLANK_WAIT"] + 5, CHAL_BODY)]))
    chk("原版撞挑战页等了几秒", a["secs"] < 0.5, "等了 %.2f 秒就放弃（navs=%d）" % (a["secs"], a["navs"]))
    chk("原版把挑战页判成撞页", a["family"] == "CF挑战页", "页族 %r" % a["family"])

    print("\n== 2. 挑战页 1.0 秒后自过 —— 这是现实里最常见的那趟")
    sc = timeline([(1.0, CHAL_BODY), (10.0, LIST_BODY)])
    a2 = run(orig_read, sc)
    chk("原版仍然 0 秒就扔", a2["secs"] < 0.5, "%.2f 秒，页族 %s" % (a2["secs"], a2["family"]))
    spf.Lane.read = None
    sys.path.insert(0, HERE)
    import succ1208
    succ1208.CHAL_WAIT_S = T["CHAL_WAIT_S"]
    succ1208.CHAL_TOTAL_S = T["CHAL_TOTAL_S"]
    ok = succ1208.install(spf, log=lambda s: print("   [装刀] " + s))
    chk("刀装上了", ok and spf.Lane.read is not orig_read, "Lane.read 已被替换=%s" % (spf.Lane.read is not orig_read))
    chk("CF挑战页进了 TRANSIENT", "CF挑战页" in tuple(spf.TRANSIENT), str(spf.TRANSIENT))
    b2 = run(spf.Lane.read, sc)
    chk("装刀后拿到真列表页", b2["family"] == "地址列表页",
        "页族 %r，用时 %.2f 秒，正文 %d 字" % (b2["family"], b2["secs"], len(b2["body"])))
    chk("装刀后只导航了一次（没重置挑战）", b2["navs"] == 1, "navs=%d" % b2["navs"])
    chk("装刀后解析得出住户", len(spf.residents(b2["body"])) > 0,
        "%d 个住户" % len(spf.residents(b2["body"])))

    print("\n== 3. 护栏：挑战永不过 —— 等满上限就收手，且绝不重导航")
    never = timeline([(10.0, CHAL_BODY)])
    b3 = run(spf.Lane.read, never)
    chk("等满了 CHAL_WAIT_S 才放弃", T["CHAL_WAIT_S"] - 0.15 <= b3["secs"] <= T["CHAL_WAIT_S"] + 0.6,
        "%.2f 秒（上限 %.1f）" % (b3["secs"], T["CHAL_WAIT_S"]))
    chk("没重导航（挑战不会被从零重置）", b3["navs"] == 1, "navs=%d" % b3["navs"])
    chk("页族仍是挑战页，交给上层换出口", b3["family"] == "CF挑战页", "页族 %r" % b3["family"])

    print("\n== 4. 护栏：真空壳页不许被拖慢（这是最容易被一刀搞坏的地方）")
    blank = timeline([(10.0, BLANK_BODY)])
    spf.TRANSIENT = ("空壳", "other")          # 还原成 214 的 TRANSIENT 再量原版
    a4 = run(orig_read, blank)
    b4 = run(spf.Lane.read, blank)
    spf.TRANSIENT = tuple(spf.TRANSIENT) + ("CF挑战页",)   # 装刀状态交回后面的臂
    chk("原版空壳耗时", a4["secs"] < 2.0, "%.2f 秒，navs=%d" % (a4["secs"], a4["navs"]))
    chk("装刀后空壳没变成 180 秒", b4["secs"] < 2.0, "%.2f 秒，navs=%d，页族 %r" % (b4["secs"], b4["navs"], b4["family"]))
    chk("空壳仍保留重导航", b4["navs"] == 2, "navs=%d" % b4["navs"])

    print("\n== 5. 护栏：限流页 / 拉黑页必须立刻放弃（等多久都没用，只能换出口）")
    for tag, body in [("限流", RATE_BODY), ("拉黑", BLOCK_BODY)]:
        b5 = run(spf.Lane.read, timeline([(10.0, body)]))
        chk("%s页秒判" % tag, b5["secs"] < 0.5 and b5["navs"] == 1,
            "%.2f 秒，navs=%d，页族 %r" % (b5["secs"], b5["navs"], b5["family"]))

    print("\n== 6. 护栏：列表页正文还在流式变长时不许提前收口")
    grow = timeline([(0.0, LIST_HEAD), (0.5, LIST_HEAD + CARD.format(i=1)), (10.0, LIST_BODY)])
    b6 = run(spf.Lane.read, grow)
    chk("等到正文不变才收口", b6["family"] == "地址列表页" and b6["secs"] >= T["EMPTY_SETTLE_S"],
        "%.2f 秒，正文 %d 字，%d 个住户" % (b6["secs"], len(b6["body"]), len(spf.residents(b6["body"]))))

    print("\n== 7. 护栏：导航竞速判出口死口，仍然秒判换出口")
    b7 = run(spf.Lane.read, timeline([(10.0, BLANK_BODY)]), hung=True)
    chk("死口秒判", b7["family"] == "断连/证书页" and b7["secs"] < 0.5,
        "%.2f 秒，页族 %r，日志 %r" % (b7["secs"], b7["family"], b7["logs"]))

    print("\n== 8. 止损：同一条地址第二次撞挑战，只剩预算那么多秒（不能 12 次重试 × 165 秒挂着不动）")
    spf.CHAL_WAIT_S = T["CHAL_WAIT_S"]
    spf.CHAL_TOTAL_S = T["CHAL_TOTAL_S"]
    never2 = timeline([(10.0, CHAL_BODY)])
    same = FakeSelf(never2)
    c1 = run(spf.Lane.read, never2, fake=same)
    c2 = run(spf.Lane.read, never2, fake=same)
    chk("第一次认真等满", T["CHAL_WAIT_S"] - 0.15 <= c1["secs"] <= T["CHAL_WAIT_S"] + 0.6,
        "%.2f 秒（单次上限 %.1f，总预算 %.1f）" % (c1["secs"], T["CHAL_WAIT_S"], T["CHAL_TOTAL_S"]))
    chk("第二次只花剩下的预算", c2["secs"] <= (T["CHAL_TOTAL_S"] - T["CHAL_WAIT_S"]) + 0.6,
        "%.2f 秒，累计已用 chal_used_s=%s" % (c2["secs"], round(getattr(same, "chal_used_s", -1), 2)))
    chk("预算烧完后不再重导航", c2["navs"] == 1 and c1["navs"] == 1,
        "navs=%d/%d" % (c1["navs"], c2["navs"]))
    chk("记账挂在车道对象上", getattr(same, "chal_tries", 0) == 2, "chal_tries=%s" % getattr(same, "chal_tries", 0))

    print("\n================ 结论 ================")
    print("过 %d 条 / 挂 %d 条" % (len(PASS), len(FAIL)))
    if FAIL:
        print("挂的：", FAIL)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())

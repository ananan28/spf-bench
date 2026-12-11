# -*- coding: utf-8 -*-
"""刀 W 离线自证（不碰网、不碰代理、不碰他机器上的 Chrome）：造假 spf 三件套，
按 (全好 / 撞限流 / 死窗 / 途中炸窗 / 超龄 / idx撞号 / 生产形状 / 同道交错 / 出厂派发形状) 九个场景
各看计数器增量，并且每一场都算一遍「孤儿窗」——没关、又不挂在池或车道手上的浏览器。

  python test_knife_W.py            # 默认 STICKY_K=4
  STICKY_K=2 python test_knife_W.py # 只验「孤儿窗 + 流量结帐」两类与 K 无关的断言；
                                    # 八个场景的计数期望是按出厂 K=4 手算写死的，换 K 必然报错数
"""
import asyncio
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["KNIFE"] = "W"                 # 只挂 W，别让默认的 Z 一起进来
import knife_1208 as K                     # noqa: E402

K_OBJ = []                                # 造出来的浏览器（验有没有漏关成孤儿）
LANES = []                                # 造出来的车道（手上正用的那台不算孤儿）
DEAD = set()                              # 这些 bid 的 tab 一动就抛，模拟窗口已死
K_W = int(os.environ.get("STICKY_K") or "4")


class Tab:
    def __init__(self, bid):
        self.bid = bid

    async def get(self, url):
        if self.bid in DEAD:
            raise RuntimeError("连接已断")
        return True

    async def evaluate(self, expr, await_promise=False):
        if self.bid in DEAD:
            raise RuntimeError("连接已断")
        return 2


class Browser:
    def __init__(self, bid):
        self.bid = bid
        self.tab = Tab(bid)
        self.closed = False
        K_OBJ.append(self)


class Relay:
    def __init__(self):
        self.bytes_transferred = 1000
        self.stopped = 0

    def stop(self):
        self.stopped += 1


class Lane:
    """出厂形状的假车道：_open_once 先收尾再开新窗，close 累计流量后真关。"""

    def __init__(self, idx, worker_id, opt):
        self.idx, self.worker_id, self.opt = idx, worker_id, opt
        self.browser = self.tab = self.relay = self.sid = self.ip = self.location = None
        self.upstream = ""
        self.traffic_bytes = 0
        self.stat = {}
        self.logs = []
        self._next_fam = "地址列表页"
        LANES.append(self)

    async def _open_once(self, force=False):
        if self.browser is not None:
            await self.close()
        b = Browser(len(K_OBJ) + 1)
        self.browser, self.tab, self.relay = b, b.tab, Relay()
        self.sid = "sid%02d" % b.bid
        self.ip, self.location = "203.0.113.%d" % b.bid, "US"
        return b, b.tab

    async def close(self):
        if self.browser is not None:
            self.browser.closed = True
        if self.relay is not None:
            self.traffic_bytes += int(self.relay.bytes_transferred or 0)
            self.relay.stop()
        self.browser = self.tab = self.relay = None
        self.ip = self.location = None

    async def read(self, url, kind):
        return self._next_fam, "<html>"

    def log(self, *a):
        self.logs.append(" ".join(str(x) for x in a))


def build():
    spf = types.ModuleType("engine_spf")
    spf.Lane = Lane
    spf.fam_of = lambda body: ("地址列表页", None)
    fps = types.ModuleType("engine_fps")
    fps._close_browser = lambda b: None
    fps.kill_browser_tree = lambda x: None
    fps._clear_cookies = lambda t: asyncio.sleep(0)
    fps._sticky_template = lambda t: t
    tps = types.ModuleType("engine_tps182")
    tps.build_upstream_proxy = lambda *a: "up"
    return spf, types.ModuleType("engine_core"), fps, tps


async def one(lane):
    await lane._open_once(False)
    await lane.read("u", "listing")
    await lane.close()


def snap(st, keys):
    return {k: st[k] for k in keys if k in st}


def reset():
    """开新场之前先把上一场池里剩的窗按「臂末杀池」的口径结掉：
    出厂那边走的是 kill_browser_tree，流量在留会话那一刻已经结过，不该再记第二次。
    不排空就会带着上一场的池容量进新场，池满拒留会把期望数字搅浑。"""
    pool = K.STATS.get("W_POOL") or {}
    for e in list(pool.values()):
        if e.get("browser") is not None:
            e["browser"].closed = True
    pool.clear()
    K.STATS["W"]["池内在飞"] = 0
    K_OBJ.clear()
    LANES.clear()


def orphans():
    """没关的必须要么在池里、要么在某条车道手上，否则就是孤儿 Chrome（他任务栏那个图标）。"""
    pool = K.STATS.get("W_POOL") or {}
    claimed = set(id(e["browser"]) for e in pool.values() if e.get("browser") is not None)
    claimed |= set(id(l.browser) for l in LANES if l.browser is not None)
    return [b.bid for b in K_OBJ if not b.closed and id(b) not in claimed]


async def main():
    spf, core, fps, tps = build()
    K.STATS.clear()
    proof = K.install(spf, core, fps, tps)
    st = K.STATS["W"]
    opt = {"proxy_template": "t", "proxy_pass": "x"}
    print("刀:", proof[0]["刀"])
    print("自证:", proof[0]["自证"], "| 弃页族:", sorted(K.W_DISCARD))
    KEYS = ("真开", "复用", "留会话", "会话用尽", "弃于坏页", "弃于超龄", "复用死窗",
            "中途弃会话", "摘池收窗", "池内在飞")
    res = []

    def chk(tag, got, exp):
        bad = [k for k in exp if got.get(k) != exp[k]]
        print("[%s] %s%s" % ("OK " if not bad else "坏 ", tag,
                             "" if not bad else "  差在 %s 实=%s 期=%s" %
                             (bad, {k: got.get(k) for k in bad}, exp)))
        res.append(not bad)

    def audit(name):
        o = orphans()
        billed = sum(l.traffic_bytes for l in LANES)
        want = 1000 * len(K_OBJ)          # 假中继每台固定 1000 字节：一台只能被结一次账
        print("     %s 收尾 → 孤儿窗 %s ｜ 流量结帐 %d/%d ｜ %s" % (
            name, o if o else "无", billed, want, snap(st, KEYS)))
        res.append(not o and billed == want)

    # ── 场景一：6 条地址全正常，K=%d ──
    reset()
    base = dict(st)
    for _ in range(6):
        await one(Lane(0, "w0", opt))
    d = {k: st[k] - base.get(k, 0) for k in KEYS}
    chk("场景一 6址全好→2次真开/4次复用", d, {"真开": 2, "复用": 4, "留会话": 5, "会话用尽": 1,
                                              "弃于坏页": 0, "复用死窗": 0, "中途弃会话": 0,
                                              "摘池收窗": 0, "池内在飞": 1})
    chk("  每会话址数=[%d]" % K_W, {"每会话址数": list(st["每会话址数"])}, {"每会话址数": [K_W]})
    audit("场景一")

    # ── 场景二：第 2 条地址收尾读到限流页 ⇒ 会话当场真关 ──
    reset()
    base = dict(st)
    for fam in ("地址列表页", "限流页", "地址列表页"):
        ln = Lane(1, "w1", opt)
        ln._next_fam = fam
        await one(ln)
    d = {k: st[k] - base.get(k, 0) for k in KEYS}
    chk("场景二 撞限流→弃会话并重开", d, {"真开": 2, "复用": 1, "留会话": 2, "弃于坏页": 1,
                                          "复用死窗": 0, "中途弃会话": 0, "摘池收窗": 0, "池内在飞": 1})
    audit("场景二")

    # ── 场景三：池里那台窗口死了 ⇒ 探到死窗、关掉、真开，不留孤 ──
    reset()
    base = dict(st)
    DEAD.add(1)
    for _ in range(3):
        await one(Lane(2, "w2", opt))
    d = {k: st[k] - base.get(k, 0) for k in KEYS}
    chk("场景三 死窗→弃+真开", d, {"真开": 2, "复用": 1, "留会话": 3, "弃于坏页": 0,
                                   "复用死窗": 1, "摘池收窗": 1, "中途弃会话": 0, "池内在飞": 1})
    chk("  死窗原因留痕", {"有错": bool(st["last_err"])}, {"有错": True})
    DEAD.clear()
    audit("场景三")

    # ── 场景四：地址途中 force 重开（撞题炸窗）⇒ 旧窗必须真关、新窗收尾照存 ──
    reset()
    base = dict(st)
    ln = Lane(3, "w3", opt)
    await one(ln)                                   # 存会话
    ln2 = Lane(3, "w3", opt)
    await ln2._open_once(False)                     # 复用
    await ln2._open_once(True)                      # 中途撞题重开
    await ln2.read("u", "listing")
    await ln2.close()
    d = {k: st[k] - base.get(k, 0) for k in KEYS}
    chk("场景四 中途炸窗不留孤", d, {"真开": 2, "复用": 1, "留会话": 2, "会话用尽": 0,
                                     "弃于坏页": 0, "复用死窗": 0, "中途弃会话": 1,
                                     "摘池收窗": 0, "池内在飞": 1})
    audit("场景四")

    # ── 场景五：超龄即弃（那台必须真关，不能只从池里摘掉） ──
    reset()
    base = dict(st)
    old = K.W_MAX_AGE
    K.W_MAX_AGE = -1.0
    for _ in range(2):
        await one(Lane(4, "w4", opt))
    K.W_MAX_AGE = old
    d = {k: st[k] - base.get(k, 0) for k in KEYS}
    chk("场景五 超龄会话不留", d, {"真开": 2, "复用": 0, "弃于超龄": 1, "留会话": 2,
                                   "会话用尽": 0, "复用死窗": 0, "中途弃会话": 0,
                                   "摘池收窗": 1, "池内在飞": 1})
    audit("场景五")

    # ── 场景六：列表道 idx 写死 -1、两个 worker 交替（键认错人就会互相偷窗） ──
    reset()
    base = dict(st)
    for turn in range(4):
        for wid, o in (("A", opt), ("B", dict(opt))):
            await one(Lane(-1, wid, o))
    d = {k: st[k] - base.get(k, 0) for k in KEYS}
    chk("场景六 idx=-1 撞号+双worker 不互偷", d, {"真开": 2, "复用": 6, "留会话": 6, "会话用尽": 2,
                                                  "弃于坏页": 0, "弃于超龄": 0, "复用死窗": 0,
                                                  "中途弃会话": 0, "摘池收窗": 0, "池内在飞": 0})
    audit("场景六")

    # ── 场景七：生产形状——一条地址 = 列表道(idx=-1) + 两个个人页(idx=0,1) 共用一个 worker_id；
    #              第 2 条地址列表道途中撞题重开，第 5 次跑个人页途中撞题重开 ──
    reset()
    base = dict(st)

    async def addr(wid, force_on=None):
        L = Lane(-1, wid, opt)                      # 列表道：出厂 idx 恒为 -1
        await L._open_once(False)
        await L.read("u", "listing")
        if force_on == "listing":
            await L._open_once(True)                # CF挑战页 → 引擎重开浏览器换 sid
        await L.close()
        for i in (0, 1):
            p = Lane(i, wid, opt)                   # 个人页：idx 是循环下标
            await p._open_once(False)
            if force_on == "person" and i == 1:
                await p._open_once(True)
            await p.read("u", "person")
            await p.close()

    for turn in range(4):
        await addr("P7", "listing" if turn == 1 else None)
    await addr("P7", "person")
    d = {k: st[k] - base.get(k, 0) for k in KEYS}
    # 5 条地址 × 3 条车道 = 15 次开车，外加 2 次途中撞题重开 = 17 次；其中只需真开 5 台浏览器
    chk("场景七 生产形状 17 次开车只真开 5 台", d,
        {"真开": 5, "复用": 12, "会话用尽": 2, "弃于坏页": 0, "弃于超龄": 0,
         "复用死窗": 0, "中途弃会话": 2, "摘池收窗": 0, "池内在飞": 1})
    chk("  省下的开车次数", {"省开车": 17 - d["真开"]}, {"省开车": 12})
    chk("  每会话址数含满员 4 条", {"满员": K_W in list(st["每会话址数"])}, {"满员": True})
    audit("场景七")

    # ── 场景八：同一 worker 两条车道同时在飞（个人页与列表道交叠）⇒ 覆盖写前必须收掉旧那台 ──
    reset()
    base = dict(st)
    la, lb = Lane(-1, "R8", opt), Lane(0, "R8", opt)
    await la._open_once(False)                      # 真开 b1
    await lb._open_once(False)                      # 池里空 → 真开 b2，不许抢 la 正用的窗
    await la.close()                                # b1 入池
    await lb.close()                                # 覆盖写 → b1 必须先被收掉
    d = {k: st[k] - base.get(k, 0) for k in KEYS}
    chk("场景八 同道交错：覆盖前收窗", d, {"真开": 2, "复用": 0, "留会话": 2, "会话用尽": 0,
                                           "弃于坏页": 0, "弃于超龄": 0, "复用死窗": 0,
                                           "中途弃会话": 0, "摘池收窗": 1, "池内在飞": 1})
    audit("场景八")

    # ── 场景九：出厂派发形状——主界面按 _take_lane() 的槽位号(0,1,2…)轮转复用当 worker_id，
    #              且每条地址首开都带 force=True（1207 想换条新出口）。
    #              这场同时钉两件事：① 0 号槽的键必须是 "0"，不能被 falsy 退成 id(opt)；
    #              ② 现行策略下 force 会把刚存好的会话当场砍掉，代价要能被数出来。
    reset()
    base = dict(st)
    st["键"] = {}                                   # 键普查只看这一场
    for turn in range(12):
        ln = Lane(-1, turn % 3, opt)                # 槽位号 0/1/2 轮转，槽位 0 必须在场
        await ln._open_once(True)                   # 出厂每条地址首开带 force
        await ln.read("u", "listing")
        await ln.close()
    d = {k: st[k] - base.get(k, 0) for k in KEYS}
    chk("场景九 出厂形状：3槽×12址每条都force", d,
        {"真开": 12, "复用": 0, "留会话": 12, "会话用尽": 0, "弃于坏页": 0, "弃于超龄": 0,
         "复用死窗": 0, "中途弃会话": 0, "摘池收窗": 9, "池内在飞": 3})
    chk("  force砍会话的次数=9", {"force有池摘掉": st["force有池摘掉"] - base.get("force有池摘掉", 0)},
        {"force有池摘掉": 9})
    ks = {k: v["真开"] for k, v in st["键"].items()}
    chk("  键只有槽位号 0/1/2 三个（0号槽没退化成 id(opt)）", {"键": ks},
        {"键": {"0": 4, "1": 4, "2": 4}})
    audit("场景九")

    print("\n全计数器:", snap(st, KEYS + ("每会话址数", "复用秒", "err", "收窗失败")))
    chk("全程零异常：err=0 且收窗失败=0",
        {"err": st["err"], "收窗失败": st["收窗失败"]}, {"err": 0, "收窗失败": 0})
    chk("每台会话都跑满 %d 条地址" % K_W,
        {"满员次数": len([x for x in st["每会话址数"] if x == K_W])},
        {"满员次数": len(st["每会话址数"])})
    ok = all(res)
    print("结论:", "PASS %d/%d 项全对" % (sum(res), len(res)) if ok else
          "FAIL 第 %s 项不对" % [i + 1 for i, r in enumerate(res) if not r])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

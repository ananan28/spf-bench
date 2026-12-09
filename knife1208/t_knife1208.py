# -*- coding: utf-8 -*-
"""刀 Z / 刀 G 的离线自证：假 relay + 假浏览器 + 假探针，不开网、不开浏览器、不花钱。
断言的是决策路径：复用几次、真关几次、隧道掐了几条、cookie 清没清、出口 IP 换没换、非美有没有回退。"""
import asyncio
import os
import sys
import types

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def mk_mods(geo_ret):
    calls = {"set_session": [], "force_close": 0, "clear_cookies": 0, "real_open_browser": 0}

    class Relay:
        def __init__(self):
            self.bytes_transferred = 0
            self._live_socks = [object(), object()]
            self.stopped = False

        def set_session(self, s):
            calls["set_session"].append(s)

        def _force_close(self, s):
            calls["force_close"] += 1

        def stop(self):
            self.stopped = True

    class BadRelay(Relay):
        set_session = None
        _force_close = None

    class Lane:
        def __init__(self, relay=None, ip="11.22.33.44"):
            self.browser = object()
            self.tab = object()
            self.relay = relay if relay is not None else Relay()
            self.ip = ip
            self.location = "US"
            self.sid = "old" * 4
            self.upstream = None
            self.opt = {"proxy_template": "http://u-{session}@h:1", "proxy_pass": "p",
                        "mem_floor": 3.0, "us_max": 5}
            self.logs = []
            self.stat = {"opens": 0, "us_skips": 0, "reads": 0, "navs": 0, "renav": 0, "mem_wait_s": 0.0}
            self.traffic_bytes = 0
            self._z_on = False

        def log(self, m):
            self.logs.append(m)

        async def close(self):
            self.browser = self.tab = None
            self.relay.stop()

        async def _open_once(self, force=False):
            ip0 = ""
            gate = True
            self.relay = Relay()
            fps.wait_for_memory(self.log, floor=3.0)
            calls["real_open_browser"] += 1
            return True

        async def fetch(self, url, kind):
            for _ in range(2):
                if self.tab is None:
                    await self.open()
                await self.close()
            return "done"

        async def open(self):
            return await self._open_once()

    ns = {"tps": types.SimpleNamespace(
              build_upstream_proxy=lambda tpl, pw, sid: "http://%s@h:1" % sid),
          "egress": types.SimpleNamespace(
              read_geo_via_proxy=lambda up, t: geo_ret,
              geo=lambda ip: "x"),
          "random": __import__("random"), "ALPHA": "abcdefgh1234"}
    Lane._open_once.__globals__.update(ns)
    spf = types.ModuleType("spf")
    spf.Lane = Lane
    spf.SpfNeedNewIp = type("SpfNeedNewIp", (Exception,), {})
    fps = types.ModuleType("fps")
    fps._sticky_template = lambda tpl: tpl
    fps._clear_cookies = lambda tab: _noop(tab)
    fps.wait_for_memory = lambda log, floor=None: 0.0
    return spf, fps, calls, Lane


def _noop(tab):
    class A:
        def __await__(self):
            return iter(())

        def __await__(self):
            async def go():
                return None
            return go().__await__()
    return A()


async def _noop_async(tab):
    return None


async def main():
    import importlib
    fails = []

    # ---- 刀 Z：出口真换了（geo 回 99.x/US）----
    for name in list(sys.modules):
        if name == "knife_1208":
            del sys.modules[name]
    os.environ["KNIFE"] = "Z"
    k = importlib.import_module("knife_1208")
    global _noop
    spf, fps, calls, Lane = mk_mods(("99.88.77.66", "US", "Texas", ""))
    fps._clear_cookies = _noop_async
    proof = k.install(spf, None, fps, None)
    st = proof[1]["计数器"]
    lane = Lane()
    await lane.fetch("http://x", "listing")
    print("刀Z 自证清单:", types.SimpleNamespace(**{d["挂载"]: d for d in proof}).__dict__ if False else proof[0])
    print("  reuse=%s fallback=%s ip_moved=%s ip_same=%s tunnels=%s cookie=%s sid次数=%s 真关后浏览器=%s"
          % (st["reuse"], st["fallback"], st["ip_moved"], st["ip_same"], st["tunnels_dropped"],
             st["cookie_fail"], len(calls["set_session"]), lane.browser))
    checks = [
        ("复用次数应为2", st["reuse"], 2),
        ("不该有回退", st["fallback"], 0),
        ("第一次算换口第二次算未变(假探针只有一个IP)", (st["ip_moved"], st["ip_same"]), (1, 1)),
        ("每副该掐2条在飞隧道", st["tunnels_dropped"], 4),
        ("set_session 应被调2次", len(calls["set_session"]), 2),
        ("sid 不能和旧的同名", calls["set_session"][0] == "oldoldoldold", False),
        ("清cookie失败次数", st["cookie_fail"], 0),
        ("浏览器必须还活着", lane.browser is not None, True),
        ("tab 必须还活着", lane.tab is not None, True),
        ("lane.ip 应更新成新出口", lane.ip, "99.88.77.66"),
        ("日志里出现复用行", any("复用浏览器换 sid" in m for m in lane.logs), True),
    ]
    # 复用路径不该经过 _open_once（因为 tab 一直在）
    checks.append(("真开浏览器次数应为0", calls["real_open_browser"], 0))
    for label, got, want in checks:
        ok = got == want
        print("   %s %s: got=%r want=%r" % ("OK " if ok else "FAIL", label, got, want))
        if not ok:
            fails.append(label)
    # 不许出现任何凭证串
    leak = [m for m in lane.logs if "u-" in m or "@h:1" in m or "password" in m.lower()]
    print("   %s 日志里不含凭证: %s" % ("OK " if not leak else "FAIL", leak[:2]))
    if leak:
        fails.append("凭证泄漏")

    # ---- 刀Z：非美出口必须回退成真关 ----
    spf, fps, calls, Lane = mk_mods(("55.66.77.88", "CA", "Canada", ""))
    fps._clear_cookies = _noop_async
    st = k.install(spf, None, fps, None)[1]["计数器"]
    lane = Lane()
    await lane.fetch("http://x", "listing")
    print("刀Z 非美臂: nonus_back=%s fallback=%s 真开浏览器=%s 浏览器=%s"
          % (st["nonus_back"], st["fallback"], calls["real_open_browser"], lane.browser))
    for label, got, want in [("非美应回退1次以上", st["nonus_back"] >= 1, True),
                             ("回退后浏览器为 None", lane.browser, None),
                             ("日志有回退说明", any("退回整副重开" in m for m in lane.logs), True)]:
        ok = got == want
        print("   %s %s: %r" % ("OK " if ok else "FAIL", label, got))
        if not ok:
            fails.append("非美回退:" + label)

    # ---- 刀Z：老中继没有 set_session 时必须走出厂路径 ----
    spf, fps, calls, Lane = mk_mods(("99.1.1.1", "US", "", ""))
    fps._clear_cookies = _noop_async

    class L(Lane):
        def __init__(self):
            Lane.__init__(self)
            self.relay = BadRelayHolder()

    class BadRelayHolder:
        bytes_transferred = 0
        _live_socks = []

        def stop(self):
            pass

    st = k.install(spf, None, fps, None)[1]["计数器"]
    lane = L()
    await lane.fetch("http://x", "listing")
    print("刀Z 缺API臂: fallback=%s reuse=%s" % (st["fallback"], st["reuse"]))
    for label, got, want in [("缺 set_session 应全走出厂", st["fallback"], 2), ("不该记复用", st["reuse"], 0)]:
        ok = got == want
        print("   %s %s: %r" % ("OK " if ok else "FAIL", label, got))
        if not ok:
            fails.append("缺API:" + label)

    # ---- 刀 G：探针空 → 不开浏览器；探针有 → 放行 ----
    for name in list(sys.modules):
        if name == "knife_1208":
            del sys.modules[name]
    os.environ["KNIFE"] = "G"
    k2 = importlib.import_module("knife_1208")
    spf, fps, calls, Lane = mk_mods(("", "", "", ""))
    st = k2.install(spf, None, fps, None)[1]["计数器"]
    lane = Lane()
    opened = "没抛(不该)"
    try:
        opened = await lane._open_once()
    except spf.SpfNeedNewIp:
        opened = "拦下"
    print("刀G 探针空臂: kills=%s pass=%s 真开浏览器=%s opened=%r" % (st["kills"], st["pass_nogate"], calls["real_open_browser"], opened))
    for label, got, want in [("应拦下", st["kills"], 1), ("不该开浏览器", calls["real_open_browser"], 0),
                             ("日志有人话", any("跳过开浏览器" in m for m in lane.logs), True)]:
        ok = got == want
        print("   %s %s: %r" % ("OK " if ok else "FAIL", label, got))
        if not ok:
            fails.append("刀G空:" + label)

    # 探到有 IP 时必须放行
    spf, fps, calls, Lane = mk_mods(("", "", "", ""))
    k2b = importlib.reload(k2)

    class Lane2(Lane):
        async def _open_once(self, force=False):
            ip0 = "7.7.7.7"
            gate = True
            self.relay = None
            fps.wait_for_memory(self.log, floor=3.0)
            calls["real_open_browser"] += 1
            return True
    spf.Lane = Lane2
    st = k2.install(spf, None, fps, None)[1]["计数器"]
    lane = Lane2()
    await lane._open_once()
    print("刀G 探到臂: kills=%s pass=%s 真开浏览器=%s" % (st["kills"], st["pass_nogate"], calls["real_open_browser"]))
    for label, got, want in [("放行不误杀", st["kills"], 0), ("应开浏览器", calls["real_open_browser"], 1)]:
        ok = got == want
        print("   %s %s: %r" % ("OK " if ok else "FAIL", label, got))
        if not ok:
            fails.append("刀G放行:" + label)

    # gate=False（force）时不许拦
    spf, fps, calls, Lane = mk_mods(("", "", "", ""))

    class Lane3(Lane):
        async def _open_once(self, force=False):
            ip0 = ""
            gate = False
            self.relay = None
            fps.wait_for_memory(self.log, floor=3.0)
            calls["real_open_browser"] += 1
            return True
    spf.Lane = Lane3
    st3 = k2.install(spf, None, fps, None)[1]["计数器"]
    try:
        await Lane3()._open_once()
    except spf.SpfNeedNewIp:
        print("   FAIL force 臂被误拦")
        fails.append("刀G force 被误拦")
    print("刀G force臂: 真开浏览器=%s（必须1，非美上限收手后 force 不许再拦）" % calls["real_open_browser"])
    if calls["real_open_browser"] != 1:
        fails.append("刀G force 被误拦")

    print()
    print("总结:", "全过，可以上真站" if not fails else "有 %d 条不过：%s" % (len(fails), fails))
    return 0 if not fails else 1


sys.exit(asyncio.run(main()))

# -*- coding: utf-8 -*-
"""SPF 路径浏览器指纹自审（逐条同步求值版）：用成品包里那份 nodriver 起真 Chrome。

  python probe_fp3.py [轮数，默认 2]

口径：
  · 不挂代理 ⇒ 不碰账号口令，也不打印任何 IP/地址文本；
  · 表达式全部取同步值（异步表达式在这份 nodriver 上拿不到值）；
  · WebRTC 那条只能看启动参数里有没有闸，JS 侧 ICE 不在本脚本里测。
"""
import asyncio
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _cand in ("smoke_prod/_internal", "smoke1207/_internal", "smoke/_internal"):
    _p = os.path.join(HERE, _cand.replace("/", os.sep))
    if os.path.isdir(os.path.join(_p, "nodriver")):
        sys.path.insert(0, _p)
        break
else:
    raise SystemExit("找不到成品包里的 nodriver")

import nodriver  # noqa: E402

ITEMS = [
    ("时区", "Intl.DateTimeFormat().resolvedOptions().timeZone"),
    ("偏移分", "new Date().getTimezoneOffset()"),
    ("时区缩写", "new Date().toTimeString().slice(0,30)"),
    ("语言", "navigator.language"),
    ("语言栈", "(navigator.languages||[]).join(',')"),
    ("webdriver", "String(navigator.webdriver)"),
    ("内核大版本", "(navigator.userAgent.match(/Chrome\\/(\\d+)/)||[])[1]"),
    ("插件数", "navigator.plugins.length"),
    ("逻辑核", "String(navigator.hardwareConcurrency)"),
    ("内存档", "String(navigator.deviceMemory)"),
    ("屏幕", "screen.width+'x'+screen.height"),
    ("可视区", "screen.availWidth+'x'+screen.availHeight"),
    ("视口", "innerWidth+'x'+innerHeight"),
    ("dpr", "String(window.devicePixelRatio)"),
    ("色深", "String(screen.colorDepth)"),
    ("画布长度", "document.createElement('canvas').toDataURL().length"),
    ("声纹", "[new AudioContext().sampleRate,new AudioContext().baseLatency,new AudioContext().outputLatency].join('/')"),
    ("显卡串长", "String(navigator.userAgent.length)"),
    ("WebGL厂商", "(function(){var g=document.createElement('canvas').getContext('webgl');var e=g&&g.getExtension('WEBGL_debug_renderer_info');return e?String(g.getParameter(e.UNMASKED_VENDOR_WEBGL)):'noext'})()"),
    ("WebGL渲染器", "(function(){var g=document.createElement('canvas').getContext('webgl');var e=g&&g.getExtension('WEBGL_debug_renderer_info');return e?String(g.getParameter(e.UNMASKED_RENDERER_WEBGL)):'noext'})()"),
    ("画布指纹尾", "(function(){var c=document.createElement('canvas');c.width=240;c.height=60;var g=c.getContext('2d');g.textBaseline='top';g.font='14px Arial';g.fillStyle='#f60';g.fillRect(60,6,80,20);g.fillStyle='#005';g.fillText('apsfdoy9ERRda072Rq1p',8,8);var u=c.toDataURL();var h=0;for(const ch of u.slice(-64)){h=(h*31+ch.charCodeAt(0))>>>0;}return String(h)})()"),
]


def unwrap(r):
    if r is None:
        return ""
    if isinstance(r, (int, float, bool, str)):
        return str(r)
    for attr in ("value", "description"):
        v = getattr(r, attr, None)
        if isinstance(v, (str, int, float)) and str(v) != "":
            return str(v)
    dsv = getattr(r, "deep_serialized_value", None)
    if dsv is not None and getattr(dsv, "value", None) not in (None, ""):
        return str(dsv.value)
    return "?"


async def once(tag, win):
    b = await nodriver.start(browser_config={"headless": False, "window_size": win}, sandbox=False)
    out = {}
    try:
        t = await b.get("about:blank")
        await asyncio.sleep(1.2)
        for name, expr in ITEMS:
            try:
                out[name] = unwrap(await t.evaluate(expr, return_by_value=True))
            except Exception as ex:
                out[name] = "取不到"
        print("[%s] %s" % (tag, " ".join("%s=%s" % (k, out[k]) for k in
              ("时区", "偏移分", "语言", "语言栈", "webdriver", "内核大版本", "插件数", "逻辑核", "内存档"))))
        print("[%s] 屏幕=%s 可视=%s 视口=%s dpr=%s 色深=%s 画布长度=%s 画布尾=%s 声纹=%s" % (
            tag, out["屏幕"], out["可视区"], out["视口"], out["dpr"], out["色深"],
            out["画布长度"], out["画布指纹尾"], out["声纹"]))
        print("[%s] WebGL厂商=%s 渲染器=%s" % (tag, out["WebGL厂商"][:18], out["WebGL渲染器"][:30]))
        return out
    finally:
        r = b.stop()
        if asyncio.iscoroutine(r):
            await r


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    got = [x for x in (asyncio.run(once("第%d轮" % (i + 1), (1024, 768))) for i in range(n)) if x]
    if len(got) >= 2:
        a, b2 = got[0], got[1]
        print("两轮对比：" + " ".join("%s同=%s" % (k, a[k] == b2[k]) for k in
              ("时区", "语言栈", "视口", "画布指纹尾", "声纹", "WebGL渲染器")))

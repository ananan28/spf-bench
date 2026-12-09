# -*- coding: utf-8 -*-
"""刀 U 离线自证：用真 nodriver 开一个真 Chrome，走包装后的 _open_browser，
回读 Intl 时区 / getTimezoneOffset / navigator.language / innerWidth 是否真变（不落 IP/姓名/网址）。"""
import asyncio
import os
import sys
import types

sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208\smoke_prod\_internal")
os.environ["KNIFE"] = "U"
os.environ["SETTLE_S"] = "15"
import knife_1208 as K  # noqa: E402

print("KNIFE=%r U_TZ=%r U_SIZES=%r" % (K.KNIFE, K.U_TZ, K.U_SIZES), flush=True)

BASE_ARGS = ["--lang=en-US", "--window-size=1024,768", "--no-first-run"]
fps = types.SimpleNamespace(BROWSER_ARGS=list(BASE_ARGS), OFFSCREEN_ARGS=[])


async def open_browser(relay, headless, log, hide):
    import nodriver
    b = await nodriver.start(headless=False, sandbox=False, browser_args=list(fps.BROWSER_ARGS),
                             user_data_dir=os.path.join(os.environ.get("TEMP", "."), "uc_knife_u"))
    t = await b.get("about:blank")
    return b, t


fps._open_browser = open_browser
proof = K._install_U(None, None, fps, None)
print("自证 =", proof, flush=True)
print("WebRTC闸进了参数表 =", any("webrtc-ip-handling-policy" in a for a in fps.BROWSER_ARGS),
      "参数表长度 %d→%d" % (len(BASE_ARGS), len(fps.BROWSER_ARGS)), flush=True)

JS = ["Intl.DateTimeFormat().resolvedOptions().timeZone", "new Date().getTimezoneOffset()",
      "navigator.language", "innerWidth + 'x' + innerHeight", "screen.width + 'x' + screen.height",
      "(function(){try{var c=new RTCPeerConnection({iceServers:[]});c.close();return 'rtc-ok';}"
      "catch(e){return 'rtc-err:'+e.name;}})()"]


async def main():
    browser, tab = await fps._open_browser(None, False, (lambda *a: None), True)
    for js in JS:
        try:
            v = await tab.evaluate(js, await_promise=False)
            v = getattr(v, "value", v)
        except Exception as ex:
            v = "取不到 %s" % type(ex).__name__
        print("  %-72s = %r" % (js[:72], v), flush=True)
    print("刀U计数 =", K.STATS.get("U"), flush=True)
    try:
        browser.stop()
    except Exception:
        pass


asyncio.run(main())

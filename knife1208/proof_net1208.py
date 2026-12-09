# -*- coding: utf-8 -*-
"""离线自证：刀 A 的 CDP 收口到底能不能真拿到「验证接口的状态码」。

要证的两件事（都是静默空跑的坑）：
  1) cdp.network.ResponseReceived 真对象上，ev.response.status / ev.response.url 存在且类型对
     —— 用 nodriver 自己的 from_json 按 CDP 原样报文造，不靠自己想象的形状。
  2) knife_1208._net_cb 造出的回调喂这个真对象后，_net_rows 能把 429 和 200 分别标出来。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from nodriver import cdp                                            # noqa: E402
import knife_1208 as K                                              # noqa: E402

print("nodriver cdp 有 ResponseReceived:", hasattr(cdp.network, "ResponseReceived"))
RR = cdp.network.ResponseReceived
print("ResponseReceived 字段:", [f for f in getattr(RR, "__dataclass_fields__", {})])
print("有 from_json:", hasattr(RR, "from_json"))

PAY = {
    "loaderId": "A1B2", "documentURL": "https://www.searchpeoplefree.com/find/x/1",
    "requestId": "7948.2", "frameId": "F1", "hasExtraInfo": True,
    "response": {"url": "https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/g/orchestrate/chl_page/v1?ray=8f00",
                 "status": 429, "statusText": "Too Many Requests", "mimeType": "text/html",
                 "headers": {"content-type": "text/html"}, "fromDiskCache": False,
                 "fromPrefetchCache": False, "fromServiceWorker": False, "encodedDataLength": 5120,
                 "timing": {"startTime": 1234.0, "requestTime": 1234.1}, "protocol": "http/1.1",
                 "securityState": "secure", "requestHeaders": {}},
    "timestamp": 1234.5, "type": "XHR",
}
ev = None
try:
    ev = RR.from_json(PAY)
except Exception as ex:
    print("from_json 失败: %r → 改用 object.__new__ 手装" % (ex,))
    ev = object.__new__(RR)
    ev.response = object.__new__(cdp.network.Response)
    ev.response.status = 429
    ev.response.url = PAY["response"]["url"]
print("造出来 ev.response.status=%r type=%s url=%s" % (
    ev.response.status, type(ev.response.status).__name__, str(ev.response.url)[:60]))

lst = []
cb = K._net_cb(lst)
cb(ev, None)                                        # nodriver 先试 callback(event, self)
print("回调后 lst:", lst)

ev2 = object.__new__(RR)
ev2.response = object.__new__(cdp.network.Response)
ev2.response.status = 200
ev2.response.url = "https://challenges.cloudflare.com/turnstile/v0/g/7f8c9a/api.js?onload=onloadTurnstileCallback&render=explicit"
cb(ev2)                                             # 再试单参形状


class Lane:                                          # 只要 _netlist 这个形状
    pass


ln = Lane()
ln._netlist = list(lst) + [(200, "https://www.searchpeoplefree.com/find/a/1"),
                           (503, "https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/b/js/0.js"),
                           (200, "https://challenges.cloudflare.com/turnstile/v0/g/aaa/f.js")]
rows = K._net_rows(ln)
print("净行:", rows)
ok = ("429 challenges.cloudflare.com/cdn-cgi/challenge-platform" in rows and "f.js" in rows
      and "find/a/1" not in rows)
print("PASS 状态码归到 URL 且过滤掉站点页" if ok else "FAIL 归因不对")

# -*- coding: utf-8 -*-
"""零流量自证：加载 1207 引擎字节码 + 刀 S，证明三件事——
1) 装刀真的换了 Lane.read / Lane.fetch 方法对象；
2) 真实 CF 挑战页样本被出厂 fam_of 判成 CF挑战页（阳性对照）；
3) 空正文被判成暂态（空壳/other），即出厂会重开的那类。
不联网、不开浏览器、不需要任何密钥。"""
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("KNIFE", "S")  # knife_1208 在 import 时读这个环境变量，不设就装 Z 刀
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402
import engine_spf as spf  # noqa: E402
import engine_tps182 as tps182  # noqa: E402
import knife_1208  # noqa: E402

before_read = spf.Lane.read
before_fetch = spf.Lane.fetch
note = knife_1208.install(spf, core, fps, tps182) or []
after_read = spf.Lane.read
after_fetch = spf.Lane.fetch

fails = []


def chk(name, cond):
    print(("PASS" if cond else "FAIL"), name)
    if not cond:
        fails.append(name)


chk("装刀换了 Lane.read 方法对象", before_read is not after_read)
chk("装刀换了 Lane.fetch 方法对象", before_fetch is not after_fetch)
chk("装刀自报改动清单非空", bool(note))
chk("S 刀计数器在位", bool(getattr(knife_1208, "STATS", {}).get("S")))

body = io.open(os.path.join(HERE, "fixtures", "challenge_raw1.html"),
               encoding="utf-8", errors="replace").read()
fam = spf.fam_of(body)
famname = fam[0] if isinstance(fam, tuple) else fam
chk("真实挑战页样本被判为 CF挑战页（当前: %s）" % famname, famname == "CF挑战页")

empty = spf.fam_of("")
ename = empty[0] if isinstance(empty, tuple) else empty
transient = getattr(spf, "TRANSIENT", ())
chk("空正文判为暂态 %s（当前: %s）" % (transient, ename), ename in transient)

chk("NAV_STOP_S 常数在位 = %s" % getattr(spf, "NAV_STOP_S", None),
    getattr(spf, "NAV_STOP_S", None) is not None)

print("\n结果: %s" % ("全部通过" if not fails else "失败 " + ",".join(fails)))
sys.exit(1 if fails else 0)

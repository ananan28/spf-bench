# -*- coding: utf-8 -*-
"""递归收集一个 pyc 里的所有代码对象（含模块级函数、方法、嵌套闭包），逐版本比差异。"""
import io
import marshal
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load(p):
    d = os.path.dirname(os.path.abspath(p))
    while d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
    for m in ("engine_fps", "engine_core", "engine_tps182", "egress_ip", "mem_audit",
              "engine_spf", "succ1208"):
        sys.modules.pop(m, None)
    raw = io.open(p, "rb").read()
    ns = {"__file__": p, "__name__": os.path.splitext(os.path.basename(p))[0]}
    exec(marshal.loads(raw[16:]), ns)
    return ns


def harvest(ns):
    """返回 {qualname: (co_code_len, consts_repr)}"""
    out = {}

    def rec(co, prefix):
        out[prefix + co.co_name] = (len(co.co_code), tuple(
            c for c in co.co_consts if isinstance(c, (int, float, str, bytes, tuple, frozenset)) and not isinstance(c, bool)))
        for c in co.co_consts:
            if hasattr(c, "co_code"):
                nm = getattr(c, "co_qualname", c.co_name)
                if nm not in out:
                    rec(c, prefix)

    for name, obj in list(ns.items()):
        co = getattr(obj, "__code__", None)
        if co is not None:
            rec(co, "")
        elif isinstance(obj, type):
            for k, v in list(vars(obj).items()):
                c2 = getattr(v, "__code__", None)
                if c2 is not None:
                    rec(c2, obj.__name__ + ".")
    return out


def cmp(label, pa, pb):
    a = harvest(load(pa))
    b = harvest(load(pb))
    only_a = sorted(set(a) - set(b))
    only_b = sorted(set(b) - set(a))
    diff = sorted(k for k in set(a) & set(b) if a[k] != b[k])
    print("\n######## %s : %s vs %s" % (label, pa.split(os.sep)[-2], pb.split(os.sep)[-2]))
    print("  代码对象数 A=%d B=%d ｜ 只在旧版有 %d ｜ 只在新版有 %d ｜ 同名额但实现不同 %d" % (
        len(a), len(b), len(only_a), len(only_b), len(diff)))
    if only_a:
        print("  只在旧版有:", ", ".join(only_a))
    if only_b:
        print("  只在新版有:", ", ".join(only_b))
    for k in diff[:40]:
        print("  ~ %s  旧:码%d 常%s | 新:码%d 常%s" % (
            k, a[k][0], [x for x in a[k][1] if isinstance(x, (int, float))][:6],
            b[k][0], [x for x in b[k][1] if isinstance(x, (int, float))][:6]))
    return a, b


import hashlib
import re
RX_KEY = re.compile(r"chal|cf|wait|sleep|land|timeout|budget|gate|限流|挑战|等待|retry|reload|nav|mem|orphan", re.I)
print("")
print("############ 各版本引擎与 1207 的读页代码差异汇总 ############")
for v in ("214", "1202", "1203", "1206", "1204"):
    for mn in ("engine_spf", "engine_fps"):
        pa = os.path.join("pull", v, mn + ".pyc")
        if not os.path.exists(pa):
            continue
        ha = hashlib.sha256(io.open(pa, "rb").read()).hexdigest()[:12]
        pb = os.path.join("mod", mn + ".pyc")
        hb = hashlib.sha256(io.open(pb, "rb").read()).hexdigest()[:12]
        if ha == hb:
            print("%s %s: 与 1207 逐字节相同" % (v, mn))
            continue
        a = harvest(load(pa))
        b = harvest(load(pb))
        diff = sorted(k for k in set(a) & set(b) if a[k] != b[k])
        kf = [k for k in diff if RX_KEY.search(k)]
        print("%s %s: 旧独有 %d 新独有 %d 实现不同 %d ｜ 其中与 挑战/等待/导航 相关: %s" % (
            v, mn, len(set(a) - set(b)), len(set(b) - set(a)), len(diff), ", ".join(kf) or "无"))
        for k in sorted(set(a) - set(b))[:20]:
            print("     旧独有:", k)
        for k in sorted(set(b) - set(a))[:20]:
            print("     新独有:", k)

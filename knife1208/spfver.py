# -*- coding: utf-8 -*-
"""1203 旧 SPF 引擎 vs 1207 出厂 SPF 引擎：把挑战/等待/落地相关的代码逐个列出来。"""
import io
import marshal
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RX_KEY = re.compile(r"chal|cf|wait|sleep|land|timeout|budget|gate|限流|挑战|等待|retry|reload|nav", re.I)


def load(p):
    d = os.path.dirname(p)
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
    for m in ("engine_fps", "engine_core", "engine_tps182", "egress_ip", "mem_audit", "engine_spf"):
        sys.modules.pop(m, None)
    raw = io.open(p, "rb").read()
    mod = marshal.loads(raw[16:])
    ns = {}
    exec(mod, ns)
    return ns


def walk(ns, prefix=""):
    """列出所有函数/类方法及其字符串常量与数值常量。"""
    out = []
    for name, obj in list(ns.items()):
        if name.startswith("__"):
            continue
        co = getattr(obj, "__code__", None)
        if co is not None:
            strs = [c for c in co.co_consts if isinstance(c, str)]
            nums = [c for c in co.co_consts if isinstance(c, (int, float)) and not isinstance(c, bool)]
            out.append((prefix + name, strs, nums, obj))
        elif isinstance(obj, type):
            out.extend(walk({prefix + name + "." + k: v for k, v in vars(obj).items()}, ""))
    return out


def funcs(ns):
    d = {}
    for cls_name, cls in ns.items():
        if not isinstance(cls, type):
            continue
        for k, v in list(vars(cls).items()):
            co = getattr(v, "__code__", None)
            if co is None:
                continue
            strs = [c for c in co.co_consts if isinstance(c, str)]
            nums = [c for c in co.co_consts if isinstance(c, (int, float)) and not isinstance(c, bool)]
            d["%s.%s" % (cls_name, k)] = (strs, nums, len(co.co_code))
    return d


a = load(r"pull/1203/engine_spf.pyc")
b = load(r"mod/engine_spf.pyc")
print("=== 模块顶层数值常量（等待上限这类）===")
for tag, ns in (("1203", a), ("1207", b)):
    top = {k: v for k, v in ns.items() if isinstance(v, (int, float, str, bool, tuple)) and not k.startswith("__")}
    print(tag, top)
print()
fa, fb = funcs(a), funcs(b)
only_a = sorted(set(fa) - set(fb))
only_b = sorted(set(fb) - set(fa))
print("=== 只在 1203 有的方法 (%d) ===" % len(only_a))
for k in only_a:
    print("  ", k)
print("=== 只在 1207 有的方法 (%d) ===" % len(only_b))
for k in only_b:
    print("  ", k)
print()
print("=== 两边都有、但字节码不同的方法 ===")
for k in sorted(set(fa) & set(fb)):
    if fa[k] != fb[k]:
        print("  %s  1203: 长度%d 数值%s  1207: 长度%d 数值%s" % (k, fa[k][2], fa[k][1][:8], fb[k][2], fb[k][1][:8]))
print()
print("=== 1203 里带挑战/等待关键词的方法细节 ===")
for k, (strs, nums, ln) in sorted(fa.items()):
    if RX_KEY.search(k):
        print("  %-40s 长度%5d 数值%s" % (k, ln, nums[:10]))
        print("      串:", [s[:40] for s in strs[:8]])

print("")
print("############ engine_fps：1203 vs 1207 ############")
pa = load(r"pull/1203/engine_fps.pyc")
pb = load(r"mod/engine_fps.pyc")
fa2, fb2 = funcs(pa), funcs(pb)
print("只在 1203 有的方法 (%d):" % len(set(fa2) - set(fb2)))
for k in sorted(set(fa2) - set(fb2)):
    print("  ", k, "长度", fa2[k][2], "数值", fa2[k][1][:8])
    print("      串:", [x[:38] for x in fa2[k][0][:6]])
print("只在 1207 有的方法 (%d):" % len(set(fb2) - set(fa2)))
for k in sorted(set(fb2) - set(fa2)):
    print("  ", k, "长度", fb2[k][2], "数值", fb2[k][1][:8])
print("两边都有但不同:")
for k in sorted(set(fa2) & set(fb2)):
    if fa2[k] != fb2[k]:
        print("  %s 1203(len%d,数%s) 1207(len%d,数%s)" % (k, fa2[k][2], fa2[k][1][:6], fb2[k][2], fb2[k][1][:6]))

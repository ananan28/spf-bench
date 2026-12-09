# -*- coding: utf-8 -*-
"""复验 稳定(分支) 给的三把刀在 1207 出厂字节里的真实状态。纯读 .pyc，不开网不开浏览器。"""
import io
import marshal
import os
import sys
import types

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
MOD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mod")


def load(name):
    with open(os.path.join(MOD, name + ".pyc"), "rb") as f:
        f.read(16)
        return marshal.load(f)


def walk(code, out, prefix=""):
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            q = prefix + "." + c.co_name if prefix else c.co_name
            out[q] = c
            walk(c, out, q)
    return out


def lines(code):
    out = set()
    for e in code.co_lines():
        ln = e["lnum"] if isinstance(e, dict) else e[1]
        if ln:
            out.add(ln)
    return sorted(out)


def show(mod, key, needles):
    co = INDEX[mod].get(key)
    if co is None:
        print(f"  [{mod}] {key}  <缺失>")
        return None
    strs = [c for c in co.co_consts if isinstance(c, str)]
    nums = [c for c in co.co_consts if isinstance(c, (int, float)) and not isinstance(c, bool)]
    print(f"  [{mod}] {key}  行 {min(lines(co)) if lines(co) else '?'}-{max(lines(co)) if lines(co) else '?'}")
    print(f"     names: {[n for n in sorted(set(co.co_names))]}")
    print(f"     nums : {nums}")
    for s in needles:
        hit = [x for x in strs if s.lower() in x.lower()]
        print(f"     找 {s!r} -> {hit if hit else '无'}")
    return co


def meths(mod, cls):
    keys = sorted(k for k in INDEX[mod] if k.startswith(cls + "."))
    print(f"  [{mod}] {cls} 方法: {[k.split('.')[-1] for k in keys]}")
    return keys


ROOT = {}
for m in ("engine_core", "engine_tps182", "engine_fps", "engine_spf"):
    ROOT[m] = load(m)
INDEX = {m: walk(ROOT[m], {"": ROOT[m]}) for m in ROOT}

print("=" * 70)
print("刀1 前提：SPF 撞页后原地换 sid 到底换不换得动出口")
print("=" * 70)
print("[A] engine_fps 里 _open_relay 调的是哪套中继？")
show("engine_fps", "_open_relay", ["start_relay", "core.", "{session}"])
print("[B] engine_fps 顶层 import 了谁（tps/core 绑到哪个模块）")
fr = INDEX["engine_fps"][""]
print("     顶层 names:", [n for n in fr.co_names][:40])
print("     顶层字符串常量:", [c for c in fr.co_consts if isinstance(c, str)][:25])
print("[C] 两套 LocalProxy 各有哪些方法")
a = meths("engine_core", "LocalProxy")
b = meths("engine_tps182", "LocalProxy")
print("     core 独有:", sorted(set(x.split('.')[-1] for x in a) - set(x.split('.')[-1] for x in b)))
print("     tps182 独有:", sorted(set(x.split('.')[-1] for x in b) - set(x.split('.')[-1] for x in a)))
print("[D] engine_core.LocalProxy.__init__ / start_relay：{session} 是 init 烤死还是 CONNECT 现拼")
show("engine_core", "LocalProxy.__init__", ["session", "b64", "auth"])
show("engine_core", "start_relay", ["session"])
show("engine_core", "LocalProxy._handle", ["session", "auth", "connect"])
show("engine_tps182", "LocalProxy.__init__", ["session", "b64", "auth"])
show("engine_tps182", "LocalProxy.set_session", ["session", "socks", "close"])
show("engine_tps182", "start_relay", ["session"])
print("[E] SPF 侧：_open_once 造 sid 与开中继的顺序，Chrome 代理参数来源")
show("engine_spf", "Lane._open_once", ["sid", "_open_relay", "start_relay", "proxy-server", "ip"])
show("engine_fps", "_fetch", ["set_session", "clear_cookies", "sid_base", "rot"])

print("=" * 70)
print("刀2 探针闸：读到 0 个出口 IP 时继续还是收摊")
print("=" * 70)
co = show("engine_spf", "Lane._open_once", ["cc", "US", "非美", "探针", "gate"])
if co is not None:
    print("     全字符串常量:")
    for c in [x for x in co.co_consts if isinstance(x, str)]:
        print("        ", repr(c)[:160])

print("=" * 70)
print("刀3 空壳/挑战页判定顺序 + read 的重导航条件")
print("=" * 70)
co = show("engine_spf", "fam_of", ["空壳", "RE_CHAL", "RE_BLOCK", "RE_RATE", "body"])
if co is not None:
    print("     fam_of 常量顺序(判定顺序):", [repr(x)[:60] for x in co.co_consts])
show("engine_spf", "Lane.read", ["BLANK_RETRY", "renav", "hung", "nav", "sleep"])
print("[F] engine_spf 顶层常量")
sr = INDEX["engine_spf"][""]
print("     ", [(c, n) for c, n in zip([x for x in sr.co_consts if isinstance(x, (str, int, float, tuple))], [])][:0])
print("     常量表:", [repr(x)[:70] for x in sr.co_consts if not isinstance(x, types.CodeType)][:60])

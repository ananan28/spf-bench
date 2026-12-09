# -*- coding: utf-8 -*-
"""看 Lane.open/close/read 的签名与骨架，以及 tps182 的 set_session/_force_close，为 arm Z 定挂载点。"""
import dis
import marshal
import os
import sys
import types

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
MOD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mod")


def load(n):
    with open(os.path.join(MOD, n + ".pyc"), "rb") as f:
        f.read(16)
        return marshal.load(f)


def walk(code, out, prefix=""):
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            q = (prefix + "." + c.co_name) if prefix else c.co_name
            out[q] = c
            walk(c, out, q)
    return out


T = {m: walk(load(m), {"": load(m)}) for m in ("engine_spf", "engine_tps182", "engine_fps")}


def linums(co):
    out = []
    for e in co.co_lines():
        ln = e["lnum"] if isinstance(e, dict) else e[-1]
        if ln:
            out.append(ln)
    return sorted(set(out))


def sig(mod, key):
    co = T[mod].get(key)
    if co is None:
        print(f"  {key} <缺>")
        return None
    args = co.co_varnames[: co.co_argcount]
    ls = linums(co)
    print(f"  {key}({', '.join(args)}) flags={co.co_flags} L{ls[0]}..{ls[-1]} n={len(ls)}")
    return co


def body(mod, key, n=999, only=None):
    co = T[mod].get(key)
    if co is None:
        return
    print(f"  --- dis {key} ---")
    c = 0
    for ins in dis.get_instructions(co):
        if ins.starts_line:
            print(f"  L{ins.starts_line:<5} {ins.opname:<22} {ins.argrepr}")
        if only and any(w in ins.argrepr for w in only):
            print(f"        *HIT* {ins.opname} {ins.argrepr}")
        c += 1
        if c >= n:
            print("   ...截")
            break


for k in ("Lane.__init__", "Lane.open", "Lane.close", "Lane._open_once", "Lane.fetch", "Lane.read"):
    sig("engine_spf", k)
print()
for k in ("LocalProxy.set_session", "LocalProxy._set_auth", "LocalProxy._force_close", "LocalProxy.__init__"):
    sig("engine_tps182", k)
print()
for k in ("_clear_cookies", "_open_relay"):
    sig("engine_fps", k)

print()
print("=" * 60, "\nLane.close")
body("engine_spf", "Lane.close")
print("=" * 60, "\nLane.open")
body("engine_spf", "Lane.open")
print("=" * 60, "\nset_session / _force_close / _set_auth")
body("engine_tps182", "LocalProxy.set_session")
body("engine_tps182", "LocalProxy._force_close")
body("engine_tps182", "LocalProxy._set_auth")

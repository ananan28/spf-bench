# -*- coding: utf-8 -*-
import inspect, sys, types
sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208\mod")
import engine_spf as spf, engine_fps as fps

def names(f, deep=True):
    out = set()
    stack = [f.__code__]
    while stack:
        c = stack.pop()
        out |= set(c.co_names)
        stack += [x for x in c.co_consts if isinstance(x, types.CodeType)]
    return sorted(out)

for m, n in ((fps, "_content"), (fps, "_href"), (spf, "fam_of")):
    f = getattr(m, n, None)
    if f: print(m.__name__, n, "args=", list(inspect.signature(f).parameters), "names=", names(f)[:20])
ob = fps.__dict__.get("_open_browser") or getattr(spf, "_open_browser", None)
print("_open_browser names:", names(ob)[:40] if ob else None)
if inspect.iscoroutinefunction(ob): print("  is async")
print("Lane methods:", sorted(x for x in dir(spf.Lane) if not x.startswith("__")))

import dis
import importlib.util
import marshal
import sys

sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208\mod")


def load(mod):
    spec = importlib.util.find_spec(mod)
    data = open(spec.origin, "rb").read()
    return marshal.loads(data[16:])


def find(code, dotted, out=None):
    parts = dotted.split(".")
    target = parts[-1]
    stack = [code]
    while stack:
        c = stack.pop()
        if c.co_name == target and len(parts) == 1:
            return c
        for k in c.co_consts:
            if hasattr(k, "co_consts"):
                if parts[0] in (k.co_name,) and len(parts) > 1:
                    stack.append(k)
                elif k.co_name == target:
                    return k
                else:
                    stack.append(k)
    return None


for modname, targets in (("engine_spf", ["process_address", "_run_address", "Lane.__init__",
                                        "Lane.fetch", "build_url", "get_setting", "save_record"]),
                         ("engine_fps", ["_open_browser"])):
    code = load(modname)
    print("=" * 20, modname)
    for t in targets:
        c = find(code, t)
        if c is None:
            print(" NOT FOUND", t)
            continue
        print("-" * 8, t, "args=", c.co_varnames[:c.co_argcount], "flags=", c.co_flags)
        # first ~14 instructions to see defaults/loads
        ins = list(dis.get_instructions(c))
        for i in ins[:6]:
            print("   ", i.opname, i.argrepr)

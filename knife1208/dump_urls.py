import importlib.util
import marshal
import sys

sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208\mod")


def walk(code, out, depth=0):
    for c in code.co_consts:
        if isinstance(c, str):
            out.append((code.co_name, c))
        elif hasattr(c, "co_consts"):
            walk(c, out, depth + 1)


spec = importlib.util.find_spec("engine_spf")
data = open(spec.origin, "rb").read()
code = marshal.loads(data[16:])
names = [n for n in dir(code)][:0]
strings = []
walk(code, strings)
seen = set()
for fn, s in strings:
    if len(s) > 3 and ("/" in s or "http" in s or "searchpeople" in s) and s not in seen:
        seen.add(s)
        if len(s) < 160:
            print("[%s] %r" % (fn, s))
print("---TOPLEVEL NAMES---")
print([n for n in code.co_names])

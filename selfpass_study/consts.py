import marshal, importlib.util, sys, re, types
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = sys.argv[1]
with open(p, "rb") as f:
    f.read(16)
    code = marshal.load(f)
out = []


def walk(c, d=0):
    for k in c.co_consts:
        if isinstance(k, types.CodeType):
            walk(k, d + 1)
        elif isinstance(k, str) and 3 < len(k) < 160:
            if re.search(r"address|/find|search|\{.*\}|peoplefree|%s", k):
                out.append((c.co_name, k))


walk(code)
for n, k in out:
    print("  %-18s %r" % (n, k))
print("总 %d 条" % len(out))

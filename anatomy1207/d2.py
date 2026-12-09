import marshal, sys, types, dis, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = r"C:\Users\AQ28n\Desktop\_cf\pyc"


def load(mod):
    with open(os.path.join(BASE, mod + ".pyc"), "rb") as f:
        f.read(16)
        return marshal.loads(f.read())


def walk(code, path=""):
    yield path or "<module>", code
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            yield from walk(c, (path + "." if path else "") + c.co_name)


def find(mod, dotted):
    code = load(mod)
    for path, co in walk(code):
        if path == dotted or path.endswith("." + dotted):
            return co
    return None


if __name__ == "__main__":
    mod = sys.argv[1]
    fn = sys.argv[2]
    co = find(mod, fn)
    if co is None:
        print("NOT FOUND", mod, fn)
        print("available:")
        for p, c in walk(load(mod)):
            if p != "<module>":
                print("  ", p)
        sys.exit(1)
    print("# %s.%s  line=%s  args=%s" % (mod, fn, co.co_firstlineno, co.co_argcount))
    print("# varnames:", co.co_varnames)
    strs = [x for x in co.co_consts if isinstance(x, str) and x.strip()]
    nums = [x for x in co.co_consts if isinstance(x, (int, float)) and not isinstance(x, bool)]
    print("# consts(str):", strs)
    print("# consts(num):", nums)
    print("# names:", co.co_names)
    print("-" * 60)
    dis.dis(co)

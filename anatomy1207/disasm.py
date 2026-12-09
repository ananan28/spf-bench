# -*- coding: utf-8 -*-
import dis, marshal, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PYC = r"C:\Users\AQ28n\Desktop\_cf\pyc"
def load(p):
    with open(p,"rb") as f:
        f.read(16); return marshal.loads(f.read())
def find(code, name):
    for c in code.co_consts:
        if hasattr(c,"co_consts") and c.co_name == name:
            return c
    return None
import argparse
ap = argparse.ArgumentParser()
ap.add_argument("mod"); ap.add_argument("func")
a = ap.parse_args()
code = load(os.path.join(PYC, a.mod+".pyc"))
f = find(code, a.func)
print("# %s.%s  (首行 %s)" % (a.mod, a.func, f.co_firstlineno))
dis.dis(f)

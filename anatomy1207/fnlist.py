# -*- coding: utf-8 -*-
import marshal, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PYC = r"C:\Users\AQ28n\Desktop\_cf\pyc"
def load(p):
    with open(p,"rb") as f:
        f.read(16); return marshal.loads(f.read())
for mod in ["engine_fps","engine_tps182","engine_spf","engine_core","app_tps"]:
    code = load(os.path.join(PYC, mod+".pyc"))
    funcs = [(c.co_firstlineno, c.co_name) for c in code.co_consts if hasattr(c,"co_consts")]
    funcs.sort()
    print("== %s ==" % mod)
    print("   " + "  ".join("%s@%d" % (n,l) for l,n in funcs))

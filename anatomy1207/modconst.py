# -*- coding: utf-8 -*-
import marshal, os, sys, dis
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PYC = r"C:\Users\AQ28n\Desktop\_cf\pyc"
def load(p):
    with open(p,"rb") as f:
        f.read(16); return marshal.loads(f.read())
for mod in ["engine_fps","engine_core","engine_tps182","engine_spf"]:
    code = load(os.path.join(PYC, mod+".pyc"))
    nums = [c for c in code.co_consts if isinstance(c,(int,float)) and not isinstance(c,bool)]
    # 模块级赋值：名字表里的常量名 + 值，粗略找带 WAIT/S/ROT/STOP/MAX 的
    names = [n for n in code.co_names if any(k in n.upper() for k in ("WAIT","TIMEOUT","ROT","STOP","ATTEMPT","MAX","CHALLENGE","BLANK","HEART","NAV","SLEEP","BUDGET","PAGES","PER"))]
    print("== %s ==" % mod)
    print("  数字常量:", sorted(set(nums))[:40])
    print("  可疑时间/参数名:", names)
    print()

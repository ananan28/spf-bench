# -*- coding: utf-8 -*-
import marshal, os, sys, dis
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PYC = r"C:\Users\AQ28n\Desktop\_cf\pyc"
def load(p):
    with open(p,"rb") as f:
        f.read(16); return marshal.loads(f.read())
WANT = {"BLANK_WAIT_S","NAV_STOP_S","WAIT_HEARTBEAT_S","MEM_WAIT_S","CHALLENGE_WAIT_S",
        "BLANK_WAIT","BLANK_RETRY","US_MAX","MAX_AGE"}
for mod in ["engine_fps","engine_spf","engine_core","engine_tps182"]:
    code = load(os.path.join(PYC, mod+".pyc"))
    ins = list(dis.get_instructions(code))
    print("== %s 模块级赋值 ==" % mod)
    for i,instr in enumerate(ins):
        if instr.opname == "STORE_NAME" and instr.argval in WANT:
            # 往前找最近的 LOAD_CONST（值）
            val = None
            for j in range(i-1, max(0,i-4), -1):
                if ins[j].opname == "LOAD_CONST" and isinstance(ins[j].argval,(int,float)):
                    val = ins[j].argval; break
            print("   %-18s = %r   (行 %d)" % (instr.argval, val, instr.positions.lineno))

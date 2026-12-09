# -*- coding: utf-8 -*-
"""第一轮静态扫描：逐模块找与 白页/关闭/重开/CF挑战/等待/重试 相关的函数与字符串常量。"""
import dis, importlib.util, io, marshal, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PYC = r"C:\Users\AQ28n\Desktop\_cf\pyc"
KW = ["challenge","_cf_chl","cf_clearance","turnstile","captcha","cloudflare","Just a moment",
      "rate","limit","block","white","blank","about:blank","reload","close","timeout","ready",
      "wait","solve","attempt","retry","goto","navigate","sleep","stop","more/check","Step 2",
      "verify","checkpoint","browser","page","load","ERR_","net::","ProxyError"]

def load(p):
    with open(p, "rb") as f:
        f.read(16)
        return marshal.loads(f.read())

def walk(code, mod, acc):
    acc.append((mod, code))
    for c in code.co_consts:
        if hasattr(c, "co_consts"):
            walk(c, mod, acc)

out = []
for fn in sorted(os.listdir(PYC)):
    if not fn.endswith(".pyc"):
        continue
    mod = fn[:-4]
    code = load(os.path.join(PYC, fn))
    acc = []
    walk(code, mod, acc)
    for m, c in acc:
        name = c.co_name
        strc = [s for s in c.co_consts if isinstance(s, str)]
        hits = []
        for s in strc:
            sl = s.lower()
            for k in KW:
                if k.lower() in sl:
                    hits.append(s[:90].replace("\n", " "))
                    break
        # 函数名也参与
        namehits = [k for k in KW if k.lower() in name.lower()]
        if hits or namehits:
            out.append((m, name, c.co_firstlineno, namehits, hits))

# 按模块分组打印，每个函数最多 6 条命中串
seen = set()
for m, name, ln, nh, hits in out:
    key = (m, name, ln)
    if key in seen:
        continue
    seen.add(key)
    print("== %s.%s  (行 %s)  名中:%s" % (m, name, ln, ",".join(nh) or "-"))
    for h in hits[:6]:
        print("      · %s" % h)
print("\n总函数数：%d" % len(seen))

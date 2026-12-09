"""在 app_tps.pyc 里定位调度器：找含「库里还剩」的代码对象，连它的认领/退出逻辑一起反汇编。"""
import dis
import io
import marshal
import sys
import types

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PYC = r"C:\Users\AQ28n\Desktop\_1208\pull\1207\app_tps.pyc"
raw = open(PYC, "rb").read()
try:
    code = marshal.loads(raw[16:])
except Exception:
    code = marshal.loads(raw)

KEYS = ["库里还剩", "停下了", "running", "pending", "派发", "空捞", "开始("]

all_codes = []


def walk(c, depth=0):
    all_codes.append(c)
    for k in c.co_consts:
        if isinstance(k, types.CodeType):
            walk(k, depth + 1)


walk(code)
print("模块代码对象总数 =", len(all_codes))

hits = []
for c in all_codes:
    strs = [x for x in c.co_consts if isinstance(x, str)]
    joined = " ".join(strs)
    for k in ("库里还剩", "停下了"):
        if k in joined:
            hits.append((c.co_name, k))
print("含目标串的函数:", hits)

named = [c for c in all_codes if c.co_name in ("_tick", "run", "start", "_dispatch", "_loop",
                                           "_worker", "_claim", "_next_batch", "_scan",
                                           "on_start", "_scheduler", "_pump", "_fill")]
print("疑似调度器函数名:", [c.co_name for c in named])


def dump(c, label):
    print("\n" + "=" * 70)
    print("### %s  (<%s> 参数=%s)" % (label, c.co_filename, c.co_varnames[:c.co_argcount]))
    print("字符串常量:", [x for x in c.co_consts if isinstance(x, str)][:40])
    buf = io.StringIO()
    dis.dis(c, file=buf, depth=0)
    print(buf.getvalue()[:14000])


for c in all_codes:
    strs = " ".join(x for x in c.co_consts if isinstance(x, str))
    if "库里还剩" in strs:
        dump(c, "含「库里还剩」的 " + c.co_name)
for c in all_codes:
    strs = " ".join(x for x in c.co_consts if isinstance(x, str))
    if "running" in strs and ("pending" in strs or "UPDATE" in strs.upper()):
        dump(c, "涉及 running/pending 状态流转的 " + c.co_name)

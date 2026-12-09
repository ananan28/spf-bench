import glob, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
pat = re.compile(rb"QMhwzRMYO2Y7[\x21-\x7e]{0,60}|[A-Za-z0-9]{10,16}-region[\x21-\x7e]{0,60}|[\x21-\x7e]{0,20}-sid-[\x21-\x7e]{0,30}")
seen = {}
for f in glob.glob("**/*.py", recursive=True) + glob.glob("**/*.pyc", recursive=True) + glob.glob("*.json") + glob.glob("ab/*.json"):
    try:
        b = open(f, "rb").read()
    except Exception:
        continue
    for m in pat.findall(b):
        t = m.decode("utf-8", "replace")[:72]
        seen.setdefault(t, set()).add(f)
for k, v in list(seen.items())[:14]:
    print(" *", k, "<-", list(v)[:2])
print("--- live 日志里出现的 URL")
s = open(sorted(glob.glob("ab/live_P_*.txt"))[-1], encoding="utf-8", errors="replace").read()
for u in sorted(set(re.findall(r"https?://[^\s'\"，】]+", s)))[:16]:
    print("  ", u[:120])
print("--- 导航/落地相关行")
for l in s.splitlines():
    if re.search(r"导航|落地|落进|撞门|撞页|自过|死口", l):
        print("  ", l[:150])
        break

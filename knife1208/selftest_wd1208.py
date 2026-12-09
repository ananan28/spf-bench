# -*- coding: utf-8 -*-
"""安全哨的阳性对照：真造一个"父亲已死的测试浏览器"，看哨认不认、杀不杀、别人的窗动不动。

  python selftest_wd1208.py
"""
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watchdog1208 as wd  # noqa: E402

CHROME = None
for cand in (os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
             os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
             os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe")):
    if os.path.exists(cand):
        CHROME = cand
        break
if not CHROME:
    chrome, _p, _a = wd.census()
    for c in chrome:
        if "--type=" not in c["cl"]:
            CHROME = c["cl"].split('"')[1]
            break
print("用这个 chrome:", CHROME)
assert CHROME and os.path.exists(CHROME), "找不到 chrome 本体，测不得"

prof = os.path.join(os.environ["TEMP"], "uc_selftest_%d" % int(time.time()))
os.makedirs(prof, exist_ok=True)
spawner = r'''
import subprocess, sys, os
p = subprocess.Popen([sys.argv[1], "--user-data-dir=" + sys.argv[2], "--no-first-run",
                      "--disable-session-crashed-bubble", "about:blank"],
                     creationflags=0x00000008 | 0x00000200)
print("CHILD", p.pid, flush=True)
'''
f = os.path.join(HERE, "ab", "_spawn_tmp.py")
open(f, "w", encoding="utf-8").write(spawner)
out = subprocess.run([sys.executable, f, CHROME, prof], capture_output=True, text=True).stdout
print("生出来:", out.strip(), "（生它的进程已退出，它就是孤儿）")
time.sleep(6)

chrome, pythons, avail = wd.census()
alive = {p["pid"] for p in pythons}
tb = [c for c in chrome if "--type=" not in c["cl"] and wd.RX_TESTDIR.search(c["cl"])]
others = [c for c in chrome if "--type=" not in c["cl"] and not wd.RX_TESTDIR.search(c["cl"])]
mine = [c for c in tb if prof.lower().rstrip("\\") in c["cl"].lower()]
orph = [c for c in tb if c["ppid"] not in alive]
print("杀之前：测试浏览器 %d 副（我造的 %d 副，孤儿 %d 副）｜别人的窗 %d 副" % (len(tb), len(mine), len(orph), len(others)))
assert mine, "哨根本没认出一个明显带 Temp\\uc_ 资料夹的浏览器——识别坏了"
assert mine[0] in orph, "我造的孤儿没进孤儿名单——回收逻辑坏了"
before_other_pids = sorted(c["pid"] for c in others)
before_arm_tb = sorted(c["pid"] for c in tb if c not in mine)
# 他的日常 Chrome（默认 User Data）与 Playwright 的窗：这两个集合绝不能因我这一刀少人
protected = sorted(c["pid"] for c in others
                   if "playwright_chromiumdev" in c["cl"] or "User Data" in c["cl"].lower())

res = wd.sweep()
print("这一刀实际下手的 pid:", res["killed"], "｜哨认定的孤儿:", res["orphan"], "｜它眼里的测试浏览器:", res["tb"])
mine_pids = sorted(c["pid"] for c in mine)
bad = [p for p in res["killed"] if p not in res["orphan"]]
mine_gone = [p for p in res["killed"] if p in mine_pids]
time.sleep(4)

chrome, pythons, avail = wd.census()
tb2 = [c for c in chrome if "--type=" not in c["cl"] and wd.RX_TESTDIR.search(c["cl"])]
others2 = [c for c in chrome if "--type=" not in c["cl"] and not wd.RX_TESTDIR.search(c["cl"])]
mine2 = [c for c in tb2 if prof.lower().rstrip("\\") in c["cl"].lower()]
after_other_pids = sorted(c["pid"] for c in others2)
after_arm_tb = sorted(c["pid"] for c in tb2 if prof.lower().rstrip("\\") not in c["cl"].lower())
chrome_all, _py, _av = wd.census()
alive_now = {c["pid"] for c in chrome_all}
still = [p for p in protected if p in alive_now]
print("杀之后：我造的那副还在=%s｜臂自己的测试浏览器未变=%s｜受保护窗 %d 个里还活着 %d 个 %s" % (
    bool(mine2), before_arm_tb == after_arm_tb, len(protected), len(still), protected))
print("        别人的窗 %d→%d（出厂臂本来就在一路关窗开窗，这列不作判据，看受保护那批）" % (
    len(before_other_pids), len(after_other_pids)))
try:
    os.remove(f)
except OSError:
    pass
if bad:
    print("FAIL 这一刀伸到了孤儿名单之外:", bad)
elif mine2:
    print("FAIL 孤儿没被杀掉")
elif len(still) != len(protected):
    print("FAIL 误伤受保护的窗：少了 %s" % sorted(set(protected) - set(still)))
elif before_arm_tb != after_arm_tb:
    print("WARN 在跑的臂自己少了浏览器，得查这一刀")
else:
    print("PASS 认出并杀掉孤儿，受保护的窗与在跑的臂一根毛都没动")

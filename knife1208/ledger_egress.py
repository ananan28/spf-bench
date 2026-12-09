"""逐副浏览器台账：把每一次「开浏览器 sid=… 出口IP=…」和它后面的结局配起来。

目的只有一个——把「是不是出口 IP 的问题」用计数分开算清，不许凭一句 CF 按 IP 分档就下结论。
结局分三档：
  无题   = 这一副没遇到挑战页就读到了内容（后面直接出卡片/入库）
  撞题未过 = 遇到挑战页，且在下一副浏览器开出来之前没变成内容
  撞题自过 = 遇到挑战页，但在不换口的前提下变成了内容
"""
import glob
import os
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"C:\Users\AQ28n\Desktop\_1208\ab"
OPEN_RE = re.compile(r"开浏览器 sid=(\S+) 出口IP=(\d+\.\d+\.\d+\.\d+)")
GOOD_RE = re.compile(r"卡片|入库|无住户|照收")
CHAL_RE = re.compile(r"撞 Cloudflare|撞页 CF挑战页")
DEAD_RE = re.compile(r"判出口死口|断连")

files = sorted(glob.glob(os.path.join(BASE, "live_*.txt")))
rows = []
for fn in files:
    arm = os.path.basename(fn)[5:-4]
    lines = [l.rstrip("\n") for l in open(fn, encoding="utf-8") if l.strip()]
    idx = [i for i, l in enumerate(lines) if OPEN_RE.search(l)]
    for k, i in enumerate(idx):
        m = OPEN_RE.search(lines[i])
        stop = idx[k + 1] if k + 1 < len(idx) else len(lines)
        seg = lines[i + 1:stop]
        ip = m.group(2)
        chal = any(CHAL_RE.search(s) for s in seg)
        good = any(GOOD_RE.search(s) for s in seg)
        dead = any(DEAD_RE.search(s) for s in seg)
        if dead:
            out = "死口"
        elif chal and good:
            out = "撞题自过"
        elif chal:
            out = "撞题未过"
        elif good:
            out = "无题出货"
        else:
            out = "无内容非题"
        rows.append((arm, ip, out))

tot = defaultdict(int)
for arm, ip, out in rows:
    tot[out] += 1
N = len(rows)
print("配对样本：日志 %d 份，逐副浏览器 %d 副" % (len(files), N))
for k, v in sorted(tot.items(), key=lambda kv: -kv[1]):
    print("  %-10s %5d  %5.1f%%" % (k, v, 100.0 * v / N))

# 按 /24 聚合：如果挑战是少数固定网段造成的，说明真是 IP 侧
by_p = defaultdict(lambda: [0, 0])
by_ip = defaultdict(lambda: [0, 0])
for arm, ip, out in rows:
    p = ".".join(ip.split(".")[:3]) + ".0/24"
    bad = out in ("撞题未过", "撞题自过", "死口")
    by_p[p][0] += 1
    by_p[p][1] += 1 if bad else 0
    by_ip[ip][0] += 1
    by_ip[ip][1] += 1 if bad else 0
uniq = len(by_ip)
multi = {k: v for k, v in by_ip.items() if v[0] >= 2}
print("\n出现过的唯一出口 IP = %d 个；其中被用过 ≥2 次的 = %d 个" % (uniq, len(multi)))
print("被用过 ≥2 次的那些 IP，结局是否稳定（同 IP 既出题又畅通 视为不稳定）：")
stable_bad = stable_ok = mixed = 0
for k, (n, bad) in sorted(multi.items(), key=lambda kv: -kv[1][0])[:12]:
    rate = 100.0 * bad / n
    tag = "全堵" if bad == n else ("全通" if bad == 0 else "混合")
    if tag == "全堵":
        stable_bad += 1
    elif tag == "全通":
        stable_ok += 1
    else:
        mixed += 1
    print("   %-18s 用 %2d 次  出题/死口率 %5.1f%%  %s" % (k, n, rate, tag))
print("   ⇒ ≥2 次的 %d 个 IP 里：全堵 %d、全通 %d、同 IP 混合 %d" % (len(multi), stable_bad, stable_ok, mixed))

# 按 /24 看集中度：出题是否聚集在少数网段
bad_p = sorted(((v[1] / v[0], v[0], k) for k, v in by_p.items() if v[0] >= 3), reverse=True)
print("\n样本 ≥3 副的 /24 共 %d 个，出题率最高 5 个 / 最低 5 个：" % len(bad_p))
for r, n, k in bad_p[:5]:
    print("   高 %-18s %2d 副  %5.1f%%" % (k, n, 100 * r))
for r, n, k in bad_p[-5:]:
    print("   低 %-18s %2d 副  %5.1f%%" % (k, n, 100 * r))

# 按臂（=时段）看漂移：若各臂出题率差很多，说明随时间/线路状态变，不是某个固定坏 IP
print("\n按臂（臂=一个时段一批靶）分：副数 / 出题或死口率 / 无题出货率")
for arm in ("B", "E", "A"):
    sub = [r for r in rows if r[0] == arm]
    if not sub:
        continue
    badc = sum(1 for r in sub if r[2] in ("撞题未过", "撞题自过", "死口"))
    goodc = sum(1 for r in sub if r[2] == "无题出货")
    print("  %s 臂 %3d 副  出题/死口 %5.1f%%  无题直接出货 %5.1f%%"
          % (arm, len(sub), 100.0 * badc / len(sub), 100.0 * goodc / len(sub)))

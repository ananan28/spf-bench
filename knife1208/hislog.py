"""只读统计他贴过来的 1207 生产日志（E:\\2.txt）：副数、页族、死口、探针、非美出口漏闸。
不落任何凭证，只打计数。"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

p = sys.argv[1] if len(sys.argv) > 1 else r"E:\2.txt"
lines = [l.rstrip("\n") for l in open(p, encoding="utf-8", errors="replace")]
TS = re.compile(r"^\[(\d\d):(\d\d):(\d\d)\]")
opens = probe_ok = probe_no = dead = chal = disc = blk = nopro = saved = 0
no_proxy_ids = []
dead_after_nopro = 0
last_nopro_sid = None
addr_fail = 0
fail_urls = []
for i, ln in enumerate(lines):
    if "开浏览器 sid=" in ln:
        opens += 1
        if "探针正常" in ln:
            probe_ok += 1
        elif "没读到" in ln:
            probe_no += 1
            m = re.search(r"sid=(\S+)", ln)
            last_nopro_sid = m.group(1) if m else "?"
            no_proxy_ids.append((ln[:8], "超时" if "超时" in ln else "TLS握手失败", ln.split("用时")[-1]))
        m = re.search(r"归属=(\S+)", ln)
        if m and not re.search(r"美国|US", m.group(0)):
            nopro_loc = m.group(0)
            if nopro_loc not in ("归属=未查到[缓存库]", "归属=未查到"):
                no_proxy_ids.append(("非美却开了浏览器", nopro_loc, ""))
    if "零提交" in ln:
        dead += 1
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if last_nopro_sid and last_nopro_sid in "".join(lines[max(0, i - 6):i]):
            dead_after_nopro += 1
        if TS.match(ln) and TS.match(nxt) and TS.match(ln)[1:3] == TS.match(nxt)[1:3]:
            blk += 1
    if "撞页 CF挑战页" in ln:
        chal += 1
    if "撞页 断连/证书页" in ln:
        disc += 1
    if "撞页 黑名单" in ln or "撞页 限流" in ln:
        addr_fail += 0
    if "入库" in ln:
        saved += 1
    if "已重试 12 次" in ln and "https://" in ln and "失败(SPF)" not in ln:
        fail_urls.append(ln)
    if "非美出口放弃" in ln:
        nopro_loc_skip = 1
wall = ""
t0 = TS.match(lines[0]) if lines else None
t1 = TS.match(lines[-1]) if lines else None
span = "?"
if t0 and t1:
    span = (int(t1.group(2)) * 60 + int(t1.group(3))) - (int(t0.group(2)) * 60 + int(t0.group(3)))
    span += (int(t1.group(1)) - int(t0.group(1))) * 3600
print("文件:", p, "行数:", len(lines), "日志跨度:", span, "秒")
print("开浏览器 %d 副｜探针正常 %d｜探针没读到 %d" % (opens, probe_ok, probe_no))
print("撞CF题 %d 次｜断连/证书 %d 次｜导航零提交(白页) %d 次｜其中与重开同一分钟 %d 次" % (chal, disc, dead, blk))
print("入库行 %d 条｜单页重试12次耗尽的行 %d 条" % (saved, len(fail_urls)))
print("探针没读到明细:")
for a in no_proxy_ids:
    print("   ", a)

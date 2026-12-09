"""把地址表 error 整串按页族归类（一条地址可以同时命中多种），只报计数，不复读原文。"""
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
con = sqlite3.connect("file:C:/Users/AQ28n/AppData/Local/Temp/_ro2.db?mode=ro", uri=True)
rows = con.execute("select status, ifnull(error,'') e, people, phones from addresses").fetchall()
done = [r for r in rows if r[0] == "done"]
fail = [r for r in rows if r[0] == "failed"]
print("总 %d 条：成功 %d（%.1f%%）、失败 %d（%.1f%%）" %
      (len(rows), len(done), 100.0 * len(done) / len(rows), len(fail), 100.0 * len(fail) / len(rows)))
print("成功那批入库人数合计 = %d，有号人数 = %d" %
      (sum(r[2] or 0 for r in done), sum(r[3] or 0 for r in done)))

CAT = [
    ("列表发现失败（一个列表页都没进过）", r"列表发现失败"),
    ("详情页撞 CF挑战页 重试耗尽", r"页族 CF挑战页"),
    ("详情页 断连/证书页（9 秒判死口）", r"页族 断连/证书页"),
    ("详情页 限流页", r"页族 限流页"),
    ("详情页 黑名单页", r"页族 黑名单页"),
    ("详情页 空壳/other", r"页族 (空壳|other)"),
]
print("\n失败 46 条按死因（整串匹配，可重叠）：")
for name, pat in CAT:
    n = sum(1 for r in fail if re.search(pat, r[1]))
    print("  %-38s %3d  占失败 %5.1f%%" % (name, n, 100.0 * n / max(1, len(fail))))
other = [r for r in fail if not any(re.search(p, r[1]) for _, p in CAT)]
print("  %-38s %3d" % ("以上都不沾", len(other)))

# 成功批里有多少也曾经撞过挑战（说明挑战不是必死）
hit_done = sum(1 for r in done if "CF挑战页" in r[1])
print("\n成功那批里 error 串也提到过 CF挑战页 的 = %d 条（撞过但重试扛过去了）" % hit_done)
con.close()

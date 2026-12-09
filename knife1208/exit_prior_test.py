"""出口前科有没有预测力？臂内按顺序切半：前半学期、后半用，看净收益是否 >0。"""
import glob, os, re, sys, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
OPEN = re.compile(r"开浏览器 sid=(\S+) 出口IP=(\S+?)(?:（探针正常）)?归属=(.*?)(?:\[自报\]|\[缓存库\]| 用时)")
def parse(fn):
    rows=[]; cur=None
    for ln in open(fn,encoding="utf-8",errors="replace"):
        m=OPEN.search(ln)
        if m:
            if cur: rows.append(cur)
            ip=m.group(2)
            ok=ip[:1].isdigit()
            cur={"p8":ip.split(".")[0] if ok else None,"p16":".".join(ip.split(".")[:2]) if ok else None,
                 "probe_ok":ok,"fate":"未收尾","people":0}
            continue
        if cur is None: continue
        if "入库 " in ln: cur["fate"]="入库"; cur["people"]+=1
        elif "撞页 CF挑战页" in ln: cur["fate"]="CF"
        elif "撞页 断连/证书页" in ln: cur["fate"]="断连"
        elif "撞页 other" in ln: cur["fate"]="other"
    if cur: rows.append(cur)
    return rows
arms=[f for f in sorted(glob.glob("ab/live_*.txt"))]
print("臂内前科留出验证（只用副数≥40 的臂）\n")
tot_skip=tot_skip_bad=tot_lost_people=tot_open=0
for fn in arms:
    rows=parse(fn)
    if len(rows)<40: continue
    half=len(rows)//2
    ship=collections.Counter(); seen=collections.Counter()
    for r in rows[:half]:
        if r["p8"]:
            seen[r["p8"]]+=1
            if r["people"]: ship[r["p8"]]+=1
    skip=0; skip_bad=0; lost=0
    for r in rows[half:]:
        p=r["p8"]
        if not p: continue
        n=seen.get(p,0)
        if n>=6:
            rate=ship[p]/n
            if rate<=0.05:          # 该 /8 学前科时几乎不出货 → 用它就浪费
                skip+=1; lost+=r["people"]
                if r["fate"]=="CF" or r["fate"]=="断连": skip_bad+=1
    arm=os.path.basename(fn)
    print("  %-24s 副=%-4d 后半=%-4d 按前科该跳过=%-4d 其中真败=%-4d 误杀出货=%d  跳过率 %.1f%%"%(
        arm,len(rows),len(rows)-half,skip,skip_bad,lost,100*skip/max(1,len(rows)-half)))
    tot_skip+=skip; tot_skip_bad+=skip_bad; tot_lost_people+=lost; tot_open+=len(rows)-half
print("\n=== 合计 ===")
print("后半副数 %d  按前科该跳过 %d (%.1f%%)  其中确实失败 %d (%.1f%%)  误杀真出货副 %d"%(
    tot_open,tot_skip,100*tot_skip/max(1,tot_open),tot_skip_bad,100*tot_skip_bad/max(1,tot_skip),tot_lost_people))
# 折算速度收益：跳过一副败副省 ≈3 秒换口 + 若死口再省 11 秒；每副平均出货贡献按实测摊
saved=tot_skip_bad*3.0+ (tot_skip-tot_skip_bad)*0
print("粗算：省下 %d 副 ×3.0 秒(纯换口中位) = %.0f 秒；赔掉 %d 副真出货"%(tot_skip_bad,saved,tot_lost_people))

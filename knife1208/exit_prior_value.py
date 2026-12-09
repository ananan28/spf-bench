"""把「出口前科」折算成速度：每副的下场秒数按同车道相邻两次开浏览器之差算。"""
import glob, os, re, sys, statistics, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HEAD = re.compile(r"\[\+\s*([\d.]+)s W(\d+)\]")
OPEN = re.compile(r"开浏览器 sid=(\S+) 出口IP=(\S+?)(?:（探针正常）)?归属=(.*?)(?:\[自报\]|\[缓存库\]| 用时)")
def parse(fn):
    rows=[]; cur=None
    for ln in open(fn,encoding="utf-8",errors="replace"):
        h=HEAD.search(ln)
        t=float(h.group(1)) if h else None
        w=int(h.group(2)) if h else None
        m=OPEN.search(ln)
        if m:
            if cur: rows.append(cur)
            ip=m.group(2); ok=ip[:1].isdigit()
            cur={"p8":ip.split(".")[0] if ok else None,"probe_ok":ok,"lane":w,"t0":t,"fate":"未收尾","people":0}
            continue
        if cur is None: continue
        if "入库 " in ln: cur["fate"]="入库"; cur["people"]+=1
        elif "撞页 CF挑战页" in ln: cur["fate"]="CF"
        elif "撞页 断连/证书页" in ln: cur["fate"]="断连"
        elif "撞页 other" in ln: cur["fate"]="other"
        elif "判出口死口" in ln: cur["dead"]=cur.get("dead",0)+1
    if cur: rows.append(cur)
    for i,r in enumerate(rows):
        nxt=[x["t0"] for x in rows[i+1:] if x["lane"]==r["lane"] and x["t0"]]
        r["life"]=round(nxt[0]-r["t0"],1) if (nxt and r["t0"] and nxt[0]) else None
    return rows
print("%-24s %5s %6s %8s %8s %8s %8s"%("臂","副","可跳副","跳过副均秒","真败均秒","省车道秒","误杀人数"))
grand=0; lost=0
for fn in sorted(glob.glob("ab/live_*.txt")):
    rows=parse(fn)
    if len(rows)<40: continue
    half=len(rows)//2
    ship=collections.Counter(); seen=collections.Counter()
    for r in rows[:half]:
        if r["p8"]: seen[r["p8"]]+=1; ship[r["p8"]]+=1 if r["people"] else 0
    sk=[r for r in rows[half:] if r["p8"] and seen.get(r["p8"],0)>=6 and ship[r["p8"]]/seen[r["p8"]]<=0.05]
    if not sk:
        print("%-24s %5d %6d   —— 前科挑不出可跳的（好段）"%(os.path.basename(fn),len(rows),0)); continue
    lives=[r["life"] for r in sk if r["life"]]
    bad=[r for r in sk if r["fate"] in ("CF","断连","other","未收尾")]
    lostp=sum(r["people"] for r in sk)
    save=sum(r["life"] or 3.0 for r in sk)
    grand+=save; lost+=lostp
    print("%-24s %5d %6d   %8.1f   %8.1f   %8.0f   %8d"%(
        os.path.basename(fn),len(rows),len(sk),statistics.median(lives) if lives else 0,
        statistics.median([r["life"] for r in bad if r["life"]] or [0]),save,lostp))
print("\n合计可省车道秒 %.0f，误杀出货人数 %d"%(grand,lost))
for fn,lanes,wall,people in (("T",8,1505,36),("U",8,966,42),("R",8,897,10),("V",8,551,19)):
    rows=parse("ab/live_%s_*.txt"%fn if False else sorted(glob.glob("ab/live_%s_*.txt"%fn))[-1])
    half=len(rows)//2
    ship=collections.Counter(); seen=collections.Counter()
    for r in rows[:half]:
        if r["p8"]: seen[r["p8"]]+=1; ship[r["p8"]]+=1 if r["people"] else 0
    sk=[r for r in rows[half:] if r["p8"] and seen.get(r["p8"],0)>=6 and ship[r["p8"]]/seen[r["p8"]]<=0.05]
    save=sum(r["life"] or 3.0 for r in sk); lostp=sum(r["people"] for r in sk)
    if not sk: print("  %s 臂：无可跳"%fn); continue
    newp=max(0,people-lostp); neww=max(1,wall-save/lanes)
    print("  %s 臂：跳 %d 副 省墙钟 %.0fs(=%.0f车道秒/%d道) 人数 %d→%d  人/分钟 %.2f→%.2f (%+.1f%%)"%(
        fn,len(sk),save/lanes,save,lanes,people,newp,60*people/wall,60*newp/neww,
        100*((60*newp/neww)/(60*people/wall)-1)))

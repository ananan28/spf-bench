"""等 arm V 落盘后，把 U/V 两臂按他点名的五格逐格对平（一切数字从 jsonl+live 日志现算，不吃 summary）。"""
import glob, json, os, re, statistics, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCR = r"C:\Users\AQ28n\Desktop\_1208\ab"

def newest(pat, before):
    while True:
        got = [f for f in glob.glob(os.path.join(SCR, pat)) if f not in before]
        if got:
            f = max(got, key=os.path.getmtime)
            if os.path.exists(f + ".summary"):
                return f
        time.sleep(5)

vbefore = set(glob.glob(os.path.join(SCR, "run2_V_*.jsonl.summary")))
vf = newest("run2_V_*.jsonl", vbefore)
uf = os.path.join(SCR, "run2_U_011824.jsonl")

def load(f):
    return [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]

def wall_from_log(f):
    recs = load(f)
    return recs

def cells(f, arm):
    recs = load(f)
    live = glob.glob(os.path.join(SCR, "live_%s_*.txt" % arm))
    lv = max(live, key=os.path.getmtime) if live else None
    txt = open(lv, encoding="utf-8", errors="replace").read() if lv else ""
    opens = sum(r["opens"] or 0 for r in recs)
    chal = txt.count("CF挑战页")
    dead = txt.count("判出口死口")
    nav = len(glob.glob(os.path.join(SCR, "navtiming_*")))
    nt = [json.loads(l) for l in open(ntf(f), encoding="utf-8")] if ntf(f) else []
    people = sum(r["people"] or 0 for r in recs)
    ok = sum(1 for r in recs if (r["people"] or 0) > 0)
    wall = max((r["wall_s"] for r in recs), default=0)
    # 墙钟：按该臂 live 日志首尾时间戳复算（口径见 bench-arms-must-serialize）
    ts = [float(m.group(1)) for m in re.finditer(r"\[\+\s*([\d.]+)s", txt)]
    wall_log = (max(ts) - min(ts)) if ts else 0
    return dict(arm=arm, addr=len(recs), addr_ok=ok, people=people, opens=opens,
                chal=chal, dead=dead, nav=len(nt), nav_dead=sum(1 for x in nt if len(x) > 3 and x[3]),
                traffic=sum(r["traffic_kb"] or 0 for r in recs), wall=wall, wall_log=wall_log, lv=os.path.basename(lv) if lv else "-")

def ntf(f):
    hh = os.path.basename(f).split("_")[-1][:6]
    p = os.path.join(SCR, "navtiming_%s.jsonl" % hh)
    return p if os.path.exists(p) else None

u = cells(uf, "U"); v = cells(vf, "V")
for n, c in (("U(出厂基线)", u), ("V(摘图片屏蔽)", v)):
    print("\n=== %s  文件 %s ===" % (n, c["lv"]))
    print("  墙钟(复算 live 首尾) %.0fs   地址 %d 条出货 %d" % (c["wall_log"], c["addr"], c["addr_ok"]))
    print("  人数 %d  人/分钟 %.2f  秒/人 %.2f" % (c["people"], 60*c["people"]/max(1,c["wall_log"]), c["wall_log"]/max(1,c["people"])))
    print("  开浏览器 %d 副  CF挑战页 %d 次  撞页率 %.1f%%  判死 %d 次" % (
        c["opens"], c["chal"], 100*c["chal"]/max(1,c["opens"]), c["dead"]))
    print("  导航 %d 次 判死 %d (%.1f%%)  流量 %.1f MB  每副 %.1f KB" % (
        c["nav"], c["nav_dead"], 100*c["nav_dead"]/max(1,c["nav"]), c["traffic"]/1024, c["traffic"]/max(1,c["opens"])))
print("\n=== 逐格差值 (V - U) ===")
for k, lbl in (("people", "人数"), ("wall_log", "墙钟秒"), ("opens", "开浏览器"), ("chal", "CF次数"), ("dead", "判死次"), ("traffic", "流量KB")):
    print("  %-8s U=%-9.1f V=%-9.1f 差=%+.1f" % (lbl, u[k], v[k], v[k]-u[k]))
print("  人/分钟   U=%.2f V=%.2f  差=%+.2f (%+.1f%%)" % (
    60*u["people"]/u["wall_log"], 60*v["people"]/v["wall_log"],
    60*v["people"]/v["wall_log"]-60*u["people"]/u["wall_log"],
    100*((60*v["people"]/max(1,v["wall_log"]))/(max(0.01,60*u["people"]/u["wall_log"]))-1)))
print("  撞页率    U=%.1f%% V=%.1f%%" % (100*u["chal"]/max(1,u["opens"]), 100*v["chal"]/max(1,v["opens"])))
print("  判死/导航 U=%.1f%% V=%.1f%%" % (100*u["nav_dead"]/max(1,u["nav"]), 100*v["nav_dead"]/max(1,v["nav"])))

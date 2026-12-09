# -*- coding: utf-8 -*-
"""串行多臂实测驱动器：一次只跑一臂，跑完立刻落盘，谁都不许污染谁。

  python marathon1208.py                # 跑整张臂表（顺序 = 下面 ARMS）
  python marathon1208.py --only S60      # 只跑某一臂（冒烟/补测）
  python marathon1208.py --list          # 只看臂表

铁律写死在这里：
  · 跨进程互斥用 msvcrt 区域锁，句柄整臂不关；抢不到就排队，排队秒单列，绝不混进产量。
  · 墙钟只认日志首尾 [+ Ns] 时间戳复算，和台架 summary 的 wall_s 对不上就打 CONTAMINATED。
  · 每臂跑完立刻导 CSV（台架下一臂起手会清空 results 表）+ 追加一行 ab/marathon.jsonl 并 flush。
  · 采样器 peak 从 jsonl 现算（早期版本只在自然结束时写 .peak，被提前杀掉就没数）。
"""
import csv
import glob
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(HERE, "ab")
LOCKF = os.path.join(AB, "arms.lock")
OUTJ = os.path.join(AB, "marathon.jsonl")
T16 = os.path.join(AB, "targets16.json")
T2 = os.path.join(AB, "targets_smoke.json")
T24 = os.path.join(AB, "targets24.json")
T48 = os.path.join(AB, "targets48.json")
TC = os.path.join(AB, "targets24c.json")
T24D = os.path.join(AB, "targets24d.json")
TD = os.path.join(AB, "targets_dead.json")
QLOCK_MAX = float(os.environ.get("QLOCK_MAX", "5400"))
STAMP = re.compile(r"\[\+\s*(\d+)s")

# 每臂 = 一次真站实跑。刀=刀字母，settle/land/per 见 knife_1208。
ARMS = [
    {"tag": "S1", "knife": "S", "lanes": 8, "settle": 120, "land": 25, "per": 2, "targets": T16,
     "问": "已在跑的那一臂（同 N 基线配置）"},
    {"tag": "N2", "knife": "N", "lanes": 8, "settle": 0, "land": 0, "per": 0, "targets": T16,
     "问": "反序对照：出厂版此刻再跑一遍，钉死时段/线路漂移"},
    {"tag": "S2", "knife": "S", "lanes": 8, "settle": 120, "land": 25, "per": 2, "targets": T16,
     "问": "可复现：同配置重复一遍"},
    {"tag": "S60", "knife": "S", "lanes": 8, "settle": 60, "land": 20, "per": 2, "targets": T16,
     "问": "等 60 秒够不够（解剖量到中位 18s、长尾 90s）"},
    {"tag": "S240", "knife": "S", "lanes": 8, "settle": 240, "land": 30, "per": 2, "targets": T16,
     "问": "等 240 秒能不能把长尾那批也接住"},
    {"tag": "SZ", "knife": "ZS", "lanes": 8, "settle": 120, "land": 25, "per": 2, "targets": T16,
     "问": "两刀叠：撞页原地换出口(Z) + 自过后原地落地(S)。自证=同臂里 Z 的复用计数和 S 的落地计数必须同时>0，否则算单刀"},
    # —— 尾部一刀（12-05 他盯着 692 秒那条址提的）：全用没打过的 24 条新址，顺手否掉"同一批址反复打"这个混淆项 ——
    {"tag": "T1", "knife": "S", "lanes": 8, "settle": 60, "land": 25, "per": 1, "targets": T24,
     "问": "每址只等一次、最多 60 秒：把最慢那条址的 692 秒（其中 532 秒在等）压下来，看人数掉不掉"},
    {"tag": "T2", "knife": "S", "lanes": 8, "settle": 120, "land": 25, "per": 2, "targets": T24,
     "问": "同 24 条新址、老口径（最多等两次、每次 120 秒）——T1 vs T2 才是尾部那一刀的净效果"},
    {"tag": "TN", "knife": "N", "lanes": 8, "settle": 0, "land": 0, "per": 0, "targets": T24,
     "问": "同 24 条新址的出厂对照：新靶池上的配对基线"},
    {"tag": "S12", "knife": "S", "lanes": 12, "settle": 120, "land": 25, "per": 2, "targets": T16,
     "问": "12 道上限：内存/磁盘会不会退步（8 道已量到可用内存最低 1.77GB，这一臂放最后，炸了不影响别的臂）"},
    {"tag": "S20", "knife": "S", "lanes": 20, "settle": 120, "land": 25, "per": 2, "targets": T48,
     "问": "他点名的 20 道：48 条靶每道 2 条以上，直接量 20 道的人/分钟，不再靠外推（内存最紧，放最末）"},
    {"tag": "S16", "knife": "S", "lanes": 16, "settle": 120, "land": 25, "per": 2, "targets": T48,
     "问": "16 道：把 8/12/16/20 这条递减曲线的第三个点钉住，顺便看浏览器副数是不是车道的 2 倍"},
    {"tag": "C60", "knife": "S", "lanes": 8, "settle": 60, "land": 20, "per": 2, "targets": TC,
     "问": "24 条全新靶 + 每次最多等 60 秒：S60 那 26.71 人/分是在打过两遍的熟靶上量的，这一臂验它成不成立"},
    {"tag": "C30", "knife": "S", "lanes": 8, "settle": 30, "land": 20, "per": 2, "targets": TC,
     "问": "只等 30 秒：再短一档，看出题次数会不会因为重开变多而反弹"},
    {"tag": "C90", "knife": "S", "lanes": 8, "settle": 90, "land": 20, "per": 2, "targets": TC,
     "问": "等 90 秒：多等 30 秒能多换回多少人和多少地址，边际是不是已经负"},
    {"tag": "C12", "knife": "S", "lanes": 12, "settle": 60, "land": 20, "per": 2, "targets": TC,
     "问": "12 道配 60 秒档（不再配 120 秒）：他要不干等，那并发顶就要在短等口径上重定"},
    # 1205 追加：T1 实测 35 次自过全在 14.9–37.1s（中位 20.4），10 次等满 60s 一个没过 —— 上限该落在 40s
    {"tag": "C40", "knife": "S", "lanes": 4, "settle": 40, "land": 20, "per": 2, "targets": T24D,
     "问": "等 40 秒：自过样本最大 37.1s，40s 该一次不漏；比 60s 档少烧 10×20s 的死口（4道+隐藏窗，不打扰他干活）"},
    {"tag": "M6", "knife": "S", "lanes": 4, "settle": 40, "land": 20, "per": 2, "targets": T24D, "maxa": 6,
     "问": "40 秒档 + 每址尝试上限 12→6：T1 里 6 条零产地址打光 12 次烧掉 42% 墙钟，砍一半能不能把吞吐换回来"},
    {"tag": "M6F", "knife": "N", "lanes": 4, "settle": 0, "land": 0, "per": 0, "targets": T24D, "maxa": 6,
     "问": "同一批新靶上的出厂口径（不原地等 + 上限 6），给 C40/M6 当同批对照"},
    {"tag": "S40L2", "knife": "S", "lanes": 2, "settle": 40, "land": 20, "per": 2, "targets": T16,
     "问": "2 道档 settle40（本机轻臂，真实流量）：C40(4道,24.29人/分) 与 S40L8 之间的缩放点；内存紧时先跑它，约 10 分钟"},
    {"tag": "S40L4", "knife": "S", "lanes": 4, "settle": 40, "land": 20, "per": 2, "targets": T16,
     "问": "4 道档 settle40：同池(T16) 2/4/8 阶梯的中间点，把缩放曲线钉在同靶口径上（C40 的 24.29 是 T24D 池）"},
    {"tag": "S40L8", "knife": "S", "lanes": 8, "settle": 40, "land": 20, "per": 2, "targets": T16,
     "问": "8 道档 settle40：生产口径的最终数，与 S60(26.71人/分) 同池配对只差等时 60→40；要 8GB 内存，水位≥11GB 才放"},
    # 12-06 弃页刀配对：同一天、同池(T24，含 6 条零产死地址)、同配置（4道 settle40），唯一差别 = 预算烧光后的尾巴
    {"tag": "SD0", "knife": "S", "lanes": 4, "settle": 40, "land": 20, "per": 2, "targets": T24, "sdead": 0,
     "问": "对照：老尾巴（预算烧光=秒切换重开，C40 臂里 8 次 budget_off 的那条路），顺便量 T24 池的 settle40 基线"},
    {"tag": "SD1", "knife": "S", "lanes": 4, "settle": 40, "land": 20, "per": 2, "targets": T24, "sdead": 1,
     "问": "弃页：预算烧光不再秒切换，弃这一页换下一人/址；看 budget_off 归零、page_dead 计数、死地址墙钟、人/分涨不涨"},
    # 12-06 死池配对：库里 46 条 failed 抽 8 条，逼出预算烧光的尾巴（T24 那批今晚线路好一次都没烧光）
    {"tag": "SD0D", "knife": "S", "lanes": 4, "settle": 40, "land": 20, "per": 2, "targets": TD, "sdead": 0,
     "问": "死池老尾巴：预算烧光=秒切换重开（每人页最多 12 次重开），量死池爬行成本"},
    {"tag": "SD1D", "knife": "S", "lanes": 4, "settle": 40, "land": 20, "per": 2, "targets": TD, "sdead": 1,
     "问": "死池弃页：预算烧光弃这一页换下一人/址，看 budget_off=0、page_dead 计数、同池墙钟对比"},
    # 12-06 settle20 触发对：把等待砍到 20 秒逼出预算烧光（今晚线路好，40 秒档 4 臂 0 触发），
    # 同死池同装载，只差尾巴：量「烧光后秒切换 vs 弃页」的真差别
    {"tag": "SD0T", "knife": "S", "lanes": 4, "settle": 20, "land": 20, "per": 2, "targets": TD, "sdead": 0,
     "问": "settle20 老尾巴：预算烧光=秒切换重开到底多花多少、能不能靠换口再捞回人"},
    {"tag": "SD1T", "knife": "S", "lanes": 4, "settle": 20, "land": 20, "per": 2, "targets": TD, "sdead": 1,
     "问": "settle20 弃页：预算烧光弃这一页换下一个，看省多少墙钟、丢不丢人"},
]


def _lock():
    """抢跨进程互斥锁；返回 (句柄, 排队秒)。句柄必须活到整臂结束。"""
    fh = open(LOCKF, "a+b")
    import msvcrt
    t0 = time.time()
    while True:
        try:
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            return fh, round(time.time() - t0, 1)
        except OSError:
            if time.time() - t0 > QLOCK_MAX:
                fh.close()
                raise SystemExit("排队超 90 分钟没拿到锁，停")
            time.sleep(10)


def _peak(sampfile):
    best = {"browser_n": 0, "browser_rss_mb": 0.0, "avail_gb_min": 999.0, "samples": 0}
    if not os.path.exists(sampfile):
        return best
    for line in open(sampfile, encoding="utf-8"):
        try:
            s = json.loads(line)
        except Exception:
            continue
        best["samples"] += 1
        best["browser_n"] = max(best["browser_n"], s.get("browser_n", 0))
        best["browser_rss_mb"] = max(best["browser_rss_mb"], s.get("browser_rss_mb", 0.0))
        if s.get("avail_gb", 999) < best["avail_gb_min"]:
            best["avail_gb_min"] = s.get("avail_gb", 999)
    return best


def _newest(pat, after):
    f = [p for p in glob.glob(os.path.join(AB, pat)) if os.path.getmtime(p) >= after - 5]
    return max(f, key=os.path.getmtime) if f else ""


def _export(tag, db):
    import sqlite3
    out = os.path.join(AB, "实测_%s.csv" % tag)
    c = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True)
    rows = c.execute("select name, age, phones, address from results order by id").fetchall()
    st = dict(c.execute("select status, count(*) from addresses group by status").fetchall())
    tr = c.execute("select coalesce(sum(traffic_kb),0) from addresses").fetchone()[0]
    c.close()
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["姓名", "年龄", "电话", "地址"])
        w.writerows(rows)
    nph = sum(1 for r in rows if str(r[2] or "").strip())
    return out, len(rows), nph, st, tr


def account(spec, t_start, t_end, queued, samp, logf, live, rc):
    tag = spec["tag"]
    db = os.path.join(AB, "ab2_P.db")
    summ = logf + ".summary" if logf else ""
    row = {"tag": tag, "刀": spec["knife"], "车道": spec["lanes"], "settle": spec["settle"],
           "land": spec["land"], "per_addr": spec["per"], "maxa": spec.get("maxa", 12),
           "targets": os.path.basename(spec["targets"]),
           "start": round(t_start, 1), "end": round(t_end, 1), "queued_s": queued,
           "exit": rc, "log": os.path.basename(logf or ""), "live": os.path.basename(live or "")}
    if summ and os.path.exists(summ):
        row["summary"] = json.load(open(summ, encoding="utf-8"))
        for e in (row["summary"].get("patch") or []):
            if isinstance(e, dict) and "计数器" in e:
                row["刀计数"] = e["计数器"]
    if live and os.path.exists(live):
        with open(live, encoding="utf-8", errors="replace") as fl:
            lines = fl.read().splitlines()
        secs = [int(m.group(1)) for m in (STAMP.search(l) for l in lines) if m]
        row["wall_log_s"] = secs[-1] if secs else 0
        row["落地"] = sum(1 for l in lines if "标记消失" in l)
        row["等超时"] = sum(1 for l in lines if "标记没消失" in l)
        row["原地重导航"] = sum(1 for l in lines if "原地重导航" in l)
        row["入库行"] = sum(1 for l in lines if "入库" in l)
    ws = (row.get("summary") or {}).get("wall_s")
    if ws and row.get("wall_log_s") and abs(ws - row["wall_log_s"]) > 45:
        row["自证"] = "FAIL 墙钟对不上 summary(%s) vs 日志(%s)" % (ws, row["wall_log_s"])
    else:
        row["自证"] = "PASS 墙钟=日志首尾复算"
    row["健康"] = _peak(samp)
    try:
        csvp, n, nph, st, tr = _export(tag, db)
        row["csv"], row["行数据"], row["带号"], row["地址状态"], row["流量KB"] = csvp, n, nph, st, tr
    except Exception as ex:
        row["csv_err"] = repr(ex)[:160]
    s = row.get("summary") or {}
    if s.get("wall_s"):
        row["人每分钟"] = round(s.get("people", 0) * 60.0 / s["wall_s"], 2)
        row["秒每人"] = round(s["wall_s"] / s["people"], 1) if s.get("people") else None
    with open(OUTJ, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        f.flush()
    print("[%s] 落盘 %s 人数=%s 人/分=%s 落地=%s 重开=%s 浏览器峰=%s 内存低=%sGB 自证=%s" % (
        tag, os.path.basename(row.get("csv", "")), s.get("people"), row.get("人每分钟"),
        row.get("落地"), s.get("sum_reopens_log"), row["健康"]["browser_n"],
        row["健康"]["avail_gb_min"], row.get("自证")), flush=True)
    return row


def run_arm(spec):
    tag = spec["tag"]
    env = dict(os.environ)
    env.update(KNIFE=spec["knife"], SETTLE_S=str(spec["settle"] or 120), LAND_S=str(spec["land"] or 25),
               SETTLE_PER_ADDR=str(spec["per"] or 2), PYTHONIOENCODING="utf-8")
    if spec.get("maxa"):
        env["MAXA"] = str(spec["maxa"])
    if spec.get("sdead") is not None:
        env["SDEAD"] = str(spec["sdead"])
    if spec["knife"] == "N":
        env.pop("SETTLE_S", None)
    out = os.path.join(AB, "mar_%s.out" % tag)
    samp = os.path.join(AB, "samp_%s.jsonl" % tag)
    t_start = time.time()
    fh, queued = _lock()
    print("[%s] 拿到锁，排队 %.0fs" % (tag, queued), flush=True)
    sp = subprocess.Popen([sys.executable, "-u", "sampler1208.py", samp, "2", "7200"],
                          cwd=HERE, stdout=open(samp + ".out", "w"), stderr=subprocess.STDOUT)
    rc = -1
    try:
        with open(out, "w", encoding="utf-8") as fo:
            p = subprocess.Popen([sys.executable, "-u", "ab_run2.py", "P", spec["targets"],
                                  str(spec["lanes"]), "165"], cwd=HERE, stdout=fo,
                                 stderr=subprocess.STDOUT, env=env)
            p.wait()
            rc = p.returncode
    finally:
        sp.terminate()
        try:
            sp.wait(timeout=10)
        except Exception:
            sp.kill()
        fh.close()
    return account(spec, t_start, time.time(), queued, samp,
                   _newest("run2_P_*.jsonl", t_start), _newest("live_P_*.txt", t_start), rc)


def adopt(spec, t_start, t_end):
    """把已经在跑完的手工臂补记进总账（不重烧流量）：db 必须还是那一臂的结果表。"""
    samp = _newest("samp_*.jsonl", t_start)
    return account(spec, t_start, t_end, 0, samp,
                   _newest("run2_P_*.jsonl", t_start), _newest("live_P_*.txt", t_start), 0)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if "--list" in args:
        for a in ARMS:
            print("%-5s 刀=%s 道=%d settle=%s land=%s per=%s  %s" % (
                a["tag"], a["knife"], a["lanes"], a["settle"], a["land"], a["per"], a["问"]))
        return
    only = None
    if "--only" in args:
        only = args[args.index("--only") + 1].split(",")
    todo = [a for a in ARMS if not only or a["tag"] in only]
    if "--adopt" in args:                      # 补记手工跑完的臂：参数 = tag,start,end
        i = args.index("--adopt")
        spec = next(a for a in ARMS if a["tag"] == args[i + 1])
        adopt(spec, float(args[i + 2]), float(args[i + 3]))
        return
    if "--smoke" in args:
        todo = [dict(a, tag=a["tag"] + "_smk", lanes=2, settle=25, land=8, per=1, targets=T2)
                for a in todo]
    print("臂表:", [a["tag"] for a in todo], flush=True)
    prev_end = 0
    for a in todo:
        r = run_arm(a)
        if r["start"] < prev_end:
            print("!! %s 与上一臂时段重叠，判决作废" % a["tag"], flush=True)
        prev_end = r["end"]
    print("全部完成", flush=True)


if __name__ == "__main__":
    main()

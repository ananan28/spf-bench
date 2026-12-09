# -*- coding: utf-8 -*-
"""刀 T 离线逻辑证：复刻 1207 调度器主循环与 _claim_pending 语义，看死占位回收成不成。

用例（全本地临时库，不联网、不起浏览器、不打包）：
  A 出厂态：一条地址跑完了却没落状态 → 行挂在 running → 下一次认领空手 → work() 提前 break。
  B 挂刀态：同一个漏、同一批地址 → 那一行被捡回 pending 并重新跑完，整轮正常收工。
  C 保护：此刻真在 process_address 里的行（updated_at 早过宽限）绝不被误捡。
  D 边界：别的轮次留下的 running（本进程没认领过）一条都不动。
"""
import os
import sqlite3
import sys
import tempfile
import threading
import time
import types

os.environ["KNIFE"] = "T"
os.environ["GRACE_S"] = os.environ.get("GRACE_S", "0")
sys.path.insert(0, r"C:\Users\AQ28n\Desktop\_1208")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = os.path.join(tempfile.mkdtemp(prefix="knT_"), "tps_data.db")
N_ADDR = int(os.environ.get("N_ADDR", "10"))
ADDRS = ["%04d Test St, Test City, TX 77000" % i for i in range(N_ADDR)]
MISS = {ADDRS[6]}          # 模拟事故：跑完了但状态没落到自己行上
HOLD = set()               # 用例 C：假装一直"在跑"的行
FOREIGN = {ADDRS[9]}       # 用例 D：本进程没认领过的别的轮次遗留


def make_db():
    con = sqlite3.connect(DB)
    con.execute("DROP TABLE IF EXISTS addresses")
    con.execute("CREATE TABLE addresses (id INTEGER PRIMARY KEY, address TEXT, status TEXT,"
                "records INT, people INT, phones INT, error TEXT, created_at TEXT,"
                "updated_at TEXT, traffic_kb INT, empty_passes INT, defer_passes INT)")
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    for a in ADDRS:
        con.execute("INSERT INTO addresses(address,status,records,people,phones,error,updated_at)"
                    " VALUES(?,'pending',0,0,0,'',?)", (a, now))
    con.commit()
    con.close()


def stamp_old(address, secs=999):
    con = sqlite3.connect(DB)
    con.execute("UPDATE addresses SET status='running', updated_at=? WHERE address=?",
                (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - secs)), address))
    con.commit()
    con.close()


class _Q(object):
    """生产形状的第一个坑：调度器继承 QObject，实例上自带 connect（信号槽用的）。
    刀要是按 slf.connect() 取库连接，每次回收都抛 TypeError —— 刀静默失效。"""

    def connect(self, *a, **kw):
        raise TypeError("PySide6.QtCore.QObject.connect(): not enough arguments")


class FakeSched(_Q):
    """只留跟占位有关的几个方法，SQL 逐字照抄 1207 字节码。work() 复刻第 843-892 行主循环。"""

    def __init__(self, cap=1, pull=2, miss=()):
        self.cap = cap
        self.pull = pull
        self.miss = set(miss)
        self.running = True
        self.lanes = list(range(cap))
        self.out = []

    # 生产形状：出厂调度器类上没有 self.connect，库连接来自模块级 eng.connect()
    # （app_tps 里 eng 是按核心当场绑的引擎模块）。刀必须自己去 globals 捞 eng。

    def _pull_size(self):
        return self.pull

    def _release_pending(self, addrs):
        con = eng.connect()
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        for a in addrs:
            con.execute("UPDATE addresses SET status='pending', updated_at=? "
                        "WHERE address=? AND status='running'", (ts, a))
        con.commit()
        con.close()

    def _recover_running(self):
        con = eng.connect()
        n = con.execute("UPDATE addresses SET status='pending', updated_at=? WHERE status='running'",
                        (time.strftime("%Y-%m-%d %H:%M:%S"),)).rowcount
        con.commit()
        con.close()
        return n

    def _claim_pending(self, n):
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        con = eng.connect()
        rows = [r[0] for r in con.execute(
            "SELECT address FROM addresses WHERE status='pending' ORDER BY id LIMIT ?", (n,)).fetchall()]
        for a in rows:
            con.execute("UPDATE addresses SET status='running', updated_at=? WHERE address=?", (ts, a))
        con.commit()
        con.close()
        return rows

    def _pending_left(self):
        con = eng.connect()
        c = con.execute("SELECT COUNT(*) c FROM addresses WHERE status IN ('pending','running')").fetchone()[0]
        con.close()
        return c

    def _take_lane(self):
        return self.lanes[0] if self.lanes else 0

    def _free_lane(self, lane):
        pass

    def _mark_failed(self, address, err):
        con = eng.connect()
        con.execute("UPDATE addresses SET status='failed', error=?, updated_at=? "
                    "WHERE address=? AND status IN ('running','pending')",
                    (str(err)[:180], time.strftime("%Y-%m-%d %H:%M:%S"), address))
        con.commit()
        con.close()


def make_engine():
    m = types.ModuleType("engine_spf_Tfake")

    def process_address(address, *a, **kw):
        if address in HOLD:
            time.sleep(1.5)
        con = sqlite3.connect(DB)
        if address in MISS_GLOBAL:               # 复刻事故：落库落到了别的行上
            con.execute("UPDATE addresses SET records=31, traffic_kb=3378 WHERE address=?", (address,))
        else:
            con.execute("UPDATE addresses SET status='done', records=7, people=3, phones=3, "
                        "traffic_kb=900, error='', updated_at=? WHERE address=?",
                        (time.strftime("%Y-%m-%d %H:%M:%S"), address))
        con.commit()
        con.close()

    m.process_address = process_address
    m.connect = lambda: sqlite3.connect(DB)
    sys.modules["engine_spf_Tfake"] = m
    return m


MISS_GLOBAL = set(MISS)


def work(sched, max_iter=400):
    """出厂 work() 主循环：queue 空才认领；出队即派发；futures/queue 全空就 break。"""
    queue, futures, dispatched, done_n = [], {}, 0, 0
    reason = ""
    eng = sys.modules["engine_spf_Tfake"]
    for _ in range(max_iter):
        if not sched.running:
            reason = "已停止/已暂停"
            break
        if not queue:
            queue.extend(sched._claim_pending(sched._pull_size()))
        while sched.running and len(futures) < sched.cap and queue:
            addr = queue.pop(0)
            lane = sched._take_lane()
            th = threading.Thread(target=eng.process_address, args=(addr,), daemon=True)
            futures[th] = addr
            dispatched += 1
            th.start()
        if not futures and not queue:
            left = sched._pending_left()
            reason = ("停下了（库里还剩 %d 条待处理，却一条都没捞到 —— 这是异常，不是跑完）" % left
                      if left else "跑完了（库里已无待处理地址）")
            break
        for th in [t for t in futures if not t.is_alive()]:
            th.join()
            futures.pop(th, None)
            done_n += 1
        if futures:
            time.sleep(0.02)
    sched.running = False
    return dict(dispatched=dispatched, done=done_n, reason=reason)


def smap():
    con = sqlite3.connect(DB)
    m = dict(con.execute("SELECT address, status FROM addresses").fetchall())
    con.close()
    return m


def dist(m):
    out = {}
    for v in m.values():
        out[v] = out.get(v, 0) + 1
    return out


eng = make_engine()
import knife_1208 as K                                    # noqa: E402

print("GRACE_S=%r  地址数=%d  丢状态的地址=%d 条" % (K.GRACE_S, N_ADDR, len(MISS)))
LOGS = []

# ── A 出厂态 ──
make_db()
rA = work(FakeSched(miss=MISS))
mA = smap()
print("\n[A 出厂态] %s" % rA)
print("[A 出厂态] 分布 %s ｜ 挂 running: %d 条" % (dist(mA), dist(mA).get("running", 0)))

# ── 挂刀 ──
proof = K._install_T(eng, None, None, None)
print("\n[T 自证] %s" % proof[0]["挂载"])
print("[T 自证] %s" % proof[0]["自证"])

# ── D 边界：本进程没认领过的遗留，刀不该动 ──
make_db()
stamp_old(ADDRS[3])                                     # 假装上一轮遗留，_T_MINE 里没它
schedD = FakeSched(miss=MISS)
K._T_MINE.clear()
K._T_LIVE.clear()
gotD = schedD._claim_pending(2)
mD = smap()
okD = mD[ADDRS[3]] == "running"
print("\n[D 边界] 未认领的遗留行 status=%s → %s ｜ 认领到 %d 条" % ("running", mD[ADDRS[3]], len(gotD)))

# ── C 保护：真在跑的行不能被误捡 ──
make_db()
schedC = FakeSched(miss=MISS)
schedC._claim_pending(1)                                # 认领进 _T_MINE
stamp_old(ADDRS[0], secs=999)
K._T_MINE[ADDRS[0]] = time.time() - 999
K._T_LIVE[ADDRS[0]] = 1                                 # 此刻真在 process_address 里
schedC._claim_pending(1)
mC = smap()
okC = mC[ADDRS[0]] == "running"
print("[C 保护] 在跑的行(认领于 999s 前) status=%s %s" % (mC[ADDRS[0]], "PASS 没被误捡" if okC else "FAIL 被误捡"))
K._T_LIVE.clear()

# ── B 挂刀态：同一个漏 ──
make_db()
K._T_MINE.clear()
K._T_LIVE.clear()
K._T_TRIES.clear()
rB = work(FakeSched(miss=MISS))
mB = smap()
print("\n[B 挂刀态] %s" % rB)
print("[B 挂刀态] 分布 %s ｜ 挂 running: %d 条" % (dist(mB), dist(mB).get("running", 0)))
print("[B 刀计数器] %s" % K.STATS["T"])

okA = "停下了" in rA["reason"] and dist(mA).get("running", 0) == 1
okB = ("跑完了" in rB["reason"] and dist(mB).get("running", 0) == 0
       and K.STATS["T"]["recycled"] >= 1 and K.STATS["T"]["giveup"] == 1
       and rB["dispatched"] <= N_ADDR + 1 + K.RECYCLE_MAX)
print("\n==== 判定 ====")
print("A 出厂态确实提前停 + 挂 1 条 running : %s  (%s)" % ("PASS" if okA else "FAIL", rA["reason"][:46]))
print("B 挂刀后同一个漏不再卡死、跑完收工   : %s  (派发%d vs 出厂%d，回收%d次，判失败%d条)"
      % ("PASS" if okB else "FAIL", rB["dispatched"], rA["dispatched"],
         K.STATS["T"]["recycled"], K.STATS["T"]["giveup"]))
print("B 收工理由: %s" % rB["reason"][:60])
print("C 真在跑的行不被误捡                 : %s" % ("PASS" if okC else "FAIL"))
print("D 别的轮次遗留一行不动               : %s" % ("PASS" if okD else "FAIL"))
sys.exit(0 if all([okA, okB, okC, okD]) else 1)

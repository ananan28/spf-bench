"""1208 成功率刀 —— 只动 SPF 收页那一段的运行时行为，214 那七个模块的字节码一个字节都不改。

为什么要动这里（全是从 1207 成品 exe 里抽出的 engine_spf 字节码读出来的，不是猜的）：

  · 模块级 `TRANSIENT = ('空壳', 'other')` —— 页族 `CF挑战页` 不在里面。
    `Lane.read`(695) 的收页轮询里有 `elif family not in TRANSIENT: break`，
    于是页面一读出来是挑战页，**第一次轮询就退出 = 等 0 秒**。
  · 退回 `Lane.fetch`(743)：页族 ≠ 期望 ⇒ 打「第 N/12 次 listing 撞页 CF挑战页，重开浏览器换 sid」
    → `close()` → 下一轮 `open()` → `engine_fps._open_browser`(937) 没有 --user-data-dir，
    nodriver 每次开全新临时档案 ⇒ **刚拿到的 cf_clearance 跟着一起扔掉**，CF 重新出一遍题。
  · 就算不退，`BLANK_WAIT=12.0` / `PAGE_CAP_S=30.0` 也远短于实测的挑战自过时间 74~160 秒，
    而且到点会**重新导航** —— 每重导航一次挑战从零计时。

  结论：SPF 这条路结构上就过不去挑战，和出口 IP 是不是美国的没关系。

改法（三条，全是这一处）：
  1. `CF挑战页` 认成「值得等」的页族；
  2. 等挑战的时候**只轮询、绝不重导航、绝不重开浏览器**；
  3. 收口上限按「这一趟是不是在等挑战」算，不按当前一瞬读到的页族算
     （挑战页跳转的那一两秒正文会短暂读成空壳，不能因此判定这趟不是在等挑战）。

不改的：`fam_of` 的页族判定、导航竞速 `_nav_race`、出口死口判据、`residents`/`phone_of` 抽取、
`Lane.fetch` 的 12 次重试框架、以及内存刀和磁盘刀 —— 一个字节都没碰。
"""

import sys

VERSION = "1208-succ2"

# 实测（11-15 五地址台账）挑战自过要 74.5 / 86.5 / 142.9 / 149.9 / 159.0 秒，
# 单次上限取 165 秒；但 1208-succ1 只有单次上限，撞 12 次重试就是 12×165=33 分钟挂着不动，
# 所以再加一条**每条地址的等待总预算**：认真等满一次，预算烧完退回 1207 的快失败。
CHAL_WAIT_S = 165.0
CHAL_TOTAL_S = 200.0

CHAL = "CF挑战页"
_APPLIED = [False]
_NOTE = []


def _lane_read_src():
    """替换版 Lane.read —— 逐段对着 214 的字节码写，只在标了 [刀] 的地方不同。"""
    return r'''
async def read(self, url, kind):
    started = time.time()
    body = ''
    family = '空壳'
    hung = False
    for attempt in range(1, BLANK_RETRY + 1):
        if self.opt['nav_stop'] <= 0:
            await asyncio.wait_for(self.tab.get(url), timeout=25)
        else:
            hung = await self._nav_race(url)
        self.stat['navs'] += 1
        if attempt:
            self.stat['renav'] += 1
        if hung:
            family, body = ('断连/证书页', '')
            self.log('导航 %g 秒零提交，判出口死口' % self.opt['nav_stop'])
            break
        waiting_chal = False          # [刀] 这一趟是不是在等挑战（锁存，不因一瞬页族而缩短）
        budget = CHAL_TOTAL_S - getattr(self, 'chal_used_s', 0.0)   # [刀] 这条地址还剩多少等待预算
        wait_started = time.time()
        prev_len = -1
        while True:
            try:
                body = str(await asyncio.wait_for(fps._content(self.tab), timeout=4) or '')
            except Exception:
                pass
            family, _mark = fam_of(body)
            if family == 'CF挑战页' and not waiting_chal:   # [刀] 见过挑战页就锁定，并说人话
                waiting_chal = True
                self.log('撞 Cloudflare 挑战页，原地等最多 %d 秒（本条地址剩余预算 %d 秒）' % (
                    int(min(CHAL_WAIT_S, max(0.0, budget))), int(max(0.0, budget))))
            waited = time.time() - wait_started
            cap = min(CHAL_WAIT_S, max(0.0, budget)) if waiting_chal else BLANK_WAIT   # [刀]
            if waited >= cap:
                break
            if kind == 'listing' and family in ('地址列表页', '无住户地址页'):
                if len(body) == prev_len and waited >= EMPTY_SETTLE_S:
                    break
                prev_len = len(body)
            elif family not in TRANSIENT:
                break
            else:
                await asyncio.sleep(min(0.35, max(0.0, cap - waited)))
        if waiting_chal:              # [刀] 记账 + 不再导航（重导航会把挑战计时清零）
            self.chal_used_s = getattr(self, 'chal_used_s', 0.0) + (time.time() - wait_started)
            self.chal_tries = getattr(self, 'chal_tries', 0) + 1
            if self.chal_used_s >= CHAL_TOTAL_S:
                self.log('等待预算用尽（本条地址已耗 %d 秒等挑战）：后面不再等，按老路子换出口' % int(self.chal_used_s))
            break
        if family not in TRANSIENT or (time.time() - started) > PAGE_CAP_S:
            break
    self.stat['reads'] += 1
    return family, body
'''


def install(spfg=None, log=None):
    """把刀装到 engine_spf 上。装第二次什么都不做（幂等），返回是否通电。"""
    if _APPLIED[0]:
        return True
    say = log or (lambda s: _NOTE.append(s))
    try:
        spf = spfg or __import__("engine_spf")
    except Exception as exc:
        say("成功率刀没通上电：engine_spf 导入失败（%s）—— 抓取照旧跑，只是还按老路子几秒就重开。" % type(exc).__name__)
        return False
    try:
        # 函数体里的名字运行期按 engine_spf 的 globals 解析，所以这两个常量必须落到模块命名空间里，
        # 不能只放在 exec 的 locals —— 否则第一趟就 NameError。
        spf.CHAL_WAIT_S = CHAL_WAIT_S
        spf.CHAL_TOTAL_S = CHAL_TOTAL_S
        ns = {}
        exec(compile(_lane_read_src(), "succ1208_lane_read", "exec"), spf.__dict__, ns)
        if CHAL not in tuple(spf.TRANSIENT):
            spf.TRANSIENT = tuple(spf.TRANSIENT) + (CHAL,)
        spf.Lane.read = ns["read"]
        _APPLIED[0] = True
        say("成功率刀已通电：SPF 撞 Cloudflare 挑战页原地等，单次最多 %d 秒、每条地址总预算 %d 秒"
            "（老版是 0 秒就扔掉重开，一条地址最多重开 12 副浏览器）。" % (int(CHAL_WAIT_S), int(CHAL_TOTAL_S)))
        return True
    except Exception as exc:
        say("成功率刀没通上电：%s（%s）—— 抓取照旧跑。" % (type(exc).__name__, exc))
        return False


def hook_import():
    """engine_spf 是 app_tps 里才导入的，入口壳这层得等它进来到货再装刀。"""
    if _APPLIED[0]:
        return
    import builtins
    real = builtins.__import__

    def patched(name, *a, **k):
        m = real(name, *a, **k)
        if name == "engine_spf" and not _APPLIED[0]:
            install(m)
            for line in _NOTE:
                try:
                    sys.stderr.write("[1208] " + line + "\n")
                except Exception:
                    pass
        return m

    builtins.__import__ = patched


def install_nav(spfg=None, seconds=30.0, log=None):
    """第二把（可选）：把「导航多少秒零提交就判出口死口」从出厂的 9 秒抬高。
    214 的 `_nav_race` 只要 9 秒内没等到第一个字节提交，就把这副浏览器整个扔掉重开——
    泰国打到美国住宅口的冷隧道经常不止 9 秒，这就是「白页几秒钟就关闭重新打开」。
    只改模块常量 NAV_STOP_S（process_address 里 `_setting_int('spf_nav_stop_s', NAV_STOP_S)` 的兜底），
    设置表里有这个键时仍以设置为准。判死逻辑本身一个字都没改。
    """
    try:
        spf = spfg or __import__("engine_spf")
    except Exception as exc:
        (log or (lambda s: _NOTE.append(s)))("导航门没改上：engine_spf 导入失败（%s）" % type(exc).__name__)
        return False
    old = getattr(spf, "NAV_STOP_S", None)
    spf.NAV_STOP_S = float(seconds)
    (log or (lambda s: _NOTE.append(s)))("导航零提交判死口的时间已从 %s 秒改成 %d 秒（设置里 spf_nav_stop_s 若存在仍以设置为准）。"
                                          % (old, int(seconds)))
    return True


def status():
    return {"applied": _APPLIED[0], "version": VERSION, "notes": list(_NOTE),
            "chal_wait_s": CHAL_WAIT_S, "chal_total_s": CHAL_TOTAL_S}

# -*- coding: utf-8 -*-
"""外部刀挂载点（不改 1207 任何生产代码，只在本进程里换方法对象）。

用法：KNIFE=Z python -u ab_run2.py P targets.json 8 165
  Z = 撞页原地换 sid 复用浏览器（不重开 Chrome），并逐次实测出口 IP 是否真换。
  G = 探针读不到出口 IP 就不开浏览器（1204 台账 +2.6%、当年没写进代码那一刀）。
install() 必须返回含函数名 + 生效计数的自证清单；返回空 = 空跑，台架直接停。
凭证铁律：本文件与它打的日志里不出现代理账号/口令/完整 upstream。
"""
import asyncio
import json
import os
import random
import time

KNIFE = "".join(c for c in (os.environ.get("KNIFE") or "Z").upper() if c in "NZGKASRTUW")
STATS = {}


def _anchor(spf, name):
    """出厂方法锚点，挂在 spf 模块自己身上：本文件被重复 import 也不会把补丁当出厂套娃。"""
    box = spf.__dict__.setdefault("_KNIFE_PRISTINE", {})
    return box.setdefault(name, getattr(spf.Lane, name))


def _cur(spf, name):
    """叠刀时用：包「当下挂着的那个」而不是出厂那个，否则后挂的刀会把先挂的 fetch 整层跳过
    （Z 的 _z_on 就丢在里层，close 永远走真重开）。"""
    return getattr(spf.Lane, name)


def _mk_sid(G):
    random, ALPHA = G["random"], G.get("ALPHA", "abcdefghijklmnopqrstuvwxyz0123456789")
    return "".join(random.choice(ALPHA) for _ in range(12))


def _ip_of(v):
    try:
        return str(v or "").strip()
    except Exception:
        return ""


# ────────────────────────────── 刀 Z ──────────────────────────────
def _install_Z(spf, core, fps, tps182):
    G = spf.Lane._open_once.__globals__          # 生产命名空间：fps/tps/egress/random/ALPHA…
    tps, egress = G["tps"], G["egress"]
    orig_close = _anchor(spf, "close")
    orig_fetch = _cur(spf, "fetch")
    st = STATS["Z"] = {
        "reuse": 0, "fallback": 0, "ip_moved": 0, "ip_same": 0, "ip_unknown": 0,
        "nonus_back": 0, "tunnels_dropped": 0, "cookie_fail": 0, "reuse_secs": 0.0,
        "probe_err": 0, "sid_len_bad": 0,
    }

    async def close_z(self):
        """只在 fetch 的撞页路径里生效：浏览器不关，换 sid + 掐在飞隧道 + 清 cookie。"""
        armed = getattr(self, "_z_on", False)
        relay = self.relay
        if (not armed or self.browser is None or self.tab is None or relay is None
                or not hasattr(relay, "set_session") or not hasattr(relay, "_force_close")):
            st["fallback"] += 1
            return await orig_close(self)
        st["reuse"] += 1
        t0 = time.time()
        old_ip = _ip_of(self.ip)
        socks = list(getattr(relay, "_live_socks", ()) or ())
        for s in socks:
            try:
                relay._force_close(s)
            except Exception:
                pass
        new = _mk_sid(G)
        if len(new) != 12:
            st["sid_len_bad"] += 1
        relay.set_session(new)
        self.sid = new
        self.upstream = tps.build_upstream_proxy(
            fps._sticky_template(self.opt["proxy_template"]), self.opt["proxy_pass"], new)
        st["tunnels_dropped"] += len(socks)
        try:
            await fps._clear_cookies(self.tab)
        except Exception:
            st["cookie_fail"] += 1
        ip0 = cc = ""
        try:
            loop = asyncio.get_running_loop()
            r = await asyncio.wait_for(
                loop.run_in_executor(None, egress.read_geo_via_proxy, self.upstream, 3.0), 6.0)
            ip0, cc = _ip_of(r[0]), _ip_of(r[1]).upper()
        except Exception:
            st["probe_err"] += 1
        if cc and cc != "US":
            # 出厂 us_gate 本来就不该放这条线进页；回退成真重开，让 _open_gated 继续管非美上限
            st["nonus_back"] += 1
            st["reuse_secs"] += time.time() - t0
            self.log("复用换口落在非美出口(%s)，退回整副重开让归属闸接手" % cc)
            return await orig_close(self)
        if ip0 and old_ip:
            st["ip_moved" if ip0 != old_ip else "ip_same"] += 1
        else:
            st["ip_unknown"] += 1
        self.ip = ip0 or self.ip
        cost = time.time() - t0
        st["reuse_secs"] += cost
        self.log("复用浏览器换 sid 出口IP=%s %s 掐隧道%d 用时%.1fs"
                 % (ip0 or "没读到", ("换口" if ip0 and ip0 != old_ip else "未变/未知"), len(socks), cost))
        return None

    async def fetch_z(self, url, kind):
        self._z_on = True
        try:
            return await orig_fetch(self, url, kind)
        finally:
            self._z_on = False

    spf.Lane.close = close_z
    spf.Lane.fetch = fetch_z
    return [
        {"刀": "Z 撞页原地换 sid 不重开 Chrome", "挂载": "engine_spf.Lane.close + Lane.fetch"},
        {"计数器": st},
    ]


# ────────────────────────────── 刀 G ──────────────────────────────
def _install_G(spf, core, fps, tps182):
    """探针一个 IP 都没读到时，别把 Chrome 开出去。
    出厂 _open_once 只在 cc 明确非美时收手（'归属地没读到…不误杀'），读不到=放行。
    挂载点：fps.wait_for_memory —— 出厂正是在探针之后、_open_browser 之前调它一次，
    此时调用帧里 ip0 就是探针结果，改判不用重写 61 行的 _open_once。"""
    st = STATS["G"] = {"kills": 0, "pass_nogate": 0, "saw_probe_dead": 0}
    import sys as _sys
    fps_wait_memory_orig = fps.__dict__.setdefault(
        "_KNIFE_ORIG_wm", fps.wait_for_memory)

    def _caller_frame(name, need_local):
        fr = _sys._getframe(2)
        for _ in range(6):
            if fr is None:
                return None
            if fr.f_code.co_name == name and need_local in fr.f_locals:
                return fr
            fr = fr.f_back
        return None

    def wm_patched(log, *a, **kw):
        try:
            caller = _caller_frame("_open_once", "ip0")
        except Exception:
            caller = None
        if caller is None:
            return fps_wait_memory_orig(log, *a, **kw)
        lane, ip0, gate = caller.f_locals.get("self"), caller.f_locals.get("ip0"), caller.f_locals.get("gate")
        if gate and not _ip_of(ip0):
            st["saw_probe_dead"] += 1
            if lane is not None:
                try:
                    lane.log("探针没读到出口IP，跳过开浏览器（刀G）")
                except Exception:
                    pass
            st["kills"] += 1
            raise spf.SpfNeedNewIp("探针没读到出口IP")
        st["pass_nogate"] += 1
        return fps_wait_memory_orig(log, *a, **kw)

    fps.wait_for_memory = wm_patched
    STATS["G"]["target"] = "engine_fps.wait_for_memory"
    return [{"刀": "G 探针没读到出口IP就不开浏览器", "挂载": "engine_fps.wait_for_memory（调用帧里读 _open_once.ip0）"},
            {"计数器": st}]


# ────────────────────────────── 刀 K ──────────────────────────────
SETTLE_S = float(os.environ.get("SETTLE_S", "45"))          # 一条地址允许原地等挑战的秒数
SETTLE_PER_ADDR = int(os.environ.get("SETTLE_PER_ADDR", "1"))
POLL = (os.environ.get("POLL") or "full").lower()[:1]       # c=只问标题/URL/标记（便宜），f=每次取整页
CHAL_WORDS = ("just a moment", "version control", "checking your browser",
              "verify you are human", "attention required", "why do i have to")
CURVE = []                                                  # 每次等待一条：等待秒/轮询次数/结局页族
# 刀 A = 刀 K + 解剖：等待期间按定点抓页面内部状态，回答「等的这 200 秒里 CF 到底在不在动」。
AUTOPSY = os.environ.get("AUTOPSY", "")
CHECKS = [float(x) for x in (os.environ.get("CHECKS") or "0,3,8,15,25,40,60,85,110,140,170,200").split(",")]
NSNAP = int(os.environ.get("NSNAP", "2"))                    # 每条址存几份整页原件
import re as _re_mod
_RX_NET = _re_mod.compile(r"challenge-platform|cdn-cgi|turnstile|challenges\.cloudflare", _re_mod.I)
_snap_done = [0]


def _net_cb(lst):
    """nodriver 的回调收到的是 cdp.network.ResponseReceived 真对象，取 ev.response.status/url。
    形状搞错就是整列静默空跑，所以单列一个函数、离线用真 CDP 报文自证。"""
    def _cb(ev, _t=None):
        try:
            lst.append((int(ev.response.status), ev.response.url))
        except Exception:
            pass
    return _cb


def _net_rows(self, n=9):
    """本副浏览器实际收到的验证接口响应码：状态码 + 主机 + 路径尾（站点自己的页不算）。"""
    rows = []
    for code, u in (getattr(self, "_netlist", None) or ()):
        if _RX_NET.search(u or ""):
            parts = str(u).split("/")
            host = parts[2] if len(parts) > 2 else str(u)[:20]
            rows.append("%s %s/%s" % (code, host, "/".join(parts[3:])[:44]))
    return " || ".join(rows[-n:])
JS_AUTO = r"""
(function(){
 var R=function(a){try{return a()}catch(e){return 'ERR'}};
 var q=function(s){try{return document.querySelectorAll(s)}catch(e){return []}};
 var ifr=[];
 var walk=function(root,d){
   if(d>4||ifr.length>6)return;
   var els;try{els=root.querySelectorAll('*')}catch(e){return}
   for(var i=0;i<els.length;i++){var el=els[i];
     if(el.tagName==='IFRAME'&&ifr.length<6)ifr.push((el.getAttribute('src')||'').replace(/^https?:\/\//,'').slice(0,80));
     if(el.shadowRoot)walk(el.shadowRoot,d+1);}
 };
 walk(document,0);
 var rs=R(function(){return performance.getEntriesByType('resource')});
 if(!Array.isArray(rs))rs=[];
 var ch=rs.filter(function(e){return /challenge-platform|cdn-cgi|cf-chl|turnstile|challenges\.cloudflare/.test(e.name)});
 var ri=q('input[name=cf-turnstile-response]');
 var o={
  title:R(function(){return document.title.slice(0,70)}),
  href:R(function(){return location.href.slice(0,90)}),
  pn:R(function(){return Math.round(performance.now())}),
  vis:R(function(){return document.visibilityState}),
  focus:R(function(){return document.hasFocus()}),
  ck_on:R(function(){return String(navigator.cookieEnabled)}),
  wd:R(function(){return String(navigator.webdriver)}),
  chl:R(function(){return window._cf_chl_opt?Object.keys(window._cf_chl_opt).length:-1}),
  ctype:R(function(){return (window._cf_chl_opt&&_cf_chl_opt.cType)||''}),
  ck:R(function(){return document.cookie.split(';').map(function(s){return s.split('=')[0].trim()}).filter(Boolean).slice(0,14).join(',')}),
  ts_api:R(function(){return window.turnstile?Object.keys(window.turnstile).slice(0,6).join(','):'NONE'}),
  ts_cb:R(function(){return Object.keys(window).filter(function(k){return /^_[0-9a-f]{16,}$/.test(k)}).slice(0,3).join(',')}),
  ifr_n:ifr.length,
  ifr:ifr.join(' | '),
  scr:q('script').length,
  resp_n:ri.length,
  resp_len:ri.length?String((ri[0].value||'').length):'-',
  res_n:rs.length,
  chal_n:ch.length,
  chal:ch.slice(0,7).map(function(e){return e.name.replace(/^https?:\/\//,'').split('/').slice(-2).join('/').slice(0,38)+'@'+Math.round(e.responseEnd)}).join(' | '),
  all:rs.slice(-6).map(function(e){return e.name.replace(/^https?:\/\//,'').split('/')[0].slice(0,26)+':'+(e.transferSize>0?'Y':'n0')}).join(' '),
  blen:R(function(){return document.body?document.body.innerHTML.length:0}),
  text:R(function(){return (document.body?document.body.innerText:'').replace(/\s+/g,' ').slice(0,180)})
 };
 return JSON.stringify(o);
})()
"""



def _install_K(spf, core, fps, tps182, auto=False):
    """撞 CF 挑战页时原地等它自过，而不是 0.3 秒就弹回 fetch 重开。
    真函数实测出来的出厂行为（probe_read1207.py，真常量真 Lane.read，假页面剧本）：
      · 一直挑战页   → 导航 1 次、轮询 1 次、**0.3s** 就返回 CF挑战页
      · 一直黑名单页 → 同样 0.3s 返回
      · 一直空壳     → 导航 3 次、烧 36.9s 才返回
      · 空壳后长成真页 → 导航 2 次、19.2s 拿到列表页
    ⇒ 1207 从来没有给 CF 挑战自过的机会（历史自过区间 10–18s，FPS 线量到 56–165s），
      一次挑战 = 一次重开浏览器 + 一条新出口从头出题。这条刀就是把「等」补在正确的页族上：
      只有 CF挑战页 等，限流/黑名单/断连 立刻照旧返回（那三类多久都过不去）。
    挂载只包 Lane.read 一层：出厂 read 跑完，页族=CF挑战页 才进原地轮询，绝不重导航。

    POLL=c（便宜轮询）是为「姿势」这一问准备的：11-26 踩过「一秒几百次取整页正文，
    跟挑战页自己的 JS 抢同一条 CDP 通道」的坑。出厂每次轮询都取整页 outerHTML（挑战页 ~100KB），
    便宜姿势只取「标题+URL+有没有 _cf_chl_opt」几十字节，等过去了再取一次整页交给出厂 fam_of 定案。"""
    G = spf.__dict__                               # fam_of/asyncio/time 都在 engine_spf 的模块命名空间
    asyncio_, time_, fam_of = G["asyncio"], G["time"], G["fam_of"]
    orig_read = _anchor(spf, "read")
    orig_fetch = _cur(spf, "fetch")
    cheap = POLL == "c"
    JS = ("document.title+'\\u0001'+location.href+'\\u0001'+(window._cf_chl_opt?1:0)"
          "+'\\u0001'+(document.body?document.body.innerHTML.length:0)")

    st = STATS["K"] = {"chal_ret": 0, "settle_pass": 0, "settle_timeout": 0, "settle_secs": 0.0,
                       "budget_used": 0, "budget_off": 0, "poll_cheap": 0, "poll_full": 0,
                       "cheap_said_gone": 0, "confirm_still_chal": 0, "eval_err": 0,
                       "auto_rows": 0, "auto_err": 0, "snaps": 0}
    AUTO_ON = bool(auto or AUTOPSY)
    _ci = [0]

    async def _state(self):
        """返回 (还像挑战页吗, 整页正文或 '')"""
        if cheap:
            st["poll_cheap"] += 1
            try:
                s = str(await asyncio_.wait_for(self.tab.evaluate(JS), timeout=3) or "")
            except Exception:
                st["eval_err"] += 1
                return True, ""
            p = s.split("\u0001")
            if len(p) < 4:
                return True, ""
            title, _href, flag, _blen = p[0].lower(), p[1], p[2], p[3]
            if flag == "1" or any(w in title for w in CHAL_WORDS):
                return True, ""
            st["cheap_said_gone"] += 1
            try:                                  # 便宜层说过了，取整页交给出厂 fam_of 定案
                body = str(await asyncio_.wait_for(fps._content(self.tab), timeout=4) or "")
            except Exception:
                return True, ""
            fam, _m = fam_of(body)
            if fam == "CF挑战页":
                st["confirm_still_chal"] += 1
                return True, ""
            return False, body
        st["poll_full"] += 1
        try:
            body = str(await asyncio_.wait_for(fps._content(self.tab), timeout=4) or "")
        except Exception:
            body = ""
        fam, _m = fam_of(body)
        return fam == "CF挑战页", body

    def _wlog(self, kind, secs, tag):
        if not AUTOPSY:
            return
        try:
            with open(AUTOPSY, "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": round(time_.time(), 1), "lane": getattr(self, "idx", -1),
                                     "kind": kind, "wait_s": round(secs, 1), "tag": tag},
                                    ensure_ascii=False) + "\n")
        except Exception:
            st["auto_err"] += 1

    async def _sample(self, kind, secs, tag):
        if not AUTOPSY:
            return
        try:
            raw = await asyncio_.wait_for(self.tab.evaluate(JS_AUTO), timeout=5)
            state = json.loads(raw) if isinstance(raw, str) else {"raw": str(raw)[:400]}
        except Exception as ex:
            st["auto_err"] += 1
            state = {"err": "%s:%s" % (type(ex).__name__, str(ex)[:80])}
        state["net"] = _net_rows(self)
        try:
            with open(AUTOPSY, "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": round(time_.time(), 1), "lane": getattr(self, "idx", -1),
                                     "kind": kind, "wait_s": round(secs, 1), "tag": tag,
                                     "addr": str(getattr(self, "addr", "") or "")[:10],
                                     "state": state}, ensure_ascii=False) + "\n")
            st["auto_rows"] += 1
        except Exception:
            st["auto_err"] += 1

    async def _snap(self):
        """整页原件只存前 NSNAP 份，供离线看这是 CF 的哪一种题（托管 interstitial / Turnstile / 拒绝页）。"""
        if not AUTOPSY or _snap_done[0] >= NSNAP:
            return
        _snap_done[0] += 1
        try:
            body = str(await asyncio_.wait_for(fps._content(self.tab), timeout=6) or "")
            with open(AUTOPSY.replace(".jsonl", "_raw%d.html" % _snap_done[0]), "w", encoding="utf-8") as f:
                f.write(body)
            st["snaps"] += 1
        except Exception:
            st["auto_err"] += 1

    async def read_k(self, url, kind):
        family, body = await orig_read(self, url, kind)
        if family != "CF挑战页":
            return family, body
        st["chal_ret"] += 1
        if getattr(self, "_settle_left", 0) <= 0:
            st["budget_off"] += 1
            return family, body
        self._settle_left -= 1
        st["budget_used"] += 1
        t0 = time_.time()
        polls = 0
        if AUTO_ON:
            _ci[0] = 0
            await _snap(self)
            _wlog(self, kind, 0.0, "start")
            await _sample(self, kind, 0.0, "start")
        while time_.time() - t0 < SETTLE_S:
            await asyncio_.sleep(1.0)
            polls += 1
            if AUTO_ON:
                el = time_.time() - t0
                while _ci[0] < len(CHECKS) and el >= CHECKS[_ci[0]]:
                    await _sample(self, kind, el, "chk%g" % CHECKS[_ci[0]])
                    _ci[0] += 1
            still, new_body = await _state(self)
            if still:
                continue
            secs = round(time_.time() - t0, 1)
            fam_new, body_final = fam_of(new_body) if new_body else ("CF挑战页", new_body)
            if fam_new == "CF挑战页":
                continue
            st["settle_pass"] += 1
            st["settle_secs"] += secs
            CURVE.append([getattr(self, "idx", -1), kind, secs, polls, fam_new])
            if AUTO_ON:
                _ci[0] = len(CHECKS)
                _wlog(self, kind, secs, "pass")
                await _sample(self, kind, secs, "pass")
            self.log("挑战页原地等 %.1fs 自过（轮询%d次，没重开浏览器、没换出口）→ %s" % (secs, polls, fam_new))
            return fam_new, body_final
        secs = round(time_.time() - t0, 1)
        st["settle_timeout"] += 1
        st["settle_secs"] += secs
        CURVE.append([getattr(self, "idx", -1), kind, secs, polls, "不过"])
        if AUTO_ON:
            _wlog(self, kind, secs, "timeout")
            await _sample(self, kind, secs, "timeout")
        self.log("挑战页原地等满 %.0fs 没过去（轮询%d次），交回上层换出口" % (SETTLE_S, polls))
        return "CF挑战页", body

    async def fetch_k(self, url, kind):
        self._settle_left = SETTLE_PER_ADDR
        try:
            return await orig_fetch(self, url, kind)
        finally:
            self._settle_left = 0

    spf.Lane.read = read_k
    spf.Lane.fetch = fetch_k
    proof = [{"刀": "K 撞CF挑战页原地等自过（%.0fs/条址×%d次，轮询=%s）"
              % (SETTLE_S, SETTLE_PER_ADDR, "便宜(只问标题/标记)" if cheap else "整页(出厂姿势)"),
              "挂载": "engine_spf.Lane.read + Lane.fetch", "曲线": CURVE},
             {"计数器": st}]
    if AUTO_ON:
        orig_nr = _anchor(spf, "_nav_race")

        async def nr_a(self, target):
            """导航前打开 Network 域并挂响应回调，才拿得到验证接口的状态码（控制台只有码没有URL）。
            按 tab 对象判重挂：重开浏览器后 self.tab 是新对象，只按开关位判会漏挂。"""
            if getattr(self, "_net_tab", None) is not self.tab:
                self._net_tab = self.tab
                lst = self._netlist = []
                try:
                    from nodriver import cdp

                    await self.tab.send(cdp.network.enable(
                        max_total_buffer_size=30000000, max_resource_buffer_size=8000000))
                    self.tab.add_handler(cdp.network.ResponseReceived, _net_cb(lst))
                    st["net_on"] += 1
                except Exception:
                    st["net_en_fail"] += 1
            return await orig_nr(self, target)

        spf.Lane._nav_race = nr_a
        st["net_on"] = st["net_en_fail"] = 0
        proof.insert(0, {"刀": "A 解剖：定点记录挑战页内部状态 + 验证接口响应码，落盘 %s" % AUTOPSY,
                         "挂载": "Lane.read(等) + Lane._nav_race(Network.enable)",
                         "定点秒": CHECKS, "整页原件": NSNAP})
    return proof


# ────────────────────────────── 刀 S ──────────────────────────────
LAND_S = float(os.environ.get("LAND_S", "30"))        # 挑战标记消失后再等落地的秒数
RENAV_AFTER = float(os.environ.get("RENAV", "8"))     # 等几秒还没落地就在同一个 tab 重导航一次
# 每页等待预算烧光后的尾巴：1=弃这一页（不再秒切换、不再烧剩余尝试），0=老行为（秒切换重开）
SDEAD = os.environ.get("SDEAD", "1") != "0"


def _install_S(spf, core, fps, tps182):
    """自过之后要在原地「落地」，而不是看到标记消失就返回 other。

    12-05 解剖实测（ab/autopsy_093641.jsonl，真站真出口）：
      CF 管理式挑战在同一个浏览器里自己过去了 —— 15.8s / 42.6s / 89.7s 三次，
      全程没重开浏览器、没换出口；页面内部顺序是
        t=0  cType=managed、6KB、window.turnstile 还不存在
        t=4  turnstile/v0/api.js 到位（ts_api 有键），验证资源 2 条
        t=8  隐藏 input[name=cf-turnstile-response] 已建，value 长度 0
        t=16 组件被摘掉（resp_n 回 0）、验证资源 5 条 → 标记消失，页面开始自动跳转
      刀 K 在这个瞬间取到的整页正文 0KB、evaluate 连 DOM 都拿不到，
      fam_of 判成 other ⇒ 出厂 fetch 把 other 当 TRANSIENT ⇒ 重开浏览器换出口
      ⇒ 前面等的 16/43/90 秒全部白等（A 臂实测 0 人入库，12 次配额烧光）。

    刀 S 改的就是这一口气：标记消失后继续在同一个 tab 里读，读到真页族才算过；
    若一直空壳/other 就在原地重新导航一次（同一个浏览器、同一个出口，票已经拿到了），
    绝不在这一步调用 close/reopen。

    12-06 冒烟追加白页等待：断连/证书页（1207 老路 0.3s 就重开浏览器换 sid 秒切）
    同样原地等，每 RENAV_AFTER 秒在同一个 tab 重读一次；恢复出真页就落地，
    中途变挑战页交回挑战等待，等满交回上层换出口（SDEAD=0）或弃页（SDEAD=1）。"""
    G = spf.__dict__
    asyncio_, time_, fam_of = G["asyncio"], G["time"], G["fam_of"]
    orig_read = _anchor(spf, "read")
    orig_fetch = _cur(spf, "fetch")
    TRANS = ("空壳", "other")
    st = STATS["S"] = {"chal_ret": 0, "gone": 0, "settle_timeout": 0, "landed": 0,
                       "land_timeout": 0, "renav": 0, "renav_landed": 0, "back_chal": 0,
                       "budget_off": 0, "page_dead": 0, "eval_err": 0,
                       "dead_renav": 0, "dead_recover": 0, "dead_timeout": 0, "dead_to_chal": 0,
                       "wait_secs": 0.0, "land_secs": 0.0}

    async def _full(self):
        try:
            return str(await asyncio_.wait_for(fps._content(self.tab), timeout=4) or "")
        except Exception:
            st["eval_err"] += 1
            return ""

    async def _wait_dead(self, url, kind):
        """白页（断连/证书页，1207 老路 0.3s 就重开浏览器换 sid）原地等恢复：
        每 RENAV_AFTER 秒在同一个 tab 重读一次（不 close、不换 sid），
        变好（出真页族）就落地返回；中途变挑战页交回挑战等待；等满交回上层换出口。"""
        t0 = time_.time()
        last = -RENAV_AFTER
        while time_.time() - t0 < SETTLE_S:
            el = time_.time() - t0
            if el - last >= RENAV_AFTER:
                last = el
                st["dead_renav"] += 1
                f2, b2 = await orig_read(self, url, kind)
                if f2 == "CF挑战页":
                    st["dead_to_chal"] += 1
                    self.log("白页原地重导航 %d 次后转成挑战页，交回挑战等待" % st["dead_renav"])
                    return f2, b2
                if f2 not in ("断连/证书页", "空壳", "other"):
                    st["dead_recover"] += 1
                    st["wait_secs"] += time_.time() - t0
                    CURVE.append([getattr(self, "idx", -1), kind, round(time_.time() - t0, 1),
                                  f2 + "(白页恢复)"])
                    self.log("白页原地重导航 %d 次后恢复落进 %s（没重开浏览器、没换出口）"
                             % (st["dead_renav"], f2))
                    return f2, b2
            await asyncio_.sleep(1.0)
        st["dead_timeout"] += 1
        st["wait_secs"] += SETTLE_S
        CURVE.append([getattr(self, "idx", -1), kind, round(SETTLE_S, 1), "白页没恢复"])
        self.log("白页原地重导航等满 %.0fs 没恢复（重导航%d次），交回上层换出口"
                 % (SETTLE_S, st["dead_renav"]))
        return "断连/证书页", await _full(self)

    async def read_s(self, url, kind):
        fam, body = await orig_read(self, url, kind)
        if fam in ("CF挑战页", "断连/证书页"):
            if getattr(self, "_s_left", 0) <= 0:
                if SDEAD:
                    # 预算（每页 SETTLE_PER_ADDR 次等待）烧光 = 这页连续多次等满都没自过。
                    # 弃页：返回期望页族+空体，工厂 fetch 立即收工，不 close、不换口、不再烧尝试。
                    st["page_dead"] += 1
                    self.log("这一页已原地等满 %d×%.0fs 都没过，弃页不重开（不秒切换、不烧剩余尝试）"
                             % (SETTLE_PER_ADDR, SETTLE_S))
                    return ("地址列表页" if kind == "listing" else "真档案页"), ""
                st["budget_off"] += 1
                return fam, body
            self._s_left -= 1
            if fam == "断连/证书页":
                fam, body = await _wait_dead(self, url, kind)
        if fam != "CF挑战页":
            return fam, body
        st["chal_ret"] += 1
        t0 = time_.time()
        gone_at = None
        while time_.time() - t0 < SETTLE_S:
            await asyncio_.sleep(1.0)
            b = await _full(self)
            if not b:
                continue
            if fam_of(b)[0] == "CF挑战页":
                continue
            gone_at = time_.time() - t0
            st["gone"] += 1
            body = b
            break
        if gone_at is None:
            st["settle_timeout"] += 1
            st["wait_secs"] += SETTLE_S
            CURVE.append([getattr(self, "idx", -1), kind, round(SETTLE_S, 1), "没标记消失"])
            self.log("挑战页原地等满 %.0fs 标记没消失，交回上层换出口" % SETTLE_S)
            return "CF挑战页", body
        st["wait_secs"] += gone_at
        t1 = time_.time()
        renaved = False
        while time_.time() - t1 < LAND_S:
            b = await _full(self)
            f = fam_of(b)[0] if b else "空壳"
            if f == "CF挑战页":
                st["back_chal"] += 1
                CURVE.append([getattr(self, "idx", -1), kind, round(gone_at, 1), "又回到挑战页"])
                self.log("等过 %.0fs 后页面又回到挑战页" % gone_at)
                return f, b
            if f not in TRANS:
                secs = gone_at + (time_.time() - t1)
                st["landed"] += 1
                st["land_secs"] += time_.time() - t1
                CURVE.append([getattr(self, "idx", -1), kind, round(secs, 1), f])
                self.log("挑战页原地等 %.1fs 标记消失、%.1fs 落进 %s（同一个浏览器同一个出口）"
                         % (gone_at, time_.time() - t1, f))
                return f, b
            if not renaved and time_.time() - t1 >= RENAV_AFTER:
                renaved = True
                st["renav"] += 1
                f2, b2 = await orig_read(self, url, kind)     # 原地重导航，不 close、不换 sid
                if f2 == "CF挑战页":
                    st["back_chal"] += 1
                    return f2, b2
                if f2 not in TRANS:
                    st["renav_landed"] += 1
                    st["landed"] += 1
                    st["land_secs"] += time_.time() - t1
                    CURVE.append([getattr(self, "idx", -1), kind, round(gone_at, 1), f2 + "(重导航落地)"])
                    self.log("标记消失后原地重导航一次落进 %s（没重开浏览器）" % f2)
                    return f2, b2
            await asyncio_.sleep(1.0)
        st["land_timeout"] += 1
        CURVE.append([getattr(self, "idx", -1), kind, round(gone_at, 1), "标记消失但落不了地"])
        self.log("挑战页 %.1fs 后标记消失，但 %.0fs 没落成真页（重导航%d次）"
                 % (gone_at, LAND_S, 1 if renaved else 0))
        return "other", body

    async def fetch_s(self, url, kind):
        self._s_left = SETTLE_PER_ADDR
        try:
            return await orig_fetch(self, url, kind)
        finally:
            self._s_left = 0

    spf.Lane.read = read_s
    spf.Lane.fetch = fetch_s
    return [{"刀": "S 挑战页自过后原地落地＋白页(断连/证书页)原地重导航等恢复"
             "（等%.0fs/页×%d，落地窗%.0fs，%.0fs不落地/白页不恢复就原地重导航，预算烧光=%s）"
             % (SETTLE_S, SETTLE_PER_ADDR, LAND_S, RENAV_AFTER, "弃页" if SDEAD else "老秒切换"),
             "挂载": "engine_spf.Lane.read + Lane.fetch（read 走真 fam_of，不重开浏览器）",
             "曲线": CURVE},
            {"计数器": st}]


def _install_N(spf, core, fps, tps182):
    """出厂对照臂：一个方法都不换，只自证「read/fetch/close 还是出厂那两个」。
    和刀臂走同一个装载路径（arm P），两臂唯一的差别就是刀本身。"""
    st = STATS["N"] = {"chal_ret": 0}
    same = all(getattr(spf.Lane, n) is _anchor(spf, n) for n in ("read", "fetch", "close"))
    return [{"刀": "N 出厂对照（什么都不改）", "挂载": "无",
             "自证": "PASS Lane.read/fetch/close 仍是出厂对象" if same else "FAIL 装载前已被改过"}]


# ────────────────────────────── 刀 R ──────────────────────────────
def _install_R(spf, core, fps, tps182):
    """跑完 0 人（done）也标失败：只包 engine_spf._finish_address 一层。
    出厂 process_address 收尾：只要 asyncio.run 没抛异常 ok=True → status='done'，
    与人数无关 —— 0 人也完成，done 之后不会再被调度器捞，数据就漏了。
    这刀把「done 且 0 人」改成 failed，进 UI 的「重试失败」队列（一键回 pending 再跑）。"""
    orig = spf.__dict__.setdefault("_KNIFE_PRISTINE_finish", spf._finish_address)
    st = STATS["R"] = {"zero_to_failed": 0, "kept": 0, "err": 0}

    def wrap(address, status, records, traffic_kb, error, updated_at):
        people, phones = orig(address, status, records, traffic_kb, error, updated_at)
        try:
            if status == "done" and people == 0:
                con = spf.connect()
                con.execute("UPDATE addresses SET status='failed', error=? WHERE address=?",
                            ("0人（跑完没报错但没采到人）" if not error else str(error)[:280], address))
                con.commit()
                con.close()
                st["zero_to_failed"] += 1
            else:
                st["kept"] += 1
        except Exception:
            st["err"] += 1
        return people, phones

    spf._finish_address = wrap
    return [{"刀": "R 跑完0人标失败可重试（不进完成）", "挂载": "engine_spf._finish_address"},
            {"计数器": st}]


# ────────────────────────────── 刀 U（美国时区 + WebRTC 闸 + 视口随机） ──────────────────────────────
# 三条改动分别落在不同层，原因是「会不会污染别的实例」：
#   · WebRTC 闸 = 常量 → 一次性追加进 fps.BROWSER_ARGS（全局，逐实例追加会把列表越滚越长）；
#   · 时区/视口 = 每实例不同 → 包 fps._open_browser，在它返回 (browser, tab) 之后、
#     任何 tab.get() 之前对本实例的 tab 发 CDP（SPF 全链路不开新 tab，一包就全覆盖）。
U_TZ = [x.strip() for x in (os.environ.get("TZPOOL") or
        "America/Chicago,America/New_York,America/Denver,America/Los_Angeles").split(",") if x.strip()]
U_SIZES = []
for _s in (os.environ.get("SIZEPOOL") or
           "1920x1080,1536x864,1440x900,1366x768,1600x900").split(","):
    _m = _re_mod.match(r"(\d+)\s*[xX*]\s*(\d+)", _s.strip())
    if _m:
        U_SIZES.append((int(_m.group(1)), int(_m.group(2))))
U_WEBRTC = "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"


def _u_tab(out):
    """从 _open_browser 的返回值（出厂是 (browser, tab)）里认出 tab：只认同时有 send/evaluate 的那个。"""
    for o in (out if isinstance(out, (tuple, list)) else [out]):
        if hasattr(o, "send") and hasattr(o, "evaluate"):
            return o
    return None


async def _u_eval(tab, expr):
    v = await tab.evaluate(expr, await_promise=False)
    return getattr(v, "value", v)      # nodriver 有时给回 RemoteObject 而不是值


def _install_U(spf, core, fps, tps182):
    st = STATS["U"] = {"开实例": 0, "时区读数": {}, "偏移读数": {}, "视口读数": {}, "语言读数": {},
                       "时区生效": 0, "时区未变": 0, "webrtc入参": 0, "err": 0, "last_err": ""}
    if not U_TZ or not U_SIZES:
        return [{"刀": "U 时区+WebRTC+视口随机", "自证": "FAIL 池子空 TZ=%r SIZE=%r" % (U_TZ, U_SIZES)}]
    # 1) WebRTC 闸（全局常量）
    try:
        ba = fps.BROWSER_ARGS
        if not any(U_WEBRTC in str(a) for a in ba):
            ba.append(U_WEBRTC)
        st["webrtc入参"] = sum(1 for a in fps.BROWSER_ARGS if U_WEBRTC in str(a))
    except Exception as e:
        st["err"] += 1
        st["last_err"] = "webrtc:" + repr(e)[:110]

    orig = fps.__dict__.setdefault("_KNIFE_PRISTINE_open_browser", fps._open_browser)

    async def wrap(*args, **kw):
        out = await orig(*args, **kw)
        tab = _u_tab(out)
        if tab is None:
            st["err"] += 1
            st["last_err"] = "认不出tab:" + type(out).__name__
            return out
        tz = random.choice(U_TZ)
        w, h = random.choice(U_SIZES)
        try:
            from nodriver import cdp
            await tab.send(cdp.emulation.set_timezone_override(tz))
            await tab.send(cdp.emulation.set_locale_override("en-US"))
            try:    # 只改宽高：先读回当前坐标，绝不把隐藏中的窗挪回屏内
                _wid, b = await tab.get_window()
                left = getattr(b, "left", None)
                top = getattr(b, "top", None)
                if left is None or top is None:
                    left = top = -32000
                await tab.set_window_state(int(left), int(top), w, h, "normal")
            except Exception as e:
                st["err"] += 1
                st["last_err"] = "win:" + repr(e)[:110]
            await asyncio.sleep(0.15)
            got = str(await _u_eval(tab, "Intl.DateTimeFormat().resolvedOptions().timeZone"))
            off = str(await _u_eval(tab, "new Date().getTimezoneOffset()"))
            lang = str(await _u_eval(tab, "navigator.language"))
            vp = str(await _u_eval(tab, "innerWidth + 'x' + innerHeight"))
            st["开实例"] += 1
            for key, val in (("时区读数", got), ("偏移读数", off), ("视口读数", vp), ("语言读数", lang)):
                st[key][val] = st[key].get(val, 0) + 1
            st["时区生效" if got == tz else "时区未变"] += 1
        except Exception as e:
            st["err"] += 1
            st["last_err"] = "apply:" + repr(e)[:110]
        return out

    fps._open_browser = wrap
    same = orig is fps.__dict__.get("_KNIFE_PRISTINE_open_browser")
    return [{"刀": "U 美国时区随机(%d个)+WebRTC闸+视口随机(%d档)" % (len(U_TZ), len(U_SIZES)),
             "挂载": "engine_fps._open_browser / engine_fps.BROWSER_ARGS",
             "自证": "PASS 包的是出厂那个" if same else "FAIL 出厂锚点被换过",
             "池子": {"tz": U_TZ, "size": ["%dx%d" % s for s in U_SIZES], "webrtc": st["webrtc入参"] == 1}},
            {"计数器": st}]


# ────────────────────────────── 刀 W（跨地址粘会话：同一浏览器 + 同一 sid 连打 K 条地址） ──────────────────────────────
# 外部取证（2026-08/09 开放代理基准台，靶=Google SERP，三天复现；形状可信、绝对值不带走）：
#   冷会话直打查询页 20.0%(33/165)，先走 7 页普通导航 84.4%(152/180)，合并 z=12.0；
#   已经放行过的会话上，后续请求 108/109 通过（按位置 36/37、36/36、36/36）。
#   ⇒ 受保护站的账更像「每个身份一次入场费」，不是「每次过路费」；短会话把入场费反复付。
# 1207 出厂每条地址一个新浏览器一个新 sid = 每条地址重付一次入场费。本刀把会话留住。
# 注意：close 出厂会把 relay 的累计字节 += 进 lane.traffic_bytes 再 stop，本刀留住会话时
#       不触发这段，所以一个会话的流量全记在它最后一条地址上——车道内总量不变，逐址拆分偏斜。
W_K = max(1, int(os.environ.get("STICKY_K") or "4"))
W_DISCARD = set(x.strip() for x in (os.environ.get("W_DISCARD") or
                "限流页,黑名单页(CF拒绝),断连/证书页").split(",") if x.strip())
W_MAX_AGE = float(os.environ.get("STICKY_MAX_AGE") or "600")
W_MAX_POOL = max(1, int(os.environ.get("STICKY_MAX_POOL") or "8"))   # 池子上限：键认错人也不许攒出一堆没关的窗   # 住宅代理粘性窗口实测 10~15 分钟，别抱着过期出口


def _install_W(spf, core, fps, tps182):
    orig_close = _anchor(spf, "close")
    orig_open = _anchor(spf, "_open_once")
    orig_read = _cur(spf, "read")
    POOL = STATS["W_POOL"] = {}
    st = STATS["W"] = {
        "真开": 0, "留会话": 0, "复用": 0, "复用死窗": 0, "会话用尽": 0,
        "弃于坏页": 0, "弃于超龄": 0, "中途弃会话": 0, "池内在飞": 0, "池满拒留": 0,
        "摘池收窗": 0, "收窗失败": 0,
        "请求force": 0, "force有池摘掉": 0, "摘_force": 0, "摘_超龄": 0, "摘_键错": 0, "摘_覆盖": 0, "摘_死窗": 0,
        "复用秒": 0.0, "每会话址数": [], "键": {}, "err": 0, "last_err": "",
    }

    def _k(self):
        # 出厂 idx 不能当键：列表道写死 -1、个人页是循环下标（已反汇编确认）。
        # 真车道身份只有 opt["worker_id"]——主界面用的是 _take_lane() 的槽位号，从 0 起，
        # 所以这里绝不能写 `or`：0 号槽一 falsy 就退成 id(opt)，那条道每条地址都是新键，永远不粘。
        wid = getattr(self, "worker_id", None)
        return wid if wid is not None and wid != "" else id(self.opt)

    def _keyhit(self, key, what):
        d = st["键"].setdefault(str(key), {"真开": 0, "复用": 0})
        d[what] += 1

    def _full(used):
        return used + 1 >= W_K

    def _sync():
        st["池内在飞"] = len(POOL)

    def _bytes(self):
        try:
            return int(getattr(self.relay, "bytes_transferred", 0) or 0)
        except Exception:
            return 0

    async def _real_close(self, base=0):
        """真关：只让出厂把「上次结帐之后」的增量算进本条地址，免得整会话流量重复记到末条上。
        中继的累计字节是全局口径，取完增量要原样还回去，别把它当成一次性计数器改了。"""
        r = self.relay
        cur = _bytes(self)
        if r is not None:
            try:
                r.bytes_transferred = max(0, cur - int(base or 0))
            except Exception:
                r = None
        self._w_wm = 0
        try:
            return await orig_close(self)
        finally:
            if r is not None:
                try:
                    r.bytes_transferred = cur
                except Exception:
                    pass

    async def _real_open(self, force):
        """里层出厂 _open_once 开头会先 close 手上那台，那次结帐必须按旧水位算，
        所以水位只能等真开完再清零——提前清就等于把上一台浏览器的流量重记一遍。"""
        if force:
            self._w_killing = True        # 让里层 orig_open 开头那次 close 别把会话又存回去
        try:
            return await orig_open(self, force)
        finally:
            self._w_killing = False
            self._w_wm = 0

    async def _retire(self, e, why="摘_覆盖"):
        """把一台不在自己手上的窗借到本车道上交给出厂收尾真关——摘池不收窗就是孤儿 Chrome。"""
        if e is None or e.get("browser") is None or e["browser"] is self.browser:
            return
        st["摘池收窗"] += 1
        if why in st:
            st[why] += 1
        keep = (self.browser, self.tab, self.relay, self.sid, self.ip, self.location,
                self.upstream, getattr(self, "_w_wm", 0))
        self.browser, self.tab, self.relay = e["browser"], e["tab"], e["relay"]
        self.sid, self.ip, self.location = e.get("sid"), e.get("ip"), e.get("location")
        self.upstream = e.get("upstream")
        try:
            await _real_close(self, int(e.get("wm", 0) or 0))
        except Exception as ex:
            st["收窗失败"] += 1
            st["last_err"] = ("收窗 " + (str(ex) or type(ex).__name__))[:70]
        finally:
            (self.browser, self.tab, self.relay, self.sid, self.ip,
             self.location, self.upstream, self._w_wm) = keep
            _sync()

    async def _take(self, why="摘_覆盖"):
        e = POOL.pop(_k(self), None)
        _sync()
        await _retire(self, e, why)

    async def read_w(self, url, kind):
        out = await orig_read(self, url, kind)
        try:
            if isinstance(out, (tuple, list)) and out:
                self._w_fam = str(out[0] or "")
        except Exception:
            pass
        return out

    def _pid_of(b):
        try:
            pid = getattr(b, "_process_pid", None) or getattr(getattr(b, "process", None), "pid", None)
            return int(pid) if pid else None
        except Exception:
            return None

    async def close_w(self):
        alive = self.browser is not None and self.tab is not None
        used = int(getattr(self, "_w_used", 0) or 0)
        bad = str(getattr(self, "_w_fam", "") or "") in W_DISCARD
        if getattr(self, "_w_killing", False):      # 地址途中主动炸窗重开（撞题/撞限流），会话到此为止
            st["中途弃会话"] += 1
            await _take(self)
            self._w_killing = False               # 窗口留给出厂收尾真关，先置空就等于漏个孤儿 Chrome
            return await _real_close(self, int(getattr(self, "_w_wm", 0) or 0))
        if not alive:
            await _take(self)
            return await _real_close(self, int(getattr(self, "_w_wm", 0) or 0))
        if bad:
            st["弃于坏页"] += 1
            await _take(self)
            return await _real_close(self, int(getattr(self, "_w_wm", 0) or 0))
        if len(POOL) >= W_MAX_POOL and _k(self) not in POOL:
            st["池满拒留"] += 1                  # 键认错人时的兜底：宁可多关一次，不许漏窗
            return await _real_close(self, int(getattr(self, "_w_wm", 0) or 0))
        if _full(used):
            st["会话用尽"] += 1
            st["每会话址数"].append(used + 1)
            await _take(self)
            return await _real_close(self, int(getattr(self, "_w_wm", 0) or 0))
        await _take(self)                             # 同键已有别的窗（列表道/个人页交错）→ 先收掉再存新的
        # 留会话跳过了出厂收尾，这一段中继字节得自己结到本条地址上，否则整会话流量会堆到末条甚至全丢
        try:
            self.traffic_bytes += max(0, _bytes(self) - int(getattr(self, "_w_wm", 0) or 0))
        except Exception:
            st["err"] += 1
        POOL[_k(self)] = {"browser": self.browser, "tab": self.tab, "relay": self.relay,
                          "pid": _pid_of(self.browser), "wm": _bytes(self),
                          "sid": self.sid, "ip": self.ip, "location": self.location,
                          "upstream": self.upstream, "opt": self.opt, "used": used,
                          "t": time.time(), "wid": _k(self)}
        st["留会话"] += 1
        _sync()
        self.browser = self.tab = None          # 别让本条地址的 lane 对象再持有
        return None

    async def open_w(self, force=False):
        if force:
            st["请求force"] += 1
        e = POOL.pop(_k(self), None)          # 先认领再探测：探测要 await，两条 lane 不许同时瞄上同一台
        _sync()
        if e is not None and time.time() - float(e.get("t", 0)) > W_MAX_AGE:
            st["弃于超龄"] += 1
            await _retire(self, e, "摘_超龄")
            e = None
        if force and e is not None:           # 出厂每条地址常带 force=True（要换个新出口）：这台会话到此为止
            st["force有池摘掉"] += 1
            await _retire(self, e, "摘_force")
            e = None
        if e is not None and (e.get("wid") != _k(self) or _full(int(e.get("used", 0)))):
            await _retire(self, e, "摘_键错")  # 键认错人/次数已尽：宁可多关一次，不许漏窗
            e = None
        if e is None:
            self._w_used = 0
            st["真开"] += 1
            _keyhit(self, _k(self), "真开")
            return await _real_open(self, force)
        t0 = time.time()
        try:
            await e["tab"].get("about:blank")   # 活体探测，顺带把上一条地址的页面卸干净
            await e["tab"].evaluate("1+1", await_promise=False)
        except Exception as ex:
            st["复用死窗"] += 1
            st["last_err"] = (str(ex) or type(ex).__name__)[:70]
            await _retire(self, e, "摘_死窗")
            self._w_used = 0
            st["真开"] += 1
            _keyhit(self, _k(self), "真开")
            return await _real_open(self, True)
        self.browser, self.tab, self.relay = e["browser"], e["tab"], e["relay"]
        self.sid, self.ip, self.location = e["sid"], e["ip"], e["location"]
        self.upstream = e["upstream"]
        e["used"] = int(e["used"]) + 1
        self._w_used = e["used"]
        self._w_wm = int(e.get("wm", 0) or 0)      # 接上会话的流量水位，别把上一条地址的字节重算一遍
        cost = time.time() - t0
        st["复用"] += 1
        st["复用秒"] += cost
        _keyhit(self, _k(self), "复用")
        self.log("粘会话复用 第%d/%d条地址 同窗同sid 省下次开+探路 用时%.2fs" % (e["used"] + 1, W_K, cost))
        return None

    spf.Lane.read = read_w
    spf.Lane.close = close_w
    spf.Lane._open_once = open_w

    def _flush_at_exit():
        """进程要走了：池里没人认领的那几台浏览器直接杀树，别在他任务栏留图标。"""
        n = 0
        for e in list(POOL.values()):
            pid = e.get("pid") or _pid_of(e.get("browser"))
            try:
                if pid:
                    fps.kill_browser_tree(int(pid))
                    n += 1
                elif e.get("browser") is not None:
                    e["browser"].process.kill()
                    n += 1
            except Exception as ex:
                st["err"] += 1
                st["last_err"] = ("退出杀池 " + (str(ex) or type(ex).__name__))[:70]
        st["臂末杀池"] = n
        POOL.clear()
        st["池内在飞"] = 0

    import atexit
    atexit.register(_flush_at_exit)
    sizes = st["每会话址数"]
    return [
        {"刀": "W 跨地址粘会话（同浏览器+同sid 连打 %d 条地址，坏页即弃）" % W_K,
         "挂载": "engine_spf.Lane._open_once + Lane.close + Lane.read",
         "自证": "PASS 三处都换上了（出厂锚点在 _KNIFE_PRISTINE）"
                 if spf.Lane._open_once is open_w and spf.Lane.close is close_w and spf.Lane.read is read_w
                 else "FAIL 有一处没挂上",
         "弃页族": sorted(W_DISCARD)},
        {"计数器": st},
    ]


# ────────────────────────────── 刀 T（调度器死占位回收） ──────────────────────────────
GRACE_S = float(os.environ.get("GRACE_S", "60"))   # 认领后隔几秒才算死占位（盖住 submit→线程起步 的空档）
TDRILL = (os.environ.get("TDRILL") or "").strip() == "1"  # 台架：认领时故意制造一条卡死的 running，验刀真能捡回
RECYCLE_MAX = int(os.environ.get("RECYCLE_MAX", "2"))  # 同一条最多捡回重跑几次，再多就判失败，不许无限回锅
_T_LIVE = {}    # 地址 -> 此刻真的在 process_address 里跑着（计数，防同址重入）
_T_MINE = {}    # 地址 -> 本进程把它标成「运行中」的时刻（time.time）
_T_PRISTINE = {}  # 调度器类 -> {方法名: 出厂那个}（类的 __dict__ 是 mappingproxy，不能挂身上）
_T_TRIES = {}     # 地址 -> 被捡回过几次（超 RECYCLE_MAX 就判失败，不许无限回锅）
_T_GLS = [None]   # 调度器所在模块的 globals（出厂库连接 eng.connect 挂在那儿），挂载时记下


def _sched_cls():
    """找调度器类。install() 是 engine_spf 首次导入那一刻触发的，此时 app_tps 的类还没定义完
    （模块第 77 行就在挂刀，类在 660 行之后），所以必须延迟到第一次真派发时再找。"""
    import sys
    for m in list(sys.modules.values()):
        d = getattr(m, "__dict__", None)
        if not isinstance(d, dict):
            continue
        for v in list(d.values()):
            if (isinstance(v, type)
                    and all(callable(getattr(v, n, None))
                            for n in ("_claim_pending", "_release_pending", "_pull_size"))):
                return v
    return None


def _install_T(spf, core, fps, tps182, recycle_on=True):
    """修「库里还剩 N 条却提前停下」：只换两个方法对象，生产字节码一字不改。

    出厂链路（1207 字节码 app_tps.py）：
      · _claim_pending 只 SELECT status='pending'，再 UPDATE ... WHERE address=? 标 running；
      · _recover_running 注释写明「只在本轮还没派发任何东西时调用」，work() 也真的只在开头调一次；
      · 于是本轮里任何落库漏掉、行还挂在 running 的地址，之后永远捞不到：work() 第 857 行
        「queue 空才去认领」→ 认领回空 → 第 885 行 `not futures and not queue` 立刻 break，
        打「停下了（库里还剩 N 条待处理，却一条都没捞到 —— 这是异常，不是跑完）」。
      实测样本：10 条的库跑到第 9 条就报「还剩 1 条」，那 1 条挂在 running、results 里 0 行。

    为什么只包 _claim_pending 就够：出厂那个 break 之前，第 858 行必然先调一次
    _claim_pending —— 那就是唯一也是充分的插入点。回收判据不打折：
      · 真在跑的名单取自己包 engine_spf.process_address 的 address —— 权威、不用猜队列顺序；
      · work() 只在 queue 为空时才调 _claim_pending，所以「本进程认领过 + 没在跑 + 库里还挂
        running」的行必然已经没人管了，放回 pending 让本轮重新派发，不会重复跑；
      · 只碰本进程认领过的地址：别的轮次、别的核心留下的 running 行一条都不动。
    再包一层 _pending_left 当兜底：它只在第 886 行（也就是即将放弃那一刻）被调，
    就算还有别的路径漏了行，收尾统计也不会把「调度器自己弄丢的」混进来谎报。
    """
    st = STATS["T"] = {"claim": 0, "recycled": 0, "recycle_calls": 0, "giveup": 0, "hook": 0,
                       "hook_fail": 0, "err": 0, "live_max": 0, "mine_max": 0, "drilled": 0, "drill_err": "",
                       "grace_s": GRACE_S, "recycle_max": RECYCLE_MAX}

    def _sched_db(slf):
        """拿调度器自己那条库连接。出厂 _claim_pending 用的是调度器所在模块的模块级
        eng.connect()（字节码 LOAD_GLOBAL eng），所以挂载那一刻记下原方法的
        __globals__，回收时走同一条路。
        绝不能试 slf.connect —— 调度器是 QObject，QObject.connect 是信号槽，调它必抛
        TypeError（真 exe 首跑 err=529、一条都没捡回来，就是这么哑掉的）。"""
        gl = _T_GLS[0] if isinstance(_T_GLS[0], dict) else {}
        tried = []
        for name in ("eng", "engine_core", "core"):
            m = gl.get(name)
            f = getattr(m, "connect", None)
            if callable(f) and "PySide6" not in str(getattr(f, "__module__", "")):
                tried.append(f)
        if callable(getattr(spf, "connect", None)):      # 兜底：核心引擎自己那条连接（同一个库）
            tried.append(spf.connect)
        for f in tried:
            try:
                return f()
            except Exception:
                continue
        raise AttributeError("找不到调度器的库连接（globals 里没 eng.connect，引擎也没 connect）")

    def _recycle(self):
        """把「本进程认领过、没进真在跑名单、库里还挂着 running」的行放回 pending，返回条数。

        同一条捡回 RECYCLE_MAX 次还是没落状态，就直接判 failed：宁可它进 UI 的失败队列让人
        一键重跑，也不能让刀跟它死循环 —— 无限回锅 = 一条地址吃光整个库的流量。
        """
        if not recycle_on:
            return 0
        try:
            cut = time.time() - GRACE_S
            cand = [a for a, t0 in _T_MINE.items() if a not in _T_LIVE and t0 <= cut]
            if not cand:
                return 0
            st["recycle_calls"] += 1
            con = _sched_db(self)
            try:
                ph = ",".join("?" * len(cand))
                rows = [r[0] for r in con.execute(
                    "SELECT address FROM addresses WHERE status='running' AND address IN (%s)" % ph,
                    cand).fetchall()]
                for a in cand:                                 # 状态已落定的不用再盯
                    if a not in rows:
                        _T_MINE.pop(a, None)
                        _T_TRIES.pop(a, None)
                if rows:
                    now = time.strftime("%Y-%m-%d %H:%M:%S")
                    back, dead = [], []
                    for a in rows:
                        _T_TRIES[a] = _T_TRIES.get(a, 0) + 1
                        (back if _T_TRIES[a] <= RECYCLE_MAX else dead).append(a)
                    if back:
                        con.executemany(
                            "UPDATE addresses SET status='pending', updated_at=? "
                            "WHERE address=? AND status='running'",
                            [(now, a) for a in back])
                    if dead:
                        con.executemany(
                            "UPDATE addresses SET status='failed', error=?, updated_at=? "
                            "WHERE address=? AND status='running'",
                            [("占位没人跑：捡回重跑%d次仍没落状态（刀T判失败，可一键重试）" % RECYCLE_MAX,
                              now, a) for a in dead])
                        st["giveup"] += len(dead)
                        for a in dead:
                            _T_MINE.pop(a, None)
                    con.commit()
                    st["recycled"] += len(back)
                    for a in back:
                        _T_MINE.pop(a, None)
                    return len(rows)
                return 0
            finally:
                try:
                    con.close()
                except Exception:
                    pass
        except Exception as ex:
            st["err"] += 1
            st["last_err"] = "%s: %s" % (type(ex).__name__, str(ex)[:160])
            return 0

    def _hook_sched():
        if st["hook"]:
            return True
        cls = _sched_cls()
        if cls is None:
            st["hook_fail"] += 1
            return False
        box = _T_PRISTINE.setdefault(cls, {})
        if getattr(cls._claim_pending, "_is_T", False):
            return True                                    # 叠刀：已经挂过，不再包第二层
        box["_claim_pending"] = orig_claim = cls._claim_pending
        box["_pending_left"] = orig_left = cls._pending_left
        _T_GLS[0] = getattr(orig_claim, "__globals__", None) or \
            getattr(sys.modules.get(getattr(cls, "__module__", "")), "__dict__", None)

        def claim_t(self, n, _o=orig_claim):
            _recycle(self)
            got = list(_o(self, n) or [])
            st["claim"] += 1
            now = time.time()
            for a in got:
                _T_MINE[str(a)] = now
            if len(_T_MINE) > st["mine_max"]:
                st["mine_max"] = len(_T_MINE)
            if TDRILL and not st["drilled"] and got:
                # 台架专用，复刻事故现场：把一条已经落过状态的真靶翻成 running、时间戳拨旧，
                # 并记进本进程认领名单。它不在内存队列里、也不在跑，出厂的 _claim_pending 只认
                # pending —— 于是永远卡在 running，整轮跑完还会被算成「还剩 1 条待处理」。
                # 挂刀：下次认领前该被捡回 pending 重排跑完；不挂刀：整轮带着它提前收工。
                try:
                    cvs = _sched_db(self)
                    try:
                        row = cvs.execute("SELECT address FROM addresses WHERE status IN ('failed','done') "
                                          "ORDER BY id DESC LIMIT 1").fetchone()
                        if row:
                            v = str(row[0])
                            cvs.execute("UPDATE addresses SET status='running', updated_at=? "
                                        "WHERE address=?", (time.strftime(
                                            "%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 9999)), v))
                            cvs.commit()
                            _T_MINE[v] = time.time() - 9999
                            st["drilled"] = 1
                    finally:
                        try:
                            cvs.close()
                        except Exception:
                            pass
                except Exception as ex:
                    st["drill_err"] = "%s: %s" % (type(ex).__name__, str(ex)[:120])
            return got

        def left_t(self, *a, **kw):
            _recycle(self)
            return orig_left(self, *a, **kw)

        claim_t._is_T = True
        left_t._is_T = True
        cls._claim_pending = claim_t
        cls._pending_left = left_t
        st["hook"] = 1
        return True

    orig_pa = spf.__dict__.setdefault("_KNIFE_PRISTINE_PA", spf.process_address)

    def process_address_t(*a, **kw):
        address = str(a[0] if a else kw.get("address") or "")
        _T_LIVE[address] = _T_LIVE.get(address, 0) + 1
        if len(_T_LIVE) > st["live_max"]:
            st["live_max"] = len(_T_LIVE)
        _hook_sched()
        try:
            return orig_pa(*a, **kw)
        finally:
            if _T_LIVE.get(address, 0) <= 1:
                _T_LIVE.pop(address, None)
            else:
                _T_LIVE[address] -= 1

    spf.process_address = process_address_t
    _hook_sched()                                # 类已定义就当场挂上，还没定义等首次派发补挂
    same = getattr(spf, "process_address") is not orig_pa
    return [{"刀": "T 调度器死占位回收（认领前先捡回「挂着 running 又没人跑」的行，宽限 %.0fs，"
             "只认本进程认领过的）" % GRACE_S,
             "挂载": "engine_spf.process_address + <调度器类>._claim_pending/_pending_left"
                     "（首次派发时找类再挂；生产字节码一字未改）",
             "自证": "PASS 引擎与调度器两处都换上了" if (same and st["hook"]) else
                     "PARTIAL 引擎已挂、调度器类还没等到（首次派发后自动补挂）" if same else "FAIL 没挂上",
             "计数器": st}]


def install(spf, core, fps, tps182):
    proof = []
    for kn in KNIFE:                        # KNIFE 可叠：N / Z / G / K / ZGK
        if kn == "N":
            proof += _install_N(spf, core, fps, tps182)
        elif kn == "Z":
            proof += _install_Z(spf, core, fps, tps182)
        elif kn == "G":
            proof += _install_G(spf, core, fps, tps182)
        elif kn in ("K", "A"):
            proof += _install_K(spf, core, fps, tps182, auto=(kn == "A"))
        elif kn == "S":
            proof += _install_S(spf, core, fps, tps182)
        elif kn == "R":
            proof += _install_R(spf, core, fps, tps182)
        elif kn == "T":
            proof += _install_T(spf, core, fps, tps182)
        elif kn == "U":
            proof += _install_U(spf, core, fps, tps182)
        elif kn == "W":
            proof += _install_W(spf, core, fps, tps182)
    if TDRILL and "T" not in KNIFE:            # 对照臂：只制造卡死行，不回收
        proof += _install_T(spf, core, fps, tps182, recycle_on=False)
    if not proof:
        raise SystemExit("KNIFE 只认 N/Z/G/K/A/S/R/T/U/W 的组合（如 SR、SRTU），现在=%r" % KNIFE)
    return proof

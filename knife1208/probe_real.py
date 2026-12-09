# -*- coding: utf-8 -*-
"""真实浏览器探针（引擎姿势）：nodriver 有头离屏 Chrome，等 CF 挑战自过，按正文内容标记验收。
用法: python probe_real.py <usphonebook|thatsthem|whitepages|familytreenow>
只打印状态/计数/标题，不打印人名电话。"""
import asyncio
import io
import os
import re
import sqlite3
import sys
import time
import urllib.parse

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
RO2 = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
ADDR = "101 Cherokee Trl, Alvarado, TX 76009"
SCR = os.path.join(HERE, "ab")
SITE = sys.argv[1] if len(sys.argv) > 1 else "usphonebook"

sys.path.insert(0, os.path.join(HERE, "mod"))
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402
import engine_spf as spf  # noqa: E402
import engine_tps182 as tps182  # noqa: E402

for m in (core, fps, spf, tps182):
    m.DB_PATH = RO2

con = sqlite3.connect(RO2)
st = dict(con.execute("select key, value from settings"))
con.close()
TMPL = st.get("proxy", "") or ""
PW = st.get("proxy_pass", "") or ""

CHAL = re.compile(r"just a moment|attention required|cf-chl|checking your browser|_cf_chl_opt|incapsula|radware", re.I)


def scrub(s):
    s = str(s)
    if PW:
        s = s.replace(PW, "***")
    if TMPL:
        s = s.replace(TMPL, "***T***")
    return s


def counts(body_html, body_text):
    return {
        "字节": len(body_html),
        "人页链接": len(re.findall(r'href="[^"]*(?:person|people|profile|/p/|/name/|/find/)[^"]*"', body_html, re.I)),
        "电话形状": len(re.findall(r"\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}", body_html)),
        "paywall词": len(re.findall(r"premium|unlock full|subscribe|upgrade", body_html, re.I)),
        "挑战词": len(CHAL.findall(body_html)),
        "地址词": body_text.count("Cherokee"),
    }


async def wait_pass(tab, cap=200, every=10, marker="Cherokee"):
    """等到挑战自过并出现内容标记，或超时/死门。返回 (通过, 最后正文)。"""
    t0 = time.time()
    last = ""
    while time.time() - t0 < cap:
        await tab.sleep(every)
        try:
            body = await tab.evaluate("document.body ? document.body.outerHTML.slice(0, 500000) : ''")
            text = await tab.evaluate("document.body ? document.body.innerText.slice(0, 80000) : ''")
            title = await tab.evaluate("document.title")
            url = str(tab.url or "")
        except BaseException:
            continue
        body = body or ""
        text = text or ""
        last = text
        hard = bool(re.search(r"attention required|incapsula|radware", body + " " + title, re.I))
        chal = bool(CHAL.search(body))
        content = text.count(marker) > 0 or len(re.findall(r'href="[^"]*(?:/p/|/name/|/find/|person)[^"]*"', body, re.I)) > 0
        if hard:
            print("  [+%3.0fs] 死门（标题/正文 Attention Required 级），不再等" % (time.time() - t0), flush=True)
            return False, last
        if "/more/check" in url:
            print("  [+%3.0fs] 撞拼图门（/more/check），不再等" % (time.time() - t0), flush=True)
            return False, last
        if content and not chal:
            print("  [+%3.0fs] 进门（正文有内容标记且无挑战词）url=%s" % (time.time() - t0, url[:90]), flush=True)
            return True, last
        if chal:
            print("  [+%3.0fs] 挑战中，继续等 url=%s" % (time.time() - t0, url[:90]), flush=True)
        else:
            print("  [+%3.0fs] 无明显挑战也无内容标记，继续等 url=%s" % (time.time() - t0, url[:90]), flush=True)
    print("  [超时 %ds] 没进门" % cap, flush=True)
    return False, last


async def one_run(sess, site):
    """一个出口一次尝试。返回 (进门, body, 正文, 标题)。"""
    log = io.StringIO()
    relay = core.start_relay(fps._sticky_template(TMPL), PW, sess)
    browser, tab = await fps._open_browser(relay, headless=False, log=log, hide=True)
    try:
        if site == "usphonebook":
            await tab.get("https://www.usphonebook.com/address-search")
            await tab.sleep(8)
            inp = await tab.find("#pfHeroInput", best_match=True)
            await inp.click()
            await inp.send_keys(ADDR)
            await tab.sleep(2)
            btn = await tab.find('form#searchHeroForm button[type="submit"]', best_match=True)
            await btn.click()
            ok, last = await wait_pass(tab, cap=90)
        elif site == "thatsthem":
            await tab.get("https://thatsthem.com/")
            await tab.sleep(8)
            inp = await tab.find('input[name="address"]', best_match=True)
            await inp.click()
            await inp.send_keys(ADDR)
            await tab.sleep(2)
            btn = await tab.find('button[type="submit"]', best_match=True)
            await btn.click()
            ok, last = await wait_pass(tab, cap=90)
        elif site == "whitepages":
            await tab.get("https://www.whitepages.com/address/101-Cherokee-Trl-Alvarado-TX-76009")
            ok, last = await wait_pass(tab, cap=120)
        elif site == "familytreenow":
            q = urllib.parse.urlencode({"StreetAddress": "101 Cherokee Trl", "CityStateZip": "Alvarado, TX 76009"})
            await tab.get("https://www.familytreenow.com/search/genealogy/results?" + q)
            await tab.sleep(15)
            if "/more/check" in str(tab.url or ""):
                print("FTN 撞拼图验证（/more/check），此出口放弃", flush=True)
                return False, await tab.evaluate("document.body ? document.body.outerHTML.slice(0, 200000) : ''"), "puzzle", "puzzle"
            ok, last = await wait_pass(tab, cap=75)
        elif site == "ttaddr":
            await tab.get("https://thatsthem.com/address-search")
            await tab.sleep(8)
            names = await tab.evaluate(
                "Array.from(document.querySelectorAll('input,select')).map(i=>({n:i.name||i.id, t:i.tagName, ph:i.placeholder||''}))")
            print("ThatsThem 地址搜索输入框:", names, flush=True)
            ok, last = await wait_pass(tab, cap=30)
        elif site == "wpaddr":
            await tab.get("https://www.whitepages.com/address")
            await tab.sleep(8)
            names = await tab.evaluate(
                "Array.from(document.querySelectorAll('input,select')).map(i=>({n:i.name||i.id, t:i.tagName, ph:i.placeholder||''})).slice(0,14)")
            print("Whitepages 地址页输入框:", names, flush=True)
            ok, last = await wait_pass(tab, cap=30)
        elif site == "wpsearch":
            await tab.get("https://www.whitepages.com/reverse-address")
            await tab.sleep(8)
            r = "no-input"
            for _ in range(6):
                r = await tab.evaluate("""
                    (function(){
                        var f = document.querySelector('form[ref="searchBar"]') || document.querySelector('form.form-variant');
                        var inp = f ? f.querySelector('input') : null;
                        if (!inp) return 'no-input';
                        inp.focus(); inp.value = %r;
                        inp.dispatchEvent(new Event('input', {bubbles: true}));
                        return 'filled';
                    })()""" % ADDR)
                if r == "filled":
                    break
                await tab.sleep(5)
            print("WP 填表:", r, flush=True)
            if r == "filled":
                await tab.sleep(2)
                r2 = await tab.evaluate("""
                    (function(){
                        var f = document.querySelector('form[ref="searchBar"]') || document.querySelector('form.form-variant');
                        if (!f) return 'no-form';
                        if (f.requestSubmit) { f.requestSubmit(); return 'submitted'; }
                        f.dispatchEvent(new Event('submit', {cancelable: true}));
                        return 'dispatched';
                    })()""")
                print("WP 提交:", r2, flush=True)
            ok, last = await wait_pass(tab, cap=60)
            url = str(tab.url or "")
            print("WP 搜索后 URL:", url[:100], flush=True)
            if "/address/" not in url:
                await tab.get("https://www.whitepages.com/address/101-Cherokee-Trail-Alvarado-TX-76009")
                ok, last = await wait_pass(tab, cap=60)
                print("WP slug(Trail) URL:", str(tab.url or "")[:100], flush=True)
        elif site == "zabaaddr":
            for u in ("https://www.zabasearch.com/address/101-Cherokee-Trl-Alvarado-TX-76009",
                      "https://www.zabasearch.com/address-search/"):
                await tab.get(u)
                await tab.sleep(6)
                b = await tab.evaluate("document.body ? document.body.outerHTML.slice(0, 300000) : ''")
                print("Zaba URL:", u, "→", str(tab.url or "")[:70],
                      "| 标题:", (await tab.evaluate("document.title"))[:50],
                      "| 字节:", len(b or ""), "| Cherokee:", (b or "").count("Cherokee"), flush=True)
                if (b or "").count("Cherokee") > 0:
                    break
            ok, last = await wait_pass(tab, cap=30, marker="Cherokee")
        elif site == "zaba":
            await tab.get("https://www.zabasearch.com/")
            await tab.sleep(10)
            names = await tab.evaluate(
                "Array.from(document.querySelectorAll('input,select')).map(i=>({n:i.name||i.id, t:i.tagName, ph:i.placeholder||''})).slice(0,14)")
            print("Zaba 主页输入框:", names, flush=True)
            forms = await tab.evaluate(
                "Array.from(document.querySelectorAll('form')).map(f=>({a:f.action||'', m:f.method||''}))")
            print("Zaba 主页表单:", forms, flush=True)
            ok, last = await wait_pass(tab, cap=30, marker="Cherokee")
        elif site == "nuwber":
            await tab.get("https://nuwber.com/")
            await tab.sleep(10)
            names = await tab.evaluate(
                "Array.from(document.querySelectorAll('input,select')).map(i=>({n:i.name||i.id, t:i.tagName, ph:i.placeholder||''})).slice(0,14)")
            print("Nuwber 主页输入框:", names, flush=True)
            forms = await tab.evaluate(
                "Array.from(document.querySelectorAll('form')).map(f=>({a:f.action||'', m:f.method||''}))")
            print("Nuwber 主页表单:", forms, flush=True)
            ok, last = await wait_pass(tab, cap=30, marker="Cherokee")
        elif site == "wpctl":
            await tab.get("https://www.whitepages.com/address/100-Bears-Paw-Trl-Naples-FL-34105")
            ok, last = await wait_pass(tab, cap=45, marker="Bears")
        elif site == "ttsearch":
            q = urllib.parse.urlencode({"address": ADDR})
            await tab.get("https://thatsthem.com/search?" + q)
            ok, last = await wait_pass(tab, cap=90)
        elif site == "ttaddr3":
            await tab.get("https://thatsthem.com/reverse-address-lookup")
            await tab.sleep(8)
            names = await tab.evaluate(
                "Array.from(document.querySelectorAll('input,select')).map(i=>({n:i.name||i.id, t:i.tagName, ph:i.placeholder||''}))")
            print("ThatsThem 反查页输入框:", names, flush=True)
            forms = await tab.evaluate(
                "Array.from(document.querySelectorAll('form')).map(f=>({a:f.action||'', m:f.method||''}))")
            print("ThatsThem 反查页表单:", forms, flush=True)
            ok, last = await wait_pass(tab, cap=30)
        elif site == "spfperson":
            await tab.get(spf.SPF_HOST + "/")
            await tab.sleep(8)
            await tab.get(spf.build_url(ADDR))
            ok, last = await wait_pass(tab, cap=120)
            body1 = await tab.evaluate("document.body ? document.body.outerHTML.slice(0, 600000) : ''")
            links = re.findall(spf.H2, body1 or "")
            print("SPF 列表页人页链接:", len(links), flush=True)
            if not links:
                return False, body1, last, await tab.evaluate("document.title")
            href = links[0][0]
            purl = href if href.lower().startswith("http") else spf.SPF_HOST + href
            await tab.get(purl)
            ok, last = await wait_pass(tab, cap=120)
            body = await tab.evaluate("document.body ? document.body.outerHTML.slice(0, 600000) : ''")
            text = re.sub(r"<[^>]+>", " ", body or "")
            text = re.sub(r"\s+", " ", text)
            vals = set(v.lower() for v in re.findall(
                r"(estimated|home|property|market|assessed|tax)\s*value|\bvaluation|net\s*worth", text, re.I))
            print("人页价值类字段命中:", sorted(vals) if vals else "无", flush=True)
            print("人页美元金额数:", len(re.findall(r"\$\d[\d,]{2,}", text)), flush=True)
            return ok, body, last, await tab.evaluate("document.title")
        else:
            return False, "", "", ""
        body = await tab.evaluate("document.body ? document.body.outerHTML.slice(0, 600000) : ''")
        title = await tab.evaluate("document.title")
        return ok, (body or ""), last, (title or "")
    finally:
        try:
            browser.stop()
        except BaseException:
            pass


async def main():
    tries = int(os.environ.get("TRIES", "4" if SITE == "usphonebook" else "1"))
    for i in range(1, tries + 1):
        print("===== %s 出口 #%d =====" % (SITE, i), flush=True)
        try:
            ok, body, last, title = await one_run("probeR%d" % i, SITE)
        except BaseException as e:
            print("  尝试失败:", type(e).__name__, scrub(str(e))[:150], flush=True)
            continue
        if ok:
            print("%s 进门: %s" % (SITE, counts(body, last)), flush=True)
            with open(os.path.join(SCR, "real_%s.html" % SITE), "w", encoding="utf-8") as f:
                f.write(body)
            print("  标题:", title[:80], flush=True)
            break
        if body:
            with open(os.path.join(SCR, "fail_%s_%d.html" % (SITE, i)), "w", encoding="utf-8") as f:
                f.write(body)
        print("  此出口没进门（标题: %s），换下一个" % title[:60], flush=True)
    print("DONE", flush=True)


asyncio.run(main())

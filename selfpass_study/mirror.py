# -*- coding: utf-8 -*-
"""自照镜子：用我这套完全一样的启动参数开一个 Chrome，量 CF 会读的自动化痕迹。
用法: python mirror.py [extra_arg ...]
"""
import sys, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

EXTRA = sys.argv[1:]
ARGS = ["--no-first-run", "--no-default-browser-check", "--window-size=1366,860",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"] + EXTRA
JS = r"""() => ({
  webdriver: navigator.webdriver,
  ua: navigator.userAgent.slice(0, 60),
  chrome: typeof window.chrome,
  runtime: !!(window.chrome && window.chrome.runtime),
  plugins: navigator.plugins.length,
  langs: navigator.languages.join(','),
  hw: navigator.hardwareConcurrency,
  mem: navigator.deviceMemory,
  pdf: navigator.pdfViewerEnabled,
  wlen: window.outerWidth + 'x' + window.outerHeight,
  inner: window.innerWidth + 'x' + window.innerHeight,
  cdc: Object.getOwnPropertyNames(window).filter(k => /cdc|__driver|webdriver|DOMAutomation/i.test(k)).slice(0,6).join('|'),
  fn: (Function.prototype.toString.call(window.navigator.webdriver ? Object : Object)).slice(0,30)
})"""
with sync_playwright() as P:
    for head in (False, True):
        br = P.chromium.launch(channel="chrome", headless=head, args=ARGS,
                               ignore_default_args=["--enable-automation"])
        pg = br.new_page()
        pg.goto("about:blank")
        r = pg.evaluate(JS)
        print("%-8s %s" % ("有头" if not head else "无头", r), flush=True)
        br.close()

# -*- coding: utf-8 -*-
"""手动挂窗（无 CDP 版）：python 只当中继守护，Chrome 用独立测试 profile 直开、长期不关。

  python spf_view.py [地址文本]   # 开两个标签：SPF 主页 + 该地址的地址页；Ctrl+C 关窗
"""
import os
import shutil
import sqlite3
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
RO2 = os.environ.get("RO2_DB", r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db")
ADDR = os.environ.get("SPF_ADDR", "100 Bears Paw Trl, Naples, FL 34105")
CHROME = os.environ.get("CHROME", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PROF = os.path.join(os.environ.get("TEMP", r"C:\Users\AQ28n\AppData\Local\Temp"), "uc_spfview")

sys.path.insert(0, os.path.join(HERE, "mod"))
import engine_core as core  # noqa: E402
import engine_fps as fps  # noqa: E402
import engine_spf as spf  # noqa: E402
import engine_tps182 as tps182  # noqa: E402

for _m in (fps, core, tps182):
    _m.DB_PATH = RO2

con = sqlite3.connect(RO2)
st = dict(con.execute("select key, value from settings"))
con.close()
tmpl = st.get("proxy", "") or ""
pw = st.get("proxy_pass", "") or ""


def scrub(s):
    if pw:
        s = s.replace(pw, "***")
    if tmpl:
        s = s.replace(tmpl, "***T***")
    return s


def main():
    addr = sys.argv[1] if len(sys.argv) > 1 else ADDR
    sticky = fps._sticky_template(tmpl)
    relay = core.start_relay(sticky, pw, "view1")
    server = getattr(relay, "server", "127.0.0.1:%d" % relay.port)
    server = server.split("://")[-1]  # 去掉 http:// 前缀：Chrome --proxy-server 和 urllib 都只认 host:port
    print("[挂窗] 中继已起（%s），出口走库里代理，凭据不显示" % server, flush=True)

    if os.path.exists(PROF):
        shutil.rmtree(PROF, ignore_errors=True)
    url = spf.build_url(addr)
    args = [CHROME, "--user-data-dir=" + PROF, "--proxy-server=" + server,
            "--no-first-run", "--no-default-browser-check", spf.SPF_HOST, url]
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("[挂窗] Chrome 已开（PID %d，独立测试 profile），标签：主页 + 地址页" % p.pid, flush=True)

    ok = False
    for _ in range(40):
        time.sleep(3)
        if p.poll() is not None:
            print("[挂窗] Chrome 提前退出了（退出码 %s）" % p.returncode, flush=True)
            return
        try:
            import urllib.request
            rq = urllib.request.Request("https://www.searchpeoplefree.com/",
                                        headers={"User-Agent": "Mozilla/5.0"})
            op = urllib.request.build_opener(urllib.request.ProxyHandler(
                {"http": "http://" + server, "https": "http://" + server}))
            with op.open(rq, timeout=15) as r:
                if r.status == 200:
                    print("[挂窗] 代理已通：SPF 主页经你的代理 200", flush=True)
                    ok = True
                    break
        except Exception:
            pass
    if not ok:
        print("[挂窗] 3 分钟内代理没回 200，页面可能卡在挑战页（属正常，等自过或你手动点）", flush=True)

    print("[挂窗] 窗口长期挂着不关；关掉这个 python 就关窗。", flush=True)
    while True:
        if p.poll() is not None:
            print("[挂窗] Chrome 已退出（退出码 %s），中继停。" % p.returncode, flush=True)
            return
        time.sleep(30)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("[挂窗] 手动停", flush=True)
    except Exception as e:
        print("[挂窗] 异常：%s" % scrub(str(e)[:200]), flush=True)

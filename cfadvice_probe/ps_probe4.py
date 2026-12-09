"""探针 v4：pixelscan 自动点扫描按钮，等判定词；只碰新 tab，失败落部分结果。"""
import json
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DIR = r"C:\Users\AQ28n\Desktop\_1208\smoke"
EXE = DIR + r"\TPS抓取器1208.exe"
OUT = r"C:\Users\AQ28n\Desktop\_1208\ps4_out.txt"
PS = ("Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
      "ForEach-Object { \"{0}|{1}|{2}\" -f $_.ProcessId, $_.ParentProcessId, $_.CommandLine }")
IP4 = re.compile(r"(?<![\w./])\d{1,3}(?:\.\d{1,3}){3}(?![\w.])")
IP6 = re.compile(r"(?:[0-9a-fA-F]{1,4}:){2,}[0-9a-fA-F]{0,4}")


def scrub(s):
    return IP6.sub("[IP6]", IP4.sub("[IP]", s))


def chrome_rows():
    r = subprocess.run(["powershell", "-NoProfile", "-Command", PS],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    rows = []
    for line in r.stdout.splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3 and parts[0].strip().isdigit():
            rows.append((int(parts[0]), int(parts[1]), parts[2]))
    return rows


def get_json(url):
    import urllib.request
    with urllib.request.urlopen(url, timeout=5) as r:
        return json.loads(r.read().decode())


log = []


def say(x):
    print(x)
    log.append(str(x))


p = subprocess.Popen([EXE], cwd=DIR)
main_pid = None
try:
    from pywinauto import Application
    app = None
    for _ in range(60):
        time.sleep(2)
        try:
            app = Application(backend="uia").connect(path=EXE)
            break
        except Exception:
            continue
    win = app.window(title_re=".*TPS.*")
    win.wait("exists", timeout=60)
    win.minimize()
    for name in ("开始", "▶ 开始"):
        try:
            btn = win.child_window(title_re=".*" + name + ".*", control_type="Button")
            btn.wait("exists", timeout=5)
            btn.click()
            say("点了开始")
            break
        except Exception:
            continue

    deadline = time.time() + 120
    while time.time() < deadline and main_pid is None:
        for pid, ppid, cmd in chrome_rows():
            if "--type=" not in cmd and "--remote-debugging-port=" in cmd and ppid == p.pid:
                main_pid = pid
                break
        time.sleep(2)
    if not main_pid:
        say("没等到浏览器")
        raise SystemExit

    port = None
    for pid, ppid, cmd in chrome_rows():
        if pid == main_pid:
            m = re.search(r"--remote-debugging-port=(\d+)", cmd)
            port = int(m.group(1))
            break
    say("浏览器 pid=%d 端口=%d" % (main_pid, port))

    from websockets.sync.client import connect
    lane_targets = [t for t in get_json("http://127.0.0.1:%d/json/list" % port)
                    if t.get("type") == "page"]
    hub = connect(lane_targets[0]["webSocketDebuggerUrl"])
    hid = [0]

    def cdp(ws, method, params=None, timeout=25):
        hid[0] += 1
        ws.send(json.dumps({"id": hid[0], "method": method, "params": params or {}}))
        while True:
            resp = json.loads(ws.recv(timeout=timeout))
            if resp.get("id") == hid[0]:
                return resp

    def ev(ws, expr, timeout=25):
        r = cdp(ws, "Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                         "awaitPromise": True}, timeout=timeout)
        if "exceptionDetails" in r.get("result", {}):
            return {"__err": r["result"]["exceptionDetails"].get("text", "?")}
        return r.get("result", {}).get("result", {}).get("value")

    r = cdp(hub, "Target.createTarget", {"url": "about:blank"})
    tid = r["result"]["targetId"]
    new_ws_url = None
    for _ in range(20):
        for t in get_json("http://127.0.0.1:%d/json/list" % port):
            if t.get("id") == tid:
                new_ws_url = t["webSocketDebuggerUrl"]
                break
        if new_ws_url:
            break
        time.sleep(1)
    ws = connect(new_ws_url)

    say("== pixelscan：自动点扫描 ==")
    cdp(ws, "Page.navigate", {"url": "https://pixelscan.net"})
    t0 = time.time()
    clicked = None
    while time.time() - t0 < 20:
        st = ev(ws, "document.readyState", timeout=10)
        if st == "complete":
            time.sleep(4)
            clicked = ev(ws, """(() => {
              const btns = [...document.querySelectorAll("button, a")];
              const b = btns.find(x => /scan|check/i.test((x.innerText||"")));
              if (b) { b.click(); return "clicked:" + (b.innerText||"").trim().slice(0,40); }
              return "none:" + btns.map(x=>(x.innerText||"").trim().slice(0,15)).filter(Boolean).slice(0,12).join("|");
            })()""", timeout=15)
            break
        time.sleep(2)
    say("  %s" % (clicked or "?"))
    text = ""
    t0 = time.time()
    while time.time() - t0 < 75:
        time.sleep(4)
        try:
            text = ev(ws, "document.body ? document.body.innerText : ''", timeout=15) or ""
        except Exception as e:
            say("  ws 断：%s" % type(e).__name__)
            break
        if text and "nconsist" in text:
            break
    say("  抓到 %d 字符（%s）" % (len(text), "含判定词" if "nconsist" in text else "未等到"))
    keep = []
    for line in scrub(text).splitlines():
        line = line.strip()
        if not line:
            continue
        low = line.lower()
        if any(k in low for k in ("consistent", "inconsist", "proxy", "vpn", "webrtc", "timezone",
                                  "language", "canvas", "webgl", "headless", "bot", "automation",
                                  "leak", "risk", "fraud", "ip address", "datacenter",
                                  "asn", "isp", "country", "organization")):
            keep.append(line)
    for line in keep[:40]:
        say("    " + line)
    if text:
        open(r"C:\Users\AQ28n\Desktop\_1208\pixelscan_full_scrubbed.txt", "w",
             encoding="utf-8").write(scrub(text))

    cdp(hub, "Target.closeTarget", {"targetId": tid}, timeout=10)
    ws.close()
    hub.close()
except Exception as e:
    say("中断：%s: %s" % (type(e).__name__, e))
finally:
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    time.sleep(4)
    left = [r for r in chrome_rows() if r[1] == p.pid or r[0] == main_pid]
    for pid, ppid, cmd in left:
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
    say("收尾：残留 %d 个" % len(left))
    open(OUT, "w", encoding="utf-8").write("\n".join(log))

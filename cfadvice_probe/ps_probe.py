"""CDP 环境自检探针 v2：连抓取器起的浏览器，只在新建 tab 里测，
不碰 lane 正在用的 tab。测 JS 时区/语言/UA/WebRTC，开 pixelscan 抓判定，
再直开 searchpeoplefree 对照。输出全部 scrub，不落任何 IP。"""
import json
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DIR = r"C:\Users\AQ28n\Desktop\_1208\smoke"
EXE = DIR + r"\TPS抓取器1208.exe"
OUT = r"C:\Users\AQ28n\Desktop\_1208\ps_probe_out.txt"
PS = ("Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
      "ForEach-Object { \"{0}|{1}|{2}\" -f $_.ProcessId, $_.ParentProcessId, $_.CommandLine }")

IP4 = re.compile(r"(?<![\w./])\d{1,3}(?:\.\d{1,3}){3}(?![\w.])")
IP6 = re.compile(r"(?:[0-9a-fA-F]{1,4}:){2,}[0-9a-fA-F]{0,4}")


def scrub(s):
    s = IP4.sub("[IP]", s)
    s = IP6.sub("[IP6]", s)
    return s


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
    log.append(x)


p = subprocess.Popen([EXE], cwd=DIR)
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

main_pid = None
deadline = time.time() + 120
while time.time() < deadline and main_pid is None:
    for pid, ppid, cmd in chrome_rows():
        if "--type=" not in cmd and "--remote-debugging-port=" in cmd and ppid == p.pid:
            main_pid = pid
            break
    time.sleep(2)
if not main_pid:
    say("没等到浏览器，放弃")
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    sys.exit(1)

port = None
for pid, ppid, cmd in chrome_rows():
    if pid == main_pid:
        m = re.search(r"--remote-debugging-port=(\d+)", cmd)
        port = int(m.group(1))
        break
say("浏览器主进程 pid=%d 调试端口=%d" % (main_pid, port))

from websockets.sync.client import connect

lane_targets = [t for t in get_json("http://127.0.0.1:%d/json/list" % port)
                if t.get("type") == "page"]
say("lane 现有 tab %d 个（不碰）" % len(lane_targets))
hub = connect(lane_targets[0]["webSocketDebuggerUrl"])
hid = [0]


def cdp(ws, method, params=None, timeout=30):
    hid[0] += 1
    ws.send(json.dumps({"id": hid[0], "method": method, "params": params or {}}))
    while True:
        resp = json.loads(ws.recv(timeout=timeout))
        if resp.get("id") == hid[0]:
            return resp


def ev(ws, expr, timeout=30):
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
say("新 tab 已开（targetId=%s）" % tid)

say("== 本地 JS 环境（同款浏览器新 tab）==")
env_js = """
(async () => {
  const out = {
    timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    lang: navigator.language,
    langs: (navigator.languages||[]).join(","),
    platform: navigator.platform,
    cores: navigator.hardwareConcurrency,
    ua: navigator.userAgent,
    tzOffsetMin: new Date().getTimezoneOffset(),
    deviceMemory: navigator.deviceMemory,
    touchPoints: navigator.maxTouchPoints,
    webdriver: navigator.webdriver
  };
  try {
    const pc = new RTCPeerConnection({iceServers:[{urls:"stun:stun.l.google.com:19302"}]});
    pc.createDataChannel("x");
    const cands = [];
    pc.onicecandidate = e => { if (e.candidate) cands.push(e.candidate.candidate); };
    const offer = await pc.createOffer();
    await pc.setLocalDescription(offer);
    await new Promise(r => setTimeout(r, 6000));
    pc.close();
    out.cands = cands;
  } catch (e) { out.webrtcErr = String(e); }
  return JSON.stringify(out);
})()
"""
env = json.loads(ev(ws, env_js, timeout=40) or "{}")
for k in ("timeZone", "lang", "langs", "platform", "cores", "deviceMemory", "touchPoints",
          "tzOffsetMin", "webdriver"):
    say("  %s = %s" % (k, env.get(k)))
say("  ua = %s" % scrub(env.get("ua", "")))
cands = env.get("cands") or []
desc = []
for c in cands:
    m = re.search(r" typ (\w+)", c)
    typ = m.group(1) if m else "?"
    mdns = ".local" in c
    desc.append("%s%s" % (typ, "(mdns)" if mdns else "(明文IP)" if typ == "host" else ""))
say("  webrtc candidates(%d) = %s" % (len(cands), ", ".join(desc)))

say("== pixelscan（新 tab）==")
cdp(ws, "Page.navigate", {"url": "https://pixelscan.net"})
t0 = time.time()
text = ""
while time.time() - t0 < 30:
    st = ev(ws, "document.readyState", timeout=10)
    if st == "complete":
        time.sleep(14)
        text = ev(ws, "document.body ? document.body.innerText : ''", timeout=15) or ""
        if text:
            break
    time.sleep(3)
say("  pixelscan 抓到 %d 字符" % len(text))
keep = []
for line in scrub(text).splitlines():
    line = line.strip()
    if not line:
        continue
    low = line.lower()
    if any(k in low for k in ("consistent", "inconsist", "proxy", "vpn", "webrtc", "timezone",
                              "language", "canvas", "webgl", "headless", "bot", "automation",
                              "ip address", "datacenter", "leak", "risk", "fraud")):
        keep.append(line)
say("  关键行：")
for line in keep[:30]:
    say("    " + line)

say("== 真浏览器直开 searchpeoplefree 对照（新 tab）==")
cdp(ws, "Page.navigate", {"url": "https://www.searchpeoplefree.com/"})
t0 = time.time()
s_title, s_snip = "", ""
while time.time() - t0 < 20:
    st = ev(ws, "document.readyState", timeout=10)
    if st == "complete":
        time.sleep(6)
        s_title = ev(ws, "document.title", timeout=10) or ""
        s_snip = (ev(ws, "document.body ? document.body.innerText.slice(0,300) : ''", timeout=10) or "")
        break
    time.sleep(3)
say("  title = %s" % scrub(s_title))
snip = scrub(s_snip).replace("\n", " ")
if "Just a moment" in snip or "challenge" in snip.lower():
    say("  判定：撞 CF 挑战页")
elif len(snip) > 40:
    say("  判定：正常落地（非挑战页）")
else:
    say("  判定：空/异常")
say("  摘要 = %s" % snip[:200])

cdp(hub, "Target.closeTarget", {"targetId": tid}, timeout=10)
ws.close()
hub.close()
subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
time.sleep(4)
left = [r for r in chrome_rows() if r[1] == p.pid or r[0] == main_pid]
for pid, ppid, cmd in left:
    subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
say("收尾：残留 %d 个浏览器进程" % len(left))
open(OUT, "w", encoding="utf-8").write("\n".join(log))

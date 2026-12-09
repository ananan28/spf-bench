"""只读扒字节码：SPF 走不走本地中继、中继泵几线程、Chrome 用哪个用户目录。
这是「profile error occurred」和「导航 9 秒零提交」两条的共同根因排查。"""
import marshal
import io
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load(p):
    with open(p, "rb") as f:
        return marshal.load(io.BytesIO(f.read()[16:]))


def allco(co):
    yield co
    for c in co.co_consts:
        if hasattr(c, "co_consts"):
            yield from allco(c)


WANT = ("_open_browser", "_open_relay", "LocalProxy", "_tunnel", "_pump", "_pump_once",
        "_handle", "start", "stop", "_open_once", "build_upstream_proxy", "_sticky_template")

for mod in sys.argv[1:] or ["engine_fps", "engine_tps182"]:
    try:
        d = load("mod/%s.pyc" % mod)
    except Exception as exc:
        print(mod, "读不到:", exc)
        continue
    print("=" * 70)
    print(mod)
    for co in allco(d):
        strs = [c for c in co.co_consts if isinstance(c, str)]
        joined = " ".join(strs).lower() + co.co_name.lower() + " ".join(co.co_names).lower()
        keys = ("user-data", "user_data", "profile", "--proxy", "127.0.0.1", "localhost",
                "tempdir", "gettempdir", "thread", "pump", "relay", "shutil.rmtree", "rmtree")
        if co.co_name in WANT or any(k in joined for k in keys):
            hits = [s[:100] for s in strs if any(k in s.lower() for k in keys)]
            nms = [n for n in co.co_names if any(k in n.lower() for k in
                   ("thread", "relay", "proxy", "profile", "user", "temp", "rmtree", "sock", "lock"))]
            if hits or nms or co.co_name in WANT:
                print("  [%s]  varnames=%s" % (co.co_name, list(co.co_varnames)[:8]))
                if nms:
                    print("      names:", nms[:14])
                if hits:
                    print("      strs :", hits[:8])

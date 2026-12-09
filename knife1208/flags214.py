"""从 214 出厂字节码里把「开浏览器到底传了哪些参数 / 有没有拦资源 / 有没有指纹补丁」抠出来。

挑战能不能自过，取决于浏览器交给 CF 的指纹；这些都是常量级证据，不用联网。
"""
import dis
import io
import marshal
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
KEYS = ["--disable-gpu", "headless", "user-data-dir", "disable-extensions", "disable-plugins",
        "blink-settings", "images", "autoplay", "disable-blink-features", "no-sandbox",
        "--lang", "Accept-Language", "user_agent", "setUserAgent", "add_script", "evaluate",
        "enable", "Fetch.", "Network.set", "pattern", "resourceType", "blocking",
        "--window-size", "--window-position", "--remote-debugging", "--disable-web-security",
        "--no-first-run", "--disable-dev-shm", "--disable-background", "--single-process",
        "--proxy-server", "--use-mock", "--mute-audio", "--disable-javascript"]


def walk(code, path, out, depth=0):
    consts = []
    for c in code.co_consts:
        if isinstance(c, str):
            consts.append(c)
        elif isinstance(c, (bytes,)):
            consts.append(repr(c[:40]))
    joined = "\n".join(consts)
    hits = [k for k in KEYS if k.lower() in joined.lower()]
    if hits or code.co_name in ("_open_browser", "_content", "read", "fetch", "start", "__init__"):
        out.append((path, code.co_name, sorted(set(hits))))
    for c in code.co_consts:
        if hasattr(c, "co_code"):
            walk(c, path + "." + code.co_name, out, depth + 1)


for mod in ("engine_spf", "engine_fps"):
    p = r"C:\Users\AQ28n\Desktop\_1208\mod\%s.pyc" % mod
    try:
        raw = open(p, "rb").read()
        code = marshal.loads(raw[16:])
    except Exception as e:
        print("%s 读不到：%s（列一下 mod/）" % (mod, e))
        continue
    out = []
    walk(code, mod, out)
    print("\n================ %s ================" % mod)
    for path, name, hits in out:
        if hits:
            print("  %-46s %s" % (path + "." + name, "、".join(hits)))
    print("  --- 全文关键串出现与否 ---")
    blob = open(p, "rb").read()
    for k in ["--disable-gpu", "user-data-dir", "headless", "blink-settings", "Fetch.",
              "add_script", "setUserAgent", "Accept-Language", "--disable-extensions",
              "--disable-plugins", "resourceType"]:
        print("    %-24s %s" % (k, "有" if k.encode() in blob else "无"))

"""只读：确认导航判死门（spf_nav_stop_s）在他库里到底有没有被设置表覆盖。
若设置表里没有这个键，install_nav 改模块常量才有效；有则以设置为准。"""
import sqlite3
import sys
import os

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

for db in [os.path.expandvars(r"%LOCALAPPDATA%\Temp\_ro2.db"), r"ab/ab2_D.db"]:
    if not os.path.exists(db):
        print(db, "缺")
        continue
    con = sqlite3.connect("file:///" + db.replace("\\", "/") + "?mode=ro", uri=True)
    try:
        rows = con.execute("select key, value from settings").fetchall()
    except Exception as exc:
        print(db, "settings 表读不到:", exc)
        continue
    print("==", db, "共", len(rows), "项")
    for k, v in rows:
        kl = str(k).lower()
        if "nav" in kl or kl.startswith("spf") or k in ("concurrency", "max_attempts", "core"):
            print("    %s = %s" % (k, v))
    print("    有 spf_nav_stop_s 这一行吗:", any(str(k) == "spf_nav_stop_s" for k, _ in rows))
    con.close()

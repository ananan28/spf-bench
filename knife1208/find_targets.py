import os
import sqlite3

ROOTS = [
    r"C:\Users\AQ28n\Desktop",
    r"E:\214",
    r"E:\1207",
    r"E:\9废脚本 富人",
    r"E:\隐形内存",
    r"D:\采集暂存",
    r"C:\Users\AQ28n\AppData\Local\Temp",
]
SKIP = {"_internal", "node_modules", ".git", "ms-playwright", "__pycache__"}


def scan(root, depth=0):
    if not os.path.isdir(root):
        return
    try:
        entries = list(os.scandir(root))
    except BaseException:
        return
    for e in entries:
        try:
            if e.is_file(follow_symlinks=False) and e.name.lower().endswith(".db"):
                yield e.path
            elif e.is_dir(follow_symlinks=False) and e.name not in SKIP and depth < 3:
                for x in scan(e.path, depth + 1):
                    yield x
        except BaseException:
            continue


def report(path):
    uri = "file:///" + path.replace("\\", "/").replace("?", "%3F") + "?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True, timeout=3)
        cur = con.cursor()
        tables = [r[0] for r in cur.execute("select name from sqlite_master where type='table'")]
        out = [path, round(os.path.getsize(path) / 1048576, 2), tables]
        for t in tables:
            low = t.lower()
            if "address" in low or "task" in low or "setting" in low:
                try:
                    n = cur.execute("select count(*) from '%s'" % t).fetchone()[0]
                    out.append("%s rows=%d" % (t, n))
                except BaseException as ex:
                    out.append("%s err=%s" % (t, str(ex)[:60]))
                    continue
                try:
                    cols = [c[1] for c in cur.execute("pragma table_info('%s')" % t)]
                    out.append("%s cols=%s" % (t, cols[:14]))
                    if "status" in cols:
                        out.append("%s status=%s" % (t, list(cur.execute(
                            "select status, count(*) from '%s' group by status" % t))[:10]))
                    if "key" in cols and "value" in cols:
                        out.append("settings=%s" % list(cur.execute(
                            "select key, substr(value,1,40) from '%s'" % t))[:20])
                except BaseException as ex:
                    out.append("%s detail err=%s" % (t, str(ex)[:60]))
        con.close()
        return out
    except BaseException as ex:
        return [path, "ERR", type(ex).__name__, str(ex)[:90]]


dbs = []
for r in ROOTS:
    dbs.extend(scan(r))
dbs = sorted(set(dbs))
print("DB COUNT", len(dbs))
for p in dbs:
    print(report(p))

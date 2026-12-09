import sqlite3, os, re, sys, collections, shutil, tempfile
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
found = [os.path.join(tempfile.gettempdir(), x) for x in os.listdir(tempfile.gettempdir()) if x.endswith(".db")]
for root in [r"C:\Users\AQ28n\Desktop", r"C:\Users\AQ28n\Downloads"]:
    for dp, dn, fn in os.walk(root):
        if any(x in dp for x in ("\\node_modules\\", "\\.git\\", "AppData")):
            continue
        for f in fn:
            if f.endswith(".db"):
                found.append(os.path.join(dp, f))
print("dbs:", len(found))
for d in found:
    base = os.path.basename(d).lower()
    if "people9" in base:
        print("skip real db", d); continue
    try:
        c = sqlite3.connect("file:%s?mode=ro" % d.replace("\\", "/"), uri=True, timeout=5)
        tabs = [r[0] for r in c.execute("select name from sqlite_master where type='table'")]
    except Exception as e:
        print("ERR", d, e); continue
    hit = 0
    for t in tabs:
        cols = [r[1] for r in c.execute("pragma table_info(%s)" % t)]
        cc = [x for x in cols if re.search("url|href|link|src|page", x, re.I)]
        for col in cc:
            try:
                rows = c.execute('select "%s" from "%s" where "%s" like "%%searchpeoplefree%%" limit 4000' % (col, t, col)).fetchall()
            except Exception:
                continue
            shapes = collections.Counter()
            for (u,) in rows:
                if not u: continue
                s = re.sub(r"\d+", "N", u)
                s = re.sub(r"https?://[^/]+", "", s)
                s = re.sub(r"/[a-z]+(?=[/?])", "/<w>", s)[:70]
                shapes[s.split("?")[0]] += 1
            if shapes:
                print("== %s :: %s.%s  (%d rows)" % (os.path.basename(d), t, col, len(rows)))
                for k, v in shapes.most_common(8):
                    print("   %6d  %s" % (v, k))
                hit += 1
    c.close()
    if not hit:
        print("-- %s: no spf urls (tabs=%s)" % (os.path.basename(d), ",".join(tabs[:6])))

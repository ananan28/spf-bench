# -*- coding: utf-8 -*-
"""把代理模板/密码/全新靶池填进 ananan28/spf-bench 的仓库 Secrets。
凭据全程只在管道里走，stdout 只打掩码。"""
import glob
import io
import json
import os
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(HERE, "ab")
DB = os.path.join(AB, "ab2_P.db")
SRC = r"C:\Users\AQ28n\AppData\Local\Temp\_ro2.db"
REPO = "ananan28/spf-bench"

con = sqlite3.connect("file:" + DB.replace("\\", "/") + "?mode=ro", uri=True)
st = dict(con.execute("select key, value from settings"))
tmpl, pw = st.get("proxy", ""), st.get("proxy_pass", "")
db_addrs = {r[0].strip().lower() for r in con.execute("select address from addresses")}
con.close()
assert tmpl and pw, "ab2_P.db 里没有可用代理配置"

used = set()
for f in glob.glob(os.path.join(AB, "targets*.json")):
    try:
        for a in json.load(io.open(f, encoding="utf-8")):
            used.add((a if isinstance(a, str) else a.get("addr", "")).strip().lower())
    except Exception as e:
        print("跳过", os.path.basename(f), e)
used |= db_addrs
con = sqlite3.connect("file:" + SRC.replace("\\", "/") + "?mode=ro", uri=True)
rows = [r[0].strip().lower() for r in con.execute("select address from addresses")]
con.close()
free, seen = [], set()
for r in rows:
    if r and r not in used and r not in seen:
        seen.add(r)
        free.append(r)
N = 24
pick = free[:N]
assert len(pick) == N, "新鲜地址不够 %d，只剩 %d" % (N, len(pick))
tfile = os.path.join(AB, "targets_cloud.json")
json.dump(pick, io.open(tfile, "w", encoding="utf-8"), ensure_ascii=False)
targets_json = json.dumps(pick, ensure_ascii=False)
print("新靶池 %d 条 -> %s（已排除所有 targets*.json + 本地结果表地址）" % (N, tfile))

def gh_set(name, value):
    p = subprocess.run(["gh", "secret", "set", name, "--repo", REPO],
                       input=value, text=True, capture_output=True)
    if p.returncode != 0:
        print("!! %s 失败 rc=%d %s" % (name, p.returncode, p.stderr[:200]))
        sys.exit(1)
    print("set ok:", name)

gh_set("PROXY_TMPL", tmpl)
gh_set("PROXY_PASS", pw)
gh_set("TARGETS_JSON", targets_json)
print("全部就绪")

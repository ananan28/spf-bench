import json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
D = os.path.dirname(os.path.abspath(__file__))
SRC = r"C:\Users\AQ28n\Desktop\_1208\ab\targets16.json"
raw = json.load(open(SRC, encoding="utf-8"))
addrs = raw if isinstance(raw, list) else raw.get("targets") or list(raw)
SUF = {"st", "street", "ave", "avenue", "blvd", "dr", "drive", "rd", "ln", "lane", "ct", "pl", "way",
       "ter", "trl", "pkwy", "hwy", "cir", "sq", "loop", "walk", "path", " Aly".strip().lower()}
out = []
for a in addrs:
    if isinstance(a, dict):
        a = a.get("address") or a.get("addr") or ""
    m = re.match(r"^\s*(\d+)\s+([^,]+),\s*([^,]+),\s*([A-Z]{2})\s+(\d{5})", str(a))
    if not m:
        continue
    num, street, city, st, _ = m.groups()
    toks = re.sub(r"[^a-z0-9 ]", " ", street.lower()).split()
    while toks and toks[-1] in SUF:
        break
    slug_street = "-".join(toks)
    out.append("https://www.searchpeoplefree.com/address/%s/%s/%s/%s" % (
        st.lower(), re.sub(r"[^a-z0-9]+", "-", city.lower()).strip("-"), slug_street, num))
uniq = list(dict.fromkeys(out))
json.dump(uniq, open(os.path.join(D, "addr_targets.json"), "w"), indent=0)
print("生成 /address/ 靶 %d 条" % len(uniq))
for u in uniq[:6]:
    print("  ", u)

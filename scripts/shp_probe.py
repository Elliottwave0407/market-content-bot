"""Probe: how a shareholding filing names the institutions above 1%. Prints context names and counts; names only for institution rows, never for persons."""
import sys, re, os, collections; sys.path.insert(0, "scripts"); import shp_detail as d
d.warm()
for a, b in (("01-10-2018", "12-10-2018"), ("10-10-2020", "20-10-2020"), ("10-10-2022", "20-10-2022"), ("10-10-2024", "20-10-2024"), ("05-10-2026", "20-10-2026")):
    j = d.get(f"https://www.nseindia.com/api/corporate-share-holdings-master?index=equities&from_date={a}&to_date={b}", True); j = j if isinstance(j, list) else (j or {}).get("data") or []
    j = [x for x in j if str(x.get("xbrl")).endswith(".xml") and "/-" not in str(x.get("xbrl"))]; k = 0
    for x in j[5::max(1, len(j) // 12)]:
        z = d.get(x["xbrl"]) or ""; F = collections.defaultdict(dict)
        for t, c, v in re.findall(r'<[\w-]+:(\w+)\b[^>]*contextRef="([^"]+)"[^>]*>([^<]*)<', z): F[c][t] = v
        nm = {c: f for c, f in F.items() if any(re.search(r"NameOf", t) for t in f)}; P = collections.Counter(re.sub(r"_?(Context)?\d*[ID]?$", "", c) for c in nm)
        inst = [c for c in nm if re.search(r"Mutual|Alternative|Foreign|Insurance|Bank|Provident|Institution", c)]
        if not inst: continue
        k += 1; print("==", a[-4:], x["symbol"], len(z), dict(P.most_common(14)))
        for c in inst[:3]: print("   ", c, {t: v[:60] for t, v in nm[c].items() if not re.search(r"PermanentAccount|Folio", t)}, "| partner", {t: v for cc in F if cc != c and re.sub(r"[ID]$", "", cc) == re.sub(r"[ID]$", "", c) for t, v in F[cc].items() if "Percentage" in t and "TotalNumberOfShares" in t})
        if k == 2: break

"""Probe: names of the group totals in shareholding filings of 2023 to 2025 (group names only)."""
import sys, re; sys.path.insert(0, "scripts"); import shp_detail as d
d.warm()
for a, b in (("15-01-2023", "20-01-2023"), ("10-10-2024", "20-10-2024"), ("10-04-2025", "20-04-2025")):
    j = d.get(f"https://www.nseindia.com/api/corporate-share-holdings-master?index=equities&from_date={a}&to_date={b}", True); j = j if isinstance(j, list) else (j or {}).get("data") or []; x = [x for x in j if str(x.get("xbrl")).endswith(".xml") and "/-" not in str(x["xbrl"])][7]
    z = d.get(x["xbrl"]) or ""; print("==", a, x["symbol"], len(z))
    for c, v in re.findall(r'<[\w-]+:ShareholdingAsAPercentageOfTotalNumberOfShares\b[^>]*contextRef="([^"]+)"[^>]*>([^<]+)<', z):
        if not re.search(r"\d", c): print("  ", c, v)

"""Read-only probe: does BSE's scrip list give an industry for companies our sector map lacks? Prints counts only."""
import json, sys, requests
sys.path.insert(0, "scripts")
from ci_out import p, publish
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36", "Referer": "https://www.bseindia.com/", "Accept": "application/json, text/plain, */*", "Origin": "https://www.bseindia.com"}
u = "https://api.bseindia.com/BseIndiaAPI/api/ListOfScripData/w?Group=&Scripcode=&industry=&segment=Equity&status=Active"
try:
    r = requests.get(u, headers=H, timeout=60); p("status", r.status_code, "bytes", len(r.content))
    j = r.json(); p("rows", len(j)); p("keys", list(j[0].keys()) if j else None); p("sample", json.dumps(j[:2])[:500])
    sm = json.load(open("store/sector_map/sector_unified.json"))
    none = {v["isin"] for v in sm.values() if v.get("isin") and not v.get("sector")}
    ind = {x.get("ISIN_NUMBER"): x.get("INDUSTRY") for x in j}
    hit = [i for i in none if ind.get(i)]; p("unclassified", len(none), "with BSE industry", len(hit))
    p("industries", len({v for v in ind.values() if v}))
    p("examples", [ind[i] for i in hit[:12]])
except Exception as e: p("failed", repr(e)[:200])
publish()

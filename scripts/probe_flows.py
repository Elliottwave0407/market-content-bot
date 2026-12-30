"""Standalone probe: which public feeds give dated history for promoter trades, bulk/block deals, margin funding, shareholding and order announcements. Counts and field names only."""
import os, sys, json, io, zipfile, time, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from ci_out import p, publish
import nse_results as nse
s = nse.sess(); N = "https://www.nseindia.com/api/"
def g(name, url, ref="https://www.nseindia.com/", params=None):
    try:
        r = s.get(url, params=params, headers={"Referer": ref}, timeout=60)
        try: j = r.json()
        except Exception: p(name, r.status_code, "not json", r.headers.get("content-type"), len(r.content), r.text[:80].replace("\n", " ")); return
        d = j if isinstance(j, list) else j.get("data") or j.get("Table") or j
        p(name, r.status_code, "rows", len(d), "first", json.dumps(d[0] if isinstance(d, list) and d else {k: str(v)[:60] for k, v in list(d.items())[:6]} if isinstance(d, dict) else None)[:900])
    except Exception as e: p(name, "error", repr(e)[:150])
A, Z = "01-08-2025", "31-08-2025"
R = "https://www.nseindia.com/companies-listing/corporate-filings-insider-trading"
g("PIT", N + "corporates-pit", R, {"index": "equities", "from_date": A, "to_date": Z})
g("PIT sme", N + "corporates-pit", R, {"index": "sme", "from_date": A, "to_date": Z})
g("SAST29", N + "corporate-sast-reg29", R, {"index": "equities", "from_date": A, "to_date": Z})
g("PLEDGE", N + "corporate-pledgedata", R, {"index": "equities", "from_date": A, "to_date": Z})
g("SHP", N + "corporate-share-holdings-master", R, {"index": "equities", "from_date": "01-10-2025", "to_date": "31-10-2025"})
RD = "https://www.nseindia.com/report-detail/display-bulk-and-block-deals"
for o in ("bulk_deals", "block_deals", "short_selling"):
    g("HIST " + o, N + "historicalOR/bulk-block-short-deals", RD, {"optionType": o, "from": A, "to": Z})
g("HIST2", N + "historical/bulk-deals", RD, {"from": A, "to": Z})
for d in ("29122026", "14082025"):
    for u in (f"https://nsearchives.nseindia.com/archives/equities/margintrading/mrg_trading_{d}.zip", f"https://nsearchives.nseindia.com/content/equities/mrg_trading_{d}.zip", f"https://nsearchives.nseindia.com/content/equities/margintrading/mrg_trading_{d}.zip"):
        try:
            r = requests.get(u, headers={"User-Agent": "Mozilla/5.0"}, timeout=40); m = r.content[:2] == b"PK"
            p("MTF", u.split("/")[-2], d, r.status_code, len(r.content), "zip" if m else "")
            if m:
                z = zipfile.ZipFile(io.BytesIO(r.content)); t = z.read(z.namelist()[0]).decode("latin1"); p("  ", z.namelist(), t[:700].replace("\n", " | ")); break
        except Exception as e: p("MTF", d, repr(e)[:100])
from bse import BSE
with BSE(download_folder="/tmp") as b:
    f = b.session.get; b.session.get = lambda *a, **k: f(*a, **{**k, "timeout": 90})
    for a, z in (("01/08/2025", "31/08/2025"), ("14/08/2025", "14/08/2025")):
        try: j = b.session.get(f"{b.api_url}/BulkblockDeal/w?fromdt={a}&todt={z}&type=&scripcode=").json().get("Table", []); p("BSE bulk", a, z, len(j), json.dumps(j[0])[:300] if j else "")
        except Exception as e: p("BSE bulk", repr(e)[:120])
    d = dt.datetime(2025, 8, 13)
    for c in ("Company Update", "Insider Trading / SAST", "Corp. Action"):
        try:
            j = b.announcements(page_no=1, from_date=d, to_date=d, category=c); t = j.get("Table", []); p("BSE ann", c, "total", (j.get("Table1") or [{}])[0].get("ROWCNT"), sorted({x.get("SUBCATNAME") or "" for x in t})[:12])
        except Exception as e: p("BSE ann", c, repr(e)[:120])
    try:
        j = b.announcements(page_no=1, from_date=d, to_date=d, category="Company Update", subcategory="Award of Order / Receipt of Order"); p("BSE orders only", (j.get("Table1") or [{}])[0].get("ROWCNT"), [x.get("NEWSSUB", "")[:90] for x in j.get("Table", [])[:3]])
    except Exception as e: p("BSE orders only", repr(e)[:160])
publish()

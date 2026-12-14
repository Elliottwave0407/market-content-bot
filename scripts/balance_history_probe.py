"""Probe: how far back can NSE list half-yearly/annual filings, and do older XBRL files carry balance sheet tags?
Output: store/coverage/balance_history_probe2.json (also printed as annotations). Standalone, read-only on NSE."""
import os, sys, re, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from ci_out import p, publish
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "application/json, text/plain, */*", "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-financial-results"}
S = requests.Session()
try: S.get(H["Referer"], headers={**H, "Accept": "text/html"}, timeout=40)
except Exception: pass
SAMPLES = [("equities", "RELIANCE"), ("equities", "20MICRONS"), ("equities", "TCS"), ("equities", "ACC"), ("equities", "ABB"), ("equities", "AARTIIND")]
TAGS = ["Assets", "Equity", "CurrentAssets", "CurrentLiabilities", "BorrowingsNoncurrent", "LongTermBorrowings", "CashAndCashEquivalents", "TradeReceivablesCurrent", "TradeReceivables", "Inventories", "PropertyPlantAndEquipment", "CashFlowsFromUsedInOperatingActivities"]
out = {}
def get(url):
    for a in range(3):
        try:
            r = S.get(url, headers=H, timeout=50)
            if r.status_code in (401, 403): time.sleep(3); continue
            return r
        except Exception: time.sleep(3)
    return None
for idx, sym in SAMPLES:
    o = {}
    for per in ("Half-Yearly", "Annual", "Quarterly"):
        r = get(f"https://www.nseindia.com/api/corporates-financial-results?index={idx}&symbol={sym}&period={per}")
        try: js = r.json() if r is not None and r.status_code == 200 else None
        except Exception: js = None
        if isinstance(js, dict): js = js.get("data", [])
        if not isinstance(js, list): o[per] = None; continue
        to = sorted({x.get("toDate") for x in js if isinstance(x, dict) and x.get("toDate")}, key=lambda s: time.strptime(s.title(), "%d-%b-%Y"))
        o[per] = {"n": len(js), "oldest": to[:1], "newest": to[-1:], "dates": to[:12]}
        if per in ("Annual", "Half-Yearly") and js:
            ys = [x for x in js if isinstance(x, dict) and x.get("toDate") and time.strptime(x["toDate"].title(), "%d-%b-%Y").tm_year >= 2018]
            ys.sort(key=lambda x: time.strptime(x["toDate"].title(), "%d-%b-%Y"))
            tests = []
            for x in ys:
                u = x.get("xbrl") or ""
                rr = get(u) if u.startswith("http") else None; txt = rr.text if rr is not None and rr.status_code == 200 else ""
                tests.append({"to": x["toDate"], "cons": x.get("consolidated"), "has_xbrl": bool(u), "len": len(txt), "tags": [t for t in TAGS if re.search(r"<[\w\-]+:" + t + r"[\s>]", txt)], "cons_flag": x.get("consolidated")})
            o["xbrl_tests_" + per] = tests
    out[sym] = o
    p(sym, " | ".join("%s %s %s" % (t["to"][3:], "C" if (t["cons"] or "")[:1] == "C" else "S", len(t["tags"])) for t in o.get("xbrl_tests_Annual", [])))
os.makedirs("store/coverage", exist_ok=True)
json.dump(out, open("store/coverage/balance_history_probe2.json", "w"), indent=1)
publish()

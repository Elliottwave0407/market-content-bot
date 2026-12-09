"""Market cap for NSE-only companies (SME and NSE mainboard names that BSE's list does not cover): shares in issue x last price, both from NSE's quote API.
Writes store/mcap/mcap_nse.json {isin: {m: crore, shares, price, n: symbol, asof}} (DRY=1 -> mcap_nse_dry.json). Only fills companies missing from store/mcap/mcap.json; never touches mcap.json. Env: DRY (1), MAXN."""
import os, sys, json, time, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
import nse_results as nr
DRY = (os.environ.get("DRY") or "1") == "1"; MAXN = int(os.environ.get("MAXN") or "0")
OUT = "store/mcap/" + ("mcap_nse_dry.json" if DRY else "mcap_nse.json")
mc = json.load(open("store/mcap/mcap.json"))
led = json.load(open("store/coverage/ledger.json"))["rows"]
try: res = json.load(open(OUT))
except Exception: res = {}
todo = [r for r in led if r.get("sym") and not (mc.get(r["isin"]) or {}).get("m")]
p("missing mcap with an NSE symbol", len(todo), "already filled", len(res), "dry" if DRY else "live")
if MAXN: todo = todo[:MAXN]
today = datetime.date.today().isoformat(); ok = bad = 0; why = {}
for k, r in enumerate(todo):
    sym = r["sym"]
    for att in range(4):
        try:
            resp = nr.sess().get("https://www.nseindia.com/api/quote-equity?symbol=" + sym, headers={"Referer": "https://www.nseindia.com/get-quotes/equity?symbol=" + sym}, timeout=30)
            if resp.status_code != 200: why["http %d" % resp.status_code] = why.get("http %d" % resp.status_code, 0) + 1; nr._S["sess"] = None; time.sleep(2 + att * 2); continue
            j = resp.json(); si = j.get("securityInfo") or {}; pi = j.get("priceInfo") or {}
            sh = si.get("issuedSize"); px = pi.get("lastPrice") or pi.get("close")
            if sh and px: res[r["isin"]] = {"m": round(float(sh) * float(px) / 1e7, 2), "shares": int(sh), "price": float(px), "n": sym, "asof": today}; ok += 1
            else: why["no shares or price"] = why.get("no shares or price", 0) + 1; bad += 1
            break
        except Exception as e: why[type(e).__name__] = why.get(type(e).__name__, 0) + 1; nr._S["sess"] = None; time.sleep(2)
    else: bad += 1
    if k % 100 == 99: json.dump(res, open(OUT, "w"), separators=(",", ":")); p("progress", k + 1, "ok", ok, "bad", bad)
    time.sleep(0.35)
json.dump(res, open(OUT, "w"), separators=(",", ":")); p("end ok", ok, "bad", bad, why, "example", list(res.items())[:2]); publish()

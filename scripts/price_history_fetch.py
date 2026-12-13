"""Daily price history from Upstox (adjusted for splits and bonuses by Upstox), compact JSON per company (12 Dec 2026).
usage: python scripts/price_history_fetch.py OUTDIR [ISIN,ISIN,...|ALL]   env UPSTOX_ANALYTICS_TOKEN
Per company file OUTDIR/<ISIN>.json: {"isin","key","src":"upstox","from","to","n","t":[YYYY-MM-DD..],"o":[],"h":[],"l":[],"c":[],"v":[]}
One call returns up to about 10 years. Never overwrites a file with a shorter history. Read-only API."""
import os, sys, json, gzip, time, datetime as dt, requests
sys.path.insert(0, "scripts")
from ci_out import p, publish
T = os.environ.get("UPSTOX_ANALYTICS_TOKEN", "")
if not T: p("no token in env"); publish(); sys.exit(0)
H = {"Authorization": "Bearer " + T, "Accept": "application/json"}; B = "https://api.upstox.com"
out_dir = sys.argv[1]; want = (sys.argv[2] if len(sys.argv) > 2 else "INE0NT901020").strip()
os.makedirs(out_dir, exist_ok=True)
rows = json.loads(gzip.decompress(requests.get("https://assets.upstox.com/market-quote/instruments/exchange/complete.json.gz", timeout=90).content))
by = {}
for x in rows:
    if x.get("segment") in ("NSE_EQ", "BSE_EQ") and x.get("isin"): by.setdefault(x["isin"], {})[x["segment"]] = x
if want == "ALL":
    L = json.load(open("store/coverage/ledger_v2.json"))["rows"]; isins = [r["isin"] for r in L if r["isin"].startswith("INE")]
else: isins = [s for s in want.split(",") if s]
SH = os.environ.get("SHARD", "")
if SH:
    k_, n_ = [int(z) for z in SH.split("/")]; isins = isins[k_::n_]
today = dt.date.today(); frm = (today - dt.timedelta(days=3650)).isoformat(); ok = skip = bad = 0; t0 = time.time(); budget = float(os.environ.get("BUDGET_MIN") or "50")
for i, isin in enumerate(isins):
    if (time.time() - t0) / 60 > budget: p("budget reached at", i); break
    k = by.get(isin, {}); x = k.get("NSE_EQ") or k.get("BSE_EQ")
    if not x: skip += 1; continue
    f = os.path.join(out_dir, isin + ".json")
    try:
        r = requests.get(f"{B}/v2/historical-candle/{x['instrument_key']}/day/{today.isoformat()}/{frm}", headers=H, timeout=60)
        if r.status_code == 429: time.sleep(5); r = requests.get(r.url, headers=H, timeout=60)
        c = ((r.json().get("data") or {}).get("candles") or []) if r.status_code == 200 else []
        if not c: bad += 1; continue
        c.sort(key=lambda z: z[0])
        d = {"isin": isin, "key": x["instrument_key"], "src": "upstox", "from": c[0][0][:10], "to": c[-1][0][:10], "n": len(c),
             "t": [z[0][:10] for z in c], "o": [round(z[1], 2) for z in c], "h": [round(z[2], 2) for z in c], "l": [round(z[3], 2) for z in c], "c": [round(z[4], 2) for z in c], "v": [int(z[5] or 0) for z in c]}
        try:
            old = json.load(open(f))
            if old.get("n", 0) > d["n"] + 5: bad += 1; p(isin, "new history shorter than stored: kept old"); continue
        except Exception: pass
        json.dump(d, open(f, "w"), separators=(",", ":")); ok += 1
    except Exception as e:
        bad += 1; p(isin, "ERR", repr(e)[:80])
    time.sleep(0.15)
p("price history", len(isins), "asked,", ok, "written,", skip, "not in Upstox,", bad, "failed/empty,", round(time.time() - t0), "s")
publish()

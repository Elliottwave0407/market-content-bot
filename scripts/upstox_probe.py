"""Standalone probe: what does the Upstox Analytics Token give us? Prints status/shape only; never prints the token."""
import os, sys, json, gzip, io, datetime as dt, requests
sys.path.insert(0, "scripts")
from ci_out import p, publish
T = os.environ.get("UPSTOX_ANALYTICS_TOKEN", "")
if not T: p("no token in env"); publish(); sys.exit(0)
H = {"Authorization": "Bearer " + T, "Accept": "application/json"}
B = "https://api.upstox.com"
KEYS = ["NSE_EQ|INE00FF01025", "NSE_EQ|INE548A01028", "NSE_EQ|INE1U6D01014", "BSE_EQ|INE1KI801019", "NSE_EQ|INE002A01018"]
def show(tag, r):
    try: j = r.json()
    except Exception: j = {}
    d = j.get("data")
    p(tag, r.status_code, j.get("status"), (str(j.get("errors"))[:120] if j.get("errors") else ""), (str(d)[:160] if d else ""))
    return j
try:
    show("profile-less ltp", requests.get(B + "/v2/market-quote/ltp", params={"instrument_key": ",".join(KEYS)}, headers=H, timeout=30))
    show("ohlc quote", requests.get(B + "/v2/market-quote/quotes", params={"instrument_key": KEYS[0]}, headers=H, timeout=30))
    to = dt.date.today().isoformat(); fr = (dt.date.today() - dt.timedelta(days=400)).isoformat()
    j = show("daily candles 400d", requests.get(f"{B}/v2/historical-candle/{KEYS[0]}/day/{to}/{fr}", headers=H, timeout=30))
    c = (j.get("data") or {}).get("candles") or []
    p("daily candle rows", len(c), c[:1])
    j = show("30min intraday", requests.get(f"{B}/v2/historical-candle/intraday/{KEYS[0]}/30minute", headers=H, timeout=30))
    show("1min hist 30d", requests.get(f"{B}/v2/historical-candle/{KEYS[0]}/1minute/{to}/{(dt.date.today()-dt.timedelta(days=30)).isoformat()}", headers=H, timeout=30))
    show("market status", requests.get(B + "/v2/market/status/NSE", headers=H, timeout=30))
    r = requests.get("https://assets.upstox.com/market-quote/instruments/exchange/complete.json.gz", timeout=60)
    p("instrument master", r.status_code, len(r.content))
    if r.status_code == 200:
        rows = json.loads(gzip.decompress(r.content)); p("instruments", len(rows), rows[0].get("instrument_key"), sorted(rows[0].keys())[:12])
except Exception as e:
    p("ERR", repr(e)[:150])
publish()

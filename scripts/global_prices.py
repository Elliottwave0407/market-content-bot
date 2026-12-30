"""Daily world prices that move Indian sectors (free Yahoo chart feed) -> store/global/prices.json {name:{date:close}}"""
import sys, os, json, time, requests, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
S = {"crude": "BZ=F", "gas": "NG=F", "gold": "GC=F", "silver": "SI=F", "copper": "HG=F", "aluminium": "ALI=F", "steel_hrc": "HRC=F", "sugar": "SB=F", "cotton": "CT=F", "wheat": "ZW=F", "soyoil": "ZL=F", "usdinr": "INR=X", "dxy": "DX-Y.NYB", "us10y": "^TNX", "sp500": "^GSPC", "nasdaq": "^IXIC", "russell": "^RUT", "semis": "^SOX", "vix": "^VIX", "indiavix": "^INDIAVIX", "nikkei": "^N225", "hangseng": "^HSI", "kospi": "^KS11", "solar": "TAN", "uranium": "URA", "defence_us": "ITA", "defence_eu": "EUAD", "lithium": "LIT", "rareearth": "REMX", "shipping": "BDRY", "biotech": "XBI", "pharma": "PPH", "bitcoin": "BTC-USD"}
fn = "store/global/prices.json"; os.makedirs("store/global", exist_ok=True)
try: O = json.load(open(fn))
except Exception: O = {}
for n, s in S.items():
    for a in range(4):
        try:
            r = requests.get(f"https://query{1 + a % 2}.finance.yahoo.com/v8/finance/chart/{requests.utils.quote(s)}", params={"range": "10y" if len(O.get(n, {})) < 500 else "1mo", "interval": "1d"}, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            j = r.json()["chart"]["result"][0]; q = j["indicators"]["quote"][0]["close"]; off = j["meta"].get("gmtoffset", 0)
            x = {dt.datetime.utcfromtimestamp(t + off).date().isoformat(): round(c, 5) for t, c in zip(j["timestamp"], q) if c}
            O.setdefault(n, {}).update(x); p(n, len(O[n]), max(O[n])); break
        except Exception as e:
            if a == 3: p(n, "FAILED", str(e)[:80])
            time.sleep(3)
json.dump(O, open(fn, "w")); publish()

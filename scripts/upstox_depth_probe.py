"""Standalone probe (12 Dec 2026): how deep and how complete is Upstox daily history for our universe, and is it split/bonus adjusted?
Prints shapes only; never prints the token. Writes store/coverage/upstox_depth_probe.json (small)."""
import os, sys, json, gzip, time, datetime as dt, collections, requests
sys.path.insert(0, "scripts")
from ci_out import p, publish
T = os.environ.get("UPSTOX_ANALYTICS_TOKEN", "")
if not T: p("no token in env"); publish(); sys.exit(0)
H = {"Authorization": "Bearer " + T, "Accept": "application/json"}; B = "https://api.upstox.com"
out = {}
try:
    r = requests.get("https://assets.upstox.com/market-quote/instruments/exchange/complete.json.gz", timeout=90)
    rows = json.loads(gzip.decompress(r.content)); p("instrument rows", len(rows))
    eq = [x for x in rows if x.get("segment") in ("NSE_EQ", "BSE_EQ")]
    p("equity rows", len(eq), "instrument_types", dict(collections.Counter(x.get("instrument_type") for x in eq).most_common(8)))
    by = collections.defaultdict(dict)
    for x in eq:
        if x.get("isin"): by[x["isin"]][x["segment"]] = x
    L = json.load(open("store/coverage/ledger_v2.json"))["rows"]
    c = collections.Counter(); miss = []
    for r_ in L:
        k = by.get(r_["isin"], {})
        key = "both" if len(k) == 2 else ("nse" if "NSE_EQ" in k else ("bse" if "BSE_EQ" in k else "none"))
        c[key] += 1
        if key == "none": miss.append(r_["name"])
    p("our 5,855 companies vs Upstox master", dict(c)); p("sample not in Upstox", miss[:15])
    out["master_cover"] = dict(c); out["not_in_upstox_sample"] = miss[:40]
    # none by segment
    cs = collections.Counter(tuple(r_["seg"]) for r_ in L if r_["isin"] not in by)
    p("not in Upstox by segment", dict(cs)); out["none_by_seg"] = {"|".join(k): v for k, v in cs.items()}
except Exception as e:
    p("master ERR", repr(e)[:150]); by = {}
def key_for(isin):
    k = by.get(isin, {}); x = k.get("NSE_EQ") or k.get("BSE_EQ"); return x["instrument_key"] if x else None
to = dt.date.today().isoformat()
def get(url):
    t0 = time.time(); r = requests.get(url, headers=H, timeout=60); return r, time.time() - t0
def jump(c):
    cl = [(x[0][:10], x[4]) for x in sorted(c, key=lambda x: x[0])]; w = (0, None)
    for i in range(1, len(cl)):
        ch = abs(cl[i][1] / cl[i - 1][1] - 1) if cl[i - 1][1] else 0
        if ch > w[0]: w = (ch, cl[i][0])
    return round(w[0], 3), w[1]
k = key_for("INE002A01018"); p("test key", k)
froms = ["2000-01-01", "2005-01-01", "2010-01-01", "2015-01-01", "2020-01-01", "2022-01-01", "2023-01-01", "2024-01-01", "2025-01-01"]
for tag, mk in (("v2", lambda f: f"{B}/v2/historical-candle/{k}/day/{to}/{f}"), ("v3", lambda f: f"{B}/v3/historical-candle/{k}/days/1/{to}/{f}")):
    for f in froms:
        try:
            r, dt_ = get(mk(f)); j = r.json(); c = (j.get("data") or {}).get("candles") or []
            first = min(x[0][:10] for x in c) if c else None
            err = (j.get("errors") or [{}])[0].get("message") if j.get("errors") else ""
            p(tag, "from", f, r.status_code, "rows", len(c), "first", first, str(err)[:150])
            out[tag + "|" + f] = {"status": r.status_code, "rows": len(c), "first": first, "err": str(err)[:150]}
        except Exception as e: p(tag, f, "ERR", repr(e)[:100])
        time.sleep(0.3)
os.makedirs("store/coverage", exist_ok=True); json.dump(out, open("store/coverage/upstox_depth_probe.json", "w"), indent=0)
publish()

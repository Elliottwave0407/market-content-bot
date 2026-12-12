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
def jump(c):
    cl = [(x[0][:10], x[4]) for x in sorted(c, key=lambda x: x[0])]; w = (0, None)
    for i in range(1, len(cl)):
        ch = abs(cl[i][1] / cl[i - 1][1] - 1) if cl[i - 1][1] else 0
        if ch > w[0]: w = (ch, cl[i][0])
    return round(w[0], 3), w[1]
F10 = (dt.date.today() - dt.timedelta(days=3650)).isoformat()
for nm, isin in {"Reliance (bonus 1:1 Oct 2024)": "INE002A01018", "Bajaj Finance (split+bonus Jun 2025)": "INE296A01032", "Netweb (listed 2023)": "INE0NT901020", "TCS": "INE467B01029", "HDFC Bank (bonus 2019, merger 2023)": "INE040A01034"}.items():
    k = key_for(isin)
    if not k: p(nm, "not in master"); continue
    for ff in (F10, "2018-01-01"):
        r, dt_ = get(f"{B}/v2/historical-candle/{k}/day/{to}/{ff}"); j = r.json(); c = (j.get("data") or {}).get("candles") or []
        err = (j.get("errors") or [{}])[0].get("message") if j.get("errors") else ""
        p(nm, "from", ff, r.status_code, "rows", len(c), "first", min(x[0][:10] for x in c) if c else None, "biggest 1-day move", jump(c) if c else None, str(err)[:80])
        if c: out[nm + "|" + ff] = {"rows": len(c), "jump": jump(c)}
        time.sleep(0.3)
ks = [key_for(r_["isin"]) for r_ in L[:800:10]]; ks = [k for k in ks if k][:60]
t0 = time.time(); ok = 0; rowsn = 0; lim = {}
for k in ks:
    try:
        r = requests.get(f"{B}/v2/historical-candle/{k}/day/{to}/{F10}", headers=H, timeout=60)
        if r.status_code == 200: ok += 1; rowsn += len((r.json().get("data") or {}).get("candles") or [])
        else: lim[r.status_code] = lim.get(r.status_code, 0) + 1
        for h in ("x-ratelimit-limit-second", "x-ratelimit-remaining-second", "retry-after"):
            if h in r.headers: lim[h] = r.headers[h]
    except Exception as e: lim["err"] = repr(e)[:60]
p("throughput", len(ks), "calls", ok, "ok", rowsn, "rows", round(time.time() - t0, 1), "s", lim)
out["throughput"] = {"calls": len(ks), "ok": ok, "rows": rowsn, "secs": round(time.time() - t0, 1), "lim": lim}
os.makedirs("store/coverage", exist_ok=True); json.dump(out, open("store/coverage/upstox_depth_probe.json", "w"), indent=0)
publish()

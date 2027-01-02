"""Nightly top-up of fingod-prices (13 Dec 2026).
usage: python scripts/price_history_update.py FP_DIR [ISIN,ISIN,...|ALL]   env UPSTOX_ANALYTICS_TOKEN
For each company: fetch the last ~45 days. If the overlapping closes agree with what is stored (0.3%) the new days are merged in.
If they disagree (split / bonus / adjustment) or the company is new or short, the full 10 years are re-fetched, because Upstox adjusts history backwards.
Never writes a shorter history over a longer one. Prints a summary only."""
import os, sys, json, gzip, time, datetime as dt, requests
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "scripts")
from ci_out import p, publish
T = os.environ.get("UPSTOX_ANALYTICS_TOKEN", "")
if not T: p("no token in env"); publish(); sys.exit(0)
H = {"Authorization": "Bearer " + T, "Accept": "application/json"}; B = "https://api.upstox.com"
fp = sys.argv[1]; want = (sys.argv[2] if len(sys.argv) > 2 else "ALL").strip(); PD = os.path.join(fp, "prices"); os.makedirs(PD, exist_ok=True)
rows = json.loads(gzip.decompress(requests.get("https://assets.upstox.com/market-quote/instruments/exchange/complete.json.gz", timeout=90).content))
by = {}
for x in rows:
    if x.get("segment") in ("NSE_EQ", "BSE_EQ") and x.get("isin"): by.setdefault(x["isin"], {})[x["segment"]] = x
if want == "ALL":
    L = json.load(open("store/coverage/ledger_v2.json"))["rows"]; isins = [r["isin"] for r in L if r["isin"].startswith("INE")]
else: isins = [s for s in want.split(",") if s]
today = dt.date.today(); t0 = time.time(); BUDGET = float(os.environ.get("BUDGET_MIN") or "50")
def fetch(key, frm):
    for att in range(3):
        try:
            r = requests.get(f"{B}/v2/historical-candle/{key}/day/{today.isoformat()}/{frm}", headers=H, timeout=60)
            if r.status_code == 429: time.sleep(3 + 3 * att); continue
            if r.status_code != 200: return None
            c = ((r.json().get("data") or {}).get("candles") or [])
            c.sort(key=lambda z: z[0]); return c
        except Exception: time.sleep(2)
    return None
def pack(isin, key, c):
    return {"isin": isin, "key": key, "src": "upstox", "from": c[0][0][:10], "to": c[-1][0][:10], "n": len(c), "t": [z[0][:10] for z in c], "o": [round(z[1], 2) for z in c], "h": [round(z[2], 2) for z in c], "l": [round(z[3], 2) for z in c], "c": [round(z[4], 2) for z in c], "v": [int(z[5] or 0) for z in c]}
def one(isin):
    if (time.time() - t0) / 60 > BUDGET: return isin, "budget", None
    k = by.get(isin, {}); x = k.get("NSE_EQ") or k.get("BSE_EQ")
    if not x: return isin, "no_upstox", None
    key = x["instrument_key"]; f = os.path.join(PD, isin + ".json")
    try: old = json.load(open(f))
    except Exception: old = None
    if old and old.get("n", 0) >= 60:
        frm = (today - dt.timedelta(days=45)).isoformat(); c = fetch(key, frm)
        if c is None: return isin, "fetch_failed", None
        if not c: return isin, "unchanged", None
        pos = {t: i for i, t in enumerate(old["t"])}; ov = [(z[0][:10], z[4]) for z in c if z[0][:10] in pos]
        agree = bool(ov) and all(abs(cl / old["c"][pos[t]] - 1) <= 0.003 for t, cl in ov if old["c"][pos[t]])
        if agree:
            m = {t: [old["o"][i], old["h"][i], old["l"][i], old["c"][i], old["v"][i]] for t, i in pos.items()}
            for z in c: m[z[0][:10]] = [round(z[1], 2), round(z[2], 2), round(z[3], 2), round(z[4], 2), int(z[5] or 0)]
            ts = sorted(m)
            if ts == old["t"] and all(m[t] == [old["o"][i], old["h"][i], old["l"][i], old["c"][i], old["v"][i]] for t, i in pos.items()): return isin, "unchanged", None
            d = {"isin": isin, "key": key, "src": "upstox", "from": ts[0], "to": ts[-1], "n": len(ts), "t": ts, "o": [m[t][0] for t in ts], "h": [m[t][1] for t in ts], "l": [m[t][2] for t in ts], "c": [m[t][3] for t in ts], "v": [m[t][4] for t in ts]}
            return isin, "merged", d
        why = "refetch_adjusted"
    else: why = "refetch_new" if not old else "refetch_short"
    c = fetch(key, (today - dt.timedelta(days=3650)).isoformat())
    if not c: return isin, "fetch_failed", None
    d = pack(isin, key, c)
    if old and old.get("n", 0) > d["n"] + 5: return isin, "kept_old_longer", None
    return isin, why, d
import collections
st = collections.Counter(); why = {}
def sweep(L):
    with ThreadPoolExecutor(6) as ex:
        for isin, s, d in ex.map(one, L):
            why[isin] = s
            if d: json.dump(d, open(os.path.join(PD, isin + ".json"), "w"), separators=(",", ":"))
def last(isin):
    try: return json.load(open(os.path.join(PD, isin + ".json")))["to"]
    except Exception: return ""
def from_exchange(L):
    """2 Jan 2027: the newest days come from the exchanges' own daily files in store/prices/d (no questions to anyone). A day is added only if the file's previous close is our last close (0.3%) and the opening is within 10% of it;
    anything else may be a split, a bonus or a gap in our data and goes to the source that adjusts history. Days added here are listed in "x"; the next overlap with that source checks them."""
    import csv, glob
    D = {}; days = sorted({os.path.basename(f)[:10] for f in glob.glob("store/prices/d/*.csv.gz")})[-8:]
    for d in days:
        for e in "NB":
            try:
                for r in csv.reader(gzip.open(f"store/prices/d/{d}_{e}.csv.gz", "rt", encoding="utf-8")):
                    k = (d, e, r[2])
                    if k not in D or float(r[10] or 0) > D[k][5]: D[k] = [float(x or 0) for x in r[5:11]]
            except (OSError, ValueError, IndexError): pass
    n = added = 0
    for i in L:
        f = os.path.join(PD, i + ".json")
        try: o = json.load(open(f))
        except Exception: continue
        if o.get("n", 0) < 60: continue
        e = "N" if str(o.get("key")).startswith("NSE") else "B"; hit = 0
        for d in days:
            r = D.get((d, e, i))
            if d <= o["to"] or not r: continue
            op, hi, lo, cl, pc, vo = r; c0 = o["c"][-1]
            if min(op, hi, lo, cl, pc, c0) <= 0 or not .9 <= op / pc <= 1.1: break
            y = D.get((o["to"], e, i)); same = y and abs(y[3] / pc - 1) < .0006      # the exchange's own close of our last day: if it agrees, our last close only differs because the source takes the last trade, not the official close (up to 3%)
            if abs(pc / c0 - 1) > (.04 if same else .003): break
            for k, v in zip("tohlcv", (d, round(op, 2), round(hi, 2), round(lo, 2), round(cl, 2), int(vo))): o[k].append(v)
            o["to"] = d; o["n"] = len(o["t"]); o["x"] = (o.get("x") or [])[-20:] + [d]; hit += 1
        if hit: json.dump(o, open(f, "w"), separators=(",", ":")); n += 1; added += hit
    p("from the exchange files: companies", n, "days", added)
if want == "ALL":      # only what is missing, the largest companies first: the source refuses a second round of 5,600 questions in one night
    try: mc_ = {k: float(v.get("m") or 0) for k, v in json.load(open("store/mcap/mcap.json")).items()}
    except Exception: mc_ = {}
    ist = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30); e = ist.date() - dt.timedelta(days=1)
    while e.weekday() > 4: e -= dt.timedelta(days=1)
    from_exchange(isins)
    import zlib
    full = isins; audit = {i for i in full if zlib.crc32(i.encode()) % 5 == ist.weekday() % 5}      # a fifth of all companies is compared with the source every night, so each one is checked weekly
    isins = sorted([i for i in full if last(i) < e.isoformat() or i in audit], key=lambda i: (last(i) >= e.isoformat(), -mc_.get(i, 0))); p("day wanted", e, "already there", len(full) - len(isins), "to ask", len(isins))
sweep(isins)
# 2 Jan 2027: the source publishes a day's candles over some minutes. At 03:05 it had none for 520 stocks, among them 267 of the largest, and the scores lost them. So: ask again for the ones left behind, up to three times.
for rnd in range(3):
    lst = {i: last(i) for i in isins if why.get(i) != "no_upstox"}; cnt = collections.Counter(lst.values()); new = max((d for d, n in cnt.items() if d and n >= 50), default="")
    prev = max((d for d, n in cnt.items() if d and d < new and n >= 50), default=""); behind = [i for i, d in lst.items() if d and prev <= d < new or why.get(i) in ("fetch_failed", "budget")]
    p("round", rnd + 1, "newest", new, "behind", len(behind))
    if len(behind) < 60 or (time.time() - t0) / 60 > BUDGET - 12: break
    time.sleep(480); sweep(behind)
st.update(why.values())
idx = {}
for fn in os.listdir(PD):
    if fn.endswith(".json"):
        try: d = json.load(open(os.path.join(PD, fn))); idx[d["isin"]] = [d["from"], d["to"], d["n"]]
        except Exception: pass
json.dump(idx, open(os.path.join(fp, "index.json"), "w"), separators=(",", ":"))
newest = collections.Counter(v[1] for v in idx.values()).most_common(3)
p("price update", len(isins), "asked", dict(st), "files", len(idx), "newest dates", newest, round(time.time() - t0), "s")
# a day on which big companies are missing must not pass as done: the firm clock starts a failed robot once more
try:
    mc = json.load(open("store/mcap/mcap.json")); top = newest[0][0]; miss = [i for i, v in idx.items() if float((mc.get(i) or {}).get("m") or 0) > 10000 and v[1] < top]
    p("large companies without", top, ":", len(miss)); publish()
    if want == "ALL" and len(miss) > 25: sys.exit(1)
except (OSError, ValueError, KeyError): publish()

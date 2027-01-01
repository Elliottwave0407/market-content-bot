"""Sector and sub-sector index store -> store/sector_index/YYYY.csv.gz
Rows per day and group: d,group,den,so,sh,sl,sc,n
  group 'S|<sector>' or 'U|<sector>|<subsector>'; den = sum of mcap weights of constituents that traded; so/sh/sl/sc = sum(weight * (open|high|low|close / previous close - 1)); n = stocks.
Index candles are built later from these sums (close chained; open/high/low relative to the previous index close; high and low are the weighted sums of each stock's own high and low, so they are an outer bound of the index's true intraday range).
Days before 2024-07-01 come from NSE's classic bhavcopy (NSE only; stocks listed today, so it is survivor-biased). Days from 2024-07-01 come from our stored NSE+BSE price files.
Weights are today's market caps; sectors are store/sector_map/sector_unified.json. Stocks with any |move| > 50% in a day are skipped for that day (bad tick or unadjusted split).
Env: FROM_DATE (default 2010-01-01), BUDGET_MIN (default 40), REBUILD=1 recomputes the local-store days."""
import os, sys, io, csv, gzip, json, time, glob, zipfile, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
from price_splits import factor
import requests
from collections import defaultdict
from datetime import datetime, timedelta
ROOT = "store/sector_index"; os.makedirs(ROOT, exist_ok=True)
FROM = os.environ.get("FROM_DATE", "2010-01-01"); BUDGET = float(os.environ.get("BUDGET_MIN", "40")) * 60; T0 = time.time()
CUT = "2024-07-01"; MINCAP = 50
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
SER = {"EQ", "BE", "BZ", "SM", "ST", "SZ"}
u = json.load(open("store/sector_map/sector_unified.json")); mc = json.load(open("store/mcap/mcap.json"))
grp = {}
for v in u.values():
    i = v["isin"]; w = (mc.get(i) or {}).get("m") or 0
    if i and v["sector"] and w >= MINCAP: grp[i] = (w, "S|" + v["sector"], "U|" + v["sector"] + "|" + (v["subsector"] or "Other"))
cnt = defaultdict(int)
for w, s, uu in grp.values(): cnt[uu] += 1
def agg(rows):
    """rows: iterable of (isin,o,h,l,c,pc) -> list of [group,den,so,sh,sl,sc,n]"""
    A = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0, 0]); seen = set()
    for isin, o, h, l, c, pc in rows:
        g = grp.get(isin)
        if not g or isin in seen or pc <= 0 or min(o, h, l, c) <= 0: continue
        pc *= factor(o / pc)      # 1 Jan 2027: the previous close is not adjusted on a split, bonus or demerger day
        x = [o / pc - 1, h / pc - 1, l / pc - 1, c / pc - 1]
        if max(abs(t) for t in x) > 0.5: continue
        seen.add(isin); w = g[0]
        for key in (g[1], g[2]):
            if key[0] == "U" and cnt[key] < 5: continue
            a = A[key]; a[0] += w
            for k in range(4): a[1 + k] += w * x[k]
            a[5] += 1
    return [[k, round(a[0], 2), round(a[1], 4), round(a[2], 4), round(a[3], 4), round(a[4], 4), a[5]] for k, a in A.items()]
DIAG = []
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
def old_day(d):
    url = f"https://nsearchives.nseindia.com/content/historical/EQUITIES/{d.year}/{MON[d.month-1]}/cm{d.day:02d}{MON[d.month-1]}{d.year}bhav.csv.zip"
    r = requests.get(url, headers=UA, timeout=60)
    if len(DIAG) < 6: DIAG.append(f"{d:%Y-%m-%d} {r.status_code} {len(r.content)}B {r.content[:60]!r}"); p("diag", DIAG[-1], url)
    if r.status_code != 200 or r.content[:2] != b"PK": return None
    z = zipfile.ZipFile(io.BytesIO(r.content)); rows = []
    for x in csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode("utf-8", "ignore"))):
        if x.get("SERIES") not in SER or not x.get("ISIN"): continue
        try: rows.append((x["ISIN"], float(x["OPEN"]), float(x["HIGH"]), float(x["LOW"]), float(x["CLOSE"]), float(x["PREVCLOSE"])))
        except Exception: pass
    return rows
def local_day(d):
    rows = []
    for s in ("N", "B"):
        f = f"store/prices/d/{d}_{s}.csv.gz"
        if not os.path.exists(f): continue
        for r in csv.reader(gzip.open(f, "rt")):
            try: rows.append((r[2], float(r[5]), float(r[6]), float(r[7]), float(r[8]), float(r[9])))
            except Exception: pass
    return rows
def load(y):
    f = f"{ROOT}/{y}.csv.gz"
    return [r for r in csv.reader(gzip.open(f, "rt"))] if os.path.exists(f) else []
try:
    try: nodata = set(json.load(open(f"{ROOT}/_nodata.json")))
    except Exception: nodata = set()
    years = {}; have = set()
    for f in glob.glob(f"{ROOT}/[0-9]*.csv.gz"):
        y = os.path.basename(f)[:4]; years[y] = load(y); have |= {r[0] for r in years[y]}
    dirty = set()
    def put(key, res):
        y = key[:4]; years[y] = [r for r in years.get(y, []) if r[0] != key] + [[key] + r for r in res]; dirty.add(y); have.add(key)
    def flush():
        for y in list(dirty):
            rows = sorted(years[y], key=lambda r: (r[0], r[1])); tmp = f"{ROOT}/{y}.csv.gz.tmp"
            with gzip.open(tmp, "wt", encoding="utf-8", newline="") as fh: csv.writer(fh).writerows(rows)
            os.replace(tmp, f"{ROOT}/{y}.csv.gz")
        dirty.clear(); json.dump(sorted(nodata), open(f"{ROOT}/_nodata.json", "w"))
    # 1) days held in our own price store (fast, local)
    ld = sorted({os.path.basename(f)[:10] for f in glob.glob("store/prices/d/*_N.csv.gz")})
    newl = [d for d in ld if d not in have or os.environ.get("REBUILD") == "1"]
    for d in newl:
        res = agg(local_day(d))
        if res: put(d, res)
    flush(); p("local-store days added:", len(newl))
    # 2) older days from NSE's classic bhavcopy
    start = datetime.strptime(FROM, "%Y-%m-%d"); end = datetime.strptime(CUT, "%Y-%m-%d") - timedelta(days=1)
    days = []; d = end
    while d >= start:
        if d.weekday() < 5: days.append(d)
        d -= timedelta(days=1)
    todo = [d for d in days if f"{d:%Y-%m-%d}" not in have and f"{d:%Y-%m-%d}" not in nodata]
    p("old days to fetch:", len(todo), "| stored days:", len(have))
    got = 0; errs = 0; empties = 0
    for i, d in enumerate(todo):
        if time.time() - T0 > BUDGET: break
        key = f"{d:%Y-%m-%d}"
        try: rows = old_day(d)
        except Exception as e:
            errs += 1; p("error", key, type(e).__name__, repr(e)[:60])
            if errs > 15 and got == 0: break
            continue
        if not rows:
            empties += 1
            if got == 0 and empties >= 30: p("first 30 old days all empty: the old-format URL is not serving; stopping without remembering them"); break
            if got > 0: nodata.add(key)
        else:
            res = agg(rows)
            if res: put(key, res); got += 1
        if (i + 1) % 40 == 0: flush()
        time.sleep(0.2)
    flush()
    left = len([1 for d in todo if f"{d:%Y-%m-%d}" not in have and f"{d:%Y-%m-%d}" not in nodata])
    p("old days stored:", got, "| left:", left, "| holidays remembered:", len(nodata), "| errors:", errs)
    open(f"{ROOT}/_more.flag", "w").write("1" if (left and got) else "0")
except Exception:
    p("ERROR", traceback.format_exc()[-700:])
publish()

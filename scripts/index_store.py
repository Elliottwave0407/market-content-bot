"""Index history store: NSE all-index closing file for every trading day -> store/indices/YYYY.csv.gz
Columns: d,name,o,h,l,c,pe,pb   (Nifty 50, sector and broad indices, ~130 per day). Resumes, newest first; holidays remembered in store/indices/_nodata.json.
Env: FROM_DATE (default 2015-01-01), BUDGET_MIN (default 40). Read-only on the exchange; posts nothing."""
import os, sys, io, csv, gzip, json, time, glob, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
import requests
from datetime import datetime, timedelta
ROOT = "store/indices"; os.makedirs(ROOT, exist_ok=True)
FROM = os.environ.get("FROM_DATE", "2015-01-01"); BUDGET = float(os.environ.get("BUDGET_MIN", "40")) * 60; T0 = time.time()
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
def num(x):
    try: return float(str(x).replace(",", "")) if str(x).strip() not in ("", "-") else ""
    except Exception: return ""
def day(d):
    r = requests.get(f"https://nsearchives.nseindia.com/content/indices/ind_close_all_{d:%d%m%Y}.csv", headers=UA, timeout=40)
    if r.status_code != 200 or b"Index Name" not in r.content[:300]: return None
    out = []
    for x in csv.DictReader(io.StringIO(r.content.decode("utf-8", "ignore"))):
        c = num(x.get("Closing Index Value"))
        if c == "" or not x.get("Index Name"): continue
        out.append([f"{d:%Y-%m-%d}", x["Index Name"].strip(), num(x.get("Open Index Value")), num(x.get("High Index Value")), num(x.get("Low Index Value")), c, num(x.get("P/E")), num(x.get("P/B"))])
    return out
def load(y):
    f = f"{ROOT}/{y}.csv.gz"
    return [r for r in csv.reader(gzip.open(f, "rt"))] if os.path.exists(f) else []
try:
    try: nodata = set(json.load(open(f"{ROOT}/_nodata.json")))
    except Exception: nodata = set()
    years = {}; have = set()
    for f in glob.glob(f"{ROOT}/[0-9]*.csv.gz"):
        y = os.path.basename(f)[:4]; years[y] = load(y); have |= {r[0] for r in years[y]}
    start = datetime.strptime(FROM, "%Y-%m-%d"); end = datetime.utcnow() + timedelta(hours=5, minutes=30)
    days = []; d = start
    while d.date() <= end.date():
        if d.weekday() < 5: days.append(d)
        d += timedelta(days=1)
    days.sort(reverse=True)
    todo = [d for d in days if f"{d:%Y-%m-%d}" not in have and f"{d:%Y-%m-%d}" not in nodata]
    p("days to fetch:", len(todo), "| stored days:", len(have), "| holidays remembered:", len(nodata))
    got = 0; dirty = set(); errs = 0
    def flush():
        for y in dirty:
            rows = sorted(years[y], key=lambda r: (r[0], r[1])); tmp = f"{ROOT}/{y}.csv.gz.tmp"
            with gzip.open(tmp, "wt", encoding="utf-8", newline="") as fh: csv.writer(fh).writerows(rows)
            os.replace(tmp, f"{ROOT}/{y}.csv.gz")
        dirty.clear(); json.dump(sorted(nodata), open(f"{ROOT}/_nodata.json", "w"))
    for i, d in enumerate(todo):
        if time.time() - T0 > BUDGET: break
        key = f"{d:%Y-%m-%d}"
        try: rows = day(d)
        except Exception as e:
            errs += 1; p("error", key, type(e).__name__, repr(e)[:60])
            if errs > 15 and got == 0: break
            continue
        if not rows:
            if (datetime.utcnow() + timedelta(hours=5, minutes=30)).date() - d.date() > timedelta(days=1): nodata.add(key)
        else:
            years.setdefault(key[:4], []).extend(rows); dirty.add(key[:4]); have.add(key); got += 1
        if (i + 1) % 40 == 0: flush()
        time.sleep(0.2)
    flush()
    left = len([1 for d in todo if f"{d:%Y-%m-%d}" not in have and f"{d:%Y-%m-%d}" not in nodata])
    p("fetched days:", got, "| still to fetch:", left, "| errors:", errs)
    open(f"{ROOT}/_more.flag", "w").write("1" if (left and got) else "0")
except Exception:
    p("ERROR", traceback.format_exc()[-700:])
publish()

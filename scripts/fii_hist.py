"""Institution flows, full history, official and free.
fpi:  NSDL daily FPI equity purchases and sales (stock exchange route and primary market) -> store/fii_dii/fpi_daily.jsonl
part: NSE daily futures and options positions by client type (Client, DII, FII, Pro) -> store/fii_dii/participant_oi.jsonl.gz
python scripts/fii_hist.py [START]   resumable."""
import os, sys, re, json, gzip, time, csv, io, calendar, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
START = dt.date.fromisoformat(sys.argv[1] if len(sys.argv) > 1 else "2018-01-01"); TODAY = (dt.datetime.utcnow() + dt.timedelta(hours=5.5)).date(); D = "store/fii_dii"; os.makedirs(D, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "text/html,*/*"}
S = requests.Session(); S.headers.update(UA); U = "https://www.fpi.nsdl.co.in/web/Reports/Archive.aspx"
F = f"{D}/fpi_daily.jsonl"; R = {}
if os.path.exists(F):
    for l in open(F): x = json.loads(l); R[x["d"]] = x
num = lambda s: (-1 if "(" in s else 1) * float(re.sub(r"[^\d.]", "", s) or 0)
strip = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))
def month(y, m):
    last = min(dt.date(y, m, calendar.monthrange(y, m)[1]), TODAY); t = S.get(U, timeout=60).text
    hid = {n: (re.search(rf'id="{n}" value="([^"]*)"', t) or [None, ""])[1] for n in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION")}; ds = last.strftime("%d-%b-%Y")
    x = strip(S.post(U, data={**hid, "__EVENTTARGET": "btnSubmit1", "__EVENTARGUMENT": "", "hdnDate": ds, "txtDate": ds, "HdnValexceldata": "", "hdnFlag": ""}, headers={"Referer": U}, timeout=90).text); n = 0
    N = r"(\(?-?[\d,]+\.\d+\)?)"
    for q in re.finditer(rf"(\d{{2}}-[A-Z][a-z]{{2}}-\d{{4}}) Equity Stock Exchange {N} {N} {N} {N} (?:Rs\.?\s?([\d.]+) )?Primary market & others {N} {N} {N}", x):
        d = dt.datetime.strptime(q[1], "%d-%b-%Y").date().isoformat(); R[d] = {"d": d, "buy": num(q[2]), "sell": num(q[3]), "net": num(q[4]), "pri": num(q[9]), "inr": float(q[6]) if q[6] else None}; n += 1
    return n
y, m = START.year, START.month; miss = []
have = {k[:7] for k in R}
while (y, m) <= (TODAY.year, TODAY.month):
    k = f"{y}-{m:02d}"
    if k not in have or (y, m) >= ((TODAY - dt.timedelta(days=8)).year, (TODAY - dt.timedelta(days=8)).month):
        n = 0
        for a in range(3):
            try: n = month(y, m)
            except Exception: n = 0
            if n: break
            time.sleep(3)
        if not n: miss.append(k)
        time.sleep(0.4)
    m += 1
    if m > 12: y, m = y + 1, 1
with open(F, "w") as f:
    for k in sorted(R): f.write(json.dumps(R[k]) + "\n")
p("FPI days", len(R), min(R) if R else "", max(R) if R else "", "months without data", miss)
G = f"{D}/participant_oi.jsonl.gz"; O = {}
if os.path.exists(G):
    for l in gzip.open(G, "rt"): x = json.loads(l); O[x["d"]] = x
S2 = requests.Session(); S2.headers.update({**UA, "Referer": "https://www.nseindia.com/"})
def day(d):
    for a in range(3):
        try:
            r = S2.get(f"https://nsearchives.nseindia.com/content/nsccl/fao_participant_oi_{d:%d%m%Y}.csv", timeout=40)
            if r.status_code == 404: return d, None
            if r.status_code == 200:
                L = list(csv.reader(io.StringIO(r.text))); h = next(i for i, x in enumerate(L) if x and x[0].strip().lower().startswith("client type")); H = [c.strip() for c in L[h]]; o = {"d": d.isoformat()}
                for x in L[h + 1:]:
                    if x and x[0].strip() in ("Client", "DII", "FII", "Pro"): o[x[0].strip()] = [int(float((c or "0").replace(",", "").strip() or 0)) for c in x[1:13]]
                return d, o if len(o) == 5 else None
        except Exception: time.sleep(2 * (a + 1))
    return d, "ERR"
days = []; d = START
while d < TODAY:
    if d.weekday() < 5 and d.isoformat() not in O: days.append(d)
    d += dt.timedelta(days=1)
err = none = 0
with ThreadPoolExecutor(5) as ex:
    for d, o in ex.map(day, days):
        if o == "ERR": err += 1
        elif o is None: none += 1
        else: O[o["d"]] = o
with gzip.open(G, "wt") as f:
    for k in sorted(O): f.write(json.dumps(O[k], separators=(",", ":")) + "\n")
p("position days", len(O), min(O), max(O), "holidays or missing", none, "errors", err); publish()

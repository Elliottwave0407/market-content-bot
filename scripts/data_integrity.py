"""Data integrity guard (3 Dec 2026). usage: python3 scripts/data_integrity.py [--save]
Why: on 3 Dec a market-cap snapshot lost 1,970 companies (one BSE group timed out and the file was overwritten) and 794 posted-result rows were found holding another
company's numbers. This runs daily (and at every status check) and fails loudly. Checks:
  1. nothing we hold has shrunk against the last good baseline (store/_integrity/baseline.json; the baseline only ever moves up)
  2. market-cap file has the big BSE groups (A, B, X) and at least 95% of the baseline
  3. every posted-result row's stored company matches its caption, and no stub row carries numbers or a verdict
  3b. stale-store rule (5 Dec 2026): the result, concall and presentation stores must have grown within 10 days in a result season (10 Jan-20 Feb, 10 Apr-31 May, 10 Jul-20 Aug, 10 Oct-20 Nov) or 45 days out of season; a store that sits still looks healthy, so this is how a stuck engine is caught
  4. every annual-report deep file and (if the data repo is present) every company page loads as JSON
Exit 1 on any failure. --save writes the new baseline only when all checks pass."""
import sys, os, json, glob, datetime
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
S = os.path.join(ROOT, "store")
BASE = os.path.join(S, "_integrity", "baseline.json")
DATA = os.environ.get("DATA_DIR", "/home/claude/fingod-company-data")

def lines(pattern):
    n = 0
    for f in glob.glob(os.path.join(S, pattern)):
        with open(f, "rb") as fh: n += sum(1 for _ in fh)
    return n

def count_now():
    c = {}
    for k, pat in {"results_if rows": "results_if/numbers.jsonl", "results_bse rows": "results_bse/numbers.jsonl", "results_hist rows": "results_hist/numbers.jsonl",
                   "result posts": "results/*.jsonl", "concall facts rows": "concall_facts*/*.jsonl", "presentation facts rows": "ppt_facts/*.jsonl",
                   "esm bse events": "esm_history/*.json"}.items():
        c[k] = lines(pat)
    c["annual report deep files"] = len(glob.glob(os.path.join(S, "annual_report_deep", "INE*.json")))
    try: c["market-cap companies"] = len(json.load(open(os.path.join(S, "mcap", "mcap.json"))))
    except Exception: c["market-cap companies"] = 0
    return c

problems = []; notes = []
now = count_now()
try: base = json.load(open(BASE))
except Exception: base = {}
for k, v in now.items():
    b = base.get(k)
    tol = 0.05 if k == "market-cap companies" else 0.02
    if b and v < b * (1 - tol): problems.append(f"{k} shrank: {v:,} now vs {b:,} at the last good check")
notes.append(", ".join(f"{k} {v:,}" for k, v in now.items()))

# 3b. stale-store rule: baseline["_grew"][store] = [last row count, date the count last changed]
TODAY = datetime.date.today()
def in_season(d):
    return any((d.month, d.day) >= a and (d.month, d.day) <= b for a, b in (((1, 10), (2, 20)), ((4, 10), (5, 31)), ((7, 10), (8, 20)), ((10, 10), (11, 20))))
LIMIT = 10 if in_season(TODAY) else 45
grew = dict(base.get("_grew") or {})
for k in ("results_if rows", "results_bse rows", "concall facts rows", "presentation facts rows"):
    prev = grew.get(k)
    if not prev or prev[0] != now.get(k): grew[k] = [now.get(k), TODAY.isoformat()]; continue
    age = (TODAY - datetime.date.fromisoformat(prev[1])).days
    if age > LIMIT: problems.append(f"{k} has not grown for {age} days (limit {LIMIT} days{' - result season' if LIMIT == 10 else ''}): its engine may be stuck")

try:
    mc = json.load(open(os.path.join(S, "mcap", "mcap.json")))
    gs = {}
    for v in mc.values(): gs[v.get("g")] = gs.get(v.get("g"), 0) + 1
    for g, least in (("A", 500), ("B", 1000), ("X", 800)):
        if gs.get(g, 0) < least: problems.append(f"market-cap file is missing BSE group {g} ({gs.get(g, 0)} rows, expected {least}+)")
    if sum(1 for v in mc.values() if v.get("stale")): notes.append(f"market-cap rows carried over from an earlier snapshot: {sum(1 for v in mc.values() if v.get('stale'))}")
except Exception as e:
    problems.append(f"market-cap file unreadable: {type(e).__name__}")

mism = bad_stub = 0; ex = []
for f in sorted(glob.glob(os.path.join(S, "results", "*.jsonl"))):
    for l in open(f, encoding="utf-8"):
        l = l.strip()
        if not l: continue
        try: r = json.loads(l)
        except Exception: continue
        cap = r.get("caption") or ""; nm = (r.get("name") or "").strip()
        if r.get("key", "").startswith("stale|"):
            if r.get("verdict") or r.get("quarters"): bad_stub += 1
        elif not (nm and cap.startswith(nm[:12])):
            mism += 1
            if len(ex) < 3: ex.append(f"{r.get('key')} holds '{nm}' but caption starts '{cap[:30]}'")
if mism: problems.append(f"{mism} posted-result rows hold another company's name or numbers, e.g. {ex}")
if bad_stub: problems.append(f"{bad_stub} stub rows carry numbers or a verdict")

bad = 0
for f in glob.glob(os.path.join(S, "annual_report_deep", "INE*.json")):
    try: json.load(open(f))
    except Exception: bad += 1
if bad: problems.append(f"{bad} annual-report deep files do not load")
pages = sorted(glob.glob(os.path.join(DATA, "pages", "INE*.json")))
if pages:
    bp = 0
    for f in pages:
        try: json.load(open(f))
        except Exception: bp += 1
    if bp: problems.append(f"{bp} company pages do not load")
    now["company pages"] = len(pages)
    b = base.get("company pages")
    if b and len(pages) < b * 0.98: problems.append(f"company pages shrank: {len(pages):,} vs {b:,}")

# 5. silence rule (12 Dec 2026): the BSE result filings list (feeds the ledger and the SME / BSE-only result reader) stopped at 4 Nov unnoticed for 5 weeks.
# Its newest filing must be at most 6 days old (weekends and holidays included).
try:
    newest = ""
    for l in open(os.path.join(S, "result_events", "bse_raw.jsonl"), encoding="utf-8"):
        k = l.find('"filed": "')
        if k >= 0: newest = max(newest, l[k + 10:k + 20])
    if newest:
        age = (datetime.date.today() - datetime.date.fromisoformat(newest)).days
        if age > 6: problems.append(f"BSE result filings list is stale: newest filing {newest} ({age} days old); dispatch bse-result-events.yml")
        notes.append(f"BSE result filings newest {newest} ({age} days old)")
except FileNotFoundError:
    problems.append("BSE result filings list is missing")

print("INTEGRITY", "FAIL" if problems else "OK"); print(notes[0])
for n in notes[1:]: print("note:", n)
for p in problems: print("PROBLEM:", p)
if "--save" in sys.argv and not problems:
    os.makedirs(os.path.dirname(BASE), exist_ok=True)
    merged = {k: max(v, base.get(k, 0)) for k, v in now.items()}; merged["_grew"] = grew
    json.dump(merged, open(BASE, "w"), indent=1)
    print("baseline saved")
sys.exit(1 if problems else 0)

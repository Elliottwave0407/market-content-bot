"""Full quarterly result history from NSE (2017 on), consolidated when there is one, else standalone. No AI. python scripts/results_deep.py SHARD/OF
Per symbol: list every quarterly filing, read the XBRL, keep sales, cost of goods, staff cost, other costs, interest, depreciation, tax, profit, paid-up capital, plus last year's same quarter when the file carries it.
Output store/results_full/s<SHARD>.jsonl.gz (one line per filing) and _done_<SHARD>.json. Resumable. Env: BUDGET_MIN (150), WORKERS (5), MAXN, QFROM (2017-06-30), QTO (2024-12-31)."""
import os, sys, re, json, gzip, time, csv, io
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from ci_out import p, publish
SH, OF = map(int, sys.argv[1].split("/")); BUDGET = float(os.environ.get("BUDGET_MIN") or "150"); W = int(os.environ.get("WORKERS") or "5"); MAXN = int(os.environ.get("MAXN") or "0"); T0 = time.time()
QF = datetime.fromisoformat(os.environ.get("QFROM") or "2017-06-30"); QT = datetime.fromisoformat(os.environ.get("QTO") or "2024-12-31")
D = "store/results_full"; os.makedirs(D, exist_ok=True); FN = f"{D}/s{SH:02d}.jsonl.gz"; DN = f"{D}/_done_{SH:02d}.json"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9", "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-financial-results"}
S = requests.Session(); S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=20))
def warm():
    try: S.get(H["Referer"], headers={**H, "Accept": "text/html"}, timeout=40)
    except Exception: pass
warm()
def pd(s):
    for f in ("%d-%b-%Y", "%d-%B-%Y"):
        try: return datetime.strptime((s or "").title(), f)
        except Exception: pass
T = {"rev": ["RevenueFromOperations", "InterestEarned", "OperatingIncome", "RevenueOnInvestments"], "oi": ["OtherIncome"], "inc": ["Income"], "rm": ["CostOfMaterialsConsumed"], "stk": ["PurchasesOfStockInTrade"], "chg": ["ChangesInInventoriesOfFinishedGoodsWorkInProgressAndStockInTrade"],
     "emp": ["EmployeeBenefitExpense", "EmployeesCost"], "oth": ["OtherExpenses"], "fin": ["FinanceCosts", "InterestExpended"], "dep": ["DepreciationDepletionAndAmortisationExpense"], "exp": ["Expenses", "OperatingExpenses"], "exc": ["ExceptionalItemsBeforeTax", "ExceptionalItems"],
     "pbt": ["ProfitBeforeTax", "ProfitLossFromOrdinaryActivitiesBeforeTax", "ProfitLossBeforeTax", "ProfitOrLossBeforeTax"], "tax": ["TaxExpense"], "pat": ["ProfitLossForPeriod", "ProfitLossForThePeriod", "ProfitLossForPeriodFromContinuingOperations", "ProfitLossFromOrdinaryActivitiesAfterTax", "ProfitLossAfterTaxAndExtraordinaryItems", "ProfitLossAfterTax", "ProfitOrLossAfterTax"], "par": ["ProfitOrLossAttributableToOwnersOfParent"],
     "cap": ["PaidUpValueOfEquityShareCapital"], "fv": ["FaceValueOfEquityShareCapital"], "prov": ["ProvisionsOtherThanTaxAndContingencies"], "gnpa": ["PercentageOfGrossNpa"]}
iso = lambda s: datetime.fromisoformat(s.strip()[:10])
def read(txt, end):
    ctx = {}
    for m in re.finditer(r"<(?:\w+:)?context\s+id=\"([^\"]+)\"(.*?)</(?:\w+:)?context>", txt, re.S):
        a = re.search(r"startDate>([^<]+)<", m.group(2)); b = re.search(r"endDate>([^<]+)<", m.group(2))
        if a and b and "explicitMember" not in m.group(2) and "typedMember" not in m.group(2):
            try: ctx[m.group(1)] = (iso(a.group(1)), iso(b.group(1)))
            except Exception: pass
    V = {}
    for m in re.finditer(r"<(?:[\w\-]+:)([A-Za-z0-9_]+)\s[^>]*contextRef=\"([^\"]+)\"[^>]*>([^<]*)<", txt):
        try: V.setdefault(m.group(2), {}).setdefault(m.group(1), float(m.group(3)))
        except Exception: pass
    def col(e):
        c = [k for k, (a, b) in ctx.items() if b == e and 75 <= (b - a).days <= 100 and k in V]
        if not c and e == end and 'OneD' in V and 'OneD' not in ctx: c = ['OneD']      # files before 2022 use OneD (this quarter) without defining its dates
        if not c: return None
        v = V['OneD'] if 'OneD' in c else V[c[0]]; o = {}      # OneD is always the single quarter; FourD (year to date) sometimes carries the quarter's dates
        for k, names in T.items():
            for n in names:
                if n in v: o[k] = v[n] if k in ("fv", "gnpa") else round(v[n] / 1e7, 3); break
        return o if o.get("rev") is not None or o.get("pat") is not None else None
    cur = col(end); prev = None
    for a, b in ctx.values():
        if 355 <= (end - b).days <= 375 and 75 <= (b - a).days <= 100: prev = col(b); break
    return cur, prev
def get(u, js=False):
    for a in range(4):
        try:
            r = S.get(u, headers=H, timeout=60)
            if r.status_code == 200: return r.json() if js else r.text
            if r.status_code == 404: return None
            if r.status_code in (401, 403): warm()
        except Exception: pass
        time.sleep(2 * (a + 1))
    return None
if os.environ.get("SRC") == "if":      # integrated filings (2025 on) already listed in results_if: read cost of goods and the rest for the quarter column
    FN = f"{D}/if{SH:02d}.jsonl.gz"; seen = set(); old = []
    if os.path.exists(FN):
        for l in gzip.open(FN, "rt", encoding="utf-8"): old.append(l); seen.add(json.loads(l)["u"])
    pick = {}
    for l in open("store/results_if/numbers.jsonl", encoding="utf-8"):
        r = json.loads(l); con = str(r.get("cons")).lower().startswith("cons"); e = pd(r["to"])
        if not r.get("xbrl") or not e: continue
        k = (r["isin"], e)
        if k not in pick or (con and not pick[k][1]): pick[k] = (r, con)
    todo = [(k, v) for i, (k, v) in enumerate(sorted(pick.items(), key=lambda z: (z[0][0] or "", z[0][1]))) if i % OF == SH and v[0]["xbrl"] not in seen]
    todo = todo[:MAXN] if MAXN else todo
    p("integrated shard", SH, "todo", len(todo)); new = []; bad = 0
    def one(z):
        (isin, e), (r, con) = z; t = get(r["xbrl"])
        if not t: return None
        c, pv = read(t, e); return json.dumps({"sym": r.get("sym"), "isin": isin, "to": e.date().isoformat(), "cons": con, "filed": r.get("filed"), "u": r["xbrl"], "n": c, "p": pv}, separators=(",", ":")) + "\n"
    with ThreadPoolExecutor(W) as ex:
        for i in range(0, len(todo), 200):
            if (time.time() - T0) / 60 > BUDGET: p("budget reached"); break
            for x in ex.map(one, todo[i:i + 200]):
                if x: new.append(x)
                else: bad += 1
            if i % 1000 == 0: p("progress", i + 200, "failed", bad, f"{(time.time() - T0) / 60:.0f} min")
    with gzip.open(FN, "wt", encoding="utf-8") as f: f.writelines(old); f.writelines(new)
    p("end integrated shard", SH, "rows", len(old) + len(new), "failed", bad, "with quarter column", sum(1 for x in new if json.loads(x)["n"])); publish(); sys.exit(0)
syms = []
for idx, url in (("equities", "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"), ("sme", "https://nsearchives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv")):
    t = get(url) or ""
    for row in csv.DictReader(io.StringIO(t)):
        row = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
        if row.get("SYMBOL"): syms.append((idx, row["SYMBOL"], row.get("ISIN NUMBER", "")))
if len(syms) < 1500: p("symbol list short", len(syms)); sys.exit(1)
syms = [x for i, x in enumerate(sorted(syms, key=lambda z: z[1])) if i % OF == SH]
VER = 3
try: done = json.load(open(DN))
except Exception: done = {}
if done.get("_v") != VER: done = {"_v": VER}      # rows read by an older reader are read again
old = [l for l in gzip.open(FN, "rt", encoding="utf-8")] if len(done) > 1 and os.path.exists(FN) else []
todo = [x for x in syms if x[1] not in done]; todo = todo[:MAXN] if MAXN else todo
p("shard", SH, "symbols", len(syms), "todo", len(todo)); new = []; bad = nox = 0; WHY = [0]
def save():
    with gzip.open(FN, "wt", encoding="utf-8") as f: f.writelines(old); f.writelines(new)
    json.dump(done, open(DN, "w"))
with ThreadPoolExecutor(W) as ex:
    for i, (idx, sym, isin) in enumerate(todo):
        if (time.time() - T0) / 60 > BUDGET: p("budget reached"); break
        js = get(f"https://www.nseindia.com/api/corporates-financial-results?index={idx}&symbol={requests.utils.quote(sym)}&period=Quarterly", True)
        if js is None: bad += 1; continue
        js = js if isinstance(js, list) else js.get("data", []) if isinstance(js, dict) else []
        best = {}
        for x in js:
            e = pd(x.get("toDate"))
            if not e or not QF <= e <= QT or not (x.get("xbrl") or "").endswith(".xml"): nox += bool(e and QF <= e <= QT); continue
            con = "non" not in (x.get("consolidated") or x.get("cons") or "").lower() and "consol" in (x.get("consolidated") or x.get("cons") or "").lower()
            f = x.get("filingDate") or x.get("broadCastDate") or x.get("exchdisstime") or ""
            k = (e, con)
            if k not in best or (pd(f[:11]) or QT) < (pd(best[k][1][:11]) or QT): best[k] = (x["xbrl"], f)      # first filing of that quarter
        q = {}
        for (e, con), v in best.items():
            if e not in q or con: q[e] = (con, *v)
        def one(z):
            e, (con, u, f) = z; t = get(u)
            if not t: return None
            c, pv = read(t, e); return json.dumps({"sym": sym, "isin": isin, "to": e.date().isoformat(), "cons": con, "filed": f, "n": c, "p": pv}, separators=(",", ":")) + "\n" if c else None
        r = list(ex.map(one, sorted(q.items()))); got = [z for z in r if z]; new += got; bad += len(r) - len(got); done[sym] = len(got)
        if len(got) < len(r) and WHY[0] < 8: WHY[0] += 1; e0 = [e.date().isoformat() for (e, _), z in zip(sorted(q.items()), r) if not z]; p(sym, 'unread quarters', e0[:12])
        if i % 40 == 39: save(); p("progress", i + 1, "rows", len(new), "unread", bad, "no xbrl", nox, f"{(time.time() - T0) / 60:.0f} min")
save(); p("end shard", SH, "symbols done", len(done), "of", len(syms), "rows", len(old) + len(new), "unread", bad, "without xbrl", nox)
if new: p("sample", new[0].strip()[:700])
publish()

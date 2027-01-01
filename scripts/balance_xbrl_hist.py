"""Balance sheet and cash flow history for NSE companies from the ANNUAL results XBRL filings (NSE corporates-financial-results, period=Annual).
Each annual file carries two year-ends (this year and last year), so the files for FY23 and FY24 give March FY22, FY23 and FY24 (March FY25 and FY26 come from balance_xbrl.py).
No AI: tags are read from the XBRL file. INR crore. Per (isin, period) consolidated is preferred, then standalone. Resumable per symbol, never shrinks.
Output: store/balance_hist/numbers.jsonl (store/balance_hist_dry when DRY=1). Env: DRY, MAXN (symbols), BUDGET_MIN, WORKERS, ONLY (comma separated symbols), FROM (earliest filing period end, default 2023-01-01)."""
import os, sys, re, json, time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from ci_out import p, publish
import store
DRY = (os.environ.get("DRY") or "1") == "1"; MAXN = int(os.environ.get("MAXN") or "0"); BUDGET = float(os.environ.get("BUDGET_MIN") or "150"); WORKERS = int(os.environ.get("WORKERS") or "4"); T0 = time.time()
FROM = datetime.fromisoformat(os.environ.get("FROM") or "2023-01-01"); ONLY = [x for x in (os.environ.get("ONLY") or "").split(",") if x]
OUT = os.path.join(store.ROOT, "balance_hist_dry" if DRY else (os.environ.get("OUT_NAME") or "balance_hist")); os.makedirs(OUT, exist_ok=True)
NUM = os.path.join(OUT, "numbers.jsonl"); STATE = os.path.join(OUT, "_done.json")
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "application/json, text/plain, */*", "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-financial-results"}
S = requests.Session()
def warm():
    try: S.get(H["Referer"], headers={**H, "Accept": "text/html"}, timeout=40)
    except Exception: pass
warm()
BS = {"assets": "Assets", "equity": "Equity", "equity_parent": "EquityAttributableToOwnersOfParent", "current_assets": "CurrentAssets", "current_liabilities": "CurrentLiabilities",
      "borrowings_noncurrent": "BorrowingsNoncurrent", "borrowings_current": "BorrowingsCurrent", "borrowings": "Borrowings", "cash": "CashAndCashEquivalents",
      "other_bank_balances": "BankBalanceOtherThanCashAndCashEquivalents", "trade_receivables": "TradeReceivablesCurrent", "trade_payables": "TradePayablesCurrent",
      "inventories": "Inventories", "ppe": "PropertyPlantAndEquipment", "cwip": "CapitalWorkInProgress", "goodwill": "Goodwill", "share_capital": "EquityShareCapital"}
ALT = {"equity": ["ShareholdersFunds"], "borrowings_noncurrent": ["LongTermBorrowings"], "borrowings_current": ["ShortTermBorrowings"], "trade_receivables": ["TradeReceivables"],
       "ppe": ["PropertyPlantAndEquipmentAndIntangibleAssets"], "share_capital": ["ShareCapital"]}
CF = {"cfo": "CashFlowsFromUsedInOperatingActivities", "cfi": "CashFlowsFromUsedInInvestingActivities", "cff": "CashFlowsFromUsedInFinancingActivities",
      "capex": "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", "borrowings_raised": "ProceedsFromBorrowingsClassifiedAsFinancingActivities",
      "borrowings_repaid": "RepaymentsOfBorrowingsClassifiedAsFinancingActivities", "dividends_paid": "DividendsPaidClassifiedAsFinancingActivities"}
def d(s):
    try: return datetime.fromisoformat(s.strip()[:10])
    except Exception: return None
def contexts(txt):
    ctx = []
    for m in re.finditer(r"<(?:\w+:)?context\s+id=\"([^\"]+)\"(.*?)</(?:\w+:)?context>", txt, re.S):
        if "explicitMember" in m.group(2) or "typedMember" in m.group(2): continue
        i = re.search(r"instant>([^<]+)<", m.group(2)); a = re.search(r"startDate>([^<]+)<", m.group(2)); b = re.search(r"endDate>([^<]+)<", m.group(2))
        ctx.append((m.group(1), d(i.group(1)) if i else None, d(a.group(1)) if a else None, d(b.group(1)) if b else None))
    return ctx
def parse(txt, ctx, qend):
    inst = [c[0] for c in ctx if c[1] and c[1] == qend]
    dur = [((c[3] - c[2]).days, c[0]) for c in ctx if c[2] and c[3] and c[3] == qend]
    old = False
    if not inst:      # files before 2022 use OneI and FourD without defining their dates: accept them only for the file's own period end
        e_ = re.search(r"DateOfEndOfReportingPeriod[^>]*>([\d-]{10})<", txt)
        if e_ and d(e_.group(1)) == qend and 'contextRef="OneI"' in txt: inst = ["OneI"]; old = True
        else: return None
    ycx = max(dur)[1] if dur and max(dur)[0] <= 380 else None
    if old and ycx is None and 'contextRef="FourD"' in txt: ycx = "FourD"
    vals = {}
    for m in re.finditer(r"<(?:[\w\-]+:)([A-Za-z0-9_]+)\s[^>]*contextRef=\"([^\"]+)\"[^>]*>([^<]*)<", txt):
        t, c, v = m.groups()
        if c in inst or c == ycx:
            try: vals.setdefault((t, c == ycx), float(v))
            except Exception: pass
    out = {}
    for k, t in BS.items():
        v = vals.get((t, False))
        if v is None:
            for alt in ALT.get(k, []):
                v = vals.get((alt, False))
                if v is not None: break
        if v is not None: out[k] = round(v / 1e7, 2)
    for k, t in CF.items():
        v = vals.get((t, True))
        if v is not None: out[k + "_ytd"] = round(v / 1e7, 2)
    if ycx: out["ytd_days"] = max(dur)[0] if dur and not old else 365
    return out if "assets" in out and ("equity" in out or "equity_parent" in out) else None
def key(isin, dt): return (isin, dt.strftime("%d-%b-%Y").upper())
have = set()
for fn in (os.path.join(store.ROOT, "balance", "numbers.jsonl"), os.path.join(store.ROOT, "balance_pdf", "numbers.jsonl"), NUM):
    if os.path.exists(fn):
        for l in open(fn, encoding="utf-8"):
            try:
                x = json.loads(l)
                if x.get("n"): have.add((x["isin"], str(x["to"]).upper()))
            except Exception: pass
syms = {}
for fn in (os.path.join(store.ROOT, "results_if", "filings.jsonl"), os.path.join(store.ROOT, "results_hist", "filings.jsonl")):
    if os.path.exists(fn):
        for l in open(fn, encoding="utf-8"):
            try: r = json.loads(l)
            except Exception: continue
            if r.get("sym") and r.get("isin"): syms.setdefault(r["sym"], (r.get("idx") or "equities", r["isin"], r.get("name")))
try: done = json.load(open(STATE))
except Exception: done = {}
todo = [(s, v) for s, v in syms.items() if s not in done and (not ONLY or s in ONLY)]
if MAXN: todo = todo[:MAXN]
p("symbols", len(syms), "todo", len(todo), "dry" if DRY else "live")
def get(url):
    for a in range(3):
        try:
            r = S.get(url, headers=H, timeout=60)
            if r.status_code in (401, 403): warm(); time.sleep(2 * (a + 1)); continue
            if r.status_code != 200: time.sleep(2 * (a + 1)); continue
            return r
        except Exception: time.sleep(2 * (a + 1))
    return None
def pdt(s):
    for f in ("%d-%b-%Y", "%d-%B-%Y"):
        try: return datetime.strptime(s.title(), f)
        except Exception: pass
    return None
def work(item):
    sym, (idx, isin, name) = item
    r = get(f"https://www.nseindia.com/api/corporates-financial-results?index={idx}&symbol={requests.utils.quote(sym, safe='')}&period=Annual")
    try: js = r.json() if r is not None else None
    except Exception: js = None
    if isinstance(js, dict): js = js.get("data", [])
    if not isinstance(js, list): return sym, None
    fl = []
    for x in js:
        if not isinstance(x, dict) or not x.get("xbrl") or not str(x["xbrl"]).startswith("http"): continue
        td = pdt(x.get("toDate") or "")
        if td and td >= FROM: fl.append((td, x))
    fl.sort(key=lambda t: (t[1].get("consolidated") != "Consolidated", t[0]), reverse=False)
    got = {}; texts = {}
    # passes: consolidated primary, consolidated prior, standalone primary, standalone prior; a period is filled once
    for cons in (True, False):
        sel = [(td, x) for td, x in fl if (x.get("consolidated") == "Consolidated") == cons]
        for prior in (False, True):
            for td, x in sel:
                u = x["xbrl"]
                if u not in texts:
                    rr = get(u); texts[u] = rr.text if rr is not None else ""
                txt = texts[u]
                if not txt: continue
                q = td.replace(year=td.year - 1) if prior else td
                k = key(isin, q)
                if k in have or k in got: continue
                n = parse(txt, contexts(txt), q)
                if n: got[k] = {"sym": sym, "idx": idx, "isin": isin, "name": name, "to": k[1], "cons": x.get("consolidated"), "audited": x.get("audited"), "filed": x.get("filingDate") or x.get("exchdisstime"), "xbrl": u, "src": "annual_xbrl" + ("_prior_year" if prior else ""), "n": n}
    if os.environ.get("DEBUG") == "1":
        for td, x in fl:
            t = texts.get(x["xbrl"], ""); ins = sorted({str(c[1])[:10] for c in contexts(t) if c[1]}) if t else []
            p("  dbg", sym, td.date(), x.get("consolidated"), "len", len(t), "instants", ins[:6], "have", [k[1] for k in have if k[0] == isin][:6], "got", [k[1] for k in got])
    return sym, list(got.values())
ok = bad = rows_n = 0
with ThreadPoolExecutor(WORKERS) as ex:
    for i in range(0, len(todo), 100):
        if (time.time() - T0) / 60 > BUDGET: break
        buf = []
        for sym, res in ex.map(work, todo[i:i + 100]):
            if res is None: bad += 1; continue
            done[sym] = len(res); ok += 1; rows_n += len(res); buf += res
        with open(NUM, "a", encoding="utf-8") as fh:
            for x in buf: fh.write(json.dumps(x, ensure_ascii=False) + "\n")
        json.dump(done, open(STATE, "w"))
        p("progress", min(i + 100, len(todo)), "symbols ok", ok, "list failed", bad, "new period rows", rows_n, f"{(time.time()-T0)/60:.0f} min")
p("end: symbols ok", ok, "failed", bad, "new period rows", rows_n)
if DRY:
    for l in list(open(NUM, encoding="utf-8"))[:6]: p("  sample", l[:330].strip())
publish()

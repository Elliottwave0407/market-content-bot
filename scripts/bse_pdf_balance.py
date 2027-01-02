"""Balance sheet from the result-filing PDF (7 Dec 2026), for companies with no NSE integrated filing (BSE-only, BSE SME, and NSE names missing from the feed).
Reads the 'Statement of Assets and Liabilities' that half-yearly and year-end result filings carry. Gemini (result-card keys, capped per run); NVIDIA not used (one engine rule).
Every statement must balance: total assets = total equity and liabilities (0.5% tolerance), and equity must not exceed assets. Failing statements are recorded with a reason, never shown.
Output rows are in the same shape as store/balance (values in INR crore): store/balance_pdf/numbers.jsonl, state _done.json (code -> ok or reason).
Env: DRY (default 1), MAXN, BUDGET_MIN (150), WORKERS (3), GEM_CAP (300), RETRY, ONLY."""
import os, sys, re, json, time, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PDF_TRIES", "1")
from concurrent.futures import ThreadPoolExecutor
from ci_out import p, publish
import gemini_read as gr, pdf_card as pc
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store")
DRY = (os.environ.get("DRY") or "1") == "1"; MAXN = int(os.environ.get("MAXN") or "0"); BUDGET = float(os.environ.get("BUDGET_MIN") or "150"); W = int(os.environ.get("WORKERS") or "3"); CAP = int(os.environ.get("GEM_CAP") or "300")
OUT = os.path.join(ROOT, "balance_pdf_dry" if DRY else "balance_pdf"); os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(OUT, "numbers.jsonl"); STATE = os.path.join(OUT, "_done.json")
try: done = json.load(open(STATE))
except Exception: done = {}
PROMPT = """You are reading an Indian listed company's financial results filing (PDF, may be scanned). Find the 'Statement of Assets and Liabilities' (balance sheet). Return ONLY JSON:
{"found": true|false, "unit": "lakh|crore|million|thousand|actual", "balance_sheet_date": "<date, e.g. 30.09.2026>",
 "consolidated": {"total_assets": v, "total_equity": v, "borrowings_noncurrent": v, "borrowings_current": v, "current_assets": v, "current_liabilities": v, "cash": v, "trade_receivables": v, "trade_payables": v, "inventories": v, "ppe": v, "total_equity_and_liabilities": v} or null,
 "standalone": {same keys} or null}
Use the column for the CURRENT balance sheet date only (first numeric column). total_equity = total shareholders' funds / total equity (incl. reserves, and non-controlling interest if included in the total). Numbers exactly as printed in the printed unit; null for any line not present; do not compute or guess. found=false if the filing has no assets and liabilities statement."""
led = json.load(open(os.path.join(ROOT, "coverage", "ledger.json")))["rows"]
mc = json.load(open(os.path.join(ROOT, "mcap", "mcap.json")))
tgt = {}
for r in led:
    b = r["d"]["balance"][1]
    if r["d"]["balance"][0] == "gap" and (b.startswith(("bse_only", "no_nse_integrated", "sme_half")) or (b.startswith("no_result_filing_yet") and False)):
        s = mc.get(r["isin"], {}).get("s")
        if s: tgt[str(s)] = (r["isin"], r["name"])
if os.environ.get("ONLY") == "gaps":      # the small companies without a balance sheet since September 2025
    tgt = {x["code"]: (x["isin"], x["name"]) for x in json.load(open(os.path.join(ROOT, "coverage", "small_gaps.json"))) if x["bal"]}; os.environ["ONLY"] = ""; done = {c: w for c, w in done.items() if c not in tgt}; ALLDONE = json.load(open(STATE)) if os.path.exists(STATE) else {}
ev = {}
for l in open(os.path.join(ROOT, "result_events", "bse_raw.jsonl"), encoding="utf-8"):
    try: x = json.loads(l)
    except Exception: continue
    c = str(x.get("code")); h = (x.get("head") or "").lower()
    half = (x.get("qcode") and x["qcode"] % 2 == 1) or "half year" in h or "half-year" in h or "year ended" in h or "september" in h or "march" in h
    if c in tgt and x.get("att") and half and (c not in ev or x["filed"] > ev[c]["filed"]): ev[c] = x
def retryable(w):      # quota, network and one-off errors are retried; a filing that was read and found unusable is retried only on RETRY_ALL
    return os.environ.get("RETRY_ALL") == "1" and w != "ok" or str(w).startswith(("read failed", "pdf read failed", "error", "pdf not downloadable", "gemini cap"))
import season
if os.environ.get("SEASON_GUARD", "1") == "1" and season.is_peak():
    p("results season peak: this bulk reader leaves the Gemini keys to the live result cards; exiting"); publish(); sys.exit(0)
only = set((os.environ.get("ONLY") or "").split(",")) - {""}
todo = [c for c in ev if (not only or c in only) and (c not in done or (os.environ.get("RETRY") == "1" and retryable(done[c])))]
p("targets", len(tgt), "with a half-year/year-end result PDF", len(ev), "| todo", len(todo), "dry" if DRY else "live")
if MAXN: todo = todo[:MAXN]
KEY = pc.geminikey(); N = [0]; t0 = time.time()
KEYS = ("total_assets", "total_equity", "borrowings_noncurrent", "borrowings_current", "current_assets", "current_liabilities", "cash", "trade_receivables", "trade_payables", "inventories", "ppe", "total_equity_and_liabilities")

def get_pdf(att):
    for folder in ("AttachLive", "AttachHis"):
        try: rr = requests.get(f"https://www.bseindia.com/xml-data/corpfiling/{folder}/{att}", headers=pc.UA, timeout=45)
        except Exception: continue
        if rr.content[:4] == b"%PDF": return rr.content
    return b""

def num(v): return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None

def one(c):
    if time.time() - t0 > BUDGET * 60: return c, None, "budget"
    if N[0] >= CAP: return c, None, "budget"
    x = ev[c]; isin, name = tgt[c]
    try:
        content = get_pdf(x["att"])
        if not content: return c, None, "pdf not downloadable"
        N[0] += 1
        out, err = gr.read_pdf(KEY, pc.MODEL, content, tries=1, timeout=120, prompt=PROMPT)
        if out is None: return c, None, "read failed: " + str(err)[:80]
        if not out.get("found"): return c, None, "filing has no assets and liabilities statement (quarter without one)"
        k = pc.K.get(str(out.get("unit", "")).lower())
        if not k: return c, None, "unit unreadable"
        why = "no usable statement"
        for basis in ("consolidated", "standalone"):
            d = out.get(basis)
            if not isinstance(d, dict): continue
            ta, te, tel = num(d.get("total_assets")), num(d.get("total_equity")), num(d.get("total_equity_and_liabilities"))
            if ta is None or te is None: continue
            if tel is not None and abs(ta - tel) > 0.005 * max(abs(ta), 1): why = basis + " does not balance"; continue
            if te > ta * 1.0001 or ta <= 0: why = basis + " equity above assets"; continue
            f = k / 10.0
            sc = lambda v: None if num(v) is None else round(v * f, 4)
            nn = {"assets": sc(ta), "equity": sc(te), "borrowings_noncurrent": sc(d.get("borrowings_noncurrent")), "borrowings_current": sc(d.get("borrowings_current")), "current_assets": sc(d.get("current_assets")), "current_liabilities": sc(d.get("current_liabilities")),
                  "cash": sc(d.get("cash")), "trade_receivables": sc(d.get("trade_receivables")), "trade_payables": sc(d.get("trade_payables")), "inventories": sc(d.get("inventories")), "ppe": sc(d.get("ppe"))}
            return c, {"isin": isin, "code": c, "name": name, "to": str(out.get("balance_sheet_date"))[:20], "cons": basis, "filed": x["filed"][:10], "src": "bse_pdf", "n": {a: b for a, b in nn.items() if b is not None}}, "ok"
        return c, None, why
    except Exception as e:
        return c, None, "error " + type(e).__name__

rows = []; n = ok = 0
with ThreadPoolExecutor(W) as ex:
    for c, row, why in ex.map(one, todo):
        if why == "budget": continue
        n += 1; done[c] = why
        if row: ok += 1; rows.append(row)
        if n % 20 == 0:
            p("progress", n, "ok", ok, round((time.time() - t0) / 60), "min")
            json.dump({**globals().get("ALLDONE", {}), **done}, open(STATE + ".tmp", "w")); os.replace(STATE + ".tmp", STATE)
have = {}
if os.path.exists(DATA):
    for l in open(DATA, encoding="utf-8"):
        if l.strip(): r = json.loads(l); have[(r["code"], r["to"], r["cons"])] = l
for r in rows: have[(r["code"], r["to"], r["cons"])] = json.dumps(r) + "\n"
with open(DATA + ".tmp", "w", encoding="utf-8") as f: f.writelines(have.values())
os.replace(DATA + ".tmp", DATA)
json.dump({**globals().get("ALLDONE", {}), **done}, open(STATE + ".tmp", "w")); os.replace(STATE + ".tmp", STATE)
import collections
p("end: read", n, "ok", ok, "rows total", len(have))
for k, v in collections.Counter(w if w == "ok" else w[:60] for w in done.values()).most_common(10): p("  ", v, k)
publish()

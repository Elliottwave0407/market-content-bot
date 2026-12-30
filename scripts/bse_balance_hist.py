"""Older balance sheets from BSE result PDFs, every listed company (30 Dec 2026, Mayank: every missing balance sheet since March 2023, mainboard, SME and BSE-only).
A year-end filing prints two balance-sheet columns (this date and the previous year-end), so FY24's PDF fills March 2024 and March 2023, FY26's fills March 2026 and March 2025.
Order: March year-ends first (Mayank's watchlist at the front), then September half-years. The filing list is store/result_events/bse_raw.jsonl (April 2024 onwards).
A column is stored only when: its printed date is the expected one, total assets = total equity and liabilities (0.5%, both must be printed), equity is not above assets,
and its size is within 30x of another balance sheet we hold for the company (catches a wrong unit). Anything else is recorded with a reason, never stored as a number.
Output: store/balance_hist_pdf/numbers.jsonl (INR crore, same shape as store/balance_pdf; not read by the live pages yet), _done.json ("isin|qcode" -> [result, tries]).
CHECK=1: reads filings whose numbers we already hold from the exchange XBRL and prints how many match; stores nothing.
Env: DRY (default 1), CHECK, MAXN, BUDGET_MIN (150), WORKERS (4), GEM_CAP (450), ONLY (isins)."""
import os, sys, re, json, time, random, calendar, collections, datetime, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PDF_TRIES", "1")
import requests
from concurrent.futures import ThreadPoolExecutor
from ci_out import p, publish
import gemini_read as gr, pdf_card as pc, season
E = os.environ.get
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store")
CHECK = E("CHECK") == "1"; DRY = (E("DRY") or "1") == "1" or CHECK
MAXN = int(E("MAXN") or "0"); BUDGET = float(E("BUDGET_MIN") or "150"); W = int(E("WORKERS") or "4"); CAP = int(E("GEM_CAP") or "450")
OUT = os.path.join(ROOT, "balance_hist_pdf_dry" if DRY else "balance_hist_pdf"); os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(OUT, "numbers.jsonl"); STATE = os.path.join(OUT, "_done.json")
if season.is_peak():
    p("results season peak: Gemini keys are left to the live result cards; exiting"); p("REMAINING 0"); publish(); sys.exit(0)

MON = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
def ym(t):
    """Printed date -> 'YYYY-MM' (period ends fall on month ends, so month and year are enough). None when it cannot be read."""
    x = str(t or "").lower().replace("\u00a0", " ")
    m = re.search(r"(20\d\d)-(\d{2})-\d{2}", x)
    if m: return f"{m.group(1)}-{m.group(2)}"
    m = re.search(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\W*(?:\d{1,2}\s*(?:st|nd|rd|th)?\W+)?(20\d\d|\d\d)(?!\d)", x)
    if m:
        y = int(m.group(2)); y += 2000 if y < 100 else 0
        return "%04d-%02d" % (y, MON.index(m.group(1)) + 1)
    m = re.search(r"\d{1,2}\s*[./-]\s*(\d{1,2})\s*[./-]\s*(20\d\d|\d\d)(?!\d)", x)
    if m and 1 <= int(m.group(1)) <= 12:
        y = int(m.group(2)); y += 2000 if y < 100 else 0
        return "%04d-%02d" % (y, int(m.group(1)))
    return None

FIELDS = "total_assets, total_equity, borrowings_noncurrent, borrowings_current, current_assets, current_liabilities, cash, other_bank_balances, trade_receivables, trade_payables, inventories, ppe, total_equity_and_liabilities"
PROMPT = """You are reading an Indian listed company's financial results filing (PDF, may be scanned). Find the 'Statement of Assets and Liabilities' (balance sheet). It normally has two date columns: the current balance sheet date and the previous year-end. Return ONLY JSON:
{"found": true|false, "unit": "lakh|crore|million|thousand|actual", "current_date": "<date printed above the current column, e.g. 31.03.2024>", "previous_date": "<date printed above the previous column, or null>",
 "consolidated": {"current": {F}, "previous": {F}} or null,
 "standalone": {"current": {F}, "previous": {F}} or null}
where F = {""" + FIELDS + """}, each a number or null.
total_equity = total shareholders' funds / total equity (incl. reserves and surplus, and non-controlling interest if it is inside the printed total). total_equity_and_liabilities = the printed grand total of the equity and liabilities side.
Read each number from its own date column; do not mix columns. Numbers exactly as printed in the printed unit, negatives for bracketed figures; null for any line not printed; do not compute or guess. found=false if the filing has no assets and liabilities statement."""

QC = {117: "2023-03", 119: "2023-09", 121: "2024-03", 125: "2025-03", 129: "2026-03", 123: "2024-09", 127: "2025-09", 131: "2026-09"}
def prior(d): y, m = int(d[:4]), d[5:]; return f"{y - 1}-03" if m == "03" else f"{y}-03"      # the comparative column is the previous March in both cases
led = json.load(open(os.path.join(ROOT, "coverage", "ledger.json")))["rows"]
mc = json.load(open(os.path.join(ROOT, "mcap", "mcap.json")))
names = {r["isin"]: r["name"] for r in led}
code = {str(mc[r["isin"]]["s"]): r["isin"] for r in led if mc.get(r["isin"], {}).get("s")}
have = collections.defaultdict(dict)      # isin -> {ym: {basis: (assets, equity, source)}}
def load(fn, src):
    if not os.path.exists(fn): return
    for l in open(fn, encoding="utf-8"):
        try: r = json.loads(l)
        except Exception: continue
        d = ym(r.get("to")); n = r.get("n") or {}
        if d and n.get("assets") and r.get("isin"):
            have[r["isin"]].setdefault(d, {}).setdefault("consolidated" if str(r.get("cons", "")).lower().startswith("cons") else "standalone", (n["assets"], n.get("equity", n.get("equity_parent")), src))
load(os.path.join(ROOT, "balance", "numbers.jsonl"), "xbrl"); load(os.path.join(ROOT, "balance_hist", "numbers.jsonl"), "xbrl"); load(os.path.join(ROOT, "balance_pdf", "numbers.jsonl"), "pdf")
load(os.path.join(ROOT, "balance_hist_pdf", "numbers.jsonl"), "pdf")

ev = collections.defaultdict(list)      # (isin, date) -> filings that may carry that balance sheet
def lines(fn):
    if not os.path.exists(fn): return
    for l in open(fn, encoding="utf-8"):
        try: yield json.loads(l)
        except Exception: continue
def add(i, x):
    if not i or not x.get("att"): return
    q = x.get("qcode"); y, m = x["filed"][:4], int(x["filed"][5:7]); h = (x.get("head") or "").lower()
    if q in QC: ev[(i, QC[q])].append((0, x))
    elif q is None:
        d = f"{y}-03" if 4 <= m <= 7 else f"{y}-09" if 10 <= m <= 12 else None
        if d and d in QC.values() and ("result" in h or "outcome" in h): ev[(i, d)].append((1, x))
for x in lines(os.path.join(ROOT, "result_events", "bse_raw.jsonl")): add(code.get(str(x.get("code"))), x)
for x in lines(os.path.join(ROOT, "balance_lists", "bse_2023.jsonl")): add(code.get(str(x.get("code"))), x)
for x in lines(os.path.join(ROOT, "balance_lists", "nse_only.jsonl")): add(x["isin"], x)      # NSE-only companies: full attachment link
def cands(k):
    s = sorted(ev.get(k, []), key=lambda t: t[1]["filed"], reverse=True); s.sort(key=lambda t: (t[0], "result" not in (t[1].get("head") or "").lower()))
    out = []
    for _, x in s:
        if x["att"] not in [o["att"] for o in out]: out.append(x)
    return out[:3]

try: done = json.load(open(STATE))
except Exception: done = {}
FINAL = ("ok", "no statement", "rejected")      # a filing that was read is not read again; quota, network and download errors are retried up to 4 times
def open_(k): r = done.get("|".join(k)); return not r or (not r[0].startswith(FINAL) and r[1] < 4)
wl = json.load(open(os.path.join(ROOT, "watchlist.json"))); wl = {x.get("isin") for x in (wl if isinstance(wl, list) else wl.get("companies", []))}
only = set((E("ONLY") or "").split(",")) - {""}
tasks = []      # (stage, isin, filing date, wanted dates)
if CHECK:
    pool = [(i, d) for (i, d) in ev if d.endswith("-03") and all(any(v[2] == "xbrl" for v in have[i].get(t, {}).values()) for t in (d, prior(d)))]
    random.Random(7).shuffle(pool); tasks = [(0, i, d, {d, prior(d)}) for i, d in pool]
else:
    for i in names:
        if only and i not in only: continue
        miss = {d for d in ("2023-03", "2024-03", "2025-03", "2026-03") if d not in have[i]}
        for f in ("2024-03", "2026-03", "2025-03", "2023-03"):      # the two filings that cover all four year-ends first; the FY25 and FY23 filings are the fallback
            w = miss & {f, prior(f)}
            if w and (i, f) in ev and open_((i, f)): tasks.append((0, i, f, w)); miss -= w
        for f in ("2026-09", "2025-09", "2024-09", "2023-09"):
            if f not in have[i] and (i, f) in ev and open_((i, f)): tasks.append((1, i, f, {f}))
    tasks.sort(key=lambda t: (t[0], t[1] not in wl))
p("companies", len(names), "with BSE code", len(code), "| filings to read: March", sum(t[0] == 0 for t in tasks), "September", sum(t[0] == 1 for t in tasks), "| check" if CHECK else "| dry" if DRY else "| live")
total = len(tasks)
if MAXN: tasks = tasks[:MAXN]
KEY = pc.geminikey(); calls = [0]; quota = [0]; t0 = time.time(); LK = threading.Lock()

def get_pdf(att):
    if att.startswith("http"):
        for a in range(3):
            try: c = requests.get(att, headers={"User-Agent": pc.UA["User-Agent"], "Referer": "https://www.nseindia.com/"}, timeout=60).content
            except Exception: c = b""
            if c[:4] == b"%PDF": return c
            if c[:2] == b"PK":
                import io, zipfile
                try: z = zipfile.ZipFile(io.BytesIO(c)); f = [i for i in z.infolist() if i.filename.lower().endswith(".pdf")]; return z.read(max(f, key=lambda i: i.file_size)) if f else b""
                except Exception: return b""
            time.sleep(2 * (a + 1))
        return b""
    for folder in ("AttachHis", "AttachLive"):
        try: rr = requests.get(f"https://www.bseindia.com/xml-data/corpfiling/{folder}/{att}", headers=pc.UA, timeout=60)
        except Exception: continue
        if rr.content[:4] == b"%PDF": return rr.content
    return b""
def trim(content):
    """(pages with a balance sheet, whether anything was cut, False when a full text layer shows there is no balance sheet)."""
    try:
        import fitz
        d = fitz.open(stream=content, filetype="pdf"); T = [d[i].get_text().lower() for i in range(d.page_count)]
        scanned = [i for i, t in enumerate(T) if len(t.strip()) < 80]
        hit = [i for i, t in enumerate(T) if "total assets" in t or ("equity and liabilit" in t and "asset" in t) or "assets and liabilities" in t and sum(c.isdigit() for c in t) > 200]
        if not hit: return content, False, bool(scanned)
        if scanned and len(scanned) > 1 or d.page_count <= 4: return content, False, True
        keep = sorted({j for i in hit[:6] for j in (i, i + 1) if j < d.page_count})
        if len(keep) >= d.page_count: return content, False, True
        o = fitz.open()
        for i in keep: o.insert_pdf(d, from_page=i, to_page=i)
        return o.tobytes(), True, True
    except Exception: return content, False, True
def num(v):
    v = gr._num(v); return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
def read(content):
    with LK:
        if calls[0] >= CAP or quota[0] >= 12: return None, "budget"
        calls[0] += 1
    out, err = gr.read_pdf(KEY, pc.MODEL, content, tries=1, timeout=150, prompt=PROMPT)
    with LK: quota[0] = quota[0] + 1 if out is None and "429" in str(err) else 0
    return out if isinstance(out, dict) else None, err or "odd answer"

def judge(out, isin, f, want, x):
    k = pc.K.get(str(out.get("unit", "")).lower())
    if not k: return [], "rejected: unit unreadable"
    rows, why = [], "rejected: no usable column"
    for col, exp in (("current", f), ("previous", prior(f))):
        if exp not in want: continue
        if ym(out.get(col + "_date")) != exp: why = "rejected: printed date is not the expected one"; continue
        for basis in ("consolidated", "standalone"):
            d = (out.get(basis) or {}).get(col) if isinstance(out.get(basis), dict) else None
            if not isinstance(d, dict): continue
            ta, te, tel = num(d.get("total_assets")), num(d.get("total_equity")), num(d.get("total_equity_and_liabilities"))
            if ta is None or te is None or tel is None or ta <= 0: continue
            if abs(ta - tel) > 0.005 * ta: why = "rejected: does not balance"; continue
            if te > ta * 1.0001: why = "rejected: equity above assets"; continue
            sc = lambda n: None if num(d.get(n)) is None else round(num(d[n]) * k / 10.0, 4)
            A = sc("total_assets"); ref = [v[0] for t, b in have[isin].items() if t != exp or not CHECK for v in b.values()]
            if ref and not CHECK and not any(1 / 30 <= A / r <= 30 for r in ref if r > 0): why = "rejected: size far from the company's other balance sheets (unit?)"; continue
            n = {"assets": A, "equity": sc("total_equity")}; n.update({a: sc(a) for a in ("borrowings_noncurrent", "borrowings_current", "current_assets", "current_liabilities", "cash", "other_bank_balances", "trade_receivables", "trade_payables", "inventories", "ppe")})
            y, m = int(exp[:4]), int(exp[5:])
            rows.append({"isin": isin, "code": str(x.get("code") or x.get("sym")), "name": names[isin], "to": "%s-%02d" % (exp, calendar.monthrange(y, m)[1]), "cons": basis, "filed": x["filed"][:10], "att": x["att"], "src": ("nse_pdf" if x["att"].startswith("http") else "bse_pdf") + ("" if col == "current" else "_prior_column"), "n": {a: b for a, b in n.items() if b is not None}})
    return rows, "ok" if rows else why

def one(t):
    _, isin, f, want = t; why = "no statement"; got = {}
    try:
        for x in cands((isin, f)):
            if (time.time() - t0) / 60 > BUDGET: return t, list(got.values()), "budget"
            c = get_pdf(x["att"])
            if not c: why = why if why.startswith("rejected") else "pdf not downloadable"; continue
            small, cut, may = trim(c)
            if not may: continue      # full text layer and no balance sheet in it: next filing, no Gemini call
            out, err = read(small)
            if out is None: return t, list(got.values()), "budget" if err == "budget" else "read failed: " + str(err)[:70]
            if not out.get("found") and cut: 
                out, err = read(c)
                if out is None: return t, list(got.values()), "budget" if err == "budget" else "read failed: " + str(err)[:70]
            if not out.get("found"): why = why if why.startswith("rejected") else "no statement"; continue
            rows, why = judge(out, isin, f, want, x)
            for r in rows: got.setdefault((r["to"], r["cons"]), r)
            if {k[0][:7] for k in got} >= want: break
        return t, list(got.values()), "ok" if got else why
    except Exception as e: return t, list(got.values()), "error " + type(e).__name__

def save():
    json.dump(done, open(STATE + ".tmp", "w")); os.replace(STATE + ".tmp", STATE)
n = filled = 0; st = collections.Counter(); by = collections.Counter(); cmp_ = []
fh = None if CHECK else open(DATA, "a", encoding="utf-8")
with ThreadPoolExecutor(W) as ex:
    for t, rows, why in ex.map(one, tasks):
        if why == "budget" and not rows: continue
        n += 1; st[why[:60]] += 1
        if CHECK:
            for r in rows:
                h = have[r["isin"]].get(r["to"][:7], {}).get(r["cons"])
                if h and h[2] == "xbrl": cmp_.append((r, h))
            continue
        k = t[1] + "|" + t[2]; done[k] = [why, (done.get(k) or ["", 0])[1] + 1]
        for r in rows: fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        for d in {r["to"] for r in rows}: by[d] += 1; filled += 1
        fh.flush()
        if n % 25 == 0: save(); p("progress", n, "of", len(tasks), "| balance sheets filled", filled, "| Gemini reads", calls[0], "|", round((time.time() - t0) / 60), "min")
if fh: fh.close(); save()
if CHECK:
    ok = [c for c in cmp_ if abs(c[0]["n"]["assets"] - c[1][0]) <= 0.01 * abs(c[1][0]) + 0.02 and (c[1][1] is None or abs(c[0]["n"]["equity"] - c[1][1]) <= 0.01 * abs(c[1][1]) + 0.02)]
    p("CHECK against exchange XBRL: columns compared", len(cmp_), "match on assets and equity", len(ok))
    for r, h in cmp_:
        if (r, h) not in ok: p("  differs", r["name"], r["to"], r["cons"], r["src"], "read", r["n"]["assets"], r["n"]["equity"], "xbrl", h[0], h[1], r["att"])
p("end: filings", n, "balance sheets filled", filled, dict(sorted(by.items())), "Gemini reads", calls[0], "keys", gr.USAGE)
for k, v in st.most_common(12): p("  ", v, k)
p("REMAINING", 0 if CHECK else max(0, total - sum(1 for t in tasks if not open_((t[1], t[2])))), "QUOTA_OUT", int(quota[0] >= 12))
publish()

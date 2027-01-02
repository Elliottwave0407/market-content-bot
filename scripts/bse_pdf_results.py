"""Bulk results reader for BSE companies that have a result filing PDF but no numbers in our stores (7 Dec 2026).
Source list: store/result_events/bse_raw.jsonl (BSE 'Result' announcements with attachments). Targets: ledger rows with results gap.
Reads the NEWEST filing per company with the half-year reader (rule reader first; every figure passes the strict arithmetic gate in sme_half.sme_ok).
Rule reader first, then Gemini (result-card keys, capped by GEM_CAP per run, quiet window only: never 13 Jan-20 Feb, 13 Apr-20 May, 13 Jul-20 Aug, 13 Oct-20 Nov). NVIDIA is NOT used here (one engine rule). A filing neither can read is recorded with its reason and retried.
Writes store/results_bse_pdf/numbers.jsonl (rows) and _done.json (code -> reason or ok). Env: DRY (default 1: folder results_bse_pdf_dry), MAXN, BUDGET_MIN (150), WORKERS (3), RETRY (1 = re-read companies recorded as failed), ONLY (comma list of codes)."""
import os, sys, json, time, tempfile, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("RULE_OCR_ENGINE", "rapid")
from concurrent.futures import ThreadPoolExecutor
from ci_out import p, publish
import sme_half as sh, pdf_card as pc, results_fetcher as rf
import gemini_read as gr
os.environ.setdefault("PDF_TRIES", "1")
_gem_orig = gr.read_pdf; GEMN = [0]; GEMCAP = int(os.environ.get("GEM_CAP") or "300")
def _gem(*a, **k):      # quiet window only: Gemini result-card keys, capped per run
    if GEMN[0] >= GEMCAP: return None, "gemini cap for this run reached"
    GEMN[0] += 1; return _gem_orig(*a, **k)
gr.read_pdf = _gem
try:
    import nim_read as _nr
    _nr.read_pdf = lambda *a, **k: (None, "llm disabled in bulk run")
except Exception: pass
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store")
DRY = (os.environ.get("DRY") or "1") == "1"; MAXN = int(os.environ.get("MAXN") or "0"); BUDGET = float(os.environ.get("BUDGET_MIN") or "150"); W = int(os.environ.get("WORKERS") or "3")
OUT = os.path.join(ROOT, "results_bse_pdf_dry" if DRY else "results_bse_pdf"); os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(OUT, "numbers.jsonl"); STATE = os.path.join(OUT, "_done.json")
try: done = json.load(open(STATE))
except Exception: done = {}
led = json.load(open(os.path.join(ROOT, "coverage", "ledger.json")))["rows"]
mc = json.load(open(os.path.join(ROOT, "mcap", "mcap.json")))
tgt = {}
for r in led:
    if r["d"]["results"][0] == "gap" and mc.get(r["isin"], {}).get("s"):
        tgt[str(mc[r["isin"]]["s"])] = (r["isin"], r["name"])
ev = {}
for l in open(os.path.join(ROOT, "result_events", "bse_raw.jsonl"), encoding="utf-8"):
    try: x = json.loads(l)
    except Exception: continue
    c = str(x.get("code"))
    if c in tgt and x.get("att") and (c not in ev or x["filed"] > ev[c]["filed"]): ev[c] = x
def retryable(w):      # quota, network and one-off errors are retried; a filing that was read and found unusable is retried only on RETRY_ALL
    return os.environ.get("RETRY_ALL") == "1" and w != "ok" or str(w).startswith(("read failed", "pdf read failed", "error", "pdf not downloadable", "gemini cap"))
import season
if os.environ.get("SEASON_GUARD", "1") == "1" and season.is_peak():
    p("results season peak: this bulk reader leaves the Gemini keys to the live result cards; exiting"); publish(); sys.exit(0)
only = set((os.environ.get("ONLY") or "").split(",")) - {""}
if only == {"gaps"}:      # companies of store/coverage/small_gaps.json with a recent quarter missing: the newest filing (this quarter and the one before) and the March filing (March and December), each read once
    only = set(); tgt = {}; ev = {}; G = {x["code"]: x for x in json.load(open(os.path.join(ROOT, "coverage", "small_gaps.json"))) if x["q"]}
    for l in open(os.path.join(ROOT, "result_events", "bse_raw.jsonl"), encoding="utf-8"):
        x = json.loads(l); c = str(x.get("code"))
        if c not in G or not x.get("att") or x["filed"] < "2026-04": continue
        mar = x.get("qcode") == 129 or not x.get("qcode") and x["filed"][5:7] in ("04", "05", "06"); k = c + ("|mar" if mar else "|new")
        if not any(q in G[c]["q"] for q in (("2026-03", "2025-12") if mar else ("2026-09", "2026-06"))): continue
        if k not in ev or x["filed"] > ev[k]["filed"]: ev[k] = x; tgt[k] = (G[c]["isin"], G[c]["name"])
todo = [c for c in ev if (not only or c in only) and (c not in done or (os.environ.get("RETRY") == "1" and retryable(done[c])))]
no_filing = [c for c in tgt if c not in ev]
p("targets", len(tgt), "with a result PDF", len(ev), "without any result filing since Apr-2024", len(no_filing), "| todo", len(todo), "dry" if DRY else "live")
if MAXN: todo = todo[:MAXN]
KEY = pc.geminikey()
t0 = time.time(); rows_new = []; n = ok = 0

def get_pdf(att):
    for folder in ("AttachLive", "AttachHis"):
        try: rr = requests.get(f"https://www.bseindia.com/xml-data/corpfiling/{folder}/{att}", headers=pc.UA, timeout=45)
        except Exception: continue
        if rr.content[:4] == b"%PDF": return rr.content
    return b""

def read_quarterly(content, x, c, isin, name):
    """quarterly filing (mainboard): rule reader, then Gemini; each column must pass the arithmetic check on its own; columns that fail are dropped, never shown wrong"""
    out = None; err = None
    try:
        import rule_read as rr_
        out, err = rr_.read_pdf(content, hint=x.get("head") or "", qhint=x.get("qcode"))
    except Exception as e: err = repr(e)[:60]
    if out is None:
        out, err = gr.read_pdf(KEY, pc.MODEL, content, tries=1, timeout=90)
    if out is None: return None, err
    k = pc.K.get(str(out.get("unit", "")).lower()); cols = out.get("quarter_end_columns") or []
    qe = [pc.parse_qend(z) for z in cols[:3]]
    if not k or len(qe) < 3 or None in qe: return None, "unit or columns unreadable"
    mon = [z[0] * 12 + z[1] for z in qe]
    if (mon[0] - mon[1], mon[0] - mon[2]) in ((12, 3), (12, 1)) : pass
    if sorted((mon[0] - mon[1], mon[0] - mon[2])) != [3, 12]: return None, "columns are not a quarterly layout"
    rows = []
    for basis in ("consolidated", "standalone"):
        d = out.get(basis)
        if not isinstance(d, dict) or pc.val(d, "revenue", 0) is None or pc.val(d, "pat", 0) is None: continue
        for i in range(3):
            di = {kk: [vv[i]] for kk, vv in d.items() if isinstance(vv, list) and len(vv) > i}
            ok, n = pc.arith_ok(di)
            if not ok: continue
            m = pc.to_m(d, i, k)
            if m["revenue"] is None: continue
            rows.append({"code": c.split("|")[0], "name": name, "isin": isin, "q": rf.qlabel(rf.qcode(qe[i][0], qe[i][1])), "basis": basis, "period": "Q", **{kk: m.get(kk) for kk in ("revenue", "ebitda", "pbt", "pat", "eps")}, "filed": x["filed"][:10], "src": "bse_pdf_qtr"})
        if rows and basis == "consolidated": break
    return (rows or None), "no column passed the arithmetic check" if not rows else "ok"

def one(c):
    if time.time() - t0 > BUDGET * 60: return c, None, "budget"
    x = ev[c]; isin, name = tgt[c]
    try:
        content = get_pdf(x["att"])
        if not content: return c, None, "pdf not downloadable"
        res, why = sh.read_half_card(content, KEY, name, need_ebitda=False)
        if not res and "not a half-yearly" in str(why):
            qrows, qwhy = read_quarterly(content, x, c, isin, name)
            return c, qrows, "ok" if qrows else "quarterly: " + str(qwhy)[:140]
        if not res: return c, None, str(why)[:160]
        out = []
        for q in res["quarters"]:
            m = q["m"]
            if q["q"].strip() and m.get("revenue") is not None:
                out.append({"code": c.split("|")[0], "name": name, "isin": isin, "q": q["q"], "basis": res["basis"], "period": "H", **{k: m.get(k) for k in ("revenue", "ebitda", "pbt", "pat", "eps")}, "filed": x["filed"][:10], "src": "bse_pdf_half"})
        return c, out, "ok" if out else "no rows"
    except Exception as e:
        return c, None, "error " + type(e).__name__

with ThreadPoolExecutor(W) as ex:
    for c, out, why in ex.map(one, todo):
        if why == "budget": continue
        n += 1; done[c] = why
        if out: ok += 1; rows_new += out
        if n % 20 == 0:
            p("progress", n, "ok", ok, round((time.time() - t0) / 60), "min")
            json.dump(done, open(STATE + ".tmp", "w")); os.replace(STATE + ".tmp", STATE)
old = []
if os.path.exists(DATA): old = [l for l in open(DATA, encoding="utf-8") if l.strip()]
have = {(json.loads(l)["code"], json.loads(l)["q"], json.loads(l)["basis"]): l for l in old}
for r in rows_new: have[(r["code"], r["q"], r["basis"])] = json.dumps(r) + "\n"
tmp = DATA + ".tmp"
with open(tmp, "w", encoding="utf-8") as f: f.writelines(have.values())
os.replace(tmp, DATA)
json.dump(done, open(STATE + ".tmp", "w")); os.replace(STATE + ".tmp", STATE)
import collections
p("end: read", n, "ok", ok, "rows total", len(have))
for k, v in collections.Counter(w if w == "ok" else w[:60] for w in done.values()).most_common(12): p("  ", v, k)
publish()

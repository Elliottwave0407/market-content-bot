"""Universe coverage audit (4 Dec 2026). usage: python3 scripts/universe_coverage.py
Why: on 4 Dec a coverage table was built from the BSE-only market-cap file and missed NSE-only and NSE SME (Emerge) companies. This builds the real universe:
  NSE mainboard (EQUITY_L.csv), NSE SME (SME_EQUITY_L.csv), BSE (store/mcap/mcap.json, every BSE group), counted ONCE per ISIN,
then reports for every segment how many companies we hold results for (numbers stores results_if / results_bse / results_hist, and result posts store/results) and how many quarters.
Writes store/coverage/universe_results.json (never overwritten by a partial universe: refuses if NSE lists come back short)."""
import os, sys, io, csv, json, glob, collections, requests
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
S = os.path.join(ROOT, "store")
H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36", "Accept": "text/csv,*/*", "Referer": "https://www.nseindia.com/"}
def get(url):
    for t in range(3):
        try:
            r = requests.get(url, headers=H, timeout=60)
            if r.status_code == 200 and len(r.content) > 5000 and r.text.lstrip().upper().startswith("SYMBOL"): return r.text
            print("fetch not a csv:", url.rsplit("/", 1)[-1], r.status_code, len(r.content))
        except Exception as ex: print("fetch error", type(ex).__name__)
        import time; time.sleep(5 * (t + 1))
    return None
def rows(txt):
    out = [{k.strip().upper(): (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(io.StringIO(txt))]
    print("columns:", list(out[0].keys()) if out else None)
    return out
def isin_of(r):
    for k, v in r.items():
        if "ISIN" in k: return v
    return ""
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import nse_lists as NL
nse, sme = NL.text("equities"), NL.text("sme")
for k_, t_ in (("equities", nse), ("sme", sme)):
    if NL.FROM.get(k_) == "nse": NL.save(k_, t_)
print("lists from:", NL.FROM)
if not nse or not sme: print("PROBLEM: could not fetch the NSE lists (nse=%s sme=%s)" % (bool(nse), bool(sme))); sys.exit(1)
U = {}   # isin -> {name, sym, seg set}
def add(i, name, sym, seg):
    if not i or not i.startswith("INE") and not i.startswith("INF") and not i[:2] == "IN": return
    d = U.setdefault(i, {"name": name, "sym": sym, "seg": set()}); d["seg"].add(seg)
    if sym and not d.get("sym"): d["sym"] = sym
nn = ns = 0
for r in rows(nse):
    ser = r.get("SERIES", "")
    add(isin_of(r), (r.get("NAME OF COMPANY") or r.get("NAME_OF_COMPANY")), r.get("SYMBOL"), "NSE mainboard"); nn += 1
for r in rows(sme):
    add(isin_of(r), (r.get("NAME OF COMPANY") or r.get("NAME_OF_COMPANY")), r.get("SYMBOL"), "NSE SME"); ns += 1
print("NSE mainboard rows", nn, "| NSE SME rows", ns)
if nn < 1500 or ns < 200: print("PROBLEM: NSE lists look short; refusing"); sys.exit(1)
mc = json.load(open(os.path.join(S, "mcap", "mcap.json")))
BSE_SME = {"M", "MT", "MS"}
for i, v in mc.items(): add(i, v.get("n"), None, "BSE SME" if v.get("g") in BSE_SME else "BSE mainboard")
sym2isin = {d["sym"]: i for i, d in U.items() if d.get("sym")}
held = collections.defaultdict(set)   # isin -> quarters
def jl(p):
    for l in open(p, encoding="utf-8", errors="ignore"):
        l = l.strip()
        if l:
            try: yield json.loads(l)
            except Exception: pass
for r in jl(os.path.join(S, "results_if", "numbers.jsonl")):
    i = r.get("isin") or sym2isin.get(r.get("sym"))
    if i: held[i].add(r.get("to"))
for f in ("results_bse", "results_hist", "results_bse_pdf"):
    for r in jl(os.path.join(S, f, "numbers.jsonl")):
        if r.get("isin"): held[r["isin"]].add(r.get("q"))
posted = set()
for f in glob.glob(os.path.join(S, "results", "*.jsonl")):
    for r in jl(f):
        t = (r.get("ticker") or "").upper()
        if t in sym2isin: posted.add(sym2isin[t])
# ---- the other three artifacts, per ISIN
s2i = {v.get("s"): i for i, v in mc.items() if v.get("s")}
cc = set()
for f in glob.glob(os.path.join(S, "concall_facts*", "*.jsonl")):
    for r in jl(f):
        c = str(r.get("code") or ""); sy = r.get("symbol")
        if c in s2i: cc.add(s2i[c])
        if sy in sym2isin: cc.add(sym2isin[sy])
        if c.startswith("NSE:") and c[4:] in sym2isin: cc.add(sym2isin[c[4:]])
import re
nm2isin = {re.sub(r"[^a-z0-9]", "", (d.get("name") or "").lower()): i for i, d in U.items() if d.get("name")}
pp_l, pp_r, pp_t, ar_l = set(), set(), set(), set()
for f in glob.glob(os.path.join(S, "ppt_listing", "*.jsonl")):
    for r in jl(f):
        i = r.get("isin") or sym2isin.get(r.get("symbol"))
        if i: pp_l.add(i)
for f in glob.glob(os.path.join(S, "ppt_facts", "*.jsonl")):
    for r in jl(f):
        i = r.get("isin") if r.get("isin") not in (None, "None") else None
        if not i and str(r.get("key", "")).startswith("N:"): i = nm2isin.get(str(r["key"])[2:].split("|")[0])
        if not i: i = nm2isin.get(re.sub(r"[^a-z0-9]", "", (r.get("name") or "").lower()))
        if i: (pp_r if r.get('items') else pp_t).add(i)      # a deck row with no extracted items (image-only, no download, empty) is tried, not read
for f in glob.glob(os.path.join(S, "annual_reports", "*.jsonl")):
    for r in jl(f):
        i = r.get("isin") or sym2isin.get(r.get("symbol"))
        if i: ar_l.add(i)
ar_r = {os.path.basename(f)[:12] for f in glob.glob(os.path.join(S, "annual_report_deep", "INE*.json"))}
by = collections.defaultdict(lambda: collections.Counter())
for i, d in U.items():
    k = " + ".join(sorted(d["seg"])); b = by[k]; b["total"] += 1
    b["results"] += bool(held.get(i)); b["results_posts_only"] += (not held.get(i)) and i in posted
    b["concall_read"] += i in cc; b["ppt_listed"] += i in pp_l; b["ppt_read"] += i in pp_r
    b["ar_listed"] += i in ar_l; b["ar_read"] += i in ar_r
cols = ["total", "results", "results_posts_only", "concall_read", "ppt_listed", "ppt_read", "ar_listed", "ar_read"]
print("%-30s" % "segment" + "".join("%12s" % c[:11] for c in cols))
for k, v in sorted(by.items(), key=lambda x: -x[1]["total"]): print("%-30s" % k + "".join("%12d" % v[c] for c in cols))
print("TOTAL unique ISINs", len(U))
os.makedirs(os.path.join(S, "coverage"), exist_ok=True)
json.dump({d["sym"]: i for i, d in U.items() if d.get("sym")}, open(os.path.join(S, "coverage", "nse_symbol_isin.json"), "w"))
gap = [{"isin": i, "name": d["name"], "sym": d.get("sym"), "seg": sorted(d["seg"]), "results": bool(held.get(i)), "concall": i in cc, "ppt": i in pp_r, "ppt_tried": (i in pp_t) and i not in pp_r, "ar_listed": i in ar_l, "ar_read": i in ar_r} for i, d in U.items()]
json.dump({"unique_isins": len(U), "by_segment": {k: dict(v) for k, v in by.items()}, "companies": sorted(gap, key=lambda x: x["isin"])}, open(os.path.join(S, "coverage", "universe_results.json"), "w"), indent=0)

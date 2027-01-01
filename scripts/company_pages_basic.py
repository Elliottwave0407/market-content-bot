"""Page data for every company NOT covered by company_pages.py (BSE-only, SME, short history): python3 scripts/company_pages_basic.py PAGES_DIR
Adds PAGES_DIR/<ISIN>.json in the same schema, built from the stores: NSE filings (results_if, results_hist), BSE tables (results_bse) and BSE result PDFs (results_bse_pdf).
Values in INR crore. Quarterly rows only from quarterly filers; half-yearly filers get 'half' rows. Source order for one quarter: NSE filing, BSE table, BSE PDF; consolidated before standalone.
Never invents a number: a company with no results still gets a page that lists, per data type, whether it is held or why not (store/coverage/ledger.json)."""
import sys, os, json, glob, collections
PG = sys.argv[1]; os.makedirs(PG, exist_ok=True)
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store") + "/"
MON = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
MN = {3: "Mar", 6: "Jun", 9: "Sep", 12: "Dec"}
def jl(p):
    try:
        for l in open(p, encoding="utf-8", errors="ignore"):
            l = l.strip()
            if l:
                try: yield json.loads(l)
                except Exception: pass
    except FileNotFoundError: return
def qlab(to):
    d, m, y = str(to).split("-")
    return "%s-%02d" % (MN[MON[m.upper()[:3]]], int(y) % 100)
led = json.load(open(R + "coverage/ledger.json"))["rows"]
mc = json.load(open(R + "mcap/mcap.json"))
have = {os.path.basename(f)[:-5] for f in glob.glob(PG + "/IN*.json")}
sym2isin = {r["sym"]: r["isin"] for r in led if r.get("sym")}
Q = collections.defaultdict(dict)    # isin -> label -> (rank, row)
H = collections.defaultdict(dict)
import scale_pick as _sp
QC = collections.defaultdict(lambda: collections.defaultdict(list))   # isin -> label -> [(rank, row)], resolved after all stores are read
def put(i, lab, rank, row):
    QC[i][lab].append((rank, row))
for fn in ("results_if", "results_hist"):
    for r in jl(R + fn + "/numbers.jsonl"):
        n = r.get("n") or {}; i = r.get("isin") if r.get("isin") in {x["isin"] for x in ()} else None
        i = sym2isin.get(r.get("sym")) or r.get("isin")
        if not i or n.get("rev") is None or n.get("pat") is None: continue      # zero revenue is a real figure (shell / pre-revenue companies), not a missing one
        cd = n.get("ctx_days") or 0
        try: lab = qlab(r["to"])
        except Exception: continue
        if 150 <= cd <= 200:      # half-yearly filing (SME filers): kept as a half-year row, never dropped
            hrow = {"q": lab, "revenue": n["rev"], "ebitda": n.get("ebitda"), "pat": n["pat"], "pbt": n.get("pbt"), "src": "nse", "basis": "consolidated" if r.get("cons") == "Consolidated" else "standalone"}
            cur = H[i].get(lab)
            if cur is None or (hrow["basis"] == "consolidated" and cur.get("basis") != "consolidated"): H[i][lab] = hrow
            continue
        if not (80 <= cd <= 100): continue
        rank = (0 if r.get("cons") == "Consolidated" else 1, 0, -len(r.get("filed") or ""))
        put(i, lab, rank, {"q": lab, "revenue": n["rev"], "ebitda": n.get("ebitda"), "pat": n["pat"], "oi": n.get("oi"), "dep": n.get("dep"), "fin": n.get("fin"), "pbt": n.get("pbt"), "tax": n.get("tax"), "emp": n.get("emp"), "src": "nse"})
import sme_doubt as _sd      # 1 Jan 2027: 51 half-years read from PDFs were a full-year column; they stay off the pages until their own filing is read
_sx = _sd.exchange(R, {r["sym"]: r["isin"] for r in json.load(open(R + "coverage/ledger_v2.json"))["rows"] if r.get("sym")}); _nd = 0
for fn, src in (("results_bse", "bse_table"), ("results_bse_pdf", "bse_pdf")):
    _rows = list(jl(R + fn + "/numbers.jsonl"))
    if src == "bse_pdf": _nd = _sd.mark([r for r in _rows if r.get("period") == "H" and r.get("q") and r.get("basis") and r.get("isin") and r.get("revenue") is not None], _sx); print("half-years left off the pages (wrong column)", _nd)
    for r in _rows:
        i = r.get("isin")
        if not i or r.get("revenue") is None or "doubt" in r: continue
        cr = lambda v: None if v is None else round(v / 10.0, 2)
        row = {"q": r["q"], "revenue": cr(r["revenue"]), "ebitda": cr(r.get("ebitda")), "pat": cr(r.get("pat")), "pbt": cr(r.get("pbt")), "src": src, "basis": r.get("basis")}
        if r.get("period") == "H":
            cur = H[i].get(r["q"])
            if cur is None or (r.get("basis") == "consolidated" and cur.get("basis") != "consolidated"): H[i][r["q"]] = row
        else:
            put(i, r["q"], (0 if r.get("basis") == "consolidated" else 1, 1 if src == "bse_table" else 2, 0), row)
_by = {(i_, lab_): L_ for i_, labs_ in QC.items() for lab_, L_ in labs_.items()}
for (i_, lab_), x_ in _sp.resolve(_by, lambda x: x[1]["revenue"], lambda x: x[0][0] == 0, lambda L: min(L, key=lambda x: x[0])).items():
    Q[i_][lab_] = x_
cc = collections.defaultdict(list)
for f in sorted(glob.glob(R + "concall_facts/*.jsonl")):
    for r in jl(f): cc[r.get("code")].append({"day": r.get("day"), "read": bool(r.get("items"))})
arfy = {}
for f in glob.glob(R + "annual_report_deep/IN*_*.json"):
    b = os.path.basename(f)[:-5]; arfy[b.split("_")[0]] = max(arfy.get(b.split("_")[0], "0"), b.split("_")[1])
MQ = {"Mar": 0, "Jun": 1, "Sep": 2, "Dec": 3}
key = lambda l: (2000 + int(l[4:])) * 4 + MQ[l[:3]]
n_new = 0
for r in led:
    i = r["isin"]
    if i in have: continue
    m = mc.get(i, {})
    rows = sorted((v[1] for v in Q.get(i, {}).values()), key=lambda x: key(x["q"]))
    for x in rows:
        x["margin_pct"] = round(x["ebitda"] / x["revenue"] * 100, 1) if x.get("ebitda") is not None and x["revenue"] else None
    half = sorted(H.get(i, {}).values(), key=lambda x: key(x["q"]))
    for x in half: x["margin_pct"] = round(x["ebitda"] / x["revenue"] * 100, 1) if x.get("ebitda") is not None and x["revenue"] else None
    calls = cc.get(m.get("s")) or cc.get("NSE:" + (r.get("sym") or "")) or []
    P = {"isin": i, "sym": r.get("sym"), "name": r["name"], "scrip": m.get("s"), "mcap_cr": m.get("m"), "group": m.get("g"), "quarters": rows, "half": half,
         "completeness": {"expected": [], "held": [x["q"] for x in rows], "missing": [], "concalls_found": len(calls), "concalls_read": sum(1 for c in calls if c["read"]), "latest_concall": max([c["day"] for c in calls if c.get("day")] or [None]), "annual_report_fy": arfy.get(i)},
         "annual_report": None, "claims": None, "business_group": None, "basic": True}
    json.dump(P, open(PG + "/" + i + ".json", "w"), separators=(",", ":")); n_new += 1
print(n_new, "basic pages;", sum(1 for i in Q if Q[i]), "with quarterly rows;", sum(1 for i in H if H[i]), "with half-year rows")

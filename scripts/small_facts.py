"""One line per small company (main board, market value Rs 50 to 700 crore) with everything we hold, already joined and in Rs crore: quarters, balance sheets, cash flow, who owns it, pledged shares, and what is missing and why.
python3 scripts/small_facts.py  ->  store/facts/small.jsonl.gz  (and store/coverage/small_gaps.json, the list the collecting robots work from: only those worth 80 to 350 crore)
One line: isin, code (BSE), name, sym, m (market value), only_bse, kind (company / fund), lender (interest income is the business), since (first day of trading when we know it)
  q    {"2026-09": {basis C or S, rev, ebitda, pbt, pat, eps, src}}      profit of the quarter; "half": 1 when the company reports only half-years, "odd": 1 = sales far out of line, perhaps filed in a wrong unit: open the filing before use
  bal  {"2026-09": {basis, equity, debt, cash, receivables, inventories, assets, ...}}
  cf   {"2026-03": {cfo, cfi, cff, capex, months}}      cash from operations since 1 April: 12 months at March, 6 at September; no basis = the document does not say which account; "odd": 1 = far larger than sales, check the document
  own  {"2026-09": {prom, fii, dii, pub, pl, holders}}  % of all shares; pl = % of the PROMOTERS' shares that is pledged or encumbered
  missing {what: why}"""
import json, glob, gzip, re, collections, os
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store") + "/"; MO = {m: k + 1 for k, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
def J(f):
    for l in (gzip.open(f, "rt") if f.endswith("gz") else open(f)):
        if l.strip():
            try: yield json.loads(l)
            except ValueError: pass
def ym(t):
    t = str(t or "").upper(); m = re.search(r"(20\d\d)-(\d\d)", t)
    if m: return f"{m[1]}-{m[2]}"
    m = re.search(r"(\d{1,2})[./-](\d\d)[./-]((?:20)?\d\d)\b", t)
    if m: return f"{m[3] if len(m[3]) == 4 else '20' + m[3]}-{m[2]}"
    m = re.search(r"([A-Z]{3})[A-Z]*[ .]*\d{1,2}(?:ST|ND|RD|TH)?[ ,.]+(20\d\d)", t) or re.search(r"([A-Z]{3})[A-Z]*[ ,.'-]*(20\d\d)", t) or re.search(r"([A-Z]{3})[A-Z]*[ ,.'-]*(\d\d)$", t)
    if m and m[1] in MO: return f"{m[2] if len(m[2]) == 4 else '20' + m[2]}-{MO[m[1]]:02d}"
FUND = re.compile(r"BEES|ETF|^MON100|^MAFANG|IETF|LIQUID|GOLD ?SHARE", re.I); r2 = lambda v, k=1.: None if v is None else round(v * k, 2)
def main(need=("2026-09", "2026-06", "2026-03", "2025-12"), lo=50, hi=700, glo=80, ghi=350):
    M = json.load(open(S + "mcap/mcap.json")); M = {k: v for k, v in M.items() if isinstance(v, dict)}; U = {k: v for k, v in M.items() if v["m"] and lo <= v["m"] <= hi and v["g"] not in ("M", "MT", "MS")}; code = {str(v["s"]): k for k, v in M.items()}
    LG = json.load(open(S + "coverage/ledger.json"))["rows"]; only = {r["isin"] for r in LG if not r.get("sym")}; sy = {r["sym"]: r["isin"] for r in LG if r.get("sym")}; sym = {r["isin"]: r.get("sym") for r in LG}
    key = lambda r: r.get("isin") if r.get("isin") in M else code.get(str(r.get("code"))) or sy.get(r.get("sym")) or r.get("isin")      # some filings carry an old ISIN: then code or symbol decides
    Q, B, F, H = (collections.defaultdict(dict) for _ in range(4)); lender = set(); seen = set()
    def quarter(i, q, cons, d, rank):      # the consolidated view wins, then the better source (NSE file, BSE page, PDF)
        if i in U and q and d.get("pat") is not None and d.get("rev") is not None and q >= "2018":
            o = Q[i].get(q); w = (cons, rank)
            if not o or w >= o["w"]: Q[i][q] = {"w": w, "basis": "C" if cons else "S", **{k: v for k, v in d.items() if v is not None}}
    for f in sorted(glob.glob(S + "results_full/*.gz")) + glob.glob(S + "results_hist/numbers.jsonl") + glob.glob(S + "results_if/numbers.jsonl"):
        for r in J(f):
            i = key(r)
            if i not in U: continue
            n = r.get("n") or {}; seen.add(i); d = n.get("ctx_days"); c = r.get("cons"); c = c is True or c == "Consolidated"; g = lambda k: n.get(k) or 0.
            if d and not 80 <= d <= 100 and not 170 <= d <= 190: continue
            rev = n.get("rev") if n.get("rev") is not None else n.get("inc"); e = None if n.get("pbt") is None else r2(n["pbt"] + g("fin") + g("dep") - g("oi") - g("exc"))
            quarter(i, ym(r.get("to")), c, dict(rev=r2(rev), ebitda=e, pbt=r2(n.get("pbt")), pat=r2(n.get("pat")), eps=n.get("eps"), src="nse", half=1 if d and d > 100 else None), 3 if "results_if" in f else 2)
    for f in glob.glob(S + "results_bse_old/numbers*.jsonl") + [S + "results_bse/numbers.jsonl", S + "results_bse_pdf/numbers.jsonl"]:
        for r in J(f):
            i = key(r)
            if i not in U: continue
            if r.get("bank"): lender.add(i)
            quarter(i, ym(r.get("q")), r["basis"][0] == "c", dict(rev=r2(r.get("revenue"), .1), ebitda=r2(r.get("ebitda"), .1), pbt=r2(r.get("pbt"), .1), pat=r2(r.get("pat"), .1), eps=r.get("eps"), src="pdf" if "pdf" in f else "bse", half=1 if r.get("period") == "H" else None), 0 if "pdf" in f else 1)
    for k, d in enumerate(("balance_hist_pdf", "balance_pdf", "balance_hist", "balance")):
        for r in J(S + d + "/numbers.jsonl"):
            i = key(r); n = r.get("n") or {}; q = ym(r.get("to"))
            if i not in U or not q or q >= "2027-04": continue
            c = str(r.get("cons")).lower().startswith("cons"); w = (c, k)
            if n.get("equity") is not None and (q not in B[i] or w >= B[i][q]["w"]):
                db = [n.get(x) for x in ("borrowings_noncurrent", "borrowings_current")]; B[i][q] = {"w": w, "basis": "C" if c else "S", "equity": n["equity"], "debt": r2(sum(x or 0. for x in db)), **{a: n[b] for a, b in (("cash", "cash"), ("receivables", "trade_receivables"), ("payables", "trade_payables"), ("inventories", "inventories"), ("fixed", "ppe"), ("cwip", "cwip"), ("assets", "assets"), ("ca", "current_assets"), ("cl", "current_liabilities")) if n.get(b) is not None}}
            if n.get("cfo_ytd") is not None and (q not in F[i] or w >= F[i][q]["w"]): F[i][q] = {"w": w, "basis": "C" if c else "S", "cfo": n["cfo_ytd"], "cfi": n.get("cfi_ytd"), "cff": n.get("cff_ytd"), "capex": n.get("capex_ytd"), "months": {"03": 12, "09": 6}.get(q[5:]), "src": "nse"}
    for f in glob.glob(S + "cashflow_pdf/numbers_*.jsonl"):
        for r in J(f):
            i = key(r); q = r["q"]; w = (r["cons"] == "Consolidated", -1)
            if i in U and (q not in F[i] or w >= F[i][q]["w"]): F[i][q] = {"w": w, "basis": {"Consolidated": "C", "Standalone": "S"}.get(r["cons"]), "cfo": r["cfo"], "cfi": r["cfi"], "cff": r["cff"], "capex": r.get("capex"), "months": {"03": 12, "09": 6}.get(q[5:]), "src": "pdf"}
    for f in sorted(glob.glob(S + "shp/20*.gz")) + sorted(glob.glob(S + "shp_bse/20*.gz")):
        for r in J(f):
            i = code.get(str(r.get("code"))) or key(r)
            if i in U and (r.get("prom") is not None or r.get("pub") is not None):
                r["prom"] = r.get("prom") or 0.; q = r["q"][:7]; o = {k: r.get(k) for k in ("prom", "fii", "dii", "pub", "pl") if r.get(k) is not None}; o["holders"] = r.get("n"); p = H[i].get(q) or {}; H[i][q] = {**p, **{k: v for k, v in o.items() if v is not None}}
    raw = collections.defaultdict(set)
    for x in J(S + "result_events/bse_raw.jsonl"):
        if x["filed"] >= "2026-01": raw[str(x["code"])].add(x.get("qcode"))
    O = []; G = []; C = collections.Counter(); CB = collections.Counter(); os.makedirs(S + "facts", exist_ok=True); strip = lambda d: {q: {k: v for k, v in d[q].items() if k != "w" and v is not None} for q in sorted(d, reverse=True)}
    for i, v in U.items():
        c = str(v["s"]); nm = v["n"]; fund = bool(FUND.search(nm)); q, b, cf, h = (strip(X[i]) for X in (Q, B, F, H)); miss = {}; first = min(q) if q else None; z = [x for x in need if x not in q]
        new = bool(z) and q and all(x < first for x in z) and not any(x < min(z) for x in h)      # every missing quarter lies before the first one it ever reported
        half = any(x.get("half") for x in list(q.values())[:2])
        if z and not new and not half: miss["quarters"] = ", ".join(z) + (": files no result" if not raw.get(c) else ": BSE's table leaves out finance companies and companies without sales; being read from the PDF" )
        if not any(x >= "2025-09" for x in b): miss["balance"] = "being read from the result PDF" if raw.get(c) else "files no result"
        if not any(x >= "2025-09" for x in cf): miss["cash"] = "being read from the result PDF" if raw.get(c) else "files no result"
        if not any(x >= "2026-06" for x in h): miss["owners"] = "no filing found for June or September 2026"
        if sum(x >= "2025-06" for x in h) < 6 and not new: miss["owners_history"] = "older quarters are being collected every night"
        if not any("pl" in x for x in h.values()): miss["pledge"] = "being collected"
        rv = sorted(x["rev"] for x in q.values() if x["rev"] > 0); mid = rv[len(rv) // 2] if rv else 0
        for x in q.values():
            if x["rev"] > 6 * v["m"] or len(rv) > 4 and x["rev"] > 40 * mid: x["odd"] = 1      # perhaps filed in a wrong unit: check the filing before use
        year = sum(x["rev"] for x in list(q.values())[:4] if x["rev"] > 0) or 0
        for x in cf.values():
            if x.get("basis") is None and q and not any(y["basis"] == "C" for y in list(q.values())[:6]): x["basis"] = "S"      # files only one kind of account
            if abs(x["cfo"]) > max(3 * year, v["m"]): x["odd"] = 1      # perhaps a wrong unit in the document
        row = dict(isin=i, code=c, name=nm, sym=sym.get(i), m=v["m"], only_bse=i in only, kind="fund" if fund else "company", lender=i in lender, new=bool(new), q=q, bal=b, cf=cf, own=h, missing=miss)
        if fund: C["funds left out"] += glo <= v["m"] <= ghi; continue
        O.append(row)
        if not glo <= v["m"] <= ghi: continue
        G.append(dict(isin=i, code=c, name=nm, m=v["m"], bse=i in only, q=z if "quarters" in miss else [], bal="balance" in miss, cfo="cash" in miss, shp="owners" in miss, hist="owners_history" in miss, pledge="pledge" in miss))
        for k in miss: C[k] += 1; CB[k] += i in only
        C["newly listed"] += bool(new); C["nothing missing but history"] += not set(miss) - {"owners_history"}
    with gzip.GzipFile(S + "facts/small.jsonl.gz.t", "wb", mtime=0) as f: [f.write((json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n").encode()) for r in sorted(O, key=lambda r: -r["m"])]
    os.replace(S + "facts/small.jsonl.gz.t", S + "facts/small.jsonl.gz"); json.dump(G, open(S + "coverage/small_gaps.json", "w"), ensure_ascii=False, separators=(",", ":"))
    print("companies in the table", len(O), "| worth 80 to 350 crore", len(G), "of them only on BSE", sum(g["bse"] for g in G)); [print(f"  {k:32s} {n:4d}   only on BSE {CB[k]:4d}") for k, n in C.most_common()]; return O
if __name__ == "__main__": main()

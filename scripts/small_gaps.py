"""What is missing for the small companies of the Multibagger book (main board, market value Rs 80 to 350 crore): four recent quarters, balance sheet, cash from operations, shareholding, pledge. Writes store/coverage/small_gaps.json.
python3 scripts/small_gaps.py"""
import json, glob, gzip, re, collections, os, sys
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store") + "/"; J = lambda f: (json.loads(l) for l in (gzip.open(f, "rt") if f.endswith("gz") else open(f)) if l.strip())
MO = {m: k + 1 for k, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
def ym(t):
    t = str(t or "").upper(); m = re.search(r"(20\d\d)-(\d\d)", t)
    if m: return f"{m[1]}-{m[2]}"
    m = re.search(r"(\d{1,2})[./-](\d\d)[./-](20\d\d)", t)
    if m: return f"{m[3]}-{m[2]}"
    m = re.search(r"([A-Z]{3})[A-Z]*[ ,.'-]*(20\d\d)", t) or re.search(r"([A-Z]{3})[A-Z]*[ ,.'-]*(\d\d)$", t)
    if m and m[1] in MO: return f"{m[2] if len(m[2]) == 4 else '20' + m[2]}-{MO[m[1]]:02d}"
def main(need=("2026-09", "2026-06", "2026-03", "2025-12")):
    M = json.load(open(S + "mcap/mcap.json")); U = {k: v for k, v in M.items() if v["m"] and 80 <= v["m"] <= 350 and v["g"] not in ("M", "MT", "MS")}; code = {str(v["s"]): k for k, v in M.items()}; only = {i for _, i in json.load(open(S + "shp_bse/universe.json"))["codes"]}
    Q = collections.defaultdict(set); B = collections.defaultdict(dict); H = collections.defaultdict(dict); P = {}
    sy = {r["sym"]: r["isin"] for r in json.load(open(S + "coverage/ledger.json"))["rows"] if r.get("sym")}
    key = lambda r: r.get("isin") if str(r.get("isin") or "").startswith("IN") and r["isin"] in M else code.get(str(r.get("code"))) or sy.get(r.get("sym")) or r.get("isin")
    for f in glob.glob(S + "results_bse*/**/*.jsonl", recursive=True) + glob.glob(S + "results_if/numbers.jsonl") + glob.glob(S + "results_sme/*.jsonl"):
        for r in J(f):
            n = r.get("n") or r; q = ym(r.get("to") or r.get("q"))
            if q and (n.get("rev") or n.get("revenue")) is not None and n.get("pat") is not None: Q[key(r)].add(q)
    for d in ("balance", "balance_hist", "balance_pdf", "balance_hist_pdf"):
        for f in glob.glob(S + d + "/numbers.jsonl"):
            for r in J(f):
                n = r.get("n") or {}; q = ym(r.get("to"))
                if q and n.get("equity") is not None: x = B[key(r)].setdefault(q, {}); x["bal"] = 1; x["cfo"] = x.get("cfo") or n.get("cfo_ytd") is not None; x["src"] = d
    for f in glob.glob(S + "shp/20*.gz"):
        for r in J(f):
            if r.get("prom") is not None: H[r["isin"] if r.get("isin") in M else sy.get(r.get("sym")) or r.get("isin")][r["q"][:7]] = r.get("pl")      # some filings carry an old ISIN: then the symbol decides
    for f in glob.glob(S + "shp_bse/20*.gz"):
        for r in J(f):
            if r.get("prom") is not None: H[code.get(r["code"]) or r.get("isin")][r["q"]] = r.get("pl")
    O = []; c = collections.Counter(); cb = collections.Counter()
    for i, v in U.items():
        g = dict(isin=i, code=str(v["s"]), name=v["n"], m=v["m"], bse=i in only, q=[q for q in need if q not in Q[i]], bal=not any(q >= "2025-09" for q in B[i]), cfo=not any(x.get("cfo") for q, x in B[i].items() if q >= "2025-03"), shp=not any(q >= "2026-06" for q in H[i]), hist=sum(q >= "2024-09" for q in H[i]) < 6, pledge=not any(p is not None for q, p in H[i].items() if q >= "2026-06")); O.append(g)
        for k in ("bal", "cfo", "shp", "hist", "pledge"): c[k] += bool(g[k]); cb[k] += bool(g[k] and g["bse"])
        c["q"] += bool(g["q"]); cb["q"] += bool(g["q"] and g["bse"])
    json.dump(O, open(S + "coverage/small_gaps.json", "w"), ensure_ascii=False, separators=(",", ":")); N = dict(q="four recent quarters", bal="a balance sheet since Sept 2025", cfo="cash from operations", shp="shareholding of June or Sept 2026", hist="six quarters of shareholding", pledge="pledge")
    print("companies", len(U), "of them BSE-only", sum(g["bse"] for g in O)); [print(f"  missing {N[k]:36s} {c[k]:4d}   BSE-only {cb[k]:4d}") for k in N]; return O
if __name__ == "__main__": main()

"""Who owns each company, quarter by quarter since June 2018 (foreign funds, Indian funds, insurers, small holders, number of holders, and every institution above 1% by name: h = [kind, name, %]), from NSE's shareholding filings. Free, no AI.
python3 scripts/shp_detail.py 2021        one calendar year of filing dates -> store/shp/2021.jsonl.gz      python3 scripts/shp_detail.py new   the last 12 days, added to the year's file
Only the first filing for a quarter counts as the day it was known; a later correction is left out. Resumable: filings already read are skipped. Env MAXN, BUDGET_MIN."""
import requests, re, json, gzip, os, sys, time, html, datetime as dt
from concurrent.futures import ThreadPoolExecutor
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36", "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9", "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-shareholding-pattern"}
S = requests.Session(); S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=12)); T0 = time.time(); BUD = float(os.environ.get("BUDGET_MIN") or 150) * 60; MAXN = int(os.environ.get("MAXN") or 0)
def warm():
    try: S.get(H["Referer"], headers={**H, "Accept": "text/html"}, timeout=40)
    except Exception: pass
WHY = {}
def get(u, js=False):
    for i in range(4):
        try:
            r = S.get(u, headers=H, timeout=60); WHY[r.status_code] = WHY.get(r.status_code, 0) + 1
            if r.status_code == 200: return r.json() if js else r.text
            if r.status_code == 404: return None
        except Exception as e: WHY[type(e).__name__] = WHY.get(type(e).__name__, 0) + 1
        time.sleep(2 + 3 * i)
        if js: warm()
    return None
NEW = {"prom": "ShareholdingOfPromoterAndPromoterGroup", "mf": "MutualFundsOrUTI", "aif": "AlternativeInvestmentFunds", "bank": "Banks", "ins": "InsuranceCompanies", "pf": "ProvidentFundsOrPensionFunds", "dii": "InstitutionsDomestic", "fii": "InstitutionsForeign", "gov": "Governments", "small": "ResidentIndividualShareholdersHoldingNominalShareCapitalUpToRsTwoLakh", "big": "ResidentIndividualShareholdersHoldingNominalShareCapitalInExcessOfRsTwoLakh", "nri": "NonResidentIndians", "corp": "BodiesCorporate", "pub": "PublicShareholding"}
OLD = {"prom": "ShareholdingOfPromoterAndPromoterGroup", "mf": "MutualFundsOrUti", "aif": "AlternativeInvestmentFunds", "bank": "FinancialInstitutionOrBanks", "ins": "InsuranceCompanies", "pf": "ProvidentFundsOrPensionFunds", "inst": "Institutions", "fii": "InstitutionsForeignPortfolioInvestor", "fvci": "ForeignVentureCapitalInvestors", "gov": "Goverments", "small": "IndividualShareholdersHoldingNominalShareCapitalUpToRsTwoLakh", "big": "IndividualShareholdersHoldingNominalShareCapitalInExcessOfRsTwoLakh", "pub": "PublicShareholding"}
KIND = [(r"MutualFundsOrU[Tt][Ii]", "m"), (r"AlternativeInvestmentFunds", "a"), (r"InsuranceCompanies", "i"), (r"(Institutions)?ForeignPortfolioInvestor(One|Two|CategoryI+)?", "f"), (r"(FinancialInstitutionOr|Other)?Banks|OtherFinancialInstitutions?", "b"), (r"ProvidentFundsOrPensionFunds", "p"), (r"(Foreign)?VentureCapital(Funds|Investors)", "v"), (r"SovereignWealthFunds?(Domestic|Foreign)?", "s"), (r"ForeignDirectInvestment|ForeignCompanies|OverseasDepositories", "c")]
def names(z, new):
    """The institutions above 1% by name: [kind, name, %]. Persons and private companies are never kept."""
    pc = {}; o = []
    for c, v in re.findall(r'<[\w-]+:ShareholdingAsAPercentageOfTotalNumberOfShares\b[^>]*contextRef="([^"]+)"[^>]*>([^<]+)<', z):
        try: pc.setdefault(c, float(v))
        except ValueError: pass
    for c, v in re.findall(r'<[\w-]+:NameOfTheShareholder\b[^>]*contextRef="([^"]+)"[^>]*>([^<]+)<', z):
        b = re.sub(r"^D_|^DetailsOfSharesHeldBy", "", re.sub(r"_Context\d+$|\d+[DI]$", "", c)); b = re.sub(r"^DetailsOfSharesHeldBy", "", b); k = next((k for p, k in KIND if re.fullmatch(p, b)), None)
        q = pc.get(c[2:] if c.startswith("D_") else c[:-1] + "I")
        if k and q is not None: o.append([k, re.sub(r"\s+", " ", html.unescape(v)).strip().upper()[:90], round(q * (100 if new else 1), 3)])
    return o
MID = {**NEW, "mf": "MutualFundsOrUti", "gov": "Goverments"}      # filings of September 2022 to mid 2025: today's groups, old way of writing (found 2 Jan 2027: 17,000 filings had no fund totals)
def pledge(z, new, o):
    """% of the promoters' own shares that are pledged or encumbered in any other way (pl). None = the filing does not say."""
    t, c = ("EncumberedSharesHeldAsPercentageOfTotalNumberOfShares", "ShareholdingOfPromoterAndPromoterGroup_ContextI") if new else ("PledgedOrEncumberedSharesHeldAsPercentageOfTotalNumberOfShares", "ShareholdingOfPromoterAndPromoterGroupI")
    m = re.search(r"<[\w-]+:" + t + r'\b[^>]*contextRef="' + c + r'"[^>]*>([^<]+)<', z)
    try:
        if m: v = float(m[1]) * (100 if new else 1); return round(v, 2) if 0 <= v <= 100.5 else None
    except ValueError: return None
    f = [x.strip().lower() for x in re.findall(r"<[\w-]+:WhetherAnySharesHeldByPromotersAre(?:Pledge|Encumbered)\w*[^>]*>([^<]*)<", z)]
    return 0. if not o.get("prom") or (f and "true" not in f) else None
PLQ = os.environ.get("PLQ") or "2025-12"      # quarters from here on are read again when they have no pledge field yet
def read(z):
    new = "_ContextI" in z; mid = not new and 'contextRef="InstitutionsDomesticI"' in z; M = NEW if new else MID if mid else OLD; o = {}; P = {}; N = {}
    for tag, c, v in re.findall(r'<[\w-]+:(ShareholdingAsAPercentageOfTotalNumberOfShares|NumberOfShareholders)\b[^>]*contextRef="([^"]+)"[^>]*>([^<]+)<', z):
        c = c[:-9] if c.endswith("_ContextI") else c[:-1] if not new and c.endswith("I") else None
        if c is None: continue
        try: (P if tag[0] == "S" else N).setdefault(c, float(v))
        except ValueError: pass
    k = 100. if new else 1.
    for a, t in M.items():
        if t in P: o[a] = round(P[t] * k, 3)
    if "inst" in o: o["dii"] = round(o["inst"] - o.get("fii", 0) - o.pop("fvci", 0), 3); o.pop("inst")
    for a, t in (("n", "ShareholdingPattern"), ("n_small", M["small"]), ("n_mf", M["mf"]), ("n_fii", M["fii"])):
        if t in N: o[a] = int(N[t])
    o["h"] = names(z, new); o["pl"] = pledge(z, new, o)
    if "pub" in o and not o.get("mf") and not any(k in "maifbpvs" for k, _, _ in o["h"]): o.setdefault("fii", 0.); o.setdefault("dii", 0.)      # no fund of any kind is named: truly none. Otherwise the gap stays visible and the filing is read again
    return o
SHOW = []
def day(u, x):
    m = re.search(r"_(\d{2})(\d{2})(20\d{2})(\d{2})\d{4}_", u)      # the time stamp in the file name = when it reached the exchange
    if m: return f"{m[3]}-{m[2]}-{m[1]} {m[4]}"
    for k in ("submissionDate", "broadcastDate"):
        try: return dt.datetime.strptime(str(x.get(k))[:11].title(), "%d-%b-%Y").strftime("%Y-%m-%d") + " 23"
        except ValueError: pass
def main(arg):
    now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)
    a, b = (now - dt.timedelta(days=12), now) if arg == "new" else (dt.datetime(int(arg), 1, 1), min(dt.datetime(int(arg), 12, 31), now.replace(tzinfo=None))); y = b.year; fn = f"store/shp/{y}.jsonl.gz"; os.makedirs("store/shp", exist_ok=True)
    old = [json.loads(l) for l in gzip.open(fn, "rt")] if os.path.exists(fn) else []; seen = {r["u"] for r in old if "h" in r and ("fii" in r or r["q"] < "2022-09") and ("pl" in r or r["q"] < PLQ)}      # rows to be read again stay in the file until the new one is there (on 2 Jan 2027, 4,100 rows were lost for an hour)
    warm(); L = {}; d = a; rows = 0
    while d.date() <= b.date():
        e = min(d + dt.timedelta(days=9), b)
        for ix in ("equities", "sme"):
            j = get(f"https://www.nseindia.com/api/corporate-share-holdings-master?index={ix}&from_date={d:%d-%m-%Y}&to_date={e:%d-%m-%Y}", True); j = j if isinstance(j, list) else (j or {}).get("data") or []; rows += len(j)
            for x in j:
                u = str(x.get("xbrl"))
                if u.endswith(".xml") and "/-" not in u: L[u.split("/")[-1]] = (x, ix)
        d = e + dt.timedelta(days=1); time.sleep(.4)
    todo = [(u, *v) for u, v in L.items() if u not in seen]; todo = todo[:MAXN] if MAXN else todo; print(arg, "listed", rows, "files", len(L), "already read", len(seen), "to read", len(todo), flush=True); out = []; bad = 0
    def one(t):
        u, x, ix = t
        if time.time() - T0 > BUD: return None
        z = get(x["xbrl"]); o = read(z) if z else {}
        if "prom" not in o and "pub" not in o and "small" not in o:
            if len(SHOW) < 6: SHOW.append((u, len(z or ""), re.findall(r'contextRef="([^"]+)"', z or "")[30:34], re.findall(r"<([\w-]+:\w+)", z or "")[20:24]))
            return 0
        try: q = dt.datetime.strptime(x["date"].title(), "%d-%b-%Y").strftime("%Y-%m-%d")
        except Exception: return 0
        return {"sym": x.get("symbol"), "isin": x.get("isin"), "q": q, "at": day(u, x), "u": u, "ix": ix, **o}
    with ThreadPoolExecutor(int(os.environ.get("W") or 4)) as ex:
        for k, r in enumerate(ex.map(one, todo)):
            if r: out.append(r)
            elif r == 0: bad += 1
            if k % 1000 == 999: print(k + 1, "read", len(out), "without figures", bad, round(time.time() - T0), "s", flush=True)
    if out:
        new = {r["u"] for r in out}; old = [r for r in old if r["u"] not in new]
        with gzip.open(fn + ".t", "wt") as f:
            for r in sorted(old + out, key=lambda r: (r["isin"] or "", r["q"], r["at"] or "")): f.write(json.dumps(r, separators=(",", ":")) + "\n")
        os.replace(fn + ".t", fn)
    print("answers", WHY); [print("  no figures:", *q) for q in SHOW]
    print("added", len(out), "without figures", bad, "left", len(todo) - len(out) - bad, "file now", len(old) + len(out), "with a pledge figure", sum(r.get("pl") is not None for r in out), "some shares pledged", sum(bool(r.get("pl")) for r in out), "with foreign funds", sum("fii" in r for r in out), "with Indian funds", sum("dii" in r for r in out), "with named institutions", sum(bool(r["h"]) for r in out), "names", sum(len(r["h"]) for r in out))
    if len(todo) > 50 and len(out) < .6 * len(todo) and time.time() - T0 < BUD: sys.exit(1)
if __name__ == "__main__": main(sys.argv[1])

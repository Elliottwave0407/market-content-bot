"""Who owns the companies listed only on BSE, quarter by quarter: promoters, foreign funds, Indian funds, public, others. From BSE's own older public pages (its data address refuses robots since 2 Jan 2027; these pages answer, and we say who we are). Free, no AI.
python3 scripts/shp_bse.py 2026-09 2026-06     quarters, newest first -> store/shp_bse/2026-09.jsonl.gz     Env MAXN, BUDGET_MIN, CODES (comma list, for a check)
One question at a time with a pause. Stops at the first refusal. Resumable. Only group totals, holder counts and names of institutions above 1% are kept, never a person's name."""
import requests, re, json, gzip, os, sys, time, html
S = requests.Session(); S.headers.update({"User-Agent": "FinGod-research/1.0 (personal research; github.com/Elliottwave0407)"}); T0 = time.time(); BUD = float(os.environ.get("BUDGET_MIN") or 165) * 60; MAXN = int(os.environ.get("MAXN") or 0); B = "https://beta.bseindia.com/corporates/"; PAUSE = float(os.environ.get("PAUSE") or .6); OUT = "store/shp_bse"
class Refused(Exception): pass
SLOW = [0, 0]
def get(page, code, qt):
    """Several machines stand behind these pages and some of them do not have the page (404 at random): ask again on a new connection."""
    bad = 0
    for i in range(8):
        try: r = S.get(f"{B}{page}?scripcd={code}&qtrid={qt}.00&Flag=New", timeout=45)
        except requests.RequestException: SLOW[0] += 1; bad += 1; time.sleep(4); S.close(); continue
        time.sleep(PAUSE)
        if r.status_code in (401, 403, 429): raise Refused(r.status_code)
        if r.ok: return r.text
        S.close(); SLOW[1] += 1
        if bad > 2: break
    return None
def cells(t): return [c for c in (re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?s)<t[dh][^>]*>((?:(?!<t[dh]\b).)*?)</t[dh]>", t)) if c]
num = lambda c: float(c.replace(",", "")) if re.fullmatch(r"-?[\d,]+(\.\d+)?", c) else None
def rows(t):
    """label -> number of holders, %: the % is the first value written with decimals after the label"""
    o = []; C = cells(t); i = 0
    while i < len(C):
        if num(C[i]) is None and C[i] != "-" and i + 1 < len(C) and num(C[i + 1]) is not None:
            v = []; j = i + 1
            while j < len(C) and (num(C[j]) is not None or C[j] == "-"): v.append(C[j]); j += 1
            p = next((num(x) for x in v if "." in x), None); o.append((C[i], int(num(v[0])) if "." not in v[0] else 0, p)); i = j
        else: i += 1
    return o
def pledge(t):
    """% of the promoters' shares that are pledged or otherwise encumbered. The page shows that column only when such shares exist, so no column = none."""
    i = t.find("Category of shareholder"); m = re.search(r"(?s)\(A\) ?Promoter.*?</td>(.*?)<tr", t[i:]) if i > 0 else None
    if not m: return None
    c = [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"(?s)<td[^>]*>(.*?)</td>", m[1])]; at = -1; v = []      # the label itself is column -1
    for a, x in re.findall(r"(?s)<td([^>]*)>(.*?)</td>", t[t.rfind("<tr", 0, i):i + 6000].split("</tr>")[0]):
        w = int((re.search(r"colspan=['\"]?(\d+)", a) or [0, 1])[1])
        if re.search(r"pledge|encumb", x, re.I) and w == 2: v.append(num(c[at + 1]) or 0. if at + 1 < len(c) else None)
        at += w
    return None if None in v else max(v) if v else 0.
LAB = [("mf", r"Mutual Funds"), ("aif", r"Alternate Investment Funds"), ("vc", r"Venture Capital Funds"), ("bank", r"Banks$|Financial Institutions ?/ ?Banks|Other Financial Institutions"), ("ins", r"Insurance Companies"), ("pf", r"Provident Funds"), ("s", r"Sovereign Wealth Funds"), ("nbfc", r"NBFCs"), ("arc", r"Asset reconstruction"), ("fdi", r"Foreign Direct Investment"), ("fvci", r"Foreign Venture Capital"), ("fpi", r"Foreign Portfolio Investors?|Foreign Institutional"), ("odr", r"Overseas Depositories"), ("anyi", r"Any Other ?\(Institutions"), ("B1", r"Sub Total B1"), ("B2", r"Sub Total B2"), ("B3", r"Sub Total B3"), ("B4", r"Sub Total B4"), ("small", r".*share capital up ?to"), ("big", r".*share capital in excess"), ("nri", r"Non.?Resident Indian"), ("corp", r"Bodies Corporate"), ("pub", r"B ?= ?B1")]
KIND = dict(mf="m", aif="a", vc="v", bank="b", ins="i", pf="p", s="s", nbfc="b", fdi="c", fvci="v", fpi="f")
def parse(a, b):
    o = {}; h = []
    for l, n, p in rows(a):
        for k, x in (("prom", r"\(A\) ?Promoter"), ("pub", r"\(B\) ?Public"), ("c1", r"\(C1\)"), ("c2", r"\(C2\)"), ("tot", r"Grand Total|Total")):
            if re.match(x, l) and k not in o: o[k] = p or 0.; o["n_" + k] = n
    if "prom" not in o and "pub" not in o: return None
    o["pl"] = pledge(a)
    V = {}; cur = None; RB = rows(b); new = any(re.match(r"Sub Total B4", l) for l, n, p in RB); inst = True      # the form of September 2022 onwards has four parts
    for l, n, p in RB:
        if re.match(r"B\d\)|Institutions$|Non-Institutions", l): cur = None; continue
        k = next((k for k, x in LAB if re.match(x, l, re.I)), None)
        if k == ("B2" if new else "B1"): inst = False
        if k:
            cur = k; u = V.setdefault(k, [0, 0.]); u[0] += n; u[1] += p or 0.
        elif inst and cur in KIND and p and n <= 2: h.append([KIND[cur], l.upper()[:90], p])
    if "B1" not in V and ("B4" in V or "pub" in V): V["B1"] = [0, 0.]      # no fund at all: the page leaves the line out
    if "B1" not in V: o["n"] = o.get("n_tot") or o.get("n_prom", 0) + o.get("n_pub", 0); o["part"] = 1; return {k: v for k, v in o.items() if k not in ("n_c1", "n_c2", "tot", "n_tot")}      # the second page did not come: promoter and public only, asked again next time
    g = lambda *ks: round(sum(V.get(k, [0, 0.])[1] for k in ks), 3)
    fo = g("fpi", "fvci", "fdi", "odr")
    o.update(mf=g("mf"), aif=g("aif"), ins=g("ins"), bank=g("bank"), pf=g("pf"), fii=g("B2") if new else fo, dii=g("B1") if new else round(max(0, g("B1") - fo), 3), gov=g("B3") if new else g("B2"), small=g("small"), big=g("big"), nri=g("nri"), corp=g("corp"), n_small=V.get("small", [0])[0], n_mf=V.get("mf", [0])[0], n_fii=V.get("fpi", [0])[0], n=o.get("n_tot") or o.get("n_prom", 0) + o.get("n_pub", 0), h=h)
    return {k: v for k, v in o.items() if k not in ("n_c1", "n_c2", "tot", "n_tot")}
def qid(q): y, m = int(q[:4]), int(q[5:7]); return 131 + (y - 2026) * 4 + (m - 9) // 3
try: FIRST = {x["code"] for x in json.load(open("store/coverage/small_gaps.json"))}      # the small companies of the Multibagger book come first
except Exception: FIRST = set()
def save(fn, D):
    with gzip.open(fn + ".t", "wt") as f: [f.write(json.dumps(r, separators=(",", ":")) + "\n") for r in D]
    os.replace(fn + ".t", fn)
def fill(D, q, small):
    """Rows read before 2 Jan 2027 21:30 have no pledge figure: the first page only."""
    L = [r for r in D if "pl" not in r and not r.get("none") and (not small or r["code"] in FIRST)]; L = L[:MAXN] if MAXN else L; k = 0
    for r in L:
        if time.time() - T0 > BUD: return "budget"
        try: a = get("shpSecurities.aspx", r["code"], qid(q))
        except Refused as x: return f"refused {x}"
        v = pledge(a) if a else None
        if v is not None: r["pl"] = v; k += 1
    if L: print(q, "pledge added to", k, "of", len(L), "with pledged shares", sum(bool(r.get("pl")) for r in L), round(time.time() - T0), "s", flush=True)
N = [0]
def quarter(q, U, small):
    fn = f"{OUT}/{q}.jsonl.gz"; D = [json.loads(l) for l in gzip.open(fn, "rt")] if os.path.exists(fn) else []; P = [r for r in D if r.get("part")]; D = [r for r in D if not r.get("part") and not (r.get("none") and os.environ.get("AGAIN"))]
    U = [x for x in U if not small or x[0] in FIRST]; stop = fill(D, q, small); seen = {r["code"] for r in D}; todo = [x for x in U if x[0] not in seen]; k = e = 0
    for c, isin in todo if not stop else []:
        if time.time() - T0 > BUD or (MAXN and N[0] >= MAXN): stop = "budget"; break
        try: a = get("shpSecurities.aspx", c, qid(q)); ok = a and "Quarter ending" in a and re.search(r"\(A\) ?Promoter", a); b = get("shpPublicShareholder.aspx", c, qid(q)) if ok else None
        except Refused as x: stop = f"refused {x}"; break
        N[0] += 1
        if a is None: continue
        r = parse(a, b or "") if ok else None; D.append({"code": c, "isin": isin, "q": q, **(r or {"none": 1})}); k += bool(r); e += not r
        if N[0] % 250 == 0: print(N[0], "asked", k, "read", e, "no filing", "slow", SLOW[0], round(time.time() - T0), "s", flush=True)
    seen = {r["code"] for r in D}; D += [r for r in P if r["code"] not in seen]      # half-read rows stay until they are read in full
    save(fn, D); print(q, "small companies" if small else "all", len(U), "read", k, "no filing", e, "file now", len(D), "left", len(todo) - k - e, "only promoter and public", sum(bool(r.get("part")) for r in D), "slow answers", SLOW[0], "asked again", SLOW[1], "stopped:", stop, flush=True)
    if stop: sys.exit(1 if "refused" in stop else 0)
def main(Q):
    os.makedirs(OUT, exist_ok=True); U = json.load(open(f"{OUT}/universe.json"))["codes"]; only = os.environ.get("CODES"); U = [(c, None) for c in only.split(",")] if only else U
    for q in ([] if only or MAXN else Q[:9]): quarter(q, U, True)      # two years of the small companies first
    for q in Q: quarter(q, U, False)
if __name__ == "__main__": main(sys.argv[1:])

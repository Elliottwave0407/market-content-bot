"""Cash flow statement out of the March and September result PDFs, for companies whose cash flow no data file gives us (mostly BSE-only). Plain rules, free, no AI.
Kept only when the statement adds up: operations + investing + financing = change in cash (or closing minus opening cash). Values in Rs crore, from April up to the quarter end.
python3 scripts/cashflow_pdf.py 129 131          result quarters by BSE number (129 = March 2026, 131 = September 2026) -> store/cashflow_pdf/numbers_<part>.jsonl, state _done_<part>.json (four parts, by the last digits of the code)
python3 scripts/cashflow_pdf.py show FILE.pdf     prints the statement as read, for a check by eye
python3 scripts/cashflow_pdf.py check 120        reads companies whose cash flow we already know from NSE, and compares. Stores nothing.
Env MAXN, BUDGET_MIN, SIZE (80-350 first), ONLY (codes)."""
import os, sys, re, json, time, collections, random, requests
from concurrent.futures import ProcessPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rule_read as rr
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store"); OUT = os.path.join(ROOT, "cashflow_pdf"); T0 = time.time(); BUD = float(os.environ.get("BUDGET_MIN") or 150) * 60; MAXN = int(os.environ.get("MAXN") or 0)
K = {"crore": 1., "lakh": .01, "million": .1, "thousand": 1e-4, "rupee": 1e-7}
UA = {"User-Agent": "FinGod-research/1.0 (personal research; github.com/Elliottwave0407)"}
ACT = {"cfo": r"operat", "cfi": r"invest", "cff": r"financ"}
def kind(l):
    l = re.sub(r"[^a-z&/() ]+", " ", l.lower()); l = re.sub(r"\s+", " ", l)
    if re.search(r"before|working capital|adjust|prior to|income tax|taxes paid", l) and not re.search(r"after tax", l): return None
    if re.search(r"(net|total|cash).{0,45}(increase|decrease|inc ?/|change|flow[s]?|movement).{0,60}cash|net cash (flow|inflow|movement)s?( during| for)? the|^.{0,8}(net )?(increase|decrease|\(decrease|changes?|movement).{0,40}(cash|a ?\+ ?b)", l) and not re.search(r"operat|invest|financ", l): return "net"
    if re.search(r"(opening|beginning|begining|commencement|start)", l) and "cash" in l: return "open"
    if re.search(r"(closing|end of|end$|year end|at the end|as at end)", l) and "cash" in l: return "close"
    for k, x in ACT.items():
        if re.search(r"(net|total).{0,40}cash.{0,70}" + x, l) or re.search(r"cash ?(flow|flows|inflow|generated|used|outflow|provided|from|\(used).{0,60}" + x + r".{0,20}(activit|\(? ?[abc] ?\)?)", l) or re.search(r"net.{0,20}(from|used|in|\)).{0,20}" + x + r"\w* activit", l): return k
    return None
CAP = r"(purchase|payment|acquisition|addition|acquired|capital expenditure).{0,40}(property|fixed asset|plant|ppe|p\.p\.e|tangible|capital work|machinery)|capital expenditure"
def joined(rows):
    """label with the numbers of its row; a label broken over two or three lines is put together"""
    o = []; pend = ""
    for r in rows:
        l, n = rr.split_row(r); l = l.strip()
        if not any(v is not None for v in n):
            pend = (pend + " " + l)[-160:] if l and not re.search(r"^[a-z]?[\).: ]*cash ?flows? (from|used|arising).{0,40}activit\w*[:\- ]*$", l.lower()) else ""; continue
        o.append((l, pend.strip(), n)); pend = ""
    return o
def units(txt):
    u = rr._units_in(txt)
    if not u and re.search(r"(amount|figures?|all).{0,20}in (rs\.?|inr|rupees|₹)|\((rs\.?|₹|in rs\.?|in ₹|in rupees|inr)\)", txt.lower()): u = {"rupee"}
    return u
def column(pages, i, q):
    """Which column is the period we want: normally the first; the heading decides when it prints the dates side by side."""
    want = rr._qdates_from_code(q)[0][3:] if q else None
    for r in pages[i][1][:16]:
        d = rr._dates(" ".join(x[4] for x in r)); d = [x[3:] for x in d]
        if len(d) >= 2 and want in d: return d.index(want)
    return 0
def statement(pages, i, ocr, q=None):
    """The cash flow statement that starts on page i. pages: list of (text, rows). Every line that could be meant is a candidate; the set that adds up is the statement."""
    J = list(joined(pages[i][1])); col = column(pages, i, q)
    for j in range(i + 1, min(i + 3, len(pages))):
        if pages[j] and not re.search(r"auditor|limited review", pages[j][0][:300].lower()): J += joined(pages[j][1])
    V = collections.defaultdict(list); cap = None; g = lambda n: (n[col] if len(n) > col else None)
    for at, (l, p, n) in enumerate(J):
        for t in (l, p + " " + l):
            k = kind(t)
            if k: V[k].append((at, t, n)); break
            if re.search(r"exchange|fluctuation|translation|overdraft", t.lower()) and "cash" in t.lower(): V["fx"].append((at, t, n)); break
        if cap is None and re.search(CAP, (l if len(l) > 14 else p + " " + l).lower()) and not re.search("sale|proceed|profit|loss", l.lower()[:22]): cap = g(n)
    if not V["cfo"]: return None, "lines not found " + ",".join(sorted(k for k in V if V[k]))
    num = lambda L, n=6: [(at, t, g(x) if g(x) is not None else 0.) for at, t, x in L[:n]]
    A, B, C, N, O, E, X = (num(V[k]) for k in ("cfo", "cfi", "cff", "net", "open", "close", "fx")); A.sort(key=lambda x: (not re.search(r"activ|acti", x[1].lower()), -x[0]))
    if not N and not (O and E): return None, "no change in cash printed"
    vals = [v for L in (A, B, C, N) for _, _, v in L]; dec = any(v != int(v) for v in vals); W = [(at, v) for at, _, v in N] + [(99999, round(e - o, 4)) for oa, _, o in O[:2] for ea, _, e in E[:2] if ea > oa]
    fx = [0.] + [v for _, _, v in X if v]; B = B or [(-1, "", 0.)]; C = C or [(99998, "", 0.)]
    for signs in (((1, 1),) if not ocr else ((1, 1), (-1, 1), (1, -1), (-1, -1))):      # a bracket lost in the picture: investing or financing may turn its sign, never the operating line
        for n, (ia, ta, a) in enumerate(A):
            for m, (ib, tb, b) in enumerate(sorted(B, key=lambda x: -x[0])):
                if ib != -1 and ib < ia and not re.search("activ", ta.lower()): continue
                for o, (ic, tc, c) in enumerate(sorted(C, key=lambda x: -x[0])):
                    if b == c == 0 and len(vals) < 4: continue
                    for z, f in enumerate(fx):
                        for iw, w in W:
                            big = max(abs(a), abs(b), abs(c)); first = n == m == o == z == 0; tol = (.035 if dec else 2.01 if first else 1.01) + 1e-6 * big
                            if big == 0 or (not first or signs != (1, 1)) and big < (50 if not dec else .5): continue
                            x = a + signs[0] * b + signs[1] * c + f
                            if abs(x - w) <= tol or (w > 0 and x < 0 and iw != 99999 and re.search("decrease", "".join(t for at, t, _ in N if at == iw).lower()) and abs(x + w) <= tol):
                                return dict(cfo=a, cfi=signs[0] * b, cff=signs[1] * c, net=round(x, 4), how="as printed" if signs == (1, 1) else "sign of a bracket repaired", capex=abs(cap) if cap is not None else None, label=ta.strip()[-80:], col=col), "ok"
    return None, f"does not add up {[x[2] for x in A][:3]} {[x[2] for x in B][:3]} {[x[2] for x in C][:3]} -> {[w for _, w in W][:3]}"
def is_cf(t): t = re.sub(r"\s+", " ", t.lower()); return ("operating activit" in t or "operating activ" in t or "operations" in t) and ("investing activ" in t or "financing activ" in t) and "cash" in t and not re.search(r"(we have|our) (audited|reviewed)", t)
def base(pages, i):
    t = " ".join(" ".join(x[4] for x in r) for r in pages[i][1][:10]).lower() or pages[i][0][:700].lower()
    for j, u in [(i, t)] + [(j, (pages[j][0] or "")[:2500].lower()) for j in range(i, max(-1, i - 4), -1) if pages[j]]:
        c, s = "consolidated" in u, "standalone" in u
        if c != s: return "Consolidated" if c else "Standalone"
    return None
def rows(pg):
    r = rr.rows_of(pg); hit = lambda a: sum(bool(kind(rr.split_row(x)[0])) for x in a)
    if hit(r) >= 3: return r
    w = pg.get_text("words"); flip = rr.rows_of(rr.OcrPage([(-x[2], -x[3], -x[0], -x[1]) + tuple(x[4:]) for x in w])) if w else []
    return max((r, rr.rows_of(pg, 90), rr.rows_of(pg, 270), flip), key=hit)
def read(pdf, q=None):
    import fitz
    d = fitz.open(stream=pdf, filetype="pdf"); n = len(d); T = [pg.get_text("text") for pg in d]; why = []; out = []
    def go(pages, cand, ocr):
        last = -9
        for i in cand:
            if i - last < 2 and out: continue
            v, w = statement(pages, i, ocr, q)
            if not v: why.append(f"page {i + 1}: {w}"); continue
            u = units("\n".join(" ".join(x[4] for x in r) for r in pages[i][1][:14]))
            for s in (pages[i][0], *(pages[j][0] for j in range(i - 1, max(-1, i - 5), -1) if pages[j])):
                if len(u) == 1: break
                u = units(s)
            if len(u) != 1: why.append(f"page {i + 1}: unit unclear {sorted(u)}"); continue
            k = K[next(iter(u))]; out.append({**{a: round(b * k, 4) if isinstance(b, float) else b for a, b in v.items()}, "unit": next(iter(u)), "cons": base(pages, i), "page": i + 1, "via": "ocr" if ocr else "text"}); last = i
    C = [i for i, t in enumerate(T) if is_cf(t)]
    if C:
        P = [None] * n
        for j in sorted({j for i in C for j in range(i - 4, i + 3) if 0 <= j < n}): P[j] = (T[j], rows(d[j]) if any(0 <= j - i < 3 for i in C) else [])
        go(P, C, False)
    if not out and os.environ.get("NOOCR"):
        for i in C[:1]: why.append("LINES " + " / ".join(rr.split_row(r)[0][-70:] + " " + str(rr.split_row(r)[1][:3]) for j in (i, i + 1) if j < n and P[j] for r in P[j][1] if re.search(r"cash|net |activit|opening|closing", " ".join(w[4] for w in r).lower()))[:1800])
        return out, why + ([] if C else [f"no text page with a cash flow; {sum(len(t.strip()) < 250 for t in T)} of {n} pages are pictures"])
    if not out:
        S = C or [i for i, t in enumerate(T) if len(t.strip()) < 250][:45]; low = {i: T[i] for i in C}; hit = list(C)      # pictures only: a quick look finds the page, then it is read properly
        for i in ([] if C else S):
            if time.time() - T1[0] > 200: why.append("took too long"); break
            try: low[i] = " ".join(w[4] for w in rr._ocr_words(d[i], 0, 130)[0])
            except Exception: continue
            if is_cf(low[i]): hit.append(i)
        if not hit: return out, why + ["no cash flow page found" + (" (pictures)" if S else "")]
        for eng in ("tess", "rapid"):
            os.environ["RULE_OCR_ENGINE"] = eng; P = [None] * n
            for i in low: P[i] = (low[i], [])
            for i in sorted({j for h in hit[:3] for j in (h, h + 1) if j < n}):
                if time.time() - T1[0] > 300: why.append("took too long"); break
                try: ws, cf = rr._ocr_words(d[i]); op = rr.OcrPage(ws); P[i] = (op.get_text("text"), rr.rows_of(op))
                except Exception as e: why.append(type(e).__name__)
            go(P, [h for h in hit[:3] if P[h] and P[h][1]], True)
            if out: break
    if len(out) == 2 and [v["cons"] for v in out].count(None) == 1: k = next(v["cons"] for v in out if v["cons"]); next(v for v in out if not v["cons"])["cons"] = "Standalone" if k == "Consolidated" else "Consolidated"
    return out, why
T1 = [0]
def work(t):
    k, pdf, q = t; T1[0] = time.time()
    try: return k, *read(pdf, q)
    except Exception as e: return k, [], ["error " + type(e).__name__ + " " + str(e)[:80]]
S = requests.Session(); S.headers.update(UA)
def pdf(att):
    for f in ("AttachLive", "AttachHis"):
        try:
            r = S.get(f"https://www.bseindia.com/xml-data/corpfiling/{f}/{att}", timeout=60); time.sleep(.3)
            if r.status_code in (401, 403, 429): raise SystemExit(f"refused {r.status_code}")
            if r.content[:4] == b"%PDF": return r.content
        except requests.RequestException: pass
    return None
def dump(fo, rows, fn, st):
    H = {(r["code"], r["q"], r["cons"]): r for r in map(json.loads, open(fo))} if os.path.exists(fo) else {}
    for r in rows: H[(r["code"], r["q"], r["cons"])] = r
    with open(fo + ".t", "w") as f: [f.write(json.dumps(H[k], ensure_ascii=False) + "\n") for k in sorted(H, key=str)]
    os.replace(fo + ".t", fo); json.dump(st, open(fn, "w")); return len(H)
def main():
    arg = sys.argv[1:]
    if arg[0] == "show":      # show ATTACHMENT: the lines of the statement as read, for a check by eye
        import fitz
        d = fitz.open(stream=pdf(arg[1]), filetype="pdf"); T1[0] = time.time()
        for i, pg in enumerate(d):
            t = pg.get_text("text"); ws = None
            if len(t.strip()) < 250: ws = rr._ocr_words(pg)[0]; t = " ".join(w[4] for w in ws)
            if not is_cf(t): continue
            print("PAGE", i + 1, "unit", units(t))
            for r in (rr.rows_of(rr.OcrPage(ws)) if ws else globals()["rows"](pg)): print("  ", " ".join(w[4] for w in r)[:170])
        return
    mc = json.load(open(f"{ROOT}/mcap/mcap.json")); known = collections.defaultdict(dict); check = arg[0] == "check"
    for l in open(f"{ROOT}/balance/numbers.jsonl"):
        r = json.loads(l); q = {"31-MAR-2026": 129, "30-SEP-2026": 131, "31-MAR-2025": 125, "30-SEP-2025": 127, "31-MAR-2027": 133}.get(r.get("to")); n = r.get("n") or {}
        if q and n.get("cfo_ytd") is not None: known[(str((mc.get(r["isin"]) or {}).get("s")), q)][r["cons"]] = n
    raw = collections.defaultdict(list)
    for l in open(f"{ROOT}/result_events/bse_raw.jsonl"):
        x = json.loads(l); q = x.get("qcode"); h = (x.get("head") or "").lower()
        if not q and x["filed"][5:7] in ("04", "05", "06") and re.search(r"audited|year ended", h) and "unaudited" not in h: q = 129 + (int(x["filed"][:4]) - 2026) * 4
        if x.get("att") and q: raw[(str(x["code"]), q)].append(x)
    Q = [129, 131] if check else [int(a) for a in arg]; isin = {str(v.get("s")): (k, v) for k, v in mc.items() if isinstance(v, dict) and v.get("s")}
    L = [(c, q) for c, q in raw if q in Q and c in isin and ((c, q) in known) == check]; random.seed(7)
    if check: random.shuffle(L); L = L[:int(arg[1])]
    sh = os.environ.get("SHARD") or "0/1"; st = {}; fn = f"{OUT}/_done_{sh.split('/')[0]}.json"
    if not check:
        os.makedirs(OUT, exist_ok=True); st = json.load(open(fn)) if os.path.exists(fn) else {}; only = set((os.environ.get("ONLY") or "").split(",")) - {""}
        try: first = {x["code"] for x in json.load(open(f"{ROOT}/coverage/small_gaps.json"))}
        except Exception: first = set()
        L = sorted((t for t in L if f"{t[0]}|{t[1]}" not in st and (not only or t[0] in only)), key=lambda t: (t[0] not in first, -(t[1] == 129), t[0])); L = L[:MAXN] if MAXN else L
    a, b = map(int, sh.split("/")); L = [t for t in L if int(t[0]) % b == a]
    print("documents to read", len(L), flush=True); rows = []; fo = f"{OUT}/numbers_{sh.split('/')[0]}.jsonl"; W = collections.Counter(); good = bad = capok = capn = 0; BAD = []
    def take(c, q, o, why, x):
        nonlocal good, bad, capok, capn
        if not check:
            st[f"{c}|{q}"] = "ok" if o else why[-1][:90] if why else "nothing"
            for v in o: rows.append({"code": c, "isin": isin[c][0], "q": f"{2026 + (q - 128) // 4}-{[12, 3, 6, 9][(q - 128) % 4]:02d}" if (q - 128) % 4 else f"{2025 + (q - 128) // 4}-12", "filed": x["filed"][:10], "att": x["att"], **v})
            W[re.sub(r"[\d.\-]+", "#", st[f"{c}|{q}"])[:60]] += 1; return
        if not o: W[re.sub(r"[\d.\-]+", "#", why[-1] if why else "nothing")[:70]] += 1; BAD.append((isin[c][1].get("n") or c, q, why[:4])); return
        for v in o:
            kk = known[(c, q)]; z = kk.get(v["cons"]) or (next(iter(kk.values())) if len(kk) == 1 and not v["cons"] else None)
            if not v["cons"]: W["statement does not say standalone or consolidated"] += 1; z = next((y for y in kk.values() if abs(v["cfo"] - y["cfo_ytd"]) <= .02 + .005 * abs(y["cfo_ytd"])), None)
            if not z: W["read, but other basis than ours"] += 1; continue
            e = abs(v["cfo"] - z["cfo_ytd"]) <= .02 + .005 * abs(z["cfo_ytd"]); good += e; bad += not e; W["read " + v["via"] + (" right" if e else " WRONG")] += 1
            if z.get("capex_ytd") is not None and v.get("capex") is not None: capn += 1; capok += abs(v["capex"] - abs(z["capex_ytd"])) <= .02 + .01 * abs(z["capex_ytd"])
            if not e: print("  differs", c, q, v, "NSE file:", {a: z.get(a) for a in ("cfo_ytd", "cfi_ytd", "cff_ytd")}, x["att"], flush=True)
    with ProcessPoolExecutor(os.cpu_count() or 2) as ex:
        F = {}; it = iter(L); k = 0; end = False
        while True:
            while not end and len(F) < 10:
                t = next(it, None)
                if t is None or time.time() - T0 > BUD: end = True; break
                x = sorted(raw[t], key=lambda x: x["filed"])[0]; b = pdf(x["att"])
                if not b: take(*t, [], ["pdf not downloadable"], x); continue
                F[ex.submit(work, (t, b, t[1]))] = (t, x)
            if not F: break
            f = next(as_completed(F)); t, x = F.pop(f); _, o, why = f.result(); take(*t, o, why, x); k += 1
            if k % 25 == 0 and not check: dump(fo, rows, fn, st)
            if k % 50 == 0: print(k, "documents", good, "right", bad, "wrong", len(rows), "rows", round(time.time() - T0), "s", flush=True)
    for a, n in W.most_common(25): print("  ", n, a)
    if check:
        print("RIGHT", good, "WRONG", bad, "| capital spending right", capok, "of", capn)
        for b in [b for b in BAD if "LINES" in str(b)][:10]: print("   not read", str(b)[:700])
        return
    print("rows now", dump(fo, rows, fn, st), "documents done", len(st))
if __name__ == "__main__": main()

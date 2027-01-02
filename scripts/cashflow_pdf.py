"""Cash flow statement out of the March and September result PDFs, for companies whose cash flow no data file gives us (mostly BSE-only). Plain rules, free, no AI.
Kept only when the statement adds up: operations + investing + financing = change in cash (or closing minus opening cash). Values in Rs crore, from April up to the quarter end.
python3 scripts/cashflow_pdf.py 129 131          result quarters by BSE number (129 = March 2026, 131 = September 2026) -> store/cashflow_pdf/numbers.jsonl, state _done.json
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
def statement(pages, i, ocr):
    """The cash flow statement that starts on page i. pages: list of (text, rows)."""
    R = []; J = list(joined(pages[i][1]))
    for j in range(i + 1, min(i + 3, len(pages))):
        if pages[j] and not re.search(r"auditor|limited review", pages[j][0][:300].lower()): J += joined(pages[j][1])
    V = {}; cap = None
    for l, p, n in J:
        for s in (l, p + " " + l):
            k = kind(s)
            if k and k not in V: V[k] = (s, n); break
            if k == "net" and "close" not in V: V.setdefault("net", (s, n)); break
        if cap is None and re.search(CAP, (l if len(l) > 14 else p + " " + l).lower()) and not re.search("sale|proceed", l.lower()[:12]): cap = n
        if "close" in V and len(V) >= 5: break
    if not all(k in V for k in ("cfo", "cfi")): return None, "lines not found " + ",".join(sorted(V))
    g = lambda k: (V[k][1][0] if V[k][1][0] is not None else 0.) if k in V and V[k][1] else None
    a, b, c, n, op, cl = (g(k) for k in ("cfo", "cfi", "cff", "net", "open", "close")); c = 0. if c is None else c
    want = [x for x in (n, round(cl - op, 4) if None not in (cl, op) else None) if x is not None]
    if not want: return None, "no change in cash printed"
    dec = any(v is not None and v != int(v) for k in V for v in V[k][1]); tol = lambda w: (.06 if dec else 3.01) + 2e-5 * max(abs(a), abs(b), abs(c)); ok = None
    for w in want:
        if abs(a + b + c - w) <= tol(w) or abs(a + b + c + w) <= tol(w) and w == n and w > 0: ok = (a, b, c, a + b + c, "as printed"); break
    if not ok and ocr:      # a bracket lost in the picture: investing or financing may turn its sign, never the operating line
        for sb, sc in ((-1, 1), (1, -1), (-1, -1)):
            for w in want:
                if abs(a + sb * b + sc * c - w) <= tol(w): ok = (a, sb * b, sc * c, w, "sign of a bracket repaired")
            if ok: break
    if not ok: return None, f"does not add up {a} {b} {c} -> {want}"
    if abs(a) + abs(b) + abs(c) == 0: return None, "all zero"
    return dict(cfo=a, cfi=ok[1], cff=ok[2], net=ok[3], how=ok[4], capex=abs(cap[0]) if cap and cap[0] is not None else None, label=V["cfo"][0][:80]), "ok"
def is_cf(t): t = re.sub(r"\s+", " ", t.lower()); return ("operating activit" in t or "operating activ" in t or "operations" in t) and ("investing activ" in t or "financing activ" in t) and "cash" in t and not re.search(r"(we have|our) (audited|reviewed)", t)
def base(pages, i):
    for j in range(i, max(-1, i - 3), -1):
        t = (pages[j][0] if pages[j] else "")[:900 if j == i else 4000].lower(); c, s = "consolidated" in t, "standalone" in t
        if c != s: return "Consolidated" if c else "Standalone"
    return None
def read(pdf):
    import fitz
    d = fitz.open(stream=pdf, filetype="pdf"); n = len(d); T = [pg.get_text("text") for pg in d]; why = []; out = []
    def go(pages, cand, ocr):
        last = -9
        for i in cand:
            if i - last < 2 and out: continue
            v, w = statement(pages, i, ocr)
            if not v: why.append(f"page {i + 1}: {w}"); continue
            u = units("\n".join(" ".join(x[4] for x in r) for r in pages[i][1][:14]))
            for s in (pages[i][0], *(pages[j][0] for j in range(i - 1, max(-1, i - 4), -1) if pages[j])):
                if len(u) == 1: break
                u = units(s)
            if len(u) != 1: why.append(f"page {i + 1}: unit unclear {sorted(u)}"); continue
            k = K[next(iter(u))]; out.append({**{a: round(b * k, 4) if isinstance(b, float) else b for a, b in v.items()}, "unit": next(iter(u)), "cons": base(pages, i), "page": i + 1, "via": "ocr" if ocr else "text"}); last = i
    C = [i for i, t in enumerate(T) if is_cf(t)]
    if C:
        need = sorted({j for i in C for j in (i - 3, i - 2, i - 1, i, i + 1, i + 2) if 0 <= j < n}); P = [None] * n
        for j in need:
            r = rr.rows_of(d[j])
            if j in C and not rr._looks_like_table(r) and not any(kind(rr.split_row(x)[0]) for x in r):
                for rot in (90, 270):
                    a = rr.rows_of(d[j], rot)
                    if any(kind(rr.split_row(x)[0]) for x in a): r = a; break
            P[j] = (T[j], r)
        go(P, C, False)
    if out: return out, why
    if os.environ.get("NOOCR"): 
        for i in C[:1]: why.append("LINES " + " / ".join(rr.split_row(r)[0][-70:] + " " + str(rr.split_row(r)[1][:3]) for j in (i, i + 1) if j < n and P[j] for r in P[j][1] if re.search(r"cash|net |activit|opening|closing", " ".join(w[4] for w in r).lower()))[:1800])
        return out, why + ([] if C else [f"no text page with a cash flow; {sum(len(t.strip()) < 250 for t in T)} of {n} pages are pictures"])
    S = [i for i, t in enumerate(T) if len(t.strip()) < 250][:45] or (C if C else [])      # pictures only: a quick look finds the page, then it is read properly
    if not S: return out, why or ["no cash flow statement in the document"]
    low = {}; hit = []
    for i in S:
        if time.time() - T1[0] > 240: why.append("took too long"); break
        try: ws, cf = rr._ocr_words(d[i], 0, 130)
        except Exception: continue
        low[i] = " ".join(w[4] for w in ws)
        if is_cf(low[i]): hit.append(i)
        elif hit and i > hit[-1] + 1 and len(hit) > 1: break
    if not hit: return out, why + ["scanned: no cash flow page found"]
    for eng in ("tess", "rapid"):
        os.environ["RULE_OCR_ENGINE"] = eng; P = [None] * n
        for i in low: P[i] = (low[i], [])
        for i in sorted({j for h in hit for j in (h, h + 1) if j < n}):
            try: ws, cf = rr._ocr_words(d[i]); op = rr.OcrPage(ws); P[i] = (op.get_text("text"), rr.rows_of(op))
            except Exception as e: why.append(type(e).__name__)
        go(P, hit, True)
        if out: break
    return out, why
T1 = [0]
def work(t):
    k, pdf = t; T1[0] = time.time()
    try: return k, *read(pdf)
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
def main():
    arg = sys.argv[1:]; mc = json.load(open(f"{ROOT}/mcap/mcap.json")); known = collections.defaultdict(dict); check = arg[0] == "check"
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
    st = {}; fn = f"{OUT}/_done.json"
    if not check:
        os.makedirs(OUT, exist_ok=True); st = json.load(open(fn)) if os.path.exists(fn) else {}; only = set((os.environ.get("ONLY") or "").split(",")) - {""}
        try: first = {x["code"] for x in json.load(open(f"{ROOT}/coverage/small_gaps.json"))}
        except Exception: first = set()
        L = sorted((t for t in L if f"{t[0]}|{t[1]}" not in st and (not only or t[0] in only)), key=lambda t: (t[0] not in first, -(t[1] == 129), t[0])); L = L[:MAXN] if MAXN else L
    print("documents to read", len(L), flush=True); rows = []; W = collections.Counter(); good = bad = capok = capn = 0; BAD = []
    def take(c, q, o, why, x):
        nonlocal good, bad, capok, capn
        if not check:
            st[f"{c}|{q}"] = "ok" if o else why[-1][:90] if why else "nothing"
            for v in o: rows.append({"code": c, "isin": isin[c][0], "q": f"{2026 + (q - 128) // 4}-{[12, 3, 6, 9][(q - 128) % 4]:02d}" if (q - 128) % 4 else f"{2025 + (q - 128) // 4}-12", "filed": x["filed"][:10], "att": x["att"], **v})
            W[re.sub(r"[\d.\-]+", "#", st[f"{c}|{q}"])[:60]] += 1; return
        if not o: W[re.sub(r"[\d.\-]+", "#", why[-1] if why else "nothing")[:70]] += 1; BAD.append((isin[c][1].get("n") or c, q, why[:4])); return
        for v in o:
            kk = known[(c, q)]; z = kk.get(v["cons"]) or (next(iter(kk.values())) if len(kk) == 1 and not v["cons"] else None)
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
                F[ex.submit(work, (t, b))] = (t, x)
            if not F: break
            f = next(as_completed(F)); t, x = F.pop(f); _, o, why = f.result(); take(*t, o, why, x); k += 1
            if k % 50 == 0: print(k, "documents", good, "right", bad, "wrong", len(rows), "rows", round(time.time() - T0), "s", flush=True)
    for a, n in W.most_common(25): print("  ", n, a)
    if check:
        print("RIGHT", good, "WRONG", bad, "| capital spending right", capok, "of", capn)
        for b in [b for b in BAD if "LINES" in str(b)][:22]: print("   not read", *b)
        return
    fo = f"{OUT}/numbers.jsonl"; H = {(r["code"], r["q"], r["cons"]): r for r in map(json.loads, open(fo))} if os.path.exists(fo) else {}
    for r in rows: H[(r["code"], r["q"], r["cons"])] = r
    with open(fo + ".t", "w") as f: [f.write(json.dumps(H[k], ensure_ascii=False) + "\n") for k in sorted(H, key=str)]
    os.replace(fo + ".t", fo); json.dump(st, open(fn, "w")); print("rows now", len(H), "documents done", len(st))
if __name__ == "__main__": main()

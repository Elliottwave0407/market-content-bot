"""Call transcripts behind a link (1 Jan 2027). About 250 companies (L&T, Axis, Kotak, Maruti, Adani Ports ...) file only a one-page letter for their earnings call; the transcript sits on their own website.
Stage 1 (no AI): open every such letter, collect its links, open the link or the web page behind it, download the call PDFs, read the call date printed inside and match it to the letter (call 0 to 60 days before the letter, company name inside the text).
Stage 2 (AI, MODE=read): facts with exact quotes through the same reader and checks as concall_extract. Writes store/concall_facts_link/<month>.jsonl; concall_extract brings them into the main store.
Env: MODE=find|read, MAXN, BUDGET_MIN, WORKERS, CODES (comma list). Posts nothing."""
import json, glob, os, re, io, sys, time, collections, threading, datetime as dt, subprocess, tempfile, html, urllib.parse as up, requests
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import concall_extract as CE
from pypdf import PdfReader
S = "store/"; D = S + "concall_facts_link"; os.makedirs(D, exist_ok=True); IDX = D + "/_found.json"; STATE = D + "/_state.json"
MODE = os.environ.get("MODE", "find"); MAXN = int(os.environ.get("MAXN") or 0); BUDGET = float(os.environ.get("BUDGET_MIN") or 60) * 60; T0 = time.time(); TODAY = dt.date.today()
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "text/html,application/pdf,*/*", "Accept-Language": "en-US,en;q=0.9"}
MO = {m: k + 1 for k, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
def get(u, t=45, ref=None):
    for k in range(2):
        try:
            r = requests.get(u, headers={**UA, **({"Referer": ref} if ref else {})}, timeout=(12, t), stream=True); b = b""; t1 = time.time()
            for c in r.iter_content(262144):
                b += c
                if len(b) > 40e6 or time.time() - t1 > 90: break
            return r.status_code, b, r.url
        except Exception as e: err = type(e).__name__
        time.sleep(1)
    return 0, err.encode(), u
def clean(u):
    u = html.unescape(u).strip().rstrip(".,;)")
    if "safelinks.protection" in u:
        q = up.parse_qs(up.urlparse(u).query).get("url"); u = q[0] if q else u
    return u
def links_in(b):
    rd = PdfReader(io.BytesIO(b)); U = []; t = " ".join((p.extract_text() or "") for p in rd.pages[:4])
    for p in rd.pages[:4]:
        for a in p.get("/Annots") or []:
            try:
                x = a.get_object().get("/A") or {}
                if x.get("/URI"): U.append(str(x["/URI"]))
            except Exception: pass
    U += re.findall(r"https?://[^\s\)>\]]+", re.sub(r"(?<=[/\-_\.])\s+(?=[a-zA-Z0-9])", "", t)) + ["https://" + x for x in re.findall(r"(?<![/\.\w])www\.[^\s\)>\]]+/[^\s\)>\]]+", t)]
    return [u for u in dict.fromkeys(clean(u) for u in U) if not re.search(r"mailto|bseindia|nseindia|choruscall|webex|zoom\.us|youtube|youtu\.be|\.mp3|\.mp4|\.wav|teams\.microsoft|facebook|linkedin|twitter", u, re.I)]
def text(b):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(b); f.flush()
        try: return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True, timeout=120).stdout
        except Exception: return ""
def call_date(t):
    h = t[:6000]; C = collections.Counter()
    for m in re.finditer(r"(?<!\d)(\d{1,2})\s*(?:st|nd|rd|th)?[\s,\-]*(?:of\s+)?([A-Za-z]{3,9})[\s,\-\.']*(20\d\d)", h): _add(C, m[3], m[2], m[1])
    for m in re.finditer(r"([A-Za-z]{3,9})\s+(\d{1,2})\s*(?:st|nd|rd|th)?[\s,]+(20\d\d)", h): _add(C, m[3], m[1], m[2])
    for m in re.finditer(r"(?<!\d)(\d{1,2})[\./\-](\d{1,2})[\./\-](20\d\d)", h):
        try: C[dt.date(int(m[3]), int(m[2]), int(m[1]))] += 1
        except ValueError: pass
    return [d for d, _ in C.most_common(6) if dt.date(2024, 3, 1) <= d <= TODAY]
def _add(C, y, m, d):
    k = MO.get(m[:3].lower())
    if k:
        try: C[dt.date(int(y), k, int(d))] += 1
        except ValueError: pass
def letters():
    """company code -> letters without a read copy within 14 days"""
    ok = collections.defaultdict(list); sk = collections.defaultdict(list); nm = {}
    for f in glob.glob(S + "concall_facts/20*.jsonl") + glob.glob(D + "/20*.jsonl"):
        for l in open(f):
            r = json.loads(l); d = dt.date.fromisoformat(r["day"]); c = str(r["code"])
            if r.get("items"): ok[c].append(d)
            elif r.get("skip") in ("short_or_scanned", "no_text"): sk[c].append(r); nm[c] = r["name"]
    return {c: [r for r in L if not any(abs((d - dt.date.fromisoformat(r["day"])).days) <= 14 for d in ok[c])] for c, L in sk.items()}, nm
def company(c, L, name):
    """all call PDFs reachable from this company's letters: [(date, url, words)]"""
    pages, pdfs, why = [], [], collections.Counter()
    for r in L:
        src = r.get("src") or ""; b = b""
        for u in dict.fromkeys((src, src.replace("AttachLive", "AttachHis"))):
            s, b, _ = get(u, ref="https://www.bseindia.com/")
            if b[:1024].find(b"%PDF") >= 0: break
        try: U = links_in(b)
        except Exception: U = []
        why["letters" if U else "letters without a link"] += 1
        for u in U: (pdfs if re.search(r"\.pdf(\?|$)", u, re.I) else pages).append(u)
    pages = sorted(dict.fromkeys(pages), key=lambda u: 0 if re.search("transcri", u, re.I) else 1)[:16]; pdfs = list(dict.fromkeys(pdfs)); more = []
    for u in pages:
        s, b, fin = get(u)
        if b[:1024].find(b"%PDF") >= 0: pdfs.append(u); continue
        why[f"page {s}"] += 1; t = b.decode("utf-8", "ignore")
        for m in re.finditer(r"""["'(=]([^"'()<>\s]+?\.pdf[^"'()<>\s]*)""", t, re.I):
            a = html.unescape(m[1].replace("\\/", "/")); ctx = re.sub(r"<[^>]+>", " ", t[max(0, m.start() - 250): m.end() + 250])
            sc = 2 * bool(re.search(r"transcri", a, re.I)) + bool(re.search(r"transcri", ctx, re.I)) + bool(re.search(r"earning|con-?call|conference|analyst", a + ctx, re.I))
            if sc: more.append((-sc, up.urljoin(fin, a)))
        for m in re.finditer(r"""href=["']([^"']+)["'][^>]*>((?:(?!</a>).){0,300})""", t, re.I | re.S):      # a link named transcript whose address does not end in .pdf
            if re.search(r"transcri", m[1] + m[2], re.I) and not re.search(r"\.pdf|^#|javascript|mailto|\.mp[34]", m[1], re.I): more.append((-2, up.urljoin(fin, html.unescape(m[1]))))
    best = {}
    for k, u in more: best[u] = min(k, best.get(u, 0))
    pdfs += sorted(best, key=best.get)
    out = []; w1 = [w for w in re.findall(r"[a-z]+", name.lower()) if w not in ("the", "ltd", "limited", "india", "and", "of")][:1]; want = [dt.date.fromisoformat(r["day"]) for r in L]
    for u in list(dict.fromkeys(pdfs))[:45]:
        s, b, _ = get(u, 60)
        if b[:1024].find(b"%PDF") < 0: why[f"pdf link {s}"] += 1; continue
        t = text(b); n = len(t.split())
        if n < 1500: why["pdf without call text"] += 1; continue
        if w1 and w1[0] not in t.lower(): why["other company"] += 1; continue
        ds = [d for d in call_date(t) if any(0 <= (x - d).days <= 60 for x in want)]
        if not ds: why["no matching date"] += 1; continue
        if not re.search(r"moderator|operator|good (morning|afternoon|evening)|question", t, re.I): why["not a call"] += 1; continue
        out.append((ds[0].isoformat(), u, n)); why["TRANSCRIPT"] += 1
    return out, dict(why)
def find():
    L, nm = letters(); cap = {str(v.get("s")): v.get("m") or 0 for v in json.load(open(S + "mcap/mcap.json")).values()}
    try: I = json.load(open(IDX))
    except Exception: I = {}
    pick = [x for x in os.environ.get("CODES", "").split(",") if x]
    C = sorted([c for c in L if L[c] and (not pick or c in pick) and (pick or (I.get(c) or {}).get("tries", 0) < 2 or max(r["day"] for r in L[c]) > (I.get(c) or {}).get("seen", ""))], key=lambda c: -cap.get(c, 0))[:MAXN or None]; lock = threading.Lock(); tot = collections.Counter(); print("companies to look at", len(C), "letters", sum(len(L[c]) for c in C), flush=True)
    def one(c):
        if time.time() - T0 > BUDGET: return
        try: T, why = company(c, L[c], nm[c])
        except Exception as e: T, why = [], {"error " + type(e).__name__: 1}
        R = []; used = set()
        for d, u, n in sorted(T, key=lambda z: -z[2]):      # one entry per call; its letter is the first one filed on or after the call
            if d in used: continue
            used.add(d); z = min((r for r in L[c] if 0 <= (dt.date.fromisoformat(r["day"]) - dt.date.fromisoformat(d)).days <= 60), key=lambda r: r["day"]); R.append({"key": z["key"], "code": c, "name": nm[c], "day": z["day"], "call": d, "url": u, "words": n})
        with lock:
            old = {x["key"]: x for x in (I.get(c) or {}).get("calls", [])}; old.update({x["key"]: x for x in R}); I[c] = {"name": nm[c], "calls": list(old.values()), "why": why, "seen": max(r["day"] for r in L[c]), "tries": (I.get(c) or {}).get("tries", 0) + 1}; json.dump(I, open(IDX, "w"), indent=0, ensure_ascii=False); tot["companies with calls"] += bool(R); tot["calls"] += len(R); tot["companies"] += 1
            print(f"{nm[c][:38]:38} letters {len(L[c]):3} calls {len(R):3}", why, flush=True)
    with ThreadPoolExecutor(int(os.environ.get("WORKERS") or 8)) as ex: list(ex.map(one, C))
    print("RESULT", dict(tot)); state()
def have():
    H = {}
    for f in glob.glob(D + "/20*.jsonl"):
        for l in open(f): r = json.loads(l); H[r["key"]] = r
    return H
def state(progressed=1):
    I = json.load(open(IDX)) if os.path.exists(IDX) else {}; H = have(); left = [x for v in I.values() for x in v["calls"] if x["key"] not in H and x.get("fails", 0) < 3]
    json.dump({"remaining": len(left), "progressed": progressed, "found": sum(len(v["calls"]) for v in I.values()), "read": len(H)}, open(STATE, "w")); print("left to read", len(left)); return left
def read():
    left = sorted(state(), key=lambda x: x["day"], reverse=True)[:MAXN or None]; H = have(); lock = threading.Lock(); n = [0]
    def one(x):
        if time.time() - T0 > BUDGET: return
        s, b, _ = get(x["url"], 60); t = CE.prep(text(b)) if b[:1024].find(b"%PDF") >= 0 else ""
        if len(t.split()) < 1000: print(x["name"], x["day"], "no text", s); return
        raw = []; bad = 0; C = CE.chunks(t)
        for ch in C:
            g = next((g for g in (CE.call(m, ch) for m in CE.MODELS) if g is not None), None)
            if g is None: bad += 1
            else: raw += g.get("items") or []
        if bad: print(x["name"], x["day"], "failed parts", bad, flush=True); return
        ok = CE.verify(raw, t)
        with lock:
            H[x["key"]] = {"key": x["key"], "code": x["code"], "name": x["name"], "day": x["day"], "v": CE.SCHEMA_V, "src": x["url"], "call": x["call"], "via": "company website", "words": len(t.split()), "model": CE.MODELS[0].split("/")[-1], "n_raw": len(raw), "n_ok": len(ok), "items": ok, "at": dt.datetime.now(CE.IST).strftime("%Y-%m-%d %H:%M")}
            n[0] += 1; by = collections.defaultdict(list); print(x["name"][:34], x["call"], "facts", len(ok), "of", len(raw), flush=True)
            for r in H.values(): by[r["day"][:7]].append(r)
            with open(f"{D}/{x['day'][:7]}.jsonl", "w") as fh: fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(by[x["day"][:7]], key=lambda r: (r["day"], r["code"])))
    with ThreadPoolExecutor(int(os.environ.get("WORKERS") or 6)) as ex: list(ex.map(one, left))
    state(n[0]); print("RESULT read", n[0])
if __name__ == "__main__": find() if MODE == "find" else read()

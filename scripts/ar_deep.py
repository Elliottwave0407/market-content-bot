"""Annual report DEEP reader (pilot, 25 Nov 2026). Reads the WHOLE report in chunks, extracts literal facts only (no PDF stored), merges across chunks.
Writes store/<OUT_DIR>/<ISIN>_<FY>.json. Key from env NVIDIA_API_KEY (never printed). env: OUT_DIR, FY, ISINS (comma list) or MAXN, BUDGET_MIN, CHUNK, MAXCHUNKS."""
import os, re, io, json, time, zipfile, subprocess, tempfile, sys, requests, bisect
from concurrent.futures import ThreadPoolExecutor
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store") + "/"
OUT = R + os.environ.get("OUT_DIR", "annual_report_deep_dry") + "/"; os.makedirs(OUT, exist_ok=True)
FY = int(os.environ.get("FY", "2026")); BUDGET = float(os.environ.get("BUDGET_MIN", "40")) * 60; MAXN = int(os.environ.get("MAXN", "5"))
CHUNK = int(os.environ.get("CHUNK", "40000")); MAXCH = int(os.environ.get("MAXCHUNKS", "75"))
MODEL = os.environ.get("MODEL", "nvidia/nemotron-3-ultra-550b-a55b"); NV = os.environ.get("NVIDIA_API_KEY", "").strip()
H = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.bseindia.com/"}
PROMPT = """You read ONE part of an Indian listed company's annual report. Extract ONLY what is literally stated in this part. Return ONLY JSON; omit keys with nothing; never guess or infer; no opinions. Amounts in Rs crore (convert lakh/million if stated), keep units otherwise.
{"business":{"description":"what the company does, 1-2 sentences","products":[{"name":"","share_of_revenue_pct":null,"note":""}],"customers":[""],"geographies":[{"name":"","share_pct":null}],"plants":[{"location":"","capacity":""}],"raw_materials":[""],"competitors_named":[""],"value_chain_position":"manufacturer|contractor|trader|service|other","end_markets":[""],"brands_or_certifications":[""]},
"outlook":[{"statement":"","period":""}],"capex_plans":[{"item":"","amount_cr":null,"timeline":""}],"orders_or_contracts":[{"statement":"","value_cr":null}],"risks":[""],
"subsidiaries":[{"name":"","holding_pct":null,"business":""}],"related_party":[{"party":"","nature":"","amount_cr":null}],"contingent_liabilities":[{"nature":"","amount_cr":null}],"borrowings":[{"lender_or_type":"","amount_cr":null,"note":""}],
"auditor":{"name":"","opinion":"","key_audit_matters":[""],"qualifications_or_emphasis":[""]},"governance":{"promoter_holding_pct":null,"promoter_pledge_pct":null,"top_shareholders":[{"name":"","pct":null}],"director_changes":[""],"auditor_change":""},
"litigation":[""],"people":{"employees":null,"key_management":[{"name":"","role":""}]},"dividend_per_share":null,"other_notable":[""]}"""
UA_ = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
def links(r):
    """every address we know for a report: the listed one, the other exchange's copy ('alt'), and the history folder of BSE"""
    L = []
    for u in [r.get("url")] + list(r.get("alt") or []):
        if not u: continue
        L.append(u)
        if "AttachLive" in u: L.append(u.replace("AttachLive", "AttachHis"))
        if "nsearchives.nseindia.in" in u: L.append(u.replace("nsearchives.nseindia.in", "nsearchives.nseindia.com"))
    return list(dict.fromkeys(L))
def pages_of(b):
    """number of pages, 0 if the file is broken or cut off"""
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(b); f.flush()
        try: return int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", f.name], capture_output=True, text=True, timeout=90).stdout).group(1))
        except Exception: return 0
def fetch(rec):
    """1 Jan 2027: 1,041 FY25 and 447 FY26 reports (Reliance, HDFC Bank, TCS ...) had been given up after ONE try at the NSE link with BSE headers; the BSE copy was known and never tried. Returns (pdf or None, why)"""
    why = []; best = (0, None)
    for u in links(rec):
        h = {"User-Agent": UA_, "Accept": "application/pdf,application/octet-stream,*/*", "Accept-Language": "en-US,en;q=0.9", "Referer": "https://www.nseindia.com/" if "nseindia" in u else "https://www.bseindia.com/"}
        for k in range(2):
            try:
                with requests.get(u, headers=h, timeout=(20, 90), stream=True) as r:
                    if r.status_code != 200: why.append(f"{u.split('/')[2]} {r.status_code}"); break
                    b = bytearray(); t_ = time.time()
                    for c in r.iter_content(1 << 20):
                        b += c
                        if len(b) > 260_000_000 or time.time() - t_ > 420: break
                b = bytes(b)
            except Exception as e: why.append(f"{u.split('/')[2]} {type(e).__name__}"); time.sleep(4); continue
            if b[:2] == b"PK":
                try:
                    z = zipfile.ZipFile(io.BytesIO(b)); n = [x for x in z.namelist() if x.lower().endswith(".pdf")]; b = z.read(max(n, key=lambda x: z.getinfo(x).file_size)) if n else b""
                except Exception: b = b""
            if b[:1024].find(b"%PDF") >= 0 and len(b) >= 5000:
                n = pages_of(b)
                if n >= 25: return b, "ok"
                why.append(f"{u.split('/')[2]} {n} pages, {len(b) / 1e6:.1f} MB")      # a cover letter or a broken file: look at the other copies
                if n > best[0]: best = (n, b)
                break
            why.append(f"{u.split('/')[2]} not a pdf ({len(b)} bytes)"); break
    return (best[1], "only " + str(best[0]) + " pages; " + "; ".join(why)[:160]) if best[1] else (None, "; ".join(why)[:200])
def text_of(pdf):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf); f.flush()
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True, timeout=600).stdout
def ocr_of(pdf):
    """scanned report: pages to pictures, then tesseract on all cores. About a second a page. Facts from it carry ocr = true and are never shown on a page without a second check."""
    from concurrent.futures import ThreadPoolExecutor as TP
    d = tempfile.mkdtemp(); f = d + "/a.pdf"; open(f, "wb").write(pdf); t_ = time.time(); MAXP = int(os.environ.get("OCR_PAGES", "320"))
    try:
        n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", f], capture_output=True, text=True, timeout=60).stdout).group(1))
    except Exception: n = MAXP
    def page(i):
        try:
            subprocess.run(["pdftoppm", "-r", "150", "-gray", "-f", str(i), "-l", str(i), "-singlefile", "-png", f, f"{d}/p{i}"], capture_output=True, timeout=90)
            return subprocess.run(["tesseract", f"{d}/p{i}.png", "-", "-l", "eng", "--psm", "6"], capture_output=True, text=True, timeout=120, env={**os.environ, "OMP_THREAD_LIMIT": "1"}).stdout
        except Exception: return ""
        finally:
            if os.path.exists(f"{d}/p{i}.png"): os.remove(f"{d}/p{i}.png")
    with TP(4) as ex: L = list(ex.map(page, range(1, min(n, MAXP) + 1)))
    os.remove(f); print("   ocr", len(L), "pages", sum(map(len, L)), "chars", round(time.time() - t_), "s", flush=True)
    return "\n".join(L)
def chunks(t):
    t = re.sub(r"[ \t]+", " ", t); t = re.sub(r"\n\s*\n+", "\n", t); out = []; i = 0
    while i < len(t) and len(out) < MAXCH:
        j = min(len(t), i + CHUNK)
        if j < len(t):
            k = t.rfind("\n", i + CHUNK - 3000, j); j = k if k > i else j
        out.append(t[i:j]); i = j
    return out, len(t)
import threading
_st = {}; MAXTOK = int(os.environ.get("MAXTOK", "4000")); _tm = {}; HARD = time.time() + BUDGET + 1800      # no new question after this moment: the job has a limit of 150 minutes and a report cut short is not saved
def _n(k): _st[k] = _st.get(k, 0) + 1
def mend(s):
    """An answer that stops in the middle: keep everything up to the last complete item and close the brackets."""
    st = []; q = esc = False; cut = None
    for i, c in enumerate(s):
        if q:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': q = False
            continue
        if c == '"': q = True
        elif c in "{[": st.append("}" if c == "{" else "]")
        elif c in "}]":
            if not st or st.pop() != c: return None
            cut = (i + 1, "".join(reversed(st)))
            if not st: break
        elif c == "," and st: cut = (i, "".join(reversed(st)))
    try: return json.loads(s[:cut[0]] + cut[1]) if cut else None
    except Exception: return None
_pace = {"gap": 1.6, "next": 0.0}; _pl = threading.Lock()
def slot():
    """Pace keeper (2 Jan 2027): the free model takes about 40 questions a minute. More at once only brought refusals (149 refusals for 81 answers). Every question waits for its turn; a refusal slows all of them, an answer speeds them up a little."""
    with _pl: t = max(time.time(), _pace["next"]); _pace["next"] = t + _pace["gap"]
    d = t - time.time()
    if d > 0: time.sleep(d)
def pace(ok):
    with _pl:
        if ok: _pace["gap"] = max(1.35, _pace["gap"] * .985)
        else: _pace["gap"] = min(12., _pace["gap"] * 1.2); _pace["next"] = max(_pace["next"], time.time() + 8)
def loops(s):
    """True when the end of an answer repeats itself: the model ran in circles until the length limit, so there is nothing more to get by asking again."""
    e = re.sub(r"\d+", "0", s[-160:]); return len(s) > 1500 and re.sub(r"\d+", "0", s).count(e[:80]) >= 4
def ask(text, depth=0):
    """2 Jan 2027: a quarter of the answers were cut off at the length limit, and the same question was then sent five more times with the same result. Now: a cut answer means the part is split in two; a badly written answer is mended or asked once more."""
    bad_json = 0
    for a in range(9):
        slot()
        if time.time() > HARD: return None
        t1 = time.time()
        try:
            r = requests.post("https://integrate.api.nvidia.com/v1/chat/completions", headers={"Authorization": "Bearer " + NV}, timeout=300,
                json={"model": MODEL, "messages": [{"role": "user", "content": PROMPT + "\n\nPART:\n" + text}], "max_tokens": MAXTOK, "temperature": 0 if not bad_json else .3, "chat_template_kwargs": {"enable_thinking": False}})
            _n(r.status_code); k_ = "s" + str(r.status_code); _tm[k_] = round(_tm.get(k_, 0) + time.time() - t1)
            pace(r.status_code != 429)
            if r.status_code in (429, 502, 503, 504): time.sleep(4); continue
            if r.status_code != 200: return None
            c0 = r.json()["choices"][0]; s = re.sub(r"<think>.*?</think>", "", c0["message"].get("content") or "", flags=re.S)
        except Exception as e: _n(type(e).__name__); time.sleep(8); continue
        k = s.find("{")
        if k < 0: return None
        long_ = c0.get("finish_reason") == "length"
        try: m = re.search(r"\{.*\}", s, re.S); o = json.loads(m.group(0))
        except Exception:
            o = None; lp = loops(s); _n("ran in circles" if lp else "cut off" if long_ else "bad json")
            if long_ and not lp and depth < 1 and len(text) > 3000:
                mid = text.rfind("\n", 0, len(text) // 2); mid = mid if mid > 500 else len(text) // 2; h1, h2 = ask(text[:mid], depth + 1), ask(text[mid:], depth + 1)
                if h1 or h2:
                    g = {}; merge(g, h1); merge(g, h2); return g
            o = mend(s[k:])
            if o: _n("mended")
            elif bad_json or lp: return None
            else: bad_json = 1; continue
        return check(o, text) if isinstance(o, dict) else None
    return None
_chk = {"kept": 0, "dropped": 0}; _ex = []
def check(o, text):
    """1 Jan 2027: every number in an answer must stand in the part it came from, as printed or converted to crore (lakh, million, thousand, rupees). Otherwise the number is removed, the fact stays."""
    T = []
    for z in re.findall(r"(?<![\w.])\d[\d,]*\.?\d*", text):
        try: T.append(float(z.replace(",", "").rstrip(".")))
        except ValueError: pass
    T.sort()
    def there(x):
        i = bisect.bisect_left(T, x)
        return any(0 <= k < len(T) and abs(T[k] - x) <= max(.006 * abs(x), 1e-9) for k in (i - 1, i, i + 1))
    def walk(d, k=None):
        if isinstance(d, dict): return {a: walk(b, a) for a, b in d.items()}
        if isinstance(d, list): return [walk(b, k) for b in d]
        if k and (k.endswith("_cr") or k.endswith("_pct") or k in ("employees", "dividend_per_share")) and d not in (None, ""):
            try: v = abs(float(str(d).replace(",", "").replace("%", "")))
            except ValueError: _chk["dropped"] += 1; return None
            good = v == 0 or there(v) or (k.endswith("_cr") and any(there(v * m) for m in (100, 10, 1e4, 1e7, 1e5)))
            _chk["kept" if good else "dropped"] += 1
            if not good and len(_ex) < 40: _ex.append((k, d))
            return d if good else None
        return d
    return walk(o)
def merge(acc, new):
    for k, v in (new or {}).items():
        if v in (None, "", [], {}): continue
        if isinstance(v, list):
            L = acc.setdefault(k, [])
            if not isinstance(L, list): continue      # 5 Dec: a chunk answered with a different type for the same key (crashed one report): keep the first
            for x in v:
                if x not in L and x not in ("", None): L.append(x)
        elif isinstance(v, dict):
            D = acc.setdefault(k, {})
            if isinstance(D, dict): merge(D, v)
        else:
            if k not in acc or acc[k] in (None, ""): acc[k] = v
    return acc
if not NV: print("NVIDIA_API_KEY missing"); sys.exit(0)
recs = {}
for l in open(R + "annual_reports/merged.jsonl"):
    r = json.loads(l)
    if r["fy"] == FY and r.get("isin") and r.get("url"): recs[r["isin"]] = r
PRI = R + "annual_report_deep/_priority.json"
want = [x for x in os.environ.get("ISINS", "").split(",") if x] or (json.load(open(PRI)) if os.path.exists(PRI) else list(recs))
t0 = time.time(); n = 0
import threading
_lk = threading.Lock(); _ocr = threading.Lock(); OUTER = int(os.environ.get("OUTER", "3"))      # 4 Dec: read several reports at once (one report at a time took ~2 min each; calls are latency-bound, 429s were rare)
def _cut(x):      # 1 Jan 2027: read up to part 25 only although the report is longer (601 large reports: notes to the accounts never read)
    try: d = json.load(open(OUT + "%s_%d.json" % (x, FY)))
    except Exception: return False
    return (not d.get("skip")) and int(d.get("chunks") or 0) == 25 and int(d.get("chars") or 0) > 25 * int(d.get("chunk") or 40000) and int(d.get("tail_tries") or 0) < 2
def _partial(x):      # 4 Dec: a report saved with failed chunks is incomplete: read it again (kept only if the new read is at least as complete)
    fn = OUT + "%s_%d.json" % (x, FY)
    try:
        d = json.load(open(fn)); return (not d.get("skip")) and d.get("chunks_ok") is not None and int(d["chunks_ok"]) < 0.8 * int(d["chunks"]) and int(d.get("reread") or 0) < 2
    except Exception: return False
def _again(x):      # a skipped report is work left: the old skip word, or not downloaded fewer than three times
    try: d = json.load(open(OUT + "%s_%d.json" % (x, FY)))
    except Exception: return False
    return bool(d.get("skip")) and (d["skip"] == "no_text_or_unfetchable" or (d["skip"] == "scanned_no_text" and not d.get("ocr_tried")) or (d["skip"] == "not_downloaded" and int(d.get("tries") or 0) < 3))
try: _mc = {k: float(v.get("m") or 0) for k, v in json.load(open(R + "mcap/mcap.json")).items()}
except Exception: _mc = {}
want = list(dict.fromkeys(list(want) + ([] if os.environ.get("ISINS") else list(recs))))
FORCE = os.environ.get("FORCE") == "1"
todo = sorted([x for x in want if recs.get(x) and _again(x)], key=lambda x: -_mc.get(x, 0)) + [x for x in want if recs.get(x) and not os.path.exists(OUT + "%s_%d.json" % (x, FY))] + sorted([x for x in want if recs.get(x) and _cut(x)], key=lambda x: -_mc.get(x, 0)) + [x for x in want if recs.get(x) and _partial(x)]      # 5 Dec: new reports first, partial re-reads after (re-reads of 24-chunk reports were eating whole runs)
if FORCE: todo = [x for x in want if recs.get(x)]      # tests: read again
if os.environ.get("ORDER") == "rev": todo = todo[::-1]      # the second model starts from the other end, so the two lanes do not meet until the list is nearly done
def one(isin):
    global n
    with _lk:
        if n >= MAXN or time.time() - t0 > BUDGET: return
        n += 1
    r = recs.get(isin); fn = OUT + "%s_%d.json" % (isin, FY)
    try:
        pdf, why_ = fetch(r); t = text_of(pdf) if pdf else ""; isocr = False
        if pdf and len(t) < 8000:
            with _ocr: t2 = ocr_of(pdf)
            if len(t2) >= 8000: t, isocr = t2, True
        if os.environ.get("FETCH_ONLY") == "1" and len(t) < 8000: print(isin, r.get("name", "")[:26], "NO TEXT", "scan" if pdf else "not downloaded", why_, flush=True); return
        if len(t) < 8000:      # two different things: could not be downloaded (tried again on later runs) and no text inside (a scan)
            tr = 0
            try: tr = int(json.load(open(fn)).get("tries") or 0)
            except Exception: pass
            json.dump({"isin": isin, "fy": FY, "src": r["url"], "skip": "scanned_no_text" if pdf else "not_downloaded", "why": why_, "mb": round(len(pdf) / 1e6, 1) if pdf else 0, "chars": len(t), "ocr_tried": bool(pdf), "tries": tr + 1}, open(fn, "w")); print(isin, r.get("name", "")[:24], "SKIP", "scanned" if pdf else why_, len(t), flush=True); return
        cs, total = chunks(t); acc = {}; ok = 0; base_ = None
        if os.environ.get("FETCH_ONLY") == "1": print(isin, r.get("name", "")[:26], "OCR" if isocr else "FETCHED", round(len(pdf) / 1e6, 1), "MB chars", total, "parts", len(cs), why_, flush=True); return
        if _cut(isin) and len(t) > 1_000_000: base_ = json.load(open(fn)); cs, _ = chunks(t[925_000:]); acc = base_.get("facts") or {}      # parts end up to 3,000 characters early, so start a little before the old cut
        with ThreadPoolExecutor(int(os.environ.get("WORKERS", "6"))) as ex:
            res = list(ex.map(ask, cs))
        for k_i, f in enumerate(res):          # one more try for any chunk that failed (14% of reports had a failed chunk)
            if not f: res[k_i] = ask(cs[k_i])
            if not res[k_i]:                   # 5 Dec: the same chunks failed again on every re-read (answer likely cut off at max_tokens -> broken JSON): ask for each half separately
                tx = cs[k_i]; mid = tx.rfind("\n", 0, len(tx) // 2) or len(tx) // 2
                h1, h2 = ask(tx[:mid]), ask(tx[mid:])
                if h1 and h2:
                    mg = {}; merge(mg, h1); merge(mg, h2); res[k_i] = mg
        if time.time() > HARD: print(isin, r.get('name', '')[:26], 'stopped by the clock, next run', flush=True); return
        for f in res:
            if f: merge(acc, f); ok += 1
        for f_ in (acc.get("business") or {},):      # tidy: case-insensitive duplicate names, cap noisy lists
            for k_ in ("products", "customers", "end_markets", "raw_materials", "competitors_named"):
                seen = set(); L = []
                for x in f_.get(k_) or []:
                    key = (x.get("name") if isinstance(x, dict) else str(x) or "").lower().strip()
                    if key and key not in seen: seen.add(key); L.append(x)
                if k_ in f_: f_[k_] = L
        if "other_notable" in acc: acc["other_notable"] = acc["other_notable"][:60]
        _old_re = 0
        if base_ is not None:
            if ok >= 0.8 * len(cs): base_.update(facts=acc, chunks=25 + len(cs), chunks_ok=int(base_.get("chunks_ok") or 0) + ok, chars=total)
            else: base_["tail_tries"] = int(base_.get("tail_tries") or 0) + 1
            json.dump(base_, open(fn, "w"), indent=1); print(isin, r["name"][:26], "rest read, parts", ok, "of", len(cs), "%ds" % (time.time() - t0), flush=True); return
        if os.path.exists(fn):
            try:
                old = json.load(open(fn)); _old_re = int(old.get("reread") or 0)
                if int(old.get("chunks_ok") or 0) >= ok and not old.get("skip") and ok < len(cs):
                    old["reread"] = _old_re + 1; json.dump(old, open(fn, "w"), indent=1)      # remember the attempt so the same reports are not retried forever
                    print(isin, "re-read no better (%d/%d), kept old" % (ok, len(cs))); return
            except Exception: pass
        json.dump({"isin": isin, "name": r["name"], "fy": FY, "src": r["url"], "model": MODEL, "chunk": CHUNK, "chars": total, "chunks": len(cs), "chunks_ok": ok, **({"ocr": True} if isocr else {}), "reread": (int(_old_re) + 1 if os.path.exists(fn) else 0), "facts": acc}, open(fn, "w"), indent=1)
        print(isin, r["name"][:26], "chars", total, "chunks %d/%d" % (ok, len(cs)), "%ds" % (time.time() - t0), "answers", _st, "numbers", _chk, flush=True)
    except Exception as e: print(isin, "error", str(e)[:80])
with ThreadPoolExecutor(OUTER) as pool:
    list(pool.map(one, todo))
print("numbers not found in the text (removed):", _ex[:40])
print("answers", _st, "seconds", _tm, "gap", round(_pace["gap"], 2), "numbers", _chk); print("done", n)

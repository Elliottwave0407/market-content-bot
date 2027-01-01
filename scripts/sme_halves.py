"""SME half-year results, filing by filing (1 Jan 2027, Mayank: fill the gaps before the season). Every SME company, every half since March 2024, from the filed PDF.
Why new: bse_pdf_results.py marked a COMPANY as finished, so 101 companies read in December never got their September 2026 half.
Work list: for each company the halves that no store holds, newest first. One filing prints three halves (current, previous, same half last year), so one read often fills three gaps.
Reader: rule reader and RapidOCR first (free, no quota), then Gemini, capped per run. Every figure passes the arithmetic check of sme_half or is left out. NVIDIA is not used (one engine rule).
Each row carries the day that half was FIRST filed, so the trading engine never sees a number before the market did.
Writes store/results_sme/s<shard>.jsonl and _done_s<shard>.json (key = filing, never the company). Env: SRC (bse|nse), SHARD, NSH, BUDGET_MIN, GEM_CAP, MAXN, ONLY (codes or symbols)."""
import os, sys, json, time, glob, gzip, collections, datetime as dt, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("RULE_OCR_ENGINE", "rapid"); os.environ.setdefault("PDF_TRIES", "1"); os.environ["NSE_SME"] = "1"
from ci_out import p, publish
import sme_doubt as sd, season, sme_half as sh, pdf_card as pc, results_fetcher as rf, gemini_read as gr, nse_results as nr
if season.is_peak() and os.environ.get("SEASON_GUARD", "1") == "1": p("results season: the AI quota belongs to the live cards"); publish(); sys.exit(0)
SRC = os.environ.get("SRC", "bse"); SH, NSH = int(os.environ.get("SHARD", "0")), int(os.environ.get("NSH", "1")); BUDGET = float(os.environ.get("BUDGET_MIN", "150")) * 60; CAP = int(os.environ.get("GEM_CAP", "60")); MAXN = int(os.environ.get("MAXN") or 0)
R = "store/"; D = R + "results_sme"; os.makedirs(D, exist_ok=True); TAG = f"{SRC}{SH}"; T0 = time.time(); GEM = [0]; _g = gr.read_pdf
def _gem(*a, **k):
    if GEM[0] >= CAP: return None, "gemini cap for this run reached"
    GEM[0] += 1; return _g(*a, **k)
gr.read_pdf = _gem
try:
    import nim_read; nim_read.read_pdf = lambda *a, **k: (None, "llm disabled in bulk run")
except Exception: pass
W = [("Sep-26", "2026-10-01", "2027-01-31"), ("Mar-26", "2026-04-01", "2026-09-30"), ("Sep-25", "2025-10-01", "2026-03-31"), ("Mar-25", "2025-04-01", "2025-09-30"), ("Sep-24", "2024-10-01", "2025-03-31"), ("Mar-24", "2024-04-01", "2024-09-30")]
mc = json.load(open(R + "mcap/mcap.json")); rows = json.load(open(R + "coverage/ledger_v2.json"))["rows"]
CO = {}
for r in rows:
    if SRC == "bse" and r["seg"] == ["BSE SME"] and (mc.get(r["isin"]) or {}).get("s"): CO[str(mc[r["isin"]]["s"])] = r
    if SRC == "nse" and r["seg"] == ["NSE SME"] and r.get("sym"): CO[r["sym"]] = r
ids = sorted(CO); only = [x for x in os.environ.get("ONLY", "").split(",") if x]
ids = only or [c for i, c in enumerate(ids) if i % NSH == SH]
known = collections.defaultdict(set); by_code = {str(v.get("s")): i for i, v in mc.items() if v.get("s")}; by_sym = {r["sym"]: r["isin"] for r in rows if r.get("sym")}
def know(isin, q):
    if isin and q: known[isin].add(q)
EX = sd.exchange(R, by_sym)
for f in glob.glob(D + "/*.jsonl") + [R + "results_bse_pdf/numbers.jsonl"]:
    L0 = [r for r in map(json.loads, open(f) if os.path.exists(f) else []) if r.get("period", "H") == "H" and r.get("revenue") is not None]; sd.mark(L0, EX)
    for r in L0:
        if "doubt" not in r: know(r["isin"], r["q"])      # a doubtful half stays open: its own filing is read
for f in glob.glob(R + "results/*.jsonl"):
    for l in open(f):
        r = json.loads(l)
        if r.get("half_yearly"):
            t = str(r.get("ticker") or ""); i = by_code.get(t.replace("BSE ", "")) or by_sym.get(t.replace("NSE ", ""))
            for q in r.get("quarters") or []:
                if q.get("revenue") is not None: know(i, q["q"].strip())
MN = {3: "Mar", 6: "Jun", 9: "Sep", 12: "Dec"}
for f in glob.glob(R + "results_full/smeB*.gz"):
    for l in gzip.open(f, "rt"):
        r = json.loads(l)
        if (r.get("n") or {}).get("rev"): know(by_sym.get(r["sym"]) or r["isin"], f"{MN[int(r['to'][5:7])]}-{r['to'][2:4]}")
for l in open(R + "results_if/numbers.jsonl"):
    r = json.loads(l)
    if r.get("idx") == "sme" and r.get("revenue") is not None: know(r.get("isin"), str(r.get("q") or "").strip())
try: done = json.load(open(f"{D}/_done_{TAG}.json"))
except Exception: done = {}
old = [json.loads(l) for l in open(f"{D}/{TAG}.jsonl")] if os.path.exists(f"{D}/{TAG}.jsonl") else []
p("half-years that look like the wrong column", sd.mark(old, EX), "of", len(old)); out = {(r["isin"], r["q"], r["basis"]): r for r in old}
def save():
    with open(f"{D}/{TAG}.jsonl.tmp", "w") as fh: fh.writelines(json.dumps(r) + "\n" for r in out.values())
    os.replace(f"{D}/{TAG}.jsonl.tmp", f"{D}/{TAG}.jsonl"); json.dump(done, open(f"{D}/_done_{TAG}.json", "w"), indent=0)
F = collections.defaultdict(list)      # company -> [(filed, pdf address, headline)]
if SRC == "bse":
    for l in open(R + "result_events/bse_raw.jsonl"):
        x = json.loads(l); c = str(x["code"])
        if c in CO and x.get("att"): F[c].append((x["filed"], x["att"], x.get("head") or ""))
def nse_list(sym):
    L = []
    for a, b in (("01-04-2024", "31-03-2025"), ("01-04-2025", "31-03-2026"), ("01-04-2026", dt.date.today().strftime("%d-%m-%Y"))):
        for k in range(3):
            try:
                r = nr.sess().get(f"https://www.nseindia.com/api/corporate-announcements?index=sme&symbol={requests.utils.quote(sym)}&from_date={a}&to_date={b}", headers={"Referer": nr.REF}, timeout=40)
                if r.status_code == 200: L += nr.result_rows(r.json() if r.text.strip() else []); break
            except Exception: pass
            nr._S["sess"] = None; time.sleep(3)
        time.sleep(.4)
    o = []
    for x in L:
        try: o.append((dt.datetime.strptime(x["an_dt"], "%d-%b-%Y %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S"), x["attchmntFile"], x.get("attchmntText") or ""))
        except Exception: pass
    return o
def pdf(att):
    U = [f"https://www.bseindia.com/xml-data/corpfiling/{f}/{att}" for f in ("AttachLive", "AttachHis")] if SRC == "bse" else [att]
    for u in U:
        for k in range(2):
            try:
                r = requests.get(u, headers=pc.UA, timeout=60) if SRC == "bse" else nr.sess().get(u, headers={"Referer": nr.REF}, timeout=60)
                if r.content[:1024].find(b"%PDF") >= 0: return r.content
                break
            except Exception: time.sleep(2)
    return b""
KEY = pc.geminikey(); n = ok = 0; why_c = collections.Counter(); need0 = 0
def gaps(i, c): return [w for w in W if w[0] not in known[i] and any(w[1] <= f[0][:10] <= w[2] for f in F[c])]
if SRC == "nse":      # only companies with a gap are asked for
    for c in ids:
        if time.time() - T0 > BUDGET * .35: p("list budget used"); break
        if any(w[0] not in known[CO[c]["isin"]] for w in W): F[c] = nse_list(c)
need0 = sum(len(gaps(CO[c]["isin"], c)) for c in ids); p(TAG, "companies", len(ids), "with filings", sum(1 for c in ids if F[c]), "| halves without numbers", need0)
stop = False
for wi in range(len(W)):      # the newest half of every company first, then one half further back
    for c in ids:
        i = CO[c]["isin"]; w = W[wi]
        if stop or w[0] in known[i]: continue
        C = sorted([f for f in F[c] if w[1] <= f[0][:10] <= w[2]], key=lambda f: (0 if "result" in f[2].lower() else 1, f[0]))
        first = min((f[0][:10] for f in C), default=None); tried = 0
        for filed, att, head in C[:4]:
            if time.time() - T0 > BUDGET or (MAXN and n >= MAXN): stop = True; break
            k = att.rsplit("/", 1)[-1]
            if k in done and not str(done[k]).startswith(("gemini cap", "HTTP 429", "pdf not", "error")): continue
            n += 1; b = pdf(att); res, why = (None, "pdf not downloadable")
            if b:
                try: res, why = sh.read_half_card(b, KEY, CO[c]["name"], need_ebitda=False)
                except Exception as e: res, why = None, "error " + type(e).__name__
            done[k] = "ok" if res else str(why)[:120]; why_c["ok" if res else str(why)[:45]] += 1; tried += 1
            if res:
                ok += 1; new = []
                for j, q in enumerate(res["quarters"]):
                    m = q["m"]; lab = q["q"].strip()
                    if not lab or m.get("revenue") is None: continue
                    ww = next((z for z in W if z[0] == lab), None); ff = [f[0][:10] for f in F[c] if ww and ww[1] <= f[0][:10] <= ww[2]]
                    r = {"code": c, "name": CO[c]["name"], "isin": i, "q": lab, "basis": res["basis"], "period": "H", **{z: m.get(z) for z in ("revenue", "ebitda", "pbt", "pat", "eps")}, "filed": min(ff) if ff else filed[:10], "read_from": filed[:10], "current": j == 0, "src": SRC + "_sme_pdf"}
                    new.append(r)
                dd = sd.doubts(new, EX)
                for r in new:
                    lab = r["q"]; o = out.get((i, lab, r["basis"]))
                    if lab in dd: r["doubt"] = dd[lab]; why_c["doubtful column"] += 1
                    if o is None or ("doubt" in o and "doubt" not in r) or (r["current"] and not o.get("current") and "doubt" not in r): out[(i, lab, r["basis"])] = r
                    if "doubt" not in r: know(i, lab)
                if w[0] in known[i]: break
            if tried >= 3: break
        if n and n % 15 == 0: save()
save(); left = sum(len(gaps(CO[c]["isin"], c)) for c in ids)
json.dump({"at": dt.datetime.utcnow().isoformat()[:16], "gaps_before": need0, "gaps_left": left, "read": n, "ok": ok, "gemini": GEM[0]}, open(f"{D}/_state_{TAG}.json", "w"))
p(TAG, "read", n, "ok", ok, "gemini calls", GEM[0], "| halves without numbers", need0, "->", left, "| rows", len(out), "|", dict(why_c.most_common(9)), round((time.time() - T0) / 60), "min"); publish()

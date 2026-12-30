"""Rupee value of order wins and capacity announcements, read from the filing PDF with fixed rules, no AI. store/news_hist (types order, capacity) -> store/order_values/<shard>.jsonl.gz
One row per filing: value in Rs crore (largest amount next to words such as 'order value', 'worth', 'size of the contract'), all amounts seen, time to execute, first 2,500 characters. Env: SHARD=i/n, WORKERS, BUDGET_MIN, MAXN. Resumable."""
import sys, os, re, json, gzip, glob, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from ci_out import p, publish
import fitz, requests
I, N = map(int, (os.environ.get("SHARD") or "0/1").split("/")); W = int(os.environ.get("WORKERS") or "6"); BUD = float(os.environ.get("BUDGET_MIN") or "150"); MAXN = int(os.environ.get("MAXN") or "0"); T0 = time.time()
D = "store/order_values"; os.makedirs(D, exist_ok=True); FN = f"{D}/s{I:02d}of{N:02d}.jsonl.gz"
NOT = re.compile(r"sebi|court|nclt|nclat|tribunal|\bgst\b|tax|penalt|customs|excise|delisting|regional director|adjudicat|board meeting intimation|interim order|show cause|resolution plan", re.I)
FX = {"usd": 8.3, "us$": 8.3, "$": 8.3, "eur": 9.0, "€": 9.0, "euro": 9.0, "gbp": 10.5, "£": 10.5, "aed": 2.27, "sar": 2.2}
CUR = r"(rs\.?|inr|₹|rupees|`|usd|us\s?\$|\$|euro?s?|€|gbp|£|aed|sar)"; UNIT = r"(crores?|crs?\b|lakhs?|lacs?|millions?|mio\b|mn\b|m\b|billions?|bn\b)"
A1 = re.compile(CUR + r"?\s*\.?\s*([\d,]{1,18}(?:\.\d+)?)\s*(?:/-)?\s*\(?" + UNIT, re.I); A2 = re.compile(CUR + r"\s*\.?\s*(\d{1,3}(?:,\d{2,3}){2,5}(?:\.\d+)?|\d{7,13}(?:\.\d+)?)(?!\s*\(?(?:crore|cr\b|lakh|lac|million|mn|billion|bn))", re.I)
CUE = re.compile(r"(size|value|worth|valued|amount|aggregat|consideration|cost|total|order(s)? (of|for)|contract (of|for)|price|estimated|outlay|capex|invest)", re.I); BAD = re.compile(r"turnover|net ?worth|order ?book|paid.?up|authori[sz]ed|share capital|penalt|\bemd\b|bank guarantee|security deposit|performance (bank )?guarantee|market cap|earnest|revenue of|unexecuted|outstanding order|cumulative|total orders? (received|in hand|won) (during|so far|till|year|this)", re.I)
U = {"c": 1.0, "l": .01, "m": .1, "b": 100.0}
def amounts(t):
    out = []
    for rx, un in ((A1, True), (A2, False)):
        for m in rx.finditer(t):
            try: v = float(m[2].replace(",", "") or 0)
            except ValueError: continue
            c = re.sub(r"\s", "", (m[1] or "").lower()); c = "usd" if c in ("$", "us$") else c; c = "euro" if c.startswith("eur") else c
            if un:
                k = m[3][0].lower(); v *= U[k]
                if c in FX: v = v / U[k] * {"m": 1.0, "b": 1000.0, "c": 10.0, "l": .1}[k] * FX[c]
            else: v = v / 1e7 * (FX[c] * 10 if c in FX else 1)
            if not .005 <= v <= 200000: continue
            pre = t[max(0, m.start() - 170):m.start()]; post = t[m.end():m.end() + 70]
            out.append((round(v, 3), bool(CUE.search(pre) or CUE.search(post)) and not BAD.search(pre[-110:]) and not BAD.search(post[:45]), re.sub(r"\s+", " ", pre[-60:] + " >>" + m[0] + "<< " + post[:30])))
    return out
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36", "Referer": "https://www.bseindia.com/"})
def one(d):
    r = {"id": d["id"], "at": d["at"], "code": d["code"], "k": d["k"], "head": d["head"][:300]}; t = ""; hv = amounts(d["head"]); c = None
    if d.get("att"):
        for fo in (("AttachLive", "AttachHis") if d["at"] >= time.strftime("%Y-%m", time.gmtime(time.time() - 40 * 86400)) else ("AttachHis", "AttachLive")):
            for a in range(2):
                try:
                    q = S.get(f"https://www.bseindia.com/xml-data/corpfiling/{fo}/{d['att']}", timeout=60)
                    if q.status_code == 200 and q.content[:4] == b"%PDF": c = q.content
                    break
                except Exception: time.sleep(2 + 3 * a)
            if c: break
        if not c: r["st"] = "no pdf"
        else:
            try: doc = fitz.open(stream=c, filetype="pdf"); t = "\n".join(doc[i].get_text() for i in range(min(doc.page_count, 5))); r["pages"] = doc.page_count
            except Exception: r["st"] = "bad pdf"
    t = re.sub(r"[ \t]+", " ", t); r.setdefault("st", "text" if len(t.split()) > 60 else "scanned" if c else "no att"); al = amounts(t[:9000]); good = [v for v, g, _ in al if g] or [v for v, g, _ in hv if g]
    r["v"] = max(good) if good else None; r["hv"] = max([v for v, g, _ in hv] or [0]) or None; r["all"] = [list(x) for x in al[:6]]; m = re.search(r"(\d{1,3})\s*(?:\([a-z ]+\)\s*)?(months?|years?|days|weeks)", t, re.I); r["dur"] = m[0][:30] if m else None; r["text"] = t[:2500]; return r
if __name__ == "__main__":
    old = {}
    for fn in glob.glob(D + "/*.jsonl.gz"):
        for l in gzip.open(fn, "rt", encoding="utf-8"): x = json.loads(l); old[x["id"]] = 1
    mine = {}
    if os.path.exists(FN):
        for l in gzip.open(FN, "rt", encoding="utf-8"): x = json.loads(l); mine[x["id"]] = x
    todo = []
    for fn in sorted(glob.glob("store/news_hist/*.gz")):
        for l in gzip.open(fn, "rt", encoding="utf-8"):
            d = json.loads(l)
            if d["k"] in ("order", "capacity") and d["id"] not in old and not NOT.search(d["sub"] + " " + d["head"]) and int(re.sub(r"\D", "", d["id"][:8].translate(str.maketrans("abcdef", "123456"))) or 0) % N == I: todo.append(d)
    p("to read", len(todo), "already", len(old)); st = collections.Counter(); it = iter(todo); ex = ThreadPoolExecutor(W); pend = set(); n = 0; more = True
    while True:
        while more and len(pend) < W * 2 and (time.time() - T0) / 60 < BUD and not (MAXN and n + len(pend) >= MAXN):
            d = next(it, None)
            if d is None: more = False; break
            pend.add(ex.submit(one, d))
        if not pend: break
        dn, pend = wait(pend, timeout=120, return_when=FIRST_COMPLETED)
        if not dn: break
        for f in dn:
            try: r = f.result(); mine[r["id"]] = r; n += 1; st[r["st"]] += 1; st["value"] += r["v"] is not None
            except Exception as e: st["error " + type(e).__name__] += 1
            if n % 500 == 0: p(n, dict(st), f"{(time.time() - T0) / 60:.0f} min")
    ex.shutdown(wait=False, cancel_futures=True)
    with gzip.open(FN, "wt", encoding="utf-8") as h:
        for x in sorted(mine.values(), key=lambda x: x["at"]): h.write(json.dumps(x, ensure_ascii=False) + "\n")
    if MAXN:
        for x in list(mine.values())[:12]: p(x["at"][:10], x["st"], x["v"], x["dur"], x["head"][60:160], [a[2] for a in x["all"][:2]])
    p("end", n, dict(st), "left", max(len(todo) - n, 0)); publish(); sys.stdout.flush(); os._exit(0)

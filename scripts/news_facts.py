"""Standalone: press releases / investor presentations (BSE + NSE attachments) -> plain non-result facts, own Gemini project (GEMINI_API_KEY_NEWS only).
Result-statement numbers (revenue/EBITDA/PAT actuals) are NOT taken from here: our results store holds those exactly.
Env: ONLY=bse codes or NSE symbols (comma; empty = whole watchlist), PER=max PDFs per company, DRY=1 -> store/news_facts_dry, FORCE=1 redo existing"""
import json, os, re, sys, time, requests
sys.path.insert(0, "scripts")
from ci_out import p, publish
import gemini_read as gr, pdf_card as pc
KEY = os.environ.get("GEMINI_API_KEY_NEWS", "").strip()
if not KEY: p("no GEMINI_API_KEY_NEWS"); publish(); sys.exit(0)
ONLY = [x for x in (os.environ.get("ONLY") or "").split(",") if x]; PER = int(os.environ.get("PER") or "6")
DRY = os.environ.get("DRY", "1") == "1"; FORCE = os.environ.get("FORCE") == "1"
OUT = "store/news_facts" + ("_dry" if DRY else ""); os.makedirs(OUT, exist_ok=True)
WL = json.load(open("store/watchlist.json"))
PROMPT = ("You read an Indian listed company's press release or investor presentation. Extract only facts stated in the document. "
          "Return JSON {\"facts\":[{\"topic\":one of order_book|capacity|capex|guidance|demand|product|customer|acquisition|fundraise|management|balance_sheet|other,"
          "\"fact\":\"one plain sentence in your own words, with numbers and units exactly as stated\",\"period\":\"period or date it refers to, or empty\","
          "\"kind\":\"stated\"|\"target\"|\"achieved\"}]}. "
          "Do NOT list the quarter's reported revenue, EBITDA, PAT or EPS actuals (they are stored separately); DO include guidance and targets for revenue/margin/capex, order book, capacity and utilisation, expansion and capex plans and their timing, new customers or products, acquisitions, fund raising, debt or cash position changes, management changes, market size and demand commentary, and any plan that changed versus earlier. "
          "Maximum 12 facts, most decision-useful first. No opinions, ratings or advice, no figures that are not in the document. If none, return {\"facts\":[]}.")
def get_pdf(att):
    if att.startswith("http"):
        try: r = requests.get(att, headers=pc.UA, timeout=45)
        except Exception: return b""
        return r.content if r.content[:4] == b"%PDF" else b""
    for folder in ("AttachLive", "AttachHis"):
        try: r = requests.get(f"https://www.bseindia.com/xml-data/corpfiling/{folder}/{att}", headers=pc.UA, timeout=45)
        except Exception: continue
        if r.content[:4] == b"%PDF": return r.content
    return b""
def norm(t): return re.sub(r"[^a-z0-9]", "", t.lower())[:90]
import concurrent.futures as cf
def one(w):
    code = w.get("code"); key_ = code or w.get("sym")
    if ONLY and key_ not in ONLY: return 0
    fp = f"store/ann_watch/{code}.jsonl" if code else f"store/ann_watch/nse_{w['sym']}.jsonl"
    outp = f"{OUT}/{w['isin']}.json"
    if os.path.exists(outp) and not FORCE:
        if os.environ.get("REDO_FAILED") == "1":
            try:
                if json.load(open(outp)).get("failed", 0) == 0: return 0
            except Exception: pass
        else: return 0
    if not os.path.exists(fp): p(w["name"][:22], "no announcements file"); return 0
    rows = [json.loads(l) for l in open(fp)]
    sel = [r for r in rows if r.get("att") and any(k in (r.get("sub") or "") for k in ("Press Release", "Investor Presentation", "Presentation"))]
    def fk(r):
        x = r["filed"] or ""
        m = re.match(r"(\d\d)-(\w{3})-(\d{4})", x)
        if m:
            import datetime as dt; return dt.datetime.strptime("-".join(m.groups()), "%d-%b-%Y").strftime("%Y-%m-%d")
        return x[:10]
    sel.sort(key=fk, reverse=True); sel = sel[:PER]
    res, bad, seen = [], 0, set()
    for r in sel:
        c = get_pdf(r["att"])
        if not c: bad += 1; continue
        out, err = gr.read_pdf(KEY, pc.MODEL, c, tries=2, timeout=120, prompt=PROMPT)
        for _ in range(3):
            if out is not None or not err or "429" not in err: break
            time.sleep(40); out, err = gr.read_pdf(KEY, pc.MODEL, c, tries=2, timeout=120, prompt=PROMPT)
        if out is None: bad += 1; p(w["name"][:20], "read fail", (err or "")[:70]); continue
        for f in (out.get("facts") or [])[:12]:
            t = (f.get("fact") or "").strip(); k = norm(t)
            if not t or k in seen: continue
            seen.add(k)
            res.append({"day": fk(r), "doc": r["sub"], "att": r["att"], **{kk: f.get(kk, "") for kk in ("topic", "period", "kind")}, "fact": t})
        time.sleep(0.5)
    if bad == len(sel) and sel: p(w["name"][:22], "all reads failed, not saved"); return 0
    json.dump({"isin": w["isin"], "name": w["name"], "key": key_, "docs": len(sel), "failed": bad, "facts": res}, open(outp, "w"), indent=0)
    p(w["name"][:24], "docs", len(sel), "failed", bad, "facts", len(res)); return 1
with cf.ThreadPoolExecutor(int(os.environ.get("WORKERS") or "3")) as ex: done = sum(ex.map(one, WL))
p("companies done this run", done); publish()

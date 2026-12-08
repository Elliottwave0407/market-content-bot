"""Standalone: press releases / investor presentations (BSE attachments) -> plain facts, own Gemini project (GEMINI_API_KEY_NEWS only).
Env: ONLY=bse codes (comma), PER=max PDFs per company, DRY=1 -> store/news_facts_dry"""
import json, os, sys, time, requests
sys.path.insert(0, "scripts")
from ci_out import p, publish
import gemini_read as gr, pdf_card as pc
KEY = os.environ.get("GEMINI_API_KEY_NEWS", "").strip()
if not KEY: p("no GEMINI_API_KEY_NEWS"); publish(); sys.exit(0)
ONLY = [x for x in (os.environ.get("ONLY") or "").split(",") if x]; PER = int(os.environ.get("PER") or "5"); DRY = os.environ.get("DRY", "1") == "1"
OUT = "store/news_facts" + ("_dry" if DRY else ""); os.makedirs(OUT, exist_ok=True)
W = {w["code"]: w for w in json.load(open("store/watchlist.json")) if w.get("code")}
PROMPT = ("You read an Indian listed company's press release or investor presentation. Extract only facts that are stated in the document. "
          "Return JSON {\"facts\":[{\"topic\":one of order_book|capacity|capex|margin|demand|guidance|product|customer|acquisition|fundraise|management|other,"
          "\"fact\":\"one plain sentence in your own words, with the numbers and units exactly as stated\",\"period\":\"the period or date it refers to, or empty\","
          "\"kind\":\"stated\"|\"target\"|\"achieved\"}]}. Maximum 12 facts, most decision-useful first. No opinions, no ratings, no advice, no figures that are not in the document. "
          "If the document has no such facts return {\"facts\":[]}.")
def get_pdf(att):
    for folder in ("AttachLive", "AttachHis"):
        try: r = requests.get(f"https://www.bseindia.com/xml-data/corpfiling/{folder}/{att}", headers=pc.UA, timeout=45)
        except Exception: continue
        if r.content[:4] == b"%PDF": return r.content
    return b""
for code in ONLY:
    w = W.get(code)
    if not w: continue
    rows = [json.loads(l) for l in open(f"store/ann_watch/{code}.jsonl")]
    sel = [r for r in rows if r.get("att") and any(k in (r.get("sub") or "") for k in ("Press Release", "Investor Presentation"))]
    sel.sort(key=lambda r: r["filed"] or "", reverse=True); sel = sel[:PER]
    res = []; bad = 0
    for r in sel:
        c = get_pdf(r["att"])
        if not c: bad += 1; continue
        out, err = gr.read_pdf(KEY, pc.MODEL, c, tries=2, timeout=120, prompt=PROMPT)
        if out is None: bad += 1; p(w["name"][:20], "read fail", (err or "")[:80]); continue
        for f in (out.get("facts") or [])[:12]:
            res.append({"day": (r["filed"] or "")[:10], "doc": r["sub"], "att": r["att"], **{k: f.get(k, "") for k in ("topic", "fact", "period", "kind")}})
        time.sleep(1)
    json.dump({"isin": w["isin"], "name": w["name"], "code": code, "facts": res}, open(f"{OUT}/{w['isin']}.json", "w"), indent=0)
    p(w["name"][:24], "docs", len(sel), "failed", bad, "facts", len(res), "|", (res[0]["fact"][:110] if res else ""))
publish()

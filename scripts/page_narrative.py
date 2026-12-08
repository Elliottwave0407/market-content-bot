"""Generated draft narratives for company pages (own Gemini project GEMINI_API_KEY_NEWS).
Usage: page_narrative.py EXPORT_DIR  (EXPORT_DIR/data/<ISIN>.json from site_company_data.py). Output store/narrative/<ISIN>.json.
Every number in every sentence must exist in the input data or the sentence is dropped. No ratings, no buy/sell."""
import json, os, re, sys, time, requests
sys.path.insert(0, "scripts")
from ci_out import p, publish
import pdf_card as pc
KEY = os.environ.get("GEMINI_API_KEY_NEWS", "").strip()
if not KEY: p("no GEMINI_API_KEY_NEWS"); publish(); sys.exit(0)
D = sys.argv[1]; ONLY = [x for x in (os.environ.get("ONLY") or "").split(",") if x]
os.makedirs("store/narrative", exist_ok=True)
WL = json.load(open("store/watchlist.json"))
BASE = "https://generativelanguage.googleapis.com/v1beta"
PROMPT = ("You write three short sections of an investor profile page for an Indian small-cap company, from the JSON data given. "
 "Return JSON {\"why\":[...],\"plant\":[...],\"positives\":[...],\"concerns\":[...],\"watch\":[...]}, each a list of plain sentences (max 30 words each). "
 "why: 3 to 5 sentences on why margins and profit moved in the latest period versus the prior period and year-ago, and where the cash went (operating cash flow against profit, receivable days, capex, borrowings, cash). Use stated reasons from the company's own statements when present. "
 "plant: 0 to 4 sentences ONLY if capacity, utilisation, plant or order-book facts exist: compare stated capacity or order book with revenue, and say plainly where the figures do not reconcile or cannot be checked. Otherwise []. "
 "positives, concerns, watch: 2 to 4 sentences each, factual, based only on the data (what to watch = dated things the company said will happen, and the next result). "
 "STRICT RULES: use only numbers that appear in the data (the data includes a 'calc' object of precomputed changes; use those for growth and points changes); never invent or estimate a number; "
 "Money figures are in Rs crore unless the data says otherwise: write them as Rs X crore, rounded to at most one decimal place. Write ratios in plain words (say 'receivable days', 'cash from operations', never raw field names like cfo_days or de). Say which period each figure belongs to. No rating, no buy/sell/hold, no price target, no advice; no hype words, no judging words like high, low, strong or weak unless the company itself said so; if the data is too thin for a section return []. Write in the company's perspective as stated, and say 'the company says' for claims.")
def num_set(txt):
    out = set()
    for m in re.finditer(r"-?\d[\d,]*\.?\d*", txt):
        s = m.group(0).replace(",", "").rstrip("."); out.add(s)
        try:
            v = float(s); out.add(str(round(v, 0))); out.add("%g" % round(v, 1)); out.add("%g" % round(v, 2)); out.add(str(int(abs(v)))) if abs(v) < 1e12 else 0
        except Exception: pass
    return out
BAD = re.compile(r"\b(null|none|nan|undefined|surge[ds]?|soar(ed|s)?|skyrocket\w*|plunge[ds]?|buy|sell|hold rating|target price|undervalued|overvalued|multibagger)\b|cfo_days|_pct|_days", re.I)
def ok_sentence(sn, allowed):
    if BAD.search(sn): return False
    t = re.sub(r"\b(FY|H|Q)\s?-?\d{1,2}\b", " ", sn); t = re.sub(r"\b(19|20)\d\d\b", " ", t); t = re.sub(r"\b\d{1,2}(st|nd|rd|th)\b", " ", t)
    for m in re.finditer(r"\d[\d,]*\.?\d*", t):
        s = m.group(0).replace(",", "").rstrip(".")
        if s in allowed: continue
        try:
            v = float(s)
            if "%g" % v in allowed or str(int(v)) in allowed: continue
        except Exception: pass
        return False
    return True
def pc_(a, b): return None if not a or b in (None, 0) or a is None else round((a / b - 1) * 100, 1)
def build(d):
    q = d.get("q") or []; calc = {}
    if q:
        L = q[-1]; calc["latest_quarter"] = L["q"]
        for lab, i in (("vs_prev_quarter", -2), ("vs_year_ago", -5)):
            if len(q) >= -i:
                B = q[i]
                for k in ("revenue", "ebitda", "pat"):
                    if L.get(k) is not None and B.get(k): calc[f"{k}_pct_{lab}"] = round((L[k] / B[k] - 1) * 100, 1)
                if L.get("margin_pct") is not None and B.get("margin_pct") is not None: calc[f"ebitda_margin_points_{lab}"] = round(L["margin_pct"] - B["margin_pct"], 1)
    said = {}
    for t in ((d.get("said") or {}).get("t") or []):
        a = t.get("a") or []
        if a: said[t["t"]] = [{"d": x.get("d"), "said": x.get("s"), "period": x.get("p")} for x in (a[:1] + a[-2:])]
    px = d.get("price") or {}
    return {"name": d.get("name"), "sector": d.get("sector"), "sub_sector": d.get("sub"), "quarters": q[-8:], "half_year": d.get("half"), "calc": calc,
            "balance": d.get("bal"), "ratios": d.get("ratios"), "annual_report": d.get("ark"), "said_by_topic": said, "latest_documents": d.get("nf"),
            "result_day_reactions": px.get("rx"), "claims": d.get("claims")}
def gen(inp):
    body = {"contents": [{"parts": [{"text": PROMPT + "\n\nDATA:\n" + json.dumps(inp, ensure_ascii=False)}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}
    err = ""
    for m in (pc.MODEL, "gemini-flash-latest"):
        for att in range(4):
            try:
                r = requests.post(f"{BASE}/models/{m}:generateContent", headers={"x-goog-api-key": KEY}, json=body, timeout=120)
            except Exception as e: err = repr(e)[:60]; time.sleep(5); continue
            if r.status_code == 200:
                try: return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"]), ""
                except Exception as e: err = "parse " + repr(e)[:40]; break
            err = f"HTTP {r.status_code}"
            if r.status_code in (429, 503): time.sleep(30 * (att + 1)); continue
            break
    return None, err
n_ok = 0
for w in WL:
    if ONLY and w["isin"] not in ONLY: continue
    fp = f"{D}/data/{w['isin']}.json"
    if not os.path.exists(fp): p(w["name"][:22], "no page data"); continue
    d = json.load(open(fp)); inp = build(d); allowed = num_set(json.dumps(inp, ensure_ascii=False))
    out, err = gen(inp)
    if out is None: p(w["name"][:22], "gen fail", err); continue
    res = {}; kept = dropped = 0
    for k in ("why", "plant", "positives", "concerns", "watch"):
        keep = []
        for sn in (out.get(k) or [])[:6]:
            if isinstance(sn, str) and sn.strip() and ok_sentence(sn, allowed): keep.append(sn.strip()); kept += 1
            else: dropped += 1
        res[k] = keep
    json.dump({"isin": w["isin"], "name": w["name"], "asof": d.get("asof"), **res}, open(f"store/narrative/{w['isin']}.json", "w"), indent=0, ensure_ascii=False)
    n_ok += 1; p(w["name"][:24], "kept", kept, "dropped", dropped)
    time.sleep(2)
p("narratives", n_ok); publish()

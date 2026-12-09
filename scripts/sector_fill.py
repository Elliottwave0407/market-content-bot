"""Fill the sector / sub-sector for companies the sector map could not classify (Yahoo and NSE lists miss newly listed and SME names).
Gemini (GEMINI_API_KEY_NEWS project) picks from the FIXED lists already used in sector_unified.json, from the company name plus the annual-report business description when we hold one.
Only answers the model marks 'high' confidence are kept; the rest stay unclassified (never guessed). Output store/sector_map/sector_fill.json {isin: {sector, subsector, src:'described', name}} (DRY=1 writes sector_fill_dry.json).
Env: DRY (default 1), MAXN, BATCH (25)."""
import os, sys, json, glob, time, requests
sys.path.insert(0, "scripts")
from ci_out import p, publish
import pdf_card as pc
KEY = (os.environ.get("GEMINI_API_KEY_NEWS") or "").strip()
if not KEY: p("no GEMINI_API_KEY_NEWS"); publish(); sys.exit(0)
DRY = (os.environ.get("DRY") or "1") == "1"; MAXN = int(os.environ.get("MAXN") or "0"); BATCH = int(os.environ.get("BATCH") or "25")
OUT = "store/sector_map/" + ("sector_fill_dry.json" if DRY else "sector_fill.json")
sm = json.load(open("store/sector_map/sector_unified.json"))
SECT = sorted({v["sector"] for v in sm.values() if v.get("sector")}); SUBS = sorted({v["subsector"] for v in sm.values() if v.get("subsector")})
try: done = json.load(open(OUT))
except Exception: done = {}
ar = {}
for f in glob.glob("store/annual_report_deep/IN*_*.json"): ar[os.path.basename(f)[:-5].split("_")[0]] = f
def desc(i):
    if i not in ar: return ""
    try:
        b = (json.load(open(ar[i])).get("facts") or {}).get("business") or {}
        pr = b.get("products") or b.get("segments") or []
        pr = "; ".join((x.get("name") if isinstance(x, dict) else str(x)) or "" for x in pr[:6])
        return ((b.get("description") or "")[:260] + (" | products: " + pr[:160] if pr else "")).strip()
    except Exception: return ""
_L = json.load(open("store/coverage/ledger.json"))["rows"]; LED = {r["isin"] for r in _L}; OKN = {r["isin"]: sum(1 for k in r["d"] if r["d"][k][0] == "ok") for r in _L}      # only companies that have a page (ETFs, bonds and debt series are not companies)
todo = [v for v in sm.values() if v.get("isin") in LED and not v.get("sector") and v["isin"] not in done]
seen = set(); T = []
for v in todo:
    if v["isin"] in seen: continue
    seen.add(v["isin"]); T.append(v)
T = [v for v in T if desc(v["isin"])]      # a name alone is not enough: only companies whose own annual-report business description we hold (accuracy first)
T.sort(key=lambda v: -OKN.get(v["isin"], 0))      # companies with data first (they matter most to a reader)
if MAXN: T = T[:MAXN]
p("unclassified todo", len(T), "dry" if DRY else "live")
BASE = "https://generativelanguage.googleapis.com/v1beta"
PROMPT = ("Classify each listed Indian company. For each item return {\"i\":<isin>,\"sector\":<one of SECTORS or \"\">,\"sub\":<one of SUBS or \"\">,\"conf\":\"high\" or \"low\"}. "
 "Use 'high' only if you are sure what the company does (from the description given, or because you clearly know this company). If unsure, return sector \"\" and conf \"low\". Never invent; copy the sector and sub strings exactly from the lists.\n"
 "SECTORS: " + json.dumps(SECT) + "\nSUBS: " + json.dumps(SUBS) + "\nReturn a JSON list only.\nCOMPANIES:\n")
def ask(items):
    body = {"contents": [{"parts": [{"text": PROMPT + json.dumps(items, ensure_ascii=False)}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}
    err = ""
    for m in (pc.MODEL, "gemini-flash-latest"):
        for att in range(4):
            try: r = requests.post(f"{BASE}/models/{m}:generateContent", headers={"x-goog-api-key": KEY}, json=body, timeout=120)
            except Exception as e: err = repr(e)[:50]; time.sleep(5); continue
            if r.status_code == 200:
                try: return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"]), ""
                except Exception as e: err = "parse"; break
            err = f"HTTP {r.status_code}"
            if r.status_code in (429, 503): time.sleep(30 * (att + 1)); continue
            break
    return None, err
kept = low = bad = 0
for k in range(0, len(T), BATCH):
    chunk = T[k:k + BATCH]; items = [{"i": v["isin"], "name": v.get("name"), "symbol": v.get("symbol"), "about": desc(v["isin"])} for v in chunk]
    res, err = ask(items)
    if res is None:
        time.sleep(20); res, err = ask(items)
    if res is None: p("batch", k, "failed", err); time.sleep(10); continue
    byi = {v["isin"]: v for v in chunk}
    for x in res if isinstance(res, list) else []:
        i = x.get("i")
        if i not in byi: continue
        if x.get("conf") != "high" or x.get("sector") not in SECT: low += 1; done[i] = {"sector": None, "subsector": None, "src": "unsure", "name": byi[i].get("name")}; continue
        sub = x.get("sub") if x.get("sub") in SUBS else None
        done[i] = {"sector": x["sector"], "subsector": sub, "src": "described", "name": byi[i].get("name")}; kept += 1
    json.dump(done, open(OUT, "w"), indent=0, ensure_ascii=False); time.sleep(2)
p("kept", kept, "unsure", low, "total stored", len(done)); publish()

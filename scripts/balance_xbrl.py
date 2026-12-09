"""Balance sheet and cash flow for every NSE company, from the half-yearly integrated filings (March and September) we already list in store/results_if/filings.jsonl.
No AI: tags are read from the XBRL file. Values in INR crore. Per (isin, period) the consolidated filing is tried first, then standalone. Resumable, never shrinks.
Output: store/balance/numbers.jsonl (store/balance_dry when DRY=1). Banks and insurers use other tags: they are kept only if the common tags exist; the rest are counted as 'no numbers'."""
import os, sys, re, json, time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from ci_out import p, publish
import store
DRY = (os.environ.get("DRY") or "1") == "1"; MAXN = int(os.environ.get("MAXN") or "0"); BUDGET = float(os.environ.get("BUDGET_MIN") or "150"); WORKERS = int(os.environ.get("WORKERS") or "4"); T0 = time.time()
SRC = os.path.join(store.ROOT, "results_if", "filings.jsonl")
OUT = os.path.join(store.ROOT, "balance_dry" if DRY else "balance"); os.makedirs(OUT, exist_ok=True)
NUM = os.path.join(OUT, "numbers.jsonl")
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "*/*", "Referer": "https://www.nseindia.com/"}
S = requests.Session()
def warm():
    try: S.get("https://www.nseindia.com/", headers=H, timeout=40)
    except Exception: pass
warm()
BS = {"assets": "Assets", "equity": "Equity", "equity_parent": "EquityAttributableToOwnersOfParent", "current_assets": "CurrentAssets", "current_liabilities": "CurrentLiabilities",
      "borrowings_noncurrent": "BorrowingsNoncurrent", "borrowings_current": "BorrowingsCurrent", "borrowings": "Borrowings", "cash": "CashAndCashEquivalents",
      "other_bank_balances": "BankBalanceOtherThanCashAndCashEquivalents", "trade_receivables": "TradeReceivablesCurrent", "trade_payables": "TradePayablesCurrent",
      "inventories": "Inventories", "ppe": "PropertyPlantAndEquipment", "cwip": "CapitalWorkInProgress", "goodwill": "Goodwill", "share_capital": "EquityShareCapital"}
ALT = {"equity": ["ShareholdersFunds"], "borrowings_noncurrent": ["LongTermBorrowings"], "borrowings_current": ["ShortTermBorrowings"], "trade_receivables": ["TradeReceivables"],
       "ppe": ["PropertyPlantAndEquipmentAndIntangibleAssets"], "share_capital": ["ShareCapital"]}
CF = {"cfo": "CashFlowsFromUsedInOperatingActivities", "cfi": "CashFlowsFromUsedInInvestingActivities", "cff": "CashFlowsFromUsedInFinancingActivities",
      "capex": "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", "borrowings_raised": "ProceedsFromBorrowingsClassifiedAsFinancingActivities",
      "borrowings_repaid": "RepaymentsOfBorrowingsClassifiedAsFinancingActivities", "dividends_paid": "DividendsPaidClassifiedAsFinancingActivities"}
def d(s):
    try: return datetime.fromisoformat(s.strip()[:10])
    except Exception: return None
def parse(txt, to):
    qend = datetime.strptime(to.title(), "%d-%b-%Y")
    inst, dur = [], []
    for m in re.finditer(r"<(?:\w+:)?context\s+id=\"([^\"]+)\"(.*?)</(?:\w+:)?context>", txt, re.S):
        if "explicitMember" in m.group(2) or "typedMember" in m.group(2): continue
        i = re.search(r"instant>([^<]+)<", m.group(2)); a = re.search(r"startDate>([^<]+)<", m.group(2)); b = re.search(r"endDate>([^<]+)<", m.group(2))
        if i and d(i.group(1)) == qend: inst.append(m.group(1))
        elif a and b and d(b.group(1)) == qend: dur.append((((d(b.group(1)) - d(a.group(1))).days), m.group(1)))
    if not inst: return None
    ycx = max(dur)[1] if dur and max(dur)[0] <= 380 else None   # year-to-date (longest) period ending at the date
    vals = {}
    for m in re.finditer(r"<(?:[\w\-]+:)([A-Za-z0-9_]+)\s[^>]*contextRef=\"([^\"]+)\"[^>]*>([^<]*)<", txt):
        t, c, v = m.groups()
        if c in inst or c == ycx:
            try: vals.setdefault((t, c == ycx), float(v))
            except Exception: pass
    out = {}
    for k, t in BS.items():
        v = vals.get((t, False))
        if v is None:
            for alt in ALT.get(k, []):
                v = vals.get((alt, False))
                if v is not None: break
        if v is not None: out[k] = round(v / 1e7, 2)
    for k, t in CF.items():
        v = vals.get((t, True))
        if v is not None: out[k + "_ytd"] = round(v / 1e7, 2)
    if ycx:
        out["ytd_days"] = max(dur)[0]
    return out if "assets" in out and ("equity" in out or "equity_parent" in out) else None
rows = [json.loads(l) for l in open(SRC, encoding="utf-8") if l.strip()]
rows = [r for r in rows if r.get("xbrl") and r["xbrl"] != "None" and (r.get("to") or "")[3:6].upper() in ("MAR", "SEP")]
G = {}
for r in rows: G.setdefault((r["isin"], r["to"].upper()), []).append(r)
for k in G:
    G[k].sort(key=lambda r: r.get("filed") or "", reverse=True)
    G[k].sort(key=lambda r: r.get("cons") != "Consolidated")
done = set()
if os.path.exists(NUM):
    for l in open(NUM, encoding="utf-8"):
        try:
            x = json.loads(l)
            if x.get("n") is None and os.environ.get("RETRY_NULL") == "1": continue      # re-read periods that earlier gave no numbers (new tag names)
            done.add((x["isin"], x["to"].upper()))
        except Exception: pass
todo = [k for k in G if k not in done]
if MAXN: todo = todo[:MAXN]
p("period groups", len(G), "todo", len(todo), "dry" if DRY else "live")
def work(k):
    best = None
    for r in G[k]:
        for a in range(3):
            try:
                resp = S.get(r["xbrl"], headers=H, timeout=60)
                if resp.status_code in (401, 403): warm(); time.sleep(2 * (a + 1)); continue
                if resp.status_code != 200: time.sleep(2 * (a + 1)); continue
                n = parse(resp.text, r["to"])
                if n: return {**{x: r.get(x) for x in ("sym", "idx", "isin", "name", "to", "cons", "audited", "filed", "xbrl")}, "n": n}
                break
            except Exception: time.sleep(2 * (a + 1))
    return {"isin": k[0], "to": k[1], "n": None, "sym": G[k][0].get("sym")}
ok = bad = 0; buf = []
def flush():
    global buf
    with open(NUM, "a", encoding="utf-8") as fh:
        for x in buf: fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    buf = []
with ThreadPoolExecutor(WORKERS) as ex:
    for i in range(0, len(todo), 200):
        if (time.time() - T0) / 60 > BUDGET: break
        for res in ex.map(work, todo[i:i + 200]):
            if res["n"]: ok += 1
            else: bad += 1
            buf.append(res)
        flush(); p("progress", min(i + 200, len(todo)), "ok", ok, "no-numbers", bad, f"{(time.time()-T0)/60:.0f} min")
flush()
p("end: ok", ok, "no-numbers", bad)
if DRY:
    for l in list(open(NUM, encoding="utf-8"))[:5]: p("  sample", l[:400].strip())
publish()

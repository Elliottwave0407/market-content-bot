"""Filing lists that the older-balance-sheet reader needs and that we did not hold (30 Dec 2026). Plain code, no AI.
1) BSE 'Result' filings of April-July 2023 and October-December 2023 (our main list starts April 2024) -> store/balance_lists/bse_2023.jsonl
2) NSE-only companies (no BSE code, mostly NSE SME): result / board-outcome attachments since April 2023, symbol by symbol -> store/balance_lists/nse_only.jsonl
Kept apart from store/result_events so that the coverage ledger, which counts from April 2024, is not changed. Resumable. Env: BUDGET_MIN (130), MAXN (companies, 0 = all)."""
import os, sys, re, json, time
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
import results_fetcher as rf
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store"); OUT = os.path.join(ROOT, "balance_lists"); os.makedirs(OUT, exist_ok=True)
BUDGET = float(os.environ.get("BUDGET_MIN") or "130"); MAXN = int(os.environ.get("MAXN") or "0"); T0 = time.time(); late = lambda: (time.time() - T0) / 60 > BUDGET
STATE = os.path.join(OUT, "_done.json")
try: done = json.load(open(STATE))
except Exception: done = {"days": [], "syms": {}}
def save(): json.dump(done, open(STATE + ".tmp", "w")); os.replace(STATE + ".tmp", STATE)
def qc(head, filed):
    try: return rf.expected_quarter(head, filed)
    except Exception: return None

# ---- 1) NSE-only companies
import nse_results as nse
led = json.load(open(os.path.join(ROOT, "coverage", "ledger.json")))["rows"]; mc = json.load(open(os.path.join(ROOT, "mcap", "mcap.json")))
todo = [r for r in led if r.get("sym") and not mc.get(r["isin"], {}).get("s") and r["sym"] not in done["syms"]]
if MAXN: todo = todo[:MAXN]
H = {"Referer": "https://www.nseindia.com/companies-listing/corporate-filings-announcements"}
WORD = re.compile(r"result|outcome", re.I); s = nse.sess(); bad = n = rows = 0
p("NSE-only companies to list", len(todo))
with open(os.path.join(OUT, "nse_only.jsonl"), "a", encoding="utf-8") as fh:
    for r in todo:
        if late(): p("budget reached"); break
        got, seen, fail = [], set(), False
        idx = "sme" if any("SME" in x for x in r["seg"]) else "equities"
        for ix in (idx, "equities" if idx == "sme" else "sme"):      # a company that moved from SME to the main board has filings under both
            for a, z in (("01-04-2023", "31-03-2024"), ("01-04-2024", "31-03-2025"), ("01-04-2025", datetime.now().strftime("%d-%m-%Y"))):
                j = None
                for att in range(3):
                    try:
                        j = s.get("https://www.nseindia.com/api/corporate-announcements", params={"index": ix, "symbol": r["sym"], "from_date": a, "to_date": z}, headers=H, timeout=45).json()
                        if isinstance(j, list): break
                    except Exception: pass
                    time.sleep(4 * (att + 1)); s = nse.sess()
                if not isinstance(j, list): fail = True; continue
                for x in j:
                    u = x.get("attchmntFile") or ""; h = ((x.get("desc") or "") + " " + (x.get("attchmntText") or ""))[:300]
                    if not u.lower().endswith((".pdf", ".zip")) or not WORD.search(h) or u in seen: continue
                    try: f = datetime.strptime((x.get("an_dt") or "")[:20].strip(), "%d-%b-%Y %H:%M:%S")
                    except Exception: continue
                    if f.month not in (4, 5, 6, 7, 10, 11, 12): continue
                    seen.add(u); got.append({"isin": r["isin"], "sym": r["sym"], "filed": f.strftime("%Y-%m-%d %H:%M:%S"), "head": h, "qcode": qc(h, f), "att": u})
                time.sleep(0.3)
        n += 1
        if fail: bad += 1; continue
        for g in got: fh.write(json.dumps(g, ensure_ascii=False) + "\n")
        done["syms"][r["sym"]] = len(got); rows += len(got)
        if n % 50 == 0: fh.flush(); save(); p("  NSE", n, "companies,", rows, "filings, failed", bad, round((time.time() - T0) / 60), "min")
save(); p("NSE-only: companies", n, "filings", rows, "failed", bad)

# ---- 2) BSE 2023
if not MAXN or MAXN >= 1000 or os.environ.get("BSE_TEST"):
    from bse import BSE
    days, d = [], datetime(2023, 4, 1)
    while d <= datetime(2023, 12, 15):
        if d.month not in (8, 9) and d.strftime("%Y-%m-%d") not in done["days"]: days.append(d)
        d += timedelta(days=1)
    if os.environ.get("BSE_TEST"): days = [x for x in days if x.month == 5 and x.day == 30]
    p("BSE 2023 days to list", len(days)); m = 0; fn = os.path.join(OUT, "bse_2023.jsonl")
    seen = {json.loads(l)["newsid"] for l in open(fn, encoding="utf-8")} if os.path.exists(fn) else set()
    with BSE(download_folder="/tmp") as b, open(fn, "a", encoding="utf-8") as fh:
        _g = b.session.get; b.session.get = lambda *a, **k: _g(*a, **{**k, "timeout": 90})      # the library waits 10 s only; BSE's 2023 pages are slower
        for d in days:
            if late(): p("budget reached"); break
            ok = True
            for pg in range(1, 61):
                data = None
                for att in range(3):
                    try: data = b.announcements(page_no=pg, from_date=d, to_date=d, category="Result"); break
                    except Exception as ex: err = repr(ex)[:160]; time.sleep(5 + 15 * att)
                if data is None: ok = False; p("  BSE", d.date(), "page", pg, err); break
                t = data.get("Table", [])
                if not t: break
                for r in t:
                    nid = str(r.get("NEWSID"))
                    if nid in seen: continue
                    seen.add(nid); head = (r.get("NEWSSUB") or "") + " " + (r.get("HEADLINE") or "")
                    try: f = datetime.fromisoformat((r.get("NEWS_DT") or "")[:19])
                    except Exception: continue
                    m += 1; fh.write(json.dumps({"newsid": nid, "code": str(r.get("SCRIP_CD")).strip(), "name": r.get("SLONGNAME"), "filed": f.strftime("%Y-%m-%d %H:%M:%S"), "head": head.strip()[:240], "qcode": qc(head, f), "att": r.get("ATTACHMENTNAME")}, ensure_ascii=False) + "\n")
            if ok: done["days"].append(d.strftime("%Y-%m-%d"))
            fh.flush()
    save(); p("BSE 2023: new filings", m, "days done", len(done["days"]))
publish()

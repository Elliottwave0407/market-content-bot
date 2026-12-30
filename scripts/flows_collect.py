"""Dated public exchange disclosures, resumable, no AI: python scripts/flows_collect.py LANE   (lanes: nse, nsedeals, bsedeals, bseorders)
nse:       insider/promoter trades (PIT), Reg 29 large-holder changes, quarterly promoter holding  -> store/flows/pit.jsonl, sast.jsonl, shp.jsonl
nsedeals:  NSE bulk and block deals day by day (the feed gives at most 70 rows per call)            -> store/flows/nse_deals.jsonl
bsedeals:  BSE bulk and block deals week by week                                                    -> store/flows/bse_deals.jsonl
bseorders: BSE filings: order wins, credit ratings, acquisitions                                    -> store/flows/bse_news.jsonl
Names of private persons are not stored: a deal keeps the client name only when it is an institution or company. Env: START (2022-01-01), BUDGET_MIN (150)."""
import os, sys, json, re, time, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
LANE = sys.argv[1]; START = dt.date.fromisoformat(os.environ.get("START") or "2022-01-01"); BUDGET = float(os.environ.get("BUDGET_MIN") or "150"); T0 = time.time()
OUT = "store/flows"; os.makedirs(OUT, exist_ok=True); ST = f"{OUT}/_done_{LANE}.json"
try: done = set(json.load(open(ST)))
except Exception: done = set()
TODAY = (dt.datetime.utcnow() + dt.timedelta(hours=5.5)).date(); TODAY = min(TODAY, dt.date.fromisoformat(os.environ.get("END") or "2999-01-01")); late = lambda: (time.time() - T0) / 60 > BUDGET
save = lambda: json.dump(sorted(done), open(ST, "w"))
INST = re.compile(r"\b(fund|trust|bank|insurance|assurance|limited|ltd|llp|pvt|private|capital|securities|invest|partners|holding|asset|llc|inc|plc|corp|company|co|singapore|mauritius|pension|advisor|ventures|enterprise|finance|broking|trading|international|global|societe|goldman|morgan|nomura|citigroup|bofa)", re.I)
nm = lambda s: re.sub(r"\s+", " ", s or "").strip()[:80] if INST.search(s or "") else ""
def num(x):
    try: return float(str(x).replace(",", ""))
    except Exception: return None
def spans(days, first=START):
    a = first
    while a <= TODAY:
        z = min(a + dt.timedelta(days=days - 1), TODAY); yield a, z; a = z + dt.timedelta(days=1)
n = bad = 0
if LANE in ("nse", "nsedeals"):
    import nse_results as nse
    s = nse.sess(); N = "https://www.nseindia.com/api/"
    def get(path, ref, prm):
        global s
        for a in range(4):
            try:
                r = s.get(N + path, params=prm, headers={"Referer": ref}, timeout=60)
                if r.status_code == 200:
                    j = r.json(); j = j if isinstance(j, list) else j.get("data")
                    if isinstance(j, list): return j
            except Exception: pass
            time.sleep(3 * (a + 1)); s = nse.sess()
        return None
    f = lambda d: d.strftime("%d-%m-%Y")
if LANE == "nse":
    R = "https://www.nseindia.com/companies-listing/corporate-filings-insider-trading"
    def lane(tag, path, days, row, fn, first=START):
        global n, bad
        with open(f"{OUT}/{fn}", "a", encoding="utf-8") as h:
            for a, z in spans(days, first):
                k = f"{tag}|{a}"
                if (k in done and z < TODAY - dt.timedelta(days=2)): continue
                if late(): p("budget reached"); return
                j = get(path, R, {"index": "equities", "from_date": f(a), "to_date": f(z)})
                if j is None: bad += 1; continue
                for x in j:
                    y = row(x)
                    if y: h.write(json.dumps(y, ensure_ascii=False) + "\n"); n += 1
                done.add(k); time.sleep(0.3)
        save(); p(tag, "rows so far", n, "failed windows", bad)
    lane("pit", "corporates-pit", 10, lambda x: {"id": x.get("did"), "sym": x.get("symbol"), "at": x.get("date"), "cat": x.get("personCategory"), "typ": x.get("tdpTransactionType"), "mode": x.get("acqMode"), "sec": x.get("secType"), "q": num(x.get("secAcq")), "val": num(x.get("secVal")), "b": num(x.get("befAcqSharesPer")), "a": num(x.get("afterAcqSharesPer"))}, "pit.jsonl")
    lane("sast", "corporate-sast-reg29", 15, lambda x: {"id": x.get("application_no"), "sym": x.get("symbol"), "at": x.get("timestamp"), "typ": x.get("acqSaleType"), "prom": x.get("promoterType"), "mode": x.get("acquisitionMode"), "who": nm(x.get("acquirerName")), "acq": num(x.get("totAcqShare")), "sale": num(x.get("totSaleShare")), "aft": num(x.get("totAftShare"))}, "sast.jsonl")
    lane("shp", "corporate-share-holdings-master", 15, lambda x: {"sym": x.get("symbol"), "isin": x.get("isin"), "at": x.get("broadcastDate"), "q": x.get("date"), "prom": num(x.get("pr_and_prgrp")), "pub": num(x.get("public_val"))}, "shp.jsonl")
elif LANE == "nsedeals":
    R = "https://www.nseindia.com/report-detail/display-bulk-and-block-deals"
    with open(f"{OUT}/nse_deals.jsonl", "a", encoding="utf-8") as h:
        for a, _ in reversed(list(spans(1))):
            if a.weekday() == 6 or str(a) in done: continue
            if late(): p("budget reached"); break
            ok = True; buf = []
            for o in ("bulk_deals", "block_deals"):
                j = get("historicalOR/bulk-block-short-deals", R, {"optionType": o, "from": f(a), "to": f(a)})
                if j is None: ok = False; break
                for x in j: buf.append({"d": str(a), "k": o[:4], "sym": x.get("BD_SYMBOL"), "who": nm(x.get("BD_CLIENT_NAME")), "s": (x.get("BD_BUY_SELL") or "")[:1], "q": x.get("BD_QTY_TRD"), "p": x.get("BD_TP_WATP"), "cut": len(j) >= 70})
            if not ok: bad += 1; continue
            for y in buf: h.write(json.dumps(y, ensure_ascii=False) + "\n")
            n += len(buf)
            if a < TODAY: done.add(str(a))
            time.sleep(0.15)
else:
    from bse import BSE
    with BSE(download_folder="/tmp") as b:
        g = b.session.get; b.session.get = lambda *a, **k: g(*a, **{**k, "timeout": 90})
        if LANE == "bsedeals":
            with open(f"{OUT}/bse_deals.jsonl", "a", encoding="utf-8") as h:
                for a, z in spans(7):
                    if str(a) in done: continue
                    j = None
                    for t in range(3):
                        try: j = b.session.get(f"{b.api_url}/BulkblockDeal/w?fromdt={a:%d/%m/%Y}&todt={z:%d/%m/%Y}&type=&scripcode=").json().get("Table") or []; break
                        except Exception: time.sleep(4 * (t + 1))
                    if j is None: bad += 1; continue
                    for x in j: h.write(json.dumps({"d": str(dt.datetime.strptime(x["DEAL_DATE"], "%d %b %Y").date()), "code": str(x["SCRIP_CODE"]), "who": nm(x["CLIENT_NAME"]), "s": x["TRANSACTION_TYPE"], "q": x["QUANTITY"], "p": x["PRICE"]}, ensure_ascii=False) + "\n"); n += 1
                    if z < TODAY: done.add(str(a))
        else:
            SUB = {"order": "Award of Order / Receipt of Order", "rating": "Credit Rating", "acq": "Acquisition"}
            with open(f"{OUT}/bse_news.jsonl", "a", encoding="utf-8") as h:
                for a, _ in reversed(list(spans(1, max(START, dt.date(2022, 1, 1))))):
                    for k, sub in SUB.items():
                        key = f"{k}|{a}"
                        if key in done: continue
                        if late(): break
                        pg, ok, got = 1, True, 0
                        while pg <= 10:
                            j = None
                            for t in range(3):
                                try: j = b.announcements(page_no=pg, from_date=dt.datetime.combine(a, dt.time()), to_date=dt.datetime.combine(a, dt.time()), category="Company Update", subcategory=sub); break
                                except Exception: time.sleep(3 * (t + 1))
                            if j is None: ok = False; break
                            t_ = j.get("Table") or []
                            for x in t_: h.write(json.dumps({"k": k, "code": str(x.get("SCRIP_CD")), "at": (x.get("NEWS_DT") or "")[:19], "head": ((x.get("HEADLINE") or "") or (x.get("NEWSSUB") or ""))[:400], "att": x.get("ATTACHMENTNAME")}, ensure_ascii=False) + "\n"); n += 1; got += 1
                            tot = ((j.get("Table1") or [{}])[0].get("ROWCNT")) or 0
                            if not t_ or got >= tot: break
                            pg += 1
                        if not ok: bad += 1
                        elif a < TODAY: done.add(key)
                    if late(): p("budget reached at", a); break
save(); p("end", LANE, "rows", n, "failed", bad, "windows done", len(done), round((time.time() - T0) / 60), "min"); publish()

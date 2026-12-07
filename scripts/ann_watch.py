"""BSE announcements (all categories) for the watchlist, ~24 months in 90-day windows -> store/ann_watch/<code>.jsonl. Listing only."""
import json, os, sys, time, datetime as dt
sys.path.insert(0, "scripts")
from ci_out import p, publish
from bse import BSE
W = [w for w in json.load(open("store/watchlist.json")) if w.get("code")]
only = set((os.environ.get("ONLY") or "").split(",")) - {""}
CH = int(os.environ.get("CHUNK") or "90")
to = dt.date.today(); frm = to - dt.timedelta(days=730)
os.makedirs("store/ann_watch", exist_ok=True)
D = lambda d: dt.datetime.combine(d, dt.time())
windows = []
e_ = to
while e_ > frm:
    windows.append((max(frm, e_ - dt.timedelta(days=CH - 1)), e_)); e_ -= dt.timedelta(days=CH)
tot = 0
with BSE(download_folder="/tmp") as b:
    for w in W:
        if only and w["code"] not in only: continue
        rows, seen, errs = [], set(), 0
        for a_, b_ in windows:
            pg = 1
            while pg <= 40:
                data = None
                for att in range(2):
                    try:
                        data = b.announcements(page_no=pg, from_date=D(a_), to_date=D(b_), scripcode=w["code"]); break
                    except Exception as ex:
                        err = str(ex)[:50]; time.sleep(2 + 3 * att)
                if data is None:
                    errs += 1
                    if errs <= 2: p(w["name"][:22], a_, "ERR", err)
                    break
                t = data.get("Table") or []
                new = 0
                for r in t:
                    k = r.get("NEWSID")
                    if k in seen: continue
                    seen.add(k); new += 1
                    rows.append({"id": k, "filed": r.get("NEWS_DT") or r.get("DissemDT"), "cat": r.get("CATEGORYNAME"), "sub": r.get("SUBCATNAME"),
                                 "head": ((r.get("NEWSSUB") or "") + " " + (r.get("HEADLINE") or ""))[:300], "att": r.get("ATTACHMENTNAME"), "more": (r.get("MORE") or "")[:600]})
                if not new: break
                pg += 1; time.sleep(0.3)
        with open(f"store/ann_watch/{w['code']}.jsonl", "w") as f:
            for r in rows: f.write(json.dumps(r) + "\n")
        c = {}
        for r in rows: c[r["cat"]] = c.get(r["cat"], 0) + 1
        tot += len(rows); p(w["name"][:26], w["code"], len(rows), "errs", errs, dict(sorted(c.items(), key=lambda x: -x[1])[:5]))
# NSE-only (SME) companies: NSE corporate-announcements by symbol
try:
    import nse_results as nse
    ss = nse.sess()
    H = {"Referer": "https://www.nseindia.com/companies-listing/corporate-filings-announcements"}
    for w in json.load(open("store/watchlist.json")):
        if w.get("code") or not w.get("sym"): continue
        if only and w["sym"] not in only: continue
        rows, seen = [], set()
        ss = nse.sess(); time.sleep(1)
        for idx in ("sme", "equities"):
            for a_, z_ in (("01-01-2025", "31-12-2025"), ("01-01-2026", to.strftime("%d-%m-%Y")), ("01-12-2024", "31-12-2024")):
                j = []
                for att in range(4):
                    try:
                        j = ss.get("https://www.nseindia.com/api/corporate-announcements", params={"index": idx, "symbol": w["sym"], "from_date": a_, "to_date": z_}, headers=H, timeout=60).json(); break
                    except Exception as ex:
                        time.sleep(6 * (att + 1)); ss = nse.sess()
                if not isinstance(j, list): p("NSE nonlist", w["sym"], idx, str(j)[:80]); j = []
                for x in j:
                    k = (x.get("an_dt"), x.get("attchmntFile"), x.get("desc"))
                    if k in seen: continue
                    seen.add(k)
                    rows.append({"id": x.get("seq_id") or str(k), "filed": x.get("an_dt"), "cat": x.get("desc"), "sub": x.get("desc"), "head": (x.get("attchmntText") or "")[:300], "att": x.get("attchmntFile"), "more": (x.get("attchmntText") or "")[:600], "nse": True})
                time.sleep(0.5)
        with open(f"store/ann_watch/nse_{w['sym']}.jsonl", "w") as f:
            for r in rows: f.write(json.dumps(r) + "\n")
        tot += len(rows); p("NSE", w["sym"], len(rows))
except Exception as ex:
    p("NSE branch error", repr(ex)[:120])
p("total", tot); publish()

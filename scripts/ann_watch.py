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
p("total", tot); publish()

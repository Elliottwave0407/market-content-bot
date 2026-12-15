"""Standalone probe: market-wide BSE announcements for the last N days. Counts per day, per category/sub-category, size, and how many are 'business update' types.
Writes nothing to the stores. Usage: DAYS=3 python3 scripts/ann_all_probe.py"""
import json, os, sys, time, collections, datetime as dt
sys.path.insert(0, "scripts")
from ci_out import p, publish
from bse import BSE
N = int(os.environ.get("DAYS") or "3")
today = dt.date.today()
tot = collections.Counter(); sizes = 0; sub = collections.Counter(); sample = {}
with BSE(download_folder="/tmp") as b:
    for k in range(1, N + 1):
        d = dt.datetime.combine(today - dt.timedelta(days=k), dt.time())
        rows, seen, pg, t0 = [], set(), 1, time.time()
        while pg <= 150:
            data = None
            for att in range(3):
                try: data = b.announcements(page_no=pg, from_date=d, to_date=d); break
                except Exception as ex: err = str(ex)[:60]; time.sleep(2 + 3 * att)
            if data is None: p(d.date(), "page", pg, "ERR", err); break
            t = data.get("Table") or []
            new = 0
            for r in t:
                i = r.get("NEWSID")
                if i in seen: continue
                seen.add(i); new += 1; rows.append(r)
            if not new: break
            pg += 1; time.sleep(0.2)
        n = len(rows); by = collections.Counter(r.get("CATEGORYNAME") for r in rows)
        p(d.date(), "rows", n, "pages", pg - 1, "secs", round(time.time() - t0), dict(by.most_common(6)))
        for r in rows:
            key = (r.get("CATEGORYNAME"), r.get("SUBCATNAME")); sub[key] += 1
            sizes += len(json.dumps({"id": r.get("NEWSID"), "filed": r.get("NEWS_DT"), "cat": r.get("CATEGORYNAME"), "sub": r.get("SUBCATNAME"), "head": ((r.get("NEWSSUB") or "") + " " + (r.get("HEADLINE") or ""))[:300], "att": r.get("ATTACHMENTNAME"), "more": (r.get("MORE") or "")[:600], "code": r.get("SCRIP_CD")}))
            sample.setdefault(key, (r.get("SLONGNAME"), (r.get("NEWSSUB") or "")[:90]))
        tot["rows"] += n
p("TOTAL rows", tot["rows"], "bytes if all stored", sizes, "per day", sizes // max(1, N))
for (c, s), n in sub.most_common(45): p(n, "|", c, "|", s, "|", sample[(c, s)][0], "-", sample[(c, s)][1])
publish()

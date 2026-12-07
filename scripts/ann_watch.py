"""BSE announcements (all categories) for the watchlist, last ~24 months -> store/ann_watch/<code>.jsonl. Listing only."""
import json, os, sys, time, datetime as dt, requests
sys.path.insert(0, "scripts")
from ci_out import p, publish
H = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.bseindia.com/", "Origin": "https://www.bseindia.com", "Accept": "application/json"}
W = [w for w in json.load(open("store/watchlist.json")) if w.get("code")]
only = set((os.environ.get("ONLY") or "").split(",")) - {""}
to = dt.date.today(); frm = to - dt.timedelta(days=730)
os.makedirs("store/ann_watch", exist_ok=True)
S = requests.Session(); S.headers.update(H)
tot = 0
for w in W:
    if only and w["code"] not in only: continue
    rows, pg, seen = [], 1, set()
    while pg <= 40:
        u = ("https://api.bseindia.com/BseIndiaAPI/api/AnnGetData/w?pageno=%d&strCat=-1&strPrevDate=%s&strScrip=%s&strSearch=P&strToDate=%s&strType=C&subcategory=-1"
             % (pg, frm.strftime("%Y%m%d"), w["code"], to.strftime("%Y%m%d")))
        try:
            j = S.get(u, timeout=30).json()
        except Exception as e:
            p(w["name"], "ERR", str(e)[:60]); break
        t = j.get("Table") or []
        if not t: break
        new = 0
        for r in t:
            k = r.get("NEWSID")
            if k in seen: continue
            seen.add(k); new += 1
            rows.append({"id": k, "filed": r.get("NEWS_DT") or r.get("DissemDT"), "cat": r.get("CATEGORYNAME"), "sub": r.get("SUBCATNAME"), "head": (r.get("NEWSSUB") or r.get("HEADLINE") or "")[:300], "att": r.get("ATTACHMENTNAME"), "more": (r.get("MORE") or "")[:600]})
        if not new: break
        pg += 1; time.sleep(0.4)
    with open(f"store/ann_watch/{w['code']}.jsonl", "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    c = {}
    for r in rows: c[r["cat"]] = c.get(r["cat"], 0) + 1
    tot += len(rows); p(w["name"][:28], w["code"], len(rows), dict(sorted(c.items(), key=lambda x: -x[1])[:6]))
p("total", tot); publish()

"""Dry check of the shared BSE reader: what every robot would get now. Posts nothing, stores nothing."""
import os, sys, json, collections, datetime as dt; os.environ["BSE_NEW"] = "1"; sys.path.insert(0, "scripts")
from bse import BSE; import bse, results_fetcher as rf
n = bse.ist()
with BSE(download_folder="/tmp") as b:
    T = []; pg = 1
    while True:
        d = b.announcements(page_no=pg, from_date=n, to_date=n); T += d["Table"]
        if len(T) >= d["Table1"][0]["ROWCNT"] or not d["Table"]: break
        pg += 1
    print("filings today", len(T), "ids distinct", len({t["NEWSID"] for t in T}), "read from the document", bse._C.get("docs", 0)); C = collections.Counter((t["CATEGORYNAME"], t["SUBCATNAME"]) for t in T); [print("  ", v, k) for k, v in C.most_common(30)]
    for t in T:
        if t["SUBCATNAME"] in ("Financial Results", "Outcome of Board Meeting", "Award of Order / Receipt of Order", "Press Release / Media Release", "General", "Acquisition", "Earnings Call Transcript", "Investor Presentation"): print("ROW", t["NEWS_DT"][11:16], t["SCRIP_CD"], "|", t["SUBCATNAME"], "|", t["NEWSSUB"].split(" - ", 2)[-1][:90], "|", t["HEADLINE"][:110])
    print("one company", len(b.announcements(page_no=1, from_date=n - dt.timedelta(days=5), to_date=n, scripcode="530843")["Table"]), "by kind", b.announcements(page_no=1, from_date=n, to_date=n, category="Board Meeting")["Table1"])
    for c in ("500325", "513262"): print("FIELDS", c, bse._results(c, 131, True))
    for c, nm in (("543920", "CFF"), ("532540", "TCS"), ("500325", "RELIANCE"), ("500180", "HDFCBANK"), ("513262", "SSWL")):
        for ba in ("standalone", "consolidated"):
            try: r = rf.fetch(b, c, nm, ba, 131); print("RES", nm, ba, r)
            except Exception as e: print("RES", nm, ba, type(e).__name__, e)
    for g in ("A", "B", "M", "X"): L = b.listSecurities(group=g); print("LIST", g, len(L), "with value", sum(x["Mktcap"] != "" for x in L), L[0])
    print("QUOTE", b.quote("500325"), "price day", bse._prices()[0], "refusals met", bse.REF["n"])

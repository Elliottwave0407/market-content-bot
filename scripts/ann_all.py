"""Market-wide BSE announcements (all listed companies), filtered to business-relevant ones -> store/ann_all/YYYY-MM.jsonl (keyed by id).
Usage: DAYS=3 python3 scripts/ann_all.py   (DAYS = how many past days incl. today; backfill with DAYS=90)"""
import json, os, sys, time, re, glob, datetime as dt
sys.path.insert(0, "scripts")
from ci_out import p, publish
from bse import BSE
N = int(os.environ.get("DAYS") or "3")
KEEP_SUB = re.compile(r"press release|media release|analyst|investor meet|investor presentation|presentation|award of order|receipt of order|order|acquisition|scheme of arrangement|"
                      r"credit rating|earnings call|transcript|audio|video recording|outcome of board|financial result|fund raising|preferential|qualified institutional|"
                      r"issue of securities|rights issue|buy ?back|dividend|bonus|split|sub-division|capacity|expansion|commissioning|joint venture|agreement|"
                      r"change in management|resignation of chief|appointment of chief|managing director|divest|disposal|amalgamation|merger|demerger|"
                      r"fire|strike|lockout|litigation|penalty|raid|fraud|default|guidance|outcome without intimation|new project|incorporation|subsidiar|stake|joint", re.I)
KEEP_CAT = re.compile(r"^(result|board meeting)$", re.I)
KEEP_HEAD = re.compile(r"guidance|outlook|order win|bagged|secures|capex|expansion|commission|launch|tie-?up|partnership|acquir|demerger|merger|buyback|dividend|plant|capacity|investor|analyst|concall|earnings call", re.I)
DROP_SUB = re.compile(r"newspaper|trading window|sast|insider|demise|cessation|company secretary|compliance officer|statutory auditor|memorandum|articles|scrutinizer|postal ballot|esop|esps|"
                      r"allotment of equity|certificate|record date|loss of|duplicate|reg\. 57|reg\. 74|reg\. 40|reg\. 13|reg\. 24|reg\. 27|reg\. 31|reg\. 32|reg\. 33|reg\. 34|rectification|change in directorate|"
                      r"committee of creditors|clarification|board meeting rescheduled|meeting updates|reg\. 29", re.I)
def keep(r):
    cat = (r.get("CATEGORYNAME") or "").strip(); sub = (r.get("SUBCATNAME") or "").strip()
    head = (r.get("NEWSSUB") or "") + " " + (r.get("HEADLINE") or "")
    if cat.lower() in ("insider trading / sast", "agm/egm"): return False
    if cat.lower() in ("result",) and "delay" not in head.lower(): return True
    if sub and DROP_SUB.search(sub) and not KEEP_SUB.search(sub): return False
    if sub and KEEP_SUB.search(sub): return True
    if cat.lower() == "board meeting" and re.search(r"outcome", sub + head, re.I): return True
    if cat.lower() in ("company update", "others") and KEEP_HEAD.search(head): return True
    return False
today = dt.date.today(); rows_new = {}
tot = scanned = 0
with BSE(download_folder="/tmp") as b:
    for k in range(0, N):
        d = dt.datetime.combine(today - dt.timedelta(days=k), dt.time())
        seen, pg, t0, n, kept, err = set(), 1, time.time(), 0, 0, ""
        while pg <= 150:
            data = None
            for att in range(3):
                try: data = b.announcements(page_no=pg, from_date=d, to_date=d); break
                except Exception as ex: err = str(ex)[:60]; time.sleep(2 + 3 * att)
            if data is None: p(d.date(), "page", pg, "ERR", err); break
            new = 0
            for r in data.get("Table") or []:
                i = r.get("NEWSID")
                if i in seen: continue
                seen.add(i); new += 1; n += 1
                if keep(r):
                    kept += 1
                    rows_new[i] = {"id": i, "filed": r.get("NEWS_DT") or r.get("DissemDT"), "code": r.get("SCRIP_CD"), "name": r.get("SLONGNAME"),
                                   "cat": r.get("CATEGORYNAME"), "sub": r.get("SUBCATNAME"),
                                   "head": ((r.get("NEWSSUB") or "") + " " + (r.get("HEADLINE") or ""))[:300], "att": r.get("ATTACHMENTNAME"), "more": (r.get("MORE") or "")[:600]}
            if not new: break
            pg += 1; time.sleep(0.2)
        scanned += n; p(d.date(), "scanned", n, "kept", kept, "secs", round(time.time() - t0))
os.makedirs("store/ann_all", exist_ok=True)
by = {}
for r in rows_new.values(): by.setdefault((r["filed"] or "")[:7] or "unknown", {})[r["id"]] = r
for m, rs in by.items():
    fn = f"store/ann_all/{m}.jsonl"; old = {}
    if os.path.exists(fn):
        for l in open(fn):
            try: x = json.loads(l); old[x["id"]] = x
            except Exception: pass
    old.update(rs)
    with open(fn, "w") as f:
        for x in sorted(old.values(), key=lambda x: x.get("filed") or ""): f.write(json.dumps(x) + "\n")
    p(m, "total rows now", len(old))
p("scanned", scanned, "kept", len(rows_new), "size KB", sum(os.path.getsize(f) for f in glob.glob("store/ann_all/*.jsonl")) // 1024)
publish()

"""History of price-relevant BSE filings for every listed company, headline and exact time, no AI. python scripts/news_hist.py 2025-01  (one month per job) -> store/news_hist/YYYY-MM.jsonl.gz
Left out on purpose: results (held elsewhere), credit ratings, insider/SAST, board and auditor changes, compliance notices. Resumable: a finished month is skipped."""
import sys, os, re, json, gzip, time, calendar, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
from bse import BSE
MON = sys.argv[1].split(","); BUDGET = float(os.environ.get("BUDGET_MIN") or "165"); T0 = time.time(); D = "store/news_hist"; os.makedirs(D, exist_ok=True)
SKIP = re.compile(r"newspaper|trading window|sast|insider|credit rating|cessation|company secretary|compliance officer|auditor|memorandum|articles|scrutini|postal ballot|esop|esps|loss of (share|cert)|duplicate|\breg(ulation)?\.? ?(7|13|24|27|29|31|32|33|34|39|40|57|74|76)\b|rectification|directorate|change in management|registrar|closure|record date|book closure|agm|egm|dividend|monitoring agency|statement of deviation|investor meet|investor presentation|transcript|secretarial|brsr|sustainability|re-?lodge|corporate governance|structured digital|certificate under", re.I)
TYPES = [("negative", r"\bfire\b|accident|strike|lock-?out|shut ?down|suspen|penalt|raid|search and seizure|income tax|gst (demand|order)|show cause|fraud|default|insolvency|nclt|cancel|terminat|recall|warning letter|import alert|form 483|litigation|arbitration"),
 ("order", r"award of order|receipt of order|\border(s)?\b.{0,40}(win|won|receiv|bag|secur|worth|from|value)|bag(s|ged)|letter of (award|intent|acceptance)|\bLOA\b|\bLOI\b|work order|purchase order|\bL1\b|contract"),
 ("capacity", r"capacit|expansion|commission|commercial production|new (plant|unit|facility|project)|greenfield|brownfield|capex|capital expenditure|trial (run|production)"),
 ("approval", r"usfda|anda|\bapproval\b|patent|clinical|\bpli\b|licen[cs]e|certif|accredit|empanel|environment(al)? clearance"),
 ("deal", r"acqui|merger|amalgamat|demerger|scheme of arrangement|joint venture|\bjv\b|stake|divest|slump sale|disposal|subsidiar"),
 ("tieup", r"\bmou\b|memorandum of understanding|partner|collaborat|tie-?up|agreement|strategic"),
 ("funds", r"preferential|qualified institution|\bqip\b|rights issue|fund rais|warrant|issue of securities"),
 ("capital", r"buy ?back|bonus|split|sub-?division"),
 ("launch", r"launch|new product|introduc|foray|enter(s|ed|ing) into"), ("update", r"business update|operational update|sales (update|volume|figure)|provisional|monthly|guidance|outlook"), ("press", r"press release|media release")]
TYPES = [(k, re.compile(r, re.I)) for k, r in TYPES]
def month(b, m):
    y, mo = map(int, m.split("-")); last = min(dt.date(y, mo, calendar.monthrange(y, mo)[1]), dt.date.today()); fn = f"{D}/{m}.jsonl.gz"; dn = f"{D}/_done_{m}.json"
    try: done = json.load(open(dn))
    except Exception: done = []
    rows = {}
    if os.path.exists(fn):
        for l in gzip.open(fn, "rt", encoding="utf-8"): x = json.loads(l); rows[x["id"]] = x
    d = dt.date(y, mo, 1); scanned = 0; bad = 0
    while d <= last:
        if str(d) in done: d += dt.timedelta(days=1); continue
        if (time.time() - T0) / 60 > BUDGET: p("budget reached", d); break
        ok, pg, seen, tot = True, 1, 0, None
        while pg <= 150:
            j = None
            for a in range(4):
                try: j = b.announcements(page_no=pg, from_date=dt.datetime.combine(d, dt.time()), to_date=dt.datetime.combine(d, dt.time())); break
                except Exception: time.sleep(3 * (a + 1))
            if j is None: ok = False; break
            t = j.get("Table") or []; tot = tot or ((j.get("Table1") or [{}])[0].get("ROWCNT")) or 0
            for r in t:
                seen += 1; cat = (r.get("CATEGORYNAME") or ""); sub = (r.get("SUBCATNAME") or ""); s = (r.get("NEWSSUB") or ""); h = (r.get("HEADLINE") or ""); s = re.sub(r"^.*?- \d{6} - ", "", s)
                if cat.lower() in ("result", "agm/egm", "insider trading / sast", "integrated filing") or SKIP.search(sub): continue
                txt = f"{sub} {s} {h} {(r.get('MORE') or '')[:600]}"; k = next((n for n, x in TYPES if x.search(txt)), None)
                if not k or (sub.lower() in ("", "general") and SKIP.search(s)): continue
                rows[r["NEWSID"]] = {"id": r["NEWSID"], "at": (r.get("NEWS_DT") or r.get("DissemDT") or "")[:19], "code": str(r.get("SCRIP_CD")), "k": k, "sub": sub[:60], "head": re.sub(r"\s+", " ", (s + " | " + h) if h and h[:40] not in s else s)[:420], "att": r.get("ATTACHMENTNAME")}
            if not t or seen >= tot: break
            pg += 1; time.sleep(0.1)
        scanned += seen
        if ok and d < dt.date.today(): done.append(str(d))
        elif not ok: bad += 1
        d += dt.timedelta(days=1)
    with gzip.open(fn, "wt", encoding="utf-8") as f:
        for x in sorted(rows.values(), key=lambda x: x["at"]): f.write(json.dumps(x, ensure_ascii=False) + "\n")
    json.dump(sorted(done), open(dn, "w")); c = {}
    for x in rows.values(): c[x["k"]] = c.get(x["k"], 0) + 1
    p(m, "scanned", scanned, "kept", len(rows), "failed days", bad, c)
with BSE(download_folder="/tmp") as b:
    g = b.session.get; b.session.get = lambda *a, **k: g(*a, **{**k, "timeout": 60})
    for m in MON: month(b, m)
publish()

"""Insider and promoter trades in NSE's newer format (list: corporates-pit-gg, one XBRL file per filing), from 20 April 2026 on. No AI.
Writes store/flows/pit26.jsonl, one line per trade. The person's name is never stored or printed, only the category (Promoter, Director, ...).
Env: START (2026-04-20), END, BUDGET_MIN (150), DRY=1 (one window, first files, element names only, nothing saved)."""
import os, sys, json, re, time, datetime as dt, collections
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p
import nse_results as nse
START = dt.date.fromisoformat(os.environ.get("START") or "2026-04-20"); BUDGET = float(os.environ.get("BUDGET_MIN") or "150"); DRY = os.environ.get("DRY") == "1"; T0 = time.time()
TODAY = (dt.datetime.utcnow() + dt.timedelta(hours=5.5)).date(); END = min(TODAY, dt.date.fromisoformat(os.environ.get("END") or "2999-01-01"))
OUT = "store/flows/pit26.jsonl"; ST = "store/flows/_done_pit26.json"
REF = "https://www.nseindia.com/companies-listing/corporate-filings-insider-trading"; API = "https://www.nseindia.com/api/corporates-pit-gg"
late = lambda: (time.time() - T0) / 60 > BUDGET
try: done = set(json.load(open(ST)))
except Exception: done = set()
s = nse.sess()
def num(x):
    try: return float(str(x).replace(",", ""))
    except Exception: return None
def listing(a, z):
    global s
    for t in range(4):
        try:
            r = s.get(API, params={"index": "equities", "from_date": a.strftime("%d-%m-%Y"), "to_date": z.strftime("%d-%m-%Y")}, headers={"Referer": REF}, timeout=60)
            if r.status_code == 200:
                j = r.json(); j = j if isinstance(j, list) else j.get("data")
                if isinstance(j, list): return j
            elif DRY: p("list status", r.status_code)
        except Exception as e:
            if DRY: p("list error", type(e).__name__)
        time.sleep(3 * (t + 1)); s = nse.sess()
    return None
def xml(url):
    for t in range(4):
        try:
            r = s.get(url, headers={"Referer": REF}, timeout=45)
            if r.status_code == 200 and b"<" in r.content[:200]: return r.content
            if r.status_code == 404: return b""
        except Exception: pass
        time.sleep(1.5 * (t + 1))
    return None
def facts(raw):
    g = collections.defaultdict(dict)
    for e in ET.fromstring(raw).iter():
        c = e.attrib.get("contextRef")
        if c: g[c][e.tag.split("}")[-1]] = (e.text or "").strip()
    return g
def pick(f, *keys):
    for k in keys:
        if f.get(k) not in (None, ""): return f[k]
    return None
def rows(x, raw):
    g = facts(raw); head = {}
    for c in g:
        if not re.match(r"Disclosure\d+", c): head.update(g[c])
    out = []
    for c, f in g.items():
        if not re.match(r"Disclosure\d+", c): continue
        pc = lambda *k: (lambda v: None if v is None else round(v * 100, 4))(num(pick(f, *k)))
        out.append({"id": f'{x.get("appId")}-{c[10:]}', "sym": x.get("symbol"), "isin": head.get("ISINCode") or head.get("ISIN"), "at": x.get("broadcastDateTime") or x.get("exchdisstime"), "rev": x.get("prevAppId") or None,
            "cat": pick(f, "CategoryOfPerson"), "typ": pick(f, "SecuritiesAcquiredOrDisposedTransactionType"), "mode": pick(f, "ModeOfAcquisitionOrDisposal"), "sec": pick(f, "TypeOfInstrument", "SecuritiesAcquiredOrDisposedTypeOfSecurity", "TypeOfSecurity", "SecuritiesHeldPriorToAcquisitionOrDisposalTypeOfSecurity"),
            "q": num(pick(f, "SecuritiesAcquiredOrDisposedNumberOfSecurity")), "val": num(pick(f, "SecuritiesAcquiredOrDisposedValueOfSecurity")),
            "b": pc("SecuritiesHeldPriorToAcquisitionOrDisposalPercentageOfShareholding"), "a": pc("SecuritiesHeldPostAcquistionOrDisposalPercentageOfShareholding", "SecuritiesHeldPostAcquisitionOrDisposalPercentageOfShareholding"),
            "d": pick(f, "DateOfAllotmentAdviceOrAcquisitionOfSharesOrSaleOfSharesSpecifyFromDate"), "d2": pick(f, "DateOfAllotmentAdviceOrAcquisitionOfSharesOrSaleOfSharesSpecifyToDate")})
    return out
if DRY:
    j = listing(END - dt.timedelta(days=4), END); p("filings in 5 days", None if j is None else len(j))
    if j:
        p("list fields", sorted(j[0])); names = collections.Counter(); n = 0
        for x in j[:12]:
            raw = xml(x.get("xmlFileName") or "")
            if not raw: p("file not read"); continue
            g = facts(raw); p("contexts", sorted(g)[:6], len(g))
            for c in g: names.update(g[c].keys())
            for y in rows(x, raw)[:2]: p(json.dumps(y))
            n += 1
        p("files read", n); p("element names", sorted(names))
        for d0 in ("2026-04-20", "2026-05-01", "2026-05-11", "2026-08-01"):
            a = dt.date.fromisoformat(d0); q = listing(a, a + dt.timedelta(days=9)); p("10 days from", d0, None if q is None else len(q))
    sys.exit(0)
n = bad = miss = 0; a = START
with open(OUT, "a", encoding="utf-8") as h:
    while a <= END and not late():
        z = min(a + dt.timedelta(days=4), END); j = listing(a, z)
        if j is None: bad += 1; a = z + dt.timedelta(days=1); continue
        todo = [x for x in j if str(x.get("appId")) not in done and x.get("xmlFileName")]
        with ThreadPoolExecutor(6) as ex: raws = list(ex.map(lambda x: xml(x["xmlFileName"]), todo))
        for x, raw in zip(todo, raws):
            if raw is None: miss += 1; continue
            try: R = rows(x, raw) if raw else []
            except Exception: miss += 1; continue
            for y in R: h.write(json.dumps(y, ensure_ascii=False) + "\n"); n += 1
            done.add(str(x.get("appId")))
        h.flush(); json.dump(sorted(done), open(ST, "w")); p(a, "filings", len(j), "new", len(todo), "trades so far", n, "unread", miss); a = z + dt.timedelta(days=1)
p("DONE trades", n, "unread files", miss, "failed windows", bad)
if bad or miss > 50: sys.exit(1)

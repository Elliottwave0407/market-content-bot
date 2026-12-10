"""Standalone probe (10 Dec): for the top-1000 companies by market cap that show NO earnings-call data, read 24 months of BSE announcements and separate
 (a) the company announced/held calls and filed a transcript or audio link we did not capture = OUR MISS,
 (b) the company announced calls but filed no transcript/audio on BSE,
 (c) no call-related announcement at all = company does not appear to hold calls.
Writes store/concall_coverage/top_missing_probe.json. Listing only; touches no other store."""
import json, os, sys, re, time, datetime as dt
sys.path.insert(0, "scripts")
from ci_out import p, publish
from bse import BSE
L = json.load(open("store/coverage/ledger_v2.json"))["rows"]
mc = json.load(open("store/mcap/mcap.json")); md = json.load(open("store/mcap/mcap_derived.json"))
def m(i):
    v = (mc.get(i) or {}).get("m")
    if v is None:
        d = md.get(i); v = d.get("m") if isinstance(d, dict) else d
    return v
top = sorted([r for r in L if m(r["isin"])], key=lambda r: -m(r["isin"]))[:1000]
todo = [(r, (mc.get(r["isin"]) or {}).get("s")) for r in top if r["s"].get("concall") != "shown"]
bse_ok = [(r, c) for r, c in todo if c]
p("top-1000 without concall:", len(todo), "with BSE code:", len(bse_ok), "NSE-only:", len(todo) - len(bse_ok))
KW = re.compile(r"transcript|audio|conference call|earnings call|con[\s-]?call|concall|analyst|investor meet|investors? call|earnings? (?:presentation|update)", re.I)
TR = re.compile(r"transcript|audio", re.I)
to_ = dt.date.today(); frm = to_ - dt.timedelta(days=730)
D = lambda d: dt.datetime.combine(d, dt.time())
wins = []; e_ = to_
while e_ > frm: wins.append((max(frm, e_ - dt.timedelta(days=89)), e_)); e_ -= dt.timedelta(days=90)
res = {}; T0 = time.time()
with BSE(download_folder="/tmp") as b:
    for r, code in bse_ok:
        if (time.time() - T0) / 60 > 40: break
        hits = []; n = 0; seen = set(); err = 0
        for a_, b_ in wins:
            pg = 1
            while pg <= 30:
                data = None
                for att in range(2):
                    try: data = b.announcements(page_no=pg, from_date=D(a_), to_date=D(b_), scripcode=code); break
                    except Exception: time.sleep(2 + 3 * att)
                if data is None: err += 1; break
                t = data.get("Table") or []; new = 0
                for x in t:
                    k = x.get("NEWSID")
                    if k in seen: continue
                    seen.add(k); new += 1; n += 1
                    h = ((x.get("NEWSSUB") or "") + " " + (x.get("HEADLINE") or "") + " " + (x.get("MORE") or ""))[:500]
                    if KW.search(h): hits.append({"d": (x.get("NEWS_DT") or "")[:10], "sub": x.get("SUBCATNAME"), "h": h[:160], "att": x.get("ATTACHMENTNAME")})
                if not new: break
                pg += 1; time.sleep(0.3)
        tr = [h for h in hits if TR.search(h["h"])]
        cls = "our_miss_transcript_or_audio_filed" if tr else ("calls_announced_no_transcript_filed" if hits else "no_call_related_announcement")
        res[code] = {"isin": r["isin"], "name": r["name"], "mcap_cr": round(m(r["isin"])), "all_ann": n, "call_hits": len(hits), "transcript_hits": len(tr), "cls": cls, "errs": err, "sample": (tr or hits)[:3]}
        p(r["name"][:24], code, "ann", n, "hits", len(hits), "tr", len(tr), cls)
import collections
p("SUMMARY", dict(collections.Counter(v["cls"] for v in res.values())))
os.makedirs("store/concall_coverage", exist_ok=True)
json.dump(res, open("store/concall_coverage/top_missing_probe.json", "w"), indent=0)
publish()

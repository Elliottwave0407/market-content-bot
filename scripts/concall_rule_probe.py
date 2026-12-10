"""Standalone probe (10 Dec): how many earnings-call transcripts does the BSE detector rule in concall_scan.find_transcripts drop?
Scans BSE announcements day by day (FROM_DAY..TO_DAY), keeps rows that mention a transcript (not AGM/webinar/postal ballot) and splits them into matched by the current rule vs not matched.
Writes store/concall_coverage/rule_probe.json (counts, unmatched headline wordings, unmatched rows with code/day/link). Listing only."""
import os, sys, re, json, time, collections
from datetime import datetime, timedelta
sys.path.insert(0, "scripts")
from ci_out import p, publish
import recap_post as rp
FROM = os.environ.get("FROM_DAY") or "2026-08-01"; TO = os.environ.get("TO_DAY") or datetime.utcnow().strftime("%Y-%m-%d"); BUDGET = float(os.environ.get("BUDGET_MIN") or "45")
T0 = time.time(); d = datetime.fromisoformat(FROM); end = datetime.fromisoformat(TO)
BAD = ("annual general", "agm", "webinar", "postal ballot", "extra-ordinary", "egm")
cur = []; unm = []; days = 0; skipped = []
while d <= end and (time.time() - T0) / 60 < BUDGET:
    if d.weekday() < 5:
        try:
            for x in rp._fetch_day(d):
                txt = " ".join(str(x.get(k) or "") for k in ("NEWSSUB", "HEADLINE", "MORE")).lower()
                sub = x.get("SUBCATNAME") or ""
                if not x.get("ATTACHMENTNAME"): continue
                if any(w in txt for w in BAD): continue
                matched = sub == "Earnings Call Transcript" or ("transcript" in txt and ("earnings" in txt or "conference call" in txt or "investor call" in txt))
                if matched: cur.append(x)
                elif "transcript" in txt: unm.append(x)
            days += 1
        except Exception as e:
            skipped.append(d.strftime("%Y-%m-%d")); p("fetch err", d.date(), repr(e)[:60])
    d += timedelta(days=1)
def slim(x): return {"code": str(x.get("SCRIP_CD")), "name": (x.get("SLONGNAME") or "")[:40], "day": (x.get("NEWS_DT") or "")[:10], "sub": x.get("SUBCATNAME"), "h": ((x.get("NEWSSUB") or "") + " | " + (x.get("HEADLINE") or ""))[:200], "att": x.get("ATTACHMENTNAME")}
cc = {(str(x.get("SCRIP_CD")), (x.get("NEWS_DT") or "")[:10]) for x in cur}
um = [slim(x) for x in unm if (str(x.get("SCRIP_CD")), (x.get("NEWS_DT") or "")[:10]) not in cc]
p("days scanned", days, "from", FROM, "to", TO, "| matched by current rule:", len(cc), "| transcript-mentioning rows NOT matched (distinct company-days):", len({(u["code"], u["day"]) for u in um}), "| fetch errors", len(skipped))
c = collections.Counter(re.sub(r"[^a-z ]", "", u["h"].lower())[:60] for u in um)
for k, v in c.most_common(25): p(" ", v, k)
os.makedirs("store/concall_coverage", exist_ok=True)
json.dump({"from": FROM, "to": TO, "days": days, "matched": len(cc), "unmatched": um, "errors": skipped}, open("store/concall_coverage/rule_probe.json", "w"), indent=0)
publish()

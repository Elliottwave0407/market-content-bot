"""Create/update cron-job.org jobs that start our GitHub workflows on time (6 Dec 2026).
Why: GitHub's own cron runs 4-6 h late or not at all on the free tier. cron-job.org calls the workflow_dispatch endpoint on time.
Auth header (GitHub token) is COPIED from the existing 'Results Poller watchdog' job on cron-job.org, never printed.
Env: CRONJOB_API_KEY (repo secret), DRY (1 = only print the plan, titles and times, no writes). Idempotent: matched by title."""
import os, sys, json, time, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
KEY = os.environ.get("CRONJOB_API_KEY", ""); DRY = (os.environ.get("DRY") or "1") == "1"
API = "https://api.cron-job.org"; H = {"Authorization": "Bearer " + KEY, "Content-Type": "application/json"}
REPO = "https://api.github.com/repos/Elliottwave0407/market-content-bot/actions/workflows/%s/dispatches"
D = '{"ref":"main"}'
PLAN = [  # title, workflow file, hour, minute (IST), weekdays (0=Sun..6=Sat, [-1]=every day), body
    ("Results refresh", "results-refresh.yml", 4, 13, [-1], D),
    ("Data integrity", "data-integrity.yml", 4, 7, [-1], D),
    ("BSE results refresh", "bse-results-hist.yml", 1, 47, [-1], '{"ref":"main","inputs":{"dry":"0","maxn":"0","refresh":"1","budget_min":"150"}}'),
    ("Universe coverage", "universe-coverage.yml", 5, 23, [-1], D),
    ("Concall daily", "concall-daily.yml", 0, 7, [-1], D),
    ("AR daily", "ar-daily.yml", 23, 13, [-1], D),
    ("Market cap snapshot", "mcap-snapshot.yml", 19, 43, [1, 2, 3, 4, 5], D),
    ("Symbols refresh", "symbols-refresh.yml", 2, 13, [1, 2, 3, 4, 5], D),
    ("Sector map weekly", "sector-map.yml", 3, 17, [6], '{"ref":"main","inputs":{"budget_min":"100"}}'),
    ("Firm clock", "firm-clock.yml", -1, [4, 14, 24, 34, 44, 54], [-1], D),      # 1 Jan 2027: starts every robot of ops/registry.json on time
]
# Jobs of the private repo: the header is copied from that repo's own job; the address is never printed.
PRIVATE = [("Desk watch day", "holdings-watch.yml", [9, 10, 11, 12, 13, 14, 15], [7, 37], [1, 2, 3, 4, 5], D),
           ("Desk watch edge", "holdings-watch.yml", [8, 16, 18, 20, 22], [22], [1, 2, 3, 4, 5], D),
           ("Desk watch weekend", "holdings-watch.yml", [10, 14, 18, 22], [22], [0, 6], D)]
def call(m, path, **kw):
    for i in range(3):
        r = requests.request(m, API + path, headers=H, timeout=30, **kw)
        if r.status_code == 429: time.sleep(5 + 5 * i); continue
        return r
    return r
if not KEY: p("ERROR no CRONJOB_API_KEY"); publish(); sys.exit(1)
r = call("GET", "/jobs")
if r.status_code != 200: p("ERROR list jobs", r.status_code, r.text[:200]); publish(); sys.exit(1)
jobs = r.json().get("jobs", []); by = {j["title"]: j for j in jobs}
p("existing jobs:", [j["title"] for j in jobs])
src = by.get("Results Poller watchdog")
if not src: p("ERROR no 'Results Poller watchdog' job to copy the header from"); publish(); sys.exit(1)
d = call("GET", f"/jobs/{src['jobId']}")
ext = (d.json().get("jobDetails") or {}).get("extendedData") or {}
hdrs = dict(ext.get("headers") or {})
if not any(k.lower() == "authorization" for k in hdrs): p("ERROR source job has no Authorization header"); publish(); sys.exit(1)
p("header names copied:", sorted(hdrs))                       # names only, never values
priv_url = priv_h = None
for j in jobs:
    if "/repos/Elliottwave0407/ipo-whatsapp-bot/actions/workflows/" in (j.get("url") or "") and j.get("enabled"):
        e2 = (call("GET", f"/jobs/{j['jobId']}").json().get("jobDetails") or {}).get("extendedData") or {}
        h2 = dict(e2.get("headers") or {})
        if any(k.lower() == "authorization" for k in h2): priv_h = h2; priv_url = j["url"].split("/workflows/")[0] + "/workflows/%s/dispatches"; break
        time.sleep(1.2)
p("private repo job to copy from:", "found" if priv_h else "NOT found")
L = lambda x: x if isinstance(x, list) else [x]
ALL = [(t, REPO % w, hdrs, hh, mm, wd, b) for t, w, hh, mm, wd, b in PLAN] + ([(t, priv_url % w, priv_h, hh, mm, wd, b) for t, w, hh, mm, wd, b in PRIVATE] if priv_h else [])
only = [x for x in (os.environ.get("ONLY") or "").split(",") if x]
for title, url, hdrs, hh, mm, wd, body in ALL:
    if only and not any(o.lower() in title.lower() for o in only): continue
    job = {"url": url, "enabled": True, "saveResponses": True, "title": title, "requestMethod": 1,
           "schedule": {"timezone": "Asia/Kolkata", "expiresAt": 0, "hours": L(hh), "minutes": L(mm), "mdays": [-1], "months": [-1], "wdays": wd},
           "extendedData": {"headers": hdrs, "body": body}}
    if title in by:
        act = "update"
        if not DRY: rr = call("PATCH", f"/jobs/{by[title]['jobId']}", data=json.dumps({"job": job}))
    else:
        act = "create"
        if not DRY: rr = call("PUT", "/jobs", data=json.dumps({"job": job}))
    p(act, title, f"hours {hh} minutes {mm} IST", "days", wd, "DRY" if DRY else f"-> HTTP {rr.status_code} {'' if rr.status_code == 200 else rr.text[:120]}")
    time.sleep(1.2)
publish()

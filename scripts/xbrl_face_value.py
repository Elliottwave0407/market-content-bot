"""Face value of the equity share for NSE companies the NSE equity lists do not give one for: read FaceValueOfEquityShareCapital from the newest integrated-filing XBRL of each.
Writes store/mcap/face_value_xbrl.json {isin: fv}. Resumable (skips known). Env: MAXN, BUDGET_MIN (40)."""
import os, sys, re, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from concurrent.futures import ThreadPoolExecutor
from ci_out import p, publish
OUT = "store/mcap/face_value_xbrl.json"
try: have = json.load(open(OUT))
except Exception: have = {}
fvl = json.load(open("store/mcap/face_value_dry.json")) if os.path.exists("store/mcap/face_value_dry.json") else (json.load(open("store/mcap/face_value.json")) if os.path.exists("store/mcap/face_value.json") else {})
led = json.load(open("store/coverage/ledger.json"))["rows"]; mc = json.load(open("store/mcap/mcap.json"))
need = {r["isin"] for r in led if r.get("sym") and not (mc.get(r["isin"]) or {}).get("m") and r["isin"] not in fvl and r["isin"] not in have}
F = {}
for l in open("store/results_if/filings.jsonl", encoding="utf-8"):
    try: r = json.loads(l)
    except Exception: continue
    if r.get("isin") in need and r.get("xbrl") and r["xbrl"] != "None":
        if r["isin"] not in F or (r.get("filed") or "") > (F[r["isin"]].get("filed") or ""): F[r["isin"]] = r
todo = list(F); MAXN = int(os.environ.get("MAXN") or "0"); todo = todo[:MAXN] if MAXN else todo
p("need", len(need), "with an xbrl link", len(F), "have", len(have))
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36", "Accept": "*/*", "Referer": "https://www.nseindia.com/"}
S = requests.Session(); S.get("https://www.nseindia.com/", headers=H, timeout=40)
def work(i):
    for a in range(3):
        try:
            r = S.get(F[i]["xbrl"], headers=H, timeout=60)
            if r.status_code != 200: time.sleep(2 * (a + 1)); continue
            m = re.findall(r"<(?:[\w\-]+:)FaceValueOfEquityShareCapital\s[^>]*>([\d.]+)<", r.text)
            return i, (float(m[0]) if m else None)
        except Exception: time.sleep(2)
    return i, None
t0 = time.time(); ok = 0
with ThreadPoolExecutor(4) as ex:
    for k in range(0, len(todo), 200):
        if (time.time() - t0) / 60 > float(os.environ.get("BUDGET_MIN") or "40"): break
        for i, v in ex.map(work, todo[k:k + 200]):
            if v: have[i] = v; ok += 1
        json.dump(have, open(OUT, "w"), separators=(",", ":")); p("progress", k + 200, "found", ok)
json.dump(have, open(OUT, "w"), separators=(",", ":")); p("end found", ok, "total", len(have), "values", sorted({v for v in have.values()})[:12]); publish()

"""Market cap for companies BSE's list does not cover (NSE-only SME and mainboard names): paid-up share capital (latest balance sheet) / face value (NSE equity lists) x latest close.
Writes store/mcap/face_value.json and store/mcap/mcap_derived.json {isin: {m: crore, shares, fv, price, px_date, cap_to}}.
Validation printed: for companies BSE also gives a market cap, how close the derived figure is. Nothing else is touched. Env: DRY (1 -> *_dry files)."""
import os, sys, io, csv, json, glob, gzip, statistics, datetime, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
DRY = (os.environ.get("DRY") or "1") == "1"; SUF = "_dry" if DRY else ""
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"}
fv = {}
for u in ("https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv", "https://nsearchives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv"):
    try:
        r = requests.get(u, headers=UA, timeout=60); p("list", u[-18:], r.status_code, len(r.content))
        if r.status_code == 200:
            rd = csv.DictReader(io.StringIO(r.text)); rd.fieldnames = [x.strip() for x in rd.fieldnames]
            for x in rd:
                try: fv[x["ISIN NUMBER"].strip()] = float(x["FACE VALUE"])
                except Exception: pass
    except Exception as e: p("list failed", u[-18:], repr(e)[:80])
if os.path.exists("store/mcap/face_value_xbrl.json"): fv.update({k: v for k, v in json.load(open("store/mcap/face_value_xbrl.json")).items() if k not in fv})
OKFV = {0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 100.0}      # real Indian face values only; anything else is a mis-tagged filing and is ignored
fv = {k: v for k, v in fv.items() if v in OKFV}
p("face values", len(fv))
if len(fv) > 1000: json.dump(fv, open("store/mcap/face_value%s.json" % SUF, "w"), separators=(",", ":"))
elif os.path.exists("store/mcap/face_value.json"): fv = json.load(open("store/mcap/face_value.json")); p("using stored face values", len(fv))
cap = {}
for fn in ("balance", "balance_pdf"):
    for l in open("store/%s/numbers.jsonl" % fn, encoding="utf-8"):
        try: r = json.loads(l)
        except Exception: continue
        n = r.get("n") or {}; sc = n.get("share_capital")
        if sc and r.get("isin"):
            try: d = datetime.datetime.strptime(r["to"].title()[:11], "%d-%b-%Y").date()
            except Exception: continue
            if r["isin"] not in cap or d > cap[r["isin"]][0]: cap[r["isin"]] = (d, sc)
px = {}
for f in sorted(glob.glob("store/prices/d/*.csv.gz"))[-12:]:
    for r in csv.reader(gzip.open(f, "rt")):
        if len(r) < 10: continue
        try: c = float(r[8])
        except ValueError: continue
        if c > 0 and (r[2] not in px or (r[0], r[1] == "N") >= (px[r[2]][0], px[r[2]][2])): px[r[2]] = (r[0], c, r[1] == "N")
mc = json.load(open("store/mcap/mcap.json")); out = {}
for i, (d, sc) in cap.items():
    if fv.get(i) in OKFV and i in px:
        sh = sc * 1e7 / fv[i]; out[i] = {"m": round(sh * px[i][1] / 1e7, 1), "shares": int(sh), "fv": fv[i], "price": px[i][1], "px_date": px[i][0], "cap_to": d.isoformat()}
p("derived", len(out), "of which BSE has no market cap", sum(1 for i in out if not (mc.get(i) or {}).get("m")))
rat = [out[i]["m"] / mc[i]["m"] for i in out if (mc.get(i) or {}).get("m")]
if rat:
    rat.sort(); p("validation vs BSE market cap: n", len(rat), "median ratio", round(statistics.median(rat), 3), "within 5%", round(sum(1 for x in rat if .95 <= x <= 1.05) / len(rat) * 100), "% | within 15%", round(sum(1 for x in rat if .85 <= x <= 1.15) / len(rat) * 100), "% | p10/p90", round(rat[len(rat) // 10], 2), round(rat[len(rat) * 9 // 10], 2))
json.dump(out, open("store/mcap/mcap_derived%s.json" % SUF, "w"), separators=(",", ":")); publish()

"""Results Board data (prototype, 5 Dec 2026). usage: python3 scripts/results_board_data.py OUT.json [TO=30-SEP-2026]
Every company that filed for the period in the NSE numbers store (results_if), compared with the same period a year earlier, same basis (consolidated preferred).
Arithmetic checks on each filing; a company whose filing fails a check is NOT shown (counted as held back).  Values in Rs crore."""
import sys, os, json, collections, datetime as dt
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store")
OUT = sys.argv[1]; TO = sys.argv[2] if len(sys.argv) > 2 else "30-SEP-2026"
PY = TO[:-4] + str(int(TO[-4:]) - 1)
mc = json.load(open(ROOT + "/mcap/mcap.json")); sm = json.load(open(ROOT + "/sector_map/sector_map.json"))
sect = {}
for k, v in sm.items():
    if v.get("isin") and v.get("nse_sector"): sect[v["isin"]] = v["nse_sector"]
def fd(s):
    try: return dt.datetime.strptime(s[:20], "%d-%b-%Y %H:%M:%S")
    except Exception: return dt.datetime(2000, 1, 1)
rows = collections.defaultdict(dict)       # isin -> (to,cons) -> latest filing
for l in open(ROOT + "/results_if/numbers.jsonl"):
    r = json.loads(l); n = r.get("n") or {}
    key = r.get("isin") or r["sym"]
    k = (r["to"], r["cons"], round((n.get("ctx_days") or 0) / 30))
    o = rows[key].get(k)
    if not o or fd(r["filed"]) >= fd(o["filed"]): rows[key][k] = r
def ok(n):
    inc, exp, pbt, tax, pat = (n.get(x) for x in ("inc", "exp", "pbt", "tax", "pat"))
    if None in (inc, exp, pbt, tax, pat): return False
    t = max(0.5, 0.02 * abs(inc))
    return abs(inc - exp - pbt) <= t and abs(pbt - tax - pat) <= t
def pc(a, b):
    if b is None or a is None or abs(b) < 0.05: return None
    return round((a - b) / abs(b) * 100, 1)
out = []; held = collections.Counter(); total = 0
for key, d in rows.items():
    cur = [(k, r) for k, r in d.items() if k[0] == TO]
    if not cur: continue
    total += 1
    cur.sort(key=lambda x: (x[0][1] != "Consolidated", -x[0][2]))     # consolidated first, then the longest context? keep quarter first
    q = sorted([c for c in cur if c[0][2] <= 3], key=lambda x: x[0][1] != "Consolidated")
    pick = (q or cur)[0]; k, r = pick; n = r["n"]
    py = [(kk, rr) for kk, rr in d.items() if kk[0] == PY and kk[1] == k[1] and abs(kk[2] - k[2]) <= 1]
    if not ok(n): held["fails arithmetic check"] += 1; continue
    p = py[0][1]["n"] if py and ok(py[0][1]["n"]) else None
    hist = sorted([(dt.datetime.strptime(kk[0].title(), "%d-%b-%Y"), rr["n"]["pat"], rr["n"].get("inc")) for kk, rr in d.items() if kk[1] == k[1] and abs(kk[2] - k[2]) <= 1 and rr["n"].get("pat") is not None], key=lambda x: x[0])[-6:]
    if p is None: held["no comparable year-ago filing"] += 1; continue
    ipc = pc(n["inc"], p["inc"]); ppc = pc(n["pat"], p["pat"])
    if n["pat"] > 0 and p["pat"] <= 0: state = "turn"
    elif n["pat"] <= 0 and p["pat"] > 0: state = "loss"
    elif n["pat"] <= 0 and p["pat"] <= 0: state = "lossup" if n["pat"] > p["pat"] else "loss"
    else: state = "up" if (ppc or 0) >= 15 else ("down" if (ppc or 0) <= -15 else "flat")
    isin = r.get("isin") or ""
    out.append({"i": isin, "s": r["sym"], "n": r["name"].replace(" Limited", "").replace(" Ltd", "").strip(), "g": "SME" if r["idx"] == "sme" else "Main",
                "sec": sect.get(isin, "Not yet mapped"), "mc": (mc.get(isin) or {}).get("m"), "b": "C" if k[1] == "Consolidated" else "S", "h": k[2] >= 5,
                "inc": n["inc"], "pat": n["pat"], "pinc": p["inc"], "ppat": p["pat"], "ipc": ipc, "ppc": ppc, "st": state,
                "exp": n["exp"], "pbt": n["pbt"], "tax": n["tax"], "pexp": p["exp"], "ppbt": p["pbt"], "ptax": p["tax"],
                "hist": [[x[0].strftime("%b %y"), x[1]] for x in hist], "f": (r.get("filed") or "")[:11], "u": r.get("xbrl") or ""})
json.dump({"to": TO, "total": total, "held": dict(held), "rows": out, "built": dt.datetime.utcnow().strftime("%d %b %Y %H:%M UTC")}, open(OUT, "w"), separators=(",", ":"))
c = collections.Counter(x["st"] for x in out); sg = collections.Counter(x["g"] for x in out)
print("filed", total, "shown", len(out), "held", dict(held), dict(c), dict(sg), "sectors mapped", sum(1 for x in out if x["sec"] != "Not yet mapped"))

"""Completeness ledger v2 (10 Dec 2026): per company and data type, the first stage of the chain that fails.
Chain: listed at the exchange -> fetched -> readable (numbers/facts held) -> SHOWN on the exported page.
Input: the exported page data dir (site_company_data.py output, <dir>/data/<ISIN>.json) and store/coverage/ledger.json (stages 1-3, built by completeness_ledger.py).
Statuses per type: shown | readable_not_shown (a pipeline bug: we hold it but the page does not show it) | shown_not_in_ledger (ledger disagrees with the page) | <reason code from the ledger> for everything upstream.
Writes store/coverage/ledger_v2.json and ledger_v2_summary.json; prints the summary. Usage: python3 scripts/ledger_v2.py EXPORT_DIR"""
import os, sys, json, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1] if len(sys.argv) > 1 else "site/company"
S = "store/coverage/"
led = json.load(open(S + "ledger.json"))["rows"]
def shown(d, k):
    if k == "results": return bool(d.get("q")) or bool(d.get("half"))
    if k == "balance": return bool(d.get("bal"))
    if k == "concall": return bool(d.get("calls"))      # transcript links on the page (the said-earlier block also draws on annual reports, so it does not count)
    if k == "ppt": return bool(d.get("ppt"))
    if k == "ar": return bool(d.get("ar")) or bool(d.get("seg"))
    return False
rows = []; summ = {k: collections.Counter() for k in ("results", "balance", "concall", "ppt", "ar")}; missing_page = 0; full = 0
for r in led:
    fp = os.path.join(D, "data", r["isin"] + ".json")
    if not os.path.exists(fp): missing_page += 1; continue
    pg = json.load(open(fp)); out = {}
    for k, (st, why) in r["d"].items():
        sh = shown(pg, k)
        if st == "ok" and sh: s = "shown"
        elif st == "ok": s = "readable_not_shown"
        elif sh: s = "shown_not_in_ledger"
        else: s = why.split(":")[0].split(" (")[0]
        out[k] = s; summ[k][s] += 1
    if all(v in ("shown", "shown_not_in_ledger") for v in out.values()): full += 1
    rows.append({"isin": r["isin"], "sym": r.get("sym"), "name": r["name"], "seg": r["seg"], "s": out})
tot = {"companies": len(rows), "no_page_data": missing_page, "all_five_shown": full, "by_type": {k: dict(v.most_common()) for k, v in summ.items()}}
json.dump({"rows": rows}, open(S + "ledger_v2.json", "w"), separators=(",", ":")); json.dump(tot, open(S + "ledger_v2_summary.json", "w"), indent=1)
bugs = sum(v.get("readable_not_shown", 0) for v in summ.values())
print("companies", len(rows), "| no page data", missing_page, "| all five shown", full, "| BUGS (held but not shown)", bugs)
for k, v in summ.items():
    print("\n" + k)
    for s, n in v.most_common(8): print("  ", n, s)

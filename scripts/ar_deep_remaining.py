"""How many annual reports the deep reader still has to read. usage: ar_deep_remaining.py [FY]  (default 2026: store/annual_report_deep; 2025 (the extra earlier year, 14 Dec): store/annual_report_deep_fy25, counted only for companies that have an FY2025 report in the merged list)."""
import json, os, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store") + "/"
FY = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
p = R + "annual_report_deep/_priority.json"
L = json.load(open(p)) if os.path.exists(p) else []
D = R + ("annual_report_deep/" if FY == 2026 else "annual_report_deep_fy25/")
have = set()      # 15 Dec: count only companies that have a report for this year in the merged list (two FY26 ids had none, so 'remaining' never reached 0 and the engine re-dispatched itself every 2 minutes)
if True:
    for l in open(R + "annual_reports/merged.jsonl"):
        try: r = json.loads(l)
        except Exception: continue
        if r.get("fy") == FY and r.get("isin") and r.get("url"): have.add(r["isin"])
def todo(i):
    if i not in have: return False
    fn = D + "%s_%d.json" % (i, FY)
    if not os.path.exists(fn): return True
    try:
        d = json.load(open(fn))
        if d.get("skip"): return d["skip"] == "no_text_or_unfetchable" or (d["skip"] == "not_downloaded" and int(d.get("tries") or 0) < 3)      # 1 Jan 2027: a skip is not 'read'
        if int(d.get("chunks") or 0) == 25 and int(d.get("chars") or 0) > 1000000 and int(d.get("tail_tries") or 0) < 2: return True      # cut off after part 25
        return (not d.get("skip")) and d.get("chunks_ok") is not None and int(d["chunks_ok"]) < 0.8 * int(d["chunks"]) and int(d.get("reread") or 0) < 2    # partial read counts as work left
    except Exception: return True
print(sum(1 for i in set(L) | have if todo(i)))

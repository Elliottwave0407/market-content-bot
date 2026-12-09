"""Read-only probe: which tag carries net profit in insurer (LI/GI) integrated-filing XBRL? Dumps the quarter-duration numeric tags (no dimensions) for four insurers."""
import os, sys, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from ci_out import p, publish
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36", "Accept": "*/*", "Referer": "https://www.nseindia.com/"}
S = requests.Session(); S.get("https://www.nseindia.com/", headers=H, timeout=40)
want = {"LICI", "ICICIGI", "SBILIFE", "NIACL"}
done = set()
rows = [json.loads(l) for l in open("store/results_if/filings.jsonl", encoding="utf-8") if l.strip()]
rows.sort(key=lambda r: r.get("filed") or "", reverse=True)
for r in rows:
    s = r.get("sym")
    if s in want and s not in done and r.get("xbrl") and r["xbrl"] != "None":
        done.add(s)
        t = S.get(r["xbrl"], headers=H, timeout=60).text
        ctx = {}
        for m in re.finditer(r"<(?:\w+:)?context\s+id=\"([^\"]+)\"(.*?)</(?:\w+:)?context>", t, re.S):
            if "Member" in m.group(2): continue
            a = re.search(r"startDate>([^<]+)<", m.group(2)); b = re.search(r"endDate>([^<]+)<", m.group(2))
            if a and b: ctx[m.group(1)] = (a.group(1), b.group(1))
        best = {}
        for m in re.finditer(r"<(?:[\w\-]+:)([A-Za-z0-9_]+)\s[^>]*contextRef=\"([^\"]+)\"[^>]*>([^<]*)<", t):
            v = m.group(3).strip()
            if m.group(2) in ctx and re.match(r"^-?[\d.]+$", v): best.setdefault(ctx[m.group(2)], []).append("%s=%s" % (m.group(1), v[:14]))
        k = sorted(best, key=lambda x: -len(best[x]))[:1]
        p(s, r.get("to"), r["xbrl"][-40:], "periods:", len(best))
        for kk in k: p(" ", kk, "; ".join(x for x in best[kk] if re.search(r"Profit|Tax|Surplus|Income|Premium|Expense|Revenue|Loss", x))[:1500])
publish("insurer tags")

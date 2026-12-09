"""Read-only probe: dump the balance-sheet tag names and values (period-end, non-dimensional) of a few filings whose balance sheet we could not read."""
import os, sys, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from ci_out import p, publish
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36", "Accept": "*/*", "Referer": "https://www.nseindia.com/"}
S = requests.Session(); S.get("https://www.nseindia.com/", headers=H, timeout=40)
want = [("INE0", "NONINDAS"), ("INE0", "NONINDAS"), ("BANK", "BANKING"), ("INDAS", "INDAS")]
F = []
for l in open("store/results_if/filings.jsonl", encoding="utf-8"):
    try: r = json.loads(l)
    except Exception: continue
    if r.get("xbrl") and r["xbrl"] != "None" and (r.get("to") or "").upper() == "30-SEP-2026": F.append(r)
nul = {json.loads(l)["isin"] for l in open("store/balance/numbers.jsonl") if '"n": null' in l}
seen = set()
for kind in ("NONINDAS", "NONINDAS", "BANKING"):
    for r in F:
        if r["isin"] in nul and kind in r["xbrl"] and r["isin"] not in seen:
            seen.add(r["isin"]); break
    else: continue
    resp = S.get(r["xbrl"], headers=H, timeout=60); t = resp.text
    ctx = {}
    for m in re.finditer(r"<(?:\w+:)?context\s+id=\"([^\"]+)\"(.*?)</(?:\w+:)?context>", t, re.S):
        if "Member" in m.group(2): continue
        i = re.search(r"instant>([^<]+)<", m.group(2))
        if i and i.group(1).startswith("2026-09-30"): ctx[m.group(1)] = 1
    vals = []
    for m in re.finditer(r"<(?:[\w\-]+:)([A-Za-z0-9_]+)\s[^>]*contextRef=\"([^\"]+)\"[^>]*>([^<]*)<", t):
        if m.group(2) in ctx and m.group(3).strip() and re.match(r"^-?[\d.]+$", m.group(3).strip()): vals.append("%s=%s" % (m.group(1), m.group(3).strip()[:14]))
    p(kind, r.get("name"), "| period-end numeric tags:", len(vals)); p(" ; ".join(vals)[:1800])
publish()

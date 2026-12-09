"""Read-only probe: why do 2,277 balance-sheet period rows have no numbers (store/balance n=null)? Re-fetches a sample of the XBRL files and classifies the reason. Prints counts; writes nothing."""
import os, sys, re, json, random, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from ci_out import p, publish
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36", "Accept": "*/*", "Referer": "https://www.nseindia.com/"}
S = requests.Session()
def warm():
    try: S.get("https://www.nseindia.com/", headers=H, timeout=40)
    except Exception: pass
warm()
nul = {(json.loads(l)["isin"], json.loads(l)["to"].upper()) for l in open("store/balance/numbers.jsonl") if '"n": null' in l}
okk = {(json.loads(l)["isin"], json.loads(l)["to"].upper()) for l in open("store/balance/numbers.jsonl") if '"n": null' not in l}
p("null periods", len(nul), "isins", len({k[0] for k in nul}), "isins with NO usable period", len({k[0] for k in nul} - {k[0] for k in okk}))
F = collections.defaultdict(list)
for l in open("store/results_if/filings.jsonl", encoding="utf-8"):
    try: r = json.loads(l)
    except Exception: continue
    if r.get("xbrl") and r["xbrl"] != "None": F[(r["isin"], (r.get("to") or "").upper())].append(r)
random.seed(7); samp = random.sample(sorted(nul), min(36, len(nul)))
c = collections.Counter(); ex = {}
for k in samp:
    rs = F.get(k) or []
    if not rs: c["no xbrl url in filings"] += 1; continue
    r = sorted(rs, key=lambda r: r.get("cons") != "Consolidated")[0]
    try: resp = S.get(r["xbrl"], headers=H, timeout=60)
    except Exception as e: c["fetch error"] += 1; continue
    if resp.status_code != 200: c["HTTP %d" % resp.status_code] += 1; ex.setdefault("HTTP %d" % resp.status_code, r["xbrl"]); continue
    t = resp.text; why = []
    if "Assets" not in t: why.append("no Assets tag")
    if not re.search(r"instant>", t): why.append("no instant contexts")
    if "explicitMember" in t and not re.search(r"<(?:\w+:)?context[^>]*>(?:(?!explicitMember).)*?instant>", t, re.S): why.append("all contexts dimensional")
    inst = sorted(set(re.findall(r"instant>([^<]+)<", t)))[:6]; tags = sorted(set(re.findall(r"<(?:[\w\-]+:)(Assets|Equity|EquityAttributableToOwnersOfParent|CurrentAssets|Liabilities|EquityAndLiabilities|NoncurrentAssets)\s[^>]*contextRef", t)))
    nd = len(re.findall(r"explicitMember", t)); to = k[1]
    key = "200: instants=%s has_to=%s tags=%s dims=%d" % (len(inst), any(x.startswith(to[7:11] + "-") and to[3:6].upper() in "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC" for x in inst), ",".join(tags), nd)
    c[key] += 1; ex.setdefault(key, (r["xbrl"].split("/")[-1], r.get("name"), r.get("cons"), len(t), to, inst))
    time.sleep(0.5)
for k, v in c.most_common(): p(v, k, "| e.g.", ex.get(k))
publish()

"""Standalone probe: Google News RSS per watchlist company -> store/ext_news/<ISIN>.json (headline, source, date, link). No scoring."""
import json, os, re, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
sys.path.insert(0, "scripts")
try:
    from ci_out import p, publish
except Exception:
    p = print; publish = lambda: None
UA = {"User-Agent": "Mozilla/5.0"}
W = json.load(open("store/watchlist.json")); DRY = os.environ.get("DRY", "1") == "1"
out = "store/ext_news" + ("_dry" if DRY else ""); os.makedirs(out, exist_ok=True)
tot = 0
for w in W:
    nm = re.sub(r"\b(limited|ltd|india|private)\b", "", w["name"] or "", flags=re.I).strip()
    q = '"%s" (results OR order OR concall OR interview OR capacity OR capex) when:365d' % nm
    url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(q) + "&hl=en-IN&gl=IN&ceid=IN:en"
    try:
        x = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()
        items = []
        for it in ET.fromstring(x).iter("item"):
            items.append({"t": it.findtext("title"), "d": it.findtext("pubDate"), "l": it.findtext("link"), "s": (it.find("source").text if it.find("source") is not None else "")})
        json.dump({"isin": w["isin"], "name": w["name"], "n": len(items), "items": items[:40]}, open(f"{out}/{w['isin']}.json", "w"))
        tot += len(items); p(w["name"], len(items), "|", (items[0]["s"] + ": " + items[0]["t"][:70]) if items else "none")
    except Exception as e:
        p(w["name"], "ERR", str(e)[:80])
    time.sleep(1.5)
p("total headlines", tot)
publish()

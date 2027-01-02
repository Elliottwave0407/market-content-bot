"""BSE's public announcement feed (every filing of the day, about a minute after it arrives), for the time BSE's data address refuses robots (since 2 Jan 2027). Free, open to everyone; we say who we are.
python3 scripts/bse_feed.py            adds what the feed holds to store/bse_feed/<day>.jsonl (day = when it was filed)
In code:  import bse_feed; bse_feed.items()   -> list of {code, name, att, at, text}      bse_feed.store(rows)"""
import requests, re, json, os, sys, time, html, datetime as dt
U = "https://www.bseindia.com/data/xml/announcements.xml"; OUT = "store/bse_feed"
S = requests.Session(); S.headers.update({"User-Agent": "FinGod-research/1.0 (personal research; github.com/Elliottwave0407)"})
def parse(t):
    o = []
    for x in re.findall(r"(?s)<item>(.*?)</item>", t):
        g = lambda k: html.unescape(html.unescape((re.search(rf"(?s)<{k}>(.*?)</{k}>", x) or [0, ""])[1])).strip()
        m = re.match(r"(?s)(.*?)\s*\((\d{6})\)\s*$", g("title")); a = re.search(r"([\w-]+\.\w{3,4})$", g("link"))
        try: at = dt.datetime.strptime(g("pubDate"), "%d-%b-%Y %H:%M:%S").isoformat()
        except ValueError: continue
        o.append(dict(code=g("scripcode") or (m[2] if m else ""), name=m[1] if m else g("title"), att=a[1] if a else "", at=at, text=re.sub(r"\s+", " ", g("description"))[:1500]))
    return o
def items(tries=5, wait=12):
    """The feed is empty for a few seconds now and then while BSE writes it: ask again."""
    for i in range(tries):
        try:
            r = S.get(U, timeout=30)
            if r.ok and (o := parse(r.content.decode("utf-8", "replace"))): return o
        except requests.RequestException: pass
        if i < tries - 1: time.sleep(wait)
    return []
def store(R):
    os.makedirs(OUT, exist_ok=True); D = {}; n = 0
    for r in R: D.setdefault(r["at"][:10], []).append(r)
    for d, rs in D.items():
        f = f"{OUT}/{d}.jsonl"; old = {(r["code"], r["att"], r["at"]) for r in map(json.loads, open(f))} if os.path.exists(f) else set(); new = [r for r in rs if (r["code"], r["att"], r["at"]) not in old]; n += len(new)
        if new: open(f, "a").writelines(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in sorted(new, key=lambda r: r["at"]))
    return n
if __name__ == "__main__":
    ist = lambda: dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30); d0 = ist().date(); ok = 0
    while True:      # started late in the evening: stay until midnight, because the feed starts empty again at 00:00
        R = items(); ok += bool(R); n = store(R); print(f"{ist():%H:%M:%S}", "feed", len(R), "filings", min((r["at"] for r in R), default="-"), "to", max((r["at"] for r in R), default="-"), "new", n, flush=True)
        if ist().date() != d0 or ist().strftime("%H:%M") < "23:40": break
        time.sleep(20)
    sys.exit(0 if ok else 1)

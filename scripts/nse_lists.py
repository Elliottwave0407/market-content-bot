"""NSE's own lists of listed companies, with a saved copy to fall back on (2 Jan 2027: from about 04:00 to after 06:00 NSE answered an error page for the SME list; the coverage robot stopped and the nightly results fetch would have skipped every SME).
text("equities" | "sme") -> csv text. universe_coverage.py saves every good answer in store/coverage/nse_lists/."""
import os, time, datetime, requests
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store", "coverage", "nse_lists")
U = {"equities": ["https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv", "https://archives.nseindia.com/content/equities/EQUITY_L.csv"],
     "sme": ["https://nsearchives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv", "https://archives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv"]}
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"}
FROM = {}      # kind -> "nse" or "saved copy of <date>"
def good(t): return len(t) > 5000 and t.lstrip("\ufeff \r\n").upper().startswith("SYMBOL")
def text(kind, S=None, say=print):
    for a in range(2):
        for u in U[kind]:
            try:
                r = (S or requests).get(u, headers=H, timeout=45)
                if r.status_code == 200 and good(r.text): FROM[kind] = "nse"; return r.text
                say(f"{kind} list: {u.split('/')[2]} answered {r.status_code}, {len(r.content)} bytes, not a list")
            except Exception as e: say(f"{kind} list: {u.split('/')[2]} {type(e).__name__}")
        time.sleep(4)
    try:
        f = os.path.join(D, kind + ".csv"); t = open(f, encoding="utf-8").read(); day = open(f + ".date").read().strip()
        age = (datetime.date.today() - datetime.date.fromisoformat(day)).days
        if good(t) and age <= 30: FROM[kind] = "saved copy of " + day; say(f"{kind} list: using the saved copy of {day}"); return t
    except Exception as e: say(f"{kind} list: no saved copy ({type(e).__name__})")
    return ""
def save(kind, t):
    os.makedirs(D, exist_ok=True); open(os.path.join(D, kind + ".csv"), "w", encoding="utf-8").write(t); open(os.path.join(D, kind + ".csv.date"), "w").write(datetime.date.today().isoformat())

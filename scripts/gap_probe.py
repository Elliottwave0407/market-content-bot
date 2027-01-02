"""Looks at raw filings and pages before a reader is written: pledge fields, and links to the result data files. Prints only, stores nothing."""
import requests, re, time, html, sys
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36", "Referer": "https://www.nseindia.com/"}
B = requests.Session(); B.headers.update({"User-Agent": "FinGod-research/1.0 (personal research; github.com/Elliottwave0407)"})
def page(u):
    for i in range(6):
        r = B.get(u, timeout=45); time.sleep(.8)
        if r.ok: return r.text
        B.close()
    return ""
for code, q in ((505537, 131), (505537, 110), (532406, 118), (531996, 131)):
    t = page(f"https://beta.bseindia.com/corporates/shpSecurities.aspx?scripcd={code}&qtrid={q}.00&Flag=New"); i = t.find("Category of shareholder"); print("##", code, q, len(t)); print(re.sub(r"\s+", " ", re.sub(r' (?:style|class|align|valign|bgcolor|width)="[^"]*"', "", t[max(0, i - 300):i + 9000])))

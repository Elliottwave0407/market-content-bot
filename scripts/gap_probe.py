"""Looks at raw filings and pages before a reader is written: pledge fields, and links to the result data files. Prints only, stores nothing."""
import requests, re, time, html, sys
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36", "Referer": "https://www.nseindia.com/"}
B = requests.Session(); B.headers.update({"User-Agent": "FinGod-research/1.0 (personal research; github.com/Elliottwave0407)"})
for u in ("SHP_135416_92770_12042019073909_WEB.xml", "SHP_176833_821058_17042023124007_WEB.xml", "SHP_197500_1416144_16042025054720_WEB.xml", "SHP_1697002_20072026045753_WEB.xml"):
    z = requests.get("https://nsearchives.nseindia.com/corporate/xbrl/" + u, headers=H, timeout=60).text; print("##", u, len(z))
    T = {}
    for t, c, v in re.findall(r'<[\w-]+:(\w*(?:Pledg|Encumb|NonDisposal|LockedIn)\w*)\b[^>]*contextRef="([^"]+)"[^>]*>([^<]*)<', z): T.setdefault(t, []).append((c, v[:20]))
    for t, l in T.items(): print("  ", t, len(l), [x for x in l if re.search(r"romoterGroup|ShareholdingPattern|MainI|OneI", x[0])][:4] or l[:2])
def page(u):
    for i in range(6):
        r = B.get(u, timeout=45); time.sleep(.8)
        if r.ok: return r.text
        B.close()
    return ""
for code, q in ((532641, 131), (505537, 131), (505537, 110), (532406, 118)):
    t = page(f"https://beta.bseindia.com/corporates/shpSecurities.aspx?scripcd={code}&qtrid={q}.00&Flag=New"); tr = re.findall(r"(?s)<tr[^>]*>((?:(?!<tr\b).)*?)</tr>", t); print("## bse", code, q, len(t))
    for r in tr:
        c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)]
        if re.search(r"Category|Promoter|Pledg|Locked|Total|No\.", " ".join(c)) and len(c) < 40: print("  ", c)
for u in ("https://beta.bseindia.com/corporates/Comp_Resultsnew.aspx?scripcode=532641", "https://beta.bseindia.com/corporates/Comp_Results.aspx?Code=506597", "https://beta.bseindia.com/corporates/Results.aspx?Code=506597&Company=x&qtr=129.00&RType=D", "https://beta.bseindia.com/corporates/Results.aspx?Code=506597&Company=x&qtr=131.00"):
    t = page(u); print("##", u[30:], len(t), re.findall(r'(?i)(?:href|src|onclick)="([^"]*(?:xbrl|FourOne|SchedIII|cash|\.xml)[^"]*)"', t)[:8], [x for x in re.findall(r'href="([^"]+)"', t) if "Result" in x or "qtr" in x][:6], re.findall(r"(?i)cash ?flow", t)[:3])

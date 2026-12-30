import requests,re,json
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
S=requests.Session();S.headers.update(UA)
r=S.get("https://api.bseindia.com/BseIndiaAPI/api/CategoryTurnover/w",headers={"Referer":"https://www.bseindia.com/","Origin":"https://www.bseindia.com"},timeout=60);print("BSECAT",r.text[:1500])
u="https://www.fpi.nsdl.co.in/web/Reports/Archive.aspx";t=S.get(u,timeout=60).text
print("FORM",re.findall(r'<(?:input|select)[^>]*name="([^"]+)"[^>]*>',t)[:40]);print("ACTION",re.findall(r'<form[^>]*>',t)[:2])
hid={n:(re.search(rf'id="{n}" value="([^"]*)"',t) or [None,""])[1] for n in("__VIEWSTATE","__VIEWSTATEGENERATOR","__EVENTVALIDATION")}
inp=re.findall(r'<input[^>]*>',t)
for i in inp:
    if "VIEWSTATE" not in i and "VALIDATION" not in i:print("  INPUT",i[:220])
def strip(h):return re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",h))
names=[re.search(r'name="([^"]+)"',i) for i in inp];names=[n[1] for n in names if n]
dat=next((n for n in names if re.search("txt|date",n,re.I) and "hdn" not in n.lower()),None);btn=next((i for i in inp if re.search('type="submit"|btn',i,re.I)),None)
print("DATE FIELD",dat,"BUTTON",btn and btn[:160])
for d in("15-Mar-2021","02-Jan-2018"):
    p={**hid};
    for n in names:
        if n.startswith("__"):continue
        p[n]=d if re.search("txt|date|hdn",n,re.I) else ""
    if btn:
        n=re.search(r'name="([^"]+)"',btn);v=re.search(r'value="([^"]*)"',btn);p[n[1]]=v[1] if v else "Submit"
    q=S.post(u,data=p,timeout=60);x=strip(q.text);i=x.find("Equity");print("ARCHIVE",d,q.status_code,len(q.text),x[max(0,i-300):i+900])
m=strip(S.get("https://www.fpi.nsdl.co.in/web/Reports/Monthly.aspx",timeout=60).text);i=m.find("Equity");print("MONTHLY",len(m),m[i-400:i+700])
for path in("https://www.nseindia.com/api/historicalOR/fiidiiTrade?from=01-03-2021&to=31-03-2021","https://www.nseindia.com/api/historical/fiidii?from=01-03-2021&to=31-03-2021"):
    try:S.get("https://www.nseindia.com/reports/fii-dii",timeout=30);r=S.get(path,headers={"Referer":"https://www.nseindia.com/reports/fii-dii"},timeout=30);print("NSEH",r.status_code,r.text[:200])
    except Exception as e:print("NSEH",str(e)[:80])
for s in("https://www.moneycontrol.com/stocks/marketstats/fii_dii_activity/data.html?month=202103","https://trendlyne.com/macro-data/fii-dii/month/2021-03-01/snapshot-month/","https://webapi.niftytrader.in/webapi/Resource/fii-dii-activity-data?request_type=combined&year_month=2021-03","https://munafasutra.com/nse/FIIDII/"):
    try:r=S.get(s,timeout=40);x=strip(r.text);print("OTHER",s[:60],r.status_code,len(r.text),x[:300])
    except Exception as e:print("OTHER",s[:50],str(e)[:80])

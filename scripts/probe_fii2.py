import requests,re
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"text/html,*/*"}
S=requests.Session();S.headers.update(UA);u="https://www.fpi.nsdl.co.in/web/Reports/Archive.aspx";t=S.get(u,timeout=60).text
for m in re.finditer(r"__doPostBack\([^)]*\)",t):print("POSTBACK",t[max(0,m.start()-160):m.end()+40].replace("\n"," ")[:320])
for m in re.finditer(r"hdnDate|hdnFlag|HdnValexceldata",t):print("USE",re.sub(r"\s+"," ",t[max(0,m.start()-140):m.end()+160]))
for m in re.finditer(r"<(?:button|a)[^>]*(?:btn|submit|onclick)[^>]*>",t):print("BTN",m.group(0)[:240])
hid={n:(re.search(rf'id="{n}" value="([^"]*)"',t) or [None,""])[1] for n in("__VIEWSTATE","__VIEWSTATEGENERATOR","__EVENTVALIDATION")}
strip=lambda h:re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",h))
T=sorted({m for m in re.findall(r"__doPostBack\((?:&#39;|')([^'&]+)",t)}|{"btnSubmit1","btnSubmit","hdnDate"});print("TARGETS",T)
for tg in T:
    for d in("15-Mar-2021","15/03/2021"):
        q=S.post(u,data={**hid,"__EVENTTARGET":tg,"__EVENTARGUMENT":"","hdnDate":d,"txtDate":d,"HdnValexceldata":"","hdnFlag":""},headers={"Referer":u},timeout=60);x=strip(q.text);i=x.find("Reporting Date");print("TRY",tg,d,q.status_code,len(q.text),x[i:i+420] if i>0 else "-")
r=S.get("https://munafasutra.com/nse/FIIDII/",timeout=40);x=strip(r.text);i=x.find("FII");print("MUNA",x[i:i+900]);print("MUNALINKS",re.findall(r'href="([^"]*FIIDII[^"]*)"',r.text)[:12])
for s in("https://www.nseindia.com/api/historicalOR/fiidiiTradeReact?from=01-03-2021&to=31-03-2021","https://nsearchives.nseindia.com/content/fo/fii_stats_15-Mar-2021.xls","https://www.sebi.gov.in/sebiweb/other/OtherAction.do?doFpiInvestment=yes"):
    try:r=S.get(s,timeout=40,headers={"Referer":"https://www.nseindia.com/"});print("X",s[:90],r.status_code,r.headers.get("content-type"),len(r.content))
    except Exception as e:print("X",s[:60],str(e)[:60])

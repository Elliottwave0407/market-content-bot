"""What exists for free since 2018: transcripts and decks per year, FII/DII history, SME half-year results."""
import requests, re, json, time, datetime as dt, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*","Accept-Language":"en-US,en;q=0.9"}
from bse import BSE
with BSE(download_folder="/tmp") as b:
    g=b.session.get;b.session.get=lambda *a,**k:g(*a,**{**k,"timeout":60})
    def cnt(a,z,**k):
        try:
            j=b.announcements(page_no=1,from_date=dt.datetime.combine(a,dt.time()),to_date=dt.datetime.combine(z,dt.time()),**k);t=j.get("Table") or [];return (((j.get("Table1") or [{}])[0].get("ROWCNT")) or 0),[(r.get("NEWSSUB") or "")[:90] for r in t[:2]]
        except Exception as e:return -1,[str(e)[:80]]
    for y in range(2018,2025):
        for sub in("Earnings Call Transcript","Investor Presentation","Analyst / Investor Meet"):
            tot=0;s=[]
            for m in(2,5,8,11):
                a=dt.date(y,m,1);n=0
                for k in range(0,28,7):
                    c,e=cnt(a+dt.timedelta(days=k),a+dt.timedelta(days=k+6),category="Company Update",subcategory=sub);n+=max(c,0);s=s or e
                tot+=n
            print("BSE",y,sub,"four result months:",tot,s[:1],flush=True)
S=requests.Session();S.headers.update(UA)
R="https://www.nseindia.com/companies-listing/corporate-filings-announcements"
for _ in range(2):S.get(R,timeout=40)
def nse(path,**p):
    for a in range(3):
        try:
            r=S.get("https://www.nseindia.com/api/"+path,params=p,headers={"Referer":R},timeout=60)
            if r.status_code==200:return r.json()
        except Exception as e:pass
        time.sleep(3);S.get(R,timeout=40)
    return None
for y in(2018,2019,2020,2021,2022,2023):
    for a,z in((f"10-02-{y}",f"14-02-{y}"),(f"10-08-{y}",f"14-08-{y}")):
        j=nse("corporate-announcements",index="equities",from_date=a,to_date=z) or [];tx=[(x.get("desc") or "")+" | "+(x.get("attchmntText") or "") for x in j]
        print("NSE",a,z,"all",len(j),"transcript",sum("transcript" in t.lower() for t in tx),"presentation",sum("presentation" in t.lower() for t in tx),"with pdf",sum((x.get("attchmntFile") or "").lower().endswith((".pdf",".zip")) for x in j),flush=True)
# FII/DII
def show(n,u,**k):
    try:
        r=S.get(u,timeout=60,**k);print("FII",n,r.status_code,r.headers.get("content-type","")[:40],len(r.content),re.sub(r"\s+"," ",r.text[:260]) if "text" in r.headers.get("content-type","") or "json" in r.headers.get("content-type","") or "csv" in u else "",flush=True)
    except Exception as e:print("FII",n,"ERR",str(e)[:120],flush=True)
show("nse latest","https://www.nseindia.com/api/fiidiiTradeReact",headers={"Referer":"https://www.nseindia.com/reports/fii-dii"})
for d in("02012018","15032021","16082024"):show("nse participant oi "+d,f"https://nsearchives.nseindia.com/content/nsccl/fao_participant_oi_{d}.csv");show("nse participant vol "+d,f"https://nsearchives.nseindia.com/content/nsccl/fao_participant_vol_{d}.csv")
show("nsdl latest","https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx");show("nsdl archive","https://www.fpi.nsdl.co.in/web/Reports/Archive.aspx");show("nsdl yearwise","https://www.fpi.nsdl.co.in/web/Reports/Yearwise.aspx?RptType=6");show("nsdl monthly","https://www.fpi.nsdl.co.in/web/Reports/Monthly.aspx")
show("cdsl","https://www.cdslindia.com/Publications/ForeignPortInvestor.html")
bh={"Referer":"https://www.bseindia.com/","Origin":"https://www.bseindia.com"}
show("bse category","https://api.bseindia.com/BseIndiaAPI/api/CategoryTurnover/w",headers=bh)
for u in("https://api.bseindia.com/BseIndiaAPI/api/CatTurnover/w?fromdt=20210301&todt=20210331","https://api.bseindia.com/BseIndiaAPI/api/CategorywiseTurnover/w?fdate=01/03/2021&tdate=31/03/2021"):show("bse "+u[40:70],u,headers=bh)
show("bse page","https://www.bseindia.com/markets/equity/EQReports/categorywise_turnover.aspx",headers=bh)
# SME half-year
for sym in("PRIZOR","ANONDITA","KKJEWELS","BIKEWO"):
    for per in("Half-Yearly","Quarterly","Annual","Others"):
        j=nse("corporates-financial-results",index="sme",symbol=sym,period=per);j=j if isinstance(j,list) else (j or {}).get("data",[]) if isinstance(j,dict) else []
        print("SME",sym,per,len(j),[(x.get("toDate"),(x.get("xbrl") or "")[-40:]) for x in j[:6]],flush=True)

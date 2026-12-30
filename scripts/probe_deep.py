import sys,re,requests,json
sys.argv=["x","0/8"]
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"application/json, text/plain, */*","Referer":"https://www.nseindia.com/companies-listing/corporate-filings-financial-results"}
S=requests.Session();S.get(H["Referer"],headers={**H,"Accept":"text/html"},timeout=40)
for sym in("20MICRONS","ABB","ACE"):
    j=S.get(f"https://www.nseindia.com/api/corporates-financial-results?index=equities&symbol={sym}&period=Quarterly",headers=H,timeout=60).json();j=j if isinstance(j,list) else j.get("data",[])
    print(sym,len(j),sorted({x.get("toDate","")[-4:] for x in j}))
    n=0
    for x in j:
        if x.get("toDate","")[-4:] in("2018","2019","2020","2021"):
            u=x.get("xbrl") or "";r=S.get(u,headers=H,timeout=60) if u.startswith("http") else None;t=r.text if r is not None else ""
            c=re.findall(r"<(?:\w+:)?context\s+id=\"([^\"]+)\"(.*?)</(?:\w+:)?context>",t,re.S)[:2]
            print("  ",x.get("toDate"),x.get("consolidated"),u[-60:],r.status_code if r is not None else None,len(t),t[:80].replace("\n"," "),"| ctx",[(a,re.sub(r"\s+"," ",b)[:230]) for a,b in c]);i=t.find("Revenue");print("     ",re.sub(r"\s+"," ",t[max(0,i-80):i+260]));n+=1
            if n>=3:break
    print("   keys",list(j[0]) if j else None)

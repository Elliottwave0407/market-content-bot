"""What does a shareholding filing hold? Prints the fields of the NSE list and, for an old and a new filing, the share of each holder group."""
import requests,re,json,collections
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36","Accept":"*/*","Accept-Language":"en-US,en;q=0.9","Referer":"https://www.nseindia.com/companies-listing/corporate-filings-shareholding-pattern"}
S=requests.Session();S.get(H["Referer"],headers={**H,"Accept":"text/html"},timeout=40)
for q in ("index=equities&symbol=JKCEMENT","index=equities&from_date=01-10-2026&to_date=25-10-2026","index=equities&from_date=01-07-2018&to_date=25-07-2018","index=sme&from_date=01-10-2026&to_date=25-10-2026"):
    r=S.get("https://www.nseindia.com/api/corporate-share-holdings-master?"+q,headers=H,timeout=60);print(q,r.status_code,len(r.content))
    try:j=r.json();j=j if isinstance(j,list) else j.get("data") or []
    except Exception as e:print("no json",type(e).__name__);continue
    print("rows",len(j),"with xbrl",sum(str(x.get("xbrl")).endswith(".xml") for x in j));
    if not j:continue
    print(json.dumps(j[0])[:900])
    for x in (j[0],j[-1]):
        u=str(x.get("xbrl"))
        if not u.endswith(".xml"):print("no file",u[:120],{k:v for k,v in x.items() if "att" in k.lower() or "file" in k.lower()});continue
        t=S.get(u,headers=H,timeout=60);z=t.text;print(x.get("symbol"),x.get("date"),t.status_code,len(z))
        m=re.findall(r'<([\w-]+:ShareholdingAsAPercentage[\w]*)[^>]*contextRef="([^"]+)"[^>]*>([^<]+)<',z);print(len(m),[(b[:60],c) for a,b,c in m[:60]])

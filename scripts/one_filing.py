"""Prints the text of one company's newest public exchange filings (public information only). Env: CODE, MATCH (regex), DAYS."""
import os,sys,re,datetime as dt,requests,io
sys.path.insert(0,'scripts')
from ci_out import p,publish
from bse import BSE
import pypdf
c=os.environ['CODE'];rx=re.compile(os.environ.get('MATCH') or '.',re.I);n=dt.datetime.utcnow()+dt.timedelta(hours=5.5)
import time
def ann(b):
    for k in range(5):
        try:return b.announcements(page_no=1,from_date=n-dt.timedelta(days=int(os.environ.get('DAYS') or 3)),to_date=n,scripcode=c).get('Table') or []
        except Exception as e:p('retry',type(e).__name__);time.sleep(6)
    return []
with BSE(download_folder='/tmp') as b:
    for r in ann(b):
        t=(r.get('NEWSSUB') or '')+' '+(r.get('HEADLINE') or '')
        if not rx.search(t) or not r.get('ATTACHMENTNAME'):continue
        p('##',r.get('NEWS_DT'),t[:160])
        for k in('AttachLive','AttachHis'):
            q=requests.get(f"https://www.bseindia.com/xml-data/corpfiling/{k}/{r['ATTACHMENTNAME']}",headers={'User-Agent':'Mozilla/5.0','Referer':'https://www.bseindia.com/'},timeout=60)
            if q.status_code==200 and q.content[:4]==b'%PDF':
                x='\n'.join((g.extract_text() or '') for g in pypdf.PdfReader(io.BytesIO(q.content)).pages[:6]);p(k,len(q.content),'bytes');p(re.sub(r'[ \t]+',' ',x)[:5000]);break
publish()

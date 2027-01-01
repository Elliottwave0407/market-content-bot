"""The firm's clock (1 Jan 2027). GitHub's own timetable starts jobs 5 to 8 hours late or not at all, so every robot is started from here.
Runs about every 10 minutes (an outside clock starts it). Reads ops/registry.json, looks at the last runs, starts what is due, tries a failed job once more,
checks that the job really refreshed its file, and writes store/ops/status.json. Prints job names only. Env: GH_TOKEN, GITHUB_REPOSITORY, DRY=1 to only look."""
import json,os,re,subprocess,sys,datetime as dt
IST=dt.timezone(dt.timedelta(hours=5,minutes=30));UTC=dt.timezone.utc;now=dt.datetime.now(IST);R=os.environ['GITHUB_REPOSITORY'];DRY=os.environ.get('DRY','0')=='1'
def gh(*a):
    for k in range(3):
        r=subprocess.run(['gh','api',*a],capture_output=True,text=True)
        if r.returncode==0:return r.stdout
    raise RuntimeError('gh '+a[0][:60]+' '+r.stderr[:120])
REG=json.load(open('ops/registry.json'))['robots'];SF='store/ops/status.json'
try:old=json.load(open(SF))
except Exception:old={}
T=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(IST)
runs={}
def load(wf):
    if wf not in runs:
        j=json.loads(gh(f'repos/{R}/actions/workflows/{wf}.yml/runs?per_page=12','-q','[.workflow_runs[]|{s:.status,c:.conclusion,t:.created_at}]'))
        runs[wf]=[dict(s=x['s'],c=x['c'],t=T(x['t'])) for x in j]
    return runs[wf]
def last_slot(r):
    best=None
    for back in range(0,8):
        d=(now-dt.timedelta(days=back)).date()
        if d.weekday() not in r['days']:continue
        for h in (r['season_at'] if r.get('season_at') and season(r) else r['at']):
            s=dt.datetime.combine(d,dt.time(*map(int,h.split(':'))),IST)
            if s<=now and (best is None or s>best):best=s
        if best:break
    return best
def season(r):
    m=now.strftime('%m-%d');return any(a<=m<=b for a,b in r.get('pause') or [])
def paused(r):      # nothing stops in the results season if it has a season timetable ("season_at"): it only moves to the quiet hours
    return bool(r.get('paused')) or now.date().isoformat()<r.get('starts','') or (season(r) and not r.get('season_at'))
out={};started=[];err=[];chk=now.minute<15 or not old
def start(r):
    inp={k:re.sub(r'\{today-(\d+)\}',lambda m:(now.date()-dt.timedelta(days=int(m[1]))).isoformat(),v) for k,v in (r.get('inputs') or {}).items()}
    a=['-X','POST',f"repos/{R}/actions/workflows/{r['wf']}.yml/dispatches",'-f','ref=main']
    for k,v in inp.items():a+=['-f',f'inputs[{k}]={v}']
    if not DRY:gh(*a)
    started.append(r['wf'])
for r in sorted(REG,key=lambda r:-r.get('critical',0)):
    key=r['wf']+('@'+r['at'][0] if r.get('at') else '');o=dict(name=r['name'],dept=r['dept'],state='ok');prev=(old.get('robots') or {}).get(key) or {}
    try:
        L=load(r['wf']);ok=[x for x in L if x['c']=='success'];busy=any(x['s'] in('in_progress','queued','waiting','requested') for x in L)
        o['last_ok']=ok[0]['t'].isoformat()[:16] if ok else prev.get('last_ok')
        if paused(r):o['state']='paused'
        elif r['wf']=='results-poll':
            if not any(x['s']=='in_progress' for x in L):
                n=json.loads(gh(f'repos/{R}/actions/workflows/results-poll.yml/runs?status=in_progress&per_page=3','-q','.total_count'));o['state']='ok' if n else 'down'
                wait=[x for x in L if x['s'] in('queued','pending','waiting','requested')]
                if not n and not wait and r.get('inputs'):start(r);o['why']='no live reader was running: started one'      # its concurrency group lets only one run at a time
                elif not n and wait:o['state']='ok';o['why']='next run is starting'
        elif r.get('watch_only'):pass
        else:
            if r.get('every_min'):
                s=now-dt.timedelta(minutes=r['every_min']);since=[x for x in L if x['t']>=s];due=not since;tries=0
                bad=[x['c'] for x in L[:3]]==['failure']*3
                if bad:o['state']='down';o['why']='failed three times in a row'
            else:
                s=last_slot(r);since=[x for x in L if x['t']>=s-dt.timedelta(minutes=25)];tries=sum(x['c'] in('failure','timed_out','startup_failure') for x in since);good=any(x['c']=='success' for x in since)
                due=not good and not busy and tries<2 and sum(x['c']=='cancelled' for x in since)<3
                if due and since and not tries and not any(x['c']=='cancelled' for x in since):due=False
                if tries and not good:o['state']='down' if tries>=2 else 'retry';o['why']=f'failed {tries} time(s) since {s:%d %b %H:%M}'
                o['slot']=s.isoformat()[:16]
            if due and not busy:
                dep=r.get('after')
                if dep and any(x['s'] in('in_progress','queued') for x in load(dep)):o['why']='waits for '+dep
                elif len(started)<5:start(r);o['started']=now.isoformat()[:16]
                else:o['why']='next round'
        if r.get('proof') and not paused(r):
            if chk or 'fresh' not in prev:
                c=json.loads(gh(f"repos/{R}/commits?path={r['proof']}&per_page=1",'-q','[.[]|.commit.committer.date]'));o['fresh']=T(c[0]).isoformat()[:16] if c else None
            else:o['fresh']=prev['fresh']
            if not o['fresh'] or (now-dt.datetime.fromisoformat(o['fresh']).replace(tzinfo=IST)).total_seconds()/3600>r['proof_h']:
                o['state']='stale' if o['state']=='ok' else o['state'];o['why']=(o.get('why','')+' its data file is older than allowed').strip()
    except Exception as e:err.append(key+' '+str(e)[:90]);o=prev or o
    out[key]=o
cnt={};[cnt.__setitem__(v['state'],cnt.get(v['state'],0)+1) for v in out.values()]
S=dict(at=now.isoformat()[:16],counts=cnt,started=started,errors=err,robots=out);bad=[k for k,v in out.items() if v['state'] in('down','stale')]
print(now.strftime('%d %b %H:%M IST'),'robots',len(out),cnt,'started',started,'errors',err);[print(' ',out[k]['state'],k,out[k].get('why','')) for k in bad]
same=lambda d:{k:v.get('state') for k,v in (d.get('robots') or {}).items()};stale=not old or (now.replace(tzinfo=None)-dt.datetime.fromisoformat(old['at'])).total_seconds()>3300
def record():
    """one line a day in store/ops/uptime.jsonl: clock runs, planned runs, planned runs that succeeded"""
    UF='store/ops/uptime.jsonl';y=now.date()-dt.timedelta(days=1);have=open(UF).read() if os.path.exists(UF) else ''
    if f'"{y}"' in have or now.hour<1:return
    a=dt.datetime.combine(y,dt.time(),IST);b=a+dt.timedelta(days=1);z=lambda t:t.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ');plan=good=0;miss=[]
    cl=int(json.loads(gh(f'repos/{R}/actions/workflows/firm-clock.yml/runs?created={z(a)}..{z(b)}&per_page=1','-q','.total_count')))
    for r in REG:
        if r.get('watch_only') or paused(r):continue
        ok=[x['t'] for x in load(r['wf']) if x['c']=='success' and x['t']>=a]
        if r.get('at'):
            if y.weekday() not in r['days']:continue
            for h in r['at']:
                s0=dt.datetime.combine(y,dt.time(*map(int,h.split(':'))),IST);plan+=1;hit=any(s0-dt.timedelta(minutes=25)<=t for t in ok);good+=hit
                if not hit:miss.append(r['wf']+'@'+h)
        else:plan+=1;hit=bool(ok);good+=hit;miss+=[] if hit else [r['wf']]
    os.makedirs('store/ops',exist_ok=True)
    with open(UF,'a') as f:f.write(json.dumps(dict(day=str(y),clock_runs=cl,clock_expected=144,planned=plan,done=good,missed=miss))+'\n')
    print('uptime',y,'clock',cl,'of 144, planned',plan,'done',good,'missed',miss)
if DRY:print('DRY: nothing started');json.dump(S,open('/tmp/status.json','w'),indent=1);sys.exit()
try:record()
except Exception as e:print('uptime record skipped',str(e)[:100])
if same(S)!=same(old) or stale or [x for x in started if x!='watchdog']:
    os.makedirs('store/ops',exist_ok=True);json.dump(S,open(SF,'w'),indent=1,ensure_ascii=False)

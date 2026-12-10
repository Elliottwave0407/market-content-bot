import json,sys,os,re
D=json.load(open('/tmp/vid/data.json'))
S=json.load(open('/home/claude/market-content-bot/store/voice_probe/netweb_script.json'))
LN={s['id']:s['lines'] for s in S['scenes']}
tm_path='/tmp/vid/v/timing.json'
if os.path.exists(tm_path): TM=json.load(open(tm_path))
else:
    TM={}
    for sid,ls in LN.items():
        t=0.6;st=[];
        for l in ls: st.append(round(t,2)); t+=len(l.split())*0.42+0.5
        TM[sid]={'starts':st,'dur':round(t+1,2)}
h=open('/tmp/vid/v/page.tpl.html').read()
rep={'__TM__':json.dumps(TM),'__LN__':json.dumps(LN,ensure_ascii=False),'__LIB__':open('/tmp/vid/v/lib.js').read(),'__SCENES__':open('/tmp/vid/v/scenes.js').read().replace('__DATA__',json.dumps(D)),'__ENGINE__':open('/tmp/vid/v/engine.js').read()}
for k,v in rep.items(): h=h.replace(k,v)
open('/tmp/vid/v/page.html','w').write(h)
json.dump(TM,open('/tmp/vid/v/tm_used.json','w'))
print({k:v['dur'] for k,v in TM.items()})

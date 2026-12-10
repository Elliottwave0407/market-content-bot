import json,sys
from playwright.sync_api import sync_playwright
TM=json.load(open('/tmp/vid/v/tm_used.json'))
names=sys.argv[1:] or list(TM)
with sync_playwright() as p:
    b=p.chromium.launch();pg=b.new_page(viewport={'width':1080,'height':1920});
    errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m:errs.append(m.text) if m.type=='error' else None)
    pg.goto('file:///tmp/vid/v/page.html')
    for n in names:
        nm,_,t=n.partition('@');t=float(t) if t else TM[nm]['dur']-0.3
        pg.evaluate(f"draw('{nm}',{t})");pg.screenshot(path=f'/tmp/vid/v/s_{nm}.png')
    print(errs[:5]);b.close()

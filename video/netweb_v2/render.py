import json,sys,os,subprocess
from multiprocessing import Pool
from playwright.sync_api import sync_playwright
TM=json.load(open('/tmp/vid/v/tm_used.json'));FPS=24
os.makedirs('/tmp/vid/v/sc',exist_ok=True)
def work(names):
    with sync_playwright() as p:
        b=p.chromium.launch();pg=b.new_page(viewport={'width':1080,'height':1920});pg.goto('file:///tmp/vid/v/page.html')
        for n in names:
            dur=TM[n]['dur'];tmp=f'/tmp/vid/v/sc/{n}.tmp.mp4'
            ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-framerate',str(FPS),'-i','-','-vf',f'fade=t=in:st=0:d=0.3,fade=t=out:st={dur-0.3}:d=0.3,format=yuv420p','-c:v','libx264','-crf','19','-preset','veryfast','-pix_fmt','yuv420p',tmp],stdin=subprocess.PIPE)
            for i in range(int(dur*FPS)):
                pg.evaluate(f"draw('{n}',{i/FPS})");ff.stdin.write(pg.screenshot(type='jpeg',quality=90))
            ff.stdin.close();ff.wait()
            os.rename(tmp,f'/tmp/vid/v/sc/{n}.mp4');print('done',n,flush=True)
        b.close()
if __name__=='__main__':
    order=sys.argv[1:] or list(TM);a=[n for i,n in enumerate(order) if i%2==0];b_=[n for i,n in enumerate(order) if i%2==1]
    with Pool(2) as pl: pl.map(work,[a,b_])

let cur=null,els=[];
const ez=p=>1-Math.pow(1-p,3);
function build(name){
  UID=0;const art=document.getElementById('art');
  art.innerHTML=SC[name]();cur=name;
  els=[...art.querySelectorAll('[data-s],[data-blink],[data-spin],[data-flow]')].map(e=>{
    const o={e,s:e.dataset.s!==undefined?+e.dataset.s:null,o:+(e.dataset.o||0),d:+(e.dataset.d||.6)};
    if(e.dataset.line!==undefined){o.len=e.getTotalLength();e.style.strokeDasharray=o.len;}
    if(e.dataset.flow){o.path=art.querySelector('#'+e.dataset.flow);o.plen=o.path.getTotalLength();}
    if(e.dataset.grow!==undefined){e.style.transformBox='fill-box';e.style.transformOrigin='50% 100%';}
    if(e.dataset.growX!==undefined){e.style.transformBox='fill-box';e.style.transformOrigin='0% 50%';}
    if(e.classList.contains('a')){e.style.transformBox='fill-box';e.style.transformOrigin='50% 50%';}
    return o});
  const hd=document.getElementById('hd');
  document.getElementById('ttl').textContent=TITLES[name]||'';
  document.getElementById('tag').style.display=name==='title'||name==='end'?'none':'block';
  document.getElementById('ft').style.display=name==='title'?'none':'block';
}
function draw(name,t){
  if(cur!==name)build(name);
  const tm=TM[name];
  for(const o of els){const e=o.e,ds=e.dataset;
    if(o.s!==null){const t0=(tm.starts[o.s]||0)+o.o;const p=Math.max(0,Math.min(1,(t-t0)/o.d)),k=ez(p);
      if(ds.dot!==undefined){e.setAttribute('opacity',k);continue}
      if(ds.line!==undefined){e.setAttribute('opacity',p>0?1:0);e.style.strokeDashoffset=o.len*(1-k);continue}
      if(ds.count!==undefined){e.setAttribute('opacity',p>0?1:0);e.textContent=(+ds.count*k).toLocaleString('en-IN',{maximumFractionDigits:+ds.dec||0,minimumFractionDigits:+ds.dec||0});continue}
      if(ds.dash!==undefined){e.setAttribute('opacity',p>0?1:0);e.setAttribute('stroke-dashoffset',+ds.dfull+(+ds.dash-+ds.dfull)*k);continue}
      if(ds.grow!==undefined){e.setAttribute('opacity',p>0?1:0);e.style.transform=`scale(1,${k})`;continue}
      if(ds.growX!==undefined){e.setAttribute('opacity',p>0?1:0);e.style.transform=`scale(${k},1)`;continue}
      if(ds.flow){e.setAttribute('opacity',p>0?1:0);const f=((t*(+ds.sp)+(+ds.ph))%1+1)%1;const pt=o.path.getPointAtLength(f*o.plen);e.setAttribute('cx',pt.x);e.setAttribute('cy',pt.y);continue}
      if(e.classList.contains('a')){const sc=+ds.sc;const q=1-k;e.setAttribute('opacity',k);e.style.transform=`translate(${(+ds.dx)*q}px,${(+ds.dy)*q}px) scale(${1+(sc-1)*q})`;
        if(e.tagName==='path'&&e.dataset.d!==undefined&&!e.dataset.dx){e.style.transform=''}
        continue}
      e.setAttribute('opacity',k);
    }
    if(ds.blink!==undefined&&o.s===null){e.setAttribute('opacity',.45+.55*Math.abs(Math.sin(t*3+(+ds.blink))))}
    if(ds.spin!==undefined){e.setAttribute('transform',`rotate(${t*(+ds.spin)} ${ds.cx} ${ds.cy})`)}
  }
  // blink also for s-less handled; for elements with both, skip
  const li=(()=>{let k=-1;for(let i=0;i<tm.starts.length;i++)if(t>=tm.starts[i])k=i;return k})();
  const cap=document.getElementById('cap');
  if(li>=0){const q=Math.min(1,(t-tm.starts[li])/.25);cap.style.opacity=q;cap.style.transform=`translateY(${(1-q)*12}px)`;if(cap.dataset.i!=name+li){cap.textContent=LN[name][li];const L=LN[name][li].length;cap.style.fontSize=(L>150?36:L>110?40:44)+'px';cap.dataset.i=name+li}}else cap.style.opacity=0;
  document.getElementById('bar').style.width=(100*Math.min(1,t/tm.dur))+'%';
}

const D=__DATA__;
const SC={};
const TITLES={why:'AI ko chahiye computing power',inside:'Ek AI server ke andar',products:'Business ke 4 hisse',order:'Order kaise chalta hai',who:'Customers kaun hain',llm:'Ek bada order',numbers:'Numbers ek nazar mein',watch:'Nazar rakhne wali baat',end:''};
SC.title=()=>{let tr='';const ang=[-160,-125,-90,-55,-20,20,55,90,125,160];
 const pts=[[540,560,60,200],[540,560,60,920],[540,560,1020,420],[540,560,1020,700],[540,560,420,60],[540,560,700,60]];
 let s='';
 const paths=['M540 560 H80','M540 560 H1000','M540 560 V150','M540 560 V1000','M540 560 L150 250 H80','M540 560 L930 250 H1000','M540 560 L150 880 H80','M540 560 L930 880 H1000'];
 paths.forEach((d,i)=>{s+=flow(d,2,.18+.03*i,i%2?C.cy:C.tl,0,.2+i*.12)});
 s+=A(0,0,`<circle cx="540" cy="560" r="230" fill="${C.cy}" opacity=".07"/><circle cx="540" cy="560" r="170" fill="${C.cy}" opacity=".08"/>${chip(540,560,250,'AI',C.cy,92)}`,{sc:.8,dy:0,d:.9});
 s+=A(0,.5,T(540,980,'Netweb Technologies',76,C.tx,800,'middle')+T(540,1050,'India Limited',44,C.sub,500,'middle'),{d:.8});
 s+=A(1,0,`${R(120,1120,840,84,42,C.pan,C.ln)}${T(540,1175,'AI servers  ·  Supercomputers  ·  Private cloud',31,C.cy,600,'middle')}`,{d:.7});
 s+=T(540,1290,'COMPANY EXPLAINER',24,C.sub,600,'middle','letter-spacing="6"');
 return `<g transform="translate(0,-130)">${s}</g>`};
SC.why=()=>{let s='';
 const ins=[[docIcon,70,150,'Documents'],[imgIcon,50,420,'Images'],[vidIcon,50,650,'Videos']];
 ins.forEach((v,i)=>{s+=A(0,.2+i*.5,v[0](v[1],v[2],1.25)+T(v[1]+(i?80:62),v[2]+(i?150:200),v[3],26,C.sub,500,'middle'))});
 s+=A(0,1.8,T(150,90,'DATA',28,C.cy,700,'middle','letter-spacing="3"'));
 [[240,210],[210,470],[210,700]].forEach((p,i)=>{s+=flow(`M${p[0]+i*0} ${p[1]} C 330 ${p[1]}, 330 520, 440 520`,2,.22,C.cy,1,i*.2)});
 s+=A(1,0,rack(440,200,250,620,5,2)+T(565,880,'GPU server',32,C.tx,700,'middle'),{d:.8,dy:40});
 s+=A(1,1,`<rect x="430" y="418" width="270" height="130" rx="16" fill="none" stroke="${C.am}" stroke-width="5" data-blink="1"/>${R(470,585,170,56,28,C.bg,C.am,3)}${T(555,624,'GPU chips',26,C.am,800,'middle')}`,{dy:0});
 [[180,250],[450,200]];
 [[300],[520],[740]].forEach((p,i)=>{s+=flow(`M690 520 C 770 520, 770 ${p[0]}, 840 ${p[0]}`,2,.2,C.tl,1,.5+i*.2)});
 s+=A(1,1.2,bubble(840,160,200,130,C.tl)+T(940,205,'Sawaal →',24,C.sub,500,'middle')+T(940,245,'Jawab',30,C.tl,700,'middle')+T(940,345,'Chatbot',24,C.sub,500,'middle'));
 s+=A(1,1.5,R(840,430,200,170,16,C.pan2,C.tl,3)+[0,1,2,3,4].map(i=>`<rect x="${866+i*30}" y="${560-[30,55,45,85,110][i]}" width="20" height="${[30,55,45,85,110][i]}" rx="3" fill="${C.tl}"/>`).join('')+T(940,640,'Predictions',24,C.sub,500,'middle'));
 s+=A(1,1.8,imgIcon(840,700,1.5)+`<rect x="905" y="730" width="60" height="50" fill="none" stroke="${C.am}" stroke-width="3"/>`+T(940,900,'Image samajhna',24,C.sub,500,'middle'));
 s+=A(2,0,R(300,950,480,86,43,C.bg,C.am,4)+T(540,1005,'Ye servers  NETWEB  banati hai',30,C.am,800,'middle'),{sc:.9,dy:0});
 return s};
SC.inside=()=>{let s='';
 s+=R(60,110,960,660,22,'#0b2a22','#2a7a5c',3);
 s+=`<rect x="60" y="110" width="960" height="660" rx="22" fill="none" stroke="${C.cy}" stroke-opacity=".15" stroke-width="10"/>`;
 let pcb='';for(let i=0;i<10;i++)pcb+=`<path d="M90 ${150+i*60} H${240+i*30} L${280+i*30} ${180+i*60}" stroke="#1d6e52" stroke-width="2" fill="none"/>`;
 s+=pcb;
 // fans (decor)
 [210,430,650].forEach(y=>{s+=`<g transform="translate(165,${y})"><circle r="46" fill="#0b1729" stroke="#394a63" stroke-width="3"/><g data-spin="260" data-cx="0" data-cy="0">${[0,60,120,180,240,300].map(a=>`<ellipse cx="0" cy="-22" rx="9" ry="20" fill="#5c6f8d" transform="rotate(${a})"/>`).join('')}</g><circle r="8" fill="#9db3d6"/></g>`});
 // CPUs + dimms
 const cpu=(y)=>A(0,.2,chip(360,y,120,'CPU',C.am,26)+[0,1,2,3].map(i=>`<rect x="${470+i*24}" y="${y-72}" width="16" height="144" rx="3" fill="#2563a8" stroke="${C.cy}"/><rect x="${470+i*24}" y="${y+66}" width="16" height="6" fill="${C.am}"/>`).join(''),{dy:0,sc:.9});
 // order: cpu s0, gpus s1, memory s2, storage s2
 s+=A(0,0,`<circle cx="238" cy="150" r="1" fill="none"/>`);
 s+=A(0,.2,chip(360,300,120,'CPU',C.am,26)+chip(360,580,120,'CPU',C.am,26),{dy:0,sc:.85});
 s+=A(0,.3,`<rect x="290" y="230" width="140" height="140" rx="20" fill="none" stroke="${C.am}" stroke-width="4" data-blink="1"/><rect x="290" y="510" width="140" height="140" rx="20" fill="none" stroke="${C.am}" stroke-width="4" data-blink="1"/>`,{dy:0});
 s+=A(0,.5,badge(360,200,1)+badge(360,480,1),{dy:0});
 [0,1,2,3].forEach(i=>{s+=A(1,.15*i,gpuCard(620,150+i*150,370,118,true),{dx:60,dy:0})});
 s+=A(1,.7,badge(1000,200,2),{dy:0});
 [300,580].forEach((y,k)=>{s+=A(2,.1*k,[0,1,2,3].map(i=>`<rect x="${470+i*24}" y="${y-72}" width="16" height="144" rx="3" fill="#2563a8" stroke="${C.tl}" stroke-width="2"/><rect x="${470+i*24}" y="${y+66}" width="16" height="6" fill="${C.am}"/>`).join('')+`<rect x="462" y="${y-84}" width="104" height="168" rx="8" fill="none" stroke="${C.tl}" stroke-width="4" data-blink="${k+1}"/>`,{dy:0})});
 s+=A(2,.4,badge(514,215,3),{dy:0});
 s+=A(2,.6,[0,1,2,3,4,5].map(i=>R(80,170+i*92,50,70,8,C.pan2,C.tl,2)+`<circle cx="118" cy="${205+i*92}" r="4" fill="${C.tl}" data-blink="${i+1}"/>`).join('')+`<rect x="70" y="160" width="70" height="560" rx="12" fill="none" stroke="${C.tl}" stroke-width="3" opacity=".8"/>`,{dx:-30,dy:0});
 s+=A(2,.8,badge(105,150,4),{dy:0});
 // legend
 const leg=[[1,'Processors','Intel / AMD',C.am,0],[2,'GPUs','NVIDIA / AMD',C.am,1],[3,'Memory','data ka kaam-kaaj',C.tl,2],[4,'Storage','data rakhne ki jagah',C.tl,2]];
 leg.forEach((l,i)=>{const x=60+(i%2)*500,y=830+Math.floor(i/2)*92;s+=A(l[4],.8,`${R(x,y,470,76,16,C.pan,C.ln,2)}<circle cx="${x+40}" cy="${y+38}" r="22" fill="${l[3]}"/>${T(x+40,y+47,l[0],26,C.bg,800,'middle')}${T(x+80,y+34,l[1],28,C.tx,700)}${T(x+80,y+62,l[2],21,C.sub,500)}`,{dx:i%2?30:-30,dy:0})});
 s+=A(3,0,`${R(120,1030,840,100,50,C.bg,C.am,4)}${T(540,1074,'NETWEB:  design  →  jodna  →  test',31,C.am,800,'middle')}${T(540,1108,'ek taiyaar system, customer ke liye',24,C.sub,500,'middle')}`,{sc:.92,dy:0});
 return s};
function badge(x,y,n){return `<circle cx="${x}" cy="${y}" r="22" fill="${C.bg}" stroke="${C.am}" stroke-width="4"/>${T(x,y+9,n,26,C.am,800,'middle')}`}
SC.products=()=>{let s='';
 const cards=[{x:50,y:30,t:'AI systems',v:948,o:'GPU wale servers',k:1},{x:550,y:30,t:'Supercomputers (HPC)',v:531,o:'Kai servers ek cluster mein',k:2},{x:50,y:560,t:'Private cloud',v:517,o:'Customer ke data centre mein cloud',k:3},{x:550,y:560,t:'Storage · Servers · Software',v:116,o:'33  +  32  +  51  Cr',k:4}];
 const ill=[
  ()=>rack(-60,-90,120,180,4,1)+gpuCard(75,-70,110,60,true)+`<path d="M60 -40 H75" stroke="${C.am}" stroke-width="3"/>`,
  ()=>{let m='';for(let r=0;r<2;r++)for(let c=0;c<3;c++)m+=rack(-140+c*100,-100+r*100,60,84,3,-1);m+=`<path d="M-110 -58 H-10 M-10 -58 H90 M-110 42 H90 M-110 -58 V42 M-10 -58 V42 M90 -58 V42" stroke="${C.am}" stroke-width="3" stroke-dasharray="6 6" opacity=".8"/>`;return m},
  ()=>cloud(0,-50,.7)+[-110,0,110].map(x=>server(x-50,40,100,36,C.tl)).join('')+[-110,0,110].map(x=>`<path d="M${x} 40 V0" stroke="${C.cy}" stroke-width="3" stroke-dasharray="5 5"/>`).join(''),
  ()=>disks(-110,-60,.8)+`<g transform="translate(20,-40)">${server(0,0,110,40)}${server(0,52,110,40)}</g>`+T(165,-30,'</>',50,C.am,800,'middle')
 ];
 cards.forEach((c,i)=>{s+=A(c.k,0,`${R(c.x,c.y,480,490,22,C.pan,C.ln,2)}${T(c.x+30,c.y+52,c.t,30,C.tx,700)}<g transform="translate(${c.x+240},${c.y+190})">${ill[i]()}</g>${T(c.x+30,c.y+372,'₹'+c.v+' Cr',60,C.am,800)}<rect x="${c.x+30}" y="${c.y+392}" width="420" height="12" rx="6" fill="#0b1729"/><rect x="${c.x+30}" y="${c.y+392}" width="${420*c.v/948}" height="12" rx="6" fill="${C.am}" data-grow-x="1"/>${T(c.x+30,c.y+440,'FY2026 revenue',22,C.sub,500)}${T(c.x+30,c.y+470,c.o,22,C.cy,600)}`,{sc:.94,dy:30})});
 return s};
SC.order=()=>{let s='';
 const steps=[
  ['Customer ki zaroorat','AI computing · supercomputer',()=>person(-50,10,1.1)+bubble(0,-70,110,70,C.cy).replace(/translate/,'translate')+chip(55,-32,34,'',C.cy)],
  ['Design','R&D: Gurugram · Hyderabad',()=>`<rect x="-90" y="-70" width="180" height="140" rx="8" fill="#0d2d5a" stroke="${C.bl}" stroke-width="3"/>`+[-40,0,40].map(x=>`<path d="M${x} -70 V70" stroke="${C.bl}" stroke-opacity=".4"/>`).join('')+[-30,10,50].map(y=>`<path d="M-90 ${y} H90" stroke="${C.bl}" stroke-opacity=".4"/>`).join('')+`<rect x="-34" y="-32" width="68" height="64" rx="6" fill="none" stroke="${C.cy}" stroke-width="3"/><path d="M-90 82 H90 M-90 76 V88 M90 76 V88" stroke="${C.am}" stroke-width="3"/>`],
  ['Build & test','Faridabad, Haryana · SMT lines',()=>factory(0,5,1.1)+`<path d="M-100 76 H100" stroke="${C.am}" stroke-width="5"/>`+flow('M-100 66 H100',2,.25,C.am,3,0)],
  ['Install','Customer ka data centre',()=>rack(-110,-80,80,150,4,-1)+rack(0,-80,80,150,4,-1)+cloud(90,-70,.35)],
  ['Software & support','Cloud services · maintenance',()=>headset(-55,5,1.1)+gear(60,5,30,C.sub,30)+gear(95,-30,16,C.am,-45)]
 ];
 s+=A(0,0,T(540,60,'Order se delivery tak',40,C.tx,700,'middle'));
 s+=line('M130 150 V1050',C.ln,6,1,0,0.01).replace('opacity="0"','opacity=".5"');
 steps.forEach((st,i)=>{const y=190+i*205;
  if(i<4)s+=line(`M130 ${y+60} V${y+205}`,C.cy,6,i+1,.5,.9);
  s+=A(i+1,0,`<circle cx="130" cy="${y}" r="34" fill="${C.bg}" stroke="${C.cy}" stroke-width="5"/>${T(130,y+13,i+1,36,C.cy,800,'middle')}${R(220,y-80,300,160,18,C.pan,C.ln,2)}<g transform="translate(370,${y})">${st[2]()}</g>${T(550,y-6,st[0],36,C.tx,700)}${T(550,y+36,st[1],24,C.sub,500)}`,{dx:40,dy:0})});
 return s};
SC.who=()=>{let s='';
 const cells=[[govt,'Sarkaar',C.am],[flask,'Research institutes',C.bl],[shield,'Defence',C.rd],[bankI,'Financial services',C.tl],[uni,'Universities',C.cy],[factory,'PSUs',C.am]];
 cells.forEach((c,i)=>{const x=60+(i%3)*330,y=40+Math.floor(i/3)*290;
  s+=A(0,.1*i,R(x,y,300,260,22,C.pan,C.ln,2),{dy:0});
  s+=A(1,.18*i,c[0](x+150,y+110,1.15,c[2])+T(x+150,y+222,c[1],27,C.tx,600,'middle'),{sc:.8,dy:0})});
 s+=A(2,0,`${T(60,680,'FY2026 revenue — customer ke hisaab se',27,C.sub,500)}<rect x="60" y="705" width="960" height="78" rx="14" fill="#0b1729"/><rect x="60" y="705" width="${960*.428}" height="78" rx="14" fill="${C.am}" data-grow-x="1"/><rect x="${60+960*.428}" y="705" width="${960*.572}" height="78" rx="14" fill="${C.tl}" data-grow-x="1" data-gx0="${60+960*.428}"/>${T(80,757,'Government 42.8%',32,C.bg,800)}${T(1000,757,'Non-government 57.2%',32,C.bg,800,'end')}`,{dy:0});
 s+=A(3,0,`${T(60,880,'Geography',27,C.sub,500)}<rect x="60" y="905" width="960" height="78" rx="14" fill="#0b1729"/><rect x="60" y="905" width="${960*.986}" height="78" rx="14" fill="${C.cy}"/><circle cx="108" cy="944" r="14" fill="${C.bg}"/><path d="M108 930 a10 10 0 0 1 10 10 c0 10 -10 22 -10 22 s-10 -12 -10 -22 a10 10 0 0 1 10 -10z" fill="${C.am}"/>${T(140,957,'India 98.6%',32,C.bg,800)}${T(1020,1020,'International 1.4%',24,C.sub,500,'end')}`,{dy:0});
 return s};
SC.llm=()=>{let s='';const cols=40,rows=25;
 for(let r=0;r<rows;r++)for(let c=0;c<cols;c++){const i=r*cols+c;s+=`<rect x="${60+c*24}" y="${70+r*24}" width="16" height="16" rx="3" fill="${C.tl}" data-dot="${i}" data-s="0" data-o="${.3+i/1000*3.2}" data-d=".3" opacity="0"/>`}
 s+=A(0,2.4,R(190,350,700,130,20,C.bg,C.tl,4)+T(540,415,'1 dot = 5 GPUs',32,C.tx,700,'middle')+T(540,458,'kul 5,000 se zyada GPUs',28,C.tl,700,'middle'),{sc:.9,dy:0});
 // network
 const L=[[4,0],[5,1],[5,2],[4,3]];
 let nd=[],ed='',nn='';
 const xs=[110,240,370,500];
 L.forEach((l,li)=>{const n=l[0];for(let k=0;k<n;k++){nd.push([xs[li],840+(k-(n-1)/2)*70,li])}});
 nd.forEach(a=>nd.forEach(b=>{if(b[2]==a[2]+1)ed+=`<path d="M${a[0]} ${a[1]} L${b[0]} ${b[1]}" stroke="${C.cy}" stroke-opacity=".28" stroke-width="2"/>`}));
 nd.forEach((a,i)=>nn+=`<circle cx="${a[0]}" cy="${a[1]}" r="16" fill="${C.pan2}" stroke="${C.cy}" stroke-width="3"/><circle cx="${a[0]}" cy="${a[1]}" r="7" fill="${C.cy}" data-blink="${i%5+1}"/>`);
 s+=A(0,3,`<path d="M540 500 V620" stroke="${C.tl}" stroke-width="5"/><path d="M520 600 L540 630 L560 600" fill="none" stroke="${C.tl}" stroke-width="5"/>`,{dy:-20});
 s+=A(0,3.2,`<path d="M0 0" />${ed}${nn}${T(305,1040,'India ka foundational',26,C.tx,700,'middle')}${T(305,1072,'AI model (LLM)',26,C.tx,700,'middle')}<rect x="165" y="1086" width="80" height="6" fill="#FF9933"/><rect x="245" y="1086" width="80" height="6" fill="#fff"/><rect x="325" y="1086" width="80" height="6" fill="#138808"/>`,{dy:0});
 s+=A(1,0,`${R(620,700,400,330,22,C.pan,C.am,3)}${cloud(820,800,.9)}${govt(820,820,.55,C.am)}${T(820,935,'Sarkaar ka',27,C.tx,700,'middle')}${T(820,970,'on-premises AI cloud',27,C.tx,700,'middle')}${T(820,1005,'(order mila)',23,C.sub,500,'middle')}`,{dx:40,dy:0});
 return s};
SC.numbers=()=>{let s='';
 const q=D.q.slice(-8),mx=Math.max(...q.map(x=>x.rev));
 s+=A(0,0,T(60,50,'Quarterly revenue, ₹ crore',28,C.sub,500));
 q.forEach((x,i)=>{const h=x.rev/mx*380,bx=70+i*120,last=i==7;
  s+=`<rect x="${bx}" y="${480-h}" width="84" height="${h}" rx="8" fill="${last?C.am:C.bl}" data-grow="1" data-s="1" data-o="${i*.12}" data-d=".7" opacity="0"/>`;
  s+=A(1,i*.12+.5,T(bx+42,500,x.q.replace('-',' '),19,C.sub,500,'middle'),{dy:0});
  if(!last)s+=A(1,i*.12+.5,T(bx+42,470-h,Math.round(x.rev).toLocaleString('en-IN'),22,C.sub,600,'middle'),{dy:0})});
 s+=`<text x="${70+7*120+42}" y="${480-q[7].rev/mx*380-18}" font-size="34" font-weight="800" fill="${C.am}" text-anchor="middle" data-count="${q[7].rev}" data-dec="0" data-s="1" data-o="1" data-d="1.2" opacity="0">0</text>`;
 s+=A(1,1.2,T(900,120,'4× se zyada',30,C.tl,800,'end')+T(900,154,'vs saal pehle',23,C.sub,500,'end'),{dy:0});
 // donut
 const r=120,cf=2*Math.PI*r;
 s+=A(2,0,`<circle cx="260" cy="760" r="${r}" fill="none" stroke="#0b1729" stroke-width="42"/>`,{dy:0});
 s+=`<circle cx="260" cy="760" r="${r}" fill="none" stroke="${C.am}" stroke-width="42" stroke-dasharray="${cf}" stroke-dashoffset="${cf}" transform="rotate(-90 260 760)" data-dash="${cf*(1-.584)}" data-dfull="${cf}" data-s="2" data-o=".2" data-d="1.4" opacity="0"/>`;
 s+=A(2,.8,T(260,775,'58.4%',46,C.tx,800,'middle')+T(260,945,'AI systems — quarter revenue ka hissa',24,C.sub,500,'middle'),{dy:0});
 s+=A(3,0,`${R(520,600,500,170,20,C.pan,C.ln,2)}${T(550,660,'Order book (30 Sep 2026)',26,C.sub,500)}${T(550,730,'₹2,629 Cr',58,C.tl,800)}${R(520,800,500,170,20,C.pan,C.ln,2)}${T(550,860,'Pipeline (management ke mutabik)',26,C.sub,500)}${T(550,930,'₹11,152 Cr',58,C.cy,800)}`,{dx:40,dy:0});
 return s};
SC.watch=()=>{let s='';
 // warehouse
 s+=A(0,0,`<path d="M60 220 L300 90 L540 220 Z" fill="${C.pan2}" stroke="${C.ln}" stroke-width="4"/><rect x="60" y="220" width="480" height="320" fill="${C.pan}" stroke="${C.ln}" stroke-width="4"/>`+T(300,170,'GODOWN',26,C.sub,700,'middle','letter-spacing="4"'),{dy:0});
 let bx='';for(let i=0;i<24;i++){const c=i%6,r=Math.floor(i/6);const first=i<10;bx+=`<rect x="${86+c*74}" y="${250+r*70}" width="62" height="56" rx="6" fill="${first?C.am:'#e0a233'}" stroke="#7a5412" stroke-width="3" ${first?'':`data-s="1" data-o="${.6+(i-10)*.12}" data-d=".35" opacity="0"`}/><path d="M${86+c*74} ${268+r*70} H${148+c*74}" stroke="#7a5412" stroke-width="3" ${first?'':`data-s="1" data-o="${.6+(i-10)*.12}" data-d=".35" opacity="0"`}/>`}
 s+=A(0,.3,bx.split('/><').join('/><'),{dy:0}).replace(/<g class="a"[^>]*>/,'<g>');
 s+=A(1,.2,T(300,590,'Inventory (stock)',27,C.sub,500,'middle')+T(300,650,'₹805 Cr  →  ₹1,931 Cr',44,C.am,800,'middle')+T(300,688,'March  →  September 2026',23,C.sub,500,'middle'),{dy:0});
 // cash flow
 s+=A(2,0,`${R(600,90,420,450,22,C.pan,C.rd,3)}${T(810,150,'Operating cash flow',27,C.sub,500,'middle')}${T(810,185,'(6 mahine, Sep 2026 tak)',22,C.sub,500,'middle')}<path d="M810 230 V400" stroke="${C.rd}" stroke-width="16" stroke-linecap="round"/><path d="M760 370 L810 430 L860 370" fill="none" stroke="${C.rd}" stroke-width="16" stroke-linecap="round" stroke-linejoin="round"/>${T(810,500,'−₹639 Cr',54,C.rd,800,'middle')}`,{dy:0});
 // net cash
 s+=A(3,0,`${R(60,780,960,310,26,C.pan,C.tl,3)}${[0,1,2].map(i=>`<ellipse cx="${190+i*0}" cy="${960-i*28}" rx="70" ry="24" fill="${C.am}" stroke="#a87a1c" stroke-width="3"/>`).join('')}${T(190,1050,'Net cash',26,C.sub,500,'middle')}${T(640,900,'₹803 Cr',72,C.tl,800,'middle')}${T(640,950,'borrowings ke baad bhi',26,C.sub,500,'middle')}${T(640,1000,'(share issue ke baad)',26,C.sub,500,'middle')}${T(640,1056,'Har quarter dekhna zaroori',27,C.am,700,'middle')}`,{dy:20});
 return s};
SC.end=()=>{let s='';
 s+=A(0,0,T(540,330,'FINGOD',84,C.tx,800,'middle','letter-spacing="8"')+T(540,390,'RESEARCH DESK',24,C.cy,700,'middle','letter-spacing="8"'),{dy:0});
 s+=A(0,.6,`${R(80,500,920,330,26,C.pan,C.ln,2)}${T(120,570,'Sources',28,C.cy,700)}${T(120,625,'Company filings (NSE / BSE)',30,C.tx,500)}${T(120,675,'Annual report FY2026',30,C.tx,500)}${T(120,725,'Q2 FY27 earnings call, 29 Oct 2026',30,C.tx,500)}${T(120,785,'Data as of '+D.asof,24,C.sub,500)}`,{dy:20});
 s+=A(1,0,`${R(80,900,920,230,26,C.bg,C.am,4)}${T(540,980,'Sirf samjhane ke liye',44,C.am,800,'middle')}${T(540,1038,'Investment advice nahi hai',44,C.am,800,'middle')}${T(540,1090,'Drawings illustrative hain, actual product nahi',24,C.sub,500,'middle')}`,{sc:.94,dy:0});
 return s};

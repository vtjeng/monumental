'use strict';
// The archipelago and the Java detail have separate cameras. All positions,
// leader lines and labels are measured in CSS pixels on a single chart.
const $=q=>document.querySelector(q);
const frame=$('#map'), canvas=$('#chart'), c=canvas.getContext('2d',{alpha:false});
let w=0,h=0,active=null,within=sites,markers=[],hover=null,pinSize=19;
let dragged=false,mode='all',panes=[],current=0,gesture,scheduled=0;
const pointers=new Map();
const paper='#faf6e9',ink='#34372e',green='#235d4b',red='#963c28';

const paths=coasts.map(group=>group.map(line=>{
 const p=new Path2D();let l=Infinity,r=-Infinity,t=Infinity,b=-Infinity;
 for(let i=0;i<line.length;i+=2){
  const x=line[i]/1000,y=-line[i+1]/1000;
  if(i)p.lineTo(x,y);else p.moveTo(x,y);
  l=Math.min(x,l);r=Math.max(x,r);t=Math.min(y,t);b=Math.max(y,b)
 }
 return {p,l,r,t,b}
}));
const ranges=[
 [96,4.7,97,3.6,98,2.6,98.9,1,99.8,.1,100.5,-.5,101.3,-1.7,102.6,-3.3,104.1,-4.8],
 [106.74,-6.72,107.1,-6.78,107.58,-6.77,107.73,-7.31,108.4,-6.89,109.22,-7.24,109.92,-7.22,110.07,-7.38,110.44,-7.46,110.44,-7.54,111.19,-7.63,111.76,-7.81,112.3,-7.93,112.59,-7.76,112.92,-7.94,112.92,-8.11,113.57,-7.98,114.05,-8.13,114.24,-8.06,115.38,-8.24,115.5,-8.34,116.46,-8.42,118,-8.24,120.7,-8.8,121.8,-8.77,122.78,-8.6],
 [119.9,-4.8,120.1,-3.5,120.3,-2.4,120.6,-1.7,124.8,1.35,127.3,.8,129.87,-4.52,130,-3.2,136.1,-4.1,137.2,-4.1,138.6,-4.1,140,-4.3],
 [114.5,1.4,115.6,2.4,116.6,5.9,110.6,-.5,112,.4,114.5,-.3]
];
function segment(x,y,u,v,color,width=1){
 c.beginPath();c.moveTo(x,y);c.lineTo(u,v);c.strokeStyle=color;c.lineWidth=width;c.stroke()
}
function textAt(label,x,y,font,color=ink,halo=3){
 c.font=font;c.textAlign='center';c.textBaseline='middle';
 if(halo){c.lineWidth=halo;c.strokeStyle=paper+'dc';c.strokeText(label,x,y)}
 c.fillStyle=color;c.fillText(label,x,y)
}
function rose(x,y,r){
 c.save();c.translate(x,y);
 for(const ratio of [1,.94,.68,.44]){
  c.beginPath();c.arc(0,0,r*ratio,0,2*Math.PI);
  c.lineWidth=.7;c.strokeStyle=ratio===.94?red:ink;c.stroke()
 }
 for(let i=0;i<32;i++){
  const length=r*(i%2?.51:i%4?.76:1.15);
  for(const side of [-1,1]){
   c.beginPath();c.moveTo(0,-length);c.lineTo(side*.092*r,-.24*r);c.lineTo(0,0);c.closePath();
   c.fillStyle=side<0?(i%4?green:red):'#ffecc2';c.fill();c.strokeStyle=ink;c.lineWidth=.47;c.stroke()
  }
  c.rotate(Math.PI/16)
 }
 c.beginPath();c.arc(0,0,r*.11,0,2*Math.PI);c.fillStyle='#d6a352';c.fill();c.stroke();
 c.restore()
}
function peak(x,y,size){
 c.save();c.translate(x,y);c.scale(size/10,size/10);
 c.fillStyle='#ebdbb7';c.strokeStyle='#725838';c.lineWidth=.74;
 c.beginPath();c.moveTo(-11,3);c.quadraticCurveTo(-5,1,-1,-6);c.lineTo(1,-5);c.quadraticCurveTo(5,1,11,3);c.fill();c.stroke();
 for(let i=0;i<6;i++)segment(-1+i*.45,-4+i*.63,-8+i*2.4,2.7,'#775a38',.57);
 c.restore()
}
function project(p,x,y){return [p.mx+(x-p.x)*p.s,p.my+(p.y-y)*p.s]}
function visible(p,x,y,pad=0){return x>p.left+pad&&x<p.right-pad&&y>p.top+pad&&y<p.bottom-pad}
function paintLand(p){
 const {s,mx,my}=p;
 c.save();c.translate(mx-p.x*s,my+p.y*s);c.scale(s,s);
 c.lineJoin='round';
 for(const [group,items] of paths.entries()){
  if(group===3&&s<130)continue;
  for(const a of items){
   if(a.l>p.x+w/s||a.r<p.x-w/s||a.t>-p.y+h/s||a.b< -p.y-h/s)continue;
   if(group===3){
    c.strokeStyle='#92634380';c.lineWidth=1.8/s;c.stroke(a.p);
    c.strokeStyle='#fff8ea';c.lineWidth=.9/s;c.stroke(a.p);continue
   }
   if(group===2){if(s<27)continue;c.strokeStyle='#609188b3';c.lineWidth=.78/s;c.stroke(a.p);continue}
   if(group===1){
    c.lineWidth=5/s;c.strokeStyle='#527f7129';c.stroke(a.p);
    c.lineWidth=2.8/s;c.strokeStyle='#5b897f5c';c.stroke(a.p)
   }
   c.fillStyle=group?'#efdfbc':'#f1e9d7';c.fill(a.p);
   c.strokeStyle=group?'#307361':'#938873';c.lineWidth=(group?1.4:.68)/s;c.stroke(a.p);
   if(group){c.save();c.clip(a.p);c.strokeStyle='#468a6c55';c.lineWidth=8/s;c.stroke(a.p);c.strokeStyle='#37685699';c.lineWidth=3.4/s;c.stroke(a.p);c.restore();c.strokeStyle='#2c4138';c.lineWidth=.48/s;c.stroke(a.p)}
  }
 }
 c.restore()
}
function paintWater(p){
 const {left,right,top,bottom,s}=p;
 const [x,y]=!p.detail&&mode==='all'&&p.z===1?project(p,99,-8.8):[p.left+(right-left)*.15,top+(bottom-top)*.73];
 c.fillStyle=paper;c.fillRect(left,top,right-left,bottom-top);
 for(const [a,b] of [[x,y],[w*.77,top+(bottom-top)*.21]]){
  for(let i=0;i<16;i++){
   let vx=2*w*Math.cos(i*Math.PI/16),vy=2*w*Math.sin(i*Math.PI/16);
   segment(a-vx,b-vy,a+vx,b+vy,i%4?'#4b786d30':'#9e392835',.58)
  }
 }
 const interval=s<31?10:s<110?2:s<450?1:.2;
 for(let lon=80;lon<156;lon+=interval){
  const [a]=project(p,lon,0);
  if(a<left+12||a>right-12)continue;
  segment(a,top,a,bottom,'#5e6e5c45',.56);
  textAt(+lon.toFixed(1)+'°',a,bottom-8,'11px Standard',ink,2)
 }
 for(let lat=-20;lat<20;lat+=interval){
  const [,b]=project(p,0,lat);
  if(b<top||b>bottom)continue;
  segment(left,b,right,b,'#5e6e5c45',.56)
 }
 paintLand(p);
 for(const line of ranges)for(let i=0;i<line.length;i+=2){
  const [a,b]=project(p,line[i],line[i+1]);
  if(visible(p,a,b,3)){
   peak(a,b,Math.min(18,3.3+s*.075));
   if(s>250&&line[i]===110.44&&visible(p,a,b,32)){
    textAt(line[i+1]===-7.54?'Merapi':'Merbabu',a,b-19,'italic 13px Source','#674733')
   }
  }
 }
 if(!p.detail&&mode==='all'&&p.z===1){
  const [rx,ry]=project(p,99,-8.8);
  if(h>=410)rose(rx,ry,Math.min(39,p.s*1.54));
  const [l,t]=project(p,104.9,-5.7),[r,b]=project(p,116.2,-9.15);
  c.strokeStyle=red;c.lineWidth=.9;c.setLineDash([4,2]);c.strokeRect(l,t,r-l,b-t);c.setLineDash([]);
  if(w>620&&h>540)textAt('Java & Bali  ·  see below',(r+l)/2,b+11,'italic 13px Source',red)
 }
}
const labels=[
 ['SUMATRA',101,-.25,-.79],['KALIMANTAN',113.7,.15,0],['SULAWESI',121,-1.35,0],
 ['PAPUA',137.5,-4.9,0],['MALUKU',128,-1.2,0],['Laut Jawa',110.2,-4.65,0,1],
 ['Samudra Hindia',103,-11.8,0,1],['Laut Banda',128,-6.55,0,1],
 ['Samudra Pasifik',136.15,4.7,0,1],['Laut Timor',126.8,-11.6,0,1],
 ['Selat Makassar',118.5,-1.05,-1.38,1],['Laut Sulawesi',122,3.3,0,1],
 ['Laut Arafura',136,-8.8,0,1],['Laut Cina Selatan',109,5.1,0,1],
 ['MALAYSIA',102.5,4.05,-.7,2],['FILIPINA',123.9,10.6,0,2],
 ['TIMOR LESTE',126,-8.92,0,2],['AUSTRALIA',134,-14.7,0,2],
 ['JAWA',107.82,-7.18,0,3],['BALI',115.18,-8.4,0,3],['Selat Sunda',105.65,-6.05,-1,1],
 ['Selat Bali',114.49,-8.32,-1.35,1],['Laut Jawa',110.7,-5.96,0,4],['Samudra Hindia',108.8,-8.87,0,4]
];
function collides(rects,x,y,a,b){
 return rects.some(([l,t,r,d])=>x+a>l&&x-a<r&&y+b>t&&y-b<d)
}
function paintWords(p,rects){
 for(const [name,lon,lat,angle,kind] of labels){
  if(!p.detail&&p.s<10&&kind!==1)continue;
  if(!p.detail&&p.s<40&&(name==='Selat Bali'||name==='Selat Sunda'))continue;
  if((kind>=3&&!p.detail)||(p.detail&&kind===1&&name==='Laut Jawa'))continue;
  const sea=kind===1||kind===4,other=kind===2;
  const size=Math.max(9,Math.min(sea?21:17,(p.detail?11+p.s*.045:8+p.s*.34))*(other?.75:1));
  const [x,y]=project(p,lon,lat);
  const a=Math.abs(Math.cos(angle)*size*name.length*.33)+4,b=Math.abs(Math.sin(angle)*size*name.length*.31)+size*.55;
  if(!visible(p,x,y,5)||x-a<p.left||x+a>p.right||collides(rects,x,y,a,b))continue;
  rects.push([x-a,y-b,x+a,y+b]);c.save();c.translate(x,y);c.rotate(angle);
  c.letterSpacing=sea?'1.4px':other?'1px':'1.8px';
  textAt(name,0,0,(sea?'italic ':'')+size+'px '+(sea?'Source':'Standard'),sea?'#32605a':other?'#776e59':red,2);
  c.restore()
 }
 for(const [name,lon,lat] of cities.slice(0,p.s>270?cities.length:Math.min(190,Math.floor(p.s*.97)))){
  const [x,y]=project(p,lon,lat);
  const important=p.s>110&&['Yogyakarta','Prambanan','Borobudur','Surabaya','Jakarta','Denpasar','Magelang'].includes(name);
  if(!visible(p,x,y,11)||(!important&&collides(rects,x,y,3,3)))continue;
  const size=p.s<15?10:Math.min(15,11+p.s*.026),font='600 '+size+'px Source';
  c.font=font;
  const a=c.measureText(name).width/2+3;
  const options=[[x,y-11],[x,y+11],[x+a+3,y],[x-a-3,y]];
  if(important)for(const dy of [-21,21,-33,33])options.push([x,y+dy],[x+a+5,y+dy],[x-a-5,y+dy]);
  for(const [l,t] of options){
   if(l-a<p.left||l+a>p.right||t-8<p.top||t+8>p.bottom||collides(rects,l,t,a,8))continue;
   rects.push([l-a,t-8,l+a,t+8],[x-3,y-3,x+3,y+3]);
   c.fillStyle=ink;c.beginPath();c.arc(x,y,2.2,0,7);c.fill();
   textAt(name,l,t,font,ink,2.8);break
  }
 }
}
function placePins(p,rects){
 const d=pinSize,span=d+3,r=d/2+1;
 const pins=sites.filter(s=>mode!=='all'||s.isInset===p.detail).map(s=>{
  const [x,y]=project(p,s.lon,s.lat);return {s,x,y}
 }).filter(m=>visible(p,m.x,m.y));
 // Allocate ranks before filtering so narrowing the list preserves locations.
 const used=[];
 for(const {s,x,y} of pins){
  let placed=false,X,Y;
  for(let ring=0;ring<16&&!placed;ring++){
   const n=Math.max(1,ring*6);
   for(let i=0;i<n;i++){
    const a=i/n*2*Math.PI-Math.PI/2;
    X=x+ring*span*Math.cos(a);Y=y+ring*span*Math.sin(a);
    if(!visible(p,X,Y,r+3)||collides(rects,X,Y,r+1,r+1))continue;
    if(used.some(m=>(m.X-X)**2+(m.Y-Y)**2<(span-.1)**2))continue;
    placed=true;break
   }
  }
  if(!placed){
   let best=Infinity;
   for(let a=p.left+r+2;a<p.right-r;a+=3)for(let b=p.top+r+2;b<p.bottom-r;b+=3){
    const dist=(x-a)**2+(y-b)**2;
    if(dist>=best||collides(rects,a,b,r,r)||used.some(m=>(m.X-a)**2+(m.Y-b)**2<(d+1)**2))continue;
    best=dist;X=a;Y=b
   }
   if(!Number.isFinite(best))continue
  }
  used.push({X,Y});
  if(!within.includes(s))continue;
  if(Math.hypot(X-x,Y-y)>r){
   segment(x,y,X,Y,'#383228ac',.83);c.beginPath();c.arc(x,y,1.6,0,Math.PI*2);c.fillStyle=ink;c.fill()
  }
  markers.push({s,X,Y});s.button.hidden=false;
  s.button.style.transform='translate('+(X-d/2)+'px,'+(Y-d/2)+'px)'
 }
 for(const {X,Y} of used)rects.push([X-r,Y-r,X+r,Y+r])
}
function paint(p){
 const {top,bottom,left,right,detail}=p;
 const width=right-left,height=bottom-top;
 c.save();c.beginPath();c.rect(left,top,width,height);c.clip();
 paintWater(p);
 const rects=[];
 const title=detail?'JAVA & BALI':'MONUMENTAL INDONESIA';
 const cap=Math.min(25,Math.max(13,w*.024));
 const band=detail?(mode==='all'?32:0):mode==='all'&&h>=410?46:0;
 const y=top+(detail?18:66);
 if(band){
  c.font='700 '+cap+'px Standard';
  const wide=Math.max(c.measureText(title).width+cap*2,detail?130:210);
  const tx=w/2;
  rects.push([tx-wide/2,y-band/2,tx+wide/2,y+band/2]);
  c.fillStyle=paper+'f0';c.fillRect(tx-wide/2,y-band/2,wide,band);
  c.letterSpacing=(cap*.05)+'px';
  textAt(title,tx,y-(detail?0:7),'700 '+cap+'px Standard',detail?red:ink,0);c.letterSpacing='0px';
  if(!detail)textAt('Fifty structures from before 1800',tx,y+11,'italic '+Math.max(12,cap*.63)+'px Source',red,0)
 }
 if(top===inset())rects.push([w/2-155,top,w/2+155,top+44]);
 rects.push([w-56,h-176,w,h]);
 const km=[1,2,5,10,20,50,100,200,500,1000].filter(v=>v/111*p.s<Math.min(120,w*.18)).pop();
 if(km){
  const len=km/111*p.s,l=left+12,b=bottom-18;
  rects.push([left,b-18,l+len+8,bottom]);
  segment(l,b,l+len,b,ink,1.2);
  for(let i=0;i<=4;i++)segment(l+len*i/4,b-4,l+len*i/4,b+1,ink,1);
  textAt(km+' km',l+len/2,b-11,'11px Source')
 }
 placePins(p,rects);paintWords(p,rects);
 c.restore();c.lineWidth=1;c.strokeStyle=ink;c.strokeRect(left+.5,top+.5,width-1,height-1)
}
function inset(){return w<=600?6:11}
function draw(){
 if(!w||!h)return;
 markers=[];
 c.fillStyle=paper;c.fillRect(0,0,w,h);c.strokeStyle=ink;c.lineWidth=1.6;
 const a=inset()-3;c.strokeRect(a,a,w-2*a,h-2*a);
 panes.forEach(paint);
 const visiblePins=new Set(markers.map(m=>m.s));
 for(const s of sites)s.button.hidden=!visiblePins.has(s);
}
function queueDraw(){
 hideTip();if(!scheduled)scheduled=requestAnimationFrame(()=>{scheduled=0;draw()})
}
function measure(){
 w=frame.clientWidth;h=frame.clientHeight;
 const dpr=Math.min(2.5,window.devicePixelRatio||1);
 canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);c.setTransform(dpr,0,0,dpr,0,0);
 pinSize=Math.max(h<350?14:16,Math.min(24,Math.round(w*.022),Math.round(h*.034)));
 frame.classList.toggle('short',h<410);
 frame.style.setProperty('--diameter',pinSize+'px');
 let margin=inset(),cut=Math.round(h*.56);
 function pane(detail,top,bottom){
  const split=mode==='all',extra=!detail&&split?(h<410?38:78):detail&&split?30:38;
  const base=detail?Math.min((w-2*margin-66)/11.3,(bottom-top-extra-18)/3.45):Math.min((w-2*margin-30)/48.5,(bottom-top-extra-16)/18.5);
  const p={top,bottom,left:margin,right:w-margin,mx:detail?w/2-20:w/2,my:(top+bottom+extra-9)/2,
    base:Math.max(2,base),x:detail?110.55:118.1,y:detail?-7.47:-2.7,z:1,detail};
  p.s=p.base;return p
 }
 panes=mode==='all'?[pane(false,margin,cut-2),pane(true,cut+2,h-margin)]:[pane(mode!=='islands',margin,h-margin)];
 current=0;
 if(mode==='yogya'){
  const p=panes[0];p.x=110.354;p.y=-7.765;p.z=Math.min(w/.53,h/.48)/p.base;p.s=p.z*p.base
 }
 draw()
}
function switchView(view){
 mode=view;hideTip();
 document.querySelectorAll('#views button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===mode)));
 measure()
}
function restore(){switchView('all')}
function local(e){const box=frame.getBoundingClientRect();return [e.clientX-box.left,e.clientY-box.top]}
function paneAt(y){return panes.length>1&&y>panes[0].bottom?1:0}
function move(p,x,y,z){
 p.z=Math.min(5000/p.base,Math.max(1,z));p.s=p.z*p.base;
 const limit=(a,l,r)=>Math.max(l,Math.min(r,a));
 p.x=limit(x,93,143);p.y=limit(y,-12,7);queueDraw()
}
function stepZoom(factor,x,y){
 const p=panes[current];
 x??=p.mx;y??=p.my;
 const z=Math.min(5000/p.base,Math.max(1,p.z*factor));
 const k=1/p.s-1/(z*p.base);
 move(p,p.x+(x-p.mx)*k,p.y-(y-p.my)*k,z)
}
function panArrow(key){
 const p=panes[current];
 move(p,p.x+({ArrowRight:1,ArrowLeft:-1}[key]||0)*w*.12/p.s,p.y+({ArrowUp:1,ArrowDown:-1}[key]||0)*h*.12/p.s,p.z)
}
function baseline(){
 const [a,b]=[...pointers.values()];
 if(!a)return;
 const p=panes[current];
 return {x:b?(a[0]+b[0])/2:a[0],y:b?(a[1]+b[1])/2:a[1],dist:b?Math.hypot(b[0]-a[0],b[1]-a[1]):0,cx:p.x,cy:p.y,z:p.z,s:p.s}
}
frame.addEventListener('pointerdown',e=>{
 if(e.target.closest('.zoom,.map-actions,#views')||e.button!==0)return;
 const xy=local(e);
 if(!pointers.size){current=paneAt(xy[1]);dragged=false}
 pointers.set(e.pointerId,xy);gesture=baseline();
 if(pointers.size>1)dragged=true
});
window.addEventListener('pointermove',e=>{
 if(!pointers.has(e.pointerId))return;
 const xy=local(e);pointers.set(e.pointerId,xy);
 const g=gesture,p=panes[current],{x,y,dist}=baseline();
 if(!dragged&&Math.hypot(g.x-x,g.y-y)<5)return;
 dragged=true;
 if(!frame.hasPointerCapture(e.pointerId))frame.setPointerCapture(e.pointerId);
 const z=Math.min(5000/p.base,Math.max(1,g.dist?g.z*dist/g.dist:g.z));
 move(p,g.cx+(g.x-p.mx)/g.s-(x-p.mx)/(z*p.base),g.cy-(g.y-p.my)/g.s+(y-p.my)/(z*p.base),z)
});
function release(e){if(pointers.delete(e.pointerId))gesture=baseline()}
window.addEventListener('pointerup',release);window.addEventListener('pointercancel',release);
window.addEventListener('blur',()=>pointers.clear());
frame.addEventListener('wheel',e=>{
 e.preventDefault();const [x,y]=local(e);current=paneAt(y);
 stepZoom(Math.exp(Math.max(-1,Math.min(1,-e.deltaY*(e.ctrlKey?.012:e.deltaMode?.04:.002)))),x,y)
},{passive:false});
frame.addEventListener('dblclick',e=>{if(!e.target.closest('button')&&!pinAt(e))stepZoom(1.8,...local(e))});
$('#plus').onclick=()=>stepZoom(1.6);
$('#minus').onclick=()=>stepZoom(1/1.6);
$('#home').onclick=restore;
document.querySelectorAll('#views button').forEach(b=>b.onclick=()=>switchView(b.dataset.view));
document.addEventListener('DOMContentLoaded',()=>{
 const centre=document.createElement('button');centre.id='centre';centre.setAttribute('aria-label','Centre on map');
 centre.innerHTML=icon('locate')+'<span>Centre<span class="suffix"> on map</span></span>';
 $('#entry nav .close').before(centre);
 centre.onclick=()=>{
  switchView(active.isInset?'java':'islands');
  const p=panes[0];move(p,active.lon,active.lat,Math.min(1500,Math.max(300,w))/p.base)
 };
 new ResizeObserver(()=>{if(w!==frame.clientWidth||h!==frame.clientHeight)measure()}).observe(frame);
 measure();frame.dataset.ready='';panel.dataset.ready='';openFragment();
 window.addEventListener('hashchange',openFragment);
 document.fonts.ready.then(draw)
})

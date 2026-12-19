'use strict';
// Smooth wheel and button zoom on a log scale. Interpolate projected
// screen translations with scale so the point under the pointer stays put.
const reduceMotion=matchMedia('(prefers-reduced-motion: reduce)');
let motion=0,goal=null,lastTick=0;
function stopMotion(){
 discardViews();
 if(motion)cancelAnimationFrame(motion);
 motion=0;goal=null;lastTick=0
}
function limitCamera(x,y,z){
 const dx=(1-1/z)*17,dy=(1-1/z)*16.9,mid=centreLon();
 return {x:Math.min(mid+dx,Math.max(mid-dx,x)),y:Math.min(21.45+dy,Math.max(21.45-dy,y)),z}
}
function constrain(){
 const pos=limitCamera(cx,cy,level);cx=pos.x;cy=pos.y
}
function tick(now){
 if(!goal)return;
 const dt=lastTick?Math.max(1,now-lastTick):16.67;lastTick=now;
 const a=1-Math.exp(-dt/48);
 const start=requestedView()||{x:cx,y:cy,z:level};
 const done=reduceMotion.matches||dt>470||
  (Math.abs(Math.log(goal.z/start.z))<.00055&&Math.hypot(goal.x-start.x,goal.y-start.y)*base*start.z<.4);
 const z=done?goal.z:start.z*(goal.z/start.z)**a;
 const f=done?1:Math.abs(goal.z-start.z)<1e-9?a:(z-start.z)/(goal.z-start.z);
 const x=(start.x*start.z*(1-f)+goal.x*goal.z*f)/z;
 const y=(start.y*start.z*(1-f)+goal.y*goal.z*f)/z;
 if(done){motion=0;goal=null;lastTick=0}
 else motion=requestAnimationFrame(tick);
 sendView({x,y,z})
}
function zoomTo(z,x=w/2,y=h/2){
 if(!readyToPrint||!base)return;
 const to=Math.min(24,Math.max(1,z));
 const start=goal||requestedView()||{x:cx,y:cy,z:level};
 if(start.z===to)return;
 const factor=(1/start.z-1/to)/base;
 goal=limitCamera(start.x+(x-w/2)*factor/.93,start.y-(y-h/2)*factor,to);
 if(!motion){
  // Start the pen pass during this event so it can finish before the
  // first refresh. Never run the synchronous fallback in a wheel handler.
  if(inkReady)tick(performance.now());
  else motion=requestAnimationFrame(tick)
 }
}
function restore(){zoomTo(1)}
// Selection is always stationary. Only this explicit navigation action
// targets the visible pin, including its offset from a crowded site.
function centreTarget(marker){
 const [u,v]=conic(marker.s.lon,marker.s.lat);
 let z=Math.min(24,Math.max(level,4.5,85/base));
 for(;;){
  const offset=inkRatio(z)/(base*z);
  const x=u+marker.dx*offset/.93,y=v-marker.dy*offset;
  const target=limitCamera(x,y,z);
  if(z===24||target.x===x&&target.y===y)return target;
  z=Math.min(24,z*1.08)
 }
}
const centreButton=document.createElement('button');
centreButton.id='centre';centreButton.type='button';
centreButton.setAttribute('aria-controls','map');
centreButton.setAttribute('aria-label','Centre on map');
centreButton.innerHTML=icon('locate')+'<span>Centre<span class="suffix"> on map</span></span>';
$('#entry nav .close').before(centreButton);
centreButton.onclick=()=>{
 const marker=markers.find(m=>m.s===active);
 if(!readyToPrint||!marker)return;
 stopMotion();
 goal=centreTarget(marker);
 motion=requestAnimationFrame(tick)
};

function stepZoom(k,x,y){zoomTo((goal?.z||requestedView()?.z||level)*k,x,y)}
const pointers=new Map();
let dragged=false,gesture=null;
function baseline(){
 const [a,b]=[...pointers.values()];
 if(!a)return null;
 const [x,y]=b?[(a[0]+b[0])/2,(a[1]+b[1])/2]:a;
 const view=requestedView();
 return {x,y,dist:b?Math.hypot(a[0]-b[0],a[1]-b[1]):0,cx:view?.x??cx,cy:view?.y??cy,level:view?.z??level}
}
function local(evt){const box=mapBox||frame.getBoundingClientRect();return [evt.clientX-box.left,evt.clientY-box.top]}
frame.addEventListener('pointerdown',evt=>{
 if(evt.target.closest('.zoom,.map-actions')||evt.button!==0)return;
 if(!pointers.size){stopMotion();dragged=false}
 pointers.set(evt.pointerId,local(evt));gesture=baseline();
 if(pointers.size>1)dragged=true;
});
frame.addEventListener('pointermove',evt=>{
 if(!pointers.has(evt.pointerId)||!gesture)return;
 pointers.set(evt.pointerId,local(evt));
 const {x,y,dist}=baseline(),g=gesture;
 if(!dragged&&Math.hypot(g.x-x,g.y-y)<6)return;
 dragged=true;frame.style.cursor='grabbing';
 if(!frame.hasPointerCapture(evt.pointerId))frame.setPointerCapture(evt.pointerId);
 if(!readyToPrint||!base)return;
 const z=Math.min(24,Math.max(1,g.dist>0?g.level*dist/g.dist:g.level));
 const view=limitCamera(g.cx+((g.x-w/2)/g.level-(x-w/2)/z)/(.93*base),
   g.cy-((g.y-h/2)/g.level-(y-h/2)/z)/base,z);
 if(inkReady)sendView(view);
 else{cx=view.x;cy=view.y;level=z;queueDraw()}
});
function end(evt){if(!pointers.delete(evt.pointerId))return;gesture=baseline();if(!gesture)frame.style.cursor='grab'}
window.addEventListener('pointerup',end);window.addEventListener('pointercancel',end);
window.addEventListener('blur',()=>{pointers.clear();gesture=null;frame.style.cursor='grab'});
frame.addEventListener('wheel',evt=>{
 evt.preventDefault();
 const speed=evt.ctrlKey?.012:evt.deltaMode===1?.038:.00165;
 stepZoom(Math.exp(-Math.min(1,Math.max(-1,evt.deltaY*speed))),...local(evt))
},{passive:false});
frame.addEventListener('dblclick',evt=>{if(!evt.target.closest('button')&&!pinAt(evt))stepZoom(1.65,...local(evt))});
$('#plus').onclick=()=>stepZoom(1.55);$('#minus').onclick=()=>stepZoom(1/1.55);$('#home').onclick=restore;
$('#expand').onclick=()=>window.open(location.href,'_blank','noopener');
$('#about').onclick=()=>{$('#info').showModal();$('.inside').scrollTop=0};
document.querySelectorAll('dialog').forEach(d=>{
 d.querySelector('.close')?.addEventListener('click',()=>d.close());
 d.addEventListener('click',e=>{if(e.target===d)d.close()})
});
document.addEventListener('keydown',e=>{
 if(e.ctrlKey||e.metaKey||e.altKey||document.querySelector('dialog[open]'))return;
 if(e.key==='Escape'){if(active)back();else if(search.value){search.value='';applyFilter()}return}
 if(e.target!==frame)return;
 if(e.key==='+'||e.key==='=')stepZoom(1.55);
 else if(e.key==='-')stepZoom(1/1.55);
 else if(e.key==='0')restore();
 else if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){
  stopMotion();
  cx+=({ArrowRight:1,ArrowLeft:-1}[e.key]||0)*w*.12/(scale*.93);
  cy+=({ArrowDown:-1,ArrowUp:1}[e.key]||0)*h*.12/scale;
  constrain();queueDraw()
 }else return;
 e.preventDefault()
});
document.querySelectorAll('.filters button').forEach(btn=>btn.addEventListener('click',()=>{
 tradition=btn.dataset.f;
 document.querySelectorAll('.filters button').forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));
 applyFilter()
}));
search.addEventListener('input',applyFilter);
search.addEventListener('keydown',e=>{if(e.key==='Enter'&&within.length){lastFocus=search;select(within[0],true)}});
function placeholder(){search.placeholder=search.clientWidth<185?'Search':'Find a monument or place'}
initPins();placeholder();applyFilter();
new ResizeObserver(()=>{
 placeholder();
 if(!readyToPrint||frame.clientWidth===w&&frame.clientHeight===h)return;
 stopMotion();measure()
}).observe(frame);
const mapFonts=['13px Source','italic 14px Source','600 13px Source','700 15px Standard',...fontLoads];
Promise.allSettled(mapFonts.map(font=>document.fonts.load(font))).then(()=>{
 // A link to a particular detail can supply latitude, longitude and zoom.
 // The normal opening plate and all pin selections keep their own camera.
 const view=new URLSearchParams(location.search).get('view')?.split(',').map(Number);
 if(view?.length===3&&view.every(Number.isFinite)){
  const [lat,lon,z]=view;
  if(lat>=6&&lat<=37&&lon>=67&&lon<=98&&z>1&&z<=24){
   [cx,cy]=conic(lon,lat);level=z;
   small=frame.clientWidth<570||frame.clientHeight<520;
   constrain()
  }
 }
 readyToPrint=true;measure();frame.dataset.ready='';panel.dataset.ready='';syncEdges(list);
 openFragment();
 window.addEventListener('hashchange',openFragment);
});

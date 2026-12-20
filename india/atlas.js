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
let gesture=null;
function baseline(){
 const [a,b]=[...pointers.values()];
 if(!a)return null;
 const [x,y]=b?[(a[0]+b[0])/2,(a[1]+b[1])/2]:a;
 const view=requestedView();
 return {x,y,dist:b?Math.hypot(a[0]-b[0],a[1]-b[1]):0,cx:view?.x??cx,cy:view?.y??cy,level:view?.z??level}
}
function local(evt){const box=frame.getBoundingClientRect();return [evt.clientX-box.left,evt.clientY-box.top]}
frame.addEventListener('pointerdown',evt=>{
 if(!readyToPrint||evt.target.closest('.zoom')||evt.button!==0)return;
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
 if(!readyToPrint||evt.ctrlKey||evt.metaKey)return;
 evt.preventDefault();
 const speed=evt.deltaMode===1?.038:.00165;
 stepZoom(Math.exp(-Math.min(1,Math.max(-1,evt.deltaY*speed))),...local(evt))
},{passive:false});
frame.addEventListener('dblclick',evt=>{if(readyToPrint&&!evt.target.closest('button')&&!pinAt(evt))stepZoom(1.55,...local(evt))});

const mapFonts=['13px Source','italic 14px Source','600 13px Source','700 15px Standard',...fontLoads];
// Leave room for reader input between decoding geography, laying out the
// sheet and engraving the first visible words. Start both workers before
// placing type so that the main thread needn't duplicate their linework.
function yieldToReader(){
 return globalThis.scheduler?.yield?.()??new Promise(done=>setTimeout(done,0))
}
Promise.allSettled(mapFonts.map(font=>document.fonts.load(font))).then(async()=>{
 await yieldToReader();
 // A link to a particular detail can supply latitude, longitude and zoom.
 // The normal opening plate and all pin selections keep their own camera.
 const view=new URLSearchParams(location.search).get('view')?.split(',').map(Number);
 if(returning?.view&&!view)({cx,cy,level}=returning.view);
 if(view?.length===3&&view.every(Number.isFinite)){
  const [lat,lon,z]=view;
  if(lat>=6&&lat<=37&&lon>=67&&lon<=98&&z>1&&z<=24){
   [cx,cy]=conic(lon,lat);level=z;
   small=frame.clientWidth<570||frame.clientHeight<520;
   constrain()
  }
 }
 sizeMap();
 // Keep a narrow margin for the first drag, while local pen paths warm.
 const pad=Math.round(40*dpr);
 const ink=inkWorker&&new Promise(resolve=>{
  firstInk=resolve;
  requestInk({x:cx,y:cy,z:level},pad);
  // A stalled worker must not block a usable map indefinitely.
  setTimeout(()=>{if(firstInk)useLocalInk()},2000)
 });
 const key=planSheet();
 requestDetail();
 await yieldToReader();
 setLettering(key);
 await yieldToReader();
 if(level===1){
  let until=performance.now()+12;
  for(const word of words){
   if(word.t>1)break;
   if(word.secondary||word.bitmap)continue;
   inkWord(word);
   if(performance.now()>until){await yieldToReader();until=performance.now()+12}
  }
 }
 const image=await ink;
 if(image)openingLines={w,h,dpr,cx,cy,level,scale,width:w+2*pad/dpr,height:h+2*pad/dpr,image};
 readyToPrint=true;
 if(w===frame.clientWidth&&h===frame.clientHeight)draw();
 else measure();
 frame.dataset.ready='';
 observeMapResize(()=>{stopMotion();measure()});
 if(window.requestIdleCallback&&!strokes)requestIdleCallback(penPaths);
 document.documentElement.classList.remove('loading');
});
function panArrow(key){
  stopMotion();
  cx+=({ArrowRight:1,ArrowLeft:-1}[key]||0)*w*.12/(scale*.93);
  cy+=({ArrowDown:-1,ArrowUp:1}[key]||0)*h*.12/scale;
  constrain();queueDraw()
}

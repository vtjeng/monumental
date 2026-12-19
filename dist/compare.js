'use strict';
const W=1008,H=936,frames=Array.from(document.querySelectorAll('main .window > iframe'));
const windows=Array.from(document.querySelectorAll('.window'));
const $=s=>document.querySelector(s);
const options=Array.from(document.querySelectorAll('[data-view]'));
const presets={full:[1,504,468],north:[2.85,453,311],south:[2.55,352,590],delta:[4.25,680,389],sea:[2.42,290,706]};
let zoom=1,x=504,y=468,current='full',drag=null,wasDragged=false;
const pointers=new Map();
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
let motion=null;
const clamp=(t,a,b)=>Math.max(a,Math.min(t,b));
function render(){
 x=clamp(x,W/(2*zoom),W-W/(2*zoom));
 y=clamp(y,H/(2*zoom),H-H/(2*zoom));
 frames.forEach((f,i)=>{
  const s=windows[i].getBoundingClientRect().width/W;
  f.style.transform='translate('+((W/2-zoom*x)*s)+'px,'+((H/2-zoom*y)*s)+'px) scale('+(zoom*s)+')';
  if(!motion&&pointers.size<2)f.contentWindow?.renderSheet?.(s*zoom);
 });
 const target=motion?.zoom??zoom;
 if(target===1)current='full';
 options.forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.view===current)));
 $('#out').disabled=target===1;$('#in').disabled=target===5;
}
function stopMotion(){
 if(!motion)return;
 cancelAnimationFrame(motion.frame);
 motion=null;current=null;render()
}
function glide(z,u,v,duration){
 if(motion)cancelAnimationFrame(motion.frame);
 motion=null;
 u=clamp(u,W/(2*z),W-W/(2*z));v=clamp(v,H/(2*z),H-H/(2*z));
 const t0=performance.now(),z0=zoom,u0=x*z0,v0=y*z0;
 // Interpolate scale and translation together to keep the point beneath
 // the cursor fixed as both plates magnify. Resample once, on settling.
 function done(){
  motion=null;zoom=z;x=u;y=v;render()
 }
 function step(now){
  const t=clamp((now-t0)/duration,0,1);
  if(t===1||reduced.matches){done();return}
  const k=1-(1-t)**3;
  zoom=z0+(z-z0)*k;
  x=(u0+(u*z-u0)*k)/zoom;y=(v0+(v*z-v0)*k)/zoom;
  render();motion.frame=requestAnimationFrame(step)
 }
 if(reduced.matches||z===zoom&&u===x&&v===y)done();
 else {motion={zoom:z,frame:requestAnimationFrame(step)};render()}
}
function preset(key){
 current=key;glide(...presets[key],305)
}
function change(focusX,focusY,factor,duration=215){
 if(pointers.size)return;
 const target=motion?.zoom??zoom;
 const next=clamp(target*factor,1,5),ratio=zoom/next;
 if(target===next)return;
 current=null;
 glide(next,focusX-(focusX-x)*ratio,focusY-(focusY-y)*ratio,duration)
}
options.forEach(el=>el.onclick=()=>preset(el.dataset.view));
$('#out').onclick=()=>change(x,y,1/1.42);
$('#in').onclick=()=>change(x,y,1.42);
function select(rank){
 stopMotion();
 for(const f of frames){
  f.contentDocument?.querySelectorAll('.pin').forEach(el=>{
   const on=Number(el.dataset.rank)===rank;
   el.classList.toggle('on',on);el.setAttribute('aria-pressed',String(on));
  })
 }
 if(!rank)return;
 const s=sites[rank-1];
 $('#body').innerHTML='<div class="number">'+rank+'. &nbsp;'+faithMark(s.faith)+faiths[s.faith]+'</div><h2 id="name">'+s.name+'</h2><p class="loc"><em>'+s.town+' · '+s.state+'</em><br>'+s.date+' · '+s.period+'</p>'+
 '<p>'+s.why+'</p><h3>What to look for</h3><p>'+s.look+'</p><a href="'+s.url+'" target="_blank" rel="noopener">'+s.sourceName+'</a>';
 const art=document.createElement('div');$('#body .loc').after(art);addPlate(art,s,{expand:!s.img});
 $('#entry').showModal();$('#entry').scrollTop=0
}
$('#print .close').onclick=()=>$('#print').close();
$('#print').onclick=e=>{if(e.target===$('#print'))$('#print').close()};
$('#entry .close').onclick=()=>$('#entry').close();
$('#entry').addEventListener('close',()=>select(0));
$('#entry').addEventListener('click',e=>{if(e.target===$('#entry')){
 const box=e.target.getBoundingClientRect();if(e.clientX<box.x||e.clientY<box.y||e.clientX>box.right||e.clientY>box.bottom)$('#entry').close()
}});
function key(e){
 if($('#entry').open||e.ctrlKey||e.metaKey||e.altKey)return;
 if(e.key==='+'||e.key==='=')change(x,y,1.42);
 else if(e.key==='-')change(x,y,1/1.42);
 else if(e.key==='0')preset('full');
 else if(e.key.startsWith('Arrow')){
  stopMotion();
  x+=({'ArrowRight':1,'ArrowLeft':-1}[e.key]||0)*60/zoom;
  y+=({'ArrowDown':1,'ArrowUp':-1}[e.key]||0)*60/zoom;
  current=null;render()
 }else return;
 e.preventDefault();e.stopImmediatePropagation()
}
function attach(f){
 const doc=f.contentDocument;
 if(!doc||!doc.querySelector('#chart')||doc.documentElement.dataset.linked)return;
 doc.documentElement.dataset.linked='yes';
 render();
 const root=doc.querySelector('#map');
 const handle=(type,fn)=>doc.addEventListener(type,e=>{e.stopImmediatePropagation();fn(e)},{capture:true,passive:false});
 // Work in plate pixels. Event positions in a transformed iframe are relative
 // to its moving origin, so undo the transform before measuring a drag.
 const pointer=e=>[(e.clientX-x)*zoom,(e.clientY-y)*zoom];
 const centre=()=>{
  const [a,b]=[...pointers.values()];if(!a)return null;
  return {a:b?(a[0]+b[0])/2:a[0],b:b?(a[1]+b[1])/2:a[1],size:b?Math.hypot(a[0]-b[0],a[1]-b[1]):0,x,y,zoom}
 };
 handle('wheel',e=>{e.preventDefault();change(e.clientX,e.clientY,Math.exp(-clamp(e.deltaY*(e.ctrlKey?.012:e.deltaMode===1?.036:.0025),-.64,.64)),135)});
 handle('pointerdown',e=>{
  if(e.button!==0)return;
  stopMotion();
  if(!pointers.size)wasDragged=false;
  pointers.set(e.pointerId,pointer(e));drag=centre();if(pointers.size>1)wasDragged=true
 });
 handle('pointermove',e=>{
  if(!pointers.has(e.pointerId)||!drag)return;
  pointers.set(e.pointerId,pointer(e));const d=centre();
  if(!wasDragged&&Math.hypot(d.a-drag.a,d.b-drag.b)<6)return;
  wasDragged=true;
  if(!root.hasPointerCapture(e.pointerId))root.setPointerCapture(e.pointerId);
  zoom=clamp(drag.zoom*(drag.size&&d.size?d.size/drag.size:1),1,5);
  x=drag.x+drag.a/drag.zoom-d.a/zoom;y=drag.y+drag.b/drag.zoom-d.b/zoom;
  current=null;render()
 });
 for(const event of ['pointercancel','pointerup'])handle(event,e=>{if(pointers.delete(e.pointerId)){drag=centre();if(pointers.size<2)render()}});
 handle('click',e=>{
  const el=e.target.closest('[data-rank]');
  if(el&&(!e.detail||!wasDragged))select(Number(el.dataset.rank))
 });
 handle('dblclick',e=>{if(!e.target.closest('button'))change(e.clientX,e.clientY,1.5)});
 doc.addEventListener('keydown',key,true)
}
frames.forEach(f=>{f.addEventListener('load',()=>attach(f));attach(f)});
document.addEventListener('keydown',key);
new ResizeObserver(render).observe(windows[0]);render();


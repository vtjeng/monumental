'use strict';
function restore(){level=1;cx=small&&w/h<1.2?82.7:82.15;cy=21.45;draw()}
function constrain(){
 const dx=Math.max(0,(level-1)/level*17),dy=Math.max(0,(level-1)/level*16.9);
 const mid=small&&w/h<1.2?82.7:82.15;
 cx=Math.min(mid+dx,Math.max(mid-dx,cx));cy=Math.min(21.45+dy,Math.max(21.45-dy,cy))
}
function zoomTo(z,x=w/2,y=h/2){
 const zNew=Math.min(24,Math.max(1,z));
 const factor=(1/level-1/zNew)/base;
 cx+=(x-w/2)*factor/.93;cy-=(y-h/2)*factor;
 level=zNew;constrain();queueDraw()
}
const pointers=new Map();
let dragged=false,gesture=null;
function baseline(){
 const [a,b]=[...pointers.values()];
 if(!a)return null;
 const [x,y]=b?[(a[0]+b[0])/2,(a[1]+b[1])/2]:a;
 return {x,y,dist:b?Math.hypot(a[0]-b[0],a[1]-b[1]):0,cx,cy,level}
}
function local(evt){const box=frame.getBoundingClientRect();return [evt.clientX-box.left,evt.clientY-box.top]}
frame.addEventListener('pointerdown',evt=>{
 if(evt.target.closest('.zoom,.map-actions')||evt.button!==0)return;
 if(!pointers.size)dragged=false;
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
 level=Math.min(24,Math.max(1,g.dist>0?g.level*dist/g.dist:g.level));
 cx=g.cx+((g.x-w/2)/g.level-(x-w/2)/level)/(.93*base);
 cy=g.cy-((g.y-h/2)/g.level-(y-h/2)/level)/base;
 constrain();queueDraw()
});
function end(evt){if(!pointers.delete(evt.pointerId))return;gesture=baseline();if(!gesture)frame.style.cursor='grab'}
window.addEventListener('pointerup',end);window.addEventListener('pointercancel',end);
window.addEventListener('blur',()=>{pointers.clear();gesture=null;frame.style.cursor='grab'});
frame.addEventListener('wheel',evt=>{
 evt.preventDefault();
 const speed=evt.ctrlKey?.012:evt.deltaMode===1?.038:.00165;
 zoomTo(level*Math.exp(-Math.min(1,Math.max(-1,evt.deltaY*speed))),...local(evt))
},{passive:false});
frame.addEventListener('dblclick',evt=>{if(!evt.target.closest('button'))zoomTo(level*1.65,...local(evt))});
$('#plus').onclick=()=>zoomTo(level*1.55);$('#minus').onclick=()=>zoomTo(level/1.55);$('#home').onclick=restore;
$('#expand').onclick=()=>window.open(location.href,'_blank','noopener');
$('#about').onclick=()=>{$('#info').showModal();$('.inside').scrollTop=0};
document.querySelectorAll('dialog').forEach(d=>{
 d.querySelector('.close').onclick=()=>d.close();
 d.addEventListener('click',e=>{if(e.target===d)d.close()})
});
document.addEventListener('keydown',e=>{
 if(e.ctrlKey||e.metaKey||e.altKey||document.querySelector('dialog[open]'))return;
 if(e.key==='Escape'){if(active)back();else if(search.value){search.value='';applyFilter()}return}
 if(e.target!==frame)return;
 if(e.key==='+'||e.key==='=')zoomTo(level*1.5);
 if(e.key==='-')zoomTo(level/1.5);
 if(e.key==='0')restore()
});
document.querySelectorAll('.filters button').forEach(btn=>btn.addEventListener('click',()=>{
 tradition=btn.dataset.f;
 document.querySelectorAll('.filters button').forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));
 applyFilter()
}));
search.addEventListener('input',applyFilter);
search.addEventListener('keydown',e=>{if(e.key==='Enter'&&within.length){lastFocus=search;select(within[0],true)}});
function placeholder(){search.placeholder=search.clientWidth<185?'Search':'Find a monument or place'}
initPins();measure();placeholder();applyFilter();frame.dataset.ready='';panel.dataset.ready='';
new ResizeObserver(()=>{placeholder();measure()}).observe(frame);
Promise.all(['13px Source','italic 14px Source','600 13px Source','700 15px Standard','italic 18px Standard','14px Standard'].map(font=>document.fonts.load(font))).then(queueDraw);


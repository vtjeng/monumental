'use strict';
// The reader uses the same pointer state to distinguish taps from drags.
const pointers=new Map(),zoomStep=1.55;
let dragged=false;
// Half a step on a logarithmic zoom scale. A drawing refreshed after
// the midpoint lasts until the end of a button step in either direction.
function withinHalfStep(ratio){
 return Math.max(ratio,1/ratio)<=Math.sqrt(zoomStep)
}
// Indonesia and Japan use a lighter sheet during a drag. Count a pause
// from the end of the drawing, so a slow frame cannot end the drag.
// On release, restore the full sheet without waiting for the timer.
let panTimer;
function previewPan(redraw){
 clearTimeout(panTimer?.id);
 panTimer={redraw}
}
function panDrawn(){
 if(panTimer&&!panTimer.id)panTimer.id=setTimeout(settlePan,100)
}
function settlePan(){
 if(!panTimer)return;
 const {redraw,id}=panTimer;
 panTimer=null;
 clearTimeout(id);
 redraw()
}
// Centre places the number in the middle. Keep the ground point at the
// other end of its leader fixed through subsequent button and key steps.
// Start from the requested camera so rapid steps compose during animation.
let zoomAnchor=null;
function zoomPosition(start,z,pointer){
 if(pointer||z===1)zoomAnchor=null;
 if(zoomAnchor){
  const [x,y]=zoomAnchor,k=start.z/z;
  return [x+(start.x-x)*k,y+(start.y-y)*k]
 }
 // Pointer offsets are in map units at the opening scale.
 const [dx,dy]=pointer||[0,0],k=1/start.z-1/z;
 return [start.x+dx*k,start.y+dy*k]
}
function local(e){
 const box=frame.getBoundingClientRect();
 return [e.clientX-box.left,e.clientY-box.top]
}
function bindMapGestures({ready,exclude,moveTarget,threshold,cursor,camera,pan}){
 frame.addEventListener('monumentchange',()=>{zoomAnchor=null});
 let start;
 function span(){
  const [a,b]=pointers.values();
  if(!b)return {x:a[0],y:a[1],dist:0};
  return {x:(a[0]+b[0])/2,y:(a[1]+b[1])/2,dist:Math.hypot(a[0]-b[0],a[1]-b[1])}
 }
 // Re-anchor at the current camera when a finger joins or leaves a pinch.
 function anchor(){
  start=pointers.size?{...span(),...camera()}:null;
  if(!start){frame.style.cursor=cursor;settlePan()}
 }
 frame.addEventListener('pointerdown',e=>{
  if(!ready()||e.target.closest(exclude)||e.button!==0)return;
  if(!pointers.size){stopMotion();dragged=false}
  pointers.set(e.pointerId,local(e));anchor();
  if(pointers.size>1)dragged=true
 });
 moveTarget.addEventListener('pointermove',e=>{
  if(!pointers.has(e.pointerId))return;
  pointers.set(e.pointerId,local(e));
  const current=span();
  if(!dragged&&Math.hypot(start.x-current.x,start.y-current.y)<threshold)return;
  zoomAnchor=null;
  dragged=true;frame.style.cursor='grabbing';
  if(!frame.hasPointerCapture(e.pointerId))frame.setPointerCapture(e.pointerId);
  pan(start,current)
 });
 function release(e){if(pointers.delete(e.pointerId))anchor()}
 window.addEventListener('pointerup',release);
 window.addEventListener('pointercancel',release);
 window.addEventListener('blur',()=>{pointers.clear();anchor()});
 frame.addEventListener('wheel',e=>{
  if(!ready()||e.ctrlKey||e.metaKey)return;
  e.preventDefault();
  const speed=e.deltaMode===1?.038:.00165;
  stepZoom(Math.exp(-Math.min(1,Math.max(-1,e.deltaY*speed))),...local(e))
 },{passive:false});
 frame.addEventListener('dblclick',e=>{
  if(ready()&&!e.target.closest('button')&&!pinAt(e))stepZoom(zoomStep,...local(e))
 })
}

'use strict';
// A tap still follows a link or opens an illustration. Only a deliberate
// horizontal gesture takes over from the usual page controls.
{
 const narrow=matchMedia('(max-width:760px), (max-width:930px) and (orientation:portrait)');
 const noMotion=matchMedia('(prefers-reduced-motion: reduce)');
 let finger=null;
 function finishSwipe(event,cancel=false){
  if(!finger||event&&event.pointerId!==finger.id)return;
  const g=finger;finger=null;
  if(entry.hasPointerCapture(g.id))entry.releasePointerCapture(g.id);
  const dx=event?event.clientX-g.x:0,dy=event?event.clientY-g.y:0;
  const pos=within.indexOf(active),target=pos+(dx<0?1:-1);
  const commit=!cancel&&g.pane.isConnected&&pos>=0&&!!within[target]&&Math.abs(dx)>=Math.min(64,Math.max(36,entry.clientWidth*.125))&&Math.abs(dx)>Math.abs(dy)*1.55;
  const shift=g.shift||0;
  g.pane.style.transform='';
  if(commit)select(within[target],false);
  if(noMotion.matches||(!shift&&!commit)||!g.pane.isConnected&&!commit)return;
  const from=commit?-Math.sign(dx)*Math.min(76,Math.abs(dx)):shift;
  entry.querySelector('.page')?.animate([{transform:'translateX('+from+'px)',opacity:commit?.65:1},{transform:'none',opacity:1}],{duration:175,easing:'ease-out'})
 }
 entry.addEventListener('dragstart',e=>{if(finger)e.preventDefault()});
 entry.addEventListener('pointerdown',e=>{
  if(finger||!e.isPrimary){finishSwipe(null,true);return}
  if(!active||within.length<2||e.button!==0||(!narrow.matches&&e.pointerType==='mouse')||e.target.closest('nav'))return;
  const pane=entry.querySelector('.page');if(!pane)return;
  pane.getAnimations().forEach(animation=>animation.cancel());
  finger={pane,id:e.pointerId,x:e.clientX,y:e.clientY,top:pane.scrollTop}
 });
 window.addEventListener('pointermove',e=>{
  const g=finger;if(!g||e.pointerId!==g.id)return;
  const dx=e.clientX-g.x,dy=e.clientY-g.y;
  if(!g.locked){
   if(Math.max(Math.abs(dx),Math.abs(dy))<9)return;
   if(Math.abs(dy)*1.5>=Math.abs(dx)||Math.abs(g.pane.scrollTop-g.top)>2){finishSwipe(e,true);return}
   g.locked=true;entry.setPointerCapture(g.id)
  }
  if(noMotion.matches)return;
  const possible=within[within.indexOf(active)+(dx<0?1:-1)];
  g.shift=(possible?68:12)*Math.tanh(dx/135);
  g.pane.style.transform='translateX('+g.shift+'px)'
 });
 window.addEventListener('pointerup',e=>finishSwipe(e));
 window.addEventListener('pointercancel',e=>finishSwipe(e,true));
 window.addEventListener('blur',()=>finishSwipe(null,true))
}

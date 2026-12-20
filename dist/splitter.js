'use strict';
// Move the grid with the pointer. Keep the current sheet in proportion
// until the last resize, then lay out names and pins at the new dimensions.
function observeMapResize(measure,extras=[],changed=()=>false){
 const grip=$('#splitter'),sheetLayer=$('.map-sheet');
 let timer;
 function finish(){
  clearTimeout(timer);timer=0;
  sheetLayer.removeAttribute('style');
  if(w!==frame.clientWidth||h!==frame.clientHeight||changed())measure()
 }
 function preview(){
  clearTimeout(timer);timer=0;
  const width=frame.clientWidth,height=frame.clientHeight;
  if(w===width&&h===height){
   sheetLayer.removeAttribute('style');
   if(!changed())return
  }else{
   hideTip();
   const fit=Math.min(width/w,height/h);
   const dx=(width-w*fit)/2,dy=(height-h*fit)/2;
   sheetLayer.style.cssText='width:'+w+'px;height:'+h+'px;transform:translate('+dx+'px,'+dy+'px) scale('+fit+')'
  }
  if(!grip.classList.contains('moving'))timer=setTimeout(finish,100)
 }
 const observer=new ResizeObserver(preview);
 for(const el of [frame,...extras])observer.observe(el);
 grip.addEventListener('splitend',preview);
 // A map gesture immediately after a resize must use the new projection.
 for(const type of ['pointerdown','wheel','keydown']){
  frame.addEventListener(type,()=>{if(timer)finish()},{capture:true,passive:true})
 }
}
(()=>{
 const root=panel.parentElement,grip=document.createElement('div');
 grip.id='splitter';grip.tabIndex=0;
 grip.setAttribute('role','separator');
 grip.setAttribute('aria-label','Resize index and map');
 grip.setAttribute('aria-controls','panel map');
 grip.title='Drag to resize · Double-click to reset';
 grip.setAttribute('aria-description','Drag or use arrow keys. Double-tap or press Enter to reset.');
 panel.append(grip);

 // Keep a proportion for each layout within the current tab. Clamping on
 // rotation or while the on-screen keyboard is open never replaces it.
 const sizes={};
 let stacked,total,min,max,key,drag,tap;
 const size=()=>stacked?panel.offsetHeight:panel.offsetWidth;
 const clamp=n=>Math.max(min,Math.min(max,n));
 const percent=n=>Math.round(n/total*100);
 function describe(value){
  const amount=percent(value);
  grip.setAttribute('aria-valuenow',amount);
  grip.setAttribute('aria-valuetext','Index '+amount+'%, map '+(100-amount)+'%')
 }
 function apply(value){
  if(value==null)root.style.removeProperty('--split');
  else root.style.setProperty('--split',Math.round(stacked?total-value:value)+'px');
  describe(value??size())
 }
 function anchor(){
  // Keep the same row at the top when wrapping changes the list height.
  const top=list.getBoundingClientRect().top;
  const first=!index.hidden&&list.scrollTop>0&&within.find(s=>s.row.getBoundingClientRect().bottom>top);
  const offset=first&&first.row.getBoundingClientRect().top-top;
  return ()=>{if(first)list.scrollTop+=first.row.getBoundingClientRect().top-list.getBoundingClientRect().top-offset}
 }
 function commit(value,restoreRow=anchor()){
  const ratio=value==null?null:clamp(value)/total;
  sizes[key]=ratio;
  try{
   if(ratio==null)sessionStorage.removeItem(key);
   else sessionStorage.setItem(key,ratio)
  }catch{}
  apply(ratio==null?null:ratio*total);
  restoreRow()
 }
 function layout(){
  cancel();tap=null;
  stacked=getComputedStyle(root).getPropertyValue('--stacked').trim()==='1';
  total=stacked?root.clientHeight:root.clientWidth;
  const short=root.clientHeight<=540;
  min=stacked?210:short?240:280;
  max=Math.max(min,stacked?total-230:Math.min(700,total-(short?240:320)));
  grip.setAttribute('aria-orientation',stacked?'horizontal':'vertical');
  grip.setAttribute('aria-valuemin',percent(min));
  grip.setAttribute('aria-valuemax',percent(max));
  key='atlas.split.'+(stacked?'rows':'columns');
  if(!(key in sizes)){
   let n;try{n=Number(sessionStorage.getItem(key))}catch{}
   sizes[key]=n>0&&n<1?n:null
  }
  const ratio=sizes[key];
  apply(ratio==null?null:clamp(total*ratio))
 }
 function end(save){
  const {id,next,original,restoreRow}=drag;drag=null;
  grip.classList.remove('moving');
  if(grip.hasPointerCapture(id))grip.releasePointerCapture(id);
  if(next==null)return;
  if(save)commit(next,restoreRow);
  else{
   root.style.setProperty('--split',original);
   describe(size());restoreRow()
  }
  grip.dispatchEvent(new Event('splitend'))
 }
 function cancel(){if(drag)end(false)}
 const coordinate=e=>stacked?-e.clientY:e.clientX;
 grip.addEventListener('pointerdown',e=>{
  if(!e.isPrimary||e.button!==0||drag)return;
  e.preventDefault();hideTip();grip.focus({preventScroll:true});
  grip.setPointerCapture(e.pointerId);
  drag={id:e.pointerId,start:coordinate(e),size:size(),restoreRow:anchor(),
        original:root.style.getPropertyValue('--split')}
 });
 function slide(e){
  if(!drag||e.pointerId!==drag.id)return;
  const delta=coordinate(e)-drag.start;
  if(drag.next==null&&Math.abs(delta)<3)return;
  drag.next=clamp(drag.size+delta);
  grip.classList.add('moving');
  apply(drag.next)
 }
 grip.addEventListener('pointermove',slide);
 grip.addEventListener('pointerup',e=>{
  if(!drag||e.pointerId!==drag.id)return;
  slide(e);
  const {next}=drag;end(true);
  if(next!=null){tap=null;return}
  if(tap&&e.timeStamp-tap.time<400&&Math.hypot(e.clientX-tap.x,e.clientY-tap.y)<18){
   tap=null;commit(null)
  }else tap={time:e.timeStamp,x:e.clientX,y:e.clientY}
 });
 for(const event of ['lostpointercapture','pointercancel'])grip.addEventListener(event,cancel);
 window.addEventListener('blur',cancel);
 grip.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey)return;
  const step=e.shiftKey?48:12;
  const byKey=stacked?{ArrowUp:step,ArrowDown:-step}:{ArrowRight:step,ArrowLeft:-step};
  if(drag&&e.key==='Escape')cancel();
  else if(drag)return;
  else if(e.key==='Enter')commit(null);
  else if(e.key==='Home'||e.key==='End')commit(e.key==='Home'?min:max);
  else if(byKey[e.key])commit(size()+byKey[e.key]);
  else return;
  e.stopPropagation();e.preventDefault()
 });
 layout();new ResizeObserver(layout).observe(root)
})();

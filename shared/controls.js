'use strict';
$('#about').onclick=()=>{$('#info').showModal();$('.inside').scrollTop=0};
document.querySelectorAll('dialog').forEach(d=>{
 d.querySelector('.close')?.addEventListener('click',()=>d.close());
 d.addEventListener('click',e=>{if(e.target===d)d.close()})
});
document.addEventListener('keydown',e=>{
 if(e.ctrlKey||e.metaKey||e.altKey||document.querySelector('dialog[open]'))return;
 if(e.key==='Escape'){if(active)back();else if(search.value){search.value='';applyFilter()}return}
 if(e.target!==frame||!frame.hasAttribute('data-ready'))return;
 if(e.key==='+'||e.key==='=')stepZoom(zoomStep);
 else if(e.key==='-')stepZoom(1/zoomStep);
 else if(e.key==='0')restore();
 else if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){
  zoomAnchor=null;panArrow(e.key);
 }else return;
 e.preventDefault()
});
const skipMap=node('button','skipMap',index);
index.prepend(skipMap);
skipMap.textContent='Skip to map';
skipMap.onclick=()=>frame.focus({preventScroll:true});
const filters=document.querySelectorAll('.filters button');
function setFilter(value){
 tradition=value;
 filters.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.f===value)));
 applyFilter()
}
filters.forEach(btn=>btn.addEventListener('click',()=>{
 if(tradition==='all'&&btn.dataset.f==='all')return;
 setFilter(tradition===btn.dataset.f?'all':btn.dataset.f)
}));
search.addEventListener('input',applyFilter);
search.addEventListener('keydown',e=>{
 if(e.key!=='Enter'||e.isComposing)return;
 // Selecting focuses the back button. Do not activate it with this same key.
 e.preventDefault();
 if(within.length)chooseSite(within[0],search,true);
 else list.querySelector('.place')?.click()
});
// Only a history traversal may restore the departed index. A reload or
// a newly opened URL starts with its own explicit view and default filters.
const returning=performance.getEntriesByType('navigation')[0]?.type==='back_forward'
 ?history.state?.atlasIndex:null;
initPins();placeholder();
if(returning){
 search.value=returning.query;setFilter(returning.filter);
 list.scrollTop=returning.top
}else applyFilter();
// The reader has everything it needs before the larger map scripts arrive.
openFragment();
window.addEventListener('hashchange',openFragment);
panel.dataset.ready='';
syncEdges(list);
window.addEventListener('pagehide',()=>{
 if(active)return;
 const atlasIndex={query:search.value,filter:tradition,top:list.scrollTop,view:frame.hasAttribute('data-ready')?saveCamera():returning?.view};
 history.replaceState({atlasIndex},'')
});

$('#plus').onclick=()=>stepZoom(zoomStep);
$('#minus').onclick=()=>stepZoom(1/zoomStep);
$('#home').onclick=()=>restore();
function zoomStatus(z,max,target=''){
 const status=$('#zoomLevel'),label=(z>=10?Math.round(z):+z.toFixed(1))+'×';
 if(status.textContent!==label)status.textContent=label;
 const name=(target?target+' zoom':'Zoom')+' '+label;
 if(status.getAttribute('aria-label')!==name)status.setAttribute('aria-label',name);
 $('#plus').toggleAttribute('disabled',z>=max);
 $('#minus').toggleAttribute('disabled',z<=1)
}
for(const btn of document.querySelectorAll('.zoom button,#region')){
 const hint=()=>{hideTip();btn.classList.add('hint')};
 const clear=()=>btn.classList.remove('hint');
 btn.addEventListener('focus',()=>{if(btn.matches(':focus-visible'))hint()});
 btn.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')hint()});
 btn.addEventListener('pointerleave',clear);
 btn.addEventListener('blur',clear);
 btn.addEventListener('pointerdown',e=>{
  if(e.pointerType==='touch'){hint();setTimeout(clear,1100)}
 })
}

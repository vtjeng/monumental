'use strict';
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
  panArrow(e.key);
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
initPins();placeholder();applyFilter();

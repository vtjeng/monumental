'use strict';
const list=$('#list'),panel=$('#panel'),index=$('#index'),entry=$('#entry'),tip=$('#tip'),search=$('#search');
// If the map data is cached, give the index a chance to paint before
// starting the most expensive drawing work.
const firstPage=new Promise(resolve=>requestAnimationFrame(()=>setTimeout(resolve,0)));
let tradition='all',lastFocus=null,scrollTopBefore=0,rowOffset=null;
const icon=name=>'<svg aria-hidden="true"><use href="#'+name+'"/></svg>';
const formLabel=s=>s.num+'. '+s.name+', '+s.town+', '+faiths[s.faith];
const node=(tag,cls,parent)=>{const el=document.createElement(tag);el.className=cls;parent.append(el);return el};
let tipClose=0,pointedPin=null;
const pinAvailable=s=>!s.button.hidden&&!s.button.inert;
function showTip(s,mouseTarget=null){
 dismissTip();
 if(!frame.hasAttribute('data-ready')||frame.hasAttribute('data-resizing'))return;
 const m=markers.find(m=>m.s===s);if(!m||!pinAvailable(s))return;
 hover=s;s.button.classList.add('hot');s.row.classList.add('hot');
 const t=s.town+' · '+faithMark(s.faith)+faiths[s.faith];
 tip.innerHTML='<strong>'+s.name+'</strong><em>'+t+'</em>';tip.classList.toggle('mouse-tip',!!mouseTarget);tip.hidden=false;
 // A riverside inscription may sit above or below its anchor.
 const pin=s.button.getBoundingClientRect(),top=frame.getBoundingClientRect().top;
 const x=Math.max(20,Math.min(w-tip.offsetWidth-20,m.X-tip.offsetWidth/2)),y=pin.top-top-tip.offsetHeight-10;
 tip.style.left=x+'px';tip.style.top=(y<20?pin.bottom-top+12:y)+'px';
 tip.classList.add('visible')
}
function hideTip(){
 pointPin(null);
 dismissTip()
}
function dismissTip(){
 clearTimeout(tipClose);
 if(!hover)return;
 tip.hidden=true;tip.classList.remove('visible');
 hover.button.classList.remove('hot');hover.row.classList.remove('hot');hover=null
}
// Let a brief excursion reverse the fade without measuring or moving the tip.
function queueTip(s,target){
 if(hover===s){clearTimeout(tipClose);tip.classList.add('visible');return}
 showTip(s,target)
}
function leaveTip(s){
 if(hover!==s)return;
 tip.classList.remove('visible');
 tipClose=setTimeout(dismissTip,110)
}
// A stationary mouse crosses many rows during a wheel flick. Do not
// measure and place a new map tooltip for each one that flies underneath.
let listScrollTimer=0,pointedRow=null;
list.addEventListener('scroll',()=>{
 hideTip();
 clearTimeout(listScrollTimer);
 listScrollTimer=setTimeout(()=>{
  listScrollTimer=0;
  if(pointedRow&&!index.hidden&&pointedRow.row.matches(':hover')&&!pointers.size)showTip(pointedRow,pointedRow.row)
 },100)
},{passive:true});
// A bounded Voronoi cell per visible pin. Test just the pointer position
// so panning and zooming never have to rebuild any polygons.
function nearestPin(x,y,radius){
 let nearest=null,best=radius*radius;
 for(const {s,X,Y} of markers){
  const d=(X-x)**2+(Y-y)**2;
  if(d<best&&pinAvailable(s)){nearest=s;best=d}
 }
 return nearest
}
function pinAt(event){
 const touch=event.pointerType==='touch'||(!event.pointerType&&matchMedia('(pointer:coarse)').matches);
 return nearestPin(...local(event),touch?22:17)
}
function pointPin(s){
 if(s===pointedPin)return;
 if(pointedPin){
  pointedPin.button.classList.remove('near');
  leaveTip(pointedPin)
 }
 pointedPin=s;
 canvas.classList.toggle('over-pin',!!s);
 if(s){
  s.button.classList.add('near');
  queueTip(s,s.button)
 }
}
frame.addEventListener('pointermove',event=>{
 if(!frame.hasAttribute('data-ready')||event.pointerType!=='mouse'||pointers.size||typeof motion!=='undefined'&&motion)return;
 // The label and drawing can extend well beyond the anchor's hit radius.
 pointPin(event.target===canvas?pinAt(event):markers.find(m=>m.s.button===event.target)?.s??null)
});
frame.addEventListener('pointerleave',()=>pointPin(null));
function chooseSite(s,source,keyboard){
 if(active===s){back();return}
 if(!active)lastFocus=source;
 select(s,keyboard,source===s.button?'':search.value)
}
// Native buttons handle the visible disks and keyboard activation.
frame.addEventListener('click',event=>{
 if(!frame.hasAttribute('data-ready')||dragged||!event.detail||event.target!==canvas&&event.target!==frame)return;
 const s=pinAt(event);
 if(s)chooseSite(s,s.button,false)
});
function initPins(){
 const container=$('#markers');
 for(const s of sites){
  let el=s.button=node('button','pin',container);
  el.dataset.f=s.faith;el.dataset.rank=s.num;el.setAttribute('aria-label',formLabel(s));el.setAttribute('aria-pressed','false');el.textContent=s.num;
  let li=node('div','',list);li.setAttribute('role','listitem');
  const row=s.row=node('button','row',li);
  row.dataset.f=s.faith;row.setAttribute('aria-label',formLabel(s));row.innerHTML='<span class="number">'+s.num+'</span><span><strong>'+s.name+'</strong><em>'+s.town+' · '+s.state+'</em></span>';
  row.addEventListener('pointerenter',evt=>{
   if(evt.pointerType!=='mouse'||pointers.size)return;
   pointedRow=s;
   if(!listScrollTimer)queueTip(s,row)
  });
  row.addEventListener('pointerleave',evt=>{
   if(evt.pointerType!=='mouse')return;
   pointedRow=null;leaveTip(s)
  });
  for(const e of [el,row]){
   e.addEventListener('focus',()=>{if(e.matches(':focus-visible'))showTip(s)});
   e.addEventListener('blur',hideTip);
   e.addEventListener('click',event=>{
    if(e===el&&event.detail>0&&dragged)return;
    chooseSite(s,e,event.detail===0);
   });
  }
 }
}
// Strip Latin accents but keep non-Latin letters and vowel marks.
function withoutAccents(text){
 return text.normalize('NFD').replace(/[\u0300-\u036f]/g,'')
}
function normal(text){
 return withoutAccents(text.toLowerCase()).replace(/[^\p{L}\p{M}\p{N}]+/gu,' ').trim()
}
// Compact each field separately. Joining "Kyoto" and "Kyoto" first
// would produce a spurious match for "Tokyo" across the boundary.
const catalogue=new Map(sites.map(s=>{
 const titles=[s.name,...(s.titles||[])].map(normal);
 const fields=titles.concat([s.town,s.state,s.period,s.alias,faiths[s.faith],s.keywords].filter(Boolean).map(normal));
 return [s,{titles,words:fields.join(' ').split(' '),compact:fields.map(f=>f.replaceAll(' ','')).join(' ')}]
}));
const placeNames=new Set(sites.flatMap(s=>[normal(s.town),normal(s.state)]));
function matchesQuery(query){
 if(!query.trim())return ()=>true;
 const q=normal(query);
 if(!q)return ()=>false;
 if(/^\d+$/.test(q))return s=>s.num===Number(q);
 // Whole place names like Uji must not match every -ū-ji ending.
 const terms=q.split(' '),exact=terms.filter(term=>placeNames.has(term)||/^\d+$/.test(term));
 return s=>{
  const {words,compact}=catalogue.get(s);
  return exact.every(term=>words.includes(term))&&terms.every(term=>compact.includes(term))
 }
}
let promoted=null;
function applyFilter(){
 hideTip();
 const match=matchesQuery(search.value);
 within=sites.filter(s=>{
  const show=(tradition==='all'||s.faith===tradition)&&match(s);
  s.row.parentElement.hidden=!show;return show;
 });
 // Put exact site and building titles ahead of loose matches such as
 // the separate syllables of Tō-ji. Tab, Enter and paging follow suit.
 const q=normal(search.value);
 const hit=q&&within.find(s=>catalogue.get(s).titles.includes(q));
 if(promoted){
  const next=sites[sites.indexOf(promoted)+1];
  list.insertBefore(promoted.row.parentElement,next?.row.parentElement??null);
  promoted=null
 }
 if(hit&&hit!==within[0]){
  within.splice(within.indexOf(hit),1);
  within.unshift(hit);
  list.prepend(hit.row.parentElement);
  promoted=hit
 }
 $('#count').textContent=within.length===sites.length?'1–'+sites.length:within.length+' of '+sites.length;
 list.querySelector('.empty')?.remove();
 if(!within.length){
  const box=node('div','empty',list);
  box.innerHTML='No matching monuments.<br><button>Clear filters</button>';
  box.querySelector('button').onclick=()=>{search.value='';setFilter('all');search.focus({preventScroll:true})};
 }
 offerPlace();
 if(within.length===1){
  const s=within[0];
  s.row.after(showResult);
  showResult.innerHTML=icon('locate')+'Show '+s.num+' on map';
  showResult.setAttribute('aria-label','Show '+s.num+' on map, '+s.name)
 }
 list.scrollTop=0;syncEdges(list);if(frame.hasAttribute('data-ready'))draw();
}
// Map locations are separate from ranked entries. Only navigate on request.
function offerPlace(){
 list.querySelector('.place')?.remove();
 // Keep the map shortcut when a place also has several index entries.
 const box=list.querySelector('.empty')||list,q=normal(search.value);
 if(within.length===1||!q||!frame.hasAttribute('data-ready'))return;
 const place=findPlace(q);
 if(!place)return;
 const button=node('button','place',box);
 button.textContent='Show '+place.name+' on map';
 button.onclick=()=>{showPlace(place);frame.focus({preventScroll:true})};
 box.prepend(button)
}
// Leave the header and paging controls mounted. Only the reading surface
// is replaced, so a delayed image can never displace the controls.
entry.innerHTML='<nav><button id="back">'+icon('book')+'Ranked index</button>'+
 '<button id="centre" aria-controls="map">'+icon('locate')+'<span><span class="action">Centre</span><span class="suffix"> on map</span></span></button>'+
 '<button class="close" aria-label="Close details">'+icon('closeIcon')+'</button></nav>'+
 '<div class="page"></div><div class="paging"><button id="prev">Previous</button><span aria-live="polite" aria-atomic="true"></span><button id="next">Next</button></div>';
const centreButton=$('#centre'),showResult=document.createElement('button');
centreButton.onclick=()=>centreOnSite();
showResult.id='showResult';showResult.hidden=true;
showResult.onclick=()=>{
 const s=within[0];
 lastFocus=s.row;select(s,true);centreOnSite()
};
const centreAction=centreButton.querySelector('.action');
// Pin visibility follows the drawing, including pans and changes of layout.
function syncLocation(){
 if(active){
  const visible=pinAvailable(active);
  const label=visible?'Centre':'Show '+active.num;
  if(centreAction.textContent!==label)centreAction.textContent=label;
  const name=visible?'Centre on map':label+' on map, '+active.name;
  if(centreButton.getAttribute('aria-label')!==name)centreButton.setAttribute('aria-label',name)
 }
 const hide=!!active||within.length!==1||pinAvailable(within[0]);
 if(showResult.hidden!==hide)showResult.hidden=hide
}
frame.addEventListener('monumentchange',syncLocation);
const previous=$('#prev'),next=$('#next');
$('#entry .close').onclick=()=>back(true);
$('#back').onclick=()=>back();
function stepEntry(by){
 const destination=within[within.indexOf(active)+by];
 if(destination)select(destination)
}
previous.onclick=()=>stepEntry(-1);
next.onclick=()=>stepEntry(1);
function syncEdges(el){
 const y=el.scrollTop,above=y>1,below=el.scrollHeight-el.clientHeight-y>1;
 if(el.classList.contains('more-above')!==above)el.classList.toggle('more-above',above);
 if(el.classList.contains('more-below')!==below)el.classList.toggle('more-below',below)
}
const edges=new ResizeObserver(records=>records.forEach(r=>syncEdges(r.target)));
function watchScroll(el){
 edges.observe(el);
 el.addEventListener('scroll',()=>syncEdges(el),{passive:true})
}
watchScroll(list);
new ResizeObserver(()=>{if(!index.hidden)placeholder()}).observe(search);
function select(s,focus=false,query=''){
 if(frame.hasAttribute('data-ready'))stopMotion();
 hideTip();
 const opening=!active;
 if(opening){
  scrollTopBefore=list.scrollTop;
  rowOffset=lastFocus?.classList.contains('row')?lastFocus.getBoundingClientRect().top-list.getBoundingClientRect().top:null
 }
 if(active){active.button.classList.remove('on');active.button.setAttribute('aria-pressed','false')}
 active=s;s.button.classList.add('on');s.button.setAttribute('aria-pressed','true');
 const pos=within.indexOf(s);
 const photos='https://commons.wikimedia.org/wiki/Special:MediaSearch?type=image&search='+encodeURIComponent(s.alias);
 const title='<div class="kind" data-f="'+s.faith+'"><span class="number">'+s.num+'</span>'+faithMark(s.faith)+faiths[s.faith]+'<i></i></div><h2 id="monument">'+s.name+'</h2><div class="location">'+s.town+' · '+s.state+'</div>';
 const dates='<div class="dates"><strong>'+s.date+'</strong><span>'+s.period+'</span></div>';
 const links='<div class="links"><a href="'+s.url+'" target="_blank" rel="noopener">'+s.sourceName+'</a><a href="'+photos+'" target="_blank" rel="noopener">Photographs</a></div><span class="coords">'+Math.abs(s.lat).toFixed(4)+'° '+(s.lat<0?'S':'N')+' &nbsp; '+Math.abs(s.lon).toFixed(4)+'° '+(s.lon<0?'W':'E')+'</span>';
 const old=$('#entry .page'),pane=document.createElement('div');
 pane.className='page';pane.tabIndex=0;pane.setAttribute('aria-labelledby','monument');
 pane.innerHTML=title+dates+'<div class="notes"><div><p>'+s.why+'</p>'+(s.look?'<h3>What to look for</h3><p>'+s.look+'</p>':'')+'</div></div>'+links;
 if(typeof shareEntry==="function")shareEntry(s,pane);
 const focused=document.activeElement,wasReading=old.contains(focused);
 edges.unobserve(old);old.replaceWith(pane);
 addPlate(pane.querySelector('.notes'),s,{onReady:()=>{
  if(active===s)warmPlates([within[pos-1],within[pos+1]])
 }});
 previous.disabled=pos===0;next.disabled=pos===within.length-1;
 $('.paging span').textContent=(pos+1)+' of '+within.length;
 index.hidden=true;entry.hidden=false;
 frame.dispatchEvent(new CustomEvent('monumentchange',{detail:{query}}));
 watchScroll(pane);syncEdges(pane);
 if(focus&&opening)$('#back').focus({preventScroll:true});
 else if(wasReading)pane.focus({preventScroll:true});
 else if(focused===previous&&previous.disabled&&!next.disabled)next.focus({preventScroll:true});
 else if(focused===next&&next.disabled&&!previous.disabled)previous.focus({preventScroll:true})
}
function back(keepView=false){
 if(!active)return;hideTip();
 active.button.classList.remove('on');active.button.setAttribute('aria-pressed','false');active=null;
 if(typeof shareEntry==="function")shareEntry(null);
 entry.hidden=true;index.hidden=false;list.scrollTop=scrollTopBefore;
 frame.dispatchEvent(new CustomEvent('monumentchange',{detail:{keepView}}));
 if(rowOffset!==null&&lastFocus?.getClientRects().length){
  const top=Math.min(rowOffset,Math.max(0,list.clientHeight-lastFocus.offsetHeight));
  list.scrollTop+=lastFocus.getBoundingClientRect().top-list.getBoundingClientRect().top-top
 }
 placeholder();syncEdges(list);
 if(lastFocus?.getClientRects().length&&!lastFocus.inert)lastFocus.focus({preventScroll:true});
 else search.focus({preventScroll:true})
}
function placeholder(){
 const em=parseFloat(getComputedStyle(search).fontSize);
 search.placeholder=search.clientWidth<11.6*em?'Search':'Find a monument or place'
}

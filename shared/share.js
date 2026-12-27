'use strict';
// The monument identity survives changes of rank. Keep the old photographic
// links working, and leave explicit map view parameters local to that view.
function monumentHash(s){
 if(s.slug)return '#'+s.slug;
 return '#'+(s.town.split(' · ')[0]+' '+s.name).toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/-$/,'')
}
const entriesByHash=new Map(sites.map(s=>[monumentHash(s),s]));
const notice=$('#notice');
let noticeTimer;
function shareEntry(s,pane){
 const hash=s?monumentHash(s):'';
 // One history entry for the reader. Paging changes the current entry.
 if(hash&&!location.hash)history.pushState({reader:true},'',hash);
 else if(!hash&&history.state?.reader&&location.hash)history.back();
 else if(hash!==location.hash&&!(s&&location.hash==='#plate-'+s.num))history.replaceState(history.state,'',location.pathname+location.search+hash);
 clearTimeout(noticeTimer);notice.textContent='';
 if(!s)return;
 const button=node('button','copyLink',pane.querySelector('.kind'));
 button.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 14 6-6M8 10l-3 3a4.3 4.3 0 0 0 6 6l3-3M16 14l3-3a4.3 4.3 0 0 0-6-6l-3 3"/></svg>Copy link';
 button.onclick=async()=>{
  const url=location.origin+location.pathname+hash;
  try{
   await navigator.clipboard.writeText(url);
   if(!button.isConnected||active!==s)return;
   clearTimeout(noticeTimer);
   notice.textContent='Link copied';
   noticeTimer=setTimeout(()=>notice.textContent='',1900)
  }catch{
   if(!button.isConnected||active!==s)return;
   const dialog=$('#manual'),field=dialog.querySelector('input');
   field.value=url;dialog.showModal();field.select()
  }
 }
}
function openFragment(){
 const rank=Number(location.hash.match(/^#plate-(\d+)$/)?.[1]);
 const photo=photographs[rank],s=photo?sites[rank-1]:entriesByHash.get(location.hash);
 if($('#print').open)$('#print').close();
 if(!s){
  if(active)back();
  if(location.hash)history.replaceState(null,'',location.pathname+location.search);
  return
 }
 if(!within.includes(s)){
  search.value='';setFilter('all')
 }
 if(!active&&!lastFocus)lastFocus=s.button;
 if(s!==active)select(s,history.state?.reader===true);
 if(photo)enlarge(illustration(s),entry.querySelector('.plate img'))
}

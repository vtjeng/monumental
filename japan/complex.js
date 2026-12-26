'use strict';
const guide=$('#complex'),planBox=$('#plan'),planKey=$('.plan-key');
const buildingSheet=new Image();

function buildingName(site,i){
 return site.buildings[i][0].slice(site.name.length).replace(/^,? /,'')
}
function buildingRow(site,i,list){
 const button=node('button','building-row',list);
 node('span','seal',button).textContent=i+1;
 node('span','',button).textContent=buildingName(site,i);
 return button
}
function showBuildings(){
 if(!active)return;
 const site=active;
 const link=$('#entry .links a:last-child');
 link.href='https://commons.wikimedia.org/wiki/Special:MediaSearch?type=image&search='+encodeURIComponent(site.name);
 if(site.buildings.length<2)return;
 const box=node('section','buildings',$('#entry .notes'));
 node('h3','',box).textContent='Explore the buildings';
 site.buildings.forEach((_,i)=>{
  const button=buildingRow(site,i,box);
  button.setAttribute('aria-haspopup','dialog');
  button.onclick=()=>{
   history.pushState({complex:site.slug,building:i},'');
   openGuide(site,i)
  }
 })
}

// The guide sits above the atlas. A single Back closes it, even after
// several comparisons. The reader and map beneath it never move.
guide.addEventListener('close',()=>{
 if(!guide.open&&history.state?.complex)history.back()
});
function restoreGuide(){
 const {complex,building}=history.state||{};
 if(!complex){
  if(guide.open){$('#print').close();guide.close()}
  return
 }
 const site=sites.find(s=>s.slug===complex);
 if(!site||!complexes[site.num]?.[building]||guide.open)return;
 if(active!==site)select(site);
 openGuide(site,building)
}
window.addEventListener('popstate',restoreGuide);
window.addEventListener('pageshow',restoreGuide);

function buildingPage(site,i){
 const {photo,label,note}=complexes[site.num][i];
 const page=node('article','',$('.building-detail'));
 const title=node('h2','building-name',page);
 node('span','seal',title).textContent=i+1;
 node('span','',title).textContent=buildingName(site,i);
 const jp=node('span','',title);
 jp.lang='ja';jp.textContent=label;
 const box=node('div','building-photo',page);
 const ref=buildingPhotos[photo]||photographs[photo];
 const file=(buildingPhotos[photo]?'building-':'photo-')+photo+'.webp';
 renderPlate(box,{ref,width:ref.width,height:ref.height,caption:site.buildings[i][0],
  small:'plates/small/'+file,src:'plates/'+file});
 node('p','',page).textContent=note;
 return page
}

function openGuide(site,index){
 const items=complexes[site.num];
 $('#complexName').textContent=site.name;
 $('.complex-heading span').textContent=site.jp;
 planBox.querySelectorAll('button').forEach(el=>el.remove());
 planKey.replaceChildren();
 // Stack the pages in one grid. The longest heading, credit and note
 // reserve room for every selection, including while images load.
 $('.building-detail').replaceChildren();
 const pages=items.map((_,i)=>buildingPage(site,i));
 const controls=items.map(({x,y},i)=>{
  const mark=node('button','building-mark',planBox);
  mark.setAttribute('aria-label',buildingName(site,i));
  mark.style.left=x+'%';mark.style.top=y+'%';
  node('canvas','',mark);
  node('span','seal',mark).textContent=i+1;
  const row=buildingRow(site,i,planKey);
  for(const button of [mark,row]){
   button.onclick=()=>choose(i);
   button.onkeydown=e=>{
    if(e.altKey||e.metaKey||e.ctrlKey)return;
    const step={ArrowUp:-1,ArrowLeft:-1,ArrowDown:1,ArrowRight:1}[e.key];
    if(!step)return;
    e.preventDefault();
    const next=(i+step+items.length)%items.length;
    choose(next);
    controls[next][button===row?1:0].focus({preventScroll:true})
   }
  }
  return [mark,row]
 });
 function choose(i){
  if(history.state.building!==i)history.replaceState({...history.state,building:i},'');
  controls.forEach((pair,j)=>{
   pages[j].inert=i!==j;
   for(const el of pair)el.setAttribute('aria-pressed',i===j)
  });
 }
 choose(index);
 guide.showModal();
 $('.complex-body').scrollTop=0;
 // The reader works while the atlas is loading. Keep its key operable
 // even if one of the illustration sheets has not arrived yet.
 function illustrate(){
  if(!controls[0][0].isConnected)return;
  const paper=planBox.querySelector('canvas');
  paper.width=1050;paper.height=750;
  const bg=paper.getContext('2d');
  bg.fillStyle=grain;bg.fillRect(0,0,1050,750);
  items.forEach(({photo,label},i)=>{
   const extra=buildingPhotos[photo];
   const sheet=extra?buildingSheet:portraits;
   const drawing=extra?extra.drawing:site.drawing;
   const canvas=controls[i][0].querySelector('canvas');
   canvas.width=360;canvas.height=240;
   const pen=canvas.getContext('2d');
   const scale=Math.min(264/drawing[2],228/drawing[3]);
   const width=drawing[2]*scale,height=drawing[3]*scale;
   if(sheet.naturalWidth)pen.drawImage(sheet,...drawing,138-width/2,120-height/2,width,height);
   pen.translate(312,120);
   oval(pen,39,104,washes[site.faith],brush(photo));
   write(pen,label,Math.min(58,186/label.length),photo)
  })
 }
 if(!buildingSheet.src)buildingSheet.src='buildings.webp';
 Promise.allSettled([document.fonts.load('24px Brush'),portraits.decode(),buildingSheet.decode()]).then(illustrate)
}

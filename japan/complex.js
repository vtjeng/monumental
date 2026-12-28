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
function showBuildings(query=''){
 if(!active)return;
 const site=active;
 const link=$('#entry .links a:last-child');
 link.href='https://commons.wikimedia.org/wiki/Special:MediaSearch?type=image&search='+encodeURIComponent(site.name);
 if(site.buildings.length<2)return;
 const box=node('section','buildings',$('#entry .notes'));
 node('h3','',box).textContent='Explore the buildings';
 const title=normal(query);
 site.buildings.forEach(([name,jp],i)=>{
  const button=buildingRow(site,i,box);
  button.setAttribute('aria-haspopup','dialog');
  button.onclick=()=>{
   history.pushState({complex:site.slug,building:i},'');
   openGuide(site,i)
  }
  // An exact building search should land on its own photograph.
  // A place, a rank or an ordinary visit still opens the whole site.
  if(title&&[name,jp,buildingName(site,i),complexes[site.num][i].label].some(text=>normal(text)===title)){
   button.click()
  }
 })
}

// The guide sits above the atlas. A single Back closes it, even after
// several comparisons. The reader and map beneath it never move.
guide.addEventListener('close',()=>{
 if(!guide.open&&history.state?.complex)history.back()
});
// A photograph opened inside a guide has its own Back step. Keep the
// parent entry's hash so the general reader doesn't replace the page.
const buildingViewer=$('#print');
buildingViewer.addEventListener('beforetoggle',event=>{
 if(event.newState==='open'&&guide.open&&!history.state?.buildingPhoto){
  history.pushState({...history.state,buildingPhoto:true},'')
 }
});
buildingViewer.addEventListener('close',()=>{
 if(!buildingViewer.open&&history.state?.buildingPhoto)history.back()
});
function restoreGuide(){
 const {complex,building,buildingPhoto}=history.state||{};
 if(!complex){
  if(guide.open){buildingViewer.close();guide.close()}
  return
 }
 const site=sites.find(s=>s.slug===complex);
 if(!site||!complexes[site.num]?.[building])return;
 if(active!==site)select(site);
 if(!guide.open)openGuide(site,building);
 if(!buildingPhoto)buildingViewer.close();
 else if(!buildingViewer.open)guide.querySelector('article:not([inert]) .plate').click()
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
  small:'plates/small/'+file,src:'plates/'+file},{onReady:()=>{
   if(history.state?.buildingPhoto&&history.state.building===i&&!buildingViewer.open)restoreGuide()
  }});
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
 // even if the building drawings have not arrived yet.
 function illustrate(){
  if(!controls[0][0].isConnected)return;
  const paper=planBox.querySelector('canvas');
  paper.width=1050;paper.height=750;
  const bg=paper.getContext('2d');
  bg.fillStyle=paperPattern();bg.fillRect(0,0,1050,750);
  items.forEach(({photo,label,drawing},i)=>{
   const canvas=controls[i][0].querySelector('canvas');
   canvas.width=360;canvas.height=240;
   const pen=canvas.getContext('2d');
   const scale=Math.min(264/drawing[2],228/drawing[3]);
   const width=drawing[2]*scale,height=drawing[3]*scale;
   if(buildingSheet.naturalWidth)pen.drawImage(buildingSheet,...drawing,138-width/2,120-height/2,width,height);
   pen.translate(312,120);
   oval(pen,39,104,washes[site.faith],brush(photo));
   write(pen,label,Math.min(58,186/label.length),photo)
  })
 }
 if(!buildingSheet.src)buildingSheet.src='buildings.webp';
 Promise.allSettled([document.fonts.load('24px Brush'),buildingSheet.decode()]).then(illustrate)
}

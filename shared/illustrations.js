'use strict';
// Dimensions describe the original files. The reading panel uses a common
// frame, while the enlargement respects the exact shape of each image.
const historicSizes={
 '063-a':[1000,606],'066':[839,1000],'070':[733,1000],'120':[1000,787],
 '128':[808,1000],'134-a':[1000,858],'140-c':[1000,828],'155':[719,1000],
 '222':[914,1000],'236':[1000,780],'241':[1000,856],'253':[366,1000],
 '262':[1000,986],'287':[1000,877],'335':[1000,905],'338':[480,1000],
 '344':[852,1000],'394':[736,1000],'396':[1000,820],'402':[578,1000],
 '422':[730,1000],'431':[880,1000],'444-a':[868,773],'455':[615,1000]
};
function illustration(s){
 if(s.img){
  const [width,height]=historicSizes[s.img];
  return {width,height,caption:s.caption,small:'plates/small/'+s.img+'.webp',src:'plates/'+s.img+'.jpg'}
 }
 const ref=photographs[s.num];
 if(!ref)return null;
 const {width,height,caption}=ref;
 return {width,height,caption,ref,rank:s.num,
  small:(ref.single?'plates/photo-':'plates/small/photo-')+s.num+'.webp',src:'plates/photo-'+s.num+'.webp'}
}
function sourceLink(url,text){
 const a=document.createElement('a');
 a.href=url;a.target='_blank';a.rel='noopener noreferrer';
 a.textContent=text;
 return a
}
function photoCredit(p,full){
 const credit=document.createElement('span'),ref=p.ref;
 credit.className='photo-credit';
 const photo=sourceLink(ref.url,ref.single?ref.author:ref.author==='Unknown photographer'?'Source photograph':'Photo by '+ref.author);
 const description=ref.single?'View the original image':'Original photograph on Wikimedia Commons';
 photo.setAttribute('aria-label',photo.textContent+' — '+description+' (new tab)');
 credit.append(photo,' · ',sourceLink(ref.licenseUrl,ref.license));
 if(ref.crop)credit.append(' · Cropped');
 if(full&&ref.via){
  const via=document.createElement('span');
  via.className='source-detail';via.textContent=ref.via;credit.append(via)
 }
 return credit
}
function captionFor(p,full=false){
 const caption=document.createElement('figcaption');
 caption.append(p.caption);
 if(p.ref)caption.append(photoCredit(p,full));
 else{
  const credit=document.createElement('span');
  credit.textContent='Fergusson · 1891';
  caption.append(credit)
 }
 return caption
}
// The preview and full image share a frame. Only replace a preview still
// attached to the open viewer, and only after the full image has decoded.
function enlarge(p,image){
 const dialog=document.getElementById('print');
 const figure=dialog.querySelector('figure');
 figure.className=p.ref?'photograph':'';
 dialog.style.setProperty('--ratio',p.width/p.height);
 dialog.style.setProperty('--natural',p.width+'px');
 const preview=image.cloneNode();
 preview.width=p.width;preview.height=p.height;
 const caption=captionFor(p,true);
 figure.replaceChildren(preview,caption);
 const large=new Image(p.width,p.height);
 large.alt=p.caption;large.decoding='async';
 const unavailable=()=>{
  if(preview.isConnected&&dialog.open){
   const retry=document.createElement('button');
   retry.className='retry-full';retry.textContent='Retry full size';
   retry.onclick=()=>{retry.remove();large.src=p.src};
   figure.append(retry)
  }
 };
 large.onload=async()=>{
  try{await large.decode()}catch{unavailable();return}
  if(preview.isConnected&&dialog.open)preview.replaceWith(large)
 };
 large.onerror=unavailable;
 large.src=p.src;
 dialog.setAttribute('aria-label',p.caption);
 dialog.querySelector('.close').setAttribute('aria-label',p.ref?'Close photograph':'Close illustration');
 dialog.showModal();dialog.scrollTop=0;
 if(p.rank&&window===window.top&&document.getElementById('map')){
  const hash='#plate-'+p.rank;
  const previousHash=typeof monumentHash==='function'?monumentHash(sites[p.rank-1]):'';
  if(location.hash!==hash)history.pushState({photo:true},'',hash);
  // Forward can reopen the viewer before Back's queued close arrives.
  // Keep the current handler until the viewer has actually closed.
  dialog.onclose=()=>{
   if(dialog.open)return;
   dialog.onclose=null;
   if(location.hash!==hash)return;
   if(history.state?.photo)history.back();
   else history.replaceState(null,'',location.pathname+location.search+previousHash)
  }
 }
}
function addPlate(container,site,options){
 renderPlate(container,illustration(site),options)
}
function renderPlate(container,p,{onReady,expand=true}={}){
 if(!p)return;
 const fig=document.createElement('figure');
 fig.className=p.ref?'drawing photograph':'drawing';
 const button=document.createElement('button');
 button.className='plate';button.type='button';
 const img=new Image(p.width,p.height);
 img.alt=p.caption;img.decoding='async';img.draggable=false;
 const status=document.createElement('span');
 status.className='plate-status';status.setAttribute('role','status');
 button.append(img,status);fig.append(button,captionFor(p));container.prepend(fig);
 const action=(expand?'Enlarge ':'')+(p.ref?'photograph':'archival illustration')+' — '+p.caption;
 let retries=0;
 function load(){
  button.disabled=true;
  button.dataset.state='pending';
  button.setAttribute('aria-busy','true');
  status.textContent=p.ref?'Loading photograph…':'Loading illustration…';
  button.setAttribute('aria-label',status.textContent);
  // WebKit may keep a failed image in the document cache.
  img.src=retries ? p.small+'?retry='+retries : p.small;
  retries++
 }
 function failed(){
  if(!fig.isConnected)return;
  button.dataset.state='error';button.disabled=false;
  status.textContent=(p.ref?'Photograph':'Illustration')+' unavailable. Try again';
  button.setAttribute('aria-label',status.textContent);
  button.setAttribute('aria-busy','false');
  button.onclick=load
 }
 img.onerror=failed;
 img.onload=async()=>{
  try{await img.decode()}catch{failed();return}
  if(!fig.isConnected)return;
  button.dataset.state='ready';button.disabled=!expand;
  button.setAttribute('aria-label',action);
  status.textContent='';button.setAttribute('aria-busy','false');
  button.onclick=expand?()=>enlarge(p,img):null;
  onReady?.()
 };
 load()
}
// Only preload neighbouring previews, and skip them on slow or metered links.
let nearby=new Map();
function warmPlates(items){
 const link=navigator.connection;
 if(link?.saveData||['slow-2g','2g','3g'].includes(link?.effectiveType))return;
 const next=new Map();
 for(const item of items){
  const p=item&&illustration(item);
  if(!p)continue;
  const img=nearby.get(p.small)||new Image();
  next.set(p.small,img);
  if(!img.src){img.fetchPriority='low';img.src=p.small}
 }
 nearby=next
}

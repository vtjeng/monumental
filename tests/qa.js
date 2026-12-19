// Copy qa.html and qa.js into the local static root for testing only.
// This same-origin fixture deliberately holds plate requests (including cached ones)
// across multiple paints, then completes them in a different order.
const frame=document.querySelector('iframe'),out=document.querySelector('output');
const get=q=>frame.contentDocument.querySelector(q);
const rect=q=>get(q).getBoundingClientRect();
const paint=()=>new Promise(r=>requestAnimationFrame(r));
const waitFor=async check=>{const end=performance.now()+12000;while(!check()){if(performance.now()>end)throw Error('Timed out '+check.toString());await paint()}};
const log=s=>out.textContent+=s+'\n';
const check=(ok,s)=>log((ok?'PASS  ':'FAIL  ')+s);
function size(w,h){frame.width=w;frame.height=h;document.getElementById('size').value=w;document.getElementById('dims').textContent=w+' × '+h}
document.getElementById('size').oninput=e=>size(e.target.value,frame.height);
for(const [id,w,h] of [['mobile',390,844],['short',844,390],['full',1280,840]])document.getElementById(id).onclick=()=>size(w,h);
async function at(w,h){
 size(w,h); await paint();await paint();
 await waitFor(()=>get('#map[style]')&&get('.pin'));
}
const readyImg=()=>{const i=get('.plate img');return i&&i.complete&&i.naturalWidth&&(!i.closest('[aria-busy=true]'))};
const plateBox=()=>['.plate','.notes p','.page figcaption','.page .links','.paging','#map'].flatMap(q=>{const b=rect(q);return [b.x,b.y,b.width,b.height]});
const distance=(a,b)=>Math.max(...a.map((n,i)=>Math.abs(n-b[i])));
// Two adjacent CSS subpixel layout units allow rounding in proportional image heights.
const epsilon=2/64;
async function loading(){
 out.textContent='';
 await at(1020,760);
 const win=frame.contentWindow,doc=frame.contentDocument;
 if(get('#index').hidden)get('#back').click();
 get('[data-f=all]').click();get('#search').value='';get('#search').dispatchEvent(new Event('input'));
 const html=Object.getOwnPropertyDescriptor(win.Element.prototype,'innerHTML');
 const src=Object.getOwnPropertyDescriptor(win.HTMLImageElement.prototype,'src');
 const pending=[];
 Object.defineProperty(win.HTMLImageElement.prototype,'src',{...src,set(s){pending.push([this,s])}});
 Object.defineProperty(win.Element.prototype,'innerHTML',{...html,set(s){
  html.set.call(this,typeof s==='string'?s.replace(/<img src="plates\//g,'<img data-defer="plates/'):s);
  this.querySelectorAll('img[data-defer]').forEach(img=>{pending.push([img,img.dataset.defer]);delete img.dataset.defer})
 }});
 function release(img,good=true){
  const j=pending.findIndex(([i])=>img===i);
  if(j<0)throw Error('No held request');
  const [[el,path]]=pending.splice(j,1);
  src.set.call(el,good?path:'data:image/png;base64,broken')
 }
 try{
 for(const [w,h] of [[1020,760],[390,844],[390,635],[844,390]]){
  await at(w,h);
  const old=rect('.pin[data-rank="1"]');
  get('.pin[data-rank="1"]').click();
  await paint();await paint();
  const img=get('.plate img'),start=plateBox();
  await paint();await paint();
  let max=distance(start,plateBox());
  release(img);const begin=performance.now();
  let n=0;
  do{
   await paint(); max=Math.max(max,distance(start,plateBox()));n++;
   if(performance.now()-begin>6000)throw Error('Image did not settle');
  }while(!readyImg()||n<4)
  const after=rect('.pin[data-rank="1"]');
  check(max<=epsilon,w+'×'+h+'  max movement '+max.toFixed(3)+'px');
  check(old.x===after.x&&old.y===after.y,'No camera motion');
  get('#back').click();
 }
 await at(390,790);
 const list=get('#list');
 check(list.scrollHeight>list.clientHeight,'Index overflows before scrolling');
 list.scrollTop=500;
 const scroll=list.scrollTop;
 const caller=get('.row[aria-label^="9."]');caller.focus({preventScroll:true});caller.click();
 const first=get('.plate img'),pager=get('#next');
 pager.focus();pager.click();
 const second=get('.plate img');
 get('#prev').click();
 const current=get('.plate img');
 const before=plateBox();
 release(second);release(first);
 await paint();await paint();
 check(get('.plate img')===current&&get('.plate').dataset.state==='pending','Late images cannot replace the current one');
 check(get('#next')===pager&&doc.activeElement===pager,'Paging focus retained');
 release(current,false);
 await waitFor(()=>get('.plate').dataset.state==='error');
 check(distance(before,plateBox())<=epsilon,'Error preserves layout');
 get('.plate').click();release(current);await waitFor(readyImg);
 check(distance(before,plateBox())<=epsilon,'Retry preserves layout');
 check(!!get('.page .photo-credit a'),'Photograph credited');
 const pane=get('.page');
 check(pane.scrollHeight>pane.clientHeight,'Notes overflow before scrolling');
 pane.scrollTop=pane.scrollHeight;const y=pane.scrollTop;
 check(pending.every(([,path])=>path.startsWith('plates/small/')),'Only small images requested before enlargement');
 get('.plate').click();
 const preview=get('#print img'),dialog=rect('#print');
 const photo=pending.find(([,path])=>path==='plates/photo-9.webp')?.[0];
 check(!!photo&&preview.src===current.src,'Preview visible while enlarged photograph loads');
 release(photo,false);await waitFor(()=>get('.retry-full'));
 check(get('#print img')===preview,'Preview remains on full-size failure');
 get('.retry-full').click();release(photo);
 await waitFor(()=>get('#print img')===photo);
 check(get('#print .photo-credit a').href===get('.page .photo-credit a').href,'Both captions link to the same source');
 check(distance([dialog.x,dialog.y,dialog.width,dialog.height],['x','y','width','height'].map(q=>rect('#print')[q]))<=epsilon,'Enlargement keeps its frame');
 get('#print .close').click();
 check(pane.scrollTop===y,'Enlargement preserves scroll');
 get('#back').click();
 check(list.scrollTop===scroll&&doc.activeElement===caller,'Index scroll and focus restored');
 const search=get('#search');search.value='nonsenseXYZ';search.dispatchEvent(new Event('input'));
 check(!!get('.empty')&&!get('.pin:not([hidden])'),'Empty search');
 get('.empty button').click();
 check(doc.querySelectorAll('.pin:not([hidden])').length===50,'All pins restored');
 }finally{
 Object.defineProperty(win.Element.prototype,'innerHTML',html);
 Object.defineProperty(win.HTMLImageElement.prototype,'src',src);
 }
 log('Done')
}
document.getElementById('load').onclick=()=>loading().catch(e=>log(e.stack));
async function resizeChecks(){
 out.textContent='';
 if(get('#index').hidden)get('#back').click();
 let issues=[];
 for(const [w,h] of [[320,625],[350,690],[365,700],[366,700],[375,810],[390,844],[391,844],[412,915],[430,932],[480,700],[667,375],[763,384],[844,390],[768,1024],[930,980],[931,980],[1024,768],[1120,780],[1121,780],[1220,840],[1320,830]]){
  await at(w,h);
  const ui=['#panel','.filters','#tools','.shortTitle','.subtitle','.folio'];
  const visible=q=>rect(q).height>0;
  const fails=ui.filter(q=>visible(q)&&get(q).scrollWidth>get(q).clientWidth+1);
  if(visible('.subtitle')&&rect('.subtitle').height>1.8*parseFloat(frame.contentWindow.getComputedStyle(get('.subtitle')).fontSize))fails.push('subtitle wraps');
  if(rect('#list').height<75)fails.push('list too short');
  if(rect('.search').width<73)fails.push('search too small');
  if(fails.length)issues.push([w,h,...fails].join(' '));
 }
 check(!issues.length,'21 display sizes');issues.forEach(log);
 log('Done')
}
document.getElementById('rotate').onclick=()=>resizeChecks().catch(e=>log(e.stack));
async function plates(){
 out.textContent='';await at(970,785);
 if(get('#index').hidden)get('#back').click();
 get('#search').value='';get('[data-f=all]').click();
 const buttons=[...frame.contentDocument.querySelectorAll('.row')];
 let photos=0,prints=0;
 for(const button of buttons){
  button.click();
  await waitFor(readyImg);
  const preview=get('.plate img'),source=get('.drawing .photo-credit a');
  if(!preview.src.includes('/small/'))throw Error('Large image in entry '+preview.src);
  if(!!source!==preview.src.includes('/photo-'))throw Error('Missing credit '+button.textContent);
  if(source)photos++;else prints++;
  get('.plate').click();
  await waitFor(()=>get('#print img')&&!get('#print img').src.includes('/small/'));
  const image=get('#print img');
  const expected=preview.src.replace('/small/','/').replace(/\.webp$/,source?'.webp':'.jpg');
  if(image.src!==expected)throw Error('Unexpected image '+image.src);
  if(image.naturalWidth!==Number(preview.getAttribute('width'))||image.naturalHeight!==Number(preview.getAttribute('height')))throw Error('Dimensions '+image.src);
  if(image.naturalWidth<=preview.naturalWidth)throw Error('Resolution '+image.src);
  if(get('#print .photo-credit a')?.href!==source?.href)throw Error('Source '+image.src);
  get('#print .close').click();get('#back').click();
  if((photos+prints)%10===0)log((photos+prints)+' entries decoded')
 }
 check(photos===26&&prints===24,'26 photos and 24 prints with previews and enlargements');
 log('Done')
}
document.getElementById('plates').onclick=()=>plates().catch(e=>log(e.stack));
async function photoLayouts(){
 out.textContent='';
 if(get('#index').hidden)get('#back').click();
 get('#search').value='';get('[data-f=all]').click();
 const pins=[...frame.contentDocument.querySelectorAll('.pin')];
 const errors=[];
 for(const [w,h] of [[1020,760],[320,625],[390,844],[844,390],[1280,840]]){
  await at(w,h);
  let total=0;
  for(const pin of pins){
   const before=pin.getBoundingClientRect();
   pin.click();
   const source=get('.page .photo-credit a');
   if(!source){get('#back').click();continue}
   total++;
   await waitFor(readyImg);
   get('.plate').click();
   const dialog=get('#print');
   const err=msg=>errors.push([pin.dataset.rank,w,h,msg].join(' '));
   if(!dialog.open||dialog.querySelectorAll('img').length!==1||dialog.querySelector('input'))err('Viewer');
   if(get('#print .photo-credit a')?.href!==source.href)err('Credit');
   if(dialog.scrollWidth>dialog.clientWidth+1||get('.page').scrollWidth>get('.page').clientWidth+1)err('Overflow');
   if(rect('#print img').width<90||rect('#print img').height<60)err('Size');
   get('#print .close').click();
   const after=pin.getBoundingClientRect();
   if(after.x!==before.x||after.y!==before.y)err('Map moved');
   get('#back').click()
  }
  check(total===26,w+'×'+h+' — '+total+' photographs');
 }
 check(!errors.length,'Single images, credits, sizing and fixed pins');errors.slice(0,10).forEach(log);log('Done')
}
document.getElementById('views').onclick=()=>photoLayouts().catch(e=>log(e.stack));

async function centring(){
 out.textContent='';
 const centreError=()=>{
  const m=rect('#map'),p=rect('.pin.on');
  return Math.hypot(p.x+p.width/2-m.x-get("#map").clientWidth/2,p.y+p.height/2-m.y-get("#map").clientHeight/2)
 };
 for(const [w,h] of [[1280,840],[390,844],[844,390],[320,580]]){
  await at(w,h);
  if(get('#index').hidden)get('#back').click();
  get('#home').click();await waitFor(()=>get('#minus').disabled);
  const pins=()=>Array.from(frame.contentDocument.querySelectorAll('.pin'),p=>p.style.transform).join(' ');
  const before=pins();
  get('.row').click();await paint();
  check(before===pins(),w+' index leaves camera still');
  const nav=get('#entry nav');
  check(nav.scrollWidth<=nav.clientWidth&&rect('#centre').right<=rect('#entry .close').left&&rect('#back').right<=rect('#centre').left,w+' controls fit');
  get('#centre').click();await waitFor(()=>centreError()<.1);
  const centred=pins();get('#next').click();await paint();
  check(centred===pins(),w+' paging leaves camera still');
  get('#centre').click();await waitFor(()=>centreError()<.1);
  check(!get('#entry').hidden,w+' centred both pins with notes open');
 }
 log('Done')
}
document.getElementById('centreCheck').onclick=()=>centring().catch(e=>log(e.stack));

async function wheelChecks(){
 out.textContent='';
 if(get('#index').hidden)get('#back').click();
 const win=frame.contentWindow;
 const pins=()=>Array.from(frame.contentDocument.querySelectorAll('.pin'),p=>p.hidden?'':p.style.transform).join(' ');
 for(const width of [1280,390]){
  await at(width,840);
  get('#home').click();await waitFor(()=>get('#minus').disabled);
  const map=get('#map'),box=rect('#map');
  const wheel=deltaY=>map.dispatchEvent(new win.WheelEvent('wheel',{deltaY,clientX:box.x+box.width*.38,clientY:box.y+box.height*.52,cancelable:true}));
  const before=pins();
  for(let j=0;j<6;j++)wheel(-90);
  await waitFor(()=>!get('#minus').disabled);
  for(let j=0;j<9;j++)wheel(100);
  await waitFor(()=>get('#minus').disabled);
  check(pins()===before,width+' wheel reversal returns to overview');
  wheel(-250);await waitFor(()=>!get('#minus').disabled);
  wheel(-250);
  const still=pins();
  get('.row').click();
  for(let j=0;j<5;j++)await paint();
  check(pins()===still,width+' no late camera movement after selection');
  const pane=get('.page');
  pane.scrollTop=pane.scrollHeight;await paint();
  check(pins()===still&&pane.scrollTop>0,width+' notes scroll independently');
  get('#back').click();get('#home').click();await waitFor(()=>get('#minus').disabled);
  const li=get('#list');li.scrollTop=500;await paint();
  check(li.scrollTop===500&&pins()===before,width+' list scrolls independently');
  li.scrollTop=0
 }
 log('Done')
}
document.getElementById('wheel').onclick=()=>wheelChecks().catch(e=>log(e.stack));
async function tooltipChecks(){
 out.textContent='';
 await at(1080,760);
 if(get('#index').hidden)get('#back').click();
 const win=frame.contentWindow,tip=get('#tip');
 const pins=[...frame.contentDocument.querySelectorAll('.pin:not([hidden])')];
 const centre=el=>{const r=el.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]};
 const point=([clientX,clientY],type='pointermove',pointerType='mouse')=>{
  get('#chart').dispatchEvent(new win.PointerEvent(type,{clientX,clientY,pointerType,detail:1,bubbles:true}))
 };
 const enter=el=>point(centre(el));
 const leave=()=>get('#map').dispatchEvent(new win.PointerEvent('pointerleave',{pointerType:'mouse'}));
 const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
 await pause(300);
 const [a,b]=pins;
 for(const pin of pins.slice(0,6)){enter(pin);leave(pin)}
 await pause(180);
 check(tip.hidden,'Passing over pins stays quiet');
 const edges=pins.flatMap((p,i)=>pins.slice(i+1).map(q=>{
  const [x,y]=centre(p),[u,v]=centre(q);
  return {p,q,d:Math.hypot(x-u,y-v),at:f=>[x+(u-x)*f,y+(v-y)*f]}
 })).sort((a,b)=>a.d-b.d);
 const edge=edges[0];
 point(edge.at(.42));
 check(edge.p.classList.contains('near'),'First side of gap belongs to closest pin');
 point(edge.at(.58));
 check(edge.q.classList.contains('near'),'Second side of gap belongs to neighbour');
 leave();
 enter(a);
 check(tip.hidden,'Hover waits before opening');
 await waitFor(()=>!tip.hidden);
 const label=tip.firstChild;
 check(a.classList.contains('hot')&&a.ariaLabel.includes(label.textContent),'Correct pin');
 check(win.matchMedia('(prefers-reduced-motion: reduce)').matches||win.getComputedStyle(tip).transitionProperty==='opacity','Fade changes only opacity');
 await pause(220);
 leave(a);await pause(25);enter(a);
 await pause(160);
 check(!tip.hidden&&tip.firstChild===label&&win.getComputedStyle(tip).opacity==='1','Re-entry preserves tooltip');
 leave(a);enter(b);
 check(b.classList.contains('hot')&&b.ariaLabel.includes(tip.firstChild.textContent)&&!a.classList.contains('hot'),'Neighbour takes over immediately');
 leave(b);await pause(40);enter(a);
 check(a.classList.contains('hot')&&tip.classList.contains('visible'),'Small gap between pins skips the delay');
 await pause(150);
 check(!tip.hidden&&a.classList.contains('hot'),'Previous dismissal cannot close the new pin');
 leave(a);await pause(170);
 check(tip.hidden,'Leaving dismisses');
 enter(a);
 check(tip.hidden,'Delay returns after leaving the pins');
 a.click();await pause(200);
 check(tip.hidden&&!get('#entry').hidden,'Click cancels pending hover');
 get('#back').click();
 point(edge.at(.58),'click');
 check(edge.q.ariaPressed==='true','Gap click selects nearest pin');
 get('#back').click();
 const lone=pins.find(p=>edges.find(e=>e.p===p||e.q===p).d>45);
 const [x,y]=centre(lone);
 point([x+20,y],'click');
 check(get('#entry').hidden,'Mouse margin stops before empty map');
 point([x+20,y],'click','touch');
 check(lone.ariaPressed==='true','Taps get a wider margin');
 get('#back').click();
 log('Done')
}
document.getElementById('tips').onclick=()=>tooltipChecks().catch(e=>log(e.stack));

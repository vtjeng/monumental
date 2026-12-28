'use strict';
const $=q=>document.querySelector(q);
const frame=$('#map'), canvas=$('#chart'), c=canvas.getContext('2d',{alpha:false});
let w=0,h=0,active=null,within=sites,markers=[],hover=null;
const portraits=new Image(),scenes=new Image();
portraits.src='monuments.webp';
scenes.src='scenes.webp';
// Decode the two sheets while the browser loads and indexes the geography.
const artworkReady=Promise.all([portraits.decode(),scenes.decode()]);
artworkReady.catch(loadingDelay);
const views={
 all:[135.7,35.9,20.8,21.8],
 kyoto:[135.792,34.975,.228,.191],
 nara:[135.783,34.672,.244,.147],
 nikko:[139.5965,36.7565,.014,.013]
};
const requestedView=new URLSearchParams(location.search).get('view');
const explicitView=Object.hasOwn(views,requestedView);
const openingHash=location.hash;
let view=explicitView?requestedView:'kyoto';
const reduceMotion=matchMedia('(prefers-reduced-motion: reduce)');
let camera,base,motion=0,flight=null;
function project(lon,lat){
 return [w/2+(lon-camera.lon)*camera.scale*east,h/2+(camera.lat-lat)*camera.scale]
}
function fitted(width,height){
 return Math.min((w-32)/(width*east),(h-64)/height)
}
function bounded({scale,lon,lat}){
 const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
 return {scale:clamp(scale,base,maxScale),lon:clamp(lon,122,150),lat:clamp(lat,24,46)}
}
function position(next,shortcut=''){
 camera=next;
 if(view!==shortcut||!frame.hasAttribute('data-ready')){
  view=shortcut;
  for(const button of document.querySelectorAll('[data-view]')){
   button.setAttribute('aria-pressed',String(view===button.dataset.view))
  }
 }
 zoomStatus(camera.scale/base,maxScale/base)
}
// A short zoom interpolates in projected coordinates, keeping the point
// under the cursor still. For distant destinations, pull back far enough
// to travel between the two views without racing across the ground.
function travel(next,shortcut='',step=false){
 hideTip();
 if(shortcut)focusSite=null;
 const to=bounded(next),from=camera;
 const distance=Math.hypot((from.lon-to.lon)*east,from.lat-to.lat);
 const delta=Math.log(to.scale/from.scale);
 if(reduceMotion.matches||(!delta&&!distance)){
  flight=null;
  position(to,shortcut)
 }else{
  const span=2*distance/Math.min(w,h);
  const length=step?0:Math.acosh(Math.cosh(delta)+span*span*from.scale*to.scale/2);
  const duration=step?285:Math.min(950,320+95*length);
  flight={from,to,shortcut,step,length,duration,last:flight?.last??performance.now(),elapsed:0}
 }
 draw()
}
function advance(now){
 const f=flight,{from,to,length}=f;
 f.elapsed+=Math.min(56,Math.max(0,now-f.last));
 f.last=now;
 const t=f.elapsed/f.duration;
 if(t>=1||reduceMotion.matches){
  flight=null;
  position(to,f.shortcut);
  return
 }
 const u=f.step?1-(1-t)**2:smooth(t);
 let scale,mix;
 if(f.step){
  scale=from.scale*(to.scale/from.scale)**u;
  // Interpolate the translation after projection, not the longitude.
  mix=from.scale===to.scale?u:(scale-from.scale)/(to.scale-from.scale)*to.scale/scale
 }else{
  // Interpolate centre and inverse scale on a hyperbolic arc.
  const a=Math.sinh((1-u)*length)*from.scale,b=Math.sinh(u*length)*to.scale;
  scale=length?(a+b)/Math.sinh(length):from.scale;
  mix=length?b/(a+b):u
 }
 position(bounded({scale,lon:from.lon+(to.lon-from.lon)*mix,lat:from.lat+(to.lat-from.lat)*mix}))
}
function destination(name){
 const [lon,lat,width,height]=views[name];
 if(name==='kyoto'){
  // Frame Kōzan-ji to Ishiyama-dera and Enryaku-ji to Iwashimizu.
  // Leave 79px above the northern sites for the toolbar and 33 below.
  // On short screens the zoom controls reach the easternmost site.
  const right=Math.min(46,Math.max(0,470-h));
  const scale=Math.min((w-56-right)/(width*east),(h-112)/height);
  return {lon:lon+right/(2*scale*east),lat:lat+23/scale,scale}
 }
 // On a narrow sheet, frame both Nikkō precincts closely enough
 // to separate their drawings, while keeping the outer oval in view.
 let scale=fitted(width,height);
 if(name==='nikko')scale=Math.max(scale,Math.min(52000,fitted(.009,.0075)));
 return {lon,lat,scale}
}
function go(name){travel(destination(name),name)}
function restore(){go('all')}
function saveCamera(){return {x:camera.lon,y:camera.lat,z:+(camera.scale/base).toFixed(10),view}}
function stopMotion(){
 flight=null;
 if(motion){cancelAnimationFrame(motion);motion=0;paint()}
}
function draw(){
 frame.removeAttribute('data-painted');
 if(!motion)motion=requestAnimationFrame(tick)
}
function tick(now){
 motion=0;
 if(flight)advance(now);
 paint();
 if(flight)draw()
}
function measure(){
 // A rotation or change in browser chrome can arrive halfway through
 // a trip. Reframe its destination instead of saving the halfway point.
 if(flight)position(flight.to,flight.shortcut);
 w=frame.clientWidth;h=frame.clientHeight;
 const ratio=Math.min(2,devicePixelRatio);
 canvas.width=w*ratio;canvas.height=h*ratio;
 c.setTransform(ratio,0,0,ratio,0,0);
 const zoom=camera?camera.scale/base:1;
 base=fitted(...views.all.slice(2));
 if(camera)camera.scale=zoom*base;
 else if(returning?.view){
  const {x,y,z,view:name}=returning.view;
  camera={lon:x,lat:y,scale:z*base};view=name
 }else if(active&&!explicitView&&openingHash===location.hash){
  // Open a shared sight on its own district. Leave ordinary index
  // selections alone, even if the reader was used while loading.
  focusSite=active;
  camera=siteDestination(active);
  view=''
 }
 flight=null;
 position(bounded(view?destination(view):camera),view);
 draw();stopMotion()
}
function previewResize(){measure()}
function gestureCamera(start,x,y,u,v,ratio){
 const scale=Math.min(maxScale,Math.max(base,start.scale*ratio));
 return {scale,lon:start.lon+((x-w/2)/start.scale-(u-w/2)/scale)/east,
  lat:start.lat-(y-h/2)/start.scale+(v-h/2)/scale}
}
// A pinch has no flight. Let the counts settle when the fingers pause,
// including when the user holds the map still before lifting them.
let panTimer;
function move(...args){
 if(!reduceMotion.matches){
  clearTimeout(panTimer);
  panTimer=setTimeout(()=>{panTimer=null;draw()},100)
 }
 flight=null;
 hideTip();
 position(bounded(gestureCamera(...args)));
 draw()
}
function stepZoom(factor,x,y){
 // Buttons count whole clicks. A reversed scroll cancels the unfinished
 // part of the previous zoom so the paper follows the fingers immediately.
 const target=flight?.step?flight.to.scale:camera.scale;
 const reverse=x!==undefined&&(factor-1)*(target-camera.scale)<0;
 const start=reverse?camera.scale:target;
 const scale=Math.min(maxScale,Math.max(base,start*factor));
 if(scale===target)return;
 if(scale===base){travel(destination('all'),'all',true);return}
 x??=w/2;y??=h/2;
 travel(gestureCamera(camera,x,y,x,y,scale/camera.scale),'',true)
}
function panArrow(key){
 const [dx,dy]={ArrowRight:[-80,0],ArrowLeft:[80,0],ArrowUp:[0,80],ArrowDown:[0,-80]}[key];
 move(camera,0,0,dx,dy,1)
}
bindMapGestures({
 ready:()=>frame.hasAttribute('data-ready'),exclude:'#views,.zoom',moveTarget:window,
 threshold:5,cursor:'',camera:()=>({from:camera}),
 pan:(a,b)=>move(a.from,a.x,a.y,b.x,b.y,a.dist&&b.dist?b.dist/a.dist:1)
});
for(const button of document.querySelectorAll('[data-view]'))button.onclick=()=>go(button.dataset.view);
function siteDestination({lat,lon}){
 return {lat,lon,scale:Math.max(camera?.scale??0,Math.min(w,h)*37)}
}
function locate(site){travel(siteDestination(site))}
// Keep the departure point across multiple stops in the same reader.
let departure=null;
function centreOnSite(){
 departure??={...saveCamera(),focusSite};
 focusSite=active;
 locate(active)
}
function findPlace(q){
 // Keep both Nikkō precincts in view when reached through search.
 if(q==='日光'||q==='nikko')return {name:q==='日光'?q:'Nikkō',shortcut:'nikko'};
 for(const button of document.querySelectorAll('#views [data-view]')){
  const name=button.textContent,shortcut=button.dataset.view;
  if(shortcut!=='all'&&(q===name||q===normal(button.getAttribute('aria-label')))){
   return {name:q===name?name:button.getAttribute('aria-label'),shortcut,...destination(shortcut)}
  }
 }
 const point=[...towns,...geography.posts].find(p=>normal(p[2])===q);
 if(point)return {lon:point[0],lat:point[1],name:point[2]}
}
function showPlace(place){
 if(place.shortcut)go(place.shortcut);
 else{focusSite=null;locate(place)}
}
let focusSite=null;
frame.addEventListener('monumentchange',event=>{
 // Reopening and dismissing a pin leaves its priority intact until
 // another site is chosen or Back actually returns to the departure.
 if(active&&active!==focusSite)focusSite=null;
 if(!active&&departure){
  // Back retraces the trip. Closing with × leaves the destination open.
  const {x,y,z,view:name,focusSite:previous}=departure;
  departure=null;
  if(!event.detail.keepView){
   focusSite=previous;
   travel(name?destination(name):{lon:x,lat:y,scale:z*base},name)
  }
 }
 showBuildings(event.detail.query);
 if(frame.hasAttribute('data-ready'))draw()
});

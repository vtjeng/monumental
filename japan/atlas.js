'use strict';
const $=q=>document.querySelector(q);
const frame=$('#map'), canvas=$('#chart'), c=canvas.getContext('2d',{alpha:false});
let w=0,h=0,active=null,within=sites,markers=[],hover=null,pinSize=40;
const portraits=new Image(),boat=new Image();
portraits.src='monuments.webp';
boat.src='boat.webp';
const views={
 all:[135.7,35.9,20.8,21.8],
 kyoto:[135.765,34.966,.20,.203],
 nara:[135.783,34.657,.244,.147],
 nikko:[139.596,36.753,.034,.024]
};
let view=new URLSearchParams(location.search).get('view');
if(!Object.hasOwn(views,view))view='kyoto';
let camera,base,motion;
const east=.82; // longitude scale at the latitude of Kyoto
const maxScale=115000;
function project(lon,lat){
 return [w/2+(lon-camera.lon)*camera.scale*east,h/2+(camera.lat-lat)*camera.scale]
}
function fitted(width,height){
 return Math.min((w-32)/(width*east),(h-64)/height)
}
function display(next,shortcut=''){
 hideTip();
 view=shortcut;
 const scale=Math.max(base,Math.min(maxScale,next.scale));
 const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
 camera={scale,lon:clamp(next.lon,122,150),lat:clamp(next.lat,24,46)};
 for(const button of document.querySelectorAll('[data-view]')){
  button.setAttribute('aria-pressed',String(view===button.dataset.view))
 }
 zoomStatus(scale/base,maxScale/base);
 draw()
}
function go(name){
 const [lon,lat,width,height]=views[name];
 display({lon,lat,scale:fitted(width,height)},name)
}
function restore(){go('all')}
function saveCamera(){return {x:camera.lon,y:camera.lat,z:+(camera.scale/base).toFixed(10),view}}
function stopMotion(){
 if(motion){cancelAnimationFrame(motion);motion=0;paint()}
}
function draw(){
 frame.removeAttribute("data-painted");
 if(!motion)motion=requestAnimationFrame(()=>{motion=0;paint()})
}
function measure(){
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
 }
 if(view)go(view);
 else display(camera);
 stopMotion()
}
function previewResize(){measure()}
function move(start,x,y,u,v,ratio){
 const scale=Math.min(maxScale,Math.max(base,start.scale*ratio));
 display({scale,lon:start.lon+((x-w/2)/start.scale-(u-w/2)/scale)/east,
  lat:start.lat-(y-h/2)/start.scale+(v-h/2)/scale})
}
function stepZoom(factor,x=w/2,y=h/2){
 if(camera.scale*factor<=base)restore();
 else move(camera,x,y,x,y,factor)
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
function locate({lat,lon}){display({lat,lon,scale:Math.max(camera.scale,Math.min(w,h)*37)})}
function centreOnSite(){
 focusSite=active;
 detail=null;
 for(const el of document.querySelectorAll('.buildings button'))el.removeAttribute('aria-pressed');
 locate(active)
}
function findPlace(q){
 const point=[...towns,...geography.posts].find(p=>normal(p[2])===q);
 if(point)return {lon:point[0],lat:point[1],name:point[2]}
}
function showPlace(place){locate(place)}
function showBuildings(){
 if(!active)return;
 const link=$('#entry .links a:last-child');
 link.href='https://commons.wikimedia.org/wiki/Special:MediaSearch?type=image&search='+encodeURIComponent(active.name);
 if(active.buildings.length<2)return;
 const pane=$('#entry .notes');
 const box=node('section','buildings',pane);
 node('h3','',box).textContent='In this complex';
 for(const [name,jp,lat,lon] of active.buildings){
  const b=node('button','',box);
  b.innerHTML=icon('locate')+'<span>'+name+'</span>';
  b.setAttribute('aria-label','Centre on '+name);
  b.onclick=()=>{
   for(const el of box.querySelectorAll('button'))el.setAttribute('aria-pressed',String(el===b));
   detail={lat,lon,jp};
   display({lat,lon,scale:maxScale})
  }
 }
}
let detail=null,focusSite=null;
frame.addEventListener('monumentchange',()=>{
 focusSite=null;
 detail=null;
 showBuildings();
 if(frame.hasAttribute('data-ready'))draw()
});

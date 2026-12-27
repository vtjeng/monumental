'use strict';
const $ = s=>document.querySelector(s);
const frame = $('#map'), canvas=$('#chart'), c=canvas.getContext('2d',{alpha:false});
let w,h,dpr,scale,base,cx=82.15,cy=21.45,level=1,pinSize,small,active=null,within=sites;
let markers=[],redrawId,hover=null,inset,fold,blockWidth;
let rulerWidth=0;
function saveCamera(){return {cx,cy,level}}
const titleBlock=$('#titleBlock'),ruler=$('#ruler');
// Plan the plate once in the coordinates of the opening view.
const plateLimit=28,principal=21.45;
const centreLon=()=>small&&w/h<1.2?82.7:meridian;
const planProjected=(u,v)=>[w/2+(u-centreLon())*base*.93,h/2+(principal-v)*base];
const planPoint=(lon,lat)=>planProjected(...conic(lon,lat));
const inkRatio=z=>1+.38*(1-Math.pow(z,-.7));
let ratio=1, tx=0,ty=0, pinBase,layoutKey='',words=[],readyToPrint=false;
let requestedLandmark=null;
let resizePlan=null,layoutZoom=1;
const screen=(u,v)=>[w/2+(u-cx)*scale*.93,h/2+(cy-v)*scale];
const project=(lon,lat)=>screen(...conic(lon,lat));
// Present pins, names and linework for one camera together. Keep at most
// one frame in flight and the latest destination, even on fast trackpads.
let inkWorker=null,inkReady=false,inFlight=null,pendingView=null,firstInk=null;
function requestedView(){
 return pendingView||(inFlight&&!inFlight.cancelled?inFlight:null)
}
function discardViews(){
 pendingView=null;
 if(inFlight)inFlight.cancelled=true
}
function presentView(view,ink){
 cx=view.x;cy=view.y;level=view.z;
 draw(ink)
}
function sendView(view){
 if(!inkReady){presentView(view);return}
 if(inFlight){pendingView=view;return}
 inFlight=view;
 requestInk(view)
}
function requestInk(view,pad=0){
 const k=base*view.z;
 inkWorker.postMessage({W:canvas.width+2*pad,H:canvas.height+2*pad,dpr,k,z:view.z,
  x:w/2+pad/dpr-view.x*k*.93,y:h/2+pad/dpr+view.y*k})
}
function useLocalInk(){
 const view=requestedView();
 inkWorker?.terminate();inkWorker=null;inkReady=false;
 inFlight=pendingView=null;
 if(firstInk){firstInk(null);firstInk=null}
 if(view)presentView(view)
}
if(typeof Worker!=='undefined'&&typeof OffscreenCanvas!=='undefined'){
 try{
  inkWorker=new Worker('ink.js');
  inkWorker.onmessage=({data})=>{
   if(data==='ready'){inkReady=true;return}
   if(data==='fallback'){useLocalInk();return}
   if(firstInk){firstInk(data);firstInk=null;return}
   const finished=inFlight;
   inFlight=null;
   if(pendingView){
    const next=pendingView;pendingView=null;
    sendView(next)
   }
   try{if(!finished.cancelled)presentView(finished,data)}
   finally{data.close()}
  };
  inkWorker.onerror=e=>{e.preventDefault();useLocalInk()};
  inkWorker.onmessageerror=useLocalInk
 }catch{useLocalInk()}
}
function queueDraw(){if(!redrawId)redrawId=requestAnimationFrame(()=>{redrawId=0;draw()})}
function sizeMap(){
 furnitureCache=null;
 w=frame.clientWidth;h=frame.clientHeight;
 dpr=Math.min(Math.max(devicePixelRatio||1,1),2);
 small=w<570||h<520;
 inset=small?15:33;
 blockWidth=Math.min(365,Math.max(255,Math.round(w*.322)));
 frame.style.setProperty('--inset',inset+'px');
 frame.style.setProperty('--block',blockWidth+'px');
 const W=Math.round(dpr*w),H=Math.round(dpr*h);
 if(canvas.width!==W)canvas.width=W;
 if(canvas.height!==H)canvas.height=H;
 base=Math.max(5.5,Math.min((w-2*inset-16)/28.25,(h-2*inset-9)/29.55));
 if(level===1)cx=centreLon();
}
function measure(){
 resizePlan=null;
 sizeMap();draw()
}
// The old label and pin plan is expressed in opening-sheet coordinates.
// Reproject those coordinates into the changing frame until the grip stops.
function previewResize(){
 if(!resizePlan){
  stopMotion();
  resizePlan={w,h,base,lon:centreLon(),lines:openingLines}
 }
 sizeMap();draw()
}
function planSheet(){
 scale=base*level;
 const fit=resizePlan?base/resizePlan.base:1;
 layoutZoom=level*fit;
 ratio=inkRatio(level)*Math.min(1,fit);
 tx=(w-(resizePlan?.w??w)*layoutZoom)/2+((resizePlan?.lon??centreLon())-cx)*scale*.93;
 ty=(h-(resizePlan?.h??h)*layoutZoom)/2+(cy-principal)*scale;
 hideTip();
 const folded=w<800||h<645||level>1;
 if(folded!==fold){
  fold=folded;frame.classList.toggle('fold',fold);furnitureCache=null
 }
 frame.classList.toggle('compact',w<800||h<645);
 if(resizePlan){pinSize=pinBase*ratio;return}
 pinBase=Math.min(21,Math.max(small?(base<8.2?14:base<10.2?16:17):16,Math.round(11.8+base*.18)));
 pinSize=pinBase*ratio;
 if(within.length)requestedLandmark=null;
 const key=[w,h,within.map(s=>s.num).join('.'),requestedLandmark?.[0]].join('/');
 if(layoutKey===key)return;
 layout();
 fitRuler();
 return key
}
function setLettering(key){
 words=composeNames(true);
 warmLettering(words);
 layoutKey=key
}
function draw(ink){
 if(!readyToPrint||!base)return;
 const key=planSheet();
 if(key)setLettering(key);
 movePins();
 c.setTransform(dpr,0,0,dpr,0,0);c.fillStyle='#fbf9f2';c.fillRect(0,0,w,h);
 c.save();c.beginPath();c.rect(inset,inset,w-2*inset,h-2*inset);c.clip();
 drawLand(ink);
 drawRoads();
 c.restore();
 grid();
 fitRuler();
 c.save();c.beginPath();c.rect(inset,inset,w-inset*2,h-inset*2);c.clip();
 leaders();printNames();c.restore();
 scaleBar();
 zoomStatus(level,plateLimit);syncLocation();
 frame.toggleAttribute('data-painted',!resizePlan&&(level>1.9?matches(detail)&&covers(detail)&&!words.pending:matches(overview)&&!overview.preview));
}
// Print coordinates at the actual intersections of the projected graticule
// with the four sides of the neatline, keeping them aligned while panning.
// Reuse the degree labels as the intersections slide along the margin.
const degrees=new Map();
function printDegree(value,x,y){
 const key=value+(small?'s':'l')+dpr;
 let label=degrees.get(key);
 if(!label){
  label=document.createElement('canvas');
  label.width=Math.ceil(36*dpr);label.height=Math.ceil(18*dpr);
  const ctx=label.getContext('2d',{willReadFrequently:true});
  ctx.font=(small?'9.5px':'11.5px')+' Standard,serif';
  ctx.fillStyle='#152630';ctx.textAlign='center';ctx.textBaseline='middle';
  ctx.setTransform(dpr,0,0,dpr,label.width/2,label.height/2);
  ctx.fillText(value+'°',0,0);
  degrees.set(key,label)
 }
 const W=label.width/dpr,H=label.height/dpr;
 c.drawImage(label,x-W/2,y-H/2,W,H)
}
function grid(){
 const spacing=level<1.72?4:level<3.48?2:level<7.6?1:.5;
 const fade=value=>Math.max(0,Math.min(1,(level-(value>=2?1.72:value>=1?3.48:7.6))/(value>=2?.5:value>=1?1:1.9)));
 const m=inset,W=w-m,H=h-m;
 const [ox,oy]=screen(meridian,apex);
 // Only draw arcs that intersect the neatline. Large dashed circles well
 // outside the visible map were still being tessellated by the browser.
 const near=Math.hypot(Math.max(m-ox,0,ox-W),m-oy);
 const far=Math.hypot(Math.max(Math.abs(m-ox),Math.abs(W-ox)),H-oy);
 c.save();c.strokeStyle='#313d4499';c.lineWidth=small?.5:.72;
 const line=(x,y,X,Y)=>{c.beginPath();c.moveTo(x,y);c.lineTo(X,Y);c.stroke()};
 const extent=small?6:10;
 for(let lon=28;lon<=136;lon+=spacing){
  const a=(lon-meridian)*rad*cone,k=Math.tan(a),x=ox+(m-oy)*k,x2=ox+(H-oy)*k;
  if(Math.max(x,x2)<m||Math.min(x,x2)>W)continue;
  c.globalAlpha=spacing===4||lon%(spacing*2)===0?1:fade(spacing);
  c.save();c.beginPath();c.rect(m,m,W-m,H-m);c.clip();line(x,m,x2,H);c.restore();
  for(const [u,y,v] of [[x,m,-1],[x2,H,1]]){
   if(u<m+12||u>W-12)continue;
   if(small&&scale*spacing<45&&(lon/spacing)%2!==0)continue;
   printDegree(lon,u,y+v*extent);
   line(u,y,u,y+v*(small?1.5:3));
  }
 }
 for(let lat=-16;lat<57;lat+=spacing){
  const r=(apex-lat)*scale;
  if(r<near-1||r>far+1)continue;
  c.globalAlpha=spacing===4||lat%(spacing*2)===0?1:fade(spacing);
  c.save();c.beginPath();c.rect(m,m,W-m,H-m);c.clip();
  const start=Math.acos(Math.max(-1,Math.min(1,(W+2-ox)/r)));
  const stop=Math.acos(Math.min(1,Math.max(-1,(m-2-ox)/r)));
  c.beginPath();c.arc(ox,oy,r,start,stop);c.stroke();c.restore();
  for(let x of [m,W]){
   const y=oy+Math.sqrt(r*r-(x-ox)**2);
   if(!Number.isFinite(y)||y<m+12||y>H-12)continue;
   let v=x===m?-1:1;
   if(small&&scale*spacing<38&&(lat/spacing)%2!==0)continue;
   printDegree(Math.abs(lat),x+v*(small?7:11.2),y);
   line(x,y,x+v*(small?1.4:3),y)
  }
 }
 c.globalAlpha=1;
 // The Tropic is distinct from the four-degree grid.
 const tropic=(apex-23.436)*scale;
 if(tropic>=near-1&&tropic<=far+1){
  c.save();c.beginPath();c.rect(m,m,W-m,H-m);c.clip();
  const start=Math.acos(Math.max(-1,Math.min(1,(W+2-ox)/tropic)));
  const stop=Math.acos(Math.min(1,Math.max(-1,(m-2-ox)/tropic)));
  c.beginPath();c.arc(ox,oy,tropic,start,stop);
  c.lineWidth=.66;c.strokeStyle='#564537b0';c.setLineDash([1,1.6]);
  c.lineDashOffset=start*tropic%2.6;c.stroke();c.restore()
 }
 c.strokeStyle='#1d2b30';c.lineWidth=.9;c.strokeRect(m+.5,m+.5,w-2*m-1,h-2*m-1);
 if(!small){
  c.lineWidth=2.35;c.strokeRect(10,10,w-20,h-20);
  c.lineWidth=.8;c.strokeRect(13.5,13.5,w-27,h-27);
 }else{
  c.strokeStyle='#1f353b';c.lineWidth=1;c.strokeRect(.5,.5,w-1,h-1);
 }
 c.restore()
}
function fitRuler(){
 if(!fold){
  if(rulerWidth!==blockWidth-10||titleBlock.style.width){
   titleBlock.style.width='';titleBlock.style.visibility='';
   rulerWidth=blockWidth-10
  }
  return
 }
 let room=Math.min(w*.4,165);
 const left=inset+8,bottom=h-inset-8;
 for(const {X,Y} of markers){
  const margin=pinSize/2+6;
  if(Y+margin<bottom-29||Y-margin>bottom||X+margin<left)continue;
  room=Math.min(room,X-margin-left)
 }
 const width=room<78?0:Math.floor(room);
 if(rulerWidth===width)return;
 rulerWidth=width;
 titleBlock.style.visibility=width?'':'hidden';
 titleBlock.style.width=width+'px'
}
let rulerLength,rulerSpan,rulerSize,rulerParts;
function scaleBar(){
 const radius=Math.hypot((cx-meridian)*.93,apex-cy);
 const centreLat=apex-radius;
 const pxKm=scale*radius*rad*cone/Math.cos(centreLat*rad)/111.195;
 const available=rulerWidth;
 if(!available)return;
 const span=[1000,800,600,500,400,300,250,200,150,100,80,60,50,40,30,25,20,15,10,5,2].find(n=>n*pxKm<=available*.82)||1;
 const length=span*pxKm,parts=span%4===0&&length>=112?4:span%5===0&&length>=150?5:2;
 // The ruler has a fixed footprint. Reuse its ticks and text across frames.
 const lengthPx=Math.round(length*dpr*4)/(dpr*4);
 if(rulerLength===lengthPx&&rulerSpan===span&&rulerSize===available&&rulerParts===parts)return;
 const center=available/2,x=center-lengthPx/2;
 if(rulerSpan!==span||rulerSize!==available||rulerParts!==parts){
  ruler.innerHTML='<svg viewBox="0 0 '+available+' 34" preserveAspectRatio="none" text-anchor="middle"><text x="'+center+'" y="11" style="font:italic 12px Standard,serif">Kilometres</text><path stroke="#192427" stroke-width="1"/>'+
   Array.from({length:parts+1},(_,i)=>'<text y="31" style="font:11px Standard,serif">'+i*span/parts+'</text>').join('')+'</svg>';
  rulerSpan=span;rulerSize=available;rulerParts=parts
 }
 rulerLength=lengthPx;
 const elements=ruler.firstChild.children;
 let path='M'+x+' 16.5h'+lengthPx;
 for(let i=0;i<=parts;i++){
  const u=x+i*lengthPx/parts;
  path+='M'+u+' 13.7v5.6';
  elements[i+2].setAttribute('x',u)
 }
 elements[1].setAttribute('d',path)
}

// Distribute medallions in screen space, preserving a separate geographic anchor for every one.
// The solve depends only on plate dimensions and the current filter.
function layout(){
 markers=within.map(s=>{
  const [x,y]=planPoint(s.lon,s.lat);
  return {s,x,y,X:x,Y:y};
 });
 const tiny=base<10.5;
 const gap=pinBase+(tiny?Math.max(3.5,base-5):small?6:8);
 const margin=inset+pinBase/2+3.5;
 // Closely spaced sites share a fan of leaders to a patch of clear map.
 const crowded=markers.filter(a=>markers.some(b=>a!==b&&Math.hypot(a.x-b.x,a.y-b.y)<gap*.97));
 // Major city dots remain visible even at monuments on their outskirts.
 const major=cities.slice(0,22).map(([name,lo,la])=>{const [x,y]=planPoint(lo,la);return {x,y,city:name}});
 const clear=pinBase/2+(tiny?3.5:small?5.5:7.5);
 const obstacles=crowded.concat(major);
 for(let iteration=0;iteration<205;iteration++){
  let max=0;
  for(let i=0;i<markers.length;i++){
   const a=markers[i];
   if(iteration<60){a.X+=(a.x-a.X)*.05;a.Y+=(a.y-a.Y)*.05}
   for(let j=0;j<i;j++){
    let b=markers[j],dx=a.X-b.X,dy=a.Y-b.Y;
    if(Math.abs(dx)>gap||Math.abs(dy)>gap)continue;
    let dist=Math.sqrt(dx*dx+dy*dy);
    if(dist>=gap)continue;
    if(dist<.001){dx=.02;dy=.01;dist=Math.hypot(dx,dy)}
    let delta=(gap-dist)*.51; max=Math.max(max,delta);
    let vx=dx*delta/dist,vy=dy*delta/dist;
    a.X+=vx;a.Y+=vy;b.X-=vx;b.Y-=vy;
   }
  }
  if(iteration>23&&(!tiny||iteration<180)){
   for(const a of markers)for(const b of obstacles){
    let dx=a.X-b.x,dy=a.Y-b.y; if(Math.abs(dx)>clear||Math.abs(dy)>clear)continue;
    const r=Math.hypot(dx,dy);
    const limit=b.city?pinBase/2+(small?4:5.4):clear;
    if(r>=limit)continue;
    if(r<.0001){dx=1;dy=0}
    const diff=(limit-r)*.68;
    a.X+=dx*diff/(r||1);a.Y+=dy*diff/(r||1);max=Math.max(max,diff);
   }
  }
  for(const a of markers){
   a.X=Math.max(margin,Math.min(w-margin,a.X));
   a.Y=Math.max(margin,Math.min(h-margin,a.Y))
  }
  if(iteration>60&&max<.01)break;
 }
 // Pair marker positions with the nearest anchors. Every swap decreases the sum of squared lengths. At the optimum every pair
 // of pin separations has nonnegative projection on its geographic separation.
 for(let n=0;n<60;n++){
  let changed=false;
  for(const a of markers)for(const b of markers)if(a!==b){
   const cost=(i,j)=>(i.x-j.X)**2+(i.y-j.Y)**2;
   if(cost(a,b)+cost(b,a)+.0000001<cost(a,a)+cost(b,b)){
    [a.X,b.X]=[b.X,a.X];[a.Y,b.Y]=[b.Y,a.Y];changed=true;
   }
  }
  if(!changed)break;
 }
 const all=new Set(within);
 for(const s of sites)s.button.hidden=!all.has(s);
 for(const m of markers){
  m.a=m.x;m.b=m.y;m.dx=m.X-m.x;m.dy=m.Y-m.y;
  const el=m.s.button;
  el.style.width=el.style.height=pinBase+'px';
  el.style.fontSize=Math.min(15,Math.round(pinBase*.58)+1)+'px';
 }
}
function movePins(){
 for(const m of markers){
  const el=m.s.button;
  m.x=m.a*layoutZoom+tx;m.y=m.b*layoutZoom+ty;
  m.X=m.x+m.dx*ratio;m.Y=m.y+m.dy*ratio;
  const edge=inset+1;
  const visible=m.X>edge&&m.Y>edge&&m.X<w-edge&&m.Y<h-edge;
  if(el.hidden===visible)el.hidden=!visible;
  if(visible){
   const px=x=>Math.round((x-pinBase/2)*dpr)/dpr;
   el.style.transform='translate('+px(m.X)+'px,'+px(m.Y)+'px) scale('+ratio+')'
  }
 }
}
function leaders(){
 c.lineCap='round';
 markers.forEach(({x,y,X,Y})=>{
  if(Math.max(x,X)<inset||Math.min(x,X)>w-inset||Math.max(y,Y)<inset||Math.min(y,Y)>h-inset)return;
  if(Math.hypot(x-X,y-Y)<pinSize/2+1)return;
  c.beginPath();c.moveTo(x,y);c.lineTo(X,Y);
  c.strokeStyle='#fffef6af';c.lineWidth=1.95;c.stroke();
  c.strokeStyle='#191e21';c.lineWidth=.94;c.stroke();
  c.beginPath();c.arc(x,y,1.55,0,Math.PI*2);c.fillStyle='#263539';c.fill();
 });
}

// Cache only the colour wash. Carry a margin for panning and prepare the
// next area during the gesture, so stopping never triggers a restyle.
let overview=null,detail=null,press=null,wet=null,openingLines=null,extension=null;
function plateSpec(home=false,target=null){
 const z=home?1:target?.z??level,u=home?centreLon():target?.x??cx,v=home?principal:target?.y??cy;
 const px=Math.ceil(home?Math.max(40,base*16-w/2+10):Math.min(232,.23*w));
 const py=Math.ceil(home?Math.max(40,base*17-h/2+10):Math.min(225,.23*h));
 const width=w+2*px,height=h+2*py;
 const density=Math.min(home?2:1.5,Math.sqrt((home?5200000:4000000)/(width*height)));
 const W=Math.round(width*density),H=Math.round(height*density);
 return {w,h,px,py,cx:u,cy:v,W,H,width,height,level:z,scale:base*z,small,dpr}
}
function printHere(spec,preview=false){
 const canvas=document.createElement('canvas');
 canvas.width=spec.W;canvas.height=spec.H;
 // Finish the vector work once, so replaying it never blocks animation.
 const ctx=canvas.getContext('2d',{alpha:false,willReadFrequently:true});
 landInk(ctx,spec,preview);return canvas
}
function matches(p){return p&&p.w===w&&p.h===h&&p.dpr===dpr}
function locate(p){
 const k=scale/p.scale,X=w/2+(p.cx-cx)*scale*.93,Y=h/2+(cy-p.cy)*scale;
 return [X-p.width*k/2,Y-p.height*k/2,p.width*k,p.height*k]
}
function covers(p,margin=0){
 if(!p)return false;
 const [x,y,a,b]=locate(p);
 return x<=inset-margin&&y<=inset-margin&&x+a>=w-inset+margin&&y+b>=h-inset+margin
}
function replaceOverview(spec,image,preview=false){
 overview?.image.close?.();overview={...spec,image,preview}
}
function replaceDetail(spec,image){
 detail?.image.close?.();detail={...spec,image}
}
// Print ahead of the current view. A single job is in flight at a time,
// so repeated input never queues up a backlog of obsolete views.
function requestDetail(){
 if(!press||wet||resizePlan)return;
 // The opening wash and close-ups share a worker. During a resize the
 // current image stays registered to the land until its replacement arrives.
 if(level<=1.9&&(!matches(overview)||overview.preview)){
  wet=plateSpec(true);
  press.postMessage(wet);
  return
 }
 if(level<=1.2)return;
 const good=matches(detail)&&covers(detail,Math.min(70,Math.min(w,h)*.075));
 if(good&&scale<=detail.scale*1.45&&scale>=detail.scale*.8)return;
 let target=null;
 if(goal&&goal.z>level){
  const z=Math.min(goal.z,level*1.23);
  const a=(1/level-1/z)/(1/level-1/goal.z);
  target={x:cx+a*(goal.x-cx),y:cy+a*(goal.y-cy),z}
 }
 wet=plateSpec(false,target);
 if(target&&!covers(wet))wet=plateSpec();
 press.postMessage(wet)
}
if(typeof Worker!=='undefined'&&typeof OffscreenCanvas!=='undefined'){
 try{
  press=new Worker('engrave.js');
  press.onmessage=e=>{
   const spec=wet;wet=null;
   if(spec.level===1){
    if(matches(spec)){
     replaceOverview(spec,e.data.image);
     if(!motion&&!requestedView())queueDraw()
    }else e.data.image.close();
    requestDetail();return
   }
   if(level<=1.2||!matches(spec)||!covers(spec)){
    e.data.image.close();requestDetail();return
   }
   const blurry=level>1.9&&(!matches(detail)||!covers(detail)||scale>detail.scale*2.5);
   replaceDetail(spec,e.data.image);
   // Keep a settled view intact. Correct only a gesture that skipped so
   // many scales at once that no local print was ready for its last frame.
   if(blurry&&!motion&&!requestedView())queueDraw();
   if(!motion&&(level<=1.9||scale>spec.scale*1.45))requestDetail()
  };
  press.onerror=press.onmessageerror=e=>{e.preventDefault();press.terminate();press=null;wet=null;queueDraw()}
 }catch{press=null}
}
// Project once. Draw only roads that intersect the current sheet and
// use the same weights throughout a pan at a given scale.
let roadPaths;
const roadDetail=(z,k)=>Math.min(z,k/14);
function mappedRoads(){
 return roadPaths??=roadLines.map(([rank,places])=>{
  const path=new Path2D(),points=new Float64Array(places.length);
  let l=Infinity,r=-Infinity,t=-Infinity,b=Infinity;
  for(let i=0;i<places.length;i+=2){
   const [x,y]=conic(places[i],places[i+1]);
   l=Math.min(l,x);r=Math.max(r,x);t=Math.max(t,y);b=Math.min(b,y);
   points[i]=x*.93;points[i+1]=-y;
   if(i)path.lineTo(points[i],points[i+1]);else path.moveTo(points[i],points[i+1])
  }
  return {rank,path,points,l,r,t,b}
 })
}
function drawRoads(){
 const z=roadDetail(level,scale);
 if(z<=roadStarts[0])return;
 const dx=w/scale/1.86,dy=h/scale/2;
 c.save();c.translate(...screen(0,0));c.scale(scale,scale);
 c.lineJoin='round';c.lineCap='round';c.strokeStyle='#965317';
 const extraWeight=small?.32*detailOpacity(z,5):0;
 const opacity=[.76,.66,.57].map((alpha,i)=>alpha*detailOpacity(z,roadStarts[i]));
 for(const {rank,path,l,r,t,b} of mappedRoads()){
  if(!opacity[rank]||l>cx+dx||r<cx-dx||b>cy+dy||t<cy-dy)continue;
  c.globalAlpha=opacity[rank];c.lineWidth=(1.16-.17*rank+extraWeight)/scale;c.stroke(path)
 }
 c.restore()
}
// Cache a margin of ink while dragging. Rebuild it only when the exposed
// area exceeds the margin or the stroke weights would change substantially.
function resizeLines(){
 let lines=resizePlan.lines;
 if(!covers(lines)||scale<lines.scale*.78||scale>lines.scale*1.24){
  const px=Math.min(dpr,Math.sqrt(2600000/(w*h*1.4*1.4)));
  const W=Math.ceil(w*1.4*px),H=Math.ceil(h*1.4*px);
  const width=W/px,height=H/px;
  const image=rasterInk(W,H,px,width/2-cx*scale*.93,height/2+cy*scale,scale,level);
  lines=resizePlan.lines={cx,cy,scale,width,height,image}
 }
 c.drawImage(lines.image,...locate(lines))
}
function drawLand(ink){
 // The flat colours, outlines and labels are interactive immediately.
 // Generate the variable tints and hachures only once, in the worker.
 if(!overview||!resizePlan&&!press&&(!matches(overview)||overview.preview)){
  const spec=plateSpec(true);
  replaceOverview(spec,printHere(spec,!!press),!!press)
 }
 if(!resizePlan&&!press&&level>1.9&&(!matches(detail)||!covers(detail)||scale>detail.scale*2)){
  const spec=plateSpec();replaceDetail(spec,printHere(spec))
 }
 const plate=level>1.9&&covers(detail)?detail:overview;
 // Fill newly exposed margins with the same underlying land/sea colours.
 // Keep the previous texture over them until the full-size wash arrives.
 if(!covers(plate)){
  if(!covers(extension)){
   const px=Math.ceil(w*.35),py=Math.ceil(h*.35),width=w+2*px,height=h+2*py;
   const spec={w,h,px,py,cx,cy,scale,width,height,W:width,H:height};
   extension={...spec,image:printHere(spec,true)}
  }
  c.drawImage(extension.image,...locate(extension))
 }else extension=null;
 c.drawImage(plate.image,...locate(plate));
 if(level>1.9&&detail&&plate!==detail&&(resizePlan||!matches(detail)))c.drawImage(detail.image,...locate(detail));
 if(resizePlan){resizeLines();return}
 // Keep the opening pen pass for the return of the background wash.
 // A change of camera or frame releases that single bitmap.
 if(openingLines&&matches(openingLines)&&cx===openingLines.cx&&cy===openingLines.cy&&level===openingLines.level){
  c.drawImage(openingLines.image,...locate(openingLines))
 }else{
  if(openingLines){openingLines.image.close();openingLines=null}
  linework(c,...screen(0,0),scale,ink,level)
 }
 requestDetail()
}

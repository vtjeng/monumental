'use strict';
// Merge the closest pair of stops into the higher-ranked one. Use the
// larger axis gap because the touch targets are squares. Panning keeps
// the groups intact, even when some members go off the sheet.
function siteGroups(order){
 const nodes=order.map(({s,bw,bh,start,dot})=>({site:s,start:Math.min(start,dot),r:Math.max(bw,bh)/2,at:0}));
 const pairs=[];
 nodes.forEach((a,i)=>{
  for(const b of nodes.slice(i+1)){
   const distance=Math.max(Math.abs(a.site.lon-b.site.lon)*east,Math.abs(a.site.lat-b.site.lat));
   pairs.push({a,b,distance})
  }
 });
 for(const {a,b,distance} of pairs.sort((p,q)=>p.distance-q.distance)){
  if(a.parent||b.parent)continue;
  b.parent=a;
  // Leave 8px between two counts, or 4px between a drawing and a count.
  const radius=Math.max(a.r,b.r);
  const space=24+radius*nameScale((24+radius)/distance);
  // A newly independent site must already have a clickable dot or
  // drawing. Wait until halfway through its 18% fade, allowing for
  // growth of the artwork between here and the final zoom.
  const z=b.start*1.09;
  const ready=z*nameScale(z*nameScale(maxScale));
  b.at=Math.max(48/distance,space/distance,ready)
 }
 return nodes
}
function groupsAt(nodes,scale){
 const groups=new Map();
 for(const n of nodes){
  let root=n;
  while(root.parent&&root.at>scale)root=root.parent;
  if(!groups.has(root))groups.set(root,{sites:[],split:Infinity});
  const group=groups.get(root);
  group.sites.push(n.site);
  if(n!==root)group.split=Math.min(group.split,n.at)
 }
 return groups
}
function groupDestination({sites,split}){
 const xs=sites.map(s=>s.lon),ys=sites.map(s=>s.lat);
 const l=Math.min(...xs),r=Math.max(...xs),t=Math.max(...ys),b=Math.min(...ys);
 // Leave the title strip above the group and the zoom buttons to its right.
 // On splitting a pair, keep the anchors in the middle half of the
 // sheet. A point pushed to the edge has no space to become a drawing.
 const pair=sites.length===2;
 const width=pair?Math.min(w-128,w/2):w-128;
 const height=pair?Math.min(h-132,h/2):h-132;
 const fit=Math.min(width/((r-l)*east),height/(t-b));
 const scale=Math.min(maxScale,Math.max(fit,split*1.02));
 return {scale,lon:(l+r)/2+24/(east*scale),lat:(t+b)/2+22/scale}
}
const groupLayer=$('#groups');
let groupOrder,groupHeight,groupNodes;
function inView(site){
 return inside(...project(site.lon,site.lat))
}
function groupSize(count,unnumbered){
 return count+(unnumbered?' ':' more ')+(count===1?'site':'sites')
}
// A direct hit on a dot wins over a nearby pin's extended hit area.
let inkDots=[],pointedCount=null;
function countAt(event){
 const [x,y]=local(event);
 let best=event.pointerType==='touch'?14:8,button;
 for(const dot of inkDots){
  const d=Math.hypot(x-dot.x,y-dot.y);
  if(d<best&&!dot.button.hidden&&!dot.button.inert){
   best=d;button=dot.button
  }
 }
 return button&&(best<4||!pinAt(event))?button:null
}
function pointCount(button){
 if(button===pointedCount)return;
 pointedCount?.classList.remove('near');
 pointedCount=button;
 button?.classList.add('near');
 canvas.classList.toggle('over-dot',!!button)
}
canvas.addEventListener('pointermove',e=>{
 if(e.pointerType!=='mouse'||pointers.size||motion)return;
 pointCount(countAt(e));
 if(pointedCount){pointPin(null);e.stopPropagation()}
});
canvas.addEventListener('pointerleave',()=>pointCount(null));
canvas.addEventListener('click',e=>{
 if(dragged||!e.detail)return;
 const button=countAt(e);
 if(button){e.stopPropagation();button.click()}
});
function groupButton(nodeInfo){
 const button=node('button','site-group',groupLayer);
 node('span','',button);
 button.onclick=e=>{
  if(e.detail&&dragged)return;
  clear();
  frame.focus({preventScroll:true});
  travel(groupDestination(nodeInfo.group))
 };
 function hint(){
  if(motion||pointers.size)return;
  const members=nodeInfo.members;
  const states=[...new Set(members.map(s=>s.state))];
  const title=states.slice(0,2).join(' · ')+(states.length>2?' …':'');
  const detail=groupSize(members.length,nodeInfo.unnumbered)+' · Zoom in';
  tip.replaceChildren();
  node('strong','',tip).textContent=title;
  node('em','',tip).textContent=detail;
  tip.classList.add('visible','mouse-tip');tip.hidden=false;
  const {x,y}=nodeInfo;
  tip.style.left=Math.max(8,Math.min(w-tip.offsetWidth-8,x-tip.offsetWidth/2))+'px';
  tip.style.top=(y<tip.offsetHeight+78?y+22:y-22-tip.offsetHeight)+'px'
 }
 function clear(){tip.hidden=true;tip.classList.remove('visible')}
 button.onpointerenter=e=>{if(e.pointerType==='mouse')hint()};
 button.onfocus=()=>{if(button.matches(':focus-visible'))hint()};
 button.onblur=button.onpointerleave=button.onpointerdown=clear;
 return button
}
function groupPlan(){
 if(groupOrder!==plan.pins||groupHeight!==h){
  groupOrder=plan.pins;
  groupHeight=h;
  groupNodes=siteGroups(plan.pins);
  groupLayer.replaceChildren()
 }
 return groupsAt(groupNodes,camera.scale)
}
// A wheel reversal can interrupt either fade. Keep just one animation
// per count and never let a transparent button intercept a tap.
function fadeCount(n,ink){
 const {button}=n;
 const from=ink?0:getComputedStyle(button).opacity;
 n.fade?.cancel();
 button.inert=true;
 button.style.opacity=ink;
 const fade=n.fade=button.animate([{opacity:from},{opacity:ink}],120);
 fade.onfinish=()=>{
  if(n.fade!==fade)return;
  n.fade=null;
  if(ink)button.inert=false
 }
}
function moveCount(button,x,y){
 button.style.transform='translate('+(x-20)+'px,'+(y-20)+'px)'
}
// Only move a visible count with its site. If it splits or needs to
// switch sides, fade it once and wait for the final placement. Intermediate
// groups during a long zoom may last only a single frame.
let countsMoving=false;
function showCounts(stops){
 pointCount(null);
 const moving=!!(flight||panTimer)&&!reduceMotion.matches;
 for(const n of groupNodes){
  const stop=stops.get(n.site);
  if(!stop?.ink&&!n.button)continue;
  const [x,y]=project(n.site.lon,n.site.lat);
  // Allow for small changes in the size of the adjoining drawing.
  const same=stop?.ink&&n.button&&!n.button.hidden&&!n.retiring&&
   n.members.length===stop.members.length&&n.offset===stop.offset&&
   Math.hypot(stop.x-x-n.dx,stop.y-y-n.dy)<5;
  if(moving&&!same){
   if(!n.button||n.button.hidden)continue;
   moveCount(n.button,x+n.dx,y+n.dy);
   if(!n.retiring){
    n.retiring=true;
    fadeCount(n,0)
   }
   continue
  }
  if(!stop?.ink){
   if(!n.button.hidden)n.button.hidden=true;
   continue
  }
  const {group,ink}=stop,button=n.button??=groupButton(n);
  n.retiring=false;
  if(button.hidden)button.hidden=false;
  moveCount(button,stop.x,stop.y);
  if(!same&&countsMoving&&!reduceMotion.matches)fadeCount(n,ink);
  else{
   if(!same){n.fade?.cancel();n.fade=null}
   button.style.opacity=ink;
   button.toggleAttribute('inert',!!n.fade)
  }
  const count=stop.members.length;
  n.offset=stop.offset;
  button.firstChild.style.translate=n.offset??'';
  if(n.members?.length!==count||n.members[0]!==stop.members[0]||n.unnumbered!==stop.unnumbered){
   n.unnumbered=stop.unnumbered;
   button.firstChild.textContent=n.unnumbered?'':'+'+count;
   button.setAttribute('aria-label','Zoom in to see '+groupSize(count,n.unnumbered)+' near '+stop.members[0].town)
  }
  n.members=stop.members;n.group=group;n.x=stop.x;n.y=stop.y;n.dx=stop.x-x;n.dy=stop.y-y
 }
 countsMoving=moving
}
// Start at the true coordinates. Only the counts can move.
function groupStops(){
 const groups=groupPlan(),stops=new Map();
 for(const [n,group] of groups){
  // A pan can leave part of a group on the sheet without its lead site.
  const anchor=group.sites.find(inView);
  if(!anchor)continue;
  const [x,y]=project(anchor.lon,anchor.lat);
  const radius=group.sites.length>1?20:11;
  stops.set(n.site,{n,group,x,y,dx:radius,dy:radius})
 }
 return stops
}
// A group can split over the course of one wheel step. Lay out its
// count last so the split cannot obscure a building or its name.
function placeCount(stop,controls,occupied,onLand){
 const {x,y,side=1,rx=0,ry=0}=stop;
 function fits(u,v){
  return edgeInk(u,v,18,18,controls)>=.5&&
   !occupied.some(b=>Math.abs(u-b.x)<b.dx+20.5&&Math.abs(v-b.y)<b.dy+20.5)
 }
 function place(u,v,tx=0,ty=0){
  stop.offset=tx+'px '+ty+'px';
  stop.x=u;stop.y=v;
  stop.ink=edgeInk(u,v,18,18,controls);
  occupied.push(stop)
 }
 if(!rx&&fits(x,y))return place(x,y);
 // Aim for the middle of the hidden sites. The median keeps a
 // distant outlier from pulling the number away from the cluster.
 const coords=stop.members.map(s=>project(s.lon,s.lat));
 function median(axis){
  const values=coords.map(p=>p[axis]).sort((a,b)=>a-b);
  const i=Math.floor(values.length/2);
  return values.length%2?values[i]:(values[i-1]+values[i])/2
 }
 const mx=median(0)-x,my=median(1)-y;
 // Try the edge of the roof next to the name as well as its centre.
 const besideName=side*(rx-21);
 const choices=[
  [besideName,-ry-21],[besideName,ry+21],
  [-side*(rx+21),-ry*.55],[-side*(rx+21),ry*.55],
  [-side*rx,-ry-21],[-side*rx,ry+21],[0,-ry-21],[0,ry+21],[side*(rx+21),0]
 ];
 const score=([dx,dy])=>Math.hypot(mx-dx,my-dy);
 // Keep the lettering on the edge of the 40px button nearest the
 // drawing. Try sliding it along that edge before settling for water.
 // With a plus sign the type is about 26 or 18px wide and 16px high.
 const inset=stop.members.length>9?7:11;
 let fallback,land,clearance=-Infinity;
 for(const [dx,dy] of choices.sort((a,b)=>score(a)-score(b))){
  const u=x+dx,v=y+dy;
  if(!fits(u,v))continue;
  const vertical=Math.abs(dy)>Math.abs(dx);
  for(const shift of [0,.5,-.5,1,-1]){
   const tx=inset*(vertical?shift:-Math.sign(dx));
   const ty=12*(vertical?-Math.sign(dy):shift);
   fallback??=[u,v,tx,ty];
   if(!onLand(u+tx,v+ty))continue;
   // Leave room for the visible cartouches excluded from the number.
   let gap=Infinity;
   for(const d of stop.dots){
    if(!d.visible)continue;
    const dx=Math.abs(d.x-u-tx)-(20-inset),dy=Math.abs(d.y-v-ty)-8;
    gap=Math.min(gap,Math.max(dx-5,dy-7))
   }
   if(gap>=0)return place(u,v,tx,ty);
   if(gap>clearance){clearance=gap;land=[u,v,tx,ty]}
  }
 }
 if(fallback)return place(...(land??fallback));
 // In a tight corner the closest opening lies against one or two
 // other marks. Try only their edges within two button widths.
 const xs=[x,30,w-30],ys=[y,30,h-30];
 let best=80+Math.max(rx,ry),target;
 for(const b of controls.concat(occupied)){
  if(Math.abs(x-b.x)>best+b.dx+25||Math.abs(y-b.y)>best+b.dy+25)continue;
  const pad=controls.includes(b)?25:21;
  xs.push(b.x-b.dx-pad,b.x+b.dx+pad);
  ys.push(b.y-b.dy-pad,b.y+b.dy+pad)
 }
 for(const u of xs)for(const v of ys){
  const distance=Math.hypot(u-x,v-y);
  if(distance<best&&fits(u,v)){best=distance;target=[u,v]}
 }
 if(target)return place(...target);
}

// Keep a district in sight even when the main map shows one compound.
const region=$('#region'),inset=$('#region canvas').getContext('2d');
const regionToggle=$('#toggleRegion'),regionKey='atlas.japan.minimap';
let regionPreference;
try{regionPreference=localStorage.getItem(regionKey)}catch{}
regionToggle.onclick=()=>{
 regionPreference=regionToggle.ariaPressed==='true'?'false':'true';
 try{localStorage.setItem(regionKey,regionPreference)}catch{}
 draw()
};
function drawRegion(controls){
 const enabled=regionPreference??String(!plan.small);
 if(regionToggle.ariaPressed!==enabled)regionToggle.ariaPressed=enabled;
 if(enabled!=='true'){if(!region.hidden)region.hidden=true;return}
 // Anchor to the upper right. Only the map dimensions and fixed controls
 // determine the footprint, even while the camera is moving.
 const [toolbar,zoom]=controls;
 const width=Math.min(120,Math.max(72,Math.floor(Math.min(w,h)*.22)))+8;
 const height=Math.round((width-8)*h/w)+8;
 const left=w-width-10;
 const top=left>toolbar.x+toolbar.dx+6?10:Math.ceil(toolbar.y+toolbar.dy+8);
 if(top+height+6>zoom.y-zoom.dy){if(!region.hidden)region.hidden=true;return}
 // Keep the inset steady in transit. Once the map settles, give a site
 // in this corner its tap target instead of moving the inset elsewhere.
 const moving=!!(flight||panTimer)&&!reduceMotion.matches;
 if(moving&&region.hidden)return;
 // One more map on each side. At street scale keep roughly 18 km
 // across, enough to see the neighbouring districts of Kyoto.
 const scale=Math.max(base,Math.min(camera.scale/3,Math.max(w,h)/.16));
 const ratio=scale/camera.scale;
 const points=[];
 for(const site of within){
  const [u,v]=project(site.lon,site.lat);
  if(inside(u,v)){
   if(!moving&&u>left-20&&v>top-20&&v<top+height+20){region.hidden=true;return}
   continue
  }
  const x=(u-w/2)*ratio,y=(v-h/2)*ratio;
  if(inside(w/2+x,h/2+y))points.push({x,y})
 }
 if(region.toggleAttribute('hidden',!moving&&!points.length))return;
 controls.push({x:left+width/2,y:top+height/2,dx:width/2,dy:height/2});
 region.style.left=left+'px';region.style.top=top+'px';
 region.style.width=width+'px';region.style.height=height+'px';
 drawDistrict(scale,points);
 const label=points.length?'Zoom out for '+groupSize(points.length):'Zoom out';
 if(region.getAttribute('aria-label')!==label)region.setAttribute('aria-label',label);
 region.onclick=event=>{
  if(event.detail&&dragged)return;
  region.classList.remove('hint');
  frame.focus({preventScroll:true});
  travel({...camera,scale})
 };
}
function drawDistrict(scale,points){
 const pen=inset,ratio=pen.canvas.width/w,k=ratio*scale;
 const lon=w/(2*scale*east),lat=h/(2*scale);
 const height=Math.round(h*ratio);
 if(pen.canvas.height!==height)pen.canvas.height=height;
 pen.setTransform(k*east,0,0,-k,pen.canvas.width/2,height/2);
 pen.fillStyle='#b3cacc';pen.fillRect(-lon,-lat,2*lon,2*lat);
 // Keep the main rivers for orientation, without the tributaries.
 for(const lines of [shores,lakes,insetRivers]){
  pen.beginPath();
  for(const line of lines){
   const [l,t,r,b]=bounds.get(line);
   if((lines!==insetRivers&&Math.max(t-b,r-l)*k<5)||l>camera.lon+lon||r<camera.lon-lon||
      b>camera.lat+lat||t<camera.lat-lat)continue;
   pen.moveTo(line[0]-camera.lon,line[1]-camera.lat);
   for(let i=2;i<line.length;i+=2)pen.lineTo(line[i]-camera.lon,line[i+1]-camera.lat)
  }
  if(lines!==insetRivers){
   pen.fillStyle=lines===shores?'#faedcd':'#b3cacc';pen.fill('evenodd')
  }
  pen.lineWidth=1.5/k;pen.strokeStyle=lines===insetRivers?'#91aba9':'#759080';pen.stroke()
 }
 pen.setTransform(ratio,0,0,ratio,pen.canvas.width/2,height/2);
 const width=w*scale/camera.scale,depth=h*scale/camera.scale;
 pen.fillStyle='#fff9ea55';pen.fillRect(-width/2,-depth/2,width,depth);
 pen.lineWidth=2.5/ratio;pen.strokeStyle='#503722';
 pen.strokeRect(-width/2,-depth/2,width,depth);
 // A separate translucent impression for each site lets dense areas darken.
 pen.fillStyle='#b22d19a6';
 for(const {x,y} of points){
  pen.beginPath();pen.arc(x,y,5.5/ratio,0,2*Math.PI);
  pen.fill()
 }
}

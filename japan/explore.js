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
  // Leave 8px between two seals, or 4px between a drawing and a seal.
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
const siteCount=$('#siteCount'),tally=$('#siteCount b'),groupLayer=$('#groups');
let groupOrder,groupHeight,groupNodes;
function inView(site){
 return inside(...project(site.lon,site.lat))
}
function updateCount(){
 siteCount.hidden=!within.length;
 const local=within.filter(inView).length;
 if(tally.textContent!==String(local)){
  tally.textContent=local;
  $('#unit').textContent=local===1?'site':'sites'
 }
}
function seal(site){
 const ctx=surface(120,120);
 ctx.scale(3,3);ctx.translate(20,20);
 const rand=brush(107*site.num);
 const rx=17.5,ry=18;
 oval(ctx,rx+1.3,ry+1.3,'#fff0ce',rand);
 oval(ctx,rx,ry,'#983720',rand);
 ctx.strokeStyle='#fff1ceab';ctx.lineWidth=.7;ctx.beginPath();
 ctx.ellipse(0,0,rx-1.6,ry-1.5,0,0,2*Math.PI);ctx.stroke()
 return ctx.canvas
}
function groupButton(nodeInfo){
 const button=node('button','site-group',groupLayer);
 const {site}=nodeInfo;
 button.append(seal(site));
 node('span','',button);
 button.append($('#siteCount small').cloneNode(true));
 button.onclick=e=>{
  if(e.detail&&dragged)return;
  clear();
  frame.focus({preventScroll:true});
  travel(groupDestination(nodeInfo.group))
 };
 function hint(){
  if(motion||pointers.size)return;
  const members=nodeInfo.group.sites;
  const states=[...new Set(members.map(s=>s.state))];
  const title=states.slice(0,2).join(' · ')+(states.length>2?' …':'');
  const detail=members.length+' sites · Zoom in';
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
function fadeSeal(n,ink){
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
function moveSeal(button,x,y){
 button.style.transform='translate('+(x-20)+'px,'+(y-20)+'px)'
}
// Only move a visible count with its site. If it splits or needs to
// switch sides, fade it once and wait for the final placement. Intermediate
// groups during a long zoom may last only a single frame.
let sealsMoving=false;
function showSeals(stops){
 const moving=!!(flight||panTimer)&&!reduceMotion.matches;
 for(const n of groupNodes){
  const stop=stops.get(n.site);
  if(!stop?.ink&&!n.button)continue;
  const [x,y]=project(n.site.lon,n.site.lat);
  // Allow for small changes in the size of the adjoining drawing.
  const same=stop?.ink&&n.button&&!n.button.hidden&&!n.retiring&&
   n.group.sites.length===stop.group.sites.length&&
   Math.hypot(stop.x-x-n.dx,stop.y-y-n.dy)<5;
  if(moving&&!same){
   if(!n.button||n.button.hidden)continue;
   moveSeal(n.button,x+n.dx,y+n.dy);
   if(!n.retiring){
    n.retiring=true;
    fadeSeal(n,0)
   }
   continue
  }
  if(!stop?.ink){
   n.button.hidden=true;
   continue
  }
  const {group,ink}=stop,button=n.button??=groupButton(n);
  n.retiring=false;
  button.hidden=false;
  moveSeal(button,stop.x,stop.y);
  if(!same&&sealsMoving&&!reduceMotion.matches)fadeSeal(n,ink);
  else{
   if(!same){n.fade?.cancel();n.fade=null}
   button.style.opacity=ink;
   button.inert=!!n.fade
  }
  const count=group.sites.length;
  if(n.group?.sites.length!==count){
   button.querySelector('span').textContent=count;
   button.setAttribute('aria-label','Zoom to '+count+' sites near '+n.site.town)
  }
  n.group=group;n.x=stop.x;n.y=stop.y;n.dx=stop.x-x;n.dy=stop.y-y
 }
 sealsMoving=moving
}
// Start at the true coordinates. Only the red counts can move.
function groupStops(){
 const groups=groupPlan(),stops=new Map();
 for(const n of groupNodes){
  const group=groups.get(n);
  const [x,y]=project(n.site.lon,n.site.lat);
  if(!group||!inside(x,y))continue;
  const radius=group.sites.length>1?20:11;
  stops.set(n.site,{n,group,x,y,dx:radius,dy:radius})
 }
 return stops
}
// A group can split over the course of one wheel step. Lay out its
// count last so the split cannot obscure a building or its name.
function placeSeal(stop,controls,occupied){
 const {x,y,side=1,rx=0,ry=0}=stop;
 function fits(u,v){
  return edgeInk(u,v,18,18,controls)>=.5&&
   !occupied.some(b=>Math.abs(u-b.x)<b.dx+20.5&&Math.abs(v-b.y)<b.dy+20.5)
 }
 function place(u,v){
  stop.x=u;stop.y=v;
  stop.ink=edgeInk(u,v,18,18,controls);
  occupied.push(stop)
 }
 if(!rx&&fits(x,y))return place(x,y);
 // Prefer the side opposite the cartouche, then above and below.
 for(const [dx,dy] of [
  [-side*(rx+21),-ry*.55],[-side*(rx+21),ry*.55],
  [-side*rx,-ry-21],[-side*rx,ry+21],[0,-ry-21],[0,ry+21],[side*(rx+21),0]
 ]){
  if(fits(x+dx,y+dy))return place(x+dx,y+dy)
 }
 // In a tight corner the closest opening lies against one or two
 // other marks. Try only their edges within two seal widths.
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
// Only offer the inset when it adds sites and leaves the drawing clear.
const region=$('#region'),extraCount=$('#region b'),inset=$('#region canvas').getContext('2d');
function drawRegion(obstacles,artwork){
 // One more map on each side. At street scale keep roughly 18 km
 // across, enough to see the neighbouring districts of Kyoto.
 const scale=Math.max(base,Math.min(camera.scale/3,Math.max(w,h)/.16));
 const ratio=scale/camera.scale;
 const points=[];
 let extra=0;
 for(const site of within){
  const [u,v]=project(site.lon,site.lat);
  const x=(u-w/2)*ratio,y=(v-h/2)*ratio;
  if(!inside(w/2+x,h/2+y))continue;
  const local=inside(u,v);
  if(!local)extra++;
  points.push({x,y,local})
 }
 if(!extra)return;
 const size=Math.min(120,Math.max(84,Math.floor(Math.min(w,h)*.245)));
 const dx=(size+8)/2,left=dx+10,right=w-left;
 const occupied=obstacles.concat(artwork);
 // On a crowded sheet the tally alone still opens the wider view.
 const mapHeight=Math.round(size*h/w);
 for(const height of [mapHeight+28,32]){
  const dy=height/2,top=obstacles[0].y+obstacles[0].dy+dy+8,bottom=h-dy-10;
  // Try the corners first. In Kyoto there can be a clear margin
  // between the two lakeside temples even when every corner is occupied.
  const positions=[[left,bottom],[left,top],[right,top],[right,bottom]];
  for(let y=top+12;y<bottom;y+=12)positions.push([left,y],[right,y]);
  const place=positions.find(([x,y])=>edgeInk(x,y,dx,dy,occupied)>0);
  if(!place)continue;
  const [x,y]=place;
  obstacles.push({x,y,dx,dy});
  region.style.left=x-dx+'px';region.style.top=y-dy+'px';
  region.style.width=2*dx+'px';region.style.height=height+'px';
  inset.canvas.hidden=height===32;
  if(!inset.canvas.hidden)drawDistrict(scale,points);
  const label=extra+' more '+(extra===1?'site':'sites');
  extraCount.textContent='+'+extra;
  region.setAttribute('aria-label','Zoom out to include '+label+' nearby');
  region.hidden=false;
  region.onclick=event=>{
   if(event.detail&&dragged)return;
   frame.focus({preventScroll:true});
   travel({...camera,scale})
  };
  return
 }
}
function drawDistrict(scale,points){
 const pen=inset,ratio=pen.canvas.width/w,k=ratio*scale;
 const lon=w/(2*scale*east),lat=h/(2*scale);
 const height=Math.round(h*ratio);
 if(pen.canvas.height!==height)pen.canvas.height=height;
 pen.setTransform(k*east,0,0,-k,pen.canvas.width/2,height/2);
 pen.fillStyle='#b3cacc';pen.fillRect(-lon,-lat,2*lon,2*lat);
 for(const lines of [shores,lakes,rivers]){
  pen.beginPath();
  for(const line of lines){
   const [l,t,r,b]=bounds.get(line);
   if(Math.max(t-b,r-l)*k<5||l>camera.lon+lon||r<camera.lon-lon||
      b>camera.lat+lat||t<camera.lat-lat)continue;
   pen.moveTo(line[0]-camera.lon,line[1]-camera.lat);
   for(let i=2;i<line.length;i+=2)pen.lineTo(line[i]-camera.lon,line[i+1]-camera.lat)
  }
  if(lines!==rivers){
   pen.fillStyle=lines===shores?'#faedcd':'#b3cacc';pen.fill('evenodd')
  }
  pen.lineWidth=1.5/k;pen.strokeStyle='#759080';pen.stroke()
 }
 pen.setTransform(ratio,0,0,ratio,pen.canvas.width/2,height/2);
 const width=w*scale/camera.scale,depth=h*scale/camera.scale;
 pen.lineWidth=2.5/ratio;pen.strokeStyle='#a0341b';
 pen.strokeRect(-width/2,-depth/2,width,depth);
 for(const {x,y,local} of points){
  pen.beginPath();pen.arc(x,y,4.5/ratio,0,2*Math.PI);
  pen.fillStyle=local?'#a0341b':'#503722';pen.fill()
 }
}

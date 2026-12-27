'use strict';
// Merge the closest pair of stops into the higher-ranked one. Each
// split keeps one seal anchored and releases the next at its true site.
// Neither the hierarchy nor its counts depend on the viewport.
function siteGroups(order){
 const nodes=order.map(site=>({site,at:0}));
 const pairs=[];
 nodes.forEach((a,i)=>{
  for(const b of nodes.slice(i+1)){
   const distance=Math.hypot((a.site.lon-b.site.lon)*east,a.site.lat-b.site.lat);
   pairs.push({a,b,distance})
  }
 });
 for(const {a,b,distance} of pairs.sort((p,q)=>p.distance-q.distance)){
  if(a.parent||b.parent)continue;
  b.parent=a;
  // The 40px hit areas need a little space between their centres.
  b.at=42/distance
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
 const width=pair?Math.min(w-112,w/2):w-112;
 const height=pair?Math.min(h-116,h/2):h-116;
 const fit=Math.min(width/((r-l)*east),height/(t-b));
 const scale=Math.min(maxScale,Math.max(fit,split*1.02));
 return {scale,lon:(l+r)/2+24/(east*scale),lat:(t+b)/2+22/scale}
}
const explore=$('#explore'),tally=$('#explore b'),groupLayer=$('#groups');
let overview=null,groupOrder,groupNodes;
function inView(site){
 return inside(...project(site.lon,site.lat))
}
function updateExplorer(){
 explore.hidden=!within.length;
 const local=within.filter(inView).length;
 const unit=local===1?'site':'sites';
 const count=local+' '+unit+' in view';
 if(tally.textContent!==String(local)){
  tally.textContent=local;
  $('#unit').textContent=unit
 }
 const action=overview?'Return to previous view':local?'Explore sites here':'Show sites across Japan';
 const label=count+' out of '+within.length+' sites. '+action;
 if(explore.getAttribute('aria-label')!==label)explore.setAttribute('aria-label',label);
 if(overview&&!within.length)setOverview(null)
}
function setOverview(origin){
 overview=origin;
 $('#views').classList.toggle('exploring',!!origin);
 explore.setAttribute('aria-pressed',String(!!origin));
 groupLayer.classList.toggle('local',!origin);
 tip.hidden=true;
 hideTip()
}
function enterOverview(){
 if(active)back(true);
 stopMotion();
 setOverview({...saveCamera(),focusSite})
}
function leaveOverview(){
 const {x,y,z,view:name,focusSite:previous}=overview;
 setOverview(null);
 focusSite=previous;
 travel(name?destination(name):{lon:x,lat:y,scale:z*base},name)
}
explore.onclick=event=>{
 if(overview){leaveOverview();return}
 enterOverview();
 // Tab from the map reaches the first mark, ahead of the toolbar.
 if(!event.detail)frame.focus({preventScroll:true});
 if(within.some(inView))draw();
 else go('all')
};
// A different filter may put every matching sight outside the district
// just opened. Show the new selection across Japan.
function fitMatches(){
 if(overview&&within.length&&within!==groupOrder&&!within.some(inView))go('all')
}
index.addEventListener('input',fitMatches);
index.addEventListener('click',fitMatches);
frame.addEventListener('keydown',event=>{
 if(event.key==='Escape'&&overview){
  event.stopPropagation();leaveOverview();explore.focus({preventScroll:true})
 }
});
function seal(site){
 const ctx=surface(120,120);
 ctx.scale(3,3);ctx.translate(20,20);
 const rand=brush(107*site.num);
 const rx=16.3,ry=18;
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
 button.append($('#groupKey small').cloneNode(true));
 button.onclick=e=>{
  if(e.detail&&dragged)return;
  clear();
  frame.focus({preventScroll:true});
  if(!overview)enterOverview();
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
 if(groupOrder!==within){
  groupOrder=within;
  groupNodes=siteGroups(within);
  groupLayer.replaceChildren()
 }
 return groupsAt(groupNodes,camera.scale)
}
function drawGroups(groups,controls){
 const singles=new Set(),stops=[];
 for(const n of groupNodes){
  const group=groups.get(n);
  const [x,y]=project(n.site.lon,n.site.lat);
  const many=group?.sites.length>1;
  if(group){
   const radius=many?20:11;
   stops.push({site:n.site,x,y,dx:radius,dy:radius});
   if(!many)singles.add(n.site)
  }
  const ink=many?edgeInk(x,y,17,18,controls):0;
  positionSeal(n,group,x,y,ink)
 }
 return {singles,stops}
}
function positionSeal(n,group,x,y,ink){
 if(!ink){
  if(n.button)n.button.hidden=true;
  return
 }
 const button=n.button??=groupButton(n);
 button.hidden=false;
 button.style.opacity=ink;button.inert=ink<.25;
 button.style.transform='translate('+(x-20)+'px,'+(y-20)+'px)';
 const count=group.sites.length;
 if(n.group?.sites.length!==count){
  button.querySelector('span').textContent=count;
  button.setAttribute('aria-label','Zoom to '+count+' sites near '+n.site.town)
 }
 n.group=group;n.x=x;n.y=y
}
// Tuck small seals opposite the cartouche. If that space is taken,
// use the margin above or below the drawing. Decide against the ink
// first, so a toolbar never pushes a count around as the sheet moves.
function localSeals(groups,artwork,controls){
 const placed=[];
 for(const n of groupNodes){
  const group=groups.get(n);
  if(!group||group.sites.length<2){
   if(n.button)n.button.hidden=true;
   continue
  }
  const anchor=artwork.get(n.site);
  const [x,y]=project(n.site.lon,n.site.lat);
  const offsets=anchor?[
   [-anchor.side*(anchor.dx+19),-anchor.dy*.55],
   [0,-anchor.dy-21],[0,anchor.dy+21]
  ]:[[0,0]];
  const obstacles=[...artwork.values(),...placed].filter(a=>a!==anchor);
  let ink=0,u=x,v=y;
  for(const [dx,dy] of offsets){
   let gap=Infinity;
   for(const a of obstacles){
    gap=Math.min(gap,Math.max(Math.abs(x+dx-a.x)-a.dx,Math.abs(y+dy-a.y)-a.dy))
   }
   const room=smooth((gap-17)/5);
   if(room>ink){ink=room;u=x+dx;v=y+dy}
   if(ink===1)break
  }
  ink*=edgeInk(u,v,16,18,controls);
  positionSeal(n,group,u,v,ink);
  if(ink)placed.push({x:u,y:v,dx:17,dy:19})
 }
 return placed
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

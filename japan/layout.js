'use strict';
// Plan in projected degrees across the whole sheet, before clipping to a
// viewport. A pan cannot promote an item when a neighbour leaves the frame.
function box(lon,lat,rx,ry,dx=0,dy=0){
 return {x:lon*east,y:-lat,lon,lat,rx,ry,dx,dy}
}
// A profile grows more slowly than the map. Once the whole drawing fits
// between the surveyed lines it stays clear, even through a reversed zoom.
function passClearance(lines){
 const cells=new Map(),step=.05;
 const cell=x=>Math.floor(x/step);
 for(const line of lines){
  for(let i=2;i<line.length;i+=2){
   const x=line[i-2]*east,y=line[i-1],u=line[i]*east,v=line[i+1];
   const segment={x,y,u,v};
   for(let a=cell(Math.min(x,u));a<=cell(Math.max(x,u));a++){
    for(let b=cell(Math.min(y,v));b<=cell(Math.max(y,v));b++){
     const key=a*1024+b;
     if(!cells.has(key))cells.set(key,[]);
     cells.get(key).push(segment)
    }
   }
  }
 }
 // Distances from the anchor to the four edges of the protected area
 // are positive, even for an inscription placed to one side of a site.
 return (lon,lat,west,eastward,south,north,start,limit=maxScale)=>{
  const x=lon*east;
  const left=cell(x-west/start),right=cell(x+eastward/start);
  const bottom=cell(lat-south/start),upper=cell(lat+north/start);
  for(let a=left;a<=right;a++)for(let b=bottom;b<=upper;b++){
   const near=cells.get(a*1024+b);
   if(!near)continue;
   for(const s of near){
    const l=s.x-x,r=s.u-x,t=s.y-lat,d=s.v-lat;
    // A segment clears a rectangle along either coordinate axis or
    // along its own normal. Take the earliest of those three scales.
    const dx=Math.max(Math.min(l,r)/eastward,-Math.max(l,r)/west);
    if(dx*start>=1)continue;
    const dy=Math.max(Math.min(t,d)/north,-Math.max(t,d)/south);
    if(dy*start>=1)continue;
    const nx=d-t,ny=l-r,dot=nx*l+ny*t;
    const extent=(nx*dot>0?eastward:west)*Math.abs(nx)+(ny*dot>0?north:south)*Math.abs(ny);
    const gap=Math.max(dx,dy,extent?Math.abs(dot)/extent:0);
    if(gap*start>=1)continue;
    start=1/gap;
    if(start>limit)return Infinity
   }
  }
  return start
 }
}
const clearPasses=passClearance([...geography.roads,...geography.rivers]);
function planLandscape(){
 const smallestProfile=.62;
 const mountains=reservations(.08,maxScale),houses=reservations(.07,maxScale);
 const relief=[],settlements=[];
 function profile(lon,lat,value,local){
  const seed=Math.round(lon*1e5+lat*1e6),random=brush(seed);
  const size=local?72+64*random():46+42*random();
  const height=local?15+Math.min(25,value*.068):14+value*.005;
  const spot=box(lon,lat,.45*size,height*.8);
  const first=local?620:Math.max(32,220000/value);
  // Include the pine tips, the rear peak and room for the widest pen.
  const margin=14/smallestProfile;
  const half=Math.max(.525*size,.18*size+27)+margin;
  const clearance=clearPasses(lon,lat,half,half,.26*height+margin,1.26*height+margin,
   first,maxScale/smallestProfile);
  if(!Number.isFinite(clearance))return;
  const start=mountains.clearFrom(spot,Math.max(first,smallestProfile*clearance));
  if(start>=maxScale)return;
  mountains.reserve(spot,start);
  relief.push({lon,lat,seed,size,height,start,clearance})
 }
 for(const [lon,lat,value] of geography.peaks)profile(lon,lat,value,false);
 for(const [lon,lat,value] of geography.ridges)profile(lon,lat,value,true);
 // Choose a drawing once, on the whole sheet. Keep identical rooflines
 // apart at the first scale where both villages can be seen.
 const copies=Array.from({length:villageCount},()=>reservations(.2,maxScale));
 for(const [lon,lat] of geography.villages){
  const place=box(lon,lat,27,15);
  // The widest village spans 48 pixels at full scale. Keep room
  // for the wash and the wandering edge of the road or river.
  const clear=clearPasses(lon,lat,40,40,19,19,550);
  if(clear>=maxScale)continue;
  const start=houses.clearFrom(place,clear);
  if(start>=maxScale)continue;
  houses.reserve(place,start);
  const nearby=box(lon,lat,70,52);
  const random=brush(Math.round(lon*1e5+lat*1e6));
  const first=Math.floor(random()*villageCount);
  let drawing;
  for(let i=0;i<villageCount;i++){
   drawing=(first+i)%villageCount;
   if(copies[drawing].clearFrom(nearby,start)===start)break
  }
  copies[drawing].reserve(nearby,start);
  settlements.push({lon,lat,start,drawing})
 }
 return {relief,settlements}
}
function planNames(order,small,controls){
 const layout=reservations(1,maxScale),names=[],pins=[];
 const size=small?18:23;
 // Give the district views more weight than very close zooms. These
 // ranges are in projected pixels per degree at full stamp size.
 const largest=nameScale(maxScale);
 const [district,close]=small?[1700,2700]:[2850,4500];
 for(const s of order){
  // Bound both axes so narrow pagodas and broad halls share a scale.
  const [,,sw,sh]=s.drawing;
  const art=Math.round(Math.min(small?55:82,(small?64:90)*sw/sh));
  const {width,height}=dimensions(s,size,art);
  const rx=width/2+3,ry=height/2+3;
  // Choose one side for the entire zoom. Prefer a short leader and a
  // clear approach at district scale, without losing sites on the overview.
  const x=rx+10,y=ry+14;
  const candidates=[[0,0],[width*.38,0],[-width*.38,0],[0,-height*.46],[0,height*.46],
   [x,0],[-x,0],[0,-y],[0,y],[x,-y],[-x,-y],[x,y],[-x,y],[x*.38,-y],[-x*.38,-y],[x*.38,y],[-x*.38,y]];
  let choice;
  for(const [dx,dy] of candidates){
   // A centred site must still be selectable below the view buttons.
   if(s===focusSite&&(dx||dy)&&edgeInk(w/2+dx*largest,h/2+dy*largest,rx*largest,ry*largest,controls)<1)continue;
   const b=box(s.lon,s.lat,rx,ry,dx,dy);
   const start=layout.clearFrom(b,5);
   if(start>=maxScale)continue;
   let score=start*(1+Math.hypot(dx,dy)/250);
   if(choice&&score>=choice.score)continue;
   // Keep the position fixed across a range of scales. A route next to
   // the anchor may cross the far side of a label as the paper expands.
   for(let z=Math.max(start,district);z<maxScale;z*=1.2){
    const lon=s.lon+dx/(z*east),lat=s.lat-dy/z;
    if(clearPasses(lon,lat,rx-4,rx-4,ry-4,ry-4,z,z)>z)score+=start*(z<close ? .65 : .14);
    if(choice&&score>=choice.score)break
   }
   if(!choice||score<choice.score)choice={b,start,score};
   if(score===5)break
  }
  const {b,start}=choice||{b:box(s.lon,s.lat,rx,ry),start:maxScale};
  const side=Math.sign(b.dx)||(s.num%3===0?-1:1);
  if(start<maxScale)layout.reserve(b,start);
  pins.push({s,b,size,art,side,start})
 }
 // Dots may precede a full cartouche, but must not displace one.
 for(const pin of pins){
  const dot=box(pin.s.lon,pin.s.lat,18,18);
  const start=layout.clearFrom(dot,5,pin.start,pin.start);
  pin.dot=start;
  if(start<pin.start)layout.reserve(dot,start,pin.start)
 }
 function nameAt(lon,lat,name,size,major){
  const b=box(lon,lat,size*.67,name.length*size*.5+4);
  const start=layout.clearFrom(b,major?18:320);
  if(start>=maxScale)return;
  layout.reserve(b,start);
  names.push({lon,lat,name,size,start,major})
 }
 for(const [lon,lat,name] of towns)nameAt(lon,lat,name,small?19:26,true);
 for(const [lon,lat,name] of geography.posts){
  if(name!=='京都'&&!towns.some(t=>t[2]===name))nameAt(lon,lat,name,16,false)
 }
 // Fit the boats around the inscriptions, including ones just out of view.
 const width=small?48:84;
 const boats=[[133,40.8],[146.5,36.8],[141.7,31.2],[132,27.7]].map(([lon,lat],drawing)=>{
  const hull=box(lon,lat,width/2,width/3);
  return {lon,lat,drawing,width,start:layout.clearFrom(hull,5)}
 });
 return {pins,names,boats}
}

// Keep the dot through the handover. Its own arrival can still be
// underway when the cartouche starts to appear.
function inscription(z,{start,dot}){
 const alpha=reveal(z,Math.min(start,dot));
 const full=dot<start?reveal(z,start):1;
 return {alpha,full}
}
function boatInk(z,start){return reveal(z,start,.18,125/nameScale(125))}
// Beyond district scale, let the smaller buildings resolve without
// moving the ends of long leaders too fast. Reserve 140 px for
// controls and clearance around the tallest cartouche (160 px).
function nameScale(scale){
 const ratio=scale/3200;
 if(ratio<=1)return .62+.38*Math.sqrt(ratio);
 const limit=Math.max(1,Math.min(1.55,(h-140)/160));
 return Math.min(limit,1+.26*Math.log(ratio))
}
function reliefScale(scale){return Math.min(1,.44+.56*Math.sqrt(scale/3200))}

// A narrow pass can admit a smaller silhouette first. Let it grow
// with the paper until the whole profile fits at its normal size.
function ridgeScale(scale,clearance){return Math.min(reliefScale(scale),scale/clearance)}

'use strict';
// Plan in projected degrees across the whole sheet, before clipping to a
// viewport. A pan cannot promote an item when a neighbour leaves the frame.
function box(lon,lat,rx,ry,dx=0,dy=0){
 return {x:lon*east,y:-lat,lon,lat,rx,ry,dx,dy}
}
// A profile grows more slowly than the map. Once the whole drawing fits
// between the surveyed lines it stays clear, even through a reversed zoom.
const smallestProfile=.62;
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
 return (lon,lat,width,height,start)=>{
  // Allow for the widest pen, its lateral drift and a strip of paper.
  // The rear peak rises above the anchor and the pines extend below it.
  const margin=14/smallestProfile;
  const half=Math.max(.525*width,.18*width+27)+margin;
  const top=1.26*height+margin,foot=.26*height+margin;
  const x=lon*east;
  const left=cell(x-half/start),right=cell(x+half/start);
  const bottom=cell(lat-foot/start),north=cell(lat+top/start);
  for(let a=left;a<=right;a++)for(let b=bottom;b<=north;b++){
   const near=cells.get(a*1024+b);
   if(!near)continue;
   for(const s of near){
    const l=s.x-x,r=s.u-x,t=s.y-lat,d=s.v-lat;
    // A segment clears a rectangle along either coordinate axis or
    // along its own normal. Take the earliest of those three scales.
    const dx=Math.max(Math.min(l,r),-Math.max(l,r));
    if(dx*start>=half)continue;
    const dy=Math.max(Math.min(t,d)/top,-Math.max(t,d)/foot);
    if(dy*start>=1)continue;
    const nx=d-t,ny=l-r,dot=nx*l+ny*t;
    const extent=half*Math.abs(nx)+(ny*dot>0?top:foot)*Math.abs(ny);
    const gap=Math.max(dx/half,dy,extent?Math.abs(dot)/extent:0);
    if(gap*start<1)start=1/gap;
    if(start*smallestProfile>=maxScale)return Infinity
   }
  }
  return start
 }
}
function planLandscape(){
 const clearPasses=passClearance([...geography.roads,...geography.rivers]);
 const mountains=reservations(.08,maxScale),houses=reservations(.07,maxScale);
 const relief=[],settlements=[];
 function profile(lon,lat,value,local){
  const seed=Math.round(lon*1e5+lat*1e6),random=brush(seed);
  const size=local?72+64*random():46+42*random();
  const height=local?15+Math.min(25,value*.068):14+value*.005;
  const spot=box(lon,lat,.45*size,height*.8);
  const first=local?620:Math.max(32,220000/value);
  const clearance=clearPasses(lon,lat,size,height,first);
  if(!Number.isFinite(clearance))return;
  const start=mountains.clearFrom(spot,Math.max(first,smallestProfile*clearance));
  if(start>=maxScale)return;
  mountains.reserve(spot,start);
  relief.push({lon,lat,seed,size,height,start,clearance})
 }
 for(const [lon,lat,value] of geography.peaks)profile(lon,lat,value,false);
 for(const [lon,lat,value] of geography.ridges)profile(lon,lat,value,true);
 for(const [lon,lat] of geography.villages){
  const place=box(lon,lat,27,15);
  const start=houses.clearFrom(place,550);
  if(start>=maxScale)continue;
  houses.reserve(place,start);
  settlements.push({lon,lat,start,seed:Math.round(lon*100000+lat*1e6)})
 }
 return {relief,settlements}
}
function planNames(order,small){
 const layout=reservations(.32,maxScale),names=[],pins=[];
 const size=small?18:23;
 const illustrated=[];
 for(const s of order){
  // Do not repeat the same building drawing at neighbouring sites.
  const draw=s.symbol<10&&!illustrated.some(t=>s.symbol===t.symbol&&Math.hypot(t.lon-s.lon,t.lat-s.lat)<.12);
  if(draw)illustrated.push(s);
  const art=draw?Math.round((small?55:82)*(s.symbol===1?.55:1)):0;
  const side=s.num%3===0?-1:1;
  const {width,height}=dimensions(s,size,art);
  const candidates=[[0,0],[width*.38,0],[-width*.38,0],[0,-height*.46],[0,height*.46]];
  let choice;
  for(const [dx,dy] of candidates){
   const b=box(s.lon,s.lat,width/2+3,height/2+3,dx,dy);
   const start=layout.clearFrom(b,5);
   if(!choice||start<choice.start)choice={b,start};
   if(start===5)break
  }
  const {b,start}=choice;
  layout.reserve(b,start);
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
 return {pins,names}
}

// Keep the dot through the handover. Its own arrival can still be
// underway when the cartouche starts to appear.
function inscription(z,{start,dot}){
 const alpha=reveal(z,Math.min(start,dot));
 const full=dot<start?reveal(z,start):1;
 return {alpha,full}
}
function nameScale(scale){return Math.min(1,.62+.38*Math.sqrt(scale/3200))}
function reliefScale(scale){return Math.min(1,.44+.56*Math.sqrt(scale/3200))}

// A narrow pass can admit a smaller silhouette first. Let it grow
// with the paper until the whole profile fits at its normal size.
function ridgeScale(scale,clearance){return Math.min(reliefScale(scale),scale/clearance)}

'use strict';
// Plan in projected degrees across the whole sheet, before clipping to a
// viewport. A pan cannot promote an item when a neighbour leaves the frame.
function box(lon,lat,rx,ry,dx=0,dy=0){
 return {x:lon*east,y:-lat,lon,lat,rx,ry,dx,dy}
}
function planLandscape(){
 const mountains=reservations(.08,maxScale),houses=reservations(.07,maxScale);
 const relief=[],settlements=[];
 function profile(lon,lat,value,local){
  const seed=Math.round(lon*1e5+lat*1e6),random=brush(seed);
  const size=local?72+64*random():46+42*random();
  const height=local?15+Math.min(25,value*.068):14+value*.005;
  const spot=box(lon,lat,.45*size,height*.8);
  const start=mountains.clearFrom(spot,local?620:Math.max(32,220000/value));
  if(start>=maxScale)return;
  mountains.reserve(spot,start);
  relief.push({lon,lat,seed,size,height,start})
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

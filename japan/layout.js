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
const clearRoads=passClearance(geography.roads);
const clearPasses=passClearance([...geography.roads,...geography.rivers]);
const clearLakes=passClearance(geography.lakes);
const clearCoast=passClearance(geography.shores);
function clearBanks(...args){return Math.max(clearCoast(...args),clearLakes(...args))}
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
  const reach=Math.max(.525*size,.18*size+27);
  const half=reach+margin;
  const clearance=clearPasses(lon,lat,half,half,.26*height+margin,1.26*height+margin,
   first,maxScale/smallestProfile);
  if(!Number.isFinite(clearance))return;
  const start=mountains.clearFrom(spot,Math.max(first,smallestProfile*clearance));
  if(start>=maxScale)return;
  mountains.reserve(spot,start);
  // The skyline extends farther above the foot than below it.
  const extent=box(lon,lat,reach+5,.76*height+5,0,-.5*height);
  relief.push({lon,lat,seed,size,height,start,clearance,extent});
  // Villages use unscaled camera coordinates. Protect the ridge from
  // the earliest scale at which both drawings might be visible.
  houses.reserve(extent,Math.max(550,start*reliefScale(550)))
 }
 for(const [lon,lat,value] of geography.peaks)profile(lon,lat,value,false);
 for(const [lon,lat,value] of geography.ridges)profile(lon,lat,value,true);
 // Choose a drawing once, on the whole sheet. Keep identical rooflines
 // apart at the first scale where both villages can be seen.
 const copies=Array.from({length:villageCount},()=>reservations(.2,maxScale));
 for(const [lon,lat] of geography.villages){
  const place=box(lon,lat,27,19);
  // The widest village spans 48 pixels at full scale. Keep room
  // for the wash and the wandering edge of the road or river.
  const inland=clearBanks(lon,lat,34,34,20,20,550);
  if(inland>=maxScale)continue;
  const clear=clearPasses(lon,lat,40,40,19,19,inland);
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
// At first the drawing occupies half its normal size. Keep its growth
// below the rate of zoom so it never swells relative to the paper.
function buildingSize(ratio){return Math.min(1,.5*ratio**.75)}

function postOffsets(size,ry){
 const x=size*2,y=ry+size;
 return [[x,0],[-x,0],[0,-y],[0,y],[-x,-y],[x,y],[x,-y],[-x,y]]
}

// Keep the name and its post on the same bank. A column clear at
// first sight can still cross an inlet as it approaches the post.
// Only move it if every other name can keep its original zoom range.
function fitPostByWater(layout,b,label){
 const {lon,lat,rx,ry,start}=b;
 // Keep at least a pixel around the post. The rectangle spanning it
 // and the column covers every intermediate position during zoom.
 function clearance(dx,dy,rx,ry){
  return clearBanks(lon,lat,Math.max(1,rx-dx),Math.max(1,rx+dx),
                    Math.max(1,ry+dy),Math.max(1,ry-dy),start)
 }
 const original=clearance(b.dx,b.dy,rx,ry);
 if(original===start)return;
 // Sample from halfway through the fade. Check roads and rivers
 // separately at the first two steps when the name is still new.
 function crossings(dx,dy){
  let count=0,early=0;
  const end=maxScale/nameScale(maxScale);
  for(let z=start*1.09;z<=end;z*=1.2){
   const x=lon+dx/(z*east),y=lat-dy/z;
   if(clearPasses(x,y,rx,rx,ry,ry,z,z)>z){
    count++;
    if(z<start*1.5)early++
   }
  }
  return {count,early}
 }
 const {size}=label;
 const offsets=[[size,0],[-size,0],...postOffsets(size,ry)];
 const choices=offsets.map(([dx,dy])=>({dx,dy,score:clearance(dx,dy,rx,ry)}));
 let limit;
 for(const {dx,dy,score} of choices.sort((a,b)=>a.score-b.score)){
  if(score>=original)break;
  const next=box(lon,lat,rx,ry,dx,dy);
  if(!layout.relocate(b,next,()=>{
   // Even on a narrow spit the centre must stay on the post’s side.
   if(clearance(dx,dy,0,0)>start)return false;
   limit??=crossings(b.dx,b.dy);
   const hits=crossings(dx,dy);
   return hits.count<=limit.count&&hits.early<=limit.early
  }))continue;
  label.dx=dx;label.dy=dy;
  break
 }
}

// Several routes can record the same town at different stops. Within
// one two-character column at district scale (32 px at 3,200 px/degree),
// use the first stop, which is also where a place search takes the reader.
function distinctPosts(posts){
 const byName=new Map();
 return posts.filter(([lon,lat,name])=>{
  const nearby=byName.get(name)||[];
  if(nearby.some(([x,y])=>Math.hypot((x-lon)*east,y-lat)<.01))return false;
  nearby.push([lon,lat]);
  byName.set(name,nearby);
  return true
 })
}
const labelledPosts=distinctPosts(geography.posts);

function planNames(order,small){
 const layout=reservations(1,maxScale),names=[],pins=[];
 const size=small?18:23;
 // Give the district views more weight than very close zooms. These
 // ranges are in projected pixels per degree at full stamp size.
 const [district,close]=small?[1700,2700]:[2850,4500];
 for(const s of order){
  // Bound both axes so narrow pagodas and broad halls share a scale.
  const [,,sw,sh]=s.drawing;
  const art=Math.round(Math.min(small?55:82,(small?64:90)*sw/sh));
  const {bw,bh,cw,ch,height}=dimensions(s,size,art);
  const rx=bw/2+3,ry=bh/2+3;
  const building=box(s.lon,s.lat,rx,ry);
  const initial=buildingSize(1);
  const miniature=box(s.lon,s.lat,rx*initial,ry*initial);
  // Keep the country view at dot scale. Allow a miniature once a
  // projected degree spans 300 drawing units, then wait for the
  // coast to clear its footprint. It grows more slowly than the map.
  const inland=clearCoast(s.lon,s.lat,miniature.rx,miniature.rx,miniature.ry,miniature.ry,300);
  // On Chikubu the island can grow only as far as the lake allows.
  // Wait for land under the miniature, then the wider oval to its west.
  const island=s===hogon;
  const start=Math.max(layout.clearFrom(miniature,inland),initial*layout.clearFrom(building,inland),
   island?Math.max(1200,bw*17):0);
  // Wait until district scale for the full oval, even if there is
  // space beside an isolated building on the regional sheet.
  const first=Math.max(550,1.20*start,island?bw*56:0),f=buildingSize(first/start);
  const preferred=s.num%3===0?-1:1;
  let choice;
  for(const side of [preferred,-preferred]){
   function candidate(dy){
    const pair=k=>{
     const top=Math.min(-bh*k/2,dy-ch/2),bottom=Math.max(bh*k/2,dy+ch/2);
     return box(s.lon,s.lat,(bw*k+cw)/2+3,(bottom-top)/2+3,side*cw/2,(top+bottom)/2)
    };
    const b=pair(1),early=pair(f);
    // Test the full sweep from the site to the outer edge of the
    // cartouche, so the name cannot land across a strait.
    const dry=clearCoast(s.lon,s.lat,b.rx-b.dx,b.rx+b.dx,b.ry+b.dy,b.ry-b.dy,first);
    const label=dry===first&&layout.clearFrom(early,first)===first?first:layout.clearFrom(b,dry);
    let score=dy?label*1.3:label;
    const water=bank.get(s);
    if(water&&water.u*side>.24&&water.d*close<bw+cw)score+=2*label;
    // Broad channels are filled like lakes. Beside a bend, try hanging
    // the oval higher or lower before sacrificing a district label.
    // Chikubu's shoreline expands with the drawing itself.
    let wet=false;
    for(let z=Math.max(label,district);z<maxScale;z*=1.2){
     const lon=s.lon+side*(bw+cw)/(2*z*east),lat=s.lat-dy/z;
     if(!island&&clearLakes(lon,lat,cw/2,cw/2,ch/2,ch/2,z,z)>z){
      score+=label;
      wet=true
     }
     if(clearPasses(lon,lat,cw/2,cw/2,ch/2,ch/2,z,z)>z)score+=label*(z<close ? .65 : .14)
    }
    if(!choice||score<choice.score)choice={b,label,side,dy,score};
    return wet
   }
   if(candidate(0)){
    const shift=Math.round(ch*.38);
    candidate(shift);
    candidate(-shift)
   }
  }
  // Measure the zoom where even the full drawing clears the road.
  // Below 1,000 px/degree the sheet is too small to show crossings.
  const roadClearance=clearRoads(s.lon,s.lat,art/2,art/2,height/2,height/2,1000,Infinity);
  pins.push({s,size,art,bw,bh,cw,ch,start,roadClearance,label:choice.label,side:choice.side,dy:choice.dy});
  layout.reserve(building,start);
  layout.reserve(choice.b,choice.label)
 }
 // Dots may precede a full cartouche, but must not displace one.
 // At the smallest name scale (.62), leave 32px between centres
 // for the 22px buttons and some space beside them for counts.
 for(const pin of pins){
  const dot=box(pin.s.lon,pin.s.lat,26,26);
  const start=layout.clearFrom(dot,5,pin.start,pin.start);
  pin.dot=start;
  if(start<pin.start)layout.reserve(dot,start,pin.start)
 }
 const columns=[];
 function nameAt(lon,lat,name,size,major){
  let b=box(lon,lat,size*.67,name.length*size*.5+4);
  let start=layout.clearFrom(b,major?18:320);
  if(start>=maxScale)return;
  // A post can sit on a bridge or a junction. Choose an adjacent
  // column once, keeping it on the same side throughout the zoom.
  if(!major&&clearPasses(lon,lat,b.rx+6,b.rx+6,b.ry+6,b.ry+6,start,start)>start){
   let best=Infinity;
   for(const [dx,dy] of postOffsets(size,b.ry)){
    const column=box(lon,lat,b.rx,b.ry,dx,dy);
    let at=layout.clearFrom(column,start);
    // For a post on a junction, wait for a clear patch on the side
    // that opens up first. Keep its offset fixed through the zoom.
    while(at<Math.min(start*2,best,maxScale)){
     const x=lon+dx/(at*east),y=lat-dy/at;
     if(clearPasses(x,y,b.rx+6,b.rx+6,b.ry+6,b.ry+6,at,at)===at){
      b=column;best=at;break
     }
     at*=1.15
    }
   }
   if(best<Infinity)start=best
  }
  layout.reserve(b,start);
  const label={lon,lat,name,size,start,major,dx:b.dx,dy:b.dy};
  names.push(label);
  if(!major)columns.push([b,label])
 }
 for(const [lon,lat,name] of towns)nameAt(lon,lat,name,small?19:26,true);
 for(const [lon,lat,name] of labelledPosts){
  if(name!=='京都'&&!towns.some(t=>t[2]===name))nameAt(lon,lat,name,16,false)
 }
 for(const [b,label] of columns)fitPostByWater(layout,b,label);
 // Fit the boats around the inscriptions, including ones just out of view.
 const width=small?48:84;
 const boats=[[133,40.8],[146.5,36.8],[141.7,31.2],[132,27.7]].map(([lon,lat],drawing)=>{
  const hull=box(lon,lat,width/2,width/3);
  return {lon,lat,drawing,width,start:layout.clearFrom(hull,5)}
 });
 return {pins,names,boats,clearFrom:layout.clearFrom}
}

// Keep the dot through the handover. Its own arrival can still be
// underway when the cartouche starts to appear.
function inscription(z,{s,bw,bh,start,dot,label}){
 const alpha=reveal(z,Math.min(start,dot));
 const full=dot<start?reveal(z,start,.26):1;
 let size=buildingSize(z/start);
 // Keep the roof small until the bank has receded past its eaves.
 // The gap and miniature grow together, with no second fade.
 const bankSide=bank.get(s);
 if(bankSide){
  const {u,v,d}=bankSide;
  const radius=(Math.abs(u)*bw+Math.abs(v)*bh)/2;
  // Keep at least 44% of the drawing. Beyond .019 projected
  // degrees, leave the ordinary growth curve alone.
  const miniature=Math.max(.44,d/.019);
  size=Math.min(size,Math.max(miniature,z*d/(radius+10)))
 }
 // Where two sites are very close, finish the fade by the last
 // zoom step. Keep at least the eight per cent used by the zoom sweep.
 const remaining=maxScale/nameScale(maxScale)/label-1;
 const caption=reveal(z,label,Math.max(.08,Math.min(.18,remaining)));
 return {alpha,full,size,caption}
}
function boatInk(z,start){return reveal(z,start,.18,125/nameScale(125))}
// All sites start with the same oval. As the overview boats retire,
// individual pins grow to fill their 22px buttons ahead of the roofs.
const smallDot=7;
function dotRadius(scale){return smallDot+(11-smallDot)*reveal(scale,125,1)}
// Beyond district scale, let the smaller buildings resolve without
// overwhelming the other inscriptions. Reserve 140 px for
// controls and clearance around the tallest cartouche (160 px).
function nameScale(scale){
 const ratio=scale/3200;
 if(ratio<=1)return .62+.38*Math.sqrt(ratio);
 const limit=Math.max(1,Math.min(1.55,(h-140)/160));
 return Math.min(limit,1+.26*Math.log(ratio))
}
// Keep a whole ridge off the sheet until its crest and trees are clear
// of the inscriptions, even ones that will appear later in the zoom.
function ridgeInk(k,{start,extent}){
 const alpha=reveal(k/reliefScale(k),start,.32);
 if(!alpha)return 0;
 // A ridge is never scaled larger than the names. Half the starting
 // scale precedes its first possible appearance in name coordinates.
 const clear=plan.clearFrom(extent,start/2);
 return alpha*reveal(k/nameScale(k),clear,.32)
}
function reliefScale(scale){return Math.min(1,.44+.56*Math.sqrt(scale/3200))}

// A narrow pass can admit a smaller silhouette first. Let it grow
// with the paper until the whole profile fits at its normal size.
function ridgeScale(scale,clearance){return Math.min(reliefScale(scale),scale/clearance)}

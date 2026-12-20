'use strict';
// Opacity follows distance or scale, so reversing a gesture retraces the fade.
function smooth(t){return t<=0?0:t>=1?1:t*t*(3-2*t)}
function reveal(scale,start,width=.18){return smooth((scale/start-1)/width)}
function clearance(p,x,y,a,b,margin=12,rects=p.fixed){
 let gap=Math.min(x-a-p.left,p.right-x-a,y-b-p.top,p.bottom-y-b);
 for(const [l,t,r,d,opacity=1] of rects){
  const distance=Math.max(l-x-a,x-a-r,t-y-b,y-b-d);
  gap=Math.min(gap,Math.max(distance,margin*(1-opacity)))
 }
 return smooth(gap/margin)
}

// A label and its dot travel together. Each occupied rectangle moves as
// (lon*s+dx, -lat*s+dy), where s is the chart scale in pixels per degree.
// Find the LAST scale at which two rectangles intersect on both axes.
// From there on the name can stay in place, even when a neighbour leaves
// the screen. The grid indexes the full sweep in geographic coordinates.
function reservations(){
 const cells=new Map();
 let stamp=0;
 function span(b,s){
  const {x,y,dx,dy,a,h}=b;
  return [Math.floor(2*(x+Math.min(0,dx-a)/s)),Math.floor(2*(x+Math.max(0,dx+a)/s)),
          Math.floor(2*(y+Math.min(0,dy-h)/s)),Math.floor(2*(y+Math.max(0,dy+h)/s))]
 }
 function reserve(b,start,end=5000){
  b.end=end;
  b.start=start;
  const [left,right,top,bottom]=span(b,start);
  for(let i=left;i<=right;i++)for(let j=top;j<=bottom;j++){
   const key=i*1024+j;
   if(!cells.has(key))cells.set(key,[]);
   cells.get(key).push(b)
  }
 }
 function clearFrom(b,start,limit=5000,end=5000){
  const [left,right,top,bottom]=span(b,start),id=++stamp;
  for(let i=left;i<=right;i++)for(let j=top;j<=bottom;j++){
   const near=cells.get(i*1024+j);
   if(!near)continue;
   for(const g of near){
    if(g.seen===id)continue;
    g.seen=id;
    const x=b.x-g.x,y=b.y-g.y,u=g.dx-b.dx,v=g.dy-b.dy,a=b.a+g.a,h=b.h+g.h;
    let lo=Math.max(start,g.start),hi=Math.min(g.end,end);
    if(x){
     lo=Math.max(lo,u/x-a/Math.abs(x));hi=Math.min(hi,u/x+a/Math.abs(x))
    }else if(Math.abs(u)>=a)continue;
    if(lo>=hi)continue;
    if(y){
     lo=Math.max(lo,v/y-h/Math.abs(y));hi=Math.min(hi,v/y+h/Math.abs(y))
    }else if(Math.abs(v)>=h)continue;
    if(lo<hi){start=hi+.00001;if(start>=limit)return start}
   }
  }
  return start
 }
 return {reserve,clearFrom}
}
function block(lon,lat,dx,dy,a,h){return {x:lon,y:-lat,dx,dy,a,h}}
const wordCache=new Map();
function nameInk(name,font,angle=0){
 const key=font+'|'+angle+'|'+name;
 if(!wordCache.has(key))wordCache.set(key,lettering(name,font,angle));
 return wordCache.get(key)
}
// Limit raster memory even when the reader explores many different islands.
const stamps=new Map();
function inkStamp(item){
 const {word,color}=item,cached=stamps.get(word);
 if(cached?.color===color)return cached.stamp;
 const stamp=document.createElement('canvas');
 stamp.width=6*Math.ceil(word.a+2);stamp.height=6*Math.ceil(word.b+2);
 const ctx=stamp.getContext('2d');
 ctx.scale(3,3);drawText(ctx,word,stamp.width/6,stamp.height/6,color,2);
 if(stamps.size>=448)stamps.delete(stamps.keys().next().value);
 stamps.set(word,{color,stamp});
 return stamp
}
// Index short runs from the pen paths. Both banks of a shared border
// matter, as do small islands that a generalised outline might omit.
function borderIndex(){
 // Each triple is a vertex. Group 16 consecutive segments per run.
 const grid=new Map();
 for(const group of [paths[0],paths[1]])for(const {samples:p} of group){
  for(let k=0;k<p.length-3;k+=48){
   const end=Math.min(k+48,p.length-3);
   let l=Infinity,r=-Infinity,t=Infinity,b=-Infinity;
   for(let i=k;i<=end;i+=3){
    l=Math.min(l,p[i]);r=Math.max(r,p[i]);
    t=Math.min(t,p[i+1]);b=Math.max(b,p[i+1])
   }
   const run={l,r,t,b,p,k,end};
   for(let i=Math.floor(4*l);i<=4*r;i++)for(let j=Math.floor(4*t);j<=4*b;j++){
    const key=i*1024+j;
    if(!grid.has(key))grid.set(key,[]);
    grid.get(key).push(run)
   }
  }
 }
 return grid
}
let borders,borderPass=0;
function borderClearance(b,word,start,end){
 borders??=borderIndex();
 const id=++borderPass;
 const {x,y,dx,dy}=b,cos=Math.cos(word.angle),sin=Math.sin(word.angle);
 const cx=dx*cos+dy*sin,cy=dy*cos-dx*sin,a=word.width+1.5,h=word.height+1.5;
 const rx=(Math.abs(dx)+word.a)/start,ry=(Math.abs(dy)+word.b)/start;
 const left=x-rx,right=x+rx,top=y-ry,bottom=y+ry;
 // The chart expands around the anchor while the lettering holds its size.
 // Intersect scale intervals on both axes of the word and the segment
 // normal. A tilted strait occupies a much narrower strip than its box.
 let lo,hi,first=Infinity,last=start;
 function overlaps(min,max,l,r){
  if(min>0)hi=Math.min(hi,r/min);
  else if(min<0)lo=Math.max(lo,r/min);
  else if(r<0)return false;
  if(max>0)lo=Math.max(lo,l/max);
  else if(max<0)hi=Math.min(hi,l/max);
  else if(l>0)return false;
  return lo<hi
 }
 for(let i=Math.floor(4*left);i<=4*right;i++)for(let j=Math.floor(4*top);j<=4*bottom;j++){
  const runs=borders.get(i*1024+j);
  if(!runs)continue;
  for(const run of runs){
   if(run.visit===id||run.r<left||run.l>right||run.t>bottom||run.b<top)continue;
   run.visit=id;
   const {p,k,end:stop}=run;
   let u=(p[k]-x)*cos+(p[k+1]-y)*sin,v=(p[k+1]-y)*cos-(p[k]-x)*sin;
   for(let n=k+3;n<=stop;n+=3){
    const r=(p[n]-x)*cos+(p[n+1]-y)*sin,t=(p[n+1]-y)*cos-(p[n]-x)*sin;
    lo=start;hi=end;
    if(overlaps(Math.min(u,r),Math.max(u,r),cx-a,cx+a)&&
       overlaps(Math.min(v,t),Math.max(v,t),cy-h,cy+h)){
     const nx=t-v,ny=u-r,d=u*nx+v*ny,m=cx*nx+cy*ny,pad=Math.abs(nx)*a+Math.abs(ny)*h;
     if(overlaps(d,d,m-pad,m+pad)){
      first=Math.min(first,lo);last=Math.max(last,hi)
     }
    }
    u=r;v=t
   }
  }
 }
 return {first,last}
}
// Water shares a cool ink family. Size, hand and point size carry the
// hierarchy even on a monochrome copy of the chart.
const inks={
 island:'#982d1d',sea:'#114c73',river:'#00605c',country:'#654a30',
 place:['#1c1c1c','#3a2c22','#554433'],peak:'#814b20',site:'#65233f'
};
function planNames(p){
 const {reserve,clearFrom}=reservations(),names=[];
 const base=p.base;
 // Choose an offset once. A modest delay is preferable to striking
 // through a word. On small islands keep a readable fallback when
 // waiting for a completely clear position would lose the name.
 function place(word,boxes,at,color,{end=5000,site=null,dot=0,region=false}={}){
  let score=Infinity,start,choice;
  for(const b of boxes){
   const s=clearFrom(b,at,score,end);
   if(s>=Math.min(score,end))continue;
   const {first,last}=borderClearance(b,word,s,end);
   let cost=last,show=last;
   if(region){
    // A fine edge can graze the halo on the smallest fitted panels.
    if(last<=s*(base<7?1.35:1.14))show=s;
    if(show===base){
     const [x,y]=project(p,b.x,-b.y);
     cost+=base*.4*(1-clearance(p,x,y,word.a,word.b,12,controls))
    }
   }else if(last>s*1.62){
    // A coastal village can wait longer for an inland position than
    // a city needed for orientation on the fitted map.
    cost=dot&&dot<2?Math.min(last,s*4):s*(first===s?2.65:1.62);
    show=s
   }
   if(cost<score){
    choice=b;start=show;score=cost;
    if(cost===at)break
   }
  }
  if(!choice||start>=end||region&&start>base&&start*1.4>=end)return;
  if(dot)reserve(block(choice.x,-choice.y,0,0,dot+1,dot+1),start);
  reserve(choice,start,end);
  names.push({word,lon:choice.x,lat:-choice.y,dx:choice.dx,dy:choice.dy,start,color,dot,end,site})
 }
 for(const plan of [p.plan,p.javaPlan]){
  if(!plan)continue;
  for(const {s,dx,dy} of plan.pins){
   const r=pinSize/2+1;
   reserve(block(s.lon,s.lat,dx,dy,r,r),plan.base);
   // A short row of ink samples keeps names off the actual leader line.
   const n=Math.ceil(Math.hypot(dx,dy)/7);
   for(let i=0;i<n;i++)reserve(block(s.lon,s.lat,dx*i/n,dy*i/n,2,2),plan.base)
  }
 }
 for(const [name,lon,lat,angle,kind] of labels){
  if((kind>=3&&!p.detail)||(p.detail&&kind===1&&name==='Laut Jawa'))continue;
  const sea=kind===1||kind===4,other=kind===2;
  const size=Math.round(Math.min(28,Math.max(18,p.detail?20+base*.1:8+base)));
  const island=name==='Maluku'?Math.min(22,size):size;
  const font=other?note(Math.max(13,Math.round(size*.56))):
             hand(sea?Math.max(16,size-5):island);
  const color=other?inks.country:sea?inks.sea:inks.island;
  const word=nameInk(name,font,angle);

  const threshold=(!kind||kind===1)?0:10;
  // A regional caption retires before it would fill the local chart.
  const end=p.detail?520:p.javaPlan?.base||180;
  const at=Math.max(base,threshold);
  if(at>=end)continue;
  const range=kind>=3 ? .22 : sea ? 1.6 : .75;
  const gap=Math.min(range,word.b*1.6/at);
  const offsets=[[0,0],[0,1],[0,-1],[1,0],[-1,0],[1,1],[-1,1],[1,-1],[-1,-1]];
  const boxes=offsets.map(([x,y])=>block(lon+x*gap,lat+y*gap,0,0,word.a,word.b));
  place(word,boxes,at,color,{end,region:true})
 }
 // Keep the blue of the sea, in a smaller italic hand for local water.
 for(const [name,lon,lat,angle,at] of coastalNames){
  const word=nameInk(name,note(15),angle);
  place(word,[block(lon,lat,0,0,word.a,word.b)],Math.max(at,base),inks.sea,{region:true})
 }
 // A neighbour that emerges later must not grow through a caption.
 const summits=p.detail?peaks.filter(({lon,lat})=>lon>=102&&lon<=119&&lat<=0&&lat>=-14):peaks;
 for(const {name,lon,lat,start,half,height} of summits){
  reserve(block(lon,lat,0,-height*.25,half+1,height*.5+1),Math.max(base,start),name?5000:183)
 }
 for(const {name,lon,lat,start,height} of summits){
  if(!name)continue;
  const at=Math.max(base,start);
  const word=nameInk(name,note(14));
  place(word,[-height*.75-word.b-2,height*.25+word.b+3].map(dy=>block(lon,lat,0,dy,word.a,word.b)),Math.max(at*1.3,240),inks.peak)
 }
 // Earlier places have first choice of side. Keep small villages lighter
 // and admit them only as the area around them opens up.
 function town([name,lon,lat],first,rank){
  if(p.detail&&(lon<102||lon>119||lat>0||lat< -14))return;
  const dot=[2.1,1.65,1.25][rank],pad=rank===2?8:1;
  const point=block(lon,lat,0,0,dot+1,dot+1);
  const at=rank===0?Math.max(first,base):clearFrom(point,Math.max(first,base));
  if(at>=5000)return;
  const word=nameInk(name,note([base<24?17:18,15,13][rank])),a=word.a+pad,h=word.b+pad;
  const choices=[[0,-h-3],[0,h+3],[a+3,0],[-a-3,0]];
  if(rank<2){
   for(const dy of [-18,18,-24,24])choices.push([a+3,dy],[-a-3,dy],[0,dy],[a*.52,dy],[-a*.52,dy])
  }
  if(rank<2||at<850)for(const u of [-1,1])for(const v of [-1,1])choices.push([u*(a+3),v*(h+2)]);
  place(word,choices.map(([dx,dy])=>block(lon,lat,dx,dy,a,h)),at,inks.place[rank],{dot})
 }
 // A continuation keeps all earlier reservations intact. Each yield is
 // a lower bound for the remaining names, including villages at scale 90.
 function* localNames(){
  for(const [i,t] of cities.entries()){
   const first=i<24?Math.max(i,12):24+6*Math.sqrt(i-24);
   if(i%8===0)yield Math.min(90,first);
   const major=i<24||['Prambanan','Borobudur','Magelang'].includes(t[0]);
   town(t,first,major?0:1)
  }
  yield 90;
  // Give the number a caption when there is space to read it. Reserve
  // the same place through a filter change so the villages do not move.
  for(const plan of [p.plan,p.javaPlan]){
   if(!plan)continue;
   for(const {s,dx,dy} of plan.pins){
    const word=nameInk(s.name==='Borobudur'?'Borobudur Temple':s.name,hand(20)),a=word.a,h=word.b;
    const x=a+pinSize/2+4,y=h+pinSize/2+4;
    const boxes=[[x,0],[-x,0],[0,-y],[0,y]].map(([u,v])=>block(s.lon,s.lat,dx+u,dy+v,a,h));
    place(word,boxes,480+s.num*8,inks.site,{site:s})
   }
  }
  for(const [i,[name,lon,lat,angle]] of riverNames.entries()){
   if(p.detail&&(lon<102||lon>119||lat>0||lat< -14))continue;
   const word=nameInk(name,note(14),angle);
   const boxes=[10,-10].map(d=>block(lon,lat,d*Math.sin(angle),-d*Math.cos(angle),word.a+3,word.b+3));
   place(word,boxes,Math.max(540+name.length*60,riverNameZoom[i]*2),inks.river)
  }
  for(const [i,t] of detailTowns.entries()){
   const first=90+Math.sqrt(i)*5;
   if(i%32===0)yield first;
   town(t,first,2)
  }
 }
 const remaining=localNames();
 let next=remaining.next();
 function extend(scale,deadline=Infinity){
  const length=names.length;
  while(!next.done&&next.value<=scale){
   next=remaining.next();
   if(performance.now()>=deadline)break
  }
  if(length!==names.length)names.sort((a,b)=>a.start-b.start);
  return next.done||next.value>scale
 }
 names.sort((a,b)=>a.start-b.start);
 return {names,extend}
}
function paintWords(p,view=p,opacity=1){
 if(!opacity)return;
 c.save();c.imageSmoothingQuality='high';
 // When width limits the fit, previously fitted names still belong
 // on the sheet even if the new scale is just below their old threshold.
 const base=view.previousBase??view.base;
 for(const item of view.previousNames||view.names){
  const {start,lon,lat,dx,dy,word,color,dot,end}=item;
  if(start>Math.max(base,p.s))break;
  if(end<5000&&p.s>=end)continue;
  const l=p.mx+(lon-p.x)*p.s+dx,t=p.my+(p.y-lat)*p.s+dy;
  if(!visible(p,l,t))continue;
  const x=l-dx,y=t-dy;
  let alpha=opacity*(start<=base?1:reveal(p.s,start));
  if(item.site){
   const button=item.site.button;
   if(!markers.some(m=>m.s===item.site))continue;
   alpha*=Number(button.style.opacity)
  }
  if(end<5000)alpha*=1-reveal(p.s,end*.8,.25);
  alpha*=clearance(p,l,t,word.a,word.b,12);
  if(dot)alpha*=clearance(p,x,y,dot,dot,10);
  if(alpha<.005)continue;
  c.globalAlpha=alpha;
  if(dot){
   c.fillStyle=color;c.beginPath();c.arc(x,y,dot,0,Math.PI*2);c.fill()
  }
  inscribe(word,l,t,color,2,item)
 }
 c.restore()
}

// Exaggerate elevation in the rise of the silhouette, with less change
// in its footprint. Cap the tallest peaks so they still fit the lettering.
const peaks=[];
function peakShape(metres){
 const t=Math.min(1,metres/4000);
 return {half:9+7*t,height:6+17*t}
}
function preparePeaks(){
 // A distant ridge is an illustration. Borrow the silhouette of a nearby
 // summit when possible, without assigning an elevation to the ridge.
 for(const line of ranges)for(let i=0;i<line.length;i+=2){
  const lon=line[i],lat=line[i+1];
  let distance=.22,metres=1000;
  for(const [,x,y,h] of detailPeaks){
   const d=Math.hypot(lon-x,lat-y);
   if(d<distance){distance=d;metres=h}
  }
  peaks.push({name:'',lon,lat,start:12+(i%7)*3,...peakShape(metres)})
 }
 const named=[];
 for(const [name,lon,lat,metres] of detailPeaks){
  const {half,height}=peakShape(metres);
  let start=64+Math.sqrt(named.length)*11;
  for(const a of named){
   const rise=lat>a.lat?a.height:height;
   const foot=lat>a.lat?height:a.height;
   start=Math.max(start,Math.min((half+a.half+2)/Math.abs(lon-a.lon),
                                (.75*rise+.25*foot+2)/Math.abs(lat-a.lat)))
  }
  named.push({name,lon,lat,start,half,height})
 }
 peaks.push(...named)
}
function paintRelief(p){
 c.save();
 const size=Math.min(1,(4+p.s*.041)/13);
 for(const {name,lon,lat,start,half,height} of peaks){
  if(p.s<=start)continue;
  const [x,y]=project(p,lon,lat);
  if(!visible(p,x,y,-24))continue;
  c.globalAlpha=reveal(p.s,start,.5)*(name?1:1-reveal(p.s,96,.9));
  if(c.globalAlpha)profile(x,y,half*size,height*size,Math.round(lon*100000))
 }
 c.restore()
}

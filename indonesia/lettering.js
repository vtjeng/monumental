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
 if(stamps.has(item))return stamps.get(item);
 const {word,color}=item,stamp=document.createElement('canvas');
 stamp.width=6*Math.ceil(word.a+2);stamp.height=6*Math.ceil(word.b+2);
 const ctx=stamp.getContext('2d');
 ctx.scale(3,3);drawText(ctx,word,stamp.width/6,stamp.height/6,color,2);
 if(stamps.size>=448)stamps.delete(stamps.keys().next().value);
 stamps.set(item,stamp);
 return stamp
}
function planNames(p){
 const {reserve,clearFrom}=reservations(),names=[];
 const base=p.base;
 for(const plan of [p.plan,p.insetPlan]){
  if(!plan)continue;
  for(const {s,dx,dy} of plan.pins){
   const r=pinSize/2+1;
   reserve(block(s.lon,s.lat,dx,dy,r,r),plan.base);
   // A short row of ink samples keeps names off the actual leader line.
   const n=Math.ceil(Math.hypot(dx,dy)/7);
   for(let i=0;i<n;i++)reserve(block(s.lon,s.lat,dx*i/n,dy*i/n,2,2),plan.base)
  }
 }
 function add(word,b,start,color,dot=0,end=5000,site=null){
  if(start>=end)return;
  reserve(b,start,end);
  names.push({word,lon:b.x,lat:-b.y,dx:b.dx,dy:b.dy,start,color,dot,end,site})
 }
 for(const [name,lon,lat,angle,kind] of labels){
  if((kind>=3&&!p.detail)||(p.detail&&kind===1&&name==='Laut Jawa'))continue;
  const sea=kind===1||kind===4,other=kind===2;
  const size=Math.round(Math.min(26,Math.max(18,p.detail?17+base*.075:13+base*.48)));
  const island=p.insetPlan?Math.min(size+2,Math.max(15,Math.round(2*base))):size+2;
  const font=other?note(Math.max(13,size*.67)):hand(sea?size:island);
  const word=nameInk(name,font,angle||(sea?-.07:-.035));
  const box=block(lon,lat,0,0,word.a,word.b);
  const threshold=name.startsWith('Selat ')?34:(!kind||kind===1&&lat>=-10)?0:10;
  // A regional caption retires before it would fill the local chart.
  const end=p.detail?520:p.insetPlan?.base||180;
  const start=clearFrom(box,Math.max(base,threshold),end,end);
  if(start===base||start*1.4<end)add(word,box,start,sea?'#473321':other?'#654a30':red,0,end)
 }
 for(const [name,lon,lat,start] of peaks){
  if(p.detail&&(lon<102||lon>119||lat>0||lat< -14))continue;
  const at=Math.max(base,start);
  reserve(block(lon,lat,0,0,13,7),at,name?5000:183);
  if(!name)continue;
  const word=nameInk(name,note(14)),box=block(lon,lat,0,-17,word.a,word.b);
  add(word,box,clearFrom(box,Math.max(at*1.3,240)),'#74502f')
 }
 // Earlier places have first choice of side. Keep small villages lighter
 // and admit them only as the area around them opens up.
 function town([name,lon,lat],first,rank){
  if(p.detail&&(lon<102||lon>119||lat>0||lat< -14))return;
  const dot=[2.1,1.65,1.25][rank],pad=rank===2?8:1;
  const point=block(lon,lat,0,0,dot+1,dot+1);
  const at=rank===0?Math.max(first,base):clearFrom(point,Math.max(first,base));
  if(at>=5000)return;
  const word=nameInk(name,note([16,14,13][rank])),a=word.a+pad,h=word.b+pad;
  let best=5000,chosen;
  const choices=[[0,-h-3],[0,h+3],[a+3,0],[-a-3,0]];
  if(!rank)for(const dy of [-18,18,-29,29])choices.push([a+3,dy],[-a-3,dy],[0,dy]);
  for(const [dx,dy] of choices){
   const b=block(lon,lat,dx,dy,a,h),s=clearFrom(b,at,best);
   if(s<best){best=s;chosen=b}
   if(best===at)break
  }
  if(!chosen)return;
  reserve(point,best);
  add(word,chosen,best,[ink,'#483322','#62492f'][rank],dot)
 }
 cities.forEach((t,i)=>{
  const major=i<24||['Prambanan','Borobudur','Magelang'].includes(t[0]);
  town(t,i<24?i:24+6*Math.sqrt(i-24),major?0:1)
 });
 // Give the number a caption when there is space to read it. Reserve
 // the same place through a filter change so the villages do not move.
 for(const plan of [p.plan,p.insetPlan]){
  if(!plan)continue;
  for(const {s,dx,dy} of plan.pins){
   const word=nameInk(s.name==='Borobudur'?'Borobudur Temple':s.name,hand(18)),a=word.a,h=word.b;
   const x=a+pinSize/2+4,y=h+pinSize/2+4;
   let best=5000,chosen;
   for(const [u,v] of [[x,0],[-x,0],[0,-y],[0,y]]){
    const b=block(s.lon,s.lat,dx+u,dy+v,a,h);
    const start=clearFrom(b,480+s.num*8,best);
    if(start<best){best=start;chosen=b}
   }
   if(chosen)add(word,chosen,best,red,0,5000,s)
  }
 }
 for(const [name,lon,lat,angle] of riverNames){
  if(p.detail&&(lon<102||lon>119||lat>0||lat< -14))continue;
  const word=nameInk(name,note(14),angle);
  const b=block(lon,lat,10*Math.sin(angle),-10*Math.cos(angle),word.a+3,word.b+3);
  add(word,b,clearFrom(b,540+name.length*60),'#255655')
 }
 detailTowns.forEach((t,i)=>town(t,90+Math.sqrt(i)*5,2));
 return names.sort((a,b)=>a.start-b.start)
}
function paintWords(p){
 c.save();c.imageSmoothingQuality='high';
 for(const item of p.names){
  const {start,lon,lat,dx,dy,word,color,dot,end}=item;
  if(start>p.s)break;
  if(end<5000&&p.s>=end)continue;
  const l=p.mx+(lon-p.x)*p.s+dx,t=p.my+(p.y-lat)*p.s+dy;
  if(!visible(p,l,t))continue;
  const x=l-dx,y=t-dy;
  let alpha=start<=p.base?1:reveal(p.s,start);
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

// Low ridges on the overview give way to named peaks on local sheets.
const peaks=[];
function preparePeaks(){
 for(const line of ranges)for(let i=0;i<line.length;i+=2){
  peaks.push(['',line[i],line[i+1],12+(i%7)*3])
 }
 // Nearby summits need enough room for two silhouettes before the
 // smaller one enters. Base this on separation, independent of the camera.
 detailPeaks.forEach(([name,x,y],i)=>{
  let start=64+Math.sqrt(i)*11;
  for(let j=0;j<i;j++){
   const [,a,b]=detailPeaks[j];
   start=Math.max(start,Math.min(27/Math.abs(x-a),13/Math.abs(y-b)))
  }
  peaks.push([name,x,y,start])
 })
}
function paintRelief(p){
 c.save();
 for(const [name,lon,lat,start] of peaks){
  if(p.s<=start)continue;
  const [x,y]=project(p,lon,lat);
  if(!visible(p,x,y,-18))continue;
  c.globalAlpha=reveal(p.s,start,.5)*(name?1:1-reveal(p.s,96,.9));
  if(c.globalAlpha)profile(x,y,Math.min(13,4+p.s*.041),Math.round(lon*100000))
 }
 c.restore()
}

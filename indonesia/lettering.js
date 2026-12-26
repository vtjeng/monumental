'use strict';
const nameFade=labelFade(chartLimit);
function clearance(p,x,y,a,b,margin=12,rects=p.fixed){
 let gap=Math.min(x-a-p.left,p.right-x-a,y-b-p.top,p.bottom-y-b);
 for(const [l,t,r,d,opacity=1] of rects){
  const distance=Math.max(l-x-a,x-a-r,t-y-b,y-b-d);
  gap=Math.min(gap,Math.max(distance,margin*(1-opacity)))
 }
 return smooth(gap/margin)
}

function block(lon,lat,dx,dy,rx,ry){return {x:lon,y:-lat,dx,dy,rx,ry}}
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
function borderIndex(groups=[paths[0],paths[1]]){
 // Group 16 consecutive segments per run. Bank vertices are pairs,
 // while coast samples carry a third value for simplification.
 const grid=new Map();
 for(const group of groups)for(const line of group){
  const p=line.bank||line.samples,stride=line.bank?2:3;
  for(let k=0;k<p.length-stride;k+=16*stride){
   const end=Math.min(k+16*stride,p.length-stride);
   let l=Infinity,r=-Infinity,t=Infinity,b=-Infinity;
   for(let i=k;i<=end;i+=stride){
    l=Math.min(l,p[i]);r=Math.max(r,p[i]);
    t=Math.min(t,p[i+1]);b=Math.max(b,p[i+1])
   }
   const run={l,r,t,b,p,k,end,stride,start:line.start||0};
   for(let i=Math.floor(4*l);i<=4*r;i++)for(let j=Math.floor(4*t);j<=4*b;j++){
    const key=i*1024+j;
    if(!grid.has(key))grid.set(key,[]);
    grid.get(key).push(run)
   }
  }
 }
 return grid
}
let borders,banks,borderPass=0;
// A fixed word can cross several islands with clear water in between.
// Keep the individual scale intervals so a later fit may start in a gap.
function borderContacts(b,word,start,end,grid=borders??=borderIndex()){
 const id=++borderPass;
 const {x,y,dx,dy}=b,cos=Math.cos(word.angle),sin=Math.sin(word.angle);
 const cx=dx*cos+dy*sin,cy=dy*cos-dx*sin,a=word.width+1.5,h=word.height+1.5;
 const rx=(Math.abs(dx)+word.a)/start,ry=(Math.abs(dy)+word.b)/start;
 const left=x-rx,right=x+rx,top=y-ry,bottom=y+ry;
 // The chart expands around the anchor while the lettering holds its size.
 // Intersect scale intervals on both axes of the word and the segment
 // normal. A tilted strait occupies a much narrower strip than its box.
 let lo,hi;
 const contacts=[];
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
  const runs=grid.get(i*1024+j);
  if(!runs)continue;
  for(const run of runs){
   if(run.visit===id||run.r<left||run.l>right||run.t>bottom||run.b<top)continue;
   run.visit=id;
   const {p,k,end:stop,stride}=run;
   let u=(p[k]-x)*cos+(p[k+1]-y)*sin,v=(p[k+1]-y)*cos-(p[k]-x)*sin;
   for(let n=k+stride;n<=stop;n+=stride){
    const r=(p[n]-x)*cos+(p[n+1]-y)*sin,t=(p[n+1]-y)*cos-(p[n]-x)*sin;
    lo=Math.max(start,run.start);hi=end;
    if(overlaps(Math.min(u,r),Math.max(u,r),cx-a,cx+a)&&
       overlaps(Math.min(v,t),Math.max(v,t),cy-h,cy+h)){
     const nx=t-v,ny=u-r,d=u*nx+v*ny,m=cx*nx+cy*ny,pad=Math.abs(nx)*a+Math.abs(ny)*h;
     if(overlaps(d,d,m-pad,m+pad)){
      // Adjacent segments usually meet the word over overlapping scales.
      const n=contacts.length;
      if(n&&lo<=contacts[n-1]&&hi>=contacts[n-2]){
       contacts[n-2]=Math.min(contacts[n-2],lo);
       contacts[n-1]=Math.max(contacts[n-1],hi)
      }else contacts.push(lo,hi)
     }
    }
    u=r;v=t
   }
  }
 }
 return contacts
}
// Only cache the opening chart. At village scales each search covers
// little ground and there are thousands of different words.
const villageScale=90,crossings=new Map();
function borderClearance(b,word,start,end){
 let contacts;
 if(start<villageScale){
  const key=[b.x,b.y,b.dx,b.dy,word.width,word.height,word.angle].join('|');
  let entry=crossings.get(key);
  if(!entry||start<entry.from){
   // Include room to narrow the pane during the same drag.
   const from=start*.75;
   entry={from,contacts:borderContacts(b,word,from,Infinity)};
   if(crossings.size>=1024)crossings.delete(crossings.keys().next().value);
   crossings.set(key,entry)
  }
  contacts=entry.contacts
 }else contacts=borderContacts(b,word,start,end);
 let first=Infinity,last=start;
 for(let i=0;i<contacts.length;i+=2){
  const lo=Math.max(start,contacts[i]),hi=Math.min(end,contacts[i+1]);
  if(lo<hi){first=Math.min(first,lo);last=Math.max(last,hi)}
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
 const {reserve,clearFrom}=reservations(.5,chartLimit),names=[];
 const base=p.base;
 // Choose an offset once. A modest delay is preferable to striking
 // through a word. On small islands keep a readable fallback when
 // waiting for a completely clear position would lose the name.
 function place(word,boxes,at,color,{end=chartLimit,site=null,dot=0,feature=null,region=false}={}){
  let score=Infinity,waterEnd=Infinity,start,choice;
  for(const b of boxes){
   const s=clearFrom(b,at,score,end);
   if(s>score||s>=end)continue;
   const {first,last}=borderClearance(b,word,s,end);
   let cost=last,show=last;
   if(region){
    // A fine edge can graze the halo on the smallest fitted panels.
    if(last<=s*(base<7?1.35:1.14))show=s;
    if(show===base){
     const [x,y]=project(p,b.x,-b.y);
     cost+=base*.4*(1-clearance(p,x,y,word.a,word.b,12,controls))
    }
   }else if(!feature&&last>s*1.62){
    // A coastal village can wait longer for an inland position than
    // a city needed for orientation on the fitted map.
    cost=dot&&dot<2?Math.min(last,s*4):s*(first===s?2.65:1.62);
    show=s
   }
   if(show>nameFade.lastStart||cost>score)continue;
   // The delay cap can give two sides the same cost even when one
   // crosses the shore all the way to maximum zoom. Break ties with
   // the last actual crossing, without delaying the town.
   let wetUntil=0;
   if(dot&&!feature){
    if(last>show)wetUntil=last;
    const hits=borderContacts(b,word,show,end,banks??=borderIndex([paths[6]]));
    for(let i=1;i<hits.length;i+=2)wetUntil=Math.max(wetUntil,hits[i])
   }
   if(cost===score&&wetUntil>=waterEnd)continue;
   choice=b;start=show;score=cost;waterEnd=wetUntil;
   if(cost===at&&!wetUntil)break
  }
  if(!choice||start>=end||region&&start>base&&start*1.4>=end)return;
  if(dot)reserve(block(choice.x,-choice.y,0,0,dot+1,dot+1),start);
  reserve(choice,start,end);
  names.push({word,lon:choice.x,lat:-choice.y,dx:choice.dx,dy:choice.dy,start,color,dot,site,feature,leader:choice.leader,
              end:end===chartLimit?Infinity:end})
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
  const sea=kind===1,other=kind===2,local=kind===3;
  const javaScale=p.javaPlan?.base||180;
  const size=Math.round(Math.min(28,Math.max(18,local?20+javaScale*.1:8+base)));
  const island=name==='Maluku'?Math.min(22,size):size;
  const font=other?note(Math.max(13,Math.round(size*.56))):
             hand(sea?Math.max(16,size-5):island);
  const color=other?inks.country:sea?inks.sea:inks.island;
  const word=nameInk(name,font,angle);

  // Island names around Java enter as the grouped pins open up.
  const threshold=local?javaScale*.8:other?10:0;
  const end=local||sea?520:javaScale;
  const at=Math.max(base,threshold);
  if(at>=end)continue;
  const range=local ? .22 : sea ? 1.6 : .75;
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
 for(const peak of peaks)reserve(peakBox(peak),Math.max(base,peak.start));
 for(const {name,lon,lat,start,height} of peaks){
  const at=Math.max(base,start);
  const word=nameInk(name,note(14));
  place(word,[-height*.75-word.b-2,height*.25+word.b+3].map(dy=>block(lon,lat,0,dy,word.a,word.b)),Math.max(at*1.3,240),inks.peak)
 }
 // Earlier places have first choice of side. Keep small villages lighter
 // and admit them only as the area around them opens up.
 function town([name,lon,lat],first,rank){
  const dot=[2.1,1.65,1.25][rank];
  const point=block(lon,lat,0,0,dot+1,dot+1);
  const at=rank===0?Math.max(first,base):clearFrom(point,Math.max(first,base));
  if(at>=chartLimit)return;
  const word=nameInk(name,note([base<24?17:18,15,13][rank]));
  // Keep the name close to its own dot. Reserve extra space around
  // village names only when testing clearance from other features.
  const x=word.a+4,y=word.b+4,pad=rank===2?8:1;
  const choices=[[0,-y],[0,y],[x,0],[-x,0]];
  // Crowded coasts need a wider choice for the cities on the opening chart.
  if(rank===0){
   const shift=(word.a+pad)*.52;
   for(const dy of [-18,18,-24,24])choices.push([x,dy],[-x,dy],[0,dy],[shift,dy],[-shift,dy])
  }else if(rank===1)for(const dy of [-y,y])choices.push([x*.52,dy],[-x*.52,dy]);
  if(rank<2||at<850)for(const u of [-1,1])for(const v of [-1,1])choices.push([u*x,v*(y-1)]);
  const boxes=choices.map(([dx,dy])=>{
   const b=block(lon,lat,dx,dy,word.a+pad,word.b+pad);
   if(rank===0&&Math.abs(dy)-word.height>10)b.leader=true;
   return b
  });
  place(word,boxes,at,inks.place[rank],{dot})
 }
 const localScale=420,fineScale=1900;
 function landmark([name,lon,lat,feature='temple'],i,earliest=localScale){
  // A bay or island gets lettering only, centred at the source point.
  // Wait until the whole name fits on its side of the shore.
  if(feature==='bay'||feature==='island'){
   if(coastalNames.some(([label])=>label===name)||labels.some(([label])=>'Pulau '+label===name))return;
   const word=nameInk(name,note(15));
   place(word,[block(lon,lat,0,0,word.a,word.b)],620,feature==='bay'?inks.sea:inks.island,{feature});
   return
  }
  const {color,first}=chartSigns[feature];
  // Spread each group over a range of scales. The ordered gazetteer
  // gives better attested names first choice among nearby features.
  const dot=7,point=block(lon,lat,0,0,dot+1,dot+1);
  const at=clearFrom(point,Math.max(first,earliest)+i*.15);
  if(at>=chartLimit)return;
  const word=nameInk(name,note(14)),a=word.a+dot+3,b=word.b+dot+3;
  const offsets=[[0,-b],[0,b],[a,0],[-a,0],[a*.55,b],[-a*.55,b],[a*.55,-b],[-a*.55,-b]];
  const boxes=offsets.map(([dx,dy])=>block(lon,lat,dx,dy,word.a+1,word.b+1));
  place(word,boxes,at,color,{dot,feature})
 }
 // A continuation keeps all earlier reservations intact. Each yield is
 // a lower bound for the remaining names, including villages at scale 90.
 function* localNames(){
  for(const [i,t] of cities.entries()){
   const first=i<24?Math.max(i,12):24+6*Math.sqrt(i-24);
   if(i%8===0)yield Math.min(villageScale,first);
   const major=i<24||['Prambanan','Borobudur','Magelang'].includes(t[0]);
   town(t,first,major?0:1)
  }
  yield villageScale;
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
   const word=nameInk(name,note(14),angle);
   const boxes=[10,-10].map(d=>block(lon,lat,d*Math.sin(angle),-d*Math.cos(angle),word.a+3,word.b+3));
   place(word,boxes,Math.max(540+name.length*60,riverNameZoom[i]*2),inks.river)
  }
  // Reserve the earlier towns before local signs, and fit the smallest
  // villages around both. Keep the same order on a jump or a slow zoom.
  const townStart=i=>villageScale+Math.sqrt(i)*5;
  let i=0;
  for(;i<detailTowns.length&&townStart(i)<localScale;i++){
   if(i%32===0)yield townStart(i);
   town(detailTowns[i],townStart(i),2)
  }
  yield localScale;
  for(const [j,t] of neighbouringTemples.entries())landmark(t,j);
  for(const [j,t] of chartLandmarks.entries()){
   if(j%32===0)yield localScale;
   landmark(t,j)
  }
  for(;i<detailTowns.length;i++){
   if(i%32===0)yield townStart(i);
   town(detailTowns[i],townStart(i),2)
  }
  // The finest features use only the space left by the village names.
  for(const [j,t] of localLandmarks.entries()){
   if(j%32===0)yield fineScale;
   landmark(t,j,fineScale)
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
// Small pen signs mark surveyed points. Use blue for sailing marks,
// teal for inland water and a stepped roof for unnumbered temples.
function sign(color,first,shape){return {color,first,path:new Path2D(shape)}}
const chartSigns={
 anchorage:sign(inks.sea,420,'M0 -3V6 M-3 -1H3 M-6 1Q-4 5 0 6Q4 5 6 1 M-6 1v3 M6 1v3 M-1.6 -4.6a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0 -3.2 0'),
 reef:sign(inks.sea,420,'M-7 3q2 -1 4 0t4 0t5 0 M-4 5q2 -1 4 0t4 0 M-6 0l2 -2l2 2 M-1 -1l2 -4l3 5 M1 -3l-.4 3 M4 -2l2 2'),
 lake:sign(inks.river,460,'M-4 -3q2 -1.6 4 0t4 0 M-6 0q2 -1.5 4 0t4 0t4 0 M-4 3q2 -1.5 4 0t4 0'),
 falls:sign(inks.river,440,'M-6 -4h3q3 0 3 4v3 M-6 -2h2q2 0 2 3v1 M-1 -5q4 0 4 4v3 M-5 4q2 -1 4 0t4 0l2 -1 M5 0l1 -1'),
 marsh:sign(inks.river,420,'M-6 3h7m2 0h3 M-3 5h7 M-1 2q0 -4 -4 -6 M-1 2v-8 M-1 2q0 -5 3 -6 M3 2l2 -3 M-4 2l-2 -2'),
 wood:sign('#31573b',480,'M-6 5h12 M-4 5v-3m8 3v-3 M0 5v-6 M-2 -2q-1 -2 2 -5q4 4 2 6q-2 1 -4 -1 M-2 1q-4 3 -4 -1l2 -4l2 3 M2 1q5 2 4 -2l-2 -3l-2 3'),
 cave:sign(inks.peak,530,'M-7 4l2 -4l1 -3l4 -2l4 2l3 7Z M-3 4q0 -9 6 0 M0 3v-3 M-1.5 3v-2 M1.5 3v-2'),
 mountain:sign(inks.peak,690,'M-7 3Q-4 2 -3 -1Q0 -6 3 -1L5 2L7 3Q0 4 -7 3 M0 -3L-3 2 M1 -2L-1 2 M2 0L1 2'),
 temple:sign('#8d3822',650,'M-6 5h12 M-5 3h10 M-4 3v-5h8v5 M-5 -2l2 -2h6l2 2 M-2 -4l2 -3l2 3 M-1 3v-3h2v3')
};
function chartSign(ctx,item,x,y,r){
 const {path}=chartSigns[item.feature];
 ctx.save();ctx.translate(x,y);ctx.scale(r/7,r/7);
 ctx.lineJoin=ctx.lineCap='round';
 ctx.strokeStyle='#f8ebd2';ctx.lineWidth=2.8;ctx.stroke(path);
 ctx.strokeStyle=item.color;ctx.lineWidth=1.15;ctx.stroke(path);
 ctx.restore()
}
function townDot(ctx,item,x,y,r){
 if(item.leader){
  const {dx,dy,word}=item;
  const u=Math.sign(dx)*Math.max(0,Math.abs(dx)-word.width);
  const v=dy-Math.sign(dy)*(word.height+2);
  ctx.strokeStyle='#3a2c22aa';ctx.lineWidth=.65;
  ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+u,y+v);ctx.stroke()
 }
 ctx.fillStyle=item.color;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill()
}
function printWord(item,l,t,alpha){
 if(alpha<.005)return;
 const {word,color,dot,dx,dy}=item;
 c.globalAlpha=alpha;
 if(dot)drawSymbol(c,item,l-dx,t-dy,dot,item.feature?chartSign:townDot);
 inscribe(word,l,t,color,2,item)
}
function paintWords(p){
 c.save();c.imageSmoothingQuality='high';
 // Hold the visible ink from the last incomplete frame. Once the new
 // plan arrives, only words that changed position or type need to dissolve.
 const preview=p.previousNames&&p.blend==null;
 if(preview)p.previewInk=new Map();
 const old=!preview&&p.previewInk?new Map(p.previewInk):null;
 // When width limits the fit, previously fitted names still belong
 // on the sheet even if the new scale is just below their old threshold.
 const base=preview?p.previousBase:p.base;
 for(const item of preview?p.previousNames:p.names){
  const {start,lon,lat,dx,dy,word,color,dot,end}=item;
  if(start>Math.max(base,p.s))break;
  const l=p.mx+(lon-p.x)*p.s+dx,t=p.my+(p.y-lat)*p.s+dy;
  if(!visible(p,l,t))continue;
  // A reprojected word can cross a pin that changed sides. Protect the
  // ink itself without treating a nearby town dot as a collision.
  if(preview&&markers.some(({X,Y})=>
   Math.abs(l-X)<word.a+pinSize/2&&Math.abs(t-Y)<word.b+pinSize/2))continue;
  const x=l-dx,y=t-dy;
  let alpha=nameFade.opacity(p.s,start<=base?0:start,end);
  if(item.site){
   const button=item.site.button;
   if(!markers.some(m=>m.s===item.site))continue;
   alpha*=Number(button.style.opacity)
  }
  alpha*=clearance(p,l,t,word.a,word.b,12);
  if(dot)alpha*=clearance(p,x,y,dot,dot,10);
  if(alpha<.005)continue;
  if(p.previewInk){
   const key=[word.label,word.font,color,l,t].join('|');
   if(preview)p.previewInk.set(key,{item,l,t,alpha});
   else{
    const before=old.get(key)?.alpha||0;
    alpha=before+(alpha-before)*p.blend;
    old.delete(key)
   }
  }
  printWord(item,l,t,alpha)
 }
 if(old)for(const {item,l,t,alpha} of old.values()){
  printWord(item,l,t,alpha*(1-p.blend))
 }
 c.restore()
}

// Exaggerate elevation in the rise of the silhouette, with less change
// in its footprint. Cap the tallest peaks so they still fit the lettering.
function peakShape(metres){
 const t=Math.min(1,metres/4000);
 return {half:9+7*t,height:6+17*t}
}
function peakBox({lon,lat,half,height}){
 return block(lon,lat,0,-height*.25,half+1,height*.5+1)
}
// One surveyed anchor and one reveal per summit, from the atlas to the
// closest view. Give earlier peaks first choice of space at full size.
function planPeaks(){
 const {reserve,clearFrom}=reservations(.5,chartLimit);
 return detailPeaks.map(([name,lon,lat,metres],i)=>{
  const peak={name,lon,lat,...peakShape(metres)};
  const box=peakBox(peak);
  peak.start=clearFrom(box,12+i/2);
  reserve(box,peak.start);
  return peak
 })
}
const peaks=planPeaks();
function paintRelief(p){
 c.save();
 const size=Math.min(1,(4+p.s*.041)/13);
 for(const {lon,lat,start,half,height} of peaks){
  if(p.s<=start)continue;
  const [x,y]=project(p,lon,lat);
  if(!visible(p,x,y,-24))continue;
  c.globalAlpha=reveal(p.s,start,.5);
  if(c.globalAlpha)profile(x,y,half*size,height*size,Math.round(lon*100000))
 }
 c.restore()
}

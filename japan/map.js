'use strict';
const {shores,lakes,rivers,roads}=geography;
// Bucket the dense local detail so a pan only visits nearby settlements.
function partition(rows){
 const cells=new Map();
 for(const row of rows){
  const key=Math.floor(row.lon)*100+Math.floor(row.lat);
  if(!cells.has(key))cells.set(key,[]);
  cells.get(key).push(row)
 }
 return function* nearby(){
  const {lon,lat,scale}=camera;
  const dx=(w/2+120)/scale/east,dy=(h/2+120)/scale;
  for(let i=Math.floor(lon-dx);i<=lon+dx;i++)for(let j=Math.floor(lat-dy);j<=lat+dy;j++){
   const cell=cells.get(i*100+j);
   if(cell)yield*cell
  }
 }
}
const terrain=planLandscape();
const ridges=partition(terrain.relief),hamlets=partition(terrain.settlements);
// Give Chikubu a legible outline at district scale. At closer scales
// the actual outline grows past that minimum. The temple stays fixed.
const chikubu=lakes[geography.chikubu];
function islandScale(k){
 return Math.max(k,Math.min(k*4.9,34500)*reveal(k,600,2))
}
const bounds=new Map();
for(const line of [...shores,...lakes,...rivers,...roads]){
 let l=180,r=0,t=0,b=90;
 for(let i=0;i<line.length;i+=2){
  l=Math.min(l,line[i]);r=Math.max(r,line[i]);t=Math.max(t,line[i+1]);b=Math.min(b,line[i+1])
 }
 bounds.set(line,[l,t,r,b])
}
// Find the nearest point on the survey once, before projecting the
// drawing. The direction of a bend must stay fixed across zoom levels.
const bank=new Map();
for(const line of [...rivers,...shores,...lakes]){
 const [left,top,right,bottom]=bounds.get(line);
 for(const s of sites){
  if(s.slug==='megane-bridge'||s.slug==='hogon-ji')continue;
  let best=bank.get(s)?.d??.04;
  if((left-s.lon)*east>best||(s.lon-right)*east>best||bottom-s.lat>best||s.lat-top>best)continue;
  for(let i=2;i<line.length;i+=2){
   const x=(line[i-2]-s.lon)*east,y=s.lat-line[i-1];
   const dx=(line[i]-line[i-2])*east,dy=line[i-1]-line[i+1];
   if(Math.abs(x)>best+Math.abs(dx)||Math.abs(y)>best+Math.abs(dy))continue;
   const t=Math.min(1,Math.max(0,-(x*dx+y*dy)/(dx*dx+dy*dy||1)));
   const a=x+t*dx,b=y+t*dy,d=Math.hypot(a,b);
   if(d&&d<best){
    best=d;bank.set(s,{u:a/d,v:b/d,d})
   }
  }
 }
}
function inside(x,y,pad=0){return x>=-pad&&y>=-pad&&x<=w+pad&&y<=h+pad}
// At street scale the far side of Honshu can be a million pixels away.
// Clip closed rings to a small apron before filling or stroking them.
// Keep the intersections with each edge so an island surrounding the
// entire viewport still fills it, without introducing a visible outline.
const apron=24;
function clipRing(ring){
 for(const [axis,edge,sign] of [[0,-apron,1],[0,w+apron,-1],[1,-apron,1],[1,h+apron,-1]]){
  if(!ring.length)break;
  const next=[];
  let a=ring[ring.length-1],u=(a[axis]-edge)*sign;
  for(const b of ring){
   const v=(b[axis]-edge)*sign;
   if((u<0)!==(v<0)){
    const t=u/(u-v);
    next.push([a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])])
   }
   if(v>=0)next.push(b);
   a=b;u=v
  }
  ring=next
 }
 return ring
}
// At district scale the building can be wider than its grounds. Move
// nearby stretches together, preserving junctions and the side of the
// water on which each site stands. Fade the shift out along the banks.
function waterMargins(k){
 const local=reveal(k,900,1.6);
 if(!local)return [];
 const growth=nameScale(k),z=k/growth;
 const margins=[];
 for(const pin of plan.pins){
  const {s,bw,bh,side,cw,ch}=pin;
  const b=bank.get(s);
  if(!b)continue;
  const [x,y]=project(s.lon,s.lat);
  if(!inside(x,y,440))continue;
  const {alpha,full,size,caption}=inscription(z,pin);
  const roof=Math.hypot(b.u*bw,b.v*bh)*size/2;
  const oval=(b.u*side*(bw*size+cw)+Math.hypot(b.u*cw,b.v*ch))/2;
  const space=Math.max(roof,Math.min(roof+22,oval*caption))+19;
  const ink=local*smooth(alpha*full/.4);
  const shift=(space*growth-b.d*k)*ink;
  if(shift<=0)continue;
  const reach=shift*1.6+106;
  margins.push({x,y,dx:b.u*shift*.65,dy:b.v*shift*.65,reach,radius:Math.min((roof+15)*growth*ink,shift*3)})
 }
 // When two buildings share a narrow river, leave a channel between
 // their drawings instead of pressing the bend into the opposite bank.
 for(let i=0;i<margins.length;i++)for(let j=0;j<i;j++){
  const a=margins[i],b=margins[j];
  const gap=Math.hypot(a.x-b.x,a.y-b.y);
  const ratio=Math.min(1,gap/(a.radius+b.radius));
  a.radius*=ratio;b.radius*=ratio
 }
 return margins
}
function pathOf(lines,minSize,closed=false,river=lines===rivers){
 const path=new Path2D(),k=camera.scale;
 const stamps=closed||river?waterMargins(k):[];
 // Add a slow sweep of the brush beneath the fine grain of a road.
 // Use map coordinates so the two strokes of a junction meet, and
 // retrace exactly the same bends when panning or reversing a zoom.
 const sweep=closed||river?0:Math.min(3,k*.0003)*reveal(k,600,1);
 const dashed=river&&k>1100;
 // Include nearby ink that bends into the viewport before clipping.
 const pad=stamps.length?180:12;
 const dx=(w/2+pad)/k/east,dy=(h/2+pad)/k;
 const west=camera.lon-dx,eastEdge=camera.lon+dx,north=camera.lat+dy,south=camera.lat-dy;
 for(const line of lines){
  const [l,t,r,b]=bounds.get(line);
  const extra=line===chikubu?islandScale(k)-k:0;
  if(Math.max(t-b,r-l)*k<minSize)continue;
  const [left,top]=project(l,t),[right,bottom]=project(r,b);
  const edge=extra?180:pad;
  if(right<-edge||left>w+edge||bottom<-edge||top>h+edge)continue;
  // Finish the irregular shoreline before clipping. Panning must
  // preserve the same pen strokes along the edge of the screen.
  const ring=closed&&(left<-apron||top<-apron||right>w+apron||bottom>h+apron)?[]:null;
  const near=stamps.filter(s=>left<s.x+s.reach&&right>s.x-s.reach&&top<s.y+s.reach&&bottom>s.y-s.reach);
  function add(x,y,first=false){
   if(sweep){
    const eastward=(x-w/2)/k+camera.lon*east,southward=(y-h/2)/k-camera.lat;
    const a=eastward*320+southward*150,b=southward*310-eastward*91;
    x+=sweep*(Math.sin(b+.85)+.36*Math.sin(a+2.1*b));
    y+=sweep*(Math.sin(a)+.36*Math.sin(2.6*a-b))
   }
   let u=x,v=y;
   for(const s of near){
    if(Math.abs(x-s.x)>=s.reach||Math.abs(y-s.y)>=s.reach)continue;
    const a=smooth(1-Math.hypot(x-s.x,y-s.y)/s.reach);
    u+=s.dx*a;v+=s.dy*a
   }
   // An inside bend or a second branch can still graze a roof.
   // Ease these last strokes out, limiting stretch near the centre.
   for(const s of near){
    const dx=u-s.x,dy=v-s.y,d=Math.hypot(dx,dy);
    if(d>=s.radius*1.5||!d)continue;
    const r=d/s.radius;
    const pull=(1.5-r)**2/(2.25*Math.max(r,.3));
    u+=dx*pull;v+=dy*pull
   }
   x=u;y=v;
   if(ring)ring.push([x,y]);
   else if(first)path.moveTo(x,y);
   else path.lineTo(x,y)
  }
  let u,v;
  for(let i=0;i<line.length;i+=2){
   let [x,y]=project(line[i],line[i+1]);
   if(extra){
    // Enlarge around the island interior, not the south shore.
    x+=(line[i]-136.14325)*east*extra;y+=(35.42245-line[i+1])*extra
   }
   if(!i){add(x,y,true);u=x;v=y;continue}
   // Collapse subpixel detail and runs wholly beyond one edge. Keep
   // the first and last points so a closed shoreline still winds around
   // the viewport. Preserve the dash origin of larger waterways.
   if(i+2<line.length&&!dashed&&!extra){
    if(Math.abs(x-u)<.55&&Math.abs(y-v)<.55)continue;
    if((x<-pad&&u<-pad&&line[i+2]<west)||(x>w+pad&&u>w+pad&&line[i+2]>eastEdge)||
       (y<-pad&&v<-pad&&line[i+3]>north)||(y>h+pad&&v>h+pad&&line[i+3]<south))continue
   }
   const length=Math.hypot(x-u,y-v);
   if(length>4&&(dashed||(Math.min(x,u)<w+pad&&Math.max(x,u)>-pad&&Math.min(y,v)<h+pad&&Math.max(y,v)>-pad))){
    // Add finer pen marks between existing ones without redrawing the
    // whole segment each time its screen length crosses a threshold.
    const seed=Math.round(line[i]*1e5)+i;
    function drift(a,b,x,y,length,id){
     if(length<=4)return;
     const rand=brush(Math.imul(seed^id,2654435761));
     const weight=1.26*smooth((length-4)/4);
     const m=(a+x)/2+(rand()-.5)*weight,n=(b+y)/2+(rand()-.5)*weight;
     drift(a,b,m,n,length/2,id*2);
     add(m,n);
     drift(m,n,x,y,length/2,id*2+1)
    }
    drift(u,v,x,y,length,1)
   }
   add(x,y);
   u=x;v=y
  }
  if(ring){
   const points=clipRing(ring);
   if(!points.length)continue;
   path.moveTo(...points[0]);
   for(let i=1;i<points.length;i++)path.lineTo(...points[i])
  }
  if(closed)path.closePath()
 }
 return path
}
function stroke(path,colour,width,pen=c){
 pen.lineWidth=width;pen.strokeStyle=colour;pen.stroke(path)
}
function riverWidth(k){return Math.min(11,Math.sqrt(k/320)+.3)}
function roadWidth(k){return Math.max(.68,Math.min(6,Math.sqrt(k/285)))}
function drawRidges(k,pen){
 for(const ridge of ridges()){
  const {lon,lat,size,height,seed,clearance}=ridge;
  const [x,y]=project(lon,lat);
  if(!inside(x,y,100))continue;
  const alpha=ridgeInk(k,ridge);
  if(!alpha)continue;
  pen.globalAlpha=.88*alpha;
  hill(x,y,size,height,seed,ridgeScale(k,clearance),pen)
 }
}
function landscape(){
 const k=camera.scale;
 const land=pathOf(shores,1,true),water=pathOf(lakes,1,true);
 const detailInk=reveal(k,80,.6);
 c.lineCap=c.lineJoin='round';
 c.fillStyle='#c5d5d3';c.fillRect(0,0,w,h);
 c.fillStyle='#fff9ea';c.fill(land,'evenodd');
 c.fillStyle='#b3cacc';c.fill(water,'evenodd');
 for(const line of [land,water]){
  if(detailInk){
   c.globalAlpha=detailInk;stroke(line,'#4d766b28',5);c.globalAlpha=1
  }
  stroke(line,'#475546a0',1.15);
  stroke(line,'#38311fc0',.52)
 }
 const dry=new Path2D(water);
 dry.rect(0,0,w,h);
 const pen=mapInk;
 if(pen.canvas.width!==canvas.width||pen.canvas.height!==canvas.height){
  pen.canvas.width=canvas.width;pen.canvas.height=canvas.height
 }
 pen.setTransform(c.getTransform());
 pen.clearRect(0,0,w,h);
 pen.lineCap=pen.lineJoin='round';
 pen.save();pen.clip(land,'evenodd');pen.clip(dry,'evenodd');
 drawRidges(k,pen);
 drawVillages(k,pen);
 pen.globalAlpha=1;
 drawRoutes(k,detailInk,pen);
 pen.restore()
}
function drawVillages(k,pen){
 if(k<=550)return;
 for(const {lon,lat,drawing,start} of hamlets()){
  const [x,y]=project(lon,lat);
  if(!inside(x,y,40))continue;
  if(k<=start)continue;
  const clear=plan.clearFrom(box(lon,lat,32,22),start/2);
  pen.globalAlpha=reveal(k,start,.25)*reveal(k/nameScale(k),clear,.25);
  if(pen.globalAlpha)scene(pen,4+drawing,x,y,40*Math.min(1.2,.46+k/12600))
 }
}
// Keep the pen work separate so a stamp can lift the ink beneath it
// without erasing the paper, coastline or colour of the sea.
const mapInk=surface(1,1);
// Source files can split one river into hundreds of reaches. Keep
// connected stretches together and combine the fully visible ink so
// confluences and shared roads do not acquire extra outlines.
function network(lines,starts){
 const groups=new Map();
 for(const [i,line] of lines.entries()){
  const start=starts[i];
  if(!groups.has(start))groups.set(start,[]);
  groups.get(start).push(line)
 }
 return [...groups].sort(([a],[b])=>a-b)
}
const drainage=network(rivers,geography.riverStarts);
const highways=network(roads,geography.roadStarts);
function routeFade(k,start){return reveal(k,start,.6)}
function routePaths(groups,k){
 const solid=[],paths=[];
 for(const [start,lines] of groups){
  const alpha=routeFade(k,start);
  if(!alpha)break;
  if(alpha===1)solid.push(...lines);
  else paths.push({path:pathOf(lines,0,false,groups===drainage),alpha})
 }
 if(solid.length)paths.unshift({path:pathOf(solid,0,false,groups===drainage),alpha:1});
 return paths
}
function drawRoutes(k,detailInk,pen){
 function trace(paths,colour,width,weight=1){
  if(!weight)return;
  for(const {path,alpha} of paths){
   pen.globalAlpha=alpha*weight;
   stroke(path,colour,width,pen)
  }
 }
 pen.save();
 const streams=routePaths(drainage,k);
 const breadth=riverWidth(k);
 const ink=Math.min(1,.55+k/500);
 trace(streams,'#3247416b',breadth+1.2,ink*detailInk);
 trace(streams,'#3c4d44a1',breadth+.69,ink);
 trace(streams,'#a4bec7',breadth,ink);
 trace(streams,'#dce6eb69',breadth*.65,ink*detailInk);
 if(k>1100){
  pen.setLineDash([3,8,6,9,1,5]);
  trace(streams,'#32495f94',.6,reveal(k,1100));pen.setLineDash([])
 }
 const ways=routePaths(highways,k);
 const width=roadWidth(k);
 trace(ways,'#c181391f',width*1.8);
 trace(ways,'#9353279c',width+Math.min(1.4,k/700));
 trace(ways,'#edc77e',width);
 trace(ways,'#fff3d836',width*.46);
 pen.restore()
}
const dotOutline=new Path2D();
dotOutline.ellipse(0,0,7,9,0,0,2*Math.PI);
function reservePaper(outline,x,y,scale,opacity,pad=3,building=false){
 const pen=mapInk;
 pen.save();pen.translate(x,y);pen.scale(scale,scale);
 pen.globalCompositeOperation='destination-out';
 pen.globalAlpha=smooth(opacity/.14);
 pen.strokeStyle='#000';pen.lineWidth=2*pad/scale;
 pen.fill(outline);pen.stroke(outline);
 pen.restore();
 // Keep the wash and the shoreline out of the fine timberwork too.
 if(!building)return;
 c.save();c.translate(x,y);c.scale(scale,scale);
 c.globalAlpha=opacity;
 c.fillStyle=c.strokeStyle='#fff9ea';c.lineWidth=8/scale;
 c.fill(outline);c.stroke(outline);
 c.restore()
}
const towns=[
 [135.75,35.012,'京師'],[135.806,34.89,'宇治'],[135.83,34.68,'奈良'],[135.51,34.68,'大坂'],
 [139.76,35.68,'江戸'],[139.598,36.755,'日光'],[135.863,35.01,'大津'],[135.822,35.102,'比叡山'],
 [139.55,35.32,'鎌倉'],[136.903,35.18,'尾張'],[138.7277,35.36,'富士山'],[129.87,32.75,'長崎'],
 [140.87,38.26,'仙台'],[136.65,36.56,'金澤'],[135.49,34.575,'堺'],[135.86,34.37,'吉野山']
];
// Only the physical edges and controls clip an inscription. A clipped
// name still owns its space on the sheet, including during a gesture.
function edgeInk(x,y,rx,ry,controls){
 let gap=Math.min(x-rx,w-x-rx,y-ry,h-y-ry)-5;
 for(const b of controls)gap=Math.min(gap,Math.max(Math.abs(x-b.x)-rx-b.dx,Math.abs(y-b.y)-ry-b.dy));
 return smooth(gap/12)
}
let plan;
function planSheet(){
 const small=w<540||h<430;
 if(!plan||plan.within!==within||plan.small!==small||plan.focus!==focusSite){
  const order=focusSite?[focusSite,...within.filter(s=>s!==focusSite)]:within;
  plan={within,focus:focusSite,small,...planNames(order,small)}
 }
}
function markSites(controls){
 markers=[];
 const shown=new Set(),points=[];
 const scale=camera.scale;
 const growth=nameScale(scale);
 const z=scale/growth;
 for(const pin of plan.pins){
  const {s,size,art,side,bw,bh,cw,ch}=pin;
  const [x,y]=project(s.lon,s.lat);
  if(!inside(x,y))continue;
  const {alpha,full,size:factor,caption}=inscription(z,pin);
  // Only the anchor decides when a building leaves the frame. Neither
  // its growing roof nor the oval can turn it back into a dot.
  const ink=alpha*edgeInk(x,y,0,0,controls);
  if(ink<.01)continue;
  const opacity=ink*full,point=ink*(1-full);
  const el=s.button;
  let offset=0;
  if(point)reservePaper(dotOutline,x,y,1,point);
  if(opacity){
   const {building,label}=stamp(s,size,art);
   // The button and its lettering follow the map scale. Only the
   // drawing grows from a miniature as new space opens around it.
   building.canvas.style.width=bw*factor+'px';
   building.canvas.style.height=bh*factor+'px';
   reservePaper(building.outline,x,y,growth*factor,opacity,s.slug==='megane-bridge'?2:5,true);
   if(el.firstChild!==building.canvas)el.replaceChildren(building.canvas);
   if(point)points.push({s,x,y,point});
   const X=x+side*(bw*factor+cw)/2*growth;
   const visible=caption*edgeInk(X,y,cw/2*growth,ch/2*growth,controls);
   if(visible){
    offset=side*cw/2*growth;
    reservePaper(label.outline,X,y,growth,opacity*visible,5);
    if(el.lastChild!==label.canvas)el.append(label.canvas);
    el.style.flexDirection=side>0?'row':'row-reverse';
    label.canvas.style.opacity=visible
   }else if(el.lastChild===label.canvas)label.canvas.remove()
  }else if(el.firstChild!==dotStamp(s))el.replaceChildren(s.dot);
  el.style.transform='translate('+(x+offset)+'px,'+y+'px) translate(-50%,-50%) scale('+(opacity?growth:1)+')';
  el.style.opacity=opacity||point;
  shown.add(s);el.hidden=false;
  markers.push({s,X:x,Y:y})
 }
 c.save();c.resetTransform();c.drawImage(mapInk.canvas,0,0);c.restore();
 c.save();
 for(const {s,x,y,point} of points){
  c.globalAlpha=point;c.drawImage(dotStamp(s),x-11,y-11,22,22)
 }
 c.restore()
 for(const site of sites)if(!shown.has(site))site.button.hidden=true;
 syncLocation();
 c.save();c.globalCompositeOperation='multiply';
 for(const {lon,lat,name,size,start,major,dx,dy} of plan.names){
  const [u,v]=project(lon,lat),x=u+dx*growth,y=v+dy*growth;
  if(!inside(x,y))continue;
  const alpha=reveal(z,start)*edgeInk(x,y,size*.65*growth,name.length*size*.5*growth,controls);
  if(!alpha)continue;
  c.save();c.translate(x,y);c.globalAlpha=alpha;
  write(c,name,size*growth,Math.round(100*lon),major?'#603822':'#503b29');c.restore()
 }
 if(scale<125){
  c.globalCompositeOperation='source-over';
  for(const {lon,lat,width,drawing,start} of plan.boats){
   const [x,y]=project(lon,lat),size=width*growth;
   c.globalAlpha=boatInk(z,start)*edgeInk(x,y,size/2,size/3,controls);
   if(c.globalAlpha)scene(c,drawing,x,y,size)
  }
 }
 c.restore()
}
function paint(){
 const used=[];
 const rect=frame.getBoundingClientRect();
 for(const ctrl of [$('#views'),$('.zoom')]){
  const box=ctrl.getBoundingClientRect();
  used.push({x:box.left-rect.left+box.width/2,y:box.top-rect.top+box.height/2,dx:box.width/2+3,dy:box.height/2+3})
 }
 planSheet();landscape();markSites(used);
 c.save();c.globalCompositeOperation='multiply';c.fillStyle=grain;c.fillRect(0,0,w,h);c.restore();
 frame.dataset.painted=''
}
Promise.all([document.fonts.load('24px Brush'),portraits.decode(),scenes.decode()]).then(()=>{
 measure();
 frame.dataset.ready='';offerPlace();
 document.documentElement.classList.remove('loading');
 observeMapResize(measure)
}).catch(error=>{loadingDelay();console.error(error)})

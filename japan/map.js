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
 return function* nearby(margin=0){
  const {lon,lat,scale}=camera;
  const dx=(w/2+120+margin)/scale/east,dy=(h/2+120+margin)/scale;
  for(let i=Math.floor(lon-dx);i<=lon+dx;i++)for(let j=Math.floor(lat-dy);j<=lat+dy;j++){
   const cell=cells.get(i*100+j);
   if(cell)yield*cell
  }
 }
}
// The build has already checked every ridge. Reconstruct the skyline
// only once it is large enough and near enough to appear on screen.
function profileOf(ridge){
 const {lon,lat,value,local}=ridge;
 return ridge.profile??=ridgeProfile(lon,lat,value,local)
}
function indexTerrain(){
 const relief=geography.peaks.concat(geography.ridges),settlements=geography.villages;
 return {relief,settlements,ridges:partition(relief),hamlets:partition(settlements)}
}
let terrain=indexTerrain();
// The southern inlet of Chikubu would cut through Hōgon-ji. Stretch
// the surveyed outline around its fixed anchor, leaving room for the
// stairs on the east and the oval on the west. Cap the extra width at
// regional scales so the island stays inside Lake Biwa.
const chikubu=lakes[geography.chikubu];
const hogon=sites.find(s=>s.slug==='hogon-ji');
function islandMargin(k){
 const growth=nameScale(k);
 const room=Math.min(k*.012,(w<540||h<430?34:46)*growth);
 return room*reveal(k,350,2)
}
const bounds=new Map();
for(const line of [...shores,...lakes,...rivers,...roads]){
 let l=180,r=0,t=0,b=90;
 for(let i=0;i<line.length;i+=2){
  l=Math.min(l,line[i]);r=Math.max(r,line[i]);t=Math.max(t,line[i+1]);b=Math.min(b,line[i+1])
 }
 bounds.set(line,[l,t,r,b])
}
// Prefer a cartouche on the landward side of a riverside building.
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
function clipRing(ring,apron){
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
function pathOf(lines,minSize,closed=false,river=lines===rivers,margin=0){
 const path=new Path2D(),k=camera.scale;
 // Add a slow sweep of the brush beneath the fine grain of a road.
 // Use map coordinates so the two strokes of a junction meet, and
 // retrace exactly the same bends when panning or reversing a zoom.
 const sweep=closed||river?0:Math.min(3,k*.0003)*reveal(k,600,1);
 const dashed=river&&k>1100;
 const pad=12+margin,apron=24+margin;
 const dx=(w/2+pad)/k/east,dy=(h/2+pad)/k;
 const west=camera.lon-dx,eastEdge=camera.lon+dx,north=camera.lat+dy,south=camera.lat-dy;
 for(const line of lines){
  const [l,t,r,b]=bounds.get(line);
  const extra=line===chikubu?islandMargin(k):0;
  if(Math.max(t-b,r-l)*k<minSize)continue;
  const [left,top]=project(l,t),[right,bottom]=project(r,b);
  const edge=pad+3*extra;
  if(right<-edge||left>w+edge||bottom<-edge||top>h+edge)continue;
  // Finish the irregular shoreline before clipping. Panning must
  // preserve the same pen strokes along the edge of the screen.
  const ring=closed&&(left<-apron||top<-apron||right>w+apron||bottom>h+apron)?[]:null;
  function add(x,y,first=false){
   if(sweep){
    const eastward=(x-w/2)/k+camera.lon*east,southward=(y-h/2)/k-camera.lat;
    const a=eastward*320+southward*150,b=southward*310-eastward*91;
    x+=sweep*(Math.sin(b+.85)+.36*Math.sin(a+2.1*b));
    y+=sweep*(Math.sin(a)+.36*Math.sin(2.6*a-b))
   }
   if(ring)ring.push([x,y]);
   else if(first)path.moveTo(x,y);
   else path.lineTo(x,y)
  }
  // Keep the start of a dashed river to preserve the dash phase.
  // Trim the unseen tail before subdividing long stretches into
  // thousands of small brush marks.
  let end=line.length;
  if(dashed){
   while(end>=4){
    const i=end-2;
    if(!(line[i]<west&&line[i-2]<west||line[i]>eastEdge&&line[i-2]>eastEdge||
         line[i+1]>north&&line[i-1]>north||line[i+1]<south&&line[i-1]<south))break;
    end-=2
   }
   if(end<4)continue
  }
  let u,v;
  for(let i=0;i<end;i+=2){
   let [x,y]=project(line[i],line[i+1]);
   if(extra){
    const dx=(line[i]-hogon.lon)*east*1000;
    // Broaden the inlet near the anchor, tapering the extra width
    // towards the headlands. Leave more paper to the west.
    x+=extra*(.35*dx+1.36*Math.tanh(dx)-.22);
    y+=extra*(1+(hogon.lat-line[i+1])*460)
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
   const points=clipRing(ring,apron);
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
function drawRidges(k,pen,margin=0){
 const z=k/reliefScale(k);
 for(const ridge of terrain.ridges(margin)){
  if(z<=ridge.start)continue;
  const {lon,lat,clearance}=ridge;
  const [x,y]=project(lon,lat);
  if(!inside(x,y,100+margin))continue;
  const alpha=ridgeInk(k,ridge);
  if(!alpha)continue;
  const {size,height,seed}=profileOf(ridge);
  pen.globalAlpha=.88*alpha;
  hill(x,y,size,height,seed,ridgeScale(k,clearance),pen)
 }
}
function drawSurvey(gates,paper,pen,margin=0){
 const width=w+2*margin,height=h+2*margin;
 const k=camera.scale;
 const land=pathOf(shores,1,true,false,margin),water=pathOf(lakes,1,true,false,margin);
 const detailInk=reveal(k,80,.6);
 paper.lineCap=paper.lineJoin='round';
 paper.fillStyle='#c5d5d3';paper.fillRect(-margin,-margin,width,height);
 paper.fillStyle='#fff9ea';paper.fill(land,'evenodd');
 paper.fillStyle='#b3cacc';paper.fill(water,'evenodd');
 for(const line of [land,water]){
  if(detailInk){
   paper.globalAlpha=detailInk;stroke(line,'#4d766b28',5,paper);paper.globalAlpha=1
  }
  stroke(line,'#475546a0',1.15,paper);
  stroke(line,'#38311fc0',.52,paper)
 }
 const dry=new Path2D(water);
 dry.rect(-margin,-margin,width,height);
 pen.lineCap=pen.lineJoin='round';
 pen.save();pen.clip(land,'evenodd');pen.clip(dry,'evenodd');
 drawRidges(k,pen,margin);
 drawVillages(k,pen,margin);
 pen.globalAlpha=1;
 drawRoutes(k,detailInk,pen,gates,margin);
 pen.restore();
 // Canvas hit tests use backing pixels, including the extra margin.
 const matrix=paper.getTransform();
 return (x,y)=>{
  const u=x*matrix.a+matrix.e,v=y*matrix.d+matrix.f;
  return paper.isPointInPath(land,u,v,'evenodd')&&!paper.isPointInPath(water,u,v,'evenodd')
 }
}
// Keep the watercolour and the pen strokes separate. The frame still
// needs its own cut-outs for buildings, lettering and small cartouches.
let survey;
function regionalSurvey(moving,gates){
 const k=camera.scale,dpr=c.getTransform().a;
 if(survey?.plan===plan&&survey.w===w&&survey.h===h){
  const {anchor,width,height,paper,pen,onLand}=survey;
  const zoom=k/anchor.scale;
  const [x,y]=project(anchor.lon,anchor.lat);
  const left=x-width*zoom/2,top=y-height*zoom/2;
  // A gate cuts through the ink before roads are drawn. Only a pan
  // with the same silhouettes and ink strengths can reuse those holes.
  const matches=survey.gates.length===gates.length&&gates.every(({outline,opacity},i)=>
   outline===survey.gates[i].outline&&maskInk(opacity)===maskInk(survey.gates[i].opacity));
  const usable=moving?withinHalfStep(zoom)&&(!gates.length||zoom===1):
   zoom===1&&exactCopy(paper.canvas,left,top,width,height,dpr);
  if(matches&&usable&&left<=0&&top<=0&&left+width*zoom>=w&&top+height*zoom>=h){
   c.drawImage(paper.canvas,left,top,width*zoom,height*zoom);
   mapInk.drawImage(pen.canvas,left,top,width*zoom,height*zoom);
   return (u,v)=>onLand((u-x)/zoom+w/2,(v-y)/zoom+h/2)
  }
 }
 // A long flight can reuse the departure view but will quickly
 // outpace a new sheet. Draw only what fits in the frame.
 if(flight&&!flight.step){
  survey=null;
  return drawSurvey(gates,c,mapInk)
 }
 // Leave a quarter sheet for the first drag. Replenish a narrower
 // border in motion. A zoom in needs only the centre of the sheet.
 let pad=Math.ceil(Math.max(w,h)/4);
 if(moving)pad=flight&&flight.to.scale>=k?0:Math.ceil(Math.min(w,h)*.17);
 const width=w+2*pad,height=h+2*pad;
 const ratio=Math.min(dpr,Math.sqrt(2400000/(width*height)));
 if(!moving&&(ratio!==dpr||!Number.isInteger(dpr))){
  survey=null;
  return drawSurvey(gates,c,mapInk)
 }
 function layer(){
  const ctx=surface(Math.ceil(width*ratio),Math.ceil(height*ratio));
  ctx.scale(ctx.canvas.width/width,ctx.canvas.height/height);
  ctx.translate(pad,pad);
  return ctx
 }
 const paper=layer(),pen=layer();
 const onLand=drawSurvey(gates,paper,pen,pad);
 survey={anchor:{...camera},plan,w,h,width,height,paper,pen,onLand,gates};
 c.drawImage(paper.canvas,-pad,-pad,width,height);
 mapInk.drawImage(pen.canvas,-pad,-pad,width,height);
 return onLand
}
function landscape(stamps){
 const pen=mapInk;
 if(pen.canvas.width!==canvas.width||pen.canvas.height!==canvas.height){
  pen.canvas.width=canvas.width;pen.canvas.height=canvas.height
 }
 const matrix=c.getTransform();
 pen.setTransform(matrix);
 // Resizing the backing store resets the join. A cached survey skips
 // the strokes that would normally round it before cutting out the pins.
 pen.lineJoin=pen.lineCap='round';
 pen.clearRect(0,0,w,h);
 // At close range a road can pass through a gate. There is no
 // benefit to drawing a wider sheet for those gates during a zoom.
 const moving=!!(flight||panTimer);
 const gates=stamps.filter(stamp=>stamp.crossing);
 const buffer=(!gates.length||panTimer&&pointers.size<2)&&!reduceMotion.matches&&
  frame.hasAttribute('data-ready')&&!frame.hasAttribute('data-resizing');
 if(!buffer)survey=null;
 const onLand=buffer?regionalSurvey(moving,gates):drawSurvey(gates,c,pen);
 for(const stamp of stamps)reservePaper(stamp);
 return onLand
}
function drawVillages(k,pen,margin=0){
 if(k<=villageStart)return;
 for(const {lon,lat,drawing,start} of terrain.hamlets(margin)){
  if(k<=start)continue;
  const [x,y]=project(lon,lat);
  if(!inside(x,y,40+margin))continue;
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
// Leave the main rivers on the country sheet. Spread the next
// branches over three times the zoom range, then halve the spacing
// to catch up at district scale. Preserve downstream order throughout.
const mainRiverLimit=90;
const insetRivers=rivers.filter((_,i)=>geography.riverStarts[i]<=mainRiverLimit);
const riverStarts=geography.riverStarts.map(start=>
 start+Math.max(0,Math.min(2*(start-mainRiverLimit),(1500-start)/2)));
const drainage=network(rivers,riverStarts);
const highways=network(roads,geography.roadStarts);
function routeFade(k,start){return reveal(k,start,.6)}
function routePaths(groups,k,margin=0){
 const solid=[],paths=[];
 for(const [start,lines] of groups){
  const alpha=routeFade(k,start);
  if(!alpha)break;
  if(alpha===1)solid.push(...lines);
  else paths.push({path:pathOf(lines,0,false,groups===drainage,margin),alpha})
 }
 if(solid.length)paths.unshift({path:pathOf(solid,0,false,groups===drainage,margin),alpha:1});
 return paths
}
function drawRoutes(k,detailInk,pen,gates,margin){
 function trace(paths,colour,width,weight=1){
  if(!weight)return;
  for(const {path,alpha} of paths){
   pen.globalAlpha=alpha*weight;
   stroke(path,colour,width,pen)
  }
 }
 pen.save();
 const streams=routePaths(drainage,k,margin);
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
 // Clear terrain and water beneath a crossing before laying the road
 // over them. The road can then show through open bays in the gate.
 for(const gate of gates)reservePaper(gate,true,pen);
 const ways=routePaths(highways,k,margin);
 const width=roadWidth(k);
 trace(ways,'#c181391f',width*1.8);
 trace(ways,'#9353279c',width+Math.min(1.4,k/700));
 trace(ways,'#edc77e',width);
 trace(ways,'#fff3d836',width*.46);
 pen.restore()
}
const dotOutline=new Path2D();
dotOutline.ellipse(0,0,7,9,0,0,2*Math.PI);
// A grazing road keeps the soft edge that hides slivers above roofs.
// A crossing gets the same narrow strip of paper as a cartouche.
const rim=1.25,buildingMargin=5;
function maskInk(opacity){return smooth(opacity/.14)}
function reservePaper({outline,x,y,scale,opacity,pad,building,crossing=0,edge,mask,arches},beforeRoads=false,pen=mapInk){
 pen.save();pen.translate(x,y);pen.scale(scale,scale);
 pen.globalCompositeOperation='destination-out';
 if(arches)pen.clip(arches,'evenodd');
 const ink=maskInk(opacity);
 pen.strokeStyle='#000';
 if(crossing&&!beforeRoads){
  pen.save();
  if(mask)pen.clip(mask,'evenodd');
  pen.globalAlpha=ink;
  pen.lineWidth=2*rim/scale;
  pen.fill(edge);pen.stroke(edge);pen.restore()
 }
 const strength=beforeRoads?crossing:1-crossing;
 if(strength){
  // Keep water out of open gateways throughout the handover.
  pen.globalAlpha=beforeRoads?ink:ink*strength;
  pen.fill(outline);
  pen.globalAlpha=ink*strength;
  pen.lineWidth=2*pad/scale;
  pen.stroke(outline);
  if(building&&pad===buildingMargin){
   for(let gap=1;gap<buildingMargin;gap++){
    pen.globalAlpha=ink*strength*(1-gap/buildingMargin);
    pen.lineWidth=2*(pad+gap)/scale;
    pen.stroke(outline)
   }
  }
 }
 pen.restore();
 // Keep the wash and the shoreline out of the fine timberwork too.
 if(!building||beforeRoads)return;
 c.save();c.translate(x,y);c.scale(scale,scale);
 c.globalAlpha=opacity;
 c.fillStyle=c.strokeStyle='#fff9ea';c.lineWidth=8/scale;
 c.fill(outline);c.stroke(outline);
 c.restore()
}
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
 if(focusSite&&!within.includes(focusSite))focusSite=null;
 if(!plan||plan.within!==within||plan.small!==small||plan.focus!==focusSite){
  const order=focusSite?[focusSite,...within.filter(s=>s!==focusSite)]:within;
  plan={within,focus:focusSite,small,...planNames(order,small)}
 }
}
function markSites(controls){
 markers=[];
 const shown=new Set(),points=[],stamps=[];
 const scale=camera.scale;
 const growth=nameScale(scale);
 const radius=dotRadius(scale),dotScale=radius/11;
 const z=scale/growth;
 const stops=groupStops(),artwork=[];
 const overview=scale<2*base;
 for(const pin of plan.pins){
  const {s,size,art,side,bw,bh,cw,ch}=pin;
  const [x,y]=project(s.lon,s.lat);
  if(!inside(x,y))continue;
  const {alpha,full,size:factor,caption}=inscription(z,pin);
  const stop=stops.get(s);
  const many=stop?.group.sites.length>1;
  // On the country sheet the entire group zooms in. Print its
  // cartouches together below, including the leading site.
  if(overview&&(!stop||many))continue;
  const ink=edgeInk(x,y,0,0,controls);
  const opacity=ink*alpha*full,point=ink*alpha*(1-full);
  if(opacity+point<.01)continue;
  const el=s.button;
  let offset=0,dy=0;
  if(point)stamps.push({outline:dotOutline,x,y,scale:dotScale,opacity:point,pad:3});
  if(opacity){
   const imprint=stamp(s,size,art),{building}=imprint;
   // The button and its lettering follow the map scale. Only the
   // drawing grows from a miniature as new space opens around it.
   building.canvas.style.width=bw*factor+'px';
   building.canvas.style.height=bh*factor+'px';
   const bridge=s.slug==='megane-bridge';
   // At district scale let through roads meet the drawing. Fade the
   // wider margin back in over the outer 30% as a road clears the roof.
   const distance=z/(factor*pin.roadClearance);
   const crossing=bridge?0:reveal(scale,1500,.55)*smooth((1-distance)/.3);
   stamps.push({outline:building.outline,edge:building.edge,mask:building.mask,arches:building.arches,
    x,y,scale:growth*factor,opacity,
    building:true,pad:bridge?2:buildingMargin,crossing});
   if(el.firstChild!==building.canvas)el.replaceChildren(building.canvas);
   if(point)points.push({s,x,y,point});
   const X=x+side*(bw*factor+cw)/2*growth;
   const Y=y+pin.dy*growth;
   const visible=caption*edgeInk(X,Y,cw/2*growth,ch/2*growth,controls);
   if(visible){
    const label=imprint.caption();
    offset=side*cw/2*growth;
    dy=pin.dy;
    stamps.push({outline:label.outline,x:X,y:Y,scale:growth,opacity:opacity*visible,pad:rim});
    if(el.lastChild!==label.canvas)el.append(label.canvas);
    el.style.flexDirection=side>0?'row':'row-reverse';
    label.canvas.style.opacity=visible
   }else if(el.lastChild!==building.canvas)el.lastChild.remove();
   // Centre the button on the oval. Asymmetric margins hold the
   // drawing at its surveyed position and keep both targets clickable.
   building.canvas.style.marginBlock=Math.max(0,-2*dy)+'px '+Math.max(0,2*dy)+'px'
  }else{
   // Shrink the ink on the country sheet, keeping the 22px button.
   if(el.firstChild!==dotStamp(s))el.replaceChildren(s.dot);
   s.dot.style.scale=dotScale
  }
  el.style.transform='translate('+(x+offset)+'px,'+(y+dy*growth)+'px) translate(-50%,-50%) scale('+(opacity?growth:1)+')';
  el.style.opacity=opacity||point;
  // Keep painting the fade without making blank paper clickable.
  // Count the dot too, even when the building is only just appearing.
  el.toggleAttribute('inert',opacity+point<.25);
  const rx=opacity?bw*factor*growth/2:11,ry=opacity?bh*factor*growth/2:11;
  if(many)Object.assign(stop,{side,rx,ry});
  artwork.push({x,y,dx:rx,dy:ry});
  if(offset)artwork.push({x:x+side*(rx+Math.abs(offset)),y:y+pin.dy*growth,dx:Math.abs(offset),dy:ch*growth/2})
  shown.add(s);
  if(el.hidden)el.hidden=false;
  markers.push({s,X:x,Y:y})
 }
 for(const site of sites)if(!site.button.hidden&&!shown.has(site))site.button.hidden=true;
 const onLand=landscape(stamps);
 const occupied=artwork.slice();
 for(const stop of stops.values()){
  const {group}=stop;
  if(group.sites.length<2)continue;
  const grouped=group.sites.filter(s=>inView(s)&&!pinAvailable(s));
  if(!grouped.length)continue;
  const hidden=[],dots=stop.dots=[];
  for(const s of grouped){
   const [x,y]=project(s.lon,s.lat);
   // Keep ink off the roofs and labels as they grow past nearby dots.
   let ink=edgeInk(x,y,3,3,controls);
   if(!overview)for(const b of artwork){
    const gap=Math.max(Math.abs(x-b.x)-b.dx,Math.abs(y-b.y)-b.dy);
    ink=Math.min(ink,smooth(gap/4))
   }
   // Remove a site from the count as soon as its dot accepts taps.
   const visible=ink>.5;
   if(!visible)hidden.push(s);
   if(ink)dots.push({s,x,y,ink,visible})
  }
  stop.unnumbered=overview||!hidden.length;
  stop.members=stop.unnumbered?grouped:hidden;
  if(stop.unnumbered){
   // Keep a zoom target on the clearest dot even without a number.
   stop.ink=0;
   for(const {x,y,ink} of dots){
    if(ink>stop.ink)Object.assign(stop,{x,y,ink})
   }
  }else placeCount(stop,controls,occupied,onLand);
 }
 showCounts(stops);
 c.save();c.resetTransform();c.drawImage(mapInk.canvas,0,0);c.restore();
 c.save();
 // Keep the dots on their sites even when the count has to move.
 inkDots=[];
 for(const {n,dots} of stops.values()){
  for(const {s,x,y,ink,visible} of dots??[]){
   c.globalAlpha=ink;
   c.drawImage(dotStamp(s),x-smallDot,y-smallDot,2*smallDot,2*smallDot);
   if(n.button&&visible)inkDots.push({x,y,button:n.button})
  }
 }
 for(const {s,x,y,point} of points){
  c.globalAlpha=point;c.drawImage(dotStamp(s),x-radius,y-radius,2*radius,2*radius)
 }
 c.restore()
 syncLocation();
 const obstacles=controls.concat([...stops.values()]);
 c.save();c.globalCompositeOperation='multiply';
 for(const {lon,lat,name,size,start,major,dx,dy} of plan.names){
  if(z<=start)continue;
  const [u,v]=project(lon,lat),x=u+dx*growth,y=v+dy*growth;
  if(!inside(x,y))continue;
  const alpha=reveal(z,start)*edgeInk(x,y,size*.65*growth,name.length*size*.5*growth,obstacles);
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
const maxDensity=2;
function paint(){
 const moving=flight||panTimer||frame.hasAttribute('data-resizing');
 sizePaper(c,w,h,maxDensity,moving,flight&&!flight.step);
 const used=[];
 const rect=frame.getBoundingClientRect();
 for(const ctrl of [$('#views'),$('.zoom')]){
  const box=ctrl.getBoundingClientRect();
  used.push({x:box.left-rect.left+box.width/2,y:box.top-rect.top+box.height/2,dx:box.width/2+3,dy:box.height/2+3})
 }
 planSheet();drawRegion(used);markSites(used);
 c.save();c.globalCompositeOperation='multiply';c.fillStyle=paperPattern();c.fillRect(0,0,w,h);c.restore();
 frame.toggleAttribute('data-painted',!moving&&!missingDistricts());
 panDrawn()
}
// Leave enough space for a ridge just outside the frame. The national
// sheet shows peaks only, so it never waits for the local detail.
let localOnly=true;
function missingDistricts(){
 if(!localOnly||!camera)return false;
 const {lon,lat,scale}=camera;
 if(scale<=villageStart&&scale/reliefScale(scale)<=ridgeStart)return false;
 return !aroundKyoto(lon,lat,(w/2+120)/(scale*east),(h/2+120)/scale)
}
// Give the opening drawings the full connection. For a link or restored
// camera elsewhere, request the rest of the survey straight away.
const openingDistrict=!returning?.view&&!openingHash&&(view==='kyoto'||view==='all');
const districtsReady=(openingDistrict?artworkReady:Promise.resolve()).then(async()=>{
 const response=await fetch('districts.json');
 if(!response.ok)throw Error('District data unavailable ('+response.status+')');
 completeLandscape(await response.json());
 terrain=indexTerrain();
 survey=null
}).catch(console.error).finally(()=>{
 const repaint=missingDistricts();
 localOnly=false;
 if(repaint)draw()
});
Promise.all([document.fonts.load('24px Brush'),artworkReady,!openingDistrict&&districtsReady]).then(()=>{
 measure();
 frame.dataset.ready='';offerPlace();
 document.documentElement.classList.remove('loading');
 observeMapResize(()=>{
  // The resize preview already placed every inscription. Reprint
  // only if the dimensions changed again or the preview was reduced.
  if(w!==frame.clientWidth||h!==frame.clientHeight||c.getTransform().a!==Math.min(maxDensity,devicePixelRatio))measure();
  else frame.toggleAttribute('data-painted',!motion&&!panTimer&&!missingDistricts())
 })
}).catch(error=>{loadingDelay();console.error(error)})

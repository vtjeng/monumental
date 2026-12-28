async()=>{
 await districtsReady;
 const original=hill,origin=camera;
 // Exercise the actual animation, including a second step before the
 // first has finished. The same ground point must stay under the cursor.
 const shortcut=view;
 const x=w*.67,y=h*.34;
 const lon=origin.lon+(x-w/2)/(east*origin.scale),lat=origin.lat-(y-h/2)/origin.scale;
 // Measure each count relative to its own site. During a split a
 // count used to jump from one side of a building to the other and
 // temporary groups would flash for a single frame.
 function countOffsets(){
  const visible=new Map(),sheet=frame.getBoundingClientRect();
  for(const {site,button} of groupNodes){
   if(!button||button.hidden||!button.textContent||+getComputedStyle(button).opacity<.25)continue;
   // The lettering can slide within its hit area to stay on land.
   const r=button.firstChild.getBoundingClientRect(),[u,v]=project(site.lon,site.lat);
   visible.set(site,[r.x+r.width/2-sheet.x-u,r.y+r.height/2-sheet.y-v])
  }
  return visible
 }
 let counts=countOffsets();
 const insetStart=region.hidden?null:region.getBoundingClientRect();
 let intermediate=0;
 const target=Math.min(maxScale,origin.scale*zoomStep**2);
 stepZoom(zoomStep,x,y);
 stepZoom(zoomStep,x,y);
 while(motion){
  await new Promise(requestAnimationFrame);
  const [u,v]=project(lon,lat);
  if(Math.hypot(x-u,y-v)>.1)throw Error('Zoom drifted from pointer');
  // The inset can yield to a site at the destination, but must not
  // disappear in flight or find another corner as the map moves.
  if(insetStart&&(flight||!region.hidden)){
   const box=region.getBoundingClientRect();
   if(['x','y','width','height'].some(key=>box[key]!==insetStart[key]))
    throw Error('Minimap moved during zoom')
  }
  if(flight){
   const next=countOffsets();
   for(const [site,[dx,dy]] of next){
    const last=counts.get(site);
    if(!last)throw Error('Transient count at '+site.name);
    // A quarter of the hit area allows for the drawing growing underneath.
    if(Math.hypot(dx-last[0],dy-last[1])>10)throw Error('Jumping count at '+site.name)
   }
   counts=next
  }
  if(camera.scale>origin.scale&&camera.scale<target)intermediate++
 }
 if(Math.abs(camera.scale-target)>.001)throw Error('Lost zoom step');
 if(!reduceMotion.matches&&target>origin.scale&&!intermediate)throw Error('Zoom jumped');
 position(origin,shortcut);
 paint();
 // A resize during a long flight must not strand the reader halfway.
 const castle=sites.find(s=>s.slug==='kochi-castle');
 locate(castle);
 await new Promise(requestAnimationFrame);
 measure();
 if(Math.hypot(camera.lon-castle.lon,camera.lat-castle.lat)>1e-8||castle.button.hidden)
  throw Error('Lost destination on resize');
 position(origin,shortcut);
 paint();
 // Scroll back before the pending zoom has reached its target.
 if(!reduceMotion.matches&&origin.scale<maxScale/zoomStep){
  stepZoom(zoomStep,x,y);
  await new Promise(requestAnimationFrame);
  const before=camera.scale;
  stepZoom(.97,x,y);
  while(motion){
   await new Promise(requestAnimationFrame);
   if(camera.scale>before+.001)throw Error('Continued zoom after reversing scroll')
  }
  position(origin,shortcut);
  paint()
 }
 // Cross each transition in both directions. The inland temple can
 // open at regional scale. The shrine must wait for its island to
 // clear the miniature and then the larger cartouche.
 for(const [site,scales] of [[sites[0],[100,300,650]],[sites[6],[1700,6200,16000]]]){
  for(const step of [0,1,2,1,0]){
   camera={lon:site.lon,lat:site.lat,scale:scales[step]};
   paint();
   const [image,label]=site.button.children;
   if(!pinAvailable(site)||(image===site.dot)!==(step===0)||!!label!==(step===2))
    throw Error('Wrong zoom stage at '+site.name+' at '+camera.scale);
   if(!step)continue;
   const land=pathOf(shores,1,true),mask=surface(1,1),sheet=frame.getBoundingClientRect();
   for(const layer of site.button.children){
    const r=layer.getBoundingClientRect();
    for(const x of [r.left,r.right])for(const y of [r.top,r.bottom]){
     if(!mask.isPointInPath(land,x-sheet.x,y-sheet.y,'evenodd'))
      throw Error('Artwork across the shoreline at '+site.name)
    }
   }
  }
 }
 // Hold a building near the side of the viewport where its oval would
 // extend off the paper. Zoom past the point where the oval stops fitting.
 const {s,side}=plan.pins[0];
 const anchor=side<0?56:w-56;
 let last=0;
 for(const scale of [300,500,700,1600,3200,6400,15000]){
  camera={scale,lon:s.lon+(w/2-anchor)/scale/east,lat:s.lat};
  paint();
  const image=s.button.firstChild;
  if(s.button.hidden||image===s.dot||+s.button.style.opacity<.98)throw Error('Lost building near edge');
  const width=image.getBoundingClientRect().width;
  if(width+.01<last)throw Error('Building shrank near edge');
  last=width
 }
 // Just inside the paper, the building is still painted but barely
 // legible. Check the native button and the larger touch radius in
 // both directions as the same building moves into view and back.
 const sheetBounds=frame.getBoundingClientRect();
 for(const [left,available] of [[7,false],[45,true],[7,false]]){
  const scale=8000;
  camera={scale,lon:s.lon+(w/2-left)/scale/east,lat:s.lat};
  paint();
  const hit=document.elementFromPoint(sheetBounds.x+left,sheetBounds.y+h/2);
  if(s.button.hidden||!(+s.button.style.opacity>0))throw Error('Missing edge fade');
  if((hit===s.button)!==available||(nearestPin(left,h/2,22)===s)!==available)
   throw Error('Hit target out of step with edge fade at '+left);
  s.button.focus({preventScroll:true});
  if((document.activeElement===s.button)!==available)throw Error('Focus out of step with edge fade at '+left);
  s.button.blur()
 }
 camera=origin;
 paint();
 // The 680× and 705× phone views of Kyoto are inland. Check both
 // the fill and its bounds. A large path can rasterise correctly
 // here but overflow on a mobile GPU. Use Wakayama as a coastal control.
 function checkLand(){
  const temple=sites[0],land=surface(w,h);
  for(const scale of [11100,11500,maxScale]){
   camera={lon:temple.lon,lat:temple.lat,scale};
   const path=pathOf(shores,1,true);
   land.clearRect(0,0,w,h);
   land.fill(path,'evenodd');
   const pixels=land.getImageData(0,0,w,h).data;
   for(let i=3;i<pixels.length;i+=4)if(pixels[i]!==255)throw Error('Sea in Kyoto at '+scale);
   // All land this far inland must fit inside the clipping margin.
   for(const [x,y] of [[-50,0],[w+50,0],[0,-50],[0,h+50]]){
    if(land.isPointInPath(path,x,y,'evenodd'))throw Error('Unbounded coast at '+scale)
   }
  }
  camera={lon:135.08,lat:34.28,scale:1600};
  const coast=pathOf(shores,1,true);
  if(land.isPointInPath(coast,...project(135.04,34.28),'evenodd')||
    !land.isPointInPath(coast,...project(135.12,34.28),'evenodd'))throw Error('Lost coast');
  camera=origin
 }
 checkLand();
 // Follow a short drag and pinch across the Wakayama coast. A count's
 // land test must follow the moving paper, including at double density.
 if(!reduceMotion.matches){
  position({lon:135.08,lat:34.28,scale:850});
  paint();
  const first=survey,drawLand=landscape;
  let onLand;
  landscape=stamps=>onLand=drawLand(stamps);
  try{
   // Finish this one drawing synchronously while the gesture is active.
   move(camera,w/2,h/2,w/2+28,h/2+8,1);
   stopMotion();
   if(!first||survey!==first)throw Error('Lost regional survey during a short drag');
   move(camera,w/2,h/2,w/2,h/2,1.05);
   stopMotion();
   if(onLand(...project(135.04,34.28))||!onLand(...project(135.12,34.28)))
    throw Error('Pinch displaced the shoreline');
   while(panTimer||motion)await new Promise(requestAnimationFrame);
   if(survey&&['lon','lat','scale'].some(key=>survey.anchor[key]!==camera[key]))
    throw Error('Stale landscape after pinch')
  }finally{
   landscape=drawLand;
   position(origin,shortcut);
   paint()
  }
  // Centre a ridge north of Kyoto. A long pinch used to enlarge the
  // old ink, shrinking it at each refresh and once more on release.
  const start={lon:135.66811,lat:35.35714,scale:850};
  position(start);paint();
  let width;
  hill=(x,y,size,height,seed,growth,pen)=>{
   if(x===w/2&&y===h/2)width=size*growth;
   original(x,y,size,height,seed,growth,pen)
  };
  try{
   let last=0;
   // Span several former redraw thresholds, then reverse direction.
   for(const ratio of [1.1,1.2,1.3,1.5,1.8,2.1,1.9]){
    const growing=start.scale*ratio>camera.scale;
    width=0;
    move(start,w/2,h/2,w/2,h/2,ratio);
    stopMotion();
    if(!width||(growing?width<=last:width>=last))throw Error('Ridge jumped during pinch at '+ratio);
    last=width
   }
   width=0;
   settlePan();stopMotion();
   if(width!==last)throw Error('Ridge changed on release')
  }finally{
   hill=original;
   position(origin,shortcut);paint()
  }
 }
 // The upper tip of Menuma's oval used to sit in the broad channel.
 // Sample the actual rendered label on both sides of the district zoom.
 function checkBank(){
  const site=sites.find(s=>s.slug==='menuma-shodenzan'),pen=surface(w,h);
  const rect=frame.getBoundingClientRect();
  for(const scale of [2000,2500,2900,4000]){
   camera={lon:site.lon,lat:site.lat,scale};
   paint();
   const [drawing,label]=site.button.children;
   if(site.button.hidden||!label||+label.style.opacity<.9)throw Error('Lost Menuma cartouche');
   const art=drawing.getBoundingClientRect(),oval=label.getBoundingClientRect();
   if(Math.abs(art.y+art.height/2-rect.y-h/2)>.5)throw Error('Moved Menuma drawing');
   const water=pathOf(lakes,1,true);
   for(let i=1;i<20;i++){
    if(pen.isPointInPath(water,oval.x+oval.width/2-rect.x,oval.y+oval.height*i/20-rect.y,'evenodd'))
     throw Error('Water beneath Menuma cartouche at '+scale)
   }
  }
  camera=origin
 }
 checkBank();
 // At district scale a hairline of the Kyoto road used to peek out
 // above the roof of Kiyomizu-dera. Sample the central strip between
 // the finial and the ridge. The full road should emerge farther out.
 function checkRoof(){
  const temple=sites[0],ratio=mapInk.canvas.width/w;
  function ink(scale){
   camera={lon:temple.lon,lat:temple.lat,scale};
   paint();
   const pixels=mapInk.getImageData((w/2-4)*ratio,(h/2-42)*ratio,8*ratio,34*ratio).data;
   let peak=0;
   for(let i=3;i<pixels.length;i+=4)peak=Math.max(peak,pixels[i]);
   return peak
  }
  // The smaller stamp clears the road earlier. Allow faint edge pixels.
  if(ink(plan.small?1050:1360)>48)throw Error('Road sliver above Kiyomizu-dera');
  if(ink(2300)<200)throw Error('Road missing north of Kiyomizu-dera');
  camera=origin;
  paint()
 }
 checkRoof();
 // At Nanzen-ji the bend passes behind the Sanmon at district scale.
 // Check the centre bay in the original drawing, independent of the
 // masking path. The road must be visible there, never on the posts.
 function checkGate(){
  const temple=sites.find(s=>s.slug==='nanzen-ji'),previous=focusSite;
  focusSite=temple;
  planSheet();
  const pin=plan.pins[0],ratio=mapInk.canvas.width/w;
  let through=false;
  for(const scale of [4000,5000,6200,7400,8200,9600]){
   camera={lon:temple.lon,lat:temple.lat,scale};
   paint();
   const growth=nameScale(scale);
   const unit=ratio*growth*inscription(scale/growth,pin).size*pin.art/temple.drawing[2];
   const x=w*ratio/2,y=h*ratio/2;
   // Bay centre (88,121) and flanking posts in a 246 by 138 drawing.
   function roadAt(dx){
    const pixels=mapInk.getImageData(Math.round(x+dx*unit)-1,Math.round(y+52*unit)-1,2,2).data;
    for(let i=0;i<pixels.length;i+=4){
     if(pixels[i+3]>130&&pixels[i]>180&&pixels[i+2]<165)return true
    }
    return false
   }
   through ||= roadAt(-35);
   if(roadAt(-50)||roadAt(-21))throw Error('Road on a gatepost at '+scale)
  }
  if(!through)throw Error('Road missing through the gate at Nanzen-ji');
  focusSite=previous;
  camera=origin;
  paint()
 }
 checkGate();
 // Track the river's rendered centre as Sanjūsangen-dō grows from
 // a dot. Undo camera magnification before comparing screen pixels.
 function checkWaterMotion(){
  const mask=surface(256,256),site=sites[9];
  const draw=()=>{
   mask.clearRect(0,0,256,256);
   mask.save();mask.translate(128-w/2,128-h/2);
   mask.lineWidth=riverWidth(camera.scale);
   for(const {path} of routePaths(drainage,camera.scale))mask.stroke(path);
   mask.restore()
  };
  let previous;
  for(let scale=5000;scale<=12000;scale*=1.02){
   camera={lon:site.lon,lat:site.lat,scale};
   draw();
   const row=mask.getImageData(0,128,128,1).data;
   let sum=0,weight=0;
   for(let x=0;x<128;x++){
    const ink=row[4*x+3];
    sum+=ink*(x+.5-128);weight+=ink
   }
   if(!weight)throw Error('Missing river beside '+site.name);
   const offset=sum/weight*9000/scale;
   // Leave two pixels for brush texture and rasterisation.
   if(previous!==undefined&&Math.abs(offset-previous)>2)throw Error('River moved beside '+site.name+' at '+scale);
   previous=offset
  }
  // Search and selection may change which stamps are visible. At a
  // fixed camera they must leave the underlying waterways identical.
  const originalPlan=plan;
  for(const s of sites){
   camera={lon:s.lon,lat:s.lat,scale:11500};
   draw();
   const before=mask.getImageData(0,0,256,256).data;
   plan={...originalPlan,pins:[]};
   draw();
   plan=originalPlan;
   const after=mask.getImageData(0,0,256,256).data;
   for(let i=3;i<before.length;i+=4)if(before[i]!==after[i])
    throw Error('Filtering moved water at '+s.name)
  }
  camera=origin
 }
 checkWaterMotion();
 // Check the actual ink before the small knockout around each building.
 // A masked river running through the middle of a hall can still look
 // as if the hall spans the river. The bridge should do exactly that.
 function checkBanks(){
  const mask=surface(w,h);
  // Let a dashed river extend well beyond both edges. The first point
  // sets the dash phase. Only the tail after the last crossing can go.
  camera={lon:135,lat:35,scale:11500};
  const span=w/(camera.scale*east);
  const river=[135-2*span,35,135-span,35,135,35,135+span,35,135+2*span,35];
  bounds.set(river,[135-2*span,35,135+2*span,35]);
  const path=pathOf([river],0,false,true);
  bounds.delete(river);
  mask.lineWidth=12;
  if(!mask.isPointInStroke(path,-w,h/2)||!mask.isPointInStroke(path,w/2,h/2)||
     mask.isPointInStroke(path,2*w,h/2))throw Error('Check clipping of dashed rivers');
  // At these two intermediate zooms the pagoda on the river side of
  // Ishiyama-dera used to take a notch out of the bank. Check the
  // whole width of the drawing, including two pixels of clear paper.
  const temple=plan.pins.find(pin=>pin.s.num===51);
  for(const scale of [3072,5944]){
   camera={lon:temple.s.lon,lat:temple.s.lat,scale};
   const growth=nameScale(scale);
   const width=temple.bw*growth*inscription(scale/growth,temple).size;
   mask.lineWidth=riverWidth(scale)+width+4;
   if(routePaths(drainage,scale).some(({path})=>mask.isPointInStroke(path,w/2,h/2)))
    throw Error('River touching Ishiyama-dera at '+scale)
  }
  // Test the entire stairway and the western oval against the actual
  // lake fill, including the handover to the full-size island drawing.
  const island=plan.pins.find(pin=>pin.s.slug==='hogon-ji');
  for(const scale of [900,1100,1500,1800,3400,5000,7200,11500,24000,31228,44000,60000,85000,maxScale]){
   camera={lon:island.s.lon,lat:island.s.lat,scale};
   const water=pathOf(lakes,1,true),growth=nameScale(scale);
   const {size,full,caption}=inscription(scale/growth,island);
   if(!full)continue;
   function dry(dx,dy){
    if(mask.isPointInPath(water,w/2+dx*growth,h/2+dy*growth,'evenodd'))
     throw Error('Lake Biwa under Hōgon-ji at '+scale)
   }
   const half=island.bw*size/2;
   for(let i=0;i<48;i++){
    const a=i*Math.PI/24;
    dry(half*Math.cos(a),island.bh*size/2);
    if(caption)dry(island.side*(half+island.cw/2)+island.cw/2*Math.cos(a),island.ch/2*Math.sin(a))
   }
  }
  for(const scale of [11500,30000]){
   for(const pin of plan.pins){
    const {s,bw,bh}=pin;
    if(![6,20,28,44,51,52,58,72,87].includes(s.num))continue;
    camera={lon:s.lon,lat:s.lat,scale};
    const x=w/2,y=h/2;
    if(mask.isPointInPath(pathOf(lakes,1,true),x,y,'evenodd'))throw Error(s.name+' in a lake');
    const ink=inscription(scale/nameScale(scale),pin);
    if(!ink.full||!ink.alpha)continue;
    const radius=Math.min(bw,bh)*nameScale(scale)*ink.size*.3;
    mask.lineWidth=riverWidth(scale)+2*radius;
    const crossing=routePaths(drainage,scale).some(({path})=>mask.isPointInStroke(path,x,y));
    if(crossing!==(s.slug==='megane-bridge'))throw Error('Check river at '+s.name+' at '+scale)
   }
  }
  camera=origin
 }
 checkBanks();
 // Cross each split both ways. Keep Murakami House as a dot on the
 // regional sheet and both Kyoto drawings at district scale.
 const splits=plan.small?[[12,2017,2138,2700],[1,1760,1900,2350]]:[[52,56,61,72]];
 for(const [rank,low,split,high] of splits){
  const site=sites[rank-1],button=site.button;
  for(const scale of [low,split,high,split,low]){
   camera={lon:site.lon,lat:site.lat,scale};
   paint();
   // The country sheet prints grouped cartouches on the map canvas.
   if(rank===52&&!pinAvailable(site)&&scale<2*base){
    if(!inkDots.some(d=>d.x===w/2&&d.y===h/2))throw Error('Lost Murakami House before group split');
    continue
   }
   if(!pinAvailable(site)||(button.firstChild===site.dot)!==(rank===52)||+button.style.opacity<.98)
    throw Error('Changed site symbol at group split '+site.name+' at '+scale);
   if(rank===1&&!(+button.children[1]?.style.opacity>=.98))
    throw Error('Lost cartouche at group split '+scale)
  }
 }
 camera=destination('nikko');
 paint();
 for(const s of sites.filter(s=>s.town==='Nikkō')){
  if(s.button.hidden||s.button.firstChild===s.dot)throw Error('Nikkō view lost '+s.name)
 }
 // Check that each district’s groups count only sites without visible marks.
 for(const name of ['kyoto','nara']){
  camera=destination(name);
  paint();
  const reachable=new Set(within.filter(pinAvailable));
  for(const [node,group] of groupPlan()){
   const button=node.button;
   if(!button||button.hidden||button.inert)continue;
   const extra=group.sites.filter(s=>inView(s)&&!pinAvailable(s));
   const hidden=extra.length-inkDots.filter(d=>d.button===button).length;
   if(!extra.length||button.textContent!==(hidden?'+'+hidden:''))throw Error('Wrong count in '+name);
   for(const site of extra)reachable.add(site)
  }
  for(const site of within.filter(inView)){
   if(!reachable.has(site))throw Error('No map target for '+site.name+' in '+name)
  }
 }
 // The bridge and Sōfuku-ji used to land at opposite edges of the
 // screen, leaving room for only a dot at the temple.
 const nagasaki=sites.filter(s=>s.town==='Nagasaki');
 camera=groupDestination({sites:nagasaki,split:0});
 paint();
 for(const s of nagasaki){
  if(!pinAvailable(s)||s.button.firstChild===s.dot)throw Error('Missing drawing for '+s.name)
 }
 camera=origin;
 paint();
 // Compare the actual ridge ink with the entire building and its
 // cartouche before the landscape under either stamp has been erased.
 function checkRidges(){
  const mask=surface(w,h),temple=sites[0];
  let hills=false;
  for(const scale of [5500,8500,11100,11500,12500,16000,25000]){
   camera={lon:temple.lon,lat:temple.lat,scale};
   paint();
   mask.clearRect(0,0,w,h);
   mask.save();drawRidges(scale,mask);mask.restore();
   const pixels=mask.getImageData(0,0,w,h).data;
   const frameBox=frame.getBoundingClientRect();
   hills ||= pixels.some(value=>value);
   for(const {s} of markers){
    const r=s.button.getBoundingClientRect();
    const left=Math.max(0,Math.floor(r.left-frameBox.left)-3);
    const top=Math.max(0,Math.floor(r.top-frameBox.top)-3);
    const right=Math.min(w,r.right-frameBox.left+3),bottom=Math.min(h,r.bottom-frameBox.top+3);
    for(let y=top;y<bottom;y++)for(let x=left;x<right;x++){
     if(pixels[(y*w+x)*4+3])throw Error('Ridge touching '+s.name+' at '+scale)
    }
   }
  }
  if(!hills)throw Error('Missing Kyoto relief');
  camera=origin
 }
 checkRidges();
 // Compare the finished brush marks against both edges of the inked
 // routes. A gap of two CSS pixels keeps even the pine tips clear.
 function checkPasses(){
  let hills=0,viewsChecked=0;
  const hits={roads:0,rivers:0};
  const pixels=()=>c.getImageData(0,0,canvas.width,canvas.height).data;
  function clear(){
   c.fillStyle='black';c.fillRect(0,0,w,h)
  }
  hill=(...args)=>{hills++;original(...args)};
  c.save();c.lineCap=c.lineJoin='round';
  for(const [lon,lat,width,height] of Object.values(views)){
   for(const factor of [.75,1,1.6,3,6]){
    const scale=Math.max(base,Math.min(maxScale,fitted(width,height)*factor));
    camera={lon,lat,scale};
    clear();
    c.save();drawRidges(scale,c);drawVillages(scale,c);c.restore();
    const relief=pixels();
    for(const [name,lines,breadth] of [['roads',roads,roadWidth(scale)*1.8],['rivers',rivers,riverWidth(scale)+1.2]]){
     clear();stroke(pathOf(lines,0),'white',breadth+4);
     const routes=pixels();
     for(let i=0;i<relief.length;i+=4)if(relief[i]>3&&routes[i]>3)hits[name]++
    }
    viewsChecked++
   }
  }
  c.restore();camera=origin;hill=original;
  if(!hills||hits.roads||hits.rivers)throw Error('Ridge and village clearance '+JSON.stringify({hits,hills}));
  return {viewsChecked,hills}
 }
 const passes=checkPasses();
 // A village may recur elsewhere on the sheet, but never beside its twin.
 const seen=Array.from({length:villageCount},()=>reservations(.2,maxScale));
 const variants=new Set();
 for(const {lon,lat,start,drawing} of terrain.settlements){
  const mark=box(lon,lat,70,52);
  if(seen[drawing].clearFrom(mark,start)>start)throw Error('Repeated village at '+lon+','+lat);
  seen[drawing].reserve(mark,start);
  variants.add(drawing)
 }
 if(variants.size!==villageCount)throw Error('Unused village drawing');
 if(new Set(plan.boats.map(b=>b.drawing)).size!==4)throw Error('Expected four different boats');
 // Capture the actual strokes handed to the pen before viewport clipping.
 // A staged data file alone cannot catch drawing the whole network at once.
 function checkNetworks(){
  // At the Kansai scale, hold back at least a quarter of the reaches
  // that would otherwise compete with the small cartouches. Keep the
  // national and close-up views on their original schedules.
  for(const k of [85,550,2400]){
   const expected=geography.riverStarts.filter(start=>start<k).length;
   const shown=drainage.reduce((n,[start,lines])=>n+(start<k?lines.length:0),0);
   if(k===550?shown>.75*expected:shown!==expected)throw Error('River detail at '+k)
  }
  const projectPath=pathOf;
  pathOf=lines=>lines;
  try{
   for(const [groups,lines,starts] of [[drainage,rivers,riverStarts],[highways,roads,geography.roadStarts]]){
    for(const k of [base,85,220,620,1900,maxScale]){
     const seen=new Map();
     for(const {path,alpha} of routePaths(groups,k))for(const line of path){
      if(seen.has(line))throw Error('Duplicate route at '+k);
      seen.set(line,alpha)
     }
     for(const [i,line] of lines.entries()){
      if((seen.get(line)??0)!==routeFade(k,starts[i]))throw Error('Wrong route order at '+k)
     }
    }
   }
  }finally{pathOf=projectPath}
 }
 checkNetworks();
 // Read actual button images and positions, including partially faded
 // cartouches. Compare their ink to the landscape layer beneath.
 function checkBuildings(){
  const {x:left,y:top}=frame.getBoundingClientRect();
  const mask=surface(canvas.width,canvas.height);
  mask.setTransform(c.getTransform());
  let impressions=0,overlap=0;
  for(const [lon,lat,width,height] of Object.values(views)){
   for(const factor of [1,1.5,3]){
    camera={lon,lat,scale:Math.min(maxScale,fitted(width,height)*factor)};
    paint();
    mask.clearRect(0,0,w,h);
    for(const {s} of markers){
     const r=s.button.firstChild.getBoundingClientRect();
     const [x,y]=project(s.lon,s.lat);
     if(Math.hypot(r.x-left+r.width/2-x,r.y-top+r.height/2-y)>.5)throw Error('Moved building '+s.name);
     // Measure even a faint oval while its neighbouring drawing is
     // still growing. Allow subpixel rounding of the CSS box.
     const oval=s.button.children[1];
     if(oval){
      const rect=oval.getBoundingClientRect(),scale=nameScale(camera.scale);
      const {cw,ch}=plan.pins.find(pin=>pin.s===s);
      if(Math.abs(rect.width-cw*scale)>.1||Math.abs(rect.height-ch*scale)>.1)
       throw Error('Cartouche changed size with building '+s.name)
     }
     for(const image of s.button.children){
      if(s.button.style.opacity*(image.style.opacity||1)<.15)continue;
      const rect=image.getBoundingClientRect();
      mask.drawImage(image,rect.x-left,rect.y-top,rect.width,rect.height);
      impressions++
     }
    }
    const marks=mask.getImageData(0,0,canvas.width,canvas.height).data;
    const lines=mapInk.getImageData(0,0,canvas.width,canvas.height).data;
    for(let i=3;i<marks.length;i+=4)if(marks[i]>16&&lines[i]>3)overlap++
   }
  }
  camera=origin;
  if(!impressions||overlap)throw Error('Buildings and cartouches '+JSON.stringify({impressions,overlap}));
  return impressions
 }
 const impressions=checkBuildings();
 // Pan the actual sheet, including the viewport buckets. An interior
 // feature should move exactly as far as the paper underneath it.
 let current;
 hill=(x,y,width,height,seed)=>current.set('hill '+seed,[x,y]);
 let checks=0,previous;
 for(let i=0;i<=16;i++){
  current=new Map();
  camera={...origin,lon:origin.lon+12*i/origin.scale/east};
  paint();
  for(const {s,X,Y} of markers)current.set('site '+s.num,[X,Y]);
  if(previous)for(const [id,[x,y]] of previous){
   if(!inside(x,y,-115))continue;
   const point=current.get(id);
   if(!point||Math.hypot(point[0]-x+12,point[1]-y)>.1)throw Error(id+' moved during pan');
   checks++
  }
  previous=current
 }
 hill=original;camera=origin;
 if(!checks)throw Error('No interior features during pan');
 // A building should grow steadily even as its cartouche arrives.
 // Test both screen size and size relative to the paper.
 for(const pin of plan.pins){
  if(inscription(maxScale/nameScale(maxScale),pin).caption<1)
   throw Error('Cartouche still fading at maximum zoom '+pin.s.name);
  let previous=0,ink=0,ground=Infinity;
  for(let k=base;k<maxScale;k*=1.025){
   const growth=nameScale(k);
   const {alpha,full,size,caption}=inscription(k/growth,pin);
   if(!alpha)continue;
   const width=growth*size;
   if(width<previous||alpha*full<ink||width/k>ground+1e-10)
    throw Error('Unsteady building '+pin.s.name+' at '+k);
   if(caption&&full<.8)throw Error('Cartouche led building '+pin.s.name);
   previous=width;ground=width/k;ink=alpha*full
  }
 }
 // Check every cartouche and a sample of terrain across the country
 // on unlimited paper. Exclude edge clipping and the fixed controls.
 const hills=terrain.relief.filter((_,i)=>i%100===0);
 const sweep=zoomSweep(maxScale/base,(zoom,mark)=>{
  const k=zoom*base,growth=nameScale(k),z=k/growth;
  // Strokes with the same start share a fade. Check every fade in
  // both networks, including exact reversal midway through a gesture.
  for(const [start] of drainage)mark('river '+start,routeFade(k,start));
  for(const [start] of highways)mark('road '+start,routeFade(k,start));
  for(const boat of plan.boats){
   mark('boat '+boat.drawing,boatInk(z,boat.start),0,0,boat.width*growth)
  }
  for(const pin of plan.pins){
   const {alpha,full,size,caption}=inscription(z,pin),id=pin.s.num;
   mark.symbol(id,'dot',alpha,0,0,2*dotRadius(k),1-full);
   const scale=growth*size;
   mark.symbol(id,'building',alpha,0,0,pin.bw*scale,full);
   mark('cartouche '+id,alpha*full*caption,0,0,pin.cw*growth,pin.ch*growth)
  }
  for(const [i,r] of hills.entries()){
   const size=ridgeScale(k,r.clearance),profile=profileOf(r);
   mark('hill '+i,ridgeInk(k,r),0,0,profile.size*size,profile.height*size)
  }
 });
 if(!sweep.blendSamples)throw Error('No changes of form during zoom');
 return {checks,intermediate,impressions,...passes,...sweep}
}

async()=>{
 const original=hill,origin=camera;
 // Exercise the actual animation, including a second step before the
 // first has finished. The same ground point must stay under the cursor.
 const shortcut=view;
 const x=w*.67,y=h*.34;
 const lon=origin.lon+(x-w/2)/(east*origin.scale),lat=origin.lat-(y-h/2)/origin.scale;
 let intermediate=0;
 const target=Math.min(maxScale,origin.scale*zoomStep**2);
 stepZoom(zoomStep,x,y);
 stepZoom(zoomStep,x,y);
 while(motion){
  await new Promise(requestAnimationFrame);
  const [u,v]=project(lon,lat);
  if(Math.hypot(x-u,y-v)>.1)throw Error('Zoom drifted from pointer');
  if(camera.scale>origin.scale&&camera.scale<target)intermediate++
 }
 if(Math.abs(camera.scale-target)>.001)throw Error('Lost zoom step');
 if(!reduceMotion.matches&&target>origin.scale&&!intermediate)throw Error('Zoom jumped');
 position(origin,shortcut);
 paint();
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
  const projectPath=pathOf;
  pathOf=lines=>lines;
  try{
   for(const [groups,lines,starts] of [[drainage,rivers,geography.riverStarts],[highways,roads,geography.roadStarts]]){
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
     const image=s.button.firstChild,r=image.getBoundingClientRect();
     // Check the painted centre of the building, not the centre of
     // the button, which includes the cartouche on one side.
     const pin=plan.pins.find(p=>p.s===s);
     const {offset,width}=dimensions(s,pin.size,pin.art);
     const shift=image===s.dot?0:pin.side*offset*r.width/width;
     const [x,y]=project(s.lon,s.lat);
     if(Math.hypot(r.x-left+r.width/2+shift-x,r.y-top+r.height/2-y)>.5)throw Error('Moved building '+s.name);
     if(+s.button.style.opacity<.15)continue;
     mask.drawImage(image,r.x-left,r.y-top,r.width,r.height);
     impressions++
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
   const {alpha,full,size}=inscription(z,pin),id=pin.s.num,b=pin.b;
   mark.symbol(id,'dot',alpha,0,0,22,1-full);
   const offset=dimensions(pin.s,pin.size,pin.art).offset;
   const scale=growth*size;
   mark.symbol(id,'cartouche',alpha,(b.dx+pin.side*offset)*scale,0,b.rx*2*scale,full)
  }
  const g=reliefScale(k);
  for(const [i,r] of hills.entries()){
   const size=ridgeScale(k,r.clearance);
   mark('hill '+i,reveal(k/g,r.start,.32),0,0,r.size*size,r.height*size)
  }
 });
 if(!sweep.blendSamples)throw Error('No changes of form during zoom');
 return {checks,intermediate,impressions,...passes,...sweep}
}

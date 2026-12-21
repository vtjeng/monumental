// Compare the ink and DOM pins with their planned anchors in each view.
// A repeatable drift can pass the round trip in zoomSweep.
async ()=>{
 const counts={labels:0,pins:0,details:0};
 const images=new Map(),labels=new Map();
 const drawImage=c.drawImage;
 const stamp=seaChart&&inkStamp,dots=seaChart&&stipple;
 const pins=seaChart?[...sheet.plan.pins,...sheet.javaPlan.pins]:markers;
 const offsets=pins.map(({s,dx,dy})=>({s,dx,dy}));
 const limit=clutterScales().at(-1);
 let view;
 // Remember the original plan even if a later draw mutates a label.
 const anchors=new Map();
 function anchor(item){
  if(!anchors.has(item)){
   const {x,y,lon,lat,dx,dy}=item;
   anchors.set(item,{x,y,lon,lat,dx,dy})
  }
  return anchors.get(item)
 }
 // Allow for floating-point rounding in the canvas transform.
 function check(kind,name,[x,y],[u,v],tolerance=.05){
  const error=Math.max(Math.abs(x-u),Math.abs(y-v));
  if(!Number.isFinite(error)||error>tolerance)
   throw Error(view+' '+name+' drifted by '+error.toFixed(2)+'px at '+x.toFixed(1)+','+y.toFixed(1));
  counts[kind]++
 }
 // Convert the point actually sent to the canvas, including rotation,
 // to CSS pixels relative to the top left of the map.
 function point(m,x,y){
  return [(m.a*x+m.c*y+m.e)/devicePixelRatio,(m.b*x+m.d*y+m.f)/devicePixelRatio]
 }
 function chartPoint(lon,lat,dx=0,dy=0){
  return [sheet.mx+(lon-sheet.x)*sheet.s+dx,sheet.my+(sheet.y-lat)*sheet.s+dy]
 }
 function platePoint(u,v,dx=0,dy=0){
  return [w/2+(u-cx)*scale*.93+dx*ratio,h/2+(cy-v)*scale+dy*ratio]
 }
 function checkPins(){
  const box=canvas.getBoundingClientRect();
  for(const {s,dx,dy} of offsets){
   if(s.button.hidden)continue;
   const r=s.button.getBoundingClientRect();
   const target=seaChart?chartPoint(s.lon,s.lat,dx,dy):platePoint(...conic(s.lon,s.lat),dx,dy);
   // The plate rounds pin translations to the nearest device pixel.
   check('pins','pin '+s.num,[r.left-box.left+r.width/2,r.top-box.top+r.height/2],target,.5/devicePixelRatio+.01)
  }
 }
 function checkPlate(){
  for(const item of words){
   const image=images.get(item.bitmap);
   if(!image)continue;
   // The plan stores the anchor in pixels on the opening sheet.
   const {x,y,dx,dy}=anchor(item);
   const u=centreLon()+(x-w/2)/(.93*base),v=principal-(y-h/2)/base;
   check('labels',item.str,image.centre,platePoint(u,v,dx,dy))
  }
  // Opposite corners catch both a displaced and a stretched relief layer.
  for(const p of [overview,detail,extension]){
   const image=images.get(p?.image);
   if(!image)continue;
   for(const sign of [-1,1]){
    const u=p.cx+sign*p.width/(2*.93*p.scale),v=p.cy-sign*p.height/(2*p.scale);
    check('details','relief',sign<0?image.start:image.end,platePoint(u,v))
   }
  }
 }
 function checkChart(){
  for(const [bitmap,item] of labels){
   const {lon,lat,dx,dy}=anchor(item);
   check('labels',item.word.label,images.get(bitmap).centre,chartPoint(lon,lat,dx,dy))
  }
 }
 function checkDots(ctx,marks,s){
  // At home the coast can be cached on a larger sheet with its own origin.
  if(ctx!==c)return dots(ctx,marks,s);
  const arc=c.arc,m=c.getTransform();
  let i=0;
  c.arc=function(x,y,...args){
   const mark=marks[i++];
   const target=chartPoint(mark.x,-mark.y,mark.dx,mark.dy);
   check('details','shore mark',point(m,x,y),target);
   arc.call(this,x,y,...args)
  };
  try{dots(ctx,marks,s)}finally{c.arc=arc}
 }
 async function sample(z,site,pan=0){
  view=z===1?'Opening view':'Monument '+site.num+' at '+z.toFixed(2)+'×'+(pan?' after pan':'');
  images.clear();labels.clear();
  await drawAt(z,{lon:site.lon+pan,lat:site.lat-pan/2},z!==1);
  checkPins();
  if(seaChart)checkChart();else checkPlate()
 }
 try{
  c.drawImage=function(bitmap,x,y,width,height){
   const m=c.getTransform();
   images.set(bitmap,{centre:point(m,x+width/2,y+height/2),start:point(m,x,y),end:point(m,x+width,y+height)});
   drawImage.apply(this,arguments)
  };
  if(seaChart){
   inkStamp=item=>{
    const bitmap=stamp(item);labels.set(bitmap,item);return bitmap
   };
   stipple=checkDots
  }
  await sample(1,sites[0]);
  const opening={...counts};
  for(const site of closeUps(sites))for(const power of [.125,.25,.5,.75,1]){
   const z=limit**power;
   await sample(z,site);
   // A small diagonal pan keeps the landmark in view on a phone.
   await sample(z,site,37/(seaChart?sheet.s:scale))
  }
  for(const kind in counts){
   if(kind==='details'&&seaChart&&!paths[1].some(path=>path.marks?.length))continue;
   if(counts[kind]===opening[kind])throw Error('No '+kind+' measured in close-ups')
  }
  return counts
 }finally{
  c.drawImage=drawImage;
  if(seaChart){inkStamp=stamp;stipple=dots}
  await drawAt(1,sites[0])
 }
}

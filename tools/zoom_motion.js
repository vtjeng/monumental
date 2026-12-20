// Run on a disposable page. Keep the production layout and drawing decisions
// but give the pen unlimited paper. Edges and controls may legitimately hide
// ink. Capture the draw calls instead of rasterising thousands of offscreen
// features. The adapters depend on the drawing engines, never the volume.
()=>{
 const noop=()=>{};
 let mark;
 const pins=new Set(),labels=new Set(),lines=new Set();
 // Each planned label owns a single range. Catch a second range even
 // when the entire gap would fit between two sampled scales.
 const planned=new Set();
 function labelId(name,x,y){
  const id=name+' at '+x+','+y;
  if(planned.has(id))throw Error(id+' planned twice');
  planned.add(id);
  return id
 }
 function pin(s,x,y,opacity){
  pins.add(s);
  mark('pin '+s.num,opacity,x,y)
 }
 function label(id,x,y){
  labels.add(id);
  mark(id,c.globalAlpha,x,y)
 }
 function line(id,alpha){
  lines.add(id);
  mark(id,alpha)
 }
 function chart(){
  sheet.layout.extend(chartLimit);
  const p={...sheet,x:0,y:0,mx:0,my:0,left:-Infinity,right:Infinity,top:-Infinity,bottom:Infinity};
  const names=new Map(p.names.map(n=>[n,labelId(n.word.label,n.lon,n.lat)]));
  inscribe=(word,x,y,color,halo,item)=>label(names.get(item),x,y);
  profile=(x,y)=>{
   // Match the four decimal places of the survey despite round-off.
   mark('summit '+(x/p.s).toFixed(4)+','+(-y/p.s).toFixed(4),c.globalAlpha,x,y)
  };
  // Track each original path through changes of resolution. A road's two
  // strokes and a border's accent are impressions of the same line.
  const ids=new Map(),ink=new Map();
  paths.forEach((group,i)=>group.forEach((path,j)=>ids.set(path,'path '+i+'/'+j)));
  atScale=path=>({p:ids.get(path)});
  strokeLayers=layWash=stipple=noop;
  const pen={save:noop,restore:noop,translate:noop,scale:noop,fill:noop,
             stroke(id){ink.set(id,this.globalAlpha)}};
  return zoomSweep(chartLimit/p.base,(z,emit)=>{
   mark=emit;
   p.z=z;p.s=z*p.base;p.fixed=[];markers=[];
   placePins(p);
   for(const {s,X,Y} of markers)pin(s,X,Y,Number(s.button.style.opacity));
   p.fixed=[]; // Discard the shortcut button's exclusion rectangle.
   paintWords(p);paintRelief(p);
   ink.clear();paintLand(p,pen);
   ink.forEach((alpha,id)=>line(id,alpha))
  })
 }
 function plate(){
  // Centre the opening plan on a sheet large enough for every anchor at
  // maximum zoom. A zero-size bitmap reports the centre of the lettering.
  w=h=2000000;tx=ty=w/2;
  mapBlocks=()=>[];
  for(const item of words){
   item.bitmap=labelId(item.str,item.x,item.y);
   item.W0=item.H0=0
  }
  c.fill=c.arc=c.beginPath=c.moveTo=c.lineTo=c.closePath=noop;
  c.resetTransform();
  c.drawImage=(id,x,y)=>{
   if(!x&&!y){const m=c.getTransform();x=m.e;y=m.f}
   label(id,x,y)
  };
  const layers=new Map(penPaths().map((layer,i)=>[layer,(layer.network||'line')+' '+i]));
  ruleLines=(data,W,H,ox,oy,sx,sy,px,layer,path,tier,alpha)=>line(layers.get(layer),alpha/255);
  const roads=new Map();
  c.stroke=path=>{
   if(!path)return;
   if(!roads.has(path))roads.set(path,'road '+roads.size);
   line(roads.get(path),c.globalAlpha)
  };
  return zoomSweep(24,(z,emit)=>{
   mark=emit;
   level=layoutZoom=z;scale=base*z;ratio=inkRatio(z);
   movePins();
   for(const {s,X,Y} of markers)if(!s.button.hidden)pin(s,X,Y,1);
   printNames();drawRoads();
   // One pixel spans the entire sheet. ruleLines records the pen before
   // rasterisation, so no full-size backing store is needed.
   rasterInk(1,1,1/w,tx,ty,scale,z)
  })
 }
 if(typeof paintWords!=='function'&&typeof printNames!=='function')
  throw Error('Unrecognised renderer. Connect its draw calls to zoomSweep.');
 const result=typeof paintWords==='function'?chart():plate();
 if(!labels.size||!lines.size||pins.size!==sites.length)
  throw Error('Incomplete zoom sweep: '+[labels.size,lines.size,pins.size]);
 return {...result,labels:labels.size,lines:lines.size,pins:pins.size}
}

// Run on a disposable page. Keep the production layout and drawing decisions
// but give the pen unlimited paper. Edges and controls may legitimately hide
// ink. Capture the draw calls instead of rasterising thousands of offscreen
// features. The adapters depend on the drawing engines, never the volume.
maxGapEm=>{
 const noop=()=>{};
 let mark,closest;
 const towns=new Map();
 const pins=new Set(),labels=new Set(),lines=new Set(),symbols=new Set();
 // Each planned label owns a single range. Catch a second range even
 // when the entire gap would fit between two sampled scales.
 const names=new Map(),planned=new Set();
 function plan(item,name,x,y){
  const id=name+' at '+x+','+y;
  if(planned.has(id))throw Error(id+' planned twice');
  planned.add(id);names.set(item,id)
 }
 function pin(s,x,y,opacity,size){
  pins.add(s);
  mark('pin '+s.num,opacity,x,y,size)
 }
 function line(id,alpha,width){
  lines.add(id);
  mark(id,alpha,0,0,width)
 }
 // Both engines draw the symbol and the lettering from the same plan.
 // Subtract the projected site to measure only motion relative to it.
 function lettering(anchorX,anchorY,bounds){
  let symbol;
  drawSymbol=(ctx,item,x,y,size,paint,weight=1)=>{
   if(closest&&weight&&ctx.globalAlpha>=.5)symbol={item,x,y,r:size};
   mark.symbol(names.get(item),paint.name,ctx.globalAlpha,x-anchorX(item),y-anchorY(item),size,weight)
  };
  c.drawImage=(item,x,y,width,height)=>{
   const id=names.get(item);
   // With margins and controls removed, globalAlpha measures the fade.
   // Lighter lettering gets its colour in the bitmap itself.
   if(closest&&Math.round(c.globalAlpha*255)<255)
    throw Error(id+' still fading at maximum zoom ('+c.globalAlpha+')');
   if(item.dot&&!item.peak){
    if(!mark.hasSymbol(id))throw Error('Missing settlement symbol for '+id);
    symbols.add(item)
   }
   labels.add(id);
   x+=width/2;y+=height/2;
   // Both renderers draw the dot immediately before its name. Ignore
   // transparent bitmap margins and measure in the same units as the dot.
   if(closest&&symbol?.item===item&&!item.feature&&!item.peak){
    towns.set(item,{...symbol,name:id,cx:x,cy:y,leader:item.leader,...bounds(item)});
    symbol=null
   }
   if(item.angle){const m=c.getTransform();x+=m.e;y+=m.f}
   mark(id,c.globalAlpha,x-anchorX(item),y-anchorY(item),width,height)
  }
 }
 function chart(){
  sheet.layout.extend(chartLimit);
  const p={...sheet,x:0,y:0,mx:0,my:0,left:-Infinity,right:Infinity,top:-Infinity,bottom:Infinity};
  lettering(item=>item.lon*p.s,item=>-item.lat*p.s,
            ({word})=>({hw:word.width,hh:word.height,em:parseFloat(word.font)}));
  // Stand in for the cached lettering without allocating its canvas.
  inkStamp=item=>item;
  for(const item of p.names){
   plan(item,item.word.label,item.lon,item.lat);
   item.width=6*Math.ceil(item.word.a+2);item.height=6*Math.ceil(item.word.b+2)
  }
  profile=(x,y,half,height)=>{
   // Match the four decimal places of the survey despite round-off.
   mark('summit '+(x/p.s).toFixed(4)+','+(-y/p.s).toFixed(4),c.globalAlpha,0,0,2*half,height)
  };
  // Track each original path through changes of resolution. A road's two
  // strokes and a border's accent are impressions of the same line.
  const ids=new Map(),ink=new Set();
  paths.forEach((group,i)=>group.forEach((path,j)=>ids.set(path,{id:'path '+i+'/'+j})));
  atScale=path=>({p:ids.get(path)});
  strokeLayers=layWash=stipple=noop;
  const pen={save:noop,restore:noop,translate:noop,scale:noop,fill:noop,
             stroke(path){path.alpha=this.globalAlpha;path.width=this.lineWidth*p.s;ink.add(path)}};
  return zoomSweep(chartLimit/p.base,(z,emit)=>{
   mark=emit;
   closest=z===chartLimit/p.base;
   p.z=z;p.s=z*p.base;p.fixed=[];markers=[];
   placePins(p);
   for(const {s,X,Y} of markers)pin(s,X-s.lon*p.s,Y+s.lat*p.s,Number(s.button.style.opacity),pinSize);
   p.fixed=[]; // Discard the shortcut button's exclusion rectangle.
   paintWords(p);paintRelief(p);
   ink.clear();paintLand(p,pen);
   for(const {id,alpha,width} of ink)line(id,alpha,width)
  })
 }
 function plate(){
  // Centre the opening plan on a sheet large enough for every anchor at
  // maximum zoom. Use the planned bounds for words not yet printed.
  w=h=2000000;tx=ty=w/2;
  mapBlocks=()=>[];
  for(const item of words){
   plan(item,item.str,item.x,item.y);
   item.bitmap=item;
   item.W0??=item.W||item.fs;item.H0??=item.fs
  }
  c.fill=c.arc=c.beginPath=c.moveTo=c.lineTo=c.closePath=noop;
  c.resetTransform();
  lettering(item=>item.x*level+tx,item=>item.y*level+ty,
            ({W,H,fs})=>({hw:W*ratio/2,hh:(H||fs)*ratio/2,em:fs*ratio}));
  const layers=new Map(penPaths().map((layer,i)=>[layer,(layer.network||'line')+' '+i]));
  ruleLines=(data,W,H,ox,oy,sx,sy,px,layer,path,tier,alpha)=>line(layers.get(layer),alpha/255,layer.width);
  const roads=new Map();
  c.stroke=path=>{
   if(!path)return;
   if(!roads.has(path))roads.set(path,'road '+roads.size);
   line(roads.get(path),c.globalAlpha,c.lineWidth*scale)
  };
  return zoomSweep(plateLimit,(z,emit)=>{
   mark=emit;
   closest=z===plateLimit;
   level=layoutZoom=z;scale=base*z;ratio=inkRatio(z);
   movePins();
   for(const {s,x,y,X,Y} of markers)if(!s.button.hidden)pin(s,X-x,Y-y,1,pinBase*ratio);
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
 return {...result,spacing:checkSettlementLabels([...towns.values()],maxGapEm??undefined),labels:labels.size,lines:lines.size,pins:pins.size,symbols:symbols.size}
}

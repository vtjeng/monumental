// Measure the symbols actually drawn after layout and fading. The two
// rendering engines share the same sample locations and review rules.
async (areas=[])=>{
 const districts=sampleDistricts(seaChart?detailTowns:localTowns,sites);
 const locations=[...closeUps(sites),...districts,...areas];
 const scales=detailScales(w,seaChart?sheet.base:base,clutterScales().at(-1));
 const views=[];
 const mask=document.createElement('canvas');
 mask.width=w;mask.height=h;
 const g=mask.getContext('2d',{willReadFrequently:true});
 const symbol=drawSymbol,peak=seaChart&&profile,drawImage=c.drawImage;
 const points=new Map(),images=new Set();
 const summits=seaChart?[]:words.filter(item=>item.peak);
 drawSymbol=(ctx,item,x,y,r,paint,weight=1)=>{
  // Two forms of a symbol mid-transition still describe one place.
  if(ctx.globalAlpha>=.5&&weight)points.set(item,{x,y,kind:item.feature||'town'});
  symbol(ctx,item,x,y,r,paint,weight)
 };
 if(seaChart)profile=(x,y,...args)=>{
  if(c.globalAlpha>=.5)points.set(x+','+y,{x,y,kind:'mountain'});
  peak(x,y,...args)
 };
 // On the plate, the summit triangle and its name are printed together.
 else c.drawImage=(image,...args)=>{
  if(c.globalAlpha>=.5)images.add(image);
  drawImage.call(c,image,...args)
 };

 // Replay one landscape layer at a time. Ignore fragments with less ink
 // than a one-pixel line across a tenth of the short side of the frame.
 function landscape(margin,blocks){
  const layers=[];
  function ink(kind,paint){
   g.clearRect(0,0,w,h);
   g.save();paint();g.restore();
   for(const b of blocks)g.clearRect(b.left,b.top,b.right-b.left,b.bottom-b.top);
   const pixels=g.getImageData(margin,margin,w-2*margin,h-2*margin).data;
   let sum=0;
   for(let i=3;i<pixels.length;i+=4)sum+=pixels[i];
   if(sum/255>=Math.min(w,h)*.1)layers.push(kind)
  }
  if(seaChart){
   const groups=paths.slice();
   try{
    // The national outline includes land borders. The water polygons
    // include both lakes and the banks of broad river channels.
    for(const [kind,ids] of [['river',[2,4]],['land-outline',[1]],['inland-water',[6]]]){
     groups.forEach((group,i)=>paths[i]=ids.includes(i)?group:[]);
     ink(kind,()=>paintLand(sheet,g))
    }
   }finally{groups.forEach((group,i)=>paths[i]=group)}
  }else{
   const [left,top]=screen(0,0);
   function projectPen(){
    g.translate(left,top);g.scale(scale*.00093,-scale*.001);g.lineWidth=1000/scale
   }
   ink('coast',()=>{projectPen();g.stroke(land)});
   ink('lake',()=>{projectPen();g.fill(lakes,'evenodd')});
   ink('mountain',()=>{projectPen();reliefInk(g,cx,cy,scale,w,h)});
   const all=strokes??penPaths();
   try{
    strokes=all.filter(l=>l.network==='river');
    strokes.pathsAt=all.pathsAt;
    ink('river',()=>g.drawImage(rasterInk(w,h,1,left,top,scale,level),0,0))
   }finally{strokes=all}
  }
  return layers
 }
 try{
  for(const focus of locations)for(const [span,z] of scales){
   points.clear();images.clear();
   await drawAt(z,focus,true);
   for(const item of summits)if(images.has(item.bitmap))
    points.set(item,{x:item.x*layoutZoom+tx,y:item.y*layoutZoom+ty,kind:'mountain'});
   const {margin,blocks}=clutterArea(g);
   let towns=0;
   const symbols=[];
   for(const {kind,x,y} of points.values()){
    if(x<margin||x>=w-margin||y<margin||y>=h-margin)continue;
    if(blocks.some(b=>x>=b.left&&x<=b.right&&y>=b.top&&y<=b.bottom))continue;
    if(kind==='town')towns++;
    else symbols.push(kind)
   }
   const {name,lon,lat}=focus;
   views.push({name,lon,lat,span,zoom:z,...variety(towns,w,landscape(margin,blocks),symbols)})
  }
  if(!views.length)throw Error('No close-ups sampled');
  return views
 }finally{
  drawSymbol=symbol;
  if(seaChart)profile=peak;else c.drawImage=drawImage;
  await drawAt(1,sites[0])
 }
}

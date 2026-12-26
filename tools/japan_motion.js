()=>{
 // Pan the actual sheet, including the viewport buckets. An interior
 // feature should move exactly as far as the paper underneath it.
 const original=hill,origin=camera;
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
  for(const pin of plan.pins){
   const {alpha,full}=inscription(z,pin),id=pin.s.num,b=pin.b;
   mark.symbol(id,'dot',alpha,0,0,22,1-full);
   mark.symbol(id,'cartouche',alpha,0,0,b.rx*2*growth,full);
   mark('leader '+id,alpha*full,b.dx*growth,b.dy*growth)
  }
  const g=reliefScale(k);
  for(const [i,r] of hills.entries())mark('hill '+i,reveal(k/g,r.start,.32),0,0,r.size*g,r.height*g)
 });
 if(!sweep.blendSamples)throw Error('No changes of form during zoom');
 return {checks,...sweep}
}

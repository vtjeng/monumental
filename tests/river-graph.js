// Index the drawing in horizontal strips. This keeps both a point-in-polygon
// ray and an endpoint-to-segment distance query local to one strip.
function index(lines,tolerance,polygons=true){
 // Strips 1/40 degree high limit the search even on long rivers.
 const strips=new Map(),row=y=>Math.floor(y*40);
 for(const line of lines){
  const q=line.points;
  for(let i=2;i<q.length;i+=2){
   const a=q[i-2],b=q[i-1],u=q[i],v=q[i+1];
   const edge={a,b,u,v,line};
   for(let j=row(Math.min(b,v)-tolerance);j<=row(Math.max(b,v)+tolerance);j++){
    if(!strips.has(j))strips.set(j,[]);
    strips.get(j).push(edge)
   }
  }
 }
 return (x,y)=>{
  const touching=new Set(),inside=new Set();
  for(const {a,b,u,v,line} of strips.get(row(y))||[]){
   if(polygons&&(b>y)!==(v>y)&&x<a+(y-b)*(u-a)/(v-b)){
    if(!inside.delete(line))inside.add(line)
   }
   if(x<Math.min(a,u)-tolerance||x>Math.max(a,u)+tolerance)continue;
   const dx=u-a,dy=v-b;
   const t=Math.max(0,Math.min(1,((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy||1)));
   if(Math.hypot(x-a-t*dx,y-b-t*dy)<=tolerance)touching.add(line)
  }
  return {touching,inside}
 }
}

// Only endpoints can join a reach to another line. Never connect two
// interiors at a crossing or infer flow direction from digitisation order.
function checkOutlets({rivers,lakes,shores,tolerance}){
 if(!Number.isFinite(tolerance)||tolerance<=0)throw Error('Missing outlet tolerance');
 if(!rivers.length)throw Error('No river strokes to check');
 if(!shores.length)throw Error('No land outlines to check');
 const land=index(shores.map(points=>({points})),tolerance);
 const water=index(lakes,tolerance),channels=index(rivers,tolerance,false);
 function sea(x,y){
  const {inside,touching}=land(x,y);
  if(inside.size%2===0)return true;
  // Adjacent country polygons share an inland border. Check that
  // water actually lies on the other side before accepting a mouth.
  if(touching.size)for(let i=0;i<8;i++){
   const angle=i*Math.PI/4;
   if(land(x+tolerance*Math.cos(angle),y+tolerance*Math.sin(angle)).inside.size%2===0)return true
  }
  return false
 }
 const links=new Map(rivers.map(r=>[r,new Set()]));
 const outlet=new Map();
 for(const r of rivers){
  const q=r.points;
  if(!Number.isFinite(r.start)||q.length<4)throw Error('Invalid river stroke');
  let start=Infinity;
  for(const i of [0,q.length-2]){
   const x=q[i],y=q[i+1];
   if(sea(x,y))start=0;
   const {touching,inside}=water(x,y);
   for(const body of [...touching,...inside])start=Math.min(start,body.start);
   for(const next of channels(x,y).touching){
    links.get(r).add(next);
    links.get(next).add(r)
   }
  }
  outlet.set(r,start)
 }
 function component(seed,at){
  const group=new Set([seed]);
  for(const r of group)for(const next of links.get(r))if(next.start<=at)group.add(next);
  return [...group]
 }
 // Visibility only grows. A new disconnection can therefore arise only
 // when a stroke first appears. Test simultaneous arrivals together.
 const seen=new Set(),issues=[];
 for(const r of rivers){
  if(seen.has(r))continue;
  const group=component(r,Infinity);
  for(const part of group)seen.add(part);
  if(!group.some(part=>Number.isFinite(outlet.get(part)))){
   issues.push({kind:'isolated',group});
   continue
  }
  const checked=new Set();
  for(const part of group){
   if(checked.has(part))continue;
   const at=part.start,visible=component(part,at);
   for(const line of visible)if(line.start===at)checked.add(line);
   if(!visible.some(line=>outlet.get(line)<=at))issues.push({kind:'early',at,group:visible})
  }
 }
 return issues
}
module.exports={checkOutlets,index};

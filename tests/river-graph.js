const {index}=require('./map-paths.js');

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
  if(!touching.size)return false;
  const open=angle=>land(x+tolerance*Math.cos(angle),y+tolerance*Math.sin(angle)).inside.size%2===0;
  for(let i=0;i<8;i++)if(open(i*Math.PI/4))return true;
  // At a shared vertex the entire inlet can lie between those samples.
  // Probe between its banks and still check all neighbouring polygons.
  for(const {points:q} of touching){
   const closed=q[0]===q.at(-2)&&q[1]===q.at(-1);
   for(let i=closed?0:2;i<q.length-2;i+=2){
    if(q[i]!==x||q[i+1]!==y)continue;
    const prev=i?i-2:q.length-4;
    const a=Math.atan2(q[prev+1]-y,q[prev]-x),b=Math.atan2(q[i+3]-y,q[i+2]-x);
    const middle=(a+b)/2;
    if(open(middle)||open(middle+Math.PI))return true
   }
  }
  return false
 }
 const links=new Map(rivers.map(r=>[r,new Set()]));
 const outlet=new Map();
 for(const r of rivers){
  const q=r.points;
  if(!Number.isFinite(r.start)||q.length<4||!q.every(Number.isFinite))throw Error('Invalid river stroke');
  let start=Infinity;
  for(const i of [0,q.length-2]){
   const x=q[i],y=q[i+1];
   if(sea(x,y))start=0;
   const {touching,inside}=water(x,y);
   for(const body of touching)start=Math.min(start,body.start);
   if(inside.size%2)for(const body of inside)start=Math.min(start,body.start);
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
module.exports={checkOutlets};

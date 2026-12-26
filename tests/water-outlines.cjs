// Inspect each finished water outline on its own. Distinct rings can
// share a bank, enclose islands or overlap at a river mouth.
const assert=require('node:assert/strict');
const {drawing}=require('./map-paths.js');

function straddles({x,y,u,v},other){
 const side=(a,b)=>(u-x)*(b-y)-(v-y)*(a-x);
 return side(other.x,other.y)*side(other.u,other.v)<0
}

function crossing(points){
 const edges=[];
 for(let i=2;i<points.length;i+=2){
  const x=points[i-2],y=points[i-1],u=points[i],v=points[i+1];
  edges.push({x,y,u,v,left:Math.min(x,u),right:Math.max(x,u)})
 }
 edges.sort((a,b)=>a.left-b.left);
 // Only compare segments that overlap horizontally. A shared tip
 // or a tangency alone is insufficient evidence of a crossing.
 for(let i=0;i<edges.length;i++){
  const a=edges[i];
  for(let j=i+1;j<edges.length&&edges[j].left<=a.right;j++){
   const b=edges[j];
   if(straddles(a,b)&&straddles(b,a))return a
  }
 }
}

assert(crossing([0,0, 4,4, 0,4, 4,0, 0,0]));
assert(crossing([0,0, 4,0, 2,-1, 2,1, 0,0]));
assert(!crossing([0,0, 4,0, 4,4, 2,0, 0,4, 0,0]));
assert(!crossing([0,0, 4,0, 4,4, 2,.001, 0,4, 0,0]));

for(const [volume,config] of Object.entries(require('../tools/volumes.json'))){
 const {lakes,lonlat}=drawing(volume,config);
 for(const {points} of lakes){
  const edge=crossing(points);
  if(edge)assert.fail(volume+' water outline crosses itself near '+lonlat(edge.x,edge.y).join(', '))
 }
 console.log(volume+' checked '+lakes.length+' water outlines for self-crossings')
}

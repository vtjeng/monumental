// Inspect each finished outline on its own. Distinct rings can
// share a bank, enclose islands or overlap at a river mouth.
const assert=require('node:assert/strict');
const {drawing,outlines}=require('./map-paths.js');

function straddles({x,y,u,v},other){
 const side=(a,b)=>(u-x)*(b-y)-(v-y)*(a-x);
 return side(other.x,other.y)*side(other.u,other.v)<0
}

function defect(points,stroke=false){
 const edges=[];
 let area=0;
 for(let i=2;i<points.length;i+=2){
  const x=points[i-2],y=points[i-1],u=points[i],v=points[i+1];
  if(x===u&&y===v)continue;
  area+=(x-points[0])*(v-points[1])-(y-points[1])*(u-points[0]);
  edges.push({x,y,u,v,left:Math.min(x,u),right:Math.max(x,u)})
 }
 edges.sort((a,b)=>a.left-b.left);
 // Only compare segments that overlap horizontally. A shared tip
 // or a tangency alone is insufficient evidence of a crossing.
 for(let i=0;i<edges.length;i++){
  const a=edges[i];
  for(let j=i+1;j<edges.length&&edges[j].left<=a.right;j++){
   const b=edges[j];
   if(!stroke&&a.x===b.u&&a.y===b.v&&a.u===b.x&&a.v===b.y)return {...a,reason:'retraces an edge'};
   if(straddles(a,b)&&straddles(b,a))return {...a,reason:'crosses itself'}
  }
 }
 if(!stroke&&!area)return {x:points[0],y:points[1],reason:'encloses no area'}
}

assert.equal(defect([0,0, 4,4, 0,4, 4,0, 0,0]).reason,'crosses itself');
assert.equal(defect([0,0, 0,0]).reason,'encloses no area');
assert.equal(defect([0,0, 4,0, 3,1, 4,0, 4,4, 0,0]).reason,'retraces an edge');
assert(defect([0,0, 4,0, 2,-1, 2,1, 0,0]));
assert(!defect([0,0, 4,0, 4,4, 2,0, 0,4, 0,0]));
assert(!defect([0,0, 4,0, 4,4, 2,.001, 0,4, 0,0]));

for(const [volume,config] of Object.entries(require('../tools/volumes.json'))){
 const {lakes,shores,home,boundaries,simplifications,lonlat}=drawing(volume,config);
 const layers={water:lakes,land:outlines(shores),territory:outlines(home)};
 for(const [name,rings] of Object.entries(boundaries?.()||{}))
  layers[name]=rings.map(points=>({points}));
 let checked=0;
 for(const [name,rings] of Object.entries(layers)){
  for(const {points} of rings){
   const issue=defect(points);
   if(issue)assert.fail(volume+' '+name+' outline '+issue.reason+' near '+lonlat(issue.x,issue.y).join(', '));
   checked++
  }
 }
 // A small island may collapse at overview scale. Its ink should never cross itself.
 for(const {name,tier,points} of simplifications?.()||[]){
  const issue=defect(points,true);
  if(issue)assert.fail(volume+' '+name+' tier '+tier+' crosses near '+lonlat(issue.x,issue.y).join(', '))
 }
 console.log(volume+' checked '+checked+' outlines for crossings, retraced edges and empty fills')
}

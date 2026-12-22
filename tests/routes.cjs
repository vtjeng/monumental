const assert=require('node:assert/strict');
const {checkRoutes}=require('./route-graph.js');
const line=(start,...points)=>({start,points});
const check=(...lines)=>checkRoutes(lines,.001);
const west=line(1,0,0,1,0),east=line(1,2,0,3,0);
// True termini, a spur and a loop are all legitimate. A side road that
// joins later does not mean the main road is broken.
assert.deepEqual(check(west,east,line(2,.5,0,.5,2)),[]);
assert.deepEqual(check(line(1,0,0,1,1,2,0,0,0)),[]);
assert.deepEqual(check(west,line(1,1,0,2,0),east),[]);
assert.deepEqual(check(west,line(1,1.0005,0,2,0)),[]);
// The short segment joining two visible ends must not disappear into
// a lower tier. Changing path direction or chunking cannot mask the gap.
const missing=check(west,east,line(2,2,0,1,0));
assert.equal(missing.length,1);
assert.equal(missing[0].kind,'late');
assert.deepEqual(check(west,east,line(2,1.5,0,1,0),line(2,1.5,0,2,0)),missing);
assert.deepEqual(check(west,east,line(1,1.5,-1,1.5,1)),[]);
assert.equal(check(west,line(1,1.006,-1,1.006,1))[0].kind,'near');
assert.deepEqual(check(west,line(1,1,-1,1,1)),[]);
assert.equal(check(west,line(1,.994,-1,.994,1))[0].kind,'past');
assert.equal(check(west,line(1,1.009,0,2,0)).length,1);
assert.throws(()=>check(),/No routes/);
console.log('Route termini, crossings, nearby lines and delayed links passed');

const {drawing,index,checkGaps,checkNetworks,needsReview}=require('./map-paths.js');
assert(needsReview('route','sample roads near 1,1 1,1.001'));
assert(needsReview('route','sample railways past 1,1 1,1.001'));
assert(!needsReview('route','sample roads late 1 2 1,1 1,2'));
assert(!needsReview('river','sample isolated 1,1 1,2'));
// Test whatever the map draws, including modes beyond those expected.
// An empty layer only signals a loss if the volume promises to show it.
const network={routes:{roads:[],ferries:[west]},rivers:[]};
assert.deepEqual(checkNetworks(network,[]).routes,{ferries:[west]});
assert.throws(()=>checkNetworks(network,['roads']),/roads/);
assert.throws(()=>checkNetworks(network,['rivers']),/rivers/);
assert.throws(()=>checkNetworks(network,['railways']),/railways/);
assert.deepEqual(checkNetworks({routes:{},rivers:[]},[]).routes,{});
const current=[],report=['volume,mode,region,issue,reveal_units,visible_from,connected_from,longitude1,latitude1,longitude2,latitude2'];

// A whole missing road can leave no nearby ends to compare. Follow
// surveyed junctions through the actual drawing at the first road tier.
// Only a shared endpoint connects strokes, never an apparent crossing.
function checkCorridor(map,name,stops,bounds){
 const roads=map.routes.roads,first=Math.min(...roads.map(l=>l.start));
 const [west,south,east,north]=bounds;
 function local(x,y){
  const [lon,lat]=map.lonlat(x,y);
  return lon>=west&&lon<=east&&lat>=south&&lat<=north
 }
 const links=new Map();
 for(const {points:p,start} of roads){
  if(start!==first||!local(p[0],p[1])||!local(p.at(-2),p.at(-1)))continue;
  const a=p.slice(0,2).join(','),b=p.slice(-2).join(',');
  if(!links.has(a))links.set(a,[]);
  if(!links.has(b))links.set(b,[]);
  links.get(a).push(b);
  links.get(b).push(a)
 }
 const nodes=stops.map(p=>map.project(...p).join(','));
 const seen=new Set([nodes[0]]);
 for(const node of seen)for(const next of links.get(node)||[])seen.add(next);
 for(const [i,node] of nodes.entries())
  assert(links.has(node)&&seen.has(node),name+' disconnected at '+stops[i])
}
for(const [volume,config] of Object.entries(require('../tools/volumes.json'))){
 const map=drawing(volume,config),home=index(map.home.map(points=>({points})),0);
 // BIG 611, Bina Marga 06505, 0604311, 06043 and 06042, then the short
 // city streets into Solok and the bypass to the Sawahlunto road. A
 // journey around Lake Singkarak to the north cannot substitute for it.
 if(volume==='indonesia')checkCorridor(map,'Padang–Lubuk Selasih–Solok',[
  [100.36299,-.94830],[100.37786,-.94555],[100.40314,-.95702],[100.54222,-.94646],
  [100.59731,-.96705],[100.65276,-.80652],[100.65339,-.79284],
  [100.66759,-.78827],[100.75213,-.74019]
 ],[100.3,-1.04,100.8,-.70]);
 const point=xy=>map.lonlat(...xy).map(v=>+v.toFixed(5)).join(',');
 for(const [mode,lines] of Object.entries(map.routes)){
  const counts={home:{near:0,past:0,late:0},surroundings:{near:0,past:0,late:0}};
  for(const {kind,a,b,at,until} of checkRoutes(lines,map.tolerance)){
   const region=[a,b].some(p=>home(...p).inside.size%2)?'home':'surroundings';
   counts[region][kind]++;
   const points=[point(a),point(b)];
   if(kind==='late')points.sort();
   current.push([volume,mode,kind,at,until,...points].filter(v=>v!==undefined).join(' '));
   report.push([volume,mode,region,kind,map.units,at,until,...points].join(','))
  }
  console.log(volume,mode,lines.length,'strokes checked',counts)
 }
}
checkGaps('route','test-results/route-gaps.csv',current,report);

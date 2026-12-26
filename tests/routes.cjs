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
// The foot of a short spur is already a junction. It can be closer
// than an unrelated line across the gap beyond the free end.
const trunk=line(1,-1,0,0,0,1,0),spur=line(1,0,0,0,.003);
const beyond=line(1,-1,.011,1,.011);
for(const branch of [spur,line(1,0,.003,0,0)]){
 assert.deepEqual(check(trunk,branch),[]);
 const [gap]=check(trunk,branch,beyond);
 assert.deepEqual(gap,{kind:'near',a:[0,.003],b:[0,.011]})
}
assert.deepEqual(check(trunk,line(1,0,0,0,.0015),line(1,0,.0015,0,.003)),[]);
// Returning near a different part of the same road still merits review.
assert.equal(check(spur,line(1,0,0,1,0,1,.005,-1,.005))[0].kind,'near');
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

// A whole missing road can leave no loose ends. Follow a route chosen
// from an independent survey, including its approaches, at the first
// scale for this mode. A distant detour cannot stand in for the pass.
function checkCorridor(map,{mode,name,stops,bounds}){
 const lines=map.routes[mode];
 assert(lines?.length&&stops.length>=2,'Missing route or stops for '+name);
 const first=Math.min(...lines.map(l=>l.start));
 const [west,south,east,north]=bounds;
 function local({points:p,start}){
  if(start!==first)return false;
  for(let i=0;i<p.length;i+=2){
   const [lon,lat]=map.lonlat(p[i],p[i+1]);
   if(lon<west||lon>east||lat<south||lat>north)return false
  }
  return true
 }
 // Allow rounding between surveys at a junction. Neither a crossing
 // nor parallel strokes in the interior of a line imply a connection.
 const routes=lines.filter(local),onRoute=index(routes,map.tolerance,false);
 const ends=new Map();
 for(const line of routes){
  const p=line.points;
  ends.set(line,[p.slice(0,2),p.slice(-2)])
 }
 const seeds=onRoute(...map.project(...stops[0])).touching;
 for(const seed of seeds){
  const seen=new Set([seed]);
  for(const line of seen)for(const [x,y] of ends.get(line)){
   for(const other of onRoute(x,y).touching)
    if(ends.get(other).some(([a,b])=>Math.hypot(a-x,b-y)<=map.tolerance))seen.add(other)
  }
  if(stops.every(p=>[...onRoute(...map.project(...p)).touching].some(l=>seen.has(l))))return
 }
 assert.fail(name+' disconnected at the first '+mode+' scale')
}

const trip={mode:'roads',name:'pass',bounds:[-1,-1,4,1],stops:[[0,0],[3,0]]};
const xy=(x,y)=>[x,y];
const follow=(...roads)=>checkCorridor({routes:{roads},project:xy,lonlat:xy,tolerance:.001},trip);
follow(west,line(1,1.0005,0,2,0),east);
assert.throws(()=>follow(west,east,line(1,1,0,1,2,2,2,2,0)),/disconnected/);
assert.throws(()=>follow(west,east,line(2,1,0,2,0)),/disconnected/);
assert.throws(()=>follow(line(1,0,0,2,0),line(1,1,1,1,-1,3,0)),/disconnected/);

for(const [volume,config] of Object.entries(require('../tools/volumes.json'))){
 const map=drawing(volume,config),home=index(map.home.map(points=>({points})),0);
 for(const corridor of config.corridors||[])checkCorridor(map,corridor)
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

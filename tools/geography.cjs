// Export the same finished strokes and review findings as the atlas checks.
// Run through geography.py, which groups findings and adds survey evidence.
const {drawing,outlines,index}=require('../tests/map-paths.js');
const {review}=require('../tests/place-water.js');
const {checkRoutes}=require('../tests/route-graph.js');
const {checkOutlets}=require('../tests/river-graph.js');
const volume=process.argv[2];
const map=drawing(volume,require('./volumes.json')[volume]);
const home=index(map.home.map(points=>({points})),0);
const domestic=p=>Boolean(home(...p).inside.size%2);
const geo=p=>map.lonlat(...p);
function points(q){
 const result=[];
 for(let i=0;i<q.length;i+=2)result.push(geo([q[i],q[i+1]]));
 return result
}
const places=map.places();
const {checked,findings,landPlaces}=review({...map,places});
const issues=findings.map(([type,name,x,y,kind,metres])=>({
 mode:'places',kind,type,name,metres,path:[[x,y]],
 // Offshore anchors cannot be classified by containment in the disputed land.
 region:'sheet'
}));
const routes={};
const starts={rivers:map.rivers.map(r=>r.start),lakes:map.lakes.map(l=>l.start)};
for(const [mode,lines] of Object.entries(map.routes)){
 routes[mode]=lines.map(l=>points(l.points));
 starts[mode]=lines.map(l=>l.start);
 for(const {a,b,kind,at,until} of checkRoutes(lines,map.tolerance))
  issues.push({mode,kind,path:[geo(a),geo(b)],at,until,region:[a,b].some(domestic)?'home':'surroundings'})
}
const rivers=map.rivers.map(l=>points(l.points));
const ids=new Map(map.rivers.map((r,i)=>[r,i]));
function local({points:q}){
 for(let i=0;i<q.length;i+=2)if(domestic([q[i],q[i+1]]))return true;
 return false
}
if(map.rivers.length)for(const {kind,group,at} of checkOutlets(map))
 issues.push({mode:'rivers',kind,group:group.map(r=>ids.get(r)),at,
              region:group.some(local)?'home':'surroundings'});
const rings=lines=>outlines(lines).map(l=>points(l.points));
console.log(JSON.stringify({volume,checked,issues,starts,tolerance:map.tolerance,units:map.units,landPlaces,
 land:rings(map.shores),home:rings(map.home),lakes:map.lakes.map(l=>points(l.points)),
 routes,rivers}));

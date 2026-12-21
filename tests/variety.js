// Use the first town in each one-degree cell as a reproducible centre.
// Take half the sample from dense cells, then fill the largest gaps.
// Start half a degree from the itinerary so we still reach dense areas
// near monuments. Leave a degree between successive town samples.
function sampleDistricts(towns,sites,count=20){
 const cells=new Map();
 for(const [name,lon,lat] of towns){
  const key=Math.floor(lon)+','+Math.floor(lat);
  if(!cells.has(key))cells.set(key,{name,lon,lat,n:0,gap:Infinity});
  cells.get(key).n++
 }
 let pool=[...cells.values()];
 function update(p,spacing){
  pool=pool.filter(a=>{
   const dx=(p.lon-a.lon)*Math.cos(a.lat*Math.PI/180);
   const distance=Math.hypot(dx,p.lat-a.lat);
   a.gap=Math.min(a.gap,distance);
   return distance>spacing
  })
 }
 for(const p of sites)update(p,.5);
 const chosen=[];
 while(pool.length&&chosen.length<count){
  const key=chosen.length<count/2?'n':'gap';
  const best=pool.reduce((a,b)=>a[key]>=b[key]?a:b);
  chosen.push(best);
  update(best,1)
 }
 return chosen
}

// Halve the approximate geographic width down to the closest attainable
// view. This compares similar stretches of ground on different sheets.
function detailScales(width,baseScale,limit){
 const scales=[];
 for(let span=4;width/span/baseScale<limit;span/=2){
  const z=width/span/baseScale;
  if(z>1)scales.push([String(span),z])
 }
 scales.push(['max',limit]);
 return scales
}

// Review town-heavy views with fewer than two other kinds of feature.
// A repeated symbol or a named lake over its outline counts once. Keep
// the transport network and the itinerary out of the count so roads
// between towns and clusters of numbered pins cannot satisfy it alone.
function variety(towns,width,layers,symbols){
 // Where a more specific lake symbol is present, count it only once.
 const kinds=new Set([...layers,...symbols]);
 if(kinds.has('lake'))kinds.delete('inland-water');
 // Four towns in a phone view or eight across a wider sheet give
 // enough evidence to distinguish a settlement pattern from a lone dot.
 const status=towns<(width<600?4:8)?'sparse':kinds.size<2?'review':'mixed';
 return {towns,kinds:[...kinds].sort(),symbols:[...new Set(symbols)].sort(),status}
}

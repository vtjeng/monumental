// Compare source anchors with the drawing, before any lettering offsets.
// A mismatch can mean a small island, a historic site under a reservoir,
// a moving river bank or a bad coordinate. Leave that decision to review.
const assert=require('node:assert/strict');
const {index,outlines,nearest}=require('./map-paths.js');

// Rank findings by distance to help a reviewer start with the largest
// discrepancies. Both drawing planes use approximate degrees of arc.
function distance(lines,x,y){
 let gap=Infinity;
 for(const {points:p} of lines){
  for(let i=2;i<p.length;i+=2){
   if(y+gap<Math.min(p[i-1],p[i+1])||y-gap>Math.max(p[i-1],p[i+1]))continue;
   const [u,v]=nearest(x,y,p[i-2],p[i-1],p[i],p[i+1]);
   gap=Math.min(gap,Math.hypot(u-x,v-y))
  }
 }
 return Math.round(gap*111000)
}

function review({shores,lakes,places,project,tolerance}){
 assert(shores.length,'No land outlines to check');
 const land=outlines(shores),coast=index(land,tolerance),water=index(lakes,tolerance);
 const findings=[],landPlaces=[];
 let checked=0;
 for(const [name,lon,lat,kind] of places){
  assert(name&&Number.isFinite(lon)&&Number.isFinite(lat),'Invalid place '+name);
  // A lake in the gazetteer can be mapped as a lagoon or an inlet.
  if(kind==='lake'||kind==='marsh')continue;
  checked++;
  const [x,y]=project(lon,lat);
  const {inside,touching}=coast(x,y);
  const marine=['reef','anchorage','bay'].includes(kind);
  // Reuse the same classification in the independent radar review.
  if(!marine&&kind!=='falls')landPlaces.push([name,lon,lat,kind]);
  const bank=water(x,y);
  let reason,edges=land;
  // Allow the same rounding error on coasts and lake shores.
  // Use the whole sheet here. A national border is not a sea crossing.
  if(!touching.size&&Boolean(inside.size%2)===marine)
   reason=marine?'marine feature on land':'outside drawn land';
  else if(!marine&&bank.inside.size%2&&!bank.touching.size){
   reason='inside inland water';edges=lakes
  }
  if(reason)findings.push([kind,name,lon,lat,reason,distance(edges,x,y)])
 }
 return {checked,findings,landPlaces}
}

module.exports={review,distance};

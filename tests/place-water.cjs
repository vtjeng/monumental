// Compare source anchors with the drawing, before any lettering offsets.
// A mismatch can mean a small island, a historic site under a reservoir,
// a moving river bank or a bad coordinate. Leave that decision to review.
const assert=require('node:assert/strict'),fs=require('node:fs');
const {drawing,index,outlines,nearest}=require('./map-paths.js');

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
 const land=outlines(shores),coast=index(land,.01),water=index(lakes,tolerance);
 const findings=[];
 let checked=0;
 for(const [name,lon,lat,kind] of places){
  assert(name&&Number.isFinite(lon)&&Number.isFinite(lat),'Invalid place '+name);
  // A lake in the gazetteer can be mapped as a lagoon or an inlet.
  if(kind==='lake'||kind==='marsh')continue;
  checked++;
  const [x,y]=project(lon,lat);
  const {inside,touching}=coast(x,y);
  const marine=['reef','anchorage','bay'].includes(kind);
  const bank=water(x,y);
  let reason,edges=land;
  // Ignore near misses on generalised coasts (about a kilometre).
  // Use the whole sheet here. A national border is not a sea crossing.
  if(!touching.size&&Boolean(inside.size%2)===marine)
   reason=marine?'marine feature on land':'outside drawn land';
  else if(!marine&&bank.inside.size%2&&!bank.touching.size){
   reason='inside inland water';edges=lakes
  }
  if(reason)findings.push([kind,name,lon,lat,reason,distance(edges,x,y)])
 }
 return {checked,findings}
}

const ring=(a,b)=>[a,a,b,a,b,b,a,b,a,a];
const sample={
 shores:[[0,0,10,0,10,10],[10,10,0,10,0,0],ring(2,4),ring(2.5,3.5)],
 lakes:[{points:ring(6,9)},{points:ring(7,8)}],
 tolerance:.001,project:(x,y)=>[x,y],
 places:[['sea',20,20,'town'],['estuary',10.001,5,'town'],['reef',20,20,'reef'],
  ['lagoon',2.2,2.2,'bay'],['islet',3,3,'town'],['lake',6.5,6.5,'lake'],
  ['inland island',7.5,7.5,'fort'],['bank',6.5,6.5,'town'],['beached',1,1,'anchorage']]
};
assert.deepEqual(review(sample).findings.map(f=>f[1]),['sea','bank','beached']);

assert.equal(distance([{points:[0,0,2,0]}],1,1),111000);
assert.equal(distance([{points:[0,0,2,0]}],3,0),111000);

const csv=['volume,type,label,longitude,latitude,review,approximate metres to drawn edge'];
for(const [volume,config] of Object.entries(require('../tools/volumes.json'))){
 const map=drawing(volume,config);
 const {checked,findings:rows}=review({...map,places:map.places()});
 assert(checked,volume+' has no places to check');
 rows.sort((a,b)=>b[5]-a[5]);
 console.log(volume,checked,'place anchors checked,',rows.length,'for shoreline review');
 for(const [kind,name] of rows)if(kind==='monument')
  console.warn('::warning::Review the shoreline near '+name+' in '+volume);
 for(const row of rows)csv.push([volume,...row].map(s=>'"'+String(s).replaceAll('"','""')+'"').join(','))
}
fs.mkdirSync('test-results',{recursive:true});
fs.writeFileSync('test-results/place-water.csv',csv.join('\n')+'\n');

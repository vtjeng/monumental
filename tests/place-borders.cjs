const assert=require('node:assert/strict'),fs=require('node:fs');
const {drawing,index,outlines}=require('./map-paths.js');
const {distance}=require('./place-water.js');

// A national gazetteer can disagree with a sheet for several reasons,
// including different accounts of a border. Report the discrepancy without
// prescribing a change to either the boundary or the town.
function review({nationalTowns,shores,home,project,tolerance}){
 const land=index(outlines(shores),tolerance),edges=outlines(home),local=index(edges,tolerance);
 const rows=[];
 for(const [name,lon,lat] of nationalTowns()){
  const [x,y]=project(lon,lat);
  const {inside,touching}=local(x,y);
  if(inside.size%2||touching.size)continue;
  const coast=land(x,y);
  if(coast.inside.size%2&&!coast.touching.size)
   rows.push([name,lon,lat,distance(edges,x,y)])
 }
 return rows
}

const square=n=>[0,0,n,0,n,n,0,n,0,0];
const sample={
 project:(x,y)=>[x,y],tolerance:.001,shores:[square(10)],home:[square(5)],
 // Leave coastal and offshore questions to the water audit. A point
 // within one drawing unit of the frontier is indistinguishable from it.
 nationalTowns:()=>[['inside',3,2],['border',5.0009,1],['outside',6,3],['shore',10,3],['sea',11,4]]
};
assert.deepEqual(review(sample),[['outside',6,3,111000]]);

const csv=['volume,label,longitude,latitude,approximate metres to drawn boundary'];
for(const [volume,config] of Object.entries(require('../tools/volumes.json'))){
 const map=drawing(volume,config);
 const rows=review(map).sort((a,b)=>b[3]-a[3]);
 console.log(volume,rows.length,'national gazetteer entries beyond the drawn border for review');
 for(const row of rows)csv.push([volume,...row].map(s=>'"'+String(s).replaceAll('"','""')+'"').join(','))
}
fs.mkdirSync('test-results',{recursive:true});
fs.writeFileSync('test-results/place-borders.csv',csv.join('\n')+'\n');

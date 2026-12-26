const assert=require('node:assert/strict'),fs=require('node:fs');
const {drawing}=require('./map-paths.js');
const {review,distance}=require('./place-water.js');
const ring=(a,b)=>[a,a,b,a,b,b,a,b,a,a];
const sample={
 shores:[[0,0,10,0,10,10],[10,10,0,10,0,0],ring(2,4),ring(2.5,3.5)],
 lakes:[{points:ring(6,9)},{points:ring(7,8)}],
 tolerance:.001,project:(x,y)=>[x,y],
 places:[['cascade',1,2,'falls'],['marsh',6.3,6.3,'marsh'],['sea',20,20,'town'],['estuary',10.0008,5,'town'],['reef',20,20,'reef'],
  // Two drawing units offshore, still within the old kilometre allowance.
  ['temple',10.002,5,'monument'],['lagoon',2.2,2.2,'bay'],['islet',3,3,'town'],['lake',6.5,6.5,'lake'],
  ['inland island',7.5,7.5,'fort'],['bank',6.5,6.5,'town'],['beached',1,1,'anchorage']]
};
assert.deepEqual(review(sample).findings.map(f=>f[1]),['sea','temple','bank','beached']);
assert.deepEqual(review({...sample,tolerance:.003}).findings.map(f=>f[1]),['sea','bank','beached']);

// Only features that should stand on dry ground go to the radar check.
assert.deepEqual(review(sample).landPlaces.map(p=>p[0]),
 ['sea','estuary','temple','islet','inland island','bank']);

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

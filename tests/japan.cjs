const fs=require('node:fs'),assert=require('node:assert/strict');
const read=file=>fs.readFileSync('japan/'+file,'utf8');
const sites=new Function(read('monuments.js')+'\nreturn sites')();
assert.equal(new Set(sites.map(site=>site.slug)).size,87);
assert.equal(sites.flatMap(site=>site.buildings).length,100);
assert.equal(sites.find(site=>site.jp==='法隆寺').buildings.length,3);
assert.equal(sites.find(site=>site.jp==='東大寺').buildings.length,4);
for(const site of sites){
 assert.match(site.slug,/^[a-z0-9-]+$/);
 assert.match(site.jp,/^[ぁ-ヿ一-龯]+$/);
 for(const [name,jp,lat,lon] of site.buildings){
  assert(name&&jp&&lat>24&&lat<42&&lon>126&&lon<143,name)
 }
}
const data=new Function(read('geography.js')+'\nreturn geography')();
assert(data.peaks.every(p=>p[2]>0&&p[2]<=3776));
for(const ring of data.shores)assert.deepEqual(ring.slice(0,2),ring.slice(-2));
assert(data.roads.some(line=>line.some((x,i)=>i%2===0&&Math.abs(x-135.7718)<.001&&Math.abs(line[i+1]-35.009)<.001)),'Tōkaidō reaches Sanjō Bridge');
console.log('Japan sites, structures, islands, peaks and Kyoto approach passed');

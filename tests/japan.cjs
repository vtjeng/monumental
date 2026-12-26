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
// Sample national, regional and district scales. Both networks should
// continue to gain detail as the reader closes in on individual sites.
for(const key of ['river','road']){
 const starts=data[key+'Starts'];
 assert.ok(starts,key+' needs a reveal scale per stroke');
 assert.equal(starts.length,data[key+'s'].length);
 assert(starts.every(z=>Number.isFinite(z)&&z>=0));
 let visible=0;
 for(const scale of [40,140,500,1500,6000]){
  const count=starts.filter(start=>start<scale).length;
  assert(count>visible,key+' needs new detail by '+scale+' px/degree');
  visible=count
 }
 assert.equal(visible,starts.length)
}
console.log('Japan sites, structures, geography and progressive river and road detail passed');

const fs=require('node:fs'),assert=require('node:assert/strict');
const read=file=>fs.readFileSync('indonesia/'+file,'utf8');
const html=read('index.html');
const sites=new Function(read('monuments.js')+'\nreturn sites')();
const plates=new Function(read('photographs.js')+'\nreturn photographs')();
assert.equal(sites.length,50);
assert.equal(new Set(sites.map(s=>s.slug)).size,50);
assert.equal(sites[0].slug,'borobudur');
assert.equal(sites.filter(s=>s.isInset).length,41);
assert.equal(Object.keys(plates).length,50);
for(const [i,s] of sites.entries()){
 assert.equal(s.num,i+1);
 assert.match(s.slug,/^[a-z0-9-]+$/);
 assert(s.lat>=-11 && s.lat<7 && s.lon>=95 && s.lon<=141);
 assert(s.sourceName && s.name && s.why && s.town && s.state);
 assert.equal(new URL(s.url).protocol,'https:');
 assert(html.includes('data-f="'+s.faith+'"'));
 const ref=plates[s.num];
 assert(ref.width>0 && ref.height>0 && ref.caption && ref.author);
 assert.match(ref.license,/^(CC BY|CC0|Public domain)/);
 assert.match(ref.licenseUrl,/^https:\/\/creativecommons.org\//);
 assert.equal(new URL(ref.url).protocol,'https:');
 assert(fs.statSync('indonesia/plates/photo-'+s.num+'.webp').size>1000);
}
for(const volume of ['series','indonesia']){
 const path=volume==='series'?'':volume+'/';
 const page=fs.readFileSync(volume+'/index.html','utf8');
 const base='https://monumental.vtjeng.com/'+path;
 assert(page.includes('rel="canonical" href="'+base+'"'));
 assert(page.includes('property="og:image" content="'+base+'social-card.png"'));
 const image=fs.readFileSync(volume+'/social-card.png');
 assert.equal(image.readUInt32BE(16),1200);
 assert.equal(image.readUInt32BE(20),630);
}
console.log('Indonesia ranks, links, image credits, coordinates and social cards passed');

// Check the actual drawn shore. A reef on land or a hill in
// open water can still pass the variety check.
const {drawing,index}=require('./map-paths.js');
const map=drawing('indonesia',require('../tools/volumes.json').indonesia);
// The decoder splits a coast into short paths for drawing. Rejoin its
// contiguous pieces so a ray crossing two pieces still exits one island.
const outlines=[];
for(const piece of map.home){
 const ring=outlines.at(-1);
 if(ring&&ring.points.at(-2)===piece[0]&&ring.points.at(-1)===piece[1])
  ring.points.push(...piece.slice(2));
 else outlines.push({points:[...piece]})
}
for(const {points} of outlines)assert.deepEqual(points.slice(0,2),points.slice(-2));
const land=index(outlines,0),named=new Set();
const water=index(map.lakes,0);
const landmarks=new Function(read('landmarks.js')+';return [...chartLandmarks,...localLandmarks]')();
const ids=new Set();
for(const [name,x,y,kind,id] of landmarks){
 assert(Number.isInteger(id)&&!ids.has(id),'Missing or repeated GeoNames record for '+name);
 ids.add(id);
 const marine=['reef','anchorage','bay'].includes(kind);
 const {inside}=land(x,-y);
 assert.equal(inside.size%2,marine?0:1,name+' on wrong side of shore');
 if(kind==='island'){
  const [island]=inside;
  assert(!named.has(island),name+' shares an island outline with another name');
  named.add(island)
 }
 if(kind!=='lake')assert.equal(water(x,-y).inside.size,0,name+' in inland water')
}
// One symbol type can tell a richer story too. Keep the three neighbouring
// lakes of north Bali distinct, even though the test scores them just once.
for(const name of ['Danau Buyan','Danau Beratan','Danau Tamblingan'])
 assert(landmarks.some(([label,,,kind])=>kind==='lake'&&name===label),name);
console.log(landmarks.length,'Indonesian landmark sources and shoreline positions passed');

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

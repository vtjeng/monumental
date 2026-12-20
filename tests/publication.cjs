const fs=require('node:fs'),assert=require('node:assert/strict');
const read=f=>fs.readFileSync('public/india/'+f,'utf8'),html=read('index.html');
const tags=Object.fromEntries([...html.matchAll(/<meta (?:name|property)="([^"]+)" content="([^"]+)"/g)].map(m=>m.slice(1,3)));
assert.match(tags['og:title'],/^Monumental India/);
assert.equal(tags['og:title'],tags['twitter:title']);
assert.equal(tags['og:image'],tags['twitter:image']);
assert.equal(tags['og:url'],'https://monumental.vtjeng.com/india/');
assert.equal(tags['og:image'],tags['og:url']+'social-card.png');
assert.equal(tags['twitter:card'],'summary_large_image');
for(const [f,w,h] of [['social-card.png',1200,630],['apple-touch-icon.png',180,180],['favicon.png',32,32]]){
 const p=fs.readFileSync('public/india/'+f);
 assert.equal(p.readUInt32BE(16),w);assert.equal(p.readUInt32BE(20),h);assert(html.includes(f))
}
for(const [,path] of html.matchAll(/(?:href|src)="([^"?#]+)/g))if(!path.includes('://'))assert(fs.existsSync('public/india/'+path),path);
const hashes=new Function(read('monuments.js')+'\n'+read('share.js').split('const notice=')[0]+';return [...entriesByHash.keys()]')();
assert.equal(hashes.length,50);assert.equal(hashes[0],'#ellora-kailasa-temple');
assert(hashes.includes('#ranakpur-adinatha-temple'));
assert(hashes.every(x=>/^#[a-z0-9-]+$/.test(x)));
const count=new Function('Path2D',read('slopes.js')+read('relief.js')+';return cutRelief().length')(class {moveTo(){} quadraticCurveTo(){} closePath(){}});
assert(count>100 && count<1024);
const readme=fs.readFileSync('README.md','utf8');
const files=fs.readdirSync('public/india/demo');
assert.equal(files.length,3);
for(const path of files)assert(readme.includes('india/demo/'+path));
console.log('50 distinct monument URLs, relief, metadata, icons and screenshots passed')

const fs=require('node:fs'),assert=require('node:assert/strict');
const volumes=require('../tools/volumes.json');
const favicons=new Set([fs.readFileSync('public/favicon.png','base64')]);
for(const [volume,{mapData,fonts,entries=50}] of Object.entries(volumes)){
 const root='public/'+volume+'/',read=f=>fs.readFileSync(root+f,'utf8');
 const html=read('index.html'),url='https://monumental.vtjeng.com/'+volume+'/';
 const tags=Object.fromEntries([...html.matchAll(/<meta (?:name|property)="([^"]+)" content="([^"]+)"/g)].map(m=>m.slice(1,3)));
 assert(html.includes('rel="canonical" href="'+url+'"'),volume+' canonical URL');
 assert.match(tags['og:title'],/^Monumental /);
 assert.equal(tags['og:title'],tags['twitter:title']);
 assert.equal(tags['og:image'],tags['twitter:image']);
 assert(tags['og:image:alt']);
 assert.equal(tags['og:image:alt'],tags['twitter:image:alt']);
 assert.equal(tags['og:url'],url);
 assert.equal(tags['og:image'],url+'social-card.png');
 assert.equal(tags['twitter:card'],'summary_large_image');
 assert.match(html,/rel="icon" href="seal\.svg(?:\?v=\d+)?"/);
 const favicon=fs.readFileSync(root+'favicon.png','base64');
 assert(!favicons.has(favicon),volume+' needs a distinct favicon');
 favicons.add(favicon);
 for(const [f,w,h] of [['social-card.png',1200,630],['apple-touch-icon.png',180,180],['favicon.png',32,32]]){
  const p=fs.readFileSync(root+f);
  assert.equal(p.readUInt32BE(16),w);assert.equal(p.readUInt32BE(20),h);assert(html.includes(f))
 }
 for(const [,path] of html.matchAll(/(?:href|src)="([^"?#]+)/g))if(!path.includes('://'))assert(fs.existsSync(root+path),root+path);
 assert(mapData&&html.includes('src="'+mapData+'"'),volume+' needs a map data script for the delayed-load test');
 assert(Array.isArray(fonts)&&fonts.length,volume+' needs opening map fonts');
 const hashes=new Function(read('monuments.js')+'\n'+read('share.js').split('const notice=')[0]+';return [...entriesByHash.keys()]')();
 assert.equal(hashes.length,entries,volume+' needs '+entries+' distinct monument links');
 assert(hashes.every(x=>/^#[a-z0-9-]+$/.test(x)));
 if(volume==='india'){
  assert.match(tags['og:title'],/^Monumental India/);
  assert.equal(hashes[0],'#ellora-kailasa-temple');
  assert(hashes.includes('#ranakpur-adinatha-temple'))
 }
 console.log(volume,'monument links, metadata, icons and local assets passed')
}
const read=f=>fs.readFileSync('public/india/'+f,'utf8');
const count=new Function('Path2D',read('slopes.js')+read('relief.js')+';return cutRelief().length')(class {moveTo(){} quadraticCurveTo(){} closePath(){}});
assert(count>100 && count<1024);
const readme=fs.readFileSync('README.md','utf8');
const files=fs.readdirSync('public/india/demo');
assert.equal(files.length,3);
for(const path of files)assert(readme.includes('india/demo/'+path));
console.log('India relief and screenshots passed')

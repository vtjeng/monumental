const fs=require('node:fs'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const volumes=require('../tools/volumes.json');
const template=fs.readFileSync('tools/cards.html','utf8');
const cards=new Map([...template.matchAll(/<section id="([^"]+)">([\s\S]*?)<\/section>/g)].map(m=>m.slice(1,3)));
const assets=new Map();
for(const [volume,{mapData,fonts,entries=50}] of Object.entries({series:{},...volumes})){
 const series=volume==='series',path=series?'':volume+'/';
 const root='public/'+path,read=f=>fs.readFileSync(root+f,'utf8');
 const page=read('index.html'),url='https://monumental.vtjeng.com/'+path;
 // A selector or a reader template can contain a literal src or href.
 const html=page.replace(/<(script|style)>[\s\S]*?<\/\1>/g,'');
 const tags=Object.fromEntries([...html.matchAll(/<meta (?:name|property)="([^"]+)" content="([^"]+)"/g)].map(m=>m.slice(1,3)));
 assert(html.includes('rel="canonical" href="'+url+'"'),volume+' canonical URL');
 if(!series)assert.match(tags['og:title'],/^Monumental /);
 assert.equal(tags['og:title'],tags['twitter:title']);
 assert.equal(tags['og:image'],tags['twitter:image']);
 assert(tags['og:image:alt']);
 assert.equal(tags['og:image:alt'],tags['twitter:image:alt']);
 assert.equal(tags['og:url'],url);
 assert.equal(tags['og:image'],url+'social-card.png');
 assert.equal(tags['twitter:card'],'summary_large_image');
 const links=[...html.matchAll(/<link rel="([^"]+)"[^>]*href="([^"?]+)[^"]*"/g)];
 const seal=series?'mark.svg':'seal.svg';
 assert(cards.get(volume)?.includes('src="'+path+seal+'"'),volume+' needs its own seal on its social card in tools/cards.html');
 if(!series)assert(cards.get('series').includes('src="'+path+seal+'"'),volume+' is missing from the atlas card in tools/cards.html');
 for(const [f,w,h] of [[seal],['social-card.png',1200,630],['apple-touch-icon.png',180,180],['favicon.png',32,32]]){
  const p=fs.readFileSync(root+f);
  const key=createHash('sha256').update(p).digest('hex');
  assert(!assets.has(key),root+f+' duplicates '+assets.get(key));
  assets.set(key,root+f);
  if(w){assert.equal(p.readUInt32BE(16),w);assert.equal(p.readUInt32BE(20),h)}
  if(f!=='social-card.png'){
   const rel=f==='apple-touch-icon.png'?'apple-touch-icon':'icon';
   assert(links.some(([,r,file])=>r===rel&&file===f),volume+' needs a '+f+' link')
  }
 }
 for(const [,path] of html.matchAll(/(?:href|src)="([^"?#]+)/g))if(!path.includes('://'))assert(fs.existsSync(root+path),root+path);
 if(series)continue;
 assert(mapData&&html.includes('src="'+mapData+'"'),volume+' needs a map data script for the delayed-load test');
 // Search and reading must be executable before the large survey script.
 const scripts=[...html.matchAll(/<script defer src="([^"]+)"/g)].map(m=>m[1]);
 assert.equal(scripts[0],mapData);
 assert(page.includes('<style>')&&!links.some(([,r])=>r==='stylesheet'));
 const reader=[...page.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1)[1];
 assert(reader.includes('/* reader.js */'));
 new Function(reader);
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
// Fetching villages separately must preserve the ranking used for
// density, the promoted towns and every road on the opening plate.
const districts=new Function(fs.readFileSync('india/districts.js','utf8')+
 '\nreturn {roadLines,localTowns}')();
const staged=new Function(read('districts.js')+'\nreturn {roadLines,pilgrimageTowns,unpackPlaces}')();
const towns=staged.unpackPlaces(JSON.parse(read('villages.json')));
assert.deepEqual(staged.roadLines,districts.roadLines);
assert.deepEqual(towns,districts.localTowns);
assert.equal(staged.pilgrimageTowns.size,18);
for(const [i,place] of staged.pilgrimageTowns)assert.deepEqual(place,towns[i]);
const count=new Function('Path2D',read('slopes.js')+read('relief.js')+';return cutRelief().length')(class {moveTo(){} quadraticCurveTo(){} closePath(){}});
assert(count>100 && count<1024);
const readme=fs.readFileSync('README.md','utf8');
const files=fs.readdirSync('public/india/demo');
assert.equal(files.length,3);
for(const path of files)assert(readme.includes('india/demo/'+path));
console.log('India relief and screenshots passed')

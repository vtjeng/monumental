// Run from the repository root with node tests/plates.cjs. No network needed.
const assert=require('node:assert/strict'),fs=require('node:fs');
const read=file=>fs.readFileSync('dist/'+file,'utf8');
const dataset=new Function(read('monuments.js')+read('photographs.js')+'\n'+read('illustrations.js')+'\nreturn sites.map(illustration)')();
assert.equal(dataset.length,50);
assert.equal(dataset.filter(p=>p.ref).length,26);
assert.equal(new Set(dataset.map(p=>p.src)).size,50);
assert.equal(new Set(dataset.filter(p=>p.ref).map(p=>p.ref.url)).size,26);
for(const [i,p] of dataset.entries()){
 if(p.ref){
  const {url,license,licenseUrl,author,crop}=p.ref;
  assert.equal(p.src,'plates/photo-'+(i+1)+'.webp');
  assert(fs.statSync('dist/'+p.src).size>8192);
  assert.match(url,/^https:\/\/commons\.wikimedia\.org\/wiki\/File:/);
  assert.match(license,/^(CC BY|Public domain|CC0)/);
  assert.match(licenseUrl,/^https:\/\/(?:creativecommons\.org|rightsstatements\.org)\//);
  assert(author&&typeof crop==='boolean');
 }else assert.match(p.src,/\.jpg$/);
 assert(p.width>0&&p.height>0&&p.caption.length>0);
 for(const file of [p.small,p.src])assert(fs.statSync('dist/'+file).size>1024,file);
 assert.equal(!!p.ref,p.src.includes('photo-'));
 assert.equal(p.small,p.src.replace('plates/','plates/small/').replace(/\.jpg$/,'.webp'));
 assert(fs.statSync('dist/'+p.small).size<fs.statSync('dist/'+p.src).size,p.small);
}
for(const edition of ['index','earlier','previous','compare','lettering']){
 const html=read(edition+'.html');
 const scripts=[...html.matchAll(/<script [^>]*src="([^"]+)"/g)].map(m=>read(m[1]));
 new Function(scripts.join('\n'));
 for(const [,file] of html.matchAll(/(?:href|src)="((?:fonts|plates)\/[^"]+)"/g))assert(fs.existsSync('dist/'+file),file);
}
console.log('All 26 photo credits, 50 previews, original files, captions, page scripts and embedded plate paths checked');
// Check that symbol insertion has no platform font or network dependency.
const marks=new Function('document',read('emblems.js')+';return ["H","B","J"].map(faithMark)')({querySelectorAll:()=>[]});
assert.equal(new Set(marks).size,3);
for(const mark of marks){
 assert.match(mark,/<svg .*aria-hidden="true">/);
 assert.match(mark,/<path /);
 assert.doesNotMatch(mark,/<text|href=|undefined/);
}

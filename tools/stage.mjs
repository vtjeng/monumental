// Only publish known browser resources. Check each source before copying.
import { cpSync, lstatSync, readdirSync, readFileSync, rmSync, existsSync, writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { packPlaces,unpackLine,unpackPlaces } from './coordinates.mjs';
import { prepareIndia } from './india-districts.mjs';
import { prepareJapan } from './japan-landscape.mjs';

const files = [
  /^[\w-]+\.(?:html|css|js|svg|png|ico|webp)$/,
  /^fonts\/[\w-]+\.(?:woff2|txt)$/,
  /^plates\/(?:small\/)?[\w-]+\.(?:jpg|webp)$/,
  /^demo\/[\w-]+\.jpg$/
];
function check(root, dir = root) {
  assert(lstatSync(dir).isDirectory(), 'Expected a real directory at ' + dir);
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = dir + '/' + entry.name;
    if (entry.isDirectory()) check(root, path);
    else assert(entry.isFile() && files.some(pattern => pattern.test(path.slice(root.length+1))),
      'Unexpected asset or symlink at ' + path);
  }
}
// Publish the reader with the document. It can run as soon as its markup
// exists, before any deferred survey script, even on a slow connection.
function prepareReader(dir,mapData) {
  const read = file => readFileSync(dir+'/'+file,'utf8');
  const styles = [], scripts = [];
  let map = false;
  const html = read('index.html')
    .replace(/<link rel="stylesheet" href="([\w-]+\.css)">/g, (_,file) => {
      styles.push(read(file));
      return '';
    })
    .replace(/<script defer src="([\w-]+\.js)"><\/script>\s*/g, (tag,file) => {
      if (file === mapData) map = true;
      if (map) return tag;
      scripts.push('/* '+file+' */\n'+read(file));
      return '';
    });
  assert(map && scripts.length && styles.length && html.includes('</title>') && html.includes('</body>'),
    'Missing reader or map in '+dir);
  const css = styles.join('\n'), js = "'use strict';\n"+scripts.join('\n;\n');
  assert(!/<\/style/i.test(css) && !/<\/script/i.test(js), 'Closing tag in '+dir+' reader');
  writeFileSync(dir+'/index.html',html
    .replace('</title>',()=>'</title>\n<style>'+css+'</style>')
    .replace('</body>',()=>'<script>'+js+'\n</script>\n</body>'));
}
function preparePlaces(file,names) {
  const source = readFileSync(file,'utf8');
  const credits = source.match(/^(?:\/\/[^\n]*\n)+/)[0];
  const read = script => new Function(script+'\nreturn ['+names+']')();
  const places = read(source);
  const script = `${credits}const [${names}]=(()=>{
${unpackLine}
${unpackPlaces}
return ${JSON.stringify(places.map(packPlaces))}.map(unpackPlaces)
})();\n`;
  assert.deepEqual(read(script),places,file);
  writeFileSync('public/'+file,script);
}
const registry = JSON.parse(readFileSync('tools/volumes.json','utf8'));
const volumes = Object.keys(registry);
for (const volume of volumes) assert(/^[a-z][a-z0-9-]*$/.test(volume), 'Invalid volume directory '+volume);
check('shared');
for (const dir of ['series',...volumes]) {
  check(dir);
  assert(lstatSync(dir+'/index.html').isFile());
}
for (const name of readdirSync('shared')) {
  for (const volume of volumes) {
    assert(!existsSync(volume+'/'+name), 'Cannot shadow shared resource '+volume+'/'+name);
  }
}
rmSync('public', { recursive: true, force: true });
cpSync('series','public',{recursive:true});
for (const volume of volumes) {
  cpSync('shared','public/'+volume,{recursive:true});
  cpSync(volume,'public/'+volume,{recursive:true});
  prepareReader('public/'+volume,registry[volume].mapData);
}
cpSync('shared/mark.svg','public/mark.svg');
prepareIndia();
preparePlaces('india/landmarks.js',['landmarks']);
preparePlaces('indonesia/detail.js',['detailTowns','detailPeaks']);
preparePlaces('indonesia/landmarks.js',['chartLandmarks','localLandmarks']);
prepareJapan();

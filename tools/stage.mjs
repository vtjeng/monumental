// Only publish known browser resources. Check each source before copying.
import { cpSync, lstatSync, readdirSync, readFileSync, rmSync, existsSync } from 'node:fs';
import assert from 'node:assert/strict';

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
const volumes = Object.keys(JSON.parse(readFileSync('tools/volumes.json','utf8')));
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
}
cpSync('shared/mark.svg','public/mark.svg');
for(const name of ['favicon.png','apple-touch-icon.png']){
  for(const volume of volumes)if(!existsSync(volume+'/'+name))cpSync('series/'+name,'public/'+volume+'/'+name);
}

// Only publish known browser resources. Check each source before copying.
import { cpSync, lstatSync, readdirSync, rmSync, existsSync } from 'node:fs';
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
check('shared');
for (const dir of ['dist','series','indonesia','japan']) {
  check(dir);
  assert(lstatSync(dir+'/index.html').isFile());
}
rmSync('public', { recursive: true, force: true });
cpSync('series','public',{recursive:true});
cpSync('dist','public/india',{recursive:true});
cpSync('indonesia','public/indonesia',{recursive:true});
for (const name of readdirSync('shared')) {
  assert(!existsSync('japan/'+name), 'Cannot shadow shared resource '+name);
}
cpSync('shared','public/japan',{recursive:true});
cpSync('japan','public/japan',{recursive:true});
// Keep India runnable in place for the historical rendering tests.
// Indonesia uses India's reader, typography and controls.
for (const name of ['fonts','mark.svg','atlas.css','inscriptions.css','revised.css',
                    'illustrations.css','illustrations.js','reader.js','share.js','controls.js','splitter.js','swipe.js']) {
  assert(!existsSync('indonesia/'+name), 'Cannot shadow shared resource '+name);
  cpSync('dist/'+name,'public/indonesia/'+name,{recursive:true});
}
cpSync('dist/mark.svg','public/mark.svg');
for(const name of ['favicon.png','apple-touch-icon.png']){
  cpSync('series/'+name,'public/indonesia/'+name);
  cpSync('series/'+name,'public/japan/'+name);
}

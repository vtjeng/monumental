// Serve only browser resources. Reject symlinks before copying anything.
import { cpSync, lstatSync, readdirSync, rmSync } from 'node:fs';
import assert from 'node:assert/strict';

const files = [
  /^[\w-]+\.(?:html|css|js|svg|png|ico)$/,
  /^fonts\/[\w-]+\.(?:woff2|txt)$/,
  /^plates\/(?:small\/)?[\w-]+\.(?:jpg|webp)$/,
  /^demo\/[\w-]+\.jpg$/
];
function check(dir) {
  assert(lstatSync(dir).isDirectory(), 'Expected a real directory at ' + dir);
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = dir + '/' + entry.name;
    if (entry.isDirectory()) check(path);
    else assert(entry.isFile() && files.some(pattern => pattern.test(path.slice(5))),
      'Unexpected asset or symlink at ' + path);
  }
}
check('dist');
assert(lstatSync('dist/index.html').isFile());
rmSync('public', { recursive: true, force: true });
cpSync('dist', 'public', { recursive: true });

const assert=require('node:assert/strict'),fs=require('node:fs');
const sweep=new Function(fs.readFileSync('tools/zoom_sweep.js','utf8')+';return zoomSweep')();

// Two towns share a name. One retires before the other appears.
const west='Town at 1,2',east='Town at 3,4';
function towns(z,mark){
 if(z<2)mark(west,1,z,2*z);
 if(z>3)mark(east,.5,3*z,4*z)
}
assert.doesNotThrow(()=>sweep(4,towns));
// A skipped drawing call must count as a disappearance, just like zero ink.
for(const skip of [true,false]){
 assert.throws(()=>sweep(4,(z,mark)=>{
  towns(z,mark);
  if(z>3)mark(west,1,z,2*z);
  else if(!skip&&z>=2)mark(west,0,z,2*z)
 }),/Town at 1,2.*reappeared/)
}
assert.throws(()=>sweep(4,()=>{}),/no features/);
assert.throws(()=>sweep(4,(z,mark)=>mark(undefined,1)),/Missing feature identity/);
assert.throws(()=>sweep(4,(z,mark)=>{towns(z,mark);towns(z,mark)}),/twice/);
for(const change of ['position','opacity','missing','extra']){
 let back=false;
 assert.throws(()=>sweep(4,(z,mark)=>{
  towns(z,mark);
  if(z===4)back=true;
  const changed=back&&z<4;
  if(!changed||change!=='missing')mark('Peak',changed&&change==='opacity'?.2:1,z,changed&&change==='position'?1:0);
  if(changed&&change==='extra')mark('River',1)
 }),/reversal/)
}
console.log('Zoom sweep detects missing, repeated and inconsistent features');

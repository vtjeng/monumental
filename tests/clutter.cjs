const assert=require('node:assert/strict'),fs=require('node:fs');
const {tileContrast,checkClutter,closeUps}=new Function(fs.readFileSync('tests/clutter.js','utf8')+
 ';return {tileContrast,checkClutter,closeUps}')();

// Three overlapping 128px tiles. The right half is a black and white
// checkerboard, so every adjacent pair there gives maximum contrast.
const width=256,height=128,data=new Uint8ClampedArray(width*height*4);
for(let y=0;y<height;y++)for(let x=0;x<width;x++){
 const i=4*(y*width+x);
 data.fill(x>=128&&(x+y)%2?255:0,i,i+3);
 data[i+3]=255
}
const measure=area=>tileContrast(data,width,height,area);
const [count,mean,p90]=measure({});
assert.equal(count,3);
assert(Math.abs(mean-50)<.1);
assert.equal(p90,100);
assert.deepEqual(measure({contains:x=>x<128}),[1,0,0]);
assert.deepEqual(measure({blocks:[{left:0,right:128,top:0,bottom:height}]}),[1,100,100]);
assert.throws(()=>measure({margin:1}),/No .*tiles/);

// Transparent black is paper, half-opacity black is half a step from white.
const lines=new Uint8ClampedArray(128*128*4);
for(let i=0;i<128*128;i++)if((i+Math.floor(i/128))%2)lines[4*i+3]=128;
assert(Math.abs(tileContrast(lines,128,128)[1]-100*128/255)<.001);

// The mean and the busiest tenth of the map can change independently.
const start=[3,1,2],rise={mean:1,p90:1.5};
checkClutter(start,[3,1.05,2.1],rise);
checkClutter(start,[3,2.2,3.6]);
checkClutter(start,[3,2.2,3.6],{mean:1.3,p90:2});
assert.throws(()=>checkClutter(start,[3,2.2,2.3],rise),/mean/);
assert.throws(()=>checkClutter(start,[3,1,3.6],rise),/p90/);
assert.throws(()=>checkClutter(null,[3,0,0]),/Invalid/);
assert.throws(()=>checkClutter(null,[3,1,NaN]),/Invalid/);
// One tight cluster, three well separated towns and an outlying island.
const places=[0,.01,.02,.03,.04,5,10,15,40].map(lon=>({lon,lat:0}));
const chosen=closeUps(places);
assert.deepEqual(chosen.map(s=>s.lon).sort((a,b)=>a-b),[.02,5,10,15,40]);
assert.equal(places[0].lon,0);
console.log('Clutter sampling, exclusions, close-ups and contrast limits passed');

const checkRiverInk=new Function(fs.readFileSync('tests/river-ink.js','utf8')+';return checkRiverInk')();
const sites=[[1,0],[2,0],[3,0]],limits={maxJump:.2};
const coverage=(sample,options=limits)=>checkRiverInk(sites,[1,1.1,1],sample,options);
assert.equal(coverage(z=>z).peak,1.1);
assert.throws(()=>coverage(()=>0),/peak/);
assert.throws(()=>coverage((z,x)=>x===2?4*z:1),/rose/);
assert.throws(()=>coverage(()=>2,{...limits,maxPeak:1}),/peak/);
// A local change on reversal can leave the survey median unchanged.
let visit=0;
assert.throws(()=>coverage((z,x)=>x===1?++visit:5,{...limits,median:v=>v[1]}),/reversal/);
console.log('Local river coverage, peak and reversal checks passed');

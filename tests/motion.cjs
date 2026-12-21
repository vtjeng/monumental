// Emulate a slow worker so wheel reversals, stale replies, lost workers
// and the local rendering path can be checked without clock assumptions.
const assert=require('node:assert/strict'),fs=require('node:fs');
const src=fs.readFileSync('shared/gestures.js','utf8')+'\n'+['map','atlas'].map(name=>{
 const s=fs.readFileSync('india/'+name+'.js','utf8');
 return name==='map'?s.slice(0,s.indexOf('function queueDraw')):s.slice(0,s.indexOf('function findPlace('))
}).join('\n');
function check(){
 w=1000;h=900;dpr=2;base=28;readyToPrint=true;
 const worker=inkWorker;
 function receive(){
  const image={close(){this.closed=true}};
  worker.onmessage({data:image});
  assert(image.closed)
 }
 worker.onmessage({data:'ready'});
 const centre=centreLon();
 zoomTo(2,320,376);
 assert.equal(worker.sent.length,1);
 assert.equal(level,1);
 const now=performance.now();
 for(let i=1;i<=4;i++)tick(now+i*16);
 assert.equal(worker.sent.length,1);
 zoomTo(1,320,376);
 tick(now+700);
 assert.equal(requestedView().z,1);
 receive();receive();
 assert.equal(level,1);
 assert.equal(cx,centre);
 assert.equal(cy,21.45);
 assert.equal(worker.sent.length,2);
 // Clicking a pin interrupts even the last in-flight frame.
 zoomTo(4);tick(now+1500);
 stopMotion();
 const presented=draws.length;
 receive();assert.equal(draws.length,presented);
 assert.equal(level,1);
 // Resume while an obsolete image is in flight.
 sendView({x:80,y:24,z:6});stopMotion();
 sendView({x:82,y:22,z:2});
 receive();assert.equal(level,1);
 receive();assert.equal(level,2);
 assert.equal(cx,82);assert.equal(cy,22);
 // Worker failure must still deliver the most recent position.
 sendView({x:82,y:24,z:4});sendView({x:79,y:19,z:8});
 worker.onerror({preventDefault(){}});
 assert.equal(level,8);assert.equal(cx,79);
 assert.equal(inkReady,false);
 sendView({x:78,y:20,z:9});assert.equal(level,9);
 console.log('Wheel reversals, interruptions, bounded queue and local fallback passed');
}
const globals=`
const draws=[];
function draw(){draws.push([cx,cy,level])}
const matchMedia=()=>({matches:false}),requestAnimationFrame=()=>1,cancelAnimationFrame=()=>{};
const sites=[],meridian=82.15;
`;
class FakeWorker{
 sent=[];
 postMessage(msg){this.sent.push(msg)}
 terminate(){}
}
new Function('Worker','OffscreenCanvas','document','assert',globals+src+'\n('+check+')()')(
 FakeWorker,class {},{querySelector:()=>({width:2000,height:1800,getContext:()=>({})})},assert);

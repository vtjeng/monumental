// node tests/density.cjs — Sample the actual pen raster at one CSS pixel
// per pixel. See Barvíř & Voženílek (2020), doi:10.3390/ijgi9120705,
// for edge-based map load. This is a relative contrast measure for our
// linework alone. The shared browser test also includes labels and pins.
const fs=require('node:fs'),assert=require('node:assert/strict');
const src=['geometry','monuments','terrain','map'].map(f=>fs.readFileSync('india/'+f+'.js','utf8')).join('\n');
function measure(){
 const centres=[...sites.map(s=>[s.lon,s.lat]),...cities.slice(0,22).map(c=>c.slice(1,3))].map(p=>conic(...p));
 const N=128;
 for(const base of [12,26,36]){
  console.log('px/degree',base,'zoom  mean  p90');
  let previous=Infinity;
  for(const z of [1,1.25,1.55,1.8,2,2.4,2.8,3.4,4,5,6,8,12]){
   const k=base*z;
   const samples=centres.map(([x,y])=>{
    rasterInk(N,N,1,N/2-x*k*.93,N/2+y*k,k,z);
    return tileContrast(inkImage.data,N,N)[1]
   }).sort((a,b)=>a-b);
   const mean=samples.reduce((a,b)=>a+b)/samples.length,p90=samples[Math.floor(.9*samples.length)];
   console.log(z,mean.toFixed(3),p90.toFixed(3));
   assert(mean<=previous*1.01,'Line contrast rose at '+base+' px/degree, '+z+'×');
   previous=mean
  }
 }
}
const canvas={getContext:()=>({createImageData:(w,h)=>({width:w,height:h,data:new Uint8ClampedArray(w*h*4)}),putImageData(){}})};
new Function('document','Path2D','assert',fs.readFileSync('tests/clutter.js','utf8')+src+'\n('+measure+')()')(
 {querySelector:()=>canvas,createElement:()=>canvas},class {moveTo(){}lineTo(){}closePath(){}},assert);

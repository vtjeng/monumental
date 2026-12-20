// node tests/density.cjs — Sample the actual pen raster at one CSS pixel
// per pixel. See Barvíř & Voženílek (2020), doi:10.3390/ijgi9120705,
// for edge-based map load. This is a relative contrast measure for our
// linework alone. The browser test in bench.html?clutter includes labels.
const fs=require('node:fs'),assert=require('node:assert/strict');
const src=['geometry','monuments','terrain','map'].map(f=>fs.readFileSync('india/'+f+'.js','utf8')).join('\n');
function measure(){
 const centres=[...sites.map(s=>[s.lon,s.lat]),...cities.slice(0,22).map(c=>c.slice(1,3))].map(p=>conic(...p));
 const N=128,grey=new Float32Array(N*N);
 function edges(data){
  // Mean absolute luminance difference of horizontal and vertical neighbours,
  // as a percentage of black-to-white contrast. Place the lines on white.
  let sum=0;
  for(let i=0,j=0;i<grey.length;i++,j+=4){
   const luma=.2126*data[j]+.7152*data[j+1]+.0722*data[j+2];
   grey[i]=(255-luma)*data[j+3]/(255*255);
   if(i>=N)sum+=Math.abs(grey[i]-grey[i-N]);
   if(i%N)sum+=Math.abs(grey[i]-grey[i-1])
  }
  return 100*sum/(2*N*(N-1))
 }
 for(const base of [12,26,36]){
  console.log('px/degree',base,'zoom  mean  p90');
  let previous=Infinity;
  for(const z of [1,1.25,1.55,1.8,2,2.4,2.8,3.4,4,5,6,8,12]){
   const k=base*z;
   const samples=centres.map(([x,y])=>{
    rasterInk(N,N,1,N/2-x*k*.93,N/2+y*k,k,z);
    return edges(inkImage.data)
   }).sort((a,b)=>a-b);
   const mean=samples.reduce((a,b)=>a+b)/samples.length,p90=samples[Math.floor(.9*samples.length)];
   console.log(z,mean.toFixed(3),p90.toFixed(3));
   assert(mean<=previous*1.01,'Line contrast rose at '+base+' px/degree, '+z+'×');
   previous=mean
  }
 }
}
const canvas={getContext:()=>({createImageData:(w,h)=>({width:w,height:h,data:new Uint8ClampedArray(w*h*4)}),putImageData(){}})};
new Function('document','Path2D','assert',src+'\n('+measure+')()')(
 {querySelector:()=>canvas,createElement:()=>canvas},class {moveTo(){}lineTo(){}closePath(){}},assert);

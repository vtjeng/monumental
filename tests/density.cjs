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
// A border and a late tributary share the same centreline. Use a
// stronger red stroke underneath the plate's fine river pen.
function borderRiver(){
 const all=penPaths();
 const red=new Uint32Array(Uint8Array.of(145,60,30,0).buffer)[0];
 const border={colour:red,width:1,alpha:230,startZoom:0,network:''};
 const channel=all.find(layer=>layer.network==='river'&&layer.startZoom>0);
 const path=new Float32Array([-20,0,20,0]);
 const stroke={left:-20,right:20,top:0,bottom:0,offsets:penScales.map(()=>0),limit:penScales.map(()=>4)};
 const edge={...border,...stroke},water={...channel,...stroke,startZoom:2};
 function print(layers,detail){
  strokes=layers;
  strokes.pathsAt=penScales.map(()=>path);
  // Hold the geometry still while the tributary fades into view.
  rasterInk(9,9,1,4.5,4.5,180,detail);
  const centre=4*(4*9+4);
  return [...inkImage.data.slice(centre,centre+4)]
 }
 const dry=print([edge],1);
 const wet=print([edge,water],10);
 assert(wet[2]>wet[0],'border conceals the river');
 assert.equal(wet[3],dry[3],'overlap adds an extra dark stroke');
 assert.deepEqual(print([edge,water,water],10),wet,'repeated samples darken the join');
 const weak={...water,alpha:water.alpha/2};
 assert.deepEqual(print([edge,weak,water],10),wet);
 assert.deepEqual(print([edge,water,weak],10),wet);
 const middle=print([edge,water],3);
 assert(middle[2]>dry[2]&&middle[2]<wet[2],'abrupt river reveal on a border');
 assert.deepEqual(print([edge,water],1),dry);
 strokes=all
}
const canvas={getContext:()=>({createImageData:(w,h)=>({width:w,height:h,data:new Uint8ClampedArray(w*h*4)}),putImageData(){}})};
new Function('document','Path2D','assert',fs.readFileSync('tests/clutter.js','utf8')+src+'\n('+borderRiver+')();('+measure+')()')(
 {querySelector:()=>canvas,createElement:()=>canvas},class {moveTo(){}lineTo(){}closePath(){}},assert);

const fs=require('node:fs'),assert=require('node:assert/strict');
const read=file=>fs.readFileSync('japan/'+file,'utf8');
const sites=new Function(read('monuments.js')+'\nreturn sites')();
assert.equal(new Set(sites.map(site=>site.slug)).size,87);
assert.equal(sites.flatMap(site=>site.buildings).length,100);
assert.equal(sites.find(site=>site.jp==='法隆寺').buildings.length,3);
assert.equal(sites.find(site=>site.jp==='東大寺').buildings.length,4);
const photos=new Function(read('photographs.js')+'\nreturn photographs')();
const {complexes,buildingPhotos}=new Function(read('buildings.js')+'\nreturn {complexes,buildingPhotos}')();
function checkPhoto(photo,file){
 assert(photo.author&&photo.license&&photo.width>0&&photo.height>0,file);
 assert.equal(new URL(photo.url).hostname,'commons.wikimedia.org');
 assert.equal(new URL(photo.licenseUrl).hostname,'creativecommons.org');
 for(const dir of ['plates/','plates/small/']){
  const path='japan/'+dir+file+'.webp';
  assert.equal(fs.readFileSync(path).toString('ascii',8,12),'WEBP',path)
 }
}
for(const [id,photo] of Object.entries(buildingPhotos))checkPhoto(photo,'building-'+id);
const drawings=Object.values(complexes).flat().map(item=>item.drawing);
assert.equal(new Set(drawings.map(rect=>rect.slice(0,2).join())).size,drawings.length);
for(const [x,y,w,h] of drawings){
 assert(x>=0&&y>=0&&w>0&&h>0&&x+w<=1280&&y+h<=1280)
}
assert.equal(Object.keys(photos).length,sites.length);
assert.equal(new Set(sites.map(site=>site.drawing.slice(0,2).join())).size,sites.length);
for(const site of sites){
 const [x,y,w,h]=site.drawing;
 assert(x>=0&&y>=0&&w>0&&h>0&&x+w<=2304&&y+h<=2560,site.name);
 assert(photos[site.num].caption,site.name);
 checkPhoto(photos[site.num],'photo-'+site.num);
 if(site.buildings.length>1){
  const items=complexes[site.num];
  assert.equal(items.length,site.buildings.length,site.name);
  assert.equal(new Set(items.map(item=>item.photo)).size,items.length,site.name);
  items.forEach(({photo,label,note,x,y},i)=>{
   const [name,jp]=site.buildings[i];
   assert(name.startsWith(site.name)&&label&&jp.includes(label)&&note,name);
   assert(x>=17&&x<=83&&y>=16&&y<=84,name);
   assert(photo===site.num||buildingPhotos[photo],name)
  })
 }
 assert(site.why&&site.look&&site.why!==site.look,site.name);
 assert.equal(new URL(site.url).protocol,'https:',site.name);
 assert.match(site.slug,/^[a-z0-9-]+$/);
 assert.match(site.jp,/^[ぁ-ヿ一-龯]+$/);
 for(const [name,jp,lat,lon] of site.buildings){
  assert(name&&jp&&lat>24&&lat<42&&lon>126&&lon<143,name)
 }
}
const data=new Function(read('geography.js')+'\nreturn geography')();
// The browser expands the staged coordinate deltas before planning labels.
const {geography:staged,completeLandscape,aroundKyoto}=new Function(read('relief.js')+'\n'+
 fs.readFileSync('public/japan/geography.js','utf8')+'\nreturn {geography,completeLandscape,aroundKyoto}')();
const opening={ridges:staged.ridges,villages:staged.villages};
completeLandscape(JSON.parse(fs.readFileSync('public/japan/districts.json','utf8')));
for(const key of ['ridges','villages']){
 assert(opening[key].length&&opening[key].length<staged[key].length);
 assert.deepEqual(opening[key],staged[key].filter(({lon,lat})=>aroundKyoto(lon,lat)))
}
for(const key of ['shores','lakes','rivers','roads'])assert.deepEqual(staged[key],data[key],key);
// A site can be omitted when no scale clears its neighbours. The remaining
// positions must keep the survey order, which determines the order of ink.
for(const key of ['peaks','ridges','villages']){
 let i=0;
 assert(staged[key].length>0);
 for(const {lon,lat,value,start,clearance,local,drawing} of staged[key]){
  const row=[lon,lat,value];
  while(i<data[key].length&&!data[key][i].every((v,j)=>row[j]===v))i++;
  assert(i<data[key].length,key+' out of order');
  i++;
  assert(start>0&&Math.round(start*1000)/1000===start);
  if(key==='villages')assert(Number.isSafeInteger(drawing)&&drawing>=0);
  else{
   assert.equal(local,key==='ridges');
   assert(clearance>0&&Math.round(clearance*1000)/1000===clearance)
  }
 }
}
// Use the production winding rule, including islands inside lakes.
const {index}=require('./map-paths.js');
const paths=lines=>lines.map(points=>({points}));
const land=index(paths(data.shores),0),water=index(paths(data.lakes),0);
for(const {name,lon,lat} of sites){
 assert.equal(land(lon,lat).inside.size%2,1,name+' offshore');
 assert.equal(water(lon,lat).inside.size%2,0,name+' in a lake')
}
const temple=sites.find(s=>s.slug==='hogon-ji');
const island=index(paths([data.lakes[data.chikubu]]),0);
assert(island(temple.lon,temple.lat).inside.size,'Missing Chikubu Island');
const bridge=sites.find(s=>s.slug==='megane-bridge');
const river=index(paths(data.rivers),.0002,false);
const [nakashima]=river(bridge.lon,bridge.lat).touching;
assert(nakashima,'Missing river at Megane Bridge');
// The hand-drawn bay must still meet the Nakashima at its surveyed mouth.
assert(land(...nakashima.points.slice(-2)).touching.size,'River detached from Nagasaki Bay');
assert(data.peaks.every(p=>p[2]>0&&p[2]<=3776));
for(const ring of data.shores)assert.deepEqual(ring.slice(0,2),ring.slice(-2));
// A post stands on a north–south road. The preferred column starts
// beyond a narrow inlet and would cross both banks on the way in.
const postNames=new Function('geography',fs.readFileSync('shared/zoom.js','utf8')+
 '\nconst east=1,maxScale=115000,h=800,towns=[];\n'+read('layout.js')+
 '\nreturn planNames([],false).names');
const plain={roads:[[0,-.2,0,.2]],rivers:[],posts:[[0,0,'宿場']],shores:[],lakes:[]};
const [original]=postNames(plain);
const inlet=[.03,-.2,.05,-.2,.05,.2,.03,.2,.03,-.2];
assert(original.dx/original.start>.05);
for(const layer of ['lakes','shores']){
 const [beside]=postNames({...plain,[layer]:[inlet]});
 assert.equal(beside.start,original.start,'A bank delayed the post name');
 assert(beside.dx<0,'The post name crosses an inlet during zoom')
}
// Two route records flank the river at Matsumoto. Keep one inscription
// there, but preserve a distant namesake and nearby different names.
const matsumoto=data.posts.filter(p=>p[2]==='松本');
const posts=[...matsumoto,[138,36,'松本'],[137.97,36.23,'別町']];
const labels=postNames({...plain,roads:[],posts});
assert.deepEqual(labels.map(p=>p.name),['松本','松本','別町']);
assert.equal(labels[1].lon,138);
assert(data.roads.some(line=>line.some((x,i)=>i%2===0&&Math.abs(x-135.7718)<.001&&Math.abs(line[i+1]-35.009)<.001)),'Tōkaidō reaches Sanjō Bridge');
// The San’indō and Saigoku Kaidō meet north of Tō-ji. Keep
// the slight bends on both approaches, even along the city grid.
const junction=data.roads.filter(line=>line.at(-2)===135.74926&&line.at(-1)===34.98917);
assert.equal(junction.length,2);
for(const [lon,lat] of [[135.73322,34.9892],[135.74933,34.98338]]){
 assert(junction.some(line=>line.some((x,i)=>i%2===0&&x===lon&&line[i+1]===lat)),
  'Lost a turn near Tō-ji')
}
// Sample national, regional and district scales. Both networks should
// continue to gain detail as the reader closes in on individual sites.
for(const key of ['river','road']){
 const starts=data[key+'Starts'];
 assert.ok(starts,key+' needs a reveal scale per stroke');
 assert.equal(starts.length,data[key+'s'].length);
 assert(starts.every(z=>Number.isFinite(z)&&z>=0));
 let visible=0;
 for(const scale of [40,140,500,1500,6000]){
  const count=starts.filter(start=>start<scale).length;
  assert(count>visible,key+' needs new detail by '+scale+' px/degree');
  visible=count
 }
 assert.equal(visible,starts.length)
}
console.log('Japan sites, drawings, photographs, structures, geography and progressive river and road detail passed');

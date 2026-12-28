import { readFileSync,writeFileSync } from 'node:fs';
import { coordinate,packLine,unpackLine } from './coordinates.mjs';

// Plan the whole country once. Only clearance against the current selection
// of labels depends on the reader's filters or the size of the map.
function planLandscape(geography,{box,brush,clearPasses,clearBanks,maxScale,reservations,
 ridgeProfile,reliefScale,villageCount,villageStart,ridgeStart}){
 const smallestProfile=.62;
 const mountains=reservations(.08,maxScale),houses=reservations(.07,maxScale);
 const peaks=[],ridges=[],villages=[];
 function profile(lon,lat,value,local){
  const {size,height,reach,extent}=ridgeProfile(lon,lat,value,local);
  const spot=box(lon,lat,.45*size,height*.8);
  const first=local?ridgeStart:Math.max(32,220000/value);
  // Include the pine tips, the rear peak and room for the widest pen.
  const margin=14/smallestProfile;
  const half=reach+margin;
  const clearance=clearPasses(lon,lat,half,half,.26*height+margin,1.26*height+margin,
   first,maxScale/smallestProfile);
  if(!Number.isFinite(clearance))return;
  const start=mountains.clearFrom(spot,Math.max(first,smallestProfile*clearance));
  if(start>=maxScale)return;
  mountains.reserve(spot,start);
  (local?ridges:peaks).push([lon,lat,value,scaleCode(start),scaleCode(clearance)]);
  // Villages use unscaled camera coordinates. Protect the ridge from
  // the earliest scale at which both drawings might be visible.
  houses.reserve(extent,Math.max(villageStart,start*reliefScale(villageStart)))
 }
 for(const [lon,lat,value] of geography.peaks)profile(lon,lat,value,false);
 for(const [lon,lat,value] of geography.ridges)profile(lon,lat,value,true);
 // Choose a drawing once, on the whole sheet. Keep identical rooflines
 // apart at the first scale where both villages can be seen.
 const copies=Array.from({length:villageCount},()=>reservations(.2,maxScale));
 for(const [lon,lat] of geography.villages){
  const place=box(lon,lat,27,19);
  // The widest village spans 48 pixels at full scale. Keep room
  // for the wash and the wandering edge of the road or river.
  const inland=clearBanks(lon,lat,34,34,20,20,villageStart);
  if(inland>=maxScale)continue;
  const clear=clearPasses(lon,lat,40,40,19,19,inland);
  if(clear>=maxScale)continue;
  const start=houses.clearFrom(place,clear);
  if(start>=maxScale)continue;
  houses.reserve(place,start);
  const nearby=box(lon,lat,70,52);
  const random=brush(Math.round(lon*1e5+lat*1e6));
  const first=Math.floor(random()*villageCount);
  let drawing;
  for(let i=0;i<villageCount;i++){
   drawing=(first+i)%villageCount;
   if(copies[drawing].clearFrom(nearby,start)===start)break
  }
  copies[drawing].reserve(nearby,start);
  villages.push([lon,lat,scaleCode(start),drawing])
 }
 return {peaks,ridges,villages}
}

// Encode only after planning at full precision. Round up so a drawing
// never appears before it clears its neighbours. Units are .001 px/degree.
function scaleCode(value){return Math.ceil(value*1000)}

// Group neighbouring coordinates and repeated zoom thresholds together.
function columns(rows){
 const result=rows[0].map(()=>[]),last=[0,0];
 for(const row of rows){
  for(let i=0;i<2;i++){
   const n=coordinate(row[i],1e5);
   result[i].push(n-last[i]);
   last[i]=n
  }
  for(let i=2;i<row.length;i++)result[i].push(row[i])
 }
 return result
}

export function prepareJapan(){
 const read=path=>readFileSync(path,'utf8');
 const geography=JSON.parse(read('japan/geography.js').replace(/^const geography=/,'').trim().replace(/;$/,''));
 const helpers=new Function('geography',[
  read('shared/zoom.js'),read('japan/relief.js'),read('japan/layout.js'),
  'return {aroundKyoto,box,brush,clearPasses,clearBanks,maxScale,reservations,ridgeProfile,reliefScale,villageCount,villageStart,ridgeStart}'
 ].join('\n'))(geography);
 Object.assign(geography,planLandscape(geography,helpers));
 // Coordinates have five decimal places. Store exact integer steps along
 // each path to offset the extra landscape data without losing detail.
 for(const key of ['shores','lakes','rivers','roads']){
  geography[key]=geography[key].map(line=>packLine(line,1e5))
 }
 // The opening sheet needs the country's peaks but only Kyoto's local
 // detail. Keep a bit per row to restore the original painting order.
 geography.peaks=columns(geography.peaks);
 const districts={};
 for(const key of ['ridges','villages']){
  const local=[],other=[];
  let order='';
  for(const row of geography[key]){
   const near=helpers.aroundKyoto(row[0],row[1]);
   (near?local:other).push(row);
   order+=near?'1':'0'
  }
  geography[key]=columns(local);
  districts[key]=[order,columns(other)]
 }
 writeFileSync('public/japan/districts.json',JSON.stringify(districts));
 writeFileSync('public/japan/geography.js',`const geography=${JSON.stringify(geography)};
// Decode straight into the records the map indexes. Keep the existing
// profiles of mountains around Kyoto when the rest of the survey arrives.
function unpackTerrain(key,[dx,dy,a,b,c]){
 let x=0,y=0;
 return dx.map((step,i)=>{
  const lon=(x+=step)/1e5,lat=(y+=dy[i])/1e5;
  if(key==='villages')return {lon,lat,start:a[i]/1000,drawing:b[i]};
  return {lon,lat,value:a[i],local:key==='ridges',start:b[i]/1000,clearance:c[i]/1000}
 })
}
for(const key of ['peaks','ridges','villages'])geography[key]=unpackTerrain(key,geography[key]);
function completeLandscape(districts){
 for(const key of ['ridges','villages']){
  const [order,columns]=districts[key];
  const local=geography[key],other=unpackTerrain(key,columns);
  let i=0,j=0;
  geography[key]=Array.from(order,bit=>bit==='1'?local[i++]:other[j++])
 }
}
${unpackLine}
for(const key of ['shores','lakes','rivers','roads']){
 geography[key]=geography[key].map(line=>unpackLine(line,1e5))
}
`)
}

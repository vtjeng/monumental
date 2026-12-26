// Run from the root with unzip -p ID.zip ID.txt | node tools/chart-landmarks.cjs
// To survey just the existing hill sample, run node tools/chart-landmarks.cjs --survey-hills.
// Set PYTHON to the interpreter used for archipelago.py and pass the survey folder as the last argument.
// https://download.geonames.org/export/dump/ID.zip, SHA-256
// 6b95f23b4dd62930595d9dfe46e874845878a66929ff6e331cf65db0989238c5
// A point gives a location, never the extent of a lake, wood or reef.
const fs=require('node:fs'),readline=require('node:readline');
const {drawing,index}=require('../tests/map-paths.js');
const map=drawing('indonesia',require('./volumes.json').indonesia,'.');
const land=index(map.home.map(points=>({points})),.0015);
// Harbours verified against the detailed shore can sit close to a quay.
// Bima retains its GeoNames position. Use Lampung's port plan for Kota
// Agung (104°37′13″E, 5°30′01″S), where the gazetteer marks the quay.
// https://jdih.setwan-dprd.lampungprov.go.id/web/document/attachment/201810001.pdf#page=88
const harbours=new Map([[7587043,[118.7129,-8.4477]],[13561167,[104.6203,-5.5003]]]);
const lakes=index(map.lakes,0);
const sites=new Function(fs.readFileSync('indonesia/monuments.js','utf8')+';return sites')();
const {peaks,towns}=new Function(fs.readFileSync('indonesia/detail.js','utf8')+
 ';return {peaks:detailPeaks,towns:detailTowns}')();

// Keep the chart's marine and inland vocabulary distinct. Roadsteads
// are anchorages. Shoals need not be reefs, so keep only recorded reefs.
const features={
 anchorage:['ANCH','RDST','HBR'],reef:['RF'],falls:['FLLS'],cave:['CAVE'],
 marsh:['WTLD','MRSH','SWMP'],wood:['FRST'],lake:['LK','RSV'],mountain:['HLL','MT'],
 bay:['BAY'],island:['ISL']
};
// Several small islands merge with a larger neighbour on this chart.
// Only label islands matched individually to a distinct drawn outline.
// GeoNames IDs distinguish islands with the same name.
const islands=new Set([
 1651882,1651529,1650891,1650851, // Adonara, Ambon, Babar, Bacan
 1650312,1649884,1649280,1649167, // Bangka, Batam, Belitung, Bengkalis
 1648843,1648710,1647546,1647496, // Biak, Bintan, Buru, Buton
 1644363,1643476,1642299,1642006, // Gebe, Halmahera, Kabaena, Kaledupa
 1641508,1641376,1641096,1639691, // Kangean, Karakelang, Karimun Besar, Komodo
 1637607,1636360,1636199,1634310, // Lingga, Mangole, Mapur, Natuna Besar
 1214404,1633826,1633695,1633320, // Nias, Numfoor, Obi, Pagai Selatan
 1633319,1632538,6983690,1629732, // Pagai Utara, Pantar, Peling, Rempang
 1629622,2056960,1629403,1629124, // Rinca, Roti, Rupat, Salawati
 1628857,1628821,1628681,1213862, // Sanana, Sangeang, Saparua, Siberut
 1213749,1626187,1625428,1624724, // Simeulue, Sumbawa, Taliabu, Tarakan
 1622356,1621333,1621259, // Waigeo, Wawonii, Yamdena
]);
const kinds=new Map(Object.entries(features).flatMap(([kind,codes])=>codes.map(code=>[code,kind])));
const order=Object.keys(features);
const distance=(x,y,u,v)=>111*Math.hypot(x-u,y-v);
// Distances are approximate kilometres. Preserve pairs of neighbouring
// lakes at close range while giving the more numerous hills wider spacing.
const spacing={island:24,bay:24,mountain:18};
const grid=new Map();
const localTowns=new Map();
for(const [,x,y] of towns){
 const key=Math.floor(x*4)*1024+Math.floor(y*4);
 if(!localTowns.has(key))localTowns.set(key,[]);
 localTowns.get(key).push([x,y])
}
function nearTown(x,y){
 const i=Math.floor(4*x),j=Math.floor(4*y);
 for(let a=i-1;a<=i+1;a++)for(let b=j-1;b<=j+1;b++){
  if(localTowns.get(a*1024+b)?.some(([u,v])=>distance(x,y,u,v)<5))return true
 }
 return false
}
function admit(name,x,y,kind,local){
 // A quarter degree spans more than the widest exclusion radius.
 const i=Math.floor(4*x),j=Math.floor(4*y);
 for(let a=i-1;a<=i+1;a++)for(let b=j-1;b<=j+1;b++){
  for(const [other,u,v,k] of grid.get(a*1024+b)||[]){
   let gap=k===kind?(spacing[kind]??12):4;
   if(local)gap=k===kind&&kind==='mountain'?7:2.5;
   if(name===other)gap=25;
   if(distance(x,y,u,v)<gap)return false
  }
 }
 const key=i*1024+j;
 if(!grid.has(key))grid.set(key,[]);
 grid.get(key).push([name,x,y,kind]);
 return true
}

function surveyHills(candidates){
 const {execFileSync}=require('node:child_process');
 const input=candidates.filter(p=>p.kind==='mountain').map(p=>[p.name,p.x,p.y,p.id]);
 const folder=process.argv.slice(2).find(arg=>arg!=='--survey-hills')||'test-results/survey';
 const changes=JSON.parse(execFileSync(process.env.PYTHON||'python3',['tools/hill_positions.py',folder],
  {input:JSON.stringify(input),encoding:'utf8'}));
 for(const p of candidates){
  if(!(p.id in changes))continue;
  const hill=changes[p.id];
  if(hill)[p.name,p.x,p.y,p.id]=hill;
  else p.omit=true
 }
}
function surveySelection(){
 // Retain the chosen spacing and reveal order when only the survey changes.
 const groups=new Function(fs.readFileSync('indonesia/landmarks.js','utf8')+
  ';return [chartLandmarks,localLandmarks]')().map(rows=>
   rows.map(([name,x,y,kind,id])=>({name,x,y,kind,id})));
 surveyHills(groups.flat());
 write(...groups.map(group=>group.filter(p=>!p.omit).map(p=>[p.name,p.x,p.y,p.kind,p.id])))
}

async function build(){
 const candidates=[];
 for await(const line of readline.createInterface({input:process.stdin})){
  const [id,label,,aliases,lat,lon,,code,country]=line.split('\t');
  const kind=kinds.get(code);
  if(!kind||country!=='ID')continue;
  const name=label.normalize('NFC').trim().replace(/\s+/g,' ');
  if(name.length>24||name.length<3||/[0-9<>]/.test(name))continue;
  // An English "Road" in this extract denotes a roadstead.
  if(kind==='anchorage'&&/\bRoad\b/.test(name))continue;
  if(kind==='bay'&&!name.startsWith('Teluk '))continue;
  if(kind==='island'&&!islands.has(+id))continue;
  if(kind==='reef'&&name.startsWith('Pulau '))continue;
  const [x,y]=harbours.get(+id)||[+Number(lon).toFixed(4),+Number(lat).toFixed(4)];
  candidates.push({name,x,y,kind,id:+id,aliases:aliases.split(',').length})
 }
 // Sort on the original source IDs. Reconcile before the land test so
 // a more accurate coastline cannot exclude a recoverable name.
 candidates.sort((a,b)=>order.indexOf(a.kind)-order.indexOf(b.kind)||b.aliases-a.aliases||a.id-b.id);
 surveyHills(candidates);
 const rows=[],later=[];
 for(const {name,x,y,kind,id,omit} of candidates){
  if(omit)continue;
  // Skip places already identified by a pin or a summit profile.
  if(sites.some(s=>distance(x,y,s.lon,s.lat)<.5))continue;
  const hill=kind==='mountain';
  const stem=name.replace(/^(Gunung|Mount) /,'');
  if(hill&&peaks.some(([label,u,v])=>distance(x,y,u,v)<(stem===label?25:2.5)))continue;
  const marine=kind==='reef'||kind==='anchorage'||kind==='bay';
  const {inside,touching}=land(x,-y);
  // Never shift a point to fit a generalised coastline.
  if(touching.size&&!harbours.has(id)||Boolean(inside.size%2)===marine)continue;
  if(kind!=='lake'&&lakes(x,-y).inside.size%2)continue;
  const nearPeak=hill&&peaks.some(([,u,v])=>distance(x,y,u,v)<6);
  if(!nearPeak&&admit(name,x,y,kind,false))rows.push([name,x,y,kind,id]);
  else if(kind==='lake'||kind==='marsh'||hill&&nearTown(x,y))later.push([name,x,y,kind,id])
 }
 // At the last scales add smaller groups of waters and hills near towns.
 const nearby=later.filter(([name,x,y,kind])=>admit(name,x,y,kind,true));
 write(rows,nearby)
}

function write(rows,nearby){
 console.log('local',nearby.length);
 for(const kind of order){
  const n=rows.filter(row=>row[3]===kind).length;
  if(kind==='island'&&n!==islands.size)throw Error('Review unmatched islands');
  if(!n)throw Error('No '+kind+' records in input');
  console.log(kind,n)
 }
 fs.writeFileSync('indonesia/landmarks.js',
  '// Selected and rounded by tools/chart-landmarks.cjs from GeoNames ID (CC BY 4.0).\n'+
  '// https://www.geonames.org/ · https://creativecommons.org/licenses/by/4.0/\n'+
  '// Relief checked against SWBD, ESA WorldCover and EC JRC/Google Global Surface Water.\n'+
  '// BIG Rupabumi Indonesia, https://geoservices.big.go.id/rbi/rest/services/BASEMAP/Rupabumi_Indonesia/MapServer\n'+
  '// Name, longitude, latitude, symbol, GeoNames ID or BIG:layer:object ID.\nconst chartLandmarks=[\n'+
  rows.map(row=>JSON.stringify(row)).join(',\n')+'];\nconst localLandmarks=[\n'+
  nearby.map(row=>JSON.stringify(row)).join(',\n')+'];\n')
}
if(process.argv.includes('--survey-hills'))surveySelection();
else build();

const fs=require('node:fs');

// Closest point on a segment, including isolated vertices.
function nearest(x,y,a,b,u,v){
 const dx=u-a,dy=v-b;
 const t=Math.max(0,Math.min(1,((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy||1)));
 return [a+t*dx,b+t*dy]
}

// Index the drawing in horizontal strips. This keeps both a point-in-polygon
// ray and an endpoint-to-segment distance query local to one strip.
function index(lines,tolerance,polygons=true){
 // Strips 1/40 degree high limit the search even on long lines.
 const strips=new Map(),row=y=>Math.floor(y*40);
 for(const line of lines){
  const q=line.points;
  for(let i=2;i<q.length;i+=2){
   const a=q[i-2],b=q[i-1],u=q[i],v=q[i+1];
   const edge={a,b,u,v,line};
   for(let j=row(Math.min(b,v)-tolerance);j<=row(Math.max(b,v)+tolerance);j++){
    if(!strips.has(j))strips.set(j,[]);
    strips.get(j).push(edge)
   }
  }
 }
 return (x,y,contact)=>{
  const touching=new Set(),inside=new Set();
  for(const {a,b,u,v,line} of strips.get(row(y))||[]){
   if(polygons&&(b>y)!==(v>y)&&x<a+(y-b)*(u-a)/(v-b)){
    if(!inside.delete(line))inside.add(line)
   }
   if(x<Math.min(a,u)-tolerance||x>Math.max(a,u)+tolerance)continue;
   const [px,py]=nearest(x,y,a,b,u,v);
   const gap=Math.hypot(x-px,y-py);
   if(gap<=tolerance){
    touching.add(line);
    if(contact)contact(line,gap,px,py)
   }
  }
  return {touching,inside}
 }
}

// Rejoin consecutive pieces before testing individual islands for containment.
function outlines(paths){
 const rings=[];
 for(const piece of paths){
  const last=rings.at(-1)?.points;
  const open=last&&(last.at(-2)!==last[0]||last.at(-1)!==last[1]);
  if(open&&last.at(-2)===piece[0]&&last.at(-1)===piece[1])
   last.push(...piece.slice(2));
  else rings.push({points:[...piece]})
 }
 return rings
}

// Only a source endpoint can establish a river junction. Reassemble the
// rendering chunks first and check the pen meets exactly at each seam.
function riverReaches(lines){
 const reaches=[];
 for(const {points,start,continuation} of lines){
  if(!continuation){
   reaches.push({points:[...points],start});
   continue
  }
  const last=reaches.at(-1);
  if(!last||last.start!==start||last.points.at(-2)!==points[0]||last.points.at(-1)!==points[1])
   throw Error('Broken river at a drawing seam');
  last.points.push(...points.slice(2))
 }
 return reaches
}

// Collect the paths from the production decoders, after smoothing,
// omission of unplotted reaches and assignment of reveal scales.
function drawing(volume,{mapData,networks},root='public'){
 return checkNetworks(decode(volume,mapData,root),networks)
}

// The registry protects against losing an entire network. Always inspect
// other modes too, so adding a layer never requires a second test.
function checkNetworks(map,expected=[]){
 const routes=Object.fromEntries(Object.entries(map.routes).filter(([,lines])=>lines.length));
 for(const name of expected){
  if(!(name==='rivers'?map.rivers.length:routes[name]?.length))
   throw Error('Missing strokes for '+name)
 }
 return {...map,routes}
}

function decode(volume,mapData,root){
 const read=file=>fs.readFileSync(root+'/'+volume+'/'+file,'utf8');
 const html=read('index.html');
 if(html.includes('"layout.js"')){
  const {shores,lakes,rivers,roads,posts,peaks,roadStarts,riverStarts}=new Function(read(mapData)+';return geography')();
  const {sites,towns}=new Function(read('monuments.js')+';return {sites,towns}')();
  // Post towns mark historic stopping places. Keep them in the border
  // check without treating a modern namesake as a replacement anchor.
  const settlements=[
   ...towns.map(([x,y,name])=>[name,x,y,'town']),
   ...posts.map(([x,y,name])=>[name,x,y,'historic post town'])
  ];
  const lines=(paths,starts)=>paths.map((points,i)=>({points,start:starts?starts[i]:0}));
  return {
   tolerance:1/115000,units:'px/degree',home:shores,shores,
   lakes:lines(lakes),rivers:lines(rivers,riverStarts),routes:{roads:lines(roads,roadStarts)},
   project:(x,y)=>[x,y],lonlat:(x,y)=>[x,y],
   nationalTowns:()=>settlements,
   places:()=>[...sites.map(s=>[s.name,s.lon,s.lat,'monument']),
    ...settlements,
    ...peaks.map(({lon,lat})=>['Summit',lon,lat,'peak'])]
  }
 }
 if(html.includes('"terrain.js"')){
  // The plate stores projected millidegrees. Use the same horizontal
  // compression as the pen. Allow one unit of rounding in the source.
  const places=localTowns=>require('../tools/india-places.cjs')(read,localTowns);
  return new Function('Path2D','document','places','villages',read(mapData)+'\n'+read('terrain.js')+'\n'+read('districts.js')+`
   const localTowns=unpackPlaces(villages);
   function lines(path){
    return segments.get(path).map(({points})=>Array.from(points,(v,i)=>(i%2?v:v*.93)/1000))
   }
   return {
    tolerance:.001,units:'zoom',
    project(lon,lat){const [x,y]=conic(lon,lat);return [x*.93,y]},
    places:()=>places(localTowns),
    nationalTowns:()=>localTowns,
    routes:{
     roads:roadLines.map(([rank,places])=>{
      const points=[];
      for(let i=0;i<places.length;i+=2){
       const [x,y]=conic(places[i],places[i+1]);
       points.push(x*.93,y)
      }
      return {points,start:roadStarts[rank]}
     }),
     railways:rails.flatMap((path,i)=>lines(path).map(points=>({points,start:railStarts[i]}))).filter(l=>l.points.length>=4)
    },
    shores:lines(land),home:lines(frontier),
    boundaries:()=>Object.fromEntries([['neighbours',lines(adjacent)],...outlines.map(([name,path])=>[name,lines(path)])]),
    *simplifications(){
     for(const [name,path] of [['land',land],['water',lakes],['territory',frontier],['neighbours',adjacent],...outlines]){
      for(const {points,flags} of segments.get(path)){
       for(let tier=0;tier<geometry.scales.length;tier++){
        let stroke=[];
        for(let j=0;j<flags.length;j++){
         if(flags[j]&1){
          if(stroke.length>=8)yield {name,tier,points:stroke};
          stroke=[]
         }
         if((flags[j]>>1)<=tier)stroke.push(.93*points[2*j]/1000,points[2*j+1]/1000)
        }
        if(stroke.length>=8)yield {name,tier,points:stroke}
       }
      }
     }
    },
    lakes:lines(lakes).map(points=>({points,start:0})),
    // A lone survey point with no line segment makes no mark.
    rivers:water.flatMap((path,rank)=>lines(path).map((points,i)=>({
     points,start:rank===3?geometry.fineRiverStarts[i]:0
    }))).filter(line=>line.points.length>=4),
    lonlat(x,y){
     const dx=x-meridian*.93,dy=apex-y;
     return [meridian+Math.atan2(dx,dy)/rad/cone,apex-Math.hypot(dx,dy)]
    }
   }
  `)(class {moveTo(){} lineTo(){}},{},places,JSON.parse(read('villages.json')))
 }
 if(!html.includes('"linework.js"'))throw Error(volume+': connect this renderer to the network checks');
 class Path{
  points=[];
  moveTo(x,y){this.points.push(x,y)}
  lineTo(x,y){this.points.push(x,y)}
  quadraticCurveTo(x,y,u,v){
   const a=this.points.at(-2),b=this.points.at(-1);
   // Four chords keep the error of a .002 degree bend below one
   // pixel even at 6,000 pixels per degree.
   for(let i=1;i<=4;i++){
    const t=i/4,s=1-t;
    this.points.push(s*s*a+2*t*s*x+t*t*u,s*s*b+2*t*s*y+t*t*v)
   }
  }
 }
 const paper=read('manuscript.js');
 const source=[read(mapData),read('river-links.js'),read('river-banks.js'),
  paper.slice(0,paper.indexOf('function parchment')),paper.slice(paper.indexOf('const shorePen=')),read('linework.js')];
 // Read the point layers only for the place audit. The landmark generator
 // also decodes the coast, before it can write landmarks.js.
 const nationalTowns=()=>new Function(read('detail.js')+';return detailTowns')();
 const places=()=>new Function(read('monuments.js')+'\n'+read('detail.js')+'\n'+read('landmarks.js')+`
  // The gazetteer extends beyond the survey clipped in archipelago.py.
  const inSheet=cities.filter(([,x,y])=>x>=82&&x<=156&&y>=-24&&y<=21);
  return [...sites.map(s=>[s.name,s.lon,s.lat,'monument']),
   ...neighbouringTemples.map(([name,x,y])=>[name,x,y,'temple']),
   ...[...inSheet,...detailTowns].map(([name,x,y])=>[name,x,y,'town']),
   ...detailPeaks.map(([name,x,y])=>[name,x,y,'peak']),...chartLandmarks,...localLandmarks]
 `)();
 return new Function('Path2D','places','nationalTowns','joinRings','riverReaches',source.join('\n')+`
  const lines=i=>paths[i].map(({p,start,continuation})=>({points:p.points,start,continuation}));
  return {
   tolerance:1/5000,units:'px/degree',
   project:(x,y)=>[x,-y],
   places,nationalTowns,
   routes:{roads:Object.keys(roadStarts).flatMap(i=>lines(i).map(({points})=>({points,start:roadStarts[i]})))},
   *simplifications(){
    for(let tier=2;tier<=128;tier*=2){
     for(const layer of [paths[0],paths[1]]){
      for(const {points} of joinRings(layer.map(line=>atScale(line,tier).p.points)))
       yield {name:'land',tier,points}
     }
    }
   },
   home:paths[1].map(line=>line.p.points),
   shores:[...paths[0],...paths[1]].map(line=>line.p.points),
   lakes:lines(6).flatMap((body,i)=>[body,...(paths[6][i].islands||[]).map(ring=>({
    points:ring.map(n=>n/100000),start:body.start
   }))]),rivers:[...riverReaches(lines(2)),...riverReaches(lines(4))],
   lonlat:(x,y)=>[x,-y]
  }
 `)(Path,places,nationalTowns,outlines,riverReaches)
}


// Proximity alone cannot tell a missed junction from a real terminus
// or an overpass. A connector that arrives late is visible in the data.
function needsReview(kind,gap){
 return kind==='route'&&['near','past'].includes(gap.split(' ')[2])
}

// The strict audit includes every finding. The normal suite compares
// individual locations so fixing one cannot mask a new break elsewhere.
function checkGaps(kind,csv,current,report){
 const strict=process.argv.includes('--strict');
 const file='tests/known-'+kind+'-gaps.txt';
 const known=fs.readFileSync(file,'utf8').split('\n').filter(s=>s&&!s.startsWith('#'));
 const remaining=new Set(known),unexpected=[];
 for(const gap of current)if(!remaining.delete(gap))unexpected.push(gap);
 if(strict||unexpected.length||remaining.size||kind==='route'){
  fs.mkdirSync('test-results',{recursive:true});
  fs.writeFileSync(csv,report.join('\n')+'\n');
  for(const gap of unexpected.slice(0,5))console.error('Unrecognised '+kind+' gap:',gap);
  if(remaining.size)console.error('Review resolved or changed gaps:',[...remaining][0]);
  if(current.length||remaining.size)console.log('See '+csv+' for the locations.')
 }
 if(strict&&current.length)throw Error(current.length+' unresolved '+kind+' checks');
 const errors=unexpected.filter(gap=>!needsReview(kind,gap));
 const stale=[...remaining].filter(gap=>!needsReview(kind,gap));
 if(unexpected.length>errors.length)
  console.warn('::warning::Check '+(unexpected.length-errors.length)+' possible junctions against the source in '+csv);
 if(errors.length||stale.length)throw Error(errors.length+' new and '+stale.length+' stale '+kind+' gaps')
}
module.exports={riverReaches,index,nearest,outlines,drawing,checkNetworks,checkGaps,needsReview};

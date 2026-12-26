// Run inside the staged Indonesian chart. Record individual place identities,
// including names that disappear completely, even when two towns share a name.
()=>{
 const check=(ok,message)=>{if(!ok)throw Error(message)};
 const original={inscribe,paintLand,glaze,profile,stroke:c.stroke};
 const results={};
 try{
  // Use the real planned words. A zero angle is intentional on the open
  // sea, while narrows and rivers follow their geographic direction.
  switchView('java',false);
  // These tests jump between widely separated scales without a frame
  // for idle work. Inspect the complete layout in its normal priority order.
  sheet.layout.extend(chartLimit);
  const words=sheet.names;
  const sample=label=>words.find(n=>n.word.label===label);
  const island=sample('Jawa'),sea=sample('Laut Jawa'),strait=sample('Selat Bali');
  const city=sample('Jakarta'),river=words.find(n=>n.color===inks.river&&n.end===Infinity);
  check(island&&sea&&strait&&city&&river,'missing label class');
  check(sea.word.angle===0&&island.word.angle===0&&Math.abs(strait.word.angle)>1,'unintended tilt');
  check(new Set([island,sea,river,city].map(n=>n.color)).size===4,'label inks collapsed');
  const size=n=>parseFloat(n.word.font);
  check(size(island)>size(sea)&&size(sea)>size(strait)&&size(strait)>size(river),'regional label hierarchy');
  for(const [name,x,y,angle] of coastalNames){
   const item=sample(name);
   check(item?.color===sea.color&&item.word.angle===angle,'wrong marine lettering for '+name);
   check(item.lon===x&&item.lat===y&&item.end===Infinity,'lost water anchor for '+name);
   const box=block(x,y,0,0,item.word.a,item.word.b);
   check(borderClearance(box,item.word,item.start+.001,chartLimit).first===Infinity,name+' crosses a coast')
  }
  const drawnKinds=new Set();
  for(const item of words){
   const {feature,word,lon,lat,dx,dy,start,dot}=item;
   if(!feature)continue;
   drawnKinds.add(feature);
   const area=feature==='bay'||feature==='island';
   check(area?!dot:dot&&chartSigns[feature],'wrong sign for '+word.label);
   check(borderClearance(block(lon,lat,dx,dy),word,start+.001,chartLimit).first===Infinity,
         word.label+' crosses a shore')
  }
  for(const kind of [...Object.keys(chartSigns),'bay','island'])
   check(drawnKinds.has(kind),'no close-up labels for '+kind);
  // A larger settlement symbol should carry at least as prominent a name.
  const towns=words.filter(n=>n.dot&&!n.feature).sort((a,b)=>a.dot-b.dot);
  check(towns.length&&size(towns.at(-1))>size(towns[0]),'place hierarchy');
  for(let i=1;i<towns.length;i++)if(towns[i].dot>towns[i-1].dot)
   check(size(towns[i])>=size(towns[i-1]),'inverted place hierarchy');
  // Intercept actual compass strokes on both sides of a zoom reversal.
  // The midpoint of each spoke must follow the same projection as a pin.
  const pen=segment;
  try{
   for(const zoom of [1,2.2,7,2.2,1]){
    const camera={...sheet,s:sheet.base*zoom,z:zoom,x:110.25,y:-7.2};
    let strokes=0;
    segment=(x,y,u,v)=>{
     const [a,b]=project(camera,...sheet.poles[Math.floor(strokes/16)]);
     check(Math.hypot((x+u)/2-a,(y+v)/2-b)<.001,'compass lines slipped');
     check(c.globalAlpha<=(zoom>=7?.3:.7),'compass lines obscure labels');
     strokes++
    };
    paintWater(camera,[],true);
    check(strokes===32,'missing compass lines')
   }
  }finally{segment=pen}
  switchView('all',false);
  // A survey cut must leave no stroke. Test all four cuts on a dark
  // field, including the long horizontal one across northern Australia.
  c.save();
  c.setTransform(1,0,0,1,0,0);
  c.fillStyle='#000';c.fillRect(0,0,288,190);
  fadeSurveyEdges({left:0,right:288,top:0,bottom:190,x:119,y:-1.5,mx:144,my:95,s:3});
  c.restore();
  const redAt=(x,y)=>c.getImageData(x,y,1,1).data[0];
  for(const [x,y] of [[33,95],[255,95],[144,27],[144,162]]){
   check(redAt(x,y)>250,'survey cut visible')
  }
  check(redAt(144,95)===0&&redAt(144,155)>50&&redAt(144,155)<200,'missing margin fade');
  // Sample the actual pen at full zoom for a low cone, a large volcano
  // and a summit above the elevation cap.
  for(const [name,metres] of [['Colo',404],['Agung',2997],['Puncak Jaya',4884]]){
   const {lon,lat}=peaks.find(p=>p.name===name);
   const shape=peakShape(metres);
   let matched=false;
   profile=(x,y,half,height)=>{
    if(x===sheet.mx&&y===sheet.my)matched=half===shape.half&&height===shape.height
   };
   paintRelief({...sheet,s:chartLimit,x:lon,y:lat});
   check(matched,'incorrect silhouette for '+name)
  }
  check(peakShape(404).height<peakShape(2997).height&&peakShape(2997).height<peakShape(4000).height&&
        peakShape(4000).height===peakShape(4884).height,'missing elevation scale or cap');
  // Keep every summit in frame. In particular the old ridge near Merapi
  // vanished between 183 and 234 px/degree. Names alone are not unique.
  const panorama={...sheet,x:0,y:0,mx:0,my:0,left:-Infinity,right:Infinity,top:-Infinity,bottom:Infinity};
  let priorPeaks=new Map();
  for(const s of [18,40,80,100,150,183,200,234,300,400,800,1600,3200,chartLimit]){
   const visiblePeaks=new Map();
   profile=(x,y)=>{
    const anchor=[(x/s).toFixed(4),(-y/s).toFixed(4)].join(',');
    check(!visiblePeaks.has(anchor),'duplicate summit at '+anchor);
    visiblePeaks.set(anchor,c.globalAlpha)
   };
   paintRelief({...panorama,s});
   for(const [anchor,alpha] of priorPeaks){
    check(visiblePeaks.get(anchor)>=alpha,'lost summit at '+anchor+' at scale '+s)
   }
   priorPeaks=visiblePeaks
  }
  check(priorPeaks.size===detailPeaks.length,'missing close-up summits');
  // A caption must clear every summit throughout its fade, including
  // lower peaks that occur later in the gazetteer.
  const relief=reservations(.5,chartLimit);
  for(const {lon,lat,half,height,start} of peaks){
   relief.reserve(block(lon,lat,0,-height*.25,half+1,height*.5+1),start)
  }
  for(const {word,lon,lat,dx,dy,start,color} of sheet.names)if(color===inks.peak){
   check(relief.clearFrom(block(lon,lat,dx,dy,word.a,word.b),start)===start,word.label+' overlaps a summit')
  }
  const rivers=new Map(),ink=[[],[]],hills=[];
  for(const i of [2,4])for(const a of paths[i]){
   for(const unit of [32,64,128,256])rivers.set(atScale(a,unit).p,i===2?0:1)
  }
  const widths=[[],[]];
  c.stroke=function(path){
   if(!rivers.has(path))return;
   const layer=rivers.get(path);
   ink[layer].push(c.globalAlpha);
   widths[layer].push(c.lineWidth);
  };
  profile=()=>hills.push(c.globalAlpha);
  const p=sheet;
  for(const s of [15,30,60,90,150,205,310,500,900,1400]){
   const camera={...p,s,x:110.4,y:-7.5};
   paintLand(camera);paintRelief(camera)
  }
  for(const layer of [...ink,hills]){
   check(layer.includes(1)&&layer.some(v=>v>.1&&v<.9),'missing river or ridge fade')
  }
  // This stretch of central Java includes long and short main stems
  // and two sizes of tributary. Compare at one scale on every device.
  widths[0].length=widths[1].length=0;
  paintLand({...p,s:500,x:110.86,y:-7.5,mx:500,my:350,left:0,top:0,right:1000,bottom:700});
  check(widths.every(a=>new Set(a).size>1),
        'missing river weights in central Java');
  // The lightest main stem must still outweigh the largest tributary.
  for(const s of [310,585,1400,chartLimit]){
   widths[0].length=widths[1].length=0;
   paintLand({...p,s,x:115.28258,y:-8.47973});
   check(widths.every(a=>a.length)&&Math.min(...widths[0])>Math.max(...widths[1]),
         'river hierarchy lost at '+s+' px/degree')
  }
  c.stroke=original.stroke;
  // Exercise the real layout, clipping, marker and opacity code without
  // rasterizing the same coast, paper and glyphs hundreds of times.
  paintLand=glaze=profile=()=>{};
  let seen;
  inscribe=(word,x,y,color,halo,item)=>{
   if(item)seen.set(item,{alpha:c.globalAlpha,x,y})
  };
  function frameAt(p,x,y,z){
   seen=new Map();
   position(p,x,y,z);
   draw();
   return seen
  }
  let faded=0,observations=0,largest=0;
  for(const view of ['java','yogya']){
   seen=new Map();switchView(view,false);
   const cam=sheet,zoom=cam.z,frames=[];
   for(let i=0;i<=160;i++){
    const z=view==='java'?zoom*4.5:zoom*1.005**i;
    const x=110.354+(view==='java'?(i-80)*2/(cam.base*z):0);
    const next=frameAt(cam,x,-7.765,z);
    const prev=frames.at(-1);
    frames.push(next);
    for(const [item,at] of next){
     if(!item.dot)continue;
     if(!item.feature){
      observations++;
      if(at.alpha>.1&&at.alpha<.9)faded++
     }
     const [a,b]=project(cam,item.lon,item.lat);
     check(Math.hypot(at.x-a-item.dx,at.y-b-item.dy)<.001,'moving '+item.word.label);
    }
    if(!prev)continue;
    for(const item of new Set([...next.keys(),...prev.keys()])){
     if(item.site||item.end!==Infinity)continue;
     const change=Math.abs((prev.get(item)?.alpha||0)-(next.get(item)?.alpha||0));
     largest=Math.max(largest,change);
     check(change<.5,view+' abrupt change for '+item.word.label+' '+change);
     const [x,y]=project(cam,item.lon,item.lat);
     // Away from edges and controls the same label can only gain ink
     // during zoom-in. A pan at constant scale cannot take it away.
     if((!item.dot||clearance(cam,x,y,item.dot,item.dot,16)===1)&&
        clearance(cam,x+item.dx,y+item.dy,item.word.a,item.word.b,16)===1){
      check((next.get(item)?.alpha||0)>=(prev.get(item)?.alpha||0),'lost '+item.word.label);
     }
    }
   }
   // Reverse the very same gesture. No dependence on which label was
   // visible last, including at the halfway point of a fade.
   for(let i=159;i>=0;i-=3){
    const z=view==='java'?zoom*4.5:zoom*1.005**i;
    const x=110.354+(view==='java'?(i-80)*2/(cam.base*z):0);
    const back=frameAt(cam,x,-7.765,z);
    check(frames[i].size===back.size&&[...back].every(([k,v])=>v.alpha===frames[i].get(k)?.alpha),
          'different labels on reversal at '+view+' '+i)
   }
  }
  check(observations>1200&&faded>30,'motion path missed towns or intermediate opacity');
  Object.assign(results,{observations,faded,largest:+largest.toFixed(3)});
  let wobble=0,prior;
  switchView('all',false);
  for(let i=0;i<=20;i++){
   const here=frameAt(sheet,111.5,-5,1.02+.005*(i%2));
   if(prior)for(const key of new Set([...here.keys(),...prior.keys()])){
    if(key.dot)wobble=Math.max(wobble,Math.abs((here.get(key)?.alpha||0)-(prior.get(key)?.alpha||0)))
   }
   prior=here
  }
  check(wobble<.22,'small wheel reversals caused a flash: '+wobble);
  results.wobble=+wobble.toFixed(4);
  const counts=new Map([400,900,1800,3200,chartLimit].map(s=>[s,[]]));
  let captions=0;
  for(const view of ['all','java']){
   switchView(view,false);
   sheet.layout.extend(chartLimit);
   const cam=sheet;
   for(const site of sites.filter(s=>s.isInset===(view==='java'))){
    for(const [s,list] of counts){
     const names=frameAt(cam,site.lon,site.lat,s/cam.base);
     let towns=0;
     for(const [item,at] of names){
      if(at.alpha<.5)continue;
      if(item.dot&&!item.feature)towns++;
      if(s===chartLimit&&item.site===site)captions++
     }
     list.push(towns)
    }
   }
  }
  // A remote site can have no nearby town. Report the distribution
  // and catch a missing layer without prescribing a density per site.
  for(const [s,list] of counts){
   check(list.length===sites.length,'incomplete town sample at '+s);
   list.sort((a,b)=>a-b);
   const mid=list.length>>1;
   results[s]=[list[0],(list[mid]+list[list.length-1-mid])/2,list.at(-1)]
  }
  results.captions=captions;
  check(captions>0,'missing local monument captions');
  return results
 }finally{
  ({inscribe,paintLand,glaze,profile}=original);c.stroke=original.stroke;
  switchView('all',false)
 }
}

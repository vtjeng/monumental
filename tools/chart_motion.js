// Run inside the staged Indonesian chart. Record individual place identities,
// including names that disappear completely, even when two towns share a name.
()=>{
 const check=(ok,message)=>{if(!ok)throw Error(message)};
 const original={inscribe,paintLand,glaze,profile,stroke:c.stroke};
 const results={};
 try{
  // Repainting one camera must leave both the other chart and its
  // clickable numbers untouched.
  if(panes.length===2){
   const [upper,lower]=panes;
   const pixels=()=>c.getImageData(0,Math.ceil(lower.top)+3,w,Math.floor(lower.bottom-lower.top)-6).data;
   const before=pixels(),pins=markers.filter(m=>m.s.isInset);
   position(upper,upper.x,upper.y,1.5);draw(upper);
   const after=pixels();
   check(before.every((v,i)=>v===after[i]),'upper zoom repainted Java');
   check(pins.length===41&&pins.every(m=>markers.includes(m)),'lost inset marker');
   // Narrowing the map temporarily hides Java. Reopening the split
   // should recover both cameras and respect a change of active sheet.
   position(lower,111,-7.6,3);current=1;
   const width=frame.style.width;
   try{
    for(const pan of [false,true]){
     frame.style.width='600px';measure();
     check(panes.length===1&&current===0,'hidden inset retained the controls');
     if(pan)panArrow('ArrowRight');
     frame.style.width='580px';measure();
     frame.style.width=width;measure();
     const [main,detail]=panes;
     check(main.z===upper.z&&detail.x===lower.x&&detail.y===lower.y&&detail.z===lower.z,
           'resize lost a camera');
     check(current===(pan?0:1),'wrong sheet after restoring the inset')
    }
   }finally{
    frame.style.width=width;switchView('all',true)
   }
  }
  // Use the real planned words. A zero angle is intentional on the open
  // sea, while narrows and rivers follow their geographic direction.
  switchView('java',true);
  const sheet=panes[0],words=sheet.names;
  const sample=label=>words.find(n=>n.word.label===label);
  const island=sample('Jawa'),sea=sample('Laut Jawa'),strait=sample('Selat Bali');
  const city=sample('Jakarta'),river=words.find(n=>n.color===inks.river&&n.end===5000);
  check(island&&sea&&strait&&city&&river,'missing label class');
  check(sea.word.angle===0&&island.word.angle===0&&Math.abs(strait.word.angle)>1,'unintended tilt');
  check(new Set([island,sea,river,city].map(n=>n.color)).size===4,'label inks collapsed');
  const size=n=>parseFloat(n.word.font);
  check(size(island)>size(sea)&&size(sea)>size(strait)&&size(strait)>size(river),'regional label hierarchy');
  for(const [name,x,y,angle] of coastalNames){
   const item=sample(name);
   check(item?.color===sea.color&&item.word.angle===angle,'wrong marine lettering for '+name);
   check(item.lon===x&&item.lat===y&&item.end===5000,'lost water anchor for '+name);
   const box=block(x,y,0,0,item.word.a,item.word.b);
   check(borderClearance(box,item.word,item.start+.001,5000).first===Infinity,name+' crosses a coast')
  }
  const towns=[2.1,1.65,1.25].map(dot=>words.find(n=>n.dot===dot));
  check(size(towns[0])>size(towns[1])&&size(towns[1])>size(towns[2]),'place hierarchy');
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
  switchView('all',true);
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
  const p=panes[0];
  for(const s of [15,30,60,90,150,205,310,500,900,1400]){
   const camera={...p,s,x:110.4,y:-7.5};
   paintLand(camera);paintRelief(camera)
  }
  for(const layer of [...ink,hills]){
   check(layer.includes(1)&&layer.some(v=>v>.1&&v<.9),'missing river or ridge fade')
  }
  // Compare both pens at a single scale, including the Bali close-up.
  for(const s of [310,585,1400,5000]){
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
   if(item&&paneAt(y)===0)seen.set(item,{alpha:c.globalAlpha,x,y})
  };
  function frameAt(p,x,y,z){
   seen=new Map();
   position(p,x,y,z);
   draw();
   return seen
  }
  let faded=0,observations=0,largest=0;
  for(const view of ['java','yogya']){
   seen=new Map();switchView(view,true);
   const cam=panes[0],zoom=cam.z,frames=[];
   for(let i=0;i<=160;i++){
    const z=view==='java'?4.5:zoom*1.005**i;
    const x=110.354+(view==='java'?(i-80)*2/(cam.base*z):0);
    const next=frameAt(cam,x,-7.765,z);
    const prev=frames.at(-1);
    frames.push(next);
    for(const [item,at] of next){
     if(!item.dot)continue;
     observations++;
     if(at.alpha>.1&&at.alpha<.9)faded++;
     const [a,b]=project(cam,item.lon,item.lat);
     check(Math.hypot(at.x-a-item.dx,at.y-b-item.dy)<.001,'moving '+item.word.label);
    }
    if(!prev)continue;
    for(const item of new Set([...next.keys(),...prev.keys()])){
     if(!item.dot)continue;
     const change=Math.abs((prev.get(item)?.alpha||0)-(next.get(item)?.alpha||0));
     largest=Math.max(largest,change);
     check(change<.5,view+' abrupt change for '+item.word.label+' '+change);
     const [x,y]=project(cam,item.lon,item.lat);
     // Away from edges and controls the same label can only gain ink
     // during zoom-in. A pan at constant scale cannot take it away.
     if(clearance(cam,x,y,item.dot,item.dot,16)===1&&
        clearance(cam,x+item.dx,y+item.dy,item.word.a,item.word.b,16)===1){
      check((next.get(item)?.alpha||0)>=(prev.get(item)?.alpha||0),'lost '+item.word.label);
     }
    }
   }
   // Reverse the very same gesture. No dependence on which label was
   // visible last, including at the halfway point of a fade.
   for(let i=159;i>=0;i-=3){
    const z=view==='java'?4.5:zoom*1.005**i;
    const x=110.354+(view==='java'?(i-80)*2/(cam.base*z):0);
    const back=frameAt(cam,x,-7.765,z);
    check(frames[i].size===back.size&&[...back].every(([k,v])=>v.alpha===frames[i].get(k)?.alpha),
          'different labels on reversal at '+view+' '+i)
   }
  }
  check(observations>1200&&faded>30,'motion path missed towns or intermediate opacity');
  Object.assign(results,{observations,faded,largest:+largest.toFixed(3)});
  let wobble=0,prior;
  switchView('all',true);
  for(let i=0;i<=20;i++){
   const here=frameAt(panes[0],111.5,-5,1.02+.005*(i%2));
   if(prior)for(const key of new Set([...here.keys(),...prior.keys()])){
    if(key.dot)wobble=Math.max(wobble,Math.abs((here.get(key)?.alpha||0)-(prior.get(key)?.alpha||0)))
   }
   prior=here
  }
  check(wobble<.22,'small wheel reversals caused a flash: '+wobble);
  results.wobble=+wobble.toFixed(4);
  const counts=new Map([400,900,1800,3200,5000].map(s=>[s,[]]));
  let captions=0;
  for(const view of ['all','java']){
   switchView(view,true);
   const cam=panes[0];
   for(const site of sites.filter(s=>s.isInset===(view==='java'))){
    for(const [s,list] of counts){
     const names=frameAt(cam,site.lon,site.lat,s/cam.base);
     let towns=0;
     for(const [item,at] of names){
      if(at.alpha<.5)continue;
      if(item.dot)towns++;
      if(s===5000&&item.site===site)captions++
     }
     list.push(towns)
    }
   }
  }
  const mobile=w<620;
  for(const [s,list] of counts){
   list.sort((a,b)=>a-b);
   const median=(list[24]+list[25])/2;
   check(list.length===50&&median>=(mobile?4:22)&&median<=(mobile?19:110),
         'unexpected town density at '+s+': '+list);
   check(list[0]>0,'empty close-up at '+s);
   results[s]=[list[0],median,list[49]]
  }
  results.captions=captions;
  check(captions>15,'missing local monument captions');
  return results
 }finally{
  ({inscribe,paintLand,glaze,profile}=original);c.stroke=original.stroke;
  switchView('all',true);cameras.clear()
 }
}

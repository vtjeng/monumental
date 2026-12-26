'use strict';
// Keep the paper still. Build its grain once, in layers from
// broad changes of colour to tiny pores, so ink doesn't shimmer during pans.
function pigment(seed){
 let state=seed;
 return ()=>((state=Math.imul(state,1664525)+1013904223>>>0)/4294967296)
}
function parchment(create=()=>document.createElement('canvas')){
 const random=pigment(1816);
 const sheet=create(),ctx=sheet.getContext('2d');
 const width=1350,height=1100;
 sheet.width=width;sheet.height=height;
 const layer=create(),brush=layer.getContext('2d');
 ctx.fillStyle='#808080';ctx.fillRect(0,0,width,height);
 for(const [size,opacity] of [[8,.34],[23,.19],[56,.175],[133,.15],[310,.15],[630,.14],[1350,.15]]){
  layer.width=size;layer.height=Math.round(size*height/width);
  const data=brush.createImageData(size,layer.height);
  for(let i=0;i<data.data.length;i+=4){
   const tone=random()*255;
   data.data[i]=data.data[i+1]=data.data[i+2]=tone;data.data[i+3]=255
  }
  brush.putImageData(data,0,0);ctx.globalAlpha=opacity;
  ctx.drawImage(layer,0,0,width,height)
 }
 const image=ctx.getImageData(0,0,width,height),pixels=image.data;
 for(let y=0,i=0;y<height;y++)for(let x=0;x<width;x++,i+=4){
  const grain=(pixels[i]-128)/16;
  const margin=Math.min(x,width-x,y,height-y);
  const wear=Math.max(0,1-margin/90+grain*.25);
  const stain=Math.max(0,grain-1.32)*12+wear*wear*9;
  const hue=grain*5.3+stain*.7+(random()-.5)*9;
  pixels[i]=242-hue;pixels[i+1]=218-hue*1.19;pixels[i+2]=182-hue*1.26
 }
 ctx.putImageData(image,0,0);
 for(let i=0;i<4800;i++){
  ctx.globalAlpha=random()*.16;
  ctx.fillStyle=i%3?'#502513':'#fff6d1';
  ctx.beginPath();ctx.ellipse(random()*width,random()*height,.25+random()**5*1.8,.4+random(),random()*3,0,7);ctx.fill()
 }
 return sheet
}
// Generate the paper while the chart data is still in flight. The pen
// study renders synchronously and can also use the ordinary canvas path.
function preparePaper(){
 if(!window.OffscreenCanvas||!window.Worker)return parchment();
 return new Promise((resolve,reject)=>{
  const worker=new Worker('manuscript.js');
  worker.onmessage=e=>resolve(e.data);
  worker.onerror=e=>{e.preventDefault();worker.terminate();reject()}
 }).catch(()=>parchment())
}
let vellum;
if(typeof document==='undefined'){
 const bitmap=parchment(()=>new OffscreenCanvas(1,1)).transferToImageBitmap();
 self.postMessage(bitmap,[bitmap]);self.close()
}else if(document.querySelector('#map'))vellum=preparePaper();
else vellum=parchment();
function glaze(){
 c.save();c.globalCompositeOperation='multiply';
 c.drawImage(vellum,0,0,w,h);c.restore()
}

// The atlas and the pen study use the same tools. Each pair gives
// the fraction of the brush width and the opacity of that layer.
const shorePen={
 nib:1,spread:1,grain:1,opacity:.83,
 ink:'#261c1bbd',edge:'#28201f',green:'#3c7959',
 fine:[[.52,.34]],medium:[[.32,.34],[.72,.18]],
 full:[[.14,.27],[.30,.22],[.48,.175],[.68,.12],[.91,.07]]
};
function inkGrain(x,y){
 const h=Math.sin(x*39437+y*83921)*14783;
 return h-Math.floor(h)
}
// Ruled lines are too fine for a second outline. Let the same grain
// vary the amount of ink left by the nib, keeping the ruler straight.
// Anchor compass ink to the sheet and each leader to its own pin.
const rulingTiles=new Map();
function rulingInk(ctx,color,x,y,scale=1){
 if(!rulingTiles.has(color)){
  const tile=document.createElement('canvas');
  tile.width=tile.height=96;
  const pen=tile.getContext('2d');
  pen.fillStyle=color;pen.fillRect(0,0,96,96);
  const dots=pen.getImageData(0,0,96,96);
  for(let i=0;i<96;i++)for(let j=0;j<96;j++){
   dots.data[(j*96+i)*4+3]*=.28+.72*inkGrain(i,j)
  }
  pen.putImageData(dots,0,0)
  rulingTiles.set(color,ctx.createPattern(tile,'repeat'))
 }
 const ink=rulingTiles.get(color);
 ink.setTransform(new DOMMatrix([scale,0,0,scale,x,y]));
 return ink
}
// Interpolate between fixed points on the map. Distinct seeds keep a
// slow change in brush load independent of the pen and of camera motion.
function flow(x,y,frequency,seed){
 x*=frequency;y*=frequency;
 const i=Math.floor(x),j=Math.floor(y);
 const a=x-i,b=y-j,u=a*a*(3-2*a),v=b*b*(3-2*b);
 function sample(i,j){
  let n=Math.imul(i,374761393)+Math.imul(j,668265263)+seed;
  n=Math.imul(n^(n>>>13),1274126177);
  return ((n^(n>>>16))>>>0)/4294967296
 }
 const top=(1-u)*sample(i,j)+u*sample(i+1,j);
 const bottom=(1-u)*sample(i,j+1)+u*sample(i+1,j+1);
 return top+(bottom-top)*v
}
// The brush can miss the outline, then pick up more pigment and spread
// inland again. Its near edge, reach and fine fibres have different scales.
function brushPass(x,y,nx,ny,reach,ribbons,inside){
 const load=.7*flow(x,y,27,1832)+.3*flow(x,y,95,1735);
 const gap=reach*Math.max(0,2.65*(flow(x,y,38,3531)-.42)+.32*(inkGrain(x+5,y)-.5));
 const wet=Math.max(.05,1.5*load-.24);
 const width=reach*(.55+6.9*wet);
 inside.push(x+gap*nx,y+gap*ny);
 for(const r of ribbons){
  // The outer bristles pick up different fibres with each pass.
  const tooth=inkGrain(x+r.width,y+4)-.5;
  const d=gap+(r.width+(.12+.1*r.width)*tooth)*width;
  r.path.lineTo(x+d*nx,y+d*ny)
 }
}
// Sample the shared survey path once. Only its position and direction
// are common to the pen and the brush.
function strokeLayers(line,unit,pen=shorePen){
 const coast=!!line.brush;
 if(!line.openings)return strokeRun(line.brush||line.trace(),coast,unit,pen);
 const merged=strokeRun([],coast,unit,pen);
 for(const brush of openWater(line).runs){
  const {edge,ribbons}=strokeRun(brush,coast,unit,pen);
  if(edge)merged.edge.addPath(edge);
  ribbons.forEach((r,i)=>merged.ribbons[i].path.addPath(r.path))
 }
 return merged
}
function strokeRun(brush,coast,unit,pen){
 const bands=!pen.green||!pen.spread?[]:unit<64?pen.fine:unit<512?pen.medium:pen.full;
 const ribbons=bands.map(([width,density])=>({path:new Path2D(),width,density}));
 const edge=unit>=128?new Path2D():null;
 const back=[],inside=[];
 const reach=pen.spread*Math.min(1,Math.sqrt(unit/116));
 function touch(x,y,u,v){
  const len=Math.hypot(u,v)||1;
  const nx=u/(unit*len),ny=v/(unit*len);
  if(ribbons.length)brushPass(x,y,nx,ny,reach,ribbons,inside);
  if(edge){
   const grain=inkGrain(x,y)-.5;
   let a,b;
   if(coast){
    const pressure=flow(x,y,151,1017)-.5;
    a=pen.nib*Math.max(.12,.8+pen.grain*(.78*pressure+.52*grain));
    b=pen.nib*Math.max(.12,.87+pen.grain*(.93*pressure+.46*(inkGrain(x+3,y)-.5)))
   }else{
    const dip=.5+pen.grain*grain;
    a=pen.nib*(.11+.105*len+1.14*dip*dip);
    b=pen.nib*(.2+.14*len+dip)
   }
   edge.lineTo(x-a*nx,y-a*ny);
   back.push(x+b*nx,y+b*ny)
  }
 }
 // Thin strokes resolve less grain. On long inland runs, cap the
 // number of intermediate samples even when most of the run is offscreen.
 const step=coast?1:2,limit=coast?Infinity:16;
 const subdivisions=length=>Math.min(limit,2**Math.ceil(Math.log2(length*unit/step)));
 for(let i=brush.length-1;i>=0;i--){
  const {x,y,ix,iy,ox,oy,cut,u,v}=brush[i];
  touch(ox,oy,u,v);
  if(!i)break;
  // Sample longer strokes between survey points too. Halve the step
  // on each refinement so old samples survive the transition.
  if(!edge)continue;
  if(cut*unit>.5){
   const n=subdivisions(cut);
   for(let j=1;j<n;j++){
    const t=j/n,q=1-t;
    touch(q*q*ox+2*q*t*x+t*t*ix,q*q*oy+2*q*t*y+t*t*iy,u,v)
   }
   touch(ix,iy,u,v)
  }
  const prev=brush[i-1],dx=prev.ox-ix,dy=prev.oy-iy;
  const n=subdivisions(Math.hypot(dx,dy)/2.25);
  for(let j=1;j<n;j++){
   const t=j/n;
   touch(ix+t*dx,iy+t*dy,u+t*(prev.u-u),v+t*(prev.v-v))
  }
 }
 function close(path,points){
  for(let j=points.length-2;j>=0;j-=2)path.lineTo(points[j],points[j+1]);
  path.closePath()
 }
 for(const r of ribbons)close(r.path,inside);
 if(edge)close(edge,back);
 return {ribbons,edge}
}
// Same nib and fibres, with the pigment and pressure of each stroke.
// Only the coast has a second, one-sided pass of green.
const linePens=[
 ['#66472b',.77],null,['#215954',.92],['#935727',1.24],
 ['#39736e',.64],['#935727',.91],['#346762',.56]
].map(spec=>spec&&({...shorePen,green:null,edge:spec[0],nib:spec[1],opacity:.66}));
const longRiver={...linePens[2],nib:1.24},headwater={...linePens[4],nib:.43};
function linePen(group,start){
 if(group===1)return shorePen;
 // The survey ranks a whole branch by its reveal scale. Use the same
 // weight for all its chunks, however far the reader has zoomed in.
 if(group===2&&start<=32)return longRiver;
 if(group===4&&start>250)return headwater;
 return linePens[group]
}
function layWash(ctx,{ribbons},alpha,pen=shorePen){
 ctx.fillStyle=pen.green;
 for(const {path,density} of ribbons){
  ctx.globalAlpha=alpha*density;ctx.fill(path)
 }
 ctx.globalAlpha=1
}
function penEdge(ctx,{edge},alpha,pen=shorePen){
 if(!edge)return;
 ctx.globalAlpha=alpha*pen.opacity;ctx.fillStyle=pen.edge;ctx.fill(edge);ctx.globalAlpha=1
}
// Fade the river tint into the paper within one mouth width. A circle
// encloses even a crooked opening without running a gradient through
// unrelated bends upstream. Keep the tint on lagoons and wide deltas
// where one such circle would cover most of the water.
const bankTint='#4e888452';
function estuaryWash(ctx,line){
 const points=openWater(line).rim;
 if(!points)return bankTint;
 const xs=points.map(v=>v.x),ys=points.map(v=>v.y);
 const x=(Math.min(...xs)+Math.max(...xs))/2,y=(Math.min(...ys)+Math.max(...ys))/2;
 const r=Math.max(...points.map(v=>Math.hypot(v.x-x,v.y-y)));
 // Keep the radius of the wash below a quarter of the channel's span.
 if(3*r>=Math.hypot(line.r-line.l,line.b-line.t)/4)return bankTint;
 const tint=ctx.createRadialGradient(x,y,r,x,y,3*r);
 tint.addColorStop(0,'#4e888400');tint.addColorStop(1,bankTint);
 return tint
}

// Even when two layers of pigment crossfade, draw the coastline once.
function inkCoast(ctx,path,s,accent,pen=shorePen){
 ctx.strokeStyle=pen.ink;
 ctx.lineWidth=pen.nib*(1.13-.32*accent)/s;ctx.stroke(path)
}
// A speck belongs to one point on the full curve, regardless of which
// approximation is used for the wash. Store its offset in CSS pixels.
function shoreMarks(brush,openings){
 const marks=[];
 for(let i=1;i<brush.length;i++){
  const {x,y,ix,iy,ox,oy,u,v,dot,radius}=brush[i];
  if(dot>=.27||openings?.has(i))continue;
  const prev=brush[i-1],length=Math.hypot(x-prev.x,y-prev.y);
  marks.push({x:(ix+2*x+ox)/4,y:(iy+2*y+oy)/4,dx:1.8*u,dy:1.8*v,radius,start:5*dot/length})
 }
 return marks.sort((a,b)=>a.start-b.start)
}
function stipple(ctx,marks,s){
 if(!marks.length||marks[0].start>=s)return;
 ctx.beginPath();
 for(const {x,y,dx,dy,radius,start} of marks){
  if(start>=s)break;
  // Grow the inked area smoothly without moving the centre of a mark.
  const r=radius*Math.sqrt(reveal(s,start,.5))/s,cx=x+dx/s,cy=y+dy/s;
  ctx.moveTo(cx+r,cy);ctx.arc(cx,cy,r,0,2*Math.PI)
 }
 ctx.fillStyle='#633416a6';ctx.fill()
}
// Set out the eight bearings first. The pen follows the ruler, then the
// brush works in from each tip. Pressure, overshoot and pigment belong
// to this one drawing. Cache it so a pan can never change the marks.
let rosePrint;
function drawRose(withWash=true){
 const plate=document.createElement('canvas'),pen=plate.getContext('2d');
 plate.width=360;plate.height=492;
 pen.setTransform(4,0,0,4,180,312);
 const random=pigment(1819),vary=n=>(random()-.5)*n;
 const pivot=[0,0];
 const point=(i,r)=>[Math.sin(i*Math.PI/4)*r,-Math.cos(i*Math.PI/4)*r];
 const tips=Array.from({length:8},(_,i)=>point(i,40+vary(2.6)));
 const notches=tips.map((_,i)=>point(i+.5,20+vary(1.7)));
 function rule([x,y],[u,v],width){
  const length=Math.hypot(u-x,v-y),nx=(y-v)/length,ny=(u-x)/length;
  const n=Math.ceil(length/1.2),load=.9+vary(.32);
  let last=[x,y];
  for(let j=1;j<=n;j++){
   const t=j/n,wander=j===n?0:vary(.26);
   const next=[x+(u-x)*t+nx*wander,y+(v-y)*t+ny*wander];
   pen.lineCap='round';pen.strokeStyle='#302417';
   pen.lineWidth=width*(load+vary(.47));pen.globalAlpha=.74+vary(.42);
   pen.beginPath();pen.moveTo(...last);pen.lineTo(...next);pen.stroke();
   last=next
  }
  pen.globalAlpha=1
 }
 // The colour pass has its own seed. Removing it for the study in
 // pen.html leaves exactly the same pen drawing underneath.
 const water=pigment(1820),slip=n=>(water()-.5)*n;
 function washFace(a,b,d,colour){
  if(!withWash)return;
  pen.save();
  // The split wash leaves a little vellum at one edge and occasionally
  // strays outside the rule. Darker brush tracks converge on the point.
  pen.translate(slip(1.35),slip(1.35));
  pen.beginPath();pen.moveTo(...a);pen.lineTo(...b);pen.lineTo(...d);pen.closePath();
  pen.fillStyle=colour;pen.fill();pen.clip();
  pen.strokeStyle=colour;pen.lineCap='round';
  for(let i=0;i<9;i++){
   const t=water();
   pen.lineWidth=.25+water()*1.4;
   pen.beginPath();pen.moveTo(a[0]+slip(1.5),a[1]+slip(1.5));
   pen.lineTo(b[0]*t+d[0]*(1-t),b[1]*t+d[1]*(1-t));pen.stroke()
  }
  pen.restore()
 }
 // On the western rose the red and black points have broad shoulders.
 // A narrow green or ochre wash lies between each shoulder and notch.
 for(let i=0;i<8;i++){
  const tip=tips[i],cardinal=i%2===0;
  const body=cardinal?'#b7311ed6':'#372e29ce';
  const fringe=cardinal?'#62703699':'#b1744094';
  for(const side of [-1,1]){
   const shoulder=point(i+side*.155,26+vary(1.65));
   const notch=notches[side<0?(i+7)%8:i];
   rule(tip,shoulder,.81);rule(shoulder,notch,.65);
   rule(shoulder,pivot,.37);rule(notch,pivot,.48);
   washFace(tip,shoulder,pivot,body);
   washFace(notch,shoulder,pivot,fringe)
  }
  rule(tip,pivot,.52)
 }
 // Lift the pen above north. A lozenge, a split stem and two pairs of
 // curls drawn separately leave a gap between the flourish and the star.
 pen.fillStyle=pen.strokeStyle='#30241c';pen.lineJoin='round';pen.lineWidth=1.12;
 pen.fill(new Path2D('M-.6 -70 L3.1 -66.4 Q0 -62 -.1 -58 Q-1 -63 -4 -66 Z M-1 -49 L-3 -47 L-.8 -45.5 L1 -47 Z'));
 pen.stroke(new Path2D('M-.6 -65 L-1 -47 M-2 -52 Q-10 -54 -2 -56 Q9 -56 2 -52 M-2 -50 C-1 -64 -13 -62 -11 -58 Q-10 -56 -9 -59 M1 -50 C0 -64 12 -63 10 -58 Q9 -57 8 -59 M-2 -54 C-1 -45 -7 -48 -5 -50 M1 -54 C0 -46 5 -48 3 -50'));
 pen.beginPath();pen.arc(.1,-.15,.82,0,2*Math.PI);pen.fill();
 // Size the dry spots in the coordinates of the rose, like the ruling ink.
 const image=pen.getImageData(0,0,plate.width,plate.height);
 for(let j=0,i=3;j<plate.height;j++)for(let k=0;k<plate.width;k++,i+=4){
  if(!image.data[i])continue;
  const tooth=inkGrain(k>>1,j>>1);
  image.data[i]*=(.98-.42*tooth**10)*(.83+.17*inkGrain(k,j))
 }
 pen.putImageData(image,0,0);
 return plate
}
function compass(x,y,r){
 rosePrint??=drawRose();
 c.save();c.translate(x,y);c.scale(r/40,r/40);
 c.imageSmoothingQuality='high';c.drawImage(rosePrint,-45,-78,90,123);c.restore()
}
function profile(x,y,half,height,seed){
 const random=pigment(seed);
 c.save();c.translate(x,y);c.scale(half/12,height/12);
 const summit=2.5*random()-1.6,lip=.5+random()*1.7;
 c.beginPath();c.moveTo(-12,3);
 c.lineTo(-7,-random()*2);c.lineTo(-5,-1.2-random()*2);
 c.lineTo(summit-lip,-8.6);c.lineTo(summit,-8.1-random()*.9);
 c.lineTo(summit+lip,-8.5);c.lineTo(5+random(),-2-random());
 c.lineTo(8,0);c.lineTo(12,2.3);
 c.quadraticCurveTo(4,3.8,.5,2.7);c.lineTo(-5,3.4);c.closePath();
 c.fillStyle='#403326';c.fill();c.strokeStyle='#221b16';c.lineWidth=.82;c.stroke();c.clip();
 c.fillStyle='#90704870';c.beginPath();c.moveTo(summit,-9);c.lineTo(3,3);c.lineTo(12,3);c.lineTo(3,-9);c.fill();
 for(let i=0;i<10;i++){
  const u=random()*21-10.5;
  c.beginPath();c.moveTo(u,3.4);
  c.quadraticCurveTo(u*.32+summit+random()-1,-2,summit+u*.12,-8.5);
  c.strokeStyle=i%3?'#f5ca865e':'#251b14a8';c.lineWidth=.25+random()*.48;c.stroke()
 }
 c.restore()
}

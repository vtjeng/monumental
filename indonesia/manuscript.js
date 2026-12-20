'use strict';
// The sheet stays under both charts. Build its grain once, in layers from
// broad changes of colour to tiny pores, so ink doesn't shimmer during pans.
function pigment(seed){
 let state=seed;
 return ()=>((state=Math.imul(state,1664525)+1013904223>>>0)/4294967296)
}
function parchment(){
 const random=pigment(1816);
 const sheet=document.createElement('canvas'),ctx=sheet.getContext('2d');
 const width=1350,height=1100;
 sheet.width=width;sheet.height=height;
 const layer=document.createElement('canvas'),brush=layer.getContext('2d');
 ctx.fillStyle='#808080';ctx.fillRect(0,0,width,height);
 for(const [size,opacity] of [[8,.48],[23,.26],[56,.22],[133,.18],[310,.15],[630,.14],[1350,.15]]){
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
  const stain=Math.max(0,grain-1.24)*20+wear*wear*14;
  const hue=grain*6+stain*.75+(random()-.5)*9;
  pixels[i]=242-hue;pixels[i+1]=218-hue*1.19;pixels[i+2]=182-hue*1.26
 }
 ctx.putImageData(image,0,0);
 for(let i=0;i<4800;i++){
  ctx.globalAlpha=random()*.21;
  ctx.fillStyle=i%3?'#502513':'#fff6d1';
  ctx.beginPath();ctx.ellipse(random()*width,random()*height,.25+random()**5*1.8,.4+random(),random()*3,0,7);ctx.fill()
 }
 return sheet
}
const vellum=parchment();
function glaze(){
 c.save();c.globalCompositeOperation='multiply';
 c.drawImage(vellum,0,0,w,h);c.restore()
}

// Shared with pen.html. Bands give the fraction of the brush
// width reached by each pass and its opacity, strongest at the shore.
const shorePen={
 nib:1,spread:1,grain:1,
 ink:'#261c1bc2',edge:'#28201f',green:'#497951',
 fine:[[.74,.41]],medium:[[.3,.36],[.72,.21]],
 full:[[.19,.32],[.42,.24],[.77,.15]]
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
// The pen follows the surveyed curve. Colour pools against it on the
// land side, then runs out at slightly different distances in the fibres.
function wash(line,unit,pen=shorePen){
 const brush=line.brush||line.trace();
 // A thin wash resolves into more tones as the paper gets closer.
 const bands=!pen.green?[]:unit<64?pen.fine:unit<512?pen.medium:pen.full;
 const ribbons=bands.map(([width,density])=>({path:new Path2D(line.p),width,density}));
 const edge=unit>=128?new Path2D():null;
 const back=[];
 const reach=pen.spread*Math.min(1,Math.sqrt(unit/116));
 function touch(x,y,u,v){
  // A grain belongs to a place. Subdivision adds intermediate grains
  // without rerolling the nib pressure at existing locations.
  const grain=.5+pen.grain*(inkGrain(x,y)-.5);
  const len=Math.hypot(u,v)||1;
  const nx=u/(unit*len),ny=v/(unit*len);
  const width=reach*(1.24+1.23*len+2.7*grain);
  for(const r of ribbons){
   const d=r.width*width;
   r.path.lineTo(x+d*nx,y+d*ny)
  }
  if(edge){
   const dip=grain*grain;
   const a=pen.nib*(.11+.105*len+1.14*dip),b=pen.nib*(.2+.14*len+grain);
   edge.lineTo(x-a*nx,y-a*ny);
   back.push(x+b*nx,y+b*ny)
  }
 }
 // Thin strokes resolve less grain. On long inland runs, cap the
 // number of intermediate samples even when most of the run is offscreen.
 const step=pen.green?1:2,limit=pen.green?Infinity:16;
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
 for(const r of ribbons)r.path.closePath();
 if(edge){
  for(let j=back.length-2;j>=0;j-=2)edge.lineTo(back[j],back[j+1]);
  edge.closePath()
 }
 return {ribbons,edge}
}
// Same nib and fibres, with the pigment and pressure of each stroke.
// Only the coast has a second, one-sided pass of green.
const linePens=[
 ['#66472b',.77],null,['#215954',1.06],['#935727',1.24],
 ['#39736e',.62],['#935727',.91],['#346762',.56]
].map(spec=>spec&&({...shorePen,green:null,edge:spec[0],nib:spec[1]}));
function layWash(ctx,{ribbons,edge},alpha,pen=shorePen){
 if(ribbons.length)ctx.fillStyle=pen.green;
 for(const {path,density} of ribbons){
  ctx.globalAlpha=alpha*density;ctx.fill(path)
 }
 if(edge){
  ctx.globalAlpha=alpha*.66;ctx.fillStyle=pen.edge;ctx.fill(edge)
 }
 ctx.globalAlpha=1
}
// Even when two layers of pigment crossfade, draw the coastline once.
function inkCoast(ctx,path,s,accent,pen=shorePen){
 ctx.strokeStyle=pen.ink;
 ctx.lineWidth=pen.nib*(1.13-.32*accent)/s;ctx.stroke(path)
}
// A speck belongs to one point on the full curve, regardless of which
// approximation is used for the wash. Store its offset in CSS pixels.
function shoreMarks(brush){
 const marks=[];
 for(let i=1;i<brush.length;i++){
  const {x,y,ix,iy,ox,oy,u,v,dot,radius}=brush[i];
  if(dot>=.27)continue;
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
function compass(x,y,r){
 c.save();c.translate(x,y);c.scale(r/40,r/40);c.rotate(-.046);
 const random=pigment(31);
 c.lineJoin='round';c.strokeStyle='#342217';c.lineWidth=.95;
 for(let i=0;i<8;i++){
  const l=38+random()*4;
  for(const side of [-1,1]){
   c.beginPath();c.moveTo(0,-l);c.lineTo(side*(6+random()),-16);c.lineTo(0,0);c.closePath();
   c.fillStyle=i%2?(side<0?'#af4329':'#df8f54'):(side<0?'#302d25':'#74613e');
   c.fill();c.stroke()
  }
  if(!i){
   const finial=new Path2D('M-2 -38L0 -48Q-9 -60 0 -65Q8 -60 1 -48L2 -38Z M-2 -44C-6 -59 -18 -47 -10 -44C-13 -50 -7 -51 -2 -44 M2 -44C6 -59 18 -47 10 -44C13 -50 7 -51 2 -44 M-5 -43H5');
   c.fillStyle='#352c21';c.fill(finial);c.stroke(finial)
  }
  c.rotate(Math.PI/4)
 }
 c.beginPath();c.arc(0,0,3,0,7);c.fillStyle='#edba6d';c.fill();c.stroke();c.restore()
}
function profile(x,y,size,seed){
 const random=pigment(seed);
 c.save();c.translate(x,y);c.scale(size/10*(.85+random()*.45),size/10*(.68+random()*.58));c.rotate((random()-.5)*.22);
 c.beginPath();c.moveTo(-10,3);c.lineTo(-6,-1);c.lineTo(-4,-1.6);
 c.lineTo(-.8,-6);c.lineTo(2,-5);c.lineTo(5,-1.3);c.lineTo(9,2);
 c.quadraticCurveTo(3,3.4,0,2.4);c.lineTo(-5,3.4);c.closePath();
 c.fillStyle='#393428';c.fill();c.strokeStyle='#211c16';c.lineWidth=.85;c.stroke();c.clip();
 for(let i=0;i<10;i++){
  const u=random()*16-8;
  segment(u,3,u*.35-2,-6,'#f5ca8640',.3+random()*.5)
 }
 c.restore()
}

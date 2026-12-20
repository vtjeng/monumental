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

// Walk back along the same curves as the pen, offset in screen pixels.
function wash(line,unit){
 const {brush}=line,ribbon=new Path2D(line.p);
 for(let i=brush.length-1;i>=0;i--){
  const {x,y,ix,iy,ox,oy,cut,u,v}=brush[i],a=u/unit,b=v/unit;
  ribbon.lineTo(ox+a,oy+b);
  if(!i)break;
  if(cut)ribbon.quadraticCurveTo(x+a,y+b,ix+a,iy+b);
 }
 ribbon.closePath();
 return ribbon
}
// A speck belongs to one point on the full curve, regardless of which
// approximation is used for the wash. Store its offset in CSS pixels.
function shoreMarks(brush){
 const marks=[];
 for(let i=1;i<brush.length;i++){
  const {x,y,ix,iy,ox,oy,u,v,dot,radius}=brush[i];
  if(dot>=.27)continue;
  const prev=brush[i-1],length=Math.hypot(x-prev.x,y-prev.y);
  marks.push({x:(ix+2*x+ox)/4,y:(iy+2*y+oy)/4,dx:-1.8*u,dy:-1.8*v,radius,start:5*dot/length})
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

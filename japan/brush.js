'use strict';
// As on the Bugis chart, keep grain independent of the camera. Combine
// coarse washes with finer fibres and pores in a single reusable tile.
function brush(seed){
 return ()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296)
}
function surface(width,height){
 const tile=document.createElement('canvas');
 tile.width=width;tile.height=height;
 return tile.getContext('2d')
}
function paperGrain(){
 const random=brush(1700),paper=surface(900,900);
 paper.fillStyle='#888';paper.fillRect(0,0,900,900);
 for(const size of [9,23,65,144,377,900]){
  const ctx=surface(size,size),pixels=ctx.createImageData(size,size);
  for(let i=0;i<pixels.data.length;i+=4){
   const v=random()*255;
   pixels.data.set([v,v,v,255],i)
  }
  ctx.putImageData(pixels,0,0);paper.globalAlpha=.18;
  paper.drawImage(ctx.canvas,0,0,900,900)
 }
 const pixels=paper.getImageData(0,0,900,900),d=pixels.data;
 for(let i=0;i<d.length;i+=4){
  const v=(d[i]-128)*.28;
  d[i]=246+v;d[i+1]=237+v;d[i+2]=216+v
 }
 paper.putImageData(pixels,0,0);
 paper.fillStyle='#795326';
 for(let i=0;i<10500;i++){
  paper.globalAlpha=.16*random();
  paper.fillRect(random()*900,random()*900,random()**4*6+.7,.8)
 }
 return c.createPattern(paper.canvas,'repeat')
}
const grain=paperGrain();
// The pigment creeps past the edge of the ink. Retrace the oval with
// fresh pressure and slightly different centres for every pass.
function oval(ctx,rx,ry,colour,rand){
 const slope=(rand()-.5)*.11;
 for(let i=0;i<12;i++){
  const dx=(rand()-.5)*2,dy=(rand()-.5)*2;
  const edge=i>8;
  ctx.beginPath();
  for(let j=0;j<=50;j++){
   const a=j*Math.PI/25;
   const y=Math.sin(a),x=Math.cos(a)*(1+.08*y);
   const r=1+Math.sin(a*3+slope*27)*.026+rand()*.034;
   const b=edge?1:.86+rand()*.19;
   ctx.lineTo(x*rx*r*b+dx+slope*ry*y,y*ry*r*b+dy)
  }
  ctx.closePath();
  if(edge){
   ctx.strokeStyle='#3e261c55';ctx.lineWidth=.42+rand()*.55;ctx.stroke()
  }else{ctx.fillStyle=colour;ctx.fill()}
 }
}
function write(ctx,text,size,seed,ink='#251b13'){
 const rand=brush(seed*3217);
 ctx.font=size+'px Brush';ctx.fillStyle=ink;
 ctx.textBaseline='alphabetic';ctx.textAlign='left';
 let y=-(text.length-1)*size*.465;
 for(const char of text){
  const m=ctx.measureText(char);
  ctx.save();ctx.translate((rand()-.5)*size*.14,y);
  ctx.transform(1+(rand()-.5)*.13,(rand()-.5)*.11,(rand()-.5)*.12,.96+rand()*.1,0,0);
  ctx.globalAlpha*=.88+.12*rand();
  ctx.fillText(char,(m.actualBoundingBoxLeft-m.actualBoundingBoxRight)/2,
   (m.actualBoundingBoxAscent-m.actualBoundingBoxDescent)/2);
  ctx.restore();y+=size*(.88+.10*rand())
 }
}
const crops=[
 [6,166,355,203],[444,50,244,329],[726,96,354,270],
 [14,475,322,202],[364,477,354,194],[748,494,336,179],
 [5,809,386,203],[393,764,330,277],[727,778,316,246],
 [8,1132,332,225],[362,1159,365,195],[753,1135,308,225]
];
function vignette(ctx,id,x,y,width){
 const [sx,sy,sw,sh]=crops[id];
 const height=width*sh/sw;
 ctx.drawImage(symbols,sx,sy,sw,sh,x-width/2,y-height/2,width,height)
}
const washes={temple:'#e7ad3920',shrine:'#d35e4322',other:'#579a9120'};
function stamp(site,size,art,side){
 const key=[size,art,side].join('/');
 if(site.impression?.key===key)return site.impression;
 const tall=site.jp.length*.93*size+size*.69;
 const wide=size*1.53;
 const width=Math.ceil(wide+art+10);
 const height=Math.ceil(Math.max(tall,art*crops[site.symbol][3]/crops[site.symbol][2])+9);
 const pen=surface(width*3,height*3);
 pen.scale(3,3);pen.translate(width/2,height/2);
 if(art)vignette(pen,site.symbol,side*(wide+2)/2,0,art);
 pen.translate(-side*art/2,0);
 pen.fillStyle='#fff4daea';pen.beginPath();pen.ellipse(0,0,wide*.49,tall*.49,0,0,7);pen.fill();
 oval(pen,wide/2,tall/2,washes[site.faith],brush(site.num*74));
 write(pen,site.jp,size,site.num);
 // Dry ink leaves tiny voids in broad downstrokes.
 const image=pen.getImageData(0,0,width*3,height*3),d=image.data,rand=brush(site.num);
 for(let i=3;i<d.length;i+=4)if(d[i])d[i]*=.78+.22*rand();
 pen.putImageData(image,0,0);
 Object.assign(pen.canvas.style,{width:width+'px',height:height+'px'});
 site.button.replaceChildren(pen.canvas);
 return site.impression={key,width,height}
}

// Short strokes pool on the ridge and run out towards the valley.
function hill(x,y,width,height,seed){
 const random=brush(seed);
 c.save();c.translate(x,y);c.scale(width,height);
 const wash=c.createLinearGradient(0,-1,0,.22);
 wash.addColorStop(0,'#71906b96');wash.addColorStop(.65,'#98a56648');wash.addColorStop(1,'#c2ad6a00');
 const curve=[];
 let drift=0;
 for(let i=0;i<=40;i++){
  drift=.76*drift+.116*(random()-.48);
  const t=i/40,s=Math.sin(Math.PI*t);
  curve.push([t-.5,drift-s*(.71+.19*Math.sin(seed+t*13)+.105*Math.sin(seed+t*22))])
 }
 c.beginPath();
 for(const [a,b] of curve)c.lineTo(a,b);
 c.lineTo(.5,.22);c.lineTo(-.5,.22);c.fillStyle=wash;c.fill();
 c.lineWidth=.74/height;c.strokeStyle='#4f5133aa';
 c.beginPath();
 for(const [a,b] of curve.slice(3,37))c.lineTo(a,b);
 c.stroke();
 for(let i=0;i<35;i++){
  const [a,b]=curve[8+Math.floor(random()*24)];
  c.beginPath();c.moveTo(a,b+.02);c.lineTo(a+random()*.028,b+random()*.45);
  c.lineWidth=.52/width;c.strokeStyle='#3c4a2938';c.stroke()
 }
 c.restore()
}
function village(x,y,seed,scale){
 const random=brush(seed);
 c.save();c.translate(x,y);c.scale(scale,scale);
 c.strokeStyle='#49352cb0';c.lineWidth=.69;
 const n=2+Math.floor(random()*4);
 for(let j=0;j<n;j++){
  const a=(j-(n-1)*.5)*8,b=random()*6;
  c.beginPath();
  c.moveTo(a-4,b);c.lineTo(a-3,b+4);c.lineTo(a+4,b+3.4);c.lineTo(a+4,b-1);
  c.fillStyle='#f7eedc';c.fill();c.stroke();
  c.beginPath();c.moveTo(a-5,b);c.lineTo(a-2,b-4);c.lineTo(a+4,b-5+random());
  c.lineTo(a+6,b-.7);c.lineTo(a-5,b);c.lineTo(a+1,b-4);
  c.fillStyle=random()<.5?'#ad956e9e':'#89827294';c.fill();c.stroke()
 }
 c.restore()
}

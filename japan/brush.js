'use strict';
// As on the Bugis chart, keep grain independent of the camera. Combine
// coarse washes with finer fibres and pores in a single reusable tile.
function surface(width,height){
 const tile=document.createElement('canvas');
 tile.width=width;tile.height=height;
 return tile.getContext('2d')
}
function paperGrain(){
 const random=brush(1700),paper=surface(900,900);
 paper.fillStyle='#888';paper.fillRect(0,0,900,900);
 for(const size of [9,23,65,144,377,900]){
  const ctx=surface(size,size),pixels=ctx.createImageData(size,size),rgba=pixels.data;
  for(let i=0;i<rgba.length;i+=4){
   const v=random()*255;
   rgba[i]=rgba[i+1]=rgba[i+2]=v;rgba[i+3]=255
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
// Let the index paint before making the paper. A cached map or an
// immediately opened building guide may need it before the timer runs.
let grain;
function paperPattern(){return grain??=paperGrain()}
firstPage.then(paperPattern);
// The pigment creeps past the edge of the ink. Retrace the oval with
// fresh pressure and slightly different centres for every pass.
function oval(ctx,rx,ry,colour,rand,small=false){
 // Give the small, untapered marks more pigment. Leave the wash
 // beneath the calligraphy pale enough for fine strokes to show.
 const taper=small?0:.08;
 colour+=small?'27':'1a';
 const slope=(rand()-.5)*.11;
 for(let i=0;i<12;i++){
  const dx=(rand()-.5)*2,dy=(rand()-.5)*2;
  const edge=i>8;
  ctx.beginPath();
  for(let j=0;j<=50;j++){
   const a=j*Math.PI/25;
   const y=Math.sin(a),x=Math.cos(a)*(1+taper*y);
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
const washes={temple:'#86509d',shrine:'#d84b32',other:'#54832d'};
// Four pixels of paper on each side leave a narrow gap between the
// two impressions. Integer widths keep the layout and both masks aligned.
function dimensions(site,size,art){
 const tall=site.jp.length*.93*size+size*.69,wide=size*1.53;
 const height=art*site.drawing[3]/site.drawing[2];
 return {tall,wide,height,bw:art+8,bh:Math.ceil(height+8),cw:Math.ceil(wide+8),ch:Math.ceil(tall+9)}
}
// Preserve the timberwork even where the paint has small gaps.
function stampOutline({data,width,height},building){
 const outline=new Path2D(),left=[],right=[],rows=[];
 let minX=width,maxX=0;
 // Follow the convex hull from the finial to the eaves. A road grazing
 // a stepped roof would otherwise leave a sliver of ink in each recess.
 function extend(side,x,y,sign){
  while(side.length>=2){
   const [a,b]=side.at(-2),[u,v]=side.at(-1);
   if(sign*((u-a)*(y-v)-(v-b)*(x-u))>0)break;
   side.pop()
  }
  side.push([x,y])
 }
 for(let y=0;y<height;y++){
  let a=0,b=width-1;
  const row=y*width;
  while(a<width&&data[(row+a)*4+3]<8)a++;
  if(a===width)continue;
  while(b>a&&data[(row+b)*4+3]<8)b--;
  if(building){
   minX=Math.min(minX,a);maxX=Math.max(maxX,b+1);
   rows.push({y,a,b:b+1,left:minX,right:maxX})
  }
  extend(left,a,y,-1);
  extend(right,b+1,y,1)
 }
 for(const [x,y] of left.concat(right.reverse()))outline.lineTo((x-width/2)/3,(y-height/2)/3);
 outline.closePath();
 if(!building)return {outline};
 // Let a crossing reach a lower roof beside a tall spire. Trace each
 // side towards its widest point from both ends, bridging the narrow
 // recesses under the eaves so no road shows through timberwork.
 const edge=new Path2D();
 minX=width;maxX=0;
 for(let i=rows.length-1;i>=0;i--){
  const row=rows[i];
  minX=Math.min(minX,row.a);maxX=Math.max(maxX,row.b);
  row.left=Math.max(minX,row.left);
  row.right=Math.min(maxX,row.right);
  edge.lineTo((row.left-width/2)/3,(row.y-height/2)/3)
 }
 for(const {right,y} of rows)edge.lineTo((right-width/2)/3,(y-height/2)/3);
 edge.closePath();
 return {outline,edge}
}
// [left, top, width, height] in pixels relative to each source drawing.
// Inset from the painted posts. Open gates extend below the drawing
// to admit the road, while Nanzen-ji has a solid sill.
const gateways={
 'nanzen-ji':[[56,115,8,12],[82,115,12,12],[111,115,7,12]],
 'to-ji':[[198,203,10,32]]
};
function stamp(site,size,art){
 const key=[size,art].join('/');
 if(site.impression?.key===key)return site.impression;
 const {tall,wide,height,bw,bh,cw,ch}=dimensions(site,size,art);
 const rand=brush(site.num);
 function print(w,h,draw,building=false){
  const pen=surface(w*3,h*3);
  pen.scale(3,3);pen.translate(w/2,h/2);
  draw(pen);
  // Dry ink leaves tiny voids in broad downstrokes.
  const image=pen.getImageData(0,0,w*3,h*3),d=image.data;
  for(let i=3;i<d.length;i+=4)if(d[i])d[i]*=.78+.22*rand();
  pen.putImageData(image,0,0);
  Object.assign(pen.canvas.style,{width:w+'px',height:h+'px'});
  return {canvas:pen.canvas,...stampOutline(image,building)}
 }
 const building=print(bw,bh,pen=>pen.drawImage(portraits,...site.drawing,-art/2,-height/2,art,height),true);
 const spans=gateways[site.slug];
 if(spans){
  const mask=building.mask=new Path2D(),unit=art/site.drawing[2];
  mask.rect(-bw,-bh,bw*2,bh*2);
  for(const [x,y,w,h] of spans)mask.rect(x*unit-art/2,y*unit-height/2,w*unit,h*unit)
 }
 // Leave the water beneath Megane Bridge visible through both spans.
 // Trace inside the masonry in the same source coordinates as the gates.
 if(site.slug==='megane-bridge'){
  const arches=new Path2D();
  arches.moveTo(31,86);arches.bezierCurveTo(36,44,115,17,110,86);
  arches.lineTo(110,116);arches.lineTo(31,116);arches.closePath();
  arches.moveTo(139,83);arches.bezierCurveTo(137,31,205,28,206,83);
  arches.lineTo(206,116);arches.lineTo(139,116);arches.closePath();
  const mask=building.arches=new Path2D();
  mask.rect(-bw,-bh,bw*2,bh*2);
  mask.addPath(arches,new DOMMatrix().translate(-art/2,-height/2).scale(art/site.drawing[2]))
 }
 // Many miniatures never have room for a caption on a regional map.
 // Keep the random sequence after printing the building for the first
 // frame in which its lettering is visible.
 let label;
 function caption(){
  return label??=print(cw,ch,pen=>{
   pen.fillStyle='#fff4daea';pen.beginPath();pen.ellipse(0,0,wide*.49,tall*.49,0,0,7);pen.fill();
   oval(pen,wide/2,tall/2,washes[site.faith],brush(site.num*74));
   write(pen,site.jp,size,site.num)
  })
 }
 return site.impression={key,building,caption}
}
function dotStamp(site){
 if(!site.dot){
  const ctx=surface(66,66);
  ctx.scale(3,3);ctx.translate(11,11);
  // A fine paper rim separates the ink from a road or river. Keep
  // the centre translucent so neighbouring impressions can build up.
  const rx=5.3,ry=8;
  ctx.beginPath();ctx.ellipse(0,0,rx,ry,0,0,2*Math.PI);
  ctx.strokeStyle='#fff8dfbb';ctx.lineWidth=4;ctx.stroke();
  oval(ctx,rx,ry,washes[site.faith],brush(site.num),true);
  ctx.canvas.style.width=ctx.canvas.style.height='22px';
  site.dot=ctx.canvas
 }
 return site.dot
}

// The first row of scenes.webp holds four boats. The other five
// hold villages, all centred on the same 144 by 96 cell.
function scene(pen,index,x,y,width){
 const height=width*96/144;
 pen.drawImage(scenes,index%4*144,Math.floor(index/4)*96,144,96,
  x-width/2,y-height/2,width,height)
}

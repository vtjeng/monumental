'use strict';
const east=.82; // longitude scale at the latitude of Kyoto
const maxScale=115000;
const villageCount=20,villageStart=550,ridgeStart=620;
// Include room to pan beyond the opening district. The build and the
// map use the same boundary to decide when the rest of the survey matters.
const kyotoView=[135.792,34.975,.228,.191];
function aroundKyoto(lon,lat,rx=0,ry=0){
 const [x,y,width,height]=kyotoView;
 return Math.abs(lon-x)+rx<width*1.5&&Math.abs(lat-y)+ry<height*1.5
}
function brush(seed){
 return ()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296)
}
function reliefScale(scale){return Math.min(1,.44+.56*Math.sqrt(scale/3200))}

// The build and renderer use the same skyline to measure and paint each ridge.
function ridgeProfile(lon,lat,value,local){
 const seed=Math.round(lon*1e5+lat*1e6),random=brush(seed);
 const size=local?72+64*random():46+42*random();
 const height=local?15+Math.min(25,value*.068):14+value*.005;
 const reach=Math.max(.525*size,.18*size+27);
 // The skyline extends farther above the foot than below it.
 const extent=box(lon,lat,reach+5,.76*height+5,0,-.5*height);
 return {lon,lat,seed,size,height,reach,extent}
}

// Tōkaidō bunken ezu, Kyoto University RB00011798, sheets 27–28.
// Each skyline has its own shoulders. The shorter strokes stop against
// the next spur and the dots follow the crest, leaving the foot blank.
function hill(x,y,width,height,seed,growth,c){
 const random=brush(seed);
 // Scale the finished profile. Resampling its pen strokes on every
 // zoom would change the random sequence, even moving whole trees.
 c.save();c.translate(x,y);c.scale(growth,growth);
 if(random()<.5)c.scale(-1,1);
 const tone=random();
 const ink=tone<.4?'#493624':'#3b372a';
 function ridge(left,foot,span,rise,back){
  const top=.27+random()*.43;
  const shoulder=top+(1-top)*(.31+.23*random());
  const depth=.18+random()*.27;
  const contour=[[0,0],[top*.43,.24+random()*.26],[top,.94+random()*.16],
   [(top+shoulder)*.5,.88-depth],[shoulder,.58+random()*.4],[1,random()*.18]];
  if(random()<.27)contour.splice(3,1);
  const line=[];
  let shake=0;
  for(let i=0;i<contour.length-1;i++){
   const [u,a]=contour[i],[v,b]=contour[i+1];
   const n=Math.ceil(span*(v-u)/1.6);
   for(let j=0;j<n;j++){
    const t=j/n;
    shake=.74*shake+(random()-.5)*.49;
    const f=i===0?t:i===contour.length-2?t*t:smooth(t);
    line.push([left+span*(u+(v-u)*t),foot-rise*(a+(b-a)*f)+shake])
   }
  }
  const path=new Path2D();
  for(const [px,py] of line)path.lineTo(px,py);
  const base=foot+rise*.24;
  const fill=new Path2D(path);
  fill.lineTo(left+span,base);fill.lineTo(left,base);
  const wash=c.createLinearGradient(0,foot-rise,0,base);
  // A broken patch of mineral colour on some slopes, like the Yamashiro
  // survey. Other summits have only a dry outline.
  wash.addColorStop(0,back?'#b6b999':tone<.33?'#91a78d':tone<.74?'#b2ba93':'#e0dac1');
  wash.addColorStop(.64,'#fff9ea96');wash.addColorStop(1,'#fff9ea00');
  c.fillStyle=wash;c.fill(fill);
  // Work back from the end of the stroke to vary nib pressure.
  for(let i=line.length-1;i>0;i--){
   const [px,py]=line[i];
   const pressure=Math.sin(Math.PI*i/line.length);
   c.beginPath();c.moveTo(...line[i-1]);c.lineTo(px,py);
   c.strokeStyle=ink;
   c.lineWidth=(.32+pressure*(back?.75:1.08))*(.68+.61*random());
   c.stroke();
   if(random()<.57||py>foot-rise*.44)continue;
   const count=1+Math.floor(random()*rise*.17);
   for(let k=0;k<count;k++){
    const qx=px+(random()-.5)*2,qy=py+2+k*2.15+random();
    if(qy>foot-1)break;
    c.beginPath();c.moveTo(qx,qy);c.lineTo(qx+.5+random()*1.15,qy-random()*.6);
    c.lineWidth=.61+random()*.87;c.stroke()
   }
  }
 }
 const layered=random();
 if(layered>.34)ridge(-width*.32,-height*.42,width*.81,height*.76,true);
 ridge(-width*.5,0,width*(.69+random()*.31),height,false);
 if(layered>.67)ridge(width*.025,height*.13,width*.5,height*.53,false);
 // Little groups of trees pick out a shoulder or a pass.
 if(width>60&&random()<.39){
  c.strokeStyle='#3d4132';
  for(let j=0,n=2+random()*3;j<n;j++){
   const px=width*.18+j*6,py=height*.18+random()*2;
   const rise=9+random()*9;
   c.beginPath();c.moveTo(px,py);c.lineTo(px+.4,py-rise);c.lineWidth=.84;c.stroke();
   for(let i=1;i<=5;i++){
    const y=py-rise+i*rise*.13;
    c.beginPath();c.moveTo(px-i*.47,y+random());c.lineTo(px,y-.5);c.lineTo(px+i*.49,y+random());
    c.lineWidth=.58+random()*.46;c.stroke()
   }
  }
 }
 c.restore()
}

'use strict';
// The two impressions in each row share coordinates and magnification.
// Centre, span, cap height, inclination and bow were measured on the scans.
const samples=[
 [15,[482,540,386,136],[
  ['CENTRAL',677,577,240,20,.012,0],
  ['PROVINCES',675,637,314,20,.014,0]]],
 [15,[278,304,546,206],[
  ['CENTRAL INDIA AGENCY',550,392,474,18.8,-.20,-72]]],
 [15,[42,136,386,186],[
  ['RAJPUTANA',235,178,344,19.7,.033,2],
  ['AGENCY',236,285,220,19.7,.027,0]]],
 [20,[414,117,386,91],[
  ['HYDERABAD',609,163,224,18.3,.011,0]]],
 [20,[321,445,386,91],[
  ['MYSORE',514,489,125.5,16.6,.02,0]]]
];
const scans=new Map();
function scan(plate){
 if(!scans.has(plate)){
  const image=new Image();
  image.src='plates/gazetteer-'+plate+'.jpg';
  scans.set(plate,image.decode().then(()=>image))
 }
 return scans.get(plate)
}
for(const [plate,[x,y,w,h],lines] of samples){
 const row=document.createElement('div');row.className='pair';
 document.querySelector('#proof').append(row);
 for(const original of [true,false]){
  const fig=document.createElement('figure'),title=document.createElement('figcaption');
  title.className='caption';title.textContent=original?'Imperial Gazetteer, 1909':'Redrawn for Monumental India';
  const sheet=document.createElement('canvas');
  sheet.width=w*3;sheet.height=h*3;
  sheet.role='img';sheet.setAttribute('aria-label',(original?'Plate '+plate+' · ':'Reconstruction · ')+lines.map(a=>a[0]).join(' '));
  fig.append(title,sheet);row.append(fig);
  const ctx=sheet.getContext('2d');ctx.scale(3,3);
  if(original){
   scan(plate).then(image=>ctx.drawImage(image,x,y,w,h,0,0,w,h));continue
  }
  for(const [str,cx,cy,span,height,angle,bow] of lines){
   const widths=Array.from(str,ch=>provincial[ch].width*height/100);
   const positions=capitalPositions(str,widths,span,bow);
   ctx.save();ctx.translate(cx-x,cy-y);ctx.rotate(angle);
   positions.forEach((u,i)=>{
    if(str[i]===' ')return;
    const k=u*2/span;
    ctx.save();ctx.translate(u,bow*(.5-k*k));ctx.rotate(-Math.atan(4*k*bow/span));
    setCapital(ctx,str[i],height,false);ctx.restore()
   });
   ctx.restore()
  }
 }
}

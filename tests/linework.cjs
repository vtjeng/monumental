// Geometry and camera regression checks. Run from the checkout with Node.
const fs=require('node:fs'),assert=require('node:assert/strict');
const read=name=>fs.readFileSync('dist/'+name+'.js','utf8');
const src=['geometry','monuments','terrain','map'].map(read).join('\n')+
 '\n'+read('atlas').split('const centreButton=')[0];
function check(){
 const blocks=penPaths();
 const details=[...new Set(blocks.map(layer=>layer.startZoom))].sort((a,b)=>a-b);
 assert.deepEqual(details,[0,1.25,1.65,2.25,3.65]);
 for(const start of details){
  assert.equal(detailOpacity(1,start),start?0:1);
  assert.equal(detailOpacity(start*2,start),1);
  if(start)assert(Math.abs(detailOpacity(start*1.5,start)-.5)<1e-6)
 }
 let full=0,overview=0;
 for(const line of blocks){
  const path=i=>blocks.pathsAt[i].subarray(line.offsets[i],line.limit[i]);
  const p=path(penScales.length-1),q=path(3);
  for(let i=0;i<penScales.length-1;i++){
   const smaller=path(i);
   let j=0,worst=0;
   for(let a=2;a<smaller.length;a+=2){
    const x=smaller[a-2],y=smaller[a-1],dx=smaller[a]-x,dy=smaller[a+1]-y;
    const denom=dx*dx+dy*dy||1;
    do{
     j+=2;
     assert(j<p.length);
     const u=p[j]-x,v=p[j+1]-y,t=Math.max(0,Math.min(1,(u*dx+v*dy)/denom));
     worst=Math.max(worst,Math.hypot((u-t*dx)*.93,v-t*dy))
    }while(p[j]!==smaller[a]||p[j+1]!==smaller[a+1])
   }
   assert.equal(j,p.length-2);
   assert(worst*penScales[i]/1000<.22,'visible discontinuity')
  }
  assert(p.length<=98&&p.length>=q.length&&q.length>=4);
  full+=p.length/2-1;overview+=q.length/2-1;
  assert(p[0]===q[0]&&p[1]===q[1]&&p.at(-2)===q.at(-2)&&p.at(-1)===q.at(-1));
  for(let i=0;i<p.length;i+=2){
   assert(line.left<=p[i]&&p[i]<=line.right&&line.bottom<=p[i+1]&&p[i+1]<=line.top)
  }
 }
 assert(full>300000&&overview<full*.5);
 for(let i=0;i<penScales.length;i++)assert.equal(blocks.at(-1).limit[i],blocks.pathsAt[i].length);
 console.log(overview+' overview segments, '+full+' detail segments');
 for(const site of sites)site.button={style:{}};
 let checks=0;
 for([w,h] of [[320,313],[390,456],[584,390],[944,840],[1760,1440]]){
  small=w<570||h<520;inset=small?15:33;
  base=Math.max(5.5,Math.min((w-2*inset-16)/28.25,(h-2*inset-9)/29.55));
  pinBase=Math.min(21,Math.max(small?(base<8.2?14:base<10.2?16:17):16,Math.round(11.8+base*.18)));
  layout();
  for(level of [1,9,24])for(const m of markers){
   const {x,y,z}=centreTarget(m);
   assert(z>=level&&z<=24);
   const X=m.a*z+w/2*(1-z)+(centreLon()-x)*base*z*.93+m.dx*inkRatio(z);
   const Y=m.b*z+h/2*(1-z)+(y-principal)*base*z+m.dy*inkRatio(z);
   assert(Math.hypot(X-w/2,Y-h/2)<.001,m.s.name);
   checks++
  }
 }
 console.log(checks+' camera targets centred');
}
new Function('document','Path2D','matchMedia','assert',src+'\n('+check+')()')(
 {querySelector:()=>({getContext:()=>({})})},class Path2D{moveTo(){}lineTo(){}closePath(){}},()=>({matches:true}),assert);

// Run the chart's own decoder and simplifier on the two shore layers.
// Retain extra samples of the existing curves, leaving the full pen intact.
const fs=require('node:fs');
const {defect}=require('./outline-check.js');
class Path {
 points=[];
 moveTo(x,y){this.points.push(x,y)}
 lineTo(x,y){this.points.push(x,y)}
 quadraticCurveTo(){}
}

function crossing(lines,unit,atScale){
 const points=[],spans=[];
 for(const line of lines){
  const {samples}=line,q=atScale(line,unit).p.points;
  if(!points.length)points.push(q[0],q[1]);
  let j=0;
  for(let i=2;i<q.length;i+=2){
   const a=j;
   do{j+=3}while(j<samples.length&&(samples[j]!==q[i]||samples[j+1]!==q[i+1]));
   if(j>=samples.length)throw Error('Simplified shore left its curve');
   points.push(q[i],q[i+1]);
   spans.push({line,a,b:j})
  }
 }
 const issue=defect(points,true);
 return issue?.ends.map(i=>spans[i/2-1])
}

function protect(lines,detail,atScale,lineSplit){
 // A new fixed point can also change how a coarser level simplifies.
 for(let unit=2;unit<=128;){
  const pair=crossing(lines,unit,atScale);
  if(!pair){unit*=2;continue}
  let changed=false;
  for(const {line,a,b} of pair){
   if(b===a+3)continue;
   const j=lineSplit(line.samples,a,b,-1);
   line.samples[j+2]=-Math.abs(line.samples[j+2]);
   (detail[line.index]??=[]).push(j/3);
   line.levels.clear();
   changed=true
  }
  if(!changed)throw Error('Crossing in the sampled shore near '+pair[0].line.index);
  unit=2
 }
}

async function build(coasts){
 const source=fs.readFileSync('indonesia/linework.js','utf8');
 const detail=[{},{}];
 const {paths,linesReady,atScale,lineSplit}=new Function('Path2D','coasts','riverZoom','shoreDetail','pigment','shoreMarks',
  source+'\nreturn {paths,linesReady,atScale,lineSplit}')(Path,coasts,[],detail,()=>()=>0,()=>[]);
 await linesReady;
 for(const [group,lines] of paths.entries()){
  let ring=[];
  for(const line of lines){
   ring.push(line);
   const first=ring[0].samples,last=line.samples;
   if(first[0]===last.at(-3)&&first[1]===last.at(-2)){
    protect(ring,detail[group],atScale,lineSplit);
    ring=[]
   }
  }
  if(ring.length)throw Error('Open shore in layer '+group)
 }
 return detail
}

build(JSON.parse(fs.readFileSync(0,'utf8'))).then(result=>console.log(JSON.stringify(result)));

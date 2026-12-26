const {index}=require('./map-paths.js');

// Check one mode at a time. Paths have no reliable route IDs, directions
// or station data. A lone end is not itself evidence of a missing link.
function checkRoutes(lines,tolerance){
 if(!lines.length)throw Error('No routes to check');
 const nodes=new Map(),ends=new Map(),issues=[];
 // Look roughly a kilometre around each end for possible near misses,
 // allowing a pixel of rounding in each drawing.
 const nearby=index(lines,.01,false);
 function node(x,y){
  const key=x+','+y;
  if(!nodes.has(key))nodes.set(key,{x,y,ends:[],incident:new Set()});
  return nodes.get(key)
 }
 for(const line of lines){
  const {points:q,start}=line;
  if(!Number.isFinite(start)||q.length<4)throw Error('Invalid route stroke');
  const pair=[node(q[0],q[1]),node(q.at(-2),q.at(-1))];
  ends.set(line,pair);
  for(const u of pair)u.ends.push(line)
 }
 for(const u of nodes.values()){
  nearby(u.x,u.y,(line,gap)=>{
   if(gap<=tolerance)u.incident.add(line)
  })
 }

 // A short spur can point back to its own junction. Follow any
 // intervening drawing chunks up to the first fork. Only discard
 // contacts at the join itself, never a nearby parallel alignment.
 function joins(u){
  const result=new Map();
  let here=u,line=u.ends[0];
  while(line){
   const [a,b]=ends.get(line);
   here=here===a?b:a;
   if(Math.hypot(here.x-u.x,here.y-u.y)>.01+tolerance)break;
   for(const next of here.incident)if(next!==line)result.set(next,here);
   if(here.ends.length!==2||here.incident.size!==2)break;
   line=here.ends.find(next=>next!==line);
  }
  return result
 }

 const pairs=new Set();
 for(const u of nodes.values()){
  if(u.ends.length!==1||u.incident.size!==1)continue;
  const {x,y}=u,connected=joins(u),candidates=new Map();
  nearby(x,y,(line,gap,a,b)=>{
   if(line!==u.ends[0]&&gap<(candidates.get(line)?.gap??Infinity))
    candidates.set(line,{gap,a,b})
  });
  let nearest=Infinity,target,other;
  for(const [line,{gap,a,b}] of candidates){
   const join=connected.get(line);
   if(join&&Math.hypot(a-join.x,b-join.y)<=tolerance)continue;
   if(gap<nearest){nearest=gap;target=[a,b];other=line}
  }
  if(!target)continue;
  // Both ends may report the same break. Keep the pair only once.
  const key=[[x,y],target].map(p=>p.map(v=>v.toFixed(5)).join(',')).sort().join(' ');
  if(pairs.has(key))continue;
  pairs.add(key);
  // If the last segment already crosses the nearby line, the pen ran
  // past it. We cannot infer a junction from that crossing.
  const own=u.ends[0],p=own.points,i=ends.get(own)[0]===u?2:p.length-4;
  const dx=p[i]-x,dy=p[i+1]-y,q=other.points;
  let kind='near';
  for(let j=2;j<q.length;j+=2){
   const ax=q[j-2]-x,ay=q[j-1]-y,sx=q[j]-q[j-2],sy=q[j+1]-q[j-1];
   const cross=dx*sy-dy*sx;
   if(!cross)continue;
   const t=(ax*sy-ay*sx)/cross,f=(ax*dy-ay*dx)/cross;
   if(t>=0&&t<=1&&f>=0&&f<=1){
    const join=connected.get(other);
    if(join&&Math.hypot(x+t*dx-join.x,y+t*dy-join.y)<=tolerance)continue;
    kind='past';break
   }
  }
  issues.push({kind,a:[x,y],b:target})
 }

 // A connecting section that arrives late leaves two loose ends visible
 // together. Follow it through drawing chunks, stopping at forks. An
 // intersection of two path interiors cannot create a connection.
 const stages=[...new Set(lines.map(l=>l.start))].sort((a,b)=>a-b);
 for(const at of stages.slice(0,-1)){
  const open=new Map();
  for(const u of nodes.values()){
   const visible=u.ends.filter(l=>l.start<=at);
   if(visible.length===1&&[...u.incident].every(l=>l===visible[0]||l.start>at))
    open.set(u,visible[0])
  }
  const walked=new Set();
  for(const [a,first] of open)for(const link of a.ends){
   if(link.start<=at||walked.has(link))continue;
   let here=a,line=link,until=0;
   while(line&&line.start>at&&!walked.has(line)){
    walked.add(line);
    until=Math.max(until,line.start);
    const [u,v]=ends.get(line),b=here===u?v:u;
    if(open.has(b)){
     if(first!==open.get(b))issues.push({kind:'late',a:[a.x,a.y],b:[b.x,b.y],at,until});
     break
    }
    if(b.ends.length!==2||b.incident.size!==2)break;
    here=b;
    line=b.ends.find(next=>next!==line)
   }
  }
 }
 return issues
}
module.exports={checkRoutes};

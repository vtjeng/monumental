function straddles({x,y,u,v},other){
 const side=(a,b)=>(u-x)*(b-y)-(v-y)*(a-x);
 return side(other.x,other.y)*side(other.u,other.v)<0
}

function defect(points,stroke=false){
 const edges=[];
 let area=0;
 for(let i=2;i<points.length;i+=2){
  const x=points[i-2],y=points[i-1],u=points[i],v=points[i+1];
  if(x===u&&y===v)continue;
  area+=(x-points[0])*(v-points[1])-(y-points[1])*(u-points[0]);
  edges.push({end:i,x,y,u,v,left:Math.min(x,u),right:Math.max(x,u)})
 }
 edges.sort((a,b)=>a.left-b.left);
 // Only compare segments that overlap horizontally. A shared tip
 // or a tangency alone is insufficient evidence of a crossing.
 for(let i=0;i<edges.length;i++){
  const a=edges[i];
  for(let j=i+1;j<edges.length&&edges[j].left<=a.right;j++){
   const b=edges[j];
   if(!stroke&&a.x===b.u&&a.y===b.v&&a.u===b.x&&a.v===b.y)return {...a,reason:'retraces an edge'};
   if(straddles(a,b)&&straddles(b,a))return {...a,ends:[a.end,b.end],reason:'crosses itself'}
  }
 }
 if(!stroke&&!area)return {x:points[0],y:points[1],reason:'encloses no area'}
}

module.exports={defect};

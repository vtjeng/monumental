import assert from 'node:assert/strict';

// Keep each survey's precision. Encoding steps between neighbours shrinks
// the transfer without rounding away bends or moving a settlement.
export function coordinate(value,units){
 const n=Math.round(value*units);
 assert.equal(n/units,value);
 return n
}
// Encoded polylines store each signed step in five-bit groups. Keep
// the source precision and longitude-first order of all three maps.
export function packLine(line,units){
 const last=[0,0];
 let path='';
 for(let i=0;i<line.length;i++){
  const axis=i%2,n=coordinate(line[i],units);
  const step=n-last[axis];
  last[axis]=n;
  let value=(step<<1)^(step>>31);
  while(value>=32){
   path+=String.fromCharCode(63+32+(value&31));
   value>>>=5
  }
  path+=String.fromCharCode(63+value)
 }
 return path
}
// Included in the staged survey scripts.
export function unpackLine(path,units){
 const points=[];
 let x=0,y=0,i=0;
 function read(){
  let byte,n=0,shift=0;
  do{
   byte=path.charCodeAt(i++)-63;
   n|=(byte&31)<<shift;
   shift+=5
  }while(byte>=32);
  return (n>>>1)^-(n&1)
 }
 while(i<path.length)points.push((x+=read())/units,(y+=read())/units);
 return points
}

// Keep names and repeated features together for compression. Towns,
// summits and landmarks all start with a name, longitude and latitude.
export function packPlaces(rows){
 const names=rows.map(([name])=>name);
 const points=rows.flatMap(([,x,y])=>[x,y]);
 const columns=rows[0].slice(3).map((_,i)=>rows.map(row=>row[i+3]));
 return [names,packLine(points,1e4),...columns]
}
export function unpackPlaces([names,path,...columns]){
 const points=unpackLine(path,1e4);
 return names.map((name,i)=>{
  const place=[name,points[2*i],points[2*i+1]];
  for(const column of columns)place.push(column[i]);
  return place
 })
}

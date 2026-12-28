import { readFileSync,writeFileSync } from 'node:fs';
import { packLine,unpackLine,packPlaces,unpackPlaces } from './coordinates.mjs';

// These pilgrimage towns take priority over ordinary places. Keep their
// survey positions and indices on the first sheet even while the detailed
// gazetteer is in transit. Match coordinates to disambiguate namesakes.
export function prepareIndia(){
 const source=readFileSync('india/districts.js','utf8');
 const {localTowns,roadLines}=new Function(source+'\nreturn {localTowns,roadLines}')();
 const centres=new Map([
  ['Pushkar',[74.55,26.49]],['Nathdwara',[73.82,24.94]],['Osian',[72.91,26.73]],
  ['Palitana',[71.82,21.53]],['Dwarka',[68.97,22.24]],['Pandharpur',[75.33,17.68]],
  ['Haridwar',[78.16,29.95]],['Rishikesh',[78.29,30.11]],['Kedarnath',[79.07,30.72]],
  ['Vrindavan',[77.70,27.58]],['Bodh Gaya',[84.99,24.70]],['Rajgir',[85.42,25.03]],
  ['Kushinagar',[83.89,26.74]],['Sanchi',[77.58,23.50]],['Rameswaram',[79.31,9.29]],
  ['Sringeri',[75.25,13.42]],['Gokarna',[74.32,14.55]],['Srirangam',[78.70,10.86]]
 ]);
 const promoted=[];
 for(const [i,place] of localTowns.entries()){
  const [name,lon,lat]=place;
  const near=centres.get(name.normalize('NFD').replace(/[\u0300-\u036f]/g,''));
  if(near&&Math.abs(lon-near[0])<.02&&Math.abs(lat-near[1])<.02)promoted.push([i,place])
 }
 const credits=source.match(/^(?:\/\/[^\n]*\n)+/)[0];
 for(const road of roadLines)road[1]=packLine(road[1],1e4);
 writeFileSync('public/india/districts.js',`${credits}const pilgrimageTowns=new Map(${JSON.stringify(promoted)});
const roadLines=${JSON.stringify(roadLines)};
${unpackLine}
for(const road of roadLines)road[1]=unpackLine(road[1],1e4);
${unpackPlaces}
`);
 writeFileSync('public/india/villages.json',JSON.stringify(packPlaces(localTowns)))
}

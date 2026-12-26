// Use the same gazetteer for survey discovery and review of the finished plate.
module.exports=(read,localTowns)=>new Function('localTowns',read('monuments.js')+'\n'+read('towns.js')+'\n'+read('landmarks.js')+`
 return [...sites.map(s=>[s.name,s.lon,s.lat,'monument']),
  ...summits.map(([name,x,y])=>[name,x,y,'peak']),
  ...[...cities,...extraTowns,...localTowns].map(([name,x,y])=>[name,x,y,'town']),...landmarks]
`)(localTowns);

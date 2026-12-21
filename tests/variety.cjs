const assert=require('node:assert/strict'),fs=require('node:fs');
const {sampleDistricts,detailScales,variety}=new Function(fs.readFileSync('tests/variety.js','utf8')+
 ';return {sampleDistricts,detailScales,variety}')();

// One dense cell by a monument, one away from it, and two outlying cells.
// A neighbour in the next cell should not produce a duplicate close-up.
const towns=[['near',0,0],['near2',.1,0],['near3',.2,0],['dense',2.9,0],
 ['dense2',2.8,0],['next',3.1,0],['far',8,0],['mid',5,0]];
const sample=n=>sampleDistricts(towns,[{lon:0,lat:0}],n).map(p=>p.name);
assert.deepEqual(sample(2),['dense','far']);
assert.deepEqual(sample(20),['dense','far','mid']);
assert.deepEqual(detailScales(800,20,40),[['4',10],['2',20],['max',40]]);
assert.deepEqual(detailScales(800,20,8),[['max',8]]);

assert.equal(variety(7,1000,[],[]).status,'sparse');
assert.equal(variety(8,1000,[],[]).status,'review');
assert.equal(variety(4,390,['river'],[]).status,'review');
assert.equal(variety(8,1000,['lake'],['lake','lake']).status,'review');
assert.deepEqual(variety(8,1000,['inland-water'],['lake']).kinds,['lake']);
assert.deepEqual(variety(8,1000,['inland-water'],[]).kinds,['inland-water']);
assert.equal(variety(8,1000,['coast','river'],[]).status,'mixed');
assert.equal(variety(8,1000,[],['wood','fort']).status,'mixed');
assert.equal(variety(8,1000,['river'],['market']).status,'mixed');
console.log('District sampling, close-up scales and feature variety passed');

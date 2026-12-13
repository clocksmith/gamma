import fs from 'node:fs';
import assert from 'node:assert/strict';
import {choose} from './select.mjs';
import {decode} from './curve.mjs';
import {randomPairs} from './alternatives.mjs';
const fit=JSON.parse(fs.readFileSync('fit.json'));
const pp=choose(fit.map(r=>({key:new Float32Array(Uint8Array.from(Buffer.from(r.key,'base64')).buffer),y:r.y})));
const cols=new Set(pp.flatMap(({k})=>[k*2,k*2+1]));
assert.equal(cols.size,64);
for(const filename of process.argv.slice(2)){
 const rows=fs.readFileSync(filename,'utf8').trim().split('\n').map(JSON.parse);
 const trials=rows.filter(q=>q.type==='packet'||(q.type==='on'&&q.arm==='random'));
 for(const r of trials){
  const {amp,packet}=r.details??r;
  const {cols,f}=decode(rows[0].pin,Buffer.from(packet,'base64'));
  const pairs=r.arm==='random'?randomPairs():pp;
  assert.equal(f,r.f??1);
  for(const [j,[k,g,h]] of cols.entries()){
    assert.equal(k,pairs[j].k);
    assert.equal(g,r.sign*pairs[j].g*amp);
    assert.equal(h,f===2?-r.sign*pairs[j].g*Math.round(2*amp/(1+(amp/16384)**2)):r.sign*pairs[j].h*amp);
  }
 }
}
console.log('Verified decoded sites, strengths, paired columns and sign conventions');

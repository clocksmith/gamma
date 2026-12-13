import {compile,decode,lattice,change} from './lattice.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createHash} from 'node:crypto';

const path='../inkling_warp_v1/fresh/choices.json';
const pin='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
const bundle={};
for(const [task,c] of Object.entries(JSON.parse(fs.readFileSync(path)))){
  const p=compile(c);
  const rows=decode(p,pin);
  for(const [i,r] of rows.entries()){
    assert.deepEqual(r.contrasts,c.positions[i].map(x=>x[2]));
    assert.equal(r.mid,c.positions[i][1][0]);
  }
  assert.throws(()=>decode(p,'0'.repeat(64)));
  for(let i=0;i<p.length;i++){
    p[i]^=1;
    assert.throws(()=>decode(p,pin));
    p[i]^=1;
  }
  bundle[task]=p.toString('hex');
  console.log(task,p.length,createHash('sha256').update(p).digest('hex'));
}
const w=lattice(new Float32Array([1,-.5,.25,-2]),2);
const a=[-.5,.25,1,-.5], b=[-.5,.2,1,-.3];
const old=w.q.slice();
for(const d of [[0,0,0,100],[0,0,0,NaN],[0,0,0,-100]]){
  assert.throws(()=>change(w,d,1,1),RangeError);
  assert.deepEqual(w.q,old);
}
change(w,b,.05,1);
const B=w.q.slice();
change(w,b,.05,-1);
change(w,a,.125,1);
change(w,b,.05,1);
change(w,a,.125,-1);
assert.deepEqual(w.q,B);
change(w,b,.05,-1);
assert.deepEqual(w.q,old);
assert.throws(()=>lattice([0,0],2));
process.stdout.write('Packet corruption, inverse, bounds and fixed-key unload checks passed.\n');
if(process.argv.includes('--write'))fs.writeFileSync('packets.json',JSON.stringify(bundle)+'\n');
else assert.deepEqual(bundle,JSON.parse(fs.readFileSync('packets.json')));

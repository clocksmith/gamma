import {encode} from './contrast.mjs';
import assert from 'node:assert/strict';
const fit=['NO','YES','YES','NO'].map((label,i)=>({pair:i>>1,label}));
const keys=fit.map(({label})=>Float64Array.from({length:3072},(_,i)=>1+(label==='YES'?1:-1)*(i%2?1:-1)*.01));
const args=[[keys,keys],fit,'ab'.repeat(32),{YES:1,NO:2}];
const {packet,diagnostics}=encode(...args);
assert.equal(packet.length,500);
assert.deepEqual(packet,encode(...args).packet);
for(const d of diagnostics){
  assert(Math.abs(d.meanProjection)<1e-7);
  assert(d.fitProjections.every((v,i)=>(v>0)===(fit[i].label==='NO')));
}
assert.throws(()=>encode([keys,keys],fit.map(r=>({...r,label:'YES'})),...args.slice(2)));

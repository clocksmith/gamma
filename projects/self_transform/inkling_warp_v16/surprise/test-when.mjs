import assert from 'node:assert/strict';
import {lessons} from './when.mjs';
const observe=lessons();
const first={novel:true,error:false,keep:true};
const omit={novel:false,error:false,keep:false};
const miss={novel:false,error:true,keep:true};
for(const args of [[1,'j07','00','00'],[0,'j1','00','00'],[0,'j07','00',null],[0,'j07','2','01']]){
  assert.throws(()=>observe(...args));
}
let k=0;
for(const target of ['00','01','10','11']){
  assert.deepEqual(observe(k++,'j20',target,target),first);
  assert.deepEqual(observe(k++,'j20',target,target),omit);
  assert.deepEqual(observe(k++,'j07',target,target),first);
  for(const answer of ['11','10','01','00'])
    assert.deepEqual(observe(k++,'j20',answer,target),target===answer?omit:miss);
}
const both=observe(k++,'j08','00','01');
assert.deepEqual(both,{novel:true,error:true,keep:true});
assert.throws(()=>observe(k-1,'j08','00','01'));
assert.deepEqual(observe(k,'j08','01','01'),omit);
assert.deepEqual(lessons()(0,'j20','00','00'),first);
console.log('First pairs, repeated confirmations, corrections, ordering, job isolation and reset passed.');

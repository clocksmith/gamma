import assert from 'node:assert/strict';
import {track} from './views.mjs';
let x='a',n=0,interrupt=false,fail=false;
let pause;
const device={
  async restore(item,check){
    if(interrupt){await new Promise(res=>{pause=res;});}
    n++;x=item.snap.signature;
    if(fail)throw Error('aborted');
  },
  async signature(){return x;},
};
for(const k of ['reset','push','choose','probe']) device[k]=async()=>{x=k;if(fail)throw Error('aborted');};
for(const strict of [true,false]){
  const base={snap:{signature:'a'}},other={snap:{signature:'a'}};
  const {device:io,settle}=track(device,strict);
  assert((await settle(base)).restored);
  const start=n;
  assert(!(await settle(base)).restored);
  assert.equal(start,n);
  assert((await settle(other)).restored);
  other.snap={signature:'a'};
  assert((await settle(other)).restored);
  other.snap.signature='b';
  assert((await settle(other)).restored);
  await io.restore(other);
  assert((await settle(other)).restored);
  await io.restore(base,true);
  assert(!(await settle(base)).restored);
  for(const k of ['reset','push','choose','probe','restore']){
    if(k!=='restore'){
      await io[k]();
      assert((await settle(base)).restored);
    }
    fail=true;await assert.rejects(io[k](other,true),/aborted/);fail=false;
    assert((await settle(base)).restored);
    assert.equal(x,'a');
  }
  interrupt=true;
  const call=io.restore(other,true);
  await assert.rejects(settle(other));
  await assert.rejects(io.reset(),/Overlapping/);
  pause();await call;interrupt=false;
  assert(!(await settle(other)).restored);
  if(strict){
    x='corrupted';
    await assert.rejects(settle(other),/equal/);
    assert((await settle(other)).restored);
  }
}
console.log('Same and substituted snapshots, all writers, rejected writes, concurrency and readback passed.');

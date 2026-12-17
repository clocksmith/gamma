// This scheduler and token test exercises the actual worker with deterministic model stubs.
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';

for(const folder of process.argv.slice(2)){
  const {run}=await import(pathToFileURL(resolve(folder,'worker/doppler/review.mjs')));
  const pack=JSON.parse(readFileSync(resolve(folder,'inputs.json')));
  const h=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
  const logs=[];
  let seq=[],used=0;
  const identity='sha256:'+h('local');
  const push=async ids=>{seq.push(...ids);};
  const reset=async()=>{seq=[];};
  const cache=async(ids,kind)=>{
    assert.deepEqual(seq,ids);
    const name=kind[1];
    if(/^j\d\d$/.test(name)){
      const prefix=pack.arm==='isolated'?[]:pack.chat;
      assert.deepEqual(seq,prefix.concat(pack.role,pack.headers[name],pack.work[name]));
    }
    used++;
    let alive=true;
    return {ids,ticket:h([ids,kind]),snap:{n:ids.length,signature:h(ids),size:ids.length*8,
      destroy:()=>{assert(alive);alive=false;used--;}}};
  };
  const restore=async item=>{seq=item.ids.slice();assert(h(seq)===item.snap.signature);};
  await run({identity,pack,reset,push,cache,restore,activity:()=>0,mem:()=>({}),
    stats:n=>({visits:n*48,routes:h([seq,n])}),
    probe:async(a,b,c,root)=>{await restore(root);return [h(seq)];},
    choose:async ids=>{await push(ids);return {chosen:'1',hash:h(seq)};},
    shelf:()=>({retained:{slots:used,bufferBytes:used*8}}),
    log:(event,fields)=>logs.push({event,...fields})});
  const k=Object.keys(pack.work).length,n=pack.cases.length;
  assert.equal(used,0);
  const answers=logs.filter(x=>x.event==='answer');
  assert.equal(answers.filter(x=>x.cold).length,k);
  assert.equal(answers.filter(x=>x.repeat).length,k);
  assert.equal(answers.length,k+n);
  const done=logs.find(x=>x.event==='closed');assert.equal(done.seen,k+n);
  console.log(folder,pack.arm,k,'imports',n,'originals',k,'repeats');
}

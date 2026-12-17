// Exercise the actual scheduler, cold reattachment, stop tokens, timing records and cleanup.
// The model calls here are deterministic stubs, never scores or speed evidence.
import {mkdtempSync,readFileSync,readdirSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const path=resolve(process.argv[2]);
const {run}=await import(pathToFileURL(resolve(path,'worker/doppler/review.mjs')));
const pack=JSON.parse(readFileSync(resolve(path,'inputs.json')));
const h=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const out=mkdtempSync(resolve(tmpdir(),'notes-'));
const logs=[];
let seq=[],live=0,calls=0;
const identity='sha256:'+h('local');
const push=async ids=>{seq=seq.concat(ids);};
const reset=async()=>{seq=[];};
const cache=async(ids,kind)=>{
  assert.deepEqual(seq,ids);
  live++;
  let alive=true;
  return {ids,ticket:h([ids,kind]),snap:{n:ids.length,signature:h(ids),size:ids.length*8,
      destroy:()=>{assert(alive);alive=false;live--;}}};
};
const restore=async item=>{seq=item.ids.slice();assert(h(seq)===item.snap.signature);};
try{
  await run({identity,pack,out,reset,push,cache,restore,activity:()=>0,mem:()=>({}),
    stats:n=>({visits:n*48,routes:h(n)}),
    probe:async(a,b,c,root)=>{await restore(root);return [h(seq)];},
    choose:async input=>{
      await push(input);calls++;
      const x=[19,198,12,11,200010][(calls-1)%5];
      return {unrestricted:x,hash:h(seq)};
    },log:(event,fields)=>logs.push({event,...fields})});
  assert.equal(calls,pack.tasks.length*5);
  assert.equal(live,0);
  assert.equal(seq.length,0);
  const notes=logs.filter(x=>x.event==='learned');
  assert.equal(notes.length,pack.tasks.length);
  for(const t of notes){
    assert.deepEqual(t.records.map(q=>q.words),[[19],[12,11]]);
    assert.deepEqual(t.records.map(q=>q.stop),[198,200010]);
    assert.equal(createHash('sha256').update(readFileSync(resolve(out,t.job+'.note'))).digest('hex'),t.signature);
  }
  assert.equal(readdirSync(out).length,notes.length);
  assert.equal(logs.at(-1).event,'closed');
  assert.equal(logs.at(-1).attempts,notes.length);
  console.log('scheduled practice requests',notes.length,'released buffers',live===0);
}finally{
  // Only remove the fresh, private mock output created above.
  rmSync(out,{recursive:true});
}

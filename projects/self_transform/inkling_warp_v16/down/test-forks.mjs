// Run the actual branch logic on the private practice input, with a deterministic stub.
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {readFileSync,rmSync,mkdtempSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]);
const h=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const {run}=await import(pathToFileURL(join(dir,'worker/doppler/review.mjs')));
const {BYTES}=await import(pathToFileURL(join(dir,'worker/doppler/states.mjs')));
const p=JSON.parse(readFileSync(join(dir,'inputs.json'),'utf8'));
assert.equal(p.mode,'smoke');
const out=mkdtempSync(join(tmpdir(),'self-transform-forks-'));
const seen=[];
let seq=[],slots=0,armed=0;
const push=async xs=>seq.push(...xs);
const reset=async()=>{seq=[];};
const restore=async x=>{assert.equal(x.ticket,h(x.ids));seq=x.ids.slice();};
const cache=async ids=>{
  assert.deepEqual(ids,seq);slots++;
  let open=true;
  return {ids,ticket:h(ids),snap:{signature:h(ids),size:ids.length*4,
    destroy(){assert(open);open=false;slots--;}}};
};
const choose=async ids=>{
  await push(ids);assert.equal(seq.length,armed);armed=0;
  return {chosen:h(seq)[0]<'8'?'0':'1',hash:h(seq)};
};
const deviceReader={arm:n=>{assert(!armed);armed=n;},
  finish:async()=>Buffer.alloc(BYTES,parseInt(h(seq).slice(0,2),16))};
try{
  await run({identity:'sha256:'+h('local'),out,pack:p,deviceReader,
    reset,restore,push,choose,cache,mem:()=>({}),activity:()=>0,
    log:(event,fields)=>seen.push({event,...fields}),stats:n=>({visits:48*n,routes:h(seq)}),
    probe:async(_,__,___,x)=>{await restore(x);return [h(seq)];}});
  assert.equal(slots,0);
  const results=seen.filter(x=>x.event==='fork');
  assert.equal(results.length,8);
  const work=new Map(),demo=p.grammar;
  for(const [k,row] of results.entries()){
    const i=row.i;
    const q=p.cases[i];
    const history=work.get(q.job)??p.chat.concat(p.role,p.headers[q.job]);
    const first=history.concat(q.message,demo.parts[0]);
    assert.equal(row.answers[0].reply.hash,h(first));
    for(const t of [0,1]){
      const b=first.concat([demo.tokens[t]],demo.parts[1]);
      assert.equal(row.answers[1+t].reply.hash,h(b));
    }
    if(k<4){
      const [a,b]=p.feedback[k];
      work.set(q.job,first.concat([demo.tokens[a]],demo.parts[1],[demo.tokens[b]],demo.end));
    }
  }
  assert.equal(readFileSync(join(out,'samples.f32')).length,8*3*BYTES);
  assert.equal(seen.find(x=>x.event==='closed').seen,8);
  console.log('8 requests, all 24 branch prefixes, two history repeats and buffer cleanup passed');
}finally{rmSync(out,{force:true,recursive:true});}

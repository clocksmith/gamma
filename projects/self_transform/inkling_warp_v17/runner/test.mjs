// Exact token histories, actual Reploid scheduling, synthetic GPU tensors.
import assert from 'node:assert/strict';
import {mkdtempSync,readFileSync,statSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {rmSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const hash=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');

async function exercise(folder){
  const active=readFileSync(join(folder,'worker/doppler/study.mjs'),'utf8');
  const {run}=await import(pathToFileURL(resolve(folder,'worker/doppler/review.mjs')));
  const pack=JSON.parse(readFileSync(join(folder,'inputs.json')));
  assert(active.includes("assert.equal(pack.mode,'"+pack.mode+"');assert.equal(sequence,pack.toy?'0':'2');"));
  assert(active.includes("assert.equal(sha(input),'"+createHash('sha256').update(readFileSync(join(folder,'inputs.json'))).digest('hex')+"');"));
  const out=mkdtempSync(join(tmpdir(),'paired-'));
  try{
  const ledger=[];
  let history=[],count=0,armed=null,live=0,spent=0;
  const io={out,identity:'sha256:'+hash('model'),pack,log:(event,data)=>ledger.push({event,...data}),mem:()=>({}),
    async reset(){history=[];count=0;},activity(){return 0;},
    stats(n){assert.equal(count,n);return {visits:48*n,routes:hash(history),upload:0,dispatchGroups:n};},
    shelf(){return {lessons:{retained:{slots:live,bufferBytes:spent}}};},
    deviceReader:{arm(n){assert(!armed);armed=n;},async finish(){
      assert.equal(history.length,armed);armed=null;return Buffer.alloc(55296,history.at(-1)%251);
    }},
    async push(ids){history.push(...ids);count+=ids.length;},
    async choose(ids,opts){
      await io.push(ids);
      const signature=hash(history);
      const scores=opts.map((v,i)=>parseInt(signature.slice(i*4,i*4+4),16));
      return {scores,hash:signature,chosen:opts[scores.indexOf(Math.max(...scores))]};
    },
    async cache(ids){
      assert.deepEqual(ids,history);let alive=true;
      live++;spent+=ids.length;
      return {ids,snap:{signature:hash(ids),verify(){assert(alive);},
        destroy(){assert(alive);alive=false;live--;spent-=ids.length;}}};
    },
    async restore(v){
      v.snap.verify();assert.equal(v.snap.signature,hash(v.ids));history=v.ids.slice();count=0;
    },
    async probe(a,b,c,item){
      item.snap.verify();assert.deepEqual(item.ids,pack.chat);return [{chosen:'unit'},{chosen:'local'}];
    }
  };
  await run(io);
  assert.equal(live,0);assert.equal(spent,0);
  const of=e=>ledger.filter(v=>v.event===e);
  const n=pack.cases.length,k=Object.keys(pack.headers).length;
  const a=of('advice');
  assert.equal(a.length,n+k+2*Number(pack.mode!=='plain'));
  assert.equal(of('confirmed').length,pack.feedback.length);
  assert.equal(of('settled').length,a.length);
  const bytes=a.flatMap(x=>x.views).reduce((b,v)=>b+55296*v.fields.length,0);
  assert.equal(statSync(join(out,'features.f32')).size,bytes);
  assert.equal(of('restored')[0].count,bytes);
  console.log(pack.mode,a.length,'requests and',bytes,'observation bytes checked');
  assert.equal(of('released')[0].retained.slots,0);
  const path=of('exported')[0].receipts;
  for(const [name,pin] of Object.entries(path)){
    const b=readFileSync(join(out,name+'.lesson'));
    assert.equal(createHash('sha256').update(b).digest('hex'),pin);
    const x=JSON.parse(b);
    const taught=pack.cases.filter(q=>q.job===name.split('-')[0]&&q.i<pack.feedback.length);
    assert.deepEqual(x.lessons,taught.map(q=>({id:q.id,text:q.text,ans:pack.feedback[q.i][x.project]})));
  }
  return a.filter(x=>x.kind==='survivor').map(x=>x.views[0]);
  }finally{rmSync(out,{recursive:true});}
}
let alone;
for(const p of process.argv.slice(2)){
  const recovered=await exercise(p);
  if(!recovered.length)continue;
  const compare=recovered.map(({offset,load,ms,...vote})=>vote);
  if(!alone)alone=compare;
  else assert.deepEqual(compare,alone);
}

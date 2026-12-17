import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import {tmpdir} from 'node:os';
import {pathToFileURL} from 'node:url';
import {resolve,join} from 'node:path';
import {readFileSync,mkdtempSync,rmSync} from 'node:fs';
const model='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
const key=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');

for(const argument of process.argv.slice(2)){
  const root=resolve(argument);
  const {run}=await import(pathToFileURL(join(root,'worker/doppler/review.mjs')));
  const pack=JSON.parse(readFileSync(join(root,'inputs.json')));
  const out=mkdtempSync(join(tmpdir(),'inkling-book-'));
  let tokens=[],pending=null,live=0,hi=0,prefix=0;
  const events=[];
  const log=(event,r)=>events.push({event,...r});
  const stats=n=>{
    assert.equal(tokens.length-prefix,n);
    return {routes:key(tokens),visits:n*48};
  };
  const reset=async()=>{tokens=[];prefix=0;};
  const restore=async entry=>{tokens=entry.ids.slice();prefix=tokens.length;};
  const push=async ids=>tokens.push(...ids);
  const choose=async(ids,options)=>{
    await push(ids);
    const hash=key(tokens),a=(parseInt(hash.slice(0,4),16)%999-500)/80;
    return {hash,scores:[0,a],chosen:options[Number(a>0)]};
  };
  const deviceReader={
    arm(n){assert.equal(pending,null);pending=n;},
    async finish(){
      assert.equal(pending,tokens.length);
      pending=null;
      const v=new Float32Array(13824);
      const p=tokens[tokens.length-5];
      for(let i=0;i<v.length;i++)v[i]=((i*11+p+tokens.length)%97-40)/39;
      return Buffer.from(v.buffer);
    }
  };
  const cache=async(ids,k)=>{
    assert.deepEqual(tokens,ids);
    live++;hi=Math.max(live,hi);
    let alive=true;
    return {ticket:key(k),ids,snap:{signature:key(tokens),destroy(){assert(alive);live--;alive=false;}}};
  };
  const shelf=()=>({retained:{slots:live,bufferBytes:live*2},peaks:{slots:hi}});
  const probe=async(h,d,arm,s,phase)=>{
    await restore(s);
    const report=[{hash:key(tokens)}];
    log('recall',{phase,report});
    return report;
  };
  try{
    await run({identity:'sha256:'+model,shelf,pack,deviceReader,out,reset,restore,push,choose,cache,log,
               mem:()=>({}),stats,probe,activity:()=>0});
    const group=k=>events.filter(e=>e.event===k);
    const n=pack.mode==='smoke'?2:20;
    assert.equal(group('answer').filter(x=>x.kind==='apply').length,pack.cases.length-pack.feedback.length);
    assert.equal(group('checked').length,n/2);
    assert.equal(group('revision').length,n*2+(n===2?4:0));
    assert.equal(group('learn').length,pack.feedback.length);
    assert.equal(group('returned').length,1);
    assert.equal(group('cancelled').length,1);
    assert.equal(group('observed').filter(x=>x.status==='cancelled').length,1);
    assert.equal(group('closed')[0].opens,1);
    assert.equal(live,0);
    console.log(argument, 'versions and active transactions at peak',hi,'accepted corrections',pack.feedback.length,
      'verified pairs',n/2,'released',live===0);
  }finally{
    rmSync(out,{recursive:true});
  }
}

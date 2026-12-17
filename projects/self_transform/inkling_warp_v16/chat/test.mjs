// Exercise the real scheduler, condition files, cancellation, and commit/undo logic using
// synthetic token histories. The physical replay must later check all actual tensor rows.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {strict as assert} from 'node:assert';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const model='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
for(const dir of process.argv.slice(2)){
  const folder=resolve(dir,'worker/doppler');
  const {run}=await import(pathToFileURL(resolve(folder,'review.mjs')));
  const {jobs}=await import(pathToFileURL(resolve(folder,'jobs.mjs')));
  const pack=JSON.parse(readFileSync(resolve(dir,'inputs.json')));
  const n=Object.keys(pack.jobs).length, events=[];
  let seq=[],live=0,cards=0,accepted=0;
  const wrong=new AbortController();
  const first=pack.cases[0];
  const raw=readFileSync(resolve(folder,'skills',first.job+'.local'));
  const bad=Buffer.from(raw);
  bad[110]^=1;
  const app=jobs({model,owner:'abc',pack,fetchLesson:()=>bad});
  app.grant(first.job,pack.approval[first.job]);
  await assert.rejects(app.answer('unrelated',[first],wrong.signal),assert.AssertionError);
  await assert.rejects(app.answer('abc',[{...first,message:[200000,200004,200001,200010]}],wrong.signal),assert.AssertionError);
  await assert.rejects(app.answer('abc',[first],wrong.signal),assert.AssertionError);
  assert.equal(app.bytes(),0);
  app.close();
  const signature=async()=>hash(seq);
  const snapshot=async(ids,name)=>{
    assert.deepEqual(ids,seq);
    const snap=ids.slice();
    let exists=true;
    live++;
    const local=name[0]==='local';
    if(local){
      assert.deepEqual(ids.slice(0,pack.role.length),pack.role);
      assert(ids.length<1024);
      cards++;
    }else{
      assert.deepEqual(ids.slice(0,3000),pack.chat);
      if(name[0]==='visible'&&name[1]!=='clean'){
        const turn=pack.turns[accepted++];
        assert.equal(name[1],String(accepted-1));
        assert(Object.values(turn.answers).some(s=>{
          const words=turn.request.concat(s);
          return hash(words)===hash(ids.slice(-words.length));
        }));
      }
    }
    return {ids,ticket:hash([name,ids]),snap:{size:8*seq.length,n:seq.length,meta:4*seq.length+64,
      signature:hash(seq),restore(){assert(exists);seq=snap.slice();},
      destroy(){assert(exists);exists=false;live--;}}};
  };
  const reset=async()=>{seq=[];};
  const restore=async s=>{s.snap.restore();assert.equal(hash(seq),s.snap.signature);};
  const push=async ids=>{seq.push(...ids);assert(seq.length<=8192);};
  const choose=async(ids,options)=>{
    await push(ids);
    const h=hash(seq);
    return {chosen:options[parseInt(h[0],16)%2],hash:h,scores:[0,1],unrestricted:22};
  };
  const probe=async(a,b,c,root,phase)=>{
    const report=[];
    for(const q of pack.recall){
      await restore(root);
      report.push(await choose(q.ids,q.options));
    }
    events.push({event:'recall',phase,report});return report;
  };
  await run({identity:'sha256:'+model,pack,reset,restore,push,choose,signature,cache:snapshot,archive:snapshot,
    mem:()=>({}),stats:i=>({routes:hash(seq),visits:i*48}),activity:()=>0,probe,
    log:(event,data)=>events.push({event,...data}),shelf:()=>({retained:{bufferBytes:live*8},peaks:{}})});
  const group=x=>events.filter(e=>e.event===x);
  const tests=n===2?1:2;
  assert.equal(live,0);
  assert.equal(cards,n+tests);
  assert.equal(group('accepted').length,n+n/2);
  assert.equal(group('replay').length,n+n/2);
  assert.equal(group('challenge').length,tests);
  assert.equal(group('observed').filter(e=>e.status==='cancelled').length,tests);
  assert.equal(group('observed').length,n+n/2+4*tests);
  assert.equal(group('interrupted').length,tests);
  assert.equal(group('removed')[0].jobBytes,0);
  assert.equal(group('restored')[0].history,hash(pack.chat));
  assert.deepEqual(group('accepted').map(x=>x.history),group('replay').map(x=>x.history));
  assert.equal(group('closed')[0].opens,1);
  console.log(dir, 'turns',accepted,'joint turns',n/2,'cancel/revoke/restore',tests,'live snapshots',live);
}

// The owner feedback is delivered after the actual scheduler returns the answer.
// There are no final labels in the worker process.
import {lessonBook} from './book.mjs';
import {resident} from './session.mjs';
import assert from 'node:assert/strict';
import {key} from './rivals.mjs';
import {writeFileSync,readFileSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';

const now=()=>performance.now();
const stable=({load,ms,...r})=>r;
const owner='local-owner';

export async function run({identity,shelf,pack,deviceReader,out,reset,restore,push,choose,cache,
                           log,mem,stats,probe,activity}){
  const {mode,chat,role,grammar,cases,profile,headers,jobs}=pack;
  assert(['smoke','cache'].includes(mode));
  const quick=mode==='smoke';
  const n=quick?2:20, f=quick?4:320;
  assert.equal(pack.feedback.length,f);
  assert.equal(cases.length,quick?6:480);
  const set=Array.from(new Set(cases.map(q=>q.job))).sort();
  assert(set.length===n);
  const stamp=now();
  await reset();await push(chat);
  const root=await cache(chat,['job','chat']);
  log('root',{ms:now()-stamp,n:chat.length,history:root.snap.signature,...stats(chat.length),...mem()});
  const original=await probe(0,null,'chat',root,'old');
  const s=now();
  await restore(root);await push(role);
  const common=await cache(chat.concat(role),['job','role']);
  log('role',{ms:now()-s,n:role.length,history:common.snap.signature,...stats(role.length),...mem()});
  const model=identity.slice(7);
  const app=lessonBook({owner,model,profile,jobs,headers,grammar,common,restore,cache,choose,push,stats,deviceReader});
  for(const job of set)app.grant(owner,job);
  let controller;
  const room=await resident({identity,log,reset,done:reset,bind:async a=>assert.deepEqual(a,[]),
    async run(req,{signal}){
      const {indices,kind}=req.context;
      const items=indices.map(i=>cases[i]);
      assert.equal(req.messages[0].content,items.map(x=>x.text).join('\n\n'));
      return app.ask(req.participantId,items,{
        teach:kind==='teach'||kind==='abort',signal,
        onChoice(index,c){
          if(kind==='abort'&&index===1&&c===0){
            log('abort',{indices});
            controller.abort(Error('Cancel pair at third choice'));
          }
        }
      });
    }
  });
  async function query(indices,kind){
    assert(!controller);
    controller=new AbortController();
    const start=now(),before=activity();
    try{
      const r=await room.submit({threadId:'corrections',context:{indices,kind},maxOutputTokens:4,controller,
        text:indices.map(i=>cases[i].text).join('\n\n')});
      assert.equal(Boolean(r.ticket),kind==='teach');
      log('answer',{indices,kind,...r,before,after:activity(),ms:now()-start,...mem()});
      return r;
    }finally{controller=null;}
  }
  const states=()=>key(set.map(job=>app.inspect(owner,job)));
  function move(job,op){
    const t=now(),prior=app.inspect(owner,job);
    const result=app[op](owner,job);
    const ms=now()-t;
    log('revision',{op,job,prior,result,ms});
    return result;
  }
  let finished=false;
  try{
    const prior=new Map(),last=new Map(),first=new Map();
    for(let i=f;i<f+n;i++)first.set(cases[i].job,i);
    assert.equal(first.size,n);
    const beforeCancel=states(),free=shelf().retained;
    await assert.rejects(query([0,1],'abort'),/Cancel pair/);
    assert.equal(states(),beforeCancel);
    for(const k of ['image','ids','slots'])assert.equal(shelf().retained[k],free[k]);
    log('cancelled',{state:states(),retained:free});
    // Joint mutation is exercised only in the unscored trial.
    if(quick){
      const p=await query([0,1],'teach');
      const t=now();
      const two=await app.confirm(owner,p.ticket,pack.feedback.slice(0,2));
      log('paired',{jobs:two,ms:now()-t});
      for(const row of two){
        assert.equal(move(row.job,'undo').examples,0);
        assert.equal(move(row.job,'redo').approval,row.approval);
        app.revoke(owner,row.job);
        app.grant(owner,row.job);
      }
      assert.equal(states(),beforeCancel);
    }
    const teaching=new Map();
    log('restart',{state:states()});
    for(let i=0;i<f;i++){
      const job=cases[i].job;
      const r=await query([i],'teach');
      if(i>=f-n){
        prior.set(job,stable(r.results[0]));
        teaching.set(job,i);
      }
      const label=pack.feedback[i];
      const a=now(),[next]=await app.confirm(owner,r.ticket,[label]);
      log('learn',{i,job,label,next,ms:now()-a,storage:app.totals(owner),pages:shelf().retained,...mem()});
    }
    await restore(root,true);
    assert.deepEqual(await probe(0,null,'chat',root,'learned'),original);
    const directory=join(out,'jobs');
    mkdirSync(directory,{mode:0o700});
    const disc=now();
    for(const job of set){
      const saved=app.save(owner,job);
      const path=join(directory,job);
      for(const [suffix,buf] of [['.local',saved.file],['-0.bin',saved.readers[0]],['-1.bin',saved.readers[1]]]){
        writeFileSync(path+suffix,buf,{flag:'wx',mode:0o600});
        assert(buf.equals(readFileSync(path+suffix)));
      }
    }
    log('files',{ms:now()-disc,n,storage:app.totals(owner),pages:shelf(),...mem()});
    for(let i=f;i<cases.length;i++){
      const r=await query([i],'apply');
      if(i<f+n)last.set(cases[i].job,stable(r.results[0]));
    }
    const baseline=states();
    for(let j=0;j<set.length;j+=2){
      const names=set.slice(j,j+2);
      const indices=names.map(job=>first.get(job));
      const show=async kind=>(await query(indices,kind)).results.map(stable);
      const both=await show('together');
      assert.deepEqual(both,names.map(job=>last.get(job)));
      for(let side=0;side<2;side++){
        const job=names[side],other=names[1-side];
        const required=app.inspect(owner,other);
        const reverted=move(job,'undo');
        assert.equal(reverted.approval,prior.get(job).version);
        assert.deepEqual(required,app.inspect(owner,other));
        const retry=indices.slice();
        retry[side]=teaching.get(job);
        const previous=(await query(retry,'changed')).results.map(stable);
        assert.deepEqual(previous[side],prior.get(job));
        assert.deepEqual(previous[1-side],both[1-side]);
        assert.equal(move(job,'redo').approval,last.get(job).version);
        assert.equal(states(),baseline);
      }
      assert.deepEqual(await show('recovered'),both);
      log('checked',{names,state:states()});
    }
    // The runtime cannot regain authority from a file. Read approval from a separate owner object.
    const job=set[0],index=first.get(job);
    const grant=app.inspect(owner,job);
    const t0=now();
    app.revoke(owner,job);
    await assert.rejects(app.ask(owner,[cases[index]]),/unavailable/);
    app.grant(owner,job);
    const source=suffix=>readFileSync(join(directory,job+suffix));
    const data={file:source('.local'),readers:[source('-0.bin'),source('-1.bin')]};
    const installed=await app.install(owner,job,data,grant.approval);
    const cost=now()-t0;
    assert.equal(installed.history,grant.history);
    assert.equal(installed.approval,grant.approval);
    assert.deepEqual(stable((await query([index],'cold')).results[0]),last.get(job));
    log('returned',{job,installed,ms:cost,pages:shelf(),...mem()});
    const depart=now();
    app.close(owner);finished=true;
    await restore(root,true);
    assert.deepEqual(await probe(0,null,'chat',root,'restored'),original);
    log('restored',{history:root.snap.signature,ms:now()-depart,...mem()});
  }finally{
    if(!finished)app.close(owner);
    await room.close();
    root.snap.destroy();common.snap.destroy();
  }
  const summary=shelf();
  assert.equal(summary.retained.slots,0);
  assert.equal(summary.retained.bufferBytes,0);
  log('released',{...summary,...mem()});
}

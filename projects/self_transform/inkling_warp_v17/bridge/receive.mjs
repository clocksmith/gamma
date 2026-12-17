// A receiving peer has only the neutral conversation, public questions, new work and approved decision files.
import assert from 'node:assert/strict';
import {join} from 'node:path';
import {appendFileSync,writeFileSync,readFileSync} from 'node:fs';
import {resident} from './session.mjs';
import {receiver,id,permitted} from './bridge.mjs';
const now=()=>performance.now();

export async function run(io){
  const {identity,out,pack,reset,restore,cache,choose,push,stats,deviceReader,probe,log,mem,shelf}=io;
  const {chat,role,definition,headers,cases,grammar,toy,registry}=pack;
  assert.equal(chat.length,3000);
  assert.equal(pack.mode,'plain');
  assert(!('feedback'in pack));
  assert.equal(cases.length,toy?2:160);
  const jobs=Object.keys(headers).sort();
  assert.equal(jobs.length,toy?2:20);
  const folder=join(out,'..','approved');
  const start=now();
  let opened=[];
  const files=receiver(folder,registry,definition,p=>{
    opened.push(p.slice(folder.length+1));
    return readFileSync(p);
  });
  log('approved',{ms:now()-start,jobs:jobs.length,count:2*jobs.length});
  const samples=join(out,'features.f32');
  writeFileSync(samples,'',{flag:'wx',mode:0o600});
  let t=now();
  await reset();await push(chat);
  const root=await cache(chat,['job','start']);
  log('root',{n:chat.length,history:root.snap.signature,ms:now()-t,...stats(chat.length),...mem()});
  const facts=await probe(0,null,'chat',root,'old');
  assert.deepEqual(facts.map(x=>x.chosen),['unit','local']);
  t=now();
  await restore(root,true);await push(role);
  const common=await cache(chat.concat(role),['job','role']);
  log('role',{n:role.length,history:common.snap.signature,ms:now()-t,...stats(role.length),...mem()});
  let task=null,reply=null,offset=0;
  const room=await resident({identity,log,reset,done:reset,async bind(list){assert.deepEqual(list,[]);},
    async run(req,{signal}){
      signal.throwIfAborted();
      const {item,roles}=task;
      assert.equal(req.messages[0].content,item.text);
      assert.equal(reply,null);
      const from=now();
      await restore(common);
      const ready=now();
      const words=headers[item.job].set.concat(item.message,grammar.parts.set[0]);
      deviceReader.arm(common.ids.length+words.length);
      const answer=await choose(words,permitted);
      const raw=await deviceReader.finish();
      const traffic=stats(words.length);
      signal.throwIfAborted();
      const at=now();
      opened=[];
      const decision=files.reply(item.job,raw,answer.scores,roles);
      const end=now();
      assert.deepEqual(opened,roles.map(p=>item.job+'-'+p+'.skill'));
      appendFileSync(samples,raw);
      reply={tokens:words.length,history:common.snap.signature,offset,decision,opened,
        feature:id(raw),answer,traffic,restoreMS:ready-from,readMS:at-ready,learnedMS:end-at};
      offset+=raw.length;
      return roles.map(p=>decision[p].decision).join('');
    }});
  const records=new Map();
  async function ask(q,roles){
    const before=now();
    assert.equal(task,null);
    task={item:q,roles};
    const context={i:q.i,job:q.job,id:q.id,roles:roles.join('')};
    const output=await room.submit({threadId:'transfer',text:q.text,context});
    const {decision,answer,traffic,feature,history}=reply;
    const raw={answer,traffic,feature,history};
    if(roles.length===2){
      assert(!records.has(q.id));
      records.set(q.id,{raw,decision});
    }else{
      const orig=records.get(q.id);
      assert.deepEqual(raw,orig.raw);
      const keep=roles[0];
      assert.deepEqual(decision,{[keep]:orig.decision[keep]});
    }
    log('answer',{...context,...reply,output,ms:now()-before,...mem()});
    task=reply=null;
  }
  try{
    for(const q of cases)await ask(q,['A','B']);
    for(const job of jobs){
      const q=cases.find(k=>k.job===job);
      for(const p of ['A','B']){
        const at=now();
        files.remove(job,p);
        const disabled=now()-at;
        await ask(q,[p==='A'?'B':'A']);
        const begin=now();
        files.add(job,p,registry[job][p]);
        log('revoked',{job,p,disabled,enabled:now()-begin});
      }
    }
    assert.deepEqual(await probe(0,null,'chat',root,'restored'),facts);
    await restore(root,true);
    log('restored',{history:root.snap.signature,offset,shelf:shelf(),...mem()});
  }finally{
    await room.close();common.snap.destroy();root.snap.destroy();
    log('released',shelf());
  }
}

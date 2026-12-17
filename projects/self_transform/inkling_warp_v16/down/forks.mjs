// Trace both possible first replies. This is an observation worker. It fits no learner.
import {appendFileSync,existsSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {resident} from './session.mjs';
import {key,sha} from './rivals.mjs';
import {BYTES} from './states.mjs';

const now=()=>performance.now();

export async function run({identity,pack,out,deviceReader,reset,restore,push,choose,cache,
                           log,mem,stats,probe,activity}){
  const {chat,role,mode,grammar,cases,headers}=pack;
  const {tokens,parts,end}=grammar;
  const quick=mode==='smoke',limit=quick?4:320,replay=quick?2:20;
  assert(quick||mode==='plain'||mode==='cache');
  assert.equal(cases.length,quick?6:480);
  assert.equal(pack.feedback.length,limit);
  assert.equal(parts[1].length,3);
  const keep=mode!=='plain';
  const store=join(out,'samples.f32');
  assert(!existsSync(store));
  const save=(label,ids)=>cache(ids,['job',label]);
  const live=new Map(),records=[];
  const t=now();
  await reset();await push(chat);
  const root=await save('chat',chat);
  log('root',{n:chat.length,ms:now()-t,history:root.snap.signature,ticket:root.ticket,
      bytes:root.snap.size,...stats(chat.length),...mem()});
  const before=await probe(0,null,'chat',root,'old');
  const shared=now();
  await restore(root);await push(role);
  const common=await save('role',chat.concat(role));
  log('role',{n:role.length,ms:now()-shared,history:common.snap.signature,ticket:common.ticket,
      bytes:common.snap.size,...stats(role.length),...mem()});
  let handoff=null,count=0,maxHost=0;
  function memory(extra=0){
    let total=root.snap.size+common.snap.size+extra;
    if(handoff)total+=handoff.snap.size;
    for(const v of live.values())total+=v.snap.size;
    maxHost=Math.max(maxHost,total);
    return total;
  }
  const session=await resident({identity,log,reset,done:reset,
    async bind(list){assert.deepEqual(list,[]);},
    async run(req){
      const {i,repeat}=req.context;
      const q=cases[i],job=q.job;
      const item=live.get(job)??common;
      const ids=(item===common?headers[job]:[]).concat(q.message,parts[0]);
      assert(!handoff&&ids.length>=4);
      assert.equal(req.messages[0].content,q.text);
      const start=now(),provider=activity();
      const states=[],answers=[];
      async function ask(entry,x){
        const a=now();
        await restore(entry);
        const b=now();
        deviceReader.arm(entry.ids.length+x.length);
        const reply=await choose(x,['0','1']);
        const v=await deviceReader.finish();
        assert.equal(v.byteLength,BYTES);
        states.push(v);
        answers.push({n:x.length,restore:b-a,wall:now()-a,reply,hash:sha(v),...stats(x.length)});
      }
      await ask(item,ids);
      const mid=now();
      handoff=await save('handoff',item.ids.concat(ids));
      const snapshot=now()-mid;
      for(const bit of ['0','1'])await ask(handoff,[tokens[bit],...parts[1]]);
      const row=Buffer.concat(states);
      const tag=sha(row),offset=count++*3*BYTES;
      appendFileSync(store,row);
      const a=answers[0].reply.chosen;
      const voted=a+answers[1+Number(a)].reply.chosen;
      log('fork',{i,job,repeat,source:key(q),answers,voted,tag,offset,prefix:item.ticket,
        saved:handoff.ticket,history:handoff.snap.signature,snapshot,wall:now()-start,
        host:memory(),provider,after:activity(),...mem()});
      return {tag,voted,signatures:answers.map(v=>[v.reply.hash,v.routes])};
    }});
  async function submit(i,repeat=false){
    const q=cases[i],job=q.job;
    const result=await session.submit({threadId:'answer-forks',text:q.text,
      context:{i,repeat},maxOutputTokens:4});
    const a=now();
    assert(handoff);
    const label=!repeat&&i<limit?pack.feedback[i]:null;
    let updated=null;
    if(label!==null&&keep){
      const tail=[tokens[label[0]],...parts[1],tokens[label[1]],...end];
      await restore(handoff);await push(tail);
      const next=await save('feedback',handoff.ids.concat(tail));
      memory(next.snap.size);
      updated={ticket:next.ticket,history:next.snap.signature,n:tail.length,...stats(tail.length)};
      live.get(job)?.snap.destroy();
      live.set(job,next);
    }
    handoff.snap.destroy();handoff=null;
    log('feedback',{i,job,repeat,label,updated,host:memory(),ms:now()-a,...mem()});
    return result;
  }
  try{
    for(let i=0;i<cases.length;i++){
      records.push(await submit(i));
      if(i+1===limit){
        await restore(root,true);
        assert.deepEqual(await probe(0,null,'chat',root,'after-learning'),before);
        log('checkpoint',{history:root.snap.signature,count,...mem()});
      }
    }
    for(let i=limit;i<limit+replay;i++)assert.deepEqual(await submit(i,true),records[i]);
    log('repeated',{count,n:replay,...mem()});
    const a=now();
    for(const x of live.values())x.snap.destroy();
    live.clear();await restore(root,true);
    assert.deepEqual(await probe(0,null,'chat',root,'restored'),before);
    log('restored',{count,history:root.snap.signature,ms:now()-a,maxHost,...mem()});
  }finally{
    await session.close();
    handoff?.snap.destroy();
    root.snap.destroy();common.snap.destroy();
  }
}

// Serve all jobs in one process. Build a job when the first request for it arrives.
import {resident} from './session.mjs';
import {key} from './rivals.mjs';
import assert from 'node:assert/strict';

const now=()=>performance.now();

export async function run({identity,pack,reset,restore,push,choose,cache,log,mem,stats,probe,activity,shelf}){
  const {arm,chat,role,cases,headers,grammar,work}=pack;
  const {tokens,parts}=grammar;
  const isolated=arm==='isolated';
  assert(['isolated','examples','notes'].includes(arm));
  const count=pack.mode==='smoke'?2:20;
  const n=cases.length;
  assert(n===(count===2?2:160)&&Object.keys(work).length===count);
  const start=now();
  await reset();
  await push(chat);
  const root=await cache(chat,['job','chat']);
  log('root',{arm,n:chat.length,ms:now()-start,history:root.snap.signature,ticket:root.ticket,
    bytes:root.snap.size,...stats(chat.length),...mem()});
  const original=await probe(0,null,'chat',root,'old');
  let common;
  if(!isolated){
    const t=now();await restore(root);await push(role);
    common=await cache(chat.concat(role),['job','role']);
    log('role',{n:role.length,ms:now()-t,history:common.snap.signature,ticket:common.ticket,
      bytes:common.snap.size,...stats(role.length),...mem()});
  }
  const live=new Map();
  function footprint(){
    if(!isolated)return shelf().retained;
    let image=root.snap.size,ids=root.ids.length*4;
    for(const entry of live.values()){image+=entry.snap.size;ids+=entry.ids.length*4;}
    return {slots:live.size+1,image,ids,scratch:0,bufferBytes:image+ids};
  }
  async function load(job){
    const t=now(),payload=work[job];
    let ids;
    if(isolated){await reset();ids=role.concat(headers[job],payload);}
    else{await restore(common);ids=headers[job].concat(payload);}
    const a=now();
    await push(ids);
    const save=now();
    const total=isolated?ids:common.ids.concat(ids);
    const item=await cache(total,[arm,job]);
    const done=now();
    live.set(job,item);
    log('activation',{job,n:ids.length,length:total.length,bytes:item.snap.size,ticket:item.ticket,
      history:item.snap.signature,initialize:a-t,read:save-a,save:done-save,ms:done-t,
      ...stats(ids.length),storage:footprint(),...mem()});
  }
  const session=await resident({identity,log,reset,done:reset,async bind(ids){assert.deepEqual(ids,[]);},
    async run(req){
      const {i,repeat}=req.context,q=cases[i],job=q.job;
      const start=now(),before=activity();
      assert.equal(req.messages[0].content,q.text);
      const cold=!live.has(job);
      if(cold)await load(job);
      const entry=live.get(job);
      const t=now();
      await restore(entry);
      const a=now();
      const first=await choose(q.message.concat(parts[0]),['0','1']);
      const mid=now();
      const second=await choose([tokens[first.chosen],...parts[1]],['0','1']);
      const b=now();
      const fields=[first,second];
      const n=q.message.length+parts[0].length+1+parts[1].length;
      const info=stats(n);
      log('answer',{i,repeat,job,cold,prefix:entry.ticket,source:key(q),n,fields,setup:t-start,
        restore:a-t,first:mid-start,second:b-mid,elapsed:b-start,before,after:activity(),...info,...mem()});
      return {fields,order:info.routes,ticket:entry.ticket};
    }
  });
  async function submit(i,repeat=false){
    return session.submit({threadId:'private-consultation',text:cases[i].text,context:{i,repeat},maxOutputTokens:4});
  }
  try{
    const output=[];
    for(let i=0;i<n;i++)output.push(await submit(i));
    assert.equal(live.size,count);
    const storage=footprint();
    for(let i=0;i<count;i++)assert.deepEqual(await submit(i,true),output[i]);
    log('repeated',{count,storage,...mem()});
    const t=now();
    for(const s of live.values())s.snap.destroy();
    live.clear();
    common?.snap.destroy();
    await restore(root,true);
    assert.deepEqual(await probe(0,null,'chat',root,'restored'),original);
    log('restored',{history:root.snap.signature,ms:now()-t,...mem()});
  }finally{
    await session.close();root.snap.destroy();
    if(!isolated){
      const result=shelf();assert.equal(result.retained.bufferBytes,0);
      log('released',{...result,...mem()});
    }
  }
}

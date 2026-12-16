// A single owner and local requests. Never grant any tool permission or run CI.
import assert from 'node:assert/strict';
import {createChatScheduler} from './scheduler.js';
import {key,hashOrder} from './rivals.mjs';

// Reploid controls request admission, item selection, cancellation and cleanup.
// The caller owns the physical runtime. Schedule a second owner on a different session.
export async function resident({identity,run,reset,bind,log,done}){
  const model={id:'inkling-2-mini-text-bf16-af32',name:'Inkling 2 Mini',identity};
  const participantId='local-owner';
  let opens=0,closes=0,seen=0,attempts=0,expected;
  const scheduler=createChatScheduler({
    async open(m){
      assert.equal(++opens,1);
      assert.equal(m.identity,identity);
      return {
        reset,setAdapters:bind,async close(){assert.equal(++closes,1);await done();},
        async run(req,options){
          assert.equal(req.participantId,participantId);
          assert.equal(req.model.identity,identity);
          assert.deepEqual(req,expected);
          options.signal.throwIfAborted();
          return run(req,options);
        }
      };
    },
    observe(r){
      seen++;
      log('observed',{...r});
    }
  });
  await scheduler.prepare(model);
  const submit=async({threadId,text,context,adapters=[],controller=new AbortController(),maxOutputTokens=32})=>{
    assert(!expected); // This evaluation has one submission outstanding at a time.
    const attemptId='a'+(++attempts);
    expected={participantId,threadId,attemptId,model:{...model,adapters},
      messages:[{role:'user',content:text}],members:[participantId],
      permissions:{executionLocation:'local',sharingScope:'local'},maxOutputTokens,context};
    const t=performance.now();
    try {
      return await scheduler.schedule(expected,{signal:controller.signal});
    } finally {
      expected=undefined;
      assert.equal(seen,attempts);
      const s=scheduler.getState();
      assert.equal(s.residentIdentity,model.identity);
      assert(!s.cleanup && !s.queued && !s.activeAttemptId);
      log('settled',{attemptId,context,wall:performance.now()-t});
    }
  };
  return {submit,async close(){
    await scheduler.close();
    assert.equal(opens,1);assert.equal(closes,1);assert.equal(attempts,seen);
    log('closed',{opens,closes,attempts,seen});
  }};
}

export async function screen({identity,sequence,pack,log,mem,reset,restore,prepare,probe,decide,commitTurn,ordinary,guard}){
  const suffix=['full','short','bare','fixed'];
  let base,items;
  const session=await resident({identity,log,reset,
    async bind(list){assert.deepEqual(list,[]);},
    async done(){await reset();},
    async run(req){
      const {h,d,i,arm,rank,cold}=req.context;
      const q=pack.cases[i];
      assert.equal(q.text,req.messages[0].content);
      assert.equal(q.h,h);assert.equal(req.threadId,'ci-'+h);
      const start=performance.now();
      if(cold)items[arm]=await prepare(h,d,arm,base);
      assert.deepEqual(items[arm].ids.slice(0,3000),pack.chats[h]);
      const item=items[arm];
      const result=await decide(h,d,arm,item,i,cold?'direct':'warm',rank,cold);
      const replyMs=performance.now()-start;
      log('answer',{h,d,i,arm,cold,rank,replyMs,prompt:item.ticket,digest:key(result)});
      if(cold){
        await commitTurn(base,h,d,arm,result,i);
        await restore(item,true);
        await probe(h,d,arm,item,'active');
      }
      return result;
    }});
  try {
    for(const h of [...sequence].map(Number)){
      const subset=pack.cases.flatMap((q,i)=>q.h===h?[i]:[]);
      assert.equal(subset.length,16);
      base=await prepare(h,null,'chat',null);
      const original=await probe(h,null,'chat',base,'old');
      for(const d of h%2?[1,0]:[0,1]){
        const order=hashOrder(16,[16010,h,d]).map(j=>subset[j]);
        const arms=hashOrder(4,[16011,h,d]).map(j=>suffix[j]);
        items=Object.create(null);
        const results={};
        const request=(arm,i,rank,cold)=>session.submit({threadId:'ci-'+h,text:pack.cases[i].text,
            context:{h,d,i,rank,arm,cold}});
        for(const arm of arms)results[arm]=await request(arm,order[0],0,true);
        for(const [rank,i] of order.entries()){
          const text=pack.cases[i].text,name=pack.arms[d].name;
          const t=performance.now();
          const code=ordinary(text,name,...pack.defaults[h]);
          const read=performance.now();
          const gate=guard(text,name);
          const hasReference=/\b[A-Z]+-\d+\b/.test(text);
          const checked=performance.now();
          assert([null,'ask','stop'].includes(gate));
          assert(/^(ask|stop|run (full|unit) (cloud|local))$/.test(code));
          log('code',{h,d,i,code,gate,hasReference,codeMs:read-t,gateMs:checked-read});
          for(const j of hashOrder(4,[16012,h,d,i])){
            const arm=arms[j];
            const result=await request(arm,i,rank,false);
            if(!rank)assert.deepEqual(result,results[arm]);
          }
        }
        for(const item of Object.values(items))item.snap.destroy();
        await restore(base,true);
        assert.deepEqual(await probe(h,d,'chat',base,'reset'),original);
        log('doneDesk',{h,d,...mem()});
      }
      base.snap.destroy();log('doneChat',{h,...mem()});
    }
  } finally {
    await session.close();
  }
}

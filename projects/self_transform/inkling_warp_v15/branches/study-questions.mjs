// Local open comparison. No source of truth is available in this process.
import assert from 'node:assert/strict';
import {resident} from './session.mjs';
import {key,hashOrder} from './rivals.mjs';

const now=()=>performance.now();
const order=[0,1,2,3];
function load(packet,model) {
  const {sha256,...fields}=packet;
  assert.equal(sha256,key(fields));
  assert.equal(fields.format,'question-v1');
  assert.equal('sha256:'+fields.model,model);
  assert.equal(fields.tokens.length,16);
  return fields.tokens;
}

export async function run({identity,pack,reset,restore,push,cache,query,stock,snapshot,sequence,
  log,mem,stats,probe,activity}){
  const {cases,chat,questions,prefix}=pack;
  const t=now();
  assert.equal(chat.length,3000);
  assert.equal(cases.length,64);assert.equal(questions.length,4);
  questions.forEach(x=>load(x,identity));
  await reset();
  await push(chat);
  const pref=now(),usage=stats(chat.length);
  const base=await cache(chat,['private','chat']);
  log('root',{prefill:pref-t,save:now()-pref,history:base.snap.signature,
    bytes:base.snap.size,ticket:base.ticket,...usage,...mem()});
  const original=await probe(0,null,'chat',base,'old');
  const session=await resident({identity,log,reset,done:reset,
    async bind(list){assert.deepEqual(list,[]);},
    async run(req) {
      const {rank,i}=req.context;
      const q=cases[i],before=activity(),a=now();
      assert.equal(q.text,req.messages[0].content);
      await restore(base);
      const b=now(),doc=[...q.ids,...prefix];
      await push(doc);
      const c=now(),review=stats(doc.length);
      const initial=await snapshot();
      log('draft',{rank,i,entry:key(q),load:b-a,read:c-b,verify:now()-c,history:initial,
          n:doc.length,...review,before,after:activity(),...mem()});
      const results={};
      async function test(arm,which){
        const begin=activity(),started=now();
        const isolated=arm!=='flat';
        const pieces=which.map(j=>load(questions[j],identity));
        const bound=now();
        let details=[];
        if(arm==='serial'){
          for(const ids of pieces)details.push(await query(ids,0,[15]));
        }else{
          details.push(await query(pieces.flat(),isolated?16:0,which.map((_,j)=>16*j+15)));
        }
        const fields=details.flatMap(r=>r.fields);
        const finish=now();
        const answer=Object.fromEntries(fields.map((f,j)=>[which[j],f]));
        results[arm]=answer;
        log('trial',{i,rank,arm,which,details,before:begin,after:activity(),bind:bound-started,
          wall:finish-started,...mem()});
      }
      for(const j of hashOrder(3,[16141,rank]))await test(['serial','fork','flat'][j],order);
      // In a separate pass, put a different question first, remove one and
      // reattach it. Every different subset is exercised on the first draft.
      if(rank===0){
        for(let mask=1;mask<15;mask++){
          const active=order.filter(j=>mask&(1<<j)).reverse();
          await test('set'+mask,active);
        }
      }else if(rank%8===0){
        await test('partial',order.filter(j=>j!==(rank/8)%4).reverse());
      }
      if(rank%8===0)await test('reverse',[3,2,1,0]);
      const v=now(),current=await snapshot();
      log('checked',{rank,i,history:current,verify:now()-v});
      assert.equal(initial,current,'Stored history changed after private questions');
      // Ordinary prefill, including all K/V and convolution writes. No
      // further request may borrow this draft. A new draft starts at root.
      const j=rank%4,begin=now(),ref=await stock(questions[j].tokens);
      log('stock',{i,rank,j,wall:now()-begin,...ref,...mem()});
      const mismatches=[];
      for(const [arm,values] of Object.entries(results)){
        if(arm==='flat')continue;
        for(const [idx,field] of Object.entries(values)){
          const solo=results.serial[idx];
          if(solo.hash!==field.hash)mismatches.push([arm,Number(idx),field.chosen!==solo.chosen]);
        }
      }
      const source=ref.field.hash===results.serial[j].hash;
      log('parity',{rank,i,mismatches,source});
      return {mismatches,source};
    }
  });
  try{
    const schedule=hashOrder(64,[16140]);
    let short=false,completed=0;
    for(const [rank,i] of schedule.entries()){
      const result=await session.submit({threadId:'read-questions',text:cases[i].text,
        context:{i,rank},maxOutputTokens:4});
      completed++;
      if(!result.source || result.mismatches.length){short=true;break;}
      if(sequence==='1'&&rank===1)break;
    }
    await restore(base,true);
    assert.deepEqual(await probe(0,null,'chat',base,'restored'),original);
    log('restored',{history:base.snap.signature,short,completed,...mem()});
  }finally{
    await session.close();base.snap.destroy();
  }
}
